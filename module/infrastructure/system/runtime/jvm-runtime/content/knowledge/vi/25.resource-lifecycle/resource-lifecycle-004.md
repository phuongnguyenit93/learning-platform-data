# Cleaner, PhantomReference và giới hạn của dọn dẹp dự phòng

Garbage Collector (GC) quản lý vòng đời của object trên Java heap, nhưng không tự động giải phóng mọi tài nguyên mà object đang đại diện. Một object có thể giữ file descriptor, socket, native memory, handle của thư viện C/C++ hoặc một tài nguyên hệ điều hành khác. Khi object không còn được sử dụng, GC có thể thu hồi phần heap của nó, nhưng tài nguyên bên ngoài heap cần được đóng hoặc giải phóng theo hợp đồng riêng.

Cách đúng để quản lý tài nguyên là **dọn dẹp xác định (deterministic cleanup)**, thường thông qua `AutoCloseable` và `try-with-resources`. `Cleaner` và `PhantomReference` cung cấp cơ chế dọn dẹp dự phòng khi chủ sở hữu quên đóng tài nguyên. Chúng không thay thế `close()`, không bảo đảm hành động cleanup xảy ra ngay khi object không còn được dùng và không tạo ra deadline cho việc giải phóng tài nguyên.

Bài học này giải thích phantom reachability, `ReferenceQueue`, cách dùng `Cleaner`, cách tránh giữ sống referent ngoài ý muốn, vai trò của `Reference.reachabilityFence()`, cùng những giới hạn và lỗi thiết kế thường gặp khi dùng cleanup dự phòng.

## 1. Vì sao GC không đủ để quản lý mọi tài nguyên?

GC xác định object nào còn reachable từ GC roots và thu hồi vùng heap của object không còn reachable. Tuy nhiên, object Java có thể sở hữu một tài nguyên mà vòng đời không được quản lý bởi Java heap:

- File descriptor của file đang mở.
- Socket hoặc native handle của network library.
- Native memory được cấp phát qua JNI.
- Handle đến thiết bị, driver hoặc thư viện native.
- Tài nguyên hệ điều hành có giới hạn số lượng hoặc cần đóng rõ ràng.

Ví dụ:

~~~java
FileInputStream input = new FileInputStream("data.bin");
// Đọc dữ liệu...
input = null;
~~~

Gán `input = null` chỉ loại bỏ một reference ở vị trí đó. Nó không đóng file descriptor ngay lập tức. GC có thể thu hồi object sau này, nhưng thời điểm đó không xác định. Nếu ứng dụng mở file liên tục mà không đóng, process có thể hết file descriptor trước khi GC xử lý các object tương ứng.

Với native memory, rủi ro có thể lớn hơn: Java heap còn nhiều chỗ nhưng process đã dùng hết native memory hoặc chạm giới hạn RAM của container.

## 2. Deterministic cleanup là cơ chế chính

Các resource owner nên cung cấp phương thức `close()` thông qua `AutoCloseable` hoặc `Closeable`. Caller chủ động xác định thời điểm hoàn tất sử dụng tài nguyên.

~~~java
try (InputStream input = Files.newInputStream(path)) {
    byte[] buffer = new byte[8192];
    int read;
    while ((read = input.read(buffer)) >= 0) {
        process(buffer, read);
    }
}
~~~

Khi thoát khỏi khối `try`, dù bình thường hay do exception, Java tự gọi `close()` trên resource. Với nhiều resource, chúng được đóng theo thứ tự ngược với thứ tự khai báo.

Một class quản lý native resource nên có thể triển khai `AutoCloseable`:

~~~java
public final class NativeSession implements AutoCloseable {
    private long handle;

    public NativeSession() {
        handle = openNativeSession();
    }

    @Override
    public synchronized void close() {
        if (handle != 0) {
            closeNativeSession(handle);
            handle = 0;
        }
    }

    private static native long openNativeSession();
    private static native void closeNativeSession(long handle);
}
~~~

Ví dụ này minh họa ownership đơn giản. Code production còn cần xử lý lỗi khi native close thất bại, quy tắc dùng đồng thời và trạng thái đã đóng. Điểm chính là caller có thể đóng tài nguyên đúng lúc:

~~~java
try (NativeSession session = new NativeSession()) {
    performWork(session);
}
~~~

### 2.1. Vì sao cần cleanup dự phòng?

