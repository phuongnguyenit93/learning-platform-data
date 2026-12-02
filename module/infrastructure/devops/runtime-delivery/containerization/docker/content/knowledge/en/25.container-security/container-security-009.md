# Giới hạn đường dẫn gắn ngoài và quyền đọc ghi

Một container được chạy bằng user không phải root và có root filesystem chỉ đọc, nhưng vẫn được gắn thư mục `/srv` của Docker host với quyền ghi. Một lỗi thực thi lệnh trong ứng dụng có thể khiến kẻ tấn công sửa dữ liệu của dịch vụ khác hoặc thay file cấu hình được đặt trên host. Ở tình huống khác, một container chỉ cần đọc file cấu hình, nhưng Compose lại mount toàn bộ thư mục dự án — bao gồm `.env`, khóa riêng, mã nguồn và file backup — vào container. Cả hai cấu hình đều **trao quyền nhiều hơn nhu cầu thực**.

Vì vậy, bảo mật container không dừng ở `USER`, `no-new-privileges` hay `--read-only`. Cần giới hạn **đúng đường dẫn nào của host hoặc storage được gắn vào container, được gắn ở đâu, ai có thể đọc/ghi, dữ liệu có được chia sẻ với container khác không và vòng đời dữ liệu ra sao**.

Bài này thuộc chương **Bảo mật container** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Trong bối cảnh nắm Docker Engine, image, container, mạng, volume, Dockerfile/BuildKit và Compose, chúng ta tập trung vào kiểm soát mount để giảm bề mặt tấn công, hạn chế sửa dữ liệu ngoài ý muốn, bảo vệ chuỗi cung ứng và chẩn đoán lỗi vận hành có bằng chứng.

**Kết quả học tập:** người học có thể phân loại bind mount, volume, tmpfs và secret/config mount; xây dựng ma trận quyền truy cập; dùng `--mount` hoặc Compose long syntax với `read_only`; xác minh `Source`, `Destination`, `RW` bằng `docker inspect`; phân biệt quyền trên root filesystem với quyền mount; và kiểm thử cách ly đọc/ghi mà không phá dữ liệu của host.

## 1. Tư duy nền tảng: mount mở rộng phạm vi truy cập của container

Image chứa hệ thống tệp nền, còn container có một lớp ghi riêng theo storage driver. **Mount** đưa một hệ thống tệp, thư mục hoặc file khác vào namespace của container tại một **đường dẫn đích**.

```mermaid
flowchart LR
    HOST["Docker host / Engine"] --> H1["/srv/app/config"]
    HOST --> H2["/srv/app/data"]
    VOL["Docker-managed volume"] --> V["app-state"]
    H1 -->|"bind, read-only"| C1["Container /etc/app"]
    H2 -. "không gắn nếu không cần" .-> C2["Container"]
    V -->|"volume, writable"| C3["Container /data"]
    TMP["Tmpfs"] -->|"writable, ephemeral"| C4["Container /tmp"]
```

Không phải mọi đường dẫn trong container đều là một mount. Cần phân biệt:

- `/app` đến từ image hoặc writable layer nếu không có mount khác.
- `/etc/app` có thể là một **bind mount** từ file hoặc thư mục host.
- `/data` có thể là **named volume** do Docker quản lý.
- `/tmp` có thể là **tmpfs** tồn tại theo vòng đời mount/container.
- `/run/secrets/...` có thể là dữ liệu được cơ chế secrets của nền tảng đưa vào.

**Rủi ro cốt lõi:** khi mount một phần dữ liệu từ ngoài container vào trong, process được quyền truy cập dữ liệu đó theo **quyền của mount, UID/GID, ACL, security modules và các chính sách liên quan**. Namespace không tự biến dữ liệu đã mount thành dữ liệu chỉ đọc hoặc vô hại.

## 2. Quy tắc tối thiểu đặc quyền cho mounts

Với từng service, nên xác định đồng thời bốn ranh giới:

1. **Phạm vi đường dẫn:** chỉ gắn file hoặc thư mục con thật sự cần, không gắn cả cây thư mục cha.
2. **Chiều truy cập:** read-only cho cấu hình/dữ liệu chỉ đọc; chỉ bật read-write nơi ứng dụng có nhu cầu ghi được xác minh.
3. **Đối tượng truy cập:** service/UID/GID nào được đọc hoặc ghi; có container thứ hai dùng chung dữ liệu không?
4. **Vòng đời và nguồn gốc:** dữ liệu thuộc host, named volume, tmpfs hay secret manager; ai backup, cập nhật và xóa nó?

Một ứng dụng HTTP đọc cấu hình và lưu upload có thể có hợp đồng như sau:

| Dữ liệu | Nguồn | Đích trong container | Chế độ | Chủ thể được phép |
| --- | --- | --- | --- | --- |
| Mã ứng dụng | Image | `/app` | Chỉ đọc ở runtime | Application user |
| Cấu hình không nhạy cảm | Bind/config mount | `/etc/myapp/config.yaml` | **Read-only** | Application user |
| Upload | Named volume/object storage | `/data/uploads` | **Read-write** | Writer service có quyền |
| File báo cáo cho service đọc | Named volume | `/data/reports` | **Read-only** | Reader service |
| File tạm | Tmpfs | `/tmp` | Read-write, dung lượng giới hạn | Application user |
| Secret | Secret mount | `/run/secrets/db_password` | Chỉ đọc, quyền tối thiểu | Service được cấp |
| Docker socket | Docker host | `/var/run/docker.sock` | **Không mount** | Không cấp cho app thông thường |
| `/`, `/etc`, `/home`, `/var/lib/docker` của host | Docker host | Không có | **Không mount** | Không cấp |

**Đừng dùng `:rw` chỉ vì đó là mặc định.** Mỗi writable mount phải có lý do nghiệp vụ và phương án giảm tác động khi ứng dụng bị chiếm quyền.

## 3. Ba kiểu lưu trữ thường gặp: bind, volume và tmpfs

| Thuộc tính | Bind mount | Named volume | Tmpfs |
| --- | --- | --- | --- |
| Nguồn | Path cụ thể của Docker host | Volume do Docker/driver quản lý | Bộ nhớ/kernel mount |
| Dùng cho | Source dev, cấu hình host, file giao tiếp đã kiểm soát | State cần giữ qua recreate, dữ liệu service | File tạm, socket/cache ngắn hạn |
| Chia sẻ được giữa containers? | Có, nếu gắn cùng host path | Có, nếu gắn cùng volume | Thông thường không tự chia sẻ như named volume |
| Read-only? | Có | Có | Tùy mount/thiết kế |
| Ghi ảnh hưởng tới host? | Trực tiếp vào source path của host | Vào storage backend/host nơi volume lưu | Gây áp lực memory, không phải dữ liệu bền |
| Tồn tại sau xóa container? | Host path còn theo lifecycle host | Volume thường còn nếu chưa bị xóa | Không |
| Phụ thuộc host path? | **Rất rõ** | Ít phụ thuộc path host cụ thể hơn | Phụ thuộc kernel/runtime |
| Rủi ro chính | Mount nhầm thư mục nhạy cảm, sai UID/ACL, đè file host | Chia sẻ quyền ghi, sai volume/backup, xóa nhầm | Hết quota/memory, lộ dữ liệu tạm nếu quản lý sai |

**Một named volume không tự bảo mật hơn về mọi mặt:** nếu hai containers cùng được gắn volume read-write, cả hai đều có thể sửa dữ liệu trong phạm vi quyền filesystem cho phép. Ưu điểm là giảm phụ thuộc đường dẫn host và tách vòng đời storage khỏi writable layer của container.

## 4. Bind mount: đường dẫn nguồn là của Docker daemon

Ví dụ trên **Linux Docker host**:

```bash
docker run --rm \
  --mount type=bind,source=/srv/myapp/config,target=/etc/myapp,readonly \
  alpine:3.21 \
  sh -c 'ls -la /etc/myapp'
```

Đường dẫn `/srv/myapp/config` là **source trên host mà Docker Engine thực sự chạy**, không phải một đường dẫn bất kỳ trên máy dùng Docker CLI.

### Khi Docker CLI và daemon ở hai máy khác nhau

```bash
docker context show
```

Nếu context đang trỏ tới một Engine từ xa, source path được kiểm tra/mount trong **filesystem của remote Docker host**. Docker không tự sao chép thư mục trên laptop sang host từ xa chỉ vì CLI đã được gọi với `--mount type=bind`.

Với Docker Desktop, Linux containers chạy qua một lớp Linux VM/WSL/file sharing; đường dẫn host có thể được chia sẻ theo cơ chế của Desktop, và semantics UID/GID/performance không hoàn toàn trùng Linux native.

**Hệ quả bảo mật:** cần kiểm soát quyền trên **đúng host/VM**, không chỉ kiểm tra local folder trên máy phát triển.

### Source phải được chỉ định hẹp

Không nên:

```bash
# PHẢN VÍ DỤ — không chạy trên host thật.
docker run -v /:/host:rw IMAGE
```

Nó trao cho container một đường nhìn rất rộng vào host filesystem, có thể gồm file cấu hình, dữ liệu của service khác và secrets; nếu đi kèm quyền mạnh, hậu quả có thể nghiêm trọng.

