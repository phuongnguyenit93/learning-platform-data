# Phân biệt giả định, kiểm tra tĩnh và kiểm tra bắt buộc khi chạy

## 1. Một annotation không tự biến dữ liệu sai thành dữ liệu đúng

Trong Java, lập trình viên thường ghi chú rằng một tham số "không được `null`", một danh sách "không được rỗng", hoặc một giá trị "đã được xác thực". Các ghi chú đó có thể giúp con người, IDE và bộ phân tích tĩnh hiểu ý định thiết kế. Nhưng **phát biểu một điều kiện không đồng nghĩa với việc chương trình sẽ thực thi kiểm tra điều kiện ấy**.

Xét mã minh họa sau, giả sử `@NonNullHint` là annotation do dự án tự định nghĩa:

```java
@interface NonNullHint {}

static int length(@NonNullHint String text) {
    return text.length();
}
```

Chỉ riêng annotation `@NonNullHint` **không khiến trình biên dịch Java chuẩn từ chối `length(null)`**, cũng không tự chèn câu lệnh kiểm tra đầu vào. Nếu `text == null`, phép gọi `text.length()` vẫn ném `NullPointerException` **vì dereference**, không phải vì annotation đã được thực thi.

Để suy luận đúng về công cụ phân tích tĩnh Java, cần phân biệt ba tầng:

1. **Giả định/hợp đồng (assumption/contract):** một tuyên bố về dữ liệu hoặc hành vi được phép; có thể là tiền điều kiện, hậu điều kiện hay bất biến.
2. **Kiểm tra tĩnh (static checking):** công cụ đọc mã nguồn hoặc bytecode, cùng hợp đồng và mô hình, để **cố gắng chứng minh hoặc cảnh báo** trước khi chương trình chạy.
3. **Kiểm tra bắt buộc khi chạy (runtime enforcement):** logic thực sự được thực thi trên đường chạy để kiểm tra điều kiện, từ chối đầu vào sai hoặc ném ngoại lệ.

Bài học **Phân biệt giả định, kiểm tra tĩnh và kiểm tra bắt buộc khi chạy** thuộc chương **Hợp đồng và annotation**, trong module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Đây là cơ sở để hiểu các cảnh báo về `null`, kiểu, luồng dữ liệu, bảo mật và false positive; đồng thời chọn cách tích hợp công cụ vào IDE, build và CI mà không nhầm "đã có annotation" với "đã được bảo vệ khi chạy".

Sau bài học, bạn có thể:

- Phân biệt điều **được hứa**, điều **đã được analyzer kiểm tra**, và điều **runtime thực sự cưỡng chế**.
- Nhận diện annotation nào chỉ cung cấp metadata, annotation nào được một bộ kiểm tra/validator đã cấu hình xử lý.
- Dùng các kiểm tra rõ ràng như `Objects.requireNonNull`, `if` và ngoại lệ để bảo vệ ranh giới dữ liệu.
- Giải thích tại sao giả định sai có thể tạo false negative và mô hình quá bảo thủ có thể sinh false positive.
- Đọc đúng kết quả phân tích trong IDE/build/CI, đặc biệt với lời gọi liên phương thức và dữ liệu không đáng tin cậy.

## 2. Hợp đồng chương trình phát biểu những gì?

Một **hợp đồng (contract)** mô tả quan hệ giữa trạng thái đầu vào, hành vi thực thi và kết quả có thể quan sát. Các dạng thường gặp:

| Dạng hợp đồng | Phát biểu | Ví dụ |
| --- | --- | --- |
| **Tiền điều kiện (precondition)** | Điều kiện cần được đáp ứng trước khi gọi một thao tác theo hợp đồng. | `name != null`, `amount > 0`. |
| **Hậu điều kiện (postcondition)** | Điều được bảo đảm sau khi phương thức **trả về bình thường**, nếu tiền điều kiện và mô hình phù hợp. | `result != null`, `result >= 0`. |
| **Bất biến (invariant)** | Thuộc tính cần đúng ở các thời điểm/trạng thái đã quy định. | `0 <= size && size <= capacity` ở trạng thái hợp lệ của một cấu trúc dữ liệu. |
| **Hợp đồng ngoại lệ** | Điều kiện nào làm thao tác kết thúc bất thường và lỗi được biểu diễn ra sao. | `Objects.requireNonNull(x)` ném `NullPointerException` khi `x == null`. |
| **Hợp đồng hiệu ứng** | Có được sửa heap, gọi callback, thực hiện I/O hay không? | Phương thức thuần túy không thay đổi trạng thái quan sát được theo hợp đồng. |

Ví dụ tiền điều kiện và hậu điều kiện dưới dạng tài liệu:

```java
/**
 * Precondition: input != null.
 * Normal postcondition: result >= 0.
 */
static int countCharacters(String input) {
    return input.length();
}
```

Comment ở đây mô tả **ý định**. `input.length()` chỉ trả số không âm **nếu lời gọi hoàn tất bình thường**; khi `input == null`, lời gọi ném NPE. Nếu người gọi luôn tuân thủ tiền điều kiện, hàm có thể hoạt động hợp lệ mà không có một guard ở entry. Nhưng với đầu vào từ bên ngoài, **không thể dùng việc ghi comment để chứng minh mọi người gọi sẽ tuân thủ**.

### 2.1. Hợp đồng là một mệnh đề có điều kiện, không phải phép thuật

Hãy đọc một phương thức có hợp đồng dưới dạng logic:

```text
Nếu:     tiền điều kiện P đúng khi phương thức bắt đầu,
và:      phương thức kết thúc bình thường,
thì:     hậu điều kiện Q phải đúng khi phương thức trả về.
```

Đây là cách đọc **có điều kiện**; không nói rằng phương thức chắc chắn kết thúc, không ném lỗi hay rằng tiền điều kiện tự được xác thực. Phép phân tích có thể dùng hợp đồng như tiền đề, nhưng một tiền đề chỉ hữu ích khi **có cơ sở để tin nó đúng tại điểm sử dụng**.

### 2.2. Ba nguồn của hợp đồng

- **Ngôn ngữ/runtime:** ràng buộc kiểu và các quy tắc thực thi được Java/JVM quy định, ví dụ phép dereference của tham chiếu `null` ném NPE khi thực hiện.
- **Hợp đồng do dự án hoặc thư viện khai báo:** JavaDoc, annotation, interface và đặc tả API; mức độ được kiểm tra phụ thuộc cấu hình.
- **Giả định của bộ phân tích:** tiền đề về entry point, input, classpath, framework, môi trường đa luồng, native code hay giá trị được coi là đáng tin cậy.

Giả định thứ ba thường **không xuất hiện như một câu lệnh trong chương trình**. Chẳng hạn analyzer được cấu hình "tham số `userId` ở mọi controller luôn khác `null`". Nếu framework thực tế có thể gọi controller với `null`, một kết quả `SAFE` dựa trên giả định đó không bảo đảm cho mọi đường chạy thật.

## 3. So sánh ba tầng: giả định, kiểm tra tĩnh, kiểm tra runtime

| Câu hỏi | Giả định / hợp đồng | Kiểm tra tĩnh | Kiểm tra khi chạy |
| --- | --- | --- | --- |
| Diễn ra khi nào? | Khi thiết kế/đặc tả một API hoặc mô hình. | Trước khi chạy ứng dụng: trong IDE, build, CI hoặc tác vụ quét. | Khi chương trình thực thi đường có phép kiểm tra. |
| Đối tượng quan tâm | Điều **được hứa** sẽ đúng. | Điều có thể **chứng minh/cảnh báo** từ code và mô hình. | Giá trị **thực tế** của lần chạy hiện tại. |
| Có tự chặn đầu vào sai không? | Không, nếu chỉ là lời khai báo. | Không trực tiếp; có thể **chặn build** theo chính sách. | Có, nếu guard thực sự được thực thi và xử lý sai phạm. |
| Lỗi còn có thể lọt không? | Có, nếu người gọi/hệ thống không giữ lời hứa. | Có, do giới hạn mô hình, độ chính xác, rule hoặc phạm vi. | Có, nếu guard thiếu, không chạy hoặc không kiểm tra đúng thuộc tính. |
| Bằng chứng thường gặp | JavaDoc, annotation, đặc tả API. | Diagnostic, proof, abstract state, CFG/path condition. | Ngoại lệ, kết quả validator, nhánh `if`, log/test runtime. |

Một phép kiểm tra có thể xuất hiện ở **nhiều tầng cùng lúc**. Ví dụ:

```java
static String normalize(String text) {
    java.util.Objects.requireNonNull(text, "text");
    return text.trim();
}
```

