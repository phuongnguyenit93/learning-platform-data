# Chọn lambda, tham chiếu phương thức hoặc phương thức có tên theo khả năng đọc

Trong Java, cùng một hành vi thường có thể được diễn đạt bằng **lambda expression**, **method reference** hoặc **phương thức có tên**. Chẳng hạn, khi chuyển mọi chuỗi trong danh sách thành chuỗi đã bỏ khoảng trắng ở đầu và cuối, ta có thể viết `s -> s.trim()` hoặc `String::trim`; nếu cần một quy tắc chuẩn hóa nghiệp vụ phức tạp, ta có thể tách nó thành phương thức `normalizeCustomerName` rồi truyền phương thức ấy vào pipeline.

Cách viết **ngắn nhất không tự động là cách dễ đọc nhất**. Trong lập trình hàm (*Functional Programming*), phép biến đổi nhỏ cần dễ hợp thành, nhưng một chuỗi các hàm cũng phải cho người đọc biết **đầu vào, đầu ra, ý định nghiệp vụ, thứ tự thực hiện và tác dụng phụ**. Lựa chọn cú pháp tốt giúp người xem hiểu *điều gì đang xảy ra* mà không phải giải mã liên tục các callback dài hoặc đi tìm định nghĩa phương thức.

Bài học thuộc chương **Lambda trong Java**, tập trung vào **tiêu chí lựa chọn ba cách biểu diễn theo khả năng đọc**, không chỉ vào cách viết đúng cú pháp. Nội dung sử dụng ví dụ Java 8 trở lên, nêu rõ các trường hợp cần phiên bản mới hơn. Những khái niệm về hàm thuần khiết, dữ liệu bất biến, hàm bậc cao và hợp thành sẽ được áp dụng xuyên suốt.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt lambda, method reference và phương thức có tên theo **hình thức**, **kiểu đích** và **vai trò**.
2. Nhận diện bốn nhóm method reference thông dụng: `Type::staticMethod`, `object::instanceMethod`, `Type::instanceMethod` và `Type::new`.
3. Chọn lambda khi cần **thích nghi đối số hoặc kết hợp thao tác ngắn**, chọn method reference khi chỉ **chuyển tiếp rõ ràng**, chọn phương thức có tên khi cần **đặt tên cho một quy tắc có ý nghĩa**.
4. Hiểu các khác biệt ngữ nghĩa khi refactor: receiver được đánh giá khi nào, null, overload, capture, exception và tác dụng phụ.
5. Thiết kế pipeline Stream dễ đọc, dễ kiểm thử, giữ logic dữ liệu tách khỏi I/O khi phù hợp.
6. Sử dụng checklist và các bài tập để đánh giá lựa chọn cú pháp trong một codebase thực tế.

## 1. Ba cách biểu diễn một hành vi

Xét một phép chuẩn hóa chuỗi `String → String` bằng cách bỏ khoảng trắng hai đầu:

```java
import java.util.function.UnaryOperator;

class TextRules {
    static String normalize(String text) {
        return text.trim();
    }

    static void demo() {
        // 1. Lambda:
        UnaryOperator<String> byLambda = s -> s.trim();

        // 2. Method reference tới phương thức instance qua kiểu:
        UnaryOperator<String> byReference = String::trim;

        // 3. Phương thức có tên, được chuyển tiếp bằng reference:
        UnaryOperator<String> byNamedMethod = TextRules::normalize;

        System.out.println(byLambda.apply("  Lan  "));     // Lan
        System.out.println(byReference.apply("  Lan  "));  // Lan
        System.out.println(byNamedMethod.apply("  Lan  ")); // Lan
    }
}
```

Cả ba đối tượng đều có kiểu đích `UnaryOperator<String>`, tức là một hàm nhận một `String` và trả về một `String`. Điều khác biệt là **cách diễn đạt ý định**:

| Cách viết | Điều người đọc thấy ngay | Điểm mạnh | Điểm cần cân nhắc |
|---|---|---|---|
| `s -> s.trim()` | Hành vi cụ thể ngay tại nơi dùng | Rõ cách thích nghi đối số; dễ sửa biểu thức ngắn | Lặp logic nếu dùng nhiều nơi |
| `String::trim` | Tên phương thức thư viện | Ngắn, chuyển tiếp trực tiếp, ít nhiễu cú pháp | Phải biết phương thức đích; không biểu đạt phép tính mới |
| `TextRules::normalize` | Ý định do miền ứng dụng đặt tên | Cho phép tái sử dụng, kiểm thử và mô tả quy tắc | Người đọc có thể phải mở định nghĩa |

**Không có thứ tự ưu tiên tuyệt đối** giữa ba lựa chọn. Một method reference khó đoán ý nghĩa có thể kém rõ ràng hơn lambda; một lambda dài có thể che lấp quy tắc quan trọng đáng được đặt tên.

### 1.1. Kiểu đích vẫn quyết định việc gọi được hay không

Trong Java, lambda và method reference thường cần một **functional interface** làm *target type*: interface có một phương thức trừu tượng chức năng (*single abstract method*, SAM). Chẳng hạn:

```java
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.Consumer;

Function<String, Integer> length = String::length;
Predicate<String> empty = String::isEmpty;
Consumer<String> printer = System.out::println;
```

Hai biểu thức đầu hoạt động như phép tính trả giá trị; `printer` thực hiện I/O. Chúng đều có thể viết bằng method reference nhưng **không có cùng tính thuần khiết**. Phải đọc cả **kiểu**, **phương thức được tham chiếu** và **ngữ cảnh sử dụng**.

## 2. Khi nào nên dùng lambda?

Lambda diễn tả một hành vi ngay tại chỗ:

```java
import java.util.function.Predicate;

Predicate<Integer> positive = n -> n > 0;
```

Khi người đọc chỉ cần thấy phép tính ngắn và rõ, một lambda như trên là lựa chọn tự nhiên. Nó không tạo nhu cầu đặt tên một phương thức dùng đúng một lần và không buộc người đọc chuyển sang vị trí khác để xem logic.

### 2.1. Phép tính ngắn, một mục đích

```java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> numbers = java.util.Arrays.asList(-2, 0, 3, 8);

List<Integer> positives = numbers.stream()
        .filter(n -> n > 0)
        .collect(Collectors.toList());

// positives = [3, 8]
```

Lambda `n -> n > 0` vừa đủ ngắn để không cắt mạch đọc của pipeline. Việc tách một phương thức có tên `isPositive` có thể hữu ích nếu đây là một quy tắc được dùng nhiều nơi, nhưng không bắt buộc chỉ vì dự án theo phong cách hàm.

### 2.2. Khi cần thích nghi đối số

