# System call và vai trò của seccomp

## 1. Đặt vấn đề: ứng dụng trong container vẫn sử dụng kernel của host

Một tiến trình trong container Linux có thể được cô lập bởi namespace, giới hạn tài nguyên bằng cgroups, chạy bằng tài khoản không phải root và sử dụng image đã được quét lỗ hổng. Tuy nhiên, khi ứng dụng cần mở file, tạo tiến trình, giao tiếp mạng hoặc quản lý bộ nhớ, nó vẫn gọi **system call (syscall)** để yêu cầu Linux kernel thực hiện công việc. Kernel là một thành phần được chia sẻ giữa các container trên cùng host.

Nếu kẻ tấn công khai thác được lỗ hổng trong ứng dụng và giành khả năng thực thi mã trong container, họ có thể cố gọi các syscall mà nghiệp vụ bình thường không cần. **seccomp** (secure computing) cho phép đặt một bộ lọc ở ranh giới syscall để từ chối hoặc xử lý đặc biệt những lời gọi không được chấp thuận. Seccomp là một thành phần quan trọng của **chính sách kernel** trong module **DEVSECOPS_CONTAINER_SECURITY**, nối kết bảo mật image và chuỗi cung ứng phần mềm với cơ chế bảo vệ workload ở runtime.

Ví dụ: một API chỉ xử lý HTTP và ghi log thường không cần thực hiện thao tác mount filesystem hoặc quản lý cấu hình kernel. Một chính sách seccomp phù hợp có thể làm giảm khả năng một tiến trình đã bị xâm nhập sử dụng các giao diện kernel đó, ngay cả khi ứng dụng tồn tại lỗi. Seccomp **không** tự sửa lỗi ứng dụng, xác minh image, hạn chế mạng hay thay thế phân quyền Linux.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả đường đi từ lời gọi thư viện ở user space đến syscall và kernel.
2. Giải thích cơ chế seccomp, các chế độ hoạt động, bộ lọc BPF và các hành động xử lý syscall.
3. Phân biệt seccomp với Linux capabilities, namespaces, cgroups, AppArmor/SELinux, Pod Security và network policy.
4. Đọc và đánh giá cấu hình seccomp cho Docker và Kubernetes.
5. Quan sát seccomp của tiến trình trong lab mà không phải vô hiệu hóa bảo vệ.
6. Điều tra lỗi do syscall bị từ chối, xây dựng chính sách theo workload và đặt seccomp trong mô hình phòng thủ nhiều lớp.

## 2. System call là gì?

Ứng dụng chạy trong **user space** thường không được trực tiếp điều khiển tài nguyên đặc quyền của hệ điều hành. Khi cần dùng chức năng do kernel quản lý, ứng dụng đi qua **giao diện system call**. Kernel xác minh yêu cầu và áp các kiểm soát quyền, tài nguyên, bảo mật phù hợp.

~~~mermaid
flowchart TD
    A["Ứng dụng / thư viện trong user space"] --> B["Hàm thư viện hoặc syscall wrapper"]
    B --> C["Kiến trúc CPU: chuyển vào kernel qua syscall entry"]
    C --> S["seccomp filter (nếu được áp)"]
    S -->|"Cho phép tiếp tục"| D["Các kiểm tra kernel khác:<br/>capabilities, DAC, LSM, namespaces, cgroups..."]
    S -->|"Từ chối / tín hiệu / thông báo"| E["Không thực hiện syscall theo đường thông thường"]
    D --> F["Chức năng kernel / driver / tài nguyên"]
    F --> G["Giá trị trả về hoặc lỗi về user space"]
~~~

Sơ đồ có tính khái niệm. Thứ tự kiểm tra cụ thể bên trong kernel phụ thuộc syscall, đường thực thi và cơ chế bảo mật. Điểm cần nhớ là seccomp đánh giá **lời gọi vào kernel** chứ không trực tiếp phân tích ý định nghiệp vụ của request HTTP hay logic ứng dụng.

### 2.1. Ví dụ các nhóm syscall

| Nhu cầu của ứng dụng | Syscall ví dụ trên Linux | Rủi ro cần xét khi thiết kế policy |
|---|---|---|
| Đọc, ghi file và descriptor | `openat`, `read`, `write`, `close` | Không được chặn bừa các syscall lõi mà ứng dụng cần |
| Cấp phát bộ nhớ, bảo vệ trang | `mmap`, `mprotect`, `brk` | Một số cơ chế thực thi mã hoặc JIT cần những thao tác cụ thể |
| Tạo và quản lý tiến trình | `clone`, `clone3`, `execve`, `wait4` | Ứng dụng có cần spawn child process/thread hay không? |
| Truyền thông mạng | `socket`, `connect`, `accept4`, `sendmsg`, `recvmsg` | Chặn nhầm có thể khiến API không thể xử lý request |
| Quan sát/điều khiển tiến trình | `ptrace`, `process_vm_readv` | Ít khi cần với web service thông thường; có rủi ro quan sát tiến trình khác |
| Thao tác mount, namespace | `mount`, `umount2`, `unshare`, `setns` | Làm tăng bề mặt quản trị môi trường thực thi |
| Các giao diện kernel chuyên sâu | `bpf`, `perf_event_open`, `keyctl` | Phụ thuộc workload; thường cần đánh giá trước khi cho phép |

Các tên ở bảng là **ví dụ**, không phải danh sách syscall đầy đủ hay một profile triển khai được. Một chương trình dùng thư viện chuẩn có thể gọi nhiều syscall hỗ trợ khởi động, cấp phát, xử lý signal và thread mà lập trình viên không trực tiếp viết.

### 2.2. Phân biệt API, hàm thư viện và syscall

Không phải hàm bạn gọi trong source code ánh xạ một-một tới syscall cùng tên:

- `printf()` là hàm thư viện C; cuối cùng có thể tạo syscall `write` để xuất dữ liệu, nhưng còn phụ thuộc buffer và môi trường.
- `open()` trong nhiều thư viện có thể được hiện thực thông qua `openat`.
- Hàm của ngôn ngữ cấp cao có thể phát sinh nhiều syscall để nạp thư viện, chạy runtime, làm việc với mạng, thread hoặc bộ nhớ.
- Tên và số syscall phụ thuộc **kiến trúc máy**, ABI và phiên bản kernel. `x86_64`, `arm64` và các ABI tương thích có thể có khác biệt.

Vì vậy, một seccomp profile phải được thử với **image, architecture, runtime và workload thực tế**, gồm đường khởi động, xử lý lỗi và dừng ứng dụng; đừng chỉ suy ra danh sách từ vài hàm trong source.

### 2.3. Syscall khác quyền truy cập ứng dụng

Giả sử tiến trình được phép gọi `openat` để đọc cấu hình. Seccomp đơn thuần **không phân biệt đầy đủ** file `/etc/app/config.yml` với một tệp secret khác chỉ bằng tên đường dẫn: tham số đường dẫn là con trỏ đến dữ liệu trong bộ nhớ, và bộ lọc seccomp thông thường không dereference con trỏ để đọc chuỗi path. Quyền truy cập thực tế phải được kiểm soát bằng mount, UID/GID, DAC, AppArmor/SELinux, chính sách cấp secret và những cơ chế liên quan.

