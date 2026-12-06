# Phân biệt tham chiếu Java, địa chỉ native và định danh đối tượng

Trong Java, một biến kiểu tham chiếu trỏ tới một đối tượng theo mô hình của ngôn ngữ và JVM. Điều đó không có nghĩa giá trị của biến luôn là địa chỉ bộ nhớ vật lý mà lập trình viên có thể đọc, lưu lại hoặc thực hiện phép toán con trỏ. JVM có quyền chọn cách biểu diễn tham chiếu, di chuyển đối tượng khi garbage collection (GC) chạy và tối ưu hóa để một số đối tượng không cần tồn tại dưới dạng vùng nhớ riêng.

Ba khái niệm cần tách biệt là **tham chiếu Java (Java reference)**, **địa chỉ bộ nhớ native (native address)** và **định danh đối tượng (object identity)**. Tham chiếu là giá trị dùng để truy cập object trong Java; địa chỉ native là vị trí của một vùng nhớ trong không gian địa chỉ của tiến trình; object identity xác định một object cụ thể trong ngữ nghĩa Java. Chúng có liên hệ với nhau ở tầng triển khai, nhưng không thể thay thế cho nhau.

## 1. Ba khái niệm và mục đích của từng loại

| Khái niệm | Ý nghĩa | Ai quản lý? | Có thể dùng làm gì? |
|---|---|---|---|
| Java reference | Giá trị tham chiếu tới object hoặc `null` trong mô hình Java/JVM. | JVM và runtime; mã Java chỉ thao tác qua ngữ nghĩa tham chiếu. | Đọc field, gọi method, truyền object, so sánh cùng object bằng `==`. |
| Native address | Địa chỉ của vùng nhớ trong không gian địa chỉ tiến trình, thường được biểu diễn bằng con trỏ native. | Thành phần cấp phát vùng nhớ, native library hoặc API quản lý vùng nhớ. | Truy cập vùng nhớ native trong thời gian địa chỉ còn hợp lệ và đúng quyền sở hữu. |
| Object identity | Danh tính của một instance cụ thể, phân biệt với instance khác dù dữ liệu bằng nhau. | JVM bảo đảm ngữ nghĩa; chương trình quan sát qua `==` và một số API. | Kiểm tra hai tham chiếu có cùng trỏ tới một object hay không; xây cấu trúc so sánh theo identity. |

Ví dụ, hai biến `first` và `second` có thể cùng tham chiếu một object. Chúng là hai biến, nhưng object identity chỉ có một. Ngược lại, hai object có thể chứa dữ liệu giống hệt nhau nhưng vẫn có identity khác nhau. Địa chỉ mà JVM dùng nội bộ để truy cập object không phải là hợp đồng Java để ứng dụng nhận diện object.

```mermaid
flowchart TD
    A[Biến first: Java reference] --> O[Object X trên heap]
    B[Biến second: Java reference] --> O
    C[Biến third: Java reference] --> P[Object Y trên heap]
    O --> I[Object identity X]
    P --> J[Object identity Y]
    N[Native pointer] --> R[Vùng nhớ native riêng]
```

`first` và `second` cùng tham chiếu object X nên `first == second` là `true`. Object Y có thể có cùng field values với X nhưng là instance khác, vì vậy `first == third` là `false`. Native pointer trong sơ đồ trỏ tới vùng nhớ native riêng; nó không mặc nhiên là địa chỉ của X hoặc Y.

## 2. Java reference là giá trị trừu tượng, không phải con trỏ C có thể thao tác

### 2.1 Cách Java sử dụng tham chiếu

Trong mã Java, biến có kiểu class, interface hoặc array là biến tham chiếu. Biến có thể giữ `null` hoặc tham chiếu tới một instance tương thích với kiểu khai báo.

```java
class Customer {
    String name;
}

Customer first = new Customer();
Customer second = first;

second.name = "Lan";
System.out.println(first.name); // Lan
```

