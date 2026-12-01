# Dữ liệu bền vững khi task được chuyển sang máy khác

## Mục tiêu và bối cảnh

Trong chương **Docker Swarm** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, chúng ta đã biết cách Docker Engine quản lý image, container, network, volume và đóng gói ứng dụng bằng Dockerfile/BuildKit/Compose. Khi triển khai một **Swarm service** lên nhiều Docker Engine, người vận hành còn phải trả lời câu hỏi then chốt: **Điều gì xảy ra với dữ liệu khi task của service được thay thế và chạy trên một node khác?**

Swarm giúp duy trì **desired state** của dịch vụ: nếu một task dừng hoặc node không còn đáp ứng, orchestrator có thể tạo một task mới ở node đủ điều kiện. Tuy nhiên, **tạo lại container không đồng nghĩa di chuyển ổ đĩa hoặc dữ liệu từ node cũ**. Một service có thể trở lại trạng thái `Running`, còn người dùng nhìn thấy database rỗng, thiếu file upload hoặc một bản dữ liệu cũ. Nếu state nằm ở local volume của máy cũ, Swarm không tự sao chép nó qua máy mới.

Bài học tập trung vào cách thiết kế **độ bền dữ liệu (durability)** và **khả năng tiếp tục phục vụ sau chuyển node (availability/failover)**. Hai mục tiêu có liên quan nhưng không đồng nghĩa.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích `service`, `task`, `container`, `node`, `slot`, `desired state` và vì sao task mới có thể có container ID/node khác task cũ.
2. Phân biệt việc Swarm **điều phối chạy lại task** với **replication/migration dữ liệu**.
3. Nêu chính xác vòng đời **container writable layer**, **local named volume**, **bind mount**, **tmpfs**, **network/distributed volume** và **external database/object storage** khi task chuyển host.
4. Hiểu vì sao Swarm manager dùng **Raft** để duy trì thông tin cluster nhưng không dùng Raft đó để sao chép rows của PostgreSQL, database files hay thư mục upload.
5. Đọc `docker service ps`, `docker service inspect`, `docker node ls`, `docker volume inspect` và container `.Mounts` trên **đúng node** để xác định source dữ liệu đang được dùng.
6. Sử dụng **placement constraints** để giới hạn task vào node có dữ liệu khi phù hợp, đồng thời nhận biết điều này **không tạo HA**.
7. So sánh lựa chọn: external managed DB/object storage, application-level replication, shared/network filesystem, volume driver/plugin và Swarm cluster volumes khi backend hỗ trợ.
8. Chỉ ra nguy cơ khi nhiều replicas ghi vào **cùng local volume trên một node** hoặc **cùng shared storage** không có concurrency/locking/leader election.
9. Xây kế hoạch **backup/restore, RPO/RTO, failover, fencing và disaster recovery** thay vì chỉ tăng replicas.
10. Thực hiện bài lab với dữ liệu giả: task được recreate trên cùng node còn thấy local volume, nhưng khi chuyển sang node khác có thể thấy **volume cùng tên với nội dung khác**.

> **Nguyên tắc:** Swarm quản lý **nơi task chạy**; độ bền và tính nhất quán dữ liệu phụ thuộc **nơi dữ liệu được lưu, cách đồng bộ, quyền truy cập và cơ chế phục hồi**. Một tên volume giống nhau trên hai Docker hosts **không chứng minh** hai hosts đang dùng cùng storage.

## 1. Swarm service, task và node: hiểu đơn vị được chuyển

Một **Swarm service** mô tả image, command, mounts, networks, resources, placement, update/restart policy và số lượng replicas mong muốn. **Task** là một đơn vị công việc do orchestrator cấp phát; trên Docker Swarm, task được thực thi bằng container. Khi task thất bại, Swarm **không sửa một task cũ rồi chuyển container nguyên vẹn** sang node mới; nó tạo task thay thế với container mới để duy trì trạng thái mong muốn.

```mermaid
flowchart LR
  M["Swarm manager<br/>service spec + desired replicas"] --> S["Scheduler / orchestrator"]
  S --> A["Node A<br/>task ban đầu, container A"]
  A -. "Task/node lỗi hoặc drain" .-> S
  S --> B["Node B<br/>task thay thế, container B"]
  V1[("Node A: local volume X<br/>dữ liệu phiên bản A")] --- A
  V2[("Node B: local volume X<br/>khác dữ liệu hoặc rỗng")] --- B
```

Trong sơ đồ, hai volume đều có tên `X` nhưng là **hai đối tượng storage thuộc hai Docker daemons khác nhau**. Sơ đồ không khẳng định Swarm luôn chọn B: task có thể được tạo lại trên A hoặc một node đủ điều kiện khác, tùy scheduler và tình trạng cluster.

### 1.1. Những khái niệm dễ nhầm

| Khái niệm | Đối tượng quản lý | Có tự di chuyển state của ứng dụng không? |
| --- | --- | --- |
| **Service** | Khai báo desired state và service endpoint | Không |
| **Replica/slot** | Vị trí logic mà service cần duy trì | Không chứa bản sao data một cách mặc định |
| **Task** | Lần thực thi công việc được scheduler cấp phát | Task thay thế không mang writable layer cũ |
| **Container** | Instance chạy image và mounts trên node | Writable layer gắn với chính container |
| **Node** | Docker Engine host/VM tham gia Swarm | Có filesystem/storage riêng |
| **Overlay network** | Kết nối mạng giữa tasks/services | Không phải distributed filesystem |
| **Service DNS/VIP/routing mesh** | Định tuyến traffic tới tasks | Không đồng bộ file hoặc DB |
| **Raft manager state** | Thông tin quản lý Swarm cluster | Không lưu mặc định dữ liệu ứng dụng |

### 1.2. Trình tự khi task được thay thế

```text
t0: Service notes-api, replicas=1
    Task #1 → node-a, container abc, mount /data

t1: node-a bị drain, mất kết nối hoặc task crash

t2: Swarm manager cố duy trì replicas=1
    Task #1 không còn là task Running mong muốn
    Task #2 → node-b, container xyz (nếu node-b đủ điều kiện)

t3: node-b mount storage theo service spec
    Nếu source là volume local "notes-data":
    Docker trên node-b sử dụng/tạo volume local "notes-data" của node-b

t4: Container mới chạy; ứng dụng đọc /data
    Nội dung /data phụ thuộc volume trên node-b,
    không tự trở thành dữ liệu từng ghi trên node-a.
```

Swarm có thể tạo task mới vì nhiều nguyên nhân: failure, node drain, update, scale, thay đổi placement constraints hoặc thay đổi service spec. **Không nên thiết kế data dựa vào giả định task sẽ mãi ở một node** trừ khi đã chủ động áp constraints và chấp nhận availability trade-off.

### 1.3. `Running` khác `ready` và khác `data intact`

`docker service ps` cho biết tình trạng task theo lịch sử scheduling. Container đang `Running` có thể:

- Đang chạy trên một **node khác** với database volume rỗng.
- Bật process nhưng ứng dụng chưa kết nối tới database.
- Sử dụng named volume được tạo mới, không có dữ liệu cũ.
- Phục vụ stale content hoặc không có file upload.
- Được route traffic qua routing mesh nhưng không đáp ứng yêu cầu nghiệp vụ.

**Bằng chứng dữ liệu bền vững** phải có **đọc/ghi dữ liệu thực** qua đúng service/storage source và có kế hoạch recovery, không chỉ kiểm tra container đang chạy.

## 2. Các loại dữ liệu có số phận khác nhau khi chuyển node

Trước khi đặt câu hỏi “Swarm có làm mất dữ liệu không?”, hãy phân loại dữ liệu nằm ở đâu.

| Nơi lưu dữ liệu | Còn sau recreate trên **cùng node**? | Tự có trên **node khác**? | Phù hợp cho |
| --- | --- | --- | --- |
| Container writable layer | **Không**, layer cũ thuộc container bị xóa | **Không** | Cache/trạng thái tạm không quan trọng |
| tmpfs | **Không** sau lifecycle mount | **Không** | Scratch/secret-in-memory theo backend |
| Image read-only layers | Có thể pull lại cùng image digest | Có thể pull image, **không có runtime writes** | Mã ứng dụng, assets bất biến |
| Named volume với driver `local` | **Có**, nếu gắn lại đúng volume còn tồn tại | **Không tự có data node cũ** | Single-node state, cache node-local |
| Bind mount tới host path | Có, nếu host source còn | **Không**, trừ khi path trên node khác được provision với cùng dữ liệu | Host-specific configuration/data |
| Named volume qua shared/network storage driver | Tùy driver và lifecycle | **Có thể** nếu mọi node truy cập cùng backend và policy cho phép | Dữ liệu có yêu cầu truy cập nhiều nodes |
| Swarm cluster volume với backend hỗ trợ | Tùy plugin/access semantics | **Có điều kiện**, không tự replication bởi Swarm | Storage được điều phối qua cluster volume plugin |
| External managed database | Database giữ data ngoài task web/API | **Có**, nếu endpoint/network/auth hoạt động | Dữ liệu giao dịch/state có HA do database quản lý |
| Object storage/remote API | Dữ liệu nằm ngoài node chạy task | **Có**, theo consistency/availability của dịch vụ ngoài | Uploads, artifacts, blob data |
| Database replication ở tầng ứng dụng | Phụ thuộc cluster DB và quy trình failover | **Có điều kiện**, theo replication lag/quorum | Hệ thống stateful multi-node có topology rõ ràng |

**Lưu ý:** “Có thể” trong bảng không phải lời hứa RPO=0, failover tự động hay sẵn sàng ghi từ nhiều replicas. Mỗi backend có hợp đồng về ownership, replication, latency, consistency, quorum, fencing, lock, backup và disaster recovery riêng.

### 2.1. Container writable layer không phải storage bền vững

Nếu service ghi file uploads vào `/app/uploads` nhưng **không mount gì** tại đó, file nằm trong writable layer của task container. Khi Swarm tạo task/container mới, layer cũ không được gắn lại. Với instance cũ bị xóa, file có thể mất khỏi đường truy cập hỗ trợ.

Do đó **đừng** cố sao chép container filesystem bằng `docker commit` hoặc `docker export` để làm cơ chế HA cho uploads/database. Cần thiết kế path có storage phù hợp trước khi triển khai.

### 2.2. Đường dẫn bên trong container không chứng minh storage dùng chung

Ví dụ ở hai node:

```text
node-a: volume local "shop-data" -> container /data
node-b: volume local "shop-data" -> container /data
```

Container ở cả hai node đều nhìn thấy `/data`. Nhưng Docker daemon trên node-a và node-b có **volume store riêng**. Đường dẫn trong container trùng nhau, volume name trùng nhau, thậm chí hai mountpoints đều giống `/var/lib/docker/volumes/shop-data/_data` trên hai máy, **không biến chúng thành cùng filesystem**.

Không dùng tên `/data`, volume key hoặc Docker volume `Mountpoint` làm dấu hiệu duy nhất chứng minh **same backing storage**.

### 2.3. Network và storage là hai control/data planes khác nhau

Swarm overlay networking làm tasks trên nhiều hosts giao tiếp được, có service discovery và routing. Điều đó không cung cấp NFS, block replication hay cluster filesystem. Một task trên node-b có thể gọi được task ở node-a qua TCP nhưng **không tự đọc được** file `/srv/data/order.db` trên filesystem của node-a.

```mermaid
flowchart TB
  O["Overlay network<br/>service discovery + packets"] --> A["Task trên node-a"]
  O --> B["Task trên node-b"]
  A --> L1[("node-a local disk")]
  B --> L2[("node-b local disk")]
  A -. "Storage replication không do overlay network tạo" .- L2
```

Hệ quả: **load balancing** nhiều API replicas hữu ích với stateless apps; **độ bền dữ liệu** phải được thiết kế thêm ở storage/DB/object-store tier.

## 3. Local named volume: cùng tên, khác node, khác dữ liệu

Docker `local` volume driver là phương án mặc định thường gặp nếu bạn dùng `--mount type=volume` mà không chỉ định driver khác. Trong một Swarm service, khi task được đặt lên node nào, Docker Engine **trên node đó** xử lý yêu cầu mount. Nếu volume local cùng tên chưa tồn tại tại node đó, Docker có thể tạo một volume mới theo service specification.

### 3.1. Ví dụ đơn giản

```bash
# CHỈ LÀ VÍ DỤ CẤU HÌNH - không chạy trực tiếp trên production swarm.
docker service create \
  --name demo-state \
  --replicas 1 \
  --mount type=volume,source=demo-state-data,target=/data \
  busybox:1.36 sh -c 'sleep 3600'
```

Task đầu tiên có thể chạy trên `node-a`:

```text
node-a:
  Docker daemon A
  local volume "demo-state-data"
      /data/record.txt = "data-from-a"

node-b:
  Docker daemon B
  chưa có volume "demo-state-data"
```

Nếu task được thay thế trên `node-b`, daemon B có thể tạo một **volume `demo-state-data` mới và rỗng**, không có `record.txt` từ A. Nếu node-b **đã có** volume cùng tên, task có thể thấy **nội dung B đã tồn tại**, có thể cũ, khác hoặc nhạy cảm nếu volume ownership bị quản lý sai.

### 3.2. Tại sao Swarm không “copy volume” theo task?

Scheduler có service specification, node inventory và desired replica count, nhưng **không có cơ chế mặc định** đọc toàn bộ data từ local volume A, chụp snapshot nhất quán, chuyển bytes sang B, xác thực transaction và attach lại trước khi task start. `local` driver hoạt động trong phạm vi host/daemon.

Việc sao chép dữ liệu stateful là một bài toán riêng, phải giải quyết:

- **Lúc chụp dữ liệu**: database đang ghi, có transaction/WAL không?
- **Đồng bộ**: snapshot copy, block replication, app replication hay object store?
- **RPO**: chấp nhận mất bao nhiêu dữ liệu?
- **RTO**: thời gian phục hồi bao lâu?
- **Split-brain/fencing**: hai nodes có thể cùng tin mình là writer chính không?
- **Identity**: ai được đọc/ghi volume và keys dùng để giải mã?
- **Placement**: node mới có truy cập backend storage không, plugins/network/ACL đã sẵn sàng chưa?

Swarm không thể tự suy ra consistency model của PostgreSQL, MySQL, SQLite, Redis, Elasticsearch hay filesystem của ứng dụng.

### 3.3. Tình huống 1 replica so với nhiều replicas

| Service config | Những gì thực sự có thể xảy ra với local volume `data` |
| --- | --- |
| `replicas=1`, task ở node-a | Một task truy cập local volume `data` trên A |
| Task bị recreate **ở node-a** | Có thể gắn lại volume `data` trên A và thấy dữ liệu cũ |
| Task bị recreate **ở node-b** | Truy cập/tạo volume `data` thuộc B; **không nhận bytes A tự động** |
| `replicas=3` trên 3 nodes | Có thể có **ba volumes local khác nhau**, cùng tên |
| `replicas=3`, 2 tasks cùng node-a | Hai tasks có thể cùng mount **một local volume tên `data`** trên A |
| Node-a trở lại sau outage | Volume A có thể vẫn tồn tại; **không tự hợp nhất** với dữ liệu B |

