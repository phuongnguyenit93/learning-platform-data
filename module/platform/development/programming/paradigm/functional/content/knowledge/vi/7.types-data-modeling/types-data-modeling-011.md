# Type class như cách mô tả hành vi theo kiểu và các lựa chọn biểu diễn

Trong một hệ thống bán hàng, ta có thể cần **so sánh sản phẩm theo SKU**, **so sánh toàn bộ dữ liệu sản phẩm**, **hiển thị sản phẩm cho khách**, **hiển thị mã rút gọn cho báo cáo**, **cộng các khoản tiền**, hoặc **sắp xếp theo giá**. Những thao tác này đều liên quan đến *kiểu dữ liệu*, nhưng không nhất thiết là những phương thức phải nằm bên trong chính kiểu dữ liệu ấy.

Trong các ngôn ngữ hỗ trợ **type class**, ta mô tả một **nhóm hành vi theo kiểu** rồi khai báo kiểu nào cung cấp được những hành vi đó. Hàm tổng quát yêu cầu năng lực cần dùng, chẳng hạn “có thể so sánh bằng nhau” hoặc “có thể kết hợp và có phần tử đơn vị”, thay vì tự biết mọi kiểu cụ thể.

Một ví dụ kinh điển là type class `Eq` trong Haskell: nó mô tả hành vi so sánh bằng nhau cho một kiểu `a`. `Monoid` mô tả cách kết hợp các giá trị cùng kiểu và một giá trị đơn vị. `Functor` mô tả cách biến đổi giá trị **trong một cấu trúc/ngữ cảnh**, giữ lại hình dạng cấu trúc theo những luật nhất định.

Ở Java 17, **không có cơ chế type class gốc như Haskell**. Tuy nhiên, ta có thể học và vận dụng nhiều ý tưởng của nó bằng các **interface mô tả hành vi**, các đối tượng thực thi hành vi (*dictionary/witness*), các phương thức generic và những kiểu giá trị bất biến. Cần phân biệt mô phỏng này với hệ thống type class thực sự: Java sẽ không tự tìm “instance phù hợp với kiểu” theo cơ chế của Haskell.

Bài này thuộc chương **Kiểu và mô hình dữ liệu** trong module **`FUNCTIONAL_PROGRAMMING`**. Nó nối tư duy *pure function*, dữ liệu bất biến, hàm bậc cao và hợp thành với mô hình **ad-hoc polymorphism**, các luật đại số của Functor/Monad và những đánh đổi khi thiết kế API có khả năng tái sử dụng.

**Câu hỏi xuyên suốt:** Khi một hành vi phụ thuộc vào kiểu dữ liệu, ta nên đặt hành vi ấy ở đâu, chọn cách biểu diễn nào, và làm sao bảo đảm người sử dụng hiểu đúng luật của nó?

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Định nghĩa **type class** như một mô tả năng lực/hành vi theo kiểu, phân biệt **type class**, **instance**, **kiểu dữ liệu** và **phương thức generic**.
- Giải thích **ad-hoc polymorphism** khác với polymorphism theo tham số (*parametric*) và đa hình theo quan hệ kế thừa (*subtype polymorphism*) như thế nào.
- Đọc các định nghĩa đơn giản của `Eq`, `Show`, `Semigroup`, `Monoid` và `Functor` trong cú pháp Haskell minh họa.
- Hiểu cách **instance** cung cấp một hiện thực cụ thể cho tổ hợp type class và kiểu, cũng như vai trò của **dictionary passing** ở mức mô hình.
- Phát biểu và áp dụng những luật của `Eq`, `Ord`/comparator, `Semigroup`, `Monoid` và `Functor`.
- Phân biệt **hành vi có luật** với một interface chứa phương thức bất kỳ; hiểu rằng compiler không tự chứng minh các luật đại số.
- Sử dụng kiểu `newtype` hoặc wrapper để phân biệt **nhiều cách kết hợp cùng một kiểu nền**, ví dụ cộng và nhân số nguyên.
- Triển khai cách biểu diễn **type-class-like** trong Java 17 với `Eq<T>`, `Show<T>`, `Monoid<T>`, `Comparator<T>` và truyền hành vi tường minh.
- Biết các giới hạn của `java.util.function.Function`, interface OOP và Java generics khi mô phỏng **higher-kinded type classes** như `Functor`.
- So sánh lựa chọn **type class**, phương thức trên record/class, interface OOP, strategy, overload và phân nhánh theo sealed ADT.
- Nhận diện rủi ro **instance coherence**, **overlapping instances**, **orphan instances**, ngữ nghĩa `equals/hashCode` và comparator không nhất quán với equals.
- Viết kiểm thử theo **luật** và kiểm thử nghiệp vụ, phân biệt luật toán học với kết quả vận hành khi callback có tác dụng phụ.
- Đánh giá chi phí đọc hiểu, độ rõ của API, khả năng mở rộng, lựa chọn instance và hiệu năng.

## 2. Bài toán thiết kế: một kiểu, nhiều năng lực

Giả sử một hệ thống có kiểu:

```java
record Product(
        String sku,
        String displayName,
        long priceVnd
) {}
```

Ta muốn thao tác với `Product` theo nhiều cách:

| Năng lực | Câu hỏi | Ví dụ |
| --- | --- | --- |
| So sánh bằng nhau | Khi nào coi hai Product giống nhau? | Theo SKU hay toàn bộ trường? |
| Hiển thị | Biến Product thành chuỗi nào? | Chuỗi ngắn ở menu, chuỗi đầy đủ ở hóa đơn |
| Sắp xếp | Product nào đứng trước? | Theo giá, theo SKU, theo tên |
| Kết hợp | Ghép các kết quả tính toán như thế nào? | Cộng doanh thu, nối danh sách |
| Biến đổi trong ngữ cảnh | Có thể áp hàm lên giá trị được bọc không? | `List.map`, `Optional.map`, `Result.map` |

Một cách là đặt tất cả lên `Product`:

```java
product.sameSku(other)
product.sameAllFields(other)
product.showForCustomer()
product.showForAudit()
product.compareByPrice(other)
product.compareBySku(other)
```

Đây chỉ là danh sách phương thức minh họa, không phải API mặc định của Java record.

Cách khác là mô tả **những năng lực độc lập**:

```text
Eq<Product>         -- quy tắc bằng nhau
Show<Product>       -- quy tắc hiển thị
Comparator<Product> -- quy tắc thứ tự
```

Một hàm tổng quát chỉ cần nhận năng lực mà nó dùng. Ví dụ `distinctBy` không cần biết `Product` có bao nhiêu trường; nó chỉ cần một phép so sánh bằng nhau có hợp đồng phù hợp.

### 2.1. Không phải mọi năng lực đều thuộc cùng một kiểu

Thao tác tính tổng các `BigInteger` cũng có thể dùng **nhiều quy tắc kết hợp**:

- Phép cộng có giá trị đơn vị là `0`.
- Phép nhân có giá trị đơn vị là `1`.

Cùng kiểu dữ liệu `BigInteger`, nhưng có **hai Monoid khác nhau**. Nếu một API chỉ nói “lấy Monoid của BigInteger” mà không làm rõ instance, người dùng có thể không biết cần cộng hay nhân.

Đây là động cơ dẫn tới **lựa chọn biểu diễn**: instance được chọn theo kiểu hay theo **wrapper có tên** như `Sum<BigInteger>`/`Product<BigInteger>`, theo ngữ cảnh hay qua tham số tường minh?

## 3. Type class không phải “một class có nhiều type”

Trong Haskell, một *type class* là tập hợp các **phương thức/hợp đồng mà một kiểu có thể hỗ trợ**. Ví dụ giản lược:

```haskell
class Eq a where
  (==) :: a -> a -> Bool
  (/=) :: a -> a -> Bool

  x /= y = not (x == y)
```

Định nghĩa này nói:

- Với một kiểu `a` có instance `Eq a`, ta có cách so sánh hai giá trị kiểu đó.
- Hợp đồng có thể cung cấp **mặc định** cho một số phương thức.
- Một `instance` phải cung cấp những phương thức còn thiếu theo hợp đồng.

Ví dụ ý tưởng:

```haskell
newtype Sku = Sku String

instance Eq Sku where
  (Sku left) == (Sku right) = left == right
```

Đây là ví dụ Haskell tự chứa cho ý tưởng instance, giả định `String` có `Eq`.

**`Eq` là type class; `Sku` là kiểu; `Eq Sku` là instance.** Chúng không phải cùng một thứ.

### 3.1. “A có Eq” nghĩa là gì?

Một hàm tổng quát:

```haskell
contains :: Eq a => a -> [a] -> Bool
contains x = any (== x)
```

`Eq a =>` là **ràng buộc kiểu**: để gọi `contains` trên kiểu `a`, cần có cách so sánh bằng nhau cho `a`.

Hàm `contains` **không biết** người gọi đưa `Int`, `Sku` hay kiểu miền nào. Nó dựa trên hành vi `Eq` đã được cung cấp qua cơ chế giải quyết instance của ngôn ngữ.

### 3.2. Compiler làm gì trong mô hình dictionary passing?

Có thể hình dung instance như một **dictionary** chứa các thao tác:

```text
EqDict<A>:
    equals(A, A) -> Bool
    notEquals(A, A) -> Bool
```

Khi một hàm yêu cầu `Eq a`, compiler có thể **đưa dictionary phù hợp vào lời gọi** theo một cách tương đương về ý nghĩa. Đây là **mô hình giải thích**, không phải cam kết bytecode/runtime giống nhau trên mọi compiler.

```text
type class constraint:
    contains(value, list) requires Eq A

dictionary-passing intuition:
    contains(value, list, eqDictionary)
```

Cách nhìn này làm rõ vì sao một interface Java kèm một tham số `Eq<T>` có thể mô phỏng **một phần tư duy type class**, dù Java không có giải quyết instance tự động.

## 4. Ba loại đa hình nên phân biệt

| Loại | Ý tưởng | Ví dụ |
| --- | --- | --- |
| **Parametric polymorphism** | Thuật toán không cần biết chi tiết kiểu `T` | `List<T>`, `identity<T>(T value)` |
| **Subtype polymorphism** | Đối tượng triển khai interface/base class được gọi qua kiểu chung | `Shape.area()`, `Runnable.run()` |
| **Ad-hoc polymorphism** | Có hành vi cụ thể khác nhau tùy kiểu hoặc instance | `Eq Int`, `Eq Sku`, toán tử nạp chồng |

### 4.1. Parametric: không đòi hành vi bổ sung

```java
static <T> T identity(T value) {
    return value;
}
```

Hàm không phải biết cách so sánh, in hoặc cộng `T`. Nó chỉ trả lại giá trị.

### 4.2. Subtype: hành vi gắn vào đối tượng

```java
interface Printable {
    String print();
}

record Invoice(String id) implements Printable {
    @Override
    public String print() {
        return "Invoice " + id;
    }
}
```

Muốn dùng `Printable`, `Invoice` phải triển khai interface ấy (hoặc sử dụng adapter). Việc gọi là đa hình trên đối tượng.

### 4.3. Ad-hoc: hành vi được chọn cho kiểu/instance

Trong Java dạng dictionary:

```java
@FunctionalInterface
interface Show<T> {
    String show(T value);
}
```

Ta có thể tạo `Show<Invoice>` mà **không sửa định nghĩa `Invoice`**:

```java
Show<Invoice> compact =
        invoice -> invoice.id();

Show<Invoice> verbose =
        invoice -> "Invoice #" + invoice.id();
```

Hai giá trị này là **hai chiến lược hiển thị tường minh** cho cùng kiểu. Trong Haskell, việc có nhiều instance cùng type class trên cùng một kiểu nền cần xem xét **coherence** và thường được giải quyết bằng các **wrapper/newtype** khác nhau.

## 5. Type class, instance và luật là ba lớp tách biệt

Một mô hình đầy đủ thường cần:

1. **Type class** nói có những phép toán nào.
2. **Instance** nói các phép toán hoạt động thế nào với kiểu cụ thể.
3. **Laws** nói các phép toán đó phải tuân theo quan hệ gì.

Ví dụ với Monoid:

```text
Monoid<A>
    empty(): A
    combine(A, A): A
```

Một instance có thể triển khai đầy đủ hai phương thức mà vẫn **không tuân luật kết hợp hoặc phần tử đơn vị**. Compiler thường chỉ kiểm tra chữ ký, không tự chứng minh luật toán học.

### 5.1. Interface không đồng nghĩa một cấu trúc đại số hợp lệ

Một implementation:

```java
Monoid<Integer> bad =
        new Monoid<>() {
            public Integer empty() {
                return 0;
            }

            public Integer combine(
                    Integer left,
                    Integer right
            ) {
                return left - right;
            }
        };
```

có đủ phương thức, nhưng không phải Monoid theo phép trừ:

```text
(10 - 3) - 2 = 5

10 - (3 - 2) = 9
```

Tính kết hợp không đúng. Giá trị `0` cũng không là đơn vị hai phía của phép trừ, vì `0 - x` khác `x` khi `x != 0`.

Điều này là lý do học **luật đại số** quan trọng hơn chỉ ghi nhớ tên interface.

## 6. `Eq`: kiểu có thể so sánh bằng nhau

Hợp đồng `Eq<A>` giải thích khi nào hai giá trị `A` được coi là tương đương trong **một ngữ cảnh cụ thể**.

Một quan hệ bằng nhau chuẩn cần các luật:

1. **Phản xạ**: `eq(a,a)` là true.
2. **Đối xứng**: `eq(a,b) = eq(b,a)`.
3. **Bắc cầu**: nếu `eq(a,b)` và `eq(b,c)` thì `eq(a,c)`.

Đây là các luật cho **quan hệ tương đương** trên miền giá trị được định nghĩa. Nếu dùng một cách so sánh “gần bằng” không bắc cầu, thuật toán loại trùng có thể cho kết quả không ổn định về mặt ý nghĩa.

### 6.1. Hai ý nghĩa bằng nhau của Product

Giả sử:

```text
old:
    sku = BOOK
    name = Book
    price = 100000

new:
    sku = BOOK
    name = Book, edition 2
    price = 120000
```

Theo **SKU**:

```text
eqBySku(old, new) = true
```

Theo **toàn bộ giá trị**:

```text
eqByWholeValue(old, new) = false
```

Cả hai có thể hợp lệ nếu mục đích khác nhau:

- Để biết có phải **cùng danh mục sản phẩm** không: SKU.
- Để biết **nội dung bản ghi giống hệt** không: so sánh toàn bộ trường.

**Không được gọi một quan hệ là “đúng hơn” khi chưa nói mục đích**. Nhưng khi dùng `HashSet` hoặc `HashMap`, Java lại dựa vào `equals/hashCode` của chính object, không tự dùng một `Eq<Product>` do ta truyền ở nơi khác.

### 6.2. Bình đẳng theo ngữ cảnh khác Java Object.equals

`Product.equals` do `record` sinh ra so sánh các thành phần theo hợp đồng record. Một `Eq<Product>` tùy chỉnh:

```java
Eq<Product> bySku =
        (a, b) -> a.sku().equals(b.sku());
```

**không thay đổi** hành vi `HashSet<Product>`.

Nếu hệ thống thực sự muốn tập hợp có khóa là SKU, một cấu trúc phù hợp hơn có thể là:

```java
Map<Sku, Product> productsBySku;
```

Nó biểu đạt trực tiếp danh tính bằng khóa miền; không dựa trên việc một số helper ngẫu nhiên chọn đúng chiến lược Eq.

## 7. `Ord` và `Comparator`: một quan hệ thứ tự

Haskell `Ord` cung cấp hành vi so sánh thứ tự cho những kiểu hỗ trợ. Trong Java, `Comparator<T>` là công cụ rất gần về mục đích: **truyền quy tắc thứ tự** vào thuật toán sắp xếp.

```java
Comparator<Product> byPrice =
        Comparator.comparing(Product::priceVnd);

Comparator<Product> bySku =
        Comparator.comparing(p -> p.sku().value());
```

Một hàm sắp xếp:

```java
List<Product> sorted =
        source.stream()
                .sorted(byPrice.thenComparing(bySku))
                .toList();
```

không cần hard-code tất cả cách sắp xếp. Nó chỉ nhận **một năng lực so sánh**.

### 7.1. Luật của comparator cần được tôn trọng

Theo hợp đồng Java, comparator phải có tính nhất quán của dấu so sánh, tính bắc cầu và kết quả tương thích khi hai phần tử so sánh bằng 0. Ví dụ:

- `compare(a,b)` và `compare(b,a)` phải có dấu đối nhau.
- Nếu `a > b` và `b > c` thì `a > c`.
- Khi `compare(a,b) == 0`, việc so sánh `a` và `b` với một `z` khác phải cho kết quả đồng dấu.

**Đừng** viết comparator bằng phép trừ dễ overflow:

```java
// Sai nếu phép trừ vượt miền int:
Comparator<Integer> unsafe =
        (a, b) -> a - b;
```

Nên dùng:

```java
Comparator<Integer> safe =
        Integer::compare;
```

### 7.2. Comparator có thể không nhất quán với equals

Hai `Product` cùng SKU và giá nhưng khác tên có thể:

```text
productA.equals(productB) = false

byPriceThenSku.compare(productA, productB) = 0
```

`Stream.sorted` vẫn có thể dùng comparator đó để sắp xếp. Nhưng `TreeSet` dùng comparator để xác định phần tử có bị xem là trùng hay không; nó có thể **chỉ giữ một** trong hai product.

Vì vậy, **“thứ tự để trình bày”** và **“thứ tự định danh trong tập hợp có thứ tự”** là hai mục đích cần suy nghĩ riêng.

## 8. `Show`: cách biểu diễn giá trị thành chuỗi

Ý tưởng:

```haskell
class Show a where
  show :: a -> String
```

Một instance `Show a` cho biết một giá trị kiểu `a` có thể chuyển thành một chuỗi như thế nào.

Trong Java, ta có thể dùng:

```java
@FunctionalInterface
interface Show<T> {
    String show(T value);
}
```

Ví dụ:

```java
Show<Product> forCustomer =
        p -> p.displayName() + " - "
                + p.priceVnd() + " VND";

Show<Product> compact =
        p -> p.sku().value();
```

Hai `Show<Product>` có mục đích khác nhau:

- Một dạng dễ đọc cho khách.
- Một dạng chỉ chứa mã để hiển thị trên bảng.

**Không mặc định rằng `toString()` hoặc `Show` có thể dùng làm định dạng lưu trữ bền vững, dữ liệu audit pháp lý hoặc bản tin an toàn.** Khi output phải có schema, phiên bản, bảo vệ dữ liệu nhạy cảm và tương thích máy đọc, hãy dùng serializer chuyên biệt.

### 8.1. Không có luật chung “show rồi parse sẽ hoàn nguyên”

Một `Show<T>` có thể tạo chuỗi dễ đọc nhưng **không đủ thông tin để phục hồi chính xác `T`**. Nếu cần round-trip, phải khai báo một hợp đồng codec riêng:

```text
encode: T → Bytes
decode: Bytes → Result<T,DecodeError>
```

và kiểm thử luật round-trip theo miền đã định nghĩa. Đừng xem đó là luật tự nhiên của mọi `Show`.

## 9. `Semigroup`: các giá trị kết hợp được

Một `Semigroup<A>` có phép kết hợp:

\[
\diamond:A\times A\rightarrow A
\]

và phải **có tính kết hợp**:

\[
(a\diamond b)\diamond c
=
a\diamond(b\diamond c)
\]

Trong Haskell hiện đại, ý tưởng:

```haskell
class Semigroup a where
  (<>) :: a -> a -> a
```

Ví dụ các cấu trúc có thể kết hợp:

- Chuỗi với phép nối.
- Danh sách với phép nối.
- Số nguyên với phép cộng.
- Số nguyên với phép nhân.
- Tập hợp với phép hợp.

Đó đều là **những instance khác nhau của những phép toán xác định**, không phải “mọi thứ đều cộng được”.

### 9.1. Tính kết hợp không có nghĩa giao hoán

Với chuỗi:

```text
("A" ++ "B") ++ "C" = "ABC"

"A" ++ ("B" ++ "C") = "ABC"
```

nên phép nối chuỗi có tính kết hợp.

Nhưng:

```text
"A" ++ "B" = "AB"

"B" ++ "A" = "BA"
```

nên phép nối chuỗi **không giao hoán**. Khi một thuật toán parallel reduction đổi cách nhóm, tính kết hợp là điều cần thiết; nếu đổi **thứ tự các phần tử**, còn phải xem phép toán có giao hoán hay có encounter order được bảo đảm.

### 9.2. Một hàm `combine` bất kỳ chưa chắc là Semigroup

Phép trừ, chia, lấy phần tử cuối theo mutable state hoặc một phép cộng có side effect có thể vi phạm luật hay hợp đồng purity. Chỉ có chữ ký `A×A→A` chưa đủ.

## 10. `Monoid`: Semigroup cộng thêm phần tử đơn vị

Một `Monoid<A>` gồm:

- Phép kết hợp `combine(a,b)` có tính kết hợp.
- Giá trị `empty` là **đơn vị hai phía**.

Các luật:

\[
combine(combine(a,b),c)
=
combine(a,combine(b,c))
\]

\[
combine(empty,a)=a
\]

\[
combine(a,empty)=a
\]

Trong Haskell hiện đại, `Monoid` kế thừa `Semigroup`:

```haskell
class Semigroup a => Monoid a where
  mempty :: a
```

### 10.1. Bảng các Monoid phổ biến

| Kiểu và phép kết hợp | `empty` | Ghi chú |
| --- | --- | --- |
| Số nguyên tùy ý + cộng | `0` | Dùng `Integer`/`BigInteger` tránh overflow hữu hạn |
| Số nguyên tùy ý + nhân | `1` | Một instance khác trên cùng kiểu nền |
| Chuỗi + nối | `""` | Thứ tự nối quan trọng |
| Danh sách + nối | Danh sách rỗng | Phần tử có thể cần bất biến nếu chia sẻ |
| Tập hợp + hợp | Tập rỗng | Hợp có tính kết hợp và giao hoán |
| Boolean + AND | `true` | `true && x = x` |
| Boolean + OR | `false` | `false || x = x` |

Điểm cần nhớ: **một kiểu có thể mang nhiều Monoid khác nhau**. “Monoid của `Boolean`” vẫn mơ hồ nếu không nói dùng AND hay OR.

