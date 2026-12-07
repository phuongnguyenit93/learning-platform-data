# Các đặc tính IDENTITY_FINISH, UNORDERED và CONCURRENT

Trong Java Stream API, một pipeline có thể biến nhiều phần tử thành một kết quả tổng hợp: danh sách sản phẩm, tập mã duy nhất, bảng đếm theo trạng thái, báo cáo theo nhóm hoặc một giá trị tính toán. Phép `collect` sử dụng một **Collector** để mô tả cách tạo kết quả ấy. Bên cạnh các thao tác như tạo bộ chứa và gộp dữ liệu, mỗi Collector còn công bố một tập **đặc tính** (*characteristics*) cho Stream runtime biết những cách thực thi nào là hợp lệ.

Ba đặc tính tiêu chuẩn trong `java.util.stream.Collector.Characteristics` là:

- **`IDENTITY_FINISH`:** bước hoàn tất là phép đồng nhất theo hợp đồng; có thể dùng trực tiếp bộ tích lũy làm kết quả.
- **`UNORDERED`:** kết quả không phụ thuộc **thứ tự gặp phần tử** (*encounter order*) của nguồn.
- **`CONCURRENT`:** bộ chứa kết quả hỗ trợ các lời gọi **accumulator đồng thời trên cùng một bộ chứa**.

Ba tên này dễ gây hiểu lầm. `IDENTITY_FINISH` **không có nghĩa** kết quả bất biến. `UNORDERED` **không có nghĩa** Stream sẽ tự xáo trộn các phần tử. `CONCURRENT` **không có nghĩa** Collector luôn chạy song song hay mọi đối tượng kết quả đều an toàn khi được ứng dụng sửa từ nhiều luồng.

Bài học thuộc chương **Collector** trong module **FUNCTIONAL_PROGRAMMING**. Ta sẽ đọc hợp đồng `Collector<T,A,R>`, lần lượt phân tích ba đặc tính, cách chúng tương tác trong xử lý song song, các ví dụ Java 17 và những điều kiện để một Collector tự viết **đúng ngữ nghĩa**, không chỉ “chạy được trên vài dữ liệu mẫu”. Đây cũng là điểm gặp nhau của lập trình hàm với tư duy **gấp dữ liệu** (*fold/reduction*), tính kết hợp, mô hình hóa bất biến và ranh giới tác dụng phụ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của các kiểu `T`, `A`, `R` cùng năm phần của `Collector`: `supplier`, `accumulator`, `combiner`, `finisher` và `characteristics`.
2. Nhận biết khi nào `IDENTITY_FINISH` hợp lệ, đặc biệt phân biệt kiểu bộ tích lũy `A` với kiểu kết quả `R`.
3. Giải thích `UNORDERED` theo **ý nghĩa kết quả**, không nhầm với không bảo đảm thứ tự gọi callback.
4. Hiểu `CONCURRENT` là hợp đồng của **accumulator và bộ chứa dùng chung**, không phải lệnh bật parallel.
5. Nêu đúng điều kiện thông thường để Stream dùng **concurrent reduction**: pipeline song song, Collector `CONCURRENT` và thêm một điều kiện về thứ tự.
6. Đọc các đặc tính của `Collectors.toList()`, `toSet()`, `joining()`, `collectingAndThen()` và các collector concurrent mà không dựa vào suy đoán tên phương thức.
7. Viết một Collector đồng thời hợp lệ cho tập phần tử duy nhất và nhận diện phản mẫu dùng `ArrayList` chung.
8. Kiểm tra luật identity/associativity, thứ tự và độ an toàn luồng khi tự định nghĩa collector.
9. Phân biệt tính thread-safe trong **quá trình thu gom** với quyền sửa an toàn kết quả **sau khi collect**.
10. Chọn collector phù hợp theo kết quả nghiệp vụ, độ rõ ràng, tài nguyên và benchmark thay vì thêm đặc tính chỉ để “tối ưu”.

## 1. Nhìn lại mô hình `Collector<T,A,R>`

`Collector<T,A,R>` là giao diện mô tả một phép **giảm có thể thay đổi bộ chứa bên trong** (*mutable reduction*) trên Stream:

\[
\mathrm{Stream}(T)\;\xrightarrow{\mathrm{collect}}\;R.
\]

Ba tham số kiểu:

| Ký hiệu | Vai trò | Ví dụ thu thập tên |
| --- | --- | --- |
| `T` | Kiểu **phần tử nguồn** | `String` |
| `A` | Kiểu **bộ chứa tích lũy trung gian** | `List<String>`, `StringBuilder`, `Map<...>` |
| `R` | Kiểu **kết quả cuối cùng** | `List<String>`, `String`, `Map<...>` |

`A` và `R` **có thể giống hoặc khác nhau**. Ví dụ một bộ chứa `StringJoiner` hoặc `StringBuilder` có thể được dùng để ghép văn bản, nhưng kết quả cuối là `String`. Khi dùng `toList`, cả bộ chứa và kết quả về mặt mô hình đều có thể là `List<T>`.

Một Collector công bố năm thành phần:

```java
import java.util.Set;
import java.util.function.BiConsumer;
import java.util.function.BinaryOperator;
import java.util.function.Function;
import java.util.function.Supplier;
import java.util.stream.Collector;

// Chữ ký khái niệm, không phải khai báo lại interface của JDK:
interface CollectorShape<T, A, R> {
    Supplier<A> supplier();
    BiConsumer<A, T> accumulator();
    BinaryOperator<A> combiner();
    Function<A, R> finisher();
    Set<Collector.Characteristics> characteristics();
}
```

| Thành phần | Chức năng | Điều gì cần bảo đảm? |
| --- | --- | --- |
| `supplier` | Cung cấp bộ chứa `A` mới | Một bộ chứa độc lập/đúng trạng thái ban đầu cho phép giảm |
| `accumulator` | Thêm một `T` vào bộ chứa `A` | Tuân theo luật giảm và chính sách an toàn luồng |
| `combiner` | Gộp hai bộ chứa `A` | Kết quả phải tương đương với việc xử lý nối tiếp hai phần |
| `finisher` | Chuyển `A` thành `R` | Đúng kiểu và đúng ngữ nghĩa kết quả |
| `characteristics` | Công bố các thuộc tính mà runtime được phép tận dụng | Khớp với thực tế, không chỉ là gợi ý hiệu năng |

Mô hình khi xử lý song song theo **nhiều bộ chứa** có thể hình dung:

```text
               Stream<T>
               /      \
        nhánh trái    nhánh phải
             |             |
        supplier()     supplier()
             |             |
        accumulator     accumulator
             |             |
            A1            A2
              \           /
               combiner(A1,A2)
                      |
                      A
                      |
                   finisher
                      |
                      R
```

Đây là sơ đồ **một chiến lược hợp lệ**, không phải cam kết Stream luôn tạo hai bộ chứa hoặc luôn gọi `combiner`. Runtime có thể chọn cách thực hiện khác tùy đặc tính của Collector và Stream.

## 2. Đặc tính là **hợp đồng ngữ nghĩa**, không phải cờ trang trí

Ba giá trị enum thuộc `Collector.Characteristics`:

```java
import java.util.EnumSet;
import java.util.Set;
import java.util.stream.Collector;

class CharacteristicNames {
    static final Set<Collector.Characteristics> ALL_NAMES =
        EnumSet.of(
            Collector.Characteristics.IDENTITY_FINISH,
            Collector.Characteristics.UNORDERED,
            Collector.Characteristics.CONCURRENT
        );
}
```

Đoạn này chỉ tập hợp **tên ba hằng enum** để nhận diện API. **Không** được hiểu đây là cấu hình phải gán nguyên bộ cho mọi Collector; mỗi Collector chỉ công bố những đặc tính mà nó thực sự đáp ứng.

Có thể xem tập đặc tính bằng `characteristics()`:

```java
import java.util.stream.Collector;
import java.util.stream.Collectors;

class InspectCharacteristics {
    public static void main(String[] args) {
        var list = Collectors.toList();
        var set = Collectors.toSet();
        var text = Collectors.joining(",");

        System.out.println(
            list.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH
            )
        ); // true

        System.out.println(
            set.characteristics().contains(
                Collector.Characteristics.UNORDERED
            )
        ); // true

        System.out.println(
            text.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH
            )
        ); // false
    }
}
```

Tập `characteristics()` là **thông tin công khai của Collector**. Khi cần phân tích collector của một thư viện cụ thể, nên xem hợp đồng tài liệu và kiểm tra tập này, thay vì tự suy rằng tên phương thức chứa “list” hoặc “concurrent” đã đủ diễn đạt tất cả.

| Đặc tính | Hứa điều gì? | Không hứa điều gì? |
| --- | --- | --- |
| `IDENTITY_FINISH` | Bước kết thúc tương đương phép đồng nhất trên bộ chứa | Kết quả immutable, copy mới hoặc không `null` |
| `UNORDERED` | Kết quả không phụ thuộc encounter order | Tự đảo ngẫu nhiên phần tử, hoặc cứ dùng là không có thứ tự ở mọi mức |
| `CONCURRENT` | Accumulator an toàn khi cùng bộ chứa nhận lời gọi đồng thời | Luôn chạy song song, `R` luôn thread-safe cho mọi thao tác về sau |

Sai một đặc tính có thể khiến runtime dùng chiến lược mà **thuật toán không đáp ứng nổi**. Vì thế, khi tự viết collector, khai báo **ít đặc tính nhưng đúng** luôn tốt hơn khai báo nhiều đặc tính sai.

