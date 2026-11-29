# Khác biệt truy cập nguyên tử trên heap buffer và vùng nhớ căn chỉnh

Khi nhiều thread cùng đọc hoặc cập nhật một giá trị được lưu trong vùng byte, việc dùng chung một `ByteBuffer` chưa đủ để bảo đảm thao tác nguyên tử. Khả năng dùng `VarHandle` với các chế độ như `compareAndSet`, `getAndAdd`, `getVolatile` phụ thuộc vào loại vùng nhớ và căn chỉnh của địa chỉ được truy cập.

Điểm quan trọng là cần phân biệt ba trường hợp: heap `ByteBuffer`, direct `ByteBuffer` và `MemorySegment` của Foreign Function & Memory API (FFM). Heap `ByteBuffer` view VarHandle chỉ hỗ trợ truy cập plain; direct buffer có thể hỗ trợ atomic nếu địa chỉ căn chỉnh; còn `MemorySegment` áp dụng quy tắc alignment cho cả vùng nhớ heap lẫn native và có thể hỗ trợ atomic trên heap segment nếu backing array cung cấp đủ alignment.

FFM API đã trở thành API chính thức từ Java 22 theo JEP 454. Vì vậy, ví dụ trong bài dùng API ổn định trên JDK 22 trở lên, bao gồm Java 23 và JDK 27; không cần bật `--enable-preview`.

## 1. Phân biệt truy cập thông thường và truy cập nguyên tử

`VarHandle` cung cấp nhiều access mode cho cùng một biến:

| Nhóm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Plain | `get`, `set` | Đọc/ghi thông thường, không tạo quan hệ đồng bộ giữa các thread |
| Opaque | `getOpaque`, `setOpaque` | Đọc/ghi nguyên tử ở mức bit và có thứ tự nhất quán đối với cùng biến, nhưng không tạo đầy đủ quan hệ acquire/release |
| Acquire/release | `getAcquire`, `setRelease` | Thiết lập thứ tự bộ nhớ theo hướng đọc sau hoặc ghi trước |
| Volatile | `getVolatile`, `setVolatile` | Có ngữ nghĩa bộ nhớ volatile và thứ tự tổng thể giữa các volatile access |
| Atomic update | `compareAndSet`, `compareAndExchange`, `getAndSet` | Cập nhật nguyên tử theo điều kiện hoặc thay thế giá trị |
| Numeric atomic update | `getAndAdd`, `getAndAddAcquire`, `getAndAddRelease` | Cộng/trừ nguyên tử trên kiểu được hỗ trợ |
| Bitwise atomic update | `getAndBitwiseOr`, `getAndBitwiseAnd`, `getAndBitwiseXor` | Cập nhật bit nguyên tử trên kiểu được hỗ trợ |

Không nên đồng nhất `get`/`set` với `compareAndSet`. Một lần đọc hoặc ghi plain không tạo thành phép read-modify-write nguyên tử. Khi nhiều thread cùng tăng bộ đếm, mẫu `value = get(); set(value + 1)` có thể làm mất cập nhật: hai thread có thể đọc cùng giá trị cũ rồi ghi cùng một giá trị mới.

Ví dụ về race condition:

```java
VarHandle intView = MethodHandles.byteBufferViewVarHandle(
        int[].class, ByteOrder.nativeOrder());
ByteBuffer buffer = ByteBuffer.allocate(4);
intView.set(buffer, 0, 10);

// Hai thread cùng thực hiện phần đọc/cập nhật này:
int current = (int) intView.get(buffer, 0);
intView.set(buffer, 0, current + 1);
```

Nếu giá trị ban đầu là `10`, cả hai thread có thể cùng đọc `10` và cùng ghi `11`; kết quả cuối chỉ tăng một đơn vị dù có hai lần cập nhật. Dùng một access mode nguyên tử như `getAndAdd` hoặc `compareAndSet` để gộp việc đọc và cập nhật thành một thao tác không thể bị xen giữa.

Atomicity và memory ordering là hai thuộc tính liên quan nhưng khác nhau. Một thao tác có thể nguyên tử mà không cung cấp đầy đủ thứ tự công bố dữ liệu cần thiết. Hãy chọn access mode phù hợp với giao thức đồng bộ của chương trình; đừng dùng plain access cho dữ liệu được nhiều thread phối hợp cập nhật.

