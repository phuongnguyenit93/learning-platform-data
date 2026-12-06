# Giới hạn của kiểm tra bytecode và class loader trong bảo vệ tiến trình

Java có verifier để kiểm tra bytecode trước khi thực thi và có class loader để kiểm soát cách class được tìm, nạp và định danh. Hai cơ chế này là nền tảng quan trọng của JVM, nhưng chúng không tạo ra một sandbox an toàn cho code không tin cậy. Verifier kiểm tra tính hợp lệ và an toàn kiểu của bytecode theo quy tắc JVM; class loader quản lý namespace và ranh giới nạp class. Chúng không tự giới hạn quyền đọc file, mở socket, tạo thread, tiêu thụ CPU/heap, gọi native code hoặc truy cập tài nguyên dùng chung của process.

Nếu một plugin độc hại chạy trong cùng JVM với ứng dụng host, nó thường chạy dưới cùng OS identity và chia sẻ phần lớn tài nguyên process. Một class loader riêng không biến plugin thành process riêng. JPMS module, package sealing, chữ ký JAR và kiểm tra bytecode cũng không thay thế authorization hoặc OS isolation.

Bài học này phân biệt chính xác vai trò của verifier, class loader và module system; chỉ ra các đường vượt khỏi kỳ vọng sandbox; rồi thiết kế boundary phù hợp cho plugin không tin cậy bằng process isolation, container/OS controls hoặc VM/microVM, kết hợp một broker API có quyền tối thiểu.

## 1. Threat model: đang bảo vệ điều gì?

Trước khi chọn cơ chế, hãy xác định code nào được tin cậy và tài nguyên nào cần bảo vệ.

Ví dụ một nền tảng cho phép khách hàng cài plugin Java để biến đổi dữ liệu. Plugin có thể do bên thứ ba phát triển, có bug hoặc cố ý gây hại. Các tài sản cần bảo vệ gồm:

- Secret, credential, token và dữ liệu của tenant khác.
- File cấu hình, dữ liệu ứng dụng và filesystem của host.
- Kết nối mạng nội bộ, database, metadata service và control plane.
- CPU, heap, native memory, thread, file descriptor và disk quota.
- Tính sẵn sàng của JVM host và các request không liên quan.
- Tính toàn vẹn của classpath, module graph và runtime configuration.

Hãy phân biệt ba nhóm code:

| Loại code | Mức tin cậy | Cách xử lý điển hình |
|---|---|---|
| Code nội bộ đã review và phát hành cùng ứng dụng | Cao hơn, vẫn có bug | Chạy trong JVM chính, áp dụng least privilege ở ứng dụng và OS. |
| Plugin từ đối tác đã thẩm định nhưng có lifecycle riêng | Trung bình | Tùy yêu cầu có thể dùng process riêng, quyền OS riêng và API hẹp. |
| Code do người dùng/tenant tải lên hoặc có thể đối kháng | Thấp | Không coi class loader/module là sandbox; chạy trong boundary process/OS/VM độc lập. |

Threat model cần giả định plugin có thể cố ý gọi mọi API mà runtime cho phép, tạo vòng lặp vô hạn, cấp phát vô hạn, tạo nhiều thread, truy cập file/network trong phạm vi quyền process, gây deadlock hoặc làm JVM host crash nếu dùng native code. Nếu plugin được coi là đối kháng, thiết kế phải giới hạn tác động ngay cả khi plugin bỏ qua mọi quy ước của host.

## 2. Bytecode verifier thực sự bảo đảm điều gì?

### 2.1 Vị trí của verification trong vòng đời class

Class file chứa bytecode, constant pool, method descriptors, field metadata, attributes và các cấu trúc khác. Khi class được nạp, JVM thực hiện loading, linking và initialization. Linking bao gồm verification, preparation và resolution theo quy định của JVM; thứ tự chi tiết của một số hoạt động có thể được thực hiện lazy.

Verifier kiểm tra class file và bytecode có tuân thủ các quy tắc định dạng, kiểu và luồng điều khiển để JVM có thể thực thi an toàn theo mô hình máy ảo hay không. Việc kiểm tra dựa trên class file format, type system và stack map frames khi áp dụng.

Các nhóm kiểm tra gồm:

- Cấu trúc class file, constant pool và descriptor hợp lệ.
- Kiểu giá trị trên operand stack và trong local variables phù hợp với lệnh bytecode.
- Mỗi nhánh điều khiển đi tới trạng thái stack/local hợp lệ.
- Kiểu object/reference được dùng nhất quán với phép gọi, field access và cast.
- Quy tắc với object chưa khởi tạo, constructor và lời gọi `<init>`.
- Stack map frames và các ràng buộc verification type theo class file version.
- Một số ràng buộc truy cập/linking và loader constraints được JVM kiểm tra ở giai đoạn liên quan.

Ví dụ, verifier ngăn bytecode dùng một integer như reference object tùy tiện, hoặc nhảy tới vị trí lệnh với operand stack có hình dạng không tương thích. Điều này bảo vệ tính toàn vẹn của type-safe execution và giúp JVM không phải xử lý các trạng thái bytecode tùy ý như một máy native không kiểm tra.

