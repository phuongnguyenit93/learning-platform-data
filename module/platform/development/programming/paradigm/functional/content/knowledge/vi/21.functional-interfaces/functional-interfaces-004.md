# Predicate, BiPredicate và biểu diễn điều kiện

## Mục tiêu học tập

Trong Java, một điều kiện không nhất thiết phải bị viết cố định bên trong câu lệnh `if`. Ta có thể **biểu diễn điều kiện bằng một hàm**, truyền điều kiện vào một hàm bậc cao, kết hợp nhiều điều kiện thành quy tắc lớn hơn và kiểm thử từng điều kiện riêng biệt. Hai functional interface quan trọng trong `java.util.function` là **`Predicate<T>`** và **`BiPredicate<T, U>`**.

`Predicate<T>` nhận một đối số kiểu `T` và trả `boolean`. `BiPredicate<T, U>` nhận hai đối số kiểu `T` và `U` rồi trả `boolean`. Cả hai cung cấp những phép kết hợp logic giúp biểu diễn quy tắc lọc, xác thực, kiểm tra quyền và điều kiện nghiệp vụ theo phong cách hàm.

Sau bài học, người học có thể:

- Đọc đúng chữ ký `Predicate<T>`, `BiPredicate<T, U>` và phương thức SAM `test`.
- Viết điều kiện bằng lambda hoặc method reference, phân biệt chúng với lời gọi hàm ngay lập tức.
- Sử dụng `and`, `or`, `negate` và `Predicate.isEqual`; giải thích **short-circuit evaluation**.
- Nhận biết khi nào cần `BiPredicate` để biểu diễn quan hệ giữa hai giá trị và khi nào nên cố định một đối số để dùng `Predicate`.
- Áp dụng điều kiện với `Stream.filter`, `anyMatch`, `allMatch`, `noneMatch`, `Optional.filter` và `Collection.removeIf`.
- Hiểu các quy luật logic khi điều kiện là **hàm thuần**, cùng giới hạn do `null`, exception, trạng thái mutable và tác dụng phụ.
- Thiết kế điều kiện nhỏ, có tên, dễ hợp thành; phân biệt **kết quả đúng/sai** với **thông tin giải thích lỗi**.

> Các đoạn mã hướng tới **Java 8 trở lên** trừ nơi ghi rõ phiên bản khác. Những phép hợp thành logic được xét chủ yếu trên **predicate thuần, xác định và có kết quả cho đầu vào hợp lệ**. Không nên áp dụng các phép biến đổi đại số mà bỏ qua tác dụng phụ hoặc ngoại lệ.

## 1. Từ biểu thức boolean đến hàm biểu diễn điều kiện

Xét một quy tắc đơn giản: chỉ chấp nhận số lượng sản phẩm nằm trong khoảng từ 1 đến 10.

Cách viết trực tiếp:

```java
int quantity = 5;
boolean valid = quantity >= 1 && quantity <= 10;
```

Khi điều kiện chỉ dùng một lần, biểu thức boolean như trên có thể hoàn toàn phù hợp. Nhưng nếu cần dùng cùng điều kiện trong kiểm tra đầu vào, xử lý lô và các bài kiểm thử, ta có thể **đóng gói nó thành một hàm**:

```java
Predicate<Integer> validQuantity =
    quantity -> quantity >= 1 && quantity <= 10;

System.out.println(validQuantity.test(5));  // true
System.out.println(validQuantity.test(12)); // false
```

Khi đó:

```text
Điều kiện đã tính:
  boolean valid = ...;      // Một kết quả đúng/sai

Điều kiện dưới dạng hàm:
  Predicate<Integer> p;     // Một quy tắc có thể nhận nhiều đầu vào
  p.test(5);                // Áp dụng quy tắc cho giá trị cụ thể
```

Điểm khác biệt là **`Predicate<Integer>` là một giá trị đại diện cho hành vi**. Ta có thể truyền nó cho `filter`, đưa vào một cấu trúc kiểm thử, ghép với predicate khác hoặc đặt tên theo ý nghĩa nghiệp vụ.

Trong tư duy Functional Programming, đây là một ví dụ của việc dùng **hàm như giá trị bậc nhất** (*first-class function*) và **hàm bậc cao** (*higher-order function*).

## 2. Predicate<T>: một đầu vào, một kết quả đúng/sai

`Predicate<T>` thuộc gói `java.util.function`. Phương thức trừu tượng duy nhất (SAM) của nó có dạng:

```java
boolean test(T value);
```

Ký pháp mô hình:

```text
Predicate<T> ≈ T → Boolean
```

`T` là kiểu đầu vào; kiểu trả về của `test` luôn là primitive `boolean`.

### 2.1. Viết bằng lambda

```java
import java.util.function.Predicate;

Predicate<String> hasText =
    text -> text != null && !text.trim().isEmpty();

hasText.test(" Java "); // true
hasText.test("   ");    // false
hasText.test(null);     // false
```

Đây là một hàm có thể kiểm thử trên nhiều dữ liệu khác nhau. Việc viết `text != null` ở vế trái của `&&` giúp không gọi `trim()` khi `text` là `null`.

Chữ ký hàm được đọc:

```text
hasText : String → boolean
```

### 2.2. Viết bằng method reference

Nếu điều kiện chỉ gọi một phương thức đã có, ta có thể dùng `::`:

```java
Predicate<String> nonNull = java.util.Objects::nonNull;
Predicate<String> empty = String::isEmpty;

nonNull.test("x"); // true
nonNull.test(null); // false

empty.test("");     // true
empty.test("abc");  // false
```

`Objects::nonNull` là **static method reference**; `String::isEmpty` là **unbound instance method reference**: đối số truyền cho `test` trở thành receiver của `isEmpty()`.

`String::isEmpty` **không tự kiểm tra `null`**. Nếu gọi `empty.test(null)`, chương trình ném `NullPointerException`; muốn chấp nhận cả `null`, cần thêm điều kiện bảo vệ thích hợp.

### 2.3. Predicate không phải Boolean cố định

```java
boolean greaterThanTen = 15 > 10;  // Giá trị đã được tính

Predicate<Integer> isGreaterThanTen = n -> n > 10;

isGreaterThanTen.test(15); // true
isGreaterThanTen.test(4);  // false
```

Predicate cho phép **trì hoãn việc đánh giá điều kiện đến khi có đầu vào**. Tuy nhiên, thời điểm gọi `test` còn phụ thuộc API sử dụng nó. Ví dụ, `Stream.filter` thông thường xử lý phần tử khi có terminal operation; một lời gọi trực tiếp `predicate.test(x)` thì đánh giá ngay.

## 3. Functional interface và sự tương thích kiểu

`Predicate<T>` là một **functional interface**: nó có một phương thức trừu tượng chính `test(T)`, nên Java có thể dùng lambda hoặc method reference làm implementation.

```java
@FunctionalInterface
interface Rule<T> {
    boolean accepts(T value);
}

Rule<String> a = text -> text.length() >= 3;
Predicate<String> b = text -> text.length() >= 3;
```

Cả hai diễn đạt điều kiện trên `String`, nhưng `Rule<String>` và `Predicate<String>` là **hai interface khác nhau**. Chúng không tự động thay thế nhau ở mọi vị trí chỉ vì phương thức có cùng chữ ký; có thể tạo adapter:

