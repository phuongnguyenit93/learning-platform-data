# and, or, negate và đánh giá ngắn mạch trên điều kiện

Trong Java, một quy tắc nghiệp vụ thường gồm nhiều điều kiện: “khách hàng **đủ tuổi và đã xác minh**”, “đơn hàng **được miễn phí vận chuyển hoặc có mã ưu đãi**”, “chuỗi **không rỗng**” hoặc “sản phẩm **còn hàng và được phép bán**”. Viết tất cả điều kiện trong một biểu thức `if` có thể đủ cho trường hợp nhỏ. Nhưng khi cần **truyền quy tắc như một giá trị**, kết hợp lại theo nhiều cách hoặc dùng với `Stream`, Java cung cấp giao diện hàm **`Predicate<T>`**.

Ba thao tác mặc định quan trọng của `Predicate<T>` là **`and`**, **`or`** và **`negate`**. Chúng tạo các predicate mới từ predicate đã có, tương ứng với **và**, **hoặc**, **phủ định** trong logic Boolean. `and` và `or` còn có **đánh giá ngắn mạch** (*short-circuit evaluation*): predicate bên phải không nhất thiết được chạy.

Bài thuộc chương **Giao diện hàm Java** của module **FUNCTIONAL_PROGRAMMING**. Chủ đề kết nối các khái niệm hàm bậc cao, hợp thành, hàm thuần, dữ liệu bất biến, lazy evaluation và cách suy luận về tác dụng phụ. Ta sẽ đi từ quy tắc Java chuẩn đến ví dụ lọc dữ liệu, kiểm tra hợp lệ và những đánh đổi khi dùng `Predicate` trong thiết kế phần mềm.

**Phạm vi phiên bản:** `java.util.function.Predicate` và ba phương thức `and`, `or`, `negate` có từ **Java 8**. Phương thức tĩnh **`Predicate.not`** và `String.isBlank()` có từ **Java 11**; các đoạn dùng chúng được ghi rõ. Code thể hiện cách tổ chức phổ biến trong Java; phần giải thích luật đại số giả định các predicate **thuần, trả về bình thường** trên miền dữ liệu đang xét.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nêu chữ ký của `Predicate<T>` và phân biệt nó với `Function<T,R>` và `Consumer<T>`.
2. Viết và hợp thành điều kiện bằng `and`, `or`, `negate`, kể cả khi dùng method reference.
3. Dự đoán chính xác **thứ tự chạy** và trường hợp **bỏ qua predicate bên phải**.
4. Phân biệt **dựng predicate** với **thực thi predicate**, tránh nhầm với lazy evaluation của toàn bộ chương trình.
5. Đặt điều kiện bảo vệ `null` và những phép kiểm tra có tiền điều kiện theo **thứ tự an toàn**.
6. Hiểu luật De Morgan, tính kết hợp và giới hạn của phép biến đổi khi điều kiện có tác dụng phụ.
7. Dùng predicate trong `Stream.filter`, `anyMatch`, `allMatch`, `noneMatch` mà không suy luận sai về thời điểm đánh giá.
8. Chọn `Predicate<T>`, `BiPredicate<T,U>` hoặc predicate cho kiểu nguyên thủy khi phù hợp; viết kiểm thử minh bạch cho các trường hợp biên.

## 1. `Predicate<T>`: hàm nhận `T`, trả `boolean`

`Predicate<T>` là một **functional interface** trong gói `java.util.function`. Phương thức trừu tượng chức năng của nó là:

```java
boolean test(T value);
```

Ở mức khái niệm:

\[
Predicate<T> \approx T \rightarrow boolean
\]

Một giá trị `Predicate<String>` đại diện cho **một phép kiểm tra** nhận `String` rồi trả `true` hoặc `false`.

```java
import java.util.function.Predicate;

class BasicPredicate {
    static void demo() {
        Predicate<String> longEnough = text -> text.length() >= 5;

        System.out.println(longEnough.test("Java"));     // false
        System.out.println(longEnough.test("Lambda"));   // true
    }
}
```

`longEnough` có thể được **truyền vào hàm khác**:

```java
import java.util.function.Predicate;

class Check {
    static <T> boolean passes(T value, Predicate<T> rule) {
        return rule.test(value);
    }

    static void demo() {
        boolean result = passes(18, age -> age >= 18);
        System.out.println(result); // true
    }
}
```

Đây là cách dùng **hàm bậc cao**: `passes` nhận một hàm làm tham số. Bản thân việc có kiểu `Predicate` không chứng minh điều kiện thuần; lambda vẫn có thể đọc thời gian, sửa biến ngoài hoặc gọi API.

### Vì sao `Predicate` là functional interface dù có nhiều phương thức?

Ngoài `test`, `Predicate` còn có các phương thức `default` như `and`, `or`, `negate` và phương thức `static` như `isEqual`. Chúng **không phải** các phương thức trừu tượng bổ sung bắt buộc người cài đặt định nghĩa, nên giao diện vẫn có một SAM thích hợp cho lambda.

| Thành phần | Kiểu khái niệm | Vai trò |
| --- | --- | --- |
| `test` | `T → boolean` | Kiểm tra giá trị |
| `and` | `Predicate<T> → Predicate<T>` | Tạo điều kiện **và** |
| `or` | `Predicate<T> → Predicate<T>` | Tạo điều kiện **hoặc** |
| `negate` | `() → Predicate<T>` | Tạo điều kiện phủ định |
| `isEqual` | `Object → Predicate<T>` | Tạo predicate so sánh bằng theo quy tắc Java |
| `not` (Java 11+) | `Predicate<T> → Predicate<T>` | Phủ định theo dạng phương thức tĩnh |

Đừng hiểu `and` và `or` là toán tử Boolean trên **hai giá trị đã có**. Chúng là phương thức **tạo một predicate mới**, predicate ấy sẽ kiểm tra hai phép thử khi được gọi với dữ liệu.

## 2. `and`: cả hai điều kiện phải đúng

Giả sử khách hàng đủ điều kiện mua sản phẩm hạn chế khi **đủ 18 tuổi** và **đã xác minh tài khoản**.

```java
import java.util.function.Predicate;

class Customer {
    final int age;
    final boolean verified;

    Customer(int age, boolean verified) {
        this.age = age;
        this.verified = verified;
    }
}

class AndExample {
    static void demo() {
        Predicate<Customer> adult = customer -> customer.age >= 18;
        Predicate<Customer> verified = customer -> customer.verified;

        Predicate<Customer> eligible = adult.and(verified);

        System.out.println(
            eligible.test(new Customer(20, true))
        ); // true

        System.out.println(
            eligible.test(new Customer(16, true))
        ); // false
    }
}
```

Khi gọi:

```java
eligible.test(customer);
```

ta có thể hình dung theo ý nghĩa Boolean:

```java
adult.test(customer) && verified.test(customer)
```

Nhưng điều quan trọng là **thứ tự chạy**:

1. Chạy `adult.test(customer)` trước.
2. Nếu nhận `false`, trả `false` ngay, **không chạy `verified`**.
3. Chỉ khi `adult` trả `true`, chạy `verified.test(customer)`.
4. Kết quả cuối là `true` khi **cả hai** trả `true`.

Công thức:

\[
(p \land q)(x)=p(x)\land q(x)
\]

với phép `∧` được hiện thực trong Java theo kiểu **ngắn mạch**.

### Nối ba điều kiện hoặc nhiều hơn

```java
Predicate<Customer> adult = c -> c.age >= 18;
Predicate<Customer> verified = c -> c.verified;
Predicate<Customer> reasonableAge = c -> c.age <= 120;

Predicate<Customer> allowed =
    adult.and(verified).and(reasonableAge);
```

