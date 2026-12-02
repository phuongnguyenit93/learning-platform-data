# Kiểm thử vượt biên, dùng sau đóng và truy cập sai luồng

Foreign Function & Memory API (FFM) cung cấp `MemorySegment` để truy cập vùng nhớ heap hoặc native theo một phạm vi có giới hạn. Mỗi thao tác đọc/ghi được kiểm tra theo ba điều kiện độc lập: địa chỉ phải nằm trong vùng nhớ được cấp, vòng đời của vùng nhớ phải còn hiệu lực, và thread hiện tại phải được phép truy cập segment đó.

Ba nhóm kiểm thử quan trọng tương ứng với ba điều kiện này:

- Truy cập vượt giới hạn không gian phải bị chặn bằng `IndexOutOfBoundsException`.
- Truy cập segment sau khi scope của nó đã hết hiệu lực phải bị chặn bằng `IllegalStateException`.
- Truy cập native segment thuộc confined arena từ thread khác owner phải bị chặn bằng `WrongThreadException`.

FFM API đã ổn định từ Java 22 theo JEP 454. Các ví dụ trong bài dùng `MemorySegment`, `Arena` và `ValueLayout` hiện hành trên JDK 22 trở lên, bao gồm Java 23 và JDK 27. Không cần `--enable-preview`; không dùng các tên API preview cũ như `MemorySession` hoặc `ResourceScope`.

## 1. Ba lớp bảo vệ của `MemorySegment`

Một `MemorySegment` mô tả một vùng nhớ liên tục với địa chỉ, kích thước và scope. API kiểm tra mỗi lần truy cập theo các thuộc tính sau:

| Thuộc tính | Câu hỏi kiểm tra | Exception khi vi phạm |
| --- | --- | --- |
| Spatial bounds | Offset và kích thước giá trị có nằm trong `byteSize()` không? | `IndexOutOfBoundsException` |
| Temporal bounds | Scope của segment còn sống không? | `IllegalStateException` |
| Thread accessibility | Thread hiện tại có được scope cho phép truy cập không? | `WrongThreadException` |
| Alignment | Địa chỉ tại offset có phù hợp alignment của `ValueLayout` không? | `IllegalArgumentException` |

Ba lớp đầu là trọng tâm của bài. Alignment cũng được kiểm tra độc lập; một offset có thể nằm trong giới hạn nhưng vẫn không phù hợp layout. Ví dụ, đọc `int` bằng `ValueLayout.JAVA_INT` tại offset `1` thường bị từ chối vì layout yêu cầu căn chỉnh 4 byte.

`MemorySegment` có thể là heap segment hoặc native segment:

- Heap segment thường được tạo bằng `MemorySegment.ofArray(...)` hoặc `MemorySegment.ofBuffer(...)`. Chúng có thể được truy cập từ mọi thread; lifetime gắn với backing object và được quản lý tự động.
- Native segment thường được cấp phát qua `Arena`. Scope của arena quyết định thời điểm vùng nhớ được giải phóng và thread nào có thể truy cập.

## 2. Kiểm thử truy cập vượt giới hạn

