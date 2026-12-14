# No-new-privileges và kiểm soát nâng quyền

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Đặc quyền Linux  
> **Bài học:** No-new-privileges và kiểm soát nâng quyền
>
> **Câu hỏi trung tâm:** Nếu một ứng dụng trong container bị khai thác và kẻ tấn công có thể thực thi chương trình khác, làm thế nào để ngăn lần thực thi đó mang lại **đặc quyền mới** thông qua setuid, setgid hoặc file capabilities? Cờ `no_new_privs` giúp tới đâu, và những gì nó **không** thể bảo vệ?

## 1. Mục tiêu học tập và vị trí trong DevSecOps

Trong container Linux, quyền thực tế của một tiến trình được quyết định bởi **UID/GID**, các tập **Linux capabilities**, chính sách kiểm soát truy cập, cấu hình namespaces, mount, runtime và những tài nguyên mà tiến trình được cấp. Một ứng dụng khởi chạy với quyền hạn chế vẫn có thể gọi chương trình khác. Nếu chương trình đó có cơ chế cấp quyền đặc biệt, một lần `execve()` có thể làm thay đổi ngữ cảnh đặc quyền.

**`no_new_privs` (NNP)** là cơ chế của kernel Linux nhằm ngăn một tiến trình nhận thêm đặc quyền qua `execve()` so với quyền mà nó có thể thực hiện nếu không qua lần `execve()` đó. Đây là một điều kiện rất hữu ích cho **least privilege** và phòng thủ sau khi ứng dụng bị khai thác; nhưng cơ chế này không tự tước quyền đang có, không phải bộ lọc syscall và cũng không thay thế cách ly kernel/host.

Sau bài học, người học có thể:

1. Giải thích thế nào là **nâng quyền**, phân biệt nâng quyền qua `execve()` với các đường tấn công không dựa vào `execve()`.
2. Mô tả trạng thái `no_new_privs`, cách kernel duy trì nó qua `fork()`, `clone()` và `execve()`, cùng đặc tính **không thể tắt sau khi bật** trong chuỗi thực thi đó.
3. Nêu tác động của NNP đối với **set-user-ID, set-group-ID, file capabilities** và một số chuyển đổi quyền của Linux Security Modules (LSM).
4. Đọc được `NoNewPrivs` trong `/proc/<pid>/status` và kiểm chứng bằng công cụ Linux, Docker, Kubernetes.
5. Cấu hình **Docker `--security-opt no-new-privileges`** và Kubernetes **`allowPrivilegeEscalation: false`** đúng ngữ cảnh.
6. Phân biệt NNP với **non-root**, **drop capabilities**, **seccomp**, **read-only filesystem**, **user namespaces/rootless**, **RBAC** và **network policy**.
7. Nhận diện các tác động tương thích khi ứng dụng hợp lệ dựa vào setuid helper, file capabilities hoặc cơ chế chuyển quyền.
8. Phân tích tình huống thực tế, thiết kế phòng vệ nhiều lớp và ghi lại bằng chứng thay vì kết luận “đã an toàn” chỉ từ một cờ.

Trong toàn bộ DEVSECOPS_CONTAINER_SECURITY, NNP là một **kiểm soát ở giai đoạn runtime**. Cần kết hợp với image an toàn, quét lỗ hổng và SBOM, kiểm soát registry, quản lý secrets, chính sách Pod/Kubernetes, giám sát tiến trình và quy trình ứng phó sự cố.

## 2. Trước khi học NNP: tiến trình Linux có những loại quyền nào?

### 2.1. UID, EUID, GID và EGID

Một tiến trình Linux có nhiều định danh liên quan đến quyền:

- **Real UID (RUID):** định danh người dùng gốc của tiến trình trong các tình huống thông thường.
- **Effective UID (EUID):** được dùng cho nhiều quyết định truy cập và đặc quyền.
- **Saved set-user-ID:** lưu một định danh để tiến trình có thể khôi phục EUID trong những điều kiện được phép.
- **Filesystem UID (FSUID):** liên quan trực tiếp đến kiểm tra quyền truy cập filesystem ở một số đường xử lý kernel.
- Các định danh tương tự tồn tại cho **GID**, gồm real/effective/saved và filesystem GID.

Ví dụ, `id` cho biết UID/GID hiện tại; các trường `Uid` và `Gid` trong `/proc/self/status` hiển thị nhiều định danh theo thứ tự tương ứng.

```bash
id
grep -E '^(Uid|Gid|Groups):' /proc/self/status
```

Khi đánh giá container, **`USER` trong Dockerfile hoặc `runAsUser` trong Pod spec chỉ là một phần bức tranh**. Các credential tại thời điểm chạy còn phụ thuộc runtime, entrypoint, capability và ánh xạ user namespace.

### 2.2. “Root” và các năng lực đặc biệt

Theo truyền thống, UID 0 đại diện cho **root**. Trên Linux hiện đại, nhiều quyền đặc biệt được phân tách thành **capabilities**, ví dụ:

| Capability | Khả năng điển hình | Rủi ro nếu cấp thừa |
|---|---|---|
| `CAP_SETUID` / `CAP_SETGID` | Thay đổi một số định danh UID/GID theo quyền tương ứng | Ứng dụng có thể tự đổi identity ngoài nhu cầu |
| `CAP_DAC_OVERRIDE` | Bỏ qua một số kiểm tra quyền filesystem thông thường | Đọc/ghi file được bảo vệ bởi DAC |
| `CAP_NET_ADMIN` | Quản trị mạng trong phạm vi được phép | Thay route/interface hoặc thiết lập mạng nhạy cảm |
| `CAP_SYS_PTRACE` | Mở rộng khả năng trace/kiểm tra tiến trình khi điều kiện khác cho phép | Đọc/thao tác trạng thái tiến trình |
| `CAP_SYS_ADMIN` | Nhóm quyền rất rộng, liên quan nhiều chức năng kernel | Tăng bề mặt tương tác với kernel và host |

Kernel còn đánh giá **user namespace, permission, seccomp, LSM** và ngữ cảnh cụ thể. Chỉ thấy tên capability trong cấu hình chưa đủ khẳng định một hành động nguy hiểm sẽ thành công.

### 2.3. Một tiến trình có thể có nhiều tập capability

Linux mô hình hóa capability bằng các tập như:

- **Permitted (P):** tập khả năng mà tiến trình có thể đưa vào tập hiệu lực theo quy tắc kernel.
- **Effective (E):** tập đang được dùng trong nhiều kiểm tra đặc quyền.
- **Inheritable (I):** tham gia một phần phép tính quyền khi thực thi file mới.
- **Bounding (B):** giới hạn khả năng nhận thêm capability theo các đường được kernel định nghĩa, đặc biệt qua thực thi file.
- **Ambient (A):** những capability có thể duy trì qua `execve()` của chương trình không mang đặc quyền theo điều kiện kernel.

Ví dụ kiểm tra trạng thái:

```bash
grep -E '^(CapInh|CapPrm|CapEff|CapBnd|CapAmb):' /proc/self/status
```

Những tập này quan trọng vì **NNP không có nghĩa tự động làm tất cả chúng bằng 0**. Một process đang giữ capability có thể vẫn sử dụng capability đó sau khi bật NNP nếu quyền và các hạn chế khác cho phép.

## 3. Đặc quyền có thể thay đổi khi nào?

### 3.1. `execve()` không phải là `fork()`

- **`fork()`:** tạo process con từ process hiện tại, kế thừa nhiều thuộc tính.
- **`clone()`:** hỗ trợ tạo task/process hoặc thread với các tài nguyên được chia sẻ theo cờ; container runtimes cũng sử dụng các cơ chế tạo namespace liên quan.
- **`execve()`:** thay chương trình đang chạy trong process bằng một chương trình khác; PID có thể được giữ nguyên nhưng image thực thi, stack, mappings và một số thông tin bảo mật được tính lại.

Nhiều cơ chế **nhận thêm đặc quyền** xảy ra trong quá trình `execve()`, chẳng hạn thực thi file setuid hoặc file có capabilities được gắn.

```mermaid
flowchart TD
    A["Process đang chạy: UID/capabilities hiện có"] --> B["execve() một binary mới"]
    B --> C{"File/chính sách có thể thay đổi đặc quyền?"}
    C -->|"Có setuid/setgid/file capabilities"| D["Kernel tính credential mới"]
    C -->|"Không"| E["Chạy binary theo quyền hiện hành"]
    D --> F{"no_new_privs = 1?"}
    F -->|"Có"| G["Không nhận thêm đặc quyền qua execve"]
    F -->|"Không"| H["Quy tắc cấp quyền thông thường có thể áp dụng"]
```

