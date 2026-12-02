# Process privilege giảm: giảm quyền tiến trình để hạn chế hậu quả OS command injection

Một ứng dụng có thể cần gọi chương trình hệ điều hành để tạo thumbnail, xử lý tài liệu, nén tệp, quét nội dung hoặc chạy một tiện ích đã được kiểm soát. Nếu dữ liệu không tin cậy bị ghép thành shell command hoặc được diễn giải như đối số điều khiển chương trình, kẻ tấn công có thể tác động đến những hành động mà tiến trình con thực hiện.

**Giảm đặc quyền tiến trình** (process privilege reduction, privilege minimization, least privilege) là nguyên tắc chỉ cấp cho tiến trình **những quyền tối thiểu cần để hoàn thành một tác vụ**, trong phạm vi tài nguyên và thời gian cần thiết. Đối với **OS command injection**, đây là lớp **giảm thiểu tác động**: nếu lỗi injection vẫn xảy ra, tiến trình bị ảnh hưởng không nên mặc nhiên được đọc toàn bộ bí mật, ghi lên mã nguồn, truy cập database quản trị, thay đổi cấu hình máy hoặc điều khiển các dịch vụ khác.

**Điểm quan trọng:** chạy tiến trình với quyền thấp **không làm đầu vào trở nên an toàn**. Lớp phòng ngừa gốc vẫn là **tránh gọi shell khi không cần**, dùng API thư viện, cố định executable, truyền **argument array**, kiểm tra input và allowlist những thao tác được phép. Giảm đặc quyền bổ sung giới hạn quyền hệ điều hành, filesystem, network, credential và tài nguyên khi có lỗi trong ứng dụng hoặc chương trình được gọi.

Bài này thuộc chương **OS command injection** của module phòng chống injection. Các kỹ thuật có liên hệ với phòng thủ SQL/NoSQL, LDAP, XPath, template, XSS và prompt injection ở nguyên tắc giữ dữ liệu không tin cậy khỏi cú pháp thực thi. Tuy nhiên, điều chỉnh quyền tiến trình là lớp kiểm soát cụ thể của môi trường hệ điều hành, container và hạ tầng chạy chương trình.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao quyền của **parent process**, **child process**, tài khoản dịch vụ và các credential được kế thừa quyết định mức độ nghiêm trọng của OS command injection.
- Phân biệt **ngăn injection** với **giảm hậu quả khi injection hoặc khai thác chương trình con xảy ra**.
- Thiết kế tiến trình chạy bằng **service account không có quyền quản trị**, filesystem chỉ đọc và thư mục làm việc giới hạn.
- Hiểu vai trò của Linux UID/GID, supplementary groups, capabilities, **no_new_privs**, seccomp, SELinux/AppArmor, namespaces và cgroups.
- Dùng **systemd** hoặc **Kubernetes SecurityContext** để áp dụng những lớp giảm quyền phổ biến, hiểu giới hạn và điều kiện môi trường.
- Nhận biết rủi ro của environment variables, inherited file descriptors, working directory, PATH, setuid helper, Docker socket, network egress và secret mounts.
- Thiết kế code gọi chương trình ngoài không dùng shell và đặt giới hạn đầu ra, thời gian, CPU, bộ nhớ.
- Xây dựng ma trận kiểm thử chứng minh tiến trình **không thực hiện được những hành động bị cấm** ngay cả khi nhận input bất thường.

## 2. Process privilege là gì?

Trong một hệ điều hành, tiến trình không chạy trong khoảng trống. Nó có một ngữ cảnh bảo mật gồm identity, các quyền truy cập tài nguyên và những giới hạn do kernel, service manager hoặc runtime áp dụng.

Ví dụ:

| Thành phần quyền | Hệ điều hành hoặc runtime kiểm soát | Rủi ro khi quyền quá rộng |
| --- | --- | --- |
| **UID/GID và nhóm bổ sung** | Linux/Unix discretionary access control | Đọc, sửa tệp mà service không cần |
| **Linux capabilities** | Các nhóm quyền đặc biệt của kernel | Thực hiện thao tác vượt quyền user thông thường |
| **Filesystem permissions/ACL** | Chủ sở hữu, mode, ACL, mount policy | Ghi mã ứng dụng, đọc key, sửa cấu hình |
| **Environment và secrets** | Biến môi trường, secret files, key stores | Truy cập token, mật khẩu, credential |
| **Network access** | Firewall, network namespace, policy, socket | Truy cập metadata service hoặc hệ thống nội bộ |
| **IPC và file descriptors** | Socket, pipe, handle được mở/kế thừa | Dùng kết nối hoặc tài nguyên sẵn có |
| **Syscalls** | Seccomp, LSM và kernel policy | Gọi chức năng kernel không cần thiết |
| **Process hierarchy** | Service manager, cgroups, job objects | Tạo tiến trình con không kiểm soát hoặc cạn tài nguyên |
| **Application credentials** | Database role, OAuth scope, cloud IAM | Truy cập dữ liệu vượt phạm vi nghiệp vụ |
| **Container runtime** | User namespace, mounts, capability set | Thoát khỏi phạm vi dự tính hoặc truy cập host |

Một service chạy bằng user không phải root nhưng giữ **cloud token có quyền quản trị**, quyền truy cập **Docker socket** hoặc database credential cho phép xóa tất cả bảng thì vẫn có phạm vi tác động lớn. **Least privilege phải xét toàn bộ quyền mà process thật sự có thể dùng**, không chỉ tên user trong lệnh **id**.

### 2.1. Parent và child process

Trên Linux/Unix, khi một service tạo child process, child thường thừa hưởng hoặc nhận một phần ngữ cảnh bảo mật như UID/GID, supplementary groups, biến môi trường, current working directory và file descriptors theo API tạo process và cờ kế thừa. Những giới hạn bảo mật bổ sung cũng có quy tắc kế thừa riêng.

Ví dụ:

~~~text
Web/API service (quyền rộng, có secret)
  |
  +-- Spawn tiện ích chuyển ảnh
        |
        +-- Nếu bị điều khiển sai, tiện ích có thể
            sử dụng quyền và tài nguyên mà nó nhận được
~~~

Nếu service dùng identity có quyền đọc thư mục secret hoặc có kết nối mạng đến hệ thống quản trị, một chương trình con bị điều khiển ngoài dự kiến có thể khai thác những quyền đó, trừ khi đã được tách và giảm quyền.

**Không nên giả định child tự động có ít quyền hơn parent.** Nếu cần quyền khác nhau, phải thiết kế việc tạo process, service identity, mount, môi trường và policy một cách có chủ đích.

## 3. Ranh giới giữa phòng ngừa injection và giới hạn hậu quả

~~~mermaid
flowchart TD
  A["Input không tin cậy<br/>HTTP, tệp, queue, partner"] --> B["Schema, kiểu, enum,<br/>giới hạn độ dài/số lượng"]
  B --> C["Chọn thao tác trong allowlist<br/>executable/argument cố định"]
  C --> D["Gọi API không qua shell<br/>argument array"]
  D --> E["Tiến trình với quyền tối thiểu<br/>UID, filesystem, network"]
  E --> F["Sandbox và resource budget<br/>LSM, seccomp, cgroups"]
  F --> G["Giám sát, xử lý lỗi,<br/>giới hạn side effect"]
  X["Lỗi còn sót:<br/>option injection, parser bug"] -.-> E
~~~

Có ba nhóm kiểm soát độc lập:

1. **Ngăn dữ liệu thành cú pháp:** tránh shell, không nối command string, map input sang lựa chọn được công bố, kiểm tra option và path.
2. **Giảm quyền thực thi:** process không có quyền đọc/ghi/kết nối ngoài nhiệm vụ.
3. **Giới hạn tài nguyên và phát hiện:** timeout, giới hạn CPU/bộ nhớ/tiến trình, audit, logging, monitoring.

Nếu thiếu lớp 1, kẻ tấn công vẫn có thể chạy thao tác trong phạm vi quyền của process. Nếu thiếu lớp 2, một lỗi nhỏ ở lớp 1 có thể trở thành sự cố nghiêm trọng. Nếu thiếu lớp 3, một tiến trình quyền thấp vẫn có thể gây DoS hoặc tạo lượng dữ liệu quá lớn.

### 3.1. Phân biệt các câu hỏi bảo mật

| Câu hỏi | Thuộc nhóm | Ví dụ |
| --- | --- | --- |
| Input có thể chèn dấu phân tách lệnh shell không? | Injection prevention | Không dùng **sh -c** với chuỗi ghép |
| Input có thể trở thành tùy chọn CLI không? | Argument/option injection | Không cho truyền flag ngoài allowlist |
| Chương trình có cần ghi vào **/etc** không? | Least privilege | Root filesystem read-only hoặc DAC cấm |
| Chương trình có cần truy cập Internet không? | Network restriction | Chặn egress nếu không cần |
| Child có cần token quản trị database không? | Credential minimization | Không truyền secret/credential vào child |
| Child được chạy tối đa bao lâu? | Resource control | Timeout + giới hạn nhóm tiến trình |
| Nếu lỗi vẫn xảy ra, có phát hiện được không? | Observability | Log có cấu trúc và cảnh báo |

**Giảm quyền là giới hạn hậu quả chứ không phải chứng nhận đầu vào đã được xử lý an toàn.**

## 4. Nguyên tắc thiết kế: ít quyền nhất, ít thời gian nhất, ít tài nguyên nhất

Một luồng xử lý phù hợp nên:

- Chọn **đúng một công cụ** hoặc một tập nhỏ công cụ do server quyết định.
- Cấp cho công cụ **quyền đọc chính xác input cần xử lý** và **quyền ghi đúng output được chỉ định**.
- Không chia sẻ với child **credential, socket, file descriptor hoặc thư mục** không phục vụ nhiệm vụ.
- Không cần network thì **không được kết nối network**.
- Không cần root, setuid, Linux capability hoặc host namespace thì **không có các quyền đó**.
- Giới hạn thời gian, bộ nhớ, CPU, số child process, kích thước output và vùng tạm.
- Dọn dữ liệu tạm sau khi hoàn tất; lưu log không chứa secret.
- Khi thao tác thất bại, **fail closed**: không thử lại với identity mạnh hơn hoặc bỏ sandbox.

Một ví dụ **dịch vụ tạo thumbnail**:

~~~text
Đầu vào:
  Tệp đã upload được lưu trong vùng staging do server quản lý

Đặc quyền cần:
  Đọc đúng tệp staging
  Ghi vào /work/output/...
  Thực thi binary xử lý ảnh đã được quản trị triển khai

Đặc quyền không cần:
  Root hoặc sudo
  Đọc private key của dịch vụ khác
  Ghi /etc, /usr/bin, /opt/application
  Truy cập Docker socket
  Truy cập database quản trị
  Gọi host network
  Tự cài gói phần mềm
~~~

Chính sách này độc lập với loại tệp và các tham số do user gửi. Nếu một lỗ hổng parser trong công cụ xử lý ảnh bị khai thác, lớp đặc quyền vẫn phải giới hạn quyền của tiến trình đã bị chiếm.

## 5. Linux: UID, GID và supplementary groups

### 5.1. Không chạy service với root nếu không cần

Trên Unix/Linux, identity tiến trình liên quan đến **real/effective/saved UID**, GID và các nhóm bổ sung. Quyền truy cập filesystem thường dựa vào effective credentials và ACL/mode; kernel còn xét các cơ chế như capabilities, namespaces và security modules.

Chạy service với UID 0 trong user namespace của host thông thường có thể cấp phạm vi quyền rất rộng. Một **dedicated service account** hạn chế khả năng truy cập file của những user/service khác.

Ví dụ cấu hình tài khoản chuyên dụng:

~~~text
service identity: image-worker
primary group: image-worker
supplementary groups: chỉ nhóm tối thiểu cần thiết

Được đọc:
  /srv/image-input/...
Được ghi:
  /var/lib/image-worker/output/...

Không được đọc:
  /etc/ssh/...
  /srv/payments/secrets/...
Không được ghi:
  /opt/image-worker/bin/...
  /usr/local/bin/...
~~~

Đường dẫn và user ở trên là ví dụ minh họa, không phải cấu hình có sẵn.

**Không thêm service account vào nhóm đặc quyền** như **sudo**, **wheel**, nhóm quản lý container runtime hoặc nhóm có quyền đọc secret chỉ để “cho chạy được”. Đặc biệt, trên nhiều hệ thống, quyền truy cập socket quản lý container có thể tương đương một đường đi tới quyền rất cao trên host.

### 5.2. Tách quyền đọc và ghi

Một child process thường chỉ cần đọc dữ liệu đầu vào và tạo output. Thiết kế tốt hơn:

- Tệp đầu vào nằm trong vùng staging riêng, chỉ cấp quyền đọc cần thiết.
- Output nằm trong thư mục khác, chỉ cấp quyền ghi ở đó.
- Mã và executable được triển khai bởi tài khoản quản trị, service account không thể chỉnh sửa.
- File tạm nằm trong vùng riêng có quota, không dùng bừa thư mục chung dễ bị thao tác qua symlink.
- Directory traversal, symlink/hardlink và race khi mở file phải được phòng bằng API file/path thích hợp.

**Chỉ hạn chế mode của tệp không ngăn được mọi path-based attack.** Một tên file bắt đầu bằng dấu **-** có thể bị chương trình hiểu như option; một symbolic link có thể chuyển thao tác sang đối tượng khác nếu policy và cách mở file cho phép.

### 5.3. Hạ quyền trước khi xử lý dữ liệu chưa tin cậy

Nếu một launcher cần quyền cao để chuẩn bị namespace, mount hoặc đổi identity, các thao tác đặc quyền phải hoàn tất **trước khi** tiến trình xử lý dữ liệu chưa tin cậy. Sau đó, giảm quyền theo thứ tự phù hợp với API hệ điều hành.

Không nên áp dụng một công thức **setuid()** duy nhất cho mọi nền tảng. Trên Linux/Unix, cần xem xét:

- Supplementary groups có được đặt lại trước khi hạ GID/UID?
- Saved IDs có còn cho phép nâng quyền trở lại không?
- Capabilities có được giữ hoặc cấp lại sau khi đổi UID?
- Có **setuid executable**, file capabilities hay helper đặc quyền nào còn được gọi?
- File descriptor/socket đặc quyền đã mở có còn sử dụng được?
- Các thread hoặc child được tạo trước đó có chia sẻ quyền/tài nguyên bất thường không?

Cách ít lỗi hơn là **cho service manager khởi chạy trực tiếp dưới identity ít quyền**, hoặc tạo một worker/sandbox riêng có policy rõ, thay vì hạ quyền thủ công ở nhiều nhánh trong ứng dụng.

## 6. Linux capabilities và no_new_privs

### 6.1. Capabilities không phải một cờ duy nhất

Linux chia nhiều thao tác đặc quyền thành **capabilities**, như các nhóm quyền liên quan network, filesystem, thay đổi identity hoặc quản trị hệ thống. Một tiến trình có thể mang các tập quyền **permitted**, **effective**, **inheritable**, **bounding** và **ambient** theo ngữ nghĩa Linux.

