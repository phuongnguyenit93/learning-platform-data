# Kiểm chứng VarHandle, Arena và giới hạn truy cập bộ nhớ

Bài thực hành này kết hợp `VarHandle` với Foreign Function and Memory API (FFM) để đọc, ghi và cập nhật một vùng nhớ native có kiểm soát. Bạn sẽ tạo một `VarHandle` cho lane `int`, cấp phát `MemorySegment` với alignment phù hợp, so sánh các access mode plain, acquire/release, volatile và atomic, sau đó kiểm tra ranh giới thread, bounds và lifetime do `Arena` quản lý.

Mục tiêu là quan sát các bảo đảm mà API thực sự cung cấp. `Arena.ofShared()` cho phép nhiều thread truy cập cùng segment, nhưng không tự đồng bộ các lần đọc/ghi. `VarHandle.getAndAdd()` thực hiện cập nhật nguyên tử, trong khi cặp `setRelease()`/`getAcquire()` dùng để công bố dữ liệu theo thứ tự bộ nhớ. Alignment, bounds và lifetime là những điều kiện độc lập; một access chỉ hợp lệ khi thỏa tất cả.

**Phiên bản API:** `VarHandle` là API chính thức từ Java 9. FFM API, gồm `MemorySegment`, `Arena` và `ValueLayout`, trở thành API chính thức từ Java 22 theo JEP 454. Bài thực hành dùng các API ổn định trên JDK 27, không cần `--enable-preview` và không dùng tên API FFM cũ từ các bản incubator.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

1. Tạo `VarHandle` từ `ValueLayout.JAVA_INT` và truy cập segment bằng tọa độ `(MemorySegment, long)`.
2. Cấp phát native memory có alignment 4 byte và xác minh access ở các offset hợp lệ.
3. Phân biệt plain, acquire, release, volatile và atomic read-modify-write.
4. Chọn `Arena.ofConfined()` cho bộ nhớ chỉ dùng trên owner thread và `Arena.ofShared()` cho bộ nhớ được chia sẻ.
5. Nhận biết `WrongThreadException`, `IllegalStateException`, `IndexOutOfBoundsException` và `UnsupportedOperationException` trong các tình huống cụ thể.
6. Tránh data race, truy cập ngoài bounds và sử dụng segment sau khi arena đã đóng.

## 2. Kiến thức cần dùng

### MemorySegment và ValueLayout

`MemorySegment` biểu diễn một vùng nhớ liên tục, có thể nằm trong Java heap hoặc ngoài heap. Segment có ba ràng buộc quan trọng:

- **Spatial bounds:** mỗi access phải nằm trọn trong vùng nhớ của segment.
- **Temporal bounds:** scope của segment phải còn sống; khi arena đóng, segment được cấp phát từ arena đó không còn truy cập được.
- **Thread confinement:** segment native chỉ được truy cập từ những thread được arena cho phép.

`ValueLayout.JAVA_INT` mô tả một giá trị Java `int`, có kích thước 4 byte và alignment tự nhiên 4 byte. `Arena.allocate(8, 4)` tạo segment native 8 byte với địa chỉ bắt đầu được căn chỉnh theo bội số 4. Vì vậy, các offset `0` và `4` phù hợp với `JAVA_INT`; offset `1` không phù hợp.

### Tạo VarHandle cho MemorySegment

```java
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

static final VarHandle INT = ValueLayout.JAVA_INT.varHandle();
```

VarHandle này có kiểu biến `int` và hai tọa độ `(MemorySegment, long)`. Tọa độ `long` là offset theo byte tính từ đầu segment:

```java
INT.set(segment, 0L, 42);
int value = (int) INT.get(segment, 0L);
```

VarHandle được tạo từ layout kiểm tra alignment theo layout đó. Đối với `JAVA_INT`, mỗi địa chỉ truy cập phải thỏa alignment 4 byte. Atomic access chỉ được bảo đảm tại địa chỉ đã căn chỉnh.

### Arena và vòng đời native memory

