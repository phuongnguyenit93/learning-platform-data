# Cleaner, reference queue và giới hạn của cơ chế dọn dẹp dự phòng

## 1. Vấn đề mà Cleaner giải quyết

Java có garbage collector (GC) để thu hồi heap object không còn được tham chiếu mạnh. Tuy nhiên, nhiều đối tượng Java chỉ là wrapper cho tài nguyên nằm ngoài heap: địa chỉ bộ nhớ native, handle của thư viện hệ thống, vùng nhớ trực tiếp hoặc một tài nguyên cần gọi API giải phóng riêng. Thu hồi wrapper không đồng nghĩa tài nguyên bên ngoài được giải phóng đúng lúc.

Ví dụ, một lớp Java quản lý vùng nhớ native có thể chỉ giữ một con trỏ dạng `long`. Khi wrapper không còn được sử dụng, GC có thể thu hồi object Java nhưng không tự biết phải gọi hàm native nào để giải phóng con trỏ đó. Nếu chương trình quên gọi `close()`, vùng nhớ native có thể tiếp tục tồn tại và làm bộ nhớ tiến trình tăng lên.

`Cleaner` và `ReferenceQueue` cung cấp cơ chế phát hiện một object đã trở nên không còn truy cập được theo reachability của JVM, rồi chạy hoặc báo hiệu một hành động dọn dẹp dự phòng. Chúng hữu ích khi muốn có một lớp bảo vệ cho trường hợp caller quên đóng tài nguyên. Chúng không cung cấp thời điểm thu hồi xác định và không thay thế việc quản lý vòng đời tường minh.

Với tài nguyên hữu hạn như file descriptor, socket, connection, lock hoặc bộ nhớ native lớn, ứng dụng vẫn cần đóng tài nguyên ngay khi kết thúc sử dụng. Hợp đồng chính nên là `AutoCloseable`/`Closeable` kết hợp `try-with-resources`; `Cleaner` chỉ là phương án dự phòng khi đường đóng tường minh bị bỏ sót.

## 2. Reachability và reference processing

GC không thu hồi object chỉ dựa trên việc ứng dụng còn muốn dùng object đó hay không. JVM xác định object có thể truy cập từ các GC root thông qua những loại tham chiếu và quan hệ reachability.

Các mức tham chiếu thường được nhắc đến:

- **Strong reference:** tham chiếu thông thường. Khi object còn được giữ bởi đường tham chiếu mạnh từ GC root, object chưa đủ điều kiện thu hồi.
- **Soft reference:** có thể được xử lý khi JVM cần bộ nhớ. Chính sách thu hồi phụ thuộc JVM và áp lực bộ nhớ, nên không phải cơ chế cache có giới hạn dung lượng đáng tin cậy.
- **Weak reference:** không giữ object sống trước GC. Thường được dùng trong các cấu trúc như weak map hoặc registry không muốn giữ chủ thể chỉ vì registry có tham chiếu.
- **Phantom reference:** dùng để nhận biết object đã đạt trạng thái phantom reachable và phối hợp cleanup sau đó. `PhantomReference.get()` luôn trả về `null`, vì vậy mã xử lý không thể lấy lại referent từ queue.

Reference processing là quá trình JVM phát hiện và xử lý các reference object theo trạng thái reachability. `ReferenceQueue` là hàng đợi để JVM đưa reference object vào khi điều kiện enqueue tương ứng xảy ra. Queue không tự thực hiện cleanup; ứng dụng phải có thành phần lấy reference ra và xử lý trạng thái liên quan.

Với `PhantomReference`, referent không thể được lấy lại để tiếp tục sử dụng. Reference object được đưa vào queue khi referent trở nên phantom reachable theo quy tắc của JVM. Điều này cho phép ứng dụng giữ một phần trạng thái độc lập bên cạnh reference object để thực hiện giải phóng tài nguyên mà không giữ chính referent sống.

### 2.1. ReferenceQueue không phải một bộ hẹn giờ

`ReferenceQueue` chỉ thông báo khi JVM xử lý reference và enqueue nó. Nó không biết deadline, không đảm bảo một khoảng thời gian tối đa từ lúc object mất reachability đến lúc cleanup chạy, và không đảm bảo cleanup hoàn tất trước khi tiến trình kết thúc.

