# Security Manager theo dòng JDK và lựa chọn cô lập ngoài JVM

Security Manager là cơ chế kiểm soát quyền truy cập tài nguyên ở cấp Java runtime. Trong mô hình cũ, thư viện JDK gọi các phương thức kiểm tra như `checkRead`, `checkConnect` hoặc `checkPermission`; JVM đối chiếu call stack, `ProtectionDomain` và policy để quyết định thao tác được phép hay bị từ chối. Cơ chế này từng hỗ trợ chạy code có mức tin cậy khác nhau trong cùng một JVM.

Mô hình đó đã thay đổi theo dòng JDK. JEP 411 deprecate Security Manager for removal trong JDK 17. Từ JDK 18, việc cài đặt Security Manager động bị chặn mặc định, dù có thể tạm cho phép trên JDK 18–23 bằng `-Djava.security.manager=allow`. JEP 486 vô hiệu hóa hoàn toàn Security Manager từ JDK 24: không thể bật lúc khởi động hoặc cài đặt lúc chạy. API còn tồn tại để hỗ trợ chuyển tiếp nhưng không còn thực thi security policy như trước.

Khi nâng cấp ứng dụng, cần tìm tất cả phụ thuộc vào Security Manager, policy file, `AccessController` và custom permission. Với code không tin cậy, ranh giới bảo vệ nên nằm ngoài JVM: process riêng, tài khoản hệ điều hành riêng, container/cgroup, seccomp, AppArmor/SELinux hoặc máy ảo tùy mức rủi ro. Class loader, module system hay một Java agent đơn lẻ không tạo ra sandbox an toàn tương đương.

## 1. Security Manager từng giải quyết vấn đề gì?

### 1.1 Mã Java không phải lúc nào cũng có cùng mức tin cậy

Một ứng dụng có thể nạp thư viện từ nhiều nguồn: code của tổ chức, plugin của bên thứ ba, extension hoặc code được tải động. Nếu tất cả code chạy trong cùng process với toàn bộ quyền của ứng dụng, một plugin có thể thử đọc file cấu hình, mở socket, dừng JVM hoặc truy cập tài nguyên mà chủ ứng dụng không muốn cấp.

Security Manager được thiết kế để kiểm tra một số thao tác nhạy cảm trước khi Java API thực hiện chúng. Ví dụ:

- Đọc hoặc ghi một đường dẫn file.
- Mở kết nối tới host/port.
- Nạp thư viện native.
- Đọc system property hoặc truy cập một số thuộc tính runtime.
- Thực hiện thao tác quản trị như thoát JVM hoặc thay đổi một số cấu hình.

Nếu policy không cấp quyền, check method có thể ném `SecurityException` và thao tác bị chặn.

### 1.2 Cơ chế permission-based access control

Security Manager dùng các lớp và khái niệm chính:

- **Permission:** mô tả một loại quyền, ví dụ `FilePermission`, `SocketPermission`, `PropertyPermission` hoặc permission tùy chỉnh.
- **Policy:** tập quy tắc ánh xạ code source/ProtectionDomain với các permission được cấp.
- **ProtectionDomain:** gắn class với thông tin nguồn code và tập permission liên quan.
- **AccessControlContext:** biểu diễn ngữ cảnh kiểm soát truy cập, thường gắn với call stack.
- **SecurityManager:** điểm kiểm tra ở runtime, thường thông qua các phương thức `check...`.
- **AccessController:** thực hiện stack inspection và hỗ trợ ranh giới `doPrivileged` trong mô hình cũ.

Mô hình đơn giản:

```mermaid
flowchart TD
    A[Ứng dụng gọi Java API nhạy cảm] --> B[API gọi SecurityManager check]
    B --> C[AccessController / AccessControlContext]
    C --> D[ProtectionDomain của các caller]
    D --> E[Policy và Permission]
    E --> F{Đủ quyền?}
    F -- Có --> G[Cho phép thao tác]
    F -- Không --> H[Ném SecurityException]
```

Sơ đồ minh họa luồng khái niệm. Chi tiết kiểm tra phụ thuộc API và implementation JDK.

### 1.3 Ví dụ permission

Một policy cũ có thể cấp quyền đọc một file cụ thể và kết nối đến một host/port:

```java
grant codeBase "file:/opt/app/plugins/report-plugin.jar" {
    permission java.io.FilePermission "/srv/app/reports/-", "read";
    permission java.net.SocketPermission "reports.internal:443", "connect,resolve";
};
```

Ý nghĩa khái quát:

- Plugin được đọc các file trong thư mục reports.
- Plugin được kết nối tới `reports.internal` trên port 443.
- Những quyền không được cấp sẽ bị từ chối nếu thao tác đi qua check được Security Manager bảo vệ.

Policy file không phải firewall tổng quát. Nó chỉ kiểm soát các thao tác Java API có tích hợp permission checks và không bảo vệ đầy đủ trước native code, lỗ hổng JVM, side-channel hay lỗi ở kernel.

