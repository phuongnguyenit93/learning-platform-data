# Null dereference, điều kiện sai và sử dụng giá trị không hợp lệ

## Mục tiêu học tập

Phân tích tĩnh mã Java thường phát hiện các **mẫu lỗi** (*bug patterns*) mà trình biên dịch không nhất thiết từ chối: truy cập một tham chiếu có thể `null`, viết điều kiện boolean không phản ánh ý định kiểm tra, hoặc đưa một giá trị nằm ngoài miền hợp lệ vào một phép toán/API. Cả ba nhóm có điểm chung: **mã hợp lệ về cú pháp vẫn có thể hỏng trên một đường thực thi cụ thể**.

Trong chương **Luật và mẫu lỗi** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`, bài học đi từ ngữ nghĩa Java đến cách rule dựa trên AST, bytecode, CFG, luồng dữ liệu và diễn giải trừu tượng phát hiện các nguy cơ. Người học cũng thực hành đọc cảnh báo, nhận diện *false positive* và đưa kết quả kiểm tra vào IDE, build, CI.

Sau bài học, bạn có thể:

1. Nhận diện **null dereference trực tiếp và gián tiếp** (gọi method, truy cập field, array length, auto-unboxing).
2. Phân tích chính xác việc đánh giá ngắn mạch của `&&` và `||` để tìm điều kiện null-check bị đảo hoặc không thể đúng.
3. Xác định **giá trị không hợp lệ** đối với array index, mẫu số phép chia, giới hạn miền dữ liệu, trạng thái `Optional` và hợp đồng API.
4. Theo dõi trạng thái `NULL`, `NON_NULL`, `MAYBE_NULL` và các ràng buộc đường đi qua CFG.
5. Phân biệt warning có **đường lỗi thực** với warning do join, alias, lời gọi liên phương thức hoặc mô hình không đủ chính xác.
6. Thiết kế guard, kiểm thử biên, triage và chính sách sửa/suppress cảnh báo phù hợp cho dự án Java.

## 1. Một bug pattern gồm những thành phần nào?

Một quy tắc phân tích tĩnh có thể xem xét:

| Thành phần | Câu hỏi của analyzer | Ví dụ |
| --- | --- | --- |
| **Nguồn trạng thái** | Giá trị này đến từ đâu? | Tham số, `Map.get`, lời gọi thư viện, phép tính |
| **Điều kiện đường đi** | Nhánh nào đã được chọn trước lúc dùng? | `x == null`, `index >= 0` |
| **Điểm sử dụng nhạy cảm** (*sink*) | Thao tác nào đòi hỏi một thuộc tính nhất định? | `name.length()` đòi hỏi `name != null` |
| **Hợp đồng** | Điều kiện đầu vào/đầu ra nào phải giữ? | `0 <= index < array.length` |
| **Kết quả kiểm tra** | Có đường đi khả thi vi phạm hợp đồng không? | `index = -1` dẫn đến truy cập sai |

Không phải rule nào cũng thực hiện suy luận sâu. Có rule nhận diện **cấu trúc AST** (ví dụ điều kiện lặp lại); có rule theo dõi **luồng dữ liệu** và tính nullness qua nhiều basic block; có rule dùng **symbolic execution** hoặc mô hình liên phương thức. Vì thế hai công cụ có thể cho kết quả khác nhau trên cùng một phương thức mà không nhất thiết công cụ nào “hỏng”.

### Ba nhóm lỗi trong bài

| Nhóm | Biểu hiện | Lỗi runtime có thể xảy ra |
| --- | --- | --- |
| **Null dereference** | Gọi method/đọc field/unbox khi tham chiếu `null` | `NullPointerException` |
| **Điều kiện sai** | Sai `&&`/`||`, điều kiện mâu thuẫn, nhánh thiếu guard, so sánh sai biên | Chọn sai đường xử lý, có thể kéo theo exception hoặc lỗi nghiệp vụ |
| **Giá trị không hợp lệ** | Chỉ số ngoài mảng, mẫu số bằng 0, đầu vào âm, `Optional` rỗng, integer overflow | Exception hoặc kết quả sai/vi phạm bất biến |

**Điều kiện sai không phải lúc nào cũng ném exception.** Chương trình có thể chạy bình thường nhưng trả sai kết quả, bỏ qua validation hoặc chấp nhận trạng thái không hợp lệ. Analyzer chỉ đánh giá theo **thuộc tính được rule kiểm tra**.

## 2. Null dereference: không chỉ là viết dấu chấm

Trong Java, một **tham chiếu** có thể mang giá trị `null`. Khi thao tác đòi hỏi một đối tượng thật nhưng nhận `null`, JVM thường ném `NullPointerException`.

```java
static int brokenLength(String value) {
    return value.length(); // NPE nếu value == null.
}
```

Đầu vào `null` là phản ví dụ:

```java
brokenLength(null); // NullPointerException
```

Nhưng null dereference còn có những hình thức kém hiển nhiên:

```java
static int directAndIndirect(
        String text, Integer count, int[] values) {
    int a = text.length();     // Dereference text.
    int b = count + 1;        // Auto-unboxing count -> int.
    int c = values.length;    // Đọc length đòi hỏi array khác null.
    return a + b + c;
}
```

| Biểu thức | Yêu cầu | Khi tham chiếu liên quan là `null` |
| --- | --- | --- |
| `text.length()` | `text != null` | `NullPointerException` |
| `text.charAt(0)` | `text != null` và chỉ số hợp lệ | NPE hoặc `StringIndexOutOfBoundsException` tùy trường hợp |
| `count + 1` với `Integer` | `count != null` trước auto-unboxing | NPE |
| `values.length` | `values != null` | NPE |
| `values[i]` | Array không null và chỉ số hợp lệ | NPE hoặc `ArrayIndexOutOfBoundsException` |
| `optional.get()` | `optional != null` và Optional có giá trị | NPE nếu biến null; `NoSuchElementException` nếu Optional rỗng |

Một rule tốt cần biết **thao tác nguy hiểm** và **điều kiện dẫn đến nó**, không chỉ tìm chuỗi `.length()` trong mã nguồn.

### 2.1. Nguồn null thường gặp ở ứng dụng Java

```java
import java.util.Map;

