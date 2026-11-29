# `ValueLayout`, kích thước và căn chỉnh dữ liệu

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích `ValueLayout` mô tả một giá trị trong vùng nhớ bằng kích thước, căn chỉnh, thứ tự byte và kiểu Java tương ứng như thế nào.
- Đọc `byteSize()` và `byteAlignment()` để xác định kích thước cũng như yêu cầu căn chỉnh của dữ liệu.
- Chọn layout phù hợp cho kiểu nguyên thủy, địa chỉ và dữ liệu không căn chỉnh.
- Kết hợp `ValueLayout` với `MemoryLayout`, `StructLayout`, `SequenceLayout` và padding để mô tả cấu trúc dữ liệu.
- Đọc và ghi dữ liệu qua `MemorySegment` theo layout đã khai báo.
- Tránh nhầm layout Java với kiểu dữ liệu C phụ thuộc ABI của nền tảng.

## Trạng thái API trong Java hiện đại

`ValueLayout` thuộc Foreign Function & Memory API (FFM API), trong package `java.lang.foreign`. API này cung cấp cách mô tả vùng nhớ ngoài heap hoặc vùng nhớ trên heap được biểu diễn bằng `MemorySegment`, đọc và ghi dữ liệu trong vùng nhớ đó, đồng thời liên kết với hàm native khi cần.

FFM API đã trải qua hai vòng incubator trong JDK 17–18 và ba vòng preview trong JDK 19–21. JEP 454 hoàn tất API trong JDK 22. Vì vậy, `ValueLayout`, `MemoryLayout`, `MemorySegment` và `Arena` là API ổn định từ JDK 22; JDK 23 và các JDK hiện hành sử dụng API này mà không cần `--enable-preview` hoặc `--add-modules`.

| Phiên bản | JEP | Trạng thái FFM API |
|---|---|---|
| JDK 17–18 | JEP 412, JEP 419 | Incubator. |
| JDK 19–21 | JEP 424, JEP 434, JEP 442 | Preview. |
| JDK 22 trở đi | JEP 454 | Stable trong `java.base`. |

Các ví dụ trong bài dùng API ổn định của Java SE 27. Không sử dụng các package hoặc cách gọi thuộc những bản incubator/preview cũ.

## `ValueLayout` mô tả điều gì?

`ValueLayout` mô tả một giá trị cơ bản nằm trong vùng nhớ. Mỗi layout có bốn đặc điểm quan trọng:

- **Kích thước (`byteSize`)**: số byte mà giá trị chiếm trong vùng nhớ.
- **Căn chỉnh (`byteAlignment`)**: ràng buộc về địa chỉ bắt đầu của giá trị.
- **Thứ tự byte (`order`)**: cách sắp xếp các byte của giá trị nhiều byte, chẳng hạn big-endian hoặc little-endian.
- **Kiểu carrier (`carrier`)**: kiểu Java dùng khi đọc hoặc ghi giá trị, ví dụ `int.class`, `long.class` hoặc `double.class`.

`ValueLayout` là một dạng `MemoryLayout`. Layout chỉ mô tả cách diễn giải một vùng nhớ; nó không tự cấp phát bộ nhớ và cũng không phải một object Java chứa giá trị. Việc cấp phát thường do `Arena` thực hiện, còn `MemorySegment` đại diện cho vùng nhớ được cấp phát.

```mermaid
flowchart TD
    A[ValueLayout] --> B[byteSize: số byte]
    A --> C[byteAlignment: căn chỉnh]
    A --> D[order: thứ tự byte]
    A --> E[carrier: kiểu Java]
    F[MemorySegment] --> G[Đọc / ghi theo layout]
    A --> G
```

## Kích thước và căn chỉnh của các layout dựng sẵn

`ValueLayout` cung cấp các hằng số cho kiểu nguyên thủy Java và địa chỉ. Các layout `JAVA_*` dùng thứ tự byte native của máy đang chạy.

| Layout | Carrier Java | Kích thước | Căn chỉnh mặc định |
|---|---|---:|---:|
| `JAVA_BOOLEAN` | `boolean` | 1 byte | 1 byte |
| `JAVA_BYTE` | `byte` | 1 byte | 1 byte |
| `JAVA_CHAR` | `char` | 2 byte | 2 byte |
| `JAVA_SHORT` | `short` | 2 byte | 2 byte |
| `JAVA_INT` | `int` | 4 byte | 4 byte |
| `JAVA_FLOAT` | `float` | 4 byte | 4 byte |
| `JAVA_LONG` | `long` | 8 byte | 8 byte |
| `JAVA_DOUBLE` | `double` | 8 byte | 8 byte |
| `ADDRESS` | `MemorySegment` | Theo kích thước con trỏ | Theo kích thước con trỏ |