## 2. Heap `ByteBuffer`: chỉ có plain `get` và `set`

`MethodHandles.byteBufferViewVarHandle(...)` tạo một `VarHandle` để xem các byte trong `ByteBuffer` như các phần tử `short`, `char`, `int`, `long`, `float` hoặc `double`.

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

VarHandle intView = MethodHandles.byteBufferViewVarHandle(
        int[].class, ByteOrder.nativeOrder());

ByteBuffer heapBuffer = ByteBuffer.allocate(16);
intView.set(heapBuffer, 0, 100);          // plain set: được hỗ trợ
int value = (int) intView.get(heapBuffer, 0); // plain get: được hỗ trợ
```

Với heap `ByteBuffer`, truy cập qua view VarHandle luôn được xem là unaligned. Do đó chỉ hai access mode `get` và `set` được hỗ trợ. Gọi `getVolatile`, `setVolatile`, `compareAndSet`, `getAndAdd` hoặc các mode khác sẽ ném `IllegalStateException`.

```java
try {
    intView.compareAndSet(heapBuffer, 0, 100, 101);
} catch (IllegalStateException ex) {
    System.out.println("Heap ByteBuffer view không hỗ trợ atomic mode");
}
```

Điều này vẫn đúng ngay cả khi index là bội số của 4 hoặc 8. Heap `ByteBuffer` view VarHandle không cung cấp cơ chế để khẳng định địa chỉ vật lý căn chỉnh cho một lần truy cập đa byte; không thể biến nó thành atomic handle chỉ bằng cách chọn index phù hợp.

`MethodHandles.byteArrayViewVarHandle(...)` có giới hạn tương tự: chỉ hỗ trợ plain `get` và `set`; các access mode khác ném `UnsupportedOperationException`. Nếu cần cập nhật nguyên tử trên một `byte[]` được xem như dữ liệu số, hãy cân nhắc chuyển dữ liệu sang cấu trúc có alignment phù hợp hoặc dùng FFM `MemorySegment` với backing array và layout thích hợp.

Các phương thức `ByteBuffer.getInt(index)` và `putInt(index, value)` cũng là thao tác đọc/ghi dữ liệu nhị phân thông thường; chúng không cung cấp compare-and-set hay read-modify-write nguyên tử.

Lưu ý thêm: chỉ số truyền cho `byteBufferViewVarHandle` là **byte index**, không phải chỉ số phần tử `int`. `ByteOrder` truyền vào factory quyết định cách ghép byte thành giá trị; không nên giả định nó tự lấy byte order hiện tại của buffer. Nếu buffer read-only, các thao tác ghi còn có thể ném `ReadOnlyBufferException`; truy cập ngoài limit sẽ ném `IndexOutOfBoundsException`.

## 3. Direct `ByteBuffer`: atomic phụ thuộc alignment thực tế

Với direct buffer, địa chỉ vùng nhớ native có thể được kiểm tra. Một vị trí truy cập có thể aligned hoặc misaligned tùy địa chỉ nền và byte index.

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

VarHandle intView = MethodHandles.byteBufferViewVarHandle(
        int[].class, ByteOrder.nativeOrder());

ByteBuffer direct = ByteBuffer.allocateDirect(64);
ByteBuffer aligned = direct.alignedSlice(Integer.BYTES);

if (aligned.alignmentOffset(0, Integer.BYTES) != 0) {
    throw new IllegalStateException("Buffer slice is not int-aligned");
}

boolean changed = intView.compareAndSet(aligned, 0, 0, 1);
System.out.println("Updated: " + changed);
```

`alignedSlice(Integer.BYTES)` tạo một view chia sẻ vùng nhớ gốc nhưng có điểm bắt đầu và giới hạn được làm tròn theo căn chỉnh 4 byte. `alignmentOffset(0, Integer.BYTES)` trả về `0` khi địa chỉ tại byte index `0` căn chỉnh đúng cho `int`. Nếu cần kiểm tra một vị trí khác, hãy kiểm tra chính byte index đó:

```java
boolean alignedForLong = direct.alignmentOffset(index, Long.BYTES) == 0;
```

`unitSize` của `alignmentOffset` phải là lũy thừa của 2. Trên buffer không direct, `alignmentOffset(index, unitSize)` và `alignedSlice(unitSize)` ném `UnsupportedOperationException` khi `unitSize > 1`.