Mỗi lời gọi `and` tạo một predicate ghép; không kiểm tra khách hàng ngay khi dựng. Khi gọi `allowed.test(c)`, các phép thử được thực hiện theo thứ tự phụ thuộc của chuỗi cho tới khi có một giá trị `false`.

**Đánh đổi thiết kế:** thứ tự điều kiện có thể ảnh hưởng chi phí và độ an toàn. Một phép kiểm tra dữ liệu **rẻ, không có hiệu ứng, và có khả năng loại nhanh** thường có thể đặt trước các phép kiểm tra đắt; nhưng không được đổi thứ tự nếu một điều kiện cần tiền điều kiện từ điều kiện trước hoặc có hiệu ứng cần bảo toàn.

## 3. `or`: chỉ cần một điều kiện đúng

Giả sử một mặt hàng được miễn phí vận chuyển khi **đơn hàng vượt ngưỡng** hoặc **khách hàng có quyền ưu đãi**.

```java
import java.util.function.Predicate;

class Shipping {
    static final class Order {
        final int totalCents;
        final boolean vip;

        Order(int totalCents, boolean vip) {
            this.totalCents = totalCents;
            this.vip = vip;
        }
    }

    static void demo() {
        Predicate<Order> overThreshold =
            order -> order.totalCents >= 50000;

        Predicate<Order> vipCustomer =
            order -> order.vip;

        Predicate<Order> freeShipping =
            overThreshold.or(vipCustomer);

        System.out.println(
            freeShipping.test(new Order(60000, false))
        ); // true

        System.out.println(
            freeShipping.test(new Order(10000, true))
        ); // true

        System.out.println(
            freeShipping.test(new Order(10000, false))
        ); // false
    }
}
```

Tương đương về giá trị Boolean với:

```java
overThreshold.test(order) || vipCustomer.test(order)
```

Quy tắc:

1. Chạy predicate bên trái.
2. Nếu bên trái trả **`true`**, kết quả `or` đã biết là `true`; **bỏ qua bên phải**.
3. Nếu bên trái trả **`false`**, mới thử predicate bên phải.
4. Chỉ khi **cả hai** trả `false` thì kết quả cuối là `false`.

Công thức:

\[
(p \lor q)(x)=p(x)\lor q(x)
\]

**Lưu ý về ý nghĩa nghiệp vụ:** “VIP hoặc đơn đủ lớn” là chính sách minh họa. Trong hệ thống thật, điều kiện miễn phí vận chuyển có thể còn phụ thuộc địa chỉ, loại hàng, thời gian, chính sách ngân sách. Chúng cần được đưa vào đầu vào và mô hình phù hợp thay vì giấu trong biến toàn cục.

## 4. `negate`: phủ định một điều kiện

`negate()` tạo predicate có kết quả **đối nghịch** với predicate gốc.

```java
import java.util.function.Predicate;

class NegateExample {
    static void demo() {
        Predicate<Integer> positive = value -> value > 0;
        Predicate<Integer> notPositive = positive.negate();

        System.out.println(notPositive.test(10)); // false
        System.out.println(notPositive.test(0));  // true
        System.out.println(notPositive.test(-3)); // true
    }
}
```

Về mặt logic:

\[
(\neg p)(x)=\neg(p(x))
\]

`negate` **không chỉ đảo tên gọi** của biến. Nó thực sự chạy `p.test(x)` **một lần** khi được gọi, sau đó đảo Boolean trả về:

```java
Predicate<String> empty = String::isEmpty;
Predicate<String> nonEmpty = empty.negate();
```

Ở đây `nonEmpty` có nghĩa “không rỗng”, không đồng nghĩa “khác `null`” hoặc “không chỉ chứa khoảng trắng”. `String::isEmpty` yêu cầu receiver là chuỗi hợp lệ; nếu gọi `nonEmpty.test(null)`, vẫn có nguy cơ `NullPointerException`.

### Viết điều kiện phủ định dễ hiểu

```java
Predicate<Integer> adult = age -> age >= 18;
Predicate<Integer> minor = adult.negate();
```

Với miền là tuổi hợp lệ, `minor` kiểm tra `age < 18`. Nhưng nếu miền cho phép `-10`, `minor.test(-10)` cũng trả `true`. **Đảo Boolean không tự bổ sung kiểm tra tính hợp lệ của dữ liệu**.

Nên đặt tên và phân chia quy tắc rõ ràng: “tuổi nhỏ hơn 18” khác với “dữ liệu tuổi hợp lệ và chưa đủ tuổi”. Hai ý nghĩa có thể cần các điều kiện riêng.

## 5. Bảng chân trị và quy tắc ngắn mạch

Cho hai predicate `p`, `q` nhận cùng một giá trị `x` và trả kết quả Boolean bình thường.

| `p(x)` | `q(x)` (nếu được thử) | `p.and(q)` | `p.or(q)` | `p.negate()` |
| --- | --- | --- | --- | --- |
| `false` | `false` | `false` | `false` | `true` |
| `false` | `true` | `false` | `true` | `true` |
| `true` | `false` | `false` | `true` | `false` |
| `true` | `true` | `true` | `true` | `false` |

Bảng trình bày **giá trị logic** khi biết cả hai kết quả. Nhưng trong lần chạy thật, Java không nhất thiết gọi `q` ở cả bốn hàng:

| Kết quả `p(x)` | `p.and(q)` có gọi `q`? | `p.or(q)` có gọi `q`? |
| --- | --- | --- |
| `false` | **Không** | **Có** |
| `true` | **Có** | **Không** |

Với `negate`, không có predicate thứ hai; phương thức mới chỉ đảo kết quả của `p.test(x)`, nên bản thân `negate` **không tạo một nhánh ngắn mạch bổ sung**.

Sơ đồ cho `and`:

```mermaid
flowchart TD
    A["Gọi p.and(q).test(x)"] --> B["p.test(x)"]
    B --> C{"p trả true?"}
    C -->|Không| D["Kết quả false; bỏ qua q"]
    C -->|Có| E["q.test(x)"]
    E --> F["Trả kết quả của q"]
```

Sơ đồ cho `or`:

```mermaid
flowchart TD
    A["Gọi p.or(q).test(x)"] --> B["p.test(x)"]
    B --> C{"p trả true?"}
    C -->|Có| D["Kết quả true; bỏ qua q"]
    C -->|Không| E["q.test(x)"]
    E --> F["Trả kết quả của q"]
```

**Đây là bảo đảm thứ tự đánh giá của các phương thức `Predicate` chuẩn**, không chỉ là một giả định để tối ưu hóa. Trong đoạn kiểm thử có tác dụng phụ quan sát được, ta có thể xác minh không gọi `q` ở nhánh bị bỏ qua.

## 6. Vì sao `and` và `or` khác `&` và `|` trên Boolean?

Trong Java, **`&&` và `||`** là toán tử Boolean có đánh giá ngắn mạch. **`&` và `|`** cũng được dùng với các toán hạng Boolean, nhưng **đánh giá cả hai phía** (ngoài ra còn có chức năng bitwise với kiểu số nguyên).

```java
class Operators {
    static boolean leftFalse() {
        System.out.println("left");
        return false;
    }

    static boolean right() {
        System.out.println("right");
        return true;
    }

    static void demo() {
        boolean a = leftFalse() && right();
        // In "left"; không in "right".

        boolean b = leftFalse() & right();
        // In cả "left" và "right".
    }
}
```

Với `or`:

```java
class OrOperators {
    static boolean leftTrue() {
        System.out.println("left");
        return true;
    }

    static boolean right() {
        System.out.println("right");
        return false;
    }

    static void demo() {
        boolean a = leftTrue() || right();
        // Chỉ in "left".

        boolean b = leftTrue() | right();
        // In cả "left" và "right".
    }
}
```