Ngược lại, dù file permissions cho phép, seccomp có thể từ chối chính syscall mà tiến trình định sử dụng. Các lớp bảo vệ bổ sung cho nhau.

## 3. Seccomp là gì và hoạt động tại đâu?

**seccomp** là chức năng của Linux kernel để giới hạn các syscall mà một tiến trình được phép thực hiện. Bộ lọc có thể kiểm tra **số syscall**, **kiến trúc** và một số **giá trị đối số** rồi trả về hành động xử lý. Công cụ runtime như Docker, containerd/runc hoặc CRI-O có thể cài bộ lọc khi khởi chạy tiến trình container.

### 3.1. Các chế độ seccomp

Linux cung cấp các chế độ chính:

| Chế độ | Giá trị trong `/proc/<pid>/status` | Ý nghĩa |
|---|---|---|
| Disabled | `Seccomp: 0` | Tiến trình không ở chế độ seccomp |
| Strict | `Seccomp: 1` | Cho phép tập syscall rất hẹp, thường `read`, `write`, `_exit` và `sigreturn`; syscall khác có thể khiến tiến trình bị chấm dứt |
| Filter | `Seccomp: 2` | Dùng các bộ lọc để quyết định hành động theo syscall/đối số |

Chế độ **strict** không phù hợp với phần lớn ứng dụng container thông thường vì các runtime/thư viện cần nhiều syscall. Docker và Kubernetes thường dựa vào **filter mode** thông qua OCI runtime và các chính sách được cấu hình.

Trong filter mode, tiến trình có thể có **nhiều bộ lọc** được áp chồng. Linux chọn kết quả theo quy tắc ưu tiên hành động; cài thêm bộ lọc không phải cách để “nới lỏng” bộ lọc chặt hơn đã có. Một số thao tác cài filter cần tiến trình có `no_new_privs` hoặc đặc quyền thích hợp trong user namespace của tiến trình. Các điều kiện chính xác phụ thuộc API, kernel và phạm vi quyền.

### 3.2. Dữ liệu nào được seccomp filter kiểm tra?

Đầu vào cơ bản cho filter gồm các trường thuộc kiểu dữ liệu kernel `seccomp_data`:

~~~c
struct seccomp_data {
    int nr;                      /* Số syscall */
    __u32 arch;                  /* Kiến trúc/ABI */
    __u64 instruction_pointer;   /* Địa chỉ lệnh gọi */
    __u64 args[6];               /* Các đối số syscall */
};
~~~

Đây là biểu diễn học thuật của interface kernel. Bộ lọc có thể so sánh syscall number hoặc giá trị đối số như flags. Tuy nhiên, **nó không có khả năng đọc tùy ý nội dung phía sau con trỏ user-space**. Việc kiểm tra địa chỉ lệnh như một biện pháp bảo mật tổng quát cũng không đáng tin cậy nếu tiến trình có thể điều khiển luồng thực thi.

### 3.3. Seccomp BPF có phải eBPF không?

Bộ lọc seccomp truyền thống được viết ở dạng **classic BPF (cBPF)** đã được kernel kiểm tra, hoặc được tạo thông qua thư viện **libseccomp**. Không nên nhầm với mọi chương trình **eBPF** dùng để quan sát network, syscall hay runtime. Một hệ thống có thể dùng eBPF để **phát hiện** hành vi bất thường và seccomp để **giới hạn** syscall; hai cơ chế có thể cùng hiện diện nhưng có mục đích và giao diện khác nhau.

Thông thường người vận hành không viết BPF bytecode thủ công. Họ dùng profile JSON theo định dạng mà OCI runtime hỗ trợ hoặc cấu hình `seccompProfile` của Kubernetes.

## 4. Khi một syscall khớp bộ lọc, điều gì xảy ra?

Không phải mọi profile đều trả lời “cho phép” hay “chặn” theo một cách giống nhau. Linux có nhiều hành động; libseccomp và OCI runtime biểu diễn chúng bằng các tên tương ứng.

| Hành động | Tác dụng điển hình | Tình huống sử dụng/lưu ý |
|---|---|---|
| `SCMP_ACT_ALLOW` | Syscall đi tiếp qua đường xử lý kernel bình thường | Không có nghĩa kernel chắc chắn chấp nhận; các kiểm tra quyền khác vẫn áp dụng |
| `SCMP_ACT_ERRNO` | Trả về mã lỗi cấu hình, thường `EPERM` | Dễ dùng để từ chối có thể dự đoán được, nhưng có thể làm ứng dụng hỏng nếu syscall thực sự cần |
| `SCMP_ACT_KILL_PROCESS` | Kết thúc toàn bộ process khi phát sinh syscall bị cấm | Phù hợp chính sách rất nghiêm ngặt; có thể ảnh hưởng tính sẵn sàng |
| `SCMP_ACT_KILL_THREAD` | Kết thúc thread gây vi phạm | Hành vi nguy hiểm với ứng dụng đa luồng; xử lý tùy ngữ cảnh |
| `SCMP_ACT_TRAP` | Gửi `SIGSYS` để xử lý vi phạm | Hữu ích cho công cụ quan sát/điều tra chuyên biệt |
| `SCMP_ACT_LOG` | Ghi log theo điều kiện hỗ trợ và cho syscall tiếp tục | Không phải cơ chế chặn; khả năng log chịu tác động cấu hình kernel/audit |
| `SCMP_ACT_TRACE` | Cho phép cơ chế ptrace supervisor can thiệp khi được cấu hình | Không nên mặc định dùng để tạo sandbox; tương tác với tracer và kernel cần đánh giá kỹ |
| `SCMP_ACT_NOTIFY` | Gửi yêu cầu tới một tiến trình giám sát qua user notification (khi được hỗ trợ) | Cơ chế nâng cao; cần listener, bảo đảm xử lý đúng quyền và rủi ro race |

Thứ tự **ưu tiên hành động** không chỉ là thứ tự dòng trong file JSON. Nếu nhiều filter cùng áp, kernel dùng thứ tự ưu tiên hành động do kernel định nghĩa. Khi triển khai hoặc phân tích chi tiết, đối chiếu tài liệu `seccomp(2)` và phiên bản kernel thay vì suy luận từ cách sắp xếp rule.

Một syscall bị trả `EPERM` không tự chứng minh là bị seccomp chặn: Linux capabilities, DAC, LSM, quyền namespace hay các cơ chế khác cũng có thể tạo cùng lỗi. Tương tự, `SIGSYS` có thể liên quan đến seccomp trap nhưng phải được đối chiếu log và cấu hình.

### 4.1. Vì sao không chỉ “kill” mọi syscall lạ?

Một ứng dụng có thể thử syscall mới rồi quay về cơ chế cũ nếu kernel báo `ENOSYS` (không hỗ trợ). Nếu profile trả `EPERM` hoặc kill tiến trình, đường fallback có thể không hoạt động. Ví dụ một số phiên bản runtime/thư viện thử `clone3` hoặc syscall mới trước khi dùng đường cũ.

