# Ảnh hưởng đến hiệu năng, tính đúng và khả năng nạp lớp

## 1. Java agent can thiệp vào JVM ở thời điểm nào?

Java agent là thành phần chạy bên trong JVM và có thể quan sát hoặc biến đổi bytecode của lớp thông qua API `java.lang.instrument`. Công cụ profiling, tracing, coverage, observability và một số công cụ chẩn đoán dùng cơ chế này để thêm hành vi vào ứng dụng mà không sửa source code của từng lớp.

Khả năng can thiệp này tạo ra ba nhóm tác động:

- **Hiệu năng:** tăng thời gian khởi động/nạp lớp, CPU trên đường gọi method, allocation, latency và chi phí quản lý metadata.
- **Tính đúng:** thay đổi thứ tự thực thi, exception, đồng bộ, class verification, linkage, hành vi reflection hoặc semantics của ứng dụng.
- **Khả năng nạp lớp:** phụ thuộc class loader, module, thứ tự transformer, visibility của helper class và thời điểm lớp được định nghĩa.

Bài thuộc chương **Java agent** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào cách agent hoạt động, các ràng buộc của Instrumentation API, chi phí khi instrument bytecode, ảnh hưởng tới class loading/JIT, lỗi thường gặp và cách triển khai có kiểm soát. Java agent và Instrumentation API có từ Java 5 và vẫn được dùng trong công cụ Java hiện đại; các khả năng được bổ sung ở Java 6, Java 7, Java 9 và các JDK mới được ghi rõ phiên bản. Chỉ áp dụng các API và cách vận hành còn phù hợp, không dựa vào cơ chế nội bộ hoặc giải pháp đã lỗi thời.

## 2. Hai cách khởi chạy agent: premain và agentmain

Java agent có thể được nạp cùng lúc JVM khởi động hoặc được attach vào một JVM đang chạy.

| Điểm so sánh | Startup agent | Dynamic agent |
|---|---|---|
| Entry point | `premain()` | `agentmain()` |
| Thời điểm | Trước khi ứng dụng gọi main | Sau khi JVM đã chạy |
| Cách nạp | `-javaagent:agent.jar` | Attach API hoặc công cụ serviceability |
| Quan sát lớp từ đầu | Có thể nhận các lần nạp lớp tiếp theo từ lúc agent đăng ký transformer | Các lớp đã nạp trước đó chỉ được xử lý nếu có retransformation/redefinition phù hợp |
| Tác động vận hành | Cần cấu hình khi khởi chạy | Cần quyền attach và chính sách cho phép nạp agent động |

Startup agent thường phù hợp với APM, tracing hoặc instrumentation cần quan sát từ sớm. Dynamic agent hữu ích cho một số thao tác chẩn đoán có chủ đích, nhưng ngày càng bị quản lý chặt vì agent có thể thay đổi mã đang chạy trong process.

Một agent JAR có thể khai báo cả Premain-Class và Agent-Class nếu muốn hỗ trợ hai cách nạp. Mỗi entry point cần đúng chữ ký và xử lý lỗi riêng.

## 3. Manifest của agent JAR

Manifest xác định class khởi chạy và capability mà agent yêu cầu:

~~~text
Manifest-Version: 1.0
Premain-Class: example.agent.MonitoringAgent
Agent-Class: example.agent.MonitoringAgent
Can-Redefine-Classes: true
Can-Retransform-Classes: true
~~~

Các thuộc tính:

- `Premain-Class`: class chứa phương thức premain để dùng với `-javaagent`.
- `Agent-Class`: class chứa phương thức agentmain để dùng khi nạp động.
- `Can-Redefine-Classes`: khai báo agent cần khả năng redefine lớp đã nạp.
- `Can-Retransform-Classes`: khai báo agent cần khả năng retransform lớp đã nạp.

Chỉ bật capability mà agent thực sự cần. Khai báo capability trong manifest không bảo đảm JVM/provider hỗ trợ; cần kiểm tra bằng Instrumentation API.

Retransformation capability được bổ sung sau Java 5. Khi target runtime cũ hơn, không khai báo hoặc gọi API chưa có trong runtime đó. Trên JDK hiện đại, vẫn cần kiểm tra kết quả capability trước khi gọi retransform/redefine.

## 4. Entry point premain và đăng ký transformer

Agent khởi chạy bằng `premain(String, Instrumentation)` có thể đăng ký ClassFileTransformer:

~~~java
package example.agent;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;

public final class MonitoringAgent {

    public static void premain(
            String agentArgs,
            Instrumentation instrumentation) {

        ClassFileTransformer transformer =
            new MonitoringTransformer();

        instrumentation.addTransformer(transformer);
    }
}
~~~

`premain()` phải là phương thức public static, trả về void. JVM gọi nó trước main của ứng dụng. Agent có thể nhận chuỗi tham số sau dấu bằng trong tùy chọn `-javaagent:agent.jar=...`; ứng dụng nên parse tham số rõ ràng, validate cấu hình và từ chối giá trị không hợp lệ.

Nếu premain ném exception không được xử lý, quá trình khởi chạy JVM có thể thất bại. Vì vậy, agent cần kiểm tra cấu hình sớm, báo lỗi rõ và có chính sách fail-fast hoặc disable instrumentation phù hợp với mục đích triển khai.