`Predicate.and` dùng ngữ nghĩa kiểu **`&&`**, còn `Predicate.or` dùng ngữ nghĩa kiểu **`||`** khi gọi `.test()`.

**Không nên thay `p.and(q)` bằng một predicate luôn tính cả `p.test(x)` và `q.test(x)`** nếu muốn giữ hành vi ngắn mạch:

```java
Predicate<String> p = s -> s != null;
Predicate<String> q = s -> s.length() >= 3;

Predicate<String> eagerBoth = text -> {
    boolean first = p.test(text);
    boolean second = q.test(text);
    return first && second;
};
```

Đoạn trên chạy `q` **bất kể kết quả `p`**, vì ta đã tính `second` trước khi đến phép `&&`. Trả cùng giá trị Boolean trong trường hợp thuần nhưng không cùng số lần gọi hay hành vi khi `q` gây hiệu ứng/ngoại lệ.

## 7. Quan sát thứ tự bằng log: điều gì thực sự chạy?

Để thấy rõ, ta dùng một ví dụ cố ý ghi log trong predicate. Đây là **công cụ quan sát**, không phải khuyến nghị đưa logging vào mọi điều kiện nghiệp vụ.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

class TraceExample {
    static void demo() {
        List<String> trace = new ArrayList<>();

        Predicate<Integer> positive = n -> {
            trace.add("positive");
            return n > 0;
        };

        Predicate<Integer> even = n -> {
            trace.add("even");
            return n % 2 == 0;
        };

        Predicate<Integer> both = positive.and(even);

        System.out.println(both.test(-3)); // false
        System.out.println(trace);         // [positive]

        trace.clear();

        System.out.println(both.test(4)); // true
        System.out.println(trace);        // [positive, even]
    }
}
```

Khi số âm, `positive` trả `false`, nên `even` **không được chạy**. Khi số dương, `even` chạy tiếp.

Với `or`:

```java
trace.clear();
Predicate<Integer> either = positive.or(even);

either.test(3);  // true; trace chỉ có "positive".
trace.clear();

either.test(-4); // true; trace là "positive", "even".
```

Các dòng rời ở ví dụ `or` giả định đang trong cùng phạm vi có `trace`, `positive`, `even` đã được khai báo ở đoạn trước.

### Ngoại lệ cũng bị chặn bởi nhánh ngắn mạch

```java
Predicate<String> alwaysFalse = text -> false;

Predicate<String> dangerous = text -> {
    throw new IllegalStateException("Đã chạy dangerous");
};

boolean result = alwaysFalse.and(dangerous).test("anything");
// result == false; dangerous không được gọi.
```

Đổi sang:

```java
boolean result = alwaysFalse.or(dangerous).test("anything");
```

thì `dangerous` **được gọi** vì nhánh trái `false`, và `IllegalStateException` được ném ra. `Predicate.and`/`or` không “bắt” ngoại lệ; chúng chỉ tránh gọi predicate thứ hai khi kết quả đã xác định.

## 8. Dựng predicate chưa phải chạy `.test()`

`and` và `or` trả **một đối tượng predicate mới**, chứ không cần có giá trị `T` để kiểm tra ngay:

```java
import java.util.function.Predicate;

class BuildVsRun {
    static void demo() {
        Predicate<String> nonEmpty = s -> !s.isEmpty();
        Predicate<String> longEnough = s -> s.length() >= 5;

        Predicate<String> combined = nonEmpty.and(longEnough);
        // Tới đây chưa chạy nonEmpty.test hay longEnough.test.

        boolean accepted = combined.test("Java 8");
        // Tới đây mới kiểm tra chuỗi.
    }
}
```

Đó là ý nghĩa “**hợp thành điều kiện trước, áp dụng sau**”.

Nhưng cần phân biệt hai thời điểm:

1. **Đánh giá đối số khi gọi `and`/`or`**: Java đánh giá biểu thức tạo đối số bên phải **ngay khi gọi phương thức**.
2. **Đánh giá predicate qua `test`**: phép kiểm tra dữ liệu ở predicate bên phải có thể **bị bỏ qua** lúc `.test(x)` vì ngắn mạch.

Ví dụ:

```java
import java.util.function.Predicate;

class ConstructionEffects {
    static Predicate<String> makeRight() {
        System.out.println("Tạo predicate phải");
        return s -> {
            System.out.println("Chạy predicate phải");
            return s.length() > 3;
        };
    }

    static void demo() {
        Predicate<String> left = s -> false;

        Predicate<String> combined = left.and(makeRight());
        // In "Tạo predicate phải" ngay lúc dựng combined.

        combined.test("abc");
        // Không in "Chạy predicate phải": left đã false.
    }
}
```

**Ngắn mạch không có nghĩa biểu thức `makeRight()` không được gọi khi xây chuỗi.** Nó chỉ liên quan đến **việc gọi `other.test(x)` bên trong predicate đã ghép**.

### Tham số `other` không được là `null`

Theo hợp đồng chuẩn của `Predicate.and` và `Predicate.or`, `other == null` dẫn tới `NullPointerException` khi **gọi phương thức tạo predicate ghép**:

```java
Predicate<String> p = s -> true;

// Gây NullPointerException khi tạo, không chờ .test():
// Predicate<String> invalid = p.and(null);
```

Một `Predicate` chính nó bằng `null` cũng không thể dùng để gọi `.and(...)`. Kiểu generic và `@FunctionalInterface` không tự ngăn tất cả tham chiếu `null` tại runtime.

## 9. `null` và thứ tự bảo vệ tiền điều kiện

Một ví dụ rất thực tế: kiểm tra chuỗi **không phải `null`** rồi mới đọc độ dài.

```java
import java.util.Objects;
import java.util.function.Predicate;

class SafeStringCheck {
    static void demo() {
        Predicate<String> nonNull = Objects::nonNull;
        Predicate<String> nonBlankLength = s -> s.trim().length() >= 3;

        Predicate<String> safe = nonNull.and(nonBlankLength);

        System.out.println(safe.test(null));   // false
        System.out.println(safe.test(" ab ")); // false
        System.out.println(safe.test(" abc ")); // true
    }
}
```

Nếu đầu vào `null`, `nonNull` trả `false`, nên không gọi `s.trim()`.

Nhưng đổi thứ tự:

```java
Predicate<String> unsafe =
    nonBlankLength.and(nonNull);

// unsafe.test(null) gây NullPointerException:
// thử trim() trước khi kiểm tra null.
```

Trong ví dụ này, **`p.and(q)` và `q.and(p)` không tương đương trên toàn bộ miền dữ liệu có `null`**, dù phép AND Boolean là giao hoán khi cả hai phép thử đều được xác định và không có hiệu ứng.

**Quy tắc thiết kế:** đặt điều kiện **bảo vệ tiền điều kiện** trước phép toán chỉ an toàn khi tiền điều kiện đúng. Những trường hợp thường gặp:

- `x != null` trước `x.method()`.
- `list != null` trước `list.isEmpty()`.
- `index >= 0 && index < list.size()` trước `list.get(index)`.
- Dữ liệu đã được parse hợp lệ trước khi dùng kiểu/giá trị đã parse.
- Đã kiểm tra quyền truy cập ở **ranh giới hệ thống phù hợp** trước khi cung cấp dữ liệu nhạy cảm.

Predicate ghép giúp viết thứ tự dễ đọc, nhưng **không thay thế kiểm tra dữ liệu ngoài** hoặc bảo vệ tại DB/API khi trạng thái có thể đổi sau lúc kiểm tra.

## 10. Phủ định `null`, chuỗi rỗng và chuỗi trắng

Hãy phân biệt ba điều kiện:

```text
x khác null
x có ít nhất một ký tự
x có ít nhất một ký tự không phải khoảng trắng
```

Chúng **khác nhau**.

Trong Java 8:

```java
Predicate<String> nonNull = s -> s != null;
Predicate<String> nonEmpty = ((Predicate<String>) String::isEmpty).negate();