```java
static <T> Predicate<T> asPredicate(Rule<T> rule) {
    return rule::accepts;
}
```

### 3.1. Target typing của lambda

```java
Predicate<Integer> even = n -> n % 2 == 0;
```

Compiler suy ra `n` là `Integer` từ **kiểu đích** `Predicate<Integer>`. Nhưng:

```java
// var even = n -> n % 2 == 0;
// Java không suy ra được kiểu standalone cho lambda như thế này.
```

Có thể viết rõ kiểu tham số:

```java
Predicate<Integer> evenExplicit =
    (Integer n) -> n % 2 == 0;
```

Điều này đặc biệt hữu ích khi overload hoặc generic làm compiler khó chọn đúng target type.

### 3.2. Predicate<T> so với Function<T, Boolean>

```java
Predicate<String> isShort =
    text -> text.length() < 10;

Function<String, Boolean> alsoShort =
    text -> text.length() < 10;
```

Hai cách đều có thể kiểm tra điều kiện, nhưng API khác nhau:

| Loại | SAM | Trả về | Mục đích |
| --- | --- | --- | --- |
| `Predicate<T>` | `boolean test(T)` | Primitive `boolean` | Điều kiện; có `and`, `or`, `negate` |
| `Function<T, Boolean>` | `Boolean apply(T)` | Wrapper `Boolean` | Hàm chuyển kiểu tổng quát |
| `BooleanSupplier` | `boolean getAsBoolean()` | Primitive `boolean` | Điều kiện không có đối số |
| `BiPredicate<T,U>` | `boolean test(T,U)` | Primitive `boolean` | Điều kiện phụ thuộc hai đối số |

`Function<T, Boolean>` phải dùng `apply` và không có trực tiếp các combinator điều kiện như `Predicate.and`. Nó còn có thể trả `null` vì `Boolean` là kiểu tham chiếu; trong khi `Predicate.test` trả `boolean` nên không có kết quả `null`.

**Chọn `Predicate` khi mục đích chính là trả lời một câu hỏi đúng/sai.** Nó vừa diễn đạt ý định, vừa khớp với nhiều API như `Stream.filter`.

## 4. Kết hợp điều kiện bằng and, or và negate

`Predicate<T>` cung cấp các phương thức mặc định:

```java
Predicate<T> and(Predicate<? super T> other);
Predicate<T> or(Predicate<? super T> other);
Predicate<T> negate();
```

Ba phương thức này **trả predicate mới**; chúng không chạy `test` ngay tại thời điểm ghép.

### 4.1. AND: mọi điều kiện phải đúng

```java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> atMostTen = n -> n <= 10;

Predicate<Integer> validQuantity =
    positive.and(atMostTen);

validQuantity.test(5);  // true
validQuantity.test(0);  // false
validQuantity.test(20); // false
```

Tương đương ý nghĩa kết quả:

```text
positive.and(atMostTen)

x → positive.test(x) && atMostTen.test(x)
```

### 4.2. OR: ít nhất một điều kiện đúng

```java
Predicate<String> isAdmin = "admin"::equals;
Predicate<String> isOwner = "owner"::equals;

Predicate<String> elevatedRole =
    isAdmin.or(isOwner);

elevatedRole.test("admin"); // true
elevatedRole.test("owner"); // true
elevatedRole.test("guest"); // false
```

`"admin"::equals` là **bound instance method reference** trên chuỗi `"admin"`. Việc chọn receiver là literal không null cũng giúp xử lý đối số `null`: `"admin".equals(null)` trả `false`.

### 4.3. NOT: phủ định điều kiện

```java
Predicate<String> nonNull = java.util.Objects::nonNull;
Predicate<String> isNull = nonNull.negate();

isNull.test(null); // true
isNull.test("An"); // false
```

Với Java 11 trở lên, có thêm helper tĩnh `Predicate.not(...)`, hữu ích khi truyền vào API:

```java
// Java 11+:
List<String> nonEmpty = names.stream()
    .filter(Predicate.not(String::isEmpty))
    .collect(Collectors.toList());
```

Với Java 8, viết:

```java
List<String> nonEmpty = names.stream()
    .filter(((Predicate<String>) String::isEmpty).negate())
    .collect(Collectors.toList());

// Hoặc đơn giản hơn:
List<String> nonEmptyAgain = names.stream()
    .filter(s -> !s.isEmpty())
    .collect(Collectors.toList());
```

Trong ví dụ trên, `names` cần không chứa `null` trước khi dùng `String::isEmpty`. Nếu có `null`, lọc bằng `Objects::nonNull` trước hoặc tạo một predicate đã xử lý `null`.

## 5. Short-circuit evaluation: thứ tự gọi là một phần hành vi

Với `p.and(q)`, Java đánh giá `p.test(x)` trước; chỉ khi nó trả `true` mới đánh giá `q.test(x)`. Với `p.or(q)`, `q` chỉ chạy nếu `p` trả `false`. Đây là cơ chế **short-circuit** (*đánh giá ngắn mạch*).

### 5.1. AND bảo vệ bước cần điều kiện tiên quyết

```java
Predicate<String> nonNull = java.util.Objects::nonNull;
Predicate<String> nonBlank =
    nonNull.and(s -> !s.trim().isEmpty());

nonBlank.test(null);    // false, không gọi trim()
nonBlank.test("  ");    // false
nonBlank.test("Java");  // true
```

Nếu đảo ngược:

```java
Predicate<String> unsafe =
    ((Predicate<String>) (s -> !s.trim().isEmpty()))
        .and(java.util.Objects::nonNull);

// unsafe.test(null) ném NullPointerException
// vì kiểm tra trim() chạy trước.
```

**AND có tính giao hoán về kết quả boolean khi các predicate thuần, toàn phần và nhận cùng đầu vào**, nhưng đổi thứ tự gọi có thể đổi hành vi lỗi hoặc tác dụng phụ trong Java thực tế.

### 5.2. OR có thể bỏ qua điều kiện sau

```java
List<String> trace = new ArrayList<>();

Predicate<Integer> first = n -> {
    trace.add("first");
    return n > 0;
};

Predicate<Integer> second = n -> {
    trace.add("second");
    return n % 2 == 0;
};

boolean accepted = first.or(second).test(3);
// accepted = true
// trace = ["first"]
```

Ở đây `second` không chạy. Nếu đảo thành `second.or(first)`, trace có thể chứa `["second", "first"]` trong cùng đầu vào. Kết quả boolean có thể giống nhau, nhưng **nhật ký quan sát được khác nhau**.

### 5.3. negate không tự thay đổi thứ tự

```java
Predicate<Integer> isEven = n -> n % 2 == 0;
Predicate<Integer> isOdd = isEven.negate();

isOdd.test(3); // true
isOdd.test(4); // false
```

`negate` phủ định kết quả của predicate gốc. Nó không làm phép kiểm tra trở nên thuần, cũng không tự bắt exception do predicate gốc ném ra.

## 6. Những quy luật logic giúp suy luận về Predicate

Khi `p`, `q`, `r` là **predicate thuần, có kết quả xác định trên miền đầu vào** thì các luật boolean thông thường có thể được dùng để refactor.

