# Thao tác nguyên tử và điều kiện hỗ trợ từng access mode

`VarHandle` cung cấp cách truy cập một biến với các mức nguyên tử và thứ tự bộ nhớ khác nhau. Một handle có thể tham chiếu field, phần tử array hoặc giá trị trong vùng nhớ được mô tả bằng Foreign Function & Memory API. Mỗi lần đọc, ghi hay cập nhật, chương trình chọn một **access mode** cụ thể như `getAcquire`, `setRelease`, `compareAndSet` hoặc `getAndAdd`.

Điều cần phân biệt là **atomicity** và **memory ordering**. Atomicity bảo đảm một thao tác được quan sát như một đơn vị không bị xé nhỏ; ordering quy định thao tác đó được sắp xếp thế nào so với các lần đọc, ghi khác giữa các thread. Một access mode có thể cung cấp một hoặc cả hai bảo đảm, tùy loại thao tác.

## 1. Trạng thái API và phạm vi sử dụng

`VarHandle` được đưa vào Java 9 và là API ổn định trong `java.lang.invoke`. Các access mode trong bài đều thuộc API chuẩn, không cần bật preview trên JDK hiện hành. `MemoryLayout` và các VarHandle truy cập `MemorySegment` thuộc Foreign Function & Memory API, đã ổn định từ JDK 22 theo JEP 454.

Không cần dùng API nội bộ như `sun.misc.Unsafe` để thực hiện các thao tác nguyên tử phổ biến. Với bộ đếm hoặc tham chiếu đơn giản, `AtomicInteger`, `AtomicLong`, `AtomicReference` vẫn là lựa chọn cấp cao dễ đọc. `VarHandle` hữu ích khi cần truy cập trực tiếp field, array hoặc vùng nhớ có cấu trúc, hay khi cần chọn memory ordering chi tiết.

## 2. Một VarHandle mô tả biến và tọa độ truy cập

Mỗi `VarHandle` có:

- **Variable type**: kiểu của giá trị được đọc hoặc ghi, có thể là primitive hoặc reference.
- **Coordinate types**: các đối số xác định biến cụ thể cần truy cập, chẳng hạn instance chứa field hoặc array cùng chỉ số phần tử.
- **Supported access modes**: tập thao tác được factory method hỗ trợ cho loại biến đó.

Ví dụ, VarHandle cho field instance có coordinate type là class chứa field; VarHandle cho phần tử array có hai tọa độ là array và chỉ số `int`; VarHandle cho static field không cần tọa độ. Khi gọi access mode, các kiểu đối số và kiểu trả về phải khớp với access mode type của handle.