Các phương thức thường dùng:

| Phương thức | Hành vi |
|---|---|
| `poll()` | Lấy reference đã enqueue nếu có; trả `null` nếu queue đang rỗng |
| `remove()` | Chờ đến khi có reference được enqueue rồi trả về |
| `remove(timeout)` | Chờ tối đa khoảng thời gian chỉ định; trả `null` nếu hết thời gian mà không có reference |

Nếu dùng `remove()` trong worker, cần có chính sách dừng worker khi ứng dụng shutdown. Có thể dùng interrupt hoặc một tín hiệu dừng riêng, nhưng phải xử lý `InterruptedException` đúng cách. Không để thread chờ queue vô hạn rồi giữ các tài nguyên khác sau khi ứng dụng đã dừng.

## 3. Dùng PhantomReference và ReferenceQueue thủ công

Một cách triển khai là tạo lớp con của `PhantomReference` để giữ dữ liệu cleanup độc lập với object được theo dõi. Ví dụ dưới đây minh họa ý tưởng quản lý một native handle:

```java
import java.lang.ref.PhantomReference;
import java.lang.ref.ReferenceQueue;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

final class NativeResourceRef extends PhantomReference<NativeResource> {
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

final class NativeResourceReaper {
    private final ReferenceQueue<NativeResource> queue = new ReferenceQueue<>();
    private final Set<NativeResourceRef> references =
            ConcurrentHashMap.newKeySet();

    void track(NativeResource resource, long handle) {
        NativeResourceRef ref = new NativeResourceRef(resource, queue, handle);
        references.add(ref); // Giữ reference object sống đến khi được xử lý.
    }

    void reapLoop() throws InterruptedException {
        while (!Thread.currentThread().isInterrupted()) {
            NativeResourceRef ref =
                    (NativeResourceRef) queue.remove();
            try {
                NativeApi.release(ref.nativeHandle());
            } catch (RuntimeException cleanupFailure) {
                reportCleanupFailure(ref.nativeHandle(), cleanupFailure);
            } finally {
                references.remove(ref);
                ref.clear();
            }
        }
    }
}
```

Trong ví dụ, `NativeResourceRef` giữ một `long` là handle cần giải phóng. Nó không giữ tham chiếu mạnh tới `NativeResource`. Tập `references` giữ các phantom reference object sống cho đến khi chúng được lấy khỏi queue; nếu không giữ reference object, chính reference object có thể bị GC trước khi ứng dụng xử lý nó.

Đoạn mã chỉ minh họa cấu trúc. Một triển khai production cần bổ sung đăng ký và hủy đăng ký an toàn khi caller đóng tường minh, cơ chế dừng reaper, xử lý lỗi cleanup có thể retry hoặc chuyển sang trạng thái cần can thiệp, và bảo đảm mỗi handle chỉ được giải phóng một lần. Nếu cleanup thất bại rồi reference bị loại khỏi tập theo cách trên, ứng dụng sẽ mất cơ hội thử lại; vì vậy phải có chính sách lưu lỗi hoặc đưa cleanup chưa hoàn tất vào hàng đợi retry riêng.

### 3.1. Không giữ referent trong reference object

Lỗi nghiêm trọng nhất khi tự viết phantom reference là lưu referent hoặc một đối tượng có đường tham chiếu mạnh quay lại referent. Ví dụ, nếu `NativeResourceRef` giữ `NativeResource owner`, hoặc giữ callback là lambda bắt `this`, thì reference object có thể giữ owner sống. Khi đó owner không trở nên phantom reachable và cleanup không bao giờ được kích hoạt.

Chỉ giữ dữ liệu tối thiểu cần cho cleanup, chẳng hạn:

- Native handle hoặc ID tài nguyên.
- Một trạng thái độc lập chứa quyền giải phóng.
- Thông tin chẩn đoán không tham chiếu ngược tới wrapper.

Không giữ stream, client, wrapper hoặc callback nếu những đối tượng đó lại giữ referent sống. Cần xem xét toàn bộ đồ thị tham chiếu, không chỉ kiểu field trực tiếp.

