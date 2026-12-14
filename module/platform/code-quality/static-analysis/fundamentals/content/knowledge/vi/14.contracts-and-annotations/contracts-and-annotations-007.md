# Kế thừa, override và tính tương thích hợp đồng

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **hợp đồng của phương thức** (*method contract*) với **chữ ký phương thức** và những điều Java compiler kiểm tra khi `override`.
- Phát biểu nguyên tắc thay thế Liskov (*Liskov Substitution Principle – LSP*) bằng quy tắc **không tăng yêu cầu đầu vào, không giảm bảo đảm đầu ra**.
- Phân tích tương thích **precondition**, **postcondition**, **bất biến đối tượng**, **ngoại lệ** và **tác dụng phụ/trường được sửa** khi lớp con ghi đè phương thức.
- Dùng annotation về nullness để nhận biết override hợp lệ về hành vi: tham số nullable/non-null và giá trị trả về nullable/non-null.
- Phân biệt `@Override`, **overload**, **override**, **static method hiding**, **covariant return type**, và giới hạn của `@Inherited`.
- Truy vết một cảnh báo Java qua **kiểu tĩnh**, **đối tượng runtime**, **dynamic dispatch** và **method summary**, từ đó phân loại false positive, false negative.
- Đánh giá những giả định về annotation và hợp đồng khi đưa phân tích mã nguồn/bytecode vào IDE, build và CI.

Đây là bài thuộc chương **Hợp đồng và annotation** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun nghiên cứu phân tích tĩnh mã nguồn và bytecode Java qua CFG, luồng dữ liệu, diễn giải trừu tượng, quy tắc phát hiện lỗi/nguy cơ bảo mật, cách đọc false positive và tích hợp công cụ vào quy trình phát triển. Trong chương này, một lời hứa về cách phương thức hành xử phải được xét **ngay cả khi runtime chọn một implementation khác với kiểu khai báo ở caller**.

> **Câu hỏi trung tâm:** Nếu caller được viết đúng theo hợp đồng của lớp cha/interface, liệu việc thay đối tượng bằng lớp con có làm caller thất bại hoặc nhận kết quả ngoài cam kết không?

## 1. Hợp đồng khác chữ ký phương thức ra sao?

Xét interface:

```java
interface DisplayName {
    String format(String raw);
}
```

Chữ ký và kiểu Java cho biết tên phương thức, tham số `String` và kiểu trả về `String`. Nhưng nó **không tự nói**:

- `raw` có được phép là `null` hay không;
- kết quả có bao giờ là `null` không;
- phương thức có thể ném ngoại lệ nào trên đầu vào được phép;
- có sửa dữ liệu bên ngoài hoặc ghi log không;
- kết quả cần thỏa quy tắc nghiệp vụ nào.

**Hợp đồng phương thức** mô tả nghĩa vụ và bảo đảm bổ sung, thường ở dạng:

| Thành phần | Trước/sau lời gọi | Ví dụ |
|---|---|---|
| **Precondition** (tiền điều kiện) | Caller phải thỏa gì để callee có nghĩa vụ làm đúng? | `raw` có thể `null`; hoặc phải khác `null` |
| **Postcondition** (hậu điều kiện) | Sau khi hoàn tất bình thường, callee bảo đảm gì? | Kết quả luôn non-null |
| **Exceptional behavior** | Khi nào được ném ngoại lệ? | Không ném NPE cho đầu vào được hợp đồng cho phép |
| **Frame condition / effects** | Những dữ liệu nào có thể bị sửa hoặc tác động? | Không thay đổi danh sách đầu vào |
| **Class invariant** | Những thuộc tính nào của đối tượng phải được duy trì? | `balance >= 0` sau thao tác hợp lệ |

Hợp đồng có thể nằm trong đặc tả, Javadoc, annotation, mã kiểm tra đầu vào, kiểu giàu thông tin, hoặc summary mà công cụ phân tích sử dụng. **Không phải mọi hợp đồng được Java compiler thực thi**.

Ví dụ một hợp đồng được nêu bằng Javadoc:

```java
interface DisplayName {
    /**
     * Chấp nhận raw == null.
     * Trả một chuỗi khác null cho mọi đầu vào được phép.
     */
    String format(String raw);
}
```

Trong hợp đồng này, `format(null)` là lời gọi **hợp lệ**, và caller được quyền sử dụng kết quả như non-null nếu implementation tuân thủ hợp đồng.

## 2. Quy tắc thay thế Liskov: điều mà override phải giữ

Giả sử `Base` có phương thức `f` và `Derived` ghi đè `f`. Một đối tượng `Derived` có thể được đưa tới nơi chỉ biết kiểu `Base`:

```java
Base value = new Derived();
value.f(...);
```

Runtime gọi implementation của `Derived` khi đây là lời gọi instance có thể override. Vì thế hợp đồng `Derived.f` cần tương thích với những gì **caller của `Base.f` được phép tin**.

Đặt:

- `Pre_B(x)`: đầu vào `x` được phép theo hợp đồng lớp cha.
- `Pre_D(x)`: đầu vào `x` được phép theo hợp đồng lớp con.
- `Post_B(x,r)`: bảo đảm kết quả bình thường `r` của lớp cha.
- `Post_D(x,r)`: bảo đảm kết quả của lớp con.

Quy tắc thay thế cơ bản:

\[
\boxed{Pre_B(x)\Longrightarrow Pre_D(x)}
\]

\[
\boxed{Post_D(x,r)\Longrightarrow Post_B(x,r)}
\quad\text{cho các đầu vào mà hợp đồng lớp cha cho phép.}
\]

Nói cách khác:

- **Không được tăng tiền điều kiện:** nếu caller của `Base` được phép gửi `x`, `Derived` cũng phải xử lý `x` đúng theo cam kết.
- **Không được giảm hậu điều kiện:** những gì `Derived` bảo đảm phải đủ để giữ mọi lời hứa của `Base`.

