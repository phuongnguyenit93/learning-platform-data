# Phân biệt truy cập trường, mảng và bộ nhớ ngoài heap

Java cung cấp nhiều cách truy cập dữ liệu, tùy dữ liệu nằm trong object, trong array hay ở vùng nhớ ngoài heap. Với field và array thông thường, Java quản lý vùng nhớ trong heap và áp dụng kiểm tra kiểu, chỉ số, vòng đời object. Khi cần thao tác mức thấp hoặc truy cập dữ liệu native, có thể dùng VarHandle và Foreign Function & Memory API (FFM) để mô tả vị trí, kiểu dữ liệu, thứ tự truy cập và vòng đời vùng nhớ.

Trên JDK 27, **VarHandle** là API ổn định từ Java 9; **Foreign Function & Memory API** đã ổn định từ JDK 22 theo JEP 454. Bài này dùng API Java SE 27. Các ví dụ không cần bật preview hoặc incubator. Những phương thức truy cập bộ nhớ của `sun.misc.Unsafe` đã bị deprecated for removal từ JDK 23 và phát cảnh báo khi gọi từ JDK 24 trở lên; không nên dùng chúng cho mã mới.

## 1. Ba nơi lưu trữ và cách Java truy cập

Có thể phân biệt ba nhóm chính:

| Nơi lưu dữ liệu | Ví dụ | Cách truy cập thường dùng | Quản lý vòng đời |
|---|---|---|---|
| Field của object/class | `account.balance`, `Config.TIMEOUT` | Truy cập field trực tiếp; VarHandle khi cần access mode đặc biệt | Object/class thuộc vùng quản lý của JVM và GC |
| Phần tử array | `values[i]`, `names[i]` | Cú pháp array; VarHandle khi cần atomic hoặc memory ordering | Array là object trên Java heap, được GC quản lý |
| Bộ nhớ ngoài heap | Buffer native, vùng nhớ C, file được ánh xạ | MemorySegment, Arena, MemoryLayout, ValueLayout; ByteBuffer direct trong một số tình huống I/O | Arena hoặc cơ chế sở hữu vùng nhớ xác định |

Sự khác biệt không chỉ nằm ở vị trí vật lý. Nó còn nằm ở **tọa độ truy cập**, **kiểm tra biên**, **alignment**, **memory ordering** và **ai chịu trách nhiệm giải phóng vùng nhớ**.

~~~mermaid
flowchart TD
    A["Java code"] --> B["Field"]
    A --> C["Array element"]
    A --> D["Off-heap region"]
    B --> E["Object / Class + VarHandle"]
    C --> F["Array + index + VarHandle"]
    D --> G["MemorySegment + MemoryLayout"]
    G --> H["Arena quản lý vòng đời"]
~~~

## 2. Truy cập field: object field và static field

### Truy cập trực tiếp

Cách thông thường là dùng cú pháp Java:

~~~java
final class Account {
    private int balance;
    private static int accountCount;

    void deposit(int amount) {
        balance += amount;
    }

    int balance() {
        return balance;
    }

    static int accountCount() {
        return accountCount;
    }
}
~~~

Compiler và JVM xử lý việc truy cập field theo kiểu khai báo, quyền truy cập và trạng thái object. Với field instance, cần có object nhận; với static field, field thuộc class và không cần receiver object.

Field reference có thể chứa primitive hoặc reference. Nếu field chứa reference, GC theo dõi reference đó để xác định object nào còn reachable. Java không yêu cầu lập trình viên tự tính địa chỉ vật lý của field; vị trí thực tế có thể thay đổi khi GC di chuyển object.

### Dùng VarHandle khi cần kiểm soát truy cập

VarHandle là một tham chiếu có kiểu mạnh tới một biến. Nó có thể trỏ tới field instance, static field, array element hoặc thành phần của cấu trúc bộ nhớ ngoài heap. Một VarHandle xác định:

- **Variable type:** kiểu dữ liệu của giá trị được đọc hoặc ghi.
- **Coordinate types:** các giá trị dùng để xác định biến cụ thể, ví dụ receiver object hoặc array và index.
- **Access mode:** cách đọc, ghi hoặc cập nhật, chẳng hạn plain, volatile, acquire/release hoặc compare-and-set.

