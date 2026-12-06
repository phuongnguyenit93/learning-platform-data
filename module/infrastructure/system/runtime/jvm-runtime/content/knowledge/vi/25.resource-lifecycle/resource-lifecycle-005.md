# Finalization và lộ trình ngừng hỗ trợ theo phiên bản JDK

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích finalization là gì và vì sao `Object.finalize()` không phải cơ chế quản lý tài nguyên đáng tin cậy.
- Mô tả vòng đời một object có finalizer: trở nên unreachable, được đưa vào quá trình finalization, có thể được phục hồi rồi mới được thu hồi.
- Nhận diện rủi ro về thời điểm thực thi, hiệu năng, deadlock, bảo mật, resurrection và lỗi trong finalizer.
- Phân biệt mốc deprecated từ JDK 9 với mốc deprecated for removal từ JDK 18.
- Đọc đúng tình trạng hỗ trợ ở JDK 27: `Object.finalize()` vẫn còn nhưng đã deprecated for removal; một số finalizer cụ thể đã bị loại bỏ.
- Dùng `--finalization=disabled` để kiểm tra ứng dụng có còn phụ thuộc finalization hay không.
- Chuyển từ finalizer sang `AutoCloseable`/`try-with-resources`, `Cleaner` hoặc `PhantomReference` theo đúng loại resource.
- Lập kế hoạch rà soát và di trú theo phiên bản JDK, bao gồm kiểm tra source, dependency, test và hành vi khi tắt finalization.

## 1. Finalization được tạo ra để làm gì?

Java object thường được thu hồi khi không còn reachable từ GC roots. Với object quản lý tài nguyên ngoài heap như file descriptor, socket, native handle hoặc vùng nhớ native, có một vấn đề: thu hồi bộ nhớ Java không tự động đóng tài nguyên hệ điều hành.

Finalization từng được cung cấp như một cơ chế dự phòng. Một class có thể override `Object.finalize()` để JVM gọi method này sau khi object không còn được ứng dụng tham chiếu và trước khi vùng nhớ của object được thu hồi.

Ví dụ kiểu cũ:

```java
class LegacyFile {
    private final int fileDescriptor;

    LegacyFile(int fileDescriptor) {
        this.fileDescriptor = fileDescriptor;
    }

    @Override
    protected void finalize() throws Throwable {
        closeNative(fileDescriptor);
        super.finalize();
    }
}
```

Ví dụ này minh họa một mẫu lịch sử, không phải cách viết mới. Nếu ứng dụng dựa vào finalizer để đóng file, socket hoặc native handle, thời điểm giải phóng tài nguyên phụ thuộc GC và finalization machinery. Điều đó có thể làm cạn file descriptor hoặc native resource trước khi finalizer được chạy.

Finalization không phải destructor được gọi ngay khi biến ra khỏi scope. Java không có bảo đảm thời gian cụ thể rằng finalizer sẽ chạy sau khi object trở nên unreachable.

## 2. Vòng đời của object có finalizer

### 2.1. Từ reachable đến finalization

Một object có thể trở nên unreachable khi không còn đường tham chiếu mạnh từ GC roots. Nếu class của object có finalizer cần được thực thi và finalization đang được bật, JVM có thể đưa object vào quá trình xử lý finalization.

Ở mức khái niệm:

```mermaid
flowchart TD
    A[Object dang reachable] --> B[Khong con duong tham chieu tu GC roots]
    B --> C[Object duoc xem xet cho finalization]
    C --> D[Finalizer co the duoc xep hang va chay sau do]
    D --> E{Finalizer co phuc hoi object?}
    E -->|Co| F[Object lai reachable]
    F --> G[Lan unreachable sau khong goi finalizer lan nua]
    G --> H[Object co the duoc thu hoi khi khong con can finalization]
    E -->|Khong| H
```

Đây là mô hình khái niệm. GC và finalization có thể diễn ra bất đồng bộ; thời gian giữa các bước không được bảo đảm.

### 2.2. Finalizer không được gọi đúng lúc object trở nên unreachable

GC có thể phát hiện object không còn reachable, nhưng việc chạy finalizer có thể bị trì hoãn. Finalizer chạy trên thread phục vụ finalization, không chạy như một lệnh `close()` ngay tại điểm object mất reference.

Nếu finalizer chạy chậm hoặc bị block, các object khác đang chờ finalization có thể bị giữ lại lâu hơn. Bộ nhớ object và tài nguyên liên quan vì thế có thể tồn tại lâu hơn dự kiến.

### 2.3. Finalizer được gọi tối đa một lần

Với một object, JVM không gọi finalizer lần thứ hai sau khi finalizer đã được thực thi. Nếu finalizer làm object reachable trở lại, object có thể sống tiếp. Khi object trở nên unreachable lần nữa, finalizer không được gọi lại; object có thể được thu hồi mà không có một lần cleanup finalization thứ hai.