Đây là sơ đồ khái niệm. Kết quả chính xác chịu tác động bởi user namespaces, mount flags, capabilities, LSM và luật của kernel.

### 3.2. Setuid/setgid binaries

Một executable trên Linux có thể có **set-user-ID** hoặc **set-group-ID bit**. Nếu cơ chế này được phép hoạt động, việc chạy binary có thể làm EUID/EGID của process thay đổi thành chủ sở hữu file hoặc group của file.

Ví dụ đầu ra minh họa của `ls -l`:

```text
-rwsr-xr-x 1 root root 60000 Jan 01 10:00 /usr/bin/example-helper
```

Chữ `s` ở vị trí execute của owner cho biết setuid. Ví dụ này **không có nghĩa mọi hệ đều có file tên như vậy**.

NNP sẽ làm cho một lần `execve()` **không cấp quyền bổ sung dựa vào setuid/setgid** khi flag đã được bật. Binary vẫn có thể thực thi, nhưng hành vi chương trình phụ thuộc vào quyền cần thiết để chạy chức năng của nó.

### 3.3. File capabilities

Thay vì đánh dấu một binary chạy như root, quản trị viên có thể gán file capabilities để binary có một số năng lực khi được thực thi. Đây là một cơ chế thay đổi quyền ở ranh giới `execve()`.

Ví dụ một chương trình có file capability phục vụ thao tác mạng trong cấu hình phù hợp. Khi process bật NNP, `execve()` không được cấp **năng lực mới** mà process không có từ trước chỉ nhờ file capability đó. Các quyền được giữ từ process ban đầu hoặc những phép biến đổi không làm tăng đặc quyền phải được đánh giá theo quy tắc capability thực tế.

Đừng giải thích quá mức rằng “NNP xóa toàn bộ file capability khỏi hệ thống” hoặc “mọi chương trình có file capability đều không chạy được”. File vẫn tồn tại; **việc tăng đặc quyền qua thực thi file** mới là điều bị hạn chế.

### 3.4. LSM và chuyển đổi quyền khi chạy chương trình

Một số Linux Security Modules có thể áp một chuyển đổi security domain hoặc điều chỉnh ràng buộc khi process gọi `execve()`. Theo quy tắc NNP, các chuyển đổi **làm nới lỏng** hạn chế theo đường thực thi không được dùng để thu thêm đặc quyền. Các profile/nhãn và chính sách cụ thể có thể tạo thêm giới hạn.

**Hệ quả vận hành:** ứng dụng vốn dựa vào chuyển đổi domain/quyền đặc biệt có thể gặp hành vi khác khi bật NNP. Cần kiểm thử với profile AppArmor/SELinux và bản phân phối mục tiêu.

## 4. `no_new_privs` là gì?

### 4.1. Định nghĩa chính xác

`no_new_privs` là một bit trạng thái của task trong Linux. Khi được bật, **`execve()` không thể mang lại đặc quyền mà process không thể thực hiện nếu không qua `execve()` đó**.

Những ví dụ điển hình bị chặn tại ranh giới này gồm:

- **Setuid** không làm process nhận EUID đặc quyền mới chỉ do thực thi file.
- **Setgid** không làm process nhận EGID đặc quyền mới chỉ do thực thi file.
- **File capabilities** không được dùng để trao capability mới vượt phạm vi NNP cho phép.
- Một số cơ chế LSM không được nới lỏng ràng buộc qua `execve()`.

Đây là **cam kết chống tăng đặc quyền qua thực thi chương trình**, không phải bộ lọc toàn bộ hoạt động của process.

### 4.2. Thuộc tính quan trọng

| Thuộc tính | Ý nghĩa | Hệ quả |
|---|---|---|
| **Bật một chiều** | Khi NNP đã bật cho task, không thể tắt lại trong chuỗi thực thi đó | Tránh việc chương trình con bỏ bảo vệ trước khi thực thi helper |
| **Kế thừa khi fork/clone** | Trạng thái được kế thừa bởi task được tạo từ task đã bật NNP | Các process con không “thoát” NNP bằng cách fork |
| **Giữ qua execve** | NNP không tự mất khi thay executable | Không thể gọi binary setuid để phục hồi đường tăng quyền |
| **Không cần root để bật** | Process có thể tự yêu cầu NNP | Ứng dụng và launcher có thể tự áp dụng |
| **Không tự giảm quyền đang có** | UID 0 hoặc capability hiện hữu không tự biến mất | Phải kết hợp non-root, drop capabilities và policy |
| **Không chống mọi loại tấn công** | Lỗi kernel, secret/API, mounts, network vẫn có thể tạo ảnh hưởng | Cần phòng thủ đa lớp |

NNP gắn với trạng thái task/thread và được kế thừa theo các quy tắc kernel; trong ứng dụng đa luồng, cần quan sát đúng **thread và chuỗi process thực thi**. Không nên chỉ thấy một thread có NNP rồi suy ra mọi sibling thread đang chạy đều có trạng thái giống nhau.

### 4.3. NNP có cấp quyền mới để gọi `prctl()` không?

Không. Process có thể dùng giao diện `prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)` để **đặt cờ hạn chế cho chính nó**. Việc đó không tạo capability mới hoặc thêm quyền truy cập file. Vì cơ chế làm giảm một đường tăng quyền, kernel cho phép process không đặc quyền bật nó.

Ở thời điểm đã bật, việc cố đặt lại giá trị 0 hoặc dùng một phương pháp khác để tắt cờ sẽ không thành công theo giao diện kernel thông thường.

### 4.4. Đọc trạng thái NNP

Trong môi trường Linux có `/proc`:

```bash
grep '^NoNewPrivs:' /proc/self/status
```

Đầu ra thường có dạng:

```text
NoNewPrivs:	0
```

hoặc:

```text
NoNewPrivs:	1
```

- `0`: process đang đọc không có cờ NNP được bật.
- `1`: process đang đọc có cờ NNP được bật.

**Chú ý:** `/proc/self` đại diện cho process thực hiện lệnh đọc, thường là `grep` trong ví dụ. Nó không tự phản ánh trạng thái mọi process của Pod. Để đánh giá một process cụ thể, đọc `/proc/<pid>/status` theo quyền phù hợp, đồng thời đối chiếu runtime configuration.

## 5. NNP ngăn gì, và không ngăn gì?

### 5.1. Bảng phân định tác động

| Tình huống | NNP tác động thế nào? | Còn cần kiểm soát gì? |
|---|---|---|
| User thường chạy executable setuid root | Không nhận quyền root mới chỉ nhờ `execve()` đó | Kiểm kê helper, quyền filesystem, cập nhật phần mềm |
| Binary có file capabilities | Không nhận capability tăng thêm qua `execve()` trái với NNP | Capability sets, file provenance, runtime policy |
| Process đã là root trước khi bật NNP | **Không tự tước** UID 0 hoặc đặc quyền đã có | Chạy non-root, giảm capabilities, user namespace |
| Process có `CAP_SYS_ADMIN` trước khi bật NNP | NNP không tự drop capability này | Drop capability, LSM, seccomp, policy |
| Ứng dụng bị RCE và đọc được secret đã mount | NNP **không chặn** quyền đọc hợp lệ của process | Secret scope, filesystem permissions, rotation |
| Workload có token Kubernetes API quyền cao | NNP không hạn chế verbs/resources của token | RBAC, ServiceAccount, admission, API audit |
| Container có hostPath có quyền ghi | NNP không tự gỡ mount hoặc thu hồi quyền file | Loại bỏ hostPath, read-only, user mapping |
| Workload gửi dữ liệu ra mạng | NNP không lọc lưu lượng | NetworkPolicy/egress, firewall, mTLS, monitoring |
| Kernel hoặc runtime có lỗi có thể khai thác | NNP có thể làm hẹp một số tiền đề, **không bảo đảm chống lỗi** | Bản vá, seccomp, LSM, isolation bổ sung |
| Tạo quá nhiều tiến trình | NNP không tự giới hạn process count | Cgroup pids, resources, code fix |

### 5.2. Vì sao không thể dùng NNP thay `runAsNonRoot`?

