# Kiểm tra tương thích bytecode, thư viện, module và mã native khi đổi JDK

## 1. Vì sao nâng JDK cần kiểm tra nhiều lớp?

Đổi JDK không chỉ là thay đường dẫn java. Một ứng dụng Java có thể phụ thuộc vào định dạng bytecode, API của nền tảng, thư viện bên thứ ba, module system, hành vi runtime, security provider, Java agent và thư viện native. Một thay đổi ở bất kỳ lớp nào cũng có thể làm ứng dụng không khởi động, lỗi ở một code path hiếm gặp hoặc chạy được nhưng cho kết quả hay hiệu năng khác.

Một lần nâng JDK an toàn cần trả lời bốn câu hỏi:

1. **Bytecode có được JVM mới chấp nhận không?** Class file được biên dịch bằng JDK mới có thể không chạy trên JDK cũ hơn.
2. **API và dependency có còn tương thích không?** Ứng dụng có thể gọi API bị deprecated, removed, encapsulated hoặc thay đổi hành vi.
3. **Module và class loading có còn đúng không?** JPMS, reflection, service provider, classpath và custom class loader có thể làm thay đổi khả năng truy cập lớp.
4. **Native code và môi trường có tương thích không?** JNI/FFM, ABI, OS, CPU architecture và native library có thể làm process lỗi ngay khi load.

Trong phạm vi RUNTIME_JVM_RUNTIME, các vấn đề này cần được kiểm tra cùng startup, class loading, JIT, thread và memory behavior. Mục tiêu là tìm lỗi sớm, đo ảnh hưởng runtime và có đường rollout/rollback rõ ràng.

## 2. Các loại tương thích cần phân biệt

| Loại tương thích | Câu hỏi chính | Ví dụ lỗi |
|---|---|---|
| Source compatibility | Source có biên dịch được với compiler mới không? | API đổi chữ ký, keyword hoặc overload resolution thay đổi |
| Binary compatibility | Class đã biên dịch có liên kết và chạy được không? | NoSuchMethodError, NoSuchFieldError, AbstractMethodError |
| Class-file compatibility | JVM có đọc được version/format class file không? | UnsupportedClassVersionError |
| API compatibility | API JDK/thư viện còn tồn tại và accessible không? | NoClassDefFoundError, IllegalAccessError |
| Behavioral compatibility | Chương trình có giữ cùng kết quả và semantics không? | Charset, locale, TLS hoặc thời gian xử lý thay đổi |
| Module compatibility | Module có đọc, export, open và resolve đúng không? | FindException, InaccessibleObjectException |
| Native compatibility | Native binary có load và gọi được không? | UnsatisfiedLinkError, symbol/ABI mismatch |
| Operational compatibility | Logging, agent, monitoring, GC và deploy có hoạt động không? | Agent không instrument được class, thiếu tool diagnostics |

Một ứng dụng có thể vượt qua source compilation nhưng vẫn lỗi binary hoặc behavioral compatibility. Vì vậy, chỉ chạy build trên JDK mới là chưa đủ.

## 3. Tương thích bytecode và class-file version

Java compiler chuyển source thành class file chứa bytecode. Class file có major version; JVM kiểm tra version trước khi định nghĩa lớp. Một JVM thường chạy được class file từ phiên bản Java cũ hơn trong phạm vi hỗ trợ, nhưng không chạy được class file được tạo bởi phiên bản mới hơn nếu JVM chưa hỗ trợ format đó.

Ví dụ, nếu một dependency được build bằng JDK mới hơn target runtime, ứng dụng có thể ném:

~~~text
java.lang.UnsupportedClassVersionError:
... has been compiled by a more recent version of the Java Runtime
~~~

Lỗi có thể xuất hiện khi class được load, không nhất thiết ngay lúc process khởi động. Vì thế, một smoke test chỉ đi qua main path có thể không phát hiện dependency không tương thích được dùng ở endpoint hoặc plugin khác.

### 3.1. Phân biệt compiler JDK và target runtime

Một dự án có thể dùng JDK mới để compile nhưng tạo bytecode và chỉ sử dụng API phù hợp với một phiên bản Java thấp hơn.

