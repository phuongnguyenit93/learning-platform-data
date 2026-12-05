# Chuyển đổi kiểu trong biểu thức điều kiện ba ngôi

## 1. Vì sao chủ đề này quan trọng?

Toán tử điều kiện ba ngôi `? :` giúp lựa chọn một trong hai giá trị dựa trên điều kiện `boolean`. Tuy nhiên, trong Java, kết quả của biểu thức **không đơn giản có kiểu của nhánh được chọn lúc chạy**. Trình biên dịch phải xác định kiểu của **toàn bộ biểu thức** từ cả hai nhánh trước khi biết nhánh nào được thực thi. Quá trình đó có thể kéo theo:

- **Boxing**: chuyển từ kiểu nguyên thủy sang lớp bao, ví dụ `int` → `Integer`.
- **Unboxing**: chuyển từ lớp bao sang kiểu nguyên thủy, ví dụ `Integer` → `int`.
- **Numeric promotion**: chuyển số về kiểu chung, ví dụ `int` và `long` → `long`.
- **Chuyển đổi theo kiểu đích**: trong một số biểu thức tham chiếu, kiểu của biến nhận hoặc tham số phương thức ảnh hưởng đến cách kiểm tra kiểu.

Các quy tắc boxing/unboxing xuất hiện từ Java 5 vẫn được sử dụng trong Java hiện đại, đặc biệt khi làm việc với `Integer`, `Long`, `Boolean`, dữ liệu nullable, collections, API trả về wrapper và code có nhiều nhánh điều kiện. Hiểu quy tắc này giúp tránh `NullPointerException` (NPE), kiểu kết quả bất ngờ và lỗi biên dịch.

**Sau bài này, bạn cần làm được:** xác định kiểu của một biểu thức `condition ? a : b`, dự đoán chỗ boxing/unboxing xảy ra, giải thích vì sao nhánh chứa `null` có thể làm chương trình lỗi, và viết lựa chọn giá trị an toàn khi có dữ liệu tùy chọn.

## 2. Cú pháp, thứ tự thực thi và bước xác định kiểu

```java
ResultType result = condition ? valueWhenTrue : valueWhenFalse;
```

1. `condition` phải có kiểu `boolean` hoặc `Boolean`. Nếu là `Boolean`, Java unbox để kiểm tra điều kiện; `condition == null` sẽ gây NPE.
2. Trình biên dịch dùng **kiểu của cả `valueWhenTrue` và `valueWhenFalse`** để xác định kiểu biểu thức `?:` theo các quy tắc ở phần sau.
3. Lúc chạy, Java **chỉ đánh giá nhánh được chọn**, sau đó chuyển giá trị nhánh này về kiểu đã xác định nếu cần. Nhánh còn lại không chạy.
4. Nếu giá trị được gán vào biến hoặc truyền cho phương thức, có thể xảy ra **một chuyển đổi bổ sung** theo kiểu đích.

```java
boolean chooseFirst = true;
Integer missing = null;

int value = chooseFirst ? 42 : missing; // 42: nhánh missing không chạy
// Nếu chooseFirst = false, việc unbox missing thành int gây NPE.
```

Hai nhánh được **phân tích kiểu ở thời điểm biên dịch**, nhưng chỉ một nhánh được **đánh giá giá trị ở thời điểm chạy**. Không nên nhầm hai giai đoạn này.

> Nguyên tắc quan trọng: **kiểu khai báo của biến nhận không tự làm cho biểu thức số học ba ngôi trở thành kiểu wrapper**. Ví dụ `Integer answer = flag ? boxed : 0;` vẫn có biểu thức ba ngôi kiểu `int`, rồi mới boxing để gán vào `Integer`.

## 3. Ba nhóm biểu thức điều kiện

Theo [Java Language Specification (JLS), mục 15.25](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.25), có ba nhóm: **boolean conditional**, **numeric conditional** và **reference conditional**. Nhóm biểu thức được xác định trước, sau đó mới áp dụng quy tắc kiểu tương ứng.

### 3.1. Hai nhánh đều là `boolean` hoặc `Boolean`

Nếu **cả hai nhánh đều là `Boolean`**, biểu thức có kiểu `Boolean`. Các trường hợp boolean còn lại (ví dụ `boolean` kết hợp `Boolean`) có kiểu nguyên thủy `boolean`.

```java
boolean flag = true;
Boolean uncertain = null;

Boolean a = flag ? Boolean.TRUE : uncertain; // Kiểu biểu thức: Boolean
boolean b = flag ? true : uncertain;         // Kiểu biểu thức: boolean
```

