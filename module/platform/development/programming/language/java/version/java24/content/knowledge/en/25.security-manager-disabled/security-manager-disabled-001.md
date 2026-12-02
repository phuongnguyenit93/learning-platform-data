# JEP 486: Security Manager bị vô hiệu hóa vĩnh viễn trong Java 24

## 1. Điều gì thay đổi, và điều gì vẫn đúng trên JDK hiện nay?

**Java Security Manager** từng là cơ chế cho phép một ứng dụng Java kiểm tra quyền của code trước khi thực hiện các thao tác nhạy cảm, chẳng hạn đọc file, mở kết nối mạng, gọi `System.exit` hoặc nạp thư viện. Các chương trình có thể viết `SecurityManager` riêng, sử dụng `java.policy` và `java.security.Permission` để cố gắng chạy các đoạn mã có mức độ tin cậy khác nhau **trong cùng một JVM**.

Kể từ **JDK 24**, mô hình này **không còn hoạt động**. **JEP 486 — Permanently Disable the Security Manager** quyết định **vô hiệu hóa vĩnh viễn** Security Manager: không thể bật ở JVM startup và cũng không thể cài một manager mới bằng Java code lúc chạy. Những lớp liên quan vẫn còn trong một số bản JDK để hỗ trợ tương thích nhị phân hoặc chuyển đổi nguồn, nhưng **không còn thực hiện chức năng sandbox như trước**.

Đây là bài học **“JEP 486: Security Manager bị vô hiệu hóa vĩnh viễn trong Java 24”** thuộc chương **Security Manager bị vô hiệu hóa** của module **JAVA_VERSION_JAVA24**. Mục tiêu của bài là nhận diện chính xác thay đổi trong Java 24, tránh những mẹo bảo mật đã lỗi thời và lựa chọn **mô hình bảo vệ còn hiệu lực** khi phát triển trên các JDK mới.

> **Tình trạng cập nhật đến 29/11/2026:** **JDK 24, 25, 26 và 27** đều **không thể kích hoạt Security Manager**. Trên **JDK 27**, các lớp như `java.lang.SecurityManager`, `AccessController` và `Policy` **vẫn có thể xuất hiện trong API**, nhưng đã **deprecated for removal** và không còn cung cấp hệ thống kiểm soát quyền cũ. Tài liệu Oracle/JEP 486 nói chúng sẽ bị loại bỏ ở **một bản JDK trong tương lai**, chưa nên gán một phiên bản phát hành cụ thể khi chưa có bằng chứng. Không khuyến nghị dùng Java 17–23 hay chuyển sang bản JDK cũ chỉ để khôi phục sandbox này.

| Mốc | Trạng thái | Hàm ý với dự án mới |
| --- | --- | --- |
| JDK 17 — **JEP 411** | Security Manager cùng API liên quan **deprecated for removal** | Mốc lịch sử để hiểu quá trình chuyển đổi, **không** phải lựa chọn sandbox mới |
| **JDK 24 — JEP 486** | **Vô hiệu hóa vĩnh viễn**; cố bật lúc khởi động sẽ lỗi | Di trú hoàn toàn khỏi policy/security checks cũ |
| **JDK 25–27** | Tiếp tục bị vô hiệu hóa; nhiều APIs còn tồn tại nhưng mất tác dụng hoặc ném exception | Dùng quyền hệ điều hành, cách ly tiến trình, kiểm tra phân quyền ứng dụng và các API bảo mật hiện hành |
| JDK sau này | **Dự kiến loại bỏ API Security Manager** | Tránh thêm source dependency mới vào các API `forRemoval=true` |

**Quan trọng:** Không còn Security Manager **không đồng nghĩa Java mất các cơ chế bảo mật khác**. TLS/JSSE, JCA/JCE, xác thực, chứng chỉ, keystore, module encapsulation và **quyền của hệ điều hành** vẫn có vai trò riêng. JEP 486 loại bỏ **một cơ chế sandbox tùy chọn ở cấp Java code**, không hủy bỏ toàn bộ bảo mật của JVM.

