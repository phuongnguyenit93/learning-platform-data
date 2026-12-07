# Giới hạn biểu diễn higher-kinded type và type class trong Java

Java hỗ trợ **generic type** rất hữu ích: `List<String>`, `Optional<Integer>`, `Function<A,B>`, `Map<K,V>` và các lớp tự định nghĩa như `Box<T>`. Nhưng có một khác biệt quan trọng giữa **truyền kiểu phần tử** (`String`, `Integer`, `User`) và **truyền một họ kiểu còn đang chờ tham số**, chẳng hạn `List<_>` hoặc `Optional<_>`. Khác biệt này dẫn đến giới hạn khi muốn viết một API `map`, `traverse` hay `flatMap` **duy nhất** cho nhiều kiểu ngữ cảnh bằng hệ kiểu Java thông thường.

Trong lý thuyết lập trình hàm (*functional programming*), khái niệm **higher-kinded type (HKT)** và **type class** giúp diễn đạt những trừu tượng như Functor, Applicative, Monad, Foldable, Traversable. Trong Java, ta có thể **mô phỏng một phần** những mô hình ấy bằng wrapper, generic interface, marker/witness type và đối tượng cung cấp hành vi (*dictionary*). Tuy nhiên, việc mô phỏng có **giới hạn thật**: cú pháp phức tạp hơn, có thể cần ép kiểu không kiểm tra đầy đủ, và luật đại số không được trình biên dịch chứng minh.

Bài thuộc chương **Mô hình dữ liệu Java** trong module **FUNCTIONAL_PROGRAMMING**. Nó liên kết suy luận kiểu với **hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, Functor/Monad**, đồng thời giải thích đánh đổi khi đưa phong cách hàm vào hệ sinh thái Java. Các ví dụ chủ yếu theo **Java 8+**, trừ đoạn nói rõ tính năng mới hơn; không cần thư viện FP ngoài JDK để theo học.

Sau bài, người học có thể:

1. Phân biệt **kiểu thông thường**, **type constructor** và **kind** ở mức mô hình.
2. Giải thích vì sao Java viết được `List<A>` nhưng không diễn đạt trực tiếp tham số `F` để áp dụng như `F<A>`.
3. Nhận ra **type class** là cách tách hành vi khỏi kiểu dữ liệu, không đồng nhất với `interface` mà kiểu dữ liệu tự `implements`.
4. Cài một mô phỏng `Functor` bằng `Kind<F,A>`, **witness type** và dictionary, đồng thời nhận diện điểm cast cần cẩn trọng.
5. So sánh cách mô phỏng đó với các giải pháp Java đơn giản hơn: generic method, `map` riêng từng kiểu, `Function`, `Comparator`, `Optional` và `Stream`.
6. Giải thích quan hệ HKT với Functor/Applicative/Monad, partial type application, tính bất biến, type erasure và kiểm thử luật.
7. Đưa ra quyết định thiết kế thực tế: **khi nào cần mức trừu tượng HKT mô phỏng, khi nào không nên dùng**.

## 1. Bắt đầu từ generic bình thường

Java cho phép một lớp nhận tham số kiểu:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Optional;

class Basics {
    static void demo() {
        List<String> names = Arrays.asList("An", "Binh");
        Optional<Integer> age = Optional.of(24);
    }
}
```

Có hai góc nhìn:

- `String`, `Integer` là các **kiểu cụ thể** có thể xuất hiện như kiểu phần tử.
- `List`, `Optional` là những **họ kiểu**: khi cung cấp tham số `A`, ta thu được `List<A>` hoặc `Optional<A>`.

Ở mức ký hiệu:

```text
String                   : kiểu dữ liệu
List<String>             : kiểu dữ liệu
Optional<Integer>        : kiểu dữ liệu

List<_>                  : họ kiểu còn thiếu một tham số
Optional<_>              : họ kiểu còn thiếu một tham số
```

Ký hiệu `List<_>` chỉ dùng để minh họa tư duy; **đó không phải cú pháp hợp lệ để dùng như một kiểu trong Java**.

Ta có thể khai báo hàm generic đối với **kiểu phần tử**:

```java
import java.util.List;

class GenericMethods {
    static <A> A first(List<A> values) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("List must not be empty");
        }
        return values.get(0);
    }
}
```

`A` có thể thay bằng `String`, `Integer`, `User`, v.v. Nhưng `first` vẫn gắn với **một họ kiểu duy nhất** là `List`. Nó không nhận một tham số đại diện cho “bất kỳ họ kiểu một tham số nào”.

**Câu hỏi trung tâm:** Nếu muốn một cách định nghĩa `map` có thể áp dụng cho `List<A>`, `Optional<A>`, một cây `Tree<A>` hoặc cấu trúc `Box<A>`, ta làm thế nào để kiểu kết quả **giữ đúng họ kiểu ban đầu**?

## 2. Kind: nhìn vào “hình dạng tham số kiểu”

Trong lý thuyết kiểu, **kind** mô tả hình dạng của đối tượng ở *cấp kiểu*. Một số tài liệu dùng dấu `*`, một số dùng `Type`; ở đây ta dùng `Type` cho dễ đọc.

```text
String                  : Type
Integer                 : Type
List<String>            : Type

List                    : Type -> Type
Optional                : Type -> Type
Map                     : Type -> Type -> Type
Either                  : Type -> Type -> Type
```

`List` cần một kiểu để cho ra kiểu dữ liệu hoàn chỉnh, nên nó được xem như một **type constructor một tham số**.

`Map` cần hai kiểu để thành `Map<K,V>`. Tương tự, một kiểu `Either<E,A>` về mặt mô hình cần hai tham số: lỗi `E` và giá trị `A`.

Cách hình dung:

```mermaid
flowchart LR
    L["Type constructor: List"] --> A["Áp dụng String"]
    A --> LS["Kiểu: List<String>"]
    E["Type constructor: Either"] --> ES["Áp dụng Error"]
    ES --> P["Còn cần A"]
    P --> EA["Áp dụng User"]
    EA --> T["Kiểu: Either<Error,User>"]
```

Ở cấp chương trình Java, ta thường chỉ gặp **kiểu đã được khai báo và dùng với đối số kiểu**. Thuật ngữ “kind” ở đây là **mô hình giải thích**, không có nghĩa Java cung cấp trực tiếp một hệ cú pháp kind giống các ngôn ngữ HKT.

### Higher-kinded là “tham số hóa trên một type constructor”

Một hàm generic thông thường nhận kiểu `A`:

```text
identity<A> : A -> A
```

Một abstraction kiểu HKT cần nhận “`F` là một họ kiểu một tham số”:

```text
Functor<F> với F : Type -> Type
```

Khi đó nó có thể nói đến:

```text
F<A>
F<B>
```

mà chưa cần biết `F` chính là `List`, `Optional` hay `Tree`.

**Đó là bậc trừu tượng cao hơn kiểu dữ liệu cụ thể:** trừu tượng trên **hàm tạo kiểu**, không chỉ trên kiểu phần tử.

## 3. Vì sao `List<A>` có nhưng `F<A>` không viết được trong Java?

Giả sử muốn mô tả ý tưởng tổng quát:

```text
map : (A -> B) -> F<A> -> F<B>
```

với `F` là một type constructor bất kỳ đã hỗ trợ ánh xạ.

Ta có thể thử viết mã giả sau:

```java
// MÃ GIẢ, KHÔNG BIÊN DỊCH TRONG JAVA:

// interface Functor<F> {
//     <A, B> F<B> map(F<A> source, Function<A, B> mapper);
// }
```

**Lỗi khái niệm nằm ở `F<A>` và `F<B>`**. Tham số `F` trong một generic declaration Java đại diện cho **một kiểu**, không phải một type constructor mà ta có thể “áp dụng tiếp” với `<A>` và `<B>`.

Những ví dụ Java hợp lệ bên dưới **không khắc phục giới hạn đó**:

```java
class Box<A> {
    private final A value;

    Box(A value) {
        this.value = value;
    }

    A value() {
        return value;
    }
}
```

```java
static <A> Box<A> wrap(A a) {
    return new Box<>(a);
}
```

`wrap` chỉ tổng quát hóa kiểu `A`, trong khi họ kiểu `Box<_>` đã được cố định ở chữ ký.

### Không nhầm với kiểu generic lồng nhau

```java
List<List<String>>
```

Đây là **danh sách của danh sách chuỗi**, tức một kiểu cụ thể có cấu trúc lồng. Nó không có ý nghĩa “tham số `F` đại diện cho một type constructor tùy ý”.

### Không nhầm với wildcard

```java
List<?> unknownItems;
List<? extends Number> numbers;
```

Wildcard thể hiện **một tham số kiểu phần tử chưa xác định/chịu ràng buộc** trong họ kiểu `List`. Nó không khiến tên `List` trở thành một tham số có thể thay bằng `Optional` hoặc `Tree`.

## 4. Vấn đề thực tế: `map` có cùng cấu trúc nhưng khác họ kiểu

Nhìn vào hai API JDK:

```java
import java.util.List;
import java.util.Optional;
import java.util.function.Function;
import java.util.stream.Collectors;

class Mapping {
    static <A, B> List<B> mapList(
        List<A> input,
        Function<? super A, ? extends B> f
    ) {
        return input.stream()
            .map(f)
            .collect(Collectors.toList());
    }

    static <A, B> Optional<B> mapOptional(
        Optional<A> input,
        Function<? super A, ? extends B> f
    ) {
        return input.map(f);
    }
}
```

Cả hai diễn đạt một ý tưởng:

> Áp dụng `A -> B` cho giá trị trong ngữ cảnh, rồi nhận kết quả trong **cùng họ ngữ cảnh** nhưng với tham số kiểu `B`.

Nhưng kiểu trả khác nhau:

```text
List<A>     -> List<B>
Optional<A> -> Optional<B>
```

Với một API Functor lý tưởng, ta mong diễn đạt hai trường hợp bằng **cùng một hình dạng kiểu**:

```text
F<A> -> F<B>
```

Trong Java, ta vẫn phải **nêu rõ** `List`, `Optional` hoặc một interface/wrapper trung gian khi khai báo phương thức.

### Hai `map` không nhất thiết có cùng hành vi runtime

`List.map` khi thực hiện qua stream và terminal operation có thể duyệt mọi phần tử; `Optional.map` chỉ cần xử lý **tối đa một giá trị**.

Đặc biệt, `Optional.map` xử lý mapper trả `null` bằng `Optional.empty()` theo ngữ nghĩa `Optional` của JDK, còn `List` có thể chứa hoặc tạo ra giá trị `null` tùy cách xây và API được chọn. Trừu tượng Functor không loại bỏ **ngữ nghĩa riêng của ngữ cảnh**.

## 5. Type class là gì, và vì sao không đồng nhất với Java interface?

Một **type class** trong mô hình FP mô tả **tập hành vi và các luật** mà một kiểu/họ kiểu có thể thực hiện. Ví dụ:

- `Eq<A>`: so sánh hai giá trị `A` theo một quan hệ được chọn.
- `Ord<A>`: so sánh thứ tự.
- `Show<A>`: biểu diễn giá trị thành chuỗi.
- `Functor<F>`: ánh xạ `A -> B` trên họ kiểu `F`.
- `Applicative<F>`: đưa giá trị vào ngữ cảnh và áp dụng hàm trong ngữ cảnh.
- `Monad<F>`: nối các phép tính có ngữ cảnh có phụ thuộc dữ liệu.

Trong một ngôn ngữ có type class như Haskell, ký hiệu mẫu:

```haskell
class Functor f where
  fmap :: (a -> b) -> f a -> f b
```

`f` ở đây đại diện cho **type constructor một tham số**. Chữ ký `f a -> f b` là điều ta không thể diễn đạt trực tiếp bằng generic `F` trong Java.

### Java interface gần giống nhưng khác ở điểm nào?

Một kiểu Java thường **tự** khai báo nó triển khai một interface:

```java
interface Labeled {
    String label();
}

final class Product implements Labeled {
    private final String name;

    Product(String name) {
        this.name = name;
    }

    @Override
    public String label() {
        return name;
    }
}
```

Đây là cơ chế **subtyping/interface implementation**. Ngược lại, một type class có thể có **instance tách khỏi khai báo dữ liệu**. Ví dụ cùng `String` có thể được so sánh phân biệt hoặc không phân biệt chữ hoa/thường tùy dictionary được chọn.

Java có thể **mô phỏng cách tách instance** bằng một đối tượng chứa hành vi, nhưng không có cơ chế type class tổng quát cho phép trình biên dịch tự tìm instance như ngữ nghĩa của các ngôn ngữ có type class.

| Câu hỏi | Java interface thường | Type class / dictionary |
| --- | --- | --- |
| Hành vi nằm ở đâu? | Kiểu dữ liệu `implements` interface | Có thể ở đối tượng instance bên ngoài dữ liệu |
| Có tự chọn implementation từ ngữ cảnh kiểu? | Dynamic dispatch trên đối tượng, overload/inference theo quy tắc Java | Ngôn ngữ có type class có cơ chế chọn instance riêng; Java cần truyền/chọn tường minh |
| Nhiều cách so sánh cùng một kiểu? | Khó nếu ép `String` phải tự triển khai các quan hệ | Dùng nhiều dictionary, chọn theo nhu cầu |
| Functor với `F` là constructor? | Không biểu diễn trực tiếp bằng generic interface Java | Diễn đạt tự nhiên khi hệ kiểu hỗ trợ HKT |
| Có luật đại số được chứng minh tự động? | Không | Type class cũng **không tự chứng minh luật** chỉ bằng chữ ký |

**Kết luận phần này:** type class là **mô hình trừu tượng của hành vi**, không phải từ đồng nghĩa với Java `interface`.

## 6. Mô phỏng type class mức đơn giản: dictionary `Eq<A>`

Trước khi giải quyết HKT, hãy xem một type class **không cần higher kind**. Ta định nghĩa dictionary so sánh:

```java
@FunctionalInterface
interface Eq<A> {
    boolean eq(A left, A right);
}
```

Chọn hai cách so sánh `String`:

```java
class StringEquality {
    static final Eq<String> exact =
        (a, b) -> a.equals(b);

    static final Eq<String> ignoreCase =
        (a, b) -> a.equalsIgnoreCase(b);

    static <A> boolean contains(
        java.util.List<A> values,
        A expected,
        Eq<A> eq
    ) {
        for (A value : values) {
            if (eq.eq(value, expected)) {
                return true;
            }
        }
        return false;
    }