Tại runtime, `requireNonNull` kiểm tra đầu vào và ném NPE nếu cần. Đồng thời, một analyzer hiểu hợp đồng của `Objects.requireNonNull` có thể suy ra rằng **trên đường tiếp tục bình thường**, `text = NonNull` trước `trim()`. Hai tác dụng không loại trừ nhau: **runtime guard là mã bảo vệ**, còn kết quả tĩnh là một **lập luận dựa trên mã bảo vệ ấy**.

```mermaid
flowchart TD
    A["API nhận dữ liệu ở runtime"] --> B["Hợp đồng: text phải khác null"]
    B --> C["Analyzer đọc code + mô hình"]
    B --> D["Runtime: kiểm tra thật nếu có guard"]
    C --> E["Cảnh báo hoặc chứng minh trong phạm vi giả định"]
    D --> F{"text == null?"}
    F -- "Có" --> G["Ném ngoại lệ / từ chối input"]
    F -- "Không" --> H["Tiếp tục thực thi"]
```

## 4. Annotation Java: metadata không đồng nghĩa cơ chế cưỡng chế

Annotation là một phần của ngôn ngữ Java, được gắn vào khai báo hoặc những vị trí kiểu cho phép, với ngữ nghĩa cụ thể phụ thuộc **định nghĩa annotation và thành phần đọc nó**. Một annotation do người dùng tạo không tự khiến runtime thay đổi hành vi.

Ví dụ sau là một **lớp Java độc lập có thể biên dịch**, minh họa annotation có thể đọc qua reflection nhưng **không áp đặt** quy tắc không `null`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

public class AnnotationMetadataDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.PARAMETER)
    @interface NonNullHint {}

    static int annotatedLength(@NonNullHint String text) {
        return text.length();
    }

    public static void main(String[] args) {
        try {
            System.out.println(annotatedLength(null));
        } catch (NullPointerException ex) {
            System.out.println("NPE từ phép dereference");
        }
    }
}
```

`@Retention(RUNTIME)` cho phép annotation hiện diện đủ để truy vấn bằng reflection ở runtime. Nhưng **có metadata ở runtime không đồng nghĩa JVM tự gọi validator**. Lớp trên ném NPE vì `text.length()`, không phải do `@NonNullHint` đã ngăn `null` ở boundary.

### 4.1. Ba chính sách lưu giữ annotation (*retention*)

| Retention | Annotation có ở đâu? | Có tự thực thi kiểm tra runtime? |
| --- | --- | --- |
| `SOURCE` | Có trong mã nguồn để compiler hoặc công cụ xử lý nguồn đọc; không được giữ trong classfile. | **Không**. |
| `CLASS` | Được ghi vào classfile, nhưng không nhất thiết được cung cấp qua reflection runtime thông thường. | **Không**. |
| `RUNTIME` | Có trong classfile và được cung cấp cho reflection runtime theo quy tắc của annotation. | **Không** — cần code/framework đọc và thực thi quy tắc. |

**Retention** chỉ mô tả mức lưu giữ/khả kiến của metadata; **`@Target`** giới hạn vị trí có thể gắn; **không thuộc tính nào tự biến một lời hứa nullness thành một runtime guard**.

### 4.2. Đừng nhầm mọi annotation `@NotNull` hay `@NonNull` là cùng một loại

Trong hệ sinh thái Java, có nhiều thư viện định nghĩa annotation với tên tương tự: nullness annotations dùng cho static checker, constraints dùng cho validation framework, hay annotation riêng của IDE/build plugin. Chúng **không mặc nhiên tương đương** về package, retention, áp dụng lên generic/type-use, hay cách được kiểm tra.

Ví dụ:

```java
// Minh họa khái niệm: annotation ở đây thuộc thư viện ngoài JDK.
// import org.somepackage.NonNull;
// import jakarta.validation.constraints.NotNull;
```

Không thể kết luận chỉ bằng tên ngắn `@NotNull` rằng `javac` sẽ từ chối lời gọi `foo(null)` hoặc runtime sẽ ném ngoại lệ **tại boundary**. Trước khi tin bất kỳ annotation nào, cần xác định **fully qualified class name**, trình phân tích/validator có hỗ trợ, phạm vi được kích hoạt và cách xử lý lỗi.

### 4.3. Annotation và hợp đồng có thể sai

```java
// Giả sử @NonNullHint ở trên đã được khai báo cho cả method.
// Một bộ kiểm tra tĩnh có thể tin hoặc kiểm tra hợp đồng này;
// Java runtime không tự đảm bảo nó đúng.
```

Nếu một hàm tuyên bố trả về khác `null` nhưng nhánh thực tế trả `null`, kết quả tĩnh có thể phụ thuộc vào việc công cụ **kiểm tra thân hàm** hay **tin annotation như tiên đề**. Tin một hợp đồng sai có thể bỏ sót lỗi ở caller; kiểm tra và báo vi phạm ở nơi khai báo giúp phát hiện vấn đề sớm hơn.

## 5. Kiểm tra tĩnh có nhiều lớp, và không phải tất cả do `javac` thực hiện

Trong build Java, cần tách ba thành phần thường bị gộp chung dưới tên "compiler":

1. **Các quy tắc bắt buộc của ngôn ngữ Java:** `javac` kiểm tra cú pháp, kiểu, khả năng truy cập thành viên, definite assignment và những quy tắc khác do Java quy định. Vi phạm thường làm biên dịch thất bại.
2. **Annotation processors, compiler plugins hoặc static checkers:** công cụ mở rộng có thể đọc annotation hoặc mã nguồn, áp dụng quy tắc nullness/taint/contract và phát warning hoặc error tùy cấu hình. Đây **không phải hành vi mặc định của mọi `javac`**.
3. **Analyzers độc lập:** có thể duyệt source/bytecode, xây CFG/call graph, chạy data-flow/abstract interpretation hoặc symbolic execution, sau đó ghi kết quả vào IDE, build/CI. Một số rule có thể hiểu hợp đồng, số khác không.

Ví dụ `javac` chuẩn thường cho phép đoạn sau biên dịch, mặc dù khi chạy sẽ có NPE:

```java
static int dereferenceNull() {
    String text = null;
    return text.length();
}
```

Điều này **không** có nghĩa compiler không kiểm tra lỗi gì: chẳng hạn sử dụng biến local chưa được gán chắc chắn sẽ vi phạm quy tắc **definite assignment** của ngôn ngữ. Nhưng Java truyền thống **không có quy tắc tổng quát** yêu cầu mọi tham chiếu đều được chứng minh `NonNull` trước dereference. Một nullness checker bổ sung có thể đánh dấu `text.length()` trước khi chương trình chạy.

### 5.1. Kiểm tra tĩnh chứng minh từ code hay tin một assumption?

Xét hai cách phân tích cùng một phương thức:

```java
static int count(String text) {
    return text.length();
}
```

- **Không có hợp đồng đầu vào:** analyzer theo hướng bảo thủ có thể đặt `text = MaybeNull` ở entry và cảnh báo *possible null dereference*.
- **Có giả định `text != null` được áp dụng:** analyzer có thể đặt `text = NonNull` ở entry, rồi chứng minh dereference an toàn **với điều kiện giả định đúng**.

Kết luận thứ hai là **chứng minh có điều kiện**. Nếu một caller ngoài phạm vi phân tích vẫn có thể truyền `null`, không được suy từ kết quả ấy rằng mọi lần chạy của chương trình thực sẽ an toàn. Cần kiểm tra điều kiện ở caller, hợp đồng được framework bảo đảm hay runtime guard ở entry.

### 5.2. Phân tích liên thủ tục: nơi đặt gánh nặng kiểm tra

```java
static int callee(String input) {
    return input.length();
}

static int caller(String value) {
    return callee(value);
}
```

Nếu `callee` có tiền điều kiện `input != null`, trách nhiệm ở **caller** là bảo đảm điều kiện đó khi gọi. Một analyzer liên thủ tục có thể truyền nullness của `value` tới `input` và báo ở callsite hoặc callee. Nếu chỉ phân tích callee dưới giả định hợp đồng đúng, nó có thể **không phát hiện caller vi phạm** khi caller nằm ngoài entry points/call graph.

```mermaid
flowchart LR
    A["Caller: value có thể null"] --> B["Lời gọi callee(value)"]
    B --> C["Precondition: input != null"]
    C --> D["Callee: input.length()"]
    A -. "phải được kiểm tra / chứng minh" .-> C
