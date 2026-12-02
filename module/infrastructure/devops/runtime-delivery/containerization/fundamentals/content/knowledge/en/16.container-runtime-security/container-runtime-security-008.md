# Seccomp và giới hạn tập syscall được phép

Trong chương **Bảo mật runtime và giảm quyền của container**, seccomp là một cơ chế của Linux giúp giới hạn những system call (syscall) mà tiến trình được phép gọi. Một ứng dụng có thể cần nhiều syscall để khởi động và xử lý công việc, nhưng không nhất thiết cần toàn bộ giao diện kernel. Seccomp giúp thu hẹp bề mặt tấn công bằng cách cho phép một tập syscall cần thiết và từ chối những syscall còn lại theo chính sách.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào seccomp-BPF trên Linux, cách Docker áp dụng profile mặc định hoặc profile tùy chỉnh, cách đọc và kiểm tra chính sách syscall, cũng như quan hệ giữa seccomp với capabilities, namespaces, filesystem permissions và các cơ chế bảo mật runtime khác.

Sau bài học, người học có thể:

- Giải thích syscall và vai trò của seccomp trong bảo vệ kernel.
- Mô tả cách seccomp-BPF đánh giá syscall và tham số của syscall.
- Phân biệt các hành động ALLOW, ERRNO, KILL, TRAP, LOG và TRACE.
- Hiểu định hướng allowlist của Docker default seccomp profile.
- Khai báo custom seccomp profile cho Docker CLI và Docker Compose.
- Nhận biết giới hạn của seccomp khi lọc đường dẫn file hoặc dữ liệu con trỏ.
- Phân biệt seccomp với Linux capabilities, namespaces, cgroups và LSM.
- Kiểm thử profile theo workload thực tế và xử lý lỗi syscall bị từ chối.

## 1. Syscall là gì?

Ứng dụng thông thường chạy ở user space. Khi cần kernel thực hiện một thao tác đặc quyền hoặc truy cập tài nguyên kernel quản lý, ứng dụng gọi system call.

Một số syscall quen thuộc:

| Nhóm công việc | Syscall ví dụ |
|---|---|
| Đọc và ghi dữ liệu | read, write, openat, close |
| Tạo tiến trình | clone, fork, execve, wait4 |
| Quản lý bộ nhớ | mmap, mprotect, munmap, brk |
| Mạng | socket, connect, bind, listen, accept4 |
| Thời gian | clock_gettime, nanosleep |
| Đồng bộ | futex, eventfd |
| Thông tin tiến trình | getpid, getuid, uname |
| Quản lý filesystem | mkdir, unlinkat, renameat, fstat |

Một tiến trình có thể gọi syscall trực tiếp hoặc thông qua thư viện runtime, libc, framework và các thư viện khác. Vì vậy, chỉ nhìn vào source code của ứng dụng không đủ để biết đầy đủ tập syscall cần thiết.

Ví dụ, một API server có thể không trực tiếp gọi mmap trong source code, nhưng runtime hoặc allocator của ngôn ngữ vẫn có thể dùng syscall này để quản lý bộ nhớ.

## 2. Seccomp giới hạn syscall như thế nào?

Seccomp là viết tắt của secure computing mode. Linux cung cấp các chế độ seccomp để giới hạn hành vi syscall của tiến trình. Cơ chế thường được dùng trong container là **seccomp filter**, còn gọi là seccomp-BPF.

Seccomp-BPF cho phép gắn một bộ lọc vào tiến trình. Khi tiến trình gọi syscall, kernel đưa thông tin về syscall và một số tham số vào bộ lọc. Bộ lọc quyết định syscall được phép tiếp tục, bị trả lỗi, gửi signal hoặc xử lý theo hành động khác.

