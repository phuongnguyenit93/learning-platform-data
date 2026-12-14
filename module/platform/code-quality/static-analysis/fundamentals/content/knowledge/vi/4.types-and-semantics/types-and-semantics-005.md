# Phép chuyển kiểu, boxing, unboxing và tác động đến kết quả

> **Bối cảnh học tập:** Bài thuộc chương **Kiểu và ngữ nghĩa** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Để hiểu cách một công cụ phân tích tĩnh đọc mã nguồn và bytecode Java, suy luận luồng dữ liệu, phát hiện lỗi và đánh giá cảnh báo, trước tiên cần hiểu **quy tắc chuyển kiểu** của ngôn ngữ. Chỉ một phép ép kiểu hay unboxing ngầm định cũng có thể thay đổi giá trị, kết quả so sánh, phương thức được gọi hoặc ngoại lệ có thể phát sinh.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt chuyển kiểu nguyên thủy (*primitive conversion*), chuyển kiểu tham chiếu (*reference conversion*), **boxing** và **unboxing** trong Java.
2. Dự đoán kết quả của **widening**, **narrowing**, thăng cấp số học (*numeric promotion*) và phép tính trước/sau khi ép kiểu.
3. Nhận diện các trường hợp **mất độ chính xác**, **tràn số**, **cắt phần thập phân**, `NullPointerException` và `ClassCastException` do chuyển kiểu.
4. Giải thích tại sao `==` với wrapper khác với `equals`, và vì sao tự động boxing không bảo đảm hai tham chiếu trỏ cùng đối tượng.
5. Đọc, xác minh và xử lý cảnh báo phân tích tĩnh liên quan đến chuyển kiểu, giá trị `null` và phép toán trong dự án Java.

## 1. Kiểu dữ liệu quyết định ý nghĩa của biểu thức

Một biểu thức không chỉ có **giá trị** mà còn có **kiểu**; kiểu quyết định phép toán nào được phép, phép chuyển đổi nào xảy ra và kết quả cuối cùng được biểu diễn thế nào. Java là ngôn ngữ kiểu tĩnh: phần lớn ràng buộc kiểu được trình biên dịch kiểm tra, nhưng một số phép chuyển đổi vẫn có rủi ro xuất hiện lúc chạy.

Java có hai nhóm quan trọng:

| Nhóm | Ví dụ | Đặc trưng |
| --- | --- | --- |
| **Primitive** | `byte`, `short`, `int`, `long`, `float`, `double`, `char`, `boolean` | Lưu giá trị theo kiểu nguyên thủy; không có trạng thái `null` |
| **Reference** | `String`, `Integer`, `Long`, `Double`, `Boolean`, mảng, interface, class, record | Biểu thức có thể là tham chiếu tới đối tượng hoặc `null`; có danh tính đối tượng |

Wrapper `Integer` là một **đối tượng chứa giá trị `int`**, không phải một cách viết khác của `int`. Hai kiểu có thể chuyển đổi qua boxing/unboxing nhưng không có cùng ngữ nghĩa về `null`, danh tính đối tượng hay phép so sánh.

Trong bài này, phân biệt:

- **Chuyển kiểu ngầm định:** trình biên dịch áp dụng khi quy tắc ngôn ngữ cho phép, như `int` sang `long` hoặc `int` sang `Integer`.
- **Ép kiểu tường minh (cast):** người viết yêu cầu bằng cú pháp `(TargetType) expression`. Cast không có nghĩa phép chuyển đổi an toàn hay giữ nguyên giá trị.
- **Phép chuyển kiểu tại runtime:** một số rủi ro chỉ lộ ra khi biểu thức thực thi: unboxing `null` hoặc ép tham chiếu sai loại đối tượng.
- **Tính giá trị rồi gán:** kiểu của biến nhận kết quả **không tự thay đổi** kiểu và các phép toán đã được thực hiện bên trong biểu thức.

## 2. Bản đồ các phép chuyển đổi

| Loại | Ví dụ | Kiểm tra quan trọng |
| --- | --- | --- |
| **Widening primitive** | `int n = 7; long x = n;` | Thường chuyển ngầm định; với số thực có thể mất độ chính xác |
| **Narrowing primitive** | `int n = 130; byte b = (byte) n;` | Thường cần cast; có thể làm đổi giá trị |
| **Boxing** | `Integer boxed = 7;` | Tạo hoặc lấy một đối tượng wrapper chứa giá trị primitive |
| **Unboxing** | `Integer boxed = 7; int n = boxed;` | Lấy giá trị primitive; nếu wrapper `null` sẽ ném `NullPointerException` |
| **Widening reference** | `Integer x = 7; Number n = x;` | Chuyển cách nhìn kiểu tham chiếu; không đổi đối tượng |
| **Narrowing reference** | `Number n = Integer.valueOf(7); Integer x = (Integer) n;` | Kiểm tra kiểu thực của đối tượng lúc chạy; có thể ném `ClassCastException` |
| **Widening + boxing/unboxing qua lời gọi** | `Integer x = 7; long y = x;` | Unbox thành `int`, rồi widening thành `long`; vẫn có nguy cơ `null` |