| Arena | Thread được truy cập segment | Lifetime | Có thể đóng tường minh |
| --- | --- | --- | --- |
| `Arena.ofConfined()` | Chỉ owner thread tạo arena | Từ lúc tạo đến khi `close()` | Có, owner thread |
| `Arena.ofShared()` | Mọi thread | Từ lúc tạo đến khi `close()` | Có, mọi thread |
| `Arena.ofAuto()` | Mọi thread | Do garbage collector quản lý | Không |
| `Arena.global()` | Mọi thread | Không giới hạn | Không |

Bài thực hành dùng confined và shared arena để kiểm tra hai trường hợp phổ biến. `ofAuto()` và global arena không phù hợp với các bước cần chủ động kiểm tra thời điểm giải phóng bộ nhớ.

## 3. So sánh các access mode

VarHandle cung cấp nhiều access mode. Chúng khác nhau ở thứ tự bộ nhớ và tính nguyên tử:

| Nhóm | Phương thức | Bảo đảm chính | Dùng khi |
| --- | --- | --- | --- |
| Plain | `get()`, `set()` | Không tạo thứ tự quan sát giữa các thread. Với `int`, mỗi lần đọc/ghi plain là bitwise atomic, nhưng không có bảo đảm visibility/happens-before | Truy cập đơn luồng hoặc dữ liệu đã được đồng bộ bằng cơ chế khác |
| Acquire/Release | `getAcquire()`, `setRelease()` | Release đặt các thao tác trước nó trước lần ghi; acquire đặt các thao tác sau nó sau lần đọc. Cặp tương ứng có thể công bố dữ liệu | Producer ghi dữ liệu rồi công bố trạng thái; consumer đợi trạng thái rồi đọc dữ liệu |
| Volatile | `getVolatile()`, `setVolatile()` | Có memory semantics như đọc/ghi biến `volatile`; các volatile access có thứ tự toàn phần với nhau | Cần visibility và thứ tự volatile mạnh hơn acquire/release |
| Atomic update | `compareAndSet()`, `getAndAdd()` | Cập nhật đọc-sửa-ghi là một thao tác nguyên tử; không bị mất cập nhật do các thread xen kẽ | Bộ đếm, cờ trạng thái và cập nhật giá trị dùng chung |

Plain `get()`/`set()` trên một `int` không làm cho biểu thức `get() + 1` rồi `set()` trở thành nguyên tử. Hai thread có thể cùng đọc một giá trị và ghi đè kết quả của nhau. Dùng `getAndAdd()` hoặc `compareAndSet()` cho thao tác read-modify-write.

`getAcquire()`/`setRelease()` cũng không thay thế atomic update. Chúng thiết lập thứ tự bộ nhớ cho cặp công bố/quan sát; nếu nhiều thread cùng cập nhật một bộ đếm, cần atomic operation hoặc lock.

## 4. Tạo project và chạy bài thực hành

Tạo file `VarHandleArenaLab.java` với nội dung ở phần tiếp theo. Dùng JDK 27 để biên dịch, nhưng đặt `--release 22` để chứng minh bài chỉ cần API FFM chính thức từ Java 22:

```shell
mkdir out
javac --release 22 -d out VarHandleArenaLab.java
java -cp out VarHandleArenaLab
```

Có thể thay `--release 22` bằng `--release 27` nếu dự án nhắm trực tiếp JDK 27. Không thêm `--enable-preview`: các API được sử dụng trong bài đều đã ổn định.