Method reference phù hợp với **chuyển tiếp lời gọi**. Nhưng nếu cần thêm tham số cố định, biến đổi thứ tự hoặc kết hợp kết quả, lambda thường rõ hơn:

```java
import java.util.function.Function;

Function<String, String> prefixed =
        code -> "ORD-" + code;

Function<String, Boolean> hasPrefix =
        value -> value.startsWith("ORD-");
```

Ở đây không có một method reference đơn giản tương đương cho việc **cố định** chuỗi `"ORD-"` và tiếp tục nhận chuỗi khác. Có thể tạo đối tượng hoặc phương thức hỗ trợ, nhưng làm vậy chỉ để xóa lambda có thể khiến mã dài và khó hiểu hơn.

Nếu cần hai bước rất ngắn:

```java
Function<String, String> normalizeCode =
        code -> code.trim().toUpperCase(java.util.Locale.ROOT);
```

Lambda nói trực tiếp **thứ tự**: `trim` rồi chuyển sang chữ hoa với locale xác định. Nếu quy tắc này lặp lại hoặc có ý nghĩa nghiệp vụ, đây là ứng viên để chuyển thành phương thức có tên.

### 2.3. Khi cần biểu thức điều kiện ngắn

```java
Function<Integer, String> signLabel = n ->
        n > 0 ? "positive" : n < 0 ? "negative" : "zero";
```

Biểu thức hợp lệ, nhưng hai phép điều kiện lồng nhau có thể khó đọc. Khi logic cần giải thích hoặc các nhánh dài hơn, dùng thân khối:

```java
Function<Integer, String> signLabelReadable = n -> {
    if (n > 0) return "positive";
    if (n < 0) return "negative";
    return "zero";
};
```

Hoặc tách thành phương thức có tên `classifySign` nếu quy tắc này là khái niệm miền dữ liệu hoặc sẽ được tái sử dụng.

### 2.4. Không nên dùng lambda dài chỉ để tránh đặt tên

Phản ví dụ:

```java
List<String> labels = rawCodes.stream()
        .map(code -> {
            String cleaned = code.trim();
            if (cleaned.isEmpty()) {
                return "UNKNOWN";
            }
            String normalized = cleaned.toUpperCase(
                    java.util.Locale.ROOT);
            if (!normalized.startsWith("SKU-")) {
                normalized = "SKU-" + normalized;
            }
            return normalized;
        })
        .collect(java.util.stream.Collectors.toList());
```

Mặc dù cú pháp hợp lệ nếu `rawCodes` có kiểu danh sách chuỗi, quá nhiều quy tắc đang chen vào `map`. Pipeline lúc này khó quan sát cấu trúc chung vì mắt người đọc phải đi qua một khối xử lý chi tiết.

Cách cải thiện sẽ được trình bày ở phần phương thức có tên: **đặt tên cho phép biến đổi có ý nghĩa**, không phải tách mọi biểu thức một dòng thành phương thức.

## 3. Khi nào nên dùng method reference?

**Method reference** là cú pháp tạo giá trị của một functional interface bằng cách chỉ ra một phương thức hoặc constructor đã có. Nó đặc biệt rõ ràng khi lambda chỉ làm công việc **chuyển tiếp đối số tới phương thức đó**.

Ví dụ tương đương trong ngữ cảnh thích hợp:

```java
import java.util.function.Function;

Function<String, Integer> byLambda = s -> s.length();
Function<String, Integer> byReference = String::length;
```

Đọc `String::length` như “độ dài của chuỗi đầu vào”. Nó ngắn gọn, tránh thêm tên biến `s` không mang thông tin mới.

### 3.1. Bốn hình dạng thường gặp

| Hình dạng | Ví dụ | Ý nghĩa |
|---|---|---|
| `Type::staticMethod` | `Integer::parseInt` | Gọi một phương thức static |
| `object::instanceMethod` | `System.out::println` | Gọi trên một đối tượng đã xác định |
| `Type::instanceMethod` | `String::trim` | Đối tượng nhận lời gọi được đưa vào làm tham số đầu tiên |
| `Type::new` | `ArrayList::new` | Gọi constructor để tạo đối tượng |

Ngoài ra, Java có **tham chiếu constructor mảng** như `String[]::new`, thường dùng với `IntFunction<String[]>`.

### 3.2. Method reference tới phương thức static

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<String> source = Arrays.asList("10", "20", "30");

List<Integer> numbers = source.stream()
        .map(Integer::parseInt)
        .collect(Collectors.toList());

// numbers = [10, 20, 30]
```

`Integer::parseInt` chuyển tiếp lời gọi `text -> Integer.parseInt(text)`. Nếu chuỗi không hợp lệ, phương thức vẫn có thể ném `NumberFormatException`. **Method reference không tự chuyển ngoại lệ thành giá trị `Result`**.

### 3.3. Method reference gắn với một đối tượng cụ thể

```java
import java.io.PrintStream;
import java.util.function.Consumer;

PrintStream output = System.out;
Consumer<String> printMessage = output::println;

printMessage.accept("Đã xử lý");
```

Đối tượng `output` đã được xác định **khi tạo reference**. Khi gọi `accept`, Java gọi `println` trên đối tượng ấy.

Đối với functional interface `Consumer<String>`, phương thức được tham chiếu được dùng để tạo tác dụng phụ ghi ra luồng. Chọn method reference vì lời gọi rõ ràng, **không vì kỳ vọng nó thuần khiết hơn lambda**.

### 3.4. Method reference tới phương thức instance qua kiểu

```java
import java.util.List;
import java.util.function.Function;

Function<String, String> trim = String::trim;
Function<String, Integer> size = String::length;

String clean = trim.apply("  hello  "); // "hello"
int length = size.apply("Java");        // 4
```

Trong `String::trim`, đối tượng nhận lời gọi `trim()` chính là tham số của `Function.apply`. Vì vậy:

```java
Function<String, String> sameOperation = s -> s.trim();
```

có cùng ý nghĩa ở ví dụ cơ bản. Trường hợp nhiều tham số cũng có thể xảy ra:

```java
import java.util.function.BiPredicate;

BiPredicate<String, String> startsWith = String::startsWith;

boolean matched = startsWith.test("ORD-123", "ORD-"); // true
```

Tham số đầu là **đối tượng nhận lời gọi**, tham số tiếp theo là đối số của phương thức instance. Đây là chi tiết đáng chú ý khi đọc `Type::instanceMethod` với hai tham số hoặc nhiều hơn.

### 3.5. Constructor reference

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;
import java.util.function.IntFunction;

Supplier<List<String>> newList = ArrayList::new;

List<String> first = newList.get();
List<String> second = newList.get();

// first và second là hai đối tượng ArrayList mới.

IntFunction<String[]> arrayOfLength = String[]::new;
String[] names = arrayOfLength.apply(3);
// names.length == 3
```

