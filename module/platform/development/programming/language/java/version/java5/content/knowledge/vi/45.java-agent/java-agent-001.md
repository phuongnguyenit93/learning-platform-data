# java.lang.instrument và mục đích quan sát, biến đổi bytecode

## 1. Instrumentation là gì?

Java Instrumentation API cho phép một agent làm việc với quá trình nạp class của JVM. Agent có thể quan sát class đang được định nghĩa, biến đổi bytecode trước khi class được JVM sử dụng và, nếu runtime hỗ trợ, thay đổi bytecode của một số class đã nạp.

API này nằm trong package `java.lang.instrument` và được đưa vào Java 5. Đây là một phần của Java Platform, không phải thư viện bytecode. JVM cung cấp đối tượng `Instrumentation` cho agent; agent dùng đối tượng đó để đăng ký transformer, kiểm tra capability và truy vấn một số thông tin về class.

Instrumentation hữu ích cho profiling, coverage, tracing, đo lường hành vi ứng dụng và tích hợp công cụ chẩn đoán. Nó cũng có thể thay đổi hành vi chương trình, vì vậy cần giới hạn phạm vi biến đổi, kiểm thử trên runtime mục tiêu và quản lý vòng đời agent cẩn thận.

## 2. Instrumentation giải quyết bài toán nào?

Trong một ứng dụng đang chạy, nhiều class được nạp từ nhiều class loader khác nhau. Nếu cần quan sát lời gọi method, thời gian thực thi hoặc đường đi của request, chỉ đọc source code không đủ: bytecode thực tế có thể đến từ dependency, framework, plugin hoặc class được sinh động.

Agent có thể can thiệp vào bytecode khi JVM định nghĩa class. Ví dụ, nó chèn lời gọi ghi nhận thời gian vào đầu/cuối method, thêm hook theo dõi hoặc ghi nhận sự kiện khi một class cụ thể được nạp.

Các tình huống thường gặp:

- Đo thời gian thực thi method trong môi trường kiểm thử.
- Thu thập coverage hoặc theo dõi đường đi của code.
- Thêm tracing hook để liên kết các lời gọi trong một request.
- Theo dõi việc nạp class và phân tích class loader.
- Tích hợp profiler, APM hoặc công cụ quan sát.
- Vá tương thích có kiểm soát cho một số class trong ứng dụng.

Agent không tự hiểu ngữ nghĩa nghiệp vụ. Công cụ phải xác định class/method nào được instrument và cách diễn giải dữ liệu thu thập.

## 3. Instrumentation API gồm những thành phần nào?

Các thành phần cốt lõi:

| Thành phần | Vai trò |
| --- | --- |
| Java agent | Thành phần được JVM nạp qua startup hoặc cơ chế attach |
| `Instrumentation` | Đối tượng JVM truyền cho agent để quản lý instrumentation |
| `ClassFileTransformer` | Callback nhận class bytes và có thể trả bytecode đã biến đổi |
| `ClassDefinition` | Gói class hiện có cùng bytecode mới cho thao tác redefine |
| `ClassFileTransformer` pipeline | Chuỗi transformer được JVM gọi theo quy tắc capability và thứ tự đăng ký |

Instrumentation API quản lý việc đưa transformer vào JVM và các thao tác class được hỗ trợ. Việc đọc/ghi cấu trúc bytecode thường cần một thư viện chuyên dụng như ASM hoặc Byte Buddy; không nên tự sửa byte array theo offset nếu không có parser và verifier phù hợp.

## 4. Agent nhận Instrumentation từ JVM

Startup agent thường khai báo phương thức `premain`:

~~~java
public final class Agent {
    public static void premain(
            String agentArgs, Instrumentation instrumentation) {
        AgentRuntime.start(agentArgs, instrumentation);
    }
}
~~~

