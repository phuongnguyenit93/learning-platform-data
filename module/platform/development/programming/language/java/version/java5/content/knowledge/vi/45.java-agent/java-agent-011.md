# getObjectSize và ý nghĩa kích thước ước lượng

## 1. getObjectSize đo phần nào của một object?

Java Agent có thể nhận một đối tượng `Instrumentation` khi JVM khởi động agent. Interface này cung cấp nhiều khả năng quan sát và can thiệp runtime; một method chuyên biệt là `getObjectSize(Object)`.

Method trả về một giá trị `long` biểu diễn **ước lượng phụ thuộc implementation** về lượng bộ nhớ mà chính object được chỉ định tiêu thụ. Trong thực hành, người ta thường gọi đây là shallow size: kích thước gắn với object đó, không phải toàn bộ object graph mà nó tham chiếu.

Kết quả không phải phép đo chính xác theo đặc tả Java. Nó có thể bao gồm một phần hoặc toàn bộ overhead của object tùy implementation, và không bao gồm storage của các object được tham chiếu. Không dùng nó để suy ra tổng heap, retained size hoặc mức RAM process đang chiếm.

API `java.lang.instrument` được đưa vào từ Java 5 và vẫn áp dụng trong JDK hiện đại. Bài này tập trung vào cách lấy `Instrumentation` qua startup agent, diễn giải kết quả đúng phạm vi và chọn công cụ khác khi cần phân tích sâu hơn.

## 2. Vì sao kết quả chỉ là ước lượng?

Ngôn ngữ Java không quy định object phải có layout byte cụ thể trong heap. JVM được phép chọn cách biểu diễn object, field, reference, array header và alignment phù hợp implementation.

Kích thước thực tế có thể chịu ảnh hưởng bởi:

- JVM implementation và phiên bản runtime.
- Kiến trúc 32-bit hoặc 64-bit.
- Object header và cách biểu diễn class metadata/reference.
- Compressed ordinary object pointers hoặc compressed class pointers nếu JVM hỗ trợ và bật.
- Object alignment và padding.
- Kiểu field, số lượng field và cách sắp xếp field do VM lựa chọn.
- Cấu trúc array và số phần tử.
- Các tùy chọn JVM ảnh hưởng object layout.

Vì vậy, cùng một class có thể có kết quả khác nhau giữa hai JVM, hai cấu hình hoặc hai phiên bản runtime. Không lưu một con số đo được rồi xem đó là kích thước cố định của class trong mọi môi trường.

## 3. Phân biệt shallow size, deep size và retained size

Ba khái niệm thường bị nhầm lẫn:

| Khái niệm | Ý nghĩa | getObjectSize có cung cấp trực tiếp? |
| --- | --- | --- |
| Shallow size | Ước lượng storage của chính một object | Có, theo implementation |
| Deep size | Tổng kích thước của object và các object có thể đi tới từ nó | Không |
| Retained size | Lượng heap có thể được thu hồi nếu object hoặc nhóm object bị loại khỏi graph reachability | Không |

Ví dụ, một object `Order` giữ reference đến `Customer` và một array `Item[]`. `getObjectSize(order)` không cộng kích thước object Customer hay các Item. Nó chỉ ước lượng object Order được truyền vào.

Deep size cần duyệt object graph, tránh đếm trùng object được nhiều nhánh tham chiếu và xử lý chu trình. Retained size còn cần phân tích quan hệ dominator trong heap graph; không thể tính bằng cách cộng shallow size của vài object tùy ý.

## 4. Lấy Instrumentation từ Java Agent

Ứng dụng thông thường không tự tạo được một instance `Instrumentation` bằng constructor. JVM truyền instance này cho agent ở entry point `premain` khi agent được nạp lúc khởi động.

Một wrapper tối giản:

~~~java
package example.agent;

import java.lang.instrument.Instrumentation;

public final class SizeAgent {
    private static volatile Instrumentation instrumentation;

    private SizeAgent() {
    }

