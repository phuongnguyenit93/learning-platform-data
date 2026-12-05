# Classloader leak khi nạp lại thành phần hoặc triển khai ứng dụng

## 1. Vì sao redeploy có thể làm bộ nhớ tăng dù request đã kết thúc?

Trong ứng dụng Java có hỗ trợ triển khai lại, plugin hoặc nạp lại module, mỗi lần nạp một ứng dụng có thể tạo một ClassLoader riêng. ClassLoader chịu trách nhiệm tìm và định nghĩa class trong phạm vi của ứng dụng đó. Khi ứng dụng được undeploy hoặc module được reload, ClassLoader cũ cùng các class do nó định nghĩa cần trở thành không còn reachable để JVM có thể unload class và thu hồi metadata tương ứng.

Một lỗi thường gặp là ứng dụng đã ngừng nhận request nhưng ClassLoader cũ vẫn bị một đối tượng sống lâu giữ lại. Những object thuộc ứng dụng cũ, class metadata và các tài nguyên liên quan vì thế tiếp tục tồn tại. Khi redeploy lặp lại, mỗi phiên bản cũ có thể để lại một ClassLoader, làm Metaspace và heap tăng dần cho tới khi process gặp áp lực bộ nhớ.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, classloader leak liên quan trực tiếp tới heap, Metaspace, thread, callback, cache, native reference và vòng đời tài nguyên của ứng dụng. Bài này tập trung vào:

- Vòng đời ClassLoader khi deploy, undeploy và reload.
- Các reference từ thread, ThreadLocal, context classloader, registry, listener và native code có thể giữ ClassLoader cũ.
- Cách phân biệt classloader leak với cache hợp lệ hoặc tăng tải bình thường.
- Quy trình cleanup khi dừng ứng dụng và chuẩn bị redeploy.
- Cách chẩn đoán bằng classloader statistics, GC log, JFR, heap dump và đường reference tới GC root.

Classloader leak không nhất thiết làm heap tăng nhanh ngay lập tức. Một ClassLoader cũ có thể giữ ít object nhưng vẫn giữ hàng nghìn class metadata trong Metaspace. Ngược lại, một reference tới cache lớn có thể làm heap tăng đáng kể. Cần xem cả số lượng loader, số class, retained heap và Metaspace.

## 2. ClassLoader và vòng đời class

### 2.1. Class được xác định bởi tên và defining ClassLoader

Trong JVM, một class không chỉ được nhận diện bằng tên đầy đủ. Danh tính runtime của class còn phụ thuộc ClassLoader đã định nghĩa nó. Hai ClassLoader khác nhau có thể định nghĩa hai class cùng tên nhưng JVM xem chúng là hai kiểu khác nhau.

Ví dụ:

    ClassLoader loaderA = createLoader();
    ClassLoader loaderB = createLoader();

    Class<?> typeA = loaderA.loadClass("com.example.Plugin");
    Class<?> typeB = loaderB.loadClass("com.example.Plugin");

Nếu cả hai loader thực sự tự định nghĩa class com.example.Plugin, typeA và typeB là hai class khác nhau dù tên giống nhau. Object được tạo từ typeA không thể tự động dùng như typeB.

Điều này giúp cô lập ứng dụng, plugin hoặc phiên bản thư viện. Nhưng nó cũng có nghĩa một reference tới object, Class, Method, MethodHandle hoặc proxy được tạo bởi loader cũ có thể giữ loader đó sống.

### 2.2. Parent delegation

Mô hình phổ biến là parent delegation: ClassLoader hỏi parent trước khi tự tìm class. Nếu parent đã tìm thấy class, child dùng lại class của parent. Nếu không, child có thể tìm trong nguồn riêng theo chính sách của nó.

Một số container hoặc plugin framework dùng child-first cho một số package để cô lập dependency. Cần hiểu chính sách thực tế vì nó ảnh hưởng class identity, chia sẻ API và khả năng unload.

ClassLoader cha thường sống lâu hơn ClassLoader con. Nếu một registry, cache hoặc singleton do parent/system loader sở hữu giữ reference tới object/class do child loader tạo, loader con có thể không được thu hồi. Đây là một mẫu classloader leak phổ biến.

### 2.3. ClassLoader cũ có thể được GC khi nào?

