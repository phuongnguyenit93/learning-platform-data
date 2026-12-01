# Gắn tệp hoặc thư mục ở chế độ chỉ đọc

## 1. Vì sao cần một mount chỉ đọc?

Một container chạy ứng dụng thường cần **đọc** tệp cấu hình, chứng chỉ CA, template hoặc các tài nguyên được quản trị trên máy chủ, nhưng **không cần quyền sửa** các tệp đó. Nếu gắn một thư mục host vào container ở chế độ ghi mặc định, lỗi lập trình, một script khởi động hoặc tiến trình bị xâm nhập có thể sửa/xóa dữ liệu nằm ngay trên host. Gắn **read-only mount** giúp thu hẹp thao tác được phép: container có thể đọc nội dung đã được cấp quyền, nhưng không được ghi qua điểm mount đó theo cách thông thường.

Ví dụ một dịch vụ API cần đọc tệp `/srv/myapp/config/app.yml` do nhóm vận hành cung cấp. Thay vì đóng tệp vào image hoặc mount ở chế độ ghi, có thể dùng:

```bash
docker run --rm \
  --mount type=bind,source=/srv/myapp/config/app.yml,target=/etc/myapp.yml,readonly \
  alpine:3.21 cat /etc/myapp.yml
```

Đây là ví dụ về **cú pháp**; đường dẫn `/srv/myapp/config/app.yml` phải là tệp có thật **trên máy chạy Docker daemon** và người dùng phải được phép đọc nó. Không chạy nguyên văn trên production nếu chưa xác nhận đường dẫn và nội dung tệp.

Bài thuộc chương **Bind mount và tmpfs** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Kiến thức kết nối với Docker Engine, Dockerfile/BuildKit, Compose, quản lý dữ liệu, kiểm soát quyền và bảo mật chuỗi cung ứng: image đóng gói ứng dụng không tự quyết định dữ liệu nào được mount khi tạo container, và chế độ chỉ đọc của mount là **một phần của thiết kế runtime**.

Sau bài học, bạn có thể:

1. Giải thích bind mount, `source`, `target` và `readonly`/`ro`.
2. Gắn **một tệp** hoặc **cả thư mục** từ host vào container ở chế độ chỉ đọc bằng `--mount` hoặc `-v`.
3. Khai báo mount chỉ đọc trong Docker Compose và phân biệt nó với `read_only` của service.
4. Kiểm chứng container đọc được nhưng không ghi được qua mount, đồng thời nhận diện ảnh hưởng lên tệp host.
5. Phân biệt bind mount read-only với named volume read-only, tmpfs và root filesystem chỉ đọc.
6. Chẩn đoán lỗi sai kiểu file/thư mục, quyền đọc, đường dẫn host, SELinux, Docker Desktop và quá trình cập nhật cấu hình.
7. Hiểu giới hạn bảo mật của `:ro`, nhất là Docker socket, nested mounts và dữ liệu nhạy cảm.

> **Phạm vi:** Các lệnh thực hành chủ yếu dành cho **Linux containers** và terminal POSIX (Bash/zsh). Docker Desktop trên Windows/macOS có lớp chia sẻ đường dẫn từ host vào Linux VM; cú pháp đường dẫn trong PowerShell và quyền file có thể khác. Không áp dụng nguyên xi quy tắc POSIX/SELinux cho Windows containers.

## 2. Bản chất của bind mount chỉ đọc

**Bind mount** cho phép đưa một đường dẫn của **Docker daemon host** vào một đường dẫn bên trong container. Thông thường:

- `source` (hoặc `src`): đường dẫn **trên host/daemon** chứa tệp hoặc thư mục.
- `target` (hoặc `dst`/`destination`): vị trí **trong container** để ứng dụng truy cập.
- `readonly` hay `ro`: yêu cầu mount ở chế độ **không cho ghi qua mount**.

```mermaid
flowchart LR
    Host["Host filesystem\n/srv/app/config/"] --> Bind["Bind mount\nread-only"]
    Bind --> Container["Container\n/etc/app-config/"]
    App["Ứng dụng"] -->|Đọc| Container
    App -.->|Ghi: bị từ chối| Container
    Admin["Host administrator"] -->|Vẫn có thể sửa nguồn| Host
```

Điểm quan trọng là **read-only ở phía container không khóa tệp ở host**. Quản trị viên host hoặc một container khác có quyền ghi vào cùng source có thể thay đổi dữ liệu. Một tiến trình trong container đọc file sau khi host sửa nội dung có thể nhìn thấy dữ liệu mới tùy cơ chế cập nhật/file binding và hành vi caching của ứng dụng.

### 2.1. Mặc định bind mount có thể ghi

Nếu không nêu `ro`/`readonly`, bind mount thường được tạo ở chế độ **read-write**. Do đó, đây không chỉ là thay đổi cách hiển thị; nó tác động trực tiếp đến quyền thay đổi tệp host thông qua mount.

| Trường hợp | Container đọc qua mount | Container ghi qua mount | Host ghi vào source |
| --- | --- | --- | --- |
| Bind mount mặc định `rw` | Có nếu có quyền đọc | Có nếu mount và quyền file cho phép | Vẫn theo quyền host |
| Bind mount `ro`/`readonly` | Có nếu có quyền đọc | **Bị từ chối** qua mount đó | Vẫn theo quyền host |
| Không có mount | Không thấy dữ liệu host qua đường dẫn đó | Chỉ tác động filesystem container nếu có quyền | Không liên quan |
| Root filesystem `--read-only` nhưng có mount `rw` | Có theo mount | Có thể ghi tại mount `rw` được phép | Theo quyền host |

Cả `ro` lẫn quyền truy cập bên trong container **không cấp thêm quyền đọc** nếu UID/GID, ACL hoặc chính sách MAC trên host đang từ chối. Một root process trong container cũng không nên được xem là có thể bỏ qua mọi quy tắc bảo mật của mount, đặc biệt khi dùng rootless Docker, user namespaces hoặc SELinux.

### 2.2. File mount và directory mount có khác nhau không?

Có hai kiểu nguồn:

- **File → file**: gắn một tệp cấu hình riêng vào đường dẫn tệp của container. Thích hợp khi chỉ muốn cho phép ứng dụng thấy một artifact.
- **Directory → directory**: gắn một thư mục chứa nhiều tệp vào đường dẫn thư mục trong container. Phù hợp cho bộ cấu hình, template hoặc static assets.

Mount file không tự cấp quyền truy cập toàn bộ thư mục cha; mount thư mục làm các mục con trong source hiển thị ở target, theo quyền và semantics của filesystem. Không nên mount cả thư mục lớn của host chỉ vì cần một tệp nhỏ.

### 2.3. Dữ liệu có sẵn ở target sẽ bị che khuất