`ADDRESS` phụ thuộc nền tảng: thường là 8 byte trên môi trường 64-bit và 4 byte trên môi trường 32-bit. Không giả định mọi địa chỉ đều có kích thước cố định là 8 byte.

Có thể xem các đặc điểm trực tiếp từ layout:

```java
import java.lang.foreign.ValueLayout;

System.out.println(ValueLayout.JAVA_INT.byteSize());
System.out.println(ValueLayout.JAVA_INT.byteAlignment());
System.out.println(ValueLayout.JAVA_INT.carrier());
System.out.println(ValueLayout.JAVA_INT.order());
```

Kết quả điển hình cho `JAVA_INT` là kích thước 4 byte, căn chỉnh 4 byte, carrier `int` và byte order native của máy.

**Kích thước và căn chỉnh là hai khái niệm khác nhau.** Một giá trị có thể chiếm 4 byte nhưng yêu cầu địa chỉ bắt đầu chia hết cho 4. Căn chỉnh không làm giá trị chiếm thêm byte; nó quy định vị trí hợp lệ của giá trị trong vùng nhớ.

## Hiểu yêu cầu căn chỉnh

Nếu layout có `byteAlignment() = 4`, địa chỉ bắt đầu của vùng dữ liệu phải chia hết cho 4. Với layout có căn chỉnh 8, địa chỉ bắt đầu phải chia hết cho 8. Quy tắc này áp dụng cho địa chỉ thực tế của vùng truy cập, tức địa chỉ segment cộng với offset được dùng để đọc hoặc ghi.

Ví dụ, một `int` nằm tại offset 4 trong segment được căn chỉnh phù hợp có thể được truy cập bằng `JAVA_INT`. Nếu cùng segment đó truy cập `int` tại offset 1, địa chỉ không còn thỏa căn chỉnh 4 byte và thao tác có thể ném `IllegalArgumentException`.

```text
Offset:  0   1   2   3   4   5   6   7
         +---+---+---+---+---+---+---+---+
Bytes:   | b |   padding   |       int   |
         +---+---+---+---+---+---+---+---+
                         ^
                         offset 4: căn chỉnh 4 byte
```

Khi cấp phát qua `arena.allocate(layout)`, allocator sử dụng kích thước và căn chỉnh của layout. Khi truy cập một segment có sẵn, FFM kiểm tra giới hạn, vòng đời, quyền truy cập theo thread và yêu cầu căn chỉnh của layout.

## Tùy chỉnh layout: byte order, alignment và tên trường

Các layout dựng sẵn là immutable. Những phương thức như `withOrder`, `withByteAlignment` và `withName` trả về một layout mới có đặc điểm được điều chỉnh; chúng không thay đổi hằng số ban đầu.

### Thay đổi byte order

Byte order ảnh hưởng đến cách diễn giải các giá trị có nhiều byte. Ví dụ, giá trị `0x01020304` được lưu thành các byte khác nhau tùy thứ tự:

| Byte order | Dãy byte |
|---|---|
| Big-endian | `01 02 03 04` |
| Little-endian | `04 03 02 01` |

Có thể tạo layout có thứ tự byte rõ ràng:

```java
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;

ValueLayout.OfInt networkInt =
    ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN);

ValueLayout.OfInt nativeInt =
    ValueLayout.JAVA_INT.withOrder(ByteOrder.nativeOrder());
```

Dùng byte order do định dạng file hoặc giao thức mạng quy định. `ByteOrder.nativeOrder()` phù hợp khi dữ liệu được định nghĩa theo thứ tự byte của máy hiện tại, chẳng hạn nhiều cấu trúc native cùng tiến trình.

### Thay đổi alignment

`withByteAlignment(long)` thay đổi ràng buộc căn chỉnh và chỉ chấp nhận giá trị là lũy thừa của 2. Ví dụ:

```java
ValueLayout.OfInt packedInt = ValueLayout.JAVA_INT.withByteAlignment(1);
```

Layout này vẫn có kích thước 4 byte và carrier `int`, nhưng cho phép căn chỉnh yếu hơn. Chỉ dùng khi định dạng dữ liệu hoặc ABI thực sự yêu cầu như vậy. Hạ alignment để né lỗi layout không có nghĩa cấu trúc đó tương thích với ABI native.