JVM có thể unload class khi defining ClassLoader không còn reachable và runtime/collector hỗ trợ class unloading trong điều kiện phù hợp. Một object thuộc class do loader định nghĩa thường giữ metadata của class và gián tiếp giữ loader.

Các điểm cần nhớ:

- Chỉ gọi undeploy hoặc xóa file ứng dụng không làm ClassLoader tự động biến mất.
- Xóa một biến local không đủ nếu còn reference từ thread, queue, cache hoặc registry.
- Một vòng reference nội bộ giữa các object của cùng loader có thể được thu hồi nếu cả nhóm không còn reachable từ GC root bên ngoài.
- Một reference từ thread sống lâu hoặc static registry ở parent loader có thể giữ cả nhóm object sống.
- Class unloading thường diễn ra trong một chu kỳ GC phù hợp; nó không nhất thiết xảy ra ngay sau undeploy.

### 2.4. Static field nội bộ không tự động là leak

Một class có static field tham chiếu tới object do chính ClassLoader đó định nghĩa tạo thành một graph có chu kỳ. Chu kỳ không tự nó ngăn GC. Nếu không có đường reference từ GC root bên ngoài vào ClassLoader, toàn bộ graph có thể được thu hồi cùng loader.

Classloader leak thường xuất hiện khi có đường đi từ một root sống lâu bên ngoài loader tới một object hoặc class thuộc loader cũ. Vì vậy, cần tìm reference path, không chỉ tìm static field.

## 3. Những gì có thể bị giữ lại khi reload

Khi reload một ứng dụng, các thành phần sau có thể giữ reference tới ClassLoader cũ:

| Nguồn giữ reference | Ví dụ | Hậu quả |
|---|---|---|
| Thread đang chạy | Worker, timer, scheduler hoặc thread native-attached | Stack frame, Runnable hoặc context giữ class cũ |
| Thread context classloader (TCCL) | Thread pool dùng lại thread có TCCL trỏ tới loader ứng dụng | Thread sống lâu giữ loader cũ |
| ThreadLocal | Giá trị trong ThreadLocalMap của worker thread | Value giữ object graph hoặc class cũ |
| Parent/global registry | Static map, plugin registry, singleton | Object của ứng dụng cũ còn reachable |
| Listener/callback | Event bus, MBean, logging hook, shutdown hook | Callback giữ instance hoặc Class |
| JDBC DriverManager | Driver do webapp loader định nghĩa được đăng ký toàn cục | Driver registry giữ driver và loader |
| Cache/reflection | Class, Method, MethodHandle, proxy, serializer metadata | Cache sống lâu giữ class cũ |
| JNI global reference | Native library giữ global ref tới Java object | Native side giữ object/class loader |
| Queue/Future | Task chưa chạy hoặc callback chưa hoàn tất | Closure giữ request context và loader |
| Context framework | ApplicationContext, BeanFactory hoặc service registry | Component graph chưa được đóng |

Không phải mọi mục đều gây leak trong mọi framework. Cần xác định component nào sở hữu registry/thread và lifetime của nó dài hơn ứng dụng được reload hay không.

## 4. Thread sống lâu là nguồn classloader leak thường gặp

### 4.1. Worker do ứng dụng tự tạo

Một ứng dụng có thể tạo thread nền:

    Thread worker = new Thread(() -> {
        while (!Thread.currentThread().isInterrupted()) {
            doBackgroundWork();
        }
    });

    worker.start();

Nếu undeploy mà không yêu cầu worker dừng, thread vẫn tồn tại. Stack frame, Runnable, context và các class được dùng trong công việc có thể giữ ClassLoader của ứng dụng.

Thread đang chạy code thuộc loader cũ có thể tiếp tục giữ class metadata ngay cả khi ứng dụng đã bị tháo khỏi routing. Một redeploy mới tạo loader mới, trong khi loader cũ vẫn tồn tại.

### 4.2. Thread pool và executor

Executor do ứng dụng tạo cần được shutdown khi application context dừng:

    executor.shutdown();

    try {
        if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }

Đoạn code là ví dụ khung; ứng dụng cần xử lý các task chưa bắt đầu được trả về từ shutdownNow và cleanup dữ liệu mà producer đã chuẩn bị trước khi submit.