Đúng hơn, nếu chỉ cần đọc cấu hình:

```bash
docker run --rm \
  --mount type=bind,source=/srv/myapp/public-config,target=/etc/myapp,readonly \
  IMAGE
```

Trong mọi trường hợp phải xác nhận source thực sự là thư mục dự kiến và không chứa dữ liệu nhạy cảm ngoài nhu cầu.

## 5. Cú pháp `-v` và `--mount`: khác biệt quan trọng khi source không tồn tại

Docker hỗ trợ hai cách phổ biến để khai báo bind mount:

```bash
docker run \
  -v /srv/myapp/public-config:/etc/myapp:ro \
  IMAGE
```

```bash
docker run \
  --mount type=bind,source=/srv/myapp/public-config,target=/etc/myapp,readonly \
  IMAGE
```

Cả hai có thể tạo bind mount read-only khi source hợp lệ, nhưng **không đồng nhất mọi hành vi**.

### Bẫy khi nhập sai host path

Với cú pháp `-v`/`--volume`, Docker thường **tự tạo source directory** nếu đường dẫn host chưa tồn tại trong trường hợp bind mount phù hợp. Tác giả chỉ gõ sai tên thư mục có thể nhận một thư mục rỗng ngoài ý muốn.

Ngược lại, cú pháp `--mount type=bind` trong hành vi thông thường **báo lỗi nếu bind source path chưa tồn tại**. Đây thường là lựa chọn tốt hơn cho script triển khai cần **fail fast** khi cấu hình host bị thiếu.

Ví dụ:

```text
Mong muốn: /srv/myapp/config
Gõ nhầm:  /srv/myapp/confg

Dùng cú pháp tự tạo path:
  Có nguy cơ có thư mục /srv/myapp/confg rỗng
  Container khởi động với cấu hình thiếu hoặc sai

Dùng --mount type=bind:
  Có thể thất bại ngay vì source không tồn tại
  Dễ nhận diện sai đường dẫn
```

**Không thử `-v /srv/...` trên host production chỉ để kiểm tra khả năng tự tạo source.** Hãy xem path một cách read-only trước khi chạy container và chọn cấu hình không tạo path ngầm.

### Khi source là file

Nếu dự định mount một file cấu hình nhưng host source chưa tồn tại, hành vi tự tạo directory có thể khiến mount lỗi kiểu *not a directory* hoặc container nhận sai loại filesystem node. Không nên coi thông báo ấy là lỗi ứng dụng; nguyên nhân là **loại source/target không khớp**.

## 6. `readonly` / `:ro` nghĩa là gì?

Có hai mức phổ biến:

```bash
docker run --rm \
  --mount type=bind,source=/srv/myapp/config,target=/etc/myapp,readonly \
  IMAGE
```

và:

```bash
docker run --rm \
  --mount type=volume,source=shared-data,target=/data,readonly \
  IMAGE
```

Cả hai yêu cầu container **không được ghi thông qua mount đó**.

### Read-only mount không bảo đảm nguồn không ai sửa được

Giả sử:

```text
Container A: /data → volume shared-data, read-only
Container B: /data → volume shared-data, read-write
Host/admin:   có thể sửa hoặc quản lý nguồn theo quyền
```

Container A không được sửa qua mount riêng của nó; **container B vẫn có thể cập nhật** nội dung volume. Khi A đọc lại file, nó có thể thấy dữ liệu mới.

Do đó:

- Read-only **không phải snapshot**.
- Read-only **không phải kiểm soát toàn bộ vòng đời nguồn**.
- Read-only **không chứng minh tính toàn vẹn hay nguồn gốc dữ liệu**.
- Read-only không ngăn ứng dụng đọc và gửi dữ liệu nhạy cảm ra ngoài mạng.
- Một người có quyền Docker Engine/host có thể tạo container khác với cấu hình mount khác.

### Phạm vi của cờ read-only

`read_only: true` trên một mount áp dụng cho **đường dẫn được mount**. Nó không tự làm những path khác trong container trở thành read-only. Ngược lại, `--read-only` hoặc Compose `read_only: true` ở **service level** áp dụng cho **root filesystem của container**, nhưng các mount writable riêng có thể vẫn ghi được.

Không đánh đồng hai trường:

```yaml
services:
  app:
    read_only: true      # Root filesystem của container
    volumes:
      - type: volume
        source: app-data
        target: /data
        read_only: false  # Mount /data vẫn có thể ghi
volumes:
  app-data:
```

**Cần kiểm tra thực tế cả `ReadonlyRootfs` và `Mounts[].RW`.**

## 7. Quyền đọc/ghi không chỉ do `:ro` hay `:rw`

Trên Linux, quyền hiệu lực phụ thuộc nhiều tầng:

```mermaid
flowchart TD
    P["Process cần mở /data/file"] --> M{"Mount cho phép kiểu truy cập?"}
    M -->|Không, mount read-only| DENY["Bị từ chối"]
    M -->|Có| U{"UID/GID, DAC và ACL cho phép?"}
    U -->|Không| DENY
    U -->|Có| L{"LSM/namespace và policy khác cho phép?"}
    L -->|Không| DENY
    L -->|Có| A["Truy cập có thể thành công"]
```

Các lớp thường phải kiểm tra:

1. **Mount mode:** read-only hay read-write.
2. **Owner/group/mode bits:** `r`, `w`, `x` của file và mọi thư mục cha.
3. **POSIX ACL:** nếu filesystem hỗ trợ.
4. **User namespaces/rootless Docker:** UID/GID bên trong có thể được ánh xạ sang ID khác trên host.
5. **SELinux/AppArmor:** chính sách bắt buộc có thể chặn ngay cả khi mode bits cho phép.
6. **Filesystem/driver:** remote volume, NFS, root squash, readonly backend, thiếu quota hoặc lỗi I/O.
7. **Ứng dụng:** chính nó có thể dùng sai path, đổi quyền, giới hạn file hoặc chạy bằng user khác mong đợi.

Ví dụ:

```text
Bind source trên Linux host: UID 1000, GID 1000, mode 0750
Container process:           UID 10001, GID 10001
Mount:                       read-write
```

Dù mount `rw`, UID 10001 có thể **không ghi được**, vì không phải owner và không có quyền group phù hợp.

**`rw` chỉ nói mount không chặn ghi theo chính sách đó; nó không tự cấp quyền ghi filesystem.**

## 8. UID/GID, `USER`, Compose `user` và quyền trên host

Trong Dockerfile:

```dockerfile
USER 10001:10001
```

Ở Compose:

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
```

Hai cấu hình liên quan tới danh tính thực thi của process, **không tự chown source của một bind mount hoặc named volume**. Named user `app` và numeric UID cần được phân biệt; kernel hạch toán quyền theo IDs và chính sách liên quan.

### Kiểm tra UID/GID bên trong container

```bash
docker exec CONTAINER_NAME id
docker exec CONTAINER_NAME ls -ldn /data
```

### Kiểm tra trên Linux host

```bash
stat -c '%u:%g %a %n' /srv/myapp/data
```

`CONTAINER_NAME` và `/srv/myapp/data` chỉ là ví dụ, phải thay bằng đối tượng thật. Đối chiếu quyền `x` trên **các thư mục cha**, không chỉ quyền của file đích.

### Vì sao không sửa bằng `chmod -R 777`?

Cấp quyền ghi cho mọi user trong cả cây dữ liệu thường vượt quá nhu cầu và có thể làm lộ dữ liệu. Thay vào đó:

- Cấp owner đúng cho một directory được quản lý.
- Dùng group và group write có kiểm soát nếu nhiều writers cần hợp tác.
- Dùng ACL hẹp theo principal khi cần.
- Tách reader/writer vào những mount modes khác nhau.
- Tạo bước init/provisioning **có giới hạn, được phê duyệt** để sửa volume legacy.
- Không thay quyền host path ngoài phạm vi đã xác minh.

**Không chown/chmod một cây thư mục production lớn** khi chưa tính backup, downtime và ảnh hưởng tới các services khác.

## 9. Named volume và dữ liệu đã tồn tại: bẫy ownership và copy-up

Khi mount một named volume lên `/data`, dữ liệu/metadata tại mount target **che nội dung `/data` trong image**. Những file Dockerfile tạo ở `/data` không mặc nhiên hiện ra khi volume đã có dữ liệu khác.

Với **volume mới và rỗng**, Docker có thể sao chép dữ liệu ban đầu từ image directory vào volume theo cơ chế volume initialization, trừ khi bật `volume-nocopy` hoặc lựa chọn tương ứng. Nhưng không nên dựa vào việc này để sửa quyền của **volume cũ**.

```dockerfile
RUN mkdir -p /data && chown 10001:10001 /data
USER 10001:10001
```

Chỉ thị `chown` ở build time áp dụng cho filesystem của image. Nếu volume hiện tại được tạo từ trước và owned by root, `USER 10001` vẫn có thể gặp `Permission denied`.

### Quyền volume phải được xem như dữ liệu vận hành

Trước khi khởi chạy:

```bash
docker volume inspect VOLUME_NAME
docker container inspect CONTAINER_NAME --format '{{json .Mounts}}'
```

Nếu thật sự cần di chuyển quyền:

- Ghi nhận tên volume chính xác và backup.
- Xác định UID/GID đích theo image và orchestration.
- Đo lượng dữ liệu và thời gian tác động.
- Chọn công cụ/storage-specific provisioning.
- Không sửa quyền toàn volume một cách vô thức chỉ vì một process báo lỗi.
- Sau migration, kiểm thử **đọc + ghi**, restart và recreate an toàn.

### `volume.nocopy`

Compose hỗ trợ thuộc tính `volume.nocopy` trên những phiên bản và đường build phù hợp:

```yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - type: volume
        source: app-data
        target: /data
        volume:
          nocopy: true