    public static void premain(
            String agentArgs,
            Instrumentation inst) {
        instrumentation = inst;
    }

    public static long sizeOf(Object value) {
        if (value == null) {
            throw new IllegalArgumentException(
                    "value must not be null");
        }

        Instrumentation current = instrumentation;
        if (current == null) {
            throw new IllegalStateException(
                    "SizeAgent was not started with -javaagent");
        }

        return current.getObjectSize(value);
    }
}
~~~

`premain(String, Instrumentation)` là entry point chuẩn cho startup agent. Trường static volatile publish instance cho code ứng dụng đọc sau khi JVM gọi premain. Wrapper kiểm tra null là chính sách của ví dụ; không diễn giải đó là quy tắc kích thước object do JVM cam kết.

Agent nên giữ phần khởi tạo nhỏ và không thực hiện công việc nặng trong premain. Nếu khởi tạo agent thất bại, JVM có thể không khởi chạy ứng dụng như mong đợi; hãy log lỗi cấu hình rõ ràng và tránh để agent âm thầm trả số liệu giả.

## 5. Khai báo Premain-Class trong manifest

JAR agent cần manifest khai báo lớp có method premain. Ví dụ nội dung manifest:

~~~text
Manifest-Version: 1.0
Premain-Class: example.agent.SizeAgent
~~~

Tên lớp phải khớp package và class đã biên dịch. Manifest cần được đóng gói đúng trong file JAR; chỉ đặt class vào classpath mà không khai báo `Premain-Class` thì JVM không biết entry point để gọi.

Startup agent được truyền bằng tùy chọn `-javaagent`:

~~~text
java -javaagent:size-agent.jar -cp "size-agent.jar;application.jar" example.app.Main
~~~

Ví dụ classpath dùng dấu chấm phẩy theo Windows. Trên Linux/macOS, dấu phân tách classpath thường là dấu hai chấm. Đưa agent JAR vào classpath trong ví dụ để ứng dụng có thể gọi wrapper `SizeAgent.sizeOf()`; một hệ thống khác có thể dùng bridge/API riêng để ứng dụng truy cập kết quả.

Có thể truyền tham số agent sau dấu bằng, ví dụ `-javaagent:size-agent.jar=mode=sample`. JVM chuyển chuỗi đó vào `agentArgs`; việc parse và xác thực tham số là trách nhiệm của agent.

## 6. Gọi getObjectSize trong ứng dụng

Sau khi JVM đã gọi premain, code ứng dụng có thể dùng wrapper:

~~~java
Object value = new Object();

long estimatedBytes = SizeAgent.sizeOf(value);

System.out.println(
        "Estimated shallow size: " + estimatedBytes + " bytes");
~~~

Kết quả là số byte ước lượng theo JVM đang chạy. Không khẳng định một giá trị cụ thể như 16 hoặc 24 byte trong tài liệu hay test portable, vì layout phụ thuộc implementation và cấu hình.

Nếu agent chưa được nạp bằng `-javaagent`, wrapper sẽ báo lỗi trạng thái. Không thay lỗi này bằng giá trị mặc định 0; số 0 có thể bị hiểu nhầm là object không chiếm bộ nhớ.

## 7. Đo object có reference không đồng nghĩa đo object được tham chiếu

Ví dụ một object chứa field primitive và reference:

~~~java
public final class PayloadHolder {
    int sequence;
    boolean active;
    byte[] payload;
}

PayloadHolder holder = new PayloadHolder();
holder.sequence = 7;
holder.active = true;
holder.payload = new byte[1024];

long holderSize = SizeAgent.sizeOf(holder);
long payloadArraySize = SizeAgent.sizeOf(holder.payload);

System.out.println("Holder: " + holderSize);
System.out.println("Payload array: " + payloadArraySize);
~~~

`holderSize` là ước lượng storage của holder, trong đó layout có thể chứa slot reference cho field payload. Nó không cộng toàn bộ byte của array payload.

