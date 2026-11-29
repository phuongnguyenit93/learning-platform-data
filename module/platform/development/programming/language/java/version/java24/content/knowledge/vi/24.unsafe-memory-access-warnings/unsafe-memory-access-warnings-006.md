# Thay truy cập bộ nhớ ngoài heap bằng Foreign Function and Memory API

## 1. Tại sao cần thay `sun.misc.Unsafe` trong Java 24?

Trước khi Java có API tiêu chuẩn để quản lý bộ nhớ ngoài heap (*off-heap memory*), nhiều thư viện hiệu năng cao sử dụng **`sun.misc.Unsafe`** để cấp phát, truy cập, sao chép và giải phóng bộ nhớ bằng địa chỉ thô. Cách này có thể giảm overhead trong một số workload, nhưng gây ra những rủi ro nghiêm trọng:

- Địa chỉ `long` **không tự lưu kích thước vùng nhớ**: có thể đọc/ghi ngoài ranh giới.
- Không có vòng đời gắn với địa chỉ: dễ **quên `freeMemory`**, giải phóng hai lần hoặc truy cập sau khi đã giải phóng.
- Các phép đọc/ghi không mô tả rõ **kiểu dữ liệu, alignment, byte order** hay quyền truy cập giữa các thread.
- Mã dùng JDK internals khó bảo trì, có thể bị lỗi khi đổi JVM, hệ điều hành, kiến trúc hoặc JDK.

**JEP 498 – Warn upon Use of Memory-Access Methods in `sun.misc.Unsafe`** có hiệu lực từ **JDK 24**: khi chương trình gọi lần đầu một **memory-access method** thuộc diện bị deprecate-for-removal, JVM phát **cảnh báo lúc chạy**. Các method ấy đã được **đánh dấu deprecated for removal từ JDK 23 (JEP 471)**. Tùy chọn launcher giúp quan sát hoặc chặn các lời gọi chưa được chuyển đổi.

**Đích thay thế cho off-heap memory là Foreign Function & Memory API (FFM)** trong package **`java.lang.foreign`**, đã là **API chính thức từ JDK 22 (JEP 454)**. Các lớp trọng tâm:

- **`Arena`**: quản lý vòng đời và cấp phát vùng nhớ native.
- **`MemorySegment`**: biểu diễn vùng bộ nhớ có kích thước, phạm vi sống và khả năng kiểm tra quyền truy cập.
- **`ValueLayout`** và **`MemoryLayout`**: định nghĩa cách diễn giải dữ liệu và cấu trúc trong vùng nhớ.

Đây là bài thuộc chương **Cảnh báo `sun.misc.Unsafe`** trong module **`JAVA_VERSION_JAVA24`**. Mục tiêu không phải “tắt warning” mà là **di chuyển đúng ngữ nghĩa, giữ tính an toàn và kiểm thử tương thích trên JDK mới**.

### Trạng thái phiên bản, cập nhật tháng 11/2026

| JDK | Trạng thái | Cách áp dụng hiện nay |
| --- | --- | --- |
| **JDK 22** | **JEP 454** chuẩn hóa FFM | `Arena`/`MemorySegment` đã là API tiêu chuẩn, không cần preview. |
| **JDK 23** | **JEP 471** deprecate-for-removal các memory-access methods của `sun.misc.Unsafe` | Bắt đầu migration, không viết thêm lời gọi Unsafe bị đánh dấu. |
| **JDK 24** | **JEP 498** phát cảnh báo runtime lần đầu; `warn` mặc định | Dùng `debug` để tìm call sites và `deny` trong kiểm thử; chuyển off-heap sang FFM. |
| **JDK 25–27** | Chính sách cảnh báo vẫn duy trì, `warn` vẫn mặc định theo tài liệu JDK 27 | Không phụ thuộc phương thức đã bị đánh dấu removal; kiểm thử `deny` định kỳ. |
| **JDK tương lai** | Kế hoạch thay đổi sang `deny` rồi loại bỏ phương thức liên quan | **Không coi việc loại bỏ đã xảy ra trong JDK 24–27**; chuẩn bị trước. |

> JDK 24 là bản non-LTS cũ; với dự án mới cần hỗ trợ lâu dài, chọn JDK còn được hỗ trợ (ví dụ JDK 25 LTS) và kiểm tra chính xác bản phân phối/runtime. Bài sử dụng **API FFM đã chuẩn hóa**, không lấy lại `ResourceScope`, `MemoryAddress` hoặc `MemorySegment.allocateNative(...)` từ những vòng incubator/preview đã lỗi thời.

## 2. Phân biệt `Unsafe`, FFM và JNI

`sun.misc.Unsafe` nằm trong module **`jdk.unsupported`**, là API nội bộ, không thuộc API Java SE được bảo đảm ổn định. **JEP 498 chỉ nhắm đến nhóm memory-access methods** (ví dụ `allocateMemory`, `freeMemory`, `getInt`/`putInt` dạng địa chỉ, `copyMemory`, các truy cập trường bằng offset), **không có nghĩa toàn bộ class `Unsafe` đã bị xóa trong Java 24**.