```

### 5.3. Những yếu tố khiến static checker có kết luận khác nhau

| Yếu tố | Tác động |
| --- | --- |
| **Loại annotation thực sự** | Khác package có thể mang ý nghĩa khác, hoặc không được checker nhận diện. |
| **Classpath và source được đưa vào quét** | Thiếu thân callee hoặc dependency làm summary yếu hoặc thiếu đích gọi. |
| **Default nullness của package/module** | Quy tắc mặc định có thể xem các kiểu tham chiếu là non-null hay unknown theo cấu hình. |
| **Rule bật/tắt, mức độ warning/error** | Một cảnh báo có thể được hiển thị ở IDE nhưng không khiến build fail. |
| **Bổ sung summary/hợp đồng** | Có thể tăng độ chính xác nếu hợp đồng thật; cũng có thể gây false negative nếu sai. |
| **Giới hạn phân tích** | Giới hạn depth, timeout, reflection/native làm kết luận thiếu hoàn chỉnh. |

Để dùng static checking như một **quality gate**, cần cấu hình quy tắc được kiểm tra, mức nghiêm trọng và chính sách thất bại của CI. Câu "đã bật annotation" chưa đủ để nói build sẽ từ chối dữ liệu vi phạm hoặc chương trình có runtime validation.

## 6. Runtime enforcement: kiểm tra phải nằm trên đường thực thi thực tế

**Runtime check** là điều kiện được kiểm tra khi code chạy. Nó có thể ném ngoại lệ, trả lỗi hoặc chuyển sang một nhánh khác. Điểm mấu chốt là **đường thực thi có thực sự đi qua guard trước khi dùng giá trị hay không**.

### 6.1. Dùng `Objects.requireNonNull` cho tiền điều kiện không `null`

```java
import java.util.Objects;

static int validatedLength(String text) {
    Objects.requireNonNull(text, "text");
    return text.length();
}
```

`requireNonNull` kiểm tra tham chiếu trong **lần chạy đó**. Với `text == null`, nó ném `NullPointerException` và chương trình **không tiếp tục bình thường** tới `text.length()`. Với `text != null`, code tiếp tục và có thể dùng giá trị một cách an toàn về null trên nhánh bình thường.

`requireNonNull` **không biến** giá trị null thành một giá trị không null. Nó thực hiện chính sách **fail fast** ở boundary, giúp lỗi rõ nguồn gốc hơn so với để NPE xảy ra sâu bên trong thuật toán.

### 6.2. Dùng `IllegalArgumentException` cho điều kiện giá trị

```java
static int takePrefixLength(String text, int maxLength) {
    java.util.Objects.requireNonNull(text, "text");
    if (maxLength < 0) {
        throw new IllegalArgumentException("maxLength must be >= 0");
    }
    return Math.min(text.length(), maxLength);
}
```

Đoạn code trên cưỡng chế `text != null` và `maxLength >= 0` khi phương thức được gọi. `Math.min(...)` trả kết quả không âm trên đường bình thường với tiền điều kiện ấy. **Không cần annotation nào** để runtime thực hiện hai kiểm tra.

Nên phân biệt:

- `NullPointerException`: một lựa chọn API phổ biến khi tham số tham chiếu bắt buộc không được `null` (như `Objects.requireNonNull`).
- `IllegalArgumentException`: lựa chọn thường gặp khi **giá trị tham số** không hợp lệ, chẳng hạn số âm, chuỗi sai định dạng.
- `IllegalStateException`: lựa chọn thường gặp khi **trạng thái đối tượng** không cho phép thao tác, không nhất thiết do tham số sai.

Việc chọn loại lỗi là một phần **thiết kế hợp đồng API**; runtime không tự quyết định chính sách cho các quy tắc do dự án tự đặt.

### 6.3. Kiểm tra chỉ số bằng điều kiện hoặc API thư viện

```java
static int getAt(int[] data, int index) {
    java.util.Objects.requireNonNull(data, "data");
    java.util.Objects.checkIndex(index, data.length);
    return data[index];
}
```

`Objects.checkIndex(index, length)` kiểm tra `0 <= index < length` và ném `IndexOutOfBoundsException` nếu không thỏa. Ví dụ sử dụng API có từ Java 9. Java vốn đã kiểm tra biên khi thực hiện truy cập mảng; guard rõ ràng **đặt điều kiện bảo vệ trước điểm sử dụng** và có thể giúp error reporting hoặc phân tích tĩnh, chứ không làm phép đọc mảng tự nhiên trở thành hành vi bỏ qua kiểm tra.

### 6.4. Guard có thể nằm sai vị trí

```java
static int wrongOrder(String text) {
    int len = text.length(); // Có thể ném NPE trước khi guard chạy
    java.util.Objects.requireNonNull(text, "text");
    return len;
}
```

Có guard ở **phía sau** không bảo vệ phép dereference ở **phía trước**. Phân tích đúng phải nhạy luồng điều khiển (*flow-sensitive*) để nhận ra thứ tự; một annotation trên method cũng không thay đổi thứ tự runtime này.

### 6.5. `null` và giá trị không hợp lệ là hai thuộc tính khác nhau

```java
static String normalizeUsername(String userName) {
    java.util.Objects.requireNonNull(userName, "userName");
    String normalized = userName.trim();
    if (normalized.isEmpty()) {
        throw new IllegalArgumentException("userName must not be blank");
    }
    return normalized;
}
```

Kiểm tra **khác `null`** không chứng minh chuỗi **khác rỗng**. Kiểm tra **khác rỗng sau `trim()`** không chứng minh mọi thuộc tính bảo mật của chuỗi. Mỗi hợp đồng phải được phát biểu và kiểm tra đúng thuộc tính cần bảo đảm.

## 7. `assert` Java khác với xác thực đầu vào bắt buộc

Java có câu lệnh `assert condition;` hoặc `assert condition : message;`. **Assertion là kiểm tra runtime có thể bật/tắt**, thường dùng để kiểm tra những giả định nội bộ trong khi phát triển; không tương đương với validation bắt buộc ở API boundary.

```java
static int usingAssert(String text) {
    assert text != null : "text must not be null";
    return text.length();
}
```

Theo mặc định trong một cách chạy JVM thông thường, assertions **không bật** nếu không cấu hình. Khi `assert` bị vô hiệu hóa, biểu thức điều kiện không được đánh giá để thực hiện kiểm tra, và `text == null` vẫn có thể dẫn tới NPE ở `length()`. Khi bật assertion bằng `-ea` hoặc `-enableassertions` cho lớp/phạm vi phù hợp, câu lệnh assertion thất bại sẽ ném `AssertionError`.

```bash
# Khi lưu trong một lớp chạy được, ví dụ ContractDemo:
java ContractDemo
java -ea ContractDemo
```

**Cảnh báo:** `-ea` là tùy chọn của JVM cho lớp/nhóm lớp phù hợp; không phải một biến đổi tại thời điểm biên dịch làm cho `assert` luôn chạy. Một ứng dụng có thể được triển khai ở môi trường **không bật** assertions, nên không được dùng `assert` làm bảo vệ duy nhất cho đầu vào đến từ HTTP, mạng, file, database hoặc người dùng.

### 7.1. `assert` với tác dụng phụ gây hành vi không nhất quán

```java
int counter = 0;
assert ++counter > 0;
System.out.println(counter);
```

Khi assertion bị tắt, biểu thức `++counter` không chạy và `counter` vẫn là `0`; khi bật assertion, `counter` có thể thành `1`. Đừng đưa **logic làm thay đổi trạng thái chương trình** vào biểu thức assertion. Đây là một lý do quan trọng để chỉ dùng assertion cho việc kiểm tra bất biến đã được chương trình bảo đảm bằng logic khác, không dùng nó như bước nghiệp vụ bắt buộc.

### 7.2. Giả định `assume` trong analyzer không phải câu lệnh `assert` của Java

Một số bộ giải symbolic execution có thao tác hoặc API riêng kiểu `assume(x != null)`: nó **thu hẹp tập trạng thái được phân tích** sang những trạng thái thỏa điều kiện. Nếu không có runtime guard tương ứng, `assume` **không chặn** người gọi thật truyền `null`.

```text
Phân tích: assume(input != null)
→ bỏ các đường input == null khỏi mô hình đang xét.

Runtime: Objects.requireNonNull(input)
→ nếu input == null, ném NPE trên lần chạy đó.
```

Java **không có từ khóa `assume` tổng quát** với ý nghĩa chuẩn như trong một số công cụ xác minh. Khi thấy `assume`, cần biết nó là mô hình, một API của framework kiểm thử hay một hàm tự viết; không được suy luận rằng nó tự cưỡng chế hợp đồng ở sản phẩm được deploy.

## 8. Validation framework: annotation có thể được thực thi nếu có bộ kích hoạt

Ví dụ về **Jakarta Validation** dùng các annotation như `@NotNull`, `@Size` để khai báo ràng buộc; một **Validation provider** phù hợp và lời gọi validation hoặc tích hợp framework sẽ đánh giá chúng. Những annotation này **không được thực thi tự động chỉ vì có mặt trong source**.

```java
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public class CreateUserRequest {
    @NotNull
    @Size(min = 1, max = 40)
    public String username;
}
```

**Lưu ý:** `jakarta.validation.*` không phải package có sẵn trong mọi JDK thuần túy. Ví dụ cần dependency API và provider Validation tương thích; đây là ví dụ **sử dụng thư viện ngoài** chứ không phải chương trình JDK độc lập.

Một đường kiểm tra tường minh có thể là:

```java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;
import java.util.Set;

