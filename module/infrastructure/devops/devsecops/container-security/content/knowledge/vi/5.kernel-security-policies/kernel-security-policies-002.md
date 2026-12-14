# Đọc và áp dụng hồ sơ seccomp

> **Chương:** Chính sách kernel  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY  
> **Phạm vi:** Linux container, Docker/OCI runtime và Kubernetes; ví dụ thực hành chỉ dành cho máy ảo hoặc namespace lab có quyền thao tác.

## Mục tiêu học tập

Hoàn thành bài học, người học có thể:

1. Giải thích **seccomp** giảm bề mặt tấn công kernel như thế nào, phân biệt lọc system call với cấp quyền bằng Linux capabilities, seccomp và cơ chế MAC như AppArmor/SELinux.
2. Đọc hồ sơ seccomp dạng JSON: `defaultAction`, `architectures`/`archMap`, `syscalls[]`, `names`, `action`, `args`, `errnoRet` và các điều kiện phụ thuộc runtime.
3. Phân biệt các kết quả `ALLOW`, `ERRNO`, `KILL_PROCESS`, `TRAP`, `LOG`, `TRACE` và `USER_NOTIF`; đánh giá tác động đến chức năng, log và khả năng xử lý lỗi.
4. Quan sát bộ lọc seccomp thực tế qua `/proc/<pid>/status`; dùng Docker để thử một hồ sơ minh họa và khôi phục baseline an toàn.
5. Cấu hình `RuntimeDefault` hoặc `Localhost` bằng `securityContext.seccompProfile` trên Kubernetes, hiểu vị trí lưu hồ sơ ở node, chính sách Pod Security và những khác biệt theo runtime.
6. Xây quy trình **xác định syscall cần thiết → chọn baseline → kiểm thử tích cực/tiêu cực → phân tích từ chối → triển khai có kiểm soát → theo dõi** mà không tắt seccomp khi gặp lỗi.

## 1. Bối cảnh: ứng dụng trong container vẫn gọi vào một kernel chung

Các tiến trình trong container có thể được tách bởi Linux namespaces và hạn chế tài nguyên bằng cgroups. Tuy vậy, chúng thường dùng chung **kernel của node**. Khi ứng dụng gọi `openat`, `clone`, `mount`, `bpf` hoặc các system call khác, yêu cầu vẫn được chuyển vào kernel để xử lý.

Giả sử một dịch vụ HTTP bị lỗi thực thi mã tùy ý (RCE). Kẻ tấn công có thể không truy cập được toàn bộ filesystem hay network do các lớp bảo vệ khác, nhưng vẫn có thể thử các system call mà tiến trình được phép gọi. Nếu một đường khai thác nằm trong chức năng kernel mà workload **không cần**, từ chối syscall tương ứng có thể làm giảm cơ hội khai thác.

**seccomp** (secure computing) là cơ chế kernel Linux để hạn chế các system call mà một tiến trình có thể sử dụng. Chế độ phổ biến cho container là **seccomp filter**, sử dụng bộ lọc dựa trên BPF cổ điển (classic BPF, không đồng nhất với eBPF chương trình mạng thông dụng) để quyết định hành động trước khi thực thi system call.

Hình dung:

```mermaid
flowchart LR
  EXT["Yêu cầu bên ngoài"]
  APP["Tiến trình container"]
  SYS["System call: số, kiến trúc, đối số"]
  FILTER{"Bộ lọc seccomp"}
  K["Kernel thực thi syscall"]
  DENY["Từ chối / trả errno / tín hiệu"]
  EXT --> APP --> SYS --> FILTER
  FILTER -->|"ALLOW"| K
  FILTER -->|"ERRNO, KILL, TRAP..."| DENY
```

Seccomp là lớp **giảm attack surface**, không phải công cụ chống mọi RCE. Một chương trình bị chiếm vẫn có thể lạm dụng **những syscall được cho phép** để đọc dữ liệu mà nó có quyền, gửi request tới đích được phép, làm cạn tài nguyên nếu thiếu giới hạn hay thực hiện hành vi trái phép ở tầng ứng dụng.

### 1.1. Liên hệ với vòng đời DevSecOps

Mô-đun DEVSECOPS_CONTAINER_SECURITY bảo vệ container từ thiết kế image, quét lỗ hổng/SBOM, registry đến runtime, secrets, Kubernetes và xử lý sự cố. Seccomp chủ yếu tham gia lớp **bảo vệ runtime của kernel**:

| Giai đoạn | Vai trò của seccomp và kiểm soát đi cùng |
|---|---|
| Thiết kế ứng dụng | Tránh tính năng cần syscall đặc quyền không cần thiết; dùng thư viện và API tối thiểu |
| Build image | Kiểm soát base image, dependency, file capability; tạo SBOM, quét lỗ hổng |
| CI/CD | Test ứng dụng dưới chính seccomp profile dự kiến; kiểm tra ngoại lệ đặc quyền |
| Registry | Kiểm soát nguồn image, chữ ký/digest; seccomp không thay xác minh artifact |
| Admission Kubernetes | Yêu cầu profile phù hợp; ngăn cấu hình `Unconfined` trái chính sách |
| Runtime | Kernel thực thi lọc syscall; theo dõi lỗi `EPERM`, `SIGSYS` và tình huống nghi vấn |
| Incident response | Liên kết Pod → profile → tiến trình → syscall → image digest → sự kiện/owner |

> **Điểm cần nhớ:** Dù image sạch CVE, ứng dụng vẫn có thể phát sinh lỗi mới. Dù seccomp được bật, kernel vẫn phải được cập nhật. Hai lớp kiểm soát **bổ sung**, không thay thế nhau.

## 2. Seccomp hoạt động ở ranh giới nào?

### 2.1. Đơn vị quyết định là system call

Để một tiến trình truy cập các chức năng cần kernel, user space thực hiện syscall. Bộ lọc seccomp nhận thông tin về syscall và quyết định có để kernel xử lý bình thường hay không.

Với seccomp filter trên Linux, thông tin bộ lọc có thể kiểm tra bao gồm:

- **Số syscall** (`nr`), ví dụ syscall tương ứng `mount` trên đúng kiến trúc.
- **Kiến trúc gọi** (`arch`), dùng để giải mã số syscall trong ngữ cảnh ABI thích hợp.
- **Địa chỉ lệnh** (`instruction_pointer`), nhưng không nên dựa vào đây làm cơ chế nhận diện/ủy quyền ứng dụng đáng tin.
- **Các đối số syscall** (`args[0]` đến `args[5]`) dưới dạng giá trị số 64-bit.

Seccomp filter **không thể tự giải tham chiếu con trỏ user-space** để hiểu nội dung đường dẫn file, tên DNS, chuỗi HTTP hay dữ liệu JSON. Ví dụ `openat(dirfd, "/etc/secret", flags)` truyền một con trỏ tới chuỗi đường dẫn; chỉ nhìn giá trị con trỏ **không cho biết** file nào đang được mở.

Vì vậy, không viết policy seccomp với kỳ vọng “cho phép đọc `/etc/app.conf` nhưng chặn `/etc/secret`” chỉ bằng kiểm tra tên path. Dùng Unix file permissions, mount read-only, AppArmor/SELinux, quyền secret/volume và các lớp authorization phù hợp.

### 2.2. Các chế độ seccomp

| Chế độ | Nhận diện khái quát | Dùng trong container? |
|---|---|---|
| Disabled | Không có seccomp filter áp trên tiến trình | Không phải baseline mong muốn cho workload không tin cậy |
| Strict mode | Tập syscall cực nhỏ theo semantics kernel (`read`, `write`, `_exit`, `sigreturn` và xử lý liên quan) | Hầu như không phù hợp với ứng dụng container tổng quát |
| Filter mode | Bộ lọc BPF quyết định hành động trên từng syscall | **Phương án tiêu chuẩn** trong Docker/OCI và Kubernetes |

Strict mode không phải “bật để an toàn hơn” cho một ứng dụng web thông thường: nó sẽ chặn nhiều syscall cần cho startup và hoạt động. Khi tài liệu này nói **hồ sơ seccomp**, mặc định là **filter mode**.

### 2.3. Phạm vi tiến trình và kế thừa

- Seccomp là thuộc tính bảo mật ở mức **tiến trình/task** theo semantics kernel; các thread có thể có trạng thái riêng nếu cách cài đặt không đồng bộ.
- Bộ lọc được cài phù hợp sẽ tiếp tục áp dụng qua `fork`/`clone` và `execve` theo quy tắc kernel, tránh việc gọi một binary khác tự làm mất bộ lọc.
- Một tiến trình có thể có **nhiều filter được xếp chồng**. Bộ lọc mới không đơn giản “ghi đè” các hạn chế của bộ lọc cũ; khi nhiều hành động được trả về, kernel xét **độ ưu tiên hành động**.
- Việc cài seccomp filter theo cách không có đặc quyền thường đòi hỏi tiến trình bật `no_new_privs` trước khi cài; container runtime thường chuẩn bị cơ chế này ở giai đoạn tạo container.

Không nên đọc `Seccomp: 2` rồi suy ra duy nhất một policy hay tên profile cụ thể. Một tiến trình có thể chịu nhiều filter và các lớp khác; việc nhìn trạng thái filter **chỉ xác nhận cơ chế đang áp dụng**, không tiết lộ mọi quy tắc.

### 2.4. Seccomp khác các lớp bảo vệ khác ra sao?

