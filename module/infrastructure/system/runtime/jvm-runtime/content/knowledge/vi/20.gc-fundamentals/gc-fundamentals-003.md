# Strong, Soft, Weak, Phantom Reference và ReferenceQueue

Garbage Collector (GC) không chỉ quan tâm object nào còn được dùng trực tiếp bởi mã ứng dụng. JVM còn cung cấp một mô hình reachability để mô tả mức độ một object được giữ sống thông qua các loại tham chiếu. Bốn mức thường gặp là strong, soft, weak và phantom reachability. Mỗi mức có ý nghĩa khác nhau đối với thời điểm GC được phép thu hồi object và cách ứng dụng nhận thông báo về việc tham chiếu đã được xử lý.

Strong reference là cách tham chiếu thông thường trong Java. SoftReference có thể giữ object sống lâu hơn khi bộ nhớ còn đủ, nhưng GC được quyền xóa nó khi cần bộ nhớ. WeakReference không giữ object sống khi object chỉ còn weakly reachable. PhantomReference dùng để nhận thông báo ở giai đoạn object đã trở nên phantom reachable, thường phục vụ cleanup tài nguyên native hoặc off-heap. ReferenceQueue cho phép ứng dụng nhận các reference object đã được GC xử lý hoặc được enqueue tường minh.

Các cơ chế này hữu ích trong cache, registry, theo dõi vòng đời object và giải phóng tài nguyên ngoài heap. Tuy nhiên, chúng không thay thế quản lý vòng đời tường minh. Đặc biệt, không nên dùng SoftReference như một cache có giới hạn chính xác hoặc dựa vào thời điểm GC để đóng file, socket hay connection.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt strong, soft, weak và phantom reachability.
- Giải thích thời điểm GC có thể clear từng loại reference.
- Dùng SoftReference, WeakReference và PhantomReference đúng mục đích.
- Đăng ký reference với ReferenceQueue và xử lý queue bằng poll/remove.
- Hiểu khác biệt giữa clear(), enqueue() và việc GC tự xử lý reference.
- Nhận diện các lỗi phổ biến với WeakHashMap, cache và reference wrapper.
- Giải thích vai trò của Cleaner và Reference.reachabilityFence.
- Điều tra reference processing bằng heap dump, GC log và công cụ runtime.

## 1. Reachability và GC roots

GC cần xác định object nào còn có thể được chương trình sử dụng. Một object được xem là reachable nếu có đường tham chiếu từ một GC root theo các quy tắc reachability của JVM.

Các nguồn thường đóng vai trò GC root gồm:

- Tham chiếu từ stack frame đang hoạt động của thread.
- Tham chiếu static đang được giữ bởi lớp còn sống.
- JNI global reference hoặc các handle nội bộ mà VM đang giữ.
- Một số tham chiếu nội bộ của JVM và runtime.

Danh sách và cách biểu diễn GC root cụ thể phụ thuộc JVM. Điều quan trọng là GC bắt đầu từ tập root rồi xét các đường tham chiếu có thể giữ object sống.

Ví dụ:

~~~java
Customer customer = new Customer();
customer.setName("An");
~~~

Nếu biến customer trong một stack frame đang hoạt động vẫn giữ tham chiếu mạnh đến object, object đó strong reachable. Khi tham chiếu mạnh cuối cùng biến mất và không còn đường strong reachability khác, object có thể chuyển sang mức reachability yếu hơn tùy các reference object còn tồn tại.

### 1.1. Các mức reachability

Java định nghĩa các khái niệm reachability chính:

| Mức | Ý nghĩa khái quát |
|---|---|
| Strongly reachable | Có thể đi tới object qua các đường tham chiếu thông thường từ GC root mà không đi qua Reference đặc biệt |
| Softly reachable | Không strongly reachable nhưng có thể đi tới qua một hoặc nhiều SoftReference |
| Weakly reachable | Không strongly hoặc softly reachable nhưng có thể đi tới qua một hoặc nhiều WeakReference |
| Phantom reachable | Không strongly, softly hoặc weakly reachable; object đã qua finalization nếu có và vẫn còn được theo dõi bởi PhantomReference |
| Unreachable | Không còn đường reachability được GC xem là giữ object sống |

Mức reachability không phải thuộc tính cố định của object. Nó có thể thay đổi khi chương trình tạo hoặc bỏ tham chiếu, khi GC xử lý reference và khi object được giữ lại bởi một đường tham chiếu mới.

### 1.2. Strong reference là mặc định

Mọi phép gán tham chiếu thông thường đều tạo strong reference:

~~~java
Customer first = new Customer();
Customer second = first;
~~~

first và second đều giữ object bằng tham chiếu mạnh. Bỏ một biến không làm object đủ điều kiện thu hồi nếu biến còn lại hoặc một đường strong reference khác vẫn tồn tại.