Giả sử container bắt đầu bằng UID 0. Bật NNP không chuyển UID đó về 10001. Process có thể tiếp tục sử dụng quyền đã được cấp, bao gồm quyền file/operation mà UID hoặc capability hiện tại cho phép.

Ngược lại, chạy non-root mà **không bật NNP** không tự chặn khả năng process gọi một helper setuid hợp lệ để tăng EUID trong ngữ cảnh được phép.

Hai cơ chế giải quyết hai câu hỏi khác nhau:

- **Non-root:** process ban đầu chạy bằng danh tính nào?
- **NNP:** lần thực thi chương trình mới có thể mang lại đặc quyền mới không?

Chúng bổ sung cho nhau.

### 5.3. Vì sao NNP không thay seccomp?

NNP tập trung vào **khả năng tăng đặc quyền qua `execve()`**. Seccomp kiểm soát **system calls** mà process được phép thực hiện, theo profile.

Một process có NNP vẫn có thể gọi nhiều syscall nếu seccomp/policy cho phép. Một process có seccomp nhưng chưa bật NNP cũng có thể bị ảnh hưởng bởi các đường chuyển đặc quyền không được ngăn phù hợp.

Cần đánh giá độc lập: **NNP đã bật chưa? Seccomp ở chế độ nào? Profile nào có hiệu lực? Những syscall đặc biệt nào còn được dùng?**

### 5.4. Vì sao NNP không phải công cụ bảo vệ secrets?

Nếu một process có quyền đọc file secret hoặc environment chứa credential, NNP không xóa quyền đọc đó. Kẻ tấn công chiếm quyền process có thể vẫn sử dụng secret theo phạm vi quyền.

Vì vậy, dùng secret manager, chỉ mount những secret cần thiết, hạn chế quyền truy cập, tránh đưa secret vào image hoặc command line, và thiết kế rotation/audit là những biện pháp độc lập.

## 6. Cơ chế kernel và API: `PR_SET_NO_NEW_PRIVS`

### 6.1. Giao diện `prctl`

Linux cung cấp các thao tác:

- `prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)`: bật NNP.
- `prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0)`: đọc trạng thái NNP của task hiện tại, giá trị thành công thường là 0 hoặc 1.

Ví dụ C tối giản, phục vụ **lab không đặc quyền**:

```c
#define _GNU_SOURCE
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/wait.h>
#include <unistd.h>

static void show_status(const char *phase) {
    int nnp = prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0);
    if (nnp == -1) {
        perror("PR_GET_NO_NEW_PRIVS");
        exit(EXIT_FAILURE);
    }
    printf("%s: no_new_privs=%d\n", phase, nnp);
    fflush(stdout);
}

int main(void) {
    show_status("before");

    if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) == -1) {
        perror("PR_SET_NO_NEW_PRIVS");
        return EXIT_FAILURE;
    }
    show_status("after set");

    pid_t child = fork();
    if (child == -1) {
        perror("fork");
        return EXIT_FAILURE;
    }
    if (child == 0) {
        execl("/bin/sh", "sh", "-c",
              "grep '^NoNewPrivs:' /proc/self/status",
              (char *)NULL);
        perror("execl");
        _exit(127);
    }

    int status = 0;
    if (waitpid(child, &status, 0) == -1) {
        perror("waitpid");
        return EXIT_FAILURE;
    }
    if (!WIFEXITED(status) || WEXITSTATUS(status) != 0) {
        fprintf(stderr, "child failed\n");
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}
```

Gợi ý biên dịch **trên máy Linux lab có gcc và procfs**:

```bash
gcc -Wall -Wextra -O2 -o nnp-demo nnp-demo.c
./nnp-demo
```

Đầu ra tham khảo:

```text
before: no_new_privs=0
after set: no_new_privs=1
NoNewPrivs:	1
```

Nếu launcher đã bật NNP trước khi chạy chương trình, dòng `before` có thể là `1`. Điều đó phù hợp với tính kế thừa. Chương trình tạo child bằng `fork()`, child chạy shell/grep bằng `execve()` gián tiếp, và **vẫn quan sát `NoNewPrivs: 1`**.

**Giới hạn của phép thử:** nó chứng minh cờ tồn tại, được bật và được kế thừa. Nó **không chứng minh** mọi đặc quyền của hệ thống đã bị thu hồi và không kiểm thử đường setuid thực tế.

### 6.2. Vì sao NNP là thuộc tính một chiều?

Mục đích bảo mật sẽ mất ý nghĩa nếu một process sau khi nhận cờ có thể làm:

1. Bật NNP để vượt qua một policy yêu cầu NNP.
2. Tắt NNP.
3. Thực thi một helper setuid hoặc binary có file capability để nhận quyền mới.

Kernel không cho phép chuỗi tắt cờ thông thường này. Khi dùng NNP làm điều kiện cho các sandbox policy, sự bảo đảm một chiều giúp giảm lỗ hổng trong thiết kế launcher.

### 6.3. Thận trọng trong ứng dụng đa luồng

Trong process có nhiều thread, đừng suy diễn “một thread bật NNP là mọi thread đã bật”. Khi thực thi chương trình phức tạp hoặc tạo child theo nhiều luồng, cần xem:

- Thread nào thực sự gọi `prctl()`?
- Thread nào gọi `fork()`/`clone()`/`execve()`?
- Runtime/language framework có tạo worker thread trước khi sandbox được áp không?
- Có cần cơ chế đồng bộ policy cho toàn bộ nhóm thread hay đặt NNP **từ launcher trước khi ứng dụng tạo thread** không?

Trong container production, lựa chọn thường dễ kiểm soát hơn là **đặt NNP ở mức cấu hình runtime trước khi process ứng dụng chạy**, thay vì yêu cầu mỗi đoạn code tự nhớ bật cờ.

## 7. Mối quan hệ với seccomp: vì sao NNP thường xuất hiện cùng nhau?

### 7.1. Seccomp là gì?

Seccomp (secure computing mode) cho phép hạn chế những system calls mà process có thể gọi. Ở chế độ filter, BPF filter quyết định xử lý mỗi syscall theo các hành động hỗ trợ, chẳng hạn cho phép, trả lỗi hoặc chặn/ghi log tùy cấu hình và khả năng kernel.

Một syscall bị cho phép bởi seccomp **vẫn có thể bị chặn** bởi UID/capabilities/LSM. Một syscall bị chặn bởi seccomp thì quyền filesystem rộng cũng không làm nó tự được thực thi.

### 7.2. Vì sao kernel kiểm tra NNP khi cài seccomp filter?

Theo mô hình seccomp trên Linux, để cài filter bằng cơ chế không đặc quyền, task thường phải có **NNP đã bật**; nếu không thì cần quyền `CAP_SYS_ADMIN` phù hợp trong user namespace liên quan.

Ý tưởng bảo mật: tránh một process không đặc quyền cài seccomp filter theo cách có thể làm thay đổi hành vi của chương trình setuid được thực thi về sau, tạo ra kết quả không an toàn. NNP cam kết rằng process con sau đó không nhận thêm đặc quyền nhờ exec.

Điều này không đồng nghĩa NNP **tự cài seccomp**:

```text
NNP = 1                    → chặn tăng đặc quyền qua execve
Seccomp filter = có hiệu lực → lọc các syscall theo profile
```

Có thể bật NNP mà chưa có seccomp filter tùy runtime; cũng có trường hợp seccomp được cài bởi process đủ quyền khi không dựa vào NNP.

### 7.3. Trong Docker và Kubernetes

Docker có thể áp profile seccomp mặc định của engine, trong khi NNP được điều khiển bởi tùy chọn `no-new-privileges`. Kubernetes cho phép định nghĩa seccomp ở Pod/container và điều khiển NNP gián tiếp bằng `allowPrivilegeEscalation` cho Linux.

Đừng suy đoán chỉ từ một manifest:

- `allowPrivilegeEscalation: false` không cho biết chính xác profile seccomp đang áp.
- `seccompProfile: RuntimeDefault` không tự chứng minh NNP bằng `1`.
- Việc runtime đã báo “seccomp enabled” không nói gì về quyền đọc secrets hoặc RBAC.

Nên **kiểm tra cả hai trạng thái** trong `/proc/self/status` và ghi nhận cấu hình profile từ runtime.

## 8. NNP và các lớp kiểm soát quyền khác

### 8.1. Ma trận phân công trách nhiệm