Trong code lớn, caller có thể quên gọi `close()`, đường exception có thể bỏ sót cleanup hoặc API cũ không được dùng theo đúng hợp đồng. Cleaner/phantom reference có thể cung cấp một lớp bảo vệ cuối cùng để giảm nguy cơ rò rỉ tài nguyên native.

Cleanup dự phòng chỉ là lưới an toàn:

- Nó phụ thuộc GC và reference processing.
- Thời điểm chạy không xác định.
- Nó có thể không chạy trước khi process kết thúc.
- Nó không thể thay thế một hợp đồng đóng tài nguyên rõ ràng.

## 3. Reachability và phantom reachability

Java phân biệt các mức reachability của object. Ở mức khái quát:

- **Strongly reachable:** có thể đi tới từ GC roots qua strong references.
- **Softly reachable:** không còn strongly reachable nhưng còn được giữ bởi soft reference.
- **Weakly reachable:** không còn strong/soft reachability nhưng còn weak reference.
- **Phantom reachable:** đã đi đến trạng thái phantom reachability và được một phantom reference theo dõi.
- **Unreachable:** không còn đường tham chiếu giữ object theo các mức reachability liên quan.

`PhantomReference` được thiết kế để thông báo về vòng đời object sau khi referent không còn được sử dụng theo các quy tắc reachability. Khác với `WeakReference`, phantom reference không cung cấp referent để ứng dụng lấy lại. `get()` trả về `null`; mục tiêu là nhận thông báo qua `ReferenceQueue` và xử lý dữ liệu cleanup được lưu riêng.

~~~mermaid
flowchart TD
    A["Object còn strong reachable"] --> B["Strong references không còn"]
    B --> C["Soft / weak reference processing"]
    C --> D["Phantom-reachable state"]
    D --> E["PhantomReference có thể được enqueue"]
    E --> F["Consumer nhận ReferenceQueue"]
    F --> G["Cleanup tài nguyên ngoài heap"]
~~~

Sơ đồ mô tả luồng khái niệm. Thời điểm reference được xử lý và enqueue phụ thuộc collector/reference processing; không nên diễn giải nó như một lịch chạy có deadline.

### 3.1. PhantomReference không cho phép phục hồi referent

Ví dụ:

~~~java
ReferenceQueue<MyResource> queue = new ReferenceQueue<>();
PhantomReference<MyResource> reference =
    new PhantomReference<>(resource, queue);

MyResource value = reference.get(); // null
~~~

Ứng dụng không dùng phantom reference để lấy lại object. Thay vào đó, nó giữ một reference object và đợi reference được đưa vào queue. Khi nhận được thông báo, ứng dụng dùng metadata riêng gắn với reference để giải phóng tài nguyên bên ngoài heap.

### 3.2. Reference object cũng cần được giữ sống

Nếu tự triển khai bằng `PhantomReference`, phải giữ strong reference đến chính đối tượng `PhantomReference` cho đến khi xử lý xong. Nếu wrapper reference bị GC trước, ứng dụng có thể mất đối tượng đại diện cần lấy ra khỏi queue hoặc metadata cleanup gắn với nó.

Một registry như `Set<CleanupReference>` thường được dùng để giữ các wrapper. Registry chỉ nên giữ wrapper và dữ liệu cleanup; không được vô tình giữ referent.

## 4. ReferenceQueue hoạt động như thế nào?

`ReferenceQueue` là hàng đợi mà JVM có thể enqueue một reference object khi referent đạt trạng thái reference processing tương ứng. Ứng dụng có thể:

- Gọi `poll()` để kiểm tra queue không chặn.
- Gọi `remove()` để chờ một reference được enqueue.
- Gọi `remove(timeout)` để chờ tối đa một khoảng thời gian.

Một thread chuyên trách thường lấy reference khỏi queue và thực hiện cleanup:

~~~java
Reference<? extends ResourceOwner> reference = queue.remove();
// Xác định metadata cleanup gắn với reference.
// Giải phóng native handle hoặc tài nguyên ngoài heap.
~~~

ReferenceQueue không tự giải phóng file descriptor hay native memory. Nó chỉ chuyển thông báo về reference processing cho ứng dụng. Code của ứng dụng phải lưu metadata cleanup ở một nơi không giữ sống referent.

### 4.1. Luồng xử lý thủ công

~~~mermaid
sequenceDiagram
    participant GC as JVM reference processing
    participant Q as ReferenceQueue
    participant C as Cleanup thread
    participant N as Native resource
    GC->>Q: Enqueue PhantomReference
    C->>Q: remove()
    Q-->>C: Trả về reference wrapper
    C->>N: Giải phóng handle từ metadata riêng
    C->>C: Gỡ wrapper khỏi registry và clear()