## 3. `IDENTITY_FINISH`: kết quả chính là bộ chứa tích lũy

`IDENTITY_FINISH` có nghĩa rằng phép kết thúc có thể được **bỏ qua** vì bộ chứa `A` vốn chính là kết quả `R` theo hợp đồng, có thể được chuyển kiểu an toàn.

Ta có thể hình dung:

\[
\mathrm{finisher}(a) = a.
\]

Điều kiện quan trọng không chỉ là “hai kiểu nhìn giống nhau”. Cần bảo đảm rằng **không có phép chuyển đổi cuối nào bắt buộc phải chạy** để kết quả đúng.

### 3.1. Ví dụ: thu phần tử vào danh sách

```java
import java.util.List;
import java.util.stream.Collector;
import java.util.stream.Collectors;

class ListCollector {
    public static void main(String[] args) {
        Collector<String, ?, List<String>> collector =
            Collectors.toList();

        List<String> result = List.of("An", "Bình", "Chi")
            .stream()
            .collect(collector);

        System.out.println(result); // [An, Bình, Chi]
        System.out.println(
            collector.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH
            )
        ); // true
    }
}
```

Collector `toList()` có đặc tính `IDENTITY_FINISH` vì kết quả danh sách có thể được dùng trực tiếp. **Không suy ra `result` là immutable hoặc cụ thể là `ArrayList`.** `Collectors.toList()` không cam kết loại implementation, khả năng sửa, tính đồng thời hay khả năng tuần tự hóa của danh sách trả về. Cần phân biệt với `Stream.toList()` (Java 16+) có hợp đồng kết quả không cho sửa.

### 3.2. Tự viết collector có identity finisher

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

class MutableListCollector {
    static <T> Collector<T, List<T>, List<T>> toMutableList() {
        return Collector.of(
            ArrayList::new,
            List::add,
            (left, right) -> {
                left.addAll(right);
                return left;
            }
        );
    }

    public static void main(String[] args) {
        var collector = MutableListCollector.<String>toMutableList();
        List<String> names = List.of("A", "B")
            .stream()
            .collect(collector);

        System.out.println(names); // [A, B]
        System.out.println(
            collector.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH
            )
        ); // true
    }
}
```

Đây là overload `Collector.of(supplier, accumulator, combiner, characteristics...)` **không nhận finisher riêng**. Nó tạo Collector có kết quả chính là bộ chứa tích lũy và tự công bố `IDENTITY_FINISH`. Trong ví dụ, `A = List<T>` và `R = List<T>`.

Không có `CONCURRENT`: `ArrayList` không an toàn để nhiều luồng gọi `add` cùng lúc vào **cùng một đối tượng danh sách**. Một parallel stream vẫn có thể sử dụng collector này theo cách tạo nhiều bộ chứa riêng rồi kết hợp. Vì thế **“không concurrent” không có nghĩa “không thể collect từ parallel stream”**.

### 3.3. Khi `A` khác `R`

```java
import java.util.stream.Collector;
import java.util.stream.Collectors;

class JoiningCollector {
    public static void main(String[] args) {
        Collector<CharSequence, ?, String> joining =
            Collectors.joining(", ");

        String output = java.util.List.of("An", "Bình", "Chi")
            .stream()
            .collect(joining);

        System.out.println(output); // An, Bình, Chi
        System.out.println(
            joining.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH
            )
        ); // false
    }
}
```

Ý nghĩa của phép kết thúc `joining` là tạo `String` cuối, không đơn giản trả lại bộ tích lũy mutable. Ở mức mô hình, `A` có thể là một kiểu phục vụ ghép chuỗi, còn `R = String`. Nếu đánh dấu `IDENTITY_FINISH` sai, runtime có thể **bỏ qua finisher** và trả bộ chứa không đúng kiểu hoặc không đúng hợp đồng.

## 4. Những phép hoàn tất **phải thực hiện** không được đánh dấu `IDENTITY_FINISH`

Một pipeline cần nhiều kiểu hoàn tất hơn là chỉ trả bộ chứa:

- Tạo bản sao có chính sách bất biến.
- Chuyển `StringBuilder`/`StringJoiner` thành `String`.
- Chuyển bộ đếm trung gian thành `Long`.
- Chuyển một map mutable thành giá trị báo cáo đã chuẩn hóa.

### 4.1. `collectingAndThen` thêm bước hoàn tất

```java
import java.util.List;
import java.util.stream.Collector;
import java.util.stream.Collectors;

class FinishingExample {
    public static void main(String[] args) {
        Collector<String, ?, List<String>> mutable =
            Collectors.toList();

        Collector<String, ?, List<String>> frozen =
            Collectors.collectingAndThen(
                Collectors.toList(),
                List::copyOf
            );

        List<String> result = List.of("A", "B")
            .stream()
            .collect(frozen);

        System.out.println(result); // [A, B]
        System.out.println(
            mutable.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH
            )
        ); // true
        System.out.println(
            frozen.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH
            )
        ); // false
    }
}
```

`List.copyOf` được gọi ở bước kết thúc để trả một danh sách không cho sửa. Vì bước ấy **có ý nghĩa ngữ nghĩa**, collector sau `collectingAndThen` **không còn** `IDENTITY_FINISH`, ngay cả khi `A` và `R` đều được diễn đạt bằng `List<String>`.

**Lưu ý:** `List.copyOf` từ chối các phần tử `null`. Vì vậy phép kết thúc này không chỉ thay đổi khả năng sửa danh sách mà còn có thể thất bại nếu dữ liệu chứa `null`. Phải xác định hợp đồng đầu vào thay vì coi một collector có finisher là “không thể lỗi”.

### 4.2. `toUnmodifiableList()` khác `toList()`

```java
import java.util.List;
import java.util.stream.Collector;
import java.util.stream.Collectors;

Collector<String, ?, List<String>> collector =
    Collectors.toUnmodifiableList();

List<String> result = List.of("A", "B")
    .stream()
    .collect(collector);

// result.add("C"); // UnsupportedOperationException ở runtime.
```

`Collectors.toUnmodifiableList()` tạo danh sách không cho sửa và từ chối phần tử `null`; nó không có `IDENTITY_FINISH`. Cần đọc đúng lời hứa của API, không gán `IDENTITY_FINISH` chỉ vì kết quả và bộ chứa đều trông như danh sách.

### 4.3. Phản mẫu: đánh dấu identity finisher khi kết quả là `String`

```java
import java.util.stream.Collector;

class WrongIdentityFinish {
    static Collector<String, StringBuilder, String> wrong() {
        return Collector.of(
            StringBuilder::new,
            StringBuilder::append,
            (left, right) -> left.append(right),
            StringBuilder::toString,
            Collector.Characteristics.IDENTITY_FINISH // SAI!
        );
    }
}
```

Compiler có thể chấp nhận khai báo đặc tính, nhưng lời hứa là sai: `A = StringBuilder`, `R = String` và cần chạy `toString()`. Một runtime dựa trên `IDENTITY_FINISH` có quyền bỏ finisher; hệ quả có thể là `ClassCastException` khi dùng kết quả hoặc hành vi không đúng hợp đồng. **Không được bật đặc tính này chỉ để giảm một lần gọi hàm**.

### 4.4. Cần phân biệt kiểu và bất biến

`IDENTITY_FINISH` không biểu diễn “dữ liệu thành công và bất biến”. Một kết quả từ `Collector.of` trả `ArrayList` mutable có thể có đặc tính này hoàn toàn hợp lệ. Ngược lại, một kết quả cuối là `List` không cho sửa có thể không có đặc tính này vì cần thực hiện finisher tạo dạng kết quả cuối.

## 5. `UNORDERED`: kết quả không phụ thuộc thứ tự gặp phần tử

Một Stream có thể có **encounter order**, ví dụ các phần tử trong `List.of("A","B","C")` có thứ tự `A → B → C`. `UNORDERED` nói rằng **đối với kết quả của Collector**, thứ tự ấy không phải một phần ý nghĩa cần bảo toàn.

### 5.1. `toSet()`: chỉ quan tâm phần tử duy nhất

```java
import java.util.List;
import java.util.Set;
import java.util.stream.Collector;
import java.util.stream.Collectors;

class UnorderedSet {
    public static void main(String[] args) {
        Collector<String, ?, Set<String>> collector =
            Collectors.toSet();

        Set<String> tags = List.of("java", "fp", "java")
            .stream()
            .collect(collector);

        System.out.println(tags.equals(Set.of("java", "fp"))); // true
        System.out.println(
            collector.characteristics().contains(
                Collector.Characteristics.UNORDERED
            )
        ); // true
    }
}
```

`Set` được định nghĩa bằng **phần tử có mặt**, không phải thứ tự lần đầu gặp chúng. `Collectors.toSet()` công bố `UNORDERED`, và còn có `IDENTITY_FINISH`; nó không công bố `CONCURRENT`.

**Đừng khẳng định** `System.out.println(tags)` phải ra `[java, fp]` hoặc `[fp, java]` cố định. Việc in tập hợp cụ thể có thể phụ thuộc implementation. Kiểm thử đúng nên kiểm tra **nội dung tập hợp** qua `equals`/`contains`.

### 5.2. Ngược lại: ghép chuỗi là phép phụ thuộc thứ tự

```java
import java.util.List;
import java.util.stream.Collectors;

String joined = List.of("A", "B", "C")
    .stream()
    .collect(Collectors.joining(" -> "));