Với javac, tùy chọn --release là cách thông thường để chọn phiên bản Java mục tiêu:

~~~bash
javac --release 17 -d out src/com/example/Main.java
~~~

Với Maven Compiler Plugin, cấu hình release thường được dùng thay cho việc đặt riêng source và target:

~~~xml
<properties>
  <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

Với Gradle Java toolchain và compiler options có thể khóa JDK dùng build và release target. Cú pháp cụ thể tùy phiên bản Gradle:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

Ví dụ trên dùng JDK 21 để compile nhưng phát hành bytecode/API target Java 17. Hãy kiểm tra plugin/build tool hỗ trợ cấu hình này như thế nào.

### 3.2. Vì sao source và target riêng lẻ chưa đủ?

Source chọn mức ngôn ngữ source; target chọn mức class-file output. Chúng không luôn giới hạn tập API JDK mà code có thể gọi. Nếu compile bằng JDK mới với target cũ nhưng gọi API chỉ tồn tại ở JDK mới, class có thể được tạo nhưng lỗi khi chạy trên JDK mục tiêu.

Release kết hợp kiểm tra ngôn ngữ, target bytecode và API nền tảng tương ứng với release đã chọn. Nó không kiểm tra đầy đủ binary compatibility của mọi thư viện bên thứ ba; dependency vẫn cần được kiểm tra riêng.

### 3.3. Kiểm tra class-file version

Dùng javap để xem major version và metadata:

~~~bash
javap -verbose -classpath app.jar com.example.Main
~~~

Trong output, tìm dòng major version. Có thể dùng jar tf để liệt kê class trong JAR, sau đó kiểm tra các lớp quan trọng hoặc viết bước CI để rà soát class-file version của dependency.

Không nên chỉ kiểm tra class chính. Một JAR có thể chứa nhiều class được biên dịch bằng toolchain khác nhau, đặc biệt khi dependency được đóng gói hoặc shaded.

## 4. Kiểm tra API JDK và dependency bên thứ ba

Nâng JDK có thể làm lộ ra dependency vào API đã bị deprecated, removed, thay đổi visibility hoặc không còn được cung cấp bởi runtime image.

### 4.1. API công khai và API nội bộ

Ưu tiên API Java SE/JDK được tài liệu hóa và hỗ trợ. Tránh phụ thuộc vào package nội bộ như sun.*, com.sun.* hoặc class implementation không được cam kết tương thích.

API nội bộ có thể thay đổi hoặc bị encapsulate khi JDK tiến hóa. Một ứng dụng từng chạy được nhờ truy cập nội bộ có thể gặp:

- IllegalAccessError khi bytecode truy cập thành viên không còn accessible.
- InaccessibleObjectException khi reflection cố mở thành viên không được mở.
- NoClassDefFoundError hoặc NoSuchMethodError nếu class/member không còn tồn tại.

Các tùy chọn như --add-exports và --add-opens có thể hỗ trợ migration trong một số trường hợp:

~~~bash
java --add-exports java.base/sun.nio.ch=ALL-UNNAMED \
     --add-opens java.base/java.lang=ALL-UNNAMED \
     -jar app.jar
~~~

--add-exports điều chỉnh khả năng truy cập type/member công khai của package được export; --add-opens cho phép deep reflection vào package được mở. Chúng không khôi phục một API đã bị xóa và không nên trở thành giải pháp lâu dài mặc định. Ghi lại từng flag, dependency cần nó và kế hoạch loại bỏ.

### 4.2. Công cụ rà soát API nội bộ

jdeps có thể phát hiện dependency vào JDK internal APIs:

~~~bash
jdeps --jdk-internals app.jar
~~~

Chạy trên cả artifact ứng dụng và dependency quan trọng. Kết quả giúp xác định package nội bộ được tham chiếu trực tiếp; reflection theo tên chuỗi hoặc code tải động có thể không được phát hiện đầy đủ.

jdeprscan rà soát việc sử dụng API deprecated trong class file:

~~~bash
jdeprscan --release 21 app.jar
~~~

Thay 21 bằng release mục tiêu. Công cụ này hỗ trợ tìm API deprecated, nhưng không thay thế kiểm thử runtime hoặc đánh giá API đã bị xóa/behavior đã đổi.

