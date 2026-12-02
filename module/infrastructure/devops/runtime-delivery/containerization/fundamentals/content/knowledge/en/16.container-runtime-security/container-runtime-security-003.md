# User namespace và rootless runtime trong mô hình giảm quyền

Trong chương **Bảo mật runtime và giảm quyền của container**, bài học này giải thích cách Linux user namespace ánh xạ UID/GID bên trong container sang danh tính khác trên host, đồng thời phân biệt user namespace remapping với rootless runtime. Hai cơ chế giúp giảm quyền mà tiến trình container có trên host, nhưng chúng thay đổi ranh giới đặc quyền ở những lớp khác nhau.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. User namespace và rootless runtime bổ sung một lớp giảm quyền cho container, hạn chế hậu quả khi ứng dụng hoặc tiến trình trong container bị khai thác.

## 1. Vì sao cần giảm quyền của container?

Container Linux dùng chung kernel với host. Tiến trình bên trong container là tiến trình Linux thật, được cô lập bằng namespaces và bị giới hạn tài nguyên bằng cgroups. Container không phải một máy ảo có kernel riêng.

Trong cấu hình Docker truyền thống, daemon thường chạy với quyền root trên host. Một tiến trình trong container có thể chạy với UID 0 bên trong container. Dù namespaces, capabilities, seccomp và các cơ chế khác giới hạn quyền, việc để tiến trình container có nhiều đặc quyền làm tăng hậu quả nếu cấu hình bị nới lỏng hoặc runtime có lỗ hổng.

Hai cơ chế cần phân biệt:

- **User namespace remapping:** ánh xạ UID/GID trong container sang dải UID/GID không đặc quyền trên host. Docker daemon vẫn có thể chạy bằng root.
- **Rootless runtime:** daemon và container chạy dưới một tài khoản người dùng thông thường, trong user namespace. Không cần daemon root để quản lý các container rootless.

Hai cơ chế đều sử dụng user namespaces nhưng giảm quyền ở các lớp khác nhau. Rootless mode thường bao gồm user namespace mapping cho workload; userns-remap của Docker chủ yếu ánh xạ danh tính container trong khi daemon vẫn là tiến trình đặc quyền.

## 2. User namespace trong Linux

User namespace là một Linux namespace cung cấp phạm vi danh tính và capability riêng. Một tiến trình có thể có UID 0 trong user namespace của nó nhưng UID đó không nhất thiết là UID 0 trong user namespace ban đầu của host.

Ví dụ, tiến trình có thể nhìn thấy:

```text
uid=0(root) gid=0(root)
```

ở bên trong container, trong khi host ánh xạ UID 0 đó thành UID 231072 hoặc một UID không đặc quyền khác. Vì vậy, tên `root` trong container không tự động có nghĩa tiến trình là root của host.

### 2.1. UID/GID mapping

Linux biểu diễn ánh xạ UID trong `/proc/<pid>/uid_map` và ánh xạ GID trong `/proc/<pid>/gid_map`. Mỗi dòng có ba cột:

```text
inside_start outside_start length
```

- `inside_start`: UID/GID bắt đầu trong user namespace của tiến trình.
- `outside_start`: UID/GID tương ứng trong user namespace cha.
- `length`: số ID liên tiếp được ánh xạ.

Ví dụ một container dùng userns-remap có thể có mapping:

```text
         0     231072      65536
```

Điều đó có nghĩa UID 0 bên trong container ánh xạ thành UID 231072 trên host; UID 1 ánh xạ thành 231073, và tiếp tục theo dải dài 65536 ID. GID có mapping tương tự nếu cấu hình subordinate GID tương ứng.

Mapping thực tế phụ thuộc cấu hình daemon, tài khoản và subordinate ID range. Không dùng các con số ví dụ để suy ra UID host trên một máy bất kỳ.

### 2.2. Capability nằm trong phạm vi namespace

Linux capabilities chia quyền root truyền thống thành các quyền nhỏ hơn, ví dụ `CAP_NET_BIND_SERVICE`, `CAP_CHOWN` hoặc `CAP_SYS_ADMIN`. User namespace tạo phạm vi mà trong đó tiến trình có thể có capability đối với tài nguyên thuộc namespace đó.

