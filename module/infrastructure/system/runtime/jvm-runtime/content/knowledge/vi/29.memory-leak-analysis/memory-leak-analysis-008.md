# Rò rỉ class loader và tăng Metaspace khi sinh hoặc nạp lớp

Metaspace là vùng native memory mà HotSpot dùng để lưu metadata của class. Khi ứng dụng nạp class mới, JVM tạo metadata cho class đó; khi class đủ điều kiện unload, phần metadata tương ứng có thể được thu hồi. Vì vậy, một ứng dụng sinh class động, nạp plugin, triển khai lại ứng dụng hoặc tạo proxy liên tục có thể làm Metaspace tăng theo thời gian.

Metaspace tăng không tự động có nghĩa là memory leak. Ứng dụng có thể đang nạp thêm class hợp lệ, cache metadata có chủ đích hoặc chưa chạy một chu kỳ GC có class unloading. Vấn đề trở thành rò rỉ khi class loader hoặc class được giữ sống lâu hơn vòng đời nghiệp vụ dự kiến, khiến metadata không thể được thu hồi. Một trường hợp phổ biến là class loader của plugin đã ngừng hoạt động nhưng vẫn còn đường tham chiếu mạnh từ thread, ThreadLocal, static registry, listener, cache hoặc JNI global reference.

Để điều tra đúng, cần kết hợp ba góc nhìn: số lượng class và class loader trong JVM, đường tham chiếu giữ class loader sống trong heap, và native memory được dùng cho Metaspace. Heap dump có thể tìm thấy object ClassLoader và đường tới GC roots, nhưng không hiển thị toàn bộ metadata native; NMT và GC/JFR logging bổ sung phần còn thiếu.

Bài học này tập trung vào cách class loader gắn với vòng đời class, nguyên nhân class loader leak khi nạp hoặc sinh class, cách đọc dấu hiệu Metaspace tăng, và quy trình xử lý từ JMX, jcmd, GC log, JFR đến heap dump.

## 1. Class loader và danh tính của một class

Trong Java, tên class không đủ để xác định danh tính class. Một class được xác định bởi **binary name và defining class loader**. Hai class cùng tên nhưng được định nghĩa bởi hai class loader khác nhau là hai kiểu khác nhau đối với JVM.

Ví dụ, hai plugin có thể cùng chứa class com.example.PluginConfig. Nếu mỗi plugin được nạp bởi một class loader riêng, JVM có thể coi đó là hai class khác nhau dù binary name giống nhau.

### 1.1. Vai trò của defining loader

Class loader chịu trách nhiệm định nghĩa class bằng các cơ chế như loadClass và defineClass. Một loader có thể ủy quyền cho parent trước khi tự tìm class. Trong mô hình parent delegation, các class nền tảng thường được chia sẻ qua loader cha, còn class riêng của plugin có thể do child loader định nghĩa.

Khi class được định nghĩa, JVM gắn metadata của nó với dữ liệu quản lý class loader trong runtime. Trong HotSpot, cấu trúc nội bộ quan trọng là **ClassLoaderData**. Metadata class được cấp phát trong Metaspace và gắn với vòng đời của class loader.

### 1.2. Vì sao class loader quyết định khả năng unload?

HotSpot không thường unload từng class tùy ý trong khi defining loader vẫn còn sống. Với class loader thông thường, class unloading gắn với khả năng thu hồi class loader và các class do nó định nghĩa.

Nếu class loader vẫn được giữ bởi một đường tham chiếu mạnh từ GC root, JVM phải giữ dữ liệu cần thiết cho class do loader đó định nghĩa. Vì vậy, một plugin loader còn bị giữ sống có thể giữ lại hàng nghìn class metadata dù plugin đã ngừng nhận request.

Điều này tạo ra một nguyên tắc quan trọng:

> Muốn class do một loader định nghĩa có thể được unload, phải để loader và toàn bộ object graph chỉ còn được giữ bởi loader đó trở nên không còn reachable từ các root sống lâu.

Chỉ gọi close() trên URLClassLoader hoặc dừng plugin ở mức nghiệp vụ chưa đủ nếu ứng dụng vẫn giữ tham chiếu tới loader, class, instance, callback hoặc thread của plugin.

## 2. Metaspace chứa gì?

Từ JDK 8, HotSpot thay PermGen bằng Metaspace. Metaspace nằm trong native memory và lưu class metadata như thông tin cấu trúc class, method metadata, constant pool và dữ liệu runtime liên quan.

Metaspace không phải Java heap. Các object Class, ClassLoader, instance và cache Java vẫn nằm trên heap; metadata của class được lưu trong native memory.

### 2.1. Metaspace và Compressed Class Space

Khi compressed class pointers được bật, HotSpot sử dụng một vùng address space riêng gọi là **Compressed Class Space** để lưu một phần class metadata có thể tham chiếu bằng compressed class pointers. Đây là chi tiết implementation; cách hiển thị và giới hạn cụ thể phụ thuộc JDK và cấu hình.

Các cờ liên quan thường gặp:

- -XX:MetaspaceSize: ngưỡng ban đầu liên quan tới việc JVM điều chỉnh và kích hoạt xử lý metadata; không phải hard maximum.
- -XX:MaxMetaspaceSize: giới hạn trên cho Metaspace nếu được đặt.
- -XX:CompressedClassSpaceSize: kích thước vùng địa chỉ dành cho compressed class space khi cơ chế này được dùng.
- -XX:+UseCompressedClassPointers: điều khiển việc dùng compressed class pointers trên các cấu hình hỗ trợ.