### 4.3. Dependency graph

Xem dependency tree của build tool để tìm:

- Thư viện trùng phiên bản hoặc bị override.
- Dependency kéo theo API cũ.
- Dependency không còn được maintain.
- JAR chỉ được dùng ở runtime nhưng thiếu trong compile classpath.
- Plugin, annotation processor hoặc agent có yêu cầu JDK riêng.

Với Maven:

~~~bash
mvn dependency:tree
~~~

Với Gradle:

~~~bash
./gradlew dependencies
~~~

Kiểm tra runtime configuration tương ứng, không chỉ compile configuration. Dependency tree là bằng chứng về đồ thị dependency do build tool nhận diện; class loader tùy chỉnh hoặc thư viện tải từ bên ngoài có thể nằm ngoài đồ thị đó.

## 5. Multi-release JAR và lựa chọn implementation theo JDK

Một multi-release JAR có thể chứa implementation khác nhau cho các phiên bản Java khác nhau trong cấu trúc META-INF/versions/<N>/. JVM phù hợp sẽ chọn class tương ứng với runtime version theo quy tắc multi-release JAR.

Điều này có thể giúp thư viện dùng API mới hơn trên JDK mới trong khi giữ implementation tương thích cho runtime cũ. Tuy nhiên:

- Manifest phải khai báo multi-release JAR.
- Class trong từng versioned directory cần được build đúng target.
- Implementation mới và cũ phải giữ contract tương thích.
- Dependency được gọi bởi implementation mới cũng phải có mặt.
- Kiểm thử phải chạy trên từng JDK được hỗ trợ.

Có thể yêu cầu jdeps phân tích nội dung multi-release theo một release cụ thể:

~~~bash
jdeps --multi-release 21 --print-module-deps library.jar
~~~

Chọn đúng release khi phân tích. Đừng giả định JAR chạy trên JDK 21 sẽ luôn dùng class nằm ở thư mục versioned 21; điều đó phụ thuộc cấu trúc JAR và điều kiện runtime.

## 6. Module system và khả năng truy cập

JPMS chia ứng dụng thành module có tên, dependency và ranh giới truy cập. Khi đổi JDK, module resolution và strong encapsulation có thể làm lộ dependency trước đây hoạt động nhờ classpath hoặc truy cập nội bộ.

### 6.1. Classpath và module path

Class trên classpath thường thuộc unnamed module của class loader tương ứng. Class trên module path có thể thuộc named module với yêu cầu đọc/export/open rõ ràng.

Một ứng dụng chuyển từ classpath sang module path có thể gặp:

- Module không tìm thấy hoặc không resolve được.
- Split package giữa nhiều module.
- Package không được export cho consumer.
- Reflection cần package được open.
- Service provider không được khai báo hoặc không được tìm thấy.

Không nên chuyển toàn bộ ứng dụng sang module path cùng lúc với nâng JDK nếu chưa có kiểm thử riêng. Có thể tách hai thay đổi để khoanh vùng lỗi.

### 6.2. exports, opens và requires

Trong module-info.java:

~~~java
module com.example.orders {
    requires java.sql;
    requires java.logging;

    exports com.example.orders.api;
    opens com.example.orders.model to com.example.json;
}
~~~

- requires khai báo module dependency.
- exports cho phép module khác truy cập các public type trong package.
- opens cho phép deep reflection trong phạm vi được chỉ định.

Không nên mở toàn bộ package cho mọi module nếu chỉ một framework cần reflection vào một số model. Mở rộng quá mức làm giảm ranh giới encapsulation.

### 6.3. ServiceLoader và provider

Ứng dụng có thể tìm provider qua ServiceLoader. Trong named module, provider có thể được khai báo bằng provides ... with ...; consumer khai báo uses.

Ví dụ:

~~~java
module com.example.orders {
    uses com.example.payment.PaymentProvider;
}
~~~

Nếu provider không được resolve hoặc service descriptor không nằm trong artifact/runtime image, ứng dụng có thể không tìm thấy implementation. Kiểm thử provider trên đúng JDK, classpath/module path và packaging cuối cùng.

## 7. Thay đổi hành vi runtime

