# Hành vi `System.getSecurityManager` và `System.setSecurityManager` từ Java 24

## 1. Mục tiêu và trạng thái hiện hành

**Java Security Manager** từng cho phép mã Java kiểm tra một số thao tác nhạy cảm theo chính sách quyền (*permission policy*), chẳng hạn đọc tệp, kết nối mạng hoặc thoát JVM. **JEP 486 — Permanently Disable the Security Manager** trong **Java 24** đã **vô hiệu hóa vĩnh viễn** cơ chế này.

Bài học thuộc chương **Security Manager bị vô hiệu hóa** của học phần **`JAVA_VERSION_JAVA24`**. Đề tài trực tiếp là **hành vi của `System.getSecurityManager()` và `System.setSecurityManager(...)`**, cách đọc đúng các lỗi lúc khởi động, và cách sửa code đã từng dựa vào Security Manager mà **không tái sử dụng kiến thức legacy làm biện pháp bảo vệ hiện nay**.

Sau bài học, bạn có thể:

1. Giải thích tại sao `System.getSecurityManager()` **luôn trả `null`** trên JDK 24+.
2. Dự đoán chính xác `System.setSecurityManager(...)` **luôn ném `UnsupportedOperationException`**, **kể cả khi đối số là `null`**.
3. Biết rằng các tùy chọn `-Djava.security.manager=allow`, `default` hoặc một custom manager **không bật lại cơ chế** mà làm JVM thất bại khi khởi tạo.
4. Phân biệt **mã legacy vẫn chạy** và **mã legacy vẫn bảo đảm phân quyền** — hai điều này không tương đương.
5. Nhận diện các API cũ liên quan như `AccessController` và `Policy` đã thay đổi hành vi.
6. Chọn cơ chế thay thế theo mục tiêu: authorization nghiệp vụ, isolation với mã không tin cậy, hay interception/observability.
7. Lập kiểm thử và checklist nâng JDK mà không đánh đồng Java Security Manager với **toàn bộ hệ thống bảo mật của Java**.

### 1.1. Mốc phiên bản: Java 17 đến JDK mới

| Phiên bản | Mốc | Ý nghĩa |
| --- | --- | --- |
| **Java 17** | **JEP 411** | Security Manager được đánh dấu **deprecated for removal** |
| **Java 18–23** | Giai đoạn chuyển tiếp | Có thể gặp cấu hình cũ và các lời gọi Security Manager có điều kiện; chỉ phù hợp khi khảo sát hệ thống legacy |
| **Java 24** | **JEP 486** | Security Manager **vĩnh viễn bị vô hiệu hóa**, không thể bật từ dòng lệnh hoặc cài lúc chạy |
| **Java 25–27** | Hành vi kế thừa | `getSecurityManager` luôn `null`; `setSecurityManager` luôn ném `UnsupportedOperationException`; API còn tồn tại nhưng **deprecated for removal** |
| **JDK tương lai** | Mục tiêu loại API | Các API Security Manager có thể được xóa hẳn; **không khẳng định một phiên bản xóa chưa được ấn định** |

**Quan trọng:** Java 24 **không đồng nghĩa xóa ngay chữ ký hai phương thức khỏi `java.lang.System`**. Mã gọi chúng có thể vẫn **biên dịch với cảnh báo `[removal]`**, nhưng **không còn hành vi permission checking trước đây**. Cần gỡ bỏ dependency trong mã nguồn thay vì chỉ tắt compiler warnings.

> **Định hướng còn hiệu lực:** Không hướng dẫn cách cài `SecurityManager` như một giải pháp mới, không cung cấp policy mẫu để “sandbox ứng dụng”. Những đoạn code gọi API cũ bên dưới **chỉ nhằm học cách chẩn đoán và di trú**.

## 2. Security Manager từng làm gì — và điều gì đã biến mất?

### 2.1. Permission-policy model (lịch sử)

Trong một ứng dụng có Security Manager trước đây, một số Java Platform API có thể tham vấn manager khi thực hiện thao tác nhạy cảm:

```text
                   Java application
                          |
                          v
                 Files / Socket / ...
                          |
                          v
                 Security Manager
                          |
                   permission check
                    /           \
                 granted        denied
                   |              |
                   v              v
                 tiếp tục     SecurityException
```

Trên Java 24+, **Security Manager không còn được kích hoạt**. Các kiểm tra được đặt trong Java Platform API chỉ vì Security Manager **không còn chặn theo policy cũ**. Đây là thay đổi quan trọng nếu ứng dụng từng chạy plugin hoặc script không tin cậy trong **cùng JVM** và trông đợi manager ngăn đọc/ghi tệp hay kết nối mạng.

### 2.2. Không nhầm với “Java không còn bảo mật”

Việc Security Manager bị vô hiệu **không tắt** những cơ chế khác:

- TLS/HTTPS, JCA/JCE, chữ ký số, `KeyStore`, các API KDF/mật mã hậu lượng tử theo trạng thái JDK.
- Xác thực và phân quyền **do ứng dụng** thực hiện.
- Java Platform Module System (JPMS) và kiểm soát đóng gói module.
- Quyền tệp và mạng của hệ điều hành, tài khoản dịch vụ, container và OS sandbox.
- Native-access restrictions của JNI/FFM khi được JDK áp dụng.