Predicate<String> safeNonEmpty = nonNull.and(nonEmpty);
```

`safeNonEmpty.test("")` trả `false`, nhưng `safeNonEmpty.test("   ")` trả `true` vì một chuỗi chỉ có khoảng trắng **không rỗng**.

Từ Java 11, có `String.isBlank()`:

```java
Predicate<String> nonBlank =
    ((Predicate<String>) String::isBlank).negate();

Predicate<String> safeNonBlank =
    ((Predicate<String>) Objects::nonNull).and(nonBlank);
```

`isBlank()` quan tâm các ký tự khoảng trắng theo ngữ nghĩa Java, trong khi `isEmpty()` chỉ kiểm tra độ dài bằng `0`. `trim()` trong Java 8 không tương đương hoàn toàn với `isBlank()` đối với mọi ký tự Unicode.

Nếu đang dùng Java 11 trở lên, có thể làm rõ hơn bằng `Predicate.not`, được giới thiệu ở phần sau.

**Cẩn thận với phủ định:** nếu `p = s -> s != null`, thì `p.negate()` đúng là kiểm tra `s == null`; nhưng nếu `p = s -> s.isBlank()`, `p.negate()` vẫn có thể ném ngoại lệ cho `null`, **không tự biến null thành chuỗi hợp lệ**.

## 11. Luật De Morgan: viết lại biểu thức Boolean có điều kiện

Trong logic mệnh đề, luật **De Morgan** nói:

\[
\neg(p \land q) \equiv (\neg p)\lor(\neg q)
\]

và:

\[
\neg(p \lor q) \equiv (\neg p)\land(\neg q).
\]

Với predicate Java:

```java
import java.util.function.Predicate;

class DeMorgan {
    static void demo() {
        Predicate<Integer> positive = n -> n > 0;
        Predicate<Integer> even = n -> n % 2 == 0;

        Predicate<Integer> notBoth =
            positive.and(even).negate();

        Predicate<Integer> eitherNot =
            positive.negate().or(even.negate());

        System.out.println(notBoth.test(3));   // true
        System.out.println(eitherNot.test(3));  // true

        System.out.println(notBoth.test(4));   // false
        System.out.println(eitherNot.test(4));  // false
    }
}
```

Cả hai biểu thức tương đương **về kết quả Boolean** với các predicate thuần, kết thúc bình thường và miền giá trị phù hợp.

### Phủ định kép

\[
\neg(\neg p)\equiv p
\]

```java
Predicate<Integer> positive = n -> n > 0;

Predicate<Integer> twiceNegated =
    positive.negate().negate();

// Với cùng đầu vào hợp lệ, hai predicate cho cùng Boolean.
```

**Không yêu cầu cùng object:** `positive == twiceNegated` không phải tiêu chuẩn xác nhận luật. Các phương thức `default` thường tạo **đối tượng hàm mới**, nên ta so sánh **hành vi** chứ không yêu cầu danh tính tham chiếu như nhau.

### Luật có cho phép hoán đổi thứ tự không?

Phép `p && q` và `q && p` cùng kết quả Boolean nếu hai điều kiện **thuần, trả về bình thường trên cùng miền**. Nhưng Java bảo đảm `and` chạy predicate bên trái trước; hoán đổi có thể đổi:

- Số lần thực thi một điều kiện.
- Thứ tự log, ghi trạng thái hoặc gọi dịch vụ.
- Việc có ném ngoại lệ hay không.
- Chi phí đánh giá.

Vì vậy, **bằng nhau về toán Boolean không đủ để khẳng định hai pipeline có cùng toàn bộ hành vi runtime** khi điều kiện có tác dụng phụ hoặc không toàn phần.

## 12. Tính kết hợp và dấu ngoặc: đổi nhóm, không tự đổi thứ tự

Logic Boolean có tính kết hợp:

\[
(p \land q)\land r \equiv p\land(q\land r)
\]

\[
(p \lor q)\lor r \equiv p\lor(q\lor r).
\]

Trong Java:

```java
Predicate<Integer> p = n -> n > 0;
Predicate<Integer> q = n -> n < 100;
Predicate<Integer> r = n -> n % 2 == 0;

Predicate<Integer> leftGrouped = p.and(q).and(r);
Predicate<Integer> rightGrouped = p.and(q.and(r));
```

Với định nghĩa chuẩn và các predicate thuần, cả hai cho cùng kết quả. Thứ tự kiểm tra vẫn là `p`, rồi `q` nếu cần, rồi `r` nếu cần.

Nhưng cấu trúc trộn `and` và `or` cần được **nhóm có chủ đích**:

```java
Predicate<Integer> allowed =
    p.and(q.or(r));
```

khác với:

```java
Predicate<Integer> alsoPossible =
    p.and(q).or(r);
```

Hai điều kiện có thể khác nhau:

```text
p.and(q.or(r))   ≈ p && (q || r)

p.and(q).or(r)   ≈ (p && q) || r
```

Nếu `p` sai và `r` đúng, biểu thức thứ nhất sai còn biểu thức thứ hai đúng.

### Thói quen tốt

Dùng biến mang tên nghiệp vụ và ngoặc nhóm ở nơi cần thiết:

```java
Predicate<Integer> withinQuota =
    p.and(q);

Predicate<Integer> exceptionalCase =
    r;

Predicate<Integer> approved =
    withinQuota.or(exceptionalCase);
```

Tên rõ ràng giúp người bảo trì thấy **quy tắc nào cần được đáp ứng cùng nhau** và **trường hợp ngoại lệ nào là lựa chọn thay thế**.

## 13. `Predicate.not`: viết phủ định thuận tiện từ Java 11

Từ **Java 11**, `Predicate` có phương thức tĩnh:

```java
Predicate.not(predicate)
```

Nó tạo một predicate phủ định, hữu ích khi muốn truyền **method reference** trực tiếp cho `Stream.filter`.

```java
import java.util.List;
import java.util.function.Predicate;
import java.util.stream.Collectors;
import java.util.stream.Stream;

class NotExample {
    static void demo() {
        List<String> names = Stream.of(
            "An", "", "  ", "Binh"
        )
        .filter(Predicate.not(String::isBlank))
        .collect(Collectors.toList());

        System.out.println(names); // [An, Binh]
    }
}
```

Tương đương về mục tiêu với:

```java
Predicate<String> isBlank = String::isBlank;
Predicate<String> notBlank = isBlank.negate();
```

`Predicate.not` đặc biệt thuận tiện với method reference như `String::isBlank`, vì một method reference không tự có kiểu `Predicate<String>` khi gọi `.negate()` trực tiếp:

```java
// KHÔNG BIÊN DỊCH:
// Stream.of("a", "").filter(String::isBlank.negate());
```

Cách hợp lệ là dùng biến có kiểu hoặc `Predicate.not(...)`.

**Với Java 8:** chưa có `Predicate.not` và `String.isBlank`; cần một predicate tương đương đúng theo yêu cầu dữ liệu thực tế, ví dụ chỉ kiểm tra không rỗng:

```java
Predicate<String> nonEmpty = s -> !s.isEmpty();
```

Không nên tuyên bố `!s.trim().isEmpty()` hoàn toàn thay thế `!s.isBlank()` cho mọi chuỗi Unicode.

### Phân biệt `Predicate.not(p)` và `p.negate()`

- `p.negate()` là **phương thức trên một predicate đã có kiểu**.
- `Predicate.not(p)` là **phương thức tĩnh** nhận predicate và trả predicate phủ định.
- Cả hai có cùng ý nghĩa phủ định Boolean trong ngữ cảnh thích hợp.
- Không có cơ chế đặc biệt khiến một trong hai tự xử lý `null` của **dữ liệu đầu vào**; cần tự thiết kế điều kiện bảo vệ.

## 14. Tình huống thực tế: chính sách chọn khách hàng đủ điều kiện

Ta xây một ví dụ lọc khách hàng, tách **dữ liệu**, **quy tắc** và **khâu duyệt danh sách**.

```java
import java.util.Objects;
import java.util.function.Predicate;

