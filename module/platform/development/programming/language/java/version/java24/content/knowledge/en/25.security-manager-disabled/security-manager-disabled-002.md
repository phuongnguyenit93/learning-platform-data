# Hành vi khi truyền -Djava.security.manager lúc khởi động

> **Chương:** Security Manager bị vô hiệu hóa — **JAVA_VERSION_JAVA24**. Bài học tập trung vào **JEP 486: Permanently Disable the Security Manager**: điều gì xảy ra khi truyền `-Djava.security.manager` ở dòng lệnh khởi động JVM, cách nhận diện lỗi xuất hiện trước `main()` và quy trình thay thế những phụ thuộc Security Manager trên JDK hiện hành. Đây là một phần của việc đánh giá và nâng cấp Java 24 an toàn cùng với các khả năng mới như Stream Gatherers, Class-File API, virtual threads, AOT và mật mã hậu lượng tử.

**Tính cập nhật (29/11/2026):** Từ **JDK 24**, Security Manager đã **bị vô hiệu hóa vĩnh viễn**, không thể bật khi khởi động hoặc cài đặt trong lúc chạy. JDK 25–27 tiếp tục hành vi này. **API SecurityManager và những API liên quan vẫn tồn tại trong JDK 27 nhưng đã deprecated for removal**, do đó không được nhầm “không hoạt động” với “class/method đã bị xóa”. Các giá trị `-Djava.security.manager` yêu cầu bật hoặc cho phép cài Security Manager khiến **VM initialization error**, không chỉ cảnh báo. Giá trị **`disallow` vẫn hợp lệ**, nhưng hoàn toàn không cần thiết để bảo đảm manager đã tắt.

## 1. Mục tiêu và điều kiện học

Sau bài này, người học có thể:

1. Giải thích mục đích lịch sử của `java.lang.SecurityManager`, security policy và system property `java.security.manager`.
2. Phân biệt JEP 411 (JDK 17: deprecated for removal), thay đổi mặc định JDK 18–23 và JEP 486 (JDK 24: permanently disabled).
3. Dự đoán đúng hành vi với `-Djava.security.manager`, `=""`, `=allow`, `=default`, `=disallow` và tên subclass.
4. Chẩn đoán lỗi xuất hiện **trước `main()`** và lấy exit code, stderr thay vì tìm lỗi trong application logger.
5. Phân biệt `System.setSecurityManager(...)` ném `UnsupportedOperationException` với lỗi `java.lang.Error` do JVM khởi tạo.
6. Nhận biết thay đổi ở `AccessController`, `Policy`, `Subject` và một phần RMI.
7. Tìm cấu hình legacy trong startup scripts, build tools, container và environment variables.
8. Di chuyển ngữ cảnh danh tính sang `Subject.current()`/`Subject.callAs()` khi phù hợp; triển khai authorization tường minh tại application layer.
9. Lựa chọn process isolation, quyền OS hoặc sandbox/container thay cho cơ chế permission nội bộ JVM đã bị bỏ.
10. Thiết kế smoke tests và regression tests cho quá trình nâng cấp JDK 24–27.

**Điều kiện:** JDK 24 hoặc mới hơn, biết cú pháp `java`/`javac` và Java cơ bản. Ví dụ Java dùng thư viện chuẩn, không cần bật preview hoặc thêm module. Code legacy chỉ dành cho **chẩn đoán**; không đề xuất thêm lời gọi Security Manager vào ứng dụng mới.

## 2. Security Manager từng giải quyết vấn đề nào?

Trước JDK 24, Security Manager được thiết kế để ứng dụng kiểm tra permissions của mã chạy **trong cùng JVM**. Một số hệ thống đã dùng nó để hạn chế truy cập file, network, reflection, class loading hoặc gọi `System.exit` từ plugin. Chính sách có thể đến từ file `java.policy`.

~~~text
Mô hình lịch sử (KHÔNG áp dụng từ JDK 24):

JVM
  ├── Mã ứng dụng
  ├── Plugin/extension
  └── SecurityManager
       └── checkPermission(Permission)
            ├── Được phép
            └── SecurityException nếu bị từ chối

Ví dụ cấu hình cũ:
java -Djava.security.manager -Djava.security.policy=app.policy -jar app.jar
~~~

Đây là mô hình permission enforcement đã bị loại khỏi hoạt động JVM, **không phải một cách harden Java 24 hiện nay**.

### Bốn khái niệm phải tách biệt

| Khái niệm | Tác dụng trước đây | JDK 24–27 |
|---|---|---|
| `java.lang.SecurityManager` | Đối tượng kiểm tra permissions | Không thể cài; API deprecated for removal |
| `-Djava.security.manager` | Cờ yêu cầu bật/cho phép Security Manager | Các giá trị kích hoạt làm JVM dừng trước main |
| `java.security.policy` và `java.policy` | Chính sách cấp permissions | Không còn hỗ trợ cơ chế policy này |
| Authorization của ứng dụng | Kiểm tra ai được làm gì trên dữ liệu | **Vẫn cần thiết**, phải thiết kế/triển khai độc lập |