Đây là một lý do quan trọng khiến finalizer không thể thay thế một lifecycle API có trạng thái rõ ràng.

### 2.4. Resurrection

Finalizer có thể công bố lại `this` vào một static field hoặc một cấu trúc reachable khác:

```java
final class LegacyResurrection {
    static volatile LegacyResurrection rescued;

    @Override
    protected void finalize() {
        rescued = this;
    }
}
```

Object đã được xem là unreachable có thể trở lại reachable. Đây gọi là resurrection. Nó làm phức tạp reasoning về lifecycle, có thể đưa object vào trạng thái đã cleanup một phần nhưng vẫn được sử dụng, và có thể tạo vấn đề bảo mật nếu object chưa được khởi tạo hoàn chỉnh hoặc invariant đã bị phá vỡ.

Không dùng resurrection như một kỹ thuật phục hồi resource. Hãy thiết kế ownership và trạng thái đóng/mở tường minh.

### 2.5. Exception trong finalizer

Exception không được bắt trong finalizer không được truyền ngược về thread đã làm object unreachable hoặc về caller ban đầu. JVM bỏ qua exception đó theo contract finalization. Vì vậy, lỗi đóng tài nguyên trong finalizer rất khó quan sát và xử lý đáng tin cậy.

Nếu `close()` tường minh thất bại, ứng dụng có thể ghi log, retry theo policy hoặc trả lỗi cho caller. Finalizer không cung cấp một kênh lỗi tương đương.

## 3. Vì sao finalization gây vấn đề?

### 3.1. Không có bảo đảm thời gian

GC có thể không chạy ngay khi object trở nên unreachable. Ngay cả khi GC chạy, finalizer có thể chưa được thực thi ngay. `System.gc()` chỉ là yêu cầu GC best-effort và không bảo đảm finalizer của một object cụ thể sẽ chạy vào thời điểm mong muốn.

Tài nguyên hữu hạn như file descriptor, socket, native handle hoặc lock ngoài JVM cần được giải phóng theo lifecycle xác định. Chờ GC có thể làm ứng dụng cạn tài nguyên dù heap còn nhiều.

### 3.2. Finalizer thread có thể bị block

Finalizer chạy chậm, chờ I/O, chờ lock hoặc deadlock có thể làm hàng đợi finalization ùn lại. Khi đó nhiều object đã unreachable vẫn chưa được giải phóng khỏi heap và tài nguyên native vẫn bị giữ.

Không thực hiện network I/O, chờ vô hạn hoặc gọi code có thể block trong finalizer. Tuy nhiên, ngay cả khi finalizer ngắn, cơ chế vẫn không có thời điểm thực thi được bảo đảm.

### 3.3. Tăng chi phí GC và giữ object lâu hơn

Object có finalizer cần được xử lý theo lifecycle đặc biệt. Chúng có thể sống lâu hơn một chu kỳ GC thông thường, làm tăng retained heap và tạo thêm công việc cho runtime. Một workload tạo nhiều object có finalizer có thể tăng allocation/GC overhead.

### 3.4. Finalizer có thể chạy trên object ở trạng thái không mong muốn

Finalizer là method có thể override và có thể chạy khi object không còn được ứng dụng giữ. Code bên trong có thể gọi method khác, truy cập subclass state hoặc công bố lại object. Nếu constructor thất bại giữa chừng nhưng object đã được tạo, finalizer của subclass vẫn có thể được xem xét trong lifecycle; cleanup code phải đối mặt với trạng thái chưa khởi tạo hoàn chỉnh.

Điều này tạo thêm bề mặt lỗi và rủi ro bảo mật. Một finalizer không được thiết kế cẩn thận có thể làm lộ object hoặc resource ở trạng thái chưa hợp lệ.

### 3.5. Không có thứ tự giữa finalizer của các object khác nhau

Nếu hai object có finalizer tham chiếu tới nhau hoặc phụ thuộc thứ tự cleanup, ứng dụng không được giả định finalizer nào chạy trước. Finalization không cung cấp một dependency graph cleanup đáng tin cậy.

### 3.6. Finalizer có thể bị vô hiệu hóa hoặc bị loại bỏ

Từ JDK 18, finalization đã deprecated for removal. JVM cung cấp tùy chọn kiểm thử để tắt finalization. Một ứng dụng còn phụ thuộc finalizer có thể thay đổi hành vi khi chạy với tùy chọn này hoặc trên một JDK tương lai loại bỏ cơ chế.

## 4. Lộ trình theo phiên bản JDK