final class CustomerProfile {
    private final int age;
    private final boolean verified;
    private final String country;
    private final boolean suspended;

    CustomerProfile(
        int age,
        boolean verified,
        String country,
        boolean suspended
    ) {
        this.age = age;
        this.verified = verified;
        this.country = country;
        this.suspended = suspended;
    }

    int age() { return age; }
    boolean verified() { return verified; }
    String country() { return country; }
    boolean suspended() { return suspended; }
}

class CustomerRules {
    static Predicate<CustomerProfile> eligible() {
        Predicate<CustomerProfile> present = Objects::nonNull;
        Predicate<CustomerProfile> adult = c -> c.age() >= 18;
        Predicate<CustomerProfile> verified = CustomerProfile::verified;
        Predicate<CustomerProfile> allowedCountry =
            c -> "VN".equals(c.country());
        Predicate<CustomerProfile> suspended = CustomerProfile::suspended;

        return present
            .and(adult)
            .and(verified)
            .and(allowedCountry)
            .and(suspended.negate());
    }
}
```

Giải thích thứ tự:

1. `present`: loại bỏ tham chiếu `null` **trước khi truy cập thuộc tính**.
2. `adult`: chỉ kiểm tra tuổi với đối tượng hợp lệ.
3. `verified`: chỉ cần xem xác minh nếu đã đủ tuổi.
4. `allowedCountry`: kiểm tra chính sách địa lý nếu các điều kiện trước đã đúng.
5. `suspended.negate()`: loại khách hàng bị đình chỉ.

Sử dụng:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class CustomerDemo {
    static void demo() {
        List<CustomerProfile> customers = Arrays.asList(
            new CustomerProfile(20, true, "VN", false),
            new CustomerProfile(16, true, "VN", false),
            new CustomerProfile(26, true, "VN", true),
            new CustomerProfile(30, false, "VN", false),
            null
        );

        List<CustomerProfile> approved = customers.stream()
            .filter(CustomerRules.eligible())
            .collect(Collectors.toList());

        System.out.println(approved.size()); // 1
    }
}
```

Ở ví dụ, phép kiểm tra và tổ hợp quy tắc **không sửa các `CustomerProfile`**, và kết quả lọc chứa đối tượng thỏa điều kiện. Dù các trường được khai báo `final`, sự bất biến tổng thể còn phụ thuộc việc mọi thành phần dữ liệu có thể thay đổi hay không. Với các giá trị kiểu `String` và primitive như minh họa, đối tượng có mô hình dữ liệu tương đối đơn giản.

**Giới hạn nghiệp vụ:** việc `eligible()` trả `true` chỉ là **quyết định trên dữ liệu đã cung cấp**, không tự kiểm tra danh tính thật, quyền truy cập hệ thống, trạng thái DB mới nhất hoặc bảo đảm giao dịch. Với dữ liệu bảo mật hoặc có thể thay đổi đồng thời, điều kiện còn phải được thực thi tại **ranh giới đáng tin cậy**.

## 15. `Stream.filter` là trung gian lười, không đồng nghĩa tự dừng sớm

`Stream.filter(predicate)` là một **thao tác trung gian** (*intermediate operation*). Với một stream thông thường, việc tạo pipeline bằng `filter` **không ngay lập tức duyệt toàn bộ dữ liệu**. Quá trình duyệt thường diễn ra khi gọi **thao tác kết thúc** (*terminal operation*).

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class LazyFilter {
    static void demo() {
        List<Integer> numbers = Arrays.asList(1, 2, 3, 4);

        java.util.stream.Stream<Integer> pipeline =
            numbers.stream().filter(n -> {
                System.out.println("Đang kiểm tra: " + n);
                return n % 2 == 0;
            });

        System.out.println("Đã dựng pipeline");
        // Chưa in dòng "Đang kiểm tra ..." ở lúc dựng.

        List<Integer> evens =
            pipeline.collect(Collectors.toList());
        // Lúc này mới duyệt để lấy kết quả [2, 4].
    }
}
```

Có **hai tầng** hành vi khác nhau:

- **Lười ở pipeline:** `filter` chưa duyệt stream khi chỉ mới dựng pipeline.
- **Ngắn mạch trong predicate:** khi một phần tử được đưa vào `p.and(q).test(x)`, `q` có thể bị bỏ qua nếu `p` sai.

Một terminal operation như `collect` thường phải **duyệt tới hết dữ liệu liên quan** để tạo danh sách kết quả. Vì vậy `filter` **không tự làm mọi pipeline dừng sau phần tử đầu tiên phù hợp**.

### Duyệt stream một lần

Java stream thường chỉ được **tiêu thụ một lần**. Nếu đã gọi một terminal operation trên `pipeline`, không nên cố gọi terminal operation thứ hai trên chính stream ấy:

```java
// Sau khi collect đã tiêu thụ pipeline:
// pipeline.count(); // Có thể ném IllegalStateException.
```

Muốn duyệt lại danh sách, tạo stream mới từ danh sách hoặc dùng một nguồn có thể tạo pipeline mới.

## 16. Terminal operations ngắn mạch: `anyMatch`, `allMatch`, `noneMatch`

Ngoài ngắn mạch **bên trong `Predicate.and/or`**, `Stream` có những terminal operation có khả năng dừng trước khi duyệt hết phần tử.

```java
import java.util.Arrays;
import java.util.List;

class MatchExample {
    static void demo() {
        List<Integer> values = Arrays.asList(2, 4, 7, 8);

        boolean anyOdd =
            values.stream().anyMatch(n -> n % 2 != 0);

        boolean allPositive =
            values.stream().allMatch(n -> n > 0);

        boolean noNegative =
            values.stream().noneMatch(n -> n < 0);

        System.out.println(anyOdd);      // true
        System.out.println(allPositive); // true
        System.out.println(noNegative);  // true
    }
}
```

| Terminal operation | Ý nghĩa logic | Khi có thể dừng sớm |
| --- | --- | --- |
| `anyMatch(p)` | Tồn tại phần tử thỏa `p` | Đã tìm thấy một phần tử thỏa |
| `allMatch(p)` | Mọi phần tử đều thỏa `p` | Đã tìm thấy một phần tử không thỏa |
| `noneMatch(p)` | Không có phần tử nào thỏa `p` | Đã tìm thấy một phần tử thỏa |

Kết hợp hai tầng:

```java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;

boolean found = values.stream()
    .anyMatch(positive.and(even));
```

- `anyMatch` có thể dừng sau khi tìm được **một phần tử dương chẵn**.
- Với từng phần tử đang xét, `positive.and(even)` có thể bỏ qua phép kiểm tra chẵn nếu phần tử không dương.

**Đừng suy ra chính xác số lần gọi predicate khi dùng stream song song.** Với `parallelStream`, framework có thể đánh giá các phần tử trong thứ tự khác, chạy các phép kiểm tra đồng thời, hoặc hoàn thành công việc đang diễn ra sau khi một nhánh đã xác định kết quả chung. Vì vậy predicate dùng trong stream nên **stateless, non-interfering** theo yêu cầu của Stream API và tránh dựa vào thứ tự ghi log hay số lần gọi chi tiết.

### Trường hợp stream rỗng

Trong logic vị từ, `anyMatch` là lượng từ **tồn tại**, còn `allMatch` là lượng từ **mọi**, `noneMatch` là “không tồn tại”.

```java
import java.util.stream.Stream;