### 2.2 Verifier không chứng minh chương trình an toàn về mặt nghiệp vụ

Một chương trình có bytecode hoàn toàn hợp lệ vẫn có thể:

- Đọc file mà process có quyền đọc.
- Gửi request tới host hoặc network mà process được phép kết nối.
- Gọi API xóa dữ liệu hoặc thay đổi cấu hình nếu code có reference/API phù hợp.
- Tạo vòng lặp vô hạn hoặc thuật toán có độ phức tạp rất lớn.
- Cấp phát object cho tới khi heap cạn.
- Tạo nhiều thread hoặc giữ lock làm các phần khác bị treo.
- Ghi log vô hạn hoặc làm đầy filesystem mà process có quyền ghi.
- Gọi thư viện native/JNI nếu thư viện và quyền truy cập có sẵn.
- Kích hoạt bug trong thư viện host hoặc JVM.

Verifier kiểm tra bytecode tuân thủ hợp đồng máy ảo; nó không phân tích xem thuật toán có kết thúc, có dùng đúng dữ liệu tenant, có tuân thủ quota hay có được phép truy cập một file cụ thể hay không.

### 2.3 Ví dụ: bytecode hợp lệ nhưng gây cạn heap

Đoạn code sau biên dịch thành bytecode hợp lệ:

```java
import java.util.ArrayList;
import java.util.List;

public final class MemoryExhaustion {
    public static void main(String[] args) {
        List<byte[]> retained = new ArrayList<>();
        while (true) {
            retained.add(new byte[1024 * 1024]);
        }
    }
}
```

Verifier không từ chối chương trình này. Mỗi lệnh allocation và collection operation đều hợp lệ; hành vi giữ dữ liệu vô hạn mới là vấn đề. Khi chạy, process có thể gặp `OutOfMemoryError` hoặc bị OS/container OOM killer kết thúc tùy memory limits.

### 2.4 Ví dụ: bytecode hợp lệ nhưng truy cập file

```java
import java.nio.file.Files;
import java.nio.file.Path;

public final class ReadHostFile {
    public static void main(String[] args) throws Exception {
        byte[] data = Files.readAllBytes(Path.of("/etc/hostname"));
        System.out.println(new String(data));
    }
}
```

Verifier không biết `/etc/hostname` là tài nguyên mà plugin có được phép đọc hay không. Quyết định cuối cùng phụ thuộc OS identity, filesystem permissions, mount namespace, sandbox policy và API mà host cung cấp. Nếu plugin chạy cùng user với host, nó thường thừa hưởng quyền đọc mà host có.

### 2.5 `-Xverify:all` không phải sandbox

Trong HotSpot, `-Xverify:all` có thể yêu cầu verifier kiểm tra mọi class thay vì chỉ phạm vi mặc định của runtime. Đây là tùy chọn hỗ trợ xác minh bytecode và chẩn đoán class file; nó không thêm policy authorization, quota hay process isolation.

Không dùng `-Xverify:all` như biện pháp bảo vệ plugin độc hại. Một chương trình có bytecode hợp lệ nhưng lạm dụng API vẫn qua verification và chạy với quyền của process.

## 3. Class loader: namespace và identity, không phải security boundary

### 3.1 Class identity gắn với defining loader

Trong JVM, runtime identity của một class không chỉ là binary name. Có thể hiểu class được xác định bởi cặp:

```text
(binary class name, defining class loader)
```

Hai class cùng tên `com.example.Plugin` nhưng được định nghĩa bởi hai class loader khác nhau là hai runtime type khác nhau. Điều này hữu ích cho application server, plugin framework, hot reload và các ứng dụng cần nhiều phiên bản thư viện.

Class loader cũng tham gia vào việc xác định runtime package. Package có cùng tên nhưng do loader khác nhau định nghĩa không tự động là cùng runtime package cho mọi quy tắc truy cập package-private. Đây là quy tắc namespace/access của JVM, không phải quyền truy cập file hoặc network.

### 3.2 Parent delegation

Class loader thông thường hỏi parent trước khi tự tìm class. Mô hình parent delegation giúp class nền tảng và API dùng chung được nạp nhất quán. Custom loader có thể thay đổi thứ tự hoặc dùng child-first cho một số class, nhưng điều đó chỉ ảnh hưởng class resolution và identity.

Sơ đồ khái niệm:

```mermaid
flowchart TD
    A[Application / System ClassLoader] --> B[Plugin ClassLoader A]
    A --> C[Plugin ClassLoader B]
    A --> D[Shared host API]
    B --> E[Plugin A classes]
    C --> F[Plugin B classes]
    B --> D
    C --> D
```

Mỗi plugin có thể có class namespace riêng, nhưng tất cả vẫn ở trong cùng OS process và thường chia sẻ heap, GC, process credentials, file descriptors, address space và nhiều runtime services.

### 3.3 Class loader không giới hạn quyền của code

Custom class loader có thể kiểm soát class nào được tìm hoặc định nghĩa. Nó không tự động chặn code được nạp khỏi:

