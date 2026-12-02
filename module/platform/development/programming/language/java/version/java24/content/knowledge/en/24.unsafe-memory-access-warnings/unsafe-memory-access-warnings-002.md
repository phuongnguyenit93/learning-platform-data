# Phân biệt API đã bị terminal deprecation với API bị loại bỏ

> **Chương: Cảnh báo `sun.misc.Unsafe` — Java 24.** **JEP 471** đánh dấu nhiều phương thức truy cập bộ nhớ của `sun.misc.Unsafe` là **deprecated for removal** trong **JDK 23**. Sang **JDK 24**, **JEP 498 — Warn upon Use of Memory-Access Methods in sun.misc.Unsafe** bổ sung **cảnh báo lúc thực thi** khi các phương thức thuộc diện này được gọi. **Cảnh báo không có nghĩa API đã bị xóa**: trong **JDK 27 (09/2026)**, tài liệu di trú Oracle vẫn liệt kê các phương thức memory-access ấy thuộc nhóm **deprecated for removal**, chưa phải toàn bộ `sun.misc.Unsafe` đã biến mất. Một phương thức **đã bị loại bỏ thật** thì không còn được hỗ trợ trong API/runtime phiên bản đó, dẫn tới lỗi biên dịch hoặc lỗi liên kết/thực thi với bytecode cũ. Bài tập trung nhận diện đúng trạng thái, thử nghiệm cảnh báo trên JDK 24+, di trú sang **`VarHandle`** cho bộ nhớ Java heap và **Foreign Function & Memory API** cho bộ nhớ ngoài heap. Không khuyên bắt đầu dự án mới bằng `sun.misc.Unsafe`, kể cả khi đặt flag để tắt cảnh báo.

## 1. Tại sao phải phân biệt deprecation với removal?

Một ứng dụng hoặc thư viện cũ có thể gọi phương thức trong `sun.misc.Unsafe` để:

- Đọc/ghi các field của object dựa trên **offset**.
- Thực hiện thao tác atomic/CAS trên các vùng nhớ.
- Cấp phát, đọc/ghi và giải phóng **off-heap memory** bằng địa chỉ thô.
- Tối ưu bộ đệm, serialization, concurrent data structures và một số thư viện network.

Những cách làm này từng được sử dụng trước khi Java có các API chuẩn mang ngữ nghĩa tốt hơn. Nhưng trực tiếp làm việc với địa chỉ/offset không có kiểm tra an toàn đầy đủ có thể gây **memory corruption, crash JVM, lỗi cạnh tranh dữ liệu, truy cập sau giải phóng** hoặc sai lệch do implementation thay đổi.

**JDK hiện đại cung cấp hai hướng thay thế chính thức:**

- **`java.lang.invoke.VarHandle`** — API chuẩn từ **JDK 9, JEP 193** để thao tác trên field, array elements và các vị trí có tọa độ/kiểu rõ ràng trong Java heap. Có memory access modes như plain, acquire, release, volatile, compare-and-set.
- **`java.lang.foreign.MemorySegment`, `Arena` và `ValueLayout`** — **Foreign Function & Memory (FFM) API**, đã **final trong JDK 22, JEP 454**, giúp quản lý và truy cập vùng nhớ ngoài heap trong phạm vi lifetime và quyền truy cập được kiểm tra.

Mục tiêu thay thế không chỉ là **làm im console log**, mà là **bỏ phụ thuộc vào những lời gọi không được Java SE cam kết duy trì**.

## 2. Bốn mức trạng thái cần phân biệt

| Trạng thái | Ví dụ | Khi compile | Khi chạy | Hành động phù hợp |
| --- | --- | --- | --- | --- |
| **API hiện hành, chuẩn** | `VarHandle`, `MemorySegment` | Được hỗ trợ với JDK phù hợp | Theo hợp đồng tài liệu Java SE | Ưu tiên dùng cho code mới |
| **Deprecated thông thường** — `@Deprecated(forRemoval=false)` | Một API Java cụ thể được đánh dấu deprecated nhưng chưa lên lịch removal | Thường có cảnh báo qua `-Xlint:deprecation` | Thường vẫn hoạt động | Lập kế hoạch thay thế theo tài liệu |
| **Terminal deprecation / deprecated for removal** — `@Deprecated(forRemoval=true)` | **Các phương thức memory-access của `sun.misc.Unsafe`** theo JEP 471 | Cảnh báo **`[removal]`** khi mã nguồn gọi trực tiếp | **Vẫn có thể tồn tại và hoạt động**; JDK 24+ bổ sung runtime warning riêng | Di trú sớm, thử `=deny` để tìm rủi ro |
| **Đã bị loại bỏ (removed)** | `sun.misc.Unsafe.defineClass` trong **JDK 11**; `Unsafe.defineAnonymousClass` trong **JDK 17** | Mã mới gọi phương thức đã xóa **không biên dịch** | Bytecode cũ có thể gặp **`NoSuchMethodError`** khi giải quyết lời gọi; tùy thay đổi cũng có thể là lỗi khác | Viết lại dùng API thay thế; không thể “tắt cảnh báo” để khôi phục |

**Terminal deprecation không phải một kiểu annotation mới**; đó là cách gọi một deprecation đã được đánh dấu **`forRemoval=true`**. Nó biểu đạt ý định loại bỏ trong tương lai, **không hứa chính xác bản JDK nào sẽ xóa**.

**Phân biệt phạm vi:** JEP 471/498 nói về **những phương thức truy cập bộ nhớ thuộc diện chỉ định trong `sun.misc.Unsafe`**, **không có nghĩa toàn bộ class `sun.misc.Unsafe` bị xóa từ Java 24**. Một số phương thức có trạng thái khác và phải tra đúng Javadoc theo version.

### Sơ đồ vòng đời API

```mermaid
flowchart LR
    A["API còn được hỗ trợ"] --> B["Deprecated"]
    B --> C["Deprecated for removal"]
    C --> D["Đã bị loại bỏ"]
    C --> E["JDK 24: runtime warning"]
    E --> F["warn / debug / allow / deny policy"]
    F --> C
    D --> G["Không thể phục hồi bằng flag cảnh báo"]
```

Đây là **mô hình trạng thái để hiểu**, không phải luật bắt buộc mọi API đều đi qua từng bước. Có API bị xóa sau nhiều release, có API còn ở trạng thái deprecated for removal khá lâu, và có feature bị **vô hiệu hóa vĩnh viễn trước khi xóa API**.