## 4. Cleaner API từ Java 9

`java.lang.ref.Cleaner` được giới thiệu trong Java 9 để cung cấp một cơ chế cleanup dự phòng dựa trên phantom reachability mà không buộc ứng dụng tự quản lý toàn bộ `ReferenceQueue` và worker xử lý reference.

Quy trình cơ bản:

1. Tạo hoặc dùng chung một `Cleaner`.
2. Đăng ký object cùng một `Runnable` cleanup bằng `cleaner.register(object, action)`.
3. Giữ `Cleanable` trả về để caller có thể kích hoạt cleanup tường minh.
4. Khi caller gọi `cleanable.clean()`, action được thực thi tối đa một lần và đăng ký được loại bỏ.
5. Nếu caller quên gọi `clean()`, Cleaner có thể thực thi action khi object trở nên phantom reachable và được xử lý bởi JVM.

Ví dụ một wrapper quản lý native handle:

```java
import java.lang.ref.Cleaner;
import java.util.concurrent.atomic.AtomicLong;

final class NativeBuffer implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    // State phải độc lập với NativeBuffer và không giữ tham chiếu tới owner.
    private static final class Releaser implements Runnable {
        private final AtomicLong handle;

        Releaser(long handle) {
            this.handle = new AtomicLong(handle);
        }

        long currentHandle() {
            return handle.get();
        }

        @Override
        public void run() {
            long value = handle.getAndSet(0L);
            if (value != 0L) {
                NativeApi.release(value);
            }
        }
    }

    private final Releaser releaser;
    private final Cleaner.Cleanable cleanable;

    NativeBuffer(long nativeHandle) {
        if (nativeHandle == 0L) {
            throw new IllegalArgumentException("Invalid native handle");
        }

        this.releaser = new Releaser(nativeHandle);
        this.cleanable = CLEANER.register(this, releaser);
    }

    @Override
    public void close() {
        // Cleanup tường minh ngay trên luồng gọi; cũng hủy đăng ký dự phòng.
        cleanable.clean();
    }
}
```

`Releaser` là lớp lồng `static`, chỉ giữ `AtomicLong` chứa handle. Nó không giữ `NativeBuffer`, không có field owner và không gọi method instance trên wrapper. `getAndSet(0L)` giúp hai đường gọi cleanup cạnh tranh không cùng giải phóng một handle: chỉ một lần lấy được giá trị khác 0.

Ví dụ giả định `NativeApi.release()` là thao tác giải phóng phù hợp và không ném lỗi. Trong mã thực tế, action cần xử lý lỗi theo hợp đồng của thư viện, ghi nhận kết quả và tránh làm chết luồng Cleaner. `AtomicLong` ngăn giải phóng lặp, nhưng không tự bảo vệ một thao tác native đang chạy đồng thời với `close()`; wrapper cần đồng bộ việc sử dụng handle với việc đóng, chẳng hạn bằng lock hoặc cơ chế reference count phù hợp.

### 4.1. Vì sao action không được giữ owner?

Đoạn mã sau là sai về mặt reachability:

```java
final class BrokenResource {
    private static final Cleaner CLEANER = Cleaner.create();
    private final Cleaner.Cleanable cleanable;

    BrokenResource(long handle) {
        // Lambda tham chiếu this, vì vậy action giữ owner sống.
        this.cleanable = CLEANER.register(this, () -> release(handle, this));
    }
}
```

Action có tham chiếu tới `this`, trực tiếp hoặc gián tiếp. Cleaner giữ action để chờ cleanup, action lại giữ object cần được thu hồi; vòng tham chiếu mạnh này khiến điều kiện phantom reachability không xảy ra.

Các lỗi tương tự có thể xuất hiện khi dùng inner class không static, method reference như `this::release`, callback giữ owner hoặc một state object có field trỏ ngược về wrapper. Hãy dùng static nested class hoặc một đối tượng state độc lập chỉ chứa handle và dữ liệu cần thiết.

### 4.2. Dùng chung Cleaner

Thông thường, nên tạo một `Cleaner` dùng chung ở cấp class hoặc subsystem thay vì tạo một Cleaner cho mỗi object. Mỗi Cleaner có cơ chế xử lý riêng; tạo liên tục có thể làm tăng số thread và overhead không cần thiết.