static int quota(Map<String, Integer> quotas, String userId) {
    Integer limit = quotas.get(userId);
    return limit.intValue(); // Có thể NPE nếu không có mapping.
}
```

`Map.get` trả `null` khi không có mapping; một số triển khai `Map` còn cho phép mapping tới chính giá trị `null`. Vì vậy không được coi việc gọi `get` thành công là bằng chứng kết quả khác null.

Những nguồn khác gồm: tham số không có hợp đồng non-null, phương thức thư viện có thể trả null, field chưa được gán sau khởi tạo, array reference có phần tử null, hoặc một nhánh gán null như sentinel.

**Chú ý:** Java yêu cầu biến cục bộ phải được *definitely assigned* trước khi đọc. Vì thế “đọc biến cục bộ primitive chưa khởi tạo” thường là lỗi **biên dịch**, không phải một bug pattern runtime giống null dereference. Field tham chiếu chưa được gán tường minh lại có giá trị mặc định `null`.

## 3. Sai `&&` và `||` trong điều kiện kiểm tra null

Toán tử `&&` và `||` của Java có **đánh giá ngắn mạch**:

- `A && B` chỉ đánh giá `B` nếu `A` là `true`.
- `A || B` chỉ đánh giá `B` nếu `A` là `false`.
- Thứ tự đánh giá là **từ trái sang phải**; điều này quan trọng khi vế phải có dereference hoặc side effect.

Ví dụ lỗi thứ nhất:

```java
static boolean brokenHasText(String text) {
    return text != null || !text.isBlank();
}
```

Giả sử ý định là “chuỗi khác null **và** không chỉ có khoảng trắng”. Ta theo dõi:

| Đầu vào | `text != null` | Có đánh giá `text.isBlank()`? | Kết quả thực |
| --- | --- | --- | --- |
| `null` | `false` | **Có** (vì `||` cần vế phải) | **NPE** |
| `""` | `true` | Không | `true`, nhưng đáng lẽ `false` |
| `"  "` | `true` | Không | `true`, nhưng đáng lẽ `false` |
| `"abc"` | `true` | Không | `true` |

Sửa:

```java
static boolean hasText(String text) {
    return text != null && !text.isBlank();
}
```

Với `text == null`, vế trái của `&&` là false nên vế phải **không được chạy**. Với chuỗi không null, mới gọi `isBlank()`. `String.isBlank()` có trong Java 11 trở lên.

### 3.1. Một biểu thức hỏng theo chiều ngược lại

```java
static boolean brokenIsMissing(String text) {
    return text == null && text.isBlank();
}
```

Nếu `text == null`, vế trái là true nên Java chạy `text.isBlank()` và ném NPE. Nếu `text != null`, vế trái false nên luôn trả false. Điều kiện này **không thực hiện được ý định** “null hoặc blank”.

Phép kiểm tra đúng:

```java
static boolean isMissing(String text) {
    return text == null || text.isBlank();
}
```

Ở đây, khi `text == null`, `||` ngắn mạch nên không dereference.

### 3.2. Không thay `&&`/`||` bằng `&`/`|` một cách máy móc

Java cho phép toán tử boolean `&` và `|`, nhưng **chúng đánh giá cả hai toán hạng**:

```java
// Có nguy cơ NPE khi text == null:
boolean valid = text != null & !text.isBlank();

// Đánh giá ngắn mạch và tránh gọi isBlank nếu null:
boolean safe = text != null && !text.isBlank();
```

Các dạng gần giống nhau có thể mang ngữ nghĩa rất khác nhau. Nếu có method call hoặc thay đổi trạng thái trong điều kiện, cần xem cả **side effect** và **thứ tự đánh giá**, không chỉ bảng chân trị.

## 4. Dùng CFG để chứng minh đường null dereference

Xét `brokenIsMissing` ở mục trên:

```mermaid
flowchart TD
    E([Entry: text]) --> C{"text == null?"}
    C -- "true: text=NULL" --> D["Gọi text.isBlank()"]
    C -- "false: text!=NULL" --> R["return false"]
    D --> X["NullPointerException"]
    R --> N([Normal exit])
    X --> EX([Exceptional exit])
```

Đường đến lỗi có điều kiện:

```text
PC = (text == null)
Sink = text.isBlank()
Yêu cầu của sink = (text != null)

PC ∧ yêu cầu an toàn = false
```

Ngược lại, **điều kiện xảy ra lỗi** là `text == null`, có đầu vào cụ thể thỏa. Rule có thể đưa ra warning có bằng chứng; không cần chạy mọi chuỗi có thể để biết nhánh đó nguy hiểm.

### 4.1. Phân tích nullness trên luồng dữ liệu

Miền trừu tượng nullness đơn giản:

```text
⊥          : đường không khả thi
NULL       : chắc chắn null
NON_NULL   : chắc chắn khác null
MAYBE_NULL : có thể null hoặc khác null
```

Các phép chuyển và hợp nhất mẫu:

```text
text = null            => NULL
text = "ready"         => NON_NULL
text = unknownCall()   => MAYBE_NULL (nếu chưa có hợp đồng đủ mạnh)

