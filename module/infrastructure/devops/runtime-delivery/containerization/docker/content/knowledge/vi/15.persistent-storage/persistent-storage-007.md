# Phạm vi chia sẻ volume giữa nhiều container

Container Docker thường được tạo, dừng và thay thế nhiều lần trong quá trình phát triển hoặc vận hành. Nhưng dữ liệu như file người dùng tải lên, kết quả xử lý, chỉ mục tìm kiếm hoặc dữ liệu của một ứng dụng cần có **vòng đời độc lập với container**. Docker volume cung cấp vùng lưu trữ do Docker Engine quản lý, có thể được mount vào một hoặc nhiều container.

Điểm dễ nhầm là: **nhiều container có thể cùng mount một named volume trên cùng Docker Engine, nhưng hai Docker hosts có volume cùng tên không mặc nhiên chia sẻ dữ liệu**. Đồng thời, việc Docker cho phép nhiều container mount read-write **không đảm bảo ứng dụng có thể ghi đồng thời mà không hỏng dữ liệu**.

Bài thuộc chương **Dữ liệu bền vững** trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nội dung kết nối Docker Engine, volume, mạng, Docker Compose, giới hạn tài nguyên và bảo mật vận hành để giải thích ranh giới chia sẻ, quyền truy cập, tính nhất quán và cách xử lý lỗi khi triển khai.

## 1. Mô hình Docker volume

Docker volume là **đối tượng lưu trữ được quản lý bởi Docker Engine**. Container chỉ nhìn thấy volume tại đường dẫn được mount vào namespace filesystem của mình.

~~~mermaid
flowchart LR
    A["Container A<br/>/app/data"] -->|"Mount read-write"| V["Named volume<br/>shared-data"]
    B["Container B<br/>/mnt/input"] -->|"Mount read-only"| V
    C["Container C<br/>không có mount"] -.->|"Không tự thấy dữ liệu"| V
    V --> S["Volume driver / storage backend"]
~~~

Trong mô hình này, container A và B có đường dẫn nội bộ khác nhau nhưng **cùng tham chiếu đến một vùng lưu trữ**. Container C không tự thấy volume trong filesystem chỉ vì đang chạy trên cùng host.

### 1.1. Volume khác writable layer và bind mount

| Cơ chế | Nguồn dữ liệu | Vòng đời và mục đích |
| --- | --- | --- |
| Writable layer của container | Lớp ghi riêng trên filesystem container | Mất theo container khi bị xóa; phù hợp dữ liệu tạm |
| **Named volume** | Đối tượng volume có tên được Docker quản lý | Có thể tái sử dụng, mount lại khi container thay thế |
| Anonymous volume | Volume có tên ID tự động, không chủ động chọn tên | Có thể còn tồn tại nhưng khó tìm và chia sẻ đúng đối tượng |
| Bind mount | Đường dẫn host **của Docker daemon** | Phù hợp source code và dữ liệu gắn trực tiếp host |
| tmpfs | Vùng nhớ tạm theo runtime/host | Không phải lưu trữ bền vững sau khi mount mất |

Cả volume và bind mount đều có thể xuất hiện tại một đường dẫn như `/data` trong container. Nhưng việc cùng dùng một **đường dẫn đích** không có nghĩa chúng cùng nguồn; ngược lại, hai đường dẫn đích khác nhau vẫn có thể trỏ về một volume.

### 1.2. Volume không thuộc sở hữu của container đã ghi dữ liệu đầu tiên

Giả sử container A ghi `/data/message.txt` trên named volume `shared-data`. Khi A bị xóa, dữ liệu của volume thường vẫn còn. Container B được tạo sau đó và mount **cùng đối tượng** `shared-data` có thể đọc tệp.

Những điều kiện cần đúng:

- B kết nối cùng Docker Engine hoặc backend chia sẻ được cấu hình phù hợp.
- B mount đúng tên volume và đường dẫn đọc.
- Dữ liệu chưa bị xóa hoặc ghi hỏng.
- B có quyền filesystem để đọc.
- Storage backend vẫn sẵn sàng, không gặp lỗi I/O.

**Named volume không phải backup**. Nếu ứng dụng A xóa dữ liệu trong volume, B cũng có thể mất dữ liệu đó.

## 2. Phạm vi định danh và chia sẻ volume

### 2.1. Cùng Docker Engine: cùng tên nguồn thường là cùng volume

Với driver `local` thông thường, một Docker daemon quản lý named volume theo tên. Hai container trên cùng daemon mount cùng `source=shared-data` sẽ sử dụng cùng đối tượng volume.

