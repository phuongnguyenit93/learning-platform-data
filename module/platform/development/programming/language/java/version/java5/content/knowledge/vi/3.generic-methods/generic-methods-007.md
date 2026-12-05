# Nhiều giới hạn và thứ tự lớp, giao diện trong intersection bound

> **Chương:** Phương thức generic  
> **Bối cảnh:** Kiến thức generics được đưa vào Java 5 vẫn là nền tảng của Java hiện đại. Bài học tập trung vào **generic method** có nhiều ràng buộc kiểu, cách viết `T extends Class & Interface1 & Interface2` và tác động của thứ tự các giới hạn. Các ví dụ sử dụng API và cú pháp còn phù hợp trên JDK đang được hỗ trợ.

## 1. Vấn đề: một tham số kiểu phải đáp ứng nhiều khả năng

Giả sử hệ thống xử lý một chứng từ cần đồng thời:

- Kế thừa lớp `BaseDocument` để có mã định danh.
- Triển khai `Describable` để cung cấp mô tả.
- Triển khai `Validatable` để tự kiểm tra dữ liệu.

Một tham số kiểu chỉ bị ràng buộc bởi `BaseDocument` có thể dùng `id()`, nhưng trình biên dịch **không thể suy ra** đối tượng đó cũng có `description()` và `isValid()`. Java giải quyết bằng **multiple bounds**: dùng toán tử `&` nối nhiều giới hạn sau `extends`.

```java
static <T extends BaseDocument & Describable & Validatable>
String summarize(T document) {
    if (!document.isValid()) {
        throw new IllegalArgumentException("Invalid document");
    }
    return document.id() + ": " + document.description();
}
```

Ở đây, mọi đối số kiểu thực tế thay cho `T` phải đồng thời thỏa mãn cả ba điều kiện. Nhờ vậy, phương thức gọi an toàn các phương thức từ lớp cha và hai giao diện **ngay trong thân hàm**, không cần ép kiểu thủ công.

Tính năng này thường được gọi là *intersection bound* vì có thể hiểu giới hạn của `T` là giao của các tập kiểu:

```text
                     T
                     |
             phải đáp ứng đồng thời
                     |
     +---------------+---------------+
     |               |               |
 BaseDocument     Describable     Validatable
 (lớp)            (giao diện)     (giao diện)
```

**Lưu ý:** `T` vẫn là **một biến kiểu**. Dấu `&` nối các yêu cầu phải cùng đúng; nó không tạo nhiều tham số kiểu và không có nghĩa `T` được chọn một trong các giới hạn.

## 2. Cú pháp chuẩn của generic method có nhiều giới hạn

Cú pháp tổng quát:

```java
[modifiers] <T extends FirstBound & InterfaceA & InterfaceB> ReturnType method(T value)
```

Trong mã Java thực tế, `modifiers` là những từ khóa như `public` hoặc `static`; `ReturnType` có thể là `T` hoặc một kiểu khác. Danh sách tham số kiểu của **phương thức** được đặt **trước kiểu trả về**:

```java
public static <T extends Runnable & java.io.Serializable> T keep(T task) {
    return task;
}
```

Các quy tắc quan trọng:

| Trường hợp | Hợp lệ? | Lý do |
| --- | --- | --- |
| `<T extends A>` | Có | Một giới hạn là lớp hoặc giao diện. |
| `<T extends A & B>`, cả `A` và `B` là giao diện | Có | Một kiểu phải triển khai cả hai giao diện. |
| `<T extends Base & A & B>`, `Base` là lớp, `A`/`B` là giao diện | Có | Một lớp tối đa ở **vị trí đầu tiên**, sau đó là các giao diện. |
| `<T extends A & Base & B>`, `Base` là lớp | Không | Không được đặt lớp sau giao diện. |
| `<T extends Base1 & Base2>`, cả hai đều là lớp | Không | Java không cho một lớp kế thừa trực tiếp nhiều lớp. |
| `<T implements A & B>` | Không | Trong khai báo tham số kiểu phải dùng `extends`, kể cả khi chỉ có giao diện. |
| `<T extends A, B>` nếu muốn ràng buộc chung cho `T` | Không đúng ý định | Dấu phẩy bắt đầu khai báo một **tham số kiểu khác**; dùng `&` để thêm giới hạn cho cùng `T`. |

### Vì sao luôn dùng `extends` với giao diện?