**Security Manager bị tắt không có nghĩa “Java hết bảo mật”.** TLS/JSSE, JCA/JCE, keystore, certificate validation, quyền hệ điều hành, container isolation và các biện pháp kiểm soát truy cập của ứng dụng vẫn tồn tại. Tắt Security Manager nghĩa là không còn một **sandbox permissions chung dựa trên call stack bên trong JVM**.

## 3. Dòng thời gian JEP 411 → JEP 486

| Phiên bản | Trạng thái | Hệ quả |
|---|---|---|
| **JDK 17** | **JEP 411 — Deprecated for Removal** | Security Manager và API liên quan bị đánh dấu sẽ bị loại bỏ; còn chức năng cũ trong một số cấu hình |
| **JDK 18–23** | Mặc định không cho phép cài manager | Không đặt property hoặc đặt `disallow` không cho cài mới qua `setSecurityManager`; các cấu hình lịch sử có thể cho phép/bật |
| **JDK 24** | **JEP 486 — Permanently Disabled** | Cấu hình startup cố bật/cho phép manager làm lỗi khởi tạo; không thể cài manager khi chạy |
| **JDK 25–27** | Giữ hành vi JEP 486 | API vẫn còn để tương thích nhưng không cung cấp Security Manager hữu hiệu |
| **Bản tương lai** | API có kế hoạch bị xóa | Không suy đoán mốc loại bỏ nếu release notes chưa xác nhận |

**Chú ý cách gọi:** `Deprecated for removal` không đồng nghĩa đã xóa; `permanently disabled` nghĩa là code có thể vẫn biên dịch nhưng chức năng không còn hoạt động. Vì vậy trên **JDK 27** không nên mô tả `SecurityManager` là “đã bị xóa hoàn toàn”.

## 4. Bảng giá trị -Djava.security.manager khi JVM khởi động

Giả sử option `-D...` thực sự được đặt **trước tên main class hoặc `-jar`** và JVM đang chạy là JDK 24–27.

| Cấu hình JVM | Cách hiểu lịch sử | Hành vi JDK 24–27 |
|---|---|---|
| **Không có property** | Không yêu cầu manager | **Khởi động bình thường**, không có manager |
| **`-Djava.security.manager=disallow`** | Cấm cài manager | **Khởi động bình thường**, không có manager |
| **`-Djava.security.manager`** | Bật manager mặc định | **Lỗi VM initialization**, không vào main |
| **`-Djava.security.manager=""`** | Giá trị rỗng, bật manager mặc định | **Lỗi VM initialization** |
| **`-Djava.security.manager=allow`** | Cho phép cài manager sau khi khởi động | **Lỗi VM initialization**, dù chưa cài ngay |
| **`-Djava.security.manager=default`** | Chọn manager mặc định | **Lỗi VM initialization** |
| **`-Djava.security.manager=com.example.CustomSecurityManager`** | Chọn subclass cụ thể | **Lỗi VM initialization** |
| **`-Djava.security.manager=false`** | Sai tưởng là cờ tắt | **Lỗi VM initialization**; không phải special token hợp lệ |

**Quan trọng:** Từ `allow` không có nghĩa “được cho phép chạy chương trình bình thường”; nó đề nghị **cho phép Security Manager được cài** — hành vi đã bị JEP 486 cấm. Trong các giá trị đặc biệt từ Java cũ, **`disallow`** là giá trị tương thích với trạng thái vô hiệu hóa.

### Có nên giữ =disallow?

Nếu script cần bước tương thích tạm, `-Djava.security.manager=disallow` vẫn khởi chạy được. Tuy nhiên, **khuyến nghị xóa property** khỏi cấu hình JDK 24+ khi không còn ai phụ thuộc nó: manager mặc định đã tắt vĩnh viễn. Không dùng `disallow` để tuyên bố rằng hệ thống được **sandbox**; nó chỉ không cố bật một tính năng đã tắt.

## 5. Phân biệt lỗi trước main() với lỗi runtime

Khi nhận một option nhằm kích hoạt Security Manager, JVM dừng lúc khởi tạo. Oracle mô tả lỗi có dạng:

~~~text
Error occurred during initialization of VM
java.lang.Error: A command line option has attempted to allow or enable the
    Security Manager. Enabling a Security Manager is not supported.
~~~

Các dấu hiệu:

- `main()` **chưa được gọi**; không có dòng log do ứng dụng chủ động in trong main.
- Java process có **exit code khác 0**, khiến readiness/startup thất bại.
- Lỗi xuất hiện trên **stderr của process Java** hoặc log launcher/container supervisor, không nhất thiết có trong application log framework.
- Định dạng stack trace và số dòng trong `System.initPhase3` có thể thay đổi giữa các JDK update.
- Không có cờ được hỗ trợ để chuyển lỗi này thành warning hay bật lại Security Manager.