`first` và `second` là hai biến tham chiếu. Phép gán `second = first` sao chép giá trị tham chiếu, không tạo bản sao object. Vì cả hai cùng trỏ tới một instance, thay đổi object qua `second` cũng được nhìn thấy khi đọc qua `first`.

Java không cung cấp phép cộng/trừ tham chiếu như pointer arithmetic trong C/C++. Không thể viết `first + 1` để chuyển tới object kế tiếp trên heap, cũng không thể giải tham chiếu một số nguyên tùy ý thành object hợp lệ.

### 2.2 JVM không bắt buộc một biểu diễn tham chiếu cụ thể

JVMS quy định ngữ nghĩa của reference value, bytecode và các vùng dữ liệu runtime; nó không bắt buộc tham chiếu phải là một địa chỉ native trực tiếp có kích thước cố định. Một implementation có thể dùng con trỏ trực tiếp, tham chiếu nén, handle hoặc cách biểu diễn nội bộ khác.

Trong HotSpot 64-bit, **Compressed Oops** có thể biểu diễn một số object reference bằng giá trị nén thay vì con trỏ 64-bit đầy đủ. JVM giải mã giá trị khi cần truy cập object. Việc có bật cơ chế này hay không phụ thuộc cấu hình heap, kiến trúc và bản dựng.

Vì thế, không nên giả định:

- Mọi Java reference luôn dài 4 hoặc 8 byte.
- Giá trị tham chiếu có thể được in ra như một địa chỉ native có ý nghĩa.
- Hai tham chiếu có cùng dạng bit ở một thời điểm sẽ giữ nguyên dạng bit đó sau GC hoặc giữa các lần chạy.
- Bố cục object header, offset field và cách mã hóa class pointer giống nhau trên mọi JVM.

Đây là chi tiết triển khai. Nếu cần hiểu kích thước object để phân tích footprint, hãy dùng công cụ phù hợp với đúng JVM và phiên bản đang chạy, đồng thời xem kết quả là mô tả của implementation đó chứ không phải quy tắc ngôn ngữ.

### 2.3 JIT có thể loại bỏ object vật lý mà vẫn giữ ngữ nghĩa

JVM không phải lúc nào cũng phải cấp phát một object trên heap cho mọi biểu thức `new`. JIT có thể áp dụng escape analysis và scalar replacement: nếu object không thoát khỏi phạm vi cần thiết và có thể phân rã các field thành giá trị riêng, runtime có thể loại bỏ allocation vật lý.

Ví dụ:

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

static int sumCoordinates() {
    Point point = new Point(10, 20);
    return point.x + point.y;
}
```

Nếu JIT chứng minh `point` không escape và có thể thay object bằng hai giá trị `x` và `y`, nó có thể không tạo object vật lý. Hành vi quan sát được vẫn phải tương đương với chương trình Java hợp lệ. Điều này cho thấy không phải mọi object identity trong mã nguồn đều tương ứng với một địa chỉ heap có thể quan sát được ở mọi thời điểm.

## 3. Object identity khác với nội dung và địa chỉ

### 3.1 `==` kiểm tra cùng một instance

Với hai biểu thức kiểu tham chiếu, `==` kiểm tra chúng có cùng tham chiếu tới một object hay cả hai đều là `null` hay không.

```java
String a = new String("JVM");
String b = new String("JVM");
String c = a;

System.out.println(a == b); // false: hai object riêng
System.out.println(a == c); // true: cùng object
System.out.println(a.equals(b)); // true: nội dung bằng nhau
```

`a` và `b` có cùng nội dung chuỗi nhưng là hai instance khác nhau. `c` chỉ là một tham chiếu khác tới instance mà `a` đang trỏ tới.

### 3.2 `equals()` thường biểu diễn equality theo nghiệp vụ

`equals()` là method có thể được override để định nghĩa khi nào hai object được xem là bằng nhau theo nội dung hoặc quy tắc nghiệp vụ. Ví dụ, hai `Money` có cùng currency và amount có thể được xem là bằng nhau dù được tạo thành hai instance riêng.

```java
String left = new String("runtime");
String right = new String("runtime");

