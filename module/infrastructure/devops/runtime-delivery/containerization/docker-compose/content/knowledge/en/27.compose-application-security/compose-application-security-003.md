# Giảm capabilities và tránh `privileged` nếu không có lý do cụ thể

## Mục tiêu và bối cảnh

Trong chương **Bảo mật ứng dụng Compose** thuộc module **DEVOPS_DOCKER_COMPOSE**, chúng ta đã quen với việc khai báo các service, network, volume, biến môi trường, secrets và healthcheck để dựng stack phát triển/kiểm thử có thể tái tạo. Nhưng một stack chạy đúng chức năng vẫn có thể có **quyền vượt xa nhu cầu thực tế**.

Ví dụ, khi container không ghi được file hoặc không truy cập được thiết bị, một cách sửa rất nguy hiểm là bật:

~~~yaml
services:
  api:
    image: example/api:1.0
    privileged: true
~~~

Đây là **ví dụ không nên sử dụng như phương án khắc phục mặc định**. Trên Docker Engine Linux, chế độ privileged mở rộng đáng kể quyền của container: cấp toàn bộ Linux capabilities và mở quyền tới thiết bị, đồng thời nới những cơ chế cô lập bảo mật theo runtime/nền tảng. Một tiến trình trong container bị khai thác vì lỗi ứng dụng sẽ có khả năng gây hại lớn hơn nhiều so với một container có quyền tối thiểu.

Tính năng **Linux capabilities** cho phép tách những đặc quyền vốn được gom dưới tài khoản root thành các đơn vị nhỏ hơn, như `NET_BIND_SERVICE` (bind cổng đặc quyền), `CHOWN` (đổi ownership), `NET_ADMIN` (thao tác mạng) hoặc `SYS_ADMIN` (nhóm thao tác quản trị rất rộng). Compose hỗ trợ:

- `cap_drop`: bỏ những capability không cần.
- `cap_add`: cấp thêm **đúng** capability đã xác định cần thiết.
- `privileged`: bật quyền rất rộng; **không thay thế** phân tích nhu cầu capability.

Bài học này giúp bạn thực hành nguyên tắc **least privilege**: bắt đầu bằng quyền thấp, đo và xác định tác vụ thật sự không chạy được, chỉ cấp đúng quyền cần thiết, rồi kiểm tra hành vi và cấu hình runtime.

Sau bài học, bạn có thể:

1. Phân biệt Linux UID/GID, capabilities, `privileged`, thiết bị host và Docker socket.
2. Giải thích tại sao `privileged: true` không phải giải pháp chung cho lỗi `Permission denied`.
3. Cấu hình `cap_drop: [ALL]` cho service có thể chạy mà không cần đặc quyền kernel.
4. Xác định khi nào `cap_add` hợp lý và vì sao `SYS_ADMIN`, `NET_ADMIN`, `SYS_PTRACE` cần được xem xét nghiêm ngặt.
5. Kết hợp `user` không phải root, `security_opt: [no-new-privileges:true]`, `read_only`, `tmpfs`, phân quyền mounts và giới hạn tài nguyên.
6. Kiểm tra `CapEff`, `CapBnd`, `NoNewPrivs`, `Seccomp` và cấu hình Docker Engine thực tế.
7. Thực hành stack **web + checker** dùng Python chuẩn, chạy không root, không capabilities, vẫn phục vụ HTTP và healthcheck.
8. Điều tra những lỗi khi giảm quyền mà **không** bật privileged hoặc chmod 777 để chữa cháy.
9. Kiểm tra rủi ro từ các file Compose override, profiles, `devices`, `network_mode: host`, bind mount và quyền quản trị Docker.
10. Thiết lập checklist và quy trình review bảo mật cho dev, CI và triển khai.

**Thông điệp chính:** Hạn chế quyền **theo service và theo chức năng**, không áp một giá trị đặc quyền rộng lên cả ứng dụng. Cần kiểm thử cấu hình và hành vi thực tế trên Docker Engine mục tiêu, vì chi tiết enforcement phụ thuộc Linux kernel, runtime, rootless mode và nền tảng.

## 1. Bắt đầu bằng mô hình đe dọa: nếu API bị khai thác thì sao?

Giả sử Compose có ba service:

~~~mermaid
flowchart LR
    U["Người dùng HTTP"] --> G["gateway / reverse proxy"]
    G --> A["api / Python hoặc Node"]
    A --> D["db / PostgreSQL"]
    A --> C["cache / Redis"]
    A --> S["secret chỉ cấp cho API"]
~~~

Một lỗi xử lý request trong API có thể dẫn đến người ngoài thực thi code với **quyền của tiến trình API**. Những điều quan trọng không chỉ là code có lỗi hay không, mà là:

- Tiến trình chạy bằng **UID/GID** nào?
- Nó có những **capabilities** gì?
- Có quyền xem/ghi **file system** hoặc mounted volume nào?
- Có truy cập được **Docker Engine socket**, thiết bị host, process namespace, network namespace host hay không?
- Chính sách **seccomp**, AppArmor/SELinux hoặc các lớp tương đương còn đang áp dụng không?
- API có đọc được secret của service khác hoặc kết nối được DB với quyền cao không?

| Sai sót | Hệ quả tiềm tàng nếu service bị xâm nhập |
| --- | --- |
| `privileged: true` | Mở rộng rất mạnh các thao tác được phép, thiết bị và mức cô lập tùy runtime |
| `cap_add: [SYS_ADMIN]` không có lý do | Thêm một capability có phạm vi quản trị kernel rất rộng |
| Mount `/var/run/docker.sock` | Tiến trình có thể giao tiếp Docker daemon với quyền của socket/daemon, thường tương đương quyền rất cao trên host |
| Bind mount `/:/host` có quyền ghi | Container có thể truy cập/sửa nhiều dữ liệu host ngoài phạm vi ứng dụng |
| App chạy root, filesystem writable | Mở rộng rủi ro thao tác file và thay đổi trong container/mount |
| Cấp mọi secrets cho mọi service | Một service bị khai thác có thể đọc credential không cần cho công việc của nó |
| `network_mode: host` hoặc `pid: host` | Mở rộng chia sẻ namespace; không phải cơ chế cần thiết cho API thông thường |

**Giảm capabilities là một lớp phòng thủ**, không phải phép màu biến container bị khai thác thành vô hại. Nó không khắc phục SQL injection, SSRF, việc cấp secret sai, bind mount dữ liệu nhạy cảm hay cấu hình DB user quyền quá cao.

## 2. UID root và Linux capabilities là hai khái niệm khác nhau

### 2.1. Root trong container không mặc nhiên có mọi đặc quyền host

Trong container Linux, tiến trình có thể chạy dưới UID 0. Nhưng Docker Engine mặc định chỉ cấp **một tập capabilities giới hạn**, không phải toàn bộ quyền kernel.

Ví dụ một service chạy bằng root có thể **không** có `SYS_ADMIN` và không được phép mount filesystem bên trong container. Đây là chủ đích của sandbox.

Ngược lại, một container chạy non-root vẫn có thể nguy hiểm nếu được cấp quyền đọc secret nhạy cảm, truy cập Docker socket hoặc sử dụng thiết bị/mount rộng. Không đánh giá bảo mật chỉ bằng `id -u`.

### 2.2. Capability là một nhóm quyền kernel cụ thể

Một số capability đáng chú ý:

| Capability | Quyền điển hình | Cần cho API HTTP thông thường? |
| --- | --- | --- |
| `NET_BIND_SERVICE` | Bind TCP/UDP port đặc quyền dưới ngưỡng của kernel | Thường **không**, nếu app nghe port 8080; cần xem sysctl thực tế khi bind port thấp |
| `NET_RAW` | Tạo raw/packet sockets | **Không** cho HTTP/TCP client/server thông thường |
| `CHOWN` | Đổi owner file vượt quyền thường | Thường **không** ở runtime app nếu ownership được chuẩn bị trước |
| `DAC_OVERRIDE` | Bỏ qua một số kiểm tra quyền truy cập file | **Không**; nên sửa UID/GID và mount permissions |
| `SETUID` / `SETGID` | Thay đổi danh tính tiến trình theo khả năng đặc quyền | Không cần cho ứng dụng giữ một UID cố định |
| `KILL` | Gửi signal vượt kiểm tra UID thông thường | Không cần để xử lý request HTTP |
| `NET_ADMIN` | Thao tác cấu hình network interface/routing | **Không**; chỉ cân nhắc cho phần mềm quản trị mạng đặc thù |
| `SYS_PTRACE` | Theo dõi/điều tra process vượt giới hạn mặc định | Không cho app thông thường; chỉ có thể cần trong debug được kiểm soát |
| `SYS_ADMIN` | Nhiều tác vụ quản trị hệ thống/kernel | **Không**; phạm vi rất rộng, không phải “quyền ghi file” |
| `SYS_MODULE` | Nạp/gỡ kernel module | **Không** |
| `MKNOD` | Tạo device special file theo điều kiện | **Không** cho HTTP API |
| `BPF` / `PERFMON` | Một số hoạt động quan sát/kernel nâng cao | Không cho API thông thường; cần phân tích riêng nếu tool observability dùng |

Danh sách trên chỉ tóm tắt, **không phải danh sách mọi Linux capabilities**. Chi tiết quyền còn tùy kernel, namespace, chính sách seccomp/LSM và cách process thực thi.

### 2.3. Nhiều tập capabilities cùng tồn tại

Trên Linux, bạn có thể thấy trong `/proc/<pid>/status`:

~~~text
CapInh: 0000000000000000
CapPrm: 0000000000000000
CapEff: 0000000000000000
CapBnd: 0000000000000000
CapAmb: 0000000000000000
~~~

Ý nghĩa ở mức khái quát:

- **CapEff:** tập capability mà process đang có thể sử dụng hiệu lực.
- **CapPrm:** tập capability được phép bật thành effective theo cơ chế kernel.
- **CapBnd:** tập giới hạn trần cho capability process có thể nhận qua `execve`.
- **CapInh**, **CapAmb:** liên quan tới khả năng kế thừa và capabilities ambient khi chạy chương trình khác.

**Không kiểm tra một mình `CapEff` rồi kết luận mọi con đường nâng quyền đã bị chặn.** Hãy xem `CapBnd`, `NoNewPrivs`, UID/GID và cấu hình container. Các giá trị thực tế có thể khác nhau theo runtime.

## 3. `privileged: true`: vì sao phải tránh làm mặc định?

Trong Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    privileged: true   # KHÔNG NÊN: không có nhu cầu đặc quyền cụ thể
~~~

Theo Docker Engine documentation, trên Linux, chế độ privileged thường:

1. Cấp **toàn bộ Linux capabilities** cho container.
2. Mở quyền truy cập **các thiết bị** mà container bình thường không được dùng.
3. Nới những giới hạn sandbox/LSM như AppArmor hoặc SELinux tùy môi trường.
4. Mở rộng hậu quả khi tiến trình bên trong container bị chiếm quyền.

Chi tiết có thể thay đổi theo Docker Engine, rootless, user namespaces và hệ điều hành. Trên Docker Desktop, Linux containers chạy trong một VM; **không suy rằng đường biên VM giống với host Linux cài Docker Engine trực tiếp**. Dù vậy, privileged vẫn là lựa chọn rủi ro cao so với nhu cầu HTTP API.

**Đừng chữa những lỗi này bằng privileged:**

- App không ghi được vào named volume.
- Nginx không bind được port 80.
- Healthcheck thiếu `curl`.
- Container không truy cập được service name của Redis.
- Python không ghi được `/tmp` dưới `read_only: true`.
- Database chưa healthy hoặc sai mật khẩu.
- Image thiếu binary hoặc thiếu package.
- Tên file trên host có quyền đọc/ghi sai.

Đó thường là vấn đề **ownership, port, filesystem, network, image hoặc dependency**, không phải bằng chứng cần tất cả capabilities.

### Có trường hợp nào cần quyền đặc biệt?

Có. Ví dụ collector kernel, phần mềm quản trị thiết bị cụ thể, chương trình mạng chuyên dụng hoặc một công cụ debug trong môi trường biệt lập có thể cần quyền cao hơn. Nhưng thứ tự đánh giá nên là:

1. Tác vụ **chính xác** đang thất bại là gì? Lệnh/system call nào? Có thể đổi thiết kế để không cần đặc quyền không?
2. Cần **capability cụ thể**, **thiết bị cụ thể**, hay **một quyền trên file mount**?
3. Có thể chuyển công đoạn đặc quyền sang **setup/build/one-off job** thay vì giữ quyền đó trong service chạy nhận traffic?
4. Có thể dùng `devices:` theo từng thiết bị thay vì tất cả thiết bị?
5. Nếu không thể tránh privileged, có tài liệu phê duyệt, cô lập host, giới hạn nguồn image, giám sát và kế hoạch loại bỏ không?

**`cap_add: [SYS_ADMIN]` không tự là “bản thay privileged an toàn”**: `SYS_ADMIN` vẫn rất mạnh. Quyền mới phải thật sự hẹp và được xác minh.

## 4. `cap_drop`: giảm quyền mặc định theo service

### 4.1. Cách ít gây tác động nhất: bỏ những capability đã xác định không cần

Ví dụ:

~~~yaml
services:
  api:
    image: example/api:1.0
    cap_drop:
      - NET_RAW
      - MKNOD
~~~

Cấu hình yêu cầu runtime loại hai capability khỏi tập của container. Nó **không** loại tất cả capability còn lại.

Cách làm này hữu ích khi một image legacy cần một số capability mặc định trong giai đoạn startup và bạn đang giảm dần, nhưng không phải lựa chọn có mức hạn chế mạnh nhất.

### 4.2. Cách rõ ràng cho service đơn giản: bỏ toàn bộ

Với HTTP API bình thường nghe cổng 8080:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    user: "10001:10001"
    cap_drop:
      - ALL
    privileged: false
~~~

`ALL` yêu cầu bỏ toàn bộ Linux capabilities khỏi giới hạn được Docker cấu hình. Khi app không dùng syscall đặc quyền, đây là cấu hình dễ audit.

Không phải mọi image đều chạy được với `cap_drop: [ALL]` ngay lập tức:

- Entrypoint có thể đang chạy root để `chown` thư mục dữ liệu.
- Image có thể gọi `su`/ `gosu`/ `su-exec` để đổi UID và cần khả năng liên quan.
- Process có thể yêu cầu bind port thấp trong môi trường kernel coi đó là privileged port.
- Công cụ network/observability có thể cần một capability cụ thể.
- Service database có thể phụ thuộc ownership của named volume trong lần init đầu.
- Một số ứng dụng cố dùng `ping` raw socket hoặc tạo thiết bị.

**Chỉ cấp lại sau khi tìm đúng nguyên nhân.** Không hạ mục tiêu bảo mật bằng cách thêm `privileged: true`.

### 4.3. `cap_add`: chỉ thêm đúng quyền có căn cứ

Ví dụ tình huống **có lý do đặc thù** phải cho tiến trình trong container bind cổng privileged:

~~~yaml
services:
  legacy-listener:
    image: example/legacy-listener:1.0
    cap_drop:
      - ALL
    cap_add:
      - NET_BIND_SERVICE
~~~

Đây là **đoạn cấu hình minh họa, không phải image lab chạy sẵn**. `NET_BIND_SERVICE` chỉ liên quan đến quy tắc privileged ports của kernel và quyền hiệu lực thực tế của process. Trên nhiều Docker Linux network namespaces, `net.ipv4.ip_unprivileged_port_start` có thể được cấu hình để **cho phép bind port thấp ngay cả khi không có capability này**. Vì vậy **không dùng việc bind được port 80 làm phép chứng minh duy nhất** rằng capability đã được cấp/đang cần.

Tốt hơn cho một HTTP API phổ thông:

~~~yaml
services:
  api:
    image: example/api:1.0
    # Process bên trong container chỉ nghe port 8080.
    cap_drop: [ALL]
    ports:
      - "127.0.0.1:8088:8080"