Lớp con **có thể nhận thêm đầu vào** so với lớp cha, hoặc **trả kết quả với bảo đảm mạnh hơn**, miễn không phá nghĩa vụ đối với caller cũ.

### Minh họa bằng tập hợp

Nếu `D_B` và `D_D` là tập đầu vào được chấp nhận:

\[
D_B\subseteq D_D.
\]

Nếu `R_B(x)` và `R_D(x)` là tập kết quả/hành vi mà hợp đồng cho phép trên một đầu vào hợp lệ `x`, mô hình refinement lý tưởng:

\[
R_D(x)\subseteq R_B(x),\qquad x\in D_B.
\]

Tập hành vi ở đây có thể bao gồm **giá trị trả về, ngoại lệ cho phép, tác dụng phụ và những thay đổi trạng thái quan sát được**. Khi dùng hình thức này, phải định nghĩa rõ quan sát nào thuộc phạm vi hợp đồng; không nên chỉ dựa vào kiểu trả về.

## 3. Java compiler kiểm tra điều gì khi override?

Một số quy tắc là **quy tắc ngôn ngữ Java**, có lỗi biên dịch nếu vi phạm:

| Quy tắc Java | Ví dụ/ý nghĩa |
|---|---|
| Method instance có chữ ký tương ứng mới override | Đổi kiểu tham số `String` thành `Object` thường tạo overload, không phải override |
| Kiểu trả về phải tương thích theo quy tắc return-type substitutability | Có thể trả kiểu tham chiếu hẹp hơn (*covariant return*) |
| Không giảm mức truy cập | Không thể override phương thức `public` bằng `protected` |
| `final` instance method không được override | `final` ngăn implementation con thay thế |
| Checked exception trong override bị giới hạn | Không được khai báo checked exception mới/rộng hơn mà phương thức cha không cho phép |
| `static` không được override như instance method | Phương thức static có thể bị *hide* theo quy tắc khác |
| `private` không được override theo nghĩa dispatch | Nó không phải phương thức kế thừa để ghi đè |
| `@Override` hỗ trợ phát hiện không override thật | Compiler kiểm tra annotation này theo quy tắc ngôn ngữ |

Ví dụ **covariant return** hợp lệ:

```java
class BaseReader {
    CharSequence read() {
        return "base";
    }
}

class TextReader extends BaseReader {
    @Override
    String read() {
        return "text";
    }
}
```

`String` là subtype của `CharSequence`; Java cho phép kiểu trả về hẹp hơn. Tuy nhiên **kiểu `String` vẫn cho phép `null` ở runtime**: covariant return không tự tạo hậu điều kiện non-null.

### `@Override` không chứng minh hợp đồng hành vi

```java
interface NameSource {
    // Hợp đồng bằng văn bản: trả chuỗi không null.
    String name();
}

final class BrokenNameSource implements NameSource {
    @Override
    public String name() {
        return null;
    }
}
```

Đoạn này **hợp lệ về mặt kiểu và chữ ký**: `@Override` không kiểm tra Javadoc “không null”. Nhưng caller:

```java
static int nameLength(NameSource source) {
    return source.name().length();
}
```

có thể nhận `BrokenNameSource` và gặp `NullPointerException`. Một công cụ kiểm tra hợp đồng/nullness có thể báo **vi phạm hậu điều kiện**, dù compiler chấp nhận override.

## 4. Override, overload và static hiding không phải một

**Override** dùng cùng chữ ký tương ứng để thay implementation instance tại runtime:

```java
class Parent {
    String handle(CharSequence value) {
        return "parent";
    }
}

class Child extends Parent {
    @Override
    String handle(CharSequence value) {
        return "child";
    }

    String handle(String value) {
        return "overload";
    }
}
```

Ở đây có hai điều khác nhau:

- `Child.handle(CharSequence)` **override** phương thức cha.
- `Child.handle(String)` **overload** vì tập kiểu tham số khác.

Với:

```java
Parent p = new Child();
String result = p.handle("hello"); // "child"
```

Compiler chọn chữ ký `handle(CharSequence)` theo **kiểu tĩnh `Parent`**; sau đó dynamic dispatch gọi implementation override trong `Child`. Overload `handle(String)` không được chọn chỉ vì đối tượng runtime là `Child`.

### Phương thức `static`

```java
class ParentStatic {
    static String id() {
        return "parent";
    }
}

class ChildStatic extends ParentStatic {
    static String id() {
        return "child";
    }
}

ParentStatic p = new ChildStatic();
String text = p.id(); // "parent" (cú pháp qua instance không được khuyến nghị).
```

Phương thức static được giải quyết theo **kiểu compile-time** của biểu thức/định danh; không có dispatch instance như override. Trong mã thực nên gọi `ParentStatic.id()` hoặc `ChildStatic.id()` cho rõ ràng.

**Liên quan phân tích tĩnh:** call graph phải phân biệt đích gọi tĩnh và đích gọi động. Gộp nhầm overload, static hiding với override có thể tạo đường gọi giả hoặc bỏ sót callee thật.

## 5. Vi phạm tiền điều kiện: lớp con đòi hỏi nhiều hơn

Xem interface cho phép `null`:

```java
interface Formatter {
    /** raw có thể null; kết quả phải non-null. */
    String format(String raw);
}

final class StrictFormatter implements Formatter {
    @Override
    public String format(String raw) {
        return raw.trim(); // NPE nếu raw == null.
    }
}
```

Caller chỉ biết `Formatter`, nên lời gọi:

```java
static int consumer(Formatter formatter) {
    return formatter.format(null).length();
}
```