System.out.println(joined); // A -> B -> C
```

Nếu đổi thứ tự nguồn thành `C, B, A`, kết quả văn bản cũng đổi. `joining(" -> ")` **không** được công bố `UNORDERED`: thứ tự ghép là một phần ý nghĩa khi Stream có encounter order.

Tương tự, một danh sách kết quả giữ thứ tự phần tử không thể tùy tiện công bố `UNORDERED` chỉ vì người viết muốn thực thi nhanh. Nếu **thứ tự có nghĩa**, đó là phần hợp đồng dữ liệu.

### 5.3. `UNORDERED` không đồng nghĩa “kết quả luôn lộn xộn”

Một Collector `UNORDERED` có thể tình cờ cho kết quả được in ra theo một thứ tự cụ thể trong một lần chạy; đặc tính này không yêu cầu cố tình xáo trộn. Ngược lại, một kết quả **sắp xếp theo khóa cố định** có thể độc lập với encounter order về mặt ý nghĩa, nhưng việc một Collector cụ thể có công bố `UNORDERED` hay không vẫn do API của nó quyết định.

Đặc tính này mô tả **quan hệ tương đương của kết quả**: hai cách thu thập từ cùng các phần tử nhưng khác thứ tự gặp phần tử vẫn được coi là tương đương theo hợp đồng của collector đó.

## 6. Phân biệt `Collector.UNORDERED` và `Stream.unordered()`

Hai API có phạm vi khác nhau:

| API | Phạm vi tác động | Ý nghĩa |
| --- | --- | --- |
| `Collector.Characteristics.UNORDERED` | Hợp đồng của **collector** | Kết quả không phụ thuộc encounter order |
| `stream.unordered()` | Đặc tính thứ tự của **pipeline stream** | Pipeline được phép bỏ yêu cầu encounter order, nếu có |
| `parallelStream()` / `stream.parallel()` | Cách đánh giá pipeline | Cho phép xử lý song song khi phù hợp |

Ví dụ:

```java
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

List<String> source = List.of("B", "A", "C", "A");

Set<String> set = source.stream()
    .collect(Collectors.toSet());

Set<String> parallelSet = source.parallelStream()
    .unordered()
    .collect(Collectors.toSet());

System.out.println(set.equals(parallelSet)); // true
```

Vì kết quả là tập phần tử duy nhất, cả hai cách được coi là tương đương theo giá trị Set. Dòng `unordered()` ở pipeline **không tự biến mọi collector thành concurrent**; nó chỉ nới yêu cầu thứ tự đầu vào. Nếu collector không hỗ trợ dùng chung accumulator đồng thời, runtime vẫn phải tuân theo điều kiện an toàn của nó.

Ngược lại, thêm `unordered()` vào một pipeline mà nghiệp vụ cần **giữ thứ tự kết quả** có thể làm sai ý nghĩa:

```java
// Không nên hứa "luôn giữ thứ tự List nguồn" trong một pipeline
// mà chính mình đã cho phép bỏ encounter order:
List<String> result = source.parallelStream()
    .unordered()
    .map(String::toLowerCase)
    .toList();
```

Ví dụ có thể tình cờ trả đúng thứ tự một lần chạy, nhưng chương trình đã **từ bỏ yêu cầu thứ tự của pipeline**. Tránh dùng `unordered()` như một cờ tăng tốc máy móc.

## 7. `CONCURRENT`: nhiều lời gọi accumulator lên **cùng một bộ chứa**

Đặc tính `CONCURRENT` là một cam kết rất cụ thể: bộ chứa `A` và hàm `accumulator` có thể hỗ trợ những lời gọi đồng thời từ nhiều luồng **với cùng một instance `A`**.

Đây là điều khác với việc nhiều nhánh song song mỗi nhánh dùng **một bộ chứa riêng**, rồi `combiner` gộp kết quả. Một Collector **không CONCURRENT** vẫn có thể chạy trên parallel stream bằng mô hình bộ chứa riêng:

```text
Parallel stream + Collector không CONCURRENT:

 Thread 1: supplier() -> A1 -> accumulator(A1, ...)
 Thread 2: supplier() -> A2 -> accumulator(A2, ...)
                                     |
                       combiner(A1,A2)
                                     |
                                     R
```

Với Collector `CONCURRENT` và các điều kiện thứ tự cho phép, runtime có thể chọn:

```text
Parallel stream + Collector CONCURRENT hợp lệ:

               supplier() -> Shared A
                              ^
                  +-----------+-----------+
                  |           |           |
              Thread 1    Thread 2    Thread 3
              acc(A,x)    acc(A,y)    acc(A,z)
                  |           |           |
                  +-----------+-----------+
                              |
                          finisher
                              |
                              R
```

Mô hình này thường được gọi là **concurrent reduction**. Vì nhiều luồng thao tác trên cùng `A`, việc đánh dấu `CONCURRENT` chỉ hợp lệ nếu cấu trúc dữ liệu và phép cập nhật **thực sự an toàn với cạnh tranh luồng**, không mất dữ liệu, không hỏng bộ chứa và vẫn giữ ngữ nghĩa gộp.

### 7.1. `CONCURRENT` không có nghĩa Java chắc chắn chạy song song

Một nguồn tuần tự:

```java
List<String> source = List.of("A", "B", "C");

// Dùng một Collector CONCURRENT không tự làm source này chạy song song.
var result = source.stream().collect(someConcurrentCollector);
```

`someConcurrentCollector` ở đây là **tên tượng trưng** cho một Collector hỗ trợ concurrent reduction; đoạn code chỉ minh họa hợp đồng, không phải file Java độc lập. Muốn pipeline được phép đánh giá song song, cần `parallelStream()` hoặc `parallel()` và các điều kiện khác. Ngay cả với pipeline parallel, runtime có quyền chọn chiến lược phù hợp, không có cam kết rằng từng phần tử sẽ chạy trên một thread riêng.

### 7.2. Bộ chứa concurrent cần đồng bộ cho đúng thao tác

Một `ConcurrentHashMap` có những thao tác cập nhật đồng thời được thiết kế cho môi trường nhiều luồng. Nhưng **dùng ConcurrentHashMap không tự đủ** nếu value của map là một `ArrayList` chung mà nhiều luồng cùng gọi `add` không đồng bộ.

Tương tự, biến cục bộ `final ArrayList<T>` chỉ cố định tham chiếu, không làm `ArrayList` thread-safe. Mức an toàn cần được xét trên **toàn bộ đường thực hiện accumulator**, bao gồm các object được lưu bên trong bộ chứa.

### 7.3. Hỗ trợ concurrent reduction không nhất thiết đồng nghĩa result immutable

Ví dụ một collector có thể thu gom vào một `ConcurrentMap` mutable. Đó là **kết quả đang được ứng dụng sở hữu** sau khi `collect` hoàn thành; ứng dụng vẫn cần tuân thủ API và ranh giới đồng thời của map. Những giá trị bên trong map có thể không thread-safe, và việc một collector được công bố `CONCURRENT` không bao hàm mọi thao tác đọc/ghi từ client đều an toàn.

## 8. Điều kiện để Stream tận dụng **concurrent reduction**

Một mô hình cần ghi nhớ:

```text
Pipeline song song?
    |
    +-- Không --> Không cần concurrent reduction.
    |
    +-- Có --> Collector có CONCURRENT?
                   |
                   +-- Không --> Có thể giảm bằng các bộ chứa riêng và combiner.
                   |
                   +-- Có --> Collector UNORDERED
                                HOẶC Stream không có encounter order?
                                  |
                                  +-- Có --> Có thể giảm đồng thời trên shared A.
                                  |
                                  +-- Không --> Phải bảo vệ ngữ nghĩa thứ tự,
                                             không dùng shared concurrent
                                             reduction chỉ dựa trên cờ CONCURRENT.
```

Với cách hiện thực thông thường của Java Stream, điều kiện để runtime chọn giảm đồng thời trên cùng một bộ chứa là:

1. Pipeline được thực thi **song song**.
2. Collector có `CONCURRENT`.
3. **Collector có `UNORDERED` hoặc Stream không có encounter order**.

Nói cách khác, một Collector chỉ công bố `CONCURRENT` nhưng **không** `UNORDERED` không được tùy tiện phá thứ tự của một Stream có thứ tự. Nếu chính pipeline cho phép bỏ thứ tự (ví dụ qua `unordered()`), cơ hội concurrent reduction có thể khác.

```java
import java.util.List;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Function;
import java.util.stream.Collectors;