| Mục đích | Cách cũ/phụ thuộc internals | Cách hiện hành nên chọn |
| --- | --- | --- |
| Cấp phát **off-heap bytes** | `Unsafe.allocateMemory(...)` | `Arena.allocate(...)` trả về `MemorySegment` |
| Đọc/ghi kiểu primitive ở địa chỉ | `Unsafe.getInt(address)`, `putLong(address, ...)` | `segment.get(...)` / `segment.set(...)` với `ValueLayout` |
| Truy cập phần tử kiểu `int` | Tự tính `base + index × 4` | `segment.getAtIndex(ValueLayout.JAVA_INT, index)` |
| Sao chép bộ nhớ | `Unsafe.copyMemory(...)` | `MemorySegment.copy(...)` hoặc `copyFrom(...)` |
| Khởi tạo vùng bằng một giá trị | `Unsafe.setMemory(...)` | `segment.fill((byte) value)` |
| Giải phóng bộ nhớ | `Unsafe.freeMemory(address)` | `arena.close()` qua `try-with-resources` |
| Field Java và atomic/CAS | `objectFieldOffset` và `compareAndSwap...` | **`VarHandle`**, `AtomicInteger` hoặc primitive concurrency phù hợp |
| Gọi thư viện native/C ABI | JNI hoặc API riêng | FFM **`Linker`** và `SymbolLookup` khi cần, với chính sách native access |

**Không thay mọi `Unsafe` bằng một `MemorySegment`.** Đối tượng nằm trên heap và truy cập field của Java có những API thay thế **khác** off-heap. FFM dành cho bộ nhớ được biểu diễn bằng segment và tương tác foreign/native; **`VarHandle`** phù hợp cho field/array truy cập có memory ordering và atomic semantics.

### Off-heap không có nghĩa là ngoài mọi sự quản lý của JVM

FFM vẫn làm việc trong tiến trình JVM và có metadata Java để kiểm soát truy cập. Tuy nhiên, **native allocations nằm ngoài Java heap**: `-Xmx` không phải giới hạn trực tiếp của tổng số byte `Arena.allocate(...)` có thể xin từ hệ điều hành. Cần giám sát **RSS, native-memory consumption, container limit** và GC/JIT overhead; không chỉ nhìn heap usage.

## 3. Bốn cơ chế an toàn quan trọng của `MemorySegment`

Một `MemorySegment` bao gồm:

1. **Không gian (spatial bounds):** có `byteSize()`, biết vùng nhớ hợp lệ.
2. **Thời gian (temporal bounds):** gắn với **`Arena`/scope**; truy cập sau khi đóng bị kiểm tra.
3. **Thread confinement:** vùng do `Arena.ofConfined()` tạo chỉ được dùng bởi thread sở hữu.
4. **Layout:** truy cập với `ValueLayout` để chỉ rõ số byte, alignment, kiểu và **byte order**.

```text
        try (Arena arena = Arena.ofConfined()) {
                    |
                    v
      arena.allocate(bytes, alignment)
                    |
                    v
      MemorySegment: 0 <= offset < byteSize
             |           |          |
           scope       bounds      layout
          còn sống     đúng byte    đúng kiểu
             |           |          |
             +------ get / set -----+
                    |
        hết try-with-resources
                    |
             arena.close()
                    |
      segment không được truy cập nữa
```

**Sự khác biệt với địa chỉ `long`:** địa chỉ thô tự nó không mang ranh giới hoặc vòng đời, còn `MemorySegment` sẽ kiểm tra những điều kiện ấy. FFM **không bảo vệ toàn bộ tiến trình trước lỗi native C/C++**: mã native có thể tự ghi sai địa chỉ, và những thao tác FFM **restricted** như `MemorySegment.reinterpret(...)` có thể làm suy yếu ranh giới bảo vệ.

## 4. Cấp phát: `Unsafe.allocateMemory` → `Arena.allocate`

### Mã cũ để nhận diện (chỉ minh họa, không dùng làm hướng dẫn mới)

```java
// Đoạn mã di sản; biến unsafe đã được lấy từ JDK internals bằng
// cơ chế riêng. KHÔNG phải file chạy độc lập / không khuyến nghị dùng.
long address = unsafe.allocateMemory(4L * count);
try {
    for (long i = 0; i < count; i++) {
        unsafe.putInt(address + 4L * i, (int) i);
    }
} finally {
    unsafe.freeMemory(address);
}
```

Các giả định nguy hiểm: `count` không âm, phép nhân và cộng không overflow, vùng nhớ thật sự đủ lớn, alignment đúng, không dùng pointer sau `freeMemory`, và không có thread khác đồng thời đụng vào vùng đã giải phóng. Những yêu cầu này dễ bị bỏ sót trong code review.

### Cách thay thế bằng FFM

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