Ngay cả khi bytecode và API đều tương thích, kết quả vận hành vẫn có thể thay đổi do JDK cập nhật behavior, default hoặc dữ liệu nền tảng.

Các nhóm cần kiểm tra:

- Charset mặc định và encoding khi đọc/ghi file.
- Locale, timezone database, định dạng ngày giờ và collation.
- TLS protocol, cipher suite, certificate validation và security provider.
- Default GC, ergonomics, heap sizing và container awareness.
- Thread scheduling, virtual thread behavior nếu ứng dụng dùng.
- JIT/compiler behavior và latency sau warm-up.
- Serialization, XML parser và các thư viện nền tảng.
- File/network behavior, DNS và native integration.

Ví dụ, các JDK hiện đại dùng UTF-8 làm default charset trên các nền tảng theo thay đổi của JDK. Ứng dụng phụ thuộc vào default charset thay vì chỉ định charset rõ ràng có thể đọc/ghi dữ liệu khác so với môi trường cũ. Cách an toàn là chỉ định encoding:

~~~java
Files.readString(path, StandardCharsets.UTF_8);
~~~

Với protocol hoặc file legacy dùng charset khác, chỉ định charset thực tế của dữ liệu thay vì giả định UTF-8.

### 7.1. Security defaults

JDK security properties, disabled algorithms, trust store, TLS defaults và provider có thể thay đổi giữa release. Kết nối trước đây dùng thuật toán yếu có thể bị từ chối sau khi nâng JDK.

Không nên hạ security policy toàn cục để làm kết nối cũ hoạt động. Trước tiên:

1. Xác định protocol/cipher/certificate đang được dùng.
2. Đọc lỗi handshake và security provider.
3. Nâng server/client certificate hoặc thuật toán theo chính sách được hỗ trợ.
4. Kiểm thử tương thích trong staging.
5. Chỉ dùng ngoại lệ có phạm vi hẹp, thời hạn và owner rõ ràng nếu chưa thể thay ngay.

### 7.2. GC và memory ergonomics

JDK mới có thể thay đổi default collector, heap sizing, container awareness hoặc implementation details. So sánh cùng flags và resource limits trước khi quy kết hiệu năng thay đổi cho application code.

Thu GC log và JFR để so sánh:

- Heap used/committed và allocation rate.
- Pause duration và frequency.
- Concurrent GC CPU.
- Metaspace và native memory.
- CPU throttling trong container.
- Throughput và tail latency.

Không mang toàn bộ JVM flags cũ sang JDK mới mà không rà soát. Một số flags có thể deprecated, ignored hoặc có semantics khác.

## 8. Tương thích mã native: JNI và FFM

Ứng dụng Java có thể gọi code native qua JNI, Foreign Function & Memory API hoặc thư viện bên thứ ba. Java bytecode có thể tương thích nhưng native library vẫn không load được.

### 8.1. JNI

JNI cho phép Java gọi hàm native và native code gọi ngược vào JVM. Thư viện JNI thường là shared library (.so, .dll, .dylib) phụ thuộc:

- OS và CPU architecture.
- ABI và native toolchain.
- C/C++ runtime và system libraries.
- JNI symbols và JNI version mà thư viện yêu cầu.
- Native method signatures và header được tạo từ Java declaration.

Lỗi thường gặp:

~~~text
java.lang.UnsatisfiedLinkError
~~~

Nguyên nhân có thể là library không tìm thấy, sai architecture, thiếu shared library phụ thuộc, symbol không tồn tại hoặc native method signature không khớp.

### 8.2. Kiểm tra native library

Trước khi nâng JDK:

1. Liệt kê mọi native library mà ứng dụng và dependency tải.
2. Xác nhận binary cho đúng OS/architecture.
3. Kiểm tra shared library dependencies và ABI.
4. Xác nhận vendor cung cấp bản hỗ trợ JDK/runtime mục tiêu.
5. Chạy integration test có gọi native path thật.
6. Kiểm tra shutdown, thread attach/detach và xử lý callback.

Trên Linux, công cụ file và readelf giúp kiểm tra ELF architecture và dynamic dependencies; ldd có thể hỗ trợ kiểm tra thư viện liên kết với binary tin cậy. Trên Windows có thể dùng công cụ PE/dependency phù hợp; trên macOS dùng file và otool -L.