Thiết kế action vì thế là quyết định giữa **mức giới hạn**, **tính tương thích**, **khả năng chẩn đoán** và **tác động khi lỗi**. Không chọn `KILL_PROCESS` cho mọi trường hợp chỉ vì nghe nghiêm ngặt hơn.

### 4.2. User notification không phải cơ chế ủy quyền thần kỳ

Seccomp user notification cho phép một tiến trình giám sát nhận một số yêu cầu syscall và quyết định cách xử lý theo giao thức của kernel. Đây là tính năng nâng cao dùng trong một số thiết kế sandbox hoặc runtime. Cần xét cẩn thận:

- Ai được tạo và nắm giữ listener?
- Giám sát viên xác thực yêu cầu và đối tượng như thế nào?
- Có tồn tại **time-of-check/time-of-use** khi tham số trỏ vào bộ nhớ bị thay đổi không?
- Điều gì xảy ra nếu supervisor chậm, lỗi hoặc bị chiếm quyền?

Không mặc định user notification là cách thay thế các cơ chế kiểm soát file, mạng và đặc quyền; nó cần một kiến trúc tin cậy được thiết kế riêng.

## 5. Seccomp bảo vệ được gì, không bảo vệ được gì?

~~~mermaid
flowchart LR
    A["Tiến trình container bị khai thác"] --> B["Thử thao tác ngoài nghiệp vụ"]
    B --> C["Bộ lọc seccomp"]
    C -->|"Chặn syscall theo policy"| D["Giảm đường tới giao diện kernel đó"]
    C -->|"Cho phép syscall"| E["Kiểm tra quyền/cơ chế khác"]
    E --> F["Namespace + capabilities + DAC + LSM"]
    E --> G["Cgroups + mount + network policy"]
    A --> H["Truy cập dữ liệu/app/API vốn được cấp phép"]
    H --> I["Cần secrets, RBAC, auth và giám sát riêng"]
~~~

### 5.1. Vai trò bảo mật chính

Một seccomp policy phù hợp làm giảm **bề mặt tấn công của kernel** bằng cách chặn các syscall mà workload không cần. Chẳng hạn, nếu dịch vụ không có lý do dùng những thao tác tạo namespace, quản trị kernel, tracing hoặc mount nhất định, chặn các giao diện đó có thể cắt một số đường dẫn đến lỗ hổng hoặc lạm dụng quyền.

Điều này quan trọng vì container Linux thường dùng chung kernel host. Một lỗ hổng kernel có thể có tác động vượt ranh giới container nếu kẻ tấn công tiếp cận được giao diện dễ bị khai thác. Chặn syscall không cần thiết **giảm cơ hội tiếp cận**, nhưng không chứng minh kernel không có lỗ hổng và không loại bỏ mọi đường tới cùng chức năng.

### 5.2. Giới hạn của seccomp

Seccomp **không tự**:

- Kiểm tra source code, lỗ hổng dependency, image digest, SBOM hay chữ ký image.
- Phân quyền người dùng trong ứng dụng hoặc chống SQL injection, SSRF, deserialization bug.
- Kiểm tra tên file, DNS hostname, URL hoặc nội dung request dựa trên dữ liệu được trỏ bởi con trỏ syscall.
- Ngăn kết nối mạng ra Internet nếu syscall mạng vẫn được phép; cần firewall/NetworkPolicy/egress control.
- Giới hạn CPU, RAM, số tiến trình hoặc dung lượng đĩa; đó là vai trò của cgroups, quota và cơ chế liên quan.
- Tự hạn chế Linux capabilities, service account token, Kubernetes RBAC hay mount hostPath.
- Thay thế cập nhật kernel, container runtime và hệ điều hành node.

### 5.3. So sánh các lớp bảo vệ

| Lớp | Câu hỏi cần trả lời | Ví dụ kiểm soát |
|---|---|---|
| **Seccomp** | Tiến trình được gọi những syscall nào? | Chặn `mount`, `ptrace` hoặc thao tác kernel không cần, theo profile |
| **Linux capabilities** | Tiến trình có quyền thực hiện thao tác đặc biệt không? | Drop `CAP_SYS_ADMIN`, `CAP_NET_ADMIN` |
| **Namespaces** | Tiến trình nhìn thấy phạm vi tài nguyên nào? | PID/network/mount/user namespace riêng |
| **Cgroups** | Tiến trình dùng bao nhiêu CPU/RAM/PIDs/I/O? | Requests/limits, `pids.max` |
| **AppArmor/SELinux** | Tiến trình được truy cập đối tượng/tài nguyên theo chính sách nào? | Giới hạn filesystem, hành vi và quyền được LSM kiểm soát |
| **Read-only root filesystem** | Tiến trình có ghi lên root filesystem được không? | `readOnlyRootFilesystem: true` |
| **Kubernetes RBAC** | Danh tính workload có quyền gọi API nào? | Service account chỉ đọc tài nguyên cần thiết |
| **NetworkPolicy và edge** | Pod được phép giao tiếp tới đích nào, giới hạn traffic ra sao? | Default-deny egress, ingress policy, rate limiting |
| **Image admission** | Artifact/cấu hình được triển khai có đáng tin không? | Registry allowlist, chữ ký/provenance, Pod Security |

Không có một lớp nào thay cho toàn bộ các lớp còn lại. Khi kết hợp đúng, việc vượt qua một ranh giới không tự mang lại quyền vượt qua các ranh giới khác.

## 6. Đường đi của seccomp từ image đến tiến trình

Image OCI chứa các tệp và metadata để chạy ứng dụng. **Seccomp policy thông thường là cấu hình runtime**, không phải một tập syscall được Dockerfile tự động áp vào image. Hai container dùng chung một image có thể chạy với seccomp profile khác nhau.

Luồng điển hình:

1. Nhà phát triển xây image, chạy test và quét lỗ hổng; CI ghi digest, SBOM, provenance/chữ ký theo chính sách.
2. Người triển khai chọn Pod security context hoặc tham chiếu một profile phù hợp.
3. Kubernetes API/admission xác minh manifest và các policy được cấu hình.
4. Kubelet yêu cầu container runtime chuẩn bị container thông qua **CRI**.
5. Runtime OCI bên dưới (ví dụ `runc`) áp các cấu hình Linux tương ứng, gồm seccomp filter, khi khởi tạo tiến trình theo chính sách đã chọn.
6. Kernel kiểm tra các syscall của tiến trình sau khi filter có hiệu lực.
7. Khi phát sinh lỗi/cảnh báo, đội vận hành đối chiếu image digest, container ID, profile và syscall để điều tra.

### 6.1. Mối quan hệ giữa OCI, Docker và Kubernetes

- **OCI runtime specification** mô tả cấu hình Linux có thể bao gồm seccomp.
- **libseccomp** giúp công cụ chuyển khai báo syscall/action thành filter tương thích với kernel.
- **Docker Engine** có default seccomp profile và hỗ trợ profile tùy chỉnh qua security options.
- **Kubernetes** cho phép khai báo `seccompProfile` ở cấp Pod/container; kubelet và runtime triển khai trên node.
- **Admission policy** có thể buộc workload không dùng `Unconfined` và áp tiêu chuẩn Pod Security; điều này cần được cấu hình/tổ chức thực thi.