System.out.println(left == right);      // false
System.out.println(left.equals(right)); // true
```

Không nên dùng `equals()` khi câu hỏi thực sự là “đây có phải đúng object instance ban đầu không?”. Ngược lại, cũng không nên dùng `==` để so sánh nội dung chuỗi hoặc giá trị object nếu hợp đồng của kiểu yêu cầu equality logic.

### 3.3 `System.identityHashCode()` không phải địa chỉ và không phải ID duy nhất

`System.identityHashCode(object)` trả về identity hash code của object, ngay cả khi class override `hashCode()`. Với cùng một object trong thời gian sống của nó, giá trị identity hash code được giữ ổn định theo hợp đồng API.

Tuy nhiên, identity hash code:

- Không phải địa chỉ bộ nhớ.
- Không bảo đảm duy nhất giữa các object khác nhau; collision được phép.
- Không phải ID ổn định qua các lần chạy JVM.
- Không nên dùng làm khóa duy nhất để lưu object trong hệ thống bên ngoài.

Ví dụ:

```java
Object one = new Object();
Object two = new Object();

int oneHash = System.identityHashCode(one);
int sameOneHash = System.identityHashCode(one);

System.out.println(oneHash == sameOneHash); // true
System.out.println(one == two);             // false
```

Không có bảo đảm `oneHash != System.identityHashCode(two)`. Hai object khác nhau có thể có cùng identity hash code. Nếu cần kiểm tra identity, hãy dùng `==`; nếu cần ID nghiệp vụ hoặc ID phân tán, hãy tạo ID riêng như UUID hoặc khóa cơ sở dữ liệu.

### 3.4 `IdentityHashMap` dùng identity thay vì `equals()`

`IdentityHashMap` là một collection đặc biệt sử dụng `==` để so sánh key thay vì `equals()`. Nó phù hợp với các thuật toán cần phân biệt instance, ví dụ duyệt object graph, phát hiện chu trình hoặc lưu metadata theo đúng object identity.

```java
import java.util.IdentityHashMap;
import java.util.Map;

Map<Object, String> labels = new IdentityHashMap<>();

String first = new String("same");
String second = new String("same");

labels.put(first, "object-1");
labels.put(second, "object-2");

System.out.println(labels.size()); // 2
```

Với `HashMap`, hai key chuỗi này được xem là bằng nhau theo `equals()` nên entry thứ hai sẽ thay thế giá trị của entry đầu tiên. Với `IdentityHashMap`, chúng là hai instance khác nhau nên giữ hai entry.

Object identity cũng khác với **class identity**. Hai object có thể là hai instance khác nhau của cùng một `Class<?>`; ngược lại, hai object có thể có cùng binary class name nhưng `Class<?>` khác nhau nếu được định nghĩa bởi class loader khác nhau. `object.getClass()` trả về class identity của object, còn `object == other` so sánh identity của hai instance.

## 4. GC có thể di chuyển object nhưng identity vẫn được giữ

### 4.1 Collector có thể di chuyển object

Một số GC sử dụng copy, compact hoặc evacuation để di chuyển object còn sống tới vùng nhớ khác. Việc di chuyển giúp thu hồi vùng trống, giảm phân mảnh hoặc phục vụ chiến lược quản lý heap.

```mermaid
flowchart LR
    subgraph Before[Trước GC]
        A1[Object A tại vùng X]
        B1[Object B tại vùng Y]
    end
    subgraph After[Sau khi di chuyển]
        A2[Object A tại vùng Z]
        B2[Object B tại vùng W]
    end
    A1 -. GC relocate .-> A2
    B1 -. GC relocate .-> B2