volumes:
  app-data:
```

Điều này giúp tránh việc tự sao chép nội dung mount target từ image vào volume mới. Nó **không tự tạo dữ liệu cần thiết, chown volume hoặc làm dữ liệu bền hơn**. Hãy dùng khi biết rõ lifecycle/bootstrap storage.

## 10. Read-only bind mount cho config và dữ liệu tham chiếu

Nếu API chỉ cần đọc file cấu hình:

```yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - type: bind
        source: ./public-config/app.yaml
        target: /etc/myapp/app.yaml
        read_only: true
        bind:
          create_host_path: false
```

**Đây là cấu hình cấu trúc, chưa thể chạy nếu image/host file không tồn tại.** Với Docker Compose hỗ trợ `bind.create_host_path: false`, khi source path không tồn tại, cấu hình nên **báo lỗi thay vì tạo path ngầm** như một số dạng short syntax.

### Gắn cả directory hay chỉ một file?

Gắn cả directory:

```yaml
source: ./public-config
target: /etc/myapp
```

cho phép container nhìn thấy mọi file được host đặt trong directory ấy, kể cả những file vô tình được thêm về sau.

Gắn một file:

```yaml
source: ./public-config/app.yaml
target: /etc/myapp/app.yaml
```

giảm phạm vi file nhìn thấy, phù hợp khi ứng dụng chỉ cần một config artifact.

Nhưng phải cân nhắc cách ứng dụng reload config. Một mount chỉ một file có thể có hành vi khác khi hệ thống quản lý cấu hình **thay file bằng rename/atomic replace** trên host; container có thể tiếp tục nhìn thấy đối tượng file cũ tùy kiểu bind/FS. Nếu cần reload linh hoạt, nên thiết kế cách phát hành cấu hình và kiểm chứng trực tiếp, không chỉ đổi path.

### Không mount `.env` hoặc private key directory không cần thiết

Một file chỉ đọc **vẫn bị đọc được** nếu process có quyền. Do đó read-only không thay thế việc **không mount các secrets ngoài phạm vi**.

Ví dụ không nên:

```yaml
# PHẢN VÍ DỤ — phạm vi quá rộng.
services:
  api:
    image: example/api:1.0
    volumes:
      - ./home-directory:/host-home:ro
```

Ngay cả khi `ro`, API có thể đọc nhiều file mà nó không được cấp trong thiết kế, bao gồm secrets, cache đăng nhập hoặc dữ liệu người dùng.

## 11. Docker socket và các host paths đặc quyền

Một cấu hình nguy hiểm thường gặp:

```yaml
# PHẢN VÍ DỤ — KHÔNG chạy cho ứng dụng thông thường.
services:
  api:
    image: example/api:1.0
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
```

Docker socket cho phép client nói chuyện với Docker Engine API. Trên nhiều máy, quyền điều khiển API này có thể được sử dụng để **quản lý containers, gắn host paths, tạo process với quyền mạnh hoặc thay đổi tài nguyên host**.

### Gắn Docker socket `:ro` có đủ an toàn không?

Không nên suy luận như vậy. Unix socket là một **endpoint giao tiếp**, không phải một file dữ liệu thông thường mà mount read-only sẽ giới hạn các HTTP methods gửi qua socket. Khả năng gửi yêu cầu API phụ thuộc socket permissions/namespace/daemon và proxy/policy. **`:ro` không biến Docker Engine API thành read-only API**.

Một socket không được gắn mới thực sự loại bỏ đường truy cập trực tiếp qua socket đó trong phạm vi thiết kế. Nếu cần công cụ điều phối Docker từ bên trong một service:

- Ưu tiên chuyển công việc ra CI/orchestrator/host-side controller có quyền kiểm soát.
- Cân nhắc API proxy với allowlist và authentication/authorization mạnh nếu bắt buộc phải dùng.
- Dùng service riêng, cô lập, audit và threat model rõ ràng.
- Không cấp quyền Docker daemon cho ứng dụng xử lý input không tin cậy.

### Những path nhạy cảm khác

| Source host | Vì sao nguy hiểm nếu mount không kiểm soát? |
| --- | --- |
| `/` | Cho container góc nhìn rất rộng vào host filesystem |
| `/etc` | Có thể lộ cấu hình, tài khoản, CA/trust và thông tin host |
| `/home` | Có thể lộ SSH keys, cấu hình cloud, dữ liệu người dùng |
| `/root` | Thường chứa thông tin quản trị và secrets |
| `/var/lib/docker` | Dữ liệu nội bộ Docker Engine, layers, volumes và metadata |
| `/proc`, `/sys`, `/dev` | Tương tác với kernel/process/device; semantics và quyền rất phức tạp |
| `/var/run/docker.sock` | Quyền điều khiển Docker API nếu có thể giao tiếp |
| Socket hoặc credentials của container runtime khác | Có thể mở quyền điều phối/tác động host ở mức cao |
| Thư mục backup hoặc secret store | Có thể làm lộ dữ liệu có giá trị lớn ngay ở mount `ro` |

Không có một danh sách đầy đủ mọi path nguy hiểm. Quy tắc vững nhất là **mặc định không mount; chỉ cấp nguồn cần thiết sau đánh giá**.

## 12. `--read-only` và writable mounts: đừng nhầm phạm vi

Trong Docker CLI:

```bash
docker run --read-only IMAGE
```

áp dụng cho **root filesystem** của container, không tự làm mọi mount thành read-only.

Một ứng dụng vẫn có thể ghi vào `/data` với cấu hình:

```bash
docker run \
  --read-only \
  --mount type=volume,source=app-data,target=/data \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=8m,mode=1777 \
  IMAGE
```

Trong đó:

```text
/app       rootfs readonly
/etc       rootfs readonly
/data      named volume writable
/tmp       tmpfs writable
```

Điều này là thiết kế tốt khi ứng dụng cần state và file tạm, nhưng **không đảm bảo một process bị xâm nhập không thể sửa data ở `/data`**. Phải kiểm soát quyền trên volume và quyền nghiệp vụ của application.

Ngược lại, một service có rootfs writable nhưng mount config read-only:

```bash
docker run \
  --mount type=bind,source=/srv/app/config,target=/etc/app,readonly \
  IMAGE
```

chỉ chặn ghi qua mount config đó. **Rootfs tại `/app`, `/tmp` và những path khác** còn theo cấu hình riêng.

## 13. Tmpfs: mở quyền ghi tạm có giới hạn

Khi rootfs readonly, `/tmp` có thể cần một writable mount để Python/Java/Node.js và thư viện tạo temporary files.

```bash
docker run \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=8m,mode=1777 \
  IMAGE
```

Giải thích:

| Tùy chọn | Vai trò |
| --- | --- |
| `rw` | Cho phép ghi vào tmpfs |
| `size=8m` | Giới hạn dung lượng tmpfs theo cơ chế kernel hỗ trợ |
| `mode=1777` | Thư mục tạm có sticky bit; user có thể tạo file, hạn chế xóa file của nhau theo quyền |
| `nosuid` | Không phát huy setuid/setgid trên mount |
| `nodev` | Không sử dụng device nodes như thiết bị theo chính sách mount |
| `noexec` | Hạn chế thực thi trực tiếp từ mount |

`noexec` có thể làm hỏng một số workflow hợp lệ cần chạy binary/script đã được giải nén vào `/tmp`; đánh giá ứng dụng trước khi bật. Tmpfs cũng tiêu thụ bộ nhớ theo mô hình kernel/cgroup, nên **quota quá lớn không phải biện pháp tránh OOM**.

### Một tmpfs không phải nơi backup state

File ghi vào tmpfs không phải dữ liệu persistent, có thể mất khi container dừng/xóa hoặc mount bị thay. Không dùng nó cho database, upload dài hạn hoặc file cần khôi phục sau restart.

### File tạm cho thao tác atomic replace

Nếu ứng dụng ghi `/data/state.json`, tạo file tạm trong **cùng filesystem `/data`**, không mặc định trong `/tmp` rồi `rename`. Một lần đổi tên từ tmpfs sang volume khác có thể thất bại với `EXDEV` hoặc không có tính nguyên tử dự kiến.

## 14. Compose long syntax: biểu diễn chính xác phạm vi mount

Short syntax rất tiện:

```yaml
services:
  viewer:
    image: alpine:3.21
    volumes:
      - ./public-config:/etc/app:ro