Không thực hiện công việc nặng, kết nối mạng hoặc scan toàn bộ classpath đồng bộ trong premain nếu không cần thiết. Startup path nên ngắn và dự đoán được.

## 5. Entry point agentmain và dynamic attach

Dynamic agent có entry point:

~~~java
public static void agentmain(
        String agentArgs,
        Instrumentation instrumentation) {
    // Khởi tạo agent trong JVM đang chạy.
}
~~~

Agent có thể được nạp qua Attach API của JDK, thường dùng class `com.sun.tools.attach.VirtualMachine` trong module `jdk.attach` trên JDK module hiện đại. Công cụ attach kết nối tới target process rồi yêu cầu nạp agent JAR.

Dynamic attach cần quyền truy cập process và có thể bị hạn chế bởi user identity, container, OS policy, JVM option hoặc chính sách vận hành. Không giả định ứng dụng luôn có thể attach chính nó hoặc attach process khác.

Từ JDK 21, JEP 451 đưa ra cảnh báo khi agent được nạp động để chuẩn bị cho chính sách tăng cường integrity. Tùy chọn `-XX:+EnableDynamicAgentLoading` thể hiện việc cho phép rõ ràng dynamic agent loading và loại bỏ cảnh báo tương ứng; `-XX:-EnableDynamicAgentLoading` có thể dùng để kiểm thử hành vi từ chối. Chính sách có thể thay đổi ở các JDK sau, vì vậy phải kiểm tra release note/runtime mục tiêu. Với agent cần chạy thường xuyên, ưu tiên khai báo từ startup bằng `-javaagent`.

Không tắt cảnh báo một cách máy móc. Xác định công cụ nào đang attach, ai sở hữu nó, agent JAR đến từ đâu và vì sao process cần cho phép thay đổi bytecode khi đang chạy.

## 6. ClassFileTransformer hoạt động trong quá trình định nghĩa lớp

`ClassFileTransformer` nhận bytecode trước khi JVM định nghĩa hoặc áp dụng phiên bản mới của lớp. Transformer có thể trả bytecode mới hoặc trả null nếu không thay đổi.

Phương thức transform kiểu Java 5:

~~~java
byte[] transform(
    ClassLoader loader,
    String className,
    Class<?> classBeingRedefined,
    ProtectionDomain protectionDomain,
    byte[] classfileBuffer
) throws IllegalClassFormatException;
~~~

Ý nghĩa các tham số:

- `loader`: class loader định nghĩa lớp; null có thể biểu thị bootstrap loader.
- `className`: tên lớp theo dạng internal name, ví dụ `com/example/OrderService`.
- `classBeingRedefined`: null khi nạp lớp mới; có đối tượng Class khi redefine/retransform.
- `protectionDomain`: miền bảo vệ của lớp.
- `classfileBuffer`: bytecode đầu vào; không được sửa trực tiếp mảng này.

Nếu không cần biến đổi, trả null. Nếu có biến đổi, tạo byte array mới và trả class file hợp lệ. Không sửa trực tiếp classfileBuffer vì các transformer khác có thể cùng tham gia chuỗi biến đổi.

Java 9 bổ sung overload transform có tham số Module. Transformer tương thích Java 5 vẫn có thể override chữ ký cũ; trên runtime mới, cần hiểu module của lớp đích khi instrumentation phụ thuộc quyền truy cập module.

## 7. Lọc lớp trước khi biến đổi

Không nên biến đổi mọi lớp được JVM nạp. Transformer nên lọc theo package hoặc tập lớp ứng dụng rõ ràng:

~~~java
package example.agent;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.IllegalClassFormatException;
import java.security.ProtectionDomain;

public final class MonitoringTransformer
        implements ClassFileTransformer {

    public byte[] transform(
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            ProtectionDomain protectionDomain,
            byte[] classfileBuffer)
            throws IllegalClassFormatException {

        if (className == null) {
            return null;
        }

        if (!className.startsWith("com/acme/service/")) {
            return null;
        }

        if (className.startsWith("com/acme/service/agent/")) {
            return null;
        }

        // Chỉ biến đổi các lớp đã được chọn.
        return null;
    }
}
~~~

Ví dụ chỉ minh họa bộ lọc; phần biến đổi bytecode được giao cho thư viện bytecode hoặc logic đã được kiểm chứng.

Bộ lọc sớm giúp giảm CPU, allocation và rủi ro class loading đệ quy. Tránh dùng regex phức tạp hoặc reflection nặng trên mọi callback transform. Nếu cần metadata, cache theo class loader và tên lớp, nhưng phải có chính sách giải phóng cache để không giữ class loader đã bị unload.

Tên lớp giống nhau nhưng do hai class loader khác nhau định nghĩa là hai class identity khác nhau. Cache chỉ theo className có thể trộn metadata của plugin hoặc ứng dụng khác nhau.

## 8. Không làm thay đổi classfileBuffer và cách transformer phối hợp

Nhiều transformer có thể cùng đăng ký. Bytecode đầu ra của transformer trước trở thành đầu vào của transformer sau theo thứ tự áp dụng của JVM.