Điều quan trọng là phân biệt thời điểm API bị deprecated với thời điểm cơ chế được deprecated for removal. Các mốc dưới đây phản ánh tài liệu OpenJDK/Oracle JDK hiện hành; bản phân phối khác có thể có lịch cập nhật hoặc ghi chú riêng.

| Phiên bản | Thay đổi | Ý nghĩa khi di trú |
|---|---|---|
| JDK 1.0 trở đi | Finalization có mặt trong Java platform | Code cũ có thể override `Object.finalize()` |
| JDK 9 | `Object.finalize()` bị deprecated | Bắt đầu xuất hiện cảnh báo; nên thay thế cleanup bằng API lifecycle rõ ràng |
| JDK 18 | JEP 421 deprecated finalization for removal; các API finalization liên quan cũng bị đánh dấu tương ứng | Phải lập kế hoạch loại bỏ phụ thuộc; có thể chạy thử với `--finalization=disabled` |
| JDK 26 | `Object.finalize()` vẫn còn và deprecated for removal; tài liệu JDK vẫn mô tả finalization enabled by default | Không được hiểu “deprecated for removal” là đã bị xóa |
| JDK 27 | `Object.finalize()` vẫn còn trong API và tiếp tục deprecated for removal; finalization vẫn enabled by default. Riêng `ThreadPoolExecutor.finalize()` đã bị loại bỏ | Kiểm tra cả API tổng quát và finalizer cụ thể đã bị xóa trong từng class |
| JDK tương lai | Tài liệu mô tả lộ trình sẽ tắt mặc định rồi loại bỏ cơ chế | Không tự suy đoán một release number nếu chưa có công bố chính thức |

### 4.1. JDK 9: deprecated

JDK 9 đánh dấu `Object.finalize()` là deprecated. Mục tiêu là cảnh báo rằng finalization có vấn đề về hiệu năng, deadlock và hang, đồng thời hướng người dùng sang `Cleaner` hoặc `PhantomReference` cho fallback cleanup và `AutoCloseable` cho cleanup tường minh.

Deprecated không đồng nghĩa API đã biến mất. Code vẫn có thể biên dịch/chạy nhưng cần được rà soát.

### 4.2. JDK 18: deprecated for removal và có chế độ tắt

JEP 421 đưa finalization vào trạng thái deprecated for removal. Các API liên quan như `Runtime.runFinalization()`, `System.runFinalization()` và một số finalizer trong JDK cũng được đánh dấu.

JDK 18 bổ sung tùy chọn:

```bash
java --finalization=disabled -jar application.jar
```

Tùy chọn này tắt việc JVM gọi finalizer. Nó được đưa vào để kiểm tra sớm ứng dụng có còn phụ thuộc finalization hay không. Việc tắt finalization không tự động thay thế hành động cleanup bị thiếu; nếu ứng dụng còn dựa vào finalizer, tài nguyên có thể không được giải phóng.

### 4.3. JDK 26 và JDK 27: API tổng quát vẫn tồn tại

Trong tài liệu Java SE 26 và Java SE 27, `Object.finalize()` vẫn được liệt kê là deprecated và subject to removal. Tài liệu JDK 26 nêu finalization vẫn enabled by default; command-line option có thể tắt nó để kiểm thử.

JDK 27 loại bỏ riêng `ThreadPoolExecutor.finalize()`. Đây là thay đổi ở một class cụ thể, không có nghĩa `Object.finalize()` hoặc toàn bộ finalization mechanism đã bị xóa khỏi JDK 27.

### 4.4. Không gắn lộ trình với một ngày loại bỏ chưa được công bố

JEP 421 mô tả hướng đi: trước tiên tắt finalization mặc định trong một release tương lai, sau đó loại bỏ trong một release sau nữa. Khi tài liệu release chưa chỉ định phiên bản cụ thể, kế hoạch migration nên dựa trên khả năng chạy với finalization disabled và API được hỗ trợ, không dựa trên dự đoán ngày xóa.

## 5. Kiểm thử ứng dụng khi finalization bị tắt

### 5.1. Chạy một profile kiểm thử riêng

Với JDK hỗ trợ tùy chọn, chạy ứng dụng hoặc test suite bằng:

```bash
java --finalization=disabled -jar application.jar
```

Đối với build tool, truyền tùy chọn vào JVM chạy test, không chỉ truyền vào compiler. Ví dụ với một test JVM được cấu hình riêng, cần xác minh process thực tế nhận được `--finalization=disabled`.

### 5.2. Những luồng cần kiểm thử

- Mở và đóng file, socket, database connection và native handle.
- Constructor thành công và constructor thất bại giữa chừng.
- Exception xảy ra trong lúc xử lý resource.
- Timeout, cancellation và shutdown hook.
- Resource được truyền qua nhiều method hoặc nhiều lớp wrapper.
- Resource được giữ trong cache, collection hoặc callback.
- Đóng lặp lại và gọi method sau khi đã đóng.
- Native memory/direct buffer được giải phóng đúng lifecycle.

