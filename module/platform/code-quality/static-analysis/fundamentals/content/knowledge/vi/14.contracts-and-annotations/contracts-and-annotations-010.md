# Rủi ro của annotation sai và cách kiểm chứng hợp đồng

## 1. Annotation không phải bằng chứng chương trình làm đúng lời hứa

Xét một phương thức Java (ký hiệu `@NonNull` trong ví dụ đầu là annotation nullness do một thư viện/công cụ cung cấp; Java SE không định nghĩa annotation `@NonNull` phổ quát):

```java
@NonNull
static String accountName(String id) {
    if (id == null) {
        return null; // Trái với lời hứa "kết quả không null".
    }
    return id.trim();
}

static int length(String id) {
    return accountName(id).length();
}
```

Nếu trình phân tích tĩnh **tin rằng `@NonNull` là đúng**, nó có thể suy luận kết quả `accountName` luôn khác `null` và không cảnh báo `length`. Nhưng với `id == null`, phương thức trả `null` rồi `length` có thể ném `NullPointerException`. Annotation **không tự sửa** nhánh `return null` và, thông thường, **không tự chèn kiểm tra runtime**. Một số công cụ sẽ báo vi phạm ngay bên trong `accountName` nếu thực sự phân tích được thân hàm; công cụ khác chỉ nhìn chữ ký đã biên dịch có thể phải tin contract từ thư viện ngoài.

Vì thế có hai vấn đề cần tách:

1. **Hợp đồng được khai báo có đúng với triển khai không?**
2. **Ai kiểm chứng hợp đồng và bằng chứng ấy có hiệu lực ở build/runtime thực tế không?**

Đây là chủ đề **“Rủi ro của annotation sai và cách kiểm chứng hợp đồng”**, thuộc chương **Hợp đồng và annotation** trong học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Học phần xây nền tảng phân tích tĩnh mã nguồn và bytecode Java, CFG, luồng dữ liệu, diễn giải trừu tượng, phát hiện lỗi và nguy cơ bảo mật, đọc false positive, đồng thời tích hợp công cụ trong IDE, build và CI.

Sau bài này, bạn cần có khả năng:

- Đọc hợp đồng **tiền điều kiện, hậu điều kiện, bất biến, tác dụng phụ và điều kiện ngoại lệ**.
- Phân biệt metadata/annotation, kiểm tra lúc biên dịch, kiểm tra bằng static analyzer, validation ở runtime và test.
- Giải thích annotation sai có thể dẫn tới cả **false positive**, **false negative** hoặc lỗi runtime.
- Kiểm tra contract trong hàm, qua lời gọi, override, generic, thư viện và framework.
- Thiết kế cách xác minh bằng mã Java, test, rule tĩnh, build/CI và quan sát triển khai.
- Ghi rõ phạm vi bảo đảm; không biến một lời hứa chưa được kiểm chứng thành kết luận an toàn.

## 2. Hợp đồng phần mềm là gì?

**Hợp đồng (contract)** mô tả điều kiện để một thành phần được sử dụng đúng và kết quả được phép kỳ vọng khi điều kiện ấy thỏa. Nó không nhất thiết được viết bằng annotation; có thể thể hiện bằng kiểu dữ liệu, API, Javadoc, kiểm tra `if`, assertion, ngoại lệ, đặc tả hình thức hoặc test.

| Loại hợp đồng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Precondition (tiền điều kiện)** | Caller phải bảo đảm gì trước khi gọi? | `index >= 0`, `input != null` |
| **Postcondition (hậu điều kiện)** | Sau khi hoàn thành bình thường, callee bảo đảm gì? | `result != null`, `result >= 0` |
| **Invariant (bất biến)** | Quan hệ gì cần được duy trì tại các điểm liên quan? | `balance >= 0` ở ranh giới nghiệp vụ |
| **Frame/effect condition** | Có thể thay đổi những vị trí trạng thái nào? | Chỉ sửa `account.balance`, không sửa `account.owner` |
| **Exceptional behavior** | Khi nào có thể ném ngoại lệ, và trạng thái được bảo đảm ra sao? | Đầu vào sai định dạng ném `NumberFormatException` |
| **Resource/ownership contract** | Ai có trách nhiệm đóng, giải phóng hay trả tài nguyên? | Caller phải đóng stream được trả về |
| **Security contract** | Dữ liệu/điều kiện tin cậy nào cần được duy trì? | Giá trị đưa vào SQL phải được parameterize đúng API |

Trong logic Hoare, một hợp đồng đơn giản có thể viết:

```text
{ P } C { Q }

P : tiền điều kiện
C : lệnh/chương trình cần phân tích
Q : hậu điều kiện sau khi C kết thúc bình thường
```

Ví dụ:

```java
static int squareNonNegative(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }
    return n * n;
}
```

Nếu định mô tả hậu điều kiện “kết quả không âm” cho mọi `int n >= 0`, cần nhớ **overflow số nguyên Java**: với một số giá trị lớn, `n * n` có thể tràn sang số âm. Muốn contract vững phải chọn miền đầu vào phù hợp, dùng `Math.multiplyExact`/kiểu rộng hơn và kiểm tra kết quả, hoặc diễn đạt rõ ngữ nghĩa modulo. Một annotation nói “non-negative” không tự xử lý overflow.

**Điểm quan trọng:** bộ ba Hoare trên thường diễn tả *partial correctness*: nếu chạy **kết thúc bình thường**, kết quả thỏa `Q`, với các tiền đề phù hợp. Muốn bảo đảm **kết thúc**, phải chứng minh thêm tính dừng; muốn bảo đảm đường **ném ngoại lệ**, cần đặc tả riêng cho exceptional exits.

## 3. Có annotation không có nghĩa có cơ chế thực thi

Trong Java, annotation là một dạng metadata có cú pháp `@Name`. Việc annotation tạo hiệu ứng nào phụ thuộc vào **trình biên dịch, annotation processor, static analyzer, framework hoặc mã runtime** có đọc và xử lý nó hay không.

| Cơ chế | Có thể làm gì? | Điều không tự bảo đảm |
| --- | --- | --- |
| Compiler Java | Kiểm tra một số annotation có ngữ nghĩa được định nghĩa, như `@Override` | Không tự kiểm tra mọi annotation nullness bên thứ ba |
| Annotation processor | Tạo mã, kiểm tra một phần API hoặc phát diagnostic khi compile | Không mặc định xác minh mọi đường CFG/heap |
| Static analyzer / type checker | Dùng annotation như pre/postcondition, giải luồng dữ liệu, báo vi phạm | Có thể phải tin mô hình/hợp đồng của dependency chưa có thân hàm |
| Framework runtime | Đọc annotation và kích hoạt validation, transaction, serialization… trong điều kiện phù hợp | Không chắc chạy nếu object không được quản lý hoặc không qua đường kích hoạt |
| Kiểm tra tường minh trong mã | Ví dụ `Objects.requireNonNull(x)` thực sự ném ngoại lệ ở runtime khi x null | Không chứng minh các thuộc tính ngoài biểu thức đã kiểm tra |
| Test | Quan sát hành vi trên tập input/chạy cụ thể | Không tự chứng minh toàn bộ không gian input |

Ví dụ các annotation Java chuẩn có **vai trò khác nhau**:

- `@Override` giúp compiler xác nhận một phương thức thực sự override/implement phương thức phù hợp; gắn sai thường là lỗi biên dịch.
- `@Deprecated` thể hiện API không được khuyến khích sử dụng; compiler/IDE có thể phát cảnh báo phù hợp.
- `@SuppressWarnings` yêu cầu công cụ hỗ trợ tắt một nhóm warning; nó **không sửa lỗi runtime**.
- `@FunctionalInterface` yêu cầu interface có đúng hình thức functional interface theo quy tắc Java, nếu annotation được áp dụng.

Ngược lại, các tên `@NonNull`, `@Nullable`, `@NotNull`, `@Contract`, `@MustBeClosed`, `@CheckReturnValue` hoặc `@Transactional` có thể được các thư viện/công cụ khác nhau định nghĩa, với **ngữ nghĩa và nơi thực thi khác nhau**. Đừng suy đoán rằng mọi annotation có tên giống nhau đều tương đương.

## 4. Retention, target và processor: annotation có “đi tới” nơi cần thiết không?

Java có những meta-annotation như `@Retention` và `@Target`:

| Retention | Điều thông thường xảy ra | Hệ quả khi kiểm chứng |
| --- | --- | --- |
| `SOURCE` | Annotation không được ghi vào class file bởi compiler chuẩn | Hữu ích cho xử lý lúc compile; công cụ chỉ đọc bytecode không thể dựa vào metadata đã mất |
| `CLASS` | Metadata được lưu trong class file nhưng không yêu cầu có thể đọc bằng reflection runtime | Công cụ bytecode có thể đọc, nhưng `getAnnotation` runtime thường không thấy |
| `RUNTIME` | Metadata được ghi vào class file và có sẵn cho reflection | Framework/mã runtime **có thể đọc**; không đồng nghĩa tự động validate |

Ví dụ annotation tự định nghĩa:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface NonNullResult {
}
```

Annotation này có thể được tìm thấy qua reflection ở phương thức. **Nhưng bản thân `@NonNullResult` chưa có mã thực thi để cấm trả `null`**. Hơn nữa, một analyzer không được cấu hình nhận diện annotation này có thể xem nó như metadata không liên quan.

`@Target` còn ảnh hưởng vị trí hợp lệ:

- `METHOD`: khai báo phương thức.
- `PARAMETER`: khai báo tham số.
- `FIELD`: trường.
- `TYPE_USE`: vị trí sử dụng kiểu, có thể biểu diễn thuộc tính của phần tử kiểu generic, thành phần mảng, v.v., theo cú pháp/ngữ nghĩa do framework hỗ trợ.

Ví dụ **minh họa cú pháp type-use** với annotation tương ứng đã được khai báo `@Target(TYPE_USE)`:

```java
java.util.List<@NonNullElement String> names;
```

Để đoạn này biên dịch, dự án phải **thực sự định nghĩa/import `NonNullElement` đúng target**; ví dụ trên chỉ minh họa cách gắn annotation vào đối số kiểu. Trong phân tích nullness, một danh sách **khác null** và một danh sách mà **mọi phần tử đều khác null** là hai hợp đồng khác nhau.

### Điểm dễ sai khi đổi công cụ

Một analyzer ở IDE có thể đọc annotation nguồn, nhưng CI chỉ quét class file. Nếu annotation có retention `SOURCE` và CI không chạy compiler checker hỗ trợ, kết luận có thể khác nhau. Tương tự, để dùng Bean Validation qua reflection, annotation cần có retention và cơ chế validation phù hợp; “class file chứa metadata” chưa chứng minh validation đã chạy.

## 5. Bốn kiểu annotation sai thường gặp

### 5.1. Hợp đồng quá mạnh so với triển khai

```java
// Giả sử @NonNullResult là một contract mà analyzer hiểu.
@NonNullResult
static String findName(String id) {
    return lookupInCache(id); // Có thể trả null khi không tìm thấy.
}
```

Hậu điều kiện “trả khác null” **không đúng** nếu `lookupInCache` có trường hợp trả null. Nếu analyzer tin hậu điều kiện sai mà không kiểm tra callee hoặc thư viện, nó có thể bỏ sót NPE ở caller: **false negative tiềm ẩn**.

### 5.2. Hợp đồng quá yếu so với triển khai

```java
// Hàm thực tế luôn trả chuỗi khác null trong mọi đường bình thường.
static String normalize(String input) {
    return input == null ? "" : input.strip();
}
```

Không cung cấp thông tin đủ mạnh hoặc gắn `@Nullable` cho kết quả dù thực tế luôn non-null có thể khiến công cụ coi return là `MAYBE_NULL`, tạo **false positive** tại caller. Chỉ thêm annotation đúng khi có cơ chế bảo trì/kiểm chứng nó; không dùng việc “giảm warning” làm mục tiêu tự thân.

### 5.3. Annotation không được công cụ nào diễn giải

Một annotation tự đặt tên `@SafeInput` không khiến dữ liệu được escape hoặc kiểm tra. Nếu không có checker, processor hay framework đã đăng ký, nó có thể chỉ là tài liệu. Nhóm phát triển có thể **tưởng đã kiểm tra** trong khi chưa có hành động nào được thực hiện.

### 5.4. Annotation đúng nhưng sai điểm áp dụng hoặc phạm vi

Một ràng buộc đặt lên **tham số** không tự động áp dụng cho **mọi phần tử** của collection. Một ràng buộc đặt lên **field** của DTO không chắc được kích hoạt khi đối tượng được tạo bằng `new` rồi bỏ qua validator. Annotation ở method interface có thể không được runtime framework đọc theo đúng cách người viết giả định, tùy framework, proxy, bridge method và cấu hình.

### Ma trận rủi ro

| Sai sót | Tác động trong phân tích | Tác động khi chạy |
| --- | --- | --- |
| Ghi `@NonNull` nhưng đôi khi trả null | Có thể che NPE nếu trusted summary | NPE khi caller dereference |
| Ghi `@Nullable` cho giá trị luôn non-null | Có thể báo thừa | Hành vi thật vẫn an toàn về null |
| Thiếu `@NotNull` trên DTO có dữ liệu bắt buộc | Checker/validator có thể không biết ràng buộc | Dữ liệu lỗi đi qua nếu không kiểm tra khác |
| Gắn `@Transactional` nhưng không kích hoạt interceptor | Analyzer hoặc reviewer giả định rollback sai | Thao tác có thể không nằm trong transaction mong muốn |
| Gắn annotation sanitizer/taint sai | Có thể coi nguồn bẩn đã sạch | Sink vẫn nhận dữ liệu nguy hiểm |
| `@SuppressWarnings` quá rộng | Che diagnostic hữu ích | Lỗi vẫn tồn tại |

**Không mặc định annotation sai sẽ luôn tạo một loại warning nhất định**: hậu quả phụ thuộc analyzer có tin metadata, có kiểm tra thân hàm, độ nhạy đường đi và cấu hình thực tế hay không.

## 6. Vì sao “tin annotation” là cần thiết nhưng nguy hiểm?

Phân tích tĩnh liên thủ tục thường không có nguồn mọi dependency hoặc không đủ ngân sách phân tích toàn bộ classpath. Khi gọi một thư viện ngoài, công cụ có thể dùng **method summary** do annotation cung cấp:

```text
findName:
  precondition : id != null
  postcondition: result != null
  effects      : unknown/pure/...
