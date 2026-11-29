# Điều khiển `allow`, `warn`, `debug` và `deny` bằng `--sun-misc-unsafe-memory-access`

## 1. Bối cảnh: Java 24 cảnh báo các thao tác truy cập bộ nhớ không được hỗ trợ

Trong lịch sử, nhiều thư viện Java hiệu năng cao từng dùng `sun.misc.Unsafe` để đọc/ghi trực tiếp vùng nhớ, truy cập trường object theo **offset**, làm phép **compare-and-swap** hoặc cấp phát bộ nhớ native. Những kỹ thuật đó có thể giúp triển khai cấu trúc dữ liệu cấp thấp, nhưng đi kèm hai rủi ro lớn:

- **Rủi ro tính đúng và an toàn bộ nhớ:** offset sai, địa chỉ không hợp lệ, truy cập sau khi giải phóng hay thứ tự bộ nhớ không phù hợp có thể gây lỗi khó dự đoán, data race hoặc làm hỏng cả tiến trình.
- **Rủi ro nâng cấp:** `sun.misc.Unsafe` là **API nội bộ không được hỗ trợ**, không thuộc hợp đồng Java SE. Những memory-access methods đã có API chuẩn thay thế và đang trên lộ trình **bị loại bỏ**.

**JEP 471 — Deprecate the Memory-Access Methods in `sun.misc.Unsafe` for Removal** đánh dấu nhiều phương thức truy cập bộ nhớ là **`@Deprecated(forRemoval = true)` từ JDK 23**. **JEP 498 — Warn upon Use of Memory-Access Methods in `sun.misc.Unsafe`** bổ sung **cảnh báo lúc chạy từ JDK 24**. Để điều khiển hành vi đó, `java` launcher hỗ trợ cờ:

```text
--sun-misc-unsafe-memory-access=allow
--sun-misc-unsafe-memory-access=warn
--sun-misc-unsafe-memory-access=debug
--sun-misc-unsafe-memory-access=deny
```

Trọng tâm của bài thuộc chương **Cảnh báo `sun.misc.Unsafe`** trong module `JAVA_VERSION_JAVA24`: hiểu đúng **bốn chế độ**, quan sát warning/stack trace/exception, và **thay thế mã cũ bằng `VarHandle` hoặc Foreign Function & Memory (FFM) API** thay vì chỉ tắt cảnh báo.

**Lưu ý áp dụng hiện nay, đối chiếu 29/11/2026:** Trên **JDK 24, 25 LTS, 26 và 27**, cờ trên vẫn có giá trị mặc định **`warn`**. `deny` **chưa** là mặc định trên JDK 27; lộ trình thay đổi mặc định hoặc loại bỏ methods là định hướng cho bản tương lai, **không được khẳng định ngày phát hành cụ thể khi chưa có thông báo chính thức**. Java 27 vẫn còn `sun.misc.Unsafe`, nhưng không nên viết phần mềm mới phụ thuộc các memory-access methods đã deprecated for removal.

### Mục tiêu học tập

Sau khi đọc bài, bạn sẽ:

1. Phân biệt **compile-time deprecation warning** với **runtime warning** của JEP 498.
2. Giải thích và thử được `allow`, `warn`, `debug`, `deny`, bao gồm tần suất cảnh báo và loại exception.
3. Biết vì sao một warning trong `warn` **không cho biết đầy đủ mọi call site**.
4. Đọc stack trace `debug`, phát hiện dependency qua `jdeps`, `javac` và JFR.
5. Phân biệt cờ `--sun-misc-unsafe-memory-access` với `--illegal-native-access`, `--enable-native-access` hoặc `--add-opens`.
6. Thay truy cập fields/arrays bằng **`VarHandle`**, bộ đếm bằng **`AtomicInteger`** khi thích hợp, và off-heap memory bằng **`MemorySegment` + `Arena`**.
7. Thiết kế kiểm thử `deny` cho CI/staging, đánh giá nguy cơ từ third-party libraries và quy trình cập nhật JDK có kiểm soát.

## 2. Phiên bản và trạng thái: deprecated không đồng nghĩa đã bị xóa