Nếu image đã có `/etc/myapp/default.yml` và bạn bind mount thư mục host vào `/etc/myapp`, nội dung thư mục gốc trong image **bị che khỏi container tại điểm mount** trong lúc container dùng mount. Docker không tự trộn hai bộ tệp.

Không giải quyết lỗi thiếu file bằng cách ghi đè hoặc xóa tùy tiện nội dung host. Kiểm tra xem ứng dụng đang kỳ vọng các file được bake vào image hay các file được cung cấp qua mount. Một bind mount sai target có thể khiến cả đường dẫn ứng dụng cần bị ẩn.

## 3. Cú pháp Docker CLI: `--mount` và `-v`

### 3.1. `--mount`: nêu rõ type/source/target/readonly

Với một thư mục host đã tồn tại:

```bash
docker run --rm \
  --mount type=bind,source=/srv/myapp/config,target=/etc/myapp,readonly \
  alpine:3.21 ls -la /etc/myapp
```

Các thành phần:

- `type=bind` xác định bind mount từ đường dẫn host.
- `source=/srv/myapp/config` là đường dẫn host **tuyệt đối** theo quan điểm Docker daemon.
- `target=/etc/myapp` là đường dẫn tuyệt đối trong container.
- `readonly` là cờ không cần giá trị, tương đương ý định `ro`; trên các phiên bản hỗ trợ có thể viết `readonly=true`.
- `--rm` chỉ dọn **container** sau khi lệnh kết thúc; nó **không xóa** source host.

`--mount` có ưu điểm là rõ loại mount và thường **báo lỗi nếu source bind chưa tồn tại**, giúp tránh vô tình tạo thư mục host do gõ sai đường dẫn.

### 3.2. `-v`/`--volume`: dạng ngắn với `:ro`

Cùng ý định có thể viết:

```bash
docker run --rm \
  -v /srv/myapp/config:/etc/myapp:ro \
  alpine:3.21 ls -la /etc/myapp
```

Cú pháp tổng quát:

```text
-v <host-path>:<container-path>[:options]
```

Với bind mount, đặt `:ro` trong options để ngăn ghi từ container. Nếu không nêu `:ro` thì thường là `rw`. Trên Windows/PowerShell, đường dẫn host có ký tự ổ đĩa `C:` và quy tắc trích dẫn khác; ưu tiên kiểm tra cú pháp Docker Desktop phù hợp, không tự ghép đường dẫn Windows vào ví dụ Linux.

**Cảnh báo:** Với dạng `-v`, khi source host **chưa tồn tại**, Docker thường có thể tạo **thư mục** tại đường dẫn source đó. Nếu bạn định mount một *tệp* nhưng gõ sai tên, kết quả có thể là một thư mục mới và sau đó container lỗi vì kiểu mount không khớp. `--mount type=bind` là lựa chọn dễ phát hiện typo hơn trong quy trình cần an toàn.

### 3.3. So sánh hai dạng cú pháp

| Đặc điểm | `--mount` | `-v` / `--volume` |
| --- | --- | --- |
| Cách khai báo | Cặp khóa/giá trị tường minh | Dạng ngắn ngăn bằng dấu hai chấm |
| Read-only | `readonly` hoặc `ro` theo cú pháp được hỗ trợ | `:ro` |
| Dễ hiểu type/source/target | Rõ ràng | Ngắn, nhưng dễ nhầm với volume |
| Source bind không tồn tại | Thường báo lỗi ngay | Có thể tạo source thành **directory** |
| Hỗ trợ đường dẫn phức tạp | Dùng quote và kiểm tra parser; dấu phẩy có ý nghĩa phân cách | Dùng quote và chú ý dấu hai chấm/OS |
| Dùng trong ví dụ bảo mật | **Nên ưu tiên** khi cần ngăn tạo host path ngoài ý muốn | Phù hợp khi source đã xác nhận chắc chắn |

Đường dẫn có dấu cách nên được quote theo shell đang dùng. Trong cả hai cách, **source là của daemon host**; nếu Docker CLI trỏ đến Docker Engine từ xa, không thể tùy ý gắn file chỉ tồn tại trên laptop của người điều khiển.

## 4. Lab 1: gắn một tệp chỉ đọc và thử thao tác ghi

Các bước sau chạy trên **Docker daemon dùng Linux containers** và terminal POSIX. Hãy chọn thư mục lab riêng mà bạn có quyền sửa, không dùng file hệ thống thật hoặc dữ liệu production.

### 4.1. Chuẩn bị tệp nguồn

```bash
mkdir -p ro-bind-lab
printf 'mode=training\n' > ro-bind-lab/app.conf

# Xem chính xác file sẽ mount.
ls -l ro-bind-lab/app.conf
cat ro-bind-lab/app.conf
```

Trong lab này, file host là `$(pwd)/ro-bind-lab/app.conf`. Tên `ro-bind-lab` chỉ dành cho thí nghiệm; nếu thư mục này đã tồn tại từ trước, hãy dùng một thư mục mới có tên riêng để tránh ghi đè file.

### 4.2. Mount file vào container qua `--mount readonly`

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/ro-bind-lab/app.conf,target=/etc/lab.conf,readonly" \
  alpine:3.21 \
  cat /etc/lab.conf
```

Kết quả kỳ vọng:

```text
mode=training
```

Lệnh chỉ đọc một tệp rồi container thoát; file host không bị xóa. Nếu Docker context trỏ daemon từ xa không chia sẻ đường dẫn này, lệnh có thể báo source không tồn tại. Docker Desktop chỉ hoạt động nếu thư mục host được chia sẻ/ánh xạ hợp lệ đến daemon VM.

### 4.3. Kiểm chứng container không thể ghi qua mount

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/ro-bind-lab/app.conf,target=/etc/lab.conf,readonly" \
  alpine:3.21 \
  sh -c 'cat /etc/lab.conf; if printf "changed\n" >> /etc/lab.conf; then echo "UNEXPECTED: write succeeded"; exit 1; else echo "EXPECTED: read-only mount denied write"; fi'
```

`/bin/sh` của Alpine sẽ thử append vào file mounted ở chế độ read-only. Kết quả mong đợi là báo lỗi kiểu `Read-only file system` và in `EXPECTED: read-only mount denied write`. Thử trên **file lab** thay vì file quan trọng.

Tiếp tục kiểm tra host:

```bash
cat ro-bind-lab/app.conf
```

Nội dung vẫn là `mode=training`. Thông báo lỗi trên stderr trong bước thử ghi là **kết quả dự kiến**, không phải thất bại của bài lab.

### 4.4. Dùng `-v :ro` cho cùng trường hợp

```bash
docker run --rm \
  -v "$(pwd)/ro-bind-lab/app.conf:/etc/lab.conf:ro" \
  alpine:3.21 \
  cat /etc/lab.conf
```

