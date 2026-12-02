# Thay truy cập field, array và thao tác atomic bằng VarHandle

## 1. Mục tiêu, phạm vi và trạng thái Java hiện hành

Trong chương **Cảnh báo `sun.misc.Unsafe`** của module `JAVA_VERSION_JAVA24`, bài này tập trung vào một công việc thực tế: **thay truy cập field, array và cập nhật nguyên tử đang dùng `sun.misc.Unsafe` bằng `java.lang.invoke.VarHandle`** mà không làm sai ngữ nghĩa đa luồng.

Sau bài học, bạn có thể:

1. Nhận biết các lời gọi memory-access của `sun.misc.Unsafe` và cảnh báo runtime từ Java 24.
2. Tạo VarHandle cho **instance field**, **static field**, **array element**, hiểu tọa độ và kiểu dữ liệu cần truyền.
3. Chọn đúng `get`/`set`, `getVolatile`/`setVolatile`, `getAcquire`/`setRelease`, CAS, `getAndAdd`, `getAndSet`.
4. Giữ tính nguyên tử và **memory ordering** khi chuyển thuật toán concurrency.
5. Chạy được ví dụ Java 24 chỉ dùng API chuẩn, thử nhiều threads và kiểm tra `deny` trong CI.
6. Phân biệt VarHandle trên Java heap với **Foreign Function & Memory API** cho off-heap.

> **Trạng thái tháng 11/2026:** JEP 471 đánh dấu các memory-access methods trong `sun.misc.Unsafe` là **deprecated for removal từ JDK 23**. JEP 498 khiến **JDK 24** phát cảnh báo lúc runtime khi lần đầu sử dụng nhóm method này. Theo tài liệu **JDK 27**, `sun.misc.Unsafe` **chưa bị xóa toàn bộ** nhưng các memory-access methods vẫn **không được hỗ trợ và có kế hoạch loại bỏ**. Flag `--sun-misc-unsafe-memory-access` có các mode `allow|warn|debug|deny`, **mặc định `warn`** trong JDK 24–27. Không đưa ra ngày loại bỏ giả định. **VarHandle là API Java SE chuẩn từ JDK 9 (JEP 193)** và vẫn được hỗ trợ; **FFM API chuẩn từ JDK 22 (JEP 454)** dành cho native/off-heap memory.

Java 24 là non-LTS đã qua chu kỳ cập nhật thông thường. Khi triển khai thực tế, sử dụng bản JDK còn được nhà cung cấp hỗ trợ (chẳng hạn JDK 25 LTS) và thử nghiệm trên chính runtime đó. Cơ chế cảnh báo Unsafe **không phải preview feature**, không có lý do bật `--enable-preview`; API VarHandle nằm trong `java.base`, không phải module incubator.

## 2. Vì sao phải rời bỏ sun.misc.Unsafe?

Code Java cũ có thể lấy một **byte offset** của field, sau đó đọc/ghi trực tiếp theo offset:

```java
// Chỉ minh họa kiểu mã legacy, không phải code nên viết mới.
// Giả sử biến 'unsafe' là một sun.misc.Unsafe đã lấy từ nơi khác.
long offset = unsafe.objectFieldOffset(
        Account.class.getDeclaredField("balance"));
int x = unsafe.getIntVolatile(account, offset);
boolean updated = unsafe.compareAndSwapInt(
        account, offset, x, x + 1);
```

Những rủi ro:

- Caller tự quản lý offset, primitive type, layout object, bounds và memory ordering.
- Khi layout/field bị thay đổi, offset không phải hợp đồng Java SE ổn định.
- Nhiều method có khả năng phá các ràng buộc mà JVM áp dụng đối với một field hoặc bộ nhớ cụ thể.
- Một số thư viện phụ thuộc `Unsafe` qua reflection, nên **source code ứng dụng không import `Unsafe` vẫn có warning**.
- Phương thức deprecated-for-removal có thể bị xóa về sau, khiến runtime/library không còn hoạt động.

**VarHandle** là một tham chiếu có kiểu tới một biến hoặc tập biến được định vị theo tọa độ (instance, static, array). Nó hỗ trợ nhiều *access modes*, JVM kiểm tra quyền tạo handle và loại biến, thay vì yêu cầu caller tính offset byte.

Việc `VarHandle` đủ an toàn theo API **không đồng nghĩa mọi thuật toán CAS dùng nó đều tự động đúng**: bạn vẫn phải xác định happens-before, ABA, retry, overflow và các invariants của ứng dụng.

## 3. Cảnh báo JEP 498 và các chế độ dòng lệnh

JDK 24 bổ sung tùy chọn launcher:

```text
--sun-misc-unsafe-memory-access=allow
--sun-misc-unsafe-memory-access=warn
--sun-misc-unsafe-memory-access=debug
--sun-misc-unsafe-memory-access=deny
```