Gọi `T` là predicate luôn đúng, `F` là predicate luôn sai:

```text
T(x) = true
F(x) = false
```

Một số luật:

| Luật | Phương trình theo giá trị boolean |
| --- | --- |
| Đơn vị của AND | `p AND T ≈ p` |
| Đơn vị của OR | `p OR F ≈ p` |
| Phần tử hấp thụ AND | `p AND F ≈ F` |
| Phần tử hấp thụ OR | `p OR T ≈ T` |
| Phủ định kép | `NOT (NOT p) ≈ p` |
| De Morgan 1 | `NOT (p AND q) ≈ (NOT p) OR (NOT q)` |
| De Morgan 2 | `NOT (p OR q) ≈ (NOT p) AND (NOT q)` |
| Kết hợp AND | `(p AND q) AND r ≈ p AND (q AND r)` |
| Kết hợp OR | `(p OR q) OR r ≈ p OR (q OR r)` |

Ví dụ:

```java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;

Predicate<Integer> notBoth =
    positive.and(even).negate();

Predicate<Integer> eitherFails =
    positive.negate().or(even.negate());

// Với mọi số nguyên n, hai predicate cho cùng boolean.
```

### 6.1. Hàm luôn đúng và luôn sai

```java
Predicate<String> alwaysTrue = ignored -> true;
Predicate<String> alwaysFalse = ignored -> false;

Predicate<String> nonEmpty = s -> !s.isEmpty();

nonEmpty.and(alwaysTrue).test("x");  // true
nonEmpty.or(alwaysFalse).test("");   // false
```

`alwaysTrue` và `alwaysFalse` có thể đóng vai trò **phần tử trung tính** trong thiết kế bộ lọc động. Ví dụ, bắt đầu bằng `ignored -> true` rồi lần lượt ghép các điều kiện bắt buộc bằng `and`.

### 6.2. Khi nào không được rút gọn theo giá trị boolean?

Xét `p.and(alwaysFalse)`. Về **kết quả trả về**, nó luôn false nếu `p` hoàn tất bình thường. Nhưng Java vẫn gọi `p.test(x)` **trước** khi nhận false từ `alwaysFalse`:

```java
Predicate<Integer> p = n -> {
    System.out.println("đã kiểm tra");
    return n > 0;
};

Predicate<Integer> combined = p.and(ignored -> false);

combined.test(5); // In "đã kiểm tra" rồi mới trả false.
```

Thay cả `combined` bằng `ignored -> false` sẽ bỏ dòng log. Nếu `p` ném exception, hai phiên bản còn khác nhau về việc có ném lỗi hay không.

Do đó các phương trình dùng ký hiệu `≈` phải hiểu là **tương đương theo ngữ nghĩa đã chọn**. Trong phần lõi hàm thuần, ta chủ yếu quan sát giá trị boolean; ở vùng có tác dụng phụ hoặc lỗi, phải bảo toàn những quan sát ấy khi refactor.

### 6.3. Không nhầm tính kết hợp với đổi thứ tự

```text
(p AND q) AND r ≈ p AND (q AND r)
```

Trong trường hợp thông thường, hai cách nhóm trên vẫn có **thứ tự đánh giá p, q, r** với cơ chế short-circuit như nhau. Nhưng:

```text
p AND q   so với   q AND p
```

là phép **đổi thứ tự**. Nó có thể đổi thứ tự side effect, exception và chi phí thực thi. Không được lấy luật kết hợp làm lý do để hoán đổi hai predicate tùy ý.

## 7. BiPredicate<T, U>: biểu diễn điều kiện trên hai giá trị

`BiPredicate<T, U>` có phương thức SAM:

```java
boolean test(T first, U second);
```

Ký pháp mô hình:

```text
BiPredicate<T, U> ≈ (T, U) → Boolean
```

Nó phù hợp với điều kiện có **hai vai trò đầu vào độc lập**, chẳng hạn:

- Một văn bản có bắt đầu bằng tiền tố đã cho không?
- Người dùng có quyền thực hiện một hành động cụ thể không?
- Mức giá của một đơn hàng có nằm dưới ngưỡng được truyền vào không?
- Hai chuỗi có bằng nhau theo một quy tắc so sánh không?

### 7.1. Lambda hai tham số

```java
BiPredicate<String, String> startsWith =
    (text, prefix) -> text.startsWith(prefix);

startsWith.test("Functional", "Fun"); // true
startsWith.test("Functional", "Java"); // false
```

Ở đây `text` và `prefix` được cung cấp **tại thời điểm gọi** `test`. Khác với `Predicate<String>` cố định tiền tố, cùng một `BiPredicate` có thể kiểm tra nhiều tiền tố.

### 7.2. Method reference phù hợp

```java
BiPredicate<String, String> startsWith =
    String::startsWith;

BiPredicate<String, String> equalsIgnoreCase =
    String::equalsIgnoreCase;

startsWith.test("Java", "Ja"); // true
equalsIgnoreCase.test("An", "an"); // true
```

Cả hai là **unbound instance method reference**:

```text
String::startsWith

(text, prefix) -> text.startsWith(prefix)
```

Đối số thứ nhất làm receiver; đối số thứ hai là tham số truyền vào phương thức `startsWith`.

### 7.3. BiPredicate không phải BiFunction<T,U,Boolean>

```java
BiPredicate<String, String> same =
    String::equalsIgnoreCase;

BiFunction<String, String, Boolean> sameAsFunction =
    (a, b) -> a.equalsIgnoreCase(b);
```

Cả hai cùng mô tả một quan hệ boolean, nhưng `BiPredicate.test` trả primitive `boolean` và có các combinator `and`, `or`, `negate`. `BiFunction.apply` trả kiểu generic `Boolean`, có thể phát sinh boxing và không mang sẵn API ghép điều kiện.

**Phương thức chuyên biệt giúp thể hiện ý định**: quan hệ đúng/sai giữa hai giá trị nên được biểu diễn bằng `BiPredicate` khi phù hợp.

## 8. Hợp thành BiPredicate và kiểm soát thứ tự kiểm tra

`BiPredicate<T, U>` cũng cung cấp:

```java
BiPredicate<T, U> and(
    BiPredicate<? super T, ? super U> other
);

BiPredicate<T, U> or(
    BiPredicate<? super T, ? super U> other
);

BiPredicate<T, U> negate();
```

Ngữ nghĩa giống Predicate nhưng mỗi phép kiểm tra nhận **cùng một cặp đầu vào**.

### 8.1. Ví dụ kiểm tra số trong khoảng

```java
BiPredicate<Integer, Integer> lessThan =
    (value, limit) -> value < limit;

BiPredicate<Integer, Integer> nonNegative =
    (value, ignoredLimit) -> value >= 0;

BiPredicate<Integer, Integer> withinLimit =
    nonNegative.and(lessThan);

withinLimit.test(5, 10);  // true
withinLimit.test(-1, 10); // false
withinLimit.test(11, 10); // false
```

Cả hai predicate đều nhận `(value, limit)`. Predicate thứ hai không dùng `limit`, nhưng vẫn phải có chữ ký hai tham số để kết hợp.

### 8.2. Ví dụ mô hình quyền truy cập