Không phải mọi tổ hợp chuyển đổi đều hợp lệ. Ví dụ, `int` sang `Long` **không phải** thao tác boxing trực tiếp: boxing của `int` cho `Integer`. Muốn wrapper `Long`, trước hết chuyển giá trị thành `long`, rồi boxing:

```java
int count = 7;
Long boxedLong = (long) count; // int -> long -> Long
// Long wrong = count;        // Lỗi biên dịch: không boxing int trực tiếp thành Long
```

Để dự đoán một biểu thức, nên hỏi **chuyển đổi nào thực sự được trình biên dịch chèn vào, theo thứ tự nào**.

## 3. Widening primitive: kiểu rộng hơn chưa chắc giữ nguyên chính xác

**Widening numeric conversion** chuyển từ một kiểu số sang kiểu được ngôn ngữ xem là rộng hơn. Một số chuỗi điển hình:

```text
byte  -> short -> int -> long -> float -> double
char  -> int   -> long -> float -> double
```

Sơ đồ là cách nhớ các đường thường dùng, không thể hiện toàn bộ quan hệ. Chẳng hạn `short` cũng có thể widening trực tiếp sang `float` hay `double`; `char` không widening sang `short` vì miền giá trị của chúng khác nhau. `boolean` không chuyển đổi số học.

### Khi nào giữ được giá trị?

- `byte` → `short`/`int`/`long`; `short` → `int`/`long`; `int` → `long`: giữ nguyên **giá trị số nguyên**.
- `char` → `int`/`long`: giữ nguyên mã đơn vị UTF-16 không dấu từ 0 đến 65535. `char` biểu diễn một **code unit**, không phải mọi ký tự Unicode đầy đủ.
- Một số đường sang `float`/`double` có thể làm tròn vì số chữ số có nghĩa hữu hạn; **widening không đồng nghĩa với chuyển đổi chính xác tuyệt đối**.

Ví dụ:

```java
int original = 16_777_217;
float rounded = original;
int recovered = (int) rounded;

System.out.println(rounded);  // 1.6777216E7 (16_777_216)
System.out.println(recovered); // 16777216
System.out.println(recovered == original); // false
```

`float` có khoảng 24 bit độ chính xác phần trị, nên không thể biểu diễn chính xác **mọi** số nguyên lớn. Tương tự, `double` không biểu diễn chính xác mọi `long`:

```java
long id = 9_007_199_254_740_993L; // 2^53 + 1
double asDouble = id;              // Làm tròn thành 2^53
long back = (long) asDouble;

System.out.println(back == id);    // false
```

Một công cụ phân tích tĩnh có thể cảnh báo khi mã dùng chuyển đổi có nguy cơ mất độ chính xác, nhất là với số tiền, định danh lớn hoặc giá trị tham gia so sánh. Nhưng công cụ cần biết **miền giá trị thực tế**: chuyển `int` chỉ từ 0 đến 100 sang `float` là chính xác.

## 4. Narrowing primitive: ép kiểu có thể thay đổi dữ liệu

**Narrowing numeric conversion** đi tới kiểu có miền giá trị hoặc khả năng biểu diễn nhỏ hơn. Thường cần cast tường minh vì trình biên dịch không thể mặc định giá trị luôn an toàn.

### 4.1. Thu hẹp số nguyên

```java
int raw = 130;
byte stored = (byte) raw;

System.out.println(stored); // -126
```

`byte` là số nguyên có dấu 8 bit, miền `-128..127`. Kết quả của narrowing theo quy tắc Java giữ các bit thấp thích hợp; khi diễn giải chúng dưới dạng có dấu, `130` thành `-126`. **Cast không báo lỗi runtime chỉ vì số nằm ngoài miền đích.**

Một số ví dụ:

| Biểu thức | Kết quả | Lý do |
| --- | --- | --- |
| `(byte) 127` | `127` | Còn trong miền `byte` |
| `(byte) 128` | `-128` | Tràn miền kiểu `byte` |
| `(byte) 255` | `-1` | Các bit thấp đều là 1 |
| `(short) 65_535` | `-1` | Diễn giải bit trong `short` có dấu |
| `(char) -1` | Mã UTF-16 `65535` | `char` không dấu, 16 bit |

### 4.2. Từ số thực sang số nguyên