| Chế độ | Hành vi theo tài liệu `java` của JDK 24/27 | Khi nên dùng |
|---|---|---|
| **`warn`** | Vẫn cho phép gọi memory-access methods; cảnh báo lần đầu, **tối đa một warning** | Mặc định để nhận biết vấn đề |
| **`debug`** | Vẫn cho phép gọi, kèm **warning và stack trace ở mỗi lần** | Phân tích caller / dependency trong staging |
| **`deny`** | Những lời gọi được áp dụng bị từ chối bằng **`UnsupportedOperationException`** | Kiểm thử CI/integration, phát hiện phụ thuộc chưa migrate |
| **`allow`** | Không phát warning nhưng vẫn cho phép legacy methods | Biện pháp **tạm thời** nếu vendor chưa có bản thay thế |

Ví dụ:

```bash
java --sun-misc-unsafe-memory-access=debug -jar app.jar
java --sun-misc-unsafe-memory-access=deny  -jar app.jar
java --sun-misc-unsafe-memory-access=warn  -jar app.jar
```

Một số điều cần phân biệt:

- `javac` có thể cảnh báo source dùng internal/deprecated API; **JEP 498 là cảnh báo lúc chạy**, khi method liên quan thực sự được gọi.
- `warn` không liệt kê mọi caller. Để tìm các lời gọi trong thư viện, dùng `debug`.
- Thành công ở `deny` trên một lần smoke test **không chứng minh mọi nhánh lazy/plugin đều an toàn**; phải chạy đủ workload.
- `--add-opens` nhằm cấu hình reflective access trong module system; **không giải quyết** cảnh báo JEP 498. `--enable-preview` cũng không giải quyết.
- Không dùng `allow` làm lời giải lâu dài, vì nó chỉ **che warning**, không thay thế unsupported APIs.

Các cờ trên **không cấm mọi method có trong class `Unsafe`**; phạm vi JEP 498 là nhóm **memory-access methods** mà thay thế bằng VarHandle/FFM. Đừng giả định mọi lời gọi `Unsafe` khác đều gây warning giống nhau.

## 4. Mô hình VarHandle: variable type, coordinates, access modes

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
```

VarHandle có một **variable type** (`int`, `long`, `String`, ...), một danh sách **coordinate types** định vị chính xác biến và các **access modes**.

| Nơi chứa biến | Factory | Coordinates khi gọi | Ví dụ |
|---|---|---|---|
| Instance field `int value` | `lookup.findVarHandle(Owner.class, "value", int.class)` | `Owner` instance | `(int) VH.get(owner)` |
| Static field `static int total` | `lookup.findStaticVarHandle(Owner.class, "total", int.class)` | **Không có receiver** | `(int) VH.getVolatile()` |
| Mảng `int[]` | `MethodHandles.arrayElementVarHandle(int[].class)` | `int[]`, `int index` | `(int) VH.get(array, 2)` |
| Mảng `String[]` | `MethodHandles.arrayElementVarHandle(String[].class)` | `String[]`, `int index` | `(String) VH.get(array, 0)` |

**Không dùng `baseOffset + index * scale` để truy cập mảng qua VarHandle**: tham số thứ hai là **index theo phần tử**, không phải byte offset.

VarHandle methods là **signature-polymorphic**; kiểu receiver, index, giá trị và kiểu trả về được kiểm tra tại call site. Dùng sai có thể gây `WrongMethodTypeException` hoặc `ClassCastException`. Hãy cast cụ thể kết quả khi cần:

```java
int v = (int) VH.get(owner);
VH.set(owner, 42);
boolean success = VH.compareAndSet(owner, 42, 43);
```

Đoạn trên là minh họa trong method đã có đúng `VH` và `owner`; trên static handle bạn **không truyền** `owner`. Factory kiểm tra access permissions tại lúc tìm field. VarHandle nên lưu `static final` để reuse thay vì lookup liên tục.

## 5. Ánh xạ Unsafe sang API chuẩn

| Tình huống legacy | Thay bằng | Chú ý khi chuyển |
|---|---|---|
| `objectFieldOffset` + `getInt(obj, offset)` | `findVarHandle` + `get(obj)` | Không tính/sử dụng offset nữa |
| `putInt(obj, offset, value)` | `set(obj, value)` | Plain write, **không tự tạo happens-before** |
| `getIntVolatile` / `putIntVolatile` | `getVolatile` / `setVolatile` | Giữ ngữ nghĩa volatile |
| `putOrderedInt` (lazy-set) | `setRelease` | Xem giao thức release/acquire của reader |
| `compareAndSwapInt` / `compareAndSetInt` | `compareAndSet` | CAS trả `boolean`, atomic |
| `getAndAddInt` | `getAndAdd` | Trả **giá trị cũ**, không phải mới |
| `getAndSetInt`, `getAndSetObject` | `getAndSet` | Atomic exchange, trả old value |
| `staticFieldOffset`, `staticFieldBase` | `findStaticVarHandle` | Static field **không có receiver coordinate** |
| `arrayBaseOffset` + `arrayIndexScale` + `getInt` | `arrayElementVarHandle(int[].class)` + `get(array, index)` | Dùng element index, kiểm tra bounds |
| CAS vào phần tử của `int[]` qua offset | `arrayElementVarHandle(...).compareAndSet(array, i, old, next)` | Atomic đúng phần tử i |
| Native pointer + `allocateMemory/freeMemory` + load/store | FFM `Arena`/`MemorySegment`/`ValueLayout` | **Không** dùng field/array VarHandle như native pointer |

Bảng này chỉ định hướng thay thế, **không** bảo đảm mọi method Unsafe có một đối ứng hoàn toàn giống hệt. Phải xét đúng kiểu field, memory ordering và lifecycle, đặc biệt nếu thuật toán cũ phối hợp nhiều địa chỉ hoặc fences.

## 6. Instance field và final field

Ví dụ hoàn chỉnh `IntCell.java`:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class IntCell {
    private int value;

    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup()
                    .findVarHandle(IntCell.class, "value", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public int plainRead() {
        return (int) VALUE.get(this);
    }

    public void plainWrite(int next) {
        VALUE.set(this, next);
    }

    public int volatileRead() {
        return (int) VALUE.getVolatile(this);
    }

    public void volatileWrite(int next) {
        VALUE.setVolatile(this, next);
    }

    public int incrementAndGet() {
        return (int) VALUE.getAndAdd(this, 1) + 1;
    }

    public boolean cas(int expected, int updated) {
        return VALUE.compareAndSet(this, expected, updated);
    }
}
```