~~~mermaid
flowchart TD
    APP["Ứng dụng trong container"] --> CALL["Gọi syscall"]
    CALL --> FILTER["Seccomp-BPF filter"]
    FILTER --> DECIDE{"Đánh giá syscall và tham số"}
    DECIDE -->|"ALLOW"| KERNEL["Kernel thực hiện syscall"]
    DECIDE -->|"ERRNO"| ERROR["Trả mã lỗi cho ứng dụng"]
    DECIDE -->|"TRAP / KILL"| SIGNAL["Gửi signal hoặc kết thúc tiến trình"]
    DECIDE -->|"LOG / TRACE"| OBSERVE["Ghi log hoặc chuyển cho tracer"]
~~~

Seccomp lọc ở ranh giới syscall giữa user space và kernel. Nó không phải một proxy mạng, firewall hay bộ lọc nội dung file. Mục tiêu là giới hạn giao diện kernel mà tiến trình có thể sử dụng.

### Seccomp filter có thể kiểm tra điều gì?

Filter có thể đánh giá:

- Số syscall.
- Kiến trúc syscall (architecture/ABI).
- Các giá trị tham số syscall ở dạng số nguyên.
- Điều kiện so sánh trên một tham số, ví dụ bằng, khác, lớn hơn hoặc kiểm tra bitmask.

Seccomp filter không thể dereference con trỏ để đọc chuỗi hoặc cấu trúc dữ liệu tùy ý trong bộ nhớ tiến trình. Vì vậy, không thể dùng seccomp để kiểm tra nội dung đường dẫn file được truyền qua con trỏ của openat, rồi chỉ cho phép một thư mục cụ thể.

Muốn giới hạn đường dẫn hoặc quyền truy cập file, cần kết hợp filesystem permissions, mount read-only, mount namespace, AppArmor hoặc SELinux tùy môi trường.

## 3. Seccomp và vòng đời tiến trình

Seccomp filter được gắn với tiến trình/thread theo quy tắc của kernel. Khi tiến trình tạo tiến trình con, các filter được kế thừa; filter cũng tiếp tục có hiệu lực khi tiến trình gọi exec để chạy chương trình khác.

Điều này có ý nghĩa với container:

- Runtime có thể thiết lập seccomp trước khi chạy entrypoint của container.
- Ứng dụng và các tiến trình con thường tiếp tục chịu filter đã được áp dụng.
- Một tiến trình không thể tự ý gỡ filter đã cài theo cách thông thường.
- Việc áp dụng hoặc đồng bộ filter cho nhiều thread có quy tắc riêng; runtime có thể thiết lập filter trước khi ứng dụng tạo thread.

Seccomp không tự tạo namespace hoặc cgroup. Runtime phối hợp nhiều cơ chế Linux để tạo môi trường container.

## 4. Các hành động của seccomp

Một profile xác định hành động mặc định và có thể đặt hành động riêng cho từng syscall hoặc nhóm syscall.

| Hành động | Ý nghĩa |
|---|---|
| SCMP_ACT_ALLOW | Cho phép syscall tiếp tục |
| SCMP_ACT_ERRNO | Từ chối syscall và trả errno cho tiến trình |
| SCMP_ACT_KILL_PROCESS | Kết thúc toàn bộ tiến trình |
| SCMP_ACT_KILL_THREAD | Kết thúc thread gọi syscall |
| SCMP_ACT_TRAP | Gửi SIGSYS để xử lý syscall bị chặn |
| SCMP_ACT_LOG | Ghi nhận syscall theo khả năng logging của kernel rồi tiếp tục |
| SCMP_ACT_TRACE | Thông báo cho tracer như ptrace xử lý theo cơ chế tương ứng |
| SCMP_ACT_NOTIFY | Chuyển yêu cầu tới supervisor qua cơ chế seccomp user notification |

Khả năng hỗ trợ từng action phụ thuộc phiên bản kernel và runtime. Không phải mọi host đều hỗ trợ toàn bộ action.

### Chọn hành động mặc định

Với profile allowlist, thường chọn:

- defaultAction là SCMP_ACT_ERRNO để từ chối syscall không được liệt kê.
- Cho phép rõ ràng các syscall mà ứng dụng cần.

ERRNO thường dễ chẩn đoán hơn KILL vì ứng dụng nhận được lỗi thay vì bị kết thúc ngay. Tuy nhiên, ứng dụng có thể xử lý lỗi không tốt hoặc không khởi động nếu thiếu syscall cần thiết.

