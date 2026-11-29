# Phân biệt vô hiệu hóa cơ chế với việc xóa toàn bộ API Security Manager

> **Chương:** Security Manager bị vô hiệu hóa · **Module:** `JAVA_VERSION_JAVA24` · **Cập nhật:** 29/11/2026.  
> Mục tiêu: giải thích đúng **JEP 486 — Permanently Disable the Security Manager** trong Java 24, phân biệt **cơ chế không còn hoạt động** với việc **các lớp/phương thức vẫn tồn tại nhưng thay hành vi**, và thiết kế cách nâng cấp bảo mật sang Java 25–27. Đây là kiến thức tiếp tục có giá trị trên JDK hiện hành; ví dụ API cũ chỉ nhằm phân tích tương thích, **không phải khuyến nghị sử dụng mới**.

## 1. Bức tranh phiên bản: disabled không có nghĩa removed

| JDK | Mốc thay đổi | Ý nghĩa thực tế |
| --- | --- | --- |
| **17** | [JEP 411](https://openjdk.org/jeps/411): deprecated Security Manager for removal | Cơ chế vẫn có lối chuyển tiếp; có cảnh báo khi bật/cài đặt |
| **18–23** | Giai đoạn chuyển đổi của Security Manager | Chỉ còn hữu ích khi phân tích hệ thống cũ trước Java 24 |
| **24** | [JEP 486](https://openjdk.org/jeps/486): **permanently disabled** | Không được bật Security Manager ở startup hoặc runtime; nhiều API vẫn có mặt |
| **25** | Bổ sung nhiều loại `Permission` vào danh sách deprecated-for-removal | Áp lực gỡ bỏ các phụ thuộc vào permission model cũ tăng thêm |
| **26–27** | Security Manager tiếp tục **bị vô hiệu hóa**, API cũ **chưa bị xóa toàn bộ** | Mã mới không nên import API cũ; hệ thống cũ cần kiểm kê |
| **JDK tương lai, chưa chốt phiên bản** | Dự kiến **xóa Security Manager API** | Không nên gắn kế hoạch vào một con số phiên bản chưa được xác nhận |

Trên **Java 27 (11/2026)**, `java.lang.SecurityManager`, `java.security.AccessController`, `java.security.Policy` và `System.getSecurityManager/setSecurityManager` vẫn xuất hiện trong tài liệu API và danh sách **deprecated for removal**. Tuy nhiên, điều đó **không** khôi phục cơ chế cấp quyền hoặc sandbox của Java cũ.

**Hai câu không thể hoán đổi:**

- **“Security Manager bị vô hiệu hóa”**: JVM không có Security Manager đang hoạt động, không thể cài mới, và không tự thực hiện các permission checks theo chính sách `java.policy`.
- **“Toàn bộ Security Manager API đã bị xóa”**: tên lớp hoặc method không còn tồn tại, không thể resolve/link; **đây chưa phải tình trạng đầy đủ của JDK 24–27**.

**Đối với production:** Java 24 là non-LTS, nên ưu tiên **JDK còn được cập nhật** như Java 25 LTS, hoặc JDK mục tiêu được kiểm chứng. Security Manager đã vĩnh viễn disabled trên tất cả các bản Java 24–27, không cần bật một preview flag hay incubator module nào để thấy điều này.

Nguồn chính: [Oracle JDK 27 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html), [Oracle Migration Guide JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html).

## 2. Security Manager đã từng bảo vệ gì?

Trong mô hình trước Java 24, Java API có thể gọi Security Manager trước các thao tác có rủi ro. `Policy` kết hợp `Permission` và `ProtectionDomain` để xác định mã từ nguồn nào được phép đọc/ghi file, kết nối mạng, quản lý thread hoặc thực hiện những hành động runtime nhất định. `AccessController.doPrivileged` có thể thay đổi phạm vi stack-based checks trong mô hình đó.

```mermaid
flowchart TD
    A["Java code gọi API đọc file hoặc dùng socket"] --> B{"Có Security Manager?"}
    B -- "JDK cũ: có" --> C["Kiểm tra stack, Policy và Permission"]
    C --> D{"Được phép?"}
    D -- "Có" --> E["Cho qua"]
    D -- "Không" --> F["SecurityException"]
    B -- "JDK 24+: luôn không" --> G["Không có kiểm tra Security Manager"]
    G --> H["Vẫn có OS permissions và các kiểm tra khác"]
```

Mô hình cũ phụ thuộc Java stack/policy để tạo **sandbox cho code chạy cùng JVM**. JEP 411/486 xác định đây **không còn là cơ chế bảo vệ được duy trì** trong các ứng dụng Java hiện đại. Mã plugin không tin cậy chạy cùng process không thể được cách ly bằng Security Manager từ JDK 24.

**Không được suy rằng Java đã mất toàn bộ bảo mật.** Các cơ chế sau không phụ thuộc Security Manager và vẫn có giá trị: bytecode verification, Java type safety, JPMS encapsulation, JCA/JSSE, TLS, keystores, native-access controls, hệ thống xác thực/authorization của ứng dụng, quyền file/network do OS áp dụng và process/container isolation.

**Security Manager khác các tính năng Java 24 còn áp dụng:** Stream Gatherers và Class-File API đã thành API chuẩn; virtual threads cải thiện hành vi `synchronized`; AOT hỗ trợ khởi động; ML-KEM/ML-DSA phục vụ mật mã hậu lượng tử. Không tính năng nào trong số đó “bật lại” Security Manager.

## 3. Bảng hành vi API thực tế của JDK 24–27

Theo bảng chính thức trong [Oracle Security Developer Guide JDK 27](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html):

| API vẫn hiện diện | Hành vi hiện hành | Hướng xử lý |
| --- | --- | --- |
| `System.getSecurityManager()` | **Luôn trả `null`** | Không còn cần nhánh kiểm tra manager có tồn tại |
| `System.setSecurityManager(manager)` | **Luôn ném `UnsupportedOperationException`**, kể cả đối số null | Xóa code cố cài manager |
| `SecurityManager` | Tên lớp/constructor vẫn có, không thể đặt làm system-wide manager | Không tạo subclass manager mới |
| `SecurityManager.check*` | **Luôn ném `SecurityException`**; `checkPermission` là nhánh từ chối | Không dùng cho authorization |
| `AccessController.doPrivileged(...)` | Action chạy ngay, như môi trường không bật Security Manager | Bỏ wrapper không còn ý nghĩa trong code JDK mới |
| `AccessController.doPrivilegedWithCombiner(...)` | Action được chạy, không còn semantics cấp quyền cũ | Không dựa vào để nâng quyền |
| `AccessController.checkPermission(...)` | **Luôn ném `AccessControlException`** | Thay bằng kiểm tra quyền thật |
| `AccessController.getContext()` | Trả context không được cấp permission | Không dùng làm authorization context |
| `AccessControlContext.checkPermission(...)` | **Luôn ném `SecurityException`** | Bỏ permission checks dựa vào context |
| `Policy.setPolicy(...)` | **Luôn ném `UnsupportedOperationException`** | Không thể cài `java.policy`/policy mới |
| `Policy.getPolicy()` | Trả một policy **không cấp quyền**, `implies` trả false | Không dùng policy làm ACL |
| `Permission.checkGuard(...)` | **Luôn ném `SecurityException`** | Không dùng Guard như cơ chế Java sandbox |
| `ProtectionDomain` | Không còn lấy grant từ hệ thống policy; default domain permission có thể null | Không dùng permission set này làm security model |
| `Subject.getSubject(context)` | **Luôn ném `UnsupportedOperationException`** | Dùng `Subject.current()` |
| `Subject.doAs` / `doAsPrivileged` | Chạy action và bind Subject trong scope, nhưng deprecated-for-removal | Dùng `Subject.callAs(...)` cho code mới |
| `RMISecurityManager` | Lớp còn trong môi trường có module RMI; theo semantics SecurityManager đã disabled | Không sử dụng để bật RMI sandbox |

**Điểm quan trọng nhất:** Trên Java 24+, Java API đọc file **không tự gọi Security Manager check**, nhưng **mã trực tiếp gọi** `AccessController.checkPermission` sẽ **luôn bị từ chối**. Như vậy có thể vừa thấy thao tác file không bị policy chặn nữa, vừa thấy một component tự viết gọi check permission liên tục ném exception. Đây là **hai đường thực thi khác nhau**, không mâu thuẫn.

Một số method khác vốn từng ném `SecurityException` nếu có manager đã bỏ đường kiểm tra đó; không đồng nghĩa `SecurityException` đã bị xóa hoặc tất cả lỗi bảo mật đều bị vô hiệu. Một thư viện/ứng dụng vẫn có quyền ném `SecurityException` theo hợp đồng khác, OS vẫn có thể trả `AccessDeniedException`.

## 4. Ví dụ compatibility probe: method còn compile nhưng không còn sandbox

Đoạn code sau **cố ý** dùng API deprecated để chứng minh hành vi JDK 24–27. Nó **không phải ví dụ code sản xuất**. Tạo `SecurityManagerCompatibilityProbe.java`:

```java
import java.security.AccessControlException;
import java.security.AccessController;
import java.security.Policy;
import java.security.PrivilegedAction;

@SuppressWarnings("removal") // Chỉ dùng cho phép thử tương thích.
public final class SecurityManagerCompatibilityProbe {
    public static void main(String[] args) {
        // Class/method còn tồn tại, nhưng không có manager hoạt động.
        System.out.println("getSecurityManager == null: "
                + (System.getSecurityManager() == null));

        try {
            System.setSecurityManager(null);
            throw new AssertionError("Không được bật Security Manager");
        } catch (UnsupportedOperationException expected) {
            System.out.println("setSecurityManager: UNSUPPORTED");
        }

        String text = AccessController.doPrivileged(
                (PrivilegedAction<String>) () -> "action-ran");
        System.out.println("doPrivileged: " + text);

        try {
            AccessController.checkPermission(
                    new RuntimePermission("exitVM"));
            throw new AssertionError("checkPermission phải từ chối");
        } catch (AccessControlException expected) {
            System.out.println("checkPermission: DENIED");
        }

        try {
            Policy.setPolicy(null);
            throw new AssertionError("setPolicy phải không hỗ trợ");
        } catch (UnsupportedOperationException expected) {
            System.out.println("Policy.setPolicy: UNSUPPORTED");
        }
    }
}
```

Dùng **JDK 24, 25 hoặc 27** để quan sát:

```text
java -version
javac SecurityManagerCompatibilityProbe.java
java SecurityManagerCompatibilityProbe
```

Output dự kiến:

```text
getSecurityManager == null: true
setSecurityManager: UNSUPPORTED
doPrivileged: action-ran
checkPermission: DENIED
Policy.setPolicy: UNSUPPORTED
```

`@SuppressWarnings("removal")` chỉ giúp **ví dụ** không in một số cảnh báo compiler, **không bật chức năng**, không cấp quyền và **không phải chiến lược migration**. Trong CI ứng dụng thực, nên **bật** cảnh báo để phát hiện tham chiếu các API sắp bị xóa.

### 4.1. Startup flag cũ khiến JVM không chạy được

Một số ví dụ từ thời Java trước 24:

```text
java -Djava.security.manager=allow -jar app.jar
java -Djava.security.manager=default -jar app.jar
java -Djava.security.manager=com.example.CustomSecurityManager -jar app.jar
```

Trên Java 24–27, nếu tùy chọn **cố bật hoặc cho phép** Security Manager, JVM **lỗi trong khởi tạo trước `main`**, ví dụ:

```text
Error occurred during initialization of VM
java.lang.Error: A command line option has attempted to allow or enable the
Security Manager. Enabling a Security Manager is not supported.
```

**Không có cách biến lỗi này thành warning hoặc bật lại cơ chế**. Phải xóa startup flags cũ trong scripts, container entrypoints, systemd/Windows services, IDE/CI, `JDK_JAVA_OPTIONS` và `JAVA_TOOL_OPTIONS`.

## 5. Các nhóm ứng dụng cũ chịu ảnh hưởng khác nhau

| Cách dùng trong code cũ | Điều xảy ra trên JDK 24+ | Mức độ cần sửa |
| --- | --- | --- |
| Chỉ `if (System.getSecurityManager() != null)` | Nhánh luôn false | Có thể chưa lỗi, nhưng nên bỏ để tránh API bị xóa |
| Bọc action bằng `doPrivileged` | Vẫn chạy callback trực tiếp | Có thể vẫn chạy, nhưng code mới nên bỏ |
| `setSecurityManager(...)` khi startup runtime | Ném `UnsupportedOperationException` | **Bắt buộc sửa** |
| `Policy.setPolicy(...)` | Ném `UnsupportedOperationException` | **Bắt buộc sửa** |
| `AccessController.checkPermission` trực tiếp | Ném `AccessControlException` | **Bắt buộc thay authorization** |
| Dùng `AccessControlContext`/`Policy.implies` | Không còn các grants/policy có ý nghĩa | Không coi là nguồn xác thực quyền |
| Dùng `Subject.getSubject` | Ném `UnsupportedOperationException` | Dùng `Subject.current` |
| Sandbox plugin bằng `java.policy` | Không còn sandbox | **Thay kiến trúc OS/process isolation** |
| RMI tự tải class từ remote codebase | Remote code downloading bị xóa | Thay phân phối class có kiểm soát |
| `SecurityManager.checkExit` chặn `System.exit` | Không còn interception qua Security Manager | Chuyển worker process hoặc dùng instrumentation cho trường hợp hẹp |

**Vì sao không chỉ đổi exception handling?** Nếu mã từng dựa vào `Policy` để cho một plugin đọc một thư mục và cấm các thư mục còn lại, việc catch lỗi rồi cho tiếp sẽ **mất kiểm soát quyền**. Mục tiêu nâng cấp phải bao gồm **chuyển security boundary**, không chỉ làm test xanh.

### 5.1. `doPrivileged` còn chạy nhưng không nâng quyền

Một mẫu cũ dùng `AccessController.doPrivileged` để bao một lời gọi đọc property. Với JDK 24+, callback chạy thẳng, không thay quyền JVM; có thể thay bằng lời gọi API trực tiếp khi không cần tương thích với JDK cũ:

```java
// Code hiện hành: không dùng deprecated doPrivileged.
String home = System.getProperty("user.home");
```

Việc bỏ wrapper có thể làm thay đổi tương thích nếu thư viện còn hỗ trợ JDK trước 24 có Security Manager thật. Vì vậy chỉ áp dụng sau khi **xác nhận support matrix**; một thư viện hỗ trợ đa JDK có thể cần giữ shim tạm thời và kế hoạch xóa rõ ràng.

### 5.2. Không xem mọi `SecurityException` là lỗi “đã hết thời”

`SecurityException` và `AccessControlException` vẫn tồn tại trên JDK 27. `SecurityException` có thể do chính ứng dụng/SDK ném cho authorization hoặc điều kiện bảo mật riêng. Bỏ `catch` trên diện rộng hoặc nuốt tất cả exception sẽ che các lỗi đáng xử lý. Phải phân tích **từng call site** và phân biệt:
- direct check API cũ nay luôn ném lỗi;
- chính sách nghiệp vụ **vẫn phải từ chối** hành động không được phép;
- OS/FS/network errors có cơ chế riêng.

## 6. `java.policy` bị xóa, nhưng `java.security` và mật mã vẫn còn

JDK 24 bỏ file policy hệ thống từng dùng cho Security Manager:

```text
$JAVA_HOME/conf/security/java.policy
```

Một số cấu hình cũ không còn được hỗ trợ:

| Thuộc tính / file | Ý nghĩa trên JDK 24–27 |
| --- | --- |
| `-Djava.security.manager=allow/default/CustomManager` | **Sai**: nếu cố bật manager sẽ làm JVM lỗi startup |
| `java.security.policy` | Không còn quyền grant bằng `java.policy` |
| `policy.provider`, `policy.url.n`, `policy.ignoreIdentityScope` | Không còn tác dụng trong policy engine cũ |
| `package.access`, `package.definition` | Không còn cơ chế chặn qua Security Manager |
| `jdk.security.filePermCompat` | Không còn được hỗ trợ |
| `java.security.debug=access`/`policy` | Các lựa chọn debug cũ không còn được hỗ trợ |
| `$JAVA_HOME/conf/security/java.policy` | **Đã bị loại bỏ** từ JDK 24 |
| **`$JAVA_HOME/conf/security/java.security`** | **Vẫn tồn tại** phục vụ providers, thuật toán, TLS/crypto security settings |

**Không nhầm hai file `java.policy` và `java.security`.** Việc vô hiệu hóa Security Manager **không xóa JCA**, `KeyStore`, `Signature`, `Cipher`, TLS/JSSE, key stores, security providers hoặc các thuật toán mật mã hậu lượng tử ML-KEM/ML-DSA được bổ sung trong Java 24.

Không xóa hoặc tắt `jdk.tls.disabledAlgorithms`, truststore/certificate validation, JCA provider settings chỉ vì một lỗi `java.security.manager`. Đây là các cơ chế bảo mật **vẫn đang hoạt động**.

## 7. Permission API: được deprecated thêm trong JDK 25/26, chưa biến mất toàn bộ

Một số lớp vẫn tồn tại như `java.io.FilePermission`, `java.lang.RuntimePermission`, `java.net.SocketPermission`, `java.util.PropertyPermission` và `javax.net.ssl.SSLPermission`. Nhưng **tồn tại một class không có nghĩa VM tự chặn truy cập theo class đó**.

- **JDK 25** deprecate-for-removal nhiều permission classes như `FilePermission`, `RuntimePermission`, `ReflectPermission`, `NetPermission`, `URLPermission`, `AuthPermission`, `LoggingPermission` và các loại liên quan.
- **JDK 26** tiếp tục deprecate-for-removal một số loại khác như `SocketPermission` và `SQLPermission`.
- **JDK 27** vẫn giữ nhiều lớp trong Java SE API, nhưng chúng không còn được JVM dùng làm security sandbox.

Một object `FilePermission` có thể còn được tạo hoặc so sánh theo một số methods, nhưng **không** được hiểu là OS đã cho phép đọc đường dẫn, hoặc một `java.policy` đã cấp quyền cho Java code.

Nguồn: [Oracle JDK 25 Release Notes — Permission classes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html), [Java SE 27 Deprecated API List](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html).

## 8. JAAS/Subject: một ví dụ có API thay thế thực sự

Không nên nói “mọi thứ liên quan Security Manager đều không có phương án thay thế”. **Không có một sandbox Security Manager tương đương trong Java SE**, nhưng một số tác vụ từng dùng API liên quan lại có API hiện đại khác.

`javax.security.auth.Subject.getSubject(AccessControlContext)` **luôn ném `UnsupportedOperationException`** từ JDK 24. `Subject.doAs` và `Subject.doAsPrivileged` vẫn bind Subject trong phạm vi action, nhưng đã deprecated for removal. Các API nên dùng:

- **`Subject.current()`**: trả Subject gắn với phạm vi thực thi của thread hiện tại, hoặc `null` khi không có.
- **`Subject.callAs(subject, Callable<T>)`**: chạy action trong một scope có Subject tương ứng.

Ví dụ không dùng deprecated Security Manager API, chạy từ Java 24:

```java
import java.security.Principal;
import javax.security.auth.Subject;

public final class ModernSubjectDemo {
    public static void main(String[] args) {
        Subject authenticated = new Subject();
        Principal identity = () -> "billing-service";
        authenticated.getPrincipals().add(identity);

        String name = Subject.callAs(authenticated, () -> {
            Subject current = Subject.current();
            if (current == null || current.getPrincipals().isEmpty()) {
                throw new SecurityException("Không có principal đã xác thực");
            }
            return current.getPrincipals().iterator().next().getName();
        });

        System.out.println(name); // billing-service
    }
}
```

**Cảnh báo:** Ví dụ chỉ chứng minh **cơ chế bind/read Subject**. `new Subject()` không xác thực danh tính; một request client **không được tự quyết định tên Subject** rồi coi mình đã đăng nhập. Hệ thống thật phải xác thực credential/token trước khi bind Subject, sau đó kiểm tra role/resource ownership ở service. `Subject.callAs` không tạo Java sandbox hay giới hạn code trong cùng JVM.

Nguồn: [Oracle — Migrate Subject.getSubject and Subject.doAs to current/callAs](https://docs.oracle.com/en/java/javase/25/security/migrating-from-deprecated-removal-subject-getsubject-subject-doas-methods-subject-current-subject-callas-methods.html), [JDK 27 Subject Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/security/auth/Subject.html).

## 9. Có thể thay Security Manager bằng gì trên JDK hiện hành?

**Không có một API Java SE mới thay toàn bộ Security Manager.** Các giải pháp khác nhau tùy **mục tiêu bảo vệ**:

| Mục tiêu bảo mật cũ | Giải pháp không còn dùng được | Hướng giải quyết còn áp dụng |
| --- | --- | --- |
| Cấm plugin không tin cậy đọc file của host | `FilePermission`/`java.policy` trong cùng JVM | **Process/container riêng**, user OS có quyền tối thiểu, read-only mounts, secrets tách rời |
| Hạn chế socket/egress của plugin | `SocketPermission` trong Java policy | Firewall, network namespace, egress policies, deny-by-default routing |
| Kiểm soát vai trò của user trên tài liệu | `AccessController.checkPermission` gắn với Java codebase | **Application authorization** trên authenticated principal, roles/scopes, tenant ownership |
| Không cho plugin tự gọi `System.exit` | Override `SecurityManager.checkExit` | **Worker process** và supervisor; instrumentation cho các use case hẹp trong code tin cậy |
| Giới hạn CPU, bộ nhớ, số process | Java policy/permission checks | cgroups/containers/resource quotas, timeouts, job objects |
| Cho một service “nâng quyền” thao tác dữ liệu | `doPrivileged` và stack-based permission grants | Service separation, OS credentials, KMS/secret delegation, audited privileged API |
| Chỉ cho phép một số module gọi native code | Security Manager policies | JEP 472 `--enable-native-access`, giới hạn modules/JNI/FFM **và** OS sandbox |
| Chặn reflective/internal Java access | Permission checks cũ | JPMS encapsulation, kiểm soát exports/opens; đây không phải sandbox OS |
| Kiểm soát nguồn thư viện/plug-in | Tin code có policy là an toàn | SBOM, artifact signing, verification, patch management, cách ly tiến trình |

### 9.1. Authorization của ứng dụng thay cho permission check

Mã sau dùng `PrincipalContext` **do tầng xác thực tin cậy tạo ra**, kiểm tra **quyền nghiệp vụ** trên một tài nguyên cụ thể:

```java
import java.util.Objects;
import java.util.Set;

public final class ResourceAuthorization {
    public record PrincipalContext(
            String userId,
            String tenantId,
            Set<String> permissions) {}

    public record Document(
            String documentId,
            String tenantId,
            String content) {}

    public static String readDocument(
            PrincipalContext principal, Document document) {
        Objects.requireNonNull(principal);
        Objects.requireNonNull(document);

        if (!principal.permissions().contains("documents:read")) {
            throw new SecurityException("Thiếu quyền đọc tài liệu");
        }
        if (!principal.tenantId().equals(document.tenantId())) {
            throw new SecurityException("Không thuộc tenant");
        }
        return document.content();
    }
}
```

**Điều kiện bảo mật thực tế:**

1. Không tạo `PrincipalContext` trực tiếp từ tham số JSON do người dùng tự gửi. Xác thực JWT/session/OIDC/mTLS tại trust boundary và kiểm tra issuer, audience, expiry, signature, revoked credentials.
2. Đối chiếu role/scopes với **resource thật** đã tra từ storage và tenant ownership, không chỉ với tenant ID do client truyền.
3. Áp dụng chính sách nhất quán trên **mọi** endpoint, background job, batch và đường dùng database; không cho bỏ qua helper authz.
4. Ghi audit events phù hợp, nhưng không log credentials/secrets.
5. Mã trên chỉ là **authorization logic trong ứng dụng tin cậy**, không phải sandbox chống một plugin Java ác ý có khả năng chạy cùng process và truy cập object khác.

Khi file/network là tài nguyên đích, **OS permissions vẫn phải giới hạn process**. Ví dụ `Files.readString` có thể ném `AccessDeniedException` nếu user OS không có quyền; không cần và không nên tạo `new FilePermission(...)` để mô phỏng API cũ.

### 9.2. Sandbox code không tin cậy phải có ranh giới process/OS

`ClassLoader`, `ModuleLayer` và JPMS giúp tổ chức namespaces/encapsulation. Chúng **không** thay ranh giới tài nguyên của Security Manager cũ hoặc kiểm soát mọi system calls của code chạy trong JVM.

```mermaid
flowchart LR
    A["Ứng dụng chính: có credentials"] --> B["IPC/RPC với xác thực và quotas"]
    B --> C["Plugin worker process riêng"]
    C --> D["OS identity tối thiểu, mounts read-only"]
    D --> E["Network egress/CPU/RAM/time limits"]
```

Phân tách plugin vào process/container riêng, cấp danh tính OS tối thiểu, giới hạn các volume được mount và cấm truy cập secrets của host. Tùy OS, dùng seccomp/AppArmor/SELinux/Windows sandbox hoặc hypervisor. Một container chạy `--privileged`, mount Docker socket hoặc host secrets **không** tự an toàn; phải đánh giá threat model và kiểm thử.

### 9.3. Java agent chỉ là interception hẹp

Oracle JDK 27 mô tả ví dụ **Java agent dùng Class-File API** để sửa bytecode khi class load và chặn `System.exit` ở một số class. Đây là công cụ để **instrumentation**, quan sát hoặc áp một rule lên **code được kiểm soát**, không phải cơ chế sandbox không thể vượt qua. Khi chạy code thực sự không tin cậy, vẫn cần process isolation để bảo vệ service.

Nguồn: [Oracle JDK 27 — Migrating Away and an Agent that Blocks System.exit](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html).

## 10. RMI Remote Code Downloading: cơ chế đã bị loại bỏ dù API RMI còn

`java.rmi.server.RMIClassLoader` vẫn có API và service-provider mechanism trong Java hiện hành. Tuy nhiên, tính năng **remote code downloading** cũ — tải class từ codebase do peer RMI cung cấp — **đã bị loại** vì trước đây phụ thuộc vào Security Manager để xử lý code không tin cậy.

**Không** giải quyết bằng cách khôi phục `-Djava.security.manager`; JDK 24+ không cho bật. Khi hệ thống cần cập nhật plugin/remote components, dùng **artifact registry tin cậy, kiểm tra provenance/chữ ký/checksum, pin version** và deploy rõ ràng. Nếu buộc thực thi third-party code chưa tin cậy, phải tách process với giới hạn OS.

**Không nhầm:** tồn tại `RMIClassLoader` không có nghĩa tính năng tải mã chưa xác thực từ peer theo chính sách cũ vẫn còn. Một RMI service có class files đóng gói sẵn vẫn là use case khác với remote code downloading.

## 11. Kiểm kê phụ thuộc từ code đến launch configuration

### 11.1. Tìm dấu vết Security Manager trong mã nguồn

Tìm trong source app, dependency phù hợp và phần cấu hình:

```text
System.getSecurityManager(
System.setSecurityManager(
new SecurityManager(
extends SecurityManager
AccessController.checkPermission(
AccessController.doPrivileged(
AccessController.getContext(
AccessControlContext
java.security.Policy
Policy.setPolicy(
java.security.Permission
new FilePermission(
new SocketPermission(
Subject.getSubject(
Subject.doAs(
RMISecurityManager
RMIClassLoader
java.security.manager
java.security.policy
java.policy
package.access
package.definition
```

Đây là **danh sách gợi ý kiểm kê**, không phải danh sách xóa tự động: `checkPermission` có thể là tên helper authorization của framework còn đang đúng; `java.security` chứa JCA/JSSE APIs còn được hỗ trợ; `RMIClassLoader` có các công dụng local/classloader khác.

### 11.2. Dùng `jdeprscan` trên binary hiện có

`jdeprscan` kiểm tra sử dụng **deprecated Java SE APIs**, bao gồm nhóm **deprecated for removal**. Ví dụ chạy bằng JDK 27:

```bash
java -version
jdeprscan --help
jdeprscan --release 27 --for-removal --class-path "libs/*" app.jar
jdeprscan --release 27 --for-removal --class-path "libs/*" build/classes
```

Nếu dùng JDK 25, thay `--release 27` bằng `--release 25` và sử dụng scanner của toolchain đó. Trên Windows, khi truyền nhiều thư mục trong classpath thì dùng **dấu `;` thay `:`**. Đọc `jdeprscan --help` của JDK thực để xác nhận release được hỗ trợ.

**Giới hạn cần ghi rõ:**

- Quét `jdeprscan` là **static binary analysis** cho Java SE deprecated APIs; không phát hiện mọi API của bên thứ ba.
- Có thể báo thiếu class nếu classpath không đầy đủ; phải thêm dependency để giảm false negatives.
- Reflection, generated code, native code hoặc dynamically loaded plugin có thể không được phân tích đủ.
- Kết quả không chứng minh method đã chạy, cũng không đọc startup flags hoặc policy files.
- Code vẫn có thể dùng API cũ qua một library không có source; phải cập nhật/review transitive dependencies.

Với code do team quản lý, bật:

```text
javac -Xlint:removal ...
```

Tùy cấu hình, warnings có thể được bật thành lỗi CI. **Không** dùng `@SuppressWarnings("removal")` trên toàn dự án như biện pháp migration; trong ví dụ compatibility probe, nó chỉ giúp trình bày hành vi.

### 11.3. Đừng bỏ kiểm kê launcher configs

Một codebase không import `SecurityManager` vẫn có thể **không khởi động** nếu scripts còn cờ `-Djava.security.manager=allow`. Cần kiểm tra:

- Dockerfile/entrypoint, Kubernetes/Helm, systemd và Windows service wrappers.
- Maven Surefire/Failsafe `argLine`, Gradle `Test`/`JavaExec`, IDE run configurations.
- `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS` và các `@argfiles`.
- App server/container wrapper, plugin frameworks và test sandbox setups.
- `java.policy` hoặc custom `Policy` được cấu hình gián tiếp trong scripts hoặc libraries.

Đừng chỉ sửa `pom.xml` rồi giả định launch args của production cũng đã được cập nhật; kiểm tra **command line thực** và logs trên image phân phối.

## 12. Test matrix để xác minh chuyển đổi

| Thử nghiệm | Dữ liệu/điều kiện | Kết quả mong đợi trên JDK 24–27 |
| --- | --- | --- |
| Startup không có cờ cũ | `java -jar app.jar` | JVM startup bình thường (nếu app hợp lệ) |
| Bật manager từ CLI | `-Djava.security.manager=allow` | **Lỗi khởi tạo VM** trước `main` |
| Đọc manager | `System.getSecurityManager()` | `null` |
| Cài manager | `System.setSecurityManager(null)` | `UnsupportedOperationException` |
| `doPrivileged` | Action trả dữ liệu | Action vẫn chạy, **không nâng quyền** |
| Direct `checkPermission` | `AccessController.checkPermission` | `AccessControlException` |
| Cài policy cũ | `Policy.setPolicy(null)` | `UnsupportedOperationException` |
| Dùng Subject lookup cũ | `Subject.getSubject(context)` | `UnsupportedOperationException` |
| Dùng Subject mới | `Subject.current/callAs` | Subject bind đúng trong phạm vi action |
| OS từ chối đọc file | Process không có quyền read | I/O exception theo OS, bất kể không có Security Manager |
| Người dùng thiếu quyền nghiệp vụ | Request có role/tenant không hợp lệ | Service **từ chối** theo authorization policy |
| Plugin chạy riêng | Worker bị giới hạn file/network | OS/container policy chặn truy cập trái phép |
| RMI remote downloading cũ | Client/server cố load class remote codebase | Không có cơ chế tải class cũ |
| Quét deprecated APIs | `jdeprscan --for-removal` | Có inventory và chủ sở hữu cho mỗi rủi ro |
| Java 27 | API Security Manager còn trong class library | Build có thể thấy API, nhưng không thể bật manager |

**Tiêu chí pass:** không chỉ “compile được” hoặc “không bị warning”, mà phải xác minh **startup, business workflows, authentication, authorization, tenant isolation, OS restrictions và khả năng chạy code chưa tin cậy**. Một test sạch warning nhưng đã xóa hết permission checks nghiệp vụ sẽ **không an toàn**.

### 12.1. Lựa chọn thử nghiệm production

Đối với service mới, dùng **JDK 25 LTS hoặc một JDK hiện hành đã được phê duyệt** làm baseline. Java 24 non-LTS chỉ cần khi hệ thống phải tái hiện hành vi JEP 486 từ lúc xuất hiện. Không so hiệu năng hoặc khả năng startup giữa Java 17 và 27 rồi quy mọi thay đổi cho Security Manager: JIT, GC, TLS, virtual threads, Class-File API, native access và nhiều cơ chế khác cũng đã thay đổi.

### 12.2. Kịch bản kiểm thử chức năng và an toàn

1. Khởi động service với runtime flags mới, không `-Djava.security.manager`.
2. Gọi các endpoint có authz, thử user thiếu role, sai tenant, session hết hạn; xác nhận đều bị từ chối.
3. Kiểm tra file/network access dưới user OS có quyền tối thiểu, không phải root/administrator.
4. Nếu có plugin/JS scripting động, thử chạy trong **worker process cô lập**, bảo đảm không đọc secrets của host hoặc thoát ra network tùy ý.
5. Chạy JAAS/Subject use cases bằng `current/callAs`; không sử dụng `getSubject`.
6. Kiểm tra dependency scan, startup logs và pipeline trên OS/container thực tế.
7. Rollout qua canary có tiêu chí rollback cho lỗi authorization, data exposure hoặc integration failures.

## 13. Kế hoạch chuyển đổi ở cấp dự án

Giả sử hệ thống Java 17 từng dùng Security Manager để cấp `java.policy` cho plugin, và có thư viện `doPrivileged`.

**Bước 1 — Phân loại phụ thuộc.** Liệt kê startup flags, subclasses `SecurityManager`, `Policy`/`Permission` checks, `AccessController` wrappers, `Subject`/JAAS và RMI codebase loading. Mỗi mục có owner, mã nguồn hoặc dependency, mức rủi ro và use case.

**Bước 2 — Phân tách mục tiêu.** Cái nào chỉ là compatibility shim có thể xóa; cái nào bảo vệ dữ liệu không được phép mất; cái nào là security boundary cho third-party code và bắt buộc đổi process architecture.

**Bước 3 — Thay bằng phương án hiện hành.** Dùng service-level authorization cho business rights, OS/container isolation cho plugin, `Subject.current/callAs` cho subject scoping. Không thay bằng policy file hay một cờ JVM bí mật.

**Bước 4 — Test trước khi rollout.** `jdeprscan` và lint, smoke/integration/E2E tests, negative authorization tests, kiểm thử OS permissions, crash/recovery và logs. Đảm bảo policies vẫn bảo vệ nội dung nhạy cảm.

**Bước 5 — Duy trì.** Khi vendor cập nhật JDK hoặc dependency, chạy lại scan và regression. Theo dõi release notes để biết **khi nào API thực sự bị xóa**, không tự suy phiên bản.

```mermaid
flowchart TD
    A["Inventory code/dependencies/launch flags"] --> B{"Cố bật Security Manager?"}
    B -- "Có" --> C["Gỡ flags / custom manager"]
    B -- "Không" --> D["Quét API deprecated"]
    C --> D
    D --> E{"Cần permission checks / sandbox?"}
    E -- "Business authz" --> F["Thay bằng application policy"]
    E -- "Untrusted plugin" --> G["Process + OS isolation"]
    E -- "Chỉ compatibility" --> H["Loại bỏ wrappers cũ"]
    F --> I["Test startup + denial + isolation"]
    G --> I
    H --> I
    I --> J["Canary, release, monitor"]
```

## 14. Những hiểu nhầm cần sửa

**“JDK 24 đã xóa hẳn lớp `SecurityManager`.”** Sai. Cơ chế đã bị vô hiệu hóa vĩnh viễn, nhưng class/method vẫn còn trong API JDK 27 và được deprecated for removal.

**“Do `getSecurityManager()==null`, Java không còn bảo mật nữa.”** Sai. OS permissions, JCA/JSSE, TLS, module checks, authentication và application authorization vẫn cần và vẫn hoạt động.

**“`doPrivileged` cho phép vượt qua OS file permissions.”** Sai. Nó không cấp quyền mới và không vượt OS ACL.

**“`AccessController.checkPermission` sẽ cho qua vì manager không tồn tại.”** Sai. Chính method direct-check này **luôn ném `AccessControlException`** trên JDK 24+.

**“Chỉ cần xóa flag Security Manager là mọi plugin không tin cậy an toàn.”** Sai. Phải có security boundary khác, thường là process/OS isolation.

**“`java.policy` bị xóa tức Java không còn `java.security`.”** Sai. `java.security` vẫn cấu hình bảo mật mật mã/JCA, độc lập với policy của Security Manager.

**“Vì `Subject` còn nên `Subject.getSubject(context)` vẫn chạy.”** Sai. Method này luôn ném `UnsupportedOperationException`; dùng `Subject.current/callAs`.

**“Các `Permission` class vẫn compile nên policy cũ hoạt động.”** Sai. Class availability không đồng nghĩa JVM áp dụng grants. Nhiều permission types bị deprecated ở JDK 25/26.

**“ClassLoader riêng đủ cô lập mã độc.”** Sai. Classloader không phải OS sandbox; code untrusted có thể chia sẻ quyền process và native libraries.

**“Tất cả `SecurityException` không còn ý nghĩa.”** Sai. Các exception và kiểm tra authorization do ứng dụng đặt ra vẫn có thể hợp lệ.

## 15. Checklist cuối cùng trước khi nâng JDK

- [ ] Phân biệt **JDK 24 permanently disabled** và **API vẫn tồn tại trên JDK 27**.
- [ ] Bỏ cờ `-Djava.security.manager=allow/default` cùng custom manager startup options.
- [ ] Xóa code cài `System.setSecurityManager`/`Policy.setPolicy`; không catch rồi bỏ lỗi.
- [ ] Thay direct `AccessController.checkPermission` và `AccessControlContext` checks bằng mô hình authorization thực.
- [ ] Giảm/loại wrapper `doPrivileged` nếu toàn bộ runtime được hỗ trợ đã từ Java 24 trở lên.
- [ ] Chuyển `Subject.getSubject` sang `Subject.current` và `Subject.doAs` sang `Subject.callAs` khi phù hợp.
- [ ] Rà soát RMI codebase loading; không tái bật remote code downloading dựa vào flags cũ.
- [ ] Xóa cấu hình `java.policy` grants không còn tác dụng, nhưng giữ `java.security`, TLS/crypto/keystore policies.
- [ ] Chạy `jdeprscan --release <target> --for-removal`, compiler warnings và review dependency artifacts.
- [ ] Kiểm tra hệ thống không dựa vào `SecurityManager` làm sandbox cho plugin.
- [ ] Áp chính sách least privilege tại OS/container/process, giới hạn filesystem/network/secrets.
- [ ] Xác minh yêu cầu xác thực/authorization theo user, tenant, role và data ownership bằng negative tests.
- [ ] Không chạy app có quyền OS vượt mức cần thiết chỉ để các legacy permission tests không còn lỗi.
- [ ] Cập nhật dependency/profiler/agent và theo dõi ngày API chính thức bị xóa trong JDK tương lai.
- [ ] Production mới chọn **JDK còn được hỗ trợ**, không giữ JDK 24 non-LTS chỉ vì mã cũ từng dùng Security Manager.

## 16. Câu hỏi ôn tập

**1. Java 27 còn class `SecurityManager` không?** Có, nhưng deprecated for removal và không thể được cài làm system manager.

**2. Vì sao `System.setSecurityManager(null)` vẫn lỗi?** Vì từ JDK 24 method luôn ném `UnsupportedOperationException` dù giá trị truyền vào là gì.

**3. `doPrivileged` trên JDK 27 có cấp đặc quyền vượt OS ACL không?** Không; callback chạy như Java code bình thường.

**4. Vì sao direct `AccessController.checkPermission` thất bại dù Java API đọc file không gọi Security Manager?** Vì method direct check đã đổi sang luôn từ chối; Java file API không còn thực hiện cơ chế check cũ.

**5. Policy JDK cũ có thể được cài lại bằng `Policy.setPolicy` không?** Không; method này luôn `UnsupportedOperationException`.

**6. Có thể dùng `Subject.current()` mà không bật Security Manager không?** Có. Nó lấy Subject gắn vào scope qua `Subject.callAs` và không phụ thuộc sandbox cũ.

**7. `java.security` có phải bị xóa cùng `java.policy` không?** Không. `java.security` vẫn là cấu hình security providers/algorithms của JDK.

**8. Nếu plugin không tin cậy chạy trong cùng JVM, module path có thay sandbox không?** Không; phải cân nhắc process/OS isolation.

**9. `jdeprscan` có phát hiện flag `-Djava.security.manager` trong container entrypoint không?** Không. Phải kiểm tra riêng cấu hình runtime.

**10. JDK nào sẽ xóa toàn bộ Security Manager APIs?** Tài liệu Java 27 chỉ nêu **một release tương lai**, chưa có cơ sở gắn với một số phiên bản xác định.

## Tài liệu tham khảo chính thức

1. [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486): hành vi JDK 24 và lộ trình xóa API.
2. [JEP 411 — Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411): lịch sử deprecated ở Java 17.
3. [Oracle Java 24 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html): mô tả ngay tại release gốc.
4. [Oracle Java 27 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html): bảng behavior của `System`, `Policy`, `AccessController`, `Subject`, RMI, properties.
5. [Oracle Java 27 — Deprecated API List](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html): chứng cứ class/method vẫn hiện diện, nhưng marked for removal.
6. [Oracle JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html): những permission classes mới deprecated-for-removal.
7. [Java 27 SecurityManager Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/SecurityManager.html), [AccessController Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/AccessController.html), [Policy Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/Policy.html): API contracts hiện hành.
8. [Oracle — Migrating Subject.getSubject/doAs to Subject.current/callAs](https://docs.oracle.com/en/java/javase/25/security/migrating-from-deprecated-removal-subject-getsubject-subject-doas-methods-subject-current-subject-callas-methods.html): replacement JAAS APIs.
9. [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): di trú ứng dụng và phụ thuộc liên quan.
10. [Oracle JDK 27 — jdeprscan](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html): hướng dẫn quét deprecated APIs ở binary Java.
11. [Oracle Secure Coding Guidelines for Java SE](https://www.oracle.com/java/technologies/javase/seccodeguide.html): chỉ áp dụng các hướng dẫn `doPrivileged`/Security Manager lịch sử cho JDK **trước 24**.
12. [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): quyền native riêng từ JDK 24, không phải Security Manager.
13. [JEP 484 — Class-File API](https://openjdk.org/jeps/484): cơ chế bytecode instrumentation tiêu chuẩn, không phải in-process security sandbox.

> **Ghi nhớ:** Nói **“Security Manager đã bị vô hiệu hóa vĩnh viễn từ Java 24”** là chính xác; nói **“toàn bộ Security Manager API đã bị xóa khỏi Java 24–27”** là sai. Nhiều method vẫn có mặt để giữ tương thích tạm thời nhưng không còn hành vi sandbox: `getSecurityManager` trả null, `doPrivileged` chạy trực tiếp, direct checks luôn từ chối, `setSecurityManager` không thể bật lại. Với ứng dụng mới, cần **authorization theo danh tính** và **process/OS isolation** thay vì dựa vào `java.policy`, đồng thời xử lý các deprecated APIs trước khi chúng được xóa ở JDK tương lai.