~~~

Docker Engine publish host port 8088 rồi chuyển traffic vào container port 8080; **process API không cần bind port 80**. Với hệ thống có ingress/reverse proxy, API thường không cần publish host port nào.

### 4.4. Bổ sung capability không thay thế mọi kiểm tra khác

Ngay cả khi `cap_add: [NET_ADMIN]`, một thao tác vẫn có thể bị chặn bởi:

- Seccomp syscall policy.
- AppArmor/SELinux.
- User namespace và runtime/rootless restrictions.
- Device cgroup và quyền truy cập thiết bị.
- Filesystem permission, mounts read-only.
- Thiếu binary hoặc tính năng kernel.

**Không tự chuyển sang privileged** khi một capability chưa đủ. Hãy xác định **còn thiếu điều kiện nào** và xem liệu chức năng đó có phù hợp chạy trong service ứng dụng hay không.

## 5. Một lớp bảo vệ không đủ: kết hợp nhiều cơ chế

Một baseline đáng thử cho **service HTTP stateless**:

~~~yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    privileged: false
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp:mode=1777
    pids_limit: 64
~~~

Không coi đây là snippet có thể áp cho mọi image mà không kiểm thử. Mỗi phần giải quyết vấn đề khác nhau:

| Trường | Mục đích | Không bảo đảm điều gì? |
| --- | --- | --- |
| `user: "10001:10001"` | Không chạy process chính bằng UID root | Không tự giảm mọi quyền nếu vẫn mount secret/socket nhạy cảm |
| `cap_drop: [ALL]` | Hạn chế các thao tác kernel qua Linux capabilities | Không chặn việc đọc file mà UID vẫn có quyền truy cập |
| `privileged: false` | Không yêu cầu chế độ privileged | Không bảo đảm image an toàn hoặc không có cap mặc định |
| `no-new-privileges:true` | Ngăn tiến trình thu được đặc quyền cao hơn qua `execve` theo cơ chế Linux | Không thu hồi đặc quyền **đã có** trước đó |
| `read_only: true` | Làm root filesystem của container read-only | Không làm **mọi mount** trở thành read-only; volume có thể vẫn ghi được |
| `tmpfs: /tmp` | Cung cấp vùng ghi tạm trong RAM cho nhu cầu rõ ràng | Không bền vững; tiêu thụ RAM và cần giới hạn/kiểm thử |
| `pids_limit: 64` | Hạn chế lượng process/task theo khả năng runtime | Không giới hạn CPU/RAM tự thân |
| `healthcheck` | Ghi nhận trạng thái phục vụ | Không kiểm toán capability hay ngăn khai thác |
| `secrets:` per-service | Chỉ mount secret ở service được cấp | Không bảo vệ secret nếu chính service đó bị chiếm quyền |

**Lưu ý đặc biệt:** Khi service cần ghi file, hãy cấp **một mount cụ thể** với quyền đúng, thay vì tắt `read_only` cho toàn rootfs. Nhưng mount này phải được bảo vệ: `read_only: true` không tự làm volume mounted tại `/data` thành read-only.

## 6. `no-new-privileges`, seccomp và Linux Security Modules

### 6.1. `no-new-privileges` không phải thứ thay thế `cap_drop`

Compose chấp nhận các cách viết như:

~~~yaml
security_opt:
  - no-new-privileges:true
~~~

Theo Compose Specification, có thể dùng `no-new-privileges`, `no-new-privileges=true` hoặc `no-new-privileges:true` tùy cú pháp được hỗ trợ.

Khi cơ chế Linux này hoạt động, một tiến trình không thể có **quyền mới cao hơn** qua thực thi một binary setuid hoặc file capabilities. Nhưng:

- Nó không loại capability mà process **đang có**.
- Nó không ngăn truy cập file nếu UID/GID và mounts vẫn cho phép.
- Nó không tự bật seccomp, không tự cấp user namespace và không tự mã hóa secret.
- Nó không làm container privileged trở thành an toàn.

Vì vậy, trong lab dùng **cả** `cap_drop: [ALL]`, non-root và `no-new-privileges`.

### 6.2. Seccomp bảo vệ ở mức syscall

Docker Engine Linux thường áp dụng một **seccomp profile mặc định** để từ chối nhiều syscall nguy hiểm hoặc không cần cho container thông thường. Đây là lớp khác với Linux capabilities. Giữ profile mặc định là khởi đầu phù hợp cho đa số ứng dụng.

**Anti-pattern cần tránh:**

~~~yaml
services:
  api:
    image: example/api:1.0
    security_opt:
      - seccomp:unconfined  # KHÔNG NÊN dùng để chữa lỗi chung
~~~

Cách làm này bỏ lớp lọc seccomp; nếu app lỗi sau khi giảm capability, phải tìm **syscall/giới hạn chính xác**, không tắt bộ lọc trên mọi syscall.

AppArmor/SELinux, khi có trên host/runtime, cũng là lớp bảo vệ khác. **Capabilities không thay thế seccomp hoặc LSM**, và khả năng thực thi của các lớp này thay đổi theo nền tảng.

### 6.3. Kiểm tra nhưng không kết luận quá mức

Trong `/proc/1/status` của Linux process:

~~~text
NoNewPrivs: 1
Seccomp: 2
~~~

Trong môi trường Linux có hỗ trợ, `NoNewPrivs: 1` cho biết no-new-privileges đang bật, còn `Seccomp: 2` thường thể hiện seccomp filter mode. **Những con số này không nói toàn bộ chính sách**, không chứng minh syscall cụ thể bị chặn hay profile có được kiểm toán đầy đủ.

Nếu Docker Engine là Windows containers, những trường Linux-specific như `CapEff` không áp dụng theo cùng cách. Lab này chỉ dành cho **Linux containers**.

## 7. `Permission denied`: điều tra trước khi thêm quyền

Một lỗi `Permission denied` có thể phát sinh từ nhiều lớp.

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý an toàn hơn privileged |
| --- | --- | --- |
| App không tạo được `/var/log/app.log` | Rootfs đã read-only | Ghi stdout/stderr, hoặc mount một đường dẫn log có quyền phù hợp |
| App không ghi được `/tmp` | Không có writable temp | Cấp `tmpfs: /tmp` với quyền/giới hạn phù hợp |
| App không ghi được `/data` | Volume thuộc UID/GID khác | Điều chỉnh ownership **có kiểm soát** trong build/init job hoặc service user đúng |
| Nginx bind port 80 bị chặn | Kernel privileged port policy, UID hoặc cấu hình runtime | Nghe 8080 trong container, publish host port qua Engine; chỉ cân nhắc `NET_BIND_SERVICE` nếu thật cần |
| Không đổi owner file được | Thiếu `CHOWN` hoặc không phải owner | Chuẩn bị đúng quyền trước khi khởi động; tránh runtime chown toàn bộ dữ liệu |
| Không tạo network interface | Thiếu `NET_ADMIN` hoặc syscall/namespace restriction | Chỉ công cụ network chuyên dụng mới cần xem xét; API thường không cần tự cấu hình interface |
| `mount` bị từ chối | Thiếu quyền kernel, seccomp, device, mount namespace | Mount bằng `volumes:` do Docker Engine thiết lập trước; app thường không tự mount |
| Không dùng được device | Chưa cấp thiết bị, device cgroup, quyền file | Cấp thiết bị cụ thể khi được phê duyệt; không bật toàn bộ `privileged` |
| `ping` lỗi | ICMP socket policy/capability hoặc thiếu binary | Kiểm tra dịch vụ bằng TCP/HTTP đúng mục tiêu, không cấp `NET_RAW` chỉ để probe |
| `psql` kết nối DB bị từ chối | Sai host/network, DB user/password hoặc PG_HBA | Kiểm tra service DNS, healthcheck, secret và DB grants |
| `curl: not found` | Image thiếu client | Dùng tool có trong image, không phải lỗi Linux permissions |
| `Operation not permitted` khi trace process | `ptrace`, seccomp/LSM hoặc PID namespace | Debug trong môi trường riêng, không cấp `SYS_PTRACE` thường trực cho API |