```java
double price = 19.99;
int roundedDown = (int) price;

System.out.println(roundedDown); // 19
```

Với giá trị hữu hạn nằm trong miền đích, phép chuyển sang số nguyên **cắt phần thập phân về phía 0**, không phải làm tròn gần nhất. Do đó `(int) -3.9` cho `-3`. Nếu cần quy tắc làm tròn, phải chọn API và chính sách cụ thể, ví dụ `Math.round` (vẫn cần xét miền giá trị/độ chính xác).

Các trường hợp đặc biệt cũng đã được Java định nghĩa:

```java
int fromNaN = (int) Double.NaN;
int fromPositiveInfinity = (int) Double.POSITIVE_INFINITY;
int fromNegativeInfinity = (int) Double.NEGATIVE_INFINITY;

System.out.println(fromNaN);              // 0
System.out.println(fromPositiveInfinity); // 2147483647
System.out.println(fromNegativeInfinity); // -2147483648
```

Đối với ép `float`/`double` sang `int`/`long`, giá trị quá lớn/nhỏ được giới hạn vào biên của kiểu đích theo quy tắc Java; `NaN` thành 0. Đừng giả định mọi cast sai miền đều gây exception.

### 4.3. Ngoại lệ ở hằng số tại thời điểm biên dịch

Java cho phép một số **hằng số biểu thức kiểu `int`** gán thẳng sang `byte`, `short` hoặc `char` khi giá trị nằm trong miền đích:

```java
byte max = 127;  // Hợp lệ: hằng số int nằm trong miền byte
// byte bad = 128; // Lỗi biên dịch: ngoài miền byte

int input = 127;
// byte n = input; // Lỗi biên dịch: input là biến int
byte n = (byte) input; // Cast tường minh
```

Việc khai báo giá trị `127` ở dòng trước **không biến** một biến `int` thông thường thành hằng số biểu thức theo nghĩa Java. Ngoại lệ được áp dụng theo điều kiện của ngôn ngữ đối với constant expressions, không phải theo suy đoán rằng một biến “có vẻ đang nhỏ”.

## 5. Thăng cấp số học và thứ tự thực hiện phép toán

Một nguồn lỗi thường gặp là **kết quả trung gian** có kiểu khác với biến đích.

### 5.1. Phép toán trên `byte`/`short` thường trở thành `int`

```java
byte a = 100;
byte b = 20;

// byte sum = a + b; // Lỗi biên dịch: a + b có kiểu int
int sum = a + b;      // 120
```

Trong nhiều phép toán số học nhị phân, Java áp dụng *binary numeric promotion*. `byte`, `short` và `char` thường được nâng lên `int` trước phép cộng, trừ, nhân, chia hoặc so sánh số học.

**Compound assignment** có một quy tắc đặc biệt: dạng `x += y` tương đương về giá trị với `x = (T) (x + y)` (trong đó `T` là kiểu của `x`), ngoại trừ biểu thức bên trái chỉ được đánh giá một lần. Vì vậy, phép gán gộp có thể **ngầm thu hẹp kết quả**:

```java
byte counter = 127;
counter += 1;

System.out.println(counter); // -128
```

Điều này hợp lệ về mặt cú pháp nhưng có thể là lỗi nghiệp vụ. Công cụ phân tích tĩnh cần hiểu ngữ nghĩa của `+=` để phát hiện nguy cơ tràn.

### 5.2. Gán sang `long` không cứu phép nhân `int` đã tràn

```java
int unitPrice = 50_000;
int quantity = 50_000;

long wrong = unitPrice * quantity;
long correct = (long) unitPrice * quantity;

System.out.println(wrong);   // -1794967296
System.out.println(correct); // 2500000000
```

Tại biểu thức `unitPrice * quantity`, cả hai toán hạng là `int` nên phép nhân **thực hiện trong `int` và có thể tràn**, rồi mới chuyển kết quả tràn sang `long`. Khi ép **một toán hạng** sang `long` trước khi nhân, Java nâng toán hạng còn lại thành `long` và tính trong `long`.

```text
Sai:    int * int  -> kết quả int bị tràn -> gán vào long
Đúng:   long * int -> phép nhân long     -> gán vào long
```

Cũng cần nhớ `long` vẫn có giới hạn. Khi muốn phát hiện tràn thay vì âm thầm quay vòng, có thể dùng `Math.addExact` hoặc `Math.multiplyExact`:

```java
int price = 50_000;
int count = 50_000;

try {
    int total = Math.multiplyExact(price, count);
    System.out.println(total);
} catch (ArithmeticException overflow) {
    System.out.println("Vượt miền int");
}
```

Nếu miền nghiệp vụ cho phép vượt `long`, cân nhắc `BigInteger`; với số tiền có phần thập phân, cân nhắc `BigDecimal` và quy tắc làm tròn tường minh.