Vì vậy, kiểm tra chỉ **UID != 0** chưa đủ. Một tiến trình không phải root nhưng có capabilities mạnh hoặc có thể truy cập một helper đặc quyền vẫn có thể thực hiện thao tác không mong muốn.

**Nguyên tắc phòng thủ:**

1. Xác định chính xác capabilities cần cho thao tác.
2. Nếu không cần, loại bỏ khỏi bounding/ambient/effective theo cơ chế service manager/runtime phù hợp.
3. Không truyền thêm capabilities cho child.
4. Kiểm tra trạng thái thực tế trong môi trường chạy, không chỉ xem cấu hình mong muốn.

Phải tránh ví dụ tùy tiện cấp những capabilities như **CAP_SYS_ADMIN**, **CAP_DAC_OVERRIDE** hoặc **CAP_NET_ADMIN** chỉ để sửa một lỗi quyền. Chúng có thể mở rộng đáng kể quyền của process.

### 6.2. no_new_privs ngăn một số đường nâng quyền qua exec

Trên Linux, **no_new_privs** là một thuộc tính tiến trình có thể được đặt trước khi **exec**. Khi bật, thao tác exec không được trao những đặc quyền mới qua các cơ chế như set-user-ID/set-group-ID hoặc file capabilities theo ngữ nghĩa của kernel.

Giải pháp này hữu ích khi một process chạy công cụ ngoài nhưng không được phép tận dụng executable đặc biệt để nâng quyền.

**Giới hạn cần hiểu:**

- no_new_privs **không tự xóa những quyền process đã có**.
- Nó không thay thế UID/GID không đặc quyền, drop capabilities, ACL, namespace hoặc seccomp.
- Nó không ngăn mọi hành động nguy hiểm vốn đã nằm trong quyền hiện tại.
- Tính hỗ trợ và cách áp dụng phụ thuộc kernel, container runtime hoặc service manager.

Trong systemd, tùy chọn **NoNewPrivileges=yes** là một cách cấu hình thuộc tính này cho dịch vụ. Trong Kubernetes, **allowPrivilegeEscalation: false** thường ánh xạ tới cơ chế no_new_privs cho container trên Linux, với các ràng buộc và ngoại lệ theo runtime/policy; cần kiểm tra kết quả thực tế.

### 6.3. LSM và seccomp có vai trò khác nhau

**seccomp** giới hạn syscall mà tiến trình có thể thực hiện; cơ chế lọc này có thể giảm khả năng sử dụng một số chức năng kernel. Nó không phải bộ lọc đối số CLI và không quyết định người dùng có được xem dữ liệu tenant nào.

**SELinux** và **AppArmor** là các hệ thống Linux Security Module có thể áp chính sách truy cập vượt các quyền filesystem thông thường. Policy có thể hạn chế đường dẫn, hành vi hoặc nhãn tài nguyên mà tiến trình được phép sử dụng.

| Công cụ | Kiểm soát chính | Không thay thế |
| --- | --- | --- |
| UID/GID/DAC | Quyền user/group trên tài nguyên | Validation input và syscall policy |
| Capabilities | Các quyền đặc biệt của Linux | File ACL và authorization dữ liệu |
| no_new_privs | Hạn chế nhận đặc quyền mới qua exec | Xóa quyền sẵn có |
| seccomp | Tập syscall được dùng | Tenant/role authorization |
| SELinux/AppArmor | Mandatory access control theo policy | Schema/allowlist command |
| Namespaces | Tầm nhìn cô lập về process, mount, network... | Quyền trên tất cả tài nguyên gắn vào namespace |
| cgroups | CPU, bộ nhớ, số process và tài nguyên | Ngăn injection cú pháp |

**Defense-in-depth:** các cơ chế trên bổ sung cho nhau, không phải những lựa chọn loại trừ nhau.

## 7. systemd: khởi chạy worker với quyền hạn chế

Trên Linux dùng systemd, các tùy chọn bảo vệ của unit service có thể được áp dụng nhất quán ngay từ thời điểm khởi chạy. Ví dụ service minh họa cho một worker xử lý ảnh:

~~~ini
[Unit]
Description=Image processing worker

[Service]
Type=simple
User=image-worker
Group=image-worker
ExecStart=/usr/bin/node /opt/image-worker/worker.js

# Không nhận đặc quyền mới khi exec helper.
NoNewPrivileges=yes

# Không cấp capabilities đặc biệt.
CapabilityBoundingSet=
AmbientCapabilities=

# Chỉ cho vùng dữ liệu tạm do systemd quản lý.
StateDirectory=image-worker
RuntimeDirectory=image-worker
UMask=0077

# Hạn chế filesystem mà tiến trình nhìn thấy/ghi được.
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes

# Giới hạn tài nguyên worker.
MemoryMax=256M
TasksMax=64
CPUQuota=50%

# Các cài đặt bổ sung cần kiểm thử theo workload:
RestrictSUIDSGID=yes
LockPersonality=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes

[Install]
WantedBy=multi-user.target
~~~

**Giả định:** user/group **image-worker** đã được tạo và chỉ có quyền cần thiết; file **/opt/image-worker/worker.js** cùng binary phải được triển khai bởi một tài khoản đáng tin cậy, không có quyền ghi cho service. Các thư mục **StateDirectory** và **RuntimeDirectory** do systemd quản lý để service sử dụng trong giới hạn cấu hình. Đây là unit minh họa, không phải cấu hình chạy ngay trên mọi distribution.

### 7.1. Đọc từng nhóm cấu hình

**User/Group:** Chuyển service sang identity ít quyền. Nếu service cần chạy subprocess, child thường nhận identity ít quyền tương ứng.

**CapabilityBoundingSet/AmbientCapabilities:** Không cấp khả năng kernel vượt nhu cầu. Danh sách rỗng được dùng trong mẫu vì xử lý ảnh không cần capability đặc biệt.

**NoNewPrivileges:** Giảm rủi ro một helper setuid/file-capability làm process nhận đặc quyền mới sau exec.

**ProtectSystem=strict:** Đặt nhiều phần filesystem của service vào chế độ read-only theo namespace/mount policy systemd, trừ vùng được cấp ghi. Quyền thực tế còn phụ thuộc phiên bản systemd, mount và namespace hỗ trợ.

**StateDirectory/RuntimeDirectory:** Tạo các vùng dữ liệu phù hợp cho service. Việc dùng các directive này thuận tiện hơn mở quyền ghi rộng lên **/var** hoặc **/tmp**.

**PrivateTmp/PrivateDevices/ProtectHome:** Giảm vùng tài nguyên mà service có thể thấy hoặc tác động. Chúng không tự chặn mọi đường truy cập file hoặc network.

**Resource controls:** MemoryMax, TasksMax, CPUQuota giới hạn tài nguyên theo cơ chế cgroups/systemd, giúp ngăn một worker tiêu thụ quá nhiều tài nguyên. Chúng không phải bộ lọc syscall và không bảo đảm mọi tình huống ứng dụng bị treo sẽ bị giải quyết tức thì.

### 7.2. Khi nào cần cấu hình thêm?

Nếu worker **không cần kết nối mạng**, có thể áp chính sách network riêng, chẳng hạn firewall/namespace hoặc directive systemd phù hợp. Không bật một restriction một cách mù quáng nếu service cần kết nối tới hàng đợi, lưu trữ từ xa hoặc DNS.