class EmptyStream {
    static void demo() {
        boolean any = Stream.<Integer>empty()
            .anyMatch(n -> n > 0);   // false

        boolean all = Stream.<Integer>empty()
            .allMatch(n -> n > 0);   // true

        boolean none = Stream.<Integer>empty()
            .noneMatch(n -> n > 0);  // true
    }
}
```

`allMatch` trả `true` trên stream rỗng vì không có phản ví dụ nào. Đây là **chân lý rỗng** (*vacuous truth*) trong logic, không phải lỗi của Stream API. Đó cũng là lý do phải tự nêu yêu cầu **“danh sách phải không rỗng”** nếu nghiệp vụ đòi có ít nhất một phần tử.

## 17. `BiPredicate<T,U>` và các predicate cho kiểu nguyên thủy

Không phải điều kiện nào cũng chỉ nhận một giá trị. **`BiPredicate<T,U>`** nhận hai tham số:

```java
import java.util.function.BiPredicate;

class BiPredicateExample {
    static void demo() {
        BiPredicate<String, Integer> hasMinLength =
            (text, minimum) ->
                text != null && text.length() >= minimum;

        System.out.println(hasMinLength.test("Java", 4)); // true
        System.out.println(hasMinLength.test("FP", 4));   // false
    }
}
```

`BiPredicate` cũng có `and`, `or`, `negate`, với cùng ý nghĩa ngắn mạch trên **cặp đầu vào** `(T,U)`.

```java
BiPredicate<String, Integer> notNull =
    (text, minimum) -> text != null;

BiPredicate<String, Integer> longEnough =
    (text, minimum) -> text.length() >= minimum;

BiPredicate<String, Integer> safe =
    notNull.and(longEnough);
```

Nếu `text == null`, `safe` trả `false` và không gọi `longEnough`.

### Predicate chuyên cho primitive

Java còn có:

```java
import java.util.function.IntPredicate;
import java.util.function.LongPredicate;
import java.util.function.DoublePredicate;
```

Ví dụ:

```java
IntPredicate positive = n -> n > 0;
IntPredicate even = n -> n % 2 == 0;

IntPredicate positiveEven = positive.and(even);

System.out.println(positiveEven.test(6));  // true
System.out.println(positiveEven.test(-2)); // false
```

Các dạng `IntPredicate`, `LongPredicate`, `DoublePredicate` có thể tránh **boxing/unboxing** so với `Predicate<Integer>` khi làm việc nhiều với dữ liệu nguyên thủy.

Nhưng chọn primitive predicate chỉ khi **kiểu dữ liệu đầu vào và API hỗ trợ**. Trong những pipeline dùng `Stream<Integer>`, có thể cần chuyển sang `IntStream` hoặc sử dụng một adapter phù hợp. Không nên tạo overload phức tạp giữa `Predicate<Integer>` và `IntPredicate` chỉ để tối ưu một phép kiểm tra nhỏ nếu gây **mơ hồ lambda** ở call site.

## 18. `Predicate` và `Function`: kiểm tra hay biến đổi?

Cùng là functional interface nhưng chúng diễn đạt hai ý định khác nhau:

| Giao diện | Phương thức SAM | Kiểu đầu ra | Mục đích |
| --- | --- | --- | --- |
| `Predicate<T>` | `test(T)` | `boolean` | Quyết định đúng/sai |
| `Function<T,R>` | `apply(T)` | `R` | Biến đổi giá trị |
| `Consumer<T>` | `accept(T)` | `void` | Thực hiện hành động, thường có hiệu ứng |
| `Supplier<T>` | `get()` | `T` | Cung cấp giá trị khi gọi |
| `BiPredicate<T,U>` | `test(T,U)` | `boolean` | Kiểm tra hai đầu vào |

Ví dụ:

```java
import java.util.function.Function;
import java.util.function.Predicate;

class FunctionsAndPredicates {
    static void demo() {
        Function<String, Integer> length =
            String::length;

        Predicate<String> longEnough =
            text -> length.apply(text) >= 5;

        System.out.println(length.apply("Java"));       // 4
        System.out.println(longEnough.test("Lambda"));  // true
    }
}
```

`Function<T,Boolean>` cũng có thể biểu diễn một hàm trả Boolean, nhưng `Predicate<T>` có **ý định ngữ nghĩa rõ hơn** và sẵn `and`, `or`, `negate`, đồng thời thuận tiện cho `Stream.filter` và các phương thức `Match`.

**Tính thuần không theo tên interface:** một `Consumer` có thể chỉ tính toán rồi bỏ kết quả, một `Predicate` có thể ghi log, còn `Function` có thể gọi HTTP. Chính **hợp đồng và thân hàm** mới quyết định hiệu ứng, không phải tên SAM.

## 19. Tác dụng phụ, khả năng thay thế và các phép biến đổi logic

Trong mô hình FP, predicate lý tưởng là hàm thuần:

\[
p : T \to Boolean
\]

Với cùng đầu vào và dữ liệu bất biến, nó cho cùng kết quả mà không tạo hiệu ứng. Nhờ vậy, người viết có thể dùng luật logic để đơn giản hóa điều kiện theo **giá trị kết quả**.

Nhưng mã Java cho phép:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Predicate;

class StatefulPredicate {
    static void demo() {
        AtomicInteger attempts = new AtomicInteger();

        Predicate<String> firstThree =
            value -> attempts.incrementAndGet() <= 3;

        System.out.println(firstThree.test("x")); // true
        System.out.println(firstThree.test("x")); // true
        System.out.println(firstThree.test("x")); // true
        System.out.println(firstThree.test("x")); // false
    }
}
```

Cùng đầu vào `"x"` trả các kết quả khác nhau. Predicate này **không thuần**, và những phép biến đổi dựa trên đại số Boolean có thể không giữ hành vi.

### Ví dụ luật giao hoán bị phá ở runtime

```java
Predicate<String> safe = s -> s != null;
Predicate<String> startsWithA = s -> s.startsWith("A");
```

`safe.and(startsWithA).test(null)` trả `false`, còn `startsWithA.and(safe).test(null)` ném `NullPointerException`. Hai điều kiện không **toàn phần** trên miền có `null`, nên không được hoán đổi tùy ý.

### Ví dụ chi phí và log

```java
Predicate<String> cheap = s -> {
    System.out.println("cheap");
    return false;
};

Predicate<String> expensive = s -> {
    System.out.println("expensive");
    return s.length() > 100;
};
```

`cheap.and(expensive)` sẽ không chạy `expensive`, trong khi `expensive.and(cheap)` chạy `expensive` trước. Cả hai có thể trả `false` trên dữ liệu không null, nhưng **khác số lần và thứ tự hiệu ứng**.

Để lập luận vững:

1. Xác định **miền đầu vào** mà mọi predicate phải hỗ trợ.
2. Ưu tiên predicate **thuần và toàn phần** trên miền ấy.
3. Tách hiệu ứng ghi log, truy vấn mạng, sửa trạng thái khỏi điều kiện quyết định khi có thể.
4. Nếu phụ thuộc dữ liệu ngoài, lấy dữ liệu vào **snapshot có kiểu** rồi truyền cho hàm kiểm tra thuần.
5. Chỉ tối ưu hoặc đảo thứ tự điều kiện khi đã xét **tiền điều kiện, chi phí và tác dụng phụ**.

## 20. Ngoại lệ, `null` và những giới hạn kiểu