| Cơ chế | Điều nó giới hạn | Điều nó **không tự** giải quyết |
|---|---|---|
| **Seccomp** | Loại syscall và một số giá trị đối số syscall | Không phân quyền theo path, user HTTP, tên dịch vụ hay URL |
| **Linux capabilities** | Những thao tác yêu cầu quyền kernel cụ thể (`CAP_NET_ADMIN`, `CAP_SYS_ADMIN`, …) | Không giới hạn mọi syscall bình thường mà ứng dụng không cần |
| **Namespaces** | Góc nhìn và phạm vi tài nguyên (PID, mount, network, user…) | Không tự chặn syscall nguy hiểm hoặc đặt resource quota |
| **Cgroups** | CPU, memory, số task và tài nguyên khác | Không là syscall allowlist |
| **AppArmor/SELinux** | Quyền truy cập đối tượng và hoạt động theo chính sách MAC | Không đồng nhất với lọc số syscall/ABI |
| **NetworkPolicy/CNI** | Các luồng mạng Pod được phép theo phạm vi CNI hỗ trợ | Không ngăn syscall `bpf`, `keyctl` hay lỗi kernel |
| **RBAC, service identity** | Quyền gọi Kubernetes API/dịch vụ | Không thay kiểm soát syscall ở kernel |

Một lệnh trả `Operation not permitted` có thể bị chặn do seccomp, capability, file permissions, LSM, namespace hay thiết lập khác. Phải kiểm chứng nguyên nhân thay vì vội tắt seccomp.

## 3. Cấu trúc hồ sơ seccomp và thuật ngữ cơ bản

Một **seccomp profile** cho container thường là tài liệu JSON khai báo điều kiện và hành động. Docker có định dạng cấu hình seccomp dựa trên libseccomp, gần với mô hình seccomp của OCI runtime nhưng có thể chứa một số trường/mở rộng tùy phiên bản.

Khi container được tạo, runtime sẽ chuyển profile sang bộ lọc cài vào kernel; file JSON **không được kernel đọc trực tiếp** mỗi lần ứng dụng thực hiện syscall.

### 3.1. Các trường cần đọc

| Trường JSON | Vai trò | Câu hỏi khi review |
|---|---|---|
| `defaultAction` | Hành động cho syscall không khớp một rule cụ thể | Mặc định chặn hay cho qua? |
| `defaultErrnoRet` | Mã errno cho hành động `SCMP_ACT_ERRNO` mặc định khi hỗ trợ | Trả `EPERM`, `ENOSYS` hay giá trị khác? |
| `architectures` | Các kiến trúc syscall/ABI áp dụng theo định dạng được hỗ trợ | Profile có phù hợp nền tảng x86_64/arm64 không? |
| `archMap` | Mô tả kiến trúc và sub-architecture theo định dạng một số Docker profile | Compat ABI được xét đúng chưa? |
| `syscalls[]` | Danh sách các nhóm rule cho syscall | Có rule “allow” hay “deny” nào rộng bất thường? |
| `names` | Tên syscall mà rule áp dụng | Có đúng syscall/variant thực tế không? |
| `action` | Kết quả xử lý khi rule khớp | Fail closed hay chỉ ghi log? |
| `args` | So khớp một số đối số theo chỉ số và toán tử | Kiểm tra bit flags/chỉ số chính xác chưa? |
| `errnoRet` | Mã lỗi cho rule trả errno khi hỗ trợ | Ứng dụng xử lý/khôi phục lỗi này thế nào? |
| `includes` / `excludes` | Điều kiện bổ sung của một số Docker profile, có thể dựa trên kernel/arch/capability | Có rule phụ thuộc capability hoặc phiên bản không? |

Các trường chính xác và các action hỗ trợ phụ thuộc phiên bản Docker, containerd/CRI-O, OCI runtime và libseccomp. **Không sao chép profile giữa runtime/kiến trúc mà không kiểm tra tương thích.**

### 3.2. Ví dụ đọc từ JSON: default deny và allowlist

Đoạn dưới là **ví dụ cú pháp để phân tích, cố tình không đủ syscall để chạy một ứng dụng hay khởi tạo container**:

```json
{
  "defaultAction": "SCMP_ACT_ERRNO",
  "defaultErrnoRet": 1,
  "syscalls": [
    {
      "names": ["read", "write", "close", "exit", "exit_group"],
      "action": "SCMP_ACT_ALLOW",
      "args": []
    }
  ]
}
```

Đọc từng phần:

1. Với syscall **không** khớp rule `ALLOW`, bộ lọc trả lỗi `EPERM` (errno 1).
2. Nhóm `read`, `write`, `close`, `exit`, `exit_group` được cho phép (nếu có trên kiến trúc áp dụng).
3. Một app thực tế cần thêm nhiều syscall như cấp phát bộ nhớ, khởi tạo luồng, tín hiệu, socket, thời gian, thao tác file và cơ chế runtime khác.
4. **Không áp dụng nguyên mẫu này lên Pod/host/CI runner:** nó quá thiếu và có thể khiến entrypoint không chạy.

Mẫu trên minh họa tư duy **allowlist**: mặc định từ chối, chỉ cho phép danh sách cần thiết. Tuy nhiên tạo allowlist ứng dụng từ con số 0 không phải cách nhanh nhất hay ít rủi ro nhất. Thường nên bắt đầu từ **RuntimeDefault được duy trì bởi runtime**, rồi sửa có chủ đích dựa trên nhu cầu và bằng chứng kiểm thử.

### 3.3. Ví dụ so khớp đối số

Một rule có thể ràng buộc **giá trị số** của đối số. Ví dụ toán tử trong hệ sinh thái libseccomp:

| Toán tử | Ý nghĩa tóm tắt |
|---|---|
| `SCMP_CMP_EQ` | Bằng |
| `SCMP_CMP_NE` | Khác |
| `SCMP_CMP_LT`, `SCMP_CMP_LE` | Nhỏ hơn, nhỏ hơn hoặc bằng |
| `SCMP_CMP_GT`, `SCMP_CMP_GE` | Lớn hơn, lớn hơn hoặc bằng |
| `SCMP_CMP_MASKED_EQ` | So khớp bitmask có ý nghĩa trong flags |

Ví dụ **chỉ để đọc ngữ nghĩa**, giả định `arg0` là một tập cờ:

```json
{
  "names": ["unshare"],
  "action": "SCMP_ACT_ERRNO",
  "errnoRet": 1,
  "args": [
    {
      "index": 0,
      "value": 268435456,
      "valueTwo": 268435456,
      "op": "SCMP_CMP_MASKED_EQ"
    }
  ]
}
```

Ở đây, `268435456 = 0x10000000` là giá trị cờ `CLONE_NEWUSER` trên Linux. Quy tắc định chặn lời gọi `unshare` có **bit đó được bật**. Đây **không** phải một hồ sơ hoàn chỉnh và **không đảm bảo chặn mọi cách tạo user namespace**: một ứng dụng/kernel có thể dùng `clone`, `clone3` hoặc đường khác. Cần đánh giá tất cả syscall và cách diễn giải flags liên quan, trên đúng kiến trúc/kernel.

Với nhiều điều kiện `args` trong **một** rule, chúng thường phải cùng khớp (AND); các rule khác nhau có thể chọn cùng syscall theo các điều kiện riêng. Nếu cần kết hợp OR hoặc so bit phức tạp, phải đọc chính xác cú pháp thư viện/runtime và test với trường hợp khớp/không khớp. Không dựa vào giả định rằng nhìn giống JSON firewall là đủ.

**Cảnh báo kỹ thuật:** Với một số ABI, số syscall, bit flags và bố trí đối số khác nhau. Với syscall truyền **con trỏ** (ví dụ `openat` chứa pointer tới path), so sánh số địa chỉ con trỏ không tạo nên policy theo nội dung path.

## 4. Hiểu hành động seccomp và tác động vận hành

Tên action JSON của Docker/libseccomp thường có tiền tố `SCMP_ACT_`, tương ứng với các kết quả seccomp của kernel. Các action chính:

| Hành động | Hệ quả khái quát | Dùng khi nào/cảnh báo |
|---|---|---|
| `SCMP_ACT_ALLOW` | Cho phép syscall tiếp tục vào kernel | Cần xem khả năng lạm dụng của syscall |
| `SCMP_ACT_ERRNO` | Không thực thi syscall; trả lỗi errno cấu hình | Hay dùng để từ chối có thể xử lý; errno sai có thể làm ứng dụng hiểu nhầm |
| `SCMP_ACT_KILL_PROCESS` | Kernel chấm dứt tiến trình (thread group) theo hành động của seccomp | Giới hạn nghiêm, có thể làm container crash; không dùng làm thử nghiệm trên production |
| `SCMP_ACT_KILL`/`KILL_THREAD` | Chấm dứt thread bị vi phạm, theo khả năng API/runtime | Rủi ro gây trạng thái ứng dụng khó dự đoán |
| `SCMP_ACT_TRAP` | Phát sinh `SIGSYS` cho thread; có thể được xử lý theo quy tắc signal | Debug/cơ chế chuyên biệt, không phải baseline đơn giản |
| `SCMP_ACT_LOG` | Ghi nhận theo cơ chế logging/audit được hỗ trợ và **cho phép syscall thực thi** | **Không phải deny**; chỉ có ý nghĩa quan sát khi logging được bật/thu thập |
| `SCMP_ACT_TRACE` | Tương tác với tracer `ptrace` nếu cấu hình phù hợp | Cơ chế nâng cao; không nên dùng như sandbox bảo mật tổng quát |
| `SCMP_ACT_NOTIFY`/`USER_NOTIF` | Chuyển yêu cầu tới bộ giám sát userspace được đăng ký | Nâng cao, có rủi ro race/TOCTOU; phụ thuộc kernel/runtime |

Một vài runtime sử dụng tên action `SCMP_ACT_NOTIFY` trong JSON và kernel gọi `SECCOMP_RET_USER_NOTIF`. **Không mặc định mọi phiên bản runtime đều hỗ trợ tất cả action.**

### 4.1. “Có log” không đồng nghĩa “bị chặn”

Nếu filter trả `SCMP_ACT_LOG`, syscall **vẫn được phép chạy**, không phải đã vi phạm policy chặn. Dùng profile chỉ ghi log cho mọi syscall có thể giúp nghiên cứu đường gọi trong một lab, nhưng **không cung cấp ranh giới giới hạn syscall tương đương deny**.