Một tiến trình có `CAP_SYS_ADMIN` trong user namespace con không vì thế có quyền quản trị tương đương trong user namespace ban đầu của host. Các thao tác ảnh hưởng đến tài nguyên toàn host vẫn cần quyền phù hợp ở namespace cha và phải vượt qua các cơ chế bảo vệ khác.

User namespace giảm phạm vi của quyền; nó không thay thế seccomp, Linux capabilities, LSM như AppArmor/SELinux hoặc các biện pháp bảo vệ kernel.

## 3. Phân biệt ba khái niệm thường bị nhầm

### 3.1. Chạy ứng dụng bằng user không phải root

Dockerfile có thể đặt:

```dockerfile
FROM alpine:3.21
RUN addgroup -S app && adduser -S -G app app
USER app
CMD ["./server"]
```

Hoặc lúc chạy:

```bash
docker run --rm --user 10001:10001 example/api:1.0
```

`USER` và `--user` chọn UID/GID của tiến trình bên trong container. Chúng giảm quyền của ứng dụng ở cấp process identity. Nếu không có user namespace mapping, UID 0 trong container vẫn có thể tương ứng với UID 0 trên host đối với một số đường truy cập và thao tác kernel, dù capabilities và các cơ chế khác vẫn có thể hạn chế.

### 3.2. Userns-remap

Userns-remap ánh xạ UID/GID của tiến trình container sang subordinate ID range trên host. Docker daemon vẫn chạy với quyền root, nhưng UID 0 trong container được ánh xạ thành UID không đặc quyền của host.

### 3.3. Rootless runtime

Rootless runtime chạy daemon dưới tài khoản không phải root. Daemon và container nằm trong user namespace do tài khoản đó tạo. Một tiến trình có UID 0 bên trong container được ánh xạ về UID người dùng rootless trên host, còn các UID khác thường được ánh xạ vào subordinate ID range.

| Cơ chế | UID 0 trong container | Docker daemon | Phạm vi giảm quyền chính |
|---|---|---|---|
| Chỉ dùng `USER`/`--user` | Process không chạy UID 0 bên trong; mapping phụ thuộc cấu hình runtime | Thường chạy root trong cài đặt truyền thống | Danh tính của process trong container |
| Userns-remap | Ánh xạ sang subordinate UID trên host | Vẫn có thể chạy root | Danh tính và capability trong user namespace của container |
| Rootless runtime | Ánh xạ về UID của người dùng rootless và subordinate IDs | Chạy bằng tài khoản không đặc quyền | Cả daemon lẫn workload không cần daemon root |

Các cơ chế có thể kết hợp. Ví dụ, rootless runtime vẫn có thể chạy ứng dụng bằng UID không phải root bên trong container để giảm thêm quyền của process.

## 4. Subordinate UID/GID ranges

Linux dùng các dải subordinate UID/GID để ánh xạ nhiều ID bên trong namespace sang ID không đặc quyền trên host. Trên nhiều bản phân phối, thông tin được lưu trong:

```text
/etc/subuid
/etc/subgid
```

Ví dụ minh họa:

```text
dockremap:231072:65536
alice:100000:65536
```

Mỗi dòng có dạng `tên_tài_khoản:ID_bắt_đầu:số_lượng_ID`. Dòng `dockremap` có thể được dùng cho userns-remap của Docker; dòng `alice` có thể cấp subordinate IDs cho rootless runtime của người dùng `alice`.

Không được dùng cùng một subordinate range cho nhiều tài khoản hoặc dịch vụ không liên quan nếu chúng cần ranh giới mapping độc lập. Quản trị viên phải phân bổ dải không chồng lấn và bảo đảm `newuidmap`/`newgidmap` được cài, cấu hình đúng khi runtime cần chúng.

### 4.1. Kiểm tra subordinate ranges

```bash
grep '^alice:' /etc/subuid
grep '^alice:' /etc/subgid
```

Thay `alice` bằng tài khoản rootless thực tế. Nếu không có dòng phù hợp, quá trình thiết lập rootless có thể không tạo được mapping nhiều UID/GID hoặc báo lỗi. Việc bổ sung range thường cần quyền quản trị host.

### 4.2. Kiểm tra mapping của tiến trình

Trong container:

```bash
id
cat /proc/self/uid_map
cat /proc/self/gid_map
```

Trên host, có thể tìm PID của container rồi xem mapping của tiến trình:

```bash
docker inspect --format '{{.State.Pid}}' my-container
```

Sau khi lấy PID thực tế:

```bash
cat /proc/<PID>/uid_map
cat /proc/<PID>/gid_map
```

Đường dẫn `/proc/<PID>` phải thuộc host đang chạy Docker daemon tương ứng. Với Docker Desktop, Linux container chạy bên trong Linux VM; PID và procfs của VM không nhất thiết xuất hiện trong procfs của Windows/macOS host.

## 5. Bật userns-remap trong Docker Engine

Userns-remap phù hợp khi tổ chức muốn giữ Docker daemon rootful nhưng ánh xạ UID/GID của container sang dải subordinate IDs.

### 5.1. Cấu hình daemon

Trên Linux host, quản trị viên có thể cấu hình `/etc/docker/daemon.json`:

```json
{
  "userns-remap": "default"
}
```

Giá trị `default` yêu cầu Docker dùng tài khoản remap mặc định và subordinate ranges phù hợp, thường là tài khoản `dockremap`. Cũng có thể chỉ định một user/group đã được cấu hình subordinate IDs.

Nếu file `daemon.json` đã có cấu hình khác, cần hợp nhất thuộc tính mới vào JSON hiện tại thay vì ghi đè toàn bộ file. Sau khi thay đổi, khởi động lại Docker daemon theo quy trình quản trị của host.

### 5.2. Kiểm tra sau khi bật

```bash
docker info --format '{{json .SecurityOptions}}'
```

Kiểm tra output để tìm thông tin liên quan đến user namespace remapping. Có thể xác minh thêm bằng `uid_map`/`gid_map` của container.

### 5.3. Tác động đến dữ liệu và volume

Khi userns-remap được bật, UID/GID bên trong container được ánh xạ sang subordinate IDs trên host. Vì vậy:

- Bind mount có thể không truy cập được nếu owner/mode/ACL trên host không cho phép UID đã ánh xạ.
- File được tạo trong volume có thể hiển thị owner là subordinate UID trên host.
- Ứng dụng cần ghi vào host path phải được cấp quyền phù hợp theo mapping.
- Dữ liệu Docker hiện có có thể không được dùng trực tiếp theo cách cũ sau khi đổi cấu hình; cần lập kế hoạch backup, migrate và recreate.
- Một số container cần truy cập thiết bị hoặc đường dẫn host đặc biệt có thể không tương thích.

Không giải quyết lỗi permission bằng cách `chmod 777` toàn bộ thư mục. Hãy xác định UID/GID mapping, owner, group và ACL cần thiết rồi cấp quyền tối thiểu.

## 6. Rootless runtime hoạt động như thế nào?

Trong rootless mode, Docker daemon chạy dưới một tài khoản người dùng bình thường. Runtime tạo user namespace và các namespace cần thiết để quản lý container mà không cần daemon có UID 0 trong user namespace ban đầu của host.

Một mapping rootless minh họa có thể trông như sau khi tài khoản host có UID 1000 và subordinate range bắt đầu ở 100000:

```text
         0       1000          1
         1     100000      65536
```

Diễn giải:

- UID 0 trong container ánh xạ thành UID 1000 của người dùng chạy rootless daemon.
- UID 1 đến 65536 trong container ánh xạ vào subordinate range trên host.
- Các GID được ánh xạ tương tự nếu subordinate GID range được cấu hình.

Đây là ví dụ mapping phổ biến, không phải giá trị cố định. Hãy đọc `uid_map` và `gid_map` thực tế trên môi trường triển khai.

### 6.1. Thành phần thường gặp

Một triển khai Docker rootless có thể dùng:

- `dockerd-rootless.sh` để khởi chạy daemon trong user namespace.
- `newuidmap` và `newgidmap` để thiết lập UID/GID mapping nhiều dải.
- `RootlessKit` để hỗ trợ một số chức năng namespace và network.
- `slirp4netns` hoặc `pasta` làm backend mạng user-mode tùy cấu hình.
- `fuse-overlayfs` hoặc storage driver được kernel hỗ trợ cho filesystem image/container.
- systemd user service để quản lý daemon trong phiên người dùng.