Với profile dùng cho quan sát, LOG có thể giúp hiểu workload nhưng không phải action từ chối. Logging còn phụ thuộc kernel và cấu hình audit/logging.

Không dùng KILL_PROCESS làm hành động mặc định cho profile thử nghiệm đầu tiên: một syscall bị thiếu có thể khiến container thoát ngay, làm khó quá trình tìm nguyên nhân.

## 5. Docker default seccomp profile

Docker Engine áp dụng **default seccomp profile** cho Linux container nếu người vận hành không chọn profile khác và không vô hiệu hóa cơ chế này. Profile mặc định được thiết kế theo hướng allowlist:

- Một tập syscall được phép theo nhu cầu phổ biến của ứng dụng container.
- Các syscall có rủi ro cao hoặc không cần thiết thường bị từ chối.
- Một số quy tắc có thể phụ thuộc capability mà container được cấp.
- Profile có thể thay đổi theo phiên bản Docker Engine và runtime.

Default profile là điểm khởi đầu cho phần lớn workload. Nó giúp giảm bề mặt tấn công mà không yêu cầu người triển khai tự viết profile cho mọi ứng dụng.

Không nên giả định profile mặc định cho phép mọi syscall. Một ứng dụng đặc thù có thể cần syscall không nằm trong allowlist, dẫn tới lỗi khi chạy.

### Seccomp mặc định không phải chính sách bảo mật duy nhất

Docker còn có các cơ chế như:

- Linux capabilities để giới hạn nhóm quyền đặc biệt.
- Namespace để cô lập process, network, mount, IPC và các tài nguyên khác.
- Cgroups để kiểm soát tài nguyên.
- AppArmor hoặc SELinux để áp dụng chính sách truy cập đối tượng.
- Read-only root filesystem và mount options để giới hạn ghi dữ liệu.
- No-new-privileges để ngăn tiến trình nhận thêm quyền qua cơ chế như setuid/setgid.

Seccomp bổ sung cho các cơ chế đó. Một syscall được seccomp cho phép vẫn có thể thất bại vì thiếu capability, quyền filesystem hoặc chính sách LSM.

## 6. Custom seccomp profile thay thế profile mặc định

Khi khai báo custom seccomp profile cho Docker, profile tùy chỉnh được dùng thay cho default profile; không nên giả định Docker sẽ tự động hợp nhất các rule tùy chỉnh với toàn bộ rule mặc định.

Điều này rất quan trọng. Một custom profile có defaultAction là ALLOW và chỉ chặn vài syscall có thể vô tình cho phép nhiều syscall mà default profile trước đó đã chặn.

Nếu cần profile tùy chỉnh:

1. Bắt đầu từ profile phù hợp với phiên bản Docker/runtime đang dùng.
2. Giữ các quy tắc architecture và syscall cần thiết.
3. Chỉ thay đổi những syscall có lý do rõ ràng.
4. Kiểm thử đầy đủ startup, request, shutdown và tác vụ nền.
5. Quản lý profile cùng phiên bản ứng dụng và môi trường triển khai.

Không tạo một profile vài dòng rồi coi đó là bản thay thế tương đương với Docker default profile.

## 7. Cấu trúc seccomp profile dạng JSON

Seccomp profile của Docker thường được biểu diễn bằng JSON. Các trường quan trọng gồm:

- defaultAction: action áp dụng khi không có rule cụ thể phù hợp.
- defaultErrnoRet: errno trả về khi action mặc định là ERRNO, nếu được khai báo.
- architectures: các kiến trúc/ABI được profile hỗ trợ.
- syscalls: danh sách rule syscall, mỗi rule có tên syscall, action và có thể có điều kiện tham số.

Ví dụ minh họa một allowlist nhỏ cho một chương trình Linux x86-64 rất đơn giản:

~~~json
{
  "defaultAction": "SCMP_ACT_ERRNO",
  "defaultErrnoRet": 1,
  "architectures": [
    "SCMP_ARCH_X86_64"
  ],
  "syscalls": [
    {
      "names": [
        "read",
        "write",
        "close",
        "fstat",
        "newfstatat",
        "lseek",
        "mmap",
        "mprotect",
        "munmap",
        "brk",
        "rt_sigaction",
        "rt_sigprocmask",
        "rt_sigreturn",
        "exit",
        "exit_group",
        "arch_prctl",
        "set_tid_address",
        "set_robust_list",
        "prlimit64",
        "getrandom",
        "futex",
        "clock_gettime",
        "openat"
      ],
      "action": "SCMP_ACT_ALLOW"
    }
  ]
}
~~~

Profile này chỉ minh họa cấu trúc allowlist và không phải profile production dùng chung. Chương trình thực tế có thể cần thêm syscall để khởi động, phân giải DNS, mở kết nối mạng, ghi log, tạo thread hoặc shutdown. Danh sách kiến trúc cũng cần phù hợp với image và host; ví dụ trên chỉ khai báo x86-64.

Với ứng dụng đa kiến trúc, phải xác định ABI và syscall tương ứng cho từng platform. Không sao chép nguyên danh sách syscall x86-64 sang ARM64 mà không kiểm tra.

## 8. Rule theo tham số syscall

Seccomp có thể kiểm tra tham số syscall ở dạng số nguyên. Ví dụ, rule có thể chỉ cho phép một giá trị cụ thể của tham số hoặc kiểm tra một nhóm bit.

Một rule có thể có dạng:

~~~json
{
  "names": [
    "some_syscall"
  ],
  "action": "SCMP_ACT_ALLOW",
  "args": [
    {
      "index": 0,
      "value": 0,
      "op": "SCMP_CMP_EQ"
    }
  ]
}
~~~

Trong ví dụ minh họa:

- names xác định syscall áp dụng rule.
- index là vị trí tham số syscall, bắt đầu từ 0.
- value là giá trị so sánh.
- op là phép so sánh.

Các phép so sánh thường gặp gồm:

| Operator | Ý nghĩa |
|---|---|
| SCMP_CMP_EQ | Bằng |
| SCMP_CMP_NE | Khác |
| SCMP_CMP_LT | Nhỏ hơn |
| SCMP_CMP_LE | Nhỏ hơn hoặc bằng |
| SCMP_CMP_GT | Lớn hơn |
| SCMP_CMP_GE | Lớn hơn hoặc bằng |
| SCMP_CMP_MASKED_EQ | So sánh theo bitmask |

Đây là cấu trúc minh họa; syscall và tham số phải được chọn theo tài liệu kernel/runtime. Không dùng tên some_syscall trong profile thật.

### Giới hạn khi lọc tham số

Seccomp nhìn thấy giá trị thanh ghi được truyền vào syscall, nhưng không đọc nội dung vùng nhớ mà một tham số con trỏ trỏ tới. Ví dụ, openat nhận một con trỏ tới chuỗi đường dẫn. Seccomp có thể kiểm tra các tham số số khác của openat, nhưng không thể đọc chuỗi để cho phép /data/file.txt và từ chối /etc/shadow.

Để giới hạn đường dẫn, hãy dùng quyền filesystem, mount namespace, read-only mount, AppArmor hoặc SELinux.

## 9. Áp dụng custom profile bằng Docker CLI

Giả sử profile được lưu trên host tại một đường dẫn tuyệt đối:

~~~bash
docker run --rm \
  --security-opt seccomp=/absolute/path/to/seccomp-profile.json \
  my-api:1.0
~~~

Docker daemon cần đọc được profile tại đường dẫn được cung cấp theo môi trường chạy daemon. Với Docker Desktop, đường dẫn và khả năng chia sẻ file phụ thuộc cách Desktop chuyển cấu hình tới Linux VM; cần kiểm tra trên môi trường thực tế.

Đối với container đang chạy, thay đổi profile yêu cầu tạo lại container với cấu hình mới. Không thể coi việc sửa file JSON trên host là đã thay đổi filter của tiến trình hiện hữu.

### Xem xét profile mặc định