## 3. Dòng thời gian Java 23–27: JEP 471 và JEP 498

| JDK | Điều đã được xác nhận | Không nên suy diễn |
| --- | --- | --- |
| **JDK 23** | **JEP 471** đặt `@Deprecated(forRemoval=true)` trên các phương thức memory-access thuộc phạm vi | Chưa phải chúng bị xóa |
| **JDK 24** | **JEP 498** bổ sung cảnh báo **lúc gọi** những phương thức đó; mặc định `--sun-misc-unsafe-memory-access=warn` | Không phải mọi method `sun.misc.Unsafe` đều bị xóa; ứng dụng có cảnh báo chưa chắc crash ngay |
| **JDK 25 LTS** | JEP 498 tiếp tục; code cũ có thể in runtime warning | Không bảo đảm app sẽ tương thích với mọi JDK tương lai |
| **JDK 26** | Tài liệu di trú vẫn liệt kê memory-access methods là **deprecated for removal** | Không khẳng định mặc định `deny` nếu docs không nói |
| **JDK 27** | Migration Guide Oracle vẫn ghi **deprecated for removal**; `java` launcher vẫn tài liệu hóa `allow/warn/debug/deny`, mặc định `warn` | Không nói các method này “đã removed trong JDK 27” |

**Tính thời điểm:** ngày 29/11/2026, Java 27 là bản GA mới hơn, song Java 25 LTS thường phù hợp hơn với chính sách bảo trì dài hạn. Khi đưa code vào production, kiểm tra **bản JDK vendor + patch** thực tế, không chỉ dựa trên số major release.

### Ví dụ những method đã *thực sự* bị xóa

Hai trường hợp đã được release notes Oracle xác nhận:

- **`sun.misc.Unsafe.defineClass`**: đã bị **xóa trong JDK 11**. API chuẩn thay thế tùy nhu cầu là **`MethodHandles.Lookup.defineClass`** (có từ Java 9), với giới hạn lookup/package tương ứng.
- **`sun.misc.Unsafe.defineAnonymousClass`**: đã bị **xóa trong JDK 17**. Hướng thay thế là **`MethodHandles.Lookup.defineHiddenClass`** hoặc **`defineHiddenClassWithClassData`**.

Đây là **những ví dụ lịch sử để nhận biết “removed”**, không phải cách viết code được khuyến nghị hôm nay. Nếu sử dụng class file API để sinh/biến đổi bytecode, **Class-File API đã final từ Java 24 (JEP 484)**; nhưng **sinh bytecode** và **định nghĩa class vào JVM** là hai công đoạn khác nhau, không nhầm `ClassFile` với `Lookup.defineClass`.

### Một trạng thái thứ ba: bị vô hiệu hóa mà API vẫn còn

**JEP 486** trong **JDK 24** làm **Security Manager bị vô hiệu hóa vĩnh viễn**; một số API liên quan vẫn còn trong platform ở phiên bản đó nhưng **không còn cung cấp chức năng sandbox như trước**. Trường hợp này khác cả “deprecated for removal nhưng vẫn chạy” và “method đã xóa”. Không dùng Security Manager như cơ chế bảo vệ ứng dụng mới.

## 4. Vì sao cảnh báo khi biên dịch khác cảnh báo khi chạy?

Có **hai hệ thống hoàn toàn riêng**:

### A. Cảnh báo của `javac`

Nếu source trực tiếp gọi một phương thức đã có `@Deprecated(forRemoval=true)`:

```java
// Chỉ minh họa API LỖI THỜI, không phải mã khuyến nghị:
sun.misc.Unsafe unsafe = /* đối tượng Unsafe từ code legacy */;
Object holder = /* đối tượng của ứng dụng */;
long offset = /* offset của field int từ code legacy */;
int oldValue = unsafe.getInt(holder, offset);
```

Phần trên là **snippet khái niệm**, không biên dịch độc lập (placeholder chỉ diễn tả đầu vào). Khi có source dùng thực tế, kiểm tra:

```sh
javac -Xlint:removal LegacyFile.java
```

`javac` có thể đưa cảnh báo **`[removal]`**, chỉ rõ method đã deprecated for removal. `-Xlint:removal` được **bật mặc định** trên `javac` JDK 24; chỉ định tường minh giúp pipeline rõ ý nghĩa. Có thể dùng `-Werror` khi muốn biến các compiler warnings thành lỗi build, nhưng nên chọn phạm vi phù hợp, tránh làm khó việc nâng cấp dependencies mà đội chưa kiểm soát.

```text
warning: [removal] getInt(Object,long) in Unsafe
has been deprecated and marked for removal
```

Thông báo chỉ minh họa; nội dung và vị trí cụ thể phụ thuộc method/source/JDK.

### B. Cảnh báo runtime của JEP 498

**Bytecode của thư viện cũ có thể đã biên dịch từ trước**, không tạo ra warning của `javac` khi bạn chỉ biên dịch project mới. JEP 498 vì vậy phát cảnh báo **ngay lúc một memory-access method được thực thi** trong JVM:

```text
WARNING: A terminally deprecated method in sun.misc.Unsafe has been called
WARNING: sun.misc.Unsafe::... has been called by ...
WARNING: ... will be removed in a future release
```

Đây là mẫu thông báo rút gọn, không phải exact output cố định cho mọi bản JDK.

**Không đủ nếu chỉ import hoặc nạp class chứa `Unsafe`:** cơ chế runtime cảnh báo khi **gọi một phương thức memory-access thuộc diện bị hạn chế**, không đơn giản khi class được load. Ngược lại, có thư viện third-party khiến ứng dụng xuất hiện warning dù source của ứng dụng không import `Unsafe`.

| Câu hỏi | `javac` removal warning | JEP 498 runtime warning |
| --- | --- | --- |
| Khi nào xuất hiện? | Khi biên dịch source sử dụng API | Khi **thực thi lời gọi** thuộc phạm vi |
| Thấy dependency đã compile sẵn? | Không nhất thiết | **Có thể**, nếu code path được chạy |
| Cấu hình | `-Xlint:removal`, `-Werror` | `--sun-misc-unsafe-memory-access=...` |
| Có chứng minh API đã xóa? | **Không** | **Không** |
| Dùng để làm gì? | Tìm và sửa source còn lỗi thời | Tìm runtime code path và thư viện phụ thuộc |
| Có thể bỏ qua warning để giữ lâu dài? | Không nên | Không nên |