Trong ví dụ, `a` nhận `Boolean.TRUE`, `b` nhận `true`. Nếu `flag` là `false`, biểu thức tạo `b` sẽ cố unbox `uncertain` đang `null` và ném NPE. Với `a`, nhánh `uncertain` giữ nguyên tham chiếu `null` nếu được chọn, vì hai nhánh đều là `Boolean`; chỉ khi sau đó dùng `a` ở nơi cần `boolean` mới có nguy cơ NPE.

Đặc biệt, điều kiện cũng có thể là wrapper:

```java
Boolean enabled = null;
// int port = enabled ? 8080 : 9090; // NPE: unbox ngay tại điều kiện

int port = Boolean.TRUE.equals(enabled) ? 8080 : 9090; // 9090, an toàn với null
```

`Boolean.TRUE.equals(enabled)` chỉ trả về `true` khi `enabled` là `Boolean.TRUE`. Cách viết này phù hợp khi quy ước nghiệp vụ coi `null` như `false`; nếu `null` có ý nghĩa riêng, cần xử lý tường minh.

### 3.2. Hai nhánh là biểu thức số: số nguyên thủy và wrapper số

Khi hai nhánh đều là biểu thức số (bao gồm `Byte`, `Short`, `Character`, `Integer`, `Long`, `Float`, `Double`), toàn bộ `?:` là một **numeric conditional expression**. Kiểu kết quả được xác định theo quy tắc riêng, thường kéo theo unboxing và nâng kiểu số. Đây là nguồn gây bất ngờ phổ biến.

Các quy tắc cần nhớ, theo thứ tự áp dụng:

1. **Cùng kiểu:** kết quả giữ kiểu đó. `Integer`/`Integer` cho `Integer`; `long`/`long` cho `long`.
2. **Nguyên thủy và wrapper tương ứng:** kết quả là **kiểu nguyên thủy**. `int`/`Integer` cho `int`, `long`/`Long` cho `long`.
3. **`byte`/`Byte` kết hợp `short`/`Short`:** kết quả là `short`.
4. **Ngoại lệ với hằng số `int`:** nếu một nhánh là `byte`, `short`, `char` (hoặc wrapper tương ứng), nhánh kia là **constant expression** kiểu `int` có giá trị nằm trong miền biểu diễn của kiểu nhỏ, kết quả có thể giữ kiểu nhỏ **nguyên thủy**. Nếu hằng không vừa, áp dụng nâng kiểu số thông thường.
5. **Các trường hợp số còn lại:** dùng numeric promotion. Ví dụ `int` với `long` → `long`; `Integer` với `Double` → `double` sau unboxing.

| Hai nhánh của `?:` | Kiểu của biểu thức `?:` | Điểm cần chú ý |
| --- | --- | --- |
| `int` và `Integer` | `int` | Nhánh `Integer` phải unbox nếu được chọn |
| `Integer` và `Integer` | `Integer` | Có thể giữ giá trị `null` |
| `boolean` và `Boolean` | `boolean` | Nhánh `Boolean` có thể gây NPE |
| `Boolean` và `Boolean` | `Boolean` | Giữ tham chiếu, kể cả `null` |
| `int` và `long` | `long` | Nhánh `int` được mở rộng thành `long` |
| `Integer` và `Long` | `long` | Unbox cả hai kiểu theo đường số học |
| `byte` và hằng `int` bằng `100` | `byte` | `100` nằm trong miền `byte` |
| `byte` và hằng `int` bằng `200` | `int` | `200` nằm ngoài miền `byte` |
| `Byte` và hằng `int` bằng `10` | `byte` | Có thể cần unbox `Byte` |
| `byte` và `short` | `short` | Quy tắc riêng cho hai kiểu nhỏ |

Ví dụ phân tích nâng kiểu:

```java
boolean flag = true;
Integer quantity = Integer.valueOf(12);
Long total = Long.valueOf(30L);

int x = flag ? quantity : 0;      // int: Integer → int khi flag = true
long y = flag ? quantity : total; // long: unbox, rồi nâng int → long nếu cần
double z = flag ? 1 : 2.5;        // double: nhánh 1 thành 1.0
```

Ở dòng `y`, việc khai báo biến là `long` phù hợp với kiểu biểu thức đã được xác định là `long`. Nếu thay `quantity` bằng `null` và chọn nhánh đó, NPE xảy ra khi unbox; gán kết quả vào `Long`, `Number` hoặc `Object` cũng không tránh được lỗi này.

**Ngoại lệ hằng số `int` và bẫy khác nhau giữa hằng, biến:**