JVM gọi `premain` trước khi gọi `main` của ứng dụng khi agent được khai báo bằng tùy chọn `-javaagent`. Đối tượng Instrumentation được JVM truyền vào; agent không tự tạo instance này.

JAR agent phải khai báo manifest entry `Premain-Class` trỏ tới lớp chứa premain. JVM cũng hỗ trợ chữ ký chỉ có String, nhưng chữ ký nhận cả String và Instrumentation là lựa chọn phù hợp khi agent cần dùng API.

## 5. Khởi chạy agent bằng -javaagent

Một lệnh khởi chạy có thể có dạng:

~~~text
java -javaagent:observability-agent.jar=mode=trace,level=basic -jar application.jar
~~~

Phần sau dấu bằng được truyền vào tham số `agentArgs` của premain. Agent tự phân tích chuỗi này theo định dạng cấu hình do nó định nghĩa; không nên giả định JVM tự phân tích thành map.

Có thể khai báo nhiều tùy chọn `-javaagent`. JVM gọi premain theo thứ tự các agent được chỉ định. Agent cần phối hợp với agent khác vì nhiều transformer có thể cùng tham gia pipeline của một class.

Nếu agent JAR sai manifest, không tìm thấy lớp agent hoặc premain thất bại, JVM có thể dừng quá trình khởi chạy. Cần kiểm tra manifest và test startup như một phần của triển khai.

## 6. Manifest và capability của agent

Manifest tối thiểu:

~~~text
Manifest-Version: 1.0
Premain-Class: com.example.agent.Agent
~~~

Agent có thể yêu cầu capability bổ sung bằng các thuộc tính manifest:

~~~text
Can-Redefine-Classes: true
Can-Retransform-Classes: true
Can-Set-Native-Method-Prefix: true
~~~

Các capability không phải quyền mặc định mà agent tự có. Runtime cần hỗ trợ và agent phải kiểm tra qua Instrumentation trước khi gọi API tương ứng.

Mốc phiên bản cần nhớ:

- Java 5 có Instrumentation, transformer và redefine class.
- Java 6 bổ sung retransformation, native method prefix và một số API agent liên quan.
- Java 9 bổ sung callback transformer có thông tin Module.
- Khả năng cụ thể vẫn phụ thuộc JVM implementation và cấu hình khởi chạy.

Chỉ yêu cầu capability mà agent thực sự sử dụng.

## 7. ClassFileTransformer là điểm quan sát bytecode

`ClassFileTransformer` nhận callback khi JVM xử lý class bytes. Trên Java 5 đến Java 8, callback có dạng:

~~~java
public byte[] transform(
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain protectionDomain,
        byte[] classfileBuffer)
        throws IllegalClassFormatException {
    return null;
}
~~~

Callback nhận class loader, tên class, class hiện hữu nếu đang redefine/retransform, protection domain và bytecode đầu vào.

Transformer tham gia quá trình định nghĩa, redefine hoặc retransform class; nó không phải callback cho mỗi lần khởi tạo object hay mỗi lần gọi method. Array class và primitive class không có class-file bytes thông thường để transformer xử lý. Nếu agent được nạp sau khi class đã load, transformer không tự chạy ngược trên class cũ; cần dùng redefine/retransform khi runtime hỗ trợ và class có thể sửa đổi.

`className` dùng internal name với dấu gạch chéo, ví dụ `com/example/Order`. `loader` có thể null đối với bootstrap class loader. `classfileBuffer` là bytecode class file, không phải source Java và không nên được diễn giải như chuỗi văn bản.

## 8. Quan sát class mà không biến đổi

Một transformer có thể chỉ ghi nhận metadata rồi trả null:

~~~java
public final class ObservingTransformer
        implements ClassFileTransformer {

    public byte[] transform(
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            ProtectionDomain protectionDomain,
            byte[] classfileBuffer)
            throws IllegalClassFormatException {

        if (className != null
                && className.startsWith("com/example/")) {
            recordClassLoad(className, loader);
        }
        return null;
    }
}
~~~