**Một image “an toàn” không bảo đảm workload được chạy với seccomp.** Muốn xác minh cần kiểm tra cả PodSpec, runtime configuration và trạng thái seccomp của tiến trình thực tế.

## 7. Docker seccomp: mặc định và ngoại lệ

### 7.1. Default profile là gì?

Docker Engine trên Linux thường cung cấp một seccomp **default profile** tương đối cho phép rộng để ứng dụng bình thường hoạt động, đồng thời hạn chế một số syscall hiếm hoặc rủi ro. Phạm vi cụ thể của profile phụ thuộc phiên bản Engine/runtime/kernel và nền tảng; không nên ghi nhớ một danh sách “luôn bị chặn” như chân lý bất biến.

Lệnh thông dụng:

~~~bash
# Docker Engine trên Linux containers; dùng trong máy lab.
docker info --format '{{json .SecurityOptions}}'
~~~

Kết quả là thông tin khả năng/cấu hình bảo mật của daemon, chưa chứng minh từng tiến trình đều đã có seccomp filter. Cần kiểm tra trong container đang chạy.

Docker có thể nhận một profile tùy chỉnh:

~~~bash
docker run --security-opt seccomp=/duong-dan/profile.json IMAGE COMMAND
~~~

`/duong-dan/profile.json` là đường dẫn trên máy nơi Docker CLI/daemon có thể nạp profile theo cơ chế triển khai. Ví dụ chỉ mô tả cú pháp; cần có profile hợp lệ, được review và thử nghiệm trên đúng môi trường trước khi dùng.

Docker cũng có chế độ `seccomp=unconfined`, nhưng tắt một lớp kiểm soát quan trọng. Không dùng chế độ này làm “cách sửa nhanh” cho workload production khi chưa có phân tích nguyên nhân, giới hạn phạm vi và phê duyệt ngoại lệ.

### 7.2. Nguy cơ khi thay default profile

Một profile tùy chỉnh có thể **thay thế** profile mặc định thay vì tự động ghép thêm một rule vào default. Ví dụ nếu đặt `defaultAction` là `SCMP_ACT_ALLOW` và chỉ chặn đúng một syscall, các syscall khác vốn có thể bị default profile chặn sẽ trở thành được phép bởi profile mới.

Do đó, một policy dạng “allow-all trừ một vài syscall” không nên được coi là hardening tương đương default Docker profile. Khi tùy chỉnh, cần lấy profile gốc đã được tổ chức kiểm soát phiên bản làm cơ sở, review toàn bộ khác biệt và thử nghiệm.

### 7.3. Ví dụ một profile deny-by-default để đọc cấu trúc

Đây là **ví dụ phân tích định dạng JSON**, cố ý cho phép rất ít syscall; **không dùng trực tiếp để chạy shell, Python hoặc ứng dụng bình thường**:

~~~json
{
  "defaultAction": "SCMP_ACT_ERRNO",
  "architectures": ["SCMP_ARCH_X86_64"],
  "syscalls": [
    {
      "names": ["read", "write", "exit", "exit_group", "rt_sigreturn"],
      "action": "SCMP_ACT_ALLOW"
    }
  ]
}
~~~

Ý nghĩa: đối với kiến trúc ví dụ, mặc định trả lỗi cho syscall không nằm trong allowlist; các syscall được liệt kê có thể được cho qua seccomp. Profile minh họa này **thiếu nhiều syscall để nạp ELF, cấp phát bộ nhớ, mở thư viện, chạy shell và quản lý thread**, nên dễ làm chương trình thất bại ngay khi khởi động. Nó cũng chưa giải quyết đầy đủ các ABI và kiến trúc tương thích.

Điều quan trọng cần học ở cấu trúc trên:

- `defaultAction`: hành động áp cho syscall không khớp rule.
- `architectures`: các kiến trúc/ABI mà profile định nghĩa.
- `syscalls[].names`: các syscall được nhắc đến.
- `syscalls[].action`: xử lý khi khớp rule.
- `args` (khi có): điều kiện so sánh một số giá trị đối số; không phải bộ đọc sâu nội dung con trỏ.

Trong sản xuất, hãy dùng profile được runtime hỗ trợ và tổ chức phê duyệt, có quy trình cập nhật khi kernel, glibc, ứng dụng và kiến trúc thay đổi.

## 8. Thực hành A: xác minh seccomp mà không hạ bảo vệ

### 8.1. Chuẩn bị

Máy lab cần Docker Engine chạy **Linux containers**; ví dụ image `alpine:3.21` để minh họa, môi trường production cần đánh giá nguồn image và pin digest. Lab chỉ đọc thông tin tiến trình, chạy lệnh `sleep`, không thực hiện syscall nhạy cảm hay thử vượt sandbox.

### 8.2. Tạo container với các lớp bảo vệ bổ sung

~~~bash
docker run -d --rm --name seccomp-lab \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --read-only \
  --network none \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.25 \
  alpine:3.21 sleep 300
~~~

Để kiểm tra seccomp của tiến trình trong container:

~~~bash
docker exec seccomp-lab sh -c \
  'grep -E "^(Seccomp|Seccomp_filters|NoNewPrivs):" /proc/self/status'
~~~

Kết quả khi runtime áp seccomp filter có thể là:

~~~text
Seccomp:        2
Seccomp_filters: 1
NoNewPrivs:     1
~~~

Đây là **đầu ra minh họa**. `Seccomp: 2` xác nhận filter mode cho chính tiến trình được kiểm tra. `Seccomp_filters` biểu thị số filter được gắn khi kernel cung cấp trường này; có thể là số khác tùy runtime hoặc không hiện trên kernel cũ. `NoNewPrivs: 1` cho biết tiến trình có thuộc tính không lấy thêm đặc quyền qua exec. Số lượng filter **không tự nói lên chất lượng** của chính sách.

### 8.3. So sánh cấu hình yêu cầu và trạng thái thực tế

~~~bash
docker inspect seccomp-lab --format '{{json .HostConfig.SecurityOpt}}'
docker inspect seccomp-lab --format '{{json .HostConfig.CapDrop}}'
docker inspect seccomp-lab --format '{{json .HostConfig.Privileged}}'
docker exec seccomp-lab sh -c 'id; grep -E "^Cap(Eff|Bnd):" /proc/self/status'
~~~

`docker inspect` cho biết cấu hình mà Docker nhận khi tạo container. Nếu `HostConfig.SecurityOpt` không liệt kê seccomp profile cụ thể, điều đó **không mặc nhiên có nghĩa seccomp bị tắt**, vì daemon có thể áp default profile. Dùng `/proc/self/status` của tiến trình để xác minh filter đang hoạt động.

### 8.4. Dọn lab

~~~bash
docker stop seccomp-lab
~~~

Vì container có `--rm`, Docker sẽ xóa nó sau khi dừng. Nếu đã hết 300 giây và container tự kết thúc, lệnh stop có thể báo không tìm thấy; không cần tạo thêm hoặc sửa tệp nào trên host để hoàn thành bài.