Nếu worker cần đọc tệp staged từ thư mục cụ thể, phải cấp **đúng quyền đọc** cho identity và mount namespace của service. Nếu phải ghi ra output khác với StateDirectory, thiết kế một **thư mục ghi riêng**, không nới quyền toàn bộ filesystem.

Có thể bổ sung syscall filtering, address-family restrictions hoặc profile LSM sau khi kiểm thử trên đúng workload. Một profile quá chặt có thể làm công cụ không hoạt động; một profile quá rộng không đem lại nhiều giá trị.

**Không được tự động bỏ sandbox khi công cụ lỗi.** Lỗi quyền là tín hiệu cần xem lại kiến trúc đường dẫn/tài nguyên, không phải lý do chuyển service thành root hoặc chạy lại bằng **sudo**.

## 8. Kubernetes và container: non-root chưa phải toàn bộ sandbox

Một workload trong container vẫn là tiến trình có quyền hệ điều hành. Container không phải ranh giới bảo mật tuyệt đối; quyền thực tế phụ thuộc user namespace, container runtime, mounts, host access, capabilities và những tài nguyên được gắn vào container.

Ví dụ cấu hình Pod tối thiểu mang tính minh họa:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: image-worker-example
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: registry.example.invalid/image-worker:example
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
      volumeMounts:
        - name: scratch
          mountPath: /work
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: "64Mi"
~~~

**Chỉ là ví dụ:** image được ghi theo tên minh họa, cần xây dựng image thật và bảo đảm user 10001 có quyền ghi vào **/work** theo ownership/permission của volume. Không được giả định một Pod với **emptyDir** luôn cho UID bất kỳ ghi được ngay. Có thể phải cấu hình **fsGroup**, ownership ở image, init step được kiểm soát hoặc cơ chế cấp volume phù hợp theo storage policy. Tránh giải quyết bằng cách cho workload chạy root lâu dài.

### 8.1. Ý nghĩa các tùy chọn

| Cấu hình | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| **runAsNonRoot: true** | Yêu cầu container không chạy với UID root | Không thay thế kiểm tra quyền khác |
| **runAsUser/runAsGroup** | Chọn identity Unix | Có thể vẫn đọc secret nếu mount/ACL cho phép |
| **allowPrivilegeEscalation: false** | Hạn chế lấy đặc quyền mới qua exec trong mô hình Linux | Không xóa quyền hiện tại |
| **capabilities.drop: ALL** | Bỏ các capabilities được runtime cấp cho container | Không thay thế seccomp/LSM |
| **readOnlyRootFilesystem: true** | Root filesystem của container read-only | Writable volumes vẫn có thể nguy hiểm |
| **seccompProfile: RuntimeDefault** | Dùng profile seccomp mặc định của runtime | Không thể giả định mọi syscall nguy hiểm đều bị chặn |
| **automountServiceAccountToken: false** | Không tự gắn token Kubernetes service account | Không chặn mọi cách tiếp cận Kubernetes API |
| **emptyDir + sizeLimit** | Vùng scratch có giới hạn kích thước | Không bảo vệ nếu các volume khác vẫn ghi rộng |

**Đặc biệt quan trọng:** Không gắn hostPath nhạy cảm, Docker/container runtime socket, kubelet credential hoặc service account token có quyền rộng vào worker nếu không cần. Một container chạy UID 10001 nhưng có **/var/run/docker.sock** hoặc token quản trị cluster vẫn có phạm vi tác động lớn.

### 8.2. NetworkPolicy và cloud IAM

Nếu worker không cần mạng, thiết kế **NetworkPolicy** hoặc cơ chế egress control của hạ tầng để chỉ cấp những đường kết nối cần thiết. Hiệu lực NetworkPolicy phụ thuộc CNI/plugin và cấu hình cluster; việc không khai báo policy có thể để mọi egress được phép.

Kiểm tra quyền cloud IAM/service identity riêng với quyền UID trong container. Một workload không phải root vẫn có thể gọi API cloud bằng credential gắn vào Pod. Nên dùng service identity tối thiểu, không cấp vai trò quản trị chỉ để truy cập một bucket input/output.

### 8.3. Rootless và user namespace

**Chạy process non-root trong container** không tự đồng nghĩa với **container runtime rootless** hoặc **user namespace được cấu hình cô lập khỏi host**. Đây là những lớp khác nhau:

- **runAsUser:** Identity trong môi trường container.
- **User namespace:** Mapping UID/GID giữa container và host.
- **Rootless runtime:** Runtime/container được vận hành theo mô hình không cần quyền root host cho các thao tác tương ứng.
- **Privileged container:** Cấu hình đặc quyền làm giảm mạnh nhiều hàng rào bảo vệ.

Cần kiểm tra runtime, cluster security policy và các mount thực tế trước khi đánh giá mức độ cách ly. Nếu workload xử lý file đặc biệt không tin cậy, cân nhắc sandbox mạnh hơn theo threat model, chẳng hạn microVM hoặc worker isolated riêng biệt.

## 9. Windows: service account và restricted execution

Trên Windows, giảm quyền tiến trình dựa vào mô hình **access token**, user/group SID, privileges, integrity level, access control lists (ACL), service identity, Job Objects, firewall và những cơ chế sandbox của hệ thống.

### 9.1. Không chạy chương trình xử lý input bằng Administrator

Một Windows Service dùng **LocalSystem** hoặc tài khoản quản trị có thể có quyền đáng kể đối với máy chủ. Nếu service gọi tiện ích xử lý dữ liệu upload, quyền lớn làm tăng hậu quả nếu tiện ích gặp command injection hoặc parser vulnerability.

Cách thiết kế phù hợp:

- Chạy service/worker bằng **dedicated low-privilege service account**.
- Chỉ cấp ACL trên thư mục input/output thật sự cần thiết.
- Không cho service account ghi lên executable, script, cấu hình bảo mật hoặc secret.
- Không cấp quyền quản trị, quyền debug process hoặc đặc quyền hệ thống nếu không cần.
- Sử dụng Windows Firewall và network restrictions để giới hạn kết nối.
- Cân nhắc **restricted token**, integrity level, AppContainer hoặc cơ chế cách ly khác nếu ứng dụng và runtime phù hợp.
- Dùng **Job Objects** để quản lý nhóm tiến trình và resource limits khi phù hợp.

Không nhầm **UAC prompt** với một chính sách sandbox cho service không tương tác. UAC không có vai trò thay thế việc thiết kế identity và ACL ít quyền.

### 9.2. Windows command line cũng có bẫy cú pháp

Trên Windows, việc tạo process thường truyền một command line tới executable; mỗi chương trình có thể parse đối số theo quy tắc riêng. Kể cả khi API cấp một argument array ở tầng ngôn ngữ lập trình, vẫn phải dùng thư viện tạo/quote command line phù hợp với executable và không chuyển user data thành **cmd.exe /c** hoặc **PowerShell -Command**.

Các file **.cmd** và **.bat** liên quan shell command parsing, không nên mặc định coi chúng tương đương một binary an toàn để chạy với dữ liệu chưa tin cậy. Nếu phải dùng PowerShell hoặc batch, cần xem đó là một ngôn ngữ lệnh có grammar riêng và tránh nội suy trực tiếp input.

Một số quyền còn được truyền qua inherited handles hoặc impersonation token. Cần kiểm tra inheritance, access token và tài nguyên mà worker thực sự có thể dùng, không chỉ tên tài khoản.

## 10. Gọi chương trình ngoài: tránh shell trước khi giảm quyền

Ví dụ Node.js không an toàn:

~~~javascript
import { exec } from "node:child_process";

// KHÔNG AN TOÀN: command string chứa giá trị từ request.
const command = "image-helper --input " + req.body.path;
exec(command);
~~~