### 1.4 Stack inspection và doPrivileged

Trong mô hình cũ, quyền của caller có thể được xét theo call stack. Một thư viện có quyền đọc file không tự động cho phép caller không có quyền đọc file đó truy cập cùng file. `AccessController.doPrivileged` tạo một ranh giới privileged action: khi được dùng đúng cách, kiểm tra có thể dừng ở domain được cấp quyền thay vì tiếp tục xét toàn bộ caller phía trên.

Ví dụ dạng legacy:

```java
String value = AccessController.doPrivileged(
    (PrivilegedAction<String>) () -> System.getProperty("app.home")
);
```

`doPrivileged` không phải cách biến code thành an toàn một cách tự động. Nếu khối privileged nhận đường dẫn hoặc tham số do caller không tin cậy kiểm soát rồi thực hiện thao tác rộng quyền, nó có thể trở thành confused deputy. Khối privileged phải nhỏ, kiểm tra input và chỉ dùng quyền tối thiểu.

## 2. Lịch sử Security Manager theo JDK

### 2.1 Trước JDK 17

Trong các JDK trước 17, Security Manager có thể được bật khi khởi động bằng system property `java.security.manager`, hoặc được cài đặt động bằng `System.setSecurityManager` tùy cấu hình/runtime. Policy file thường được cấu hình bằng `java.security.policy` hoặc thông qua các cơ chế policy provider.

Các ứng dụng/plugin container cũ có thể dùng Security Manager để giới hạn quyền của plugin trong cùng JVM. Mô hình này đòi hỏi policy chính xác, thư viện tương thích và các API thực hiện permission check.

### 2.2 JDK 17: deprecated for removal — JEP 411

JEP 411 đánh dấu Security Manager và các API liên quan là deprecated for removal. Khi Security Manager được bật từ command line hoặc được cài đặt động, runtime phát cảnh báo rằng cơ chế này sẽ bị loại bỏ trong tương lai.

Điều cần hiểu:

- JDK 17 vẫn có thể chạy nhiều ứng dụng legacy dùng Security Manager.
- Cảnh báo deprecation không đồng nghĩa cơ chế đã bị vô hiệu hóa.
- Đây là thời điểm bắt đầu chuyển đổi; không nên xây tính năng mới dựa trên Security Manager.
- Cần kiểm kê policy, custom SecurityManager subclass, `System.setSecurityManager` và API AccessController.

### 2.3 JDK 18–23: chặn cài đặt động theo mặc định

Từ JDK 18, giá trị mặc định của system property `java.security.manager` là `disallow`. Vì vậy, nếu code gọi `System.setSecurityManager(nonNullManager)` mà không có cấu hình cho phép, JVM ném `UnsupportedOperationException`.

Trong giai đoạn chuyển tiếp JDK 18–23, có thể tạm cho phép cài đặt động bằng:

```bash
java -Djava.security.manager=allow -jar legacy-app.jar
```

`allow` không tự cài Security Manager lúc startup; nó cho phép ứng dụng cài đặt động. Các cách bật Security Manager lúc startup vẫn có thể dùng trong giai đoạn này, tùy JDK và cấu hình. Đây là cơ chế tương thích tạm thời để kiểm thử/migration, không phải hướng đi dài hạn.

Có thể kiểm thử xem ứng dụng còn cố cài đặt Security Manager không bằng:

```bash
java -Djava.security.manager=disallow -jar legacy-app.jar
```

Trên JDK 17–23, nếu ứng dụng cố cài Security Manager động, lệnh sẽ làm lộ hành vi đó qua `UnsupportedOperationException`. Với JDK 24+, không cần flag này để vô hiệu hóa vì Security Manager đã bị disable vĩnh viễn.

### 2.4 JDK 24 trở lên: permanently disabled — JEP 486

JEP 486 vô hiệu hóa Security Manager vĩnh viễn từ JDK 24. Không thể bật nó lúc khởi động, kể cả qua `-Djava.security.manager`, `=default`, `=allow` hoặc tên custom class. JVM dừng ngay trong giai đoạn khởi tạo nếu command line cố bật cơ chế này.

Gọi:

```java
System.setSecurityManager(new SecurityManager());
```

sẽ ném `UnsupportedOperationException` với thông báo cho biết việc cài Security Manager không được hỗ trợ.

Một số hành vi API thay đổi khi cơ chế đã bị disable:

- `System.getSecurityManager()` trả về `null`.
- Các overload `AccessController.doPrivileged` chạy action ngay, không tạo ranh giới đặc quyền theo Security Manager cũ.
- Một số API Security Manager trả `null`/`false`, bỏ qua yêu cầu kiểm tra hoặc ném exception không điều kiện theo đặc tả mới.
- `AccessController.checkPermission` luôn ném `AccessControlException` trong hành vi được mô tả cho JDK 24+.
- `Policy.setPolicy` ném `UnsupportedOperationException`.
- Các phương thức `SecurityManager.check...` luôn ném `SecurityException` theo hành vi JDK 24+.
- Các system/security properties dành riêng cho Security Manager bị bỏ qua; system policy file `$JAVA_HOME/conf/security/java.policy` bị loại bỏ.