- Gọi `Files`, `Socket`, `ProcessBuilder` hoặc API hệ thống khác.
- Đọc system properties hoặc environment variables mà process có thể truy cập.
- Tạo thread, executor, timer hoặc shutdown hook.
- Dùng shared static service/API từ parent loader.
- Gây áp lực lên heap, metaspace, CPU, native memory hoặc GC.
- Gọi JNI/native library nếu có đường truy cập.
- Gọi `System.exit`/`Runtime.halt` và ảnh hưởng toàn process, trừ khi host có cơ chế khác kiểm soát được hành vi đó.

Class loader không có bộ đếm CPU, heap quota, thread quota, file quota hay network policy độc lập. Nếu plugin chạy vòng lặp vô hạn, thread host vẫn có thể bị ảnh hưởng bởi CPU starvation; nếu plugin cấp phát vô hạn, heap chung vẫn có thể cạn.

### 3.4 `URLClassLoader.close()` không kết thúc plugin

`URLClassLoader.close()` đóng các resource như JAR/file handles mà loader mở. Nó không dừng thread do plugin tạo, không xóa reference tới instance/class, không gỡ listener và không unload class ngay lập tức.

Để class loader có thể được thu hồi, mọi strong reference tới loader, class do loader định nghĩa và object giữ loader phải biến mất. Ngay cả khi loader trở nên unreachable, class unloading còn phụ thuộc GC và runtime behavior. Điều này là lifecycle/memory management, không phải containment.

### 3.5 Ví dụ custom loader không tạo sandbox

```java
import java.net.URL;
import java.net.URLClassLoader;

public final class PluginLoaderDemo {
    public static void main(String[] args) throws Exception {
        URL pluginJar = new URL("file:/opt/app/plugins/plugin.jar");
        try (URLClassLoader loader = new URLClassLoader(
                new URL[]{pluginJar}, ClassLoader.getSystemClassLoader())) {
            Class<?> plugin = loader.loadClass("com.example.PluginEntry");
            Object instance = plugin.getDeclaredConstructor().newInstance();
            plugin.getMethod("run").invoke(instance);
        }
    }
}
```

Loader giúp host nạp class từ JAR plugin. Nếu `PluginEntry.run()` gọi `Files.readString`, mở socket hoặc tạo thread, các lệnh đó vẫn chạy trong process host và chịu quyền của process. `try-with-resources` đóng loader sau block, nhưng không thể thu hồi tác động đã xảy ra.

## 4. Những cơ chế khác cũng không tự tạo sandbox

### 4.1 JPMS: encapsulation và readability

Java Platform Module System (JPMS) giúp module khai báo dependencies, exported packages, opened packages và service usage. Strong encapsulation có thể ngăn code module khác truy cập một số package/member nội bộ theo quy tắc module.

JPMS hữu ích để:

- Giảm coupling và giới hạn API công khai.
- Tránh truy cập reflection vào package không được mở.
- Tách module graph và quản lý phiên bản/module layer.
- Kiểm soát package nào được export hoặc open.

Nhưng module vẫn chạy trong cùng process. Một module được phép gọi API công khai của JDK hoặc host vẫn có thể đọc file, tạo thread, gửi network request hoặc tiêu thụ heap trong phạm vi process. Module system không cung cấp OS user riêng, address space riêng, CPU quota hay memory cgroup riêng.

`--add-opens` mở thêm quyền truy cập reflection cho module được chỉ định; không nên thêm rộng rãi chỉ để làm plugin chạy. Tuy nhiên, ngay cả khi không có `--add-opens`, JPMS vẫn không biến module thành sandbox tổng quát.

### 4.2 Package sealing và JAR signing

Package sealing có thể ngăn package được mở rộng từ nhiều code source theo một số điều kiện class loading. JAR signing giúp xác minh nội dung được ký bởi một key cụ thể và phát hiện nội dung bị thay đổi sau khi ký.

Các cơ chế này trả lời câu hỏi về provenance, integrity hoặc namespace. Chúng không chứng minh code ký là an toàn và không giới hạn quyền runtime. Code độc hại có thể được ký bởi một publisher bị xâm nhập; code chưa ký vẫn có thể lành tính nhưng cần thẩm định. Chữ ký không thay thế authorization hoặc isolation.

### 4.3 Reflection, MethodHandles và native code

Reflection và MethodHandles là các cơ chế runtime hợp lệ, chịu các quy tắc access control của Java/JPMS. Nếu plugin có reference tới một API được phép, nó có thể dùng API đó. Nếu host mở package nội bộ hoặc đưa capability quá rộng, plugin có thể tận dụng.

JNI và native code có thể truy cập memory/native API ở mức thấp hơn Java type system. Một bug hoặc hành vi độc hại trong native library có thể gây crash hoặc corrupt process. Verifier không kiểm tra logic native code được gọi qua JNI.

Các API low-level như `Unsafe` hoặc Foreign Function & Memory API cũng cần được đánh giá theo JDK version, module access và quyền code. Không thiết kế sandbox dựa trên giả định rằng một danh sách API nguy hiểm hiện tại sẽ luôn bị chặn ở mọi runtime tương lai.

### 4.4 Security Manager và thay đổi theo dòng JDK