~~~text
Docker Engine tại host X
  |
  +-- Volume: shared-data
       |
       +-- Container A -> /data
       |
       +-- Container B -> /mnt/shared
~~~

Tên mount point `/data` và `/mnt/shared` là do từng container chọn; **source volume** mới là khóa định danh dữ liệu được chia sẻ.

### 2.2. Khác Docker Engine: cùng tên chưa chắc cùng dữ liệu

~~~text
Host X / Docker daemon X           Host Y / Docker daemon Y
  volume: shared-data                volume: shared-data
        |                                  |
       Data X                             Data Y
        |                                  |
    Container A                        Container B
~~~

Nếu cả hai dùng local volume driver bình thường, **Data X và Data Y tách biệt**. Docker không tự đồng bộ chúng. Điều này vẫn đúng khi hai host tham gia cùng một overlay network hoặc Docker Swarm, trừ khi có storage backend riêng thực hiện việc chia sẻ.

Hãy kiểm tra Docker context đang chọn:

~~~bash
docker context show
docker context ls
~~~

Một lệnh `docker volume inspect shared-data` gửi tới daemon X và một lệnh cùng cú pháp gửi tới daemon Y có thể cho **hai kết quả khác nhau** dù tên trùng.

### 2.3. Docker Desktop có thêm lớp VM

Trên Docker Desktop, daemon Linux có thể chạy trong máy ảo. Trường `Mountpoint` trả về từ `docker volume inspect` thường là đường dẫn theo môi trường của **daemon/VM**, không nhất thiết là thư mục có thể thao tác trực tiếp trên Windows/macOS nơi mở terminal.

Nên quản lý dữ liệu qua Docker volume commands, container được cấp quyền mount và công cụ backup phù hợp; không sửa nội dung ở thư mục dữ liệu nội bộ của daemon một cách tùy tiện.

### 2.4. Volume scope không phải network scope

- Hai container **khác Docker networks** vẫn có thể mount cùng volume trên một daemon.
- Hai container **cùng Docker network** vẫn có thể dùng hai volume khác nhau.
- Overlay networking giúp trao đổi gói tin, **không tự cung cấp distributed filesystem**.
- Compose project là phạm vi tổ chức ứng dụng, **không phải hệ thống ACL để chặn người có quyền Docker API mount volume**.

## 3. Thực hành: ba container cùng truy cập một named volume

Điều kiện: Docker Engine đang hoạt động, có quyền dùng Docker CLI, Linux containers và image `alpine:3.21`. Ví dụ không sử dụng dữ liệu bí mật hoặc cổng mạng.

Để tránh ghi đè dữ liệu của ứng dụng khác, sử dụng tên `shared-volume-lab-007`. Trước khi bắt đầu:

~~~bash
docker volume inspect shared-volume-lab-007
~~~

Nếu volume **đã tồn tại**, hãy chọn tên thực hành khác rồi thay tên nhất quán trong các lệnh. Nếu Docker trả `no such volume`, đó là kết quả bình thường khi tên chưa được dùng.

### Bước 1. Tạo và kiểm tra volume

~~~bash
docker volume create shared-volume-lab-007
docker volume inspect shared-volume-lab-007
~~~

Một phần kết quả có thể có dạng:

~~~json
{
  "Name": "shared-volume-lab-007",
  "Driver": "local",
  "Mountpoint": "/var/lib/docker/volumes/...",
  "Scope": "local"
}
~~~

Đây là **mẫu minh họa**, không phải toàn bộ JSON hay đường dẫn đúng cho mọi host. `Driver: local` và `Scope: local` cho biết phạm vi backend mặc định; không khẳng định khả năng chia sẻ qua nhiều hosts.

### Bước 2. Container A tạo file

~~~bash
docker run -d \
  --name volume-writer-lab-007 \
  --mount type=volume,source=shared-volume-lab-007,target=/shared \
  alpine:3.21 \
  sh -c 'printf "created by writer\n" > /shared/message.txt; sleep 3600'
~~~

Lệnh này khởi động container nền và ghi file vào `/shared`, vốn là mount point của named volume. Lệnh `sleep` giữ container chạy để có thể kiểm tra và thao tác tiếp.

~~~bash
docker exec volume-writer-lab-007 cat /shared/message.txt

docker inspect volume-writer-lab-007 \
  --format '{{json .Mounts}}'
~~~

Output file dự kiến:

~~~text
created by writer
~~~