```java
enum Action {
    READ, WRITE, DELETE
}

final class Account {
    final boolean active;
    final boolean admin;

    Account(boolean active, boolean admin) {
        this.active = active;
        this.admin = admin;
    }
}

BiPredicate<Account, Action> activeAccount =
    (account, action) -> account.active;

BiPredicate<Account, Action> allowedAction =
    (account, action) ->
        action == Action.READ || account.admin;

BiPredicate<Account, Action> canPerform =
    activeAccount.and(allowedAction);

Account member = new Account(true, false);
Account admin = new Account(true, true);

canPerform.test(member, Action.READ);   // true
canPerform.test(member, Action.DELETE); // false
canPerform.test(admin, Action.DELETE);  // true
```

`BiPredicate<Account, Action>` diễn đạt đúng quan hệ: **quyền không chỉ phụ thuộc người dùng mà còn phụ thuộc hành động**.

Mô hình chỉ nhằm minh họa cách ghép điều kiện. Hệ thống phân quyền thật còn có vai trò, đối tượng tài nguyên, trạng thái tài khoản, tenant, chính sách mặc định từ chối và dữ liệu quyền cập nhật liên tục. Đừng xem hai boolean `active/admin` là cơ chế bảo mật đủ dùng.

### 8.3. Đừng quên đối số null

Nếu `account == null`, `activeAccount.test(account, action)` sẽ ném `NullPointerException`. Có thể đưa bước bảo vệ vào đầu chuỗi:

```java
BiPredicate<Account, Action> nonNullInputs =
    (account, action) -> account != null && action != null;

BiPredicate<Account, Action> safeCanPerform =
    nonNullInputs.and(canPerform);

safeCanPerform.test(null, Action.READ); // false
```

Cách này dùng short-circuit để không chạy `canPerform` khi đầu vào không hợp lệ. Trong một hệ thống nghiêm ngặt, có thể lựa chọn kiểm tra `null` ngay khi tạo giá trị miền, thay vì để mọi predicate tự xử lý.

## 9. Từ BiPredicate sang Predicate: cố định một đối số

Khi điều kiện có hai đối số nhưng một đối số đã biết trước, ta có thể tạo một `Predicate` một đối số. Đây là dạng **partial application** ở mức ý tưởng.

Giả sử:

```java
BiPredicate<String, String> startsWith =
    String::startsWith;
```

Ta muốn một predicate kiểm tra tiền tố `"ERR"`:

```java
String prefix = "ERR";

Predicate<String> isErrorCode =
    text -> startsWith.test(text, prefix);

isErrorCode.test("ERR-001"); // true
isErrorCode.test("OK-001");  // false
```

`prefix` được **capture** trong lambda. Biến local bị capture phải là `final` hoặc **effectively final** theo quy tắc Java, tức không bị gán lại sau khi xác lập giá trị.

### 9.1. Cố định đúng đối số

Cùng `BiPredicate<String, String> startsWith`:

```java
Predicate<String> beginsWithErr =
    text -> startsWith.test(text, "ERR");

Predicate<String> isPrefixOfErrorWord =
    prefix -> startsWith.test("ERROR", prefix);
```

Hai predicate có nghĩa khác nhau:

- `beginsWithErr.test("ERR-42")` hỏi văn bản **có bắt đầu bằng "ERR"** không.
- `isPrefixOfErrorWord.test("ERR")` hỏi chuỗi `"ERR"` **có là tiền tố của "ERROR"** không.

Không nên nhầm `"ERR"::startsWith` với `text -> text.startsWith("ERR")`. Method reference bound:

```java
Predicate<String> startsInErrorWord =
    "ERROR"::startsWith;
```

tương đương `prefix -> "ERROR".startsWith(prefix)`: receiver cố định là `"ERROR"`, **không phải prefix cố định**.

### 9.2. Helper tổng quát cho việc cố định đối số

```java
static <T, U> Predicate<T> bindSecond(
    BiPredicate<T, U> relation,
    U fixedSecond
) {
    return first -> relation.test(first, fixedSecond);
}

static <T, U> Predicate<U> bindFirst(
    BiPredicate<T, U> relation,
    T fixedFirst
) {
    return second -> relation.test(fixedFirst, second);
}
```

Ứng dụng:

```java
BiPredicate<String, String> startsWith =
    String::startsWith;

Predicate<String> startsWithErr =
    bindSecond(startsWith, "ERR");

Predicate<String> isPrefixOfError =
    bindFirst(startsWith, "ERROR");
```

Khi helper trả một `Predicate`, nó rất thuận tiện để đưa vào các API như `Stream.filter` vốn nhận **một** phần tử tại mỗi lần kiểm tra.

**Giới hạn:** Java hỗ trợ lambda capture nhưng không có cú pháp áp dụng một phần tổng quát như trong mọi ngôn ngữ FP; helper chỉ là cách biểu diễn thủ công. Nếu đối tượng được capture là mutable, predicate có thể thấy trạng thái mới của đối tượng ấy.

## 10. Predicate trong Stream: lọc và kiểm tra tập dữ liệu

`Stream.filter` nhận `Predicate<? super T>` và giữ những phần tử có `test` trả `true`:

```java
List<String> raw = Arrays.asList(
    "  Java  ",
    "",
    "Hàm",
    null,
    "  "
);

Predicate<String> nonNull = Objects::nonNull;
Predicate<String> nonBlank =
    nonNull.and(s -> !s.trim().isEmpty());

List<String> cleaned = raw.stream()
    .filter(nonBlank)
    .map(String::trim)
    .collect(Collectors.toList());

// cleaned = ["Java", "Hàm"]
```

Các bước đọc theo thứ tự:

1. `filter(nonBlank)` bỏ `null` và chuỗi rỗng/sau trim rỗng.
2. `map(String::trim)` biến đổi nội dung phần tử còn lại.
3. `collect(...)` là terminal operation để tạo kết quả.

**`filter` và `map` giải quyết hai bài toán khác nhau.** `filter` quyết định phần tử nào được giữ; `map` biến đổi giá trị phần tử. Không nên gọi predicate qua `map` nếu mục tiêu là bỏ phần tử không đạt điều kiện.

### 10.1. anyMatch, allMatch và noneMatch

Các terminal operation này trả `boolean`, dựa trên cùng mô hình `Predicate`:

```java
List<Integer> values = Arrays.asList(2, 4, 7);

Predicate<Integer> even = n -> n % 2 == 0;

values.stream().anyMatch(even);  // true: có ít nhất một số chẵn
values.stream().allMatch(even);  // false: không phải tất cả đều chẵn
values.stream().noneMatch(even); // false: vẫn có số chẵn
```

Các operation này có thể **dừng sớm** khi đã xác định kết quả:

- `anyMatch` dừng khi tìm thấy một phần tử thỏa.
- `allMatch` dừng khi tìm thấy một phần tử không thỏa.
- `noneMatch` dừng khi tìm thấy một phần tử thỏa.

Với stream **rỗng**:

```java
List<Integer> empty = Collections.emptyList();

empty.stream().anyMatch(even);  // false
empty.stream().allMatch(even);  // true
empty.stream().noneMatch(even); // true
```