Security Manager từng cung cấp permission checks trong một số ứng dụng Java legacy, nhưng đã bị deprecate for removal theo JEP 411 trong JDK 17. JEP 486 vô hiệu hóa vĩnh viễn Security Manager từ JDK 24. Không xây dựng kiến trúc mới dựa trên việc bật lại Security Manager hoặc dựa vào nó như sandbox tương lai.

Các API legacy có thể vẫn tồn tại để tương thích, nhưng hành vi kiểm tra quyền không còn là một boundary đáng tin cậy trên JDK hiện đại. Cần kiểm tra migration guidance của đúng JDK và thay thế bằng process/OS isolation cùng API capability hẹp.

## 5. Shared process: các đường tác động chéo giữa plugin và host

Khi code không tin cậy chạy trong cùng JVM, nhiều tài nguyên là shared hoặc có thể tác động toàn process.

| Tài nguyên/đường truy cập | Rủi ro trong cùng process |
|---|---|
| Java heap | Plugin có thể giữ object hoặc cấp phát đủ nhiều để gây OOME cho host. |
| CPU | Vòng lặp vô hạn hoặc tác vụ tính toán nặng chiếm core và làm tăng latency. |
| Threads/executors | Thread explosion, deadlock, starvation hoặc giữ TCCL/class loader. |
| System properties/environment | Có thể lộ cấu hình hoặc ảnh hưởng hành vi thư viện dùng chung. |
| Filesystem | Code có thể đọc/ghi mọi file mà OS identity của process được phép. |
| Network | Code có thể kết nối các endpoint mà process được phép truy cập. |
| System streams/logging | Có thể spam log, giả mạo log line hoặc làm đầy disk/log pipeline. |
| Shutdown hooks/exit | Có thể làm process kết thúc hoặc trì hoãn shutdown. |
| Shared registries | Có thể thay đổi listener, MBean, driver, cache hoặc callback của host nếu API cho phép. |
| JNI/native libraries | Có thể crash hoặc làm hỏng state process. |

### 5.1 System-wide mutable state

Các trạng thái như default locale, timezone, system properties, security providers, logging configuration, default uncaught exception handler, system streams hoặc shutdown hooks có thể ảnh hưởng nhiều thành phần. Một plugin gọi API thay đổi global state có thể làm hành vi host đổi theo.

Không cấp cho plugin reference tới các service quản trị toàn cục. Nếu cần cấu hình, host nên truyền một object immutable chứa đúng dữ liệu plugin cần.

### 5.2 Thread context class loader

Thread context class loader (TCCL) được nhiều framework dùng để tìm resource/service provider. Plugin có thể đặt TCCL trên thread hiện tại hoặc tạo thread với TCCL trỏ tới loader của nó. Nếu thread sống lâu hơn plugin lifecycle, nó có thể giữ class loader cũ và gây class loader leak.

Trong cùng process, plugin còn có thể tạo thread không được host quản lý. Nếu host cần thực thi code plugin, nên dùng executor do host quản lý với giới hạn concurrency và lifecycle rõ ràng; nhưng executor chung vẫn không phải security sandbox nếu code đối kháng.

### 5.3 Shared heap và GC

GC quản lý heap chung. Một plugin tạo nhiều object sống lâu có thể tăng pause, tăng live set và làm host gặp OOM. Không có `ClassLoader` API nào đặt heap quota cho một loader. Theo dõi allocation và retained heap theo tenant có thể giúp quan sát, nhưng không ngăn plugin vượt quota nếu tất cả ở cùng process.

### 5.4 Process-wide termination

`System.exit` hoặc `Runtime.halt` có thể tác động toàn JVM process. Chặn bằng wrapper hoặc convention không đáng tin cậy với code đối kháng; các đường gọi có thể đi qua helper/library hoặc native API. Nếu cần bảo đảm plugin không thể kết thúc host, chạy plugin ở process riêng để host có thể tiếp tục khi worker bị terminate.

## 6. Vì sao các sandbox cùng JVM khó đáng tin cậy?

Một sandbox trong cùng process cần chặn mọi đường truy cập tới tài nguyên nhạy cảm, bao gồm API trực tiếp, reflection, method handles, shared object references, thread, native code, runtime internals và các API mới trong JDK tương lai. Danh sách denylist dễ thiếu và có thể thay đổi theo version.

Các vấn đề chính:

1. **API surface rộng:** JDK và dependency có hàng nghìn API, nhiều API có side effect tới OS.
2. **Shared authority:** mọi code chạy dưới cùng process identity và quyền OS của host.
3. **Shared failure domain:** OOME, deadlock, native crash hoặc process exit có thể làm host ngừng hoạt động.
4. **Reflection/encapsulation thay đổi:** module boundaries có thể giới hạn một số truy cập nhưng không phải policy tổng thể.
5. **Native escape:** JNI hoặc native library không bị bytecode verifier kiểm tra như Java bytecode.
6. **Future compatibility:** API mới có thể mở thêm capability; denylist cần cập nhật liên tục.
7. **Resource isolation thiếu:** class loader/module không đặt CPU, memory, thread, file descriptor hoặc network quotas.

Do đó, class loader isolation có giá trị cho namespace, dependency conflict và lifecycle. Không dùng nó như ranh giới chống code độc hại.

## 7. Kiến trúc khuyến nghị: plugin chạy trong process riêng