Các nguyên tắc:

- Không sửa byte array đầu vào.
- Trả null nếu không thay đổi.
- Khi thay đổi, trả byte array mới và hợp lệ.
- Không giả định chỉ có một agent trong process.
- Không dựa vào thứ tự agent ngoài hợp đồng transformer.
- Thiết kế phép biến đổi tương thích với kết quả của transformer khác.
- Ghi nhận class name, loader và phiên bản transformer để hỗ trợ chẩn đoán.

Nếu transformer ném exception, JVM vẫn tiếp tục gọi transformer tiếp theo và vẫn thử nạp/redefine/retransform lớp. Exception của transformer có hiệu ứng tương đương không biến đổi (return null), không phải cơ chế từ chối class loading. Vì vậy, không dùng exception để chặn một lớp vì lý do policy.

Nếu bytecode trả về không hợp lệ, JVM có thể từ chối lớp bằng lỗi verify/linkage. Lỗi này có thể khiến ứng dụng không khởi động hoặc class loader không thể tiếp tục dùng lớp đó. Hãy validate output trong pipeline build/test trước khi triển khai.

## 9. Chi phí hiệu năng ở thời điểm nạp lớp

Instrumentation có thể làm tăng thời gian khởi động và class loading vì JVM phải gọi transformer, phân tích class file, sửa bytecode và kiểm tra kết quả.

Chi phí phụ thuộc:

- Số lượng lớp được xét.
- Số transformer được đăng ký.
- Độ phức tạp của bộ lọc và thư viện bytecode.
- Số method/field được phân tích.
- Số allocation tạo ra khi transform.
- Có retransformation/redefinition trong lúc ứng dụng đang chạy hay không.

Một agent lọc package tốt có thể chỉ biến đổi một phần nhỏ lớp. Một agent scan và biến đổi mọi lớp có thể làm tăng startup time đáng kể, đặc biệt ứng dụng có nhiều dependency hoặc plugin.

Đo riêng thời gian khởi động có agent và không có agent. Dùng cùng JDK, cấu hình, classpath, workload và môi trường; chạy nhiều lần để tránh kết luận từ một lần đo nhiễu.

Không giả định overhead transform chỉ xảy ra một lần. Dynamic attach, retransformation, hot deployment hoặc framework tạo class động có thể kích hoạt transformer thêm lần nữa.

## 10. Chi phí trên mỗi lần gọi method

Nếu agent chèn code vào method, chi phí có thể xuất hiện trên mọi lần gọi:

- Đọc clock hoặc lấy timestamp.
- Tạo span/event object.
- Ghi log hoặc serialize dữ liệu.
- Tìm context trong ThreadLocal.
- Đồng bộ lock hoặc cập nhật counter dùng chung.
- Thu thập stack trace.
- Gửi dữ liệu qua queue hoặc network.

Một đoạn instrumentation tốn vài microsecond có thể trở thành bottleneck khi method được gọi hàng triệu lần mỗi giây. Chi phí allocation còn có thể làm tăng GC và tail latency.

Đặc biệt thận trọng với method nhỏ, getter, vòng lặp, collection access và method nằm trên hot path. Không phải mọi method đều cần tracing ở mức entry/exit.

Ưu tiên sampling, aggregation, bounded queue và asynchronous export. Nếu queue đầy, agent cần policy rõ: drop có đếm, backpressure có giới hạn hoặc giảm sampling. Không để telemetry làm treo request thread.

## 11. Ảnh hưởng đến JIT compiler và tối ưu hóa

JVM có thể biên dịch bytecode thành mã máy và tối ưu dựa trên profiling. Khi agent chèn method call, branch, allocation hoặc thay đổi cấu trúc method, các giả định tối ưu hóa có thể thay đổi.

Tác động có thể gồm:

- Method trước đây được inline có thể khó inline hơn.
- Method body lớn hơn và có thêm branch.
- Profiling data thay đổi do đường thực thi mới.
- Allocation instrumentation làm tăng pressure lên garbage collector.
- Retransformation/redefinition có thể khiến JVM cập nhật cách thực thi method cho các lời gọi mới.
- Đoạn code cũ đang chạy trong stack frame có thể tiếp tục dùng bytecode cũ trong khi lời gọi mới dùng phiên bản đã biến đổi.

Không coi việc agent thêm một method call là chi phí cố định độc lập với workload. Tác động tới JIT phụ thuộc JVM, profile, method shape và tần suất gọi.

Dùng benchmark và profiler trên workload đại diện. So sánh throughput, p50/p95/p99 latency, allocation rate, GC pause, CPU và startup time.

## 12. Sampling, tracing và instrumentation theo mức độ

Không phải dữ liệu quan sát nào cũng cần lấy ở mọi lần gọi method.

| Kỹ thuật | Cách hoạt động | Đặc điểm chi phí |
|---|---|---|
| Sampling | Thu thập một phần sự kiện hoặc stack tại các thời điểm chọn | Thường giảm overhead trên hot path |
| Method tracing | Ghi nhận entry/exit của method | Chi phí tăng theo số lần gọi |
| Event instrumentation | Chèn hook ở một số điểm nghiệp vụ | Có thể giới hạn phạm vi tốt |
| Counters/aggregation | Cập nhật số liệu tổng hợp | Thường nhẹ hơn lưu từng event, nhưng cần tránh contention |
| Bytecode transformation toàn diện | Biến đổi nhiều hoặc mọi lớp | Tốn chi phí load và có phạm vi ảnh hưởng lớn |