Offset của `MemorySegment.get(layout, offset)` và `set(layout, offset, value)` tính bằng byte. Nếu segment dài 8 byte và đọc một `int` (4 byte), offset hợp lệ là `0` hoặc `4`. Offset `8` đã nằm ngay sau vùng nhớ; offset âm cũng không hợp lệ.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class BoundsCheckDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(8, Long.BYTES);
            segment.set(ValueLayout.JAVA_INT, 0, 10);
            segment.set(ValueLayout.JAVA_INT, 4, 20);

            System.out.println(segment.get(ValueLayout.JAVA_INT, 0)); // 10
            System.out.println(segment.get(ValueLayout.JAVA_INT, 4)); // 20

            expectThrows(IndexOutOfBoundsException.class,
                    () -> segment.get(ValueLayout.JAVA_INT, 8));
            expectThrows(IndexOutOfBoundsException.class,
                    () -> segment.get(ValueLayout.JAVA_INT, -4));
        }
    }

    static void expectThrows(
            Class<? extends RuntimeException> expected,
            Runnable action) {
        try {
            action.run();
        } catch (RuntimeException actual) {
            if (expected.isInstance(actual)) {
                return;
            }
            throw new AssertionError(
                    "Expected " + expected.getSimpleName()
                            + " but got " + actual,
                    actual);
        }
        throw new AssertionError(
                "Expected " + expected.getSimpleName() + " but no exception was thrown");
    }
}
```

API kiểm tra điều kiện theo kích thước layout: offset phải không âm và không lớn hơn `segment.byteSize() - layout.byteSize()`. Cách kiểm tra bằng phép trừ tránh lỗi tràn số có thể xuất hiện nếu tự tính `offset + layout.byteSize()`.

### Kiểm tra slice có giới hạn nhỏ hơn

`asSlice(offset, size)` tạo segment mới dùng chung vùng nhớ với segment gốc, nhưng có giới hạn không gian chặt hơn. Slice không được truy cập vượt kích thước của chính nó, kể cả khi địa chỉ tương ứng vẫn nằm trong segment gốc.

Đoạn sau là phần thân của một phương thức kiểm thử và dùng lại helper `expectThrows` đã khai báo trong `BoundsCheckDemo`.

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment whole = arena.allocate(32, Long.BYTES);
    MemorySegment slice = whole.asSlice(8, 4);

    slice.set(ValueLayout.JAVA_INT, 0, 123);
    System.out.println(slice.get(ValueLayout.JAVA_INT, 0)); // 123

    // Slice chỉ dài 4 byte, nên offset 4 không đủ chỗ cho một int.
    expectThrows(IndexOutOfBoundsException.class,
            () -> slice.get(ValueLayout.JAVA_INT, 4));
}
```

Slice kế thừa scope và quyền truy cập thread từ segment gốc. Tạo slice không kéo dài lifetime và không cấp thêm quyền truy cập.

### Kiểm tra index và phép nhân kích thước

`getAtIndex(layout, index)` nhận logical index thay vì byte offset. Offset thực tế được tính bằng `index * layout.byteSize()`. Nếu index âm, phép nhân tràn hoặc vùng dữ liệu vượt segment, API ném `IndexOutOfBoundsException`.

Đoạn sau cũng dùng lại helper `expectThrows` từ ví dụ đầu tiên.

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment ints = arena.allocate(4L * Integer.BYTES, Integer.BYTES);
    ints.setAtIndex(ValueLayout.JAVA_INT, 0, 11);
    ints.setAtIndex(ValueLayout.JAVA_INT, 1, 22);

    System.out.println(ints.getAtIndex(ValueLayout.JAVA_INT, 1)); // 22

    expectThrows(IndexOutOfBoundsException.class,
            () -> ints.getAtIndex(ValueLayout.JAVA_INT, 4));
    expectThrows(IndexOutOfBoundsException.class,
            () -> ints.getAtIndex(ValueLayout.JAVA_INT, -1));
    expectThrows(IndexOutOfBoundsException.class,
            () -> ints.getAtIndex(ValueLayout.JAVA_INT, Long.MAX_VALUE));
}
```

Khi xử lý dữ liệu đầu vào không tin cậy, không nên tự tính offset bằng phép cộng rồi hy vọng phép đọc sẽ hợp lệ. Hãy kiểm tra offset, số phần tử và kích thước phần tử trước; vẫn để `MemorySegment` thực hiện kiểm tra cuối cùng tại thao tác truy cập.

## 3. Kiểm thử dùng segment sau khi `Arena` đóng

Native segment được cấp phát bởi một arena có lifetime hữu hạn. Khi arena đóng thành công, scope chuyển sang trạng thái không còn sống và mọi segment liên kết với scope đó đều mất hiệu lực. Dùng lại segment sau thời điểm này phải ném `IllegalStateException`.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class UseAfterCloseDemo {
    public static void main(String[] args) {
        MemorySegment escaped;

        try (Arena arena = Arena.ofConfined()) {
            escaped = arena.allocate(Integer.BYTES, Integer.BYTES);
            escaped.set(ValueLayout.JAVA_INT, 0, 42);

            if (!escaped.scope().isAlive()) {
                throw new AssertionError("Scope should still be alive");
            }
        } // arena đóng ở đây; native memory được giải phóng

        if (escaped.scope().isAlive()) {
            throw new AssertionError("Scope should be invalidated after close");
        }

        expectThrows(IllegalStateException.class,
                () -> escaped.get(ValueLayout.JAVA_INT, 0));
    }

    static void expectThrows(
            Class<? extends RuntimeException> expected,
            Runnable action) {
        try {
            action.run();
        } catch (RuntimeException actual) {
            if (expected.isInstance(actual)) {
                return;
            }
            throw new AssertionError("Unexpected exception: " + actual, actual);
        }
        throw new AssertionError("Expected " + expected.getSimpleName());
    }
}
```