Trả null nghĩa là transformer này không thay đổi bytecode. Đây là cách phù hợp khi mục tiêu là quan sát class loading mà không can thiệp hành vi.

Không log mọi class đồng bộ trong callback. Một ứng dụng lớn có thể nạp hàng nghìn class; logging quá nhiều sẽ làm chậm startup và có thể kích hoạt thêm class loading. Dùng counter, sampling hoặc buffer chẩn đoán giới hạn.

## 9. Biến đổi bytecode trước khi JVM định nghĩa class

Nếu cần biến đổi, transformer trả về byte array class file mới. Bytecode phải hợp lệ, tương thích với class loader và thỏa các quy tắc verifier của JVM.

Một pipeline instrumentation có thể:

1. Nhận class bytes.
2. Kiểm tra class có thuộc phạm vi agent hay không.
3. Phân tích cấu trúc bằng bytecode library.
4. Chèn hoặc thay đổi instruction.
5. Tính lại stack map/frame và metadata cần thiết theo class file version.
6. Serialize thành byte array mới.
7. Trả byte array cho JVM.

Không sửa trực tiếp `classfileBuffer`. Nếu không có thay đổi, trả null. Nếu có thay đổi, trả array mới đã được kiểm tra. Trả byte array không hợp lệ có thể khiến JVM ném ClassFormatError, VerifyError hoặc lỗi liên kết.

## 10. Instrumentation không phải compiler hay bytecode toolkit

Instrumentation API không cung cấp API cấp cao để thêm instruction, đọc control flow, tính stack map frame hoặc chỉnh constant pool. Nó chỉ định nghĩa cách agent tham gia pipeline class và gọi các thao tác instrumentation được JVM hỗ trợ.

Trong thực tế, agent thường dùng bytecode toolkit được duy trì như ASM hoặc Byte Buddy. Cần chọn phiên bản thư viện tương thích với baseline JDK và class file version của ứng dụng.

Không tự viết bộ chỉnh bytecode bằng cách tìm chuỗi byte hoặc sửa offset. Một thay đổi nhỏ có thể ảnh hưởng constant pool index, branch offset, exception table, stack map frame và verifier.

## 11. Những gì agent có thể quan sát về class

Instrumentation cung cấp một số API truy vấn class:

- `getAllLoadedClasses()` trả danh sách class đã được JVM nạp và chưa unload.
- `getInitiatedClasses(ClassLoader)` trả class mà class loader cụ thể đã khởi tạo theo định nghĩa JVM.
- `isModifiableClass(Class)` kiểm tra class có thể được redefine/retransform theo capability hiện tại hay không.
- `getObjectSize(Object)` trả ước lượng kích thước nông của object theo implementation.

Danh sách class có thể lớn và thay đổi theo thời gian do class loading/unloading. Không giả định snapshot là danh sách bất biến hoặc bao gồm mọi class sẽ được nạp trong tương lai.

## 12. getObjectSize không phải retained size

`Instrumentation.getObjectSize(object)` trả về ước lượng số byte mà JVM dùng cho object được chỉ định. Đây là shallow size: không cộng kích thước của các object được tham chiếu từ field của object đó.

Kết quả phụ thuộc implementation và có thể bao gồm overhead nội bộ. Không dùng nó như phép đo chính xác heap retained size, kích thước đồ thị object hoặc lượng bộ nhớ sẽ được thu hồi khi object không còn reachable.

Để phân tích heap retention, dùng heap dump và công cụ phân tích heap phù hợp. Với profiling hiện đại, có thể kết hợp JFR hoặc profiler chuyên dụng thay vì tự duyệt object graph trong agent.

## 13. Redefine class đã nạp

Java 5 cho phép agent redefine class nếu runtime hỗ trợ và class mục tiêu có thể sửa đổi. Agent tạo `ClassDefinition` từ class hiện hữu và bytecode mới:

~~~java
ClassDefinition definition =
        new ClassDefinition(targetClass, replacementBytes);

instrumentation.redefineClasses(
        new ClassDefinition[] { definition });
~~~

Trước khi gọi, kiểm tra `isRedefineClassesSupported()` và `isModifiableClass(targetClass)`. API có thể ném các exception như ClassNotFoundException, UnmodifiableClassException hoặc lỗi định dạng/định nghĩa class.

Redefine class không giống thay source file rồi compile lại. JVM áp dụng bytecode mới theo các giới hạn schema của class redefinition.

## 14. Giới hạn schema khi redefine

Hot redefine thường cho phép thay đổi method body nhưng không cho phép tùy ý thay đổi cấu trúc class. Các thay đổi như thêm/xóa field hoặc method, đổi method signature, superclass hay interface thường không được hỗ trợ theo hợp đồng redefine chuẩn.

Các frame đang thực thi method cũ có thể tiếp tục hoàn tất với bytecode cũ; lời gọi sau đó có thể chạy phiên bản mới tùy thời điểm JVM áp dụng thay đổi.

Không dùng redefine như cơ chế triển khai mọi loại hot reload. Nếu cần thay đổi cấu trúc class, phải thiết kế cơ chế khác như class loader mới hoặc restart có kiểm soát.

## 15. Retransformation được bổ sung từ Java 6

Java 6 bổ sung `retransformClasses` và overload `addTransformer(transformer, canRetransform)`. Transformer cần được đăng ký ở nhóm retransformation-capable và manifest khai báo capability tương ứng.

Khi retransformation, JVM tạo lại đầu vào theo quy tắc API: output từ transformer incapable được JVM tái sử dụng; transformer capable được gọi lại. Vì vậy, retransformation không đơn giản là gọi lại toàn bộ chuỗi transformer như một lần class load mới.

Java 5 không có retransformation API. Nếu module cần giữ tương thích Java 5, chỉ dùng addTransformer một tham số và redefine theo capability sẵn có.

## 16. Transformer pipeline và nhiều agent

Nhiều agent có thể đăng ký transformer trong cùng JVM. JVM gọi transformer theo nhóm capability và thứ tự đăng ký trong từng nhóm; bytecode mà transformer trước trả về có thể trở thành đầu vào của transformer sau.

Do đó:

- Transformer không nên giả định bytecode đầu vào luôn là bytecode nguyên bản.
- Một transformer trả null để chuyển tiếp bytecode hiện tại.
- Một transformer trả byte array mới có thể ảnh hưởng transformer phía sau.
- Agent cần tránh phụ thuộc vào thứ tự cài đặt ngoài kiểm soát.
- Cần kiểm thử tương tác giữa các agent được triển khai cùng ứng dụng.

Gỡ transformer không tự khôi phục bytecode đã áp dụng. Rollback cần chiến lược redefine/retransform riêng và phải tính đến các transformer còn lại.

## 17. Class loader và phạm vi quan sát

Một tên class có thể được định nghĩa bởi nhiều class loader khác nhau. Hai class có cùng binary name nhưng do hai loader khác nhau định nghĩa là hai class identity khác nhau.

Khi quan sát hoặc instrument class, không chỉ dùng tên class làm khóa nếu cần phân biệt chính xác. Cân nhắc class loader identity và vòng đời của loader; cache mạnh class loader có thể ngăn class unloading.

Bootstrap class loader có thể được biểu diễn bằng null. Agent không nên giả định mọi class đều do application class loader nạp hoặc mọi dependency đều nhìn thấy từ cùng một loader.

## 18. Bootstrap class và thư viện hỗ trợ agent

Nếu transformer cần gọi helper class từ class được bootstrap loader định nghĩa, helper phải nhìn thấy được từ loader đó. Java Instrumentation cung cấp cơ chế nối JAR vào bootstrap class loader search path.