```

Summary là một cách **giảm chi phí**: thay vì mở mọi lệnh thư viện, analyzer dùng hợp đồng. Nhưng nếu summary quá mạnh, không đúng phiên bản hoặc bỏ side effect, phép suy luận có thể **không vững**.

Ví dụ:

```java
static String consume(java.util.Map<String, String> cache, String key) {
    String value = cache.get(key);
    return value.toUpperCase();
}
```

`Map.get` có thể trả `null` khi không có mapping, và bản thân map có thể lưu giá trị null tùy implementation. Nếu ai đó đánh dấu nhầm `Map.get` “luôn trả non-null”, analyzer có thể bỏ qua NPE. Một hợp đồng chính xác cần thể hiện **điều kiện phụ thuộc input/trạng thái của map** hoặc bảo thủ trả `MAYBE_NULL`.

Đặc biệt, API cùng chữ ký có thể đổi hành vi giữa các phiên bản. Hợp đồng được dùng bởi công cụ cần khớp **jar, classpath, JDK và cấu hình** của lần build đang xét; không được tự suy ra phiên bản đã dùng từ source code.

## 7. Bốn mức chứng cứ: khai báo, kiểm tra tĩnh, test, thực thi

| Mức | Ví dụ | Có thể kết luận |
| --- | --- | --- |
| **Khai báo** | `@NonNullResult` trên phương thức | Ai đó **khẳng định** kết quả non-null |
| **Kiểm tra tĩnh** | Analyzer kiểm tra mọi return reachable trong phạm vi mô hình | Contract được xác minh theo **quy tắc và giả định của analyzer** |
| **Test** | Gọi với `null`, chuỗi rỗng và đầu vào biên; assert kết quả | Contract giữ cho **những input/đường chạy đã test** |
| **Runtime guard** | `Objects.requireNonNull(result)` | Nếu có đường chạy tới guard với `null`, chương trình ném ngoại lệ tại guard thay vì trả null bình thường |

Chúng hỗ trợ nhau nhưng **không thay thế nhau**. Runtime guard không bảo đảm “không có lỗi” — nó chuyển vi phạm contract thành một ngoại lệ sớm và dễ chẩn đoán hơn. Test có thể bỏ sót đường hiếm. Analyzer có thể bỏ sót native/reflective call hoặc chưa nhận diện một loại annotation.

### Contract có thể được **thực thi tường minh**

```java
import java.util.Objects;

static String requireName(String input) {
    Objects.requireNonNull(input, "input");
    String result = input.trim();
    return Objects.requireNonNull(result, "result");
}
```

`Objects.requireNonNull` thực sự kiểm tra giá trị runtime và ném `NullPointerException` khi null; nó không chứng minh những thuộc tính khác như “chuỗi phải khác rỗng” hoặc “không bị taint”. Với hợp đồng phức tạp, cần thêm validation/thao tác logic phù hợp.

## 8. Precondition và postcondition: xác minh đúng phía chịu trách nhiệm

Giả sử API nghiệp vụ:

```java
static int withdraw(int balance, int amount) {
    if (amount < 0 || amount > balance) {
        throw new IllegalArgumentException("invalid withdrawal");
    }
    return balance - amount;
}
```

Một hợp đồng dự kiến:

```text
Pre:  balance >= 0 && 0 <= amount && amount <= balance
Post: result == balance - amount && result >= 0
Exceptional: với amount ngoài phạm vi, có thể ném IllegalArgumentException
```

Đối với input thỏa `Pre`, số bị trừ không vượt quá số không âm `balance`, nên phép trừ không âm và không overflow nếu cả hai là `int` thỏa các ràng buộc ấy. Nhưng triển khai hiện tại không từ chối `balance < 0` trong mọi trường hợp; vì thế phải xác định rõ **callee có trách nhiệm tự kiểm tra `balance >= 0` hay đó là nghĩa vụ của caller**. Một annotation chỉ ghi tiền điều kiện không tự kiểm tra dữ liệu đến từ mạng/DB.

Trong phân tích hợp đồng:

- **Caller** có nghĩa vụ chứng minh tiền điều kiện cần thiết tại call site, hoặc thực hiện guard.
- **Callee** có nghĩa vụ chứng minh hậu điều kiện trên **mọi đường hoàn thành bình thường** thỏa tiền điều kiện.
- Với ngoại lệ, phải xác minh điều kiện có thể ném và trạng thái của những đối tượng đã bị sửa trước khi ném.
- Nếu cần bảo đảm không đổi trạng thái ngoài một vùng heap, phải kiểm tra **frame/effect condition**, không chỉ giá trị trả về.

### Dòng điều khiển và lỗ hổng logic

```java
static String nonEmpty(String text) {
    if (text == null) {
        return "unknown";
    }
    if (text.isEmpty()) {
        return "";
    }
    return text;
}
```

Nếu hậu điều kiện ghi “kết quả không null” thì đúng đối với đường hoàn thành bình thường. Nhưng nếu ghi “kết quả luôn không rỗng” thì sai ở `return ""`. Việc chỉ dùng nullness checker sẽ **không đủ** để kiểm chứng thuộc tính non-empty; cần thêm kiểu/miền trừu tượng, assertion hoặc test phù hợp.

## 9. Override, interface và nguyên tắc thay thế

Trong Java, một phương thức implementation được dùng qua interface/base class. Do đó contract của phương thức override phải đủ để **thay thế** hợp đồng đã hứa cho caller dùng kiểu cơ sở (nguyên tắc Liskov).

### Tiền điều kiện không được bị siết chặt bất hợp lý

Giả sử theo hợp đồng API, `Formatter.format` **cho phép `null`**:

```java
interface Formatter {
    // Hợp đồng API: chấp nhận null và trả chuỗi khác null.
    String format(String input);
}

