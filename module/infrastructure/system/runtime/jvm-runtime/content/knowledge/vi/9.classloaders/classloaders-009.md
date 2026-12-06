# Điều kiện dỡ lớp và quan hệ với khả năng thu hồi class loader

Trong JVM, một class loader không chỉ tìm và nạp class file. Nó còn xác định namespace của các kiểu mà nó định nghĩa. Khi ứng dụng triển khai lại plugin, thay thế module hoặc nạp nhiều phiên bản thư viện, class loader cũ cần có khả năng được thu hồi để metadata của các lớp và những đối tượng liên quan không tiếp tục chiếm bộ nhớ.

JVM không cung cấp một lệnh `unloadClass()` để ứng dụng tùy ý dỡ từng lớp. Việc dỡ lớp (class unloading) gắn với khả năng thu hồi của **defining class loader**: khi class loader không còn được tham chiếu mạnh từ các GC root, JVM có thể thu hồi loader và dỡ các lớp do loader đó định nghĩa trong một chu kỳ GC có hỗ trợ class unloading.

Vì vậy, một class loader chỉ có thể được thu hồi khi toàn bộ đồ thị tham chiếu giữ nó sống đã được giải phóng. Chỉ gọi `URLClassLoader.close()`, gán một biến thành `null` hoặc gọi `System.gc()` không bảo đảm lớp được dỡ. Bài học này giải thích điều kiện đó, các nguồn tham chiếu thường giữ loader sống, cách thiết kế vòng đời plugin và cách xác minh class unloading trong runtime.

## 1. Class unloading là gì?

Khi JVM nạp một lớp, nó tạo các cấu trúc runtime cho lớp đó, bao gồm metadata lớp, thông tin phương thức, runtime constant pool và những cấu trúc liên quan. Với HotSpot, phần lớn metadata lớp được lưu trong Metaspace, thuộc native memory.

Nếu ứng dụng nạp lớp động qua plugin loader, mỗi lần triển khai plugin có thể tạo thêm một nhóm lớp. Khi plugin cũ không còn được sử dụng, JVM cần có khả năng thu hồi các lớp đó để giải phóng metadata và những đối tượng chỉ còn thuộc về plugin.

**Class unloading** là quá trình JVM loại bỏ định nghĩa lớp khỏi runtime khi các điều kiện thu hồi được đáp ứng. Nó khác với:

- **Đóng class loader:** đóng tài nguyên mà loader quản lý, ví dụ JAR hoặc file handle.
- **Xóa một biến tham chiếu:** chỉ bỏ một cạnh trong đồ thị tham chiếu; có thể còn nhiều đường khác giữ loader sống.
- **Kết thúc một instance:** đối tượng plugin được thu gom không có nghĩa loader chắc chắn đã unreachable.
- **Giảm RSS ngay lập tức:** metadata được thu hồi không bảo đảm hệ điều hành lập tức nhận lại toàn bộ trang bộ nhớ.

Với các class loader ứng dụng thông thường, class unloading thường diễn ra theo vòng đời của defining loader. JVM không cung cấp API để yêu cầu dỡ một class riêng lẻ trong khi loader vẫn còn được giữ sống và tiếp tục sử dụng.

## 2. Điều kiện cốt lõi: defining class loader phải có thể được thu hồi

Điều kiện quan trọng nhất là **class loader định nghĩa lớp không còn reachable từ GC roots qua các tham chiếu mạnh**. Khi defining loader không còn reachable, các lớp do loader đó định nghĩa có thể đủ điều kiện để JVM dỡ trong một chu kỳ GC có hỗ trợ class unloading.

Có thể hình dung:

~~~mermaid
flowchart TD
    A["GC roots"] --> B{"Còn đường tham chiếu mạnh đến loader?"}
    B -- "Có" --> C["Class loader vẫn reachable"]
    C --> D["Các lớp do loader định nghĩa chưa thể dỡ"]
    B -- "Không" --> E["Loader trở nên unreachable"]
    E --> F["GC có hỗ trợ class unloading"]
    F --> G["JVM có thể dỡ các lớp của loader"]
    G --> H["Metadata lớp có thể được thu hồi"]