Lệnh này mang cùng mục đích: một tệp nguồn và một đường dẫn đích, chỉ đọc. Đừng bỏ `:ro` khi chuyển giữa hai cú pháp. Quyền `ro` áp dụng ở **mount**, khác với đổi permission bits của file host bằng `chmod`.

## 5. Lab 2: gắn cả thư mục chỉ đọc

### 5.1. Chuẩn bị hai tệp trong thư mục nguồn

```bash
mkdir -p ro-bind-lab/config
printf 'log.level=info\n' > ro-bind-lab/config/app.properties
printf 'Hello from templates\n' > ro-bind-lab/config/template.txt
```

### 5.2. Đọc nhiều tệp nhưng không tạo tệp mới qua mount

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/ro-bind-lab/config,target=/opt/config,readonly" \
  alpine:3.21 \
  sh -c 'ls -la /opt/config; cat /opt/config/app.properties; if touch /opt/config/new.txt; then echo "UNEXPECTED: write succeeded"; exit 1; else echo "EXPECTED: directory is read-only"; fi'
```

Với bind mount chỉ đọc, các tệp có thể được đọc khi permission cho phép, nhưng tạo tệp con trong `/opt/config` phải bị từ chối. Một chương trình chỉ cần đọc template/config không có lý do nhận quyền ghi toàn bộ thư mục nguồn.

### 5.3. Host cập nhật file sau khi container được tạo

Mount `ro` **không đóng băng phiên bản dữ liệu**. Host vẫn có thể sửa `ro-bind-lab/config/app.properties`. Nếu một process trong container mở/đọc lại file ở cùng mount, nó thường thấy nội dung mới do host ghi.

Nhưng cần phân biệt:

- Ứng dụng có thể đọc cấu hình **chỉ một lần lúc start** và giữ giá trị trong RAM, nên sửa host không tự reload.
- Với **bind mount một file riêng**, công cụ cập nhật theo cơ chế *ghi file mới rồi atomic rename* có thể thay inode/path phía host, trong khi mount vẫn trỏ tới đối tượng file cũ. Khi đó container có thể tiếp tục thấy nội dung cũ; hành vi còn phụ thuộc kiểu mount/runtime/filesystem.
- Bind mount **thư mục** và để ứng dụng mở lại file theo đường dẫn trong thư mục đôi khi phù hợp hơn với cơ chế đổi file bằng rename, nhưng ứng dụng vẫn cần watcher/reload được thiết kế rõ ràng.

Khi cần cập nhật cấu hình có kiểm soát, nên sử dụng release/config version rõ ràng và **tạo lại hoặc restart container** theo chính sách rollout khi cần, thay vì mặc định chỉnh host file sẽ khiến tất cả process dùng giá trị mới tức thì.

### 5.4. Phạm vi quyền ghi

Ngay cả khi bind mount `/opt/config` là `ro`, ứng dụng vẫn có thể ghi vào các đường dẫn **khác** của writable container filesystem hoặc các mount `rw` riêng nếu được cấp quyền. Không coi `ro` trên một thư mục là toàn bộ container đã bất biến.

## 6. Gắn tệp và thư mục chỉ đọc trong Docker Compose

Docker Compose dùng trường `volumes` của service để khai báo bind mounts. Có thể viết dạng ngắn hoặc dài, nhưng khi cần kiểm soát rõ nguồn/đích và tránh tạo nhầm thư mục host, **dạng dài thường dễ review hơn**.

### 6.1. Compose short syntax với `:ro`

Giả sử file `compose.yaml` nằm trong thư mục chứa thư mục lab `ro-bind-lab/config` đã chuẩn bị ở mục 5:

```yaml
services:
  config-reader:
    image: alpine:3.21
    volumes:
      - ./ro-bind-lab/config:/etc/demo-config:ro
    command: ["cat", "/etc/demo-config/app.properties"]
```

Trong Compose, `./ro-bind-lab/config` là đường dẫn host tương đối, thường được giải từ **thư mục project/Compose file** theo quy tắc Compose hiện hành. Đây **không phải** đường dẫn nội bộ container. Đường dẫn container là `/etc/demo-config`.

Chạy từ thư mục đúng chứa `compose.yaml`:

```bash
docker compose config
docker compose run --rm config-reader
```

Kết quả mong đợi là nội dung `log.level=info`. Bài lab dùng `docker compose run --rm` như một **job đọc rồi thoát**, không yêu cầu triển khai service nền hoặc công bố cổng mạng.

### 6.2. Compose long syntax: `type: bind` và `read_only: true`

Có thể thay `volumes` của service ở trên bằng:

```yaml
services:
  config-reader:
    image: alpine:3.21
    volumes:
      - type: bind
        source: ./ro-bind-lab/config
        target: /etc/demo-config
        read_only: true
        bind:
          create_host_path: false
    command: ["cat", "/etc/demo-config/app.properties"]
```

Ý nghĩa:

- `type: bind`: nguồn là một đường dẫn host.
- `source`: thư mục nguồn tương đối với project.
- `target`: điểm mount bên trong container.
- `read_only: true` **nằm trong một mục của `volumes`**: mount này không cho ghi.
- `bind.create_host_path: false`: trên các phiên bản Compose hỗ trợ, yêu cầu **không tự tạo đường dẫn nguồn** nếu nó chưa tồn tại; giúp bắt lỗi typo sớm.

Kiểm tra phiên bản Compose và kết quả `docker compose config` trước khi dùng một tùy chọn Compose mới. Nếu công cụ báo không hỗ trợ `create_host_path`, cần chọn cách quản lý nguồn an toàn phù hợp với phiên bản đang có; đừng bỏ kiểm tra source rồi tin rằng đường dẫn luôn đúng.

### 6.3. `read_only: true` của service là một lựa chọn khác

Có hai vị trí cùng dùng chữ `read_only` nhưng khác phạm vi:

```yaml
services:
  config-reader:
    image: alpine:3.21

    # Root filesystem của container: chỉ đọc.
    read_only: true

    volumes:
      # Chỉ riêng bind mount này: chỉ đọc.
      - type: bind
        source: ./ro-bind-lab/config
        target: /etc/demo-config
        read_only: true

    # Thư mục tạm được mount trong RAM cho dữ liệu ngắn hạn.
    tmpfs:
      - /tmp

    command: ["cat", "/etc/demo-config/app.properties"]
```

**Điểm phân biệt:**

- `services.config-reader.read_only: true`: yêu cầu **root filesystem container** ở chế độ chỉ đọc (tương tự ý định của `docker run --read-only`).
- `services.config-reader.volumes[].read_only: true`: chỉ giới hạn **một mount cụ thể**.
- `tmpfs: /tmp`: cho phép một vùng tạm riêng, thường có thể ghi, dù root filesystem đọc-only.

Một service có rootfs `read_only` vẫn có thể **ghi vào named volume, bind mount hoặc tmpfs được gắn `rw`**, nếu quyền truy cập cho phép. Ngược lại, service rootfs bình thường vẫn có thể dùng bind mount `ro` để bảo vệ một thư mục host.

### 6.4. Cách kiểm tra Compose trước khi triển khai

```bash
docker compose config

