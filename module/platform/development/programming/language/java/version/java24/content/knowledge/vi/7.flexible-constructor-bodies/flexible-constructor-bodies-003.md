# Kiểm tra và biến đổi tham số trước `super(...)`

## 1. Vấn đề cần giải quyết

Một constructor trong lớp con thường phải kiểm tra và chuẩn hóa tham số trước khi chuyển chúng đến constructor lớp cha. Ví dụ, mã định danh được gửi đến API có thể có khoảng trắng thừa và chữ thường; constructor lớp cha chỉ nên nhận mã đã kiểm tra đúng định dạng.

Trước khi tính năng **Flexible Constructor Bodies** được đưa vào Java, quy tắc ngôn ngữ bắt buộc lời gọi `super(...)` hoặc `this(...)` phải là câu lệnh đầu tiên trong constructor. Vì vậy, lập trình viên không thể đặt những câu lệnh `if`, khai báo biến cục bộ hoặc một chuỗi bước xử lý trực tiếp trước `super(...)`. Có thể dùng biểu thức hoặc gọi phương thức `static` trong tham số của `super(...)`, nhưng mã xử lý nhiều bước thường khó đọc và khó bảo trì.

Từ **Java 25**, constructor được phép có các câu lệnh *prologue* trước `super(...)` hoặc `this(...)`, miễn là tôn trọng giới hạn đối với đối tượng còn đang khởi tạo. Điều này cho phép **từ chối dữ liệu không hợp lệ trước khi constructor lớp cha thực thi** và **truyền giá trị đã được chuẩn hóa vào lớp cha**.

### Trạng thái theo phiên bản JDK