class ConcurrentExample {
    public static void main(String[] args) {
        List<String> words =
            List.of("java", "fp", "java", "stream", "fp");

        ConcurrentMap<String, Long> counts = words.parallelStream()
            .collect(Collectors.toConcurrentMap(
                Function.identity(),
                word -> 1L,
                Long::sum
            ));

        System.out.println(counts.get("java"));  // 2
        System.out.println(counts.get("fp"));    // 2
        System.out.println(counts.get("stream")); // 1
    }
}
```

`Collectors.toConcurrentMap` mô tả việc gom các phần tử vào map concurrent, với một phép gộp khi khóa trùng. Ở đây phép cộng `Long::sum` phù hợp với việc đếm. Vì kết quả là map đếm theo khóa, ta **không yêu cầu** giữ thứ tự gặp phần tử.

**Điểm quan trọng:** bản thân `parallelStream` không tự chứng minh code nhanh hơn. Với danh sách ít phần tử, overhead song song có thể còn làm chậm. Chọn đường thực thi dựa vào công việc, contention, số khóa phân biệt và benchmark.

## 9. Ba đặc tính tương tác như thế nào?

Không phải Collector nào cũng có đủ ba đặc tính. Chúng mô tả các trục ngữ nghĩa **khác nhau**:

| Collector / kiểu kết quả | `IDENTITY_FINISH` | `UNORDERED` | `CONCURRENT` |
| --- | --- | --- | --- |
| `Collectors.toList()` | Có | Không | Không |
| `Collectors.toSet()` | Có | Có | Không |
| `Collectors.joining(",")` | Không | Không | Không |
| `Collectors.toUnmodifiableList()` | Không | Không | Không |
| `Collectors.collectingAndThen(toList(), List::copyOf)` | Không | Không | Không |
| `Collectors.toConcurrentMap(key, value, merge)` | Có | Có | Có |

Bảng mô tả các API tiêu chuẩn trong Java 17. **Đừng suy diễn** rằng mọi Collector trả `ConcurrentMap` đều giống hệt nhau: các collector tổ hợp có thể thừa hưởng hoặc thay đổi đặc tính dựa trên downstream collector, finisher và hợp đồng riêng.

Nhìn theo từng cặp:

- **`IDENTITY_FINISH + UNORDERED`:** bộ chứa là kết quả, và thứ tự gặp không ảnh hưởng kết quả. Ví dụ `toSet()`.
- **`IDENTITY_FINISH + CONCURRENT`:** có thể dùng trực tiếp bộ chứa thread-safe làm kết quả, nhưng cần xét thêm điều kiện thứ tự.
- **`CONCURRENT + UNORDERED`:** kết quả không phụ thuộc encounter order và accumulator có thể được gọi đồng thời trên một bộ chứa; đây là tổ hợp thường hữu ích cho bộ đếm theo khóa hoặc tập phần tử duy nhất.
- **Không có `IDENTITY_FINISH`:** finisher cần chạy để tạo kết quả đúng hợp đồng, dù collector có thể có đặc tính khác.

**Không có đặc tính nào trong ba cái tự chứng minh dữ liệu là thuần khiết, không có lỗi hoặc an toàn ở mọi tầng.** Collector là một mô hình *mutable reduction* có kiểm soát: nó có thể dùng mutation **bên trong bộ chứa**, miễn là không lộ những phụ thuộc gây sai kết quả hoặc phá hợp đồng song song.

## 10. `groupingByConcurrent` và giới hạn an toàn luồng của kết quả

Một ví dụ thực tế là đếm sự kiện theo loại. Ta nhận các bản ghi đã được decode và cần biết mỗi loại xuất hiện bao nhiêu lần:

```java
import java.util.List;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collector;
import java.util.stream.Collectors;

record Event(String category, String message) {}

class EventCounts {
    public static void main(String[] args) {
        List<Event> events = List.of(
            new Event("INFO", "A"),
            new Event("ERROR", "B"),
            new Event("INFO", "C"),
            new Event("WARN", "D"),
            new Event("ERROR", "E")
        );

        var collector = Collectors.groupingByConcurrent(
            Event::category,
            Collectors.counting()
        );

        ConcurrentMap<String, Long> counts = events.parallelStream()
            .collect(collector);

        System.out.println(counts.get("INFO"));  // 2
        System.out.println(counts.get("ERROR")); // 2
        System.out.println(counts.get("WARN"));  // 1

        System.out.println(
            collector.characteristics().contains(
                Collector.Characteristics.CONCURRENT
            )
        ); // true
        System.out.println(
            collector.characteristics().contains(
                Collector.Characteristics.UNORDERED
            )
        ); // true
        System.out.println(
            collector.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH
            )
        ); // false, vì downstream counting cần bước hoàn tất.
    }
}
```

Phân tích ba điểm:

1. `groupingByConcurrent` trả một `ConcurrentMap` để thu gom theo khóa. Nó được thiết kế cho concurrent reduction và được công bố **`CONCURRENT`, `UNORDERED`**.
2. Downstream `counting()` tích lũy số đếm và cần biểu diễn kết quả thành `Long`. Vì thế Collector tổng hợp trong ví dụ **không có `IDENTITY_FINISH`**.
3. Nhìn vào kết quả, các giá trị là **số lượng theo loại**, không phải thứ tự các event. Vì thế việc không giữ encounter order phù hợp với nghiệp vụ.

### 10.1. `groupingByConcurrent(..., toList())` không biến List thành thread-safe

```java
import java.util.List;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

ConcurrentMap<String, List<Event>> grouped = events.parallelStream()
    .collect(Collectors.groupingByConcurrent(Event::category));

List<Event> info = grouped.get("INFO");
```

`groupingByConcurrent` quản lý việc tích lũy vào những nhóm đúng hợp đồng của Collector, ngay cả khi downstream không phải Collector concurrent. **Nhưng List bên trong map kết quả không được hứa là một danh sách có thể bị nhiều luồng ứng dụng cùng sửa an toàn sau khi `collect` kết thúc.**

Nói cách khác:

- **Trong khi collect:** implementation của Collector chịu trách nhiệm điều phối việc tích lũy đúng với contract của downstream, có thể dùng đồng bộ theo nhóm.
- **Sau khi collect:** `ConcurrentMap` có các bảo đảm của map concurrent; những `List<Event>` là các đối tượng riêng, có thể vẫn mutable và **không** có bảo đảm thread-safe cho sửa đồng thời.
- **Thứ tự phần tử trong từng nhóm:** `groupingByConcurrent` là collector không yêu cầu encounter order, nên không được dựa vào thứ tự xuất hiện trong danh sách để diễn đạt “sự kiện đầu tiên”.

Nếu nghiệp vụ phải **giữ thứ tự trong nhóm**, cân nhắc `groupingBy` với nguồn có thứ tự hoặc mô hình kết quả có thứ tự rõ ràng. Nếu nghiệp vụ yêu cầu chỉ **đếm**, dùng `counting()` thay vì gom toàn bộ event vào danh sách để tiết kiệm bộ nhớ.

### 10.2. `ConcurrentMap` không thay thế kiểm soát transaction

Một bảng đếm dùng `Long::sum` có thể có hợp đồng gộp tốt, nhưng nếu dữ liệu đến từ một cơ sở dữ liệu đang thay đổi, kết quả vẫn chỉ phản ánh **những bản ghi đã được nguồn Stream cung cấp**. `CONCURRENT` không bảo đảm snapshot nhất quán, phân quyền, exactly-once hoặc giao dịch nguyên tử với hạ tầng.

## 11. Tự viết Collector `CONCURRENT + UNORDERED + IDENTITY_FINISH` đúng hợp đồng

Ta thử tự thu thập các thẻ (*tags*) thành một tập duy nhất có thể cập nhật đồng thời.

### 11.1. Chọn bộ chứa phù hợp

Java cung cấp `ConcurrentHashMap.newKeySet()`: một Set dựa trên ConcurrentHashMap, với thao tác thêm phần tử được hỗ trợ trong môi trường nhiều luồng.

```java
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.Collector;

final class ConcurrentTagCollectors {
    private ConcurrentTagCollectors() {}

    static Collector<String, Set<String>, Set<String>> toConcurrentSet() {
        return Collector.of(
            () -> ConcurrentHashMap.<String>newKeySet(),
            (set, tag) -> set.add(tag),
            (left, right) -> {
                left.addAll(right);
                return left;
            },
            Collector.Characteristics.CONCURRENT,
            Collector.Characteristics.UNORDERED
        );
    }
}
```

**Tại sao collector trên hợp lệ?**

- **Supplier:** tạo một Set mới có thao tác `add` concurrent-safe.
- **Accumulator:** `set.add(tag)` có thể được gọi bởi nhiều luồng trên cùng Set mà không gây hỏng cấu trúc dữ liệu.
- **Combiner:** gộp nội dung hai tập bằng `addAll` và trả một bộ chứa. Các phần tử trùng chỉ xuất hiện một lần.
- **UNORDERED:** kết quả là tập phần tử, không phụ thuộc encounter order.
- **IDENTITY_FINISH:** overload `Collector.of` ba hàm chức năng dùng **identity finisher**, trả trực tiếp bộ chứa `Set<String>`.
- **CONCURRENT:** chính accumulator trên Set được tạo bởi supplier là an toàn cho lời gọi đồng thời.

Việc chỉ truyền hai hằng `CONCURRENT` và `UNORDERED` vào overload trên **không có nghĩa thiếu `IDENTITY_FINISH`**. Overload này **luôn thêm** đặc tính `IDENTITY_FINISH` vì không nhận một hàm hoàn tất riêng.

Sử dụng:

```java
import java.util.List;
import java.util.Set;
import java.util.stream.Collector;

List<String> tags = List.of(
    "java", "stream", "java", "collector", "stream"
);

Collector<String, Set<String>, Set<String>> c =
    ConcurrentTagCollectors.toConcurrentSet();

Set<String> distinct = tags.parallelStream().collect(c);

System.out.println(
    distinct.equals(Set.of("java", "stream", "collector"))
); // true

System.out.println(
    c.characteristics().contains(
        Collector.Characteristics.CONCURRENT
    )
); // true

System.out.println(
    c.characteristics().contains(
        Collector.Characteristics.UNORDERED
    )
); // true