final class StrictFormatter implements Formatter {
    @Override
    public String format(String input) {
        return input.trim(); // Với null: vi phạm tiền điều kiện của API gốc.
    }
}
```

Nếu caller được quyền gọi `format(null)` qua `Formatter`, implementation `StrictFormatter` không thể tùy ý yêu cầu input khác null mà vẫn giữ khả năng thay thế, trừ khi hợp đồng API thực sự chưa cho phép null. Chỉ nhìn chữ ký Java chưa cho biết `null` có được chấp nhận hay không; ví dụ **giả định rõ** hợp đồng ở comment.

### Hậu điều kiện không được bị yếu đi

Nếu API hứa **trả kết quả non-null**, override không thể trả null trên đường bình thường mà vẫn giữ contract:

```java
final class BrokenFormatter implements Formatter {
    @Override
    public String format(String input) {
        return null; // Vi phạm lời hứa non-null trong hợp đồng giả định.
    }
}
```

| Thuộc tính | Quy tắc thay thế trực quan |
| --- | --- |
| Precondition | Implementation phải chấp nhận **ít nhất** những input hợp lệ với API cơ sở |
| Postcondition | Implementation phải bảo đảm **ít nhất** những gì API cơ sở đã hứa |
| Exceptions/effects | Không được tạo hành vi vượt điều caller có quyền kỳ vọng theo hợp đồng |

Phân tích thực tế phải xét annotation trên **interface, base method, override**, generic bridge methods, các default nullness policy và quy tắc của công cụ. Java compiler không tự áp dụng mọi nguyên tắc trên bằng @Nullable/@NonNull từ thư viện ngoài. Các analyzer nullness chuyên dụng thường có quy tắc kiểm tra override nhưng chi tiết tùy hệ thống annotation.

## 10. Nullness annotation: nơi dễ tạo bảo đảm giả

Các hệ thống nullness trong hệ sinh thái Java có thể dùng annotation mang tên `@Nullable`, `@NonNull`, `@NotNull`, `@NullMarked` và các default khác. Ví dụ:

- **JSpecify** có hệ thống annotation và quy ước nullness riêng, trong đó có khái niệm ngữ cảnh được đánh dấu nullness.
- **Checker Framework**, **NullAway** và các checker tương tự có thể dùng annotation và phân tích kiểu/luồng dữ liệu theo những hợp đồng chúng hỗ trợ.
- **JetBrains annotations** có thể được IDE/checker hiểu để hỗ trợ kiểm tra.
- **Bean Validation** cũng có `@NotNull`, nhưng trọng tâm là ràng buộc validation trên đối tượng/đầu vào được validator xử lý, không phải tự động là hệ thống type checking luồng dữ liệu.

**Không được nhập các hệ thống này làm một** chỉ vì cùng từ “NotNull”. Phải xác định **package đầy đủ, type-use hay declaration, default context, retention, checker và phiên bản**.

### Ba câu hỏi khác nhau

```java
// Ký hiệu minh họa, không gắn trực tiếp một thư viện annotation cụ thể:
// 1. Tham chiếu list có thể null không?
// 2. Một phần tử của list có thể null không?
// 3. Kết quả method có thể null không?
static java.util.List<String> names() { ... }
```

Một annotation trên **tham số/return** có thể không đủ để mô tả nullness của **phần tử generic**, hoặc ngược lại. Một nơi dùng kiểu `List<String>` cũng có thể mang ý nghĩa khác tùy phạm vi default nullness của checker.

### Bài kiểm tra nhỏ

```java
static String safeName(String name) {
    if (name == null) {
        return "anonymous";
    }
    return name;
}

static String unsafeName(String name) {
    return name; // Nếu hợp đồng "trả non-null" và caller cho null: sai.
}
```

Phân tích đúng phải xem **mọi đường đi**. Trong `safeName`, cả hai đường đều trả non-null. Trong `unsafeName`, kết quả bằng input; nếu contract đầu vào cho phép null thì không thể hứa non-null.

**Một summary quan hệ** `result == input` có thể chính xác hơn việc gắn `@Nullable`/`@NonNull` chung cho mọi lần gọi: nó mô tả phụ thuộc giữa kết quả và tham số.

## 11. Bean Validation: annotation có thể cần validator và điểm kích hoạt

Trong hệ sinh thái Jakarta Bean Validation, những annotation như `@NotNull`, `@Size`, `@Min` hoặc `@Pattern` được một **validation provider** diễn giải khi validation được kích hoạt theo quy tắc của API/framework.

Ví dụ **minh họa** với dependency Jakarta Validation phù hợp:

```java
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

final class RegisterRequest {
    @NotNull
    @Size(min = 3, max = 30)
    String username;
}
```

Ở đây:

- `@NotNull` yêu cầu giá trị không null **khi validation thực sự chạy**.
- `@Size` kiểm tra độ dài/kích thước theo loại dữ liệu được hỗ trợ; nhiều constraint cho phép null để tách biệt khỏi `@NotNull` (cần kiểm tra đặc tả của từng constraint).
- Chỉ tạo `new RegisterRequest()` rồi truy cập `username` **không tự động gọi validator**.

Kích hoạt trực tiếp (cần các dependency và validation provider thích hợp):

```java
jakarta.validation.Validator validator =
    jakarta.validation.Validation
        .buildDefaultValidatorFactory()
        .getValidator();
java.util.Set<jakarta.validation.ConstraintViolation<RegisterRequest>> errors =
    validator.validate(request);
```

Trong ứng dụng framework, validation có thể được kích hoạt bởi cấu hình injection/controller/method validation, nhưng không nên mặc định mọi call nội bộ, mọi controller hay mọi object đều đi qua interceptor.

**Quan trọng:** validation “bắt lỗi đầu vào” chưa có nghĩa input đã được sanitize cho SQL/HTML/shell. Kiểm tra định dạng và chống injection là các thuộc tính khác nhau.

## 12. Metadata giao dịch, serialization và ORM cũng có thể đánh lừa

Annotation ngoài nullness mang các hợp đồng vận hành:

| Annotation/cơ chế | Rủi ro khi hiểu quá mức |
| --- | --- |
| `@Transactional` trong framework | Tưởng mọi lời gọi đều có transaction/rollback; thực tế phụ thuộc proxy/interceptor, cấu hình, propagation, loại ngoại lệ và đường kích hoạt |
| `@Column(nullable = false)` trong ORM | Tưởng database hiện tại chắc chắn có constraint tương ứng; schema/migration có thể không đồng bộ |
| Annotation serialization/validation | Tưởng mọi JSON đều được validate; có thể khác theo đường deserialize/constructor và cấu hình |
| Annotation authorization | Tưởng mọi lời gọi tới method đều đã kiểm tra quyền; đường gọi nội bộ hoặc chương trình ngoài framework có thể bỏ qua điểm interception |
| Annotation cache | Tưởng cache luôn nhất quán với DB; cần chính sách key, invalidation và transaction |

Ví dụ với kiến trúc dùng proxy cho interceptor giao dịch, một lời gọi **nội bộ từ `this` tới method cùng object** có thể không đi qua proxy, nên một annotation transaction chỉ hoạt động khi được framework intercept có thể không có hiệu lực ở đường gọi đó. Tuy nhiên một cấu hình dùng weaving hoặc interception khác có thể thay đổi hành vi. **Không kết luận từ tên annotation mà không biết cơ chế runtime**.

Tương tự, nếu DDL trong database được triển khai qua migration độc lập, annotation ORM chỉ là một **nguồn metadata**. Muốn bảo đảm ràng buộc dữ liệu phải kiểm tra cả schema đã triển khai và thực thi ứng dụng.

## 13. Hợp đồng tác dụng phụ: “pure” hoặc “immutable” sai nguy hiểm ra sao?

Xét:

```java
final class Counter {
    int value;
}

static int readAndIncrement(Counter counter) {
    return ++counter.value;
}
```

Nếu công cụ hoặc người viết gắn nhầm hợp đồng **pure/no side effects**, analyzer có thể cho rằng `counter.value` không đổi sau lời gọi. Nhưng thực tế phương thức ghi vào heap qua tham số.

```java
Counter c = new Counter();
int next = readAndIncrement(c);
System.out.println(c.value); // 1
```

Điều đó quan trọng trong **phân tích alias**: nhiều biến có thể trỏ cùng `Counter`, và việc gọi một hàm qua bất kỳ alias nào cũng có thể ảnh hưởng các vị trí đọc sau đó. Với native method hoặc thư viện không có source, chứng minh no side effects càng khó.

Một hợp đồng **immutable** cũng cần xác định:

- Bất biến của **tham chiếu** hay bất biến của **trạng thái object**?
- Có expose một reference tới collection mutable nội bộ không?
- Có alias khác có thể sửa cùng object không?
- Bất biến có áp dụng qua reflection, unsafe hoặc mã native trong mô hình đang xét không?

`final` trên một biến tham chiếu **không tự bảo đảm object bất biến**. Một phương thức chỉ có return value mà không có write trực tiếp trong file hiện tại vẫn có thể gây side effect qua callback hoặc thư viện.

## 14. Annotation về tài nguyên: ai đóng và sau khi nào?

Ví dụ:

```java
static java.io.InputStream open(java.nio.file.Path path)
        throws java.io.IOException {
    return java.nio.file.Files.newInputStream(path);
}

