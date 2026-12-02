# Chuyển yêu cầu cách ly sang process, container và quyền hệ điều hành

> **Module:** `JAVA_VERSION_JAVA24` · **Chương:** Security Manager bị vô hiệu hóa.
>
> **Mục tiêu:** chuyển các quy tắc cách ly từng dựa trên Java Security Manager sang ranh giới bảo mật có thể thực thi ở **tiến trình, container, máy ảo và hệ điều hành**; nhận diện rủi ro nếu tiếp tục tin `java.policy` hoặc `SecurityManager.checkPermission`; thiết kế môi trường chạy code/plugin không tin cậy, kiểm thử quyền theo mô hình *deny by default* và nâng cấp được lên những JDK đang được duy trì.

**Trạng thái hiện hành (29/11/2026):** **JEP 486 — Permanently Disable the Security Manager** được áp dụng từ **JDK 24**. Không thể bật lại Security Manager bằng `-Djava.security.manager=allow`, `default`, tên class hoặc cờ khởi động cũ; cố làm vậy khiến **JVM từ chối khởi động**. `System.setSecurityManager(...)` luôn ném `UnsupportedOperationException`, còn `System.getSecurityManager()` luôn trả `null`. Những hành vi này cũng được tài liệu **JDK 27** xác nhận. API Security Manager vẫn hiện diện dưới dạng **deprecated for removal**, không còn chức năng sandbox và dự kiến bị xóa trong một bản Java tương lai.

**Nguyên tắc thiết kế:** không có một API Java đơn lẻ thay thế toàn bộ Security Manager. Nếu cần hạn chế phần mềm không tin cậy đọc file, gọi mạng, khởi chạy lệnh, chiếm CPU hoặc kết thúc host, phải **đưa phần mềm vào một miền quyền khác được OS/container runtime/hypervisor thực thi**. Một process riêng là bước tách lỗi và vòng đời; **process chạy cùng UID, cùng credentials và cùng filesystem permissions chưa phải một security boundary đủ mạnh**.

## 1. Từ permission checks trong JVM sang ranh giới được hệ điều hành bảo vệ

Trong mô hình cũ, Security Manager có thể kiểm tra các hành động nhạy cảm như đọc file, kết nối mạng hoặc gọi `System.exit`. Một policy file phân quyền theo code source/protection domain ngay **bên trong một JVM**.

Từ JDK 24, mô hình đó **không còn có thể sử dụng làm cơ chế cưỡng chế quyền**:

```text
MÔ HÌNH CŨ — chỉ để nhận biết hệ thống cần migrate
┌────────────────────────── JVM duy nhất ─────────────────────────┐
│  App đáng tin       Plugin/JAR không tin cậy                     │
│         │                     │                                  │
│         └──── SecurityManager / code-source Policy ────────────┤
│                             (không còn hoạt động JDK 24+)       │
└──────────────────────────────────────────────────────────────────┘

MÔ HÌNH MỚI — nhiều lớp thực thi
                    App/điều phối đáng tin
                              │
                     API/IPC có kiểm soát
                              │
        ┌───────────────┴────────────────────┐
        │                                    │
   Worker process A                     Worker process B
   UID/credentials A                    UID/credentials B
   readonly mounts                      readonly mounts
   giới hạn CPU/RAM/PIDs                 giới hạn CPU/RAM/PIDs
   egress policy                         egress policy
        │                                    │
        └────────── OS kernel / VM boundary ──┘
```

Trong mô hình mới, chính **kernel/namespace/ACL/seccomp/mandatory access control**, hoặc hypervisor ở mức cô lập cao hơn, thực thi chính sách. Java application vẫn phải **xác thực và phân quyền nghiệp vụ**; ranh giới OS không tự biết quyền nào thuộc tenant, người dùng hoặc công việc.

### 1.1. Vì sao phải coi Java bytecode từ plugin là code có thể gây hại?

Một plugin chạy trong cùng JVM thường có thể:

- Đọc tài nguyên của process theo quyền OS user (trừ giới hạn khác được áp riêng).
- Truy cập nhiều Java APIs, gọi native code theo khả năng runtime và nắm các tham chiếu đã được cung cấp.
- Gây lỗi toàn process qua `System.exit`, `Runtime.halt`, OOM hoặc làm cạn threads/bộ nhớ.
- Tương tác với cấu hình, environment variables, secrets hoặc các files đã mount vào process.
- Lạm dụng kết nối mạng, tài nguyên database hoặc downstream credentials mà host đã có.

**ClassLoader, Java module, custom `ProtectionDomain` hoặc tên package riêng không tạo sandbox OS.** JPMS giúp đóng gói API và kiểm soát strong encapsulation, nhưng không thay thế quyền đọc file, chính sách outbound network hay quotas của hệ điều hành.

## 2. Hành vi chính xác của JEP 486 trên JDK 24+

| Tính năng/cơ chế cũ | Hành vi trên JDK 24–27 | Ý nghĩa chuyển đổi |
| --- | --- | --- |
| `-Djava.security.manager=allow` | **JVM khởi động lỗi**, không chuyển thành warning | Xóa khỏi mọi startup flags |
| `-Djava.security.manager=default`, tên class hoặc giá trị rỗng | **JVM khởi động lỗi** | Không cố tìm cú pháp để bật lại |
| `System.setSecurityManager(...)` | Luôn ném `UnsupportedOperationException` | Bỏ phương án cài custom manager lúc chạy |
| `System.getSecurityManager()` | Luôn trả `null` | `if (sm != null) check...` không còn tạo permission guard |
| `AccessController.doPrivileged(...)` | Chạy action ngay, **không nâng/hạ quyền** | Không dùng làm isolation boundary |
| `AccessController.checkPermission(...)` | Luôn ném `AccessControlException` | Không thể dùng làm permission engine tùy biến |
| `SecurityManager.check*` nếu gọi trực tiếp | Ném `SecurityException` theo API bị vô hiệu | Không thay bằng `new SecurityManager().checkRead(...)` |
| `Policy.setPolicy(...)` | Ném `UnsupportedOperationException` | Không còn cài được Java permission policy |
| `Policy.getPolicy()` | Policy không cấp quyền nào | Không được coi đây là OS denial policy |
| `java.security.policy` | Thuộc tính cũ không còn được dùng để kiểm soát quyền | Gỡ cấu hình policy đã lỗi thời |
| `$JAVA_HOME/conf/security/java.policy` | **Bị loại bỏ** khỏi JDK | Không sao chép policy cũ vào runtime image |
| RMI remote code downloading truyền thống | Cơ chế mặc định bị loại bỏ cùng Security Manager | Rà soát đường nạp mã từ xa |