```

Sau khi object được di chuyển, JVM cập nhật các tham chiếu mà runtime quản lý để ứng dụng tiếp tục truy cập đúng object. Đối với chương trình Java, object vẫn là cùng instance: `==` giữa các tham chiếu tới object đó vẫn giữ ngữ nghĩa, trạng thái field được bảo toàn và identity hash code theo hợp đồng không biến thành identity của một object khác.

Không phải mọi GC đều di chuyển mọi object; có collector hoặc vùng heap không di chuyển. Nhưng ứng dụng Java không được dựa vào giả định object sẽ luôn ở cùng địa chỉ. JVM implementation có quyền lựa chọn chiến lược GC.

### 4.2 Vì sao giữ địa chỉ object trong native code là nguy hiểm?

Nếu native code lấy một địa chỉ nội bộ của object rồi lưu lại, GC có thể di chuyển object trong lúc native code vẫn giữ địa chỉ cũ. Khi đó con trỏ có thể trỏ tới vùng nhớ đã được tái sử dụng hoặc không còn chứa object ban đầu.

Đây là một trong các lý do JNI không định nghĩa `jobject` như một con trỏ C thông thường tới object layout. JNI reference là handle opaque do JVM quản lý. Native code phải dùng JNI API để truy cập và giữ tham chiếu, thay vì tự diễn giải nó thành địa chỉ object.

## 5. Native address là gì?

### 5.1 Địa chỉ thuộc không gian bộ nhớ của tiến trình

Native address là vị trí của vùng nhớ trong không gian địa chỉ ảo của tiến trình. Native code có thể biểu diễn địa chỉ bằng con trỏ như `void*`, `char*` hoặc kiểu pointer cụ thể.

Vùng nhớ đó có thể đến từ:

- `malloc()`/`free()` hoặc allocator của native library.
- Bộ nhớ của direct buffer do JVM/runtime cấp phát ngoài heap.
- API hệ điều hành như memory mapping.
- Foreign Function & Memory API trong Java hiện đại.
- Một vùng nhớ native được truyền vào từ thiết bị, thư viện hoặc runtime bên ngoài.

Một địa chỉ native chỉ có ý nghĩa trong không gian địa chỉ của tiến trình và trong khoảng thời gian vùng nhớ còn được cấp phát. Không thể lưu địa chỉ đó như ID lâu dài, chuyển nó sang process khác rồi giả định nó vẫn trỏ tới cùng dữ liệu.

### 5.2 Native address không đồng nghĩa với object address

Một direct `ByteBuffer` là một object Java trên heap, nhưng vùng dữ liệu mà nó đại diện có thể nằm ngoài heap. Native address lấy từ buffer là địa chỉ của vùng dữ liệu native, không phải địa chỉ của object `ByteBuffer`.

```text
Java heap                          Native memory
----------                         -------------
ByteBuffer object  --------------> vùng dữ liệu bytes
  position                         address P
  limit                            capacity
  capacity
  metadata