Ngay cả khi filter trả `ERRNO`/`TRAP`, sự kiện có được ghi vào audit log hay không còn phụ thuộc hành động, kernel, cấu hình audit và cơ chế logging. **Không thấy log không chứng minh rằng seccomp không hoạt động.**

### 4.2. Xếp chồng nhiều filter

Khi một tiến trình có nhiều bộ lọc, kernel áp dụng các quy tắc ưu tiên hành động; một filter trả `ALLOW` không thể tự hủy một hạn chế nghiêm hơn từ filter khác. Thứ tự ưu tiên hiện hành có thể được quan sát thông qua `/proc/sys/kernel/seccomp/actions_avail` khi kernel hỗ trợ.

Các hành động nghiêm có độ ưu tiên cao hơn, đại thể:

```text
kill_process > kill_thread > trap > errno > user_notif > trace > log > allow
```

Vì thế, khi kiểm tra filter chồng lớp, **không** suy rằng profile mới có `defaultAction: SCMP_ACT_ALLOW` sẽ mở lại syscall đã bị filter cũ chặn.

### 4.3. Vì sao lỗi `ENOSYS` và `EPERM` có thể dẫn tới khác biệt lớn?

- `EPERM`: “Operation not permitted”; nhiều ứng dụng xem đây là lỗi phân quyền hoặc trạng thái không thể tiếp tục.
- `ENOSYS`: “Function not implemented”; một số runtime/libc có cơ chế **fallback sang syscall cũ** khi nhận lỗi này.

Ví dụ, chương trình thử `clone3` có thể fallback sang `clone` nếu `clone3` báo `ENOSYS` nhưng **không fallback** khi nhận `EPERM`, tùy phiên bản thư viện và mã ứng dụng. Do đó việc đổi hành động/`errnoRet` của một syscall có thể gây regression dù mục tiêu chỉ là tăng bảo mật.

Không chọn errno để “đánh lừa” chương trình cho chạy được; cần hiểu code path, đối chiếu runtime default và thử đủ kernel/kiến trúc được hỗ trợ.

### 4.4. Những action mạnh hơn không phải lúc nào cũng an toàn hơn

`KILL_PROCESS` có thể đưa ứng dụng vào CrashLoopBackOff nếu syscall xuất hiện trong startup hoặc code path hiếm. `USER_NOTIF` có thể đòi hỏi một tiến trình giám sát đáng tin cậy, làm tăng độ phức tạp và rủi ro thiết kế. `TRACE`/`TRAP` không tự biến seccomp thành công cụ kiểm soát đối tượng filesystem/URL.

Quyết định phải dựa trên **mô hình đe dọa, khả năng phục hồi của workload, bằng chứng kiểm thử và khả năng vận hành**, không dựa vào việc tên action nghe có vẻ nghiêm.

## 5. RuntimeDefault, Unconfined và custom profile

### 5.1. Ba chiến lược phổ biến

| Kiểu cấu hình | Ý nghĩa | Đánh giá |
|---|---|---|
| **RuntimeDefault** | Dùng hồ sơ mặc định do container runtime cung cấp | **Baseline nên ưu tiên** cho phần lớn ứng dụng khi runtime được duy trì tốt |
| **Custom profile** | Dùng file policy đã review cho workload cụ thể | Hữu ích khi muốn hạn chế thêm hoặc có nhu cầu syscall đặc thù; phải quản trị phiên bản/test |
| **Unconfined** | Không áp seccomp profile theo cấu hình workload | Không là lựa chọn mặc định an toàn; cần xem như ngoại lệ rủi ro cao |

`RuntimeDefault` không phải một file toàn cầu bất biến. Docker, containerd, CRI-O, runc và các phiên bản/cấu hình liên quan có thể chọn những rule khác nhau. Cùng một Pod YAML có thể cho kết quả khác nhau nếu được schedule sang node chạy runtime khác hoặc phiên bản khác.

Không được nói “RuntimeDefault luôn chặn chính xác các syscall X, Y, Z” mà không xác minh **runtime/version/architecture/kernel** của môi trường đích. Những danh sách thường xuất hiện trong tài liệu là **ví dụ**, không phải cam kết cho mọi cluster.

### 5.2. Mô hình mặc định từ chối và ngoại lệ

Nhiều profile mặc định được thiết kế theo hướng `defaultAction=ERRNO` và có danh sách `ALLOW` cho rất nhiều syscall thông dụng, kèm điều kiện phụ thuộc kiến trúc, capability hoặc kernel. Một số syscall có thể dùng errno khác hoặc rule riêng để giữ tương thích.

Đối với workload ứng dụng thông thường, cách tiếp cận ưu tiên:

1. Bắt đầu bằng default profile thực sự của runtime trên node đích.
2. Chạy ứng dụng và các hành trình chức năng thực tế.
3. Xác định syscall không cần và những nhánh chức năng cần giữ.
4. Tạo profile riêng (nếu có lý do) bằng cách giữ baseline đã biết hoạt động và thay đổi có kiểm soát.
5. Test trên từng runtime/kiến trúc/kernel được hỗ trợ; review khi nâng cấp.

Không dùng một denylist ngắn với `defaultAction=ALLOW` làm biện pháp production rồi tuyên bố “đã hardened”, bởi phần lớn syscall khác vẫn được cho qua.

### 5.3. Vì sao không dùng một allowlist rút ra từ chạy thử 5 phút?

Trace trong một phiên thử chỉ thấy những syscall **đã xảy ra**. Những nhánh ít chạy có thể cần syscall khác:

- Reload certificate, tự động xoay secret, ghi log khi đĩa đầy.
- DNS timeout, thay đổi route, retry, backoff, crash handler.
- Cấp phát thread khi tải tăng cao; GC, allocator, JIT.
- Nâng cấp thư viện hoặc base image làm thay đổi syscall (`clone3`, `openat2`, `futex` biến thể…).
- Startup/migration/backup hoặc graceful shutdown.
- Các trường hợp IPv6/đa kiến trúc mà lab không tạo ra.

Tạo allowlist từ trace có thể là **điểm xuất phát nghiên cứu**, không phải chứng minh đầy đủ. Quy trình sản xuất cần regression tests, chạy trong chế độ quan sát thích hợp, kiểm thử lỗi hiếm và khả năng rollback.

## 6. Bài thực hành Docker: đọc, thử và xác minh seccomp

**Điều kiện lab:** Máy ảo Linux riêng, Docker Engine cho phép tạo container, kernel và runtime hỗ trợ seccomp. Không thao tác trên máy chủ sản xuất; không dùng dữ liệu nhạy cảm. Các ví dụ image sử dụng placeholder `registry.example.com/labs/diag@sha256:REPLACE_WITH_VETTED_DIGEST`; hãy thay bằng image đã kiểm duyệt, xác minh digest và có tiện ích `sh`, `id`, `uname`, `grep`.

### 6.1. Quan sát trạng thái seccomp mà không thay cấu hình

Trên VM lab:

```bash
# Thông tin runtime, seccomp và nền tảng.
docker info

# Kiểm tra chế độ trong tiến trình shell hiện tại của host.
grep -E '^(Name|NoNewPrivs|Seccomp|Seccomp_filters):' /proc/self/status
```

Trên container chạy bằng runtime mặc định:

```bash
docker run --rm \
  --network=none \
  --cap-drop=ALL \
  registry.example.com/labs/diag@sha256:REPLACE_WITH_VETTED_DIGEST \
  sh -c '
    grep -E "^(Name|NoNewPrivs|Seccomp|Seccomp_filters):" /proc/self/status
    uname -a
  '
```

Nếu `Seccomp: 2`, tiến trình đang chịu **seccomp filter mode**. `Seccomp: 0` nghĩa là không có seccomp áp cho tiến trình được đọc. `Seccomp: 1` là strict mode. Trường `Seccomp_filters` có thể không được kernel xuất ra hoặc thể hiện nhiều hơn một filter.

**Giới hạn kiểm tra:** Trạng thái của shell trong `docker run` cho biết chính shell đó. `/proc/1/status` hữu ích khi muốn xem tiến trình PID 1 trong container. Khi dùng một shell mới, không được suy rằng mọi tiến trình khác có capability/set/filter hoàn toàn giống nhau trong mọi tình huống.

### 6.2. Viết hồ sơ minh họa: chỉ chặn `uname`

Mục tiêu ở lab là **nhìn thấy hiệu lực seccomp** trên một syscall vô hại. Ta chọn `uname` vì công cụ `uname -a` thường gọi syscall tương ứng. JSON dưới đây **cho phép mọi syscall khác theo mặc định**, nên chỉ dùng để **chứng minh cách hoạt động**; **không phù hợp làm hardening profile production**:

```json
{
  "defaultAction": "SCMP_ACT_ALLOW",
  "syscalls": [
    {
      "names": ["uname"],
      "action": "SCMP_ACT_ERRNO",
      "errnoRet": 1,
      "args": []
    }
  ]
}
```

Trên **VM lab**, lưu nội dung JSON vào file cục bộ ví dụ `/tmp/seccomp-lab-deny-uname.json`. File này được Docker client đọc khi tạo container; không phải cấu hình Kubernetes và không cần copy vào image.

Đọc hồ sơ bằng bảng:

| Thành phần | Giá trị ở ví dụ | Ý nghĩa |
|---|---|---|
| `defaultAction` | `SCMP_ACT_ALLOW` | Các syscall không khớp rule tiếp tục được phép |
| `syscalls[0].names` | `["uname"]` | Chọn syscall `uname` |
| `action` | `SCMP_ACT_ERRNO` | Không cho kernel thực hiện syscall, trả lỗi |
| `errnoRet` | `1` | `EPERM` trên Linux |
| `args` | `[]` | Không áp thêm điều kiện lên đối số syscall |

Đây là một **denylist chỉ có một mục**. Nó minh họa đúng action nhưng không giảm đáng kể bề mặt tấn công vì gần như mọi syscall vẫn được cho phép.

### 6.3. Chạy phép thử dương tính và âm tính