Không phải mọi hệ thống đều dùng cùng một tổ hợp. Docker Engine, kernel, distribution và gói cài đặt quyết định backend có sẵn.

## 7. Thiết lập Docker rootless trên Linux

Rootless mode cần các điều kiện phù hợp trên host. Trước khi cài đặt, kiểm tra:

- Tài khoản chạy daemon không phải root.
- Kernel cho phép user namespaces không đặc quyền.
- Có subordinate UID/GID ranges trong `/etc/subuid` và `/etc/subgid`.
- Có công cụ `newuidmap` và `newgidmap` khi cấu hình yêu cầu.
- Đã cài thành phần hỗ trợ rootless của Docker Engine.
- Có backend network và storage phù hợp với kernel/distribution.

### 7.1. Chạy trình thiết lập

Trong môi trường Docker Engine có cài rootless extras, người dùng có thể chạy:

```bash
dockerd-rootless-setuptool.sh install
```

Trình thiết lập kiểm tra điều kiện và tạo cấu hình daemon rootless cho tài khoản hiện tại. Nếu thiếu subordinate ranges hoặc helper, cần xử lý theo thông báo và chính sách quản trị host.

### 7.2. Khởi động user service và chọn context

Trên hệ thống dùng systemd user service:

```bash
systemctl --user start docker
docker context use rootless
```

Nếu cần daemon tiếp tục chạy sau khi người dùng đăng xuất, quản trị viên có thể bật linger cho tài khoản theo chính sách hệ thống:

```bash
sudo loginctl enable-linger "$USER"
```

Không phải distribution nào cũng dùng systemd hoặc cùng đường dẫn socket. Hãy dùng thông tin endpoint mà trình thiết lập rootless cung cấp. Docker CLI thường dùng một context riêng để kết nối rootless daemon; cần xác nhận context trước khi chạy lệnh quản trị.

### 7.3. Xác nhận đang dùng rootless daemon

```bash
docker context ls
docker info
```

Trong `docker info`, kiểm tra `Security Options` có thông tin `rootless`. Có thể kiểm tra socket/context đang dùng để tránh vô tình thao tác trên rootful daemon.

Rootless daemon thường có socket dưới runtime directory của người dùng, ví dụ `/run/user/<UID>/docker.sock`. Đường dẫn thực tế tùy cấu hình và môi trường đăng nhập.

## 8. Ranh giới bảo mật của rootless runtime

Rootless mode giảm quyền của daemon và container đối với host. Nếu một tiến trình container bị khai thác, attacker không tự động nhận được quyền root của host chỉ vì tiến trình có UID 0 bên trong container.

Tuy nhiên, rootless không có nghĩa container hoàn toàn không thể tác động host. Daemon chạy bằng một tài khoản cụ thể nên có thể truy cập những file, socket, credential và tài nguyên mà tài khoản đó được phép truy cập. Nếu workload bị xâm nhập, attacker có thể hành động trong phạm vi quyền của tài khoản rootless và các quyền được cấp thêm.

Ví dụ, nếu người dùng chạy rootless có quyền đọc thư mục home chứa SSH key hoặc cloud credential, một container được mount thư mục đó có thể đọc dữ liệu. Rootless daemon không tự động ngăn việc cấp bind mount nhạy cảm.

Các nguyên tắc quan trọng:

- Không mount thư mục home, SSH agent, cloud credentials hoặc Docker socket vào container nếu không cần.
- Không cấp `--privileged` như một cách khắc phục lỗi quyền.
- Giới hạn capabilities và dùng `no-new-privileges` khi phù hợp.
- Giữ seccomp, AppArmor/SELinux và các cơ chế kernel khác được bật theo policy.
- Chạy ứng dụng bằng UID/GID không đặc quyền bên trong container khi có thể.
- Bảo vệ rootless Docker socket; quyền truy cập socket tương đương quyền điều khiển các container của người dùng đó.
- Cập nhật kernel, Docker Engine và các helper rootless.

## 9. Giới hạn về network, port và thiết bị

Rootless runtime không thể thực hiện mọi thao tác network như daemon rootful. Vì daemon không có quyền quản trị network namespace ban đầu của host, rootless networking thường dùng user-mode networking và port forwarding.