Trong trường hợp tạo mảng, số nguyên đầu vào cung cấp độ dài. Constructor reference được kiểm tra theo chữ ký functional interface đích; không phải mọi constructor đều tự chọn được nếu thiếu kiểu đích hoặc có overload khó phân giải.

### 3.6. Khi method reference dài hoặc khó hiểu hơn lambda

Không có quy tắc bắt buộc phải thay:

```java
String text = "Hello";
java.util.function.Predicate<String> p =
        candidate -> candidate.equals(text);
```

bằng một dạng tham chiếu chỉ vì muốn có ký hiệu `::`. Nếu muốn biểu đạt `text.equals(candidate)`, có thể viết `text::equals`, nhưng **phải phân biệt hướng so sánh** và hành vi với `null`. Ví dụ `candidate.equals(text)` có thể ném nếu `candidate == null`, còn `text.equals(candidate)` có thể trả `false`. Hai biểu thức **không luôn tương đương** trong mọi miền đầu vào.

**Nguyên tắc:** chọn method reference khi nó chuyển tiếp **đúng** phép tính đang định diễn đạt; đừng thay thế máy móc những lambda có logic thích nghi, kiểm tra `null` hoặc thay đổi thứ tự đối số.

## 4. Khi nào nên tách phương thức có tên?

Một **phương thức có tên** làm việc quan trọng hơn rút ngắn callback: nó đặt tên cho một **khái niệm ổn định của miền dữ liệu**.

Hãy xem việc chuẩn hóa mã sản phẩm:

```java
import java.util.Locale;

final class SkuRules {
    private SkuRules() {}

    static String normalizeSku(String input) {
        String cleaned = input.trim();

        if (cleaned.isEmpty()) {
            return "UNKNOWN";
        }

        String normalized = cleaned.toUpperCase(Locale.ROOT);
        return normalized.startsWith("SKU-")
                ? normalized
                : "SKU-" + normalized;
    }
}
```

Nhờ một tên có ý nghĩa, pipeline diễn đạt rõ cấu trúc:

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> normalizedSkus = rawCodes.stream()
        .map(SkuRules::normalizeSku)
        .collect(Collectors.toList());
```

Người đọc thấy ngay “chuyển mỗi mã thành mã SKU chuẩn”. Nếu cần chi tiết về các trường hợp rỗng, chữ hoa và tiền tố, họ có thể mở `normalizeSku`. Phần pipeline và phần quy tắc **được tách ở hai mức trừu tượng**.

### 4.1. Dấu hiệu nên tách một phương thức

- Lambda có **nhiều nhánh**, nhiều kết quả trung gian hoặc phải xử lý lỗi.
- Một logic xuất hiện **lặp lại** ở nhiều pipeline.
- Có một tên nghiệp vụ rõ ràng, chẳng hạn `isEligibleForPromotion`, `calculateTaxCents`, `normalizeSku`.
- Muốn kiểm thử nhiều **trường hợp biên** độc lập với cấu trúc Stream.
- Cần tài liệu hợp đồng rõ về **đơn vị đo, giá trị thiếu hoặc ngoại lệ**.
- Phần thân lambda dài khiến người đọc khó nhìn thấy các bước `filter/map/reduce` tổng thể.

Tuy nhiên, nếu chỉ dùng một lần và cách tính rất rõ như `x -> x * 2`, chuyển thành `doubleValue` trong một lớp tiện ích lớn có thể tăng chi phí điều hướng mà không cải thiện hiểu biết.

### 4.2. Tên phải mô tả đúng hợp đồng

So sánh:

```java
static boolean check(Product product) {
    return product.stock() > 0;
}

static boolean isInStock(Product product) {
    return product.stock() > 0;
}
```

Hai thân hàm giống nhau nhưng `isInStock` phù hợp hơn trong `filter`:

```java
List<Product> available = products.stream()
        .filter(ProductRules::isInStock)
        .collect(Collectors.toList());
```

Ví dụ trên giả định `Product` có phương thức `stock()` như một lớp dữ liệu phù hợp. Nếu viết bằng `record Product(...)` thì cần Java 16 trở lên; nếu dùng Java 8, chỉ cần một lớp `Product` thông thường với getter.

**Tên mạnh nhất vẫn phải trung thực**: đừng dùng `validateAllFields` nếu phương thức chỉ kiểm tra số lượng; đừng dùng `load` cho hàm chỉ đọc giá trị đã nằm trong bộ nhớ.

### 4.3. Static hay instance method?

Nếu phép biến đổi **chỉ phụ thuộc vào tham số**, phương thức `static` có thể biểu đạt rõ sự độc lập và dễ truyền dưới dạng `Type::method`:

```java
static String normalizeId(String id) {
    return id.trim().toUpperCase(java.util.Locale.ROOT);
}
```

Nếu phép biến đổi cần một **dịch vụ hoặc cấu hình** đã được cung cấp qua constructor, instance method có thể phù hợp:

```java
final class Formatter {
    private final String prefix;

    Formatter(String prefix) {
        this.prefix = prefix;
    }

    String format(String code) {
        return prefix + code.trim();
    }
}

Formatter formatter = new Formatter("ORD-");
java.util.function.Function<String, String> formatCode =
        formatter::format;
```

Tham chiếu `formatter::format` gắn với **đối tượng có cấu hình**. Cần giữ cấu hình ổn định theo hợp đồng; một instance method đọc trạng thái có thể thay đổi vẫn có thể sinh kết quả khác khi gọi lại cùng đầu vào.

### 4.4. Đừng dùng phương thức có tên để che giấu tác dụng phụ

`Repository::save` có thể làm pipeline ngắn hơn một lambda ghi dữ liệu, nhưng không khiến phép ghi trở thành pure function. Tên có thể làm rõ **hành vi I/O**, nhưng vị trí của lời gọi và quyền kiểm soát lỗi/tài nguyên vẫn phải được thiết kế.

Khi mục tiêu là biến đổi dữ liệu, ưu tiên các phương thức có tên **không sửa đầu vào và không phụ thuộc môi trường ẩn**. Đặt các thao tác lưu, gửi, đọc từ mạng ở **ranh giới tác dụng phụ** thích hợp.

## 5. Một cây quyết định nhanh khi review code

Trước khi thay đổi cú pháp, hãy trả lời các câu hỏi theo thứ tự:

```text
Hành vi cần truyền vào một API hàm bậc cao
                   |
                   v
   Đã có phương thức làm đúng thao tác,
   chỉ cần chuyển tiếp đối số không?
        /                         \
      Có                         Không
       |                            |
       v                            v
 Method reference          Biểu thức đủ ngắn,
 có dễ hiểu không?         rõ ý định tại chỗ?
    /       \                   /       \
   Có      Không              Có        Không
   |         |                 |           |
   v         v                 v           v
 Dùng ::   Lambda rõ     Lambda ngắn    Phương thức có tên
           hơn ::                       hoặc hàm nhỏ tái dùng