Không kiểm tra mỗi file tồn tại. Một thư viện có thể load được nhưng lỗi khi gọi method cụ thể do symbol hoặc ABI mismatch.

### 8.3. FFM API

Foreign Function & Memory API cho phép Java tương tác với native memory và native function theo cơ chế của JDK. Trạng thái API và cách sử dụng đã thay đổi qua các phiên bản JDK; code dùng API preview/incubator cần được kiểm tra theo release mục tiêu.

Khi nâng JDK:

- Kiểm tra API package/module và trạng thái preview/incubator.
- Cập nhật compile flags và runtime flags nếu API yêu cầu.
- Kiểm tra layout, alignment, calling convention và lifetime của memory segment.
- Kiểm thử native call trên từng OS/architecture được hỗ trợ.

Không giả định source FFM của một JDK sẽ compile hoặc có semantics giống hệt ở mọi JDK khác.

## 9. Java agent và bytecode instrumentation

APM, profiler, coverage, security agent và framework instrumentation có thể transform class trong lúc load hoặc retransform. Agent có thể phụ thuộc vào:

- Phiên bản JDK và JVM implementation.
- Class file format và bytecode verification.
- Internal APIs hoặc module access.
- Instrumentation capabilities.
- Thứ tự -javaagent và class loader.
- Native library đi kèm agent.

Khi nâng JDK, cập nhật agent theo ma trận hỗ trợ của vendor. Chạy test có agent bật; test không agent không chứng minh production instrumentation tương thích.

Ví dụ command line:

~~~bash
java -javaagent:/opt/agents/observability-agent.jar \
     -jar app.jar
~~~

Nếu agent cần truy cập package encapsulated, có thể phải cấu hình module access. Chỉ thêm quyền đúng package cần thiết và xác minh bằng log agent. Không tắt toàn bộ verification hoặc security chỉ để agent cũ chạy được.

## 10. Bộ công cụ kiểm tra trước khi nâng JDK

| Công cụ | Mục đích | Ví dụ |
|---|---|---|
| javap | Xem bytecode, class-file version và member reference | javap -verbose -classpath app.jar com.example.Main |
| jdeps | Phân tích dependency module và JDK internals | jdeps --jdk-internals app.jar |
| jdeprscan | Rà soát API deprecated | jdeprscan --release 21 app.jar |
| jar | Kiểm tra nội dung JAR/module descriptor | jar tf app.jar |
| jcmd | Xem command line, flags và VM info của process | jcmd PID VM.version |
| JFR | So sánh CPU, class loading, JIT, GC, thread và I/O | jfr summary recording.jfr |
| Unified logging | Quan sát class load, module, GC và runtime | -Xlog:class+load=info |
| Native binary tools | Kiểm tra architecture và shared library | file, readelf, otool -L |

Các công cụ cần chạy với JDK phù hợp và trên artifact thực tế. Một số lệnh có option khác nhau giữa phiên bản; xem help hoặc tài liệu của JDK đang sử dụng.

### 10.1. Lệnh kiểm tra gợi ý

~~~bash
java -version
javac -version
jdeps --jdk-internals app.jar
jdeps --print-module-deps --ignore-missing-deps app.jar
jdeprscan --release 21 app.jar
jar tf app.jar
~~~

Đổi release trong lệnh jdeprscan theo JDK mục tiêu. Với multi-release JAR, thêm --multi-release cho jdeps khi cần phân tích implementation của release cụ thể.

## 11. Ma trận kiểm thử khi nâng JDK

Không nên chỉ kiểm thử trên laptop của developer. Xác định tổ hợp JDK, vendor, OS, architecture và packaging mà tổ chức cam kết hỗ trợ.

| Chiều kiểm thử | Ví dụ lựa chọn |
|---|---|
| JDK source/target | JDK hiện tại và JDK đích |
| Vendor | Vendor production và vendor được chứng nhận |
| OS | Linux distribution, Windows hoặc macOS nếu được hỗ trợ |
| Architecture | x86-64, ARM64 |
| Packaging | Classpath JAR, module path, container, jlink image |
| Instrumentation | Không agent và từng agent production |
| Native | Mỗi JNI/FFM library và native dependency |
| Security | TLS, certificate, keystore, provider và disabled algorithms |