Tuy nhiên các cơ chế này **không phải** “nút bật lại Security Manager”. Chúng giải quyết **những lớp vấn đề khác nhau**; cần kết hợp phù hợp với threat model.

## 3. `System.getSecurityManager()`: luôn `null`

### 3.1. Hợp đồng JDK 24+

```java
SecurityManager manager = System.getSecurityManager();
System.out.println(manager == null); // true
```

Trên JDK 24 và các JDK sau còn giữ phương thức này, `getSecurityManager()` **luôn trả `null`**. Nó **không** trả một manager bất biến, không trả manager “mặc định” và không phản ánh bất kỳ permission policy đang được áp dụng.

Trong Javadoc JDK 27, phương thức vẫn có `@Deprecated(since="17", forRemoval=true)`. **Không sử dụng lời gọi này cho code mới** và không lấy `getSecurityManager() == null` làm bằng chứng “service đã kiểm soát được mọi quyền”.

### 3.2. Mẫu code compatibility dễ gây hiểu nhầm

```java
// LEGACY ONLY: không dùng làm authorization mới.
SecurityManager sm = System.getSecurityManager();
if (sm != null) {
    sm.checkRead(filePath);
}
doWork();
```

Trên JDK 24+, `sm` luôn `null`, nên:

- Nhánh `sm.checkRead(...)` **không bao giờ chạy**.
- `doWork()` có thể vẫn chạy bình thường.
- Nếu đây chỉ là phần hỗ trợ tùy chọn cho một manager **do ứng dụng cũ** cài đặt, thư viện có thể vẫn tương thích về chức năng.
- Nếu đây là **kiểm tra duy nhất** ngăn plugin truy cập dữ liệu nhạy cảm, **lớp bảo vệ đã mất**.

Nhiều lỗi migration nguy hiểm không phải lỗi crash, mà là **ứng dụng tiếp tục hoạt động với giả định phân quyền không còn đúng**.

### 3.3. Mẫu logic không an toàn

```java
// LEGACY UNSAFE: logic này không xác định mức độ an toàn của ứng dụng.
boolean isSandboxDisabled = System.getSecurityManager() == null;
```

Biểu thức trên luôn `true`, bất kể ứng dụng có dùng process isolation, authn/authz, chính sách mạng hoặc quyền OS phù hợp hay không. **Không quyết định có được thực thi đoạn code không tin cậy dựa vào điều kiện này**.

## 4. `System.setSecurityManager(...)`: luôn thất bại

### 4.1. Không cài mới được

```java
// LEGACY ONLY: sẽ ném UnsupportedOperationException trên Java 24+.
System.setSecurityManager(new SecurityManager());
```

JDK 24+ luôn ném:

```text
java.lang.UnsupportedOperationException:
    Setting a Security Manager is not supported
```

Đây là loại ngoại lệ `UnsupportedOperationException`, **không phải** `SecurityException` hoặc một cảnh báo có thể bỏ qua. Thông điệp trên được tài liệu Oracle ghi nhận; khi kiểm thử nên xác minh **loại ngoại lệ**, không hardcode toàn bộ message/stack trace theo từng vendor và phiên bản.

### 4.2. Truyền `null` cũng ném ngoại lệ

Một hiểu lầm thường gặp:

```java
// LEGACY ONLY: trước đây có thể dùng để gỡ manager.
System.setSecurityManager(null);
```

**Trên Java 24+, dòng này vẫn ném `UnsupportedOperationException`.** Setter **không còn hoạt động kể cả như một no-op khi đối số là `null`**. Điều này có thể làm lỗi shutdown hooks, teardown của test, hoặc khối `finally` trong mã cũ.

| Câu lệnh | Hành vi JDK 24+ | Tác động thường gặp |
| --- | --- | --- |
| `System.getSecurityManager()` | `null` | Bỏ qua các nhánh `if (sm != null)` |
| `System.setSecurityManager(new SecurityManager())` | `UnsupportedOperationException` | Startup/initialization thất bại |
| `System.setSecurityManager(null)` | **Vẫn** `UnsupportedOperationException` | Cleanup/shutdown/teardown thất bại |
| `new SecurityManager().checkRead(path)` | Phương thức `check*` trực tiếp ném `SecurityException` | Không tạo được policy engine thay thế |
| `System.getSecurityManager() == null` | `true` | Không cho biết trạng thái authorization/isolation thực tế |

### 4.3. API deprecated-for-removal không còn là hợp đồng lâu dài

`SecurityManager`, `System.getSecurityManager` và `System.setSecurityManager` được đánh dấu **deprecated for removal** từ Java 17. Một số bản JDK hiện hành vẫn có chữ ký để giảm số lỗi biên dịch, nhưng setter **không chạy được**.

**Không “sửa” bằng `@SuppressWarnings("removal")`**, cũng không đặt `try/catch (UnsupportedOperationException ignored)` rồi tiếp tục chạy code không tin cậy. Cần **thiết kế lại hành vi bảo vệ**, sau đó gỡ lời gọi cũ khỏi production.