Hai tasks ghi vào cùng local volume trên cùng host có nguy cơ **race/corruption** nếu ứng dụng không hỗ trợ concurrent writes. Ngược lại, tasks trên hai hosts ghi vào hai volumes khác nhau có nguy cơ **phân kỳ dữ liệu**. Cả hai không được giải quyết chỉ bằng cách tăng replicas.

### 3.4. Volume còn sau service remove, nhưng không bất tử

Docker volumes có lifecycle riêng với task/service. `docker service rm` xóa khai báo service và tasks, **không mặc nhiên xóa mọi named volumes cục bộ trên mọi nodes**. Tuy nhiên data vẫn có thể mất nếu:

- Người vận hành chạy `docker volume rm`/`docker volume prune` trên node có dữ liệu.
- Disk/host/VM bị mất hoặc hỏng.
- Storage backend báo lỗi/hỏng metadata, backup không phục hồi được.
- Ứng dụng tự xóa dữ liệu logic, bị ransomware hoặc lỗi migration.
- Volume bị gắn nhầm cùng tên trên một node bởi workloads khác.

Named volume **giải quyết vòng đời container**, không phải tự động giải quyết durability của cả cluster.

### 3.5. Phân biệt tên volume và storage owner

Với Docker Stack, tên volumes có thể được thêm stack/project prefix tùy định nghĩa và options như `external`/`name`, nhưng điều quyết định vẫn là **daemon và volume driver**. Đừng suy tên volume chỉ từ tên stack; xác minh `.Mounts.Name`/`Source` trên container của **node đang chạy task** và `docker volume inspect` ở đúng node.

Các câu hỏi kiểm tra:

```text
Task chạy trên node nào?
Volume name thực tế là gì?
Volume driver/scope là gì?
Backend storage nằm ở host hay dịch vụ chung?
Có instance nào khác cùng mount resource không?
Task trước đó chạy ở đâu, volume cũ còn không?
Volume mới có thực sự chứa cùng dataset/version/transaction không?
```

Không kết luận ứng dụng “đã mất dữ liệu vĩnh viễn” chỉ vì task mới trên B đọc volume rỗng. Volume cũ trên A **có thể vẫn còn**, nhưng chưa được truy cập hoặc chưa được restore đúng cách.

## 4. Bind mount: host path phải tồn tại ở node được chọn

Một **bind mount** đặt host path cụ thể vào container:

```bash
# Ví dụ kiến trúc - không chạy trên node chưa chuẩn bị source.
docker service create \
  --name demo-files \
  --mount type=bind,source=/srv/app/files,target=/data \
  --replicas 1 \
  busybox:1.36 sh -c 'sleep 3600'
```

`source=/srv/app/files` là **đường dẫn trên host mà task được scheduler đặt**, không phải path trên máy người chạy `docker service create` nếu daemon là remote. Ở node mới, path đó phải tồn tại và có permissions/ownership phù hợp. Theo Docker Docs, Swarm service bind mount path thường phải được chuẩn bị trước trên mọi node có thể nhận task; nếu không, task có thể **fail to start** vì source không có hoặc không mount được.

### 4.1. Hai hosts có cùng absolute path nhưng khác dữ liệu

```text
node-a: /srv/app/files -> disk A -> invoices/2026-11.csv
node-b: /srv/app/files -> disk B -> invoices/2026-10.csv
```

Path source trùng `/srv/app/files` **không chứng minh** có shared filesystem. Nếu cùng tên directory nhưng mỗi node có disk khác, task trên node-b có thể truy cập dữ liệu stale tháng trước.

Ngược lại, nếu `/srv/app/files` trên cả hai hosts là **cùng một NFS mount đã được xác minh**, nó có thể nhìn cùng bytes, nhưng điều đó là tính năng của **NFS/storage backend**, không phải tự động do Swarm. Cần xét consistency, network partitions, mount errors, performance, locking, ACL, backup và HA của NFS server.

### 4.2. Tại sao không tự tạo host source rỗng khi failover?

Với một database, nếu node-b thiếu `/srv/db/data`, việc tự `mkdir -p` rồi start database trên directory trống có thể khiến database **khởi tạo cluster mới**. Ứng dụng có thể báo `Running` nhưng trả data thiếu.

Tốt hơn, service phải có:

- **Storage readiness gate**: xác định mount/source đúng dataset/identity trước khi start.
- **Node eligibility**: nodes được phép chạy phải có storage provisioning tương ứng.
- **Liveness/readiness**: kiểm tra DB/application state, không chỉ có directory tồn tại.
- **Recovery plan**: nếu data chưa có, service nên ở trạng thái chưa sẵn sàng hơn là âm thầm ghi data mới.

`test -d /srv/db/data` cũng **không chứng minh** database đã được restore đúng, vì directory có thể rỗng hoặc chứa dataset sai.

### 4.3. Host mount security

Bind source có permissions/ACL/SELinux labels, rootless/userns mapping, NFS root-squash và mount options riêng. Task chuyển node có thể dẫn đến `permission denied` dù image và `USER` không đổi. Cần xem source host/volume owner ở **node mới**, không chown toàn Docker data-root hoặc chạy `--privileged`.

Khi nhiều nodes phải sử dụng bind path, nên có **provisioning IaC và conformance checks** cho mỗi eligible node, bao gồm filesystem identity, owner/mode, mount availability, encryption và backup policy. Không dùng bind mount host root `/` hay Docker socket để “chia sẻ data”.

## 5. Điều Swarm Raft thực sự lưu là cluster state, không phải data volume

Swarm managers dùng **Raft consensus** để duy trì thông tin quản lý cluster: membership, desired services/tasks và những cấu hình Swarm liên quan. Raft giúp manager khác tiếp tục điều phối khi leader mất, **nếu còn quorum**. Nó **không tạo ra distributed filesystem** hay replication của database volumes ở worker nodes.

```mermaid
flowchart TB
  M1["Manager 1"] <-->|"Raft cluster metadata"| M2["Manager 2"]
  M2 <-->|"Raft cluster metadata"| M3["Manager 3"]
  M1 <--> M3
  M2 --> S["Scheduler: đảm bảo desired tasks"]
  S --> W1["Worker A<br/>app task + local data A"]
  S --> W2["Worker B<br/>app task + local data B"]
  W1 -. "Không có app data replication<br/>tự động từ manager Raft" .- W2
```

### 5.1. Manager quorum khác application data quorum

Ví dụ ba managers có thể chịu mất một manager mà vẫn giữ **quorum điều phối**, nhưng database đang chạy duy nhất trên worker-a có local disk bị hỏng thì **Raft manager quorum không khôi phục các hàng dữ liệu** của database đó.

Ngược lại, một replicated database với 3 data nodes có thể có application quorum tốt nhưng nếu toàn bộ Swarm managers mất quorum, việc cập nhật service/scheduling mới có thể bị hạn chế dù các containers đang chạy có thể tiếp tục phục vụ.

| Thuộc tính | Swarm managers/Raft | Database/storage cluster |
| --- | --- | --- |
| Đối tượng nhất quán | Cluster control-plane state | Application records/files/transactions |
| Replica là gì? | Manager Raft log/state | Data replicas, WAL/block/file copies |
| Quorum bảo vệ điều gì? | Raft leader/management decisions | Application writes/leader election tùy hệ thống |
| Đảm bảo dữ liệu task trên node mới? | **Không** | Chỉ khi replication/failover được thiết kế và hoạt động đúng |
| Backup cần gì? | Swarm manager state/cluster recovery theo Docs | App/DB-consistent data backups riêng |

### 5.2. Secrets/configs không thay thế persistent application data

Swarm có cơ chế **secrets** và **configs** phân phối dữ liệu cấu hình cho service tasks theo quyền cấp. Không dùng chúng để lưu các file database, uploads, user-generated content hoặc WAL. Chúng có lifecycle/size/rotation/permission model riêng, không phải hệ thống database hoặc volume replication.

Đặc biệt, việc một task mới nhận lại secret không chứng minh nó cũng nhận lại **business state** trước đây. Tách rõ **control plane** và **data plane**.

## 6. Storage dùng chung và các loại volume driver trong Swarm

Muốn một task mới ở node-b truy cập đúng state từng được sử dụng ở node-a, các nodes phải có **một đường dữ liệu hợp lệ** đến cùng dataset hoặc đến một replica phù hợp. Docker Engine không tự cung cấp bảo đảm này chỉ vì dịch vụ khai báo `volume`.

### 6.1. Local driver khác shared volume driver

| Lựa chọn | Nơi quản lý data | Có thể truy cập từ node khác? | Rủi ro cần thiết kế |
| --- | --- | --- | --- |
| `local` driver mặc định trên mỗi host | Disk/filesystem của từng Docker daemon | Không tự | Dữ liệu phân mảnh theo node, failover thấy volume mới |
| `local` driver cấu hình mount NFS/CIFS theo backend | Network filesystem do server quản lý | Có thể nếu **cùng remote export/share** | Network FS HA, ACL, locking, consistency, root-squash |
| Docker volume plugin external | Storage plugin/backend cung cấp | Phụ thuộc driver và config từng node | Plugin availability, credentials, attach/mount semantics |
| Swarm **cluster volume** qua driver hỗ trợ | Volume object được Swarm quản lý cùng plugin backend | Có điều kiện theo scope/sharing/driver | Provisioning, access semantics, attach/fencing và plugin maturity |
| Replicated database | DB nodes tự quản lý log/data copies | Có nếu DB replication hoạt động | Leader election, WAL/sync, split-brain, latency |
| Managed database/object storage | Dịch vụ ngoài Swarm | Theo network/identity/backend availability | Vendor/zone dependencies, RPO/RTO, API semantics |

Lưu ý: **volume driver báo `Scope=global` hoặc có access từ nhiều hosts cũng không tự chứng minh backend có replication, transaction consistency hoặc multi-writer an toàn**. Driver/interface và storage backend phải đáp ứng application contract.

### 6.2. Docker volume plugins

Docker Swarm cho phép service chỉ định volume driver và options; khi task được đặt lên node, **node đó cần có plugin/driver và quyền kết nối backend**:

```bash
# CÚ PHÁP MINH HỌA, driver và options là placeholders.
# Không chạy nếu chưa xác minh plugin/storage backend thực tế.
docker service create \
  --name example-state \
  --replicas 1 \
  --mount type=volume,source=shared-state,target=/data,volume-driver=VENDOR_DRIVER \
  example/app:1.0
```

Nếu node-b thiếu plugin hoặc credentials, task có thể không start vì mount/provisioning fail. Nếu plugin tạo một dataset **mới** theo mỗi node do config sai, tình trạng cũng tương tự local volume dù driver name trông như global.

Checklist cho plugin:

- Plugin đã được cài/cho phép trên **mọi eligible node** chưa?
- Driver có hỗ trợ đúng OS/CPU/storage backend và Engine version không?
- Volume name/ID có ánh xạ đến **một backend dataset duy nhất** hay phụ thuộc host?
- ReadWriteOnce, ReadWriteMany, access sharing và fencing có được thực thi thật không?
- Khi node chết không graceful, backend có detach/reattach an toàn trước khi writer B bắt đầu không?
- Có plugin credentials/secret rotation, network access và audit logs không?
- Backup, snapshots, consistency, encryption, disaster recovery và failure-domain mapping là gì?
- Plugin update/outage ảnh hưởng bao nhiêu workloads, có rollback không?

**Không đưa raw volume driver credentials vào image, Compose Git hoặc Docker logs**. Driver options có thể bị lộ trong service/volume metadata; quản lý secrets qua khả năng backend được hỗ trợ.

### 6.3. Swarm cluster volumes là tính năng có điều kiện, không phải phép màu

Docker Engine hỗ trợ **cluster volume options** như `scope`, `sharing`, `availability`, `group`, size requirements qua `docker volume create` ở những API/driver tương thích. Chẳng hạn CLI có các mức `--sharing` như `none`, `readonly`, `onewriter`, `all`, cùng scope `single`/`multi`.

**Nhưng:** không thể chỉ chạy `docker volume create --scope=multi --sharing=onewriter` trên driver `local` thông thường và giả định đã có replicated storage giữa hosts. Cần **cluster volume driver/plugin** hỗ trợ các semantics và setup tương ứng; option mô tả access contract, không tự tạo networked disk hoặc DB replication.

Một số thuật ngữ:

- `onewriter`: backend cần thực thi giới hạn writer như contract hỗ trợ; **không tự làm** database failover transaction-consistent.
- `readonly`: nhiều readers tùy driver/semantics; không phù hợp với application thực sự cần ghi.
- `all`: có thể cho phép multi-writer ở storage interface, nhưng ứng dụng vẫn cần **đồng bộ/concurrency control riêng**.
- `single`/`multi` là scope theo cluster volume spec; không được suy ra data sync policy chỉ từ từ khóa này.

Khi dùng cluster volumes, kiểm thử **attachment trên A rồi B, node failure, fencing, stale attachment, consistency, recovery time, plugin restarts** trước production. Nếu plugin không bảo đảm hoặc không được hỗ trợ trên phiên bản Swarm/OS cụ thể, dùng phương án external database/replication thích hợp.

### 6.4. NFS/SMB có thể chia sẻ file, nhưng cần backend HA

NFS/SMB/CIFS cung cấp file access qua mạng khi được cấu hình đúng. Hai nodes mount **cùng export/share** có thể thấy cùng files. Nhưng vẫn có nhiều câu hỏi:

- NFS server hoặc NAS có HA/replication không, hay trở thành **single point of failure**?
- Quyền UID/GID, NFS root-squash, SMB credentials, ACL và SELinux được quản lý thế nào?
- Mất mạng/tạm dừng I/O dẫn đến timeout, hung tasks hoặc stale file handles ra sao?
- Filesystem locking, caching, close-to-open semantics và fsync/durability có đáp ứng app không?
- Có multi-writer với concurrent modification? Ứng dụng có hỗ trợ không?
- Snapshot/backup có **consistent với database** đang ghi không?
- Dữ liệu có được mã hóa at rest/in transit và giới hạn network access không?

**Đặc biệt:** Không chuyển PostgreSQL data directory/SQLite write-heavy DB lên NFS chỉ vì “hai nodes đọc được cùng `/data`” mà chưa xác minh đầy đủ contract của DB và NFS implementation. Multi-writer vào một data directory bởi hai DB servers độc lập có thể làm hỏng dữ liệu.

### 6.5. Block storage reattach khác replication

Một managed block volume có thể chỉ được attach vào **một node ở một thời điểm**, hỗ trợ detach/reattach khi node thay đổi. Điều đó hữu ích cho single-writer app có quyền truy cập storage, nhưng:

- Việc reattach có thể mất thời gian và phụ thuộc storage API/network/zone.
- Node cũ mất liên lạc chưa chắc đã thôi ghi; cần **fencing** trước khi writer mới khởi động.
- Cross-zone attach có thể không được hỗ trợ; volume bền vững vẫn có availability giới hạn.
- Replication/snapshot/backup là thuộc tính **backend**, không phải của Swarm task migration.