Shutdown executor không tự bảo đảm mọi task dừng. Task phải phản hồi interrupt hoặc cancellation. Nếu task đang block trong native call hoặc I/O không hỗ trợ interrupt, cần timeout hoặc API cancel riêng.

### 4.3. Timer và scheduler

java.util.Timer, ScheduledExecutorService và scheduler của thư viện có thể giữ task/callback lâu dài. Một task được schedule lặp lại có thể tiếp tục tham chiếu tới class của ứng dụng cũ sau khi undeploy.

Khi dừng ứng dụng:

- Hủy task định kỳ.
- Shutdown scheduler do ứng dụng sở hữu.
- Chờ task đang chạy kết thúc theo deadline.
- Loại bỏ task đã hủy khỏi queue nếu implementation hỗ trợ.
- Kiểm tra thread scheduler đã kết thúc.

Không tạo scheduler mới cho mỗi request hoặc mỗi lần reload nếu một scheduler có vòng đời application scope là đủ.

### 4.4. Thread context classloader

Thread có context classloader riêng. Framework thường đặt TCCL để thư viện tìm resource hoặc service provider trong đúng ứng dụng. Nếu thread được tái sử dụng sau khi ứng dụng dừng nhưng TCCL vẫn trỏ tới loader cũ, loader có thể bị giữ lại.

Khi tạm thay TCCL, phải khôi phục giá trị cũ trong finally:

    Thread thread = Thread.currentThread();
    ClassLoader previous = thread.getContextClassLoader();

    try {
        thread.setContextClassLoader(applicationLoader);
        invokePlugin();
    } finally {
        thread.setContextClassLoader(previous);
    }

Nếu thread thuộc pool do container sở hữu, ứng dụng không nên tự ý kết thúc thread đó. Cần khôi phục TCCL và làm sạch context theo hợp đồng của container.

## 5. ThreadLocal có thể giữ object của ứng dụng cũ

ThreadLocalMap nằm gắn với thread. Key ThreadLocal được tham chiếu yếu trong implementation thông thường, nhưng value được tham chiếu mạnh. Khi key bị GC, entry stale có thể vẫn giữ value cho tới khi map được dọn trong các thao tác tiếp theo.

Nếu value chứa object của ứng dụng cũ, value có thể giữ classloader cũ. Trường hợp này đặc biệt dễ xảy ra khi dùng thread pool do container hoặc thư viện cấp và thread tồn tại lâu hơn ứng dụng.

Mẫu sử dụng đúng:

    try {
        requestContext.set(context);
        processRequest();
    } finally {
        requestContext.remove();
    }

Các lưu ý:

- remove() phải chạy ở mọi nhánh, kể cả exception và cancellation.
- Không giữ toàn bộ request/session object trong ThreadLocal nếu chỉ cần vài giá trị nhỏ.
- Với async task, ThreadLocal không tự truyền sang thread khác; cần context propagation có lifetime rõ.
- Khi worker được tái sử dụng, phải xóa dữ liệu của tác vụ trước khi nhận tác vụ mới.
- Kiểm tra ThreadLocal do framework, logging, security hoặc thư viện bên thứ ba tạo.

Không nên chỉ tìm các biến ThreadLocal do code ứng dụng khai báo. Một thư viện dùng ThreadLocal nội bộ cũng có thể giữ object thuộc ClassLoader cũ nếu thread sống lâu và cleanup không được gọi.

## 6. Registry và listener sống lâu hơn ứng dụng

### 6.1. Static registry trong parent loader

Một thư viện được nạp bởi parent/system ClassLoader có thể giữ registry toàn cục:

    public final class GlobalRegistry {
        private static final Map<String, Object> COMPONENTS =
            new ConcurrentHashMap<>();

        public static void register(String name, Object component) {
            COMPONENTS.put(name, component);
        }
    }

Nếu component do child/application loader tạo được đăng ký vào registry này và không được unregister, parent loader giữ object. Object lại giữ class và defining loader cũ.

API đăng ký cần có API hủy đăng ký tương ứng. Component owner phải gọi unregister khi application context dừng, kể cả khi startup chỉ hoàn tất một phần.

### 6.2. MBean và JMX

MBean được đăng ký vào MBeanServer có thể được giữ bởi server sống lâu hơn web application. Nếu MBean implementation hoặc listener được định nghĩa trong application loader, registration có thể giữ loader cũ.