| JDK | Thay đổi | Ứng dụng cần hiểu |
| --- | --- | --- |
| **JDK 9** | [JEP 193 — Variable Handles](https://openjdk.org/jeps/193) cung cấp `VarHandle`. | Có API chuẩn cho fields, arrays, atomic operations, ordering. |
| **JDK 22** | [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454) trở thành **final**. | Có API chuẩn cho nhiều use case off-heap với bounds/lifetime checks. |
| **JDK 23** | [JEP 471](https://openjdk.org/jeps/471) — memory-access methods trong `sun.misc.Unsafe` **deprecated for removal**. | Biên dịch có thể phát cảnh báo; tùy chọn runtime đã được chuẩn bị, nhưng chưa mặc định cảnh báo như JDK 24. |
| **JDK 24** | [JEP 498](https://openjdk.org/jeps/498) — bật **runtime warning** theo mặc định. | `--sun-misc-unsafe-memory-access=warn` là mặc định. |
| **JDK 25 LTS** | JEP 498 tiếp tục áp dụng. | Không dùng LTS như lý do trì hoãn sửa mã không được hỗ trợ. |
| **JDK 26** | Các chế độ vẫn có; `warn` mặc định theo launcher. | Không suy từ các kế hoạch sớm rằng `deny` đã mặc định. |
| **JDK 27** | Oracle `java` manpage vẫn nêu **`warn` là mặc định**. | Chủ động thử `deny` và di chuyển khỏi Unsafe; các phương thức hiện vẫn tồn tại nhưng hướng thay thế phải là API chuẩn. |

**Phạm vi chính xác:** JEP 498 áp dụng cho **các phương thức truy cập bộ nhớ của `sun.misc.Unsafe`** được liệt kê/đánh dấu là không được hỗ trợ, **không phải mọi API có chữ “Unsafe” hoặc mọi hoạt động JVM**. Chỉ `import sun.misc.Unsafe;` hay khai báo một trường kiểu `Unsafe` chưa nhất thiết tạo runtime warning; warning xuất hiện khi **một memory-access method thuộc phạm vi JEP được gọi**.

JDK 23 có thể đã cảnh báo **khi biên dịch** do `@Deprecated(forRemoval=true)`, nhưng JDK 24 là mốc thay đổi **cảnh báo runtime mặc định**. Hai loại cảnh báo cần được kiểm thử riêng.

**Định hướng tương lai, không phải trạng thái đã xảy ra:** OpenJDK dự kiến tiến dần đến `deny` mặc định rồi loại bỏ memory-access methods. Từ những kế hoạch cũ từng nêu “JDK 26 hoặc sau” **không được suy rằng JDK 26/27 đã chuyển sang deny**: hãy kiểm tra manpage và hành vi của đúng JDK đang triển khai.

## 3. Bốn chế độ hoạt động như thế nào?

| Chế độ | Cho thực hiện memory-access method? | Diagnostic lúc chạy | Ý nghĩa |
| --- | --- | --- | --- |
| **`allow`** | **Có** | **Không có runtime warning** từ cơ chế này. | Chỉ là biện pháp tương thích tạm thời; che dấu rủi ro nâng cấp. |
| **`warn`** | **Có** | In warning tại **lần gọi memory-access method đầu tiên**, **tối đa một warning trong toàn JVM**. | **Mặc định trên JDK 24–27**; báo rằng vẫn tồn tại code dùng Unsafe. |
| **`debug`** | **Có** | In **một dòng warning và stack trace cho mỗi lần gọi** memory-access method. | Tìm **call sites** trong ứng dụng/dependency; log nhiều và có overhead. |
| **`deny`** | **Không** | Ném **`UnsupportedOperationException` trên mỗi lần sử dụng** memory-access method thuộc diện hạn chế. | Fail-fast để phát hiện ứng dụng chưa sẵn sàng khi methods bị chặn/loại bỏ. |

### 3.1. `allow` — cho qua, nhưng không làm phương thức trở thành API chuẩn

```bash
java --sun-misc-unsafe-memory-access=allow -jar app.jar
```

`allow` giúp **mã legacy vẫn chạy im lặng** về cảnh báo JEP 498. Nó **không**:

- Chuyển `sun.misc.Unsafe` thành API được Java SE bảo đảm tương thích.
- Sửa memory corruption, invalid offset, data races hoặc chi phí GC/CPU.
- Ngăn compiler cảnh báo API nội bộ/deprecated nếu source vẫn tham chiếu.
- Bảo đảm code tiếp tục biên dịch khi memory-access methods bị xóa ở JDK tương lai.
- Tự cấp quyền **JNI/FFM native access** cho một module.

**Dùng khi nào?** Chỉ trong chuyển tiếp có kiểm soát: library đã được kiểm kê, có issue/owner và kế hoạch thay thế, đã kiểm thử trên JDK mục tiêu. Trong môi trường production cần vận hành ngắn hạn, `allow` có thể giảm log nhưng **không phải giải pháp dài hạn** và làm mất một nguồn tín hiệu hữu ích.

### 3.2. `warn` — một cảnh báo cho cả tiến trình, không phải mỗi method/module

```bash
java --sun-misc-unsafe-memory-access=warn -jar app.jar
```

Đây là **chế độ mặc định JDK 24–27**. JVM cho phép phương thức chạy, đồng thời in **một warning khi lần đầu gặp memory-access method thuộc diện cảnh báo**.

Ví dụ một ứng dụng dùng:

```text
sun.misc.Unsafe.getInt(...)
sun.misc.Unsafe.putInt(...)
sun.misc.Unsafe.compareAndSwapInt(...)
```

Nếu cả ba được gọi nhiều lần, `warn` **không in ba warning**. Đừng kết luận chỉ có một nơi dùng Unsafe vì console chỉ có một warning: **giới hạn là một cảnh báo cho JVM**, không phải mỗi class, method hoặc JPMS module.

Cảnh báo ghi ra **stderr**. Output có thể trộn với logs/stderr từ library, và nội dung chính xác có thể khác giữa các JDK builds. Đừng viết test regex phụ thuộc mọi ký tự của một thông báo minh họa.

### 3.3. `debug` — tìm đầy đủ các điểm gọi trong workload đang chạy

```bash
java --sun-misc-unsafe-memory-access=debug -jar app.jar
```

Trong `debug`, **mỗi lần gọi** memory-access method được phát hiện sẽ có **dòng warning và stack trace**. Stack trace giúp tìm:

- Class và method Java gọi `sun.misc.Unsafe`.
- Các thư viện ở giữa đường gọi: buffer, serializer, database driver, framework, native transport.
- Những code path cụ thể chỉ kích hoạt Unsafe dưới một tùy chọn hoặc workload.
- Khả năng thư viện third-party chứ không phải mã ứng dụng trực tiếp là nguồn cảnh báo.

**Không để `debug` trên production chịu tải lớn** nếu chưa đánh giá overhead: một hot loop có thể gọi phương thức hàng triệu lần và tạo lượng stack traces rất lớn, ảnh hưởng latency, CPU, disk và hệ thống log. Hãy chạy trên **staging/test workload đại diện**, ưu tiên một số request có kiểm soát, giữ log theo chính sách bảo mật.

### 3.4. `deny` — chặn mỗi lần sử dụng bằng `UnsupportedOperationException`

```bash
java --sun-misc-unsafe-memory-access=deny -jar app.jar
```

Nếu code đi tới memory-access method đã nằm trong diện hạn chế, nó **không được thực hiện** và JVM ném **`java.lang.UnsupportedOperationException`**. Ngoại lệ có thể bị wrap bởi framework hoặc quá trình class initialization; ví dụ lỗi tại `static` initializer có thể xuất hiện dưới `ExceptionInInitializerError`. Cần theo **root cause**, không chỉ nhìn thông báo cuối.

**`deny` là công cụ kiểm tra sẵn sàng rất hữu ích**, nhưng chưa phải mặc định JDK 27. Mục tiêu của kiểm thử là làm cho code **chạy thành công dưới `deny` mà không cần `allow`**, bằng việc thay APIs và cập nhật dependencies.

### 3.5. Sơ đồ lựa chọn

```mermaid
flowchart TD
    A["Ứng dụng đang dùng sun.misc.Unsafe memory access?"] --> B{"Mục tiêu"}
    B -->|"Dò lần đầu"| C["warn (mặc định)"]
    B -->|"Truy dấu call site"| D["debug trên test/staging"]
    B -->|"Kiểm tra migration"| E["deny trên CI/staging"]
    B -->|"Chuyển tiếp khẩn cấp"| F["allow ngắn hạn có owner"]
    C --> G["jdeps + review dependencies"]
    D --> G
    E --> G
    F --> G
    G --> H["Thay bằng VarHandle / FFM / API chuẩn"]
    H --> I["Chạy lại deny và regression/performance tests"]
```

**Nguyên tắc:** Bốn chế độ là **công cụ chẩn đoán/chuyển tiếp**, không phải bốn chuẩn an toàn bộ nhớ khác nhau. API thay thế và kiểm thử mới giải quyết gốc vấn đề.

## 4. Ví dụ có thể thử: tạo runtime warning của `sun.misc.Unsafe`

Ví dụ này **cố ý gọi API nội bộ để minh họa JEP 498**. Không sao chép kỹ thuật lấy singleton `theUnsafe` hoặc truy cập object theo offset vào sản phẩm mới. Mục 6 cung cấp implementation đúng bằng API chuẩn.

### 4.1. Tệp `UnsafeModeDemo.java` (chỉ để kiểm thử legacy)

```java
import java.lang.reflect.Field;
import sun.misc.Unsafe;

public final class UnsafeModeDemo {
    static final class Counter {
        int value = 7;
    }

    private static Unsafe unsafeForTest() throws Exception {
        // Dùng phản chiếu chỉ để minh họa một legacy dependency.
        // Không dùng kỹ thuật này trong application/library mới.
        Field field = Unsafe.class.getDeclaredField("theUnsafe");
        field.setAccessible(true);
        return (Unsafe) field.get(null);
    }

    public static void main(String[] args) throws Exception {
        Unsafe unsafe = unsafeForTest();

        Counter counter = new Counter();
        Field valueField = Counter.class.getDeclaredField("value");
        long offset = unsafe.objectFieldOffset(valueField);

        // Các memory-access methods được JEP 498 cảnh báo/chặn.
        int before = unsafe.getInt(counter, offset);
        unsafe.putInt(counter, offset, 42);
        int after = unsafe.getInt(counter, offset);

        System.out.println("Before = " + before);
        System.out.println("After = " + after);
    }
}
```

**Lưu ý:** Ví dụ dùng `getInt(Object,long)` và `putInt(Object,long)` trên **một field hợp lệ** do `objectFieldOffset` cung cấp; nó không cố đọc/ghi địa chỉ bộ nhớ tùy ý. Dù vậy đây vẫn là **unsupported API** và không bảo đảm phù hợp khi JDK/HotSpot layout thay đổi. Cũng không được giữ offset quá vòng đời object hoặc giả định offset giống nhau trên mọi JDK.

Một số compiler báo đồng thời:

- Warning vì `sun.misc.Unsafe` là **internal proprietary API**.
- Warning từ các phương thức được đánh dấu **deprecated for removal**.
- Warning runtime theo `--sun-misc-unsafe-memory-access` **chỉ khi thực thi**.

Các warning compiler đó là **kỳ vọng của demo**; không giải quyết bằng cách tắt `-Xlint` để xem như đã migrate.

### 4.2. Compile và chạy bằng JDK 24–27

```bash
java -version
javac -version

javac --add-modules jdk.unsupported \
      -Xlint:deprecation -Xlint:removal \
      UnsafeModeDemo.java

# 1) allow: không in runtime warning JEP 498.
java --add-modules jdk.unsupported \
     --sun-misc-unsafe-memory-access=allow \
     UnsafeModeDemo

# 2) warn: có tối đa một warning, chương trình vẫn chạy.
java --add-modules jdk.unsupported \
     --sun-misc-unsafe-memory-access=warn \
     UnsafeModeDemo

# 3) debug: các memory accesses in trace tương ứng.
java --add-modules jdk.unsupported \
     --sun-misc-unsafe-memory-access=debug \
     UnsafeModeDemo

# 4) deny: chương trình thất bại ở memory-access method đầu tiên.
java --add-modules jdk.unsupported \
     --sun-misc-unsafe-memory-access=deny \
     UnsafeModeDemo
```

Lệnh trên dùng ký hiệu nối dòng `\` của **Linux/macOS shell**. Với Windows PowerShell hoặc `cmd.exe`, đặt từng lệnh `java` trên **một dòng** (đừng sao chép dấu `\` làm ký hiệu nối dòng).

Đối với `allow`/`warn`/`debug`, kết quả nghiệp vụ là:

```text
Before = 7
After = 42
```

Có thể có **warnings/stack traces trên stderr** trước kết quả trên `stdout`. Với `deny`, chương trình **không hoàn tất cả hai dòng**, vì một restricted memory-access method sẽ ném `UnsupportedOperationException`. Tùy phiên bản JDK, lời gọi `objectFieldOffset` hay `getInt` có thể là điểm chặn đầu tiên; kiểm tra stack trace thay vì hardcode tên method gây lỗi.

### 4.3. Quan sát bằng bảng

| Lệnh runtime | Dữ liệu field sau chạy | Kênh diagnostic | Kết quả process |
| --- | --- | --- | --- |
| `allow` | `42` | Không có JEP 498 warning | Hoàn tất nếu không có lỗi khác. |
| `warn` | `42` | **Một warning tối đa** trên stderr | Hoàn tất nếu không có lỗi khác. |
| `debug` | `42` | Warning/stack trace tại mỗi restricted use | Hoàn tất nhưng log có thể nhiều. |
| `deny` | Không bảo đảm ghi được `42` | `UnsupportedOperationException`/stack trace | Thất bại nếu exception không được xử lý. |

**Phân biệt rõ:** `deny` ở đây ném **`UnsupportedOperationException`**, **không phải `IllegalCallerException`** (loại exception mà `--illegal-native-access=deny` sử dụng cho restricted JNI/FFM access).

## 5. Quan hệ giữa phương thức Unsafe, byte offset, heap và native memory

### 5.1. Những kiểu thao tác từng có trong mã legacy

| Nhu cầu cũ | Ví dụ API `sun.misc.Unsafe` | Hướng thay thế được hỗ trợ |
| --- | --- | --- |
| Đọc/ghi field object | `getInt(object, offset)`, `putObject(...)` | `VarHandle` hoặc field access/`volatile` thông thường. |
| CAS trên field | `compareAndSwapInt`/`compareAndSwapObject` | `VarHandle.compareAndSet`, `AtomicInteger`, `AtomicReference`. |
| Biểu đạt memory ordering | `getIntVolatile`, `putOrderedInt`, fences | `VarHandle.getVolatile/setRelease` và các access modes/fences tương ứng. |
| Off-heap allocation | `allocateMemory`, `reallocateMemory`, `freeMemory` | `Arena` và `MemorySegment` (FFM API). |
| Off-heap read/write | `getInt(address)`/`putInt(address, x)` | `MemorySegment.get/set(ValueLayout, offset)`. |
| Bộ đệm bytes đơn giản | Raw memory addressing | `ByteBuffer`/`IntBuffer`, `ByteBuffer.allocateDirect` khi phù hợp. |

**Bảng là hướng quy đổi theo mục đích, không phải mapping 1:1 cho mọi semantics.** Mỗi thao tác Unsafe có thể có memory-ordering, access width, alignment hoặc side effects riêng; mã chuyển đổi phải đối chiếu **Java Memory Model** và Javadoc thay thế. Đừng thay `compareAndSwapInt` bằng một câu lệnh `x = x + 1` nếu nhiều thread dùng chung dữ liệu.

### 5.2. Tại sao offset nguy hiểm trong ứng dụng dài hạn?

Một `long offset` truyền vào Unsafe có thể biểu diễn vị trí field trong object hoặc, tùy overload, địa chỉ ngoài heap. Về mặt bảo trì:

- **Field layout không phải hợp đồng Java SE**: compact object headers, GC, field packing và JVM implementation có thể thay đổi biểu diễn.
- Dùng sai object cùng offset có thể đọc/ghi **field khác loại** hoặc vùng không hợp lệ.
- JVM không tự thực hiện các kiểm tra bounds/lifetime/type safety như những API chuẩn phù hợp.
- Một shared buffer ngoài heap có thể đã bị giải phóng trong khi thread khác vẫn truy cập.
- Code có thể chạy trên một JVM nhưng lỗi trên JVM/CPU khác, hoặc chỉ lỗi dưới tải đồng thời.

Từ JDK 27, **Compact Object Headers** đã bật mặc định trên HotSpot theo JEP 534; đây là ví dụ khác cho thấy giả định offset/heap layout cố định là rủi ro vận hành. **Không suy rằng compact headers là nguyên nhân trực tiếp của warning JEP 498** — đó là **hai thay đổi riêng biệt** có cùng bài học về việc tránh API nội bộ.

## 6. Thay thế trường object bằng `VarHandle` trên Java hiện hành

**`VarHandle`** (JEP 193, chuẩn từ Java 9) cung cấp các kiểu truy cập **có type, tọa độ field và memory-ordering semantics** được quy định rõ. Code không cần biết field ở offset nào.

### 6.1. Ví dụ `VarHandleCounterDemo.java` — chạy độc lập

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class VarHandleCounterDemo {
    private static final class Counter {
        volatile int value = 7;
    }

    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup()
                    .findVarHandle(Counter.class, "value", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public static void main(String[] args) {
        Counter counter = new Counter();

        int before = (int) VALUE.getVolatile(counter);
        boolean updated = VALUE.compareAndSet(counter, 7, 42);
        int after = (int) VALUE.getVolatile(counter);

        System.out.println("Before = " + before);
        System.out.println("CAS succeeded = " + updated);
        System.out.println("After = " + after);
    }
}
```

Chạy trên **JDK 24–27** (không cần preview/native access flags):

```bash
javac --release 24 VarHandleCounterDemo.java
java --sun-misc-unsafe-memory-access=deny VarHandleCounterDemo
```

Kỳ vọng:

```text
Before = 7
CAS succeeded = true
After = 42
```

**Điểm chính:**

- `findVarHandle` yêu cầu quyền truy cập hợp lệ tới field khi tạo handle.
- `getVolatile` thực hiện volatile read; `compareAndSet` là thao tác nguyên tử theo hợp đồng `VarHandle`.
- Không có `sun.misc.Unsafe` và không cần phụ thuộc `jdk.unsupported`.
- Chạy với **`deny` vẫn thành công**, cho thấy đoạn code này không gọi nhóm Unsafe memory-access methods bị chặn.
- Khi viết concurrent algorithm, phải phân biệt `get/set`, `getOpaque`, `getAcquire`/`setRelease`, `getVolatile`/`setVolatile` và atomic access modes. Không thể đổi sang mode yếu hơn chỉ để tăng benchmark rồi bỏ qua happens-before requirements.

**Nếu chỉ cần bộ đếm:** `AtomicInteger` hoặc `LongAdder` có thể đơn giản hơn `VarHandle`. Không nhất thiết tự viết CAS loop khi Java SE đã có abstraction phù hợp.

### 6.2. Array elements cũng có `VarHandle`

Đoạn minh họa dùng `MethodHandles.arrayElementVarHandle`:

```java
VarHandle element = MethodHandles.arrayElementVarHandle(int[].class);
int[] values = {7, 8, 9};

int first = (int) element.get(values, 0);
element.set(values, 0, 42);
boolean success = element.compareAndSet(values, 1, 8, 80);

System.out.println(first);    // 7
System.out.println(success);  // true
```

Đây là **đoạn code tích hợp**, giả định đã import `MethodHandles`/`VarHandle`. Bạn dùng **index của array**, không phải địa chỉ memory tính từ base offset và element stride không được Java SE đảm bảo.

## 7. Thay thế raw off-heap access bằng FFM `MemorySegment`/`Arena`

**Foreign Function & Memory API** trở thành final từ **JDK 22 (JEP 454)**. Với nhu cầu cấp phát và đọc/ghi memory ngoài Java heap, `MemorySegment` cung cấp cách biểu diễn vùng nhớ **có giới hạn (bounds)**, còn `Arena` quản lý **lifetime**.

### 7.1. Ví dụ `OffHeapSafeDemo.java` — chạy độc lập

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class OffHeapSafeDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            // Cấp phát đúng dung lượng và alignment của một int.
            MemorySegment segment = arena.allocate(ValueLayout.JAVA_INT);

            segment.set(ValueLayout.JAVA_INT, 0, 42);
            int value = segment.get(ValueLayout.JAVA_INT, 0);

            System.out.println("Value = " + value);
            System.out.println("Bytes = " + segment.byteSize());
        } // Arena đóng: vùng native do arena sở hữu được giải phóng.
    }
}
```

Biên dịch và chạy với **JDK 24–27**:

```bash
javac --release 24 OffHeapSafeDemo.java
java --sun-misc-unsafe-memory-access=deny OffHeapSafeDemo
```

Kỳ vọng:

```text
Value = 42
Bytes = 4
```

**Cần hiểu đúng:**

1. `MemorySegment.set/get` dùng **`ValueLayout.JAVA_INT`** và **offset tính bằng byte**; JVM kiểm tra ranh giới vùng nhớ và lifetime phù hợp.
2. `Arena.ofConfined()` gắn vùng nhớ với **thread sở hữu**; không truyền segment sang thread khác rồi dùng tùy ý. Nếu cần chia sẻ giữa thread, xem `Arena.ofShared()` và hợp đồng đồng bộ.
3. `try-with-resources` giúp đóng arena rõ ràng; **không tiếp tục dùng segment sau khi arena đã đóng**.
4. Trong ví dụ này, cấp phát `Arena` và đọc/ghi `MemorySegment` thông thường **không đòi `--enable-native-access`**. Những **FFM restricted methods** khác như `Linker.downcallHandle` hoặc `SymbolLookup.libraryLookup` có thể yêu cầu flag đó. Không đánh đồng sử dụng FFM memory access với việc gọi native code.
5. FFM tạo ra **spatial/temporal safety** mà raw address API của Unsafe không có; tuy nhiên logic Java vẫn phải xử lý đúng encoding, byte order, alignment và concurrency.

### 7.2. Chọn replacement theo nhu cầu

| Bài toán | API nên ưu tiên | Ghi chú |
| --- | --- | --- |
| Atomic counter/accumulator | `AtomicInteger`, `LongAdder` | Đơn giản, dễ kiểm thử, có concurrency semantics rõ. |
| Truy cập field object có nhiều access modes | `VarHandle` | Có checked field type/coordinate, CAS, acquire/release, volatile. |
| Xử lý array primitive | Mảng Java/`VarHandle`/`Arrays`/`ByteBuffer` | Không dùng raw array base offset. |
| Off-heap buffer có lifetime tường minh | `MemorySegment` + `Arena` | Giới hạn memory và scope, dễ quản lý resource. |
| Cấu trúc dữ liệu nhị phân trong native memory | `MemoryLayout` + `VarHandle` / `MemorySegment` | Quy định byte order, alignment, field layout rõ ràng. |
| Gọi native C function | FFM `Linker`/`SymbolLookup` hoặc JNI khi bắt buộc | Có **cơ chế native access riêng**, cần kiểm thử ABI/OS. |

**Không biến mọi `sun.misc.Unsafe` call thành `MemorySegment` một cách máy móc.** Nếu dữ liệu là **Java heap object**, ưu tiên `VarHandle`/Java fields. Nếu dữ liệu là **native memory**, dùng FFM. Các câu hỏi về type, memory ordering và lifetime quyết định migration đúng.

## 8. Phân biệt ba cơ chế CLI dễ nhầm

Trong JDK 24–27 có ít nhất ba vấn đề không đồng nhất:

| CLI option | Phạm vi | Runtime warning/exception | Kết luận |
| --- | --- | --- | --- |
| **`--sun-misc-unsafe-memory-access=...`** | Memory-access methods của **`sun.misc.Unsafe`**. | `warn`: tối đa một **toàn JVM**; `debug`: mỗi call + trace; `deny`: **`UnsupportedOperationException`**. | Trọng tâm JEP 498. |
| **`--illegal-native-access=...`** | Restricted JNI library load/native method binding và restricted FFM methods. | `warn`: tối đa một **theo module**; `deny`: **`IllegalCallerException`**. | Chính sách **JEP 472**, khác Unsafe. |
| **`--enable-native-access=M1,M2/ALL-UNNAMED`** | Cấp quyền cho named/unnamed **modules** dùng restricted native operations. | Có thể cho JNI/FFM hợp lệ mà không warning. | **Không** biến các `sun.misc.Unsafe` memory-access methods thành API được hỗ trợ hoặc miễn `deny`. |

Ví dụ một ứng dụng dùng **cả Unsafe lẫn FFM downcall** có thể cần **hai nhóm cờ độc lập** trong test:

```bash
java --sun-misc-unsafe-memory-access=deny \
     --illegal-native-access=deny \
     --enable-native-access=com.example.ffi \
     --module-path mods \
     --module com.example.app/com.example.app.Main