Có thể tạo handle bằng `MethodHandles.Lookup` hoặc factory method tương ứng:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class Counter {
    int value;

    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup().findVarHandle(
                Counter.class, "value", int.class
            );
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }
}
```

`findVarHandle` kiểm tra quyền truy cập khi tạo handle. Một handle có quyền truy cập field private nên được giữ trong phạm vi tin cậy; không chia sẻ nó cho code không tin cậy nếu việc đọc hoặc thay đổi field đó có thể gây hại.

## 3. Các nhóm access mode

VarHandle phân access mode thành năm nhóm:

| Nhóm | Phương thức tiêu biểu | Kết quả |
| --- | --- | --- |
| Read | `get`, `getOpaque`, `getAcquire`, `getVolatile` | Đọc giá trị với ordering được chọn |
| Write | `set`, `setOpaque`, `setRelease`, `setVolatile` | Ghi giá trị với ordering được chọn |
| Atomic update | `compareAndSet`, `compareAndExchange`, `getAndSet` và các biến thể | Cập nhật có điều kiện hoặc thay thế giá trị một cách nguyên tử |
| Numeric atomic update | `getAndAdd` và các biến thể | Cộng nguyên tử, trả về giá trị cũ |
| Bitwise atomic update | `getAndBitwiseOr`, `getAndBitwiseAnd`, `getAndBitwiseXor` và các biến thể | Cập nhật bit hoặc boolean một cách nguyên tử |

Các access mode của nhóm atomic update, numeric atomic update và bitwise atomic update đều kết hợp cập nhật nguyên tử với memory ordering được chỉ định trong tên phương thức. Một thao tác nguyên tử không có nghĩa là mọi thao tác khác trên các biến liên quan cũng tự động được sắp xếp theo thứ tự mong muốn.

## 4. Plain, Opaque, Acquire/Release và Volatile

Đây là các mức ordering chính dùng cho read và write:

| Mode | Phương thức đọc | Phương thức ghi | Atomicity và ordering |
| --- | --- | --- | --- |
| Plain | `get` | `set` | Không tạo ordering quan sát được với thread khác. `get`/`set` chỉ được bảo đảm bitwise atomic cho reference và primitive tối đa 32 bit; `long`/`double` có ngoại lệ trên nền tảng 32 bit. |
| Opaque | `getOpaque` | `setOpaque` | Bitwise atomic và nhất quán theo thứ tự truy cập đối với cùng biến; không tạo quan hệ ordering rộng giữa các biến khác nhau. |
| Acquire/Release | `getAcquire` | `setRelease` | Acquire bảo đảm các truy cập sau nó không bị sắp xếp trước lần đọc; Release bảo đảm các truy cập trước nó không bị sắp xếp sau lần ghi. Cặp Release/Acquire phù hợp để công bố dữ liệu. |
| Volatile | `getVolatile` | `setVolatile` | Ordering như truy cập `volatile`; các volatile operation được đặt trong một total order theo Java Memory Model. |

Các access mode read/write được hỗ trợ, ngoại trừ `get` và `set`, cung cấp atomic access cho reference và tất cả primitive type. Với `get`/`set`, atomicity cho `long` và `double` không được bảo đảm trên nền tảng 32 bit; các loại khác có bảo đảm bitwise atomic theo Javadoc.

### Công bố dữ liệu bằng Release và Acquire

Một thread có thể ghi dữ liệu trước, sau đó dùng Release để công bố rằng dữ liệu đã sẵn sàng. Thread khác dùng Acquire để đọc tín hiệu; nếu nó quan sát được giá trị được công bố, các lần ghi trước Release sẽ hiển thị cho các lần đọc sau Acquire.

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class MessageBox {
    int payload;
    boolean ready;

    private static final VarHandle READY;

    static {
        try {
            READY = MethodHandles.lookup().findVarHandle(
                MessageBox.class, "ready", boolean.class
            );
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    void publish(int value) {
        payload = value;
        READY.setRelease(this, true);
    }

    int readWhenReady() {
        if ((boolean) READY.getAcquire(this)) {
            return payload;
        }
        return -1;
    }
}
```

Ví dụ giả định chỉ một thread ghi `payload` trước khi công bố và các thread đọc không sửa trường này. Release/Acquire tạo quan hệ cần thiết để reader thấy payload đã được ghi. Nếu dữ liệu tiếp tục bị nhiều thread cùng thay đổi, cần một giao thức đồng bộ đầy đủ hơn.

## 5. Atomic update: CAS, compare-and-exchange và get-and-set

Các thao tác này đọc giá trị hiện tại và cập nhật trong một thao tác nguyên tử:

| Phương thức | Hành vi | Memory semantics |
| --- | --- | --- |
| `compareAndSet(expected, newValue)` | Ghi `newValue` nếu giá trị hiện tại khớp `expected`; trả `true` nếu thành công | Volatile read và volatile write |
| `compareAndExchange(expected, newValue)` | Như CAS nhưng trả về witness value đã đọc | Volatile read và volatile write |
| `compareAndExchangeAcquire(...)` | Trả witness value; phần đọc có Acquire, phần ghi là plain | Acquire read + plain write |
| `compareAndExchangeRelease(...)` | Trả witness value; phần đọc là plain, phần ghi có Release | Plain read + Release write |
| `getAndSet(newValue)` | Ghi giá trị mới và trả về giá trị cũ | Volatile read và volatile write |
| `getAndSetAcquire(...)` | Thay thế giá trị, trả giá trị cũ | Acquire read + plain write |
| `getAndSetRelease(...)` | Thay thế giá trị, trả giá trị cũ | Plain read + Release write |