`payloadArraySize` là phép đo riêng cho array object. Không cộng hai số này rồi khẳng định đó là deep size của toàn graph nếu còn object khác được tham chiếu, object dùng chung, chu trình hoặc storage ngoài heap.

## 8. Array là một object riêng

Trong Java, array cũng là object. Với array primitive, phần storage của các phần tử nằm trong array object theo layout của JVM. Với array reference, array giữ các reference; các object đích vẫn là object riêng.

~~~java
int[] numbers = new int[100];
String[] names = new String[20];

long numbersSize = SizeAgent.sizeOf(numbers);
long namesArraySize = SizeAgent.sizeOf(names);

System.out.println("int[] estimate: " + numbersSize);
System.out.println("String[] estimate: " + namesArraySize);
~~~

Hai array có header và phần tử theo kiểu khác nhau; kết quả vẫn phụ thuộc implementation, alignment và cách biểu diễn reference. `getObjectSize(names)` không cộng nội dung String mà các phần tử names trỏ tới.

Đừng tính kích thước array bằng công thức tự đoán như header cố định cộng số phần tử nhân kích thước primitive/reference cố định nếu mục tiêu là đo trên nhiều JVM. Dùng method trong runtime thực tế hoặc công cụ chuyên dụng để quan sát layout.

## 9. Primitive không phải object truyền vào method

`getObjectSize` nhận tham số kiểu `Object`. Primitive như `int`, `long` hay `boolean` không thể truyền trực tiếp; nếu boxing tạo wrapper object thì method đo wrapper object đó.

Ví dụ:

~~~java
int count = 10;
Integer boxed = Integer.valueOf(count);

long boxedSize = SizeAgent.sizeOf(boxed);
~~~

Kết quả không phải "kích thước của int". Nó là ước lượng cho instance Integer được truyền vào. Boxing có thể tái sử dụng object cache theo implementation/API rules ở một số giá trị; không suy luận mỗi lần gọi valueOf luôn tạo một object mới.

Nếu muốn đo layout của array primitive, truyền chính array như `int[]`. Không tạo wrapper chỉ để đo primitive vì phép đo khi đó trả lời một câu hỏi khác.

## 10. Vì sao object header và alignment làm kết quả thay đổi?

Một object thường cần metadata để JVM nhận diện class, quản lý trạng thái đồng bộ, identity hash code hoặc thông tin runtime khác. Cách bố trí và kích thước các thành phần này không phải hợp đồng của ngôn ngữ Java.

Sau header là các field và padding cần thiết để thỏa alignment. Hai class có cùng số field nhưng kiểu field và cách sắp xếp khác nhau có thể có layout khác. Thay đổi cấu hình compressed references hoặc object alignment cũng có thể làm kết quả khác.

Không dùng phép đo của một máy developer để cố định giới hạn memory cho production trên một loại JVM khác. Đo trên đúng runtime, kiến trúc, flag và workload mục tiêu, rồi xem kết quả như dữ liệu so sánh trong môi trường đó.

## 11. getObjectSize không phải phép đo allocation rate

`getObjectSize` trả ước lượng kích thước một object được truyền vào tại thời điểm gọi. Nó không cho biết:

- Có bao nhiêu object được tạo mỗi giây.
- Allocation đến từ method hoặc call site nào.
- Object sống bao lâu.
- Bao nhiêu object đã được GC thu hồi.
- Object nào giữ tham chiếu khiến graph còn reachable.
- Tổng lượng allocation trong một request.

Muốn đo allocation rate hoặc tìm allocation hot spot, dùng profiler hoặc event recording phù hợp, chẳng hạn JDK Flight Recorder trên JDK hỗ trợ. Chọn event và stack trace theo mục tiêu vì profiling cũng có overhead.

## 12. getObjectSize không phải retained heap

Một object có shallow size nhỏ có thể giữ một graph rất lớn. Ví dụ một cache entry nhỏ có reference đến một collection chứa hàng triệu object. Shallow size của cache entry không thể phản ánh lượng heap mà cache giữ lại.