### 5.3. Điều gì có thể xảy ra khi tắt finalization?

Nếu code chỉ đóng resource trong `finalize()`, resource có thể không được đóng khi chạy với finalization disabled. Biểu hiện có thể là:

- File descriptor hoặc socket tăng dần.
- Native handle không được release.
- Native memory hoặc buffer pool tăng.
- Test phụ thuộc vào GC để hoàn tất cleanup bị treo hoặc thất bại.
- Test chạy ổn khi finalization enabled nhưng fail khi disabled.

Đừng khắc phục bằng cách gọi `System.gc()` hoặc `System.runFinalization()` thường xuyên. Hãy chuyển ownership sang cleanup tường minh.

## 6. Phương án thay thế ưu tiên: `AutoCloseable` và try-with-resources

### 6.1. Cleanup tường minh theo scope

Nếu caller biết khi nào resource không còn cần thiết, hãy cung cấp `close()` và implement `AutoCloseable`:

```java
final class NativeFile implements AutoCloseable {
    private long handle;

    NativeFile(long handle) {
        this.handle = handle;
    }

    @Override
    public void close() {
        long current = handle;
        if (current != 0) {
            handle = 0;
            NativeApi.close(current);
        }
    }
}
```

Ví dụ trên giả định `NativeApi.close()` không ném checked exception và đối tượng được sử dụng theo một thread hoặc có đồng bộ phù hợp. Trong production, hãy bảo đảm thread safety nếu `close()` có thể chạy đồng thời với thao tác khác; trạng thái đóng nên được cập nhật nguyên tử khi cần.

### 6.2. Dùng try-with-resources

```java
try (NativeFile file = NativeFile.open(path)) {
    file.process();
}
```

Khi thoát block, `close()` được gọi tự động, kể cả khi body ném exception. Nếu nhiều resource được khai báo, chúng được đóng theo thứ tự ngược với thứ tự mở.

Nếu body ném exception và `close()` cũng ném exception, exception từ `close()` thường được ghi nhận là suppressed exception trên exception chính. Điều này giúp giữ lại lỗi gốc và vẫn thể hiện lỗi cleanup.

### 6.3. Thiết kế `close()` tốt

- Nên idempotent: gọi nhiều lần không giải phóng cùng handle hai lần.
- Chuyển resource sang trạng thái closed một cách nhất quán.
- Giải phóng resource ngay khi có thể, không đợi GC.
- Nếu đóng thất bại, xác định rõ resource đã được relinquish hay còn có thể retry.
- Không để exception cleanup che mất lỗi chính mà caller cần xử lý.
- Sau khi đóng, method sử dụng resource nên báo trạng thái rõ ràng, thường bằng `IllegalStateException` hoặc contract cụ thể.

### 6.4. Ownership rõ ràng

Một class nên xác định ai sở hữu resource và ai có quyền đóng nó. Nếu method chỉ mượn resource, nó không nên tự đóng resource của caller. Nếu wrapper sở hữu resource, `close()` của wrapper cần đóng resource underlying theo đúng thứ tự.

Đây là điểm khác biệt quan trọng với finalization: cleanup không còn phụ thuộc vào việc GC đoán được object nào chịu trách nhiệm giải phóng tài nguyên.

## 7. `Cleaner`: fallback khi object trở nên phantom reachable

### 7.1. Vai trò của Cleaner

`java.lang.ref.Cleaner` cung cấp cơ chế đăng ký một cleaning action được chạy sau khi object được đăng ký trở nên phantom reachable. Cleaner dùng `PhantomReference` và `ReferenceQueue` ở bên trong.

Cleaner phù hợp làm **safety net** cho native resource nếu caller quên gọi `close()`. Cleanup tường minh vẫn là đường chính; Cleaner không bảo đảm thời gian chạy và không nên là cơ chế duy nhất để đóng resource có giới hạn.

### 7.2. Ví dụ Cleaner không giữ tham chiếu tới object cần dọn

```java
import java.lang.ref.Cleaner;
import java.util.concurrent.atomic.AtomicLong;

final class NativeBuffer implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    // State phai tach khoi NativeBuffer va khong duoc tham chieu nguoc ve no.
    private static final class State implements Runnable {
        private final AtomicLong handle;

        State(long handle) {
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

    private final State state;
    private final Cleaner.Cleanable cleanable;

    NativeBuffer(long handle) {
        this.state = new State(handle);
        this.cleanable = CLEANER.register(this, state);
    }

    @Override
    public void close() {
        cleanable.clean();
    }
}
```