**Không dùng `@SuppressWarnings("removal")` để xem như đã di trú**: annotation này chỉ tác động đến compiler warnings, không sửa runtime call hay bảo đảm tương thích tương lai.

## 5. Các phương thức thuộc diện cảnh báo cần tìm

Không giới hạn ở đúng một method. Những nhóm sau đại diện cho hành vi legacy cần thay thế:

| Nhóm thao tác memory-access của `sun.misc.Unsafe` | Ví dụ điển hình | Thay thế chuẩn nên xem xét |
| --- | --- | --- |
| Đọc/ghi field hoặc array phần tử | `getInt(Object,long)`, `putObject(Object,long,Object)` | **`VarHandle`** cho field và array |
| Dựa vào offset/base của field | `objectFieldOffset(Field)`, `staticFieldBase(Field)` | **`MethodHandles.Lookup.findVarHandle` / `findStaticVarHandle`** |
| CAS/atomic trên object | `compareAndSwapInt`, `getAndAddInt` | **`VarHandle.compareAndSet`, `getAndAdd`** với đúng memory mode |
| Đọc/ghi vùng native memory bằng địa chỉ | `getLong(long)`, `putLong(long,long)` | **`MemorySegment.get/set`** với `ValueLayout.JAVA_LONG` |
| Tự cấp phát/giải phóng native memory | `allocateMemory(long)`, `freeMemory(long)` | **`Arena.allocate`** và **`Arena.close`** theo scope |
| Sao chép/đặt byte native | `copyMemory`, `setMemory` | **`MemorySegment.copy` / `fill`** với kiểm tra bounds/lifetime |

**Không làm phép chuyển 1:1 một cách máy móc:** các cách đọc volatile, acquire, release, atomic và thứ tự bộ nhớ trong lời gọi `Unsafe` cũ cần được **bảo toàn chính xác về semantics**. `VarHandle.get`, `getAcquire` và `getVolatile` có mức memory ordering khác nhau. Cũng không thay thao tác off-heap bằng VarHandle trên object nếu cấu trúc dữ liệu vốn là vùng native memory.

## 6. Bốn chế độ cảnh báo của JEP 498 trong JDK 24–27

Lệnh khởi động Java có option:

```sh
--sun-misc-unsafe-memory-access=allow|warn|debug|deny
```

Đây là **một JVM launcher option**, không phải annotation, system property `-D` hay lựa chọn của `javac`.

| Chế độ | Có cho phép memory-access method legacy chạy? | Thông báo | Mục tiêu sử dụng |
| --- | --- | --- | --- |
| **`warn`** — **mặc định từ JDK 24 đến JDK 27** | **Có** | Một cảnh báo khi **lần đầu** một phương thức memory-access thuộc diện này được gọi trong JVM; **tối đa một warning** theo chính sách | Nhận diện dự án còn phụ thuộc |
| **`debug`** | **Có** | Cảnh báo **và stack trace** ở mỗi lần sử dụng, theo chính sách | Truy tìm caller trong test/staging |
| **`allow`** | **Có** | Không in cảnh báo runtime này | Chuyển tiếp tạm thời khi cần giảm log, **không phải sửa code** |
| **`deny`** | **Không** | Mỗi lời gọi bị chặn bằng **`UnsupportedOperationException`** | **Compatibility test** trước khi các API bị hạn chế/xóa trong tương lai |

**Phân biệt:** `allow` và `warn` **không phục hồi một phương thức đã bị xóa**. Với `deny`, đó là chính sách **cấm sử dụng method vẫn đang tồn tại**, không có nghĩa đã xảy ra removal ở mức bytecode/API.

Các ví dụ CLI trên ứng dụng thực:

```sh
# Quan sát mặc định, tối đa một warning.
java -jar application.jar

# Xem call stack; chạy trong test/staging vì có thể in rất nhiều log.
java --sun-misc-unsafe-memory-access=debug -jar application.jar

# Mô phỏng tình huống các memory-access method legacy không còn dùng được.
java --sun-misc-unsafe-memory-access=deny -jar application.jar

# Chỉ là biện pháp chuyển tiếp, KHÔNG phải migration.
java --sun-misc-unsafe-memory-access=allow -jar application.jar
```

**Không chạy `deny` trực tiếp trên production trước khi kiểm thử**: với thư viện còn dựa trên `Unsafe`, những luồng nghiệp vụ hoặc startup paths có thể ném exception và gây lỗi toàn dịch vụ.

### Ví dụ nào có thể in stack trace?

Nếu chạy `=debug`, stack trace chỉ ra **phương thức hoặc lớp của thư viện đang kích hoạt `Unsafe`**. Dùng thông tin đó để xác định **group ID/artifact ID/version** của dependency và tìm bản cập nhật đã chuyển sang API chuẩn. Không sao chép một stack trace ra tài liệu công khai nếu nó chứa thông tin nội bộ, đường dẫn file, tokens hoặc bí mật.

### `--illegal-native-access` là lựa chọn khác

Trong Java 24 còn có **JEP 472 — Prepare to Restrict the Use of JNI**. Các lựa chọn như `--illegal-native-access=deny` và `--enable-native-access=...` quản lý **restricted native access** theo một cơ chế khác. **Chúng không thay thế** `--sun-misc-unsafe-memory-access=deny`.

| Flag/cơ chế | Kiểm soát điều gì? |
| --- | --- |
| `--sun-misc-unsafe-memory-access=deny` | **Memory-access methods thuộc diện của `sun.misc.Unsafe`** |
| `--illegal-native-access=deny` | Lời gọi JNI/restricted FFM native access theo JEP 472 và chính sách JDK đích |
| `--enable-native-access=ALL-UNNAMED` | Cho phép restricted native access cho classpath code khi protocol yêu cầu |
| `--add-opens ...` | Mở package cho **deep reflection** theo JPMS, không tự hợp pháp hóa API đã xóa |
| `--enable-preview` | Bật preview features của **release**, không liên quan JEP 498 |

**Dùng FFM để cấp phát/đọc/ghi một `MemorySegment` bằng `Arena` không đồng nghĩa phải bật restricted native access**. Khi **downcall native functions** hoặc sử dụng các phương thức FFM restricted khác thì mới phải kiểm tra các tùy chọn native access theo JDK mục tiêu.

## 7. Ví dụ chẩn đoán JEP 498: chỉ dành cho mã legacy trong test