Vì API có hành vi khác nhau tùy method, không nên suy luận rằng mọi method trong `java.security` đều trở thành no-op hoặc mọi method đều ném cùng một exception. Hãy kiểm tra đúng API mà ứng dụng đang gọi.

### 2.5 Bảng so sánh nhanh

| Dòng JDK | Trạng thái | Ý nghĩa với ứng dụng |
|---|---|---|
| JDK 8–16 | Có thể bật và dùng Security Manager theo mô hình legacy. | Policy và custom manager có thể kiểm soát một số thao tác Java API. |
| JDK 17 | Deprecated for removal; cảnh báo khi bật/cài đặt. | Bắt đầu kiểm kê và lên kế hoạch migration. |
| JDK 18–23 | Cài đặt động bị chặn mặc định; `=allow` có thể tạm mở lại. | Dùng `disallow` để phát hiện dependency; chỉ giữ opt-in trong thời gian chuyển đổi. |
| JDK 24+ | Security Manager permanently disabled. | Không thể bật; API còn lại không cung cấp sandbox Security Manager. |

Lịch sử này là hành vi của OpenJDK/JDK tương ứng; vendor có thể backport thay đổi hoặc phát hành build có khác biệt. Khi chẩn đoán production, ghi rõ vendor, version và build number.

## 3. Vì sao Security Manager bị loại bỏ?

### 3.1 Chi phí phức tạp và khó duy trì

Security Manager có phạm vi rộng, nhiều permission type, policy syntax và các điểm kiểm tra xuyên suốt thư viện JDK. Mỗi thay đổi API hoặc thư viện có thể cần xem xét tác động đến permission checks. Cơ chế cũng khó giải thích và cấu hình đúng trong ứng dụng có nhiều class loader, thư viện và privileged blocks.

### 3.2 Hiệu quả bảo vệ không còn phù hợp với kỳ vọng hiện đại

Security Manager không phải ranh giới bảo mật hoàn chỉnh cho code thù địch. Nó không giải quyết mọi lỗ hổng trong JVM, native code, kernel, side-channel hoặc lỗi logic của ứng dụng. Một số API không có permission checks tương ứng, trong khi native code có thể hoạt động bên dưới các kiểm tra Java.

### 3.3 Không có replacement API trong JDK

JEP 411 và tài liệu migration nêu rõ không có API trong JDK thay thế trực tiếp Security Manager. Thay vì xây lại sandbox permission-based trong Java, kiến trúc mới nên cô lập code không tin cậy bằng ranh giới process và OS/container/VM, đồng thời giảm quyền mà process đó nhận được.

Điều này không có nghĩa Java security nói chung bị tắt. TLS, JSSE, cryptographic providers, keystore, certificate validation, authentication APIs và các tính năng bảo mật khác của JDK vẫn tiếp tục tồn tại theo phiên bản và cấu hình tương ứng. Phần bị loại bỏ là cơ chế Security Manager kiểm soát permission của code đang chạy trong JVM.

## 4. Những API và cấu hình cần tìm khi migration

### 4.1 Tìm dấu vết trong source code

Tìm các tên API và pattern sau trong code ứng dụng, test, plugin framework và thư viện nội bộ:

```text
java.lang.SecurityManager
System.setSecurityManager
System.getSecurityManager
checkPermission
checkRead / checkWrite / checkConnect / checkExec
java.security.Policy
Policy.setPolicy
AccessController
AccessControlContext
ProtectionDomain
PrivilegedAction / PrivilegedExceptionAction
```

Không phải mọi lần xuất hiện đều có nghĩa ứng dụng cần Security Manager. Có thể code chỉ giữ tương thích với môi trường cũ, hoặc một thư viện gọi `doPrivileged` mà không dựa vào Security Manager để thực thi logic chính. Cần phân loại từng call site.

### 4.2 Kiểm tra startup scripts và deployment config

Tìm các JVM options và file cấu hình:

```text
-Djava.security.manager
-Djava.security.manager=allow
-Djava.security.manager=disallow
-Djava.security.policy
-Djava.security.properties
java.policy
java.security
```

Kiểm tra Dockerfile, entrypoint, systemd unit, shell script, Helm values, Kubernetes manifests, CI/CD variables và cấu hình runtime. Một ứng dụng có thể không gọi `setSecurityManager` trong source nhưng vẫn bật manager bằng JVM option hoặc được cấu hình policy qua file bên ngoài.

### 4.3 Kiểm tra dependency và bytecode

