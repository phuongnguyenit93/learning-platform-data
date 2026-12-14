# Nguyên nhân cảnh báo sai từ thiếu kiểu, hợp đồng hoặc mô hình thư viện

Một công cụ phân tích tĩnh Java có thể báo rằng `result.length()` gây `NullPointerException`, dù lập trình viên biết `result` được tạo bởi một API luôn trả chuỗi không `null`. Cảnh báo ấy **có thể là false positive** nếu công cụ không nhìn thấy thông tin kiểu, không hiểu hợp đồng của API, hoặc không có mô hình hành vi thư viện tương ứng. Nhưng cũng có trường hợp cảnh báo hoàn toàn **đúng** vì hợp đồng chỉ là giả định, API có overload khác, hoặc thư viện thật không thực hiện điều người viết mã tưởng.

Để xử lý đúng, không nên dừng ở câu “tool thiếu thông minh”. Cần tìm **mắt xích thông tin bị thiếu**: analyzer không biết *đang gọi đúng phương thức nào*, không biết *phương thức hứa điều gì*, hay biết chữ ký nhưng không biết *thân phương thức tác động thế nào*. Ba kiểu thiếu sót đó liên quan nhau nhưng đòi hỏi cách sửa khác nhau.

Chủ đề này thuộc chương **Cảnh báo sai và bỏ sót** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Bài học tập trung vào phân tích tĩnh mã nguồn và bytecode Java, luồng điều khiển, nullability, taint, heap/alias, khả năng false positive và false negative, cùng quy trình kiểm chứng khi sử dụng công cụ trong IDE, build và CI.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **thiếu thông tin kiểu và khả năng phân giải lời gọi**, **thiếu hợp đồng API**, **thiếu hoặc sai mô hình thư viện**.
2. Giải thích vì sao một lời gọi chưa biết có thể được xấp xỉ bảo thủ thành `MAYBE_NULL`, `UNKNOWN` hoặc “có thể thay đổi heap”.
3. Chứng minh bằng đường đi cụ thể khi nào một cảnh báo NPE hoặc taint là **false positive**, thay vì chỉ dựa vào trực giác.
4. Nhận biết các **false negative** phát sinh khi công cụ giả định quá lạc quan về return, side effects, sanitizer hoặc các đích gọi ảo.
5. Phân biệt **type declaration**, **annotation**, **precondition**, **postcondition**, **effect summary** và hành vi thực của thư viện.
6. Phân tích ví dụ về `Objects.requireNonNullElse`, `Optional`, overload `String.valueOf`, thư viện ngoài và dynamic dispatch.
7. Lập quy trình sửa đúng tầng: classpath/type resolution, annotation/contract, library model, rule configuration, hoặc code lỗi thật.
8. Tái hiện và quản trị false positive bằng regression cases, metadata phiên bản và quality gate phù hợp.

## 2. False positive là kết luận có bằng chứng, không phải cảm giác

Giả sử một luật cảnh báo “receiver có thể `null` tại lời gọi `s.length()`”.

- **True positive (TP):** Có một đường thực thi hợp lệ đi tới `length()` với `s == null` trong phạm vi chương trình đang xét.
- **False positive (FP):** Luật phát cảnh báo nhưng **không có** đường thực thi hợp lệ gây đúng điều kiện lỗi đó theo hợp đồng và môi trường đã xác định.
- **False negative (FN):** Có lỗi thật thuộc loại/đối tượng kiểm tra nhưng công cụ không phát cảnh báo.
- **Chưa xác minh (unknown):** Chưa đủ bằng chứng để khẳng định TP hay FP. Một library call mờ nghĩa hoặc một đường bị timeout thường thuộc nhóm này.

Một cảnh báo khó tái hiện **không tự động là FP**. Lỗi có thể chỉ xuất hiện với dữ liệu hiếm, nhánh ngoại lệ, một phiên bản thư viện nhất định hoặc thứ tự sự kiện khó gặp.

### 2.1. Cảnh báo có thể đúng trong xấp xỉ nhưng sai với chương trình thật

Với phân tích trừu tượng bảo thủ, tập trạng thái công cụ suy ra thường là **siêu tập** của trạng thái thật:

\[
\operatorname{Reachable}_{\text{concrete}}(p)
\subseteq
\gamma(\operatorname{State}_{\text{abstract}}(p)).
\]

Nếu một vùng `UNKNOWN` được diễn giải là “có thể `null`”, analyzer có thể không chứng minh được an toàn và báo dư. Đó là **cái giá của việc giữ cả những khả năng chưa thể loại trừ**, không phải bằng chứng runtime thực sự trả `null`.

Ngược lại, nếu công cụ tùy tiện coi kết quả từ lời gọi chưa biết là `NON_NULL` để giảm cảnh báo, nó có thể bỏ mất một đường lỗi thật. **Giảm số cảnh báo không đồng nghĩa tăng độ đúng đắn.**

### 2.2. Hai tầng của lời tuyên bố

| Điều ta biết | Cách nói đúng | Không được tự suy ra |
| --- | --- | --- |
| Analyzer có `MAYBE_NULL` ở điểm dùng | “Mô hình chưa loại được khả năng null.” | “Có chắc đầu vào làm chương trình NPE.” |
| Tài liệu API quy định trả non-null | “Theo hợp đồng, kết quả không null nếu tiền điều kiện thỏa.” | “Mọi implementation/version đều tuân hợp đồng.” |
| Test với 10 đầu vào đều không NPE | “Chưa tái hiện với 10 đầu vào đó.” | “Không tồn tại đường NPE.” |
| Có nhân chứng với input và môi trường hợp lệ | “Có đường lỗi thật trong phạm vi đã xác minh.” | “Lời gọi luôn lỗi.” |
| Thư viện không có mã để phân tích | “Thiếu mô hình/hành vi cần thiết.” | “Thư viện an toàn hoặc không có side effect.” |

## 3. Ba thiếu sót cốt lõi và ranh giới giữa chúng

Một lời gọi có thể được mô tả dưới ba lớp:

```text
1. TYPE / RESOLUTION
   receiver là kiểu gì?
   gọi overload nào?
   các implementation runtime nào có thể nhận lời gọi?

2. CONTRACT
   caller phải bảo đảm điều gì?
   callee hứa gì về kết quả, ngoại lệ, nullability?
   tác dụng phụ nào được phép?

3. LIBRARY MODEL / IMPLEMENTATION SEMANTICS
   thực tế callee/constructor làm gì?
   return phụ thuộc tham số nào?
   source, sink, sanitizer, side effect, heap, exceptional path nào?
```

### 3.1. Bảng chẩn đoán nhanh

| Loại thiếu sót | Dấu hiệu thường thấy | Hệ quả có thể xảy ra | Hướng điều tra |
| --- | --- | --- | --- |
| **Thiếu kiểu** (*type information*) | Unresolved symbol, missing class, unknown receiver, overload không xác định | Nhiều đích gọi giả, mất quan hệ kiểu/nullability | Kiểm tra source set, classpath, bytecode/JDK target, generics, build |
| **Thiếu hợp đồng** (*contract*) | Tool thấy method nhưng không biết precondition/postcondition | Kết quả trả về bị xem `MAYBE_NULL`; nhánh ngoại lệ không rõ | Javadoc, annotation, API specification, caller obligations |
| **Thiếu mô hình thư viện** (*library model*) | Tool có chữ ký nhưng không theo được return, taint hoặc heap effects | Cảnh báo dư hoặc bỏ sót trên đường liên phương thức | Library summary, body/bytecode, model pack, source/sink/propagator |
| **Mô hình sai hoặc lỗi thời** | Cùng API nhưng version cập nhật có hành vi khác | Cả FP và FN, đôi khi bảo đảm không sound | Đối chiếu phiên bản JAR/JDK và summary thực |
| **Cấu hình/phạm vi sai** | Class có mặt khi compile nhưng không có khi analyzer chạy | Lời gọi bị hạ thành unknown, thiếu đường dữ liệu | Xác định target, dependency scope, exclusions, timeout |