**Phân biệt:** file `java.security` dùng để cấu hình **security providers/algorithms** của JDK **không đồng nghĩa** với file `java.policy` cũ. JEP 486 không xóa các API mật mã chuẩn như TLS, JCA/JCE, `KeyStore`, `Signature` hay `Permission` với tư cách một cấu trúc dữ liệu; nó xóa **khả năng dùng Security Manager để cưỡng chế permission**.

### 2.1. Kiểm thử cờ startup bằng JDK thật

```bash
java --version

# KHÔNG phải lệnh production: chỉ để nhìn thấy hành vi JDK 24+.
java -Djava.security.manager=allow -version
```

Trên JDK 24+, lệnh thứ hai sẽ **thất bại khi khởi tạo VM**, với thông điệp gần dạng:

```text
Error occurred during initialization of VM
java.lang.Error: A command line option has attempted to allow or enable
the Security Manager. Enabling a Security Manager is not supported.
```

Không có option còn được hỗ trợ để biến lỗi này thành warning hoặc khôi phục sandbox Security Manager. Một lời gọi `System.setSecurityManager` ở source cũng không tạo bảo vệ; nó ném lỗi lúc chạy.

### 2.2. Đừng hiểu nhầm trạng thái deprecation

- **JDK 17 / JEP 411:** Security Manager được deprecate for removal; một số cấu hình cũ còn có thể hoạt động ở các JDK trung gian.
- **JDK 24 / JEP 486:** cơ chế **bị vô hiệu hóa vĩnh viễn**, bất kể code cũ còn compile được vì lớp API chưa bị xóa.
- **JDK 25–27:** tài liệu tiếp tục khẳng định Security Manager không thể bật; API chỉ tồn tại để giảm đứt gãy chuyển tiếp và có thể bị xóa trong tương lai.

Do đó, **đừng viết code mới dựa trên `java.security.Permission` và `AccessController` để sandbox code**. Đó là hướng legacy, trái yêu cầu tương thích với những JDK mới.

## 3. Lập bảng chuyển đổi từng nhu cầu cách ly

Hãy bắt đầu bằng **yêu cầu bảo mật nghiệp vụ**, không bằng cách tìm một API có tên tương đương.

| Nhu cầu mà Java policy cũ từng giải quyết | Ranh giới hiện hành nên dùng | Điều phải kiểm chứng |
| --- | --- | --- |
| Plugin chỉ được đọc một thư mục input | **UID/GID riêng, ACL/permissions, bind mount read-only** | Plugin không đọc được secret, home directory hay paths ngoài vùng mount |
| Chặn ghi source/config và file hệ thống | **Read-only root filesystem**, vùng scratch riêng và OS DAC/MAC | Ghi vào paths không cấp phép thất bại |
| Chỉ được gọi một số endpoint | **Network namespace/egress policy/firewall**, network credentials tối thiểu | Kết nối tới metadata service, database nội bộ hoặc Internet không được phép thất bại |
| Không được thực hiện OS commands nhạy cảm | **Separate process, syscall filtering (seccomp), capabilities, AppArmor/SELinux** | Đường exec/process injection bị chặn bằng policy OS phù hợp |
| Không cho `System.exit` kết thúc host | Chạy plugin trong **worker process/container riêng** | Worker chết, parent chỉ nhận exit status và tiếp tục |
| Không làm cạn RAM/CPU/thread | **cgroups/container CPU, memory, PIDs limits**, deadline/timeout | Workload gây quá tải bị giới hạn và không đổ sang host |
| Không được đọc secrets của dịch vụ chính | **OS principal khác, credential scope riêng, secret không được mount/truyền** | Worker không nhìn thấy token/credential của parent |
| Tách code của các tenant | **Process/containers theo mức độ tin cậy**, VM/microVM nếu cần | Không có shared filesystem, keys, network hoặc tenant state không chủ đích |
| Kiểm soát quyền nghiệp vụ (truy cập hóa đơn) | **AuthN/AuthZ trong application/service/API gateway** | Người dùng không đọc được tenant khác dù OS cho phép process đọc DB |
| Giám sát/quarantine plugin độc hại | **Orchestrator, audit events, logs, restart policy, image scanning** | Phát hiện hành vi bị từ chối, chặn và rollback được |

**Không có phép ánh xạ 1:1 cho mọi permission cũ.** Cơ chế cũ có thể cấp quyền cho **một JAR trong một JVM**; OS thường cấp quyền cho **process/UID/container**. Muốn code A và B có quyền khác nhau, cần **tách chúng khỏi cùng process**, rồi cấp credential và policy khác nhau.

## 4. Chọn ranh giới tin cậy theo mô hình đe dọa

Trước khi quyết định chọn process hay VM, trả lời những câu hỏi:

1. **Ai sở hữu code?** Plugin do chính đội phát triển, thư viện third-party đã kiểm toán, script do khách hàng tải lên hay chương trình từ Internet?
2. **Kẻ tấn công có thể sửa gì?** Nội dung input, logic plugin, native library, image chạy, request, environment?
3. **Tài sản cần bảo vệ?** API keys, DB credentials, tài liệu khách hàng, host filesystem, network trong VPC, service availability?
4. **Giới hạn quyền nào?** File read/write, network egress, quyền thực thi, CPU/RAM, đồng hồ xử lý, shared memory, syscall?
5. **Mức tác động khi thoát sandbox?** Mất một request, một container, một node, hoặc truy cập dữ liệu nhiều tenant?
6. **Cần khôi phục thế nào?** Timeout, kill/restart worker, audit, invalidation of credentials, rollback artifact?