NULL ⊔ NON_NULL       => MAYBE_NULL
NON_NULL ⊔ NON_NULL   => NON_NULL
⊥ ⊔ NULL              => NULL
```

Sau một guard như:

```java
if (text == null) {
    return 0;
}
return text.length();
```

đường đi đến `length()` có điều kiện `text != null`, vì trường hợp null đã kết thúc. Analyzer *flow-sensitive* có thể **tinh chỉnh** trạng thái thành `NON_NULL` trên đường còn lại.

### 4.2. Thứ tự kiểm tra và phạm vi bảo vệ

```java
// Đúng: guard trước dereference.
if (text != null && text.length() > 2) {
    use(text);
}

// Sai: dereference đã xảy ra trước guard.
if (text.length() > 2 && text != null) {
    use(text);
}
```

Trong nhánh sai, `text.length()` được gọi trước khi chạy `text != null`. Một guard đặt **sau** lệnh có thể ném lỗi không bảo vệ được lệnh **trước** nó.

Ngoài ra, việc kiểm tra một biến tham chiếu rồi đọc lại từ **field hoặc lời gọi getter** chưa chắc kiểm tra cùng một giá trị:

```java
// Giữa hai lần gọi getter, kết quả có thể đổi; tùy thiết kế lớp.
if (store.currentName() != null) {
    return store.currentName().length();
}
```

Nếu getter có side effect, lấy dữ liệu từ nguồn ngoài hoặc trạng thái object bị thay đổi giữa hai lần gọi, null check lần đầu không chắc bảo vệ lần thứ hai. Một cách minh bạch hơn trong ngữ cảnh phù hợp:

```java
String current = store.currentName();
if (current == null) {
    return 0;
}
return current.length();
```

Với local `current` không bị gán lại giữa guard và dereference, điều kiện rõ ràng hơn. Tuy nhiên, việc cache kết quả getter **có thể thay đổi hành vi** nếu ứng dụng vốn dựa vào hai lần gọi khác nhau; chỉ refactor sau khi kiểm tra hợp đồng và side effect.

## 5. Điều kiện sai: mâu thuẫn, bao phủ toàn bộ và ngưỡng biên

Một nhánh có thể sai vì **không bao giờ đúng**, **luôn đúng**, hoặc **không phản ánh khoảng giá trị mong muốn**.

### 5.1. Điều kiện không thể đúng

```java
static boolean invalidRange(int value) {
    return value < 0 && value > 10; // Luôn false với mọi int.
}
```

Hai ràng buộc `value < 0` và `value > 10` mâu thuẫn. Phân tích ký hiệu có thể kiểm tra:

```text
X < 0 ∧ X > 10  => UNSAT
```

Nếu ý định là “giá trị **ngoài** khoảng `[0,10]`”:

```java
static boolean outsideRange(int value) {
    return value < 0 || value > 10;
}
```

### 5.2. Điều kiện luôn đúng

```java
static boolean almostAlways(int value) {
    return value >= 0 || value < 0; // Luôn true với mọi int.
}
```

Với kiểu nguyên Java, mọi giá trị hoặc không âm hoặc âm. Một rule có thể phát hiện điều kiện tautology; nhưng cảnh báo có cần sửa hay không còn phụ thuộc ý định code. Nếu lập trình viên muốn validation một miền cụ thể, viết tautology có thể khiến dữ liệu nguy hiểm được chấp nhận.

### 5.3. Sai ở biên của mảng

Với mảng dài `n`, chỉ số hợp lệ là:

```text
0 <= index < n
```

Vậy điều kiện **không hợp lệ** là:

```text
index < 0 || index >= n
```

Mã sai:

```java
static int brokenElement(int[] values, int index) {
    if (index < 0 && index >= values.length) {
        throw new IllegalArgumentException("index");
    }
    return values[index];
}
```

Với một mảng không null, `values.length >= 0`. Không thể có `index < 0` **đồng thời** `index >= values.length`, nên guard này **không bắt được chỉ số sai**. Khi `index=-1` hoặc `index=values.length`, việc truy cập ném `ArrayIndexOutOfBoundsException`.

Phiên bản dùng guard đúng:

```java
import java.util.Objects;