`try-with-resources` bảo đảm `arena.close()` được gọi khi rời block, kể cả khi thân block ném exception. Ví dụ cố ý giữ tham chiếu `escaped` ra ngoài block chỉ để kiểm thử use-after-close. Trong mã ứng dụng, nên giới hạn việc dùng segment bên trong block sở hữu arena và không trả segment native ra ngoài nếu lifetime của nó không được truyền đạt rõ ràng.

`scope().isAlive()` hữu ích để quan sát lifetime trong chẩn đoán và kiểm thử. Không dùng một lần kiểm tra `isAlive()` để thay cho việc quản lý lifetime: một thread khác có thể đóng shared arena sau lần kiểm tra nhưng trước lần truy cập tiếp theo. Thao tác đọc/ghi vẫn phải được đặt trong giao thức sở hữu và đóng arena rõ ràng.

### Đóng arena hai lần

Explicit close không phải thao tác idempotent. Gọi `close()` lần thứ hai trên một confined/shared arena đã đóng sẽ ném `IllegalStateException`. Hành vi này giúp phát hiện lỗi quản lý ownership thay vì âm thầm che giấu việc đóng lặp.

```java
import java.lang.foreign.Arena;

public class DoubleCloseDemo {
    public static void main(String[] args) {
        Arena arena = Arena.ofConfined();
        arena.close();

        try {
            arena.close();
            throw new AssertionError("Second close should fail");
        } catch (IllegalStateException expected) {
            System.out.println("Second close was rejected");
        }
    }
}
```

Không dùng ví dụ đóng lặp làm cách quản lý tài nguyên thông thường. Mỗi arena có một chủ thể chịu trách nhiệm đóng đúng một lần; `try-with-resources` là cách đơn giản để thể hiện quy tắc đó.

## 4. Kiểm thử truy cập native segment từ sai thread

`Arena.ofConfined()` gắn arena với thread tạo ra nó. Native segment được cấp phát từ arena này chỉ có thể được truy cập bởi owner thread. Một thread khác gọi `get`, `set` hoặc thao tác segment bị hạn chế sẽ nhận `WrongThreadException`.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.util.concurrent.atomic.AtomicReference;