static void check(CreateUserRequest request) {
    java.util.Objects.requireNonNull(request, "request");
    ValidatorFactory factory = Validation.buildDefaultValidatorFactory();
    try {
        Validator validator = factory.getValidator();
        Set<ConstraintViolation<CreateUserRequest>> violations =
                validator.validate(request);
        if (!violations.isEmpty()) {
            throw new IllegalArgumentException("Invalid request: " + violations.size());
        }
    } finally {
        factory.close();
    }
}
```

Ở đây **lời gọi `validator.validate(request)` mới kích hoạt quá trình đánh giá constraint** cho đối tượng và nhóm ràng buộc phù hợp. Sau đó, chính code `if (!violations.isEmpty())` chọn chính sách từ chối. Nếu không có lời gọi/đường framework tương đương, đối tượng vẫn có thể chứa `username == null` mà JVM không tự động ném lỗi chỉ vì trường được đánh dấu `@NotNull`.

### 8.1. Ràng buộc `@NotNull` và `@Size` không giống nhau

Với quy tắc Jakarta Validation thông thường:

- `@NotNull` yêu cầu giá trị khác `null`, **không** khẳng định chuỗi có ký tự.
- `@Size(min = 1, max = 40)` kiểm tra kích thước với các loại được hỗ trợ, nhưng **`null` được xem là hợp lệ đối với ràng buộc `@Size`**; dùng kèm `@NotNull` nếu cần cấm `null`.
- Chuỗi toàn khoảng trắng có độ dài lớn hơn `0` có thể vượt qua `@Size(min = 1)`; nếu muốn cấm chuỗi trắng, cần constraint hoặc kiểm tra phù hợp với yêu cầu ấy.

Đây là ví dụ cho thấy **các constraint kiểm tra những thuộc tính khác nhau**. Không nên diễn đạt `@Size(min=1)` thành "đã bảo đảm khác null và hợp lệ với mọi mục đích".

### 8.2. Tự động gọi validator trong framework là điều kiện cấu hình, không phải luật Java

Một framework có thể tích hợp validation tại boundary như controller, binder hoặc method interception khi có annotation/cấu hình đúng. Nhưng cần kiểm tra **version, cách đăng ký validator, điểm kích hoạt, groups và luồng gọi**. Không thể suy ra mọi lần gọi Java trực tiếp tới một method đều được validation chỉ vì method ấy có constraint annotation.

Một số cơ chế AOP/proxy chỉ áp dụng validation cho lời gọi **đi qua proxy**; lời gọi nội bộ trực tiếp hoặc tạo đối tượng ngoài container có thể không đi qua interceptor. Điều này tùy framework và cấu hình, nên phải xác minh thực tế thay vì coi là quy tắc chung cho mọi thư viện.

### 8.3. `@Valid` là chỉ thị duyệt kiểm tra lồng nhau, không phải một bảo đảm độc lập

Trong Jakarta Validation, `@Valid` có thể chỉ định *cascaded validation* đối với đối tượng liên quan khi một lượt validation được thực hiện. Bản thân việc thêm `@Valid` **không tự sinh** một lượt validation khi không có validator hoặc điểm tích hợp phù hợp.

Một request được kiểm tra tại HTTP boundary có thể hợp lệ ở đầu vào nhưng sau đó bị code nội bộ thay đổi thành trạng thái vi phạm. Để duy trì bất biến dài hạn, cần chọn đúng thiết kế đối tượng, kiểm tra tại thao tác sửa hoặc bất biến dữ liệu; một lần validation tại entry **không bảo đảm vĩnh viễn** mọi trạng thái sau đó còn hợp lệ.

## 9. Một số annotation có tác dụng kiểm tra ở build — nhưng tác dụng nào?

Nói "annotation chỉ là metadata" sẽ **không chính xác nếu hiểu là mọi annotation đều không tạo hiệu ứng công cụ**. Java và những extension của build có một số annotation được compiler hoặc processor xử lý với quy tắc cụ thể. Điều cần phân biệt là **ai xử lý** và **nó thực hiện loại kiểm tra nào**.

### 9.1. `@Override` được compiler kiểm tra

```java
class Base {
    void work() {}
}

class Child extends Base {
    @Override
    void work() {}
}
```

`@Override` được `javac` hiểu theo quy tắc ngôn ngữ: nếu phương thức **không thực sự override/implement** phương thức phù hợp, compiler sẽ phát lỗi. Như vậy, annotation này có **hiệu ứng kiểm tra tĩnh tại biên dịch**. Nhưng nó **không** chứng minh `work()` không ném NPE hay không ghi sai dữ liệu; phạm vi được kiểm tra là quan hệ override.

### 9.2. `@FunctionalInterface` và `@SuppressWarnings` không giống runtime guard

```java
@FunctionalInterface
interface Action {
    void run();
}
```

`@FunctionalInterface` yêu cầu khai báo interface thỏa định nghĩa functional interface theo Java; compiler có thể từ chối khai báo sai. `@SuppressWarnings` hướng compiler hoặc công cụ nhận diện nó **giảm hoặc ẩn những warning phù hợp**, nhưng không sửa lỗi gốc và không chèn phép kiểm tra runtime.

**Không suy luận rằng annotation nào cũng gây lỗi biên dịch khi hợp đồng bị vi phạm** chỉ vì có ví dụ `@Override`. Cần đọc ngữ nghĩa từng annotation và những bộ xử lý được bật.

### 9.3. Processor có thể sinh code, nhưng phải kiểm tra code sinh ra

Một số thư viện/code generation tool có annotation hoặc cơ chế làm phát sinh **mã bổ sung**, ví dụ thêm kiểm tra `null` vào phương thức được xử lý ở build. Khi ấy, runtime có thể được cưỡng chế bởi **mã đã sinh** nếu pipeline biên dịch thực sự áp dụng biến đổi ấy.

Tuy nhiên, đây là hành vi của **bộ xử lý cụ thể**, không phải quy tắc mặc định của JVM đối với mọi annotation `@NonNull`. Khi cần xác thực, hãy xem tool được kích hoạt hay không, cấu hình build, bytecode đã biên dịch, kết quả test và hành vi khi gọi từ code không qua framework.

## 10. Runtime guard là nguồn thông tin cho phân tích luồng dữ liệu

Một analyzer flow-sensitive có thể dùng các lệnh kiểm tra thật để thu hẹp trạng thái ở từng vị trí CFG. Điều này giải thích vì sao việc **cài đặt guard rõ ràng** đôi khi vừa nâng độ an toàn ở runtime vừa giảm false positive.

### 10.1. Sau `requireNonNull`, chỉ đường bình thường mới tiếp tục

```java
static int count(String text) {
    java.util.Objects.requireNonNull(text, "text");
    return text.length();
}
```

Giả sử `text = MaybeNull` tại entry. Analyzer biết hợp đồng của `requireNonNull` có thể tạo hai đường:

```text
Path 1: text == null  -> requireNonNull ném NPE.
Path 2: text != null  -> requireNonNull trả bình thường,
                         text = NonNull tại text.length().
```

Nói "`count(null)` an toàn" là **sai** nếu hiểu là gọi hàm không ném exception; `count(null)` ném NPE. Nhưng nói "dereference tại `text.length()` không nhận `null` trên đường tới được" lại là **đúng theo mô hình**. Kết luận của analyzer luôn cần gắn với **vị trí lỗi và loại thuộc tính**.

### 10.2. Bắt ngoại lệ có thể tạo thêm đường xử lý

```java
static int fallback(String input) {
    try {
        return count(input);
    } catch (NullPointerException ex) {
        return 0;
    }
}
```

`fallback(null)` có thể trả `0` do bắt NPE. Tuy nhiên, **bắt mọi `NullPointerException` không phải cách tối ưu để xác thực đầu vào**: nếu `count` về sau có thêm một NPE do lỗi lập trình khác, `fallback` cũng có thể che lỗi ấy. Một guard cụ thể như `if (input == null) return 0;` thường diễn đạt ý định rõ hơn. Trình phân tích cần xét cả **cạnh bình thường và cạnh ngoại lệ** khi theo dõi tác dụng của lời gọi.

### 10.3. Nullness thay đổi theo thời gian

```java
static int changed(String input, boolean clear) {
    if (input == null) return 0;
    if (clear) input = null;
    return input.length();
}
```

Kiểm tra đầu đảm bảo `input != null` tại một điểm; phép gán trên nhánh `clear == true` làm trạng thái thành `Null` ngay trước dereference. Một analyzer chỉ giữ "đã từng kiểm tra `input != null`" nhưng không theo dõi **transfer của phép gán** sẽ bỏ sót lỗi. Một hợp đồng hoặc annotation ở đầu phương thức cũng không tự duy trì tính không `null` sau các phép gán lại.

### 10.4. Không phải mọi lần đọc trường cho cùng kết quả

```java
class SharedConfig {
    volatile String endpoint = "service";