### Đặt tên cho layout

`withName("fieldName")` gắn tên cho layout để truy cập trường bằng `MemoryLayout.PathElement.groupElement(...)`. Tên trường hữu ích khi mô tả struct có nhiều thành viên.

## Các layout không căn chỉnh

FFM cung cấp các hằng số như `JAVA_CHAR_UNALIGNED`, `JAVA_SHORT_UNALIGNED`, `JAVA_INT_UNALIGNED`, `JAVA_LONG_UNALIGNED`, `JAVA_FLOAT_UNALIGNED`, `JAVA_DOUBLE_UNALIGNED` và `ADDRESS_UNALIGNED`. Chúng có cùng kích thước và carrier tương ứng nhưng dùng alignment 1 byte, phù hợp với vùng dữ liệu không bảo đảm căn chỉnh tự nhiên.

Ví dụ đọc một số nguyên 32-bit bắt đầu tại offset 1:

```java
int value = segment.get(ValueLayout.JAVA_INT_UNALIGNED, 1);
```

Đây là lựa chọn phù hợp khi đọc cấu trúc byte-packed hoặc định dạng nhị phân có trường bắt đầu tại offset bất kỳ. Nếu dữ liệu tuân theo ABI yêu cầu căn chỉnh tự nhiên, hãy dùng layout có căn chỉnh mặc định. Truy cập không căn chỉnh có thể kém hiệu quả hơn tùy kiến trúc CPU và không thay thế việc mô tả đúng ABI.

## Kết hợp `ValueLayout` thành cấu trúc dữ liệu

`MemoryLayout` cho phép kết hợp các layout cơ bản thành cấu trúc phức tạp:

- `structLayout(...)`: các trường nằm nối tiếp nhau.
- `unionLayout(...)`: các trường dùng chung vùng nhớ bắt đầu tại cùng offset; kích thước là kích thước thành viên lớn nhất.
- `sequenceLayout(count, elementLayout)`: lặp lại cùng một layout nhiều lần.
- `paddingLayout(byteSize)`: mô tả vùng đệm không chứa giá trị ứng dụng.

### Ví dụ struct có padding tường minh

Giả sử cấu trúc native có dạng:

```c
struct Header {
    unsigned char kind;
    int count;
    double ratio;
};
```

Với alignment tự nhiên của các trường, `kind` chiếm byte 0. Trường `count` cần bắt đầu tại offset chia hết cho 4 nên có 3 byte padding sau `kind`. `ratio` bắt đầu tại offset 8 để thỏa alignment 8. `JAVA_BYTE` có carrier Java là `byte` có dấu; nếu đọc giá trị của C `unsigned char` và cần số nguyên không dấu, dùng `Byte.toUnsignedInt(kind)` để diễn giải đúng miền 0–255.

Mô tả cấu trúc bằng FFM:

```java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.StructLayout;
import java.lang.foreign.ValueLayout;

static final StructLayout HEADER = MemoryLayout.structLayout(
    ValueLayout.JAVA_BYTE.withName("kind"),
    MemoryLayout.paddingLayout(3),
    ValueLayout.JAVA_INT.withName("count"),
    ValueLayout.JAVA_DOUBLE.withName("ratio")
).withName("Header");
```

Các đặc điểm của layout này:

| Thành viên | Offset | Kích thước | Căn chỉnh |
|---|---:|---:|---:|
| `kind` | 0 | 1 byte | 1 byte |
| Padding | 1 | 3 byte | 1 byte |
| `count` | 4 | 4 byte | 4 byte |
| `ratio` | 8 | 8 byte | 8 byte |
| **Tổng struct** | **0** | **16 byte** | **8 byte** |

`HEADER.byteSize()` trả về 16 và `HEADER.byteAlignment()` trả về 8. Có thể lấy offset trường bằng tên:

```java
long countOffset = HEADER.byteOffset(
    MemoryLayout.PathElement.groupElement("count")
);

long ratioOffset = HEADER.byteOffset(
    MemoryLayout.PathElement.groupElement("ratio")
);
```

### `structLayout` không tự chèn padding

Đây là điểm dễ gây lỗi khi mô tả cấu trúc native. `MemoryLayout.structLayout(...)` đặt các thành viên lần lượt theo thứ tự được truyền vào và **không tự chèn padding để căn chỉnh**.

Ví dụ sau không hợp lệ vì `JAVA_INT` bắt đầu tại offset 1, không chia hết cho alignment 4:

```java
MemoryLayout.structLayout(
    ValueLayout.JAVA_BYTE,
    ValueLayout.JAVA_INT
);
```

Để mô tả struct có alignment tự nhiên, phải thêm padding tường minh:

```java
MemoryLayout.structLayout(
    ValueLayout.JAVA_BYTE,
    MemoryLayout.paddingLayout(3),
    ValueLayout.JAVA_INT
);
```

Một cách khác là giảm alignment của thành viên bằng `withByteAlignment`, tạo packed layout. Chỉ làm điều đó khi định nghĩa native thực sự dùng packed struct; không dùng nó như một cách sửa nhanh cho lỗi alignment.

### Mảng các struct

`sequenceLayout` mô tả một dãy phần tử có cùng layout:

```java
MemoryLayout headers = MemoryLayout.sequenceLayout(100, HEADER);
```

Kích thước sequence bằng số phần tử nhân với kích thước một phần tử. Với ví dụ trên, 100 phần tử chiếm 1.600 byte. Kích thước phần tử phải tương thích với alignment của nó để các phần tử tiếp theo vẫn bắt đầu đúng vị trí; `sequenceLayout` kiểm tra điều kiện này.

## Đọc và ghi giá trị theo layout

`MemorySegment.get(layout, offset)` và `set(layout, offset, value)` đọc hoặc ghi dữ liệu tại offset tính bằng byte. Layout quyết định carrier, kích thước, byte order và alignment của thao tác.

Ví dụ hoàn chỉnh dùng `Arena` cấp phát một vùng nhớ theo struct `HEADER`:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.StructLayout;
import java.lang.foreign.ValueLayout;

public class ValueLayoutDemo {
    static final StructLayout HEADER = MemoryLayout.structLayout(
        ValueLayout.JAVA_BYTE.withName("kind"),
        MemoryLayout.paddingLayout(3),
        ValueLayout.JAVA_INT.withName("count"),
        ValueLayout.JAVA_DOUBLE.withName("ratio")
    ).withName("Header");

    static final long KIND_OFFSET = HEADER.byteOffset(
        MemoryLayout.PathElement.groupElement("kind")
    );
    static final long COUNT_OFFSET = HEADER.byteOffset(
        MemoryLayout.PathElement.groupElement("count")
    );
    static final long RATIO_OFFSET = HEADER.byteOffset(
        MemoryLayout.PathElement.groupElement("ratio")
    );

    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(HEADER);

            segment.set(ValueLayout.JAVA_BYTE, KIND_OFFSET, (byte) 1);
            segment.set(ValueLayout.JAVA_INT, COUNT_OFFSET, 42);
            segment.set(ValueLayout.JAVA_DOUBLE, RATIO_OFFSET, 0.75);

            byte kind = segment.get(ValueLayout.JAVA_BYTE, KIND_OFFSET);
            int count = segment.get(ValueLayout.JAVA_INT, COUNT_OFFSET);
            double ratio = segment.get(ValueLayout.JAVA_DOUBLE, RATIO_OFFSET);

            System.out.println("size=" + HEADER.byteSize());
            System.out.println("alignment=" + HEADER.byteAlignment());
            System.out.println("kind=" + kind + ", count=" + count + ", ratio=" + ratio);
        }
    }
}
```

`arena.allocate(HEADER)` cấp phát đủ 16 byte và căn chỉnh theo yêu cầu của layout. `Arena.ofConfined()` giới hạn segment cho thread tạo arena và tự giải phóng vùng nhớ khi thoát khỏi try-with-resources. Không sử dụng `segment` sau khi arena đã đóng.

Các thao tác `get`/`set` còn kiểm tra segment còn sống, thread có quyền truy cập, offset có nằm trong giới hạn và địa chỉ có thỏa alignment hay không. Những kiểm tra này giúp tránh nhiều lỗi truy cập bộ nhớ thường gặp trong mã native.

## Ánh xạ kiểu C: không mặc định `long` luôn là 8 byte

`ValueLayout.JAVA_LONG` mô tả kiểu Java `long` có kích thước 8 byte. Điều này không có nghĩa nó tương đương mọi kiểu số C có tên gần giống. `char` trong C cũng không tương đương `char` Java: Java `char` là code unit UTF-16 2 byte, còn C `char` thường là 1 byte. Kiểu C `long` có kích thước phụ thuộc data model của ABI. Ví dụ:

- Trên Linux/x64 theo mô hình LP64, C `long` thường là 8 byte.
- Trên Windows/x64 theo mô hình LLP64, C `long` thường là 4 byte.

Vì vậy, không nên dùng `JAVA_LONG` một cách máy móc để mô tả mọi trường C `long`. Khi làm việc với native linker, lấy layout chuẩn theo ABI hiện tại:

```java
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.util.Map;