~~~mermaid
flowchart TD
    A["Java launcher nhận JVM options"] --> B{"java.security.manager yêu cầu bật/cho phép?"}
    B -->|"Không hoặc =disallow"| C["Khởi tạo JVM"]
    C --> D["Gọi main()"]
    B -->|"Có"| E["java.lang.Error<br/>VM initialization"]
    E --> F["Dừng process<br/>exit code != 0"]
~~~

**Khác với runtime:** Nếu ứng dụng chạy được rồi gọi `System.setSecurityManager(...)`, phương thức đó ném `UnsupportedOperationException`. Bạn có thể catch ngoại lệ trong main, nhưng **không thể catch lỗi VM initialization từ main** vì chương trình chưa chạy.

## 6. Chương trình Java minh họa việc có vào main hay không

Tạo file **`SecurityManagerStartupProbe.java`**:

~~~java
public final class SecurityManagerStartupProbe {
    public static void main(String[] args) {
        System.out.println("MAIN_REACHED");
        System.out.println("java.version = "
                + System.getProperty("java.version"));
        System.out.println("java.security.manager = "
                + System.getProperty(
                        "java.security.manager", "<not-set>"));
        System.out.println("READY");
    }
}
~~~

Đây là code Java bình thường, không sử dụng API `SecurityManager` legacy.

Biên dịch:

~~~shell
java --version
javac SecurityManagerStartupProbe.java
~~~

### Trường hợp 1 — không dùng property

~~~shell
java SecurityManagerStartupProbe
~~~

Bạn sẽ thấy `MAIN_REACHED` và `READY`, còn property là `<not-set>`:

~~~text
MAIN_REACHED
java.version = 24
java.security.manager = <not-set>
READY
~~~

Con số `24` chỉ để minh họa; bản update/vender có thể in chuỗi như `24.0.x`, `25.0.x` hoặc `27`.

### Trường hợp 2 — dùng disallow

~~~shell
java -Djava.security.manager=disallow SecurityManagerStartupProbe
~~~

Chương trình vẫn chạy:

~~~text
MAIN_REACHED
java.version = 24
java.security.manager = disallow
READY
~~~

Giá trị system property `disallow` **không có nghĩa** có một đối tượng manager được cài.

### Trường hợp 3 — dùng allow

~~~shell
java -Djava.security.manager=allow SecurityManagerStartupProbe
~~~

Kết quả phải là **VM initialization error**, không có dòng `MAIN_REACHED`. Có thể thử các cấu hình lỗi khác trong môi trường test:

~~~shell
java -Djava.security.manager SecurityManagerStartupProbe
java "-Djava.security.manager=" SecurityManagerStartupProbe
java -Djava.security.manager=default SecurityManagerStartupProbe
java -Djava.security.manager=com.example.CustomSecurityManager SecurityManagerStartupProbe
java -Djava.security.manager=false SecurityManagerStartupProbe
~~~

Các lệnh này là **negative tests**, không phải cấu hình được phép dùng trong sản phẩm.

### Kiểm tra exit code

Trên Bash:

~~~bash
java -Djava.security.manager=allow SecurityManagerStartupProbe
echo "exit_code=$?"
~~~

Trên PowerShell:

~~~powershell
java -Djava.security.manager=allow SecurityManagerStartupProbe
Write-Output "exit_code=$LASTEXITCODE"
~~~

**Diễn giải:** Nếu `exit_code` khác 0 và không in `MAIN_REACHED`, đó là bằng chứng cho lỗi khởi tạo trong bài này. Không hard-code một con số exit code duy nhất cho mọi JDK/launcher/OS: dùng quy tắc **nonzero** để phát hiện.

## 7. Đặt -D trước hay sau main class rất quan trọng

~~~text
java [JVM options] MainClass [application arguments]
java [JVM options] -jar app.jar [application arguments]
~~~

Hai lệnh sau khác nghĩa:

~~~shell
# Đây là JVM property: bị JDK 24+ từ chối.
java -Djava.security.manager=allow -jar app.jar

# Đây thường là argument của ứng dụng, không phải JVM property.
java -jar app.jar -Djava.security.manager=allow
~~~

Nếu câu lệnh thứ hai không gây VM initialization error, không có nghĩa JDK đã chấp nhận `allow`. JVM **không parse `-D` sau tên JAR thành JVM option**; tùy ứng dụng, chuỗi đó có thể được bỏ qua hoặc dùng làm input.

Trong các công cụ như Maven, Gradle, Spring Boot, systemd và Kubernetes, cần biết **vị trí thực tế** mà launcher đặt JVM options.

## 8. Những nơi có thể ẩn cờ java.security.manager

Khi ứng dụng nâng JDK rồi không khởi động, đừng chỉ xem mã nguồn `main()`. Rà soát:

- Shell scripts: `start.sh`, `run.sh`, `JAVA_OPTS`, `APP_JAVA_OPTS`.
- Dockerfile `ENTRYPOINT`/`CMD`, Docker Compose và image base mới.
- Kubernetes `command`/`args`, Helm values và deployment charts.
- Systemd `ExecStart`, Windows service wrappers, process supervisors.
- IDE run configurations, Maven Surefire `argLine`, Gradle `jvmArgs` hoặc tasks khởi chạy JVM fork.
- Biến môi trường JVM: **`JAVA_TOOL_OPTIONS`** và **`JDK_JAVA_OPTIONS`**.
- Các chương trình Java con do test runner, build tool hoặc ứng dụng tạo ra.
- Dòng lệnh thực tế sau khi template/entrypoint đã kết hợp các tùy chọn.

Kiểm tra trên Bash:

~~~bash
printf 'JAVA_TOOL_OPTIONS=%s\n' "$JAVA_TOOL_OPTIONS"
printf 'JDK_JAVA_OPTIONS=%s\n' "$JDK_JAVA_OPTIONS"
printf 'JAVA_OPTS=%s\n' "$JAVA_OPTS"
~~~

Trên PowerShell:

~~~powershell
Write-Output "JAVA_TOOL_OPTIONS=$env:JAVA_TOOL_OPTIONS"
Write-Output "JDK_JAVA_OPTIONS=$env:JDK_JAVA_OPTIONS"
Write-Output "JAVA_OPTS=$env:JAVA_OPTS"
~~~

`JAVA_OPTS` **không tự được Java launcher tiêu thụ**; chỉ có ý nghĩa nếu wrapper script đọc. Ngược lại, `JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS` có thể ảnh hưởng việc chạy JVM mà không thấy `-D...` trong lệnh gốc.

Nếu môi trường có:

~~~text
JDK_JAVA_OPTIONS=-Djava.security.manager=allow
~~~

thì ngay cả lệnh `java SecurityManagerStartupProbe` có thể thất bại trước main. Trong CI, cần lưu **stderr và thông tin về options đã khử bí mật**, không in toàn bộ environment nếu chứa credentials.

## 9. System.getSecurityManager và setSecurityManager ở runtime

JEP 486 cũng thay đổi API cho code **đã chạy vào main**:

| API | Hành vi JDK 24–27 |
|---|---|
| `System.getSecurityManager()` | **Luôn trả `null`** |
| `System.setSecurityManager(new SecurityManager())` | **Luôn ném `UnsupportedOperationException`** |
| `System.setSecurityManager(null)` | **Vẫn ném `UnsupportedOperationException`**, dù `null` không cài gì |
| `AccessController.doPrivileged(...)` | Chạy action ngay, không có tác dụng cấp quyền theo security policy |
| `AccessController.checkPermission(...)` | Luôn ném `AccessControlException` |
| `SecurityManager.check*` | Không còn khả năng cho phép theo policy; ném `SecurityException` |

### Ví dụ chẩn đoán (không dùng cho code mới)

Tạo **`SecurityManagerRuntimeProbe.java`**:

~~~java
@SuppressWarnings("removal")
public final class SecurityManagerRuntimeProbe {
    public static void main(String[] args) {
        System.out.println("Manager is null: "
                + (System.getSecurityManager() == null));

        try {
            System.setSecurityManager(null);
            System.out.println("UNEXPECTED");
        } catch (UnsupportedOperationException ex) {
            System.out.println("setSecurityManager: unsupported");
        }
    }
}
~~~

Chạy:

~~~shell
javac SecurityManagerRuntimeProbe.java
java SecurityManagerRuntimeProbe
~~~

Đầu ra:

~~~text
Manager is null: true
setSecurityManager: unsupported
~~~

**Chỉ mục đích kiểm chứng:** `@SuppressWarnings("removal")` dùng để giữ ví dụ test gọn, không phải cách che cảnh báo từ các API legacy trong hệ thống. Code mới **không nên gọi** hai phương thức `getSecurityManager`/`setSecurityManager`.

## 10. Những API phụ trợ đã thay đổi hành vi

Một số class vẫn có thể import được nhưng **ngữ nghĩa cũ không còn**:

| API | Hành vi còn áp dụng trên JDK 24–27 |
|---|---|
| `AccessController.doPrivileged` và `doPrivilegedWithCombiner` | Thực thi action như khi trước đây không có Security Manager |
| `AccessController.getContext` | Trả context không cấp permissions theo policy cũ |
| `AccessController.checkPermission` | Ném `AccessControlException` |
| `AccessControlContext.checkPermission` | Ném `SecurityException` |
| `java.security.Policy.getPolicy` | Policy không cấp permissions; `implies` trả `false` |
| `java.security.Policy.setPolicy` | Ném `UnsupportedOperationException` |
| `java.security.Permission.checkGuard` | Ném `SecurityException` |
| `java.lang.Thread.checkAccess` | Không còn kiểm tra permission; no-op |
| `java.lang.ThreadGroup.checkAccess` | No-op |
| `java.util.logging.LogManager.checkAccess` | No-op |
| `javax.security.auth.Subject.getSubject(AccessControlContext)` | Ném `UnsupportedOperationException` |
| `Subject.doAs/doAsPrivileged` | Vẫn có thể bind Subject trong scope, nhưng **không cấp quyền Security Manager** |