Trong ngữ cảnh **khai báo tham số kiểu** (`<T extends ...>`), `extends` có nghĩa “`T` là subtype của ...”. Nó áp dụng cho cả lớp và giao diện. Từ khóa `implements` chỉ dùng ở phần khai báo một **lớp** triển khai giao diện, ví dụ `class Invoice implements Describable`.

### Có bắt buộc phải có một lớp hay không?

Không. Hai cách sau đều hợp lệ:

```java
static <T extends CharSequence & Comparable<T>> T choose(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

```java
static <T extends Number & Comparable<T>> T bigger(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

Ví dụ đầu có **hai giao diện**, ví dụ sau có lớp `Number` đứng trước giao diện `Comparable<T>`. `String` phù hợp ví dụ đầu, còn `java.math.BigDecimal` phù hợp ví dụ sau.

Khi không khai báo bất kỳ class bound nào, lớp cha ngầm định của đối tượng vẫn là `Object`. Bạn không cần ghi thêm `Object` ở đầu để khai báo chỉ gồm các giao diện.

## 3. Thứ tự giới hạn: lớp luôn đầu tiên, giao diện có thể hoán đổi

Hai quy tắc cần tách riêng:

1. **Nếu có lớp làm giới hạn, lớp phải ở vị trí đầu tiên.** Sau đó mới đến những giao diện. Viết `<T extends A & Base>` khi `Base` là lớp sẽ không biên dịch.
2. **Nếu phần còn lại đều là giao diện, về mặt điều kiện thỏa kiểu, thứ tự giao diện thường không làm thay đổi tập đối tượng được chấp nhận.** Ví dụ `<T extends Describable & Validatable>` và `<T extends Validatable & Describable>` đều đòi hỏi `T` triển khai cả hai.

Tuy nhiên, thứ tự **không phải chi tiết thuần túy trình bày**. Trong Java, *type erasure* của một biến kiểu có nhiều giới hạn là **giới hạn đầu tiên** (*leftmost bound*):

| Khai báo | Giới hạn đầu tiên | Erasure của `T` |
| --- | --- | --- |
| `<T extends BaseDocument & Describable & Validatable>` | `BaseDocument` | `BaseDocument` |
| `<T extends Describable & Validatable>` | `Describable` | `Describable` |
| `<T extends Validatable & Describable>` | `Validatable` | `Validatable` |
| `<T extends CharSequence & Comparable<T>>` | `CharSequence` | `CharSequence` |

**Hệ quả trong một public API:** thay đổi thứ tự hai interface bounds có thể thay đổi chữ ký JVM (*method descriptor*) sau khi xóa thông tin generic, từ đó ảnh hưởng tương thích nhị phân với mã đã biên dịch.

Ví dụ:

```java
interface Describable {
    String description();
}

interface Validatable {
    boolean isValid();
}

// Bản đầu:
static <T extends Describable & Validatable> void inspect(T value) {
    // ...
}

// Nếu sửa chữ ký sang:
// static <T extends Validatable & Describable> void inspect(T value) { ... }
```

Bản đầu có tham số sau erasure là `Describable`; bản sau là `Validatable`. Dù cùng chấp nhận các lớp triển khai cả hai giao diện, đây **không nhất thiết là thay đổi an toàn về ABI**. Khi đã phát hành thư viện, nên ổn định thứ tự các bound, kiểm tra tương thích nhị phân và tránh coi việc đổi thứ tự là một lần chỉnh định dạng vô hại.

Thứ tự giao diện cũng xuất hiện trong metadata generic của class file và có thể được quan sát bằng reflection (`TypeVariable.getBounds()`). Đặt interface có vai trò chính ở trước là một quy ước dễ đọc khi không bị ràng buộc bởi API có sẵn; sau khi đã công bố API, ưu tiên duy trì chữ ký ổn định.

## 4. Ví dụ hoàn chỉnh: kết hợp một lớp và hai giao diện

Lưu đoạn mã sau vào **`IntersectionBoundsDemo.java`**. Đây là một chương trình độc lập; toàn bộ các lớp/giao diện minh họa được đặt bên trong lớp chính để dễ biên dịch.

```java
public class IntersectionBoundsDemo {

    interface Describable {
        String description();
    }

    interface Validatable {
        boolean isValid();
    }

    static abstract class BaseDocument {
        private final long id;

        protected BaseDocument(long id) {
            this.id = id;
        }

        public long id() {
            return id;
        }
    }

    static final class Invoice extends BaseDocument
            implements Describable, Validatable {

        private final String code;

        Invoice(long id, String code) {
            super(id);
            this.code = code;
        }

        @Override
        public String description() {
            return "Hoa don " + code;
        }

        @Override
        public boolean isValid() {
            return code != null && !code.trim().isEmpty();
        }
    }

    // T phải kế thừa BaseDocument và triển khai cả hai giao diện.
    static <T extends BaseDocument & Describable & Validatable>
    String summarize(T document) {
        if (!document.isValid()) {
            throw new IllegalArgumentException("Invalid document");
        }

        return "Ho so #" + document.id()
                + ": " + document.description();
    }

    // Không có lớp làm bound; T phải thỏa cả hai giao diện.
    static <T extends CharSequence & Comparable<? super T>>
    T choose(T first, T second) {
        if (first.length() != second.length()) {
            return first.length() > second.length() ? first : second;
        }

        return first.compareTo(second) >= 0 ? first : second;
    }

    public static void main(String[] args) {
        Invoice invoice = new Invoice(42L, "INV-42");

        System.out.println(summarize(invoice));
        System.out.println(choose("java", "kotlin"));

        try {
            summarize(new Invoice(43L, ""));
        } catch (IllegalArgumentException ex) {
            System.out.println("Rejected invalid invoice");
        }
    }
}
```

**Biên dịch bằng một JDK đang được hỗ trợ**, ví dụ JDK 21 hoặc 25; không cần cài JDK 5:

```sh
javac -encoding UTF-8 --release 8 -Xlint:all IntersectionBoundsDemo.java
java IntersectionBoundsDemo
```

`--release 8` dùng ở đây để minh họa mức tương thích có thể biên dịch trên JDK hiện đại; các cú pháp generic và multiple bounds đang học đã có từ Java 5. Nếu công cụ `javac` của bạn không hỗ trợ `--release 8`, kiểm tra `javac --help` và chính sách phiên bản đích của dự án. Không dùng `--release 5` trên JDK hiện đại.

**Kết quả dự kiến:**

```text
Ho so #42: Hoa don INV-42
kotlin
Rejected invalid invoice
```

### Giải thích hoạt động

- `summarize(invoice)`: trình biên dịch suy luận `T = Invoice`. Vì `Invoice extends BaseDocument` và `implements Describable, Validatable`, cả ba điều kiện được thỏa mãn.
- Bên trong `summarize`: lời gọi `document.id()` đến từ `BaseDocument`, `description()` từ `Describable`, `isValid()` từ `Validatable`. Không cần cast.
- `choose("java", "kotlin")`: `String` triển khai `CharSequence` và `Comparable<String>` nên thỏa hai giới hạn; `kotlin` dài hơn `java`.
- `Comparable<? super T>`: cho phép kiểu có khả năng so sánh với `T` hoặc một supertype của `T`. Trong thư viện tổng quát, giới hạn này thường linh hoạt hơn `Comparable<T>`, đồng thời vẫn cho phép gọi `compareTo(second)` an toàn.
- `new Invoice(43L, "")`: chứng từ thỏa yêu cầu **kiểu** nhưng không vượt qua yêu cầu **dữ liệu** `isValid()`. Generic bounds đảm bảo khả năng gọi phương thức, không thể tự đảm bảo mọi giá trị nghiệp vụ đều hợp lệ.

### Kiểu của biến tại chỗ gọi cũng quyết định khả năng biên dịch

Xét:

```java
Invoice invoice = new Invoice(42L, "INV-42");
summarize(invoice); // Hợp lệ: kiểu khai báo là Invoice.

BaseDocument asBase = invoice;
// summarize(asBase); // Lỗi biên dịch: BaseDocument không cam kết
                       // triển khai Describable và Validatable.
```

Dù đối tượng runtime vẫn là `Invoice`, compiler chỉ có thể dựa vào **kiểu tĩnh** `BaseDocument` của biến `asBase`. Tránh dùng cast vội vàng để vượt qua lỗi này; cách thiết kế đúng thường là giữ tham số có kiểu đủ cụ thể hoặc khai báo một subtype/contract kết hợp phù hợp.

Một ví dụ tương tự:

```java
CharSequence text = "java";
// choose(text, text); // Không hợp lệ: CharSequence không extends Comparable.

String string = "java";
choose(string, string); // Hợp lệ.
```

## 5. Phân biệt nhiều giới hạn với nhiều tham số kiểu

Hai kiểu khai báo sau giải quyết **hai vấn đề khác nhau**:

```java
// Một T phải thỏa đồng thời A và B.
static <T extends A & B> void first(T value) {
    // ...
}

// Hai kiểu T, U độc lập: T thỏa A, U thỏa B.
static <T extends A, U extends B> void second(T a, U b) {
    // ...
}
```

Giả sử `A` và `B` đều là giao diện. `first(...)` chỉ nhận một đối tượng có **cả hai năng lực**. `second(...)` nhận hai đối tượng, mỗi đối tượng chỉ phải đáp ứng yêu cầu riêng. Dấu `&` không thể thay cho dấu phẩy và ngược lại.

Nhiều bound trong **khai báo lớp generic** cũng tuân thủ quy tắc tương tự:

```java
final class Registry<T extends BaseDocument & Describable & Validatable> {
    private final T current;

    Registry(T current) {
        this.current = current;
    }

    T current() {
        return current;
    }
}
```

Khác biệt là `T` của `Registry` thuộc về **lớp**, còn `T` của `summarize` được khai báo mỗi khi định nghĩa **phương thức**. Một phương thức `static` có thể tự khai báo `<T ...>` mà không phụ thuộc vào type parameter của lớp chứa nó.

## 6. Những giới hạn và lỗi cần tránh

### 6.1. Không được có hai class bounds hoặc đặt lớp sau interface

```java
// Sai: hai giới hạn là lớp.
static <T extends Number & Thread> void bad1(T value) { }

// Sai: Number là lớp nhưng không nằm đầu danh sách.
static <T extends Comparable<T> & Number> void bad2(T value) { }

// Đúng về mặt thứ tự: lớp đứng đầu, sau đó là giao diện.
static <T extends Number & Comparable<T>> void good(T value) { }
```

Đây là các dòng **minh họa lỗi**: chỉ chép phiên bản `good` vào mã cần biên dịch. Ngay cả khi thứ tự đúng, các kiểu thực tế vẫn phải tồn tại một subtype có thể thỏa mọi giới hạn.

### 6.2. Các giao diện phải tương thích

Một kiểu không thể đồng thời triển khai cùng giao diện generic bằng **hai đối số kiểu không tương thích**, chẳng hạn:

```java
// Sai: hai cách triển khai Comparable có cùng erasure.
static <T extends Comparable<String> & Comparable<Integer>>
void invalid(T value) { }
```

Tương tự, nếu hai bound yêu cầu những phương thức cùng tên và cùng danh sách tham số nhưng có kiểu trả về không thể tương thích, khai báo giao kiểu sẽ không hợp lệ. Hãy thiết kế contract nhất quán; nhiều bounds không thể làm cho hai giao diện mâu thuẫn trở nên tương thích.

### 6.3. Không dùng intersection trực tiếp ở mọi vị trí chứa kiểu

Java cho phép `&` trong **type parameter bounds**, ví dụ `<T extends A & B>`. Nhưng không thể tự do đưa `A & B` vào mọi vị trí khai báo kiểu:

```java
// Sai: không thể khai báo tham số phương thức trực tiếp bằng A & B.
// static void inspect(A & B item) { }

// Sai: wildcard không chấp nhận cú pháp này.
// List<? extends A & B> values;
```

Nếu cần làm việc với các phần tử của một danh sách và gọi phương thức từ cả hai giao diện, hãy dùng tham số kiểu được khai báo rõ:

```java
import java.util.List;

static <T extends Describable & Validatable>
void inspectAll(List<T> values) {
    for (T value : values) {
        if (value.isValid()) {
            System.out.println(value.description());
        }
    }
}
```

`Describable` và `Validatable` ở ví dụ ngắn này là các giao diện trong phần trước. Đoạn mã thể hiện **mẫu phương thức**; khi áp dụng, đặt nó trong lớp chứa đúng khai báo và các import cần thiết.

Từ Java 8 còn có **intersection cast** như `(A & B) object` trong những trường hợp hợp lệ, nhưng đó là một cấu trúc khác và có thể thất bại lúc chạy nếu đối tượng không thỏa các giới hạn. Generic bound được trình biên dịch kiểm tra ngay khi gọi phương thức thường an toàn và dễ duy trì hơn.

### 6.4. Erasure không biến mất chỉ vì có nhiều giới hạn

Trong JVM, generic type variable không trở thành một kiểu runtime mới có tên `A & B`. Kiểu `T` trong khai báo phương thức được xóa về bound đầu tiên; trình biên dịch có thể chèn các phép chuyển kiểu thích hợp khi truy cập thành viên của bound khác.

Ví dụ:

```java
static <T extends Runnable & java.io.Serializable> void run(T task) {
    task.run();
}
```

Tham số của phương thức trong descriptor sau erasure là `Runnable`. `java.io.Serializable` vẫn là điều kiện kiểm tra kiểu lúc biên dịch, nhưng không tạo thêm tham số runtime riêng.

Vì vậy, **không thể overload** hai phương thức chỉ khác nhau ở generic declaration nếu erasure của chúng dẫn đến cùng chữ ký. Chẳng hạn, phiên bản `run(Runnable)` thông thường sẽ xung đột với generic method ở ví dụ trên.

### 6.5. Không thể thay thế kiểm tra null hoặc hợp lệ dữ liệu

Multiple bounds chỉ xác nhận quan hệ subtype. Lệnh gọi `summarize(null)` về nguyên tắc vẫn có thể biên dịch khi compiler suy luận được `T`; nếu không kiểm tra null, lời gọi `document.isValid()` sẽ gây `NullPointerException`. Trong API thực tế, hãy xác định chính sách null rõ ràng, dùng kiểm tra dữ liệu đầu vào thích hợp và giữ các bất biến nghiệp vụ.

## 7. Cách chọn thứ tự và thiết kế API hiện đại

Khi viết hoặc rà soát một phương thức có nhiều ràng buộc:

1. **Chọn khả năng thực sự được dùng.** Nếu phương thức chỉ cần `description()`, `<T extends Describable>` đã đủ; đừng thêm `BaseDocument` hay `Validatable` không cần thiết.
2. **Đặt class bound trước**, nếu có. Sau đó sắp interface bounds theo vai trò chính, dễ đọc và ý nghĩa với API.
3. **Giữ ổn định bound đầu tiên** của các phương thức public trong thư viện, vì nó quyết định erasure và có thể ảnh hưởng tương thích nhị phân.
4. **Ưu tiên interface nhỏ, có trách nhiệm rõ** để phối hợp nhiều hành vi độc lập. Nếu một tổ hợp bound xuất hiện lặp lại nhiều lần và thực sự biểu đạt một abstraction ổn định, cân nhắc tạo interface tổng hợp chuyên biệt.
5. **Để compiler suy luận `T`** khi có thể. Chỉ dùng type argument tường minh khi suy luận không đáp ứng mục tiêu, đồng thời giữ ý nghĩa kiểu nhất quán.
6. **Kiểm tra tính tương thích của các interface** trước khi áp thêm nhiều bound, đặc biệt khi chúng kế thừa giao diện generic hoặc khai báo những method có chữ ký trùng nhau.

Ví dụ, nếu rất nhiều phương thức yêu cầu cùng hai hành vi:

```java
interface Processable extends Describable, Validatable {
}
```

Khi một kiểu triển khai `Processable`, phương thức có thể dùng `<T extends Processable>`. Cách này hữu ích **khi tổ hợp là một khái niệm miền nghiệp vụ được tái sử dụng**; không cần tạo interface mới chỉ vì một phương thức sử dụng đồng thời hai năng lực.

Intersection bounds là công cụ phù hợp để kết hợp nhiều **contract có sẵn** mà không buộc toàn bộ mô hình lớp phải phụ thuộc một interface tổng hợp mới.

## 8. Bài tập thực hành

### Bài 1 — Sửa lỗi thứ tự bound

Các khai báo dưới đây có vấn đề gì? Hãy chỉ ra lớp/giao diện và viết lại cú pháp đúng:

```java
interface Named { String name(); }
interface Tagged { String tag(); }
class Entity { long id() { return 1L; } }

// A: sai thứ tự lớp.
// static <T extends Named & Entity & Tagged> void show(T value) { }

// B: sai từ khóa.
// static <T implements Named & Tagged> void print(T value) { }

// C: một T, hai interface.
// static <T extends Named & Tagged> void check(T value) { }
```

**Gợi ý:** Phiên bản đúng của A phải bắt đầu bằng `Entity`; B dùng `extends`; C đã đúng cú pháp.

### Bài 2 — Bổ sung một interface bắt buộc

Thêm interface:

```java
interface AuditEnabled {
    String auditCode();
}
```

Sửa `summarize` ở ví dụ hoàn chỉnh để cũng yêu cầu `AuditEnabled`, đồng thời bổ sung cách triển khai cho `Invoice`. In `auditCode()` trong chuỗi kết quả.

**Tiêu chí đạt:** không cast thủ công, lời gọi với `Invoice` biên dịch, lớp không triển khai `AuditEnabled` bị từ chối ở thời điểm biên dịch.

### Bài 3 — Quan sát erasure

So sánh hai chữ ký giả định:

```java
static <T extends CharSequence & Comparable<T>> T pickA(T value) {
    return value;
}

static <T extends Comparable<T> & CharSequence> T pickB(T value) {
    return value;
}
```

Hãy cho biết kiểu erasure của `T` trong từng phương thức. Sau khi biên dịch trong một lớp thử nghiệm, dùng `javap -s` để kiểm tra descriptor:

```sh
javac -encoding UTF-8 --release 8 -Xlint:all BoundsExperiment.java
javap -s BoundsExperiment
```

**Đáp án định hướng:** `pickA` xóa về `CharSequence`; `pickB` xóa về `Comparable`. Hai khai báo tương đương về yêu cầu triển khai cả hai interface nhưng có descriptor khác nhau. Nếu đưa hai phương thức vào cùng lớp, giữ tên `pickA` và `pickB` như trên để tránh nhầm với phép đổi chữ ký của cùng một API.

### Bài 4 — Chọn đúng phạm vi ràng buộc

Bạn cần viết phương thức chỉ gọi `description()` trên đối số; hãy cân nhắc có nên khai báo `<T extends BaseDocument & Describable & Validatable>` không. Sau đó thêm yêu cầu gọi `id()` và `isValid()` rồi nâng giới hạn tới mức đủ dùng.

**Tiêu chí đạt:** mọi bound đều có mục đích, không ép kiểu không kiểm soát, giải thích được vì sao thêm hoặc bỏ một bound làm thay đổi những kiểu được chấp nhận.

## 9. Tự kiểm tra kiến thức

| Câu hỏi | Câu trả lời cần nắm |
| --- | --- |
| `<T extends A & B>` nói gì? | Cùng một `T` phải là subtype của cả `A` và `B`. |
| Có thể đặt hai lớp trong nhiều bound? | Không. Chỉ tối đa một lớp và nếu xuất hiện thì phải đứng đầu. |
| Chỉ có các giao diện thì sao? | Có thể khai báo `<T extends A & B & C>`. |
| Đổi thứ tự interface bounds có luôn vô hại? | Không. Bound đầu tiên quyết định erasure, nên có thể thay đổi descriptor và ABI. |
| Tại sao `<T extends A, U extends B>` không tương đương `<T extends A & B>`? | Cách đầu là hai biến kiểu độc lập; cách sau là một biến kiểu có hai ràng buộc. |
| Có thể viết `List<? extends A & B>`? | Không. Dùng một tham số kiểu `<T extends A & B>` trong chữ ký phương thức nếu cần tổ hợp yêu cầu này. |
| Chương trình có cần Java 5 để thực hành không? | Không. Generics và multiple bounds vẫn được hỗ trợ trong JDK hiện đại. |

### Tài liệu chuẩn để đào sâu

- [Java Language Specification — `4.4 Type Variables](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.4): cú pháp và tính hợp lệ của các bound.
- [Java Language Specification — `4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): quy tắc xóa kiểu về bound đầu tiên.
- [Java Language Specification — `4.9 Intersection Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.9): tính chất của giao nhiều kiểu.
- [Java Language Specification — `8.4.4 Generic Methods](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4): khai báo tham số kiểu tại phương thức.
- [`javac` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): tùy chọn biên dịch và mức `--release`.

Trong công việc hiện nay, khả năng diễn đạt **một kiểu phải đồng thời thỏa nhiều contract** vẫn là lý do cốt lõi để dùng intersection bounds. Ghi nhớ ba điểm kỹ thuật: **dùng `&` để nối bound, đặt lớp trước giao diện, và giữ ổn định bound đầu tiên trong API công khai vì ảnh hưởng của type erasure**.