`Predicate<T>.test` không khai báo checked exception. Nếu lambda gọi một phương thức ném checked exception, phải **xử lý hoặc chuyển hợp đồng** phù hợp.

```java
import java.io.IOException;
import java.util.function.Predicate;

class CheckedFailure {
    static boolean readFlag(String key) throws IOException {
        throw new IOException("I/O unavailable");
    }

    static void demo() {
        // KHÔNG BIÊN DỊCH nếu bỏ comment:
        // Predicate<String> p = key -> readFlag(key);

        Predicate<String> p = key -> {
            try {
                return readFlag(key);
            } catch (IOException exception) {
                // Quy tắc ví dụ: không thể xác minh => false.
                return false;
            }
        };
    }
}
```

**Cảnh báo:** quyết định `catch` rồi trả `false` chỉ phù hợp khi **nghiệp vụ thật sự định nghĩa** “không xác minh được” là từ chối. Nếu cần phân biệt “không hợp lệ” với “dịch vụ không khả dụng”, Boolean không đủ thông tin; cân nhắc `Result<Boolean, Error>`, exception được xử lý tại tầng điều phối hoặc một abstraction có kiểu lỗi rõ.

### Boolean không nói lý do thất bại

```java
Predicate<String> valid = s -> s != null && !s.isEmpty();
```

`valid.test(s)` chỉ trả `true`/`false`. Nếu cần biết là **thiếu dữ liệu**, **sai định dạng** hay **chưa đủ quyền**, thiết kế một kiểu lỗi có cấu trúc, thay vì tạo các predicate rồi cố suy đoán lỗi sau khi nhận `false`.

### Một predicate đang được gắn với dữ liệu ngoài

Khi predicate đọc trạng thái DB, file, biến dùng chung hoặc thời gian, kết quả có thể đổi giữa hai lời gọi. **Đánh giá ngắn mạch không tự bảo đảm nhất quán** của trạng thái đó. Với nghiệp vụ liên quan giao dịch hoặc bảo mật, việc kiểm tra phải được thực hiện tại ranh giới đáng tin và có cơ chế đồng bộ/khóa hoặc kiểm tra lại khi áp dụng hành động.

## 21. Kiểm thử thứ tự ngắn mạch và các tính chất

Kiểm thử predicate nên chia thành hai nhóm:

- **Đúng logic**: kết quả trên các trường hợp đúng, sai và biên.
- **Đúng hành vi ngắn mạch/tiền điều kiện**: nhánh không cần thiết không bị gọi, không truy cập dữ liệu thiếu hợp lệ.

### Kiểm thử `and`

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Predicate;

class AndTests {
    static void demo() {
        AtomicInteger rightCalls = new AtomicInteger();

        Predicate<Integer> left = n -> n > 0;
        Predicate<Integer> right = n -> {
            rightCalls.incrementAndGet();
            return n % 2 == 0;
        };

        Predicate<Integer> rule = left.and(right);

        if (rule.test(-2)) {
            throw new AssertionError("Expected false");
        }

        if (rightCalls.get() != 0) {
            throw new AssertionError("Right evaluated unexpectedly");
        }

        if (!rule.test(4)) {
            throw new AssertionError("Expected true");
        }

        if (rightCalls.get() != 1) {
            throw new AssertionError("Right not evaluated when needed");
        }
    }
}
```

### Kiểm thử `or`

```java
AtomicInteger rightCalls = new AtomicInteger();

Predicate<Integer> left = n -> n > 0;
Predicate<Integer> right = n -> {
    rightCalls.incrementAndGet();
    return n == 0;
};

Predicate<Integer> rule = left.or(right);

rule.test(2);  // true; không gọi right.
rule.test(0);  // true; gọi right một lần.

// rightCalls.get() == 1
```

Đoạn `or` là mẫu rút gọn, giả định import `AtomicInteger` và `Predicate` như ví dụ trước.

### Kiểm thử luật De Morgan với dữ liệu mẫu

```java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;

Predicate<Integer> left = positive.and(even).negate();
Predicate<Integer> right =
    positive.negate().or(even.negate());

for (int n = -10; n <= 10; n++) {
    if (left.test(n) != right.test(n)) {
        throw new AssertionError("Mismatch at " + n);
    }
}
```

Các ví dụ trên là **kiểm thử với một tập giá trị hữu hạn**, không phải chứng minh quy luật cho mọi hàm `Predicate` có thể có. Những phép kiểm tra với bộ đếm cố ý có tác dụng phụ để quan sát thời điểm thực thi; chúng không nên được lấy làm mẫu của một **predicate nghiệp vụ thuần**.

## 22. Những ngộ nhận thường gặp

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “`Predicate.and` chạy cả hai điều kiện.” | Không luôn. Nếu trái `false`, phải **không chạy**. |
| “`Predicate.or` chạy cả hai điều kiện.” | Không luôn. Nếu trái `true`, phải **không chạy**. |
| “`negate` kiểm tra lại predicate hai lần.” | Không. Nó gọi predicate gốc khi `.test()` và đảo Boolean. |
| “Dựng `p.and(q)` là đã gọi `p.test` và `q.test`.” | Không. Dựng predicate chưa kiểm tra dữ liệu. |
| “Nếu `q` được tạo bằng hàm, `p.and(makeQ())` cũng sẽ bỏ qua `makeQ()` khi `p` sai.” | Sai. Java đánh giá **đối số** lúc dựng; chỉ việc gọi `q.test` được ngắn mạch. |
| “`and` giống toán tử `&` trên Boolean.” | Không. `&` đánh giá cả hai phía; `and` dùng ngữ nghĩa `&&`. |
| “`or` giống toán tử `|` trên Boolean.” | Không. `|` đánh giá cả hai phía; `or` dùng ngữ nghĩa `||`. |
| “`p.and(q)` luôn tương đương `q.and(p)` ở runtime.” | Chỉ xét giá trị Boolean của predicate thuần, toàn phần; thứ tự có thể làm đổi ngoại lệ và hiệu ứng. |
| “`negate` làm chuỗi null thành không rỗng.” | Không. Phủ định một phép gọi trên null vẫn có thể ném lỗi. |
| “`filter` tự dừng sau một phần tử phù hợp.” | Không. `filter` là thao tác trung gian; terminal operation quyết định cách duyệt. |
| “`parallelStream().anyMatch` luôn gọi predicate chính xác theo thứ tự.” | Không. Thứ tự, số lần đánh giá cụ thể có thể khác khi chạy song song. |
| “`allMatch` trên stream rỗng trả `false`.” | Không. Trả `true` theo chân lý rỗng. |
| “`Predicate.not` có sẵn từ Java 8.” | Không. Có từ Java 11. |
| “`Predicate` bảo đảm callback thuần.” | Không. Lambda vẫn có thể đọc/ghi trạng thái và ném exception. |
| “Boolean `false` nói rõ vì sao dữ liệu không hợp lệ.” | Không. Khi cần nhiều lý do, nên dùng lỗi có cấu trúc. |

## 23. Bài tập tự kiểm tra và lời giải

### Bài 1 — `and` dừng ở đâu?

```java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;

boolean result = positive.and(even).test(-4);
```

**Hỏi:** `even.test(-4)` có chạy không? Kết quả là gì?

**Đáp án:** Không chạy vì `positive.test(-4)` đã trả `false`. Kết quả cuối `false`.

### Bài 2 — `or` dừng ở đâu?

```java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;

boolean result = positive.or(even).test(3);
```

**Đáp án:** `positive.test(3)` trả `true`, nên không chạy `even.test(3)`. Kết quả `true`.

### Bài 3 — phủ định điều kiện

Cho `Predicate<String> empty = String::isEmpty;`. Hãy tạo predicate `notEmpty` và dự đoán `notEmpty.test("")`.

**Đáp án:**

```java
Predicate<String> notEmpty = empty.negate();
```

`notEmpty.test("")` trả `false`.

### Bài 4 — bảo vệ `null`

Điều kiện nào an toàn cho `null`?

```java
Predicate<String> nonNull = s -> s != null;
Predicate<String> longEnough = s -> s.length() >= 3;