### 4.1. Bảng chọn cấp độ cô lập

| Mức | Cơ chế | Phù hợp | Điểm yếu cần biết |
| --- | --- | --- | --- |
| **Trong cùng JVM** | API boundary, module, classloader | **Code đáng tin**, plugin do đội mình kiểm soát | Không phải sandbox với code chủ động độc hại; chung process/UID/secrets |
| **Process riêng, cùng UID** | IPC và vòng đời tách biệt | Tách crash, timeout, resource accounting ở mức cơ bản | Cùng quyền filesystem và credentials nếu không cấu hình thêm |
| **Process riêng, UID/GID riêng** | OS DAC/ACL, cgroups/limits, network policy | Worker không tin cậy ở mức hạn chế, có chính sách OS phù hợp | Cần thiết kế filesystem, syscalls, credentials và network; vẫn chung kernel |
| **Container hardening** | Namespaces + cgroups + seccomp + MAC + readonly mounts | Nhiều workload backend và job batch | **Không phải VM**; chia sẻ kernel host, cấu hình sai dễ mở rộng quyền |
| **VM/microVM riêng** | Hypervisor + guest OS + policy chéo tầng | Code không tin cậy mạnh, multi-tenant host rủi ro cao | Chi phí image/khởi động/vận hành cao hơn; vẫn phải cấu hình trong guest |
| **Dịch vụ cô lập/managed sandbox** | Runtime/worker pool có hợp đồng và audit | Hệ thống nhiều nhóm dùng chung | Phải kiểm tra mô hình trust, egress, data retention và isolation guarantee |

**Khuyến nghị theo mức độ rủi ro:** code plugin hoàn toàn không tin cậy không nên được “sandbox” chỉ bằng một classloader hoặc một `ProcessBuilder` chạy dưới cùng UID với ứng dụng chính. Với môi trường hostile multi-tenant, cân nhắc VM/microVM hoặc một sandbox chuyên dụng đã được kiểm toán, kết hợp policy OS và kiểm thử thoát ranh giới.

## 5. Một process khác chưa đủ: tách vòng đời khác với tách quyền

Giả sử ứng dụng Java gọi:

```java
new ProcessBuilder("java", "-jar", "untrusted-plugin.jar").start();
```

Đây là **tách process**, giúp plugin không thể trực tiếp gọi `System.exit` để kết thúc JVM cha; tuy nhiên child process **mặc định thừa hưởng user identity và nhiều environment variables**, đồng thời có thể đọc/ghi những files mà user đó được phép truy cập. Vì vậy **không phải một sandbox an toàn hoàn chỉnh**.

### 5.1. Ví dụ Java 24: tách worker và áp timeout

Ví dụ này minh họa **cơ chế tổ chức process**, không giả vờ có sandbox bằng Java API. Chỉ chạy worker demo do chính bạn tin cậy; OS/container policy vẫn phải được cấu hình **bên ngoài**.

**Tệp:** `WorkerProcessDemo.java`

```java
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

public class WorkerProcessDemo {
    public static void main(String[] args) throws Exception {
        boolean windows = System.getProperty("os.name")
                .toLowerCase().contains("windows");
        String executable = windows ? "java.exe" : "java";

        String javaPath = Path.of(System.getProperty("java.home"),
                "bin", executable).toString();

        ProcessBuilder pb = new ProcessBuilder(
                javaPath,
                "-Xmx128m",
                "-cp",
                System.getProperty("java.class.path"),
                "ExampleWorker"
        );

        // Tránh bít pipe nếu worker ghi output (demo này bỏ output).
        pb.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        pb.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process child = pb.start();
        boolean completed = child.waitFor(5, TimeUnit.SECONDS);

        if (!completed) {
            child.destroyForcibly();
            child.waitFor();
            throw new IllegalStateException("Worker timeout");
        }
        if (child.exitValue() != 0) {
            throw new IllegalStateException(
                    "Worker failed with exit=" + child.exitValue());
        }
        System.out.println("Worker completed successfully");
    }
}

class ExampleWorker {
    public static void main(String[] args) {
        long total = 0;
        for (int i = 0; i < 1000; i++) {
            total += i;
        }
        if (total != 499500) {
            System.exit(3);
        }
    }
}
```

Thực hành:

```bash
javac --release 24 WorkerProcessDemo.java
java WorkerProcessDemo
```

Output kỳ vọng:

```text
Worker completed successfully
```

**Giới hạn an toàn:** ví dụ trên chỉ chứng minh **worker chạy process khác và parent có timeout**. Nó **không** áp UID riêng, không chặn network, không giấu env secrets và không thiết lập cgroups. Không sao chép thẳng nó để chạy bytecode tải lên từ Internet dưới user của server.

**Trong production**, nên để một **job runner/container orchestrator** tạo worker với identity và policy riêng. Java parent chỉ gửi request có cấu trúc qua IPC hoặc queue, nhận kết quả được kiểm tra, theo dõi deadline và hủy worker khi cần. Dùng process riêng với cùng UID nhưng cấp toàn bộ token của parent sẽ không đạt mục tiêu cách ly.

### 5.2. Giới hạn IPC giữa parent và worker

Một giao thức an toàn tối thiểu cần:

- **Message schema cố định**: không truyền Java serialized arbitrary objects nếu không có trust boundary đã đánh giá; dùng JSON/Protobuf/CBOR có limits và validation.
- **Input size/CPU/time quotas**: số bytes, số tác vụ đồng thời, độ sâu object, tổng RAM, deadline.
- **Authentication của worker**: local socket/mTLS/service identity đúng policy; không tin mọi process cùng network namespace.
- **Explicit output allowlist**: chỉ nhận result có type/format hợp lệ; không nạp class hoặc thực thi lệnh mà worker trả về.
- **Secrets tách biệt**: không chuyển environment của parent và DB credentials toàn hệ thống sang worker.
- **Audit trace**: lưu requestId, tenantId, workerId, image digest, thời gian và kết quả mà không log dữ liệu mật.
- **Kill/restart**: worker có thể crash/OOM hoặc bị kill mà không làm mất trạng thái của process chính.

