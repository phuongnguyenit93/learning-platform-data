# Tác động tới AccessController, policy file và mã phụ thuộc kiểm tra quyền

> **Trạng thái ngày 29/11/2026:** [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486) đã **vô hiệu hóa vĩnh viễn Security Manager từ JDK 24**. Trạng thái này vẫn áp dụng trên **JDK 25 LTS, 26 và 27**. Đây là thay đổi **chính thức của nền tảng**, không phải preview và **không có cờ để bật Security Manager trở lại**. Những API cũ như `java.security.AccessController`, `Policy` và `SecurityManager` vẫn còn trong JDK 27 nhưng **deprecated for removal**; không nên xây chức năng bảo vệ mới dựa vào chúng. Bài học tập trung vào **phân tích mã phụ thuộc quyền cũ và di trú sang các cơ chế còn áp dụng hiện nay**, không khôi phục mô hình `java.policy` đã ngừng hoạt động.

## 1. Vì sao vô hiệu hóa Security Manager là thay đổi về thiết kế bảo mật?

Trong mô hình Java cũ, ứng dụng có thể cài một `SecurityManager` để JVM kiểm tra `Permission` trước một số thao tác như truy cập file, socket, reflection hoặc `System.exit`. Các quyền được tính từ `ProtectionDomain` của code, policy file, call stack và một số cơ chế `AccessController`.

Mô hình đó **không còn hoạt động** từ JDK 24. Hệ quả không chỉ là một vài API bị cảnh báo khi biên dịch:

- **Ứng dụng không thể kích hoạt Security Manager**, dù truyền option ở launcher hay gọi `System.setSecurityManager`.
- **Những kiểm tra quyền tự động của JDK dựa trên Security Manager không còn chặn tài nguyên**. Các API file/network vốn chỉ kiểm tra `Permission` khi có Security Manager nay hoạt động mà không thực hiện kiểm tra đó.
- **Một số API còn tồn tại nhưng đã đổi hợp đồng hành vi**: `doPrivileged` chỉ chạy action; `AccessController.checkPermission` lại luôn ném ngoại lệ; `Policy.setPolicy` luôn ném ngoại lệ.
- **Policy file không còn tác dụng**, bao gồm thuộc tính `java.security.policy` và tệp `$JAVA_HOME/conf/security/java.policy` cũ.
- **Mã bảo vệ nghiệp vụ dựa hoàn toàn vào Security Manager bị mất lớp kiểm soát**, còn mã chủ động gọi `checkPermission` theo cách cũ có thể **từ chối mọi yêu cầu**.

Điều này không có nghĩa “Java không còn bảo mật”: Java vẫn có type safety, TLS, JCA/JCE, kiểm tra ranh giới API, module encapsulation và các cơ chế bảo mật hiện hành khác. Nhưng **Security Manager không còn là sandbox cho mã Java không đáng tin**; cần chuyển sang ranh giới **process/container/OS** và kiểm tra **authorization** rõ ràng trong logic ứng dụng.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **JDK 17 (deprecated for removal)**, **JDK 24 (permanently disabled)** và JDK mới vẫn duy trì trạng thái này.
2. Dự đoán chính xác hành vi của `System.getSecurityManager`, `setSecurityManager`, `AccessController.doPrivileged`, `checkPermission`, `Policy.getPolicy` và `Policy.setPolicy`.
3. Nhận diện các tùy chọn launcher và `java.policy` **không còn bảo vệ tài nguyên**.
4. Tách **mã tương thích có thể chạy tiếp** khỏi **mã fail-fast**, **fail-closed** hoặc **fail-open** khi nâng JDK.
5. Viết kiểm tra quyền ứng dụng thực sự có hiệu lực, không phụ thuộc `Permission` hay call-stack privilege.
6. Di trú **JAAS Subject** sang `Subject.current` / `Subject.callAs` khi cần truyền danh tính, và phân biệt danh tính với authorization.
7. Đánh giá sandbox thay thế, thực hiện tìm kiếm dependency, kiểm thử âm tính và kế hoạch nâng cấp an toàn.

## 2. Mốc phiên bản: “deprecated” khác “disabled”