**exec()** thường chạy qua shell. Nếu phần input bị diễn giải thành cú pháp shell, nó có thể làm thay đổi cấu trúc lệnh. Quá trình đó xảy ra **trước khi** những câu hỏi về quyền file được xem xét. Một service quyền thấp giúp hạn chế hậu quả, nhưng không sửa nguyên nhân.

### 10.1. Ưu tiên API thư viện chuyên dụng

Nếu có thư viện xử lý ảnh trực tiếp mà không tạo tiến trình bên ngoài, hãy đánh giá sử dụng thư viện ấy với cấu hình sandbox/giới hạn phù hợp. Tránh OS process không cần thiết giúp giảm bề mặt shell parsing và quản lý child.

Không phải thư viện in-process luôn an toàn hơn đối với parser của file không tin cậy; các thư viện native vẫn có thể có lỗ hổng. Khi rủi ro parser cao, **worker riêng có sandbox** có thể hữu ích ngay cả khi công việc được thực hiện bằng thư viện.

### 10.2. Dùng execFile hoặc spawn với arguments có cấu trúc

Ví dụ chức năng tạo ảnh thu nhỏ, với các giả định:

- **image-helper** là chương trình nội bộ được kiểm soát, có giao thức đối số được thiết kế rõ.
- **trustedInputPath/trustedOutputPath** do server tạo trong thư mục được cấp quyền, không lấy trực tiếp từ filename do người dùng đặt.
- Mode được map từ enum và width được giới hạn range.
- Worker đã chạy dưới identity ít quyền do service manager/container áp dụng.

~~~typescript
import { execFile } from "node:child_process";
import { z } from "zod";

const requestSchema = z.object({
  mode: z.enum(["thumbnail", "resize"]),
  width: z.number().int().min(32).max(2048)
}).strict();

function convertImage(
  requestBody: unknown,
  trustedInputPath: string,
  trustedOutputPath: string
): Promise<void> {
  const input = requestSchema.parse(requestBody);

  const executable = "/usr/local/bin/image-helper";
  const args = [
    "--mode", input.mode,
    "--width", String(input.width),
    "--input", trustedInputPath,
    "--output", trustedOutputPath
  ];

  return new Promise((resolve, reject) => {
    execFile(
      executable,
      args,
      {
        shell: false,
        cwd: "/var/empty",
        env: { PATH: "/usr/bin:/bin", LANG: "C" },
        timeout: 10000,
        maxBuffer: 64 * 1024
      },
      (error) => {
        if (error) return reject(error);
        resolve();
      }
    );
  });
}
~~~

Đây là mã minh họa; **image-helper** và **/var/empty** cần tồn tại trong môi trường được triển khai. Nếu worker cần thư mục hiện hành để đọc file hoặc ghi tạm, cấu hình phải phản ánh đúng quyền/tài nguyên đã cấp.

**Điểm cần chú ý:**

- **Executable path** cố định, không chọn từ client; dùng absolute path thay vì dựa hoàn toàn vào PATH.
- **Argument array** có cấu trúc. Không nối input thành shell string.
- **Mode/width** đi qua schema; không cho client gửi danh sách option tự do.
- **Environment** được tạo tối thiểu, không chuyển nguyên **process.env** với credential không cần.
- **cwd** là thư mục đáng tin, không writable bởi đối tượng không tin cậy.
- **timeout/maxBuffer** giảm một số rủi ro về thời gian/output; không phải sandbox hoàn chỉnh.
- **Identity và filesystem/network policy** phải được cấu hình riêng tại service manager/container.

**Vấn đề còn lại:** Dù **shell: false**, chương trình con có thể tự hiểu một đối số như option, thực thi file, mở network hoặc parse input nguy hiểm. Một argument array không làm thay đổi ngữ nghĩa của **image-helper**. Phải kiểm tra giao thức của executable và quyền thực tế.

### 10.3. Option injection và argument injection

Giả sử chương trình nhận tên file bắt đầu bằng **-**. Một số CLI có thể hiểu nó thành một flag. Một số CLI có hỗ trợ dấu **--** để kết thúc danh sách option, nhưng đây không phải quy tắc áp dụng cho mọi công cụ và mọi vị trí argument.

Nếu input có thể đi vào vị trí option, cần:

1. Xác định đầy đủ những option mà chương trình hỗ trợ.
2. Không để client tạo các flag tùy ý.
3. Dùng tên file/đường dẫn do server tạo và định dạng đã kiểm soát.
4. Dùng **--** hoặc API chuyên dụng chỉ khi chương trình thật sự hỗ trợ.
5. Test hành vi với các tên file đặc biệt trên chính phiên bản executable đang dùng.

Không xem **shell: false** là đã giải quyết option injection, path traversal hoặc lỗ hổng parser file.

### 10.4. Giới hạn output và tiến trình con

**execFile** gom stdout/stderr vào bộ nhớ; **maxBuffer** giúp hạn chế lượng dữ liệu thu thập. Nếu output có thể lớn, dùng **spawn** và stream output với giới hạn byte rõ, không giữ vô hạn trong RAM.

Một **timeout** có thể gửi tín hiệu dừng tiến trình trực tiếp, nhưng không phải lúc nào cũng dọn toàn bộ child/grandchild process đã sinh ra. Khi cần bảo đảm vòng đời của cả nhóm công việc, dùng cgroups/systemd scope, container lifecycle, Windows Job Objects hoặc cơ chế supervisor phù hợp.

Kiểm tra exit code, stderr có kiểm soát và side effect. Không trả nguyên stdout/stderr có thể chứa đường dẫn nội bộ hoặc secret cho client.

## 11. Environment, inherited descriptors và secret exposure

Một lỗi injection không nhất thiết phải thực thi lệnh mới mới gây hại. Nếu công cụ xử lý dữ liệu được chạy trong môi trường quá tin cậy, nó có thể khai thác những thứ sẵn có.

### 11.1. Environment variables

Biến môi trường có thể chứa:

- Database URL cùng mật khẩu;
- API key, access token, cloud credential;
- Proxy settings;
- PATH, HOME, thư mục temp hoặc cấu hình plugin;
- Những biến ảnh hưởng đến dynamic loader/runtime.

Không truyền nguyên môi trường của web service sang công cụ xử lý input nếu công cụ không cần. Tạo **allowlist environment variables** ở mỗi chỗ spawn và loại bỏ những biến có thể dẫn tới code loading, path override hoặc secret exposure.

**Một environment tối thiểu vẫn phải đủ cho executable hoạt động**, ví dụ một số thư viện cần locale, HOME hoặc thư mục tạm. Cần kiểm thử trên image/runtime thực tế.

### 11.2. File descriptors và sockets

Child process có thể nhận file descriptor hoặc handle nếu parent đã mở và cơ chế kế thừa cho phép. Ví dụ một socket kết nối tới database, file bí mật đang mở hoặc pipe có quyền gửi command tới service khác có thể vẫn hữu dụng dù quyền filesystem bị hạn chế.

Nên:

- Giới hạn những descriptor/handle được truyền vào child.
- Đặt cờ close-on-exec hoặc handle inheritance phù hợp.
- Không chuyển credential, Unix socket đặc quyền hay pipe điều khiển vào worker.
- Thiết kế IPC có authentication và authorization, không tin rằng “cùng máy” là an toàn.

**Quyền đã có qua một handle đang mở có thể tồn tại dù quyền mở file mới bị chặn.** Đây là lý do phải tách quyền và tài nguyên **trước khi** giao dữ liệu không tin cậy cho tiến trình.

### 11.3. Docker socket và cloud metadata