~~~

Cleanup thread cần xử lý exception, interruption và shutdown theo thiết kế ứng dụng. Một lỗi trong consumer không nên làm mất khả năng xử lý các reference còn lại.

## 5. Tự triển khai cleanup với PhantomReference

Một cách triển khai khái niệm gồm ba thành phần:

1. Owner object đại diện resource.
2. Phantom reference giữ metadata cleanup nhưng không giữ owner.
3. Registry và worker thread giữ wrapper, chờ queue và gọi cleanup.

Ví dụ rút gọn:

~~~java
final class CleanupReference extends PhantomReference<ResourceOwner> {
    private final AtomicLong handle;

    CleanupReference(
            ResourceOwner referent,
            ReferenceQueue<? super ResourceOwner> queue,
            long handle) {
        super(referent, queue);
        this.handle = new AtomicLong(handle);
    }

    void release() {
        long value = handle.getAndSet(0);
        if (value != 0) {
            NativeApi.free(value);
        }
    }
}
~~~

`CleanupReference` chỉ giữ handle, không giữ `ResourceOwner`. `AtomicLong.getAndSet(0)` giúp bảo đảm nhiều đường cleanup đồng thời không giải phóng cùng một handle hai lần.

Registry có thể dùng concurrent set:

~~~java
Set<CleanupReference> references =
    ConcurrentHashMap.newKeySet();
ReferenceQueue<ResourceOwner> queue = new ReferenceQueue<>();
~~~

Khi tạo owner, tạo wrapper và thêm wrapper vào registry:

~~~java
ResourceOwner owner = new ResourceOwner(handle);
CleanupReference reference =
    new CleanupReference(owner, queue, handle);
references.add(reference);
~~~

Worker lấy reference và dọn:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    try {
        CleanupReference reference =
            (CleanupReference) queue.remove();
        try {
            reference.release();
        } finally {
            references.remove(reference);
            reference.clear();
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
    }
}
~~~

Đây là skeleton để giải thích protocol, không phải một thư viện production hoàn chỉnh. Code thực tế cần quản lý lifecycle của worker, lỗi native free, registration failure, explicit close, shutdown và việc loại wrapper khỏi registry an toàn.

### 5.1. Đóng tường minh và cleanup queue phải dùng chung trạng thái

Nếu owner đóng resource trước khi phantom reference được enqueue, registry nên loại wrapper hoặc để worker nhận wrapper sau đó nhưng không giải phóng lại. Một state atomic như `AtomicLong` có thể làm thao tác release idempotent:

~~~java
void release() {
    long value = handle.getAndSet(0);
    if (value != 0) {
        NativeApi.free(value);
    }
}
~~~

Owner gọi cùng `release()` khi close; worker cũng gọi khi nhận reference. Chỉ một bên lấy được handle khác 0. Tuy nhiên, việc ngăn use-after-free vẫn cần protocol đồng bộ giữa thao tác sử dụng handle và close; atomic get-and-set chỉ chống double-free, không tự bảo vệ một native call đang chạy.

## 6. Cleaner là API cấp cao hơn

Từ Java 9, `java.lang.ref.Cleaner` cung cấp API quản lý cleanup dự phòng mà không cần tự xây `ReferenceQueue`, registry và worker thread.

Các thành phần:

- `Cleaner`: quản lý các cleaning action.
- `Cleaner.Cleanable`: handle đại diện đăng ký cleanup.
- Cleaning action: một `Runnable` được gọi khi cleanup được kích hoạt.

Ví dụ cơ bản:

~~~java
private static final Cleaner CLEANER = Cleaner.create();

private static final class CleanupState implements Runnable {
    private final AtomicLong handle;

    CleanupState(long handle) {
        this.handle = new AtomicLong(handle);
    }

    @Override
    public void run() {
        long value = handle.getAndSet(0);
        if (value != 0) {
            NativeApi.free(value);
        }
    }
}
~~~

Owner đăng ký action:

~~~java
public final class NativeResource implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    private final CleanupState state;
    private final Cleaner.Cleanable cleanable;

    public NativeResource(long handle) {
        state = new CleanupState(handle);
        cleanable = CLEANER.register(this, state);
    }

    @Override
    public void close() {
        cleanable.clean();
    }

}
~~~