Không nên xem các cờ này là những giới hạn có thể thay thế cho nhau. Kiểm tra flags và báo cáo của đúng JDK để hiểu class space và non-class metadata đang được tính như thế nào.

### 2.2. Reserved, committed và used

Khi quan sát Metaspace, cần phân biệt:

- **Reserved:** address space JVM đã dành trước.
- **Committed:** phần đã được commit/backing theo cơ chế quản lý bộ nhớ của JVM.
- **Used:** phần metadata đang được sử dụng theo accounting của Metaspace.

Các đại lượng này không bằng nhau. Reserved lớn không có nghĩa toàn bộ vùng đã chiếm RAM vật lý. Used giảm sau class unloading cũng không bảo đảm committed hoặc RSS giảm ngay lập tức; các chunk trống có thể được tái sử dụng và việc uncommit phụ thuộc allocator, cấu hình và JDK.

Vì vậy, một đồ thị committed Metaspace giữ ở mức cao sau khi class unload không tự động chứng minh leak. Hãy xem used, committed, class count, loader count và xu hướng qua nhiều chu kỳ.

## 3. Class loader leak là gì?

Class loader leak xảy ra khi một class loader đã hết vòng đời nghiệp vụ nhưng vẫn reachable từ một root sống lâu. Vì loader còn sống, class metadata của nó không thể được thu hồi theo cơ chế class unloading thông thường.

Một ví dụ phổ biến là hệ thống plugin:

1. Ứng dụng tạo child class loader để nạp plugin.
2. Plugin đăng ký listener hoặc callback vào registry toàn cục.
3. Ứng dụng yêu cầu unload plugin và bỏ tham chiếu trực tiếp tới plugin.
4. Registry toàn cục vẫn giữ callback.
5. Callback giữ instance hoặc Class của plugin.
6. Class giữ defining loader cần thiết cho runtime.
7. Loader vẫn reachable và Metaspace của plugin không được thu hồi.

~~~mermaid
flowchart TD
    A["GC root: application singleton"] --> B["Global listener registry"]
    B --> C["Callback của plugin"]
    C --> D["Plugin instance / Class"]
    D --> E["Plugin ClassLoader"]
    E --> F["ClassLoaderData"]
    F --> G["Metaspace class metadata"]
    H["Unload plugin"] -. "chỉ bỏ reference trực tiếp" .-> E
~~~

Đường tham chiếu mạnh từ root tới loader khiến GC không thể thu hồi loader. Vấn đề không nằm ở việc class loader có API close() hay không; vấn đề là object graph còn giữ loader sống.

### 3.1. Leak khác với class loading hợp lệ

Một ứng dụng server có thể nạp class mới trong suốt vòng đời:

- Plugin mới được cài đặt.
- Một module được triển khai lại.
- Proxy hoặc serializer class được sinh theo schema.
- Framework tạo adapter class cho từng kiểu dữ liệu.
- Scripting engine biên dịch script thành class.

Nếu class loader cũ được giải phóng sau mỗi lần reload và số class hiện tại ổn định, đó có thể là churn hợp lệ. Nếu mỗi lần reload để lại một loader cũ còn sống, số loader và class metadata sẽ tăng không giới hạn.

### 3.2. Class count tích lũy không đồng nghĩa leak

ClassLoadingMXBean.getTotalLoadedClassCount() là tổng số class đã được nạp trong suốt vòng đời JVM. Số này tăng là bình thường và không giảm khi class unload.

Cần quan sát thêm:

- getLoadedClassCount(): số class đang được JVM xem là loaded tại thời điểm đo.
- getTotalLoadedClassCount(): tổng số class đã từng được nạp.
- getUnloadedClassCount(): tổng số class đã unload.
- Số class loader đang sống.
- Metaspace used và committed.
- Tốc độ nạp/unload qua nhiều khoảng thời gian.

Nếu total loaded tăng nhưng loaded count ổn định và unloaded count cũng tăng, ứng dụng có thể đang tạo và thu hồi class loader bình thường. Nếu loaded count, loader count và Metaspace used cùng tăng qua nhiều chu kỳ, cần điều tra retention.

## 4. Các nguồn tham chiếu thường giữ class loader sống

### 4.1. Static registry trong parent loader

Một class thuộc parent/application loader có thể giữ callback hoặc instance thuộc plugin loader:

~~~java
public final class GlobalEvents {
    private static final List<Object> listeners = new ArrayList<>();

    public static void register(Object listener) {
        listeners.add(listener);
    }
}
~~~

Nếu plugin đăng ký listener nhưng không unregister khi unload, static list giữ listener sống. Listener có class được định nghĩa bởi plugin loader nên loader cũng có thể bị giữ lại.

Giải pháp là cung cấp API unregister hoặc registration handle có close() để plugin tháo đăng ký trong quá trình shutdown.

### 4.2. Thread và context class loader

Thread sống lâu có thể giữ class loader qua Thread.contextClassLoader. Thread pool, scheduler hoặc background thread do plugin tạo có thể tồn tại sau khi plugin được unload.

Ví dụ:

~~~java
Thread worker = new Thread(this::runLoop);
worker.setContextClassLoader(pluginLoader);
worker.start();
~~~

Ngay cả khi thread không còn chạy công việc hữu ích, nếu nó chưa kết thúc hoặc context class loader chưa được khôi phục, loader có thể còn reachable.

Khi shutdown plugin:
- Yêu cầu worker dừng.
- Interrupt nếu task hỗ trợ interrupt.
- Chờ thread kết thúc với timeout.
- Khôi phục context class loader nếu thread thuộc pool dùng chung.
- Không để thread của plugin sống vô hạn sau unload.

Không thay context class loader của thread dùng chung một cách tùy tiện. Phải lưu giá trị cũ và khôi phục trong finally.