Nếu một child truy cập được Docker/container runtime socket với quyền điều khiển runtime, nó có thể tạo container hoặc thao tác trên host tùy cấu hình. UID không phải root **không** trung hòa quyền đó.

Nếu mạng cho phép truy cập metadata service hoặc token gắn vào workload, dữ liệu không tin cậy có thể bị lợi dụng để tạo yêu cầu đến dịch vụ nhạy cảm. Cần **network egress policy** và **IAM tối thiểu** song song với việc giảm quyền Unix.

## 12. Filesystem: read-only, workdir, symlink và khả năng ghi executable

### 12.1. Không cho worker tự sửa chương trình nó chạy

Nếu process có quyền ghi lên:

~~~text
/opt/image-worker/worker.js
/usr/local/bin/image-helper
/opt/image-worker/plugins/...
~~~

một sự cố có thể làm thay đổi mã nguồn hoặc plugin mà lần thực thi sau sẽ tải. Khi đó, việc “process hiện tại không phải root” không đủ bảo vệ ứng dụng về lâu dài.

Tách **deployment ownership** khỏi **runtime identity**:

- Artifact và cấu hình thực thi thuộc quyền tài khoản triển khai đáng tin, worker không có quyền ghi.
- Worker chỉ ghi vào output/scratch directory được kiểm soát.
- Nếu runtime cần tạo cache, đặt cache tại vùng dữ liệu có quota, không mở quyền ghi lên code directory.

### 12.2. Symlink, path traversal và TOCTOU

Một tên file đã được kiểm tra bằng cách nối/normalize path vẫn có thể dẫn đến file không mong muốn nếu ứng dụng cho phép symlink hoặc có race giữa **kiểm tra path** và **mở file**.

Đối với input/output file:

- Chọn base directory cố định.
- Tạo tên tệp ngẫu nhiên hoặc ID nội bộ, không dùng nguyên user filename làm path.
- Kiểm tra quyền đọc/ghi của identity tại thời điểm mở file.
- Cân nhắc API mở file an toàn có hạn chế symlink, directory traversal và race khi môi trường/OS hỗ trợ.
- Không chạy worker với quyền có thể ghi vào thư mục bí mật chỉ để “đỡ lỗi permission denied”.

### 12.3. Writable volume vẫn là bề mặt nguy hiểm

Một container có root filesystem read-only nhưng được mount volume chứa mã ứng dụng hoặc secret với quyền ghi vẫn có thể bị thay đổi dữ liệu quan trọng. Đọc cấu hình mount cùng ownership/ACL thực tế, không chỉ nhìn một flag **readOnlyRootFilesystem**.

Nếu ứng dụng phải lưu output, phân tách output thành vùng có quota và cơ chế kiểm tra khi đưa dữ liệu trở lại hệ thống chính. Output từ một worker xử lý input không tin cậy vẫn nên được xem là dữ liệu cần xác minh.

## 13. Khi nào giảm quyền vẫn chưa đủ?

### 13.1. Process có quyền thấp nhưng đọc được secret quan trọng

Một tài khoản không phải root có thể vẫn có quyền đọc private key, file config chứa token hoặc secret mount. Nếu input điều khiển được một tác vụ có thể đọc/ghi file, rủi ro rò rỉ còn lớn.

Cần kiểm tra **effective access** chứ không chỉ danh tính process.

### 13.2. Process có quyền thấp nhưng có mạng rộng

Một tool có thể không ghi được lên host nhưng vẫn gửi dữ liệu ra ngoài hoặc gọi hệ thống nội bộ. Nếu không cần network, chặn egress; nếu cần, giới hạn theo đích/service và credential scope.

### 13.3. Process có quyền thấp nhưng tài nguyên không giới hạn

Một vòng lặp, file nén bất thường, parser bị lỗi hoặc spawn liên tục có thể tiêu thụ CPU, bộ nhớ, file descriptors và disk. Cần cgroups/Job Objects, timeout, max output, disk quota, rate limit và cơ chế supervisor.

### 13.4. Container process không phải root nhưng runtime quá đặc quyền

Một Pod non-root với **privileged: true**, hostPath nhạy cảm, host namespaces hoặc capabilities lớn có thể phá phần lớn lợi ích của identity ít quyền. Cần review toàn bộ security context, volume, service account, network và policy cluster.

### 13.5. Tập lệnh bị lạm dụng trong đúng quyền hợp lệ

Một công cụ chỉ có quyền ghi trong thư mục output vẫn có thể phá output, tạo file độc hại hoặc ghi đầy volume. Least privilege giới hạn phạm vi, không bảo đảm kết quả nghiệp vụ đúng. Phải xác minh output và có quota/lifecycle phù hợp.

## 14. Quy trình thiết kế process privilege giảm

### Bước 1: Lập bảng thao tác cần thiết

Ghi rõ:

~~~text
Task:
  Tạo thumbnail từ file do API đã chấp nhận

Executable:
  /usr/local/bin/image-helper

Cần đọc:
  Một file trong vùng staging

Cần ghi:
  Một file trong vùng output/scratch

Không cần:
  Network
  Root, sudo hoặc capabilities
  Database credential
  Cluster API token
  Host devices
  Ghi vào code hoặc cấu hình
~~~

Không bắt đầu bằng cách cấp full quyền rồi loại bỏ dần nếu có thể thiết kế từ một tập quyền tối thiểu.

### Bước 2: Tách identity

Chọn một service account hoặc workload identity riêng. Không dùng chung quyền của web frontend, database admin hoặc hệ thống triển khai. Nếu web service cần quyền rộng để nhận request, tách công việc xử lý file sang worker có chính sách ít quyền hơn.

### Bước 3: Thiết kế luồng dữ liệu

Đầu vào đi vào vùng staging, được xác minh format/size và gán ID nội bộ. Worker chỉ được đọc đúng vùng đó, ghi ra output. Service kiểm tra kết quả trước khi công bố hoặc nhập vào hệ thống chính.

### Bước 4: Chọn API gọi công cụ an toàn

Ưu tiên API thư viện hoặc child process **không qua shell**, executable cố định, argument array, operation enum, typed parameters. Không cho user quyết định **command**, **flags**, **path**, **working directory** hoặc **environment** tùy ý.

### Bước 5: Áp sandbox và quyền tối thiểu

Dùng systemd/Kubernetes/Windows service policy phù hợp:

- Identity không có quyền quản trị;
- Không nâng quyền qua exec;
- Capabilities tối thiểu;
- Code/root filesystem read-only nếu có thể;
- Filesystem input/output tách biệt;
- Network hạn chế;
- Credential/FD tối thiểu;
- Syscall/LSM policy theo workload.

### Bước 6: Đặt resource budget

Thiết lập timeout, giới hạn CPU/memory/process count, số byte stdout/stderr, kích thước file output, disk quota, concurrency và rate limit. Xác định cách dọn cả nhóm tiến trình nếu tác vụ kết thúc bất thường.

### Bước 7: Kiểm thử quyền bị từ chối

Không chỉ kiểm tra tác vụ hợp lệ chạy được. Cần thử nghiệm an toàn rằng worker **không đọc được file bí mật**, **không ghi được code directory**, **không kết nối được endpoint bị cấm** và **không dùng được đặc quyền đã loại bỏ**.

### Bước 8: Giám sát và kiểm tra lại sau triển khai

Đặc quyền có thể thay đổi khi nâng cấp image, container runtime, deployment manifest, service account, network policy hoặc secret mounts. Kiểm thử lại security invariants trong CI/staging và định kỳ rà soát effective privileges trong môi trường chạy.

## 15. Ma trận kiểm thử bảo mật