Trong code minh họa, `CleanupState` là static nested class và không giữ tham chiếu đến `NativeResource`. Mục tiêu là cleaning action chỉ nắm dữ liệu đủ để giải phóng tài nguyên.

### 6.1. clean() có thể được gọi tường minh

`Cleanable.clean()` thực hiện cleaning action nếu action chưa chạy. Nếu action đã được thực hiện, các lần gọi sau không thực hiện lại action. Vì vậy, owner có thể gọi `cleanable.clean()` từ `close()` để cleanup ngay, trong khi Cleaner vẫn là fallback nếu caller quên đóng.

Đây là cách kết hợp:

~~~java
try (NativeResource resource = new NativeResource(handle)) {
    resource.performOperation();
}
~~~

Khi khối try kết thúc, `close()` gọi `clean()`; action được thực hiện ngay trên đường đóng tường minh. Nếu caller bỏ quên close, Cleaner có thể chạy action sau khi owner đạt phantom reachability và runtime xử lý reference.

### 6.2. Cleaner không phải resource manager có deadline

Cleaner dựa trên reference processing và GC. Nếu object vẫn reachable, action không chạy. Nếu GC không chạy hoặc process kết thúc trước khi action được xử lý, cleanup dự phòng có thể không xảy ra.

Không được dựa vào Cleaner để:

- Đóng file ngay khi biến ra khỏi scope.
- Giải phóng socket trước deadline.
- Đảm bảo native memory được trả về trong một khoảng thời gian cụ thể.
- Thực hiện giao dịch hoặc flush dữ liệu cần độ tin cậy.
- Thay thế `try-with-resources`.

## 7. Cleaning action tuyệt đối không được giữ referent

Đây là lỗi phổ biến nhất khi dùng Cleaner:

~~~java
class BadResource {
    private final Cleaner.Cleanable cleanable;

    BadResource() {
        cleanable = CLEANER.register(this, () -> closeNativeResource());
    }

    private void closeNativeResource() {
        // Giải phóng resource thông qua this.
    }
}
~~~

Lambda hoặc method reference có thể capture `this`. Khi Cleaner giữ cleaning action, action giữ owner; owner vì thế vẫn reachable và không bao giờ đạt trạng thái để Cleaner kích hoạt action. Kết quả là resource bị giữ sống cùng chính action được đăng ký để giải phóng nó.

Cần tách state cleanup khỏi owner:

~~~java
private static final class CleanupState implements Runnable {
    private final AtomicLong handle;

    CleanupState(long handle) {
        this.handle = new AtomicLong(handle);
    }

    @Override
    public void run() {
        long value = handle.getAndSet(0);
        if (value != 0) {
            NativeApi.free(value);
        }
    }
}
~~~

Đăng ký:

~~~java
CleanupState state = new CleanupState(handle);
Cleaner.Cleanable cleanable = CLEANER.register(this, state);
~~~

Static nested class không có implicit reference đến instance ngoài. Hãy kiểm tra toàn bộ object graph của cleaning action: state không được giữ owner trực tiếp hoặc gián tiếp qua callback, listener, lambda, inner class hay registry khác.

### 7.1. Non-static inner class cũng có thể capture owner

~~~java
class Resource {
    class Cleanup implements Runnable {
        @Override
        public void run() {
            releaseNativeHandle();
        }
    }
}
~~~

Non-static inner class giữ tham chiếu ngầm đến instance `Resource`. Nếu dùng `new Cleanup()` làm cleaning action, Cleaner có thể vô tình giữ owner. Dùng static nested class hoặc class độc lập, truyền vào đúng dữ liệu cleanup cần thiết.

## 8. Cleaner action nên ngắn, an toàn và idempotent

Cleaning action thường chạy trên thread do Cleaner quản lý hoặc trên thread gọi `Cleanable.clean()`. Không nên giả định action chạy trên thread của owner hoặc có cùng thread-local/context.

Một action tốt nên:

- **Idempotent:** gọi nhiều lần cũng không giải phóng hai lần.
- **Ngắn:** hoàn tất nhanh để không chặn cleanup queue.
- **Không blocking lâu:** tránh chờ network, lock lâu hoặc retry vô hạn.
- **Không phụ thuộc owner:** chỉ dùng state độc lập.
- **An toàn khi có exception:** xử lý lỗi native cleanup theo chính sách rõ ràng.
- **Không thực hiện công việc nghiệp vụ:** không gửi event, commit transaction hoặc ghi dữ liệu cần bảo đảm.