### 5.3. Cast sau phép toán không thay đổi phép toán trước đó

```java
int a = 5;
int b = 2;

double wrong = (double) (a / b);
double correct = (double) a / b;

System.out.println(wrong);   // 2.0
System.out.println(correct); // 2.5
```

Ở dòng đầu, `a / b` đã thực hiện **chia nguyên** ra `2`; cast kết quả thành `double` chỉ cho `2.0`. Ở dòng sau, cast `a` trước khi chia làm phép chia diễn ra trên kiểu dấu phẩy động.

Ngay cả khi không có overflow, `double` cũng có thể có sai số biểu diễn nhị phân:

```java
double sum = 0.1 + 0.2;
System.out.println(sum == 0.3); // false
```

Để so sánh số thực, phải xét độ sai lệch và mục đích; với tiền tệ, cần kiểu/đơn vị và quy tắc làm tròn phù hợp. `double` không phải phép biểu diễn thập phân chính xác.

## 6. Boxing và unboxing: chuyển giữa primitive và wrapper

**Boxing** chuyển một giá trị primitive sang wrapper tương ứng; **unboxing** lấy giá trị primitive ra khỏi wrapper.

| Primitive | Wrapper |
| --- | --- |
| `boolean` | `Boolean` |
| `byte` | `Byte` |
| `short` | `Short` |
| `char` | `Character` |
| `int` | `Integer` |
| `long` | `Long` |
| `float` | `Float` |
| `double` | `Double` |

```java
int age = 21;
Integer boxed = age; // Autoboxing: int -> Integer
int restored = boxed; // Unboxing: Integer -> int
```

Trong Java, viết `Integer boxed = age` không có nghĩa đối tượng wrapper phải luôn được cấp phát mới: Java có thể tái sử dụng wrapper phù hợp. Chính vì thế không nên dùng danh tính đối tượng để kiểm tra bằng nhau về giá trị.

### 6.1. Unboxing `null` là lỗi lúc chạy

```java
Integer maybeCount = null;
// Dòng tiếp theo biên dịch thành công nhưng ném NullPointerException:
int count = maybeCount;
```

Các dạng kích hoạt unboxing **không nhất thiết hiển thị một phép cast**:

```java
static int next(Integer count) {
    return count + 1; // Unbox count trước khi cộng
}

static boolean isPositive(Integer number) {
    return number > 0; // Unbox number trước khi so sánh số
}

static boolean isEnabled(Boolean enabled) {
    return enabled; // Unbox Boolean trước khi return boolean
}
```

Với đối số `null`, mỗi ví dụ trên có thể ném `NullPointerException`. Phân tích tĩnh phải xem **kiểu của phép toán**, không chỉ tìm cú pháp `(int)` hoặc `.intValue()`.

Ngược lại, so sánh tham chiếu với `null` không cần unboxing:

```java
Integer value = null;
System.out.println(value == null); // true, không ném exception

// System.out.println(value == 0); // Unbox value: NullPointerException
```

### 6.2. Nguy cơ tại API trả wrapper

Một ví dụ thường gặp là `Map.get`: khi key không tồn tại, kết quả có thể là `null`.

```java
import java.util.Map;

static int readQuantity(Map<String, Integer> quantities, String sku) {
    return quantities.get(sku); // Auto-unboxing có thể ném NPE
}
```

Nếu nghiệp vụ chấp nhận giá trị mặc định bằng 0, hãy kiểm tra rõ:

```java
static int readQuantity(Map<String, Integer> quantities, String sku) {
    Integer value = quantities.get(sku);
    return value == null ? 0 : value;
}
```

Cần chú ý `map.getOrDefault(sku, 0)` chỉ thay bằng mặc định khi **không có mapping**; với một số `Map` cho phép key ánh xạ tường minh tới `null`, phương thức vẫn có thể trả về `null`, dẫn đến lỗi nếu unbox. Chọn cách xử lý dựa trên hợp đồng thực tế của `Map`.

### 6.3. Toán tử điều kiện có thể chèn unboxing

```java
static int choose(boolean ready, Integer fallback) {
    return ready ? 1 : fallback;
}
```

Hai nhánh có kiểu `int` và `Integer`; theo quy tắc kiểu của biểu thức điều kiện dạng số, `fallback` có thể bị unbox khi nhánh đó được chọn. Nếu `ready == false` và `fallback == null`, phương thức ném `NullPointerException`.

Cảnh báo không nhất thiết nằm ở dòng khai báo wrapper: nó có thể xuất hiện **tại điểm wrapper được dùng như primitive** sau khi đi qua nhiều phương thức.

## 7. So sánh wrapper: `==` không phải lúc nào cũng so sánh giá trị