System.out.println(
    c.characteristics().contains(
        Collector.Characteristics.IDENTITY_FINISH
    )
); // true
```

**Giới hạn dữ liệu:** `ConcurrentHashMap.newKeySet()` không chấp nhận `null`. Nếu nguồn có thể chứa `null`, cần quyết định **từ chối hoặc chuẩn hóa tại ranh giới**, không âm thầm coi lỗi dữ liệu như một thẻ hợp lệ. Nếu logic nghiệp vụ không cần Set mutable sau khi thu thập, dùng một finisher để chuyển thành Set không cho sửa như mục tiếp theo.

### 11.2. Thêm finisher để tạo kết quả không cho sửa

```java
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.Collector;

final class FrozenTagCollectors {
    private FrozenTagCollectors() {}

    static Collector<String, Set<String>, Set<String>> toFrozenSet() {
        return Collector.of(
            () -> ConcurrentHashMap.<String>newKeySet(),
            (set, tag) -> set.add(tag),
            (left, right) -> {
                left.addAll(right);
                return left;
            },
            Set::copyOf,
            Collector.Characteristics.CONCURRENT,
            Collector.Characteristics.UNORDERED
        );
    }
}
```

Lần này ta sử dụng overload **có `finisher`**. `Set.copyOf` tạo một kết quả không cho sửa, nên không thể công bố `IDENTITY_FINISH`. Collector vẫn có thể công bố `CONCURRENT` và `UNORDERED` vì **phần tích lũy vào Set trung gian** hỗ trợ concurrent reduction, còn bước hoàn tất được áp dụng **sau** khi quá trình tích lũy đã kết thúc.

Kết quả `R` và bộ chứa `A` đều được biểu diễn bằng `Set<String>` ở chữ ký, nhưng điều đó **không đủ** để kết luận identity finisher. Bản thân **hành vi chuyển sang dạng bất biến** là một phần hợp đồng cần giữ.

### 11.3. Phép gộp vẫn cần đúng dù concurrent reduction có thể bỏ qua nó

Trong một lượt thực thi concurrent reduction, runtime có thể dùng **một Set chung** và không gọi `combiner`. Nhưng `combiner` vẫn là **thành phần bắt buộc đúng** của Collector: nó có thể được dùng trong những chiến lược giảm khác, và các luật của Collector vẫn yêu cầu tính tương đương khi chia nguồn thành nhiều phần rồi gộp.

Không nên viết `combiner` thành `throw new UnsupportedOperationException()` chỉ vì “Collector của tôi có `CONCURRENT` nên chắc không bao giờ cần gộp”.

## 12. Phản mẫu: đánh dấu `CONCURRENT` cho một `ArrayList` thông thường

Đoạn sau **biên dịch được nhưng khai báo sai hợp đồng**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

class WrongConcurrentList {
    static <T> Collector<T, List<T>, List<T>> wrong() {
        return Collector.of(
            ArrayList::new,
            List::add,
            (left, right) -> {
                left.addAll(right);
                return left;
            },
            Collector.Characteristics.CONCURRENT,
            Collector.Characteristics.UNORDERED
        );
    }
}
```

Có **hai vấn đề riêng**:

1. `ArrayList.add` **không thread-safe** khi nhiều luồng cùng sửa một danh sách. Khi runtime tận dụng `CONCURRENT` trong parallel reduction, có nguy cơ mất phần tử, cấu trúc hỏng hoặc lỗi runtime.
2. Kết quả `List<T>` thường có **thứ tự phần tử quan sát được**. Đánh dấu `UNORDERED` mà không định nghĩa rõ kết quả không phụ thuộc thứ tự là một cam kết quá mức.

Nếu mục tiêu là một danh sách giữ thứ tự, dùng `Collectors.toList()` hoặc collector danh sách **không** mang `CONCURRENT`, để runtime có thể dùng các bộ chứa riêng khi chạy song song. Nếu thật sự cần một tập phần tử unique không theo thứ tự, dùng `toSet()` hoặc một Set concurrent đúng hợp đồng như mục 11.

### Tại sao không chỉ dùng `Collections.synchronizedList`?

Một danh sách đồng bộ có thể giúp một số thao tác `add` an toàn khi gọi đồng thời, nhưng **thứ tự các lần thêm** từ nhiều luồng có thể phụ thuộc lịch chạy. Nếu kết quả phải giữ encounter order của nguồn, chỉ bảo vệ `add` bằng khóa không tự giải quyết yêu cầu thứ tự.

Đồng thời, việc khóa tập trung có thể gây tranh chấp hiệu năng. Hãy thiết kế theo **ý nghĩa kết quả** trước, sau đó chọn cấu trúc dữ liệu và chiến lược thu gom phù hợp.

## 13. Luật của Collector: identity, associativity và tương đương kết quả

Một Collector đúng không chỉ cần chạy được trên một Stream tuần tự. Nó phải cho **kết quả tương đương** khi runtime chia nguồn, tích lũy bằng nhiều bộ chứa và gộp chúng.

### 13.1. Luật identity của combiner

Giả sử `a` là một bộ chứa đã tích lũy một phần nguồn, còn `supplier.get()` tạo bộ chứa rỗng hợp lệ. Khi đó:

\[
\mathrm{combiner}(a,\mathrm{supplier}()) \;\sim\; a.
\]

Dấu `~` nghĩa là **tương đương theo ngữ nghĩa kết quả**, không bắt buộc `==` về danh tính đối tượng.

Ví dụ với tập hợp:

```text
A = {"java","fp"}
empty = {}

combine(A, empty)  ~  {"java","fp"}
```

Nếu combiner luôn tự thêm một phần tử “DEFAULT” khi được gọi, tính tương đương này bị phá; kết quả có thể phụ thuộc cách runtime phân mảnh nguồn.

### 13.2. Luật kết hợp khi chia và gộp

Khi nguồn được chia thành các đoạn, gộp kết quả từ các đoạn phải tương đương với tích lũy toàn bộ theo quy tắc Collector.

```text
Source = [a, b, c, d]

Accumulating all:
  supplier -> acc(a) -> acc(b) -> acc(c) -> acc(d) -> result

Accumulating parts:
  supplier -> acc(a) -> acc(b) -> left
  supplier -> acc(c) -> acc(d) -> right
  combine(left, right) -> result

Hai kết quả phải tương đương theo contract.
```

Với `UNORDERED`, thứ tự các phần tử có thể được bỏ qua khi xét tính tương đương. Với collector có thứ tự, các trường hợp gộp phải bảo toàn thứ tự tương ứng của nguồn theo hợp đồng.

### 13.3. Tính kết hợp không đồng nghĩa giao hoán

Phép ghép chuỗi có tính kết hợp:

\[
(a+b)+c = a+(b+c),
\]

nhưng thường không giao hoán:

\[
a+b \neq b+a.
\]

Với các chuỗi `"A"` và `"B"`, `"AB"` khác `"BA"`. Một collector ghép chuỗi phải quan tâm encounter order nếu kết quả yêu cầu thứ tự ấy. **Không thể chỉ dựa vào tính kết hợp của combiner để đánh dấu `UNORDERED`.**

Với tập hợp, phép hợp tập vừa kết hợp vừa giao hoán và bỏ trùng, nên rất phù hợp với kết quả không phụ thuộc thứ tự.

### 13.4. Luật theo thiết kế không tự đảm bảo phép toán số học đúng

Java `int` và `long` có miền hữu hạn; phép cộng thông thường có thể tràn, còn phép cộng `double` không hoàn toàn kết hợp do làm tròn số dấu phẩy động:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
```

Vì vậy khi tổng hợp dữ liệu tài chính hoặc cần tính tái lập bit-for-bit, phải xem xét **kiểu số, thứ tự giảm và quy tắc làm tròn**. Thêm `CONCURRENT` hoặc `UNORDERED` không tự biến phép gộp sai thành phép gộp đúng.

Với phép cộng số nguyên không âm và kiểm tra tràn, có thể dùng `Math.addExact` để báo lỗi nếu kết quả vượt phạm vi. Nếu dùng phép cộng có dấu dương/âm lớn, thứ tự nhóm trung gian còn ảnh hưởng khả năng tràn trước khi đến tổng cuối; có thể cần `BigInteger` hoặc mô hình thống kê chính xác hơn.

## 14. Phân biệt `UNORDERED` với phép gộp phụ thuộc thứ tự

Một collector đếm phần tử theo khóa có thể dùng:

```java
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

Map<String, Long> counts = List.of("A", "B", "A")
    .stream()
    .collect(Collectors.groupingBy(
        Function.identity(),
        Collectors.counting()
    ));

System.out.println(counts.get("A")); // 2
```

Ý nghĩa phép đếm là độc lập với thứ tự gặp `A` và `B`. Tuy nhiên, **đừng tự suy** từ điều đó rằng Collector `groupingBy` cụ thể mặc định có `UNORDERED` hay `CONCURRENT`. Những đặc tính được công bố bởi API, không được gán theo suy đoán từ một use case.

Ví dụ một phép gộp **không phù hợp để chọn “bản ghi cuối theo encounter order”** khi concurrent unordered:

```java
import java.util.List;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Function;
import java.util.stream.Collectors;

record Version(String id, int revision) {}

List<Version> versions = List.of(
    new Version("X", 1),
    new Version("X", 2),
    new Version("X", 3)
);

ConcurrentMap<String, Version> arbitrarilyChosen = versions
    .parallelStream()
    .collect(Collectors.toConcurrentMap(
        Version::id,
        Function.identity(),
        (oldValue, newValue) -> newValue
    ));