Strong reference không phải một lớp con của java.lang.ref.Reference. Đây là cách tham chiếu bình thường trong biến local, field, phần tử mảng và trường static.

## 2. SoftReference — tham chiếu mềm

SoftReference là tham chiếu đặc biệt cho phép GC giữ object lâu hơn khi bộ nhớ chưa chịu áp lực. Khi VM cần bộ nhớ, GC có thể xóa soft reference để object được thu hồi nếu không còn đường strong reachability.

SoftReference thường được nhắc đến trong bối cảnh cache có thể tái tạo dữ liệu. Tuy nhiên, quyết định xóa soft reference phụ thuộc chính sách của VM và áp lực bộ nhớ; ứng dụng không thể yêu cầu một thời điểm xóa chính xác.

### 2.1. Tạo và đọc SoftReference

~~~java
import java.lang.ref.SoftReference;

byte[] imageData = loadImageBytes();
SoftReference<byte[]> cachedImage =
        new SoftReference<>(imageData);

imageData = null;

byte[] data = cachedImage.get();
if (data == null) {
    data = loadImageBytes();
}
~~~

get() trả về referent nếu reference chưa bị clear; nếu đã bị clear thì trả về null. Vì object có thể bị GC xóa soft reference giữa hai lần sử dụng, mã ứng dụng phải luôn xử lý trường hợp get() trả về null.

### 2.2. Khi nào GC xóa soft reference?

GC có quyền clear soft reference đến object softly reachable khi cần bộ nhớ. Đặc tả yêu cầu VM phải clear các soft reference đến các object softly reachable trước khi ném OutOfMemoryError do thiếu bộ nhớ heap. Tuy nhiên:

- Không có thời gian sống tối thiểu cố định được ứng dụng kiểm soát.
- Không có cam kết object sẽ được giữ đến một mốc thời gian cụ thể.
- Hai JVM hoặc hai lần chạy có thể xóa soft reference ở thời điểm khác nhau.
- Việc clear và enqueue reference không nhất thiết xảy ra ngay tại thời điểm mã ứng dụng quan sát áp lực bộ nhớ.

Một số JVM có chính sách dựa trên tuổi hoặc lần truy cập gần đây để quyết định soft reference nào nên được giữ. Đó là chi tiết triển khai, không phải hợp đồng portable mà ứng dụng nên phụ thuộc.

### 2.3. SoftReference có phù hợp làm cache không?

SoftReference có thể hữu ích khi object là dữ liệu có thể dựng lại và ứng dụng chấp nhận việc dữ liệu biến mất bất kỳ lúc nào. Nhưng nó không phải cơ chế cache có giới hạn chính xác:

- Không kiểm soát được số entry còn lại.
- Không kiểm soát được dung lượng tối đa của cache.
- GC có thể xóa nhiều entry cùng lúc khi áp lực bộ nhớ tăng.
- Cache hit rate có thể dao động mạnh theo collector và workload.
- Việc giữ object đến sát OOME có thể khiến ứng dụng chịu GC pressure lớn trước khi dữ liệu bị xóa.

Với cache production, thường nên dùng cache có eviction policy và giới hạn dung lượng rõ ràng, chẳng hạn giới hạn theo số entry hoặc weight, có TTL/TTI nếu cần. SoftReference không thay thế được chính sách đó.

### 2.4. ReferenceQueue với SoftReference

SoftReference có thể đăng ký với ReferenceQueue để nhận thông báo khi reference bị clear và được enqueue:

~~~java
ReferenceQueue<byte[]> queue = new ReferenceQueue<>();
SoftReference<byte[]> reference =
        new SoftReference<>(loadImageBytes(), queue);
~~~

Khi queue nhận reference, ứng dụng có thể xóa metadata tương ứng khỏi cache. Queue chỉ nhận Reference object; nó không trả lại object đã bị thu hồi.

## 3. WeakReference — tham chiếu yếu

WeakReference không giữ object sống nếu object chỉ còn weakly reachable. Khi GC xác định object weakly reachable, các weak reference liên quan sẽ được clear theo quy tắc của Java, cho phép object tiếp tục đi đến finalization hoặc thu hồi nếu không còn đường giữ sống khác.

WeakReference phù hợp với metadata hoặc registry mà ứng dụng muốn tự động bỏ entry khi object không còn được phần khác sử dụng. Nó không phù hợp để giữ dữ liệu mà ứng dụng cần chắc chắn còn tồn tại.

### 3.1. Tạo và đọc WeakReference

~~~java
import java.lang.ref.WeakReference;

Session session = new Session();
WeakReference<Session> weakSession =
        new WeakReference<>(session);

Session current = weakSession.get();
if (current != null) {
    current.refresh();
}
~~~