```bash
# Thay đường dẫn JSON và image digest bằng giá trị đã chuẩn bị tại lab.
docker run --rm \
  --network=none \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --security-opt seccomp=/tmp/seccomp-lab-deny-uname.json \
  registry.example.com/labs/diag@sha256:REPLACE_WITH_VETTED_DIGEST \
  sh -c '
    echo "Kiểm tra lệnh bình thường:"
    id
    echo "Kiểm tra syscall bị chặn:"
    uname -a
    echo "Exit code cua uname: $?"
    grep -E "^Seccomp:" /proc/self/status
  '
```

Kỳ vọng trên runtime hỗ trợ định dạng JSON này:

1. Shell và `id` vẫn hoạt động vì các syscall cần thiết không bị rule `uname` chặn.
2. `uname -a` nhận lỗi kiểu `Operation not permitted` và trả mã lỗi khác 0.
3. `Seccomp: 2` xác nhận filter mode trên tiến trình shell (không chứng minh file nào được dùng khi chưa đối chiếu runtime config).
4. Nếu image không có lệnh `uname` hoặc syscall được gọi không như dự đoán, kết quả cần điều tra lại; không suy “seccomp không hoạt động” từ thông báo command-not-found.

Lệnh `echo "Exit code cua uname: $?"` in ra mã thoát của `uname` nếu shell tiếp tục thực thi. Dòng `echo` tiếp theo có thể làm exit code toàn container thành công dù lệnh `uname` thất bại; **hãy kiểm tra output từng bước**, không chỉ exit code cuối.

**Nhắc lại:** không dùng profile này làm phương án bảo vệ production. Với workload thật, dùng `RuntimeDefault` hoặc profile được xây trên baseline đã audit, không phải profile `ALLOW` gần như toàn bộ.

### 6.4. Đối chiếu với runtime default và kết thúc lab

Chạy lại **cùng image** nhưng không chỉ định custom seccomp, ghi nhận `uname` và trạng thái filter:

```bash
docker run --rm \
  --network=none \
  --cap-drop=ALL \
  registry.example.com/labs/diag@sha256:REPLACE_WITH_VETTED_DIGEST \
  sh -c 'uname -a; grep -E "^Seccomp:" /proc/self/status'
```

Nếu `uname` chạy được ở default mà bị chặn trong profile tùy chỉnh, bạn đã quan sát được sự khác biệt do rule deny trong bài lab. Trạng thái filter vẫn có thể là `2` ở cả hai lần chạy vì default profile cũng dùng seccomp.

Sau bài thực hành, xóa **chỉ file JSON lab do chính bạn tạo** theo quy trình dọn môi trường của VM; không thay Docker daemon-wide seccomp policy và không để profile minh họa được đưa vào CI/CD production.

### 6.5. Khi thực hành thất bại thì kiểm tra gì?

| Hiện tượng | Nguyên nhân có thể | Hành động hợp lý |
|---|---|---|
| Docker báo không tìm thấy JSON | Đường dẫn từ phía máy chạy Docker client sai | Kiểm tra file lab, quyền đọc, đường dẫn tuyệt đối |
| Runtime từ chối profile | JSON/action/format không được hỗ trợ, syscall/kiến trúc không khớp | Kiểm tra phiên bản Docker, runtime, libseccomp và schema |
| `uname` chạy được trong custom profile | Rule chưa được áp, sai file, nền tảng không thực thi như kỳ vọng | Kiểm tra lệnh tạo container, trạng thái `Seccomp` và tên syscall |
| `id` hoặc shell không khởi động | Profile khác hoặc môi trường thiếu dependency, image không phù hợp | Trở về RuntimeDefault; chỉ điều chỉnh trong lab |
| `Permission denied` xuất hiện ở nơi khác | Cũng có thể do capability, file permissions, read-only mount, LSM | Phân loại nguồn lỗi, không quy hết cho seccomp |

**Không khắc phục bằng cách chạy container `--privileged` hoặc tắt mọi kiểm soát**. So sánh baseline, xác định syscall bị tác động và thay đổi tối thiểu trong môi trường an toàn.

## 7. Kubernetes: `seccompProfile` tại Pod và container

Kubernetes cung cấp trường `securityContext.seccompProfile` cho Linux workload. Đây là nơi khai báo **ý định áp dụng hồ sơ syscall** cho container; việc tạo filter thực tế do kubelet và container runtime phối hợp khi khởi tạo container.

### 7.1. Các giá trị của `seccompProfile.type`

| Type | Cách diễn giải | Khi nào dùng |
|---|---|---|
| `RuntimeDefault` | Dùng profile seccomp mặc định của runtime trên node | **Baseline khuyến nghị** cho ứng dụng thông thường |
| `Localhost` | Dùng profile dạng file đã được cài **trên node** và trỏ tới bằng `localhostProfile` | Khi cần profile đã kiểm chứng riêng cho workload |
| `Unconfined` | Yêu cầu không giới hạn bằng seccomp profile cho đối tượng đó | Không dùng làm mặc định; cần review như ngoại lệ và có thể bị admission từ chối |

Giá trị bị **bỏ trống** không nên được tự suy là đã có RuntimeDefault: hành vi phụ thuộc phiên bản Kubernetes, kubelet, tùy chọn `seccompDefault` và cấu hình runtime. Để policy có thể đọc và review, nên **khai báo rõ `RuntimeDefault`** ở Pod hoặc container khi môi trường hỗ trợ.

Seccomp áp dụng cho **container Linux**, không phải cách điều khiển syscall của Windows container. Khi quản lý nhiều hệ điều hành, cần xem `spec.os.name`, scheduler, PSS và tính năng của runtime tương ứng.

### 7.2. Ví dụ Pod có `RuntimeDefault`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-api
  namespace: security-lab
  labels:
    app: report-api
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.com/apps/report-api@sha256:REPLACE_WITH_VALID_DIGEST
      ports:
        - containerPort: 8080
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
```

Đây là **manifest mẫu**, không thể triển khai nguyên trạng vì image digest chỉ là placeholder. Namespace `security-lab` cũng phải tồn tại và được người học cấp quyền sử dụng.

Phân tích chính xác từng lớp:

- `spec.securityContext.seccompProfile.type` đặt ở **Pod**, dùng làm cấu hình mặc định cho các container phù hợp bên trong nếu không bị override ở cấp container.
- `runAsNonRoot` và `runAsUser` giải quyết danh tính tiến trình, **không** phải seccomp.
- `allowPrivilegeEscalation: false` giảm khả năng nhận đặc quyền mới qua `execve` và bổ sung cho seccomp.
- `capabilities.drop: ["ALL"]` giảm đặc quyền kernel được cấp; vẫn cần seccomp để chặn syscall không mong muốn.
- `readOnlyRootFilesystem` bảo vệ filesystem của container; không phải quy tắc lọc syscall theo path.
- `automountServiceAccountToken: false` ngăn mount token mặc định khi app không cần Kubernetes API; đây là lớp kiểm soát khác.
- `resources` quy định CPU/memory; chúng không phải syscall allowlist.

Thiết kế workload production còn cần health probes, Secret/ConfigMap, volume writable cần thiết, NetworkPolicy, image đã scan/ký và các quy tắc quản trị khác. Seccomp không giải quyết những nhu cầu ấy.

### 7.3. Override ở cấp container

Giả sử một Pod gồm application container và sidecar. Pod dùng `RuntimeDefault`, nhưng trong môi trường lab ta muốn **chỉ một container** sử dụng profile riêng:

```yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.com/apps/app@sha256:REPLACE_WITH_VALID_DIGEST
    - name: test-sidecar
      image: registry.example.com/labs/diag@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        seccompProfile:
          type: Localhost
          localhostProfile: profiles/diag-v1.json
```

Đây là **đoạn `spec` rút gọn** để giải thích phạm vi, không phải một Pod manifest độc lập. Container `app` kế thừa `RuntimeDefault` của Pod, còn `test-sidecar` khai báo `Localhost` riêng. Nếu có init container hay ephemeral container, phải kiểm tra chính sách áp dụng cho từng thành phần; đừng chỉ xem main container.

Việc để một container `Unconfined` hoặc `privileged` trong Pod có thể ảnh hưởng đánh giá an ninh tổng thể; một sidecar không đáng tin có thể chia sẻ một số tài nguyên với app. Không dùng `Localhost` như đường vòng để né kiểm soát quyền/secret của container.

### 7.4. Localhost profile được đặt ở đâu?

Khi dùng:

```yaml
securityContext:
  seccompProfile:
    type: Localhost
    localhostProfile: profiles/report-api-v3.json