    static void demo() {
        java.util.List<String> names =
            java.util.Arrays.asList("An", "Binh");

        System.out.println(
            contains(names, "an", exact)
        ); // false

        System.out.println(
            contains(names, "an", ignoreCase)
        ); // true
    }
}
```

Ở đây `contains` không gọi `equals` cố định; nó nhận **chính sách so sánh** từ bên ngoài. Dữ liệu `String` không phải sửa để cung cấp hai cách so sánh khác nhau.

**Tiền điều kiện ví dụ:** các chuỗi phải khác `null` vì `a.equals(...)` sẽ ném `NullPointerException` nếu `a == null`. Nếu cần hỗ trợ `null`, dictionary phải định nghĩa ngữ nghĩa riêng, ví dụ dùng `Objects.equals` cho so sánh chính xác.

### Tại sao đây là một “instance truyền tường minh”?

```java
contains(names, "an", ignoreCase)
```

`ignoreCase` được truyền rõ ràng như một **tham số giá trị**. Java không tự xem `String` rồi suy ra rằng phải dùng dictionary phân biệt hay không phân biệt chữ hoa/thường.

Tách hành vi bằng dictionary rất gần tinh thần **type class**, dù cú pháp Java dài hơn và không có lựa chọn instance tự động từ compiler.

### Liên hệ với JDK

`Comparator<T>` cũng là một ví dụ quen thuộc về **đối tượng cung cấp chính sách bên ngoài dữ liệu**:

```java
import java.util.Comparator;

Comparator<String> byLength =
    Comparator.comparingInt(String::length);
```

Một danh sách có thể được sắp theo nhiều comparator khác nhau mà `String` không phải thay đổi lớp. Tuy vậy, `Comparator<T>` không phải một type class HKT; nó chỉ biểu diễn một **hành vi trên kiểu `T`**.

## 7. Cách Java đơn giản nhất: đặt `map` trên từng kiểu

Trước khi dựng một mô phỏng HKT, đôi khi chỉ cần để từng lớp cung cấp `map`:

```java
import java.util.function.Function;

final class Box<A> {
    private final A value;

    Box(A value) {
        this.value = value;
    }

    <B> Box<B> map(Function<? super A, ? extends B> f) {
        return new Box<>(f.apply(value));
    }

    A value() {
        return value;
    }
}
```

Sử dụng:

```java
Box<Integer> input = new Box<>(10);
Box<String> text = input.map(n -> "N-" + n);

System.out.println(text.value()); // "N-10"
```

Đây là cách **giữ họ kiểu cụ thể** `Box<_>` rất rõ:

```text
Box<A> -> Box<B>
```

Với `Optional<A>`, JDK cũng đã cung cấp `map`; với `Stream<A>`, cũng có `map` theo ngữ nghĩa stream.

**Điểm giới hạn:** ta chưa có một abstraction tổng quát **nhận họ kiểu tùy ý `F`**. Nếu muốn viết một thuật toán **trừu tượng trên nhiều họ kiểu**, API kiểu riêng không đủ để nêu chung chữ ký `F<A> -> F<B>` trong Java.

### Interface `Mappable<A>` có giải quyết được không?

Ta có thể thử:

```java
import java.util.function.Function;

interface Mappable<A> {
    <B> Mappable<B> map(Function<? super A, ? extends B> f);
}
```

Interface này hợp lệ, nhưng kiểu kết quả chỉ là `Mappable<B>`, **không còn nêu chính xác** `Box<B>`, `ListBox<B>`, `Tree<B>` hay `Optional<B>`. Triển khai có thể dùng **covariant return type** ở từng lớp để trả kiểu cụ thể, nhưng chương trình generic chỉ nhìn thấy `Mappable<B>`.

Một ràng buộc kiểu tự tham chiếu (*F-bounded polymorphism*) có thể diễn đạt vài quan hệ kiểu hữu ích nhưng **không cho phép áp dụng một tham số kiểu `Self` thành `Self<B>`** khi `B` thay đổi. Vì thế nó **không thay thế HKT một cách tổng quát**.

## 8. Mô phỏng higher kind: `Kind<F,A>` và witness type

Một kỹ thuật phổ biến là biểu diễn “kiểu `F<A>`” bằng một **lớp trung gian có hai tham số kiểu**:

```java
interface Kind<F, A> {
}
```

Ở đây:

- `F` là **nhãn/chứng nhân của họ kiểu** (*type witness/brand*).
- `A` là kiểu phần tử.
- `Kind<F,A>` là **một kiểu Java thông thường**, không phải một HKT nguyên bản.

Ta muốn:

```text
Kind<ListWitness, String>  ≈  List<String>
Kind<ListWitness, Integer> ≈  List<Integer>
```

Lưu ý dấu `≈` có nghĩa **mô phỏng quan hệ ở cấp mô hình**, không phải hai kiểu Java là một. `Kind<ListWitness,String>` sẽ cần một **wrapper** hoặc cách biểu diễn nội bộ cụ thể.

Mô hình:

```mermaid
flowchart LR
    W["ListWitness: nhãn họ List"] --> K["Kind<ListWitness,A>"]
    A["A: kiểu phần tử"] --> K
    K --> R["Wrapper ListKind<A>"]
    R --> L["Dữ liệu thực List<A>"]
    D["Functor<ListWitness>"] --> M["map: Kind<ListWitness,A> → Kind<ListWitness,B>"]
    K --> M
```

Ta sẽ dùng chính kỹ thuật này để định nghĩa một dictionary Functor tổng quát. **Nhưng đừng nhầm `F` trong `Kind<F,A>` với một type constructor thật**: Java chỉ nhìn thấy `F` là tham số kiểu bình thường.

## 9. Khai báo `Functor<F>` theo kiểu mô phỏng

Sau khi có `Kind<F,A>`, ta có thể viết **interface Java hợp lệ** cho phép ánh xạ:

```java
import java.util.function.Function;

interface Functor<F> {
    <A, B> Kind<F, B> map(
        Kind<F, A> source,
        Function<? super A, ? extends B> transform
    );
}
```

Sự khác biệt với mã giả không hợp lệ ở phần 3:

```text
Không hợp lệ:  F<A> -> F<B>
Mô phỏng:     Kind<F,A> -> Kind<F,B>
```

`Kind` là một interface **có thật**, nên Java chấp nhận kiểu `Kind<F,A>`. `F` giữ vai trò **witness** để phân biệt nhiều họ ở cấp compile time:

```text
Kind<ListWitness, Integer>
Kind<OptionWitness, Integer>
```

Hai kiểu này không mặc nhiên tương thích dù cùng tham số `Integer`.

### Typeclass dictionary là một đối tượng

`Functor<F>` có thể có nhiều implementation:

```text
ListFunctor   implements Functor<ListWitness>
OptionFunctor implements Functor<OptionWitness>
TreeFunctor   implements Functor<TreeWitness>
```

Mỗi instance/dictionary định nghĩa **ngữ nghĩa ánh xạ của ngữ cảnh riêng**. Khi gọi, ta truyền/chọn đúng dictionary, thay vì đòi `Kind` tự biết phải hoạt động như `List` hay `Optional`.

**Điều ta đạt được:** API generic cho Functor.

**Điều chưa đạt được:** compiler vẫn không biết **`F` thật sự là một constructor** hay cách trích dữ liệu từ wrapper của nó mà không dựa trên quy ước/cast.

## 10. Ví dụ Java 8 tự chứa: Functor cho danh sách

Đoạn mã dưới đây hoàn chỉnh về mặt cấu trúc và dùng API JDK 8. Ta định nghĩa **witness**, **wrapper**, **dictionary** và một lần gọi `map`.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;

// "Kind<F,A>" giả lập việc áp dụng họ kiểu F vào tham số A.
interface Kind<F, A> {}

// Witness đóng vai trò nhãn họ kiểu; không chứa dữ liệu.
final class ListWitness {
    private ListWitness() {}
}

// Wrapper giữ danh sách thực.
final class ListKind<A> implements Kind<ListWitness, A> {
    private final List<A> values;

    ListKind(List<A> values) {
        this.values = Collections.unmodifiableList(
            new ArrayList<>(values)
        );
    }

    List<A> values() {
        return values;
    }
}

// Typeclass dictionary tổng quát.
interface Functor<F> {
    <A, B> Kind<F, B> map(
        Kind<F, A> source,
        Function<? super A, ? extends B> f
    );
}

// Instance của Functor cho họ ListWitness.
final class ListFunctor implements Functor<ListWitness> {
    @SuppressWarnings("unchecked")
    private static <A> ListKind<A> narrow(
        Kind<ListWitness, A> source
    ) {
        if (!(source instanceof ListKind<?>)) {
            throw new IllegalArgumentException(
                "Expected a ListKind wrapper"
            );
        }
        return (ListKind<A>) source;
    }

    @Override
    public <A, B> Kind<ListWitness, B> map(
        Kind<ListWitness, A> source,
        Function<? super A, ? extends B> f
    ) {
        ListKind<A> list = narrow(source);

        List<B> mapped = list.values().stream()
            .map(f)
            .collect(Collectors.toList());

        return new ListKind<>(mapped);
    }
}

class Demo {
    public static void main(String[] args) {
        ListKind<Integer> numbers =
            new ListKind<>(Arrays.asList(2, 4));

        Functor<ListWitness> functor = new ListFunctor();

        Kind<ListWitness, String> result =
            functor.map(numbers, n -> "n=" + n);

        // Trích dữ liệu từ wrapper cụ thể:
        if (result instanceof ListKind<?>) {
            System.out.println(
                ((ListKind<?>) result).values()
            );
        }
        // [n=2, n=4]
    }
}
```