Retained size cần phân tích heap graph và quan hệ dominator: object nào là điểm giữ duy nhất khiến một tập object còn reachable. Dùng heap dump và công cụ phân tích heap phù hợp để xem retained size, dominator tree và paths to GC roots.

Không dùng phép cộng shallow size làm thay thế heap dump. Hai object có thể tham chiếu cùng một object thứ ba; cộng graph độc lập có thể đếm trùng. Chu trình tham chiếu cũng khiến phép duyệt đơn giản bị lặp vô hạn nếu không có identity-based visited set.

## 13. Không xây generic deep-size walker bằng reflection một cách tùy tiện

Có thể nghĩ đến việc duyệt field bằng reflection rồi gọi `getObjectSize` cho từng object. Cách làm tổng quát khó đúng và dễ gây tác dụng phụ:

- Phải xử lý chu trình và object được nhiều nhánh cùng tham chiếu.
- Phải bỏ qua primitive field vì primitive không phải object riêng.
- Phải quyết định cách tính array và phần tử reference.
- Static field không thuộc object instance đang đo.
- Reflection vào private field của module JDK có thể bị strong encapsulation chặn.
- Một số object giữ native memory hoặc tài nguyên ngoài heap.
- Đang duyệt thì ứng dụng có thể thay đổi object graph.
- Classloader, proxy, collection nội bộ và cấu trúc VM có thể làm phép duyệt thiếu hoặc đếm sai.

Nếu cần deep/retained size, ưu tiên profiler và heap analyzer được thiết kế cho mục tiêu đó. Chỉ viết graph walker cho cấu trúc ứng dụng đã biết, trong môi trường kiểm thử, có quy tắc identity và concurrency rõ ràng.

## 14. Kết quả không đại diện native memory

Object heap có thể chứa reference đến tài nguyên ngoài heap, ví dụ direct buffer, native allocation hoặc handle tới thư viện native. Đo object wrapper bằng `getObjectSize` không đo toàn bộ native allocation mà wrapper quản lý.

Ví dụ một `ByteBuffer` direct có object metadata trên heap nhưng vùng data backing có thể được cấp phát ngoài heap. Kích thước object ByteBuffer không phải dung lượng native buffer.

Khi phân tích process memory, ghép heap metrics với native memory tracking hoặc công cụ hệ điều hành/JDK phù hợp. Không cộng object wrapper size để suy ra RSS, committed native memory hoặc container memory usage.

## 15. Khi nào getObjectSize hữu ích?

Method này hữu ích cho các phép so sánh có kiểm soát:

- So sánh footprint tương đối của một số loại instance trên cùng JVM.
- Quan sát ảnh hưởng của field layout trong một thử nghiệm.
- Ước lượng shallow size để lập giả thuyết về chi phí object.
- Kiểm tra một array/object cụ thể trong diagnostic tool.
- Hỗ trợ nghiên cứu layout cùng JOL hoặc profiler.

Nó không phù hợp làm nguồn duy nhất cho:

- Tính chính xác dung lượng heap cần cấp.
- Ước lượng retained size của cache hoặc session.
- Alert OOM theo tổng object size đã cộng thủ công.
- Đo allocation rate trong hot path.
- So sánh byte tuyệt đối giữa các vendor/JDK/flag khác nhau.

Dùng method theo đúng câu hỏi mà nó trả lời; nếu câu hỏi khác, chọn công cụ tương ứng.

## 16. Không gọi trong hot path hoặc mỗi request

Mặc dù API đơn giản, gọi nó liên tục trong logic nghiệp vụ có thể tạo overhead và làm code phụ thuộc vào instrumentation agent. Một hệ thống giám sát có thể tự làm tăng tải nếu đo từng object mới tạo trong mọi request.

Thực hành phù hợp:

- Chỉ đo khi có mục tiêu chẩn đoán rõ.
- Lấy mẫu object đại diện thay vì đo mọi instance.
- Thực hiện trong diagnostic path hoặc benchmark riêng.
- Không gửi từng object size như metric có label ID duy nhất.
- Đo overhead của agent và collector.
- Tắt hoặc giảm instrumentation sau khi điều tra nếu không còn cần.

Nếu cần số liệu allocation liên tục, dùng profiler/event instrumentation được thiết kế cho allocation telemetry thay vì thêm một lời gọi `getObjectSize` sau mỗi constructor.

## 17. Đo mẫu phải giữ đúng đối tượng và workload

Khi so sánh hai class, tạo instance theo cùng điều kiện và đo trên cùng runtime. Tránh so sánh một object đã được khởi tạo đầy đủ với object khác mới khởi tạo một phần nếu cấu trúc thực tế khác nhau.

Một phép đo có kiểm soát nên ghi lại:

- JVM vendor và version.
- Kiến trúc và các flag ảnh hưởng layout.
- Class và trạng thái object.
- Kích thước array hoặc số field có liên quan.
- Agent version và cách nạp agent.
- Số mẫu, phân bố kết quả và cách tổng hợp.
- Workload và thời điểm đo.

Không dùng một lần gọi làm kết luận tổng quát. Kết quả vẫn là implementation-specific estimate; lặp lại giúp quan sát tính ổn định trong cùng môi trường, không biến nó thành hợp đồng portable.

## 18. Benchmark cần tránh nhầm lẫn với phép đo layout

Nếu mục tiêu là so sánh hiệu năng hoặc allocation của các cấu trúc dữ liệu, benchmark phải tách khỏi phép đo object size. Benchmark có thể bị ảnh hưởng bởi JIT compilation, warmup, dead-code elimination, escape analysis, GC và tải nền.

Dùng JMH cho benchmark microbenchmark khi phù hợp. JMH là công cụ benchmark bên ngoài JDK, không phải API Java Agent. Đo thời gian thực thi bằng benchmark không đồng nghĩa đo chính xác footprint; `getObjectSize` cũng không phải benchmark throughput.

Một quy trình có thể gồm:

1. Dùng JMH để đo throughput/latency hoặc allocation rate theo benchmark phù hợp.
2. Dùng `getObjectSize` để khảo sát shallow size của instance đại diện.
3. Dùng JFR/profiler để tìm allocation call site.
4. Dùng heap dump để phân tích retained size nếu cần.
5. Ghi nhận runtime, flags và phiên bản công cụ cho mọi kết quả.

## 19. JOL và profiler có vai trò khác nhau

Java Object Layout (JOL) là thư viện chẩn đoán ngoài JDK, thường dùng để quan sát object layout, field offset, padding và footprint theo JVM đang chạy. JOL có thể giúp hiểu vì sao hai class có layout khác nhau, nhưng kết quả vẫn phụ thuộc runtime và cấu hình.

Profiler và heap analyzer tập trung vào những câu hỏi rộng hơn như allocation, retained heap, dominator tree, GC roots và object graph. JFR cung cấp event timeline tùy phiên bản JDK và recording configuration.

Phân biệt nguồn dữ liệu:

| Công cụ/API | Câu hỏi phù hợp |
| --- | --- |
| `Instrumentation.getObjectSize` | Ước lượng storage của một object |
| JOL | Quan sát layout object trong runtime cụ thể |
| JFR/profiler | Allocation, GC, thread, lock và event timeline |
| Heap dump analyzer | Object graph, dominator và retained size |
| OS/container metrics | RSS, native/process memory và giới hạn container |

Không xem JOL là API chuẩn hoặc cam kết layout của Java. Dùng thư viện/tool version tương thích với JDK mục tiêu và chạy trong môi trường chẩn đoán được kiểm soát.

## 20. Java 5, Java 9 và các mốc phiên bản cần phân biệt