Để tái hiện sự khác nhau giữa **có API nhưng cảnh báo** và **bị chặn bởi runtime policy**, có thể tạo một tệp test **chủ động dùng API không được hỗ trợ**.

> **Cảnh báo:** ví dụ này chỉ dành cho **môi trường kiểm thử cách phát hiện API cũ**. Nó truy cập đối tượng nội bộ qua reflection và sử dụng vùng nhớ native thô; **không dùng làm mẫu code ứng dụng**, không copy vào production và không mở rộng cho dữ liệu nhạy cảm. Các lựa chọn thay thế an toàn nằm ở mục 8–9.

Tệp **`UnsafeDiagnostic24.java`**:

```java
import java.lang.reflect.Field;
import sun.misc.Unsafe;

public final class UnsafeDiagnostic24 {
    public static void main(String[] args) throws ReflectiveOperationException {
        // Chỉ để mô phỏng dependency legacy. Không dùng cách này ở code mới.
        Field field = Unsafe.class.getDeclaredField("theUnsafe");
        field.setAccessible(true);
        Unsafe unsafe = (Unsafe) field.get(null);

        // Các lời gọi memory-access dưới đây đã deprecated for removal.
        // Mặc định JDK 24+: warning runtime ở lần gọi đầu tiên.
        long address = unsafe.allocateMemory(Long.BYTES);
        try {
            unsafe.putLong(address, 123456789L);
            System.out.println("value=" + unsafe.getLong(address));
        } finally {
            unsafe.freeMemory(address);
        }
    }
}
```

**Biên dịch/chạy trên JDK 24** (không dùng `--release` với mã `sun.misc.Unsafe` không được hỗ trợ):

```sh
java --version
javac --version

javac -Xlint:removal UnsafeDiagnostic24.java

# Mặc định warn: in cảnh báo và value=123456789.
java UnsafeDiagnostic24

# debug: in cảnh báo và stack trace giúp xác định nguồn.
java --sun-misc-unsafe-memory-access=debug UnsafeDiagnostic24

# deny: ném UnsupportedOperationException khi gọi allocateMemory.
java --sun-misc-unsafe-memory-access=deny UnsafeDiagnostic24

# allow: chạy mà không in cảnh báo JEP 498.
java --sun-misc-unsafe-memory-access=allow UnsafeDiagnostic24
```

Các dòng warning của compiler có thể bao gồm **“internal proprietary API”** cho việc tham chiếu `sun.misc.Unsafe` và **`[removal]`** cho các method đã đánh dấu. Chúng **không giống** thông báo runtime của JEP 498. Code có thể được compiler chấp nhận hôm nay nhưng vẫn bị `deny` chặn khi chạy.

**Lưu ý an toàn:** `Unsafe.allocateMemory` trả một địa chỉ cần được quản lý thủ công, và lỗi pointer/bounds/use-after-free có thể làm JVM crash. Đây là **lý do** thay bằng `Arena/MemorySegment`, không phải tính năng nên tận dụng trong ứng dụng mới.

## 8. Thay thao tác on-heap bằng `VarHandle` — ví dụ chạy được

Một mục tiêu thường gặp của `Unsafe` là **đọc/ghi field**, làm CAS hoặc atomic increments. `VarHandle` là API chuẩn có kiểu và memory semantics rõ ràng.

Tạo tệp **`VarHandleMigrationDemo.java`**:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class VarHandleMigrationDemo {

    private static final class Counter {
        volatile int value;
    }

    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup()
                    .findVarHandle(Counter.class, "value", int.class);
        } catch (ReflectiveOperationException error) {
            throw new ExceptionInInitializerError(error);
        }
    }

    public static void main(String[] args) {
        Counter counter = new Counter();

        VALUE.setVolatile(counter, 10);
        int before = (int) VALUE.getAndAdd(counter, 5);
        boolean updated = VALUE.compareAndSet(counter, 15, 42);
        int after = (int) VALUE.getVolatile(counter);

        System.out.println("before=" + before);
        System.out.println("cas=" + updated);
        System.out.println("after=" + after);

        // Với array, không cần tính base offset và element scale.
        int[] items = {1, 2, 3};
        VarHandle element = MethodHandles.arrayElementVarHandle(int[].class);
        element.set(items, 1, 99);
        System.out.println("items[1]=" + (int) element.get(items, 1));
    }
}
```

Biên dịch trên JDK 24 (hoặc JDK mới hơn với target release tương ứng):

```sh
javac --release 24 VarHandleMigrationDemo.java
java --sun-misc-unsafe-memory-access=deny VarHandleMigrationDemo
```

Output:

```text
before=10
cas=true
after=42
items[1]=99
```

**Điểm cần hiểu:**

- `findVarHandle(Counter.class, "value", int.class)` tạo handle truy cập **field cụ thể, kiểu `int`**, không dùng số offset tùy ý.
- `getAndAdd` thực hiện cập nhật nguyên tử và trả giá trị trước đó.
- `compareAndSet` chỉ thành công nếu giá trị quan sát được bằng expected, với memory semantics đã định nghĩa.
- `arrayElementVarHandle(int[].class)` làm việc với **array index được kiểm tra**, không cần base offset hay scale.
- Flag `=deny` không ảnh hưởng code này vì nó **không gọi `sun.misc.Unsafe`**.

### Không đánh đồng các access modes

| Nhu cầu | `VarHandle` tương ứng | Chú ý |
| --- | --- | --- |
| Plain access | `get` / `set` | Không bảo đảm ordering liên thread như volatile |
| Acquire load | `getAcquire` | Ràng buộc ordering theo acquire semantics |
| Release store | `setRelease` | Ràng buộc ordering theo release semantics |
| Volatile access | `getVolatile` / `setVolatile` | Theo quy tắc volatile của Java Memory Model |
| Compare-and-set | `compareAndSet` | Atomic conditional update |
| Atomic addition | `getAndAdd` | Phù hợp atomic counter |
| Atomic swap | `getAndSet` | Trả về giá trị cũ |

Khi di trú từ `Unsafe.getIntVolatile`, không thay máy móc bằng `VarHandle.get` rồi coi là tương đương. **Chọn mode dựa trên yêu cầu visibility, ordering và atomicity của thuật toán gốc**, kèm concurrency tests nếu code vốn lock-free.

### Không vượt quy tắc truy cập field

`MethodHandles.lookup()` tôn trọng quyền truy cập field. Khi tạo VarHandle cho class khác, có thể cần một lookup hợp lệ theo thiết kế API/package/module. **Không xem `--add-opens` như một cách lách quyền truy cập tùy tiện**; nên cung cấp API của class hoặc tổ chức code để lấy handle đúng quyền truy cập.

## 9. Thay thao tác off-heap bằng `Arena` và `MemorySegment`

Trong Foreign Function & Memory API (FFM), vùng nhớ được mô tả bằng **`MemorySegment`** có kích thước, lifetime và ranh giới quyền truy cập. **`Arena`** quản lý cách cấp phát và đóng bộ nhớ cho một lifetime.

Tạo tệp **`ForeignMemoryMigrationDemo.java`**:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class ForeignMemoryMigrationDemo {
    public static void main(String[] args) {
        MemorySegment segment;

        try (Arena arena = Arena.ofConfined()) {
            segment = arena.allocate(ValueLayout.JAVA_LONG);

            segment.set(ValueLayout.JAVA_LONG, 0, 123456789L);
            long value = segment.get(ValueLayout.JAVA_LONG, 0);
            System.out.println("value=" + value);

            try {
                // Vượt giới hạn: segment dài đúng 8 byte.
                segment.get(ValueLayout.JAVA_LONG, segment.byteSize());
                throw new AssertionError("Phải chặn truy cập ngoài bounds");
            } catch (IndexOutOfBoundsException expected) {
                System.out.println("bounds-check=true");
            }
        } // Arena được đóng: bộ nhớ native có lifecycle xác định.

        try {
            segment.get(ValueLayout.JAVA_LONG, 0);
            throw new AssertionError("Phải chặn access sau close");
        } catch (IllegalStateException expected) {
            System.out.println("lifetime-check=true");
        }
    }
}
```