get() trả về object nếu reference chưa bị clear. Nếu GC đã clear reference hoặc ứng dụng gọi clear() tường minh, get() trả về null.

Nếu get() trả về một object khác null, hãy giữ kết quả đó trong biến local strong reference trong suốt khoảng thời gian cần dùng. Đừng gọi get() nhiều lần rồi giả định tất cả các lần đều trả về cùng một object:

~~~java
Session current = weakSession.get();
if (current != null) {
    current.refresh();
    current.save();
}
~~~

Đoạn mã trên tạo một strong reference local trong current, giúp object không biến mất giữa hai thao tác refresh() và save().

### 3.2. WeakReference và WeakHashMap

WeakHashMap là một Map có key được giữ bằng weak reference. Khi key không còn strong reachable ở nơi khác, entry tương ứng có thể tự biến mất trong quá trình xử lý reference.

~~~java
Map<Class<?>, Metadata> metadataByClass =
        new WeakHashMap<>();

metadataByClass.put(pluginClass, metadata);
~~~

Mẫu này có thể hữu ích khi lưu metadata theo Class để không giữ class loader hoặc lớp plugin sống mãi chỉ vì map.

Nhưng cần chú ý: value của WeakHashMap được giữ bằng strong reference. Nếu value trực tiếp hoặc gián tiếp giữ key, key vẫn reachable và entry có thể không biến mất:

~~~java
Map<Object, Object> map = new WeakHashMap<>();
Object key = new Object();
map.put(key, new ValueThatReferences(key));
key = null;
~~~

Trong ví dụ, value giữ tham chiếu mạnh đến key. Đường tham chiếu map -> value -> key khiến key tiếp tục sống, nên weak key không giúp giải phóng entry như mong đợi.

### 3.3. Không dùng WeakReference cho dữ liệu quan trọng

Nếu một object chỉ được giữ bằng WeakReference, GC có thể xóa nó ngay khi xác định nó weakly reachable. Không có cam kết object sẽ tồn tại đến cuối request hoặc đến lần gọi get() tiếp theo.

Không nên dùng WeakReference để:

- Giữ session nghiệp vụ cần tồn tại.
- Lưu dữ liệu cache mà mất đi gây lỗi logic.
- Thay thế quản lý vòng đời object hoặc dependency injection.
- Đồng bộ hóa việc tạo object singleton.

Nếu cần cache, hãy dùng cache có giới hạn rõ ràng. Nếu cần quản lý vòng đời, hãy dùng strong reference và API đóng/hủy tường minh.

## 4. PhantomReference — tham chiếu ảo

PhantomReference là loại reference yếu nhất trong các reference class chuẩn. Khi referent trở thành phantom reachable, GC có thể enqueue PhantomReference vào ReferenceQueue đã đăng ký.

Khác với WeakReference và SoftReference, gọi get() trên PhantomReference luôn trả về null. Ứng dụng không thể lấy lại referent qua phantom reference. Mục đích của nó là nhận thông báo về trạng thái reachability để thực hiện cleanup bên ngoài heap hoặc cập nhật tài nguyên liên quan.

### 4.1. Khi nào object trở thành phantom reachable?

Một object trở thành phantom reachable khi nó không còn strongly, softly hoặc weakly reachable và đã hoàn tất finalization nếu có. Object vẫn chưa được thu hồi vật lý ngay tại thời điểm này; phantom reference cho phép runtime báo rằng object đã đến giai đoạn phù hợp để xử lý cleanup.

Không nên dựa vào finalizer để xây dựng cleanup mới. Finalization đã bị deprecated for removal và có nhiều vấn đề về độ trễ, tính không xác định và an toàn. PhantomReference hoặc Cleaner là những cơ chế thay thế cho một số nhu cầu cleanup, còn close() tường minh vẫn là lựa chọn chính cho tài nguyên có vòng đời rõ ràng.

### 4.2. get() luôn trả về null

~~~java
ReferenceQueue<NativeResource> queue =
        new ReferenceQueue<>();

NativeResource resource = new NativeResource();
PhantomReference<NativeResource> phantom =
        new PhantomReference<>(resource, queue);

System.out.println(phantom.get()); // luôn là null
~~~

Không dùng get() để kiểm tra object đã được thu hồi hay chưa. Queue là kênh thông báo chính của PhantomReference.

### 4.3. Dùng PhantomReference cho cleanup native resource

Một số object Java chỉ là wrapper cho tài nguyên nằm ngoài heap, ví dụ native handle, vùng nhớ off-heap hoặc tài nguyên hệ điều hành. Khi wrapper không còn reachable, ứng dụng có thể cần giải phóng tài nguyên native.

Mô hình đơn giản:

1. Tạo wrapper Java và native handle.
2. Tạo một PhantomReference trỏ đến wrapper và đăng ký vào ReferenceQueue.
3. Giữ PhantomReference trong một tập strong reference để wrapper reference không bị mất trước khi được xử lý.
4. Một cleanup thread chờ ReferenceQueue.
5. Khi phantom reference được enqueue, cleanup thread lấy metadata độc lập với referent để giải phóng native handle.
6. Xóa phantom reference khỏi tập theo dõi.

Ví dụ khung minh họa:

~~~java
import java.lang.ref.PhantomReference;
import java.lang.ref.ReferenceQueue;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

final class NativeResourceRef
        extends PhantomReference<NativeResource> {
    private final long nativeHandle;

    NativeResourceRef(
            NativeResource referent,
            ReferenceQueue<? super NativeResource> queue,
            long nativeHandle) {
        super(referent, queue);
        this.nativeHandle = nativeHandle;
    }

    long nativeHandle() {
        return nativeHandle;
    }
}

final class NativeResourceTracker {
    private final ReferenceQueue<NativeResource> queue =
            new ReferenceQueue<>();
    private final Set<NativeResourceRef> references =
            ConcurrentHashMap.newKeySet();

    void track(NativeResource resource, long handle) {
        NativeResourceRef reference =
                new NativeResourceRef(resource, queue, handle);
        references.add(reference);
    }

    void processOne() throws InterruptedException {
        NativeResourceRef reference =
                (NativeResourceRef) queue.remove();
        try {
            releaseNativeHandle(reference.nativeHandle());
        } finally {
            references.remove(reference);
            reference.clear();
        }
    }

    private void releaseNativeHandle(long handle) {
        // Gọi API native để giải phóng handle.
    }
}
~~~

Đây là khung minh họa, chưa phải một lớp quản lý tài nguyên production hoàn chỉnh. Triển khai thực tế cần xử lý cleanup idempotent, lỗi khi giải phóng, shutdown của cleanup thread, race với close() tường minh và bảo đảm mỗi handle chỉ được giải phóng một lần.

### 4.4. Vì sao phải giữ PhantomReference object?

PhantomReference object là thứ được enqueue vào queue. Ứng dụng cần giữ một strong reference đến chính reference object để có thể tra cứu metadata và xử lý nó khi queue nhận được thông báo.

Trong ví dụ, tập references giữ các NativeResourceRef sống. Nếu không giữ reference object ở đâu, ứng dụng có thể mất khả năng xử lý thông báo theo thiết kế của mình.

Metadata cleanup như native handle phải được lưu trong reference object hoặc một cấu trúc độc lập. Không thể gọi phantom.get() để lấy wrapper, vì phương thức đó luôn trả về null.

## 5. ReferenceQueue — nhận thông báo reference đã được xử lý

ReferenceQueue là hàng đợi mà GC có thể enqueue các Reference object sau khi đã clear referent theo quy tắc của loại reference. Ứng dụng cũng có thể gọi enqueue() tường minh để đưa một reference vào queue.

ReferenceQueue không giữ referent sống. Nó chứa Reference object, không chứa object mà reference từng trỏ tới.

### 5.1. Đăng ký ReferenceQueue

Reference object chỉ được đăng ký vào queue nếu truyền queue khi tạo:

~~~java
ReferenceQueue<Session> queue =
        new ReferenceQueue<>();

WeakReference<Session> reference =
        new WeakReference<>(session, queue);
~~~

Nếu không truyền queue, ứng dụng vẫn có thể gọi get() và clear(), nhưng không nhận được thông báo qua queue đó.

### 5.2. poll() và remove()

ReferenceQueue có các thao tác lấy phần tử:

| API | Hành vi |
|---|---|
| poll() | Trả về reference đầu hàng đợi nếu có; nếu rỗng trả về null ngay |
| remove() | Chờ vô thời hạn đến khi có reference được enqueue |
| remove(timeout) | Chờ tối đa timeout mili giây; timeout bằng 0 có nghĩa chờ vô thời hạn |

Ví dụ polling:

~~~java
Reference<? extends Session> reference;
while ((reference = queue.poll()) != null) {
    removeMetadataFor(reference);
}
~~~

Ví dụ worker chờ queue:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    Reference<? extends Session> reference = queue.remove();
    removeMetadataFor(reference);
}
~~~

remove() ném InterruptedException khi thread chờ bị interrupt. Cleanup worker cần có chính sách shutdown và xử lý interrupt phù hợp.

### 5.3. Queue không bảo đảm thời điểm enqueue

GC có thể clear reference trước rồi enqueue vào queue theo quy trình xử lý reference. Nhưng thời điểm xử lý phụ thuộc collector và hoạt động runtime. Ứng dụng không được giả định:

- Reference sẽ được enqueue ngay sau khi strong reference cuối cùng biến mất.
- Tất cả reference sẽ được xử lý trong cùng một GC cycle.
- ReferenceQueue phản ánh chính xác thời điểm object được giải phóng vật lý.
- Gọi System.gc() sẽ khiến queue nhận phần tử ngay lập tức.