Đây là ví dụ rút gọn. `State` là static nested class và chỉ giữ native handle; nó không giữ `NativeBuffer` hoặc một inner-class reference trỏ về owner. `AtomicLong.getAndSet(0)` giúp cleanup chỉ lấy handle một lần nếu `close()` và Cleaner race với nhau.

### 7.3. Các quy tắc quan trọng khi dùng Cleaner

- Cleaning action không được giữ strong reference tới object đã đăng ký. Nếu giữ, object không bao giờ trở thành phantom reachable và action tự động không chạy.
- Tránh lambda hoặc inner class vô tình capture `this`.
- Cleaning action nên ngắn, không block và không chờ tài nguyên vô hạn; một action bị block có thể làm chậm các action khác trên cùng Cleaner.
- Dùng state riêng để cleanup native resource, không đọc field của object đã trở nên unreachable.
- Cho phép cleanup chỉ chạy một lần và xử lý race giữa `close()` tường minh với cleanup tự động.
- Không dựa vào Cleaner khi process shutdown hoặc `System.exit`; không có bảo đảm mọi cleaning action sẽ hoàn tất.
- Exception từ cleaning action không phải kênh báo lỗi đáng tin cậy cho caller.

### 7.4. Cleaner không thay thế try-with-resources

Caller biết resource không còn cần thiết tại cuối block thì phải gọi `close()` ngay. Cleaner chỉ xử lý trường hợp caller quên hoặc object bị bỏ rơi. Đối với file, socket, transaction hoặc database connection, đợi object phantom reachable có thể làm cạn pool/resource trước khi cleanup chạy.

## 8. `PhantomReference` và `ReferenceQueue`

### 8.1. Khi nào cần API mức thấp?

`PhantomReference` cho phép một hệ thống quản lý reference queue nhận thông báo khi referent đã phantom reachable. Khác với weak reference, `PhantomReference.get()` luôn trả về `null`; code không thể lấy lại object để gọi method cleanup trên nó.

Thay vào đó, ứng dụng giữ một cleanup state độc lập trong phantom-reference wrapper. Khi reference được enqueue, worker đọc state và giải phóng native resource.

### 8.2. Mô hình khái niệm

```mermaid
flowchart TD
    A[Object va native handle state] --> B[PhantomReference duoc dang ky]
    B --> C[Object tro nen phantom reachable]
    C --> D[ReferenceQueue nhan reference]
    D --> E[Cleanup worker lay state doc lap]
    E --> F[Release native resource]
    F --> G[Remove reference khoi registry]
```

Worker phải giữ phantom reference trong một registry mạnh cho đến khi nó được enqueue; nếu wrapper reference bị GC trước, ứng dụng sẽ mất khả năng nhận notification. Cleanup state không được giữ referent.

### 8.3. Cleaner thường là lựa chọn đơn giản hơn

`Cleaner` đóng gói việc quản lý phantom references, queue và cleanup thread. Chỉ dùng `PhantomReference` trực tiếp khi cần kiểm soát queue, scheduling, batching hoặc lifecycle đặc biệt mà Cleaner không đáp ứng.

Dù dùng API nào, cleanup tự động vẫn là fallback không xác định thời gian. Resource cần được đóng ngay nên dùng `AutoCloseable`.

## 9. `Reference.reachabilityFence()` trong code dùng native resource

Một object có thể bị xem là không còn reachable sớm hơn vị trí cuối cùng mà lập trình viên nghĩ là nó được dùng, do compiler tối ưu liveness. Khi một method đang dùng native handle được quản lý bởi Cleaner, cần bảo đảm owner object vẫn reachable cho đến khi thao tác native kết thúc.

`Reference.reachabilityFence(obj)` tạo một điểm bảo đảm object vẫn strongly reachable ít nhất đến vị trí gọi fence:

```java
import java.lang.ref.Reference;

final class NativeBuffer {
    private final long handle;

    void process() {
        try {
            NativeApi.process(handle);
        } finally {
            Reference.reachabilityFence(this);
        }
    }
}
```

Đây là ví dụ khái niệm cho class dùng Cleaner quản lý `handle`. Fence phải đặt sau thao tác cuối cùng có thể sử dụng native resource. Nó không đóng resource, không thay thế `close()` và không làm object sống vô thời hạn.

Chỉ dùng `reachabilityFence` khi có một vấn đề reachability/lifetime cụ thể trong thiết kế native resource; không cần thêm vào mọi method Java.

## 10. Chọn cơ chế theo loại resource