Không phải mọi tổ hợp đều cần full test suite. Chọn ma trận dựa trên support policy, nhưng ít nhất phải chạy target production JDK và platform thực tế.

### 11.1. Các tầng kiểm thử

1. **Build check:** compile bằng JDK mục tiêu hoặc release đã chọn; rà soát compiler warnings.
2. **Static compatibility scan:** jdeps, jdeprscan, dependency tree, internal API scan.
3. **Startup smoke test:** process khởi động, load class, đọc config và báo readiness.
4. **Functional integration:** database, messaging, TLS, file, locale, serialization, ServiceLoader và native calls.
5. **Agent/diagnostics test:** APM, profiler, JFR, GC log, thread dump và heap dump.
6. **Performance test:** startup, first request, warm-up, throughput, p95/p99, CPU, GC và memory.
7. **Resilience test:** restart, graceful shutdown, dependency timeout và rollout.
8. **Security test:** TLS policy, certificate validation, provider, permissions và vulnerability scan.

### 11.2. Kiểm thử code path hiếm

Lỗi tương thích thường nằm trong code path ít được gọi: export report, import file legacy, plugin, failover database, TLS tới hệ thống cũ hoặc native feature.

Lập inventory tính năng theo module và dependency; bảo đảm test suite gọi ít nhất một lần các path có rủi ro cao. Quan sát class loading và logs để xác nhận provider/plugin thực sự được load.

## 12. Quy trình nâng JDK có kiểm soát

~~~mermaid
flowchart TD
    A[Inventory JDK va dependency] --> B[Static scans]
    B --> C[Build tren JDK muc tieu]
    C --> D[Integration tests]
    D --> E[Agent va native tests]
    E --> F[Performance va security tests]
    F --> G{Dat exit criteria?}
    G -->|Khong| H[Phan loai va sua incompatibility]
    H --> B
    G -->|Co| I[Canary rollout]
    I --> J[Theo doi metrics va errors]
    J --> K{On dinh?}
    K -->|Khong| L[Rollback theo digest/config]
    K -->|Co| M[Promote toan bo]
~~~

Một quy trình thực tế:

1. Ghi lại JDK vendor/version/build hiện tại và target.
2. Inventory thư viện, agent, JNI/FFM, class loader và runtime image.
3. Khóa dependency và build tool versions.
4. Chạy static scans và phân loại warning.
5. Build trên JDK mục tiêu; dùng release theo baseline hỗ trợ.
6. Cập nhật thư viện/agent/native binary chưa tương thích.
7. Chạy integration test trên runtime image/container cuối.
8. So sánh behavior, security và performance với baseline.
9. Triển khai canary với traffic/instance giới hạn.
10. Theo dõi exception mới, class loading, agent warnings, native crashes, GC pause, CPU, memory và latency.
11. Promote dần khi exit criteria đạt; rollback nếu vi phạm ngưỡng.
12. Gỡ dần các compatibility flags tạm thời sau khi dependency được sửa.

## 13. Đọc lỗi tương thích thường gặp

| Lỗi | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| UnsupportedClassVersionError | Class file mới hơn khả năng JVM | javap -verbose, dependency build target |
| NoSuchMethodError | Compile/runtime dependency khác version hoặc API bị thay | Dependency tree, classpath order, javap |
| NoSuchFieldError | Field không có trong class runtime được load | Dependency conflict và class loader |
| AbstractMethodError | Implementation không đáp ứng interface/abstract method runtime | Version compatibility và binary linkage |
| ClassNotFoundException | Class loader không tìm thấy lớp theo yêu cầu | Classpath/module path, loader logs |
| NoClassDefFoundError | Class definition không sẵn có hoặc initialization trước đó thất bại | Nguyên nhân đầu tiên trong log, dependency và static init |
| IllegalAccessError | Bytecode truy cập member/package không còn accessible | JPMS exports, API nội bộ, module descriptor |
| InaccessibleObjectException | Deep reflection bị module encapsulation chặn | opens, framework version, reflection target |
| FindException / LayerInstantiationException | Module resolution/layer không hợp lệ | Module path, requires, split package |
| ServiceConfigurationError | Provider thiếu, sai tên hoặc khởi tạo lỗi | Service descriptor, module uses/provides |
| UnsatisfiedLinkError | Native library/symbol/ABI không tương thích | Library path, architecture, ABI, native dependencies |
| TLS handshake failure | Protocol/cipher/certificate/provider không đáp ứng policy | TLS logs, certificate chain, security properties |