### 4.3. ThreadLocal trên thread sống lâu

ThreadLocal value có thể giữ object thuộc plugin loader. Một worker thread của pool sống lâu có thể giữ value sau khi task plugin kết thúc.

~~~java
private static final ThreadLocal<Object> CONTEXT = new ThreadLocal<>();

void handle() {
    CONTEXT.set(new PluginContext());
    try {
        process();
    } finally {
        CONTEXT.remove();
    }
}
~~~

remove() cần được gọi trên chính thread đã set value. Nếu value được đặt trong thread khác, cleanup phải xảy ra ở thread đó hoặc có cơ chế lifecycle phù hợp.

Không nên chỉ dựa vào key yếu của ThreadLocal để bảo đảm plugin được unload. Value vẫn có thể được giữ trong entry của ThreadLocalMap cho tới khi được dọn.

### 4.4. Executor và task chưa hoàn tất

Executor có thể giữ Runnable, Callable, Future, lambda hoặc callback được định nghĩa bởi plugin. Queue của executor giữ task chưa chạy; task giữ instance hoặc class của plugin; từ đó loader tiếp tục sống.

Khi unload:
- Ngừng nhận task mới.
- Hủy task pending nếu nghiệp vụ cho phép.
- Chờ task đang chạy hoàn tất hoặc kết thúc theo timeout.
- Xóa queue hoặc đóng executor thuộc plugin.
- Không giữ Future, completion callback hoặc task handle trong registry toàn cục sau khi hoàn tất.

### 4.5. Cache phản chiếu và framework

Cache ở parent loader có thể giữ Class, Method, Constructor, MethodHandle, proxy hoặc metadata của framework. Nếu key/value tham chiếu tới class plugin, cache có thể giữ loader sống.

Các nơi thường cần kiểm tra:
- Serializer/deserializer caches.
- ORM metamodel và proxy caches.
- Dependency injection container.
- Bean introspection cache.
- Expression hoặc scripting engine.
- Bytecode generation framework.
- Reflection utility cache.
- Global map dùng Class làm key.

Cache cần có lifecycle theo class loader, key yếu phù hợp hoặc API clear/unregister khi plugin dừng. Weak reference không phải giải pháp tự động nếu một value khác vẫn giữ class hoặc loader mạnh.

### 4.6. Listener, driver và MBean

Các đăng ký toàn cục có thể giữ object từ loader con:

- Event listener hoặc callback trong application bus.
- JDBC driver đăng ký trong DriverManager.
- MBean đăng ký trong MBeanServer.
- Logging appender, formatter hoặc handler.
- Shutdown hook.
- Timer task hoặc scheduled job.
- Native callback hoặc JNI global reference.

Mỗi registration cần có thao tác unregister tương ứng. Nếu plugin sở hữu resource, plugin phải đóng hoặc hủy đăng ký trước khi loader bị bỏ.

### 4.7. JNI global reference

Native code có thể tạo JNI global reference tới Java object. Global reference giữ object sống qua các lần GC cho tới khi native code gọi DeleteGlobalRef. Nếu object đó là instance hoặc Class của plugin, class loader có thể bị giữ lại.

Heap dump có thể chỉ ra JNI global references như một loại GC root, tùy công cụ và cách dump được tạo. Kiểm tra native library lifecycle nếu đường giữ loader bắt đầu từ JNI root.

## 5. Sinh class động và Metaspace tăng

Một số framework tạo bytecode lúc runtime bằng ASM, Byte Buddy, CGLIB, Javassist, Java Proxy hoặc compiler/script engine. Mỗi class được định nghĩa cần metadata trong Metaspace.

Tăng Metaspace có thể đến từ:
- Sinh một class mới cho mỗi request hoặc mỗi tenant.
- Tạo class name duy nhất theo timestamp/request ID.
- Tạo class loader mới cho từng lần compile nhưng giữ loader trong cache.
- Reload plugin mà không giải phóng loader cũ.
- Tạo proxy/adapter không có giới hạn theo schema.
- Biên dịch script liên tục và giữ kết quả trong registry.
- Sinh nhiều class cho cùng một kiểu dữ liệu do cache key không ổn định.

### 5.1. Class không thể unload độc lập trong mọi trường hợp

Đối với class loader thông thường, class metadata thường được thu hồi theo vòng đời của defining loader. Không thể giả định chỉ bỏ một Class<?> khỏi map là JVM sẽ unload riêng class đó trong khi loader vẫn sống.

Nếu một loader định nghĩa hàng chục nghìn class, chỉ một reference còn giữ loader sống cũng có thể giữ lại cả nhóm metadata. Vì vậy, thiết kế loader boundary và lifecycle quan trọng hơn việc xóa từng entry class.

### 5.2. Class loader per plugin generation

Một cách thiết kế thường dùng cho hot reload:

- Mỗi generation plugin có một child loader riêng.
- Plugin chỉ đăng ký tài nguyên trong scope của generation.
- Khi reload, dừng generation cũ và unregister mọi callback.
- Đóng URLClassLoader nếu dùng loại loader hỗ trợ close để giải phóng file handles.
- Xóa các reference từ parent/application scope.
- Bỏ tham chiếu tới loader cũ sau khi task và callback đã kết thúc.
- Để GC có cơ hội thu hồi loader và class metadata.

URLClassLoader.close() đóng các tài nguyên như JAR file handle mà loader sở hữu; nó không tự bảo đảm class được unload. Loader vẫn phải không reachable.

### 5.3. Hidden classes không phải cách chữa mọi leak