được **hợp đồng interface** cho phép. Nhưng với `new StrictFormatter()`, `raw.trim()` gây NPE. Implementation đã **lén đặt thêm tiền điều kiện `raw != null`**, trái quy tắc thay thế.

Mô hình:

\[
Pre_{\mathrm{Formatter}}(raw)=\mathrm{true},
\]

\[
Pre_{\mathrm{Strict}}(raw)=(raw\ne null).
\]

Khi `raw=null`, `Pre_{\mathrm{Formatter}}` đúng nhưng `Pre_{\mathrm{Strict}}` sai, nên `Pre_B\Rightarrow Pre_D` **không thỏa**.

### Một implementation tương thích

```java
final class SafeFormatter implements Formatter {
    @Override
    public String format(String raw) {
        return raw == null ? "(unknown)" : raw.trim();
    }
}
```

Implementation này nhận được cả `null`, trả non-null. **Chính sách `"(unknown)"` chỉ là lựa chọn minh họa**; trong ứng dụng thật cần đúng hợp đồng nghiệp vụ đã công bố.

### Đảo chiều: lớp con có thể chấp nhận nhiều hơn

Nếu hợp đồng cha chỉ yêu cầu `raw != null`, một implementation con có thể **xử lý thêm `null`** mà không làm hỏng caller tuân thủ hợp đồng cũ. Đó là **làm yếu tiền điều kiện**, không phải vi phạm.

## 6. Vi phạm hậu điều kiện: lớp con bảo đảm ít hơn

Hợp đồng base:

```java
interface MessageProvider {
    /** Bảo đảm trả chuỗi khác null khi kết thúc bình thường. */
    String message();
}

final class IncompleteProvider implements MessageProvider {
    @Override
    public String message() {
        return null; // Phá hậu điều kiện của interface.
    }
}
```

Với caller:

```java
static int messageSize(MessageProvider provider) {
    return provider.message().length();
}
```

lỗi sẽ xảy ra nếu implementation là `IncompleteProvider`. Trường hợp này khác phần 5:

- **Precondition**: caller không truyền đầu vào bất hợp lệ.
- **Postcondition**: callee đã trả một kết quả **không đúng bảo đảm**.

Về logic:

\[
Post_B(result)=(result\ne null),
\]

\[
Post_D(result)=\mathrm{true}
\quad\text{(nếu implementation không bảo đảm gì về nullness).}
\]

Khi `result=null`, `Post_D` có thể đúng nhưng `Post_B` sai. Vì vậy không có hàm ý `Post_D\Rightarrow Post_B`.

### Làm mạnh hậu điều kiện là được phép

Nếu base chỉ hứa “kết quả **có thể null**”, lớp con trả **luôn non-null** là một bảo đảm mạnh hơn. Nó không làm caller cũ mất quyền lợi; caller chỉ có thêm thông tin nếu công cụ nhận ra implementation cụ thể.

## 7. Nullability annotation: bảng phương sai của hợp đồng

Giả sử một hệ thống annotation hiểu:

- `@Nullable T`: giá trị được phép `null` hoặc non-null.
- `@NonNull T`: giá trị phải non-null theo hợp đồng.

Tên annotation và cách triển khai **không thống nhất giữa tất cả thư viện/công cụ**. `@NonNull`, `@NotNull`, `@Nullable` hoặc các mặc định của package/module có thể có ngữ nghĩa chi tiết khác nhau. Bảng dưới đây nói về **hợp đồng nullness khái niệm**, không khẳng định Java compiler mặc định thực thi các annotation này.

| Vị trí | Hợp đồng cha | Hợp đồng con | Tương thích theo LSP? | Lý do |
|---|---|---|---|---|
| Tham số | Nullable | NonNull | **Không** | Con từ chối `null` mà caller cha được phép gửi |
| Tham số | NonNull | Nullable | **Có**, về nullness | Con nhận thêm đầu vào |
| Tham số | Nullable | Nullable | **Có** | Giữ nguyên tập đầu vào |
| Tham số | NonNull | NonNull | **Có** | Giữ nguyên tập đầu vào |
| Trả về | NonNull | Nullable | **Không** | Con có thể trả `null` trái bảo đảm cha |
| Trả về | Nullable | NonNull | **Có**, về nullness | Con bảo đảm nhiều hơn |
| Trả về | Nullable | Nullable | **Có** | Giữ nguyên bảo đảm |
| Trả về | NonNull | NonNull | **Có** | Giữ nguyên bảo đảm |

Đây là lý do nhiều **nullness contract checker** xem yêu cầu trên tham số theo hướng **contravariant** và bảo đảm trên kết quả theo hướng **covariant**.

**Lưu ý:** Các kiểu tham số trong cú pháp override Java vẫn phải thỏa quy tắc chữ ký của Java. “Contravariant về nullability contract” **không** có nghĩa Java cho phép tùy ý đổi tham số `String` thành `Object` rồi gọi đó là override.

### Ví dụ annotation đầy đủ nhưng chỉ minh họa

Đoạn sau khai báo hai annotation riêng để mã Java có thể biên dịch:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target({ElementType.TYPE_USE, ElementType.METHOD, ElementType.PARAMETER})
@Retention(RetentionPolicy.CLASS)
@interface NonNull {}

@Target({ElementType.TYPE_USE, ElementType.METHOD, ElementType.PARAMETER})
@Retention(RetentionPolicy.CLASS)
@interface Nullable {}

interface LabelMaker {
    @NonNull String make(@Nullable String input);
}