Sampling không miễn phí và có thể bỏ sót sự kiện ngắn. Tracing đầy đủ cho độ chi tiết cao nhưng dễ tạo khối lượng dữ liệu lớn. Chọn mức quan sát theo câu hỏi cần trả lời.

Với production, thường bắt đầu bằng metric và sampling; chỉ bật tracing chi tiết trong phạm vi có kiểm soát hoặc trong thời gian điều tra.

## 13. Ảnh hưởng đến tính đúng của method

Khi biến đổi method, agent phải giữ nguyên hợp đồng hành vi trừ phần thay đổi được thiết kế rõ ràng.

Các điểm dễ gây lỗi:

- Giá trị trả về không còn đúng.
- Exception bị nuốt, đổi loại hoặc thay đổi thứ tự.
- finally không chạy trong mọi đường thoát.
- Instrumentation thay đổi thứ tự side effect.
- Thêm lock làm thay đổi thứ tự đồng bộ hoặc gây deadlock.
- Thêm callback reentrant khiến cùng method bị gọi lồng.
- Ghi nhận thời gian nhưng không xử lý exception path.
- Method synchronized bị thay đổi semantics khóa.
- Constructor bị chèn lệnh trước khi lời gọi constructor cha/anh em hợp lệ hoàn tất.

Nếu đo thời gian method, phải xử lý cả đường return bình thường và đường throw exception. Cách phổ biến là dùng cấu trúc tương đương try/finally, nhưng cần kiểm tra bytecode đã sinh và không để logic telemetry thay thế exception gốc.

Không thay đổi business state chỉ để thu thập telemetry. Instrumentation nên quan sát và xuất dữ liệu tách biệt khỏi logic nghiệp vụ.

## 14. Reentrancy, thread safety và class loading đệ quy

Transformer có thể được gọi khi JVM đang nạp lớp. Nếu transform gọi logging framework, reflection, dependency injection hoặc class loader khác, các thao tác đó có thể kích hoạt nạp thêm lớp và gọi transformer lồng nhau.

Các tình huống nguy hiểm:

- Transformer cần load chính lớp đang được transform.
- Helper class của agent chưa được nạp và lại kích hoạt transformer.
- Logging trong transform khởi tạo nhiều dependency.
- Hai thread đồng thời transform các lớp có dependency vòng.
- Cache hoặc counter mutable không được đồng bộ.
- Transformer giữ lock trong khi class loading cần lock khác.

Hãy giữ transform path nhỏ và ít dependency. Tránh gọi code ứng dụng, tránh nạp lớp đích bằng Class.forName, tránh giữ lock rộng qua callback. Có thể dùng guard chống reentrancy và chỉ dùng các helper đã khởi tạo an toàn.

Cần thiết kế transformer thread-safe vì nhiều class loader hoặc thread có thể yêu cầu định nghĩa lớp đồng thời. Không giả định callback transform luôn chạy trên một thread duy nhất.

## 15. Class identity và class loader isolation

Trong JVM, định danh một class không chỉ là tên đầy đủ. Cùng tên binary được định nghĩa bởi hai class loader khác nhau là hai class identity khác nhau.

Ví dụ plugin:

~~~text
ApplicationClassLoader
    └── com.example.Plugin

PluginClassLoader-A
    └── com.example.Plugin

PluginClassLoader-B
    └── com.example.Plugin
~~~

Ba lớp trên có thể có cùng tên nhưng không thể thay thế nhau trong cast hoặc linkage nếu loader khác nhau.

Khi instrument:

- Dùng cả className và loader identity để phân biệt metadata.
- Xử lý loader null cho bootstrap class.
- Không giữ class loader trong static cache vô thời hạn.
- Không ép class của plugin sang class cùng tên do application loader định nghĩa.
- Kiểm tra helper class có visible với loader đích không.
- Kiểm tra package sealing, protection domain và module access.

Một cache mạnh giữ ClassLoader có thể ngăn class loader và toàn bộ plugin được garbage collect. Dùng lifecycle-aware cache, weak references có kiểm soát hoặc cleanup gắn với vòng đời plugin.

## 16. Helper class và khả năng nạp lớp

Bytecode được chèn có thể gọi helper class của agent. Nếu class loader của lớp đích không nhìn thấy helper, khi thực thi có thể phát sinh NoClassDefFoundError hoặc ClassNotFoundException.

Các lựa chọn thiết kế:

- Chỉ instrument lớp thuộc loader mà agent kiểm soát.
- Đặt helper ở vị trí mà loader đích có thể nhìn thấy theo kiến trúc đã chọn.
- Dùng bridge API nhỏ, ổn định và có vòng đời rõ.
- Tránh đưa toàn bộ thư viện agent vào bootstrap class path.
- Nếu phải hỗ trợ bootstrap classes, hiểu rõ rủi ro và giới hạn của bootstrap visibility.