**Quy trình:** đọc lỗi thật → tìm system call/đường dẫn/UID liên quan → xem `CapEff`/mounts/seccomp → thử thay đổi nhỏ nhất ở môi trường test → xác nhận lại health, data integrity và quyền runtime.

## 8. Lab: hai service Python không cần capabilities vẫn hoạt động

Lab dùng một Compose file, không yêu cầu build image, không cần PostgreSQL, không có mật khẩu và **không thực hiện bất cứ thao tác quản trị kernel nào**. Đây là cách kiểm chứng rằng một HTTP API phổ thông vẫn có thể chạy khi bỏ toàn bộ capabilities.

Các service:

- **`web`**: HTTP server Python nghe `8080`, chạy UID/GID 10001, `cap_drop: [ALL]`, rootfs read-only, no-new-privileges, `/tmp` tmpfs, healthcheck. Chỉ publish host loopback `127.0.0.1:18331`.
- **`checker`**: Python one-off HTTP client ở profile `tools`, chỉ kết nối `web` qua tên service và chạy không root, không capabilities.
- **`lab_net`**: network Compose cho hai service giao tiếp. Không mount Docker socket, không dùng `privileged`, không chia sẻ secret hoặc volume nghiệp vụ.

**Yêu cầu:** Docker Engine/Desktop sử dụng Linux containers, Docker Compose V2, quyền pull `python:3.12-alpine`; host port TCP **18331** còn trống. Lab dành cho Docker host đã được cho phép thực hành. Không chạy trên host đang phục vụ ứng dụng quan trọng nếu chưa xác định quyền và project name.

### Bước 1: Tạo thư mục riêng

~~~text
least-capability-lab/
└── compose.yaml
~~~

Chỉ tạo file `compose.yaml` theo nội dung bên dưới. Không dùng image hoặc script lạ cần quyền host. Không cấp container quyền truy cập `/var/run/docker.sock`.

### Bước 2: Viết Compose file

~~~yaml
name: least-capability-lab

services:
  web:
    image: python:3.12-alpine
    user: "10001:10001"
    privileged: false
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp:mode=1777
    pids_limit: 64
    environment:
      PYTHONDONTWRITEBYTECODE: "1"
    command:
      - python
      - -u
      - -c
      - |
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                # Lab không ghi header, cookie hoặc body request.
                pass

            def do_GET(self):
                if self.path == "/healthz":
                    status, body = 200, b"ok"
                elif self.path == "/":
                    status, body = 200, b"web-ready"
                else:
                    status, body = 404, b"not-found"

                self.send_response(status)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        print("web: listening on 8080", flush=True)
        ThreadingHTTPServer(
            ("0.0.0.0", 8080), Handler
        ).serve_forever()
    ports:
      - "127.0.0.1:18331:8080"
    networks:
      - lab_net
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          from urllib.request import urlopen
          with urlopen(
              "http://127.0.0.1:8080/healthz", timeout=2
          ) as result:
              assert result.status == 200
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 10s

  checker:
    image: python:3.12-alpine
    profiles: [tools]
    user: "10001:10001"
    privileged: false
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    environment:
      PYTHONDONTWRITEBYTECODE: "1"
    command:
      - python
      - -c
      - |
        from urllib.request import urlopen

        with urlopen(
            "http://web:8080/healthz", timeout=3
        ) as response:
            payload = response.read().decode("utf-8")
            assert response.status == 200 and payload == "ok"

        print("check-ok")
    depends_on:
      web:
        condition: service_healthy
    networks:
      - lab_net

networks:
  lab_net:
~~~

**Giải thích tại sao cấu hình vẫn chạy được:**

1. Python HTTP server chỉ cần tạo TCP socket thông thường và bind **port 8080** trong container; không cần `NET_ADMIN`, `SYS_ADMIN` hoặc `NET_RAW`.
2. Published port **18331 trên Docker host** được Docker Engine quản lý, không đòi Python process có capability đặc quyền.
3. `user: "10001:10001"` dùng UID/GID dạng số, không đòi có username trong `/etc/passwd` để chạy Python.
4. `cap_drop: [ALL]` yêu cầu bỏ tất cả Linux capabilities của container.
5. `security_opt` bật `no-new-privileges`; không đưa đặc quyền mới vào process bằng binary setuid.
6. `read_only: true` giữ rootfs bất biến ở runtime; `tmpfs` chỉ cấp vùng ghi tạm **`/tmp`**. `PYTHONDONTWRITEBYTECODE=1` tránh tạo file `__pycache__` khi import.
7. `pids_limit: 64` giới hạn số process/task, nhưng giá trị thực tế cần điều chỉnh theo workload; lab ít request và dùng ít thread.
8. Healthcheck dùng Python có sẵn trong image, chỉ gọi loopback `/healthz`; không cần binary `curl`/ `wget`.
9. Checker là service one-off riêng, **cũng** có policy hạn chế; không nên chỉ harden web mà để container tool/debug có quyền rộng.
10. `web` không mount volume và không nhận secret; nó không được cấp quyền truy cập dữ liệu của service khác.

**Đây là baseline của lab**, không phải cấu hình chuẩn cho mọi service. Image database hoặc webserver dùng PID file, cache filesystem, chứng chỉ, writable directory hoặc entrypoint `chown` có thể cần tinh chỉnh quyền/mount.

### Bước 3: Validate model trước khi chạy

~~~bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --profiles
docker compose config
~~~

Kỳ vọng:

- Service `web` luôn active; `checker` thuộc profile `tools`.
- `web` không có `cap_add`, có `cap_drop: [ALL]`.
- Cả hai service có `privileged: false`, `read_only: true`, `no-new-privileges:true`.
- Port duy nhất publish ra host là `127.0.0.1:18331` của `web`.
- `checker` phụ thuộc `web` đạt `service_healthy`.
- Không có `devices:`, Docker socket bind mount hay host PID/network namespace.

`docker compose config --quiet` chỉ xác thực mô hình Compose; **không phải security scanner**. Cần xem nội dung `config`, kiểm tra runtime bằng `inspect` và thử hành vi.

### Bước 4: Chạy web và kiểm tra HTTP

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=20 web
~~~

Trên Docker host:

~~~bash
curl -i http://127.0.0.1:18331/
curl -i http://127.0.0.1:18331/healthz
~~~

Kết quả dự kiến:

~~~text
HTTP/1.0 200 OK
...
web-ready
~~~

và `/healthz` trả `ok` với HTTP 200.

Nếu hệ thống dùng remote Docker context, `127.0.0.1` trong published port chỉ loopback **Docker host**, không nhất thiết truy cập được từ laptop hiện tại. Dùng `docker compose ps` để xác định trạng thái, không mở bind ra `0.0.0.0` chỉ để thử từ xa khi chưa xem chính sách truy cập.

### Bước 5: Đọc UID và capabilities hiệu lực

Đầu tiên lấy container ID thực:

~~~bash
docker compose ps -q web
~~~

Dùng kết quả đó thay `<WEB_CONTAINER_ID>` trong các lệnh tiếp theo:

~~~bash
docker inspect --format '{{.HostConfig.Privileged}}' <WEB_CONTAINER_ID>
docker inspect --format '{{json .HostConfig.CapDrop}}' <WEB_CONTAINER_ID>
docker inspect --format '{{json .HostConfig.CapAdd}}' <WEB_CONTAINER_ID>
docker inspect --format '{{json .HostConfig.SecurityOpt}}' <WEB_CONTAINER_ID>
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' <WEB_CONTAINER_ID>
docker inspect --format '{{.Config.User}}' <WEB_CONTAINER_ID>
~~~

Dự kiến trên Docker Engine phù hợp:

| Trường | Giá trị mong đợi |
| --- | --- |
| `HostConfig.Privileged` | `false` |
| `HostConfig.CapDrop` | Có `ALL` |
| `HostConfig.CapAdd` | Rỗng/`null`, không có capability thêm |
| `HostConfig.SecurityOpt` | Có lựa chọn no-new-privileges |
| `HostConfig.ReadonlyRootfs` | `true` |
| `Config.User` | `10001:10001` |