final class DefaultLabelMaker implements LabelMaker {
    @Override
    @NonNull
    public String make(@Nullable String input) {
        return input == null ? "UNKNOWN" : input.strip();
    }
}
```

Ví dụ dùng Java 11+ do có `String.strip()`. Hai annotation trên **không tự có ngữ nghĩa kiểm tra nullness**: Java compiler chỉ ghi nhận chúng theo cơ chế annotation; để công cụ tĩnh áp dụng bảng LSP, công cụ phải **hỗ trợ hoặc được cấu hình hiểu những annotation này**. Trong dự án thật, hãy chọn một hệ annotation mà công cụ kiểm tra của dự án nhận diện.

### Đừng nhầm việc có annotation với kiểm tra lúc chạy

```java
@NonNull String value = null;
```

Nếu chỉ dùng annotation tùy biến như trên, dòng này **không tự động ném ngoại lệ hay bị Java compiler từ chối**. Một checker được cấu hình có thể phát cảnh báo/lỗi phân tích. Muốn thực thi điều kiện runtime, phải có kiểm tra tương ứng, ví dụ `java.util.Objects.requireNonNull(value)`.

## 8. Thay đổi hợp đồng ngoại lệ: Java kiểm tra được đến đâu?

Một lớp con không nên gây **kết quả ngoại lệ mới** trên các đầu vào mà caller cha được quyền coi là hợp lệ, nếu điều đó vi phạm hợp đồng quan sát được.

Ví dụ:

```java
interface PriceRule {
    /** amount >= 0 là hợp lệ, không ném ngoại lệ vì amount == 0. */
    int apply(int amount);
}

final class BrokenRule implements PriceRule {
    @Override
    public int apply(int amount) {
        if (amount == 0) {
            throw new IllegalArgumentException("zero");
        }
        return amount / 2;
    }
}
```

Java **cho phép** ví dụ này vì `IllegalArgumentException` là *unchecked exception*. Nhưng nếu `0` là đầu vào hợp lệ theo interface và caller được bảo đảm có kết quả bình thường, implementation đã **siết precondition và phá hợp đồng ngoại lệ**.

### Checked exception là một phần được compiler kiểm tra

```java
import java.io.IOException;
import java.io.FileNotFoundException;

class BaseLoader {
    String load() throws IOException {
        return "data";
    }
}

class ChildLoader extends BaseLoader {
    @Override
    String load() throws FileNotFoundException {
        return "cached";
    }
}
```

Override được khai báo `FileNotFoundException` là checked exception **hẹp hơn** `IOException`, nên hợp lệ. Nếu lớp con muốn khai báo một checked exception **mới không phải subtype tương thích** với khai báo của phương thức cha, Java compiler thường từ chối.

Ngược lại, compiler **không chặn mọi unchecked exception** mà implementation có thể ném. Không nên coi quy tắc `throws` là một chứng minh rằng **mọi thực thi bình thường đều hoàn tất** hoặc không thể có `NullPointerException`.

### Hợp đồng có thể cho phép một số ngoại lệ

Một API có thể cam kết “đầu vào không hợp lệ sẽ ném `IllegalArgumentException`”; implementation con được phép tuân theo cam kết đó. Đánh giá LSP phải xét **đầu vào nào hợp lệ**, **ngoại lệ nào được phép** và **điều gì được bảo đảm ở đường hoàn tất bình thường**, không phải chỉ đếm số câu lệnh `throw`.

## 9. Bất biến lớp: lớp con không được làm hỏng điều lớp cha bảo đảm

**Class invariant** là tính chất của trạng thái đối tượng cần được duy trì tại những thời điểm mà hợp đồng yêu cầu, thường sau khi tạo xong đối tượng và tại ranh giới các phương thức công khai thích hợp.

Ví dụ:

```java
class Account {
    protected int balance;

    Account(int opening) {
        if (opening < 0) {
            throw new IllegalArgumentException("negative");
        }
        balance = opening;
    }

    int balance() {
        return balance;
    }
}

class MutableAccount extends Account {
    MutableAccount(int opening) {
        super(opening);
    }