```java
boolean flag = true;
byte small = 7;
int ordinary = 100;

byte a = flag ? small : 100; // Hợp lệ: biểu thức có kiểu byte
int b = flag ? small : ordinary; // Biểu thức có kiểu int, dù ordinary == 100

// byte c = flag ? small : ordinary;
// Lỗi biên dịch: biểu thức int không tự thu hẹp về byte.

int d = flag ? small : 200; // int: 200 vượt miền byte
```

`ordinary` là biến, không phải **hằng biểu thức** kiểu `int`; vì vậy không được áp dụng ngoại lệ dành cho constant expression. `final int constant = 100;` với bộ khởi tạo là biểu thức hằng thì có thể thỏa điều kiện này.

### 3.3. Có nhánh tham chiếu không thuộc hai nhóm trên

Nếu không phải boolean conditional hoặc numeric conditional, đây là **reference conditional expression**. Những trường hợp thường gặp là `null`, `String`, đối tượng bất kỳ, hoặc một nhánh số kết hợp một nhánh không phải số.

```java
boolean flag = true;

Integer nullable = flag ? null : 5;            // Có thể nhận null
String label = flag ? "active" : null;          // Kiểu String
Object mixed = flag ? Integer.valueOf(5) : "x"; // Giữ Integer hoặc String
```

`nullable` ở ví dụ trên có thể nhận `null` mà không ném NPE vì nhánh `null` đi cùng nhánh `int` trong một biểu thức **tham chiếu** tương thích với kiểu đích `Integer` (có boxing khi cần), không hình thành cặp số `int`/`Integer` buộc unbox.

Trong Java hiện đại, reference conditional expression có thể là **poly expression** khi nằm trong phép gán hoặc đối số lời gọi phương thức: hai nhánh được kiểm tra với **kiểu đích**. Ngoài các ngữ cảnh đó, nó là **standalone expression** và kiểu được suy ra từ các nhánh, qua quy tắc kiểu tham chiếu chung (`lub`, least upper bound) khi cần. Cơ chế target typing của reference conditional đã được cải thiện từ Java 8 và vẫn được áp dụng; không nên áp quy tắc này cho numeric conditional.

```java
import java.util.Collections;
import java.util.List;

// Trong ngữ cảnh Java 8 trở lên:
List<String> names = flag
    ? Collections.emptyList()
    : Collections.singletonList("Lan");
```

Ở đây, kiểu đích `List<String>` giúp suy luận kiểu phần tử cho hai nhánh. Cần phân biệt kiến thức nền boxing/unboxing được đưa vào từ Java 5 với cơ chế suy luận kiểu tham chiếu đã phát triển ở những phiên bản Java sau.

## 4. Những tình huống dễ gây `NullPointerException`

### Tình huống A: Gán vào `Integer` vẫn bị unbox trước

```java
boolean useRemote = true;
Integer remoteCount = null;

// Integer count = useRemote ? remoteCount : 0;
// NPE nếu useRemote == true.
```

Phân tích theo đúng thứ tự:

1. `remoteCount` có kiểu `Integer`; `0` có kiểu `int`.
2. Vì đây là hai biểu thức số và là cặp wrapper/nguyên thủy, kiểu `?:` là **`int`**.
3. Khi `useRemote == true`, Java chọn `remoteCount` rồi **unbox `null` sang `int`**, gây NPE.
4. Thao tác boxing từ `int` về `Integer` để gán **chưa kịp xảy ra**.

Nếu muốn giữ sự vắng mặt dưới dạng `null`, hãy giữ cả hai nhánh ở ngữ nghĩa tham chiếu:

```java
Integer count = useRemote ? remoteCount : null; // Có thể nhận null, không unbox
```

Nếu `null` có nghĩa là dùng giá trị mặc định, hãy xử lý rõ ý định:

```java
int count = useRemote && remoteCount != null
        ? remoteCount.intValue()
        : 0;
```

### Tình huống B: `null` literal và `(Integer) null` khác nhau

```java
boolean chooseNull = true;

Integer safeNullable = chooseNull ? null : 5;           // null, hợp lệ
// Integer throwsNpe = chooseNull ? (Integer) null : 5; // NPE
```

`null` literal không có kiểu `Integer`; biểu thức đầu thuộc nhóm tham chiếu. Ngược lại, phép ép `(Integer) null` có kiểu `Integer`, kết hợp với `5` (`int`) tạo **biểu thức số kiểu `int`**. Khi nhánh đầu được chọn, JVM cố unbox `null` và ném NPE. Thêm cast để "làm rõ kiểu" có thể **thay đổi hoàn toàn ngữ nghĩa**.