Các trường `HostConfig` thể hiện **ý định cấu hình được Engine nhận**. Để xem process thật, dùng:

~~~bash
docker compose exec web id
docker compose exec web python -c "from pathlib import Path; print(' '.join(x for x in Path('/proc/1/status').read_text().splitlines() if x.startswith(('Uid:', 'Gid:', 'CapEff:', 'CapBnd:', 'NoNewPrivs:', 'Seccomp:'))))"
~~~

Ở môi trường Linux hỗ trợ như kỳ vọng, bạn thường thấy `Uid` gần `10001`, `CapEff` và `CapBnd` toàn số 0, `NoNewPrivs: 1`. `Seccomp` có thể cho thấy filter mode `2` nếu profile seccomp đang được áp dụng.

**Không coi kết quả cụ thể là bất biến trên mọi host.** Nếu `CapEff` khác 0 hoặc Docker không nhận `security_opt`, kiểm tra phiên bản Engine, rootless mode, runtime và các file override; không tuyên bố policy đã được enforce khi số liệu khác dự kiến.

**Hãy giới hạn việc chia sẻ `docker inspect`** đối với ứng dụng có secrets: output rộng có thể chứa env vars và mount paths nhạy cảm. Trong lab dùng các trường format cụ thể, không in toàn bộ metadata.

### Bước 6: Kiểm tra rootfs read-only và tmpfs writable

Thử tạo **một file vô hại** ở rootfs container; lệnh dưới đây **được thiết kế để thất bại**:

~~~bash
docker compose exec web sh -c "touch /should-not-write"
~~~

Kết quả mong đợi là thông báo lỗi tương đương **Read-only file system** (và exit code khác 0). Đây là kiểm chứng `read_only`, **không phải** phép thử Linux capability.

Sau đó thử `/tmp`, nơi ta đã chủ động cấp tmpfs:

~~~bash
docker compose exec web sh -c "touch /tmp/allowed-test && rm /tmp/allowed-test"
~~~

Kết quả mong đợi exit code 0.

Việc `/tmp` ghi được **không mâu thuẫn** với `read_only: true`: các mount được cấp riêng có quy tắc quyền của chúng. Với ứng dụng thực, nếu có named volume writable, dữ liệu trên đó vẫn có thể bị sửa khi app bị khai thác, nên phải bảo vệ phạm vi mount và quyền filesystem.

### Bước 7: Chạy checker phụ thuộc web healthy

~~~bash
docker compose run --rm checker
~~~

Vì `checker` được target đích danh, Compose có thể chạy dù profile `tools` không được bật tường minh. Nó chờ `web` healthy, kết nối tới `http://web:8080/healthz` trên Docker network và in:

~~~text
check-ok
~~~

Kết quả exit code 0 cho thấy **hai container non-root, cap_drop ALL** vẫn giao tiếp HTTP nội bộ. `depends_on.condition: service_healthy` chỉ phục vụ điều phối startup và **không tự duy trì ứng dụng nếu web trở nên unhealthy về sau**.

Nếu checker báo lỗi DNS hoặc HTTP, hãy kiểm tra service name, network, healthcheck và ứng dụng; không cấp `NET_ADMIN` chỉ vì một client không kết nối được.

### Bước 8: Kiểm thử một cấu hình nguy hiểm — chỉ đọc, không chạy

Tưởng tượng có người thêm file `compose.unsafe.yaml` với nội dung:

~~~yaml
services:
  web:
    privileged: true
    cap_add:
      - SYS_ADMIN
    security_opt:
      - seccomp:unconfined
~~~

**Không tạo và không chạy file unsafe trong lab nếu không có nhu cầu kiểm toán rõ.** Đoạn trên chỉ minh họa nhiều thay đổi quyền rủi ro cùng lúc; không có lý do HTTP server phải dùng chúng.

Nếu gặp một override tương tự trong repository thật, hãy **review mô hình đã merge**, ví dụ:

~~~bash
docker compose -f compose.yaml -f compose.unsafe.yaml config
~~~

Chỉ dùng lệnh `config` khi file thực sự có trong dự án và bạn đã được phép kiểm tra; **không chạy `up`** với mô hình nguy hiểm để “thử có chạy không”. Kiểm tra `privileged`, `cap_add`, `security_opt`, `devices`, bind mounts và `network_mode` trong model cuối.

**Bẫy file override:** Một file base có `cap_drop: [ALL]` không đồng nghĩa model cuối luôn an toàn. Cấu hình privileged ở một file khác hoặc một lifecycle hook có đặc quyền riêng có thể thay đổi posture. Hãy kiểm tra đúng **danh sách `-f`, thứ tự, profiles và include** của lần triển khai.

### Bước 9: Dọn lab

~~~bash
docker compose down
~~~

Lab này không khai báo named volume và không lưu dữ liệu nghiệp vụ, nên cleanup thường chỉ gỡ containers/network. Không cần `--volumes`, không cần `docker system prune` và tuyệt đối không cần xóa tài nguyên của project khác để kiểm chứng capability.

## 9. Khi phải cấp capability: quy trình cấp ít nhất có thể

Tình huống: một ứng dụng legacy yêu cầu thao tác vốn cần capability kernel. Đừng bật privileged ngay. Dùng **quy trình sáu bước**:

1. **Quan sát lỗi cụ thể**: syscall, đối tượng, đường dẫn/port, thông tin log đã loại secrets.
2. **Xác minh tác vụ cần thiết**: có thể đổi cổng, cấu trúc file, thiết bị hoặc hành vi startup để bỏ yêu cầu không?
3. **Tra đúng capability** theo tài liệu kernel và Docker, không suy tên từ thông báo `Permission denied` chung.
4. **Cấp thử đúng một quyền** trong môi trường tách biệt, đặt lại baseline sau khi thử; không vừa mở `privileged`, vừa `seccomp:unconfined`, vừa `cap_add: ALL` để khó xác định nguyên nhân.
5. **Đo lại runtime**: đọc `CapEff`/`CapBnd`, kiểm tra tác vụ được yêu cầu và các tác vụ không liên quan vẫn bị chặn.
6. **Ghi lý do, owner và thời điểm xem xét lại** trong review thay đổi, kèm link tài liệu và phương án loại bỏ quyền sau này.

### Mẫu ghi nhận quyết định

| Nội dung | Ví dụ có kiểm soát |
| --- | --- |
| Service | `legacy-listener` |
| Hành vi cần | Bind port thấp trong network namespace theo yêu cầu legacy |
| Thay thế không đặc quyền | Đã đánh giá khả năng đổi sang port 8080 |
| Capability đề xuất | `NET_BIND_SERVICE` (nếu kernel policy thực sự yêu cầu) |
| Không cấp | `SYS_ADMIN`, `NET_ADMIN`, `SYS_PTRACE`, `ALL` |
| Kiểm thử | Endpoint hoạt động, `CapEff` đúng kỳ vọng, không truy cập thiết bị host |
| Rủi ro còn lại | UID, file permissions, network và secrets vẫn phải kiểm soát |
| Chủ sở hữu | Team chịu trách nhiệm service và policy |
| Thời điểm review | Khi sửa image/đổi port hoặc nâng runtime |

**Không coi bảng này là phê duyệt tự động** cho capability ví dụ. Nó minh họa mức chứng cứ cần có khi đề xuất tăng đặc quyền.

## 10. Cần đọc trạng thái runtime, không chỉ YAML

Một số cấu hình có thể khác sau khi đưa vào runtime vì:

- Service được override bởi nhiều file `-f`.
- Profile/include đưa thêm service hoặc thay chính sách.
- Image thay `USER`, `ENTRYPOINT`, writable directories.
- Docker Engine chạy rootless hoặc với user namespace remapping.
- Runtime có policy seccomp/LSM riêng.
- Process con, executable với file capabilities hoặc helper thay đổi effective capabilities.
- Lệnh `docker compose exec` chạy một process khác PID1, có môi trường/UID hoặc đường đi thực thi khác.
- Cấu hình resource/mount chưa áp dụng như suy đoán do khác nền tảng.