public class WrongThreadAccessDemo {
    public static void main(String[] args) throws InterruptedException {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(
                    Integer.BYTES, Integer.BYTES);
            segment.set(ValueLayout.JAVA_INT, 0, 7);

            AtomicReference<RuntimeException> failure = new AtomicReference<>();
            Thread worker = new Thread(() -> {
                try {
                    segment.get(ValueLayout.JAVA_INT, 0);
                } catch (RuntimeException ex) {
                    failure.set(ex);
                }
            }, "non-owner");

            if (segment.isAccessibleBy(worker)) {
                throw new AssertionError("Confined segment must reject worker thread");
            }

            worker.start();
            worker.join();

            if (!(failure.get() instanceof WrongThreadException)) {
                throw new AssertionError(
                        "Expected WrongThreadException but got " + failure.get());
            }
        }
    }
}
```

`WrongThreadException` là runtime exception trong `java.lang`. Nó khác với `IllegalStateException` dùng cho scope đã hết lifetime và khác với `IndexOutOfBoundsException` dùng cho offset vượt giới hạn.

Có thể kiểm tra trước quyền truy cập bằng `segment.isAccessibleBy(thread)`. Phương thức này hữu ích để chẩn đoán và viết assertion; nó không thay thế kiểm tra tại thao tác truy cập thực tế. Đừng thiết kế chương trình theo kiểu kiểm tra một lần rồi giả định quyền truy cập sẽ luôn còn nguyên, đặc biệt khi scope có thể bị đóng từ thread khác.

### Đóng confined arena từ sai thread

Quy tắc confinement áp dụng cả cho `Arena.close()`. Thread khác owner gọi `close()` trên confined arena sẽ nhận `WrongThreadException`; arena vẫn còn mở để owner thread đóng sau đó.

```java
try (Arena arena = Arena.ofConfined()) {
    AtomicReference<RuntimeException> failure = new AtomicReference<>();

    Thread closer = new Thread(() -> {
        try {
            arena.close();
        } catch (RuntimeException ex) {
            failure.set(ex);
        }
    });

    closer.start();
    closer.join();

    if (!(failure.get() instanceof WrongThreadException)) {
        throw new AssertionError("Expected WrongThreadException");
    }

    if (!arena.scope().isAlive()) {
        throw new AssertionError("Wrong-thread close must not close the arena");
    }
} // owner thread đóng arena tại đây
```

## 5. Phân biệt confined, shared và heap segment

Không phải mọi segment đều bị giới hạn vào một thread. Quyền truy cập phụ thuộc nguồn tạo segment và scope của nó:

| Loại segment/arena | Lifetime | Thread có thể truy cập | Có thể đóng tường minh |
| --- | --- | --- | --- |
| Native segment từ `Arena.ofConfined()` | Từ lúc tạo đến khi owner đóng | Chỉ owner thread | Có, chỉ owner thread |
| Native segment từ `Arena.ofShared()` | Từ lúc tạo đến khi đóng | Bất kỳ thread nào | Có, bất kỳ thread nào |
| Segment từ `Arena.ofAuto()` | Do GC quản lý | Bất kỳ thread nào | Không; `close()` ném `UnsupportedOperationException` |
| Segment từ `Arena.global()` | Không giới hạn | Bất kỳ thread nào | Không; vùng nhớ không được giải phóng |
| Heap segment từ `MemorySegment.ofArray(...)` | Theo backing array và automatic scope | Bất kỳ thread nào | Không đóng thủ công |

Ví dụ heap segment có thể được đọc từ thread khác:

```java
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.util.concurrent.atomic.AtomicReference;

int[] values = { 100 };
MemorySegment heapSegment = MemorySegment.ofArray(values);
AtomicReference<Throwable> failure = new AtomicReference<>();

Thread worker = new Thread(() -> {
    try {
        int value = heapSegment.getAtIndex(ValueLayout.JAVA_INT, 0);
        if (value != 100) {
            throw new AssertionError("Unexpected value: " + value);
        }
    } catch (Throwable ex) {
        failure.set(ex);
    }
});

worker.start();
worker.join();