~~~

Đây là điều kiện về khả năng thu hồi, không phải cam kết rằng lớp sẽ được dỡ ngay tại thời điểm biến cuối cùng mất tham chiếu. JVM quyết định thời điểm thực hiện dựa trên chu kỳ GC, cấu hình và implementation.

### 2.1. Class identity gắn với defining loader

Danh tính runtime của một lớp không chỉ dựa trên tên. Có thể hiểu nó bằng cặp:

~~~text
(binary class name, defining class loader)
~~~

Hai class loader khác nhau có thể định nghĩa hai lớp cùng tên, nhưng JVM xem đó là hai kiểu runtime khác nhau. Khi một plugin loader được thu hồi, các định nghĩa lớp thuộc namespace của nó có thể được dỡ mà không ảnh hưởng đến lớp cùng tên được định nghĩa bởi loader khác.

### 2.2. Đối tượng Class và instance có thể giữ loader sống

Một instance được tạo từ lớp do plugin loader định nghĩa cần metadata của lớp đó. Đối tượng `Class` cũng đại diện cho định nghĩa lớp và liên hệ với defining loader. Vì vậy, nếu một đối tượng hoặc một `Class` từ plugin vẫn được tham chiếu mạnh bởi thành phần sống lâu, defining loader có thể tiếp tục reachable.

Ví dụ, registry của ứng dụng chính giữ:

~~~java
Map<String, Class<?>> pluginTypes;
~~~

Nếu map vẫn giữ `Class` của plugin, việc bỏ biến `pluginLoader` ở một nơi khác không đủ để thu hồi loader. Cần gỡ đăng ký và xóa mọi tham chiếu mạnh đến kiểu hoặc instance thuộc plugin.

## 3. Vòng tham chiếu không tự ngăn được GC

Một class loader có thể tham chiếu đến các class mà nó đã định nghĩa; các class lại có thể tham chiếu ngược đến loader, static object hoặc nhau. Điều đó tạo thành một đồ thị có chu trình.

GC hiện đại không chỉ đếm số tham chiếu. Nó xác định khả năng tiếp cận bắt đầu từ GC roots. Một chu trình chỉ chứa các đối tượng không còn đường đi từ root vẫn có thể được thu gom.

~~~mermaid
flowchart LR
    A["ClassLoader"] --> B["Class A"]
    B --> C["Static cache"]
    C --> D["Class B"]
    D --> A
    R["GC root"] -. "không còn đường đi" .-> A
~~~

Nếu toàn bộ chu trình chỉ tham chiếu lẫn nhau và không có root bên ngoài, GC có thể thu hồi nó. Ngược lại, chỉ một tham chiếu mạnh từ một đối tượng sống lâu ở bên ngoài chu trình cũng có thể giữ cả đồ thị tồn tại.

Vì vậy, không nên chỉ tìm các tham chiếu vòng bên trong plugin. Hãy tìm đường đi từ GC root đến class loader, class object hoặc instance của plugin.

## 4. GC roots và những đường tham chiếu thường giữ class loader sống

GC root là điểm bắt đầu mà collector dùng để xác định các đối tượng đang reachable. Các root và đường tham chiếu cụ thể phụ thuộc JVM, nhưng khi điều tra class loader leak, cần kiểm tra những nhóm sau:

| Nguồn tham chiếu | Ví dụ giữ loader sống |
|---|---|
| Stack của luồng đang hoạt động | Một frame đang thực thi mã plugin, giữ instance, Class hoặc class loader trong biến cục bộ. |
| Thread context class loader (TCCL) | Một thread pool sống lâu vẫn đặt context class loader là loader của plugin cũ. |
| ThreadLocal | Giá trị trong ThreadLocal của worker thread giữ đối tượng plugin hoặc Class của plugin. |
| Static field trong lớp sống lâu | Cache của ứng dụng chính giữ plugin instance, Class, Method hoặc callback. |
| Registry và listener | Plugin đăng ký listener, callback, service hoặc handler nhưng không hủy đăng ký. |
| JNI global reference | Native code giữ global reference đến đối tượng hoặc Class của plugin. |
| Reflection và method handle | Một đối tượng `Class`, `Method`, `Constructor`, `Field` hoặc `MethodHandle` còn được cache. |
| Executor và timer | Tác vụ chưa hoàn tất hoặc thread do plugin tạo vẫn sống và giữ class loader. |
| Shutdown hook | Hook đăng ký bởi plugin vẫn được JVM giữ trong danh sách hook. |
| Framework cache | Cache của logging, serialization, ORM, proxy hoặc dependency injection giữ kiểu plugin. |
| MBean hoặc driver registry | Thành phần plugin đã đăng ký với registry dùng chung nhưng chưa deregister. |

Một số nguồn cần chú ý đặc biệt trong ứng dụng máy chủ:

- Thread do container hoặc executor dùng chung tạo có thể sống qua nhiều lần redeploy.
- Context class loader trên thread có thể trỏ đến plugin loader dù task plugin đã hoàn tất.
- Cache của thư viện chạy ở parent loader có thể giữ Class hoặc callback từ child loader.
- JNI global reference không được GC Java tự động xóa nếu native code không gọi hàm release tương ứng.

## 5. Thread context class loader và thread pool

Thread context class loader được nhiều framework dùng để tìm resource hoặc provider trong ngữ cảnh ứng dụng hiện tại. Một thread có thể giữ loader qua:

~~~java
thread.setContextClassLoader(pluginLoader);
~~~

Nếu thread đó thuộc pool dùng chung và sống lâu hơn plugin, TCCL có thể giữ plugin loader reachable sau khi plugin đã dừng.

Khi thực thi tác vụ cần TCCL riêng, hãy lưu giá trị cũ và khôi phục trong `finally`:

~~~java
ClassLoader previous =
    Thread.currentThread().getContextClassLoader();

try {
    Thread.currentThread().setContextClassLoader(pluginLoader);
    runPluginTask();
} finally {
    Thread.currentThread().setContextClassLoader(previous);
}
~~~

Nếu plugin tự tạo thread, quy trình dừng cần:

1. Ngừng gửi công việc mới cho thread.
2. Yêu cầu thread dừng hoặc interrupt theo hợp đồng tác vụ.
3. Chờ thread kết thúc bằng `join()` với timeout phù hợp.
4. Xóa ThreadLocal và khôi phục TCCL nếu thread được tái sử dụng.
5. Xác nhận không còn stack frame đang chạy mã plugin.

Không nên chỉ gọi `shutdown()` trên executor rồi bỏ tham chiếu. Executor có thể vẫn có worker thread đang chạy hoặc chờ tác vụ. Cần chờ hoàn tất, xử lý timeout và đóng các tài nguyên gắn với tác vụ.

## 6. Static field: khi nào giữ loader và khi nào không?

Static field có thể giữ đối tượng plugin sống lâu, nhưng cần phân biệt nơi khai báo field và class loader của lớp khai báo.

Ví dụ:

~~~java
// Lớp Registry được định nghĩa bởi application class loader.
public class Registry {
    static final Map<String, Object> VALUES = new HashMap<>();
}
~~~

Nếu plugin đăng ký instance:

~~~java
Registry.VALUES.put("payment", pluginInstance);
~~~

thì static map thuộc lớp sống lâu đang giữ instance của plugin. Instance giữ class của nó, và class liên hệ với defining loader. Plugin loader vì vậy vẫn reachable.

Khi dừng plugin, cần gỡ đăng ký:

~~~java
Registry.VALUES.remove("payment");
~~~

Ngược lại, static field chỉ tạo chu trình tham chiếu bên trong các lớp cùng plugin loader không nhất thiết gây leak. Nếu không có root bên ngoài giữ chu trình, GC vẫn có thể thu hồi nó.