### 10.2. Số học có miền giới hạn cần được xét kỹ

Với `long`:

```java
Math.addExact(a, b)
```

có thể ném `ArithmeticException` khi tràn. Phép cộng như vậy là **phép toán bộ phận** trên miền `long` nếu yêu cầu không lỗi, không phải một Monoid toàn phần trên mọi cặp `long`.

Nếu dùng `a + b` không kiểm tra, Java cho kết quả theo số học hai-bù modulo \(2^{64}\) ở bit level; điều đó có thể tạo một cấu trúc toán học khác, nhưng **không có nghĩa phù hợp để tính tiền**.

Trong ví dụ Monoid, ta dùng `BigInteger` để dễ phát biểu và kiểm thử luật cộng/nhân trên số nguyên không bị tràn giới hạn bit số nguyên.

## 11. Nhiều Monoid trên cùng một kiểu: `Sum` và `Product`

Trong Haskell, thường dùng các wrapper có tên để thể hiện **ý định kết hợp**:

```haskell
import Data.Monoid (Sum(..), Product(..))

getSum (Sum (2 :: Integer) <> Sum 3)
-- 5

getProduct (Product (2 :: Integer) <> Product 3)
-- 6
```

Vì sao có wrapper?

- `Sum Integer` và `Product Integer` là **hai kiểu phân biệt**.
- Mỗi kiểu có **một lựa chọn Monoid rõ ràng** theo instance thông thường.
- Caller không phải đoán “nếu có hai instance Monoid cho Integer thì chọn cái nào”.

### 11.1. Newtype mang ý nghĩa, không chỉ thêm lớp bọc

Một wrapper có thể:

- Chọn cách kết hợp.
- Thêm tên miền nghiệp vụ.
- Ngăn truyền nhầm giá trị có cùng representation nền nhưng ý nghĩa khác.
- Cho phép khai báo instance mới mà không làm thay đổi instance của kiểu nền.

Trong hệ thống tài chính, các wrapper `SubtotalVnd`, `DiscountVnd`, `PayableVnd` còn có thể bảo vệ **đơn vị và trạng thái tính toán**, không phải chỉ giải quyết thiếu instance.

### 11.2. Không tạo wrapper vô điều kiện

Nếu một phương thức có đúng một phép cộng đơn giản, `BigInteger.add` trực tiếp có thể rõ hơn việc tạo `SumMoneyVnd`, monoid instance, factory và nhiều phương thức unwrap.

Wrapper/type class có giá trị khi giúp **mã lớn tái sử dụng một luật có ý nghĩa**, hoặc khi tránh được một lỗi truyền nhầm dữ liệu. Số lượng type class không phải thước đo chất lượng functional programming.

## 12. `Functor`: hành vi biến đổi trong cấu trúc

Một type class quan trọng khác là `Functor`. Ở mức ý tưởng:

```haskell
class Functor f where
  fmap :: (a -> b) -> f a -> f b
```

Khác với `Eq a` hoặc `Show a`, tham số `f` của `Functor` là một **type constructor** nhận một tham số kiểu:

```text
Maybe   :: Type → Type
List    :: Type → Type
Either e :: Type → Type
```

Ví dụ:

```haskell
fmap (+1) (Just 4)
-- Just 5

fmap length ["BOOK", "PEN"]
-- [4, 3]
```

### 12.1. `Functor` không chỉ là “class có hàm map”

Một kiểu có method `map` chưa chắc tuân các luật Functor. Để có hành vi Functor hợp lệ, cần ít nhất:

**Luật đồng nhất:**

\[
fmap(id)=id
\]

**Luật hợp thành:**

\[
fmap(g\circ f)=fmap(g)\circ fmap(f)
\]

Trên mỗi ngữ cảnh, việc map qua identity phải giữ kết quả, và việc map bằng hàm hợp thành phải tương đương map lần lượt qua hai hàm **theo đúng thứ tự**.

### 12.2. Ví dụ với Optional

```java
Optional<Integer> input =
        Optional.of(4);

Optional<Integer> mapped =
        input.map(x -> x + 1);

// Optional[5]
```

Đây là thao tác rất gần với `fmap` trên ngữ cảnh có/không. Tuy nhiên, **`Optional.map` của Java có quy tắc `null` riêng**: mapper trả null sẽ tạo `Optional.empty()`.

Vì vậy khi sử dụng các luật để refactor, phải có tiền đề callback không tạo ra null ngoài hợp đồng và ngữ nghĩa quan sát phù hợp. Không nên gộp các `map` một cách máy móc với mọi hàm Java tùy ý.

### 12.3. Tại sao biểu diễn Functor tổng quát khó hơn trong Java 17?

Java generics biểu diễn `List<T>`, `Optional<T>`, nhưng **không hỗ trợ higher-kinded type parameters một cách trực tiếp** theo kiểu `F<_>` mà Haskell biểu diễn ở `Functor f`.

Vì thế:

- Có thể viết mapper cụ thể cho `List<T>`.
- Có thể viết mapper cụ thể cho `Optional<T>`.
- Có thể mô phỏng higher-kinded types bằng *encoding/witness* với thêm kiểu và boilerplate.
- Nhưng **không có một `Functor<F>` tổng quát, tự nhiên như Haskell** chỉ với Java 17 generics thuần.

Chọn một framework HKT encoding nếu hệ thống thật sự cần sự trừu tượng hóa ấy. Đừng thêm nhiều lớp witness vào một dự án chỉ cần một vòng `stream().map(...)`.

## 13. Type class giúp suy luận về Monad như thế nào?

`Monad` bổ sung một cách **nối các phép tính trả giá trị trong ngữ cảnh**:

```text
pure   : A → M<A>

flatMap: M<A> × (A → M<B>) → M<B>
```

Khi ngữ cảnh là `Result`, `flatMap` có thể nối các bước **thành công/thất bại** mà không cần kiểm tra lỗi ở mỗi bước.

Khi ngữ cảnh là `Optional`, `flatMap` nối các bước **có/không có giá trị**.

Khi ngữ cảnh là `CompletableFuture`, `thenCompose` nối các bước trả kết quả **bất đồng bộ**, nhưng vẫn phải xem lỗi, hủy và executor.

**Một kiểu có phương thức `flatMap` không mặc nhiên chứng minh nó là Monad đúng luật.** Cần xem luật identity/associativity, ngữ nghĩa null, thời điểm thực thi và effect.

Trong Haskell hiện đại, `Monad` có quan hệ với những type class khác như `Applicative` và `Functor`. Người học nên hiểu **hệ phân cấp hành vi và luật**, không đồng nhất “Monad = chương trình viết nhiều lambda”.

## 14. Một ví dụ về dictionary passing tường minh trong Java

Ta có thể viết:

```java
@FunctionalInterface
interface Eq<T> {
    boolean equivalent(T left, T right);
}
```

Một hàm tổng quát:

```java
static <T> boolean containsBy(
        List<? extends T> values,
        T target,
        Eq<? super T> equality
) {
    for (T value : values) {
        if (equality.equivalent(value, target)) {
            return true;
        }
    }
    return false;
}
```

Sử dụng:

```java
Eq<Product> bySku =
        (left, right) ->
                left.sku().equals(right.sku());

boolean found =
        containsBy(products, target, bySku);
```

**Phương thức `containsBy` không biết logic so sánh của Product.** Nó nhận dictionary `Eq<Product>` dưới dạng một tham số giá trị.

### 14.1. Tại sao vẫn chưa phải type class native?

Với Java:

```java
containsBy(products, target, bySku);
```

caller phải **truyền `bySku` tường minh**. Compiler không có cơ chế chung để suy ra một `Eq<Product>` “đúng” từ constraint, như mô hình type class Haskell.

Việc truyền dependency qua interface vẫn có thể là một **cách thiết kế tốt** trong Java. Chỉ cần mô tả chính xác: đó là **mô phỏng instance/dictionary, gần Strategy Pattern và dependency injection tường minh**, chứ không tự nhận Java có toàn bộ hệ type class.

## 15. Java 17: chọn mô hình triển khai nào?

Có ít nhất năm lựa chọn phổ biến:

| Lựa chọn | Đặt hành vi ở đâu? | Ưu điểm | Cần cân nhắc |
| --- | --- | --- | --- |
| Method trên record/class | Bên trong kiểu | Dễ tìm, dễ gọi, invariant gần dữ liệu | Khó thêm nhiều semantics độc lập cho cùng thao tác |
| Interface OOP | Kiểu triển khai interface | Đa hình chuẩn, JDK hỗ trợ | Không thể sửa định nghĩa mọi kiểu bên thứ ba |
| Strategy/function parameter | Hành vi là giá trị được truyền | Linh hoạt, chọn theo ngữ cảnh, dễ test | Caller phải chọn đúng strategy |
| Type-class-like dictionary | Interface `Eq<T>`/`Monoid<T>` + generic HOF | Diễn đạt năng lực và luật chung | Không có instance resolution/HKT native |
| Pattern matching trên sealed ADT | Hàm xử lý toàn bộ các nhánh miền | Rõ tập biến thể đóng, exhaustiveness | Thêm biến thể đòi cập nhật các consumer |

**Không có đáp án cố định “type class luôn tốt hơn interface”.** Mục tiêu là một **API có hợp đồng đúng và dễ bảo trì**, được chọn theo số kiểu dữ liệu, số kiểu hành vi và nhu cầu mở rộng.

### 15.1. Chọn interface OOP khi hành vi là bản chất của kiểu

```java
interface Shape {
    double area();
}
```

Nếu mọi `Shape` đều có diện tích và mô hình dùng diện tích liên tục, method trên interface có thể rất tự nhiên.

### 15.2. Chọn dictionary khi hành vi có nhiều biến thể độc lập

```text
Product + EqBySku
Product + EqByValue

Product + ShowCompact
Product + ShowFull
```

Các cách hiểu này phụ thuộc **mục đích của caller**, không nhất thiết là một phần bản chất duy nhất của `Product`. Dùng dictionary giúp lựa chọn tường minh.

### 15.3. Chọn sealed ADT khi tập trạng thái là cấu trúc miền

Ví dụ:

```java
sealed interface PaymentStatus
        permits Pending, Paid, Rejected {}

record Pending() implements PaymentStatus {}
record Paid(String transactionId)
        implements PaymentStatus {}
record Rejected(String reason)
        implements PaymentStatus {}
```

Nếu mục tiêu là **phân biệt các trạng thái có thể có**, ADT phù hợp hơn việc tạo `Eq<PaymentStatus>` hoặc `Show<PaymentStatus>` để thay thế kiểm soát luồng. Type class và ADT giải quyết **hai trục khác nhau**: năng lực chung và lựa chọn nhánh giá trị.

## 16. Chương trình Java 17 hoàn chỉnh: Eq, Show, Monoid và Comparator

Ta xây một ví dụ không cần thư viện ngoài với các thành phần:

- `Sku` chuẩn hóa chữ hoa và loại khoảng trắng biên, là **kiểu giá trị bất biến**.
- `Product` chứa SKU, tên hiển thị và giá `BigInteger` không âm.
- `Eq<Product>` có hai cách hiểu: **theo SKU** và **theo toàn bộ record**.
- `Show<Product>` có hai cách hiển thị: **rút gọn** và **đầy đủ**.
- `Monoid<BigInteger>` có hai instance tường minh: **cộng** và **nhân**.
- `Comparator<Product>` sắp xếp theo **giá rồi SKU**.
- Các thuật toán `containsBy`, `distinctBy`, `renderAll` và `fold` chỉ cần **năng lực được truyền vào**.