Với **hai tham chiếu**, `==` hỏi chúng có trỏ cùng một đối tượng không; `equals` thường được wrapper cài đặt để so sánh giá trị tương ứng với **cùng loại wrapper**.

```java
Integer first = 1_000;
Integer second = 1_000;

System.out.println(first.equals(second)); // true
System.out.println(first == second);       // Không nên dựa vào kết quả
```

`Integer` được Java bảo đảm dùng cùng đối tượng boxing cho các giá trị hằng trong miền nhất định, trong đó có `-128..127`. Triển khai có thể cache rộng hơn, nên kết quả `==` với hai `Integer` lớn hơn miền bảo đảm **không phải hợp đồng so sánh giá trị**:

```java
Integer smallA = 100;
Integer smallB = 100;
System.out.println(smallA == smallB); // true theo bảo đảm boxing cho giá trị này

Integer largeA = 1_000;
Integer largeB = 1_000;
System.out.println(largeA.equals(largeB)); // true
```

Khi một toán hạng là primitive, Java có thể **unbox** wrapper để thực hiện so sánh số:

```java
Integer wrapped = 1_000;

System.out.println(wrapped == 1_000); // true: so sánh giá trị số sau unboxing
```

Điều này đồng thời tạo nguy cơ `NullPointerException` nếu `wrapped` là `null`.

### So sánh an toàn và có ý nghĩa

- Với hai `Integer` có thể `null`, dùng `Objects.equals(a, b)` để kiểm tra bằng nhau về giá trị mà không dereference `null`.
- Với wrapper chắc chắn khác `null`, `a.equals(b)` kiểm tra giá trị theo hợp đồng wrapper.
- Với hai primitive cùng loại hoặc được chuyển số hợp lệ, `==` kiểm tra giá trị sau numeric promotion.
- Không giả định `Integer.valueOf(5).equals(Long.valueOf(5))` là `true`: hai wrapper **khác kiểu** và `equals` trả `false` dù giá trị số hiển thị như nhau.

```java
import java.util.Objects;

Integer a = null;
Integer b = null;

System.out.println(Objects.equals(a, b)); // true
System.out.println(Integer.valueOf(5).equals(Long.valueOf(5))); // false
```

Lưu ý: `Objects.equals(null, null)` trả `true`; nếu nghiệp vụ không cho phép cả hai vắng mặt được coi là “bằng nhau”, cần bổ sung điều kiện theo hợp đồng.

## 8. Ép kiểu tham chiếu khác hoàn toàn chuyển đổi giá trị số

**Reference cast** kiểm tra/diễn giải **kiểu runtime của đối tượng**, không chuyển nội dung một wrapper sang kiểu wrapper số khác.

```java
Number number = Integer.valueOf(7);

Integer ok = (Integer) number; // Hợp lệ vì đối tượng thật là Integer

// Biên dịch được, nhưng lỗi tại runtime:
Long wrong = (Long) number; // ClassCastException
```

Nếu thật sự cần giá trị kiểu `long`, có thể dùng API số thích hợp:

```java
Number number = Integer.valueOf(7);
long primitiveLong = number.longValue();
Long boxedLong = primitiveLong;

System.out.println(boxedLong); // 7
```

`number.longValue()` có ý nghĩa **chuyển giá trị số** theo định nghĩa của lớp `Number`. Ngược lại, `(Long) number` yêu cầu đối tượng **vốn đã là** `Long`. Trường hợp kiểu runtime không chắc chắn, có thể dùng kiểm tra trước:

```java
static long parseKnownNumber(Number value) {
    if (value == null) {
        throw new IllegalArgumentException("Thiếu giá trị");
    }
    if (value instanceof Integer integer) {
        return integer.longValue();
    }
    if (value instanceof Long longValue) {
        return longValue;
    }
    throw new IllegalArgumentException("Không hỗ trợ kiểu Number này");
}
```

Cú pháp `instanceof` với biến mẫu trong ví dụ áp dụng trên phiên bản Java hỗ trợ pattern matching (chuẩn từ Java 16). Trong code thực tế, danh sách kiểu hỗ trợ và cách xử lý ngoại lệ phải phù hợp yêu cầu nghiệp vụ.

**Vì sao phân tích tĩnh quan tâm?** Một phép cast hẹp có thể hoàn toàn hợp lệ tại compile time nhưng xảy ra `ClassCastException` lúc chạy. Công cụ có thể suy luận những kiểu đối tượng khả dĩ đến vị trí cast hoặc cảnh báo về ép kiểu đáng ngờ.

## 9. Chuyển kiểu cũng ảnh hưởng tới chọn phương thức overload