Không mặc định mọi class loader đều delegate lên system class loader. Plugin, application server, module layer và framework có thể dùng delegation khác nhau.

Trên JDK hiện đại, module system còn thêm ràng buộc đọc module và truy cập package. Cần kiểm tra module readability/exports/opens thay vì dựa vào việc class loader tìm thấy class.

## 17. Module system và truy cập reflection từ Java 9+

Từ Java 9, lớp thuộc named module. Agent có thể gặp lỗi truy cập reflective khi module không mở package cho module chứa agent.

Instrumentation API bổ sung `Instrumentation.redefineModule()` để điều chỉnh quan hệ đọc module và exports/opens trong phạm vi capability được phép.

Nguyên tắc:

- Chỉ mở package cần thiết.
- Chỉ thêm read edge tới module agent cần dùng.
- Tránh mở toàn bộ JDK modules hoặc toàn bộ package.
- Kiểm tra module có thể sửa bằng `isModifiableModule()`.
- Ghi rõ module/package nào được mở và lý do.
- Xem xét ảnh hưởng bảo mật của việc tăng quyền reflection.

Không dùng reflection sâu vào implementation nội bộ JDK như chiến lược mặc định. Nếu agent cần truy cập API không được export/open, hãy tìm API công khai hoặc điều chỉnh module có phạm vi hẹp theo chính sách triển khai.

API redefineModule có từ Java 9; không dùng trong agent phải chạy trên Java 5/8 nếu chưa có nhánh tương thích riêng.

## 18. Class verification, stack map frame và bytecode hợp lệ

Bytecode sau biến đổi phải tuân thủ class file format và quy tắc verifier của JVM. Một lỗi nhỏ trong operand stack, local variable, exception table, branch offset hoặc stack map frame có thể làm lớp không được nạp.

Các điểm cần kiểm tra:

- Operand stack có kiểu và chiều cao hợp lệ trên mọi nhánh.
- Local variable index và descriptor chính xác.
- Return opcode phù hợp method descriptor.
- Exception handler có range và stack state hợp lệ.
- StackMapTable phù hợp với bytecode đã biến đổi trên class file version yêu cầu.
- Constant pool index và attribute length chính xác.
- Class file version không vượt khả năng runtime mục tiêu.
- Constructor tuân thủ quy tắc khởi tạo object trước khi dùng this.

Nên dùng thư viện bytecode được duy trì và tương thích với class file version mục tiêu thay vì tự chỉnh byte array bằng offset. Cấu hình thư viện để tính lại frame khi cần, sau đó xác minh output bằng test trên đúng JDK.

Không chỉ test class transform thành công. Phải load, link và chạy method đã biến đổi trên JVM thực tế.

## 19. Class loading, verification và linkage failures

Bytecode không hợp lệ hoặc helper không visible có thể dẫn đến các lỗi như:

| Lỗi | Nguyên nhân có thể |
|---|---|
| VerifyError | Bytecode hoặc stack map không hợp lệ |
| ClassFormatError | Class file sai định dạng |
| NoClassDefFoundError | Helper/dependency không tìm thấy hoặc class trước đó load thất bại |
| NoSuchMethodError | Bytecode gọi method không tồn tại ở runtime |
| IllegalAccessError | Truy cập class/member không hợp lệ theo visibility/module |
| LinkageError | Xung đột định nghĩa, loader constraint hoặc linkage |
| ExceptionInInitializerError | Static initializer của class/helper thất bại |

Không bắt mọi LinkageError rồi tiếp tục như không có lỗi. Một số lỗi resolution có thể khiến tham chiếu bị đánh dấu thất bại và tiếp tục xuất hiện ở lần truy cập sau.

Khi agent biến đổi lớp core/JDK, rủi ro class circularity và linkage đặc biệt cao vì chính quá trình transform có thể cần các lớp mà JVM đang nạp. Hạn chế instrumentation core classes; nếu bắt buộc, cần kiểm thử riêng trên đúng runtime và giữ dependency path tối thiểu.

## 20. Retransform và redefine khác nhau thế nào?

Hai API phục vụ mục đích khác nhau:

| API | Ý nghĩa |
|---|---|
| `retransformClasses()` | Chạy lại quá trình transform cho các lớp đã nạp, theo capability của transformer |
| `redefineClasses()` | Cung cấp định nghĩa class file mới để thay thế định nghĩa hiện tại |

Với instrumentation lặp lại trên lớp đã nạp, retransformation thường là cơ chế phù hợp. Nó bắt đầu từ bytecode gốc hoặc lần redefine gần nhất, áp dụng lại kết quả transformer không có khả năng retransform và gọi lại transformer có khả năng retransform.

Redefinition hữu ích cho công cụ thay thế định nghĩa lớp cụ thể, nhưng không phải cơ chế hot reload không giới hạn.

Cả hai đều phụ thuộc JVM hỗ trợ, manifest capability và khả năng sửa của từng class. Kiểm tra `isRetransformClassesSupported()`, `isRedefineClassesSupported()` và `isModifiableClass()` trước khi gọi.

## 21. Giới hạn thay đổi cấu trúc khi redefine/retransform