`Cleaner.create()` tạo Cleaner với thread phục vụ cleanup. Thread của Cleaner là daemon thread, vì vậy nó không giữ JVM sống chỉ để chờ dọn dẹp. Điều đó cũng có nghĩa JVM có thể kết thúc trước khi một action dự phòng được chạy xong. Nếu cần kiểm soát thread, có thể dùng overload nhận `ThreadFactory`, nhưng factory phải tuân thủ hợp đồng của Cleaner và không được tạo thread giữ JVM sống ngoài ý muốn.

Cleaner cần được giữ reachable trong suốt thời gian các đăng ký còn cần được xử lý. Một static final Cleaner dùng chung thường phù hợp với vòng đời của subsystem. Không tạo Cleaner cục bộ rồi để nó mất reachability trong khi vẫn kỳ vọng các action sẽ luôn được chạy.

## 5. Kết hợp explicit close với Cleaner

Một thiết kế tốt có hai đường giải phóng cùng dùng một trạng thái cleanup idempotent:

- Đường chính: caller gọi `close()` trong `try-with-resources` khi công việc kết thúc.
- Đường dự phòng: Cleaner gọi action nếu wrapper bị bỏ quên và sau đó trở nên phantom reachable.

Ví dụ sử dụng:

```java
try (NativeBuffer buffer = new NativeBuffer(allocateNativeMemory())) {
    process(buffer);
}
```

Khi thoát khối, `close()` chạy ngay cả khi `process()` ném exception. `close()` gọi `cleanable.clean()`, vì vậy action chạy trên luồng gọi và đăng ký Cleaner được loại bỏ. Nếu caller quên đóng object, Cleaner chỉ có thể dọn sau khi object không còn reachable và JVM xử lý reference.

Đối với một tài nguyên có nhiều chủ sở hữu, cần xác định ai chịu trách nhiệm đóng và khi nào quyền sở hữu được chuyển giao. Không để nhiều wrapper độc lập cùng đăng ký action giải phóng một handle mà không có cơ chế phối hợp; nếu không, hai action có thể giải phóng cùng một tài nguyên.

### 5.1. Idempotency và race giữa close với Cleaner

`close()` có thể được gọi nhiều lần, hoặc có thể chạy đồng thời với lúc Cleaner bắt đầu action. Action cần an toàn khi được gọi lặp lại. Một trạng thái nguyên tử như `AtomicLong.getAndSet(0)` hoặc `AtomicBoolean.compareAndSet(false, true)` có thể bảo đảm chỉ một đường lấy quyền giải phóng.

Tuy nhiên, idempotency chỉ giải quyết việc giải phóng lặp. Nó không giải quyết mọi race giữa thao tác đang sử dụng tài nguyên và thao tác đóng. Ví dụ, thread A đọc native handle rồi chuẩn bị gọi hàm native; thread B đóng buffer và giải phóng handle trước khi thread A vào native call. Thread A vẫn có thể sử dụng handle đã giải phóng.

Nếu API cho phép sử dụng đồng thời, wrapper cần một quy tắc đồng bộ rõ ràng: khóa trong suốt thao tác sử dụng, reference counting cho lượt mượn đang hoạt động, hoặc một state machine ngăn close cho đến khi không còn operation. Không dựa riêng vào `AtomicLong` để bảo đảm an toàn vòng đời.

### 5.2. Reference.reachabilityFence cho native access

Trong một số wrapper native, JIT có thể xác định object không còn được sử dụng sau lần đọc field cuối cùng, dù lời gọi native tương ứng vẫn đang thực hiện. Khi đó Cleaner có thể xem wrapper là phantom reachable sớm hơn dự kiến nếu không có biện pháp giữ reachability.

`Reference.reachabilityFence(object)` bảo đảm object vẫn được xem là strongly reachable cho đến vị trí gọi fence. Có thể dùng nó trong `finally` sau thao tác native:

```java
import java.lang.ref.Reference;

void readNativeData() {
    try {
        NativeApi.read(releaser.currentHandle());
    } finally {
        Reference.reachabilityFence(this);
    }
}
```