static byte[] load(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.InputStream in = open(path)) {
        return in.readAllBytes();
    }
}
```

Contract của `open` có thể yêu cầu **caller đóng stream nhận được**. Nhưng nếu bộ phân tích không biết method trả tài nguyên mới cần được đóng, nó có thể bỏ sót leak. Ngược lại, annotation “phải đóng” đặt nhầm trên một getter trả tài nguyên **được quản lý bởi đối tượng khác** có thể làm caller đóng nhầm hoặc tạo cảnh báo thừa.

Trường hợp phức tạp:

```java
static java.io.InputStream forward(java.io.InputStream in) {
    return in; // Chỉ trả lại reference cũ; không tạo resource mới.
}
```

Muốn phân tích đúng, summary cần mô tả quan hệ **return alias parameter 0** và quyền sở hữu tương ứng. Một annotation đơn giản “return must be closed” có thể không đủ để mô tả toàn bộ trách nhiệm khi resource đã thuộc sở hữu của caller.

**Try-with-resources** là cơ chế ngôn ngữ thực sự gọi `close` khi rời scope theo các quy tắc Java, bao gồm cả đường ném ngoại lệ. Nhưng điều đó không tự chứng minh **toàn bộ ứng dụng không rò rỉ**; vẫn có tài nguyên ngoài scope hoặc contract thư viện chưa được mô hình hóa.

## 15. Annotation sai trong bảo mật: taint, source, sanitizer và sink

Giả sử một helper:

```java
static String cleanForHtml(String input) {
    return input.replace("&", "&amp;").replace("<", "&lt;");
}
```

Ngay cả khi helper này được đánh dấu “sanitized”, không có cơ sở để khẳng định nó an toàn cho **mọi ngữ cảnh HTML**, chứ chưa nói SQL hay shell command. Các ký tự, encoding và context của sink có thể cần xử lý khác nhau.

Một taint analyzer thường cần biết:

- **Source:** đầu vào nào có thể không tin cậy?
- **Propagation:** dữ liệu truyền qua tham số, return, mutable fields, collection hoặc alias nào?
- **Sanitizer/declassifier:** hàm nào thực sự loại rủi ro cho **loại sink và ngữ cảnh** cụ thể?
- **Sink:** API nào sử dụng dữ liệu theo cách nguy hiểm?

Nếu annotation sanitizer quá mạnh, công cụ có thể **ngừng theo dõi taint quá sớm** và tạo false negative. Nếu không nhận diện sanitizer đúng, công cụ có thể vẫn coi dữ liệu bẩn, gây false positive.

### Cách đúng cho giá trị dữ liệu SQL

```java
static void findByName(java.sql.Connection c, String name)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (java.sql.PreparedStatement ps = c.prepareStatement(sql)) {
        ps.setString(1, name);
        try (java.sql.ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                System.out.println(rs.getInt("id"));
            }
        }
    }
}
```

Đối với giá trị dữ liệu, **bind parameter** qua PreparedStatement là cơ chế quan trọng chống SQL injection trong phạm vi API phù hợp. Gắn annotation “safe” lên chuỗi ghép trực tiếp **không thay thế** việc sử dụng API đúng. Một số thành phần SQL như tên bảng/cột không thể được bind như data values, cần thiết kế cấu trúc truy vấn/allowlist phù hợp.

## 16. `@SuppressWarnings` và baseline: che cảnh báo không chứng minh đã sửa lỗi

```java
@SuppressWarnings("unchecked")
static java.util.List<String> unsafeCast(Object input) {
    return (java.util.List<String>) input;
}
```

Với kiểu generic Java, việc ép kiểu unchecked không thể kiểm tra đầy đủ kiểu phần tử lúc chạy. `@SuppressWarnings("unchecked")` có thể **ẩn warning compiler** tại vị trí tương ứng, nhưng không xác nhận mọi phần tử thật sự là `String`.

Một tình huống cụ thể:

```java
java.util.List<Integer> nums = java.util.List.of(1, 2);
java.util.List<String> strings = unsafeCast(nums);
// strings.get(0) có thể dẫn tới ClassCastException khi dùng như String.
```

Với một số checker, annotation suppression khác như `@SuppressWarnings("nullness")` hoặc suppression theo rule ID có thể được hỗ trợ; **chuỗi tên rule phụ thuộc công cụ**. Không mặc định `@SuppressWarnings` của compiler sẽ tắt mọi báo cáo của SpotBugs, PMD, Error Prone hay Sonar.

### Cách quản lý suppression

1. Chỉ suppress **rule cụ thể, vị trí nhỏ nhất có thể**.
2. Ghi lý do kỹ thuật và bằng chứng loại trừ đường nguy hiểm.
3. Liên kết issue/test hoặc thời hạn xem lại khi phù hợp.
4. Kiểm tra suppression vẫn hợp lệ sau refactor, nâng cấp thư viện hay đổi cấu hình.
5. Không coi số lượng warning bằng 0 sau suppression là bằng chứng mã đã an toàn.

Baseline “chỉ chặn issue mới” là **chính sách quản lý kết quả**, không phải một phép chứng minh rằng issue cũ đã được khắc phục.

## 17. Kiểm chứng contract bằng phân tích luồng dữ liệu

Để chứng minh “hậu điều kiện trả non-null” trong một phương thức, công cụ có thể:

1. Dựng **CFG** từ source hoặc bytecode.
2. Xác định **entry assumptions** từ contract của tham số và caller.
3. Truyền trạng thái nullness qua phép gán, nhánh, lời gọi và exception edges.
4. Tại mỗi `return` hoàn thành bình thường, kiểm tra giá trị trả có **NON_NULL** trên mọi trạng thái reachable.
5. Khi thấy đường `NULL` hoặc `MAYBE_NULL`, phát diagnostic hoặc chứng minh thêm điều kiện đường đi.
6. Nếu công cụ không nhìn được callee/library, phải dùng summary/unknown bảo thủ và ghi giới hạn.

Ví dụ:

```java
static String select(boolean flag, String value) {
    if (flag) {
        return "present";
    }
    return value;
}
```

Nếu `value` có thể null:

```text
Nhánh flag=true:
  return "present" -> NON_NULL

Nhánh flag=false:
  return value     -> MAYBE_NULL

Tất cả return:
  NON_NULL ⊔ MAYBE_NULL = MAYBE_NULL