Không nên xem các hàng là những nguyên nhân hoàn toàn độc lập. Ví dụ **thiếu classpath** khiến không phân giải được đúng kiểu; từ đó analyzer không thể chọn **đúng hợp đồng** và **đúng mô hình** của phương thức. Việc sửa classpath có thể khôi phục cả ba lớp.

```mermaid
flowchart TD
    A["Một cảnh báo có vẻ dư"] --> B{"Phân giải đúng kiểu và đích gọi?"}
    B -->|"Không"| C["Kiểm tra classpath, overload, dispatch, JDK"]
    B -->|"Có"| D{"Có hợp đồng API đáng tin?"}
    D -->|"Không"| E["Kiểm tra pre/postcondition, annotation, exception"]
    D -->|"Có"| F{"Analyzer áp dụng đúng library model?"}
    F -->|"Không / không rõ"| G["Kiểm tra summary, taint, heap effects, version"]
    F -->|"Có"| H["Xét path/alias và bằng chứng runtime"]
    C --> I["Phân tích lại với thông tin đã xác minh"]
    E --> I
    G --> I
    H --> I
    I --> J{"Có đường lỗi thật?"}
    J -->|"Có"| K["Fix lỗi thật"]
    J -->|"Không và có chứng minh"| L["FP: sửa model/rule hoặc suppress hẹp"]
    J -->|"Chưa biết"| M["Giữ trạng thái cần xác minh"]
```

## 4. Thiếu thông tin kiểu: không biết chính xác đang gọi API nào

Java có hệ thống kiểu tĩnh, nhưng một analyzer không nhất thiết nhận được đầy đủ thông tin của compiler. Phân tích có thể thiếu JAR, dùng sai JDK target, không thấy generated classes, không phân giải generic signature hoặc không suy ra được mọi implementation của lời gọi ảo.

### 4.1. Chữ ký và đích gọi quyết định cách diễn giải

```java
static void send(Formatter formatter, String input) {
    String result = formatter.format(input);
    consume(result);
}
```

Chỉ từ chữ ký minh họa:

```java
interface Formatter {
    String format(String value);
}
```

ta không biết `format` trả `null` hay không, có sửa field, có trả nguyên đầu vào hay không. Nếu runtime có nhiều implementation:

```java
final class SafeFormatter implements Formatter {
    @Override
    public String format(String value) {
        return value == null ? "" : value.strip();
    }
}

final class NullableFormatter implements Formatter {
    @Override
    public String format(String value) {
        return null;
    }
}
```

thì việc chứng minh `result != null` phụ thuộc **đích gọi thực sự có thể xảy ra**. Nếu caller luôn tạo `new SafeFormatter()`, một phân tích phân giải kiểu/points-to đủ chính xác có thể loại `NullableFormatter`; nếu caller nhận implementation tùy ý từ plugin, **không được loại** đích trả null chỉ vì tên “Formatter”.

### 4.2. Thiếu classpath có thể tạo cảnh báo dư

Giả sử dependency chứa implementation duy nhất của `Formatter` được gọi tại runtime, nhưng analyzer không có bytecode/summary đó:

```text
Runtime:
    caller -> SafeFormatter.format -> non-null String

Analyzer (dependency unresolved):
    caller -> unknown Formatter.format -> MAYBE_NULL
    result.length() -> possible NPE
```

Nếu chứng minh được ứng dụng chỉ có `SafeFormatter` ở mọi đường liên quan và API trả non-null, finding NPE có thể là FP. Trước khi kết luận, phải xét injection framework, reflection, alternate implementations và cách đóng gói production.

### 4.3. Overload resolution: ví dụ rất dễ hiểu sai

```java
static String fromCharArray(char[] chars) {
    // Khi chars == null, overload nhận char[] không trả "null":
    return String.valueOf(chars);
}

static String fromObject(char[] chars) {
    // Ép kiểu làm chọn overload nhận Object.
    return String.valueOf((Object) chars);
}
```

Với `chars == null`:

- `String.valueOf(char[])` chọn **overload nhận mảng ký tự**; nó có thể ném `NullPointerException` khi cần đọc mảng.
- `String.valueOf(Object)` chọn **overload nhận Object**; theo hợp đồng API, với tham chiếu `null` nó trả chuỗi `"null"` khác null.

Phân tích dựa vào tên **`valueOf`** mà không biết overload có thể báo sai hoặc bỏ sót lỗi. **Thông tin kiểu tham số tại thời điểm gọi** là yếu tố quyết định lựa chọn.

### 4.4. Boxing và unboxing thay đổi vị trí lỗi

```java
static int toPrimitive(Integer count) {
    return count; // Unboxing có thể NPE nếu count == null.
}

static Integer keepWrapper(Integer count) {
    return count; // Không unbox; có thể trả null.
}
```

`int` không biểu diễn `null`, nhưng đường chuyển từ `Integer` nullable sang `int` vẫn có thể gây NPE. Nếu một analyzer không nhìn thấy phép unboxing trong source/bytecode, việc dùng kiểu trả primitive để khẳng định “không NPE” ở toàn lời gọi là sai.

### 4.5. Generics, type erasure và nullability

`List<String>` nói về **kiểu phần tử theo hệ thống kiểu của Java**, không mặc nhiên khẳng định mọi phần tử khác null. Java cho phép:

```java
java.util.List<String> names = new java.util.ArrayList<>();
names.add(null); // Java type system thông thường không cấm.
```

Tương tự, generic signature có thể bị xóa trong bytecode và analyzer phải tái tạo quan hệ kiểu bằng metadata còn lại. Thiếu thông tin generic có thể làm widening tập đích, nhưng **khôi phục generic chính xác cũng chưa đủ để suy ra non-null** nếu chưa có annotation/contract tương ứng.

### 4.6. Kiểu nào thực sự bị thiếu?

| Kiểu thông tin | Ví dụ | Rủi ro khi thiếu |
| --- | --- | --- |
| Kiểu tĩnh của receiver | `service` là implementation nào? | Mở rộng call graph, gộp return |
| Kiểu tham số/overload | `String.valueOf(char[])` hay `valueOf(Object)`? | Hiểu sai hành vi null |
| Kiểu trả về | `int`, `Integer`, `String` | Mất quan hệ NPE do unboxing |
| Generic signature | `Optional<String>`, `List<String>` | Mất chính xác về dữ liệu và đích gọi |
| Kiểu runtime khả dĩ | Proxy, subclass, `ServiceLoader` | Không biết callee thực |
| Classpath/module metadata | Dependency, JDK, generated implementation | Unresolved symbol, model không khớp |

## 5. Thiếu hợp đồng API: biết phương thức nhưng không biết điều nó bảo đảm

Một phương thức có thể có chữ ký rõ ràng nhưng để hiểu đúng luồng dữ liệu, analyzer còn cần **hợp đồng**:

- **Precondition:** Điều caller phải bảo đảm để lời gọi hợp lệ.
- **Postcondition trên đường bình thường:** Giá trị trả về và trạng thái sau khi lời gọi hoàn thành.
- **Exceptional postcondition:** Khi ném ngoại lệ, hiệu ứng nào có thể đã xảy ra?
- **Frame/effect condition:** Những vùng heap/tài nguyên nào có thể bị thay đổi?
- **Nullability:** Tham số/return/field có cho phép `null` không?
- **Quan hệ:** Return phụ thuộc đối số/receiver thế nào?

Không nên đồng nhất **chữ ký** với **hợp đồng**. `String normalize(String)` không tự nói trả về non-null, trong khi hợp đồng rõ ràng có thể nói “trên mọi đường return bình thường, kết quả khác null”.

### 5.1. Ví dụ `Objects.requireNonNullElse`

```java
static int safeLength(String input) {
    String normalized = java.util.Objects
            .requireNonNullElse(input, "guest");
    return normalized.length();
}
```

Theo hợp đồng Java API `Objects.requireNonNullElse`, nếu đối số thứ nhất khác null thì trả nó; nếu null thì trả fallback **phải khác null**, nếu cả hai null thì ném `NullPointerException`. Trong đoạn trên, fallback là literal `"guest"` khác null.

Trên đường hoàn thành bình thường, bất biến là:

\[
normalized \neq null.
\]

Một analyzer có model chính xác có thể suy ra `normalized.length()` không NPE do receiver null. Một analyzer chỉ biết `requireNonNullElse` trả kiểu `String` nhưng không có hậu điều kiện có thể cho `normalized = MAYBE_NULL` và báo dư.

**Phân biệt FP với khả năng lỗi khác:** ví dụ này chứng minh thuộc tính nullability tại `length()`, không chứng minh phương thức luôn hoàn tất hoặc mọi dòng trong hệ thống an toàn.

### 5.2. Bảng trạng thái cho `requireNonNullElse`

| `input` | `defaultObj` | Kết quả của API |
| --- | --- | --- |
| Khác null | Bất kỳ, kể cả null | Trả `input` khác null |
| Null | Khác null | Trả `defaultObj` khác null |
| Null | Null | Ném `NullPointerException`, không có return bình thường |

Chính **phân biệt normal/exceptional return** giúp analyzer kết luận đúng. Không được tạo summary sai kiểu “luôn trả chuỗi fallback” hoặc “không bao giờ ném ngoại lệ” cho mọi đầu vào.

### 5.3. Ví dụ `Objects.requireNonNull` trong CFG

```java
static int afterGuard(String name) {
    java.util.Objects.requireNonNull(name, "name");
    return name.length();
}
```

Ngữ nghĩa quan trọng:

```text
Nếu name == null:
    requireNonNull ném NPE -> không tới length()

Nếu name != null:
    requireNonNull trả bình thường -> name != null
    length() an toàn đối với receiver null
```

Một analyzer không có **exception-aware contract** có thể hợp đường null vào vị trí sau lời gọi, rồi cảnh báo `name.length()`. Đó là FP nếu chứng minh được không có đường bình thường tới `length()` khi name null.

```mermaid
flowchart TD
    A["name chưa biết nullability"] --> B["Objects.requireNonNull(name)"]
    B -->|"name == null"| C["NPE, đường ngoại lệ"]
    B -->|"name != null"| D["Đường bình thường: NON_NULL"]
    D --> E["name.length(): không NPE do receiver"]
```

### 5.4. `Optional` và hợp đồng không null trên normal return

```java
static int optionalLength(String input) {
    String value = java.util.Optional.ofNullable(input)
            .orElse("anonymous");
    return value.length();
}
```

`Optional.ofNullable(input)` trả `Optional` rỗng khi input null; `orElse("anonymous")` trả giá trị có trong `Optional` hoặc fallback khác null. Vì fallback là literal, `value` khác null trên đường trở về trong ví dụ.

Tuy nhiên:

```java
static String maybeNull(String input, String fallback) {
    return java.util.Optional.ofNullable(input).orElse(fallback);
}
```

nếu cả `input` và `fallback` null, kết quả có thể null. Vì vậy **không được khai báo model tổng quát rằng `Optional.orElse` luôn trả non-null**. Hậu điều kiện phụ thuộc **đối số và trạng thái Optional**.

### 5.5. Annotation chỉ có giá trị khi được hiểu và tuân thủ

```java
// Ký hiệu minh họa: annotation được công cụ/framework cụ thể định nghĩa.
@NonNull
String loadLabel(String key);
```

Chữ `@NonNull` không phải một cơ chế cưỡng chế runtime chung của Java. Một số công cụ hiểu annotation theo hệ sinh thái riêng; những annotation có tên giống nhau vẫn có thể khác về:

- Có áp cho **tham số, return, field, type use** hay không;
- Có ý nghĩa tiền điều kiện hay hậu điều kiện;
- Có được compiler, IDE hoặc analyzer kiểm tra không;
- Có bao phủ lời gọi qua thư viện đã biên dịch không;
- Có áp dụng cho mọi override và implementation không.

Nếu annotation nói “trả non-null” nhưng thư viện thực sự đôi khi trả null, **tin tuyệt đối vào annotation** có thể gây FN. Nếu analyzer không đọc annotation đáng tin và coi return là `MAYBE_NULL`, nó có thể báo FP. Muốn sử dụng annotation làm bằng chứng, cần kiểm tra **định nghĩa, nguồn gốc, phiên bản, caller/callee và việc thực thi hợp đồng**.

### 5.6. Hợp đồng của interface không thay thế kiểm tra implementation

```java
interface LabelProvider {
    // Giả định có một contract được kiểm chứng: return non-null.
    String label();
}
```

Nếu một implementation vi phạm contract và trả null, ứng dụng vẫn có thể NPE. Một bộ phân tích **assume–guarantee** có thể dựa vào pre/postconditions, nhưng kết quả chỉ có giá trị khi:

1. Implementation được **chứng minh tuân thủ** hoặc được tin cậy hợp lý theo chính sách;
2. Mọi đích gọi runtime thuộc phạm vi được bao phủ;
3. Mã sử dụng không vi phạm tiền điều kiện;
4. Dependency và artifact runtime khớp với bản hợp đồng đã kiểm tra.

**Thiếu bằng chứng implementation không nên bị che bằng cách thêm `@NonNull` tùy ý.** Đó có thể đổi FP thành FN.

## 6. Thiếu mô hình thư viện: chữ ký đúng nhưng không hiểu hành vi

**Library model** hoặc **method summary** là thông tin để analyzer suy luận qua lời gọi mà không nhất thiết phân tích toàn bộ thân thư viện. Model có thể mô tả:

```text
input constraints
normal return value/nullability
exceptional exit
relation: return derived from parameter X
heap effects: may-write fields reachable from parameter Y
alias relation: return may-alias receiver or input
resource behavior: opens/closes/transfers ownership
taint source / propagation / sanitizer / sink
```

Thiếu một trong những thông tin này có thể tạo cảnh báo dư hoặc bỏ sót lỗi tùy cách xử lý unknown calls.

### 6.1. Ví dụ thư viện formatter trả không null

Giả sử thư viện ngoài có triển khai:

```java
// Minh họa body thư viện được giả định và đã xác minh.
final class KnownFormatter {
    String normalize(String input) {
        return input == null ? "" : input.strip();
    }
}
```

Code ứng dụng:

```java
static int size(KnownFormatter formatter, String value) {
    String result = formatter.normalize(value);
    return result.length();
}
```

Với `formatter != null` và lời gọi `normalize` kết thúc bình thường, body minh họa bảo đảm `result != null`. Nếu analyzer chỉ có chữ ký `String normalize(String)` và coi return chưa biết, nó có thể cảnh báo `result.length()`.

**Nhưng cần phân biệt hai lỗi khác nhau:**

- `formatter == null` có thể gây NPE ở **`formatter.normalize(value)`**;
- `result == null` liên quan lời gọi **`result.length()`**.

Không thể kết luận toàn phương thức `size` không NPE chỉ vì `normalize` có hậu điều kiện non-null. Một báo cáo tốt phải chỉ ra **vị trí dereference** và giá trị receiver tương ứng.

### 6.2. Summary vừa đủ để loại cảnh báo dư

```text
METHOD KnownFormatter.normalize(input):
  PRE:
      receiver != null để gọi phương thức instance thành công
  NORMAL POST:
      return != null
      return depends on input
  EXCEPTIONAL:
      những ngoại lệ có thể xảy ra theo body/model
  HEAP EFFECTS:
      không ghi vào đối tượng chia sẻ trong body minh họa
```

Analyzer không cần inline lại toàn bộ code tại mỗi caller nếu có summary đúng và được gắn **đúng method signature + version**.

### 6.3. Thiếu mô hình taint propagation gây bỏ sót

```java
static void dangerous(
        String untrusted, java.sql.Connection connection)
        throws java.sql.SQLException {
    String normalized = ExternalNormalizer.cleanWhitespace(untrusted);
    String sql = "SELECT id FROM users WHERE name = '" + normalized + "'";
    try (java.sql.Statement stmt = connection.createStatement()) {
        stmt.executeQuery(sql);
    }
}
```

Giả sử `cleanWhitespace` **chỉ bỏ whitespace**, không escape SQL, và trả một chuỗi vẫn phụ thuộc `untrusted`. Mô hình taint đúng cho đường bình thường phải có:

```text
taint(return of cleanWhitespace) ⊇ taint(argument 0)
```

Nếu tool **không có body/summary** và mặc định return của hàm chưa biết là `CLEAN`, nguồn taint biến mất ở bước normalize và có thể gây **FN về SQL injection**.

Ngược lại, nếu một API thực sự đảm bảo **chỉ trả một trong những literal cố định an toàn** cho ngữ cảnh SQL được dùng, nhưng model gắn taint bảo thủ cho mọi kết quả, detector có thể báo dư. Phải kiểm tra **ngữ nghĩa thực của transform và sink**, không thay mọi lời gọi unknown bằng “sanitized”.

### 6.4. Thiếu mô hình heap effect

```java
final class Box {
    String label;
    Box(String label) { this.label = label; }
}

interface Plugin {
    void mutate(Box box);
}

static int readAfterPlugin(Box box, Plugin plugin) {
    java.util.Objects.requireNonNull(box);
    java.util.Objects.requireNonNull(box.label);
    plugin.mutate(box);
    return box.label.length();
}
```

Trước lời gọi plugin, `box.label != null` trên đường bình thường. Nhưng `plugin.mutate` có thể **ghi lại field**:

```java
final class ClearPlugin implements Plugin {
    @Override
    public void mutate(Box box) {
        box.label = null;
    }
}
```

Nếu call graph/runtime có thể chọn `ClearPlugin`, NPE sau lời gọi là **lỗi thật**. Một model mặc định `plugin.mutate` là **no-op** để tránh cảnh báo sẽ gây **FN**.

Ngược lại, nếu tất cả triển khai thực tế được chứng minh **không ghi `label`**, nhưng model unknown quá bảo thủ giả định có thể ghi, nó có thể làm `box.label` thành `MAYBE_NULL` và sinh FP tại `length()`.

Điểm quyết định là **modifies/may-write set** và tập callee runtime; không chỉ nullability của return.

### 6.5. Tài nguyên, ownership và exceptional effects

Một thư viện có thể mở, đóng hoặc chuyển quyền sở hữu tài nguyên. Ví dụ:

```java
static void upload(java.io.InputStream source, RemoteClient client)
        throws Exception {
    client.send(source);
}
```

Chỉ từ chữ ký `send(InputStream)` không biết:

- Client có tự đóng `source` không;
- Đóng trên đường thành công hay cả đường ngoại lệ;
- Caller có còn sở hữu tài nguyên sau lời gọi không;
- Method có giữ lại tham chiếu và đọc bất đồng bộ không.

Nếu tool mặc định “mọi callee tự đóng stream”, nó có thể bỏ sót leak. Nếu tool mặc định “không callee nào đóng”, nó có thể báo dư cho API có hợp đồng **consume and close** đã được xác minh. Không có model về **ownership transfer** làm quy tắc resource leak thiếu dữ kiện.

## 7. Vì sao thiếu kiểu, hợp đồng, model dẫn tới cả FP lẫn FN?

Một cách quan sát:

```mermaid
flowchart LR
    A["Missing type/contract/library model"] --> B{"Unknown được diễn giải thế nào?"}
    B -->|"Bảo thủ: nhiều khả năng"| C["MAYBE_NULL / may-write / taint-propagating"]
    C --> D["Có thể phát sinh false positive"]
    B -->|"Lạc quan: ít hiệu ứng"| E["NON_NULL / no-op / CLEAN"]
    E --> F["Có thể phát sinh false negative"]
    B -->|"Báo chưa biết"| G["UNKNOWN / incomplete coverage"]
    G --> H["Cần bằng chứng hoặc phân tích bổ sung"]
```

| Loại thông tin chưa có | Xấp xỉ bảo thủ có thể tạo FP | Giả định lạc quan có thể tạo FN |
| --- | --- | --- |
| Return nullability | Coi return có thể null dù API luôn non-null | Coi return non-null dù implementation trả null |
| Method targets | Giữ đích gọi giả trả null | Bỏ đích gọi thật gây lỗi |
| Heap effects | Coi callee có thể ghi field dù không ghi | Coi call là no-op dù có ghi |
| Taint propagation | Lan taint qua hàm thực ra trả literal hằng | Xóa taint ở transform thực vẫn phụ thuộc input |
| Sanitizer behavior | Không công nhận encoding an toàn đúng context | Coi encoder sai context là sanitizer |
| Resource ownership | Báo leak dù callee thực sự đóng đúng hợp đồng | Không báo leak dù callee không đóng |
| Exceptional behavior | Coi phương thức có thể ném ngoại lệ không thực tế | Bỏ ngoại lệ thật phá vỡ cleanup |

**Quan trọng:** Không phải mọi công cụ đều chọn hai cực như bảng. Một số engine trả `UNKNOWN`, một số phân tích ngược theo nhu cầu, một số có model một phần. Muốn chẩn đoán đúng, phải quan sát **transfer function thực tế**, trace, mô tả rule và phạm vi mà công cụ công bố.

## 8. Nguồn thông tin kiểu có thể bị mất ở đâu?

### 8.1. Classpath khác nhau giữa compile, test và analyzer

Dự án Java thường có nhiều tập dependency:

```text
Production compile:
  app sources + API dependencies

Production runtime:
  app classes + runtime dependencies

Test:
  app classes + tests + test dependencies

Static analyzer:
  inputs do plugin/task được cấu hình chọn
```

Nếu analyzer chạy với classpath chỉ có một phần dependency, nó có thể báo `unresolved symbol` hoặc hạ callee thành `unknown`, dù compiler đã thành công với classpath khác. Đây là nguyên nhân kỹ thuật cần sửa **trước khi tranh luận warning là FP**.

### 8.2. Generated source và annotation processor

```java
// Interface được viết tay; implementation có thể do generator tạo.
interface CustomerMapper {
    CustomerDto convert(CustomerEntity input);
}
```

Nếu implementation chỉ xuất hiện **sau bước generation/compile**, một scanner chạy trên source **trước generation** có thể không thấy body. Không nên mặc định `convert` trả non-null hoặc không ảnh hưởng taint; cần thứ tự task đúng, bytecode hoặc summary của generator.

Có thể **không phát style warnings ở generated code** nhưng vẫn sử dụng generated implementation làm **ngữ cảnh dataflow**. Hai quyết định đó không nhất thiết giống nhau và phụ thuộc khả năng công cụ.

### 8.3. Mục tiêu Java và bytecode không khớp

Một analyzer cũ có thể chưa hiểu cấu trúc bytecode hoặc API từ JDK mới. Khi không đọc được class/lệnh hoặc thiếu model platform API, kết quả giảm coverage hay chính xác. Không nên kết luận an toàn chỉ vì scanner trả **0 issue** sau khi bỏ qua class không hỗ trợ.

### 8.4. Module system, shading và dynamic loading

Các yếu tố như JPMS, class loader, shading, reflection, proxy và `ServiceLoader` có thể khiến call graph khác với giả định của engine. Thiếu thông tin runtime làm analyzer:

- Giữ **quá nhiều** callee (cảnh báo dư);
- Bỏ **callee thật** (bỏ sót);
- Chỉ kiểm tra phần đường mà nó có thể phân giải;
- Không báo đầy đủ phần chưa kiểm tra nếu log/quality gate thiết kế kém.

**Đừng chỉ sửa annotation nếu lỗi gốc là thiếu artifact/runtime classpath.**

## 9. Hợp đồng đáng tin phải được chứng minh hoặc quản trị

Một hợp đồng có thể đến từ nhiều nơi:

| Nguồn hợp đồng | Điểm mạnh | Điều cần xác minh |
| --- | --- | --- |
| JDK API specification | Hợp đồng tương đối ổn định cho version JDK cụ thể | Overload, tiền điều kiện, normal/exceptional behavior |
| Javadoc của thư viện | Diễn tả semantics do tác giả công bố | Có đúng version và implementation không? |
| Nullability annotations | Máy có thể đọc được nếu framework hỗ trợ | Ý nghĩa annotation; caller/override có được kiểm tra? |
| Method summary do tool cung cấp | Nhanh, có thể dùng liên phương thức | Model pack có khớp JAR/version và context không? |
| Custom external model/stub | Phù hợp API nội bộ/đặc thù | Có kiểm thử conformance, review và versioning không? |
| Static proof của callee | Có bằng chứng theo mô hình đã dùng | Scope, soundness, path, alias, exception |
| Unit/integration tests | Có ví dụ runtime tái hiện | Không chứng minh mọi đầu vào và mọi đường |

### 9.1. Đừng “chữa” FP bằng một lời nói dối

Giả sử:

```java
static String normalize(String input) {
    return input == null ? null : input.strip();
}
```

Nếu annotation tùy tiện gắn `@NonNull` vào return để tool không báo NPE ở caller, hợp đồng **sai**: `input == null` vẫn trả null. Cảnh báo cũ có thể đúng; kết quả quét sau annotation đẹp hơn nhưng **không an toàn hơn**.

**Chỉ thêm hợp đồng khi** đã xác minh mọi implementation và các tiền điều kiện. Nếu API vốn được phép trả null, cần **sửa caller** hoặc làm rõ `@Nullable` thay vì ép model sai.

### 9.2. Precondition không phải hậu điều kiện

```java
static String trimNonNull(String input) {
    java.util.Objects.requireNonNull(input);
    return input.strip();
}
```

Một hậu điều kiện “return non-null trên normal return” là hợp lệ với ví dụ này; nhưng method **không nhận được null rồi trả chuỗi rỗng**. Nó có precondition hoạt động bình thường `input != null` theo cơ chế `requireNonNull`; với null, method ném ngoại lệ.

Nếu analyzer bỏ đường ngoại lệ và suy ra “method luôn trả non-null, không ném ngoại lệ”, nó diễn giải hợp đồng quá mạnh. Kết luận đúng phải ghi **đường trả về bình thường** và **đường ngoại lệ** riêng.

### 9.3. Hợp đồng thay đổi theo version

Một API thư viện có thể đổi từ “trả null khi không tìm thấy” sang “trả Optional” hoặc “ném ngoại lệ” ở phiên bản mới. Ngay cả khi tên phương thức không đổi, hậu điều kiện, exception và heap effects có thể thay đổi do bug fix hoặc triển khai.

Mô hình tốt cần định danh tối thiểu theo **kiểu đầy đủ, tên/phân biệt overload, version thư viện, ngữ nghĩa normal/exceptional và API contract**; tránh gắn một summary “mọi method tên `get` đều non-null”.

## 10. Các bước xác minh cảnh báo sai trong thực tế

Khi thấy warning tại một dòng Java, hãy làm theo quy trình:

### Bước 1. Đọc chính xác lời cảnh báo

```text
Rule: Possible null dereference
Finding: result.length()
Claim: result may be null at this program point
```

Không vội kết luận “cả phương thức không an toàn” hoặc “library có lỗi”. Xác định **receiver/giá trị/field** nào bị nói tới.

### Bước 2. Dựng đường điều khiển và dữ liệu

Ghi:

```text
result được tạo ở đâu?
đến từ lời gọi nào?
nhánh null nào có thể đi tới?
trường/đối tượng có thể bị sửa qua alias không?
return trên normal path có thể là null thật không?
```

Nếu là taint, thay `result.length()` bằng đường **source → propagator/transform → sink** và kiểm tra sanitizer/validator đúng ngữ cảnh.

### Bước 3. Kiểm tra type resolution

Xác định **fully qualified method**, **overload**, **static vs virtual dispatch**, **generic type**, classpath và những runtime implementations có thể được gọi. Nếu là `String.valueOf`, cast hay kiểu của tham số quyết định overload; nếu là interface, cần xem call graph.

### Bước 4. Kiểm tra hợp đồng

Đọc API spec/Javadoc của đúng version, nullability annotations và pre/postconditions. Phân biệt:

- “Đầu vào không null **bắt buộc**” với “đầu vào null được chuyển thành fallback”;
- “Trả non-null trên normal return” với “không bao giờ ném ngoại lệ”;
- “Không sửa tham số” với “không sửa bất kỳ heap state nào”;
- “An toàn cho HTML text” với “an toàn cho SQL syntax”.

### Bước 5. Kiểm tra model thư viện mà analyzer dùng

Nhìn trace/diagnostics hoặc model config nếu được công cụ cung cấp. Xác định analyzer:

1. Có biết body của library call không?
2. Có dùng summary đúng version không?
3. Có phân tích đường ngoại lệ và heap effects không?
4. Có nhận diện taint propagation hoặc sanitizer đúng không?
5. Có đặt unknown thành bảo thủ hay lạc quan?

Không tự khẳng định một công cụ đã có model chỉ vì nó hiểu tên class.

### Bước 6. Xác minh đường lỗi thực

Dùng logic đường đi, bất biến, contract proof, kiểm tra bytecode/thân thư viện hoặc test tái hiện **trong phạm vi cho phép**. Nếu có thể chứng minh mọi đường tới sink đều thỏa điều kiện an toàn, đó là bằng chứng FP. Nếu tìm được đầu vào/đường thật gây lỗi, đó là TP.

### Bước 7. Xử lý đúng tầng

| Nguyên nhân | Hành động phù hợp |
| --- | --- |
| Thiếu dependency/classpath/đích gọi | Sửa cấu hình phân giải, build order, artifact |
| Contract có sẵn nhưng tool không hiểu | Chọn đúng annotation integration, cung cấp summary đáng tin |
| Library model sai hoặc thiếu | Sửa model/propagator/sink/effect, thêm regression cases |
| Code thật vi phạm hợp đồng | Sửa code/caller, không suppress |
| Detector mất quan hệ nhánh | Path refinement hoặc cải thiện rule nếu có |
| FP đã chứng minh nhưng chưa thể sửa analyzer | Suppress hẹp, ghi invariant, scope, owner và lý do |
| Unknown/timeout/không có bằng chứng | Giữ trạng thái chưa xác minh, không biến thành PASS |

### Bước 8. Đọc lại kết quả với cùng cấu hình

Sau khi sửa classpath/model hoặc code, so sánh cùng **application revision, analyzer/rule pack, source/bytecode targets và dependency version**. Nếu nhiều thứ cùng đổi, việc finding biến mất không cho biết thay đổi nào là nguyên nhân.

## 11. Một hồ sơ xác minh mẫu

Giả sử công cụ báo:

```text
Location: CustomerService.java
Expression: displayName.length()
Rule: possible null dereference
Source: displayName = Objects.requireNonNullElse(raw, "guest")
```

Hồ sơ xử lý nên ghi:

| Mục | Bằng chứng |
| --- | --- |
| **Claim của rule** | Receiver `displayName` có thể null tại `length()` |
| **Type/call resolution** | `java.util.Objects.requireNonNullElse(T,T)`, đúng JDK target |
| **Precondition quan trọng** | Fallback literal `"guest"` khác null |
| **Normal postcondition** | Trả raw nếu khác null, nếu không trả fallback khác null |
| **Exceptional path** | Nếu cả raw và fallback null sẽ ném; trường hợp đó không xảy ra với literal |
| **Đường tới dereference** | Chỉ sau khi lời gọi trả bình thường; `displayName != null` |
| **Kết luận hẹp** | Finding này là FP **nếu** analyzer thực sự báo receiver null ở `length()` trong mã đã nêu |
| **Khắc phục đề xuất** | Cải thiện model `requireNonNullElse`/JDK support thay vì tắt toàn bộ rule |
| **Giới hạn** | Không kết luận những đoạn khác hoặc hệ thống đều không NPE |

Điều khiến một lập luận FP vững chắc là **đã giải quyết từng khả năng runtime liên quan**, không chỉ có ấn tượng “JDK chắc ổn”.

### 11.1. Thận trọng với overload

Nếu phương thức được gọi là `String.valueOf(chars)` thay vì `Objects.requireNonNullElse`, phải xét `chars` có kiểu gì. Kết luận dựa vào “`String.valueOf(null)` luôn trả chữ `null`” là **sai** với overload nhận `char[]`. Đây là ví dụ vì sao đọc tên API nhưng bỏ qua kiểu có thể khiến **suppress một lỗi thật**.