Biên dịch/chạy trên **JDK 24**:

```sh
javac --release 24 ForeignMemoryMigrationDemo.java
java --sun-misc-unsafe-memory-access=deny ForeignMemoryMigrationDemo
```

Kết quả:

```text
value=123456789
bounds-check=true
lifetime-check=true
```

### Những bảo đảm được cải thiện

| Tiêu chí | `Unsafe.allocateMemory/getLong/freeMemory` | `Arena/MemorySegment` |
| --- | --- | --- |
| Cấp phát | Trả về địa chỉ `long` | Trả về segment có kích thước và lifetime |
| Kiểm tra vùng truy cập | Lập trình viên phải tự bảo đảm | Kiểm tra bounds trên segment |
| Truy cập sau giải phóng | Có thể dẫn tới hành vi nguy hiểm/crash | Truy cập qua segment đã đóng bị chặn |
| Cách giải phóng | Phải gọi `freeMemory` đúng và đúng một lần | `try-with-resources` đóng `Arena` |
| Kiểu dữ liệu | Dựa vào lời gọi `getInt/getLong/...` theo địa chỉ | Dùng `ValueLayout` mô tả kiểu/alignment/byte order |
| Thread ownership | Truy cập địa chỉ không tự quản lý life cycle | `Arena.ofConfined()` giới hạn thread truy cập |
| Trạng thái API | Terminal deprecation, unsupported | **FFM API final từ Java 22** |

**Giới hạn:** FFM không biến mọi tương tác native thành “không có rủi ro”. Khi sử dụng native downcall/upcall, memory segments từ thư viện native, concurrency, pointer tự quản hoặc các restricted operations, vẫn cần bảo đảm đúng lifetime, alignment, ownership, library ABI và lựa chọn `--enable-native-access` hợp lệ. Đây là chủ đề riêng so với JEP 498.

## 10. Chẩn đoán dependency: `jdeps`, compiler và runtime test

Thông thường warning xuất hiện ở một **dependency hoặc framework**, chứ không nằm trực tiếp trong source của ứng dụng. Cần tìm **thư viện chịu trách nhiệm** trước khi quyết định sửa, nâng version hoặc thay thư viện.

### Bước 1 — Ghi nhận JDK thực tế

```sh
java --version
javac --version
java --help
```

Khi debug trên JDK 24–27, lấy **cùng vendor/build/patch** với production. Trong container, cần biết lệnh JVM thật sự được gọi, bao gồm `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS` và các launcher flags.

### Bước 2 — Phân tích tham chiếu nội bộ bằng `jdeps`

```sh
# Phân tích class-file references tới các JDK internal APIs.
jdeps --jdk-internals --recursive app.jar

# Với thư viện nghi ngờ:
jdeps --jdk-internals --recursive path/to/library.jar
```

`jdeps --jdk-internals` giúp tìm tham chiếu **tĩnh** tới internal APIs (ví dụ `sun.misc.Unsafe`) từ class files. Đây là tín hiệu tốt để liên hệ với **artifact / dependency owner**.

**Giới hạn quan trọng:**

- `jdeps` có thể thấy **class reference**, nhưng **không chứng minh method nào thực sự được gọi** hay code path chạy tới đâu.
- Dynamic classloading, reflection, MethodHandles và native code có thể che giấu tham chiếu khỏi phân tích tĩnh.
- Các thư viện có **multi-release JAR** cần chạy phép phân tích phù hợp với **JDK target**; kiểm tra lựa chọn `jdeps --multi-release <version>` khi cần.
- Nếu đã có **shaded JAR**, tên package/class bị đóng gói lại có thể làm khó xác định dependency gốc; xem metadata/provenance build.

### Bước 3 — Chạy thật với `debug`

```sh
java --sun-misc-unsafe-memory-access=debug \
     -jar app.jar
```

Chạy trên tập test/staging đại diện cho **startup, request traffic, serialization, network buffers, cache, shutdown** và các nhánh có điều kiện. Stack trace giúp định vị **đường gọi method**, kể cả dependency đã được compile từ nhiều năm trước.

**Không cần ghi lại mọi log mãi mãi:** `debug` có thể in stack trace **mỗi lần** gọi method và gây overhead/ồn log lớn. Hãy bật trong test có giới hạn thời gian/dung lượng, lưu bằng chứng phù hợp rồi tắt.

### Bước 4 — Kiểm tra khả năng hoạt động khi bị cấm

```sh
java --sun-misc-unsafe-memory-access=deny \
     -jar app.jar
```

Nếu ứng dụng khởi động và các đường nghiệp vụ quan trọng hoạt động, đây là **bằng chứng có giá trị** rằng những code paths đã chạy **không còn yêu cầu các memory-access methods bị chặn**. Nó **không chứng minh** mọi nhánh chưa được test đã tương thích.