```

Giá trị `localhostProfile` là **đường dẫn tương đối tới thư mục seccomp profile của kubelet trên node**, không phải đường dẫn URL và cũng không phải nội dung file trong ConfigMap. Trong cấu hình phổ biến, root của kubelet là `/var/lib/kubelet` và thư mục seccomp dưới đó có thể là `/var/lib/kubelet/seccomp`, nên tên trên tương ứng file ở:

```text
/var/lib/kubelet/seccomp/profiles/report-api-v3.json
```

Đường dẫn thực tế **phụ thuộc cách triển khai và `--root-dir` của kubelet**, vì thế phải xác minh trên node đang vận hành. Không được giả định một Pod YAML có thể tự copy file profile đến các node.

Những điều cần chuẩn bị trước khi chọn `Localhost`:

1. Profile được xây, review và lưu phiên bản trong hệ thống quản lý cấu hình.
2. File được phân phối an toàn đến **mọi node mà Pod có thể được schedule**, hoặc workload được giới hạn scheduling sang các node đã chuẩn bị.
3. Kiểm tra hash/checksum và quyền file, tránh cho workload không tin cậy ghi đè profile ở host.
4. Kubelet/container runtime có quyền đọc profile và hỗ trợ schema/action được dùng.
5. Kiểm thử Pod thật trên từng nhóm node mục tiêu; nếu thiếu file, việc tạo sandbox/container có thể thất bại.
6. Có rollback rõ ràng về một profile đã được phê duyệt, thay vì mặc định chuyển sang `Unconfined`.

**Không tạo file tại `/var/lib/kubelet/seccomp` bằng tay trên node production chỉ để thử**. Sử dụng quy trình cấu hình node/cluster được nhóm nền tảng quản lý, có theo dõi sự nhất quán và cơ chế rollback.

### 7.5. Đặt seccomp khi Pod Security Standards ở mức Restricted

Kubernetes **Pod Security Standards (PSS)** và **Pod Security Admission (PSA)** giúp đặt yêu cầu cho manifest. Với Linux Pod theo chuẩn **Restricted** ở những phiên bản áp dụng yêu cầu seccomp, profile phải phù hợp với các giá trị được phép, thông thường là `RuntimeDefault` hoặc `Localhost`, và không được cố tình chọn `Unconfined`.

Các quy định Restricted còn bao gồm những lớp khác như capabilities, quyền nâng đặc quyền và người dùng không phải root theo phiên bản PSS. **Seccomp đạt Restricted không có nghĩa toàn Pod đã đạt** nếu các trường còn lại vi phạm.

Ví dụ quan sát label chính sách của namespace:

```bash
kubectl get namespace security-lab --show-labels
kubectl describe namespace security-lab
```

Nếu cần đặt `enforce/audit/warn=restricted`, đó là **thao tác thay đổi chính sách namespace** và phải được người có quyền thực hiện trong môi trường được phê duyệt. Chế độ `enforce` có thể từ chối Pod khi tạo; `warn` phát cảnh báo trên request phù hợp; `audit` thêm thông tin phục vụ audit theo cơ chế Kubernetes. Chúng không thay thế runtime verification.

### 7.6. `seccompDefault` ở kubelet

Kubelet có tùy chọn quản lý hành vi mặc định seccomp cho Pod/container khi không khai báo profile. Khi bật cơ chế mặc định tương ứng, kubelet có thể áp `RuntimeDefault` cho những container không khai báo seccomp riêng.

Không nhầm ba ý:

- **RuntimeDefault ở manifest:** cấu hình có thể đọc/review trong Git và Pod spec.
- **seccompDefault ở kubelet:** điều kiện mặc định cấp node, phụ thuộc cách vận hành.
- **Default seccomp của runtime:** nội dung rule thực tế do runtime cung cấp.

Trong cluster đa node, cùng một ứng dụng có thể chịu baseline khác nhau nếu runtime/node chưa đồng nhất. Nên quản lý phiên bản runtime và kiểm thử hiệu lực khi nâng cấp.

## 8. Đọc và review một profile thực tế theo phương pháp có cấu trúc

Khi nhận file seccomp JSON từ một team khác hoặc từ nền tảng, hãy review theo thứ tự; không chỉ nhìn vài tên syscall được chặn.

### 8.1. Câu hỏi trước khi đọc file

1. **Đối tượng:** profile dành cho ứng dụng web, job xử lý dữ liệu, build runner hay agent quan sát?
2. **Nền tảng:** Linux kernel, kiến trúc, runtime, libseccomp, cgroup/user namespace nào?
3. **Thao tác hợp lệ:** workload cần socket, filesystem, thread, process, IPC, mount hay debug gì?
4. **Threat model:** syscall nào có thể mở bề mặt kernel không cần thiết?
5. **Bằng chứng:** profile được test trên phiên bản ứng dụng/digest nào, có canary/rollback không?
6. **Chủ sở hữu:** ai phê duyệt, ai sẽ chỉnh khi nâng runtime/kernel?

### 8.2. Quy trình đọc từng lớp

| Bước | Việc cần kiểm tra | Ví dụ phát hiện |
|---|---|---|
| 1 | Xác định `defaultAction` và errno | `SCMP_ACT_ALLOW` cần cảnh giác vì gần như mọi syscall đều được phép |
| 2 | Đọc danh sách kiến trúc `architectures/archMap` | Rule chỉ phù hợp x86_64 nhưng workload còn chạy arm64 |
| 3 | Liệt kê rule `SCMP_ACT_ALLOW` có/không điều kiện | `mount` được allow rộng dù ứng dụng không cần mount |
| 4 | Liệt kê `ERRNO/TRAP/KILL/LOG/NOTIFY` | `LOG` không phải chặn; `KILL_PROCESS` có thể gây crash |
| 5 | Kiểm tra `args` và cờ masked | Dùng `EQ` thay vì masked, hoặc nhầm index tham số |
| 6 | Kiểm tra điều kiện capability/kernel/runtime | Rule chỉ áp khi được cấp capability hoặc khi hỗ trợ syscall |
| 7 | So sánh với runtime default thực sự | Có vô tình mở thêm một syscall mà default từng chặn? |
| 8 | Kiểm tra ca lỗi/fallback và đường hiếm | `clone3` lỗi `EPERM` làm thư viện không fallback |
| 9 | Kiểm tra thử nghiệm và log | App chạy được, negative test chứng minh syscall không cần bị từ chối |
| 10 | Kiểm tra thay đổi phiên bản | Có owner, hash, lịch review và phương án rollback |

**Mẹo:** Một file JSON dài với hàng trăm syscall không tự động an toàn hơn file ngắn. Điều quan trọng là **default behavior, độ rộng của từng rule, điều kiện và kết quả runtime**, không phải số dòng.

### 8.3. Tên syscall và biến thể dễ bị bỏ sót

| Nhóm hoạt động | Syscall có thể liên quan (minh họa) | Điều nên suy xét |
|---|---|---|
| Tạo process/thread | `clone`, `clone3`, `fork`, `vfork` | Thư viện có thể chuyển giữa variant; không chặn tràn lan khi app còn cần thread |
| Thay namespace | `unshare`, `setns`, một số cách dùng `clone` | Có rủi ro liên quan namespace nhưng policy phải xét flags và quyền thật |
| Mount | `mount`, `umount2`, các API mount mới | App thông thường không nên tự mount; runtime/init có thể cần thao tác trước khi filter được áp |
| BPF/performance | `bpf`, `perf_event_open` | Một số agent giám sát cần ngoại lệ có kiểm soát |
| Keyring | `keyctl`, `add_key`, `request_key` | Có ý nghĩa đối với một số thao tác keyring, không thay secret management |
| Debug process | `ptrace`, `process_vm_readv` và các đường liên quan | Đọc state của tiến trình khác cần đánh giá capability, namespace, LSM |
| Filesystem | `open`, `openat`, `openat2`, `renameat2` | Không dùng seccomp để so đường dẫn; có thể là syscall hợp lệ của app |
| Networking | `socket`, `connect`, `bind`, `sendto` | Chặn toàn bộ có thể làm hỏng dịch vụ; để NetworkPolicy và identity quản lý đích |
| Đồng bộ/thời gian | `futex`, `futex_waitv`, `clock_gettime` | Runtime ngôn ngữ/GC có thể cần ngay cả khi code app không gọi trực tiếp |

Các syscall trong bảng là **nhóm để review**, không khẳng định mặc định bị block hay là nguy hiểm trong mọi ngữ cảnh. Bản thân một syscall có thể có nhiều chế độ, flags và được giới hạn thêm bởi permission/capability.

### 8.4. Không thay RuntimeDefault bằng “deny all” ngẫu hứng

Một allowlist tự tạo chỉ chứa `read/write/exit` sẽ không phù hợp với ứng dụng HTTP thực. Nếu startup thất bại, **không** nên thêm tất cả syscall bằng cách bỏ `defaultAction` thành `ALLOW` rồi công bố đã làm bảo mật xong.

Quy trình đúng là bắt đầu từ profile nền đã chạy được, định nghĩa thay đổi nhỏ và test. Nếu cần một profile **deny-by-default** cho workload đặc thù, phải xây danh sách cho phép dựa trên runtime, ABI, luồng lỗi và kiểm thử đủ sâu, không suy từ một phiên trace ngắn.

## 9. Quan sát hiệu lực trên Kubernetes

### 9.1. Đọc cấu hình đã triển khai

```bash
# Thay các placeholder bằng namespace và Pod được phép quan sát.
kubectl get pods -n security-lab -o wide
kubectl get pod POD_NAME -n security-lab -o yaml
kubectl describe pod POD_NAME -n security-lab

# Xem log lần chạy hiện tại / lần chạy trước khi container restart.
kubectl logs POD_NAME -n security-lab -c app
kubectl logs POD_NAME -n security-lab -c app --previous
```

Những thứ cần tìm:

- `spec.securityContext.seccompProfile` ở Pod.
- `spec.containers[].securityContext.seccompProfile` có override không.
- `status.containerStatuses[]`: đang chạy, restart count, last termination reason/exit code.
- Events: admission bị từ chối, lỗi tạo container/sandbox, thiếu Localhost profile, lỗi mount hoặc lỗi khác.
- Image digest/runtime version/node: xác định đúng môi trường đang chạy.

`kubectl get pod` cho biết **cấu hình được yêu cầu**, nhưng không cho phép kết luận hoàn toàn về nội dung filter đã cài. Đặc biệt với `Localhost`, cần xác minh file và runtime trên node theo quy trình nền tảng.

### 9.2. Đọc `/proc` trong container (khi có shell)

```bash
kubectl exec -n security-lab POD_NAME -c app -- \
  sh -c 'grep -E "^(Name|NoNewPrivs|Seccomp|Seccomp_filters):" /proc/1/status'
```

Nếu image tối giản không chứa `sh`/`grep`, đừng thay image production bằng image debug kém an toàn chỉ để xem một trường. Có thể dùng cơ chế quan sát của node/runtime được phê duyệt hoặc môi trường staging có bản build chẩn đoán tương đương. `kubectl exec` cũng đòi quyền Kubernetes RBAC; không cấp quyền exec rộng cho mọi người chỉ để phục vụ bài lab.

**Kết quả cần diễn giải:**

| `Seccomp` | Ý nghĩa cơ bản |
|---:|---|
| 0 | Không có seccomp mode được bật trên tiến trình đang đọc |
| 1 | Strict mode |
| 2 | Filter mode |

Không nên kết luận `Seccomp: 0` trên một tiến trình **ở host** có nghĩa container đang không có seccomp. Phải đọc đúng tiến trình, đúng PID namespace và đúng thời điểm.

### 9.3. Audit và nhật ký từ chối

Tùy cấu hình audit/kernel và quyền của nhóm vận hành, các nguồn bằng chứng có thể là:

```bash
# Trên VM lab hoặc node được quản trị cho phép (không phải lệnh cho container thường):
sudo ausearch -m SECCOMP