Method Handles API cho phép định nghĩa hidden class trong những trường hợp phù hợp. Hidden class có semantics riêng, không thể được tìm bằng tên như class thông thường và có thể có lifecycle gắn với lookup/loader.

Hidden class có thể hỗ trợ framework tạo implementation tạm thời, nhưng nếu ứng dụng giữ instance, MethodHandle hoặc object graph liên quan thì dữ liệu vẫn có thể sống. Chọn hidden class vì semantics phù hợp, không phải vì giả định nó miễn nhiễm với retention.

## 6. Dấu hiệu nhận biết Metaspace leak

Không có một metric đơn lẻ đủ chứng minh class loader leak. Hãy tìm nhiều dấu hiệu cùng xuất hiện.

### 6.1. Loaded class count tăng liên tục

Dùng ClassLoadingMXBean:

~~~java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

ClassLoadingMXBean bean =
    ManagementFactory.getClassLoadingMXBean();

System.out.println("loaded=" + bean.getLoadedClassCount());
System.out.println("totalLoaded=" + bean.getTotalLoadedClassCount());
System.out.println("unloaded=" + bean.getUnloadedClassCount());
~~~

Đọc xu hướng:
- loaded tăng và không giảm qua nhiều giờ/ngày: cần xem class loader và workload.
- totalLoaded tăng nhưng loaded ổn định: có thể là churn với class unloading.
- unloaded không tăng dù ứng dụng thường xuyên reload plugin: có thể loader cũ vẫn bị giữ hoặc class unloading chưa diễn ra.
- loaded ổn định nhưng Metaspace tăng: có thể là allocation/fragmentation/metadata overhead khác; cần thêm dữ liệu.

### 6.2. Metaspace used tăng sau mỗi lần reload

Nếu sau mỗi lần deploy/reload, Metaspace used tăng theo bậc thang và không quay về mức nền, đó là tín hiệu đáng điều tra.

Tuy nhiên, committed Metaspace có thể giữ cao do chunk được tái sử dụng. Hãy so sánh used với committed và class count, không chỉ nhìn RSS.

### 6.3. Số class loader tăng

Nếu mỗi lần tạo plugin hoặc compile script lại có thêm loader mới, nhưng số loader cũ không giảm, có thể có retention.

Các dấu hiệu:
- Nhiều loader cùng class name hoặc cùng nguồn JAR.
- Loader có tuổi thọ dài hơn plugin generation.
- Metaspace per loader tăng.
- Heap dump cho thấy loader cũ được giữ bởi registry, thread hoặc ThreadLocal.

### 6.4. OutOfMemoryError: Metaspace

Lỗi thường gặp:

~~~text
java.lang.OutOfMemoryError: Metaspace
~~~

Hoặc:

~~~text
java.lang.OutOfMemoryError: Compressed class space
~~~

Đây là lỗi cấp phát class metadata/class space, không phải Java heap space. Nó có thể do:
- Nạp class hợp lệ vượt giới hạn cấu hình.
- Sinh class không giới hạn.
- Class loader leak.
- Class metadata tăng do framework/schema.
- Cấu hình MaxMetaspaceSize hoặc CompressedClassSpaceSize quá thấp.

Đừng tăng giới hạn trước khi xác định class count, loader count và xu hướng unload. Tăng cap có thể chỉ kéo dài thời gian tới OOME và làm tiến trình chiếm nhiều memory container hơn.

## 7. Quan sát class loader bằng jcmd

HotSpot có diagnostic command để thống kê class loader. Trước tiên kiểm tra command mà runtime hỗ trợ:

~~~shell
jcmd <pid> help VM.classloader_stats
~~~

Nếu có, chạy:

~~~shell
jcmd <pid> VM.classloader_stats
~~~

Output thường cung cấp thông tin về class loader, số class và Metaspace/chunk accounting theo loader. Định dạng có thể thay đổi theo JDK.

Lấy snapshot ở các thời điểm:
1. Sau khi ứng dụng khởi động ổn định.
2. Sau khi nạp plugin hoặc compile một nhóm script.
3. Sau khi unload/reload.
4. Sau một chu kỳ GC có class unloading.
5. Sau khi workload đã chạy đủ lâu.

So sánh loader identity, số class và metadata size. Một loader cũ vẫn xuất hiện qua nhiều snapshot sau unload là manh mối quan trọng.

### 7.1. Không nhầm class histogram với Metaspace report

Lệnh:

~~~shell
jcmd <pid> GC.class_histogram
~~~

cho biết histogram object trên Java heap theo class. Nó hữu ích để tìm nhiều object ClassLoader, plugin instance, callback hoặc cache entry. Nó không phải bảng đầy đủ metadata đang chiếm Metaspace.

Dùng VM.classloader_stats để xem thống kê theo loader nếu JDK hỗ trợ, và dùng NMT/GC log để xem native Metaspace. Hai loại báo cáo bổ sung cho nhau.

### 7.2. Xem Metaspace qua jcmd

Một số HotSpot version hỗ trợ diagnostic command VM.metaspace. Kiểm tra trước:

~~~shell
jcmd <pid> help VM.metaspace
~~~

Nếu có:

~~~shell
jcmd <pid> VM.metaspace
~~~

Dùng output để xem used, committed, reserved, chunk và class-space statistics theo khả năng runtime. Không giả định command hoặc field giống hệt giữa các JDK/vendor.

## 8. NMT và GC logging cho Metaspace

### 8.1. Native Memory Tracking

NMT phải được bật khi JVM khởi động:

~~~shell
java -XX:NativeMemoryTracking=summary -jar service.jar
~~~

Có thể chọn detail nếu cần call-site information và chấp nhận overhead cao hơn:

~~~shell
java -XX:NativeMemoryTracking=detail -jar service.jar
~~~

Lấy summary:

~~~shell
jcmd <pid> VM.native_memory summary scale=MB
~~~

Đặt baseline:

~~~shell
jcmd <pid> VM.native_memory baseline
~~~

Sau khi thực hiện một hoặc nhiều lần reload:

~~~shell
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Category Class là một nơi cần quan sát khi điều tra Metaspace. NMT có thể giúp phân biệt tăng class metadata với Thread, Code, GC hoặc Internal memory.

NMT không phải công cụ thay thế class-loader statistics. Nó cho biết memory category, không nhất thiết chỉ ra loader nào giữ class. Cần ghép NMT với VM.classloader_stats và heap dump.

### 8.2. Unified logging cho class load/unload

Có thể bật log khi JVM khởi động:

~~~shell
java -Xlog:class+load=info,class+unload=info,gc+metaspace=info:file=class-metaspace.log:time,uptime,level,tags -jar service.jar
~~~

Các tag và mức log hợp lệ có thể thay đổi theo build. Kiểm tra selector bằng:

~~~shell
java -Xlog:help
~~~

Log class load có thể rất lớn trên ứng dụng dùng nhiều framework hoặc dynamic generation. Bắt đầu bằng thời gian thu ngắn và giới hạn dung lượng file.

Tìm:
- Class nào được nạp nhiều lần dưới loader khác nhau.
- Loader nào định nghĩa class.
- Có class unload sau khi plugin dừng hay không.
- Metaspace used thay đổi sau các pha GC/class unloading.

Không bật class load trace lâu dài nếu chưa đánh giá log volume và overhead.

## 9. JFR cho class loading và unloading

JFR có các event liên quan class loading/unloading trên những JDK hỗ trợ. Tên event và field có thể thay đổi; kiểm tra metadata của recording:

~~~shell
jfr metadata recording.jfr
~~~

Các event thường cần tìm gồm jdk.ClassLoad, jdk.ClassUnload và event class-loading statistics nếu runtime cung cấp. Không giả định mọi event đều bật trong profile mặc định.

Bắt đầu recording:

~~~shell
jcmd <pid> JFR.start name=classloader-analysis settings=profile duration=180s filename=classloader-analysis.jfr
~~~

Sau khi recording hoàn tất:

~~~shell
jfr summary classloader-analysis.jfr
jfr print --events jdk.ClassLoad,jdk.ClassUnload classloader-analysis.jfr
~~~

Dùng JDK Mission Control để xem timeline class loading, thread và GC events. Có thể ghép thời điểm reload plugin với class load/unload và Metaspace changes.

JFR class events giúp nhận diện churn, nhưng không tự chứng minh một loader đang bị giữ bởi root nào. Muốn tìm đường tham chiếu, cần heap dump hoặc công cụ phân tích heap.

## 10. Heap dump: tìm đường giữ class loader sống

Heap dump giúp trả lời câu hỏi: object nào đang giữ class loader và đường tham chiếu đó bắt đầu từ GC root nào?

Có thể tạo heap dump bằng:

~~~shell
jcmd <pid> GC.heap_dump /diagnostics/heap-before-unload.hprof
~~~

Hoặc dùng công cụ hỗ trợ tương ứng của môi trường. Heap dump có thể tốn thời gian, tạo file lớn và gây pause đáng kể tùy tiến trình/JDK. Hãy chọn thời điểm, dung lượng đĩa và chính sách dữ liệu phù hợp.

### 10.1. Phân tích bằng dominator tree

Trong Eclipse Memory Analyzer (MAT) hoặc công cụ tương đương:

1. Mở heap dump.
2. Tìm object class loader theo loại và tên.
3. So sánh các loader thuộc plugin generation cũ.
4. Mở Path to GC Roots với strong references.
5. Xem dominator tree để tìm object giữ retained heap lớn.
6. Lần ngược từ loader tới registry, thread, ThreadLocal, executor hoặc cache.
7. Xác định component sở hữu đường tham chiếu đó.

Dominator tree cho biết object nào giữ một tập object khác nếu object đó bị loại bỏ khỏi graph. Retained heap của loader có thể chủ yếu là instance, cache và object nghiệp vụ; metadata native không được thể hiện đầy đủ như heap object.

### 10.2. Heap dump không đo đầy đủ Metaspace

Heap dump lưu object graph Java. Nó có thể cho thấy:
- ClassLoader object.
- Class object.
- Plugin instances.
- Thread và ThreadLocal values.
- Listener, task và cache entries.
- Đường tham chiếu tới GC roots.

Nó không phải bản đồ byte-for-byte của Metaspace native. Muốn đo metadata memory, ghép heap dump với NMT, classloader stats, class loading metrics và GC logs.

### 10.3. Strong path và weak path

Khi tìm leak, phân biệt strong reference với weak/soft/phantom reference. Một WeakReference tới loader không giữ loader sống theo cách strong reference làm. Nhưng một registry có weak key và strong value vẫn có thể vô tình tạo đường vòng giữ key hoặc loader sống.

Đừng kết luận chỉ từ việc thấy một WeakReference. Hãy kiểm tra toàn bộ object graph và loại tham chiếu trên đường từ root tới loader.

## 11. Phân biệt class loader leak với class generation không giới hạn

Hai vấn đề có thể cùng làm Metaspace tăng nhưng cần cách sửa khác nhau.