`MethodHandles.lookup()` trong chính `IntCell` có quyền truy cập `private int value`. Tuy nhiên **không nên trộn plain và volatile access tùy tiện** trên cùng biến giữa các threads: chọn protocol cụ thể. Nếu chỉ cần một counter, `AtomicInteger` là lựa chọn cấp cao thường dễ hiểu hơn.

VarHandle không phá được `final`: nếu field là `private final int id`, handle có thể **đọc**, nhưng `set`, CAS và atomic update trên field này **không được hỗ trợ**, thường ném `UnsupportedOperationException` khi gọi. Khi mã legacy dùng Unsafe để sửa final fields, phải **thiết kế lại mô hình dữ liệu/serialization** chứ không đổi tên method.

## 7. Static field: tìm handle khác instance field

Với field `static`, sử dụng **`findStaticVarHandle`**. Không truyền object base/receiver:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class SharedTotals {
    private static int total;

    private static final VarHandle TOTAL;

    static {
        try {
            TOTAL = MethodHandles.lookup()
                    .findStaticVarHandle(
                            SharedTotals.class, "total", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public static int incrementAndGet() {
        return (int) TOTAL.getAndAdd(1) + 1;
    }

    public static int current() {
        return (int) TOTAL.getVolatile();
    }
}
```

So sánh tọa độ:

```text
Instance: COUNT.get(obj) / COUNT.getAndAdd(obj, 1)
Static:   TOTAL.get()   / TOTAL.getAndAdd(1)
Array:    SLOT.get(arr, index)
```

Điều này thay trực tiếp ý tưởng `staticFieldOffset` và `staticFieldBase` của Unsafe mà **không phải giữ byte offset/base object**. Với một biến đếm static thông thường, `static final AtomicInteger TOTAL` còn đơn giản hơn và rất đáng cân nhắc.

## 8. Array element: dùng chỉ số phần tử, không dùng byte offset

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class ArrayVarHandleExample {
    public static void main(String[] args) {
        VarHandle element =
                MethodHandles.arrayElementVarHandle(int[].class);
        int[] values = {5, 8, 12};

        int old = (int) element.getAndAdd(values, 1, 5);
        boolean changed =
                element.compareAndSet(values, 2, 12, 20);

        System.out.println(old); // 8
        System.out.println(changed); // true
        System.out.println((int) element.getVolatile(values, 1)); // 13
    }
}
```

Điểm quan trọng:

- Hai coordinates là **`int[]` và `int index`**; index bằng 1 nghĩa là `values[1]`, không phải byte offset `base + scale`.
- `getAndAdd` trả **giá trị cũ**; giá trị sau đó ở `values[1]` là 13.
- CAS trên `values[2]` chỉ thành công nếu giá trị witness **bằng 12**.
- API kiểm tra chỉ số. Truy cập ngoài phạm vi gây `ArrayIndexOutOfBoundsException`, không được mặc định bỏ qua.
- `values[i]++` tự nó **không phải atomic** khi nhiều threads cùng tăng một ô.

**Reference arrays** cũng có VarHandle:

```java
VarHandle names =
        MethodHandles.arrayElementVarHandle(String[].class);

String original = new String("pending");
String[] values = {original};

boolean ok = names.compareAndSet(
        values, 0, original, "done"); // true
```

CAS trên reference dùng **reference identity** (`==`), không dùng `equals()`:

```java
String[] values = {new String("pending")};
boolean changed = names.compareAndSet(
        values, 0, new String("pending"), "done");
// false: nội dung giống nhưng hai String objects khác nhau.
```

Hai đoạn này là **trích đoạn trong method**, giả sử `names` đã được tạo như trên. Với data có value-based equality, cần thiết kế cấu trúc/concurrency protocol thích hợp thay vì coi CAS trên reference sẽ gọi `equals()`.

Nếu muốn byte-array/ByteBuffer **view** sang kiểu `int[]` hay `long[]`, dùng `MethodHandles.byteArrayViewVarHandle` / `byteBufferViewVarHandle` và chỉ định `ByteOrder`. **Coordinate thứ hai là byte offset**, không phải element index; có **alignment restrictions** cho một số access modes. Không nhầm hai nhóm factory.

## 9. Atomic operations: CAS không giống đọc-ghi thường

### Compare-and-set (CAS)

```java
boolean success =
        COUNT.compareAndSet(counter, expected, updated);
```

CAS cập nhật một biến **nguyên tử** nếu giá trị đang đọc bằng `expected`. Đừng viết:

```java
// Sai trong môi trường có update cạnh tranh:
if ((int) COUNT.get(counter) == expected) {
    COUNT.set(counter, updated);
}
```

Giữa `get` và `set`, thread khác có thể thay giá trị; đây là **check-then-act race**.

### Get-and-add / get-and-set

```java
int previous = (int) COUNT.getAndAdd(counter, 3);
int removed = (int) COUNT.getAndSet(counter, 0);
```

Cả hai đều là **atomic read-modify-write**; trả **giá trị cũ**. Nếu `getAndAdd` trả 4 và cộng thêm 3, giá trị mới là 7. Nếu logic sử dụng counter làm sequence number, phải kiểm tra **integer overflow** và giới hạn ring buffer.

Một atomic update trên một field **không đồng nghĩa hai field của cùng object được cập nhật atomically như transaction**.

### Compare-and-exchange

```java
int witness = (int) COUNT.compareAndExchange(
        counter, expected, updated);
```

`compareAndExchange` trả **giá trị witness** quan sát được. Khi witness bằng `expected`, cập nhật diễn ra. Nó khác `compareAndSet`, vốn trả boolean.

### Weak CAS có thể thất bại giả

```java
int seen;
do {
    seen = (int) COUNT.getVolatile(counter);
} while (!COUNT.weakCompareAndSet(
        counter, seen, seen + 1));
```

`weakCompareAndSet` có thể trả `false` **dù expected đúng** (*spurious failure*). Chỉ dùng khi thuật toán đã tính đến retry, contention, starvation. Với trường hợp cộng một số đơn giản, **`getAndAdd` thường dễ dùng và dễ kiểm tra hơn**.

Không gọi `getAndAdd` trên kiểu `boolean` hay `Object`: numeric atomic update chỉ hỗ trợ những variable types phù hợp. Với một abstraction động, có thể kiểm tra `vh.isAccessModeSupported(...)`; với code tĩnh, hãy chọn đúng kiểu và method ngay từ đầu.

## 10. Chương trình đầy đủ Java 24: field, static, array và multi-thread

Tạo file **`VarHandleMigration24.java`**:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class VarHandleMigration24 {

    private int counter;
    private static int globalCounter;

    private static final VarHandle COUNT;
    private static final VarHandle GLOBAL;
    private static final VarHandle SLOT;

    static {
        try {
            MethodHandles.Lookup lookup = MethodHandles.lookup();
            COUNT = lookup.findVarHandle(
                    VarHandleMigration24.class, "counter", int.class);
            GLOBAL = lookup.findStaticVarHandle(
                    VarHandleMigration24.class, "globalCounter", int.class);
            SLOT = MethodHandles.arrayElementVarHandle(int[].class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        VarHandleMigration24 one = new VarHandleMigration24();

        // 1. Instance field
        COUNT.set(one, 1);
        int before = (int) COUNT.getAndAdd(one, 4); // 1 -> 5
        boolean cas = COUNT.compareAndSet(one, 5, 6);
        int witness = (int) COUNT.compareAndExchange(one, 6, 7);

        if (before != 1 || !cas || witness != 6
                || (int) COUNT.getVolatile(one) != 7) {
            throw new AssertionError("Instance field mismatch");
        }

        // 2. Static field (không truyền receiver)
        GLOBAL.setVolatile(10);
        int oldGlobal = (int) GLOBAL.getAndAdd(2);
        if (oldGlobal != 10 || (int) GLOBAL.getVolatile() != 12) {
            throw new AssertionError("Static field mismatch");
        }

        // 3. Array element (truyền array và element index)
        int[] slots = {5, 8};
        int oldSlot = (int) SLOT.getAndAdd(slots, 0, 3);
        boolean slotCas = SLOT.compareAndSet(slots, 1, 8, 9);

        if (oldSlot != 5 || !slotCas
                || (int) SLOT.getVolatile(slots, 0) != 8
                || (int) SLOT.getVolatile(slots, 1) != 9) {
            throw new AssertionError("Array mismatch");
        }

        // 4. Nhiều threads tăng chung một biến.
        VarHandleMigration24 shared = new VarHandleMigration24();
        int workers = 4;
        int iterations = 10_000;
        Thread[] threads = new Thread[workers];

        for (int i = 0; i < workers; i++) {
            threads[i] = new Thread(() -> {
                for (int n = 0; n < iterations; n++) {
                    int old = (int) COUNT.getAndAdd(shared, 1);
                    // old được cast rõ ràng cho VarHandle call-site type.
                    if (old < 0) {
                        throw new AssertionError("Counter overflow");
                    }
                }
            }, "atomic-" + i);
            threads[i].start();
        }

        for (Thread thread : threads) {
            thread.join();
        }

        int actual = (int) COUNT.getVolatile(shared);
        if (actual != workers * iterations) {
            throw new AssertionError(
                    "Expected 40000 but was " + actual);
        }

        System.out.println("instance=7, global=12, slots=[8,9]");
        System.out.println("atomic counter=" + actual);
        System.out.println("All VarHandle checks passed");
    }
}
```

Biên dịch và chạy trên JDK 24:

```bash
java --version
javac --version
javac VarHandleMigration24.java
java VarHandleMigration24
```

Kết quả mong đợi:

```text
instance=7, global=12, slots=[8,9]
atomic counter=40000
All VarHandle checks passed
```

Không cần `--enable-preview`, `--add-opens`, `--add-exports` hoặc thêm module incubator. Cần nhớ `COUNT.getAndAdd` là một call-site type-returning `int`, vì vậy ví dụ **nhận và cast kết quả `(int)`** ngay cả khi chỉ muốn kiểm tra concurrency.

Hãy thử mode deny:

```bash
java --sun-misc-unsafe-memory-access=deny VarHandleMigration24
```

Chương trình chỉ dùng API chuẩn nên vẫn chạy. Trên một hệ thống thật, phải test thêm toàn bộ dependencies và nhánh runtime, không suy từ demo rằng tất cả ứng dụng đều không còn gọi Unsafe.

**Tại sao kết quả đa luồng phải chính xác?** Mỗi increment là một atomic RMW của đúng `COUNT`. Sau `Thread.join()`, main thread đã đồng bộ kết thúc worker. Lưu ý thứ tự chạy các threads và tốc độ **không được đảm bảo**, nhưng tổng cuối phải là `40_000` khi đủ các increments hoàn thành.

## 11. Memory ordering: giữ nguyên quan hệ đồng bộ

VarHandle có nhiều access modes với semantics khác nhau:

| Nhóm | Đọc | Ghi | Ý nghĩa |
|---|---|---|---|
| **Plain** | `get` | `set` | Không có ordering riêng giữa threads |
| **Opaque** | `getOpaque` | `setOpaque` | Có coherence/atomicity cho biến nhưng ràng buộc ordering yếu |
| **Acquire/Release** | `getAcquire` | `setRelease` | Hỗ trợ đồng bộ publish rồi consume theo protocol |
| **Volatile** | `getVolatile` | `setVolatile` | Ngữ nghĩa tương tự volatile; mạnh hơn |
| **Atomic RMW** | CAS, `getAndAdd`, `getAndSet` | Cập nhật nguyên tử; có biến thể Acquire/Release | Atomicity và ordering đều cần xét |

Một migration nguy hiểm là chuyển `Unsafe.getIntVolatile` sang `vh.get`, hoặc `Unsafe.putOrderedInt` sang `vh.set`: chương trình có thể qua unit tests một thread nhưng **mất visibility/happens-before trong môi trường cạnh tranh**.

### Publication bằng release và acquire

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class Publication {
    private int payload;
    private boolean ready;

    private static final VarHandle READY;
    static {
        try {
            READY = MethodHandles.lookup()
                    .findVarHandle(Publication.class, "ready", boolean.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    // Demo với một writer, không viết thêm payload sau khi publish.
    public void publish(int value) {
        payload = value;
        READY.setRelease(this, true);
    }

    // Demo với một reader, chờ cho đến khi thấy ready=true.
    public int await() {
        while (!(boolean) READY.getAcquire(this)) {
            Thread.onSpinWait();
        }
        return payload;
    }
}
```

Cặp `setRelease` và `getAcquire` dùng để truyền thông tin từ writer đến reader theo thứ tự đúng: writer viết `payload` trước khi publish, reader chỉ đọc sau khi quan sát `ready=true` qua acquire-load. Ví dụ **không có writer tiếp tục sửa payload** sau đó. Với nhiều writer/cycle cần protocol phức tạp hơn.

**Không nên triển khai busy-wait một cách mặc định**: `Thread.onSpinWait` vẫn có thể tiêu tốn CPU, đặc biệt khi chờ lâu. Khi bài toán không yêu cầu lock-free protocol cấp thấp, ưu tiên `CountDownLatch`, `BlockingQueue`, `CompletableFuture`, `synchronized` hoặc `Lock`.

Các sai lầm dễ gặp:

- Dùng `get` + `set` thay CAS làm mất updates.
- Dùng `set` thay `setRelease` khi reader cần `getAcquire`.
- Giả định atomic counter làm mọi field của object thành transaction nguyên tử.
- Dùng `weakCompareAndSetPlain` nhưng không retry khi thất bại giả.
- Trộn direct field writes, plain accesses và volatile accesses trên cùng biến mà không có protocol nhất quán.

## 12. Private field lookup, modules và giới hạn của `final`

`MethodHandles.Lookup` kiểm tra quyền tại **thời điểm tạo handle**. Trong chính class định nghĩa private field, `MethodHandles.lookup()` có đủ quyền để gọi `findVarHandle` như ví dụ ở mục 6.

Khi một framework thực sự được cấp quyền truy cập private field của một class khác, nó có thể sử dụng `MethodHandles.privateLookupIn`:

```java
// Minh họa trong một method có class Owner thích hợp:
MethodHandles.Lookup caller = MethodHandles.lookup();

MethodHandles.Lookup ownerLookup =
        MethodHandles.privateLookupIn(Owner.class, caller);

VarHandle value = ownerLookup.findVarHandle(
        Owner.class, "value", int.class);
```

Điều này **không vượt qua Java access control**. Nếu field không accessible hoặc package thuộc named module chưa được mở phù hợp với module của caller, lookup có thể ném `IllegalAccessException`. Trên ứng dụng modular:

- Tốt nhất tạo VarHandle **trong chính class sở hữu field** hoặc cung cấp public API đúng thiết kế.
- Nếu framework bắt buộc cần private lookup, khai báo `opens` một package cụ thể cho module framework hoặc cấu hình quyền có kiểm soát.
- Không mặc định mở toàn bộ JDK internals bằng `--add-opens` để giữ cơ chế Unsafe cũ.
- Không coi `privateLookupIn` cho phép ghi `final` fields; các update modes không được hỗ trợ trên field `final`.

VarHandle không phải phương tiện để thay đổi bất biến `record`, `final` fields hoặc object headers. Nếu serializer/framework từng dùng Unsafe để ghi vào fields bất biến, hãy chuyển sang constructor, factory, builder hoặc serialization contract được hỗ trợ.

## 13. Đọc/ghi off-heap: FFM thay vì field VarHandle

Nếu mã legacy cấp phát memory bằng địa chỉ:

```java
// Legacy pseudo-code, KHÔNG khuyến nghị dùng tiếp:
long address = unsafe.allocateMemory(4096);
unsafe.putInt(address, 123);
// ... freeMemory(address) ...
```

thì `findVarHandle(SomeClass.class, ...)` **không phải phép thay thế**. Với dữ liệu native/off-heap, Java hiện hành hỗ trợ **Foreign Function & Memory API** (FFM), chuẩn từ **Java 22 — JEP 454**.

Ví dụ file **`NativeMemoryDemo.java`** trên JDK 24:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class NativeMemoryDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment memory =
                    arena.allocate(ValueLayout.JAVA_INT);

            memory.set(ValueLayout.JAVA_INT, 0, 123);
            int value = memory.get(ValueLayout.JAVA_INT, 0);
            System.out.println(value); // 123
        } // Arena đóng, native memory được thu hồi.
    }
}
```

FFM cung cấp **lifetime, bounds, layout, alignment và access checks**. Với cấu trúc bộ nhớ phức tạp, `MemoryLayout` có thể tạo VarHandle theo layout; đó là **trường hợp dùng VarHandle cho một memory layout được mô tả an toàn**, khác với việc lấy raw `long address` làm coordinate.

Bảng chọn giải pháp:

| Nhu cầu | API nên cân nhắc |
|---|---|
| Truy cập field Java thường | Cú pháp field trực tiếp; VarHandle khi thật sự cần mode đặc biệt |
| Bộ đếm độc lập | `AtomicInteger`, `AtomicLong`, `LongAdder` |
| CAS trên field | VarHandle `compareAndSet` |
| Atomic update array element | `arrayElementVarHandle`, `AtomicIntegerArray` |
| Byte buffer với endianness, đọc/ghi nhiều byte | `ByteBuffer` hoặc `byteArrayViewVarHandle` / `byteBufferViewVarHandle` |
| Native/off-heap allocation và access | `Arena`, `MemorySegment`, `ValueLayout` (FFM) |
| Coordination giữa nhiều threads | `synchronized`, `Lock`, `BlockingQueue`, `CountDownLatch` khi phù hợp |

**View VarHandle từ `byte[]`/`ByteBuffer` nhận byte offset**, có thể có alignment restrictions đối với atomic modes. Không nhầm với **element index** của `arrayElementVarHandle` và cũng không suy rằng mọi vị trí memory đều hỗ trợ CAS.

## 14. Quy trình migration cho dự án và dependencies

### Bước 1 — Tìm các lời gọi Unsafe

Tìm trong source của ứng dụng, cấu hình và những dependencies có thể thay:

```text
sun.misc.Unsafe
jdk.internal.misc.Unsafe
objectFieldOffset
staticFieldOffset
arrayBaseOffset
arrayIndexScale
getIntVolatile
putOrderedInt
compareAndSwapInt
compareAndSetInt
getAndAddInt
getObjectVolatile
```

`jdk.internal.misc.Unsafe` là API nội bộ khác, **không được coi là một API thay thế hợp lệ**. Việc chuyển từ `sun.misc.Unsafe` sang `jdk.internal.misc.Unsafe` chỉ đổi rủi ro sang một dạng internal API khác.

Có thể dùng `jdeps` như một lớp kiểm tra tĩnh:

```bash
jdeps --jdk-internals app.jar
```

Cần kiểm tra cả các JAR libraries thực sự triển khai. `jdeps` không thể tìm hết reflection, lazy code, native calls và bytecode sinh động. Nó **không thay thế** runtime diagnostics.

### Bước 2 — Kích hoạt các code paths trong staging

```bash
java --sun-misc-unsafe-memory-access=debug \
     -jar app.jar
```

Chạy startup, HTTP/API routes, database drivers, serializers, cache/messaging, error paths, background jobs và shutdown. Ghi nhận stack traces để tìm dependency/caller. `debug` có thể tạo **nhiều logs và ảnh hưởng hiệu năng**, không nên bật lâu dài trên production.

### Bước 3 — Chuyển code và nâng thư viện

- Với code tự quản lý: lập mapping **method cũ → VarHandle/Atomic/FFM → ordering → test case**.
- Với thư viện: cập nhật phiên bản được vendor công bố tương thích JDK mới, đồng thời kiểm tra các thay đổi hiệu năng/khả năng native.
- Không sửa JVM internals hoặc repackage module để lách warning.
- Nếu chưa nâng được thư viện, `allow` có thể làm giảm noise **tạm thời** sau khi chấp nhận rủi ro, nhưng phải có thời hạn và kế hoạch thay thế.
- Tránh fallback im lặng: thất bại trong VarHandle lookup không nên tự đổi về Unsafe mà không quan sát.

### Bước 4 — Kiểm thử fail-fast

```bash
java --sun-misc-unsafe-memory-access=deny \
     -jar app.jar
```

Trên JDK 24–27, nếu code path gọi method thuộc diện bị deny, JVM ném `UnsupportedOperationException`. Nếu ứng dụng pass trên workload đã thử, ghi nhận **phiên bản JDK/vendor, các nhánh chạy, libraries và test coverage**; đừng tuyên bố mọi code path đều đã sạch.

**Không bật `deny` trực tiếp trên production còn legacy libraries** trước khi kiểm tra vì có thể làm ngừng ứng dụng.

### Bước 5 — Kiểm tra semantics, tải và hiệu năng

| Đối tượng kiểm thử | Trường hợp cần bao phủ |
|---|---|
| Instance field | Các kiểu primitive/reference, private lookup, null receiver, final fields |
| Static field | Không receiver coordinate, đúng class initialization |
| Array | Index đầu/cuối, out-of-bounds, null, kiểu primitive/reference |
| Atomic operations | `getAndAdd`, CAS, get-and-set, compare-and-exchange |
| CAS contention | Nhiều threads, retry của weak CAS, ABA/identity nếu thuật toán có |
| Visibility | Volatile, release/acquire, không trộn plain access sai protocol |
| Library | Startup, lazy path, serializer/IO, custom class loaders và plugin |
| JDK versions | JDK 24 để hiểu warning và JDK còn được hỗ trợ để triển khai |
| Performance | JMH/JCStress hoặc benchmark load thật với warm-up và repeated runs |

Đừng lấy một lần `System.nanoTime` làm bằng chứng VarHandle “nhanh bằng” hoặc “nhanh hơn” Unsafe. Hãy đo **đúng workload và CPU/JDK**, so throughput, latency, contention, CPU và GC. Trong Java HotSpot, VarHandle có thể được tối ưu tốt, nhưng tối ưu hóa không làm cho thuật toán dùng memory ordering sai trở nên đúng.

## 15. Lỗi và hiểu nhầm thường gặp

| Triệu chứng / phát biểu | Nguyên nhân | Cách giải quyết |
|---|---|---|
| Cảnh báo Unsafe dù source không import | Library/agent vẫn gọi memory-access methods | Dùng `debug` tìm stack trace, cập nhật dependency |
| `deny` làm app ném `UnsupportedOperationException` | Code path còn dùng method bị cấm | Xác định caller, migrate/thay thư viện |
| Bật `--enable-preview` mà warning vẫn xuất hiện | Sai cơ chế; VarHandle là API Java SE chuẩn | Không cần preview |
| Thêm `--add-opens` nhưng warning vẫn còn | Mở module không loại bỏ lời gọi Unsafe | Chuyển sang API chuẩn |
| `NoSuchFieldException` từ `findVarHandle` | Sai tên field hoặc variable type | Kiểm tra class khai báo, tên và `int.class` vs `long.class` |
| `IllegalAccessException` từ lookup | Caller thiếu quyền private/module | Dùng lookup hợp lệ, `opens` có mục đích |
| `WrongMethodTypeException` | Truyền sai coordinates hoặc kiểu return/value | Xem `coordinateTypes` và `varType`, cast đúng |
| CAS hai `String` cùng nội dung luôn fail | CAS so **reference identity** chứ không `equals` | Chọn object identity đúng protocol |
| Dùng `get` + `set` thay CAS làm mất increments | Check-then-act race | Dùng RMW atomically |
| `getAndAdd` trả giá trị cũ | Đây là API semantics, không phải lỗi | Cộng thêm 1 nếu muốn increment-and-get |
| `getAndAdd` trên kiểu `boolean`/`Object` lỗi | Numeric mode không hỗ trợ kiểu đó | Dùng đúng variable type/mode |
| Dùng `set` thay `setRelease` | Mất publish/consume ordering | Bảo toàn acquire/release protocol |
| Không thể cập nhật field `final` | VarHandle tôn trọng finality | Thiết kế lại construction/serialization |
| Dùng offset bytes cho `arrayElementVarHandle` | Nhầm Unsafe layout với index của array | Dùng `vh.get(array, index)` |
| View VarHandle lỗi alignment | Byte offset/byte order không phù hợp | Căn chỉnh dữ liệu hoặc dùng ByteBuffer API |
| Chạy trên JDK24 nhưng nâng JDK mới lỗi | Code vẫn phụ thuộc unsupported API hoặc JDK vendor khác | Build/test trên JDK target, bỏ Unsafe |

## 16. Bài tập, câu hỏi và checklist

### Bài tập

1. Với `Account { private int balance; }`, viết `VarHandle` và ba method `readVolatile`, `deposit` bằng `getAndAdd` và `compareAndSet` để trừ tiền có điều kiện. **Vì sao một CAS trên balance chưa tự bảo vệ mọi invariant nghiệp vụ?**
2. Với `static int total`, viết `findStaticVarHandle` và giải thích vì sao `getAndAdd(1)` không nhận receiver.
3. Với `int[] counts={5,8,12}`, tăng nguyên tử `counts[1]` lên 13 và CAS `counts[2]` từ 12 thành 20. Vì sao không cần `arrayBaseOffset`/`arrayIndexScale`?
4. Chạy `VarHandleMigration24` trên JDK 24 hoặc JDK đích. Thử tăng số threads và iterations; `atomic counter` phải bằng tích nào? Thử chuyển sang `get` + `set` và quan sát lost updates **có thể** xảy ra.
5. Thử `Publication` với một writer và một reader. Vì sao phải giữ `setRelease`/`getAcquire` và không cho writer tiếp tục sửa payload sau khi publish?
6. Dùng `debug` trên ứng dụng có dependency legacy. Thu **method và stack trace** còn gọi Unsafe, rồi tìm bản nâng dependency và thử `deny`.
7. Tạo VarHandle cho `private final int id`. Mode nào dùng được? Tại sao `set`/CAS không được hỗ trợ?
8. Viết phiên bản FFM `Arena`/`MemorySegment` cho một trường hợp cấp phát native 4 bytes; so với `Unsafe.allocateMemory` về bounds và lifetime.
9. Lập checklist CI để đảm bảo library mới không tái đưa lời gọi Unsafe vào startup, serialization, database, error paths và shutdown.

### Checklist

- [ ] Biết JEP 471/JDK 23 deprecated-for-removal và JEP 498/JDK 24 phát runtime warning; không tuyên bố đã xóa ở JDK 27.
- [ ] Biết `allow`, `warn`, `debug`, `deny` và hiểu `deny` chỉ được xác minh cho các code paths đã chạy.
- [ ] Tạo được `findVarHandle` cho instance field và `findStaticVarHandle` cho static field.
- [ ] Tạo được `arrayElementVarHandle` và biết coordinate là **array và element index**.
- [ ] Phân biệt `get`/`set`, opaque, acquire/release và volatile.
- [ ] Dùng CAS, compare-and-exchange, get-and-add/get-and-set đúng atomic semantics.
- [ ] Biết `getAndAdd` trả old value, weak CAS có thể fail giả.
- [ ] Không dùng VarHandle như cách vượt quyền private/module hoặc sửa final fields.
- [ ] Không sao chép byte offset Unsafe sang VarHandle array coordinates.
- [ ] Biết dùng FFM cho native/off-heap memory.
- [ ] Đã kiểm thử nhiều threads, dependencies và JDK target bằng `deny` có kiểm soát.
- [ ] Ưu tiên API cấp cao khi không thật sự cần low-level handle.

## Tài liệu chính thức và còn hiệu lực

1. [OpenJDK — JEP 471: Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471) — trạng thái từ JDK 23, thay thế bằng API chuẩn.
2. [OpenJDK — JEP 498: Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) — warning JDK 24 và các chế độ quản lý.
3. [OpenJDK — JEP 193: Variable Handles](https://openjdk.org/jeps/193) — VarHandle chuẩn từ JDK 9.
4. [Oracle JDK 24 — `VarHandle`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/VarHandle.html) — access modes, coordinates, atomicity và ordering.
5. [Oracle JDK 24 — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html) — field lookup và access checking.
6. [Oracle JDK 24 — `MethodHandles`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/MethodHandles.html) — array element/view handles và privateLookupIn.
7. [Oracle JDK 24 — The `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html) — `--sun-misc-unsafe-memory-access=allow|warn|debug|deny`.
8. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — JEP 498.
9. [Oracle JDK 27 — Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html) — lộ trình loại bỏ Unsafe, các API chuẩn thay thế.
10. [Oracle JDK 27 — `VarHandle`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — trạng thái API hiện hành.
11. [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM chuẩn từ JDK 22.
12. [Oracle JDK 24 — `MemorySegment`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/foreign/MemorySegment.html) — lifetime, bounds và memory layouts.
13. [Oracle JDK 24 — `AtomicInteger`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html) — giải pháp đơn giản cho counter atomic.
14. [Oracle JDK 27 — The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — còn hỗ trợ option và mặc định `warn`.