Đặc biệt hãy xem `Type`, `Name`, `Destination` và `RW` của mount. Đây là bằng chứng runtime đáng tin cậy hơn việc chỉ đọc lệnh `docker run` đã dự định dùng.

### Bước 3. Container B mount cùng volume chỉ để đọc

~~~bash
docker run --rm \
  --mount type=volume,source=shared-volume-lab-007,target=/mnt/shared,readonly \
  alpine:3.21 \
  cat /mnt/shared/message.txt
~~~

Container B sẽ in:

~~~text
created by writer
~~~

Dù A dùng `/shared` và B dùng `/mnt/shared`, **cả hai thấy cùng tệp** do cùng source volume. B được gắn `readonly` nên không thể thay đổi nội dung qua mount này. A vẫn có thể ghi; read-only là thuộc tính **của mount tại B**, không phải khóa toàn volume.

### Bước 4. Container C ghi bổ sung

~~~bash
docker run --rm \
  --mount type=volume,source=shared-volume-lab-007,target=/data \
  alpine:3.21 \
  sh -c 'printf "updated by C\n" >> /data/message.txt'

docker exec volume-writer-lab-007 cat /shared/message.txt
~~~

Kết quả mong đợi:

~~~text
created by writer
updated by C
~~~

Đây là phép thử **ghi tuần tự có kiểm soát**, không phải bằng chứng hai writer đồng thời an toàn. Các điều kiện về khóa tệp, giao dịch và tính nhất quán được trình bày ở mục 7.

### Bước 5. Xóa A nhưng vẫn truy cập được dữ liệu

~~~bash
docker rm -f volume-writer-lab-007

docker run --rm \
  --mount type=volume,source=shared-volume-lab-007,target=/data,readonly \
  alpine:3.21 \
  cat /data/message.txt
~~~

File vẫn có nội dung vì named volume tồn tại độc lập với container A.

### Bước 6. Dọn đúng đối tượng của bài thực hành

Chỉ khi chắc chắn volume thuộc bài này và không còn cần dữ liệu:

~~~bash
docker volume rm shared-volume-lab-007
~~~

Nếu báo volume đang được dùng:

~~~bash
docker ps -a --filter volume=shared-volume-lab-007
~~~

Kiểm tra các container tham chiếu trước khi xóa. Không dùng `docker volume prune` hoặc `docker system prune --volumes` trên host chung chỉ để kết thúc bài học.

## 4. Read-only, read-write và quyền hệ thống tệp

Mỗi container có **cấu hình mount độc lập**, dù cùng source volume.

| Yếu tố | Container writer | Container reader |
| --- | --- | --- |
| Source volume | `shared-data` | `shared-data` |
| Target | `/var/app/data` | `/mnt/input` |
| Mount mode | Read-write | Read-only |
| Đọc file | Theo quyền tệp | Theo quyền tệp |
| Ghi qua mount | Khi backend và quyền cho phép | Bị chặn bởi read-only mount |
| Có thể thấy thay đổi writer? | Có | Có, phụ thuộc cơ chế ghi và tính nhất quán |

### 4.1. Read-only không có nghĩa dữ liệu bí mật được bảo vệ khỏi đọc

`readonly` chặn ghi qua mount của consumer. Nó **không ngăn consumer đọc secret**, không chặn các container khác ghi và không cấm người có quyền Docker daemon tạo thêm container để mount cùng volume.

Vì vậy, một service không đáng tin cậy **không nên** được mount volume chứa khóa riêng hoặc dữ liệu người dùng chỉ vì người quản trị thêm `:ro`. Quyền truy cập Docker API, ranh giới trust và phân quyền file vẫn quan trọng.

### 4.2. UID/GID và quyền tệp có thể khác giữa các container

Một container chạy UID `1000`, container khác chạy UID `65532`. Hai tiến trình truy cập **cùng tệp**, nhưng kết quả `open` hoặc `write` phụ thuộc UID/GID, owner, mode, ACL, SELinux, rootless/user namespace và backend.

Khi chẩn đoán:

~~~bash
docker inspect TEN_CONTAINER \
  --format 'User={{.Config.User}} Mounts={{json .Mounts}}'

docker run --rm \
  --mount type=volume,source=TEN_VOLUME,target=/data,readonly \
  alpine:3.21 ls -ln /data
~~~

Các tên `TEN_CONTAINER`, `TEN_VOLUME` là placeholder; phải thay bằng đối tượng thực. `ls -ln` hiển thị quyền và UID/GID dạng số. Không khắc phục bằng `chmod -R 777` hoặc chạy `--privileged` nếu chưa hiểu nguyên nhân.