Nguồn nền tảng: [JEP 486](https://openjdk.org/jeps/486), [Oracle JDK 24 — Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html), [Oracle JDK 27 — Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html), [JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html).

## 2. Vì sao Security Manager từng được dùng và tại sao cần từ bỏ?

### 2.1. Mô hình lịch sử — chỉ để nhận diện code cũ

Trước Java 24, một ứng dụng có thể dùng một hoặc nhiều phần của hệ thống sau:

```text
Trusted application JVM
  ├── Code từ JAR/thư viện/plugins có mức tin cậy khác nhau
  ├── Java SecurityManager / AccessController
  ├── ProtectionDomain / Permission / Policy
  └── java.policy: grant / deny theo code source, signer...
                         ↓
             Quyết định cho phép thao tác Java nhạy cảm
```

Một số ứng dụng cũ dùng nó để giới hạn **untrusted plugins**, ứng dụng Java Web Start lịch sử, RMI remote code, lớp kiểm tra `RuntimePermission` hoặc chặn `System.exit` khi nhúng Java code. Đây **không còn là mô hình sandbox được JDK hỗ trợ**. Nêu ra để kiểm tra các phụ thuộc còn sót, **không** để khuyên xây policy file hoặc CustomSecurityManager mới.

### 2.2. Khó bảo đảm một sandbox an toàn và hiệu quả

JEP 411/JEP 486 nêu Security Manager là một cơ chế khó bảo trì, ít được sử dụng để bảo vệ ứng dụng server hiện đại, yêu cầu những phần lớn của JDK cùng tham gia các kiểm tra quyền, và không còn đáp ứng tốt các mô hình mã không tin cậy. Bản thân khả năng code vẫn có thể gọi JNI/native, lỗi thư viện hoặc đường thực thi phức tạp khiến việc quản lý sandbox trong một JVM trở nên đặc biệt khó khăn.

Mô hình bảo vệ hiện hành nên tách:

- **Độ tin cậy của process:** hạn chế file, network, quyền người dùng và tài nguyên bằng OS/container/VM.
- **Xác thực và phân quyền nghiệp vụ:** kiểm soát user/service/tenant ở API và service layer.
- **Integrity của runtime:** dùng JPMS access controls, giới hạn native access, hạn chế reflection/agent theo chính sách JVM phù hợp.
- **Quản lý supply chain:** ký artifact, kiểm tra dependencies, cập nhật bản vá, tránh đưa code không đáng tin vào cùng process.

**Không có “Security Manager phiên bản 2” trong Java 24–27 thay thế toàn bộ mô hình cũ**. Mỗi nhu cầu cần giải pháp phù hợp với ranh giới bảo vệ của nó.

## 3. Không thể bật Security Manager bằng JVM flag nữa

### 3.1. Các lệnh sau là ví dụ lỗi — **không dùng trong production**

Trên JDK 24+, mỗi lệnh sau đều **cố cho phép hoặc bật Security Manager** và khiến JVM **không khởi tạo được**:

```bash
# CÁC LỆNH CỐ Ý SAI — chỉ để nhận diện startup config cũ:
java -Djava.security.manager -version
java -Djava.security.manager=allow -version
java -Djava.security.manager=default -version
java -Djava.security.manager=com.example.CustomSecurityManager -version
```

Theo tài liệu Oracle, dạng giá trị rỗng như `-Djava.security.manager=""` cũng là yêu cầu bật và bị từ chối. JVM báo lỗi kiểu:

```text
Error occurred during initialization of VM
java.lang.Error: A command line option has attempted to allow or enable the
Security Manager. Enabling a Security Manager is not supported.
```

Thông báo có thể khác đôi chút theo bản build/JDK; điểm cốt lõi là **lỗi xảy ra trước `main()`**. Do vậy application logger, dependency injection, telemetry hoặc exception handler trong `main` không thể khắc phục. Hãy kiểm tra **process stderr, launcher script, biến môi trường và JVM args**.

`-Djava.security.manager=disallow` từng được dùng để ép không cho bật Security Manager khi kiểm thử trước Java 24. Trên các JDK hiện đại, cơ chế đã **bị vô hiệu hóa cố định**; **không cần giữ cờ `disallow`** trong thiết kế mới, và nó **không tạo thêm một lớp sandbox**. Ưu tiên **xóa tất cả cấu hình legacy** liên quan khỏi môi trường khởi chạy.

### 3.2. Tìm JVM flag bị tiêm từ nơi khác

Một source file có thể không hề nhắc Security Manager nhưng sản phẩm vẫn không khởi động vì:

- Docker ENTRYPOINT, Kubernetes manifests, Helm values, JVM startup shell scripts hoặc systemd service.
- Biến môi trường `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, `_JAVA_OPTIONS` trong môi trường triển khai.
- Maven Surefire/Failsafe, Gradle test task, application server/launcher và test harness.
- Config flags của thư viện ứng dụng cũ, legacy plugins hoặc tài liệu vận hành được sao chép từ bản JDK trước.

**Khuyến nghị:** lưu lại **effective JVM command line** và giá trị biến môi trường trong CI có kiểm soát, không in secret/token. Chỉ xóa cờ gây lỗi từ **đúng nguồn cấu hình**, không sửa thủ công bản JDK hoặc security properties để tìm cách bật lại.

### 3.3. Đừng dùng policy file để “cấp hết quyền”

`$JAVA_HOME/conf/security/java.policy` đã bị **loại khỏi JDK 24**. Property `java.security.policy` và nhiều thuộc tính policy-specific **không được hỗ trợ/được bỏ qua**. Ví dụ:

```bash
# KHÔNG CÒN GIẢI PHÁP HỢP LỆ:
java -Djava.security.policy=/path/to/legacy.policy -jar app.jar
```

Ngay cả một policy có `grant { permission java.security.AllPermission; };` cũng **không thể kích hoạt lại** Security Manager. Nếu chương trình đọc file thành công, đó là kết quả **quyền OS và logic ứng dụng**, **không phải** vì `java.policy` đã cấp quyền.

**Không nhầm `java.policy` với `conf/security/java.security`.** File `java.security` vẫn có những security properties và cấu hình providers/thuật toán quan trọng; chỉ những trường **gắn riêng Security Manager** bị vô hiệu hóa. Không xóa toàn bộ `java.security` khi di trú.

## 4. API còn tồn tại nhưng không còn ý nghĩa như trước

### 4.1. Bảng tác động JEP 486 trên JDK 24–27

| API cũ | Hành vi hiện nay | Hệ quả |
| --- | --- | --- |
| `System.getSecurityManager()` | **Luôn trả `null`** | Nhánh `if (sm != null)` không còn chạy; không coi đó là xác nhận hệ thống an toàn |
| `System.setSecurityManager(...)` | **Luôn ném `UnsupportedOperationException`**, kể cả cố đặt manager tùy chỉnh | Không có đường cài sandbox ở runtime |
| `AccessController.doPrivileged(...)` | **Chạy action trực tiếp**, như khi không có manager | Không còn nâng quyền/chuyển ngữ cảnh kiểm tra quyền; nên loại bỏ khi refactor |
| `AccessController.checkPermission(...)` | **Luôn ném `AccessControlException`** | Không được dùng làm bộ phân quyền nghiệp vụ mới |
| `AccessController.getContext()` | Trả `AccessControlContext` không cấp permissions | Lấy context không làm các permission checks hoạt động |
| `AccessControlContext.checkPermission(...)` | **Luôn ném `SecurityException`** | Các custom permission checks dựa vào ACC không thể dùng như trước |
| `SecurityManager.check*` | **Luôn ném `SecurityException`**; `checkPermission` thường là `AccessControlException` | Không được gọi trực tiếp để ra quyết định bảo mật |
| `Policy.getPolicy()` | Trả policy không cấp permission nào | Không phản ánh chính sách sandbox đang hoạt động |
| `Policy.setPolicy(...)` | **Luôn ném `UnsupportedOperationException`** | Không có cơ chế cài policy mới |
| `Permission.checkGuard(...)` | **Luôn ném `SecurityException`** | Không tạo quyền/guard mới theo mô hình cũ |
| `Thread.checkAccess()` / `ThreadGroup.checkAccess()` | Không còn kiểm soát quyền; các method trở thành no-op | Không dùng làm access-control boundary |
| `java.security.policy` / `policy.url.n` | Không còn được hệ thống Security Manager hỗ trợ | Không có tác dụng sandbox |

Nguồn: [Oracle JDK 24 — Changes to the Security Manager API](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html) và [Javadoc SecurityManager JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/SecurityManager.html).

**Hai bẫy ngược chiều:**

1. **“Fail open” do code bỏ qua check:** mã `if (System.getSecurityManager() != null) ...` luôn bỏ nhánh kiểm tra, nên có thể thực hiện một thao tác trước đây bị từ chối.
2. **“Fail closed” do gọi trực tiếp check:** mã `AccessController.checkPermission(...)` luôn ném exception, khiến luồng hợp lệ thất bại ngay cả khi trước đây policy cho phép.

Vì thế **không** kết luận “mọi code sử dụng API cũ vẫn chạy bình thường” hoặc “mọi thao tác sẽ bị chặn”. Phải kiểm tra **chính xác cách sử dụng API** trong từng thư viện.

### 4.2. Những gì **không** bị loại bỏ

Các cơ chế sau vẫn hoạt động riêng biệt:

- **Java language access control** (`private`, `protected`, module `exports/opens` và kiểm soát reflection/`MethodHandles`).
- **OS file permissions, network policy và container limits**; Java I/O thực hiện thao tác dưới quyền của **process**.
- **JCA/JCE/JSSE/TLS**, mật mã, chứng chỉ, `KeyStore`, signature verification, các security providers.
- **JAAS authentication, `Subject` và `Principal`**; một số cách dùng `Subject` cũ phải chuyển sang API mới, nhưng việc quản lý danh tính không biến mất.
- **`--enable-native-access` / `--illegal-native-access`** của JEP 472: cơ chế kiểm soát riêng với JNI/FFM, **không phải** quyền sandbox tổng quát.

Không nói “Java 24 không còn `SecurityException`”: exception class vẫn tồn tại và nhiều API khác có thể ném nó vì các lý do riêng.

## 5. Thực hành JDK 24: xác nhận các API cũ đã vô hiệu hóa

Chương trình dưới đây là **bài kiểm chứng/hỗ trợ di trú**, cố tình dùng các API **deprecated for removal**. **Đừng lấy mã này làm thư viện bảo mật mới.** Chương trình không đọc file nhạy cảm, không mở network và không chạy code không tin cậy.

Tạo file `SecurityManagerReality24.java`:

```java
import java.security.AccessControlException;
import java.security.AccessController;
import java.security.PrivilegedAction;

@SuppressWarnings("removal") // Chỉ cho bài test di trú API đã obsolete.
public class SecurityManagerReality24 {
    public static void main(String[] args) {
        System.out.println("manager=" + System.getSecurityManager());

        String action = AccessController.doPrivileged(
                (PrivilegedAction<String>) () -> "action-ran");
        System.out.println("doPrivileged=" + action);

        try {
            System.setSecurityManager(null);
            throw new AssertionError("setSecurityManager must fail");
        } catch (UnsupportedOperationException expected) {
            System.out.println("setSecurityManager=unsupported");
        }

        try {
            AccessController.checkPermission(
                    new RuntimePermission("exitVM"));
            throw new AssertionError("checkPermission must fail");
        } catch (AccessControlException expected) {
            System.out.println("checkPermission=always-denied");
        }
    }
}
```

Trên **JDK 24**:

```bash
java --version
javac --version
javac --release 24 SecurityManagerReality24.java
java SecurityManagerReality24
```

Kết quả:

```text
manager=null
doPrivileged=action-ran
setSecurityManager=unsupported
checkPermission=always-denied
```

**Cách diễn giải đúng:**

- `manager=null` là hành vi **cố định** của JDK 24+, không nói lên chính sách phân quyền của ứng dụng.
- `doPrivileged=action-ran` **không** có nghĩa action vừa được “nâng quyền”; chỉ là gọi action trực tiếp.
- `setSecurityManager=unsupported` chứng minh không thể cài manager, **kể cả truyền `null`**.
- `checkPermission=always-denied` **không** cho thấy toàn bộ file/network của JVM đều bị chặn; đó chỉ là **hành vi của API kiểm tra permission cũ**.

Không dùng `--enable-preview` cho ví dụ này: JEP 486 là thay đổi của Java platform/runtime, không phải preview feature. Mã có thể còn biên dịch trên JDK 25–27 (theo API deprecated của các bản đó), nhưng **không dùng nó như dependency mới**, vì những API này được dự kiến loại bỏ trong tương lai.

### 5.1. Negative test JVM startup

Nếu muốn kiểm tra CI phát hiện flag cũ, hãy chạy **một tiến trình riêng**:

```bash
# Negative test: lệnh này PHẢI kết thúc với exit code khác 0 trên JDK 24+.
java -Djava.security.manager=allow -version
```

Ở **PowerShell**, sau lệnh có thể kiểm tra `$LASTEXITCODE`; trên Bash kiểm tra `echo $?`. Không cho test harness coi lỗi startup này là lỗi của ứng dụng cần sửa bằng code Java: phải gỡ cờ ở launcher/JVM args.

## 6. Từ kiểm tra `Permission` cũ sang phân quyền ứng dụng rõ ràng

Giả sử một service muốn chỉ cho **người dùng đã xác thực** có quyền `report:read` tải báo cáo. Trước đây, có dự án gọi `AccessController.checkPermission(new FilePermission(...))` như một điều kiện ẩn. Trên JDK 24+, nó **không** còn cách hợp lệ để thực hiện phân quyền người dùng.

Một cách mới là dùng **context đến từ authentication boundary** và kiểm tra **business authorization** tại API/service boundary:

```java
import java.util.Set;

public class ReportGate24 {
    record AuthenticatedCaller(String id, Set<String> grants) { }

    static String readReport(AuthenticatedCaller caller) {
        if (caller == null || caller.grants() == null
                || !caller.grants().contains("report:read")) {
            throw new SecurityException("Not authorized to read report");
        }
        return "report-ready-for-" + caller.id();
    }

    public static void main(String[] args) {
        // DEMO: trong hệ thống thật, grants phải được xác minh ở
        // authentication/authorization service, không lấy từ user input.
        AuthenticatedCaller permitted = new AuthenticatedCaller(
                "user-123", Set.of("report:read"));
        AuthenticatedCaller denied = new AuthenticatedCaller(
                "user-456", Set.of());

        System.out.println(readReport(permitted));
        try {
            readReport(denied);
            throw new AssertionError("Should deny");
        } catch (SecurityException expected) {
            System.out.println("denied");
        }
    }
}
```

Chạy bằng **JDK 24+**, không cần cờ đặc biệt:

```bash
javac --release 24 ReportGate24.java
java ReportGate24
```

Kết quả:

```text
report-ready-for-user-123
denied
```

**Ranh giới an toàn:** đoạn `readReport` chỉ là **phép kiểm tra quyền nghiệp vụ**. Một đoạn mã **không đáng tin đang chạy trong cùng process** có thể tạo một `AuthenticatedCaller` giả rồi gọi hàm này nếu được phép truy cập API. Vì vậy, ví dụ chỉ có ý nghĩa nếu **caller context đã được xác thực và kiểm soát bởi tầng đáng tin**, không phải `request.getParameter("role")`. Nó **không** thay thế sandbox cho plugins không tin cậy.

Nếu một service còn phải đọc file hoặc gọi mạng, phải tiếp tục dựa vào **OS/container permissions** để thực thi least privilege ở cấp process. Ví dụ: tài khoản process chỉ có quyền đọc thư mục báo cáo được phép, không có quyền ghi thư mục cấu hình, không có host filesystem mount thừa và không có network egress không cần thiết.

## 7. JAAS và `Subject`: chuyển các API còn ý nghĩa

Một số ứng dụng dùng **JAAS** để liên kết `Subject` (chứa principals và credentials) với một vùng thực thi. Từ JDK 24, hai API tiêu biểu cần dùng là:

- **`Subject.callAs(subject, action)`**: gắn `subject` làm danh tính hiện tại **trong dynamic extent** của action.
- **`Subject.current()`**: lấy subject đang được gắn với vùng thực thi đó.

Các API cũ liên quan `AccessControlContext` bị deprecated for removal hoặc đổi hành vi: `Subject.getSubject(AccessControlContext)` **luôn ném `UnsupportedOperationException`**, còn `Subject.doAs`/`doAsPrivileged` chạy action và gắn subject nhưng **không nâng quyền Security Manager**. Dùng `callAs/current` trong code mới vì đây là API thay thế được Oracle khuyến nghị.

### 7.1. Ví dụ Java 24 sử dụng `callAs/current`

Tạo file `SubjectContext24.java`:

```java
import java.security.Principal;
import javax.security.auth.Subject;

public class SubjectContext24 {
    record NamedPrincipal(String value) implements Principal {
        @Override
        public String getName() {
            return value;
        }
    }

    static String currentName() {
        Subject current = Subject.current();
        if (current == null) {
            return "none";
        }
        return current.getPrincipals(NamedPrincipal.class).stream()
                .findFirst()
                .map(NamedPrincipal::getName)
                .orElse("none");
    }

    public static void main(String[] args) {
        Subject authenticated = new Subject();
        authenticated.getPrincipals().add(new NamedPrincipal("alice"));
        authenticated.setReadOnly();

        System.out.println("outside=" + currentName());
        String inside = Subject.callAs(authenticated,
                SubjectContext24::currentName);
        System.out.println("inside=" + inside);
        System.out.println("after=" + currentName());
    }
}
```

Biên dịch và chạy trên **JDK 24+**, **không cần `--enable-preview`**:

```bash
javac --release 24 SubjectContext24.java
java SubjectContext24
```

Kết quả:

```text
outside=none
inside=alice
after=none
```

**Quan trọng:** `Subject.callAs` chỉ **gắn một context**, nó **không chứng minh danh tính `alice` đã được xác thực**, không cấp OS filesystem permissions và **không tạo sandbox**. Nếu authentication thật được thiết lập bằng JAAS hoặc một identity provider, chỉ những principals có nguồn tin cậy mới nên được dùng để ra quyết định nghiệp vụ.

Việc truyền `Subject` cho subtasks khi dùng **Structured Concurrency** có những quy tắc kế thừa theo cấu trúc; đó là một API riêng có trạng thái preview phụ thuộc JDK. **Không** suy rằng mọi `ExecutorService`/`CompletableFuture` tự động kế thừa identity. Khi dùng async, cần thiết kế rõ scope/lifetime và propagation.

Nguồn: [Oracle JDK 24 — Migrating from Subject.getSubject and Subject.doAs](https://docs.oracle.com/en/java/javase/24/security/java-authentication-and-authorization-service-jaas-reference-guide.html), [Javadoc Subject JDK 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/security/auth/Subject.html), [Javadoc Subject JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/security/auth/Subject.html).

## 8. Nếu thật sự cần sandbox code không tin cậy, phải thay đổi kiến trúc

Một process JVM không thể được bảo vệ chỉ bằng cách gọi `System.setSecurityManager` hay chỉnh `java.policy`. Khi phải chạy **plugins/script/code của bên thứ ba có khả năng độc hại**, cần **isolation boundary nằm ngoài cùng JVM**.

```mermaid
flowchart LR
    A[Trusted API / application] -->|IPC có xác thực + giới hạn tài nguyên| B[Worker process riêng]
    B --> C[OS user ít quyền + giới hạn filesystem]
    B --> D[Network egress policy]
    B --> E[Container/VM + syscall sandbox]
    B --> F[CPU, RAM, thời gian chạy quotas]
```

| Nhu cầu | Công cụ/cơ chế có ý nghĩa hiện hành | Giới hạn cần hiểu |
| --- | --- | --- |
| Không cho plugin đọc secret file/host filesystem | **Process identity/permissions**, filesystem isolation, container mounts, SELinux/AppArmor nếu phù hợp | Không chạy cả service và plugin với cùng quyền cao rồi kỳ vọng Java API chặn giúp |
| Giới hạn network egress | OS firewall, container/Kubernetes network policies, egress proxy | Cần kiểm tra DNS, metadata endpoints và các đường mạng ngoại lệ |
| Ngăn hoạt động nguy hiểm từ mã không tin cậy | Process riêng, sandbox OS/VM, seccomp syscall policy, resource limits | Một container không cấu hình isolation chặt **không tự động** là security boundary đủ mạnh |
| Giới hạn CPU/RAM/processes | cgroups/quotas, worker timeouts và supervisor | Không dựa vào Security Manager để kiểm soát resource exhaustion |
| Phân quyền user/tenant trong ứng dụng | AuthN/AuthZ service, explicit authorization ở entry points, audit | Không cho phép clients tự dựng identity context/trusted roles |
| Giới hạn reflection vào JDK internals | JPMS strong encapsulation, giới hạn `--add-opens`/`--add-exports` | **Không** thay thế sandbox nếu có code native/OS privileges |
| Kiểm soát JNI/FFM restricted operations | `--enable-native-access` và `--illegal-native-access` theo JEP 472 | Chỉ kiểm soát **những thao tác native bị hạn chế**, không thay cho mọi `Permission` |
| Chặn một API cụ thể trong **code tin cậy** để kiểm thử | Static analysis, code rewriting, instrumented agent | Không bảo đảm an toàn chống mã tùy ý có quyền thao tác trong cùng process |

**Thứ tự thiết kế hợp lý:** Phân loại **threat model** (người dùng thường, code third-party, thư viện lỗi, kẻ tấn công có RCE) → đặt **trust boundary** → cấp quyền tối thiểu theo process → kiểm thử chính sách → kiểm soát API nghiệp vụ và dữ liệu. Không có một API Java duy nhất thay thế hoàn toàn Security Manager.

### 8.1. Ví dụ hệ thống plugin

Một platform cho khách hàng tải plugins không tin cậy có thể:

1. Kiểm tra chữ ký và provenance của artifact, **nhưng không giả định chữ ký khiến plugin an toàn**.
2. Chạy plugin ở **worker/container/VM riêng**, dùng user không đặc quyền.
3. Chỉ mount dữ liệu cần thiết (read-only nếu có thể), không để worker thấy service credentials.
4. Giới hạn network/CPU/memory, timeout và syscall policy phù hợp.
5. Giao tiếp qua **IPC có xác thực, message schema và validation**, không truyền thẳng các object Java giàu quyền.
6. Thu thập audit, rollback và xóa worker sau mỗi lần sử dụng nếu có yêu cầu isolation mạnh.

Không gọi là sandbox chỉ vì dùng **custom ClassLoader**: class loader giải quyết nạp/tách namespace; từ JDK 24, nó **không** tự hạn chế OS resource access của code đã được thực thi.

## 9. Các ảnh hưởng phụ dễ bị bỏ sót

### 9.1. RMI Remote Code Downloading bị loại bỏ

JEP 486 loại bỏ **cơ chế RMI remote code downloading mặc định**, vốn phụ thuộc vào Security Manager để bật. Nếu hệ thống trước đây mong có thể nhận classes từ codebase URL do remote endpoint cung cấp, luồng đó **không còn hoạt động như cũ** trên JDK 24+.

**Không** khuyến nghị tự viết `RMIClassLoaderSpi` để tải code tùy ý từ mạng mà chạy trong cùng JVM không có sandbox. Oracle có tài liệu về khả năng custom SPI, nhưng việc đó cần **threat model, xác thực nguồn code và isolation process** riêng. Java RMI dùng với các class có sẵn/tải cục bộ và serialization vẫn là chủ đề khác; không nên kết luận “toàn bộ RMI đã bị xóa”.

### 9.2. API dùng `SecurityException` trong Javadoc

Nhiều JDK APIs trước đây ghi rằng chúng sẽ ném `SecurityException` **nếu có một Security Manager và permission bị từ chối**. Điều kiện đó từ Java 24 trở đi không còn xảy ra theo Security Manager. Nhưng:

- **OS access denial** vẫn có thể khiến I/O ném `IOException`/`AccessDeniedException` hoặc exception khác tùy API.
- **Các framework** có thể tự ném `SecurityException` để biểu diễn lỗi nghiệp vụ/chính sách.
- Những thao tác **restricted JNI/FFM** trên JDK mới được kiểm soát bằng cơ chế native access riêng.

**Đừng viết test “`Files.readString` luôn ném `SecurityException` nếu không được `java.policy` cấp quyền”**: bài test đó đã lỗi thời. Test đúng nên kiểm tra **OS file permissions** hoặc quyền từ authentication/authorization layer.

### 9.3. Không sử dụng lại công cụ debug policy cũ

Các lựa chọn `java.security.debug=access` và `java.security.debug=policy` đã bị loại bỏ; những properties như `policy.url.n`, `policy.provider` và `java.security.policy` không còn giúp kiểm thử Sandbox. `java.security.Policy` vẫn là class ở JDK 27 nhưng không còn liên kết với một policy manager thực thi.

Để kiểm tra chính sách mới, dùng **OS audit logs, container security tooling, IAM logs**, chính sách network, observability và tests của phần quyền ứng dụng. Không cố tìm cách kích hoạt lại output debug của hệ thống cũ.

## 10. Phát hiện phụ thuộc Security Manager trước khi nâng JDK

### 10.1. Quét code và artifact

Trên JDK hiện hành, `jdeprscan` giúp phát hiện các API Java SE được đánh dấu **deprecated for removal** trong **JAR/compiled classes**:

```bash
# Dùng JDK toolchain đã cài, trong project có artifact app.jar.
jdeprscan --for-removal app.jar

# Thêm class path đầy đủ nếu jdeprscan báo thiếu dependency.
jdeprscan --for-removal --class-path "lib/*" app.jar
```

Trên Windows, nhiều entries trong class path được nối bằng dấu `;`; trên Unix là `:`. Nếu dùng wildcard/đường dẫn, kiểm tra `jdeprscan --help` theo JDK đích. Tool chỉ quét references trong bytecode và APIs Java SE được deprecated; **không** phát hiện mọi chỗ gọi bằng reflection, native code, cấu hình hệ thống hoặc plugin tải động.

Trong source code, có thể tìm những dấu hiệu:

```text
SecurityManager
System.setSecurityManager(
System.getSecurityManager(
AccessController.doPrivileged(
AccessController.checkPermission(
AccessControlContext
Policy.setPolicy(
Policy.getPolicy(
java.security.policy
java.security.manager
Subject.getSubject(
Subject.doAs(
java.rmi.server.codebase
```

Các chuỗi đó là **gợi ý điều tra**, không phải bằng chứng mọi kết quả đều gây lỗi. Ví dụ một thư viện chỉ gọi `System.getSecurityManager()` rồi bỏ qua khi `null` vẫn có thể chạy, nhưng cần được cập nhật để không dựa vào API sẽ bị xóa. Một thư viện luôn gọi `AccessController.checkPermission` có khả năng hỏng chức năng ngay trên JDK 24.

Biên dịch lại source với warnings về removal (khi có thể):

```bash
javac -Xlint:removal --release 24 YourJavaFile.java
```

`YourJavaFile.java` là placeholder. Bước compile này chỉ giúp tìm source dependencies; dùng `jdeprscan` với những third-party JAR không có source và kiểm tra tài liệu vendor.

### 10.2. Rà soát dependencies và startup config

Một checklist inventory:

| Bề mặt | Cần tìm | Dấu hiệu lỗi |
| --- | --- | --- |
| JVM startup args | `-Djava.security.manager`, `-Djava.security.policy` | JVM **không khởi động** hoặc policy bị **bỏ qua** |
| Test runners/build tools | Test security manager, `@RunWith`/harness đặt custom SM | `UnsupportedOperationException` trong startup/tests |
| Application servers/legacy plugins | Sandboxing, `checkPermission` và custom `Policy` | Code fail-open, fail-closed hoặc không được bảo vệ |
| JAAS integrations | `Subject.getSubject`, `doAs`, `doAsPrivileged` | API deprecated/unsupported; thay `current/callAs` |
| RMI | Remote codebase downloading | Không còn default remote code download |
| Container/OS | Chạy process root, secrets mounts, egress quá rộng | Không còn Java-level safety net, phải chỉnh rights |
| Dependencies compiled trước đây | `jdeprscan`, transitive APIs, reflection | Compile thành công không có nghĩa runtime đúng |

### 10.3. Thử nghiệm theo một ma trận rõ ràng

1. **Startup:** không có cờ enable Security Manager; chương trình lên service health checks bình thường.
2. **Positive business authorization:** user hợp lệ được truy cập tài nguyên đúng tenant/quyền.
3. **Negative business authorization:** user không quyền, tenant khác, token hết hạn, payload giả bị từ chối.
4. **OS permissions:** process không ghi/đọc được file ngoài mount/ACL được cấp; không thể truy cập metadata/network bị chặn.
5. **External code:** plugin sandbox tách process không thể đọc secrets hoặc gọi APIs ngoài allowlist.
6. **Legacy exceptions:** mọi code dùng `AccessController.checkPermission` hoặc `Subject.getSubject` được cập nhật, không âm thầm swallow exception.
7. **Observability:** có log/audit cho quyết định deny ở đúng lớp, không dùng `java.security.debug=policy`.

**Đừng chỉ kiểm thử API `System.getSecurityManager() == null` rồi kết luận đã di trú xong.** Điều cần chứng minh là **chính sách bảo vệ mới hoạt động** khi gặp negative test thực tế.

## 11. Phân biệt JEP 486 với những thay đổi bảo mật Java 24 khác

Java 24 có nhiều cải tiến bảo mật/runtimes song song. Chúng **không** thay thế vai trò Security Manager từng có:

| Cơ chế | Mục tiêu chính | Không phải |
| --- | --- | --- |
| **JEP 486 — Security Manager disabled** | Loại bỏ cơ chế Java-level sandbox legacy | Cơ chế tự động bảo vệ plugins bên trong JVM |
| **JEP 472 — Native access warnings/control** | Kiểm soát các thao tác JNI/FFM bị hạn chế theo module; `--enable-native-access` | Policy file cho mọi file/network/process operations |
| **JPMS / strong encapsulation** | Giới hạn truy cập module packages và deep reflection | Chặn mọi resource access của một module |
| **JEP 484 — Class-File API** | Đọc/viết/biến đổi class files theo API chuẩn | Security boundary ngăn code tùy ý làm hại process |
| **JEP 496/497 — ML-KEM / ML-DSA** | Key encapsulation và chữ ký chống lượng tử theo thuật toán chuẩn | Tự xác thực/giới hạn mọi Java code trong một process |
| **OS/container isolation** | Giới hạn quyền process trên host, file/network/syscalls/resources | Phân quyền nghiệp vụ chi tiết trong các method Java |

**Chú ý:** Dùng `javaagent`/instrumentation (thậm chí có thể dùng Class-File API để rewrite lời gọi `System.exit`) là một chiến lược **interception/test tooling** dành cho code có phạm vi kiểm soát, **không** phải sandbox tin cậy chống mã độc có khả năng chạy native/reflection hoặc sửa môi trường của chính nó.

## 12. Bảng xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý hiện hành |
| --- | --- | --- |
| `Error occurred during initialization of VM` cùng `Enabling a Security Manager is not supported` | Launcher còn `-Djava.security.manager=allow/default/custom` | Xóa JVM flag trong source cấu hình; **không** tìm cách bật bằng policy |
| `UnsupportedOperationException: Setting a Security Manager is not supported` | Gọi `System.setSecurityManager` trong app/harness | Nâng dependency hoặc bỏ custom SM, thay policy bằng OS isolation/app authorization |
| `System.getSecurityManager() == null` | Hành vi **bắt buộc** từ JDK 24 | Bỏ nhánh legacy; không xem `null` như xác nhận sandbox |
| `AccessControlException` dù trước đây có policy grant | Gọi `AccessController.checkPermission`/`SecurityManager.checkPermission` | Refactor sang authorization rõ ràng; không dùng `AllPermission` để giải quyết |
| `Policy.setPolicy` ném `UnsupportedOperationException` | Policy API không còn cài được | Thay mô hình chính sách, không cố gắn provider/`java.policy` |
| Code có `doPrivileged` chạy nhưng không giới hạn quyền | API chỉ thực thi action trực tiếp | Loại bỏ wrapper legacy nếu an toàn; kiểm tra security assumptions |
| `Subject.getSubject` ném `UnsupportedOperationException` | API gắn với `AccessControlContext` đã mất tác dụng | Dùng `Subject.current` / `Subject.callAs` |
| Plugin vẫn có thể truy cập network/file không mong muốn | Trước đây phụ thuộc Security Manager để chặn | Đưa plugin vào process/container có quyền tối thiểu; kiểm thử deny thật |
| RMI không tải remote classes như trước | Remote Code Downloading mặc định bị loại bỏ | Đóng gói local classes hoặc thiết kế giao thức/plugin cách ly an toàn |
| `jdeprscan` không phát hiện API trong một plugin nhưng runtime vẫn lỗi | Cấu hình/reflection/đường nạp động không được quét | Kết hợp inventory, source/config search và integration tests |
| App đọc file bị OS từ chối | File ownership/ACL/container mount/SELinux | Điều tra **OS permissions**, không chỉnh `java.policy` |
| JDK 27 vẫn có `SecurityManager` class nên nghĩ có thể bật lại | API deprecated còn trong JDK nhưng **tính năng đã bị vô hiệu hóa** | Phân biệt **API có mặt** với **feature hoạt động**; chuẩn bị removal tương lai |

## 13. Lộ trình di trú và phát hành

### Giai đoạn 1 — Xác định đúng threat model

Security Manager được dùng để làm gì trong hệ thống cũ? Có ba trường hợp rất khác:

1. **Sandbox plugins/untrusted code** → cần **process/OS/VM isolation thực sự**.
2. **Giới hạn thao tác của user/tenant** → cần **business authorization** và authenticated identity.
3. **Interception/giám sát Java APIs** → cần code restructuring, static analysis hoặc instrumentation được quản lý, **không** coi đó là sandbox.

Không triển khai một “replacement” duy nhất cho cả ba nhu cầu.

### Giai đoạn 2 — Chuyển đổi dependencies và cấu hình

1. Gỡ JVM startup properties kích hoạt Security Manager.
2. Xóa giả định `java.policy`/`Policy` còn enforcement.
3. Phân loại `SecurityManager`, `AccessController`, `AccessControlContext`, `Permission`, `Subject.getSubject` trong source/JARs.
4. Dùng `Subject.callAs/current` cho nhu cầu giữ **identity context**, dùng explicit authorization cho business permissions.
5. Đánh giá các legacy framework/test libraries và cập nhật lên bản **có hỗ trợ JDK mới**; không bypass exception hoặc bỏ tests.

### Giai đoạn 3 — Thiết lập giới hạn thật và chứng minh

1. Chạy app theo **OS user** không đặc quyền, cấp quyền file/storage tối thiểu.
2. Kiểm tra container/VM isolation, hạn chế host mounts, egress, capabilities, resource quotas.
3. Kiểm tra secrets và credentials chỉ có ở process thực sự cần.
4. Chạy negative tests với files/network/tenant mà ứng dụng **không** được phép truy cập.
5. Monitor audit/denials, so sánh hiệu năng và tính tương thích trên đúng JDK/vendor.
6. Canary deployment, có phương án rollback ứng dụng và **chính sách vận hành**.

### Giai đoạn 4 — Chuẩn bị cho API removal ở bản tương lai

`SecurityManager`, `AccessController`, `Policy` và những lớp liên quan vẫn hiện diện trên JDK 27 nhưng đã `deprecated for removal`. Vì vậy, ưu tiên loại bỏ **source dependencies** chứ không chỉ để code cũ có thể compile. Dùng `jdeprscan --for-removal` trong CI và theo dõi release notes JDK mục tiêu, không tự đặt ngày xóa API chưa được xác nhận.

## 14. Checklist nhanh cho Java 24 và các phiên bản mới

1. **Xác minh đúng JDK:** `java --version`; từ JDK 24 trở đi Security Manager đã **vô hiệu hóa vĩnh viễn**.
2. **Không bật bằng flag:** xóa `-Djava.security.manager`, `allow`, `default`, custom classname khỏi launcher.
3. **Không dùng policy file:** `java.security.policy`/`java.policy` không bảo vệ process; phân biệt với `java.security` settings còn hiệu lực.
4. **Không tin API cũ:** `getSecurityManager()` luôn `null`, `setSecurityManager` ném UOE, `doPrivileged` không nâng quyền, `checkPermission` luôn từ chối.
5. **Không gây lỗi im lặng:** rà soát nhánh `if (sm != null)` vì có thể fail-open; rà soát direct `checkPermission` vì có thể fail-closed.
6. **Dùng `jdeprscan --for-removal`** và tìm cấu hình legacy trong source/JAR/container/test runners.
7. **Chuyển context identity:** `Subject.current/callAs` (JDK 24+) cho ngữ cảnh danh tính; **không** coi subject là sandbox.
8. **Thiết kế rõ authorization:** roles/tenants/permissions do nguồn tin cậy xác minh, kiểm tra tại service boundary và có negative tests.
9. **Bảo vệ code không tin cậy bằng OS/process isolation:** user không đặc quyền, mounts/egress/CPU/RAM policy, containers/VM khi cần.
10. **Giữ các lớp bảo mật khác:** JCA/JSSE/TLS, module encapsulation, native access policy và signing không bị JEP 486 thay thế.
11. **Kiểm thử những đường ít dùng:** plugins, RMI remote code dependencies, startup/shutdown, subject propagation và third-party libraries.
12. **Theo dõi JDK mới:** API đã deprecated for removal trên JDK 27; chưa dự đoán mốc loại bỏ nếu chưa có release note chính thức.

## 15. Tài liệu nguồn chính thức và còn áp dụng

1. [OpenJDK — JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486): quyết định và phạm vi thay đổi từ **JDK 24**.
2. [Oracle Java 24 Security Developer's Guide — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html): bảng đầy đủ `System`, `AccessController`, `Policy`, `ProtectionDomain`, `Subject`; startup errors, properties và lộ trình di trú.
3. [Oracle JDK 27 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html): kiểm chứng **tính năng tiếp tục bị vô hiệu hóa** trên JDK mới.
4. [Oracle JDK 24 Migration Guide — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): xác nhận JEP 486 là một thay đổi phá vỡ cơ chế bảo mật cũ.
5. [OpenJDK — JEP 411: Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411): **bối cảnh lịch sử** của quyết định deprecate từ JDK 17, **không dùng làm chỉ dẫn enable sandbox hiện nay**.
6. [Oracle JDK 24 — `jdeprscan` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeprscan.html) và [Running jdeprscan](https://docs.oracle.com/en/java/javase/24/core/running-jdeprscan.html): tìm các tham chiếu API `deprecated for removal` trong artifacts.
7. [Oracle JDK 24 — JAAS Guide](https://docs.oracle.com/en/java/javase/24/security/java-authentication-and-authorization-service-jaas-reference-guide.html) và [Javadoc `Subject`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/security/auth/Subject.html): di trú `getSubject/doAs` sang `current/callAs` cho identity context.
8. [Oracle JDK 27 — `SecurityManager` Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/SecurityManager.html) và [Deprecated API List](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html): lớp/API còn xuất hiện nhưng `forRemoval`, không là security enforcement.
9. [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/): giải thích JEP 486 và các tính năng bảo mật Java 24 độc lập.
10. [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): cơ chế kiểm soát native access **khác** với Security Manager, dùng đúng phạm vi.