Với database, một block device mount lại không tự xử lý transaction recovery hoặc DB leader election. Storage mà task mới truy cập phải **đúng dataset và không có hai writers độc lập**.

## 7. Những chiến lược kiến trúc thường phù hợp

Chọn storage bằng **yêu cầu dữ liệu và availability**, không chọn bằng mong muốn “tăng `replicas` bao nhiêu”.

### 7.1. Pattern A — Stateless service và state ở ngoài Swarm

```mermaid
flowchart LR
  LB["Swarm VIP / routing mesh"] --> API1["API task, node-a"]
  LB --> API2["API task, node-b"]
  LB --> API3["API task, node-c"]
  API1 --> DB[("Managed/replicated DB")]
  API2 --> DB
  API3 --> DB
  API1 --> OBJ[("Object storage / blob API")]
  API2 --> OBJ
  API3 --> OBJ
```

Đây thường là lựa chọn dễ vận hành nhất cho web/API:

- Tasks API giữ **không có business state bền vững trong writable layer**.
- Uploads đưa vào object storage; database records nằm trong DB tier có cơ chế backup/HA riêng.
- Cache hoặc temp files có thể nằm ở node-local volume/tmpfs **nếu chấp nhận mất**.
- Service endpoint, IAM, TLS, network egress, retries/backoff và connection pooling được cấu hình cho mọi node.
- Khi task được đặt ở node mới, nó **gọi lại cùng backend**, không cần “copy local volume”.

**Giới hạn:** External DB/object storage có thể gặp outage; cần RPO/RTO, consistency, backup và phân vùng mạng phù hợp. Stateless app giúp di chuyển task nhưng không tự tạo HA cho backend.

### 7.2. Pattern B — Single-node state và placement constraint

Một service stateful nhỏ có thể được **ghim** vào node đang có local volume, chấp nhận rằng nếu node đó mất, service sẽ unavailable cho đến khi node/phần data được khôi phục.

```text
Node-a: data volume gốc
  ↑
Swarm service replicas=1
  placement constraint chỉ cho node-a (hoặc node có storage thực sự phù hợp)
```

Ưu điểm: đơn giản, tránh vô tình start một database mới trên node khác. Hạn chế: **không có automatic failover** nếu storage không sẵn sàng ở node khác. Nếu node-a bị drain, task có thể ở `Pending` vì không còn node phù hợp, thay vì chạy nhầm dữ liệu rỗng.

**Chỉ là trade-off có kiểm soát**, không được gọi là multi-node HA. Cần backup và kế hoạch khôi phục sang node khác có dữ liệu.

### 7.3. Pattern C — Shared storage với một writer

Một workload có thể dùng một network/cluster volume được backend bảo đảm **single-writer attach, detach/re-attach và fencing**, để task mới tiếp tục trên node khác.

```text
Node A task (writer) ── mount ──┐
                               ├── One dataset do storage backend quản lý
Node B task (replacement) ─────┘

Điều kiện: không cho A và B ghi đồng thời;
storage/cluster phải xác nhận ownership và fencing.
```

Nếu backend không bảo đảm writer exclusivity trong network partition, đây là rủi ro **split-brain**. Nếu một node thất bại, mount có thể yêu cầu recovery filesystem/app; không đồng nghĩa zero downtime.

### 7.4. Pattern D — Database/application replication

Một database cluster có primary/replicas hoặc consensus-based replication riêng. Mỗi DB node có **data volume riêng**, replication diễn ra ở tầng DB với WAL/log/protocol, không phải hai PostgreSQL masters dùng chung một data directory:

```mermaid
flowchart LR
  APP["API tasks trên Swarm"] --> PROXY["DB proxy / stable endpoint"]
  PROXY --> P[("DB primary<br/>volume A")]
  P -->|"WAL / app replication"| R1[("DB replica B<br/>volume B")]
  P -->|"WAL / app replication"| R2[("DB replica C<br/>volume C")]
```

Cần leader election, fencing, promotion, replication slot/WAL retention, health/role checks, RPO và read/write routing. Swarm có thể chạy các processes, nhưng **không tự biết đâu là DB primary hợp lệ** chỉ nhờ `replicas=3`. Với workloads quan trọng, managed DB hoặc hệ thống DB orchestration chuyên biệt có thể giảm nhiều rủi ro.

### 7.5. Pattern E — Khôi phục từ backup thay vì failover tức thì

Nếu RTO vài giờ và RPO một ngày được chấp nhận, có thể lưu local volume trên một node và có **backup application-consistent ngoài host**, rồi restore có kiểm chứng sang node mới khi cần. Đây là **disaster recovery**, không phải tự động HA.

Một kế hoạch restore phải có dữ liệu + image/runtime version + secrets + network/IAM + app schema + validation. Volume backup nằm trên cùng ổ/host cũ không bảo vệ khỏi mất node.

### 7.6. Ma trận chọn chiến lược

| Trường hợp | Ưu tiên xem xét | Tránh |
| --- | --- | --- |
| API stateless, có database | Managed/replicated DB + object storage | File upload trong API writable layer |
| File upload/binary artifacts | Object storage hoặc shared FS có contract rõ | Volume `local` cùng tên trên nhiều nodes rồi mong auto sync |
| Single-node dev/test DB | Local volume + constraint, backups nếu data cần giữ | Quảng bá là HA khi node down |
| Production transactional DB | DB-native replication/managed HA + backup/PITR | Scale `postgres` replicas 3 trên cùng data directory |
| Cache có thể mất | tmpfs/node-local cache với graceful warmup | Đánh đổi phức tạp replicated storage không cần thiết |
| Single-writer app cần move host | Cluster/shared volume có fencing/reattach, test DR | Mount shared block RW từ hai hosts cùng lúc |
| Highly available files | Shared filesystem/backend có HA, locking/consistency | NFS single server không có backup rồi gọi là HA |
| Stateless batch workers | External queue/object store, idempotency/deduplication | Chứa job progress chỉ trong task layer |

## 8. Scheduling, node availability và giới hạn của placement

Swarm manager chọn nơi chạy tasks dựa vào node availability, resource reservations, placement constraints/preferences và trạng thái cluster. Nhưng **scheduler không chứng minh dataset ở node đó đã đúng**. Vì vậy cần kết hợp placement với **storage preflight và application-level readiness**.

### 8.1. Placement constraints là điều kiện bắt buộc

Ví dụ node-a được operator xác nhận có một local volume riêng biệt cho lab, gắn node label:

```bash
# CHỈ LÀ VÍ DỤ - thay LAB_NODE_A bằng node thật đã được phê duyệt.
# Lệnh node update thay đổi cluster metadata, không chạy trên production để học.
docker node update --label-add storage.demo=local LAB_NODE_A
```

Service có thể giới hạn:

```bash
docker service create \
  --name demo-pinned \
  --constraint 'node.labels.storage.demo==local' \
  --replicas 1 \
  --mount type=volume,source=demo-pinned-data,target=/data \
  busybox:1.36 sh -c 'sleep 3600'
```

**Cảnh báo quan trọng:** Nếu **nhiều nodes cùng** có label `storage.demo=local`, constraint **không ghim** task vào đúng node-a. Label nên biểu diễn **điều kiện data availability thực sự**, không đơn thuần là “node này có disk”. Với local volume không shared, nếu chỉ một node sở hữu data, ràng buộc cụ thể hơn có thể dùng `node.hostname==NODE_A` hoặc một unique dataset-owner label do hệ thống kiểm soát.

**Ghim node chỉ giảm khả năng chạy nhầm volume**, không mang data theo node. Nếu node bị mất, service có thể chờ `Pending` cho đến khi node quay lại hoặc dữ liệu được phục hồi trên node khác và constraints được cập nhật.

### 8.2. Placement preferences chỉ là ưu tiên phân bổ

Trong Swarm, `placement.preferences` kiểu `spread` phân bổ tasks theo một node label. Đây là **soft preference**, không phải cam kết mỗi task ở node có đúng dataset. Một node không có label trong spread preference vẫn có thể nhận tasks theo chính sách scheduler.

Ví dụ minh họa:

```yaml
deploy:
  placement:
    preferences:
      - spread: node.labels.zone
```

Thiết kế này hữu ích cho stateless workloads cần trải rộng zones, nhưng **không đủ** cho DB single-writer với local volume. Kết hợp hard constraints và storage readiness khi có ràng buộc stateful.

### 8.3. `Active`, `Pause`, `Drain` tác động đến tasks, không di chuyển disks

| Node availability | Hành vi scheduling tổng quan | Có di chuyển data local không? |
| --- | --- | --- |
| `Active` | Có thể nhận service tasks mới | Không |
| `Pause` | Không nhận tasks mới; tasks đang chạy có thể tiếp tục | Không |
| `Drain` | Ngừng chạy service tasks trên node và reschedule ở node đủ điều kiện | **Không** |

Trong bảo trì, `docker node update --availability drain NODE_A` có thể khiến task stateful dừng trên A rồi được tạo trên B nếu đủ constraints. Nếu data còn ở local volume A, việc drain **không** đồng bộ nó.

**Không dùng drain làm bước kiểm chứng dữ liệu trên production** nếu chưa có backup, application quiesce, storage migration hoặc xác nhận backend shared. Đó là thao tác cluster-affecting, có thể gây outage cho các services khác trên node.

### 8.4. Khi node cũ trở lại, Swarm không nhất thiết rebalance

Docker Docs mô tả Swarm **không tự buộc mọi task quay lại nodes vừa được thêm/trở lại** chỉ để cân bằng lại phân bố. Điều đó có nghĩa:

```text
node-a mất liên lạc → task mới lên node-b
node-a hoạt động lại → task đang chạy trên node-b có thể tiếp tục ở node-b
```

Nếu A có data cũ và B bắt đầu ghi dataset khác, bây giờ **hai bản data đã phân kỳ**. Không nên tự động “chuyển task lại A” hoặc merge directory bằng `rsync` khi database vẫn có writes. Cần reconcile data bằng backup/replication/application-specific recovery, xác định **source of truth** trước.

### 8.5. `docker service update --force` không phải data migration tool

`docker service update --force SERVICE` tạo task mới dù cấu hình không đổi, thường dùng để buộc restart/rolling update. Nó **có thể gây gián đoạn** và vị trí task sau update phụ thuộc scheduler/constraints. Nó không chép data từ volume node cũ sang node mới.

Chỉ dùng cho **lab riêng có dữ liệu giả** hoặc một change có runbook và xác nhận storage source. Không dùng để “sửa DB rỗng” khi chưa biết task đang nằm đâu.

## 9. Cấu hình Swarm service và Docker Stack với data-aware placement

### 9.1. `docker service create --mount`: tên volume không có phạm vi toàn cluster

Ví dụ dùng **local volume** cùng host:

```bash
# Chỉ dùng cho lab hoặc sau khi đã có kế hoạch storage.
docker service create \
  --name notes_state \
  --replicas 1 \
  --constraint 'node.hostname==LAB_NODE_A' \
  --mount type=volume,source=notes_state_data,target=/data \
  busybox:1.36 sh -c 'sleep 3600'
```

`node.hostname==LAB_NODE_A` là placeholder, **không chạy** nếu chưa thay bằng `docker node ls` và xác nhận daemon. Nếu `LAB_NODE_A` không tồn tại hoặc bị drain, task có thể ở `Pending`; điều đó **không phải lỗi volume mất data**.

Nếu đổi constraint sang B mà vẫn dùng `source=notes_state_data`, Swarm có thể tạo một volume cùng tên tại B. Dùng inspect trên **mỗi node** để chứng minh source, không suy từ service spec.

### 9.2. Docker Stack/Compose: `deploy` mới mô tả scheduling

Ví dụ file `stack.yml` **để phân tích**, dùng image placeholder/giá trị node label giả:

```yaml
version: "3.8"

services:
  file-worker:
    image: example/file-worker:1.0
    volumes:
      - filedata:/var/lib/worker
    deploy:
      replicas: 1
      placement:
        constraints:
          - node.labels.dataset.worker==ready
      restart_policy:
        condition: on-failure

volumes:
  filedata:
    driver: local
```

Mục đích của label `dataset.worker==ready` là **chỉ scheduler một tập eligible nodes**, nhưng nếu nhiều nodes có label này với **local driver**, data **không** tự shared. `ready` phải phản ánh **đúng backend identity**, không phải lời hứa storage HA.

Khi dùng Docker CLI:

```bash
# CHỈ minh họa câu lệnh; không chạy trên production hoặc image placeholder.
docker stack deploy -c stack.yml labstack
```

`docker stack deploy` là lệnh quản lý cluster, cần thực thi trên manager (hoặc Docker context cho phép quản lý manager). Theo Docker Docs, **Stack deploy sử dụng subset/legacy Compose file version 3**, không tương thích đầy đủ với mọi tính năng của Compose Specification hiện đại. Một số keys có thể bị ignore hoặc unsupported; **đọc warnings/inspect runtime spec**, không giả định `docker compose up` và `docker stack deploy` triển khai giống nhau.

### 9.3. `docker compose up` không triển khai Swarm service

`docker compose up` tạo các containers trên Docker daemon/context mà Compose đang sử dụng. Nó **không tự schedule service tasks khắp Swarm** chỉ vì Engine đã bật Swarm mode.

| Lệnh | Đối tượng chính | Ảnh hưởng với storage |
| --- | --- | --- |
| `docker run` | Standalone container trên một Engine | Mount local theo daemon được chọn |
| `docker compose up` | Compose project local trên Engine được chọn | Container/volume cùng daemon, không Swarm scheduling |
| `docker service create` | Swarm service/task scheduling | Mount được tạo trên **node thực thi task** |
| `docker stack deploy` | Một tập Swarm services từ stack file | Mount/resources chịu stack/runtime Swarm semantics |

Vì vậy trước khi chuyển từ Compose single-host sang Swarm multi-host, phải rà soát **path, volumes, secrets, networks, image registry/digest, health/updates và data lifecycle**. Một Compose file đang chạy ổn trên một Docker host **không đủ** làm thiết kế storage cluster.

### 9.4. `deploy.replicas` không làm database trở thành cluster

```yaml
# ANTI-PATTERN: đây không phải cấu hình PostgreSQL HA hợp lệ.
services:
  db:
    image: postgres:17-alpine
    volumes:
      - dbdata:/var/lib/postgresql/data
    deploy:
      replicas: 3
volumes:
  dbdata: {}
```

Ba replicas PostgreSQL có thể chạy:

- Trên nhiều nodes, mỗi node có một `dbdata` local **khác nhau**, không có logical replication.
- Trên cùng node, nhiều containers có thể cố ghi vào **cùng local data directory**, nguy cơ corruption.
- Với shared volume driver, cả ba có thể cùng cố ghi một cluster data directory nếu không có ownership/fencing.

**Không triển khai đoạn anti-pattern này.** DB HA phải do DB topology/controller/managed service quản lý, với **data replicas riêng**, điều phối primary/replica và split-brain prevention.

### 9.5. Volume naming của Stack không tương đương shared dataset