Nguyên tắc thực tế: kiểm tra cache và registry được định nghĩa bởi loader sống lâu trước tiên, vì chúng thường tạo đường tham chiếu từ root đến plugin.

## 7. Các callback, listener và registry dùng chung

Plugin thường đăng ký callback vào thành phần sống lâu:

~~~java
EventBus.register(pluginListener);
MetricsRegistry.register(pluginMetrics);
ServiceRegistry.register(pluginService);
~~~

Nếu API không có thao tác unregister hoặc plugin không gọi thao tác đó khi dừng, registry có thể giữ instance, lambda, method reference hoặc proxy của plugin.

Một lambda được tạo từ mã plugin có thể giữ tham chiếu đến lớp triển khai hoặc trạng thái captured. Một proxy có thể giữ invocation handler do plugin định nghĩa. Những đối tượng này đều có thể kéo defining loader của plugin sống.

Khi thiết kế API plugin, nên trả về handle đăng ký có thể đóng:

~~~java
try (Registration registration =
         eventBus.register(listener)) {
    runPlugin();
}
~~~

Ví dụ trên minh họa ý tưởng; `Registration` là API do ứng dụng định nghĩa và triển khai `AutoCloseable`. Đóng registration cần gỡ callback khỏi registry dùng chung.

## 8. JNI global reference và native code

Native code có thể giữ tham chiếu Java lâu hơn một lời gọi JNI bằng cách tạo global reference:

~~~c
jobject global = (*env)->NewGlobalRef(env, object);
~~~

Global reference giữ đối tượng Java reachable cho đến khi native code xóa nó:

~~~c
(*env)->DeleteGlobalRef(env, global);
~~~

Nếu global reference trỏ đến instance, Class hoặc callback thuộc plugin, nó có thể giữ defining class loader sống. GC Java không thể tự giải phóng global reference mà native code vẫn đang giữ.

Khi dừng plugin có JNI integration, cần có API shutdown để:

- Ngăn native callback mới.
- Chờ callback đang chạy hoàn tất.
- Xóa global reference.
- Detach các native thread đã attach theo đúng vòng đời.
- Giải phóng native resource và unregister callback ở phía native.

Đây là một nguyên nhân khó tìm vì heap dump có thể chỉ ra JNI global reference như đường giữ đối tượng, nhưng mã Java không có biến thông thường để xóa tham chiếu đó.

## 9. URLClassLoader.close() không phải class unloading

Một hiểu nhầm phổ biến là gọi:

~~~java
urlClassLoader.close();
~~~

sẽ dỡ tất cả lớp do loader định nghĩa. Điều đó không đúng.

`URLClassLoader.close()` đóng các tài nguyên mà loader đã mở, chẳng hạn JAR file và resource handle. Nó không xóa class definition khỏi JVM, không xóa các instance đang sống và không tự loại bỏ tham chiếu đến loader.

Class unloading chỉ có thể diễn ra khi defining loader đủ điều kiện thu hồi và JVM thực hiện chu kỳ GC có hỗ trợ class unloading.

Ví dụ vòng đời:

~~~mermaid
flowchart TD
    A["Tạo URLClassLoader"] --> B["Nạp lớp plugin"]
    B --> C["Tạo instance và chạy plugin"]
    C --> D["Dừng nhận tác vụ"]
    D --> E["Gỡ listener, registry, cache"]
    E --> F["Dừng thread và xóa ThreadLocal/TCCL"]
    F --> G["Đóng tài nguyên loader"]
    G --> H["Bỏ các tham chiếu mạnh đến loader và lớp"]
    H --> I["Loader có thể trở nên unreachable"]
    I --> J["GC có hỗ trợ class unloading"]
    J --> K["Các lớp có thể được unload"]
~~~

Đóng loader là một bước quản lý tài nguyên hữu ích, nhưng phải thực hiện cùng quy trình tháo gỡ tham chiếu.

## 10. Ví dụ quản lý vòng đời plugin