Cleaner không phải nơi thích hợp để chạy một workflow phức tạp. Nếu cleanup có thể thất bại và cần retry, audit hoặc xác nhận hoàn tất, hãy dùng lifecycle manager tường minh thay vì dựa vào GC.

### 8.1. Tránh lock ordering và deadlock

Cleaning action có thể chạy đồng thời với các thread ứng dụng. Nếu action lấy một lock mà ứng dụng đang giữ trong khi chờ một thao tác khác, có thể tạo deadlock hoặc làm Cleaner thread bị kẹt. Một Cleaner thread bị block có thể trì hoãn cleanup của nhiều resource khác.

Hãy thiết kế action độc lập, ít đồng bộ và không gọi ngược vào owner. Nếu phải dùng lock để bảo vệ native state, xác định rõ lock ordering và bảo đảm action không phụ thuộc vào lock mà owner giữ trong lúc chờ cleanup.

### 8.2. Exception trong action

Cleaner xử lý exception phát sinh từ cleaning action theo hợp đồng của API; không nên kỳ vọng exception sẽ được truyền ngược về thread đã tạo owner nếu action chạy bất đồng bộ. Nếu cần báo lỗi close cho caller, hãy thực hiện cleanup tường minh trong `close()` và truyền exception theo hợp đồng `AutoCloseable`.

## 9. ReachabilityFence và premature cleanup

JIT có thể xác định object không còn cần thiết trước khi method kết thúc theo lexical scope của source. Điều này có thể khiến object đạt trạng thái có thể được dọn dẹp trong khi native operation vẫn đang sử dụng handle gắn với object.

`Reference.reachabilityFence(obj)` bảo đảm object vẫn strongly reachable đến điểm gọi fence. API này hữu ích khi object quản lý native resource và một native operation cần handle vẫn đang diễn ra.

Ví dụ:

~~~java
final class NativeBuffer implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    private final State state;
    private final Cleaner.Cleanable cleanable;

    NativeBuffer(long size) {
        state = new State(NativeApi.allocate(size));
        cleanable = CLEANER.register(this, state);
    }

    void use() {
        long handle = state.handle();
        if (handle == 0) {
            throw new IllegalStateException("Buffer is closed");
        }
        try {
            NativeApi.use(handle);
        } finally {
            Reference.reachabilityFence(this);
        }
    }

    @Override
    public void close() {
        cleanable.clean();
    }

    private static final class State implements Runnable {
        private final AtomicLong handle;

        State(long handle) {
            this.handle = new AtomicLong(handle);
        }

        long handle() {
            return handle.get();
        }

        @Override
        public void run() {
            long value = handle.getAndSet(0);
            if (value != 0) {
                NativeApi.free(value);
            }
        }
    }
}
~~~

Trong ví dụ, fence giữ owner sống đến sau khi native call hoàn tất, giúp Cleaner không chạy action quá sớm chỉ vì JIT coi owner không còn được dùng. Code production vẫn phải định nghĩa quy tắc khi `close()` được gọi đồng thời với `use()`; `reachabilityFence` không tự giải quyết race giữa explicit close và native operation.

### 9.1. Fence không phải lock

`Reference.reachabilityFence(this)` chỉ kiểm soát reachability đến một điểm trong execution. Nó không:

- Tạo mutual exclusion.
- Làm field volatile.
- Biến native handle thành atomic.
- Ngăn một thread khác gọi `close()` đồng thời.
- Bảo đảm native operation không bị use-after-free nếu lifecycle protocol sai.

Nếu API cho phép close và use đồng thời, cần lock, reference counting, state machine hoặc cơ chế native handle ownership phù hợp.

## 10. Thiết kế owner với Cleaner an toàn hơn

Một mẫu đầy đủ hơn nên tách owner, cleanup state và chính sách concurrency:

~~~java
public final class NativeBuffer implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    private final Object lifecycleLock = new Object();
    private final State state;
    private final Cleaner.Cleanable cleanable;

    public NativeBuffer(long size) {
        long handle = NativeApi.allocate(size);
        if (handle == 0) {
            throw new OutOfMemoryError("Native allocation failed");
        }
        state = new State(handle);
        cleanable = CLEANER.register(this, state);
    }

    public void use() {
        synchronized (lifecycleLock) {
            long handle = state.handle();
            if (handle == 0) {
                throw new IllegalStateException("Buffer is closed");
            }
            try {
                NativeApi.use(handle);
            } finally {
                Reference.reachabilityFence(this);
            }
        }
    }

    @Override
    public void close() {
        synchronized (lifecycleLock) {
            cleanable.clean();
        }
    }

    private static final class State implements Runnable {
        private final AtomicLong handle;

        State(long handle) {
            this.handle = new AtomicLong(handle);
        }

        long handle() {
            return handle.get();
        }

        @Override
        public void run() {
            long value = handle.getAndSet(0);
            if (value != 0) {
                NativeApi.free(value);
            }
        }
    }
}
~~~