API `java.lang.instrument` và `Instrumentation.getObjectSize` có từ Java 5. Trên runtime Java 5 đến Java 8, ứng dụng dùng classpath và startup agent theo mô hình trước module system.

Từ Java 9, Java platform được tổ chức thành module; API instrumentation thuộc module `java.instrument`. Code trong named module cần khai báo dependency tương ứng:

~~~java
module example.application {
    requires java.instrument;
}
~~~

Nếu agent/application chạy trên classpath, không cần tạo module descriptor chỉ để dùng API này. Java 9 đưa module system vào platform; strong encapsulation đối với JDK internals được bật mặc định từ Java 17 sau giai đoạn chuyển tiếp. Vì vậy, không dựa vào private field của JDK để tính deep size hoặc mở rộng quyền truy cập nội bộ chỉ để đọc object layout.

JDK hiện đại tiếp tục hỗ trợ startup agent và Instrumentation API. Tuy nhiên, hành vi agent loading, Attach API và các công cụ chẩn đoán có thể thay đổi theo JDK. Ghi rõ runtime mục tiêu thay vì suy ra mọi tính năng hiện có từ mốc Java 5.

## 21. Ưu tiên startup agent thay vì dynamic attach tùy tiện

Với hệ thống đã biết cần agent, lựa chọn dễ dự đoán là nạp lúc khởi động bằng `-javaagent`. Agent được JVM gọi `premain` trước khi application main chạy và có thể công bố Instrumentation cho ứng dụng.

Cách tải agent động dùng `agentmain` và Attach API thuộc nhóm tooling/runtime có điều kiện riêng. JDK 21 bắt đầu cảnh báo về việc tải agent động trong tiến trình đang chạy; chính sách cho phép có thể phụ thuộc phiên bản và cấu hình runtime. Không thiết kế production mới dựa vào việc attach tùy ý mà không có quy trình quản trị rõ ràng.

Nếu vận hành cần dynamic attach, kiểm tra tài liệu đúng JDK, quyền OS, module/tooling và cờ cho phép tương ứng. Không tắt cảnh báo hoặc nới chính sách runtime một cách mặc định. Agent khởi động có chủ đích thường dễ audit, kiểm thử và tái lập hơn.

## 22. Module và class visibility khi đóng gói agent

Trong ví dụ, agent JAR vừa là `-javaagent` vừa nằm trong classpath để ứng dụng gọi `SizeAgent`. Đây là cách đơn giản cho bài thực hành, nhưng hệ thống lớn có thể tách agent implementation và API bridge.

Nếu tách JAR, cần đảm bảo class bridge được chia sẻ đúng classloader. Hai class cùng tên được nạp bởi hai classloader khác nhau vẫn là hai kiểu khác nhau trong JVM; việc truyền static state qua nhầm classloader có thể khiến ứng dụng thấy instrumentation chưa được khởi tạo.

Với named module, khai báo module dependency và kiểm tra visibility theo thiết kế. Không mở toàn bộ module nội bộ chỉ để đọc object size; method `getObjectSize` không yêu cầu truy cập private field của object.

## 23. Bảo mật và vòng đời của agent

Agent chạy trong tiến trình ứng dụng và nhận quyền theo môi trường thực thi của tiến trình. Một agent có thể đọc dữ liệu runtime hoặc dùng các khả năng instrumentation khác nếu được cấp; chỉ cài agent từ nguồn tin cậy.

Các nguyên tắc:

- Bảo vệ agent JAR, manifest và thư mục triển khai.
- Kiểm tra hash/signature theo quy trình supply chain của tổ chức.
- Không nhận agent path hoặc agent arguments tùy ý từ request người dùng.
- Hạn chế quyền attach vào process production.
- Không expose object references, class details hoặc heap diagnostics cho endpoint không xác thực.
- Giới hạn dữ liệu ghi log và bảo vệ file chẩn đoán.
- Quản lý phiên bản agent đồng bộ với JDK mục tiêu.