**Không suy luận rằng mọi `SecurityException` sẽ biến mất:** Code ứng dụng vẫn có thể chủ động ném `SecurityException` khi một quyền nghiệp vụ không hợp lệ; TLS, OS permissions, JSSE/certificate validation và kiểm tra tính hợp lệ độc lập vẫn có thể từ chối thao tác.

## 11. Policy files và security properties không còn hiệu lực như trước

Ví dụ lịch sử:

~~~shell
java -Djava.security.manager \
     -Djava.security.policy=app.policy \
     -jar app.jar
~~~

Trên JDK 24+, cờ `-Djava.security.manager` **làm JVM dừng ngay**. Bỏ cờ manager mà giữ `-Djava.security.policy` cũng **không phục hồi policy sandbox**. Tệp hệ thống `$JAVA_HOME/conf/security/java.policy` đã bị loại bỏ.

Những thiết lập liên quan đến Security Manager không còn được hỗ trợ theo Oracle:

| Loại | Tên |
|---|---|
| System property | `java.security.policy` |
| System property | `jdk.security.filePermCompat` |
| System property | `sun.security.policy.utf8`, `sun.security.policy.numcaches` |
| System property | `sun.net.maxDatagramSockets` |
| Security property | `policy.provider`, `policy.url.n` |
| Security property | `policy.ignoreIdentityScope` |
| Security property | `package.access`, `package.definition` |
| Debug option | `java.security.debug=access` và `policy` |

**Không xóa toàn bộ file cấu hình `java.security` của JDK**: còn rất nhiều thiết lập bảo mật hợp lệ cho provider, TLS, chứng chỉ, các thuật toán v.v. Chỉ dọn đúng những thành phần thuộc Security Manager cũ.

## 12. RMI: phân biệt remote code downloading với RMI nói chung

Một số hệ thống RMI cũ cho phép tải **class từ codebase từ xa** và dựa vào Security Manager để hạn chế quyền của code tải về. Từ JDK 24, cơ chế **RMI Remote Code Downloading** mặc định bị loại bỏ.

- **Không có nghĩa toàn bộ Java RMI bị xóa**.
- Những ứng dụng chỉ sử dụng RMI với class đã được phân phối sẵn có thể không bị ảnh hưởng bởi thay đổi này.
- Nếu ứng dụng từng tải bytecode từ RMI codebase, phải thiết kế lại cơ chế phân phối class hoặc cấu hình **RMIClassLoader SPI** theo giải pháp được kiểm soát.
- Việc tự triển khai SPI tải code từ nguồn không tin cậy có thể tạo rủi ro lớn; ưu tiên đóng gói sẵn artifacts đã xác minh hoặc cô lập code bên ngoài bằng tiến trình riêng.

**Không thể khôi phục RMI remote class downloading cũ chỉ bằng `-Djava.security.manager=allow`**: lệnh đó đã khiến JVM dừng trước startup.

## 13. Di chuyển JAAS sang Subject.current và Subject.callAs

`javax.security.auth.Subject` vẫn là một cấu trúc hữu ích để giữ **principals/credentials**, dù Security Manager đã disabled. Oracle khuyến nghị sử dụng **`Subject.current()`** và **`Subject.callAs(subject, action)`** thay cho các lời gọi legacy phụ thuộc `AccessControlContext`.

Tạo **`SubjectContextDemo.java`**:

~~~java
import java.security.Principal;
import javax.security.auth.Subject;

public class SubjectContextDemo {
    public static void main(String[] args) {
        Subject subject = new Subject();
        Principal principal = () -> "alice";
        subject.getPrincipals().add(principal);
        subject.setReadOnly();

        System.out.println("Before: " + Subject.current());

        String name = Subject.callAs(subject, () -> {
            Subject current = Subject.current();
            if (current == null) {
                throw new IllegalStateException("Missing Subject");
            }
            return current.getPrincipals()
                    .iterator().next().getName();
        });

        System.out.println("Inside: " + name);
        System.out.println("After: " + Subject.current());
    }
}
~~~

Chạy JDK 24+:

~~~shell
javac SubjectContextDemo.java
java SubjectContextDemo
~~~

Kết quả:

~~~text
Before: null
Inside: alice
After: null
~~~

Ý nghĩa:

1. `Subject.callAs` gắn Subject vào **khoảng thực thi** của callback.
2. `Subject.current()` đọc Subject trong scope đó.
3. Sau callback, binding trước đó được khôi phục.
4. Không có Security Manager nào được cài; **subject binding không tự thực hiện authorization**.