Một ứng dụng có thể dùng parent class loader để định nghĩa API chung và một URLClassLoader riêng cho từng plugin:

~~~java
URLClassLoader pluginLoader = new URLClassLoader(
    pluginUrls,
    Plugin.class.getClassLoader()
);

Class<?> implementation =
    Class.forName("com.example.plugin.PaymentPlugin", true, pluginLoader);

Plugin plugin = (Plugin) implementation
    .getDeclaredConstructor()
    .newInstance();

plugin.start();
~~~

Khi plugin dừng, ứng dụng cần thực hiện các bước cleanup theo thứ tự phụ thuộc:

~~~java
void stopPlugin(PluginHandle handle) throws Exception {
    // 1. Ngừng nhận công việc mới và yêu cầu plugin dừng.
    handle.plugin().stop();

    // 2. Gỡ mọi listener, service, MBean, driver và callback đã đăng ký.
    handle.unregisterResources();

    // 3. Dừng executor/thread của plugin và chờ kết thúc.
    handle.stopWorkers();

    // 4. Xóa cache hoặc registry ở parent loader đang giữ plugin object/Class.
    handle.clearSharedCaches();

    // 5. Đóng JAR và resource do URLClassLoader mở.
    handle.loader().close();

    // 6. Bỏ tham chiếu mạnh được quản lý bởi PluginHandle.
    handle.releaseReferences();
}
~~~

Đây là cấu trúc minh họa; các phương thức `unregisterResources`, `stopWorkers`, `clearSharedCaches` và `releaseReferences` là trách nhiệm cụ thể của ứng dụng. Trong triển khai thực tế, hãy dùng `try/finally` để đảm bảo bước cleanup sau vẫn được thử khi một bước trước ném lỗi, đồng thời ghi log từng bước thất bại.

Điểm quyết định là sau khi cleanup hoàn tất, không còn root bên ngoài giữ plugin loader, class, instance, thread, callback hoặc resource wrapper. Nếu một bước cleanup thất bại, loader có thể vẫn reachable và không thể unload.

## 11. Tham chiếu yếu để quan sát khả năng thu hồi

Có thể dùng `WeakReference<ClassLoader>` để theo dõi loader mà không tự giữ nó sống:

~~~java
ReferenceQueue<ClassLoader> queue = new ReferenceQueue<>();
WeakReference<ClassLoader> watch =
    new WeakReference<>(pluginLoader, queue);
~~~

Sau khi cleanup và bỏ tất cả tham chiếu mạnh đến loader, chương trình có thể kiểm tra reference queue:

~~~java
Reference<? extends ClassLoader> cleared = queue.poll();
if (cleared != null) {
    System.out.println("Class loader đã được GC xử lý");
}
~~~

Đây chỉ là công cụ quan sát khả năng thu hồi đối tượng loader. Reference được enqueue khi referent bị xác định là weakly reachable và bị xóa theo quy tắc reference processing. Nó không phải API điều khiển class unloading và không cho biết chính xác thời điểm metadata được trả về hệ điều hành.

Để dùng phép thử này đúng cách:

- Đặt việc tạo plugin loader và cleanup trong một phương thức riêng để tránh local variable còn sống lâu hơn dự kiến.
- Không gọi `watch.get()` rồi giữ kết quả trong một biến mạnh khi đang chờ GC.
- Xóa tham chiếu trong registry, field, thread và cache trước khi kiểm tra.
- Không dựa vào một lần `System.gc()` để khẳng định loader phải được thu hồi.

## 12. System.gc() không bảo đảm class unloading ngay lập tức

`System.gc()` chỉ là yêu cầu JVM xem xét thực hiện GC; JVM có thể bỏ qua yêu cầu hoặc thực hiện theo chính sách của collector. Ngay cả khi một chu kỳ GC diễn ra, thời điểm và phạm vi class unloading phụ thuộc implementation, collector, cấu hình và trạng thái runtime.

Các yếu tố có thể ảnh hưởng:

- Class loader vẫn reachable qua một đường tham chiếu mạnh.
- GC chưa chạy hoặc chưa đến chu kỳ có xử lý class unloading.
- Cấu hình JVM tắt class unloading, ví dụ tùy chọn HotSpot `-Xnoclassgc`.
- Collector hoặc chế độ vận hành có chính sách class unloading khác nhau.
- Một số lớp được định nghĩa bởi loader sống lâu như bootstrap/platform thường tồn tại suốt vòng đời tiến trình.

Không nên đưa `System.gc()` vào logic redeploy để cố ép unload. Cách đúng là loại bỏ tham chiếu và để GC xử lý theo chính sách của JVM.

## 13. Class unloading và Metaspace

Trong HotSpot, metadata lớp được lưu chủ yếu trong Metaspace. Khi class loader đủ điều kiện thu hồi và lớp được unload, vùng metadata liên quan có thể được tái sử dụng hoặc giải phóng theo quản lý của Metaspace.

Tuy nhiên, cần phân biệt:

- **Class metadata đã được thu hồi:** JVM có thể tái sử dụng vùng Metaspace cho lớp khác.
- **Metaspace committed:** vùng bộ nhớ JVM đã cam kết sử dụng; có thể vẫn được giữ lại để tái sử dụng.
- **RSS của tiến trình:** lượng trang bộ nhớ đang cư trú theo cách đo của hệ điều hành.

Vì vậy, class unloading thành công không đồng nghĩa RSS phải giảm ngay. JVM có thể giữ lại các chunk hoặc vùng đã commit để tránh phải cấp phát lại ở lần nạp lớp tiếp theo. Hãy theo dõi số lớp được unload, mức sử dụng Metaspace và xu hướng theo nhiều lần redeploy thay vì chỉ nhìn RSS tại một thời điểm.

Nếu Metaspace tăng liên tục sau mỗi lần triển khai plugin và số class loader không giảm, đó là dấu hiệu cần điều tra. Nếu class loader đã được unload nhưng RSS vẫn cao, có thể JVM đang giữ vùng đã commit hoặc tiến trình còn loại native memory khác.

## 14. Cách quan sát class loading và unloading

Không có một metric duy nhất giải thích đầy đủ vòng đời class loader. Hãy kết hợp unified logging, JFR, jcmd và heap dump.

### 14.1. Unified logging của HotSpot

Có thể ghi log nạp và dỡ lớp:

~~~bash
java -Xlog:class+load=info,class+unload=info -jar application.jar
~~~

`class+load` ghi nhận lớp được nạp; `class+unload` ghi nhận lớp được unload. Log unload là bằng chứng trực tiếp hữu ích để xác nhận JVM đã dỡ lớp. Tên tag và mức log cần được kiểm tra trên JVM cụ thể:

~~~bash
java -Xlog:help
~~~

Khi điều tra redeploy, hãy lưu log qua nhiều chu kỳ. Nếu class load tăng nhưng không có class unload tương ứng, cần kiểm tra class loader cũ có còn reachable hoặc class unloading có bị tắt hay không.

### 14.2. jcmd và thống kê class loader

Với HotSpot, có thể xem các tiến trình Java:

~~~bash
jcmd -l
~~~

Với PID của ứng dụng:

~~~bash
jcmd <pid> VM.classloader_stats
jcmd <pid> VM.metaspace
~~~

Các lệnh khả dụng phụ thuộc phiên bản JDK. Kiểm tra trợ giúp của JVM đang chạy:

~~~bash
jcmd <pid> help
~~~

`VM.classloader_stats` giúp xem số lượng loader, số lớp và thống kê liên quan theo loader. `VM.metaspace` có thể cung cấp số liệu về Metaspace trên các phiên bản HotSpot hỗ trợ. Chụp nhiều mẫu trước và sau redeploy để thấy xu hướng.

### 14.3. Java Flight Recorder

JFR có các sự kiện liên quan class load, class define và class unload tùy phiên bản JDK. Có thể bắt đầu một recording:

~~~bash
jcmd <pid> JFR.start name=class-lifecycle settings=profile duration=120s filename=class-lifecycle.jfr
~~~

Mở tệp bằng Java Mission Control để phân tích số lớp được nạp/dỡ và tương quan với thời gian triển khai, GC hoặc hoạt động ứng dụng. Bộ sự kiện và mức chi tiết phụ thuộc cấu hình recording; nếu cần điều tra sâu, kiểm tra event settings của JFR.

### 14.4. Heap dump và đường đi đến GC root

Khi nghi ngờ class loader leak, tạo heap dump:

~~~bash
jcmd <pid> GC.heap_dump ./classloader-leak.hprof
~~~

Mở dump bằng Eclipse Memory Analyzer (MAT) hoặc công cụ tương đương:

1. Tìm các đối tượng `ClassLoader` hoặc loader tùy chỉnh.
2. So sánh số lượng loader theo từng lần redeploy.
3. Dùng dominator tree để tìm đối tượng giữ nhiều bộ nhớ.
4. Xem **Path to GC Roots** cho loader đáng ngờ.
5. Tìm root đầu tiên nằm ngoài plugin, ví dụ thread, static cache, registry hoặc JNI global reference.

Heap dump có thể chứa dữ liệu nhạy cảm của ứng dụng. Lưu trữ và chia sẻ dump theo chính sách bảo mật nội bộ; dump cũng có thể lớn và làm tiến trình tạm dừng trong lúc tạo.

## 15. Ví dụ điều tra: Metaspace tăng sau mỗi lần redeploy

Giả sử một máy chủ triển khai plugin nhiều lần. Sau mỗi lần redeploy:

- Số lớp được nạp tăng.
- Metaspace used tăng dần.
- Sau GC, Metaspace không giảm đáng kể.
- Bộ nhớ heap của đối tượng nghiệp vụ vẫn ổn định.

Một quy trình điều tra:

1. Ghi lại thời điểm và số lần redeploy.
2. Lấy `VM.classloader_stats` trước và sau mỗi lần triển khai.
3. Theo dõi log `class+unload` để xem lớp của plugin cũ có được dỡ hay không.
4. Nếu không unload, tạo heap dump và tìm class loader cũ.
5. Xem Path to GC Roots để tìm thread, TCCL, ThreadLocal, static registry, callback hoặc JNI global reference.
6. Sửa lifecycle cleanup rồi lặp lại phép thử trong môi trường kiểm thử.

Ví dụ phát hiện:

~~~text
GC Root
  -> application ThreadPool
  -> WorkerThread
  -> contextClassLoader
  -> PluginClassLoader #4
  -> PluginClass
  -> Plugin static state
~~~

Trong trường hợp này, thread pool thuộc ứng dụng chính vẫn sống sau redeploy và worker thread giữ TCCL là plugin loader cũ. Cách xử lý là khôi phục TCCL sau tác vụ hoặc dừng worker thuộc plugin, xóa ThreadLocal và xác nhận thread không còn giữ loader.

Một đường giữ khác có thể là:

~~~text
GC Root
  -> Parent-loaded EventBus
  -> ListenerRegistry
  -> PluginListener
  -> PluginClass
  -> PluginClassLoader
~~~

Khi đó, cần unregister listener trước khi bỏ plugin loader.

## 16. Phân biệt class loader leak với tăng class bình thường

Một ứng dụng có thể nạp nhiều lớp hợp lệ mà không bị leak. Ví dụ framework sinh proxy, lambda metafactory tạo lớp hỗ trợ, hoặc ứng dụng tải module mới trong suốt vòng đời.

Các dấu hiệu giúp phân biệt:

| Quan sát | Khả năng |
|---|---|
| Số class loader tăng sau mỗi redeploy và loader cũ không biến mất | Có thể có class loader leak. |
| Số lớp tăng nhưng số loader ổn định | Có thể là tải lớp động trong cùng loader hoặc workload mới. |
| Class unload log xuất hiện sau GC và Metaspace used giảm | Có bằng chứng class unloading đang hoạt động. |
| Loader bị GC nhưng RSS chưa giảm | JVM có thể giữ vùng Metaspace đã commit để tái sử dụng. |
| Heap dump cho thấy đường từ thread/cache đến loader cũ | Có root giữ loader sống. |
| Metaspace tăng nhưng không có nhiều lớp mới | Kiểm tra metadata, class generation, cấu hình và số liệu native khác. |

Đừng kết luận chỉ dựa vào một lần đo. So sánh số lớp, số loader, Metaspace, số lần redeploy và log GC qua một khoảng thời gian đủ dài.

## 17. Checklist thiết kế plugin có thể unload

Trước khi coi plugin đã dừng hoàn toàn, kiểm tra:

- Ngừng nhận request, event và tác vụ mới.
- Dừng executor, scheduler, timer và thread do plugin tạo.
- Chờ thread kết thúc; khôi phục TCCL của worker thread dùng chung.
- Xóa ThreadLocal và các context gắn với plugin.
- Unregister listener, callback, service provider, MBean và JDBC driver nếu đã đăng ký.
- Xóa cache ở parent/application loader có chứa plugin instance, Class, Method hoặc MethodHandle.
- Xóa JNI global reference và dừng native callback.
- Đóng stream, JAR và resource; gọi `URLClassLoader.close()` nếu dùng URLClassLoader.
- Bỏ mọi tham chiếu mạnh đến plugin instance, Class, reflective object và class loader.
- Theo dõi class unload log hoặc JFR để xác nhận kết quả.

Các bước cần thực hiện theo thứ tự phụ thuộc của ứng dụng. Ví dụ, phải unregister callback trước khi đóng thư viện native mà callback đó sử dụng; phải dừng worker trước khi xóa trạng thái mà worker đang truy cập.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Gọi `URLClassLoader.close()` là unload class | Close giải phóng tài nguyên loader đã mở; không xóa class definition hoặc tham chiếu sống. |
| Gán biến loader thành `null` là đủ | Có thể còn tham chiếu qua thread, cache, instance, Class object, reflection hoặc native code. |
| Gọi `System.gc()` sẽ unload ngay | Đây chỉ là yêu cầu GC; JVM không bảo đảm thời điểm hoặc kết quả ngay lập tức. |
| Có chu trình tham chiếu thì loader không thể GC | Chu trình không reachable từ root vẫn có thể được thu gom. |
| Chỉ cần plugin instance không còn là đủ | Class object, thread, TCCL, callback hoặc JNI global reference vẫn có thể giữ loader. |
| Class unload phải làm RSS giảm ngay | Metaspace có thể được tái sử dụng mà chưa trả trang cho OS. |
| Có thể gọi API unload từng class | Java không cung cấp API chung để ứng dụng dỡ tùy ý một class đang thuộc loader còn sống. |
| ThreadLocal tự mất khi task kết thúc | Giá trị ThreadLocal có thể còn trên thread pool thread sống lâu nếu không remove. |

## Ghi nhớ

Điều kiện nền tảng để class unloading có thể xảy ra là defining class loader không còn reachable từ GC roots qua tham chiếu mạnh. Các instance, đối tượng Class, thread, TCCL, ThreadLocal, callback, registry, reflection handle và JNI global reference đều có thể tạo đường giữ loader sống. Chu trình tham chiếu nội bộ không tự ngăn GC nếu không có root bên ngoài.

`URLClassLoader.close()` chỉ đóng tài nguyên loader đã mở; `System.gc()` không bảo đảm unload ngay. Muốn plugin có thể được thu hồi, hãy dừng thread, gỡ đăng ký và cache, xóa tham chiếu native, đóng resource và bỏ mọi tham chiếu mạnh. Sau đó xác minh bằng class unload log, JFR, thống kê class loader và heap dump với Path to GC Roots. Theo dõi Metaspace cùng xu hướng qua nhiều lần redeploy, vì class metadata được thu hồi không đồng nghĩa RSS phải giảm tức thì.