### 7.1 Host và worker

Host nhận request, xác thực caller, kiểm tra quota và gửi một message đã giới hạn tới worker process. Worker thực thi plugin với OS identity và resource budget riêng, sau đó trả kết quả qua IPC. Host kiểm tra schema và trạng thái trước khi sử dụng kết quả.

```mermaid
flowchart LR
    U[Caller / Tenant] --> H[Host JVM]
    H -->|Validate input + authorize| B[Broker API]
    B -->|Bounded IPC request| W[Plugin worker process]
    W --> P[Untrusted plugin]
    P --> W
    W -->|Bounded result / error| B
    B -->|Validate response| H
    W --- S[OS sandbox / cgroup / filesystem / network policy]
```

Host giữ secret và quyền truy cập dữ liệu. Worker chỉ nhận dữ liệu cần cho một nhiệm vụ và chỉ được phép gọi các thao tác broker đã định nghĩa.

### 7.2 Process boundary mang lại điều gì?

Process riêng tạo address space và process lifecycle riêng. Host có thể:

- Đặt OS user/group riêng cho worker.
- Giới hạn CPU, memory, PID/thread và file descriptors.
- Dùng filesystem namespace/mount allowlist và read-only root filesystem.
- Chặn network egress hoặc chỉ cho phép endpoint cụ thể.
- Đặt syscall policy bằng seccomp và mandatory access control như AppArmor/SELinux.
- Dừng/restart worker khi timeout, crash hoặc vượt quota.
- Thu log, exit status, core dump và metrics riêng.

Process boundary tốt hơn class loader vì OS có thể cưỡng chế quyền truy cập. Tuy nhiên, hai process chạy cùng user với quyền rộng và cùng filesystem/network access vẫn có thể ảnh hưởng nhau. Phải cấu hình OS policy rõ ràng.

### 7.3 Container và giới hạn của container

Container cung cấp isolation qua namespaces, cgroups, capabilities, mounts và runtime policy. Container thường vẫn chia sẻ kernel với host. Một cấu hình sai — privileged container, hostPath mount rộng, Docker socket, host network, capability thừa hoặc chạy root — có thể làm boundary yếu đi đáng kể.

Với plugin không tin cậy:

- Chạy non-root với UID/GID riêng.
- Bỏ Linux capabilities không cần thiết.
- Dùng read-only root filesystem và mount dữ liệu tối thiểu.
- Không mount host socket, container runtime socket hoặc secret không cần thiết.
- Áp CPU, memory, PID và ephemeral-storage limits.
- Dùng seccomp/AppArmor/SELinux policy phù hợp.
- Network deny-by-default, chỉ mở egress cần thiết.
- Cập nhật kernel/container runtime và theo dõi vulnerability.

Container là lớp cô lập hữu ích, nhưng không phải VM riêng. Nếu code có mức đối kháng cao hoặc tác động tiềm tàng lớn, đánh giá VM/microVM và sandbox runtime chuyên dụng.

### 7.4 VM hoặc microVM

VM/microVM tạo boundary ở mức hypervisor và kernel guest riêng, giảm việc chia sẻ kernel trực tiếp giữa workload không tin cậy và host. Nó có chi phí startup, memory và vận hành cao hơn process/container, nhưng phù hợp với code đối kháng hoặc yêu cầu isolation mạnh hơn.

VM cũng không tự động an toàn tuyệt đối: cần cập nhật hypervisor/guest, giới hạn device/emulation, cấu hình network/storage, quản lý image và giảm attack surface. Chọn mức isolation theo threat model và tác động có thể chấp nhận.

## 8. Broker API và capability-based design

### 8.1 Không truyền quyền host quá rộng

Nếu plugin cần đọc một tài liệu, host nên truyền nội dung đã xác thực hoặc cung cấp API `readDocument(documentId)` với authorization theo tenant. Không truyền `Path` tùy ý hoặc quyền truy cập filesystem toàn bộ.

Nếu plugin cần gửi thông báo, broker nên expose `sendNotification(destination, payload)` với allowlist, quota và audit. Không cung cấp raw socket hoặc credential dùng chung.

### 8.2 Thiết kế API hẹp

Một broker API tốt có các đặc điểm:

- Mỗi operation thể hiện một capability cụ thể.
- Authorization được thực hiện ở host cho từng request.
- Input/output có schema, size limit và version.
- Không nhận command shell, SQL tùy ý hoặc path tuyệt đối nếu không cần.
- Có timeout, cancellation, concurrency limit và rate limit.
- Gắn identity tenant/request và audit event.
- Không gửi secret dài hạn cho worker nếu có thể proxy thao tác qua host.

### 8.3 Ví dụ IPC với ProcessBuilder

Ví dụ host khởi chạy worker với executable và arguments cố định:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;