```

Đối tượng Java giữ metadata và quyền truy cập tới vùng dữ liệu; địa chỉ native trỏ tới payload bytes. Hai vòng đời có liên quan nhưng khác nhau: object wrapper có thể trở nên unreachable, còn vùng native phải được giải phóng theo cơ chế quản lý của buffer/runtime hoặc API sở hữu nó.

### 5.3 Không thể lấy địa chỉ object bằng API Java chuẩn

Java SE không cung cấp API portable để lấy địa chỉ native của một object trên heap. Những kỹ thuật dựa trên `Unsafe`, reflection vào trường nội bộ hoặc suy luận từ object header phụ thuộc implementation, có thể thay đổi giữa các phiên bản và có nguy cơ gây lỗi bộ nhớ.

`Instrumentation.getObjectSize()` (nếu có agent) ước lượng shallow size của object theo implementation; nó không trả về địa chỉ object và cũng không tính toàn bộ object graph được tham chiếu.

Các công cụ như JOL có thể giúp khảo sát object layout của một JVM cụ thể. Kết quả chỉ mô tả bản dựng, cờ và kiến trúc đang chạy; không nên dùng offset hoặc header quan sát được như một hợp đồng cho ứng dụng.

## 6. JNI reference là handle opaque, không phải con trỏ object

### 6.1 `jobject` và các loại JNI reference

Khi Java gọi native method, tham số object được chuyển cho native code dưới dạng JNI reference như `jobject`, `jclass`, `jstring` hoặc các kiểu con liên quan. Đây là handle opaque do JVM quản lý. Native code không được dereference nó như một struct chứa field của object.

JNI có các loại reference chính:

| Loại | Vòng đời | Cách dùng |
|---|---|---|
| Local reference | Thường hợp lệ trong lần gọi native method hiện tại; tự được giải phóng khi native method kết thúc. | Truy cập object trong phạm vi lời gọi JNI. |
| Global reference | Tồn tại qua nhiều lần gọi native method cho đến khi gọi `DeleteGlobalRef`. | Giữ object sống khi native code cần tham chiếu lâu hơn một lời gọi. |
| Weak global reference | Không giữ object sống; có thể được GC xóa khi object không còn reachable mạnh. | Cache hoặc liên kết native không được phép ngăn object thu hồi. |

JNI reference không nên được so sánh bằng toán tử pointer `==` để kết luận hai handle đại diện cùng object. Dùng `IsSameObject`:

```c
if ((*env)->IsSameObject(env, refA, refB)) {
    /* Hai JNI reference đại diện cùng object hoặc cùng null. */
}
```

Hai handle khác nhau vẫn có thể đại diện cùng object. Ngược lại, cách JVM biểu diễn handle không phải điều native code được phép dựa vào.

### 6.2 Local reference trong vòng lặp

Local reference được tự giải phóng khi native method kết thúc, nhưng nếu native method tạo rất nhiều local reference trong một vòng lặp dài, chúng có thể tích lũy và làm cạn local reference table.

Có thể chủ động xóa reference:

```c
for (jsize i = 0; i < count; i++) {
    jobject item = (*env)->GetObjectArrayElement(env, array, i);
    if (item == NULL) {
        continue;
    }

    process_item(env, item);
    (*env)->DeleteLocalRef(env, item);
}
```

Hoặc dùng `PushLocalFrame`/`PopLocalFrame` để quản lý một nhóm local reference trong phạm vi con. Với global reference, native code phải gọi `DeleteGlobalRef` khi không còn cần giữ object.

### 6.3 Giữ object qua nhiều lần gọi native

Nếu native code cần giữ object sau khi native method trả về, không được lưu local reference rồi dùng lại ở lần gọi sau. Hãy tạo global reference:

```c
jobject global = (*env)->NewGlobalRef(env, localObject);
if (global == NULL) {
    /* Xử lý lỗi cấp phát reference hoặc exception pending. */
}

/* Lưu global trong cấu trúc native có quản lý vòng đời. */

/* Khi không còn dùng: */
(*env)->DeleteGlobalRef(env, global);
```

Global reference giữ object reachable từ góc nhìn GC. Nếu quên xóa global reference, object và các object mà nó giữ có thể không được thu hồi, tạo memory leak. Đây là lý do lifecycle của JNI reference phải gắn với lifecycle của native resource.

Weak global reference có thể bị xóa bởi GC. Trước khi sử dụng, native code cần kiểm tra bằng JNI API phù hợp và không giả định referent vẫn còn tồn tại.

## 7. Truy cập vùng native memory qua direct ByteBuffer

`ByteBuffer.allocateDirect()` tạo buffer có dữ liệu được lưu ngoài heap theo cơ chế của runtime. JNI có thể lấy địa chỉ vùng dữ liệu bằng `GetDirectBufferAddress()` nếu implementation hỗ trợ direct buffer đó.

Java:

```java
import java.nio.ByteBuffer;

public class NativeBridge {
    static native void consume(ByteBuffer buffer);