`allMatch` trên tập rỗng trả `true` theo nguyên tắc **đúng một cách rỗng** (*vacuous truth*); không có phần tử nào làm sai mệnh đề “mọi phần tử đều chẵn”. Đây là kết quả dễ gây bất ngờ và cần kiểm thử khi nghiệp vụ yêu cầu danh sách **không được rỗng**.

### 10.2. Terminal operation và lazy evaluation

`Stream.filter` là **intermediate operation**: xây pipeline nhưng thông thường **chưa kiểm tra từng phần tử ngay**. Công việc diễn ra khi terminal operation như `collect`, `count` hoặc `anyMatch` yêu cầu dữ liệu.

```java
Stream<String> pipeline = raw.stream()
    .filter(Objects::nonNull)
    .map(String::trim);

// Đến đây chưa cần duyệt toàn bộ raw.

long count = pipeline.count();
// Terminal operation tiêu thụ stream.
```

Với stream của Java, một số terminal operation có thể tối ưu hoặc bỏ qua những bước không cần thiết theo đặc tả. **Không dựa vào side effect trong predicate để thực hiện công việc bắt buộc**; pipeline có thể dừng sớm, được tối ưu hoặc chạy song song tùy hoàn cảnh.

Một stream đã được tiêu thụ không được dùng lại như một stream mới; muốn chạy truy vấn khác, tạo stream mới từ nguồn.

## 11. Predicate trong Optional và Collection

### 11.1. Optional.filter: lọc khi có giá trị

`Optional<T>` dùng để biểu diễn một giá trị có thể vắng mặt. `Optional.filter` nhận predicate, chỉ kiểm tra khi có giá trị:

```java
Optional<String> maybeName = Optional.of("  An  ");

Optional<String> valid = maybeName
    .map(String::trim)
    .filter(s -> s.length() >= 2);

System.out.println(valid.orElse("không hợp lệ")); // "An"

Optional<String> missing = Optional.empty();

Optional<String> stillMissing =
    missing.filter(s -> s.length() >= 2);

// stillMissing = Optional.empty()
```

Nếu `Optional` rỗng, predicate không được gọi. Nếu predicate trả false, `Optional` chuyển thành rỗng; nếu trả true, nó giữ giá trị đang có.

**Phân biệt:** `Optional.filter` không trả mô tả nguyên nhân thất bại; nếu cần phân biệt “trống”, “quá ngắn” và “định dạng sai”, nên thiết kế kiểu lỗi rõ ràng hơn, chẳng hạn `Result` hoặc một đối tượng validation.

### 11.2. Collection.removeIf: một API có tác dụng phụ

`Collection.removeIf` cũng nhận `Predicate` nhưng **xóa trực tiếp** các phần tử thỏa điều kiện khỏi collection mutable:

```java
List<Integer> numbers =
    new ArrayList<>(Arrays.asList(1, 2, 3, 4));

numbers.removeIf(n -> n % 2 == 0);

System.out.println(numbers); // [1, 3]
```

So sánh với cách tạo danh sách mới:

```java
List<Integer> source = Arrays.asList(1, 2, 3, 4);

List<Integer> oddNumbers = source.stream()
    .filter(n -> n % 2 != 0)
    .collect(Collectors.toList());

// source vẫn có [1, 2, 3, 4].
// oddNumbers là danh sách mới [1, 3].
```

Cùng một `Predicate<Integer>` có thể được truyền vào hai API, nhưng **tác dụng của API bao ngoài khác nhau**. Trong tư duy functional core – imperative shell, có thể ưu tiên phép lọc tạo dữ liệu mới trong lõi, còn mutation có kiểm soát xảy ra ở ranh giới thích hợp.

## 12. Predicate nguyên thủy: IntPredicate, LongPredicate và DoublePredicate

Dùng `Predicate<Integer>` với nhiều phần tử nguyên thủy có thể phát sinh **boxing/unboxing**. Java cung cấp các interface chuyên dụng:

```java
IntPredicate even = n -> n % 2 == 0;
LongPredicate positiveId = id -> id > 0L;
DoublePredicate finite =
    value -> Double.isFinite(value);
```

Các SAM:

```text
IntPredicate    : int    → boolean  qua test(int)
LongPredicate   : long   → boolean  qua test(long)
DoublePredicate : double → boolean  qua test(double)
```

Các interface này cũng hỗ trợ `and`, `or`, `negate` với cùng ngữ nghĩa short-circuit.

### 12.1. Ứng dụng với IntStream

```java
IntPredicate positive = n -> n > 0;
IntPredicate even = n -> n % 2 == 0;

IntPredicate positiveEven = positive.and(even);

int[] selected = IntStream.rangeClosed(-2, 8)
    .filter(positiveEven)
    .toArray();

// selected = [2, 4, 6, 8]
```

`IntStream.filter` nhận `IntPredicate`, tránh việc bọc từng phần tử `int` thành `Integer` như một số pipeline trên `Stream<Integer>`.

### 12.2. Đừng lẫn kiểm tra số thực với yêu cầu nghiệp vụ

```java
DoublePredicate finiteOnly =
    Double::isFinite; // Chỉ kiểm tra hữu hạn, chưa kiểm tra > 0.
```

Nếu mục đích là số dương hữu hạn, cần thêm điều kiện:

```java
DoublePredicate positiveFinite =
    finiteOnly.and(value -> value > 0.0);
```

Phép kiểm tra hữu hạn riêng lẻ chưa bảo đảm số dương; chỉ phiên bản ghép hai điều kiện mới biểu diễn đúng “dương và hữu hạn”.

Với tiền tệ, không nên vì tiện dùng `DoublePredicate` mà coi `double` là lựa chọn luôn chính xác. Dữ liệu tiền thường cần biểu diễn bằng số nguyên đơn vị nhỏ hoặc `BigDecimal` theo chính sách nghiệp vụ.

## 13. Tình huống thiết kế: nhiều điều kiện của một đơn hàng

Giả sử cần kiểm tra một đơn hàng trước khi đưa vào bước xử lý tiếp theo. Các yêu cầu mẫu:

- Khách hàng đang hoạt động.
- Số lượng từ 1 đến 10.
- Tổng tiền không vượt mức trần áp dụng cho kênh bán hàng.
- Không đánh dấu rủi ro cần kiểm tra thủ công.

Ta có thể mô hình hóa điều kiện bằng `Predicate<Order>` và quan hệ với ngưỡng bằng `BiPredicate<Order, Long>`.

### 13.1. Mã Java hoàn chỉnh có thể chạy