### Tình huống C: Hai wrapper khác loại khiến kết quả biến thành wrapper thứ ba

```java
boolean chooseInteger = true;

Object value = chooseInteger
        ? Integer.valueOf(7)
        : Long.valueOf(8L);

System.out.println(value.getClass().getSimpleName()); // Long
System.out.println(value);                            // 7
```

`Integer` và `Long` là hai toán hạng số, nên Java unbox rồi nâng kiểu lên `long`. Vì biến đích là `Object`, giá trị `long` được boxing thành `Long`. Kể cả khi chọn nhánh `Integer`, kết quả lưu trong `Object` vẫn là **`Long`**. Không nên dựa vào lớp runtime của nhánh gốc để dự đoán lớp runtime của kết quả.

Đối chiếu với trường hợp một nhánh là chuỗi:

```java
Object result = chooseInteger
        ? Integer.valueOf(7)
        : "không có số";

System.out.println(result.getClass().getSimpleName()); // Integer
```

Ở đây là biểu thức **tham chiếu**, nên khi chọn nhánh số, đối tượng `Integer` được giữ lại.

### Tình huống D: Unbox tại điều kiện, kể cả khi các nhánh đều an toàn

```java
Boolean isPremium = null;

// int fee = isPremium ? 0 : 100; // NPE ở chính isPremium
int fee = Boolean.TRUE.equals(isPremium) ? 0 : 100;
```

Đừng chỉ kiểm tra `null` của hai nhánh giá trị; kiểm tra cả điều kiện nếu đó là `Boolean` có thể null.

## 5. Ví dụ tổng hợp có thể tự chạy

Đoạn sau chỉ dùng cú pháp và API thông dụng, tránh constructor wrapper không cần thiết, đồng thời minh họa các đường chuyển đổi quan trọng. Mỗi dòng bình luận giải thích kết quả kỳ vọng.

```java
public final class ConditionalConversionDemo {
    public static void main(String[] args) {
        boolean chooseFirst = true;

        Integer missing = null;
        Integer nullable = chooseFirst ? null : 5;
        System.out.println(nullable == null); // true

        int lazy = chooseFirst ? 42 : missing;
        System.out.println(lazy); // 42; không động đến missing

        Integer boxed = Integer.valueOf(7);
        int primitive = chooseFirst ? boxed : 0;
        System.out.println(primitive); // 7

        Object promoted = chooseFirst
                ? Integer.valueOf(7)
                : Long.valueOf(9L);
        System.out.println(promoted.getClass().getSimpleName()); // Long
        System.out.println(promoted); // 7

        Boolean unknown = null;
        boolean enabled = Boolean.TRUE.equals(unknown);
        System.out.println(enabled ? "on" : "off"); // off

        byte small = 4;
        byte narrowed = chooseFirst ? small : 100;
        System.out.println(narrowed); // 4
    }
}
```

Lưu thành `ConditionalConversionDemo.java`, biên dịch với `javac ConditionalConversionDemo.java` rồi chạy `java ConditionalConversionDemo` trong môi trường Java phù hợp. Để tự quan sát NPE, có thể đổi `chooseFirst` thành `false` ở dòng tạo `lazy`; khi đó `missing` được chọn và bị unbox. **Chỉ thực hiện thay đổi này khi chủ động kiểm tra lỗi.**

## 6. Cách đọc nhanh một biểu thức `?:` khi review code

Khi gặp biểu thức có `Integer`, `Long`, `Boolean` hoặc `null`, hãy lần lượt trả lời:

1. **Kiểu điều kiện là gì?** Nếu là `Boolean`, có bảo đảm không `null` không?
2. **Hai nhánh thuộc nhóm nào?** Cả hai boolean, cả hai số (kể cả wrapper số), hay nhóm tham chiếu?
3. **Kiểu của chính `?:` là gì?** Áp dụng bảng kiểu và trường hợp hằng số nhỏ. Đừng nhìn kiểu biến bên trái rồi đoán.
4. **Nhánh được chọn có phải unbox không?** Nếu có, wrapper có thể `null` không?
5. **Có chuyển đổi tiếp khi gán/truyền tham số không?** Ví dụ `long` → `Long` → `Object`, hoặc `Boolean` → `boolean`.
6. **Có cần viết `if` rõ ràng không?** Với nhiều nhánh, nullable và logic nghiệp vụ, vài dòng `if` thường giúp người đọc thấy chính xác nơi xử lý `null`.