`alignedSlice` có thể ném `UnsupportedOperationException` nếu nền tảng không thể bảo đảm một aligned slice ổn định cho loại buffer đó. Nếu một vị trí direct buffer bị misaligned, các access mode khác `get`/`set` sẽ ném `IllegalStateException`; mọi bảo đảm atomicity còn lại của plain access chỉ giới hạn theo lũy thừa của 2 lớn nhất chia hết cho `gcd(địa chỉ, kích thước kiểu)`. Không xem một lần đọc/ghi `int` hoặc `long` misaligned là thao tác nguyên tử trên toàn bộ giá trị.

Quy tắc access mode của `byteBufferViewVarHandle` trên direct buffer:

- Nếu địa chỉ truy cập misaligned, các mode khác `get` và `set` ném `IllegalStateException`.
- Nếu địa chỉ aligned, các read/write access mode được hỗ trợ; `get` và `set` với `long`/`double` vẫn không có bảo đảm atomicity.
- Atomic update modes được bảo đảm cho `int`, `long`, `float`, `double`.
- Numeric atomic update và bitwise atomic update được bảo đảm cho `int` và `long`.

Vì vậy, không nên chỉ kiểm tra `ByteBuffer.isDirect()`. Direct chỉ nói về nơi lưu trữ; nó không chứng minh mọi offset đều aligned. Phải kiểm tra alignment tại từng vị trí truy cập và đúng kích thước kiểu dữ liệu.

## 4. `MemorySegment`: alignment áp dụng cho cả heap và native

FFM API mô hình hóa một vùng nhớ bằng `MemorySegment`. Có hai loại:

- **Heap segment:** trỏ đến vùng nhớ nằm trong Java heap, thường được tạo bằng `MemorySegment.ofArray(...)`.
- **Native segment:** trỏ đến vùng nhớ ngoài heap, thường được cấp phát bằng `Arena.allocate(...)` hoặc ánh xạ file.

Hai loại segment dùng chung API đọc/ghi và `VarHandle`. Khác biệt quan trọng là alignment của heap segment được xác định từ loại mảng backing; alignment của native segment dựa trên địa chỉ vật lý và alignment được chỉ định lúc cấp phát.

Với `MemorySegment`, atomic access qua `VarHandle` chỉ được phép ở địa chỉ aligned. Quy tắc này áp dụng cho cả heap segment và native segment. Một `ValueLayout` quy định kích thước, byte order và alignment của giá trị.

| Layout | Kích thước | Alignment mặc định | Hệ quả với atomic update |
| --- | ---: | ---: | --- |
| `ValueLayout.JAVA_BYTE` | 1 byte | 1 byte | Không có atomic update số nguyên cho byte qua memory layout VarHandle |
| `ValueLayout.JAVA_INT` | 4 byte | 4 byte | Hỗ trợ atomic update `int` nếu địa chỉ truy cập aligned |
| `ValueLayout.JAVA_LONG` | 8 byte | 8 byte | Hỗ trợ atomic update `long` nếu địa chỉ truy cập aligned |
| `ValueLayout.JAVA_INT_UNALIGNED` | 4 byte | 1 byte | Chỉ plain `get` và `set`; atomic mode không được hỗ trợ |
| `ValueLayout.JAVA_LONG_UNALIGNED` | 8 byte | 1 byte | Chỉ plain `get` và `set`; atomic mode không được hỗ trợ |

Một VarHandle được xem là aligned khi alignment constraint `A` của layout lớn hơn hoặc bằng kích thước truy cập `S` (`A >= S`). Với layout không aligned (`A < S`), chỉ `get` và `set` được hỗ trợ; các access mode khác ném `UnsupportedOperationException`. Ngay cả plain `get`/`set` trên layout unaligned cũng có thể gặp word tearing.

## 5. Heap `MemorySegment`: kiểu mảng backing quyết định alignment tối đa

Không nên đánh đồng heap `ByteBuffer` với heap `MemorySegment`. Heap `ByteBuffer` view VarHandle luôn unaligned và chỉ có plain `get`/`set`. FFM heap segment có thể hỗ trợ atomic access nếu mảng backing cung cấp alignment đủ lớn.