**Chú ý ngữ nghĩa:** `distinctBy` giữ phần tử đầu tiên trong mỗi lớp tương đương. Vì nó so sánh tuyến tính với kết quả đã chọn, thuật toán là `O(n²)` trong trường hợp xấu. Đây là demo rõ luật Eq, **không phải lựa chọn mặc định cho tập dữ liệu rất lớn**.

### 16.1. Mã nguồn chạy độc lập

Lưu thành `TypeClassRepresentationDemo.java`, dùng Java 17:

```java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

public final class TypeClassRepresentationDemo {

    private TypeClassRepresentationDemo() {}

    // ======================================================
    // 1. Hợp đồng hành vi theo kiểu (dictionaries).
    // ======================================================

    @FunctionalInterface
    public interface Eq<T> {
        boolean equivalent(T left, T right);
    }

    @FunctionalInterface
    public interface Show<T> {
        String show(T value);
    }

    // Không phải functional interface: có hai phép toán
    // trừu tượng là empty() và combine().
    public interface Monoid<T> {
        T empty();
        T combine(T left, T right);
    }

    // ======================================================
    // 2. Dữ liệu miền bất biến, có invariant.
    // ======================================================

    public record Sku(String value) {
        public Sku {
            Objects.requireNonNull(value, "sku");
            value = value.strip().toUpperCase(Locale.ROOT);

            if (!value.matches("[A-Z][A-Z0-9_-]{0,15}")) {
                throw new IllegalArgumentException(
                        "Invalid SKU"
                );
            }
        }
    }

    public record Product(
            Sku sku,
            String displayName,
            BigInteger priceVnd
    ) {
        public Product {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(
                    displayName, "displayName"
            );
            Objects.requireNonNull(
                    priceVnd, "priceVnd"
            );

            if (displayName.isBlank()
                    || priceVnd.signum() < 0) {
                throw new IllegalArgumentException(
                        "Invalid product"
                );
            }
        }
    }

    // ======================================================
    // 3. Hai quy tắc Eq cho cùng kiểu Product.
    // ======================================================

    public static final Eq<Product> EQ_BY_SKU =
            (left, right) ->
                    left.sku().equals(right.sku());

    public static final Eq<Product> EQ_BY_FULL_VALUE =
            Product::equals;

    // ======================================================
    // 4. Hai quy tắc Show cho cùng kiểu Product.
    // ======================================================

    public static final Show<Product> SHOW_COMPACT =
            product -> product.sku().value();

    public static final Show<Product> SHOW_CUSTOMER =
            product ->
                    product.sku().value() + ": " +
                    product.displayName() + " (" +
                    product.priceVnd() + " VND)";

    // ======================================================
    // 5. Thuật toán generic nhận dictionary.
    // ======================================================

    public static <T> boolean containsBy(
            List<? extends T> values,
            T target,
            Eq<? super T> eq
    ) {
        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(target, "target");
        Objects.requireNonNull(eq, "eq");

        for (T value : values) {
            Objects.requireNonNull(value, "value");
            if (eq.equivalent(value, target)) {
                return true;
            }
        }

        return false;
    }

    public static <T> List<T> distinctBy(
            List<T> values,
            Eq<? super T> eq
    ) {
        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(eq, "eq");

        List<T> selected = new ArrayList<>();

        for (T value : values) {
            Objects.requireNonNull(value, "value");

            if (!containsBy(selected, value, eq)) {
                selected.add(value);
            }
        }

        return List.copyOf(selected);
    }

    public static <T> List<String> renderAll(
            List<T> values,
            Show<? super T> show
    ) {
        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(show, "show");

        return values.stream()
                .map(value -> Objects.requireNonNull(
                        show.show(value),
                        "show returned null"
                ))
                .toList();
    }

    public static <T> T fold(
            List<T> values,
            Monoid<T> monoid
    ) {
        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(monoid, "monoid");

        T accumulator = Objects.requireNonNull(
                monoid.empty(), "empty returned null"
        );

        for (T item : values) {
            Objects.requireNonNull(item, "item");

            accumulator = Objects.requireNonNull(
                    monoid.combine(accumulator, item),
                    "combine returned null"
            );
        }

        return accumulator;
    }

    // ======================================================
    // 6. Hai instance Monoid trên BigInteger.
    // ======================================================

    public static Monoid<BigInteger> integerSum() {
        return new Monoid<>() {

            @Override
            public BigInteger empty() {
                return BigInteger.ZERO;
            }

            @Override
            public BigInteger combine(
                    BigInteger left,
                    BigInteger right
            ) {
                return Objects.requireNonNull(left, "left")
                        .add(Objects.requireNonNull(
                                right, "right"
                        ));
            }
        };
    }

    public static Monoid<BigInteger> integerProduct() {
        return new Monoid<>() {

            @Override
            public BigInteger empty() {
                return BigInteger.ONE;
            }

            @Override
            public BigInteger combine(
                    BigInteger left,
                    BigInteger right
            ) {
                return Objects.requireNonNull(left, "left")
                        .multiply(Objects.requireNonNull(
                                right, "right"
                        ));
            }
        };
    }

    // ======================================================
    // 7. JDK Comparator là hành vi sắp xếp được truyền.
    // ======================================================

    public static Comparator<Product> priceThenSku() {
        return Comparator.comparing(Product::priceVnd)
                .thenComparing(p -> p.sku().value());
    }

    public static void main(String[] args) {
        Product oldBook = new Product(
                new Sku(" book "),
                "Book",
                BigInteger.valueOf(100_000L)
        );

        Product newBook = new Product(
                new Sku("BOOK"),
                "Book, edition 2",
                BigInteger.valueOf(120_000L)
        );

        Product pen = new Product(
                new Sku("PEN"),
                "Pen",
                BigInteger.valueOf(40_000L)
        );

        List<Product> products =
                List.of(oldBook, newBook, pen);

        List<Product> bySku =
                distinctBy(products, EQ_BY_SKU);

        List<Product> byWholeValue =
                distinctBy(products, EQ_BY_FULL_VALUE);

        System.out.println(bySku.size());
        // 2

        System.out.println(byWholeValue.size());
        // 3

        System.out.println(renderAll(
                products, SHOW_COMPACT
        ));
        // [BOOK, BOOK, PEN]

        System.out.println(renderAll(
                products, SHOW_CUSTOMER
        ));
        // [BOOK: Book (100000 VND),
        //  BOOK: Book, edition 2 (120000 VND),
        //  PEN: Pen (40000 VND)]

        List<Product> sorted = products.stream()
                .sorted(priceThenSku())
                .toList();

        System.out.println(
                renderAll(sorted, SHOW_COMPACT)
        );
        // [PEN, BOOK, BOOK]

        List<BigInteger> numbers = List.of(
                BigInteger.valueOf(2L),
                BigInteger.valueOf(3L),
                BigInteger.valueOf(4L)
        );

        System.out.println(fold(
                numbers, integerSum()
        ));
        // 9

        System.out.println(fold(
                numbers, integerProduct()
        ));
        // 24

        List<BigInteger> prices = products.stream()
                .map(Product::priceVnd)
                .toList();

        System.out.println(fold(
                prices, integerSum()
        ));
        // 260000

        // I/O chỉ ở main (application shell).
        // containsBy, distinctBy, renderAll, fold
        // tính toán qua những dictionaries được truyền vào.
    }
}
```

### 16.2. Đọc chương trình qua hai trục

Một sơ đồ:

```mermaid
flowchart TD
    P["List<Product> bất biến"] --> E["distinctBy + Eq<Product>"]
    P --> S["renderAll + Show<Product>"]
    P --> O["sorted + Comparator<Product>"]
    P --> C["map priceVnd"]
    C --> F["fold + Monoid<BigInteger>"]
    E -. "EQ_BY_SKU / EQ_BY_FULL_VALUE" .-> R["Ngữ nghĩa bằng nhau"]
    S -. "SHOW_COMPACT / SHOW_CUSTOMER" .-> V["Ngữ nghĩa hiển thị"]
    F -. "integerSum / integerProduct" .-> M["Ngữ nghĩa kết hợp"]
```

**Trục dữ liệu**: `Product`, `Sku`, `BigInteger`, `List`.

**Trục hành vi**: `Eq`, `Show`, `Monoid`, `Comparator`.

Thuật toán generic được viết **một lần**. Caller chọn **hành vi phù hợp với mục đích**, không phải sửa `Product` mỗi khi cần một cách hiển thị hoặc so sánh mới.

### 16.3. Vì sao EQ_BY_SKU không thay đổi `Product.equals`?

`Product` là record; `equals`/`hashCode` dựa trên các thành phần `sku`, `displayName`, `priceVnd`. Hai phiên bản BOOK có SKU như nhau nhưng tên và giá khác, nên `oldBook.equals(newBook)` là false.

`EQ_BY_SKU` chỉ được dùng **ở nơi nhận dictionary ấy**. Nó không ảnh hưởng `HashSet<Product>`, `Map<Product,...>` hoặc logic khác gọi `Product.equals`.

### 16.4. Vì sao `Monoid` là interface hai abstract methods?

Một Monoid gồm **hai năng lực bắt buộc**: `empty` và `combine`. Vì vậy, interface này **không phải functional interface** theo hợp đồng thông thường của Java.

Có thể biểu diễn hai thành phần bằng một record chứa `Supplier<T>` và `BinaryOperator<T>`, nhưng khi đó cần bảo đảm constructor kiểm tra null và người đọc hiểu rõ các phép toán. Chọn interface có tên ở đây làm cấu trúc đại số dễ nhìn hơn.

### 16.5. Dùng BigInteger thay long

`BigInteger` cho phép cộng và nhân số nguyên không giới hạn bởi `long` (trong giới hạn tài nguyên thực tế), nên luật Monoid dễ phát biểu chính xác hơn.

Nếu số tiền của sản phẩm nằm trong `BigInteger`, ta vẫn phải bảo vệ **giá trị không âm**, quyền sở hữu nguồn giá, đơn vị tiền và logic thuế/khuyến mãi. Việc chọn một kiểu số không tự giải quyết những quy tắc nghiệp vụ này.

### 16.6. Tính thuần phụ thuộc dictionary

`fold` chỉ thao tác trên list và gọi `monoid.combine`. Nếu dictionary tuân luật và không có side effect, `fold` là phép biến đổi theo giá trị.

Nhưng có thể truyền một `Monoid<T>` có callback ghi log, đọc random hoặc sửa state toàn cục. Java **không cưỡng chế purity chỉ bằng interface**. Khi sử dụng luật đại số để tối ưu, phải giữ các tiền đề về tính thuần và bất biến.

## 17. JUnit 5: kiểm thử hành vi và các luật

Khi triển khai một type-class-like dictionary, có **hai lớp kiểm thử**:

1. **Kiểm thử nghiệp vụ:** `Eq<Product>` theo SKU có loại trùng đúng mục đích không? `Show<Product>` có định dạng đúng không?
2. **Kiểm thử luật:** `Eq` có phản xạ/đối xứng/bắc cầu? `Monoid` có đơn vị và kết hợp? Khi các luật sai, những thuật toán tổng quát dựa vào chúng có thể cho kết quả bất ngờ.