| Dấu hiệu | Class loader leak | Class generation không giới hạn |
|---|---|---|
| Số loader | Loader cũ tích lũy | Có thể một loader hoặc nhiều loader |
| Số class | Class của loader cũ vẫn loaded | Class mới liên tục được định nghĩa |
| Root path | Thread, registry, cache, JNI hoặc task giữ loader | Generator/cache giữ class, loader hoặc generated instance |
| Sau reload | Loader generation cũ không biến mất | Mỗi request/schema tạo thêm class |
| Hướng sửa | Cleanup reference và lifecycle loader | Giảm cardinality, cache có giới hạn, reuse class/schema hoặc loader phù hợp |

Một hệ thống có thể vừa leak loader vừa sinh class quá nhiều. Hãy đo cả tốc độ class definition lẫn số loader sống.

### 11.1. Sinh class theo request ID

Thiết kế rủi ro:

~~~java
String generatedName =
    "com.example.Generated_" + requestId;
byte[] bytecode = generateClass(generatedName);
Class<?> generated = loader.define(bytecode);
~~~

Nếu mỗi request tạo class name mới trong một loader sống lâu, số class metadata sẽ tăng theo số request. Dù instance của class đã hết reachable, class vẫn không thể được unload độc lập khỏi loader thông thường.

Cách khắc phục có thể là:
- Cache class theo schema/configuration có cardinality hữu hạn.
- Reuse class cho các request có cùng shape.
- Tránh đưa request ID vào class name.
- Tạo loader theo generation có vòng đời rõ khi thật sự cần isolation.
- Đặt giới hạn cho script/schema compilation.
- Dùng data-driven representation thay cho sinh class nếu không cần type riêng.

### 11.2. Một loader cho mỗi class

Tạo loader mới cho mỗi class có thể cho phép unload theo nhóm nhỏ hơn, nhưng nếu loader được giữ trong cache hoặc instance vẫn sống, vấn đề vẫn còn. Nó cũng tăng overhead loader và metaspace allocation.

Chọn loader boundary theo đơn vị lifecycle hợp lý, chẳng hạn plugin generation hoặc deployment, không nhất thiết một loader cho mỗi request hoặc mỗi class.

## 12. Class unloading và GC

Class unloading là công việc của GC/runtime, không phải thao tác đồng bộ ngay khi ứng dụng gọi unload plugin.

Các điều kiện và hành vi phụ thuộc collector, JDK và flags. Trên HotSpot, class unloading thường diễn ra trong những chu kỳ GC có hỗ trợ class unloading khi class loader đủ điều kiện được thu hồi. Một số cấu hình có thể tắt class unloading; ví dụ -XX:-ClassUnloading thay đổi khả năng này.

Kiểm tra flags:

~~~shell
jcmd <pid> VM.flags -all
~~~

Không dùng System.gc() như một giải pháp lifecycle. Nó không thể thu hồi loader còn reachable và không bảo đảm class unloading xảy ra đúng thời điểm ứng dụng muốn. Một số collector hoặc cấu hình còn có thể bỏ qua explicit GC request.

### 12.1. Dấu hiệu unload thành công

Sau khi plugin dừng và loader không còn reachable:
- ClassLoadingMXBean.getUnloadedClassCount() có thể tăng sau chu kỳ phù hợp.
- Class unload log có thể ghi các class thuộc loader cũ.
- VM.classloader_stats có thể không còn loader đó ở snapshot sau.
- Metaspace used có thể giảm.
- Committed Metaspace có thể giảm chậm hoặc giữ lại để tái sử dụng.

Không yêu cầu mọi metric phải giảm ngay sau thao tác unload. Điều quan trọng là loader cũ không còn được giữ sống và xu hướng metadata ổn định qua nhiều vòng reload.

## 13. Quy trình kiểm tra plugin reload

Một bài kiểm tra có thể lặp lại:

1. Khởi động JVM và ghi baseline class count, loader stats, Metaspace used/committed và NMT.
2. Nạp plugin generation A.
3. Chạy workload đại diện để plugin tạo instance, listener, task và cache.
4. Dừng plugin A bằng lifecycle API.
5. Unregister listener, MBean, driver, callback và resource.
6. Dừng executor/thread và xóa ThreadLocal trên đúng thread.
7. Bỏ reference từ parent registry tới instance, Class, MethodHandle và loader.
8. Chạy một chu kỳ quan sát GC/class unloading theo môi trường thử nghiệm.
9. Thu classloader stats, class count, NMT diff và JFR/log.
10. Lặp lại với generation B, C, D.
11. So sánh số loader cũ còn sống và Metaspace used sau mỗi vòng.
12. Nếu loader tích lũy, tạo heap dump và tìm Path to GC Roots.
13. Sửa owner giữ reference và lặp lại cùng kịch bản.

Kết quả tốt không nhất thiết là Metaspace committed trở về đúng baseline. Hãy ưu tiên số loader cũ được unload, used metadata ổn định và memory không tăng không giới hạn qua các vòng.

## 14. Thiết kế lifecycle để tránh class loader leak

Một plugin hoặc module động cần có quy trình shutdown rõ ràng. Ví dụ khung quản lý:

~~~java
final class PluginRuntime implements AutoCloseable {
    private final URLClassLoader loader;
    private final ExecutorService executor;
    private final Registration registration;

    PluginRuntime(
            URLClassLoader loader,
            ExecutorService executor,
            Registration registration) {
        this.loader = loader;
        this.executor = executor;
        this.registration = registration;
    }

    @Override
    public void close() throws Exception {
        registration.close();

        executor.shutdown();
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }

        loader.close();
    }
}
~~~

Đây là skeleton minh họa. Trong ứng dụng thật, cần xử lý interruption, exception trong từng bước và bảo đảm mọi cleanup vẫn được thử ngay cả khi một bước thất bại. loader.close() không unload class; sau close, phải bỏ các reference mạnh tới loader và plugin objects.