Ví dụ sau là một chương trình độc lập tương thích Java 8, đặt trong tệp `PredicateDemo.java`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.function.BiPredicate;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class PredicateDemo {

    static final class Order {
        final String id;
        final int quantity;
        final long totalCents;
        final boolean activeCustomer;
        final boolean flaggedForReview;

        Order(
            String id,
            int quantity,
            long totalCents,
            boolean activeCustomer,
            boolean flaggedForReview
        ) {
            this.id = id;
            this.quantity = quantity;
            this.totalCents = totalCents;
            this.activeCustomer = activeCustomer;
            this.flaggedForReview = flaggedForReview;
        }

        @Override
        public String toString() {
            return id;
        }
    }

    public static void main(String[] args) {
        Predicate<Order> customerActive =
            order -> order.activeCustomer;

        Predicate<Order> quantityValid =
            order -> order.quantity >= 1 &&
                     order.quantity <= 10;

        Predicate<Order> needsReview =
            order -> order.flaggedForReview;

        BiPredicate<Order, Long> withinBudget =
            (order, limitCents) ->
                order.totalCents >= 0L &&
                order.totalCents <= limitCents;

        long budgetCents = 200_000L;

        // Cố định tham số thứ hai của BiPredicate.
        Predicate<Order> budgetAccepted =
            order -> withinBudget.test(order, budgetCents);

        Predicate<Order> eligible =
            customerActive
                .and(quantityValid)
                .and(budgetAccepted)
                .and(needsReview.negate());

        List<Order> orders = Arrays.asList(
            new Order("A", 2, 120_000L, true, false),
            new Order("B", 20, 90_000L, true, false),
            new Order("C", 1, 300_000L, true, false),
            new Order("D", 3, 80_000L, false, false),
            new Order("E", 1, 50_000L, true, true)
        );

        List<Order> accepted = orders.stream()
            .filter(eligible)
            .collect(Collectors.toList());

        System.out.println(accepted); // [A]

        boolean hasRejected =
            orders.stream().anyMatch(eligible.negate());

        System.out.println(hasRejected); // true
    }
}
```

Đoạn mã đặt những quy tắc nghiệp vụ thành **hàm nhỏ, đặt tên rõ ràng**. Một quy tắc lớn `eligible` được tạo bằng các phép nối `and` và `negate`, không phải sao chép một biểu thức `if` dài ở mọi nơi.

### 13.2. Khi nào cách này có lợi?

Nếu thêm một chính sách mới, chẳng hạn chỉ cho phép một nhóm khu vực, ta có thể bổ sung `Predicate<Order>` riêng rồi ghép vào pipeline, viết unit test cho nó và kiểm tra kết quả chung.

Nhưng với ba điều kiện rất đơn giản dùng đúng một nơi, một hàm `boolean isEligible(Order order)` thông thường có thể dễ hiểu hơn hàng loạt biến callback. **Không nên trừu tượng hóa chỉ để tăng số lượng `Predicate`**.

### 13.3. Predicate trả boolean, không mô tả nguyên nhân

Trong chương trình trên, một đơn không đạt `eligible` có thể do nhiều lý do. Kết quả `false` **không cho biết lý do cụ thể**. Nếu giao diện cần thông báo “số lượng vượt giới hạn” hoặc “khách hàng bị khóa”, có thể:

- Dùng hàm kiểm tra trả một **kiểu tổng** như `Result<Order, OrderError>`.
- Trả danh sách lỗi từ nhiều kiểm tra độc lập.
- Tách một hàm chẩn đoán trả mã lỗi có tên thay vì suy luận từ boolean chung.

`Predicate` đặc biệt phù hợp cho câu hỏi **có giữ phần tử, có cho phép đi tiếp hay không**. Nó không phải mô hình đầy đủ cho mọi dạng validation.

## 14. Tính thuần, trạng thái, ngoại lệ và thread-safety

Cú pháp lambda hoặc `Predicate` **không tự bảo đảm hàm thuần**. Một predicate có thể truy vấn thời gian, gọi mạng, sửa state hoặc ném ngoại lệ.

### 14.1. Predicate có đầu vào ẩn

```java
Predicate<String> isWeekendPromo = code ->
    System.currentTimeMillis() < 2_000_000_000_000L &&
    code.startsWith("PROMO");
```

Với cùng `code`, kết quả có thể thay đổi theo đồng hồ. Vì vậy, nó không có tính xác định chỉ từ tham số `code`.

Một cách thiết kế dễ kiểm thử hơn là đưa thời điểm vào quy tắc:

```java
BiPredicate<String, Long> validBeforeDeadline =
    (code, nowMs) ->
        code.startsWith("PROMO") &&
        nowMs < 2_000_000_000_000L;

// Test với thời gian cố định:
validBeforeDeadline.test("PROMO-01", 1_900_000_000_000L);
```

Lớp ngoài quyết định lấy `nowMs` từ `Clock` hay API runtime. Phần lõi chỉ nhận các giá trị đã có, thuận tiện cho kiểm thử quyết định.

### 14.2. Predicate ghi log hoặc sửa collection

```java
List<Integer> visited = new ArrayList<>();

Predicate<Integer> recordAndCheck = value -> {
    visited.add(value);             // Mutation.
    return value > 0;
};

recordAndCheck.test(3); // true
visited;                // [3]
```

Nếu một pipeline short-circuit, predicate có thể không chạy trên toàn bộ phần tử. Với stream song song, state mutable được chia sẻ còn có thể gây race hoặc kết quả khó dự đoán. Tránh dựa vào `Predicate` để đảm bảo mọi phần tử được ghi log; nếu bắt buộc cần log, hãy thiết kế ranh giới quan sát riêng.

### 14.3. Null và exception cần hợp đồng rõ

```java
Predicate<String> tooLong =
    text -> text.length() > 20;

// tooLong.test(null) ném NullPointerException.
```

Có ít nhất hai chính sách hợp lý:

- **Cấm null:** xác thực đầu vào ở ranh giới, tài liệu nêu rõ tiền điều kiện và giữ predicate đơn giản.
- **Cho phép null:** thêm predicate `Objects::nonNull` hoặc dùng một kiểu biểu diễn trạng thái thiếu dữ liệu.

Tương tự, predicate phân tích chuỗi bằng `Integer.parseInt` có thể ném `NumberFormatException`. Nếu cần giải thích lỗi, nên định nghĩa kết quả có kiểu thay vì giả định một predicate trả `false` cho mọi dạng thất bại.

### 14.4. Captured mutable object và nhiều luồng

```java
List<String> allowed = new ArrayList<>();
allowed.add("READ");

Predicate<String> isAllowed = allowed::contains;

allowed.add("WRITE");