public final class WorkerLauncher {
    public Process startWorker(Path workerExecutable, Path workDirectory)
            throws IOException {
        return new ProcessBuilder(List.of(
                workerExecutable.toString(),
                "--protocol", "stdio-v1"))
                .directory(workDirectory.toFile())
                .redirectError(ProcessBuilder.Redirect.INHERIT)
                .start();
    }
}
```

Đoạn code minh họa cách tránh ghép command thành một chuỗi shell. Nó chưa phải sandbox hoàn chỉnh: worker vẫn chạy với OS identity và quyền của host nếu chưa cấu hình user, namespace, cgroup, seccomp, filesystem và network policy ở bên ngoài. Không đưa user input trực tiếp vào executable path/arguments.

### 8.4 Giao thức IPC có giới hạn

Ví dụ message JSON:

```json
{
  "protocolVersion": 1,
  "requestId": "req-123",
  "operation": "transform",
  "tenantContext": "tenant-opaque-id",
  "payload": {
    "document": "..."
  }
}
```

Giao thức thật cần xác thực worker identity, giới hạn frame/message size, giới hạn số request đồng thời, timeout, backpressure, schema validation và xử lý malformed input. Nếu dùng stdio, phải tách stdout protocol khỏi stderr diagnostics để log không phá framing. Nếu dùng socket, giới hạn quyền socket và xác thực peer.

### 8.5 Timeout và hủy worker

Timeout ở host phải dẫn tới cancellation thực sự. Nếu worker không phản hồi, host có thể kết thúc process theo policy và khởi tạo worker mới. Không chỉ ngừng chờ Future trong host rồi để worker tiếp tục tiêu thụ CPU/memory.

Thiết kế shutdown có grace period ngắn cho cleanup, sau đó force terminate nếu cần. Worker không được quyền ngăn host kết thúc bằng shutdown hook hoặc thread không daemon trong cùng JVM vì worker là process độc lập.

## 9. Resource isolation và quota

### 9.1 CPU

Giới hạn CPU bằng cgroup/CPU quota hoặc scheduler phù hợp. Giới hạn thời gian thực thi mỗi request ở host. CPU quota giúp ngăn một worker chiếm toàn bộ core, nhưng có thể làm tăng latency của worker; cần đo và đặt quota theo SLA.

### 9.2 Memory

Đặt memory limit cho worker và theo dõi memory.current/peak. Đảm bảo worker có thể bị kill/restart mà không kéo host vào cùng memory cgroup vượt limit. Nếu worker cần dữ liệu lớn, dùng streaming/chunking thay vì copy toàn bộ payload nhiều lần.

### 9.3 PID/thread và file descriptors

Giới hạn số process/thread và file descriptors. Worker có thể tạo thread hoặc mở file/socket liên tục; quotas giúp bảo vệ node. Cũng cần giới hạn số worker song song từ host để tổng budget không vượt node capacity.

### 9.4 Filesystem và temporary storage

Chỉ mount input cần thiết read-only; mount output directory riêng với quota. Dùng tmpfs hoặc ephemeral volume có giới hạn cho file tạm. Không cho worker đọc `/proc`, host root, container socket hoặc credentials nếu không cần.

### 9.5 Network

Deny egress mặc định. Nếu plugin cần gọi một service, dùng broker hoặc allowlist destination/port qua network policy. Chống SSRF bằng cách kiểm tra DNS resolution, IP ranges, redirect và địa chỉ nội bộ; không dựa vào một kiểm tra hostname đơn giản rồi bỏ qua redirect.

## 10. Ví dụ thiết kế plugin không tin cậy

### 10.1 Mô hình không an toàn

```text
Host JVM
  ├── Application services and secrets
  ├── Shared heap / threads / GC
  └── CustomClassLoader(plugin.jar)
        └── UntrustedPlugin.run()
```

Plugin có namespace class riêng nhưng vẫn có thể gọi API được expose, đọc file theo quyền process, tạo thread, tiêu thụ heap chung và kết thúc JVM. Không có resource quota độc lập.

### 10.2 Mô hình có boundary

```text
Host JVM (trusted)
  ├── Authentication / authorization
  ├── Secrets and business data
  ├── Broker API
  └── Bounded IPC
         |
         v
Worker process (untrusted)
  ├── Dedicated UID/GID
  ├── Read-only root + limited work dir
  ├── CPU / memory / PID quotas
  ├── Network deny-by-default
  ├── Seccomp + AppArmor/SELinux
  └── Plugin runtime