Từ Java 6, Instrumentation cung cấp `appendToBootstrapClassLoaderSearch(JarFile)` (trên Java 5 có thể dùng thuộc tính manifest `Boot-Class-Path` khi cần). Ví dụ:

~~~java
private static JarFile helperJar;

static void installBootstrapHelper(Instrumentation instrumentation)
        throws IOException {
    helperJar = new JarFile("agent-bootstrap-helper.jar");
    instrumentation.appendToBootstrapClassLoaderSearch(helperJar);
    // Không đóng JarFile trước khi JVM kết thúc.
}
~~~

JVM có thể cần đọc JAR này trong suốt vòng đời tiến trình. Đóng JarFile sớm có thể khiến class chưa được nạp từ JAR không còn truy cập được. Agent nên giữ reference tới JarFile và để nó mở cho đến khi JVM kết thúc.

Việc đưa thư viện vào bootstrap namespace có rủi ro xung đột tên class và ảnh hưởng toàn JVM. Chỉ làm khi có yêu cầu kỹ thuật rõ ràng, đóng gói dependency tối thiểu và tránh đưa phiên bản thư viện phổ biến vào bootstrap path một cách tùy tiện.

Với phần lớn agent ứng dụng, giữ helper trong class loader riêng của agent và giới hạn class được biến đổi là lựa chọn an toàn hơn.

## 19. Hiệu năng và độ ổn định

Transformer chạy trên đường class loading hoặc class instrumentation. Một callback chậm có thể kéo dài startup, làm chậm deploy plugin hoặc tạo contention khi nhiều class được nạp đồng thời.

Thực hành tốt:

- Lọc class sớm trước khi phân tích bytecode.
- Không thực hiện network/file I/O đồng bộ trong callback.
- Tránh lock toàn cục và mutable state không đồng bộ.
- Cache có giới hạn và xử lý class loader lifecycle.
- Không instrument chính agent và bytecode toolkit của nó.
- Đo overhead bằng workload đại diện.
- Có cơ chế tắt/gỡ transformer khi phát hiện lỗi.

Không biến callback thành nơi thực hiện logic nghiệp vụ hoặc gọi dịch vụ từ xa.

## 20. An toàn và quyền hạn của Java agent

Agent chạy trong cùng JVM và có thể quan sát hoặc thay đổi hành vi class theo capability được cấp. Vì vậy, agent là thành phần có mức tin cậy cao.

Chỉ cài agent từ nguồn tin cậy, kiểm tra chữ ký/hash artifact theo quy trình triển khai và giới hạn quyền truy cập file cấu hình/secret. Không nạp agent do request người dùng điều khiển.

Dynamic attach có thể bị giới hạn bởi policy runtime hoặc môi trường triển khai. Không dùng agent để vượt qua sandbox hoặc kiểm soát bảo mật của ứng dụng.

## 21. Dynamic agent và thay đổi theo phiên bản JDK

Java 6 bổ sung entry point `agentmain` và Attach API trong hệ sinh thái JDK để nạp agent vào JVM đang chạy. Cơ chế này khác startup agent qua `premain` và `-javaagent`.

Trên JDK hiện đại, dynamic agent loading chịu nhiều kiểm soát hơn. JDK 21 phát cảnh báo khi agent được nạp động theo JEP 451; các bản phát hành tương lai có thể hạn chế việc cho phép dynamic loading mặc định. Startup agent khai báo rõ bằng -javaagent là con đường phù hợp hơn cho instrumentation được lên kế hoạch trước.

Không giả định attach luôn được phép. Kiểm tra JDK, quyền tiến trình, công cụ attach và policy của môi trường triển khai.

## 22. Instrumentation khác Reflection, JMX và JVMTI