```

Gắn contract “luôn non-null” là **quá mạnh**. Để sửa có thể thay `return value;` bằng một fallback chắc non-null hoặc thay đổi hợp đồng trả về để phản ánh đúng hành vi.

### Điều kiện đường đi và tránh false positive

```java
static String choose(boolean flag, String value) {
    if (!flag && value == null) {
        return "default";
    }
    return flag ? "fixed" : value;
}
```

Một phân tích giữ quan hệ giữa `flag` và `value` có thể chứng minh kết quả luôn non-null. Một phân tích join thô mất quan hệ ở điểm nối có thể trả `MAYBE_NULL`. Đây là **giới hạn của miền/phân tích**, không nhất thiết contract sai; muốn phân loại false positive phải có chứng minh đường nguy hiểm bất khả thi.

## 18. Symbolic execution và contract-based testing hỗ trợ ra sao?

Thực thi ký hiệu biểu diễn input bằng biến ký hiệu và giữ **path condition**. Với method `select`:

```text
PC_return_null =
    (!flag) && (value == null)
```

Nếu không có guard, truy vấn này có nghiệm: `flag=false` và `value=null`. Đây là một counterexample trong mô hình, có thể thử thành test. Với `choose` có guard, để đến `return value` trên đường `flag=false` phải thỏa `value != null`; thêm `value == null` tạo mâu thuẫn, nên không có đường gây lỗi theo mô hình đã xây.

**SAT/UNSAT/UNKNOWN cần phân biệt:**

- **SAT:** ràng buộc có nghiệm trong mô hình; cần đối chiếu môi trường/JVM, có thể sinh input kiểm thử.
- **UNSAT:** đường nguy hiểm không khả thi **trong công thức đã mã hóa**.
- **UNKNOWN:** chưa thể kết luận; không tự động là an toàn.

Một testcase được sinh bởi symbolic execution không thay thế việc chứng minh mọi đường, nhất là khi tool đặt giới hạn số đường/vòng lặp, thiếu mô hình native, reflection hoặc external service.

### Hợp đồng không phải lúc nào cũng chỉ nói về return

Một contract “không sửa input” phải kiểm tra **heap effects**, alias và lời gọi liên thủ tục. Một contract “không ném ngoại lệ” phải kiểm tra **exceptional exits**. Một contract “trả object mới” cần phân tích **allocation/aliasing**, không thể suy ra chỉ từ kiểu trả về.

## 19. Java thực hành độc lập: annotation sai được reflection nhìn thấy nhưng không được thực thi

Tạo file `ContractRiskLab.java`, **không cần thư viện ngoài**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.util.Objects;

public final class ContractRiskLab {
    private ContractRiskLab() {}

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface NonNullResult {}

    @NonNullResult
    static String broken(String input) {
        return null; // Vi phạm contract được đặt tên là NonNullResult.
    }

    @NonNullResult
    static String safe(String input) {
        return input == null ? "ok" : input.trim();
    }

    static String checked(String input) {
        String result = broken(input);
        return Objects.requireNonNull(result, "broken result");
    }

    public static void main(String[] args) throws ReflectiveOperationException {
        Method method = ContractRiskLab.class
            .getDeclaredMethod("broken", String.class);
        System.out.println("annotationPresent="
            + method.isAnnotationPresent(NonNullResult.class));

        String value = broken("input");
        System.out.println("brokenResultIsNull=" + (value == null));

        try {
            checked("input");
        } catch (NullPointerException ex) {
            System.out.println("caught="
                + ex.getClass().getSimpleName());
        }

        System.out.println("safeLength=" + safe(null).length());
    }
}
```

Biên dịch và chạy:

```bash
javac ContractRiskLab.java
java ContractRiskLab
```

Đầu ra dự kiến:

```text
annotationPresent=true
brokenResultIsNull=true
caught=NullPointerException
safeLength=2
```

Diễn giải:

1. `@NonNullResult` có retention `RUNTIME` nên reflection tìm thấy.
2. `broken` vẫn có thể trả `null` vì annotation **không có mã validator**.
3. `checked` chủ động gọi `Objects.requireNonNull` nên vi phạm được phát hiện lúc chạy.
4. `safe` có code thực sự bảo đảm kết quả non-null đối với hai nhánh.

Có thể xem metadata bytecode bằng:

```bash
javap -v -p ContractRiskLab
```

Lệnh `javap` cho thấy class file và annotation metadata, **không tự chứng minh hợp đồng**. Annotation này là **tự định nghĩa**; không được khẳng định Error Prone, SpotBugs, PMD hay checker khác sẽ tự hiểu ý nghĩa của nó khi chưa cấu hình rule/processor tương ứng.

## 20. Ví dụ test: khi nào test phát hiện lời hứa sai?

Với thư viện JUnit Jupiter được khai báo đúng trong project, có thể kiểm tra:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

final class ContractRiskLabTest {
    @Test
    void brokenViolatesDeclaredPostcondition() {
        assertNotNull(ContractRiskLab.broken("input"));
        // Test này phải FAIL: hàm broken trả null.
    }

    @Test
    void safeReturnsNonNullForNullInput() {
        assertNotNull(ContractRiskLab.safe(null));
    }