```

Hàm merge `(oldValue, newValue) -> newValue` chỉ lấy giá trị đến sau **trong một lời gọi merge**, không có nghĩa chọn bản ghi cuối **theo thứ tự trong `List` ban đầu** khi thu gom đồng thời. Nếu nghiệp vụ muốn **revision lớn nhất**, hãy diễn đạt phép chọn không phụ thuộc thứ tự:

```java
ConcurrentMap<String, Version> latest = versions
    .parallelStream()
    .collect(Collectors.toConcurrentMap(
        Version::id,
        Function.identity(),
        (left, right) ->
            left.revision() >= right.revision() ? left : right
    ));

System.out.println(latest.get("X").revision()); // 3
```

**Điều kiện tiên quyết:** nếu hai bản ghi có cùng `revision` nhưng nội dung khác, quy tắc chọn trên dùng một tie-break phụ thuộc thứ tự merge. Khi sự khác biệt đó có ý nghĩa, cần **quy tắc hòa rõ ràng**, ví dụ so thêm ID phiên bản duy nhất hoặc dùng một bộ so sánh tổng có thể quyết định nhất quán.

### 14.1. Khóa trùng và lỗi ở collector Map

`Collectors.toMap(keyMapper,valueMapper)` không có merge function sẽ ném ngoại lệ khi có khóa trùng theo hợp đồng. `toConcurrentMap` với overload không có merge function cũng cần xử lý trường hợp khóa trùng. Nếu hợp đồng nghiệp vụ cho phép nhiều phần tử trên một khóa, hãy chọn rõ:

- Lấy một phần tử theo **tiêu chí ổn định**.
- Gộp số liệu bằng phép kết hợp phù hợp.
- Gom các phần tử thành danh sách/tập theo nhóm.
- Từ chối khóa trùng như một lỗi dữ liệu.

Không nên chọn ngẫu nhiên một phép merge chỉ để tránh ngoại lệ; lựa chọn ấy là **một quyết định nghiệp vụ**.

## 15. Khi Collector được tổ hợp, đặc tính nào được giữ?

Java cung cấp nhiều collector bậc cao như `mapping`, `filtering`, `collectingAndThen`, `groupingBy` và `groupingByConcurrent`. Chúng nhận **downstream collector** và thay đổi cách phần tử được chuyển/nhóm.

### 15.1. `mapping` biến phần tử trước khi tích lũy

```java
import java.util.List;
import java.util.Set;
import java.util.stream.Collector;
import java.util.stream.Collectors;

Collector<String, ?, Set<Integer>> lengthSet =
    Collectors.mapping(String::length, Collectors.toSet());

Set<Integer> lengths = List.of("An", "Bình", "Chi")
    .stream()
    .collect(lengthSet);

System.out.println(lengths.equals(Set.of(2, 3, 4))); // true
```

`mapping` áp dụng `String::length` cho từng phần tử rồi chuyển kết quả vào downstream `toSet`. Collector tổng hợp trong trường hợp này giữ các đặc tính thích hợp từ downstream: **`UNORDERED` và `IDENTITY_FINISH`**, không thêm `CONCURRENT`.

**Lưu ý:** `mapping` chỉ chuyển dữ liệu, không tự làm callback thuần khiết. Nếu mapper sửa trạng thái dùng chung, điều đó vẫn có thể phá ngữ nghĩa mong đợi của quá trình thu gom.

### 15.2. `collectingAndThen` loại `IDENTITY_FINISH`

```java
import java.util.List;
import java.util.Set;
import java.util.stream.Collector;
import java.util.stream.Collectors;

Collector<String, ?, Set<String>> frozenSet =
    Collectors.collectingAndThen(
        Collectors.toSet(),
        Set::copyOf
    );

System.out.println(
    frozenSet.characteristics().contains(
        Collector.Characteristics.IDENTITY_FINISH
    )
); // false

System.out.println(
    frozenSet.characteristics().contains(
        Collector.Characteristics.UNORDERED
    )
); // true
```

Thêm finisher làm kết quả `R` khác **hành vi** so với bộ chứa `A`, nên cần bỏ `IDENTITY_FINISH`. Nhưng việc tạo tập không cho sửa **không làm thay đổi ý nghĩa không phụ thuộc thứ tự**.

### 15.3. `groupingByConcurrent` không tự đồng nghĩa downstream concurrent

Với `groupingByConcurrent(keyMapper, downstream)`, collector bên ngoài có cơ chế điều phối thread-safe và bảo toàn kết quả theo downstream, nhưng **không thể suy ra** mọi accumulator của downstream đều an toàn khi được gọi từ nhiều luồng trên cùng object mà không đồng bộ.

Ví dụ downstream `toList` không phải concurrent, nhưng grouping collector vẫn có thể hoạt động đúng nhờ implementation điều phối cập nhật theo từng nhóm. Tuy nhiên List kết quả **không tự trở thành thread-safe**.

Hãy đọc `characteristics()` của **Collector tổng hợp cuối cùng**, đồng thời xem cả hợp đồng của từng tầng, thay vì suy từ một đặc tính ở giữa pipeline.

## 16. Bài toán thực tế: thống kê từ khóa theo số lần xuất hiện

Một hệ thống nội bộ nhận các từ đã được chuẩn hóa từ các thông điệp. Mục tiêu là trả số lần xuất hiện của mỗi từ, **không yêu cầu thứ tự xuất hiện**.

### 16.1. Lõi biến đổi không phụ thuộc nguồn

```java
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Function;
import java.util.stream.Collectors;

final class WordStatistics {
    private WordStatistics() {}

    static ConcurrentMap<String, Long> count(
        List<String> rawWords
    ) {
        return rawWords.parallelStream()
            .map(word -> word.strip().toLowerCase(Locale.ROOT))
            .filter(word -> !word.isEmpty())
            .collect(Collectors.toConcurrentMap(
                Function.identity(),
                word -> 1L,
                Long::sum
            ));
    }
}
```

Với dữ liệu:

```java
import java.util.List;

var counts = WordStatistics.count(
    List.of(" Java ", "fp", "JAVA", " Stream ", "fp", " ")
);

System.out.println(counts.get("java"));   // 2
System.out.println(counts.get("fp"));     // 2
System.out.println(counts.get("stream")); // 1
System.out.println(counts.size());        // 3
```

Phân tích pipeline:

1. **Nguồn** là `List<String>` đã được cung cấp; hàm không biết database, HTTP hay file.
2. `map` chuẩn hóa chuỗi theo một quy tắc cố định.
3. `filter` bỏ chuỗi rỗng **theo hợp đồng ví dụ** (không phải nuốt lỗi mạng).
4. `toConcurrentMap` tạo bộ đếm theo từ, gộp khóa trùng bằng phép cộng.
5. Vì ý nghĩa kết quả chỉ phụ thuộc **số lần xuất hiện**, thứ tự đầu vào không quan trọng.

Hàm này là một **phép biến đổi thuần khiết theo hợp đồng đầu vào** ở mức hành vi quan sát được, miễn là các chuỗi đầu vào hợp lệ, không `null`, không có trạng thái nguồn bị sửa và phép cộng không vượt miền. Nó dùng mutation **nội bộ** của Collector nhưng không sửa danh sách nguồn.

**Không đồng nhất thuần khiết với việc sử dụng một object immutable làm output.** `ConcurrentMap` được trả ra là mutable; bên gọi có thể sửa nó sau đó. Nếu hệ thống muốn trả một kết quả không cho sửa để bảo vệ ranh giới phần lõi:

```java
import java.util.Map;

Map<String, Long> snapshot = Map.copyOf(counts);
```

`Map.copyOf` cho một map không cho sửa theo API và giữ các giá trị `String`/`Long` bất biến. Ở một thiết kế khác, có thể đặt phép đóng băng vào `collectingAndThen` hoặc một finisher tùy chỉnh; khi ấy cần xét lại `IDENTITY_FINISH`.

### 16.2. Khi số khóa ít, concurrent map có thể tranh chấp

Nếu một triệu thông điệp đều chứa từ `"java"`, nhiều luồng có thể cùng gộp **một khóa**. Phép tính vẫn đúng theo hợp đồng của merge function, nhưng không nhất thiết hiệu quả; có thể có contention.

Cân nhắc các lựa chọn:

- **Stream tuần tự:** đơn giản, đôi khi nhanh hơn khi dữ liệu vừa/nhỏ.
- **`groupingBy` với `counting`:** đọc rõ mục đích, không cần công bố concurrent reduction.
- **`groupingByConcurrent`/`toConcurrentMap`:** đáng cân nhắc khi workload, nguồn và số khóa phù hợp.
- **Chia lô rồi gộp:** hữu ích ở hệ thống lớn khi có kiểm soát tài nguyên và cách xử lý lỗi rõ.

Không chọn chỉ theo số lượng hằng `CONCURRENT` trong characteristics. Cần đo throughput, số lần cấp phát, contention và tính đúng của dữ liệu thực.

## 17. Kiểm thử các đặc tính và luật của Collector

Để kiểm tra một Collector tùy chỉnh, không chỉ chạy thử một danh sách nhỏ bằng `stream()`. Cần xác minh **kết quả**, **đặc tính công bố** và **các tình huống phân mảnh/đồng thời**.

### 17.1. Kiểm tra đặc tính được công bố

```java
import java.util.stream.Collector;

var collector = ConcurrentTagCollectors.toConcurrentSet();
var characteristics = collector.characteristics();