### Các lời gọi cần loại bỏ

| Cách dùng legacy | Hướng chuyển đổi |
|---|---|
| `Subject.getSubject(AccessController.getContext())` | `Subject.current()` |
| `Subject.doAs(subject, PrivilegedAction)` | `Subject.callAs(subject, Callable)`, lưu ý loại ngoại lệ |
| `Subject.doAsPrivileged(..., AccessControlContext)` | Không có phép thay thế 1:1 cho quyền SM; thiết kế lại nếu cần enforcement |
| `AccessController.doPrivileged` để “nâng quyền” | Bỏ giả định elevated permissions, dùng authorization/OS policy phù hợp |

**Cảnh báo:** Một `Subject` tự tạo bởi plugin không tin cậy **không phải danh tính đã xác thực**. Việc kiểm tra user/role phải dựa vào cơ chế authentication và trust boundary của ứng dụng.

## 14. Không có API thay thế sandbox Security Manager 1:1

Oracle không cung cấp một class Java mới để thay thế hoàn toàn Security Manager. Giải pháp phù hợp phải dựa trên **mục tiêu bảo vệ cụ thể**.

| Cần ngăn điều gì? | Giải pháp khả thi | Ghi chú |
|---|---|---|
| Plugin không tin cậy đọc file ngoài phạm vi | **Process riêng** chạy với OS account ít quyền; directory mounts/ACL | Không để plugin cùng process nắm quyền rộng |
| Code truy cập Internet ngoài ý muốn | Firewall, network namespaces, Kubernetes NetworkPolicy khi CNI hỗ trợ | Kiểm tra thực sự chặn egress |
| Code chạy syscall không được phép | Linux **seccomp**, sandbox OS hoặc VM | Triển khai chính sách theo OS và kiểm thử |
| Một plugin dừng JVM bằng `System.exit` | **Process isolation**; instrumentation/agent chỉ là kiểm soát API hạn chế | Agent không phải sandbox tin cậy cho code tùy ý có native access |
| User sửa tài liệu không thuộc sở hữu | Authentication + authorization ở service/DB | Kiểm tra tenant/ownership và log audit |
| Truyền danh tính qua nhiều phương thức | `Subject.callAs/current`, context tường minh hoặc Scoped Values phù hợp JDK | Context không tự enforce quyền |
| Chạy chương trình do bên ngoài cung cấp | Container/VM, sandbox OS, resource/time/network limits | Tách process và kiểm soát credentials/volumes |

### Ví dụ authorization nghiệp vụ

Tạo **`DocumentAuthorizationDemo.java`**:

~~~java
import java.util.Set;

public class DocumentAuthorizationDemo {
    record UserContext(String userId, Set<String> roles) {}

    static void requireRole(UserContext user, String role) {
        if (user == null || !user.roles().contains(role)) {
            throw new SecurityException("Forbidden");
        }
    }

    static void deleteDocument(UserContext user, String documentId) {
        requireRole(user, "document-admin");
        System.out.println("Authorized delete: " + documentId);
        // Sản phẩm thực cần kiểm tra tenant/ownership ở tầng dữ liệu.
    }

    public static void main(String[] args) {
        UserContext viewer = new UserContext("u-1", Set.of("viewer"));
        UserContext admin = new UserContext(
                "u-2", Set.of("viewer", "document-admin"));

        try {
            deleteDocument(viewer, "doc-7");
        } catch (SecurityException ex) {
            System.out.println("Viewer denied");
        }

        deleteDocument(admin, "doc-7");
    }
}
~~~

Chạy:

~~~shell
javac DocumentAuthorizationDemo.java
java DocumentAuthorizationDemo
~~~

Kết quả:

~~~text
Viewer denied
Authorized delete: doc-7
~~~

**Đây không phải sandbox cho plugin.** `UserContext` phải được tạo từ dữ liệu xác thực ở backend, không nhận role từ JSON hoặc token chưa kiểm chứng của client. Khi triển khai thật cần thêm owner/tenant checks, policy rules, audit và transactions.

## 15. Quy trình migration và kiểm thử CI/CD

~~~mermaid
flowchart TD
    A["Nâng JDK 24+<br/>ứng dụng không khởi động"] --> B{"VM initialization error<br/>trước MAIN_REACHED?"}
    B -->|"Có"| C["Tìm -Djava.security.manager<br/>trong startup/env"]
    C --> D["Xóa flag kích hoạt<br/>hoặc =disallow tạm"]
    B -->|"Không"| E{"Có UnsupportedOperationException<br/>setSecurityManager?"}
    E -->|"Có"| F["Nâng dependency / refactor<br/>bỏ cài manager ở runtime"]
    E -->|"Không"| G["Phân tích lỗi khác"]
    D --> H["Unit + integration + authz tests"]
    F --> H
    H --> I["Kiểm thử OS/container isolation<br/>và readiness"]
~~~