    @Test
    void checkedRejectsBrokenReturn() {
        assertThrows(NullPointerException.class,
            () -> ContractRiskLab.checked("input"));
    }
}
```

Đây là **mẫu test**, không phải một phần của file `ContractRiskLab.java`; cần dependency và test runner JUnit riêng nếu chạy. Test đầu cố ý **thất bại**, để chứng minh một hậu điều kiện khai báo sai. Không nên xem sự thất bại của test này là lý do suppress cảnh báo: nó chính là bằng chứng cần sửa triển khai hoặc contract.

### Test biên và test đặc tính

Với hợp đồng “result != null”, kiểm tra ít nhất các lớp input liên quan: `null`, chuỗi rỗng, chuỗi có khoảng trắng, Unicode, giá trị biên và các nhánh tương tác thư viện. Với hợp đồng số học, xét `Integer.MIN_VALUE`, `Integer.MAX_VALUE`, 0, -1 và những điểm đổi dấu. Với contract tài nguyên, test cả đường trả bình thường lẫn ném ngoại lệ.

Test nhiều input chưa tự chứng minh mọi input; nên kết hợp test với checker có quy tắc sound phù hợp, hoặc đặc tả/guard bắt buộc ở boundary.

## 21. Quy trình kiểm chứng một annotation trong dự án Java

Khi gặp annotation lạ hoặc được dùng để “giải quyết cảnh báo”, thực hiện lần lượt:

### Bước 1 — Xác định nguồn và ngữ nghĩa của annotation

Ghi **fully qualified class name**, jar/version, tài liệu và phạm vi áp dụng:

```text
Annotation FQN:
Library/version:
Target:
Retention:
Declared meaning:
Defaults and type-use rules:
```

Không suy luận ý nghĩa từ tên ngắn (`NotNull` có thể đến từ nhiều thư viện). Nếu annotation được dịch qua Kotlin hoặc một ngôn ngữ JVM khác, ghi rõ kiểu/nullability interop và các ngữ nghĩa platform types tương ứng trong phạm vi công cụ.

### Bước 2 — Xác định ai thực thi/kiểm tra

- Java compiler có diagnostic riêng không?
- Annotation processor hay static checker nào được bật **trong build thật**?
- Runtime framework có thực sự kích hoạt validator/interceptor không?
- Công cụ quét **source**, **bytecode** hay cả hai? Retention/target có phù hợp không?
- Rule có hoạt động với code generated, classpath và dependency đang dùng không?

### Bước 3 — Kiểm tra triển khai theo CFG và data-flow

Với pre/postcondition, liệt kê **mọi return, throw và nhánh** liên quan. Với alias/side effects, liệt kê **vị trí heap có thể bị sửa**. Với taint, theo dõi source→propagation→sink; với tài nguyên, theo dõi mở/đóng, owner và exception paths.

### Bước 4 — Xem hợp đồng ở ranh giới override và lời gọi

Ghi rõ caller nào có thể gửi input, callee nào có thể được chọn do đa hình, các default annotation ở package/class/method, và contract có bị siết/yếu sai nguyên tắc thay thế không.

### Bước 5 — Thử phản ví dụ và test điều kiện biên

Đặt câu hỏi: “Nếu lời hứa sai, input/đường gọi tối thiểu nào làm lộ sai?” Thử `null`, empty, overflow, ngoại lệ, resource alias, dependency version khác hoặc call path qua framework. Nếu có thể, tạo regression test không phụ thuộc trạng thái môi trường khó tái hiện.

### Bước 6 — Triển khai kết quả vào CI

Đồng bộ checker và rule set ở IDE/build/CI, lưu commit, JDK, dependency, profile, annotation library, validation provider, compiler flags và phạm vi quét. Với runtime framework, có integration test chứng minh interceptor/validator **thực sự được gọi** trong đường request/transaction tương ứng.

### Bước 7 — Ghi kết luận có mức chắc chắn

| Kết luận | Cần bằng chứng |
| --- | --- |
| **Contract đúng trong phạm vi đã kiểm chứng** | Checker/test/logic phù hợp và giả định rõ |
| **Contract sai** | Đường thực thi/test hoặc chứng minh cho thấy vi phạm |
| **False positive của analyzer** | Chứng minh đường nguy hiểm bất khả thi theo ngữ nghĩa thật |
| **Chưa kết luận** | Thiếu source, thư viện, cấu hình, side effect hoặc timeout |

Một cảnh báo có vẻ sai nhưng chưa tái hiện được không đủ để kết luận false positive. Ngược lại, một annotation được nhiều người dùng không đủ làm bằng chứng nó đúng trong mọi phiên bản triển khai.

## 22. Tích hợp annotation checking trong IDE, build và CI

| Môi trường | Việc hữu ích | Rủi ro cần tránh |
| --- | --- | --- |
| **IDE** | Nhận diagnostic gần vị trí chỉnh sửa, xem hợp đồng trên API và call chain | IDE hiểu annotation nhưng build/CI không bật checker tương ứng |
| **Build cục bộ** | Chạy compile-time check với JDK và dependency cố định | Annotation processor không được bật hoặc bị bỏ qua ở module khác |
| **CI** | Chặn vi phạm hợp đồng mới, lưu report và regression tests | Cache/classpath/rule set khác IDE; suppress làm dashboard trống giả |
| **Integration test** | Xác minh validation, transaction, authorization qua framework thật | Chỉ test phương thức trực tiếp, không đi qua proxy/interceptor cần thiết |

Các công cụ liên quan có vai trò khác nhau:

- **Error Prone** kiểm tra một số mẫu lỗi khi compile; mức đọc annotation phụ thuộc checker/rule cụ thể.
- **NullAway**, **Checker Framework** hoặc hệ checker nullness tương đương có thể đưa ra các quy tắc cho hợp đồng nullness theo phạm vi được cấu hình.
- **SpotBugs** phân tích bytecode qua các detector; cần metadata/classpath và rule tương ứng.
- **PMD** có các rule source/AST và khả năng phân giải symbol/kiểu tùy môi trường.
- **SonarQube** có thể tổng hợp issues và áp quality gate, nhưng kết luận phụ thuộc analyzer và quality profile.

**Không mặc định** những công cụ trên đều hiểu cùng bộ annotation, hoặc một annotation được tool A hỗ trợ thì tool B cũng kiểm chứng nó. Khi so sánh hai kết quả, ghi rõ phiên bản plugin/checker, rule ID, JDK, source set, generated sources, retention và jar thực sự có mặt trên classpath.

### Build không được phép tin metadata sai mà không kiểm tra

Một chiến lược thường hữu ích:

1. Checker kiểm tra **implementation** đối với contract trong mã do nhóm sở hữu.
2. Dependency ngoài được coi là **trusted boundary có tài liệu** hoặc được kiểm tra bổ sung nếu có nguồn/test.
3. API công khai có test hợp đồng tại boundary.
4. Runtime guard cho tiền điều kiện quan trọng mà dữ liệu ngoài có thể vi phạm.
5. CI chạy cùng checks với build chính thức và lưu vết suppression/exception.

Không phải mọi công cụ có chế độ “verify every annotation”; đây là mục tiêu quy trình, phải thiết kế theo khả năng thật của bộ công cụ đang dùng.

## 23. Bài tập thực hành

### Bài A — Tìm đường vi phạm hậu điều kiện

Xét:

```java
static String greeting(String input, boolean guest) {
    if (guest) {
        return "guest";
    }
    return input;
}
```

Giả sử có contract “return non-null”. Hãy xây điều kiện đường đi để kết quả `null`; đưa một input cụ thể làm phản ví dụ. Sau đó đề xuất sửa implementation hoặc làm yếu hợp đồng.

**Đối chiếu:** `guest == false && input == null` dẫn tới return null. Nếu mọi caller đảm bảo `input != null` khi `guest == false` thì cần chứng minh điều đó ở call boundary, không mặc định.

### Bài B — Khác biệt giữa annotation và guard runtime

Chạy `ContractRiskLab`. Vì sao reflection thấy `@NonNullResult` nhưng `broken` vẫn trả null? `Objects.requireNonNull` thay đổi điều gì ở runtime? Muốn một static analyzer kiểm chứng annotation tự định nghĩa thì cần bổ sung gì?

### Bài C — Precondition và override

API cho phép input null và bảo đảm return non-null. Một implementation:

```java
@Override
public String format(String input) {
    return input.toUpperCase();
}
```

Hãy nêu quy tắc thay thế bị vi phạm, input tối thiểu tái hiện, và một implementation phù hợp hợp đồng. Có thể thay thế contract interface không, và cần xem những caller nào?

### Bài D — Validation không tự bật

Một DTO chứa `@NotNull` và `@Size(min=3)` trên `username`. Người học tạo DTO bằng `new` và chuyển trực tiếp đến service. Hãy giải thích vì sao dữ liệu có thể vẫn sai; mô tả một cách **kích hoạt Validator** hoặc validation ở boundary; phân biệt kết quả đó với static nullness checking.

### Bài E — Ngữ cảnh bảo mật

Một nhóm đánh dấu hàm `escapeForHtml` là “sanitized” cho mọi sink. Dữ liệu sau đó đi vào câu SQL ghép chuỗi. Hãy:

1. Chỉ ra giả định contract sai ở đâu.
2. Nêu nguồn taint, vị trí sink và bằng chứng cần thu thập.
3. Đề xuất API thay thế khi giá trị đầu vào là dữ liệu SQL.
4. Giải thích vì sao xóa warning bằng suppression không khắc phục nguy cơ.

### Bài F — Tác dụng phụ và alias

```java
static void reset(java.util.List<String> items) {
    items.clear();
}