Thư viện có thể cài Security Manager hoặc gọi API liên quan từ code đã biên dịch. Dùng `jdeprscan` trên JDK 17–23 để tìm các API deprecated for removal:

```bash
jdeprscan --for-removal --class-path "libs/*" app.jar
```

Ví dụ này minh họa cách chạy; class path và cú pháp cần điều chỉnh theo artifact thực tế. Có thể chạy trên JAR ứng dụng và các dependency liên quan. Công cụ tĩnh không phát hiện mọi hành vi reflection, cấu hình runtime hoặc code được tải động.

Kết hợp:

- Search source và build scripts.
- Scan bytecode bằng `jdeprscan`.
- Kiểm tra dependency tree/SBOM.
- Chạy integration test trên JDK 17–23 với `-Djava.security.manager=disallow`.
- Chạy compatibility test trên JDK 24+.
- Theo dõi warning, exception và code path khi plugin được nạp/chạy.

### 4.4 Phân loại dependency

| Pattern | Rủi ro khi chuyển JDK 24+ | Việc cần làm |
|---|---|---|
| Chỉ gọi `System.getSecurityManager()` rồi kiểm tra `null` | Có thể tiếp tục chạy nhưng nhánh manager luôn không hoạt động. | Xác định nhánh bảo vệ có còn cần thiết không; chuyển policy sang boundary bên ngoài. |
| Chỉ gọi `AccessController.doPrivileged` để tương thích | Action chạy trực tiếp khi Security Manager bị disable. | Kiểm tra action có dựa vào permission boundary hay không; loại bỏ API legacy khi phù hợp. |
| Gọi `System.setSecurityManager` | JDK 24+ ném `UnsupportedOperationException`; startup option bật manager gây JVM initialization error. | Loại bỏ cài đặt manager và thiết kế isolation ngoài JVM. |
| Gọi `AccessController.checkPermission` để thực thi policy riêng | Có thể luôn ném `AccessControlException` trên JDK 24+. | Thay bằng authorization logic rõ ràng trong ứng dụng hoặc service boundary. |
| Gọi `Policy.setPolicy` hoặc custom Policy | Không còn hoạt động như mô hình cũ; `setPolicy` ném `UnsupportedOperationException`. | Chuyển policy sang hệ thống authorization/configuration riêng. |
| Custom `SecurityManager` override `check...` | Không thể cài; không còn hook runtime tương đương. | Tách plugin/process và giới hạn bằng OS/container/VM. |

## 5. Lựa chọn cô lập ngoài JVM

### 5.1 Tách process và tách JVM

Nếu plugin hoặc script không tin cậy xử lý dữ liệu nhạy cảm, chạy chúng trong process/JVM riêng. Process riêng tạo không gian địa chỉ, heap, thread và lifecycle riêng; nhưng process riêng trên cùng user và cùng OS vẫn có thể truy cập tài nguyên theo quyền hệ điều hành.

Do đó, tách JVM là bước đầu, chưa phải ranh giới bảo mật đủ mạnh. Hãy chạy process bằng OS identity riêng, chỉ mount những file cần thiết và giới hạn network/filesystem/syscalls theo policy của nền tảng.

### 5.2 Container và cgroup

Container có thể cung cấp:

- Namespace để cô lập một số góc nhìn process, mount, network và user.
- Cgroup để giới hạn CPU, memory và số task/PID.
- Filesystem view riêng và mount allowlist.
- Network policy/namespace và port exposure có kiểm soát.
- Capability set và seccomp profile để giảm quyền kernel.

Container dùng chung kernel với host. Vì vậy, nó không tương đương một máy ảo có kernel riêng và không nên được coi là ranh giới duy nhất cho workload có mức thù địch cao. Cần cấu hình không privileged, drop capabilities, filesystem read-only khi có thể, giới hạn syscall, cập nhật kernel/runtime và giảm bề mặt attack.

### 5.3 OS sandbox: seccomp, AppArmor và SELinux

Trên Linux:

- **seccomp** lọc syscall mà process được phép gọi; có thể chặn syscall không cần thiết.
- **AppArmor** áp dụng profile giới hạn file, capability và một số hành vi process theo policy.
- **SELinux** dùng mandatory access control labels/type enforcement để giới hạn tương tác giữa process và tài nguyên.

Các cơ chế này hoạt động ở lớp OS, độc lập với Java permission model. Cần dùng profile tối thiểu phù hợp ứng dụng; một profile quá rộng không tạo isolation đáng kể, còn profile quá chặt có thể làm ứng dụng không khởi động hoặc mất chức năng.

### 5.4 VM hoặc microVM

Hypervisor/VM cung cấp kernel và guest OS riêng, tạo boundary mạnh hơn container trong nhiều mô hình threat. MicroVM có thể giảm footprint/boot time so với VM truyền thống nhưng vẫn cần hardening, cập nhật guest và quản lý virtual devices.