Nếu không cần profile tùy chỉnh, không khai báo seccomp option. Docker sẽ sử dụng profile mặc định theo cấu hình của Engine.

Không dùng:

~~~bash
docker run --security-opt seccomp=unconfined my-api:1.0
~~~

trong triển khai thông thường. unconfined vô hiệu hóa seccomp filter cho container; chỉ cân nhắc trong chẩn đoán có kiểm soát để xác định lỗi có liên quan seccomp hay không, sau đó khôi phục profile bảo vệ.

## 10. Khai báo seccomp trong Docker Compose

Compose có thể truyền security option cho từng service:

~~~yaml
services:
  api:
    image: my-api:1.0
    security_opt:
      - seccomp=/absolute/path/to/seccomp-profile.json
      - no-new-privileges:true

  database:
    image: postgres:16
    security_opt:
      - no-new-privileges:true
~~~

Trong ví dụ:

- API dùng profile seccomp tùy chỉnh.
- API và database đều bật no-new-privileges.
- Database không khai báo seccomp tùy chỉnh nên tiếp tục dùng profile mặc định của Docker.

Đường dẫn profile cần được phân giải và truy cập được bởi Docker daemon. Hãy dùng đường dẫn đúng với host hoặc môi trường Docker Desktop đang chạy.

Nếu chỉ muốn dùng Docker default seccomp profile, bỏ dòng seccomp khỏi security_opt. Không cần khai báo một profile mặc định giả định.

Sau khi sửa Compose file:

~~~bash
docker compose config --quiet
docker compose up -d --force-recreate api
~~~

Kiểm tra container mới được tạo với cấu hình dự kiến:

~~~bash
docker inspect api
docker compose ps
~~~

docker inspect giúp kiểm tra cấu hình bảo mật được khai báo cho container. Việc xác nhận filter thực sự được kernel áp dụng có thể cần kiểm tra runtime, log hoặc hành vi syscall trong môi trường thử nghiệm.

## 11. Seccomp, capabilities và no-new-privileges

Seccomp và Linux capabilities giải quyết các lớp khác nhau.

Capabilities chia nhỏ quyền quản trị truyền thống của root thành các nhóm quyền như:

- CAP_NET_ADMIN: quản trị một số cấu hình mạng.
- CAP_SYS_ADMIN: nhóm quyền rất rộng liên quan nhiều thao tác quản trị.
- CAP_SYS_PTRACE: kiểm tra hoặc điều khiển tiến trình khác theo phạm vi cho phép.
- CAP_SYS_CHROOT: sử dụng chroot.

Seccomp giới hạn syscall được gọi. Capabilities quyết định tiến trình có quyền thực hiện một số thao tác đặc quyền hay không.

Ví dụ:

- Seccomp cho phép syscall mount, nhưng tiến trình vẫn có thể bị từ chối vì thiếu CAP_SYS_ADMIN.
- Tiến trình có capability phù hợp nhưng seccomp chặn syscall mount, thao tác vẫn thất bại.
- No-new-privileges ngăn tiến trình nhận thêm quyền qua một số cơ chế như setuid/setgid khi exec.

Một cấu hình Docker thường kết hợp:

~~~bash
docker run -d \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --security-opt seccomp=/absolute/path/to/seccomp-profile.json \
  my-api:1.0
~~~

Chỉ thêm lại capability thật sự cần thiết cho ứng dụng. Không cấp CAP_SYS_ADMIN chỉ để xử lý một lỗi syscall mà chưa xác định nguyên nhân.

## 12. Seccomp phối hợp với namespaces, cgroups và LSM

Các cơ chế bảo vệ container bổ sung cho nhau:

| Cơ chế | Câu hỏi mà cơ chế giải quyết |
|---|---|
| Namespaces | Tiến trình nhìn thấy tài nguyên và đối tượng nào? |
| Cgroups | Nhóm tiến trình được sử dụng bao nhiêu tài nguyên? |
| Capabilities | Tiến trình có những quyền đặc biệt nào? |
| Seccomp | Tiến trình được gọi syscall nào? |
| AppArmor/SELinux | Tiến trình được truy cập đối tượng nào theo chính sách LSM? |
| Filesystem permissions | UID/GID và mode có cho phép thao tác file không? |
| No-new-privileges | Tiến trình có thể nhận thêm quyền qua exec hay không? |