# Xem kernel journal nếu hệ thống ghi sự kiện liên quan.
sudo journalctl -k --no-pager | grep -i seccomp

# Kiểm tra action hỗ trợ và cấu hình logging của kernel khi tồn tại.
cat /proc/sys/kernel/seccomp/actions_avail
cat /proc/sys/kernel/seccomp/actions_logged
```

**Quan trọng:**

- Audit log có thể không có sự kiện vì cấu hình không bật, profile trả `ERRNO` không được log, thiếu quyền hoặc log được gửi tới hệ thống khác.
- `SCMP_ACT_LOG` **không chặn syscall**; ý nghĩa chính là quan sát.
- Một số sự kiện chỉ ghi syscall number/arch và metadata, không tự nêu nguyên nhân logic của ứng dụng.
- Không chia sẻ log chứa PID, đường dẫn, tham số hoặc dữ liệu nhạy cảm ra ngoài kênh điều tra được phép.

Nếu cần tracing, dùng công cụ được phê duyệt trong lab/staging. `strace` có thể yêu cầu quyền ptrace và bị seccomp, capabilities, Yama hoặc LSM giới hạn. **Không cấp `CAP_SYS_PTRACE` hoặc bật privileged cho production chỉ để chạy strace.**

### 9.4. Phân biệt các dấu hiệu khi syscall bị chặn

| Triệu chứng | Một số nguyên nhân có thể | Kiểm tra tiếp |
|---|---|---|
| `Operation not permitted`/`EPERM` | Seccomp `ERRNO=EPERM`, capability, namespace, LSM hoặc permission khác | Rule/errno, CapEff, LSM audit, syscall và môi trường |
| `Function not implemented`/`ENOSYS` | Kernel chưa có syscall hoặc seccomp cố ý trả ENOSYS | Kernel/ABI, runtime default, fallback behavior |
| Tiến trình nhận `SIGSYS` | Seccomp `TRAP`/hành động kill hoặc nguồn tín hiệu khác | Termination info, audit, cấu hình action |
| Container `CrashLoopBackOff` | Startup syscall bị chặn, image lỗi, config không đúng… | Pod events, previous logs, profile và image version |
| Pod không tạo được container | Thiếu file Localhost hoặc profile không parse/không được runtime hỗ trợ | Kubelet/container runtime log và phân phối profile |
| Lỗi chỉ trên một số node | Kernel/runtime/libseccomp/profile file khác nhau | Node inventory, digest, arch, kubelet config |

Nếu tín hiệu `SIGSYS` làm tiến trình thoát, exit code đôi khi được hiển thị theo quy ước `128 + signal number`; nhưng **không dùng một mã thoát cố định làm bằng chứng duy nhất**. Cơ chế xử lý và biểu diễn status thay đổi theo init/runtime/shell.

## 10. Thiết kế quy trình triển khai seccomp theo least privilege

### 10.1. Từ baseline tới profile chuyên biệt

```mermaid
flowchart TD
  A["Xác định workload, image digest, runtime, arch"]
  B["Đặt RuntimeDefault + non-root + drop ALL"]
  C["Chạy test startup, tải, lỗi, shutdown"]
  D{"Có syscall bị chặn?"}
  E["Thu thập log, errno, syscall, ABI"]
  F{"Đây là chức năng cần thiết?"}
  G["Sửa code/cấu hình; tránh syscall không cần"]
  H["Review ngoại lệ nhỏ, kiểm thử riêng"]
  I["Test dương tính & âm tính; kiểm tra kernel filter"]
  J["Canary và monitor; rollback về baseline an toàn"]
  K["Gắn profile version, owner, evidence"]
  A --> B --> C --> D
  D -->|"Không"| I
  D -->|"Có"| E --> F
  F -->|"Không"| G --> C
  F -->|"Có"| H --> C
  I --> J --> K