Bộ kiểm thử sau dùng JUnit Jupiter, giả định `TypeClassRepresentationDemo.java` ở cùng package. Lưu thành `TypeClassRepresentationDemoTest.java`.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;

import org.junit.jupiter.api.Test;

class TypeClassRepresentationDemoTest {

    private static TypeClassRepresentationDemo.Product product(
            String sku,
            String name,
            long priceVnd
    ) {
        return new TypeClassRepresentationDemo.Product(
                new TypeClassRepresentationDemo.Sku(sku),
                name,
                BigInteger.valueOf(priceVnd)
        );
    }

    @Test
    void skuIsNormalizedAsAnImmutableValue() {
        var first = new TypeClassRepresentationDemo.Sku(
                " book "
        );

        var second = new TypeClassRepresentationDemo.Sku(
                "BOOK"
        );

        assertEquals(first, second);
        assertEquals("BOOK", first.value());
    }

    @Test
    void invalidSkuCannotBeConstructed() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new TypeClassRepresentationDemo.Sku(
                        "BAD SKU"
                )
        );
    }

    @Test
    void twoProductVersionsCanBeEqualBySku() {
        var oldBook = product(
                "BOOK", "Book", 100_000L
        );
        var updatedBook = product(
                " book ", "Book, edition 2", 120_000L
        );

        assertTrue(
                TypeClassRepresentationDemo.EQ_BY_SKU
                        .equivalent(oldBook, updatedBook)
        );

        assertFalse(
                TypeClassRepresentationDemo.EQ_BY_FULL_VALUE
                        .equivalent(oldBook, updatedBook)
        );

        assertNotEquals(oldBook, updatedBook);
    }

    @Test
    void distinctBySkuKeepsTheFirstRepresentative() {
        var firstBook = product(
                "BOOK", "Book", 100_000L
        );
        var secondBook = product(
                "BOOK", "Book, edition 2", 120_000L
        );
        var pen = product(
                "PEN", "Pen", 40_000L
        );

        var selected = TypeClassRepresentationDemo.distinctBy(
                List.of(firstBook, secondBook, pen),
                TypeClassRepresentationDemo.EQ_BY_SKU
        );

        assertEquals(
                List.of(firstBook, pen),
                selected
        );

        assertThrows(
                UnsupportedOperationException.class,
                () -> selected.add(secondBook)
        );
    }

    @Test
    void fullRecordEqualityKeepsDifferentVersions() {
        var firstBook = product(
                "BOOK", "Book", 100_000L
        );
        var secondBook = product(
                "BOOK", "Book, edition 2", 120_000L
        );

        var selected = TypeClassRepresentationDemo.distinctBy(
                List.of(firstBook, secondBook),
                TypeClassRepresentationDemo.EQ_BY_FULL_VALUE
        );

        assertEquals(2, selected.size());
    }

    @Test
    void eqBySkuSatisfiesSampledEquivalenceLaws() {
        var a = product("BOOK", "Book", 10L);
        var b = product("book", "New Book", 20L);
        var c = product("BOOK", "Another Book", 30L);
        var d = product("PEN", "Pen", 5L);

        var values = List.of(a, b, c, d);
        var eq = TypeClassRepresentationDemo.EQ_BY_SKU;

        for (var x : values) {
            assertTrue(eq.equivalent(x, x));

            for (var y : values) {
                assertEquals(
                        eq.equivalent(x, y),
                        eq.equivalent(y, x)
                );

                for (var z : values) {
                    if (eq.equivalent(x, y)
                            && eq.equivalent(y, z)) {
                        assertTrue(eq.equivalent(x, z));
                    }
                }
            }
        }
    }

    @Test
    void showPoliciesDoNotChangeProductValue() {
        var book = product(
                "BOOK", "Book", 100_000L
        );

        var values = List.of(book);

        assertEquals(
                List.of("BOOK"),
                TypeClassRepresentationDemo.renderAll(
                        values,
                        TypeClassRepresentationDemo.SHOW_COMPACT
                )
        );

        assertEquals(
                List.of("BOOK: Book (100000 VND)"),
                TypeClassRepresentationDemo.renderAll(
                        values,
                        TypeClassRepresentationDemo.SHOW_CUSTOMER
                )
        );

        assertEquals("Book", book.displayName());
        assertEquals(
                BigInteger.valueOf(100_000L),
                book.priceVnd()
        );
    }

    @Test
    void sumAndProductUseDifferentMonoids() {
        List<BigInteger> numbers = List.of(
                BigInteger.valueOf(2L),
                BigInteger.valueOf(3L),
                BigInteger.valueOf(4L)
        );

        assertEquals(
                BigInteger.valueOf(9L),
                TypeClassRepresentationDemo.fold(
                        numbers,
                        TypeClassRepresentationDemo.integerSum()
                )
        );

        assertEquals(
                BigInteger.valueOf(24L),
                TypeClassRepresentationDemo.fold(
                        numbers,
                        TypeClassRepresentationDemo.integerProduct()
                )
        );
    }

    @Test
    void emptyFoldReturnsTheMonoidIdentity() {
        List<BigInteger> noNumbers = List.of();

        assertEquals(
                BigInteger.ZERO,
                TypeClassRepresentationDemo.fold(
                        noNumbers,
                        TypeClassRepresentationDemo.integerSum()
                )
        );

        assertEquals(
                BigInteger.ONE,
                TypeClassRepresentationDemo.fold(
                        noNumbers,
                        TypeClassRepresentationDemo.integerProduct()
                )
        );
    }

    @Test
    void monoidLawsHoldForSampledBigIntegers() {
        List<BigInteger> samples = List.of(
                BigInteger.valueOf(-10L),
                BigInteger.ZERO,
                BigInteger.ONE,
                BigInteger.valueOf(2L),
                BigInteger.valueOf(7L)
        );

        var monoids = List.of(
                TypeClassRepresentationDemo.integerSum(),
                TypeClassRepresentationDemo.integerProduct()
        );

        for (var monoid : monoids) {
            var empty = monoid.empty();

            for (var a : samples) {
                assertEquals(
                        a,
                        monoid.combine(empty, a)
                );

                assertEquals(
                        a,
                        monoid.combine(a, empty)
                );

                for (var b : samples) {
                    for (var c : samples) {
                        var left = monoid.combine(
                                monoid.combine(a, b), c
                        );

                        var right = monoid.combine(
                                a, monoid.combine(b, c)
                        );

                        assertEquals(left, right);
                    }
                }
            }
        }
    }

    @Test
    void comparatorOrdersByPriceThenSku() {
        var bag = product("BAG", "Bag", 80_000L);
        var book = product("BOOK", "Book", 80_000L);
        var pen = product("PEN", "Pen", 40_000L);

        var sorted = List.of(bag, pen, book).stream()
                .sorted(
                        TypeClassRepresentationDemo.priceThenSku()
                )
                .toList();

        assertEquals(
                List.of(pen, bag, book),
                sorted
        );
    }

    @Test
    void comparatorIsNotNecessarilyConsistentWithEquals() {
        var first = product(
                "BOOK", "Book", 100_000L
        );
        var second = product(
                "BOOK", "Book, updated", 100_000L
        );

        assertNotEquals(first, second);

        Comparator<TypeClassRepresentationDemo.Product>
                comparator =
                        TypeClassRepresentationDemo.priceThenSku();

        assertEquals(
                0,
                comparator.compare(first, second)
        );

        Set<TypeClassRepresentationDemo.Product> sortedSet =
                new TreeSet<>(comparator);

        sortedSet.add(first);
        sortedSet.add(second);

        assertEquals(1, sortedSet.size());

        Set<TypeClassRepresentationDemo.Product> hashSet =
                new HashSet<>();

        hashSet.add(first);
        hashSet.add(second);

        assertEquals(2, hashSet.size());
    }

    @Test
    void bigIntegerSumAvoidsLongOverflow() {
        BigInteger largerThanLong =
                BigInteger.valueOf(Long.MAX_VALUE)
                        .add(BigInteger.ONE);

        var result = TypeClassRepresentationDemo.fold(
                List.of(
                        BigInteger.valueOf(Long.MAX_VALUE),
                        BigInteger.ONE
                ),
                TypeClassRepresentationDemo.integerSum()
        );

        assertEquals(largerThanLong, result);
    }
}
```

### 17.1. Test luật không thay thế chứng minh toán học

`monoidLawsHoldForSampledBigIntegers` chỉ kiểm tra một **tập hữu hạn giá trị**. Đó là bằng chứng thực nghiệm hữu ích để phát hiện lỗi triển khai, **không phải chứng minh cho mọi `BigInteger`**.

Trong dự án lớn, có thể dùng *property-based testing* để sinh dữ liệu, thu nhỏ phản ví dụ (*shrinking*) và kiểm tra luật. Vẫn cần suy luận về miền định nghĩa, hiệu ứng và ràng buộc dữ liệu.

### 17.2. Test hành vi cần giữ đúng ngữ nghĩa miền

`distinctBySkuKeepsTheFirstRepresentative` cho thấy chiến lược so sánh được dùng đúng. Nhưng **giữ bản ghi đầu tiên** có thể không phù hợp trong catalog sản xuất nếu cần giữ bản giá **mới nhất** theo thời điểm hiệu lực.

Type class không quyết định **chính sách chọn bản ghi đại diện**. Thuật toán generic chỉ áp dụng Eq mà caller yêu cầu; domain vẫn phải quyết định nên loại trùng, merge hay từ chối dữ liệu mâu thuẫn.

### 17.3. Kiểm tra lawfulness trước khi tối ưu bằng parallel

Nếu muốn:

```java
var sum = numbers.parallelStream()
        .reduce(
                monoid.empty(),
                monoid::combine
        );
```

cần biết `combine` **kết hợp đúng luật**, **không can thiệp nguồn**, và việc xử lý thứ tự có phù hợp với kết quả mong muốn. Khi dùng dạng reduce ba tham số, còn có hợp đồng tương thích giữa accumulator và combiner.

**Lưu ý:** phép kết hợp có tính kết hợp chưa chắc giao hoán. Nếu nguồn không có encounter order hoặc thuật toán thay thứ tự, kết quả của phép nối chuỗi có thể khác. Luật đại số cho phép thay cách **nhóm**, không tự cho phép đổi **thứ tự các phần tử**.

## 18. Từ dictionary tường minh tới instance resolution

Trong Java demo, caller chọn:

```java
distinctBy(products, EQ_BY_SKU);
```

Mỗi nơi gọi phải biết và truyền strategy. Tính tường minh này có ưu điểm: **không mơ hồ đang dùng kiểu so sánh nào**.

Trong các ngôn ngữ có type class, compiler có thể giải quyết instance từ ràng buộc kiểu và scope. Điều đó giảm boilerplate nhưng tạo câu hỏi mới:

- Nếu có **nhiều instance khả dụng** cho cùng yêu cầu, compiler chọn cái nào?
- Nếu module khác khai báo một instance khác cho cùng class/type, có xảy ra xung đột không?
- Việc thêm import hoặc package có thể thay đổi khả năng tìm kiếm instance không?
- Nếu instance có luật sai, có thể phát hiện ở đâu?
- Một thư viện bên thứ ba có thể khai báo instance cho kiểu của thư viện khác không?

Đây là bài toán **coherence**: giữ việc chọn hành vi nhất quán, có thể dự đoán và không bị ảnh hưởng tùy tiện bởi tổ hợp thư viện.

### 18.1. Vì sao duplicate instance có thể gây khó hiểu?

Hãy hình dung:

```text
Eq<Product> theo SKU
Eq<Product> theo toàn bộ field
```

Nếu ngôn ngữ có cơ chế “tìm một Eq<Product> tự động” nhưng không có quy tắc chọn rõ, lời gọi:

```text
contains(products, target)
```

không đủ thông tin để xác định cách so sánh.

Ở Java, ta truyền dictionary tường minh. Ở Haskell, cách phổ biến để tách instance là **dùng các kiểu wrapper/newtype khác nhau** cho các ngữ nghĩa khác nhau. Một số ngôn ngữ dùng giải quyết instance theo scope và có luật ưu tiên/ambiguity riêng.

### 18.2. Newtype có thể giúp chọn instance đúng

Ví dụ ý tưởng:

```haskell
newtype BySku = BySku Product
newtype ByFullValue = ByFullValue Product