Khi dừng ứng dụng, unregister đúng ObjectName mà ứng dụng đã đăng ký. Xử lý cả trường hợp đăng ký thất bại một phần hoặc MBean đã bị component khác unregister.

Không xóa MBean toàn cục một cách tùy tiện. Chỉ unregister resource mà application thực sự sở hữu.

### 6.3. JDBC DriverManager

DriverManager là registry có lifetime rộng hơn một web application. Nếu ứng dụng nạp JDBC driver bằng ClassLoader riêng rồi đăng ký driver, registry có thể giữ driver instance và loader sau undeploy.

Container thường có cơ chế phát hiện hoặc cleanup một số driver, nhưng ứng dụng nên tuân thủ hợp đồng của container và thư viện. Nếu ứng dụng tự đăng ký driver, cần deregister đúng driver do ứng dụng sở hữu khi shutdown. Không deregister driver dùng chung của ứng dụng khác.

### 6.4. Logging, metrics và event listeners

Các framework logging, metrics, tracing và event bus có thể giữ appender, handler, exporter, callback hoặc class metadata. Khi reload:

- Gỡ listener đã đăng ký.
- Đóng appender/exporter do ứng dụng tạo.
- Dừng reporter thread.
- Xóa registry entry theo owner.
- Đóng context logging nếu framework yêu cầu.
- Không để callback của loader cũ được gọi sau khi ứng dụng đã dừng.

## 7. Cache, reflection và metadata giữ ClassLoader

Một cache dùng chung có thể giữ object thuộc loader cũ thông qua nhiều loại reference:

- Class<?> hoặc ClassLoader.
- java.lang.reflect.Method, Constructor, Field.
- MethodHandle, MethodType hoặc Lookup.
- Dynamic proxy hoặc generated class.
- Serializer/deserializer metadata.
- Schema, mapper hoặc annotation metadata.
- Lambda/callback object và closure.
- Resource URL, bundle hoặc provider instance.

Ví dụ, một cache reflection do parent loader sở hữu:

    static final Map<Class<?>, Metadata> CACHE =
        new ConcurrentHashMap<>();

Nếu key là Class<?> của ứng dụng cũ, cache giữ class và defining loader. Dọn cache theo key hoặc scope khi ứng dụng dừng.

WeakHashMap không phải giải pháp tự động cho mọi trường hợp. Nếu value tham chiếu ngược tới key, graph vẫn có thể giữ key sống. Cần phân tích toàn bộ object graph và semantics của cache.

### 7.1. Cache cần có lifecycle

Một cache tốt cần xác định:

- Owner là application, plugin hay process?
- Key/value có chứa Class, ClassLoader hoặc callback không?
- Cache có giới hạn số entry và dung lượng không?
- Khi reload, có thể xóa entry theo classloader hoặc namespace không?
- Entry có TTL/eviction không?
- Có task refresh nền hoặc listener cập nhật cache không?

Nếu cache thuộc application scope, hủy cache khi application context dừng. Nếu cache dùng chung ở parent scope, cần API xóa entry theo namespace hoặc loader cụ thể.

## 8. JNI và native global reference

Native library có thể giữ global reference tới object Java bằng NewGlobalRef. Global reference giữ object sống cho tới khi native code gọi DeleteGlobalRef. Nếu object là callback, listener hoặc wrapper gắn với ứng dụng cũ, global reference có thể giữ loader cũ.

Các điểm cần kiểm tra:

- Mọi NewGlobalRef có đường DeleteGlobalRef tương ứng.
- Callback được unregister khi operation kết thúc hoặc bị cancel.
- Native thread đang gọi callback được dừng hoặc chờ kết thúc trước khi release context.
- Native context không giữ pointer hoặc global ref sau khi Java owner đóng.
- JNI local reference trong vòng lặp lớn được giải phóng hoặc quản lý bằng local frame.
- Native-created thread được attach/detach đúng theo hợp đồng.

Không thể giải quyết native global reference leak chỉ bằng cách xóa static field Java. Cần sửa ownership ở native side và xác minh số reference/handle còn tồn tại.

## 9. Phân biệt classloader leak với Metaspace pressure bình thường