## 5. Ví dụ tự chứa kiểm tra cả `get` và `set`

Tạo file **`SecurityManagerBehaviorDemo.java`**:

```java
public final class SecurityManagerBehaviorDemo {
    public static void main(String[] args) {
        // API deprecated được dùng ở đây CHỈ để kiểm chứng migration.
        System.out.println("getIsNull="
            + (System.getSecurityManager() == null));

        try {
            System.setSecurityManager(null);
            System.out.println("UNEXPECTED: set(null) succeeded");
        } catch (UnsupportedOperationException expected) {
            System.out.println("setNull="
                + expected.getClass().getSimpleName());
        }

        try {
            System.setSecurityManager(new SecurityManager());
            System.out.println("UNEXPECTED: set(instance) succeeded");
        } catch (UnsupportedOperationException expected) {
            System.out.println("setInstance="
                + expected.getClass().getSimpleName());
        }

        System.out.println("stillNull="
            + (System.getSecurityManager() == null));
    }
}
```

Với JDK **24 trở lên**:

```bash
java --version
javac -Xlint:removal SecurityManagerBehaviorDemo.java
java SecurityManagerBehaviorDemo
```

**Cảnh báo `[removal]` từ compiler là dự kiến**, vì ví dụ cố tình nhắc tới API legacy. Đầu ra runtime:

```text
getIsNull=true
setNull=UnsupportedOperationException
setInstance=UnsupportedOperationException
stillNull=true
```

Chạy ví dụ ở môi trường thử nghiệm; **không sao chép những lời gọi setter vào startup path production**.

### 5.1. Kiểm chứng trực tiếp trên OpenJDK 25.0.1

Những lời gọi tương đương đã được kiểm tra trong JShell trên OpenJDK 25.0.1:

```text
System.getSecurityManager() == null
  → true

System.setSecurityManager(null)
  → UnsupportedOperationException:
    Setting a Security Manager is not supported

System.setSecurityManager(new SecurityManager())
  → UnsupportedOperationException
```

Đây là **hành vi được JEP 486 và tài liệu Oracle JDK 24/27 quy định**, không chỉ kết quả ngẫu nhiên của một máy.

## 6. Không thể bật lại bằng startup flags

### 6.1. Những cấu hình legacy hiện gây lỗi khởi động

Từ Java 24, JVM **không cho bật Security Manager** bằng các dạng:

```bash
# CÁC LỆNH LEGACY KHÔNG NÊN CHẠY TRONG PRODUCTION JDK 24+:
java -Djava.security.manager -jar app.jar
java -Djava.security.manager=allow -jar app.jar
java -Djava.security.manager=default -jar app.jar
java -Djava.security.manager=com.example.CustomSecurityManager -jar app.jar
```

Dạng `-Djava.security.manager=""` cũng bị từ chối. Để thử mà không cần file JAR:

```bash
# Linux/macOS
java -Djava.security.manager=allow -version
```

Trên **Windows PowerShell 5.1**, nên **đặt toàn bộ đối số `-D...` trong dấu nháy** khi gọi native executable:

```powershell
java '-Djava.security.manager=allow' -version
```

Lỗi điển hình:

```text
Error occurred during initialization of VM
java.lang.Error: A command line option has attempted to allow or
enable the Security Manager. Enabling a Security Manager is not supported.
```

JVM **dừng khi khởi tạo, trước khi chạy `main`**. Không thể chữa bằng `try/catch` trong `main` hoặc cờ `--enable-preview`. Hãy **loại bỏ tham số bật manager**.

### 6.2. `disallow` và policy file không còn điều khiển bảo vệ

Trên OpenJDK 25.0.1, các lệnh sau vẫn khởi động:

```powershell
java '-Djava.security.manager=disallow' -version
java '-Djava.security.policy=obsolete.policy' -version
```

Nhưng:

- `disallow` là cấu hình lịch sử; Security Manager **đã không thể bật** từ Java 24, nên giá trị này không tạo chế độ security đặc biệt.
- `java.security.policy` không còn áp dụng permission policy của Security Manager. JVM khởi động được **không có nghĩa tệp `obsolete.policy` được dùng để chặn truy cập**.
- Tệp `$JAVA_HOME/conf/security/java.policy` đã được **gỡ khỏi JDK 24**.

Không nên tiếp tục mang theo những tùy chọn thừa. Đồng thời **đừng xóa rồi deploy ngay** nếu hệ thống trước kia thực sự dựa vào sandbox: trước hết phải thay đúng biện pháp bảo vệ đó.

### 6.3. Những nơi cần tìm VM arguments