int count = 10;
long bytes = Math.multiplyExact((long) count,
        ValueLayout.JAVA_INT.byteSize());

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(
            bytes, ValueLayout.JAVA_INT.byteAlignment());

    for (int i = 0; i < count; i++) {
        segment.setAtIndex(ValueLayout.JAVA_INT, i, i);
    }

    System.out.println(segment.getAtIndex(ValueLayout.JAVA_INT, 9));
    // 9
} // Đóng arena, các region đã cấp phát được giải phóng.
```

Đây là **đoạn lệnh trong một method**; ví dụ có đầy đủ class ở mục 6. `Math.multiplyExact` phát hiện overflow khi tính dung lượng. `byteAlignment()` bảo đảm vùng nhớ được cấp với alignment tương thích cùng layout đọc/ghi.

**Không tự áp dụng một alignment cố định không kiểm tra**: nếu file/network protocol yêu cầu little-endian hoặc một cấu trúc C có padding riêng, phải dùng `ValueLayout`/`MemoryLayout` phù hợp, không mặc định native layout luôn trùng với wire format.

## 5. Đọc/ghi, copy, fill và slice

### 5.1. `get` / `set`: offset tính bằng **byte**

```java
segment.set(ValueLayout.JAVA_INT, 0L, 123);
int first = segment.get(ValueLayout.JAVA_INT, 0L);
```

`ValueLayout.JAVA_INT` biểu diễn `int` 4 byte theo byte order bản địa; đối số `0L` là **byte offset**. Khi offset là `4L` thì truy cập `int` thứ hai (nếu segment đủ dài).

### 5.2. `getAtIndex` / `setAtIndex`: chỉ số phần tử

```java
segment.setAtIndex(ValueLayout.JAVA_INT, 1L, 456);
int second = segment.getAtIndex(ValueLayout.JAVA_INT, 1L);
```

Ở đây chỉ số `1L` được scale theo `layout.byteSize()`; không cần viết `1L * 4L`. Hai nhóm method **không thể đổi qua lại một cách mù quáng**: một cái nhận *byte offset*, cái còn lại nhận *element index*.

### 5.3. `MemorySegment.copy` và `fill`

```java
// source và target có ít nhất 128 byte còn hợp lệ.
MemorySegment.copy(source, 0L, target, 0L, 128L);
target.fill((byte) 0);
```

`MemorySegment.copy` là phép copy có kiểm tra bounds và scope, thay cho việc gọi `Unsafe.copyMemory` bằng địa chỉ thô. `fill` ghi cùng một byte lên toàn vùng — gần với `Unsafe.setMemory`, nhưng giới hạn bởi `byteSize()`.

**Lưu ý bảo mật:** `fill((byte) 0)` hữu ích để ghi đè một vùng nhớ còn hợp lệ trước khi đóng, nhưng không tự chứng minh toàn bộ bản sao dữ liệu bí mật trong JVM, swap, native library hoặc thiết bị ngoại vi đã bị xóa.

### 5.4. `asSlice`: giới hạn chặt hơn

```java
// segment cần ít nhất 32 byte.
MemorySegment payload = segment.asSlice(8L, 12L);
System.out.println(payload.byteSize()); // 12
```

`payload` nhìn vào **12 byte bắt đầu tại offset 8**, dùng **cùng vùng nhớ nền và scope** với segment gốc, không sao chép dữ liệu. Nó **không sở hữu vùng nhớ mới**, nên không được vượt quá vòng đời của arena gốc. Đọc/ghi offset `12` trở đi trong payload sẽ bị kiểm tra bounds.

## 6. Chương trình Java 24 hoàn chỉnh: an toàn không gian và vòng đời

Tạo file **`OffHeapFfmDemo.java`**. Ví dụ không có thư viện C, không dùng `sun.misc.Unsafe` và không gọi FFM restricted methods:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;

public class OffHeapFfmDemo {
    // Chọn LITTLE_ENDIAN để biểu diễn dữ liệu nhất quán giữa các CPU.
    private static final ValueLayout.OfInt INT_LAYOUT =
            ValueLayout.JAVA_INT.withOrder(ByteOrder.LITTLE_ENDIAN);

    public static void main(String[] args) {
        int count = 8;
        long byteCount = Math.multiplyExact(
                (long) count, INT_LAYOUT.byteSize());
        MemorySegment expiredSegment;

        try (Arena arena = Arena.ofConfined()) {
            // Native memory, alignment theo int layout, tự đóng ở cuối try.
            MemorySegment data = arena.allocate(
                    byteCount, INT_LAYOUT.byteAlignment());
            data.fill((byte) 0);

            for (int i = 0; i < count; i++) {
                data.setAtIndex(INT_LAYOUT, i, i * 10);
            }

            long sum = 0;
            for (int i = 0; i < count; i++) {
                sum += data.getAtIndex(INT_LAYOUT, i);
            }
            System.out.println("sum=" + sum); // 280

            // Không copy: slice chỉ nhìn vào một vùng con của data.
            MemorySegment middle = data.asSlice(
                    2L * INT_LAYOUT.byteSize(),
                    3L * INT_LAYOUT.byteSize());
            System.out.println("slice="
                    + middle.getAtIndex(INT_LAYOUT, 0)
                    + "," + middle.getAtIndex(INT_LAYOUT, 2));
            // slice=20,40

            // Tạo một vùng riêng, copy và đọc dữ liệu.
            try (Arena destinationArena = Arena.ofConfined()) {
                MemorySegment destination = destinationArena.allocate(
                        byteCount, INT_LAYOUT.byteAlignment());
                MemorySegment.copy(data, 0L,
                        destination, 0L, byteCount);
                System.out.println("copyLast="
                        + destination.getAtIndex(INT_LAYOUT, 7));
                // copyLast=70
            }

            try {
                data.getAtIndex(INT_LAYOUT, count);
                throw new AssertionError("Không được vượt mảng");
            } catch (IndexOutOfBoundsException expected) {
                System.out.println("bounds=protected");
            }

            // Chỉ giữ Java wrapper để chứng minh segment hết hiệu lực.
            expiredSegment = data;
        }

        try {
            expiredSegment.getAtIndex(INT_LAYOUT, 0);
            throw new AssertionError("Không được dùng vùng đã đóng");
        } catch (IllegalStateException expected) {
            System.out.println("lifetime=protected");
        }
    }
}
```