```

Nhưng khi review bảo mật, **long syntax** giúp nhìn rõ loại mount, nguồn, đích, quyền ghi và các tùy chọn:

```yaml
services:
  viewer:
    image: alpine:3.21
    volumes:
      - type: bind
        source: ./public-config
        target: /etc/app
        read_only: true
        bind:
          create_host_path: false
```

Các trường:

- `type: bind`: mount path từ Docker host.
- `source: ./public-config`: path nguồn; đường dẫn được Compose resolve theo quy tắc của file/project.
- `target: /etc/app`: đường dẫn trong container.
- `read_only: true`: container không có quyền ghi **qua mount này**.
- `bind.create_host_path: false`: trên Compose hỗ trợ, không tự tạo host path nếu thiếu.

### Một named volume với hai vai trò

```yaml
services:
  writer:
    image: alpine:3.21
    volumes:
      - type: volume
        source: app-data
        target: /data

  reader:
    image: alpine:3.21
    volumes:
      - type: volume
        source: app-data
        target: /data
        read_only: true

volumes:
  app-data:
```

Đây là mô hình phân quyền **theo mount**. Nó không tự thay permissions bên trong volume, nhưng reader không thể ghi thông qua mount ro trong khi writer được cấp mount rw và vẫn phải có UID/GID/ACL phù hợp.

### Phân biệt `read_only` ở service và volume entry

```yaml
services:
  reader:
    image: alpine:3.21
    read_only: true
    volumes:
      - type: volume
        source: app-data
        target: /data
        read_only: true
```

`read_only: true` ở cấp service giới hạn **rootfs**, còn `read_only: true` trong phần tử `volumes` giới hạn **mount `/data`**. Nên thể hiện cả hai khi yêu cầu chính sách là “container reader không được ghi vào image cũng không được ghi vào volume dữ liệu”.

## 15. Môi trường phát triển và production: tránh mount lan rộng qua overrides

Một ứng dụng development đôi khi dùng bind mount cả code để hot reload:

```yaml
services:
  api:
    volumes:
      - ./src:/app/src
```

Ở production, phần lớn trường hợp **không cần** mount source code của developer: image đã được build, test và phát hành theo digest.

### Bẫy Compose merge

Giả sử base có:

```yaml
services:
  api:
    volumes:
      - ./src:/app/src
```

File production chỉ thêm:

```yaml
services:
  api:
    image: example/api:1.2.3
```

Không được suy luận rằng `volumes` từ base đã biến mất. Compose merge theo cấu trúc và các mount entries có quy tắc hợp nhất riêng; một bind mount của development **có thể vẫn nằm trong model cuối**.

**Thiết kế an toàn hơn:** base không chứa development bind mounts; đặt chúng riêng trong `compose.dev.yaml`, còn production dùng file/override được xác minh không có host paths ngoài danh sách cho phép.

Kiểm tra trước khi up:

```bash
docker compose -f compose.yaml -f compose.prod.yaml config
```

**Đừng dùng `volumes: []` như một lời hứa chắc chắn xóa mọi mount kế thừa.** Nếu cần reset/override list, phải hiểu cơ chế và phiên bản Compose hỗ trợ `!reset`/`!override`, hoặc đơn giản dùng một cấu hình production độc lập rõ ràng.

### Interpolation có thể làm lệch phạm vi source

Ví dụ:

```yaml
volumes:
  - "${APP_CONFIG_DIR:?APP_CONFIG_DIR is required}:/etc/app:ro"
```

Cú pháp `${VAR:?message}` giúp Compose báo lỗi nếu biến môi trường required thiếu hoặc rỗng theo quy tắc interpolation. Tuy nhiên **nó không xác minh source path có đúng thư mục được phê duyệt**. Pipeline vẫn cần kiểm tra canonical path, quyền và phạm vi.

Không lấy giá trị của một đường dẫn mount nhạy cảm từ input không tin cậy mà không validate.

## 16. Kiểm tra đường dẫn thật, symlinks và phạm vi nested mounts

### Canonical path quan trọng hơn chuỗi hiển thị

Trên Linux host, một path có thể là symbolic link hoặc nằm dưới một symlink:

```text
/srv/myapp/config -> /etc/important-config
```

Nếu operator nhìn chuỗi `/srv/myapp/config` mà không kiểm tra link target, họ có thể vô tình cho container đọc dữ liệu nhạy cảm ngoài phạm vi dự kiến.

Cần kiểm tra:

- Source path có tồn tại và đúng loại (file/directory)?
- Những components trong đường dẫn có phải symlink không?
- Canonical/resolved path có nằm trong directory được phê duyệt?
- Owner/group/mode/ACL có đúng không?
- Trên host có mount khác được lồng bên trong source directory không?
- Có chủ thể không tin cậy nào có thể thay symlink/source giữa bước kiểm tra và bước mount không?

Một số kiểm tra **read-only** trên Linux host được phép:

```bash
ls -ld /srv/myapp/public-config
readlink -f /srv/myapp/public-config
stat -c '%u:%g %a %n' /srv/myapp/public-config
```

Đây là **mẫu chẩn đoán** cho path được phép kiểm tra; các công cụ có thể không có trên macOS/Windows hoặc remote Docker Engine. Không kết luận path an toàn chỉ vì một command in ra output hợp lệ.

### Nested mounts và mount propagation

Một bind mount của thư mục có thể liên quan các filesystem được mount lồng trong source trên Linux. Read-only semantics đối với **các submounts** có thể phụ thuộc kernel, Docker version và cách mount recursive được áp dụng. Docker cũng có các tùy chọn liên quan bind recursion/propagation cho use case đặc thù.

Trong chính sách bảo mật nghiêm ngặt:

- Tránh bind source chứa nhiều mount points lồng nhau nếu không cần.
- Kiểm tra mount table và trạng thái `ro/rw` **trên đúng container**.
- Đánh giá các tùy chọn recursive read-only nếu Engine/kernel hỗ trợ và tổ chức có use case.
- Không đổi propagation thành `shared`/`rshared` chỉ để “sửa mount”, vì nó có thể làm lan thay đổi mount events giữa host và container.

**Mục tiêu:** không chỉ nhìn `:ro` ở lớp cấu hình rồi mặc định mọi filesystem lồng trong đều có behavior giống hệt trên mọi kernel.

## 17. SELinux/AppArmor: khi mount `rw` vẫn không ghi được

Trên Linux bật SELinux, file có owner/mode phù hợp vẫn có thể bị từ chối nếu **security label** không cho container domain truy cập.

Docker có một số cú pháp bind mount sử dụng `:z` hoặc `:Z` để điều chỉnh SELinux labeling trong môi trường hỗ trợ:

```text
:Z  → gợi ý relabel riêng cho container trong tình huống phù hợp
:z  → gợi ý relabel chia sẻ giữa nhiều containers
```

Nhưng cần cực kỳ thận trọng:

- Relabel có thể **thay metadata security của host files** và ảnh hưởng tới services khác.
- Không áp dụng `:z`/`:Z` lên thư mục hệ thống như `/home`, `/etc` hoặc dữ liệu shared mà chưa đánh giá hậu quả.
- Tùy phiên bản Engine, syntax mount/Compose/labeling và runtime platform, mức hỗ trợ có thể khác nhau.
- AppArmor, seccomp hoặc các LSM khác cũng có thể góp phần gây denial theo chính sách riêng.

**Không dùng `--privileged` hoặc tắt SELinux/AppArmor** như giải pháp mặc định cho `Permission denied`. Điều tra audit logs, labels, UID/GID và mount flags trước khi thay policy.

## 18. Secrets và configs: đọc tối thiểu không phải “gắn mọi thứ vào /etc”

Một app có thể cần cấu hình runtime và credentials, nhưng **không nên gắn toàn bộ thư mục secrets trên host** vào container.

Với Compose, có mô hình secrets:

```yaml
services:
  app:
    image: example/app:1.0
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Đây là ví dụ cấu trúc: image và file secrets không được đảm bảo tồn tại; không nên lưu file secret thật trong repository. Trên Docker Compose local, một secret được cấp từ file có thể được hiện thực bằng mount theo cơ chế backend; **không suy luận mô hình bảo vệ tương đương cloud KMS hoặc Swarm secret store**.

Một app có thể đọc:

```text
/run/secrets/db_password
```

tùy configuration/implementation. Nhưng cần xác minh file path và UID/GID runtime có đủ quyền đọc mà không cần world-readable mode.

### Secret/config mounts và `readonly`

Dù secret chỉ được đọc trong container, các quyền sau vẫn quan trọng:

- Một service khác không được tự động đọc cùng secret.
- Process có quyền đọc secret có thể làm lộ nội dung qua logs hoặc network nếu bị compromise.
- File secret phải được cấp/rotate bởi hệ quản lý có audit và policy.
- Không đưa secret vào Dockerfile `ARG`, `ENV`, image layer hoặc `docker compose config` logs ngoài ý muốn.
- Nếu buộc dùng bind mount cho config nhạy cảm, chọn **một file cụ thể**, chế độ ro và host ACL chặt chẽ.

**Read-only là biện pháp chống sửa, không phải biện pháp chống đọc.**