| Tình huống | Cơ chế chính | Vai trò của cleanup tự động |
|---|---|---|
| File, socket, stream, JDBC connection | `AutoCloseable` và try-with-resources | Không nên chờ GC để đóng |
| Lock, transaction hoặc session có scope rõ | API `close`/`commit`/`rollback` tường minh | Cleaner không thay thế transaction semantics |
| Native handle được wrapper Java sở hữu | `close()` tường minh; có thể thêm Cleaner fallback | Cleaner giải phóng nếu caller quên close |
| Native memory hoặc buffer do thư viện quản lý | API ownership rõ ràng, `close()`; Cleaner nếu phù hợp | Cần tránh double free và giữ referent trong cleanup action |
| Hệ thống cleanup cần queue/scheduling riêng | `PhantomReference` + `ReferenceQueue` | Worker quản lý lifecycle độc lập |
| Object không sở hữu resource ngoài heap | Không cần finalizer | GC tự thu hồi object memory |

## 11. Lộ trình di trú một class đang override `finalize()`

Giả sử class cũ sở hữu native handle và hiện chỉ giải phóng trong `finalize()`.

### Bước 1: Xác định ownership

- Resource nào được class tạo hoặc nhận từ caller?
- Class có quyền sở hữu và giải phóng resource không?
- Có nhiều wrapper cùng giữ một handle không?
- Handle có thể được đóng từ nhiều thread không?
- Sau khi đóng, method nào phải bị từ chối?

### Bước 2: Tách cleanup state khỏi object

Tạo một state object độc lập giữ native handle và thao tác release. State phải có semantics chống double close và không tham chiếu ngược về owner nếu dùng Cleaner.

### Bước 3: Thêm `close()` và implement `AutoCloseable`

Chuyển phần cleanup cần thiết sang `close()`. Xác định hành vi khi gọi nhiều lần, khi close lỗi và khi method khác đang sử dụng resource.

### Bước 4: Cập nhật caller sang try-with-resources

```java
try (NativeBuffer buffer = NativeBuffer.allocate(size)) {
    buffer.write(data);
    buffer.flush();
}
```

Rà soát mọi đường thoát: return, exception, timeout, cancellation và shutdown. Nếu resource sống lâu hơn một method, ownership cần được chuyển rõ ràng cho component quản lý lifecycle dài hơn.

### Bước 5: Thêm Cleaner chỉ khi cần fallback

Nếu class quản lý native memory/handle và việc caller quên close có thể gây leak nghiêm trọng, thêm Cleaner với state độc lập. Không dùng Cleaner để thay thế `close()` trong code bình thường.

### Bước 6: Xóa finalizer và API liên quan

Sau khi caller đã chuyển sang cleanup tường minh, xóa `finalize()` override, lời gọi `super.finalize()` và các lệnh `System.runFinalization()`/`Runtime.runFinalization()` không còn cần thiết. Kiểm tra dependency hoặc subclass bên ngoài có override finalizer hay không.

### Bước 7: Chạy test với finalization disabled

Chạy unit, integration, load và shutdown tests trên JDK hỗ trợ:

```bash
java --finalization=disabled -jar application.jar
```

Nếu test chỉ pass khi finalization enabled, tìm đường cleanup còn thiếu. Không đưa thay đổi vào production trước khi xác minh resource count và memory behavior.

## 12. Tìm finalizer trong source và dependency

### 12.1. Rà soát source

Tìm các dấu hiệu:

- `protected void finalize()` hoặc `public void finalize()`.
- `@Override` kết hợp method tên `finalize`.
- `super.finalize()`.
- `System.runFinalization()` và `Runtime.runFinalization()`.
- `MemoryMXBean.getObjectPendingFinalizationCount()`.
- Class wrapper native/file/socket có cleanup chỉ xuất hiện trong finalizer.

Không chỉ tìm trong code ứng dụng. Kiểm tra thư viện nội bộ, dependency, subclass và plugin.

### 12.2. Compiler warnings

Biên dịch với cảnh báo deprecation/removal:

```bash
javac -Xlint:deprecation -Xlint:removal -d out src/**/*.java
```

Cú pháp glob cần điều chỉnh theo shell/build tool. Với Maven/Gradle, cấu hình compiler arguments cho đúng module và test source.

### 12.3. `jdeprscan`

`jdeprscan` có thể quét class/JAR để tìm việc sử dụng API deprecated, bao gồm API deprecated for removal:

```bash
jdeprscan --release 27 --for-removal --class-path "lib/*" application.jar
```

Lệnh minh họa dùng JDK 27 và cần điều chỉnh class path theo artifact thực tế. Công cụ chỉ phát hiện tham chiếu bytecode tới API mà nó nhận diện; nó không chứng minh cleanup lifecycle đúng và có thể không phát hiện finalizer được tạo động hoặc code native thực hiện cleanup.

### 12.4. Kiểm tra dependency