Queue là cơ chế thông báo bất đồng bộ, không phải đồng hồ vòng đời object.

### 5.4. ReferenceQueue không tự có cleanup thread

Tạo ReferenceQueue không tự khởi chạy worker để xử lý phần tử. Ứng dụng cần chủ động poll hoặc remove, hoặc dùng một abstraction như Cleaner đã quản lý việc xử lý.

Nếu queue không được xử lý:

- Reference object đã enqueue có thể tiếp tục nằm trong queue.
- Metadata gắn với reference object có thể bị giữ lâu hơn dự kiến.
- Native resource cleanup dựa trên queue có thể bị trì hoãn.

Vì vậy, nếu dùng queue cho cleanup, hãy quản lý vòng đời worker và dung lượng metadata đi kèm.

## 6. clear(), enqueue() và xử lý tự động của GC

Các phương thức này có vai trò khác nhau:

| Thao tác | Tác dụng |
|---|---|
| get() | Đọc referent nếu reference chưa bị clear |
| clear() | Xóa referent khỏi Reference object; không tự enqueue |
| enqueue() | Đưa Reference object vào queue đã đăng ký nếu có thể; trả về boolean |
| GC reference processing | GC có thể clear referent và enqueue Reference object theo loại reference và trạng thái reachability |

Ví dụ:

~~~java
ReferenceQueue<Object> queue = new ReferenceQueue<>();
Object value = new Object();
WeakReference<Object> reference =
        new WeakReference<>(value, queue);

reference.clear();
// get() từ đây trả về null.
// clear() không tự enqueue reference.

boolean added = reference.enqueue();
// enqueue() tường minh; kết quả phụ thuộc reference đã được enqueue chưa.
~~~

enqueue() là thao tác tường minh của chương trình. Khi GC xử lý reference, VM có thể enqueue nó theo quy tắc tương ứng. Một Reference object không được enqueue lặp vô hạn; nếu đã được enqueue hoặc không còn trạng thái phù hợp, enqueue() trả về false.

Không dùng clear() như cách giải phóng tài nguyên native. clear() chỉ xóa referent khỏi reference object; nó không đóng file, giải phóng native handle hay gọi cleanup action.

## 7. Thứ tự xử lý Soft, Weak và Phantom Reference

GC phải xử lý các loại reachability theo quy tắc Java. Có thể hình dung thứ tự khái quát như sau:

1. Object còn strongly reachable được giữ sống theo đường tham chiếu mạnh.
2. Object chỉ softly reachable có thể được giữ lại hoặc soft reference bị clear theo quyết định của VM.
3. Khi object không còn strongly/softly reachable và chỉ còn weakly reachable, các weak reference liên quan được clear theo quy tắc weak reachability.
4. Object có thể trải qua finalization nếu cơ chế finalization còn áp dụng và object có finalizer chưa chạy.
5. Sau khi object không còn strong, soft hoặc weak reachability và đã qua finalization nếu có, nó có thể trở thành phantom reachable.
6. Phantom reference có thể được enqueue để ứng dụng thực hiện cleanup hoặc xử lý metadata.
7. Khi không còn reference cần theo dõi và không còn đường giữ sống, bộ nhớ object có thể được thu hồi.

Đây là mô hình khái niệm. Việc clear, enqueue, finalization và thu hồi vật lý không nhất thiết xảy ra ngay trong cùng một thời điểm hoặc một GC cycle.

### 7.1. Vì sao SoftReference được xử lý khác WeakReference?

SoftReference được thiết kế để cho VM quyền giữ object khi bộ nhớ còn đủ, còn WeakReference cho phép object bị thu hồi ngay khi chỉ còn weak reachability. Vì vậy:

- SoftReference thường phù hợp với dữ liệu có thể tái tạo nhưng có thể hữu ích nếu bộ nhớ còn dư.
- WeakReference phù hợp với quan hệ phụ trợ không nên giữ object sống.
- PhantomReference không cho phép lấy referent; nó phục vụ thông báo sau giai đoạn reachability cuối.

Không nên thay SoftReference bằng WeakReference hoặc ngược lại chỉ để “GC chạy nhanh hơn”. Chọn loại reference theo semantics mà ứng dụng cần.

## 8. Cleaner và quản lý tài nguyên

Cleaner là API chuẩn để đăng ký cleanup action chạy khi object trở nên phantom reachable. Cleaner dùng cơ chế phantom reference nội bộ và một thread xử lý cleanup.

Ví dụ:

~~~java
import java.lang.ref.Cleaner;

public final class NativeBuffer implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    private static final class State implements Runnable {
        private long address;

        State(long address) {
            this.address = address;
        }