### Phân tích từng lớp

**`ListWitness`:** không chứa phần tử. Nó chỉ phân biệt họ `List` với họ `Option` trong kiểu `Kind`.

**`ListKind<A>`:** giữ dữ liệu thực dưới dạng `List<A>`. Constructor sao chép và tạo view không cho phép sửa thông qua `values()`; điều này phù hợp nguyên tắc **bất biến theo giao diện** trong ví dụ. Nếu phần tử `A` là object mutable, wrapper không tự làm chúng bất biến sâu.

**`Functor<F>`:** có hàm generic với `F` cố định, còn `A` và `B` thay đổi theo phép map.

**`ListFunctor`:** thực hiện map bằng cách trích wrapper danh sách, dùng Stream API rồi tạo wrapper mới.

**`narrow`:** là điểm **ép kiểu** mà compiler không thể xác nhận hoàn toàn; kiểm tra `instanceof ListKind<?>` chỉ xác minh được lớp wrapper runtime, **không xác minh tham số kiểu `A`** do type erasure.

### Điều gì xảy ra khi chuyển `A` sang `B`?

```text
Kind<ListWitness,Integer>
        |
        | map(n -> "n=" + n)
        v
Kind<ListWitness,String>
```

**Witness giữ nguyên** (`ListWitness`); chỉ kiểu phần tử thay đổi (`Integer` thành `String`). Đó là điều ta mong từ Functor.

### Vì sao ví dụ không truyền thẳng `List<A>`?

Vì `List<A>` **không** triển khai `Kind<ListWitness,A>` trong JDK. Java không có cách thêm interface cho lớp `List` có sẵn mà không dùng adapter/wrapper hoặc cách mô phỏng khác.

**Đánh đổi:** wrapper và bước trích dữ liệu tạo thêm ceremony, cấp phát và vị trí cast so với API `List.stream().map(...)` thông thường. Trừu tượng này chỉ xứng đáng khi thực sự cần **viết thuật toán tổng quát cho nhiều họ ngữ cảnh**.

## 11. Điểm không an toàn: type erasure và những “chứng nhân giả”

Mô phỏng `Kind<F,A>` là một **quy ước**. Hệ kiểu Java không tự kiểm tra rằng chỉ có **một cấu trúc hợp lệ** tương ứng với mỗi witness.

Ví dụ:

```java
// Cùng witness ListWitness nhưng không mang dữ liệu List.
final class FakeListKind<A>
    implements Kind<ListWitness, A> {
}
```

Đây vẫn là một implementation hợp lệ về cú pháp của `Kind<ListWitness,A>`. Nếu truyền `new FakeListKind<Integer>()` vào `ListFunctor.map`, phép kiểm tra runtime trong `narrow` sẽ phát hiện không phải `ListKind` và báo lỗi.

Nếu ta **không kiểm tra**, một cast không phù hợp có thể dẫn tới `ClassCastException`.

### Vì sao `instanceof` chưa đủ?

Do **type erasure**, runtime thường không phân biệt `ListKind<String>` với `ListKind<Integer>` bằng phép `instanceof`:

```java
// Hợp lệ:
if (source instanceof ListKind<?>) {
    // Biết đây là một ListKind, chưa biết kiểu A thực sự.
}
```

Java không cho phép dùng trực tiếp:

```java
// KHÔNG BIÊN DỊCH do kiểu tham số generic không reifiable:
// if (source instanceof ListKind<String>) { ... }
```

Vì vậy:

```java
(ListKind<A>) source
```

là **unchecked cast** trong trường hợp tổng quát. Annotation `@SuppressWarnings("unchecked")` không biến cast thành được chứng minh an toàn; nó chỉ yêu cầu compiler không phát cảnh báo tại vị trí đã chọn.

### Cách giảm rủi ro

- Đặt các wrapper/constructor trong vùng code được kiểm soát, không cho những lớp tùy ý tự khai báo cùng witness.
- Giới hạn và **ghi rõ** nơi `narrow`/cast; không để cast rải rác trong nghiệp vụ.
- Nếu dùng Java với **sealed interface** (Java 17+), có thể giới hạn tập implementation của một số kiểu trung gian, tùy thiết kế; điều này giúp kiểm soát **đúng loại wrapper**, không tự reify `A`.
- Viết test cho từng instance và các luật Functor.
- Tránh ép kiểu bằng raw type hoặc `Object` để bỏ qua lỗi generic mà không có kiểm chứng.

**Mấu chốt:** một HKT nguyên bản có thể thể hiện **quan hệ kiểu** mà Java chỉ mô phỏng được thông qua wrapper + witness + kỷ luật triển khai. Giới hạn này là lý do các thư viện FP Java thường có cơ chế adapter/kiểu trung gian.

## 12. `F` giữ nguyên không có nghĩa bất kỳ wrapper nào cũng hợp lệ

Một hiểu lầm là “cứ khai báo `Kind<F,A>` thì tôi đã tạo ra HKT an toàn”. Thực tế:

```text
Functor<ListWitness>
```

chỉ cho biết instance nhận những giá trị được **đánh dấu** `Kind<ListWitness,A>`. Nó không tự bảo đảm:

1. Có đúng một kiểu wrapper hợp lệ cho `ListWitness`.
2. Mọi giá trị `Kind<ListWitness,A>` chứa đúng kiểu phần tử `A` ở runtime.
3. `map` không ném ngoại lệ hoặc tạo tác dụng phụ.
4. `map` bảo toàn các luật Functor.
5. Việc map giữ ngữ nghĩa lazy/eager của một họ kiểu theo cách mong muốn.

Ta cần phân biệt **khả năng biểu diễn kiểu**, **bất biến của representation**, **luật đại số** và **hiệu năng runtime**. Chúng là những khía cạnh khác nhau.

### Khi nào “witness” thực sự có giá trị?