instance Eq BySku where
  ...
instance Eq ByFullValue where
  ...
```

Đây là **mã phác họa** (không định nghĩa `Product` hay thân instance). Mục đích là: **hai kiểu khác nhau** có thể có hai instance `Eq` khác nhau mà không gây cạnh tranh trực tiếp trên một kiểu `Product` duy nhất.

Một wrapper cũng nhắc caller rằng **tiêu chí so sánh là một quyết định có ý nghĩa** chứ không phải implementation detail.

## 19. Orphan instances và nguy cơ xung đột giữa thư viện

Một *orphan instance* thường chỉ instance được khai báo trong một module **không sở hữu type class cũng không sở hữu kiểu dữ liệu liên quan** (cách diễn đạt chuẩn cho Haskell).

Ví dụ khái niệm:

```text
Library A định nghĩa type class Show
Library B định nghĩa kiểu ThirdPartyRecord
Module C khai báo instance Show ThirdPartyRecord
```

Nếu một module D khác cũng định nghĩa instance tương tự, khi một ứng dụng nhập cả hai, có thể xảy ra xung đột hoặc làm hành vi khó kiểm soát.

**Không nên nói “mọi orphan instance đều bị cấm ở Haskell”**: ngôn ngữ có quy tắc và cảnh báo, còn cách tổ chức instance hợp lệ phụ thuộc compiler, module và extensions. Về thiết kế thư viện, ưu tiên đặt instance tại nơi sở hữu class/type hoặc dùng wrapper có tên để giảm xung đột.

### 19.1. Coherence không đồng nghĩa mọi ngôn ngữ giải quyết như nhau

- **Haskell:** instance resolution và các quy tắc về instance chồng lấn phụ thuộc các cơ chế/ngôn ngữ mở rộng cụ thể; thông thường cần thiết kế instance nhất quán theo class và type.
- **Scala 3:** sử dụng contextual abstractions như `given` và `using`; việc tìm giá trị cho type class phụ thuộc scope và luật resolution của Scala, có thể báo ambiguity.
- **Rust:** traits và coherence/orphan rules kiểm soát việc triển khai trait cho kiểu, phần nào giải quyết vấn đề xung đột triển khai. Nó **không phải** cùng cơ chế type class Haskell.

Khi chuyển một pattern từ ngôn ngữ này sang ngôn ngữ khác, hãy chuyển **mục đích thiết kế**, không giả định cú pháp và luật resolution tương đương.

## 20. Ví dụ so sánh: Scala 3 `given` và `using`

Trong Scala 3, có thể mô tả một kiểu hiển thị như sau:

```scala
final case class Sku(value: String)

trait Show[A]:
  def show(value: A): String

given skuShow: Show[Sku] with
  def show(value: Sku): String =
    value.value

def render[A](value: A)(using instance: Show[A]): String =
  instance.show(value)

@main def showDemo(): Unit =
  println(render(Sku("BOOK")))
```

Mô hình:

1. `Show[A]` nói cần một phép `show` cho `A`.
2. `given skuShow` cung cấp một instance cho `Sku`.
3. `render[A]` đòi một instance qua `using`.
4. Caller không nhất thiết truyền trực tiếp khi compiler tìm được given phù hợp trong scope.

Đây là **ví dụ minh họa Scala 3**, không phải code Java 17. Hệ thống contextual resolution của Scala có các quy tắc scope/ưu tiên riêng; khi có nhiều given phù hợp, phải xem liệu compiler báo ambiguity hoặc có quy tắc chọn rõ không.

### 20.1. Scala không làm mất nhu cầu chọn đúng nghĩa

Dù compiler hỗ trợ given, nếu ứng dụng có **hai cách hiển thị khác nhau**, cần thiết kế scope, wrapper hoặc truyền instance có chủ đích để caller biết đang dùng chính sách nào.

Cơ chế tự động chỉ hữu ích khi **hành vi được chọn đúng và không bất ngờ**.

## 21. Ví dụ so sánh: Rust traits

Rust có **traits** để mô tả hành vi:

```rust
struct Sku(String);

trait Show {
    fn show(&self) -> String;
}

impl Show for Sku {
    fn show(&self) -> String {
        self.0.clone()
    }
}

fn render<T: Show>(value: &T) -> String {
    value.show()
}

fn main() {
    let sku = Sku(String::from("BOOK"));
    println!("{}", render(&sku));
}
```

Một `trait` mô tả tập phương thức, `impl` định nghĩa hành vi cho kiểu. `T: Show` là ràng buộc yêu cầu kiểu hỗ trợ trait.

**Điểm gần với type class:** mô tả hành vi theo kiểu và dùng ràng buộc generic để chọn implementation.

**Điểm không được đồng nhất:** Rust có cơ chế trait resolution/coherence/orphan riêng, phương thức có thể gọi qua đối tượng hoặc generic, và các luật trait do thư viện/thiết kế quy định chứ không tự chứng minh qua cú pháp.

### 21.1. Tại sao Rust cũng thường cần wrapper?

Thông thường không thể khai báo hai `impl Show for Sku` cạnh tranh cho cùng một trait/kiểu trong cùng ngữ cảnh coherent. Nếu cần hai biểu diễn, có thể dùng các wrapper khác nhau hoặc truyền formatter/strategy tường minh.

Đây cùng một nhu cầu **làm rõ ý nghĩa**, dù công cụ ngôn ngữ khác nhau.

## 22. Lựa chọn biểu diễn số tiền và đơn vị

Một bài toán thường gặp khi dùng Monoid cho tiền:

```java
Monoid<BigInteger> sum =
        TypeClassRepresentationDemo.integerSum();
```

`BigInteger` chỉ là **số nguyên tùy ý**. Nó không nói đơn vị là VND, USD, số lượng hay điểm thưởng.

Nếu nghiệp vụ có nhiều đơn vị, một kiểu:

```java
record MoneyVnd(BigInteger amount) {
    MoneyVnd {
        java.util.Objects.requireNonNull(amount, "amount");

        if (amount.signum() < 0) {
            throw new IllegalArgumentException(
                    "Negative money amount"
            );
        }
    }

    MoneyVnd plus(MoneyVnd other) {
        return new MoneyVnd(amount.add(other.amount));
    }
}
```

làm đơn vị rõ hơn. Khi đó, có thể xây một `Monoid<MoneyVnd>` cho phép cộng (giá trị đơn vị là 0 VND) và dùng ở các phép tổng hợp.

### 22.1. Không lấy phép nhân tiền làm một Monoid nghiệp vụ tùy tiện

Phép nhân hai số `BigInteger` có Monoid toán học. Nhưng **nhân hai khoản tiền VND với nhau** thường không cho một khoản tiền VND theo đúng phân tích thứ nguyên. Do đó:

- `Monoid<BigInteger>` với phép nhân hợp lệ về toán học.
- `Monoid<MoneyVnd>` với phép nhân **không mặc nhiên hợp lệ** về nghiệp vụ.
- Phép `MoneyVnd × quantity` là phép nhân với **số lượng không có đơn vị**, cần mô hình riêng.

**Luật toán học đúng không đồng nghĩa phép toán có nghĩa trong domain**.

### 22.2. Bài học về lựa chọn representation

Khi chọn kiểu dữ liệu, tự hỏi:

- Kiểu nền có chứa đủ thông tin đơn vị và trạng thái chưa?
- Instance có biểu diễn một hành vi duy nhất hay nhiều biến thể?
- Nếu có nhiều biến thể, wrapper hoặc tham số tường minh có giúp tránh chọn sai?
- Luật algebraic có đúng với miền dữ liệu đã chọn?
- Có cần kiểm tra overflow, làm tròn hoặc chuyển đổi tiền tệ?
- Có làm mất thông tin vì “cho hợp generic” không?

Đây là lý do type class thuộc chủ đề **mô hình dữ liệu**, không chỉ là một kỹ thuật code reuse.

## 23. Type class và thiết kế mô hình lỗi

Một lỗi dễ mắc khi triển khai `Show<Result<T>>` là dùng `show` để lộ nguyên văn exception hoặc giá trị nhạy cảm:

```text
Result<Payment>
    ├── Ok(payment)
    └── Err(databaseException)
```

Một renderer cho người dùng và một logger nội bộ thường cần các **ngữ nghĩa hiển thị khác nhau**. Cùng là hành vi `Show` nhưng khác mức thông tin được phép công bố.

Ví dụ:

```text
ShowUser<PaymentError>   → "Không thể xử lý thanh toán."
ShowAudit<PaymentError>  → ErrorCode + correlationId
```

Đây là cấu trúc khái niệm, không phải một class cụ thể bắt buộc phải tạo. Điểm chính là **đặt tên đúng năng lực trong đúng bối cảnh**; không giả định một `toString()` duy nhất an toàn cho tất cả nơi dùng.

### 23.1. Type class không quyết định cách xử lý thất bại

Nếu có:

```text
Result<Invoice,InvoiceError>
```

thì các hành vi:

- Hiển thị lỗi.
- So sánh lỗi.
- Kết hợp nhiều lỗi.
- Chuyển lỗi thành HTTP response.

là những **năng lực riêng**. Không bắt mọi thứ vào một class `UniversalResultTools` có hàng loạt logic không liên quan.

Một cấu trúc theo kiểu dữ liệu cho phép **tổ chức và tái sử dụng**, nhưng vẫn cần contract về đường lỗi, retry, cancellation và tính đúng.

## 24. Điểm giao với Functor, Applicative và Monad

Bài này tập trung vào **type class như cách mô tả hành vi theo kiểu**, nhưng ba type class trong lập trình hàm thường được nhắc cùng nhau:

| Type class | Năng lực cốt lõi | Điều kiện sử dụng |
| --- | --- | --- |
| `Functor` | `map/fmap`: áp hàm trong ngữ cảnh | Có kiểu cấu trúc hỗ trợ map đúng luật |
| `Applicative` | Kết hợp các phép tính trong ngữ cảnh | Có `pure` và một cách áp hàm trong ngữ cảnh |
| `Monad` | Nối một bước phụ thuộc giá trị từ bước trước | Có `pure` và `flatMap/bind` đúng luật |

Ví dụ:

```text
Functor:
    Optional<A> + (A → B)
        → Optional<B>

