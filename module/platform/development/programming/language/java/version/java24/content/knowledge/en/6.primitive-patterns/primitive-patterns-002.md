# Đối chiếu primitive type pattern với reference type pattern

> **Chương:** Pattern với kiểu nguyên thủy  
> **Phạm vi học:** `JAVA_VERSION_JAVA24` — tìm hiểu tính năng có giá trị khi phát triển trên JDK mới, phân biệt tính năng Java đã chuẩn với cơ chế phụ thuộc phiên bản để áp dụng và nâng cấp an toàn.  
> **Cập nhật:** 29/11/2026. `Primitive Types in Patterns, instanceof, and switch` là **Second Preview ở JDK 24** (JEP 488) và **vẫn là Fifth Preview trong JDK 27** (JEP 532). Các ví dụ về *reference pattern* đã chuẩn hóa được trình bày riêng để có thể dùng trong dự án dài hạn mà không phải bật preview.

## 1. Vì sao phải phân biệt hai loại type pattern?

Trong Java, *type pattern* gồm một **kiểu** và một **biến pattern**. Khi giá trị đầu vào khớp với pattern, Java gán giá trị đã kiểm tra/chuyển đổi cho biến đó và cho phép dùng biến trong phạm vi hợp lệ:

```java
// Reference type pattern: kiểu String và biến text
if (value instanceof String text) {
    System.out.println(text.length());
}

// Primitive type pattern: kiểu byte và biến small
if (number instanceof byte small) {
    System.out.println(small);
}
```

Hai đoạn có hình thức tương tự, nhưng điều kiện **khớp** của chúng khác nhau:

- Với `String text`, Java chủ yếu kiểm tra đối tượng tham chiếu có phải một `String` hay không. Kiểu tham chiếu (reference type) được xác định từ quan hệ kiểu và lớp của đối tượng tại thời điểm chạy.
- Với `byte small`, Java kiểm tra giá trị có thể chuyển sang `byte` **chính xác, không mất thông tin** hay không. Một `int` mang giá trị `127` khớp; `128` không khớp dù phép ép kiểu `(byte) 128` vẫn được Java cho phép và cho ra kết quả khác.

Tính năng này hữu ích khi dữ liệu số đi qua pipeline, xử lý record, `switch` hoặc bước xác thực kiểu trước khi thu hẹp miền giá trị. Nó không làm cho mọi phép ép kiểu số trở nên an toàn theo mặc định: phải có **phép kiểm tra thành công** và dùng đúng biến pattern được compiler cho phép.

### 1.1. Mốc phiên bản: tính năng nào ổn định, tính năng nào đang thử nghiệm?