    public static void main(String[] args) {
        ByteBuffer buffer = ByteBuffer.allocateDirect(1024);
        buffer.putInt(42);
        buffer.flip();
        consume(buffer);
    }
}
```

Native code (minh họa JNI):

```c
#include <jni.h>
#include <stdint.h>

JNIEXPORT void JNICALL
Java_NativeBridge_consume(JNIEnv *env, jclass type, jobject buffer) {
    void *address = (*env)->GetDirectBufferAddress(env, buffer);
    jlong capacity = (*env)->GetDirectBufferCapacity(env, buffer);

    if (address == NULL || capacity < 0) {
        return; /* Buffer không trực tiếp hoặc runtime không hỗ trợ truy cập. */
    }

    /* Với ByteBuffer, capacity được tính theo byte. */
    if (capacity > 0) {
        unsigned char *bytes = (unsigned char *) address;
        consume_bytes(bytes, (size_t) capacity);
    }
}
```

Địa chỉ trả về là địa chỉ dữ liệu của direct buffer, không phải địa chỉ object `ByteBuffer`. Native code phải tôn trọng giới hạn capacity, alignment, byte order và cách đồng bộ dữ liệu giữa Java/native. Không truy cập ngoài vùng buffer và không giải phóng vùng nhớ mà runtime sở hữu.

Nếu native code muốn giữ pointer sau khi native method kết thúc, phải có thiết kế ownership rõ ràng: giữ một global reference tới buffer khi cần giữ wrapper sống, đồng thời xác định thời điểm buffer/native memory được giải phóng. Không được lưu pointer rồi giả định vùng dữ liệu sẽ tồn tại vô thời hạn.

## 8. Mảng Java và con trỏ native

JNI có các API như `GetIntArrayElements`, `GetByteArrayElements` hoặc `GetPrimitiveArrayCritical` để truy cập dữ liệu của primitive array. Những API này có thể trả về con trỏ trực tiếp tới vùng dữ liệu hoặc một bản sao tạm thời, tùy implementation.

Do đó, native code phải luôn gọi hàm release tương ứng:

```c
jboolean isCopy = JNI_FALSE;
jbyte *elements = (*env)->GetByteArrayElements(env, array, &isCopy);
if (elements == NULL) {
    return; /* Có thể có exception pending. */
}

jsize length = (*env)->GetArrayLength(env, array);
process_bytes(elements, length);

(*env)->ReleaseByteArrayElements(env, array, elements, 0);
```

Tham số `mode` của `ReleaseByteArrayElements` quyết định cách đồng bộ thay đổi nếu API trả bản sao; `0` yêu cầu copy-back nếu cần và giải phóng bản sao. `JNI_ABORT` bỏ thay đổi trên bản sao; `JNI_COMMIT` commit thay đổi nhưng không nhất thiết giải phóng buffer tạm ngay. Cần đọc đúng hợp đồng API và luôn release theo cách phù hợp.

`GetPrimitiveArrayCritical` và `GetStringCritical` có ràng buộc nghiêm ngặt hơn. JVM có thể cần pin dữ liệu hoặc trả bản sao; trong critical section, native code phải tránh thao tác kéo dài hoặc gọi các JNI function không được phép. Hãy giữ vùng critical ngắn và luôn gọi release tương ứng.

Không được giả định con trỏ từ `GetByteArrayElements` là địa chỉ object array trên heap hoặc có thể giữ sau khi release. Sau khi gọi release, con trỏ không còn hợp lệ để sử dụng.

## 9. Native memory và Foreign Function & Memory API

Java hiện đại có Foreign Function & Memory (FFM) API để làm việc với vùng nhớ native có vòng đời và quyền truy cập rõ ràng. Trong các JDK hiện đại, `MemorySegment` biểu diễn một vùng nhớ và `Arena` quản lý scope/lifetime của vùng đó.

Ví dụ với API chuẩn hóa từ JDK 22:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

public class NativeMemoryExample {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(1024);
            segment.set(java.lang.foreign.ValueLayout.JAVA_INT, 0, 42);

            int value = segment.get(java.lang.foreign.ValueLayout.JAVA_INT, 0);
            System.out.println(value);
        } // Arena đóng: vùng native memory trong scope được giải phóng.
    }
}
```