Trình biên dịch chọn giữa các overload bằng quy tắc độ phù hợp của lời gọi, bao gồm widening primitive và boxing. Với một số trường hợp, **widening primitive được ưu tiên hơn boxing** khi phương thức phù hợp đã có ở giai đoạn xét trước.

```java
static void printType(long value) {
    System.out.println("long");
}

static void printType(Integer value) {
    System.out.println("Integer");
}

public static void main(String[] args) {
    printType(5); // In "long": widening int -> long được ưu tiên
}
```

Đừng suy luận rằng vì tham số `Integer` “khớp” `int` qua autoboxing nên nó phải thắng. Overload resolution có quy tắc của JLS; thay đổi kiểu đối số, thêm overload hoặc thêm cast có thể làm **đổi phương thức được chọn**, từ đó đổi hành vi chương trình.

Với phân tích tĩnh, phải xác định đúng **chữ ký phương thức thực sự được gọi** trước khi theo dõi luồng dữ liệu liên phương thức. Đặc biệt chú ý API có nhiều overload và những lời gọi với `null` có thể gây mơ hồ giữa các kiểu tham chiếu không có quan hệ kế thừa rõ ràng.

## 10. Tình huống tổng hợp: tính tiền theo đơn vị cent

Một dịch vụ nhận số lượng dưới dạng `Integer` (vì dữ liệu có thể vắng mặt), đơn giá cent dạng `int` và muốn trả tổng tiền `long`.

Phiên bản nguy hiểm:

```java
static long totalCents(Integer quantity, int unitPriceCents) {
    return quantity * unitPriceCents;
}
```

Có **hai nguy cơ độc lập**:

1. `quantity == null`: toán tử `*` cần `int`, nên Java unbox `quantity` và ném `NullPointerException`.
2. Nếu `quantity` có giá trị, phép nhân giữa **hai `int`** diễn ra trong miền `int`. Giá trị có thể tràn **trước khi** được gán vào `long`.

Ví dụ `quantity = 3_000` và `unitPriceCents = 1_000_000`, tích đúng là `3_000_000_000`, vượt `Integer.MAX_VALUE`. Dù phương thức trả `long`, phiên bản đầu vẫn tạo ra kết quả sai vì overflow ở phép nhân `int`.

Phiên bản làm rõ hợp đồng:

```java
static long totalCents(Integer quantity, int unitPriceCents) {
    if (quantity == null) {
        throw new IllegalArgumentException("Thiếu số lượng");
    }
    if (quantity < 0 || unitPriceCents < 0) {
        throw new IllegalArgumentException("Dữ liệu phải không âm");
    }
    return Math.multiplyExact(quantity.longValue(), (long) unitPriceCents);
}
```

Diễn giải:

- Kiểm tra `null` trước khi thao tác `quantity < 0`, vì phép so sánh đó cũng cần unboxing.
- Quy tắc không âm là ví dụ về **hợp đồng nghiệp vụ**, không phải yêu cầu chung của Java.
- `quantity.longValue()` lấy giá trị `int` dưới dạng `long`; toán hạng kia cũng được chuyển sang `long` trước phép nhân.
- `Math.multiplyExact(long, long)` thể hiện chủ ý kiểm tra overflow `long` và ném `ArithmeticException` nếu vượt miền đích. Với hai số `int` không âm trong ví dụ, tích tối đa vẫn nằm trong `long`, nhưng API làm chính sách kiểm soát overflow rõ ràng khi miền đầu vào có thể thay đổi.

### Đường suy luận của bộ phân tích

```mermaid
flowchart TD
    A["quantity: Integer; unitPriceCents: int"] --> B{"quantity == null?"}
    B -->|"Có"| C["IllegalArgumentException theo hợp đồng"]
    B -->|"Không"| D{"quantity và đơn giá không âm?"}
    D -->|"Không"| E["IllegalArgumentException"]
    D -->|"Có"| F["Unbox quantity, chuyển cả hai sang long"]
    F --> G["Math.multiplyExact(long, long)"]
    G --> H["Kết quả long hoặc ArithmeticException nếu overflow"]
```

Một báo cáo phân tích tĩnh hữu ích phải giúp xác định **kiểu của từng giá trị, điều kiện khả thi và điểm chuyển đổi**. Không chỉ nhìn chữ ký trả về `long` để khẳng định phép nhân an toàn.

## 11. Đọc cảnh báo về chuyển kiểu theo bằng chứng

Một công cụ có thể dùng các rule ID khác nhau. Những ví dụ dưới đây chỉ mang tính minh họa:

| Cảnh báo giả định | Câu hỏi kiểm tra | Hướng xử lý thường gặp |
| --- | --- | --- |
| `POSSIBLE_NULL_UNBOXING` | Wrapper có thể `null` trên đường đi tới phép toán không? | Kiểm tra `null`, đặt giá trị mặc định có chủ đích hoặc đổi hợp đồng |
| `LOSSY_NUMERIC_CONVERSION` | Miền giá trị nguồn có vượt độ chính xác/miền kiểu đích không? | Giữ kiểu đủ rộng; kiểm tra range; xử lý rounding |
| `INTEGER_OVERFLOW` | Phép tính thực hiện ở kiểu nào, có overflow trước phép gán không? | Widen trước phép tính hoặc dùng phép toán `Exact` |
| `REFERENCE_CAST_MAY_FAIL` | Đối tượng runtime có thể không thuộc kiểu đích không? | Kiểm tra `instanceof`, sửa thiết kế kiểu hoặc tránh cast |
| `BOXED_VALUE_IDENTITY_COMPARISON` | `==` đang so sánh hai tham chiếu wrapper? | Dùng `equals` hoặc `Objects.equals` theo hợp đồng |
| `SUSPICIOUS_COMPOUND_ASSIGNMENT` | `+=` có ẩn narrowing và làm mất dữ liệu không? | Đổi kiểu biến hoặc chuyển đổi có kiểm soát |

Khi có cảnh báo, thực hiện theo thứ tự:

1. **Xác định kiểu tại từng toán hạng:** `int` hay `Integer`? `long` hay `Long`? Đây là bước quan trọng nhất.
2. **Viết ra chuyển đổi ngầm định:** boxing, unboxing, numeric promotion, widening, narrowing hay reference cast?
3. **Xác định thứ tự tính:** thao tác nào diễn ra trước gán? Có phép toán trung gian với kiểu hẹp hơn đích không?
4. **Kiểm tra miền giá trị và nullability:** đầu vào có thể vắng mặt, ngoài range hoặc mang `NaN`/infinity không?
5. **Dựng ví dụ cụ thể:** chẳng hạn `(byte)130`, `null` dùng trong phép `+`, `50_000 * 50_000`.
6. **Sửa đúng ngữ nghĩa:** kiểm soát điều kiện, chuyển kiểu **trước** phép toán, làm tròn có chính sách hoặc dùng API so sánh đúng.
7. **Chạy lại kiểm tra:** IDE/build/CI phải xác nhận cảnh báo được xử lý. Với lỗi có thể chạy được, bổ sung kiểm thử nhỏ nhằm bảo vệ hợp đồng.

### False positive và giới hạn suy luận

Xem đoạn mã:

```java
static int safeUnbox(Integer count) {
    if (count == null) {
        return 0;
    }
    return count + 1;
}
```

Một bộ phân tích nhận biết nhánh có thể xác nhận `count` khác `null` trước khi cộng. Công cụ đơn giản hơn có thể vẫn báo unboxing vì chỉ quan sát kiểu `Integer` mà không theo dõi điều kiện. Khi đó, cảnh báo null unboxing có thể là **false positive**, với điều kiện không có đường ghi khác hoặc tác dụng phụ làm thay đổi điều kiện đã kiểm tra.

Tương tự, cảnh báo narrowing không nhất thiết chứng minh dữ liệu mất mát:

```java
static byte checkedByte(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        throw new IllegalArgumentException("Ngoài miền byte");
    }
    return (byte) value; // Không mất giá trị trên đường đi còn lại
}
```

Một công cụ không thực hiện *range analysis* có thể vẫn cảnh báo cast `int` → `byte`. Phải phân biệt **chuyển kiểu có khả năng mất mát về mặt tổng quát** với **đường đi cụ thể đã chứng minh đầu vào nằm trong miền**. Việc suppress chỉ nên thực hiện sau khi kiểm tra giả định và phạm vi.

## 12. Bảng tóm tắt những cạm bẫy thường gặp

| Mã/hiện tượng | Tại sao nguy hiểm? | Nguyên tắc cần nhớ |
| --- | --- | --- |
| `long total = intA * intB;` | Phép nhân `int` có thể tràn trước khi widening | Widen toán hạng trước khi nhân |
| `byte value = (byte) 130;` | Narrowing giữ bit thấp, giá trị đổi thành `-126` | Cast không phải kiểm tra miền |
| `double d = veryLargeLong;` | `double` có thể làm tròn số nguyên lớn | Kiểu rộng hơn về miền không bảo đảm chính xác |
| `(int) 9.9` | Mất phần thập phân | Cast cắt về 0, không tự làm tròn |
| `Integer x = null; int y = x;` | Unboxing ném `NullPointerException` | Wrapper có thể `null` |
| `Integer a = 1000, b = 1000; a == b` | So sánh danh tính tham chiếu | So sánh giá trị bằng `equals`/`Objects.equals` |
| `Number n = Integer.valueOf(7); (Long) n` | Runtime object không phải `Long` | Reference cast không đổi loại wrapper |
| `byte b = 127; b += 1;` | Gán gộp ẩn narrowing | Kiểm tra kiểu phép toán và kiểu lưu |
| `(double)(intA / intB)` | Chia nguyên đã diễn ra trước cast | Cast toán hạng trước phép chia |