    int length() {
        if (endpoint != null) {
            return endpoint.length();
        }
        return 0;
    }
}
```

Nếu một luồng khác có thể gán `endpoint = null` giữa **hai lần đọc trường volatile**, lần đọc đầu khác `null` nhưng lần đọc thứ hai là `null`. `volatile` có những bảo đảm về visibility và ordering, **không biến kiểm tra-rồi-dùng thành thao tác nguyên tử**.

Với tình huống này, đọc một **snapshot local** rồi kiểm tra và dùng cùng snapshot là một cách tránh NPE từ việc trường bị cập nhật giữa hai lần đọc:

```java
int length() {
    String snapshot = endpoint;
    return snapshot == null ? 0 : snapshot.length();
}
```

Một annotation `@NonNull` trên trường mutable không giải quyết được vấn đề đồng thời nếu runtime vẫn có thể ghi `null`. Đây là ví dụ hợp đồng, luồng dữ liệu và mô hình concurrency cần được xem cùng nhau.

### 10.5. Tác dụng phụ của lời gọi có thể phá bất biến tạm thời

```java
class Session {
    String token = "active";

    void invalidate() {
        token = null;
    }

    int size() {
        if (token == null) return 0;
        invalidate();
        return token.length();
    }
}
```

Sau `if`, `token` được biết không `null`; sau `invalidate()`, trường bị sửa thành `null`. Muốn kết luận chính xác, analyzer cần hiểu **method summary / heap effects** của lời gọi, không chỉ xem annotation trên `token`. Điều tương tự còn khó hơn khi tác dụng phụ đến từ native code hoặc callback framework chưa được mô hình hóa.

## 11. Hợp đồng theo nhiều phương thức và nguyên tắc thay thế

Hợp đồng có thể được hiểu như trách nhiệm của **hai phía**:

- **Caller:** thiết lập tiền điều kiện trước khi gọi.
- **Callee:** thực hiện hành vi và bảo đảm hậu điều kiện đã hứa khi trả về bình thường, trong các giả định được nêu.

### 11.1. Sai vì caller tin rằng callee sẽ kiểm tra

```java
static int countLetters(String text) {
    return text.length(); // Tiền điều kiện hợp đồng: text != null.
}

static int api(String rawInput) {
    return countLetters(rawInput);
}
```

Nếu `rawInput` có thể là `null`, và `countLetters` chỉ **hứa** yêu cầu non-null chứ không **cưỡng chế** ở boundary, `api(null)` vẫn gây NPE. Giải pháp tùy thiết kế: `api` xác thực đầu vào theo quy tắc API, hoặc `countLetters` tự bảo vệ boundary của mình. Một static checker có hỗ trợ precondition nên cảnh báo tại **caller** vi phạm nếu nó truy theo luồng dữ liệu đủ chính xác.

### 11.2. Sai vì callee hứa hậu điều kiện mà không giữ lời

```java
static String fetchName(boolean found) {
    if (found) return "guest";
    return null;
}

static int useName(boolean found) {
    return fetchName(found).length();
}
```

Nếu thư viện hoặc annotation **tuyên bố** `fetchName` luôn trả về `NonNull` trên mọi đường trả bình thường, lời hứa ấy **sai** trong ví dụ với `found == false`. Analyzer chỉ tin hậu điều kiện mà **không xem thân hàm** có thể bỏ sót NPE ở `useName(false)`. Analyzer kiểm tra consistency của declaration và implementation có cơ hội phát hiện **vi phạm hợp đồng tại nguồn**.

### 11.3. Override không được làm hợp đồng khó dùng hơn một cách tùy tiện

Xét interface và implementation:

```java
interface LabelService {
    String label(String input);
}

class StrictLabelService implements LabelService {
    @Override
    public String label(String input) {
        java.util.Objects.requireNonNull(input, "input");
        return input.toUpperCase();
    }
}
```

Nếu hợp đồng của `LabelService.label` **cho phép `input == null`**, implementation trên lại **từ chối** `null`: nó đã tăng yêu cầu của **tiền điều kiện** so với giao diện. Trong thiết kế hợp đồng theo nguyên tắc thay thế (*Liskov substitution*), một implementation không nên **tăng cường tiền điều kiện** hoặc **làm yếu hậu điều kiện** của kiểu cơ sở theo cách phá vỡ người gọi hợp lệ.

**Chú ý:** Java compiler không tự suy ra hay kiểm tra mọi vi phạm kiểu hợp đồng hành vi này. `@Override` xác nhận quan hệ override, **không** chứng minh compatibility về nullness hoặc tác dụng phụ. Một số nullness checker có thể kiểm tra luật kế thừa hợp đồng nếu được cấu hình và có annotation tương ứng.

### 11.4. Hậu điều kiện chỉ đúng trên đường trả bình thường

```java
static String checked(String input) {
    return java.util.Objects.requireNonNull(input);
}
```

Có thể phát biểu hợp đồng **"nếu `checked` trả về bình thường thì kết quả khác `null`"**; không thể phát biểu **"hàm luôn trả kết quả không `null` cho mọi đầu vào"** nếu `input` có thể `null`, vì trường hợp ấy hàm **ném NPE**. Phân tích static và API documentation cần giữ rõ nhánh bình thường/ngoại lệ.

## 12. Bảo vệ ranh giới tin cậy bằng nhiều lớp kiểm tra

Trong hệ thống thực, input có thể đến từ HTTP, CLI, file, cơ sở dữ liệu, message broker hay thư viện bên thứ ba. Dữ liệu này có thể không thỏa hợp đồng nội bộ. Một thiết kế có thể dùng các tầng:

```text
Đầu vào bên ngoài
    │
    ▼
Parse / xác minh cấu trúc dữ liệu
    │
    ▼
Runtime validation tại boundary (từ chối giá trị sai)
    │
    ▼
Giá trị đã được kiểm tra trong một phạm vi xác định
    │
    ▼
Domain/service/repository
    │
    └─ Static checker có thể kiểm tra lời gọi tuân thủ hợp đồng
```

### 12.1. "Đã kiểm tra một lần" cần ràng buộc phạm vi và thời gian

Nếu một đối tượng mutable được xác thực ở controller rồi bị service sửa trường, các bất biến có thể không còn đúng. Vì vậy:

- **Tại boundary:** kiểm tra dữ liệu đến từ nguồn không đáng tin cậy.
- **Trong đối tượng nghiệp vụ:** thiết kế constructor/factory/setter giữ bất biến, hoặc kiểm tra trước các thao tác quan trọng.
- **Giữa các phương thức:** mô tả hợp đồng đủ rõ và kiểm tra caller–callee với static analysis khi có thể.
- **Trước sink nhạy cảm:** áp dụng biện pháp an toàn đúng thuộc tính, không chỉ dựa vào việc input không `null`.

### 12.2. Annotation là nguồn dữ liệu cho chứng minh, không phải giấy thông hành

Một annotation có thể là **đầu vào của phép suy luận**: nếu `input` được khai báo non-null và công cụ tin hợp đồng, nó có thể loại đường `input == null`. Nhưng để kết quả có ý nghĩa với runtime, phải biết **ai bảo đảm contract** và bằng cơ chế nào: compile-time proof tại mọi caller, runtime guard ở mọi entry point, hoặc một giả định về environment được xác minh độc lập.

Nếu một plugin gọi trực tiếp method ngoài luồng HTTP/controller vốn có validator, hợp đồng cần được áp dụng **trên đường gọi plugin** nữa, hoặc method phải tự bảo vệ. Không được mặc định mọi caller đều đi qua một interceptor nhất định.

## 13. Bảo mật: dữ liệu non-null hoặc valid vẫn có thể nguy hiểm

Một lỗi bảo mật thường liên quan đến **tính chất dữ liệu và cách dữ liệu được sử dụng**, không chỉ việc dữ liệu có thỏa một constraint hình thức hay không. Ví dụ một `String` khác `null`, có độ dài dưới 40 và không rỗng **vẫn có thể chứa ký tự đặc biệt** gây thay đổi cú pháp SQL nếu được ghép trực tiếp vào truy vấn.

### 13.1. Mẫu sai: coi validation cấu trúc như SQL sanitization

```java
import java.sql.SQLException;
import java.sql.Statement;