`MemorySegment` là object Java mô tả vùng nhớ; nó không phải Java reference tới object heap theo nghĩa thông thường và cũng không phải một object ID. `Arena` xác định vòng đời vùng native memory. Khi arena đóng, các truy cập tiếp theo qua segment thuộc scope đó sẽ bị từ chối theo quy tắc API.

FFM API giúp ràng buộc lifetime và quyền truy cập rõ ràng hơn so với việc tự lưu con trỏ tùy ý. Dù vậy, vẫn cần tránh truy cập segment sau khi scope đóng, truy cập vượt bounds hoặc chia sẻ vùng nhớ không đúng chế độ thread access.

## 10. Định danh object trong các công cụ chẩn đoán

### 10.1 Heap dump và object ID

Một số định dạng heap dump hoặc công cụ phân tích hiển thị object ID, object address hoặc số định danh nội bộ để liên kết node trong cùng snapshot. Những giá trị này phục vụ công cụ, không phải Java reference có thể dùng trong ứng dụng.

Không nên:

- Lưu object ID từ heap dump rồi dùng nó để tìm object trong một lần chạy khác.
- So sánh ID giữa hai heap dump để kết luận chắc chắn hai object là cùng instance.
- Diễn giải một giá trị địa chỉ trong heap dump thành pointer có thể dereference từ native code.

Khi phân tích heap dump, hãy dùng retained size, dominator tree, GC roots, class và đường tham chiếu để hiểu object graph. Nếu cần nhận diện một object trong logic ứng dụng, hãy bổ sung ID nghiệp vụ hoặc logging có chủ đích thay vì dựa vào địa chỉ bộ nhớ.

### 10.2 JFR và log

Java Flight Recorder có thể ghi nhận allocation sample, class, stack trace và các sự kiện runtime liên quan. Dữ liệu này hữu ích để tìm nơi tạo nhiều object hoặc giữ tham chiếu lâu, nhưng không nên coi một địa chỉ hiển thị bởi công cụ là ID bền vững của object qua nhiều lần GC hoặc nhiều recording.

Để kiểm tra identity trong code, có thể log:

```java
static void logObject(String label, Object value) {
    System.out.printf(
            "%s class=%s identityHash=%08x%n",
            label,
            value == null ? "null" : value.getClass().getName(),
            System.identityHashCode(value));
}
```

Log này chỉ hỗ trợ chẩn đoán. Identity hash có thể collision; nếu cần xác nhận chắc chắn hai tham chiếu trong cùng tiến trình trỏ tới cùng object, phải so sánh chúng bằng `==` tại nơi có thể truy cập cả hai.

## 11. Những lỗi native thường gặp khi nhầm lẫn reference và address

| Lỗi | Nguyên nhân | Cách phòng tránh |
|---|---|---|
| Use-after-free | Native code dùng pointer sau khi vùng nhớ đã được giải phóng hoặc scope đã đóng. | Gắn pointer với owner/lifetime rõ ràng; không dùng sau `free`, `close` hoặc đóng `Arena`. |
| Double free | Hai thành phần cùng nghĩ mình sở hữu vùng nhớ và giải phóng hai lần. | Quy định một owner duy nhất hoặc hợp đồng transfer ownership rõ ràng. |
| Native memory leak | Vùng nhớ cấp phát bằng native allocator không được giải phóng. | Dùng RAII/`AutoCloseable`, FFM `Arena` hoặc cleanup tương ứng. |
| JNI local reference leak | Tạo quá nhiều local references trong một native method dài. | `DeleteLocalRef`, `PushLocalFrame` và `PopLocalFrame`. |
| JNI global reference leak | Tạo global reference nhưng không gọi `DeleteGlobalRef`. | Quản lý global ref cùng lifecycle của object/resource. |
| Dùng stale object pointer | Giữ địa chỉ nội bộ của object heap qua GC hoặc sau khi object không còn hợp lệ. | Không lấy/lưu object address; dùng JNI handles và API chuẩn. |
| Sai dữ liệu array | Giữ con trỏ sau `Release...` hoặc quên release. | Ghép cặp Get/Release và tuân thủ mode/copy semantics. |
| Cạn direct memory | Tạo nhiều direct buffer hoặc giữ buffer/native region quá lâu. | Theo dõi direct memory, giới hạn allocation và quản lý vòng đời buffer. |