- Các tập lệnh startup và cấu hình service/systemd trên Linux, macOS hoặc Windows.
- `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, Dockerfile và Kubernetes/Helm manifests.
- Gradle/Maven test JVM arguments, IDE run profiles, container entrypoint và application server.
- Các template deploy do bên thứ ba hoặc CI/CD duy trì.

Nếu lỗi **trước `main`**, kiểm tra toàn bộ nguồn VM options. Không cần sửa source Java khi nguyên nhân chỉ là một legacy JVM flag.

## 7. Các mẫu code cũ và hệ quả khác nhau

### 7.1. Library chỉ kiểm tra manager nếu có

```java
// LEGACY COMPATIBILITY ONLY:
SecurityManager sm = System.getSecurityManager();
if (sm != null) {
    sm.checkPermission(permission);
}
doWork();
```

Trên JDK 24+, `doWork()` vẫn chạy vì nhánh check permission bị bỏ qua. Nếu thư viện chỉ hỗ trợ tùy chọn cho ứng dụng có Security Manager, nó có thể vẫn hoạt động. **Nhưng nếu đây là rào chắn duy nhất cho một hành động nhạy cảm, rào chắn ấy không còn nữa.**

### 7.2. Library cố cài manager khi khởi động

```java
// LEGACY: sẽ ném UnsupportedOperationException.
System.setSecurityManager(new CustomSecurityManager());
```

Nếu một framework tự khởi tạo custom manager và **bắt rồi nuốt ngoại lệ**, nó có thể tiếp tục chạy **không còn các giới hạn** mà tác giả tin tưởng. Đây là rủi ro bảo mật, không chỉ là issue tương thích API.

### 7.3. Library gọi setter trong `finally` hoặc teardown

```java
// LEGACY: set(null) cũng ném UnsupportedOperationException.
try {
    runTest();
} finally {
    System.setSecurityManager(null);
}
```

Lời gọi này có thể **che giấu exception gốc** của `runTest`. Sửa bằng cách **gỡ toàn bộ chu trình cài/tháo Security Manager** và quản lý tài nguyên qua `AutoCloseable`/`try-with-resources` hay lifecycle thật sự của dependency.

### 7.4. Không coi `getSecurityManager() == null` là authorization

Ví dụ thay thế ở **tầng nghiệp vụ**:

```java
import java.util.Set;

public final class PermissionGate {
    public record User(String id, Set<String> permissions) {}

    public static void requireRead(User user) {
        if (user == null || user.permissions() == null
                || !user.permissions().contains("document:read")) {
            throw new SecurityException("Không có quyền đọc tài liệu");
        }
    }