### 4.3. Mount cùng volume không đồng nghĩa cùng path trong image

Nếu image A được cấu hình ghi tại `/app/logs`, nhưng runtime mount volume ở `/data`, ứng dụng vẫn ghi vào lớp filesystem ở `/app/logs` **nếu không được cấu hình lại**. Phải đối chiếu đường dẫn thực tế mà ứng dụng ghi với `.Mounts[].Destination`.

Đặc biệt, `WORKDIR` và `VOLUME` trong Dockerfile không tự làm mọi đường dẫn tương đối của ứng dụng nằm trong volume mong muốn.

## 5. Chia sẻ volume giữa các service trong Docker Compose

Ví dụ `compose.yaml`:

~~~yaml
services:
  writer:
    image: alpine:3.21
    command: ["sh", "-c", "echo hello-compose > /shared/hello.txt; sleep 3600"]
    volumes:
      - type: volume
        source: shared
        target: /shared

  reader:
    image: alpine:3.21
    command: ["cat", "/mnt/shared/hello.txt"]
    volumes:
      - type: volume
        source: shared
        target: /mnt/shared
        read_only: true

volumes:
  shared: {}
~~~

Hai service mount cùng key `shared`, nên chúng cùng dùng volume mà Compose quản lý cho project.

Chạy writer trước rồi kiểm tra file đã được tạo:

~~~bash
docker compose up -d writer
docker compose exec writer cat /shared/hello.txt
docker compose run --rm --no-deps reader
docker compose ps
~~~

Khi file tồn tại, reader in `hello-compose`. Nếu writer chưa kịp tạo file ngay khi vừa start, kiểm tra log và thử lại sau khi xác nhận đã ghi. `depends_on` với `service_started` không tự chứng minh writer đã hoàn thành dữ liệu cần thiết.

### 5.1. Key Compose và tên volume thật

Trong file trên, `shared` là **key logic của Compose**, còn named volume thực tế thường được đặt tên theo **project prefix**, ví dụ `myproject_shared`.

Vì vậy:

- Project A có `shared` → thường tạo volume `projectA_shared`.
- Project B cũng có `shared` → thường tạo volume `projectB_shared`.
- Hai volume đó **khác nhau**, dù các service dùng cùng key YAML.

Kiểm tra tên thật thay vì đoán:

~~~bash
docker compose ps -q writer
docker volume ls
docker inspect ID_CONTAINER --format '{{json .Mounts}}'
~~~

Thay `ID_CONTAINER` bằng ID thật được `docker compose ps -q writer` trả về.

### 5.2. Down và down --volumes khác nhau

~~~bash
# Dừng và xóa container/network thuộc project; thường giữ named volume
docker compose down
~~~

Lệnh `docker compose down` thông thường **giữ named volumes** đã khai báo. Khi chạy `up` lại, chúng có thể được tái sử dụng.

Ngược lại:

~~~bash
# CHỈ dùng để dọn dữ liệu thí nghiệm sau khi đã xác nhận
docker compose down --volumes
~~~

`--volumes` yêu cầu xóa các named volumes được quản lý bởi Compose project và những anonymous volumes liên quan. Với dữ liệu thật, đây có thể là thao tác phá hủy không thể đảo ngược nếu không có backup. Phải xác định đúng project, volume, owner và retention trước.

## 6. Chia sẻ giữa hai Compose projects: external volume

Khi muốn project A và project B cùng dùng một volume trên **cùng Docker daemon**, không nên trông chờ hai key `data` mặc định trùng nhau. Hãy tạo volume có chủ sở hữu và lifecycle riêng:

~~~bash
docker volume create cross-project-data
docker volume inspect cross-project-data
~~~

Sau đó khai báo trong mỗi file Compose có nhu cầu:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - data:/shared

volumes:
  data:
    external: true
    name: cross-project-data
~~~

Ý nghĩa:

- `external: true`: Compose kỳ vọng volume đã tồn tại và **không tự quản lý việc tạo/xóa** đối tượng này theo lifecycle project.
- `name: cross-project-data`: dùng chính tên vật lý đó, không thêm prefix project.
- Hai Compose projects cùng daemon có thể mount cùng volume theo cách này.
- Các service có thể đặt tên khác nhau, không cần ở cùng Docker network.

Nếu external volume không tồn tại, Compose thường báo lỗi thay vì tạo một volume mới rỗng. Điều này giúp tránh nhầm mất dữ liệu khi tên volume bị sai.

### 6.1. name mà không external có gì khác?

~~~yaml
volumes:
  data:
    name: cross-project-data
~~~