Instrumentation chuẩn không cho phép tùy ý thay đổi schema của một lớp đã được nạp. Các thay đổi như thêm/xóa/đổi tên field hoặc method, thay đổi descriptor, superclass hoặc interfaces thường không được hỗ trợ bởi HotSpot class redefinition.

Các biến đổi thường phù hợp hơn là thay đổi method body và các bytecode/attribute được phép theo semantics JVM TI. Khả năng cụ thể phụ thuộc JVM implementation và loại class.

Ngoài ra:

- Active stack frame tiếp tục chạy bytecode cũ.
- Các lời gọi mới dùng phiên bản method đã được cài đặt.
- Static field values không tự reset.
- Class initializer không chạy lại chỉ vì redefine/retransform.
- Existing object instances vẫn là instance của cùng class; chúng không được tạo lại.
- Array class và primitive class không modifiable.

Không dùng redefine/retransform như một cách thay đổi cấu trúc object đang sống hoặc nâng cấp schema domain. Nếu cần thay đổi cấu trúc, thiết kế migration, class loader mới hoặc restart theo kiến trúc ứng dụng.

## 22. Capability và kiểm tra class trước khi retransformation

Ví dụ kiểm tra trước khi retransform:

~~~java
if (!instrumentation.isRetransformClassesSupported()) {
    throw new IllegalStateException(
        "JVM không hỗ trợ retransformation"
    );
}

if (!instrumentation.isModifiableClass(targetClass)) {
    throw new IllegalArgumentException(
        "Class không thể retransformation"
    );
}

instrumentation.retransformClasses(targetClass);
~~~

`isRetransformClassesSupported()` và overload addTransformer nhận boolean được bổ sung từ Java 6. Transformer phải được đăng ký với `canRetransform=true` và manifest phải khai báo `Can-Retransform-Classes: true`. Chỉ gọi retransform khi cả manifest, JVM capability và target class đều đáp ứng.

Ví dụ thứ tự kiểm tra và đăng ký trên Java 6+:

~~~java
if (!instrumentation.isRetransformClassesSupported()) {
    throw new IllegalStateException("Retransformation không được hỗ trợ");
}

if (!instrumentation.isModifiableClass(targetClass)) {
    throw new IllegalArgumentException("Target class không modifiable");
}

instrumentation.addTransformer(transformer, true);
instrumentation.retransformClasses(targetClass);
~~~

Đoạn code giả định manifest đã khai báo Can-Retransform-Classes: true. Trong agent thực tế, cần quản lý việc đăng ký transformer một lần, xử lý exception từ retransform và gỡ transformer khi agent dừng.

Không gọi retransform cho mọi lớp đang chạy chỉ để “làm mới” instrumentation. Mỗi lần retransform có thể tạo công việc cho transformer, cập nhật định nghĩa lớp và ảnh hưởng latency.

Nếu cần gỡ instrumentation, có thể gọi `removeTransformer()` để ngừng đăng ký transformer. Tuy nhiên, thao tác này không phải rollback tự động cho các lớp đã bị biến đổi. Muốn hoàn nguyên, cần thiết kế transformer có khả năng tạo output không instrument rồi retransform các lớp phù hợp, hoặc dùng chiến lược triển khai/restart được kiểm soát.

## 23. Tác động của thứ tự và tính lặp lại khi retransformation

Một transformer cần hiểu cách JVM xử lý transformer không có và có khả năng retransformation:

- Transformer không có khả năng retransform không được gọi lại trong lần retransform; output trước đó được tái sử dụng.
- Transformer có khả năng retransform được gọi lại.
- Output của transformer trước trở thành input cho transformer sau theo thứ tự áp dụng.
- Bytecode đầu vào trong lần retransform có thể không giống byte-for-byte với class file ban đầu; constant pool layout hoặc một số attribute có thể khác.

Vì vậy, transformer không nên phụ thuộc vào constant pool index cố định, thứ tự method hoặc byte offset đã ghi nhớ từ lần đầu. Hãy parse class file mỗi lần theo cấu trúc, nhận diện method bằng tên và descriptor, rồi áp dụng biến đổi dựa trên semantic target.

Thiết kế phép biến đổi có tính xác định và tránh chèn hook trùng lặp. Nếu retransform lặp lại mà mỗi lần lại chèn thêm một đoạn instrumentation, method sẽ phình lên và hành vi có thể bị nhân đôi.

## 24. Tác động đến đồng bộ và memory semantics

Instrumentation có thể vô tình thay đổi đồng bộ nếu chèn lock, volatile access, callback hoặc queue operation.

Ví dụ rủi ro:

- Thêm synchronized block làm thay đổi contention.
- Gọi callback trước khi release lock làm tăng deadlock risk.
- Thêm ThreadLocal context nhưng không cleanup trong finally gây rò rỉ context giữa các request trên thread pool.
- Ghi event vào queue blocking làm dừng application thread.
- Thay đổi thứ tự đọc/ghi field khiến quan sát khác đi.
- Gọi code telemetry reentrant vào ứng dụng.

Agent nên tránh thay đổi happens-before relationship của business code trừ khi đó là mục tiêu rõ ràng. Dùng queue bounded và thao tác non-blocking hoặc timeout có giới hạn; cleanup context trong mọi đường thoát.