    void forceDebt() {
        balance = -10;
    }
}
```

Giả sử hợp đồng của `Account` khẳng định **`balance >= 0` tại mọi điểm quan sát công khai thích hợp**. `MutableAccount.forceDebt()` phá vỡ bất biến ấy. Một caller nhận `Account` có thể dùng `balance()` và dựa vào giá trị không âm; với `MutableAccount` sau `forceDebt()`, điều đó không còn đúng.

Theo logic, một bất biến mạnh hơn của lớp con nên kéo theo bất biến cha:

\[
Inv_D(s)\Longrightarrow Inv_B(s).
\]

Nhưng **chỉ có hàm ý chưa đủ**: constructor và những thao tác được phép của lớp con cũng phải **duy trì** bất biến khi kết thúc theo hợp đồng. Một lớp con không được thêm một phương thức công khai cho phép caller phá invariant của base rồi vẫn tuyên bố mọi đối tượng subtype thỏa base invariant.

### Bất biến và tính đóng gói

- Nếu có thể, để trường ở `private` và cung cấp phương thức duy trì invariant.
- Hạn chế công khai tham chiếu đến cấu trúc dữ liệu nội bộ có thể thay đổi.
- Không gọi phương thức có thể override từ constructor khi trạng thái đối tượng chưa sẵn sàng, trừ khi thiết kế đã kiểm soát rủi ro.
- Với concurrent code, cần xác định invariant có được giữ **tại mọi thời điểm**, hay chỉ tại điểm đồng bộ/hợp đồng.

Trong Java, `final` trên **tham chiếu trường** không làm đối tượng được trỏ tới trở thành bất biến; một checker cần phân biệt hai điều ấy.

## 10. Frame condition và side effect: giá trị trả về đúng vẫn chưa đủ

Xét hợp đồng:

```java
interface Normalizer {
    /**
     * Không thay đổi nội dung của danh sách đầu vào.
     * Trả bản sao đã làm sạch.
     */
    java.util.List<String> normalize(java.util.List<String> input);
}
```

Một implementation vi phạm:

```java
final class InPlaceNormalizer implements Normalizer {
    @Override
    public java.util.List<String> normalize(
            java.util.List<String> input) {
        input.replaceAll(String::trim);
        return input;
    }
}
```

Với một danh sách **có thể sửa**, kết quả trả về có thể chứa đúng chuỗi đã trim. Tuy nhiên callee đã **sửa dữ liệu mà caller vẫn nắm tham chiếu**, trái cam kết “không thay đổi danh sách đầu vào”. Nếu danh sách không sửa được, `replaceAll` có thể ném ngoại lệ nữa.

Một implementation tương thích với hợp đồng cụ thể:

```java
final class CopyingNormalizer implements Normalizer {
    @Override
    public java.util.List<String> normalize(
            java.util.List<String> input) {
        java.util.List<String> result = new java.util.ArrayList<>();
        for (String value : input) {
            result.add(value.trim());
        }
        return result;
    }
}
```

Hai bản này giả định **`input` và các phần tử khác null** theo hợp đồng bổ sung; nếu đầu vào được phép chứa `null`, cả hai cần xử lý phù hợp. Điểm cần học là **tác dụng phụ phải được xem là một phần hợp đồng**, không chỉ nội dung kết quả.

### Frame condition dưới dạng tập vị trí được sửa

Nếu `Mod_B` là tập vị trí bộ nhớ cha **cho phép** cập nhật và `Mod_D` là những vị trí con có thể sửa, một điều kiện tương thích đơn giản là:

\[
Mod_D\subseteq Mod_B.
\]

Ví dụ base hứa không sửa `input` nên tập vị trí được phép sửa ở đối tượng đó là rỗng; lớp con tự ý sửa `input` đã mở rộng hiệu ứng vượt hợp đồng.

Trong thực tế có thể cần logic tách quyền sở hữu, hiệu ứng quan sát được, alias và heap. Một `@Pure` hoặc `@SideEffectFree` nếu được tool hỗ trợ là **cam kết cần kiểm tra**, không phải phép màu tự làm method thuần.

## 11. Bài toán tổng hợp: một override vi phạm nhiều lớp hợp đồng

Hợp đồng:

```java
interface DiscountPolicy {
    /**
     * Tiền điều kiện: amount >= 0.
     * Hậu điều kiện: 0 <= result && result <= amount.
     * Không ném ngoại lệ cho mọi amount hợp lệ.
     */
    int apply(int amount);
}
```

Implementation sai:

```java
final class WrongDiscount implements DiscountPolicy {
    @Override
    public int apply(int amount) {
        if (amount == 0) {
            throw new IllegalArgumentException("must be positive");
        }
        return amount + 1;
    }
}
```

Với `amount == 0`:

- Đầu vào **hợp lệ** theo interface.
- Lớp con lại ném ngoại lệ ⇒ **tăng tiền điều kiện/vi phạm hợp đồng ngoại lệ**.

Với `amount == 10`:

- Implementation trả `11`.
- Hậu điều kiện đòi `0 <= result <= 10` ⇒ **vi phạm hậu điều kiện**.

Với `amount == Integer.MAX_VALUE`:

- Phép `amount + 1` tràn về `Integer.MIN_VALUE` trong Java.
- Kết quả âm, cũng vi phạm hậu điều kiện; một analyzer dùng số nguyên toán học không mô hình overflow có thể kết luận sai về chi tiết đường đi.

### Một implementation tương thích

```java
final class HalfDiscount implements DiscountPolicy {
    @Override
    public int apply(int amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("negative");
        }
        return amount / 2;
    }
}
```

Mọi `amount >= 0` là đầu vào hợp lệ đều nhận kết quả nằm trong `[0,amount]`. Với `amount < 0`, hợp đồng base không bắt buộc một kết quả cụ thể nên implementation có thể từ chối, trừ khi có cam kết bổ sung. Phép chia `amount / 2` ở đây không tạo overflow và không chia cho 0.

### Bảng quyết định

| Tình huống | Hợp đồng base | `WrongDiscount` | `HalfDiscount` |
|---|---|---|---|
| `amount = 0` | Phải hoàn tất bình thường, trả 0 | Ném ngoại lệ, **sai** | Trả 0, **đúng** |
| `amount = 10` | Kết quả trong [0,10] | Trả 11, **sai** | Trả 5, **đúng** |
| `amount = MAX_INT` | Kết quả trong [0,MAX_INT] | Tràn thành âm, **sai** | Trả MAX_INT/2, **đúng** |
| `amount = -1` | Ngoài miền đầu vào base | Kết quả không dùng để xác minh LSP từ hợp đồng này | Có thể ném theo lựa chọn riêng |

Đây là ví dụ điển hình tại sao một quy tắc chỉ kiểm tra `@Override`/kiểu trả về **không đủ** để kiểm tra **behavioral subtyping**.

## 12. Annotation inheritance trong Java không đồng nghĩa kế thừa hợp đồng

Java có một annotation meta tên `@Inherited`, nhưng phạm vi của nó cụ thể hơn nhiều so với LSP.

Ví dụ minh họa:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface TrackedType {}

@TrackedType
class ParentType {}

class ChildType extends ParentType {}
```

Khi truy vấn annotation ở **lớp** theo quy tắc reflection tương ứng, `ChildType` có thể được xem là thừa hưởng `@TrackedType` từ `ParentType`. Tuy nhiên:

- `@Inherited` áp dụng cho **class declaration**, **không làm method hoặc parameter annotation tự kế thừa theo cơ chế đó**.
- Nó **không có nghĩa** annotation trên interface tự truyền qua lớp implement theo cùng cơ chế.
- `@Retention(RUNTIME)` quyết định metadata annotation có sẵn cho reflection khi chạy; `CLASS`/`SOURCE` có mục đích khác.
- Một static analyzer có thể **tự suy ra hợp đồng override từ base** dù Java reflection không hiển thị annotation method như annotation trực tiếp của method con.