### 8.5. Bài tập quan sát

1. Vì sao `CapEff: 0` và `Seccomp: 2` phản ánh **hai cơ chế bảo vệ khác nhau**?
2. Có thể kết luận profile an toàn chỉ từ `Seccomp_filters: 1` không?
3. `--network none` có làm cho seccomp trở nên không cần thiết không?
4. Nếu `docker inspect` không có trường profile seccomp cụ thể nhưng `Seccomp: 2`, bạn giải thích thế nào?
5. Nếu một runtime không hỗ trợ seccomp, đội vận hành cần xác minh phiên bản/kernel và chính sách rollout ở đâu?

## 9. Kubernetes: lựa chọn RuntimeDefault, Localhost, Unconfined

Kubernetes khai báo seccomp bằng `securityContext.seccompProfile`. Các kiểu quan trọng:

| Kiểu | Ý nghĩa | Khuyến nghị |
|---|---|---|
| `RuntimeDefault` | Dùng profile mặc định của container runtime trên node | Lựa chọn khởi đầu phù hợp cho phần lớn workload |
| `Localhost` | Dùng profile cục bộ đã được cung cấp trên node theo đường dẫn tương đối mà kubelet/runtime hỗ trợ | Dùng cho workload cần profile chuyên biệt, có quản lý phân phối/phiên bản và thử nghiệm |
| `Unconfined` | Không áp giới hạn seccomp theo cấu hình đó | Tránh cho workload thông thường; phải đánh giá ngoại lệ nghiêm ngặt |

Kubernetes có thể khai báo profile ở cấp **Pod** hoặc **container**. Khi cả hai được khai báo, cấu hình seccomp cấp container ghi đè thiết lập cấp Pod cho container đó. Để triển khai nhất quán, nên có policy admission kiểm soát lựa chọn và ngoại lệ.

### 9.1. Ví dụ Pod với RuntimeDefault

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: seccomp-demo
  namespace: seccomp-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: alpine:3.21
      command: ["/bin/sh", "-c"]
      args:
        - 'id; grep -E "^(Seccomp|Seccomp_filters|NoNewPrivs):" /proc/self/status; sleep 300'
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "25m"
          memory: "16Mi"
        limits:
          cpu: "200m"
          memory: "64Mi"
~~~

Manifest là ví dụ cho lab; image Alpine được dùng để đọc `/proc` và chạy shell. Trong pipeline sản xuất cần thay bằng image đã quét và được phê duyệt theo digest, có source/SBOM/provenance phù hợp. Kubernetes namespace `seccomp-lab` phải tồn tại trước khi tạo Pod.

Lưu manifest trên thành `seccomp-demo.yaml` trong máy thực hành:

~~~bash
kubectl create namespace seccomp-lab
kubectl apply -f seccomp-demo.yaml
kubectl -n seccomp-lab wait --for=condition=Ready pod/seccomp-demo --timeout=90s
kubectl -n seccomp-lab logs seccomp-demo
kubectl -n seccomp-lab exec seccomp-demo -- sh -c \
  'grep -E "^(Seccomp|Seccomp_filters|NoNewPrivs):" /proc/self/status'
kubectl -n seccomp-lab describe pod seccomp-demo
~~~

Lưu ý: trường `Seccomp` được đọc bên trong lệnh shell được thực thi. Giá trị đúng cần quan sát là `2` khi filter áp dụng; đường thực thi và số filter thực tế phụ thuộc kernel/runtime. Pod có thể bị từ chối bởi image policy hoặc Pod Security của cluster lab; hãy đọc Events/admission error.

Sau khi hoàn thành, chỉ dọn namespace nếu bạn vừa tạo nó cho bài thực hành và chắc chắn không có dữ liệu của người khác:

~~~bash
kubectl delete -f seccomp-demo.yaml
kubectl delete namespace seccomp-lab
~~~

### 9.2. Localhost profile và yêu cầu vận hành

Ví dụ phần cấu hình khi tổ chức đã triển khai profile cho tất cả node phù hợp:

~~~yaml
securityContext:
  seccompProfile:
    type: Localhost
    localhostProfile: profiles/web-api.json
~~~

`localhostProfile` tham chiếu profile trên **node**, theo đường dẫn tương đối với thư mục seccomp profile root mà kubelet sử dụng. Nó **không** phải đường dẫn trên laptop chạy `kubectl` và cũng không phải file tự động được lấy từ container image. Do đó cần:

- Quản lý nội dung profile trong source control của platform team, review và version hóa.
- Phân phối file profile đến **mọi node** có thể nhận Pod, với đúng đường dẫn và quyền.
- Kiểm tra runtime hỗ trợ các syscall/action đã khai báo và hỗ trợ kiến trúc node.
- Chặn rollout nếu profile không có mặt hoặc không tương thích.
- Theo dõi sự khác biệt giữa node pools, kernel versions và container runtimes.

Với các container cần profile khác nhau trong cùng Pod, khai báo ở `containers[].securityContext.seccompProfile`; không đánh đồng phạm vi một container với toàn Pod.

### 9.3. Nếu không khai báo seccompProfile thì sao?

Không nên đoán rằng seccomp mặc định sẽ giống nhau trên mọi Kubernetes cluster. Hành vi khi thiếu trường này phụ thuộc cấu hình kubelet, runtime và phiên bản nền tảng. Tùy cluster, có thể sử dụng chế độ seccomp default của kubelet, default runtime hoặc không có filter như mong muốn.

Để yêu cầu bảo vệ rõ ràng và dễ audit, **khai báo `RuntimeDefault`** theo Pod/workload và thiết lập admission policy bắt buộc. Sau đó xác minh bằng dữ liệu runtime, thay vì chỉ tin vào manifest.

### 9.4. Pod Security Standards

Kubernetes **Pod Security Standards** mức Restricted yêu cầu seccomp profile phù hợp (chẳng hạn `RuntimeDefault` hoặc `Localhost` trên Linux ở các phiên bản chính sách tương ứng), đồng thời áp những kiểm soát về non-root, privilege escalation và capabilities. Các yêu cầu phụ thuộc phiên bản policy và hệ điều hành của Pod.

Pod Security Admission chỉ thực thi các mức `enforce`, `audit`, `warn` khi được cấu hình ở namespace theo cơ chế thích hợp. Việc tổ chức có Kubernetes **không tự chứng minh** mọi Pod đã tuân thủ Restricted.

## 10. Thiết kế profile seccomp theo công việc thực tế

Mục tiêu tốt không phải “chặn càng nhiều syscall càng tốt bất kể hậu quả”, mà là **chặn giao diện không cần thiết với mức ảnh hưởng chấp nhận được** và có bằng chứng vận hành.

### 10.1. Quy trình xây dựng