static int use() {
    java.util.List<String> a = new java.util.ArrayList<>();
    a.add("x");
    java.util.List<String> b = a;
    reset(b);
    return a.size();
}
```

Hãy đoán kết quả (0), chỉ ra vị trí heap bị ghi, và giải thích vì sao một contract “pure” trên `reset` sẽ làm hỏng suy luận của analyzer. Nếu method nằm trong thư viện ngoài, bạn sẽ kiểm chứng summary bằng cách nào?

### Bài G — Suppression có trách nhiệm

Cho phương thức cast unchecked ở mục 16. Thử xây trường hợp phần tử thật là `Integer` nhưng được dùng như `String`. Ghi bằng chứng vì sao warning có giá trị; trong trường hợp được phép suppress sau một invariant mạnh hơn, hãy mô tả invariant đó và cách test/kiểm tra nó.

### Bài H — Hợp đồng ở ba lớp kiểm tra

Chọn một API thật trong dự án có annotation về nullness, validation, ownership, transaction hoặc authorization. Lập bảng:

| Mục | Bằng chứng cần có |
| --- | --- |
| Annotation | Fully qualified name, jar/version, target/retention |
| Contract | Precondition, postcondition, effects, exceptions |
| Static checking | Rule ID, phạm vi và checker thực sự bật |
| Runtime | Validator/interceptor/guard nào kích hoạt trên đường sử dụng |
| Test | Input biên, regression test, đường lỗi/ngoại lệ |
| Caller/override | Những nơi gọi và triển khai có thể vi phạm |
| Kết luận | Verified within assumptions / violated / needs investigation |

Nếu dự án chưa có checker hoặc chưa có diagnostic, hãy ghi rõ khoảng trống; **không bịa rule ID** và không coi một lần build thành công là chứng minh contract đầy đủ.

### Tiêu chí hoàn thành

| Năng lực | Đạt khi |
| --- | --- |
| Hiểu metadata | Phân biệt annotation được đọc với annotation được thực thi |
| Kiểm tra ngữ nghĩa | Viết được một phản ví dụ cho contract sai |
| Suy luận liên thủ tục | Xác định nghĩa vụ của caller, callee, override |
| Nullness/validation | Không lẫn static nullness với Bean Validation |
| Bảo mật | Phân biệt sanitizer theo sink và validate định dạng |
| Runtime | Kiểm tra guard, framework proxy/interceptor và ngoại lệ |
| Tooling | Lưu được JDK, FQN, jar, rule, classpath và phạm vi quét |

## 24. Các ngộ nhận cần tránh

1. **“Gắn `@NonNull` thì JVM không thể trả null.”** Không; cần code kiểm tra hoặc cơ chế tool/framework phù hợp.
2. **“Retention RUNTIME nghĩa là framework tự chạy validation.”** Chỉ có nghĩa metadata có thể đọc ở runtime.
3. **“Annotation có cùng tên ở hai package chắc chắn có cùng ngữ nghĩa.”** Phụ thuộc đặc tả và checker.
4. **“`@NotNull` của Bean Validation giống hệt type nullness checker.”** Chúng phục vụ cơ chế khác nhau.
5. **“Test pass với một input chứng minh contract đúng cho mọi input.”** Không.
6. **“Checker không báo tức là body được chứng minh đầy đủ.”** Còn phạm vi, dependency, annotation support và giới hạn.
7. **“`@SuppressWarnings` giải quyết tận gốc lỗi.”** Nó tắt diagnostic trong phạm vi hỗ trợ.
8. **“Interface cho phép null nhưng implementation có thể tự đòi non-null.”** Vi phạm khả năng thay thế nếu caller hợp lệ gửi null.
9. **“Chỉ cần kiểm tra return, không cần xét exception và side effects.”** Nhiều contract liên quan heap và exceptional exits.
10. **“`@Transactional` có hiệu lực trên mọi đường gọi.”** Phụ thuộc interceptor/proxy và cấu hình triển khai.
11. **“Hợp đồng sanitizer được dùng cho mọi loại sink.”** Bối cảnh encoding/SQL/HTML/shell khác nhau.
12. **“Nullable ở mức list giống nullable ở mức phần tử.”** Cần phân biệt các vị trí type-use.
13. **“Summary của dependency không thể lỗi thời.”** Thư viện và model có thể thay đổi.
14. **“Annotation sai chỉ gây false positive.”** Một lời hứa quá mạnh có thể **che lỗi thật**.
15. **“Không cần contract vì đã có static analyzer.”** Analyzer thường dựa vào chính những hợp đồng đó ở ranh giới ngoài.

## 25. Câu hỏi tự kiểm tra cuối bài

1. Một annotation được Java compiler chấp nhận có đủ chứng minh hậu điều kiện không? Vì sao?
2. `SOURCE`, `CLASS` và `RUNTIME` retention khác nhau thế nào đối với source/bytecode/runtime checker?
3. Hợp đồng precondition, postcondition và exceptional behavior thuộc trách nhiệm của ai?
4. Một method annotated non-null nhưng có nhánh `return null` có thể tạo false negative nào ở caller?
5. Khi nào contract quá yếu có thể tạo false positive?
6. Vì sao `@NonNull` trong nullness checker và `@NotNull` trong Bean Validation không tự thay thế nhau?
7. Nếu interface chấp nhận null mà override dereference tham số ngay, quy tắc nào bị vi phạm?
8. Một annotation `@Transactional` có thể không có hiệu lực trong tình huống runtime nào?
9. Tại sao hàm trả `InputStream` cần contract về ownership, không chỉ nullness?
10. Annotation sanitizer sai có thể khiến taint analysis bỏ sót đường nguy hiểm như thế nào?
11. `@SuppressWarnings` có làm thay đổi bytecode/logic nghiệp vụ của đoạn cast unchecked không?
12. Trong ví dụ `ContractRiskLab`, reflection và `Objects.requireNonNull` chứng minh hai điều khác nhau như thế nào?
13. Khi analyzer báo vi phạm contract, cần tìm đường đi/giả định gì trước khi phân loại false positive?
14. Nếu IDE hiểu annotation nhưng CI không cảnh báo, nên so sánh những cấu hình và nguồn metadata nào?
15. Tại sao bảo đảm “return non-null” vẫn chưa cho phép suy ra “return không rỗng” hay “return đã được sanitize”?

**Ghi nhớ:** Annotation là **phát biểu về hành vi dự kiến**, không tự động là **bằng chứng của hành vi thật**. Rủi ro lớn nhất xuất hiện khi analyzer, reviewer hoặc framework **tin một contract sai**, hiểu nhầm retention/target, bỏ qua đường kích hoạt runtime, hoặc sử dụng summary không đúng phiên bản/thư viện. Kiểm chứng hợp đồng cần phối hợp **ngữ nghĩa Java/JVM, CFG và luồng dữ liệu, trách nhiệm caller–callee, alias/heap và ngoại lệ, static checker, test biên và runtime guard**, đồng thời ghi rõ các giả định. Khi đã có bằng chứng, annotation trở thành công cụ giúp tài liệu hóa và tự động hóa chất lượng mã; khi không có bằng chứng, nó chỉ là một lời hứa có thể sai.