| Phiên bản | JEP | Trạng thái có ý nghĩa khi sử dụng |
| --- | --- | --- |
| Java 22 | [JEP 447](https://openjdk.org/jeps/447) | Preview đầu tiên với tên *Statements before `super(...)`*. |
| Java 23 | [JEP 482](https://openjdk.org/jeps/482) | Preview lần hai với tên *Flexible Constructor Bodies*. |
| **Java 24** | **[JEP 492](https://openjdk.org/jeps/492)** | **Preview lần ba**. Khi tái hiện trên JDK 24 phải bật `--enable-preview`. |
| **Java 25 LTS** | **[JEP 513](https://openjdk.org/jeps/513)** | **Đã hoàn thiện (final)**, là cú pháp Java chính thức; không cần bật preview. |
| Java 26–27 | JEP 513 đã tích hợp | Tiếp tục hỗ trợ cú pháp đã final từ Java 25. |

**Mốc cập nhật: 29/11/2026.** Module `JAVA_VERSION_JAVA24` giới thiệu tính năng trong ngữ cảnh Java 24, nhưng những ví dụ nên được áp dụng cho mã mới trên **JDK 25 LTS hoặc mới hơn**. Hướng dẫn Java 24 về preview chỉ dùng khi thực sự cần bảo trì, nghiên cứu hoặc kiểm thử ứng dụng chạy JDK 24. Không nên mô tả Flexible Constructor Bodies là “đang preview” nếu dự án đã dùng JDK 25–27.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định prologue, lời gọi `super(...)` và epilogue trong constructor.
2. Viết kiểm tra null, miền giá trị và định dạng, sau đó chuẩn hóa tham số **trước** khi gọi constructor lớp cha.
3. Phân biệt thao tác được phép với thao tác không được phép trong *early construction context*.
4. Hiểu thứ tự khởi tạo, tác dụng của `throw`, giới hạn của phép gán trường và mối liên hệ với `this(...)`.
5. Chạy đúng trên JDK 24 preview hoặc JDK 25+ final, đồng thời biết giải pháp thay thế khi dự án vẫn cần baseline Java cũ.

## 2. Prologue, constructor invocation và epilogue

Một constructor có lời gọi đến constructor khác được chia thành các phần:

```java
class Child extends Parent {
    Child(String raw) {
        // PROLOGUE: chuẩn bị dữ liệu, kiểm tra tham số
        String cleaned = raw.strip();
        if (cleaned.isEmpty()) {
            throw new IllegalArgumentException("empty value");
        }

        super(cleaned); // CONSTRUCTOR INVOCATION

        // EPILOGUE: có thể sử dụng instance sau lời gọi super
        System.out.println("Created: " + cleaned);
    }
}
```

*Đoạn code giả định tồn tại lớp `Parent` có constructor nhận `String`.*

- **Prologue** là phần câu lệnh đứng trước `super(...)` hoặc `this(...)`. Đây là *early construction context*: chưa thể sử dụng đối tượng hiện tại như một instance đã hoàn thành khởi tạo.
- **Constructor invocation** là lời gọi `super(...)` hoặc `this(...)`. Mỗi constructor chỉ có thể chứa tối đa một lời gọi như vậy và nó phải nằm **trực tiếp trong thân constructor**, không nằm trong nhánh `if`, vòng lặp hoặc `try`.
- **Epilogue** là phần sau lời gọi constructor. Sau `super(...)`, việc truy cập `this` và các thành viên instance trở lại theo quy tắc Java bình thường.
- Nếu bạn **không viết lời gọi constructor**, Java vẫn chèn lời gọi `super()` ngầm ở đầu constructor thông thường. Muốn logic chạy trước nó, bạn phải viết **`super();` tường minh** sau các câu lệnh prologue.

Sơ đồ:

```mermaid
flowchart TD
    A["new Child(raw)"] --> B["Prologue của Child"]
    B --> C{"Tham số hợp lệ?"}
    C -->|Không| D["throw exception<br/>Không vào constructor cha"]
    C -->|Có| E["Chuẩn hóa / tính toán"]
    E --> F["super(preparedValue)"]
    F --> G["Constructor của Parent"]
    G --> H["Khởi tạo trường và instance initializer của Child"]
    H --> I["Epilogue của Child"]
    I --> J["Trả về Child đã khởi tạo"]
```

Trong trường hợp thông thường, các initializer instance của lớp con chạy **sau** khi constructor lớp cha hoàn tất và **trước** epilogue của constructor lớp con. Có những chi tiết bổ sung khi dùng `this(...)` để ủy quyền giữa các constructor; xem mục 6.

## 3. Kiểm tra rồi chuẩn hóa trước `super(...)`: ví dụ đầy đủ

Giả sử lớp cơ sở `Identity` lưu mã thành viên, còn lớp con `Member` nhận dữ liệu nhập chưa đáng tin cậy. Ta cần:

1. Bắt buộc mã thành viên và nhãn ngôn ngữ không được `null`.
2. Xóa khoảng trắng đầu/cuối, chuẩn hóa mã sang chữ hoa không phụ thuộc locale máy chủ.
3. Từ chối mã không đúng dạng hai chữ cái, dấu gạch ngang, ba chữ số (ví dụ `AB-104`).
4. Chỉ gọi constructor lớp cha với mã **đã hợp lệ**.
5. Lưu nhãn ngôn ngữ tại lớp con sau khi gọi `super(...)`.

Đặt toàn bộ ví dụ trong **`ConstructorPreSuperDemo.java`**:

```java
import java.util.Locale;
import java.util.Objects;

public class ConstructorPreSuperDemo {
    public static void main(String[] args) {
        Member member = new Member("  ab-104  ", "  vi-VN  ");
        System.out.println(member.description());

        try {
            new Member("  invalid  ", "vi-VN");
        } catch (IllegalArgumentException ex) {
            System.out.println("Rejected: " + ex.getMessage());
        }
    }
}

class Identity {
    private final String id;

    Identity(String id) {
        this.id = id;
        System.out.println("Base accepted: " + id);
    }

    protected final String id() {
        return id;
    }
}

final class Member extends Identity {
    private final String languageTag;

    Member(String rawId, String rawLanguageTag) {
        // PROLOGUE: chỉ làm việc với tham số và biến cục bộ.
        String normalizedId = Objects.requireNonNull(rawId, "rawId")
                .strip()
                .toUpperCase(Locale.ROOT);

        if (!normalizedId.matches("[A-Z]{2}-[0-9]{3}")) {
            throw new IllegalArgumentException("invalid id: " + normalizedId);
        }

        String normalizedLanguage =
                Objects.requireNonNull(rawLanguageTag, "rawLanguageTag").strip();

        if (normalizedLanguage.isEmpty()) {
            throw new IllegalArgumentException("language tag is blank");
        }

        // Chỉ dữ liệu đã qua kiểm tra mới được chuyển cho lớp cha.
        super(normalizedId);

        // EPILOGUE: có thể khởi tạo thành viên instance bình thường.
        this.languageTag = normalizedLanguage;
    }

    String description() {
        return id() + " | " + languageTag;
    }
}
```

Biên dịch và chạy bằng **JDK 25+**:

```bash
javac --release 25 ConstructorPreSuperDemo.java
java ConstructorPreSuperDemo
```

Kết quả:

```text
Base accepted: AB-104
AB-104 | vi-VN
Rejected: invalid id: INVALID
```

Vì `invalid` bị từ chối trong prologue nên **không có dòng `Base accepted` cho lần khởi tạo thất bại**. Điều này quan trọng nếu constructor lớp cha có các hoạt động cần tránh khi tham số không hợp lệ, ví dụ đăng ký tài nguyên, ghi log hoặc tính toán tốn kém. Tuy nhiên, `new` vẫn có thể cấp phát đối tượng và các thao tác đánh giá biểu thức ở bên ngoài constructor vẫn có thể diễn ra; “từ chối trước lớp cha” **không đồng nghĩa toàn bộ quá trình gọi `new` chưa có bất kỳ hiệu ứng nào**.

### Vì sao phải dùng `Locale.ROOT`?

`String.toUpperCase()` không truyền locale có thể phụ thuộc locale mặc định của máy chạy. Khi mã định danh chỉ cho phép ký tự ASCII, `toUpperCase(Locale.ROOT)` tránh biến đổi bất ngờ theo ngôn ngữ địa phương. Bước `matches("[A-Z]{2}-[0-9]{3}")` là **quy tắc nghiệp vụ minh họa**; một hệ thống thực tế có thể cần Unicode hoặc định dạng khác, nên hãy xác định rõ chính sách trước khi chuẩn hóa.

### Vì sao kiểm tra ở prologue hữu ích hơn chỉ kiểm tra sau `super(...)`?

Nếu `Member` kiểm tra ID **sau** `super(rawId)`, lớp cha đã chạy với dữ liệu chưa được chấp nhận. Kiểm tra đúng vị trí giúp thực hiện nguyên tắc **fail fast trước khi ủy quyền tạo trạng thái ở lớp cha**. Với đối tượng nhiều tầng kế thừa, điều này chỉ bảo đảm đối với các constructor **chưa được gọi**; nó không đảo ngược các hiệu ứng đã xảy ra trước thời điểm kiểm tra.

## 4. Các phép biến đổi tham số phù hợp

Prologue không chỉ cho phép một lệnh `if`. Bạn có thể sử dụng biến cục bộ, vòng lặp, thao tác chuỗi, kiểm tra null và gọi phương thức `static`, miễn các thao tác đó không tham chiếu vào instance đang khởi tạo.

| Công việc | Ví dụ ở prologue | Ghi chú |
| --- | --- | --- |
| Kiểm tra `null` | `Objects.requireNonNull(raw, "raw")` | Ném `NullPointerException` trước khi gọi lớp cha. |
| Chuẩn hóa chuỗi | `raw.strip().toUpperCase(Locale.ROOT)` | Hãy xác định rõ chuẩn ngôn ngữ/định dạng cần hỗ trợ. |
| Kiểm tra định dạng | `if (!id.matches(regex)) throw ...;` | Từ chối dữ liệu trước khi đưa vào lớp cha. |
| Kiểm tra miền số | `if (size <= 0) throw ...;` | Tránh giá trị số không có ý nghĩa nghiệp vụ. |
| Chuyển đơn vị | `long bytes = Math.multiplyExact(kib, 1024L);` | `Math.multiplyExact` phát hiện tràn số. |
| Biến đổi có nhiều bước | Biến cục bộ, vòng lặp, gọi hàm `static` | Cần giữ code dễ đọc và tránh hiệu ứng không cần thiết. |
| Khởi tạo trường trực tiếp | `this.code = computed;` với trường của lớp hiện tại chưa có initializer | Đây là ngoại lệ có kiểm soát; xem mục 5. |

Ví dụ kiểm tra tràn số trước khi gọi constructor lớp cha:

```java
class ByteBudget {
    private final long bytes;

    ByteBudget(long bytes) {
        this.bytes = bytes;
    }

    long bytes() {
        return bytes;
    }
}

final class KibBudget extends ByteBudget {
    KibBudget(long kib) {
        if (kib < 0) {
            throw new IllegalArgumentException("kib must be >= 0");
        }
        long bytes = Math.multiplyExact(kib, 1024L);
        super(bytes);
    }
}
```

Ở đây `Math.multiplyExact` ném `ArithmeticException` nếu tích vượt `long`. Vì phép nhân diễn ra **trước** `super(bytes)`, constructor `ByteBudget` không chạy khi kiểm tra thất bại.

Không phải mọi biến đổi đều nên đặt vào constructor. Các phép gọi I/O, truy cập mạng hoặc thao tác có độ trễ cao thường phù hợp hơn ở factory/service trước khi tạo object. **Khả năng viết trước `super(...)` là quyền lựa chọn về cấu trúc**, không bắt buộc gom toàn bộ nghiệp vụ vào constructor.

## 5. Giới hạn của early construction context

Dù prologue cho phép nhiều câu lệnh, Java **không cho phép sử dụng đối tượng đang được tạo như một instance đã sẵn sàng**.

### 5.1. Những thao tác hợp lệ

```java
class Parent {
    Parent(String name) { }
}

final class Child extends Parent {
    private final String displayName;

    Child(String input) {
        String clean = input.strip(); // biến cục bộ
        if (clean.isBlank()) {
            throw new IllegalArgumentException("blank name");
        }

        this.displayName = clean; // gán trực tiếp vào trường chưa có initializer
        super(clean);              // ủy quyền constructor
    }

    String displayName() {
        return displayName;       // sau khi khởi tạo xong mới đọc
    }
}
```

**Phép gán trực tiếp** vào trường instance **được khai báo ở chính lớp đang tạo, chưa có initializer** là ngoại lệ hợp lệ của quy tắc không dùng `this` trước `super(...)`. Ví dụ có thể gán `final` field `displayName` **một lần**. Đây là một khả năng có từ lần preview Java 23/24 và đã được chuẩn hóa từ Java 25.

Khi chỉ cần biến đổi đối số để chuyển cho superclass, **ưu tiên đặt kết quả trong biến cục bộ** rồi gọi `super(...)`: mã sẽ đơn giản hơn, không có rủi ro người đọc nhầm rằng toàn bộ đối tượng đã sẵn sàng.

### 5.2. Những thao tác không hợp lệ

Ví dụ sau **cố ý không biên dịch**:

```java
class Parent {
    Parent() { }
    void doWork() { }
}

class BadChild extends Parent {
    int count;

    BadChild(int value) {
        count++;              // SAI: đọc giá trị hiện tại của trường
        this.doWork();        // SAI: gọi instance method của đối tượng đang tạo
        super.doWork();       // SAI: dùng super để truy cập instance method
        System.out.println(this); // SAI: để lộ this trong early context
        super();
    }
}
```

Bảng quy tắc:

| Thao tác trước `super(...)` | Được phép? | Vì sao |
| --- | --- | --- |
| Đọc tham số, tính toán trên biến cục bộ | Có | Không phụ thuộc vào instance đang khởi tạo. |
| Gọi `static` helper, phương thức của đối tượng khác | Có, nếu không dùng `this` hiện tại | Có thể kiểm tra/chuyển đổi giá trị đầu vào. |
| `throw new IllegalArgumentException(...)` | Có | Dừng khởi tạo khi dữ liệu không hợp lệ. |
| `this.field = value` với trường của chính lớp này và không có initializer | Có điều kiện | Là phép **gán trực tiếp**, không phải đọc/ gọi phương thức trên instance. |
| `this.field++`, `System.out.println(this.field)` | Không | Phải đọc trường của instance chưa khởi tạo xong. |
| `this.method()`, `method()` nếu là instance method của lớp hiện tại | Không | Dùng instance trước constructor delegation. |
| `super.field`, `super.method()` | Không | Dùng instance của superclass khi constructor chưa chạy. |
| `System.out.println(this)` | Không | Làm lộ reference `this` trước khi khởi tạo. |
| `return;` | Không | Constructor không cho phép câu lệnh `return`. |
| Đặt `super(...)` trong `if` / `try` / vòng lặp | Không | Constructor invocation phải là câu lệnh ở mức trực tiếp trong thân constructor. |

Lưu ý thêm: trường đã có initializer như `private int count = 0;` **không được gán trong prologue**. Phép gán như vậy có thể bị initializer chạy sau constructor lớp cha ghi đè, vì vậy compiler cấm. Hãy gán trường đó trong epilogue hoặc thiết kế lại việc khởi tạo.

Các lambda/inner class cũng không được dùng để **lách giới hạn truy cập/gán instance** trong early construction context. Nếu cần callback có truy cập `this`, hãy tạo và sử dụng nó ở giai đoạn thích hợp sau `super(...)`.

### 5.3. Prologue không phải constructor thứ hai

Không thể gọi `super(...)` hai lần, không thể gọi cả `this(...)` và `super(...)` trong cùng một constructor, cũng không thể chọn lời gọi bằng hai nhánh `if` độc lập:

```java
// SAI — không phải cách chọn constructor hợp lệ
Child(boolean flag) {
    if (flag) {
        super("A");
    } else {
        super("B");
    }
}
```

Thay vào đó, **tính kết quả lựa chọn trước**, rồi gọi **một** constructor:

```java
Child(boolean flag) {
    String chosen = flag ? "A" : "B";
    super(chosen);
}
```

*Hai đoạn chỉ minh họa khi đã có superclass với constructor phù hợp.*

## 6. Cùng nguyên tắc khi ủy quyền bằng `this(...)`

Flexible Constructor Bodies cũng cho phép kiểm tra và biến đổi tham số trước lời gọi `this(...)` sang constructor khác của **cùng lớp**.

```java
import java.util.Objects;

public final class PriceTag {
    private final String label;
    private final long cents;

    public PriceTag(String label, long cents) {
        String cleanLabel = Objects.requireNonNull(label, "label").strip();
        if (cleanLabel.isBlank() || cents < 0) {
            throw new IllegalArgumentException("invalid price tag");
        }

        // Không viết this(...) ở đây: đây là constructor chính,
        // Java tự gọi super() của Object trước các câu lệnh trên.
        this.label = cleanLabel;
        this.cents = cents;
    }

    public PriceTag(String label, String centsText) {
        String normalized = Objects.requireNonNull(centsText, "centsText").strip();
        long value = Long.parseLong(normalized);
        if (value < 0) {
            throw new IllegalArgumentException("negative cents");
        }

        this(label, value); // gọi constructor chính sau prologue
    }

    public String description() {
        return label + ": " + cents + " cents";
    }
}
```

Khi gọi `new PriceTag("Book", " 1250 ")`, constructor nhận chuỗi sẽ xử lý chuỗi, đổi thành `long`, kiểm tra số không âm, rồi ủy quyền sang constructor nhận `long`. Quy tắc về early context vẫn áp dụng: **không đọc trạng thái hiện tại của PriceTag trước khi gọi `this(...)`**.

**Phân biệt quan trọng:** Constructor chính ở trên **không có lời gọi explicit constructor invocation**. Java chèn `super()` ngầm **trước phần thân do lập trình viên viết**. Do đó, kiểm tra trong constructor chính xảy ra sau lời gọi `Object()` ngầm, còn kiểm tra trong constructor nhận chuỗi chạy trước `this(label, value)`. Nếu mục tiêu là kiểm tra **trước khi bất kỳ constructor cha nào chạy**, hãy đặt kiểm tra vào prologue của một constructor có lời gọi `super(...)` hoặc `this(...)` tường minh.

### Với record

Record không cho phép constructor gọi `super(...)` một cách tường minh. Nhưng **constructor không chuẩn** (non-canonical) của record có thể xử lý dữ liệu trước khi ủy quyền sang **canonical constructor** bằng `this(...)`.

```java
record Amount(long cents) {
    Amount(String text) {
        String normalized = text.strip();
        long parsed = Long.parseLong(normalized);
        if (parsed < 0) {
            throw new IllegalArgumentException("negative amount");
        }
        this(parsed);
    }
}
```

Trong record, canonical constructor phải đáp ứng các quy tắc riêng của record. Đừng nhầm khả năng đặt câu lệnh trước `this(...)` của non-canonical constructor với quyền tự do gọi `super(...)` trong record.

## 7. Gán trường sớm và thứ tự khởi tạo: lợi ích và rủi ro

Ngoài việc chuẩn bị tham số, JEP 513 cho phép **gán trực tiếp trường của lớp con trước `super(...)`** để giảm trường hợp constructor lớp cha quan sát được giá trị mặc định của trường lớp con thông qua phương thức bị override.

Ví dụ minh họa:

```java
class Base {
    Base() {
        printValue();
    }

    void printValue() {
        System.out.println("base");
    }
}

final class Derived extends Base {
    private final int code;

    Derived(int code) {
        this.code = code; // field chưa có initializer; gán trước super
        super();
    }

    @Override
    void printValue() {
        System.out.println(code);
    }
}
```

Khi gọi `new Derived(42)`, ví dụ trên in `42`: `code` đã được gán trước khi constructor của `Base` gọi `printValue()`. Nếu gán `code` **sau `super()`**, constructor lớp cha có thể thấy giá trị mặc định `0`.

Tuy nhiên, **gọi phương thức có thể bị override từ constructor vẫn là một thiết kế dễ gây lỗi**. Gán sớm một trường không bảo đảm *mọi* trạng thái của lớp con đã hoàn thiện; các initializer và các trường khác có thể chưa được thiết lập. Hãy ưu tiên thiết kế constructor lớp cha không gọi phương thức override và không phát tán `this` khi đối tượng chưa khởi tạo xong. Khả năng gán trường sớm phục vụ những trường hợp có chủ đích, không thay thế nguyên tắc thiết kế an toàn này.

## 8. Trước Java 25 có thể giải quyết bài toán thế nào?

Trên **Java 21 LTS hoặc bản cũ hơn chưa hỗ trợ cú pháp này**, có thể **dùng static helper** trong biểu thức đối số của `super(...)`:

```java
import java.util.Locale;
import java.util.Objects;

class Identity {
    Identity(String id) { }
}

final class LegacyCompatibleMember extends Identity {
    LegacyCompatibleMember(String raw) {
        super(validateAndNormalize(raw));
    }

    private static String validateAndNormalize(String raw) {
        String id = Objects.requireNonNull(raw, "raw")
                .strip().toUpperCase(Locale.ROOT);

        if (!id.matches("[A-Z]{2}-[0-9]{3}")) {
            throw new IllegalArgumentException("invalid id: " + id);
        }
        return id;
    }
}
```

Đoạn ví dụ vẫn hợp lệ trên Java 21; tên `LegacyCompatibleMember` chỉ để minh họa sự khác biệt về **baseline JDK**, **không có nghĩa static helper là API đã lỗi thời**. Nhiều dự án vẫn nên sử dụng factory hoặc static validation helper nếu muốn tái sử dụng logic, chia sẻ kiểm thử hoặc giữ tương thích lâu dài.

| Yêu cầu | Cách thực hiện |
| --- | --- |
| Baseline Java 21, không dùng preview | `super(staticHelper(raw))` hoặc factory trả về giá trị đã kiểm tra. |
| Chạy đúng Java 24 và muốn thử flexible body | Bật `--enable-preview` ở compile và run. |
| Chạy Java 25 LTS hoặc Java 26–27 | Viết prologue trực tiếp; tính năng đã final. |
| Logic kiểm tra được dùng ở nhiều nơi | Giữ static helper hoặc validator dùng chung; prologue có thể gọi helper đó. |
| Cần tạo object với nhiều bước I/O/tương tác ngoài | Cân nhắc factory/service để xử lý bên ngoài constructor. |

**Không nên sửa code đã ổn định chỉ để bỏ một static helper** nếu không có lợi ích rõ ràng. Tính năng mới mang lại quyền tổ chức logic tự nhiên hơn, không làm các cách viết cũ trở thành không hợp lệ.

## 9. Biên dịch, chạy và nâng cấp đúng phiên bản

### 9.1. JDK 24: môi trường preview lịch sử

Đối với ví dụ `ConstructorPreSuperDemo.java`, khi dùng **chính JDK 24**:

```bash
java -version
javac -version
javac --enable-preview --release 24 ConstructorPreSuperDemo.java
java --enable-preview ConstructorPreSuperDemo
```

Phải bật preview ở cả hai giai đoạn vì tính năng trong Java 24 chưa final. `--enable-preview --release 24` chỉ hợp lệ khi trình biên dịch hỗ trợ preview của **phiên bản hiện tại**, tức `javac` JDK 24. Không dùng javac JDK 27 để biên dịch preview của JDK 24 bằng cặp cờ đó.

### 9.2. JDK 25 trở lên: tính năng đã final

Dùng JDK 25, 26 hoặc 27 với target phù hợp:

```bash
javac --release 25 ConstructorPreSuperDemo.java
java ConstructorPreSuperDemo
```

**Không có `--enable-preview`** vì Flexible Constructor Bodies đã là tính năng chuẩn từ JDK 25. Nếu ứng dụng chạy trên JDK 25 thì nên dùng toolchain phù hợp và kiểm thử trên chính runtime triển khai. Khi `javac` là JDK 27, `--release 25` cho phép đặt API/bytecode baseline Java 25 và vẫn dùng tính năng này.

### 9.3. Hai lưu ý về tương thích

1. **Không mang nguyên file `.class` biên dịch bằng preview JDK 24 sang JVM 25/27.** Phần bytecode có preview gắn với phiên bản JDK nguồn; hãy biên dịch lại trên JDK đích và chạy các kiểm thử.
2. **Không thể dùng `--release 21` cho cú pháp câu lệnh trước `super(...)`.** Dù compiler là JDK 25/27, `--release` vẫn giới hạn ngôn ngữ và thư viện theo bản đích; nếu muốn hỗ trợ Java 21 thì dùng helper/factory như mục 8.

Với dự án Maven/Gradle/IDE/CI, đặt toolchain và target rõ ràng. Nếu đang nâng từ Java 24 preview lên JDK 25 LTS, hãy bỏ cờ preview **chỉ khi ứng dụng không còn dùng preview feature khác** (ví dụ Primitive Types in Patterns vẫn preview trong các bản JDK sau). Kiểm tra riêng JVM của test runner và JVM trong container vì chúng có thể khác JVM dùng để biên dịch.

## 10. Lỗi thường gặp

| Biểu hiện hoặc cách hiểu | Nguyên nhân / cách xử lý |
| --- | --- |
| `call to super must be first statement in constructor` trên Java 21 | JDK mục tiêu chưa hỗ trợ flexible body. Đổi sang helper/factory hoặc nâng baseline lên Java 25+. |
| Lỗi preview trên JDK 24 | Chưa thêm `--enable-preview` ở biên dịch/chạy hoặc compiler/runtime không đồng bộ. |
| `cannot reference this before supertype constructor has been called` | Prologue đọc instance field, gọi instance method hoặc làm lộ `this`. Dùng biến cục bộ/static helper; chỉ gán field trực tiếp trong trường hợp được phép. |
| Lỗi khi gán trường có initializer trước `super()` | Field đã có initializer, không thuộc trường hợp được gán sớm; chuyển phép gán về epilogue hoặc thiết kế lại. |
| Đặt `super(...)` trong `if` | Constructor invocation phải nằm trực tiếp trong thân constructor; tính trước đối số rồi gọi một lần. |
| Gọi cả `this(...)` và `super(...)` | Mỗi constructor chỉ có tối đa một lời gọi constructor; constructor được `this(...)` gọi sẽ tiếp tục chuỗi khởi tạo. |
| Kiểm tra sau `super(...)` mà vẫn gọi là “fail fast” | Lớp cha đã chạy. Chuyển kiểm tra bắt buộc lên prologue nếu cần từ chối trước khi ủy quyền. |
| Tưởng mọi trường lớp con đã sẵn sàng ngay khi gán một trường sớm | Các initializer/trường khác có thể chưa chạy. Không gọi phương thức override từ constructor cha nếu có thể tránh. |
| `UnsupportedClassVersionError` khi nâng runtime | Bytecode build từ JDK/preview không phù hợp runtime. Biên dịch lại trên JDK đích, thống nhất flags và `--release`. |
| Tưởng `throw` trong prologue là rollback transaction | Nó dừng constructor kế tiếp; không tự động hoàn tác hiệu ứng từ code đã chạy trước `throw` hoặc trước khi gọi `new`. |

## 11. Tình huống thực tế, kiểm thử và bài tập

### 11.1. Checklist kiểm thử

Với constructor kiểm tra/chuẩn hóa đầu vào trước `super(...)`, nên có các trường hợp sau:

| Kiểm thử | Đầu vào | Kết quả kỳ vọng |
| --- | --- | --- |
| Dữ liệu hợp lệ | `" ab-104 "`, `" vi-VN "` | Lớp cha nhận `"AB-104"`; lớp con lưu `"vi-VN"`. |
| ID rỗng | `"   "` | Ném `IllegalArgumentException` trong prologue; không in dòng `Base accepted`. |
| ID sai định dạng | `"ABC-1234"` | Từ chối trước khi chạy constructor cha. |
| `null` | `rawId == null` | `NullPointerException` từ `Objects.requireNonNull`, không gọi lớp cha. |
| Nhãn ngôn ngữ rỗng | `"   "` | Từ chối trước `super(...)`. |
| Chuẩn hóa locale | Chạy với locale mặc định khác nhau | Kết quả mã ASCII không đổi nhờ `Locale.ROOT`. |
| Giá trị miền số | `kib = -1`, `kib = Long.MAX_VALUE` | Bị từ chối âm hoặc tràn số trước `super(...)`. |
| Tương thích JDK | JDK 24 preview; JDK 25+ final | Compile và run đúng theo phiên bản, không dựa vào bytecode preview cũ. |

Khi cần khẳng định constructor lớp cha **không được gọi** lúc validation thất bại, nên tạo một superclass giả có counter/log có thể quan sát được trong bài kiểm thử, nhưng tránh dựa vào việc ghi log như cơ chế đảm bảo atomicity.

### 11.2. Bài tập áp dụng

1. Thay mẫu mã `[A-Z]{2}-[0-9]{3}` bằng chính sách ID khác; viết kiểm thử cho null, rỗng, chữ thường, chuỗi hợp lệ và chuỗi sai định dạng.
2. Sửa `KibBudget` để chấp nhận kilobytes và bytes, nhưng ném lỗi nếu kết quả âm hoặc vượt `long`; kiểm chứng không có `ByteBudget` được khởi tạo khi lỗi.
3. Thêm overload cho `Member` dùng `this(...)`. Ở overload mới, tính giá trị mặc định của nhãn ngôn ngữ rồi ủy quyền sang constructor chính.
4. Tạo lớp con có field `final` không có initializer; gán field ở prologue trước `super()`, rồi thử đọc field ở prologue để quan sát lỗi compile.
5. Viết phiên bản Java 21 dùng `static` helper cho cùng chính sách validate/normalize, so sánh hành vi với bản Java 25.
6. Nếu dùng JDK 24 vì yêu cầu học tập, biên dịch và chạy bằng preview; sau đó build lại trên JDK 25/27 không bật preview và chạy lại bảng test.

## 12. Tài liệu gốc và ghi nhớ

- [OpenJDK JEP 492 — Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492): trạng thái tính năng khi Java 24 phát hành.
- [Oracle — JDK 24 Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/24/language/flexible-constructor-bodies.html): mô tả preview, prologue và ví dụ.
- [OpenJDK JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): chốt ngôn ngữ ở JDK 25.
- [Oracle — JDK 25 Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html): hướng dẫn chính thức và những giới hạn early construction context.
- [Oracle — JDK 27 Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html): mô tả vẫn áp dụng trên JDK hiện hành.
- [Java Language Specification, Java SE 25 — `8.8.7 Constructor Body](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7): quy tắc prologue, epilogue, constructor invocation.
- [Oracle — Java 25 Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): trạng thái final của JEP 513.

**Ghi nhớ:** Từ **JDK 25**, bạn có thể **kiểm tra, biến đổi và chuẩn bị tham số trực tiếp trước `super(...)` hoặc `this(...)`** mà không cần preview. Prologue được phép làm việc với tham số, biến cục bộ và phép gán trường trực tiếp có điều kiện; nó **không được truy cập instance đang khởi tạo như một đối tượng đã hoàn tất**. Với JDK 24, cùng cú pháp là **preview JEP 492**; với Java 21 và thấp hơn, vẫn có thể giải quyết bằng `static` helper hoặc factory.