1. **Xác định workload và giả định:** image digest, phiên bản ứng dụng, ngôn ngữ/runtime, kiến trúc node, container runtime, kernel, chính sách Linux/Pod.
2. **Bắt đầu từ baseline đáng tin:** default seccomp profile của runtime phù hợp; kiểm tra quyền root/capabilities, mount, egress và phụ thuộc.
3. **Quan sát hành vi hợp lệ:** startup, request thường gặp, đường lỗi, tín hiệu dừng, reload cấu hình, thread/process, các job phụ và health probes.
4. **Xác định giao diện không cần thiết:** ví dụ thao tác mount, BPF/perf, tracing hoặc tạo namespace đối với một web service không quản trị kernel.
5. **Thử profile trong staging:** chạy bộ test tích hợp và tải thực tế với image/kiến trúc trùng production; phân tích syscall bị từ chối.
6. **Lựa chọn action phù hợp:** cân nhắc hành vi fallback và khả năng quan sát; tránh gây kill không cần thiết với syscall mà thư viện thử như một tính năng tùy chọn.
7. **Rollout có kiểm soát:** canary, metrics lỗi, tỉ lệ restart, latency, logs và khả năng rollback.
8. **Bảo trì:** cập nhật profile khi đổi base image, phiên bản libc, ngôn ngữ runtime, kernel, kiến trúc hoặc cơ chế triển khai.

### 10.2. Cân nhắc khi dùng allowlist hoặc denylist

| Cách tiếp cận | Ưu điểm | Hạn chế |
|---|---|---|
| **Allowlist** (mặc định từ chối) | Bề mặt syscall được cho phép có thể rất nhỏ và rõ ràng | Dễ phá hỏng ứng dụng khi thiếu syscall, khó bảo trì với runtime phức tạp |
| **Denylist** (mặc định cho phép, chặn một số syscall) | Ít tác động tương thích nếu thiết kế đúng | Dễ bỏ sót syscall nguy hiểm hoặc cho phép đường thay thế |
| **Default runtime profile có kiểm soát** | Được triển khai rộng, dễ bắt đầu và cập nhật theo nền tảng | Không phải tối ưu cho từng ứng dụng; nội dung khác nhau theo runtime/version |
| **Profile chuyên biệt theo workload** | Có thể giảm bề mặt hơn khi đo đạc đầy đủ | Cần kiểm thử, vận hành version và giám sát theo release |

Một allowlist cực ngắn có thể tăng rủi ro **từ chối dịch vụ do cấu hình sai** khi ứng dụng không khởi động hoặc khởi động được nhưng hỏng ở một nhánh xử lý hiếm. Mặt khác, denylist quá rộng theo ý tưởng “cho tất cả ngoại trừ một số ít” có thể yếu hơn profile mặc định. Chọn theo hệ thống, threat model và năng lực kiểm chứng.

### 10.3. Hạn chế rủi ro theo kiến trúc

Trước khi mở một syscall bị chặn, thử trả lời:

- Ứng dụng có thực sự cần thực hiện thao tác đó không?
- Có thể chuyển phần cần quyền đặc biệt sang helper/agent chuyên biệt với quyền tối thiểu không?
- Có thể dùng service của nền tảng thay vì tự thao tác kernel không?
- Có thể cấp một capability cụ thể, seccomp exception nhỏ hoặc cơ chế dựa trên quyền khác mà vẫn giữ các lớp còn lại không?
- Nếu policy phải khác giữa một nhóm workload, có nên tách chúng thành Pod/node pool riêng?

Đừng thêm `privileged: true` hoặc `seccompProfile: Unconfined` chỉ để tránh đọc lỗi syscall.

## 11. Mô hình đe dọa: seccomp cắt được đường nào?

Xét ứng dụng web đặt hàng chạy bằng image được xây từ CI, phát hành qua registry và triển khai trong Kubernetes. Kẻ tấn công khai thác một lỗi ứng dụng và có khả năng thực thi hành động trong tiến trình ứng dụng.

### 11.1. Các đường tấn công giả định

| Kịch bản | Tiền điều kiện | Ranh giới bị thử vượt | Seccomp giúp được gì? | Cần thêm gì? |
|---|---|---|---|---|
| Lợi dụng giao diện quản trị kernel | Có thể gọi syscall không cần cho nghiệp vụ | User space → giao diện kernel | Chặn một số syscall quản trị theo profile | Drop capabilities, patch kernel/runtime, LSM |
| Thử quan sát tiến trình khác | Tiến trình có khả năng gọi tracing syscall | PID/process boundary | Có thể chặn `ptrace` hoặc giao diện quan sát không cần | PID namespace, quyền UID, LSM |
| Thay đổi mount/namespace | Code có thể gọi các syscall liên quan | Mount/user namespace, quyền quản trị | Chặn đường syscall đã xác định | Capabilities, mount restrictions, no-new-privs |
| Đọc secret ứng dụng được cấp | Có quyền đọc file/ENV hoặc volume đã cấp | Dữ liệu được trao cho workload | Thường **không** giải quyết bằng seccomp chung | Secret scope, encryption, RBAC, tách danh tính |
| Kết nối outbound đến đích không hợp lệ | Ứng dụng được phép tạo network socket | Pod → Internet | Không phân biệt URL/host chỉ bằng syscall filter thông thường | NetworkPolicy/egress gateway, DNS/firewall |
| Chiếm CPU/RAM hoặc tạo nhiều request | Có code/tải tiêu thụ tài nguyên | Cgroup/node/edge | Không thay tài nguyên limits | Cgroups, HPA có giới hạn, timeout/rate limit |

### 11.2. Một cuộc tấn công có thể đổi đường đi

Nếu bị chặn một syscall, code có thể thực hiện tác vụ theo một API hoặc syscall khác **vốn hợp lệ và đã được cho phép**. Chẳng hạn, seccomp chặn syscall không cần cho nghiệp vụ nhưng không tự kiểm soát toàn bộ thao tác có thể được thực hiện qua file descriptor đã mở, thư viện hoặc dịch vụ từ xa. Do đó, threat model cần xét **mục tiêu và các đường đến mục tiêu**, thay vì chỉ liệt kê tên syscall.

### 11.3. Cần bảo vệ cùng lúc chuỗi cung ứng

Một profile tốt có thể không cứu được workload nếu image độc hại được cấp quyền đọc secret nghiệp vụ hoặc service account quá rộng. Tương tự, image đã ký và có SBOM vẫn có thể dùng syscalls rủi ro nếu Pod chạy `Unconfined`. Bảo mật container cần kiểm soát cả:

**source/build → scan/SBOM/provenance → registry → admission → Pod security context → runtime/kernel → monitoring và ứng phó**.

## 12. Điều tra khi ứng dụng báo “Operation not permitted”

Một lỗi syscall bị từ chối có thể biểu hiện ở cấp ứng dụng như:

- Không khởi động được tiến trình, thread hoặc worker.
- Không truy cập được chức năng hệ thống dù chạy bằng UID được mong đợi.
- Thư viện báo `EPERM`, `EACCES`, `ENOSYS` hoặc chương trình dừng vì `SIGSYS` tùy hành động/chính sách.
- Container restart liên tục, Pod `CrashLoopBackOff` hoặc không đạt readiness.
- Một chức năng chỉ lỗi khi gặp request hiếm, hệ thống đã chạy ổn trước đó.

### 12.1. Các bước khoanh vùng