```

Host không chia sẻ secret trực tiếp. Worker chỉ nhận một input đã được xác thực và trả output theo schema. Host kiểm tra output trước khi commit dữ liệu hoặc gọi downstream service.

### 10.3 Ví dụ threat/control matrix

| Threat | Class loader/verifier có giải quyết? | Control phù hợp |
|---|---|---|
| Bytecode sai kiểu/stack | Có, trong phạm vi verifier rules. | JVM verification và kiểm tra artifact. |
| Đọc file host | Không. | OS user, mount namespace, filesystem permissions, broker API. |
| Kết nối network nội bộ | Không. | Network namespace/policy, egress allowlist, broker. |
| Vòng lặp vô hạn | Không. | CPU quota, deadline và process termination. |
| Cấp phát vô hạn | Không. | Memory cgroup/limit và worker process boundary. |
| Thread explosion | Không. | PID quota, executor policy, process isolation. |
| Gọi native code | Không bảo đảm. | Không cấp native library/capability; OS/VM sandbox. |
| Gọi `System.exit` | Không. | Process riêng để exit chỉ ảnh hưởng worker. |
| Class name collision | Có thể tách namespace. | Class loader/module design. |
| Truy cập reflection ngoài module | JPMS có thể hạn chế một số access. | Module exports/opens tối thiểu; vẫn cần OS boundary. |

## 11. Các kiểm soát bổ sung trong ứng dụng host

Process isolation là boundary chính cho code đối kháng; host vẫn cần kiểm soát input/output và vận hành.

### 11.1 Validate input và output

- Kiểm tra schema, encoding, kích thước và số lượng phần tử.
- Giới hạn nesting depth và decompressed size để chống payload phình lớn.
- Không tin kết quả plugin chỉ vì worker process đã trả exit code 0.
- Validate output trước khi ghi database hoặc gọi service khác.
- Gắn request ID, tenant identity và version để truy vết.

### 11.2 Idempotency và side effects

Nếu worker chết giữa chừng, host có thể không biết side effect đã hoàn tất hay chưa. Thiết kế operation idempotent hoặc có request state/commit protocol. Worker không nên có quyền trực tiếp ghi database nghiệp vụ nếu host có thể broker thao tác đó.

### 11.3 Supply chain và artifact integrity

Kiểm tra nguồn plugin, version, checksum, dependency và vulnerability. Chữ ký số xác minh publisher/artifact integrity theo trust policy, nhưng không chứng minh plugin an toàn. Build/review pipeline và runtime isolation giải quyết các phần khác nhau.

### 11.4 Observability

Ghi worker start/stop, plugin version, request ID, duration, CPU/memory peak, exit status, timeout, quota violation và broker operation. Tránh ghi payload nhạy cảm. Alert theo worker restart rate, OOM kill, CPU throttling và queue depth.

## 12. Kiểm thử boundary và failure containment

Một sandbox chỉ có ý nghĩa nếu có test chứng minh các tài nguyên ngoài quyền bị từ chối và host vẫn sống khi worker thất bại.

| Test case | Kết quả mong đợi |
|---|---|
| Plugin đọc file secret của host | Bị OS permission/mount policy từ chối; host không gửi secret qua broker. |
| Plugin kết nối endpoint không allowlist | Network policy từ chối. |
| Plugin tạo CPU loop | Worker bị quota/deadline giới hạn và có thể bị terminate. |
| Plugin cấp phát memory vô hạn | Worker bị memory limit; host tiếp tục hoạt động. |
| Plugin tạo thread/process vô hạn | PID limit chặn hoặc worker bị terminate. |
| Plugin gọi `System.exit` | Chỉ worker process kết thúc; host không bị dừng. |
| Plugin trả message quá lớn/malformed | Broker từ chối, áp size limit và ghi audit. |
| Plugin treo không trả lời | Timeout, cancellation và process termination hoạt động. |
| Worker crash/native crash | Host phát hiện exit, cô lập lỗi và có thể restart worker. |
| Plugin cố truy cập tenant khác | Broker authorization từ chối dựa trên identity của request. |

Chạy test trong staging với dữ liệu giả và policy tương đương production. Không dùng secret production để kiểm thử đường truy cập trái phép.

## 13. Chọn boundary theo mức rủi ro

| Mức rủi ro | Ví dụ | Boundary thường cân nhắc |
|---|---|---|
| Code nội bộ, cùng release, đã review | Extension do team sở hữu | Module/package/class loader để tổ chức code; process chính nếu threat model cho phép. |
| Plugin đối tác đã thẩm định | Integration có quyền hẹp | Process riêng với OS user, quotas, IPC và egress policy. |
| Code do tenant cung cấp | Script/plugin tùy ý | Worker process/container không privileged, filesystem/network allowlist, quotas, broker. |
| Code đối kháng hoặc có hậu quả cao | Arbitrary native/Java code từ bên ngoài | VM/microVM hoặc sandbox chuyên dụng, kernel/hypervisor defense-in-depth, broker hẹp. |

Không có một cấu hình duy nhất phù hợp mọi môi trường. Cần đánh giá mức tin cậy, giá trị tài sản, khả năng khai thác, kernel/hypervisor threat, latency budget và năng lực vận hành.

## 14. Lỗi thiết kế thường gặp

| Lỗi | Vì sao không đủ | Cách sửa hướng kiến trúc |
|---|---|---|
| Mỗi plugin có một `URLClassLoader`, coi như sandbox. | Loader chỉ tách namespace, không tách process authority/resources. | Worker process/container/VM. |
| Dựa vào bytecode verifier để chặn code độc hại. | Verifier kiểm tra tính hợp lệ/type safety, không authorization hoặc resource quota. | OS boundary và broker API. |
| Chỉ dùng JPMS module không export package. | Encapsulation không chặn file/network/CPU/heap access được phép trong process. | Dùng module cho API design, process boundary cho containment. |
| Tin JAR đã ký là an toàn. | Signature chứng minh artifact gắn với key, không chứng minh behavior lành tính. | Supply-chain checks + isolation + least privilege. |
| Chặn một vài class như `System` hoặc `Runtime`. | Denylist API dễ thiếu, có nhiều đường gián tiếp/native và thay đổi theo JDK. | Không chạy code đối kháng trong process host. |
| Cho plugin reference tới toàn bộ application context. | Plugin nhận capability rộng và có thể gọi nhiều service. | API hẹp, immutable input và authorization ở broker. |
| Dùng timeout Future nhưng không dừng worker. | Code tiếp tục chạy và tiêu thụ CPU/memory. | Deadline + process termination + quota. |
| Chỉ đặt `-Xmx` thấp cho plugin. | Heap vẫn là heap chung; không có per-classloader heap quota. | Process/cgroup memory limit. |
| Container privileged và mount host rộng. | Container boundary bị giảm đáng kể. | Non-root, drop capabilities, mount tối thiểu, seccomp/MAC. |
| Cho worker network egress tùy ý. | Có thể truy cập metadata/internal endpoints hoặc exfiltrate data. | Deny-by-default, allowlist và broker. |

## 15. Quy trình chuyển plugin từ cùng JVM sang worker process

1. **Kiểm kê capability:** liệt kê file, network, database, secrets, threads, native libraries và API host mà plugin đang dùng.
2. **Định nghĩa contract:** xác định input/output schema, operation, error model, timeout và versioning.
3. **Tách secret:** giữ credential trong host/broker; không truyền secret dài hạn cho worker.
4. **Tách lifecycle:** worker có start, health check, graceful shutdown, timeout và force termination.
5. **Đặt OS identity:** UID/GID riêng, không root, quyền filesystem tối thiểu.
6. **Đặt quotas:** CPU, memory, PID/thread, file descriptors, disk và concurrency.
7. **Đặt network policy:** deny-by-default, chỉ mở endpoint cần thiết hoặc dùng broker.
8. **Giới hạn IPC:** frame size, request rate, response size, timeout, authentication và backpressure.
9. **Bảo vệ host:** validate output, idempotency, audit và circuit breaker.
10. **Kiểm thử failure containment:** OOM, CPU loop, crash, malformed response, network denial và host secret access.
11. **Rollout có kiểm soát:** canary worker, theo dõi latency/resource/restart và có rollback.
12. **Gỡ đường chạy cũ:** chỉ loại bỏ in-process plugin loader sau khi traffic đã chuyển và lifecycle cũ được xác minh.

## 16. Những điểm cần ghi nhớ

- Bytecode verifier kiểm tra class file/bytecode tuân thủ quy tắc JVM và type-safe execution; nó không chứng minh code an toàn về nghiệp vụ hoặc tài nguyên.
- Bytecode hợp lệ vẫn có thể đọc file, mở socket, tạo thread, cấp phát vô hạn hoặc gọi API nguy hiểm mà process được phép.
- Class identity gắn với binary name và defining class loader; loader tách namespace và hỗ trợ lifecycle/dependency isolation.
- Class loader không tạo process riêng, OS identity riêng, heap quota, CPU quota hoặc network policy.
- `URLClassLoader.close()` đóng resource loader mở; không dừng thread, xóa mọi reference hoặc ép class unload.
- JPMS giúp encapsulation, readability và module organization; module layer không phải sandbox.
- JAR signing xác minh nguồn/integrity theo key trust; không chứng minh code an toàn.
- JNI/native code không được bytecode verifier kiểm tra như Java bytecode và có thể tác động toàn process.
- Security Manager bị deprecate for removal trong JDK 17 theo JEP 411 và bị vô hiệu hóa vĩnh viễn từ JDK 24 theo JEP 486.
- Không chạy code đối kháng trong JVM host chỉ vì đã dùng verifier, custom class loader, package sealing hoặc JPMS.
- Dùng process/OS boundary với user riêng, filesystem/network policy, cgroup quotas và seccomp/MAC; cân nhắc VM/microVM cho rủi ro cao.
- Broker API cần hẹp, xác thực từng request, giới hạn input/output, timeout, quota và audit.
- Kiểm thử phải chứng minh worker bị giới hạn khi truy cập trái phép, vượt resource quota, treo hoặc crash; host vẫn hoạt động.

Hãy dùng verifier để bảo vệ tính hợp lệ của bytecode, class loader để tổ chức namespace và JPMS để quản lý encapsulation. Khi cần chạy code không tin cậy, chuyển boundary ra khỏi JVM host: một worker process với quyền OS tối thiểu, tài nguyên bị giới hạn và API broker hẹp. Nếu mức đối kháng cao, cân nhắc VM/microVM. Sự phân chia này giúp containment dựa trên cơ chế mà OS có thể cưỡng chế, thay vì kỳ vọng class loading có thể thay thế sandbox.

## 17. Tài liệu tham khảo

- [The Java Virtual Machine Specification — Verification](https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-4.html#jvms-4.10) — cấu trúc class file và bytecode verification.
- [The Java Virtual Machine Specification — Loading, Linking, and Initialization](https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-5.html) — class loading, linking, initialization và class identity.
- [JEP 411: Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411) — quá trình deprecation trong JDK 17.
- [JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — thay đổi từ JDK 24.
- [Java Platform Module System](https://openjdk.org/jeps/261) — module readability, exports, opens và module layers.
- [Secure Coding Guidelines for Java SE](https://www.oracle.com/java/technologies/javase/seccodeguide.html) — hướng dẫn lập trình Java an toàn.