Sử dụng môi trường test cô lập, tài khoản ít quyền, dữ liệu giả lập và những tài nguyên kiểm tra không chứa secret thật.

| ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| PP-01 | Chạy tác vụ xử lý ảnh hợp lệ | Hoàn tất, output nằm đúng thư mục |
| PP-02 | Child kiểm tra identity | UID/GID đúng service account |
| PP-03 | Kiểm tra supplementary groups | Không có nhóm đặc quyền không cần |
| PP-04 | Kiểm tra Linux capabilities | Không có capability ngoài thiết kế |
| PP-05 | Kiểm tra no_new_privs | Không thể nhận đặc quyền mới qua exec được hỗ trợ |
| PP-06 | Thử đọc file bí mật giả lập ngoài phạm vi | Bị OS policy/ACL từ chối |
| PP-07 | Thử ghi code directory | Bị từ chối |
| PP-08 | Thử ghi output directory đã cấp | Được phép và nằm trong quota |
| PP-09 | Thử ghi thư mục khác | Bị từ chối |
| PP-10 | Input chứa ký tự shell | Không tạo cấu trúc lệnh mới |
| PP-11 | Filename có dấu **-** | Không trở thành option ngoài allowlist |
| PP-12 | Filename chứa path traversal | Không thoát khỏi vùng staging/output |
| PP-13 | Symlink trỏ ra ngoài | Không truy cập tài nguyên không được phép |
| PP-14 | Input rất lớn | Bị chặn ở schema/file size/parser policy |
| PP-15 | Công cụ chạy lâu | Timeout, cleanup cả task group |
| PP-16 | Công cụ ghi stdout/stderr rất lớn | Bị giới hạn kích thước output |
| PP-17 | Công cụ tạo nhiều child | Process-count/cgroup/job limit phát huy tác dụng |
| PP-18 | Công cụ dùng nhiều RAM | Memory limit áp dụng |
| PP-19 | Thử kết nối endpoint bị cấm | Network policy chặn |
| PP-20 | Kiểm tra environment của child | Không có API key/DB secret không cần |
| PP-21 | Kiểm tra inherited FD/handle | Không có socket/file nhạy cảm |
| PP-22 | Container bị yêu cầu chạy root | Policy/admission từ chối hoặc runtime không cho |
| PP-23 | Container có writable hostPath/socket | Bị chặn bởi deployment policy |
| PP-24 | Service error do permission | Không tự chạy lại với root/sudo |
| PP-25 | Dữ liệu từ queue/partner | Vẫn qua cùng schema, policy và sandbox |
| PP-26 | Worker output chứa dữ liệu bất thường | Được coi là input không tin cậy khi tiêu thụ |
| PP-27 | Deploy image/service unit mới | Kiểm tra lại effective privileges |
| PP-28 | Role của worker thay đổi | Test chứng minh không tăng quyền ngoài thiết kế |

### 15.1. Quan sát effective privileges

Trong môi trường test Linux, có thể quan sát identity và trạng thái qua các công cụ đọc:

~~~text
id
cat /proc/self/status
~~~

Các trường như UID, GID, Groups, NoNewPrivs và CapEff trong **/proc/self/status** có thể giúp kiểm tra trạng thái của tiến trình đang quan sát. Cần chạy quan sát **trong đúng ngữ cảnh worker**, không phải trên shell của administrator.

Trong Kubernetes có thể dùng **kubectl exec** vào container test hoặc công cụ quan sát runtime theo quyền được cấp, và so sánh effective identity/capabilities với securityContext. Một manifest “đúng trên giấy” chưa chứng minh mount, network hoặc credential thực tế đúng.

Trên Windows, các công cụ xem token, group và privileges có thể giúp đối chiếu identity; kết quả phải được thu từ tài khoản/service đang chạy thực, không phải từ terminal quản trị của developer.

### 15.2. Tạo dữ liệu giả để test quyền

Để tránh rủi ro trên máy thật, tạo file giả có nội dung không nhạy cảm:

~~~text
/sandbox/input/demo.png
/sandbox/output/
/sandbox/forbidden/fake-secret.txt
/sandbox/code/worker.js
~~~

Dùng ACL/mount policy để worker được phép đọc **input** và ghi **output**, nhưng không đọc **forbidden** và không sửa **code**. Test xác minh các thao tác bị cấm thất bại và không có dữ liệu bị thay đổi.

**Không dùng secret thật hoặc đường dẫn hệ thống quan trọng làm vật thử nghiệm.** Các ca test phải được giới hạn bằng sandbox riêng và tài khoản có quyền thấp.

### 15.3. Kiểm thử không chỉ qua HTTP status

Một request trả HTTP 400/403 không chứng minh child không được spawn hoặc không gây side effect. Cần đo:

- Child có được khởi chạy trước khi validation thất bại không?
- Tác vụ có tạo file hoặc kết nối mạng dù request bị từ chối không?
- Tệp output có nằm đúng đường dẫn và ownership không?
- Resource limits có được áp lên **toàn bộ process tree** không?
- Có retry fallback dùng quyền rộng hơn sau lỗi không?
- Log có chứa secrets, raw command hoặc dữ liệu nhạy cảm không?

Sử dụng integration test dưới đúng identity và sandbox để kiểm tra hành vi thực, không chỉ mock API gọi process.

## 16. Những sai lầm thường gặp

### “Chỉ cần chạy dưới non-root là đủ”

Không đủ. Tiến trình có thể vẫn có capabilities mạnh, quyền đọc secrets, writable mount nhạy cảm, socket runtime hoặc cloud credential rộng. Cần kiểm tra **effective capabilities**, file ACL, volumes, network và identity ứng dụng.

### “NoNewPrivileges tự động loại bỏ mọi quyền”

Sai. Cơ chế này ngăn một số cách **nhận quyền mới qua exec**; nó không xóa quyền đã có hay tự giới hạn tất cả syscall/network/file access.

### “Dùng container là có sandbox hoàn chỉnh”

Không chính xác. Container có thể chạy privileged, mount host filesystem, nhận capabilities lớn hoặc token quản trị cluster. Phải kiểm tra runtime, user namespace, mounts, seccomp, LSM và policy hạ tầng.

### “Đã drop capabilities thì có thể cho phép shell command tự do”

Không. Shell injection vẫn có thể đọc/ghi dữ liệu trong phạm vi quyền còn lại hoặc gây DoS. Phải ngăn dữ liệu trở thành shell syntax bằng API an toàn và allowlist.

### “Child không có quyền ghi /etc nên không thể gây hại”

Không đủ. Nó có thể phá output, đọc file được cấp quyền, làm đầy disk, gọi network hoặc dùng credential. Cần threat model cho toàn bộ tài nguyên.

### “Từ chối tên file chứa ký tự lạ là đã chống command injection”

Không đủ. Option injection, path traversal, symlink và parser bugs có thể xảy ra dù không có shell metacharacter. Dùng tên/path server tạo và API file/process phù hợp.

### “Timeout làm process luôn dừng sạch”

Không bảo đảm. Direct child có thể bị dừng nhưng grandchildren hoặc các tác vụ phụ vẫn tồn tại. Cần quản lý process group/cgroup/Job Object và cleanup phù hợp.

### “Log đầy đủ stdout/stderr là tốt cho điều tra”

Log không kiểm soát có thể làm lộ credential, đường dẫn nhạy cảm hoặc tăng tải lưu trữ. Ghi mã lỗi, exit code, duration, byte counts và thông tin an toàn; chỉ thu phần nội dung cần thiết theo chính sách.

### “Giảm quyền khiến sản phẩm không chạy, vậy dùng lại root”