        @Override
        public synchronized void run() {
            if (address != 0) {
                long value = address;
                address = 0;
                freeNativeMemory(value);
            }
        }
    }

    private final State state;
    private final Cleaner.Cleanable cleanable;

    public NativeBuffer(long address) {
        this.state = new State(address);
        this.cleanable = CLEANER.register(this, state);
    }

    @Override
    public void close() {
        cleanable.clean();
    }

    private static void freeNativeMemory(long address) {
        // Gọi native API để giải phóng vùng nhớ.
    }
}
~~~

State không giữ tham chiếu ngược đến NativeBuffer. Nếu cleanup action hoặc State giữ strong reference đến chính referent, object sẽ không bao giờ trở thành phantom reachable và cleanup không chạy.

close() gọi clean() để thực hiện cleanup sớm và tường minh. Nếu người dùng quên close(), Cleaner có thể chạy cleanup khi object trở nên phantom reachable, nhưng thời điểm đó không xác định.

### 8.1. Ưu tiên close() tường minh

Cleaner là cơ chế dự phòng, không phải cách quản lý tài nguyên chính. Với file, socket, stream, database connection hoặc lock, hãy dùng try-with-resources hoặc API close() tương ứng:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    process(input);
}
~~~

Không nên đợi GC để đóng tài nguyên cần được giải phóng đúng hạn. GC chỉ quản lý bộ nhớ heap; nó không bảo đảm thời điểm cleanup của tài nguyên ngoài heap.

### 8.2. Cleanup action phải độc lập với referent

Cleanup action của Cleaner không được giữ tham chiếu mạnh đến object đăng ký. Nếu action là inner class không static và giữ implicit reference đến outer instance, nó có thể vô tình giữ chính referent sống.

Dùng static nested class hoặc một state object độc lập chứa đúng dữ liệu cần giải phóng. Cleanup nên idempotent để close() tường minh và cleanup tự động không giải phóng cùng handle hai lần.

## 9. Reference.reachabilityFence

Một object có thể trở nên unreachable sớm hơn lập trình viên dự đoán nếu JIT xác định lần sử dụng cuối cùng của tham chiếu đã xảy ra. Điều này quan trọng khi object quản lý tài nguyên native và có Cleaner hoặc PhantomReference.

Reference.reachabilityFence(obj) bảo đảm obj được xem là strongly reachable ít nhất đến điểm gọi fence. Nó không khóa object và không thay thế đồng bộ hóa; nó chỉ kéo dài thời điểm kết thúc strong reachability theo ngữ nghĩa cần thiết.

Ví dụ khái niệm:

~~~java
public void useNativeResource() {
    nativeOperation(handle);
    Reference.reachabilityFence(this);
}
~~~

Nếu nativeOperation cần tài nguyên gắn với this, reachabilityFence(this) giúp ngăn cleanup tự động chạy trước khi nativeOperation hoàn tất, kể cả khi JIT nhận thấy không còn lần đọc field nào khác của this.

### 9.1. Khi nào cần reachabilityFence?

Fence thường cần trong các wrapper quản lý tài nguyên native khi:

- Cleaner hoặc PhantomReference được dùng làm fallback cleanup.
- Một native operation phụ thuộc vào tài nguyên gắn với object Java.
- JIT có thể xem object không còn được sử dụng trước khi thao tác native kết thúc.

Không cần gọi reachabilityFence cho mọi object hoặc mọi phương thức. Chỉ dùng khi có vấn đề reachability sớm ảnh hưởng đến tính đúng đắn của cleanup.

## 10. Các lỗi thiết kế thường gặp

### 10.1. SoftReference cache không có giới hạn

Ứng dụng lưu hàng triệu SoftReference và kỳ vọng GC tự cân bằng dung lượng cache. Khi heap chịu áp lực, GC có thể clear rất nhiều reference cùng lúc, làm cache miss tăng mạnh và tạo một đợt tái tạo dữ liệu lớn.

Giải pháp: dùng cache có giới hạn dung lượng, eviction policy và metrics hit/miss rõ ràng. Chỉ dùng SoftReference nếu semantics của dữ liệu thực sự phù hợp với việc bị xóa tùy ý.

### 10.2. WeakHashMap value giữ key

Value có thể tham chiếu ngược đến key và vô hiệu hóa mục đích weak key. Khi thiết kế map, hãy kiểm tra toàn bộ đường tham chiếu, không chỉ kiểu của key.

### 10.3. Không giữ Reference object

Ứng dụng tạo WeakReference hoặc PhantomReference nhưng không giữ chính Reference object ở đâu. Khi cần xử lý ReferenceQueue, hãy giữ wrapper/reference object trong một cấu trúc theo dõi cho đến khi được xử lý.

### 10.4. Cleanup thread không chạy hoặc bị dừng