JVM bảo đảm các phần tử của mảng được căn chỉnh theo kích thước phần tử. Vì vậy, alignment tối đa của heap segment được xác định theo kiểu mảng:

| Mảng backing | Alignment tối đa |
| --- | ---: |
| `byte[]`, `boolean[]` | 1 byte |
| `short[]`, `char[]` | 2 byte |
| `int[]`, `float[]` | 4 byte |
| `long[]`, `double[]` | 8 byte |

Ví dụ, `MemorySegment.ofArray(new byte[16])` chỉ có alignment tối đa 1 byte. Truy cập segment này bằng `ValueLayout.JAVA_INT` (alignment 4) sẽ thất bại. Có thể dùng `ValueLayout.JAVA_INT_UNALIGNED` để đọc/ghi dữ liệu nhị phân tại offset bất kỳ, nhưng VarHandle tạo từ layout unaligned không hỗ trợ atomic update.

Nếu cần atomic `int`, dùng heap segment backing bởi `int[]`:

```java
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

int[] counters = new int[4];
MemorySegment heapInts = MemorySegment.ofArray(counters);
VarHandle intHandle = ValueLayout.JAVA_INT.varHandle();

boolean updated = intHandle.compareAndSet(heapInts, 0L, 0, 1);
int previous = (int) intHandle.getAndAdd(heapInts, 0L, 1);

System.out.println("Updated: " + updated);
System.out.println("Previous value: " + previous);
System.out.println("Current value: " + counters[0]);
```

`ValueLayout.JAVA_INT.varHandle()` có kiểu biến `int` và hai coordinate `(MemorySegment, long)`. Offset là byte offset; với `int[]`, các offset `0`, `4`, `8`, `12` tương ứng các phần tử liên tiếp và đều aligned 4 byte. Heap segment có thể được truy cập từ nhiều thread; thao tác `compareAndSet`/`getAndAdd` là atomic tại vị trí aligned.

Để kiểm tra segment có hỗ trợ alignment của layout hay không, dùng `maxByteAlignment()`:

```java
boolean layoutSupported =
        heapInts.maxByteAlignment() >= ValueLayout.JAVA_INT.byteAlignment();
```

Kiểm tra này xác nhận alignment tối đa của segment đáp ứng layout. Offset cụ thể vẫn phải aligned theo layout; ví dụ offset cho `int` phải là bội số của 4.

### Trường hợp byte array cần đọc số nguyên không căn chỉnh

```java
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

MemorySegment rawBytes = MemorySegment.ofArray(new byte[16]);
VarHandle unalignedInt = ValueLayout.JAVA_INT_UNALIGNED.varHandle();

unalignedInt.set(rawBytes, 1L, 0x12345678);
int decoded = (int) unalignedInt.get(rawBytes, 1L);

try {
    unalignedInt.compareAndSet(rawBytes, 1L, 0x12345678, 0);
} catch (UnsupportedOperationException ex) {
    System.out.println("Unaligned layout không hỗ trợ compareAndSet");
}
```

Đây là cách phù hợp để giải mã định dạng nhị phân có field nằm ở offset không căn chỉnh. Nếu dữ liệu cần được chia sẻ và cập nhật nguyên tử, hãy thiết kế lại bố cục lưu trữ hoặc sao chép giá trị sang vùng nhớ aligned trước khi cập nhật.

## 6. Native `MemorySegment`: cấp phát với alignment tường minh

Với native segment, `Arena.allocate(byteSize, byteAlignment)` cấp phát vùng nhớ có địa chỉ bắt đầu đáp ứng alignment được yêu cầu. Nếu lưu các `int`, có thể yêu cầu alignment 4; nếu lưu `long`, yêu cầu alignment 8.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