```

Đây là **mẫu lệnh** cho ứng dụng có các modules nói trên, không phải demo tự chạy. Nó sẽ **chặn Unsafe** ở mọi nơi, đồng thời **cho phép restricted FFM/JNI** trong `com.example.ffi`, không tự cấp quyền cho các modules khác.

**Các cờ thường bị dùng nhầm cũng không sửa được vấn đề:**

- `--enable-preview`: bật preview features của ngôn ngữ/API; JEP 498 **không phải preview**.
- `--add-opens` và `--add-exports`: điều chỉnh encapsulation/module access; **không thay `deny` của Unsafe**.
- `--illegal-access`: cơ chế reflective access cũ đã obsolete từ JDK 17, **không áp dụng cho cảnh báo này**.
- `-Djava.library.path`: tìm shared libraries; **không liên quan** tới việc gọi `getInt`/`putInt` trên Unsafe.
- `--add-modules jdk.unsupported`: làm module có thể resolve khi cần cho demo legacy; **không tắt runtime warning hoặc cho qua `deny`**.
- Không có cú pháp theo kiểu `--sun-misc-unsafe-memory-access=com.vendor.library` để cho phép riêng một module. **Bốn chế độ của cờ này áp dụng cho toàn JVM**.

## 9. Chẩn đoán thư viện gây warning: compiler, `jdeps`, runtime trace, JFR

Một warning ở `warn` chỉ báo rằng **đã có ít nhất một memory-access method không được hỗ trợ được gọi**, không chứng minh mọi phụ thuộc đã được phát hiện.

### 9.1. Compile-time warnings và code review

Khi biên dịch source legacy:

```bash
javac -Xlint:deprecation -Xlint:removal MyLegacyClass.java
```

Trình biên dịch có thể báo:

- Reference đến **internal/proprietary API** như `sun.misc.Unsafe`.
- Lời gọi method **deprecated for removal**.
- Các cảnh báo khác do dependency/JDK source target.

**Compile-time checks không thay thế runtime test:** một third-party JAR đã biên dịch sẽ không nhất thiết được recompile cùng mã ứng dụng, và source Java của bạn có thể không import Unsafe nhưng vẫn sử dụng gián tiếp qua thư viện.

### 9.2. `jdeps --jdk-internals` để tìm các tham chiếu tĩnh

Với một ứng dụng đã đóng gói:

```bash
jdeps --jdk-internals --recursive app.jar
```

Nếu có thư viện trong classpath:

```bash
jdeps --jdk-internals --recursive \
      --class-path "lib/*" \
      app.jar