Không giả định method transform an toàn chỉ vì nó không thay đổi return value. Side effect của instrumentation vẫn có thể thay đổi timing, scheduling và thứ tự cạnh tranh giữa các thread.

## 25. Đo overhead và kiểm thử tính đúng

Một agent nên được đánh giá trên ba chiều:

| Chiều đánh giá | Số liệu/kiểm thử |
|---|---|
| Startup/class loading | Startup time, class load count, transform duration |
| Runtime performance | Throughput, p50/p95/p99 latency, CPU, allocation rate, GC |
| Correctness | Return value, exception path, synchronization, class verification, module/loader compatibility |
| Operability | Agent startup failure, dynamic attach policy, disable/rollback, log/metric health |

Quy trình thực tế:

1. Chạy baseline không agent.
2. Chạy với agent nhưng instrumentation bị tắt để đo chi phí khởi tạo.
3. Chạy với bộ lọc và instrumentation đầy đủ.
4. Dùng workload đại diện và concurrency thực tế.
5. So sánh phân phối latency, không chỉ average.
6. Kiểm thử exception, cancellation, class loader plugin và module boundary.
7. Kiểm thử JDK/vendor/runtime mà sản phẩm hỗ trợ.
8. Thử gỡ transformer hoặc khởi động lại để xác nhận phương án rollback.

Không benchmark chỉ bằng một method nhỏ trong vòng lặp rồi kết luận overhead production. Workload thực tế có I/O, allocation, GC, contention và class loading khác biệt.

## 26. Triển khai agent an toàn trong production

Một agent chạy trong cùng process có quyền can thiệp sâu vào code path. Quy trình triển khai cần có:

- Agent JAR được version hóa và ký/kiểm tra nguồn gốc theo supply-chain policy.
- Manifest capability chỉ bật phần cần thiết.
- Startup option và agent arguments được quản lý bằng cấu hình triển khai.
- Allowlist package/class rõ ràng.
- Metric theo dõi transform count, transform duration, error và queue drop.
- Giới hạn buffer, queue, sampling và export timeout.
- Tắt hoặc giảm instrumentation khi agent gặp lỗi lặp lại.
- Canary rollout và khả năng rollback về cấu hình không agent.
- Kiểm tra tương thích JDK/class file version trước khi nâng cấp agent.

Agent không nên làm ứng dụng mất khả năng khởi động chỉ vì hệ thống telemetry ngoài bị lỗi, trừ khi agent là một thành phần bắt buộc của chính sách runtime. Quyết định fail-open/fail-fast phải được ghi rõ: một công cụ quan sát thường có thể degrade có kiểm soát, còn agent thực thi policy bảo mật có thể cần fail-closed.

Không tải agent JAR từ URL không xác thực hoặc cho phép người dùng tùy ý chỉ định đường dẫn agent.

## 27. Ví dụ manifest và transformer tối thiểu

Ví dụ manifest cho startup agent:

~~~text
Manifest-Version: 1.0
Premain-Class: example.agent.MonitoringAgent
Can-Redefine-Classes: false
Can-Retransform-Classes: false
~~~

Ví dụ này chỉ cần quan sát class load và không yêu cầu thay đổi các lớp đã nạp. Agent code:

~~~java
package example.agent;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.lang.instrument.IllegalClassFormatException;
import java.security.ProtectionDomain;

public final class MonitoringAgent {

    public static void premain(
            String agentArgs,
            Instrumentation instrumentation) {

        instrumentation.addTransformer(
            new ClassFileTransformer() {
                public byte[] transform(
                        ClassLoader loader,
                        String className,
                        Class<?> classBeingRedefined,
                        ProtectionDomain domain,
                        byte[] classfileBuffer)
                        throws IllegalClassFormatException {

                    if (className == null
                            || !className.startsWith("com/acme/")) {
                        return null;
                    }

                    // Chỉ ghi nhận metadata tối thiểu.
                    // Không sửa classfileBuffer.
                    return null;
                }
            }
        );
    }
}
~~~

Transformer này chưa biến đổi bytecode; nó minh họa vị trí lọc và callback. Khi bổ sung bytecode manipulation, cần dùng thư viện tương thích class file version, không sửa mảng đầu vào, tính lại frame khi cần và kiểm thử output trên các JDK mục tiêu.

Chạy agent:

~~~text
java -javaagent:monitoring-agent.jar -jar application.jar
~~~

Đặt option trước `-jar`. Có thể truyền tham số:

~~~text
java -javaagent:monitoring-agent.jar=mode=sample,rate=0.05 -jar application.jar
~~~

Agent cần parse và validate agentArgs; không dùng chuỗi tùy ý để kích hoạt class hoặc tải code từ nguồn ngoài.