1. **Xác minh lỗi:** lấy thông báo ứng dụng, exit code, logs hiện tại và previous, thời điểm phát sinh, image digest và release revision.
2. **Kiểm tra seccomp:** đọc `Seccomp`/`Seccomp_filters`, Pod `seccompProfile` và runtime policy đang áp.
3. **Xác định syscall và errno:** nếu công cụ và chính sách cho phép, dùng tracing ở môi trường lab/staging hoặc telemetry từ agent runtime; không tự tăng đặc quyền trên production.
4. **Đối chiếu các lớp khác:** capabilities, `no_new_privs`, UID, file permissions, seccomp, AppArmor/SELinux, network, cgroups, mount và RBAC.
5. **Tìm thay đổi gần đây:** base image, libc, runtime, kernel, profile, kiến trúc node hoặc cách triển khai.
6. **Đánh giá giải pháp:** điều chỉnh ứng dụng/thiết kế, phiên bản runtime hoặc **một ngoại lệ nhỏ** đã kiểm chứng; thử lại trong staging.

### 12.2. Các lệnh quan sát tham khảo

~~~bash
# Trong môi trường Linux hoặc trong container khi được phép:
grep -E '^(Seccomp|Seccomp_filters|NoNewPrivs):' /proc/self/status

# Kubernetes: thay các placeholder bằng tên thật.
kubectl -n <namespace> describe pod <pod-name>
kubectl -n <namespace> logs <pod-name> -c <container-name>
kubectl -n <namespace> logs <pod-name> -c <container-name> --previous
kubectl -n <namespace> get pod <pod-name> -o yaml
~~~

Đối với `SIGSYS` hoặc seccomp deny, Linux audit log có thể ghi thông tin sự kiện `SECCOMP` khi được cấu hình; khả năng ghi và mức độ chi tiết phụ thuộc kernel, action, audit policy và quyền truy cập log. Việc **không có audit event** không chứng minh không có syscall bị seccomp từ chối.

`strace` có thể hữu ích trong môi trường phát triển/staging khi được phép, nhưng bản thân tracing có thể bị giới hạn bởi capabilities, seccomp, Yama hoặc LSM. Không gắn `CAP_SYS_PTRACE` hay bật privileged cho production chỉ để chạy `strace`.

### 12.3. Bảng chẩn đoán nhanh

| Dấu hiệu | Giả thuyết | Kiểm tra tiếp |
|---|---|---|
| `Seccomp: 0` trên tiến trình cần bảo vệ | Filter chưa áp hoặc chính sách runtime khác mong đợi | Runtime/kubelet configuration, PodSpec, node kernel support |
| `Seccomp: 2`, ứng dụng chạy bình thường | Có filter ở runtime | Chất lượng profile phải đánh giá riêng; không kết luận chỉ từ giá trị 2 |
| `EPERM` sau khi cập nhật image | Syscall bị từ chối hoặc thiếu quyền theo cơ chế khác | Syscall/errno, seccomp rule, CapEff, LSM, user namespace |
| `SIGSYS` khi gọi chức năng mới | Profile dùng TRAP/KILL hoặc cơ chế tương đương | Logs, audit, profile action, image/runtime update |
| Chạy được trên node A nhưng không trên B | Kernel/arch/runtime/profile khác nhau | Node info, OCI runtime, architecture, Localhost profile distribution |
| Pod dùng `Localhost` không tạo được | File profile thiếu/không hợp lệ/không tương thích ở node | Kubelet events/logs, đường dẫn profile trên node, policy |
| Lỗi chỉ xảy ra lúc dừng ứng dụng | Syscall liên quan signal/process cleanup bị hạn chế | Shutdown path, logs previous, syscall trace trong staging |
| `EPERM` nhưng không có audit record | Có thể là seccomp không log hoặc lỗi quyền khác | Đối chiếu toàn bộ lớp quyền, audit configuration |

## 13. Giám sát runtime và ứng phó sự cố

Seccomp là **kiểm soát ngăn ngừa/giảm bề mặt tấn công**. Để phát hiện một container bị xâm nhập cần kết hợp logs, metrics, audit và các tín hiệu quan sát hành vi.

### 13.1. Tín hiệu có giá trị

| Nguồn | Tín hiệu | Giá trị khi điều tra |
|---|---|---|
| Application logs | Lỗi `EPERM`/`SIGSYS`, đường xử lý bị lỗi | Phân biệt thay đổi hợp lệ và hành vi ngoài dự kiến |
| Kubernetes Events | Admission deny, failed create, restart, OOM | Xác định giai đoạn lỗi |
| Audit/kernel logs | Sự kiện liên quan syscall/seccomp khi khả dụng | Liên kết tiến trình, thời điểm và hành động lọc |
| Runtime telemetry | Process exec, syscall bất thường, mount/egress | Nhìn hành vi thay vì chỉ trạng thái cấu hình |
| Cgroups/metrics | CPU, bộ nhớ, PIDs, file descriptors, error rate | Đánh giá tác động và quá tải |
| CI/registry metadata | Commit, build ID, digest, SBOM, chữ ký | Truy ngược artifact và thay đổi gần đây |

Một sự kiện “syscall bị từ chối” chưa chắc là tấn công: có thể là ứng dụng probe khả năng kernel, lỗi cấu hình profile hoặc thư viện mới. Ngược lại, không có sự kiện deny không chứng minh tiến trình an toàn; attacker có thể sử dụng những syscall được cho phép.

### 13.2. Runbook ngắn khi nghi ngờ lạm dụng syscall

1. **Triage:** ghi thời điểm, namespace, Pod UID, container ID, node, image digest, phiên bản profile và các chỉ số dịch vụ.
2. **Xác minh:** đối chiếu syscall/command/process tree với baseline được phê duyệt, kiểm tra thay đổi deployment và cấu hình.
3. **Khoanh vùng:** nếu có dấu hiệu xâm nhập, giới hạn egress, tạm dừng rollout, cô lập Pod/node theo mức độ và quy trình tổ chức; đánh giá tác động tới người dùng.
4. **Bảo toàn bằng chứng:** lưu logs, events, audit, runtime telemetry, cấu hình container, image reference và timeline trước khi xóa nếu hoàn cảnh cho phép.
5. **Xử lý nguyên nhân:** vá lỗ hổng, chỉnh profile/privileges cho đúng, thu hồi credential, sửa image và policy phát hành khi cần.
6. **Phục hồi:** rebuild từ nguồn đáng tin, quét/lập SBOM/ký theo chính sách, redeploy bằng digest đã duyệt, kiểm tra hoạt động và tiếp tục giám sát.
7. **Cải tiến:** bổ sung test cho syscall hợp lệ, cập nhật runbook, policy admission và threat model sau sự cố.

Không coi việc “thêm một deny rule” là đủ để kết luận container đã sạch nếu ứng dụng từng bị chiếm quyền. Seccomp hạn chế một số hành vi tương lai; nó không xóa dữ liệu bị lộ hay loại bỏ mã độc đã chạy.

## 14. Các tình huống thực tế để tự kiểm tra

### Tình huống 1 — API bị khai thác nhưng vẫn chỉ dùng syscall hợp lệ