```text
Trusted API
   │ (authorize, validate request)
   ▼
Job queue / IPC
   │
   ▼
Isolated worker
   │
   ├── input riêng, read-only
   ├── output vào khu vực riêng
   ├── không có host credentials
   ├── OS/namespace/cgroup/network controls
   └── deadline + logs
   │
   ▼
Result validation + policy check
   │
   ▼
Application/DB
```

## 6. Cấp quyền hệ điều hành thay vì Java `.policy`

### 6.1. Linux: UID/GID và file permissions

Thay vì “cho phép JAR A đọc file X” bằng `java.policy`, hãy tạo **OS principal riêng cho worker** và cấp quyền theo nguyên tắc **ít nhất có thể**:

- Worker chạy bằng UID/GID không có quyền root, không thuộc nhóm cấp quyền nhạy cảm.
- Parent và worker có **home directories** và **secrets** riêng, quyền sở hữu/ACL khác nhau.
- Worker chỉ thấy input đã chọn qua read-only bind mount hoặc bản sao có kiểm soát.
- Output được ghi vào thư mục riêng có quota; parent validate trước khi nhập lại.
- Không mount `/var/run/docker.sock`, host root, SSH keys, service-account tokens toàn quyền hoặc `/proc` của host.
- Linux namespaces, cgroups, seccomp, SELinux/AppArmor cung cấp lớp cưỡng chế khác nhau: không một lớp nào đủ thay cho toàn bộ phần còn lại.

**Lưu ý:** file permission của OS không hiểu “JAR nào đọc file”; mọi code trong **cùng process chạy dưới cùng UID** thường chia sẻ quyền OS đó. Đó là lý do phải tách process/identity khi yêu cầu phân quyền giữa plugin và host.

### 6.2. Các cơ chế Linux giải quyết vấn đề khác nhau

| Công cụ | Kiểm soát chủ yếu | Không giải quyết một mình |
| --- | --- | --- |
| **UID/GID, mode bits, ACL** | Quyền trên file/process objects | Network egress hoặc tài nguyên toàn cục |
| **Mount namespace + read-only mount** | Filesystem nào hiện diện và có thể ghi | Quyền tới mạng hoặc secrets đã mount nhầm |
| **User namespace** | Ánh xạ quyền user trong container sang host | Quyền truy cập bị lộ qua bind mount |
| **Network namespace + firewall/CNI policy** | Reachability và outbound destinations | Tính đúng đắn của authorization nghiệp vụ |
| **cgroups** | Memory, CPU, PIDs và accounting | Chặn truy cập file, syscall hoặc exfiltration |
| **seccomp** | Cho phép/từ chối **syscalls** | Thường không làm ACL chi tiết theo path/domain |
| **SELinux/AppArmor** | Mandatory Access Control theo label/profile | Thay thế hoàn toàn xác thực service/user |
| **no_new_privs, capabilities drop** | Giảm khả năng nâng quyền hoặc dùng capabilities | Tự tắt mọi syscall nguy hiểm nếu thiếu profile |

**Không coi seccomp như danh sách “domain nào được truy cập”**: seccomp lọc syscalls, còn chính sách network cần firewall, namespace/CNI egress hoặc lớp tương ứng.

### 6.3. Windows và macOS

- **Windows:** dùng separate user/Restricted Tokens, file ACLs, **Job Objects** để theo dõi/giới hạn process, và **AppContainer** hoặc sandbox primitives phù hợp mức tin cậy; kết hợp firewall policy.
- **macOS:** áp dụng **App Sandbox**, quyền filesystem và network theo entitlements/profiles phù hợp deployment; tách process/user khi cần.
- **Khi chạy nhiều OS:** không sao chép cờ `--cap-drop` hay seccomp của Linux sang Windows; chọn enforcement phù hợp từng hệ điều hành và kiểm thử tương ứng.

## 7. Ví dụ Docker: chạy worker Java với quyền hạn hẹp

**Chỉ là mẫu có điều kiện**, giả định đã có Docker image `example/java-worker:1.0` chứa một ứng dụng đáng tin ở `/app/worker.jar` và có thể chạy bằng UID 10001. Lệnh dùng **Docker Engine Linux**, không phải bản Windows container. Không coi việc chạy đúng lệnh là bằng chứng đã hoàn thành threat model.

```bash
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop=ALL \
  --security-opt no-new-privileges=true \
  --network none \
  --memory=512m \
  --cpus=1 \
  --pids-limit=128 \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  example/java-worker:1.0 \
  java -Xmx256m -Djava.io.tmpdir=/tmp -jar /app/worker.jar
```

### 7.1. Tác dụng và giới hạn của từng option

| Option | Tác dụng | Lưu ý |
| --- | --- | --- |
| `--user 10001:10001` | Không chạy Java process dưới root trong container | Phải bảo đảm image/volume cho phép UID này đọc app/JDK và ghi vùng cần thiết |
| `--read-only` | Root filesystem chỉ đọc | Vẫn có thể ghi vào volumes/tmpfs được mount riêng |
| `--cap-drop=ALL` | Bỏ các Linux capabilities được cấp | Kiểm thử ứng dụng có yêu cầu đặc quyền nào thật sự không |
| `--security-opt no-new-privileges=true` | Ngăn tăng đặc quyền qua một số cơ chế exec | Không tự chặn mọi syscall/network |
| `--network none` | Không cấp network interface thông thường ngoài loopback | Nếu worker cần API cụ thể, phải cấu hình egress allowlist có kiểm soát thay vì mở toàn bộ |
| `--memory=512m` | Giới hạn bộ nhớ container | JVM còn native memory, metaspace, threads; `-Xmx` phải để headroom |
| `--cpus=1` | Giới hạn CPU | Không thay deadline theo wall-clock |
| `--pids-limit=128` | Giới hạn số process/threads theo PID accounting | Điều chỉnh theo số thread JVM thực tế |
| `--tmpfs /tmp:...` | Scratch memory/filesystem tạm, có quota | `noexec` có thể ảnh hưởng thư viện/agent cần thực thi file từ `/tmp` |