# Trong project lab có service config-reader.
docker compose run --rm config-reader
```

Không dùng `docker compose down -v` để dọn một bài thử `ro`, vì `-v` có thể xóa named volumes của project khác nếu thư mục/project không như bạn nghĩ. Với `docker compose run --rm` ở trên, container thử nghiệm tự được xóa; **source trên host không bị xóa**.

## 7. Quyền đọc thực tế: UID/GID, ACL, SELinux và host filesystem

Read-only mount chỉ quy định **không được ghi qua mount**. Nó không cấp quyền đọc nếu user đang chạy process không được phép đọc source.

### 7.1. Permission bits vẫn có tác dụng

Ví dụ host có:

```text
-rw------- 1 root root  app.conf
```

Nếu container chạy ứng dụng với UID 10001 và không có quyền phù hợp, việc dùng `:ro` không khiến UID 10001 đọc được file. Tương tự, với directory mount, process phải có quyền traversal/search trên các thư mục mà nó đi qua và quyền đọc file tương ứng.

Kiểm tra nguồn trên Linux/macOS:

```bash
ls -ld ro-bind-lab/config
ls -l ro-bind-lab/config
```

Có thể thử bằng process không chạy root (trên file lab có quyền đọc hợp lệ):

```bash
docker run --rm \
  --user 10001:10001 \
  --mount "type=bind,source=$(pwd)/ro-bind-lab/config,target=/opt/config,readonly" \
  alpine:3.21 \
  cat /opt/config/app.properties
```

Kết quả phụ thuộc permission bits, ACL, owner/group của file trên daemon host, user namespace mapping, cơ chế chia sẻ file của Docker Desktop và chính sách bảo mật. **Không tự sửa bằng `chmod 777` hoặc chuyển app sang root** nếu gặp lỗi. Hãy xác định UID/GID ứng dụng thực tế rồi cấp quyền đọc tối thiểu qua group/ACL hoặc cách cung cấp cấu hình thích hợp.

### 7.2. Rootless Docker và user namespace

Trong Docker rootless hoặc môi trường có user namespace remapping, UID/GID bên trong container có thể được ánh xạ khác với UID/GID trên host. Vì vậy, file mà host user đọc được chưa chắc ứng dụng trong container với `USER` khác sẽ đọc được, và ngược lại.

Cần kiểm tra mapping, quyền truy cập và nơi lưu file thực tế của **daemon**. Thay Dockerfile `USER root` chỉ để vượt lỗi permission không giải quyết nguyên nhân gốc và làm tăng quyền ứng dụng.

### 7.3. SELinux/AppArmor và nhãn truy cập

Trên một số Linux host dùng SELinux, việc bind mount một đường dẫn có permission bits đọc được vẫn có thể bị SELinux từ chối. Docker có những tùy chọn gắn nhãn SELinux cho volume/bind mount ở dạng `-v` (như `:z` và `:Z`) trong môi trường phù hợp.

**Cảnh báo:** Các tùy chọn relabel có thể **sửa nhãn SELinux của file/thư mục host** và tác động tới phần mềm khác; đặc biệt không áp dụng tùy tiện với `/etc`, `/home` hoặc thư mục hệ thống. Chúng **không phải** cờ thay thế cho `:ro` và không phải công tắc “bỏ qua bảo mật”. Hãy dùng chính sách và quy trình được quản trị hệ thống phê duyệt.

Đừng nhầm một lỗi `Permission denied` do SELinux với `Read-only file system` do mount read-only. Hai lỗi có nguyên nhân và cách xử lý khác nhau. AppArmor hoặc các cơ chế MAC khác cũng có thể hạn chế truy cập tùy cấu hình daemon/host.

### 7.4. Docker Desktop và daemon từ xa

Với Docker Desktop, bind mount từ Windows/macOS vào Linux VM phụ thuộc cơ chế file sharing, path mapping, quyền host và cài đặt Desktop. Không thể mặc định `/Users/...` hay `C:\...` của laptop là một đường dẫn trên Docker Engine từ xa.

Khi dùng Docker context trỏ server remote, **source phải có trên server đó**, trừ khi nền tảng có cơ chế chia sẻ đường dẫn được cấu hình rõ ràng. Chỉ đổi quote hoặc chạy shell với quyền cao trên laptop không biến file local thành file remote.

## 8. Bind mount chỉ đọc, named volume, tmpfs và rootfs chỉ đọc

Các cơ chế đều liên quan tới lưu trữ, nhưng khác mục tiêu và vòng đời.

| Cơ chế | Dữ liệu đến từ đâu? | Có thể đọc-only? | Vòng đời thường gặp |
| --- | --- | --- | --- |
| Bind mount `:ro` | File hoặc thư mục cụ thể trên Docker host | **Có** | Gắn với đường dẫn host; dữ liệu vẫn do host quản lý |
| Bind mount `:rw` | File/thư mục trên Docker host | Không mặc định readonly | Thay đổi từ container có thể tác động trực tiếp host |
| Named volume gắn `:ro` | Volume do Docker quản lý | **Có** | Dữ liệu có thể tồn tại sau khi container bị xóa |
| Tmpfs mount | Bộ nhớ tạm do kernel/runtime quản lý | Thường dùng như vùng ghi tạm | Dữ liệu mất khi container dừng/khởi tạo lại tương ứng |
| `--read-only` | Root filesystem/container writable layer | **Có**, trên rootfs | Không ngăn những mount `rw` riêng |
| `COPY` cấu hình vào image | Filesystem layer của image | Image layer không ghi trực tiếp | Dữ liệu gắn với bản image/build; sửa cần build mới |

### 8.1. Named volume read-only phù hợp khi dữ liệu được chuẩn bị từ trước

Một **named volume** không chỉ định một thư mục host theo cách bind mount. Docker quản lý vị trí lưu và vòng đời. Bạn có thể cấp quyền đọc đối với volume đã được chuẩn bị:

```bash
# Giả định volume tên shared-assets đã có sẵn và có dữ liệu.
docker run --rm \
  --mount type=volume,source=shared-assets,target=/data,readonly \
  alpine:3.21 ls -la /data
```

Đây là **ví dụ cú pháp**. Nếu volume chưa tồn tại, Docker có thể tạo volume trống; read-only mount không phải nơi để ứng dụng ghi nội dung lần đầu. Cần quy trình seed dữ liệu riêng và quyền quản trị volume phù hợp. Đừng dùng `docker volume rm` trên volume production để thử.

### 8.2. Tmpfs không phải bind mount chỉ đọc

**Tmpfs** là filesystem tạm, thường đặt ở RAM và có thể dùng để chứa dữ liệu ngắn hạn như file tạm hoặc runtime state. Nó không phải một thư mục host được bind vào container. Khi container dừng, dữ liệu tmpfs tương ứng thường mất.

Một ví dụ kết hợp rootfs chỉ đọc với tmpfs cho dữ liệu tạm:

```bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,nosuid,size=16m \
  alpine:3.21 \
  sh -c 'printf "temp-data\n" > /tmp/value.txt; cat /tmp/value.txt'