## 5. Chương trình thực hành hoàn chỉnh

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;
import java.lang.WrongThreadException;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class VarHandleArenaLab {

    // JAVA_INT có kích thước 4 byte và alignment 4 byte.
    private static final VarHandle INT = ValueLayout.JAVA_INT.varHandle();

    public static void main(String[] args) throws Exception {
        checkAlignedAccessAndBounds();
        checkConfinedArena();
        checkClosedSegment();
        checkReleaseAcquirePublication();
        checkAtomicUpdates();

        System.out.println("ALL CHECKS PASSED");
    }

    private static void checkAlignedAccessAndBounds() {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(8, Integer.BYTES);

            check(segment.byteSize() == 8, "segment size must be 8 bytes");
            check(ValueLayout.JAVA_INT.byteAlignment() == Integer.BYTES,
                    "JAVA_INT alignment must be 4 bytes");
            check(INT.isAccessModeSupported(VarHandle.AccessMode.GET_AND_ADD),
                    "aligned int handle must support getAndAdd");

            // Hai lane int tại offset 0 và 4.
            INT.set(segment, 0L, 10);
            INT.set(segment, 4L, 20);

            check((int) INT.get(segment, 0L) == 10, "first lane mismatch");
            check((int) INT.get(segment, 4L) == 20, "second lane mismatch");
            System.out.println("aligned plain access: PASS");

            // JAVA_INT yêu cầu địa chỉ truy cập chia hết cho 4.
            expect(IllegalStateException.class,
                    () -> { INT.get(segment, 1L); },
                    "misaligned offset");

            // Segment dài 8 byte; một int ở offset 8 nằm ngoài bounds.
            expect(IndexOutOfBoundsException.class,
                    () -> { INT.get(segment, 8L); },
                    "out-of-bounds offset");

            // Layout unaligned chỉ hỗ trợ get/set, không hỗ trợ atomic update.
            VarHandle unalignedInt = ValueLayout.JAVA_INT_UNALIGNED.varHandle();
            check(!unalignedInt.isAccessModeSupported(
                            VarHandle.AccessMode.GET_AND_ADD),
                    "unaligned int handle must not support getAndAdd");
            expect(UnsupportedOperationException.class,
                    () -> { unalignedInt.getAndAdd(segment, 0L, 1); },
                    "unaligned atomic update");
        }
    }

    private static void checkConfinedArena() throws Exception {
        // Executor được tạo bên ngoài arena để arena vẫn còn sống khi task chạy.
        try (ExecutorService executor = Executors.newSingleThreadExecutor()) {
            try (Arena arena = Arena.ofConfined()) {
                MemorySegment segment = arena.allocate(Integer.BYTES, Integer.BYTES);
                INT.set(segment, 0L, 7);

                Future<Integer> future = executor.submit(
                        () -> (int) INT.get(segment, 0L));

                try {
                    future.get(5, TimeUnit.SECONDS);
                    throw new AssertionError("expected WrongThreadException");
                } catch (ExecutionException exception) {
                    if (!(exception.getCause() instanceof WrongThreadException)) {
                        throw new AssertionError(
                                "unexpected worker exception", exception.getCause());
                    }
                    System.out.println(
                            "confined cross-thread access: WrongThreadException");
                }
            }
        }
    }

    private static void checkClosedSegment() {
        MemorySegment closedSegment = allocateThenClose();

        // Arena đã đóng khi allocateThenClose() trả về.
        expect(IllegalStateException.class,
                () -> { INT.get(closedSegment, 0L); },
                "closed segment access");
    }

    private static MemorySegment allocateThenClose() {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(Integer.BYTES, Integer.BYTES);
            INT.set(segment, 0L, 99);
            return segment;
        }
    }

    private static void checkReleaseAcquirePublication() throws Exception {
        try (Arena arena = Arena.ofShared();
             ExecutorService executor = Executors.newFixedThreadPool(2)) {

            // Offset 0: payload; offset 4: ready flag.
            MemorySegment segment = arena.allocate(8, Integer.BYTES);

            Future<Integer> reader = executor.submit(() -> {
                long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);

                while ((int) INT.getAcquire(segment, 4L) == 0) {
                    if (System.nanoTime() >= deadline) {
                        throw new AssertionError("publication timed out");
                    }
                    Thread.onSpinWait();
                }

                // Sau acquire đọc thấy ready=1, payload được công bố trước release.
                return (int) INT.get(segment, 0L);
            });

            Future<?> writer = executor.submit(() -> {
                INT.set(segment, 0L, 42);       // plain write payload
                INT.setRelease(segment, 4L, 1); // công bố payload
            });

            writer.get(5, TimeUnit.SECONDS);
            int observed = reader.get(6, TimeUnit.SECONDS);
            check(observed == 42, "acquire reader did not observe payload");
            System.out.println("release/acquire publication: PASS (42)");

            // Volatile access có thứ tự toàn phần với các volatile access khác.
            INT.setVolatile(segment, 4L, 2);
            check((int) INT.getVolatile(segment, 4L) == 2,
                    "volatile flag mismatch");
            System.out.println("volatile read/write: PASS");
        }
    }

    private static void checkAtomicUpdates() throws Exception {
        final int workers = 4;
        final int incrementsPerWorker = 10_000;

        try (Arena arena = Arena.ofShared();
             ExecutorService executor = Executors.newFixedThreadPool(workers)) {

            MemorySegment counter = arena.allocate(Integer.BYTES, Integer.BYTES);
            INT.set(counter, 0L, 0);

            List<Future<?>> tasks = new ArrayList<>();
            for (int worker = 0; worker < workers; worker++) {
                tasks.add(executor.submit(() -> {
                    for (int i = 0; i < incrementsPerWorker; i++) {
                        INT.getAndAdd(counter, 0L, 1);
                    }
                }));
            }

            for (Future<?> task : tasks) {
                task.get(10, TimeUnit.SECONDS);
            }

            int expected = workers * incrementsPerWorker;
            int actual = (int) INT.getVolatile(counter, 0L);
            check(actual == expected,
                    "atomic counter mismatch: expected " + expected + ", got " + actual);
            System.out.println("atomic getAndAdd: PASS (" + actual + ")");

            boolean changed = INT.compareAndSet(counter, 0L, expected, expected + 1);
            check(changed, "compareAndSet should replace the expected value");
            check((int) INT.getVolatile(counter, 0L) == expected + 1,
                    "compareAndSet result mismatch");
            System.out.println("compareAndSet: PASS");
        }
    }

    private static void expect(
            Class<? extends Throwable> expected,
            Runnable action,
            String label) {
        try {
            action.run();
        } catch (Throwable actual) {
            if (expected.isInstance(actual)) {
                System.out.println(label + ": " + actual.getClass().getSimpleName());
                return;
            }
            throw new AssertionError(
                    label + ": expected " + expected.getSimpleName()
                            + ", got " + actual.getClass().getSimpleName(),
                    actual);
        }
        throw new AssertionError(
                label + ": expected " + expected.getSimpleName() + " but no exception was thrown");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

## 6. Chạy và đối chiếu kết quả

Khi chạy thành công, output có dạng:

```text
aligned plain access: PASS
misaligned offset: IllegalStateException
out-of-bounds offset: IndexOutOfBoundsException
unaligned atomic update: UnsupportedOperationException
confined cross-thread access: WrongThreadException
closed segment access: IllegalStateException
release/acquire publication: PASS (42)
volatile read/write: PASS
atomic getAndAdd: PASS (40000)
compareAndSet: PASS
ALL CHECKS PASSED
```

Nếu một assertion thất bại, chương trình kết thúc bằng `AssertionError`. Nếu một exception khác xuất hiện ở vị trí kiểm tra, helper `expect()` sẽ báo sai loại exception thay vì coi đó là kết quả hợp lệ.

### Giải thích từng kết quả

| Kiểm tra | Kết quả mong đợi | Điều được xác minh |
| --- | --- | --- |
| Plain access ở offset 0 và 4 | Đọc lại 10 và 20 | Tọa độ VarHandle và byte offset đúng |
| Offset 1 với `JAVA_INT` | `IllegalStateException` | Địa chỉ truy cập không căn chỉnh theo alignment 4 byte |
| Offset 8 trong segment 8 byte | `IndexOutOfBoundsException` | Access 4 byte không nằm trọn trong segment |
| `getAndAdd` qua `JAVA_INT_UNALIGNED` | `UnsupportedOperationException` | Handle unaligned chỉ hỗ trợ plain `get`/`set` |
| Truy cập confined segment từ executor thread | `WrongThreadException` | Arena giới hạn segment cho owner thread |
| Truy cập sau `Arena.close()` | `IllegalStateException` | Scope đã hết hiệu lực và native memory đã được giải phóng |
| Release/acquire | Reader nhận payload `42` | Acquire quan sát flag release và thấy các thao tác trước release |
| Atomic counter | `40000` | Không mất cập nhật khi nhiều thread dùng `getAndAdd` |
| Compare-and-set | Giá trị tăng thêm một | Cập nhật chỉ thành công nếu giá trị hiện tại khớp expected value |

## 7. Phân tích alignment và atomic mode

Một VarHandle tạo từ memory layout có ba thuộc tính quan trọng:

- Carrier type `T`: kiểu Java mà handle đọc/ghi, ở đây là `int`.
- Alignment constraint `A`: `ValueLayout.JAVA_INT.byteAlignment()` bằng 4.
- Access size `S`: `ValueLayout.JAVA_INT.byteSize()` bằng 4.

Handle được xem là aligned khi `A >= S` và địa chỉ vật lý của lần truy cập cũng thỏa alignment. Với `JAVA_INT`, `A = S = 4`; `arena.allocate(8, 4)` bảo đảm base address chia hết cho 4, còn offset hợp lệ phải là bội số 4.

| Layout/địa chỉ | Plain get/set | Acquire/release/volatile | Atomic update |
| --- | --- | --- | --- |
| `JAVA_INT`, địa chỉ căn chỉnh 4 byte | Hỗ trợ | Hỗ trợ | Hỗ trợ cho `int` |
| `JAVA_INT`, offset không căn chỉnh | Access thất bại với `IllegalStateException` | Access thất bại | Access thất bại |
| `JAVA_INT_UNALIGNED` (alignment 1, size 4) | Hỗ trợ nhưng có thể word tearing | Không hỗ trợ | Không hỗ trợ; ném `UnsupportedOperationException` |

Không hạ alignment của layout xuống 1 chỉ để bỏ qua lỗi offset. Unaligned access có thể gây vấn đề hiệu năng/khả chuyển và không cung cấp atomic update. Nếu cấu trúc dữ liệu native yêu cầu `int` căn chỉnh, hãy sửa layout hoặc offset để biểu diễn đúng cấu trúc đó.

## 8. Plain, acquire/release, volatile và atomic trong tình huống thực tế

### Plain get/set

```java
INT.set(segment, 0L, 5);
int value = (int) INT.get(segment, 0L);
```

Plain mode không thiết lập quan hệ happens-before giữa các thread. Với `int`, một lần `get` hoặc `set` riêng lẻ là bitwise atomic, nhưng điều đó không bảo đảm thread khác nhìn thấy giá trị mới đúng lúc. Một phép tăng gồm `get` rồi `set` vẫn có thể mất cập nhật.

### Release/acquire để công bố dữ liệu

Producer ghi payload trước, sau đó dùng `setRelease()` để công bố flag. Consumer lặp `getAcquire()` cho đến khi thấy flag đã được công bố, rồi đọc payload. Khi acquire đọc giá trị được release ghi, các thao tác trước release được sắp xếp trước những thao tác sau acquire.

Acquire/release phù hợp cho mẫu publish/consume đơn giản. Nếu nhiều producer cùng sửa payload, cần thêm quyền sở hữu, lock hoặc atomic protocol phù hợp. Một cặp release/acquire không tự giải quyết mọi race condition.

### Volatile

`setVolatile()` và `getVolatile()` có semantics như thao tác trên biến `volatile`. Các volatile access được sắp thứ tự toàn phần với nhau. Đây là lựa chọn mạnh hơn acquire/release cho một số giao thức, nhưng không biến một chuỗi nhiều thao tác thành transaction nguyên tử.

### Atomic update

`getAndAdd()` thực hiện đọc, cộng và ghi trong một thao tác nguyên tử. `compareAndSet()` chỉ ghi giá trị mới nếu giá trị hiện tại bằng expected value. Các thao tác này giải quyết cập nhật cạnh tranh trên đúng một vị trí; chúng không tự bảo vệ nhiều trường có quan hệ bất biến với nhau.

Không trộn plain access với volatile/atomic access trên cùng biến dùng chung nếu không có thiết kế memory-ordering rõ ràng. Tài liệu VarHandle cảnh báo rằng trộn access mode có thể tạo ra kết quả khó suy luận theo Java Memory Model.

## 9. Confined và shared arena: chọn theo quyền sở hữu

### Khi nào dùng confined?

Chọn `Arena.ofConfined()` khi một thread tạo, sử dụng và đóng segment. Đây là mặc định tốt cho xử lý tuần tự hoặc một thao tác native có vòng đời ngắn:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(64, 8);
    // Chỉ owner thread truy cập segment tại đây.
}
```

Nếu một thread khác truy cập segment hoặc cố đóng confined arena, API ném `WrongThreadException`. Không chuyển confined segment sang executor hoặc callback chạy trên thread khác.

### Khi nào dùng shared?

Chọn `Arena.ofShared()` khi nhiều thread cần truy cập cùng segment. Shared arena không có owner thread và có thể được đóng bởi bất kỳ thread nào:

```java
try (Arena arena = Arena.ofShared()) {
    MemorySegment segment = arena.allocate(64, 8);
    // Có thể chuyển segment cho các worker thread.
    // Dùng VarHandle/lock để đồng bộ nội dung nếu các worker truy cập cùng vùng.
}
```

Shared chỉ bỏ giới hạn thread-confinement. Nó không cấp mutual exclusion, không tạo happens-before cho plain access và không ngăn data race. Khi nhiều worker cùng đọc/ghi một vùng, cần chọn access mode phù hợp hoặc chia segment thành các slice không chồng lấn.

### Đóng arena sau khi worker hoàn tất

Arena có lifetime hữu hạn phải được đóng sau khi mọi thao tác dùng segment đã hoàn tất. Trong chương trình mẫu, `ExecutorService` được khai báo sau `Arena` trong try-with-resources, vì vậy executor được đóng trước arena. Các `Future.get()` cũng xác nhận task đã hoàn tất trước khi thoát block.

Không đóng arena trong khi thread khác vẫn đang truy cập segment. Không giữ `MemorySegment` trong cache hoặc object sống lâu hơn arena sở hữu nó. Khi arena đóng, mọi segment thuộc scope đó trở nên không hợp lệ; lần truy cập sau sẽ ném `IllegalStateException`.

## 10. Các lỗi thường gặp và cách xử lý

| Exception | Nguyên nhân trong bài | Cách xử lý |
| --- | --- | --- |
| `WrongThreadException` | Thread không phải owner truy cập confined segment hoặc đóng confined arena | Dùng segment trên owner thread hoặc chuyển sang shared arena khi thực sự cần chia sẻ |
| `IllegalStateException` | Truy cập segment đã đóng; hoặc VarHandle access bị misaligned | Kiểm tra lifetime và `segment.address() + offset` theo alignment của layout |
| `IndexOutOfBoundsException` | Offset/size của access vượt spatial bounds | Kiểm tra `offset >= 0` và `offset <= segment.byteSize() - layout.byteSize()` |
| `UnsupportedOperationException` | Access mode không được handle hỗ trợ, ví dụ atomic update trên unaligned handle | Dùng layout aligned và địa chỉ truy cập được căn chỉnh |
| `IllegalArgumentException` | Layout hoặc tham số allocation không hợp lệ; direct MemorySegment access có alignment không tương thích | Kiểm tra layout, byte alignment và kích thước allocation |

Lưu ý rằng `MemorySegment.get(ValueLayout, offset)` và VarHandle memory access là hai cách gọi khác nhau. Direct segment access báo `IllegalArgumentException` khi layout alignment không tương thích; một VarHandle memory access bị misaligned báo `IllegalStateException`. Hãy đọc đúng loại access đang được sử dụng khi chẩn đoán.

## 11. Bài tập mở rộng

1. **Thay `int` bằng `long`:** tạo `ValueLayout.JAVA_LONG.varHandle()`, cấp phát 16 byte với alignment 8 và xác minh offset `0`/`8` hợp lệ. Kiểm tra atomic `getAndAdd` được hỗ trợ trên aligned long handle.
2. **So sánh layout unaligned:** dùng `JAVA_LONG_UNALIGNED` và xác minh `GET_AND_ADD` không được hỗ trợ. Giải thích vì sao `get`/`set` unaligned không đủ để làm bộ đếm thread-safe.
3. **So sánh acquire/release với volatile:** viết lại ví dụ publication bằng `setVolatile`/`getVolatile`, giữ nguyên payload và flag. Giải thích khác biệt về ordering guarantee.
4. **Dùng compare-and-set loop:** viết hàm tăng counter bằng `compareAndSet` thay cho `getAndAdd`; đo số lần retry khi có nhiều worker.
5. **Chia slice:** cấp phát một segment đủ lớn trong shared arena, tạo các slice không chồng lấn cho từng worker và dùng plain access trên từng slice riêng. Giải thích vì sao không có hai worker ghi cùng địa chỉ thì không có write-write race trên các lane đó.
6. **Kiểm tra close ownership:** thử đóng confined arena từ worker thread và xác nhận `WrongThreadException`; sau đó đóng trên owner thread và xác nhận segment hết hiệu lực.

## 12. Checklist hoàn thành

- [ ] Dùng `ValueLayout.JAVA_INT.varHandle()` với tọa độ `(MemorySegment, long)`.
- [ ] Cấp phát segment bằng `Arena.allocate(8, 4)` và truy cập tại offset 0/4.
- [ ] Quan sát lỗi alignment ở offset 1 và lỗi bounds ở offset 8.
- [ ] Xác minh unaligned handle không hỗ trợ `GET_AND_ADD`.
- [ ] Dùng plain access trong trường hợp đơn luồng.
- [ ] Dùng cặp `setRelease()`/`getAcquire()` để công bố payload.
- [ ] So sánh `setVolatile()`/`getVolatile()`.
- [ ] Dùng `getAndAdd()` và `compareAndSet()` cho atomic update.
- [ ] Dùng confined arena và xác nhận cross-thread access ném `WrongThreadException`.
- [ ] Dùng shared arena cho worker thread và chờ tất cả worker hoàn tất trước khi đóng.
- [ ] Truy cập segment sau khi arena đóng và xác nhận `IllegalStateException`.
- [ ] Không có plain data race trên vị trí được nhiều thread truy cập.

## Tài liệu tham khảo

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM API trở thành tính năng chính thức từ Java 22.
- [Arena (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html) — allocation, confined/shared arena, thread ownership và close semantics.
- [MemorySegment (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html) — spatial bounds, temporal bounds, alignment và VarHandle access.
- [ValueLayout (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html) — kích thước, alignment, `JAVA_INT`, `JAVA_INT_UNALIGNED` và `varHandle()`.
- [MemoryLayout (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemoryLayout.html) — layout path và các access mode được hỗ trợ bởi aligned/unaligned VarHandle.
- [VarHandle (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — plain, acquire/release, volatile, compare-and-set và atomic update modes; API có từ Java 9.
- [WrongThreadException (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/WrongThreadException.html) — exception báo thao tác được gọi từ thread không được phép.
- [Memory Segments and Arenas (Java SE 27 Guide)](https://docs.oracle.com/en/java/javase/27/core/memory-segments-and-arenas.html) — hướng dẫn vòng đời segment, confined/shared arena và truy cập native memory.
- [Memory Layouts and Structured Access (Java SE 27 Guide)](https://docs.oracle.com/en/java/javase/27/core/memory-layouts-and-structured-access.html) — cách dùng layout và VarHandle cho dữ liệu có cấu trúc.