VM phù hợp hơn khi chạy code có mức rủi ro cao, cần kernel riêng hoặc cần boundary giữa tenant. Nó có chi phí vận hành, memory, startup và observability lớn hơn container.

### 5.5 Brokered capability/API

Thay vì cho plugin quyền truy cập file/network trực tiếp, ứng dụng host có thể cung cấp một API hẹp:

- `readReport(reportId)` thay vì cấp quyền đọc toàn bộ filesystem.
- `sendNotification(destinationId, payload)` thay vì cấp socket tùy ý.
- `queryCustomer(customerId)` thay vì truyền database credential.

Host kiểm tra identity, input, authorization, quota và audit trước khi thực hiện thao tác. Đây là cách áp dụng least privilege ở tầng nghiệp vụ. Plugin chỉ nhận dữ liệu và thao tác cần thiết, không nhận credential hoặc handle có quyền rộng.

## 6. Chọn boundary theo mức rủi ro

### 6.1 Ma trận lựa chọn

| Mức tin cậy/workload | Hướng kiến trúc thường phù hợp | Giới hạn cần nhớ |
|---|---|---|
| Code nội bộ đã kiểm soát | JVM/process hiện tại, module/API boundaries và least privilege ở tầng ứng dụng. | Không coi package/module là sandbox cho code thù địch. |
| Plugin bên thứ ba có kiểm soát | Process/JVM riêng, OS user riêng, container/cgroup, network/filesystem allowlist và broker API. | Container vẫn chia sẻ kernel; cần hardening. |
| Plugin do người dùng cung cấp | Process/container riêng cho từng tenant hoặc nhóm tin cậy, resource quota, seccomp/AppArmor/SELinux và egress policy. | Tránh chia sẻ secret, writable mounts và host socket. |
| Code thực sự thù địch hoặc tenant có rủi ro cao | VM/microVM hoặc sandbox chuyên dụng với boundary kernel riêng, brokered I/O và giám sát. | Cần threat model và vận hành chuyên biệt. |

Không có một lựa chọn duy nhất đúng cho mọi workload. Quyết định dựa trên threat model, mức nhạy cảm dữ liệu, quyền cần cấp, khả năng chấp nhận shared kernel và chi phí vận hành.

### 6.2 Không dùng ClassLoader làm security boundary

ClassLoader giúp định danh/nạp class, tránh một số xung đột namespace và hỗ trợ plugin lifecycle. Nó không tự giới hạn quyền OS của class. Khi Security Manager bị disable, tạo class loader riêng không ngăn plugin đọc file mà process có quyền đọc, mở socket hoặc gọi native code.

### 6.3 Java Module System không phải sandbox

JPMS kiểm soát module readability, package exports/opens và encapsulation. Nó giúp giảm truy cập tới implementation nội bộ trong mô hình module, nhưng không thay thế OS access control. Một module được phép chạy trong process vẫn có quyền của process đó.

### 6.4 Java agent và bytecode instrumentation

Java agent có thể instrument hoặc transform bytecode để ghi log, chặn một số API hoặc áp dụng policy ứng dụng. Nhưng agent chạy trong cùng process và chịu ảnh hưởng của cùng JVM/runtime. Native code, reflection, attach mechanism, lỗ hổng JVM và đường gọi API không được instrument có thể làm mất hiệu lực của policy.

Agent hữu ích cho observability, compatibility shim hoặc kiểm soát chức năng cụ thể trong môi trường tin cậy. Không coi agent đơn lẻ là sandbox cho code thù địch.

## 7. Mẫu kiến trúc plugin sau Security Manager

### 7.1 Mô hình host và worker process

Một mô hình phổ biến là host process giữ dữ liệu nhạy cảm và điều phối tác vụ; worker process thực thi plugin với quyền hạn chế. Hai bên giao tiếp qua IPC có schema rõ ràng.

```mermaid
flowchart LR
    U[Người dùng / request] --> H[Host service]
    H --> A[Authentication + authorization]
    A --> B[Broker API / validated input]
    B --> W[Worker JVM trong sandbox]
    W --> R[Result qua IPC]
    R --> V[Host kiểm tra kết quả]
    V --> O[Response]
    W -. bị giới hạn bởi .-> S[OS user, cgroup, seccomp, filesystem/network policy]
```

Host không truyền database password, cloud credential hoặc file descriptor có quyền rộng cho worker. Worker chỉ nhận input tối thiểu và trả kết quả qua giao thức được kiểm tra.

### 7.2 Thiết kế IPC

Giao thức IPC nên có:

- Schema version và giới hạn kích thước message.
- Timeout và cancellation.
- Authentication giữa host và worker nếu IPC đi qua socket.
- Validation cho mọi input và output.
- Giới hạn request rate/concurrency.
- Audit identity, plugin version và request ID.
- Quy tắc xử lý worker crash, restart và partial result.