Ở đây:

- State là static nested class, không giữ owner.
- AtomicLong ngăn giải phóng native handle hai lần.
- `close()` và `use()` dùng cùng lock để explicit close không giải phóng handle trong lúc native use đang chạy.
- `reachabilityFence(this)` giữ owner sống đến hết native operation.
- `Cleanable.clean()` cho phép cleanup tường minh và cũng là fallback khi owner bị bỏ quên.

Đây vẫn là mẫu minh họa. Một native API thực tế cần quy định lỗi allocate/free, thread safety của handle, hành vi close nhiều lần và việc native call có thể re-enter Java hay không. Không nên sao chép nguyên mẫu nếu resource có semantics khác.

## 11. Cleaner và PhantomReference so sánh

| Đặc điểm | Cleaner | PhantomReference thủ công |
|---|---|---|
| API | Có từ Java 9 | Có từ các phiên bản Java đầu |
| Queue/worker | API quản lý nội bộ | Ứng dụng tự xây |
| Cleanup action | Runnable đăng ký với Cleaner | Metadata gắn với reference wrapper |
| Registry wrapper | Cleaner quản lý | Ứng dụng phải giữ wrapper |
| Thread lifecycle | Cleaner quản lý thread cleanup | Ứng dụng quản lý consumer thread |
| Độ phức tạp | Thấp hơn | Cao hơn |
| Kiểm soát protocol | Ít tùy biến hơn | Tùy biến nhiều hơn nhưng dễ sai |
| Thời điểm cleanup | Không xác định, phụ thuộc GC | Không xác định, phụ thuộc GC/reference processing |

Nếu chỉ cần một fallback cleanup action cho native resource, Cleaner thường dễ dùng hơn. PhantomReference thủ công phù hợp với thư viện hoặc runtime component cần kiểm soát reference processing riêng, nhưng phải chịu trách nhiệm quản lý wrapper, queue, worker, shutdown và concurrency.

## 12. Cleaner không thay thế finalization

Finalization thông qua `finalize()` từng được dùng để cleanup khi object bị GC, nhưng có nhiều vấn đề:

- Thời điểm chạy không xác định.
- Finalizer có thể chạy trên thread riêng và gây nghẽn.
- Object có thể được resurrect bằng cách đưa `this` trở lại một root.
- Thứ tự finalization giữa các object không đáng tin cậy.
- Exception và blocking trong finalizer làm hành vi khó kiểm soát.
- Finalization làm phức tạp GC và có chi phí runtime.

Finalization đã bị deprecated for removal từ Java 18. Không nên thiết kế API mới dựa trên `finalize()`.

Cleaner được thiết kế như một cơ chế cleanup dự phòng có cấu trúc hơn, không có nghĩa nó trở thành deterministic. Nó tránh một số vấn đề của finalizer, nhưng vẫn phụ thuộc GC/reference processing và vẫn cần action độc lập với referent.

## 13. Không dùng SoftReference hoặc WeakReference thay cho cleanup

WeakReference và SoftReference phục vụ các mục đích tham chiếu yếu, không phải API đóng tài nguyên:

- Weak reference thường được dùng trong cache/metadata khi không muốn reference giữ object sống.
- Soft reference từng được dùng cho cache có thể thu hồi dưới áp lực memory, nhưng hành vi phụ thuộc collector và không tạo deadline.
- Phantom reference hỗ trợ nhận biết trạng thái phantom reachability và cleanup metadata ngoài heap.

Không nên dùng `WeakReference` để chờ đóng socket hoặc `SoftReference` để quản lý native memory. Nếu cần cleanup resource, dùng close tường minh và Cleaner/PhantomReference làm fallback.

## 14. Những giới hạn thời gian của Cleaner

Không có bảo đảm rằng Cleaner sẽ chạy ngay khi owner không còn strong reference:

1. JVM có thể chưa chạy GC.
2. Object có thể còn reachable qua một field, static cache, thread local hoặc callback.
3. Reference processing có thể chưa đến phantom reference đó.
4. Cleaner thread có thể đang xử lý action khác.
5. Cleanup action có thể bị chậm do lock, native call hoặc I/O.
6. Process có thể kết thúc trước khi action chạy.