### Biên dịch và chạy trên JDK 24

```bash
java -version
javac -version
javac --release 24 OffHeapFfmDemo.java
java OffHeapFfmDemo
```

**Không cần `--enable-preview`**, vì FFM đã final từ **JDK 22**. **Không cần `--enable-native-access`** cho ví dụ **chỉ cấp phát và truy cập segment thông thường qua `Arena`**; ở các mục sau sẽ phân biệt những FFM operations cần grant.

Với compiler JDK 25 và runtime JDK 25, dùng `javac --release 25 OffHeapFfmDemo.java` rồi `java OffHeapFfmDemo`. Không thay tên các lớp bằng API incubator cũ.

Đầu ra dự kiến (không cần phụ thuộc hệ điều hành):

```text
sum=280
slice=20,40
copyLast=70
bounds=protected
lifetime=protected
```

**Tính đúng đắn:** `sum` gồm 0+10+20+30+40+50+60+70 = 280, `middle` chứa các phần tử thứ 2, 3, 4 (giá trị 20, 30, 40), và `destination` là vùng **khác** nhưng có nội dung đã copy. Đọc phần tử thứ 8 của vùng chỉ có 8 phần tử bị từ chối. Sau khi arena đóng, `expiredSegment` không thể đọc lại vùng native đã giải phóng.

## 7. Các loại `Arena` và chính sách vòng đời

| Cơ chế | Đóng chủ động? | Thread nào truy cập? | Nên dùng khi nào? |
| --- | --- | --- | --- |
| `Arena.ofConfined()` | **Có**, `close()` hoặc try-with-resources | **Chỉ thread sở hữu** | Mặc định tốt cho xử lý cục bộ, request hoặc thuật toán có ranh giới rõ |
| `Arena.ofShared()` | **Có**, close được quản lý an toàn | Nhiều thread | Buffer off-heap được chia sẻ, cần phối hợp ownership/đồng bộ |
| `Arena.ofAuto()` | **Không**; GC quản lý vòng đời, không cam kết thời điểm | Nhiều thread | Khi không thể quản lý close rõ ràng, phải chấp nhận thời điểm giải phóng không xác định |
| `Arena.global()` | **Không**; không được đóng | Nhiều thread | Chỉ cho resource cần tồn tại suốt tiến trình, rất dễ giữ bộ nhớ quá lâu |

**Nên ưu tiên `ofConfined()`** ở bài toán chuyển đổi từ `allocateMemory/freeMemory`. Một `try-with-resources` bao quanh toàn bộ nghiệp vụ tự quản lý cleanup kể cả khi có exception.

### 7.1. Dùng sau khi đóng

```java
MemorySegment segment;
try (Arena arena = Arena.ofConfined()) {
    segment = arena.allocate(ValueLayout.JAVA_INT);
    segment.set(ValueLayout.JAVA_INT, 0, 42);
}
segment.get(ValueLayout.JAVA_INT, 0); // IllegalStateException
```

Ví dụ là fragment nằm trong một method. Với `Unsafe`, tương đương đọc con trỏ sau `freeMemory` có thể là **use-after-free gây sai dữ liệu hoặc crash**, không tự phát hiện bằng exception.

### 7.2. Confined arena không dành cho thread khác

```java
import java.lang.foreign.WrongThreadException;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(8);
    Thread child = Thread.startVirtualThread(() -> {
        try {
            segment.get(ValueLayout.JAVA_BYTE, 0);
        } catch (WrongThreadException expected) {
            System.out.println("Sai owner thread đã bị chặn");
        }
    });
    child.join();
}
```

Đây là đoạn code trong method **khai báo hoặc xử lý `InterruptedException`**. **Virtual thread không làm thay đổi quy tắc owner** của arena confined. Nếu thật sự cần đa thread, dùng `Arena.ofShared()` nhưng vẫn phải kiểm soát cập nhật đồng thời vào **cùng byte** (ví dụ locks/atomic `VarHandle`); shared scope **không tự bảo đảm dữ liệu không race**.

### 7.3. Đóng Shared Arena cũng cần phối hợp

`Arena.ofShared()` cho phép nhiều thread truy cập, nhưng nhà phát triển phải quyết định **thread nào chịu trách nhiệm đóng và thời điểm không còn tác vụ sử dụng**. Nếu một worker giữ `MemorySegment` sau khi arena đã đóng, lần truy cập sau có thể ném ngoại lệ. Dùng task lifecycle rõ ràng, chẳng hạn structured concurrency hoặc đợi `Future` hoàn thành trước khi đóng. **Không trả segment do confined arena cấp ra từ một method khi arena đã đóng**.

## 8. Thứ tự byte, alignment và layout có cấu trúc

### Byte order không phải chi tiết có thể bỏ qua

`ValueLayout.JAVA_INT` dùng **native byte order**. Nếu dữ liệu trao đổi giữa các máy, đọc/ghi file nhị phân hoặc giao thức yêu cầu little-endian, nên khai báo tường minh:

```java
import java.nio.ByteOrder;

ValueLayout.OfInt leInt =
        ValueLayout.JAVA_INT.withOrder(ByteOrder.LITTLE_ENDIAN);
```