Map<String, MemoryLayout> cLayouts =
    Linker.nativeLinker().canonicalLayouts();

MemoryLayout cLong = cLayouts.get("long");
MemoryLayout cSizeT = cLayouts.get("size_t");
MemoryLayout cPointer = cLayouts.get("void*");
```

Các layout này được native linker cung cấp theo hệ điều hành, kiến trúc CPU và ABI. Các kiểu C như `bool`, `char`, `short`, `int`, `long`, `long long`, `float`, `double`, `size_t`, `wchar_t` và `void*` có thể có layout khác với các hằng số Java tương ứng. Khi xử lý trường C `bool`, `char` hoặc `wchar_t`, hãy dùng layout canonical của linker thay vì suy ra từ `JAVA_BOOLEAN`, `JAVA_BYTE` hay `JAVA_CHAR`.

`ValueLayout.ADDRESS` mô tả địa chỉ theo kích thước con trỏ của nền tảng. Đây là address layout, không phải layout số nguyên `long`; dùng `AddressLayout` khi mô tả pointer trong cấu trúc native.

## Những lỗi thường gặp

- **Nhầm `byteSize` với `byteAlignment`:** kích thước là số byte chiếm dụng; alignment là điều kiện địa chỉ bắt đầu.
- **Cho rằng struct tự căn chỉnh:** `structLayout` không tự thêm padding. Phải mô tả các byte đệm tường minh.
- **Dùng layout căn chỉnh tự nhiên cho dữ liệu packed:** nếu định dạng nhị phân không bảo đảm alignment, dùng layout unaligned phù hợp.
- **Giảm alignment để né lỗi:** chỉ giảm alignment khi ABI hoặc định dạng dữ liệu yêu cầu packed layout.
- **Giả định byte order luôn giống nhau:** hằng số `JAVA_*` dùng native byte order; file và giao thức có thể quy định big-endian hoặc little-endian riêng.
- **Dùng `JAVA_LONG` cho C `long`:** kích thước C `long` khác nhau giữa LP64 và LLP64. Lấy layout từ `Linker.canonicalLayouts()`.
- **Coi `ADDRESS` là số nguyên 64-bit:** kích thước pointer phụ thuộc nền tảng; dùng `AddressLayout`.
- **Bỏ qua vòng đời `Arena`:** segment không còn hợp lệ sau khi arena đóng. Giữ segment trong đúng phạm vi sử dụng.
- **Bỏ qua bounds và thread access:** mọi offset phải nằm trong segment và thread phải được phép truy cập segment.

## Kết luận

`ValueLayout` mô tả một giá trị trong bộ nhớ bằng kích thước, alignment, byte order và kiểu carrier. `MemoryLayout` kết hợp các giá trị thành struct, union hoặc sequence; padding phải được mô tả rõ vì `structLayout` không tự căn chỉnh thành viên. Khi đọc và ghi, `MemorySegment` dùng layout để kiểm tra kích thước, alignment và giới hạn truy cập. FFM API đã ổn định từ JDK 22, nên có thể dùng trực tiếp trên JDK 23 trở lên mà không bật preview. Khi ánh xạ dữ liệu native, hãy dùng layout theo ABI của nền tảng, đặc biệt với `long`, `size_t` và pointer.

## Tài liệu tham khảo

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — hoàn tất FFM API trong JDK 22.
- [Java SE 27 API — `ValueLayout`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html) — các layout dựng sẵn, carrier, byte order, kích thước và alignment.
- [Java SE 27 API — `MemoryLayout`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemoryLayout.html) — `byteSize`, `byteAlignment`, struct, sequence, union, padding và layout path.
- [Java SE 27 API — `MemorySegment`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html) — đọc/ghi theo layout và các kiểm tra bounds, alignment, lifetime, thread access.
- [Java SE 27 API — `Arena`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html) — cấp phát native memory với kích thước và alignment cụ thể, quản lý vòng đời segment.
- [Java SE 27 API — `Linker.canonicalLayouts()`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html#canonicalLayouts()) — ánh xạ các kiểu dữ liệu C theo ABI của nền tảng.
- [Oracle Java 22 — Foreign Function and Memory API](https://docs.oracle.com/en/java/javase/22/core/foreign-function-and-memory-api.html) — tổng quan FFM API sau khi được hoàn tất.