```

Kết quả có thể chỉ ra **class phụ thuộc `sun.misc.Unsafe`** và gợi ý thay thế. Điều này phù hợp để kiểm kê dependency. Tuy nhiên:

- `jdeps` phân tích **bytecode tĩnh**, nên không thể luôn phát hiện việc lấy `Unsafe` bằng reflection, method handles hoặc code được tạo động.
- `jdeps` không hứa liệt kê mọi **method invocation** đang xảy ra ở runtime.
- JAR đa phiên bản (`multi-release JAR`) có thể có code path riêng theo JDK; dùng `--multi-release <version>` khi thích hợp và chạy trên JDK thật.
- Nếu dependency không có trong phạm vi phân tích, output “không tìm thấy” **không chứng minh** tất cả paths đều sạch.

### 9.3. Runtime `debug` để xác định call site thật

Chạy workload đại diện trong staging:

```bash
java --sun-misc-unsafe-memory-access=debug \
     -jar app.jar
```

Một stack trace có thể theo sơ đồ:

```text
Ứng dụng: Service.process(...)
  -> Library: FastBuffer.read(...)
  -> Library: LegacyMemory.readInt(...)
  -> sun.misc.Unsafe.getInt(...)
```

Đây là **mô hình call stack minh họa**, không phải output verbatim. Nên gắn mỗi stack trace với:

1. **Dependency và version** chứa method gọi Unsafe.
2. Chức năng đang chạy, tác nhân kích hoạt và tần suất gọi.
3. Đã có bản thư viện sửa hoặc API thay thế chưa.
4. Test regression cần chạy sau khi thay thư viện.
5. Giới hạn tài nguyên trong môi trường debug (tránh lặp stack traces vô hạn).

Nếu tập log quá lớn, **không chuyển sang production debug toàn thời gian**. Giảm workload/giới hạn số request test, hoặc dùng cả công cụ phân tích tĩnh để giảm số call sites cần truy vết.

### 9.4. JFR `jdk.DeprecatedInvocation` hỗ trợ quan sát

Từ JDK 23, **Java Flight Recorder** có event **`jdk.DeprecatedInvocation`** liên quan lời gọi những phương thức terminally deprecated. Có thể bật recording trong môi trường thử:

```bash
java -XX:StartFlightRecording=filename=unsafe-review.jfr,dumponexit=true \
     --sun-misc-unsafe-memory-access=warn \
     -jar app.jar