Fence phải đặt sau thao tác cuối cùng cần wrapper còn sống. Nó bảo vệ khỏi cleanup dự phòng chạy quá sớm do tối ưu hóa reachability; nó không ngăn một thread khác gọi `close()` tường minh cùng lúc. Đồng bộ giữa operation và close vẫn cần được thiết kế riêng.

## 6. Giới hạn của Cleaner và ReferenceQueue

Cleaner là cơ chế dự phòng, không phải cam kết thời gian giải phóng. Có một số giới hạn cần hiểu rõ.

### 6.1. Không bảo đảm thời điểm chạy

Object trở nên không còn reachable không đồng nghĩa action được chạy ngay. JVM có thể chưa thực hiện GC, chưa xử lý reference hoặc chưa lên lịch thread Cleaner. Ứng dụng không được giả định cleanup xảy ra trong vài mili giây hay trước lần cấp phát tiếp theo.

Gọi `System.gc()` chỉ là yêu cầu JVM xem xét thực hiện GC; nó không bảo đảm GC xảy ra và cũng không bảo đảm Cleaner action hoàn tất trước khi lời gọi tiếp theo chạy. Vì vậy, không dùng `System.gc()` như một API đóng file, socket hoặc giải phóng bộ nhớ native đúng hạn.

### 6.2. Không bảo đảm chạy trước khi JVM kết thúc

Thread Cleaner là daemon. Khi các non-daemon thread còn lại kết thúc, JVM có thể shutdown mà không chờ tất cả Cleaner action hoàn thành. ReferenceQueue worker tự viết cũng có thể không được xử lý nếu tiến trình bị kill, container bị OOM kill hoặc máy dừng đột ngột.

Nếu tài nguyên cần được thu hồi chắc chắn khi ứng dụng dừng, hãy đóng tường minh trong lifecycle shutdown. Với tài nguyên từ xa, dùng lease, TTL hoặc cơ chế reconciliation ở phía hệ thống sở hữu để dọn phần còn sót sau khi tiến trình biến mất.

### 6.3. Action có thể làm chậm các cleanup khác

Cleaner xử lý các action trên thread cleanup của nó. Nếu action chặn lâu, chờ mạng, chờ lock, thực hiện I/O lớn hoặc gọi callback phức tạp, các action khác có thể bị trì hoãn. Action nên ngắn, không block và chỉ làm thao tác giải phóng tối thiểu cần thiết.

Không gọi ngược vào owner, không chờ thread của ứng dụng theo cách có thể tạo deadlock và không giữ lock toàn cục trong thời gian dài. Nếu cleanup cần quy trình phức tạp, hãy thiết kế một giao thức shutdown tường minh cho tài nguyên đó; Cleaner không phải nơi điều phối workflow bất đồng bộ.

### 6.4. Action không được phụ thuộc vào trạng thái của object đã mất

Khi Cleaner action chạy, wrapper đã ở trạng thái không còn reachable theo quy tắc reference processing. Không thể dựa vào việc đọc field của wrapper để tìm handle hoặc cấu hình. Toàn bộ thông tin cần thiết phải được sao chép vào state object độc lập ngay từ lúc đăng ký.

Action cũng không nên cố khôi phục object, đưa referent trở lại một cấu trúc sống hoặc tạo một đường tham chiếu mạnh mới tới owner. Mục tiêu là giải phóng tài nguyên gắn với wrapper, không làm wrapper sống lại.

### 6.5. Cleanup có thể thất bại

Một hàm giải phóng native có thể trả lỗi, driver có thể gặp lỗi hoặc hệ thống bên ngoài không phản hồi. Reference queue không tự retry action. Với Cleaner, hành động được thiết kế như một lần cleanup; ứng dụng phải xác định cách ghi nhận lỗi và có nên có cơ chế đối soát độc lập hay không.

Nếu tài nguyên có thể giải phóng lại an toàn, trạng thái lỗi có thể được chuyển sang một retry/reconciliation worker có vòng đời riêng. Nếu không thể xác định thao tác giải phóng đã thành công hay chưa, cần tránh retry mù quáng gây double free. Đối với native memory, hợp đồng của API giải phóng phải xác định rõ tính idempotent và cách xử lý lỗi.