Không nhận serialized Java object tùy ý từ plugin không tin cậy nếu có thể dùng JSON, Protocol Buffers hoặc schema định dạng đơn giản. Tránh deserialization gadget và giới hạn class/type được phép.

### 7.3 Quản lý tài nguyên worker

Worker cần giới hạn:

- CPU quota và thời gian chạy tối đa.
- Memory limit và swap policy phù hợp.
- Số process/thread/PID.
- File descriptors và số kết nối.
- Disk quota, temporary storage và log volume.
- Network egress, DNS và destination allowlist.
- Số lần restart và tổng concurrency.

Khi worker vượt limit, host cần timeout/cancel/restart theo chính sách. Không để một plugin giữ vô hạn worker slot hoặc làm cạn tài nguyên host.

## 8. Quy trình migration khỏi Security Manager

### 8.1 Bước 1: kiểm kê

1. Ghi lại JDK vendor, version và build của từng môi trường.
2. Kiểm tra command line, startup scripts, container image và system properties.
3. Tìm custom `SecurityManager`, `System.setSecurityManager`, `Policy`, `AccessController` và `AccessControlContext`.
4. Tìm policy file và permission grants.
5. Kiểm tra thư viện/plugin framework và dependency đã biên dịch.
6. Ghi lại thao tác tài nguyên mà policy cũ đang cố kiểm soát: file, network, process, property, native library.

### 8.2 Bước 2: phân loại mục đích

Mỗi usage thuộc một trong các nhóm:

- **Runtime permission sandbox:** ngăn plugin truy cập tài nguyên trực tiếp.
- **Authorization nghiệp vụ:** quyết định user/plugin có được đọc/sửa một record hay gọi một chức năng không.
- **API interception:** chặn hoặc quan sát một lời gọi Java API.
- **Compatibility-only:** thư viện gọi `getSecurityManager` hoặc `doPrivileged` để hỗ trợ môi trường cũ.

Mỗi nhóm có hướng thay thế khác nhau. Authorization nghiệp vụ nên nằm trong host/service; sandbox tài nguyên cần OS boundary; instrumentation có thể dùng agent nếu threat model cho phép; compatibility-only có thể được loại bỏ sau kiểm thử.

### 8.3 Bước 3: thử nghiệm trên JDK 17–23

Trên runtime phù hợp, chạy ứng dụng với cảnh báo deprecation và với:

```bash
java -Djava.security.manager=disallow -jar app.jar
```

Kiểm tra startup, plugin load, file/network access và error handling. Nếu ứng dụng chỉ chạy khi thêm `=allow`, ghi nhận đây là dependency cần loại bỏ trước JDK 24.

### 8.4 Bước 4: scan và test trên JDK 24+

- Chạy `jdeprscan --for-removal` trên JDK 17–23 để phát hiện API deprecated for removal.
- Chạy integration/system tests trên JDK 24 trở lên.
- Kiểm tra startup option; loại bỏ `-Djava.security.manager` và policy config cũ.
- Theo dõi `UnsupportedOperationException`, `AccessControlException` và nhánh code trước đây phụ thuộc `getSecurityManager()`.
- Xác minh các quyền file/network/process đã được chuyển sang OS/container policy hoặc broker API.

### 8.5 Bước 5: thiết kế boundary mới

1. Viết threat model: ai cung cấp code, code có thể truy cập dữ liệu gì và hậu quả khi bị compromise.
2. Tách untrusted code ra process riêng.
3. Chạy dưới OS identity không đặc quyền.
4. Dùng filesystem mount tối thiểu, read-only mặc định và thư mục tạm riêng.
5. Giới hạn CPU, memory, PID và file descriptors.
6. Áp dụng network egress policy, seccomp và AppArmor/SELinux khi phù hợp.
7. Dùng broker API để cung cấp chức năng có kiểm tra.
8. Giám sát process, syscall-denial, network và resource exhaustion.
9. Kiểm thử cả đường thành công lẫn hành vi vượt quyền.

### 8.6 Bước 6: loại bỏ compatibility layer

Sau khi xác nhận không còn consumer cần Security Manager:

- Xóa custom SecurityManager subclass.
- Xóa `System.setSecurityManager` và logic bật manager.
- Loại bỏ policy file/property không còn được dùng.
- Thay `AccessController.checkPermission` bằng authorization logic rõ ràng nếu thực sự cần.
- Loại bỏ `doPrivileged` wrapper chỉ còn mang tính legacy, sau khi kiểm tra tác động tương thích.
- Cập nhật tài liệu vận hành, startup scripts và test matrix.

Không xóa `doPrivileged` hàng loạt mà không xem xét. Một số thư viện cần tương thích với JDK cũ hoặc dùng wrapper cho nhiều runtime; cần đánh giá behavior theo version và API cụ thể.

## 9. Ví dụ kiểm tra tương thích

### 9.1 Phát hiện cài Security Manager động