| Cơ chế | Câu hỏi nó giải quyết | Ví dụ |
|---|---|---|
| **NNP** | Có thể nhận đặc quyền **mới qua execve** không? | `allowPrivilegeEscalation: false` |
| **Non-root** | Process khởi chạy bằng UID/GID nào? | `runAsUser: 10001` |
| **Capability drop** | Process được phép giữ những năng lực kernel nào? | `drop: ["ALL"]` |
| **Seccomp** | Syscall nào được phép gọi? | `RuntimeDefault` |
| **AppArmor/SELinux** | Process được truy cập tài nguyên/hành động nào theo MAC? | Host security profile |
| **User namespace** | UID/GID trong container ánh xạ thế nào tới host? | Userns-remap/rootless |
| **Read-only rootfs** | Phần root filesystem có ghi được không? | `readOnlyRootFilesystem: true` |
| **Cgroups/resource limits** | Process sử dụng CPU/RAM/PID đến mức nào? | `--pids-limit 64` |
| **NetworkPolicy** | Workload có thể liên lạc tới đâu? | Ingress/egress rules |
| **ServiceAccount/RBAC** | Danh tính workload gọi Kubernetes API có quyền gì? | Role theo namespace |
| **Image provenance/scan** | Artifact có nguồn gốc và thành phần gì? | Digest, SBOM, CVE scan, signature |
| **Runtime monitoring** | Có hành vi nào vượt baseline? | Process/network/syscall telemetry |

### 8.2. NNP và user namespaces/rootless

User namespace thay đổi ánh xạ UID/GID và phạm vi một số capabilities. Rootless engine giảm đặc quyền daemon/process đối với host. NNP lại giới hạn một **kiểu chuyển đổi đặc quyền qua execve**.

Không có cơ chế nào trong ba cơ chế tự tạo một **guest kernel riêng**. Những workload có độ tin cậy thấp có thể cần sandbox/VM bổ sung tùy threat model.

### 8.3. Không được hiểu “NNP = không bao giờ có thể nâng quyền”

NNP đặt ra cam kết cho đường **execve**. Nếu một process **đã giữ quyền** để thực hiện hành động nào đó, NNP không thu hồi quyền đó. Các đường lỗi khác như:

- sử dụng sai credential hoặc token đã được cấp;
- lỗ hổng kernel hoặc runtime;
- host mount/socket chứa quyền cao;
- lỗi phân quyền ứng dụng hoặc Kubernetes API;
- thao tác đặc quyền bằng quyền process đang có;

...vẫn có thể tạo hậu quả nghiêm trọng. Trong threat modeling, nên diễn đạt: **“NNP loại bỏ một số đường nhận quyền mới qua execve”** thay vì **“NNP chặn mọi privilege escalation”**.

## 9. Cấu hình NNP trong Docker

### 9.1. Tùy chọn `--security-opt`

Với Docker Engine trên Linux hỗ trợ tính năng này:

```bash
docker run --rm \
  --security-opt no-new-privileges:true \
  busybox:1.36 sh -c "grep '^NoNewPrivs:' /proc/self/status"
```

Kết quả mong đợi trong môi trường hỗ trợ:

```text
NoNewPrivs:	1
```

Một số ví dụ tài liệu cũng sử dụng cách ghi `--security-opt no-new-privileges`. Khi cần tự động hóa, hãy thống nhất cú pháp theo phiên bản engine và xác minh trạng thái thực.

### 9.2. Tạo container ít đặc quyền hơn

```bash
docker run --rm \
  --name nnp-lab \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --network none \
  --pids-limit 64 \
  --memory 128m \
  busybox:1.36 \
  sh -c 'id; grep -E "^(NoNewPrivs|CapEff|Seccomp):" /proc/self/status'
```

Các dòng cấu hình xử lý **những vấn đề khác nhau**:

- `--user`: giảm danh tính mặc định.
- `--cap-drop ALL`: giảm tập capabilities mà runtime cấp.
- `--security-opt no-new-privileges:true`: chặn tăng đặc quyền qua execve.
- `--read-only`: giảm khả năng ghi root filesystem.
- `--network none`: loại bỏ network interfaces thông thường ngoài loopback trong lab.
- `--pids-limit` và `--memory`: đặt giới hạn một số tài nguyên.

**Không hứa** một container như vậy “không thể escape”. Kernel vẫn chung; image, runtime, mounts, token và host config cần được quản lý riêng.

### 9.3. Dockerfile có thể đặt NNP không?

Không nên coi Dockerfile là nơi quyết định cuối cùng của NNP. Dockerfile có thể đặt **`USER`**, định nghĩa entrypoint và tổ chức filesystem, nhưng NNP là thuộc tính được áp vào **process khi runtime khởi chạy**.

Vì thế:

1. Dockerfile nên dùng user không đặc quyền và ít package/secret.
2. Deployment/Docker run/Compose/orchestrator phải đặt runtime security settings.
3. CI có thể kiểm tra cấu hình triển khai ngoài việc quét image.

NNP **không nằm trong SBOM** theo nghĩa liệt kê dependencies, và scan một image chưa thể cho biết Pod thực tế đã bật NNP chưa.

### 9.4. Đọc lại Docker configuration

Nếu cần đọc một container còn chạy, có thể dùng:

```bash
docker inspect <container-name-or-id> \
  --format '{{json .HostConfig.SecurityOpt}}'

docker inspect <container-name-or-id> \
  --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}}'
```

Thay placeholder bằng tên/ID thực. `HostConfig.SecurityOpt` phản ánh cấu hình engine; **trạng thái trong `/proc`** cung cấp thêm bằng chứng NNP đã áp cho process đang quan sát.

Lưu ý Docker Desktop/WSL2: kernel/process status thuộc môi trường Linux nơi Docker engine chạy, không phải process Windows host.

## 10. Kubernetes: `allowPrivilegeEscalation: false`

### 10.1. Field nằm ở đâu?

Với workload Linux, Kubernetes có trường **`allowPrivilegeEscalation`** trong **container-level `securityContext`**. Giá trị `false` điều khiển cơ chế **`no_new_privs`** để hạn chế nâng quyền qua thực thi file.

Ví dụ Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: nnp-demo
  namespace: lab
  labels:
    app: nnp-demo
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
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          id
          grep -E '^(NoNewPrivs|CapEff|Seccomp):' /proc/self/status
          sleep 300
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

**Ý nghĩa:** có hai `securityContext` ở hai vị trí khác nhau:

- `spec.securityContext`: thiết lập chung ở cấp Pod, ví dụ UID/GID và seccomp.
- `spec.containers[].securityContext`: cấu hình cấp **container**; trong ví dụ, `allowPrivilegeEscalation: false` đặt tại đây.

Trong Pod có nhiều container, **xem từng container và init container**; không mặc định một field trên container A tự áp cho container B.

### 10.2. Những ngoại lệ quan trọng

Kubernetes mô tả `allowPrivilegeEscalation` là **luôn đúng (true)** trong các trường hợp container:

- chạy **privileged**;
- có `CAP_SYS_ADMIN`.

Vì vậy, một review cần phát hiện cấu hình mâu thuẫn, ví dụ vừa yêu cầu `allowPrivilegeEscalation: false` vừa cấp `privileged: true`. Không được cho rằng việc viết một dòng `false` trong YAML tự khắc phục mọi đặc quyền thực tế.

Trường này chủ yếu có ý nghĩa với **Linux containers**. Không áp dụng máy móc vào Windows containers hoặc runtime có mô hình quyền khác.

### 10.3. Nếu không khai báo thì sao?

Không nên suy luận rằng “không đặt `allowPrivilegeEscalation` tức đã bị chặn”. Trong API Kubernetes, trường có thể bị bỏ trống/để default, và giá trị hiệu lực phụ thuộc runtime/admission cùng các điều kiện liên quan.

Thực hành tốt với ứng dụng Linux thông thường: **khai báo tường minh `allowPrivilegeEscalation: false`**, kiểm tra admission và xác minh `NoNewPrivs: 1` trong process thực sự chạy.

### 10.4. Pod Security Standards

Kubernetes **Pod Security Standards (PSS)** định nghĩa các cấp như **Privileged, Baseline, Restricted**. Mức **Restricted** có các yêu cầu về hạn chế privilege escalation đối với Linux containers, cùng các yêu cầu khác như seccomp, capabilities và non-root theo phiên bản chính sách áp dụng.

**Không nhầm ba khái niệm:**