static int element(int[] values, int index) {
    Objects.requireNonNull(values, "values");
    if (index < 0 || index >= values.length) {
        throw new IndexOutOfBoundsException("index=" + index);
    }
    return values[index];
}
```

Một API khác của JDK là `Objects.checkIndex(index, values.length)`; API này có thể kiểm tra chỉ số khi miền Java/JDK được sử dụng hỗ trợ. Với mọi cách viết, phải quyết định rõ hợp đồng đầu vào null và ngoại lệ mong muốn.

### 5.4. Điều kiện đúng về cú pháp nhưng sai về nghiệp vụ

```java
static boolean shouldDiscount(int quantity, boolean vip) {
    return vip || quantity >= 100;
}
```

Điều kiện trên có nghĩa “khách VIP **hoặc** mua ít nhất 100 sản phẩm”. Nó không phải lỗi nếu đó là chính sách thật. Nếu chính sách yêu cầu **cả hai**, toán tử cần là `&&`. Analyzer không thể tự biết quy tắc nghiệp vụ khi không có hợp đồng, test hay tài liệu tương ứng.

**Lưu ý:** không phải mọi “điều kiện trông đáng ngờ” đều là bug; cần đối chiếu bằng chứng về ý định và giá trị hợp lệ.

## 6. Giá trị không hợp lệ: ngữ cảnh quyết định điều gì sai

Một giá trị nguyên `0` có thể hoàn toàn hợp lệ khi đếm sản phẩm nhưng **không hợp lệ nếu dùng làm mẫu số**. Một index `-1` có thể là sentinel được API trả về để nói “không tìm thấy”, nhưng không được đưa trực tiếp vào phép truy cập mảng.

| Thao tác | Điều kiện hợp lệ điển hình | Vi phạm có thể gây gì? |
| --- | --- | --- |
| `numerator / denominator` với `int` | `denominator != 0` | `ArithmeticException` |
| `array[index]` | Array không null và `0 <= index < length` | NPE hoặc `ArrayIndexOutOfBoundsException` |
| `list.get(index)` | `0 <= index < list.size()` | `IndexOutOfBoundsException` |
| `new int[size]` | `size >= 0` và đủ tài nguyên | `NegativeArraySizeException` hoặc lỗi tài nguyên |
| `optional.get()` | `optional != null` và `optional.isPresent()` | NPE hoặc `NoSuchElementException` |
| `Integer.parseInt(text)` | Chuỗi định dạng phù hợp cho kiểu `int` | `NumberFormatException` |
| `account.withdraw(amount)` | Theo hợp đồng, có thể yêu cầu `amount > 0` và đủ số dư | Vi phạm nghiệp vụ, ngay cả khi không ném exception |

### 6.1. Mẫu số không hợp lệ

```java
static int unsafeAverage(int sum, int count) {
    return sum / count; // Lỗi khi count == 0.
}
```

Một cách thiết kế hợp đồng rõ ràng:

```java
static int average(int sum, int count) {
    if (count <= 0) {
        throw new IllegalArgumentException("count must be positive");
    }
    return sum / count;
}
```

Kiểm tra `count <= 0` mạnh hơn điều kiện bắt buộc để **tránh phép chia cho 0**; nó phù hợp nếu API định nghĩa số lượng mẫu phải dương. Nếu `count` âm là hợp lệ theo bài toán khác, guard trên sẽ thay đổi hợp đồng. Hãy chọn validation theo nghiệp vụ, không chỉ theo gợi ý của analyzer.

### 6.2. Sai do overflow chứ không phải do null

```java
static boolean brokenFits(int start, int length, int capacity) {
    return start >= 0
            && length >= 0
            && start + length <= capacity;
}
```

Với `int`, `start + length` có thể **tràn 32 bit** và trở thành số âm, khiến phép so sánh cuối trả kết quả sai. Một cách kiểm tra dùng phép trừ an toàn hơn nếu đồng thời ràng buộc `capacity >= 0` và `0 <= start <= capacity`:

```java
static boolean fits(int start, int length, int capacity) {
    return capacity >= 0
            && start >= 0
            && start <= capacity
            && length >= 0
            && length <= capacity - start;
}
```

Ở đây `capacity - start` không âm và không tràn khi `0 <= start <= capacity <= Integer.MAX_VALUE`. Rule về invalid value và integer overflow cần suy luận **theo ngữ nghĩa số nguyên Java**, không coi `int` giống số nguyên toán học không giới hạn.

### 6.3. Phân biệt “không có giá trị” với “giá trị bằng 0”

```java
import java.util.OptionalInt;

static OptionalInt findQuota(java.util.Map<String, Integer> limits, String key) {
    Integer value = limits.get(key);
    return value == null ? OptionalInt.empty() : OptionalInt.of(value);
}
```

`OptionalInt.empty()` biểu diễn **không có quota khả dụng**, còn `OptionalInt.of(0)` biểu diễn **có quota và quota bằng 0**. Đây là hai trường hợp khác nhau. Ví dụ giả định `limits` và `key` đáp ứng hợp đồng non-null hoặc được kiểm tra ở nơi gọi; nếu không, việc gọi `limits.get` có thể phát sinh lỗi khác.

Không dùng sentinel như `-1` hay `0` để biểu diễn “thiếu dữ liệu” nếu các giá trị đó đồng thời có nghĩa hợp lệ, trừ khi hợp đồng API quy định rõ và caller xử lý nhất quán.

## 7. Case study: nhiều mẫu lỗi cùng xuất hiện ở một phương thức

Xét một API tính phần quota còn lại. `limits` ánh xạ mã người dùng tới giới hạn số lượng; `used` là lượng đã sử dụng.

### 7.1. Phiên bản có lỗi

```java
import java.util.Map;

public final class QuotaRules {
    private QuotaRules() {}