Do đó, cần phân biệt **inheritance của metadata annotation theo Java** với **inheritance của nghĩa vụ hành vi** theo hợp đồng.

### Annotation có thể nằm ở kiểu sử dụng

Với `@Target(TYPE_USE)`, annotation có thể mô tả vị trí kiểu như `List<@NonNull String>`. Nhưng khả năng phân tích ý nghĩa annotation này vẫn phụ thuộc checker hỗ trợ và cấu hình. Không nên giả định mọi `List<String>` là không có phần tử null, hoặc `@NonNull List<String>` đồng nghĩa mọi **phần tử** đều non-null: đây là hai ràng buộc khác nhau.

## 13. Đọc warning của analyzer: caller có kiểu tĩnh nào, callee runtime nào?

Xét:

```java
interface Formatter {
    /** Nhận null; trả non-null. */
    String format(String text);
}

final class UnsafeFormatter implements Formatter {
    @Override
    public String format(String text) {
        return text.trim();
    }
}

final class RequestHandler {
    static int length(Formatter formatter, String input) {
        return formatter.format(input).length();
    }
}
```

Một call graph có thể chứa:

```text
RequestHandler.length
           |
           v
     Formatter.format       <- kiểu tĩnh của lời gọi
           |
     dynamic dispatch
           |
           +----> UnsafeFormatter.format
           |          |
           |      text.trim()
           |          |
           |      nếu text == null -> NPE
           |
           +----> các implementation khác (nếu khả dĩ)
```

Để phát hiện vi phạm:

1. **Nhìn hợp đồng của `Formatter.format`**: `input=null` hợp lệ và kết quả non-null.
2. **Giải call graph**: `UnsafeFormatter` có phải một implementation runtime có thể tới không?
3. **Truyền trạng thái vào callee**: khi `input=null`, `text=null` ở entry của override.
4. **Phân tích thân hàm**: `text.trim()` gây NPE.
5. **So sánh hợp đồng**: con không chấp nhận đầu vào base cho phép.

Nếu công cụ chỉ xem `RequestHandler.length` và **tin mặc định mọi implementation thực sự tuân hợp đồng**, nó có thể bỏ sót lỗi trong implementation vi phạm. Nếu công cụ coi mọi implementation đều có thể trả `null` mà không dùng hợp đồng đáng tin, nó có thể báo dư ở caller đã kiểm tra đúng.

### Tuyên bố soundness phải nêu giả định về annotation

Một checker có thể đưa ra bảo đảm có điều kiện: “Nếu mọi method được đánh dấu non-null **thật sự tuân hợp đồng**, những lời gọi theo annotation là an toàn trong phạm vi mô hình”. Đây không phải bảo đảm nếu có lớp hoặc thư viện khác phá cam kết mà checker không kiểm tra.

Phần quan trọng của workflow là **kiểm tra implementation của override**, không chỉ xác nhận caller đã dùng interface đúng.

## 14. False positive và false negative đặc trưng của hợp đồng kế thừa

| Tình huống | Khả năng xảy ra | Giải thích |
|---|---|---|
| Analyzer không giữ guard non-null trước lời gọi | **False positive** | Caller đã loại trừ `null` nhưng mô hình quên điều kiện nhánh |
| Analyzer gộp các implementation, kể cả loại không bao giờ được khởi tạo trong phạm vi closed world đã xác minh | **False positive** | Đường dispatch giả do call graph quá rộng |
| Analyzer giả định tất cả override tuân `@NonNull` dù implementation thực trả null | **False negative** | Bỏ sót đường vi phạm hậu điều kiện |
| Analyzer xem thư viện ngoài `void` call không sửa heap dù thực tế có side effect | **False negative** | Summary không sound đối với frame/effect |
| Analyzer không mô hình unchecked exception mà override mới thêm | **False negative** | Có đường ném ngoại lệ thực bị bỏ qua |
| Analyzer coi annotation không được tool nhận diện là hợp đồng bắt buộc | **Kết luận không có cơ sở** | Metadata tồn tại không đồng nghĩa đã được checker thực thi |
| Analyzer không biết implementation nạp bằng reflection/plugin | **False negative hoặc incomplete** | Phạm vi open/closed world và entry point không phù hợp |

Chú ý **cùng một cảnh báo “possible NPE”** có thể đúng nếu **tồn tại** một implementation khả dĩ gây NPE; một caller khác dùng implementation an toàn không đủ để bác bỏ cảnh báo. Muốn kết luận false positive, cần chứng minh **mọi đường gọi hợp lệ trong phạm vi đã nêu đều an toàn**.

### Trường hợp báo đúng lỗi override nhưng caller chưa chắc bị lỗi

`UnsafeFormatter` phá hợp đồng vì không xử lý `null`. Tuy vậy, một caller chỉ truyền chuỗi non-null có thể chạy an toàn. Hai điều không mâu thuẫn:

- **Implementation vi phạm hợp đồng base** (tồn tại đầu vào base cho phép mà nó xử lý sai).
- **Một lời gọi cụ thể chưa chắc thất bại** nếu đầu vào của lời gọi ấy nằm trong miền mà implementation xử lý được.

Quy tắc phát hiện vi phạm override và quy tắc phát hiện NPE tại một call site **không có cùng tập ca đúng/sai**. Hãy xem rule đang đánh giá **khả năng thay thế tổng quát** hay **đường lỗi cụ thể**.

## 15. Giới hạn của phân tích hợp đồng liên phương thức

Một công cụ phân tích Java có thể dùng:

- **AST hoặc bytecode** để tìm quan hệ override, lời gọi, truy cập trường và exception edge.
- **Call graph** (CHA, RTA, points-to...) để tìm implementation có thể chạy.
- **Method summary** để mô tả precondition, postcondition, exceptional outcome và side effect.
- **Abstract interpretation / data-flow** để xác minh nullness, khoảng số, taint hoặc trạng thái đối tượng.
- **Symbolic execution** để dựng phản ví dụ như `formatter.format(null)`.
- **Thông tin annotation** và cấu hình mặc định theo package/class để cung cấp hợp đồng khai báo.

Những nguồn giới hạn:

| Giới hạn | Hệ quả thực tế |
|---|---|
| Classpath thiếu hoặc bytecode phiên bản cũ | Thiếu implementation; kế thừa hợp đồng có thể bị hiểu sai |
| Reflection, dynamic proxy, method handle, plugin | Dynamic dispatch có thể không bao quát mọi đích |
| Generic, bridge method, overload | Cần phân giải đúng chữ ký và dispatch sau type erasure |
| Nullness annotation thuộc nhiều hệ khác nhau | Tool có thể không hiểu hoặc diễn giải không đồng nhất |
| Heap/alias, object escape | Một callee có thể sửa trạng thái mà caller không thấy |
| Recursion, nhiều caller/context | Summary quá rộng, giảm độ chính xác |
| Exception và concurrency | Hành vi ngoài đường hoàn tất bình thường bị bỏ qua |
| Bất biến nghiệp vụ không được khai báo | Tool không thể tự biết mọi kỳ vọng của domain |

### Generic và compiler-generated bridge

Java compiler có thể tạo **bridge method** để bảo đảm dispatch khi generic và covariant return gặp type erasure. Một analyzer bytecode không nên coi bridge như một implementation nghiệp vụ độc lập dẫn tới lỗi mới, cũng không được bỏ qua đường dispatch thật. Nhưng chi tiết bridge không thay đổi quy tắc căn bản: **override cần giữ hợp đồng observable cho caller qua kiểu base**.

## 16. Hợp đồng trong IDE, build và CI: kiểm tra ở đúng ranh giới

Một quy trình áp dụng thực tế có thể chia ba lớp:

| Nơi chạy | Cần kiểm tra | Lưu ý về bảo đảm |
|---|---|---|
| **IDE** | `@Override`, nullness của tham số/kết quả, tiền điều kiện cục bộ | Có thể chưa resolve đủ implementation và generated source |
| **Build** | Compiler rules, annotation processor/checker đã cấu hình, method signatures | Compiler Java chuẩn không mặc nhiên thực thi hợp đồng nullness tùy biến |
| **PR/CI** | Override thay đổi ở library/interface, caller bị ảnh hưởng, summary/call graph nhiều module | Một thay đổi trong base contract có thể tác động implementation không sửa trong PR |
| **Phân tích sâu** | Toàn bộ implementation, reflection model, side effect, invariant, đường lỗi bảo mật | Chi phí tăng và vẫn chịu các giả định mô hình |

### Ví dụ thay đổi hợp đồng gây hồi quy

Ban đầu interface chỉ cam kết `@Nullable String fetch()`. Sau khi thay thành `@NonNull String fetch()`, các caller có thể bỏ kiểm tra null dựa vào annotation mới.

Nếu một implementation cũ **vẫn có thể trả null**, chỉ sửa annotation ở interface mà **không rà lại override** có thể gây NPE mới. CI nên:

1. Xác định những implementation của phương thức base đã đổi hợp đồng.
2. Kiểm tra lại body/summary của mỗi implementation theo hợp đồng mới.
3. Phân tích caller có thể thay đổi do giả định non-null mới.
4. Dùng test/đường đi để xác nhận những vi phạm quan trọng.

**Chỉ đổi annotation không tự làm mã thực an toàn hơn**. Thậm chí nếu tool tin annotation mới mà không kiểm implementation, thay đổi có thể khiến cảnh báo biến mất trong khi nguy cơ runtime còn nguyên.

### Checklist cho code review override

1. Phương thức thực sự **override** hay chỉ **overload/hide**?
2. Hợp đồng cha cho phép **những đầu vào nào**, kể cả `null` và giá trị biên?
3. Implementation con có **từ chối thêm đầu vào** mà cha cho phép không?
4. Kết quả con có thỏa **mọi hậu điều kiện cha** trên đầu vào hợp lệ không?
5. Có **unchecked exception** mới phá lời hứa hoàn tất bình thường không?
6. Có mở rộng **side effect hoặc quyền sửa heap** vượt frame condition không?
7. Có giữ **invariant của base** ở ranh giới quan sát không?
8. Annotation thuộc hệ nào, công cụ nào **thực sự hiểu và kiểm tra** chúng?
9. Tập implementation runtime có đủ chưa (interface, subclass, plugin, reflection)?
10. Các caller hiện tại có cần được kiểm tra lại khi hợp đồng base đổi không?

## 17. Bài tập tự kiểm tra

Các bài dùng quy tắc LSP và hợp đồng được ghi rõ trong từng câu. Nếu một đoạn dùng annotation, hãy hiểu `@Nullable`/`@NonNull` là **hợp đồng khái niệm**; đừng mặc định compiler Java chuẩn hiểu chúng.

### Bài A — Tham số lớp con chặt hơn

Base cho phép `@Nullable String`. Override chỉ chấp nhận `@NonNull String`. Có tương thích không? Vì sao?

### Bài B — Tham số lớp con rộng hơn

Base chỉ cho phép `@NonNull String`. Override chấp nhận cả `null` và non-null. Việc này có phá LSP về tiền điều kiện không?

### Bài C — Hậu điều kiện

Base hứa `@NonNull String` ở kết quả, override có thể trả `null`. Một lời gọi qua biến kiểu base có thể gặp lỗi gì nếu dùng `.length()`?