## 28. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Instrument mọi class | Startup chậm, tăng rủi ro linkage | Filter sớm theo package/loader |
| Ghi log nặng trong transform | Class loading bị chặn bởi logging | Dùng diagnostic tối thiểu, không gọi logging framework nặng |
| Sửa trực tiếp classfileBuffer | Ảnh hưởng transformer khác | Trả byte array mới |
| Dựa vào className mà bỏ qua loader | Trộn class identity của plugin | Theo dõi loader identity |
| Transformer không thread-safe | Race khi nhiều lớp nạp đồng thời | Thiết kế state bất biến hoặc đồng bộ hẹp |
| Load helper trong transform gây recursion | Class circularity/linkage | Giảm dependency và pre-initialize có kiểm soát |
| Chèn hook mỗi lần retransform | Hook bị nhân đôi | Thiết kế transform xác định và idempotent |
| Không tính stack map frame | VerifyError | Dùng bytecode library phù hợp và kiểm thử verifier |
| Thêm field/method khi redefine | Bị JVM từ chối | Giữ schema lớp ổn định |
| Quên module access từ Java 9 | IllegalAccessError hoặc reflection failure | Dùng API công khai hoặc mở package tối thiểu |
| Chỉ kiểm tra average latency | Bỏ qua tail latency | Theo dõi p95/p99 và throughput |
| Queue telemetry không giới hạn | Heap tăng hoặc ứng dụng bị block | Queue bounded và drop policy |
| Dispose/gỡ transformer nhưng nghĩ lớp đã rollback | Bytecode đã instrument vẫn tồn tại | Retransform có kế hoạch hoặc restart |
| Dynamic attach không được phép | Agent không nạp được hoặc phát cảnh báo | Ưu tiên startup agent, kiểm tra JEP 451/runtime policy |
| Agent failure làm ứng dụng khởi động lỗi ngoài ý muốn | Mất availability | Chọn fail-open/fail-fast theo vai trò agent |

## 29. Bài tập tự kiểm tra

### Bài 1 — premain

`premain()` được gọi ở thời điểm nào khi dùng `-javaagent`?

**Đáp án:** Trước khi phương thức main của ứng dụng được gọi; agent có thể đăng ký transformer để quan sát các lớp được nạp sau đó.

### Bài 2 — agentmain

Khác biệt chính giữa agentmain và premain là gì?

**Đáp án:** agentmain là entry point khi agent được nạp vào JVM đang chạy thông qua cơ chế dynamic attach; premain chạy trong quá trình khởi động.

### Bài 3 — Transformer output

Khi không muốn biến đổi lớp, transform nên trả về gì?

**Đáp án:** null. Không sửa byte array đầu vào.

### Bài 4 — Class identity

Hai class cùng tên do hai class loader khác nhau định nghĩa có phải cùng một class không?

**Đáp án:** Không. Class identity gắn với tên và defining class loader.

### Bài 5 — Performance

Vì sao tracing mọi lần gọi method có thể làm tăng tail latency?

**Đáp án:** Mỗi invocation thêm CPU, allocation, synchronization hoặc queue/export work; các chi phí này cộng dồn và có thể tạo contention/GC.

### Bài 6 — Retransformation

Retransformation có cho phép thêm field vào class đã nạp không?

**Đáp án:** Không theo giới hạn redefinition chuẩn của JVM; schema lớp phải giữ ổn định.

### Bài 7 — Dynamic agent loading

JEP 451 từ JDK 21 thay đổi điều gì?

**Đáp án:** JDK 21 đưa ra cảnh báo khi agent được nạp động và chuẩn bị cho việc tăng cường chính sách integrity. Startup agent không phát cảnh báo này; cần kiểm tra runtime và opt-in nếu dynamic loading được cho phép.

### Bài 8 — Module system

Nếu agent cần reflection vào package của named module từ Java 9+, cần xem xét điều gì?

**Đáp án:** Module readability và package opens/exports; ưu tiên API công khai, chỉ mở package cần thiết qua cơ chế phù hợp như redefineModule khi được phép.

## 30. Ghi nhớ khi áp dụng trong Java hiện đại

**Java agent có thể thay đổi bytecode trong cùng JVM, nên hiệu năng, tính đúng và class loading phải được đánh giá cùng nhau.** Dùng premain và `-javaagent` cho instrumentation cần có từ đầu; dynamic attach chỉ bật khi có nhu cầu vận hành rõ ràng và được runtime policy cho phép.

Transformer cần lọc lớp sớm, không sửa byte array đầu vào, không phụ thuộc className mà bỏ qua loader, thread-safe và tránh nạp dependency trong callback. Bytecode mới phải vượt qua verifier, giữ semantics method, xử lý exception/synchronization đúng và tương thích module/class loader.

Retransform/redefine có capability và giới hạn schema; không xem chúng là hot reload tùy ý. Đo startup, throughput, tail latency, allocation, GC và chi phí class loading trên workload thật. Triển khai theo canary, theo dõi transform/telemetry health và chuẩn bị cách tắt agent hoặc rollback có kiểm soát.

Instrumentation API có từ Java 5 vẫn là nền tảng của tooling hiện đại. Các khả năng retransformation, module access và chính sách dynamic agent loading được bổ sung ở các release sau; hãy kiểm tra capability và tài liệu đúng JDK đang triển khai.

## 31. Tài liệu API tham khảo

- [Java Instrumentation API — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html)
- [ClassFileTransformer — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html)
- [JEP 451: Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451)
- [JDK 21 Release Notes — Dynamic Agent Loading](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html)