`name` bỏ project prefix, nhưng volume vẫn được khai báo là tài nguyên Compose **quản lý**, nên có nguy cơ bị ảnh hưởng bởi thao tác `down --volumes` khi share với project khác. Với chia sẻ xuyên project, dùng `external: true` và quy trình quản trị độc lập thường rõ ràng hơn.

Đừng coi Compose project là ranh giới cách ly bảo mật. Bất kỳ chủ thể có đủ quyền Docker API để mount external volume có thể tiếp cận dữ liệu theo quyền thực tế.

## 7. Nhiều container ghi đồng thời: Docker không tự giải quyết race condition

Docker cho phép nhiều container mount cùng volume read-write nếu driver hỗ trợ. Nhưng **Docker volume không phải transaction manager hoặc distributed lock service**.

~~~mermaid
flowchart TD
    A["Writer A"] --> V["Cùng volume"]
    B["Writer B"] --> V
    V --> Q{"Ứng dụng đã kiểm soát đồng thời?"}
    Q -->|Có| S["Nhất quán theo thiết kế"]
    Q -->|Không| R["Mất cập nhật / dữ liệu hỏng / đọc dở"]
~~~

Ví dụ rủi ro:

- Hai writer ghi vào cùng file có thể ghi đè dữ liệu hoặc xen kẽ nội dung.
- Reader có thể đọc file đang được writer ghi một phần.
- Một database engine có thể yêu cầu lock, journal/WAL hoặc chỉ **một server quản lý data directory**.
- Network filesystem và volume plugins có thể có semantics khác local filesystem về khóa, cache, atomic rename, fsync hoặc xử lý kết nối bị mất.
- Một quy trình copy file không đồng nghĩa commit giao dịch.

### 7.1. Các mô hình chia sẻ phù hợp

| Mô hình | Cách tổ chức | Tình huống |
| --- | --- | --- |
| Single writer – multiple readers | Một service ghi, consumer mount read-only | File cấu hình/đầu ra đã hoàn tất |
| Immutable artifacts | Writer xuất tệp mới theo phiên bản rồi công bố manifest/đường dẫn | Pipeline batch, publish tệp |
| Application-level locking | Nhiều writer dùng khóa/protocol được kiểm thử với backend | Workload hỗ trợ write concurrency |
| Database riêng | Một DB quản lý file dữ liệu, các ứng dụng giao tiếp qua DB protocol | Dữ liệu giao dịch, SQL |
| Object storage / queue | Các service trao đổi qua API và semantics phân tán | Multi-host, scale lớn, xử lý tác vụ |

**Không gắn cùng thư mục dữ liệu PostgreSQL/MySQL read-write vào hai server database rồi coi đó là replication hoặc high availability.** Phải sử dụng kiến trúc HA/replication và tài liệu phù hợp của database.

### 7.2. Read-only không làm dữ liệu tự nhất quán

Container B có read-only mount vẫn có thể đọc **trạng thái dở dang** do A đang ghi. Nếu consumer yêu cầu dữ liệu đầy đủ, ứng dụng nên dùng cơ chế publish có kiểm soát như ghi tệp tạm rồi đổi tên phù hợp, checksum/manifest, locks hoặc snapshot theo backend.

Read-only cũng không tạo version history, rollback hay backup. Writer xóa dữ liệu sẽ ảnh hưởng reader.

## 8. Docker Swarm và nhiều hosts: local volume không đồng bộ

Giả sử service Docker Swarm có replicas trên ba node:

~~~text
Node A -> local volume shared-data -> Data A
Node B -> local volume shared-data -> Data B
Node C -> local volume shared-data -> Data C
~~~

Nếu mỗi node dùng driver `local` thông thường, ba volume này **không phải một kho dữ liệu chia sẻ**, dù cùng tên và nằm trong một Swarm cluster.

Overlay network chỉ giải quyết giao tiếp mạng. Khi scheduler di chuyển task sang node khác, ứng dụng có thể thấy volume mới rỗng hoặc dữ liệu của node đó, không phải dữ liệu ở node cũ.

### 8.1. Khi nào dùng remote/shared volume driver?

Chỉ khi backend thực sự đáp ứng nhu cầu:

1. Cung cấp dữ liệu cho những host nào? Có mount đồng thời được không?
2. Hỗ trợ read-write một node, nhiều node, hay chỉ read-only?
3. Cơ chế khóa, cache coherence, fsync và atomic operation như thế nào?
4. Phân quyền UID/GID, IAM, TLS, encryption và audit được thực hiện ở đâu?
5. Khi worker chết, volume có thể detach/attach, failover và phục hồi ra sao?
6. Backup, snapshot và disaster recovery có tương thích ứng dụng không?
7. Khi mạng bị chia cắt, ứng dụng giữ được nhất quán hay có nguy cơ split-brain?