    static int brokenRemaining(
            Map<String, Integer> limits, String userId, int used) {
        Integer limit = limits.get(userId);

        if (limit == null && limit < 0) {
            return -1;
        }

        if (used < 0 && used > limit) {
            return -1;
        }

        return limit - used;
    }
}
```

Các lỗi có thể tách thành các vấn đề riêng:

1. Nếu `limits == null`, lời gọi `limits.get` ném NPE. Có thể đây là vi phạm tiền điều kiện đã được công bố, hoặc thiếu validation ở biên API.
2. Nếu `limits.get(userId) == null`, điều kiện `limit == null` đúng rồi Java cố **auto-unbox `limit`** để so sánh `limit < 0`, dẫn đến NPE. Đây là một null dereference **không có dấu chấm truy cập trên biến `limit`**.
3. Với `limit >= 0`, điều kiện `used < 0 && used > limit` không thể đúng. Nó không kiểm tra được “`used` ngoài khoảng từ 0 tới `limit`”.
4. `return limit - used` có thể cho số âm nếu `used > limit`, hoặc tràn `int` nếu không có ràng buộc phù hợp; đây là vi phạm hợp đồng quota ngay cả khi chương trình không ném exception.
5. Mã không phân biệt rõ “không tồn tại quota” và “quota có giá trị 0”.

### 7.2. Chứng minh qua các đầu vào

| `limits` | `userId` | `used` | Điều xảy ra ở bản lỗi |
| --- | --- | ---: | --- |
| `{"gold":10}` | `"gold"` | 5 | Trả 5 |
| `{}` | `"gold"` | 5 | NPE tại phép so sánh `limit < 0` |
| `{"gold":10}` | `"gold"` | -1 | Guard thứ hai sai; trả 11, chấp nhận lượng dùng âm |
| `{"gold":10}` | `"gold"` | 11 | Guard thứ hai sai; trả -1 |
| `{"gold":0}` | `"gold"` | 0 | Trả 0, trường hợp hợp lệ tùy hợp đồng |
| `null` | `"gold"` | 0 | NPE tại `limits.get` |

Ở đây mô tả map theo dạng ký hiệu để đọc bảng; không phải cú pháp literal Java. Có thể dùng `Map.of("gold", 10)` và `Map.of()` để tạo các map tương ứng (Java 9+).

**Không phải cứ ném NPE là analyzer biết nên sửa ra sao.** Nếu hợp đồng yêu cầu `limits` khác null, `Objects.requireNonNull(limits)` có thể là cách từ chối đầu vào cố ý. Nhưng `limit` lấy từ `get` lại cần có nhánh xử lý thiếu mapping theo yêu cầu nghiệp vụ.

### 7.3. Bản sửa có hợp đồng rõ ràng

Trong ví dụ này, ta chọn hợp đồng:

- `limits` và `userId` không được null.
- `used` phải không âm.
- Thiếu mapping hoặc mapping có giá trị `null` nghĩa là chưa có quota: trả kết quả **rỗng**.
- Quota có mặt phải không âm; nếu không, báo dữ liệu cấu hình sai.
- Không chấp nhận `used > limit`.

```java
import java.util.Map;
import java.util.Objects;
import java.util.OptionalInt;

public final class QuotaRulesFixed {
    private QuotaRulesFixed() {}

    static OptionalInt remaining(
            Map<String, Integer> limits, String userId, int used) {
        Objects.requireNonNull(limits, "limits");
        Objects.requireNonNull(userId, "userId");

        if (used < 0) {
            throw new IllegalArgumentException("used must be >= 0");
        }

        Integer limit = limits.get(userId);
        if (limit == null) {
            return OptionalInt.empty();
        }

        if (limit < 0) {
            throw new IllegalStateException("negative quota");
        }
        if (used > limit) {
            throw new IllegalArgumentException("used exceeds quota");
        }
        return OptionalInt.of(limit - used);
    }
}
```

Vì sau các guard ta có `0 <= used <= limit <= Integer.MAX_VALUE`, hiệu `limit - used` nằm trong `[0, Integer.MAX_VALUE]`; không có tràn `int` trong phép trừ đó. Giá trị nullable `Integer limit` chỉ được auto-unbox **sau khi** đã loại `null`.

Ở nhánh `limit == null`, sự khác biệt giữa **không có key** và **key ánh xạ tới null** đã được gộp theo hợp đồng chọn ở đầu mục. Nếu nghiệp vụ cần phân biệt hai trường hợp, dùng `containsKey` và mô hình `Map` tương ứng thay vì mặc định chúng giống nhau.

### 7.4. Chuỗi guard dưới dạng CFG

```mermaid
flowchart TD
    E([Entry]) --> N{"limits hoặc userId null?"}
    N -- "true" --> NP["Ném NullPointerException có chủ đích"]
    N -- "false" --> U{"used < 0?"}
    U -- "true" --> IA["Ném IllegalArgumentException"]
    U -- "false" --> G["limit = limits.get(userId)"]
    G --> M{"limit == null?"}
    M -- "true" --> EM["return OptionalInt.empty()"]
    M -- "false" --> L{"limit < 0?"}
    L -- "true" --> IS["Ném IllegalStateException"]
    L -- "false" --> O{"used > limit?"}
    O -- "true" --> IE["Ném IllegalArgumentException"]
    O -- "false" --> R["return OptionalInt.of(limit-used)"]