## 13. Bài tập tự kiểm tra

**Bài 1 — Dự đoán giá trị.** Không chạy chương trình, dự đoán đầu ra và giải thích kiểu tại mỗi bước:

```java
int x = 130;
byte b = (byte) x;
int p = 5;
int q = 2;

System.out.println(b);
System.out.println((double) (p / q));
System.out.println((double) p / q);
```

**Bài 2 — Hai lỗi trong cùng biểu thức.** Phương thức `static long amount(Integer qty, int cents) { return qty * cents; }` có thể sai theo hai cách nào? Hãy đưa ra một đầu vào minh họa cho từng cách và sửa phương thức.

**Bài 3 — Wrapper và phép so sánh.** Đánh giá ba biểu thức:

```java
Integer a = 100;
Integer b = 100;
Integer c = null;

System.out.println(a == b);
System.out.println(a.equals(b));
// System.out.println(c == 0); // Điều gì xảy ra nếu bỏ comment?
```

**Bài 4 — Ép kiểu tham chiếu.** Vì sao `Number n = Integer.valueOf(7); Long x = (Long) n;` biên dịch được nhưng không chạy thành công? Viết cách lấy giá trị dưới dạng `long`.

**Bài 5 — Đánh giá cảnh báo.** Đoạn `checkedByte` trong mục 11 có ép kiểu `int` → `byte`. Có thể khẳng định nó làm mất giá trị không? Cần bằng chứng gì để xác minh hoặc loại cảnh báo?

### Gợi ý đáp án

- **Bài 1:** `-126`, `2.0`, `2.5`. `byte` nhận các bit thấp và diễn giải có dấu; biểu thức `p/q` dùng chia nguyên trước cast; cast `p` trước khi chia chuyển phép toán sang số thực.
- **Bài 2:** `qty == null` gây `NullPointerException` do unboxing; số lượng lớn cùng đơn giá lớn gây overflow `int` trước khi gán sang `long`. Ví dụ `qty = 3_000`, `cents = 1_000_000`. Kiểm tra `null`, quy định miền hợp lệ và chuyển sang `long` **trước** phép nhân.
- **Bài 3:** `a == b` là `true` vì boxing của hằng số trong miền bảo đảm `-128..127`; `a.equals(b)` là `true` vì cùng kiểu và cùng giá trị; `c == 0` cần unboxing `null` nên ném `NullPointerException`.
- **Bài 4:** `n` trỏ tới một `Integer`, không phải `Long`; reference cast ném `ClassCastException`. Có thể dùng `long value = n.longValue();` nếu `n` khác `null` và kiểu `Number` hỗ trợ chuyển đổi mong muốn.
- **Bài 5:** Không; sau hai phép kiểm tra biên, mọi giá trị còn lại đều nằm trong miền `byte`. Kiểm tra bất biến theo đường đi, khả năng thay đổi giá trị giữa phép kiểm tra và cast, và hạn chế của rule.

## 14. Kiến thức cốt lõi

- **Kiểu của biểu thức quyết định kết quả:** phép toán có thể tràn hoặc chia nguyên trước khi gán sang kiểu rộng hơn.
- **Widening không luôn chính xác**, nhất là khi chuyển số nguyên lớn sang `float`/`double`.
- **Narrowing cần đánh giá miền và quy tắc làm tròn/cắt:** cast không tự bảo vệ khỏi mất dữ liệu.
- **Boxing và unboxing có ngữ nghĩa đối tượng:** wrapper có thể `null`; unboxing có thể tạo ngoại lệ ẩn trong phép toán, điều kiện hoặc lời gọi phương thức.
- **So sánh wrapper bằng `==`** có thể kiểm tra danh tính, không phải giá trị; dùng API so sánh thích hợp.
- **Reference cast khác chuyển giá trị số:** cast không biến `Integer` thành `Long`.
- Trong phân tích tĩnh Java, cần theo dõi **kiểu, miền giá trị, nullability, thứ tự chuyển đổi và các đường đi khả thi** để phân biệt lỗi thực với false positive. Những hiểu biết này giúp đọc cảnh báo trong IDE, build và CI có căn cứ.

**Thuật ngữ:** primitive conversion, widening, narrowing, binary numeric promotion, boxing, unboxing, autoboxing, reference cast, numeric overflow, precision loss, nullability, range analysis, false positive, `NullPointerException`, `ClassCastException`.