## 7. So sánh các cơ chế thu hồi

| Cơ chế | Thời điểm | Mục đích phù hợp | Giới hạn chính |
|---|---|---|---|
| `try-with-resources` / `close()` | Do chương trình điều khiển tại điểm kết thúc phạm vi | File, stream, socket, connection, lock và tài nguyên có vòng đời hữu hạn | Caller phải tuân thủ hợp đồng đóng |
| `Cleaner` | Khi object phantom reachable và JVM xử lý cleanup; hoặc khi gọi `clean()` tường minh | Cleanup dự phòng cho wrapper tài nguyên native | Không xác định thời điểm, không bảo đảm trước JVM shutdown |
| `PhantomReference` + `ReferenceQueue` | Khi JVM enqueue reference đã đủ điều kiện | Theo dõi reachability và xây dựng cơ chế cleanup tùy biến | Phải tự quản lý reference object, worker, lỗi và shutdown |
| `WeakReference` | Khi object không còn được giữ mạnh | Registry/cache không muốn giữ chủ thể sống | Không phải cơ chế giải phóng tài nguyên có kiểm soát |
| `finalize()` | Theo cơ chế finalization cũ của JVM | Không nên dùng trong thiết kế mới | Không xác định, khó dự đoán, có thể giữ object lâu và đã bị deprecated for removal |

Không chọn Cleaner chỉ vì nó có thể tự chạy. Hãy chọn theo hợp đồng vòng đời: nếu tài nguyên cần được đóng trước khi method trả về hoặc trước khi request kết thúc, dùng `close()`; nếu chỉ cần một lớp bảo vệ khi caller quên đóng wrapper, Cleaner có thể bổ sung.

## 8. Finalization và lý do không nên dựa vào finalize()

Finalization từng cho phép lớp ghi đè `finalize()` để thực hiện cleanup khi object sắp được thu hồi. Cơ chế này có nhiều vấn đề:

- Thời điểm gọi không xác định và có thể trì hoãn thu hồi bộ nhớ.
- Finalizer có thể làm sống lại object bằng cách tạo lại tham chiếu mạnh tới nó.
- Thứ tự finalization giữa các object không phù hợp để quản lý dependency.
- Lỗi trong finalizer khó được xử lý theo hợp đồng thông thường.
- Finalization tạo thêm chi phí và rủi ro cho GC.

Finalization đã bị deprecated for removal trong các phiên bản Java hiện đại. Không xây dựng API mới dựa vào `finalize()`. Dùng `AutoCloseable`, `try-with-resources`, và Cleaner như lớp dự phòng nếu thật sự cần.

## 9. Chọn đúng công cụ theo loại tài nguyên

| Tài nguyên | Cách quản lý chính | Vai trò có thể có của Cleaner |
|---|---|---|
| File và stream | `try-with-resources` | Chỉ dự phòng trong wrapper đặc biệt; không dùng để thay đóng file |
| Socket và connection | `close()` trong phạm vi request/tác vụ hoặc lifecycle client | Không dựa vào Cleaner để trả connection về pool hoặc đóng socket kịp thời |
| Connection pool / HTTP client | Chủ sở hữu cấp ứng dụng đóng trong shutdown | Cleaner không thay thế lifecycle của pool dùng chung |
| Thread pool | `shutdown()`, chờ hữu hạn, sau đó yêu cầu dừng | Không dùng Cleaner để quản lý thread pool |
| Direct/native memory | API close/release tường minh, pool có giới hạn | Có thể dùng Cleaner làm safety net cho wrapper native |
| Lock và permit | `unlock()` / `release()` trong `finally` hoặc scope | Không dùng Cleaner làm cơ chế nhả đồng bộ chính |
| Tài nguyên từ xa | API đóng/huỷ đăng ký, lease, TTL, reconciliation | Cleaner chỉ có thể phát tín hiệu phụ; không bảo đảm thao tác từ xa hoàn tất |

Đối với connection lấy từ pool, việc `close()` thường trả connection về pool. Cleaner của wrapper không thể tự quyết định connection đó thuộc pool nào hoặc có đang được transaction sử dụng hay không nếu thiết kế ownership không rõ. Tài nguyên dùng chung phải được đóng bởi thành phần sở hữu vòng đời của nó.