static void findUser(Statement statement, String userInput)
        throws SQLException {
    java.util.Objects.requireNonNull(statement, "statement");
    java.util.Objects.requireNonNull(userInput, "userInput");
    if (userInput.length() > 40) {
        throw new IllegalArgumentException("Input too long");
    }

    statement.executeQuery(
        "SELECT id FROM users WHERE name = '" + userInput + "'");
}
```

Các guard ở đầu đã cưỡng chế **`statement != null`**, **`userInput != null`** và **độ dài tối đa 40** trên đường bình thường. Nhưng chúng **không khử khả năng input làm thay đổi cấu trúc SQL** khi nối chuỗi trực tiếp. Nếu `userInput` đến từ nguồn không đáng tin cậy, đây vẫn là mẫu có nguy cơ **SQL injection**.

### 13.2. Mẫu an toàn hơn: parameterized query

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void findUserSafely(Connection connection, String userInput)
        throws SQLException {
    java.util.Objects.requireNonNull(connection, "connection");
    java.util.Objects.requireNonNull(userInput, "userInput");

    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, userInput);
        try (ResultSet results = statement.executeQuery()) {
            while (results.next()) {
                System.out.println(results.getLong("id"));
            }
        }
    }
}
```

`PreparedStatement` với placeholder giúp tách **cấu trúc SQL** khỏi **giá trị dữ liệu** cho tham số giá trị. `@NotNull`, `Objects.requireNonNull` hoặc một rule kiểm tra độ dài không thay thế được điều đó. Một static taint analyzer cần theo dõi **source** (input không đáng tin), **flow** (phép nối, truyền tham số) và **sink** (API SQL), đồng thời xét khả năng đường đến sink có chạy được không.

### 13.3. Phân biệt ba loại hợp đồng trong cùng một luồng

| Loại điều kiện | Ví dụ | Nó không chứng minh được điều gì? |
| --- | --- | --- |
| **Nullness** | `userInput != null` | Không đảm bảo input đúng định dạng hoặc an toàn cho SQL. |
| **Validation cấu trúc/nghiệp vụ** | `1 <= length <= 40` | Không tự khử taint hoặc loại mọi payload nguy hiểm. |
| **Sử dụng API an toàn** | Placeholder của `PreparedStatement` cho dữ liệu | Không tự chứng minh người gọi có quyền truy vấn, hay query đúng nghiệp vụ. |

Một thiết kế đúng có thể cần **tất cả** các loại kiểm tra tương ứng. Không nên áp dụng chữ "validated" như một nhãn chung rồi suy ra mọi thuộc tính bảo mật đều đã được bảo đảm.

### 13.4. Đường gọi không đi qua validator có thể phá giả định bảo mật

Nếu một controller đã kiểm tra request nhưng service có thể được gọi trực tiếp bởi **message handler, scheduled job, CLI, unit test hoặc plugin**, source của service không nhất thiết luôn đến từ controller. Một analyzer chỉ giả định "service input đã validated" mà không chứng minh tất cả entry point đều đi qua validation có thể bỏ sót dữ liệu sai hoặc nguy hiểm ở những đường khác.

Đây là lý do phân tích **liên phương thức, call graph, entry points và mô hình framework** có vai trò thiết yếu khi dùng hợp đồng trong đánh giá bảo mật.

## 14. Giả định sai ảnh hưởng soundness và false negative ra sao?

Các bộ phân tích tĩnh thường phải **xấp xỉ** hành vi chương trình. Đôi khi công cụ đặt một giả định như "tham số này non-null" hoặc "method này không có side effects" để giảm số đường cần xét. Nếu giả định **thật sự đúng**, suy luận có thể mạnh hơn. Nếu giả định **sai**, việc loại đường có thể khiến bộ phân tích **bỏ sót lỗi thật**.

### 14.1. Một giả định có thể loại nhầm đường NPE

```java
static String sometimesNull(boolean exists) {
    return exists ? "ok" : null;
}

static int read(boolean exists) {
    return sometimesNull(exists).length();
}
```

Nếu một hợp đồng bên ngoài **khẳng định nhầm** `sometimesNull` luôn trả `NonNull`, analyzer tin hợp đồng có thể không báo ở `read(false)`. Runtime vẫn ném NPE khi `exists == false`. Đây là ví dụ **false negative do tiền đề sai**.

Ngược lại, analyzer không biết thân hàm và xử lý kết quả như `MaybeNull` có thể báo *possible NPE*. Nếu triển khai thực luôn trả non-null, cảnh báo có thể là false positive. Không thể đánh giá hai tình huống mà **không xem hợp đồng có đáng tin hay không**.

### 14.2. Unknown effect cũng có hai cách xử lý, hai loại rủi ro

```java
class Holder {
    String value = "ready";
}

static native void modify(Holder holder);

static int risky(Holder holder) {
    if (holder == null || holder.value == null) return 0;
    modify(holder);
    return holder.value.length();
}
```

Nếu `modify` là native implementation có thể sửa `holder.value` thành `null`, analyzer giả định "no side effects" sẽ **bỏ sót** NPE. Nếu analyzer bảo thủ coi hàm có thể sửa trường đó, nó có thể cảnh báo; nếu bản native thực tế không sửa trường, cảnh báo là **false positive do xấp xỉ**.

Annotation hoặc summary "pure"/"does not mutate" chỉ có giá trị khi **được kiểm chứng đối với phiên bản implementation** đang chạy. Cả reflection, dynamic class loading và native code đều có thể khiến thân hàm vắng mặt trong phân tích Java source/bytecode.

### 14.3. `SAFE`, `POTENTIAL`, `CONFIRMED` và `UNKNOWN`

| Nhãn khái niệm | Bằng chứng phù hợp | Điều không được suy ra |
| --- | --- | --- |
| **`SAFE` theo thuộc tính và phạm vi** | Có chứng minh đúng trong mô hình với các giả định đã nêu. | Không đồng nghĩa mọi đầu vào/deployment đều được bảo vệ nếu giả định sai. |
| **`POTENTIAL` / warning** | Miền xấp xỉ chứa trạng thái có thể lỗi, chưa có witness xác thực. | Không khẳng định lỗi thực sự xảy ra. |
| **`CONFIRMED` / witness** | Có đường/đầu vào chứng minh lỗi theo tiêu chí xác nhận. | Không khẳng định công cụ đã tìm hết mọi lỗi khác. |
| **`UNKNOWN` / `INCOMPLETE`** | Timeout, path bị cắt, thư viện chưa mô hình hóa, không giải được ràng buộc. | Không được coi như đã chứng minh an toàn. |

Đây là **nhãn khái niệm để đọc kết quả**, không phải một hệ thống trạng thái chuẩn của mọi analyzer. Kết quả phải được diễn giải theo **loại rule, ngữ nghĩa cảnh báo và tài liệu của công cụ thực tế**.

### 14.4. Độ chính xác của mô hình Java cũng quan trọng

```java
static boolean alwaysGreater(int x) {
    return x + 1 > x;
}
```

Trong số nguyên toán học, biểu thức luôn đúng. Với `int` Java, `x = Integer.MAX_VALUE` làm phép cộng tràn về `Integer.MIN_VALUE` nên biểu thức `false`. Một checker dùng đại số số nguyên không chặn và cho rằng nhánh `false` không khả thi đã đặt **mô hình sai cho Java**, tạo nguy cơ bỏ sót. Tương tự, cần xét autounboxing, short-circuit, `try/catch`, aliasing, concurrency và thứ tự đánh giá khi suy luận dựa trên hợp đồng.

## 15. Tích hợp vào IDE, build và CI mà không ngộ nhận về bảo đảm

Một đội phát triển thường kết hợp **annotation**, **static checking** và **runtime checks**. Nhưng mỗi cơ chế phải có **phạm vi và nơi kích hoạt** được kiểm chứng.

| Môi trường | Mục tiêu chính | Điều cần xác minh |
| --- | --- | --- |
| **IDE** | Cảnh báo sớm, giải thích code có thể vi phạm hợp đồng. | Plugin/checker được bật, annotation được nhận diện, rule nào chạy? |
| **Compile/build** | Áp dụng kiểm tra bắt buộc khi tạo artifact. | Compiler plugin/processor/analyzer có chạy thật, và warning có làm build fail theo policy không? |
| **CI** | Kiểm tra nhất quán và lưu kết quả phục vụ review. | Cùng JDK, classpath, rule, version tool; tách finding với analysis incomplete. |
| **Runtime** | Bảo vệ boundary với dữ liệu thực tế. | Guard, validator hoặc interceptor có thực sự chạy trên đường gọi liên quan? |