Một driver remote hoặc metadata `Scope: global` **không tự chứng minh** nhiều writer an toàn. Cần tài liệu backend và thử nghiệm trên đúng topology production.

### 8.2. Lựa chọn thay thế cho volume chia sẻ đa host

Trong nhiều hệ thống, sử dụng database chuyên trách, object storage hoặc message queue phù hợp hơn việc chia sẻ trực tiếp một filesystem qua nhiều node. Chúng cung cấp giao thức ứng dụng và semantics riêng để giải quyết concurrency, retry và nhất quán.

Với workload chỉ chạy một replica, có thể cân nhắc lưu trữ gắn theo node cùng **ràng buộc placement** và chiến lược phục hồi; không tự coi đây là tính sẵn sàng cao.

## 9. Mount vào thư mục đã có dữ liệu: copy-up và che nội dung

### 9.1. Empty volume có thể nhận nội dung từ image

Khi một volume rỗng được mount vào thư mục image vốn có file, Docker có hành vi mặc định là **sao chép nội dung hiện có vào volume** ở những điều kiện phù hợp. Đây thường được gọi là *copy-up*.

~~~text
Image: /app/default.json
  |
  +-- Lần đầu mount empty named volume vào /app
                 |
                 +-- Docker có thể đưa default.json vào volume
~~~

Sau đó, container B mount cùng volume sẽ thấy nội dung volume, chứ không được cấp một bản sao mới riêng.

Nếu volume **đã có dữ liệu**, dữ liệu volume hiện lên tại mount point và **che** nội dung cùng đường dẫn trong image. Đây là nguyên nhân phổ biến khiến một executable hoặc file cấu hình trong image có vẻ “biến mất” khi thêm mount.

### 9.2. Tùy chọn volume-nocopy

Có thể tắt việc sao chép dữ liệu ban đầu khi mount volume bằng tùy chọn tương ứng:

~~~bash
# Cú pháp minh họa; chỉ chạy khi image và volume đã được kiểm tra
docker run \
  --mount type=volume,source=my-volume,target=/app,volume-nocopy \
  my-image:1.0
~~~

Với Compose, cú pháp long volume hỗ trợ `volume.nocopy` khi schema/phiên bản tương ứng cho phép.

**Khác với volume, bind mount không tự copy nội dung sẵn có trong image sang thư mục host.** Nó thường che nội dung ở đường dẫn đích. Đừng dựa vào copy-up như một cơ chế database migration; hãy dùng công cụ khởi tạo/migration của ứng dụng.

## 10. Backup, restore và vòng đời dữ liệu

| Thao tác | Ảnh hưởng thông thường tới named volume |
| --- | --- |
| `docker stop CONTAINER` | Container dừng, volume giữ dữ liệu |
| `docker rm CONTAINER` | Xóa container, named volume không tự bị xóa |
| Tạo container mới mount cùng volume | Có thể dùng lại dữ liệu |
| `docker compose down` | Thông thường giữ named volume |
| `docker compose down --volumes` | Có thể xóa volume do project quản lý, **rất nguy hiểm** |
| `docker volume rm NAME` | Yêu cầu xóa volume và dữ liệu theo backend khi không còn được dùng |
| Đổi Docker context | Có thể gặp một volume khác cùng tên |
| `docker image rm IMAGE` | Không tự xóa named volume của container |

### 10.1. Backup file qua một helper container

Sau khi kiểm tra rằng volume thực sự thuộc ứng dụng của mình và đã áp dụng cơ chế **snapshot/quiesce** phù hợp, có thể stream dữ liệu ra một archive trên máy chạy CLI:

~~~bash
docker run --rm \
  --mount type=volume,source=mydata,target=/data,readonly \
  alpine:3.21 \
  tar -czf - -C /data . > mydata-backup.tar.gz
~~~

Trong ví dụ, `mydata` là placeholder cho **volume có thật**. Lệnh `>` lưu archive ở máy đang chạy Docker CLI; với Docker daemon từ xa, dữ liệu được truyền qua kết nối tới CLI.

**Quan trọng:** read-only mount của helper không làm writer khác dừng ghi. Với database đang hoạt động, bản sao file-level có thể **không nhất quán**. Dùng backup được database/backend hỗ trợ, hoặc checkpoint/snapshot/quiesce đúng quy trình.