if (!characteristics.contains(
    Collector.Characteristics.CONCURRENT
)) {
    throw new AssertionError("Must support concurrent accumulation");
}

if (!characteristics.contains(
    Collector.Characteristics.UNORDERED
)) {
    throw new AssertionError("Set result must be unordered");
}

if (!characteristics.contains(
    Collector.Characteristics.IDENTITY_FINISH
)) {
    throw new AssertionError("Must use identity finisher");
}
```

Phép kiểm tra này xác nhận **lời hứa mà Collector đưa ra**; nó **chưa chứng minh** lời hứa ấy đúng. Muốn kiểm tra mức độ an toàn, cần các test hành vi và xem xét cấu trúc dữ liệu.

### 17.2. So sánh kết quả tuần tự và song song

```java
import java.util.List;
import java.util.Set;
import java.util.stream.IntStream;

List<String> words = IntStream.range(0, 50_000)
    .mapToObj(index -> "tag-" + (index % 101))
    .toList();

Set<String> sequential = words.stream()
    .collect(ConcurrentTagCollectors.toConcurrentSet());

Set<String> parallel = words.parallelStream()
    .collect(ConcurrentTagCollectors.toConcurrentSet());

if (!parallel.equals(sequential) || parallel.size() != 101) {
    throw new AssertionError("Different results between reductions");
}
```

Ở Collector `UNORDERED`, so sánh `Set.equals` phù hợp hơn so sánh chuỗi `toString`. Kích thước `101` thể hiện đúng số mã `tag-0` đến `tag-100`.

**Giới hạn kiểm thử:** một test parallel thành công không chứng minh tuyệt đối không có race condition trên mọi lịch chạy. Cần dựa vào bảo đảm thread-safety của cấu trúc dữ liệu, hợp đồng accumulator và có thể dùng công cụ kiểm thử đồng thời phù hợp khi cần.

### 17.3. Kiểm tra identity và combiner với các bộ chứa riêng

```java
import java.util.Set;
import java.util.stream.Collector;

Collector<String, Set<String>, Set<String>> c =
    ConcurrentTagCollectors.toConcurrentSet();

Set<String> left = c.supplier().get();
c.accumulator().accept(left, "A");
c.accumulator().accept(left, "B");

Set<String> empty = c.supplier().get();
Set<String> combined = c.combiner().apply(left, empty);

if (!combined.equals(Set.of("A", "B"))) {
    throw new AssertionError("Combiner identity failed");
}
```

Một kiểm thử tương tự có thể tích lũy `A,B` vào `left`, `C,D` vào `right`, rồi so sánh phép gộp với kết quả xử lý liên tục cả bốn phần tử. Quan trọng là **so sánh theo nghĩa của kết quả**, không buộc bộ chứa nhận được sau `combiner` phải có cùng tham chiếu ban đầu.

### 17.4. Ma trận tình huống

| Trường hợp | Điều cần kiểm tra |
| --- | --- |
| Stream rỗng | Supplier + finisher cho kết quả rỗng đúng hợp đồng |
| Một phần tử | Accumulator thêm đúng một lần về mặt kết quả |
| Nhiều phần tử trùng | Set bỏ trùng hoặc Map dùng merge đúng |
| Phân mảnh thành nhiều bộ chứa | Combiner cho kết quả tương đương |
| Nguồn có thứ tự | Collector ordered giữ ngữ nghĩa thứ tự |
| Nguồn được phép unordered | Collector UNORDERED không phụ thuộc thứ tự đầu vào |
| Parallel stream | Kết quả logic khớp tuần tự |
| Nhiều khóa trùng trong concurrent map | Gộp đúng, không lấy “bản ghi cuối” tùy ý |
| Giá trị `null` | Từ chối hoặc xử lý theo hợp đồng, không âm thầm làm sai dữ liệu |
| Collector có finisher | Không công bố IDENTITY_FINISH nếu finisher cần thiết |
| Kết quả mutable sau collect | Không mặc định thread-safe hoặc immutable |

## 18. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “`IDENTITY_FINISH` nghĩa là collector không dùng mutation.” | Nó chỉ nói có thể dùng trực tiếp bộ tích lũy làm kết quả; accumulator có thể mutable. |
| “`IDENTITY_FINISH` nghĩa là kết quả immutable.” | Kết quả có thể là `ArrayList` mutable; không có cam kết bất biến. |
| “`A` và `R` cùng tên kiểu thì luôn được đánh dấu IDENTITY_FINISH.” | Không, finisher có thể thực hiện copy/chuẩn hóa/đóng băng dù kiểu Java vẫn giống nhau. |
| “`collectingAndThen` giữ nguyên IDENTITY_FINISH.” | Nó thêm finisher và không công bố IDENTITY_FINISH. |
| “`UNORDERED` bắt runtime phải đảo thứ tự phần tử.” | Nó chỉ công bố kết quả không phụ thuộc encounter order. |
| “Có `UNORDERED` thì tất cả kết quả đều giống HashSet.” | Ý nghĩa kết quả có thể là set, map đếm hoặc kiểu khác; phải đọc Collector cụ thể. |
| “`Stream.unordered()` làm mọi Collector đồng thời.” | Nó nới yêu cầu thứ tự của Stream, không sửa hợp đồng accumulator. |
| “`CONCURRENT` tự gọi thêm thread.” | Nó cho phép một số chiến lược thu gom; độ song song còn phụ thuộc pipeline/runtime. |
| “Parallel stream chỉ dùng được Collector concurrent.” | Collector không concurrent vẫn có thể dùng nhiều bộ chứa riêng rồi combiner. |
| “`CONCURRENT` nghĩa là mọi List trong kết quả đều thread-safe.” | Chỉ áp dụng cam kết tích lũy của Collector; các value bên trong map có hợp đồng riêng. |
| “`ConcurrentHashMap` khiến mọi cập nhật đối tượng con đều thread-safe.” | Value mutable như `ArrayList` vẫn cần cơ chế bảo vệ riêng. |
| “Nếu parallel đúng một lần thì custom collector chắc chắn đúng.” | Race condition và vi phạm luật có thể chỉ xuất hiện ở lịch chạy khác. |
| “Có CONCURRENT nên combiner không cần làm việc.” | Combiner vẫn phải đúng hợp đồng Collector. |
| “`UNORDERED` phù hợp khi muốn giữ bản ghi cuối theo thứ tự nguồn.” | Thứ tự chọn có thể thay đổi khi concurrent reduction; cần quy tắc chọn ổn định. |
| “Collectors.toList và Stream.toList có cùng hợp đồng.” | `Stream.toList()` không cho sửa; `Collectors.toList()` không cam kết tính mutable/implementation. |
| “Concurrent reduction luôn nhanh hơn.” | Contention, kích thước dữ liệu và chi phí thực thi có thể khiến nó chậm hơn. |
| “Collector không có IDENTITY_FINISH là collector lỗi.” | Nhiều collector đúng cần finisher để tạo `String`, `Long` hoặc bản sao không cho sửa. |

## 19. Bài tập thực hành có đáp án

### Bài 1 — đọc bộ ba đặc tính

Hãy cho biết những đặc tính nào xuất hiện trong:

```java
Collectors.toList();
Collectors.toSet();
Collectors.joining(",");
```

**Đáp án:** `toList()` có `IDENTITY_FINISH`; `toSet()` có `IDENTITY_FINISH` và `UNORDERED`; `joining(",")` không có ba đặc tính trên theo hợp đồng Java 17.

### Bài 2 — tại sao `collectingAndThen` bỏ identity finisher?

```java
var c = Collectors.collectingAndThen(
    Collectors.toList(),
    List::copyOf
);
```

**Đáp án:** `List.copyOf` là bước cuối bắt buộc để tạo danh sách không cho sửa, có thể kiểm tra phần tử `null` và thay đổi bản chất kết quả. Runtime không được tùy tiện bỏ finisher. Dù kiểu accumulator và result đều có thể là `List<T>`, collector không có `IDENTITY_FINISH`.

### Bài 3 — Collector concurrent có bắt buộc dùng parallel stream?

```java
List<String> words = List.of("a", "b", "a");
var result = words.stream()
    .collect(Collectors.toConcurrentMap(
        Function.identity(),
        word -> 1,
        Integer::sum
    ));
```

**Đáp án:** không. Collector `CONCURRENT` vẫn thu gom đúng trên Stream tuần tự. Đặc tính chỉ cho phép concurrent accumulation khi điều kiện đánh giá và thứ tự phù hợp, không bật parallel thay ứng dụng.

### Bài 4 — có thể collect song song bằng `toList` không?

```java
List<Integer> result = List.of(1, 2, 3, 4)
    .parallelStream()
    .collect(Collectors.toList());