ReferenceQueue có phần tử nhưng không có consumer. Metadata hoặc native resource không được dọn đúng lúc. Hãy kiểm tra lifecycle của worker, interrupt, shutdown và lỗi trong cleanup action.

### 10.5. Cleanup action giữ referent

Cleaner action hoặc metadata gắn với PhantomReference giữ strong reference đến object cần được thu hồi. Object không bao giờ trở thành phantom reachable. Hãy tách state cleanup khỏi referent.

### 10.6. Dựa vào System.gc()

System.gc() chỉ là yêu cầu JVM xem xét chạy GC; nó không bảo đảm collector chạy ngay, xử lý mọi reference hay enqueue mọi phần tử. Không dùng nó làm cơ chế đồng bộ hóa hoặc test deterministic cho ReferenceQueue.

## 11. Quan sát và kiểm thử ReferenceQueue

Reference processing có tính bất đồng bộ, nên kiểm thử cần tránh giả định thời điểm GC. Một số nguyên tắc:

- Không dùng System.gc() như bằng chứng rằng object phải được thu hồi.
- Kiểm tra logic xử lý queue bằng enqueue() tường minh cho các unit test của consumer.
- Kiểm thử cleanup action idempotent và xử lý lỗi riêng khỏi thời điểm GC.
- Dùng integration test với timeout và điều kiện eventual, không yêu cầu enqueue đúng một khoảng thời gian ngắn.
- Giữ reference object trong cấu trúc theo dõi và kiểm tra nó được loại bỏ sau khi xử lý.

Ví dụ kiểm thử consumer bằng enqueue tường minh:

~~~java
ReferenceQueue<Object> queue = new ReferenceQueue<>();
Object referent = new Object();
WeakReference<Object> reference =
        new WeakReference<>(referent, queue);

boolean enqueued = reference.enqueue();
Reference<?> received = queue.poll();

if (enqueued && received == reference) {
    System.out.println("consumer nhận đúng reference");
}
~~~

Đoạn mã này kiểm thử đường đi queue của ứng dụng, không kiểm thử GC có tự động phát hiện object weakly reachable hay không.

## 12. Chẩn đoán reference processing trong JVM

Khi nghi ngờ reference object giữ bộ nhớ hoặc cleanup bị chậm, cần kết hợp nhiều nguồn bằng chứng.

### 12.1. Heap dump

Heap dump có thể giúp tìm:

- Số lượng SoftReference, WeakReference và PhantomReference.
- Reference object nào còn sống và ai giữ chính reference object đó.
- Đường tham chiếu từ GC roots đến referent.
- Metadata hoặc cleanup state bị giữ lại ngoài dự kiến.
- Collection hoặc registry có value giữ ngược weak key.

Trong Eclipse Memory Analyzer, dùng histogram, dominator tree và Paths to GC Roots để xác định object nào giữ reference wrapper hoặc referent sống.

### 12.2. GC log

GC log của HotSpot có thể cung cấp thông tin về thời gian và công việc xử lý reference, tùy collector và phiên bản JDK. Trên JDK hiện đại, unified logging cho GC thường được bật bằng:

~~~bash
java -Xlog:gc*,ref=debug -jar application.jar
~~~

Tag và mức log có thể khác giữa các phiên bản. Kiểm tra tag được hỗ trợ trên runtime đang dùng nếu tùy chọn không hợp lệ. Log chi tiết có thể tạo nhiều dữ liệu và ảnh hưởng overhead, nên chỉ bật mức cần thiết trong khoảng điều tra.

### 12.3. JFR

JFR có thể giúp đặt hoạt động GC, allocation và thread vào cùng một timeline. Tùy phiên bản và cấu hình, các sự kiện GC/reference processing có thể cung cấp thông tin bổ sung. Không giả định mọi loại reference đều có một event riêng hoặc mọi recording profile đều bật các event chi tiết.

Nếu cleanup thread dùng quá nhiều CPU hoặc queue bị tồn đọng, hãy quan sát cả thread activity, allocation và GC events để xác định consumer chậm hay reference processing bị trì hoãn.

## 13. Chọn đúng loại reference

| Nhu cầu | Lựa chọn thường phù hợp | Lưu ý |
|---|---|---|
| Ứng dụng cần object chắc chắn còn sống khi đang sử dụng | Strong reference | Mặc định của Java |
| Dữ liệu cache có thể mất bất kỳ lúc nào và có thể tái tạo | SoftReference trong trường hợp hẹp | Không thay thế cache có giới hạn |
| Metadata phụ trợ không được giữ object chính sống | WeakReference hoặc WeakHashMap | Kiểm tra value có giữ key ngược hay không |
| Nhận thông báo object đã đến phantom reachability để cleanup ngoài heap | PhantomReference + ReferenceQueue | Không thể lấy referent qua get() |
| Cleanup fallback cho wrapper tài nguyên | Cleaner | close() tường minh vẫn là chính |
| Đảm bảo object còn reachable đến cuối thao tác native | Reference.reachabilityFence | Chỉ dùng khi có nhu cầu reachability cụ thể |