Ví dụ lấy VarHandle cho field instance:

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class Account {
    private int balance;

    private static final VarHandle BALANCE;

    static {
        try {
            BALANCE = MethodHandles.lookup()
                    .findVarHandle(Account.class, "balance", int.class);
        } catch (NoSuchFieldException | IllegalAccessException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    int balance() {
        return (int) BALANCE.get(this);
    }

    boolean updateBalance(int expected, int next) {
        return BALANCE.compareAndSet(this, expected, next);
    }
}
~~~

`findVarHandle` nhận class khai báo field, tên field và kiểu field. VarHandle trả về có coordinate type là `Account` vì cần receiver object để xác định field instance. Do đó:

- `BALANCE.get(account)` đọc field trên object được truyền vào.
- `BALANCE.set(account, value)` ghi field nếu access mode đó được hỗ trợ.
- `BALANCE.compareAndSet(account, expected, next)` cập nhật nguyên tử nếu giá trị hiện tại khớp với giá trị mong đợi.

Đối với static field, dùng `findStaticVarHandle`. Static field không cần receiver nên VarHandle tương ứng không có coordinate type:

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class Metrics {
    private static int requestCount;
    private static final VarHandle REQUEST_COUNT;

    static {
        try {
            REQUEST_COUNT = MethodHandles.lookup()
                    .findStaticVarHandle(
                            Metrics.class, "requestCount", int.class);
        } catch (NoSuchFieldException | IllegalAccessException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    static int nextRequestNumber() {
        return (int) REQUEST_COUNT.getAndAdd(1);
    }
}
~~~

`getAndAdd(1)` là thao tác read-modify-write nguyên tử. Nếu chỉ viết `requestCount++` hoặc dùng `get` rồi `set` riêng rẽ, nhiều thread có thể ghi đè cập nhật của nhau.

### Quyền truy cập và field final

`MethodHandles.lookup()` tạo Lookup mang quyền truy cập của class đang gọi. Việc kiểm tra quyền được thực hiện khi tạo VarHandle. Nếu VarHandle trỏ tới field private, hãy giữ handle trong phạm vi tin cậy; không chuyển nó cho code không đáng tin cậy nếu không muốn code đó có khả năng truy cập field.

VarHandle có thể đọc field `final`, nhưng các access mode ghi và cập nhật nguyên tử không được hỗ trợ cho field final. Nếu gọi access mode không được hỗ trợ, API ném `UnsupportedOperationException`.

### Chọn memory ordering cho field

VarHandle cung cấp các nhóm access mode:

| Nhóm | Đọc | Ghi | Ý nghĩa |
|---|---|---|---|
| Plain | `get` | `set` | Không tạo ordering liên thread |
| Opaque | `getOpaque` | `setOpaque` | Coherent đối với cùng biến, không công bố các dữ liệu khác |
| Acquire / Release | `getAcquire` | `setRelease` | Tạo ordering một chiều khi ghép đúng cặp |
| Volatile | `getVolatile` | `setVolatile` | Có volatile semantics và total order giữa các volatile actions |
| Atomic update | `compareAndSet`, `getAndAdd`... | — | Cập nhật nguyên tử theo access mode tương ứng |

Nếu field được khai báo `volatile` nhưng VarHandle truy cập bằng `get`, lần đọc đó vẫn dùng plain semantics. Access mode của VarHandle quyết định memory semantics cho lần truy cập và ghi đè hiệu ứng ordering ở khai báo field. Tránh trộn nhiều access mode trên cùng biến nếu chưa chứng minh được giao thức theo Java Memory Model.

## 3. Truy cập phần tử array

### Truy cập trực tiếp bằng index

Array là object trên heap. Java cung cấp cú pháp trực tiếp:

~~~java
int[] scores = {72, 85, 91};
int first = scores[0];
scores[1] = 88;
~~~

Khi truy cập array, JVM kiểm tra reference array không null và index nằm trong khoảng hợp lệ. Index âm hoặc lớn hơn hay bằng độ dài array gây `ArrayIndexOutOfBoundsException`. Với reference array, thao tác ghi còn có kiểm tra kiểu phần tử lúc runtime để bảo đảm không lưu một object sai component type.

Array primitive lưu giá trị primitive; reference array lưu các reference tới object. Array nhiều chiều trong Java thực chất là array chứa các array khác, nên mỗi cấp có biên và vòng đời riêng.

### Dùng VarHandle cho array element

Có thể tạo VarHandle cho phần tử array bằng `MethodHandles.arrayElementVarHandle`:

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

int[] values = new int[4];
VarHandle element = MethodHandles.arrayElementVarHandle(int[].class);

element.set(values, 2, 17);

int current = (int) element.get(values, 2);
boolean updated = element.compareAndSet(values, 2, 17, 18);
~~~

Coordinate types của VarHandle này là `(int[], int)`: tham số đầu là array, tham số thứ hai là index. Kiểu biến là `int`.

VarHandle array element hữu ích khi cần:

- Atomic update cho một phần tử, ví dụ `compareAndSet` hoặc `getAndAdd`.
- Access mode volatile/acquire/release trên một phần tử.
- Viết một abstraction tổng quát để thao tác nhiều loại field và array bằng cùng cơ chế VarHandle.

Với thao tác đọc/ghi bình thường, cú pháp `array[index]` thường dễ hiểu hơn. Không cần tạo VarHandle nếu không sử dụng access mode hoặc abstraction đặc biệt.

### Array và VarHandle có cùng biên an toàn

VarHandle không biến array thành vùng nhớ thô. Array reference và index vẫn được kiểm tra. Nếu array null, thao tác gây `NullPointerException`; nếu index ngoài phạm vi, thao tác gây `ArrayIndexOutOfBoundsException`. Kiểu giá trị cũng phải tương thích với variable type của VarHandle.

Đối với array reference, VarHandle có thể hỗ trợ atomic update trên từng phần tử. Tuy nhiên, việc cập nhật nguyên tử một phần tử không tự bảo vệ invariant liên quan tới nhiều phần tử hoặc nhiều array khác nhau. Khi cần cập nhật một nhóm giá trị nhất quán, hãy dùng lock hoặc thiết kế một giao thức đồng bộ phù hợp.

## 4. Bộ nhớ ngoài heap và Foreign Function & Memory API

### On-heap và off-heap

**On-heap memory** là vùng nhớ thuộc Java heap và được garbage collector quản lý. Object, array và các instance thông thường nằm trong heap. Khi object không còn reachable, GC có thể thu hồi vùng nhớ.

**Off-heap memory** là vùng nhớ nằm ngoài Java heap. Nó thường được dùng khi cần trao đổi dữ liệu với thư viện native, xử lý buffer lớn, ánh xạ file hoặc kiểm soát vòng đời bộ nhớ ngoài GC. GC không tự thu hồi vùng native chỉ vì một biến Java không còn giữ reference tới nó; chương trình phải dùng cơ chế quản lý vòng đời tương ứng.

FFM API trong package `java.lang.foreign` cung cấp các abstraction chuẩn:

| Thành phần | Vai trò |
|---|---|
| `MemorySegment` | Đại diện một vùng nhớ liên tục, có thể nằm trong heap hoặc ngoài heap |
| `Arena` | Cấp phát và kiểm soát vòng đời của native memory segment |
| `MemoryLayout` | Mô tả cấu trúc dữ liệu, kích thước, offset và alignment |
| `ValueLayout` | Mô tả giá trị đơn như int, long, float, địa chỉ và byte order |
| `SegmentAllocator` | Cấp phát segment theo kích thước hoặc layout |
| `VarHandle` | Truy cập các giá trị trong segment theo layout và tọa độ |

Điểm cần nhớ: dùng `MemorySegment` không đồng nghĩa dữ liệu luôn nằm ngoài heap. API cũng tạo được heap segment backed by primitive array. Vị trí bộ nhớ phụ thuộc cách tạo segment.

### MemorySegment cho primitive array trên heap

Ví dụ, tạo segment backed by một `int[]`:

~~~java
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

int[] numbers = {10, 20, 30, 40};
MemorySegment heapSegment = MemorySegment.ofArray(numbers);

heapSegment.setAtIndex(ValueLayout.JAVA_INT, 1, 99);

System.out.println(numbers[1]); // 99
~~~

Segment và array cùng truy cập một vùng dữ liệu; thao tác ghi qua segment làm thay đổi array ban đầu, không tạo một bản sao. Heap segment giữ array reachable, có thể được truy cập từ bất kỳ thread nào và vẫn được GC quản lý như dữ liệu heap.

Heap segment hữu ích khi muốn dùng chung một mô hình truy cập với off-heap segment hoặc cần dùng MemoryLayout/VarHandle cho dữ liệu có cấu trúc. Nếu chỉ thao tác array Java bình thường, cú pháp array thường đơn giản hơn.

## 5. Arena quản lý vòng đời off-heap memory

Một native segment được cấp phát qua Arena. Arena kiểm soát khi nào vùng nhớ còn hợp lệ và thread nào được phép truy cập.

Bốn loại Arena chính:

| Arena | Vòng đời | Quyền truy cập | Có thể đóng tường minh? |
|---|---|---|---|
| `Arena.ofConfined()` | Từ lúc tạo đến khi close | Chỉ owner thread | Có |
| `Arena.ofShared()` | Từ lúc tạo đến khi close | Nhiều thread | Có |
| `Arena.ofAuto()` | GC quản lý, thời điểm giải phóng không xác định | Nhiều thread | Không |
| `Arena.global()` | Không giới hạn | Nhiều thread | Không |

Với một thao tác xử lý dữ liệu trong phạm vi method, `Arena.ofConfined()` thường là lựa chọn phù hợp vì vòng đời rõ ràng và không cần đồng bộ truy cập đa thread:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

static int sumNativeValues() {
    try (Arena arena = Arena.ofConfined()) {
        MemorySegment data = arena.allocate(
                4L * Integer.BYTES, ValueLayout.JAVA_INT.byteAlignment());

        data.setAtIndex(ValueLayout.JAVA_INT, 0, 10);
        data.setAtIndex(ValueLayout.JAVA_INT, 1, 20);
        data.setAtIndex(ValueLayout.JAVA_INT, 2, 30);
        data.setAtIndex(ValueLayout.JAVA_INT, 3, 40);

        int sum = 0;
        for (long i = 0; i < 4; i++) {
            sum += data.getAtIndex(ValueLayout.JAVA_INT, i);
        }
        return sum;
    } // Arena đóng và vùng native memory được giải phóng tại đây
}
~~~

Sau khi arena đóng thành công, mọi segment thuộc arena đó bị vô hiệu hóa. Truy cập segment sau thời điểm này gây `IllegalStateException`. Với confined arena, truy cập từ thread khác hoặc đóng từ thread không phải owner sẽ gây `WrongThreadException`.

`Arena.ofShared()` cho phép nhiều thread truy cập segment. Tuy nhiên, shared arena chỉ kiểm soát lifetime và thread accessibility; nó không tự đồng bộ các thao tác đọc/ghi nội dung. Nếu nhiều thread cùng sửa dữ liệu, vẫn phải dùng lock, VarHandle atomic access hoặc giao thức đồng bộ thích hợp.

`Arena.ofAuto()` và `Arena.global()` có thể dùng khi cần lifetime khác, nhưng không phù hợp để thay thế một vòng đời native memory xác định: arena global không giải phóng vùng nhớ; arena auto để GC quyết định thời điểm giải phóng. Với native allocation lớn hoặc cần thu hồi ngay sau tác vụ, ưu tiên arena có thể đóng tường minh.

## 6. MemoryLayout và ValueLayout mô tả cấu trúc dữ liệu

Off-heap memory chỉ là chuỗi byte. JVM không tự biết các byte đó biểu diễn int, float, pointer hay struct C. MemoryLayout mô tả cách diễn giải vùng byte:

- `ValueLayout` mô tả một giá trị và kiểu carrier.
- `SequenceLayout` mô tả một chuỗi phần tử cùng layout.
- `StructLayout` mô tả các thành phần khác kiểu đặt nối tiếp nhau.
- `UnionLayout` mô tả các thành phần cùng bắt đầu tại một offset.
- `PaddingLayout` mô tả vùng padding phục vụ alignment.

Ví dụ, một struct native có một byte loại và một int giá trị có thể được mô tả bằng:

~~~java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.ValueLayout;

MemoryLayout taggedValue = MemoryLayout.structLayout(
        ValueLayout.JAVA_BYTE.withName("kind"),
        MemoryLayout.paddingLayout(3),
        ValueLayout.JAVA_INT.withName("value")
);
~~~

Ba byte padding được thêm vào để thành phần int bắt đầu ở offset phù hợp alignment 4 byte. Khi trao đổi dữ liệu với native library, layout phải khớp chính xác với ABI và khai báo struct của phía native, bao gồm padding, alignment, byte order và kích thước địa chỉ.

### Byte offset và element index

Các method truy cập MemorySegment dùng hai cách xác định vị trí:

- `segment.get(ValueLayout.JAVA_INT, byteOffset)`: offset tính bằng byte.
- `segment.getAtIndex(ValueLayout.JAVA_INT, index)`: index logic; offset byte được tính bằng `index * layout.byteSize()`.

Ví dụ:

~~~java
int atByteOffset = segment.get(ValueLayout.JAVA_INT, 8);
int atElementIndex = segment.getAtIndex(ValueLayout.JAVA_INT, 2);
~~~

Với `JAVA_INT` có kích thước 4 byte, cả hai ví dụ truy cập cùng offset 8 nếu segment bắt đầu tại cùng địa chỉ. Không nhầm index phần tử với byte offset, đặc biệt khi đọc cấu trúc có nhiều kiểu dữ liệu.

### Byte order và alignment

`ValueLayout.JAVA_INT` sử dụng native byte order và alignment 4 byte. Nếu dữ liệu file hoặc network được lưu theo big-endian, cần mô tả rõ:

~~~java
import java.nio.ByteOrder;
import java.lang.foreign.ValueLayout;

ValueLayout bigEndianInt =
        ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN);
int value = segment.get(bigEndianInt, 0);
~~~

Access operation phải thỏa alignment của layout. Nếu dữ liệu được đóng gói ở offset không aligned, có thể dùng layout unaligned như `ValueLayout.JAVA_INT_UNALIGNED` khi phù hợp. Các thao tác atomic trên VarHandle chỉ được hỗ trợ tại địa chỉ aligned; không dùng unaligned layout cho giả định atomic update.

## 7. VarHandle truy cập off-heap qua layout

MemoryLayout và ValueLayout có thể tạo VarHandle để truy cập một giá trị trong MemorySegment. Giả sử `segment` đã được cấp phát và còn trong scope hợp lệ:

~~~java
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

VarHandle intAtOffset = ValueLayout.JAVA_INT.varHandle();

// Coordinate types: (MemorySegment, long byteOffset)
int value = (int) intAtOffset.get(segment, 8L);
intAtOffset.set(segment, 8L, 123);
~~~

Để truy cập phần tử theo index, dùng `arrayElementVarHandle`:

~~~java
VarHandle intAtIndex = ValueLayout.JAVA_INT.arrayElementVarHandle();

// Coordinate types: (MemorySegment, long baseOffset, long index)
intAtIndex.set(segment, 0L, 2L, 123);
int value = (int) intAtIndex.get(segment, 0L, 2L);
~~~

VarHandle được tạo từ layout cung cấp access mode như VarHandle thông thường, nhưng các mode được hỗ trợ còn phụ thuộc kiểu carrier, alignment và đặc tính của layout. MemorySegment API kiểm tra bounds, scope, thread accessibility và alignment khi truy cập. Không giả định mọi VarHandle mode đều khả dụng với mọi layout hoặc địa chỉ.

## 8. Direct ByteBuffer vẫn có vai trò riêng

`ByteBuffer.allocateDirect(capacity)` tạo một direct buffer. Nội dung của direct buffer có thể nằm ngoài heap; JVM cố gắng dùng buffer trực tiếp cho native I/O để giảm sao chép qua buffer trung gian.

Direct ByteBuffer vẫn là API hiện hành trong NIO và hữu ích khi làm việc với channel hoặc thư viện đang nhận `ByteBuffer`. Tuy nhiên, việc cấp phát và giải phóng direct buffer thường tốn chi phí hơn heap buffer; tác động của nó lên memory footprint cũng không hiển nhiên. Nên dùng cho buffer lớn, sống lâu, có liên quan tới native I/O và chỉ khi đo được lợi ích.

| Tiêu chí | Direct ByteBuffer | MemorySegment / Arena |
|---|---|---|
| Trọng tâm | Byte-oriented I/O và thao tác buffer | Truy cập vùng nhớ có layout, heap hoặc native |
| Vòng đời | Buffer object do Java quản lý; vùng native không được thu hồi ngay theo block scope | Arena có thể giải phóng tường minh và vô hiệu hóa segment |
| Truy cập dữ liệu | get/put theo byte hoặc primitive, view buffer | ValueLayout, MemoryLayout, byte offset, element index, VarHandle |
| Kiểm tra vùng nhớ | Buffer kiểm tra position/limit/capacity theo API | Segment kiểm tra spatial bounds, temporal bounds, alignment và thread access |
| Trường hợp phù hợp | NIO channels, native I/O | Native data structures, FFM, file mapping, vùng nhớ cần lifetime xác định |

Có thể tạo MemorySegment backed by một ByteBuffer bằng `MemorySegment.ofBuffer(buffer)`. Khi làm vậy, segment dùng chung vùng nhớ mà buffer đang backing; đây không phải bản sao. Cần tuân thủ vòng đời của buffer và segment, đồng thời không truy cập vùng dữ liệu sau khi tài nguyên backing đã mất hiệu lực.

## 9. Tránh dùng memory-access methods của sun.misc.Unsafe

Các method truy cập bộ nhớ của `sun.misc.Unsafe` từng được nhiều thư viện dùng để đọc/ghi offset field, thao tác CAS hoặc cấp phát native memory. Đây là API nội bộ, không phải lựa chọn chuẩn cho mã mới.

Mốc hiện hành:

- JDK 23: memory-access methods của `sun.misc.Unsafe` bị deprecated for removal theo JEP 471.
- JDK 24 trở lên: lần đầu gọi các method này phát cảnh báo runtime theo JEP 498.
- JDK 27: Oracle khuyến nghị chuyển sang VarHandle và Foreign Function & Memory API.

Lựa chọn thay thế theo nhu cầu:

| Cách dùng cũ | API chuẩn nên dùng |
|---|---|
| Đọc/ghi field theo offset | VarHandle từ `MethodHandles.Lookup` |
| CAS trên field | VarHandle `compareAndSet` hoặc atomic update tương ứng |
| Truy cập phần tử array | Array syntax hoặc `MethodHandles.arrayElementVarHandle` |
| Cấp phát và truy cập native memory | `Arena`, `MemorySegment`, `MemoryLayout` |
| Gọi native function và trao đổi dữ liệu | FFM Linker, FunctionDescriptor và MemorySegment |

Không nên chỉ thay từng lệnh Unsafe bằng một lệnh VarHandle mà không xem lại lifetime, bounds và access semantics. FFM API cung cấp các kiểm tra spatial/temporal bounds; một địa chỉ native thô hoặc một pointer nhận từ thư viện ngoài vẫn cần được gắn kích thước, alignment và lifetime đúng.

## 10. Native access và restricted methods

Không phải mọi thao tác với MemorySegment đều là restricted. Cấp phát segment bằng Arena và truy cập segment trong bounds là các thao tác FFM thông thường. Một số thao tác đi qua ranh giới native có mức rủi ro cao hơn và được đánh dấu restricted, ví dụ:

- `Linker.downcallHandle(...)` và `Linker.upcallStub(...)`.
- `SymbolLookup.libraryLookup(...)`.
- `MemorySegment.reinterpret(...)`.
- `AddressLayout.withTargetLayout(...)`.

Các method restricted có thể làm JVM crash hoặc gây memory corruption nếu dùng sai. Ứng dụng gọi các method đó cần bật native access cho module phù hợp, ví dụ:

~~~shell
java --enable-native-access=ALL-UNNAMED -cp app.jar app.Main
~~~

Trong ứng dụng modular, nên bật native access có chọn lọc cho module cần dùng FFM native interop thay vì mở cho toàn bộ class path. Không dùng `reinterpret` để tự phỏng đoán kích thước một vùng pointer. Nếu kích thước hoặc lifetime của địa chỉ native không được xác định đúng, việc đọc/ghi có thể vượt khỏi vùng nhớ thực.

## 11. Chọn cách truy cập theo bài toán

| Bài toán | Lựa chọn nên cân nhắc | Lý do |
|---|---|---|
| Đọc/ghi một field trong object | Cú pháp field trực tiếp | Đơn giản, type-safe và GC quản lý |
| Field chia sẻ giữa nhiều thread, cần CAS hoặc ordering | VarHandle | Chọn access mode rõ ràng |
| Đọc/ghi array theo index | Cú pháp array | Có kiểm tra biên và kiểu |
| Cập nhật nguyên tử một array element | VarHandle array element | Coordinate gồm array và index |
| Cần mô tả primitive array như một vùng dữ liệu liên tục | `MemorySegment.ofArray` | Dùng chung API layout và segment mà không copy |
| Làm việc với C struct hoặc native library | FFM MemorySegment, MemoryLayout, Arena | Mô tả layout, alignment, lifetime và native interop |
| I/O qua NIO channel cần direct buffer | Direct ByteBuffer | API buffer vẫn phù hợp với channel |
| Cần cấp phát native memory có thể thu hồi xác định | Arena confined/shared | Có thể đóng và giải phóng trong phạm vi rõ |
| Đang dùng Unsafe memory access | VarHandle hoặc FFM | API chuẩn, thay thế các method đã deprecated for removal |

## 12. Các lỗi thường gặp khi truy cập bộ nhớ

- **Nhầm MemorySegment luôn là off-heap:** segment có thể backed by array trên heap; kiểm tra cách tạo segment trước khi kết luận.
- **Coi VarHandle là con trỏ thô:** VarHandle có variable type và coordinate types; field, array và segment có tọa độ khác nhau.
- **Nhầm byte offset với element index:** `get` dùng offset byte, còn `getAtIndex` nhân index với kích thước layout.
- **Bỏ qua alignment:** access operation có thể thất bại nếu địa chỉ không thỏa alignment của layout.
- **Dùng segment sau khi Arena đã đóng:** scope đã hết hiệu lực, truy cập gây IllegalStateException.
- **Truy cập confined segment từ thread khác:** gây WrongThreadException; dùng shared arena nếu cần truy cập nhiều thread.
- **Cho rằng shared arena tự làm dữ liệu thread-safe:** arena quản lý lifetime và quyền truy cập, không thay thế lock hoặc atomic access.
- **Giữ Arena.global() cho dữ liệu tạm:** vùng nhớ không được giải phóng; dùng arena có lifetime hữu hạn khi phù hợp.
- **Giả định mọi VarHandle mode đều hỗ trợ cho off-heap:** alignment và layout quyết định các access mode khả dụng.
- **Coi direct ByteBuffer là bộ nhớ heap:** direct buffer có thể dùng vùng native và ảnh hưởng footprint ngoài heap.
- **Tiếp tục dùng Unsafe memory-access methods:** các method này đã deprecated for removal và phát warning trên JDK hiện hành.
- **Tự mở rộng pointer bằng reinterpret không có bounds đúng:** có thể đọc/ghi vượt vùng native và làm hỏng tiến trình.

## 13. Checklist khi thiết kế truy cập bộ nhớ

- [ ] Xác định dữ liệu nằm trong field, array, heap segment hay native segment.
- [ ] Dùng field/array syntax cho thao tác thông thường; chỉ dùng VarHandle khi cần access mode hoặc abstraction.
- [ ] Kiểm tra coordinate types và variable type của từng VarHandle.
- [ ] Chọn memory ordering phù hợp; CAS cho read-modify-write cần nguyên tử.
- [ ] Với FFM, mô tả dữ liệu bằng ValueLayout/MemoryLayout đúng kích thước, byte order và alignment.
- [ ] Phân biệt byte offset và logical element index.
- [ ] Chọn Arena theo lifetime và thread-access requirements.
- [ ] Đóng confined/shared arena đúng phạm vi và không để segment thoát khỏi lifetime.
- [ ] Đồng bộ riêng khi nhiều thread cùng cập nhật dữ liệu trong shared segment.
- [ ] Dùng direct ByteBuffer khi workload NIO thực sự hưởng lợi và đã đo.
- [ ] Tránh Unsafe memory-access methods và restricted FFM methods nếu không có nhu cầu native interop rõ ràng.
- [ ] Chỉ bật native access cho module thực sự cần gọi restricted methods.

## Tài liệu tham khảo

- [VarHandle — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html)
- [MethodHandles.Lookup — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
- [MemorySegment — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html)
- [Arena — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html)
- [MemoryLayout — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemoryLayout.html)
- [ValueLayout — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html)
- [ByteBuffer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/ByteBuffer.html)
- [Foreign Function and Memory API — Java SE 27 Core Libraries Guide](https://docs.oracle.com/en/java/javase/27/core/foreign-function-and-memory-api.html)
- [Restricted Methods — Java SE 27 Core Libraries Guide](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html)
- [JEP 193 — Variable Handles](https://openjdk.org/jeps/193)
- [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454)
- [JEP 471 — Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471)
- [JEP 498 — Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498)
- [JDK 27 Migration Guide — Plan for Removal of sun.misc.Unsafe](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html)