Đây là dấu hiệu cần xác định đúng quyền cần thiết hoặc tách tác vụ đặc biệt qua helper được kiểm soát. Không bỏ toàn bộ sandbox để khắc phục một lỗi filesystem permission.

### “Worker process bị giới hạn thì đầu ra tự an toàn”

Không. Tệp được worker tạo vẫn có thể chứa dữ liệu không mong muốn, nội dung gây XSS, template injection hoặc payload cho parser downstream. Khi nhập output vào service chính, phải kiểm tra và xử lý theo ngữ cảnh mới.

## 17. Checklist review pull request và cấu hình triển khai

- [ ] Đã đánh giá có thể dùng API thư viện thay cho shell/process ngoài hay không.
- [ ] Không nối input thành command string cho shell, PowerShell, cmd.exe hoặc tương đương.
- [ ] Executable và tập option do server quyết định; giá trị đi qua schema/enum/range.
- [ ] Có kiểm soát option injection, path traversal, symlink và parser của công cụ.
- [ ] Child/worker chạy dưới dedicated low-privilege identity.
- [ ] Không có sudo, root, capabilities hoặc nhóm đặc quyền không cần thiết.
- [ ] Đã kiểm tra no_new_privs và hạn chế các đường setuid/file-capabilities khi phù hợp.
- [ ] Có chính sách filesystem: code read-only, input read tối thiểu, output writable riêng, scratch quota.
- [ ] Không truyền credential, environment hoặc inherited FD/handle không cần thiết.
- [ ] Network egress giới hạn đúng nhu cầu; không có quyền cloud IAM/cluster API thừa.
- [ ] Với container: không privileged, không host mount/socket nhạy cảm, drop capabilities, seccomp/LSM và user policy phù hợp.
- [ ] Với systemd: kiểm tra User/Group, NoNewPrivileges, capabilities, ProtectSystem và resource limits.
- [ ] Với Windows: service account, ACL, restricted token/integrity và Job Objects được xem xét.
- [ ] Có timeout, CPU/memory/process/output/file size limits và cơ chế cleanup.
- [ ] Lỗi quyền không kích hoạt fallback chạy với quyền rộng hơn.
- [ ] Output được xem là dữ liệu không tin cậy khi chuyển sang bước xử lý tiếp theo.
- [ ] Integration test chứng minh tác vụ hợp lệ vẫn chạy, còn hành động vượt quyền bị OS/runtime từ chối.
- [ ] Effective privilege được kiểm tra lại sau thay đổi image, runtime, deployment, service account và mounts.

## 18. Câu hỏi tự đánh giá

**Câu 1.** Vì sao chạy chương trình con với UID không phải root vẫn chưa đủ để giảm hậu quả OS command injection?

**Gợi ý trả lời:** Process có thể còn quyền qua supplementary groups, capabilities, secret mounts, file descriptors, network access, cloud token hoặc container runtime socket. Phải kiểm tra toàn bộ effective privileges và tài nguyên mà nó sử dụng được.

**Câu 2.** Hai ứng dụng đều dùng argument array với shell=false. Một ứng dụng chạy bằng root, ứng dụng kia chạy bằng account riêng không thể đọc secret. Ứng dụng nào giảm hậu quả tốt hơn nếu parser chương trình con bị khai thác?

**Gợi ý trả lời:** Ứng dụng chạy bằng account ít quyền có phạm vi tác động dự kiến nhỏ hơn. Nhưng cả hai vẫn cần kiểm soát executable, option, input path, output và tài nguyên; shell=false không tự sửa lỗi trong executable.

**Câu 3.** no_new_privs có tự xóa Linux capabilities mà tiến trình đã có không?

**Gợi ý trả lời:** Không. Nó hạn chế nhận quyền mới qua exec theo ngữ nghĩa kernel; capabilities/identity hiện có phải được giảm riêng và xác minh thực tế.

**Câu 4.** Kubernetes Pod có runAsNonRoot=true nhưng mount Docker socket hoặc mang token quản trị cluster. Có thể coi worker ít quyền chưa?

**Gợi ý trả lời:** Chưa. Những tài nguyên đó có thể cấp quyền điều khiển rộng. Cần loại bỏ socket/credential không cần, giới hạn RBAC/IAM, network, mounts và kiểm tra policy hạ tầng.

**Câu 5.** Nếu worker chỉ cần tạo thumbnail, có nên cho nó ghi vào thư mục chứa binary và source code không?

**Gợi ý trả lời:** Không. Nên cho worker đọc input trong staging và ghi output/scratch riêng, còn binary/source/config do tài khoản triển khai đáng tin sở hữu và không writable bởi worker.

**Câu 6.** Tại sao timeout trong execFile không phải cách chắc chắn để dọn toàn bộ các process do công cụ tạo?

**Gợi ý trả lời:** Timeout có thể tác động trực tiếp tới process được gọi, nhưng child/grandchild process hoặc tác vụ phụ vẫn có thể tồn tại tùy chương trình và OS. Nên có process-group/cgroup/Job Object và cleanup theo kiến trúc thực thi.

**Câu 7.** Vì sao một child process không được nhận toàn bộ biến môi trường của web service?

**Gợi ý trả lời:** Môi trường có thể chứa API key, database credential, cloud token và biến ảnh hưởng đến executable/runtime. Child chỉ cần environment tối thiểu phục vụ nhiệm vụ; những secret thừa làm tăng hậu quả khi bị điều khiển.

**Câu 8.** Một chương trình nhận đường dẫn bắt đầu bằng dấu - qua argument array, không qua shell. Có phải không thể bị injection?

**Gợi ý trả lời:** Không. Đây có thể là **option injection** nếu chương trình xem đối số như flag. Cần dùng giao thức đối số có kiểm soát, đường dẫn server tạo, dấu kết thúc option khi công cụ hỗ trợ hoặc API không nhận đường dẫn tự do.

**Câu 9.** Vì sao least privilege không thể thay thế schema validation và output validation?

**Gợi ý trả lời:** Least privilege giới hạn những tài nguyên process có thể tác động, nhưng không bảo đảm logic xử lý đúng hoặc output không độc hại. Input vẫn cần được kiểm tra trước khi chạy; output vẫn cần được xử lý như dữ liệu chưa tin cậy ở downstream.

**Câu 10.** Một worker không có quyền root, nhưng vẫn có thể gọi cloud API xóa toàn bộ dữ liệu trong bucket. Nên giảm quyền ở đâu?

**Gợi ý trả lời:** Giảm quyền **cloud IAM/workload identity** cho đúng bucket/path/operation, đồng thời kiểm tra network, service account và credentials. UID trong container không quyết định quyền ở cloud API.

## Kết luận

**Process privilege giảm là lớp phòng vệ theo chiều sâu nhằm thu nhỏ phạm vi tác động nếu OS command injection hoặc lỗ hổng trong công cụ được gọi vẫn xảy ra.** Hãy tránh shell trước tiên; dùng executable cố định, argument array và allowlist; sau đó chạy worker dưới identity ít quyền, tách file input/output, loại bỏ capabilities, hạn chế quyền nâng qua exec, filesystem, network, credential, syscall và tài nguyên. Không đánh giá mức độ an toàn chỉ qua một cờ như **non-root**, **NoNewPrivileges** hoặc **readOnlyRootFilesystem**: cần xem **effective privileges và những hành động thực tế mà process còn được phép thực hiện**. Tự động kiểm thử cả tác vụ thành công lẫn hành động bị cấm sẽ biến nguyên tắc least privilege thành một ranh giới bảo mật có thể kiểm chứng.