Hãy bắt đầu từ semantics cần đạt được thay vì chọn loại reference theo kỳ vọng GC sẽ chạy nhanh hay chậm.

## 14. Quy trình thiết kế và điều tra

Khi xây cache, registry hoặc cleanup cho tài nguyên native, hãy đi theo các bước:

1. **Xác định quyền sở hữu:** object cần được giữ sống bởi ai và đến thời điểm nào?
2. **Xác định mục tiêu:** cần cache có eviction, metadata không giữ key, hay cleanup sau khi wrapper không còn dùng?
3. **Chọn reference:** strong, soft, weak hoặc phantom theo reachability semantics.
4. **Quyết định có dùng queue:** nếu cần dọn metadata hoặc native handle sau khi reference được xử lý, đăng ký ReferenceQueue.
5. **Giữ Reference object:** lưu reference wrapper trong một tập hoặc map có vòng đời rõ ràng.
6. **Thiết kế consumer:** chọn poll hoặc remove, xử lý interrupt, shutdown và lỗi cleanup.
7. **Đảm bảo idempotency:** close tường minh và cleanup tự động không giải phóng cùng tài nguyên hai lần.
8. **Kiểm tra đường tham chiếu:** bảo đảm value hoặc cleanup action không vô tình giữ referent sống.
9. **Đo và quan sát:** dùng heap dump, GC log, JFR và metrics queue để tìm backlog hoặc retention.
10. **Kiểm thử đúng semantics:** kiểm thử consumer bằng enqueue tường minh; không phụ thuộc System.gc() để xác định thời điểm thu hồi.

## 15. Những nhầm lẫn thường gặp

1. **“SoftReference chắc chắn giữ object đến khi heap gần đầy.”** Không có thời điểm chính xác như vậy; quyết định thuộc VM.
2. **“SoftReference là cache tự quản lý dung lượng.”** Không đúng. Nó không cung cấp giới hạn size, weight hay eviction policy xác định.
3. **“WeakReference giữ object sống thêm một thời gian.”** Không có bảo đảm. Khi chỉ còn weak reachability, GC có thể clear reference.
4. **“WeakHashMap luôn tự xóa key ngay khi biến local bị null.”** Không đúng. GC và reference processing là bất đồng bộ; value còn có thể giữ key qua đường tham chiếu ngược.
5. **“PhantomReference.get() trả object sau finalization.”** Không đúng. get() luôn trả về null.
6. **“ReferenceQueue chứa object đã bị thu hồi.”** Không đúng. Queue chứa Reference object, không phải referent.
7. **“clear() tự đưa reference vào queue.”** Không đúng. clear() chỉ xóa referent; enqueue() là thao tác riêng.
8. **“ReferenceQueue tự chạy cleanup.”** Không đúng. Ứng dụng cần consumer hoặc dùng abstraction như Cleaner.
9. **“Gọi System.gc() bảo đảm queue nhận reference.”** Không đúng. Đây chỉ là gợi ý cho VM và không bảo đảm thời điểm xử lý.
10. **“Cleaner thay thế close().”** Không đúng. Cleaner là fallback bất đồng bộ; tài nguyên cần giải phóng đúng hạn phải được đóng tường minh.
11. **“PhantomReference không cần giữ reference wrapper.”** Không đúng. Ứng dụng cần giữ wrapper để xử lý notification và metadata.
12. **“reachabilityFence khóa object.”** Không đúng. Nó chỉ bảo đảm object vẫn strongly reachable đến điểm fence.

## Kết luận

Strong, soft, weak và phantom reference biểu diễn các mức reachability khác nhau. Strong reference giữ object sống theo cách thông thường. SoftReference cho VM quyền giữ hoặc clear object softly reachable theo áp lực bộ nhớ. WeakReference không giữ object sống khi nó chỉ còn weakly reachable. PhantomReference không cho phép lấy referent mà cung cấp thông báo qua ReferenceQueue sau khi object đến phantom reachability.

ReferenceQueue giúp ứng dụng xử lý Reference object đã được clear hoặc enqueue, nhưng không tự chạy cleanup và không bảo đảm thời điểm thông báo. Khi quản lý tài nguyên ngoài heap, hãy ưu tiên close() tường minh, dùng Cleaner như fallback và tách cleanup state khỏi referent. Reference.reachabilityFence giúp tránh object trở nên unreachable quá sớm trong một số wrapper native. Kết hợp hiểu biết về reachability với heap dump, GC log, JFR và kiểm thử queue sẽ giúp xây dựng cache, registry và cleanup an toàn hơn.