### Bước 1 — Kiểm kê

Ghi rõ `java --version`, vendor/build, image/OS/architecture, Java processes, startup flags, `JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS`, dependencies và các phương thức Security Manager đang được gọi.

### Bước 2 — Static analysis và search

~~~shell
jdeprscan --for-removal app.jar
~~~

Tìm trong mã/config các chuỗi:

~~~text
java.security.manager
java.security.policy
setSecurityManager
getSecurityManager
java.lang.SecurityManager
AccessController
AccessControlContext
Policy.setPolicy
Subject.getSubject
Subject.doAs
RMISecurityManager
~~~

**Giới hạn công cụ:** `jdeprscan` giúp tìm API deprecated mà bytecode tham chiếu. `jdeps --jdk-internals` chỉ tập trung vào internal JDK APIs, nên **không đủ** để tìm toàn bộ `java.lang.SecurityManager` vì đây là API public nhưng deprecated. Reflection, dynamically loaded code, nested JARs và generated classes cần kiểm thử thêm.

### Bước 3 — Smoke test các launcher

| Ca kiểm tra | Kỳ vọng |
|---|---|
| Không có `java.security.manager` | Có `MAIN_REACHED`, ứng dụng hoạt động |
| `-Djava.security.manager=disallow` | Có `MAIN_REACHED`, không có Security Manager |
| `-Djava.security.manager` | **Không** có `MAIN_REACHED`, VM error |
| `-Djava.security.manager=allow` | VM error, exit nonzero |
| `-Djava.security.manager=default` | VM error, exit nonzero |
| `-Djava.security.manager=com.example.CustomManager` | VM error, exit nonzero |
| `System.setSecurityManager(null)` trong test legacy | Ném `UnsupportedOperationException` |
| `Subject.callAs/current` | Đọc đúng context trong scope; khôi phục sau scope |
| Authorization nghiệp vụ | User không có quyền bị từ chối bằng kiểm tra của ứng dụng |
| Process/plugin không tin cậy | Quyền OS/container/network giới hạn đúng threat model |

Đừng chỉ kiểm tra một launcher; **test runner, build tool và worker JVM fork** có thể có JVM flags riêng. Với container, cần thử trên **đúng runtime image sẽ triển khai**.

### Bước 4 — Kiểm tra lại biện pháp bảo mật

Từ JDK 24, policy của Security Manager không còn enforce quyền nữa, nên việc **xóa startup flag và làm app chạy** là chưa đủ. Kiểm tra ranh giới dữ liệu, vai trò, quyền thư mục, credentials, egress network và quyền OS/service account, nhất là với hệ thống từng tải plugin hoặc code từ ngoài.

### Bước 5 — Triển khai

Chạy regression tests, integration/security tests, canary rollout và theo dõi stderr/health metrics. Nếu thất bại, rollback sang JDK/container image **còn được hỗ trợ và đã kiểm thử**; không khuyến nghị quay lại JDK quá cũ chỉ để tiếp tục dùng Security Manager.

## 16. Những hiểu nhầm cần tránh

| Nhận định sai | Thực tế |
|---|---|
| “JDK 24 chỉ cảnh báo khi bật Security Manager.” | **Sai:** JVM dừng trước main khi startup option cố bật/cho phép manager. |
| “`allow` phải được chấp nhận vì nó chưa cài manager.” | **Sai:** Cho phép cài cũng bị chặn. |
| “`disallow` cũng làm startup fail.” | **Sai:** `disallow` vẫn hợp lệ nhưng thừa. |
| “`false` là cách tắt đúng.” | **Sai:** Không phải special token; bỏ property hoặc `disallow`. |
| “`-Djava.security.manager=""` tương đương không truyền property.” | **Sai:** Giá trị rỗng nhằm bật manager mặc định nên bị từ chối. |
| “Có thể catch lỗi startup trong main.” | **Sai:** Main chưa chạy. |
| “Đặt `-D` sau `-jar app.jar` cũng là JVM option.” | **Sai:** Phần đó thường là application argument. |
| “`System.setSecurityManager(null)` sẽ thành công.” | **Sai:** JDK 24+ luôn ném `UnsupportedOperationException`. |
| “SecurityManager API đã bị xóa khỏi JDK 24.” | **Sai:** Vô hiệu hóa vĩnh viễn; API tồn tại và deprecated for removal đến JDK 27. |
| “`java.security.policy` sẽ bật lại sandbox.” | **Sai:** Policy Security Manager không còn hỗ trợ. |
| “`AccessController.doPrivileged` vẫn cấp quyền đặc biệt.” | **Sai:** Không còn cơ chế permissions tương ứng. |
| “`Subject.current()` là chính sách authorization.” | **Sai:** Nó chỉ đọc Subject đang bind, không tự enforce OS/business permission. |
| “Tắt manager nghĩa là TLS/crypto bị vô hiệu hóa.” | **Sai:** Các cơ chế bảo mật khác vẫn hoạt động. |
| “RMI bị xóa hoàn toàn.” | **Sai:** Remote **code downloading** là tính năng bị loại. |
| “Thêm `--enable-preview` hoặc `--add-opens` sẽ bật manager lại.” | **Sai:** Không có cách bật lại Security Manager trên JDK 24+. |