| Tính năng | Phiên bản trở thành chuẩn / vòng preview | Trạng thái tính đến tháng 11/2026 |
|---|---|---|
| `instanceof` với **reference type pattern**, ví dụ `obj instanceof String s` | Java 16, [JEP 394](https://openjdk.org/jeps/394) | **Chuẩn**; dùng không cần `--enable-preview`. |
| Pattern matching trong `switch` với kiểu tham chiếu, ví dụ `case String s` | Java 21, [JEP 441](https://openjdk.org/jeps/441) | **Chuẩn**; có thể dùng guards `when` và `case null` theo đặc tả. |
| Record patterns, bao gồm tách component với `var` và pattern có kiểu phù hợp | Java 21, [JEP 440](https://openjdk.org/jeps/440) | **Chuẩn**; phân biệt với khả năng thử phép chuyển đổi số mới của JEP 488. |
| Primitive type patterns trong `instanceof` / `switch` và mở rộng các kiểu selector `switch` | Java 23: JEP 455 First Preview; Java 24: [JEP 488](https://openjdk.org/jeps/488) Second Preview | **Chưa chuẩn tại JDK 24.** |
| Cùng nhóm primitive patterns tại Java 25 | [JEP 507](https://openjdk.org/jeps/507), Third Preview | Vẫn preview, chưa phải API/cú pháp chuẩn. |
| Cùng nhóm primitive patterns tại Java 26 | [JEP 530](https://openjdk.org/jeps/530), Fourth Preview | Có cập nhật định nghĩa về chuyển đổi *unconditionally exact* và kiểm tra *dominance* của `switch`. |
| Cùng nhóm primitive patterns tại Java 27 | [JEP 532](https://openjdk.org/jeps/532), Fifth Preview | **Vẫn preview**, không có thay đổi nội dung chuẩn tắc đáng kể so với vòng thứ tư. |

Từ việc một tính năng là preview **không** được suy ra nó sẽ sớm trở thành chuẩn. Mã production cần mục tiêu phiên bản rõ ràng, phương án di chuyển và kiểm thử với đúng JDK/bản phân phối được hỗ trợ.

## 2. Bảng so sánh trực tiếp

| Tiêu chí | Reference type pattern | Primitive type pattern |
|---|---|---|
| Cú pháp điển hình | `String s`, `Number n`, `int[] a` | `byte b`, `int i`, `long l`, `float f` |
| Bản chất kiểu của biến | Tham chiếu tới đối tượng/array, có phương thức, có thể tham gia quan hệ kế thừa. | Giá trị thuộc một trong tám kiểu primitive; không phải đối tượng, không có phương thức instance. |
| Mã nào đã ổn định? | `instanceof` Java 16+; `switch` Java 21+. | Mở rộng primitive type patterns vẫn preview đến JDK 27. |
| Kiểm tra khớp | Đối tượng có thể được chuyển bằng phép kiểm tra kiểu hợp lệ (ví dụ `Object` sang `String`). | Giá trị có thể được chuyển sang kiểu primitive đích bằng *testing conversion* **exact**. |
| Trường hợp không khớp | Ví dụ một `Integer` không khớp `String s`. | Ví dụ `int 128` không khớp `byte b`; `float 3.5f` không khớp `int i`. |
| `null` | `null` không khớp type pattern trong `instanceof`; với `switch` có thể xử lý bằng `case null`. | Giá trị primitive không có `null`; nếu nguồn là một tham chiếu nullable thì `null` không thể khớp pattern primitive. |
| Chuyển đổi qua boxing/unboxing | Các quy tắc testing conversion cho phép một số kết hợp, nhưng kết quả vẫn phải hợp lệ. | Có thể kiểm tra wrapper ↔ primitive qua các chuyển đổi được phép; không phải mọi cặp kiểu đều chuyển đổi được. |
| `record` | `record Point(int x)` có thể được nhận diện bằng `Point p` (pattern tham chiếu). | Pattern trên component có thể kiểm tra chuyển đổi số, ví dụ `Point(byte x)` khi component là `int` — phần này thuộc preview. |
| `switch` | Phân nhánh theo kiểu đối tượng như `case String s`. | Phân nhánh theo giá trị có thể chuyển đổi chính xác, ví dụ `case byte b` trên selector `int`. |
| Giới hạn quan trọng | Type erasure của generic: không thể kiểm tra mọi tham số kiểu lúc chạy. | Mất độ lớn, độ chính xác, miền giá trị hoặc dấu khi chuyển kiểu có thể khiến pattern **không khớp**. |

**Lưu ý:** Dù khác nhau ở kiểu biến, cả hai đều sử dụng quy tắc *testing conversion* của đặc tả JLS trong các ngữ cảnh mở rộng. Không diễn giải rằng reference pattern chỉ “so sánh tên class” hoặc primitive pattern chỉ “so sánh kích thước bit”. Ví dụ, `int` và `float` cùng 32 bit nhưng nhiều giá trị `int` không thể lưu chính xác dưới dạng `float`.

## 3. Reference type pattern: hiểu kiểu runtime và phạm vi biến

### 3.1. `instanceof String s` là cú pháp chuẩn

File `ReferencePatternDemo.java`:

```java
public class ReferencePatternDemo {
    static String describe(Object raw) {
        if (raw instanceof String text && !text.isBlank()) {
            return "String dài " + text.length() + " ký tự";
        }
        if (raw instanceof Integer number) {
            return "Số nguyên đóng gói: " + number;
        }
        return raw == null ? "null" : "Kiểu khác";
    }

    public static void main(String[] args) {
        System.out.println(describe("Java"));
        System.out.println(describe(Integer.valueOf(42)));
        System.out.println(describe(null));
    }
}
```

Khi `raw instanceof String text` thành công, `text` có **kiểu biên dịch `String`** và chỉ khả dụng trong phạm vi được phép bởi *flow scoping*. Điều kiện `&& !text.isBlank()` hợp lệ vì Java biết `text` đã được gán ở vế phải của `&&` nếu vế trái đúng.

Mã trên dùng các khả năng đã chuẩn từ Java 16, nên có thể biên dịch không bật preview:

```bash
javac --release 21 ReferencePatternDemo.java
java ReferencePatternDemo
```

Sử dụng `--release 21` là ví dụ khi baseline Java 21; nếu dự án hỗ trợ bản khác, đặt mức đúng theo hợp đồng tương thích. Compiler phải hỗ trợ mức `--release` đó.

### 3.2. Reference pattern trong `switch` là chuẩn từ Java 21

```java
static String describeValue(Object value) {
    return switch (value) {
        case null -> "Không có dữ liệu";
        case String s when !s.isBlank() -> "Văn bản: " + s;
        case String s -> "Văn bản rỗng";
        case Integer i -> "Integer: " + i;
        case Number n -> "Số: " + n;
        default -> "Kiểu khác";
    };
}
```

Các nhánh được xét theo thứ tự; `case Integer i` phải đứng **trước** `case Number n` vì `Number` bao phủ mọi `Integer`. Đặt nhánh bao quát trước sẽ khiến nhánh cụ thể bị **dominated** và compiler báo lỗi. `case null` xử lý rõ ràng giá trị vắng mặt của reference selector.

Một array `int[]` cũng là **reference type**, mặc dù các phần tử của nó là primitive. Vì vậy `case int[] values` không phải primitive type pattern theo nghĩa của JEP 488.

### 3.3. Kiểu generic là giới hạn chung của reference pattern

```java
Object data = java.util.List.of("a", "b");

if (data instanceof java.util.List<?> values) {
    System.out.println(values.size());
}
```

Không thể tùy ý thay `List<?>` bằng `List<String>` để khẳng định kiểu từng phần tử: Java xóa phần lớn thông tin tham số generic khi chạy (*type erasure*). Đây là vấn đề của reference pattern và Java generics, không được giải quyết chỉ bằng primitive patterns.

## 4. Primitive type pattern: kiểm tra khả năng chuyển đổi **exact**

### 4.1. Khác phép cast thông thường như thế nào?

```java
int amount = 128;

byte forced = (byte) amount;
System.out.println(forced); // -128: mất thông tin

if (amount instanceof byte checked) {
    System.out.println(checked);
} else {
    System.out.println("Không thể biểu diễn chính xác bằng byte");
}
```

Phép cast `(byte) amount` là **narrowing cast**: Java chấp nhận cú pháp dù dữ liệu bị mất. Primitive pattern `byte checked` chỉ khớp nếu phép chuyển từ `int` sang `byte` **không mất thông tin** đối với *giá trị thực tế*. Với `128`, nhánh `else` chạy. Với `127`, nhánh `if` chạy và `checked` được gán bằng `127`.

Quy tắc gọi là **exact testing conversion**: phép chuyển phải giữ nguyên thông tin của giá trị đang thử và không gây ngoại lệ. “Exact” không đồng nghĩa với “phép widening” hay “có cùng số bit”.

### 4.2. Bảng hành vi của những chuyển đổi phổ biến

| Nguồn và đích kiểm tra | Kết quả mẫu | Giải thích |
|---|---|---|
| `int 127` → `byte b` | **Khớp** | 127 nằm trong miền `byte` và giữ nguyên giá trị. |
| `int 128` → `byte b` | **Không khớp** | `byte` không biểu diễn được 128. |
| `int -1` → `byte b` | **Khớp** | `-1` biểu diễn chính xác được bằng `byte`. |
| `int` → `long l` | **Luôn khớp** | Mọi `int` đều chuyển chính xác sang `long`. |
| `int` → `double d` | **Luôn khớp** | `double` biểu diễn chính xác mọi giá trị `int`. |
| `int 16_777_216` → `float f` | **Khớp** | Giá trị này biểu diễn chính xác bằng `float`. |
| `int 16_777_217` → `float f` | **Không khớp** | `float` làm tròn và mất một đơn vị ở miền này. |
| `float 3.0f` → `int i` | **Khớp** | Giá trị là số nguyên và nằm trong miền `int`. |
| `float 3.5f` → `int i` | **Không khớp** | Chuyển sang `int` sẽ mất phần thập phân. |
| `float` → `double d` | **Luôn khớp** | Giá trị nhị phân của `float` được bảo toàn khi chuyển sang `double`. |
| `long` → `double d` | **Tùy giá trị** | Nhiều giá trị `long` lớn mất độ chính xác khi chuyển sang `double`. |
| `boolean` → `int i` | **Không có phép testing conversion hợp lệ** | Không phải hai kiểu số có thể chuyển đổi; trường hợp này bị từ chối khi biên dịch. |

Trong phép chuyển liên quan `float` và `double`, còn có các trường hợp biên như `NaN`, vô cực và âm không (`-0.0`). Khi yêu cầu bảo toàn thông tin nghiêm ngặt, đọc quy tắc **JLS §5.7.1** của đúng bản JDK, không chỉ kiểm tra một khoảng min/max.

### 4.3. `instanceof` có thể kiểm tra hoặc vừa kiểm tra vừa khai báo biến

Với primitive preview, hai dạng có mục đích khác nhau:

```java
int raw = 16_777_217;

// Chỉ hỏi có thể chuyển chính xác không; không sinh biến:
System.out.println(raw instanceof float);  // false
System.out.println(raw instanceof double); // true

// Kiểm tra và lấy giá trị đã chuyển nếu thành công:
if (raw instanceof double exact) {
    System.out.println("double = " + exact);
}
```

`instanceof float` ở đây là **type comparison**, còn `instanceof double exact` là **pattern matching** với biến `exact`. Cả việc dùng `instanceof` trên biểu thức primitive và việc dùng primitive pattern trong ngữ cảnh này đều nằm trong preview đến JDK 27.

### 4.4. Ví dụ đầy đủ dùng primitive pattern

File `PrimitivePatternDemo.java`:

```java
public class PrimitivePatternDemo {
    static String classify(int value) {
        if (value instanceof byte small) {
            return "Có thể lưu bằng byte: " + small;
        }
        return "Cần kiểu rộng hơn byte: " + value;
    }

    static String label(int value) {
        return switch (value) {
            case byte small when small >= 0 -> "Byte không âm: " + small;
            case int original -> "Giá trị int khác: " + original;
        };
    }

    public static void main(String[] args) {
        System.out.println(classify(127));
        System.out.println(classify(128));
        System.out.println(label(30));
        System.out.println(label(-2));
    }
}
```

Kết quả dự kiến:

```text
Có thể lưu bằng byte: 127
Cần kiểu rộng hơn byte: 128
Byte không âm: 30
Giá trị int khác: -2
```

Trong `switch`, nhánh `case byte small when small >= 0` kiểm tra cả **khả năng biểu diễn bằng byte** và **điều kiện guard**. Nhánh `case int original` nằm cuối, khớp mọi giá trị `int` còn lại, bảo đảm tính bao phủ. Đổi thứ tự hai nhánh này có thể làm nhánh `byte` bị *dominated*.

## 5. Boxing, unboxing và `null`: phần giao nhau giữa hai loại pattern

### 5.1. Primitive không phải wrapper

`int` là một kiểu primitive; `Integer` là một **reference type** có thể bao bọc giá trị `int`. Cả hai đều xuất hiện trong pattern nhưng biến nhận được khác loại:

```java
Object boxed = Integer.valueOf(42);

// Reference pattern chuẩn:
if (boxed instanceof Integer number) {
    System.out.println(number.intValue());
}

// Primitive pattern preview: testing conversion có thể
// kiểm tra kiểu wrapper rồi unbox giá trị.
if (boxed instanceof int number) {
    System.out.println(number + 1);
}
```

Trong nhánh thứ nhất, `number` là `Integer`. Trong nhánh thứ hai, `number` là `int`. Đối với một biến nguồn mang kiểu `Object`, compiler phải tìm **testing conversion hợp lệ** để kiểm tra và thực hiện nếu thành công; không được kết luận rằng bất kỳ `Number` nào cũng sẽ tự động chuyển sang bất kỳ kiểu số nào.

Chiều ngược lại cũng có thể xuất hiện trong preview:

```java
int source = 42;

if (source instanceof Integer wrapped) {
    System.out.println(wrapped.intValue());
}
```

Dù **pattern đích là reference type `Integer`**, biểu thức đầu vào là primitive `int` nên cách dùng `instanceof` này vẫn phụ thuộc tính năng preview JEP 488/532. Không được nhầm với `Object obj instanceof Integer wrapped` vốn đã chuẩn.

### 5.2. Trường hợp nguồn có thể bằng `null`

```java
Integer boxed = null;

if (boxed instanceof Integer ref) {
    System.out.println("Reference: " + ref);
}

if (boxed instanceof int primitive) {
    System.out.println("Primitive: " + primitive);
}
```

Cả hai điều kiện đều **không khớp** với `null`. Primitive pattern không tự chuyển `null` thành `0`, và kiểm tra bằng `instanceof` không phải cách để ép unboxing không kiểm soát. Nếu viết trực tiếp `int n = boxed;`, thao tác unboxing khi `boxed == null` có thể gây `NullPointerException`.

Trong một `switch` có selector kiểu tham chiếu, xử lý `case null` rõ ràng, sau đó mới đặt các nhánh pattern nếu cần. Khi selector có kiểu primitive thì `null` không thể là giá trị của selector.

## 6. Record patterns: phân biệt **component primitive** với **kiểm tra primitive**

Record patterns **đã là tính năng chuẩn từ JDK 21**. Điều cần phân biệt là:

1. Một record có **component khai báo kiểu primitive** — điều này không mới.
2. Một record pattern **kiểm tra chuyển đổi giữa những kiểu primitive khác nhau** cho component — đây là mở rộng preview của JEP 488.

```java
record Reading(double temperature) {}

static void inspect(Reading reading) {
    // Record pattern chuẩn JDK 21+:
    if (reading instanceof Reading(var value)) {
        System.out.println("Nguồn double: " + value);
    }

    // Preview ở JDK 24–27: nhận component double
    // vào int chỉ nếu việc chuyển đổi là chính xác.
    if (reading instanceof Reading(int whole)) {
        System.out.println("Nhiệt độ nguyên: " + whole);
    } else {
        System.out.println("Không phải số nguyên biểu diễn được bằng int");
    }
}
```

Với `new Reading(22.0)`, nhánh `int whole` khớp. Với `new Reading(22.5)`, nhánh đó không khớp; với `new Reading(Double.NaN)`, không được coi NaN là số nguyên `0` chỉ vì một phép cast số có thể cho ra `0`. Biến `whole` chỉ tồn tại trong nhánh đã kiểm tra thành công.

Để tránh preview trên Java 21+, có thể tách component rồi tự thực hiện chính sách làm tròn/giới hạn bằng các API ổn định. Khi yêu cầu so sánh dữ liệu tài chính, không thay thế `BigDecimal` bằng các primitive pattern vì nhu cầu về độ chính xác thập phân là một vấn đề khác.

## 7. `switch`: áp dụng pattern, tính bao phủ và dominance

### 7.1. `switch` trên đối tượng: mã chuẩn

```java
static String referenceSwitch(Object input) {
    return switch (input) {
        case null -> "null";
        case String s -> "Chuỗi: " + s;
        case Integer i -> "Integer: " + i;
        default -> "Khác";
    };
}
```

Đây là cách phân loại **kiểu đối tượng** và xử lý `null`. Các nhánh kiểu tham chiếu như trên đã ổn định ở Java 21; không cần primitive preview.

### 7.2. `switch` trên giá trị số: chuyển đổi phải exact

```java
static String numericSwitch(double input) {
    return switch (input) {
        case int whole -> "Vừa int: " + whole;
        case double original -> "Giữ double: " + original;
    };
}
```

Nếu `input = 23.0`, `case int whole` khớp vì chuyển sang `int` không mất thông tin. Nếu `input = 23.5`, nhánh `int` không khớp và nhánh `double` nhận giá trị ban đầu. Tương tự, `switch` có thể có selector `long`, `float`, `double`, `boolean` trong phạm vi preview. Trước khi dùng, cần kiểm tra chính xác loại literal `case` tương thích với selector theo JLS.

Khái niệm liên quan:

| Khái niệm | Với reference pattern | Với primitive pattern |
|---|---|---|
| **Exhaustiveness** — tính bao phủ | Dùng `default`, pattern bao quát, sealed hierarchy... tùy loại selector. | Một pattern chuyển đổi chính xác vô điều kiện như `case double d` cho selector `double` có thể bao phủ mọi giá trị; `case int i` trên selector `double` thì không. |
| **Dominance** — nhánh bị bao phủ trước | `case Number n` đứng trước `case Integer i` khiến nhánh sau không thể tới. | `case int i` đứng trước `case byte b` trên selector `int` có thể khiến nhánh `byte` bị phủ, vì giá trị khớp `byte` cũng khớp `int`. |
| **Guards** — `when` | `case String s when s.length() > 3` thêm điều kiện cho nhánh. | `case byte b when b >= 0` kết hợp kiểm tra exact với điều kiện nghiệp vụ. |
| **Null handling** | `case null` khi selector có reference type. | Primitive selector không có `null`; nếu selector là wrapper, cần xét `null` riêng. |

**Lưu ý thay đổi phiên bản:** JDK 26 (JEP 530) đã điều chỉnh định nghĩa `unconditional exactness` và kiểm tra dominance; JDK 27 tiếp tục dùng quy tắc mới đó. Vì vậy không lấy ví dụ về thứ tự nhánh `switch` ở vòng preview JDK 24 làm bằng chứng rằng nó luôn biên dịch trên JDK 27. Trong các ví dụ thực tế, đặt nhánh cụ thể trước nhánh tổng quát và chạy kiểm thử biên dịch trên JDK đích.

### 7.3. Hai ví dụ sai cần biết

**Sai 1 — thiếu nhánh bao phủ cho selector số (preview):**

```java
static String wrong(double input) {
    return switch (input) {
        case int i -> "int: " + i;
        // LỖI: không bao phủ các double không thể chuyển chính xác sang int.
    };
}
```

Thêm `case double d -> ...` hoặc một nhánh `default` phù hợp để bao phủ những giá trị chưa được xử lý.

**Sai 2 — nhánh cụ thể đứng sau nhánh tổng quát:**

```java
static String wrongOrder(int input) {
    return switch (input) {
        case int i -> "Bất kỳ int nào";
        case byte b -> "Byte: " + b; // LỖI dominance
    };
}
```

Compiler từ chối một nhánh không thể được chọn. Sửa bằng cách đặt nhánh `case byte b` trước `case int i` khi thật sự muốn phân loại các giá trị vừa `byte`; thứ tự `case` là một phần của ngữ nghĩa.

## 8. Cách biên dịch và chạy theo đúng phiên bản

### 8.1. Mã reference pattern đã chuẩn

Với `ReferencePatternDemo.java` ở mục 3, dùng JDK hỗ trợ baseline Java 21:

```bash
java --version
javac --version
javac --release 21 ReferencePatternDemo.java
java ReferencePatternDemo
```

Không cần `--enable-preview` chỉ vì đang dùng `instanceof String s`, `case Integer i` hoặc record pattern Java 21 đã chuẩn. Nếu source dùng thêm preview độc lập khác, đánh giá cờ theo tính năng đó.

### 8.2. Mã primitive preview trong JDK 24

Chỉ khi cần nghiên cứu và duy trì preview **trên chính JDK 24**:

```bash
# Dùng java và javac thật sự thuộc JDK 24
javac --enable-preview --release 24 -Xlint:preview PrimitivePatternDemo.java
java --enable-preview PrimitivePatternDemo
```

`-Xlint:preview` cung cấp cảnh báo cụ thể về vị trí đang dùng preview; nó **không thay** `--enable-preview`. Với các mã primitive pattern khác trong bài, dùng cùng cách biên dịch nếu chạy trên JDK 24.

### 8.3. Mã primitive preview trên JDK 27 hiện hành

Khi thử nghiệm tính năng trên JDK 27:

```bash
# Dùng java và javac thật sự thuộc JDK 27
javac --enable-preview --release 27 -Xlint:preview PrimitivePatternDemo.java
java --enable-preview PrimitivePatternDemo
```

Mọi lệnh có `--release 27` yêu cầu compiler hỗ trợ release đó. Không sử dụng `javac` của JDK 27 với `--enable-preview --release 24` để kích hoạt lại preview JDK 24. Class file biên dịch với preview gắn với phiên bản JDK tương ứng; khi nâng cấp, cần **biên dịch lại và kiểm thử lại**.

## 9. Chọn cách dùng trong ứng dụng đang phát triển

| Bài toán | Hướng nên chọn nếu muốn mã ổn định | Khi nào xem xét primitive preview? |
|---|---|---|
| Nhận biết loại payload `String`, `Integer`, `record` | Reference pattern `instanceof` / `switch` đã chuẩn. | Hầu như không cần nếu chỉ phân loại loại đối tượng. |
| Xác nhận `int` có vừa `byte` không | `value >= Byte.MIN_VALUE && value <= Byte.MAX_VALUE`. | Muốn thử `value instanceof byte b` và dùng ngay biến đã xác nhận, với JDK hỗ trợ preview. |
| Xử lý `int` và `float` mà không muốn mất bit | Kiểm tra rõ tính biểu diễn chính xác, dùng kiểu phù hợp và kiểm thử giá trị biên. | Muốn dùng primitive pattern cho *testing conversion* đúng theo đặc tả, không tự cài quy tắc. |
| Tách dữ liệu từ `record` có số nguyên/số thực | Record pattern chuẩn với `var` và kiểm tra giá trị tách ra. | Muốn kiểm tra kiểu primitive khác ngay trong nested pattern. |
| Phân nhánh dữ liệu theo miền giá trị | `if/else`, guard, `switch` chuẩn tùy kiểu và phiên bản. | Muốn dùng `case byte b`, `case int i` hoặc selector `double` theo preview. |
| Thư viện công khai cần chạy nhiều baseline Java | Dùng ngôn ngữ chuẩn ở baseline thấp nhất được hỗ trợ. | Nên đặt đoạn thử nghiệm trong module/nhánh riêng, không buộc người dùng bật preview ngoài ý muốn. |

**Cách thay thế không phụ thuộc preview** cho bài toán kiểm tra miền byte:

```java
public class StableByteCheck {
    static boolean fitsByte(int value) {
        return value >= Byte.MIN_VALUE && value <= Byte.MAX_VALUE;
    }

    static void printByteIfPossible(int value) {
        if (fitsByte(value)) {
            byte small = (byte) value; // Đã bảo đảm trong miền byte
            System.out.println(small);
        }
    }
}
```

Đây là giải pháp tương thích với nhiều JDK đã hỗ trợ Java truyền thống. Với các phép chuyển số thực, đừng suy rằng `(int) (float) x == x` luôn chứng minh chuyển đổi chính xác: một cast về `int` có thể **bão hòa** khi vượt miền và che giấu mất dữ liệu. Cần kiểm thử các giá trị biên, các giá trị không biểu diễn chính xác và tuân theo JLS.

### 9.1. Không suy diễn lợi ích hiệu năng

Primitive pattern giúp **diễn đạt điều kiện an toàn chuyển kiểu**, chứ không phải lời hứa có tốc độ xử lý hay khả năng vector hóa nhanh hơn `if`/range check. Với Stream Gatherers, Class-File API, virtual threads, AOT hay thư viện mật mã hậu lượng tử của Java 24, primitive pattern chỉ có thể hỗ trợ phần logic kiểm tra/chuyển đổi giá trị nếu ứng dụng dùng tới nó; hiệu năng, độ tương thích và bảo mật của từng thành phần vẫn cần kiểm thử riêng.

## 10. Bài tập và đáp án gợi ý

**Bài 1 — Phân biệt runtime type và numeric exactness.** Cho:

```java
Object obj = Integer.valueOf(128);
int number = 128;
```

Hãy dự đoán `obj instanceof Integer i`, `obj instanceof String s` và `number instanceof byte b`. **Gợi ý:** lần lượt khớp, không khớp, không khớp. Biến `i` thuộc kiểu reference; biến `b` thuộc primitive và chỉ có giá trị khi kiểm tra thành công.

**Bài 2 — Độ chính xác của `float`.** Giải thích vì sao `16_777_216 instanceof float` (với biến `int` chứa giá trị đó) khác `16_777_217 instanceof float`. **Gợi ý:** `float` có giới hạn độ chính xác của phần trị; hai giá trị `int` liền nhau không nhất thiết đều biểu diễn được.

**Bài 3 — Tìm dominance trong `switch`.** Thử chuyển `case int original` lên trước `case byte small when ...` của `PrimitivePatternDemo`. **Gợi ý:** nhánh tổng quát có thể bao phủ nhánh đến sau; compiler từ chối thay vì âm thầm chấp nhận.

**Bài 4 — Record pattern và null.** Với `Reading(22.0)`, `Reading(22.5)`, `Reading(Double.NaN)`, xác định nhánh `Reading(int whole)` nào khớp. Sau đó thử `Reading reading = null`. **Gợi ý:** một record bằng `null` không khớp record pattern; các giá trị double không thể chuyển chính xác sang int cũng không khớp.

**Bài 5 — Migration.** Một dự án dùng JDK 24 và `case byte b` phải chuyển sang JDK 27. **Gợi ý:** tra JEP 532, dùng đúng `--enable-preview --release 27`, kiểm tra lại `dominance/exhaustiveness`, build và kiểm thử trên runtime đích. Nếu dự án không chấp nhận preview, thay bằng các kiểm tra miền giá trị và nhánh `if`/`switch` đã chuẩn.

## 11. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Lý do | Cách xử lý |
|---|---|---|
| `patterns in switch ... are a preview feature` hoặc lỗi tương tự | Primitive pattern dùng tính năng preview nhưng compiler chưa bật. | Đảm bảo dùng đúng compiler JDK 24/25/26/27, thêm `--enable-preview` và `--release` cùng phiên bản. |
| `invalid source release` / `preview language features are only supported for release ...` | Ghép preview flag của compiler bản mới với release cũ. | Dùng JDK cùng phiên bản preview muốn kiểm chứng, hoặc di chuyển nguồn sang preview mới. |
| `cannot find symbol` với biến pattern | Biến nằm ngoài phạm vi được compiler chứng minh đã gán. | Chỉ dùng sau điều kiện thành công; chú ý `&&`, `||`, `!` và flow scoping. |
| `switch` báo không exhaustive | Một số giá trị không khớp nhánh chuyển đổi exact. | Thêm nhánh bao phủ (ví dụ `case double d` cho selector `double`), kiểm tra ngữ nghĩa. |
| `case label is dominated` | Một pattern rộng đã bao phủ nhánh phía sau. | Đặt nhánh hẹp lên trước, bỏ nhánh không thể tới hoặc chỉnh thiết kế. |
| Giá trị sau cast thông thường khác trước | Chuyển kiểu mất miền, độ chính xác hoặc dấu. | Dùng kiểm tra chuyển đổi exact (preview) hoặc validation ổn định trước cast. |
| `null` gây lỗi lúc gán wrapper cho primitive | Unboxing trực tiếp một tham chiếu bằng `null`. | Kiểm tra `null` rõ ràng, đặt giá trị mặc định theo nghiệp vụ hoặc dùng kiểu phù hợp. |
| Pattern generic không xác nhận được `List<String>` | Type erasure của Java generics. | Dùng pattern có kiểu reifiable như `List<?>` và kiểm tra phần tử riêng. |

## 12. Tài liệu tham khảo chính thức

1. [OpenJDK — JEP 488: Primitive Types in Patterns, instanceof, and switch (Second Preview)](https://openjdk.org/jeps/488) — trạng thái tại Java 24.
2. [Oracle Java SE 24 — Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/24/language/primitive-types-patterns-instanceof-switch.html) — khái niệm và ví dụ của vòng Second Preview.
3. [Java SE 24 — Đặc tả bổ sung JLS của primitive patterns (Second Preview)](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html) — `testing conversion` và quy tắc kiểm tra exact ở Java 24.
4. [Oracle Java SE 27 — Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html) — trạng thái hiện hành.
5. [OpenJDK — JEP 532: Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532) — vòng preview tại Java 27.
6. [Java SE 27 — Đặc tả bổ sung JLS của primitive patterns (Fifth Preview)](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html) — exactness, dominance và các cập nhật so với JDK cũ.
7. [Oracle Java SE 27 — Type Patterns](https://docs.oracle.com/en/java/javase/27/language/type-patterns.html), [Record Patterns](https://docs.oracle.com/en/java/javase/27/language/record-patterns.html) — so sánh reference/primitive và record components.
8. [Oracle Java SE 27 — Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/27/language/safe-casting-instanceof-switch.html), [Pattern Matching with switch](https://docs.oracle.com/en/java/javase/27/language/pattern-matching-switch.html) — ví dụ kiểm tra exact/dominance.
9. [Oracle Java SE 27 — Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — lịch sử JEP 455 → 488 → 507 → 530 → 532.
10. [Oracle Java SE 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — cách biên dịch/chạy preview đúng phiên bản.

> **Phạm vi khuyến nghị:** Khi xây dựng ứng dụng lâu dài, dùng reference type patterns đã chuẩn ở Java 16/21 và các phép kiểm tra số rõ ràng nếu cần hỗ trợ nhiều JDK. Primitive type patterns vẫn đáng thử nghiệm, nhưng tại thời điểm cập nhật **chưa phải tính năng ngôn ngữ ổn định ở Java 27**; cần quản lý phụ thuộc preview, kiểm thử edge cases và chuẩn bị khả năng thay đổi cú pháp/quy tắc ở các bản tương lai.