**Lưu ý vận hành:** đổi `example/java-worker:1.0` thành image do tổ chức sở hữu và kiểm soát **digest/vulnerability scanning**. Không coi image tag là định danh immutable. Nếu worker cần input, mount **đúng file/thư mục cần thiết** ở chế độ read-only thay vì đưa toàn bộ host filesystem vào container.

### 7.2. Các trường hợp container vẫn không an toàn

- `--privileged`, `--network host`, `--pid host` hay `--cap-add=SYS_ADMIN` làm mất nhiều lớp cách ly.
- Mount Docker/CRI socket hoặc host filesystem vào container có thể cho phép container quản lý/chạm tài nguyên host.
- Worker được cấp cùng **database master password** với service chính thì dù file system bị hạn chế, nó vẫn có thể gây hại qua database.
- Không đặt **egress restrictions**, worker có thể gọi API nội bộ, cloud metadata endpoints hoặc exfiltrate dữ liệu.
- Container và host **chia sẻ kernel**, vì vậy lỗi kernel/runtime có thể vượt ranh giới; dùng VM/microVM cho trust level cao.
- Image không được vá hoặc có công cụ/debug binaries không cần thiết sẽ tăng attack surface.

## 8. Kubernetes: hardening Job cho code không tin cậy

Một Pod/Job được tạo chỉ để xử lý công việc ngắn hạn là mô hình phù hợp hơn việc load JAR không tin cậy vào server JVM chính. Ví dụ sau giả định image `registry.example/worker:1.0` đã tồn tại và startup không cần quyền root, đồng thời **không cần network**.

**Ví dụ cấu hình tham khảo `Job` (Linux):**

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: java-isolated-worker
spec:
  backoffLimit: 0
  ttlSecondsAfterFinished: 300
  template:
    metadata:
      labels:
        app: java-isolated-worker
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: worker
          image: registry.example/worker:1.0
          command: ["java", "-Xmx256m", "-jar", "/app/worker.jar"]
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: "64Mi"
```

**Giải thích:** `securityContext` của Pod chọn UID, non-root và seccomp; `securityContext` của container cấm privilege escalation, bỏ capabilities và root FS chỉ đọc. `resources.limits` giới hạn CPU/memory; `automountServiceAccountToken: false` tránh tự đưa API credential Kubernetes vào worker. `Job` có `backoffLimit: 0` tránh chạy lại một task không an toàn vô hạn và có TTL dọn dẹp theo policy.

**Nhưng YAML này chưa tự khóa network egress.** Nếu cluster cần từ chối toàn bộ ingress/egress cho worker, thêm **NetworkPolicy** riêng trong **cùng namespace**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: java-isolated-worker-deny-network
spec:
  podSelector:
    matchLabels:
      app: java-isolated-worker
  policyTypes:
    - Ingress
    - Egress
```

Vì không có các rule `ingress` hoặc `egress`, policy không thêm đường kết nối nào cho Pod được chọn. **Cần CNI/network plugin hỗ trợ NetworkPolicy** và kiểm tra **những NetworkPolicies khác có thể cho phép thêm đường** (policies có tính cộng dồn); không coi policy là firewall host cho mọi protocol. Nó có thể ngăn DNS, metrics hoặc callbacks; nếu cần network, thiết kế allowlist có kiểm soát và kiểm thử trong cluster thật.

### 8.1. Pod Security Standards không tự thay cho NetworkPolicy

Kubernetes **Restricted Pod Security Standard** có các yêu cầu như non-root, `allowPrivilegeEscalation: false`, bỏ `ALL` capabilities, seccomp `RuntimeDefault/Localhost`. Nhưng:

- **Admission** áp/kiểm tra policy Pod security, không tự tạo deny-all network egress.
- `readOnlyRootFilesystem` là biện pháp nên đặt tường minh theo nhu cầu; đừng suy từ tên “Restricted” rằng mọi root FS đã readonly.
- Secrets volume, RBAC, ServiceAccount, egress và host policies cần kiểm tra riêng.
- Container image phải phù hợp UID, file permissions, filesystem readonly và tmp writable; nếu không workload sẽ fail dù policy bảo mật đúng.

## 9. Cách bảo vệ secrets và tài nguyên chung

**Một ranh giới bảo mật chỉ mạnh bằng quyền đã trao cho worker.** Nếu worker có token cho phép đọc toàn bộ dữ liệu tenant, việc không thể đọc `/etc/passwd` không giúp bảo vệ tenant data.

### 9.1. Tách danh tính máy và ứng dụng

- Service chính và worker **không dùng chung cloud service account** nếu phạm vi truy cập khác.
- Mỗi job/tenant chỉ nhận **credential ngắn hạn, có audience/scope cụ thể**, khi thật sự cần.
- Không nhét credentials vào image layer, command-line args, job annotations hoặc log.
- Tắt auto-mount những credentials không dùng; rà file descriptors/environment inherited khi dùng `ProcessBuilder`.
- Data store: có **authorization ở tầng API/SQL/row-level policy** chứ không chỉ network reachability.
- Revocation/rotation: worker có thể bị tắt mà token cũ vẫn sống; cần TTL/thu hồi phù hợp.

### 9.2. Chỉ cho phép file và network theo bài toán

Ví dụ một worker chuyển ảnh không cần Internet:

```text
Input:  một file ảnh đã được kiểm tra, mount read-only
Output: một thư mục kết quả riêng, quota 100 MiB
Network: deny all
CPU:    quota 1 core
RAM:    giới hạn 512 MiB
Time:   30 giây cho mỗi job
Identity: UID riêng, không có credentials production
```