```

Cây trên chỉ là **heuristic về khả năng đọc**, không phải quy tắc ngôn ngữ. Ví dụ, một lambda có hai nhánh nhưng đủ đơn giản vẫn có thể được giữ tại chỗ; một method reference như `TextRules::normalize` có thể tốt dù thân phương thức chứa nhiều bước.

### 5.1. So sánh qua ba câu hỏi

| Câu hỏi | Lambda | Method reference | Phương thức có tên |
|---|---|---|---|
| **Đoạn mã có rõ ý định?** | Rõ khi hành vi ngắn, tên tham số có ích | Rõ khi tên phương thức đã nói đủ | Rõ khi tên miền dữ liệu chính xác |
| **Người đọc có cần đi tìm định nghĩa?** | Thường không | Có thể, nếu phương thức lạ | Có thể, nhưng tên tốt giúp đọc ở mức khái quát |
| **Dễ tái sử dụng và kiểm thử độc lập?** | Dễ nếu gán vào biến có kiểu, nhưng thường tại chỗ | Dựa vào phương thức sẵn có | Rất tự nhiên cho quy tắc dùng ở nhiều nơi |

Một API dễ đọc thường **kết hợp cả ba** thay vì áp đặt chỉ một dạng:

```java
List<String> result = codes.stream()
        .filter(code -> !code.trim().isEmpty())
        .map(SkuRules::normalizeSku)
        .sorted(String::compareTo)
        .collect(java.util.stream.Collectors.toList());
```

Trong pipeline này:

- `filter` dùng lambda để diễn tả một điều kiện ngắn.
- `map` dùng phương thức có tên qua method reference để ẩn chi tiết quy tắc SKU.
- `sorted` dùng method reference tới phép so sánh đã có.

Không có nhu cầu biến mọi dòng thành cùng một loại cú pháp. Cần ưu tiên **sự rõ ràng ở từng bước**.

## 6. Refactor từ lambda sang method reference: các trường hợp an toàn

Nhiều IDE hỗ trợ chuyển đổi tự động giữa lambda và method reference. Nhưng **chỉ nên chấp nhận khi kiểu và ngữ nghĩa được giữ**.

### 6.1. Chuyển tiếp lời gọi trực tiếp

```java
import java.util.function.Function;
import java.util.function.Supplier;
import java.util.function.Consumer;

Function<String, Integer> lengthA = s -> s.length();
Function<String, Integer> lengthB = String::length;

Function<String, Integer> parseA = s -> Integer.parseInt(s);
Function<String, Integer> parseB = Integer::parseInt;

Consumer<String> logA = s -> System.out.println(s);
Consumer<String> logB = System.out::println;

Supplier<java.util.ArrayList<String>> newA =
        () -> new java.util.ArrayList<String>();
Supplier<java.util.ArrayList<String>> newB =
        java.util.ArrayList::new;
```

Trong những tình huống này, method reference thể hiện **đúng một lời gọi hoặc constructor** với danh sách đối số tương ứng, không cần xử lý bổ sung.

### 6.2. Không bỏ qua điều kiện hoặc tham số cố định

```java
import java.util.function.Function;
import java.util.function.Predicate;

Function<String, String> safeTrim = s ->
        s == null ? "" : s.trim();

Predicate<String> startsWithOrder = s ->
        s != null && s.startsWith("ORD-");
```

Không được thay `safeTrim` thành `String::trim`, vì cách mới sẽ ném `NullPointerException` khi nhận `null`. Cũng không thể thay `startsWithOrder` bằng `String::startsWith` như một `Predicate<String>` đơn giản: phương thức `startsWith` còn cần đối số tiền tố, và lambda có thêm kiểm tra `null`.

Nếu logic ấy có ý nghĩa và được tái sử dụng, hãy đưa vào phương thức có tên:

```java
static boolean isOrderCode(String value) {
    return value != null && value.startsWith("ORD-");
}
```

Lúc đó `CodeRules::isOrderCode` có thể là method reference rõ ràng, nhưng nó tham chiếu tới **hàm đã được định nghĩa đầy đủ**, không chỉ đổi ký hiệu cho lời gọi `startsWith`.

### 6.3. Không “rút gọn” để làm đổi thứ tự tham số

```java
import java.util.function.BiFunction;

BiFunction<String, String, Boolean> leftStartsWithRight =
        (left, right) -> left.startsWith(right);

BiFunction<String, String, Boolean> viaReference =
        String::startsWith;
```

Hai cách trên phù hợp cùng quy ước: **tham số đầu là receiver**, tham số thứ hai là tiền tố. Nhưng nếu lambda gốc là `(left,right) -> right.startsWith(left)`, thay bằng `String::startsWith` sẽ đổi hành vi.

Thận trọng hơn nữa với phép trừ, chia, hàm so sánh và những phép mà **đổi thứ tự tham số làm đổi kết quả**.

## 7. Cạm bẫy ngữ nghĩa: receiver được đánh giá vào thời điểm nào?

Đây là khác biệt quan trọng giữa **method reference gắn với đối tượng** và một lambda chứa lời gọi tương ứng.

### 7.1. Receiver của bound method reference được đánh giá ngay

```java
import java.util.function.Supplier;

String maybeNull = null;

// Ném NullPointerException ngay khi ĐÁNH GIÁ method reference:
// Supplier<String> early = maybeNull::trim;

// Tạo lambda thành công; chỉ ném khi gọi get():
Supplier<String> later = () -> maybeNull.trim();
```

Trong `maybeNull::trim`, Java phải đánh giá đối tượng nhận lời gọi **khi tạo reference**; nếu nó là `null` thì phát sinh lỗi ngay. Ngược lại, `() -> maybeNull.trim()` lưu hành vi và chỉ gọi `trim` khi `get()` được thực hiện.

Đây không chỉ là chi tiết cú pháp: **thời điểm lỗi xuất hiện** có thể ảnh hưởng điểm bắt ngoại lệ, tài nguyên đã được cấp phát và thứ tự tác dụng phụ.

### 7.2. Lambda có thể đánh giá lại biểu thức nhận mỗi lần gọi

```java
import java.util.function.Consumer;

class OutputHolder {
    java.io.PrintStream output = System.out;

    Consumer<String> bound() {
        return output::println;
    }