Nếu xuất hiện `UnsupportedOperationException`, cần phân biệt:

- Phương thức legacy thuộc phạm vi của chính sách `sun.misc.Unsafe`.
- `UnsupportedOperationException` do code/thư viện khác chủ động ném vì một tính năng chưa hỗ trợ.
- Lỗi ngoài phạm vi JEP 498, chẳng hạn `IllegalCallerException` từ restricted native access hoặc lỗi JPMS.

Để quy kết chính xác, đọc stack trace cùng JVM command line.

### Bước 5 — Quy trách nhiệm và cập nhật thư viện

Ưu tiên thứ tự:

1. **Nâng dependency** lên bản **còn được maintain** đã loại bỏ các memory-access methods legacy.
2. Nếu là source tự sở hữu: **chuyển code** sang `VarHandle` hoặc FFM.
3. Nếu thư viện đã ngừng duy trì và không có bản sửa: xem **thay thế** bằng dependency tương đương đang được hỗ trợ.
4. Trong ngắn hạn khi chưa có bản sửa: có thể giữ `warn`, theo dõi issue và giới hạn thời gian sử dụng workaround; **không coi `allow` là biện pháp bảo mật hoặc sửa lỗi**.
5. Lập danh sách **đường gọi quan trọng chưa được kiểm thử** và bổ sung regression tests.

### Trường hợp thực tế: Netty

Tài liệu của **Netty** ghi nhận một số phiên bản 4.1 tiếp tục dùng `sun.misc.Unsafe` cho off-heap operations và có thể gây warning JDK 24. Netty từng thay đổi rồi điều chỉnh lại một số defaults ở các phiên bản 4.1.x. Vì vậy, **không nên đưa kết luận kiểu “mọi Netty phiên bản mới đều sạch Unsafe”** mà chưa kiểm tra đúng artifact, phiên bản và đường chạy; theo dõi release notes của thư viện đang dùng là quan trọng.

## 11. Phân biệt lỗi do deprecation, cấm sử dụng và removal

| Hiện tượng | Vì sao xảy ra? | Cách phân biệt/khắc phục |
| --- | --- | --- |
| `javac` báo `warning: [removal]` | Source gọi một API **vẫn tồn tại** nhưng có `forRemoval=true` | Đọc warning, chuyển sang API chuẩn |
| `java` in `WARNING: A terminally deprecated method...` | JEP 498 thấy lời gọi `sun.misc.Unsafe` memory-access thuộc diện | Chạy `=debug`, sửa dependency/code |
| `UnsupportedOperationException` khi đặt `=deny` | Runtime **cấm lời gọi** vào method vẫn có trong API | Sửa legacy path, không dùng `allow` để che nợ kỹ thuật dài hạn |
| `error: cannot find symbol` ở một method | Method không còn trong API của JDK đang biên dịch, hoặc thiếu dependency/module/đúng class | Kiểm tra release notes và chữ ký method hiện tại; không đoán chỉ từ tên lỗi |
| `NoSuchMethodError` khi chạy bytecode cũ | JVM không tìm thấy đúng **method name + descriptor** ở runtime | Recompile/update thư viện hoặc API bị xóa; không có flag warning nào khôi phục method |
| `NoClassDefFoundError` hoặc `ClassNotFoundException` | Runtime không tìm thấy class, classloading lỗi hoặc module thiếu | Kiểm tra classpath/module path/feature removal, không tự coi là JEP 498 |
| `IllegalAccessError` hoặc `InaccessibleObjectException` | Quy tắc truy cập class/package/reflection không cho phép | Xem JPMS/capabilities, điều chỉnh access theo API được hỗ trợ |
| `IllegalCallerException` khi restricted native access | Chính sách riêng của JNI/FFM bị vi phạm | Xem `--enable-native-access`/`--illegal-native-access`, không sửa bằng `--sun-misc-unsafe-memory-access` |

**Kết luận kỹ thuật:** compiler removal warning, JEP 498 runtime warning và `NoSuchMethodError` **không thể thay thế cho nhau**; chúng chỉ ba lớp vấn đề: **hợp đồng API**, **chính sách sử dụng runtime** và **khả năng resolve symbol đã mất**.

## 12. Những hiểu lầm phổ biến

| Nhận định | Thực tế trong Java 24–27 |
| --- | --- |
| “Terminal deprecation nghĩa là API đã bị xóa.” | **Sai**: `forRemoval=true` là **ý định loại bỏ**, không phải removal đã xảy ra |
| “Toàn bộ `sun.misc.Unsafe` đã bị loại bỏ trong Java 24.” | **Sai**: JEP 498 cảnh báo **nhóm memory-access methods**, class vẫn có trong `jdk.unsupported` |
| “JEP 498 tự xóa các method.” | **Sai**: JEP 498 chỉ thêm **runtime warning + các mode kiểm soát** |
| “Đến Java 27 thì tất cả memory-access methods của `Unsafe` đều removed.” | **Sai theo tài liệu Oracle Java 27**: vẫn liệt kê deprecated for removal |
| “Biên dịch sạch là chắc chắn runtime không gọi Unsafe.” | **Sai**: dependency compiled sẵn có thể gọi nó |
| “Đặt `--sun-misc-unsafe-memory-access=allow` là đã sửa lỗi.” | **Sai**: chỉ ẩn cảnh báo và tiếp tục lời gọi unsupported |
| “`debug` chỉ in một stack trace rồi dừng.” | **Sai**: theo hợp đồng mode, báo/trace **mỗi lần** sử dụng |
| “`deny` là một tính năng bảo mật thay cho sandbox.” | **Sai**: đây là **chế độ kiểm tra khả năng tương thích**, không phải toàn bộ cơ chế bảo vệ |
| “`--add-opens` phục hồi một method đã xóa.” | **Sai**: không thể tạo lại symbol đã removed |
| “Chuyển từ `getIntVolatile` sang `VarHandle.get` là giữ nguyên concurrency semantics.” | **Sai**: dùng `getVolatile`/mode phù hợp |
| “FFM `MemorySegment` giống địa chỉ `long`, có thể bỏ scope.” | **Sai**: bounds, ownership và lifetime là trọng tâm API |
| “`@SuppressWarnings("removal")` làm JEP 498 ngừng cảnh báo.” | **Sai**: annotation chỉ ảnh hưởng compile-time warning |
| “`--illegal-native-access=deny` là flag tương đương `Unsafe=deny`.” | **Sai**: áp dụng cho loại restricted operations khác |
| “Không gặp warning ở startup nghĩa ứng dụng không dùng Unsafe.” | **Sai**: nhánh chưa chạy có thể dùng khi traffic/GC/serializing |
| “Thư viện lớn lúc nào cũng phải dùng Unsafe để có hiệu năng.” | **Không có bằng chứng mặc định**: VarHandle/FFM là API chuẩn, JIT tốt và phải benchmark trên workload đích |