Dịch vụ chính **không** chuyển nguyên cây `/var/data` chứa dữ liệu mọi tenant vào worker. Sau khi job chạy, parent kiểm tra kích thước, nội dung, MIME/type và quyền truy cập của output trước khi đưa kết quả vào dữ liệu thật.

## 10. Cần kiểm soát quyền nghiệp vụ dù đã dùng container

Một số rủi ro không thể chỉ giải bằng kernel sandbox:

- **SQL injection** trong API được worker gọi có thể truy cập dữ liệu vượt tenant.
- **Thiếu kiểm tra authorization** có thể cho một user dùng endpoint truy cập tài liệu người khác.
- **SSRF** qua backend proxy có network rộng dù worker không có network trực tiếp.
- **Logic bug** trong application có thể ghi sai dữ liệu dù tất cả process chạy non-root.
- **Credential reuse** giữa tenant cho phép worker gọi API hợp lệ nhưng vượt phạm vi.

Do đó, chuyển policy Java cũ sang OS phải đi cùng:

1. Xác thực caller và service identity.
2. Authorization tường minh theo tenant/resource/action.
3. Input/output validation theo schema.
4. Egress filtering, deny metadata endpoints và chỉ cấp API destinations bắt buộc.
5. Token scope ngắn hạn, rate limits, audit và anomaly detection.
6. Test phá ranh giới từ góc nhìn một plugin hoặc người dùng có quyền tối thiểu.

**OS sandbox không thay việc viết đúng code bảo mật; app authorization cũng không thay OS sandbox.** Hai lớp phối hợp theo defense-in-depth.

## 11. Kiểm toán cấu hình Security Manager cũ

Các trường hợp cần tìm trong code và deployment:

| Dấu hiệu | Nguy cơ trong JDK 24+ | Hướng xử lý |
| --- | --- | --- |
| `-Djava.security.manager=allow/default` | **JVM lỗi ngay khi startup** | Xóa flag và thay kiến trúc |
| `-Djava.security.manager=com.vendor.Manager` | **JVM lỗi startup** | Gỡ manager, phân tích chức năng quyền mà nó từng áp |
| `System.setSecurityManager(...)` | `UnsupportedOperationException` | Bỏ call, không dùng custom Manager |
| `System.getSecurityManager()!=null` | Luôn **false** | Không dùng làm điều kiện quyết định bảo vệ dữ liệu |
| `AccessController.doPrivileged` | Không tạo thêm quyền hoặc sandbox | Nâng thư viện, bỏ wrapper obsolete |
| `Policy.setPolicy`, `java.security.policy` | Không còn tác dụng hoặc ném lỗi | Tách chính sách sang OS và application |
| `checkPermission`/custom `ProtectionDomain` | Có thể **luôn từ chối** hoặc không làm nhiệm vụ như cũ | Viết lại permission model bằng authZ/OS |
| `SecurityException` chỉ dùng làm “permission denied” | Các APIs khác có thể không còn ném lỗi đó vì Security Manager | Test denial thực tế ở OS/application |
| RMI remote class downloading | Cơ chế mặc định đã bị xóa | Chuyển sang triển khai artifact đã xác minh, không tự tải code lạ |
| Java sandbox cho script/tenant | Không còn ranh giới trong JVM | Worker process/container/VM có quyền riêng |

### 11.1. Tìm trong cấu hình thực tế, không chỉ mã nguồn

Trong repo **do đội sở hữu**, tìm các literal:

```bash
grep -R -n -E 'java\.security\.manager|java\.security\.policy|SecurityManager|AccessController|Policy\.setPolicy' \
  ./src ./scripts ./deploy
```

Các đường `./src`, `./scripts`, `./deploy` là **ví dụ**, cần chỉnh theo repo thật. Trên Windows/PowerShell có thể dùng `Select-String`. Đồng thời kiểm tra Helm values, Dockerfile, Kubernetes manifests, systemd units, IDE launcher, Maven/Gradle test JVM arguments, `JAVA_TOOL_OPTIONS` và `JDK_JAVA_OPTIONS`.

**Không ghi dump toàn bộ environment** của production vào log chỉ để tìm option; nó có thể chứa token/credentials. Chỉ đọc và báo những key/config entries liên quan.

### 11.2. Tìm API deprecated bằng `jdeprscan`

Trong môi trường có JDK 24:

```bash
# Quét ứng dụng/JAR được quyền phân tích, tìm Java SE API for removal.
jdeprscan --for-removal --release 24 app.jar

# Nếu phụ thuộc chưa có trong classpath phân tích:
jdeprscan --for-removal --release 24 \
          --class-path "lib/*" app.jar
```

`jdeprscan` là **static scanner**: tìm reference trực tiếp trong bytecode; không bảo đảm phát hiện reflection, code generation, JAR lồng trong fat JAR hoặc plugin chỉ tải runtime. Lời khuyên của Oracle còn nêu có thể chạy `jdeprscan` trên JDK 17–23 để khảo sát lịch sử, nhưng hướng nâng cấp hiện tại vẫn phải thử trực tiếp trên **JDK 24+** và source/dependencies mới.

Không dùng `jdeprscan` như permission enforcer; nó chỉ cung cấp thông tin để sửa code. Nếu thấy `SecurityManager` trong một thư viện được duy trì, tìm bản đã loại bỏ phụ thuộc vào API đó; tránh thay thế bằng reflection hoặc các mẹo cấu hình để “khôi phục” sandbox.

## 12. Kiểm thử âm tính: làm sao biết ranh giới thực sự cưỡng chế quyền?

**Một dịch vụ vẫn chạy không có nghĩa sandbox an toàn.** Phải thực hiện các kiểm thử **bị từ chối** trong môi trường thử nghiệm, có scope và tài nguyên giả lập.