    Consumer<String> dynamic() {
        return text -> output.println(text);
    }
}
```

`bound()` tạo reference tới đối tượng `output` tại thời điểm nó được đánh giá. `dynamic()` tạo lambda đọc trường `output` mỗi khi được gọi. Nếu một nơi khác thay đổi trường `output` giữa hai lần gọi, chúng **có thể in ra hai đích khác nhau**.

Với thiết kế thuần khiết, việc đọc trường biến thiên như vậy cũng là phụ thuộc ẩn cần xem xét. Đừng giả định IDE chuyển đổi `() -> object.method()` thành `object::method` luôn bảo toàn hành vi nếu `object` có thể thay đổi, bằng `null` hoặc được tính từ một biểu thức có tác dụng phụ.

### 7.3. Method reference không tự ngăn tác dụng phụ

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> output = new ArrayList<>();

Consumer<String> append = output::add;
append.accept("A");

// output đã bị thay đổi: ["A"].
```

`List.add` trả `boolean` nhưng có thể được thích nghi cho `Consumer<String>` trả `void`, nên kết quả boolean bị bỏ qua. Dù method reference ngắn gọn, thao tác vẫn **sửa danh sách hiện có**.

## 8. Target typing, overload và generic inference

Trong Java, lambda và method reference là những biểu thức phụ thuộc vào **functional interface đích**. Đổi cách viết có thể tác động đến cách trình biên dịch lựa chọn overload, suy luận generic hoặc phát hiện nhập nhằng.

### 8.1. Không có target type, không thể tự suy ra kiểu hàm

```java
import java.util.function.Function;

// Sai: lambda không có target type.
// var length = s -> s.length();

// Sai: method reference cũng không tự có target type.
// var trim = String::trim;

Function<String, Integer> length = String::length;
Function<String, String> trim = String::trim;
```

Việc dùng `var` khi khai báo biến cục bộ không tự cung cấp functional interface đích. Có thể dùng biến có kiểu, ép kiểu phù hợp hoặc để ngữ cảnh tham số phương thức cung cấp target type.

### 8.2. Overload dễ gây nhập nhằng

```java
import java.util.concurrent.Callable;
import java.util.function.Supplier;

class Registration {
    static void register(Callable<String> task) {}
    static void register(Supplier<String> task) {}

    static void demo() {
        // Nhập nhằng vì cả hai overload đều phù hợp:
        // register(() -> "ready");

        register((Supplier<String>) () -> "ready");
    }
}
```

Method reference cũng có thể gặp nhập nhằng tương tự. Khi một API chấp nhận nhiều functional interface có chữ ký tương tự, **lựa chọn tên overload và kiểu tham số** quan trọng hơn việc chọn `->` hay `::`.

### 8.3. Đừng xem hai cú pháp luôn có cùng quy trình suy luận kiểu

Trong những biểu thức đơn giản:

```java
java.util.function.Function<String, Integer> a =
        text -> text.length();
java.util.function.Function<String, Integer> b =
        String::length;
```

hai cách đều rõ ràng. Nhưng với **phương thức generic, overload, kiểu wildcard hoặc lời gọi có nhiều giai đoạn suy luận**, Java có quy tắc riêng cho lambda, method reference chính xác (*exact*) và không chính xác (*inexact*). Một phép đổi cú pháp có thể làm thay đổi lỗi biên dịch hoặc kết quả chọn overload trong trường hợp phức tạp.

Nguyên tắc thực hành: khi refactor một biểu thức có generic phức tạp, hãy **biên dịch với chính phiên bản Java của dự án**, giữ kiểm thử hành vi và đừng dựa trên giả định “hai dạng trông tương tự thì compiler xử lý giống hệt nhau”.

## 9. Phương thức có tên và khả năng kiểm thử

Một lợi ích mạnh của phương thức có tên là **có thể kiểm thử quy tắc độc lập** với Stream hoặc callback nào đó đang sử dụng nó.

Giả sử:

```java
import java.util.Locale;

final class CustomerRules {
    private CustomerRules() {}

    static String normalizeCustomerName(String name) {
        String trimmed = name.trim();
        if (trimmed.isEmpty()) {
            return "(unnamed)";
        }
        return trimmed.toLowerCase(Locale.ROOT);
    }
}
```

Kiểm thử trực tiếp:

```java
class CustomerRulesTest {
    static void verify() {
        String result =
                CustomerRules.normalizeCustomerName("  LAN  ");

        if (!"lan".equals(result)) {
            throw new AssertionError("Chuẩn hóa tên sai");
        }

        String empty = CustomerRules.normalizeCustomerName("   ");
        if (!"(unnamed)".equals(empty)) {
            throw new AssertionError("Xử lý tên rỗng sai");
        }
    }
}
```

Sau đó dùng trong pipeline:

```java
List<String> normalized = names.stream()
        .map(CustomerRules::normalizeCustomerName)
        .collect(java.util.stream.Collectors.toList());
```

Các kiểm thử của `normalizeCustomerName` không cần tạo Stream hay repository. Điều này phù hợp với ý tưởng **functional core**: phần tính toán thuần khiết được kiểm thử bằng đầu vào/đầu ra, còn I/O được quản lý bên ngoài.

### 9.1. Không phải tách phương thức là sẽ tự nhiên thuần khiết

```java
static String labelWithNow(String value) {
    return value + ":" + System.currentTimeMillis();
}
```

Phương thức có tên nhưng phụ thuộc đồng hồ hệ thống. Hai lần gọi cùng đầu vào có thể cho kết quả khác. Một phiên bản dễ kiểm thử hơn nhận thời điểm làm tham số:

```java
static String labelAt(String value, long timestampMillis) {
    return value + ":" + timestampMillis;
}
```

Nếu nhiều nơi cần cố định thời điểm, lambda có thể **thích nghi** phương thức hai tham số thành hàm một tham số:

```java
long timestamp = 1_700_000_000_000L;
java.util.function.Function<String, String> label =
        value -> labelAt(value, timestamp);
```

Ở đây lambda là lựa chọn rõ ràng: nó đưa **cấu hình ổn định** vào closure và để dữ liệu biến đổi đi qua tham số còn lại. Không cần ép `labelAt` thành method reference khi chữ ký không phù hợp trực tiếp.

## 10. Chọn cú pháp cho Stream pipeline có ngữ nghĩa rõ

Một pipeline tốt nên cho người đọc thấy **cấu trúc tổng thể**: chọn dữ liệu, biến đổi, sắp xếp, tổng hợp. Các chi tiết nghiệp vụ nên có tên khi chúng che khuất cấu trúc ấy.

### 10.1. Ví dụ: báo cáo mã hàng hợp lệ

Định nghĩa một đối tượng dữ liệu đơn giản, tương thích với Java 8:

```java
final class Item {
    private final String code;
    private final int quantity;

    Item(String code, int quantity) {
        this.code = code;
        this.quantity = quantity;
    }

    String getCode() {
        return code;
    }

    int getQuantity() {
        return quantity;
    }
}
```