Không cơ chế nào thay thế hoàn toàn cơ chế khác. Ví dụ, seccomp có thể chặn syscall ptrace, nhưng LSM và capability vẫn có vai trò trong việc giới hạn khả năng quan sát tiến trình.

## 13. Quan sát syscall trước khi viết profile

Không nên đoán tập syscall mà ứng dụng cần. Hãy quan sát ứng dụng trong các tình huống đại diện:

- Khởi động lần đầu.
- Xử lý request bình thường.
- Tải cao hoặc số kết nối lớn.
- Kết nối database, DNS và message broker.
- Đọc/ghi file, upload/download.
- Tạo worker/thread hoặc chạy job nền.
- Reload cấu hình và shutdown.

Trên Linux, strace có thể ghi nhận syscall:

~~~bash
strace -f -c -p 1234
~~~

Hoặc chạy chương trình dưới strace trong môi trường thử nghiệm:

~~~bash
strace -f -c /app/server
~~~

Tùy chọn -f theo dõi tiến trình con; -c tổng hợp số lần gọi syscall. Có thể dùng tùy chọn lọc syscall hoặc ghi trace chi tiết khi cần tìm một lời gọi cụ thể.

Strace sử dụng cơ chế ptrace. Nếu profile hoặc capability chặn ptrace, việc trace bên trong container có thể thất bại. Có thể quan sát từ host hoặc dùng môi trường debug riêng, nhưng không nên mở rộng quyền cho container production chỉ để thuận tiện trace.

Syscall quan sát được trong một lần chạy không chắc bao phủ toàn bộ đường đi của ứng dụng. Cần lặp lại trên nhiều kịch bản và môi trường.

## 14. Kiểm thử custom profile theo từng bước

Một quy trình thực tế:

1. Xác định image, phiên bản runtime, kiến trúc host và kernel.
2. Ghi nhận profile seccomp mặc định đang dùng.
3. Quan sát syscall của workload đại diện.
4. Tạo bản sao profile phù hợp làm điểm khởi đầu.
5. Thay đổi một nhóm rule nhỏ và có lý do.
6. Chạy container với profile mới trong môi trường kiểm thử.
7. Kiểm tra startup, request, tác vụ nền, I/O, network và shutdown.
8. Thu thập lỗi EPERM, ENOSYS, SIGSYS hoặc log kernel liên quan.
9. Điều chỉnh rule và lặp lại kiểm thử.
10. Lưu profile cùng version control, review và quy trình phát hành.

Không triển khai profile chưa được kiểm thử vào production. Một profile quá chặt có thể làm ứng dụng lỗi ở một nhánh code chỉ được gọi khi có sự kiện hiếm.

## 15. Nhận biết syscall bị seccomp từ chối

Hành vi phụ thuộc action của rule:

- Với ERRNO, syscall trả về lỗi như EPERM hoặc errno được cấu hình.
- Với TRAP, tiến trình nhận SIGSYS; ứng dụng có thể kết thúc hoặc xử lý signal.
- Với KILL, tiến trình hoặc thread bị kết thúc theo action.
- Với LOG, syscall được ghi nhận theo cơ chế logging hỗ trợ rồi tiếp tục.

Một số ứng dụng không báo rõ syscall bị chặn mà chỉ thể hiện lỗi cấp cao như không khởi động được, không tạo thread hoặc không mở được socket.

Khi điều tra:

- Xem log ứng dụng và exit code.
- Kiểm tra trạng thái container và thời điểm lỗi.
- Dùng strace trong môi trường debug nếu có thể.
- Kiểm tra audit/kernel log khi action và kernel hỗ trợ logging.
- So sánh với lần chạy dùng profile mặc định.
- Thử nghiệm profile tùy chỉnh có kiểm soát để xác định rule liên quan.