| Test | Kỳ vọng nếu policy đúng | Cần quan sát |
| --- | --- | --- |
| Worker đọc file ngoài input mount | Permission denied / file không tồn tại trong namespace | Exit status và audit OS |
| Worker ghi root filesystem readonly | Ghi thất bại | Image layer không thay đổi |
| Worker thử gọi Internet/metadata endpoint | Kết nối bị từ chối hoặc timeout theo chính sách | Egress logs, firewall/network policy |
| Worker tạo quá nhiều threads/processes | Bị PIDs/cgroups limit | Container events, không ảnh hưởng host |
| Worker dùng quá quota RAM | OOM/kill **trong sandbox** theo policy | Job failure, parent và cluster vẫn ổn |
| Worker chạy vô hạn | Bị deadline/timeout kill | Không còn process tree/tài nguyên bị giữ |
| Worker `System.exit(1)` | Chỉ worker dừng | Parent xử lý job failure, không dừng server |
| Worker có token không đủ quyền | API/DB từ chối | Không có dữ liệu tenant khác bị lộ |
| Worker thay input/output path ngoài allowlist | Bị validation/OS policy từ chối | Không có traversal/symlink escape |
| Image/worker restart | Credentials được thu hồi/giới hạn thời gian | Không reuse token không đúng scope |

**Với container**, chạy các negative tests bằng đúng image, namespace, service account, Linux security context và network policy của production. Test theo yêu cầu từng tenant/job và cả trường hợp cấu hình fail-open.

### 12.1. Các lỗi thiết kế dễ bỏ sót

- Chỉ thử file permission bằng `Files.isReadable` — kết quả có thể thay đổi; phải kiểm tra thao tác thật trong namespace sandbox.
- Dùng path normalization nhưng bỏ qua symlink/hardlink, race condition và mount behavior.
- Chỉ kiểm tra container CPU/RAM metrics mà không đặt wall-clock deadline và process cleanup.
- Chạy application bằng root trong container rồi tin `readOnlyRootFilesystem` là đủ.
- Đặt deny-all NetworkPolicy trong YAML nhưng **cluster CNI không triển khai network enforcement**.
- Dùng same UID và mount secrets của parent vào worker rồi gọi đó là sandbox.
- Chỉ test `java --version` của worker mà không test code paths liên quan filesystem/network.
- Giữ một “bản JDK cũ có Security Manager” vô thời hạn thay vì xây isolation mới.

## 13. Lộ trình migration theo từng giai đoạn

### Giai đoạn A — Inventory và xác định threat model

1. Xác định những phần mềm chạy **không cùng mức tin cậy**: plugins, uploaded scripts, templates, tenant code, build jobs, tài liệu xử lý bởi native libraries.
2. Rà flag cũ, Java policy files, `System.setSecurityManager`, `AccessController` và custom security hooks.
3. Phân loại từng permission cũ theo **file/network/process/secret/authZ/resources**.
4. Xác định tài sản, data classification, user/tenant trust và rủi ro khi worker bị chiếm quyền.

### Giai đoạn B — Thiết kế boundary và enforcement

1. Đưa code không tin cậy sang worker process, container hoặc VM theo threat model.
2. Cấp **OS user/service account riêng**, mounts cần thiết và credentials tối thiểu.
3. Chặn network egress mặc định, mở rõ endpoints thật sự cần; bảo vệ metadata/management plane.
4. Áp limits về CPU/RAM/PIDs/disk/time; thiết kế deadline/kill/retry có kiểm soát.
5. Tạo protocol IPC rõ schema, xác thực, audit và result validation.
6. Chỉ giữ JDK/security providers đang được vendor vá bảo mật.

### Giai đoạn C — Chuyển đổi và kiểm thử

1. Bỏ JVM flags bật Security Manager gây lỗi khởi động.
2. Thay custom permission checks bằng **application authorization** và **OS policies**.
3. Nâng các thư viện còn phụ thuộc vào `SecurityManager`, `Policy`, `AccessController`.
4. Thử sandbox trên JDK 24+ và cả bản JDK đích mới hơn; không cần preview flags.
5. Thực hiện negative tests về filesystem, network, subprocess, creds, quota, exit và replay.
6. Benchmark cost của process/container startup, IPC, memory, CPU, concurrency và p95/p99; điều chỉnh pool và limits nếu cần.

### Giai đoạn D — Release và vận hành

1. Deploy canary với audit/alert cho deny events và unusual egress.
2. Quan sát timeout, OOM, container restarts, policy violations và kết quả nghiệp vụ.
3. Pin/scan image, xoay credentials, cập nhật kernel/container runtime/JDK định kỳ.
4. Không tự động retry vô hạn job không tin cậy; xử lý duplicate/replay và idempotency.
5. Đảm bảo có kill switch, rollback và playbook xử lý sandbox breakout hoặc leaked token.

## 14. Những quan niệm sai thường gặp

| Quan niệm | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| “JDK 24 chỉ cảnh báo Security Manager, vẫn bật `allow` được.” | JEP 486 **từ chối VM startup** khi cố bật | Gỡ flag và migrate isolation |
| “`java.policy` vẫn chặn quyền nếu đặt đúng đường dẫn.” | Policy cũ bị vô hiệu và file hệ thống bị xóa | OS filesystem permissions + sandbox |
| “JDK 27 đã loại sạch class `SecurityManager`.” | API vẫn deprecated for removal theo docs, nhưng **không hoạt động** | Không viết code mới dùng API này |
| “`System.getSecurityManager()==null` chứng minh app an toàn.” | Nó **luôn null** | Test OS/worker isolation thực tế |
| “Bọc thao tác trong `doPrivileged` sẽ giới hạn quyền của plugin.” | Chỉ thực hiện action; không cưỡng chế policy | Chuyển sang boundary được OS áp quyền |
| “ClassLoader riêng là đủ để sandbox code từ Internet.” | Cùng UID/process/secrets, không cô lập OS | Worker process/container/VM riêng |
| “ProcessBuilder tạo sandbox hoàn chỉnh.” | Child mặc định dùng user/env/capability của parent | Dùng identity riêng và enforcement OS |
| “Container mặc định không có network.” | Nhiều runtime cho outbound network theo mặc định | Egress deny/allowlist có kiểm chứng |
| “Một NetworkPolicy deny-all luôn hoạt động trên mọi cluster.” | Phụ thuộc CNI và các policies khác có thể bổ sung allow | Kiểm tra enforcement thực tế |
| “`--read-only` chặn worker đọc secrets.” | Read-only chặn ghi, không chặn **đọc** secrets đã mount | Không đưa secrets vào worker hoặc dùng ACL riêng |
| “Bật `--privileged` giúp FFM/Java chạy tương thích hơn.” | Mở rộng khả năng tấn công, không phải giải pháp chuẩn | Cấp đúng permissions cần thiết, dùng JDK và API được hỗ trợ |
| “OS quotas sẽ tự giải quyết authZ giữa tenants.” | Cgroups giới hạn tài nguyên, không kiểm tra quyền nghiệp vụ | Ràng buộc tenant/identity tại API và DB |
| “VM là tuyệt đối an toàn.” | VM vẫn có lỗ hổng và cấu hình yếu | Hardening guest/hypervisor, patching, test |