```

Nhìn CFG, tại nút cuối ta biết tất cả điều kiện cần: `limits` có thể gọi được, `limit != null`, `used >= 0`, `limit >= 0` và `used <= limit`. Những guard này **tích lũy ràng buộc** để bảo vệ phép trừ.

## 8. Một rule phân tích tĩnh nhận ra mẫu lỗi bằng cách nào?

### 8.1. Pattern matching trên AST hoặc bytecode

Một rule đơn giản có thể tìm những điều kiện như:

```java
if (value == null && value.length() > 0) {
    // ...
}
```

Nếu `value == null` là true, vế phải được đánh giá và dereference null. Một số công cụ nhận diện điều này từ cấu trúc boolean cùng thông tin symbol, không cần mô hình heap liên phương thức.

Với bytecode, điều kiện, auto-unboxing và dereference được biểu diễn bằng các instruction và nhánh. Analyzer có thể dựng CFG từ bytecode rồi ánh xạ vị trí cảnh báo về dòng nguồn nếu có thông tin phù hợp. **Không nên mặc định mọi rule báo đúng một dòng Java giống nhau**: đôi khi nguy cơ xuất phát từ auto-unboxing được sinh bởi compiler hoặc lời gọi thư viện.

### 8.2. Phân tích luồng dữ liệu

Tại mỗi basic block:

```text
IN[B]  = join(OUT[predecessor])
OUT[B] = transfer_B(IN[B])
```

Ví dụ `Map.get` có thể trả `MAYBE_NULL`. Sau `if (limit == null) return ...;`, đường đi còn lại có `NON_NULL`; nếu biến không bị ghi lại hay thay bằng giá trị khác, rule có thể loại cảnh báo unboxing.

Tại điểm join, trạng thái từ nhiều nhánh có thể bị gộp. Với miền nullness:

```text
NON_NULL ⊔ NULL = MAYBE_NULL
```

Nếu một analyzer chỉ thấy `MAYBE_NULL` tại sink, nó có thể báo *possible* dereference, nhưng phải xem các ràng buộc đường đi có loại được trường hợp null khi sink thực sự chạy không.

### 8.3. Phân tích ràng buộc và điều kiện bất khả thi

Với điều kiện:

```java
if (index < 0 && index >= values.length) {
    ...
}
```

Nếu `values` khác null và mảng có độ dài `n >= 0`, công thức:

```text
index < 0 ∧ index >= n ∧ n >= 0
```

không có nghiệm. Một analyzer có lý luận khoảng, quan hệ hoặc symbolic execution có thể đánh dấu nhánh **không khả thi**.

Trong thực tế, solver còn phải hiểu kiểu dữ liệu Java, overflow, mảng, alias và phương thức. Các giới hạn của mô hình hoặc ngân sách solver có thể khiến analyzer trả “không kết luận” thay vì chứng minh được điều kiện sai.

### 8.4. Phân tích liên phương thức và summary

```java
static String maybeName(boolean enabled) {
    return enabled ? "ok" : null;
}