Backup phải có quyền truy cập hạn chế, encryption nếu cần, retention và **kiểm thử restore**. Một archive tồn tại chưa chứng minh khôi phục được ứng dụng.

### 10.2. Restore an toàn

Khi khôi phục dữ liệu, nên:

1. Xác định chính xác Docker daemon/context và volume đích.
2. Có bản backup hợp lệ và kiểm tra checksum/phiên bản.
3. Dừng hoặc điều phối các writer phù hợp.
4. Restore vào **volume thử nghiệm mới**, xác minh owner/mode và dữ liệu.
5. Chạy kiểm tra chức năng rồi mới chuyển ứng dụng sang dữ liệu đã khôi phục.

Không ghi đè thư mục dữ liệu production đang được nhiều service sử dụng chỉ vì một helper container có quyền truy cập.

## 11. Bảo mật khi chia sẻ volume

Volume không phải secret store và không phải ranh giới bảo mật khỏi người có quyền điều khiển Docker Engine.

Các rủi ro cần xem:

- **Lộ dữ liệu:** reader read-only vẫn có thể đọc toàn bộ dữ liệu được cấp quyền.
- **Ghi hỏng:** một container bị xâm nhập có thể xóa hoặc mã hóa dữ liệu dùng chung.
- **Docker socket:** quyền điều khiển daemon rootful thường tương đương quyền rất mạnh trên host, bao gồm khả năng tạo container mount dữ liệu.
- **UID/GID khác nhau:** tên người dùng trong image không bảo đảm quyền tương ứng trên cùng filesystem.
- **Remote storage secrets:** driver/backend có thể cần credential, cần quản lý qua secret/host policy.
- **Backup leakage:** bản sao lưu có thể chứa dữ liệu cá nhân và khóa riêng.
- **Coupling:** hai Compose projects dùng chung volume có thể ảnh hưởng lẫn nhau khi một project đổi schema hoặc xoá file.

Checklist vận hành: xác định owner của volume, writer duy nhất hoặc giao thức đồng thời, quyền RO/RW tối thiểu, UID/GID, backup/restore, encryption, quota/cảnh báo dung lượng, driver/backend và chính sách xóa dữ liệu. Không mount toàn bộ volume dữ liệu cho service không cần truy cập.

## 12. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Hai container trên cùng host không thấy cùng file | Nhầm source volume hoặc đang dùng khác daemon/context | `docker context show`, `docker inspect .Mounts` |
| Hai node Swarm cùng tên volume nhưng dữ liệu khác | Driver `local` lưu riêng từng node | Kiểm tra host, driver, backend và placement |
| Reader không ghi được | Mount read-only hoặc quyền filesystem không phù hợp | Xem `RW`, UID/GID và file mode |
| Reader không đọc được | UID/GID/ACL/SELinux hoặc file permissions | Inspect user, `ls -ln`, log ứng dụng |
| File có trong image nhưng mất khi container chạy | Mount che file ở đích | So sánh image layout và `.Mounts[].Destination` |
| Container mới thấy file “lạ” | Volume từng được sử dụng hoặc copy-up lúc khởi tạo | Inspect volume, kiểm tra lifecycle |
| Project A và B không share dù cùng key `data` | Compose tự prefix theo tên project | So sánh tên vật lý; cân nhắc external volume |
| `down -v` khiến mất dữ liệu | Xóa named volume thuộc Compose | Backup/restore; xem policy dọn dẹp |
| Hai writer làm hỏng data | Thiếu concurrency control hoặc backend không phù hợp | Log ứng dụng, locks, hướng dẫn database |
| Backup không thể restore database | Sao chép file trong lúc writer đang hoạt động | DB-aware backup và restore test |
| `docker volume rm` báo volume đang dùng | Còn container tham chiếu, kể cả container đã dừng | `docker ps -a --filter volume=...` |
| `Mountpoint` không thấy trên laptop | Volume nằm trên daemon host/VM | Docker context, Docker Desktop |
| Container thêm volume mới nhưng thấy rỗng | Mount sai source hoặc đang ở host khác | Kiểm tra `docker volume inspect` và `.Mounts` |
| Dùng chung volume làm nhiều service cùng hết dung lượng | Một backend/quota chung | Metric storage, inode, error log và cảnh báo |

### 12.1. Bộ lệnh kiểm tra có thể tái sử dụng

~~~bash
# 1. Đúng Docker daemon?
docker context show

# 2. Volume nào, driver và mountpoint nào?
docker volume inspect TEN_VOLUME