### 15.1. Tránh một build "xanh" nhưng thiếu lớp kiểm tra

Giả sử nhóm ghi `@NonNull` trên mọi tham số, IDE có cảnh báo nhờ plugin, nhưng pipeline CI chỉ chạy `javac` tiêu chuẩn mà không bật nullness checker tương ứng. Một lời gọi truyền `null` có thể **vẫn được biên dịch**. Khi đó "CI xanh" chỉ chứng minh rằng những kiểm tra **được cấu hình trong CI** đã qua, không chứng minh hợp đồng nullness đã được kiểm tra toàn dự án.

Ngược lại, nếu CI có một checker bắt lỗi gọi API với `null`, **build fail là một chính sách kiểm tra tĩnh**; điều ấy không có nghĩa runtime tự chèn guard bảo vệ ứng dụng khỏi mọi người gọi ngoài phạm vi checker.

### 15.2. Kiểm tra cấu hình có hoạt động thật hay không

Một cách xác minh trong dự án thử nghiệm là tạo **mẫu lỗi có chủ đích**:

```java
static int sourceOfWarning() {
    String value = null;
    return value.length();
}
```

Nếu nhóm kỳ vọng rule NPE phát warning/error, hãy kiểm tra **lượt quét đã cấu hình** có thật sự phát hiện mẫu đó không. Cần phân biệt `javac` thuần với checker chuyên dụng, vì compiler chuẩn không nhất thiết phát hiện NPE runtime tại mã như trên. Thí nghiệm cần được giữ trong môi trường thử nghiệm riêng và **không đưa lỗi cố ý vào code sản phẩm**.

Một ví dụ khác là unit/integration test gọi endpoint với request vi phạm constraint để xác minh framework **trả lỗi như thiết kế**, thay vì chỉ khẳng định đã gắn `@NotNull`.

### 15.3. Ba câu hỏi cho một hợp đồng trong code review

1. **Ai bảo đảm tiền điều kiện?** Caller đã được kiểm tra bằng static proof, hay boundary có guard thực tế?
2. **Ai xác minh hậu điều kiện?** Callee được checker kiểm tra hay annotation chỉ được tin như một lời hứa?
3. **Đường thực thi nào có thể đi vòng qua kiểm tra?** Entry point khác, gọi trực tiếp không qua proxy, code mutable sau validation, reflection hoặc native?

Nếu không trả lời được, hợp đồng chỉ nên được xem là một **giả định/đặc tả chưa được xác nhận**, không phải bằng chứng an toàn.

### 15.4. Chỉ suppress khi đã có lập luận về đường đi

Khi một công cụ báo *possible NPE* nhưng ta tin rằng API contract đã được giữ, không nên suppress ngay. Trước hết xác định:

- Có đường runtime nào thực sự cho giá trị `null` đi vào callsite không?
- Có annotation hay summary nào đang **được tin** nhưng không được kiểm tra không?
- Có guard chỉ chạy ở một số entry point hoặc sau điểm dereference không?
- Có lời gọi native/heap mutation/aliasing làm giả định cũ không còn hợp lệ không?
- Công cụ có ghi `UNKNOWN`, giới hạn độ sâu, thiếu dependency hoặc rule bị tắt không?

Nếu đường lỗi đã được chứng minh không khả thi trong phạm vi rõ ràng, có thể ghi nhận false positive và suppress đúng phạm vi theo quy trình dự án. Nếu chưa biết, cần thêm bằng chứng hoặc bảo vệ runtime trước khi coi cảnh báo đã được xử lý.

## 16. Thí nghiệm Java độc lập: lời hứa và kiểm tra thật

Ví dụ sau chạy với JDK tiêu chuẩn, **không phụ thuộc thư viện Validation ngoài**. Nó dùng một annotation do dự án tự định nghĩa, một phương thức chỉ có lời hứa, và một phương thức có guard:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Objects;

public class ContractLayersDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.PARAMETER)
    @interface NonNullHint {}

    static int promiseOnly(@NonNullHint String text) {
        return text.length();
    }

    static int checked(String text) {
        Objects.requireNonNull(text, "text");
        return text.length();
    }

    static int safeFallback(String text) {
        if (text == null) return 0;
        return text.length();
    }

    public static void main(String[] args) {
        System.out.println(safeFallback(null)); // 0

        try {
            promiseOnly(null);
        } catch (NullPointerException ex) {
            System.out.println("promiseOnly: NPE khi dereference");
        }

        try {
            checked(null);
        } catch (NullPointerException ex) {
            System.out.println("checked: NPE từ guard");
        }
    }
}
```

Lưu trong `ContractLayersDemo.java`, sau đó chạy trong thư mục thí nghiệm riêng:

```bash
javac ContractLayersDemo.java
java ContractLayersDemo
```

Kết quả dự kiến:

```text
0
promiseOnly: NPE khi dereference
checked: NPE từ guard
```

**Giải thích theo từng tầng:**

- `@NonNullHint` chỉ là **metadata** được định nghĩa trong ví dụ. Nó không chặn `promiseOnly(null)`.
- `promiseOnly(null)` ném NPE **khi dereference** `text.length()`. Việc nó ném NPE không phải bằng chứng annotation đã được cưỡng chế.
- `checked(null)` ném NPE **ngay tại `Objects.requireNonNull`**, trước khi sử dụng giá trị.
- `safeFallback(null)` chủ động **trả `0`**, thể hiện một chính sách nghiệp vụ khác với fail-fast.

Ba phương thức đều có thể được phân tích tĩnh, nhưng mức cảnh báo tùy checker và cấu hình. **Một lần chạy với vài đầu vào không chứng minh mọi hành vi khác đều an toàn**; tác dụng của thí nghiệm là tách rõ nguồn gốc điều kiện và điểm kiểm tra.

## 17. Bài tập tự kiểm tra

Với mỗi trường hợp, hãy trả lời **(a) điều được tuyên bố, (b) điều công cụ có thể kiểm tra trước khi chạy, (c) điều runtime thực sự cưỡng chế**. Các ví dụ độc lập với nhau; một số đoạn cần được đặt trong lớp Java hợp lệ hoặc thêm dependency tương ứng khi thực hành.

### Bài 1 — Annotation do dự án tự định nghĩa

```java
@interface NonNullHint {}

static int length(@NonNullHint String s) {
    return s.length();
}
```

Chỉ có khai báo annotation như trên, `javac` chuẩn có bắt buộc từ chối `length(null)` không? Nếu chạy, lỗi xảy ra do đâu? Có cần runtime guard không nếu API muốn từ chối `null` rõ ràng ở entry?

### Bài 2 — Một annotation được giữ đến runtime

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.PARAMETER)
@interface Required {}
```

`RetentionPolicy.RUNTIME` bảo đảm gì? Nó có làm JVM tự động kiểm tra `@Required` khi gọi phương thức không? Nếu không, thành phần nào phải kiểm tra?

### Bài 3 — `assert` không phải validation bắt buộc

```java
static int count(String s) {
    assert s != null;
    return s.length();
}
```

Chuyện gì xảy ra với `count(null)` khi assertions bị tắt? Khi bật `-ea`, kết quả có thể khác thế nào? Có nên dùng `assert` làm bước duy nhất bảo vệ input HTTP không?

### Bài 4 — Guard ở sai vị trí

```java
static int beforeCheck(String s) {
    int n = s.length();
    java.util.Objects.requireNonNull(s, "s");
    return n;
}
```

Với `s == null`, guard có bảo vệ được dereference không? Một static analyzer flow-sensitive nên báo ở đâu?

### Bài 5 — `@NotNull` và `@Size` trong Jakarta Validation

Giả sử một trường `username` có `@Size(min = 1, max = 30)` nhưng không có `@NotNull`. Nếu giá trị là `null`, constraint kích thước có coi là vi phạm không theo quy tắc Jakarta Validation thông thường? Nếu không có provider hoặc lời gọi validation, annotation tự ném ngoại lệ khi gán trường không?

### Bài 6 — Annotation ở phương thức nhưng lời hứa bị phá

```java
static String getName(boolean found) {
    return found ? "alice" : null;
}

static int use(boolean found) {
    return getName(found).length();
}
```

Giả sử một annotation/hợp đồng khai báo rằng `getName` luôn trả `NonNull` khi trả bình thường. Có đúng không? Analyzer chỉ tin hợp đồng mà không kiểm tra thân hàm có thể mắc lỗi gì?

### Bài 7 — Validation chỉ chạy ở một số entry point