## 13. Quy trình di trú thích hợp với JDK mới

```mermaid
flowchart TD
    A["Chọn JDK được bảo trì, ví dụ 25 LTS"] --> B["jdeps --jdk-internals và scan dependency"]
    B --> C["Chạy integration tests với Unsafe=debug"]
    C --> D{"Có call path Unsafe memory-access?"}
    D -->|Không| E["Chạy lại với Unsafe=deny"]
    D -->|Có| F["Phân loại on-heap / off-heap"]
    F --> G["On-heap: VarHandle"]
    F --> H["Off-heap: Arena / MemorySegment"]
    G --> I["Kiểm thử semantics + performance"]
    H --> I
    I --> E
    E --> J{"Các tests và SLO đạt?"}
    J -->|Có| K["Bỏ workaround, theo dõi regression"]
    J -->|Không| C
```

### Lộ trình thực tế

**Giai đoạn 1 — Inventory.** Xác định các module/JAR đang dùng `Unsafe`; ghi rõ owner/version và loại thao tác: field offset, CAS, array base offset hay native memory.

**Giai đoạn 2 — Behavior contract.** Lập đặc tả đầu vào/đầu ra, concurrency semantics, endianness, alignment, lifecycle và error handling của đoạn code legacy. Không đổi implementation khi chưa hiểu lý do tồn tại ban đầu.

**Giai đoạn 3 — Migration.** Chọn:

- **`VarHandle`** khi yêu cầu là đọc/ghi field/array hoặc atomic updates trên heap.
- **`MemorySegment/Arena`** khi yêu cầu là cấp phát và thao tác vùng nhớ ngoài heap.
- **`MethodHandles.Lookup.defineClass/defineHiddenClass`** nếu liên quan tới trường hợp **định nghĩa class bằng các method `Unsafe` đã xóa**, vốn là **nhóm API khác** với memory-access methods.
- API collection/concurrency thông thường nếu trước đây dùng Unsafe chỉ để tự tái tạo chức năng mà Java chuẩn đã hỗ trợ.

**Giai đoạn 4 — Verification.** Dùng `=deny` trong **CI/integration tests**, kiểm thử nhiều đường code, kiểm tra khả năng hồi phục sau exception, memory safety, throughput, p99 và allocation behavior.

**Giai đoạn 5 — Rollout.** Cập nhật dependency graph, canary và logs; giữ khả năng rollback **phiên bản thư viện** nếu cần, nhưng **không dùng `allow` như giải pháp lâu dài**. Với code quản lý off-heap, phải test cả slow/error paths vì rò rỉ memory có thể không lộ ở kiểm thử thành công.

## 14. Ma trận kiểm thử đề xuất

| Ca | Cách tạo tình huống | Kỳ vọng |
| --- | --- | --- |
| Source direct Unsafe | Compile với `javac -Xlint:removal` | Nhìn thấy removal warning cho methods liên quan |
| Runtime mặc định | JDK 24/25/27 chạy legacy code có invocation | Warning được phát theo mặc định **`warn`** |
| Runtime debug | Bật `=debug` rồi chạy code path | Có stack trace giúp chỉ caller |
| Runtime allow | Bật `=allow` trong test | Code legacy vẫn chạy, **không khẳng định đã di trú** |
| Runtime deny | Bật `=deny`, gọi method thuộc phạm vi | **`UnsupportedOperationException`** |
| API removed | Compile code gọi `Unsafe.defineClass` với JDK 24 | Method đã xóa, không thể gọi như API hiện có |
| Dependency already compiled | Chạy integration tests với JAR cũ | Detect runtime warning dù source app không có `Unsafe` |
| VarHandle basic | `getAndAdd`, `compareAndSet`, array access | Kết quả đúng; chạy được với `=deny` |
| VarHandle concurrent | Nhiều threads cùng tăng counter, memory mode phù hợp | Không mất cập nhật, không có race ngoài ý muốn |
| VarHandle semantics | So `getVolatile/setVolatile` và các modes gốc | Giữ đúng ordering/visibility được yêu cầu |
| MemorySegment bounds | Đọc ngoài `byteSize()` | Báo lỗi bounds, không vượt vùng nhớ |
| MemorySegment lifetime | Sử dụng segment sau khi đóng arena | Bị chặn bằng exception |
| MemorySegment thread confinement | Truy cập arena confined từ thread khác | Bị chặn theo ownership contract |
| Off-heap stress | Nhiều allocations và cleanup, cả đường lỗi | Không memory leak/native crash |
| Full service scenario | Startup, HTTP, serialization, queue, shutdown | Không còn unsupported call trong các code paths được phủ |
| Upgrade JDK vendor/patch | Test trên bản release đích, so performance | Cả chức năng, latency và compatibility đều đạt |

### Test nào có ý nghĩa nhất cho future removal?

**`--sun-misc-unsafe-memory-access=deny`** trong CI là một **compatibility gate** hữu ích. Nó mô phỏng phần hậu quả “không còn sử dụng memory-access methods legacy được” trên các đường thực thi đã phủ. Nhưng `deny` **không mô phỏng mọi dạng removal thật** (mất symbol, module/class, reflective lookup, binary compatibility), nên vẫn cần build, link và integration tests trên JDK release mục tiêu.

## 15. Kiến thức còn áp dụng đến nay, không tiếp tục dùng hướng dẫn legacy

Những kiến thức **còn đúng trong JDK 24 và các phiên bản hiện hành**:

1. **`@Deprecated(forRemoval=true)`** biểu đạt ý định loại bỏ, không phải hành vi xóa đã xảy ra.
2. **Compiler warning khác runtime warning**, và cả hai khác lỗi symbol thực sự không còn.
3. **JEP 498** cảnh báo các memory-access methods `sun.misc.Unsafe`; **đừng mặc định class đã biến mất**.
4. **Trên JDK 27, mode mặc định vẫn là `warn`** theo `java` man page; tương lai có thể thay đổi, không đoán ngày.
5. **`VarHandle` và FFM** là các API chuẩn, được tài liệu hóa cho on-heap và off-heap.
6. **`Unsafe.defineClass` và `defineAnonymousClass`** là những method **đã bị xóa thật**; hướng thay thế bằng `MethodHandles.Lookup` vẫn phù hợp.
7. **Static analysis không thay runtime testing**, do reflection và dependency compiled sẵn.
8. **Đổi implementation phải giữ đúng memory ordering và lifetime**, không chỉ tránh warning.
9. **Upgrade JDK và thư viện phải có kế hoạch kiểm thử**, không kéo dài cờ tạm vô thời hạn.

Những hướng dẫn **không nên mang sang dự án mới**:

- “Luôn thêm `--sun-misc-unsafe-memory-access=allow` để không thấy log”.
- “Chọn `--add-opens` hoặc `--illegal-access=permit` để dùng mọi JDK internal API”.
- “Truy cập `sun.misc.Unsafe.theUnsafe` bằng reflection để làm memory management”.
- “Dùng `allocateMemory/freeMemory` hoặc tự tính object field offsets dù đã có FFM/VarHandle”.
- “Bỏ qua JDK vendor/patch vì Java 24 đã chạy được”.
- “Chỉ sửa `javac` warnings mà không kiểm thử third-party code runtime”.

## 16. Checklist đưa vào sản phẩm

- [ ] Đã xác định **chính xác status API** (standard, deprecated, terminally deprecated, removed) bằng Javadoc/release notes của **JDK đích**.
- [ ] Không nhầm **JEP 471 (JDK 23)** với **JEP 498 (JDK 24)**.
- [ ] Không nói `sun.misc.Unsafe` bị xóa toàn bộ trong Java 24/27.
- [ ] Không tiếp tục dùng các **memory-access methods** đã deprecated for removal trong code mới.
- [ ] Dùng `javac -Xlint:removal` cho source và `jdeps --jdk-internals` cho bytecode/dependency.
- [ ] Chạy representative tests với `=debug` tìm caller và `=deny` kiểm tra future compatibility.
- [ ] Nếu có `=allow`, đã có ticket, owner, lý do tạm thời và deadline loại bỏ.
- [ ] Đã chuyển **on-heap** sang `VarHandle`; xác minh atomic/volatile/acquire/release semantics.
- [ ] Đã chuyển **off-heap** sang `MemorySegment/Arena`; xác minh bounds, lifetime, alignment và thread ownership.
- [ ] Không dùng `--add-opens`/`--enable-preview` để xử lý sai phạm vi.
- [ ] Đã cập nhật thư viện third-party, đặc biệt network/serialization/bytecode frameworks nếu được dùng.
- [ ] Đã xác nhận removed APIs không còn được gọi bởi source hoặc bytecode cũ.
- [ ] Đã chạy integration/load tests trên **JDK còn được bảo trì** và môi trường OS/container thực.
- [ ] Đã đo performance regression thay vì tin rằng Unsafe luôn nhanh hơn API chuẩn.
- [ ] Đã bảo đảm logs/stack traces không làm lộ dữ liệu nhạy cảm.
- [ ] Có quy trình nâng JDK và re-test mỗi đợt security patch.

**Kết luận:** **Terminal deprecation là cảnh báo về tương lai; removal là một thay đổi đã xảy ra.** JDK 24 dùng JEP 498 để giúp những người phụ thuộc vào memory-access methods của `sun.misc.Unsafe` **nhìn thấy rủi ro runtime**, nhưng **không xóa ngay chúng**. Tính đến JDK 27, những lời gọi này vẫn bị đánh dấu **for removal** và có chính sách `allow/warn/debug/deny`. Cách xử lý bền vững là **đổi code sang `VarHandle`/FFM, cập nhật dependencies và kiểm thử bằng `deny`**, thay vì chỉ ẩn warnings.

## Nguồn tham khảo chính thức

- [JEP 471 — Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471) — đánh dấu terminal deprecation trong JDK 23 và định hướng thay thế.
- [JEP 498 — Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) — runtime warnings từ Java 24.
- [Oracle Java 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — xác nhận JEP 498 trong phát hành Java 24.
- [Oracle Java 27 — Removed Tools and Components](https://docs.oracle.com/en/java/javase/27/migrate/removed-tools-components.html) — xác nhận memory-access methods vẫn trong danh sách **deprecated for removal**.
- [Oracle Java 27 — Migrating from JDK 8](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html) — kế hoạch loại bỏ Unsafe và cách di trú.
- [Java SE 24 — java Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html) — chế độ `--sun-misc-unsafe-memory-access=allow|warn|debug|deny`.
- [Java SE 27 — java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — đối chiếu mặc định `warn` trên JDK 27.
- [Oracle Java 24 — Notifications and Warnings](https://docs.oracle.com/en/java/javase/24/core/notifications-and-warnings.html) — phân biệt compiler deprecation/removal warning và `@SuppressWarnings`.
- [Java SE 24 — javac Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html) — `-Xlint:removal`, `-Werror`.
- [JEP 193 — Variable Handles](https://openjdk.org/jeps/193) — API chuẩn `VarHandle` từ JDK 9.
- [Java SE 24 — VarHandle](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/VarHandle.html) — access modes và atomic operations.
- [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM final trong Java 22.
- [Java SE 24 — Arena](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/foreign/Arena.html) — cấp phát và vòng đời memory.
- [Java SE 24 — MemorySegment](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/foreign/MemorySegment.html) — bounds/lifetime checking, typed access.
- [Java SE 24 — jdeps Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeps.html) — phân tích tham chiếu internal APIs.
- [Oracle JDK 11 Release Notes](https://www.oracle.com/java/technologies/javase/11-relnote-issues.html) — ví dụ **`Unsafe.defineClass` đã bị xóa**.
- [Oracle JDK 17 Release Notes](https://www.oracle.com/java/technologies/javase/17-relnote-issues.html) — ví dụ **`Unsafe.defineAnonymousClass` đã bị xóa**.
- [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — phân biệt restricted native access với cảnh báo Unsafe.
- [Netty — Java 24 and sun.misc.Unsafe](https://netty.io/wiki/java-24-and-sun.misc.unsafe.html) — ví dụ dependency thực tế có cảnh báo và giới hạn của workaround.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — chọn JDK còn được vá và bảo trì.