# 3. Những container nào đang tham chiếu?
docker ps -a --filter volume=TEN_VOLUME

# 4. Đối với từng container, xem mount thực tế
docker inspect TEN_CONTAINER --format '{{json .Mounts}}'

# 5. Kiểm tra user chạy trong container
docker inspect TEN_CONTAINER --format 'User={{.Config.User}}'

# 6. Lỗi truy cập dữ liệu có xuất hiện trong log?
docker logs --tail 100 TEN_CONTAINER
~~~

Thay tên/ID bằng giá trị thật. Nếu có nhiều Docker hosts, lặp lại kiểm tra ở **mỗi daemon** thay vì so sánh tên volume một lần rồi kết luận đã cùng dữ liệu.

Hãy trả lời ba câu hỏi trước khi sửa lỗi: **(1) volume là đối tượng nào, trên backend nào; (2) từng container mount vào đâu, RO/RW và user nào; (3) ứng dụng có quy tắc ghi đồng thời và backup phù hợp không?**

## 13. Câu hỏi tự kiểm tra

1. **Hai container cùng Docker Engine mount cùng named volume tại hai đường dẫn khác nhau có thấy cùng dữ liệu không?** Có, nếu backend và quyền cho phép.
2. **Xóa container tạo file có tự xóa named volume không?** Thông thường không.
3. **Hai Docker hosts cùng có local volume tên `shared-data` có tự đồng bộ không?** Không.
4. **Các container khác network có thể cùng mount volume không?** Có, vì network và storage là hai phạm vi độc lập.
5. **Hai Compose projects cùng khai báo key `data` có tự dùng chung volume không?** Không; tên volume thực tế thường mang prefix project.
6. **Muốn dùng chung volume xuyên Compose projects cần gì?** Tạo named volume có chủ ý và dùng `external: true` cùng tên vật lý trên cùng daemon/backend.
7. **Reader mount RO có ngăn writer khác ghi không?** Không.
8. **RO có ngăn reader đọc secret trong volume không?** Không, RO chỉ cấm ghi qua mount.
9. **Gắn cùng volume RW vào hai database servers có tự tạo replication không?** Không; phải theo giao thức và thiết kế HA của database.
10. **Overlay network có chia sẻ local volume đa host không?** Không.
11. **Vì sao tệp trong image biến mất sau mount?** Mount che nội dung cùng đường dẫn; volume có thể có dữ liệu cũ.
12. **Khi mount empty volume lên thư mục image có file, Docker có thể làm gì?** Có thể copy nội dung image vào volume theo mặc định.
13. **`docker compose down` và `down -v` khác nhau ở đâu?** Cờ `-v` yêu cầu xóa các volume được Compose quản lý; rất nguy hiểm với dữ liệu thật.
14. **Helper backup mount read-only có bảo đảm snapshot nhất quán không?** Không; writer khác vẫn có thể ghi.
15. **Dấu hiệu kiểm tra cùng volume đáng tin cậy là gì?** So sánh source/type/name/driver trong `Mounts` trên đúng Docker daemon và thử dữ liệu vô hại.

## Tài liệu tham khảo

- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volume, mounts, chia sẻ và copy-up.
- [Docker Docs – Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): so sánh bind mount với volume.
- [Docker Docs – docker volume create](https://docs.docker.com/reference/cli/docker/volume/create/): tạo volume và cấu hình driver.
- [Docker Docs – docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/): metadata của volume.
- [Docker Docs – Compose volumes](https://docs.docker.com/reference/compose-file/volumes/): key logic, `external`, `name` và vòng đời.
- [Docker Docs – Compose service volumes](https://docs.docker.com/reference/compose-file/services/#volumes): cấu hình mount read-only.
- [Docker Docs – docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): xóa container/network và tùy chọn xóa volume.
- [Docker Docs – Back up, restore or migrate data volumes](https://docs.docker.com/engine/storage/volumes/#back-up-restore-or-migrate-data-volumes): backup dữ liệu volume.

**Mô hình ghi nhớ:** **Cùng named volume trong cùng Docker daemon/backend → nhiều container có thể nhìn cùng dữ liệu**, dù mount tại đường dẫn khác nhau. **Cùng tên volume trên hai hosts dùng driver local → không tự là một dữ liệu**. Compose mặc định quản lý volume theo project; dùng external volume cho chia sẻ có chủ đích. **Khả năng mount cùng volume không bảo đảm ghi đồng thời an toàn**: phải kiểm soát writer, RO/RW, quyền filesystem, consistency, backup và storage driver trước khi áp dụng trong production.