### Bài D — Làm mạnh kết quả

Base cho phép kết quả nullable, override luôn trả non-null. Tương thích về nullness không?

### Bài E — `@Override` có đủ không?

```java
interface Message {
    /** Luôn trả String khác null. */
    String text();
}
class BadMessage implements Message {
    @Override
    public String text() {
        return null;
    }
}
```

Hỏi: Java compiler có bắt buộc từ chối phương thức `text()` chỉ vì Javadoc không? Vi phạm nào có thể được static checker phát hiện?

### Bài F — Override hay overload?

```java
class A {
    String parse(CharSequence value) {
        return "A";
    }
}
class B extends A {
    String parse(String value) {
        return "B";
    }
}
```

Hỏi: `B.parse(String)` override hay overload? Với `A x = new B(); x.parse("hi");`, kết quả là gì?

### Bài G — Checked/unchecked exception

Base không khai báo checked exception nhưng hứa không ném ngoại lệ cho `amount == 0`. Override ném `IllegalArgumentException` khi `amount == 0`. Java có cho biên dịch không? LSP thì sao?

### Bài H — Bất biến

`Account` cam kết số dư không âm sau mọi thao tác công khai. Subclass thêm `forceDebt()` đặt số dư `-10`. Có tương thích theo hợp đồng không?

### Bài I — Frame condition

Base hứa không sửa `List<String> input`. Override dùng `input.replaceAll(...)` rồi trả chính `input`. Kết quả chứa chuỗi đúng có đủ để coi override tương thích không?

### Bài J — Đọc cảnh báo có tính ngữ cảnh

Một implementation override không xử lý `null` mặc dù base cho phép. Nhưng một caller cụ thể chỉ truyền chuỗi hằng `"OK"`. Rule **“override phá hợp đồng”** và rule **“caller này gây NPE”** có nhất thiết cùng kết luận không?

### Bài K — `@Inherited`

Nếu đánh dấu một annotation khai báo trên **class** bằng `@Inherited`, nó có tự khiến mọi annotation đặt trên **method** của lớp cha xuất hiện như annotation trực tiếp trên method override qua Java reflection không?

### Bài L — Thay đổi interface trong CI

Một interface từ kết quả nullable chuyển sang cam kết non-null. Tại sao quét chỉ dòng interface vừa sửa là chưa đủ để đánh giá an toàn?

### Đáp án và giải thích

| Bài | Đáp án |
|---|---|
| **A** | **Không**. Con tăng tiền điều kiện và có thể từ chối `null` mà caller cha được phép gửi. |
| **B** | **Không phá** về nullness: con chấp nhận thêm đầu vào, nên tiền điều kiện yếu hơn. |
| **C** | **Không tương thích** về hậu điều kiện; caller `baseMethod().length()` có thể gặp `NullPointerException`. |
| **D** | **Có** về nullness: con bảo đảm nhiều hơn, không làm caller mất bảo đảm của base. |
| **E** | **Không**: Java compiler không thực thi Javadoc nullness. Checker có thể phát hiện vi phạm hậu điều kiện nếu nhận biết hợp đồng. |
| **F** | **Overload**, không override. Lời gọi qua kiểu tĩnh `A` chọn `parse(CharSequence)` và trả **`"A"`**. |
| **G** | Java **cho phép** unchecked `IllegalArgumentException`. Nếu `0` hợp lệ và base hứa hoàn tất bình thường, override **phá hợp đồng**. |
| **H** | **Không** nếu `forceDebt()` tạo trạng thái quan sát được vi phạm invariant base. |
| **I** | **Không**. Con sửa danh sách đầu vào trái frame condition, dù giá trị trả về có vẻ đúng. |
| **J** | **Không nhất thiết**. Override vi phạm khả năng thay thế tổng quát, nhưng caller truyền `"OK"` có thể không gây NPE ở đường đó. |
| **K** | **Không**. `@Inherited` là cơ chế cho annotation class-level; không làm method annotation tự động kế thừa theo cách đó. |
| **L** | Cần xác minh mọi implementation được chọn qua dynamic dispatch thật sự trả non-null, và caller dựa vào hợp đồng mới có an toàn không. |

## 18. Tổng kết

Trong phân tích tĩnh Java, **kế thừa và override** không chỉ là quan hệ cú pháp giữa class/interface. Chúng quyết định **phương thức thực sự được gọi** và **caller được quyền dựa vào những cam kết nào**. Từ đó:

- **Precondition của override không được mạnh hơn** tiền điều kiện của base.
- **Postcondition của override không được yếu hơn** hậu điều kiện của base.
- **Ngoại lệ, frame condition và invariant** cũng là những phần của hợp đồng cần được bảo toàn ở những đường đi và trạng thái tương ứng.
- `@Override` và các giới hạn chữ ký/checked exception của Java là **kiểm tra ngôn ngữ**, không thay thế chứng minh LSP.
- Annotation nullable/non-null có giá trị khi **công cụ hiểu chúng, áp dụng đúng trên override, và kiểm tra implementation thực**.
- Cảnh báo phải được đánh giá theo **thuộc tính đang kiểm**: “override không tương thích” khác “caller hiện tại chắc chắn lỗi”.
- Việc phân tích qua mã nguồn, bytecode, thư viện và CI cần đúng **call graph**, giả định về implementation, summary và ngữ nghĩa Java.

**Ghi nhớ:** Một subtype **có thể làm nhiều hơn** (nhận thêm đầu vào, bảo đảm thêm kết quả) nhưng **không được đòi hỏi nhiều hơn ở caller hay hứa ít hơn ở kết quả**. Đó là nền tảng để kiểm tra hợp đồng kế thừa một cách chính xác, tránh cả cảnh báo sai và bỏ sót lỗi khi Java chọn implementation runtime.