Tên volume được Stack tạo có thể có stack prefix tùy cú pháp/`external`/`name` và phiên bản, nhưng kể cả mọi nodes hiển thị một tên như `labstack_filedata`, driver `local` vẫn là **node-scoped**. Định nghĩa:

```yaml
volumes:
  filedata:
    driver: local
```

không có nghĩa “Swarm tạo một volume replicated cho stack”. Muốn shared storage, phải cấu hình **backend/driver thực sự hỗ trợ** và xác minh attach/consistency trên nhiều nodes.

### 9.6. Image/registry và dữ liệu là hai vấn đề riêng

Khi task chuyển node, node mới phải có image đúng digest hoặc pull được từ registry. Nếu thiếu registry access, task có thể fail trước khi mount volume. Ngược lại, nếu image kéo được và container chạy thành công, **dữ liệu vẫn có thể rỗng**.

Quy trình preflight cần kiểm tra đồng thời **image provenance/digest**, node platform, volume identity, secret/IAM, network và readiness. Tránh dùng `latest` cho stateful workloads vì update image/DB major version có thể làm phục hồi dữ liệu cũ không tương thích.

## 10. Quan sát task placement và nguồn storage thật

Các lệnh sau dành cho **Swarm cluster do bạn được phép quan sát**. `docker service`/`docker node` thường cần context có quyền quản lý manager. Lệnh inspect toàn bộ có thể làm lộ endpoint, credentials trong environment và mount paths; chỉ lấy trường cần thiết.

### 10.1. Bắt đầu từ manager

```bash
docker context show
docker info --format 'Swarm={{.Swarm.LocalNodeState}}'
docker node ls
docker service ls
docker service ps --no-trunc SERVICE_NAME
```

Trong `docker service ps`, chú ý `NAME`/task slot, `NODE`, `DESIRED STATE`, `CURRENT STATE`, `ERROR` và history những tasks đã bị thay thế. Task có thể có hậu tố task ID mới sau update/recreate, dù service name/slot trông giống.

### 10.2. Xem service spec trước khi giải thích dữ liệu

```bash
docker service inspect SERVICE_NAME --pretty

docker service inspect SERVICE_NAME \
  --format '{{json .Spec.TaskTemplate.ContainerSpec.Mounts}}'

docker service inspect SERVICE_NAME \
  --format '{{json .Spec.TaskTemplate.Placement}}'
```

Các fields này cho biết **mong muốn** mount và placement, không chứng minh node đang có data thật. Tùy Docker version/driver, cấu trúc JSON có thể khác hoặc rỗng khi service không dùng mount.

### 10.3. Đến đúng node chạy task

Sau khi xác định `NODE` từ service ps, truy cập **Docker daemon của node đó bằng kênh được cấp quyền**. Không giả định `docker ps` trên manager liệt kê containers của workers khác.

```bash
# Trên Docker daemon của NODE đã xác định:
docker ps --filter label=com.docker.swarm.service.name=SERVICE_NAME

docker container inspect CONTAINER_ID \
  --format '{{json .Mounts}}'

docker volume ls
docker volume inspect ACTUAL_VOLUME_NAME
```

Trên container `.Mounts`, các trường `Type`, `Name`, `Driver`, `Source`, `Destination`, `RW` giúp chỉ rõ volume/bind đang được gắn. `Source` đối với `local` volume thường là đường dẫn **thuộc node đó**; đường dẫn tương tự trên node khác không đồng nghĩa shared backing store.

### 10.4. Kiểm tra node-b riêng

Nếu task chuyển từ A sang B, thực hiện inventory **ở cả hai nodes** nếu vẫn được phép và có thể kết nối:

| Kiểm tra | Node A (trước/cũ) | Node B (mới) |
| --- | --- | --- |
| Có volume name tương ứng? | Có/không | Có/không |
| Volume driver/scope | `local` hay plugin | `local` hay plugin |
| Volume mountpoint/backend ID | A | B |
| Data fingerprint/version | Kiểm qua app/DB tool | Kiểm qua app/DB tool |
| Last write timestamp / transaction ID | Theo app/DB | Theo app/DB |
| Có service khác đang dùng? | Inspect mounts | Inspect mounts |
| Backup/restore record | Có/không | Có/không |

Không ghi `ls -la /var/lib/docker/volumes/...` rồi tuyên bố có quyền xóa/sửa các Docker-managed directories. Hãy dùng Docker volume APIs và **application-level checks**. Với database, kiểm tra system identifier, cluster ID, schema/migration version và transaction consistency bằng công cụ DB phù hợp, không chỉ so file size.

### 10.5. `docker service logs` có giới hạn

```bash
docker service logs --tail 100 SERVICE_NAME
```

Lệnh này hữu ích khi logging driver/service mode hỗ trợ. Nó **không thay thế** logs của storage plugin, Docker daemon trên node, NFS server, cloud disk API hoặc database WAL. Khi task gặp lỗi mount, `docker service ps --no-trunc` thường cung cấp error hint, nhưng cần thêm node/driver logs để xác định chính xác.

## 11. Bài thực hành A — Task được recreate trên cùng node, local volume còn

Bài lab đầu tiên **không yêu cầu hai nodes**. Nó chứng minh named volume `local` tồn tại ngoài vòng đời một task/container khi task mới được tạo **trên cùng Docker host**. Mọi file được tạo đều là **dữ liệu giả**; không dùng database, không tạo host bind mounts, không chạy privileged containers.

### 11.1. Điều kiện trước khi làm

- Bạn có một **Swarm lab** đã được thiết lập riêng (một manager có quyền quản trị là đủ). Không tự `docker swarm init`/`leave` trên production node để thực hành.
- Docker Engine/Linux worker có thể pull `busybox:1.36`. Không dùng Docker Desktop production profile/remote context ngoài phạm vi được cho phép.
- Node được chọn chưa có volume `swarm10_a_data` chứa dữ liệu khác; service name `swarm10_a` chưa tồn tại.
- Các lệnh `docker service ...` cần chạy qua **manager context**; `docker ps`/`docker exec` thực hiện trên **node được đặt task**.

Preflight trên manager:

```bash
docker context show
docker info --format 'Swarm={{.Swarm.LocalNodeState}}'
docker node ls
docker service ls
```

Chọn một **eligible lab node** và ghi chính xác hostname của nó:

```bash
# Sửa giá trị bằng hostname thực từ docker node ls của lab.
LAB_NODE_A=lab-worker-a
```

Không để nguyên `lab-worker-a` nếu không có node đó. Trên node A, dùng `docker volume ls --filter name=swarm10_a_data` để chắc chắn volume name không thuộc workload khác; trên manager kiểm tra `docker service ls` chưa có `swarm10_a`.

### 11.2. Tạo service chỉ eligible trên node A

Trên manager:

```bash
docker service create \
  --name swarm10_a \
  --replicas 1 \
  --constraint "node.hostname==$LAB_NODE_A" \
  --mount type=volume,source=swarm10_a_data,target=/data \
  busybox:1.36 sh -c 'sleep 3600'
```

Xem task được chọn ở đâu:

```bash
docker service ps --no-trunc swarm10_a
docker service inspect swarm10_a \
  --format '{{json .Spec.TaskTemplate.ContainerSpec.Mounts}}'
```

**Chỉ tiếp tục** nếu một task `Running` ở đúng node A. Nếu task `Pending`, có lỗi image pull, node constraints hoặc capacity, hãy xem `service ps --no-trunc` thay vì sửa constraints để task chạy nhầm node.

### 11.3. Ghi marker vào volume trên A

Trên **daemon của node A**, chọn đúng container của service:

```bash
docker ps --filter label=com.docker.swarm.service.name=swarm10_a
```

Đọc container ID thật từ kết quả, thay `CONTAINER_ID_A`:

```bash
docker exec CONTAINER_ID_A sh -c \
  'printf "persisted-on-node-a\n" > /data/marker.txt; cat /data/marker.txt'

docker container inspect CONTAINER_ID_A \
  --format '{{json .Mounts}}'

docker volume inspect swarm10_a_data \
  --format 'Name={{.Name}} Driver={{.Driver}} Scope={{.Scope}}'
```

Kỳ vọng `.Mounts` ghi `Type=volume`, `Destination=/data`, `Name=swarm10_a_data` theo local driver; marker chỉ là một file text demo.

### 11.4. Buộc recreate riêng service lab

Trên manager, **chỉ với service lab bạn vừa tạo**:

```bash
docker service update --force swarm10_a
docker service ps --no-trunc swarm10_a
```

`--force` là một thao tác làm restart/recreate task, **không dùng để kiểm chứng volume production**. Chờ task mới `Running` trên node A và ghi nhận **task/container ID khác**. Trên node A, tìm container ID mới:

```bash
docker ps --filter label=com.docker.swarm.service.name=swarm10_a
```

Thay `NEW_CONTAINER_ID_A`:

```bash
docker exec NEW_CONTAINER_ID_A cat /data/marker.txt
```

**Kết quả kỳ vọng:** `persisted-on-node-a`. Dữ liệu tồn tại vì **local named volume `swarm10_a_data` vẫn trên cùng node**, không phải vì Swarm đã copy layer của container cũ.

### 11.5. Tại sao đây chưa phải HA?

Trong lab A, bạn đã dùng **hard constraint** để task không đi sang host khác. Điều này bảo vệ kiểm chứng local volume nhưng làm service phụ thuộc node A. Nếu node A không còn phù hợp, service có thể ở `Pending`; không có node dự phòng tự nhận **cùng data**.

Bạn vừa chứng minh **persistence qua task replacement trên cùng node**, không chứng minh dữ liệu có thể chuyển qua node khác, host failure recovery hoặc zero data loss.

### 11.6. Cleanup an toàn

Trên manager, sau khi xác minh đúng service owner:

```bash
docker service inspect swarm10_a --pretty

# Chỉ xóa service lab đã được xác nhận là do bạn tạo.
docker service rm swarm10_a
```

Named volume `swarm10_a_data` **thường còn** trên node A. Dùng `docker volume inspect` trên A để xác minh, không xóa bằng `volume prune`. Nếu chắc chắn muốn hủy đúng volume dummy:

```bash
# Chỉ xem như thao tác cuối sau khi xác nhận owner/backup:
# docker volume rm swarm10_a_data
```

Giữ volume cũng được nếu bạn muốn quan sát lại. Không dùng `docker system prune` để xóa một resource test không rõ scope.

## 12. Bài thực hành B — Task chuyển A → B, local volume không đi theo

Lab B cần **ít nhất hai Linux Swarm nodes** A và B thuộc một **Swarm thử nghiệm riêng**. Mục tiêu không phải cố tạo cluster HA, mà là thấy trên hai nodes có thể tồn tại **cùng volume name nhưng khác bytes**.

### 12.1. Điều kiện an toàn nghiêm ngặt

- Không dùng production/staging có state thật; không drain một node đang chạy workload khác.
- Cả hai nodes đang `Ready` và `Active`, pull được `busybox:1.36`, có Docker access phù hợp.
- Hai nodes **chưa có** local volume `swarm10_b_data` và manager **chưa có** service `swarm10_b`.
- Không dùng shared mount/plugin; backend của hai volumes là **local driver**, không phải NFS được preconfigured.
- Biết truy cập manager để thay service constraint, và truy cập **từng node** để dùng `docker exec`/inspect.

Trên manager:

```bash
docker context show
docker node ls
docker service ls
```

Trên **từng node A và B** (không phải chỉ manager):

```bash
docker volume ls --filter name=swarm10_b_data
```

Nếu volume đã tồn tại, **không tiếp tục với tên đó** và không xóa nó; chọn một tên mới cho cả lab. Nếu B thiếu tài nguyên/điều kiện, chẩn đoán node availability trước khi thực hành.

### 12.2. Tạo task lần đầu chỉ trên A

Trên manager, đặt tên node thật:

```bash
LAB_NODE_A=lab-worker-a
LAB_NODE_B=lab-worker-b
```

Thay hai giá trị trên theo `docker node ls`. Sau đó:

```bash
docker service create \
  --name swarm10_b \
  --replicas 1 \
  --constraint "node.hostname==$LAB_NODE_A" \
  --mount type=volume,source=swarm10_b_data,target=/data \
  busybox:1.36 sh -c 'sleep 3600'

docker service ps --no-trunc swarm10_b
```

Xác minh task `Running` trên **A**. Trên A, lấy container ID mới:

```bash
docker ps --filter label=com.docker.swarm.service.name=swarm10_b
```

Thay `CONTAINER_ID_A` bằng giá trị thực:

```bash
docker exec CONTAINER_ID_A sh -c \
  'printf "this-file-was-written-on-node-a\n" > /data/node-origin.txt'

docker exec CONTAINER_ID_A cat /data/node-origin.txt
docker volume inspect swarm10_b_data
```

Nếu marker chưa ghi được, dừng điều tra nguyên nhân trên A; **đừng** vội chuyển node và quy kết dữ liệu mất.

### 12.3. Chuyển placement sang node B (chỉ service lab)

Trên manager:

```bash
# Thao tác này làm task được thay thế; tuyệt đối không dùng với DB production.
docker service update \
  --constraint-rm "node.hostname==$LAB_NODE_A" \
  --constraint-add "node.hostname==$LAB_NODE_B" \
  swarm10_b

docker service ps --no-trunc swarm10_b
```

Chờ task mới `Running` ở **node B**. Đây là thay đổi **placement constraint có chủ đích**, không phải Swarm “tự copy storage” sang B. Nếu task không chạy, đọc `ERROR`, kiểm tra image/permissions/capacity; **không** ép service chạy privileged hay bật mở host paths.

### 12.4. Kiểm tra dataset trên B

Trên daemon **node B**:

```bash
docker ps --filter label=com.docker.swarm.service.name=swarm10_b
docker volume ls --filter name=swarm10_b_data
docker volume inspect swarm10_b_data
```

Thay `CONTAINER_ID_B` bằng container ID chạy trên B:

```bash
docker exec CONTAINER_ID_B sh -c '
  if test -f /data/node-origin.txt; then
    echo "UNEXPECTED: inspect storage; do not assume local isolation"
    cat /data/node-origin.txt
  else
    echo "EXPECTED: node-b local volume has no marker from node-a"
  fi
'
```

**Kỳ vọng trên local driver mới/rỗng ở B:** Không có marker từ A. B có **volume cùng tên nhưng khác instance**. Đây là kết quả chính của bài.

Nếu marker có ở B, **không kết luận Swarm đã replication**: có thể bạn đang thực sự dùng shared storage, đã từng tạo dữ liệu từ trước, đang kiểm tra sai node/context hoặc vô tình mount cùng remote backend. Cần xác minh `.Mounts`, driver, node identity và source trước khi diễn giải.

### 12.5. Xác minh volume A vẫn chứa marker

Task cũ trên A có thể đã bị loại khỏi service, nhưng named volume vẫn tồn tại. Trên **daemon node A**:

```bash
docker volume inspect swarm10_b_data

# Đọc volume lab trên A bằng một container tạm, mount READ-ONLY.
docker run --rm \
  --mount type=volume,source=swarm10_b_data,target=/data,readonly \
  busybox:1.36 cat /data/node-origin.txt
```