Không mặc định rằng EPERM luôn do seccomp. Thiếu capability, filesystem permission, LSM hoặc namespace cũng có thể tạo lỗi tương tự.

## 16. Khi nào nên dùng seccomp tùy chỉnh?

Custom profile có ích khi:

- Ứng dụng có workload ổn định và syscall cần thiết đã được quan sát.
- Có yêu cầu giảm bề mặt tấn công hơn profile mặc định.
- Một nhóm container chạy workload chuyên biệt với tập syscall nhỏ.
- Tổ chức có quy trình kiểm thử, versioning và cập nhật profile.

Không nên tạo custom profile chỉ để có thêm một file cấu hình bảo mật. Nếu profile khó bảo trì, dễ sai hoặc chưa được kiểm thử, Docker default profile có thể là lựa chọn an toàn và thực tế hơn.

### Những workload cần thận trọng

Các ứng dụng sau có thể cần tập syscall khác nhau theo phiên bản hoặc tính năng:

- Runtime ngôn ngữ và ứng dụng tạo nhiều thread.
- Database và hệ thống lưu trữ.
- Ứng dụng xử lý network hoặc packet đặc thù.
- Công cụ build, debugger và tracing.
- Phần mềm quản lý container hoặc hệ thống cần thao tác namespace.
- Ứng dụng dùng JIT, sandbox lồng nhau hoặc syscall mới của kernel.

Hãy kiểm tra tính năng thực sự được bật thay vì suy luận từ tên sản phẩm.

## 17. Những lỗi thiết kế profile thường gặp

**Dùng defaultAction ALLOW rồi chặn một vài syscall mà nghĩ đó là allowlist.** Đây là denylist. Custom profile có thể thay thế profile mặc định của Docker và vô tình cho phép nhiều syscall hơn. Cần hiểu rõ defaultAction.

**Tạo allowlist quá ngắn.** Ứng dụng có thể cần syscall từ runtime, libc, DNS resolver, TLS, thread library hoặc logging. Hãy quan sát workload và kiểm thử.

**Không khai báo đúng architecture.** Syscall number và ABI có thể khác nhau giữa x86-64, ARM64 và các ABI khác. Profile phải phù hợp với platform.

**Cố lọc đường dẫn bằng seccomp.** Seccomp không đọc chuỗi đường dẫn qua con trỏ. Dùng filesystem permission, mount và LSM.

**Dùng SCMP_ACT_KILL cho mọi syscall không có trong danh sách.** Một syscall hợp lệ nhưng bị bỏ sót có thể kết thúc ứng dụng. Trong quá trình xây dựng profile, ERRNO thường dễ chẩn đoán hơn.

**Tắt seccomp để ứng dụng chạy được rồi quên bật lại.** unconfined làm mất lớp lọc syscall. Nếu cần tạm thời dùng để so sánh, phải giới hạn trong môi trường kiểm thử và khôi phục chính sách.

**Coi seccomp là thay thế capabilities.** Cho phép syscall không cấp capability cần thiết; cấp capability cũng không buộc seccomp phải cho phép syscall.

**Không kiểm thử đường đi hiếm.** Startup thành công chưa đủ. Job nền, reload, xử lý lỗi và shutdown có thể gọi syscall khác.

## 18. Thực hành: kiểm tra default seccomp và một custom profile

### Bước 1: Chạy container với cấu hình mặc định

~~~bash
docker run --rm alpine:3.21 sh -c 'echo seccomp-default-active'
~~~

Không chỉ định security-opt seccomp nên Docker sử dụng cấu hình mặc định của Engine theo chế độ runtime hiện tại.

### Bước 2: Kiểm tra cấu hình container

~~~bash
docker inspect <container-id>
~~~

Kiểm tra các trường bảo mật và cấu hình host/runtime được Docker công bố. Không phải mọi chi tiết filter kernel đều được hiển thị đầy đủ qua inspect.

### Bước 3: Tạo profile thử nghiệm

Tạo file seccomp-lab.json với defaultAction ERRNO và allowlist nhỏ đã được điều chỉnh cho đúng kiến trúc và chương trình lab. Không dùng ví dụ allowlist tối giản trong bài này làm profile production.