## 19. Bài lab: reader chỉ đọc, writer có quyền ghi cùng named volume

Bài thực hành này dùng **Alpine Linux**, không cần Dockerfile hay mã ứng dụng riêng. Nó chứng minh các điểm sau:

1. Một service có **root filesystem readonly** vẫn có thể ghi vào mount được cấp riêng.
2. Một service reader có **named volume ro** không thể ghi, dù UID/GID giống writer.
3. Cấu hình host bind mount được gắn **chỉ đọc** và host source không bị tạo ngầm.
4. File thay đổi ở writer có thể đọc được ở reader, nhưng reader không có quyền sửa qua mount của nó.
5. Một tmpfs cho phép file tạm dù rootfs readonly; còn dữ liệu bền vẫn thuộc volume.

### Điều kiện an toàn

- Docker Engine hoặc Docker Desktop chạy Linux containers.
- Có Docker Compose CLI plugin và quyền pull `alpine:3.21`.
- Tạo **thư mục project mới, không trùng dữ liệu hiện có**.
- Chọn project `mount-scope-lab` chưa trùng Compose project của workload khác; nếu trùng, đổi tên trước.
- Không mount thư mục host chứa secrets hoặc data production.
- Không chạy `docker compose down -v` khi chưa kiểm tra volume nào sẽ bị xóa.
- Ví dụ tạo file bằng Bash/sh; với PowerShell có thể tạo cùng nội dung bằng lệnh phù hợp.

Các thao tác `chown` trong lab **chỉ tác động volume lab được tạo riêng**, không phải dữ liệu host ngoài phạm vi.

## 20. Bước 1: tạo cấu trúc project và cấu hình mẫu

Tạo thư mục:

```text
mount-scope-lab/
├── compose.yaml
└── public-config/
    └── app.conf
```

Trên Bash/sh, trong thư mục `mount-scope-lab`:

```bash
mkdir -p public-config
printf 'mode=training\n' > public-config/app.conf
```

Trên Linux host, thông thường thư mục/file mới kế thừa quyền từ umask của user. Nếu umask rất chặt, service non-root có thể không đọc được bind source; kiểm tra quyền **đúng file/thư mục lab**, không nới quyền cả home directory.

Đọc file nguồn:

```bash
cat public-config/app.conf
```

Kỳ vọng:

```text
mode=training
```

**Không dùng file `.env`, SSH key hay credential thật làm dữ liệu thử nghiệm**, vì mục đích của lab là kiểm tra ranh giới read-only chứ không phải truy cập secrets.

## 21. Bước 2: khai báo Compose service `writer` và `reader`

Nội dung `compose.yaml`:

```yaml
name: mount-scope-lab

services:
  writer:
    image: alpine:3.21
    user: "10001:10001"
    read_only: true
    network_mode: none
    command: ["sleep", "3600"]
    volumes:
      - type: volume
        source: app-data
        target: /data

  reader:
    image: alpine:3.21
    user: "10001:10001"
    read_only: true
    network_mode: none
    command: ["sleep", "3600"]
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,size=8m,mode=1777
    volumes:
      - type: volume
        source: app-data
        target: /data
        read_only: true
      - type: bind
        source: ./public-config
        target: /etc/app
        read_only: true
        bind:
          create_host_path: false

volumes:
  app-data:
```

### Phân tích quyền

| Thuộc tính | `writer` | `reader` |
| --- | --- | --- |
| Image | `alpine:3.21` | `alpine:3.21` |
| User | 10001:10001 | 10001:10001 |
| Root filesystem | Read-only | Read-only |
| `/data` | Cùng named volume, **read-write mount** | Cùng named volume, **read-only mount** |
| `/etc/app` | Không có host bind mount | Host `./public-config`, **read-only bind** |
| `/tmp` | Không khai báo tmpfs riêng | Tmpfs writable, 8 MiB |
| Mạng | `none`, không cần networking cho lab | `none`, không cần networking cho lab |
| Command chính | `sleep 3600` | `sleep 3600` |

Service `writer` không có `ports` và `network_mode: none` vì bài lab này **không cần mạng**. Hành vi cách ly mạng không thay bảo vệ dữ liệu từ volume; reader và writer vẫn chia sẻ đúng named volume được khai báo.

`read_only: true` ở service level làm root filesystem readonly, trong khi mount `/data` của writer **vẫn writable** vì nó không có `read_only: true` ở phần tử volume.

**Tương thích:** `bind.create_host_path: false` yêu cầu phiên bản Compose hỗ trợ trường này. Kiểm tra bằng `docker compose version` và `docker compose config`; nếu dùng Compose cũ, phải kiểm soát source path bằng quy trình ngoài trước khi chạy. Không âm thầm bỏ ràng buộc để lab “cứ chạy”.

## 22. Bước 3: kiểm tra Compose model và đúng Docker context

Từ thư mục chứa `compose.yaml`:

```bash
docker context show
docker compose version
docker compose config
docker compose config --services
```

Cần xác minh bằng mắt:

- Project name: `mount-scope-lab`.
- `writer` có mount `/data` writable.
- `reader` có mount `/data` readonly.
- `reader` có bind source từ `public-config` và `read_only: true`.
- `bind.create_host_path: false` được Compose hiểu.
- Không có published ports.
- Hai service chạy user `10001:10001` và `read_only: true`.

**`docker compose config` không chứng minh mount được tạo thành công hoặc permission có hiệu lực ở kernel.** Bài test tiếp theo sẽ đọc cấu hình runtime từ Engine và kiểm tra hành vi.

Nếu `public-config` nằm trên máy CLI nhưng Docker daemon là remote, có thể xảy ra lỗi source path không có trên host daemon. Không chữa bằng cách mount một directory khác có dữ liệu nhạy cảm.

## 23. Bước 4: tạo volume và chuẩn bị đúng ownership

Vì cả hai service chạy UID 10001, volume cần có quyền phù hợp. Với named volume mới, owner mặc định/copy-up có thể phụ thuộc Engine/storage; để lab tái lập, ta **chủ động chuẩn bị quyền trên đúng volume của project**.

Trước tiên thực hiện bước init one-off được giới hạn vào volume lab:

```bash
docker compose run --rm -T \
  --user 0:0 \
  writer \
  sh -c 'chown 10001:10001 /data && chmod 0750 /data'
```

Lệnh `run` tạo one-off container từ service `writer`, dùng root **chỉ cho bước provisioning**, rồi `--rm` xóa one-off khi command kết thúc.

Điểm an toàn:

- Không dùng `--privileged`.
- Không mount host `/` hoặc Docker socket.
- Chỉ sửa **mount root `/data` của volume lab**.
- Không chown đệ quy, không động vào file production.
- Không chạy service `writer` chính lâu dài bằng root.
- Nếu user namespace/rootless/backend không cho chown, phải sửa cách cấp quyền theo storage policy; không dùng quyền rộng để lách.

### Viết dữ liệu dưới user non-root

Sau bước init:

```bash
docker compose run --rm -T writer \
  sh -c 'id; printf "created by writer\n" > /data/state.txt; cat /data/state.txt'
```

Output dự kiến:

```text
uid=10001 gid=10001
created by writer
```

Đây là **one-off container writer**, không phải service instance lâu dài; nhưng nó dùng **đúng named volume** mà hai service sẽ gắn sau này.

Kiểm tra `docker compose ps` lúc này có thể không có service container đang chạy, vì các one-off đã kết thúc và được xóa. Named volume vẫn tồn tại.

### Vì sao cần tách init và runtime?

Một số nhóm giải quyết lỗi quyền bằng cách cho ứng dụng chính chạy root vĩnh viễn để có quyền ghi volume. Cách đó tăng quyền không cần thiết. Tách init/provisioning có kiểm soát giúp runtime dùng UID/GID tối thiểu.

Đây là chiến lược **chỉ phù hợp khi đã xác định volume và quyền cần thiết**, không phải hướng dẫn tự động chown mọi volume production ở mỗi lần container startup.

## 24. Bước 5: khởi chạy hai service và kiểm tra ranh giới

Chạy:

```bash
docker compose up -d
docker compose ps
```

Nếu container có `sleep 3600` đang chạy, Compose sẽ cho phép thực thi các lệnh `exec` trong từng service.

### Reader đọc được file do writer tạo

```bash
docker compose exec -T reader \
  sh -c 'id; cat /data/state.txt; cat /etc/app/app.conf'
```

Output dự kiến gồm:

```text
uid=10001 gid=10001
created by writer
mode=training
```

Dữ liệu chứng minh reader có quyền **đọc** từ hai sources:

- `/data/state.txt`: named volume dùng chung.
- `/etc/app/app.conf`: bind source từ host.

Không có nghĩa reader có quyền ghi các sources đó.

### Thử ghi vào volume readonly của reader

Đây là **negative test có chủ đích**:

```bash
docker compose exec -T reader sh -c '
  if printf "should-not-exist\n" > /data/reader-write.txt 2>/dev/null; then
    echo "FAIL: reader unexpectedly wrote to /data"
    exit 1
  else
    echo "PASS: reader cannot write /data"
  fi
'
```

Trong runtime hỗ trợ, command trả:

```text
PASS: reader cannot write /data
```

Phép thử có sức phân biệt vì **UID 10001 đã được cấp quyền ghi vào volume ở bước init**, nhưng reader dùng **mount read-only**. Như vậy lỗi không đơn thuần do thiếu owner/group permissions.

### Writer vẫn được ghi

```bash
docker compose exec -T writer sh -c '
  printf "new version\n" > /data/state.txt
  cat /data/state.txt
'
```

Kết quả:

```text
new version
```

Reader đọc lại:

```bash
docker compose exec -T reader cat /data/state.txt
```

Kết quả:

```text
new version
```

**Kết luận:** reader chỉ đọc qua mount của nó, nhưng một writer khác vẫn có thể thay dữ liệu nguồn. Read-only **không** tạo snapshot hoặc immutable content.

## 25. Bước 6: kiểm tra bind mount read-only và tmpfs

### Đọc host config

```bash
docker compose exec -T reader cat /etc/app/app.conf
```

Dự kiến:

```text
mode=training
```

### Thử tạo file trong bind mount

```bash
docker compose exec -T reader sh -c '
  if touch /etc/app/forbidden.txt 2>/dev/null; then
    echo "FAIL: config bind mount unexpectedly writable"
    exit 1
  else
    echo "PASS: config bind mount cannot be written"
  fi
'
```

Kỳ vọng:

```text
PASS: config bind mount cannot be written
```

**Lưu ý kiểm chứng:** một user non-root cũng có thể bị chặn bởi host directory permissions khi mount `rw`. Vì vậy phép thử này phải kết hợp với `docker inspect` chứng minh bind mount có `RW=false`; không chỉ dựa vào exit code của `touch`.

### Tmpfs được ghi dù rootfs readonly

```bash
docker compose exec -T reader sh -c '
  touch /tmp/temporary-marker
  test -f /tmp/temporary-marker
  echo "PASS: /tmp tmpfs writable"
'
```

Kỳ vọng:

```text
PASS: /tmp tmpfs writable
```

File này là dữ liệu tạm, không có yêu cầu tồn tại qua recreate.

### Writer không có writable `/tmp` riêng

Service writer có `read_only: true`, **không** gắn tmpfs cho `/tmp`. Trên Alpine, `/tmp` thường có permissions cho user ghi nếu filesystem cho phép, nhưng khi rootfs readonly thì thao tác vẫn bị từ chối.

```bash
docker compose exec -T writer sh -c '
  if touch /tmp/should-not-write 2>/dev/null; then
    echo "FAIL: root filesystem unexpectedly writable"
    exit 1
  else
    echo "PASS: rootfs prevents writing /tmp"
  fi
'
```

Phép thử này giúp phân biệt **rootfs readonly** với **tmpfs writable được gắn riêng**. Nếu kết quả khác mong đợi, inspect các mounts thực tế, vì image hoặc runtime khác có thể tự tạo mount ở `/tmp`.

## 26. Bước 7: kiểm tra đúng `Source`, `Destination`, `RW` qua Docker Engine

Dùng Compose lấy container IDs:

```bash
docker compose ps -q reader
docker compose ps -q writer
```

Thay `READER_CONTAINER_ID` bằng output thực:

```bash
docker container inspect READER_CONTAINER_ID --format \
  'user={{.Config.User}} readonlyRoot={{.HostConfig.ReadonlyRootfs}} mounts={{json .Mounts}}'
```

Tương tự writer:

```bash
docker container inspect WRITER_CONTAINER_ID --format \
  'user={{.Config.User}} readonlyRoot={{.HostConfig.ReadonlyRootfs}} mounts={{json .Mounts}}'
```

Đọc những trường của từng phần tử `.Mounts`:

| Trường | Cần xác minh |
| --- | --- |
| `Type` | `bind` hay `volume` |
| `Source` | Host path/volume data path đúng phạm vi |
| `Destination` | Mount target chính xác trong container |
| `RW` | `false` cho reader và config; `true` cho writer's `/data` |
| `Name` | Named volume nào đang được dùng nếu có |
| `Propagation` | Bind propagation phù hợp, không mở rộng ngoài ý định |

Đối với tmpfs, một số Engine thể hiện trong `HostConfig.Tmpfs` hoặc mount metadata khác thay vì cùng dạng `.Mounts`. Vì vậy hãy kiểm tra cả:

```bash
docker container inspect READER_CONTAINER_ID --format \
  '{{json .HostConfig.Tmpfs}}'
```

### Có thể xem nhanh danh sách mounts ở dạng dễ đọc

Trên Engine hỗ trợ Go template:

```bash
docker container inspect READER_CONTAINER_ID --format \
  '{{range .Mounts}}{{println .Type .Source "->" .Destination "RW=" .RW}}{{end}}'
```

Không chỉ đọc Compose YAML: một container cũ chưa được recreate sau khi thay file có thể **khác** model hiện tại. `docker compose config` là khai báo mong muốn; `docker inspect` là cấu hình container thực đang chạy.

### Đối chiếu volume identity

```bash
docker volume ls
docker compose config
```

Volume do Compose tạo thường có tên project-prefixed, ví dụ `mount-scope-lab_app-data`. **Không tự suy ra đúng tên từ file** nếu project name có thể bị override qua `-p`, `COMPOSE_PROJECT_NAME` hoặc môi trường; inspect container đang chạy để biết chính xác.

## 27. Bước 8: kiểm thử persistence và dọn tài nguyên đúng phạm vi

Dữ liệu `/data/state.txt` nằm trong named volume, nên có thể còn sau khi các containers được thay.

Dừng/xóa containers và network của **đúng project lab**:

```bash
docker compose down
```

Khởi động lại:

```bash
docker compose up -d
docker compose exec -T reader cat /data/state.txt
```

Nếu volume giữ nguyên và không bị xóa, output dự kiến là:

```text
new version
```

**Không coi named volume là backup.** Một host disk failure, `docker volume rm`, `docker compose down -v` hoặc một writer ghi đè dữ liệu vẫn có thể làm mất hoặc hỏng state.

### Dọn khi đã kết thúc bài

```bash
docker compose down
```

Lệnh này trong trường hợp thông dụng **không xóa named volume**. Nếu bạn muốn xóa dữ liệu **chỉ của lab**, trước tiên xác định đúng project và volume, bảo đảm không có workload khác dùng, rồi dùng quy trình cleanup riêng được phép.

**Không đưa `down -v` vào runbook production hoặc lệnh dọn mặc định.** Cờ đó có thể xóa những named volumes của project và dữ liệu không thể khôi phục nếu thiếu backup.

## 28. Thực hành bổ sung: `--mount type=bind` fail fast khi host path thiếu

Bài này chỉ nhằm so sánh hành vi cấu hình; **không chạy trên dữ liệu thật**.

Tạo một thư mục thử nghiệm, ví dụ:

```text
mount-scope-check/
└── config/
    └── public.txt
```

Trên Linux host hoặc môi trường Bash tương đương:

```bash
mkdir -p config
printf 'training only\n' > config/public.txt
```

Gắn read-only:

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/config,target=/etc/app,readonly" \
  alpine:3.21 \
  cat /etc/app/public.txt
```

Output dự kiến:

```text
training only
```

Bây giờ thử chỉ **một source path không tồn tại** trong thư mục lab:

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/does-not-exist,target=/etc/app,readonly" \
  alpine:3.21 \
  true
```

Kỳ vọng Docker báo lỗi source path không tồn tại, và **không tự tạo** `does-not-exist` theo hành vi `--mount type=bind` thông thường.

Không cần chạy một lệnh `-v` có source sai để quan sát cơ chế tự tạo: chính hành vi ấy là điều ta muốn tránh trên host không kiểm soát. Đối với Compose, dùng long syntax với `bind.create_host_path: false` trên phiên bản hỗ trợ để thể hiện cùng ý định fail fast.

## 29. Bảo mật của mounts khi triển khai nhiều services

Một kiến trúc hợp lý thường dùng **phân quyền storage theo vai trò**:

```mermaid
flowchart LR
    W["Writer service"] -->|"read-write"| DATA["Shared data"]
    R["Reader service"] -->|"read-only"| DATA
    CFG["Config publisher"] -->|"phát hành file"| CONF["Config artifact"]
    W -->|"read-only"| CONF
    R -->|"read-only"| CONF
    W -. "Không được mount" .-> SECRETS["Secrets của service khác"]
    R -. "Không được mount" .-> SECRETS
```

Tuy nhiên **nhiều readers cùng đọc** không có nghĩa ứng dụng sẽ xử lý đúng mọi lần writer cập nhật file. Cần cân nhắc cache, transaction boundaries, atomic replace và schema compatibility.

### Những câu hỏi thường bị bỏ qua

- Nếu một writer làm corrupt dữ liệu, reader readonly có được bảo vệ khỏi **đọc dữ liệu hỏng** không? Không.
- Nếu reader bị compromise, nó có thể **sao chép dữ liệu được phép đọc** ra mạng không? Có thể.
- Nếu nhiều writers dùng chung file JSON, mount rw có đảm bảo transaction/locking không? Không.
- Nếu source host directory được người khác sửa, reader readonly có thấy nội dung mới không? Có thể.
- Nếu volume backend nằm trên host khác, dữ liệu có được mã hóa và backup không? Phải xác minh riêng.
- Nếu tên project Compose thay đổi, named volume có thể trỏ tới volume khác không? Có.