Vì vậy, Cleaner không phù hợp với tài nguyên cần release trong một thời hạn nghiêm ngặt. Nếu file descriptor hoặc native memory phải được giải phóng ngay khi xong việc, caller phải gọi `close()`.

### 14.1. Cleaner thread không phải thread nghiệp vụ

Không giả định cleaning action có:

- Thread-local context của owner.
- Request context, transaction hoặc security principal.
- Thread context class loader giống thread tạo resource.
- Quyền truy cập hợp lệ đến các service đã shutdown.
- Một thứ tự thực thi giữa các resource.

Cleaning action nên độc lập với application context. Nếu cleanup cần transaction, network call hoặc service container còn hoạt động, hãy thực hiện trước trong `close()`.

### 14.2. Shutdown và process exit

Không nên dựa vào việc JVM sẽ chạy hết mọi cleaning action khi shutdown hoặc process exit. Cleaner thread thường là daemon thread; JVM có thể kết thúc khi các non-daemon thread kết thúc. Tài nguyên cần được giải phóng chắc chắn phải đóng trong lifecycle shutdown tường minh.

## 15. Cleaner và native memory pressure

Một ứng dụng có thể có heap occupancy thấp nhưng RSS hoặc native memory tăng cao do:

- Direct/native buffers.
- JNI allocations.
- Native library caches.
- Thread stacks.
- Memory-mapped files.
- Native handles và resource metadata.

Nếu việc giải phóng native memory chỉ phụ thuộc Cleaner, GC có thể không chạy sớm khi Java heap chưa có áp lực. Điều này tạo ra tình huống native memory tăng dù heap còn nhiều dung lượng.

Thiết kế resource owner nên có:

- `close()` tường minh.
- Try-with-resources hoặc lifecycle manager.
- Cleaner làm fallback.
- Metrics về số resource đang mở và native bytes đang dùng.
- Giới hạn/capacity hoặc backpressure cho tài nguyên hữu hạn.

Không dùng `System.gc()` để ép Cleaner chạy. GC request không tạo ra bảo đảm thời gian cleanup và có thể gây pause/overhead ngoài dự kiến.

## 16. Quan sát và chẩn đoán

Cleaner/PhantomReference không phải lúc nào cũng có metric riêng dễ đọc trong GC log. Điều tra nên tập trung vào vòng đời resource và memory usage:

### 16.1. Theo dõi số resource mở

Ghi nhận:

- Số file descriptor hoặc socket đang mở.
- Số native handle đang được owner quản lý.
- Tổng native bytes đã cấp phát và giải phóng.
- Số lần close tường minh.
- Số lần cleanup fallback chạy.
- Lỗi khi cleanup native.

Metrics nên được cập nhật trong state cleanup, tránh giữ owner chỉ để ghi log hoặc đẩy metric.

### 16.2. JFR và GC log

JFR có thể giúp xem GC cycles, allocation, thread activity và một số event runtime. GC log giúp biết GC có chạy hay không và tần suất ra sao. Nếu native resource chỉ được Cleaner giải phóng sau GC, có thể thấy resource count giảm muộn so với thời điểm owner không còn được dùng.

Bắt JFR:

~~~bash
jcmd <pid> JFR.start name=resource-lifecycle settings=profile duration=120s filename=resource-lifecycle.jfr
~~~

GC logging:

~~~bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Không phải mọi JDK recording đều có event chuyên biệt cho từng Cleaner action. Hãy bổ sung application metrics và log cleanup nếu cần quan sát chính xác.

### 16.3. Native Memory Tracking

Với HotSpot, Native Memory Tracking (NMT) có thể hỗ trợ phân tích một số nhóm native memory do JVM quản lý:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
jcmd <pid> VM.native_memory summary
~~~

NMT không nhất thiết bao phủ mọi allocation của thư viện native bên ngoài JVM. Để đo native memory do thư viện riêng quản lý, cần instrumentation hoặc công cụ hệ điều hành phù hợp.

## 17. Những lỗi triển khai thường gặp