### 9.1. Publish port

Có thể publish cổng container ra host:

```bash
docker run -d \
  --name web \
  -p 8080:80 \
  nginx:alpine
```

RootlessKit hoặc backend tương ứng chuyển tiếp kết nối từ host port 8080 vào cổng 80 trong container. Cơ chế này khác với việc rootful Docker trực tiếp cấu hình host bridge/NAT.

Các cổng đặc quyền dưới 1024 thường bị hạn chế với người dùng không đặc quyền. Nếu ứng dụng cần public port 80 hoặc 443, có thể dùng reverse proxy chạy rootful ở phía trước, publish một cổng cao hơn hoặc cấu hình host theo chính sách cho phép bind unprivileged ports. Không nên mặc định rootless daemon có thể bind mọi host port.

### 9.2. Network driver và hiệu năng

Một số network driver hoặc tính năng nâng cao có thể không được hỗ trợ trong rootless mode, hoặc hoạt động khác do lớp user-mode networking. Overlay networking và các tính năng phụ thuộc thao tác kernel/host privilege cần kiểm tra theo phiên bản và nền tảng. Hiệu năng network có thể khác rootful mode vì có thêm lớp chuyển tiếp.

### 9.3. Thiết bị và kernel features

Truy cập thiết bị host, mount filesystem đặc biệt, thao tác kernel module hoặc dùng capability cần quyền ở user namespace ban đầu thường bị hạn chế. Rootless không phải lựa chọn phù hợp cho mọi workload cần thiết bị đặc biệt hoặc quyền quản trị host.

## 10. Cgroups và giới hạn tài nguyên trong rootless mode

Rootless daemon có thể áp dụng giới hạn CPU, memory và PIDs khi kernel dùng cgroup v2 và hệ thống quản lý cgroup hỗ trợ delegation phù hợp, thường thông qua systemd. Trên một số cấu hình cgroup v1 hoặc host không delegate controller cho user session, một số resource limits có thể không được hỗ trợ hoặc không được áp dụng.

Kiểm tra:

```bash
docker info --format 'CgroupVersion={{.CgroupVersion}} CgroupDriver={{.CgroupDriver}}'
```

Sau đó xác minh cấu hình của container:

```bash
docker run -d --name limited-app --memory=256m --cpus=1.0 alpine:3.21 sleep infinity
docker inspect limited-app --format 'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}}'
```

Giá trị trong `docker inspect` cho biết cấu hình Docker nhận được; cần kiểm tra cgroup files hoặc số liệu runtime để xác nhận kernel thực sự áp dụng. Không kết luận resource isolation đã hoạt động chỉ vì lệnh `docker run` không báo lỗi.

## 11. Storage, volume và quyền truy cập file

User namespace mapping ảnh hưởng đến quyền file trên host. Khi container ghi vào bind mount, UID/GID bên trong có thể được ánh xạ thành subordinate UID/GID hoặc UID của người dùng rootless trên host.

Ví dụ container ghi file với UID 0 bên trong có thể tạo file trên host thuộc UID 1000 (rootless owner) hoặc subordinate UID theo mapping. Người dùng host khác có thể không đọc được file nếu DAC permission không cho phép.

Các điểm cần kiểm tra:

- UID/GID trong container qua `id`.
- UID/GID mapping qua `uid_map` và `gid_map`.
- Owner và mode của thư mục host qua `stat` hoặc `ls -ln`.
- User mà ứng dụng chạy bên trong container.
- Driver storage và cách Docker Desktop chia sẻ file nếu chạy trên Windows/macOS.

Không dùng `chmod 777` để xử lý mọi vấn đề. Tốt hơn là thiết kế thư mục host với group/ACL phù hợp, chọn UID/GID ứng dụng ổn định và chỉ mount đúng đường dẫn cần thiết.

Named volume trong rootless mode thường nằm dưới vùng dữ liệu do người dùng rootless quản lý. Không chỉnh sửa trực tiếp các thư mục nội bộ của Docker nếu không có quy trình rõ ràng; dùng volume backup/restore và Docker CLI để quản lý dữ liệu.

## 12. So sánh userns-remap và rootless runtime