1. **Policy chuẩn (PSS):** bộ tiêu chí tham chiếu.
2. **Pod Security Admission / admission policy:** cơ chế có thể **enforce, audit, warn**.
3. **Trạng thái process thật:** NNP và quyền hiệu lực trên node/runtime.

Một namespace mang label audit/warn có thể báo vi phạm mà **chưa chặn** Pod. Cần đọc labels, mode, exemptions, phiên bản policy và thử nghiệm trong cluster lab trước khi khẳng định chính sách đã được enforce.

## 11. NNP trong môi trường khác: systemd, launcher và CI

### 11.1. Systemd `NoNewPrivileges=yes`

Với service do systemd quản lý trên Linux, một unit có thể khai báo:

```ini
[Service]
User=app
NoNewPrivileges=yes
```

Đây là **đoạn minh họa một phần service unit**, không phải unit file triển khai đầy đủ. Systemd sẽ cấu hình trạng thái phù hợp để service và các child process không nhận thêm đặc quyền qua exec theo ngữ nghĩa NNP.

Cần hiểu:

- `User=app` đặt danh tính service.
- `NoNewPrivileges=yes` kiểm soát chuyển đặc quyền qua exec.
- Systemd còn có các biện pháp như `CapabilityBoundingSet=`, `AmbientCapabilities=`, `ProtectSystem=`, `PrivateTmp=`, `RestrictAddressFamilies=` và `SystemCallFilter=`.

Các field này phục vụ mục đích khác nhau. Không sửa unit production trong bài lab; chỉ dùng để nhận diện cơ chế tương tự khi ứng dụng chạy ngoài container.

### 11.2. Launcher và quy trình build/CI

Một số CI runner hoặc job thực thi script của bên thứ ba cần được đặt trong sandbox. NNP có thể làm giảm đường lợi dụng helper đặc quyền; nhưng job vẫn có thể được cấp:

- credential push image hoặc registry token;
- quyền tương tác Docker/container runtime socket;
- volume chứa source code/secrets;
- network egress tới hệ thống nội bộ.

Vì thế NNP **không đủ** để biến runner đa thuê thành an toàn khi mã đầu vào không tin cậy. Cần tách runner/node, giảm quyền API, bảo vệ secrets và cân nhắc isolation mạnh hơn.

### 11.3. Phân biệt quyền build và quyền runtime

Một Dockerfile có thể cần root để cài package **trong build stage**. Điều này không bắt buộc process ứng dụng ở runtime phải chạy root hoặc được phép tăng quyền.

Tách hai giai đoạn:

- **Build:** chạy công cụ tạo artifact trong môi trường CI có kiểm soát, kiểm tra source/dependency và build secrets.
- **Runtime:** image sau build được chạy với user/capabilities/NNP/LSM/namespace/policy cần thiết.

Multi-stage build giảm công cụ build trong image runtime; NNP giảm một đường tăng quyền của process runtime. Hai biện pháp tương hỗ nhưng không thay thế nhau.

## 12. Tình huống bảo mật: nâng quyền qua chương trình đặc biệt

### 12.1. Kịch bản A — Web process bị RCE và có helper setuid trong image

**Bối cảnh giả định:**

- `orders-api` chạy UID 10001, không cần root.
- Image chứa một executable setuid có thể cấp quyền cao hơn khi chạy đúng điều kiện.
- Attacker có thể thực thi lệnh theo quyền process `orders-api` vì một lỗi ứng dụng.

**Nếu NNP chưa bật:** cơ chế setuid có thể cho một đường chuyển EUID khi `execve()`, tùy mount flags, quyền kernel và chương trình.

**Nếu NNP bật:** lần `execve()` không được nhận thêm quyền nhờ setuid. Tuy nhiên, attacker **vẫn có thể** sử dụng quyền ứng dụng hiện có để đọc dữ liệu được cho phép hoặc gọi API/egress.

**Điểm chặn phối hợp:** vá RCE, loại bỏ helper không cần khỏi image, non-root, drop capabilities, NNP, seccomp/LSM, secrets tối thiểu, network egress và quan sát runtime.

### 12.2. Kịch bản B — Container chạy root nhưng có NNP

**Bối cảnh:** ứng dụng được triển khai mặc định UID 0, cấu hình `allowPrivilegeEscalation: false`.

Kết luận phù hợp: **cờ NNP có thể đang có hiệu lực nhưng ứng dụng đã có quyền cao**. NNP không tự hạ UID từ 0 xuống non-root và không thu hồi capabilities.

**Cách xử lý:** chuyển sang user không đặc quyền khi có thể, quản lý ownership thư mục ghi, drop capabilities, tránh privileged và mounts rộng, sau đó giữ NNP như lớp bổ sung.

### 12.3. Kịch bản C — Sidecar cần chương trình helper có file capabilities

**Bối cảnh:** một sidecar giám sát hợp lệ sử dụng helper cần một capability khi chạy. Bật NNP khiến helper không còn nhận capability theo cách ứng dụng trước đây trông đợi.

**Không nên làm:** tắt toàn bộ hardening hoặc chuyển Pod thành privileged ngay.

**Quy trình hợp lý:**

1. Xác định chức năng helper và capability cần thiết.
2. Đọc log/exit status để chứng minh nguyên nhân.
3. Tìm phương án không cần helper đặc quyền, API thấp quyền hơn hoặc node agent được quản lý.
4. Nếu bắt buộc, thiết kế quyền tối thiểu, cô lập workload, policy exception, owner và giám sát.
5. Kiểm chứng trên môi trường lab trước khi điều chỉnh production.

**Bài học:** thất bại do NNP có thể là một tín hiệu **thiết kế ứng dụng đang phụ thuộc vào chuyển đặc quyền**; cần đánh giá nhu cầu thật.

### 12.4. Kịch bản D — Attacker dùng ServiceAccount token thay vì helper setuid

NNP có thể được bật đúng, nhưng Pod vẫn được mount token có quyền đọc Secret hoặc tạo resource khác. Khi ứng dụng bị xâm nhập, attacker gọi Kubernetes API theo quyền token; hành vi này **không cần chuyển EUID qua execve**.

Biện pháp phù hợp là RBAC least privilege, quản lý ServiceAccount token, `automountServiceAccountToken: false` khi không cần, admission, egress controls và Kubernetes audit logs.

Đây là lý do threat modeling phải ghi chính xác **“nâng quyền ở lớp nào?”**: quyền Linux process, quyền host runtime hay quyền Kubernetes API có thể là ba hệ thống khác nhau.

### 12.5. Kịch bản E — Nghi ngờ lỗi kernel/runtime

Nếu có CVE ở kernel node hoặc container runtime, NNP có thể giảm một số điều kiện hậu khai thác nếu đường khai thác phụ thuộc vào exec nhận quyền mới. Nhưng một lỗi kernel/runtime có thể có cơ chế hoàn toàn khác.

Phải đối chiếu:

- Version/patch/backport của kernel và runtime trên **node thực**.
- Quyền gọi syscall, capabilities, seccomp, namespace và mount liên quan.
- Cách một attacker có được foothold.
- Tác động được chứng minh, logs và điều kiện exploitability.

Không nên viết “NNP đã chặn CVE X” nếu chưa có bằng chứng kỹ thuật cho CVE X và cấu hình triển khai.

## 13. Rủi ro vận hành và tương thích cần kiểm thử

### 13.1. Những chương trình có thể bị ảnh hưởng

Một số loại chương trình thường cần xem xét:

| Loại chương trình | Vì sao có thể ảnh hưởng? | Gợi ý kiểm thử |
|---|---|---|
| Helper setuid/setgid | Trông đợi EUID/EGID mới khi exec | Chạy chức năng hợp lệ trên lab với NNP và quan sát lỗi |
| Binary có file capabilities | Trông đợi capability bổ sung khi exec | Kiểm tra dependency và file capability; xem quyền cần thiết |
| Launcher đổi security domain | Trông đợi transition làm nới quyền theo LSM | Đọc audit/AppArmor/SELinux logs |
| Công cụ quản trị user/quyền | Thường thiết kế để thực hiện thao tác đặc quyền | Tách khỏi ứng dụng runtime; tránh dùng trong container nghiệp vụ |
| Ứng dụng cũ gọi helper | Phụ thuộc quyền ẩn trong helper | Thay kiến trúc, cấp đúng capability nếu thật sự cần |