Giả sử có thêm `OptionWitness`. Lúc đó một method nhận:

```java
Functor<ListWitness>
```

không thể bị thay trực tiếp bằng:

```java
Functor<OptionWitness>
```

mà không có chuyển đổi kiểu rõ ràng, vì generic Java coi hai tham số type witness khác nhau. Đây là **lợi ích compile-time thực tế** của kỹ thuật.

Nhưng lợi ích đó không loại trừ lỗi nếu code dùng raw type, unchecked cast hoặc tự tạo implementation không đúng quy ước.

## 13. Type class có luật: chữ ký không đủ tạo Functor đúng

Với `Functor<F>`, hai luật đại số quen thuộc là:

**Identity:**

\[
map(id,fa)\ \simeq\ fa
\]

**Composition:**

\[
map(g\circ f,fa)\ \simeq\ map(g,map(f,fa))
\]

Ở đây `fa` có kiểu `F<A>`, hoặc `Kind<F,A>` trong mô phỏng Java; dấu `≃` chỉ **tương đương theo hành vi phù hợp**, không mặc định là cùng tham chiếu `==`.

### Vì sao hai luật quan trọng?

Một implementation sau **có chữ ký hợp lệ** nhưng không phải Functor đúng luật:

```java
// MÃ GIẢ cho implementation sai:
map(list, f) = reverse(mapEach(list, f))
```

Với `f = id`, kết quả bị đảo thứ tự, nên thông thường:

```text
map(id, [1,2,3]) = [3,2,1] ≠ [1,2,3]
```

Nó vi phạm luật Identity cho danh sách có thứ tự.

Một implementation khác chỉ lấy phần tử đầu tiên hoặc âm thầm bỏ lỗi cũng có thể phá luật hoặc ngữ nghĩa mong đợi.

**Java compiler kiểm tra chữ ký generic, không chứng minh Identity/Composition.** Một ngôn ngữ có type class cũng không mặc định chứng minh luật chỉ vì interface/type class được khai báo đúng.

### Kiểm thử luật trên List

Với hàm thuần và một bộ danh sách mẫu:

```java
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;

class FunctorLawExample {
    static <A, B> List<B> map(
        List<A> values,
        Function<? super A, ? extends B> f
    ) {
        return values.stream()
            .map(f)
            .collect(Collectors.toList());
    }

    static void demo() {
        List<Integer> xs = Arrays.asList(1, 2, 3);

        List<Integer> identity =
            map(xs, Function.identity());

        if (!identity.equals(xs)) {
            throw new AssertionError("Identity law");
        }

        Function<Integer, Integer> f = n -> n + 1;
        Function<Integer, String> g = n -> "v" + n;

        List<String> left =
            map(xs, f.andThen(g));

        List<String> right =
            map(map(xs, f), g);

        if (!left.equals(right)) {
            throw new AssertionError("Composition law");
        }
    }
}
```

Đây là kiểm thử **một tập giá trị mẫu**, không phải chứng minh tổng quát. Khi làm property-based testing cần xét cả danh sách rỗng, một phần tử, dữ liệu biên và các hàm thuần phù hợp.

**Lưu ý quan sát:** Nếu callback ghi log, sửa trạng thái, đọc thời gian hoặc ném ngoại lệ, các biểu thức biến đổi theo luật Functor có thể không tương đương trên mọi hiệu ứng quan sát. Luật được hiểu trong mô hình phù hợp với loại hiệu ứng và quan hệ tương đương đã chọn.

## 14. Applicative và Monad làm vấn đề HKT rõ hơn

Với `Functor`, ta muốn:

```text
map : (A -> B) -> F<A> -> F<B>
```

Với **Applicative**, ta còn muốn:

```text
pure : A -> F<A>
ap   : F<(A -> B)> -> F<A> -> F<B>
```

Với **Monad**:

```text
flatMap : F<A> -> (A -> F<B>) -> F<B>
```

Điểm chung: ở nhiều vị trí kiểu, ta phải **giữ cùng một họ `F`** trong khi `A`, `B` thay đổi.

### Java có thể mô phỏng Monad bằng `Kind`

```java
import java.util.function.Function;

interface Monad<F> extends Functor<F> {
    <A> Kind<F, A> pure(A value);

    <A, B> Kind<F, B> flatMap(
        Kind<F, A> source,
        Function<? super A, ? extends Kind<F, B>> next
    );
}
```

Đây là **interface Java hợp lệ**, giả sử `Functor` và `Kind` đã được định nghĩa như phần trước. Nhưng để triển khai Monad cho `List`, `Optional`, `Either`, v.v. ta vẫn cần **wrapper/instance** và có thể cần chuyển kiểu có kiểm soát.

Luật Monad tiếp tục phải được thỏa về ngữ nghĩa:

```text
flatMap(pure(a), f) ≃ f(a)                   // Left identity
flatMap(m, pure)   ≃ m                      // Right identity
flatMap(flatMap(m,f),g)
    ≃ flatMap(m, x -> flatMap(f(x),g))       // Associativity
```

Kiểu đúng không buộc implementation thỏa ba luật. Kiểm thử và lập luận về hiệu ứng là trách nhiệm bổ sung.

### Nối bước phụ thuộc dữ liệu

```java
Optional<Integer> parsed =
    parsePositiveInteger(raw);

Optional<User> user =
    parsed.flatMap(this::findUser);
```

Trong ví dụ dạng phác thảo trên, `parsePositiveInteger` và `findUser` là hai phương thức nghiệp vụ giả định, không có định nghĩa trong snippet. Nó cho thấy JDK đã có **`Optional.flatMap` cụ thể** để nối hai bước mà không cần tạo hệ HKT.

**Bài học:** nhiều tác vụ thực tế đã đủ rõ bằng `Optional`, `Stream`, `CompletableFuture` hoặc các API cụ thể; không cần ép mọi use case phải đi qua một `Monad<F>` chung.

## 15. Kiểu hai tham số: `Either<E,A>` và “cố định một tham số”

Một thách thức khác xuất hiện với các type constructor **hai tham số**:

```text
Either<E,A> : Type -> Type -> Type
```

Nếu muốn dùng `Either` làm Functor theo **giá trị thành công `A`**, ta thường giữ cố định kiểu lỗi `E`:

```text
Either<Error, A> -> Either<Error, B>
```

Về mặt type constructor:

```text
F<A> = Either<Error,A>
```

Trong hệ hỗ trợ HKT/partial type application, ta có thể nói đến một type constructor một tham số còn lại sau khi cố định `Error`.

### Mô phỏng witness có tham số

Một hướng xây trong Java là:

```java
// Mô hình kiểu, không phải toàn bộ implementation Either:
final class EitherWitness<E> {
    private EitherWitness() {}
}

final class EitherKind<E, A>
    implements Kind<EitherWitness<E>, A> {
    // Dữ liệu success/error thực tế được lưu ở đây.
}
```

Khi đó:

```text
Kind<EitherWitness<String>, Integer>
Kind<EitherWitness<String>, User>
```

có cùng witness `EitherWitness<String>` trong khi `A` thay đổi.

**Nhưng đây vẫn là workaround**: Java không tự diễn đạt `Either<String,_>` thành một type constructor native. Mọi chuyển đổi giữa `Either<E,A>` thực tế và wrapper `Kind<EitherWitness<E>,A>` đều cần được thiết kế rõ. Khi `E` ở runtime cũng bị type erasure, việc xác nhận đầy đủ các tham số generic càng đòi kỷ luật.

### Khi nào nên dùng?