Metaspace chứa metadata class và nằm ngoài Java heap. Khi một ứng dụng reload, class mới có thể được nạp và metadata tăng trong thời gian hoạt động. Nếu loader cũ được thu hồi và class được unload, phần metadata tương ứng có thể được thu hồi hoặc tái sử dụng.

Một số tình huống cần phân biệt:

| Hiện tượng | Dấu hiệu | Hướng kiểm tra |
|---|---|---|
| Classloader leak | Số loader cũ tăng qua mỗi redeploy; class unload không theo kịp | Heap dump, GC root path, classloader stats |
| Tăng class hợp lệ | Một loader sống lâu nạp thêm class theo workload | Loaded class count và class source |
| Metaspace capacity tăng rồi ổn định | JVM mở rộng capacity để phục vụ class loading | Used/committed metaspace và unload trend |
| Heap leak thông thường | Object graph tăng nhưng loader count ổn định | Dominator tree và retained heap |
| Native memory leak | RSS/cgroup tăng nhưng heap và classloader stats ổn định | NMT, allocator profiler, native resource metrics |

Không kết luận classloader leak chỉ vì Metaspace committed tăng. JVM có thể giữ committed region để tái sử dụng sau khi class metadata được thu hồi. Cần xem Metaspace used, class count, loader count và xu hướng qua nhiều lần redeploy.

### 9.1. Số class loaded và unloaded

Nếu loaded class count tăng mỗi lần reload và unloaded class count gần như không tăng, cần điều tra loader cũ. Tuy nhiên, số class tổng có thể thay đổi do proxy, lambda, framework generation hoặc workload.

Hãy đo số lượng ClassLoader theo loại và quan sát liệu loader của ứng dụng cũ còn tồn tại sau khi đã dừng.

### 9.2. Class unloading cần điều kiện phù hợp

Class unloading phụ thuộc khả năng thu hồi defining loader và cấu hình/collector JVM. Một số collector có cơ chế class unloading riêng; flags và hành vi thay đổi theo phiên bản JDK.

Không dựa vào System.gc() để chữa leak. GC chỉ có thể thu hồi loader nếu không còn reference mạnh từ root bên ngoài. Nếu loader vẫn reachable, yêu cầu GC không giải quyết nguyên nhân.

## 10. Quy trình cleanup trước và sau redeploy

Cleanup cần diễn ra theo thứ tự có chủ đích. Dừng nhận request mới, cho request đang chạy kết thúc theo deadline, rồi đóng component do ứng dụng sở hữu.

Một trình tự tham khảo:

1. Ngừng nhận request/job mới cho ứng dụng cũ.
2. Chờ request đang chạy hoàn tất hoặc hủy theo chính sách.
3. Hủy scheduled task, timer và callback định kỳ.
4. Shutdown executor do ứng dụng tạo; chờ worker kết thúc.
5. Đóng connection pool, HTTP client, file watcher và native context do ứng dụng sở hữu.
6. Unregister JDBC driver do ứng dụng đăng ký.
7. Unregister MBean, listener, event handler và metrics reporter.
8. Xóa ThreadLocal thuộc ứng dụng và khôi phục TCCL trên thread dùng chung.
9. Hủy callback bất đồng bộ, xóa global JNI reference và dừng native thread.
10. Xóa entry khỏi cache/registry ở parent hoặc process scope.
11. Đóng URLClassLoader hoặc resource loader nếu API yêu cầu, để giải phóng file handle.
12. Xác minh thread, task, handle và ClassLoader cũ không còn reference từ root bên ngoài.

Thứ tự cụ thể phụ thuộc framework. Một số container quản lý thread pool hoặc JDBC resource; ứng dụng chỉ nên đóng tài nguyên mà nó sở hữu. Không kết thúc thread do container sở hữu hoặc xóa registry toàn cục ngoài phạm vi ứng dụng.

### 10.1. Đóng URLClassLoader không đồng nghĩa unload class

URLClassLoader.close() đóng các resource/JAR file mà loader mở. Nó không tự động làm class được unload. Class unloading chỉ có thể xảy ra sau khi loader và các class/object liên quan không còn reachable và JVM thực hiện collection phù hợp.

Vì vậy, đóng loader là một bước resource cleanup; loại bỏ mọi reference tới loader mới là điều kiện quan trọng để class có thể được unload.