### Bước 4: Chạy container với profile thử nghiệm

~~~bash
docker run --rm \
  --security-opt seccomp=/absolute/path/to/seccomp-lab.json \
  my-static-lab:1.0
~~~

Quan sát container có khởi động và hoàn tất tác vụ hay không. Nếu syscall cần thiết bị từ chối, ghi nhận lỗi và xác định rule cần bổ sung.

### Bước 5: So sánh hành vi

Chạy cùng workload:

- Một lần với Docker default profile.
- Một lần với custom profile.
- Một lần trong môi trường debug có kiểm soát nếu cần xác định rule.

Ghi nhận syscall khác biệt, log, exit code và kết quả nghiệp vụ. Không dùng unconfined làm cấu hình phát hành cuối cùng.

### Bước 6: Chuyển cấu hình vào Compose

~~~yaml
services:
  api:
    image: my-api:1.0
    security_opt:
      - seccomp=/absolute/path/to/seccomp-lab.json
      - no-new-privileges:true
    cap_drop:
      - ALL
~~~

Kiểm tra cấu hình:

~~~bash
docker compose config --quiet
docker compose up -d --force-recreate api
docker compose logs --tail=100 api
~~~

Chỉ giữ custom profile khi đã kiểm thử đầy đủ và có quy trình cập nhật profile khi ứng dụng hoặc runtime thay đổi.

## 19. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Vì sao seccomp có thể giảm bề mặt tấn công của container?
2. Phân biệt syscall với system call wrapper trong thư viện ứng dụng.
3. Một profile có defaultAction là SCMP_ACT_ERRNO và chỉ cho phép các syscall được liệt kê thuộc mô hình allowlist hay denylist?
4. Vì sao custom seccomp profile cần được xây dựng dựa trên profile mặc định và workload thực tế?
5. Seccomp có thể cho phép openat chỉ khi đường dẫn là /data/report.txt không? Giải thích giới hạn con trỏ.
6. Một syscall trả về EPERM. Những cơ chế nào ngoài seccomp cũng có thể gây lỗi tương tự?
7. Vì sao nproc hoặc mmap của runtime có thể cần được tính đến khi xây dựng profile?
8. Tại sao profile x86-64 không nên được giả định là phù hợp cho ARM64?
9. Phân biệt seccomp với capabilities và no-new-privileges.
10. Khi nào nên giữ Docker default profile thay vì tạo custom profile?
11. Vì sao strace có thể không hoạt động bên trong container bị hạn chế ptrace?
12. Một ứng dụng chỉ lỗi khi shutdown. Cần kiểm thử và quan sát những syscall nào trong giai đoạn đó?

## 20. Ghi nhớ

- Syscall là giao diện để tiến trình yêu cầu kernel thực hiện thao tác; seccomp giới hạn những syscall tiến trình được phép gọi.
- Seccomp-BPF đánh giá syscall, kiến trúc và một số tham số dạng số; nó không đọc chuỗi đường dẫn qua con trỏ.
- Docker áp dụng default seccomp profile cho Linux container theo cấu hình thông thường; profile mặc định có định hướng allowlist.
- Custom profile thay thế profile mặc định trong cấu hình Docker; không giả định các rule sẽ được tự động hợp nhất.
- defaultAction ERRNO cùng danh sách syscall ALLOW là một cách xây dựng allowlist; cần kiểm thử đầy đủ workload.
- Docker CLI dùng security-opt seccomp; Compose dùng security_opt cho từng service.
- Seccomp bổ sung cho capabilities, namespaces, cgroups, filesystem permissions, AppArmor/SELinux và no-new-privileges.
- Quan sát syscall trong startup, request, tác vụ nền, I/O và shutdown trước khi viết profile.
- Phân biệt lỗi do seccomp với lỗi do capability, filesystem permission hoặc LSM.
- Không dùng unconfined hoặc profile thử nghiệm làm cấu hình production; quản lý profile theo version và kiểm thử sau mỗi thay đổi.