    public static void main(String[] args) {
        var user = new User("reader-1", Set.of("document:read"));
        requireRead(user);
        System.out.println("AUTHORIZED");
    }
}
```

**Cực kỳ quan trọng:** `user` và `permissions` phải do **cơ chế authn/authz server-side đáng tin cậy xác định**, không được lấy nguyên từ field do client khai báo. Đây chỉ là minh họa một **authorization gate**, không phải sandbox hoàn chỉnh. Thực tế còn cần kiểm tra tenant, owner, scope, resource, OS permissions, chống path traversal và audit tùy bài toán.

## 8. `AccessController`, `Policy` và các API liên quan cũng đã đổi

JEP 486 không chỉ sửa hai phương thức của `java.lang.System`. Một số API của cơ chế permission cũ **trả kết quả bất biến**, một số **chạy action trực tiếp**, số khác **luôn ném ngoại lệ**. Không được suy ra rằng tất cả đều trở thành no-op.

### 8.1. `AccessController.doPrivileged` không còn nâng quyền

```java
// LEGACY ONLY: đoạn này vẫn chạy nhưng không tạo privilege đặc biệt.
String result = java.security.AccessController.doPrivileged(
    (java.security.PrivilegedAction<String>) () -> "completed"
);
System.out.println(result); // completed
```

Trên JDK 24+, các biến thể `doPrivileged` và `doPrivilegedWithCombiner` chạy hành động trực tiếp **như khi không có Security Manager**. Chúng không còn trao đặc quyền qua `java.policy`. Thư viện từng dùng chúng chỉ để tránh Security Manager permission checks có thể vẫn hoạt động; code mới không nên tiếp tục phụ thuộc vào API sắp bị loại bỏ.

**Ngược lại**, `AccessController.checkPermission(Permission)` **luôn ném `AccessControlException`**. Đây không phải cách mới để thực hiện business authorization.

### 8.2. `Policy` không còn quyết định quyền của Java Platform API

`Policy.getPolicy()` trả một đối tượng policy không cấp permission; phương thức `implies` của policy đó trả `false`. `Policy.setPolicy(...)` **luôn ném `UnsupportedOperationException`**. Vì JVM không còn chạy các **Security Manager permission checks** trước platform operations, kết quả `false` ở API policy **không tự ngăn một phép đọc file**.

| API cũ | Hành vi từ JDK 24 | Có thể làm authorization mới? |
| --- | --- | --- |
| `System.getSecurityManager()` | Luôn `null` | **Không** |
| `System.setSecurityManager(...)` | Luôn `UnsupportedOperationException` | **Không** |
| `AccessController.doPrivileged(...)` | Chạy action ngay, không elevation qua Security Manager | **Không** |
| `AccessController.checkPermission(...)` | Luôn `AccessControlException` | **Không** |
| `AccessControlContext.checkPermission(...)` | Luôn `SecurityException` | **Không** |
| `SecurityManager.check*` (gọi trực tiếp) | Luôn `SecurityException` | **Không** |
| `Policy.getPolicy()` | Policy không cấp quyền | **Không** |
| `Policy.setPolicy(...)` | Luôn `UnsupportedOperationException` | **Không** |
| `Permission.checkGuard(...)` | Luôn `SecurityException` | **Không** |

Một số Java Platform methods từng có mô tả “ném `SecurityException` nếu Security Manager từ chối” nay tiếp tục thực hiện thao tác **như khi không có manager**. Các phương thức `Thread.checkAccess()`, `ThreadGroup.checkAccess()` và `LogManager.checkAccess()` trở thành no-op theo tài liệu Oracle.

### 8.3. `SecurityException` không bị xóa

**Không có nghĩa mọi Java API sẽ không bao giờ ném `SecurityException`.** Các code nghiệp vụ (như `PermissionGate`), provider, security API và các lớp kiểm soát khác vẫn có thể dùng `SecurityException` theo hợp đồng riêng.

Thay đổi của JEP 486 là **mất đường kiểm tra permission theo Security Manager** ở những chỗ trước kia phụ thuộc cơ chế này. **Không** dùng một `AccessControlException` do tự gọi `AccessController.checkPermission` làm bằng chứng JVM đang có manager.

### 8.4. Một số tác động không nằm ở `System`

- Security properties từng định nghĩa `policy.provider`, `policy.url.n`, `package.access` và `package.definition` không còn được dùng để thực thi Security Manager policy.
- Các tùy chọn `java.security.debug` dành riêng cho `access` và `policy` đã bị loại bỏ.
- Cơ chế **RMI Remote Code Downloading** dựa vào Security Manager đã bị loại bỏ ở JDK 24; không dựa vào việc một RMI endpoint có thể nạp bytecode từ remote codebase như cũ.
- Một số API `javax.security.auth.Subject` và `ProtectionDomain` đã được điều chỉnh theo trạng thái Security Manager không còn hỗ trợ; tham khảo Javadoc đúng bản JDK thay vì xem những permission context cũ như môi trường bảo mật đang hoạt động.

Những điểm này nhấn mạnh rằng việc thay đổi **chỉ một lệnh setter** không giải quyết được mọi dependency vào security-policy sandbox cũ.

## 9. Chọn biện pháp thay thế theo mục tiêu thực tế

**Không có API Java chuẩn thay thế một-một Security Manager sandbox.** Cần xác định Security Manager trước đây được sử dụng vì mục tiêu nào:

| Mục tiêu trước kia | Lựa chọn phù hợp ngày nay |
| --- | --- |
| Ngăn plugin hoặc code không tin cậy đọc file, mở mạng, thực thi tiến trình | **Cô lập bằng process/container/VM/OS sandbox**, quyền OS tối thiểu, giới hạn filesystem/network/secrets |
| Phân quyền người dùng, scope, role, tenant hay document ownership | **Authorization ở API/service/data boundary**, dựa trên danh tính đáng tin cậy và deny-by-default |
| Kiểm soát hoặc quan sát `System.exit(int)` trong code hợp tác | Thay thiết kế quản lý tiến trình hoặc dùng instrumentation/Class-File API khi thích hợp; **không coi đó là sandbox** |
| Giới hạn tốc độ/tài nguyên của một xử lý do khách hàng tải lên | Chạy trong process/container có **CPU, memory, timeout và network policy**, giám sát OOM/exit |
| Kiểm soát một số native operation JNI/FFM | Xem các hạn chế `--enable-native-access`/`--illegal-native-access` của JDK mới; **không phục hồi Security Manager** |
| Vẫn dùng `java.policy` để mô tả quyền của JAR | Chuyển policy thành **cấu hình OS/container** hoặc business authorization, tùy nơi trước kia được thực thi |

### 9.1. Authorization khác isolation

**Authorization** trả lời: “Người dùng `U` có quyền đọc tài liệu `D` không?”. Nên kiểm tra ở **phía server** theo tenant, role/scope, ownership, resource state, tính toàn vẹn token và audit.

**Isolation** trả lời: “Nếu mã plugin có lỗi hoặc bị khai thác, tiến trình đó có thể truy cập tài nguyên nào?”. Câu trả lời nằm ở **OS user, container/VM boundary, seccomp/AppArmor/SELinux, mount namespace, network policies và không cấp secrets không cần thiết**.

**Không thay thế hai bài toán cho nhau**: một phép `if (isAdmin)` không thể ngăn plugin độc hại đã chạy cùng JVM với code chủ đọc dữ liệu mà JVM có quyền. Ngược lại, một sandbox OS tốt không tự xác minh quyền user đọc từng tài liệu nghiệp vụ.

### 9.2. Ví dụ nâng cấp hệ thống plugin

Một dịch vụ trước đây dùng `java.policy` để giới hạn plugin Java vào thư mục `/srv/data/plugin-a` và một endpoint mạng:

**Cách làm hiện hành** có thể là:

1. Chạy plugin trong **process/container riêng** dưới tài khoản ít quyền.
2. Mount riêng dữ liệu được phép, **không** mount toàn bộ secret volumes/config của service chính.
3. Chỉ cấp network egress đến endpoint cần thiết; giới hạn CPU/RAM/process lifecycle.
4. Dùng IPC/RPC để plugin yêu cầu hành động cần đặc quyền; **service chính tự xác minh authorization**.
5. Kiểm thử âm: plugin cố truy cập đường dẫn khác, env secrets hoặc kết nối không được phép phải bị từ chối ở ranh giới OS/network.

**Lưu ý:** container/VM cần cấu hình và kiểm thử phù hợp; không có nghĩa chỉ thêm `Dockerfile` là tự động an toàn. Điều quan trọng là **trusted computing boundary** phải độc lập với quyền của bytecode không tin cậy.

### 9.3. Không lẫn JPMS, Java agent hay native-access flags

- **JPMS** (`module-info.java`, `exports`/`opens`) kiểm soát module encapsulation và dependency, **không** phải file/network sandbox.
- **Java agent** và **Class-File API** có thể giúp biến đổi lời gọi cụ thể để quan sát hoặc tương thích, nhưng không là boundary an toàn với **mã độc được thực thi trong cùng JVM**. Oracle có minh họa agent intercept `System.exit`; đó không phải Security Manager thay thế hoàn chỉnh.
- **Native-access controls** (JEP 472) áp dụng cho JNI/FFM restricted operations; không bật lại `SecurityManager`.
- TLS, Java Cryptography, KDF và cơ chế mật mã hậu lượng tử giải quyết bảo vệ dữ liệu/khóa ở lớp riêng, không tự phân quyền filesystem hay cô lập plugin.

## 10. Quy trình nâng cấp: kiểm kê, thay thế và kiểm thử

### Bước 1 — Kiểm kê cấu hình

Tìm trong launch scripts, CI, Docker/Kubernetes, IDE và các biến môi trường:

```text
-Djava.security.manager
-Djava.security.manager=allow
-Djava.security.manager=default
-Djava.security.manager=<tên lớp>
-Djava.security.manager=disallow
-Djava.security.policy=<đường dẫn>
```

**Phân biệt mức độ nguy hiểm**: các tùy chọn yêu cầu bật manager **làm JVM dừng ngay**; `disallow`/`policy` còn được chấp nhận ở một số bản JDK nhưng **không cung cấp sandbox**. Nếu policy cũ từng là rào chắn thực sự, **không xóa rồi deploy mà chưa có thay thế**.

### Bước 2 — Tìm lời gọi trong source và dependencies

Các chuỗi nên kiểm kê:

```text
System.getSecurityManager(
System.setSecurityManager(
new SecurityManager(
extends SecurityManager
SecurityManager.checkPermission
AccessController.doPrivileged(
AccessController.checkPermission(
AccessControlContext
Policy.getPolicy(
Policy.setPolicy(
ProtectionDomain
```

Phân loại mỗi vị trí:

- Chỉ gọi để tương thích một Security Manager **nếu có**: có thể vẫn chạy, nhưng là nợ kỹ thuật.
- Cố **cài/tháo** manager: chắc chắn lỗi runtime trên JDK 24+ nếu nhánh được chạy.
- Trông chờ permission check để bảo vệ user data/plugin: **rủi ro bảo mật cần thay thế**.
- Chỉ dùng các API cùng tên cho việc khác: xem contract chính xác trước khi thay.

**Đọc cả thư viện bên thứ ba**, không chỉ source của đội phát triển. Tài liệu Oracle gợi ý dùng **`jdeprscan` từ JDK 17–23** để nhận diện API Security Manager deprecated trong ứng dụng cũ; static scan không chứng minh mọi nhánh đã được chạy.

### Bước 3 — Phân loại rủi ro

| Phát hiện | Độ ưu tiên |
| --- | --- |
| JVM từ chối startup vì `-Djava.security.manager=allow` | **Blocker vận hành** |
| App cài custom manager khi startup | **Blocker chức năng** |
| Plugin không tin cậy trước đây được sandbox bằng `java.policy` | **Blocker bảo mật** nếu chưa có cô lập thay thế |
| `setSecurityManager(null)` trong teardown | Lỗi lifecycle/test, cần sửa |
| `getSecurityManager` cho nhánh tương thích tùy chọn | Nợ kỹ thuật, kiểm tra rồi loại bỏ |
| `doPrivileged` hoặc `AccessController.checkPermission` tạo quyết định nghiệp vụ | Cần thiết kế lại authorization |
| `java.policy` thừa trong runtime/container | Dọn sau khi xác minh không phụ thuộc |

### Bước 4 — Áp dụng bảo vệ thực sự

Khi yêu cầu là **giới hạn mã không tin cậy**, dùng process/OS isolation và tạo **negative tests** chứng minh tài nguyên trái phép bị từ chối. Khi yêu cầu là **phân quyền người dùng**, đặt check ở API boundary và data access layer. Khi cần intercept để giữ tính năng, có thể dùng instrumentation nhưng phải phân biệt **tương thích ứng dụng** với **boundary bảo mật**.

### Bước 5 — Regression và rollout

- Bảo đảm ứng dụng khởi động trên **đúng JDK/vendor/OS mục tiêu** và không truyền cờ bật manager.
- Chạy các luồng sản phẩm từng phụ thuộc `SecurityManager`; xác minh permission checks thay thế.
- Kiểm thử cả shutdown/teardown, plugin loading và các nhánh lỗi.
- Đối với sandbox mới, kiểm thử đường dẫn, mount, egress, secrets, quyền tiến trình và tài nguyên bị giới hạn.
- Đo overhead của process isolation nếu tác vụ trước đây chạy cùng JVM.
- Có rollback phù hợp, **không trông đợi bật lại Security Manager trên JDK 24+**.

## 11. Bộ test âm và checklist CI

### 11.1. Hành vi Java API

| Kiểm thử | Kết quả kỳ vọng JDK 24–27 |
| --- | --- |
| `System.getSecurityManager()` | `null` |
| `System.setSecurityManager(null)` | `UnsupportedOperationException` |
| `System.setSecurityManager(new SecurityManager())` | `UnsupportedOperationException` |
| JVM startup với `-Djava.security.manager=allow` | **Thất bại trước `main`** |
| JVM không có tùy chọn enable manager | Khởi động bình thường theo cấu hình khác |
| `AccessController.doPrivileged(...)` | Chạy action, **không elevation theo policy** |
| `AccessController.checkPermission(...)` | `AccessControlException` |
| `Policy.setPolicy(...)` | `UnsupportedOperationException` |
| Dựa vào `java.security.policy` để chặn truy cập | **Không còn chặn** bằng cơ chế Security Manager |

**Không cần thêm setter lỗi vào startup production chỉ để “kiểm tra”**. Dùng chương trình riêng như `SecurityManagerBehaviorDemo` hoặc unit tests/JShell trên môi trường thử nghiệm.

### 11.2. CI phải kiểm chứng cả security behavior

```text
[ ] java --version đúng JDK/vendor mục tiêu
[ ] Không còn launcher option bật Security Manager
[ ] Không còn getSecurityManager được dùng để quyết định authorization
[ ] Không còn setSecurityManager trong startup/shutdown/test lifecycle
[ ] Phân loại usages AccessController/Policy/Permission cũ
[ ] Đã nâng cấp dependency có mã Security Manager không tương thích
[ ] Authn/authz tests chứng minh request trái phép bị chặn
[ ] Plugin/code không tin cậy được cô lập theo threat model
[ ] Negative tests về file/network/secrets thực sự fail trong sandbox
[ ] Cấu hình OS/container có least privilege
[ ] Theo dõi startup exceptions và cảnh báo deprecation
[ ] Có regression, rollout, rollback phù hợp JDK mới
```

**Chạy được không chứng minh an toàn**: một service có thể không crash vì nhánh `getSecurityManager` luôn bị bỏ qua, nhưng đồng thời không còn giới hạn đọc file/network như trước. Phải kiểm tra **đúng hành vi bị từ chối** ở cấp sản phẩm/OS.

### 11.3. Compilation warnings không phải kết quả runtime

`javac -Xlint:removal` có thể cảnh báo `SecurityManager`, `System.getSecurityManager` hoặc `setSecurityManager` nhưng vẫn sinh bytecode. Điều này không đồng nghĩa setter hoạt động. Không che mất rủi ro bằng cách tắt hết compiler warnings hoặc thêm `@SuppressWarnings("removal")` toàn dự án.

Khi API thực sự bị **xóa trong một JDK tương lai**, mã cũ còn có thể **không biên dịch**; do đó di trú trước khi nâng JDK giúp tránh cả lỗi bảo mật và lỗi kỹ thuật.

## 12. Chẩn đoán tình huống thường gặp

| Triệu chứng | Ý nghĩa | Giải pháp |
| --- | --- | --- |
| `getSecurityManager()` luôn `null` | Security Manager đã vô hiệu vĩnh viễn | Gỡ nhánh legacy, không dùng làm authorization |
| `setSecurityManager(null)` ném `UnsupportedOperationException` | Setter không còn hỗ trợ cả khi truyền `null` | Xóa logic teardown cũ |
| `setSecurityManager(new ...)` thất bại | Không thể cài custom Security Manager | Chọn authz/isolation thay thế |
| JVM lỗi trước `main` | Flag `-Djava.security.manager` yêu cầu enable/allow | Gỡ option ở launcher/CI/environment |
| VM nhận `java.security.policy` nhưng không chặn file | Policy Security Manager không còn hoạt động | Di trú policy sang đúng lớp bảo vệ |
| `doPrivileged` chạy nhưng không thay quyền | Không có Security Manager để elevation | Xóa wrapper sau khi review mục đích |
| `AccessController.checkPermission` luôn thất bại | Permission check API đã suy giảm | Thực hiện authorization rõ ràng |
| Code vẫn ném `SecurityException` | Có thể là exception do ứng dụng hoặc API khác | Xác định nguồn lỗi, không suy ra manager còn chạy |
| Plugin bỗng truy cập được secret | Đã mất sandbox phụ thuộc Security Manager | Dừng rollout, dùng process/OS isolation và negative tests |
| Java compiler báo `[removal]` | API deprecated-for-removal | Di trú, không chỉ suppress warning |

## 13. Bài tập thực hành và đáp án gợi ý

### Bài 1 — Hai phương thức, hai hành vi

Trên Java 25:

```java
System.out.println(System.getSecurityManager());
System.setSecurityManager(null);
```

**Đáp án:** dòng đầu in `null`; dòng thứ hai ném `UnsupportedOperationException`. `set(null)` không phải no-op.

### Bài 2 — Sửa startup

Container có `JDK_JAVA_OPTIONS=-Djava.security.manager=allow`, JVM lỗi khi khởi tạo. Thêm `try/catch` trong `main` có giúp không?

**Đáp án:** không, ứng dụng chưa chạy `main`. Phải sửa launcher/environment và kiểm tra Security Manager từng bảo vệ điều gì trước khi phát hành.

### Bài 3 — Lỗ hổng không gây exception

```java
SecurityManager sm = System.getSecurityManager();
if (sm != null) sm.checkRead(secretPath);
loadPlugin();
```

Trên JDK 24+, vì sao đoạn trên có thể nguy hiểm dù không báo lỗi?

**Đáp án:** `sm` luôn `null` nên không có permission check. Nếu chỉ dựa vào nó, plugin có thể truy cập tài nguyên mà Java process có quyền đọc. Phải thay bằng sandbox/authorization phù hợp.

### Bài 4 — Sự khác nhau giữa `Policy.implies` và đọc file

Tại sao `Policy.getPolicy().implies(...)` trả `false` nhưng application vẫn có thể đọc file được phép theo OS?

**Đáp án:** permission policy cũ không còn là bộ kiểm tra khi dùng Java Platform API. `implies=false` không có nghĩa một Security Manager hiện hữu đã từ chối file read.

### Bài 5 — Không dùng warning suppression làm sửa lỗi

Thêm `@SuppressWarnings("removal")` vào lớp cài Security Manager có làm nó tương thích với JDK 25 không?

**Đáp án:** không; chỉ ẩn compiler warning, không thay đổi `UnsupportedOperationException` khi setter được gọi.

### Bài 6 — Thiết kế thay thế

Hệ thống cho phép khách hàng upload JAR rồi chạy xử lý trên dữ liệu riêng. Trước đây dùng `java.policy`. Bạn phải đề xuất những lớp kiểm soát nào?

**Gợi ý:** isolate process/container/VM, OS user không đặc quyền, giới hạn mounts/secrets/network/CPU/memory, API IPC có authorization, negative tests về tài nguyên không được phép.

### Bài 7 — Security Manager và Java security

TLS, JCA/JCE, JPMS, OS file permissions và application-level role checking còn hoạt động không? Vì sao không một cơ chế đơn lẻ nào là thay thế hoàn chỉnh?

**Gợi ý:** các thành phần vẫn hoạt động nhưng bảo vệ **những lớp khác nhau**. Không có lời gọi chuẩn một-một thay Security Manager sandbox.

### Bài 8 — Kế hoạch nâng JDK

Thiết kế checklist khi nâng một ứng dụng Java 21 có plugin không tin cậy lên JDK 25 hoặc 27; nêu rõ cách phát hiện VM flags, calls, dependencies, quy trình security tests và rollback.

**Gợi ý:** inventory, mã legacy, JDK support, authorization/isolation, thử hành vi được phép và bị từ chối, ghi log rồi kiểm thử production-like rollout.

## 14. Nguồn chính thức và đối chiếu phiên bản

- [OpenJDK — JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486): quyết định và hành vi triển khai từ Java 24.
- [OpenJDK — JEP 411: Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411): mốc Java 17 dẫn tới lộ trình vô hiệu hóa.
- [Oracle JDK 24 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html): nguồn chính cho `get`/`set`, startup flags, các API liên quan và di trú.
- [Oracle JDK 27 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html): xác nhận hành vi vẫn còn hiệu lực trong JDK mới.
- [Oracle JDK 27 — `System` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html): hai phương thức deprecated-for-removal, giá trị trả về và ngoại lệ.
- [Oracle JDK 27 — Deprecated List](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html): trạng thái các API Security Manager cũ và lời khuyên di trú.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): JEP 486 trong các thay đổi chính của Java 24.
- [Oracle JDK 25 — Security Developer's Guide](https://docs.oracle.com/en/java/javase/25/security/security-manager-is-permanently-disabled.html): migration và những lựa chọn bảo vệ thay thế.

**Tóm tắt:** Từ **Java 24**, Security Manager **không thể được bật hoặc cài mới**. `System.getSecurityManager()` **luôn `null`**, còn `System.setSecurityManager(...)` **luôn `UnsupportedOperationException`, kể cả khi truyền `null`**. Cấu hình startup yêu cầu bật manager làm JVM dừng trước `main`; permission policy cũ không còn kiểm soát tài nguyên. Trên JDK 25–27, điều này tiếp tục đúng. Khi di trú, phải **khôi phục mục tiêu bảo vệ thực sự bằng authorization và/hoặc OS/process isolation**, không chỉ loại bỏ exception rồi coi ứng dụng đã an toàn.