Một chuỗi kiểm tra an toàn:

~~~bash
# Kiểm tra model cuối
docker compose config --quiet
docker compose config

# Liệt kê container đang chạy và ID thực
docker compose ps -a
docker compose ps -q web

# Kiểm tra đúng những trường runtime cần cho audit
docker inspect --format '{{.HostConfig.Privileged}}' <WEB_CONTAINER_ID>
docker inspect --format '{{json .HostConfig.CapDrop}}' <WEB_CONTAINER_ID>
docker inspect --format '{{json .HostConfig.CapAdd}}' <WEB_CONTAINER_ID>
docker inspect --format '{{json .HostConfig.SecurityOpt}}' <WEB_CONTAINER_ID>
docker inspect --format '{{.Config.User}}' <WEB_CONTAINER_ID>

# Kiểm tra process đang chạy
docker compose exec web id
docker compose exec web sh -c "grep -E '^(CapEff|CapBnd|NoNewPrivs|Seccomp):' /proc/1/status"
~~~

**Lưu ý về `/proc/1/status`:** Container sử dụng shell wrapper hoặc init process có thể có PID1 không phải tiến trình ứng dụng. Khi cần audit chính xác, xác định PID của process ứng dụng rồi đọc `/proc/<pid>/status`. `docker compose exec` thường tạo thêm process tạm; chính process này có thể không phản ánh hoàn toàn quyền của process ứng dụng.

### Hai câu hỏi phải tách

- **Đã cấu hình đúng chưa?** Xem `docker compose config`, HostConfig và policy triển khai.
- **Quyền thực thi thật sự còn gì?** Xem `Uid`, `CapEff`, `CapBnd`, `NoNewPrivs`, seccomp và các mounts/namespace thực tế.

Chỉ khi cả hai phù hợp và ứng dụng vẫn hoạt động mới có thể nói phần thay đổi hardening đã được **xác minh ở mức kỹ thuật**. Vẫn cần review ứng dụng, image, secrets, network và quyền Docker host.

## 11. Vì sao bảo mật Compose cần xét cả mounts, network và secrets?

### 11.1. Capabilities không ngăn quyền truy cập Docker socket

Anti-pattern:

~~~yaml
services:
  web:
    image: example/web:1.0
    cap_drop: [ALL]
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
~~~

Dù đã `cap_drop ALL`, một process **đủ quyền mở socket** vẫn có thể gửi lệnh tới Docker daemon. Tùy cấu hình Engine, điều đó có thể tương đương quyền rất cao trên host.

Giải pháp mặc định: **không mount Docker socket cho ứng dụng**. Nếu một công cụ quản trị thực sự cần Docker API, hãy cô lập môi trường, dùng quyền/ủy quyền phù hợp, đánh giá endpoint được phép và áp dụng cơ chế riêng của nền tảng.

### 11.2. `read_only` không bảo vệ writable bind mounts

~~~yaml
services:
  app:
    image: example/app:1.0
    read_only: true
    volumes:
      - ./customer-data:/data
~~~

Rootfs có thể read-only nhưng `/data` vẫn writable nếu mount được cấp quyền ghi. **Đừng mount dữ liệu host nhạy cảm chỉ vì đã bật `read_only`.**

Chỉ cấp những mount cần thiết, chọn `:ro` cho source/config không cần sửa và cân nhắc phân vùng dữ liệu theo service owner.

### 11.3. Chạy non-root còn cần kiểm soát quyền secrets

Một service không root vẫn có thể đọc secrets được cấp theo chính sách mount và file mode. `secrets:` trên service là cơ chế cấp quyền **theo service**, không phải phương pháp bảo vệ khi process của service đó bị khai thác.

Với file-backed secrets trong Docker Compose local, một số thuộc tính quyền sở hữu `uid`/`gid`/`mode` không nhất thiết được remap như mong đợi do cơ chế bind mount. Cần thử **trên runtime thật** thay vì giả định mọi image non-root đều đọc được mọi secret file.

Không dùng `privileged` để giải quyết `permission denied` trên secret; hãy sửa cấp quyền/mount và người dùng theo policy.

### 11.4. Network separation là lớp bảo vệ khác

Service API có thể chạy với `cap_drop ALL` nhưng vẫn kết nối mọi service cùng Docker network nếu ứng dụng được phép. Đừng coi capability là firewall.

Dùng:

- Network riêng cho frontend và data.
- Không publish database/cache ports ra host khi không cần.
- Credential và DB grants theo quyền tối thiểu.
- Retry/timeouts và readiness phù hợp.
- Policy truy cập host/network ngoài Docker tùy môi trường.

### 11.5. Không cấp host namespaces chỉ để sửa một chức năng

Các cấu hình `pid: host`, `network_mode: host`, `ipc: host` hoặc mount `/proc`/ `/sys` rộng làm thay đổi phạm vi quan sát/tác động của container. Chỉ dùng khi có yêu cầu chuyên biệt và đánh giá rủi ro; không phải baseline cho API, worker hoặc database phát triển thông thường.

## 12. Quy trình chuyển từ privileged legacy sang least privilege

Một service hiện đang chạy `privileged: true` có thể đã hình thành **phụ thuộc ngầm** vào quyền rộng. Không đơn giản xóa trường trên production rồi hy vọng mọi thứ vẫn hoạt động.

### Giai đoạn 1: Kiểm kê trước thay đổi

Ghi nhận:

- Service và image/tag/digest thực tế.
- Những lý do lịch sử khiến `privileged` được bật.
- `ENTRYPOINT`, `USER`, scripts startup và thao tác `chown`.
- Devices, mounts, network/pid namespace, environment và secrets.
- Published ports, healthcheck, workload bình thường và điều kiện recovery.
- Các thao tác chỉ xảy ra hiếm khi: backup, restore, rotation, restart hoặc migration.

### Giai đoạn 2: Tách phần cần quyền cao

Nếu chỉ một bước init cần `chown`, có thể:

- Chuẩn bị ownership trong image/build hoặc một init workflow phù hợp.
- Dùng volume driver/ACL/UID/GID đúng.
- Tránh chạy toàn bộ API với quyền root sau startup.
- Tách helper đặc quyền ra khỏi service nhận request, nhưng **vẫn review** helper với rủi ro phù hợp.

Nếu ứng dụng cần truy cập thiết bị, cân nhắc cấp **đúng device** và quyền file, không bật privileged cho toàn bộ thiết bị.

### Giai đoạn 3: Giảm quyền tăng dần

1. Thử `privileged: false` trong môi trường test có cùng image/volume layout.
2. Thử `cap_drop` một số quyền thừa hoặc `ALL` với service stateless.
3. Bổ sung non-root UID và sửa quyền mounts.
4. Bật `no-new-privileges`.
5. Thử `read_only` và cấp writable directories qua tmpfs/named volume có phạm vi.
6. Giữ seccomp/LSM mặc định; chỉ tùy biến khi có chứng cứ cụ thể.
7. Kiểm tra tải, startup, healthcheck, graceful shutdown và đường xử lý lỗi.

### Giai đoạn 4: Xác minh theo kịch bản thật

| Kịch bản | Điều cần chứng minh |
| --- | --- |
| Start trên volume mới | Init vẫn hoàn tất với user/capabilities đã giảm |
| Restart service | Không còn lỗi quyền ghi PID/temp |
| Recreate container | Volume và ownership còn hợp lệ |
| Database/Redis tạm mất kết nối | App retry/recover, không cần nâng đặc quyền |
| Upload hoặc ghi file thật | Chỉ đường dẫn đã cấp được ghi, rootfs vẫn read-only |
| Healthcheck | Lệnh probe không đòi capability không cần thiết |
| Backup/migration | Job có quyền riêng, không trao cho API quyền quản trị DB |
| Scale nhiều replica | Không dùng chung file lock/state thiếu an toàn |
| Lỗi ứng dụng | Log cho biết nguyên nhân nhưng không tiết lộ secret |
| Rollback | Có cách trở lại cấu hình ổn định mà không xóa dữ liệu |