Nếu agent chỉ cần `getObjectSize`, không cần bật các capability redefine/retransform class trong manifest. Chỉ khai báo quyền/capability mà agent thực sự dùng.

## 24. Kiểm thử getObjectSize đúng cách

Kiểm thử nên xác nhận wiring của agent và ý nghĩa phạm vi đo, không khóa một byte size cụ thể:

1. Chạy ứng dụng với `-javaagent` và xác nhận `premain` được gọi.
2. Gọi wrapper với một object non-null và xác nhận trả về giá trị không âm.
3. Chạy không có agent và xác nhận wrapper báo lỗi khởi tạo rõ ràng.
4. Đo object có field reference và xác nhận bài test không coi object được tham chiếu là một phần kết quả holder.
5. Đo array riêng và ghi nhận kết quả là implementation-specific.
6. So sánh các class trên cùng JVM, cùng flag và cùng trạng thái tạo object.
7. Chạy trên JDK/VM khác để thấy không nên hardcode con số.
8. Kiểm tra agent không đo mọi object trong hot path.
9. Đo overhead của diagnostic path khi agent được bật.
10. Kiểm tra agent JAR và module/classloader visibility trong đúng cách đóng gói production.

Không viết test kiểu `assertEquals(16, sizeOf(new Object()))` cho mọi JDK. Test đó biến một quan sát của một implementation thành giả định portable sai.

## 25. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Coi kết quả là kích thước chính xác | Phụ thuộc layout VM và flag | Ghi rõ implementation-specific estimate |
| Gọi sizeOf một object rồi coi là deep size | Bỏ sót graph được tham chiếu | Dùng heap analyzer khi cần deep/retained size |
| Cộng object wrapper và mọi reference theo cách thủ công | Có thể đếm trùng hoặc bỏ sót | Phân tích graph có identity/dominator |
| Dùng số đo trên máy dev cho production | Layout/runtime có thể khác | Đo trên đúng JDK và flags mục tiêu |
| Gọi trong hot path | Tăng overhead và coupling với agent | Chỉ đo theo sampling/diagnostic |
| Hardcode byte size vào unit test | Test dễ hỏng khi đổi JVM | Kiểm tra semantics, không khóa số cụ thể |
| Quên `Premain-Class` | JVM không gọi agent entry point | Kiểm tra manifest JAR |
| Ứng dụng không thấy wrapper class | Agent đã chạy nhưng classloader không chia sẻ state | Đóng gói bridge/classpath rõ ràng |
| Nhầm primitive với object | API không nhận primitive trực tiếp | Đo wrapper hoặc array theo đúng câu hỏi |
| Coi direct buffer size là heap object size | Bỏ qua native backing storage | Đo native/process memory riêng |
| Dynamic attach không được phép | Agent không nạp hoặc runtime cảnh báo | Ưu tiên startup `-javaagent`, kiểm tra JDK policy |
| Expose agent diagnostics không kiểm soát | Rò dữ liệu runtime | Authentication, authorization và giới hạn output |

## 26. Bài tập thực hành

Một ứng dụng Java giữ cache gồm nhiều `CacheEntry`. Mỗi entry có một `String key` và một reference đến `byte[] value`. Nhóm phát triển gọi `Instrumentation.getObjectSize(entry)` rồi nhân với số entry để ước lượng tổng bộ nhớ cache.

**Câu hỏi:**

1. `getObjectSize` trả về kiểu dữ liệu nào?
2. Vì sao cần Java Agent để lấy `Instrumentation`?
3. `premain` nhận những tham số nào trong dạng startup agent chuẩn?
4. Manifest cần khai báo thuộc tính nào để JVM tìm entry point?
5. `getObjectSize(entry)` có bao gồm String key và byte[] value không?
6. Shallow size khác deep size và retained size như thế nào?
7. Vì sao cùng một class có thể có số byte ước lượng khác giữa hai runtime?
8. Object header, alignment và compressed references ảnh hưởng ra sao?
9. Vì sao không hardcode kết quả của `new Object()` trong test?
10. Vì sao nhân shallow size với số entry có thể đánh giá sai tổng cache?
11. Khi nào dùng heap dump analyzer thay vì getObjectSize?
12. JOL khác API chuẩn Instrumentation ở điểm nào?
13. Vì sao nên dùng `-javaagent` thay cho dynamic attach tùy tiện?
14. Module `java.instrument` xuất hiện từ phiên bản nào?
15. Làm thế nào đo overhead của việc thu thập object size?

