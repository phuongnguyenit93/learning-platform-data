# Vai trò của seccomp, AppArmor và SELinux

Container chia sẻ **kernel Linux** với Docker host. Namespaces giúp tách biệt tầm nhìn về tiến trình, mạng, mount và một số tài nguyên; cgroups kiểm soát mức sử dụng CPU, memory và các tài nguyên khác. Tuy nhiên, **tách namespace và đặt resource limits chưa đủ để quyết định mọi hành vi mà một tiến trình trong container được phép làm**.

Ví dụ, một ứng dụng web bị khai thác có thể cố:

- Gọi một system call có khả năng tác động lớn đến kernel.
- Đọc hoặc ghi một đường dẫn không thuộc chức năng nghiệp vụ.
- Truy cập dữ liệu bind mount trên host dù tài khoản tiến trình có quyền Unix thông thường.
- Sử dụng một binary hợp lệ theo cách vượt quá phạm vi ứng dụng.
- Tận dụng capabilities hoặc cấu hình container quá rộng để mở rộng ảnh hưởng.

Ba cơ chế Linux thường được dùng cùng Docker để giảm bề mặt tấn công là:

1. **seccomp:** giới hạn **những system calls và dạng tham số của system calls** mà tiến trình có thể thực hiện.
2. **AppArmor:** Linux Security Module (LSM) áp các **profile kiểm soát hành vi**, đặc biệt truy cập theo đường dẫn file, capabilities và một số thao tác khác.
3. **SELinux:** Linux Security Module áp **Mandatory Access Control (MAC) theo nhãn bảo mật** của tiến trình và đối tượng như file, thư mục, socket.

**Không có cơ chế nào đơn lẻ là “container sandbox tuyệt đối”.** Chúng bổ sung cho user/group permissions, Linux capabilities, user namespaces, rootless Docker, filesystem read-only, network isolation, secrets management, image verification và việc vá kernel.

Bài thuộc chương **Bảo mật container**, module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nội dung giúp người học phân biệt ba lớp kiểm soát, đọc được cấu hình thực tế của Docker Engine, xác định nguyên nhân `Permission denied`, thiết kế runtime privilege tối thiểu và tránh “chữa lỗi” bằng cách tắt toàn bộ lớp bảo vệ.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

- Giải thích vì sao container cùng chia sẻ kernel vẫn cần những chính sách MAC và syscall filtering.
- Trả lời đúng câu hỏi **seccomp hạn chế cái gì**, **AppArmor kiểm soát cái gì**, **SELinux dựa vào cái gì**.
- Phân biệt cơ chế ở kernel với các tùy chọn Docker CLI như `--security-opt`.
- Quan sát `docker info`, `docker inspect` và `/proc/self/status` để kiểm chứng bảo vệ.
- Hiểu mặc định Docker thường áp seccomp và `docker-default` AppArmor **khi host hỗ trợ**, thay vì suy rằng mọi host đều giống nhau.
- Phân tích SELinux process/file labels, MCS và bind mount relabel `:z`/`:Z`.
- Chẩn đoán seccomp denial, AppArmor denial và SELinux AVC denial mà **không vội tắt policy**.
- Đưa các biện pháp least privilege vào Dockerfile/Compose và kiểm thử theo ứng dụng.
- Nêu được giới hạn của từng cơ chế cũng như trách nhiệm của người vận hành host.

**Phạm vi:** Linux containers trên Docker Engine. Docker Desktop chạy Linux containers trong một VM; native Windows containers sử dụng cơ chế an ninh hệ điều hành khác. Những bước đòi hỏi kernel audit, SELinux enforcing hoặc AppArmor active chỉ có ý nghĩa trên host tương thích.

## 2. Sơ đồ các lớp bảo vệ của container

~~~mermaid
flowchart TB
    APP["Ứng dụng / tiến trình trong container"] --> CALL["System calls và truy cập tài nguyên"]
    CALL --> SYSCALL["seccomp<br/>lọc syscall + tham số"]
    CALL --> LSM["LSM authorization<br/>AppArmor hoặc SELinux theo host"]
    SYSCALL --> KERNEL["Linux kernel"]
    LSM --> KERNEL
    UID["UID/GID, DAC, Linux capabilities"] --> KERNEL
    NS["Namespaces<br/>PID, mount, net, user..."] --> KERNEL
    CG["cgroups<br/>CPU, memory, PIDs, I/O..."] --> KERNEL
    KERNEL --> HOST["File, device, network, host resources"]
~~~

Sơ đồ cho thấy các cơ chế cùng góp phần bảo vệ; **không phải bản mô tả chính xác thứ tự tất cả kernel hooks**. Một thao tác có thể bị chặn bởi nhiều lớp. Ví dụ `mount()` có thể bị seccomp chặn, thiếu `CAP_SYS_ADMIN`, hoặc bị chính sách LSM từ chối.

### 2.1. Hai câu hỏi khác nhau: có nhìn thấy hay có được làm?

**Namespace** quyết định tiến trình nhìn thấy phạm vi tài nguyên nào. **Security policy** quyết định trong phạm vi đó tiến trình được thực hiện những thao tác nào. Một bind mount có thể làm host directory **xuất hiện** tại `/data` trong container, nhưng SELinux/AppArmor vẫn có thể chặn truy cập; ngược lại, nếu gắn một thư mục nhạy cảm và cấp đủ quyền, container có thể đọc nó theo chính sách hiệu lực.

Một container không có network kết nối ra ngoài vẫn có thể thực hiện syscalls cục bộ. Một container có CPU quota không vì thế bị hạn chế quyền xem hoặc sửa filesystem. Không được thay thế security controls bằng resource constraints.

### 2.2. DAC, capabilities và MAC

| Cơ chế | Quyết định chủ yếu | Ví dụ |
| --- | --- | --- |
| **DAC (Discretionary Access Control)** | UID/GID, mode bits và ACL của file | UID 10001 không đọc được file mode `0600` thuộc UID khác |
| **Linux capabilities** | Các đặc quyền kernel được phân nhỏ so với root truyền thống | Thiếu `CAP_SYS_ADMIN` làm nhiều thao tác mount bị cấm |
| **seccomp** | Có được gọi syscall/biến thể tham số hay không | Chặn một số syscalls nhạy cảm |
| **AppArmor MAC** | Hành vi được profile của chương trình cho phép hay từ chối | Chặn đọc/ghi đường dẫn hoặc capability theo policy |
| **SELinux MAC** | Nhãn tiến trình và nhãn đối tượng có quan hệ cho phép không | Chặn container domain đọc object sai type/MCS |
| **Namespaces** | Ranh giới nhìn thấy tài nguyên | Container có network namespace riêng |
| **cgroups** | Ngân sách tài nguyên | `--cpus=0.5`, `--memory=256m` |

**MAC không phải file chmod mới**, và `chmod 777` không tự giải quyết denial từ SELinux/AppArmor. Ngược lại, sửa SELinux label không bảo đảm file DAC permissions đã cho phép.

## 3. Bảng so sánh nhanh ba cơ chế

| Tiêu chí | seccomp | AppArmor | SELinux |
| --- | --- | --- | --- |
| Phân loại | Bộ lọc system calls của Linux | Linux Security Module | Linux Security Module |
| Đơn vị chính | Syscall number, argument values, action | Profile liên kết chương trình/process, path và quyền hoạt động | Security context của process/object, policy type enforcement |
| Câu hỏi | “Process có được gọi syscall này theo điều kiện này?” | “Profile này cho phép truy cập/chức năng đó không?” | “Source label có được thao tác trên target label không?” |
| File access | Không có khả năng MAC theo pathname đầy đủ | Có thể đặt quy tắc dựa trên pathname | Có thể dựa trên nhãn type và MCS |
| System call access | Trực tiếp | Giới hạn một số thao tác qua LSM hooks | Giới hạn qua LSM policy hooks |
| Ví dụ log chẩn đoán | Audit `SECCOMP` hoặc lỗi syscall (tùy thiết lập) | Kernel/audit `apparmor="DENIED"` | SELinux AVC `avc: denied` |
| Cấu hình Docker | `--security-opt seccomp=...` | `--security-opt apparmor=...` | `--security-opt label=...`, daemon/policy, bind labels |
| Mặc định phổ biến | Docker default seccomp profile nếu bật/hỗ trợ | `docker-default` trên host có AppArmor | Container policy/labels trên host Docker bật SELinux |
| Có thể thay thế cho nhau? | **Không** | **Không** | **Không** |