**Điều kiện để hoàn tất:** Service vẫn đạt yêu cầu chức năng, và kiểm tra runtime cho thấy không còn các quyền thừa đã dự kiến loại bỏ. Đừng đánh đồng việc `docker compose up` trả exit code 0 với việc toàn bộ workflow đã được kiểm thử.

## 13. Audit trong CI và review file Compose

Một job CI có thể:

1. Kiểm tra `docker compose config --quiet`.
2. Sinh mô hình Compose đã merge với đúng `-f`, `--profile`, `--env-file`.
3. Tìm các dấu hiệu nguy hiểm: `privileged: true`, `cap_add: [ALL]`, `SYS_ADMIN`, `seccomp:unconfined`, `userns_mode: host`, `pid: host`, `network_mode: host`, `devices`, Docker socket và bind mounts host rộng.
4. So sánh với **danh sách ngoại lệ có chủ sở hữu**, không cho phép ngoại lệ tự lan sang service khác.
5. Chạy test runtime cho các service trọng yếu để đo `CapEff`, UID, mounts và readiness.

Ví dụ ở môi trường có Compose hỗ trợ xuất JSON và có `jq`, lệnh kiểm tra **một tiêu chí**:

~~~bash
set -o pipefail
docker compose --profile "*" config --format json |
  jq -e '[.services | to_entries[] | select(.value.privileged == true)] | length == 0'
~~~

Exit code 0 (và output `true`) có nghĩa **không có `privileged: true` trong model đang xem**. Đây **không phải chứng nhận bảo mật**; nó không phát hiện mọi rủi ro như socket mounts, capabilities thừa, secret leaks hay host networking. Nếu CI không có `jq` hoặc bản Compose chưa hỗ trợ `config --format json`, cần dùng cơ chế kiểm tra tương ứng thay vì bỏ qua audit.

**Lưu ý bảo mật log CI:** `docker compose config` có thể nội suy biến chứa secrets. Không lưu cả model đầy đủ vào artifact công khai; chỉ đưa thông báo đã được lọc/an toàn. Kiểm tra trên chính runner có Docker Engine version dự định dùng.

### Override/profile là một nguồn lỗ hổng dễ bỏ quên

Cấu hình base:

~~~yaml
services:
  api:
    image: example/api:1.0
    cap_drop: [ALL]
~~~

Một file `compose.debug.yaml` có thể thêm một số quyền để debug. Vì các trường `cap_add`, `cap_drop`, `security_opt` có quy tắc merge theo Compose Specification, **mô hình cuối không nhất thiết giống file base**.

Kiểm tra:

~~~bash
docker compose -f compose.yaml -f compose.debug.yaml config --quiet
docker compose -f compose.yaml -f compose.debug.yaml config
~~~

Và với profile debug nếu có:

~~~bash
docker compose -f compose.yaml -f compose.debug.yaml --profile debug config
~~~

Không phê duyệt file root “đã an toàn” mà bỏ qua override dành cho dev/test/CI, nhất là khi người dùng có thể khởi động debug tooling với nhiều đặc quyền hơn API.

## 14. Bảng khắc phục sự cố

| Dấu hiệu | Chẩn đoán có thể | Hướng sửa có kiểm soát |
| --- | --- | --- |
| `web` chạy bình thường dù `cap_drop ALL` | HTTP trên cổng cao không cần capability kernel đặc biệt | Giữ quyền tối thiểu, tiếp tục kiểm tra endpoint và logs |
| `CapEff` không bằng 0 | Config đã thay đổi, process khác PID1 hoặc runtime khác | Kiểm tra model/HostConfig, `/proc/<pid>/status` |
| `Privileged=true` trong inspect dù base ghi false | File override hoặc tạo container từ config cũ | Xem model đã merge; recreate bằng config đã review |
| `cap_drop ALL` làm PostgreSQL không init được volume | Entrypoint cần chown/ownership phù hợp | Chuẩn bị quyền bằng quy trình riêng, không trao privileged cho app |
| Nginx báo permission denied trên PID/cache | Rootfs read-only hoặc UID sai | Cấu hình PID/temp path sang vùng writable phù hợp |
| Python ghi `/__pycache__` bị từ chối | Runtime cố ghi bytecode vào rootfs read-only | `PYTHONDONTWRITEBYTECODE=1` hoặc chuẩn bị image hợp lý |
| `touch /tmp` lỗi | Tmpfs chưa có/permissions sai | Cấp tmpfs đúng target, mode, UID/GID nếu cần |
| `touch /` thành công dù đặt read_only | Đang ở mount writable hoặc model khác kỳ vọng | Xem `inspect .Mounts`, Rootfs và đúng container |
| API không bind được port 80 | Port policy/UID/capability hoặc listener config | Dùng port cao trong container; chỉ cấp quyền nếu có lý do |
| API không kết nối Redis | Network/DNS/Redis health hoặc credentials | Kiểm tra service name, network và logs, không cấp `NET_ADMIN` |
| Healthcheck báo `not found` | Binary probe không có trong image | Dùng Python/binary sẵn, không bật privileged |
| App không đọc được secret | Quyền file secret/UID hoặc cấp sai service | Kiểm tra service `secrets` và file mode thực tế |
| Container cần Docker socket để quản trị | Thiết kế đang trao quyền daemon quá rộng | Tách công cụ quản trị, giới hạn quyền theo kiến trúc |
| CI báo model hợp lệ nhưng có `privileged` | `config --quiet` chỉ kiểm tra cú pháp/consistency | Thêm security lint và runtime assertions |
| Dev chạy được nhưng Docker Desktop/rootless khác | LSM, userns, network/port policy hoặc device khác | Kiểm tra đúng runtime, không suy diễn mọi host giống nhau |
| Debug một lần dẫn đến cap_add tồn tại trên production | Override/profile debug được đưa nhầm vào deploy | Khóa file set/CI policy và review config cuối |
| `no-new-privileges` làm legacy setuid helper lỗi | Helper đang phụ thuộc nâng quyền sau exec | Tái thiết kế quyền/helper, không tắt mặc định nếu chưa đánh giá |
| `privileged` không giải quyết được DNS | Lỗi tên service/network, không phải capability | Sửa Compose network/dependency, không tăng quyền |
| Container vẫn đọc được file nhạy cảm dù cap_drop ALL | UID/volume mount vẫn cho phép đọc | Giảm mount/permissions, phân tách secrets |
| Hậu kiểm chỉ nhìn `id -u` | Non-root không cho biết toàn bộ CapEff/LSM/socket permissions | Kiểm tra nhiều lớp và công cụ runtime thích hợp |

## 15. Checklist trước khi đưa service Compose vào môi trường thật

1. **Lý do tồn tại của mọi quyền nâng cao rõ ràng**: không có `privileged: true` vô chủ.
2. **Không dùng `cap_add: [ALL]`** để chữa lỗi chung; mọi capability thêm có tài liệu nhu cầu.
3. **Thử `cap_drop: [ALL]`** cho service HTTP/worker stateless phù hợp, hoặc bỏ cụ thể các capability không cần.
4. **Process chạy non-root** khi image và quyền filesystem cho phép.
5. **Bật no-new-privileges** theo khả năng runtime; không coi đó là thay thế cho cap_drop.
6. **Giữ seccomp/LSM có hiệu lực**, tránh `unconfined` nếu không có ngoại lệ rõ.
7. **Rootfs read-only khi có thể**; ghi tạm/volume chỉ ở đường dẫn cần thiết.
8. **Không mount Docker socket** cho app thông thường; không mount root host tùy tiện.
9. **Cấp secret per-service** và kiểm tra quyền đọc thực tế; không lưu credential vào command/YAML.
10. **Giới hạn network và published ports**, không mở database/cache trực tiếp không cần thiết.
11. **Chỉ cấp thiết bị/namespace đặc thù khi có căn cứ**, không coi `devices` và host networking là mặc định.
12. **Thiết kế resource limits và graceful shutdown** phù hợp; an toàn còn gồm giảm tác hại khi app bị kẹt.
13. **Xác minh model cuối** với đúng `-f`, profiles, include và biến nội suy.
14. **Xác minh runtime**: HostConfig, `CapEff`, `CapBnd`, UID/GID, `NoNewPrivs`, `Seccomp` và mounts.
15. **Test use cases chính**: startup mới, recreate, healthcheck, đọc/ghi cần thiết, backup/migration, recovery.
16. **Ghi nhận ngoại lệ**: owner, lý do, capability, image version, môi trường, thời điểm review.
17. **Không dùng xóa volume hoặc chmod 777 để sửa lỗi quyền** khi chưa xác minh ảnh hưởng dữ liệu/bảo mật.
18. **Kiểm tra thường xuyên trong CI** để quyền không tăng lại do override hoặc update image.