```

**Chọn đúng hướng sửa:** Lỗi permission sau khi bật seccomp không chứng minh syscall phải được allow. Chúng ta cần xác định liệu chính tính năng đó có phù hợp thiết kế của ứng dụng. Ví dụ một app tự `mount` thiết bị thường nên được thiết kế lại hoặc chuyển sang agent hạ tầng thay vì cho app `mount` trên mọi request.

### 10.2. Kiểm thử dương tính và âm tính

| Nhóm | Ca thử | Kỳ vọng |
|---|---|---|
| Dương tính | Startup, đọc config, mở port ứng dụng | Chạy bình thường dưới profile dự kiến |
| Dương tính | Xử lý request, kết nối database, DNS, TLS | Không có regression về chức năng/latency |
| Dương tính | Nâng tải/concurrency, tạo thread cần thiết | Không bị block syscall hợp lệ trên peak |
| Dương tính | Rotate cert/log, xử lý lỗi, graceful shutdown | Không bị block đường chạy hiếm |
| Âm tính | Thử syscall đã nêu trong deny rule của **lab** | Bị từ chối đúng action/errno |
| Âm tính | Thử khác biệt giữa custom và RuntimeDefault | Chỉ những thay đổi có chủ đích tạo khác biệt |
| Âm tính | Kiểm tra `Unconfined`/profile không được phép | Bị admission policy chặn khi có enforcement |
| Âm tính | Kiểm tra thiếu Localhost profile trên staging node | Tạo Pod thất bại rõ ràng, không âm thầm bỏ seccomp |

Không xây test âm tính bằng những thao tác gây hư hại, DoS hoặc thay cấu hình kernel trên hệ thống thật. Có thể chọn một syscall vô hại như `uname` ở lab để xác minh cơ chế chính sách.

### 10.3. Ma trận tương thích trước khi triển khai

| Trục kiểm thử | Các giá trị cần bao phủ |
|---|---|
| Kiến trúc | x86_64, arm64 và ABI phụ nếu thực tế sử dụng |
| Kernel/node image | Các phiên bản đang chạy trong cluster |
| Container runtime | Docker/containerd/CRI-O theo cấu hình thực tế |
| Libseccomp/OCI runtime | Các bản được cài trên node |
| Ứng dụng | Các image digest/phiên bản được phép deploy |
| Đường chức năng | Startup, steady-state, lỗi, tải đỉnh, graceful shutdown |
| Cấp policy | Pod-level, container-level, Localhost file distribution |
| Năng lực rollback | Quay về profile đã phê duyệt, không phải Unconfined |

Một hồ sơ được kiểm thử trên x86_64 với một kernel không bảo đảm chạy nguyên vẹn trên arm64. Gói hỗ trợ syscall mới có thể xuất hiện sau khi nâng libc hoặc runtime ngôn ngữ, dù business code không thay đổi.

### 10.4. Template ghi lại một ngoại lệ syscall

```text
Tên ngoại lệ:             SEC-EXAMPLE-001
Workload / namespace:     report-api / security-lab
Owner:                    Đội ứng dụng + nhóm nền tảng
Image digest:             sha256:<digest thực tế>
Runtime / kernel / arch:  <ghi rõ>
Profile gốc:              RuntimeDefault <runtime/version>
Syscall và điều kiện:     <tên, số theo ABI, args, action>
Lỗi/bằng chứng:           <timestamp, errno, log, test>
Vì sao chức năng cần:     <mô tả nghiệp vụ>
Phương án không cần syscall: <đánh giá>
Rủi ro và kiểm soát bù:  <mô tả>
Test dương tính:          <kết quả>
Test âm tính:             <kết quả>
Reviewer / ngày duyệt:   <người, ngày>
Kỳ đánh giá lại:         <khi đổi image/kernel/runtime>
Rollback:                 <profile/version đã biết an toàn>
```

Trong một tài liệu public, không điền thông tin nội bộ nhạy cảm, đường dẫn secret hoặc dữ liệu định danh không cần thiết.

## 11. Phân tích mối đe dọa và giá trị của seccomp

### 11.1. Chọn syscall từ threat model, không từ danh sách “nguy hiểm” chung

| Workload / tài sản | Kịch bản cần xét | Syscall liên quan (ví dụ) | Ranh giới/kiểm soát đi cùng |
|---|---|---|---|
| App HTTP thông thường | RCE thử thay namespace/mount | `unshare`, `setns`, `mount`, `clone` biến thể | Seccomp + capabilities + namespace + read-only filesystem |
| Job build code không tin cậy | Code build cố thao tác kernel không phục vụ compile | `bpf`, `perf_event_open`, `keyctl` tùy toolchain | Worker isolation, seccomp, giới hạn tài nguyên, không mount socket host |
| Agent giám sát node | Công cụ được phép quan sát process, performance | `perf_event_open`, `bpf`, `ptrace` tùy tác vụ | Phân tách agent, ranh giới node, quyền có kiểm soát, audit |
| Dịch vụ quản lý secret | Lộ key từ file/volume hoặc API | `openat`, `read` là syscall hợp lệ của nhiều ứng dụng | File permissions, mount secret tối thiểu, identity/RBAC; không lọc theo path bằng seccomp |
| Frontend gọi backend | Gửi request sai quyền hoặc quét mạng | `socket`, `connect` vốn là chức năng bình thường | NetworkPolicy, mTLS/TLS, xác thực và authorization |

Đừng áp dụng deny rule cho `socket` hay `read` chỉ vì chúng có thể bị lạm dụng: một HTTP service thực sự cần mạng và đọc dữ liệu. Seccomp hữu ích nhất khi từ chối **các lớp syscall không thuộc vai trò** của workload, sau khi đã xác minh rủi ro tương thích.

### 11.2. Ba mô hình thất bại cần phân biệt

**Trường hợp 1 — Profile quá rộng:** Workload có seccomp filter nhưng `defaultAction=ALLOW` và hầu như không chặn gì. Về hình thức “đã có profile”, nhưng không đạt mục tiêu giảm attack surface.

**Trường hợp 2 — Profile quá chặt:** Một bản cập nhật Go/Java/Python hoặc libc gọi syscall mới ở nhánh tải đỉnh. Profile từ chối; ứng dụng lỗi hoặc crash, ảnh hưởng availability. Đây cũng là rủi ro bảo mật vận hành vì giảm khả năng phục vụ.

**Trường hợp 3 — Tắt profile khi sửa lỗi:** Team thấy `EPERM` và chuyển sang `Unconfined` hoặc container privileged. Chức năng có thể chạy lại, nhưng phần lớn mục tiêu phòng vệ theo syscall đã bị bỏ qua. Cần root-cause và ngoại lệ có chứng cứ.

Từ đó, mục tiêu của quá trình hardening không phải chỉ tăng số syscall bị chặn; đó là **giảm các hành vi kernel không cần thiết mà vẫn duy trì đầy đủ chức năng hợp lệ**.

## 12. Tình huống thực tế và cách xử lý

### Tình huống A — Ứng dụng lỗi sau khi nâng runtime

Một container Python chạy ổn với `RuntimeDefault`. Sau khi đổi node image/runtime, một thư viện mới gọi syscall không được profile hiện tại xử lý theo cách ứng dụng mong đợi; request đột nhiên thất bại với `EPERM`.

**Điều tra:** Ghi image digest, node, kernel, runtime/libseccomp version và thời điểm regression. So sánh syscall thực tế và errno giữa node cũ/mới trong môi trường staging; đọc log/audit nếu có. Kiểm tra có phải `clone3`/`openat2` hoặc một syscall khác cùng cơ chế fallback hay không.

**Cách xử lý:** Xác định trách nhiệm của application/library và runtime profile, cập nhật/điều chỉnh có kiểm soát hoặc pin/rollback phiên bản cần thiết; không mở toàn bộ syscalls bằng `Unconfined`. Gắn kiểm thử tương thích vào quy trình nâng cấp node.

### Tình huống B — Localhost profile chỉ có trên một nửa số node

Workload cấu hình `Localhost` với `profiles/report-api-v3.json`. Pod chạy được trên node A nhưng không khởi tạo trên node B.

**Điều tra:** Kiểm tra đúng `--root-dir` và thư mục profile của kubelet trên từng node, checksum file, ownership, JSON/schema, runtime support và scheduling constraint. `kubectl describe pod` có thể hiển thị sự kiện thất bại khi tạo container.

**Cách xử lý:** Dùng quy trình quản lý node phân phối cùng profile đã review cho tất cả node đủ điều kiện, hoặc chỉ schedule workload vào node đã đáp ứng điều kiện. Không bỏ `seccompProfile` để “cho chạy mọi nơi” khi chưa có đánh giá rủi ro.

### Tình huống C — Scanner thấy `Seccomp: 2` và báo mọi thứ an toàn

Một công cụ kiểm kê đọc `Seccomp: 2` từ `/proc/1/status` và gắn nhãn “secured”.

**Phân tích:** `2` chỉ biểu thị filter mode, không nói profile đang allow hay deny syscall nào. Một profile chỉ có default `ALLOW` cũng có thể khiến `Seccomp: 2`.

**Cách xử lý:** Đối chiếu Pod spec, runtime/default profile, Localhost file và negative tests. Kết hợp policy admission, capabilities, user identity, LSM và kiểm soát secrets/network.

### Tình huống D — Team muốn bắt toàn bộ syscall để học

Một nhóm bật profile `SCMP_ACT_LOG` cho mọi syscall và cho rằng sau một giờ log đã tạo đủ allowlist production.

**Phân tích:** `LOG` cho phép syscall chạy; log có thể chưa đầy đủ, đặc biệt ở nhánh lỗi hoặc trong những tình huống hiếm. Dữ liệu audit có thể nhạy cảm và tạo tải quan sát đáng kể.

**Cách xử lý:** Dùng profiling trên môi trường kiểm thử có dữ liệu giả, kết hợp trace của các nhánh lỗi/tải và hiểu syscall runtime; xây profile trên baseline vững, rồi test cả luồng hợp lệ và hành vi bị cấm.

### Tình huống E — Workload Kubernetes bị `SIGSYS`

Một container vừa chuyển sang custom profile thì liên tục restart. Application log ngắn hoặc không có; trạng thái terminated cho thấy tín hiệu liên quan.

**Điều tra:** Tìm action `KILL_PROCESS`/`TRAP` trong profile, kiểm tra metadata runtime và log/audit trên node được phép. Lặp lại trong staging với image digest và profile version giống production. Xác định syscall/ABI và đoạn mã gọi nó.

**Cách xử lý:** Chuyển về **profile trước đó đã được phê duyệt** theo quy trình rollback, xác minh dịch vụ phục hồi; phân tích vì sao custom rule chặn code path hợp lệ. Không chọn `Unconfined` lâu dài như biện pháp sửa lỗi.

### Tình huống F — Pod có sidecar đặc quyền

Ứng dụng dùng `RuntimeDefault` và drop capabilities, nhưng một sidecar chạy `privileged` hoặc cấu hình `Unconfined` để thao tác mạng/process.

**Phân tích:** Hồ sơ seccomp của main container không bảo đảm toàn Pod có cùng mức kiểm soát. Sidecar có thể chia sẻ network namespace, volume hoặc credential theo thiết kế Pod. Một container có quyền rộng là ranh giới cần threat model riêng.

**Cách xử lý:** Tách agent nền tảng khỏi Pod ứng dụng nếu có thể; review quyền/volume/secret của từng container, áp Pod Security admission và ghi ngoại lệ có chủ sở hữu.

## 13. Quản lý profile như một artifact bảo mật

Profile seccomp tùy chỉnh nên được quản trị tương tự policy/code:

- **Có phiên bản và người sở hữu:** profile gắn với workload, runtime, kiến trúc, ngày sửa, commit và reviewer.
- **Có provenance và hash:** kiểm tra checksum của file Localhost ở mỗi node; chỉ phân phối qua kênh được phê duyệt.
- **Có test:** kiểm tra schema, được runtime chấp nhận, chức năng hợp lệ, thao tác bị cấm và các luồng lỗi.
- **Có canary:** triển khai đến một tập nhỏ workload/node trước, theo dõi restart, latency, error rate và audit.
- **Có rollback:** quay về phiên bản profile cũ đã kiểm chứng, không “tạm” bật `Unconfined` nếu không có quy trình ngoại lệ.
- **Có chính sách change control:** đổi profile khi image, base image, libc, kernel, runtime hoặc kiến trúc thay đổi.
- **Có giám sát:** theo dõi Pod admission/restart, syscall denial phù hợp, node discrepancy và hành vi application.

### 13.1. Ví dụ bảng quản lý release

| Trường | Giá trị minh họa |
|---|---|
| Ứng dụng | `report-api` |
| Image | `registry.example.com/apps/report-api@sha256:<digest thật>` |
| Baseline | `RuntimeDefault`, containerd/runc theo inventory |
| Profile riêng (nếu cần) | `profiles/report-api-v3.json` |
| Kiến trúc | x86_64; arm64 chưa phê duyệt nếu chưa test |
| Lý do chỉnh | Từ chối syscall không thuộc chức năng ứng dụng |
| Kiểm tra dương tính | API, DB, TLS, DNS, shutdown, load test |
| Kiểm tra âm tính | Syscall test đại diện đúng hành động |
| Owner | Nhóm ứng dụng + nền tảng |
| Phê duyệt | Reviewer bảo mật theo quy trình tổ chức |
| Rollback | Trở lại `RuntimeDefault` đã kiểm thử hoặc profile phiên bản trước |

Trong bảng minh họa, chuỗi `<digest thật>` là placeholder. Không đưa digest giả vào manifest chạy thật; xác minh registry và image đã scan/ký theo chính sách trước khi rollout.

### 13.2. CI/CD không chỉ kiểm tra JSON đúng cú pháp

Một công việc CI có thể:

1. Parse JSON và kiểm tra schema phiên bản runtime dự kiến.
2. Chặn các thay đổi như `defaultAction=SCMP_ACT_ALLOW` hoặc `Unconfined` nếu vượt ngoài danh sách ngoại lệ.
3. So sánh rule mới với profile đã duyệt; hiển thị syscall/action bị mở rộng hoặc siết chặt.
4. Chạy workload bằng image digest của build hiện tại với đúng profile trên môi trường Linux có runtime tương thích.
5. Kiểm thử chức năng và các negative tests đã xác định.
6. Gắn kết quả kiểm thử với commit/image digest/profile hash; chỉ cho phép promote khi pass.

**Kiểm tra JSON hợp lệ chưa đủ**: một JSON đúng cú pháp có thể chứa syscall name không được runtime hỗ trợ, hành động không được kernel cho phép hoặc quy tắc phá chức năng runtime.

## 14. Checklist review profile trước khi phát hành

- [ ] Workload, image digest, kernel/runtime/libseccomp/arch mục tiêu đã được xác định.
- [ ] Phân biệt `RuntimeDefault`, `Localhost` và `Unconfined`; không cho Unconfined ngầm ngoài policy.
- [ ] Đọc `defaultAction` trước, không coi “có seccomp JSON” là đã harden.
- [ ] Mọi rule `ALLOW` mở rộng được giải thích bằng chức năng cần thiết.
- [ ] Mọi rule `ERRNO` có mã errno phù hợp với cách thư viện xử lý lỗi/fallback.
- [ ] Các rule `args` có index, toán tử, bitmask và ABI đúng; không dựa vào giá trị con trỏ để so nội dung file.
- [ ] Kiểm tra các syscall biến thể như `clone/clone3`, `openat/openat2`, các ABI và runtime phiên bản khác nhau.
- [ ] Không dùng `LOG` như bằng chứng chặn syscall.
- [ ] Không cấp `CAP_SYS_ADMIN`, `CAP_SYS_PTRACE` hoặc `privileged` chỉ để sửa lỗi seccomp.
- [ ] Docker hoặc Kubernetes runtime thật chấp nhận profile và tiến trình chạy `Seccomp: 2` khi dự kiến.
- [ ] Có test dương tính: startup, xử lý tải, branch lỗi, rotate và shutdown.
- [ ] Có test âm tính: syscall bị chặn theo thiết kế, không tạo lỗ hổng khi thay rule.
- [ ] Nếu `Localhost`, file đã được phân phối và kiểm tra checksum trên mọi node đủ điều kiện.
- [ ] Admission/Kubernetes Pod Security được cấu hình phù hợp; sidecar và init container đã được review.
- [ ] Có giám sát lỗi seccomp/audit, application latency, restart và sự kiện node.
- [ ] Có owner, hồ sơ ngoại lệ, version, test evidence và rollback về baseline đã kiểm chứng.
- [ ] Kết hợp seccomp với non-root, capabilities tối thiểu, LSM, filesystem, cgroups, network policy và RBAC.

## 15. Bài tập củng cố và tự đánh giá

### Bài tập 1 — Đọc policy JSON

Giả sử một profile có:

```json
{
  "defaultAction": "SCMP_ACT_ERRNO",
  "defaultErrnoRet": 1,
  "syscalls": [
    {
      "names": ["read", "write", "exit", "exit_group"],
      "action": "SCMP_ACT_ALLOW",
      "args": []
    },
    {
      "names": ["uname"],
      "action": "SCMP_ACT_LOG",
      "args": []
    }
  ]
}
```

Hãy trả lời:

1. Các syscall ngoài danh sách bị xử lý như thế nào?
2. `uname` có bị chặn không? Vì sao?
3. Nếu đưa profile này vào một app HTTP đầy đủ, khả năng chạy thành công thế nào?
4. Nếu hệ thống không có audit log của `uname`, có thể kết luận rule không áp dụng không?

**Gợi ý đáp án:** Mặc định trả `EPERM`; `LOG` không chặn `uname`, chỉ yêu cầu ghi nhận theo cơ chế logging khi hỗ trợ; allowlist quá thiếu nên app HTTP nhiều khả năng thất bại; thiếu log không chứng minh bộ lọc vắng mặt.

### Bài tập 2 — Phân biệt những lớp kiểm soát

Điền biện pháp phù hợp cho từng nhu cầu:

| Nhu cầu | Seccomp đủ không? | Biện pháp nên kết hợp |
|---|---|---|
| Chỉ cho app đọc `/etc/app/config.yml`, không đọc `/etc/secret` | ? | ? |
| Giới hạn app dùng tối đa 256 MiB RAM | ? | ? |
| Ngăn app gọi `bpf` nếu không cần | ? | ? |
| Chỉ cho frontend Pod kết nối database qua 5432 | ? | ? |
| Ngăn container chạy như root | ? | ? |
| Ngăn sử dụng `mount` trong container app thông thường | ? | ? |

**Gợi ý:** File permission/LSM cho path; cgroups cho memory; NetworkPolicy/identity cho luồng mạng; `runAsNonRoot` cho UID; seccomp có thể hỗ trợ hạn chế `bpf`/`mount` nhưng vẫn phải kiểm tra các lớp quyền khác.

### Bài tập 3 — Thiết kế profile cho một workload

Một `payments-api` sử dụng Go, có hai container (app và telemetry sidecar). Ứng dụng nghe TCP 8080, gọi database, ghi log stdout; không cần mount, chỉnh route hay thao tác eBPF.

Hãy viết một bản thiết kế (không cần tự liệt kê mọi syscall):

1. Cấu hình Pod-level seccomp và container-level exceptions (nếu có).
2. Cấu hình capability, non-root và no-new-privileges bổ sung.
3. Năm ca kiểm thử dương tính, hai ca âm tính.
4. Tại sao không cho `SCMP_ACT_ERRNO` tất cả syscall chỉ sau khi thấy một trace 30 giây?
5. Cách kiểm tra hiệu lực trên node và cách rollback khi có regression.

**Gợi ý:** Ưu tiên `RuntimeDefault` cho cả app/sidecar, không có ngoại lệ nếu không có bằng chứng; kiểm tra ảnh hưởng khi nâng Go runtime/libc và giữ khả năng chạy trên mọi node được phép.

### Bài tập 4 — Phân tích lỗi đa kiến trúc

Một custom profile được viết/test trên x86_64. Sau khi thêm node arm64, khoảng một nửa số Pod bị lỗi khởi tạo.

Hãy đưa ra **ít nhất sáu kiểm tra**, bao gồm:

- Tên kiến trúc và syscall numbers/ABI.
- Schema/arch map tương thích với runtime.
- Cùng hash file Localhost trên node.
- Runtime/libseccomp version.
- Image hỗ trợ kiến trúc.
- Pod event và log khi tạo container.
- Quá trình rollback theo đúng chính sách.

**Gợi ý:** Không kết luận nguyên nhân chỉ từ một trường `Seccomp: 2`. Cần phân biệt failure do image/architecture và failure do profile.

### Bài tập 5 — Phản ứng khi seccomp chặn syscall

Sau một rollout, ứng dụng báo `Operation not permitted`. Một người đề xuất đổi Pod thành:

```yaml
securityContext:
  seccompProfile:
    type: Unconfined