static int risky(boolean enabled) {
    return maybeName(enabled).length();
}
```

Nếu `enabled=false`, lời gọi trả null rồi dereference. Một analyzer chỉ đọc thân `risky` nhưng không có hợp đồng hoặc summary của `maybeName` có thể không nhận diện chắc chắn đường lỗi. Nội tuyến phân tích hoặc dùng summary giữ quan hệ `enabled=false ⇒ result=NULL` giúp xác định nguyên nhân.

Nếu call graph không nhận đủ đích, thư viện không có mô hình hoặc một rule chỉ phân tích nội bộ, kết quả sẽ khác nhau. Không được suy từ tên công cụ rằng mọi rule đều có phân tích liên phương thức đầy đủ.

## 9. False positive và false negative: kiểm tra đường đi thật

### 9.1. False positive do mất tương quan giữa biến

```java
static int safeFlaggedLength(boolean enabled) {
    String text;
    boolean canRead;
    if (enabled) {
        text = "ok";
        canRead = true;
    } else {
        text = null;
        canRead = false;
    }
    if (canRead) {
        return text.length();
    }
    return 0;
}
```

Hai trạng thái thực tại điểm hợp nhất:

```text
(canRead = true,  text = NON_NULL)
(canRead = false, text = NULL)
```

Một phân tích không quan hệ có thể chỉ giữ:

```text
canRead ∈ {true, false}
text ∈ {NULL, NON_NULL}
```

Nó có thể tưởng tượng tổ hợp **`canRead=true` và `text=NULL`**, dù không đường nào của phương thức tạo tổ hợp đó. Nếu rule báo NPE dựa vào tổ hợp giả, đây là **false positive sau khi đã chứng minh hai đường thực an toàn**.

### 9.2. True positive không cần mẫu lỗi quá phức tạp

```java
static int realProblem(java.util.Map<String, String> users, String key) {
    return users.get(key).length();
}
```

Chỉ cần `users` khác null nhưng **không chứa `key`**, `get` trả null và `length()` ném NPE. Có đầu vào thực tái hiện được:

```java
realProblem(java.util.Map.of(), "missing");
```

Sự tồn tại của một đường lỗi thực quan trọng hơn việc tool nói “maybe null”. Ngược lại, **không quan sát thấy lỗi trong vài test** không chứng minh đường báo lỗi bất khả thi.

### 9.3. False negative do giả định không đúng hoặc thiếu phạm vi

Một analyzer có thể bỏ sót nguy cơ nếu:

- Xem lời gọi có thể trả null là `NON_NULL` mà không có hợp đồng đúng.
- Bỏ qua auto-unboxing hoặc đường ngoại lệ trong mô hình.
- Không phân tích callee thực sự được gọi qua interface/reflection.
- Không hiểu thay đổi heap/alias giữa guard và sink.
- Cạn giới hạn đường đi nhưng báo kết quả sạch như thể đã chứng minh an toàn.

Phân tích trừu tượng kiểu **over-approximation sound** bảo toàn các đường có thể xảy ra trong phạm vi được mô hình hóa; nó có thể báo thừa. False negative lại có thể đến từ giả định sai, mô hình thiếu hoặc việc cắt bỏ đường thật. Cần tách nguyên nhân thuật toán khỏi tình trạng một lần quét chưa hoàn tất.

## 10. Cách đọc và xử lý một warning Java

Khi IDE hoặc CI báo `Possible null dereference`, `Condition always false`, `Array index may be out of bounds` hay `Division by zero`, hãy điều tra theo thứ tự:

1. **Xác định rule và sink.** Dòng nào chứa thao tác nhạy cảm? Là lời gọi method, auto-unboxing, truy cập array hay phép chia?
2. **Xác định hợp đồng.** Tham chiếu cần non-null hay chỉ số cần trong khoảng nào? `0`, `-1` hoặc `null` có ý nghĩa hợp lệ theo nghiệp vụ không?
3. **Truy ngược nguồn giá trị.** Tham số, `Map.get`, kết quả helper, field, API ngoài hay phép tính nào tạo giá trị?
4. **Vẽ các nhánh liên quan trên CFG.** Đặt guard trước/sau sink; kiểm tra `&&`, `||`, thứ tự đánh giá, các đường `return` và `throw`.
5. **Ghi điều kiện của đường lỗi.** Ví dụ `limit == null`, `index < 0` hoặc `denominator == 0`; xem có đầu vào thỏa đồng thời các điều kiện này không.
6. **Xét Java semantics.** Auto-unboxing, overflow của `int`, ngoại lệ, nullness, alias, side effect, thứ tự lệnh và race nếu có liên quan.
7. **Kiểm tra mô hình phân tích.** Rule có xử lý liên phương thức, library summary, call graph, đường ngoại lệ và các loại annotation đã dùng không?
8. **Tìm phản ví dụ tái hiện.** Dùng đầu vào tại giá trị biên hoặc model mà analyzer cung cấp; xác nhận trên đúng commit, JDK và dependencies.
9. **Phân loại bằng bằng chứng.** Lỗi khả thi thì sửa code/hợp đồng; cảnh báo sai đã chứng minh thì cân nhắc làm rõ code, bổ sung summary/annotation hoặc suppress có phạm vi hẹp.
10. **Lưu kết quả vào workflow.** Ghi rule ID, mức độ ảnh hưởng, đường dữ liệu, bản build, quyết định và test hồi quy khi phù hợp.

### 10.1. Bảng chọn cách sửa

| Vấn đề | Sửa ưu tiên | Tránh |
| --- | --- | --- |
| `Map.get` trả null rồi dereference | Xác định hành vi “không tìm thấy”, guard hoặc return kiểu thể hiện vắng mặt | Gọi `.length()` ngay và hy vọng key luôn tồn tại |
| Null-check dùng sai `&&`/`||` | Viết điều kiện theo đúng bảng chân trị và short-circuit | Đổi toán tử mà không kiểm tra tác động ở nhánh khác |
| Array index sai biên | Kiểm tra `index < 0 || index >= length` hoặc API kiểm tra chỉ số | Dùng `&&` hoặc quên độ dài 0 |
| Mẫu số có thể bằng 0 | Guard/hợp đồng đúng ở trước phép chia | Dùng exception catch che giấu đầu vào không hợp lệ |
| Tính kích thước có thể overflow | Ràng buộc cận hoặc dùng `Math.addExact` khi phù hợp | So sánh sau một phép cộng có thể overflow |
| Cảnh báo null giả do join | Giữ quan hệ đường đi, refactor rõ guard, cải thiện model | Suppress diện rộng mà không chứng minh |

**Suppress không phải sửa lỗi.** Nếu dùng suppression theo khả năng của công cụ, cần ghi lý do cụ thể, nơi áp dụng nhỏ nhất và thời điểm đánh giá lại. Tránh thêm annotation non-null sai sự thật chỉ để tắt warning: nó có thể làm analyzer bỏ sót lỗi ở nơi gọi khác.

## 11. Kiểm thử biên bằng JUnit 5

Các ví dụ dưới đây minh họa điều kiện nguy hiểm và bản sửa. Có thể đặt những lớp `QuotaRules`, `QuotaRulesFixed` cùng các method minh họa vào source tương ứng rồi dùng JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;
import java.util.OptionalInt;
import org.junit.jupiter.api.Test;

class BugPatternsTest {
    @Test
    void wrongNullCheckThrows() {
        assertThrows(NullPointerException.class,
                () -> brokenHasText(null));
        assertTrue(brokenHasText("")); // Giá trị true là biểu hiện lỗi logic.
    }

    @Test
    void correctedTextCheckHandlesNullAndBlank() {
        assertFalse(hasText(null));
        assertFalse(hasText(""));
        assertFalse(hasText("  "));
        assertTrue(hasText("abc"));
    }

    @Test
    void unsafeQuotaCaseHasRealNullPath() {
        assertThrows(NullPointerException.class,
                () -> QuotaRules.brokenRemaining(Map.of(), "gold", 5));
    }

    @Test
    void correctedQuotaUsesExplicitContract() {
        assertEquals(OptionalInt.empty(),
                QuotaRulesFixed.remaining(Map.of(), "gold", 5));
        assertEquals(OptionalInt.of(5),
                QuotaRulesFixed.remaining(Map.of("gold", 10), "gold", 5));
        assertThrows(IllegalArgumentException.class,
                () -> QuotaRulesFixed.remaining(
                        Map.of("gold", 10), "gold", -1));
        assertThrows(IllegalArgumentException.class,
                () -> QuotaRulesFixed.remaining(
                        Map.of("gold", 10), "gold", 11));
    }

    // Các helper bên dưới là cùng logic với phần giải thích ở trên.
    private static boolean brokenHasText(String text) {
        return text != null || !text.isBlank();
    }

    private static boolean hasText(String text) {
        return text != null && !text.isBlank();
    }
}
```

Test minh họa NPE thực, hành vi boolean sai và hợp đồng của bản sửa. Nó **không tự chứng minh** toàn bộ các đường trong ứng dụng lớn là an toàn. Khi có side effect, framework, đa luồng hoặc dữ liệu ngoài, cần thêm kiểm thử và bằng chứng phân tích phù hợp.