Applicative (trực giác):
    Validation<A> + Validation<B>
        → Validation<Pair<A,B>>

Monad:
    Result<A> + (A → Result<B>)
        → Result<B>
```

**Đừng đánh đồng cả ba với các method Java cùng tên.** Mỗi cấu trúc có luật và mục đích khác nhau. `Validation` tích lũy lỗi độc lập có thể rất hữu ích ở tầng Applicative; `Result.flatMap` thường diễn đạt fail-fast khi bước sau phụ thuộc giá trị trước.

### 24.1. Hợp đồng luật là phần quan trọng nhất của abstraction

Một thư viện có thể cung cấp các method:

```text
map
ap
flatMap
```

nhưng nếu chúng không tuân luật hoặc phá cấu trúc khi gặp null/exception, người dùng không thể áp dụng các suy luận đại số một cách an toàn. Đó là lý do **giải thích type class nên luôn nói về instance và luật**, không chỉ viết thêm một interface.

## 25. Khi nào không cần type class?

Một thiết kế tốt không tìm cách đưa type class vào mọi method.

### 25.1. Chỉ có một phép biến đổi đơn giản

```java
BigInteger total =
        prices.stream()
                .reduce(
                        BigInteger.ZERO,
                        BigInteger::add
                );
```

Nếu ứng dụng chỉ cần cộng một danh sách, đoạn code này có thể trực tiếp hơn việc tạo `Monoid<BigInteger>` riêng rồi truyền vào.

### 25.2. Tập trạng thái đóng và có quy tắc miền riêng

Khi xử lý:

```text
PaymentState:
    Pending
    Authorized
    Captured
    Failed