Kỳ vọng: `this-file-was-written-on-node-a`. Kết quả cho thấy dữ liệu A **không biến mất** chỉ vì task hiện đang chạy ở B; nó **không được gắn tự động ở B**. Đây là khác biệt giữa **data loss** và **data inaccessible from new placement**.

Một ứng dụng thật cần xác định dataset nào là nguồn sự thật trước khi restore/replicate; không đơn thuần copy files khi database vẫn ghi.

### 12.6. Nếu làm thêm một phép ghi ở B thì sao?

Trên node B trong container lab hiện tại, chỉ với dummy data:

```bash
docker exec CONTAINER_ID_B sh -c \
  'printf "this-file-was-written-on-node-b\n" > /data/node-origin.txt'
```

Giờ hai local volumes có **cùng filename** nhưng **khác contents**. Đây là mô phỏng hiện tượng **split datasets** sau failover nếu mỗi node bắt đầu nhận writes độc lập. Với ứng dụng production, sự phân kỳ có thể không thể merge tự động, đặc biệt với databases.

### 12.7. Cleanup

Trên manager, sau khi xác nhận owner:

```bash
docker service inspect swarm10_b --pretty
docker service rm swarm10_b
```

Volume `swarm10_b_data` có thể còn **ở cả hai nodes**. Mỗi daemon có lifecycle riêng; `service rm` **không phải lệnh xóa volume trên cả cluster**. Nếu cần xóa dữ liệu dummy lab, xác minh độc lập trên A/B, không dùng `volume prune`:

```bash
# Trên node A, sau khi xác nhận không còn dữ liệu cần giữ:
# docker volume rm swarm10_b_data
#
# Trên node B, sau khi xác nhận không còn dữ liệu cần giữ:
# docker volume rm swarm10_b_data
```

Không dùng `docker swarm leave`, `node drain` hay thao tác dọn cluster khác để cleanup một bài lab. Hoạt động service/người dùng khác không nằm trong phạm vi bài học.

### 12.8. So sánh hai bài lab

| Tiêu chí | Lab A: recreate trên cùng node | Lab B: chuyển A → B |
| --- | --- | --- |
| Nơi task mới chạy | Node A | Node B |
| Docker local volume | Cùng instance trên A | Instance khác trên B |
| Marker ghi tại A | **Còn đọc được** | **Không tự xuất hiện** tại B |
| Volume cũ trên A | Giữ nguyên | Có thể vẫn còn dù task rời A |
| Chứng minh HA data | Không | Không; minh họa hạn chế Swarm |
| Giải pháp tiếp theo | Backup và dự phòng theo yêu cầu | Shared/replicated storage hoặc external state |

## 13. Bài thực hành C — Thiết kế failover cho một ứng dụng có state

Đây là **bài thực hành phân tích**, không cần Swarm cluster thật, không thao tác database hay xóa node. Mục tiêu là buộc người học phân biệt **task availability** với **data availability**.

### 13.1. Đề bài

Hệ thống xử lý hóa đơn có:

```text
Swarm: manager-1, manager-2, manager-3
Workers: worker-a, worker-b
Service: invoice-api (replicas=2)
Service: invoice-db (replicas=1)
Database: PostgreSQL 17
Mount: dbdata:/var/lib/postgresql/data
Volume driver: local (mặc định)
```

Hóa đơn `INV-100` được ghi khi DB task ở `worker-a`. Sau đó `worker-a` mất điện. Swarm có quorum managers nên tạo một DB task mới trên `worker-b`, volume local `dbdata` trên B không chứa `INV-100`.

### 13.2. Câu hỏi thiết kế

1. Tại sao manager quorum không giúp khôi phục `INV-100`?
2. Nếu `invoice-db` báo `Running` trên B, API có thể gặp những kiểu lỗi dữ liệu nào?
3. Nếu B tự bootstrap database trống với cùng database name/user/password, điều gì khiến lỗi khó phát hiện?
4. Có nên giữ service ở `Pending` thay vì khởi động một cluster database mới không? Trong điều kiện nào?
5. Nếu worker-a quay lại và DB A có bản `INV-100`, còn B nhận thêm `INV-101`, cách nào xác định **source of truth**?
6. Đề xuất ba kiến trúc thay thế: managed DB; DB replication; backup/restore theo RPO/RTO.
7. Nếu dùng shared block volume single-writer, cần fencing và storage recovery gì?
8. Positive test/negative test nào chứng minh trạng thái database đúng sau failover?

### 13.3. Một phương án đề xuất

Với transactional invoices, nên tách `invoice-db` thành **managed PostgreSQL hoặc cluster PostgreSQL được vận hành với replication/failover riêng**. API trở thành stateless Swarm service; kết nối DB endpoint bằng TLS và role ít quyền. Database chịu trách nhiệm WAL/replication, backups/PITR và failover. Swarm chỉ đảm nhiệm scheduling của các API tasks.

Nếu tổ chức **buộc phải chạy DB trong Swarm**, cần một DB failover controller/proxy, quorum/fencing, data volumes riêng, backup/PITR, monitoring và kiểm chứng database identity. `docker service scale invoice-db=3` **không thể thay thế** kiến trúc đó.

### 13.4. Thang kiểm tra câu trả lời

| Mức độ đạt | Bằng chứng |
| --- | --- |
| Chưa đạt | “Swarm tự lưu data ở mọi node vì có manager Raft” |
| Cơ bản | Phân biệt local volume trên A và B, không coi task Running là data đúng |
| Khá | Đề xuất constraints hoặc backend shared, có backup và RPO/RTO |
| Tốt | Chọn DB replication/managed storage, fencing, failover validation |
| Rất tốt | Có plan xử lý network partition, stale writes, promotion, recovery và negative tests |

## 14. Consistency, writer ownership và split-brain

Sự cố đáng sợ nhất của stateful service không hẳn là “node mới không có file”, mà là **hai nơi cùng chấp nhận writes độc lập** hoặc **hai processes cùng ghi một data directory**. Trong cả hai trường hợp, mỗi task có thể báo `healthy` nhưng dữ liệu cuối cùng không nhất quán.

### 14.1. Phân biệt ba vấn đề khác nhau

| Vấn đề | Ví dụ | Hậu quả |
| --- | --- | --- |
| **Data unavailable** | Node-b không truy cập được volume A | Service fail/pending hoặc phải restore |
| **Data divergence** | Node A và B có local volumes khác nhau, đều nhận writes | Datasets phân nhánh, khó reconcile |
| **Concurrent corruption** | Hai DB servers cùng ghi shared PostgreSQL data dir | Dữ liệu/metadata có thể bị hỏng |

Một hệ thống có thể vừa **available** vừa **sai dữ liệu** nếu healthcheck chỉ kiểm tra TCP port hoặc process status.

### 14.2. Network partition khiến failover phức tạp

Giả sử node A bị mất kết nối với Swarm managers nhưng process DB trên A **chưa chắc đã dừng**. Scheduler có thể xem A là unavailable và khởi tạo task khác trên B nếu đáp ứng constraints. Nếu cả hai writers cùng truy cập **shared backend** hoặc traffic vẫn đến cả hai, có thể phát sinh **split-brain**.

Do đó với stateful single-writer storage, thiết kế cần:

- **Fencing/STONITH/lease** hoặc backend attach exclusivity có hiệu lực thực, không chỉ “mong A đã chết”.
- **Leader election** ở tầng DB/app hoặc storage và xác minh quyền writer.
- **Quorum và generation/epoch/term** để tránh stale leader tiếp tục nhận writes.
- **Write barriers và crash recovery** theo DB/filesystem semantics.
- **Idempotency/deduplication** cho client retries khi nhận timeout không biết transaction đã commit chưa.
- **Stable endpoint** chỉ route tới writer hợp lệ, không route tùy tiện tới mọi replica.

Một Swarm manager có quorum không tự chứng minh DB primary đã được fenced. Hai cơ chế consensus có phạm vi **khác nhau**.

### 14.3. Storage có thể hỗ trợ multi-writer nhưng app không

NFS/cluster filesystem hoặc một plugin có `sharing=all` có thể cho nhiều containers mount read-write cùng dataset. Nhưng nếu ứng dụng viết file theo mô hình single-process, điều đó có thể phá atomicity/locking assumptions.

Ví dụ:

- Hai API processes ghi cùng một JSON file mà không có lock/transaction có thể ghi đè nhau.
- Hai SQLite writers cần đánh giá filesystem locking semantics, WAL mode và backend network FS support.
- Hai PostgreSQL primaries **không được** mở cùng data directory làm phương pháp replication.
- Hai background workers consume cùng queue cần lease/ack/idempotency, không chỉ lưu job progress vào cùng file.

**Khả năng mount RW đồng thời ≠ ứng dụng được thiết kế để ghi RW đồng thời.**

### 14.4. RPO/RTO là mục tiêu đo được

- **RPO (Recovery Point Objective):** tối đa chấp nhận mất bao nhiêu dữ liệu khi khôi phục; ví dụ 5 phút.
- **RTO (Recovery Time Objective):** tối đa chấp nhận dịch vụ không sẵn sàng bao lâu; ví dụ 30 phút.
- **Consistency target:** một transaction đã được xác nhận `COMMIT` phải được nhìn thấy ở đâu sau failover? Có yêu cầu read-after-write không?
- **Durability target:** cần chịu được mất một process, một node, một disk, một availability zone hay một region?

Replicas của Swarm không trả lời những câu hỏi này; thiết kế storage/DB và backup phải cung cấp bằng chứng đáp ứng.

### 14.5. Không dùng `node.hostname` làm consensus/leader election

Ghim primary task vào node có data là biện pháp **placement safety** cho single-node app. Nhưng một constraint `node.hostname==node-a` không xác định:

- Node-a có phải DB primary hợp lệ theo replication status không?
- Data có mới nhất chưa?
- Node-a có disk corruption hoặc split-brain không?
- Có transaction committed nào chỉ nằm ở replica khác?
- Replica đã catch up trước promotion chưa?

Muốn HA thật, cần protocol/controller có state model rõ ràng, không dùng node labels làm thay thế cho database term/epoch/replication quorum.

## 15. Backup, restore, RPO/RTO và disaster recovery trong Swarm

**Local volume còn sau task recreate** là durability ở **cấp container lifecycle**, không phải backup. Dữ liệu có thể nằm trên worker node bị mất; Swarm managers không mang theo bản copy. Vì thế backup/restore là một phần bắt buộc của kiến trúc stateful.

### 15.1. Một kế hoạch backup phải phân biệt layer

| Thành phần | Cần lưu/khôi phục gì? | Không được nhầm |
| --- | --- | --- |
| Swarm cluster manager state | Backup/khôi phục manager Raft và cấu hình cluster theo quy trình Docker | Không chứa DB rows trong worker local volumes |
| Service specifications | Image digest, mounts, placement, secrets/config references, rollout params | Spec không tự mang storage bytes |
| Image artifacts | Registry digest/provenance, multi-arch compatibility | Image không chứa runtime DB records |
| Local named volume | Dữ liệu trên **đúng worker node**, theo app-consistent method | Cùng volume name trên B không phải backup A |
| Bind mount | Host path + data + metadata trên mỗi eligible node | Copy cấu hình path không copy data |
| Shared/cluster volume | Snapshot/backup theo vendor/driver, transaction consistency | Storage replication không chống logic deletes |
| Database | Logical/physical backup, WAL/PITR, role/grants/extension, restore test | `docker volume inspect` không backup |
| Object storage | Versioning, replication, retention, encryption/IAM và recovery | Durable service vẫn có thể bị xóa nhầm |
| Secrets/credentials | Secret manager/rotation/reprovision, không leak backup | Không đưa private keys vào image/markdown |

### 15.2. Vì sao snapshot raw database directory đang chạy nguy hiểm?

Một database có thể ghi vào nhiều files/WAL/metadata theo transaction order. `tar`/`cp -a` một live data directory qua host paths **không tự là transaction-consistent backup**. Tương tự, snapshot storage backend cần đáp ứng **application consistency** hoặc ít nhất crash-consistency/recovery contract mà database hỗ trợ.

Với PostgreSQL, cân nhắc `pg_dump` cho logical backup, `pg_basebackup`/WAL archiving/PITR cho physical/time-based recovery; thực hiện theo **PostgreSQL version** và quyền role phù hợp. Đừng chạy hai PostgreSQL primaries mount cùng volume chỉ để tăng khả năng backup.

### 15.3. Backup phải đi ra ngoài failure domain

Nếu backup của local volume A nằm **trên chính disk A**, mất disk A có thể làm mất cả source lẫn backup. Nếu network volume được replicated giữa nodes nhưng storage backend cùng rack/zone bị mất, replication có thể vẫn không đáp ứng yêu cầu DR.

Kế hoạch cần xác định:

- **Fault domain:** disk, host, rack, zone, region, credential compromise.
- **Off-host/off-site copies:** storage khác failure domain, độ trễ/retention phù hợp.
- **Encryption/IAM:** secrets và backup data được bảo vệ.
- **Immutable/versioned backups:** giảm hậu quả xóa nhầm/ransomware.
- **Restore rehearsal:** khôi phục vào môi trường cô lập, kiểm tra dữ liệu và đo thời gian.
- **RPO/RTO monitoring:** backup age, WAL lag, replication lag, restore time.

### 15.4. Khôi phục từ A sang B là migration có kiểm soát

Khi A chết, một kế hoạch khôi phục B có thể là:

```text
1. Triage: node A thật sự không còn ghi chưa? Có network partition không?
2. Đánh giá storage backend, backup snapshot/WAL và RPO hợp lệ.
3. Fencing/thu hồi quyền writer của A, đảm bảo không có dual-writer.
4. Provision storage mới trên B bằng backend/permissions đúng.
5. Restore/migrate data bằng công cụ ứng dụng/storage có consistency guarantee.
6. Xác minh schema, database identity, checksums/record counts và transaction state.
7. Cập nhật placement/secret/endpoint theo change plan.
8. Start task trên B, kiểm tra readiness nghiệp vụ, read/write và failover routing.
9. Giám sát errors/replication/WAL/disk/latency sau chuyển.
10. Giữ artifacts/evidence cho audit/rollback tới khi được phép cleanup.
```

Không sao chép trực tiếp một volume đang được DB A ghi bằng lệnh copy file tùy tiện. Không xóa volume A trước khi xác định B đã phục hồi đầy đủ; khi A trở lại, **không tự merge** hai databases đã có writes riêng.

### 15.5. Một backup đã tạo không đủ nếu chưa restore thử

Ví dụ checklist restore rehearsal:

```text
Backup ID / timestamp / source node / data generation
DB major version + image digest + schema migration version
Encrypted backup reachable từ môi trường DR?
Restore role/keys/CA and storage permissions đủ?
Restore vào volume/host cô lập có thành công không?
App read/write test và invariants có đạt không?
RPO thực tế: mất bao nhiêu data so với sự cố mô phỏng?
RTO thực tế: mất bao lâu tới khi phục vụ traffic?
Cleanup/revoke temporary restore credentials ra sao?
```

