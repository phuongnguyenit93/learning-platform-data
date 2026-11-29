# Đánh giá tác động Security Manager, JNI, Unsafe và chuyển đổi nền tảng khi nâng ứng dụng lên Java 24+

> **Chương:** Nâng cấp ứng dụng lên Java 24  
> **Module:** `JAVA_VERSION_JAVA24` — khảo sát những khả năng Java 24 còn hữu ích trên JDK mới (Stream Gatherers, Class-File API, virtual threads, AOT, mật mã hậu lượng tử), phân biệt tính năng chuẩn với hành vi phụ thuộc phiên bản để lựa chọn cách ứng dụng, kiểm thử và nâng cấp.  
> **Thời điểm đối chiếu:** 29/11/2026. Phạm vi thực hành là **chuyển ứng dụng Java đang vận hành sang JDK 24, 25 hoặc 27**, đặc biệt bốn rủi ro: **Security Manager bị vô hiệu hóa; quyền JNI/FFM; cảnh báo `sun.misc.Unsafe`; và kiến trúc/OS/JVM 32-bit**. Chỉ khuyến nghị API, cơ chế và phương pháp còn áp dụng hiện tại; nội dung về tính năng cũ chỉ dùng để nhận diện, xử lý và gỡ bỏ.

## 1. Tư duy đúng: “biên dịch được” không đồng nghĩa “nâng cấp thành công”

Giả sử một hệ thống Java có những thành phần sau:

- **REST service** và thư viện framework dùng Java bytecode; một plugin từng dựa vào **Security Manager** để hạn chế đọc file và gọi mạng.
- Thư viện nén dữ liệu hoặc database connector dùng **JNI**, qua `System.loadLibrary(...)` và phương thức `native`.
- Một dependency đồng bộ hóa hiệu năng cao sử dụng **`sun.misc.Unsafe`** để tính field offset/CAS; ứng dụng không gọi Unsafe trực tiếp.
- Một số máy chủ còn **Windows/Linux x86 32-bit** hoặc có DLL/.so 32-bit, trong khi môi trường mới muốn chạy JDK 25 LTS hoặc JDK 27.

Khi đổi JVM, bốn vấn đề này **không thể xử lý bằng một JVM flag chung**:

1. **Security Manager:** **không thể kích hoạt trở lại** từ JDK 24 — cần thay đổi **kiến trúc cô lập và mô hình bảo mật**, không phải nới thêm permission.
2. **JNI/FFM:** vẫn được hỗ trợ, nhưng thao tác native restricted cần **quyền native theo module** — cấp `--enable-native-access` đúng đối tượng và thử với `--illegal-native-access=deny`.
3. **Unsafe:** memory-access methods deprecated for removal từ JDK 23 và cảnh báo từ JDK 24 — **thay code/thư viện**, kiểm thử với `--sun-misc-unsafe-memory-access=deny`.
4. **Nền tảng:** Windows x86 32-bit HotSpot bị xóa ở JDK 24; phần Linux x86 32-bit còn lại bị xóa khỏi HotSpot ở **JDK 25** — cần **JVM/OS/CPU được hỗ trợ cùng native binaries tương ứng**.

**Mục tiêu:** lập **risk register có bằng chứng**, phân biệt source-code changes, runtime policy, dependency upgrades và infrastructure migration; tạo **CI quality gates** và rollout có thể kiểm tra và rollback.

### 1.1. Cơ chế phát hiện khác nhau

| Trục rủi ro | Hậu quả khi nâng JDK | Bằng chứng ưu tiên | Biện pháp |
|---|---|---|---|
| **Security Manager** | JVM không khởi động với cờ enable; code cài manager lỗi; “sandbox” cũ mất tác dụng. | Launcher, `jdeprscan`, source scan, integration tests, threat model. | Loại cấu hình/code; chuyển cô lập sang OS/container/VM/process. |
| **JNI/FFM restricted** | Warning hiện nay; tương lai JVM có thể từ chối nếu module chưa được cấp. | `jnativescan`, warnings, `Module.isNativeAccessEnabled()`, thử `deny`. | `--enable-native-access=moduleName` hoặc `ALL-UNNAMED` phù hợp, ưu tiên named modules. |
| **`sun.misc.Unsafe`** | Warning khi dùng method bộ nhớ; `deny` khiến chức năng ném `UnsupportedOperationException`. | JFR, `debug` stack, `jdeps --jdk-internals`, `deny` test. | Upgrade library, dùng `VarHandle`/FFM/atomic APIs. |
| **x86 32-bit/ABI** | Không có JDK HotSpot build hiện hành, native library load fail hoặc crash. | Vendor matrix, CPU/OS/JVM identity, `file/readelf` hoặc PE inspection. | Nâng OS/CPU/JVM lên x64/ARM64, build lại JNI/FFM binaries, có adapter cho thiết bị cũ. |

### 1.2. Kiểm tra theo đúng tầng trách nhiệm

```mermaid
flowchart TD
    S["Java app / framework / plugins"] --> C["JCA, class loading, FFM, JNI, Unsafe dependencies"]
    C --> J["JDK runtime: version, providers, module permissions"]
    J --> P["OS + CPU ISA + ABI + process sandbox"]
    P --> N["Native DLL/SO, drivers, HSM/agents"]
    S --> R["Startup / request / batch workloads"]
    R --> Q["Diagnostics, integration tests, CI gates"]
    Q --> D{"Đạt bảo mật + tương thích + SLA?"}
    D -->|"Không"| F["Sửa đúng lớp gây lỗi"]
    F --> Q
    D -->|"Có"| G["Canary, rollback, mở rộng rollout"]
```

Một test smoke chỉ chạy `java -version` có thể chứng minh executable tồn tại, **không** chứng minh ứng dụng, native agent, Security Manager legacy và các luồng nghiệp vụ đều tương thích.

## 2. Timeline JDK 17 → 27: tách deprecated, disabled, removed