Các biến thể `weakCompareAndSet` gồm:

- `weakCompareAndSetPlain`: plain read/write semantics.
- `weakCompareAndSetAcquire`: Acquire read, plain write.
- `weakCompareAndSetRelease`: plain read, Release write.
- `weakCompareAndSet`: volatile read/write semantics.

Weak CAS có thể thất bại giả (*spurious failure*) ngay cả khi giá trị hiện tại bằng expected. Khi dùng trong vòng lặp, hãy luôn kiểm tra giá trị trả về và thử lại nếu thuật toán yêu cầu cập nhật chắc chắn. Với mã thông thường, `compareAndSet` thường dễ dùng hơn.

Ví dụ tăng bộ đếm có giới hạn:

```java
// Đặt phương thức này bên trong class Counter ở ví dụ trước.
static int incrementIfBelow(Counter counter, int limit) {
    for (;;) {
        int current = (int) VALUE.getVolatile(counter);
        if (current >= limit) {
            return current;
        }

        if (VALUE.compareAndSet(counter, current, current + 1)) {
            return current + 1;
        }
        // Một thread khác đã cập nhật; đọc lại và thử lần nữa.
    }
}
```

CAS trên reference so sánh identity bằng `==`, không gọi `equals()`. Với primitive `float` và `double`, các atomic update access mode dùng biểu diễn bit để so sánh. Do đó `+0.0` và `-0.0` khác nhau, và hai giá trị NaN có thể mang bit pattern khác nhau.

## 6. Numeric atomic update

`getAndAdd`, `getAndAddAcquire` và `getAndAddRelease` cộng giá trị mới vào giá trị hiện tại một cách nguyên tử và trả về giá trị trước khi cộng.

| Kiểu biến | `getAndAdd` được hỗ trợ cho field/array? | Ghi chú |
| --- | --- | --- |
| `byte`, `short`, `char`, `int`, `long` | Có | Cập nhật trên chính kiểu biến, không phải một chuỗi đọc rồi ghi riêng rẽ |
| `float`, `double` | Có | Atomic update dùng bit representation khi so sánh giá trị trong quá trình cập nhật |
| `boolean` | Không | Không phải kiểu số |
| Reference như `String` hoặc `Object` | Không | Dùng CAS/getAndSet nếu cần thay reference |

Ví dụ tăng một field `long`:

```java
// Đặt trong class sở hữu field long và handle TOTAL.
private static final VarHandle TOTAL = ...; // handle của field long

long previous = (long) TOTAL.getAndAdd(this, 5L);
long current = previous + 5L;
```

Không thay `getAndAdd` bằng cặp `get` rồi `set` nếu nhiều thread cùng cập nhật. Hai thread có thể cùng đọc một giá trị cũ và ghi đè kết quả của nhau, làm mất lần tăng (*lost update*).

## 7. Bitwise atomic update

Các phương thức `getAndBitwiseOr`, `getAndBitwiseAnd`, `getAndBitwiseXor` cùng các biến thể Acquire/Release cập nhật mask một cách nguyên tử và trả giá trị cũ.

Với field và array, các kiểu được hỗ trợ là:

- `boolean`: thao tác tương ứng là logical OR, AND, XOR.
- `byte`, `short`, `char`, `int`, `long`: thao tác bitwise trên giá trị nguyên.
- `float`, `double` và reference: không hỗ trợ bitwise atomic update.