```java
public final class LegacyBootstrap {
    public static void main(String[] args) {
        if (System.getSecurityManager() == null) {
            System.setSecurityManager(new SecurityManager());
        }
        startApplication();
    }

    private static void startApplication() {
        System.out.println("Application started");
    }
}
```

Hành vi theo dòng JDK:

- JDK 17: có thể cài đặt nhưng phát cảnh báo deprecation.
- JDK 18–23: mặc định ném `UnsupportedOperationException`; `-Djava.security.manager=allow` có thể tạm cho phép cài động.
- JDK 24+: ném `UnsupportedOperationException` vô điều kiện; startup flag cho phép/bật manager làm JVM initialization thất bại.

Đoạn code này chỉ minh họa dependency legacy, không phải mẫu triển khai mới.

### 9.2 Test mode disallow

```bash
java -Djava.security.manager=disallow -jar app.jar
```

Trên JDK 17–23, test này giúp phát hiện code cài Security Manager động. Trên JDK 24+, Security Manager đã permanently disabled; kiểm thử chính nên tập trung vào các API và startup options mà ứng dụng còn sử dụng.

### 9.3 Scan API deprecated for removal

```bash
jdeprscan --for-removal app.jar
```

Có thể cung cấp class path khi ứng dụng cần dependency ngoài JDK. `jdeprscan` phân tích bytecode tĩnh; nó không chứng minh code path được chạy hay không và có thể bỏ sót reflection/string-based configuration. Kết quả phải được kết hợp với source search và runtime tests.

## 10. Các lớp bảo vệ cần phối hợp

Security Manager từng tập trung vào một số permission checks trong Java runtime. Khi chuyển sang isolation ngoài JVM, cần phối hợp nhiều lớp:

| Lớp | Mục tiêu | Ví dụ kiểm soát |
|---|---|---|
| Identity | Xác định process chạy dưới quyền ai. | UID/GID riêng, service account không đặc quyền. |
| Filesystem | Giảm dữ liệu và file có thể truy cập. | Read-only root, mount allowlist, thư mục tạm riêng, file permissions. |
| Network | Giới hạn kết nối vào/ra. | Network namespace, firewall, egress allowlist, DNS policy. |
| Syscall/kernel | Giảm bề mặt kernel có thể gọi. | seccomp, AppArmor, SELinux, capability dropping. |
| Resource | Ngăn exhaustion và noisy neighbor. | cgroup CPU/memory/pids, ulimit, disk quota, timeout. |
| Application API | Chỉ cung cấp thao tác nghiệp vụ cần thiết. | Broker API, authorization, schema validation. |
| Supply chain | Giảm nguy cơ từ artifact/dependency. | Dependency scanning, signature/provenance, patching. |
| Observability | Phát hiện hành vi bất thường. | Audit log, process metrics, syscall/network telemetry. |

Không một lớp nào thay thế toàn bộ lớp khác. Ví dụ, cgroup memory limit không ngăn đọc secret; filesystem read-only không ngăn kết nối mạng; network policy không chặn CPU exhaustion. Cần kết hợp theo threat model.

## 11. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| JDK 17 đã xóa Security Manager. | JDK 17 chỉ deprecate for removal; cơ chế còn hoạt động nhưng có warning. |
| JDK 18–23 không thể dùng Security Manager trong bất kỳ trường hợp nào. | Dynamic installation bị chặn mặc định; `-Djava.security.manager=allow` có thể tạm cho phép trong giai đoạn này. |
| `-Djava.security.manager=allow` tiếp tục hoạt động trên JDK 24. | JDK 24 permanently disables; option cố bật/cho phép manager gây lỗi khởi tạo JVM. |
| JDK 24 chỉ bỏ warning. | Không thể enable manager; `setSecurityManager` ném `UnsupportedOperationException`. |
| Mọi API `java.security` bị xóa trong JDK 24. | Nhiều API vẫn hiện diện nhưng hành vi thay đổi; API Security Manager dự kiến được gỡ trong JDK tương lai. |
| Security Manager là firewall cho mọi thao tác. | Nó chỉ kiểm tra các thao tác Java API có permission checks và không phải sandbox hoàn chỉnh. |
| ClassLoader riêng cách ly plugin an toàn. | ClassLoader không giới hạn quyền OS của process. |
| JPMS module boundary là sandbox. | Module system kiểm soát readability/encapsulation, không thay thế process/OS isolation. |
| Java agent có thể thay Security Manager hoàn toàn. | Agent có thể instrument một số call site nhưng không tạo boundary mạnh cho code thù địch. |
| Container luôn cô lập mạnh như VM. | Container thường chia sẻ kernel; workload rủi ro cao có thể cần VM/microVM hoặc sandbox chuyên dụng. |
| JDK 24 disable Security Manager nghĩa Java không còn bảo mật. | TLS, crypto, keystore và nhiều API bảo mật khác vẫn tồn tại; chỉ Security Manager bị disable. |
| Chỉ cần xóa `setSecurityManager` là migration xong. | Cần thay policy, permission boundary, startup config, plugin architecture và test hành vi thực tế. |