// A:
Predicate<String> a = nonNull.and(longEnough);

// B:
Predicate<String> b = longEnough.and(nonNull);
```

**Đáp án:** A an toàn: `a.test(null)` trả `false`. B gọi `length()` trước khi kiểm tra `null`, nên ném `NullPointerException`.

### Bài 5 — dựng và chạy

```java
Predicate<Integer> never = n -> false;

Predicate<Integer> combined = never.and(
    n -> {
        System.out.println("right");
        return true;
    }
);
```

**Hỏi:** Có in `"right"` khi tạo `combined` không? Khi gọi `combined.test(10)` thì sao?

**Đáp án:** Không in lúc dựng. Khi gọi `test(10)`, `never` trả `false`, nên lambda phải cũng không chạy và không in.

### Bài 6 — `&&` và `&`

```java
boolean result = false && helper();
boolean result2 = false & helper();
```

Giả sử `helper()` trả `true` và ghi log. **Đáp án:** Dòng thứ nhất không gọi `helper()`; dòng thứ hai gọi `helper()` dù kết quả cuối vẫn `false`.

### Bài 7 — De Morgan

Viết predicate tương đương về logic với `adult.and(verified).negate()` mà dùng `or`.

**Đáp án:**

```java
Predicate<Customer> denied =
    adult.negate().or(verified.negate());
```

Tương đương về Boolean khi hai điều kiện thuần, toàn phần trên miền dữ liệu xét đến.

### Bài 8 — một kết quả stream rỗng bất ngờ

```java
boolean allAdult = Stream.<Integer>empty()
    .allMatch(age -> age >= 18);
```

**Đáp án:** `allAdult` là `true`, vì không có phần tử vi phạm. Nếu nghiệp vụ yêu cầu ít nhất một tuổi, phải kiểm tra **không rỗng** riêng.

### Bài 9 — chọn API Java 11+

Muốn loại chuỗi chỉ có khoảng trắng khỏi `Stream<String>`, hãy dùng `Predicate.not`.

**Đáp án:**

```java
List<String> values = Stream.of("A", "", "  ", "B")
    .filter(Predicate.not(String::isBlank))
    .collect(Collectors.toList());
```

Kết quả là `["A", "B"]` (giả sử các import `List`, `Stream`, `Predicate`, `Collectors` đã có). Nếu dữ liệu có thể chứa `null`, cần lọc `Objects::nonNull` **trước** khi dùng `String::isBlank`.

### Bài 10 — so sánh `Predicate` với `Result`

Một hệ thống xác thực đầu vào cần biết ba lỗi: thiếu mã, sai định dạng và mã đã bị khóa. Liệu chỉ dùng `Predicate<String>` trả Boolean có đủ để hiển thị chính xác thông báo không?

**Đáp án:** Không nếu không có dữ liệu bổ sung. Predicate chỉ nói đúng/sai. Nên dùng `Result<Value, ValidationError>` hoặc một kiểu hợp lệ/thất bại có nhãn và thông tin lỗi phù hợp; predicate có thể vẫn phục vụ một phần kiểm tra đơn lẻ.

### Bài 11 — ngoại lệ và ngắn mạch

```java
Predicate<String> falseRule = s -> false;
Predicate<String> throwingRule = s -> {
    throw new IllegalArgumentException("bad");
};
```

**Hỏi:** Lời gọi nào trả `false` mà không ném ngoại lệ?

```java
falseRule.and(throwingRule).test("x");
falseRule.or(throwingRule).test("x");
```

**Đáp án:** Lời gọi đầu trả `false` và không gọi `throwingRule`. Lời gọi sau phải gọi `throwingRule` vì trái `false`, nên ném ngoại lệ.

### Bài 12 — chọn kiểu phù hợp

Một phép kiểm tra nhận `String code` và `int minLength`. Chọn `Predicate<String>`, `BiPredicate<String,Integer>` hay `Function<String,Boolean>`?

**Đáp án:** Nếu muốn giữ **cả hai đầu vào** ở lời gọi, `BiPredicate<String,Integer>` diễn đạt rõ nhất; nếu `minLength` là chính sách đã cố định trong closure, `Predicate<String>` phù hợp. `Function<String,Boolean>` cũng có thể trả Boolean nhưng không mang rõ mục đích điều kiện và các phép `and`/`or`/`negate`.

## 24. Checklist khi thiết kế các điều kiện hợp thành

Trước khi viết hoặc sửa chuỗi predicate, hãy tự hỏi:

1. **Giá trị được kiểm tra có kiểu gì?** `Predicate<T>`, `BiPredicate<T,U>` hay predicate primitive có phù hợp?
2. **Điều kiện nào có tiền điều kiện?** Có cần kiểm tra `null`, giới hạn hoặc trạng thái trước khi truy cập dữ liệu?
3. **Chính sách là AND hay OR?** Cần **tất cả** điều kiện đúng hay chỉ **ít nhất một**?
4. **Phủ định đang phủ định cái gì?** Có phân biệt “không hợp lệ”, “thiếu dữ liệu” và “ngược nghĩa nghiệp vụ” không?
5. **Thứ tự chạy thế nào?** `and` ngắn mạch khi trái sai; `or` ngắn mạch khi trái đúng.
6. **Đang dựng predicate hay đang chạy `.test()`?** Biểu thức tạo predicate bên phải có hiệu ứng ngay khi dựng không?
7. **Predicate có thuần và toàn phần không?** Nó có ghi log, sửa state, gọi I/O, ném lỗi hoặc đọc dữ liệu mutable?
8. **Dùng luật logic có an toàn không?** De Morgan và hoán đổi thứ tự có cần các giả định về hiệu ứng và miền đầu vào?
9. **Lọc stream bằng thao tác nào?** `filter`, `collect`, `anyMatch`, `allMatch`, `noneMatch` có đặc điểm đánh giá khác nhau.
10. **Có stream rỗng hoặc `null` không?** Đã xét kết quả của `allMatch`/`noneMatch` trên rỗng và bảo vệ receiver chưa?
11. **Có dùng Java 11+ không?** `Predicate.not` và `String.isBlank` có phù hợp với phiên bản dự án?
12. **Boolean có đủ thông tin không?** Nếu cần biết lý do bị từ chối, có nên trả kiểu lỗi có cấu trúc thay vì chỉ `false`?
13. **Đã kiểm thử trường hợp biên chưa?** Đầu vào hợp lệ/sai, `null`, rỗng, ngắn mạch và điều kiện nhiều nhánh đã được kiểm tra chưa?

**Kết luận:** `Predicate.and`, `or` và `negate` giúp biến các phép kiểm tra đơn lẻ thành **giá trị hàm có thể tái sử dụng và hợp thành**. `and` chỉ chạy điều kiện phải nếu điều kiện trái đúng; `or` chỉ chạy điều kiện phải nếu điều kiện trái sai; `negate` đảo Boolean của một điều kiện. Hiểu rõ **ngắn mạch**, **thời điểm dựng so với chạy**, **thứ tự bảo vệ tiền điều kiện** và **ảnh hưởng của tác dụng phụ** cho phép thiết kế quy tắc vừa dễ đọc vừa đúng ngữ nghĩa. Với phong cách lập trình hàm, những predicate thuần trên dữ liệu bất biến là nền tảng vững chắc để hợp thành logic; còn kiểm tra có I/O, lỗi chi tiết hay giao dịch cần abstraction và ranh giới riêng.