```

Lệnh trên cho thấy root filesystem read-only nhưng `/tmp` vẫn có thể ghi nhờ tmpfs mount riêng. Giới hạn dung lượng tmpfs cần được lựa chọn theo nhu cầu và kiểm soát tài nguyên; bộ nhớ tmpfs không miễn phí và có thể gây áp lực bộ nhớ/OOM.

### 8.3. `--read-only` không thay cho `:ro` trên bind mount

Ví dụ container có read-only rootfs nhưng lại bind một directory ở chế độ mặc định `rw`:

```bash
# Chỉ minh họa sự khác biệt cấu hình; không chạy với host path quan trọng.
docker run --rm \
  --read-only \
  --mount type=bind,source=/srv/myapp/data,target=/data \
  alpine:3.21 ls -la /data
```

Dù rootfs được gắn đọc-only, bind mount ở `/data` vẫn có thể writable. Nếu muốn **bảo vệ thư mục host**, phải đánh dấu read-only trên **mount**:

```bash
docker run --rm \
  --read-only \
  --mount type=bind,source=/srv/myapp/config,target=/etc/myapp,readonly \
  --tmpfs /tmp:rw,nosuid,size=16m \
  alpine:3.21 ls -la /etc/myapp
```

Hai lệnh ở trên là **cú pháp minh họa**; chúng yêu cầu đường dẫn host tương ứng tồn tại. Một cấu hình hardened thường phối hợp rootfs read-only, các mount dữ liệu hạn chế, user không phải root và những filesystem tạm có giới hạn, chứ không chỉ dùng một cờ.

## 9. Giới hạn bảo mật: `:ro` không phải ranh giới tuyệt đối

### 9.1. Không có quyền ghi ở mount khác với không có tác động

Read-only bind mount thường chặn ghi trực tiếp vào dữ liệu host **qua điểm mount ấy**. Nó **không tự ngăn** ứng dụng:

- Gửi nội dung đã đọc ra mạng hoặc ghi vào log.
- Ghi dữ liệu tương tự ở một đường dẫn khác có quyền `rw`.
- Sửa source thông qua một **API khác**, dịch vụ khác hoặc mount khác có quyền ghi.
- Bị cấu hình quá đặc quyền (ví dụ `--privileged`/khả năng mount) làm suy yếu các ràng buộc mà môi trường mặc định áp dụng.

Vì vậy, mount `:ro` là biện pháp **giảm quyền**, không phải chứng nhận container không thể làm hại host trong mọi điều kiện.

### 9.2. Đừng mount Docker socket rồi nghĩ `:ro` là read-only API

Một mẫu nguy hiểm:

```bash
# KHÔNG chạy: chỉ minh họa cấu hình sai về mô hình quyền.
docker run \
  -v /var/run/docker.sock:/var/run/docker.sock:ro \
  some-image
```

Dù socket file được bind ở chế độ `:ro`, tiến trình có thể **kết nối tới socket** nếu quyền cho phép rồi gửi các lệnh Docker API thay đổi trạng thái daemon (tạo container, mount host, v.v.). Read-only mount trên socket **không biến Docker Engine API thành API chỉ đọc**.

Không cấp Docker socket cho container không tin cậy. Nếu thực sự cần quan sát Docker, nên xem giải pháp API proxy phân quyền, telemetry được xuất có kiểm soát hoặc plugin phù hợp, thay vì hiểu sai `:ro` là biện pháp an toàn đầy đủ.

### 9.3. Nested mounts và đệ quy read-only

Nếu source directory trên host chứa **submount** (một filesystem/mount khác lồng bên trong), semantics read-only đệ quy có thể phụ thuộc **Docker Engine và phiên bản Linux kernel**. Trên kernel hỗ trợ cơ chế recursive read-only phù hợp, submount có thể được đánh dấu readonly theo cách tương ứng; trên các hệ thống cũ, không nên mặc định mọi submount đều readonly chỉ vì outer bind `ro`.

Một số phiên bản Docker hỗ trợ tùy chọn chuyên sâu `bind-recursive` của `--mount`, chẳng hạn yêu cầu chế độ `readonly` cho các submount khi kernel hỗ trợ. Trước khi dựa vào nó cho môi trường nhiều filesystem mount, cần đọc help/tài liệu **đúng phiên bản Docker + kernel** và kiểm tra bằng lab an toàn. Không tự coi ví dụ bind mount thư mục thông thường là phép kiểm thử đầy đủ cho cây submount.

### 9.4. Symlink, path traversal và quyền hạn chế

Source directory do host quản lý có thể chứa symlinks, hardlinks hoặc những đường dẫn do tác vụ khác tạo. Mặc dù mount `ro` chặn ghi thông thường, ứng dụng vẫn có thể **đọc** những nội dung mà đường dẫn và cơ chế bảo mật cho phép. Không mount thư mục cha quá rộng như `/`, `/etc` hoặc toàn bộ `/home` chỉ để đọc một tệp config.

Khi một directory do người không tin cậy có thể sửa được đem bind mount, họ có thể thay đổi dữ liệu/container nhìn thấy (kể cả symlinks trong phạm vi), tạo rủi ro **thay đổi cấu hình ngoài ý muốn**. Dữ liệu cần tính toàn vẹn cao nên có quản trị nguồn, chữ ký/checksum và kiểm soát thay đổi ngoài Docker.

### 9.5. File nhạy cảm vẫn có thể bị lộ khi chỉ đọc

Tệp private key, token, credential, SSH config hoặc secrets khác có thể bị **đọc và rò rỉ** dù mount `:ro`. Chỉ cung cấp đúng tệp cần dùng, quyền đọc tối thiểu, không ghi log nội dung, giới hạn network/egress và sử dụng cơ chế quản lý secret phù hợp (ví dụ secret store/Compose secrets khi hỗ trợ).

Read-only không mã hóa nội dung, không tự đặt expiration, không tự rotate secrets và không xóa khả năng bị đọc khi container bị xâm nhập.

## 10. Những lựa chọn thiết kế phù hợp khi triển khai

### 10.1. Tách cấu hình cố định khỏi dữ liệu cần ghi

Một API thường cần các đường dẫn khác nhau:

| Đường dẫn | Nhu cầu | Cách cung cấp đề xuất |
| --- | --- | --- |
| `/etc/myapp/config.yml` | Đọc cấu hình ứng dụng | File bind mount `ro` hoặc config mechanism phù hợp |
| `/etc/ssl/certs/` | Đọc CA certificates | Cấu hình trong image hoặc mount `ro` có nguồn đáng tin |
| `/usr/share/myapp/templates/` | Đọc template/static data | Bake vào image hoặc bind mount `ro` |
| `/var/lib/myapp/` | Ghi dữ liệu nghiệp vụ bền vững | Volume/storage được quản lý với quyền ghi phù hợp |
| `/tmp` | Ghi dữ liệu tạm, có thể mất | Tmpfs có giới hạn hoặc nơi lưu tạm riêng |
| `/var/log/myapp/` | Ghi log nếu ứng dụng bắt buộc dùng file | Volume/logging phù hợp; tốt hơn thường là stdout/stderr |

Đừng biến toàn bộ filesystem thành `rw` chỉ vì một thư viện cần ghi file tạm; hãy định vị chính xác nơi cần ghi và cấp một mount riêng có giới hạn.

### 10.2. Read-only mount là hợp đồng giữa app và vận hành

Ứng dụng cần biết rằng thư mục cấu hình là **đầu vào chỉ đọc**. Tránh các startup scripts có thói quen sửa `config.yml` tại chỗ, chạy migration trên directory config hoặc tạo file cache cùng thư mục read-only.

Nếu ứng dụng cần render file cấu hình từ template, có thể:

1. Đọc template từ bind mount `ro`.
2. Tạo output ở `tmpfs` hoặc đường dẫn writable riêng.
3. Chạy ứng dụng với output đó.
4. Kiểm tra secret exposure, permissions, lifecycle và cleanup của output.

Cách này cho phép bảo vệ template nguồn mà vẫn cung cấp file cấu hình cuối cho chương trình.

### 10.3. Build-time bind mount khác runtime bind mount

BuildKit hỗ trợ `RUN --mount=type=bind,...` trong **Dockerfile build stage**. Đây là mount chỉ tồn tại trong quá trình một bước `RUN` thực thi, khác với mount của container do `docker run --mount` hoặc Compose `volumes` tạo ra.

Ví dụ cú pháp build-time:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=bind,source=.,target=/src,readonly \
    test -d /src
```