### 11.1. Đưa rule vào IDE, build và CI

- **IDE:** hiển thị lỗi tại chỗ để developer xem giá trị, guard và đường gọi gần nhất. Lưu ý một số rule chỉ chạy trên phần mã đang sửa hoặc có giới hạn phân tích.
- **Build:** kết hợp compile-time checking và phân tích source/bytecode tùy công cụ. Compiler Java bắt lỗi kiểu và definitely-assigned, nhưng không đảm bảo loại mọi null dereference hay lỗi nghiệp vụ.
- **CI:** chạy bộ rule thống nhất trên classpath và artifact nhất quán; ưu tiên cảnh báo mới hoặc nghiêm trọng, lưu kết quả đã hoàn tất hay chưa, so sánh với baseline.
- **Review:** một warning cần ít nhất rule ID, vị trí sink, đường dữ liệu nghi ngờ, điều kiện gây lỗi và kết quả kiểm chứng; không đánh giá chỉ từ tên rule hoặc mức severity.

Các công cụ thuộc hệ sinh thái Java như SpotBugs, Error Prone hoặc những bộ kiểm tra nullness có thể triển khai **những loại quy tắc khác nhau**. Hãy dùng tài liệu của phiên bản công cụ và rule thực tế; không áp một danh sách rule ID hoặc một cơ chế phân tích chung cho mọi sản phẩm.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Với `text != null || !text.isBlank()`, trường hợp nào ném NPE?

**Đáp án:** `text == null`. Vế trái false làm `||` đánh giá vế phải; dereference `text` ném NPE.

**Câu 2.** Vì sao `text == null && text.isBlank()` không thực hiện kiểm tra “null hoặc blank”?

**Đáp án:** Khi null, vế trái true nên dereference null; khi không null, vế trái false nên không xét blank. Điều kiện đúng cho ý định đó là `text == null || text.isBlank()`.

**Câu 3.** Lệnh `int total = boxed + 1;` có thể ném NPE khi `boxed` là `Integer` không?

**Đáp án:** Có. Java phải auto-unbox `Integer` thành `int` trước phép cộng; nếu `boxed == null`, việc unbox ném NPE.

**Câu 4.** Tại sao `index < 0 && index >= array.length` không kiểm tra được chỉ số mảng sai?

**Đáp án:** Độ dài mảng không âm. Không thể có một `index` vừa âm vừa lớn hơn hoặc bằng một số không âm. Điều kiện sai cần kiểm tra là `index < 0 || index >= array.length`, sau khi bảo đảm array khác null.

**Câu 5.** `Integer quota = map.get(key)` có đủ bảo đảm `quota != null` khi `map` không null không?

**Đáp án:** Không. Khi key vắng mặt, `Map.get` trả null; một số `Map` còn cho phép mapping tới null.

**Câu 6.** Trong bản lỗi `brokenRemaining`, đầu vào nào tạo NPE từ chính biến `limit`?

**Đáp án:** Một map không chứa `userId`. `limit == null` là true, rồi `limit < 0` yêu cầu auto-unbox null.

**Câu 7.** Vì sao `start + length <= capacity` có thể cho kết quả sai dù `start`, `length` không âm?

**Đáp án:** Phép cộng kiểu `int` có thể tràn 32-bit, quay về số âm; so sánh phía sau dùng giá trị đã overflow.

**Câu 8.** Hai trạng thái `(canRead=true,text=NON_NULL)` và `(canRead=false,text=NULL)` có đường nào gọi `text.length()` trên null khi guard là `if(canRead)` không?

**Đáp án:** Không. Cảnh báo từ tổ hợp giả `(true,NULL)` sẽ là false positive nếu mã và các giả định không thay đổi. Phân tích không quan hệ có thể tạo tổ hợp giả khi join.

**Câu 9.** Analyzer báo `Possible division by zero`. Đã đủ cơ sở khẳng định lỗi thật chưa?

**Đáp án:** Chưa. Cần xác định có đường đi khả thi đưa mẫu số bằng 0 tới phép chia, xét guard, điều kiện giá trị, mô hình Java và khả năng tái hiện.

**Câu 10.** Có nên thêm annotation `@NonNull` cho một method thật sự có thể trả null để tắt warning?

**Đáp án:** Không. Hợp đồng sai có thể khiến analyzer loại bỏ một đường lỗi thật và tạo false negative ở các caller. Nên sửa API, bổ sung guard hoặc biểu diễn kết quả vắng mặt đúng sự thật.

## Ghi nhớ

- **Null dereference** bao gồm cả truy cập trực tiếp lẫn **auto-unboxing**, array access và các API đòi hỏi đối tượng khác null.
- **`&&` và `||` không thể hoán đổi tùy ý**: thứ tự và đánh giá ngắn mạch quyết định vế chứa dereference có chạy không.
- **Giá trị hợp lệ phụ thuộc sink và hợp đồng**: một chỉ số cần trong khoảng, một mẫu số cần khác 0, một quota cần thỏa quy tắc nghiệp vụ.
- **Cảnh báo của static analyzer là kết quả suy luận trên mô hình**; phải phân biệt đường lỗi khả thi, trạng thái giả, giới hạn thư viện/call graph và phân tích chưa hoàn tất.
- Khi đưa rule Java vào **IDE, build và CI**, hãy đi từ **nguồn giá trị → điều kiện đường đi → điểm sử dụng → phản ví dụ/sửa lỗi → kiểm thử hồi quy**, thay vì chỉ tắt warning.