### Đáp án định hướng

1. `long`, biểu diễn số byte ước lượng theo implementation.
2. Instance Instrumentation được JVM truyền cho agent; ứng dụng không tự tạo instance theo API công khai.
3. Chuỗi agent arguments và Instrumentation instance.
4. `Premain-Class`.
5. Không. Kết quả holder không cộng storage của các object được tham chiếu; có thể tính từng object riêng nhưng không tự động có deep size.
6. Shallow là object riêng; deep là graph có thể đi tới; retained là heap được giữ sống bởi object theo quan hệ dominator.
7. JVM, version, architecture, object header, alignment và flag layout có thể khác.
8. Chúng ảnh hưởng overhead, kích thước reference và padding trong object layout.
9. Java không quy định byte layout cố định cho mọi JVM.
10. Có thể bỏ sót String/array, đếm trùng object dùng chung và bỏ qua native storage.
11. Khi cần object graph, dominator tree, retained size hoặc paths to GC roots.
12. JOL là thư viện chẩn đoán ngoài JDK; Instrumentation là API chuẩn trả approximation cho object.
13. Startup agent có lifecycle rõ ràng và tránh phụ thuộc chính sách dynamic attach.
14. Java 9, khi platform được tổ chức thành module.
15. So sánh workload đại diện khi bật/tắt diagnostic, đo CPU/allocation/latency và lấy mẫu có giới hạn.

## 27. Checklist sử dụng getObjectSize

Trước khi dùng phép đo trong công cụ hoặc ứng dụng, xác nhận:

1. **Agent loading:** agent được nạp bằng startup `-javaagent` và `premain` đã chạy?
2. **Instrumentation:** wrapper giữ instance hợp lệ, publish an toàn và báo lỗi nếu thiếu agent?
3. **Input:** object được truyền là non-null theo hợp đồng wrapper?
4. **Semantics:** kết quả được ghi là approximate shallow size?
5. **Object graph:** không cộng ngầm các object được tham chiếu?
6. **Retained memory:** không dùng kết quả thay cho dominator/heap analysis?
7. **Runtime:** đã ghi JDK vendor/version, architecture và JVM flags?
8. **Arrays:** phân biệt array object với các object mà array reference tới?
9. **Primitive:** không nhầm wrapper size với primitive storage?
10. **Native memory:** direct/native backing storage được đo riêng?
11. **Sampling:** không gọi trên mọi object trong hot path?
12. **Tool choice:** dùng JFR/profiler/JOL/heap dump cho câu hỏi tương ứng?
13. **Version boundary:** ghi rõ Java 5 API origin, Java 9 module và JDK-specific agent behavior?
14. **Dynamic attach:** có chính sách và quyền runtime rõ ràng nếu dùng attach?
15. **Security:** agent JAR và dữ liệu diagnostics được bảo vệ?
16. **Validation:** test semantics thay vì assert một con số byte cố định?

`Instrumentation.getObjectSize(Object)` hữu ích khi cần ước lượng storage của một object cụ thể trên JVM đang chạy. Kết quả phụ thuộc implementation và không đại diện deep size, retained heap, allocation rate hay native memory. Hãy nạp agent có chủ đích bằng `-javaagent`, ghi nhận runtime và flags, dùng phép đo trong diagnostic path có kiểm soát, rồi chuyển sang profiler hoặc heap analyzer khi câu hỏi liên quan object graph và lượng bộ nhớ thực sự được giữ lại.