Nếu một hệ thống dùng rất nhiều ngữ cảnh có cùng bộ phép biến đổi trừu tượng, encoding này có thể hợp lý. Nhưng nếu chỉ cần xử lý lỗi nghiệp vụ theo `Result<Order, DomainError>`, một **kiểu union có nhãn**, class/record riêng hoặc API `map`/`flatMap` cụ thể có thể dễ đọc, an toàn và ít cast hơn.

## 16. Wildcard, variance và type erasure không phải HKT

Những đặc tính sau quan trọng với generic Java nhưng **không giải quyết trực tiếp** thiếu higher-kinded type.

### 16.1. Generic invariance

Trong Java, dù `Dog` là một loại `Animal`, thì:

```text
List<Dog> không phải subtype của List<Animal>
```

Lý do liên quan đến khả năng bảo vệ an toàn kiểu nếu có thể thêm phần tử khác loại vào list. Khi chỉ cần đọc, có thể dùng:

```java
List<? extends Animal> animals;
```

Khi cần nơi ghi các `Dog`, có thể cần:

```java
List<? super Dog> destination;
```

Quy tắc nhớ **PECS** (*Producer Extends, Consumer Super*) hữu ích cho phương thức generic.

Nhưng `? extends Animal` vẫn chỉ nằm **trong tham số kiểu của List**, không biến `List` thành tham số HKT.

### 16.2. Generics bị xóa ở runtime

Các kiểu:

```java
List<String>
List<Integer>
```

thường chỉ còn thông tin lớp `List`/implementation tại runtime do erasure. `instanceof List<String>` không hợp lệ theo cách dùng thông thường; ta chỉ có thể kiểm tra lớp raw hoặc `List<?>` theo quy tắc Java.

Với `Kind<F,A>`, type erasure khiến việc “trích” wrapper cụ thể thường cần kiểm tra lớp ngoài và cast tham số generic mà runtime không thể xác minh hoàn toàn.

### 16.3. Boxing và generic

Java generic truyền thống dùng tham số là **reference type**, nên các API chung thường dùng `Integer` thay vì `int`:

```java
List<Integer> numbers;
```

Các interface như `IntUnaryOperator`, `IntPredicate`, `IntStream` được JDK cung cấp để làm việc chuyên biệt với primitive, tránh một số chi phí boxing. Đây là một áp lực **hiệu năng**, nhưng bản thân primitive-specialization hay boxing/unboxing không phải higher-kinded type.

### 16.4. Reflection không tự tạo HKT

Dùng reflection, `Class<T>`, type token hoặc một thư viện ghi metadata kiểu có thể giúp **giữ/đọc thêm thông tin kiểu** trong một số tình huống runtime. Chúng không tạo khả năng dùng một tham số kiểu `F` như một type constructor native `F<A>` trong chữ ký Java.

**Ghi nhớ:** Wildcard, generic method, bounded type parameter, erasure và reflection là **những cơ chế khác**, không nên gọi tất cả là HKT.

## 17. Vì sao không chỉ dùng một `Mapable<F,A>` với method `map`?

Một ý tưởng là gắn khả năng map vào chính kiểu dữ liệu:

```java
interface Mappable<A> {
    <B> Mappable<B> map(
        java.util.function.Function<? super A, ? extends B> f
    );
}
```

Như đã thấy, cách này làm mất **kiểu họ cụ thể** trong giao diện chung.

Ta có thể thêm một tham số `Self`:

```java
interface SelfTyped<A, Self> {
    Self copyLike(A newValue);
}
```

Nhưng ở đây `Self` biểu diễn **một kiểu cố định**, không phải “kiểu còn thiếu một tham số” có thể áp dụng thành `Self<B>`.

Thử viết:

```java
// KHÔNG BIÊN DỊCH TRONG JAVA:
// interface Mappable<A, Self> {
//     <B> Self<B> map(Function<A,B> f);
// }
```

Vấn đề vẫn là **không thể áp dụng tham số kiểu `Self` như một generic class**.

Vì vậy:

- **Interface gắn vào dữ liệu** thường đơn giản và phù hợp khi cần một API cụ thể.
- **Dictionary** cho phép hành vi đứng ngoài dữ liệu và có nhiều implementation.
- **`Kind<F,A>` với witness** phục vụ trừu tượng hóa nhiều họ kiểu, đổi lại có wrapper/cast và boilerplate.

Một API thực tế có thể sử dụng **kết hợp các cách**: class domain có method riêng dễ dùng, dictionary cho chính sách như equality/order, và Kind encoding chỉ trong tầng framework FP.

## 18. Khi `Kind` trở thành gánh nặng về suy luận và hiệu năng

Mô phỏng HKT có lợi thế về **tái sử dụng thuật toán tổng quát**, nhưng cũng có chi phí:

| Vấn đề | Lợi ích có thể đạt | Chi phí cần cân nhắc |
| --- | --- | --- |
| Tổng quát hóa `Functor<F>` | Viết thuật toán không cố định `List`/`Option` | Nhiều witness/wrapper/type parameter |
| Giữ họ kiểu trong chữ ký | `Kind<F,A> -> Kind<F,B>` | Mất kiểu cụ thể tại biên, cần narrow/adapter |
| Chọn instance hành vi | Dictionary có thể thay thế | Java không có tự động implicit search kiểu type class |
| Type safety | Phân biệt witness ở compile time | Một số cast unchecked, raw type/implementation giả có thể phá giả định |
| Laws | Có thể dùng chung bộ law tests | Compiler không chứng minh Identity/Composition/Monad laws |
| Dữ liệu bất biến | Có thể chủ động tạo wrapper immutable | Sao chép/cấp phát; phần tử lồng vẫn có thể mutable |
| Khả năng đọc mã | Thuật toán trừu tượng rõ khi đội hiểu mô hình | API dài và khó debug với người chưa quen |
| Hiệu năng | Cấu trúc hóa cho tối ưu chung | Wrapper, boxing, virtual call, lambda allocation có thể thêm chi phí |

**Không có kết luận “HKT mô phỏng luôn chậm” hoặc “luôn nhanh”**. JIT có thể tối ưu một số wrapper, nhưng tối ưu thực tế phụ thuộc workload, escape analysis, đường đi nóng và phương pháp đo. Hãy benchmark khi hiệu năng quan trọng, thay vì suy từ số lượng interface.

### Không nhầm eager, lazy và HKT

Một `List` ánh xạ thông qua `collect` có thể **tạo danh sách mới ngay**. `Stream.map` chỉ dựng thao tác trung gian, phép tính thường diễn ra khi terminal operation chạy. `Optional.map` xử lý giá trị hiện có theo cách của `Optional`.

Tất cả có thể được diễn giải dưới góc nhìn hàm, nhưng **HKT không quy định chiến lược đánh giá**. Lựa chọn eager/lazy, memoization hay khả năng chạy lại phụ thuộc cấu trúc và runtime.

## 19. Tác dụng phụ và luật type class: điểm thường bị bỏ qua

Một chữ ký đẹp:

```java
Functor<ListWitness> functor = new ListFunctor();
```

không biến mọi callback thành hàm thuần.

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

AtomicInteger counter = new AtomicInteger();

Function<Integer, Integer> f =
    x -> x + counter.incrementAndGet();