### 10.2. Không dựa vào finalizer hoặc shutdown hook toàn cục

Finalizer/Cleaner không có thời điểm chạy xác định và không phù hợp làm lifecycle chính. Shutdown hook sống tới khi JVM dừng, trong khi redeploy thường không dừng JVM. Hook do web application đăng ký có thể giữ classloader cũ qua nhiều lần reload nếu không được gỡ.

Nếu đăng ký shutdown hook, cần gỡ hook khi application dừng và bảo đảm hook không còn task/reference giữ loader.

## 11. Chẩn đoán bằng classloader statistics và GC logging

### 11.1. Classloader statistics

Trên HotSpot, có thể dùng:

    jcmd <pid> VM.classloader_stats

Lệnh này cung cấp thống kê ClassLoader và số class/metadata theo loader tùy phiên bản JVM. So sánh trước và sau redeploy để xem loader cũ còn tồn tại hay không.

Một số phiên bản JDK/HotSpot còn có lệnh hoặc công cụ khác như jmap -clstats. Cần kiểm tra lệnh có được hỗ trợ trên runtime mục tiêu.

### 11.2. Log class loading và unloading

Với JDK 9 trở lên, unified logging có thể bật các tag class load/unload:

    -Xlog:class+load=info,class+unload=info

Với một số bản HotSpot JDK 8, có thể dùng:

    -XX:+TraceClassLoading
    -XX:+TraceClassUnloading

Log giúp xác định class nào được nạp và khi nào được unload. Tuy nhiên, bật logging chi tiết có thể tạo nhiều log và overhead; cần rotation và chọn mức phù hợp.

### 11.3. Đối chiếu GC log

Class unloading thường gắn với các chu kỳ GC có xử lý class metadata. Đọc GC log để xem:

- Có class unloading event hay không.
- Metaspace used trước/sau collection.
- Full GC hoặc concurrent cycle có diễn ra không.
- Số class unloaded có tăng sau redeploy không.
- GC pause có tăng do class metadata pressure không.

Nếu không thấy class unload, chưa thể kết luận leak ngay. Loader có thể còn reachable hoặc collector chưa thực hiện chu kỳ có thể unload class.

## 12. Heap dump và tìm đường tới GC root

Heap dump là công cụ quan trọng để xác định object nào đang giữ ClassLoader cũ.

### 12.1. Chụp heap dump

Có thể dùng jcmd:

    jcmd <pid> GC.heap_dump /secure/path/app-heap.hprof

Heap dump có thể gây pause hoặc tiêu tốn dung lượng đáng kể. Thời gian và tác động phụ thuộc heap size, filesystem và JVM. Cần bảo đảm đủ dung lượng, quyền truy cập hạn chế và quy trình bảo vệ dữ liệu.

Không nên chụp nhiều heap dump liên tiếp trên production nếu chưa đánh giá impact. Ưu tiên staging hoặc cửa sổ điều tra có kiểm soát nếu có thể.

### 12.2. Tìm ClassLoader cũ

Trong Eclipse Memory Analyzer (MAT) hoặc công cụ tương đương:

1. Mở heap dump.
2. Tìm instance của ClassLoader ứng dụng hoặc loại loader cụ thể.
3. So sánh số lượng loader qua nhiều lần redeploy.
4. Xem retained heap của từng loader.
5. Mở Path to GC Roots để tìm reference mạnh giữ loader.
6. Duyệt dominator tree để xác định object/registry chiếm retained heap lớn.
7. Xác định component sở hữu reference path và thời điểm cleanup cần diễn ra.

Path to GC Roots thường quan trọng hơn việc chỉ nhìn danh sách object. Nó trả lời tại sao loader chưa thể được thu hồi.

### 12.3. Đọc reference path

Một đường giữ có thể trông như:

    GC Root: live Thread
        |
        v
    Thread.contextClassLoader
        |
        v
    Application ClassLoader (old deployment)
        |
        v
    Application classes and metadata

Một đường khác:

    GC Root: system ClassLoader
        |
        v
    GlobalRegistry
        |
        v
    Listener instance
        |
        v
    Class defined by old application loader