Một controller tự động gọi Jakarta Validation cho `CreateUserRequest`, nhưng một scheduled job tự tạo request và gọi thẳng service, không qua controller. Có thể dựa vào `@NotNull` trên request để khẳng định dữ liệu service luôn hợp lệ không? Nêu cách làm chắc chắn hơn.

### Bài 8 — Kiểm tra `null` không giải quyết SQL injection

```java
static void lookup(Statement statement, String input) throws SQLException {
    java.util.Objects.requireNonNull(input);
    statement.executeQuery("SELECT * FROM users WHERE name = '" + input + "'");
}
```

Giả sử `statement` khác `null` và `input` không đáng tin cậy. `requireNonNull` đã bảo đảm những gì? Còn nguy cơ bảo mật nào? Nên thay phần truy vấn bằng cơ chế nào?

### Bài 9 — Hậu điều kiện trên đường bình thường

```java
static String checked(String s) {
    return java.util.Objects.requireNonNull(s);
}
```

Khẳng định nào chính xác hơn: "`checked` luôn trả về giá trị non-null" hay "nếu `checked` trả bình thường, kết quả non-null"? Vì sao?

### Bài 10 — `@Override` có chức năng gì?

```java
class Parent {
    void process() {}
}

class Child extends Parent {
    @Override
    void proces() {} // tên bị gõ sai
}
```

`javac` chuẩn có lý do để báo lỗi biên dịch không? Lỗi này có nghĩa compiler đã kiểm tra hợp đồng nullness hoặc nghiệp vụ của phương thức không?

### Bài 11 — Phép kiểm tra bị vô hiệu khi có đua dữ liệu

```java
class Shared {
    volatile String message = "hello";

    int size() {
        if (message != null) return message.length();
        return 0;
    }
}
```

Nếu luồng khác có thể gán `message = null`, có thể xảy ra NPE ở `message.length()` không? `volatile` đã giúp điều gì, và biện pháp sửa đơn giản là gì?

### Bài 12 — CI xanh nhưng thiếu nullness checker

Nhóm gắn nullness annotation trên toàn dự án và IDE cảnh báo khi truyền `null`; CI chỉ chạy `javac` thuần không có checker tương ứng. Có thể kết luận build xanh là bằng chứng tất cả caller tuân thủ tiền điều kiện non-null không? Cần kiểm tra những gì trong pipeline?

### Bài 13 — `UNKNOWN` khác với `SAFE`

Một analyzer dùng summary rằng `NativeBridge.fetch()` trả `NonNull`, nhưng không có thân native trong các artifact được quét. Lượt quét cũng bị timeout ở một số đường gọi reflection. Được tuyên bố mọi đường dereference kết quả đều an toàn không? Cần ghi rõ giả định và những phần chưa kiểm tra như thế nào?

### Bài 14 — Hợp đồng của override

Interface `Formatter.format(String)` hứa chấp nhận cả `null` và trả chuỗi khác `null`; một implementation lại ném NPE khi input `null`. Vấn đề thiết kế hợp đồng là gì? `@Override` có tự phát hiện nó không?

<details>
<summary>Đáp án và giải thích</summary>

1. **Không.** Annotation tự định nghĩa không tạo quy tắc nullness mặc định cho `javac`. `length(null)` ném NPE tại `s.length()`. Nếu API muốn từ chối `null` rõ ở entry, dùng guard như `Objects.requireNonNull(s)` hoặc một cơ chế validation thật sự được gọi.
2. `RUNTIME` làm metadata có thể được truy vấn qua reflection theo quy tắc của Java, **không** tự thực thi validation. Cần code, processor/runtime library hoặc framework được cấu hình đọc annotation và áp dụng ràng buộc tương ứng.
3. Khi assertions tắt, điều kiện không được kiểm tra và `s.length()` ném NPE. Khi bật assertion phù hợp, `assert s != null` ném `AssertionError` trước dereference. **Không** dùng `assert` làm guard duy nhất cho dữ liệu bên ngoài vì nó có thể bị vô hiệu hóa.
4. Không. Phép `s.length()` chạy **trước** `requireNonNull`; với `s == null`, NPE xảy ra trước guard. Analyzer nên đánh dấu nguy cơ ngay tại `s.length()` và không coi guard ở sau là bằng chứng bảo vệ trước đó.
5. Với Jakarta Validation thông thường, `@Size` **coi `null` là hợp lệ**, nên cần `@NotNull` nếu muốn cấm `null`. Không có validator/provider và không có điểm kích hoạt, annotation **không tự ném lỗi** khi gán trường.
6. Sai: khi `found == false`, `getName` trả `null` bình thường. Một analyzer **tin hợp đồng sai** có thể bỏ sót NPE ở `use(false)`. Cần kiểm tra thân/hậu điều kiện hoặc bảo vệ callsite.
7. Không. Scheduled job có thể bỏ qua đường validation của controller. Có thể kiểm tra tại service boundary, dùng factory/constructor duy trì bất biến, hoặc bảo đảm mọi entry point thực sự gọi validator và có kiểm thử xác nhận.
8. `requireNonNull(input)` chỉ cưỡng chế input khác `null` trên đường tiếp tục; không kiểm tra `statement` ở ví dụ và không bảo đảm input an toàn cho SQL. Vẫn có nguy cơ SQL injection do nối chuỗi. Dùng `PreparedStatement` với placeholder và setter phù hợp cho giá trị.
9. Phát biểu thứ hai chính xác: **nếu trả bình thường thì kết quả khác `null`**. Khi `s == null`, `requireNonNull` ném NPE nên không có đường trả bình thường.
10. Có. `@Override` yêu cầu phương thức override/implement được một thành viên phù hợp; `proces()` sai tên nên compiler báo lỗi. Nó **không** chứng minh nullness hay thuộc tính nghiệp vụ của `process()`.
11. Có. Hai phép đọc trường volatile có thể thấy hai giá trị khác nhau nếu luồng khác ghi `null` ở giữa. `volatile` hỗ trợ visibility/order, **không làm check-then-use nguyên tử**. Lấy `String snapshot = message`, rồi kiểm tra và dùng chính `snapshot` giúp tránh tình huống này trong ví dụ với `String`.
12. Không. CI xanh chỉ nói các kiểm tra **đã chạy** thành công. Cần xác minh checker tương thích annotation được kích hoạt trong build/CI, rule có chạy và có chính sách failure thích hợp; runtime boundary cũng cần guard nếu có caller ngoài phạm vi kiểm tra tĩnh.
13. Không thể khẳng định tổng quát. Kết quả tin summary chỉ đúng khi hợp đồng của native thực sự được bảo đảm; các đường reflection bị timeout là phần **chưa kiểm chứng**. Nên ghi rõ native summary, phiên bản binary, entry points, classpath, timeout và trạng thái `UNKNOWN`/`INCOMPLETE`.
14. Implementation đã **tăng tiền điều kiện** so với interface vì không còn chấp nhận `null`, phá khả năng thay thế một cách hợp lệ theo hợp đồng. `@Override` chỉ xác nhận quan hệ override, không tự kiểm tra hợp đồng nullness hành vi này.

</details>

## 18. Tổng kết: một lời hứa cần cả người bảo đảm và cơ chế kiểm chứng

**Giả định/hợp đồng** mô tả điều **được hứa**; **kiểm tra tĩnh** cố chứng minh hoặc phát hiện vi phạm trước khi chạy trong một mô hình; **kiểm tra runtime** thực sự đánh giá điều kiện trên đường thực thi hiện tại. Annotation có thể giúp khai báo hợp đồng, được checker xử lý, hoặc được framework validation đọc; nhưng **chỉ nhìn thấy annotation không đủ để khẳng định có runtime enforcement**.

Với Java, phải phân biệt `javac` kiểm tra ngôn ngữ, các checker bổ sung kiểm tra nullness/luồng dữ liệu, guard như `Objects.requireNonNull`, assertion có thể tắt bằng cấu hình JVM và validation framework chỉ chạy khi được kích hoạt. Hậu điều kiện thường nói về **đường trả bình thường**; một lời gọi native, alias, luồng khác hoặc phép gán sau guard có thể làm thông tin trước đó mất hiệu lực.

Khi tích hợp công cụ phân tích tĩnh vào **IDE, build và CI**, hãy hỏi ba câu: **ai khai báo hợp đồng, ai kiểm tra hợp đồng trước khi chạy, và mã nào bảo đảm điều kiện ở runtime?** Sau đó kiểm tra phạm vi analyzer, caller–callee, framework, classpath và những kết quả `UNKNOWN`. Sự phân biệt này giúp không bỏ sót lỗi do tin giả định sai, giảm false positive do thiếu mô hình guard và thiết kế hệ thống có ranh giới tin cậy rõ ràng.