if (failure.get() != null) {
    throw new AssertionError("Heap segment access failed", failure.get());
}
```

Heap segment có thể được truy cập từ nhiều thread, nhưng điều đó **không** làm các lần cập nhật trở thành atomic. Nếu nhiều thread cùng ghi một giá trị, vẫn cần `VarHandle`, atomic class, lock hoặc một giao thức đồng bộ phù hợp. `Arena.ofShared()` cũng chỉ cho phép truy cập từ nhiều thread; nó không tự đồng bộ dữ liệu.

## 6. Kiểm thử truy cập hợp lệ bằng shared arena

Nếu nhiều thread thực sự cần dùng native segment, hãy tạo segment từ `Arena.ofShared()`. Ví dụ sau kiểm tra worker thread có thể ghi dữ liệu và owner đọc lại sau khi `join()`:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.util.concurrent.atomic.AtomicReference;

public class SharedArenaAccessDemo {
    public static void main(String[] args) throws InterruptedException {
        try (Arena arena = Arena.ofShared()) {
            MemorySegment segment = arena.allocate(
                    Integer.BYTES, Integer.BYTES);
            AtomicReference<RuntimeException> failure = new AtomicReference<>();

            Thread worker = new Thread(() -> {
                try {
                    segment.set(ValueLayout.JAVA_INT, 0, 99);
                } catch (RuntimeException ex) {
                    failure.set(ex);
                }
            });

            worker.start();
            worker.join();

            if (failure.get() != null) {
                throw new AssertionError("Worker access failed", failure.get());
            }

            System.out.println(segment.get(ValueLayout.JAVA_INT, 0)); // 99
        } // Chỉ đóng arena sau khi worker đã kết thúc
    }
}
```

`Thread.join()` bảo đảm worker kết thúc trước khi thread hiện tại đọc lại và đóng arena. Với executor hoặc virtual thread, cũng phải chờ công việc hoàn tất trước khi đóng arena. Không để worker tiếp tục truy cập native segment sau khi owner đã đóng scope.

## 7. Bộ kiểm thử tổng hợp

Có thể gom các assertion vào một chương trình nhỏ để kiểm tra ba nhóm lỗi chính và hai trường hợp truy cập hợp lệ:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.util.concurrent.atomic.AtomicReference;

public class MemorySegmentSafetyChecks {
    public static void main(String[] args) throws InterruptedException {
        testBounds();
        testUseAfterClose();
        testWrongThread();
        testSharedArena();
        testHeapSegmentFromAnotherThread();
        System.out.println("All MemorySegment safety checks passed.");
    }