## 12. Quy trình chọn đúng khái niệm khi thiết kế

Khi một thành phần Java/native cần trao đổi dữ liệu, hãy xác định nhu cầu trước:

1. **Cần truy cập một object Java?** Giữ Java reference trong code Java; ở JNI dùng `jobject`/`jclass` và API JNI. Không chuyển object reference thành địa chỉ tự chế.
2. **Cần biết hai biến có cùng instance?** Dùng `==`; dùng `IdentityHashMap` nếu cấu trúc dữ liệu cần equality theo identity.
3. **Cần so sánh giá trị/nghiệp vụ?** Dùng `equals()` hoặc một khóa nghiệp vụ được định nghĩa rõ.
4. **Cần log dấu hiệu nhận diện object?** Có thể dùng `System.identityHashCode()` như thông tin hỗ trợ, nhưng không xem nó là ID duy nhất hoặc địa chỉ.
5. **Cần native code truy cập bytes?** Dùng direct `ByteBuffer`, JNI array access hoặc FFM `MemorySegment`; lấy địa chỉ chỉ qua API được thiết kế cho vùng native đó.
6. **Cần giữ vùng nhớ lâu hơn một lời gọi?** Giữ owner hợp lệ, dùng global reference nếu cần giữ object Java sống, và có quy trình đóng/giải phóng tường minh.
7. **Cần hiểu footprint hoặc object layout?** Dùng heap dump/JFR/JOL và công cụ phù hợp với JVM đang chạy; không đưa kết quả layout nội bộ vào logic portable.

## 13. Những điểm cần ghi nhớ

- Java reference là giá trị tham chiếu theo mô hình JVM, không phải con trỏ C/C++ mà ứng dụng có thể thực hiện pointer arithmetic.
- JVM không bắt buộc cách biểu diễn reference; compressed oops, handle hoặc các tối ưu JIT có thể làm địa chỉ/kích thước vật lý khác nhau.
- Object identity là danh tính instance; `==` kiểm tra cùng object, còn `equals()` thường kiểm tra equality theo nội dung hoặc nghiệp vụ.
- `System.identityHashCode()` không phải địa chỉ và không bảo đảm duy nhất; collision được phép.
- GC có thể di chuyển object và cập nhật tham chiếu mà ứng dụng quản lý; object identity vẫn được bảo toàn theo ngữ nghĩa Java.
- Native address trỏ tới một vùng nhớ trong tiến trình, thường có owner và lifetime riêng; direct buffer address trỏ tới payload native, không phải địa chỉ wrapper object.
- JNI `jobject` là opaque handle. Dùng `IsSameObject`, quản lý local/global/weak global references đúng vòng đời và không dereference handle như pointer.
- JNI array/string access có thể trả pointer trực tiếp hoặc bản sao; luôn release đúng API và không dùng pointer sau release.
- FFM `MemorySegment` và `Arena` cung cấp mô hình scope/lifetime rõ ràng cho native memory; không nhầm segment với object reference.
- Heap dump object ID, JFR data và identity hash là dữ liệu chẩn đoán; không dùng làm địa chỉ hoặc ID bền vững qua lần chạy.