```

Mỗi lần gọi `f` có thể cho kết quả khác nhau dù đối số như nhau, vì `counter` thay đổi. Nếu dùng callback này trong một phép map, các phép viết lại theo luật Functor có thể **khác về log, số lần đánh giá hoặc kết quả**.

Cũng không nên tự ý suy rằng có thể:

- Đảo thứ tự duyệt phần tử.
- Chạy mapper song song mà không xét trạng thái chia sẻ.
- Bỏ qua một lần map có tác dụng phụ.
- Thay `Stream` bằng `List` mà không xét thời điểm hiệu ứng.
- Dùng `Optional` như “container” của một tác vụ có hiệu ứng bị trì hoãn.

### Mô hình tốt hơn cho nghiệp vụ

Tách:

```text
I/O lấy dữ liệu bên ngoài
      ↓
Dữ liệu snapshot đã xác thực
      ↓
Hàm thuần / quy tắc nghiệp vụ
      ↓
Result hoặc dữ liệu bất biến
      ↓
I/O ghi kết quả
```

Ở phần lõi thuần, phép ánh xạ và hợp thành dễ suy luận hơn. Ở ranh giới I/O, cần xem xét timeout, lỗi, idempotency, điều phối và sự nhất quán dữ liệu. Một type class trừu tượng **không tự cung cấp giao dịch hay tính toàn phần**.

## 20. Chọn mức trừu tượng phù hợp với dự án Java

Hãy xét ba tình huống.

### Tình huống A: chỉ cần biến đổi dữ liệu bằng JDK

```java
List<String> labels = users.stream()
    .map(User::name)
    .collect(java.util.stream.Collectors.toList());
```

`users` và `User` là những giá trị/kiểu nghiệp vụ giả định. Nếu mục tiêu chỉ là ánh xạ danh sách, **JDK đã đủ**. Không cần bọc `List` thành `Kind<ListWitness,A>`.

### Tình huống B: cùng một kiểu nhưng nhiều chính sách

Ví dụ sắp xếp tên khách hàng theo độ dài hoặc theo thứ tự chữ cái:

```java
java.util.Comparator<String> byLength =
    java.util.Comparator.comparingInt(String::length);

java.util.Comparator<String> alphabetical =
    java.util.Comparator.naturalOrder();