Số bytes backup, tên `.tar` hay một dòng `backup successful` chưa đủ chứng minh recoverability.

## 16. Chẩn đoán: task chạy trên node mới nhưng dữ liệu sai

Một sự cố `service Running` nhưng dữ liệu thiếu cần điều tra theo **task placement và storage identity**, thay vì sửa bằng cách scale/redeploy liên tiếp.

### 16.1. Ma trận triệu chứng và nguyên nhân

| Triệu chứng | Giả thuyết cần kiểm tra | Bằng chứng/khắc phục an toàn |
| --- | --- | --- |
| App lên B nhưng `/data` rỗng | B dùng local volume mới | `service ps`, `.Mounts`, `volume inspect` trên B và A |
| App lên B, thấy bản data cũ | B đã có local volume cùng tên với stale data | Fingerprint/dataset ID/last transaction; không merge tùy tiện |
| Task `Rejected` vì `invalid mount config` | Bind source không tồn tại trên node mới | `service ps --no-trunc`, source path trên B |
| Task `Pending` sau node drain | Constraint chỉ cho node A hoặc thiếu tài nguyên | Service placement constraints, node availability |
| Task `Preparing`/`Rejected` vì volume driver | Plugin không cài, credentials/network backend sai | Node logs/plugin health, driver access |
| App `permission denied` khi gắn volume | UID/GID/ACL/SELinux/rootless mapping trên B khác A | Inspect mount+runtime identity, storage metadata |
| Service nhiều replicas ghi DB cùng data dir | Single-writer contract bị vi phạm | Dừng điều phối writers theo incident plan, DB recovery |
| Node A quay lại, data khác B | Divergent local datasets/split-brain | Chọn source of truth theo DB/application recovery plan |
| `docker service logs` không hiện lỗi mount | Logs thuộc daemon/plugin/storage backend | `service ps --no-trunc`, node-specific logs |
| Manager quorum còn nhưng DB data mất | Raft không sao chép application volume | Restore DB/storage từ backup/replica hợp lệ |
| Overlay network hoạt động nhưng file không có | Networking khác storage | Xác minh remote mount/dataset identity |
| `docker stack deploy` không dùng option mong đợi | Key unsupported/ignored theo legacy stack parser | Đọc CLI warnings, inspect effective service spec |
| Volume local trên A còn, app đã chuyển B | Data không tự di chuyển | Backup/recover/reattach theo backend, không prune A |
| NFS mount `stale file handle`/I/O errors | Server/remount/network/backend consistency | Storage team logs, mount options, HA/ACL |
| Disk A hỏng, backup cùng disk A | Backup không tách failure domain | Thiết kế off-host backup/restore |
| App nhận duplicate jobs sau failover | At-least-once retries/ack gap | Idempotency keys, transaction/outbox/queue semantics |
| Container trên B chạy đúng image nhưng schema lỗi | DB version/migrations/data source không tương thích | Database identity/schema history, pinned image digest |
| Service update gây restart rồi mất session | State lưu trong container memory/local layer | External session store/stateless design |
| DB task `healthy` nhưng dữ liệu không đúng | Healthcheck quá nông | Query nghiệp vụ và generation/checkpoint checks |
| Tăng replicas không làm tăng HA | Replicas không có data replication | Thiết kế DB topology và persistent storage riêng |

### 16.2. Quy trình chẩn đoán theo tầng

```mermaid
flowchart TD
  A["Service trên node mới thiếu/sai data"] --> B{"Task đang ở node nào?"}
  B --> C["docker service ps --no-trunc<br/>Service placement + history"]
  C --> D{"Storage mount type?"}
  D -- "local volume" --> E["Đối chiếu volume A và B<br/>không tự shared"]
  D -- "bind" --> F["Source path trên đúng host<br/>file/owner/data identity"]
  D -- "network/cluster volume" --> G["Driver, backend ID, attach,<br/>ACL, fencing, consistency"]
  D -- "không có mount" --> H["Container writable layer<br/>state không persist khi recreate"]
  E --> I["Xác định source of truth + RPO"]
  F --> I
  G --> I
  H --> I
  I --> J["Không cho dual-writer; backup/restore<br/>qua cơ chế app/storage"]
  J --> K["Kiểm tra dữ liệu thực, readiness<br/>và rollback/monitoring"]
```

### 16.3. Trình tự điều tra **chỉ đọc** trên manager

```bash
docker context show
docker node ls
docker service ls
docker service ps --no-trunc SERVICE_NAME

docker service inspect SERVICE_NAME \
  --format '{{json .Spec.TaskTemplate.Placement}}'

docker service inspect SERVICE_NAME \
  --format '{{json .Spec.TaskTemplate.ContainerSpec.Mounts}}'
```

Đây là **mẫu lệnh**: thay `SERVICE_NAME` bằng service trong phạm vi điều tra và không in nguyên output nhạy cảm ra public issue.

### 16.4. Điều tra theo node

Khi đã xác minh node hiện tại từ manager:

```bash
# Chạy trên Docker daemon của chính worker node được xác nhận:
docker ps --filter label=com.docker.swarm.service.name=SERVICE_NAME
docker container inspect CONTAINER_ID \
  --format '{{json .Mounts}}'
docker volume inspect ACTUAL_VOLUME_NAME
```

Nếu node A offline, không cố mở volume A từ manager **như thể nó có sẵn ở manager filesystem**. Cần truy cập storage/backend hoặc recovery image theo runbook. Nếu worker B có volume same name nhưng khác backend dataset, **không tự ghi đè** lên một volume chứa business data chưa được xác minh.

### 16.5. Cần so sánh data identity, không chỉ path

Một database có thể:

- Cùng database name/user/schema nhưng là **cluster mới bootstrap**.
- Cùng table names nhưng khác số record hoặc WAL/checkpoint.
- Cùng volume name nhưng khác node/driver/backend.
- Khác schema version do task image mới đã chạy migration trên một dataset khác.

Để phân biệt, dùng database/system identification hoặc application metadata được thiết kế trước (dataset UUID, schema migration version, generation ID, writer epoch, last verified backup/transaction checkpoint). **Không in credentials hoặc dump toàn bộ record nhạy cảm vào logs**.

### 16.6. Vấn đề hệ thống không nhất thiết do Swarm

Không phải mọi lỗi mount khi chuyển node đều là “Swarm bug”. Có thể:

- Volume plugin không khả dụng trên B, storage endpoint bị firewall chặn.
- File NFS ownership hoặc SELinux label khác.
- Certificate/IAM của worker-b không được cấp quyền decrypt/attach.
- Image phiên bản khác hoặc secret/config thiếu.
- App đã ghi data vào writable layer từ đầu, không có persistent mount.
- Disk B thiếu capacity hoặc filesystem lỗi, khiến task start nhưng ghi không thành công.

Chẩn đoán theo **node, driver, mount và app** sẽ cho giải pháp cụ thể hơn việc thay toàn cluster scheduler.

## 17. Runbook bảo trì hoặc chuyển task stateful có kiểm soát

Đây là **runbook khái niệm**, không phải script copy-paste trên production. Một Swarm service dùng local volume và một PostgreSQL service có replication/managed backend cần runbook khác nhau.

### 17.1. Preflight

1. **Duyệt phạm vi:** service owner, nodes A/B, production/staging và maintenance window.
2. **Ghi state hiện tại:** service spec/digest, task placement, mounts, volume names, driver/backend, data identity và health.
3. **Xác định single-writer/replication contract:** ai có quyền nhận writes, khi nào được promote?
4. **Bảo vệ dữ liệu:** application-consistent backup/snapshot, off-host copy, restore rehearsal, RPO/RTO.
5. **Chuẩn bị target B:** storage backend accessible, plugin/credentials, permissions, capacity, network, filesystem support.
6. **Fencing/quiesce:** không để hai writers độc lập hoạt động khi detach/reattach hoặc restore.
7. **Chọn đường chuyển:** external DB, shared one-writer storage, DB replication promotion, hay backup/restore.
8. **Định nghĩa rollback:** quay lại A theo điều kiện nào, data có bị phân kỳ không, writer epoch nào hợp lệ?

### 17.2. Thực hiện thay đổi theo cơ chế đã chọn

| Kiến trúc | Bước chuyển trọng tâm |
| --- | --- |
| Stateless app + managed DB | Redeploy task; kiểm tra network/TLS/IAM và app readiness |
| Pinned local volume | Khôi phục data lên B **trước** khi nới constraint; bảo đảm A dừng ghi |
| Shared one-writer volume | Detach/fence A, attach B theo storage backend; kiểm tra recovery |
| DB replication | Promote replica hợp lệ; fencing primary cũ, cập nhật DB routing |
| Object storage | Giữ endpoint/credentials; kiểm tra consistency/permissions khi task chuyển |
| Shared multi-writer FS | Kiểm tra application locking/concurrency contract và backend health |

Không dùng `docker service update --force` làm “migration” nếu chưa chuyển data đúng. Không đồng thời chạy `scale=2` cho single-writer DB rồi đợi Swarm tự giải quyết.

### 17.3. Validation sau chuyển

- Swarm task mới `Running` trên **node dự kiến**; không có lỗi mount/plugin.
- `.Mounts`/volume driver/backend identity đúng dataset và có quyền mong đợi.
- Healthcheck ứng dụng thực hiện **đủ kiểm tra nghiệp vụ**, không chỉ process/TCP.
- Dữ liệu quan trọng trước chuyển vẫn đọc được; test writes mới được commit/đọc lại.
- Không có **writer cũ** còn nhận writes (fencing/epoch).
- Error rate, latency, replication lag/WAL, disk, inode và storage I/O bình thường.
- Backup/restore jobs, IAM/TLS, logging/audit vẫn hoạt động.
- Reconnect/retry được kiểm soát, không có duplicate transactions từ clients.

### 17.4. Khi validation thất bại

Không tự động quay lại A chỉ vì B lỗi nếu hai nơi đã nhận writes; rollback có thể khiến **data loss**. Đầu tiên cần quyết định:

```text
B đã nhận writes chưa?
A còn chấp nhận writes không?
Dataset nào có last valid commit/leader epoch?
Có replica hoặc backup nào mới nhất và nhất quán?
Rollback ứng dụng có tương thích schema/data đã thay đổi không?
```

Nếu có phân kỳ, mở incident data-consistency và dùng recovery process của DB/app. Không đơn giản `rsync` hai live DB directories với nhau.

### 17.5. Không dùng cluster-affecting commands để thử bừa

Trong bài học chỉ cho biết lệnh có thể tác động:

```text
docker node update --availability drain ...
docker service update --force ...
docker service scale ...
docker service rm ...
docker volume rm ...
docker volume prune ...
```

Đây là **các thao tác có side effects**, cần owner, change plan và backup; không phải lệnh quan sát vô hại. Khi cần học, chỉ dùng service/volume lab có prefix riêng, không thay node availability của cluster có người dùng khác.

## 18. Bảo mật và quyền dữ liệu khi nhiều nodes truy cập storage

Một storage backend có thể hỗ trợ node B đọc được data của node A, nhưng nếu tất cả workers đều được cấp **quyền admin/mount bất kỳ dataset**, hậu quả khi một worker bị xâm nhập sẽ rất lớn.

### 18.1. Quyền theo workload/node

- Giới hạn **node IAM/instance identity** nào được phép attach/decrypt volume.
- Giới hạn **application identity** nào được phép đọc/ghi database, object store hoặc network share.
- Phân biệt read-only analytics tasks với write-primary tasks; không cấp quyền write cho mọi replica không cần thiết.
- Không đặt storage credentials trong Docker image/registry hoặc plaintext Compose files.
- Sử dụng TLS và certificate verification cho DB/remote storage, mã hóa at rest theo policy.
- Với local volumes/bind mounts, kiểm tra Unix UID/GID, ACL, SELinux, rootless/userns mapping trên **mỗi node**.
- Quản lý key rotation/expiration, auditing và offboarding cho node bị loại khỏi Swarm.

### 18.2. Đừng gắn Docker socket hoặc host root để “lấy lại dữ liệu”

Nếu app trên B thiếu local data A, việc mount `/var/run/docker.sock` rootful hoặc host `/` vào container **không biến A volume thành volume chung**. Nó chỉ trao đặc quyền control-plane/host filesystem rất cao, có thể khiến nhiều tenants/datasets khác bị lộ.

Khi cần backup/restore, dùng trusted storage/backup operator theo policies; ứng dụng internet-facing không cần quyền Docker admin để đọc database records.

### 18.3. Shared storage mở rộng blast radius

Một NFS/shared volume đặt permissions quá rộng có thể khiến task ở bất kỳ node nào xóa/đọc dữ liệu của services khác. Cần:

- Dataset/namespace isolation theo team/project/service.
- Least-privilege service accounts và volume grants.
- Encryption/IAM/ACL policy và audit logging.
- Storage quota, rate limits, snapshots/immutable backup.
- Negative tests: unauthorized task/node bị chặn truy cập dataset.
- Quản lý deletion lifecycle khi stack/service bị xóa.

**Volume shared** chỉ giúp data reachable, không tự tạo isolation hay safety cho multi-tenant Swarm.

### 18.4. Backup và recovery credentials cũng cần bảo vệ

Một backup tool có quyền đọc toàn bộ cluster data có thể là **điểm tấn công tập trung**. Quản lý credential scopes, storage credentials, KMS keys và audit; không lưu private keys trong labels, service inspect metadata hoặc CI logs.

Không coi việc Swarm mã hóa secrets trong manager Raft là bằng chứng mọi **dữ liệu trên mounted volumes** đã được mã hóa/backup. Đây là những lớp hạ tầng khác nhau.

## 19. Tình huống vận hành: xác định data ở đâu trước khi can thiệp

### 19.1. Case A — API uploads “mất” sau update

**Hiện tượng:** Web API trước đây chạy tại node A, uploads được ghi vào `/app/uploads` nhưng không có mount. Sau `docker service update`, task mới chạy trên B và uploads không còn.

**Phân tích:** `/app/uploads` là writable layer của container cũ. Task mới có writable layer mới, không có file runtime cũ. Nếu image được pull lại đúng digest, nó chỉ mang code/assets từ image, không chứa uploads mới.

**Khắc phục thiết kế:** Object storage hoặc shared storage được quản lý và backup. Không dùng `docker commit` làm cơ chế đồng bộ uploads. Nếu container A vẫn tồn tại trong điều kiện được phép, cần thu hồi dữ liệu bằng quy trình forensic/recovery thích hợp trước cleanup; đừng kỳ vọng có lệnh Swarm “khôi phục layer tự động”.

### 19.2. Case B — PostgreSQL service chuyển node và tạo database trống

**Hiện tượng:** `postgres:17-alpine` chạy `replicas=1`, mount local named volume `dbdata`. Trước đó task trên A chứa rows; sau A bị outage, task mới trên B báo `healthy` nhưng query không có rows.

**Nguyên nhân khả dĩ:** Docker Engine B tạo/use volume `dbdata` local rỗng, PostgreSQL entrypoint bootstrap database mới. Database name/user có thể giống A nếu cùng cấu hình bootstrap, khiến hệ thống **nhìn có vẻ hợp lệ nhưng khác dataset**.