| Tiêu chí | Userns-remap | Rootless runtime |
|---|---|---|
| Docker daemon | Rootful, thường chạy dưới UID 0 của host | Chạy dưới tài khoản người dùng thường |
| UID 0 trong container | Ánh xạ vào subordinate UID range | Ánh xạ về UID người dùng rootless; các ID khác dùng subordinate range |
| Giảm quyền daemon | Không | Có |
| Giảm quyền process container | Có qua user namespace mapping | Có qua user namespace mapping |
| Cài đặt | Cấu hình daemon và subordinate ranges | Cần rootless setup, helper và user service/context |
| Bind mount | Cần chú ý UID/GID remapping | Cần chú ý quyền của tài khoản rootless và mapping |
| Network | Có thể dùng network stack rootful thông thường | Thường dùng user-mode networking/port forwarding |
| Cgroups | Daemon rootful có thể quản lý controller theo host | Resource limits phụ thuộc cgroup delegation, thường cần cgroup v2/systemd |
| Thiết bị/host integration | Có thể hỗ trợ rộng hơn nhưng cần cấu hình an toàn | Một số thao tác đặc quyền bị hạn chế |
| Trường hợp phù hợp | Muốn giảm quyền container trong môi trường daemon rootful | Muốn daemon và workload không cần quyền root host |

Không có lựa chọn nào loại bỏ nhu cầu cấu hình security khác. Cần xét yêu cầu network, storage, thiết bị, resource control và mô hình quản trị host.

## 13. Kết hợp rootless với giảm quyền ứng dụng

Rootless daemon giảm quyền của runtime trên host; ứng dụng vẫn nên chạy bằng UID/GID riêng bên trong container.

Ví dụ Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --chown=10001:10001 app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Chạy image bằng rootless Docker context:

```bash
docker context use rootless
docker run -d \
  --name orders-api \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  -p 8080:8080 \
  example/orders-api:1.0
```

Ví dụ này kết hợp nhiều lớp giảm quyền: daemon rootless, process UID 10001, filesystem root read-only, tmpfs cho `/tmp`, loại bỏ capabilities và ngăn nâng quyền qua executable có setuid. Các tùy chọn cần được kiểm thử với ứng dụng vì một số runtime hoặc thư viện có thể cần ghi vào thư mục khác hoặc cần capability cụ thể.

## 14. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Rootless setup báo thiếu subordinate IDs | Không có hoặc range trong `/etc/subuid`, `/etc/subgid` không hợp lệ | Yêu cầu quản trị viên cấp dải không chồng lấn; kiểm tra `newuidmap`/`newgidmap` |
| `newuidmap` hoặc `newgidmap` thất bại | Helper thiếu, quyền/setuid không đúng hoặc mapping vượt range được cấp | Kiểm tra gói helper và cấu hình subordinate ranges theo distribution |
| Docker CLI kết nối nhầm daemon | Đang dùng context rootful thay vì rootless | Kiểm tra `docker context ls` và chọn context rootless |
| Không bind được cổng 80/443 | Người dùng rootless không có quyền bind privileged port | Dùng cổng cao hơn/reverse proxy hoặc cấu hình host theo policy |
| Container không truy cập được bind mount | UID/GID mapping không khớp owner/mode/ACL host | Đọc `uid_map`, `gid_map`, kiểm tra `stat` và cấp quyền tối thiểu |
| `--memory` hoặc `--cpus` không được áp dụng | Cgroup v1 hoặc thiếu cgroup delegation | Kiểm tra cgroup version/driver, systemd user delegation và cgroup files |
| Network chậm hoặc driver không hỗ trợ | Rootless user-mode networking có giới hạn | Kiểm tra backend RootlessKit/slirp4netns/pasta và yêu cầu driver |
| Không truy cập được thiết bị host | Thiếu quyền ở user namespace ban đầu hoặc thiết bị không được hỗ trợ | Đánh giá lại yêu cầu; dùng runtime/host integration phù hợp và giới hạn quyền |
| File trong volume có owner là UID lớn trên host | UID/GID subordinate mapping | Đối chiếu `uid_map`/`gid_map`; không tự ý chown dữ liệu toàn volume |
| Container rootless vẫn đọc được file nhạy cảm của user | Tài khoản rootless có quyền đọc file hoặc mount được cấp quá rộng | Thu hẹp bind mount, bảo vệ credential và chạy daemon bằng tài khoản chuyên biệt |