```

Cách **dictionary/policy object** của Java (`Comparator`, custom `Eq`, `Formatter`) thường đủ để thay đổi hành vi mà không phải triển khai HKT.

### Tình huống C: xây thư viện abstraction thật sự đa ngữ cảnh

Nếu cần một hệ thống tổng quát cho **Functor/Applicative/Monad/Traverse** trên nhiều cấu trúc có cùng luật, và nhóm phát triển chấp nhận chi phí học thuật/kỹ thuật, encoding `Kind<F,A>` với witness và instance dictionary có thể hữu ích.

Nhưng khi ấy cần:

- Quy tắc thiết kế witness và wrapper nhất quán.
- Cách chuyển đổi vào/ra các kiểu JDK rõ ràng.
- Khu vực cast được cô lập.
- Kiểm thử luật và trường hợp lỗi.
- Chính sách không dùng raw type và tránh representation giả.
- Tài liệu về ngữ nghĩa đánh giá, hiệu ứng và giới hạn.
- Đánh giá chi phí runtime trên đường đi nóng.

**Quyết định thiết kế không nên dựa vào độ “cao cấp” của thuật ngữ**, mà dựa vào **khả năng diễn đạt yêu cầu, độ an toàn kiểu, khả năng kiểm thử, chi phí bảo trì và lợi ích tái sử dụng**.

## 21. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Java có `List<T>`, tức đã hỗ trợ HKT đầy đủ.” | Generic `T` là tham số kiểu phần tử; Java không cho tham số `F` được áp dụng trực tiếp như `F<T>`. |
| “`List<?>` là biểu diễn của `F<A>`.” | Wildcard nói về phần tử chưa biết trong họ `List`, không trừu tượng hóa họ kiểu. |
| “`List<List<T>>` là higher-kinded type.” | Đó là generic lồng nhau, không phải tham số hóa trên constructor. |
| “Chỉ cần `interface Functor<F>` rồi viết `F<A>` là biên dịch.” | Không; `F` trong Java là kiểu, không phải type constructor có thể áp dụng. |
| “`Kind<F,A>` là HKT native.” | Không; đó là một **encoding** bằng kiểu Java thường. |
| “Witness chắc chắn bảo đảm wrapper đúng.” | Không; có thể tồn tại implementation giả hoặc raw/unchecked cast phá bất biến. |
| “Có `@SuppressWarnings` là cast an toàn.” | Không; annotation chỉ tắt cảnh báo, không xác minh tham số generic runtime. |
| “Type class đơn giản là interface mà dữ liệu implements.” | Type class có thể dùng instance **bên ngoài dữ liệu** và các luật; Java dictionary chỉ mô phỏng một phần. |
| “Java tự tìm Eq/Ord instance theo kiểu như Haskell.” | Không có cơ chế type class implicit resolution tổng quát như vậy trong Java chuẩn. |
| “Kiểu `Functor` đúng thì tự thỏa luật.” | Không; Identity/Composition cần được lập luận và kiểm thử. |
| “Higher-kinded type tự làm dữ liệu bất biến.” | Không; bất biến phụ thuộc representation và cách chia sẻ đối tượng. |
| “Type class tự xóa hiệu ứng của callback.” | Không; callback vẫn có thể mutate, log hoặc ném ngoại lệ. |
| “HKT luôn làm code nhanh và ngắn.” | Không; wrapper/dictionary/cast tăng chi phí và độ phức tạp trong nhiều bài toán. |
| “Có HKT mới viết được FP trong Java.” | Không; hàm thuần, stream, Optional, Function, Comparator và thiết kế bất biến hoạt động không cần HKT. |
| “Partial type application `Either<E,_>` là cú pháp Java.” | Không; đó là ký hiệu mô hình, có thể mô phỏng bằng witness tham số hóa. |

## 22. Bài tập tự kiểm tra và lời giải

### Bài 1. Đọc kind

Cho:

```text
String
List
Optional
Map
Map<String,?>
```

Hãy chỉ ra đâu là kiểu hoàn chỉnh, đâu là type constructor trong mô hình.

**Đáp án:** `String` là kiểu hoàn chỉnh; `List` và `Optional` là type constructor một tham số; `Map` là type constructor hai tham số. `Map<String,?>` là một kiểu Java có wildcard ở vị trí tham số còn lại; nó **không phải cú pháp native** cho constructor một tham số `Map<String,_>` trong Java.

### Bài 2. Vì sao mã này không hợp lệ?

```java
// MÃ GIẢ KHÔNG BIÊN DỊCH:
interface Functor<F> {
    <A, B> F<B> map(F<A> input, Function<A, B> f);
}
```

**Đáp án:** `F` là generic type parameter của Java, không phải constructor có thể áp dụng thành `F<A>`/`F<B>`.

### Bài 3. Wildcard có giải quyết được không?

Một người đề nghị:

```java
List<?> any;
```

rồi cho rằng đây là `F<A>` với `F` tùy ý.

**Đáp án:** Không. `List<?>` vẫn giữ **họ kiểu `List` cố định** và chỉ chưa biết kiểu phần tử. Nó không thể đại diện cho `Optional<A>` hoặc `Tree<A>`.

### Bài 4. `Mappable<A>` giữ được kiểu cụ thể không?

Cho:

```java
interface Mappable<A> {
    <B> Mappable<B> map(
        java.util.function.Function<A, B> f
    );
}
```

Nếu gọi `map` qua biến kiểu `Mappable<Integer>`, compiler có biết kết quả chắc chắn là `Box<String>` không?

**Đáp án:** Không. Kiểu tĩnh được khai báo là `Mappable<String>`. Một lớp con có thể override để trả kiểu cụ thể, nhưng interface chung không biểu diễn được `F<String>` với `F` thay theo lớp ban đầu.

### Bài 5. Chọn dictionary Eq

Với danh sách `["An", "Binh"]`, người dùng tìm `"an"` nhưng yêu cầu so sánh không phân biệt hoa/thường. Dùng dictionary nào?

**Đáp án:** `Eq<String>` dùng `equalsIgnoreCase`, truyền vào `contains`. Không cần sửa lớp `String` hoặc làm tên gọi “an” thành “An” ngay trong dữ liệu gốc.

### Bài 6. Witness làm nhiệm vụ gì?

Trong:

```java
Kind<ListWitness, Integer> source;
```

`ListWitness` là dữ liệu danh sách hay vai trò gì?

**Đáp án:** Nó là **nhãn họ kiểu** ở cấp generic, giúp phân biệt một `Kind` mang ngữ nghĩa List với họ khác. Dữ liệu danh sách thật phải nằm ở wrapper/representation như `ListKind<Integer>`.

### Bài 7. Cast có được kiểm chứng toàn diện không?

Một hàm nhận `Kind<ListWitness,A>` rồi kiểm tra `source instanceof ListKind<?>` trước khi cast thành `ListKind<A>`. Có thể kết luận runtime đã xác minh phần tử đúng kiểu `A` không?

**Đáp án:** Không. `instanceof` kiểm tra được lớp wrapper ngoài, còn `A` đã bị type erasure. Cast có thể là **unchecked**; an toàn dựa vào bất biến representation, constructor và kỷ luật sử dụng.

### Bài 8. Kiểm tra luật Functor

Nếu một `map` luôn đảo thứ tự danh sách kết quả, nó vi phạm luật nào với `[1,2,3]` khi mapper là hàm đồng nhất?

**Đáp án:** Vi phạm **Identity** vì `map(id,[1,2,3])` cho `[3,2,1]`, không tương đương `[1,2,3]` theo ngữ nghĩa danh sách có thứ tự.

### Bài 9. Kết hợp ngữ cảnh lỗi

Trong `Either<Error,A>`, muốn `map` biến đổi `A` mà giữ nguyên kiểu lỗi `Error`. Mô hình HKT cần kiểu constructor nào?

**Đáp án:** `F<A> = Either<Error,A>`: cố định tham số `Error`, còn `A` được thay đổi. Trong Java có thể mô phỏng bằng `Kind<EitherWitness<Error>,A>` và wrapper thích hợp.

### Bài 10. Có cần HKT cho nghiệp vụ này không?

Một ứng dụng chỉ cần đọc `Optional<User>`, ánh xạ sang `Optional<String>` chứa tên người dùng và hiển thị kết quả.

**Đáp án:** Không. `optionalUser.map(User::name)` đã đủ. Không có lợi ích rõ ràng khi tạo `Kind<OptionWitness,A>` chỉ cho phép biến đổi duy nhất đó.

### Bài 11. Có cần type class để thay cách sắp xếp không?

Một danh sách chuỗi cần lúc thì sắp theo độ dài, lúc thì sắp theo thứ tự chữ cái.

**Đáp án:** Không cần HKT. `Comparator<String>` là dictionary chính sách có sẵn trong JDK; chọn comparator khác nhau cho thao tác sắp xếp.

### Bài 12. Vì sao type class không chứng minh hàm thuần?

Một callback trong `Functor.map` ghi log và tăng bộ đếm ngoài trước khi trả giá trị. Có thể áp dụng mọi phép biến đổi dựa trên luật Functor mà không xét hiệu ứng không?

**Đáp án:** Không. Về giá trị, một số biểu thức có thể giống nhau; nhưng số lần gọi và thứ tự hiệu ứng có thể khác. Cần xét **ngữ nghĩa quan sát**, ưu tiên callback thuần trong vùng cần suy luận bằng luật.

## 23. Checklist khi áp dụng trừu tượng kiểu trong Java

Trước khi xây một thư viện hoặc tầng kiến trúc mang tinh thần HKT/type class, hãy kiểm tra:

1. **Mục tiêu tổng quát là gì?** Cần đổi `A -> B` bên trong một họ kiểu cố định hay thực sự trừu tượng trên **nhiều họ**?
2. **Có đủ dùng generic method cụ thể không?** `List.map`, `Optional.map`, `Stream.map`, `Function`, `Comparator` có giải quyết rõ ràng?
3. **Có cần dictionary không?** Một hành vi như equality, ordering, formatting có cần nhiều chính sách cho cùng kiểu dữ liệu?
4. **Có yêu cầu HKT thật không?** Thuật toán có bắt buộc nhận `F` ở kind `Type -> Type` và dùng `F<A>`, `F<B>` với nhiều `A`, `B`?
5. **Representation đặt ở đâu?** `Kind<F,A>`, witness và wrapper có trách nhiệm rõ, không lẫn kiểu JDK?
6. **Điểm cast nào là unchecked?** Đã cô lập và kiểm soát constructor/wrapper để giảm nguy cơ `ClassCastException`?
7. **Các luật là gì?** Với Functor: Identity/Composition; với Monad: ba luật đơn vị/kết hợp; đã có ví dụ kiểm thử?
8. **Ngữ nghĩa đánh giá có rõ không?** List, Stream, Optional hoặc tác vụ bất đồng bộ có eager/lazy, chạy lại hoặc giữ kết quả khác nhau?
9. **Callback có thuần không?** Có đọc thời gian, trạng thái mutable, ghi log hoặc I/O mà khiến luật biến đổi không còn áp dụng như mong đợi?
10. **Dữ liệu có bất biến thật không?** Wrapper có sao chép dữ liệu cần thiết, hay object lồng nhau vẫn có thể bị sửa?
11. **Chi phí bảo trì có hợp lý không?** Nhóm có hiểu witness, dictionary và điểm cast? Có thể debug và giải thích API?
12. **Có thể dùng tên/API chuyên biệt rõ hơn không?** Nếu chỉ có hai use case, một helper tường minh có thể tốt hơn framework HKT.
13. **Đã đo hiệu năng khi cần chưa?** Không suy luận chỉ từ việc có thêm wrapper/interface.
14. **Đã phân biệt lỗi nghiệp vụ với lỗi hạ tầng chưa?** Type class chung không thay `Result`, validation, timeout và ranh giới I/O.
15. **Có thể mở rộng mà không làm lộ hack ra nghiệp vụ không?** Nếu phải mô phỏng HKT, cố giữ encoding trong một tầng nhỏ và cung cấp API tiện dụng bên ngoài.

**Kết luận:** Java cho phép định nghĩa generic type mạnh và truyền hành vi dưới dạng functional interface, nhưng **không biểu diễn trực tiếp một tham số type constructor** để viết `F<A> -> F<B>` như trong mô hình higher-kinded type. Type class có thể được **mô phỏng bằng dictionary**, còn HKT có thể được **mô phỏng bằng `Kind<F,A>` với witness và wrapper**. Các kỹ thuật này giúp viết abstraction tổng quát nhưng không xóa giới hạn type erasure, các điểm cast không kiểm tra đầy đủ, chi phí wrapper hoặc nghĩa vụ chứng minh luật. Với phần lớn ứng dụng Java, thiết kế hàm thuần, dữ liệu bất biến và API chuyên biệt (`Optional`, `Stream`, `Function`, `Comparator`) là nền tảng đủ mạnh; chỉ nâng mức trừu tượng khi **lợi ích tái sử dụng vượt chi phí phức tạp hóa hệ kiểu và mã nguồn**.