**Mount permissions là một phần của hệ thống phân quyền**, không thay application authorization, data integrity hay secret isolation.

## 30. Quản lý quyền trong CI/CD và policy-as-code

Không nên chỉ review một dòng `:ro` rồi coi việc kiểm soát mount đã hoàn tất. Một pipeline tốt cần xem **Compose model sau merge** và **runtime configuration sau tạo container**.

### Kiểm tra tĩnh trước deploy

- Không có bind source `/`, `/etc`, `/home`, `/root`, `/var/lib/docker` hoặc Docker socket ngoài ngoại lệ được duyệt.
- Không có development bind mount `./src:/app` trong cấu hình production.
- Mọi bind mount có source được xác minh trong allowlist/path policy.
- Cấu hình chỉ đọc (`read_only`) cho config/CA/static artifacts.
- Data mounts rw chỉ dành cho writer services.
- Nếu source path cần tồn tại sẵn, dùng `--mount` hoặc `bind.create_host_path: false`.
- Tách build-time secrets, runtime secrets và general config.
- Không ghi credentials trực tiếp trong Compose file, `environment` hay logs không kiểm soát.
- Root filesystem readonly và user non-root ở những services có thể áp dụng.
- Không cấp capabilities/privileged mode ngoài lý do được review.
- Các services không được cấp nhiều networks hoặc host path ngoài nhu cầu.
- Không chia sẻ volume RW cho những processes không có concurrency strategy.
- Không dùng profile/override như một security boundary duy nhất.

### Kiểm tra runtime

```bash
docker compose -f compose.yaml -f compose.prod.yaml config
```

Khi services đã tạo:

```bash
docker compose -f compose.yaml -f compose.prod.yaml ps
docker container inspect CONTAINER_ID --format '{{json .Mounts}}'
```

Không in secrets ra CI logs công khai. Nếu dùng JSON output của Compose config/inspect để xây policy gate, giới hạn quyền truy cập artifacts và viết assertions chính xác cho path/volume/`RW`.

### Kiểm thử hành vi

1. **Positive test:** writer được ghi đúng volume.
2. **Negative test:** reader không thể ghi vào same volume qua mount ro.
3. **Negative test:** config mount từ host không thể ghi.
4. **Rootfs test:** service không ghi được ngoài write-path contract.
5. **Persistence test:** dữ liệu mong muốn còn qua recreate.
6. **Absence test:** không tồn tại Docker socket hoặc host paths ngoài allowlist.
7. **Multi-platform test:** UID/GID và mount behavior trên Linux AMD64/ARM64 hoặc Desktop/rootless theo phạm vi hỗ trợ.
8. **Failure test:** app xử lý đúng khi volume full, permission denied, missing config, hoặc storage I/O fault.

**Đừng chạy destructive negative tests trên dữ liệu production.** Dùng dummy files trong thư mục/volume test và không dùng `rm -rf` để “kiểm tra” quyền.

## 31. Chẩn đoán lỗi mount và quyền đọc ghi

| Hiện tượng | Nguyên nhân thường gặp | Kiểm tra và hướng xử lý |
| --- | --- | --- |
| Container không khởi động khi gắn bind source | Source không tồn tại/sai loại/path sai host | Docker context, source file/dir trên daemon, long syntax |
| Dùng `-v` rồi thấy một thư mục rỗng lạ | Docker tự tạo bind source chưa tồn tại | Review path; dùng `--mount` fail fast |
| App chỉ cần một file nhưng đọc được cả thư mục | Bind source là directory quá rộng | Thu hẹp xuống file/path được duyệt |
| Config mount `ro` nhưng app vẫn sửa được source | Có thể sửa từ host/container khác hoặc mount khác | Inspect đúng mount và những writers khác |
| `Permission denied` trên bind `rw` | UID/GID/ACL/SELinux hoặc parent directories | `id`, `stat`, `ls -ldn`, LSM logs |
| `Read-only file system` trong `/data` của reader | Volume mount được đặt readonly | Thiết kế đúng nếu reader không được ghi |
| App non-root không ghi được volume cũ | Volume owner root hoặc UID mapping lệch | Inspect volume, init migration có kiểm soát |
| Dockerfile `chown /data` nhưng runtime vẫn lỗi | Volume che nội dung image, owner volume riêng | Dùng quyền provisioning của đúng volume |
| `--read-only` mà ghi `/tmp` thất bại | Chưa gắn tmpfs hoặc mount tạm | Bổ sung tmpfs phù hợp, không mở toàn rootfs |
| `--read-only` mà ghi `/data` thành công | Writable volume mount riêng | Bình thường; xem `Mounts[].RW` |
| `:ro` nhưng nested mount writable | Recursive/mount propagation khác mong đợi | Kiểm tra actual mount table và kernel support |
| Source bind path trên laptop nhưng daemon remote không có | CLI và Engine ở hai hosts | Provision trên daemon host hoặc chọn storage phù hợp |
| Compose source path thay đổi giữa môi trường | Relative paths, base file, `-p`, env interpolation | `docker compose config` với đúng file set |
| Service production vẫn mount source code | Merge override kế thừa dev mount | Tách dev mounts khỏi base, kiểm tra config cuối |
| Container đọc được file secret dù ro | RO ngăn ghi, không ngăn đọc | Ngừng mount secret không cần, least-privilege access |
| Docker socket có `:ro` nhưng container quản lý được Engine | Socket API không bị giới hạn read-only methods bởi mount flag | Bỏ socket, sử dụng proxy/authz nếu bắt buộc |
| `chmod 777` mới chạy được | Sai quyền owner/GID bị che giấu | Sửa đúng owner/ACL, không cấp world-writable |
| `:Z` làm service host khác bị lỗi | SELinux relabel tác động host files | Kiểm tra labels, khôi phục policy qua quản trị được phép |
| `tmpfs` hết chỗ | Size/usage/memory limit | Quota, cleanup, streaming, memory telemetry |
| Dữ liệu “mất” sau `down`/recreate | Dùng writable layer hoặc volume khác tên | Inspect mounts, project name, volume lifecycle |
| `down -v` làm mất dữ liệu | Named volume bị xóa | Backup/restore, ngăn destructive cleanup |
| Host disk đầy dù container RAM thấp | Volume/bind storage không đồng nghĩa memory quota | Disk metrics, quotas, retention |
| Compose config hợp lệ nhưng mount thực khác | Container cũ chưa recreate hoặc runtime limitations | `docker inspect`, rollout/recreate có kiểm soát |
| Port/service health tốt nhưng file hỏng | Healthcheck không kiểm data integrity | Validation, checksum, DB/WAL/backup và metrics |
| Container root vẫn không ghi được path | Mount ro hoặc LSM/filesystem deny | Xem mount flags, không vội cấp `--privileged` |

### Quy trình điều tra từng bước

1. Ghi **Docker context, project, service, container ID và image ID**.
2. Đọc lỗi: path nào, `Permission denied` hay `Read-only file system`, khi nào xảy ra?
3. Kiểm tra model sau merge: `docker compose ... config`.
4. Đọc mount runtime bằng `docker inspect`: `Type`, `Source`, `Destination`, `RW`.
5. Phân loại nguồn: bind, volume, tmpfs, config/secret hoặc rootfs.
6. Xem host source và **canonical path**; kiểm tra symlinks và mount points lồng.
7. Đối chiếu UID/GID, ACL, mode, rootless mapping và SELinux/AppArmor.
8. Xem shared writers/host processes có đang sửa nguồn không.
9. Xác định thay đổi tối thiểu: sửa đúng source path, chế độ ro/rw hoặc owner theo policy.
10. Kiểm thử lại positive/negative cases trên một môi trường an toàn, thu logs và bằng chứng.

**Không dùng `--privileged`, mount host root, disable LSM hoặc `docker system prune` để chữa lỗi mount thông thường.** Những hành động ấy có thể tăng rủi ro hoặc xóa dữ liệu trước khi xác định nguyên nhân.

## 32. Ứng phó khi phát hiện mount quá rộng trong production

Giả sử audit phát hiện API container có bind mount một host directory chứa cả cấu hình và secrets ngoài nhu cầu. Hành động cần được điều phối theo quy trình incident/change management.

### Bước 1: ghi nhận hiện trạng và phạm vi

- Xác định image/container IDs, service owner và phiên bản Compose/deployment.
- Ghi `Source`, `Destination`, `RW`, thời điểm container được tạo.
- Xem những dữ liệu nào có thể đọc/ghi theo UID/GID, ACL và LSM.
- Xác định có dấu hiệu truy cập trái phép, thay file, egress bất thường hay không.
- Giữ logs và telemetry có quyền kiểm soát, tránh sao chép secrets ra nơi công khai.

### Bước 2: đánh giá tác động