## 10. Kiểm thử và quan sát cleanup dự phòng

Không nên kiểm thử Cleaner bằng cách chỉ tạo object rồi gọi `System.gc()` và chờ một khoảng thời gian cố định. Cách này phụ thuộc GC và lịch chạy thread nên dễ chập chờn. Nên tách logic cleanup thành một state object có thể kiểm thử trực tiếp, rồi kiểm tra riêng phần tích hợp Cleaner ở mức phù hợp.

Các ca kiểm thử nên có:

1. Gọi `close()` một lần: tài nguyên được giải phóng đúng một lần.
2. Gọi `close()` nhiều lần: không double free.
3. Cleanup tường minh chạy đồng thời với cleanup dự phòng: trạng thái chỉ cho phép một lần giải phóng.
4. Action không giữ referent qua field, lambda, inner class hoặc callback.
5. Operation native đang chạy được bảo vệ khỏi cleanup sớm bằng đồng bộ hoặc reachability fence thích hợp.
6. Lỗi cleanup được ghi nhận và không làm mất thông tin lỗi.
7. ReferenceQueue worker dừng đúng khi subsystem shutdown và không giữ JVM sống ngoài ý muốn.
8. Cleaner không được xem là điều kiện để shutdown hoàn tất; đường shutdown tường minh vẫn đóng mọi tài nguyên do ứng dụng sở hữu.

Metrics có thể theo dõi số wrapper được đăng ký, số lần `close()` tường minh, số action dự phòng đã chạy, thời gian từ đăng ký đến cleanup, lỗi cleanup và số tài nguyên native còn đang được cấp phát. Tránh dùng object ID có cardinality cao làm nhãn metrics; có thể dùng loại tài nguyên hoặc subsystem.

Log cleanup nên có loại tài nguyên, mã chẩn đoán không nhạy cảm và kết quả giải phóng. Không ghi native pointer nếu nó có thể tiết lộ thông tin nội bộ hoặc bị dùng sai như một định danh bảo mật.

## 11. Checklist thiết kế

- Tài nguyên có API `close()`/`release()` tường minh không?
- Caller có thể dùng `try-with-resources` để đóng ngay sau khi sử dụng không?
- Cleaner có thực sự cần thiết như một lớp dự phòng không?
- Cleanup action có giữ referent trực tiếp hoặc gián tiếp không?
- State object có chứa đủ thông tin độc lập để cleanup không?
- Cleanup action có idempotent và an toàn khi chạy đồng thời không?
- Có đồng bộ giữa thao tác đang dùng tài nguyên và `close()` không?
- Native access có cần `Reference.reachabilityFence()` không?
- Action có ngắn, không block và xử lý lỗi theo hợp đồng không?
- Ứng dụng có giữ Cleaner sống trong suốt thời gian cần đăng ký không?
- Shutdown có đóng tường minh mọi tài nguyên thuộc quyền sở hữu không?
- Có metrics để phát hiện tài nguyên được dọn quá muộn hoặc cleanup thất bại không?

## 12. Kết luận

`ReferenceQueue` cho phép ứng dụng nhận biết reference đã được JVM enqueue; `PhantomReference` hỗ trợ theo dõi phantom reachability mà không thể lấy lại referent; `Cleaner` đóng gói cơ chế này thành API thuận tiện hơn để chạy một cleanup action dự phòng. Cả hai đều phụ thuộc vào GC và reference processing, nên không bảo đảm thời điểm hành động hoặc việc hoàn tất trước khi JVM dừng.

Đối với tài nguyên runtime cần được thu hồi đúng hạn, hãy dùng `AutoCloseable` và `try-with-resources` hoặc lifecycle shutdown tường minh. Nếu bổ sung Cleaner, action phải độc lập với referent, ngắn, idempotent và an toàn khi chạy đồng thời. Khi hiểu rõ giới hạn đó, Cleaner trở thành lớp bảo vệ hữu ích cho wrapper native mà không làm mờ quyền sở hữu và vòng đời tài nguyên của ứng dụng.