```

**Đáp án:** có. `toList()` không có `CONCURRENT`, nên runtime có thể dùng nhiều danh sách riêng rồi gộp theo combiner; việc các luồng không đồng thời cùng gọi `add` lên một danh sách `ArrayList` là cách tránh race mà không cần đánh dấu CONCURRENT.

### Bài 5 — tìm lỗi trong khai báo custom collector

```java
Collector<String, List<String>, List<String>> c = Collector.of(
    ArrayList::new,
    List::add,
    (a, b) -> { a.addAll(b); return a; },
    Collector.Characteristics.CONCURRENT,
    Collector.Characteristics.UNORDERED
);
```

**Đáp án:** `ArrayList` không thread-safe khi các luồng cùng gọi `add` trên một bộ chứa; `CONCURRENT` là khai báo sai. Nếu kết quả là danh sách cần giữ thứ tự nguồn, `UNORDERED` cũng sai ngữ nghĩa. Dùng `Collectors.toList()` hoặc thiết kế lại kết quả/bộ chứa đúng hợp đồng.

### Bài 6 — khi nào dùng được concurrent reduction trên một bộ chứa?

Một pipeline `parallelStream()` có encounter order và một Collector mang `CONCURRENT` nhưng **không** `UNORDERED`. Runtime có thể tự động bỏ thứ tự để tích lũy đồng thời trên một bộ chứa duy nhất không?

**Đáp án:** không được tự bỏ cam kết thứ tự chỉ dựa vào `CONCURRENT`. Mô hình concurrent reduction chung cần **Collector UNORDERED hoặc Stream không có encounter order**. Nếu ứng dụng gọi `unordered()` trên Stream và nghiệp vụ chấp nhận bỏ thứ tự, điều kiện liên quan tới thứ tự có thể được thỏa.

### Bài 7 — tại sao `groupingByConcurrent` có thể trả List không thread-safe?

```java
var grouped = events.parallelStream()
    .collect(Collectors.groupingByConcurrent(Event::category));
```

**Đáp án:** Collector bên ngoài đảm bảo cách thu gom theo nhóm theo hợp đồng của nó, có thể đồng bộ khi downstream không concurrent. Nhưng giá trị `List<Event>` trong `ConcurrentMap` là các object có hợp đồng riêng; sau collect không được mặc định sửa chúng đồng thời mà không đồng bộ.

### Bài 8 — sửa lỗi `IDENTITY_FINISH`

```java
Collector<String, StringBuilder, String> bad = Collector.of(
    StringBuilder::new,
    StringBuilder::append,
    (a, b) -> a.append(b),
    StringBuilder::toString,
    Collector.Characteristics.IDENTITY_FINISH
);
```

**Đáp án:** xóa `Collector.Characteristics.IDENTITY_FINISH` khỏi overload có finisher; `StringBuilder::toString` phải chạy để tạo `String`. Nếu muốn một collector ghép văn bản đã được JDK kiểm chứng, dùng `Collectors.joining()` với cấu hình phân cách phù hợp.

### Bài 9 — kết quả có cần encounter order?

Hai yêu cầu:

1. Trả tập SKU duy nhất.
2. Trả danh sách SKU theo đúng thứ tự người dùng đã chọn.

Khi nào `UNORDERED` hợp lý?

**Đáp án:** (1) nếu nghiệp vụ chỉ quan tâm thành viên của tập; (2) không, vì thứ tự chọn là một phần dữ liệu cần giữ. Có thể dùng `Collectors.toSet` cho (1) và một collector danh sách giữ thứ tự cho (2).

### Bài 10 — quy tắc lấy bản ghi mới nhất

```java
ConcurrentMap<String, Version> result = versions.parallelStream()
    .collect(Collectors.toConcurrentMap(
        Version::id,
        Function.identity(),
        (left, right) -> right
    ));
```

**Câu hỏi:** cách này có đảm bảo chọn `revision` lớn nhất không?

**Đáp án:** không. Nó chỉ giữ đối tượng “right” trong một lần gộp, không phải bản ghi có revision lớn nhất. Hãy định nghĩa merge theo trường revision và tie-break có nghĩa khi các revision bằng nhau.

### Bài 11 — thiết kế Collector trả Set không cho sửa

Ta có một bộ chứa concurrent-safe `Set<String>`. Muốn sau khi thu gom trả `Set<String>` **không cho sửa**, có thể giữ `CONCURRENT` và `UNORDERED` không? Có được giữ `IDENTITY_FINISH` không?

**Đáp án:** có thể giữ `CONCURRENT` và `UNORDERED` nếu accumulator/set trung gian thực sự an toàn và kết quả độc lập với thứ tự. Nhưng cần finisher như `Set.copyOf` nên **không** được công bố `IDENTITY_FINISH`. Tham khảo `FrozenTagCollectors.toFrozenSet()`.

### Bài 12 — thống kê và kiểm thử

Cho:

```java
List<String> words =
    List.of(" Java ", "java", "FP", "fp", "Stream");
```

Hãy chuẩn hóa bằng `strip`/`toLowerCase(Locale.ROOT)` rồi đếm mỗi từ bằng `toConcurrentMap` và kiểm thử kết quả theo khóa.

**Đáp án gợi ý:**

```java
var counts = words.parallelStream()
    .map(word -> word.strip().toLowerCase(java.util.Locale.ROOT))
    .collect(Collectors.toConcurrentMap(
        Function.identity(),
        word -> 1L,
        Long::sum
    ));

if (counts.get("java") != 2L ||
    counts.get("fp") != 2L ||
    counts.get("stream") != 1L) {
    throw new AssertionError("Wrong word counts");
}
```

Không so sánh `counts.toString()` theo thứ tự các khóa vì collector không cam kết encounter order của kết quả map. Trong dự án thật, nên xác thực `null` và miền dữ liệu trước khi chuẩn hóa.

## 20. Checklist khi dùng hoặc tự viết Collector

1. **Đọc đúng kiểu `T,A,R`.** Bộ chứa trung gian là gì, kết quả cuối là gì và chúng có thể khác nhau ở đâu?
2. **Xác định kết quả nghiệp vụ.** Cần danh sách có thứ tự, tập không trùng, map đếm hay một giá trị tính toán?
3. **Chọn supplier đúng.** Nó có tạo ra bộ chứa ở trạng thái rỗng hợp lệ, độc lập với những bộ chứa khác không?
4. **Viết accumulator theo contract.** Nó thêm một phần tử vào bộ chứa thế nào và có tác dụng phụ nào ngoài bộ chứa không?
5. **Kiểm tra combiner.** Gộp hai phần có tương đương với xử lý cả nguồn không? Bộ chứa rỗng có làm thay đổi kết quả không?
6. **Xác định finisher.** Nếu cần chuyển sang `String`, `Long` hoặc danh sách không cho sửa thì không được đánh dấu `IDENTITY_FINISH` sai.
7. **Chỉ dùng `IDENTITY_FINISH` khi hợp lệ.** Đừng suy từ việc kiểu Java của `A`/`R` cùng tên mà bỏ qua hành vi finisher.
8. **Chỉ dùng `UNORDERED` khi thứ tự không có ý nghĩa.** Kiểm tra kỹ các phép ghép chuỗi, danh sách theo thời gian, “đầu tiên” và “cuối cùng”.
9. **Không nhầm `Stream.unordered()` với `Collector.UNORDERED`.** Hai API quản lý các cam kết khác nhau.
10. **Chỉ dùng `CONCURRENT` khi shared accumulator thật sự an toàn.** Xem cả các object được lưu bên trong `Map`, không chỉ loại collection bên ngoài.
11. **Phân biệt parallel với concurrent reduction.** Parallel collector không-concurrent vẫn hợp lệ nhờ các bộ chứa riêng và combiner.
12. **Không bỏ qua điều kiện encounter order.** Shared concurrent reduction trên parallel stream cần collector UNORDERED hoặc Stream không có thứ tự.
13. **Không biến merge thành lựa chọn ngẫu nhiên.** Với khóa trùng, định nghĩa phép gộp theo nghiệp vụ, nhất là khi cần chọn bản ghi mới nhất.
14. **Kiểm tra số học và dữ liệu sai.** Chú ý overflow, `double` non-associativity, `null`, key trùng, dữ liệu thiếu và lỗi từ mapper.
15. **Không nhầm kết quả concurrent với kết quả immutable.** Quyền sửa an toàn sau collect có hợp đồng riêng.
16. **Kiểm tra đặc tính collector tổ hợp.** `mapping`, `collectingAndThen` và `groupingByConcurrent` có thể giữ/bỏ đặc tính khác nhau.
17. **Kiểm thử cả tuần tự và song song.** Dùng equality phù hợp cho ordered/unordered; thử nguồn rỗng, trùng khóa, chia nhóm và trường hợp biên.
18. **Không tối ưu bằng suy đoán.** Benchmark trên dữ liệu đại diện, đo contention và overhead; tên `CONCURRENT` không phải chứng nhận nhanh hơn.
19. **Giữ ranh giới hiệu ứng rõ ràng.** Collector có thể dùng mutation nội bộ, nhưng callback không nên bí mật ghi I/O hay sửa nguồn gây phụ thuộc lịch thực thi.
20. **Ưu tiên thư viện chuẩn khi đã đúng nhu cầu.** `toList`, `toSet`, `groupingBy`, `groupingByConcurrent` và `toConcurrentMap` thường dễ đọc, dễ bảo trì hơn một Collector tự viết không cần thiết.

**Kết luận:** Ba đặc tính `IDENTITY_FINISH`, `UNORDERED` và `CONCURRENT` là những lời hứa về **cách bộ chứa được hoàn tất, ý nghĩa của thứ tự và khả năng tích lũy đồng thời**. Chúng giúp Java Stream lựa chọn chiến lược giảm hợp lệ, nhưng không tự bảo đảm tính bất biến sâu, tính thuần khiết, đồng bộ toàn hệ thống hay hiệu năng. Hiểu đúng `Collector<T,A,R>` và luật gộp dữ liệu sẽ giúp bạn vừa **thiết kế kết quả đúng nghiệp vụ**, vừa tận dụng xử lý song song mà không vi phạm hợp đồng của chương trình.