Ví dụ, không nên dùng lệnh `sudo` thất bại bên trong container để kết luận Docker hoặc Kubernetes có lỗi. Nếu NNP đã bật, việc không nhận thêm quyền qua cơ chế được bảo vệ là hành vi **mong muốn**.

### 13.2. Các yếu tố gây nhầm khi chẩn đoán

- Container đã chạy dưới UID root và NNP `1`: **không mâu thuẫn**; NNP không giảm UID.
- Process non-root có `NoNewPrivs: 0`: quyền thấp ban đầu **không chứng minh** NNP đã bật.
- Seccomp đang ở chế độ filter: **không mặc định** NNP = 1.
- Một process con dùng `execve()` vẫn có NNP `1`: đây là **kế thừa dự kiến**.
- Lệnh đọc `/proc/self/status` từ một shell khác: đó là trạng thái **process của lệnh**, không phải mọi task trong container.
- Docker Desktop hiển thị PID/kernel khác Windows host: engine Linux nằm trong VM/WSL.
- Pod manifest có `allowPrivilegeEscalation: false` nhưng privileged hoặc cấp `CAP_SYS_ADMIN`: cần xem ngoại lệ và quyền hiệu lực, không chỉ một field.
- Process có capability trước khi bật NNP: NNP **không tự drop** quyền đó.

### 13.3. Thứ tự triển khai giảm rủi ro gián đoạn

1. Kiểm kê ứng dụng, helper binaries, file capabilities và các quyền runtime đang cấp.
2. Xác định nhu cầu thực sự cần tăng quyền khi khởi chạy chương trình con.
3. Tạo môi trường thử nghiệm giống production về kernel/runtime/LSM/image.
4. Bật non-root và capability tối thiểu, cấu hình NNP và seccomp phù hợp.
5. Chạy smoke test, integration test và quan sát audit logs/permission errors.
6. Rollout từng nhóm, theo dõi hành vi, readiness, latency và khả năng rollback.
7. Xác minh NNP và quyền process thực tế sau deploy; ghi lại exception nếu có.

NNP là một **điều kiện runtime**: cần đưa nó vào checklist deployment/policy, tránh chỉ phụ thuộc hướng dẫn thủ công.

## 14. Bài thực hành 1 — Quan sát NNP trên Docker

### 14.1. Điều kiện và giới hạn an toàn

Yêu cầu máy Linux/WSL2/Docker Desktop có Linux container engine. Dùng image BusyBox công khai trên **máy lab**; không cần host root đặc biệt, không cấp `--privileged`, không gắn host socket hoặc secret.

Kiểm tra môi trường:

```bash
docker version
docker info
```

Nếu Docker không kết nối daemon, xử lý theo quyền hợp lệ và cấu hình Docker context; **không sửa socket thành world-writable**.

### 14.2. Quan sát cấu hình mặc định

```bash
docker run --rm busybox:1.36 \
  sh -c 'id; grep -E "^(NoNewPrivs|CapEff|Seccomp):" /proc/self/status'
```

Kết quả thực tế phụ thuộc Docker Engine, runtime và policy của môi trường. Có thể thấy `NoNewPrivs: 0` trong một số cấu hình mặc định; **không coi giá trị 0 là kết quả bắt buộc** vì một launcher/policy có thể đã bật NNP.

Ghi lại:

- UID/GID.
- `NoNewPrivs`.
- `CapEff`.
- `Seccomp`.

### 14.3. Chạy với NNP bật rõ ràng

```bash
docker run --rm \
  --user 10001:10001 \
  --security-opt no-new-privileges:true \
  --cap-drop ALL \
  busybox:1.36 \
  sh -c 'id; grep -E "^(NoNewPrivs|CapEff|Seccomp):" /proc/self/status'
```

**Dự kiến:** `NoNewPrivs: 1`. `CapEff` thường bằng 0 trong cấu hình này. Seccomp có thể ở chế độ filter do mặc định của engine; không sử dụng giá trị đó thay cho việc kiểm tra NNP.

### 14.4. Câu hỏi suy luận

1. Cùng process UID 10001, việc thay `NoNewPrivs` từ 0 sang 1 giúp giảm đường rủi ro nào?
2. Vì sao `--cap-drop ALL` là lớp khác với NNP?
3. Nếu process có token API với quyền cao, NNP có làm token hết hiệu lực không?
4. Nếu `CapEff` đã bằng 0, còn cần NNP không? Trả lời theo khả năng nhận quyền **mới qua exec**.

**Tiêu chí đạt:** ghi được đầu ra thật của hai lệnh, giải thích đúng các cơ chế và giới hạn của kết quả quan sát.

## 15. Bài thực hành 2 — Chứng minh NNP kế thừa qua fork và exec

Sử dụng chương trình C ở mục 6.1 trên Linux lab. Bài tập **không yêu cầu tạo file setuid, thay quyền root hoặc thử khai thác**.

### 15.1. Các bước

1. Lưu mã C thành `nnp-demo.c` trong thư mục lab riêng của người học.
2. Biên dịch với `gcc -Wall -Wextra -O2 -o nnp-demo nnp-demo.c`.
3. Chạy `./nnp-demo`.
4. So sánh `before`, `after set` và dòng được đọc bởi process con.
5. Nếu launcher đã bật NNP, ghi nhận `before=1` và giải thích vì sao không có chuyển 0 → 1.

### 15.2. Kết luận mong đợi

- Process có thể **bật** NNP.
- Sau khi bật, process tiếp tục hoạt động bình thường.
- Process con sau `fork()` và chương trình mới sau `execve()` **không tự mất** NNP.
- Không có bước nào tự cấp/tước capability hoặc thay quyền file của máy lab.

### 15.3. Câu hỏi mở rộng

Vì sao kernel cần NNP giữ qua `execve()`? Hãy mô tả vấn đề sẽ xảy ra nếu một process có thể tắt NNP ngay trước khi chạy executable setuid.

## 16. Bài thực hành 3 — Kiểm chứng cấu hình Kubernetes

### 16.1. Chuẩn bị

Yêu cầu Kubernetes **cluster lab** và namespace `lab` đã được tạo hợp lệ. Lưu manifest `nnp-demo` ở mục 10.1 thành `nnp-demo.yaml` trong workspace lab của người học.

```bash
kubectl apply -f nnp-demo.yaml
kubectl get pod nnp-demo -n lab -o wide
kubectl describe pod nnp-demo -n lab
```

Nếu admission từ chối, ghi lại lỗi và nguyên nhân; không bỏ cơ chế enforce hoặc đổi Pod thành privileged để ép ví dụ chạy.

### 16.2. Đọc cấu hình được admit

```bash
kubectl get pod nnp-demo -n lab \
  -o jsonpath='{.spec.containers[0].securityContext.allowPrivilegeEscalation}'

kubectl get pod nnp-demo -n lab -o yaml
```

Lệnh đầu tiên dự kiến trả `false`. Lệnh thứ hai dùng để kiểm tra toàn bộ thông tin container security context, service account, image và seccomp.

### 16.3. Đối chiếu runtime

Manifest đặt `command` in `NoNewPrivs`, `CapEff` và `Seccomp` ngay khi container khởi chạy, vì vậy có thể xem:

```bash
kubectl logs nnp-demo -n lab -c app
```

**Dự kiến:** `NoNewPrivs: 1` khi runtime áp cấu hình cho Linux process, trong khi `CapEff` thấp do drop ALL. Chỉ có logs không đủ để chứng minh không còn rủi ro khác; kết hợp Pod spec, image digest, node/runtime và policy.

Nếu container không chạy, xem Pod events, admission, image pull và resource errors. Không tự suy ra NNP gây lỗi.

### 16.4. Dọn dẹp

```bash
kubectl delete pod nnp-demo -n lab
```

**Tiêu chí đạt:** chứng minh đường đi **manifest → admission → trạng thái process**, nêu một giới hạn của phép kiểm chứng.

## 17. Bài thực hành 4 — Review một cấu hình có xung đột

Đoạn YAML dưới đây **chỉ để phân tích trên giấy**, không triển khai:

```yaml
# ANTI-PATTERN: không áp dụng lên cluster
apiVersion: v1
kind: Pod
metadata:
  name: contradictory-example
spec:
  containers:
    - name: app
      image: registry.example.invalid/app:latest
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          add: ["SYS_ADMIN"]
```

### 17.1. Câu hỏi