isAllowed.test("WRITE"); // true
```

Dù biến local `allowed` là effectively final, **nội dung object vẫn mutable**. Predicate có thể trả kết quả khác theo thời gian, và truy cập đồng thời cần có chính sách thread-safety phù hợp. Lambda capture **tham chiếu**, không tự tạo bản sao dữ liệu.

Nếu quy tắc phải bất biến, có thể sao chép vào một cấu trúc dữ liệu được bảo vệ và không cho sửa từ bên ngoài, sau đó dùng predicate đọc cấu trúc ấy.

## 15. Quy tắc thiết kế để Predicate dễ đọc và dễ kiểm thử

Một số thói quen giúp điều kiện trở thành công cụ thiết kế thay vì mã trừu tượng khó hiểu:

1. **Đặt tên theo câu hỏi:** `isActive`, `hasText`, `withinLimit`, `canDelete`; tránh `predicate1` hoặc `checkSomething`.
2. **Mỗi predicate làm một việc:** tách điều kiện độc lập trước khi ghép; dễ viết bài kiểm thử trường hợp biên.
3. **Thứ tự ghép có chủ đích:** đưa kiểm tra tiền điều kiện lên trước thao tác có thể ném lỗi; cân nhắc độ đắt của kiểm tra.
4. **Không lén thực hiện I/O trong điều kiện:** chuyển dữ liệu môi trường thành đầu vào tường minh ở mức nghiệp vụ.
5. **Không dùng boolean để che giấu lỗi cần giải thích:** dùng một kiểu kết quả khác nếu người dùng cần biết lý do.
6. **Dùng `BiPredicate` khi có hai vai trò:** đừng đóng gói cả hai đối số vào một chuỗi hoặc biến toàn cục không cần thiết.
7. **Chọn specialized primitive interface khi có ích:** `IntPredicate`/`LongPredicate`/`DoublePredicate` phù hợp với pipeline số nguyên thủy.
8. **Đọc hợp đồng API sử dụng predicate:** `filter`, `removeIf` và `anyMatch` tiêu thụ cùng loại predicate nhưng có hành vi, thời điểm và tác dụng khác nhau.
9. **Kiểm thử miền đầu vào đúng:** gồm `null`, ranh giới, tập rỗng, dữ liệu không hợp lệ, các nhánh short-circuit nếu chúng là yêu cầu.
10. **Ưu tiên mã rõ hơn mã ngắn:** lambda có điều kiện đơn giản thường dễ đọc hơn một chuỗi `::` hoặc combinator dùng sai ngữ nghĩa.

### 15.1. Generic và đối biến trong đối số

API của `Predicate<T>.and` nhận `Predicate<? super T>`, nghĩa là predicate thứ hai có thể kiểm tra một kiểu **bao quát hơn** `T`. Ví dụ, `CharSequence` là supertype của `String`:

```java
Predicate<String> nonNullString = Objects::nonNull;
Predicate<CharSequence> notEmptySequence =
    sequence -> sequence.length() > 0;

// Predicate<CharSequence> được nhận bởi and của Predicate<String>.
Predicate<String> safeNonEmpty =
    nonNullString.and(notEmptySequence);

safeNonEmpty.test(null);    // false; không gọi length().
safeNonEmpty.test("");      // false
safeNonEmpty.test("Java");  // true
```

Thứ tự `nonNullString.and(notEmptySequence)` vừa hợp kiểu, vừa bảo vệ phép gọi `length()` khi gặp null. Đảo thành `notEmptySequence.and(nonNullString)` thì ngoài việc kết quả có kiểu `Predicate<CharSequence>`, bước kiểm tra null còn chạy **quá muộn**. **Generic variance và short-circuit là hai vấn đề khác nhau:** hợp kiểu không bảo đảm đúng thứ tự điều kiện tiên quyết.

## 16. Kiểm thử tính chất và các trường hợp biên

Khi predicate được dùng nhiều nơi, các bài kiểm thử nên tập trung vào **ý nghĩa của điều kiện**, không chỉ chuyện nó có trả `true` cho một dữ liệu mẫu hay không.

### 16.1. Bài kiểm thử đơn giản không cần thư viện ngoài

```java
import java.util.function.Predicate;

public class PredicateTestDemo {
    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Predicate<Integer> positive = n -> n > 0;
        Predicate<Integer> even = n -> n % 2 == 0;
        Predicate<Integer> positiveEven = positive.and(even);

        check(positiveEven.test(2), "2 phải được chấp nhận");
        check(!positiveEven.test(3), "3 không chẵn");
        check(!positiveEven.test(-2), "-2 không dương");
        check(!positiveEven.test(0), "0 không dương");

        // Kiểm tra De Morgan theo kết quả boolean.
        for (int n = -10; n <= 10; n++) {
            boolean left =
                positive.and(even).negate().test(n);
            boolean right =
                positive.negate().or(even.negate()).test(n);

            check(left == right, "Sai De Morgan tại " + n);
        }
    }
}
```

Kiểm thử hữu hạn cho ta **bằng chứng trên tập mẫu**, không phải chứng minh hình thức cho toàn miền số nguyên. Với các predicate thuần được xây từ phép logic boolean thông thường, ta có thể suy luận luật từ bảng chân trị và định nghĩa short-circuit.

### 16.2. Bảng chân trị của AND và OR

| `p(x)` | `q(x)` | `p.and(q).test(x)` | `p.or(q).test(x)` |
| --- | --- | --- | --- |
| `false` | `false` | `false` | `false` |
| `false` | `true` | `false` | `true` |
| `true` | `false` | `false` | `true` |
| `true` | `true` | `true` | `true` |

Bảng chân trị chứng minh quan hệ **giữa các giá trị boolean**, nhưng không thể hiện số lần gọi callback hay thứ tự side effect. Đó là lý do các luật thay thế chương trình cần thêm giả định về ngữ nghĩa quan sát được.

### 16.3. BiPredicate cần kiểm tra hai chiều dữ liệu

Với `BiPredicate<String, String> startsWith`, các trường hợp nên gồm:

```java
BiPredicate<String, String> startsWith = String::startsWith;