| Lỗi | Hệ quả | Cách tránh |
|---|---|---|
| Cleaning action capture `this` | Owner không bao giờ phantom reachable | Dùng static state độc lập |
| Non-static inner cleanup class | Giữ owner qua reference ngầm | Dùng static nested class |
| Không giữ PhantomReference wrapper | Mất metadata/reference trước khi xử lý queue | Giữ wrapper trong registry |
| Cleanup không idempotent | Double-free hoặc close nhiều lần | Atomic state/closed flag |
| Cleanup action blocking lâu | Làm chậm các action khác | Giữ action ngắn, không I/O không cần thiết |
| Cleanup action gọi ngược owner | Tạo retention cycle hoặc lỗi lifecycle | Chỉ dùng cleanup state độc lập |
| Cho rằng Cleaner chạy ngay | Hết file descriptor/native memory trước khi GC xử lý | Close tường minh |
| Dùng Cleaner thay transaction cleanup | Không bảo đảm commit/rollback hoặc flush | Dùng lifecycle/transaction API |
| Không đồng bộ use với close | Native use-after-free | Lock/state machine/reference counting |
| Gọi `System.gc()` để ép cleanup | Pause/overhead, vẫn không có deadline | Thiết kế deterministic close |
| Không xử lý shutdown | Tài nguyên còn lại khi process kết thúc | Đóng trong application lifecycle |

## 18. Quy trình thiết kế resource owner

Khi xây class quản lý tài nguyên native hoặc OS:

1. Xác định chính xác tài nguyên nào cần đóng ngoài Java heap.
2. Định nghĩa owner và quyền sở hữu handle.
3. Triển khai `AutoCloseable.close()` và quy tắc đóng nhiều lần.
4. Dùng try-with-resources ở caller.
5. Nếu cần, đăng ký Cleaner làm fallback.
6. Tách cleanup state khỏi owner để action không giữ referent.
7. Làm action idempotent và ngắn.
8. Xử lý concurrency giữa use và close.
9. Dùng `Reference.reachabilityFence()` khi cần bảo đảm owner sống đến hết native operation.
10. Theo dõi resource count, native memory và cleanup failures.
11. Kiểm thử explicit close, exception path, forgotten close, concurrent close/use và shutdown.

## 19. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| GC thu hồi object thì file/socket tự đóng ngay | Resource ngoài heap cần close; Cleaner chỉ là fallback không xác định thời điểm |
| Cleaner bảo đảm action chạy ngay sau khi object ra khỏi scope | Scope kết thúc không đồng nghĩa object unreachable; GC/reference processing không có deadline |
| PhantomReference cho phép lấy lại referent | Phantom reference không cung cấp referent; dùng queue và metadata riêng |
| ReferenceQueue tự giải phóng tài nguyên | Queue chỉ chuyển reference wrapper cho consumer |
| Cleaner action có thể gọi method instance trên owner | Action capture owner sẽ giữ owner sống và ngăn cleanup |
| AtomicBoolean/AtomicLong tự giải quyết mọi race | Chống double cleanup không đồng nghĩa bảo vệ native use đồng thời với close |
| Cleaner luôn chạy khi JVM shutdown | Không có bảo đảm mọi action hoàn tất trước process exit |
| `System.gc()` ép Cleaner chạy đúng lúc | GC request không tạo deadline và không phải API cleanup |
| PhantomReference và Cleaner có thời điểm cleanup xác định | Cả hai đều phụ thuộc GC/reference processing |
| Finalizer là phương án dự phòng tốt nhất | Finalization deprecated for removal; dùng close tường minh và Cleaner fallback |
| ReachabilityFence là lock | Fence chỉ giữ object reachable đến một điểm, không tạo mutual exclusion |
| Heap nhỏ nghĩa không thể thiếu native memory | Native resource có thể cạn dù Java heap còn chỗ |

## Ghi nhớ

Hãy đóng tài nguyên theo cách xác định bằng `AutoCloseable`, `close()` và `try-with-resources`. `Cleaner` và `PhantomReference` chỉ là cơ chế dự phòng khi caller quên cleanup; chúng phụ thuộc GC và reference processing nên không bảo đảm thời điểm chạy hoặc hoàn tất trước khi process kết thúc.

Với Cleaner, cleaning action phải độc lập với referent, ngắn, idempotent và không giữ owner qua lambda, callback hoặc inner class. Với PhantomReference thủ công, phải giữ wrapper trong registry, xử lý ReferenceQueue và quản lý worker/lifecycle. Dùng `Reference.reachabilityFence()` khi cần giữ owner sống đến hết native operation, nhưng nhớ fence không thay lock và không ngăn explicit close cạnh tranh. Resource cần release đúng hạn phải được đóng tường minh; cleanup dự phòng không phải hợp đồng quản lý vòng đời chính.