1. Vì sao `allowPrivilegeEscalation: false` không thể được xem như bằng chứng thực tế rằng process không có đặc quyền?
2. Hai cấu hình nào đang làm yếu ranh giới Linux?
3. Nếu muốn bảo vệ ứng dụng nghiệp vụ, nên sửa những gì?
4. Ngoài privilege settings, cần kiểm tra những lớp nào của chuỗi cung ứng và runtime?

### 17.2. Đáp án gợi ý

- `privileged: true` và `CAP_SYS_ADMIN` cho phép/đòi hỏi quyền rất cao, thuộc nhóm ngoại lệ Kubernetes có `allowPrivilegeEscalation` luôn được xem là true; cấu hình mẫu mâu thuẫn về mục tiêu.
- Với ứng dụng nghiệp vụ không cần quyền host, nên loại bỏ `privileged` và capability đặc biệt, chạy non-root, drop ALL, đặt NNP false qua field phù hợp (`allowPrivilegeEscalation: false`), seccomp RuntimeDefault, giới hạn mounts và resources.
- Kiểm tra image provenance/digest, SBOM/scan, registry permissions, Secret và ServiceAccount RBAC, network egress, logs và Pod Security Admission.
- Review ranh giới **thực tế** thay vì chỉ tìm kiếm chuỗi `false` trong YAML.

### 17.3. Bảng thay đổi mong muốn

| Cấu hình mẫu | Rủi ro | Hướng điều chỉnh |
|---|---|---|
| `privileged: true` | Nới lỏng nhiều hạn chế kernel/thiết bị | Bỏ cho ứng dụng không cần; exception riêng cho agent hệ thống |
| `CAP_SYS_ADMIN` | Cấp năng lực kernel rất rộng | Không cấp; xem capability cụ thể nhỏ hơn nếu thực sự cần |
| `allowPrivilegeEscalation: false` trong cấu hình đặc quyền | Không chứng minh NNP có hiệu lực | Xóa nguồn đặc quyền mâu thuẫn, kiểm tra trạng thái runtime |
| Tag `latest` | Artifact đích có thể thay đổi | Kiểm soát digest, provenance và quy trình cập nhật |
| Thiếu các lớp bảo vệ khác | Rủi ro qua dữ liệu, network/API và runtime | Non-root, drop ALL, seccomp, admission, RBAC, egress, telemetry |

## 18. Kiểm soát NNP trong pipeline và chính sách triển khai

### 18.1. Những gì CI có thể kiểm tra

Với ứng dụng Linux không cần đặc quyền:

- Docker/Helm/Kustomize/Pod YAML có khai báo **`allowPrivilegeEscalation: false`** ở từng container liên quan không?
- Có `privileged: true`, `CAP_SYS_ADMIN` hoặc host mounts không?
- Có `runAsNonRoot` và UID phù hợp với image không?
- Có `capabilities.drop: ["ALL"]` và seccomp profile hợp lệ không?
- Có lý do được duyệt nếu một workload không đáp ứng policy?
- Có integration/smoke test với NNP ở runtime không?

Một kiểm tra tĩnh có thể phát hiện **field sai/thiếu**, nhưng **không chứng minh trạng thái kernel**. Hãy bổ sung kiểm chứng ở cluster lab và quan sát runtime.

### 18.2. Liên hệ build, registry và SBOM

Vòng đời phòng thủ:

```mermaid
flowchart LR
    SRC["Source và dependency"] --> BUILD["Build image"]
    BUILD --> SCAN["Scan / SBOM / provenance"]
    SCAN --> REG["Registry và image digest"]
    REG --> ADMIT["Admission policy"]
    ADMIT --> RUN["Container runtime: user, caps, NNP, seccomp"]
    RUN --> DET["Monitoring và incident response"]
    ADMIT -. "Kiểm tra manifest / policy" .-> RUN
```

- **Image scan/SBOM:** cho biết thành phần và lỗ hổng được biết đến; không cung cấp trạng thái NNP của process sau triển khai.
- **Registry controls:** bảo vệ quyền push/pull, provenance và tính toàn vẹn artifact; không tự đặt NNP.
- **Admission:** có thể chặn Pod không đáp ứng yêu cầu securityContext; cần xác minh mode enforce.
- **Runtime:** nơi NNP và những chính sách process được áp dụng.
- **Monitoring:** phát hiện thực tế runtime, bất thường trong process/network và thay đổi cấu hình.

### 18.3. Policy exception

Một số agent hệ thống hoặc ứng dụng cũ có thể cần đặc quyền hoặc cơ chế exec đặc biệt. Exception phải có:

1. Lý do kỹ thuật, chức năng cần cấp quyền.
2. Owner và thời hạn rà soát.
3. Phạm vi hạn chế: namespace/node, image, service account, capability, mounts.
4. Biện pháp bù: sandbox mạnh hơn, node pool riêng, logging/audit, network restrictions.
5. Bằng chứng kiểm thử và phương án xóa exception khi có thiết kế tốt hơn.

Không bật `privileged` cho mọi workload chỉ vì một ứng dụng lỗi khi bật NNP.

## 19. Giám sát và ứng phó sự cố liên quan tăng quyền

### 19.1. Tín hiệu cần quan sát

| Tín hiệu | Nguồn dữ liệu | Điều nên kiểm chứng |
|---|---|---|
| Pod mới thiếu `allowPrivilegeEscalation: false` | Admission audit, manifest scan | Có thay đổi cấu hình hoặc exception không? |
| Container được chuyển sang privileged | K8s audit, deployment diff, runtime inspect | Ai thực hiện, vì sao, policy có chặn? |
| Process chạy UID 0 bất thường | Process/runtime telemetry | Có thay đổi `runAsUser` hay entrypoint không? |
| Helper setuid/file capability phát sinh hoạt động bất thường | Process tree, audit, file metadata | Đây là hoạt động hợp lệ hay sau khai thác? |
| Lỗi permission sau bật NNP | App logs, audit/LSM logs | Ứng dụng phụ thuộc vào chuyển quyền nào? |
| App sinh shell/process con ngoài baseline | Runtime monitoring, process events | Có dấu hiệu foothold/RCE không? |
| ServiceAccount gọi API bất thường | Kubernetes audit | Quyền API, token và resource nào đã được dùng? |
| Truy cập host socket/mount nhạy cảm | Node/runtime audit | Workload có quyền thực sự tới đâu? |

Một lỗi “permission denied” **không tự chứng minh** có tấn công; có thể là ứng dụng dựa vào helper đặc quyền mà NNP đang chặn đúng chức năng.

### 19.2. Chuỗi điều tra

```mermaid
flowchart TD
    A["Cảnh báo process / quyền bất thường"] --> B["Xác định Pod UID, container ID, node, image digest"]
    B --> C["Đối chiếu UID, capabilities, NNP, seccomp, mounts"]
    C --> D["Xem process tree, app logs, audit, network, RBAC"]
    D --> E{"Có dấu hiệu xâm nhập hay cấu hình sai?"}
    E -->|"Chưa đủ"| F["Thu thêm bằng chứng và đối chiếu baseline"]
    E -->|"Có / nghi ngờ mạnh"| G["Cô lập theo runbook và bảo toàn chứng cứ"]
    G --> H["Thu hồi credential, sửa root cause, redeploy"]
    H --> I["Kiểm tra NNP/policy hiệu lực và giám sát sau khôi phục"]
```

NNP là **một điểm quan sát** trong điều tra. Nếu nghi host/node bị chiếm quyền, cần quy trình mở rộng sang kernel/runtime và các Pod trên node, chứ không chỉ sửa field `allowPrivilegeEscalation` rồi tuyên bố hết sự cố.

### 19.3. Ghi nhận kết luận có căn cứ

Ví dụ cách viết báo cáo:

- **Quan sát:** “Pod `orders-api` có `allowPrivilegeEscalation: false`; process startup log ghi `NoNewPrivs: 1`.”
- **Giới hạn:** “Chưa xác minh trạng thái mọi thread và các process ngoại lệ; kiểm soát này không chặn đường lạm dụng ServiceAccount.”
- **Hành động:** “Tiếp tục kiểm tra quyền RBAC, host mounts, capability, image vulnerability và runtime telemetry.”

Một câu “Pod đã an toàn vì bật NNP” bỏ qua quá nhiều điều kiện và không phù hợp với threat modeling.

## 20. Những ngộ nhận thường gặp