| JDK | Mốc chính | Trạng thái cần hành động trong năm 2026 |
|---|---|---|
| **JDK 17** | [JEP 411](https://openjdk.org/jeps/411): Security Manager deprecated for removal. | Nhận diện chính sách `java.policy`/`doPrivileged` trong mã cũ; không coi giải pháp này còn thích hợp. |
| **JDK 22** | [JEP 454](https://openjdk.org/jeps/454): FFM API thành **chuẩn**; `VarHandle` đã là chuẩn từ JDK 9. | Có API thay thế Unsafe/JNI cho những nhu cầu phù hợp. |
| **JDK 23** | [JEP 471](https://openjdk.org/jeps/471): memory-access methods `sun.misc.Unsafe` **deprecated for removal**. | Bắt đầu inventory callers và nâng dependency. |
| **JDK 24** | [JEP 486](https://openjdk.org/jeps/486): Security Manager **bị vô hiệu hóa vĩnh viễn**. | Startup `-Djava.security.manager=allow/default` **lỗi**, `System.setSecurityManager` bị từ chối. |
| **JDK 24** | [JEP 472](https://openjdk.org/jeps/472): JNI loading/binding cùng chính sách restricted native access với FFM. | Cảnh báo mặc định nếu module chưa được cấp, cấu hình `--enable-native-access` theo module. |
| **JDK 24** | [JEP 498](https://openjdk.org/jeps/498): cảnh báo runtime cho `Unsafe` memory-access methods. | `--sun-misc-unsafe-memory-access=warn` mặc định, `debug/deny` hỗ trợ điều tra. |
| **JDK 24** | [JEP 479](https://openjdk.org/jeps/479) **xóa Windows x86 32-bit HotSpot**, [JEP 501](https://openjdk.org/jeps/501) **deprecate Linux x86 32-bit port**. | Không xây hạ tầng mới trên Windows x86 32-bit JDK 24; chuẩn bị rời Linux x86 32-bit. |
| **JDK 25** | [JEP 503](https://openjdk.org/jeps/503): **xóa phần x86 32-bit HotSpot còn lại**. | **Đã xóa**, không phải kế hoạch trong tương lai; x64/ARM64 là hướng chính. |
| **JDK 27** | Oracle JDK 27 vẫn mô tả **JNI/FFM native access mặc định `warn`**, **Unsafe memory access mặc định `warn`**, Security Manager vẫn vô hiệu hóa. | Chủ động thử `deny` trên CI; **không tuyên bố JDK 27 đã xóa class Unsafe** hoặc đã mặc định chặn JNI. |

**Nhận diện đúng thuật ngữ:**

- **Deprecated for removal:** API/cơ chế vẫn có nhưng đã báo hướng loại bỏ (ví dụ một số methods của `sun.misc.Unsafe`).
- **Permanently disabled:** API có thể còn trong JDK nhưng hành vi bảo mật cũ không thể dùng (Security Manager từ JDK 24).
- **Removed:** source/build support hoặc API đã không còn (HotSpot x86 32-bit port từ JDK 25).
- **Warning by default:** runtime cho phép nhưng phát tín hiệu chuẩn bị siết (JNI/FFM và Unsafe ở JDK 27).

Đừng sao chép hướng dẫn từ JDK 21 với ghi chú “cờ này sẽ bị bỏ trong tương lai” rồi bỏ qua rằng một số mốc **đã xảy ra** ở JDK 24 và 25.

## 3. Tác động 1 — Security Manager không thể kích hoạt lại

### 3.1. Điều JEP 486 thay đổi

**JDK 24/JEP 486** vô hiệu hóa Security Manager vĩnh viễn. Theo tài liệu [Oracle JDK 27 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html):

- JVM **không thể khởi động** nếu launcher cố bật/cho phép Security Manager bằng `-Djava.security.manager`, `-Djava.security.manager=allow`, `default` hoặc class tùy biến.
- Gọi `System.setSecurityManager(...)` ném **`UnsupportedOperationException`**; `System.getSecurityManager()` luôn trả `null`.
- Các `SecurityManager.check*` methods hoặc `AccessController.checkPermission` **không còn ý nghĩa của sandbox cấp quyền**; nhiều method ném exception vô điều kiện, trong khi `AccessController.doPrivileged(...)` chỉ thực thi action như khi không có manager.
- File **`java.home/conf/security/java.policy` đã bị loại bỏ**; các security/system properties **đặc thù Security Manager** như `java.security.policy`/`policy.url.n` không còn tác dụng.
- API liên quan vẫn có thể tồn tại trong JDK 24–27 để tương thích ở mức source/binary, nhưng **không khôi phục behavior cũ**; kế hoạch gỡ API vẫn tiếp diễn.

**Không nhầm hai file:** `java.policy` dành cho **Security Manager cũ** đã bị loại bỏ; **`java.home/conf/security/java.security`** vẫn rất quan trọng cho JSSE, providers và thuật toán mật mã. **Không xóa `java.security` khi di trú Security Manager**.

### 3.2. Phân loại mã nguồn đang dùng Security Manager

| Mẫu code legacy cần phát hiện | Hành vi JDK 24–27 | Hướng sửa |
|---|---|---|
| Launcher `-Djava.security.manager=allow`, `=default`, tên class tùy chỉnh. | JVM **lỗi khi khởi động**. | Gỡ option, thay security boundary ngoài JVM. |
| `System.setSecurityManager(custom)` | Ném `UnsupportedOperationException`. | Bỏ thao tác cài manager; thiết kế lại sandbox/protection model. |
| `System.getSecurityManager() != null` | Luôn `false`, code trong nhánh check bị bỏ qua. | Đừng dựa vào đó để chặn I/O; thay authorization/OS rules. |
| `AccessController.doPrivileged(...)` | Chạy action trực tiếp như JVM không có manager; không nâng quyền kiểu cũ. | Loại dependency nếu phù hợp; kiểm tra business/security assumptions. |
| `AccessController.checkPermission(...)`, `Policy.setPolicy(...)` | Có thể ném exception vô điều kiện theo tài liệu Oracle. | **Thay logic phân quyền**, không chỉ bắt exception rồi bỏ qua. |
| `java.policy` / policy grants cho file/socket/property. | Policy không còn bảo vệ app. | Thay bằng OS service account, filesystem ACL, network policy, container/VM và kiểm soát ứng dụng. |
| RMI remote class downloading dựa Security Manager. | Cơ chế download class từ codebase phía remote đã bị loại khỏi default mechanism. | Dùng artifacts đã được tin và triển khai có kiểm soát; đánh giá SPI nếu thật sự cần. |

**Mối nguy nghiêm trọng:** nếu plugin/scripting engine cũ từng dựa vào Security Manager để sandbox mã không tin cậy, **chỉ gỡ JVM option có thể khiến plugin có quyền của cả process**. Ứng dụng có thể chạy lại mà **mất ranh giới bảo mật**. Đây là **P0** cho threat model, không phải cảnh báo deprecation thông thường.

### 3.3. Kiểm thử legacy startup có chủ đích

Ví dụ **để kiểm tra hành vi sai**, không phải cấu hình khuyến nghị:

```bash
# PHẢN VÍ DỤ: JDK 24–27 sẽ từ chối kích hoạt Security Manager.
java -Djava.security.manager=allow -version

# ĐÚNG: không dùng Security Manager; chạy ứng dụng trong môi trường
# có quyền hệ điều hành và giới hạn tài nguyên được phê duyệt.
java -jar service.jar
```

Không cần chạy phản ví dụ trên hệ thống thật nếu source/build metadata đã xác định rõ. Tài liệu JDK 24/27 xác nhận đây là **lỗi khởi tạo JVM**, không có cách đổi thành warning bằng một cờ khác.

### 3.4. Test source và thư viện

```bash
# Chạy tool từ JDK đích, dùng artifact thực được build.
jdeprscan --for-removal --release 27 service.jar

# Tìm JVM flags và source API references trong các file text có liên quan.
grep -RInE --include='*.sh' --include='*.java' --include='*.yml' \
  --include='*.yaml' --include='*.properties' \
  'java\.security\.manager|java\.security\.policy|setSecurityManager|AccessController|Policy\.setPolicy' .
```

`jdeprscan` báo những API bị deprecate ở các class files nó có thể quét, **không chứng minh mọi đường chạy thật sự đã bật Security Manager**. Những kiểm tra bằng reflection, agent, dependency hoặc shell-generated flags phải được bổ sung bằng static audit, source/dependency inventory và runtime smoke tests.

### 3.5. Thay sandbox in-process bằng lớp cô lập đúng

```mermaid
flowchart LR
    A["Ứng dụng Java tin cậy"] -->|"Giao thức IPC/gRPC/HTTP có auth"| B["Worker process xử lý plugin"]
    B --> C["OS user ít quyền"]
    B --> D["Filesystem/container giới hạn"]
    B --> E["Network egress policy"]
    B --> F["CPU/memory/time limits"]
```

Một mô hình có thể áp dụng:

1. **Chạy plugin không tin cậy ở process/container/VM riêng**, không cấp toàn bộ quyền filesystem/network của ứng dụng chính.
2. **Giảm quyền hệ điều hành:** user không đặc quyền, least-privilege ACL, read-only root filesystem khi phù hợp, seccomp/AppArmor/SELinux, network egress restrictions và secrets isolation.
3. **Có giao thức giao tiếp được xác thực** với schema, quyền, timeout, size limits và rate limits; không dùng Java object serialization thiếu kiểm soát để trao đổi plugin input.
4. **Giới hạn tài nguyên và lifecycle**: CPU/memory quotas, process kill, audit logs, image signature/SBOM, rollout/rollback.
5. **Test negative security cases**: plugin cố đọc file ngoài quyền, gọi endpoint không được phép hoặc truy cập token của service chính thì phải thất bại.

**Cần hiểu giới hạn:** Một Docker container chạy với mọi capabilities, mount toàn bộ filesystem và network không hạn chế **không tự trở thành sandbox an toàn**. Một worker Java trong cùng process hoặc chỉ dùng `ClassLoader` riêng **không** đủ là security boundary thay thế Security Manager.

## 4. Tác động 2 — JNI và FFM bị quản lý quyền native theo module

### 4.1. Tại sao phải khai báo native access?

**JNI** nạp thư viện `.so/.dll/.dylib` và bind native methods, có thể thực thi mã máy ngoài cơ chế memory safety của JVM. **FFM (Foreign Function & Memory API)** là API **chuẩn từ JDK 22**, hỗ trợ vùng nhớ ngoài heap và native calls với cấu trúc thuận tiện hơn. Các thao tác restricted FFM như tạo downcall handle hoặc nạp library cũng có rủi ro.

**JEP 472 trong JDK 24** áp dụng chính sách native-access restrictions thống nhất cho JNI/FFM. Trên Oracle JDK 27:

- `--enable-native-access=M1,M2` **cấp quyền cho những named modules** liệt kê.
- `--enable-native-access=ALL-UNNAMED` cấp quyền cho **mọi unnamed module trên classpath**, **không phải một JAR riêng**.
- `--illegal-native-access=warn` vẫn là **mặc định**, cho phép nhưng phát tối đa một warning mỗi module.
- `--illegal-native-access=deny` chặn restricted operation bằng **`IllegalCallerException`** nếu module chưa được cấp.
- `--illegal-native-access=allow` chỉ cho qua mà không warning; **không dùng làm biện pháp nâng cấp lâu dài**.
- Một bản JDK **trong tương lai** dự kiến đổi mặc định thành `deny`; **không khẳng định JDK 27 đã chuyển sang deny**.

**Native access flag không có nghĩa Java module đã được OS cấp quyền chạy mọi binary.** Loader, architecture, library path, permissions, ABI và native code correctness vẫn là các điều kiện độc lập.

### 4.2. Hai cách cấp quyền khác nhau

```bash
# 1. Ứng dụng modular: cấp theo module làm JNI/FFM restricted operations.
java --enable-native-access=com.acme.nativebridge,com.vendor.codec \
  --illegal-native-access=deny \
  --module-path mods:libs \
  --module com.acme.service/com.acme.service.Main

# 2. Ứng dụng trên classpath, cần native access từ unnamed modules.
java --enable-native-access=ALL-UNNAMED \
  --illegal-native-access=deny \
  -cp "app.jar:lib/native-wrapper.jar" com.acme.Main
```

Các dấu hai chấm `:` ở `--module-path`/`-cp` là cách phân tách trên Linux/macOS; **Windows dùng `;`**. Danh sách named modules của `--enable-native-access` luôn dùng **dấu phẩy**. Một app chạy `java -jar app.jar` trên classpath cũng có thể cần `ALL-UNNAMED`, nhưng đó là **quyền rộng** — cân nhắc đưa thư viện native lên module path khi đã kiểm tra khả năng JPMS của dependency.

### 4.3. Module cần quyền là module nào?

Đối với JNI:

- **Load library:** quyền thuộc module của **code gọi `System.loadLibrary` / `System.load`**.
- **Bind native method:** quyền thuộc module **khai báo method `native`**, không phải mọi module chỉ gọi method.

Đối với FFM:

- Quyền thuộc module chứa **caller của restricted method** như `Linker.downcallHandle(...)`, `SymbolLookup.libraryLookup(...)` hoặc `MemorySegment.reinterpret(...)`.
- Không phải **mọi** thao tác FFM đều restricted; ví dụ cấp phát bằng `Arena` và `MemorySegment.get/set` với giới hạn hợp lệ được hỗ trợ không cần mở toàn bộ native privilege.

```mermaid
flowchart LR
    A["com.acme.api / Main"] --> B["com.vendor.nativebridge"]
    B --> C["System.loadLibrary / native declaration"]
    D["--enable-native-access=com.vendor.nativebridge"] -.-> B
    E["Không tự cấp cho com.acme.api"] -.-> A
```

**Sai lầm thường gặp:** Cấp `--enable-native-access=com.acme.api` vì module đó chứa `main`, trong khi thư viện native `com.vendor.nativebridge` mới thực hiện restricted operation. Phải đọc warning, `jnativescan`, source/bytecode và runtime config để biết đúng tên module.

### 4.4. Phân biệt native quyền, reflection và Security Manager

| Vấn đề | Công cụ/cách xử lý đúng | Không dùng thay |
|---|---|---|
| JNI/FFM restricted operations thiếu quyền | `--enable-native-access=<module>`, test `--illegal-native-access=deny`. | `-Djava.security.manager=allow`, `--add-opens`. |
| Reflective access bị module encapsulation chặn | Cập nhật library, mở package có chủ đích qua `--add-opens` khi còn cần. | `--enable-native-access`. |
| Unsupported Unsafe memory-access APIs | Thay code/lib, `--sun-misc-unsafe-memory-access=deny` để test. | `--enable-native-access`. |
| Cô lập plugin untrusted code | OS/container/VM/process sandbox và app authorization. | Java Security Manager, `--enable-native-access`. |

**Không xem `--enable-native-access=ALL-UNNAMED` là nút “cho phép toàn bộ JNI, Unsafe và Security Manager”**. Ba chính sách này độc lập.

## 5. Tác động 3 — cảnh báo Unsafe là tín hiệu phải thay dependency

### 5.1. Unsafe được giữ lại hay đã bị xóa?

**JEP 471** (JDK 23) deprecated for removal **các memory-access methods đã được thay thế** của `sun.misc.Unsafe`; **JEP 498** (JDK 24) phát cảnh báo khi các method đó được gọi. **Oracle JDK 27 vẫn giữ class và cơ chế cảnh báo**; không được viết rằng JDK 27 đã xóa toàn bộ `sun.misc.Unsafe`.

Trạng thái `--sun-misc-unsafe-memory-access` ở JDK 27:

| Mode | Hành vi | Sử dụng thích hợp |
|---|---|---|
| **`warn`** | Cho phép method; tối đa **một cảnh báo JVM** khi memory-access method được dùng lần đầu. | **Mặc định** hiện hành, tín hiệu mở điều tra. |
| **`debug`** | Cho phép và in warning + stack trace **mỗi lần sử dụng**. | Test/staging với traffic nhỏ, giới hạn thời gian vì log volume lớn. |
| **`deny`** | Từ chối bằng **`UnsupportedOperationException`** mỗi lần sử dụng. | CI/integration; phát hiện luồng sẽ gãy nếu JVM tiếp tục siết chính sách. |
| **`allow`** | Cho phép không warning. | Không khuyến nghị; che dependency và không chuẩn bị cho tương lai. |

```bash
# Dùng trên JDK 24–27, trong môi trường integration-test có kiểm soát.
java --sun-misc-unsafe-memory-access=debug -jar service.jar

# Test đường đi tương lai: không chấp nhận memory-access methods lỗi thời.
java --sun-misc-unsafe-memory-access=deny -jar service.jar
```

**Quan trọng:** Có thể một dependency chưa gây warning ở startup vì class/method chưa chạy. `warn` cũng chỉ in **một warning toàn JVM**. Một lượt thử thành công **không chứng minh không còn call sites**.

### 5.2. API thay thế được hỗ trợ

| Lối dùng Unsafe cũ | Hướng thay thế hiện hành | Những gì phải kiểm thử |
|---|---|---|
| Đọc/ghi field hoặc array element bằng raw offset | **`VarHandle`** hoặc API Java thường. | Bounds, access control, type và memory ordering. |
| CAS/compare-and-swap, atomic increments | **`VarHandle.compareAndSet/getAndAdd`** hoặc `java.util.concurrent.atomic`. | Atomicity, visibility, contention, ABA/linearizability nếu áp dụng. |
| Memory access ngoài Java heap bằng raw address | **FFM `Arena` + `MemorySegment` + `ValueLayout`**. | Lifetime, confinement, bounds, layout, alignment, byte order. |
| Sao chép vùng memory | `MemorySegment.copy` khi hai vùng được biểu diễn hợp lệ. | Overlap, size và hiệu năng. |
| Lock-free queue/map tự xây phức tạp | Ưu tiên collections/concurrency APIs được hỗ trợ. | Tính đúng dưới nhiều threads, throughput và tail latency. |

Khi chuyển sang `VarHandle`, không thay `getObjectVolatile` bằng `getOpaque` một cách tùy tiện: semantics memory order có thể khác. Tương tự, FFM không giúp thư viện an toàn nếu code tự `reinterpret` địa chỉ vô hiệu, thao tác native không kiểm soát hoặc giữ segment sau khi `Arena` đã đóng.

### 5.3. Dependency upgrade thường là biện pháp đầu tiên

Phần lớn app không chủ đích gọi Unsafe; nó nằm trong codec, serialization library, ORM/framework, concurrent data structure, bytecode generator hoặc native bridge. Quy trình:

1. Đọc warning/JFR/debug stack, tìm class và artifact/JAR.
2. Kiểm tra dependency tree/SBOM xem package này đến trực tiếp hay transitively.
3. Đối chiếu phiên bản vendor **đã hỗ trợ JDK 24–27** hoặc đã bỏ APIs lỗi thời.
4. Nâng dependency, chạy integration/concurrency/performance tests; **không** tự patch class binary rồi coi hoàn thành.
5. Chạy lại `--sun-misc-unsafe-memory-access=deny` và static scan trên artifact cuối.

**Không dùng `--add-opens`, `--enable-native-access` hay `-Djava.security.manager` để tắt lỗi Unsafe.** Đây là các cơ chế khác, không thay đổi trạng thái deprecation của memory-access methods.

## 6. Tác động 4 — cổng HotSpot x86 32-bit đã bị loại

### 6.1. Dòng thời gian nền tảng

| Hệ điều hành/kiến trúc | JDK 24 | JDK 25–27 |
|---|---|---|
| **Windows x86 32-bit HotSpot** | **Đã xóa** theo JEP 479. | Không được phục hồi. |
| **Linux x86 32-bit HotSpot** | **Deprecated for removal** theo JEP 501. | **Đã xóa** từ JDK 25 theo JEP 503. |
| **Windows/Linux x64 hoặc Linux AArch64** | Có các bản phân phối phù hợp theo vendor/OS. | Là các lựa chọn phổ biến; **vẫn phải xem certified platform matrix** của bản JDK và OS cụ thể. |
| **Zero interpreter / vendor fork x86 32-bit** | Có khả năng đặc biệt tùy build. | Không tương đương cổng HotSpot có optimized x86 JIT; chỉ chấp nhận sau khi xác minh hỗ trợ và benchmark. |

**Điểm dễ nhầm:** “Java bytecode không phụ thuộc CPU” không có nghĩa có bản JVM mới cho mọi CPU. JNI library x86 **32-bit không thể nạp vào JVM x64** trong cùng process, dù Windows x64 có WoW64 hoặc Linux có multilib.

### 6.2. Kiểm tra những gì khi đổi x86 32-bit → x64/ARM64?

| Tầng | Các kiểm tra bắt buộc |
|---|---|
| **Host CPU/OS** | CPU hỗ trợ kiến trúc đích? OS/userland 64-bit? OS version và libc/loader tương thích? |
| **JDK binary** | Vendor, feature/update release, patch và distro/OS được hỗ trợ; native JVM binary đúng ISA. |
| **JNI/JNA/FFM** | DLL/.so/.dylib đúng **bitness, ISA, ABI và dependencies**; có native code path trên kiến trúc mới. |
| **Native agents/HSM/driver** | JVM TI profilers, PKCS#11 modules, hardware vendor middleware, codec/ML runtimes có bản hỗ trợ. |
| **FFM/JNI data layouts** | Pointer 4→8 byte, `sizeof(long)` khác Windows LLP64/Linux LP64, struct padding/alignment, callbacks. |
| **Persistence/protocol** | Không serialize raw pointers/object offsets/native memory structs; dùng fixed-width types và schema version. |
| **Build & packaging** | Java bytecode `javac --release` khác native compiler target; `jlink`/`jpackage` images theo OS/CPU. |
| **Containers** | OCI multiarch manifests có **native variants** thật, không chỉ gắn nhãn `linux/arm64` lên artifact amd64. |
| **Performance** | Heap/RSS, GC, throughput, p95/p99, startup, CPU/memory quota trên runtime/hardware đích. |

### 6.3. Linux, Windows và native library inspection

```bash
# Linux: kiểm tra kernel/OS/userland và JVM thực.
uname -m
getconf LONG_BIT
command -v java
java -version
java -XshowSettings:properties -version 2>&1 |
  grep -E 'os.arch|java.vm.name|java.home'

# Kiểm tra ELF executable và thư viện native.
file -L "$(command -v java)"
file -L libfoo.so
readelf -h libfoo.so | grep -E 'Class:|Machine:'
```

```powershell
# Windows PowerShell: OS, tên đường dẫn Java và JVM properties.
(Get-CimInstance Win32_OperatingSystem).OSArchitecture
[Environment]::Is64BitOperatingSystem
Get-Command java | Select-Object Source
java -version
java -XshowSettings:properties -version 2>&1 |
  Select-String 'os.arch|java.vm.name|java.home'

# Khi có Visual Studio Build Tools:
dumpbin /headers .\native\foo.dll |
  Select-String 'machine'
```

**Đọc kết quả đúng:** `[Environment]::Is64BitProcess`, nếu dùng, đo **PowerShell process**, không trực tiếp đo Java process. `uname -m` mô tả kernel/CPU được báo, còn `getconf LONG_BIT` mô tả userland; không thay một kiểm tra bằng kiểm tra khác. `file/readelf/dumpbin` phân tích binary metadata, **không chứng minh toàn bộ transitive native dependencies và ABI functions đã tương thích**.

### 6.4. Điều nên làm với thiết bị không thể bỏ x86 32-bit

Ưu tiên **cô lập phần driver/thiết bị x86 32-bit thành một adapter process riêng** hoặc thay phần cứng, rồi giao tiếp với Java service x64/ARM64 qua IPC/mTLS/giao thức versioned có quyền truy cập rõ. Chỉ coi Zero interpreter hoặc JDK cũ còn bảo trì từ vendor là **ngoại lệ có deadline**, với quy trình security patch riêng. **Không** tiếp tục dạy build HotSpot x86 32-bit JDK 25/27 bằng một tùy chọn `--with-target-bits=32` đã không còn phù hợp.

## 7. Ma trận nguyên nhân — không dùng sai flag để sửa sai lỗi

| Triệu chứng | Trục nguyên nhân | Cách xử lý đúng |
|---|---|---|
| JVM startup báo `Enabling a Security Manager is not supported`. | **Security Manager** | Gỡ mọi cờ enable và thiết kế lại sandbox/process isolation. |
| `System.setSecurityManager(...)` ném `UnsupportedOperationException`. | **Security Manager** | Nâng code/library; không gọi API để cài manager. |
| Java logs báo restricted method / native library load warning. | **JNI/FFM** | Cấp native access cho **module thực hiện operation**, test `--illegal-native-access=deny`. |
| `IllegalCallerException` khi thử native `deny`. | **JNI/FFM** | Điều tra module thiếu native privilege hoặc bỏ restricted operation. |
| `UnsupportedOperationException` khi thử `Unsafe ...=deny`. | **Unsafe** | Cập nhật dependency hoặc thay bằng `VarHandle`/FFM. |
| `WARNING: ... sun.misc.Unsafe::objectFieldOffset`. | **Unsafe** | Tra caller/JFR và dependency, không dùng `--enable-native-access`. |
| `UnsatisfiedLinkError: wrong ELF class / Can't load IA 32-bit DLL`. | **Platform/ABI** | Cung cấp binary 64-bit đúng OS/ISA và ABI; cờ native privilege không tự chuyển đổi binary. |
| Không có build upstream HotSpot Linux i686 cho JDK 25+. | **Platform** | Chuyển sang x64/AArch64, vendor-certified builds hoặc tách adapter legacy. |
| `InaccessibleObjectException` khi reflection vào JDK internals. | **Module encapsulation** | Nâng thư viện, `--add-opens` có giới hạn khi thật cần; **khác JNI và SM**. |
| TLS PKIX/cipher/handshake fail sau đổi JDK. | **JSSE/security policy riêng** | Kiểm tra truststore, CA chain, SAN, provider và thuật toán hiện hành, không liên hệ sai với Security Manager. |

**Quy tắc ưu tiên:** cùng một app có thể có **nhiều lỗi độc lập**. Ví dụ xóa Security Manager flag giúp JVM start, nhưng JNI library chưa có bản ARM64, rồi Unsafe method chỉ xuất hiện khi xử lý batch. Phải qua đủ test matrix chứ không dừng ở lỗi đầu tiên.

## 8. Ví dụ Java 1 — tự kiểm tra JVM, module và kiến trúc đích

Chương trình dùng **API Java chuẩn** có trong JDK 24+, **không gọi Security Manager hay Unsafe**. Nó in dấu vết cần lưu trong migration report, nhưng **không in JVM input arguments thô** để tránh lộ mật khẩu/token.

File `MigrationRuntimeAudit.java`:

```java
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;
import java.security.Security;

public final class MigrationRuntimeAudit {
    private static String property(String key) {
        String value = System.getProperty(key);
        return value == null ? "<unset>" : value;
    }

    public static void main(String[] args) {
        Module owner = MigrationRuntimeAudit.class.getModule();

        System.out.println("JDK: " + Runtime.version());
        System.out.println("VM: " + property("java.vm.name"));
        System.out.println("VM vendor: " + property("java.vm.vendor"));
        System.out.println("OS: " + property("os.name"));
        System.out.println("OS arch: " + property("os.arch"));
        System.out.println("OS version: " + property("os.version"));
        System.out.println("java.home: " + property("java.home"));
        System.out.println("Module: "
                + (owner.isNamed() ? owner.getName() : "ALL-UNNAMED"));
        System.out.println("Native access allowed for this module: "
                + owner.isNativeAccessEnabled());
        System.out.println("Native address bits: "
                + (ValueLayout.ADDRESS.byteSize() * 8));
        System.out.println("Byte order: " + ByteOrder.nativeOrder());
        System.out.println("JCA disabled TLS algorithms: "
                + Security.getProperty("jdk.tls.disabledAlgorithms"));
    }
}
```

Biên dịch và chạy:

```bash
javac --release 24 MigrationRuntimeAudit.java
java MigrationRuntimeAudit

# Thử cấp quyền cho unnamed module, chỉ để kiểm tra sự khác biệt.
java --enable-native-access=ALL-UNNAMED MigrationRuntimeAudit
```

**Kết luận đúng từ output:** `Module.isNativeAccessEnabled()` cho biết **quyền của module chứa class này**, không cho biết mọi thư viện khác đã được cấp. `ValueLayout.ADDRESS.byteSize()` phản ánh **độ lớn native address của ABI trên JVM đang chạy**, **không chứng minh mọi JNI library phù hợp**. Property `jdk.tls.disabledAlgorithms` chỉ thêm một thông tin về security policy, không tự đánh giá handshake; nếu cần đánh giá PKIX/TLS, phải test riêng. **Đừng dùng output này làm bằng chứng duy nhất cho security compliance.**

**Không khôi phục Security Manager bằng cách thử `System.getSecurityManager()`.** Với JDK 24+ API này luôn trả `null` và đã nằm trong lộ trình loại bỏ; audit theo version/source/launcher và threat model là đáng tin hơn.

## 9. Ví dụ Java 2 — phép thử JNI/FFM permission tách khỏi lỗi native binary

Để chứng minh mô hình quyền mà **không cần C compiler hoặc shared library**, dùng một restricted FFM method: tạo một downcall handle nhưng **không invoke handle**.

File `NativeAccessPolicyProbe.java`:

```java
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.invoke.MethodHandle;

public final class NativeAccessPolicyProbe {
    public static void main(String[] args) {
        Module module = NativeAccessPolicyProbe.class.getModule();
        System.out.println("Owner module: "
                + (module.isNamed() ? module.getName() : "ALL-UNNAMED"));
        System.out.println("Enabled: " + module.isNativeAccessEnabled());

        // Restricted: tạo downcall handle, KHÔNG gọi hàm native thực sự.
        MethodHandle handle = Linker.nativeLinker()
                .downcallHandle(FunctionDescriptor.ofVoid());
        System.out.println("Handle type: " + handle.type());
    }
}
```

Chạy ba tình huống trên JDK 24–27:

```bash
javac --release 24 NativeAccessPolicyProbe.java

# A: chưa cấp quyền, mặc định warn => có warning nhưng chạy tiếp.
java NativeAccessPolicyProbe

# B: chưa cấp quyền, chủ động deny => IllegalCallerException.
java --illegal-native-access=deny NativeAccessPolicyProbe

# C: có quyền unnamed, deny phần còn lại => thành công.
java --enable-native-access=ALL-UNNAMED \
  --illegal-native-access=deny NativeAccessPolicyProbe
```

Ở lượt **C**, `Enabled: true` và thao tác tạo handle thành công; tên kiểu handle thực có thể thay đổi theo API/implementation. Lượt **B thất bại là kết quả mong đợi**, không phải lý do bật `allow`. Phép thử này **không load DLL/SO**, nên không che vấn đề native privilege bằng lỗi `UnsatisfiedLinkError` do thiếu file.

**Không nhầm `downcallHandle` với việc gọi native thật.** Trong hệ thống thực, còn phải test `System.loadLibrary`, khai báo `native`, FFM symbol lookup, ABI, CPU/OS và thư viện vendor. Module của probe trên classpath là unnamed module; với named module, thay `ALL-UNNAMED` bằng **tên module thực sự dùng FFM/JNI**.

## 10. Ví dụ Java 3 — chuyển Unsafe CAS sang VarHandle

Ví dụ mới **không gọi bất kỳ `Unsafe` method nào**. Dùng `VarHandle` và `getAndAdd` để cập nhật một field atomic trên Java heap:

File `ModernCounter.java`:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class ModernCounter {
    private volatile int value;

    private static final VarHandle VALUE;
    static {
        try {
            VALUE = MethodHandles.lookup()
                    .findVarHandle(ModernCounter.class, "value", int.class);
        } catch (ReflectiveOperationException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    public int incrementAndGet() {
        return (int) VALUE.getAndAdd(this, 1) + 1;
    }

    public int get() {
        return (int) VALUE.getVolatile(this);
    }

    public static void main(String[] args) {
        var counter = new ModernCounter();
        System.out.println(counter.incrementAndGet()); // 1
        System.out.println(counter.incrementAndGet()); // 2
        System.out.println(counter.get());             // 2
    }
}
```

Biên dịch/chạy **cùng policy `deny`** dùng để kiểm tra hệ thống lớn:

```bash
javac --release 24 ModernCounter.java
java --sun-misc-unsafe-memory-access=deny ModernCounter
```

Kết quả:

```text
1
2
2
```

Khi thay cấu trúc dữ liệu lock-free thật, phải kiểm chứng **memory ordering, atomicity, overflow, thread contention, latency, linearizability** và mô hình truy cập field, không chỉ test hai lần tăng như demo. Khi off-heap, chuyển sang **FFM `MemorySegment`/`Arena`** thay vì dùng `VarHandle` trên raw numeric address. Việc lựa chọn FFM restricted method để gọi C còn thuộc chính sách native access **riêng**.

## 11. Ví dụ Java 4 — thay Unsafe off-heap bằng FFM có lifetime

FFM API là **một giải pháp chuẩn**, không phải preview trên JDK 24–27. Với những nhu cầu quản lý bộ nhớ ngoài heap **không gọi native function**, nhiều thao tác có thể thực hiện **không cần `--enable-native-access`**.

File `SafeOffHeapBuffer.java`:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class SafeOffHeapBuffer {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment data = arena.allocate(ValueLayout.JAVA_LONG);
            data.set(ValueLayout.JAVA_LONG, 0, 2026L);
            long value = data.get(ValueLayout.JAVA_LONG, 0);
            System.out.println("Value = " + value);
            System.out.println("Segment bytes = " + data.byteSize());
        }
        // Vùng nhớ được cấp phát trong confined arena không còn hợp lệ
        // sau khi close; không giữ con trỏ trần để sử dụng tiếp.
    }
}
```

Chạy với các chính sách chặt:

```bash
javac --release 24 SafeOffHeapBuffer.java
java --sun-misc-unsafe-memory-access=deny \
  --illegal-native-access=deny \
  SafeOffHeapBuffer
```

Dự kiến in:

```text
Value = 2026
Segment bytes = 8
```

**Điểm quan trọng:** `Arena.allocate`, `MemorySegment.get/set` trong trường hợp này dùng safe FFM operations. Cặp `deny` có thể cùng bật mà vẫn chạy. Nếu sau này thêm `Linker.downcallHandle(...)`, `SymbolLookup.libraryLookup(...)` hoặc `MemorySegment.reinterpret(...)`, phải xét chính sách **restricted native access** riêng. Với native struct thực, cần khai báo alignment, padding, byte order theo **C ABI của OS/CPU đích**; đừng xem `JAVA_LONG` bằng kiểu C `long` trên mọi hệ điều hành (Windows x64 LLP64 khác Linux x64 LP64).

## 12. Quét tĩnh trước khi chạy ứng dụng: mỗi công cụ có phạm vi

### 12.1. `jdeprscan` — API deprecated for removal

```bash
# Ví dụ trên JDK 27 với JAR đã build.
jdeprscan --for-removal --release 27 app.jar
```

Hữu ích để phát hiện **API Java SE** deprecated, trong đó có những phần Security Manager API từ mã đã biên dịch. **Không dùng `jdeprscan` như bằng chứng duy nhất** cho Unsafe, vì `sun.misc.Unsafe` thuộc `jdk.unsupported` và quét deprecation Java SE không bao phủ mọi nội bộ JVM/vendor. `jdeprscan` có thể không thấy reflection, dynamic class loading hoặc thư viện ngoài tập files đã quét.

### 12.2. `jdeps --jdk-internals` — thư viện dùng JDK internal APIs

```bash
# Dùng đúng classpath/dependency files được đóng gói cho runtime.
jdeps --jdk-internals --multi-release 27 \
  --class-path "lib/*" app.jar
```

Nên dùng công cụ của **JDK đích** để hiểu đúng multi-release JAR và JDK APIs. `jdeps` phân tích liên kết tĩnh; có thể giúp tìm classes tham chiếu `sun.misc.Unsafe`. Nó **không xác nhận method đã thực thi**, không phát hiện đầy đủ các references qua reflection và không tự chuyển code sang API thay thế.

### 12.3. `jnativescan` — restricted JNI/FFM usage

```bash
# Với JAR trên classpath; dấu : dùng trên Linux/macOS.
jnativescan --release 27 \
  --class-path "app.jar:lib/nativebridge.jar" \
  --print-native-access

# Với named modules:
jnativescan --release 27 \
  --module-path mods:libs \
  --add-modules com.acme.app \
  --print-native-access
```

`jnativescan` tìm **method declarations `native` và restricted API call sites** trong class files được scan. Chạy `--release 27` bằng **tool thuộc JDK 27** hoặc tool được tài liệu chứng minh hỗ trợ target đó; **không** lấy JDK 24 scanner rồi mặc nhiên yêu cầu release 27. Với multi-release JAR, target release cần khớp môi trường sẽ chạy.

Output có thể gồm tên named modules hoặc **`ALL-UNNAMED`** nếu code classpath cần native access. **Đừng tự động copy tất cả kết quả thành flag production:** xác minh chức năng, ownership và phạm vi cấp quyền rồi đánh giá liệu có thể chuyển native library sang named/automatic module không. Static scan có thể **bỏ sót** loader sinh bytecode, plugin lazy-load hoặc dynamic references.

### 12.4. Audit source, launch scripts và dependency graph

```bash
# Chạy trong repository được phép kiểm tra, lọc file text.
grep -RInE --include='*.java' --include='*.sh' \
  --include='*.properties' --include='*.yaml' --include='*.yml' \
  'java\.security\.manager|java\.security\.policy|SecurityManager|Unsafe|System\.loadLibrary|--illegal-native-access|--enable-native-access' .
```

Trong Windows PowerShell:

```powershell
Get-ChildItem -Recurse -File -Include *.java,*.ps1,*.yml,*.yaml,*.properties |
  Select-String -Pattern 'SecurityManager|sun.misc.Unsafe|System.loadLibrary|enable-native-access'
```

**Lưu ý:** Một scanner chạy trên source repository có thể bỏ qua container entrypoint, generated startup script, `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS` hoặc APM agent được injection khi deploy. Kiểm tra cả **rendered manifests** của Kubernetes, process command line, image digest và native libraries thực sự được tải.

### 12.5. Build tools và “trước khi biên dịch lại”

Theo Oracle JDK Migration Guide, một cách hiệu quả là **thử chạy artifact hiện tại trên JDK mới trước khi biên dịch lại**, sau đó song song:

1. Cập nhật third-party libraries/frameworks và kiểm tra support JDK.
2. Chạy `jdeps`/`jdeprscan`/`jnativescan` trên artifact và dependencies.
3. Biên dịch lại khi thực sự cần, với `javac --release` phù hợp.
4. Thử workload và platform-specific paths trên OS/CPU sẽ triển khai.

**Lý do:** Nếu thay đồng thời source level, bytecode version, framework, JVM vendor, CPU và native driver, rất khó biết thay đổi nào gây regression. Ghi lại **baseline** và thực hiện migration theo những bước có thể so sánh.

## 13. Chẩn đoán runtime bằng JFR, logs và `jcmd`

### 13.1. JFR bổ trợ scan tĩnh

Đối với **Unsafe**, từ JDK 22 có event **`jdk.DeprecatedInvocation`** giúp nhận diện lời gọi tới API JDK đã deprecated for removal. Lọc những event mà method thuộc `sun.misc.Unsafe`; **không xem số event là tần suất sử dụng**. Recording này có lưu ý quan trọng: hãy **bật JFR ngay khi JVM startup** để tránh bỏ lỡ/không thu được deprecated invocation events sau khi class/method được resolve. Chỉ khởi động JFR muộn bằng `jcmd JFR.start` **không đủ** để khẳng định ứng dụng đã sạch.

```bash
# Chạy staging / load test với dữ liệu được phép thu thập.
java --sun-misc-unsafe-memory-access=warn \
  -XX:StartFlightRecording=filename=migration-audit.jfr,dumponexit=true,settings=profile \
  -jar app.jar

# Sau khi recording đã được flush:
jfr summary migration-audit.jfr
jfr print --events jdk.DeprecatedInvocation migration-audit.jfr
```

JFR còn có **`jdk.NativeLibraryLoad` và `jdk.NativeLibraryUnload`** để biết các thư viện native được nạp/dỡ trong JVM. Nếu recording có ít event, cần xác minh event settings, class loading paths và scenario coverage; **không coi output rỗng là bằng chứng không có JNI/Unsafe**.

### 13.2. JNI warning và Unsafe warning có kiểu khác nhau

```text
# MINH HỌA 1 — JNI/FFM:
WARNING: A restricted method in java.lang.System has been called
WARNING: Use --enable-native-access=... to avoid a warning

# MINH HỌA 2 — Unsafe:
WARNING: A terminally deprecated method in sun.misc.Unsafe has been called
WARNING: sun.misc.Unsafe::objectFieldOffset has been called by ...
```

Một library có thể gây **cả hai cảnh báo** nhưng cách sửa không giống nhau:

- JNI/FFM: điều tra module rồi cấp quyền hẹp, hoặc bỏ native dependency.
- Unsafe: upgrade dependency hoặc sửa code sang API chuẩn; **không** thể cấp quyền JNI để “mở” Unsafe.

**`--illegal-native-access=deny` ném `IllegalCallerException`**, còn **`--sun-misc-unsafe-memory-access=deny` ném `UnsupportedOperationException`**. Đây là tín hiệu phân loại nguyên nhân khi đọc logs, dù exception có thể bị bọc trong framework-specific errors.

### 13.3. Debug stack có kiểm soát

```bash
# Dùng trong staging, giới hạn traffic và thời gian thu:
java --sun-misc-unsafe-memory-access=debug \
  -jar app.jar

# Để truy nguồn JAR khi stack chỉ báo class name:
java -Xlog:class+load=info:file=classes.log:uptime,level,tags \
  -jar app.jar
```

`debug` có thể in **stack cho mỗi lời gọi Unsafe**, tạo rất nhiều I/O và thông tin tên lớp/đường dẫn nhạy cảm. Không bật nó vô hạn trong production. Khi có thể, ghi tên **caller, method, JAR, owner, service feature và JDK build** rồi tắt debug. `-Xlog:class+load` giúp liên kết class với source artifact, nhưng không thay thế dependency tree.

### 13.4. Phân biệt process mới và process đang chạy

```bash
# Chạy trên đúng host/namespace, với quyền attach hợp lệ.
jcmd -l
jcmd 12345 VM.version
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 12345 JFR.check

# Nếu recording ĐÃ bắt đầu từ lúc JVM start:
jcmd 12345 JFR.dump filename=migration-running.jfr
```

**Thay 12345 bằng PID thật.** `jcmd` phải có quyền truy cập tới Java process đích, có thể không tồn tại trong custom runtime image. **Không in nguyên lệnh `VM.command_line`** ra ticket nếu có credentials/password; lọc/redact các giá trị nhạy cảm. `java -version` trên laptop **không đủ** để chứng minh container service đang chạy cùng bản JDK.

## 14. Ma trận đánh giá rủi ro và trách nhiệm thực hiện

Một cuộc nâng cấp thành công cần mỗi finding có **mức độ ảnh hưởng, owner, phương án sửa và test gate**. Đừng ưu tiên đơn thuần theo số cảnh báo JVM.

| Mức | Tiêu chí | Ví dụ | Quyết định |
|---|---|---|---|
| **P0 — Chặn phát hành / vi phạm ranh giới bảo mật** | App không khởi động, mất sandbox, tính đúng dữ liệu hoặc an toàn bị ảnh hưởng. | Security Manager dùng bảo vệ plugin untrusted; `-Djava.security.manager=allow` làm JVM fail; JNI bitness mismatch ở critical path. | **Không rollout** cho tới khi thiết kế/sửa/kiểm thử. |
| **P1 — Rủi ro vận hành cao** | Lỗi khi thử `deny` trong luồng quan trọng hoặc dependency không còn được hỗ trợ trên JDK mục tiêu. | Connector JNI chưa được cấp quyền; transport library có Unsafe hot path và sẵn bản sửa. | Ưu tiên sprint gần, canary có quan sát. |
| **P2 — Có phụ thuộc, chưa chứng minh reachable hoặc có fallback** | Static scanner tìm reference trong feature tùy chọn, chưa đi qua ở CI. | Plugin native chỉ load cho một chức năng ít dùng, class `Unsafe` nằm trong dependency transitively. | Tăng test coverage, quyết định nâng library/removal theo mốc. |
| **P3 — Rủi ro thấp đã được kiểm soát** | Chỉ còn test fixture không ship production hoặc ngoại lệ có support/deadline. | Mã nguồn SM trong deprecated test module, không có trong runtime artifacts; adapter x86 32-bit tách service và có roadmap. | Theo dõi bằng guardrail, không bỏ khỏi inventory. |

### 14.1. Schema cho một hàng trong risk register

```text
Finding ID       : MIG-042
Trục             : Unsafe / JNI / Security Manager / Platform
JDK hiện tại/đích: 21.0.x -> 25.0.x / 27.0.x
Vendor + OS/CPU  : <exact JDK vendor/build, x64/ARM64, image digest>
Call site        : <class#method / JNI module / OS dependency>
Artifact         : <JAR, SO/DLL, Maven coordinate/version>
Đường runtime    : <startup / API endpoint / batch / optional plugin>
Bằng chứng       : <JFR, jdeps, jnativescan, deny stack, OS binary inspection>
Tác động         : <startup error, bypass boundary, crash, p99, data error>
Priority         : <P0-P3 + căn cứ>
Owner            : <team/vendor>
Remediation      : <upgrade library / code rewrite / OS isolation / x64 build>
Test acceptance  : <named CI job, expected errors denied, SLO>
Deadline/rollback: <release deadline + fallback đã thử>
```

Không dùng con số như “5 DeprecatedInvocation events” để tự xếp P3. Một event có thể tương ứng một call site chạy **hàng triệu lần**, hoặc một library được thực thi trước khi phần lớn ghi nhận JFR bắt đầu. Ưu tiên **business impact, reachability và khả năng fail khi deny**.

### 14.2. Owner theo nhóm công việc

| Nhóm | Trách nhiệm |
|---|---|
| **Application developers** | API deprecations, code Security Manager/Unsafe, policy nghiệp vụ, integration tests. |
| **Library/framework maintainers** | Phiên bản có hỗ trợ JDK 24/25/27, loại unsafe internals, sửa JNI modules. |
| **Platform/DevOps** | JDK vendor/updates, JVM args, container/OS/CPU, image digests, rollback. |
| **Security/PKI** | Threat model thay Security Manager, app/container permissions, CVE/keystore/policy. |
| **Native/driver team** | DLL/SO/ABI, compilation x64/ARM64, HSM/JVMTI, memory safety tests. |
| **QA/SRE** | CI gates, workload coverage, p95/p99, error budget, canary và incident runbook. |

## 15. Kế hoạch CI/CD: static checks + runtime deny + integration tests

### 15.1. Bốn loại kiểm tra, không bỏ sót

```mermaid
flowchart TD
    A["Build artifact đã khóa dependencies"] --> B["Static: SM/Unsafe/JNI scanner"]
    B --> C["Runtime identity: JDK/OS/CPU/flags"]
    C --> D["Deny tests: JNI/FFM và Unsafe"]
    D --> E["App integration: security, native, data, plugin"]
    E --> F["Performance + native RSS + JFR"]
    F --> G["Canary + monitoring + rollback"]
```

**Cảnh báo về CI:** Nếu bật cả hai `deny` và chương trình fail ngay ở lỗi đầu tiên, những code paths về sau **chưa được test**. Hãy sửa lỗi rồi **chạy lại**; khi điều tra, có thể tách hai chế độ `deny` thành hai CI jobs để biết trục nào gây lỗi và bảo đảm error messages không che nhau.

### 15.2. Static audit gate

Một job sau build nên:

1. Tìm **Security Manager enable flags và các API trực tiếp**, ưu tiên sửa các tham chiếu trong runtime artifact.
2. Dùng `jdeprscan --for-removal` để tìm Java SE APIs đã bị deprecated.
3. Dùng `jdeps --jdk-internals` để nhận diện Unsafe/JDK internals.
4. Dùng `jnativescan` để xác định modules/JAR cần quyền native.
5. Kiểm tra **dependency versions** và checksum/SBOM, không lấy thư viện có build riêng x86 32-bit vào image x64.
6. Duy trì danh sách ngoại lệ có owner và thời hạn; không “bỏ qua tất cả” findings mới.

Static scans **không thay thế** integration tests vì có reflection, method handles, bytecode generation, service loaders, dynamic plugins và JNI libraries chỉ load dưới OS cụ thể.

### 15.3. Runtime gates với hai chính sách độc lập

Giả sử JAR có phần JNI/FFM trong **classpath**, một job thử nghiệm có thể dùng:

```bash
# GIẢ ĐỊNH staging và artifact dùng JDK 24+ trên platform hỗ trợ.
java --enable-native-access=ALL-UNNAMED \
  --illegal-native-access=deny \
  --sun-misc-unsafe-memory-access=deny \
  -jar app.jar
```

**Lưu ý:** `ALL-UNNAMED` là **cách cấp rộng** cho ứng dụng classpath. Nếu đã có named module bridge, thay bằng **tên module đó**. Đừng cố chuyển một library có custom classloader sang module path mà không thử service loading/reflection.

Để test chặt hơn, chạy hai lượt độc lập:

```bash
# A. Kiểm tra lỗi native access thiếu quyền; không cấp gì để thu findings.
# Lượt này có thể bị IllegalCallerException theo chủ đích.
java --illegal-native-access=deny -jar app.jar

# B. Khi đã cấp quyền đúng module, kiểm tra Unsafe còn phụ thuộc hay không.
# Cần sửa đường dẫn/flag native của app theo cấu hình thực.
java --enable-native-access=ALL-UNNAMED \
  --illegal-native-access=deny \
  --sun-misc-unsafe-memory-access=deny \
  -jar app.jar
```

Lượt A **dự kiến có thể fail** và được lưu evidence; không coi đó là chỉ số release PASS. Lượt B phải đi qua **all relevant tests**, không chỉ JVM startup. Khi scanner chỉ ra một named module, không cần cấp ALL-UNNAMED cho mọi classpath code.

### 15.4. Phép thử Security Manager

Không viết pipeline “thử bật Security Manager lại” rồi PASS nếu khởi động thành công — đó là điều **JDK 24+ không hỗ trợ**. Thay vào đó:

- **Static gate:** không còn enable flags/cài custom manager từ source/launcher/runtime image.
- **Integration security gate:** plugin hoặc user code **không tin cậy** không thể vượt OS boundaries, đọc secrets hoặc gọi egress endpoint cấm.
- **Process-level checks:** service chạy với user ít quyền, không privileged container, filesystem mounts/ACL và network policy phù hợp.
- **Recovery:** khi worker/plugin crash hoặc bị kill, process chính vẫn xử lý timeout/idempotent retry đúng.

**Nếu chỉ xóa Security Manager để JVM chạy, nhưng chức năng sandbox mất**, gate phải FAIL dù tất cả unit tests nghiệp vụ đều xanh.

### 15.5. Ma trận platform và phiên bản

| Job | JDK | CPU/OS | Bắt buộc kiểm tra |
|---|---|---|---|
| **Baseline legacy** | JDK cũ được vendor còn hỗ trợ (nếu cần) | Platform hiện tại | Logs, GC/latency, workflows, native dependencies, security baseline. |
| **Target x64** | JDK 25 LTS hoặc JDK 27 | Linux x64/Windows x64 được vendor hỗ trợ | Startup, policy deny, JNI x64, OS ACL, performance. |
| **Target ARM64** | JDK target được vendor hỗ trợ | Linux AArch64/macOS AArch64 phù hợp | Native libraries đúng ARM64, ABI, callbacks, performance. |
| **Optional legacy device** | Adapter/process riêng, runtime vendor support | x86 32-bit nếu buộc phải giữ | Security isolation, protocol, support lifecycle, retirement plan. |
| **Cross-version interop** | JDK cũ ↔ JDK mới | Có thể khác OS/CPU | Data format/versioning, TLS/identity, message protocol, certificate rotation. |

**Không lấy kết quả QEMU/emulated runner làm performance benchmark đại diện phần cứng thật.** Emulation có thể giúp xây image hoặc chạy một số smoke tests, nhưng capacity planning và native ABI phải kiểm chứng trên environment phù hợp với production.

### 15.6. Tách build Java và native

```text
Source Java ── javac --release 24 ──> Java bytecode JAR
                                  │
Native C/C++ ── x64 toolchain ────┴──> package Linux x64 + libfoo.so x86-64
             ├─ ARM64 toolchain ──┴──> package Linux ARM64 + libfoo.so AArch64
             └─ Windows x64 tools ┴──> package Windows x64 + foo.dll AMD64
```

`javac --release 24` **không biên dịch native library**; nó đặt source/API/bytecode target. `jlink` image chứa JVM native binaries và **không portable giữa OS/CPU**. `jpackage` native installer phải được tạo trên platform phù hợp theo tài liệu công cụ. OCI multi-architecture image phải đóng gói **đúng variant native**, không chỉ có manifest label.

## 16. Kế hoạch chuyển đổi theo giai đoạn

### Pha 0 — Inventory và bằng chứng

1. Lấy danh sách **mọi services, jobs, plugins và agents** đang dùng JVM, ghi vendor/update/OS/architecture.
2. Lưu **launcher arguments thật** sau khi redact secrets, gồm flags của container, systemd, Helm, framework, buildpack, `JDK_JAVA_OPTIONS`.
3. Xác nhận có dependency nào bật Security Manager hoặc dựa vào `java.policy`/`doPrivileged` để **bảo vệ tài nguyên**, không chỉ để tương thích.
4. Quét Unsafe/JNI bằng static tools, lấy warning/JFR và native binaries inventory.
5. Chọn target JDK **trên architecture được vendor hỗ trợ**, có security patch policy và đúng yêu cầu sản phẩm.

### Pha 1 — Fix blockers và hardening

1. **P0 Security Manager:** thay sandbox in-process bằng process/OS isolation, kiểm thử negative security cases.
2. **P0 platform:** thay Windows/Linux x86 32-bit HotSpot bằng x64/ARM64 hoặc adapter riêng; lấy JNI/driver builds phù hợp.
3. Nâng native library/frameworks, cấp native access **hẹp** và thử `deny`.
4. Thay direct Unsafe usage bằng `VarHandle`/FFM hoặc nâng dependency, regression concurrency tests.
5. Cập nhật policies/CI để ngăn cờ và dependency legacy quay lại.

### Pha 2 — Kiểm thử trên JVM mới

1. Chạy **artifact cũ trên JVM đích** nếu bytecode/API đủ tương thích; từ đó so baseline.
2. Chạy static scanners và **integration test** ở cả hai chế độ `deny`; thêm negative security tests.
3. Kiểm tra native libraries, OS/CPU ABI, memory layouts, callbacks và lỗi `UnsatisfiedLinkError`.
4. Chạy JFR từ startup, logs/metrics và **test các paths lazy-loaded** (batch, startup hooks, plugins, optional modules).
5. Benchmark startup, throughput, latency p95/p99, RSS, GC, allocation rate; phân biệt thay đổi JDK với thay đổi OS/GC/native driver.

### Pha 3 — Canary và rollback

1. Triển khai có giới hạn theo nhóm instance/khu vực/platform, giữ **image digest và cấu hình flags chính xác**.
2. Theo dõi warning JNI/Unsafe, exceptions, native crashes, heap/RSS, latency/error budget và chính sách OS isolation.
3. Đặt **điều kiện rollback**: security boundary không đạt, startup fail, JNI crashes, business correctness sai, SLO giảm quá ngưỡng.
4. Rollback **cả JVM image, native libraries, module flags và data/schema version** nếu cần, không chỉ sửa một biến môi trường.
5. Sau cutover, xóa cờ Security Manager, tập dependencies 32-bit và APIs deprecated khỏi các paths sản phẩm không còn sử dụng.

### 16.1. Lưu ý các thay đổi JVM khác khi so kết quả

Khi so JDK 21/23 với JDK 24/27, những yếu tố **ngoài bốn trục** cũng có thể ảnh hưởng benchmark:

- **JDK 24:** ZGC chỉ còn generational (JEP 490), cải tiến AOT/Class-File API/virtual threads; cần kiểm tra default GC và JVM flags.
- **JDK 25–27:** nhiều cải tiến JIT/GC/runtime, default collector có thể khác. **JDK 27 chọn G1 mặc định** nếu không chỉ định GC theo [JEP 523](https://openjdk.org/jeps/523).
- **JDK 27:** Compact Object Headers được dùng mặc định trong HotSpot theo [JEP 534](https://openjdk.org/jeps/534), có thể tác động heap footprint; không gán mọi khác biệt RAM chỉ cho CPU 32→64-bit.
- **Mật mã/TLS:** CA roots, crypto policy, providers và hỗ trợ hybrid TLS 1.3 có thể thay đổi theo vendor/update; không tắt validation để “cứu” test.

Vì vậy **đừng quy mọi regression cho JEP 486/472/498 hoặc x64 transition** nếu cùng lúc đổi nhiều cấu hình. Cần giữ log các biến đã thay đổi.

## 17. Tình huống thực tế tổng hợp

### 17.1. Case A — Plugin system dùng Security Manager

**Trước:** ứng dụng cho chạy plugin Java bytecode tải từ khách hàng trong cùng JVM, dùng `java.policy` để chặn file/socket access.

**Sau đổi JDK 24+:** launcher cũ có thể không khởi động; nếu bỏ cờ manager, plugin vẫn chạy nhưng **không còn ranh giới sandbox**.

**Quyết định đúng:** tách plugin ra process/container có OS-level resource/network ACL; giao tiếp qua API xác thực với timeout/rate limits. Thêm test plugin cố đọc secret/host filesystem và gọi egress cấm, phải bị từ chối. Đây là **P0**, không giải quyết bằng `--add-opens` hoặc `--enable-native-access`.

### 17.2. Case B — Server chạy được nhưng JNI warning từ driver

**Trước:** `com.acme.api` gọi `com.vendor.nativebridge`; bridge mới thực hiện `System.loadLibrary`.

**Sau đổi JDK 24+:** warning native access; dưới `--illegal-native-access=deny`, `IllegalCallerException`.

**Quyết định đúng:** tìm module thật (qua `jnativescan`/runtime logs) và cấp **`--enable-native-access=com.vendor.nativebridge`**, không cấp bừa module main. Kiểm tra JAR/module path, library path, ABI, native library bản x64/ARM64 và test trên đúng OS. Quyền có rồi nhưng library không tồn tại vẫn **`UnsatisfiedLinkError`**.

### 17.3. Case C — Unsafe library chỉ xuất hiện dưới tải

**Trước:** thư viện queue cũ dùng `sun.misc.Unsafe::objectFieldOffset`; các unit tests thường không chạm code path.

**Sau đổi JDK 24+:** startup có thể không warning, nhưng khi batch chạy sẽ in warning; `--sun-misc-unsafe-memory-access=deny` làm task fail với `UnsupportedOperationException`.

**Quyết định đúng:** nâng phiên bản queue library có hỗ trợ VarHandle, phân tích transitive dependency, thêm concurrency tests và load test. Không chọn `allow` làm biện pháp lâu dài. Dùng JFR từ startup cùng `debug` có giới hạn để xác định call sites, **không lấy số JFR events làm tần suất**.

### 17.4. Case D — JDK mới và DLL x86

**Trước:** Windows 32-bit service nạp `codec.dll` x86 32-bit.

**Sau:** chuyển lên Windows x64 với JDK 25/27 và giữ file DLL cũ; JVM x64 báo lỗi native load.

**Quyết định đúng:** lấy **codec DLL x64 được vendor hỗ trợ**, kiểm tra transitive dependencies và calling convention; nếu không có, tách codec trong process riêng và giao tiếp IPC, hoặc thay driver/phần cứng. **WoW64 không cho JVM x64 load DLL x86 trong cùng process**. Lỗi này không được sửa bằng `--enable-native-access=ALL-UNNAMED`.

### 17.5. Case E — Cả ba cảnh báo trong một startup

App cũ có `-Djava.security.manager=allow`, một JNI compression library và một Unsafe-based serializer.

**Thứ tự xử lý:**

1. Gỡ blocker Security Manager **sau khi đã thiết kế thay thế security boundary** nếu cần.
2. Chạy ứng dụng với policy native `warn` để tìm module JNI rồi chuyển sang `deny` với quyền đúng.
3. Phân tích `Unsafe` warning/JFR và nâng serializer; kiểm tra với Unsafe `deny`.
4. Chạy end-to-end trên x64/ARM64, xác minh native binary và dữ liệu.
5. Lặp kiểm thử toàn bộ sau mỗi fix vì lỗi sớm có thể **che** các lỗi còn lại.

## 18. Bảng chẩn đoán lỗi hay gặp

| Lỗi / dấu hiệu | Phân loại | Hành động |
|---|---|---|
| `A command line option has attempted to allow or enable the Security Manager` | Security Manager disabled. | Bỏ flag, audit threat model và thay bảo vệ. |
| `Setting a Security Manager is not supported` | Code cài manager trên JDK 24+. | Gỡ API/cập nhật thư viện, không bắt rồi bỏ lỗi. |
| `System.getSecurityManager() == null` nhưng sandbox test vẫn PASS | Sandbox test thiếu negative assertions. | Thử đọc file/egress bị cấm **bằng plugin không tin cậy** và xác nhận OS chặn. |
| `WARNING ... Use --enable-native-access=...` | JNI/FFM module thiếu permission. | Xác định module thực hiện restricted call, cấp hẹp. |
| `IllegalCallerException` khi native `deny` | Restricted method bị từ chối. | Xem `jnativescan` và module graph. |
| `UnsatisfiedLinkError: no foo in java.library.path` | Không tìm đúng native file/path, không nhất thiết do permission. | Kiểm tra library path, packaging, OS dependencies. |
| `UnsatisfiedLinkError: wrong ELF class: ELFCLASS32` | ELF32 được nạp vào JVM 64-bit. | Dùng ELF64 đúng ISA/ABI, sửa packaging. |
| `Can't load IA 32-bit .dll on a AMD 64-bit platform` | Windows x86 DLL không tương thích JVM x64. | Cung cấp DLL x64 hoặc tách process. |
| `WARNING ... sun.misc.Unsafe ...` | JEP 498, unsupported memory access. | Tìm caller, nâng dependency, chuyển VarHandle/FFM. |
| `UnsupportedOperationException` với Unsafe `deny` | Memory-access method deprecated bị từ chối. | Thay code/lib; không dùng native access flag thay thế. |
| `jdeps` không tìm nhưng production warn | Reflection, bytecode generation, plugin chỉ chạy ở production. | Thêm JFR/debug/feature coverage, artifact parity. |
| JFR `DeprecatedInvocation` rỗng khi attach muộn | Recording không bật từ startup hoặc path đã resolve. | Thu JFR từ JVM startup, dùng scan/static log. |
| `jnativescan` trả `ALL-UNNAMED` | Code classpath có khả năng dùng JNI/FFM. | Quyết định cấp rộng tạm hoặc đưa library lên module path, test compatibility. |
| JDK 27 không có x86 32-bit HotSpot binary | JEP 503 đã xóa port ở JDK 25. | Lựa chọn vendor-certified x64/ARM64 hoặc ngoại lệ Zero. |
| `UnsupportedClassVersionError` | Bytecode được compile cho JDK mới hơn runtime. | Chỉnh `--release` hoặc runtime, **khác lỗi x86 32-bit**. |
| Crash ở JNI callback, file native đúng bitness | ABI/signature/layout/lifetime sai hoặc native bug. | Native sanitizers, symbols/headers, thread-lifetime tests, vendor fix. |
| Performance giảm sau nâng JDK + đổi CPU | Nhiều biến thay đổi: JIT, GC, OS, native drivers. | Benchmark có kiểm soát, giữ metrics/baseline. |

## 19. Checklist chuẩn bị merge và triển khai

```text
[ ] Ghi JDK vendor/update, target JDK 24/25/27, OS/CPU và image digest.
[ ] Biết cờ nào đến từ start.sh, systemd, Helm, env, buildpack và agent.
[ ] Xóa Security Manager enable flags / java.policy assumptions.
[ ] Nếu dùng SM như sandbox, đã thay ranh giới bằng OS/process isolation.
[ ] Có negative tests chứng minh plugin không thể đọc secrets/egress cấm.
[ ] Đã dùng jdeprscan cho deprecated Java SE APIs.
[ ] Đã dùng jdeps --jdk-internals và kiểm tra transitive dependencies.
[ ] Đã dùng jnativescan để kiểm kê JNI/FFM restricted calls.
[ ] Xác định named module/unnamed module trực tiếp dùng JNI/FFM.
[ ] Cấp --enable-native-access hẹp, không dùng allow che warning.
[ ] Chạy --illegal-native-access=deny trong integration tests.
[ ] Thu JFR từ JVM startup khi điều tra Unsafe; không lấy event count làm calls.
[ ] Chạy --sun-misc-unsafe-memory-access=deny trên workflows quan trọng.
[ ] Đã nâng dependency Unsafe hoặc thay bằng VarHandle/FFM.
[ ] Đã kiểm thử memory ordering, concurrent correctness và lifetime.
[ ] Đã chọn JDK binary/OS/CPU được nhà cung cấp hỗ trợ.
[ ] Không còn dựa vào HotSpot x86 32-bit sau JDK25/JEP503.
[ ] DLL/SO/agent/HSM binary được xác minh x64/ARM64 đúng ABI.
[ ] Kiểm tra data serialization/protocol khi thay pointer width/endianness.
[ ] Build Java bytecode và native binaries theo target độc lập.
[ ] jlink/jpackage/OCI image có đúng platform variant.
[ ] Có CI matrix startup, security negative tests, JNI/FFM, Unsafe, data.
[ ] Canary có p95/p99, CPU/RSS/GC, startup, native crash/error alerts.
[ ] Có owner, risk priority, acceptance tests, rollback và deadline.
```

### 19.1. Tiêu chí kỹ thuật đủ để báo “Ready”

| Hạng mục | Điều kiện PASS |
|---|---|
| **Security model** | Không còn Security Manager dependency làm sandbox; kiểm thử OS/process boundaries đạt. |
| **Native integrity** | Cấp quyền đúng module; chạy `--illegal-native-access=deny` qua các flows dùng JNI/FFM. |
| **Unsafe cleanup** | Không còn active unsupported memory methods trong paths được test; `--sun-misc-unsafe-memory-access=deny` PASS. |
| **Platform support** | JDK vendor/OS/CPU nằm trong ma trận hỗ trợ, native binaries/ABI đúng. |
| **Data correctness** | Serialization, persistence, protocol và concurrency tests đạt trên runtime mới. |
| **Performance** | Latency p95/p99, throughput, memory và crash-free đạt SLO. |
| **Operations** | Có logs/JFR, CI guardrails, canary, rollback và security patch policy. |

### 19.2. Những dấu hiệu chưa đủ để nói hoàn tất

- **“JDK mới đã in số version”**: chưa kiểm tra app, ABI hay security restrictions.
- **“Đã bỏ Security Manager flag và app start”**: chưa chứng minh sandbox không bị bypass.
- **“Không có JNI warning nữa”**: có thể do dùng `allow`, chưa chạy JNI path hoặc đã cấp `ALL-UNNAMED` quá rộng.
- **“JFR không có DeprecatedInvocation event”**: có thể recording bắt đầu muộn hoặc code path chưa chạy.
- **“Thấy JVM x64”**: chưa chứng minh native DLL/SO, HSM, agent đúng ISA/ABI.
- **“Unit tests PASS”**: không chứng minh mTLS, native plugins, concurrent data structures và business flows ở production.

## 20. Bài tập tình huống và câu hỏi phỏng vấn

**Bài 1 — Timeline chính xác:** Giải thích khác nhau giữa JEP 486/JDK 24, JEP 472/JDK 24, JEP 498/JDK 24, JEP 479/501/JDK 24 và JEP 503/JDK 25. Hãy nêu thay đổi nào **đã bị vô hiệu hóa**, thay đổi nào **cảnh báo mặc định**, và thay đổi nào **đã bị loại bỏ**.

**Bài 2 — Security Manager:** Một app dùng `-Djava.security.manager=allow` và `java.policy`. Vì sao gỡ flag rồi cho chạy mọi plugin trong cùng process là rủi ro? Đề xuất OS/process sandbox cùng negative tests.

**Bài 3 — JNI module:** `com.acme.api` gọi wrapper trong `com.vendor.codec`, wrapper gọi `System.loadLibrary`. Khi chạy native `deny`, module nào cần `--enable-native-access`? Vì sao chỉ cấp cho app main có thể không đủ?

**Bài 4 — JNI vs ABI:** Service x64 đã cấp `ALL-UNNAMED` nhưng vẫn báo `wrong ELF class: ELFCLASS32`. Vì sao? Liệt kê các bước kiểm tra file ELF, CPU ISA, transitive dependencies và ABI.

**Bài 5 — Unsafe warning:** App chỉ có một warning nhưng thư viện queue phục vụ hàng triệu requests. Tại sao không thể dùng số warning/JFR event để xếp vấn đề là P3?

**Bài 6 — CI deny:** Thiết kế hai CI jobs: một chạy native `deny` và một chạy Unsafe `deny`, có những integration tests nào để tránh âm tính giả?

**Bài 7 — API thay thế:** Hãy nêu điểm khác giữa `VarHandle.getAndAdd` với `get` rồi `set` không atomic, và giữa `Arena.allocate` với raw address management của Unsafe.

**Bài 8 — Runtime audit:** Chạy `MigrationRuntimeAudit` trên JDK 24 và JDK 27; báo cáo `java.vm.vendor`, `os.arch`, native address width và native access status. Vì sao output này **chưa đủ chứng minh** thư viện codec JNI chạy được?

**Bài 9 — Mixed classpath/module path:** Một ứng dụng có named module JNI bridge nhưng thư viện khác trên classpath cũng dùng FFM restricted method. Đề xuất CLI cấp đúng quyền cho cả hai phần và cách kiểm tra bằng `jnativescan`/`deny`.

**Bài 10 — Security lỗ hổng sau “fix”:** Developer bắt `UnsupportedOperationException` của `System.setSecurityManager` rồi bỏ qua để startup tiếp. Đây là bug ở tầng gì và cần những acceptance criteria nào?

**Bài 11 — Legacy device:** Một thiết bị công nghiệp có driver chỉ chạy Windows x86 32-bit. Đưa ra hai giải pháp: thay driver/hardware hoặc adapter process 32-bit + Java service x64. So sánh bảo mật, latency, vòng đời và rollback.

**Bài 12 — Dependency không còn support:** App có hai phiên bản shaded `Unsafe` helper; `jdeps` chỉ báo một bản. Bạn sẽ xác minh transitive/shaded artifact và runtime loading thế nào?

**Bài 13 — Chọn JDK:** Nhóm cần vòng đời hỗ trợ dài và muốn chuyển Java 21 lên JDK 25 LTS; nhóm khác chọn JDK 27 để dùng tính năng mới. Những câu hỏi nào về vendor, OS/CPU, framework support, release cadence và security updates cần đặt ra?

**Bài 14 — Performance:** Nâng từ JVM 32-bit lên JDK 27 x64 thấy RSS tăng nhưng p99 giảm. Vì sao không thể quy chênh lệch chỉ cho độ rộng pointer? Hãy nêu biến JIT, GC, object headers, workload, CPU và native libraries.

**Bài 15 — Review PR:** Một PR gỡ flag Security Manager, thêm `--enable-native-access=ALL-UNNAMED` và `--sun-misc-unsafe-memory-access=allow`, không đổi thư viện. Hãy đánh giá ba thay đổi này theo least privilege và lộ trình tương thích.

## 21. Tóm tắt quyết định cho hệ thống hiện hành

Đối với Java 24 và các JDK mới được sử dụng năm 2026, **không nên chỉ hỏi “code Java có tương thích bytecode hay không?”**. Bốn trục quan trọng cần đánh giá đồng thời:

1. **Security Manager:** **vĩnh viễn không thể bật** từ JDK 24. Không tiếp tục dùng `java.policy`/`System.setSecurityManager` để sandbox; thay bằng isolation process/container/OS **được kiểm chứng bằng negative security tests**.
2. **JNI/FFM:** vẫn có thể dùng nhưng restricted native operations cần quyền **theo đúng module**. JDK 27 **mặc định warn**, nhưng nên **chủ động kiểm thử `--illegal-native-access=deny`**; named module là cách hạn chế cấp quyền hơn `ALL-UNNAMED`.
3. **Unsafe:** `sun.misc.Unsafe` memory-access methods đã deprecated for removal và **cảnh báo từ JDK 24**, không phải đã bị xóa hết ở JDK 27. Thay code/libs bằng **`VarHandle`/FFM** và chạy **`--sun-misc-unsafe-memory-access=deny`** trong CI.
4. **Nền tảng:** JDK 24 xóa Windows x86 32-bit HotSpot và deprecate Linux 32-bit port; **JDK 25/JEP 503 đã xóa nốt HotSpot x86 32-bit**. Chọn x64/ARM64 **được vendor chứng nhận**, cung cấp native libraries/agents phù hợp và test ABI thực tế.

Một kế hoạch hoàn thành cần có **inventory, evidence, risk prioritization, tests, security boundary, platform support, performance baseline, rollout/rollback**. Bản nâng cấp chỉ thật sự “xong” khi các controls bảo mật và luồng nghiệp vụ đạt mục tiêu trên **đúng JDK build + đúng OS/CPU + đúng artifact**.

## 22. Tài liệu chính thức và nguồn đối chiếu

1. [OpenJDK — JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — JDK 24, bỏ khả năng enable/cài Security Manager.
2. [Oracle JDK 27 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html) — startup error, `System.setSecurityManager`, behavior các APIs, `java.policy`, giải pháp migration.
3. [OpenJDK — JEP 411: Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411) — bối cảnh deprecation từ JDK 17, **chỉ để hiểu lịch sử**.
4. [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — JDK 24, cảnh báo loading/binding và native privilege.
5. [Oracle JDK 27 — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html) — `--enable-native-access`, named modules, `ALL-UNNAMED`, policy `deny`.
6. [Oracle JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — xác nhận **native access `warn` mặc định** và **Unsafe `warn` mặc định** ở JDK 27, cú pháp các tùy chọn.
7. [OpenJDK — JEP 498: Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) — warning/runtime policy từ JDK 24.
8. [OpenJDK — JEP 471: Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471) — danh mục memory-access methods và thay thế.
9. [OpenJDK — JEP 193: Variable Handles](https://openjdk.org/jeps/193) và [Oracle `VarHandle` API JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — thao tác atomic/field/array chuẩn.
10. [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM chuẩn từ JDK 22; [Oracle `MemorySegment`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html) và [`Arena`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html).
11. [OpenJDK — JEP 479: Remove the Windows 32-bit x86 Port](https://openjdk.org/jeps/479) và [JEP 501: Deprecate the 32-bit x86 Port for Removal](https://openjdk.org/jeps/501) — hai thay đổi **khác nhau** của JDK 24.
12. [OpenJDK — JEP 503: Remove the 32-bit x86 Port](https://openjdk.org/jeps/503) — xóa cổng HotSpot x86 32-bit JDK 25.
13. [Red Hat — OpenJDK/Temurin 25 Deprecated and Unsupported Capabilities](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk-temurin25-deprecated-unsupported-features) — xác nhận trạng thái 32-bit ports và giới hạn Zero.
14. [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — tổng quan JEP 486/472/498 và các thay đổi quan trọng.
15. [Oracle — Preparing for Migration, JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html) — chạy artifact trước biên dịch lại, nâng third-party libraries, dùng `jdeps`, lặp lại kiểm thử.
16. [Oracle — Migrating from JDK 8 to Later JDK Releases, JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html) — Security Manager, JNI, `Unsafe`, module encapsulation và lộ trình code migration.
17. [Oracle JDK 27 — `jdeps` Tool](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html), [`jdeprscan` Tool](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html), [`jnativescan` Tool](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jnativescan.html) — quét static dependencies/API/native use.
18. [Oracle JDK 27 — `jcmd`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html), [`jfr`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html) — chẩn đoán runtime và recordings.
19. [Oracle JDK 27 — JFR `jdk.DeprecatedInvocation`](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html) và [Erik Gahlin (OpenJDK) — Deprecated Event](https://egahlin.github.io/2024/05/31/deprecated-event.html) — ý nghĩa và giới hạn dữ liệu JFR.
20. [Oracle JDK 27 — jlink](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html), [jpackage](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html) — đóng gói runtime/installer theo platform.
21. [Oracle JDK 27 — Certified System Configurations](https://www.oracle.com/java/technologies/javase/products-doc-jdk27certconfig.html) — xác minh vendor/OS/CPU được chứng nhận.
22. [OpenJDK — JEP 523: G1 Default Garbage Collector](https://openjdk.org/jeps/523) và [JEP 534: Compact Object Headers by Default](https://openjdk.org/jeps/534) — thay đổi JVM JDK 27 ảnh hưởng benchmark nâng cấp.
23. [Inside.java — JDK 24 Restricted Native Access](https://inside.java/2024/12/09/quality-heads-up/) — hướng chuẩn bị với `--illegal-native-access=deny` và `jnativescan`.
24. [Oracle — JDK 27 Security Developer's Guide](https://docs.oracle.com/en/java/javase/27/security/) — các security controls còn được hỗ trợ.

> **Giới hạn triển khai:** Lệnh, JAR, tên module, thư viện native và đường dẫn trong bài đều là ví dụ cho môi trường được phép kiểm tra; không chứa credential thật. Những ví dụ `deny` được thiết kế có thể **chủ động gây lỗi** để tìm rủi ro; không chạy lần đầu trên production không có rollback. Đây là **bước viết nội dung STEP 4**, **chưa** thay thế vòng Content QA chuyên môn STEP 6, build/benchmark hoặc kiểm thử security isolation trên hệ thống thật.