Tương tự, một protocol dùng big-endian cần `ByteOrder.BIG_ENDIAN`. Không so sánh bytes từ `Unsafe.putInt(address, value)` ở hai kiến trúc khác nhau rồi mặc định sẽ giống nhau.

### Layout của struct C

Khi thay một block chứa nhiều field, `MemoryLayout` có thể mô tả cấu trúc và tạo `VarHandle` truy cập theo đường field:

```java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

MemoryLayout header = MemoryLayout.structLayout(
        ValueLayout.JAVA_INT.withName("size"),
        ValueLayout.JAVA_INT.withName("flags"));

VarHandle flagsHandle = header.varHandle(
        MemoryLayout.PathElement.groupElement("flags"));

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(header);
    flagsHandle.set(segment, 0L, 7); // base byte offset 0
    int flags = (int) flagsHandle.get(segment, 0L);
    System.out.println(flags); // 7
}
```

Đây là ví dụ **trong một method có import tương ứng**. Vì hai field đều 4 byte, thứ tự và alignment đơn giản. Với struct C thực tế cần xét **padding, ABI, alignment và cách native compiler bố trí field**, không suy ra từ “tổng kích thước các field”. `MemoryLayout` giúp biểu diễn và kiểm tra rõ hợp đồng, nhưng chỉ đúng khi layout bạn khai báo **khớp dữ liệu thực tế**.

## 9. Điều gì thuộc `VarHandle` thay vì FFM?

**Đừng chuyển việc truy cập field Java trên heap sang một địa chỉ native** chỉ để “khỏi dùng Unsafe”. Khi code cũ có:

```java
// Mã di sản minh họa; các biến oldObject, fieldOffset và unsafe
// chỉ thể hiện cách làm cũ, không phải lời khuyên tiếp tục.
int oldValue = unsafe.getInt(oldObject, fieldOffset);
```