- Nếu chỉ mount ro, có **nguy cơ lộ dữ liệu** chứ không chỉ nguy cơ sửa file.
- Nếu mount rw, có thêm **nguy cơ integrity** đối với host files/volume.
- Nếu mount Docker socket, có thể cần mở rộng điều tra tới **toàn bộ quyền Docker Engine/host**.
- Nếu credentials có thể đã bị đọc, cân nhắc rotation theo incident policy.
- Nếu ứng dụng phục vụ traffic ngoài, cần đánh giá nguy cơ exploit tương ứng.

### Bước 3: giảm quyền và xác minh

- Thu hẹp mount source hoặc thay bind rộng bằng mount một file cấu hình.
- Đặt `read_only` cho nguồn chỉ cần đọc.
- Loại Docker socket/host directories không cần.
- Chuyển data writes về named volume hoặc managed storage có quyền phù hợp.
- Recreate container **có kiểm soát** để áp dụng mount config mới.
- Đọc lại `.Mounts` và chạy test hành vi.

**Không coi việc chỉ sửa Compose file là đã khắc phục runtime hiện tại.** Các mounts gắn vào container thường phải được thay đổi bằng việc tạo lại container theo deployment workflow phù hợp.

## 33. Checklist review mounts trước triển khai

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Đã lập danh sách toàn bộ mounts? | Bảng Source → Destination → Type → RW |
| Có host source nào quá rộng? | Không mount `/`, `/etc`, `/home`, Docker socket vô cớ |
| Có thể mount một file thay vì cả directory? | Scope hẹp theo nhu cầu đọc |
| Data path cần persistent hay ephemeral? | Named volume/bind/tmpfs được chọn có lý do |
| Source nằm ở đúng Docker host? | Docker context, host/VM filesystem và path |
| Source có tồn tại và đúng kiểu? | File/directory đã được xác minh, fail fast khi thiếu |
| Có symlink hoặc nested mount? | Canonical path, mount table và policy |
| Config/static mounts đều readonly? | `.Mounts[].RW=false` |
| Writable mounts có writer cụ thể? | UID/GID, role, ACL và thư mục đích |
| Có nhiều service cùng mount dữ liệu? | Reader ro, writer rw và concurrency strategy |
| Rootfs có thể readonly? | `ReadonlyRootfs=true`, tmpfs/data mounts riêng |
| App chạy non-root? | Dockerfile `USER`, Compose `user`, inspect `id` |
| Có `chmod 777` hoặc chown quá rộng? | Không có; dùng least privilege |
| Có cơ chế secret riêng? | Secret manager/mount + rotation/access control |
| Docker socket/API có bị lộ? | Không mount, không có ngoại lệ chưa review |
| SELinux/AppArmor đã kiểm tra? | Labels/policy phù hợp, không disable tùy tiện |
| Rootless/userns đã tính vào UID mapping? | Host/container IDs và mount behavior test |
| Dev mounts có bị kéo vào prod? | Compose merge model và policy assertions |
| Dữ liệu có backup/quota? | Retention, disk metrics, restore drills |
| Tmpfs có giới hạn? | Size, OOM budget và cleanup |
| Image/platform có được kiểm thử? | Digest, native runtime và dependency checks |
| Mount config đã áp dụng vào container thật? | `docker inspect` sau recreate |
| Test ro/rw có thực thi? | Positive + negative tests trên dữ liệu giả |
| Có phương án rollback? | Image digest, config version, volume strategy |
| Có incident runbook? | Audit trail, khoanh vùng, giảm quyền, rotation |

**Tiêu chí đạt:** mỗi mount có **lý do tồn tại, source và target rõ ràng, quyền nhỏ nhất cần thiết**, không làm lộ host paths/secret không liên quan, và bằng chứng runtime chứng minh read-only/writable đúng như kỳ vọng.

## 34. Câu hỏi tự kiểm tra

1. Vì sao container chạy non-root vẫn có thể làm hỏng dữ liệu host nếu được gắn bind mount quá rộng?
2. Source và target của một mount khác nhau thế nào?
3. Bind mount, named volume và tmpfs phù hợp các loại dữ liệu nào?
4. Tại sao read-only mount không đồng nghĩa dữ liệu nguồn là immutable snapshot?
5. Vì sao một service chỉ cần đọc config nên được cấp bind mount một file thay vì cả thư mục?
6. `-v` và `--mount type=bind` khác nhau thế nào khi source path không tồn tại?
7. Tại sao tự tạo một thư mục host rỗng do gõ sai path lại có thể gây lỗi bảo mật/vận hành?
8. Compose long syntax giúp review bảo mật dễ hơn short syntax ở điểm nào?
9. `bind.create_host_path: false` phục vụ mục đích gì, và vì sao cần kiểm tra Compose version?
10. `read_only: true` ở cấp service khác `read_only: true` trong volume entry thế nào?
11. Vì sao `rw` trên mount không bảo đảm UID 10001 có quyền ghi?
12. Owner/group/mode và ACL tham gia vào quyền mount thế nào?
13. Khi Dockerfile chown `/data`, tại sao named volume cũ vẫn có thể không cho user mới ghi?
14. Named volume copy-up có phải một phương thức migration dữ liệu/ownership đáng tin cho mọi volume không?
15. `volume.nocopy: true` thay đổi điều gì?
16. Với một volume cùng được mount ro ở reader và rw ở writer, reader có thể thấy nội dung writer vừa cập nhật không?
17. `:ro` trên Docker socket có bảo đảm chặn Docker Engine API write methods không?
18. Những thư mục host nào đặc biệt cần tránh mount, và vì sao?
19. Rootfs readonly có ngăn mọi file write vào tmpfs hoặc named volume không?
20. Tmpfs size và `noexec` có những tradeoffs gì?
21. Vì sao không nên để file state cần atomic replace dùng temp ở tmpfs khác filesystem?
22. Source bind path được xác định trên máy chạy Docker CLI hay máy chạy daemon?
23. Docker Desktop và Docker remote context khiến host path resolution khác nhau thế nào?
24. Vì sao canonical path và symbolic links quan trọng khi chọn bind source?
25. Nested mounts và mount propagation có thể ảnh hưởng cách hiểu `:ro` ra sao?
26. Vì sao SELinux có thể chặn write dù mode bits và mount `rw` cho phép?
27. Tại sao không nên dùng `:Z`/`:z` trên host directories nhạy cảm một cách tùy tiện?
28. Vì sao một read-only secret mount vẫn có thể gây lộ dữ liệu?
29. Trong lab, tại sao writer có thể ghi `/data` dù rootfs readonly?
30. Trong lab, tại sao reader không thể tạo `/data/reader-write.txt` dù UID của reader và writer bằng nhau?
31. Vì sao reader đọc thấy file mới của writer không mâu thuẫn với readonly mount?
32. Vì sao writer không ghi được `/tmp` trong khi reader ghi được, dù cả hai `read_only: true`?
33. Trường `Type`, `Source`, `Destination`, `RW` trong `docker inspect` chứng minh điều gì?
34. Nếu Compose config đã đổi mount modes mà container cũ chưa recreate, kiểm tra trạng thái runtime thế nào?
35. Vì sao `docker compose down -v` cần được kiểm soát nghiêm ngặt?
36. Nếu production vô tình kế thừa development bind mount, cần kiểm tra Compose merge thế nào?
37. Khi phát hiện host secrets directory đã được mount ro vào API, vẫn cần cân nhắc những rủi ro gì?
38. Nếu container đã có quyền đọc token và truy cập Internet, `:ro`/non-root có chặn data exfiltration không?
39. Vì sao một mount ro không thay được authentication hoặc data integrity ở tầng ứng dụng?
40. Những negative tests nào nên dùng để bảo đảm reader không thể ghi nhưng writer vẫn được ghi hợp lệ?
41. Điều gì xảy ra nếu two containers cùng ghi một file JSON mà không có locking/transactions?
42. Trước khi chạy init job root để sửa ownership volume, cần xác minh những thông tin nào?
43. Vì sao policy-as-code phải kiểm tra merged Compose model chứ không chỉ lint từng YAML file?
44. Khi một API không khởi động do `Permission denied`, tại sao không nên sửa ngay bằng `--privileged`?
45. Khi nào nên tách một writer service riêng khỏi các reader services?
46. Nếu bind source chứa một nested mount writable, những kiểm tra nào cần bổ sung trước khi khẳng định mọi dữ liệu đều readonly?

**Ghi nhớ:** Bảo vệ mount bắt đầu từ **thu hẹp nguồn được gắn**, không phải chỉ thêm `:ro` ở cuối một đường dẫn lớn. Dùng **bind mount read-only** cho config/data chỉ đọc, **named volume có quyền ghi được giới hạn** cho state, **tmpfs có quota** cho file tạm, và **không mount Docker socket hoặc host filesystem nhạy cảm** nếu không thật sự cần. `:ro` **chỉ chặn ghi qua mount đó**, không chặn đọc, không tạo snapshot và không thu hồi quyền của writer khác. Kết hợp `USER` non-root, rootfs readonly, ACL/LSM, Docker context và Compose model đã merge; cuối cùng **kiểm chứng bằng `docker inspect` cùng phép thử đọc/ghi âm tính và dương tính trên dữ liệu lab**, không chỉ tin vào YAML.