Khi tìm được root, cần xác định ai tạo reference và API nào phải remove/unregister/close. Không xóa object ngẫu nhiên trong heap dump; sửa lifecycle tại component owner.

## 13. Dùng JFR và công cụ runtime để xác minh

Java Flight Recorder có thể ghi event về class loading, thread, allocation, monitor, socket và hoạt động runtime tùy cấu hình. Dùng JFR để đối chiếu thời điểm reload, số class được nạp, thread còn sống và hoạt động nền sau undeploy.

Có thể kết hợp:

- jcmd <pid> VM.classloader_stats để xem thống kê loader.
- jcmd <pid> GC.class_histogram để xem số lượng và dung lượng instance theo class.
- jcmd <pid> VM.native_memory summary nếu Native Memory Tracking đã được bật.
- GC log class unloading để theo dõi class được unload.
- JFR để xem class loading, thread và allocation.
- Heap dump/MAT để tìm đường reference tới GC root.

Các lệnh và event khả dụng tùy JDK. Trước khi chạy trên production, kiểm tra phiên bản và tác động; heap dump, histogram hoặc diagnostic command có thể làm tăng pause hoặc I/O.

## 14. Ví dụ: mỗi lần redeploy giữ lại một ClassLoader

Giả sử một ứng dụng plugin được reload nhiều lần trong cùng JVM. Sau mỗi lần reload, số ClassLoader của plugin tăng thêm một. Heap dump cho thấy loader cũ được giữ bởi một thread scheduler.

Đường điều tra:

1. Đếm số loader trước và sau mỗi lần reload.
2. Lấy thread dump và tìm thread scheduler còn chạy.
3. Kiểm tra TCCL của thread.
4. Mở heap dump và xem Path to GC Roots của loader cũ.
5. Xác định scheduler được tạo bởi ứng dụng hay container.
6. Nếu ứng dụng sở hữu scheduler, hủy task, shutdown executor và chờ thread kết thúc.
7. Nếu thread thuộc container, khôi phục TCCL và xóa context/ThreadLocal theo hợp đồng.
8. Redeploy lại và kiểm tra loader cũ được thu hồi sau GC phù hợp.

Một biến thể khác là parent-level registry giữ listener của plugin. Khi đó thread dump có thể không cho thấy thread đáng ngờ; heap dump sẽ chỉ ra static map hoặc MBeanServer là root. Phải unregister listener/MBean trong lifecycle stop.

## 15. Những sai lầm thường gặp khi xử lý classloader leak

1. **Chỉ xóa file ứng dụng rồi redeploy.** File trên đĩa không quyết định loader trong heap có còn reachable hay không.
2. **Gọi System.gc() để chữa leak.** GC không thể thu hồi loader còn được root giữ.
3. **Chỉ gọi URLClassLoader.close().** Đóng JAR handle không đồng nghĩa class được unload.
4. **Chỉ kiểm tra heap usage.** Metaspace và số loader có thể tăng dù heap không tăng nhiều.
5. **Cho rằng static field luôn gây leak.** Static graph nội bộ có thể được thu hồi cùng loader; cần tìm root bên ngoài.
6. **Bỏ quên thread pool và scheduler.** Thread sống lâu có thể giữ stack frame, Runnable, TCCL và ThreadLocal.
7. **Không khôi phục TCCL.** Thread dùng chung tiếp tục giữ context classloader cũ.
8. **Không remove ThreadLocal.** Value có thể giữ object graph sau khi key đã bị thu hồi.
9. **Quên unregister listener, MBean hoặc JDBC driver.** Registry toàn cục có thể giữ object thuộc loader con.
10. **Dùng WeakHashMap mà không xem value.** Value tham chiếu ngược key có thể làm key vẫn sống.
11. **Đóng native context quá sớm hoặc quên global reference.** Callback/thread native có thể còn sử dụng object.
12. **Kết thúc thread của container.** Có thể làm hỏng runtime; cần tuân thủ ownership và cleanup đúng thành phần.
13. **Kết luận leak từ một lần redeploy.** Cần quan sát xu hướng qua nhiều lần reload và sau GC phù hợp.
14. **Bỏ qua classloader leak do thư viện bên thứ ba.** Cần kiểm tra registry và thread do framework/library tạo, không chỉ code ứng dụng.

## 16. Quy trình kiểm thử và phòng ngừa