Ví dụ đặt một cờ trong bit field:

```java
// Đặt trong class sở hữu field int và handle FLAGS.
private static final VarHandle FLAGS = ...; // handle của field int
static final int READY = 1 << 0;
static final int CLOSED = 1 << 1;

void markReady() {
    FLAGS.getAndBitwiseOr(this, READY);
}

void clearReady() {
    FLAGS.getAndBitwiseAnd(this, ~READY);
}
```

Nếu nhiều thread cùng cập nhật các cờ, bitwise atomic update tránh mất các bit do thao tác đọc-sửa-ghi không nguyên tử.

## 8. Điều kiện hỗ trợ theo loại VarHandle

Không phải mọi factory method đều hỗ trợ mọi access mode. Điều kiện phụ thuộc kiểu biến, khả năng ghi, alignment và loại bộ nhớ nền.

### Field instance và static field

`MethodHandles.Lookup.findVarHandle(...)` tạo handle cho field instance; `findStaticVarHandle(...)` tạo handle cho static field. Với cả hai loại field:

| Điều kiện | Access mode bị ảnh hưởng |
| --- | --- |
| Field là `final` | Không hỗ trợ write, atomic update, numeric atomic update và bitwise atomic update; các read mode vẫn có thể dùng |
| Kiểu field là `byte`, `short`, `char`, `int`, `long`, `float`, `double` | Numeric atomic update được hỗ trợ |
| Kiểu field là `boolean`, `byte`, `short`, `char`, `int`, `long` | Bitwise atomic update được hỗ trợ |
| Kiểu field là reference | Atomic update như CAS, compare-and-exchange và get-and-set được hỗ trợ nếu field có thể ghi; không có numeric/bitwise update |

Với field `float` hoặc `double`, numeric và atomic update access mode so sánh giá trị theo bit representation. Khi dùng `compareAndSet` hoặc `compareAndExchange`, cần lưu ý NaN và signed zero có thể làm phép so sánh thất bại ngoài dự kiến.

### Array element VarHandle

`MethodHandles.arrayElementVarHandle(arrayClass)` tạo handle có hai coordinate: array và index. Điều kiện hỗ trợ numeric và bitwise update theo component type giống field:

| Component type | Atomic update chung (CAS/exchange/get-set) | Numeric update | Bitwise update |
| --- | --- | --- | --- |
| Reference | Có | Không | Không |
| `boolean` | Có | Không | Có, theo logic |
| `byte`, `short`, `char`, `int`, `long` | Có | Có | Có |
| `float`, `double` | Có | Có | Không |

Array reference không được null và index phải nằm trong giới hạn. Truy cập sai tọa độ có thể ném `NullPointerException` hoặc `ArrayIndexOutOfBoundsException`, độc lập với việc access mode có được hỗ trợ hay không.

### Byte array view VarHandle

`MethodHandles.byteArrayViewVarHandle(...)` diễn giải một `byte[]` như các phần tử `short`, `char`, `int`, `long`, `float` hoặc `double` theo byte order đã chọn. Loại handle này **chỉ hỗ trợ plain `get` và `set`**. Các access mode khác, bao gồm volatile, CAS, numeric và bitwise update, ném `UnsupportedOperationException`.

Do byte offset có thể không thẳng hàng với kích thước kiểu dữ liệu, không dùng byte-array view handle để giả định thao tác trên `long` hoặc `double` luôn nguyên tử; truy cập plain trên dữ liệu rộng có thể bị word tearing.

### ByteBuffer view VarHandle

`MethodHandles.byteBufferViewVarHandle(...)` cũng diễn giải buffer theo kiểu primitive khác `byte`, nhưng điều kiện hỗ trợ phụ thuộc loại buffer và offset:

| Trường hợp | Điều kiện access mode |
| --- | --- |
| Heap `ByteBuffer` | Luôn unaligned; chỉ plain `get` và `set` được hỗ trợ. Các mode khác ném `IllegalStateException`. |
| Direct `ByteBuffer`, offset misaligned | Chỉ `get` và `set`; các mode khác ném `IllegalStateException`. Atomicity chỉ được bảo đảm theo đơn vị căn chỉnh thấp hơn mà địa chỉ và kích thước truy cập cho phép. |
| Direct `ByteBuffer`, offset aligned | Read/write modes cho mọi kiểu view; atomic update cho `int`, `long`, `float`, `double`; numeric và bitwise atomic update cho `int`, `long`. `get`/`set` với `long`/`double` vẫn không có atomicity guarantee. |

Có thể kiểm tra alignment của offset bằng `ByteBuffer.alignmentOffset(index, sizeOfType)`. Với direct buffer misaligned, mức atomicity thấp nhất được bảo đảm phụ thuộc lũy thừa hai lớn nhất chia hết cho `gcd(địa chỉ nền, kích thước truy cập)`. Nếu buffer là read-only, các thao tác ghi có thể ném `ReadOnlyBufferException`. Mọi truy cập cũng phải nằm trong giới hạn `limit()` của buffer.

### VarHandle tạo từ MemoryLayout / ValueLayout

Foreign Function & Memory API có thể tạo VarHandle từ `MemoryLayout.varHandle(...)` hoặc `ValueLayout.varHandle()`. Khả năng hỗ trợ phụ thuộc carrier type `T`, alignment constraint `A` và access size `S` của layout.

Handle được xem là aligned khi `A >= S`. Với layout aligned, JDK bảo đảm:

| Nhóm | Kiểu được bảo đảm hỗ trợ |
| --- | --- |
| Read/write | Mọi carrier type; riêng `get`/`set` với `long`, `double`, `MemorySegment` không có atomicity guarantee |
| Atomic update | `int`, `long`, `float`, `double`, `MemorySegment` |
| Numeric atomic update | `int`, `long`, `MemorySegment` |
| Bitwise atomic update | `int`, `long`, `MemorySegment` |

Nếu `A < S`, handle unaligned và chỉ hỗ trợ `get`/`set`; các mode khác ném `UnsupportedOperationException`. Ngay cả `get`/`set` trên handle unaligned cũng có thể bị word tearing. Khi truy cập `MemorySegment`, còn phải tuân thủ alignment của địa chỉ thực, giới hạn segment và lifetime của vùng nhớ.

Ví dụ dùng `ValueLayout.JAVA_INT` có kích thước và alignment tự nhiên 4 byte:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(ValueLayout.JAVA_INT);
    VarHandle value = ValueLayout.JAVA_INT.varHandle();

    value.set(segment, 0L, 40);
    int previous = (int) value.getAndAdd(segment, 0L, 2);
    int current = (int) value.get(segment, 0L);
    // previous = 40, current = 42
}
```

`ValueLayout.JAVA_INT_UNALIGNED` có alignment 1 byte; không thể dùng nó cho các atomic update access mode. Chọn layout aligned khi cần atomic access trên vùng nhớ native.

## 9. Kiểm tra access mode trước khi gọi

VarHandle cung cấp `isAccessModeSupported(VarHandle.AccessMode)` để kiểm tra một mode có được hỗ trợ bởi handle hay không. `get` luôn được hỗ trợ; các mode khác tùy thuộc factory method và điều kiện của biến.

```java
if (!VALUE.isAccessModeSupported(VarHandle.AccessMode.GET_AND_ADD)) {
    throw new UnsupportedOperationException(
        "This VarHandle does not support atomic addition"
    );
}