| Phiên bản JDK | Trạng thái Security Manager | Tác động tới code |
|---|---|---|
| **JDK 8–16** | Cơ chế Security Manager lịch sử còn được hỗ trợ. | Chỉ có ý nghĩa khi nghiên cứu hệ thống cũ, **không** làm kiến trúc khuyến nghị hiện nay. |
| **JDK 17–23** | [JEP 411](https://openjdk.org/jeps/411): API **deprecated for removal**, một số kiểu bật còn khả dụng theo phiên bản và cấu hình. | Dùng như **môi trường đối chiếu legacy** khi phải kiểm toán quá trình di trú; không khuyên phát triển mới trên đó. |
| **JDK 24** | **JEP 486: permanently disabled**. | Bật Security Manager khi launch **thất bại**, cài ở runtime **thất bại**, chính sách Permission của JVM vô hiệu. |
| **JDK 25 LTS** | Vẫn **permanently disabled**. | Baseline hợp lý để viết lại authorization/security architecture và kiểm thử phiên bản được hỗ trợ. |
| **JDK 26 / 27** | Vẫn **permanently disabled**; API cũ còn tồn tại nhưng **dự kiến xóa trong phiên bản tương lai**. | Không tạo phụ thuộc mới; tránh giả định những class/method này tồn tại lâu dài. |

**Không nên gọi JEP 486 là preview** chỉ vì module Java 24 còn có các JEP preview khác như Structured Concurrency ở thời điểm đó. JEP 486 đã thay đổi hành vi runtime ngay trong release 24 và **không có `--enable-preview` để đảo ngược**.

## 3. Mô hình quyền lịch sử và điều gì đã mất

Sơ đồ khái niệm:

```text
Trước JDK 24 (khi Security Manager thực sự được bật):

  Untrusted plugin
       |
       v
   Files.readString(path)
       |
       v
   SecurityManager/checkPermission
       |
       +--> CodeSource / ProtectionDomain / call stack
       |          |
       |       Policy grants
       |          |
       +--> Cho phép hoặc SecurityException

JDK 24+:

  Plugin code
       |
       v
   Files.readString(path)
       |
       +--> OS/filesystem permissions, API checks
       |
       +--> KHÔNG có Security Manager check theo java.policy
```

**Hai kết luận khác nhau cần tránh nhầm:**

1. `Files.readString` vẫn có thể ném `AccessDeniedException` nếu **hệ điều hành** không cho process mở file. Việc Security Manager bị vô hiệu hóa **không cấp thêm quyền OS** cho process.
2. `AccessController.checkPermission(new FilePermission(...))` lại **luôn từ chối**, dù `Files.readString` trực tiếp có thể đọc file thành công theo quyền OS. Đó là **hành vi của API cũ bị suy giảm**, không phải bằng chứng Java đang thực thi policy bảo vệ dữ liệu.

Vì vậy việc giữ lại `AccessController.checkPermission` như “một lớp xác thực bổ sung” **không** tạo ra một policy checker vẫn hoạt động. Cần **thay bằng authorization rule do ứng dụng kiểm soát**.

## 4. Ma trận hành vi các API cũ trên JDK 24–27

Theo Oracle Security Developer's Guide, các nhóm API thay đổi như sau:

| API | Hành vi trên JDK 24+ | Hậu quả khi di trú |
|---|---|---|
| `System.getSecurityManager()` | **Luôn `null`**. | `if (sm != null) ...` trở thành nhánh **không bao giờ chạy**. |
| `System.setSecurityManager(...)` | **Luôn `UnsupportedOperationException`**, kể cả khi truyền `null`. | Framework/sandbox cố cài SM sẽ fail khi khởi động hoặc ở lần cấu hình. |
| `AccessController.doPrivileged(PrivilegedAction)` | Chạy action **ngay**, không còn nâng/thay privilege. | Có thể giữ tạm để tương thích, nhưng wrapper **không bảo vệ hay nâng quyền**. |
| `AccessController.doPrivileged(PrivilegedExceptionAction)` | Chạy action ngay; theo hợp đồng vẫn **bọc checked exception** bằng `PrivilegedActionException`. | Nên bỏ wrapper khi có thể, điều chỉnh xử lý checked exception. |
| `doPrivilegedWithCombiner(...)` | Chạy action trực tiếp; ngữ nghĩa kết hợp privilege của SM không còn. | Không dựa vào `DomainCombiner` để tạo ranh giới quyền. |
| `AccessController.checkPermission(Permission)` | **Luôn `AccessControlException`**. | Kiểm tra quyền thủ công bằng API này **từ chối mọi yêu cầu**. |
| `AccessController.getContext()` | Trả `AccessControlContext` **không cấp permission**. | Không còn là bối cảnh quyền hữu ích để authorization. |
| `AccessControlContext.checkPermission(...)` | **Luôn `SecurityException`**. | Kiểm tra custom context không tái hiện được sandbox lịch sử. |
| `new SecurityManager().checkPermission(...)` và các `check*` | **Luôn `SecurityException`**; một số subtype cụ thể như `AccessControlException`. | Không thể xây thủ thuật “tạo SM thủ công và gọi check”. |
| `Policy.getPolicy()` | Trả policy **không cấp quyền nào**. | Không phản ánh permission thực của OS/JVM. |
| `Policy.getPolicy().implies(domain, perm)` | **Luôn `false`**. | Trả false **không** có nghĩa thao tác file/network bị JVM chặn. |
| `Policy.getPolicy().getPermissions(domain)` | Trả `PermissionCollection` **rỗng, chỉ đọc**. | Không còn database quyền sống của ứng dụng. |
| `Policy.setPolicy(policy)` | **Luôn `UnsupportedOperationException`**. | Không thể cài một policy engine vào JVM bằng API này. |
| `Permission.checkGuard(...)` | **Luôn `SecurityException`**. | Mô hình `GuardedObject`/Permission legacy có thể hỏng. |
| `ProtectionDomain` và policy động | Policy hiện hành cấp **không quyền**. | Không lấy `ProtectionDomain.implies` làm kiểm tra quyền nghiệp vụ. |

**Phân biệt quan trọng về `ProtectionDomain`:** một `ProtectionDomain` được **tạo bằng tay với static `PermissionCollection`** vẫn có thể giữ các quyền static theo hợp đồng lớp, nhưng **không có Security Manager tự động dùng chúng để chặn I/O**. Đối với những class do loader mặc định định nghĩa không có static permissions, `getPermissions()` có thể `null`; **không** nói mọi `ProtectionDomain.getPermissions()` đều luôn null.

### Không dùng bảng làm “authorization policy mới”

Các phương thức này vẫn xuất hiện trong tài liệu JDK 25/27 chủ yếu để **phục vụ tương thích source/binary tạm thời**. Oracle đánh dấu **deprecated for removal** và nêu rõ **không có API thay thế tương đương Security Manager**. Khuyến nghị của bài là nhận diện/di trú, **không sử dụng chúng trong code mới**.

## 5. Ví dụ chẩn đoán: API nào chạy, API nào luôn từ chối?

Đoạn code sau chỉ để **kiểm chứng hành vi tương thích trên JDK 25+**. Đây **không phải thiết kế bảo mật khuyến nghị** và không nên sao chép các lệnh `AccessController`/`Policy` vào dự án mới.

Tạo **`SecurityManagerCompatibilityProbe.java`**:

```java
import java.io.FilePermission;
import java.security.AccessControlException;
import java.security.AccessController;
import java.security.Policy;
import java.security.PrivilegedAction;

@SuppressWarnings("removal") // Chỉ cho ví dụ phân tích API legacy.
public final class SecurityManagerCompatibilityProbe {
    public static void main(String[] args) {
        System.out.println("SecurityManager present: "
                + (System.getSecurityManager() != null));

        // Vẫn thực thi action, nhưng KHÔNG được nâng quyền.
        String result = AccessController.doPrivileged(
                (PrivilegedAction<String>) () -> "action executed");
        System.out.println("doPrivileged: " + result);

        var permission = new FilePermission("demo.txt", "read");
        try {
            AccessController.checkPermission(permission);
            throw new AssertionError("checkPermission unexpectedly passed");
        } catch (AccessControlException expected) {
            System.out.println("AccessController.checkPermission: DENIED");
        }

        // Policy mặc định của JDK24+ không cấp bất kỳ Permission nào.
        Policy policy = Policy.getPolicy();
        boolean implied = policy.implies(
                SecurityManagerCompatibilityProbe.class
                        .getProtectionDomain(),
                permission);
        System.out.println("Policy implies FilePermission: " + implied);

        try {
            Policy.setPolicy(policy);
            throw new AssertionError("setPolicy unexpectedly passed");
        } catch (UnsupportedOperationException expected) {
            System.out.println("Policy.setPolicy: UNSUPPORTED");
        }

        try {
            System.setSecurityManager(null);
            throw new AssertionError("setSecurityManager unexpectedly passed");
        } catch (UnsupportedOperationException expected) {
            System.out.println("System.setSecurityManager: UNSUPPORTED");
        }
    }
}
```

**Bash (Linux/macOS):**

```bash
java -version
javac --release 25 SecurityManagerCompatibilityProbe.java
java SecurityManagerCompatibilityProbe
```

**PowerShell (Windows):**

```powershell
java -version
javac --release 25 SecurityManagerCompatibilityProbe.java
java SecurityManagerCompatibilityProbe
```

Đầu ra dự kiến:

```text
SecurityManager present: false
doPrivileged: action executed
AccessController.checkPermission: DENIED
Policy implies FilePermission: false
Policy.setPolicy: UNSUPPORTED
System.setSecurityManager: UNSUPPORTED
```

### Cách diễn giải đúng

`doPrivileged` trả `"action executed"` vì nó **chạy lambda**; không có sự “thăng quyền” nào. `AccessController.checkPermission` từ chối vì hợp đồng API bị suy giảm, **không phải** do `demo.txt` thiếu quyền OS hay do một policy file đang chặn. `Policy.getPolicy().implies(...)` luôn false **không** dự đoán được liệu `Files.readString(Path.of("demo.txt"))` có đọc được hay không.

`@SuppressWarnings("removal")` chỉ giúp **ví dụ nghiên cứu legacy** đỡ bị cảnh báo khi compile. Nó **không** làm các API thành an toàn, không khôi phục Security Manager và không nên dùng để che các cảnh báo deprecation trên toàn bộ codebase.

**Không chạy ví dụ này trên JDK 21 rồi kỳ vọng cùng kết quả**: nó minh họa **hành vi đã thay đổi của JDK 24+**, và `--release 25` yêu cầu compiler JDK 25 hoặc mới hơn.

## 6. `AccessController.doPrivileged`: tương thích không đồng nghĩa còn quyền

Trước đây, `AccessController.doPrivileged` được dùng để giới hạn phạm vi kiểm tra permission theo call stack. Ví dụ thư viện có thể bọc một thao tác truy cập file:

```java
// Mẫu legacy để phát hiện khi rà soát mã; KHÔNG dùng làm thiết kế mới.
String value = AccessController.doPrivileged(
        (PrivilegedAction<String>) () -> computeValue());
```

Trong JDK 24–27:

- Action **vẫn được gọi**, giá trị trả về **vẫn được trả**.
- Unchecked exception từ action **vẫn lan ra** theo cách thông thường.
- Các tham số context/permissions hoặc DomainCombiner **không thiết lập mô hình quyền như trước**.
- Không có active Security Manager để thao tác này thay đổi quyền tài nguyên.
- Đây là **API deprecated for removal**; nếu thư viện chỉ cần chạy một callback thì nên **bỏ lớp bọc** khi có thể.

Đoạn code hiện hành tương ứng với ví dụ trên có thể chỉ là:

```java
String value = computeValue();
```

`computeValue()` là hàm giả định của ứng dụng. Khi bỏ `doPrivileged`, cần rà lại **exception handling**, đặc biệt overload nhận `PrivilegedExceptionAction` vốn có hợp đồng bọc checked exception thành `PrivilegedActionException`. Đổi sang gọi trực tiếp `Callable.call()` hoặc phương thức nghiệp vụ có thể cần thay `throws`/`catch` để không làm lỗi bị nuốt hoặc đổi mã lỗi.

### Không xem `doPrivileged` là authorization check

Nếu code có dạng:

```java
// Không hề kiểm tra người dùng có quyền "delete-report" hay không.
AccessController.doPrivileged(
        (PrivilegedAction<Void>) () -> {
            deleteReport();
            return null;
        });
```

thì **không có xác thực hoặc phân quyền người dùng** ở đây. `deleteReport()` vẫn chạy và chịu quyền OS của process, trừ khi **ứng dụng tự kiểm tra authorization**. Di trú đúng là xác định **ai yêu cầu**, **tài nguyên nào**, **hành động gì** và **quy tắc cho phép/từ chối nào**; không thay `doPrivileged` bằng một wrapper khác thiếu kiểm tra.

## 7. `AccessController.checkPermission`: bẫy fail-closed

**Đây là tác động khác với `doPrivileged`.** Oracle xác nhận `AccessController.checkPermission(...)` **luôn ném `AccessControlException`** từ JDK 24.

Ví dụ đoạn mã cũ:

```java
// Mẫu sai khi dùng trên JDK24+:
void requireFileAccess(Path file) {
    AccessController.checkPermission(
            new FilePermission(file.toString(), "read"));
}
```

Gọi `requireFileAccess` trong code mới sẽ luôn ném ngoại lệ, kể cả file có thể đọc theo quyền OS và dù đối tượng yêu cầu là administrator. Một hệ thống dùng nó làm phép kiểm tra cho API endpoint có thể **từ chối mọi request**.

**Đừng “sửa” bằng cách bắt `AccessControlException` rồi bỏ qua toàn bộ kiểm tra**, vì có thể vô tình chuyển từ fail-closed sang **fail-open**. Phải hiểu mục đích gốc:

| Mục đích của check cũ | Hướng thay thế còn áp dụng |
|---|---|
| Kiểm tra người dùng được đọc báo cáo hay không | **Authorization ở tầng ứng dụng** (RBAC/ABAC, resource ownership, tenant isolation) ngay tại service/data access boundary. |
| Giới hạn code plugin vào đúng thư mục | **Process/container filesystem isolation**, user riêng, chỉ mount directory cho phép, tránh chạy untrusted code cùng privilege process. |
| Giới hạn network tới host/port nhất định | **Network policy/firewall/egress controls** ở OS/container/VPC, đồng thời validate destination trong ứng dụng. |
| Ngăn `System.exit` từ plugin | **Process isolation** hoặc thiết kế plugin API không cấp quyền điều khiển process; agent interception chỉ là kỹ thuật phù hợp một số trường hợp, không thay thế sandbox mạnh. |
| “Mô phỏng” quyền thông qua `Policy.getPolicy().implies` | Thay bằng **policy engine ứng dụng** hoặc kiểm tra xác thực/quyền thực tế của tài nguyên. |

**Lưu ý an toàn:** `Files.isReadable(path)` **không** tương đương authorization hoặc bảo đảm thao tác đọc kế tiếp sẽ thành công. Nó chỉ phản ánh một kiểm tra truy cập tại một thời điểm, có race và không trả lời “người dùng A được phép đọc báo cáo của tenant B không?”. Kiểm tra nghiệp vụ và bảo vệ tài nguyên phải được thiết kế ở đúng boundary.

## 8. Policy file: cấu hình cũ còn trên command line nhưng không còn bảo vệ

Trong hệ thống trước đây, file `.policy` thường có `grant` cho `CodeSource`, `Principal` hay `Permission`:

```text
// CHỈ MẪU LỊCH SỬ ĐỂ NHẬN DIỆN KHI DI TRÚ
grant codeBase "file:/legacy/plugins/-" {
    permission java.io.FilePermission "/srv/data/reports/*", "read";
    permission java.net.SocketPermission "example.org:443", "connect";
};
```

**Đây không phải cấu hình dùng được trên JDK 24+**. Các dòng permission trong đó **không còn được JVM đọc và thi hành theo Security Manager**. Nếu application trước đây cho plugin đọc riêng thư mục `/srv/data/reports` nhờ file này, sau khi nâng JDK có nguy cơ plugin đọc thêm những file mà **OS process vẫn có quyền**.

### Các tùy chọn cần nhận diện và gỡ bỏ có kiểm soát

| Cấu hình cũ | Trạng thái trên JDK 24+ | Hành động |
|---|---|---|
| `-Djava.security.manager` hoặc `-Djava.security.manager=default` | **Lỗi khi JVM khởi tạo**. | Bỏ option và xây mô hình cách ly khác; không thể chỉ đổi flag để bật lại. |
| `-Djava.security.manager=allow` | **Lỗi khi JVM khởi tạo**, không còn ý nghĩa “cho phép cài SM sau đó”. | Xóa và kiểm tra framework có tự gọi `setSecurityManager` không. |
| `-Djava.security.manager=com.example.CustomSM` | **Lỗi khi JVM khởi tạo**. | Loại bỏ kiến trúc sandbox dựa vào custom SM. |
| `-Djava.security.policy=/path/app.policy` | Thuộc tính **không được hỗ trợ**; không còn áp policy. | Thay các `grant` bằng OS/container/app authorization cụ thể; không coi app khởi động thành công là đã an toàn. |
| `-Djava.security.policy==/path/app.policy` | Mẫu **override policy cũ**, cũng không còn hiệu lực. | Không dùng để tạo deny-list/allow-list hiện hành. |
| `$JAVA_HOME/conf/security/java.policy` | **Bị xóa khỏi JDK từ JDK 24**. | Không sửa, phục hồi hay copy file này như một biện pháp bảo vệ. |
| `policy.url.1`, `policy.provider`, `package.access` trong cấu hình Security Manager | Thuộc nhóm security properties **không được hỗ trợ**. | Kiểm toán cấu hình còn sót; không nhầm với cấu hình JCA/JCE hợp lệ. |
| `java.security.debug=access,policy` | Các lựa chọn debug dành cho SM đã bị loại bỏ. | Dùng audit/application logs và observability đúng lớp kiểm tra mới. |

**Phân biệt hai tệp tên gần giống nhau:** `$JAVA_HOME/conf/security/java.policy` bị loại bỏ, nhưng `$JAVA_HOME/conf/security/java.security` **vẫn tồn tại** và cấu hình nhiều phần **security hiện hành**, ví dụ JCA providers và thuộc tính TLS/crypto. Không xóa hoặc vô hiệu hóa toàn bộ `java.security` vì nhầm với Security Manager policy.

### Kiểm thử âm tính với VM option

Chạy trên JDK 25+ trong môi trường thử nghiệm (lệnh dưới đây **cố ý gây lỗi JVM startup**):

```bash
java -Djava.security.manager=allow -version
```

Kết quả thường có phần:

```text
Error occurred during initialization of VM
java.lang.Error: A command line option has attempted to allow or enable the
Security Manager. Enabling a Security Manager is not supported.
```

Không cố biến lệnh này thành “warning only”. **Nguyên nhân phải sửa là startup configuration**, không phải biên dịch lại chương trình Java hay thêm `--add-opens`/`--enable-preview`.

## 9. Ví dụ hiện hành: authorization trong service thay vì `Permission`

Giả sử có service trả nội dung báo cáo đa tenant. Cách sai là cho tất cả caller gọi `readReport` rồi dựa vào `AccessController.checkPermission(new FilePermission(...))` để quyết định. Trên JDK 24+ nó luôn từ chối; nếu xóa dòng đó mà không có quy tắc thay thế, service lại có thể cho đọc **sai tenant**.

Thay vào đó, cần:

1. **Authentication** xác định người gọi đáng tin cậy (`principalId`, tenant, các quyền đã được cấp).
2. **Authorization** quyết định **đúng hành động, đúng tài nguyên, đúng tenant**.
3. **Resource boundary** kiểm tra trước khi xuất dữ liệu hoặc gây hiệu ứng phụ.
4. **OS/container policy** tiếp tục bảo vệ process ngay cả khi code ứng dụng có lỗi.

### 9.1. Chương trình hoàn chỉnh không dùng API legacy

Tạo file **`ReportAuthorizationDemo.java`**:

```java
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Set;

public final class ReportAuthorizationDemo {
    // Trong production, context phải do tầng authentication đáng tin cậy tạo.
    record AuthContext(
            String principalId, String tenantId, Set<String> authorities) {
        AuthContext {
            Objects.requireNonNull(principalId);
            Objects.requireNonNull(tenantId);
            authorities = Set.copyOf(
                    Objects.requireNonNull(authorities));
            if (principalId.isBlank() || tenantId.isBlank()) {
                throw new IllegalArgumentException("Missing identity");
            }
        }
    }

    record Report(String ownerTenant, String content) { }

    static final class ReportService {
        private final Map<String, Report> reports = Map.of(
                "r-100", new Report("tenant-a", "Doanh thu: 100"),
                "r-200", new Report("tenant-b", "Doanh thu: 200"));

        String read(AuthContext user, String reportId) {
            Objects.requireNonNull(user);
            Objects.requireNonNull(reportId);

            Report report = reports.get(reportId);
            if (report == null) {
                throw new NoSuchElementException("Unknown report");
            }

            boolean hasPermission =
                    user.authorities().contains("report:read");
            boolean belongsToTenant =
                    user.tenantId().equals(report.ownerTenant());

            if (!hasPermission || !belongsToTenant) {
                throw new SecurityException("Forbidden");
            }
            return report.content();
        }
    }

    public static void main(String[] args) {
        ReportService service = new ReportService();
        AuthContext alice = new AuthContext(
                "alice", "tenant-a", Set.of("report:read"));

        System.out.println(service.read(alice, "r-100"));
        try {
            service.read(alice, "r-200");
            throw new AssertionError("Cross-tenant read was allowed");
        } catch (SecurityException expected) {
            System.out.println("Cross-tenant access denied");
        }

        AuthContext guest = new AuthContext(
                "guest", "tenant-a", Set.of());
        try {
            service.read(guest, "r-100");
            throw new AssertionError("Unauthorized read was allowed");
        } catch (SecurityException expected) {
            System.out.println("Missing permission denied");
        }
    }
}
```

Chạy trên **JDK 25 LTS trở lên**:

**Bash (Linux/macOS):**

```bash
javac --release 25 ReportAuthorizationDemo.java
java ReportAuthorizationDemo
```

**PowerShell (Windows)** dùng cùng hai lệnh.

Kết quả:

```text
Doanh thu: 100
Cross-tenant access denied
Missing permission denied
```

**Vì sao cách này còn hiệu lực khi không có Security Manager?** Quyết định đọc báo cáo nằm **ngay trong service**, với dữ liệu identity/tenant đã được xác thực và nguyên tắc **default deny**. Không cần `Policy`, `Permission`, `AccessControlContext` hoặc `AccessController`.

### 9.2. Giới hạn của ví dụ và các bước bổ sung cho production

- **Không tin `AuthContext` tự khai từ request body/header.** Trong ví dụ, `alice` và `guest` được tạo bằng tay để minh họa. Production phải nhận context từ **session/JWT đã xác minh chữ ký và claims, mTLS identity, IAM hoặc identity provider**; không cho client tự gán `"report:read"`.
- **Đừng chỉ kiểm tra tenant sau khi đọc dữ liệu.** Trong database thật, nên đưa tenant/ownership constraint vào **query/repository boundary** và kiểm tra thêm ở service khi phù hợp, tránh rò rỉ thông tin từ các nhánh khác.
- **Kiểm tra cả hành động và đối tượng.** `report:read` không đồng nghĩa được đọc tất cả báo cáo mọi tenant; ID không phải quyền.
- **Không sử dụng static global mutable `currentUser`.** Với server đa luồng/virtual threads, truyền `AuthContext` tường minh hoặc dùng một scoped context phù hợp, nhưng **context propagation không tạo authorization tự động**.
- **Audit có kiểm soát:** ghi ID/tenant/hành động/quyết định và correlation ID, tránh ghi token, mật khẩu hoặc dữ liệu báo cáo nhạy cảm.
- **Nếu xử lý file hệ thống:** map từ business resource ID sang file trong server-controlled directory, chống path traversal/symlink races và dùng OS permissions. Chỉ dùng `Path.normalize().startsWith(base)` **không tự bảo vệ** khỏi mọi symlink attack.

### 9.3. Dùng quyền tường minh, không giả lập `java.security.Permission`

Trong code mới, có thể biểu diễn quyền nghiệp vụ bằng **enum, scope hoặc permission string riêng của ứng dụng**:

```java
enum Action {
    READ_REPORT,
    EXPORT_REPORT,
    DELETE_REPORT
}

boolean allowed = policyEngine.isAllowed(
        authenticatedIdentity, Action.READ_REPORT, report);
```

`policyEngine` và `authenticatedIdentity` là **abstraction minh họa**; cần implement/quy định trong hệ thống, không phải một Java SE permission engine có sẵn. Lợi ích là quy tắc xét duyệt **minh bạch, kiểm thử được** và không phụ thuộc các API đã vô hiệu hóa của Security Manager.

**Không đồng nhất `SecurityException` của service với kết quả của `AccessController.checkPermission`.** Cả hai có thể mang thông báo “denied”, nhưng ngoại lệ service được ném **sau khi chính ứng dụng kiểm tra chính sách hợp lệ**; còn exception từ `AccessController` là hệ quả API legacy luôn từ chối.

## 10. JAAS: `Subject.current` và `Subject.callAs` thay cho bối cảnh ACC

Một phần mã lịch sử không dùng Security Manager làm sandbox, mà dùng **`javax.security.auth.Subject`** để truyền **danh tính đã được xác thực** qua đoạn code thực thi.

Trước đây, thư viện có thể gọi:

```java
// Legacy, KHÔNG dùng trong code mới:
Subject oldSubject = Subject.getSubject(
        AccessController.getContext());
```

**Từ JDK 24, `Subject.getSubject(AccessControlContext)` luôn ném `UnsupportedOperationException`.** Do đó không phải mọi ứng dụng JAAS đều có thể chạy nguyên trạng dù `AccessController.doPrivileged` vẫn chạy. Hai phương thức **`Subject.current()` và `Subject.callAs(subject, action)`** (có từ JDK 18, còn phù hợp trên JDK 25/27) thay thế cách lấy/truyền subject trong một dynamic scope.

### 10.1. Ví dụ `Subject.callAs` có thể chạy

Tạo **`SubjectContextDemo.java`**:

```java
import java.security.Principal;
import javax.security.auth.Subject;

public final class SubjectContextDemo {
    record UserPrincipal(String name) implements Principal {
        @Override
        public String getName() {
            return name;
        }
    }

    public static void main(String[] args) {
        Subject alice = new Subject();
        alice.getPrincipals().add(new UserPrincipal("alice"));
        alice.setReadOnly();

        System.out.println("Before: " + Subject.current());

        String name = Subject.callAs(alice, () -> {
            Subject current = Subject.current();
            if (current == null) {
                throw new IllegalStateException("Subject missing");
            }
            return current.getPrincipals(UserPrincipal.class)
                    .stream()
                    .findFirst()
                    .orElseThrow()
                    .getName();
        });

        System.out.println("Inside: " + name);
        System.out.println("Restored: "
                + (Subject.current() == null));
    }
}
```

Chạy:

```bash
javac --release 25 SubjectContextDemo.java
java SubjectContextDemo
```

Kết quả:

```text
Before: null
Inside: alice
Restored: true
```

**Hợp đồng quan trọng:**

- `callAs(subject, callable)` **bind `Subject` trong phạm vi chạy action**, sau đó **khôi phục binding cũ** kể cả khi action lỗi.
- `Subject.current()` trả `Subject` hiện hành, hoặc `null` nếu chưa có binding.
- `Subject.callAs` **không tự kiểm tra authorization**. Nó truyền context identity; business service vẫn phải xét quyền.
- Nếu `Callable.call()` ném checked/unchecked exception, `Subject.callAs` có thể **bọc bằng `CompletionException`** theo Javadoc. Hãy kiểm thử lỗi và điều chỉnh `catch` khi thay `doAs`.
- `Subject` chứa tập principals/credentials; giữ tập dữ liệu hợp lý, **giới hạn lifetime** và bảo vệ private credentials. Không đưa `Subject` chưa được xác thực vào context rồi coi nó là danh tính đáng tin.

### 10.2. Mã `doAs` cũ chưa bị vô hiệu hóa hoàn toàn

Theo Oracle, `Subject.doAs(...)` và `doAsPrivileged(...)` **vẫn chạy action và bind subject** từ JDK 24, dù ngữ nghĩa “privileged” liên quan Security Manager không còn. Các method này **deprecated for removal**, nên code mới/đang di trú nên dùng:

| Cách legacy | Cách hiện hành |
|---|---|
| `Subject.getSubject(AccessController.getContext())` | `Subject.current()` |
| `Subject.doAs(subject, action)` | `Subject.callAs(subject, callable)` |
| `Subject.doAsPrivileged(subject, action, acc)` | `Subject.callAs(subject, callable)` cho **scope identity**; không có tương đương privilege-restriction theo ACC. |
| Kiểm tra `Subject` kết hợp `Permission` qua policy/SM | **Kiểm tra authorization trong ứng dụng** dựa trên principal/claims đã xác thực. |

**Phân biệt JAAS authentication với authorization cũ:** JAAS LoginModule, authentication flow và `Subject` vẫn là những công cụ có thể sử dụng. Nhưng **JAAS authorization phụ thuộc `SecurityManager`/policy không còn được hỗ trợ**; việc có một `Subject` không khiến Java tự chặn file/network theo principal. Không xóa toàn bộ JAAS chỉ vì Security Manager mất, và không giữ mô hình permission-based authorization đã ngừng hoạt động.

## 11. Chạy mã không đáng tin: không có sandbox Java SE thay thế tương đương

**JEP 486 không giới thiệu một API `Sandbox` mới** thay cho Security Manager. Theo Oracle Migration Guide và Security Developer's Guide, nếu ứng dụng thực sự cần chạy **plugin, script, code từ đối tác hoặc mã do người dùng tải lên** với quyền hạn giới hạn, nên chuyển ranh giới tin cậy ra ngoài cùng JVM process.

### Thiết kế phân tách process

```text
                  SERVICE ĐÁNG TIN CẬY
          ┌────────────────────────────────┐
          │ Authentication / authorization │
          │ Validation / quota / audit     │
          │ Chọn task và giới hạn dữ liệu  │
          └─────────────┬──────────────────┘
                        │ IPC/RPC contract có auth
                        ▼
          ┌────────────────────────────────┐
          │ PLUGIN / WORKER KHÔNG TIN CẬY  │
          │ Process, container hoặc VM riêng│
          │ UID riêng, resource limits     │
          │ Minimal filesystem mounts      │
          │ Network egress policy          │
          └────────────────────────────────┘
```

Các lớp kiểm soát có thể kết hợp:

| Nhu cầu | Cơ chế hiện hành | Giới hạn cần nhớ |
|---|---|---|
| Giới hạn file đọc/ghi | **OS user/group**, ACL, read-only filesystem, mount namespace, chỉ mount thư mục được phép. | Root/container privilege có thể phá một số rào chắn nếu cấu hình sai; test quyền process thật. |
| Giới hạn network egress | Firewall/ACL, Kubernetes NetworkPolicy, proxy egress, cloud VPC security controls. | Network policy không tự kiểm tra authorization ở endpoint đích. |
| Giới hạn CPU/RAM/process | Cgroups, container resource limits, OS quotas, VM isolation. | Resource limits không làm mã không đáng tin trở thành an toàn về logic. |
| Giảm khả năng gọi syscall nguy hiểm | Linux **seccomp**, AppArmor/SELinux, macOS App Sandbox hoặc cơ chế OS tương ứng. | Policy phụ thuộc OS, phải đánh giá tương thích JDK/native libraries. |
| Cách ly nhiều người dùng/rủi ro cao | **VM/hypervisor** hoặc service biệt lập mạnh hơn. | Tốn chi phí triển khai nhưng ranh giới rõ hơn JVM class loader. |
| Xác thực lời gọi nghiệp vụ | OAuth/OIDC/JWT validation, mTLS, RBAC/ABAC, tenant/resource checks. | Chỉ hiệu lực nếu mọi data access path đều đi qua kiểm tra. |

**Không coi `ClassLoader`, JPMS exports/opens hoặc reflection flags là sandbox cho mã ác ý.** Chúng có vai trò tổ chức/encapsulation code và giúp giảm phụ thuộc không chủ đích, nhưng không thay thế cơ chế cưỡng chế file/network ở process boundary.

### Những thứ vẫn được sử dụng nhưng không khôi phục Security Manager

- **`--enable-native-access`** quản lý quyền truy cập một số ranh giới JNI/FFM, **không phải** file/network Java `Permission` và không tạo sandbox.
- **`--add-opens` / `--add-exports`** ảnh hưởng module encapsulation, không thay `java.policy`.
- **JDK Flight Recorder, logging, Java agents** giúp quan sát/chặn có điều kiện trong một số mô hình instrumentation, **không** trở thành Security Manager mới.
- **JCA/JCE, TLS, key stores, signature validation** vẫn cần cho bảo mật dữ liệu/đường truyền; chúng không tự giới hạn untrusted bytecode trong cùng process.
- **Containers** chỉ cung cấp isolation khi có cấu hình OS phù hợp (non-root, ít capabilities, kernel isolation, resource quotas, mount/network policies); **container mặc định** không phải một giải pháp bảo mật tuyệt đối.

### Khi cần chặn `System.exit` của một plugin

Trong mô hình Security Manager cũ, code có thể dựa vào `checkExit`. Từ JDK 24, API kiểm tra đó không còn ngăn code trong cùng process gọi `System.exit` theo cơ chế SM.

Nếu plugin là mã **không tin cậy**, cách an toàn hơn là chạy ở **process con** riêng: `System.exit` của plugin kết thúc **worker**, không kéo sập service cha. Với plugin đáng tin chỉ cần tránh shutdown do lỗi, thiết kế plugin interface/lifecycle, code review, error handling và các biện pháp instrumentation có kiểm soát. **Không** tuyên bố một javaagent luôn chặn được mọi kỹ thuật kết thúc process.

## 12. Kiểm toán mã cũ và dependency trước khi nâng JDK

### 12.1. Tìm kiếm những vị trí ảnh hưởng

Tìm trong source và cấu hình build/triển khai các chuỗi:

```text
System.getSecurityManager
System.setSecurityManager
SecurityManager
AccessController.doPrivileged
AccessController.checkPermission
AccessController.getContext
AccessControlContext
Policy.getPolicy
Policy.setPolicy
Permission.checkGuard
Subject.getSubject
Subject.doAs
java.security.manager
java.security.policy
java.policy
policy.url.
java.security.debug=access
```

**Đừng tự động xóa mọi kết quả**. Cùng một API có thể là **wrapper tương thích không còn ý nghĩa**, **security check bắt buộc phải viết lại**, hoặc **một đoạn test dùng để giả lập hệ thống cũ**. Hãy phân loại trước khi sửa.

Nếu sử dụng Git hoặc công cụ grep, có thể tìm trong **repository riêng của dự án cần di trú**. Đây là ví dụ lệnh cho người học chạy tại dự án của mình, **không** phải yêu cầu đọc những file khác ngoài bài được giao:

```bash
git grep -n -E 'AccessController|SecurityManager|Policy\.setPolicy|java\.security\.manager|java\.security\.policy'
```

Trên Windows PowerShell, nếu không dùng Git:

```powershell
Get-ChildItem -Recurse -File -Include *.java,*.xml,*.properties,*.gradle,*.yml,*.yaml,*.sh,*.ps1 |
    Select-String -Pattern 'AccessController','SecurityManager','Policy.setPolicy','java.security.manager','java.security.policy'
```

Lệnh PowerShell có thể scan nhiều file trong một dự án lớn; cần giới hạn thư mục/phạm vi và tôn trọng thông tin nhạy cảm. Nếu JAR dependency đã biên dịch, source search **không đủ**; phải quét bytecode và chạy integration tests.

### 12.2. Dùng `jdeprscan` để tìm API bị deprecated for removal

Oracle Migration Guide hướng dẫn dùng **`jdeprscan`** để liệt kê API sẽ bị loại bỏ. Với artifact đã xây dựng (đường dẫn minh họa):

```bash
jdeprscan --for-removal build/libs/app.jar
```

Nếu cần chỉ định dependencies để phân giải type:

```bash
jdeprscan --for-removal --class-path libs/app-dependency.jar build/libs/app.jar
```

**Giới hạn:** `jdeprscan` phân tích các tham chiếu ở bytecode, không phát hiện đầy đủ reflection, configuration-driven class loading, việc JVM được bật Security Manager từ startup script hoặc mã native. Tool cũng sẽ báo **nhiều API deprecated for removal không liên quan SM**; lọc theo mục tiêu mà không bỏ qua lỗi quan trọng khác.

**Lưu ý phiên bản:** Oracle mô tả cách dùng một JDK 17–23 để nghiên cứu hành vi Security Manager cũ; không nên chạy bản JDK ấy trong production chỉ để duy trì sandbox. `jdeprscan` trên JDK 25+ vẫn hữu ích cho **tìm tham chiếu deprecated** nhưng không tái hiện permission enforcement của thời kỳ trước.

### 12.3. Phân loại ảnh hưởng theo severity

| Loại phụ thuộc phát hiện | Ảnh hưởng trên JDK 24+ | Mức ưu tiên |
|---|---|---|
| Startup script có `-Djava.security.manager=allow` hoặc `=default` | JVM **không khởi động**. | **P0 — sửa trước khi nâng**. |
| Code gọi `System.setSecurityManager` khi init/test | `UnsupportedOperationException`; có thể fail startup. | **P0/P1**, tùy đường gọi. |
| Mã sandbox plugin dựa vào file `java.policy` để hạn chế I/O | Permission **không còn được thi hành**, có nguy cơ truy cập rộng hơn. | **P0 — rủi ro bảo mật**, cần thiết kế isolation mới. |
| Gọi `AccessController.checkPermission`/`Policy.setPolicy` | Ném exception vô điều kiện. | **P1** nếu nghiệp vụ bị chặn. |
| `Subject.getSubject(AccessController.getContext())` | Luôn `UnsupportedOperationException`. | **P1** với authentication/session handling. |
| Chỉ có `AccessController.doPrivileged` quanh code tin cậy | Có thể vẫn chạy, nhưng wrapper không còn ý nghĩa quyền. | **P2**: dọn deprecation/exception handling, kiểm tra assumption. |
| `if (System.getSecurityManager() != null) check...` | Nhánh kiểm tra không bao giờ chạy. | **P0 nếu đó là kiểm tra bảo mật duy nhất**, P2 nếu chỉ là compatibility hook. |
| Policy/config file còn sót nhưng không được tham chiếu | Không còn tác dụng. | **P2**: cleanup để tránh tạo cảm giác an toàn giả. |

Không hạ thấp một chỗ chỉ vì ứng dụng “vẫn chạy”: **fail-open** thường nguy hiểm hơn exception dễ quan sát. Ví dụ plugin có thể đọc dữ liệu vượt phạm vi trong khi tất cả smoke tests vẫn pass, nếu policy cũ không còn cưỡng chế.

## 13. Ma trận kiểm thử: chứng minh cả tính đúng và giới hạn quyền

Nâng cấp từ Java 21/23 sang 24–27 đòi hỏi kiểm tra **hai hướng ngược nhau**:

- **Negative compatibility tests:** những cách bật Security Manager/API legacy phải thất bại hoặc hành xử theo hợp đồng mới; không che lỗi đó.
- **Security regression tests:** những tài nguyên **không được phép** vẫn phải bị chặn bởi **policy hiện hành** (ứng dụng hoặc OS), dù Security Manager không tồn tại.

### 13.1. Bộ thử nghiệm tối thiểu

| Trường hợp kiểm thử | Hành vi mong đợi trên JDK 25/27 | Có thể phát hiện gì? |
|---|---|---|
| Chạy bình thường không `-Djava.security.manager` | JVM khởi động. | Startup không còn phụ thuộc Security Manager. |
| Chạy với `-Djava.security.manager=allow` | **JVM startup thất bại**. | Flag legacy còn trong script/container/runtime. |
| `System.getSecurityManager()` | `null`. | Branch `if(sm != null)` không được kích hoạt. |
| `System.setSecurityManager(null)` | `UnsupportedOperationException`. | Code vẫn cố thay đổi Security Manager. |
| `AccessController.doPrivileged(action)` | Action chạy, giá trị trả đúng. | Wrapper cũ có thể còn chạy nhưng không còn privilege semantics. |
| `AccessController.checkPermission(permission)` | `AccessControlException`. | Mã check quyền kiểu cũ sẽ fail-closed. |
| `Policy.getPolicy().implies(domain, permission)` | `false`. | Policy cũ không còn là nguồn quyết định quyền. |
| `Policy.setPolicy(policy)` | `UnsupportedOperationException`. | Không thể cài custom policy JVM. |
| `Subject.getSubject(acc)` | `UnsupportedOperationException`. | Đoạn JAAS dựa vào ACC phải di trú. |
| `Subject.callAs(s, action)` và `Subject.current()` | Đúng subject trong action; ngoài scope khôi phục subject cũ. | Context identity vẫn hoạt động khi dùng API phù hợp. |
| Report của tenant A đọc bằng tài khoản tenant B | **Bị authorization service từ chối**. | Không bị fail-open khi bỏ Security Manager. |
| Plugin không đáng tin đọc file ngoài mount được cấp | **Bị OS/container chặn**, bất kể Java Permission. | Process isolation thực sự áp dụng. |
| Egress request từ worker tới host bị cấm | **Bị network boundary chặn**. | Không dựa vào `SocketPermission` không còn hiệu lực. |

### 13.2. Nguyên tắc test âm tính không gây rủi ro

**Không thử “vượt sandbox” trên máy production hoặc tài khoản có dữ liệu thật**. Với OS/container isolation, dùng **file canary không nhạy cảm** nằm ngoài mount cho phép, test host/port giả lập và user có quyền tối thiểu. Test phải có trạng thái **từ chối xác định**, không chỉ là request timeout mơ hồ.

Ví dụ:

```text
integration test:
  identity: tenant-a, permission report:read
  resource: report của tenant-b
  expected: FORBIDDEN

container isolation test:
  worker UID: unprivileged
  allowed mount: /work/input (read-only)
  canary path: /protected/canary.txt (không chứa dữ liệu thật)
  expected: OS access denied
```

**Tách nguồn kết luận:** test thứ nhất kiểm tra **authorization nghiệp vụ**; test thứ hai kiểm tra **OS/container boundary**. Cùng trả “denied” nhưng do hai cơ chế hoàn toàn khác. Nếu ứng dụng tự phát `SecurityException`, không lấy đó làm bằng chứng container đã ngăn được đọc file ngoài mount.

### 13.3. Đừng chỉ test happy path của mã di trú

Với `ReportAuthorizationDemo`, test đủ:

1. Người đã xác thực có `report:read` và đúng tenant → được đọc.
2. Người thiếu `report:read` → bị từ chối.
3. Người có quyền nhưng khác tenant → bị từ chối.
4. ID báo cáo không tồn tại → lỗi theo policy không làm lộ thông tin cross-tenant.
5. Client cố tự sửa `tenantId`/`authorities` trong payload → lớp authentication **không tin** dữ liệu đó.
6. Có nhiều request/virtual threads song song → identity của request A **không rò sang request B**.
7. Repository/data layer có đường đọc phụ không qua service → phải bổ sung kiểm soát tại repository hoặc data boundary.

Tùy threat model, có thể yêu cầu API trả **cùng mã lỗi bên ngoài** cho resource không tồn tại và resource thuộc tenant khác để giảm khả năng liệt kê ID; bài demo tách hai ngoại lệ **chỉ cho mục đích minh họa logic**.

## 14. Lỗi thường gặp và đường di trú đúng

| Dấu hiệu | Nguyên nhân | Khắc phục |
|---|---|---|
| `Error occurred during initialization of VM` khi nâng lên JDK 25 | Script còn `-Djava.security.manager=allow`/`=default`. | Gỡ option, kiểm tra config deployment và bỏ kiến trúc SM. |
| `UnsupportedOperationException: Setting a Security Manager is not supported` | Framework/thư viện gọi `System.setSecurityManager`. | Nâng thư viện để bỏ cài SM; nếu cần sandbox, cách ly ở process/OS. |
| `AccessControlException` dù filesystem cho phép truy cập | Code chủ động gọi `AccessController.checkPermission`. | Bỏ check legacy, thay bằng authorization/OS control đúng mục đích. |
| `Policy.getPolicy().implies` luôn `false`, ứng dụng từ chối mọi thao tác | Dùng SM policy làm policy engine nghiệp vụ. | Chuyển quyền sang engine ứng dụng hoặc IAM/RBAC/ABAC. |
| Service vẫn chạy nhưng plugin đọc được file ngoài phạm vi trước đây | `java.policy` không còn cưỡng chế, process OS có quyền rộng. | **Đánh giá security incident risk**, giảm quyền process/mount/egress, tách plugin. |
| `Subject.getSubject(AccessController.getContext())` ném exception | ACC không còn là cơ chế lưu Subject. | `Subject.current()`; dùng `Subject.callAs` để bind. |
| `Subject.doAs` còn chạy nên tưởng JAAS authorization vẫn còn | `doAs` chỉ còn bind subject, không thực thi SM permission checks. | Authorization phải do ứng dụng kiểm tra tường minh. |
| `ClassLoader` riêng mà vẫn đọc được file | Class loader không phải OS sandbox, SM không còn. | Chạy code không tin cậy ở process/container khác. |
| Bật `--add-opens` hoặc `--enable-native-access` nhưng policy vẫn không chặn | Đó là những cơ chế khác, không bật SM. | Thiết kế riêng authorization và ranh giới process. |
| Còn `java.security.policy` trong startup, app chạy bình thường nên nghĩ có sandbox | Thuộc tính bị bỏ qua. | Audit và loại bỏ cấu hình giả an toàn, thiết kế kiểm soát thay thế. |
| Build thất bại vì API Security Manager “for removal” | Tham chiếu legacy bị cảnh báo hoặc bị toolchain/linter chặn. | Phân loại và di trú; chỉ suppression giới hạn cho test tương thích, không che lỗi bảo mật. |
| Cùng một phiên chạy có `SecurityException` từ service mới | Do **ứng dụng chủ động kiểm tra**, không phải SM. | Xem policy decision/audit và logic nghiệp vụ, không thử sửa `java.policy`. |

### Không đề xuất “mẹo” tái tạo Security Manager

**Không** dùng các phương án sau như lời giải:

- Cài custom `SecurityManager` rồi bắt ngoại lệ khi cài để chạy tiếp.
- Sử dụng `Policy.setPolicy` hoặc `AccessController.checkPermission` để tự xây sandbox giả.
- Sao chép `java.policy` từ JDK cũ vào JDK 27.
- Chuyển sang `-Djava.security.manager=allow` hoặc `--enable-preview` để né lỗi.
- Chạy cùng JVM những plugin không tin cậy rồi chỉ dùng module exports hoặc class loader để “khóa” hệ thống file.
- Bắt mọi `SecurityException` và tiếp tục xử lý nghiệp vụ mà không có authorization thay thế.

Những cách này hoặc **không hoạt động**, hoặc **tạo cảm giác an toàn giả**. Di trú đúng phải dựa trên mục đích kiểm soát ban đầu và threat model.

## 15. Checklist nâng cấp và bài tập thực hành

### 15.1. Checklist trước khi phát hành trên JDK 25/27

- [ ] Xác nhận **JDK version/vendor/build** và tập hợp JVM options của tất cả launcher, container và test runners.
- [ ] Đã loại bỏ mọi cấu hình cố **bật** Security Manager ở JVM startup.
- [ ] Đã tìm `AccessController`, `Policy`, `Permission`, `System.setSecurityManager` và `Subject.getSubject` trong source **và** dependencies.
- [ ] Đã phân loại đúng đoạn code **chỉ compatibility wrapper**, **exception path**, **authorization enforcement** và **sandbox untrusted code**.
- [ ] Không còn dựa vào `java.security.policy` hoặc `java.policy` để hạn chế file/network/process.
- [ ] Các `AccessController.checkPermission`/`Policy.setPolicy` quan trọng đã được thay bằng quy tắc **có hiệu lực thật**.
- [ ] Các `doPrivileged` không thiết lập sự an toàn giả; những wrapper có thể bỏ đã được đơn giản hóa, exception handling đã cập nhật.
- [ ] Mã JAAS cần identity context dùng `Subject.current`/`callAs`, không dùng `Subject.getSubject(acc)`.
- [ ] Có authorization tests cho **khác tenant, thiếu quyền, resource ownership, đường truy cập phụ và identity spoofing**.
- [ ] Plugin/script/untrusted bytecode đã được cách ly bằng **process/container/OS/VM** phù hợp; kiểm thử file/network denial từ tài khoản thật của worker.
- [ ] Kế hoạch quản lý logs/secrets, cập nhật phụ thuộc và rollback không khôi phục sandbox Java legacy.
- [ ] Kiểm tra ứng dụng trên **đúng JDK LTS/runtime đích** và chạy negative tests; báo cáo rõ các assumptions đã thay đổi.

### 15.2. Bài tập áp dụng

1. **`doPrivileged`:** Nếu `AccessController.doPrivileged(() -> readConfig())` trên JDK 27 trả được dữ liệu, điều đó có chứng minh `readConfig()` có quyền đặc biệt riêng không? Vì sao?
2. **`checkPermission`:** Một service gọi `AccessController.checkPermission(new FilePermission("report.txt","read"))` trước khi mở file. Dự đoán kết quả trên JDK 25, bất kể file có thể đọc theo OS.
3. **Policy:** Vì sao `-Djava.security.policy=/opt/app.policy` không còn bảo vệ `/srv/secrets`? Hãy nêu hai cơ chế còn áp dụng có thể thực thi giới hạn tương ứng.
4. **Fail-open:** Trong mã cũ có `if (System.getSecurityManager() != null) { checkPermission(); }`. Trên JDK 27 đoạn kiểm tra có còn chạy không? Nếu đó là lớp authorization duy nhất, rủi ro gì xuất hiện?
5. **Fail-closed:** Vì sao `Policy.getPolicy().implies(domain, permission)` trả false không chứng minh JVM đã chặn `Files.readString`?
6. **Startup:** `java -Djava.security.manager=allow -jar app.jar` hoạt động trên JDK 25 không? Có một cờ khác để bật lại SM không?
7. **JAAS:** Sửa đoạn `Subject.getSubject(AccessController.getContext())` bằng API nào? Nếu muốn chạy một callback trong scope của `Subject`, dùng API nào?
8. **Business authorization:** Mở rộng `ReportAuthorizationDemo` thêm `DELETE_REPORT` và kiểm thử người có `report:read` nhưng thiếu quyền xóa.
9. **Tenant isolation:** Vì sao chỉ xác nhận người dùng đã đăng nhập **không đủ** để đọc báo cáo của tenant khác?
10. **Container:** Một plugin chạy trong cùng process của service có quyền OS đọc secret. ClassLoader mới có đủ cách ly không? Bạn sẽ thay kiến trúc thế nào?
11. **Audit:** Khi `jdeprscan` báo tham chiếu `AccessController.doPrivileged` nhưng không báo `checkPermission`, có thể kết luận ứng dụng an toàn trên JDK 27 không? Thiếu bước kiểm tra nào?
12. **JDK migration:** Thiết kế test âm tính cho startup flags, policy files và resource isolation trước khi rollout một Java service nâng lên JDK 25 LTS.

### 15.3. Đáp án tóm tắt

1. **Không**; action chỉ chạy như lời gọi thông thường, không có privilege elevation.
2. **`AccessControlException`**; không dựa vào khả năng file có thể đọc theo OS.
3. Policy file bị **bỏ qua**; thay bằng **OS/container filesystem isolation** và **authorization trong ứng dụng** khi mục tiêu là quyền nghiệp vụ.
4. **Không chạy** vì `getSecurityManager() == null`; có nguy cơ **fail-open**.
5. `Policy` hiện tại **không cấp quyền**, nhưng OS/JVM không tự áp nó để chặn file read.
6. **Không**; JVM init thất bại và **không có cờ** phục hồi SM.
7. `Subject.current()`, `Subject.callAs(...)`; vẫn phải tự kiểm tra quyền.
8. Kiểm tra `Action.DELETE_REPORT` trước thao tác xóa; test thiếu quyền bị từ chối.
9. Phải kiểm tra **resource ownership/tenant và action** cùng danh tính.
10. **Không**; dùng process/container/VM isolation với quyền tài nguyên rõ.
11. **Không**; phải kiểm tra policy config, plugin trust, branches skip SM, dependencies và runtime behavior.
12. Test startup **fail đúng** với SM flag, app **không dựa** vào policy, resource **bị từ chối đúng** bởi OS/app boundary.

## 16. Tài liệu chính thức và nguồn kiểm chứng

- [OpenJDK — JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486): thay đổi chính thức trong **Java 24**, tính bất khả thi của việc bật lại SM, phạm vi suy giảm API và kế hoạch loại bỏ.
- [OpenJDK — JEP 411: Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411): **mốc lịch sử JDK 17**, giúp phân biệt deprecation với việc **permanently disabled** từ Java 24.
- [Oracle — The Security Manager Is Permanently Disabled, JDK 27](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html): bảng **API affected** đầy đủ, quy định `doPrivileged`, `checkPermission`, `Policy`, startup options và các ví dụ di trú còn áp dụng.
- [Oracle — The Security Manager Is Permanently Disabled, JDK 25](https://docs.oracle.com/en/java/javase/25/security/security-manager-is-permanently-disabled.html): đối chiếu chính sách trên **Java 25 LTS**, gồm JAAS, properties và `java.policy`.
- [Oracle — Security Developer's Guide, JDK 27](https://docs.oracle.com/en/java/javase/27/security/index.html): cổng hướng dẫn bảo mật Java SE hiện hành; phân biệt các cơ chế Java Security vẫn được hỗ trợ với Security Manager đã vô hiệu hóa.
- [Oracle — `AccessController`, Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/AccessController.html): `doPrivileged` chỉ chạy action, `checkPermission` luôn từ chối; API **deprecated for removal**.
- [Oracle — `AccessControlContext`, Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/AccessControlContext.html): trạng thái không còn là permission context hữu ích.
- [Oracle — `Policy`, Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/Policy.html): policy hiện hành không cấp permission; `setPolicy` không được hỗ trợ.
- [Oracle — `ProtectionDomain`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/ProtectionDomain.html): phân biệt static permissions và policy grants; không suy nó tự chặn I/O.
- [Oracle — `Subject`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/security/auth/Subject.html): `current`/`callAs`, deprecation của `getSubject`/`doAs` và contract scope/exception.
- [Oracle — JAAS Reference Guide, JDK 26](https://docs.oracle.com/en/java/javase/26/security/java-authentication-authorization-service-jaas-reference-guide.html): **JAAS authorization dựa trên SM không còn hỗ trợ**; authentication và context identity phải được phân biệt.
- [Oracle — JDK 24 Security Enhancements, Inside Java](https://inside.java/2025/04/08/jdk24-security-enhancements/): giải thích hành vi `AccessController`/`Policy` và cách di trú `Subject`.
- [Oracle — Migrating from JDK 8 to Later JDK Releases, JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): xác nhận **không có Security Manager replacement**, đề cập sandbox/OS alternatives.
- [Oracle — `jdeprscan` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeprscan.html): phân tích bytecode dùng API bị deprecation và `--for-removal`.
- [Oracle — Secure Coding Guidelines for Java SE](https://www.oracle.com/java/technologies/javase/seccodeguide.html): nhiều guideline khác vẫn có giá trị; đặc biệt phần **`AccessController.doPrivileged`** ghi rõ **chỉ còn áp dụng trước Java 24**, không lấy làm thực hành hiện hành.
- [Oracle — Removed APIs / Migration Guide, JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/removed-apis.html): cách dùng `jdeprscan` và xác định mức tương thích trong giai đoạn nâng JDK.

**Ghi nhớ:** Từ **JDK 24**, Security Manager đã **vô hiệu hóa vĩnh viễn**, không có flag khôi phục. `AccessController.doPrivileged` vẫn **chạy action nhưng không nâng quyền**; `AccessController.checkPermission` luôn **ném `AccessControlException`**; `Policy` không cấp permission và `java.security.policy` **không còn được thi hành**. Một số mã cũ chỉ còn wrapper vô nghĩa, một số **từ chối toàn bộ**, trong khi sandbox phụ thuộc policy có thể **mất bảo vệ**. Trên **JDK 25 LTS/27**, hãy thay authorization bằng **quy tắc nghiệp vụ rõ ràng**, dùng `Subject.current`/`Subject.callAs` cho context identity nếu cần, và **cách ly code không tin cậy qua process/container/OS**; luôn kiểm thử **cả hành vi cho phép và từ chối** trước khi phát hành.