### 14.1. Cleanup phải theo ownership

Mỗi resource/plugin registration cần có owner và close action:

| Thành phần | Cleanup khi unload |
|---|---|
| Listener/event subscription | Unregister hoặc đóng registration handle |
| MBean | Unregister khỏi MBeanServer |
| JDBC driver | Deregister nếu plugin đăng ký và sở hữu driver |
| Executor | Ngừng submit, cancel pending task, shutdown và chờ worker |
| Thread riêng | Stop bằng protocol, interrupt nếu phù hợp, join và khôi phục context loader |
| ThreadLocal | Remove trên thread đã set |
| Cache | Xóa entry giữ Class, Method, MethodHandle hoặc plugin instance |
| Shutdown hook | Gỡ hook nếu plugin đã đăng ký và chưa chạy |
| Native callback | Unregister và xóa JNI global reference |
| URLClassLoader | Close file/JAR resources, sau đó bỏ strong references |

Không xóa resource do component khác sở hữu. Lifecycle API cần phân định rõ registration thuộc plugin hay application.

### 14.2. Tránh cleanup một phần

Nếu chỉ đóng URLClassLoader nhưng để executor sống, thread vẫn có thể giữ context loader hoặc task của plugin. Nếu chỉ unregister listener nhưng giữ MethodHandle trong cache, loader vẫn có thể còn reachable.

Dùng một lifecycle coordinator để cleanup theo thứ tự:
1. Ngừng nhận công việc mới.
2. Ngừng callback/event mới.
3. Chờ hoặc hủy task đang chạy.
4. Gỡ đăng ký toàn cục.
5. Xóa ThreadLocal và cache.
6. Đóng native/file resource.
7. Khôi phục context class loader.
8. Bỏ các strong reference tới plugin, class và loader.

Thứ tự cụ thể phụ thuộc dependency giữa resource. Ví dụ callback phải được unregister trước khi đóng native library mà callback trỏ tới.

## 15. Tuning Metaspace sau khi đã hiểu nguyên nhân

Sau khi xác nhận class loader lifecycle đúng và class generation có giới hạn, mới xem xét sizing.

### 15.1. MaxMetaspaceSize

Ví dụ:

~~~shell
java -XX:MaxMetaspaceSize=512m -jar service.jar
~~~

Giới hạn thấp giúp phát hiện metadata growth sớm nhưng có thể gây OutOfMemoryError: Metaspace nếu ứng dụng hợp lệ cần nhiều class. Giới hạn cao hơn cho phép nhiều metadata hơn nhưng vẫn phải nằm trong container memory budget.

Không tăng cap để che giấu loader leak. Nếu mỗi lần reload thêm một loader không unload, cap lớn hơn chỉ trì hoãn sự cố.

### 15.2. MetaspaceSize không phải giới hạn

-XX:MetaspaceSize thường bị hiểu nhầm là maximum. Đây là initial high-water mark/threshold liên quan tới metadata GC trigger và có thể được JVM điều chỉnh. Đặt MaxMetaspaceSize mới thiết lập hard cap.

### 15.3. CompressedClassSpaceSize

Nếu dùng compressed class pointers, class space có reservation và giới hạn riêng. Lỗi Compressed class space cần được phân tích theo class-space configuration và số class metadata phù hợp, không chỉ nhìn tổng Metaspace used.

Kiểm tra:
~~~shell
jcmd <pid> VM.flags -all
jcmd <pid> VM.native_memory summary scale=MB
~~~

Tác động của flags có thể khác theo kiến trúc, JDK và vendor. Thay đổi từng cờ một và đo lại bằng cùng workload.

## 16. Checklist điều tra khi Metaspace tăng

| Bằng chứng | Câu hỏi |
|---|---|
| Loaded class count | Số class hiện tại tăng hay chỉ tổng cumulative tăng? |
| Unloaded class count | Có unload sau plugin reload không? |
| Loader stats | Loader nào tăng số class/Metaspace? |
| Metaspace used | Used tăng theo từng generation hay ổn định? |
| Metaspace committed | Chunk được giữ để tái sử dụng hay đang commit thêm? |
| NMT Class diff | Native memory category Class tăng bao nhiêu? |
| Class load/unload logs | Class nào và loader nào được nạp/unload? |
| JFR | Tần suất class load, unload và thời điểm reload? |
| Heap dump | Loader cũ có đường strong reference tới GC root nào? |
| Thread dump | Thread, context class loader hoặc executor nào còn sống? |
| Native code | Có JNI global reference hoặc callback giữ object không? |
| Dynamic generator | Class name/schema cardinality có tăng không? |

Đừng dừng điều tra khi chỉ thấy ClassLoader object trong heap histogram. Cần xác định loader đó thuộc generation nào, có còn hợp lệ về nghiệp vụ không và root nào giữ nó.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Metaspace nằm trong Java heap | Metaspace là native memory; ClassLoader và Class object vẫn là heap objects |
| Một class được xác định chỉ bởi tên | Danh tính class gồm binary name và defining loader |
| Gọi URLClassLoader.close() sẽ unload class | close giải phóng tài nguyên loader như JAR handles; loader vẫn cần không reachable |
| Xóa instance khỏi cache là đủ | Thread, ThreadLocal, listener, MethodHandle hoặc JNI global ref vẫn có thể giữ loader |
| TotalLoadedClassCount tăng nghĩa là leak | Đây là số tích lũy; phải xem loaded hiện tại và unloaded count |
| Metaspace committed không giảm nghĩa là leak | Chunk trống có thể được giữ để tái sử dụng; xem used và loader stats |
| Heap dump cho biết toàn bộ Metaspace | Heap dump cho object graph; native metadata cần NMT/Metaspace stats |
| System.gc() sẽ unload plugin ngay | GC không thể thu hồi loader còn reachable và không bảo đảm thời điểm unload |
| Tăng MaxMetaspaceSize sửa leak | Nó chỉ tăng ngân sách; retention hoặc class generation không giới hạn vẫn tồn tại |
| Một loader cho mỗi class luôn tốt hơn | Quá nhiều loader cũng tăng overhead và vẫn leak nếu loader bị giữ |
| WeakReference ở cache bảo đảm không leak | Một đường strong reference khác vẫn có thể giữ loader; weak key/strong value có thể tạo retention |
| Hidden class không thể bị giữ sống | Instance, handle hoặc object graph vẫn có thể kéo dài lifetime liên quan |
| Class unload phải làm RSS giảm ngay | Used metadata có thể giảm trong khi committed/reserved memory được tái sử dụng |
| JNI không liên quan class loader leak | JNI global references và callback có thể giữ Java objects/loader sống |