API chỉ cần `read`, `write`, `openat` và giao tiếp network; kẻ tấn công lợi dụng lỗ hổng để đọc một secret đã được mount cho chính API. Seccomp có ngăn được không?

**Gợi ý:** Không thể dựa riêng vào seccomp để phân biệt file secret với file hợp lệ qua con trỏ pathname. Cần giới hạn secret mount, danh tính workload, quyền đọc và hành vi ứng dụng, kết hợp quan sát.

### Tình huống 2 — Chặn clone3 làm một runtime mới không khởi động

Sau khi cập nhật base image, ứng dụng báo lỗi tạo thread/process. Một syscall mới bị trả `EPERM`. Cần làm gì trước khi đổi sang `Unconfined`?

**Gợi ý:** Xác định syscall/errno và chính sách hiện tại, kiểm tra fallback của runtime, thử profile trong staging, đánh giá ứng dụng có thật sự cần syscall đó không. Nếu cần ngoại lệ, review tính bảo mật và áp đúng phạm vi.

### Tình huống 3 — Cùng image, khác kết quả trên hai node

Pod dùng `Localhost` profile hoạt động ở node A nhưng bị lỗi create trên node B. Vì sao?

**Gợi ý:** File profile có thể chưa được phân phối đúng đường dẫn, nội dung khác nhau, hoặc kernel/runtime/kiến trúc không tương thích. Kiểm tra kubelet logs/Events và cơ chế phân phối profile.

### Tình huống 4 — “Seccomp: 2 là đủ”

Một container hiển thị `Seccomp: 2`; nhưng policy cho phép mọi syscall. Container đã đạt mục tiêu hardening chưa?

**Gợi ý:** Chưa. Chỉ số 2 cho biết filter mode, không cho biết nội dung profile. Cần review hành động/rules và các lớp quyền khác.

### Tình huống 5 — Lỗi EPERM từ chỗ khác

Một container bị từ chối thao tác mount. Seccomp và capability check đều có thể chặn đường này. Làm sao xác định nguyên nhân?

**Gợi ý:** Đọc policy seccomp và capability sets, mount/user namespace, LSM, kernel/audit logs; kiểm tra trong staging với dữ liệu quan sát thích hợp. Tránh vô hiệu hóa tất cả cơ chế trong production chỉ để tìm nguyên nhân.

### Tình huống 6 — CPU cao và bảo vệ seccomp

Một container bị dùng để tiêu thụ CPU trái phép nhưng chỉ gọi syscall thông thường. Seccomp có phải biện pháp chính để ngăn cạn CPU?

**Gợi ý:** Không. CPU limits/cgroups, quota, runtime monitoring và xử lý nguồn xâm nhập là lớp trọng tâm. Seccomp không thay giới hạn tài nguyên.

### Tình huống 7 — Chữ ký image và seccomp

Image đã ký và SBOM được tạo, nhưng Pod chạy `Unconfined`. Chữ ký có thay thế seccomp không?

**Gợi ý:** Không. Chữ ký/provenance hỗ trợ xác minh artifact; seccomp hạn chế syscall lúc chạy. Cần bảo vệ cả supply chain và runtime policy.

## 15. Checklist áp dụng seccomp trong DevSecOps

Trước khi triển khai hoặc đánh giá workload, xác nhận:

- [ ] Image được build từ nguồn có kiểm soát, có kết quả scan, SBOM và dấu vết image digest.
- [ ] Registry có quyền push/pull tối thiểu và chính sách xác minh artifact theo yêu cầu.
- [ ] Workload khai báo `seccompProfile: RuntimeDefault` hoặc một `Localhost` profile đã review.
- [ ] Pod Security Admission/admission policy thực sự cưỡng chế lựa chọn profile và quản lý ngoại lệ.
- [ ] Không mở `Unconfined` trên production chỉ để vượt một lỗi chưa được chẩn đoán.
- [ ] Runtime/kernel của mọi node hỗ trợ profile và architecture/ABI được sử dụng.
- [ ] Test đã bao gồm startup, request bình thường, đường lỗi, shutdown và tác vụ nền.
- [ ] UID non-root, drop capabilities, no-new-privileges, seccomp và AppArmor/SELinux được cân nhắc cùng nhau.
- [ ] Cgroups, mount, secrets, RBAC và network policy được cấu hình độc lập theo nhu cầu.
- [ ] Với `Localhost`, profile đã phân phối nhất quán tới node, có phiên bản và quy trình rollback.
- [ ] Đã xác minh `Seccomp` từ tiến trình đang chạy; nội dung policy cũng được review riêng.
- [ ] Có telemetry, audit và quy trình điều tra syscall denied với khả năng đối chiếu image digest/container ID.
- [ ] Ngoại lệ syscall có lý do, phạm vi, người phê duyệt, ngày xem xét lại và test tái kiểm tra.
- [ ] Khi có sự cố, có runbook cô lập, thu thập bằng chứng, sửa nguồn xâm nhập và tái triển khai sạch.

## 16. Tài liệu tham khảo

Các nguồn kỹ thuật gốc để đối chiếu tính năng và phiên bản:

1. Linux man-pages — [seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html): các chế độ, filter, hành động và điều kiện áp.
2. Linux kernel documentation — [Seccomp BPF](https://www.kernel.org/doc/html/latest/userspace-api/seccomp_filter.html): mô hình filter và giới hạn của seccomp.
3. Linux man-pages — [seccomp_unotify(2)](https://man7.org/linux/man-pages/man2/seccomp_unotify.2.html): cơ chế user notification và các cảnh báo sử dụng.
4. Docker Docs — [Seccomp security profiles for Docker](https://docs.docker.com/engine/security/seccomp/): default profile và cấu hình Docker.
5. Kubernetes Docs — [Restrict a Container's Syscalls with seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/): ví dụ seccompProfile trong Pod.
6. Kubernetes Docs — [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): yêu cầu seccomp và các lớp hardening.
7. OCI Runtime Specification — [Linux seccomp](https://github.com/opencontainers/runtime-spec/blob/main/config-linux.md#seccomp): các trường cấu hình OCI runtime.

## 17. Ghi nhớ

**Syscall là ranh giới để ứng dụng trong container yêu cầu Linux kernel làm việc. Seccomp là cơ chế giới hạn syscall tại ranh giới đó.** Seccomp filter có thể chặn hoặc xử lý các syscall không cần thiết, qua đó giảm bề mặt tấn công của kernel. Nhưng `Seccomp: 2` chỉ chứng minh filter mode đang hoạt động; chất lượng bảo vệ phụ thuộc **nội dung profile, khả năng tương thích và sự phối hợp với các lớp bảo mật khác**.

Đối với workload container, hãy bắt đầu bằng một **runtime default profile được áp rõ ràng**, kết hợp chạy non-root, giảm capabilities, no-new-privileges, seccomp, LSM, giới hạn cgroups, bảo vệ secret và RBAC. Chỉ dùng profile chuyên biệt khi đã đo đạc và kiểm thử theo image/kiến trúc; tiếp tục ghi nhận bằng chứng từ CI, registry, Kubernetes và runtime để phát hiện và ứng phó nếu ứng dụng bị khai thác.