| Công nghệ | Mục đích chính | Khả năng |
| --- | --- | --- |
| Reflection | Khám phá và gọi thành phần Java ở runtime | Đọc metadata class/member và truy cập theo quyền được phép |
| Instrumentation | Tham gia pipeline class và biến đổi bytecode | Transformer, redefine/retransform và truy vấn class |
| JMX/MXBean | Quản trị và giám sát trạng thái runtime | Attribute, operation, notification và metric |
| JVMTI | Giao diện native cho công cụ VM | Debugger, profiler và sự kiện VM ở mức thấp |
| JFR | Thu thập sự kiện runtime có cấu trúc | Phân tích CPU, allocation, GC, lock và latency theo event |

Chọn công cụ theo câu hỏi cần trả lời. Nếu chỉ cần đọc heap usage hoặc GC count, MXBean phù hợp hơn việc instrument bytecode. Nếu cần chèn hook vào method, Instrumentation kết hợp bytecode toolkit có thể phù hợp. Nếu cần debug native/VM sâu, JVMTI là lớp khác.

## 23. Khi nào nên dùng và khi nào không nên dùng?

Nên cân nhắc Instrumentation khi:

- Cần quan sát method/class mà không sửa source ứng dụng.
- Cần tích hợp profiler, APM, coverage hoặc tracing agent.
- Cần biến đổi class có phạm vi rõ và có test bytecode.
- Có quy trình triển khai, kiểm soát agent và rollback.

Không nên chọn Instrumentation chỉ để đọc vài metric mà MXBean đã cung cấp. Không dùng bytecode weaving cho thay đổi nghiệp vụ thông thường nếu có thể sửa code hoặc dùng extension point rõ ràng hơn.

Chi phí vận hành gồm tương thích JDK, xung đột agent, startup overhead, class loader và rủi ro bytecode. Cần tính các chi phí này trong quyết định kiến trúc.

## 24. Kiểm thử và chẩn đoán agent

Một agent cần được kiểm thử trên đúng JDK, class file version, class loader và tập agent cùng triển khai.

Ma trận kiểm thử nên có:

| Trường hợp | Điều cần xác minh |
| --- | --- |
| Class mới được load | Transformer nhận đúng class và loader |
| Class ngoài phạm vi | Transformer trả null |
| Class mục tiêu | Bytecode mới vượt qua verifier |
| Nhiều class loader | Không trộn class identity/cache |
| Nhiều transformer | Thứ tự và tương tác đúng kỳ vọng |
| Class không modifiable | Agent xử lý capability rõ ràng |
| Retransformation Java 6+ | Transformer capability và output đúng |
| Agent khởi tạo lỗi | JVM/ứng dụng thất bại có chẩn đoán |
| Tắt agent | Transformer được gỡ và tài nguyên được giải phóng |
| Startup overhead | Thời gian nạp class không tăng bất thường |

Không kiểm tra chỉ trên một ứng dụng mẫu nhỏ. Thử workload có nhiều class, plugin, framework và nhiều class loader.

## 25. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi Instrumentation là bytecode toolkit | Không có API parser/emitter cấp cao | Dùng bytecode library phù hợp |
| Coi class bytes là source text | Hỏng định dạng và metadata | Xử lý class file bằng parser |
| Không lọc class | Tăng startup overhead và rủi ro | Chỉ instrument phạm vi cần thiết |
| Giả định className luôn khác null | Có thể lỗi với một số class đặc biệt | Kiểm tra null và loader |
| Sửa trực tiếp input byte array | Ảnh hưởng pipeline transformer | Tạo byte array output mới |
| Trả bytecode chưa verify | ClassFormatError/VerifyError | Kiểm tra output và test đúng JDK |
| Coi getObjectSize là retained size | Đánh giá sai bộ nhớ | Dùng heap dump/profiler cho object graph |
| Coi redefine thêm được field/method | Thao tác bị từ chối | Tuân thủ schema restriction |
| Coi remove transformer rollback bytecode | Class đã load vẫn dùng bytecode cũ | Có kế hoạch retransform/redefine riêng |
| Dùng API Java 6 trong Java 5 | Không biên dịch | Ghi rõ version boundary |
| Instrument chính agent | Đệ quy hoặc lỗi class loading | Loại trừ package agent/toolkit |
| Bỏ qua agent khác | Xung đột bytecode | Kiểm thử pipeline đầy đủ |
| Nạp dynamic agent tùy tiện | Vi phạm policy runtime hoặc bị chặn | Ưu tiên startup agent và quy trình tin cậy |