**Điều tra:** `docker service ps`, `.Mounts`, `volume inspect` trên A/B, DB logs, cluster/system ID, migration history và backup records. **Không xóa volume A/B, không chạy nhiều PostgreSQL primaries trên shared directory.** Thiết kế managed DB hoặc DB-native replication/PITR.

### 19.3. Case C — Bind mount path đã có trên cả hai hosts, nhưng files khác

**Hiện tượng:** `/srv/app/data` tồn tại trên A/B; service chuyển B và có file khác. Operator nói “đã mount cùng một absolute path”.

**Phân tích:** Cùng string path không đồng nghĩa cùng storage. Hai host disks có thể độc lập. Chứng minh bằng filesystem mount identity, storage backend, dataset UUID, checksum/file version và change records trên mỗi host. Nếu muốn chia sẻ, cần backend chung được thiết kế, không chỉ `mkdir -p /srv/app/data` trên B.

### 19.4. Case D — Một shared filesystem có hai writers

**Hiện tượng:** Hai replicas của database cùng mount một NFS export read-write, cả hai có thể start. Sau một tuần phát sinh lỗi corruption.

**Phân tích:** Shared filesystem cho phép truy cập bytes chung, nhưng database primary không có quyền multiple instances mở data directory như vậy. Không coi điều này là replication. Sử dụng **replication protocol** của database với data directories riêng, hoặc thiết kế storage single-writer/fencing nếu ứng dụng cần reattach.

### 19.5. Case E — Node A trở lại với dữ liệu cũ; node B có dữ liệu mới

**Hiện tượng:** Sau outage, B nhận writes mới. Vài giờ sau A hoạt động lại; trên A local volume vẫn còn transaction trước outage. Hai volumes khác nhau.

**Nguy cơ:** Tự chuyển task lại A có thể làm những writes trên B “biến mất” khỏi ứng dụng, trong khi A vẫn giữ dữ liệu riêng. Nếu merge file directory không theo giao thức DB, có thể hỏng database.

**Khắc phục:** Xác định source of truth theo replication/recovery policy, last valid transaction/epoch, backup/WAL và business invariants; thực hiện controlled promotion/reconciliation. **Không tự đồng bộ bằng `rsync` hai data directories đang live**.

### 19.6. Case F — Manager Raft khỏe nhưng worker volume hỏng

**Hiện tượng:** `docker node ls` có managers `Leader/Reachable`, nhưng database trên worker-A báo I/O errors và không phục hồi.

**Phân tích:** Manager quorum giữ control plane, không sao chép application data. Swarm có thể tạo container thay thế trên B nhưng B không tự có DB files. Cần backend replication hoặc restore from backups. Đồng thời kiểm tra disk health, storage driver, node failure domain.

### 19.7. Case G — Task `Pending` sau node drain

**Hiện tượng:** Stateful service bị ghim `node.hostname==node-a`; operator drain A để bảo trì. Task mới luôn `Pending`.

**Đây có thể là hành vi đúng:** Constraint bảo vệ không chạy nhầm empty local data trên B. Quyết định tiếp theo phụ thuộc availability SLO và phương án recovery, không chỉ bỏ constraint để thấy `Running`.

**Khắc phục:** Chuẩn bị storage B và migration/fencing, sau đó thay constraint theo change plan. Nếu chưa có backup/consistent data trên B, giữ service unavailable có thể an toàn hơn phục vụ dữ liệu sai.

### 19.8. Case H — Plugin shared volume bị lỗi sau khi task sang B

**Hiện tượng:** Service dùng volume plugin. Task ở A chạy ổn; chuyển B thì bị `Rejected` khi mount. Node B không có plugin version phù hợp hoặc không được storage backend cấp IAM.

**Điều tra:** Service `ERROR`, node plugin/backend health, credential scope, network/storage endpoint, access mode, volume group/backend ID. **Không thay driver về `local`** để ép task chạy, vì như vậy thường sẽ tạo volume rỗng.

### 19.9. Case I — `docker compose up` chạy ổn nhưng `docker stack deploy` không

**Hiện tượng:** Project dùng `./uploads:/app/uploads`, chạy bằng Compose trên laptop thấy file. Khi dùng `docker stack deploy`, task trên worker B không có source như trên laptop.

**Phân tích:** Docker Compose local và Swarm scheduling là hai đường triển khai khác nhau; bind source thuộc **daemon host nơi task chạy**, không được tự copy từ laptop. Stack parser còn có legacy Compose support differences.

**Khắc phục:** Dùng image/registry đúng, external state hoặc host provisioning trên every eligible node, kiểm tra stack warnings và service spec. Không sửa bằng cách bật Docker socket/privileged trên API.

### 19.10. Case J — Tăng replicas làm duplicate processing

**Hiện tượng:** Một worker đọc job từ local file queue, service được scale từ 1 lên 3. Mỗi replica có queue file khác hoặc nhiều replicas cùng ghi một local file, gây duplicate/lost jobs.

**Khắc phục:** Dùng external durable queue (ack/retry/lease), idempotency keys, transaction outbox/inbox hoặc application-level coordination. `replicas=3` chỉ tạo số lượng workers, không cung cấp queue protocol và data consistency.

### 19.11. Case K — Storage mount read-only khi failover

**Hiện tượng:** Cluster volume chỉ cho một writer. Khi task chuyển B, backend từ chối write vì A vẫn giữ attachment/lease sau network partition.

**Phân tích:** Đó có thể là **fencing bảo vệ dữ liệu**. Không sửa bằng cách tắt exclusivity hoặc mount multi-writer bừa bãi.

**Khắc phục:** Xác nhận A đã bị fenced, backend detach/reattach policy, grace periods, storage I/O recovery và application crash recovery. Nếu không thể chứng minh A ngừng ghi, ưu tiên bảo vệ consistency.

### 19.12. Case L — Volume shared nhưng backend chỉ có một NFS server

**Hiện tượng:** Task có thể di chuyển giữa A/B và cùng đọc files từ NFS, nhưng khi NFS server ngừng hoạt động, cả cluster dịch vụ mất data access.

**Phân tích:** Đã giải quyết **portability giữa task nodes**, nhưng chưa giải quyết **storage backend HA**. Thiết kế NFS server replication/failover, backup/offsite restore hoặc chọn backend đáp ứng fault domains; theo dõi network latency, mount health, filesystem semantics và RPO/RTO.

### 19.13. Case M — Chuyển image DB major version cùng lúc chuyển node

**Hiện tượng:** Operator đổi `postgres:17` sang `postgres:18` và chuyển task sang B, nơi đã có restored data directory của major 17. DB không startup.

**Phân tích:** Đổi task node và nâng DB major version là **hai bài toán khác nhau**. PostgreSQL data format và PGDATA/mount path có thể khác theo image major; cần DB-native upgrade/migration và kiểm tra image documentation. Không coi `docker service update --image` là database upgrade tool.

### 19.14. Case N — Task healthy nhưng lượng data hiển thị khác giữa hai requests

**Hiện tượng:** Một read API bị load-balance giữa replicas A/B. Cùng một user gọi lại thấy danh sách uploads khác nhau.

**Nguyên nhân:** Mỗi replica đọc node-local files hoặc một cache bị thiết kế như source of truth. Routing mesh/VIP không ép mọi request vào cùng replica và không nhân bản dữ liệu.

**Khắc phục:** Đưa business state vào shared/replicated backend; cache chỉ là derivative state với invalidation/warmup đúng. Sticky sessions không phải giải pháp durability hoặc DB consistency lâu dài.

## 20. Checklist trước khi chuyển task stateful sang node mới

| Nhóm kiểm tra | Câu hỏi bắt buộc | Bằng chứng |
| --- | --- | --- |
| Cluster identity | `docker context show` có trỏ đúng manager và swarm không? | Manager/context info |
| Service identity | Đúng service/stack, owner, image digest/major version? | `service inspect`, release manifest |
| Task placement | Task cũ/mới chạy ở node nào và khi nào thay? | `service ps --no-trunc` |
| Storage type | Writable layer, local volume, bind, remote/plugin hay external DB? | Service spec + container `.Mounts` |
| Volume owner | Cùng volume name trên A/B có thật là cùng backend dataset? | Driver/scope/volume ID/backend metadata |
| Dataset identity | UUID, schema, last transaction, checkpoint/backup generation có đúng? | App/DB verified metadata |
| Replication | RPO, lag, consistency model, quorum được xác minh? | DB/storage metrics |
| Writer exclusivity | Writer cũ đã ngừng/fenced, writer mới có lease/epoch? | Controller/backend proof |
| Nodes eligible | B có resources, plugins, credentials, network/storage access? | Node/driver preflight |
| Bind source | Path tồn tại trên daemon host B, đúng owner/SELinux? | Host filesystem metadata |
| Access modes | Read-only/single-writer/multi-writer phù hợp app? | Driver + application contract |
| Data backup | Application-consistent backup off-host và restore rehearsal? | Backup ID, report |
| RPO/RTO | Có mục tiêu và kết quả đo? | Recovery test |
| Startup gate | App không bootstrap nhầm dataset rỗng? | Readiness + dataset ID checks |
| Security | Storage credentials/IAM/TLS/secret rotation có đúng? | Access policy & negative tests |
| Rollout | Node drain/update/constraint changes có được duyệt? | Change plan & rollback |
| DB compatibility | Schema/image/database major versions phù hợp? | Migration state/compat matrix |
| Monitoring | Disk, WAL, replication lag, I/O, mount errors, API error rate? | Alerts/dashboards |
| Recovery owner | Ai được phép promote/restore/fence old node? | DR runbook & approval |
| Cleanup safety | Không xóa old volume trước khi xác nhận data? | Storage inventory & sign-off |

### 20.1. Các lệnh nên biết, nhưng không chạy bừa

**Nhóm chỉ đọc** trên manager:

```bash
docker context show
docker node ls
docker service ls
docker service ps --no-trunc SERVICE_NAME
docker service inspect SERVICE_NAME --pretty
docker service inspect SERVICE_NAME \
  --format '{{json .Spec.TaskTemplate.ContainerSpec.Mounts}}'
```

**Nhóm chỉ đọc** trên node thực sự chạy task:

```bash
docker ps --filter label=com.docker.swarm.service.name=SERVICE_NAME
docker container inspect CONTAINER_ID --format '{{json .Mounts}}'
docker volume inspect VOLUME_NAME
```

**Nhóm thay đổi cluster/data lifecycle** (chỉ xem tên, **không dùng trên production để thử**): `docker node update`, `docker service update`, `docker service scale`, `docker service rm`, `docker volume rm`, `docker volume prune`. Một command chạy thành công không đồng nghĩa dữ liệu an toàn.

### 20.2. Định nghĩa kết quả chuyển node thành công

Không chỉ nhìn:

```text
docker service ps -> Running
```

Phải có:

```text
Task Running trên node hợp lệ
    + đúng image/spec/secret/network
    + gắn đúng storage dataset/version
    + không có dual-writer
    + read/write nghiệp vụ đúng
    + RPO/RTO phù hợp SLO
    + backup/rollback và audit có hiệu lực
```

Nếu không xác minh được data identity, service có thể đang vận hành một **database mới rỗng hoặc stale** dù mọi container/port đều healthy.

## 21. Bài tập vận dụng và tự đánh giá

### Bài tập A — Task khác node, tên volume không đổi

Một Swarm service `uploads` có `replicas=1`, mount `type=volume,source=appdata,target=/data`, driver `local`. Task ban đầu chạy node-a. Sau khi node-a lỗi, task được tạo lại trên node-b.

Hãy giải thích:

1. `appdata` trên A và B có chung dữ liệu tự động không?
2. Docker B có thể làm gì khi chưa có local volume tên `appdata`?
3. Nếu volume A còn nhưng B trống, dữ liệu có thực sự bị xóa không?
4. Lệnh nào xác minh node/volume/backend identity mà không xóa dữ liệu?
5. Khi node A quay lại, Swarm có buộc task quay về A và merge data không?

**Đáp án định hướng:** Không có replication tự động. Docker B có thể tạo một local volume cùng tên nhưng độc lập; volume A có thể vẫn tồn tại. Cần quan sát từng node, không merge hoặc prune bừa.

### Bài tập B — Raft khác database replication

Cluster có 3 managers và 2 workers. Một manager chết, quorum vẫn đủ. Nhưng database trên worker-a mất disk, local volume không còn.

Giải thích vì sao Swarm vẫn có thể điều phối service mà **không khôi phục được database rows**. Nêu rõ thứ Raft managers giữ nhất quán và thứ PostgreSQL/application backup cần xử lý. Vì sao Docker secret/config replication không thay thế được DB storage?

### Bài tập C — `docker service scale db=3`

Team có một image PostgreSQL và một volume `dbdata`. Họ đề xuất `replicas=3` vì tin Swarm sẽ giữ ba copies nhất quán. Hãy phân tích hai tình huống:

- Ba tasks trên ba nodes với local volumes.
- Hai hoặc ba tasks trên cùng một node/shared volume.

Rủi ro **independent clusters** và **concurrent corruption** khác nhau thế nào? Thiết kế thay thế dùng primary/replicas với data directories riêng, WAL replication, election và failover.

### Bài tập D — Placement constraint đảm bảo điều gì?

Service có:

```yaml
deploy:
  replicas: 1
  placement:
    constraints:
      - node.hostname==worker-a
```

Khi `worker-a` bị drain, điều gì có thể xảy ra? Tại sao việc task `Pending` có thể an toàn hơn việc chạy nhầm volume trống trên B? Nếu cần chuyển B, những bằng chứng storage/backup/fencing nào phải có trước khi nới constraint?

### Bài tập E — Preference spread không phải data placement

Một team gắn:

```yaml
deploy:
  placement:
    preferences:
      - spread: node.labels.zone
```

và nói điều này đảm bảo task sẽ chạy ở nơi có bản sao database đúng. Hãy phản biện; phân biệt **soft preference**, **hard constraint** và **application replication**. Cho biết một node không có label có thể được scheduler xem xét trong trường hợp nào.

### Bài tập F — `docker compose up` so với `docker stack deploy`

Một ứng dụng Compose local có bind mount `./uploads:/app/uploads`. Khi chuyển sang Docker Stack, service được tạo trên worker-b.

Giải thích:

1. Vì sao `./uploads` trên laptop/manager không tự copy sang worker-b?
2. Khác biệt giữa Compose local containers và Swarm services là gì?
3. Tại sao `docker stack deploy` không hỗ trợ toàn bộ Compose Specification hiện đại?
4. Nên xử lý uploads qua object store, shared FS hoặc node provisioning thế nào?
5. Những warnings/service spec fields nào cần kiểm tra sau stack deploy?

### Bài tập G — NFS giống nhau về path, khác nhau về bảo đảm

Hai nodes mount cùng NFS export và container đọc `/data`. Bạn được yêu cầu đặt SQLite hoặc PostgreSQL data directory trên NFS để “có HA”.

Hãy đánh giá NFS server single point of failure, locking, filesystem cache semantics, fsync, root-squash, network partitions, encryption, backup và DB compatibility. Vì sao một shared directory **không đồng nghĩa** có primary election hoặc database HA?