## 12. Tình huống bảo mật: false positive do nhận nhầm sanitizer

### 12.1. Luồng dữ liệu sau biến đổi

```java
static void query(java.sql.Connection conn, String userInput)
        throws java.sql.SQLException {
    String normalized = userInput == null ? "" : userInput.strip();
    String sql = "SELECT id FROM users WHERE name = '" + normalized + "'";
    try (java.sql.Statement statement = conn.createStatement()) {
        statement.executeQuery(sql);
    }
}
```

Nếu `userInput` đến từ request không tin cậy, `strip` chỉ đổi dạng, không loại khả năng dữ liệu làm thay đổi cú pháp SQL. Đây **không phải FP chỉ vì đã gọi hàm normalize**. Một model sai coi `strip` là SQL sanitizer sẽ gây **FN**.

### 12.2. Cùng nguồn taint, nhưng sink an toàn theo cơ chế API

```java
static void queryBound(java.sql.Connection conn, String userInput)
        throws java.sql.SQLException {
    String normalized = userInput == null ? "" : userInput.strip();
    String sql = "SELECT id FROM users WHERE name = ?";
    try (java.sql.PreparedStatement statement =
            conn.prepareStatement(sql)) {
        statement.setString(1, normalized);
        statement.executeQuery();
    }
}
```

`normalized` vẫn bắt nguồn từ input; nhưng với SQL literal cố định và giá trị được **bind** ở placeholder, nó không được ghép thành cú pháp SQL tại vị trí ấy. Một rule SQL injection báo “dữ liệu người dùng được nối vào SQL text” cho code này có thể là **FP do sai sink model**, không phải do kết quả `strip` đã “trở thành trusted”.

### 12.3. Bảng ngữ cảnh sanitizer

| Đường | Nhận định đúng | Sai lầm thường gặp |
| --- | --- | --- |
| `input.strip()` rồi nối SQL | Vẫn phụ thuộc input; có thể injection | Coi `strip` là sanitizer SQL |
| `input` được bind bằng `PreparedStatement#setString` | Dữ liệu tách khỏi cú pháp SQL ở vị trí giá trị đó | Báo injection chỉ vì taint tới `setString` |
| HTML text được encode đúng ngữ cảnh | Có thể bảo vệ HTML text context cụ thể | Dùng lại encoder cho JavaScript/SQL/shell |
| Dữ liệu được parse thành `int` | Miền giá trị bị giới hạn bởi ngữ pháp số | Suy ra có quyền truy cập hoặc hợp lệ nghiệp vụ |
| Gọi library sanitizer chưa có body | Chưa biết hiệu quả cho sink đang xét | Mặc định “tên hàm có safe nên chắc an toàn” |

Nếu muốn sửa tool, phải cập nhật **mô hình ngữ cảnh sink/propagator**, không xóa mọi đường taint qua thư viện.

## 13. Phạm vi phân tích: nguồn, bytecode và thư viện ngoài

Các công cụ Java có thể kiểm tra source, bytecode hoặc IR. Mỗi dạng mang những thông tin khác nhau:

- **Source:** chữ ký, generic, annotation, biểu thức `new`, nhánh điều khiển; một số generated sources có thể chưa xuất hiện.
- **Bytecode:** các lệnh thật sau biên dịch, dynamic dispatch, exception table, runtime-visible annotations và một phần generic metadata; không phải mọi chú thích/annotation đều được giữ.
- **Library JAR:** có thể cho phép phân tích thân; nhưng JAR bị thiếu, obfuscate hoặc chứa native code làm giảm hiểu biết.
- **External models:** bổ sung contract/taint/effects khi body không có hoặc quá đắt để phân tích.

Mã đã compile thành công không chứng minh **phân tích tĩnh đã nhìn thấy đầy đủ**. Một Java build có thể có các source sets và dependency scopes khác nhau:

```text
src/main/java         -> production sources
src/test/java         -> test sources
generated sources     -> có thể compile vào production
compile dependencies  -> dùng lúc biên dịch
runtime dependencies  -> dùng lúc chạy
test dependencies     -> thường chỉ dùng cho tests
```

Tên/thư mục trên là quy ước phổ biến, không áp dụng cứng cho mọi Maven/Gradle build.

### 13.1. Kịch bản nguy hiểm: không có model nhưng kết quả xanh

```text
Analyzer target:     app source
Classpath:           thiếu external-plugin.jar
Plugin call:         unknown
Assumption:          no heap writes
Finding:             none at box.label.length()
CI gate:             PASS
```

Đây là **bằng chứng yếu**, vì `PASS` có thể đến từ giả định no-op thiếu cơ sở. Cần bổ sung dependency/model hoặc báo rõ giới hạn. “Không tìm thấy cảnh báo” không đồng nghĩa “đã chứng minh không có đường lỗi”.

### 13.2. Kịch bản gây nhiễu: đích gọi giả

```text
Analyzer target:     app source
Classpath:           đủ type nhưng points-to rất thô
Dispatch:            {SafeFormatter, NullableFormatter}
Runtime evidence:    caller chỉ khởi tạo SafeFormatter
Return state:        MAYBE_NULL
Finding:             possible NPE
```

Nếu chứng minh được caller **không thể** nhận `NullableFormatter`, cần cải thiện **call graph/context sensitivity** hoặc đưa invariant xác minh vào model. Đừng chỉ hạ severity: nguyên nhân là **tập đích gọi trừu tượng quá rộng**.

## 14. IDE, build và CI: cách quản trị cảnh báo do thiếu thông tin

### 14.1. Trong IDE

IDE có thể chưa tải đủ dependency, chưa biên dịch generated implementation hoặc dùng phân tích incremental tạm thời. Cảnh báo xuất hiện trong khi import/refresh chưa hoàn tất có thể thay đổi sau khi type resolution đầy đủ.

Thao tác đúng:

1. Kiểm tra project model/JDK/classpath của IDE.
2. Mở thông tin rule, vị trí và đường suy luận.
3. Xác định có lời gọi unknown hoặc annotation không được nhận diện.
4. So sánh với **bản build có classpath đầy đủ** nếu IDE còn thiếu ngữ cảnh.

Không nên lập tức suppress toàn bộ rule chỉ vì IDE chưa đồng bộ project.

### 14.2. Trong build

`mvn verify` và `gradlew check` chỉ chạy những plugin/task thực sự được cấu hình. Với analyzer đọc bytecode, phải bảo đảm class đã được biên dịch và JAR phụ thuộc đúng phiên bản; với analyzer đọc source, cần source roots, generated sources và annotation contracts phù hợp.

Nếu compiler và analyzer dùng **JDK target khác**, khả năng đọc API/bytecode và độ chính xác có thể lệch. Khi diagnostic có cảnh báo thiếu type/class, hãy xử lý nó **trước khi diễn giải số findings**.

### 14.3. Trong CI

Một pipeline đáng tin cần:

- **Khóa/ghi phiên bản:** ứng dụng, JDK, dependencies, analyzer, rule pack và library models.
- **Ghi phạm vi:** code và source sets được quét; external JAR chỉ làm context hay bị kiểm tra trực tiếp.
- **Báo incomplete:** unresolved types, skipped methods, timeout và `UNKNOWN`.
- **Lưu finding evidence:** call trace, source/sink, receiver, path condition, model assumptions.
- **Quản lý baseline:** đánh dấu FP đã chứng minh ở phạm vi hẹp, kèm lý do và người chịu trách nhiệm.
- **Kiểm tra hồi quy:** model bổ sung phải vừa giảm FP mục tiêu vừa không tạo FN với các đường lỗi thật.

### 14.4. Quality gate không được thưởng cho việc mất coverage

Nếu nâng cấp analyzer/model làm số cảnh báo giảm từ 50 xuống 15, chưa thể kết luận cải tiến thành công. Cần biết:

| Chỉ số | Câu hỏi kiểm tra |
| --- | --- |
| Số findings giảm | Những đường cảnh báo nào biến mất và vì sao? |
| Unresolved types | Có ít hay nhiều hơn trước? |
| Unknown calls/summary coverage | Có thêm đường được mô hình đúng không? |
| Timeout/skips | Các phần code đã kiểm tra có tương đương không? |
| Regression TP cases | Tool còn tìm được lỗi đã biết không? |
| Regression FP cases | Tool loại đường giả nhờ bằng chứng nào? |
| Build artifacts | Có cùng commit, dependency, JDK, rule set không? |

Một detector có nhiều cảnh báo có thể gây nhiễu, nhưng một detector **bỏ qua library calls** để đạt “0 issue” có thể nguy hiểm hơn.

## 15. Thiết kế regression cases khi sửa model

Một model tốt phải được kiểm tra với **cả hai phía**: trường hợp đáng báo và trường hợp không đáng báo.

### 15.1. Case âm: không nên báo NPE vì JDK contract

```java
static int safe(String input) {
    String s = java.util.Objects.requireNonNullElse(input, "x");
    return s.length(); // Không NPE do s null.
}
```

**Kỳ vọng:** Khi tool cam kết hiểu JDK API này, không có finding riêng về `s == null` tại `length()`.

### 15.2. Case dương: không được làm model quá mạnh

```java
static String maybeNull(String input, String fallback) {
    return java.util.Optional.ofNullable(input).orElse(fallback);
}

static int unsafe() {
    return maybeNull(null, null).length(); // NPE.
}
```

**Kỳ vọng:** Nếu tool phân tích được lời gọi/hợp đồng, vẫn giữ khả năng NPE. Model `Optional.orElse` là “luôn non-null” sẽ khiến test này thất bại về soundness.

### 15.3. Case thiếu heap effect

```java
static int afterMutation() {
    Box box = new Box("ok");
    Plugin plugin = new ClearPlugin();
    plugin.mutate(box);
    return box.label.length(); // NPE.
}
```

**Kỳ vọng:** Với body/summary `ClearPlugin` được phân giải, analyzer không được giả định `box.label` giữ nguyên.

### 15.4. Case bảo vệ đúng SQL sink

```java
static void sqlBound(
        java.sql.Connection conn, String input) throws Exception {
    try (java.sql.PreparedStatement ps =
            conn.prepareStatement("SELECT id FROM t WHERE name = ?")) {
        ps.setString(1, input);
        ps.executeQuery();
    }
}
```

**Kỳ vọng:** Một rule cụ thể về SQL text injection không báo chỉ vì dữ liệu ngoài được bind vào placeholder; nhưng vẫn phải kiểm tra tình huống ghép chuỗi SQL thật.

### 15.5. Bảng test hai chiều

| Kiểm thử | Lỗi thật hay không? | Điều đang kiểm tra |
| --- | --- | --- |
| `requireNonNullElse(input,"x").length()` | Không NPE do receiver null | Normal postcondition JDK |
| `Optional.ofNullable(null).orElse(null).length()` | NPE thật | Không áp summary quá lạc quan |
| `String.valueOf((Object)null).length()` | Không NPE do receiver null | Chọn đúng overload Object |
| `String.valueOf((char[])null)` | NPE trong API | Chọn đúng overload char[] |
| `ClearPlugin` rồi đọc field | NPE thật | Heap effects và dispatch |
| Whitespace-only normalization → SQL concat | Có nguy cơ injection | Taint propagation qua transform |
| JDBC bind input vào SQL cố định | Không có SQL text injection do bind value | Sink model đúng ngữ cảnh |

**Lưu ý:** Các kỳ vọng nêu trong điều kiện mô hình hóa chính xác và code path như ví dụ, không nói mọi công cụ đều có đầy đủ các rule này. Việc đánh giá chuyên môn/test runtime sẽ thực hiện ở bước phù hợp, không suy ra chỉ từ file Markdown.

## 16. Bài tập thực hành có đáp án

### Bài 1. Phân loại nguyên nhân

Analyzer báo NPE tại `s.length()` sau `s = Objects.requireNonNullElse(input, "guest")`. Log cho thấy analyzer phân giải được API nhưng chưa biết hậu điều kiện.

**Câu hỏi:** Thiếu kiểu, thiếu hợp đồng hay thiếu library model? Hướng xử lý nào đúng?

**Đáp án:** Chủ yếu là thiếu **postcondition/summary** của API, không phải thiếu tên kiểu. Cần cung cấp hoặc kích hoạt model đúng cho `requireNonNullElse`, trong đó trên đường return bình thường kết quả non-null khi fallback literal non-null. Không nên suppress tất cả cảnh báo NPE.

### Bài 2. Overload quyết định đường lỗi

```java
char[] chars = null;
String a = String.valueOf(chars);
String b = String.valueOf((Object) chars);
```

**Câu hỏi:** Phép nào có thể ném NPE? Vì sao một model dựa riêng vào tên method là nguy hiểm?

**Đáp án:** `String.valueOf(chars)` chọn overload `char[]` và ném NPE nếu mảng null, nên trong thực thi tuần tự ở đúng thứ tự này chương trình **không tới được** dòng tạo `b`. Nếu xét riêng lời gọi thứ hai, overload `Object` sẽ trả chuỗi `"null"`. Model chỉ dựa tên không phân biệt hai hành vi, có thể gây cả FP và FN.

### Bài 3. `Optional.orElse` có luôn non-null?

```java
String value = java.util.Optional.ofNullable(input).orElse(fallback);
```

**Câu hỏi:** Có thể gắn model `return != null` vô điều kiện không?

**Đáp án:** Không. Nếu cả `input` và `fallback` null, result null. Hậu điều kiện non-null chỉ đúng khi `Optional` chứa giá trị hoặc fallback non-null. Model quá mạnh sẽ bỏ sót NPE ở caller.

### Bài 4. Annotation có chứng minh runtime không?

Một interface Java ghi `@NonNull String label()`, nhưng một implementation trả null.

**Câu hỏi:** Vì sao analyzer không báo ở caller chưa chắc là bằng chứng an toàn?

**Đáp án:** Annotation có thể chỉ là **hợp đồng được giả định**. Nếu implementation vi phạm và không có runtime check, caller vẫn có thể NPE. Cần xác minh contract conformance và runtime dispatch, không chỉ tin metadata.

### Bài 5. Lời gọi chưa biết có ghi heap không?

```java
Objects.requireNonNull(box.label);
plugin.mutate(box);
return box.label.length();
```

**Câu hỏi:** Coi `mutate` là no-op sẽ có nguy cơ gì? Coi nó may-write mọi field sẽ có mặt trái gì?

**Đáp án:** No-op có thể gây **FN** nếu plugin thật sự đặt `label = null`. May-write bảo thủ có thể gây **FP** nếu tất cả implementations liên quan không đụng tới `label`. Cần xác định đúng call graph và effect summary.

### Bài 6. Có classpath nhưng không có thân thư viện

Scanner biết chữ ký `Formatter.format(String)` từ JAR API nhưng không có implementation runtime và không có summary.

**Câu hỏi:** Đã có đủ thông tin để kết luận return non-null chưa?

**Đáp án:** Chưa. Kiểu trả `String` không khẳng định non-null. Cần biết implementation, contract hoặc model đáng tin. Nếu gọi từ nhiều implementation, phân tích phải xét các đích gọi khả dĩ.

### Bài 7. Bảo thủ và lạc quan

Một hàm thư viện chưa biết được dùng trả `String`. Analyzer A coi return `MAYBE_NULL`, analyzer B coi `NON_NULL`.

**Câu hỏi:** Hai cách có thể gây lỗi phân tích nào?

**Đáp án:** A có thể báo dư nếu API thực sự luôn non-null; B có thể bỏ sót NPE nếu API đôi khi trả null. Không thể chọn B chỉ để ít cảnh báo hơn. Nếu không đủ thông tin, phải giữ mô hình bảo thủ hoặc trạng thái `UNKNOWN` theo hợp đồng công cụ.

### Bài 8. Taint biến mất qua normalize