| Ngộ nhận | Diễn giải chính xác |
|---|---|
| “`no_new_privs` nghĩa không còn quyền root.” | NNP không thay đổi UID hoặc tự thu hồi quyền hiện tại. |
| “NNP chặn mọi privilege escalation.” | NNP ngăn nhận thêm đặc quyền qua `execve()`; những đường khác vẫn tồn tại. |
| “NNP và seccomp là cùng một tính năng.” | NNP kiểm soát đặc quyền khi exec; seccomp lọc syscall. |
| “Có NNP thì không cần drop capabilities.” | Capability đang có vẫn có thể được dùng; nên drop theo nhu cầu tối thiểu. |
| “Non-root mặc định đã bật NNP.” | Danh tính process và cờ NNP là hai trạng thái độc lập. |
| “Có `allowPrivilegeEscalation: false` thì Pod privileged vẫn an toàn.” | Privileged và `CAP_SYS_ADMIN` là các trường hợp đặc biệt, phá mục tiêu giảm đặc quyền. |
| “NNP làm file setuid biến mất.” | File vẫn tồn tại; đường nhận thêm quyền qua exec bị hạn chế. |
| “NNP tước mọi file capability đang được dùng.” | NNP không tự xóa quyền process hiện hữu. |
| “NNP ngăn đọc Kubernetes Secret.” | Quyền đọc Secret thuộc filesystem, API permission và chính sách liên quan. |
| “Dockerfile đã non-root thì không cần runtime security context.” | Dockerfile không thay thế các chính sách process/mount/network khi triển khai. |
| “Scan image chứng minh NNP đang bật.” | Scan artifact không phản ánh toàn bộ runtime security state. |
| “Bật NNP luôn không làm lỗi ứng dụng.” | Helper setuid/file-capability và domain transitions hợp lệ có thể bị ảnh hưởng. |
| “Có `NoNewPrivs: 1` ở một process tức mọi process trong node giống nhau.” | Phải quan sát đúng process/thread và container/runtime cụ thể. |
| “Bật NNP là có thể bỏ qua kernel patch.” | Kernel/runtime CVE và những đường tấn công khác vẫn cần xử lý. |
| “NNP giúp che process khỏi container khác.” | Khả năng nhìn thấy process chủ yếu do PID namespace, `/proc` và permissions. |

## 21. Checklist tự đánh giá

Đánh dấu khi đã **giải thích được và có đầu ra kiểm chứng phù hợp**:

- [ ] Tôi phân biệt `fork()`, `execve()` và đường nhận thêm quyền qua executable.
- [ ] Tôi hiểu UID/EUID và các tập capability không đồng nghĩa NNP.
- [ ] Tôi diễn đạt chính xác mục tiêu của `no_new_privs`.
- [ ] Tôi biết NNP được kế thừa qua `fork()`, `clone()` và `execve()`.
- [ ] Tôi biết NNP đã bật không thể tự tắt theo đường thông thường.
- [ ] Tôi giải thích được tác động tới setuid, setgid và file capabilities.
- [ ] Tôi hiểu NNP không tự thu hồi capability hoặc danh tính root hiện hữu.
- [ ] Tôi phân biệt vai trò của NNP, non-root, capability drop, seccomp và LSM.
- [ ] Tôi đọc được `NoNewPrivs`, `CapEff` và `Seccomp` trong `/proc`.
- [ ] Tôi cấu hình được `--security-opt no-new-privileges:true` trong Docker lab.
- [ ] Tôi biết vị trí `allowPrivilegeEscalation: false` trong Kubernetes container securityContext.
- [ ] Tôi nhận diện được trường hợp privileged/CAP_SYS_ADMIN cần review đặc biệt.
- [ ] Tôi biết cách kiểm tra manifest, admission và runtime thay vì chỉ tin vào YAML.
- [ ] Tôi nêu được một tình huống ứng dụng hợp lệ có thể lỗi do NNP.
- [ ] Tôi hoàn thành ít nhất hai bài lab, ghi lại lệnh, kết quả và giải thích.
- [ ] Tôi liên hệ được NNP với hardening, bảo vệ secrets, registry, runtime monitoring và ứng phó sự cố.

### Câu hỏi ôn tập có đáp án ngắn

1. **NNP ngăn điều gì?** Ngăn `execve()` mang lại đặc quyền mới mà process không thể có nếu không qua lần exec đó.
2. **NNP có chuyển user root sang user thường không?** Không. Nó không tự đổi UID.
3. **Một process đã có capability mạnh có bị NNP thu hồi không?** Không tự động; cần điều khiển capabilities riêng.
4. **NNP có tự lọc syscall không?** Không. Việc đó là vai trò của seccomp/policy khác.
5. **Vì sao NNP có liên hệ với seccomp filter không đặc quyền?** Kernel thường yêu cầu NNP hoặc `CAP_SYS_ADMIN` phù hợp khi task cài seccomp filter, nhằm ngăn kết hợp nguy hiểm với đường exec có thể cấp quyền.
6. **Có thể tắt NNP sau khi đã bật không?** Không theo giao diện kernel thông thường cho task và chuỗi thực thi kế thừa.
7. **Cấu hình NNP cho Linux container trong Kubernetes ở đâu?** `securityContext.allowPrivilegeEscalation: false` tại cấp container.
8. **Nếu Pod có `privileged: true` và `allowPrivilegeEscalation: false` thì kết luận gì?** Cấu hình chứa đặc quyền cao/mâu thuẫn mục tiêu; Kubernetes coi privilege escalation là true với privileged hoặc `CAP_SYS_ADMIN`; phải đánh giá runtime và policy.
9. **Tại sao NNP không chặn token bị lộ?** API token là năng lực đã được cấp, không phải đặc quyền mới có được nhờ exec.
10. **Vì sao ứng dụng có thể lỗi sau khi bật NNP?** Nó có thể dựa vào helper setuid/setgid, file capabilities hoặc LSM domain transition.
11. **Có NNP thì còn cần vá image và kernel không?** Có. NNP là một lớp hardening runtime, không sửa CVE.
12. **Làm sao biết NNP thực sự có hiệu lực?** Kiểm tra cấu hình runtime và `NoNewPrivs: 1` của process có liên quan, đồng thời đánh giá exceptions.

## 22. Tài liệu tra cứu

Các nguồn dưới đây là tài liệu gốc để kiểm chứng ngữ nghĩa kernel và cấu hình thực tế. Đối chiếu với phiên bản Linux, Docker Engine, Kubernetes và runtime đang sử dụng:

- [Linux manual — PR_SET_NO_NEW_PRIVS(2const)](https://man7.org/linux/man-pages/man2/PR_SET_NO_NEW_PRIVS.2const.html): bật NNP và các quy tắc kế thừa.
- [Linux manual — PR_GET_NO_NEW_PRIVS(2const)](https://man7.org/linux/man-pages/man2/PR_GET_NO_NEW_PRIVS.2const.html): đọc trạng thái NNP.
- [Linux kernel documentation — No New Privileges](https://docs.kernel.org/userspace-api/no_new_privs.html): mục tiêu, giới hạn và tương tác với exec.
- [Linux manual — execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html): thay executable, setuid/file capabilities và điều kiện liên quan.
- [Linux manual — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): permitted/effective/inheritable/bounding/ambient sets.
- [Linux manual — seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html): điều kiện cài seccomp filters.
- [Docker CLI — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--security-opt` và runtime options.
- [Docker Engine — Security](https://docs.docker.com/engine/security/): mô hình quyền và các lớp cô lập.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `allowPrivilegeEscalation`, capabilities, seccomp và các field bảo mật.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): các mức Privileged, Baseline, Restricted.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/audit/warn và cơ chế policy.
- [systemd.exec — NoNewPrivileges](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#NoNewPrivileges=): tùy chọn tương ứng của systemd service.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): mô hình phòng thủ container xuyên vòng đời.

**Điểm chuyển tiếp:** `no_new_privs` giúp chặn một **lớp nâng quyền khi process thực thi chương trình mới**, nhưng quyết định mức thiệt hại khi container bị khai thác còn nằm ở user/capabilities đang có, các ranh giới namespace và kernel, mounts, secrets, network, Kubernetes RBAC và runtime. Khi thiết kế workload an toàn, hãy kiểm tra theo chuỗi **quyền ban đầu → đường chuyển quyền qua exec → quyền khác đã được cấp → chính sách runtime → bằng chứng quan sát → rủi ro còn lại**.