int oldValue = (int) VALUE.getAndAdd(counter, 1);
```

`accessModeType(mode)` trả về `MethodType` mô tả chính xác coordinate, tham số và kiểu trả về của mode. `varType()` và `coordinateTypes()` cũng hữu ích khi xây dựng framework hoặc kiểm tra handle tổng quát.

Kiểm tra `isAccessModeSupported` không thay thế kiểm tra đối số thực tế. Một mode có thể được hỗ trợ nhưng lời gọi vẫn thất bại vì sai kiểu, sai tọa độ, index ngoài giới hạn, buffer read-only, alignment của offset hoặc segment đã hết lifetime.

Các lỗi thường gặp:

| Exception | Nguyên nhân thường gặp |
| --- | --- |
| `UnsupportedOperationException` | Factory không hỗ trợ mode; field final; byte-array view chỉ cho plain access; memory layout unaligned |
| `WrongMethodTypeException` | Kiểu đối số hoặc kiểu trả về tại call site không khớp access mode type |
| `ClassCastException` | Reference được truyền không khớp kiểu biến hoặc kiểu coordinate |
| `IllegalStateException` | Truy cập ByteBuffer view bằng mode không plain tại offset misaligned |
| `ReadOnlyBufferException` | Thử ghi vào read-only ByteBuffer |
| `IndexOutOfBoundsException` | Array index hoặc ByteBuffer offset vượt giới hạn |

## 10. Access mode ghi đè modifier `volatile` của field

Nếu field được khai báo `volatile`, VarHandle không tự động ép mọi lần truy cập thành volatile. Access mode được gọi mới quyết định memory semantics của lần truy cập đó. Ví dụ, gọi `get()` trên VarHandle trỏ đến field `volatile` vẫn là plain read; gọi `getAcquire()` hoặc `getVolatile()` mới yêu cầu ordering tương ứng.

Trộn plain, opaque, acquire/release và volatile trên cùng biến cần có thiết kế memory model rõ ràng. Nếu không, Java Memory Model có thể cho phép kết quả bất ngờ. Nên ghi rõ giao thức producer/consumer và chọn cặp access mode tương ứng thay vì nâng tất cả thao tác lên volatile một cách máy móc.

## 11. Chọn access mode theo yêu cầu

| Nhu cầu | Access mode nên cân nhắc |
| --- | --- |
| Đọc/ghi đơn luồng hoặc không cần đồng bộ với thread khác | `get` / `set` |
| Cần atomic access và coherence trên cùng biến, nhưng không cần ordering giữa các biến | `getOpaque` / `setOpaque` |
| Công bố dữ liệu từ producer sang consumer | `setRelease` kết hợp `getAcquire` |
| Cần semantics như `volatile` | `getVolatile` / `setVolatile` |
| Thay giá trị chỉ khi còn bằng giá trị kỳ vọng | `compareAndSet` |
| Cần biết witness value khi compare/exchange | `compareAndExchange` hoặc biến thể Acquire/Release |
| Cập nhật bộ đếm số | `getAndAdd` hoặc biến thể phù hợp |
| Cập nhật nhiều cờ bit | `getAndBitwiseOr/And/Xor` hoặc biến thể phù hợp |

Đừng chọn mode mạnh hơn mức cần thiết nếu chưa hiểu chi phí và semantics; nhưng cũng không dùng plain access chỉ vì muốn nhanh khi thuật toán cần đồng bộ giữa thread. Atomic update cũng không mặc nhiên lock-free trên mọi nền tảng; API quy định semantics nguyên tử, không hứa một triển khai luôn dùng một lệnh CPU duy nhất.

## 12. Những lỗi thường gặp

- **Coi atomicity và ordering là một:** một thao tác atomic không tự tạo happens-before cho dữ liệu khác. Chọn acquire/release hoặc volatile khi cần công bố dữ liệu.
- **Dùng `get` rồi `set` để tăng bộ đếm:** hai thao tác riêng không tạo thành một phép cộng nguyên tử; dùng `getAndAdd` hoặc CAS loop.
- **Dùng CAS trên reference với kỳ vọng gọi `equals`:** CAS so sánh identity, không so sánh nội dung object.
- **Cho rằng field `volatile` khiến mọi VarHandle access đều volatile:** access mode cụ thể ghi đè memory semantics khai báo của field.
- **Gọi write/update trên field `final`:** các mode đó không được hỗ trợ.
- **Dùng numeric update cho reference hoặc boolean:** numeric atomic update chỉ có trên các kiểu số được factory hỗ trợ.
- **Dùng bitwise update cho float/double:** các kiểu này không hỗ trợ bitwise atomic update.
- **Bỏ qua float/double bit representation:** NaN và `-0.0`/`+0.0` có thể khiến CAS không thành công như suy đoán từ toán tử `==`.
- **Dùng byte-array view như một atomic integer:** factory này chỉ hỗ trợ plain `get`/`set`.
- **Dùng heap ByteBuffer view cho CAS:** heap buffer luôn unaligned; các mode ngoài plain sẽ thất bại.
- **Dùng memory layout unaligned cho atomic update:** chỉ `get`/`set` được hỗ trợ và vẫn có nguy cơ word tearing.
- **Chỉ kiểm tra mode mà không kiểm tra tọa độ:** mode được hỗ trợ không có nghĩa array index, buffer offset hay segment lifetime hợp lệ.
- **Tự cho rằng atomic đồng nghĩa lock-free:** Javadoc bảo đảm semantics của access mode, không cam kết triển khai lock-free.

## 13. Quy trình áp dụng an toàn

1. Xác định biến cần truy cập: field, array element, ByteBuffer view hay MemorySegment.
2. Tạo VarHandle bằng factory phù hợp và kiểm tra quyền truy cập khi tạo handle.
3. Kiểm tra variable type, coordinate types và tập access mode được factory hỗ trợ.
4. Xác định thuật toán cần atomicity, ordering hay cả hai.
5. Chọn mode cụ thể; với producer/consumer, mô tả rõ cặp Release/Acquire hoặc Volatile.
6. Với numeric/bitwise update, xác nhận kiểu biến nằm trong tập hỗ trợ.
7. Với buffer và memory layout, kiểm tra alignment, read-only state, bounds và lifetime.
8. Dùng `isAccessModeSupported` để kiểm tra khả năng của handle và kiểm tra cả đối số ở runtime.
9. Kiểm thử trên môi trường triển khai thực tế; không suy luận lock-free hoặc hiệu năng chỉ từ tên access mode.

VarHandle cho phép chọn chính xác cách đọc, ghi và cập nhật một biến trong môi trường nhiều thread. Muốn dùng đúng, cần kiểm tra cả loại biến và factory tạo handle, phân biệt atomicity với ordering, đồng thời xét alignment và giới hạn của bộ nhớ nền. Khi yêu cầu chỉ là bộ đếm hoặc tham chiếu nguyên tử đơn giản, các lớp `java.util.concurrent.atomic` vẫn là lựa chọn rõ ràng; dùng VarHandle khi cần quyền kiểm soát truy cập và memory semantics ở mức thấp hơn.

## Tài liệu tham khảo

- [VarHandle — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — các nhóm access mode, atomicity, memory ordering, `isAccessModeSupported` và `accessModeType`.
- [MethodHandles — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.html) — `arrayElementVarHandle`, byte-array view và ByteBuffer view, điều kiện hỗ trợ theo component type và alignment.
- [MethodHandles.Lookup — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html) — `findVarHandle` và `findStaticVarHandle`, quyền truy cập field, điều kiện final/numeric/bitwise.
- [MemoryLayout — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemoryLayout.html) — alignment, VarHandle từ layout và điều kiện access mode cho MemorySegment.
- [ValueLayout — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html) — `varHandle()` và các layout aligned/unaligned.
- [JEP 193: Variable Handles](https://openjdk.org/jeps/193) — giới thiệu VarHandle trong JDK 9.
- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — đưa Foreign Function & Memory API thành API ổn định trong JDK 22.