AppArmor và SELinux là hai LSM với **cách mô tả policy khác nhau**; tùy kernel/configuration, host có thể chọn một LSM chính hoặc hỗ trợ những mô hình stacking nhất định. **Không giả định cả AppArmor và SELinux đều đang áp chính sách trên mọi Docker host**.

## 4. seccomp: giảm diện tích system-call attack surface

**seccomp** (secure computing mode) dùng kernel để lọc các system calls của tiến trình. Docker hỗ trợ seccomp khi Engine được build với tính năng tương ứng và kernel cho phép.

Một process có thể thực hiện hàng loạt syscalls như mở file, tạo tiến trình, map memory, tạo socket hoặc yêu cầu thao tác privileged. Seccomp giúp nói: **“Những loại syscall nào được gọi, và với điều kiện tham số nào?”**.

### 4.1. Seccomp không biết dữ liệu nghiệp vụ của bạn

Một seccomp filter thường dựa trên syscall number, architecture, argument values và action. Nó **không phải** một chương trình phân tích sâu nội dung file, path string hoặc JSON request:

- Có thể quy định cho phép/từ chối `bpf`, `keyctl`, `mount` hoặc một dạng syscall liên quan theo policy.
- Không trực tiếp diễn đạt quy tắc “được đọc `/app/config.json` nhưng không được đọc `/etc/shadow`” theo pathname an toàn như một LSM.
- Không trực tiếp bảo đảm HTTP endpoint có authorization hay SQL query được kiểm soát.

**Seccomp lọc cửa vào kernel**, không thay thế app permissions, MAC policy hoặc network filtering.

### 4.2. Docker default seccomp profile

Docker thường cung cấp default seccomp profile với chính sách tương đối bảo vệ nhưng vẫn cho phép phần lớn workload thông dụng chạy được. Các phiên bản Docker có thể thay đổi danh sách syscall hoặc quy tắc theo kernel, architecture và bản vá bảo mật.

Tài liệu Docker mô tả profile mặc định theo hướng **allowlist**, với `defaultAction` là `SCMP_ACT_ERRNO`, các syscalls được phép có `SCMP_ACT_ALLOW` và một số quy tắc xét arguments.

**Không tự copy một danh sách syscall “blocked mặc định” vào runbook bất biến.** Docker Engine/security profile thay đổi theo thời gian và kiến trúc. Hãy kiểm chứng đúng profile/Engine version triển khai.

### 4.3. Các hành động seccomp phổ biến

| Hành động | Ý nghĩa ở mức khái niệm | Cần lưu ý |
| --- | --- | --- |
| `SCMP_ACT_ALLOW` | Cho syscall đi tiếp qua bộ lọc | Có thể vẫn bị LSM/capabilities/DAC chặn |
| `SCMP_ACT_ERRNO` | Từ chối syscall và trả lỗi được cấu hình | `EPERM` không tự chứng minh lỗi do seccomp |
| `SCMP_ACT_KILL_PROCESS` / các hành động kill | Dừng tiến trình/thread theo semantics action | Chỉ dùng theo policy đã được đánh giá |
| `SCMP_ACT_LOG` | Ghi nhận syscall theo cơ chế kernel hỗ trợ rồi cho phép | Không bảo đảm có log trên mọi host |
| `SCMP_ACT_TRACE`, `SCMP_ACT_NOTIFY` | Cơ chế phức tạp cho tracer/supervisor ở môi trường hỗ trợ | Không phải mặc định Docker và cần hỗ trợ kernel/runtime |

Không nên viết “seccomp bị chặn thì Docker container sẽ unhealthy”. Một syscall bị từ chối có thể làm riêng một thao tác thất bại, khiến app báo lỗi, hoặc làm tiến trình kết thúc tùy cách ứng dụng xử lý.

### 4.4. Cách chỉ định profile qua Docker

**Sử dụng mặc định** là lựa chọn thường phù hợp nhất khi chưa có yêu cầu đặc biệt:

~~~bash
docker run --rm alpine:3.21 true
~~~

Khi tổ chức đã xây dựng và duyệt profile tùy chỉnh:

~~~bash
docker run --rm \
  --security-opt seccomp=/path/to/reviewed-seccomp.json \
  alpine:3.21 true
~~~

`/path/to/reviewed-seccomp.json` là placeholder cho **file JSON seccomp thực**, đã được kiểm thử. Docker CLI đọc profile và gửi cho daemon; khi daemon ở xa, cần xem profile path được xử lý trên máy chạy CLI theo tài liệu phiên bản đang sử dụng.

**Cảnh báo:** không viết một JSON allowlist chỉ gồm vài syscalls rồi giả định nó chạy được app. Dynamic loader, threads, I/O, DNS và runtime ngôn ngữ thường cần nhiều syscalls hơn dự đoán. Bắt đầu từ profile mặc định đã được duyệt, đo workload thực và chỉ tinh chỉnh có kiểm soát.

### 4.5. Không nên tắt seccomp để chữa lỗi chung chung

Docker có tùy chọn `seccomp=unconfined`, nhưng đó là **bỏ một lớp kiểm soát bảo mật**. Không dùng nó như bước đầu để “fix permission denied” hoặc làm một ứng dụng chạy được trong production.

Nếu chương trình mới bị lỗi sau nâng cấp Docker Engine:

1. Xác định syscall và log/errno.
2. So Docker Engine version, kernel, architecture và image version.
3. Đối chiếu default profile, capabilities và LSM denials.
4. Kiểm tra lỗi có thể được giải quyết bằng cập nhật app/library hoặc configuration đúng cách không.
5. Nếu cần ngoại lệ, giới hạn trong một custom profile được review, test và theo dõi; không mặc định mở toàn bộ seccomp.

### 4.6. Một lỗi bị chặn có thể xảy ra ở nhiều lớp

Ví dụ một lệnh `mount` không chạy được:

~~~text
Ứng dụng gọi mount()
   |
   +-- seccomp policy có thể chặn syscall
   +-- Linux capabilities có thể thiếu CAP_SYS_ADMIN
   +-- LSM/AppArmor/SELinux có thể từ chối thao tác
   +-- Kernel/filesystem có thể áp điều kiện khác
~~~

**`Operation not permitted` một mình không chỉ ra nguyên nhân.** Bắt buộc kiểm tra cấu hình, thời điểm lỗi và các bản ghi audit có sẵn.

## 5. AppArmor: profile gắn với chương trình

**AppArmor** là một Linux Security Module dùng profiles để giới hạn hành vi được phép của tiến trình. Một profile có thể biểu diễn quy tắc truy cập file theo path, quyền thao tác trên file, capabilities, network và nhiều hành động khác mà LSM hỗ trợ.

Nói ngắn gọn: **AppArmor mô tả những việc một chương trình/process dưới profile đó được phép làm**.

### 5.1. Docker và docker-default

Trên Linux host có AppArmor được cấu hình phù hợp, Docker thường tự tạo và nạp profile `docker-default`, sau đó áp cho các **container processes** nếu không có override.

Điểm quan trọng từ Docker Docs:

- `docker-default` là profile cho **container**, không phải profile cho chính Docker daemon.
- Docker có thể tạo profile mặc định trong vùng tạm và nạp vào kernel, nên **không nhất thiết có một file `/etc/apparmor.d/docker-default` trên disk**.
- Nếu host không hỗ trợ hoặc chưa bật AppArmor, không thể khẳng định Docker vẫn được AppArmor bảo vệ chỉ vì command giống nhau.
- Các profile tùy chỉnh cần được quản trị và nạp đúng vào host theo cơ chế AppArmor trước khi Docker gắn nó vào container.

### 5.2. Hình dung quy tắc path-based

Giả sử một ứng dụng chỉ cần đọc config và ghi vào data dir:

~~~text
Process trong AppArmor profile app-policy
   |
   +-- đọc /app/config/**  → có thể được cho phép
   +-- ghi /data/**       → có thể được cho phép
   +-- ghi /etc/**        → có thể bị từ chối
   +-- sử dụng capability → theo policy tương ứng
~~~

Đây là **mô hình tư duy**, không phải AppArmor policy hoàn chỉnh. Cú pháp policy thật phải xét path, quyền truy cập, mount namespace, profile transitions, includes, capabilities và environment.

AppArmor không phải “chỉ là allowlist filenames”: nó có rules cho những hành vi khác được kernel/LSM hỗ trợ. Nhưng đặc trưng path-based giúp phân biệt với SELinux, vốn tập trung mạnh vào labels và type enforcement.

### 5.3. AppArmor enforce, complain và unconfined

Các trạng thái/chế độ thường gặp:

| Chế độ | Ý nghĩa | Sử dụng |
| --- | --- | --- |
| **Enforce** | Chính sách có thể từ chối thao tác vi phạm | Mục tiêu bảo vệ runtime |
| **Complain** | Có thể ghi nhận thay vì chặn một số vi phạm theo cơ chế AppArmor | Phân tích/training policy có kiểm soát |
| **Unconfined** | Không bị profile AppArmor tương ứng giới hạn | Không dùng như mặc định để chữa lỗi production |

Complain mode có ích khi xây profile, nhưng cũng làm giảm hiệu quả bảo vệ đối với những hành vi đáng lẽ phải bị chặn. Thay đổi chế độ AppArmor trên host ảnh hưởng hệ thống, cần quản trị viên và chính sách phù hợp.

### 5.4. Chọn profile bằng Docker CLI

Khi profile `docker-default` có sẵn:

~~~bash
docker run --rm \
  --security-opt apparmor=docker-default \
  alpine:3.21 true
~~~

Một profile tùy chỉnh đã được quản trị viên nạp lên host:

~~~bash
docker run --rm \
  --security-opt apparmor=reviewed-web-profile \
  alpine:3.21 true
~~~

`reviewed-web-profile` là **tên minh họa**, lệnh sẽ thất bại nếu profile không tồn tại hoặc không được runtime hỗ trợ. **Không tự tạo hay nạp policy vào kernel trên host dùng chung** chỉ để chạy một ví dụ trong bài.

### 5.5. Thường gặp AppArmor denial như thế nào?

Nếu policy từ chối truy cập, ứng dụng có thể thấy `Permission denied`. Audit/kernel log trên host có AppArmor có thể có dòng tương tự:

~~~text
apparmor="DENIED" operation="open" profile="docker-default" name="/some/path" requested_mask="w"
~~~

Đây là **dòng log mô phỏng**, không phải bằng chứng của một cuộc tấn công hay output bảo đảm có trên mọi distro. Cần đối chiếu tên profile, command, đường dẫn, UID/GID, mount và policy cụ thể.

**Không xử lý bằng `chmod 777` theo phản xạ**: file mode có thể cho phép nhưng MAC policy vẫn chặn.

## 6. SELinux: quyết định truy cập dựa trên security labels

**SELinux** là LSM sử dụng cơ chế Mandatory Access Control theo policy, đặc biệt **type enforcement** và các thành phần security context.

Một process có security context; một file/thư mục/socket cũng có thể có security context. SELinux kiểm tra **source label**, **target label**, **object class**, **permission** và policy trước khi cho truy cập.

### 6.1. Một SELinux context gồm những gì?

Dạng khái niệm:

~~~text
SELinux_user : role : type : level/categories
~~~

Ví dụ minh họa:

~~~text
system_u:system_r:container_t:s0:c101,c202
system_u:object_r:container_file_t:s0:c101,c202
~~~

Các tên `container_t`, `container_file_t` và cặp MCS categories là **ví dụ theo một số chính sách container SELinux**, không phải giá trị bắt buộc cho mọi distro/runtime. Labels cụ thể phụ thuộc `container-selinux`, policy version, runtime và cấu hình host.

### 6.2. Type enforcement và MCS

Hai container có thể chạy process với cùng type `container_t` nhưng được cấp **MCS level/categories khác nhau**. Policy có thể dùng những categories này để ngăn container A đọc dữ liệu private của container B dù cả hai thuộc cùng nhóm container processes.

~~~mermaid
flowchart LR
    A["Container A<br/>process: container_t<br/>MCS c101,c202"] --> PA["SELinux policy"]
    B["Container B<br/>process: container_t<br/>MCS c303,c404"] --> PB["SELinux policy"]
    F1["File label<br/>container_file_t + c101,c202"] --> PA
    F2["File label<br/>container_file_t + c303,c404"] --> PB
    PA -->|"Theo policy và DAC"| OKA["A truy cập file A"]
    PA -.->|"MCS/TE có thể từ chối"| F2
    PB -->|"Theo policy và DAC"| OKB["B truy cập file B"]
    PB -.->|"MCS/TE có thể từ chối"| F1
~~~

Sơ đồ không khẳng định **mọi SELinux type** đều mặc nhiên bị cô lập theo cùng quy tắc. Cần xem effective policy và labels thực tế.

### 6.3. SELinux enforcing, permissive và disabled

| Trạng thái | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **Enforcing** | SELinux policy có thể chặn thao tác vi phạm | Hướng đích production khi được hỗ trợ |
| **Permissive** | Ghi nhận nhiều denial nhưng không cưỡng chế tương ứng | Dùng khi điều tra/chuyển đổi có kiểm soát |
| **Disabled** | SELinux không cưỡng chế trên host | Không có lớp MAC này dù tài liệu Compose có `:Z` |

Việc đổi SELinux từ enforcing sang permissive/disabled là thay đổi **security posture của host**, không phải sửa một lỗi ứng dụng cục bộ. Không thực hiện tùy tiện trên host đang vận hành.

### 6.4. Docker dùng SELinux khi nào?

Để dùng container labeling theo SELinux, host phải có SELinux phù hợp, policy hỗ trợ container và Docker daemon/runtime được cấu hình sử dụng SELinux. Trên distro dùng AppArmor nhưng không bật SELinux, việc thêm `:Z` hoặc `label=...` không giúp tự nhiên “bật SELinux”.

**Không mặc định Docker Desktop, rootless Docker, CI VM hoặc Linux distro bất kỳ đều có SELinux enforcement**. Luôn đo trạng thái host và `docker info` trước khi suy luận.

## 7. SELinux bind mounts: :z và :Z

Một trong những lỗi phổ biến khi chạy container trên host SELinux enforcing là:

~~~text
Ứng dụng chạy với UID đúng.
File host chmod/owner trông hợp lệ.
Container vẫn bị Permission denied khi đọc /data/config.
~~~

Nguyên nhân có thể do **SELinux label của host path không phù hợp với container process label**. Docker hỗ trợ hai suffix trong **`-v/--volume` bind mount** để yêu cầu relabel:

| Mount option | Ý nghĩa dự kiến | Cảnh giác |
| --- | --- | --- |
| `:z` | Nhãn được điều chỉnh để nội dung có thể **chia sẻ giữa nhiều containers** theo policy | Không tự giới hạn chỉ một service; phù hợp khi chủ đích chia sẻ |
| `:Z` | Nhãn **private/unshared**, thường dành cho một container cụ thể | Containers khác có MCS khác có thể không đọc được |
| `:ro,z` | Mount read-only và dùng kiểu shared label | Vẫn có thể thay **host SELinux label** |
| `:ro,Z` | Mount read-only và dùng kiểu private label | **Readonly không có nghĩa không relabel host source** |

### 7.1. Ví dụ cấu hình tương đối

~~~bash
# Ví dụ có source path phải được chọn đúng; chỉ dùng trên host SELinux được cấp quyền.
docker run --rm \
  -v "$PWD/demo-container-data:/data:ro,Z" \
  alpine:3.21 cat /data/example.txt
~~~

Đây là mẫu cú pháp, **không chạy nếu chưa tạo thư mục lab và hiểu ảnh hưởng SELinux relabel**. Lệnh sẽ yêu cầu Docker thay SELinux labels của host source cho phù hợp private container context. Nếu không có SELinux hoặc backend không hỗ trợ, hành vi/hiệu lực khác.

**Cảnh báo đặc biệt:** `:z` và `:Z` **thay nhãn của file/thư mục trên chính host**. Điều đó có thể ảnh hưởng quyền truy cập của ứng dụng host và những containers khác **kể cả khi container thí nghiệm đã bị xóa**. Không giả định `docker rm` tự khôi phục nhãn ban đầu.

### 7.2. Không bao giờ relabel tùy tiện thư mục hệ thống

**Tuyệt đối không dùng `:Z` với các mount rộng như `/home`, `/usr`, `/etc` hoặc một thư mục chứa dữ liệu/shared assets đang được ứng dụng khác sử dụng** chỉ để thử nghiệm. Docker Docs cảnh báo relabel system directories bằng `:Z` có thể khiến host không hoạt động đúng và phải sửa nhãn thủ công.

Nếu lab cần thực nghiệm `:Z`, chỉ chọn **thư mục nhỏ, riêng biệt, không có dữ liệu quan trọng**, dưới quản lý của bạn, và hiểu cách phục hồi SELinux context theo policy host. Đừng dùng bind mount từ source code production hoặc secret path thật.

### 7.3. :Z private khác :z shared khi có nhiều container

Nếu hai containers cùng bind mount **cùng host directory** và cả hai dùng `:Z`, lần relabel cho container sau có thể làm container trước **mất quyền MAC** vì private MCS label bị đổi.

Nếu thực sự cần chia sẻ, `:z` có thể phù hợp hơn **khi policy cho phép**, nhưng phải xét thêm DAC, ACL, mount mode read-only, ownership và khả năng ghi đồng thời an toàn.

Dùng `:z` không phải giải pháp để tránh thiết kế authorization; nó chỉ đổi cách SELinux gắn nhãn cho một loại bind mount.

### 7.4. Những giới hạn của :z/:Z

- Đây là **SELinux relabel options**, không phải AppArmor hay seccomp flags.
- **`-v`/short syntax** hỗ trợ `:z`/`:Z`; Docker Engine `--mount` không có tùy chọn relabel tương đương trong tài liệu bind mounts.
- Trên platform không có SELinux, các options có thể **bị bỏ qua**.
- Docker Docs ghi nhận **một số đường triển khai service** có thể bỏ qua SELinux relabel options và cả `:ro`; không suy trực tiếp từ hành vi của `docker run` sang mọi orchestrator/backend.
- Không dùng `:Z` trên volume/source được chia sẻ với container có nhãn khác mà chưa hiểu consequences.
- SELinux relabel không thay Linux file permissions. **Cả label và DAC đều phải cho phép truy cập**.

### 7.5. Named volume không đồng nghĩa tùy ý sửa host labels

Named volumes có lifecycle do Docker quản lý và thường tránh phải gắn chặt source host path vào manifest. Nhưng nếu container bị `Permission denied` trên named volume, vẫn phải xem ownership, user IDs, SELinux labels, volume driver và runtime policy.

Đừng tự thêm `:Z` vào mọi volume mapping để chữa mọi lỗi; cách cấp nhãn đúng tùy loại mount, driver và host.

## 8. Docker CLI: những thuộc tính nào liên quan đến security profiles?

Những nhóm tùy chọn Docker thường gặp:

~~~bash
# Hạn chế capability và cấm tăng đặc quyền qua exec
docker run --rm \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  alpine:3.21 true
~~~

Một số tùy chọn nâng cao cần chính sách đã được duyệt:

~~~text
--security-opt seccomp=/path/to/profile.json
--security-opt apparmor=reviewed-profile
--security-opt label=level:s0:c100,c200
~~~

Chúng **không tự thay thế lẫn nhau**:

- `seccomp=...` điều khiển syscall filtering cho container.
- `apparmor=...` chọn AppArmor profile khi host hỗ trợ.
- `label=...` điều chỉnh SELinux labeling khi enabled và policy phù hợp.
- `--cap-drop` giảm Linux capabilities; đó là cơ chế **khác seccomp và MAC**.
- `no-new-privileges` ngăn nâng đặc quyền qua những con đường exec phù hợp, không phải bộ lọc syscalls hay nhãn file.

### 8.1. Cần tránh các cấu hình vô tình gỡ bỏ phòng thủ

Các cấu hình như `--privileged`, `--security-opt seccomp=unconfined`, `--security-opt apparmor=unconfined` hoặc `--security-opt label=disable` có thể làm giảm đáng kể ranh giới bảo mật.

**Chỉ xem chúng như các trường hợp phải đánh giá rủi ro; không chạy chúng trong lab của bài.** `--privileged` còn có tác động rộng hơn đối với capabilities, device access và confinement, nên càng không nên dùng như mẹo chẩn đoán thường quy.

### 8.2. Default protections không giống nhau ở mọi host

Docker Engine có thể chạy trên Linux native, Docker Desktop VM, rootless setup và các distro có kernel, LSM, default profiles khác nhau. Vì vậy `docker run alpine true` thành công **không chứng minh** seccomp, AppArmor và SELinux đều đã được áp dụng.

Phải đối chiếu **Docker Security Options**, kernel/LSM status, container inspect và audit logs.

## 9. Thực hành an toàn: quan sát bảo vệ hiện có

Mục tiêu lab là **quan sát và so sánh bằng chứng**, không tắt seccomp/LSM, không nạp host policy, không chạy container privileged, không sửa file hệ thống.

**Điều kiện:**

- Linux Docker Engine hoặc Docker Desktop/VM tương ứng.
- Quyền dùng Docker CLI, có thể pull `alpine:3.21`.
- Không dùng host/shared production nếu không được phép.
- Chọn tên lab `security-lab-006`; nếu trùng container có sẵn, đổi tên nhất quán.
- Lệnh Bash/Linux/macOS/WSL; nếu ở PowerShell, chỉnh quote theo shell.

### 9.1. Kiểm tra Docker context và security options

~~~bash
docker context show
docker version
docker info --format '{{json .SecurityOptions}}'

docker ps -a --filter name=security-lab-006
~~~

Trường `.SecurityOptions` có thể cho biết những cơ chế Engine báo đang sử dụng, ví dụ seccomp, AppArmor, SELinux, rootless hoặc user namespaces tùy backend.

**Không suy “không thấy tên trong một output” là cơ chế hoàn toàn không có trong kernel**. Hãy kiểm tra `docker info` toàn bộ, daemon version, cấu hình host và các công cụ LSM tương ứng.

### 9.2. Chạy một container với least-privilege flags

~~~bash
docker run -d \
  --name security-lab-006 \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,nosuid,noexec,size=16m,mode=1777 \
  --pids-limit=64 \
  alpine:3.21 \
  sleep 3600
~~~

Giải thích:

- `--user 10001:10001`: tiến trình chạy với UID/GID không phải root.
- `--cap-drop=ALL`: bỏ Linux capabilities được cấp ở runtime.
- `no-new-privileges`: tránh khả năng nâng quyền qua những cách exec tương ứng.
- `--read-only`: root filesystem read-only; không thể ghi tùy ý vào root layer.
- `--tmpfs /tmp:...`: cấp chỗ ghi tạm có giới hạn và không yêu cầu ghi root filesystem.
- `--pids-limit=64`: giới hạn số process/task theo cgroup hỗ trợ, giảm ảnh hưởng fork bomb.
- `sleep 3600`: không sinh CPU load; giữ container tồn tại để inspect.

Đây là **thí nghiệm least privilege**, không chứng minh app bất kỳ cũng chạy được dưới toàn bộ các giới hạn. Ví dụ một server cần ghi cache, bind privileged port, debug tracer hoặc tạo nhiều threads có thể cần điều chỉnh có căn cứ.

### 9.3. Kiểm tra PID 1 và kernel Seccomp mode

~~~bash
docker exec security-lab-006 \
  sh -c 'id; grep "^Seccomp:" /proc/self/status; grep "^NoNewPrivs:" /proc/self/status'
~~~

Trên Linux host có seccomp filter, dòng `Seccomp:` có thể là:

~~~text
Seccomp: 2
NoNewPrivs: 1
~~~

Trong `/proc/self/status`, `Seccomp: 2` thường nghĩa là tiến trình hiện đang trong **filter mode**; nó **không tiết lộ profile JSON nào đang được áp** hoặc những syscalls cụ thể được phép. `NoNewPrivs: 1` phản ánh cờ tương ứng trên tiến trình.

Khi hệ thống có AppArmor/SELinux hoặc LSM stacking, `/proc/self/attr/current` có thể cho thông tin context/profile theo LSM và cách kernel cấu hình, nhưng **không nên coi một file này là bằng chứng đầy đủ cho tất cả LSM**.

### 9.4. Kiểm tra Docker inspect

~~~bash
docker inspect security-lab-006 \
  --format 'AppArmor={{.AppArmorProfile}}'

docker inspect security-lab-006 \
  --format 'ProcessLabel={{.ProcessLabel}} MountLabel={{.MountLabel}}'

docker inspect security-lab-006 \
  --format 'SecurityOpt={{json .HostConfig.SecurityOpt}}'

docker inspect security-lab-006 \
  --format 'User={{.Config.User}} CapDrop={{json .HostConfig.CapDrop}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'
~~~

Diễn giải:

- `.AppArmorProfile` có thể là `docker-default` trên host có AppArmor hỗ trợ, hoặc rỗng/trạng thái khác.
- `.ProcessLabel`/`.MountLabel` có thể chứa SELinux contexts khi daemon đã bật SELinux labeling, hoặc rỗng.
- `.HostConfig.SecurityOpt` cho biết một số tùy chọn được yêu cầu khi tạo container; **không phải mọi bảo vệ mặc định đều nhất thiết hiện ở đó**.
- `.Config.User`, `.HostConfig.CapDrop`, `.HostConfig.ReadonlyRootfs` là các cấu hình bổ sung.

**Không kết luận default seccomp đang bị tắt chỉ vì `SecurityOpt` không hiển thị một path JSON**. Kết hợp `/proc`, `docker info` và hồ sơ runtime.

### 9.5. Kiểm tra tmpfs ghi được và root filesystem không ghi được

~~~bash
docker exec security-lab-006 \
  sh -c 'touch /tmp/probe && test -f /tmp/probe && echo "tmpfs writable"'

docker exec security-lab-006 \
  sh -c 'touch /etc/probe'
~~~

Lệnh thứ hai **dự kiến thất bại** do root filesystem read-only và quyền tiến trình, không nhất thiết do AppArmor hay SELinux. Đây là bài học: một kết quả `Permission denied` hoặc `Read-only file system` cần được phân loại trước khi gán nguyên nhân cho LSM.

### 9.6. Dọn đúng container của lab

~~~bash
docker rm -f security-lab-006
~~~

Chỉ xóa container đã tạo trong phần này. Không dùng `docker system prune`, không sửa kernel sysctl, không bật `--privileged` và không tắt AppArmor/SELinux trên host.

## 10. Quan sát AppArmor và SELinux trên host khi có quyền

Các công cụ dưới đây **không được đảm bảo tồn tại trên mọi host**. Chỉ dùng khi bạn được quyền truy cập Linux host/VM thật, biết rõ distro và bộ công cụ bảo mật.

### 10.1. AppArmor: trạng thái profile

~~~bash
# Chạy trên Linux host hỗ trợ AppArmor
aa-status
~~~

Nếu cần đọc log kernel/audit và có quyền:

~~~bash
journalctl -k --since "10 minutes ago"
~~~

Tìm những dòng liên quan `apparmor="DENIED"`, tên profile và operation. Không phải mọi distro đưa log vào journald theo cùng cách; có host cần `dmesg` hoặc audit subsystem.

**Không chạy thao tác tải/gỡ AppArmor profile hoặc chuyển complain/enforce ở cấp host khi chưa có quyền**. Điều đó có thể làm thay đổi bảo vệ của nhiều workloads, không riêng container đang học.

### 10.2. SELinux: enforcement và labels

~~~bash
# Linux host có SELinux tools
getenforce
sestatus
~~~

Khi có quyền và các công cụ hỗ trợ:

~~~bash
ls -Zd /path/to/lab-directory
ps -eZ
~~~

`/path/to/lab-directory` là placeholder cho **một thư mục lab đã biết**, không phải chỉ thị đọc toàn bộ file host. `ls -Z` và `ps -Z` giúp thấy SELinux labels khi hệ thống hỗ trợ.

Để điều tra AVC trên host:

~~~bash
ausearch -m AVC,USER_AVC -ts recent
~~~

`ausearch` đòi audit tooling và quyền phù hợp. Nếu không có, có thể kiểm tra các kernel/audit logs được chính sách host cho phép. Đừng khẳng định không có SELinux denial chỉ vì một command không tìm thấy log: audit rules, rate limiting, logging backend và access permissions có thể khác nhau.

### 10.3. Cần so nhiều dữ liệu cùng một thời điểm

| Cần kiểm tra | Dữ liệu gợi ý | Vì sao |
| --- | --- | --- |
| Host có AppArmor không? | `aa-status`, `docker info` | Biết profile có cơ hội được áp không |
| AppArmor profile container là gì? | `docker inspect .AppArmorProfile` | Không nhầm daemon profile với container profile |
| Host có SELinux enforcing không? | `getenforce`, `sestatus` | Biết policy có thật sự chặn không |
| SELinux process label là gì? | `docker inspect .ProcessLabel`, `ps -Z` khi phù hợp | Nhận diện domain/MCS |
| Host source label là gì? | `ls -Z` trên **đúng source path** | Tìm sai nhãn bind mount |
| Seccomp filter bật không? | `/proc/.../status`, `docker info` | Quan sát filter mode |
| Một syscall hoặc path bị chặn? | Exit code/errno, audit/kernel logs | Xác định cơ chế thay vì đoán |

## 11. Thực hành SELinux bind mount có điều kiện

**Không thực hiện mục này trên host không có SELinux hoặc chưa được chủ host cho phép thay labels.** Các lệnh minh họa có thể thay security context của host file. Nếu học trên Docker Desktop hoặc distro mặc định không bật SELinux, chỉ đọc để hiểu cú pháp và hậu quả.

### 11.1. Chọn thư mục dữ liệu giả riêng

Trên một host Linux SELinux enforcing dành cho lab, trong **thư mục an toàn do người học sở hữu**, có thể tạo dữ liệu giả:

~~~bash
mkdir -p ./selinux-lab-data
printf 'hello-from-private-lab\n' > ./selinux-lab-data/hello.txt
~~~

**Dừng nếu directory này đã tồn tại và chứa dữ liệu khác.** Không tái sử dụng `/home`, `/usr`, `/etc`, secret/config nguồn của production, hoặc thư mục chia sẻ cho nhiều services.

### 11.2. Đọc label trước khi mount

~~~bash
ls -Zd ./selinux-lab-data
ls -Z ./selinux-lab-data/hello.txt
~~~

Ghi lại context gốc trong sổ thực hành; không tự sửa label bằng `chcon` hoặc `restorecon` khi chưa hiểu policy/đường dẫn. Nếu không có `ls -Z` hoặc SELinux disabled, lab relabel không chứng minh hành vi SELinux.

### 11.3. Mẫu mount private và read-only

~~~bash
docker run --rm \
  -v "$PWD/selinux-lab-data:/data:ro,Z" \
  alpine:3.21 \
  cat /data/hello.txt
~~~

Kết quả mong đợi khi host hỗ trợ SELinux labeling và source được chuẩn bị đúng:

~~~text
hello-from-private-lab
~~~

Nhưng **chỉ có đọc thành công không đủ chứng minh SELinux đang enforcing**. Cần kiểm tra `getenforce`, `docker info`, process labels và file labels.

### 11.4. Đọc nhãn sau khi container đã thoát

~~~bash
ls -Zd ./selinux-lab-data
ls -Z ./selinux-lab-data/hello.txt
~~~

Nhãn có thể thay đổi so với ban đầu. **Container đã thoát không làm nhãn host tự trở về mặc định.** Phương án phục hồi context phải theo chính sách SELinux và owner của host; không chạy một lệnh recursive relabel vô điều kiện trên thư mục tùy ý.

### 11.5. Vì sao không thử :Z trên cùng thư mục với hai container?

Private relabel có thể đổi MCS label cho container sau, làm container trước không truy cập được. Thực nghiệm này không cần thiết để chứng minh khác biệt và có thể ảnh hưởng services đang dùng source path. Bài chỉ giải thích cơ chế bằng mô hình, không khuyến khích dựng xung đột label trên host dùng chung.

## 12. Compose: áp giới hạn bổ sung mà không tắt LSM

Có thể bắt đầu từ Compose service nhỏ để quan sát chính sách least privilege **kết hợp với** default seccomp/LSM của host:

~~~yaml
services:
  security-demo:
    image: alpine:3.21
    user: "10001:10001"
    command: ["sh", "-c", "id; grep '^Seccomp:' /proc/self/status; sleep 3600"]
    cap_drop:
      - ALL
    security_opt:
      - "no-new-privileges:true"
    read_only: true
    tmpfs:
      - "/tmp:rw,nosuid,noexec,size=16m,mode=1777"
    pids_limit: 64
~~~

Cấu hình này **không chỉ định custom seccomp/AppArmor/SELinux profile**. Nó để host/Engine sử dụng những mặc định đang có và bổ sung:

- `user` non-root.
- `cap_drop` tối thiểu.
- `no-new-privileges`.
- Root filesystem read-only.
- Tmpfs tạm cho việc ghi.
- PIDs limit để hạn chế tạo nhiều tasks.

### 12.1. Kiểm tra cấu hình Compose trước khi chạy

~~~bash
docker compose config --quiet
docker compose config
~~~

Lệnh `config` chỉ kiểm tra mô hình đã giải quyết, không chứng minh AppArmor hay SELinux đang enforcing. Nếu cần chạy lab:

~~~bash
docker compose up -d security-demo
docker compose ps
docker compose logs --tail 30 security-demo

docker inspect "$(docker compose ps -q security-demo)" \
  --format 'AppArmor={{.AppArmorProfile}} ProcessLabel={{.ProcessLabel}} SecurityOpt={{json .HostConfig.SecurityOpt}}'
~~~

Lệnh dùng Bash `$(...)`; trên PowerShell có thể lấy container ID bằng biến trước. Khi dọn:

~~~bash
docker compose down
~~~

Chỉ dùng trong project thử nghiệm, không thêm `--volumes` nếu có dữ liệu cần giữ.

### 12.2. Khi cần custom security_opt

Một file Compose có thể có:

~~~yaml
services:
  app:
    image: example/app:1.0
    security_opt:
      - "seccomp=/path/to/reviewed-profile.json"
      - "apparmor=reviewed-web-profile"
~~~

Đây là **mẫu dành cho một host có đúng hỗ trợ và policy đã triển khai**, không phải Compose stack runnable độc lập. Trên host SELinux thường không có AppArmor profile cùng tên. Không copy nguyên ví dụ sang Docker Desktop, Windows-native containers hoặc CI runner mà chưa kiểm tra môi trường.

Trong production, nên quản trị security profiles dưới dạng artifact có version, review, kiểm thử compatibility, rollout và rollback; thay đổi profile cũng là **một thay đổi quyền của ứng dụng**.

### 12.3. SELinux labeling và Compose volumes

Với một bind mount trên host SELinux, Compose có thể khai báo short syntax chứa suffix:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["cat", "/data/hello.txt"]
    volumes:
      - "./selinux-lab-data:/data:ro,Z"
~~~

Tuy nhiên, **đừng coi cùng một YAML được áp dụng y hệt trên mọi Compose backend hoặc Docker services**. Phải kiểm tra SELinux support, Compose/runtime version, source path, labels thực tế và cảnh báo về relabel host path. Không dùng suffix này trên directories lớn hoặc có dữ liệu thật.

## 13. Những giới hạn và điểm giao thoa quan trọng

### 13.1. Seccomp không thay AppArmor/SELinux

Nếu một process được phép gọi `openat`, seccomp không tự quyết định nó được đọc mọi file. AppArmor hoặc SELinux cùng DAC có thể chặn việc mở một path/object cụ thể.

Ngược lại, một AppArmor profile cho phép đọc `/app/config` không có nghĩa process được thực hiện mọi syscall đặc biệt. Seccomp và Linux capabilities vẫn có thể hạn chế.

### 13.2. AppArmor và SELinux không tự thay quyền file

Khi `ls -l` cho thấy file mode `0600` owner root, process chạy UID 10001 chưa chắc có quyền đọc dù SELinux label “đúng”. Khi file mode cho phép nhưng SELinux label sai, nó vẫn có thể bị chặn.

**Permission = kết quả tổng hợp các ràng buộc**, không phải một bit quyền.

### 13.3. Linux root trong container không mặc nhiên toàn quyền host

Docker có thể chạy process UID 0 trong container, nhưng namespaces, capability bounding set, seccomp, LSM và mounts vẫn giới hạn hành vi. Tuy vậy, chạy UID 0 không cần thiết vẫn tăng rủi ro khi ứng dụng bị khai thác.

Ưu tiên **USER không phải root**, giảm capabilities và bảo vệ host socket/paths. Cũng không được coi UID 10001 tự bảo đảm an toàn nếu container được cấp bind mounts, devices hay network access quá rộng.

### 13.4. Privileged có thể phá nhiều lớp bảo vệ cùng lúc

`--privileged` có tác động rộng, có thể mở rộng capabilities, devices và làm giảm confinement tùy Engine/runtime. Không dùng nó chỉ để sửa:

- Permission denied khi ghi vào bind mount.
- App không bind được cổng hoặc sai network.
- Một syscall không được phép.
- SELinux AVC denial.
- Tool debug thiếu quyền.

Thay vào đó, xác định **quyền tối thiểu cần thiết** rồi điều chỉnh một cơ chế theo policy được duyệt.

### 13.5. Kernel, distro và Docker versions đều quan trọng

Một container image `alpine:3.21` không quyết định kernel security policy. Kernel và LSM chủ yếu thuộc host/VM. Cùng image chạy trên hai hosts có thể khác nhau vì:

- AppArmor enabled vs SELinux enforcing vs không có LSM tương ứng.
- Docker daemon/runtime/rootless settings.
- Kernel version, syscall availability, seccomp profile version.
- Host bind mounts và SELinux labels.
- User namespaces và capabilities.
- Chính sách tổ chức, audit và security agent.

Vì thế, **“works on my laptop” không chứng minh policy production là đúng hoặc quá chặt**. Cần kiểm thử trên môi trường giống production về kernel/LSM và cấu hình.

## 14. Chẩn đoán một Permission denied đúng cách

Không có một thông báo `Permission denied` đủ để khẳng định nguyên nhân là seccomp, AppArmor hay SELinux.

~~~mermaid
flowchart TD
    START["Ứng dụng bị EPERM / EACCES"] --> OP{"Thao tác nào thất bại?"}
    OP -->|"Syscall nhạy cảm"| SC["Kiểm tra seccomp filter,<br/>capabilities, kernel audit"]
    OP -->|"File / socket / mount"| FS["Kiểm tra DAC, mount RO/RW,<br/>AppArmor/SELinux labels"]
    SC --> LOG["Audit logs + runtime config"]
    FS --> LOG
    LOG --> AA{"AppArmor DENIED?"}
    AA -->|Có| AP["Đọc profile + path + permission"]
    AA -->|Không| SE{"SELinux AVC denied?"}
    SE -->|Có| SEL["Đọc source/target labels,<br/>class, permission, policy"]
    SE -->|Không| C{"Seccomp event / errno,<br/>capabilities hoặc DAC?"}
    C -->|Có| FIX["Chỉnh quyền/profile nhỏ nhất cần thiết"]
    C -->|Chưa rõ| MORE["Thu thêm trace/log với quyền phù hợp"]
    AP --> FIX
    SEL --> FIX
    FIX --> TEST["Test chức năng + kiểm tra<br/>security posture còn nguyên"]
~~~

Sơ đồ là **quy trình phân loại ban đầu**, không phải thuật toán kết luận chắc chắn. Audit có thể bị giới hạn quyền, tắt, rate-limited hoặc không được thu thập đầy đủ.

### 14.1. Triệu chứng và hướng điều tra

| Triệu chứng | Cơ chế có thể liên quan | Cách xác minh |
| --- | --- | --- |
| `Operation not permitted` khi gọi syscall lạ | seccomp, capabilities, kernel policy | Xem syscall, `Seccomp` mode, audit, capability set |
| AppArmor log `apparmor="DENIED"` | AppArmor profile | Xem profile, path, operation và requested_mask |
| SELinux log `avc: denied` | SELinux TE/MCS | Xem scontext/tcontext/tclass/perms và label thực |
| File mode cho phép nhưng container không đọc được bind mount | SELinux/AppArmor, mount RO, namespace | Inspect mounts, labels, policy, UID/GID |
| File dùng `:Z` container thứ hai không đọc được | SELinux private relabel/MCS | Xem ai relabel source cuối, contexts |
| `chmod 777` vẫn lỗi | MAC policy hoặc mount read-only | Đừng mở DAC rộng; xem audit/mount |
| `Seccomp: 2` nhưng process vẫn gọi một syscall thành công | Profile cho phép syscall đó | Xem profile/rules và hành vi thực |
| `Seccomp: 2`, app lỗi một syscall | Không chứng minh seccomp là nguyên nhân | Xem capabilities, LSM, errno/audit |
| AppArmor profile rỗng ở Docker inspect | Host/runtime không áp hoặc không hỗ trợ AppArmor theo cấu hình | `docker info`, `aa-status` |
| ProcessLabel rỗng | SELinux container labeling chưa áp hoặc không hỗ trợ | `getenforce`, daemon options, policy |
| `:z`/`:Z` không có tác dụng | Không có SELinux, backend/driver không hỗ trợ | Kiểm tra host/runtime và cách mount |
| App được chạy khi dùng privileged nhưng không bình thường | Một/nhiều lớp hạn chế bị nới | Thu bằng chứng và thu hẹp quyền, **không giữ privileged** |
| Container có non-root nhưng đọc được dữ liệu nhạy cảm | Bind mount/file permissions hoặc policy cấp quá rộng | Rà lại mounts, UID/GID, secrets và access |
| CI chạy được nhưng production bị deny | Kernel/LSM/default profile khác nhau | So `docker info`, kernel, distro, profiles |

### 14.2. Checklist lệnh read-only

~~~bash
# 1. Chắc chắn đang nhắm đúng Docker daemon
docker context show
docker info --format '{{json .SecurityOptions}}'

# 2. Kiểm tra container security settings
docker inspect TEN_CONTAINER \
  --format 'AppArmor={{.AppArmorProfile}} ProcessLabel={{.ProcessLabel}} MountLabel={{.MountLabel}}'

docker inspect TEN_CONTAINER \
  --format 'SecurityOpt={{json .HostConfig.SecurityOpt}} CapAdd={{json .HostConfig.CapAdd}} CapDrop={{json .HostConfig.CapDrop}}'

docker inspect TEN_CONTAINER \
  --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'

docker inspect TEN_CONTAINER \
  --format 'Mounts={{json .Mounts}}'

# 3. Kiểm tra tiến trình/container logs
docker logs --tail 100 TEN_CONTAINER
~~~

Thay `TEN_CONTAINER` bằng tên/ID thực. `docker inspect .Mounts` có thể hiển thị **source host paths**, cần bảo vệ output nếu môi trường có dữ liệu nhạy cảm.

Trong container có shell và procfs phù hợp:

~~~bash
docker exec TEN_CONTAINER \
  sh -c 'grep "^Seccomp:" /proc/self/status; grep "^NoNewPrivs:" /proc/self/status'
~~~

Với image `scratch`/distroless không có shell, không dùng `docker exec sh` rồi kết luận bảo mật không hoạt động. Dùng app-provided diagnostics, `docker inspect`, host audit hoặc công cụ debug được cấp quyền.

### 14.3. Sửa sau khi xác định root cause

- **Thiếu file permissions (DAC):** đặt UID/GID, ACL hoặc ownership cho đúng source và service; không mặc định `chmod 777`.
- **Mount read-only:** xác định ứng dụng có cần ghi hay đang ghi nhầm path; tạo riêng writable volume/tmpfs theo least privilege.
- **AppArmor denial:** xem profile/path, điều chỉnh rule hẹp và nạp policy theo quy trình quản trị.
- **SELinux denial:** xác nhận source/target labels và policy; với bind mount nhỏ có thể xem cách relabel hợp lệ, không relabel hệ thống.
- **Seccomp denial:** kiểm tra syscall/version và cập nhật app hoặc profile **được duyệt**.
- **Thiếu Linux capability:** chỉ cấp thêm capability tối thiểu khi thật sự cần và đã review.
- **Host/platform khác:** giải quyết tương thích kernel/runtime, đừng tắt controls để “giống máy dev”.

Sau mỗi thay đổi, chạy lại **test chức năng** và **test security regression** để chắc chắn không mở rộng đặc quyền ngoài mục tiêu.

## 15. Thiết kế security baseline cho ứng dụng web container

Một runtime baseline tốt thường kết hợp nhiều lớp:

~~~text
Image đã được kiểm chứng
       |
       v
User không phải root + quyền file tối thiểu
       |
       v
Không privileged, drop capabilities không cần
       |
       v
Default seccomp + LSM enforcement theo host
       |
       v
Read-only root filesystem + writable mounts hạn chế
       |
       v
Network segmentation + chỉ publish port cần thiết
       |
       v
Runtime secrets + TLS/auth + logging/monitoring
~~~

### 15.1. Bắt đầu từ nhu cầu thực tế của ứng dụng

Ví dụ một HTTP API chỉ cần bind TCP port `8080`, đọc config và ghi cache tạm:

- Dùng UID không phải root và port không đặc quyền.
- Không cần `CAP_SYS_ADMIN`, `CAP_NET_ADMIN` hay `--privileged`.
- Root filesystem có thể read-only; cấp `/tmp` bằng tmpfs nếu app cần.
- Volume/config file mount read-only khi không cần ghi.
- Giữ default seccomp và LSM profile trên host phù hợp.
- Chỉ publish ingress cần thiết; backend dùng DNS/network nội bộ.
- Secrets không được `COPY` vào image hoặc in vào logs.

**Đây là hướng thiết kế, không phải lời cam kết mọi framework chạy được với `--cap-drop=ALL`.** Một ứng dụng có JIT, tracing, native extension, sandbox riêng hoặc filesystem needs đặc biệt có thể cần quy tắc hẹp khác. Đo thực tế trên môi trường tương đương production.

### 15.2. Không đồng nhất container security với image supply-chain security

Seccomp/AppArmor/SELinux kiểm soát **hành vi khi chạy**; chúng không chứng minh image không chứa mã độc, image dependency không lỗi, secret chưa lộ hoặc registry artifact đáng tin.

Trong pipeline cần thêm:

- Dockerfile/BuildKit build secrets đúng cách.
- Image digest pinning khi cần tái lập.
- Scan lỗ hổng, SBOM và provenance/signature theo chính sách.
- Kiểm soát quyền push/pull của registry.
- Không build bằng root/privileged nếu không cần.
- Cập nhật kernel, container runtime và policy mặc định.
- Runtime logging/audit, alerting và incident response.

### 15.3. Tài nguyên, healthcheck và bảo mật liên quan với nhau

Một app bị CPU throttling hoặc OOM có thể timeout và bị đánh dấu unhealthy dù không có security denial. Ngược lại, app có `Permission denied` do SELinux cũng có thể fail healthcheck.

**Không gán mọi unhealthy cho resource limit, cũng không gán mọi syscall error cho seccomp.** Thu thập logs, health, resource metrics và audit events cùng thời điểm.

## 16. Những tình huống ra quyết định

### 16.1. Web app không ghi được file vào bind mount

**Không nên làm ngay:** tắt SELinux hoặc dùng `:Z` trên toàn bộ `/home`.

**Cách tiếp cận:** kiểm tra `.Mounts`, read-only flag, UID/GID và mode của source. Nếu host SELinux enforcing, xem `ls -Z`, process context, AVC logs. Chỉ khi xác nhận label là nguyên nhân mới dùng cơ chế relabel/volume policy phù hợp cho **thư mục nhỏ đã được kiểm soát**, có kế hoạch phục hồi labels.

### 16.2. Một thư viện mới cần syscall bị từ chối

**Không nên làm ngay:** `seccomp=unconfined` cho production.

**Cách tiếp cận:** xác định syscall, platform architecture và Engine version; xem default seccomp profile, kernel change, capabilities và LSM. Ưu tiên cập nhật application/library theo phiên bản được hỗ trợ; nếu cần custom profile, mở đúng syscall/argument có chứng cứ, review và test regressions.

### 16.3. AppArmor chặn đọc một file

**Không nên làm ngay:** chạy container privileged hoặc đặt toàn bộ AppArmor ở complain mode trên host.

**Cách tiếp cận:** đọc profile name, operation/path/mask trong audit logs; xác định ứng dụng có thật sự cần file không. Nếu không cần thì sửa app/path/mount. Nếu cần, chỉnh **quy tắc nhỏ nhất** của profile tùy chỉnh, không gỡ toàn bộ default confinement.

### 16.4. Hai containers cần chia sẻ dữ liệu trên host SELinux

**Không nên làm ngay:** gắn cùng thư mục qua `:Z` ở cả hai container.

**Cách tiếp cận:** xem requirement chia sẻ/read-write, DAC, locking và SELinux labeling. Với host bind mounts, `:z` có thể phù hợp hơn private `:Z` trong một số trường hợp, nhưng vẫn **relabel host path** và phải phù hợp chính sách. Named volume hoặc storage backend chuyên dụng đôi khi là kiến trúc dễ quản lý hơn.

### 16.5. Lệnh debug bị từ chối nhưng app chính vẫn ổn

**Không nên làm ngay:** tăng quyền toàn bộ container lâu dài chỉ để chạy `strace`/mount/debugger.

**Cách tiếp cận:** dùng cơ chế debug chuyên dụng đã được tổ chức cho phép, theo nguyên tắc least privilege, có nhật ký/audit. Quyền `CAP_SYS_PTRACE`, `SYS_ADMIN`, seccomp và LSM đều có thể ảnh hưởng đến debug; không biến ngoại lệ debug thành runtime default của app.

## 17. Câu hỏi tự kiểm tra

1. **seccomp giới hạn gì?** Những system calls và dạng tham số mà process có thể thực hiện.
2. **AppArmor thuộc loại cơ chế nào?** LSM áp profile MAC đối với hành vi process, thường bao gồm path-based file access.
3. **SELinux quyết định quyền dựa trên gì?** Security contexts/labels, object classes, permissions và policy, đặc biệt type enforcement.
4. **Cả ba có thay thế namespace isolation không?** Không; chúng bổ sung.
5. **`Seccomp: 2` trong `/proc/self/status` nghĩa gì?** Process đang dùng seccomp filter mode, không nói chính xác profile JSON.
6. **`EPERM` có chứng minh seccomp chặn không?** Không; cũng có thể do capabilities, DAC, LSM hoặc kernel.
7. **`SCMP_ACT_ERRNO` có ý nghĩa gì?** Syscall được bộ lọc từ chối và trả lỗi theo action.
8. **Seccomp có lọc theo path string chính xác như SELinux/AppArmor không?** Không theo kiểu MAC path/label; phạm vi chủ yếu là syscall và arguments.
9. **`docker-default` là profile AppArmor của daemon hay container?** Profile của container processes.
10. **Docker host không hỗ trợ AppArmor thì có thể giả định `docker-default` vẫn bảo vệ?** Không.
11. **AppArmor enforce khác complain ở đâu?** Enforce có thể chặn; complain phục vụ ghi nhận/theo dõi theo semantics policy.
12. **AppArmor log `apparmor="DENIED"` là gì?** Bằng chứng khả dĩ của một AppArmor policy denial.
13. **SELinux context có những phần nào?** User, role, type và level/categories.
14. **MCS categories có thể dùng vào việc gì?** Phân biệt cô lập dữ liệu giữa container instances theo policy.
15. **`getenforce` trả Disabled có nghĩa `:Z` tự kích hoạt SELinux không?** Không.
16. **`:z` khác `:Z` ở đâu?** Shared vs private relabel semantics cho bind mount.
17. **`:Z` có ảnh hưởng SELinux label trên host source không?** Có thể; nó chủ đích yêu cầu relabel file host.
18. **Dùng `:Z` với `/home` có an toàn không?** Không; có nguy cơ làm hỏng quyền host nghiêm trọng.
19. **Hai containers cùng dùng `:Z` trên một host path có thể gặp gì?** Container sau relabel khiến container trước không còn quyền MCS phù hợp.
20. **`chmod 777` có đảm bảo vượt SELinux/AppArmor không?** Không.
21. **`--read-only` có thay seccomp không?** Không; nó tác động root filesystem mount write semantics.
22. **`--cap-drop=ALL` có tắt LSM không?** Không; giảm Linux capabilities.
23. **`no-new-privileges` có phải seccomp profile không?** Không; đây là một bảo vệ bổ sung.
24. **`--privileged` có nên dùng để chữa Permission denied chung chung không?** Không; nới nhiều quyền và ranh giới bảo mật.
25. **Một container chạy UID 10001 có miễn nhiễm container escape không?** Không; còn kernel, image và nhiều quyền khác.
26. **Một image giống nhau chạy trên hai hosts có thể bị deny khác nhau không?** Có; vì kernel, LSM, labels và policy khác.
27. **`docker inspect .HostConfig.SecurityOpt` có luôn liệt kê profile mặc định không?** Không nhất thiết.
28. **Nếu không có `aa-status` trên host, điều đó có chắc AppArmor không tồn tại không?** Không; cần xem kernel/daemon/policy.
29. **Khi thấy AVC denial, phải kiểm tra những gì?** Source/target labels, class, permission, effective policy và quyền DAC.
30. **Khi thấy seccomp syscall denial, điều chỉnh theo cách nào?** Định danh syscall, kiểm tra phiên bản/runtime và mở quy tắc hẹp đã review nếu thật sự cần.
31. **Compose `security_opt` có tự tạo AppArmor profile tùy chỉnh không?** Không; profile phải tồn tại trên host/runtime.
32. **Seccomp có thay thế kiểm soát secrets trong image không?** Không.
33. **Một container healthy có nghĩa profile bảo mật đã đúng không?** Không; healthcheck thường chỉ đo một phần chức năng.
34. **Tại sao audit logs và Docker inspect phải được đọc cùng nhau?** Inspect cho cấu hình, audit giúp thấy thao tác nào bị policy từ chối.
35. **Nguyên tắc khi xử lý denial là gì?** Giữ default protections, xác định đúng lớp chặn và chỉ cấp quyền tối thiểu có kiểm chứng.

## 18. Tài liệu tham khảo

- [Docker Docs – Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/): default profile, syscall filtering, custom seccomp.
- [Docker Docs – AppArmor security profiles](https://docs.docker.com/engine/security/apparmor/): `docker-default`, tùy chỉnh profile và kiểm tra AppArmor.
- [Docker Docs – SELinux security for Docker](https://docs.docker.com/engine/security/selinux/): SELinux container security và daemon/policy.
- [Docker Docs – Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): SELinux relabel `:z`/`:Z`, cảnh báo thay host labels.
- [Docker Docs – docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--security-opt`, capabilities, user, readonly rootfs và tmpfs.
- [Docker Docs – Docker Engine security](https://docs.docker.com/engine/security/): capabilities, namespaces, least privilege và ranh giới bảo vệ.
- [Docker Docs – Compose security_opt](https://docs.docker.com/reference/compose-file/services/#security_opt): giới hạn quyền tại service.
- [Docker Docs – Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/): bind options và platform limitations.
- [Linux kernel – Seccomp BPF](https://www.kernel.org/doc/html/latest/userspace-api/seccomp_filter.html): seccomp filter semantics.
- [Linux kernel – AppArmor](https://docs.kernel.org/admin-guide/LSM/apparmor.html): Linux Security Module và AppArmor.
- [SELinux Project](https://selinuxproject.org/): security contexts, policy và type enforcement.

**Mô hình ghi nhớ:** **seccomp lọc cửa vào kernel theo syscall**, **AppArmor giới hạn hành vi process theo profile, nổi bật là quy tắc path-based**, còn **SELinux dùng nhãn process/object và policy MAC** để quyết định quyền. Docker có thể cung cấp default seccomp và `docker-default` AppArmor trên host phù hợp, hoặc SELinux labeling khi daemon/host được cấu hình. **`Permission denied` không cho biết ngay lớp nào đã chặn**: hãy xác minh `docker info`, `docker inspect`, `/proc`, labels và audit logs. Không tắt seccomp/LSM, không dùng `--privileged`, không relabel `:Z` bừa bãi; chỉ sửa quy tắc nhỏ nhất và kiểm tra cả chức năng lẫn security posture.