Và quy tắc nghiệp vụ:

```java
final class ItemRules {
    private ItemRules() {}

    static boolean hasPositiveQuantity(Item item) {
        return item.getQuantity() > 0;
    }

    static String toNormalizedCode(Item item) {
        return item.getCode().trim()
                .toUpperCase(java.util.Locale.ROOT);
    }
}
```

Pipeline:

```java
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;

List<String> codes = items.stream()
        .filter(ItemRules::hasPositiveQuantity)
        .map(ItemRules::toNormalizedCode)
        .filter(code -> !code.isEmpty())
        .sorted(Comparator.naturalOrder())
        .collect(Collectors.toList());
```

Người đọc có thể nắm mục đích mà không bị ngắt bởi một khối nhiều câu lệnh: chọn hàng có số lượng dương, tạo mã chuẩn, bỏ mã rỗng, sắp xếp và gom kết quả.

Ở đây:

- Hai quy tắc miền dữ liệu dùng **phương thức có tên qua reference**.
- Kiểm tra chuỗi không rỗng dùng **lambda** vì đơn giản và đọc ngay được.
- `Comparator.naturalOrder()` mô tả thứ tự sắp xếp; có thể dùng `String::compareTo` trong ngữ cảnh comparator phù hợp nhưng cách viết hiện tại nói rõ ý định sắp xếp tự nhiên.

### 10.2. Tránh pipeline “làm mọi thứ”

Một pipeline có nhiều `map` kèm ghi tệp, gọi mạng, sửa danh sách ngoài hoặc gửi email sẽ khó suy luận hơn. Các thao tác trung gian của Stream thường **lazy**: lambda được đánh giá khi có thao tác kết thúc thích hợp, không phải nhất thiết lúc xây pipeline. Khi dùng parallel stream, thứ tự tác dụng phụ còn có thể thay đổi.

```java
// Không phù hợp nếu mục tiêu là phép biến đổi thuần khiết:
List<String> output = input.stream()
        .map(code -> {
            auditLog.add(code); // Sửa trạng thái ngoài.
            return code.trim();
        })
        .collect(java.util.stream.Collectors.toList());
```

Nếu cần ghi log theo yêu cầu vận hành, hãy thiết kế ranh giới đó rõ: việc chọn `auditLog::add` thay cho lambda không xóa tác dụng phụ. Để tối ưu và kiểm thử pipeline dữ liệu, ưu tiên `map`, `filter` dùng các hàm **không sửa trạng thái ngoài**.

### 10.3. Không dùng `peek` như một hợp đồng xử lý bắt buộc

`Stream.peek` thường được dùng để quan sát phần tử khi gỡ lỗi, nhưng không nên coi nó là nơi thực hiện một tác dụng phụ bắt buộc như ghi giao dịch hoặc cập nhật trạng thái. Thứ tự/việc thực thi thao tác trên Stream phụ thuộc pipeline, thao tác kết thúc và các tối ưu hóa hợp lệ của runtime.

Nếu cần một tác dụng phụ **được bảo đảm theo nghiệp vụ**, hãy thực hiện trong bước I/O chuyên trách có hợp đồng về lỗi, thời điểm và số lần thực thi.

## 11. Method reference không thay thế xử lý lỗi và tác dụng phụ

Một phương thức có thể ném ngoại lệ dù ta biểu diễn nó bằng lambda hay reference:

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> raw = java.util.Arrays.asList("1", "oops", "3");

// Cả hai cách đều có thể ném NumberFormatException:
// raw.stream().map(s -> Integer.parseInt(s)).collect(Collectors.toList());
// raw.stream().map(Integer::parseInt).collect(Collectors.toList());
```

Trong Functional Programming, một lựa chọn thiết kế là **biểu diễn thất bại dự kiến bằng giá trị** như `Result<T,E>` hoặc `Optional<T>` khi ý nghĩa phù hợp. Muốn áp dụng trong Java cần chọn API parse an toàn, xử lý lỗi tại ranh giới hoặc định nghĩa kiểu kết quả tường minh.

### 11.1. Checked exception vẫn phải tuân theo interface đích

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

// Không hợp lệ trực tiếp với Function<Path, String>
// nếu phương thức có checked IOException:
// Function<Path, String> reader = Files::readString;
```

`Function.apply` không khai báo `throws IOException`; việc đổi từ lambda sang `Files::readString` **không giải quyết** vấn đề checked exception. Cần bắt và chuyển lỗi theo chính sách, hoặc dùng một functional interface cho phép khai báo `throws`. `Files.readString` yêu cầu Java 11 trở lên.

### 11.2. Dạng `Consumer` có thể che giá trị trả về

`List.add` trả `boolean` nhưng có thể phù hợp `Consumer<String>` vì `Consumer.accept` trả `void`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> buffer = new ArrayList<>();
Consumer<String> append = buffer::add;

append.accept("new");
// buffer đã thay đổi; boolean của add bị bỏ qua.
```

Đừng suy luận “method reference tương đương với một phép tính thuần”. Hãy luôn kiểm tra **hành vi phương thức đích** và loại functional interface mà kết quả được dùng.

## 12. Cấu trúc thư viện và mức trừu tượng

Đặt tên một phương thức còn liên quan đến **vị trí** của phương thức ấy trong codebase.

### 12.1. Quy tắc nghiệp vụ nên ở nơi có ngữ cảnh

```java
final class EligibilityRules {
    private EligibilityRules() {}