jfr print --events jdk.DeprecatedInvocation unsafe-review.jfr
```

JFR event được hỗ trợ không đồng nghĩa **mọi recording configuration mặc định đều bật mọi event hoặc ghi đủ stack**. Nếu output không thấy event, kiểm tra settings, duration, sampling, workload và JDK build; không suy ra mọi thứ không có deprecated call. JFR, logs và static scan **bổ sung nhau**, không thay thế nhau.

**An toàn dữ liệu:** stack traces/recordings có thể chứa tên package, thông tin classloader, command line và metadata nhạy cảm. Giới hạn người xem, thời gian lưu, bộ lọc và quy trình xóa artifacts chẩn đoán.

## 10. Đọc đúng kết quả của `deny` trong test và CI

### 10.1. Vì sao phải chạy đúng workload?

Một ứng dụng có thể gọi Unsafe chỉ khi:

- Khởi tạo một network transport native/optimized path.
- Serialize một loại object nhất định.
- Tạo một data structure đặc biệt khi có tải cao.
- Đường code chạy trên CPU/OS/JDK version khác.
- Kích hoạt fallback hoặc fast path có điều kiện.
- Một class cụ thể được lazy-load trong module/plugin.

Nếu chỉ chạy `java --sun-misc-unsafe-memory-access=deny -version`, ta **chưa hề thực thi application**, không thể xác nhận code sạch. Cần **integration tests** bao phủ các chức năng thật và phụ thuộc quan trọng.

### 10.2. Ma trận kiểm thử

| Kịch bản | Kỳ vọng | Đọc kết quả |
| --- | --- | --- |
| Demo legacy, `allow` | Chạy, không có JEP 498 warning. | Không chứng minh an toàn/tương thích lâu dài. |
| Demo legacy, `warn` | Có tối đa **một** warning, vẫn cho code chạy. | Có ít nhất một memory-access call chưa migrate. |
| Demo legacy, `debug` | Warning và trace mỗi call bị đánh dấu. | Truy dấu call sites; có overhead/log volume. |
| Demo legacy, `deny` | `UnsupportedOperationException` nếu restricted code chạy. | Cần sửa code hoặc nâng dependency. |
| Demo `VarHandle`, `deny` | Chạy bình thường. | Code ví dụ không phụ thuộc Unsafe memory-access methods. |
| Demo `MemorySegment`, `deny` | Chạy bình thường. | Code off-heap này đã dùng API chuẩn; vẫn phải test bounds/lifetime. |
| Thư viện dùng reflection động, chỉ chạy test unit đơn giản | Có thể không cảnh báo/không throw. | Chưa đủ coverage, chạy integration/staging. |
| Thay third-party JAR rồi test `deny` | Chạy mọi đường quan trọng mà không UOE. | Tốt hơn, nhưng cần kiểm tra performance/semantic regression. |
| Hai library cùng dùng Unsafe, `warn` | Vẫn có thể chỉ thấy một warning. | Dùng `debug`/static scan để không bỏ sót library thứ hai. |
| Bật `--enable-native-access` nhưng dùng Unsafe `deny` | Vẫn bị UOE nếu gọi memory-access method. | Hai chính sách độc lập. |

### 10.3. Cách tự động hóa mà không che lỗi

Một pipeline phù hợp:

1. **Inventory:** chạy `jdeps --jdk-internals` trên mã ứng dụng và dependencies, ghi danh sách owner/version.
2. **Warnings check:** chạy test suite với `warn` và thu stderr trên JDK 24+; nhớ một warning không liệt kê hết.
3. **Call-site diagnosis:** dùng `debug` trên staging workload giới hạn, đối chiếu các call stacks.
4. **Remediation:** nâng thư viện, thay API, tách phần code legacy khó thay và kiểm thử tính đúng.
5. **Fail-fast:** chạy **`deny`** ở CI/staging; giữ test failure khi restricted operation vẫn còn.
6. **Regression:** test concurrency, native memory lifetime, memory leaks, serialization, platform portability và hiệu năng.
7. **Rollout:** canary/JDK upgrade dần; theo dõi `UnsupportedOperationException`, startup errors và các lỗi logic.
8. **Policy:** không xem `allow` là đích; có deadline để bỏ cờ tạm và owner chịu trách nhiệm.
9. **Recheck:** khi nâng JDK/vendor/dependencies, chạy lại inventory và integration tests thay vì dựa vào báo cáo cũ.

Lưu ý **không loại bỏ tất cả thư viện dùng native code** chỉ vì đang có Unsafe warning: có nhiều native/FFM applications hợp pháp. Mục tiêu là bỏ **memory-access methods của `sun.misc.Unsafe` không được hỗ trợ**, không phải cấm mọi truy cập bộ nhớ ngoài heap.

## 11. Tình huống trong dependency thực: warnings gián tiếp

Giả sử một service dùng một network/serialization library có optimized buffer implementation. Khi nâng JDK 23 → 24, ứng dụng bắt đầu thấy:

```text
WARNING: A terminally deprecated method in sun.misc.Unsafe has been called
WARNING: ... 
```

Đây là **mẫu thông điệp minh họa**, vì nội dung thực tế khác theo JDK/build. Quy trình xác định:

- **Không đổ lỗi ngay cho source của service.** Thư viện có thể gọi Unsafe trong code path mà ứng dụng không biết.
- Kiểm tra **version dependency**; một bản mới có thể đã chuyển sang `VarHandle`/FFM hoặc có fast path tương thích.
- Xem release notes/compatibility guides của nhà cung cấp library trên JDK 24–27.
- Chạy `jdeps` để thấy static dependency, `debug` để lấy stack trace thực, và `deny` để kiểm tra khi đã nâng.
- Nếu thư viện vẫn dựa vào Unsafe, đánh giá chi phí nâng bản, thay thư viện, hoặc tạm cấu hình `allow` **có lý do và thời hạn**.
- Không thêm `--add-opens=java.base/java.lang=ALL-UNNAMED`, `--enable-native-access=ALL-UNNAMED` hoặc `--enable-preview` như một “phương thuốc chung”: chúng **không tắt JEP 498**.

### 11.1. Tránh suy từ “hết warning” thành “hết rủi ro”

Hết warning có thể do:

1. Dependency đã được sửa — **kết quả mong muốn**.
2. Đã chọn `allow` — **cảnh báo bị ẩn**.
3. Workload không chạy vào code path cũ — **chưa đủ coverage**.
4. Một số runtime/library cung cấp fast path khác — **cần test trên target OS/JDK**.
5. Thao tác legacy chưa được thực thi sau khi JVM khởi động — **có thể xuất hiện ở production sau nhiều giờ**.

Để xác nhận mạnh hơn, hãy test `deny` trên các đường quan trọng và kiểm tra dependency graph. Tuy nhiên ngay cả `deny` pass cũng chỉ khẳng định **đường đã chạy** không gọi các phương thức bị chặn, không chứng minh không tồn tại một call site chưa thực thi.

## 12. Những ngộ nhận và lỗi thường gặp

| Nhận định sai / triệu chứng | Giải thích đúng và xử lý |
| --- | --- |
| “JDK 24 xóa `sun.misc.Unsafe`.” | **Không**. JDK 24 thêm cảnh báo runtime mặc định; phương thức bị deprecated for removal từ JDK 23. |
| “JDK 27 đã mặc định `deny`.” | **Sai**. Oracle JDK 27 `java` manpage vẫn ghi mặc định **`warn`**. |
| “`allow` khiến Unsafe thành supported API.” | **Sai**. Chỉ bỏ warning runtime; mã vẫn không được hỗ trợ và có nguy cơ bị loại bỏ. |
| “`warn` phát một cảnh báo cho mỗi module.” | **Sai** với JEP 498: tối đa **một warning/toàn JVM**. Cơ chế theo module là **`--illegal-native-access`**. |
| “`debug` chỉ ghi trace một lần.” | **Sai**. Warning + stack trace ở **mỗi lần memory-access method được gọi**. |
| “`debug` an toàn để bật lâu dài trên production.” | Không. Hot loop có thể sinh lượng log lớn và tăng CPU/latency. |
| “`deny` ném `IllegalCallerException`.” | **Sai**. JEP 498 ném **`UnsupportedOperationException`**. `IllegalCallerException` thuộc native-access restrictions. |
| “Lấy được instance `Unsafe` là đã phát warning.” | Không nhất thiết; cảnh báo runtime gắn với **method memory access thuộc phạm vi**. |
| “Chỉ import `sun.misc.Unsafe` là đủ test `deny`.” | Không. Phải **thực thi** đường code gọi restricted method. |
| “Compiler warning và runtime warning giống nhau.” | Khác: compiler cảnh báo API nội bộ/deprecated; JEP 498 cảnh báo theo **runtime mode**. |
| “Thêm `--enable-native-access=ALL-UNNAMED` sửa được `deny` Unsafe.” | **Không**; hai cơ chế riêng. |
| “`--add-opens` hoặc `--enable-preview` có thể tắt JEP 498.” | **Không**. |
| “Có `jdk.unsupported` trên classpath là chính thức được hỗ trợ.” | **Không**. Có module không đồng nghĩa memory-access methods được bảo đảm. |
| “`VarHandle` luôn tương đương mọi method Unsafe.” | Không; cần kiểm tra **memory ordering, atomicity, type, alignment**. |
| “`Arena.allocate` vẫn cần `--enable-native-access`.” | Phép cấp phát/đọc ghi managed memory như ví dụ FFM thường **không restricted**; downcalls và một số FFM methods khác có quyền riêng. |
| “Không có warning nghĩa là dependency đã sạch.” | Không nhất thiết: có thể dùng `allow` hoặc chưa chạy đến code path. |
| “`deny` pass là đủ, không cần test hiệu năng.” | Không; replacement có thể thay layout, overhead và semantics, cần regression/benchmark. |
| “Dùng `Unsafe` để bypass bounds checks sẽ luôn nhanh hơn API chuẩn.” | Không được bảo đảm; JVM hiện đại tối ưu `VarHandle` và FFM, lợi ích phụ thuộc workload/CPU/JIT. |

## 13. Bài tập thực hành và checklist nâng cấp

### 13.1. Bài tập

1. Biên dịch `UnsafeModeDemo.java` trên JDK 24, quan sát compiler warning. Giải thích tại sao warning compile xuất hiện **trước khi chạy**.
2. Chạy demo với **`allow`**, **`warn`**, **`debug`**, **`deny`**. Ghi kết quả, số cảnh báo, số stack traces và exception.
3. Trong demo, thêm 10 lần gọi `getInt`. Vì sao `warn` vẫn tối đa một warning, còn `debug` có thể sinh nhiều traces hơn?
4. Chạy `deny` và phân biệt `UnsupportedOperationException` từ Unsafe với `IllegalCallerException` từ JNI/FFM native-access restriction.
5. Thay demo bằng `VarHandleCounterDemo`, chạy với `deny`. Giải thích vì sao `compareAndSet` vẫn hợp lệ và có semantics nguyên tử.
6. Viết `AtomicInteger` tương đương, so sánh mức dễ đọc/khả năng bảo trì với VarHandle tự tạo.
7. Chạy `OffHeapSafeDemo`, thử đọc ngoài `MemorySegment.byteSize()` (chỉ trong test). Giải thích bounds protection của FFM.
8. Chạy `jdeps --jdk-internals --recursive app.jar` và dùng `debug` để tìm một dependency gọi Unsafe. Tại sao hai công cụ có thể báo các tập call sites khác nhau?
9. Kiểm tra JFR `jdk.DeprecatedInvocation`, nêu lý do thiếu event không tự chứng minh không có phương thức bị deprecated.
10. Lập bảng các trường hợp `allow` khiến “hết warning” nhưng `deny` vẫn thất bại.
11. Thiết kế một test matrix cho thư viện network/serialization trên JDK 24, JDK 25 LTS và JDK 27; gồm OS, CPU architecture, workload, concurrency và latency.
12. Viết kế hoạch chuyển đổi có owner/deadline rõ, biết khi nào có thể bỏ `allow`, khi nào phát hành bản library mới và khi nào bắt buộc kiểm tra `deny` trong CI.

### 13.2. Checklist trước khi phát hành

- [ ] Xác nhận JDK/runtime đúng phiên bản và cờ `--sun-misc-unsafe-memory-access` được truyền vào **JVM chạy ứng dụng**, không chỉ `javac`.
- [ ] Biết **JDK 24–27 mặc định `warn`**; không nhầm roadmap với trạng thái hiện hành.
- [ ] Dùng `debug` trên workload giới hạn để phát hiện call sites và thư viện gây lỗi.
- [ ] Chạy `jdeps --jdk-internals` trên application và third-party dependencies.
- [ ] Sửa mã sử dụng heap-object offsets bằng `VarHandle` hoặc field/atomic API thích hợp.
- [ ] Sửa mã cấp phát/truy cập off-heap bằng `Arena`/`MemorySegment`/`MemoryLayout`.
- [ ] Giữ đúng memory ordering, concurrency semantics, byte order, alignment, bounds và lifetime.
- [ ] Không dùng `--add-opens`, `--enable-native-access`, `--enable-preview` làm workaround cho JEP 498.
- [ ] Chạy `--sun-misc-unsafe-memory-access=deny` trong CI/staging trên các code paths quan trọng.
- [ ] Nếu production tạm dùng `allow`, phải có ghi chép **owner, lý do, deadline, bản thay thế** và giám sát.
- [ ] Test lại khi cập nhật JDK, dependency, OS, container image và Java agents.
- [ ] Đo logic correctness, throughput, allocation, CPU, GC và p95/p99 sau khi migrate.

## 14. Nguồn chính thức và kết luận

### 14.1. Tài liệu đối chiếu hiện hành

- [OpenJDK JEP 498 — Warn upon Use of Memory-Access Methods in `sun.misc.Unsafe`](https://openjdk.org/jeps/498): hành vi cảnh báo runtime từ JDK 24 và bốn chế độ `allow/warn/debug/deny`.
- [OpenJDK JEP 471 — Deprecate the Memory-Access Methods in `sun.misc.Unsafe` for Removal](https://openjdk.org/jeps/471): JDK 23 đánh dấu các memory-access methods deprecated for removal.
- [Oracle JDK 24 — `java` launcher, `--sun-misc-unsafe-memory-access`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): các mode và default `warn`.
- [Oracle JDK 27 — `java` launcher, `--sun-misc-unsafe-memory-access`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): xác nhận **JDK 27 vẫn `warn` mặc định**, `debug` báo từng lần, `deny` ném `UnsupportedOperationException`.
- [Oracle JDK 27 — Migration Guide: Plan for Removal of `sun.misc.Unsafe`](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): API nội bộ còn tồn tại nhưng được khuyến nghị di chuyển.
- [Oracle JDK 27 — Removed Tools and Components](https://docs.oracle.com/en/java/javase/27/migrate/removed-tools-components.html): trạng thái deprecated for removal, không nhầm với đã removed.
- [OpenJDK JEP 193 — Variable Handles](https://openjdk.org/jeps/193): giải pháp chuẩn cho fields/arrays, atomic operations và memory ordering.
- [Oracle JDK 27 — `VarHandle`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html): `get/set`, `getVolatile`, `compareAndSet` và access modes.
- [OpenJDK JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454): API FFM đã final từ JDK 22.
- [Oracle JDK 27 — `MemorySegment`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html), [`Arena`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html): bounds, lifetime, off-heap memory có kiểm soát.
- [Oracle JDK 27 — `jdeps`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): `--jdk-internals` để tìm class phụ thuộc JDK internal APIs.
- [Oracle JDK 27 — `jfr`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html), [Inside Java — Evolving Java's Integrity by Default](https://inside.java/2025/01/03/evolving-default-integrity/): sự kiện `jdk.DeprecatedInvocation` và bối cảnh chuẩn bị thay API unsupported.

### 14.2. Kết luận

**Ghi nhớ:** `--sun-misc-unsafe-memory-access` điều khiển **các memory-access methods không được hỗ trợ của `sun.misc.Unsafe`**: **`allow`** tiếp tục chạy im lặng, **`warn`** tiếp tục chạy và **cảnh báo tối đa một lần/toàn JVM**, **`debug`** tiếp tục chạy nhưng in **warning + stack trace ở mỗi lần gọi**, **`deny`** chặn và ném **`UnsupportedOperationException`**. Trên **JDK 24–27, `warn` vẫn là mặc định**. Đây là cơ chế **khác `--illegal-native-access`**: cơ chế native access cảnh báo theo module và dùng `IllegalCallerException` ở `deny`. Để chuẩn bị nâng cấp bền vững, hãy **dò call sites bằng `debug`/`jdeps`, chuyển heap access sang `VarHandle` và off-heap access sang `MemorySegment`/`Arena`**, rồi chạy **`deny` trong CI/staging**. `allow` chỉ là giải pháp chuyển tiếp có thời hạn, không phải cách duy trì `sun.misc.Unsafe` lâu dài.