## 15. Bài tập và tình huống thực tế

**Bài 1 — trạng thái JDK 24.** Nêu kết quả khi chạy `java -Djava.security.manager=allow -version`, gọi `System.getSecurityManager()` và `System.setSecurityManager(...)`. Vì sao không thể “giữ một policy file cũ rồi bật lại sau”?

**Bài 2 — chuyển file permission.** Trước đây một plugin chỉ được đọc `/data/tenant-A/in`. Vẽ mô hình worker process dưới UID riêng, read-only mount input và output directory; thử truy cập `/data/tenant-B` phải thất bại.

**Bài 3 — process không phải sandbox.** Chạy `WorkerProcessDemo` và giải thích điểm nào được tách (PID/vòng đời), điểm nào chưa được tách (UID/env/network/filesystem). Đề xuất cách chạy worker trong container có chính sách quyền riêng.

**Bài 4 — Docker hardening.** Phân tích từng cờ của ví dụ Docker. Khi bỏ `--network none`, `--cap-drop=ALL` hoặc `--read-only`, những rủi ro nào xuất hiện? Kiểm tra ứng dụng có chạy được với scratch tmpfs và `-Xmx` hợp lý không.

**Bài 5 — Kubernetes.** Áp mô hình `Job` ở mục 8 và `NetworkPolicy` cho một workload giả lập; xác nhận CNI thực thi egress deny, ServiceAccount token không được mount, quyền non-root và read-only FS có hiệu lực.

**Bài 6 — bảo vệ secrets.** Một worker chạy non-root nhưng nhận nguyên `AWS_SECRET_ACCESS_KEY` và database admin credential của parent. Hệ thống đã cách ly đủ chưa? Đề xuất token scope/TTL và API broker riêng.

**Bài 7 — xử lý file kết quả.** Worker không tin cậy tạo một file JSON và trả path cho parent. Vì sao parent phải validate file bytes/schema/size và chống symlink/path traversal/TOCTOU thay vì mở path tùy ý?

**Bài 8 — xác thực nghiệp vụ.** Một user gọi API yêu cầu worker xử lý hóa đơn của tenant khác. Container của worker được cấu hình rất chặt; còn thiếu kiểm tra nào ở gateway và data service?

**Bài 9 — scanner.** Dùng `jdeprscan --for-removal --release 24` trên JAR của chính ứng dụng, kết hợp quét launch scripts/dependency. Phân loại phần nào phải sửa ở source, phần nào phải đổi kiến trúc runtime.

**Bài 10 — chọn VM/microVM.** Một nền tảng cho hàng nghìn người dùng tải code Java bất kỳ để chấm bài. Vì sao không nên dùng chung JVM/classloader? Xây mô hình chạy trên worker có quota, OS/VM isolation, network restrictions, audit và cleanup.

## 16. Nguồn tham khảo chính thức, còn áp dụng

1. [OpenJDK JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486): quyết định vô hiệu hóa Security Manager từ JDK 24, mục tiêu và các thay đổi API.
2. [Oracle JDK 24 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html): bảng hành vi `System`, `AccessController`, `Policy`, lệnh startup lỗi, tình huống migration và cách ly process/container/VM.
3. [Oracle JDK 27 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html): đối chiếu trạng thái vẫn không thể bật trên JDK mới; API còn deprecated for removal.
4. [OpenJDK JEP 411 — Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411): ngữ cảnh lịch sử để hiểu mục tiêu migration; không dùng làm hướng dẫn bật legacy sandbox.
5. [Oracle JDK 27 — Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): xác nhận no replacement API và hướng chuyển khỏi Security Manager.
6. [Oracle JDK 24 — `jdeprscan` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeprscan.html): quét static references tới APIs deprecated for removal.
7. [Docker CLI — `docker container run`](https://docs.docker.com/reference/cli/docker/container/run/): các flags về user, root FS read-only, capabilities, security options, network và resource limits.
8. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): yêu cầu Restricted cho non-root, capabilities, seccomp và privilege escalation.
9. [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsNonRoot`, `allowPrivilegeEscalation`, `readOnlyRootFilesystem` và OS security controls.
10. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): egress/ingress deny, yêu cầu CNI hỗ trợ, policies cộng dồn và giới hạn DNS.
11. [Kubernetes — Linux Kernel Security Constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/): capabilities, seccomp, user namespaces và process privileges.
12. [OWASP — Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): hướng dẫn hardening, admission và defense-in-depth.

**Ghi nhớ:** kể từ **JDK 24**, **Security Manager không còn là sandbox** và không thể bật lại bằng cờ hoặc code. Muốn plugin/code không tin cậy có quyền thấp hơn ứng dụng chính, hãy tách nó thành **worker process với identity riêng**, dùng **container và chính sách kernel/OS** để hạn chế filesystem, network, syscalls, secrets và resources; nếu threat model đòi bảo vệ đa tenant mạnh hơn, cân nhắc **VM/microVM**. Sau đó áp **authorization nghiệp vụ, audit, test từ chối truy cập và bản vá vận hành**. Đây là những kiểm soát thực thi có thể kiểm chứng trên JDK 24–27, thay vì dựa trên `java.policy` hoặc permission checks đã lỗi thời.