```

một sealed hierarchy và logic phân nhánh tường minh có thể là mô hình trung thực hơn một interface `Processable<State>` quá rộng.

### 25.3. Hành vi là bất biến của bản thân đối tượng

Nếu mỗi `MoneyVnd` có thể cộng với một `MoneyVnd` khác bằng một quy tắc rõ, phương thức `plus` trên record có thể là lựa chọn tốt.

### 25.4. Không có khả năng tái sử dụng thực sự

Tạo `Eq`, `Show`, `Semigroup` và một registry cho **một kiểu chỉ dùng ở một chỗ** có thể làm tăng số file, số tên và mức độ trừu tượng mà không giảm chi phí bảo trì.

### 25.5. Kiểu generic che giấu lỗi đơn vị

Nếu API nhận `Monoid<Object>` và `List<Object>`, compiler không còn giúp xác nhận giá trị bên trong là tiền, điểm, hay số lượng. **Đừng hy sinh type safety của miền dữ liệu để tăng vẻ tổng quát.**

## 26. Hiệu năng và lựa chọn cấu trúc dữ liệu

Những yếu tố thường đáng đo hơn việc “dictionary chậm hay nhanh”:

- `distinctBy` của demo là `O(n²)`, dù `Eq` chỉ là một lời gọi rất nhỏ.
- Nếu xác định duy nhất theo SKU, `Map<Sku,Product>` hoặc `Set<Sku>` có thể đạt lookup tốt hơn, nhưng mang **chính sách chọn bản ghi** khác.
- `BigInteger` tránh overflow fixed-width nhưng cấp phát và thao tác số học có chi phí hơn primitive `long`.
- `List.copyOf` và `Stream.toList()` tạo snapshot container, nhưng **không sao chép sâu các phần tử mutable**.
- Một callback có thể được JIT tối ưu hoặc inline, nhưng phải đo bằng workload đại diện.
- Việc tạo dictionary mỗi lần lặp có thể tạo allocation không cần thiết nếu implementation không trạng thái, nhưng không nên tạo singleton có mutable state chỉ để tiết kiệm cấp phát.
- Một phép `combine` có side effect sẽ khó dùng an toàn trong parallel reduction, bất kể hiệu năng có vẻ tốt.

### 26.1. Test luật trước, benchmark sau

Nếu một Monoid không kết hợp, kết quả parallel reduction có thể phụ thuộc cách nhóm phần tử. Sửa vấn đề ấy quan trọng hơn tìm cách làm phép kết hợp chạy nhanh.

Đánh giá bằng:

1. **Độ đúng của luật**.
2. **Độ đúng của hợp đồng nghiệp vụ**.
3. **Khả năng đọc và bảo trì**.
4. **Hiệu năng trên dữ liệu thực**.

Không có phép đo nào thay thế được ba bước đầu.

## 27. Một checklist review cho API theo kiểu type class

- [ ] Type class mô tả **một năng lực có nghĩa** chứ không chỉ gom những helper không liên quan.
- [ ] Mỗi instance có **luật và miền đầu vào** được nêu rõ.
- [ ] Có test lawfulness cho `Eq`, comparator, `Semigroup`, `Monoid` hoặc `Functor` khi cần.
- [ ] Một dictionary không đọc/ghi trạng thái mutable ngoài hợp đồng nếu thuật toán yêu cầu purity.
- [ ] Nhiều cách hiểu của cùng một kiểu được **đặt tên/biểu diễn tường minh**.
- [ ] Không nhầm `Eq<T>` truyền vào với `T.equals/hashCode` của Java collections.
- [ ] Không dùng comparator không nhất quán với equals trong `TreeSet` mà không hiểu hậu quả.
- [ ] `Show` được chọn theo đối tượng sử dụng; không để lộ dữ liệu nhạy cảm vì `toString`.
- [ ] Monoid có phần tử đơn vị đúng **cả hai phía**.
- [ ] Phép kết hợp có tính kết hợp trên miền được công bố.
- [ ] Không giả định phép kết hợp phải giao hoán.
- [ ] Khi dùng số học hữu hạn, có chính sách overflow rõ ràng.
- [ ] Kiểu dữ liệu có bảo vệ đơn vị tiền, trạng thái và bất biến nghiệp vụ.
- [ ] Không tạo wrapper nhiều tầng nếu chúng không thêm thông tin hoặc ràng buộc thật.
- [ ] Nếu dùng instance resolution tự động, kiểm tra scope, ambiguity, overlap và coherence.
- [ ] Không khai báo orphan instance tùy tiện trong thư viện chia sẻ.
- [ ] Không giả định Java 17 hỗ trợ native HKT/type class như Haskell.
- [ ] Abstraction tổng quát có **lợi ích reuse thực sự**, không chỉ làm ví dụ trở nên khó đọc.
- [ ] Đã kiểm thử các trường hợp lỗi, null, giá trị biên và sự ổn định của dữ liệu bất biến.
- [ ] Nếu algorithm được song song hóa, kiểm tra luật, tính thuần, thứ tự và chi phí.

Checklist là **công cụ đặt câu hỏi**, không phải thang điểm “càng nhiều type class càng tốt”. Một model đơn giản với record, phương thức có tên và một vài callback đúng chỗ vẫn có thể là thiết kế functional rất tốt.

## 28. Những nhầm lẫn thường gặp

**“Type class trong Haskell là class hướng đối tượng của Java.”** Không. Chúng khác cơ chế ràng buộc kiểu, instance và dispatch.

**“Có functional interface trong Java nghĩa là đã có type class native.”** Không. Java có thể truyền dictionary tường minh nhưng không tự giải quyết ràng buộc như Haskell.

**“Type class chỉ là method overload.”** Không. Nó còn có ràng buộc kiểu và các instance có hợp đồng/luật chung.

**“Một interface có method `combine` chắc chắn là Semigroup.”** Sai. Cần tính kết hợp.

**“Monoid chỉ là một phép cộng.”** Không. Nó là phép kết hợp có tính kết hợp và phần tử đơn vị; có nhiều ví dụ khác cộng số.

**“Một kiểu chỉ có một Monoid toán học.”** Sai. `BigInteger` có thể là Monoid với cộng hoặc nhân.

**“Haskell có thể dùng hai instance giống hệt `Monoid Integer` trong mọi scope mà không mơ hồ.”** Không. Cần quy tắc coherence; wrapper/newtype là cách phổ biến để phân biệt.

**“Kiểu `Sum<Integer>` chỉ thêm boilerplate vô nghĩa.”** Không nhất thiết. Nó có thể nêu rõ instance/semantics mà thuật toán cần.

**“Dùng `Math.addExact` trên mọi `long` là Monoid toán học toàn phần.”** Không nếu overflow có thể ném exception; cần xác định miền.

**“Số nguyên cộng có tính kết hợp nên mọi phép tính tiền đều an toàn.”** Không. Tiền có đơn vị, âm/dương, làm tròn, chuyển đổi ngoại tệ và chính sách nghiệp vụ.

**“`Eq<Product>` theo SKU khiến `HashSet<Product>` tự so sánh theo SKU.”** Không. HashSet dựa trên `equals/hashCode` của Product.

**“Comparator trả 0 nghĩa là hai object chắc chắn equals.”** Không. `TreeSet` dùng comparator để xem là cùng phần tử trong set, gây hậu quả nếu comparator không nhất quán với equals.

**“Show luôn đủ để serialize dữ liệu rồi đọc lại.”** Không. Cần hợp đồng codec/serializer và test round-trip.

**“Có hàm `map` nghĩa là Functor đúng luật.”** Không. Cần luật identity/composition theo ngữ nghĩa đã định.

**“Functor và Monad giống nhau vì đều có map/flatMap.”** Không. Chúng cung cấp năng lực khác nhau; Monad nối phép tính phụ thuộc, Functor chỉ map giá trị.

**“Java 17 có higher-kinded types như Haskell.”** Không có cơ chế tổng quát native đó.

**“Rust traits, Scala givens và Haskell type classes có luật giải quyết instance giống nhau.”** Không. Chúng có nhiều ý tưởng chung nhưng khác cơ chế.

**“Orphan instances luôn tốt vì mở rộng hành vi mà không sửa kiểu.”** Không. Có nguy cơ xung đột/coherence; cần wrapper hoặc tổ chức module có trách nhiệm.

**“Các luật đại số được compiler chứng minh khi triển khai interface.”** Thường không. Compiler chủ yếu kiểm tra kiểu; luật cần thiết kế, test và suy luận.

**“Mọi luật phải được test bằng vài ví dụ là đủ chứng minh.”** Không. Test hữu hạn chỉ tìm phản ví dụ, không thay thế chứng minh tổng quát.

**“Type class luôn giúp code chạy nhanh hơn.”** Không. Đây trước hết là abstraction về hành vi và luật; hiệu năng còn phụ thuộc thuật toán, representation và compiler.

**“Một kiến trúc càng functional càng phải có càng nhiều type class.”** Không. Mục tiêu là dữ liệu/hiệu ứng rõ, quy tắc đúng và API dễ sử dụng.

## 29. Bài tập vận dụng

### Bài 1 — Phân biệt class, instance, kiểu

Cho định nghĩa `Eq` và một `instance Eq Sku` trong Haskell. Chỉ ra đâu là type class, đâu là kiểu, đâu là instance, và hàm `contains :: Eq a => ...` cần năng lực gì.

### Bài 2 — Ba kiểu đa hình

Viết một ví dụ cho parametric polymorphism, một ví dụ cho subtype polymorphism và một ví dụ cho ad-hoc polymorphism. Giải thích vì sao `identity<T>` không cần dictionary.

### Bài 3 — Dictionary passing

Từ `containsBy(values,target,Eq<T>)` trong Java 17, diễn giải cách một compiler type class có thể truyền dictionary ngầm. Điểm nào Java **không tự cung cấp**?

### Bài 4 — Hai kiểu bằng nhau

Tạo hai `Product` cùng SKU nhưng khác giá, tên. So sánh bằng `EQ_BY_SKU` và `EQ_BY_FULL_VALUE`. Nếu dùng `HashSet<Product>`, số phần tử phụ thuộc cơ chế nào?

### Bài 5 — Luật của Eq

Viết bộ test kiểm tra phản xạ, đối xứng và bắc cầu cho một `Eq<Customer>` dựa trên mã khách hàng. Tạo một `Eq` cố tình sai tính bắc cầu, mô tả vì sao loại trùng có thể cho kết quả bất ngờ.

### Bài 6 — Comparator sai

Tạo một comparator trả hiệu `a.price - b.price` bằng cách ép về `int`. Chọn cặp giá trị phát sinh overflow và thay implementation bằng `Comparator.comparingLong` hoặc `Long.compare`. Test các luật so sánh.

### Bài 7 — TreeSet và equals

Tạo hai `Product` cùng SKU và giá nhưng khác tên. Thêm vào `HashSet` và `TreeSet` dùng `priceThenSku`. Vì sao kích thước hai tập có thể khác?

### Bài 8 — Hai cách hiển thị

Tạo một `Show<Product>` dùng ở màn hình khách và một `Show<Product>` dùng ở bảng SKU. Không sửa `Product`. Viết test đảm bảo formatter không thay đổi giá trị dữ liệu nguồn.

### Bài 9 — Codec không phải Show

Một API dùng `show` để tạo dữ liệu JSON rồi parse trở lại. Tại sao điều đó không được bảo đảm từ hợp đồng Show? Thiết kế `Codec<T>` với `encode` và `decode` có kết quả lỗi.

### Bài 10 — Semigroup hợp lệ

Cho phép nối chuỗi, phép trừ số nguyên và phép hợp tập hợp. Xác định phép nào có tính kết hợp. Viết ví dụ cụ thể khi luật không đúng.

### Bài 11 — Monoid phần tử đơn vị

Với số nguyên cộng/nhân, xác định `empty` cho từng Monoid. Giải thích vì sao `empty=0` sai cho phép nhân nếu muốn có đơn vị hai phía.

### Bài 12 — Nhiều instance một kiểu

Giải thích vì sao `integerSum()` và `integerProduct()` có thể cùng áp dụng cho `BigInteger`, nhưng caller phải chọn rõ phép kết hợp. Đề xuất wrapper theo tinh thần `Sum` và `Product`.

### Bài 13 — Property test Monoid

Sinh nhiều số `BigInteger` và kiểm tra:

```text
combine(empty,a) = a
combine(a,empty) = a
combine(combine(a,b),c) = combine(a,combine(b,c))
```

Kiểm thử cả cộng và nhân. Nêu giới hạn của test hữu hạn.

### Bài 14 — Monoid sai luật

Tạo một `Monoid<Integer>` dùng phép trừ, giá trị đơn vị 0. Viết test làm lộ cả vi phạm associativity lẫn vi phạm left identity.

### Bài 15 — BigInteger và long

So sánh `BigInteger.add` với `Math.addExact` trên các số gần `Long.MAX_VALUE`. Vì sao cần nói rõ miền khi gọi phép toán là Monoid?

### Bài 16 — Hợp thành kết quả từ Monoid

Dùng `fold` của ví dụ tính tổng các giá sản phẩm. Thay bằng `integerProduct()` rồi giải thích tại sao kết quả có thể đúng về cấu trúc toán học nhưng **sai mục tiêu nghiệp vụ**.

### Bài 17 — Functor và kind

Trong Haskell, giải thích vì sao `Functor f` yêu cầu `f` là cấu trúc nhận một tham số kiểu. So sánh với `Eq a` và ghi hai luật Functor.

### Bài 18 — Java 17 và HKT

Thử phác họa một `Functor<F>` tổng quát cho cả `List<T>` và `Optional<T>`. Chỉ ra giới hạn higher-kinded type của Java 17 và đề xuất khi nào nên dùng mapper cụ thể thay vì tạo encoding phức tạp.

### Bài 19 — Optional và luật map

Thử kiểm tra identity và composition trên `Optional` với mapper **không trả null**. Sau đó thử mapper trả null và phân tích lý do cần thận trọng khi chuyển `optional.map(f).map(g)` thành `optional.map(f.andThen(g))`.

### Bài 20 — Applicative và Monad

Một form có ba lỗi validation độc lập, trong khi một bước tra giá phụ thuộc SKU đã được parse. Mô hình nào phù hợp với từng trường hợp: `Validation` kiểu Applicative hay `Result` fail-fast kiểu Monad? Giải thích sự phụ thuộc dữ liệu.

### Bài 21 — Coherence và instance resolution

Giả sử hai thư viện độc lập đều định nghĩa cách hiển thị cho cùng kiểu. Rủi ro gì xảy ra khi ứng dụng ghép cả hai? Đề xuất phương án dùng wrapper hoặc chọn dictionary tường minh.

### Bài 22 — Orphan instance

Tạo một tình huống module C muốn khai báo instance cho type class của A và kiểu của B. Lý giải rủi ro và vì sao có thể dùng wrapper tại C để biểu đạt ý định rõ hơn.

### Bài 23 — So sánh Scala/Rust/Java

Từ `Show<Sku>`, diễn giải ba cách:

- Java: truyền `Show<Sku>` như một tham số.
- Scala 3: `given`/`using`.
- Rust: `trait Show` và `impl Show for Sku`.

Chỉ ra điểm chung và điều không được coi là tương đương.

### Bài 24 — Thiết kế MoneyVnd

Tạo `record MoneyVnd(BigInteger amount)` với invariant không âm. Viết `plus` và một `Monoid<MoneyVnd>` cho phép cộng. Kiểm tra zero identity và associativity.

### Bài 25 — Không tự tạo Monoid nhân tiền

Nếu `MoneyVnd × MoneyVnd` được đưa vào một Monoid, đơn vị của kết quả là gì? Vì sao hai số nhân được trong `BigInteger` không có nghĩa hai khoản tiền nhân nhau là một khoản tiền hợp lệ?

### Bài 26 — Lựa chọn kiến trúc

Một dự án có một kiểu `Invoice` và chỉ một formatter. Dự án khác có 20 kiểu miền và ba định dạng xuất mỗi kiểu. Chọn phương thức class, interface, strategy hoặc type-class-like dictionaries cho từng dự án; giải thích chi phí và lợi ích.

### Bài 27 — Một thiết kế quá trừu tượng

Một người đề xuất tạo `TypeclassRegistry<Object>` để mọi phép tính dùng lookup động. Hãy phản biện về type safety, runtime errors, discoverability, coherence và khả năng debug. Đề xuất cách đơn giản hơn.

### Bài 28 — Kiểm thử lawfulness trong code review

Một đồng đội thêm một `Eq<Order>`, một `Comparator<Order>` và một `Monoid<OrderStats>`. Lập checklist test luật, invariant và effect cần bảo vệ. Tại sao test giá trị đúng một ví dụ thành công là chưa đủ?

### Bài 29 — Tối ưu loại trùng

`distinctBy` demo chạy `O(n²)`. Nếu chỉ cần một bản ghi cho mỗi SKU trong một danh sách rất lớn, hãy đề xuất sử dụng `Map<Sku,Product>`. Cần chọn chính sách “giữ bản đầu”, “giữ bản cuối” hay “từ chối xung đột” thế nào?

### Bài 30 — Mini code review tổng hợp

Một module đưa ra các quyết định:

```text
Eq<Product>      = so sánh toàn bộ dữ liệu
Show<Product>    = product.toString()
Monoid<Long>     = Math.addExact
Comparator<Prod> = (a,b) -> (int)(a.price-b.price)
```

Hãy đánh giá:

1. Ngữ nghĩa Eq có phù hợp với định danh SKU không?
2. Show có an toàn cho người dùng và đủ cho persistence không?
3. Monoid<Long> với `addExact` có toàn phần không?
4. Comparator có overflow và vi phạm luật thứ tự không?
5. Lựa chọn dictionary/wrapper nào nên được đặt tên rõ?
6. Những test luật và regression tests nào cần bổ sung?

### Câu hỏi tự kiểm tra

**Nếu Java có một `interface Monoid<T>` với `empty()` và `combine(a,b)`, liệu chỉ cần implement interface là bảo đảm đã có một Monoid đúng luật?**

**Không.** Interface chủ yếu mô tả **hình dạng thao tác**; Monoid còn yêu cầu `combine` có **tính kết hợp** và `empty` là **đơn vị trái và phải** trên miền giá trị được công bố. Một implementation dùng phép trừ có thể compile nhưng không thỏa luật. Một implementation dùng `Math.addExact` có thể phù hợp với **miền không overflow**, nhưng không toàn phần trên mọi `long` nếu muốn tính không ném exception. Ta cần **hợp đồng, kiểu dữ liệu, suy luận và kiểm thử** — không chỉ chữ ký.

## 30. Tổng kết

**Type class là một cách mô tả hành vi theo kiểu**, giúp tách *năng lực mà thuật toán cần* khỏi *kiểu dữ liệu mà thuật toán thao tác*.

Có năm kết luận quan trọng:

1. **Phân biệt type class, instance và luật.** `Eq`, `Show`, `Semigroup`, `Monoid`, `Functor` không chỉ là tên interface. Chúng mô tả những năng lực, đôi khi kèm luật đại số mà instance cần tuân theo.
2. **Đặt tên rõ ngữ nghĩa của cùng một kiểu.** `Product` có thể so sánh theo SKU hoặc toàn bộ bản ghi; `BigInteger` có thể kết hợp bằng cộng hoặc nhân. Truyền dictionary tường minh hoặc dùng wrapper/newtype giúp lựa chọn có chủ đích.
3. **Hiểu giới hạn của ngôn ngữ.** Haskell có type classes và instance resolution; Scala 3 có contextual abstractions; Rust có traits/coherence rules. Java 17 có thể học và triển khai ý tưởng bằng generic interface/Strategy, nhưng **không có type classes hay higher-kinded type parameters native như Haskell**.
4. **Giữ đúng luật và ý nghĩa miền.** Luật Eq/Monoid/Functor hỗ trợ refactor, fold và tổng hợp. Nhưng dữ liệu tiền tệ, đơn vị, overflow, lỗi và quyền truy cập vẫn cần được mô hình hóa riêng.
5. **Chọn abstraction theo nhu cầu.** Một phép cộng đơn giản có thể chỉ cần `BigInteger::add`. Type-class-like design hữu ích khi cần nhiều thuật toán generic và nhiều năng lực có luật rõ ràng, nhưng không nên thêm lớp trừu tượng chỉ để code trông “functional” hơn.

Tư duy type class giúp người thiết kế hỏi câu có giá trị hơn “class này nên có method gì?”: **“Thuật toán thực sự cần năng lực nào, năng lực ấy có luật gì, và cách biểu diễn nào làm lựa chọn instance đúng được thể hiện rõ nhất?”** Khi trả lời được, ta có nền tảng tốt để hiểu sâu hơn về Functor, Applicative, Monad và cách phối hợp dữ liệu bất biến với các hàm có hợp đồng minh bạch.