startsWith.test("Functional", "Fun"); // true
startsWith.test("Functional", "fun"); // false
startsWith.test("ABC", "");           // true
startsWith.test("", "A");            // false
```

Nếu phải xử lý `null`, hãy kiểm tra theo chính sách đã chọn. Không nên “tự động” coi mọi chuỗi null là false nếu yêu cầu nghiệp vụ khác.

## 17. Những nhầm lẫn phổ biến

1. **“Predicate là giá trị boolean.”** Không đúng: `Predicate<T>` là **hàm** được gọi bằng `test(T)`; kết quả của một lần gọi mới là boolean.
2. **“Predicate và Function<T,Boolean> là cùng kiểu.”** Không đúng: SAM, boxing và các phương thức kết hợp khác nhau.
3. **“`and`/`or` chạy ngay khi ghép.”** Sai: chúng trả predicate mới; điều kiện được đánh giá khi gọi `test` hoặc khi API tiêu thụ nó.
4. **“AND và OR luôn đánh giá cả hai bên.”** Sai: Java dùng short-circuit.
5. **“Đổi thứ tự hai Predicate không bao giờ ảnh hưởng hành vi.”** Sai nếu có `null`, exception, log, mutation hoặc chi phí thực thi khác nhau.
6. **“BiPredicate chỉ là Predicate có hai tên.”** Sai: `BiPredicate<T,U>` thực sự nhận **hai đối số tại mỗi lần test** và thích hợp cho quan hệ giữa hai giá trị.
7. **“`String::startsWith` và `"ERR"::startsWith` giống nhau.”** Sai: một reference dùng receiver đến từ tham số đầu tiên; một reference cố định receiver là `"ERR"`.
8. **“`Optional.filter` có thể trả lý do không hợp lệ.”** Không trực tiếp; nó chỉ giữ giá trị hoặc trở thành `Optional.empty()`.
9. **“`Stream.filter` xóa phần tử khỏi collection gốc.”** Không: nó tạo một pipeline chọn phần tử. `removeIf` mới trực tiếp thay đổi collection mutable.
10. **“`allMatch` với tập rỗng phải là false.”** Sai: kết quả là `true` theo logic vị từ trên tập rỗng.
11. **“Hàm dùng Predicate mặc nhiên là thuần.”** Sai: callback có thể đọc thời gian, sửa state, ném exception hoặc gọi API.
12. **“Nếu predicate là lambda thì chạy song song an toàn.”** Không đúng: thread-safety phụ thuộc state đã capture, thao tác thực hiện và cách sử dụng stream.
13. **“`DoublePredicate` bảo đảm mọi phép kiểm tra tài chính chính xác.”** Sai: biểu diễn `double` và quy tắc làm tròn cần được xem xét riêng.
14. **“Không dùng Predicate thì không phải lập trình hàm.”** Sai: viết hàm thuần `boolean isEligible(Order)` vẫn hoàn toàn có thể theo tư duy FP.
15. **“Một false đủ để mô tả mọi lỗi.”** Không đúng nếu nghiệp vụ cần phân biệt lý do; khi đó nên dùng kiểu kết quả rõ ràng.

## 18. Bài tập thực hành

**Bài 1 — Định nghĩa.** Viết `Predicate<Integer> isPositive` và `Predicate<Integer> isEven`. Dùng `and` tạo predicate nhận số nguyên dương chẵn. Thử `-2`, `0`, `3`, `4`.

**Bài 2 — Phủ định và điều kiện rỗng.** Viết `Predicate<String> hasText` nhận false nếu đầu vào `null` hoặc chỉ chứa khoảng trắng. Tạo `isMissingText = hasText.negate()`. Dự đoán kết quả cho `null`, `""`, `"  "` và `" An "`.

**Bài 3 — Short-circuit.** Cho:

```java
Predicate<String> a = Objects::nonNull;
Predicate<String> b = s -> s.length() > 3;
```

Hãy so sánh `a.and(b).test(null)` với `b.and(a).test(null)`. Giải thích vì sao một biểu thức trả false còn biểu thức kia ném exception.

**Bài 4 — De Morgan.** Viết hai cách biểu diễn “không đồng thời là số dương và số chẵn”: `positive.and(even).negate()` và `positive.negate().or(even.negate())`. Kiểm tra trên ít nhất sáu số nguyên rồi giải thích điều kiện cần để coi chúng tương đương về hành vi chương trình.

**Bài 5 — BiPredicate.** Viết `BiPredicate<String, String> contains` kiểm tra văn bản có chứa đoạn con. Dùng `String::contains` nếu phù hợp và nêu vai trò của từng đối số.

**Bài 6 — Bind đối số.** Từ `BiPredicate<String, String> startsWith = String::startsWith`, tạo `Predicate<String> startsWithAPI` kiểm tra tiền tố `"API-"`. Giải thích vì sao `"API-"::startsWith` không làm đúng việc này.

**Bài 7 — Stream match.** Với `[1, 3, 5]` và predicate `even`, tính `anyMatch`, `allMatch`, `noneMatch`. Làm lại với stream rỗng và giải thích trường hợp `allMatch`.

**Bài 8 — Optional và Collection.** Một `Optional<String>` chứa `"  An  "`. Hãy trim rồi filter chỉ giữ chuỗi có ít nhất hai ký tự. So sánh với `removeIf` trên một `List<String>` về khả năng làm thay đổi dữ liệu gốc.

**Bài 9 — Quyền truy cập.** Viết `BiPredicate<Account, Action>` kiểm tra account đang hoạt động và action là `READ` hoặc account là admin. Thêm điều kiện từ chối account `null` bằng short-circuit.

**Bài 10 — Phân biệt boolean với lỗi.** Một biểu mẫu cần thông báo cả lỗi email và lỗi tuổi. Vì sao chỉ dùng `Predicate<Form>` có thể không đáp ứng? Đề xuất một mô hình dữ liệu trả các lỗi cụ thể.

**Bài 11 — Nguyên thủy.** Viết `IntPredicate` kiểm tra số nguyên trong khoảng `[1,100]` và dùng với `IntStream.rangeClosed(0, 105)`. Vì sao có thể chọn `IntPredicate` thay vì `Predicate<Integer>`?

**Bài 12 — Kiểm thử.** Với một predicate kiểm tra đơn giá dương, liệt kê ít nhất năm ca test gồm số bằng 0, âm, dương và biên dữ liệu. Nếu dùng `double`, cần cân nhắc những trường hợp đặc biệt nào?

### Gợi ý đáp án

- **Bài 1:** `isPositive = n -> n > 0`, `isEven = n -> n % 2 == 0`, `both = isPositive.and(isEven)`. Chỉ `4` trong nhóm mẫu được chấp nhận.
- **Bài 2:** `hasText = s -> s != null && !s.trim().isEmpty()`. `isMissingText` true cho `null`, chuỗi rỗng và chuỗi chỉ có khoảng trắng; false cho `" An "`.
- **Bài 3:** `a.and(b)` dừng khi `a` false; `b.and(a)` gọi `b` trước và ném `NullPointerException` tại `length()`.
- **Bài 4:** Hai biểu thức cho cùng boolean với predicate thuần. Không tự suy ra tương đương về log, exception hoặc thứ tự gọi nếu có side effect.
- **Bài 5:** `BiPredicate<String,String> contains = String::contains`. Tham số đầu là receiver text, tham số sau là chuỗi cần tìm (kiểu `CharSequence` tương thích với `String`).
- **Bài 6:** `text -> startsWith.test(text, "API-")`. `"API-"::startsWith` sẽ hỏi `"API-"` có bắt đầu bằng tham số truyền vào không.
- **Bài 7:** Với `[1,3,5]`: `anyMatch=false`, `allMatch=false`, `noneMatch=true`. Với tập rỗng: `false`, `true`, `true`.
- **Bài 8:** `optional.map(String::trim).filter(s -> s.length() >= 2)`; `removeIf` có thể thay đổi trực tiếp collection mutable.
- **Bài 9:** `active.and((a, action) -> action == READ || a.admin)`, với kiểm tra `account != null && action != null` đặt trước.
- **Bài 10:** Dùng `Validation<FormData, List<ValidationError>>` hoặc một kiểu kết quả chứa tập lỗi, để báo đồng thời các kiểm tra độc lập.
- **Bài 11:** `IntPredicate range = n -> n >= 1 && n <= 100`; dùng `IntStream.filter(range)`. Tránh boxing/unboxing từng `int` trong pipeline.
- **Bài 12:** Kiểm tra 0, số âm, số dương, giá trị rất nhỏ và rất lớn; với `double` cần xét `NaN`, `Infinity`, `-Infinity` và giới hạn làm tròn.

## Kết luận

**`Predicate<T>` biểu diễn điều kiện trên một giá trị, còn `BiPredicate<T,U>` biểu diễn quan hệ đúng/sai giữa hai giá trị.** Chúng là những functional interface quan trọng để biến điều kiện thành hành vi có thể truyền, đặt tên, tái sử dụng và hợp thành bằng `and`, `or`, `negate`. Khi kết hợp với Stream, Optional và các API khác, cùng một predicate có thể phục vụ lọc dữ liệu, kiểm tra tập phần tử hoặc điều phối quy tắc nghiệp vụ.

Điều cần giữ khi vận dụng tư duy lập trình hàm là **tách điều kiện thuần khỏi tác dụng phụ**, xác định rõ hợp đồng `null`/exception, hiểu short-circuit và lựa chọn cấu trúc trả lỗi khác khi boolean không đủ biểu diễn nguyên nhân. Predicate giúp code dễ suy luận khi nó thực sự mô tả một quy tắc rõ ràng, không chỉ khi nó khiến cú pháp ngắn hơn.