## 15. Thực hành: quan sát UID mapping

Thực hiện trên Linux lab có rootless Docker được cấu hình. Không thay đổi subordinate ranges trên host production khi chưa có kế hoạch và quyền quản trị.

### 15.1. Xác nhận context và daemon

```bash
docker context ls
docker info
```

Chọn context rootless và xác nhận `Security Options` thể hiện rootless.

### 15.2. Chạy container kiểm tra UID/GID

```bash
docker run --rm alpine:3.21 sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
```

Ghi lại UID/GID bên trong container và ba cột của từng mapping. So sánh với UID của người dùng rootless và subordinate ranges được cấp trên host.

### 15.3. So sánh process root và process không đặc quyền

Chạy container mặc định:

```bash
docker run --rm alpine:3.21 id
```

Chạy container bằng UID không đặc quyền:

```bash
docker run --rm --user 10001:10001 alpine:3.21 id
```

Hai lệnh có thể cho thấy UID bên trong khác nhau. Dù UID 0 trong lệnh đầu ánh xạ sang UID không đặc quyền trên host trong rootless mode, chạy ứng dụng bằng UID 10001 vẫn giảm quyền của ứng dụng bên trong container.

### 15.4. Quan sát quyền bind mount

Tạo thư mục lab do tài khoản hiện tại sở hữu, mount vào container và thử ghi:

```bash
mkdir -p "$HOME/rootless-lab"
docker run --rm \
  --mount type=bind,src="$HOME/rootless-lab",dst=/data \
  alpine:3.21 sh -c 'id; touch /data/from-container.txt'
ls -ln "$HOME/rootless-lab"
```

Quan sát owner numeric của file trên host và đối chiếu với UID mapping. Kết quả phụ thuộc rootless mapping và process UID bên trong container.

### 15.5. Dọn dẹp

```bash
rm -rf "$HOME/rootless-lab"
```

Chỉ xóa đúng thư mục lab đã tạo. Không xóa thư mục dữ liệu rootless Docker hoặc subordinate ID ranges để dọn bài thực hành.

## 16. Nguyên tắc triển khai an toàn

- Phân biệt process user, userns-remap và rootless daemon; mỗi cơ chế giảm quyền ở lớp khác nhau.
- Dùng subordinate UID/GID ranges riêng, không chồng lấn giữa các tài khoản hoặc runtime.
- Kiểm tra `uid_map` và `gid_map` thay vì đoán danh tính host từ tên `root` trong container.
- Cân nhắc rootless mode cho workload không cần quyền quản trị host.
- Giữ quyền truy cập Docker socket ở phạm vi tối thiểu; socket cho phép điều khiển daemon tương ứng.
- Chỉ mount thư mục host cần thiết và kiểm soát owner, group, ACL.
- Không cấp `--privileged` hoặc thiết bị host nếu chưa có yêu cầu và đánh giá bảo mật.
- Dùng capabilities tối thiểu, seccomp, AppArmor/SELinux và `no-new-privileges` theo nhu cầu.
- Kiểm tra network, port, storage driver và cgroup delegation trước khi chọn rootless cho production.
- Theo dõi resource limits từ cgroup thực tế, không chỉ dựa vào cấu hình CLI.
- Cập nhật kernel, Docker Engine, RootlessKit và các helper liên quan.

## 17. Kết luận

User namespace cho phép UID/GID bên trong container ánh xạ sang danh tính khác trên host. Userns-remap giảm quyền của process container bằng subordinate IDs trong khi Docker daemon vẫn có thể chạy root. Rootless runtime đưa cả daemon và container vào mô hình không cần daemon root, thường dựa trên user namespace, subordinate ID ranges và các helper cho network/storage.

Rootless không loại bỏ mọi rủi ro: daemon vẫn có quyền của tài khoản sở hữu nó, bind mount có thể mở dữ liệu của tài khoản đó và một số tính năng network, device hoặc cgroup phụ thuộc kernel/host. Kết hợp user namespace với process UID không đặc quyền, capabilities tối thiểu, seccomp/LSM, mount có kiểm soát và kiểm tra cgroup giúp giảm phạm vi tác động khi container bị xâm nhập.