public class NativeAtomicCounter {
    public static void main(String[] args) {
        VarHandle intHandle = ValueLayout.JAVA_INT.varHandle();

        try (Arena arena = Arena.ofShared()) {
            MemorySegment counter = arena.allocate(
                    Integer.BYTES, Integer.BYTES);

            intHandle.setVolatile(counter, 0L, 0);
            boolean changed = intHandle.compareAndSet(
                    counter, 0L, 0, 1);
            int oldValue = (int) intHandle.getAndAdd(
                    counter, 0L, 1);

            System.out.println("CAS success: " + changed);
            System.out.println("Old value: " + oldValue);
            System.out.println("New value: " + intHandle.getVolatile(counter, 0L));
        }
    }
}
```

`Arena.ofShared()` tạo arena cho phép segment được truy cập từ nhiều thread. `Arena.ofConfined()` chỉ cho thread sở hữu arena truy cập segment; dùng arena confined cho ví dụ đa luồng sẽ thất bại với kiểm tra thread confinement, dù VarHandle có hỗ trợ atomic mode. Scope của arena cũng phải còn sống trong suốt thời gian truy cập. Khi đóng arena, segment không còn hợp lệ.

Với native segment, địa chỉ thực tế tại một offset được tính từ địa chỉ gốc cộng byte offset. Nếu layout yêu cầu 8 byte, địa chỉ kết quả phải chia hết cho 8. `Arena.allocate(size, alignment)` bảo đảm địa chỉ gốc; lập trình viên vẫn phải chọn offset phù hợp, chẳng hạn `0`, `8`, `16` cho các phần tử `long` liên tiếp.

## 7. Các loại atomic mode được hỗ trợ

Không phải mọi kiểu dữ liệu và mọi access mode đều có sẵn cho mọi VarHandle. Với memory layout VarHandle aligned trong Java SE 27, các nhóm được bảo đảm như sau:

| Nhóm access mode | Kiểu được bảo đảm |
| --- | --- |
| Read/write access modes | Mọi carrier type của layout; riêng plain `get`/`set` với `long`, `double`, `MemorySegment` không có bảo đảm atomicity |
| Atomic update | `int`, `long`, `float`, `double`, `MemorySegment` |
| Numeric atomic update | `int`, `long`, `MemorySegment` |
| Bitwise atomic update | `int`, `long`, `MemorySegment` |

Với `float` và `double`, các atomic update mode so sánh giá trị theo biểu diễn bit (`Float.floatToRawIntBits`, `Double.doubleToRawLongBits`). Vì vậy, các biểu diễn NaN có payload khác nhau không nhất thiết được xem là cùng một giá trị khi dùng thao tác so sánh nguyên tử.

Đối với `byteBufferViewVarHandle` trên direct buffer aligned, phạm vi hỗ trợ có khác biệt: atomic update cho `int`, `long`, `float`, `double`, còn numeric và bitwise atomic update chỉ được bảo đảm cho `int`, `long`. Luôn xem tài liệu của đúng factory method, không suy ra khả năng hỗ trợ chỉ từ kiểu carrier.

## 8. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `IllegalStateException` khi gọi `compareAndSet` trên heap `ByteBuffer` | Heap ByteBuffer view VarHandle luôn unaligned | Dùng `MemorySegment` aligned hoặc direct ByteBuffer aligned |
| `IllegalStateException` khi atomic trên direct `ByteBuffer` | Byte index không aligned theo kích thước kiểu | Kiểm tra `alignmentOffset`; cân nhắc `alignedSlice` |
| `UnsupportedOperationException` trên `byteArrayViewVarHandle` | Factory chỉ hỗ trợ plain `get`/`set` | Chọn một vùng nhớ có cơ chế atomic được hỗ trợ |
| `UnsupportedOperationException` trên FFM VarHandle | Layout unaligned (`A < S`) không hỗ trợ atomic mode | Dùng layout aligned và địa chỉ/offset aligned |
| `IllegalArgumentException` khi đọc `int` từ heap segment `byte[]` với `JAVA_INT` | Alignment 4 vượt maximum alignment 1 của backing array | Dùng `int[]`/`long[]` segment hoặc `JAVA_INT_UNALIGNED` cho plain access |
| `WrongThreadException` | Segment native được cấp phát bởi confined arena nhưng truy cập từ thread khác | Dùng `Arena.ofShared()` khi cần chia sẻ hoặc chuyển quyền truy cập đúng cách |
| `IllegalStateException` sau khi đóng arena | Segment đã hết lifetime | Giữ arena sống đến khi mọi thao tác hoàn tất |
| `IndexOutOfBoundsException` | Byte offset vượt giới hạn segment/buffer | Kiểm tra offset, byte size và limit trước khi truy cập |

Một thao tác atomic chỉ giải quyết tính không thể xen giữa của một access trên một vị trí. Nó không tự làm nhiều field cập nhật cùng nhau thành một transaction, không tự bảo vệ cấu trúc dữ liệu phức tạp và không thay thế quy tắc quản lý lifetime của `MemorySegment`.

## 9. Quy trình lựa chọn cơ chế

1. **Chỉ đọc/ghi định dạng nhị phân, không chia sẻ giữa thread:** `ByteBuffer` heap hoặc `MemorySegment` với layout phù hợp là đủ; chọn byte order theo định dạng dữ liệu.
2. **Cần atomic update trên `ByteBuffer`:** dùng direct buffer, xác minh alignment tại byte index, sau đó mới dùng `byteBufferViewVarHandle` với atomic mode.
3. **Cần atomic trên heap:** dùng VarHandle của field/array thông thường hoặc FFM heap segment backing bởi kiểu mảng có alignment phù hợp như `int[]`/`long[]`. Không dùng heap ByteBuffer view VarHandle cho mục tiêu này.
4. **Cần atomic trên native memory:** cấp phát qua `Arena` với alignment tường minh, dùng `ValueLayout` aligned và VarHandle; chọn `Arena.ofShared()` nếu nhiều thread cần truy cập.
5. **Dữ liệu có offset không căn chỉnh:** dùng unaligned layout cho plain read/write hoặc giải mã từng byte; không cố gọi atomic mode trên layout unaligned.
6. **Cần đồng bộ dữ liệu giữa thread:** chọn rõ `getVolatile`/`setVolatile`, acquire/release hoặc atomic update; không dựa vào plain `get`/`set`.

Nếu chỉ cần cập nhật bộ đếm trong Java heap, `AtomicInteger`, `AtomicLong` hoặc `VarHandle` trên field/array Java thông thường có thể đơn giản hơn FFM. FFM đặc biệt hữu ích khi dữ liệu có layout nhị phân, nằm trong native memory, hoặc cần chia sẻ một vùng nhớ được mô tả bằng `MemoryLayout`.

## 10. Trạng thái API và tài liệu tham khảo

| Thành phần | Trạng thái hiện hành |
| --- | --- |
| `VarHandle` | API chuẩn từ Java 9 |
| `ByteBuffer.alignmentOffset` / `alignedSlice` | API chuẩn từ Java 9 |
| Foreign Function & Memory API (`MemorySegment`, `Arena`, `MemoryLayout`, `ValueLayout`) | Chính thức từ Java 22 theo JEP 454 |
| Atomic access qua FFM `VarHandle` | API chuẩn, tuân thủ alignment và access mode restrictions |

Không cần dùng API incubator/preview hoặc `sun.misc.Unsafe` cho các ví dụ này. Trên JDK 23 và các JDK hiện đại, ưu tiên `VarHandle`, `ByteBuffer` và FFM API chuẩn. FFM native access restrictions chỉ liên quan đến một số thao tác liên kết/gọi native function; cấp phát và truy cập memory segment theo các ví dụ trên không cần bật preview.

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM API được hoàn tất trong JDK 22.
- [MethodHandles.byteBufferViewVarHandle — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.html) — giới hạn access mode của heap và direct ByteBuffer.
- [MethodHandles.byteArrayViewVarHandle — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.html) — view VarHandle trên byte array và các mode được hỗ trợ.
- [VarHandle — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — access modes, memory ordering và atomic update.
- [ByteBuffer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/ByteBuffer.html) — `alignmentOffset`, `alignedSlice`, direct/non-direct buffer.
- [MemorySegment — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html) — heap/native segment, maximum alignment, bounds và lifetime.
- [MemoryLayout — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemoryLayout.html) — access mode restrictions của VarHandle theo alignment và kích thước.
- [ValueLayout — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html) — `JAVA_INT`, `JAVA_LONG`, các unaligned layout và `varHandle()`.
- [Arena — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html) — cấp phát native memory, alignment và shared/confined lifetime.
- [JLS §17.7: Non-Atomic Treatment of double and long](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.7) — giới hạn atomicity của plain `long`/`double` access.

Khi đánh giá một thao tác nguyên tử trên vùng nhớ, hãy kiểm tra đồng thời loại backing memory, alignment của layout, alignment của địa chỉ/offset, access mode và lifetime/thread accessibility. Một vùng nhớ nằm ngoài heap không tự động atomic; một vùng nhớ nằm trong heap cũng không mặc nhiên bị cấm atomic nếu API và alignment của nó cho phép.