- Xem source hoặc bytecode của thư viện sở hữu resource.
- Kiểm tra release notes của thư viện khi nâng JDK.
- Tìm finalizer bị deprecated/removal trong API JDK.
- Thay dependency cũ nếu finalizer là cách duy nhất để giải phóng resource và không có bản sửa.
- Test hành vi khi finalization bị tắt, không chỉ kiểm tra compile warnings.

## 13. Quan sát finalization trong runtime

### 13.1. Pending finalization count

`MemoryMXBean.getObjectPendingFinalizationCount()` từng được dùng để quan sát số object đang chờ finalization. API này cũng bị deprecated for removal từ JDK 18. Có thể gặp nó trong công cụ giám sát cũ; không nên xây metric mới phụ thuộc vào nó.

### 13.2. GC log và JFR

GC log/JFR có thể giúp liên hệ GC activity, allocation và latency, nhưng không nên giả định mọi JDK đều có cùng event hoặc cùng trường chuyên biệt cho finalizer. Kiểm tra event metadata của JDK đang chạy và dùng công cụ phù hợp.

Nếu nghi ngờ finalization queue ùn tắc:

- Quan sát resource count như file descriptor, socket, native handle.
- Xem heap occupancy và object retention.
- Lấy thread dump để kiểm tra thread finalizer/cleanup có bị block hay không; tên thread phụ thuộc implementation.
- Chạy test với finalization disabled để phát hiện phụ thuộc.
- Chuyển cleanup sang close/try-with-resources rồi so sánh resource count qua workload tương đương.

## 14. Các lỗi migration thường gặp

### 14.1. Chuyển finalizer sang Cleaner nhưng vẫn không đóng tường minh

Cleaner vẫn phụ thuộc object trở nên phantom reachable và action được xử lý sau đó. Resource có thể bị giữ lâu. Hãy cung cấp `close()` và dùng try-with-resources.

### 14.2. Cleaning action giữ `this`

Nếu lambda hoặc inner class capture object được đăng ký, Cleaner giữ một đường strong reference tới referent. Object không trở nên phantom reachable và cleanup tự động không chạy.

Tách cleanup state thành static nested class hoặc object độc lập không giữ owner.

### 14.3. Double close hoặc double free

Caller gọi `close()` đồng thời Cleaner chạy fallback có thể giải phóng cùng handle hai lần nếu state không được đồng bộ. Dùng atomic state/ownership transfer và kiểm thử race.

### 14.4. Cleanup action block hoặc throw

Một action chờ I/O hoặc lock có thể làm các action khác trên Cleaner bị trì hoãn. Exception từ action không được truyền như exception của caller. Giữ action ngắn, có giới hạn và tránh phụ thuộc vào dịch vụ khác.

### 14.5. Dựa vào shutdown để cleanup

Không có bảo đảm mọi finalizer/Cleaner action sẽ chạy khi JVM thoát hoặc process bị kill. Shutdown hook cũng không thay thế lifecycle cleanup cho resource theo request. Đóng resource ngay tại owner scope.

### 14.6. Giữ `super.finalize()` sau khi migration

Nếu subclass chỉ gọi `super.finalize()` mà không còn logic cleanup, nó vẫn phụ thuộc API deprecated. Sau khi xác minh không cần finalization, xóa override và lời gọi super.

## 15. Quy trình migration theo phiên bản JDK