    static void testBounds() {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(8, Long.BYTES);
            segment.set(ValueLayout.JAVA_INT, 0, 1);
            segment.set(ValueLayout.JAVA_INT, 4, 2);

            check(segment.get(ValueLayout.JAVA_INT, 4) == 2,
                    "Last valid int offset should be readable");
            expectThrows(IndexOutOfBoundsException.class,
                    () -> segment.get(ValueLayout.JAVA_INT, 8));
            expectThrows(IndexOutOfBoundsException.class,
                    () -> segment.get(ValueLayout.JAVA_INT, -4));

            MemorySegment slice = segment.asSlice(4, 4);
            expectThrows(IndexOutOfBoundsException.class,
                    () -> slice.get(ValueLayout.JAVA_INT, 4));
        }
    }

    static void testUseAfterClose() {
        MemorySegment segment;
        try (Arena arena = Arena.ofConfined()) {
            segment = arena.allocate(Integer.BYTES, Integer.BYTES);
            segment.set(ValueLayout.JAVA_INT, 0, 42);
        }

        check(!segment.scope().isAlive(), "Closed scope must not be alive");
        expectThrows(IllegalStateException.class,
                () -> segment.get(ValueLayout.JAVA_INT, 0));
    }

    static void testWrongThread() throws InterruptedException {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(Integer.BYTES, Integer.BYTES);
            AtomicReference<RuntimeException> failure = new AtomicReference<>();

            Thread worker = new Thread(() -> {
                try {
                    segment.get(ValueLayout.JAVA_INT, 0);
                } catch (RuntimeException ex) {
                    failure.set(ex);
                }
            });

            check(!segment.isAccessibleBy(worker),
                    "Confined segment must reject another thread");
            worker.start();
            worker.join();

            check(failure.get() instanceof WrongThreadException,
                    "Expected WrongThreadException, got " + failure.get());
        }
    }

    static void testSharedArena() throws InterruptedException {
        try (Arena arena = Arena.ofShared()) {
            MemorySegment segment = arena.allocate(Integer.BYTES, Integer.BYTES);
            AtomicReference<RuntimeException> failure = new AtomicReference<>();

            Thread worker = new Thread(() -> {
                try {
                    segment.set(ValueLayout.JAVA_INT, 0, 99);
                } catch (RuntimeException ex) {
                    failure.set(ex);
                }
            });

            worker.start();
            worker.join();

            check(failure.get() == null, "Shared arena access failed: " + failure.get());
            check(segment.get(ValueLayout.JAVA_INT, 0) == 99,
                    "Shared arena value was not visible after join");
        }
    }

    static void testHeapSegmentFromAnotherThread() throws InterruptedException {
        MemorySegment segment = MemorySegment.ofArray(new int[] { 123 });
        AtomicReference<Throwable> failure = new AtomicReference<>();

        Thread worker = new Thread(() -> {
            try {
                check(segment.getAtIndex(ValueLayout.JAVA_INT, 0) == 123,
                        "Unexpected heap segment value");
            } catch (Throwable ex) {
                failure.set(ex);
            }
        });

        worker.start();
        worker.join();
        check(failure.get() == null, "Heap segment access failed: " + failure.get());
    }

    static void expectThrows(
            Class<? extends RuntimeException> expected,
            Runnable action) {
        try {
            action.run();
        } catch (RuntimeException actual) {
            if (expected.isInstance(actual)) {
                return;
            }
            throw new AssertionError(
                    "Expected " + expected.getSimpleName() + " but got " + actual,
                    actual);
        }
        throw new AssertionError(
                "Expected " + expected.getSimpleName() + " but no exception was thrown");
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Biên dịch và chạy trên JDK 22 trở lên:

```bash
javac MemorySegmentSafetyChecks.java
java MemorySegmentSafetyChecks
```

Kết quả mong đợi:

```text
All MemorySegment safety checks passed.
```

Chương trình kiểm tra offset cuối hợp lệ, offset âm/vượt giới hạn, slice có giới hạn nhỏ hơn, dùng segment sau close, truy cập native segment từ thread sai, và hai trường hợp truy cập đa thread được cho phép. Đây là kiểm thử API/lifetime, không phải benchmark hiệu năng.

## 8. Bảng exception và cách đọc lỗi

| Exception | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `IndexOutOfBoundsException` | Offset âm, offset vượt vùng, index nhân kích thước bị tràn, slice quá ngắn | Kiểm tra `byteSize`, offset và layout size; dùng `asSlice` để tạo giới hạn nhỏ rõ ràng |
| `IllegalStateException` | Scope đã đóng hoặc không còn sống; cũng có thể do arena đã bị đóng | Xác định owner và lifetime; không dùng segment sau khi scope hết hiệu lực |
| `WrongThreadException` | Native segment thuộc confined arena được truy cập hoặc arena bị đóng từ thread không phải owner | Chuyển thao tác về owner thread hoặc dùng shared arena nếu cần chia sẻ |
| `IllegalArgumentException` | Offset không đáp ứng alignment layout; layout không tương thích; thao tác ghi trên read-only segment | Chọn layout đúng, kiểm tra alignment và trạng thái read-only |
| `UnsupportedOperationException` | Cố đóng arena không hỗ trợ close tường minh như `ofAuto()` hoặc `global()` | Chọn arena có lifetime phù hợp; không gọi close trên arena không thể đóng |

Không nên bắt chung mọi exception rồi tiếp tục như thể thao tác đã thành công. Ba lỗi trọng tâm biểu thị ba nguyên nhân khác nhau: sai phạm vi, sai lifetime và sai thread. Xử lý theo nguyên nhân giúp phát hiện lỗi thiết kế sớm hơn.

## 9. Nguyên tắc thiết kế để tránh lỗi trong ứng dụng

1. **Giữ segment trong lifetime của arena:** ưu tiên truyền dữ liệu đã sao chép ra ngoài scope; nếu phải truyền segment, phải truyền cả hợp đồng lifetime và quyền truy cập.
2. **Đóng đúng thread:** confined arena được tạo, dùng và đóng bởi owner thread. Không giao việc đóng arena cho callback chạy ở thread pool khác.
3. **Chọn shared arena có chủ đích:** dùng khi nhiều thread cần truy cập native memory; shared không thay thế lock hoặc atomic update.
4. **Chờ worker kết thúc trước khi đóng:** giữ arena sống đến khi mọi tác vụ đang dùng segment đã hoàn tất. Với executor, đóng executor hoặc chờ future trước khi đóng arena.
5. **Dùng slice để thu hẹp quyền truy cập:** cấp cho từng thành phần một slice chỉ chứa vùng dữ liệu nó cần. Slice kế thừa lifetime và thread policy của segment cha.
6. **Kiểm tra kích thước theo layout:** tính số byte bằng kích thước phần tử nhân số lượng với kiểm tra overflow; tránh tự cộng offset và size theo cách có thể tràn `long`.
7. **Dùng `isAlive()` và `isAccessibleBy()` để chẩn đoán:** các method này giúp viết assertion và log, nhưng thao tác truy cập vẫn phải được bảo vệ bởi lifetime/ownership thực tế.
8. **Không dựa vào `Arena.ofAuto()` cho giải phóng đúng thời điểm:** automatic arena được GC quản lý và không thể đóng tường minh. Với tài nguyên native cần giải phóng xác định, ưu tiên confined hoặc shared arena cùng `try-with-resources`.

Heap segment từ `MemorySegment.ofArray(...)` không có lỗi confinement như native segment từ confined arena, nhưng backing array vẫn có thể bị sửa đồng thời. Kiểm tra bounds/lifetime không thay thế đồng bộ dữ liệu ứng dụng.

## 10. Trạng thái phiên bản và tài liệu tham khảo

| Thành phần | Trạng thái |
| --- | --- |
| Foreign Function & Memory API | Chính thức từ Java 22 theo JEP 454 |
| `MemorySegment`, `Arena`, `ValueLayout` | API ổn định trong `java.base`, không cần preview |
| `Arena.ofConfined()` và `Arena.ofShared()` | API chuẩn để quản lý lifetime và quyền truy cập thread |
| `WrongThreadException` | Runtime exception chuẩn từ Java 19 |

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — hoàn tất FFM API trong JDK 22.
- [MemorySegment — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html) — spatial bounds, temporal bounds, slice, access operation và exception.
- [MemorySegment.Scope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.Scope.html) — lifetime và `isAlive()`.
- [Arena — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html) — confined/shared/automatic/global arena, close và thread-confinement.
- [WrongThreadException — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/WrongThreadException.html) — exception khi thao tác được gọi từ thread không được phép.
- [Core Libraries Developer Guide: Memory Segments and Arenas](https://docs.oracle.com/en/java/javase/27/core/memory-segments-and-arenas.html) — hướng dẫn sử dụng segment, arena và lifetime.

Khi kiểm thử FFM, hãy tạo riêng từng tình huống để xác nhận đúng exception: lỗi bounds khi scope còn sống và đang ở đúng thread; lỗi use-after-close khi gọi từ đúng thread nhưng scope đã đóng; lỗi wrong-thread khi scope còn sống nhưng truy cập từ thread không được phép. Tách biệt ba điều kiện này giúp bài kiểm thử ổn định và chỉ ra chính xác hợp đồng an toàn bộ nhớ mà chương trình đang vi phạm.