    static boolean canReceiveCoupon(Customer customer) {
        return customer.isActive()
                && customer.getCompletedOrders() >= 3;
    }
}
```

Method reference `EligibilityRules::canReceiveCoupon` có thể truyền tới `filter` mà vẫn giữ thông tin nghiệp vụ. Trong khi đó, một lớp tiện ích `Utils` chứa hàng trăm phương thức không liên quan có thể khiến người đọc khó tìm, khó bảo trì.

### 12.2. Không tạo abstraction chỉ để ẩn một toán tử

```java
java.util.function.IntUnaryOperator twice = n -> n * 2;
```

Đối với phép biến đổi đơn giản tại chỗ, tạo lớp `NumberUtilities` và phương thức `multiplyByTwo` không tự động làm mã tốt hơn. Nếu phép tính này trở thành một quy tắc dùng nhiều nơi hoặc gắn với ý nghĩa như `convertCentsToMills`, đặt tên lại có thể mang giá trị.

### 12.3. Nên nhất quán trong nhóm API

Một thư viện nên có quy ước tương đối ổn định:

- Tên predicate gợi ý boolean, như `isEligible` hoặc `hasPermission`.
- Tên chuyển đổi gợi ý đầu ra, như `toInvoiceLine`, `normalizeSku`.
- Tên có I/O nêu ý định, như `fetchCustomer`, `saveOrder`.
- Không làm biến đổi tại chỗ nếu hợp đồng hàm hứa hẹn trả dữ liệu bất biến.
- Những phương thức dùng qua method reference có chữ ký **tương thích và dễ đọc** với target interface.

Nếu một phép tính có thể được truyền qua `map`, `flatMap` và các callback khác, cần giữ nguyên tắc **một trách nhiệm có ý nghĩa cho một hàm**, đồng thời không chia nhỏ quá mức khiến người đọc phải đi qua hàng loạt định nghĩa vụn vặt.

## 13. So sánh lambda, reference và phương thức có tên trên các tình huống

| Tình huống | Cách thường rõ nhất | Lý do |
|---|---|---|
| `s -> s.trim()` trong `map` | `String::trim` hoặc lambda | Chuyển tiếp đơn giản; cả hai dễ đọc |
| `n -> n > threshold` | Lambda | Có tham số cấu hình được capture |
| Kiểm tra quy tắc ưu đãi gồm nhiều điều kiện | Phương thức có tên | Cần một tên nghiệp vụ và kiểm thử riêng |
| `s -> Integer.parseInt(s)` | `Integer::parseInt` | Chuyển tiếp phương thức static |
| `s -> printer.print(s)` với printer cố định, không null | `printer::print` | Bound reference nêu rõ đối tượng nhận |
| `s -> s == null ? "" : s.trim()` | Lambda hoặc phương thức có tên | Không bỏ điều kiện `null` |
| Tạo mảng bằng độ dài | `String[]::new` | Constructor reference rõ vai trò |
| Ghép `trim` rồi chuẩn hóa chữ hoa | Lambda hoặc phương thức có tên | Cần biểu diễn nhiều thao tác |
| Logic cập nhật nhiều trạng thái / I/O | Phương thức điều phối hoặc lớp chuyên trách | Cần kiểm soát tác dụng phụ và lỗi |
| Receiver biến động tại thời điểm gọi | Lambda có chủ đích | Bound method reference có thể giữ receiver cũ |

Bảng là **điểm bắt đầu cho code review**, không phải luật bất di bất dịch. Ví dụ `String::trim` rất dễ hiểu với người quen Java, nhưng trong một tài liệu dành cho người mới, `s -> s.trim()` có thể diễn đạt trực quan hơn quan hệ giữa tham số và lời gọi.

## 14. Quy trình refactor theo khả năng đọc

Hãy bắt đầu từ một pipeline có lambda dài:

```java
List<String> result = codes.stream()
        .map(code -> {
            String cleaned = code.trim();
            if (cleaned.isEmpty()) return "UNKNOWN";
            String upper = cleaned.toUpperCase(
                    java.util.Locale.ROOT);
            return upper.startsWith("SKU-")
                    ? upper
                    : "SKU-" + upper;
        })
        .filter(code -> !code.equals("UNKNOWN"))
        .sorted((left, right) -> left.compareTo(right))
        .collect(java.util.stream.Collectors.toList());
```

**Bước 1 — Nhận diện quy tắc nghiệp vụ.** Phần chuẩn hóa SKU là một phép biến đổi có tên, có nhiều trường hợp biên và đáng được kiểm thử riêng.

**Bước 2 — Tách phương thức đúng ý nghĩa.** Sử dụng `SkuRules.normalizeSku` đã định nghĩa. Đối chiếu đầu ra trước/sau cho mã rỗng, chữ thường, mã đã có tiền tố và dữ liệu có khoảng trắng.

**Bước 3 — Chọn reference cho chuyển tiếp trực tiếp.** `SkuRules::normalizeSku` thay lambda nhiều câu lệnh. Bộ so sánh `(left, right) -> left.compareTo(right)` có thể được diễn đạt `String::compareTo` hoặc `Comparator.naturalOrder()` theo khả năng đọc.

**Bước 4 — Giữ lambda khi điều kiện đủ đơn giản.** `code -> !code.equals("UNKNOWN")` vẫn trực quan; nếu “mã UNKNOWN phải bị loại” là một quy tắc nghiệp vụ riêng, có thể đặt tên cho predicate.

Kết quả:

```java
List<String> result = codes.stream()
        .map(SkuRules::normalizeSku)
        .filter(code -> !code.equals("UNKNOWN"))
        .sorted(java.util.Comparator.naturalOrder())
        .collect(java.util.stream.Collectors.toList());