## 12. Checklist migration và vận hành

### Kiểm kê

- [ ] Ghi nhận JDK vendor/version/build trên tất cả môi trường.
- [ ] Tìm `System.setSecurityManager`, `getSecurityManager`, custom SecurityManager và `checkPermission`.
- [ ] Tìm `AccessController`, `AccessControlContext`, `Policy` và `ProtectionDomain`.
- [ ] Tìm `java.security.manager`, `java.security.policy` và policy files.
- [ ] Kiểm tra dependency, plugin framework, agent và code tải động.
- [ ] Ghi lại từng permission cũ đang bảo vệ tài nguyên nào.

### Thay thế

- [ ] Xác định code nào thực sự không tin cậy và dữ liệu nào cần bảo vệ.
- [ ] Chuyển untrusted code sang process/JVM riêng.
- [ ] Chạy worker dưới OS identity không đặc quyền.
- [ ] Giới hạn filesystem, network, syscall và resource.
- [ ] Dùng broker API cho thao tác nghiệp vụ cần cấp quyền.
- [ ] Chọn container hay VM/microVM theo threat model.
- [ ] Không coi ClassLoader, JPMS hoặc agent đơn lẻ là sandbox.

### Kiểm thử

- [ ] Chạy test trên JDK 17 để thấy deprecation warnings.
- [ ] Chạy test trên JDK 18–23 với `-Djava.security.manager=disallow`.
- [ ] Chạy `jdeprscan --for-removal` trên bytecode ứng dụng/dependency.
- [ ] Chạy integration test trên JDK 24+ không có Security Manager flags/policy cũ.
- [ ] Kiểm tra startup, plugin loading, file/network access, worker crash và timeout.
- [ ] Kiểm thử hành vi vượt quyền và xác minh OS/container boundary thực sự chặn.
- [ ] Ghi nhận log/audit và cảnh báo khi worker vượt quota hoặc truy cập bị từ chối.

## 13. Tài liệu tham khảo

- [JEP 411: Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411) — lý do deprecate, warning và giai đoạn chuyển tiếp.
- [JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — thay đổi hành vi từ JDK 24.
- [The Security Manager Is Permanently Disabled (Java SE 24)](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html) — chi tiết API, startup options và migration.
- [Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/25/migrate/migrating-jdk-8-later-jdk-releases.html) — hướng dẫn tương thích và kế hoạch loại bỏ Security Manager.
- [Secure Coding Guidelines for Java SE](https://www.oracle.com/java/technologies/javase/seccodeguide.html) — hướng dẫn access control và khuyến nghị cô lập code không tin cậy.

## 14. Những điểm cần ghi nhớ

- Security Manager là permission-based runtime access control dựa trên `Permission`, `Policy`, `ProtectionDomain`, `AccessControlContext` và stack inspection.
- JDK 17 deprecate Security Manager for removal theo JEP 411 và phát warning khi được bật/cài đặt.
- JDK 18–23 chặn cài đặt động mặc định; `-Djava.security.manager=allow` chỉ là opt-in chuyển tiếp.
- JDK 24 permanently disables Security Manager theo JEP 486; không thể bật lúc startup hoặc cài đặt lúc runtime.
- JDK 24+ trả `null` từ `System.getSecurityManager`; `setSecurityManager` ném `UnsupportedOperationException`; một số API Security Manager khác thay đổi behavior cụ thể.
- Không có API JDK thay thế trực tiếp Security Manager. TLS, cryptography và các tính năng Java security khác vẫn tồn tại.
- ClassLoader và JPMS không phải sandbox; Java agent cũng không tạo boundary mạnh cho code thù địch.
- Tách process/JVM là bước đầu; cần OS identity, filesystem/network restrictions, cgroup, seccomp và AppArmor/SELinux theo threat model.
- Container chia sẻ kernel; VM/microVM có thể phù hợp hơn khi cần kernel boundary riêng.
- Dùng brokered API và least privilege để worker chỉ nhận thao tác/dữ liệu tối thiểu.
- Migration phải kiểm kê source, dependency, startup flags, policy file và test trên nhiều dòng JDK.

Khi nâng cấp từ JDK cũ, hãy xem Security Manager như một dependency kiến trúc cần được thay thế có chủ đích. JDK 17 và JDK 18–23 cung cấp giai đoạn cảnh báo/kiểm thử để phát hiện code legacy; JDK 24+ không còn thực thi sandbox Security Manager. Với plugin hoặc code không tin cậy, chuyển ranh giới bảo vệ ra khỏi JVM bằng process isolation, OS/container/VM controls và broker API. Cách này đặt quyền truy cập tại lớp có thể thực sự giới hạn process, đồng thời giữ cho host application và dữ liệu nhạy cảm nằm ngoài worker không tin cậy.