## 17. Bài tập thực hành

1. **Bảng startup:** Với `allow`, `disallow`, `default`, giá trị rỗng, class name và không có property, dự đoán code có vào `main()` không và kiểm chứng bằng `SecurityManagerStartupProbe`.
2. **Bẫy false:** Tại sao `-Djava.security.manager=false` không phải cách tắt hợp lệ?
3. **Exit status:** Trên Bash/PowerShell, ghi lại exit code của lệnh `allow` và `disallow`; nêu vì sao phải kiểm tra stderr.
4. **Vị trí -D:** So sánh property trước và sau `-jar app.jar`. Khi nào `-D...` chỉ là app argument?
5. **Biến môi trường:** Không có property trong lệnh mà VM vẫn lỗi. Xây checklist kiểm tra `JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS` và wrapper.
6. **Runtime:** Chạy `SecurityManagerRuntimeProbe`, giải thích vì sao `setSecurityManager(null)` vẫn ném UOE.
7. **Policy:** Một ứng dụng có `app.policy` hạn chế plugin đọc file. Nếu chỉ xóa `-Djava.security.manager`, ranh giới bảo mật sẽ còn không? Cần thay gì?
8. **Subject:** Dùng `Subject.callAs/current` truyền principal, sau đó giải thích vì sao principal không tự cấp quyền database.
9. **Authorization:** Chạy `DocumentAuthorizationDemo`, bổ sung điều kiện tenant/ownership và test trường hợp user không hợp lệ.
10. **Process sandbox:** Thiết kế cách chạy plugin không tin cậy chỉ được đọc thư mục `/sandbox/input` và không có egress network.
11. **RMI:** Nêu khác nhau giữa RMI thông thường và RMI remote code downloading, giải thích JEP 486 tác động phần nào.
12. **Migration:** Lập kế hoạch xử lý cả startup flags, dependencies, policy files và regression tests cho một service Java 21 chuyển lên Java 25/27.

**Tiêu chí hoàn thành:** Có thể giải thích chính xác **JDK 24–27 cấm mọi giá trị `-Djava.security.manager` nhằm bật/cho phép manager**, xác minh `disallow` là ngoại lệ hợp lệ, phân biệt lỗi trước main và runtime, và đề xuất cơ chế authorization/isolation còn áp dụng ngày nay.

## 18. Tài liệu tham khảo chính thức

1. OpenJDK, [JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — lý do và hành vi mới từ JDK 24.
2. OpenJDK, [JEP 411: Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411) — mốc deprecation từ JDK 17.
3. Oracle, [The Security Manager Is Permanently Disabled — JDK 24](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html) — lỗi startup, API thay đổi, migration, properties và RMI.
4. Oracle, [The Security Manager Is Permanently Disabled — JDK 27](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html) — xác minh hành vi vẫn còn hiệu lực trên JDK hiện hành.
5. Oracle, [Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — JEP 486 và những thay đổi không tương thích.
6. Oracle, [`System` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/System.html) — `getSecurityManager()` luôn null và `setSecurityManager` luôn UOE.
7. Oracle, [`SecurityManager` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/SecurityManager.html) — class đã deprecated for removal.
8. Oracle, [Migrating Subject APIs — JDK 24](https://docs.oracle.com/en/java/javase/24/security/migrating-deprecated-removal-subject-getsubject-and-subject-doas-methods-subject-current-and-subje.html) — thay `Subject.getSubject/doAs` bằng `Subject.current/callAs`.
9. Oracle, [`Subject` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/security/auth/Subject.html) — ngữ nghĩa binding Subject.
10. Oracle, [Migrating from JDK 8 to Later JDK Releases — JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html) — lộ trình loại phụ thuộc vào Security Manager.
11. Oracle, [`jdeprscan` — JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeprscan.html) — tìm API đã deprecated.
12. Oracle, [Java Security Developer's Guide — JDK 24](https://docs.oracle.com/en/java/javase/24/security/security-developer-guide.html) — nền tảng bảo mật và các cơ chế còn được hỗ trợ.

> **Ghi nhớ:** **JDK 24–27 đã vô hiệu hóa Security Manager vĩnh viễn.** `-Djava.security.manager=allow/default/empty/class` làm **JVM dừng khi khởi tạo**, trước `main()`. `-Djava.security.manager=disallow` vẫn chạy nhưng không cung cấp thêm bảo vệ. Không có policy flag, preview mode hay Java API nào phục hồi Security Manager; cần **bỏ cấu hình lỗi thời**, kiểm thử mọi JVM process và sử dụng authorization ở ứng dụng cùng isolation OS/container phù hợp.