```

Hãy viết hướng xử lý thay thế với bảy bước: thu thập chứng cứ, xác định syscall/errno, kiểm tra capability/LSM, xem quyền của workload, đánh giá tính cần thiết, test ngoại lệ tối thiểu trong staging, rollback về profile được duyệt và monitor. Giải thích vì sao `Unconfined` không phải “phương pháp sửa lỗi” bảo mật an toàn.

### Bài tập 6 — Phân biệt “có filter” với “có bảo vệ”

Hai container có kết quả:

```text
Container A: Seccomp: 2, profile defaultAction = SCMP_ACT_ALLOW
Container B: Seccomp: 2, profile từ RuntimeDefault đã kiểm chứng
```

Câu hỏi:

1. Vì sao chỉ số `Seccomp: 2` giống nhau nhưng mức rủi ro có thể khác?
2. Container A có thực sự chặn syscall nào nếu không có rule deny không?
3. Container B có được bảo vệ khỏi mọi lỗi kernel và lộ secret không?
4. Bạn cần bằng chứng nào trước khi gắn nhãn “compliant”?

**Gợi ý:** Hiệu lực thực phụ thuộc rule, action, ABI, phạm vi tiến trình và các lớp bảo vệ khác. Một checkbox duy nhất không thể thay thế kiểm chứng.

## 16. Tóm tắt

1. **Seccomp filter** là cơ chế Linux kiểm soát system call tại ranh giới user space → kernel, giảm bề mặt tấn công của tiến trình container.
2. **Bắt đầu từ `defaultAction`** khi đọc JSON: policy mặc định cho qua và policy mặc định từ chối là hai tư duy khác nhau; các rule `ALLOW`/`ERRNO`/`LOG` có hậu quả khác hẳn.
3. **Seccomp nhìn số syscall, kiến trúc và giá trị đối số**, không trực tiếp đọc nội dung path/URL/con trỏ. Nó không thay filesystem permissions, LSM, NetworkPolicy, RBAC, capabilities hay cgroups.
4. **`RuntimeDefault` là baseline có tính thực dụng** cho phần lớn ứng dụng. Custom profile cần có owner, version, test, phân phối node và rollback; `Unconfined` là ngoại lệ rủi ro.
5. **Đọc `/proc/<pid>/status` đúng tiến trình** để xác định trạng thái filter, nhưng `Seccomp: 2` không cho biết policy đang chặn gì.
6. **Kiểm thử cả hai phía:** chức năng hợp lệ phải chạy và syscall bị cấm phải bị từ chối; không vội thêm `ALLOW` hoặc tắt seccomp khi thấy `EPERM`.
7. **Seccomp thuộc chiến lược phòng vệ nhiều lớp:** image sạch nguồn, quét CVE/SBOM, ít capability, non-root, filesystem an toàn, chính sách mạng, giới hạn tài nguyên và giám sát runtime phải đi cùng nhau.

## Tài liệu tham khảo

- [Linux manual — seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html): chế độ, hành động, cài bộ lọc và mức ưu tiên.
- [Linux kernel documentation — Seccomp BPF](https://www.kernel.org/doc/html/latest/userspace-api/seccomp_filter.html): kiến trúc seccomp filter và đối tượng `seccomp_data`.
- [Linux manual — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): quyền capability và quan hệ với syscall.
- [Docker — Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/): cách Docker dùng default/custom seccomp profile.
- [Open Container Initiative — Linux seccomp configuration](https://github.com/opencontainers/runtime-spec/blob/main/config-linux.md#seccomp): mô hình khai báo seccomp trong runtime spec.
- [Kubernetes — Restrict a Container's Syscalls with seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/): hướng dẫn `RuntimeDefault`/`Localhost` và kiểm chứng.
- [Kubernetes — Seccomp and Kubernetes](https://kubernetes.io/docs/reference/node/seccomp/): cách kubelet/runtime xử lý seccomp và hồ sơ local.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): seccompProfile, capabilities và các cơ chế bảo vệ bổ sung.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): yêu cầu bảo mật theo các mức chính sách.

**Thông điệp cốt lõi:** Một hồ sơ seccomp chỉ có giá trị khi người vận hành hiểu rõ **syscall nào được cho phép, bị chặn bằng action nào, ở kiến trúc/runtime nào**, và có bằng chứng ứng dụng vẫn chạy đúng. Áp dụng `RuntimeDefault` nhất quán, chỉ tùy chỉnh dựa trên nhu cầu đã kiểm chứng, rồi duy trì giám sát và rollback như đối với mọi chính sách bảo mật quan trọng.