### Bài tập H — Storage access `onewriter` và fencing

Một cluster volume plugin quảng cáo `onewriter`. Node A mất network với managers nhưng vẫn giữ attachment. Node B muốn attach volume.

Nêu:

- Vì sao backend từ chối B có thể là một **biện pháp bảo vệ**?
- Cần xác minh A còn write access không?
- Fencing/lease/epoch là gì?
- Điều gì xảy ra nếu admin bỏ chặn, cho B mount read-write cùng lúc?
- Sau reattach, DB crash recovery/transaction checks cần gì?

### Bài tập I — RPO/RTO cho đơn hàng

Đội vận hành chấp nhận **RPO 5 phút, RTO 30 phút**. Hiện database chỉ nằm trong local volume trên worker-a; backup full mỗi 24 giờ lưu cùng disk.

Giải thích vì sao giải pháp hiện tại **không đáp ứng** mục tiêu khi A bị mất. Đề xuất WAL archiving/PITR, database replication hoặc managed DB, off-host copies và restore rehearsal. Làm thế nào đo RPO/RTO thật trong một drill?

### Bài tập J — Hai dữ liệu đã phân kỳ

Trong outage, node-b tạo local DB mới và nhận 100 đơn hàng. Khi node-a quay lại, volume A vẫn có 200 đơn hàng cũ; hai nơi có thể có ID trùng nhau nhưng nội dung khác.

Hãy xây một **incident/data reconciliation plan**, không dùng `rsync` hai live directories. Làm thế nào chọn source of truth, đối chiếu transactions, business events, idempotency và quyết định rollback/replay? Ai được quyền authorize một phương án có thể mất dữ liệu?

### Bài tập K — Biết data source bằng lệnh nào?

Bạn chỉ có thông tin:

```text
Service: reports
Task: reports.1 đang Running trên worker-b
Volume source name: reports-data
Container target: /var/lib/reports
```

Hãy viết chuỗi **lệnh chỉ đọc**:

1. Từ manager xác định task node, service mounts/placement.
2. Trên worker-b tìm container ID của task `reports`.
3. Inspect `.Mounts` và volume driver/identity.
4. Trên worker-a kiểm tra có volume cùng tên hay không.
5. Phân biệt two local datasets với một shared remote backend.

Lý giải vì sao không thể chỉ dùng `docker volume inspect reports-data` ở manager rồi kết luận đó là volume của task trên B.

### Bài tập L — State nào chấp nhận mất?

Phân loại:

| Dữ liệu | Bạn chọn loại storage nào? |
| --- | --- |
| File cache frontend có thể tái tạo | Node-local cache hoặc tmpfs |
| PostgreSQL đơn hàng | DB-native HA/backup/managed tier |
| Session login cần chia sẻ giữa API replicas | External session store/token design |
| User uploads | Object storage hoặc managed shared FS |
| Compiled application binary | Image registry/digest |
| One-time temporary downloaded file | Scratch/tmpfs |
| Payment transaction event | Durable event log/DB/outbox với idempotency |
| Docker Swarm service specification | Cluster manager state/IaC |

Hãy giải thích **lifecycle, availability, data loss tolerance và security** cho từng lựa chọn.

### Bài tập M — `service update --force` có phải migration?

Một admin tin rằng chạy `docker service update --force` sẽ buộc Swarm chọn node ít tải hơn và kéo luôn data volume tới node đó.

Hãy giải thích tác động thực tế của task recreate, hạn chế của rescheduling và local volume. Khi nào chỉ nên dùng `--force` trong lab/maintenance, và vì sao service update có thể gây downtime hoặc mất quyền truy cập dataset?

### Bài tập N — Docker Stack với external volume

Stack có:

```yaml
version: "3.8"
services:
  worker:
    image: example/worker:1.0
    volumes:
      - shareddata:/data
    deploy:
      replicas: 2
volumes:
  shareddata:
    external: true
```

Hãy đánh giá sự khác biệt giữa:

- Một local volume cùng tên **tồn tại riêng** ở mỗi eligible node.
- Một external storage plugin có **cùng backing dataset** và multi-node access.
- Một shared volume có **single-writer restrictions** trong khi service đặt 2 replicas.

`external: true` có tự đồng bộ volumes hoặc bảo đảm shared storage không? Khi nào replicas=2 là hợp lý và khi nào gây lỗi?

### Bài tập O — Storage backend thất bại khi task chuyển host

Task ở B báo `Rejected`: volume plugin không có trên node, hoặc credential bị từ chối. Team đề xuất đổi `volume-driver=local` để service về `Running`.

Giải thích vì sao giải pháp này **có thể tạo data rỗng** và làm mất tính liên tục. Nêu runbook khôi phục plugin/network/IAM/storage accessibility, cách test data identity và khi nào service cần giữ `Pending` để tránh phục vụ state sai.

### Bài tập P — Bảo trì node stateful

Lập kế hoạch chuyển một service DB single-writer khỏi node-a để nâng cấp host. Cần xác định:

1. Data source và volume backend.
2. Node B compatibility/access và target storage.
3. Backup/restore và thời điểm quiesce writes.
4. Fencing/lease, tránh two writers.
5. Quy trình cập nhật service placement hay DB failover.
6. RPO/RTO và monitoring.
7. Test dữ liệu và rollback logic.
8. Khi nào mới được phép cleanup volume A.

**Không** dùng `docker node update --availability drain` đầu tiên rồi mới phát hiện storage không shared.

### Bài tập Q — Nhận định đúng/sai

| Nhận định | Đánh giá |
| --- | --- |
| “Swarm có thể tạo task thay thế trên node khác.” | **Đúng** |
| “Local volume có cùng tên trên hai Docker hosts luôn là một dataset.” | **Sai** |
| “Manager Raft sao chép mọi PostgreSQL rows của worker tasks.” | **Sai** |
| “Task `Running` chứng minh dữ liệu ứng dụng đúng.” | **Sai** |
| “Placement constraint có thể giới hạn nodes, nhưng không tự replication.” | **Đúng** |
| “Swarm overlay network cũng là distributed filesystem.” | **Sai** |
| “Named volume thường tồn tại ngoài vòng đời container.” | **Đúng** |
| “`docker compose up` tự điều phối task giữa mọi Swarm workers.” | **Sai** |
| “`docker stack deploy` không hỗ trợ mọi tính năng của Compose Specification mới nhất.” | **Đúng** |
| “Shared storage cho read-write mount nghĩa là mọi ứng dụng có multi-writer safety.” | **Sai** |
| “`onewriter` còn cần kiểm chứng fencing và storage backend semantics.” | **Đúng** |
| “`docker service update --force` là công cụ copy local volume giữa nodes.” | **Sai** |
| “Node trở lại không tự hợp nhất dữ liệu phân kỳ giữa A và B.” | **Đúng** |
| “Một local volume và backup trên cùng disk đảm bảo phục hồi khi disk mất.” | **Sai** |
| “RPO, RTO và restore rehearsal thuộc thiết kế durability/DR.” | **Đúng** |
| “DB HA cần replication/failover ở tầng DB hoặc backend phù hợp.” | **Đúng** |
| “`docker volume prune` an toàn để tìm dữ liệu bị mất sau failover.” | **Sai** |
| “Service secret phân phối tới task thay thế không đồng nghĩa đồng bộ database data.” | **Đúng** |

### Rubric tự đánh giá

| Năng lực | Bằng chứng đạt |
| --- | --- |
| Swarm semantics | Phân biệt service/task/container/node/desired state |
| Storage layers | Biết writable layer, named volume, bind mount, shared volume, DB |
| Node-local data | Giải thích cùng volume name ≠ same data trên hai nodes |
| Raft | Phân biệt cluster control plane với application data |
| Placement | Dùng constraints đúng, không nhầm spread preference thành data safety |
| Stack | Phân biệt Compose local vs Docker Stack Swarm deploy |
| Multi-writer | Hiểu corruption, split-brain, fencing và DB replication |
| Drivers | Biết cluster volume/plugin cần backend semantics được xác minh |
| Recovery | Có backup, RPO/RTO, restore rehearsal và source-of-truth plan |
| Evidence | Đọc `service ps`, inspect mounts và node-local volume metadata |
| Labs | Chứng minh persistence cùng node và không tự move giữa A/B |
| Security | Không cấp Docker socket/privileged/volume ACL quá rộng để chữa lỗi |
| Operations | Có change plan, readiness, writer validation và rollback |

## 22. Kết luận

**Swarm điều phối task, không tự di chuyển dữ liệu local của task.** Khi một service task không còn đáp ứng, Swarm có thể tạo task thay thế trên node khác để cố duy trì `desired state`. Container mới có writable layer mới; local named volume có cùng tên trên node khác thường là **một storage object độc lập**. Bind mount có cùng host path ở hai nodes cũng không tự là cùng directory vật lý. Overlay networking, service DNS/VIP và manager Raft giúp quản lý cluster hoặc chuyển network traffic, **không thay thế replication hoặc backup dữ liệu ứng dụng**.

Việc “service đang Running” chỉ xác nhận một phần runtime state. Để biết dữ liệu có được giữ đúng hay không, phải kiểm tra **task placement, mount driver/backend identity, data generation/transaction, writer ownership, readiness nghiệp vụ và RPO/RTO**. Một node mới có thể thấy dataset rỗng hoặc stale mà vẫn chạy tiến trình bình thường.

Với ứng dụng **stateless**, thường hiệu quả nhất khi chuyển uploads sang object storage, dữ liệu giao dịch sang managed/replicated database và để Swarm tự do phân bổ API tasks. Với một **stateful single-writer** cần local disk, có thể ghim task vào node có volume để tránh khởi động nhầm nguồn dữ liệu, nhưng cần chấp nhận downtime hoặc có quy trình backup/restore. Khi yêu cầu failover thực sự, sử dụng shared/cluster volume driver được chứng minh có **attachment/fencing/consistency** phù hợp, hoặc database replication/managed DB có leader election và data copies riêng.

Đừng tự scale DB lên nhiều replicas rồi cho tất cả ghi cùng một directory. Đừng dùng `docker node drain` hoặc `service update --force` như công cụ copy data. Và đừng xóa volume cũ ở node A khi task mới trên B không đọc được file: **dữ liệu có thể vẫn nằm ở A**, nhưng chưa được di chuyển/khôi phục vào đúng backend. Bảo vệ nguồn sự thật, backup, audit và rollback trước mọi thay đổi.

Một quy trình đáng tin cho Swarm stateful workloads là:

```text
Xác định service/task/node đang chạy
    ↓
Xác minh volume/bind/backend thực tế trên từng node
    ↓
Thiết kế durability + replication/backup + RPO/RTO
    ↓
Kiểm soát writer ownership và fencing
    ↓
Chuyển task hoặc promote/restore data theo đúng backend
    ↓
Kiểm chứng transaction, data identity, readiness và security
    ↓
Giám sát, restore rehearsal và lưu bằng chứng rollback
```

Đó là khác biệt giữa **“Swarm khởi chạy lại service”** và **“ứng dụng tiếp tục phục vụ đúng dữ liệu sau khi task chuyển sang một máy khác”**.

## Tài liệu tham khảo

Các tài liệu sau giúp kiểm tra tính năng theo **Docker Engine/Swarm/volume driver version** đang dùng. Với volume plugins, cluster volumes hoặc shared filesystems, phải đọc thêm tài liệu **vendor/storage backend cụ thể** và kiểm tra trong môi trường thử nghiệm; Docker Docs không bảo đảm mọi driver có cùng semantics.

- [Docker Docs — How services work](https://docs.docker.com/engine/swarm/how-swarm-mode-works/services/): mô hình desired state, task/container lifecycle và replicated/global services.
- [Docker Docs — Deploy services to a swarm](https://docs.docker.com/engine/swarm/services/): placement constraints/preferences, service `--mount`, local volume và bind mount caveats.
- [Docker Docs — Raft consensus in swarm mode](https://docs.docker.com/engine/swarm/raft/): quorum và manager cluster state, không phải application volume data.
- [Docker Docs — Administer and maintain a swarm](https://docs.docker.com/engine/swarm/admin_guide/): manager quorum, node health, drain, rebalancing và vận hành Swarm.
- [Docker Docs — How nodes work](https://docs.docker.com/engine/swarm/how-swarm-mode-works/nodes/): manager/worker responsibilities và node lifecycle.
- [Docker Docs — Drain a node on the swarm](https://docs.docker.com/engine/swarm/swarm-tutorial/drain-node/): việc drain buộc reschedule service tasks nhưng không di chuyển disks.
- [Docker Docs — Manage nodes in a swarm](https://docs.docker.com/engine/swarm/manage-nodes/): node labels, plugin availability và operational constraints.
- [Docker Docs — docker service create](https://docs.docker.com/reference/cli/docker/service/create/): service volume mounts, default local driver, node-local sharing và data-corruption warnings.
- [Docker Docs — docker service update](https://docs.docker.com/reference/cli/docker/service/update/): đổi constraints, force update và rollout semantics.
- [Docker Docs — docker service ps](https://docs.docker.com/reference/cli/docker/service/ps/): task history, node placement và error diagnostics.
- [Docker Docs — docker node update](https://docs.docker.com/reference/cli/docker/node/update/): placement labels và node availability.
- [Docker Docs — docker stack deploy](https://docs.docker.com/reference/cli/docker/stack/deploy/): triển khai stack từ Compose-format file lên Swarm.
- [Docker Docs — Deploy a stack to a swarm](https://docs.docker.com/engine/swarm/stack-deploy/): phân biệt legacy Compose stack support với `docker compose up`.
- [Docker Docs — Compose Deploy Specification](https://docs.docker.com/reference/compose-file/deploy/): `placement`, `replicas`, constraints và resource limits.
- [Docker Docs — Compose Volumes Specification](https://docs.docker.com/reference/compose-file/volumes/): volume names, drivers, external resources.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): lifetime ngoài container, volume drivers, Swarm service local-volume behavior.
- [Docker Docs — docker volume create](https://docs.docker.com/reference/cli/docker/volume/create/): driver options và cluster volume flags `scope`, `sharing`, `availability`.
- [Docker Docs — docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/): volume identity, driver, mountpoint và scope.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host source paths, remote daemon semantics, permissions.
- [Docker Docs — Docker Swarm secrets](https://docs.docker.com/engine/swarm/secrets/): cấu hình bí mật và cơ chế phân phối tới service tasks.
- [Docker Docs — Docker Swarm configs](https://docs.docker.com/engine/swarm/configs/): config objects và giới hạn so với persistent application data.
- [Docker Docs — Docker Engine storage](https://docs.docker.com/engine/storage/): phân biệt image layers, writable layer, volumes và mounts.
- [PostgreSQL Documentation — Backup and Restore](https://www.postgresql.org/docs/current/backup.html): logical/physical backups, application-consistent recovery.
- [PostgreSQL Documentation — High Availability, Load Balancing, and Replication](https://www.postgresql.org/docs/current/high-availability.html): primary/replica và WAL-based replication semantics.