## 18. Quy trình chẩn đoán từ đầu tới cuối

Khi Metaspace tăng qua nhiều lần deploy hoặc class generation:

1. **Ghi runtime identity:** JDK vendor/version/build, collector, class unloading flags và metaspace limits.
2. **Lấy baseline:** ClassLoadingMXBean, VM.classloader_stats, Metaspace used/committed và NMT.
3. **Tái hiện một vòng:** nạp plugin hoặc sinh class bằng workload đại diện.
4. **Đo sau hoạt động:** class count, loader count, class metadata và native Class category.
5. **Thực hiện unload theo lifecycle:** unregister, dừng task/thread, clear ThreadLocal/cache, close resources.
6. **Quan sát GC/class unloading:** dùng class unload log và JFR.
7. **So sánh snapshot:** xác định loader cũ có biến mất và used Metaspace có ổn định không.
8. **Nếu loader còn sống:** tạo heap dump và tìm Path to GC Roots.
9. **Nếu class count tăng trong cùng loader:** điều tra generator, schema cardinality và cache.
10. **Nếu NMT Class không giải thích RSS:** kiểm tra native libraries, JNI và các category khác.
11. **Sửa đúng owner:** cleanup registration, thread, cache hoặc giới hạn class generation.
12. **Lặp lại nhiều generation:** chứng minh memory ổn định qua nhiều lần reload.
13. **Chỉ sau đó mới sizing:** điều chỉnh MaxMetaspaceSize hoặc class-space flags theo peak hợp lệ.
14. **Lưu bằng chứng:** logs, JFR, NMT diff, loader stats và heap dump để so sánh regression.

Một lần GC làm Metaspace giảm không đủ chứng minh leak đã hết. Hãy chạy nhiều vòng tạo/unload class loader và xem xu hướng dài hạn.

## 19. Ghi nhớ

- Class identity gồm binary name và defining class loader.
- HotSpot gắn class metadata với vòng đời loader thông qua ClassLoaderData và cấp phát metadata trong Metaspace.
- Metaspace là native memory; object ClassLoader, Class và plugin instances vẫn nằm trên Java heap.
- Class loader leak xảy ra khi loader hết vòng đời nghiệp vụ nhưng vẫn reachable từ GC root.
- Thread/context class loader, ThreadLocal, executor task, listener, static registry, cache, MBean, JDBC driver và JNI global reference là các nguồn retention thường gặp.
- Class unloading gắn với khả năng thu hồi defining loader và chu kỳ GC hỗ trợ class unloading; không xảy ra ngay khi gọi close().
- Sinh class theo request/schema không giới hạn có thể làm Metaspace tăng dù không có loader leak.
- LoadedClassCount, TotalLoadedClassCount và UnloadedClassCount có semantics khác nhau; không dùng total cumulative để kết luận leak.
- Phân biệt Metaspace used, committed và reserved; committed/RSS không nhất thiết giảm ngay sau unload.
- Dùng jcmd VM.classloader_stats, ClassLoadingMXBean, NMT, unified class load/unload logs và JFR để quan sát.
- Heap dump/MAT tìm strong path tới class loader; NMT và Metaspace stats đo phần native metadata.
- URLClassLoader.close() đóng tài nguyên loader nhưng không tự unload class; phải bỏ mọi strong reference.
- Không dùng System.gc() hoặc tăng MaxMetaspaceSize để che giấu lifecycle leak.
- Xác minh bằng nhiều vòng reload: loader cũ được unload, loaded count/Metaspace used ổn định và không có tăng trưởng vô hạn.

Khi Metaspace tăng sau mỗi lần sinh hoặc nạp class, hãy xác định đó là class generation hợp lệ, class loader còn bị giữ hay metadata đang được giữ để tái sử dụng. Đo loader count và class count, tìm đường strong reference từ GC roots, rồi đối chiếu NMT và Metaspace used. Chỉ khi lifecycle và class generation đã được kiểm soát mới nên điều chỉnh giới hạn bộ nhớ.

## Tài liệu tham khảo

- Java Virtual Machine Specification — Loading, Linking, and Initialization: https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-5.html
- Java Management Extensions — ClassLoadingMXBean: https://docs.oracle.com/en/java/javase/24/docs/api/java.management/java/lang/management/ClassLoadingMXBean.html
- jcmd command reference: https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html
- Native Memory Tracking: https://docs.oracle.com/en/java/javase/24/vm/native-memory-tracking.html
- Java Flight Recorder API: https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/package-summary.html
- HotSpot Virtual Machine Garbage Collection Tuning Guide: https://docs.oracle.com/en/java/javase/24/gctuning/