Ví dụ thực tế: dịch vụ nhận giới hạn số yêu cầu tùy chọn từ cấu hình. `null` nghĩa là không cung cấp giới hạn riêng và cần dùng mặc định:

```java
public static int resolveLimit(Boolean overrideEnabled,
                               Integer configuredLimit,
                               int defaultLimit) {
    if (!Boolean.TRUE.equals(overrideEnabled)) {
        return defaultLimit;
    }
    if (configuredLimit == null) {
        return defaultLimit;
    }
    return configuredLimit.intValue();
}
```

Cách viết trên làm rõ quy ước `null` ngay trong code. Nếu mục tiêu là giữ giá trị vắng mặt để truyền tiếp vào API dùng wrapper, hãy trả về `Integer` và giữ `null` ở nhánh tham chiếu thay vì unbox sớm.

## 7. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
| --- | --- |
| "Chọn nhánh `Integer` thì kết quả luôn là `Integer`." | Nếu nhánh còn lại là `int`, biểu thức số có kiểu `int`. |
| "Biến nhận là `Object` nên không thể unbox." | Biểu thức số được xử lý trước; `Integer`/`Long` có thể thành `long` rồi mới boxing thành `Long`. |
| "Nhánh kia không chạy nên không ảnh hưởng." | Nó không được đánh giá lúc chạy nhưng kiểu của nó vẫn ảnh hưởng đến kiểu biểu thức lúc biên dịch. |
| "`null` luôn an toàn vì `?:` chỉ chọn một nhánh." | `null` gây NPE nếu phải unbox ở điều kiện, nhánh được chọn hoặc phép gán sau đó. |
| "Ép `(Integer) null` tương đương với `null`." | Phép ép có thể biến biểu thức tham chiếu thành biểu thức số và phát sinh unboxing. |
| "Hai số với giá trị nhỏ luôn cho kiểu nhỏ." | Ngoại lệ kiểu nhỏ chỉ áp dụng cho các trường hợp hằng biểu thức `int` thỏa quy tắc; biến `int` thông thường không đủ điều kiện. |

Không cần tránh toán tử `?:` hoàn toàn: nó phù hợp cho lựa chọn đơn giản, hai nhánh rõ kiểu và không có giá trị nullable bất ngờ. Với dữ liệu nullable, xử lý lỗi hoặc nhiều chuyển đổi kiểu, ưu tiên biểu đạt rõ ý định hơn rút ngắn số dòng.

## 8. Tự kiểm tra hiểu biết

Hãy dự đoán **kiểu của biểu thức**, **giá trị**, và **khả năng NPE** trước khi xem lời giải:

```java
boolean yes = true;
Integer maybe = null;

// A
Integer a = yes ? null : 10;

// B
// Integer b = yes ? maybe : 10;

// C
Object c = yes ? Integer.valueOf(1) : Double.valueOf(2.0);

// D
boolean d = yes ? true : Boolean.FALSE;

// E
byte k = 10;
byte e = yes ? k : 100;
```

**Lời giải:**

- **A:** reference conditional, tương thích `Integer`; `a == null`, không NPE trong phép gán.
- **B:** numeric conditional kiểu `int` do `Integer` kết hợp `int`; nếu chạy sẽ NPE khi chọn `maybe == null`, dù biến nhận là `Integer`.
- **C:** numeric conditional kiểu `double` do unboxing và numeric promotion; khi gán cho `Object`, boxing thành `Double`, giá trị `1.0`.
- **D:** boolean conditional kiểu `boolean`; kết quả `true`. Nhánh `Boolean.FALSE` chỉ cần unbox nếu được chọn.
- **E:** numeric conditional kiểu `byte` do hằng `100` nằm trong miền `byte`; kết quả `10`.

## 9. Tài liệu chuẩn để tra cứu

- [JLS §15.25 — Conditional Operator `? :`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.25): quy tắc phân loại biểu thức boolean, numeric, reference; bảng xác định kiểu và thứ tự đánh giá.
- [JLS §5.1.7 — Boxing Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.7): quy tắc chuyển kiểu nguyên thủy sang wrapper.
- [JLS §5.1.8 — Unboxing Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.8): quy tắc unbox wrapper, bao gồm NPE khi tham chiếu là `null`.
- [JLS §5.6 — Numeric Contexts](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.6): quy tắc nâng kiểu số.

Các liên kết trên sử dụng bản JLS Java SE 25 để tra cứu một phiên bản đặc tả ổn định. Nội dung trọng tâm là hành vi Java vẫn đang áp dụng, kể cả khi lập trình với các JDK mới hơn.