### 16.1. Kiểm thử redeploy lặp

Tạo bài kiểm thử triển khai, dừng và triển khai lại cùng một ứng dụng nhiều lần trong một JVM:

1. Ghi baseline số ClassLoader, loaded class count, Metaspace used và thread count.
2. Deploy ứng dụng và chạy workload đại diện.
3. Undeploy theo đúng lifecycle.
4. Chờ request/task còn lại kết thúc.
5. Chạy GC theo cách phù hợp trong môi trường test nếu cần quan sát class unloading; không dùng đây làm biện pháp sửa leak.
6. Ghi lại loader count, class unload count, Metaspace và thread count.
7. Lặp lại nhiều vòng và so sánh xu hướng.
8. Nếu số loader cũ tăng, chụp heap dump và tìm root path.

Trong test, có thể dùng diagnostic action hoặc test harness để quan sát loader có trở thành weakly reachable hay không. Kết quả cần được diễn giải cùng GC và class unloading; một lần kiểm tra không thấy unload chưa đủ chứng minh leak.

### 16.2. Checklist trước khi release

- Mọi executor/scheduler do ứng dụng tạo đều có shutdown lifecycle.
- Task định kỳ được cancel và queue được dọn theo hợp đồng.
- TCCL được khôi phục trên thread dùng chung.
- ThreadLocal được remove trong finally.
- Listener, MBean, JDBC driver và registry entry do ứng dụng đăng ký được unregister.
- Logging/metrics/tracing reporter được đóng hoặc deregister.
- Native callback/global reference được release.
- Native thread và context được dừng/destroy.
- Cache reflection/class metadata được xóa theo application namespace.
- URLClassLoader hoặc resource loader được đóng nếu cần.
- Không còn request/task đang thực thi code của loader cũ.
- Có metric theo dõi loader count, class unload và Metaspace qua redeploy.

### 16.3. Kiểm thử sau release

Sau khi sửa, chạy lại cùng chuỗi redeploy và workload. Kiểm tra:

- Số ClassLoader cũ có giảm sau collection phù hợp không?
- Class unload count có tăng theo các lần redeploy không?
- Metaspace used có trở về vùng nền ổn định không?
- Thread count có tăng dần không?
- Queue, executor và scheduler có còn task thuộc ứng dụng cũ không?
- Heap dump có còn đường reference từ GC root tới loader cũ không?
- RSS/native memory có ổn định không?

Mục tiêu là xu hướng ổn định qua nhiều chu kỳ, không phải buộc mọi chỉ số trở về đúng số ban đầu ngay sau mỗi lần redeploy. JVM có thể giữ committed memory và cache để tái sử dụng.

## 17. Checklist vận hành khi điều tra classloader leak

- Ghi lại số lần deploy/reload và thời điểm tương ứng.
- Theo dõi số ClassLoader theo loại và class count.
- Theo dõi Metaspace used/committed, loaded/unloaded class count.
- Đối chiếu GC log và class unloading event.
- Lấy thread dump nhiều lần để tìm worker, timer và scheduler còn sống.
- Kiểm tra TCCL trên thread dùng chung.
- Kiểm tra ThreadLocal value và request context còn tồn tại.
- Kiểm tra parent/global registry, MBeanServer, JDBC DriverManager và event bus.
- Kiểm tra cache giữ Class, Method, MethodHandle hoặc callback.
- Kiểm tra JNI global reference và native-created thread.
- Chụp heap dump có kiểm soát và tìm Path to GC Roots.
- So sánh dominator tree và retained heap theo từng loader.
- Sửa cleanup ở đúng owner, sau đó redeploy lặp để xác minh.
- Bảo vệ heap dump, JFR và log vì có thể chứa dữ liệu nhạy cảm.

Classloader leak là lỗi vòng đời: một thành phần cũ đã ngừng phục vụ nhưng vẫn còn đường reference từ một root sống lâu. Muốn xử lý triệt để, hãy theo dõi defining ClassLoader, tìm đường tới GC root và cleanup đúng owner của thread, registry, listener, cache hoặc native reference. Khi lifecycle stop được thực hiện đầy đủ và được kiểm chứng qua nhiều lần redeploy, Metaspace và heap có thể ổn định thay vì tích lũy loader cũ theo thời gian.