Nếu muốn đọc/ghi một field Java và duy trì các bảo đảm của Java Memory Model, dùng **`VarHandle`**, hoặc API `AtomicInteger`/`AtomicReference` nếu phù hợp:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class Counter {
    volatile int value;

    static final VarHandle VALUE;
    static {
        try {
            VALUE = MethodHandles.lookup().findVarHandle(
                    Counter.class, "value", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    boolean incrementIfZero() {
        return VALUE.compareAndSet(this, 0, 1);
    }
}
```

`VarHandle` có các access modes `get`, `set`, `getVolatile`, `setRelease`, `compareAndSet`... phù hợp với Java Memory Model, **không đòi pointer offset nội bộ**. Với mảng Java, dùng phần tử `array[index]`, `VarHandle` cho array element hoặc `MemorySegment.ofArray(...)` khi cần giao diện segment trên **on-heap**. `MemorySegment.ofArray` **không cấp phát off-heap**.

**Lựa chọn theo nhu cầu:** Nếu code cũ dùng `Unsafe.copyMemory` để chuyển giữa heap và native, hãy xem xét `MemorySegment.copy` và việc biểu diễn mảng bằng heap segment; nếu code cũ dùng CAS trên Java object, dùng `VarHandle` thay vì tạo arena.

## 10. Cờ JVM của JEP 498: `allow`, `warn`, `debug`, `deny`

JDK 24 đưa ra tùy chọn:

```text
--sun-misc-unsafe-memory-access=allow|warn|debug|deny
```

| Chế độ | Hành vi | Khi sử dụng |
| --- | --- | --- |
| **`allow`** | Cho phép các memory-access methods, **không** in cảnh báo | Chỉ như biện pháp chuyển tiếp khẩn cấp; **không** giải quyết phụ thuộc API cũ. |
| **`warn`** | Cho phép, cảnh báo khi có lời gọi đầu tiên thuộc nhóm này trong **toàn JVM**, tối đa một lần | **Mặc định** JDK 24–27; hữu ích nhận biết có dependency cũ nhưng có thể thiếu call sites. |
| **`debug`** | Cho phép nhưng in **cảnh báo kèm stack trace cho mỗi lần gọi** | Tốt cho staging/test để xác định mã của ứng dụng hoặc dependency nào gọi `Unsafe`. |
| **`deny`** | Từ chối các memory-access methods bằng **`UnsupportedOperationException`** trên mỗi lần gọi | **Tốt cho CI/integration test** để chứng minh đã rời bỏ API bị deprecate-for-removal. |

Ví dụ với một ứng dụng **đã đóng gói** thành `app.jar`:

```bash
# Khảo sát toàn bộ các call sites trong môi trường test
java --sun-misc-unsafe-memory-access=debug -jar app.jar

# Kiểm thử tương thích với chính sách nghiêm ngặt tương lai
java --sun-misc-unsafe-memory-access=deny -jar app.jar

# Hành vi mặc định Java 24 (cảnh báo tối đa một lần)
java --sun-misc-unsafe-memory-access=warn -jar app.jar
```

`debug` có thể tạo **rất nhiều log**; không nên bật lâu dài trên production tải cao. Khi bật `deny`, chương trình có thể dừng do thư viện bên thứ ba sử dụng `Unsafe`, dù source của ứng dụng không có import `sun.misc.Unsafe`. Nếu gặp lỗi, ưu tiên **nâng phiên bản dependency** đã được chuyển sang API chuẩn hoặc thay thư viện; đừng vội hạ policy sang `allow` vĩnh viễn.

**Chú ý hai chế độ `deny` có tên khác nhau:**

| Cơ chế | Cờ liên quan | Khi vi phạm |
| --- | --- | --- |
| **JEP 498: memory access trong `sun.misc.Unsafe`** | `--sun-misc-unsafe-memory-access=deny` | **`UnsupportedOperationException`** |
| **JEP 472: JNI và restricted FFM native access** | `--illegal-native-access=deny` | **`IllegalCallerException`** |

**`--enable-native-access=ALL-UNNAMED` KHÔNG cấp phép đặc biệt cho `sun.misc.Unsafe`**, cũng như `--sun-misc-unsafe-memory-access=allow` KHÔNG cấp quyền JNI/FFM restricted operations. Hai chính sách **độc lập** và có thể cùng xuất hiện trong một ứng dụng.

## 11. Dùng FFM có cần `--enable-native-access` không?

Đây là câu hỏi quan trọng khi chuyển đổi:

**Không cần** `--enable-native-access` cho những thao tác FFM **an toàn có kiểm tra vùng và vòng đời** trong ví dụ `OffHeapFfmDemo`:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(64);
    segment.set(ValueLayout.JAVA_INT, 0, 123);
    System.out.println(segment.get(ValueLayout.JAVA_INT, 0));
}
```

Tuy nhiên **một số FFM methods được đánh dấu `@Restricted`**, chẳng hạn:

- **`SymbolLookup.libraryLookup(...)`**: nạp thư viện native.
- **`Linker.downcallHandle(...)`** và **`Linker.upcallStub(...)`**: tạo các lời gọi/callback native.
- **`MemorySegment.reinterpret(...)`** và cấu hình target layout của địa chỉ native: mở rộng quyền truy cập dựa vào giả định về con trỏ.

Đối với chúng, JEP 472 yêu cầu module được cấp native access, ví dụ:

```bash
java --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny \
     -jar app-that-calls-native.jar
```

Nếu native calls nằm trong một **named module** `com.acme.nativebridge`, cấp quyền cụ thể `--enable-native-access=com.acme.nativebridge` thay vì cấp cho toàn classpath. **Không dùng `--enable-preview` để sửa warning**, vì FFM đã final. Không dùng `--add-opens` để thay `--enable-native-access` vì chúng quản lý hai loại ranh giới khác nhau.

**Không phải mọi hoạt động trên off-heap đều an toàn tuyệt đối:** FFM hạn chế bug bounds/lifetime ở **Java side**; native functions nhận địa chỉ vẫn có thể thao tác sai và gây crash. Chỉ dùng những restricted methods khi thật sự cần và khi contract của native library đã được kiểm chứng.

## 12. Tìm phụ thuộc `Unsafe` trong thư viện, source và CI

### Bước 1 — Kiểm kê mã nguồn và thư viện

Tìm các mẫu đặc trưng như `sun.misc.Unsafe`, `allocateMemory`, `freeMemory`, `reallocateMemory`, `getInt(long)`, `putLong(long)`, `copyMemory`, `objectFieldOffset`. Nhận diện rõ cả **mã ứng dụng** lẫn dependency/transitive dependency.

Trên JDK 24, **`jdeps --jdk-internals`** có thể tìm các class trực tiếp phụ thuộc vào JDK internals trong một JAR:

```bash
jdeps --jdk-internals --recursive app.jar
```

Lưu ý: `jdeps` phân tích **static dependencies**, có thể bỏ sót việc truy cập `Unsafe` qua reflection, code sinh runtime, shaded JAR hoặc nhánh ít được gọi. Công cụ cũng có thể báo các JDK internals **khác Unsafe**. Kết hợp phân tích source, dependency reports và thực thi các integration test quan trọng với `debug`.

### Bước 2 — Dùng `debug` trong test để xác định caller

```bash
java --sun-misc-unsafe-memory-access=debug \
     -jar app.jar
```

Lọc các stack trace đầu tiên để xác định module/JAR, phiên bản và phương thức gây cảnh báo. Khi nhiều call sites cùng có một dependency gốc, ưu tiên cập nhật dependency; không tạo hàng loạt wrapper gọi Unsafe chỉ để giấu vị trí.

### Bước 3 — Chuyển đổi từng nhóm

| Loại hành vi cũ | API nên dùng | Kiểm thử bắt buộc |
| --- | --- | --- |
| `allocateMemory/freeMemory` | `Arena.ofConfined` + `arena.allocate` | Không leak, không dùng sau close, đủ headroom native |
| `get/putX(address)` | `MemorySegment.get/set` + `ValueLayout` | Bounds, byte order, alignment, số âm/overflow |
| `copyMemory/setMemory` | `MemorySegment.copy/fill` | Vùng chồng lấn, size=0, size tối đa, out-of-bounds |
| `get/putX(object, offset)` | `VarHandle` / `Atomic*` / Java array | Memory ordering, CAS, thread contention |
| Native ABI calls | FFM Linker/SymbolLookup (restricted) | Permission `--enable-native-access`, ABI, native library safety |

### Bước 4 — Kiểm thử `deny` trong CI

Sau khi các đường mã quan trọng được chuyển sang API chuẩn:

```bash
java --sun-misc-unsafe-memory-access=deny \
     -jar app.jar
```

Chạy **toàn bộ** integration tests và workload đại diện, không chỉ smoke test khởi động. Trong các thư viện chỉ khởi tạo Unsafe ở nhánh tùy chọn, ứng dụng có thể qua startup nhưng thất bại khi khách hàng dùng một tính năng hiếm. Khi thay đổi JDK/provider/dependency, chạy lại kiểm thử `deny`.

### Bước 5 — Theo dõi bộ nhớ native

Khi chuyển từ Unsafe sang FFM, kiểm tra **heap và native footprint** tách biệt. Tùy HotSpot/build có thể sử dụng:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
jcmd <PID> VM.native_memory summary
```

Thay `<PID>` bằng process ID hợp lệ, chỉ dùng `jcmd` khi được quyền attach. **NMT không nhất thiết quy kết mọi cấp phát FFM thành một category riêng**, và RSS còn bị ảnh hưởng bởi native libs, thread stacks, mapped files và cơ chế của OS. Không xem `Runtime.totalMemory() - freeMemory()` là số byte off-heap đang chiếm.

## 13. Lỗi thường gặp khi migration

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| JVM vẫn cảnh báo `sun.misc.Unsafe` | Một dependency chưa cập nhật hoặc còn đường dùng memory-access methods | Dùng `debug` tìm stack trace; nâng dependency/chuyển sang FFM, đừng ẩn warning. |
| `UnsupportedOperationException` khi bật `--sun-misc-unsafe-memory-access=deny` | Vẫn có lời gọi memory-access methods bị cấm | Tìm caller và thay API. Đây không phải lỗi JNI permission. |
| `IllegalCallerException` với FFM restricted method | Module không có `--enable-native-access` khi `--illegal-native-access=deny` | Cấp đúng named module hoặc `ALL-UNNAMED`; không đổi flag Unsafe. |
| `IndexOutOfBoundsException` khi đọc segment | Byte offset/index vượt `byteSize` | Tính bytes bằng `Math.multiplyExact`; kiểm tra slice/kiểu dữ liệu. |
| `IllegalStateException` sau `arena.close()` | Segment đã hết vòng đời | Bảo đảm mọi work hoàn thành trước khi đóng arena. |
| `WrongThreadException` trên virtual thread khác | Segment do `Arena.ofConfined` tạo chỉ truy cập từ owner thread | Giữ operation cùng thread hoặc chọn `ofShared` có phối hợp ownership. |
| `IllegalArgumentException` do alignment | Layout không tương thích với offset/địa chỉ | Dùng `arena.allocate(bytes, layout.byteAlignment())`, kiểm tra offset/cấu trúc. |
| Binary format bị đảo byte | `JAVA_INT` dùng native byte order, nhưng format yêu cầu endian cố định | `withOrder(ByteOrder.LITTLE_ENDIAN/BIG_ENDIAN)`. |
| Native RSS tăng dù heap `-Xmx` không đổi | FFM/Unsafe allocations nằm ngoài Java heap, native buffers vẫn bị giữ | Đóng arena đúng lúc, đo RSS/NMT và ownership. |
| `Arena.ofAuto()` không giải phóng ngay | Cleanup phụ thuộc GC reachability, không deterministic | Ưu tiên confined/shared arena explicit close khi tài nguyên quan trọng. |
| Dùng `MemorySegment.allocateNative` mà compiler báo lỗi | Copy ví dụ preview/incubator cũ | Dùng `Arena.allocate(...)` trong package `java.lang.foreign` final. |
| Code field Java chuyển sang FFM rồi mất CAS semantics | Nhầm off-heap với on-heap access | Dùng `VarHandle`, `Atomic*` đúng kiểu. |
| `--enable-native-access` không xóa warning Unsafe | Hai chính sách khác nhau | Thay Unsafe memory methods; không dùng native permission để né JEP 498. |
| Benchmark mới chậm hơn code cũ | Kiểm tra bounds/scope, cache locality, JIT, thay đổi allocation lifecycle | Dùng JMH/tải thật, chứng minh correctness rồi mới tối ưu; không bỏ safety để lấy số đo. |

## 14. Nguyên tắc tối ưu mà vẫn giữ đúng đắn

FFM có **overhead kiểm tra bounds/scope** nhất định; trên JVM hiện đại, JIT có thể tối ưu nhiều phép kiểm tra trong vòng lặp nhưng hiệu quả phụ thuộc workload. **Không khẳng định FFM luôn nhanh hơn hoặc chậm hơn Unsafe** mà chưa đo.

Để benchmark công bằng:

1. Dùng **cùng phiên bản JDK**, CPU, kiến trúc, GC, heap, container limits và payload nhị phân.
2. Tách chi phí **cấp phát/đóng arena** khỏi chi phí **đọc/ghi trong vòng nóng**.
3. Dùng **JMH** hoặc phép đo đủ warm-up, tránh JIT loại bỏ tính toán; kiểm tra checksum.
4. Đo cả **native RSS**, allocation rate, CPU, throughput, p50/p95/p99 latency và lỗi.
5. Kiểm thử trường hợp `size=0`, size sát giới hạn, overflow, offset âm, offset chưa alignment, đọc sau close, shared concurrency.
6. Nếu yêu cầu an toàn dữ liệu, kiểm tra các bản sao dữ liệu, thời điểm đóng/zeroing, giao diện native và chiến lược xử lý lỗi.

**Không tạo một `Arena` mới cho mỗi phép đọc `int`**; hãy chọn lifecycle theo một operation/request/batch, sau đó đọc/ghi nhiều lần khi arena còn sống. Ngược lại, **không dùng `Arena.global()` chỉ để tránh đóng**, vì có thể giữ native memory suốt đời tiến trình.

## 15. Bài tập tự kiểm chứng

1. **Đổi đơn vị:** Vùng chứa 100 `int` cần bao nhiêu byte? **400 byte** nếu mỗi `int` là 4 byte; dùng `Math.multiplyExact(100L, ValueLayout.JAVA_INT.byteSize())`.
2. **Offset hay index:** `segment.get(ValueLayout.JAVA_INT, 2L)` và `getAtIndex(ValueLayout.JAVA_INT, 2L)` có giống nhau không? **Không**; `get` dùng byte offset 2 (có thể sai alignment), `getAtIndex` dùng byte offset 8.
3. **After close:** Vì sao `segment.get(...)` sau `arena.close()` ném `IllegalStateException`? Vì scope không còn sống, nên API chặn use-after-free.
4. **Hai thread:** Có thể đưa segment của `Arena.ofConfined()` sang virtual thread con không? **Không an toàn theo owner rule**; thường bị `WrongThreadException`. `ofShared` cho phép đa thread nhưng không tự đồng bộ hóa dữ liệu.
5. **Cờ deny:** Khi gọi `Unsafe.allocateMemory` dưới `--sun-misc-unsafe-memory-access=deny`, ngoại lệ gì? **`UnsupportedOperationException`**, không phải `IllegalCallerException`.
6. **Native access:** `Arena.ofConfined().allocate(...)` có cần `--enable-native-access` không? **Không**. `SymbolLookup.libraryLookup(...)` có thể cần vì restricted.
7. **Byte order:** Tại sao lưu `int` bằng `JAVA_INT` có thể không tạo cùng chuỗi byte trên hai loại CPU? Vì dùng native byte order; cần `withOrder(...)` cho format cố định.
8. **Tìm code cũ:** Vì sao `jdeps --jdk-internals` không đủ? Vì phân tích tĩnh có thể bỏ sót reflection/dynamic-generated paths; cần thêm `debug` và integration tests.
9. **Phiên bản:** JDK 24 đã xóa `sun.misc.Unsafe` chưa? **Chưa**. JDK 24 bắt đầu cảnh báo nhóm memory-access methods đã deprecated-for-removal từ JDK 23.

### Checklist trước khi merge migration

- [ ] Nhận diện mọi vùng off-heap cần chuyển: allocation, access, copy, fill, free, ownership.
- [ ] Dùng FFM chính thức `java.lang.foreign`; tránh `jdk.incubator.foreign`/`ResourceScope`/`allocateNative` cũ.
- [ ] Tính số byte/alignment bằng `ValueLayout`, dùng `Math.multiplyExact` khi tính kích thước.
- [ ] Dùng `Arena.ofConfined()`/`ofShared()` với ownership/lifetime tường minh, tránh leak.
- [ ] Kiểm tra bounds, after-close, cross-thread và buffer format endian.
- [ ] Chỉ dùng `VarHandle` cho Java field/CAS thay vì port mù sang segment.
- [ ] Phân biệt `--sun-misc-unsafe-memory-access` với `--illegal-native-access`.
- [ ] Tìm usage trong **transitive dependencies**, chạy `debug` trên staging.
- [ ] CI có `--sun-misc-unsafe-memory-access=deny` và integration tests bao phủ nhánh ít gọi.
- [ ] Không dùng `allow` lâu dài; cập nhật dependency và ghi rõ chính sách nâng JDK.
- [ ] Benchmark cả native memory/RSS, correctness, latency và hiệu năng trên JDK đích.

## Tài liệu chính thức, còn áp dụng

1. [OpenJDK — JEP 498: Warn upon Use of Memory-Access Methods in `sun.misc.Unsafe`](https://openjdk.org/jeps/498): cảnh báo runtime từ Java 24 và lộ trình loại bỏ nhóm memory-access methods.
2. [OpenJDK — JEP 471: Deprecate the Memory-Access Methods in `sun.misc.Unsafe` for Removal](https://openjdk.org/jeps/471): deprecated-for-removal từ JDK 23, API thay thế FFM/VarHandle.
3. [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454): FFM thành API chuẩn trong Java 22.
4. [Oracle Java 24 — The `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): `--sun-misc-unsafe-memory-access=allow/warn/debug/deny`, mặc định `warn` và ngoại lệ ở `deny`.
5. [Oracle Java 27 — The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `warn` vẫn là mặc định, chưa đổi sang `deny` tính đến tháng 11/2026.
6. [Oracle Java 24 — `java.lang.foreign` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/foreign/package-summary.html): mô hình memory segments, arenas, layouts và var handles.
7. [Oracle Java 24 — `Arena`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/foreign/Arena.html): confined/shared/auto/global và chính sách close.
8. [Oracle Java 24 — `MemorySegment`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/foreign/MemorySegment.html): `get`/`set`, `getAtIndex`, `copy`, `fill`, `asSlice`, bounds/lifetime checks.
9. [Oracle Java 24 — Memory Segments and Arenas](https://docs.oracle.com/en/java/javase/24/core/memory-segments-and-arenas.html): hướng dẫn FFM chính thức, mẫu `try (Arena arena = Arena.ofConfined())`.
10. [Oracle Java 27 — Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): khuyến nghị bỏ phụ thuộc `sun.misc.Unsafe` trước khi các phương thức bị loại bỏ.