1. **Xác định baseline JDK:** ghi JDK vendor/version hiện tại và các version đích.
2. **Quét source:** tìm mọi `finalize()` override, `super.finalize()`, runFinalization và pending-finalization metrics.
3. **Quét dependency:** dùng compiler warning, `jdeprscan` và release notes của thư viện.
4. **Lập danh sách resource:** file, socket, connection, native handle, direct/native memory và ownership của từng loại.
5. **Thiết kế lifecycle tường minh:** `close()`/`AutoCloseable`, try-with-resources và trạng thái closed/idempotent.
6. **Thêm fallback có kiểm soát:** chỉ dùng Cleaner/PhantomReference nếu class sở hữu native resource cần safety net.
7. **Loại bỏ finalizer:** xóa override và API finalization không cần thiết sau khi caller đã di trú.
8. **Chạy với finalization disabled:** test trên JDK 18+ bằng `--finalization=disabled`.
9. **Đo resource behavior:** file descriptor, socket, native memory, buffer pool, thread và heap trước/sau workload.
10. **Kiểm tra JDK đích:** xem API còn tồn tại không, warning/removal status thay đổi ra sao và class-specific finalizer nào đã bị loại bỏ.
11. **Triển khai theo giai đoạn:** test, staging, canary rồi production; giữ metric phát hiện resource leak.
12. **Ghi lại ownership contract:** tài liệu hóa ai mở, ai đóng, ai sở hữu fallback và hành vi khi close lỗi.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `finalize()` chạy ngay khi object ra khỏi scope | Nó chỉ có thể được gọi sau khi object trở nên unreachable và GC xử lý; không có thời điểm bảo đảm |
| `System.gc()` bảo đảm finalizer chạy | Đây chỉ là yêu cầu GC best-effort, không phải bảo đảm cleanup |
| Finalizer giống destructor C++ | Java finalization bất đồng bộ, không xác định thời gian và có thể bị tắt/loại bỏ |
| Finalizer được gọi nhiều lần nếu object resurrection | JVM gọi finalizer tối đa một lần cho object |
| Exception trong finalizer được caller nhận | Exception bị bỏ qua theo contract finalization |
| JDK 18 đã xóa `Object.finalize()` | JDK 18 deprecated for removal; API vẫn còn trong JDK 27 |
| JDK 27 đã loại bỏ toàn bộ finalization | JDK 27 loại bỏ `ThreadPoolExecutor.finalize()` cụ thể; `Object.finalize()` vẫn còn |
| Cleaner bảo đảm cleanup đúng lúc | Cleaner chạy sau phantom reachability; thời điểm không xác định |
| Cleaner thay thế try-with-resources | Cleaner chỉ là fallback; `close()` tường minh mới giải phóng đúng scope |
| `PhantomReference.get()` trả object để cleanup | `get()` luôn trả `null`; cần cleanup state độc lập |
| `reachabilityFence()` đóng resource | Nó chỉ giữ object reachable đến điểm fence, không giải phóng tài nguyên |
| Finalization disabled tự động gọi `close()` | Tắt finalization nghĩa là finalizer không được gọi; ứng dụng phải có cleanup path riêng |

## 17. Tự kiểm tra sau bài học

1. Finalization được thiết kế để giải quyết vấn đề gì và vì sao nó không phù hợp làm lifecycle chính?
2. Phân biệt object unreachable, pending finalization và object đã được thu hồi.
3. Vì sao finalizer có thể làm tăng heap retention và resource exhaustion?
4. Resurrection là gì? Vì sao finalizer không được gọi lần thứ hai sau khi object được phục hồi rồi trở nên unreachable?
5. Finalizer exception được xử lý thế nào và ảnh hưởng ra sao tới observability?
6. JDK 9 và JDK 18 khác nhau ở mốc deprecated/deprecated for removal như thế nào?
7. Ở JDK 27, `Object.finalize()` còn không? `ThreadPoolExecutor.finalize()` đã thay đổi thế nào?
8. `--finalization=disabled` dùng để kiểm tra điều gì?
9. Vì sao `AutoCloseable` và try-with-resources phù hợp hơn cho file/socket/connection?
10. Vì sao Cleaner action không được giữ reference tới object được đăng ký?
11. Khi nào nên dùng Cleaner và khi nào nên dùng PhantomReference trực tiếp?
12. `Reference.reachabilityFence()` giải quyết vấn đề nào trong code dùng native handle?
13. Dùng `jdeprscan` và compiler warnings để phát hiện dependency finalization ra sao?
14. Những metric resource nào cần theo dõi khi chạy test với finalization disabled?

## Tài liệu tham khảo

- [JEP 421: Deprecate Finalization for Removal](https://openjdk.org/jeps/421)
- [Java SE 27 API: `Object.finalize()`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html#finalize())
- [Java SE 27 API: `AutoCloseable`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/AutoCloseable.html)
- [Java SE 27 API: `Cleaner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ref/Cleaner.html)
- [Java SE 27 API: `PhantomReference`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ref/PhantomReference.html)
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
- [Oracle JDK 18 Release Notes: JEP 421](https://www.oracle.com/java/technologies/javase/18-relnote-issues.html)

## Ghi nhớ

Finalization từng là cơ chế dự phòng để cleanup object sau khi nó trở nên unreachable, nhưng thời điểm chạy không xác định, có thể làm object sống lâu hơn, gây block/deadlock, bỏ qua exception và cho phép resurrection. `Object.finalize()` bị deprecated từ JDK 9 và deprecated for removal từ JDK 18; JDK 18 thêm `--finalization=disabled` để kiểm thử. Tại JDK 27, `Object.finalize()` vẫn còn và finalization vẫn enabled by default, nhưng `ThreadPoolExecutor.finalize()` cụ thể đã bị loại bỏ. Không dự đoán một release xóa toàn bộ nếu chưa có công bố. Hãy chuyển resource sang `AutoCloseable`/`try-with-resources` để đóng tường minh; chỉ dùng Cleaner hoặc PhantomReference làm fallback cho native resource với cleanup state độc lập, không capture referent và có chống double free. Quét source/dependency, chạy test với finalization disabled, đo file descriptor/native memory và xác minh lifecycle trên JDK đích trước khi triển khai.