## 16. Tự kiểm tra kiến thức

**Câu 1.** Vì sao `privileged: true` là lựa chọn rủi ro cho API chỉ nhận HTTP?  
**Đáp án:** Nó có thể cấp toàn bộ capabilities và mở rộng quyền thiết bị/cô lập tùy runtime, vượt xa yêu cầu xử lý HTTP.

**Câu 2.** `cap_drop: [ALL]` giúp gì?  
**Đáp án:** Yêu cầu bỏ toàn bộ Linux capabilities của service; cần kiểm tra runtime và chức năng ứng dụng sau thay đổi.

**Câu 3.** Một container UID 0 có mặc nhiên sở hữu mọi Linux capabilities trên Docker Engine không?  
**Đáp án:** Không. Docker mặc định hạn chế tập capability, ngay cả khi process chạy root.

**Câu 4.** `user: "10001:10001"` có thay thế được `cap_drop` không?  
**Đáp án:** Không. UID và capability là các lớp khác nhau; cần xem cả cấu hình, process và mounts.

**Câu 5.** HTTP server Python nghe cổng 8080 cần `SYS_ADMIN` hoặc `NET_ADMIN` không?  
**Đáp án:** Thông thường không. Tạo TCP listener thường không cần hai capability đó.

**Câu 6.** Vì sao không nên dùng `NET_BIND_SERVICE` ngay cho mọi server bind port 80?  
**Đáp án:** Có thể đổi app sang port cao, hoặc kernel/network namespace đã cho phép port thấp; phải kiểm tra nhu cầu thật trên môi trường thực.

**Câu 7.** `read_only: true` có làm named volume mounted writable trở thành read-only không?  
**Đáp án:** Không. Rootfs container và mounted volumes có quyền riêng; cần chỉ định `:ro` khi muốn mount chỉ đọc.

**Câu 8.** `no-new-privileges` có thu hồi capabilities process đang có không?  
**Đáp án:** Không. Nó nhằm ngăn nhận đặc quyền mới qua exec theo cơ chế kernel, không thay cho `cap_drop`.

**Câu 9.** `CapEff` trong `/proc/<pid>/status` thể hiện điều gì?  
**Đáp án:** Tập Linux capabilities hiệu lực của process tại thời điểm quan sát.

**Câu 10.** Nếu `CapEff` bằng 0, container có chắc không thể đọc Docker socket được mount vào nó không?  
**Đáp án:** Không. Quyền truy cập socket còn phụ thuộc UID/GID và file permissions; Docker API có thể cực kỳ nhạy cảm.

**Câu 11.** Khi `touch /should-not-write` thất bại trong lab, nó chứng minh điều gì?  
**Đáp án:** Root filesystem read-only đang chặn ghi ở vị trí đó; chưa chứng minh mọi syscall đặc quyền đều bị chặn.

**Câu 12.** Vì sao `touch /tmp/allowed-test` vẫn thành công với rootfs read-only?  
**Đáp án:** `/tmp` được cấp một tmpfs writable riêng, khác rootfs.

**Câu 13.** Nếu ứng dụng cần ghi logs, có nên bật privileged để sửa lỗi file không?  
**Đáp án:** Không. Ưu tiên stdout/stderr hoặc mount đường dẫn log riêng có UID/GID/permissions phù hợp.

**Câu 14.** `cap_add: [SYS_ADMIN]` có phải là một “quyền nhỏ và vô hại” không?  
**Đáp án:** Không. Nó có phạm vi rất rộng và cần đánh giá đặc biệt; thường phải thiết kế lại thay vì cấp cho API.

**Câu 15.** Tại sao `docker compose config --quiet` không đủ để duyệt bảo mật?  
**Đáp án:** Nó kiểm tra model chứ không đánh giá mọi đặc quyền/mount/secret hoặc enforcement runtime; cấu hình privileged vẫn có thể hợp lệ về cú pháp.

**Câu 16.** Nếu file base có `cap_drop ALL`, nhưng file debug override bật privileged, phải kiểm tra ở đâu?  
**Đáp án:** Mô hình sau merge bằng đúng `-f` và profile thực tế, cùng `docker inspect` trên container đã chạy.

**Câu 17.** Vì sao Docker Desktop Linux containers và rootless Docker cần kiểm tra lại?  
**Đáp án:** Linux kernel, VM, user namespaces, LSM và quyền Engine có thể khác; tác dụng của đặc quyền và enforcement phụ thuộc môi trường.

**Câu 18.** Có nên dùng `docker compose down --volumes` để giải quyết một lỗi `cap_drop` không?  
**Đáp án:** Không. Nó có thể xóa dữ liệu bền vững và không giải quyết nguyên nhân thiếu capability/ownership.

**Câu 19.** Khi cần một device chuyên dụng, cách tiếp cận nào tốt hơn `privileged: true`?  
**Đáp án:** Cấp đúng thiết bị/quyền được phép và capability thật sự cần thiết, kiểm soát runtime và kiểm thử; không mở toàn bộ thiết bị.

**Câu 20.** Khi nào có thể nói một thay đổi hardening đã được xác minh?  
**Đáp án:** Khi model, runtime capabilities/mounts/UID và các kịch bản ứng dụng thật đều được kiểm tra trên nền tảng mục tiêu, không chỉ vì YAML hợp lệ.

**Ghi nhớ:** **Giảm capability theo nhu cầu cụ thể và tránh privileged theo mặc định.** Kết hợp `cap_drop`, non-root, `no-new-privileges`, rootfs read-only, quyền mounts, bảo vệ secrets, network và seccomp/LSM. Chỉ thêm một capability khi có bằng chứng chức năng cần nó, sau đó kiểm tra quyền **thực tế** của process.

## Tài liệu tham khảo

- Docker Docs — [Compose Container Specification](https://docs.docker.com/reference/compose-file/container-spec/): `cap_add`, `cap_drop`, `privileged`, `user`, `read_only`, `security_opt`, `tmpfs`, `pids_limit`.
- Docker Docs — [Running containers: Runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/#runtime-privilege-and-linux-capabilities): tập capabilities Docker cấp mặc định, `--cap-add`, `--cap-drop`, `--privileged`.
- Docker Docs — [Docker container run: `--privileged`](https://docs.docker.com/reference/cli/docker/container/run/#escalate-container-privileges---privileged): cảnh báo mở rộng quyền và các giải pháp cấp quyền hẹp hơn.
- Docker Docs — [Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/): profile mặc định và rủi ro khi tắt cơ chế lọc syscall.
- Docker Docs — [Docker Engine security](https://docs.docker.com/engine/security/): kernel namespaces, cgroups, daemon privileges và các lớp cô lập.
- Docker Docs — [Rootless mode](https://docs.docker.com/engine/security/rootless/): những khác biệt về namespace/daemon permissions và giới hạn nền tảng.
- Docker Docs — [Use secrets in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/): cấp secrets theo service và cách cấp file bí mật.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): kiểm tra mô hình đã merge và nội suy.
- Docker Docs — [`docker inspect`](https://docs.docker.com/reference/cli/docker/inspect/): xem HostConfig và metadata runtime.
- Linux manual — [capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): Linux capability sets và ý nghĩa từng quyền.
- Linux manual — [PR_SET_NO_NEW_PRIVS](https://man7.org/linux/man-pages/man2/PR_SET_NO_NEW_PRIVS.2const.html): hành vi no-new-privileges khi thực thi chương trình.