## 26. Bài tập thực hành

**Bài tập 1 — Startup agent tối thiểu.** Tạo agent JAR khai báo Premain-Class, nhận Instrumentation và in ra danh sách một số class đã load. Chạy ứng dụng với -javaagent.

**Bài tập 2 — Quan sát class loading.** Đăng ký transformer chỉ ghi nhận class name thuộc package test và trả null. Xác minh class load không đổi hành vi.

**Bài tập 3 — Bytecode instrumentation.** Dùng ASM hoặc Byte Buddy chèn hook đo thời gian vào một method nhỏ. Kiểm tra bytecode output và verifier trên JDK mục tiêu.

**Bài tập 4 — Class loader.** Nạp cùng binary name qua hai class loader khác nhau. Xác minh agent phân biệt hai class identity và không giữ loader ngoài vòng đời cần thiết.

**Bài tập 5 — Đo shallow size.** Gọi getObjectSize cho object chứa tham chiếu tới một object khác. Giải thích vì sao kết quả không phải tổng retained size.

**Bài tập 6 — Redefine giới hạn.** Thử thay method body của class đã load. Sau đó thử thêm field và ghi nhận giới hạn schema của JVM.

**Bài tập 7 — Nhiều transformer.** Đăng ký hai transformer có thứ tự xác định. Ghi nhận bytecode đầu vào/đầu ra và chứng minh transformer sau có thể nhận output của transformer trước.

**Bài tập 8 — Capability theo JDK.** Chạy cùng agent trên baseline Java 5 và JDK mới. Phân biệt redefine, retransformation và Module-aware callback theo phiên bản.

**Bài tập 9 — So sánh công cụ.** Dùng MXBean cho GC/heap metrics, JFR cho event profiling và Instrumentation cho một hook method. Ghi nhận công cụ phù hợp nhất cho từng câu hỏi.

**Bài tập 10 — Đo overhead.** So sánh startup và throughput khi agent tắt, chỉ quan sát và biến đổi bytecode. Đặt ngưỡng overhead và cơ chế tắt agent khi vượt giới hạn.

## 27. Ghi nhớ

- `java.lang.instrument` là API chuẩn có từ Java 5 để agent quan sát và biến đổi class trong JVM.
- JVM truyền `Instrumentation` cho agent qua premain; dynamic agent dùng agentmain trên runtime hỗ trợ.
- `ClassFileTransformer` nhận class bytes; trả null nếu không thay đổi và trả byte array hợp lệ nếu có biến đổi.
- Instrumentation không phải bytecode parser/emitter; dùng thư viện chuyên dụng để sửa class file.
- API quan sát loaded classes và getObjectSize không cung cấp retained heap graph hoặc profiling event chi tiết.
- Redefine class chịu schema restriction; retransformation được bổ sung từ Java 6.
- Java 9 bổ sung Module-aware transformer callback; không dùng kiểu Module trong source Java 5.
- Transformer có thể tương tác với agent khác, class loader và class loading concurrency.
- Agent là thành phần có mức tin cậy cao; giới hạn nguồn nạp, phạm vi transform và overhead.
- Dùng MXBean/JMX/JFR/JVMTI khi chúng phù hợp hơn với nhu cầu giám sát hoặc chẩn đoán.
- Ưu tiên startup agent có kế hoạch rõ; dynamic attach chịu policy runtime mới.