```java
String normalized = ExternalNormalizer.cleanWhitespace(untrusted);
String sql = "SELECT * FROM t WHERE name = '" + normalized + "'";
stmt.executeQuery(sql);
```

Giả sử hàm normalize chỉ xóa khoảng trắng.

**Câu hỏi:** Vì sao đánh dấu `normalized` là clean có thể gây FN?

**Đáp án:** Chuỗi vẫn phụ thuộc dữ liệu ngoài và có thể đưa ký tự điều khiển SQL vào câu SQL nối thủ công. Phải giữ taint propagation hoặc có chứng minh sanitizer đúng context. Chỉ vì tên `cleanWhitespace` chứa chữ “clean” không đủ.

### Bài 9. Có đường dữ liệu nhưng không có injection ở sink

```java
String sql = "SELECT * FROM t WHERE name = ?";
try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setString(1, input);
    ps.executeQuery();
}
```

**Câu hỏi:** Vì sao rule “input được nối vào SQL text” là cảnh báo dư ở đây?

**Đáp án:** `sql` là literal có placeholder, `input` đi qua tham số bind, không được nối thành chuỗi SQL. Rule injection theo cú pháp SQL phải phân biệt sink này. Điều đó không chứng minh input hợp lệ về nghiệp vụ hoặc người dùng được phân quyền.

### Bài 10. Generated code và build order

Mapper implementation được sinh trong compile, còn analyzer đọc source trước compile và không thấy mapper.

**Câu hỏi:** Có nên sửa warning bằng annotation `@NonNull` đặt ở service không?

**Đáp án:** Không nên khi chưa biết mapper thật bảo đảm gì. Cần sửa thứ tự analysis/generation, cho tool đọc bytecode generated hoặc cung cấp summary đã kiểm chứng. Annotation không có cơ sở có thể che lỗi thật.

### Bài 11. “Không thể tái hiện” có phải FP?

Scanner báo NPE sau một API ngoài. Developer thử ba đầu vào và không thấy lỗi.

**Câu hỏi:** Đã đủ để suppress với lý do FP chưa?

**Đáp án:** Chưa. Ba test chỉ bao phủ những đường được thử. Cần hợp đồng, đường đi, dependency version, khả năng caller truyền null và model ngoại lệ/heap. Có thể giữ trạng thái **unverified** và điều tra thay vì kết luận quá sớm.

### Bài 12. Số cảnh báo giảm sau khi đổi model

Model version mới gắn mọi phương thức tên `sanitize` là “clean”, số taint findings giảm 60%.

**Câu hỏi:** Có phải tiến bộ chất lượng không? Kiểm tra gì?

**Đáp án:** Không đủ cơ sở. Sanitizer đúng **phải phù hợp ngữ cảnh sink và implementation**; regex theo tên có thể tạo FN. Cần regression TP/FP tests, kiểm tra source-sink paths, library version, coverage, timeout, rules và thay đổi model. Giảm cảnh báo không chứng minh an toàn.

## 17. Những hiểu lầm cần tránh

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Code compile nên analyzer chắc đã có đủ kiểu.” | Analyzer có thể dùng classpath/targets khác compiler. |
| “Return kiểu `String` thì không thể null.” | Java `String` tham chiếu có thể null nếu không có hợp đồng. |
| “Annotation `@NonNull` tự bảo vệ runtime.” | Nó phụ thuộc framework/việc kiểm tra; JVM không tự bảo đảm chung. |
| “JDK `valueOf` luôn biến null thành `"null"`.” | Phải phân biệt overload `Object` và `char[]`. |
| “Không có model thì thư viện không đổi heap.” | Unknown không đồng nghĩa no-op; effect có thể rất quan trọng. |
| “Hàm gọi `strip`/`sanitize` thì đã sạch với mọi sink.” | Phải xét transform và sanitizer đúng ngữ cảnh. |
| “Thêm contract non-null sẽ luôn sửa false positive.” | Contract sai có thể biến kết quả thành false negative. |
| “Không tái hiện được cảnh báo tức là false positive.” | Có thể thiếu đường/đầu vào/môi trường để tái hiện. |
| “Điểm quét sạch chứng minh thư viện an toàn.” | Có thể library chỉ là context hoặc bị skip/timeout. |
| “Giảm severity là cách sửa cảnh báo sai.” | Cần sửa code, model, resolution hoặc suppress hẹp có bằng chứng. |

## 18. Checklist xác minh cảnh báo do thiếu thông tin

1. **Rule và claim:** cảnh báo đang nói về null, taint, heap, tài nguyên hay tính chất nào?
2. **Program point:** chính xác receiver/field/return ở dòng nào?
3. **Method identity:** fully qualified class, method descriptor, overload và runtime targets đã đúng chưa?
4. **Classpath:** JDK, JAR, module, source set và generated classes có đầy đủ không?
5. **Contracts:** precondition, normal/exceptional postcondition và annotations có đáng tin không?
6. **Models:** thư viện có summary đúng version, return dependency, nullability, taint và heap effects không?
7. **Path feasibility:** nhánh null có thật sự tới được điểm lỗi không; lời gọi nào có thể ném ngoại lệ sớm?
8. **Aliasing:** một callee có thể sửa field qua tham chiếu khác không?
9. **Sink context:** sanitizer/parameterization bảo vệ đúng ngữ cảnh nào; còn quyền truy cập hoặc rủi ro khác không?
10. **Scope:** analyzer đọc source hay bytecode, phần nào được skip, timeout, unknown?
11. **Decision:** chứng minh TP, FP hay vẫn unknown; có trace/test/hợp đồng nào làm bằng chứng?
12. **Action:** fix code, sửa config/type resolution, cập nhật model, thêm regression case hoặc suppress hẹp?

## 19. Tổng kết

1. **Thiếu kiểu** làm analyzer không xác định đúng overload, đích gọi hoặc phiên bản API; nó có thể tạo đường cảnh báo giả hoặc bỏ qua đích gọi thật.
2. **Thiếu hợp đồng** khiến pre/postconditions, nullability và ngoại lệ không được khai thác; những API luôn trả non-null trên đường bình thường có thể bị coi `MAYBE_NULL`.
3. **Thiếu mô hình thư viện** làm mất quan hệ trả về, taint propagation, effect lên heap hoặc quyền sở hữu tài nguyên; tùy cách xử lý unknown mà tạo FP hoặc FN.
4. **Một annotation hoặc tên method không phải sự thật runtime**. Contract cần đúng phiên bản, đúng overload, đúng implementation và được xác minh khi cần.
5. **Xấp xỉ bảo thủ** có thể báo dư, nhưng **xấp xỉ lạc quan không có chứng cứ** có thể bỏ sót lỗi thật; ít findings không phải thước đo đủ về chất lượng.
6. **Đọc chính xác điểm lỗi**: `formatter.normalize` có thể NPE do receiver formatter null, dù giá trị return từ normalize luôn non-null.
7. **Để chứng minh FP**, cần lập luận mọi đường runtime hợp lệ đều không vi phạm đúng thuộc tính đang báo; chưa tái hiện được không phải chứng minh.
8. **Khắc phục đúng tầng**: bổ sung classpath, contract, model, phân giải call graph hoặc sửa code; tránh suppress/global disable tùy tiện.
9. **IDE/build/CI** cần ghi scope, dependency/version, unknown, timeout, regression cases và bằng chứng, không biến missing coverage thành `PASS` tuyệt đối.

**Kết luận:** Cảnh báo sai từ thiếu kiểu, thiếu hợp đồng hoặc thiếu mô hình thư viện không nên được xử lý bằng cách làm công cụ im lặng. Hãy xác minh **đúng phương thức được gọi**, **đúng điều kiện mà API bảo đảm**, **đúng hiệu ứng của bản thư viện đang chạy** và **đúng đường đi tới điểm lỗi**. Khi tìm được mắt xích bị thiếu, ta có thể sửa model/config hoặc code một cách có căn cứ, giảm false positive mà không đánh đổi bằng false negative, đồng thời đưa kết quả phân tích tĩnh Java vào IDE, build và CI với mức tin cậy rõ ràng.