Dòng trên minh họa khả năng dùng mount đầu vào khi build; nó không khiến container runtime sau này có `/src` từ máy host. Nếu muốn runtime bind mount, phải khai báo khi **tạo container** bằng CLI/Compose. Nếu build cần credentials, dùng BuildKit secret mounts thay vì nhúng token vào build args hoặc filesystem layers.

## 11. Kiểm tra mount thực tế bằng Docker inspect

Lệnh cấu hình đúng trên giấy chưa đủ; khi container đã được tạo, có thể xác minh **mount nào thật sự đang tồn tại và có `RW=false` hay không**.

### 11.1. Tạo container lab để inspect

Trên terminal POSIX, sau khi đã chuẩn bị `ro-bind-lab/config` ở mục 5:

```bash
docker run -d --rm \
  --name ro-bind-inspect-lab \
  --mount "type=bind,source=$(pwd)/ro-bind-lab/config,target=/etc/demo-config,readonly" \
  alpine:3.21 sleep 120
```

Container chạy một process `sleep` ngắn để còn tồn tại khi inspect. Nó **không ghi** vào source. Nếu tên `ro-bind-inspect-lab` đã có, không tạo trùng; dùng tên khác trong môi trường lab.

### 11.2. Xem mount mode do Docker Engine ghi nhận

```bash
docker inspect --format \
  '{{range .Mounts}}{{println .Type .Source .Destination .RW}}{{end}}' \
  ro-bind-inspect-lab
```

Dòng tương ứng với bind mount dự kiến chứa `bind`, đường dẫn source, `/etc/demo-config` và giá trị `false` ở trường `RW`. Kết quả là **trạng thái được Docker Engine cấu hình**, không phải bằng chứng ứng dụng đã đọc đúng nội dung.

Có thể đọc đầy đủ hơn:

```bash
docker inspect --format '{{json .Mounts}}' ro-bind-inspect-lab
```

Trong dữ liệu JSON, tìm `Type` = `bind`, `Destination` = `/etc/demo-config` và `RW` = `false`. Nếu `RW=true`, mount đang writable; cần kiểm tra lại `readonly` hoặc `:ro` thực sự đã được truyền vào lần tạo container.

### 11.3. Dọn container kiểm tra

```bash
docker stop ro-bind-inspect-lab
```

Container có `--rm` sẽ tự xóa khi dừng. `docker stop` yêu cầu tiến trình trong container dừng; không sửa/xóa thư mục host `ro-bind-lab/config`. Nếu container đã tự thoát do `sleep 120` hoàn tất, lệnh stop có thể báo không thấy container, không có nghĩa source đã bị xóa.

### 11.4. Tại sao sửa Compose không đổi mount của container cũ?

Mounts được thiết lập khi **tạo container**. Nếu bạn đổi Compose `read_only: false` thành `true` nhưng chỉ chạy `docker compose restart`, bạn không nên giả định mount của container hiện có sẽ được cấu hình lại. Cần **recreate container** qua một quy trình `docker compose up` phù hợp và xác minh `docker inspect` sau khi áp dụng.

Tương tự, việc sửa Dockerfile rồi build image mới không thay đổi mounts của container cũ. Dockerfile mô tả image; bind mounts thuộc cấu hình runtime do CLI/Compose/orchestrator cung cấp.