```

**Bước 5 — Kiểm tra ngữ nghĩa và khả năng đọc.** Đọc lại pipeline từ trái sang phải; kiểm tra các ca dữ liệu mẫu, ngoại lệ, thứ tự, tác dụng phụ và kiểu kết quả. Đừng chỉ đánh giá bằng số dòng mã ít đi.

### 14.1. Tài liệu và kiểm thử nên phù hợp với tên mới

Nếu đã tách `normalizeSku`, có thể thêm:

```java
static void testSkuNormalization() {
    if (!"UNKNOWN".equals(SkuRules.normalizeSku("   "))) {
        throw new AssertionError("Mã rỗng");
    }
    if (!"SKU-ABC".equals(SkuRules.normalizeSku(" abc "))) {
        throw new AssertionError("Mã thường");
    }
    if (!"SKU-ABC".equals(SkuRules.normalizeSku("sku-abc"))) {
        throw new AssertionError("Đã có tiền tố");
    }
}
```

Tách phương thức giúp **kiểm thử quy tắc**, không phải chỉ kiểm thử một pipeline cụ thể. Nếu API công khai, tài liệu cũng nên giải thích chính sách đối với `null`, chuỗi trống, định dạng tiền tố và trường hợp không hợp lệ.

## 15. Checklist trước khi chốt cú pháp

Trước khi chọn giữa lambda, method reference hoặc phương thức có tên, hãy hỏi:

1. **Ý định:** Người đọc có hiểu bước này làm gì mà không cần mở quá nhiều định nghĩa không?
2. **Độ dài:** Logic có đủ ngắn để đọc tại chỗ không, hay đang che mất cấu trúc của pipeline?
3. **Trùng lặp:** Có quy tắc được lặp ở nhiều nơi hoặc cần kiểm thử độc lập không?
4. **Chữ ký:** Functional interface đích có khớp với kiểu tham số và kết quả không?
5. **Tham số:** Có phép thêm, đảo, điều chỉnh tham số khiến method reference không còn tương đương với lambda không?
6. **Thời điểm:** Receiver của bound method reference có thể là `null`, bị thay đổi hoặc cần đánh giá vào thời điểm gọi không?
7. **Ngoại lệ:** Phương thức được gọi có ném checked/unchecked exception hoặc có chính sách lỗi khác không?
8. **Tác dụng phụ:** Logic có sửa dữ liệu ngoài, dùng tài nguyên hoặc dựa vào đồng hồ và môi trường không?
9. **Phiên bản Java:** Cú pháp hoặc API có yêu cầu Java mới hơn môi trường triển khai không?
10. **Kiểm chứng:** Đã biên dịch và kiểm thử các đường đi quan trọng sau khi refactor chưa?

Một quy tắc thực hành dễ nhớ: **lambda để diễn đạt điều chỉnh ngắn; method reference để chuyển tiếp rõ ràng; phương thức có tên để nêu một quy tắc có ý nghĩa**. Sau đó kiểm tra xem lựa chọn này có thực sự giúp người dùng API hiểu và sử dụng đúng hay không.

## 16. Bài tập tự kiểm tra

**Câu 1.** Với `names.stream().map(s -> s.trim())`, hãy viết biến thể dùng method reference. Trường hợp nào bạn có thể vẫn giữ lambda?

**Câu 2.** Một lambda có 15 dòng gồm nhiều nhánh kiểm tra mã đơn hàng và được dùng tại ba nơi. Nên giữ lambda hay tách phương thức có tên? Đặt một tên gợi ý.

**Câu 3.** Phân biệt `String::trim` với `printer::println` về đối tượng nhận lời gọi.

**Câu 4.** Viết method reference cho `text -> Integer.parseInt(text)` và cho `() -> new ArrayList<String>()` khi target type phù hợp.

**Câu 5.** Vì sao không được thay `s -> s == null ? "" : s.trim()` bằng `String::trim` nếu đầu vào có thể bằng `null`?

**Câu 6.** Trong Java, `Supplier<String> f = maybeNull::trim` và `Supplier<String> g = () -> maybeNull.trim()` có luôn phát sinh ngoại lệ cùng thời điểm khi `maybeNull == null` không?

**Câu 7.** `Consumer<String> add = list::add` có làm phép xử lý trở thành pure function không? Vì sao?

**Câu 8.** `var f = String::length;` có hợp lệ không? Viết lại bằng một target type cụ thể.

**Câu 9.** Một lời gọi `Files::readString` không thể gán trực tiếp cho `Function<Path,String>`. Đó là vấn đề cú pháp method reference hay hợp đồng checked exception?

**Câu 10.** Một hàm `normalizeSku` đọc đồng hồ hệ thống để gắn timestamp vào kết quả. Chỉ cần chuyển thành `SkuRules::normalizeSku` là đủ để giữ tính thuần khiết không?

**Câu 11.** Cho biểu thức `(left, right) -> right.startsWith(left)`. Có được đổi thành `String::startsWith` với `BiPredicate<String,String>` không? Giải thích.

**Câu 12.** Một Stream dùng `map` với lambda ghi vào một `ArrayList` dùng chung. Nếu đổi sang `auditLog::add` thì vấn đề tác dụng phụ hoặc an toàn song song có biến mất không?

**Câu 13.** Vì sao một pipeline dùng kết hợp lambda, method reference và phương thức có tên vẫn có thể dễ đọc hơn một pipeline chỉ dùng một cú pháp duy nhất?

<details>
<summary>Đáp án gợi ý</summary>

1. `names.stream().map(String::trim)`. Có thể giữ lambda khi đối tượng học là người mới hoặc khi tên biến giúp giải thích một phép thích nghi không còn là chuyển tiếp đơn thuần.
2. Nên tách, ví dụ `OrderRules::isValidOrderCode` hoặc `OrderRules::normalizeOrderCode` tùy kết quả thực tế là boolean hay chuỗi. Phương thức mới dễ kiểm thử và tái dùng.
3. `String::trim` là reference tới phương thức instance qua **kiểu**: chuỗi nhận lời gọi được cung cấp làm tham số. `printer::println` gắn với **đối tượng printer đã được đánh giá** khi tạo reference.
4. `Integer::parseInt` và `ArrayList::new`, chẳng hạn `Function<String,Integer>` và `Supplier<ArrayList<String>>`.
5. Lambda gốc xử lý `null` thành chuỗi rỗng; `String::trim` trực tiếp có thể ném `NullPointerException` với giá trị `null`.
6. Không. Bound method reference kiểm tra receiver khi biểu thức reference được đánh giá; lambda gọi `trim` khi `get()` chạy.
7. Không. `List.add` sửa danh sách; ký hiệu `::` không loại bỏ tác dụng phụ.
8. Không, method reference cần functional interface đích. Ví dụ `Function<String,Integer> f = String::length;`.
9. Đây là ràng buộc **checked exception**: `Function.apply` không khai báo `IOException`. Cần bắt/chuyển lỗi hoặc định nghĩa functional interface có `throws`.
10. Không. Đặt tên không xóa phụ thuộc thời gian. Phải truyền timestamp như tham số hoặc cô lập việc đọc thời gian ở ranh giới I/O.
11. Không nếu muốn giữ nguyên hành vi: `String::startsWith` diễn giải đối số đầu như receiver, tức `left.startsWith(right)`. Lambda gốc thực hiện `right.startsWith(left)`.
12. Không. Cả hai vẫn sửa danh sách bên ngoài; với parallel stream còn có vấn đề tranh chấp và thứ tự không ổn định.
13. Vì mỗi bước có độ phức tạp khác nhau: phép biến đổi ngắn phù hợp lambda, lời gọi sẵn có phù hợp reference, còn quy tắc miền dữ liệu có ý nghĩa phù hợp phương thức có tên. Sự nhất quán quan trọng là **mức độ rõ ràng**, không phải hình dạng dấu câu.

</details>

## Ghi nhớ

- **Lambda:** tốt cho biểu thức ngắn hoặc thích nghi tham số rõ ràng ngay tại nơi dùng.
- **Method reference:** tốt khi chỉ chuyển tiếp một phương thức/constructor đã có, đúng kiểu và không làm đổi ngữ nghĩa.
- **Phương thức có tên:** tốt khi cần đặt tên cho quy tắc nghiệp vụ, giảm lambda dài, tái sử dụng và kiểm thử độc lập.
- **Cú pháp ngắn không đồng nghĩa pure function:** phương thức được gọi vẫn có thể ném ngoại lệ, ghi I/O, sửa dữ liệu hoặc phụ thuộc môi trường.
- **Refactor phải kiểm tra tính tương đương:** receiver `null`, thời điểm đánh giá, capture, thứ tự đối số, overload, target type và checked exceptions.
- **Khả năng đọc là mục tiêu:** dùng kết hợp cả ba cách thể hiện khi điều đó giúp pipeline bộc lộ cấu trúc và ý định rõ ràng hơn.