Luôn tìm exception đầu tiên trong chuỗi lỗi. Ví dụ, NoClassDefFoundError có thể chỉ là hậu quả của ExceptionInInitializerError xảy ra trước đó.

## 14. Security khi nâng JDK

Nâng JDK thường nhằm nhận security fixes và cập nhật crypto/TLS policy. Nhưng compatibility workaround có thể vô tình làm giảm bảo mật nếu thêm quyền truy cập quá rộng hoặc bật thuật toán yếu.

Nguyên tắc:

- Ưu tiên nâng dependency thay vì truy cập JDK internals.
- Dùng --add-opens/--add-exports có phạm vi hẹp, có owner và thời hạn.
- Không tắt bytecode verification hoặc TLS certificate validation để né lỗi.
- Không bật lại thuật toán đã bị vô hiệu hóa nếu chưa đánh giá rủi ro và có phê duyệt.
- Kiểm tra trust store, keystore, certificate chain và provider.
- Cập nhật native library và agent từ nguồn tin cậy.
- Quét dependency và image; lưu SBOM/provenance.
- Giữ JDK security update trong lịch bảo trì định kỳ.

Compatibility không phải lý do để duy trì vô thời hạn một JDK hết hỗ trợ. Nếu dependency chưa tương thích, ghi rõ phạm vi rủi ro, phương án cô lập và deadline khắc phục.

## 15. Ví dụ: nâng một service từ JDK 11 lên JDK 21

Giả sử service chạy JDK 11, dùng framework dependency injection, JDBC, một APM agent và thư viện JNI xử lý ảnh.

### Bước 1: lập inventory

Ghi:

- JDK vendor/build hiện tại và target.
- Framework, JDBC driver, logging, JSON, metrics và APM agent.
- JNI library theo OS/architecture.
- Runtime flags và module access flags.
- Các endpoint TLS và certificate chain.

### Bước 2: static scan

~~~bash
jdeps --jdk-internals app.jar
jdeps --print-module-deps --ignore-missing-deps app.jar
jdeprscan --release 21 app.jar
~~~

Giả sử scan phát hiện một thư viện dùng package JDK nội bộ và một API deprecated. Ghi lại dependency chịu trách nhiệm, cập nhật thư viện lên phiên bản hỗ trợ JDK mục tiêu hoặc thay bằng API công khai.

### Bước 3: build và test trên JDK 21

Chạy build với toolchain 21. Nếu ứng dụng vẫn cần hỗ trợ Java 17, đặt release 17 sau khi xác minh mọi dependency và API đều tương thích. Nếu production target là 21, compile/test trên 21 và phát hành artifact được xác nhận cho runtime đó.

### Bước 4: native và agent

Lấy bản APM agent và JNI library được vendor xác nhận hỗ trợ JDK 21, OS và architecture đang dùng. Chạy test thật sự gọi native method; chỉ kiểm tra System.loadLibrary thành công là chưa đủ.

### Bước 5: behavior và performance

So sánh TLS handshake, charset, locale, GC log, JFR, startup, first request và steady-state. Giữ cùng workload, CPU/memory limits và cấu hình quan sát.

### Bước 6: canary

Deploy một nhóm instance với JDK 21. Theo dõi exception mới, class loading, agent warnings, native crashes, GC pause, CPU, memory và latency. Chỉ tăng tỷ lệ traffic khi exit criteria đạt.

Các phiên bản trong ví dụ là tình huống minh họa. Thực tế cần đối chiếu support matrix của framework, driver, agent và native vendor.

## 16. Exit criteria trước khi promote

Không nên promote chỉ vì process khởi động thành công. Xác định tiêu chí có thể đo:

| Nhóm | Tiêu chí ví dụ |
|---|---|
| Build | Build reproducible; không còn class-file version sai |
| Static scan | Internal API/deprecated usage đã được phân loại và có kế hoạch xử lý |
| Functional | Các luồng nghiệp vụ và integration quan trọng pass |
| Module | Không có lỗi resolution/access/service provider |
| Native | Tất cả native path được kiểm thử trên platform mục tiêu |
| Security | TLS, certificate, provider và policy đáp ứng yêu cầu |
| Operations | Agent, metrics, logs, JFR và dump workflow hoạt động |
| Performance | Startup, throughput, p95/p99, GC và memory nằm trong ngưỡng |
| Rollback | Image/runtime/config trước đó có thể khôi phục theo quy trình |

Ngưỡng cụ thể phải dựa trên SLO và baseline của service. Không đặt ngưỡng phần trăm chung cho mọi hệ thống.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Compile được bằng JDK mới nghĩa là chạy được trên JDK mới | Cần kiểm tra runtime linkage, module, native và behavior |
| target bảo đảm chỉ dùng API của target | release kiểm soát API nền tảng tốt hơn; dependency vẫn cần rà soát |
| JVM mới luôn chạy được mọi class file cũ | Còn phụ thuộc bytecode, removed API và dependency behavior |
| Mọi API deprecated đều đã bị xóa | Deprecated là cảnh báo; cần kiểm tra API cụ thể và release mục tiêu |
| --add-opens sửa mọi lỗi module | Nó chỉ mở deep reflection cho package cụ thể, không khôi phục API đã xóa |
| jdeps phát hiện mọi dynamic dependency | Reflection, service loading và plugin runtime có thể bị bỏ sót |
| JNI library load được nghĩa là native integration tương thích | Symbol, ABI và method call vẫn có thể lỗi |
| Test không có agent đủ chứng minh production | Agent có thể transform class và cần được kiểm thử cùng JDK mục tiêu |
| Ứng dụng chạy đúng nghĩa hiệu năng không đổi | JIT, GC, charset, TLS và container ergonomics có thể thay đổi |
| Thêm compatibility flag là giải pháp lâu dài | Flag tạm thời cần owner, phạm vi và kế hoạch loại bỏ |

## 18. Tự kiểm tra kiến thức

1. Phân biệt source, binary, class-file, behavioral và native compatibility.
2. Vì sao UnsupportedClassVersionError có thể chỉ xuất hiện khi một tính năng được gọi?
3. --release khác -source và -target như thế nào?
4. Dùng javap, jdeps và jdeprscan để kiểm tra những vấn đề gì?
5. Vì sao API JDK internal có rủi ro khi nâng JDK?
6. --add-exports khác --add-opens ra sao?
7. Multi-release JAR chọn implementation theo runtime như thế nào?
8. Module path có thể tạo lỗi gì mà classpath không biểu hiện giống vậy?
9. Vì sao ServiceLoader cần kiểm tra trên artifact/runtime image cuối?
10. Các thay đổi charset, locale, TLS và GC có thể ảnh hưởng behavioral compatibility ra sao?
11. JNI phụ thuộc những điều kiện OS/architecture/ABI nào?
12. Vì sao phải test APM/profiler agent cùng JDK mới?
13. Thiết kế ma trận kiểm thử JDK, vendor, OS và architecture như thế nào?
14. Xây dựng exit criteria và rollback plan cho một đợt nâng JDK.

## 19. Ghi nhớ

Nâng JDK cần kiểm tra bytecode, API, dependency, module, hành vi runtime, agent và native code. Dùng --release để kiểm soát target bytecode/API nền tảng; dùng javap, jdeps, jdeprscan và dependency tree để tìm rủi ro tĩnh, nhưng vẫn phải kiểm thử dynamic loading và code path thực tế. Rà soát JPMS, reflection, ServiceLoader, JDK internals, TLS/security defaults, charset/locale, GC/JIT và JNI/FFM. Chạy integration, agent, native, security và performance tests trên runtime image cuối cùng. Canary theo dõi exception, startup, GC, CPU, memory và latency; chỉ promote khi exit criteria đạt và rollback được kiểm chứng.