## 12. Chẩn đoán lỗi bind mount chỉ đọc

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/cách xử lý |
| --- | --- | --- |
| `invalid mount config for type "bind": bind source path does not exist` | Source host bị gõ sai hoặc chưa tạo | Xem đường dẫn trên **daemon host**; tạo đúng file/thư mục trước khi run |
| `not a directory` hoặc `is a directory` | Mount file vào target cần thư mục, hoặc `-v` đã tạo directory khi bạn muốn file | Kiểm tra loại source và target; dùng `--mount` để lỗi sớm |
| File tồn tại trên laptop nhưng daemon báo không thấy | Docker context trỏ host từ xa hoặc Docker Desktop chưa chia sẻ đường dẫn | `docker context ls`, đường dẫn daemon, Desktop file sharing |
| `Permission denied` khi đọc file qua `:ro` | UID/GID/ACL hoặc SELinux/MAC không cho đọc | Kiểm tra file ownership, modes, group, security labels/log |
| `Read-only file system` khi app khởi động | App cố tạo/sửa file ngay trong mount `ro` hoặc rootfs `--read-only` | Xác định đường dẫn ghi cần thiết; chuyển output sang volume/tmpfs riêng |
| Ghi từ container thành công dù nghĩ là `ro` | Cờ thiếu, áp dụng nhầm mount, đường dẫn thực nằm ngoài mount | `docker inspect .Mounts`, target, `RW`, command thực tế |
| App không thấy file mặc định có trong image | Bind mount che nội dung target trong image | Xem lại target; cung cấp bộ cấu hình đầy đủ hoặc mount tệp thay vì cả directory |
| Compose tạo thư mục host không mong muốn | Source typo với short syntax tạo path | Dùng long syntax và kiểm tra `create_host_path` nếu hỗ trợ |
| Sửa host file nhưng app vẫn dùng config cũ | App chỉ đọc lúc start hoặc file mount giữ inode cũ sau atomic rename | Kiểm tra reload mechanism, loại bind mount, thực hiện rollout/recreate có kiểm soát |
| File đọc được khi container root nhưng không đọc được khi non-root | Mode/UID/GID/user namespace khác | Cấp quyền đọc tối thiểu cho runtime UID/group, không dùng `chmod 777` |
| SELinux từ chối dù UNIX mode đúng | Security label không phù hợp | Kiểm tra audit log và chính sách; relabel chỉ khi được phê duyệt |
| Thấy `RW=false` nhưng secret bị rò rỉ | `ro` ngăn ghi, không ngăn đọc và gửi đi | Xem lại phân quyền, mount đúng tệp, egress/log và secret management |
| Tmpfs không còn dữ liệu sau container restart | Tmpfs chỉ lưu dữ liệu tạm | Chuyển dữ liệu cần tồn tại sang volume/storage bền vững |
| Rootfs `--read-only` nhưng vẫn ghi được `/data` | `/data` là mount `rw` riêng | Kiểm tra `.Mounts` và ngữ nghĩa read-only theo từng mount |

### 12.1. Quy trình điều tra có thứ tự

1. **Xem nơi Docker CLI kết nối:** `docker context ls` và `docker version`. Không suy rằng source luôn nằm trên máy đang mở terminal.
2. **Xác minh source và loại đối tượng:** đường dẫn có tồn tại? Là file hay directory? Quyền đọc của ứng dụng ra sao?
3. **Kiểm tra tham số runtime thực tế:** `--mount ... readonly`, `-v ...:ro` hoặc Compose `volumes[].read_only`; không nhầm với `services.*.read_only`.
4. **Inspect container:** `.Mounts`, `Destination`, `RW`; xem `.HostConfig.ReadonlyRootfs` nếu đồng thời dùng rootfs chỉ đọc.
5. **Thử đọc và thử ghi trên dữ liệu lab:** phân biệt `Permission denied` khi đọc với `Read-only file system` khi ghi.
6. **Kiểm tra chính sách host:** UID/GID, ACL, user namespaces, SELinux và Docker Desktop file sharing.
7. **Đánh giá ứng dụng:** nó có cố ghi cache/cấu hình ngay trong directory read-only không? Có cần reload config hay restart không?

Ví dụ xác minh rootfs read-only:

```bash
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' \
  ro-bind-inspect-lab
```

Chỉ chạy khi container kiểm tra vẫn tồn tại; nếu đã `docker stop` với `--rm` thì không còn đối tượng để inspect. Trường này kiểm tra **root filesystem**, không thay thế trường `RW` của từng mount.

## 13. Bài thực hành tổng hợp: cấu hình chỉ đọc nhưng vẫn có vùng ghi tạm

Mục tiêu: tạo một container đọc cấu hình/tài nguyên từ bind mount `ro`, ghi **chỉ** vào tmpfs riêng, đồng thời root filesystem của container ở chế độ chỉ đọc.

### 13.1. Chuẩn bị

Dùng lại các file `ro-bind-lab/config/app.properties` và `ro-bind-lab/config/template.txt` từ mục 5. Không áp dụng ví dụ lên dữ liệu nhạy cảm.

### 13.2. Khởi chạy container giới hạn quyền ghi

```bash
docker run --rm \
  --read-only \
  --user 10001:10001 \
  --mount "type=bind,source=$(pwd)/ro-bind-lab/config,target=/etc/demo-config,readonly" \
  --tmpfs /tmp:rw,nosuid,size=16m \
  alpine:3.21 \
  sh -c 'cat /etc/demo-config/app.properties; cat /etc/demo-config/template.txt; printf "generated at runtime\n" > /tmp/output.txt; cat /tmp/output.txt'
```

Ở đây:

- Root filesystem ở chế độ `--read-only`.
- Source `ro-bind-lab/config` được gắn vào `/etc/demo-config` với `readonly`.
- `--user 10001:10001` chạy ứng dụng như một UID/GID không phải root.
- `/tmp` là tmpfs riêng, dùng được cho file tạm khi quyền truy cập/mode được thiết lập phù hợp.
- Docker image và container file paths là ví dụ, không chứa secret hoặc dịch vụ bên ngoài.

**Lưu ý về tmpfs và quyền:** Mode/owner của tmpfs mount phụ thuộc cách khởi tạo và tùy chọn runtime; một số môi trường có thể tạo `/tmp` không cho UID 10001 ghi dù root có quyền. Nếu nhận `Permission denied` ở `/tmp`, hãy **kiểm tra mode của mount** và cấu hình quyền đúng cho tmpfs (ví dụ mode 1777 khi công cụ hỗ trợ) thay vì tắt rootfs read-only hoặc chạy ứng dụng như root cho tiện. Với hệ thống thật, chọn tmpfs options theo giới hạn tài nguyên và chính sách host.

### 13.3. Thử chứng minh bind mount vẫn là chỉ đọc

```bash
docker run --rm \
  --read-only \
  --mount "type=bind,source=$(pwd)/ro-bind-lab/config,target=/etc/demo-config,readonly" \
  --tmpfs /tmp:rw,nosuid,size=16m \
  alpine:3.21 \
  sh -c 'if touch /etc/demo-config/created.txt; then echo "FAIL: unexpected write"; exit 1; else echo "PASS: config mount denied write"; fi; touch /tmp/created.txt; echo "PASS: tmpfs allows temporary files"'
```

Ở lần kiểm tra này không chỉ định `--user` để tách **cơ chế mount read-only** khỏi vấn đề permission của UID 10001 trên tmpfs. Bản production vẫn nên chạy ứng dụng bằng user ít quyền sau khi giải quyết mode của tmpfs phù hợp.

### 13.4. Không lưu dữ liệu quan trọng vào tmpfs

Nếu ứng dụng ghi session state, kết quả xử lý hoặc nội dung upload cần bền vững vào tmpfs, dữ liệu có thể mất khi container dừng. Chỉ dùng tmpfs cho thông tin **có thể tái tạo hoặc được thiết kế để mất**. Dữ liệu cần phục hồi phải được commit vào database/object storage/volume có cơ chế durability và backup phù hợp.

### 13.5. Dọn nguồn lab mà không xóa dữ liệu khác

Sau khi không còn container nào dùng nguồn và bạn đã xác nhận đúng thư mục lab tự tạo, có thể xóa **chính những tệp mẫu** và thư mục trống:

```bash
rm ro-bind-lab/app.conf
rm ro-bind-lab/config/app.properties ro-bind-lab/config/template.txt
rmdir ro-bind-lab/config
rmdir ro-bind-lab
```

`rmdir` chỉ xóa thư mục **rỗng**; nếu còn file khác, nó báo lỗi thay vì xóa mọi thứ. Không dùng `rm -rf` hoặc lệnh prune dữ liệu Docker diện rộng cho một bài lab đơn lẻ. Nếu thư mục `ro-bind-lab` không do bạn tạo riêng, không chạy phần dọn này.

## 14. Tình huống vận dụng và câu hỏi tự kiểm tra

### 14.1. Tình huống A — Ứng dụng cần đọc cấu hình nhưng tự sửa file

Một ứng dụng Java có `application.yml` được bind vào container bằng `:ro`. Khi start, entrypoint script cố ghi lại `application.yml` để thay host/port, rồi báo lỗi `Read-only file system`.

**Yêu cầu:** Thiết kế lại sao cho app đọc template `ro`, giá trị runtime được cung cấp qua environment/secret store hoặc được render ra vị trí ghi được riêng. Xác định thành phần nào nên sở hữu quá trình cập nhật config, khi nào cần recreate container và những file nào không được ghi ngược về host.

### 14.2. Tình huống B — Cấp một file nhưng lại mount cả thư mục host

Một service chỉ cần `/etc/myapp/ca.pem`, nhưng Compose đang bind toàn bộ thư mục `/srv/secrets` vào `/run/secrets` ở chế độ `ro`. Trong thư mục host còn có private key và một tệp credential không phục vụ ứng dụng này.

**Yêu cầu:** Giải thích vì sao `ro` chưa đủ an toàn; đề xuất thu hẹp source thành đúng tệp cần dùng, áp dụng quyền đọc tối thiểu và tránh log secret. Cân nhắc cơ chế secrets chuyên biệt nếu workload yêu cầu rotation/quản trị chặt hơn.

### 14.3. Tình huống C — Docker socket được mount `:ro`

Một công cụ giám sát có:

```text
/var/run/docker.sock:/var/run/docker.sock:ro
```

**Yêu cầu:** Vì sao socket bind read-only vẫn có thể cấp khả năng gọi Docker Engine API thay đổi trạng thái nếu process được phép kết nối? Đề xuất cách cung cấp telemetry hoặc API proxy hạn chế quyền thay vì mount socket trực tiếp.

### 14.4. Tình huống D — File mount không thấy thay đổi sau cập nhật

Một file config được gắn **theo file** ở chế độ `ro`. Công cụ quản lý cấu hình trên host cập nhật bằng cách ghi file tạm rồi **atomic rename**. Ứng dụng trong container vẫn đọc nội dung cũ.

**Yêu cầu:** Phân tích khác biệt giữa bind mount tệp và mount thư mục, inode/path và việc ứng dụng chỉ load cấu hình lúc startup. Đề xuất rollout/recreate hoặc cơ chế reload có kiểm chứng, không bỏ `:ro` chỉ để “fix”.

### 14.5. Câu hỏi ôn tập

1. `source` và `target` trong bind mount lần lượt nằm ở đâu?
2. Khác biệt giữa `--mount type=bind,...,readonly` và `-v HOST:TARGET:ro` về cú pháp và xử lý source không tồn tại?
3. Vì sao bind mount mặc định có thể làm container sửa tệp trên host?
4. `:ro` ngăn ai ghi và **không** ngăn ai ghi?
5. Một mount file `ro` có thể đọc được dù user không có permission đọc tệp không?
6. Khi nào nên mount **một file** thay vì **cả directory**?
7. Vì sao nội dung có sẵn trong image ở target bị che khi bind mount một thư mục vào đó?
8. Compose `volumes[].read_only` khác `services.*.read_only` thế nào?
9. Root filesystem `--read-only` có tự khiến tất cả bind mounts trở thành `ro` không?
10. Named volume `:ro` khác bind mount `:ro` ở nơi quản lý dữ liệu và vòng đời ra sao?
11. Tmpfs có phù hợp lưu dữ liệu cần backup không? Vì sao?
12. Vì sao UID/GID, ACL hoặc SELinux vẫn có thể khiến read-only mount không đọc được?
13. Tại sao `:ro` trên Docker socket không làm Docker Engine API chỉ đọc?
14. Vì sao một config cập nhật bằng atomic rename có thể không hiện ngay trong file bind mount?
15. Có nên dùng `chmod 777` hoặc `--privileged` để vượt lỗi permission không?
16. Lệnh `docker inspect` có trường nào thể hiện mount `RW=false`?
17. Điều gì cần kiểm tra khi Docker CLI trên laptop dùng daemon từ xa?
18. Làm sao xác minh ứng dụng ghi được vào `/tmp` nhưng không ghi được vào thư mục cấu hình đã mount?

### 14.6. Checklist trước khi triển khai

- [ ] Source chỉ chứa các file/thư mục ứng dụng thực sự cần đọc.
- [ ] Source tồn tại đúng trên Docker daemon host, loại file/dir phù hợp target.
- [ ] Khai báo `readonly`/`:ro` hoặc Compose `volumes[].read_only: true` rõ ràng.
- [ ] Container chạy với UID/GID ít quyền; quyền đọc được cấp tối thiểu.
- [ ] SELinux/AppArmor, user namespace hoặc Docker Desktop file sharing đã được kiểm tra.
- [ ] Không mount Docker socket/secret store rộng chỉ vì nghĩ `:ro` là an toàn tuyệt đối.
- [ ] Các đường dẫn cần ghi được tách sang volume hoặc tmpfs có kiểm soát.
- [ ] Nếu dùng rootfs read-only, ứng dụng đã được thử startup/shutdown với các thư mục tạm phù hợp.
- [ ] Chính sách cập nhật cấu hình, file replacement và reload/recreate được xác định rõ.
- [ ] `docker inspect .Mounts` cho thấy target đúng và `RW=false`.
- [ ] Có phép thử đọc thành công và ghi bị từ chối trên dữ liệu lab.
- [ ] Có phương án rollback, backup nếu dữ liệu/binding quan trọng thay đổi ở host.

**Ghi nhớ:** Mount tệp/thư mục **chỉ đọc** bằng `--mount type=bind,...,readonly`, `-v HOST:CONTAINER:ro` hoặc `volumes[].read_only: true` trong Compose để giảm quyền ghi của container lên nguồn host. `:ro` **không tự làm host path bất biến**, **không cấp quyền đọc**, **không thay thế secret management**, và **không đồng nghĩa toàn bộ rootfs đã chỉ đọc**. Thiết kế an toàn còn cần chọn đúng source, phân quyền tối thiểu, tách các đường dẫn cần ghi, kiểm tra mount thực tế và kiểm thử hành vi ứng dụng.


