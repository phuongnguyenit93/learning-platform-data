# Hành vi với null và giới hạn khi đối chiếu các quy luật hàm

Trong Java, `Optional<T>` biểu diễn **một giá trị kiểu `T` có thể hiện diện hoặc vắng mặt**. Cấu trúc này khuyến khích người viết xử lý trường hợp thiếu dữ liệu bằng `map`, `flatMap`, `filter` và các phép kết hợp thay vì rải điều kiện `null` khắp chương trình. Tuy nhiên, Java vẫn là ngôn ngữ cho phép tham chiếu `null`, và các phương thức của `Optional` **không xử lý `null` theo cùng một cách**. Điều đó ảnh hưởng trực tiếp đến việc so sánh `Optional` với những khái niệm đại số của lập trình hàm như **Functor** và **Monad**.

Đây là bài học thuộc chương **Optional** của module **`FUNCTIONAL_PROGRAMMING`**. Chúng ta dùng `Optional` để luyện tư duy hàm thuần, hợp thành, suy luận về nhánh vắng mặt và tách dữ liệu thiếu khỏi lỗi thực thi; đồng thời nhìn rõ giới hạn khi đối chiếu các quy luật lý thuyết với API Java có `null`, ngoại lệ và tác dụng phụ.

Sau bài học, bạn có thể:

- Nêu chính xác hành vi của `of`, `ofNullable`, `map`, `flatMap`, `filter`, `or` và các phương thức cung cấp giá trị dự phòng khi gặp `null`.
- Chỉ ra vì sao một callback **trả `null`** khác với việc truyền vào một **callback có tham chiếu là `null`**.
- Giải thích và thử nghiệm hai quy luật Functor: **identity** và **composition**, kể cả một phản ví dụ thực tế của `Optional.map`.
- Hiểu điều kiện để ba quy luật Monad của `flatMap` có ý nghĩa và nhận ra trường hợp mapper trả `null` vi phạm hợp đồng.
- Xây dựng pipeline xử lý dữ liệu thiếu mà không âm thầm nuốt lỗi hoặc biến trạng thái không hợp lệ thành “không tìm thấy”.
- Chọn cách thiết kế API và kiểm thử phù hợp khi tích hợp hệ thống Java cũ có trả về `null`.

## 1. Optional mô hình hóa sự vắng mặt, không phải mọi lỗi

Một phương thức tìm khách hàng có thể có kết quả hoặc không có kết quả. Với API kiểu cũ:

```java
Customer findById(String id); // Có thể trả null nếu không tìm thấy.
```

Bên gọi phải biết quy ước không được thể hiện đầy đủ qua kiểu trả về:

```java
Customer customer = repository.findById("C1");

if (customer != null) {
    System.out.println(customer.name());
}
```

Với `Optional`:

```java
Optional<Customer> findById(String id);
```

Bên gọi thấy ngay trong chữ ký rằng **không tìm thấy là một khả năng bình thường**:

```java
repository.findById("C1")
        .map(Customer::name)
        .ifPresent(System.out::println);
```

Trong mã thực tế, `Customer` và `repository` là các kiểu/giá trị do ứng dụng định nghĩa. Ý nghĩa ở đây là `map` chỉ chạy khi có khách hàng; `ifPresent` chỉ in khi có tên.

Nhưng cần phân biệt ba trường hợp:

| Tình huống | Cách biểu diễn thường phù hợp | Ví dụ |
| --- | --- | --- |
| **Thiếu dữ liệu hợp lệ** | `Optional.empty()` | Không tìm thấy khách hàng theo ID |
| **Có dữ liệu hợp lệ** | `Optional.of(value)` | Tìm thấy khách hàng |
| **Lỗi hoặc vi phạm hợp đồng** | Ngoại lệ có chủ đích hoặc kiểu kết quả mang lỗi | Kết nối DB thất bại, dữ liệu sai định dạng nghiêm trọng |

`Optional.empty()` không chứa thông tin **vì sao** giá trị vắng mặt. Vì vậy, không nên biến mọi lỗi I/O, parse hoặc vi phạm bất biến thành `empty()` rồi coi chúng như nhau. Nếu nghiệp vụ cần phân biệt nhiều loại lỗi, có thể dùng một kiểu `Result`/`Either` do ứng dụng hoặc thư viện định nghĩa, hoặc chiến lược ngoại lệ rõ ràng.

## 2. Hai trạng thái của Optional và ranh giới null

`Optional<T>` có hai trạng thái khái niệm:

```text
Optional<T>
    ├── Có giá trị: Optional.of(value), value != null
    └── Vắng mặt: Optional.empty()
```

`Optional` **không có trạng thái “có mặt và chứa null”**. Khi cần chuyển một giá trị Java có khả năng là `null` sang `Optional`, ta chọn cách xây dựng phù hợp:

```java
import java.util.Optional;

Optional<String> present = Optional.of("Java");
Optional<String> missing = Optional.empty();
Optional<String> fromNullable = Optional.ofNullable(null);

System.out.println(present);      // Optional[Java]
System.out.println(missing);      // Optional.empty
System.out.println(fromNullable); // Optional.empty
```

Điểm khác biệt quan trọng:

```java
// Ném NullPointerException ngay lập tức:
// Optional<String> broken = Optional.of(null);

// Hợp lệ, biểu diễn giá trị thiếu:
Optional<String> safe = Optional.ofNullable(null);
```

- `Optional.of(value)` khẳng định **giá trị phải khác null**. Nếu sai, nó ném `NullPointerException`.
- `Optional.ofNullable(value)` chuyển `null` thành `Optional.empty()`; nếu khác null thì tạo Optional chứa giá trị.
- `Optional.empty()` mô tả vắng mặt một cách tường minh.

`ofNullable` hữu ích tại **ranh giới** giữa mã cũ và mã mới; nhưng dùng nó ở mọi nơi có thể che đi một lỗi hợp đồng. Nếu một trường bắt buộc phải có giá trị, `Optional.of` hoặc bước validate tường minh có thể giúp phát hiện dữ liệu sai sớm hơn.

### 2.1. Chính tham chiếu Optional cũng có thể là null

Java không ngăn lập trình viên viết:

```java
Optional<String> invalidResult = null;

// Gọi bất kỳ instance method nào trên invalidResult sẽ ném:
// invalidResult.map(String::toUpperCase);
```

Đây là **vi phạm hợp đồng API**, không phải trạng thái thứ ba hợp lệ của `Optional`. Nên quy ước: **phương thức được khai báo trả `Optional<T>` phải luôn trả một đối tượng Optional không null**, dù là `Optional.empty()`.

Đừng chữa một API cố ý trả Optional nhưng đôi khi trả `null` bằng cách tự động chấp nhận `Optional.ofNullable(optionalValue)` ở mọi nơi; thao tác đó tạo `Optional<Optional<T>>` hoặc gộp lỗi hợp đồng thành vắng mặt. Hãy sửa hoặc thích ứng nguồn dữ liệu ở ranh giới rõ ràng.

## 3. Bảng hành vi với null cần thuộc

Các phương thức sau không đối xử giống nhau với `null`:

| Biểu thức | Kết quả/hành vi | Ý nghĩa |
| --- | --- | --- |
| `Optional.of(null)` | Ném `NullPointerException` | Không chấp nhận giá trị null |
| `Optional.ofNullable(null)` | `Optional.empty()` | Chuyển null thành thiếu dữ liệu |
| `Optional.of("A").map(x -> null)` | `Optional.empty()` | `map` chấp nhận **kết quả mapper null** và đổi thành empty |
| `Optional.empty().map(x -> null)` | `Optional.empty()` | Không chạy mapper vì không có giá trị |
| `Optional.of("A").flatMap(x -> null)` | Ném `NullPointerException` | `flatMap` yêu cầu mapper trả **Optional không null** |
| `Optional.empty().flatMap(x -> null)` | `Optional.empty()` | Mapper không được gọi khi đã empty |
| `Optional.of("A").filter(x -> false)` | `Optional.empty()` | Phần tử không qua điều kiện |
| `Optional.empty().map(null)` | Ném `NullPointerException` | Tham chiếu **mapper** null là bất hợp lệ |
| `Optional.empty().filter(null)` | Ném `NullPointerException` | Tham chiếu **predicate** null là bất hợp lệ |
| `Optional.empty().orElse(null)` | `null` | Có thể trả lại null ra bên ngoài Optional |
| `Optional.empty().orElseGet(() -> null)` | `null` | Supplier dự phòng có thể tạo null |
| `Optional.empty().or(() -> null)` | Ném `NullPointerException` | Supplier của `or` phải trả Optional không null |

**Phân biệt hai kiểu “null”:**

1. **Đối số hàm là null:** `map(null)` nghĩa là không có đối tượng `Function` để gọi, nên Java từ chối ngay, kể cả Optional đang rỗng.
2. **Hàm hợp lệ nhưng trả null:** `map(x -> null)` là một mapper tồn tại và được gọi khi Optional có giá trị; kết quả null được `map` chuyển thành empty.

Nếu không tách hai ý nghĩa, người học rất dễ nói sai rằng “`Optional.map` không bao giờ ném lỗi null” hoặc “`flatMap` luôn ném lỗi khi mapper có thể trả null”. Cả hai phát biểu đều thiếu điều kiện.

## 4. `map`: kết quả null được chuyển thành empty

`Optional.map` nhận một `Function<T, U>`, áp dụng lên giá trị hiện diện và trả `Optional<U>`. Về hành vi, nó tương tự:

```java
// Mô hình minh họa, không phải mã nguồn nguyên văn của JDK.
static <T, U> Optional<U> mapLikeOptional(
        Optional<T> source,
        java.util.function.Function<? super T, ? extends U> mapper
) {
    java.util.Objects.requireNonNull(mapper);
    if (source.isEmpty()) {
        return Optional.empty();
    }
    return Optional.ofNullable(mapper.apply(source.orElseThrow()));
}
```

Điểm quyết định là **`Optional.ofNullable(mapper.apply(...))`**. Vì thế:

```java
import java.util.Optional;

Optional<String> value = Optional.of(" A ");
Optional<String> cleaned = value.map(String::strip);

System.out.println(cleaned); // Optional[A]

Optional<String> lost = value.map(text -> null);
System.out.println(lost); // Optional.empty
```

Điều này có lợi khi phương thức được ánh xạ **có thể thiếu giá trị theo quy ước Java cũ**:

```java
record Customer(String id, String nickname) {}

Customer customer = new Customer("C1", null);

Optional<String> nickname = Optional.of(customer)
        .map(Customer::nickname);

System.out.println(nickname); // Optional.empty
```

Nhưng việc mapper trả `null` không để lại thông tin: ta không còn phân biệt được **nguồn Optional vốn đã empty** với **mapper có trả null do thiếu dữ liệu**. Nếu nullable nickname là hợp đồng có chủ đích thì điều này ổn; nếu nickname là trường bắt buộc thì pipeline vừa biến **dữ liệu lỗi** thành “không có tên”.

### 4.1. Đừng dùng map để che lỗi bất biến

Giả sử tất cả khách hàng hợp lệ phải có email:

```java
record Customer(String id, String email) {}

Optional<String> email = Optional.of(customer)
        .map(Customer::email)
        .map(String::strip);
```

Nếu `customer.email()` trả `null`, `map(Customer::email)` chuyển ngay thành empty; `String::strip` không chạy. Trường hợp này có thể giúp tránh `NullPointerException`, nhưng cũng có thể **che đi lỗi dữ liệu** nếu email là bắt buộc.

Với dữ liệu phải hợp lệ, tốt hơn nên validate khi tạo `Customer`:

```java
import java.util.Objects;

record ValidCustomer(String id, String email) {
    ValidCustomer {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(email, "email");
        if (email.isBlank()) {
            throw new IllegalArgumentException("Email must not be blank");
        }
    }
}
```

Khi các giá trị đầu vào đã thỏa bất biến, việc suy luận về `map` và các quy luật hàm sẽ rõ hơn nhiều.

## 5. `flatMap`: mapper phải trả Optional, không được trả null

`flatMap` giải quyết vấn đề hàm ánh xạ **đã trả một Optional**. Với `map`:

```java
import java.util.Optional;

Optional<String> text = Optional.of("FP");

Optional<Optional<Integer>> nested = text.map(
        value -> Optional.of(value.length())
);
```

Ta có `Optional<Optional<Integer>>` vì hàm biến đổi mỗi `String` thành `Optional<Integer>` và `map` lại bọc kết quả bằng một lớp Optional.

Với `flatMap`:

```java
Optional<Integer> flat = text.flatMap(
        value -> Optional.of(value.length())
);

System.out.println(flat); // Optional[2]
```

`flatMap` hợp thành các phép tính có thể vắng mặt mà **không tạo nhiều lớp Optional**.

Sự khác biệt với `map` rất rõ khi mapper trả null:

```java
Optional<String> some = Optional.of("A");

Optional<String> viaMap = some.map(value -> null);
System.out.println(viaMap); // Optional.empty

// Ném NullPointerException vì kết quả mapper không phải Optional:
// Optional<String> viaFlatMap = some.flatMap(value -> null);
```

Cách biểu diễn đúng một giá trị thiếu từ `flatMap` là **trả `Optional.empty()`**, không trả `null`:

```java
Optional<String> noResult = some.flatMap(
        value -> Optional.empty()
);

System.out.println(noResult); // Optional.empty
```

Nếu phải gọi API cũ có thể trả null, chuyển kết quả ở chính điểm tích hợp:

```java
String lookupLegacy(String code) {
    return null; // Ví dụ một API có thể thiếu kết quả.
}

Optional<String> resolved = some.flatMap(
        code -> Optional.ofNullable(lookupLegacy(code))
);
```

`Optional.ofNullable` trong lambda giải quyết **giá trị nullable của API cũ**; `flatMap` bên ngoài luôn nhận một đối tượng Optional hợp lệ.

### 5.1. Empty không gọi mapper

```java
Optional<String> missing = Optional.empty();

Optional<String> result = missing.flatMap(
        value -> null
);

System.out.println(result); // Optional.empty
```

Ở đây lambda **không được chạy**, nên không có ngoại lệ do lambda trả null. Nhưng điều đó không làm lambda trở thành một mapper tốt: chỉ cần nguồn chuyển sang có giá trị thì lỗi xuất hiện.

Cũng cần nhớ `flatMap(null)` — truyền tham chiếu mapper null — bị từ chối ngay cả khi nguồn đã empty. **Một callback không được gọi** khác với **một callback không hợp lệ**.

## 6. `filter`, `orElse`, `orElseGet` và `or` không giống nhau

### 6.1. `filter` kiểm tra giá trị, không tạo giá trị mới

`Optional.filter(Predicate<T>)` giữ nguyên giá trị nếu điều kiện đúng; nếu điều kiện sai thì tạo kết quả empty:

```java
Optional<String> code = Optional.of("AB12");

Optional<String> allowed = code
        .filter(value -> value.length() >= 4);

Optional<String> rejected = code
        .filter(value -> value.length() > 10);

System.out.println(allowed);  // Optional[AB12]
System.out.println(rejected); // Optional.empty
```

Nếu predicate hợp lệ nhưng ném ngoại lệ khi chạy, ngoại lệ đó được truyền ra; `filter` không tự biến nó thành empty. Nếu tham chiếu predicate là `null`, `filter(null)` ném `NullPointerException` ngay cả khi Optional không có giá trị.

Cần phân biệt ba trường hợp **empty ban đầu**, **filter không đạt** và **mapper trả null**: cả ba đều có thể cho ra `Optional.empty()`, nhưng nguyên nhân nghiệp vụ khác nhau. Khi cần biết nguyên nhân cụ thể, nên dùng kiểu dữ liệu thể hiện nguyên nhân chứ không chỉ một bit “có/không”.

### 6.2. `orElse` nhận giá trị dự phòng được đánh giá sẵn

```java
static String createDefault() {
    System.out.println("Build default");
    return "anonymous";
}

Optional<String> present = Optional.of("Lan");

String value = present.orElse(createDefault());

System.out.println(value); // Lan
```

Java **đánh giá đối số phương thức trước khi gọi `orElse`**, nên `createDefault()` vẫn chạy và in `Build default`, dù cuối cùng giá trị `Lan` được dùng.

`orElse` cũng có thể trả `null` nếu giá trị dự phòng là `null`:

```java
String fallback = Optional.<String>empty().orElse(null);
System.out.println(fallback == null); // true
```

Đây là trường hợp **null đi ra khỏi Optional**. Nếu mục tiêu của API là giữ dữ liệu thiếu trong kiểu tường minh, đừng tùy tiện dùng dự phòng null.

### 6.3. `orElseGet` gọi Supplier chỉ khi thiếu

```java
Optional<String> present = Optional.of("Lan");
Optional<String> absent = Optional.empty();

String a = present.orElseGet(() -> createDefault());
String b = absent.orElseGet(() -> createDefault());

// a = "Lan"; b = "anonymous".
// createDefault chỉ được gọi cho trường hợp absent.
```

`orElseGet` là lựa chọn phù hợp khi tính giá trị dự phòng tốn chi phí hoặc có hiệu ứng cần trì hoãn. Tuy nhiên, `Supplier.get()` **có thể trả null**, nên `orElseGet` không tự bảo đảm kết quả non-null.

### 6.4. `or` giữ kết quả trong Optional

Java 9+ có `Optional.or(Supplier<? extends Optional<? extends T>>)`, dùng khi muốn thử **nguồn khác nhưng vẫn trả Optional**:

```java
Optional<String> fromPrimary = Optional.empty();

Optional<String> resolved = fromPrimary.or(
        () -> Optional.of("from-backup")
);

System.out.println(resolved); // Optional[from-backup]
```

Supplier của `or` phải **trả đối tượng Optional không null** khi được gọi:

```java
// Ném NullPointerException vì Supplier trả null:
// Optional.empty().or(() -> null);
```

Khác với `orElseGet`, `or` không chuyển giá trị dự phòng trần thành `T` mà **giữ cấu trúc Optional**. Nó phù hợp với phép hợp thành các lượt tra cứu có thể thiếu dữ liệu.

## 7. Vì sao cần xét các quy luật Functor/Monad?

Trong lập trình hàm, **quy luật** giúp ta xác định khi nào hai cách viết có thể thay thế cho nhau **mà không đổi ý nghĩa**. Nếu luật đúng, ta có thể refactor hoặc hợp thành các bước một cách tự tin.

Với một cấu trúc kiểu Functor có phép `map`, hai luật kinh điển là:

1. **Identity:** ánh xạ bằng hàm đồng nhất không làm thay đổi giá trị chứa.
2. **Composition:** ánh xạ liên tiếp bằng `f` rồi `g` tương đương ánh xạ một lần bằng hợp thành `g ∘ f`.

Với một cấu trúc kiểu Monad có `flatMap`, ba luật là:

1. **Left identity:** đưa một giá trị vào ngữ cảnh rồi bind với `f` tương đương chạy `f` trên giá trị đó.
2. **Right identity:** bind một giá trị trong ngữ cảnh với hàm đưa giá trị trở lại ngữ cảnh không thay đổi ý nghĩa.
3. **Associativity:** cách đặt ngoặc khi bind các bước hợp lệ không thay đổi kết quả.

Những luật này không phải “tên phương thức giống nhau thì tự động đúng”. Ta phải xác định:

- Miền giá trị hợp lệ là gì?
- Hàm biến đổi có được trả `null` không?
- Callback có ném ngoại lệ hoặc gây tác dụng phụ không?
- “Hai kết quả bằng nhau” là theo **giá trị/quan sát**, không phải tham chiếu đối tượng `==`?

`Optional` là một **value-based class** trong Java. Khi so sánh hai kết quả Optional, dùng `equals`, không dựa vào object identity hoặc việc các đối tượng cụ thể có cùng tham chiếu.

## 8. Luật Functor identity: ánh xạ đồng nhất

Luật identity có dạng:

```text
map(id, m) = m

với id(x) = x
```

Trong Java:

```java
import java.util.Optional;
import java.util.function.Function;

Optional<String> present = Optional.of("Java");
Optional<String> missing = Optional.empty();

System.out.println(
        present.map(Function.identity()).equals(present)
); // true

System.out.println(
        missing.map(Function.identity()).equals(missing)
); // true
```

Vì Optional chỉ chứa giá trị **khác null** ở trạng thái present, `Function.identity()` trả lại đúng giá trị hợp lệ. Nếu empty, `map` không gọi hàm và giữ empty.

Khi thảo luận identity, ta coi hai Optional bằng nhau nếu cùng trạng thái và các giá trị chứa bằng nhau theo `equals`. Không cần khẳng định `present.map(Function.identity()) == present`; identity tham chiếu không phải hợp đồng của Optional.

## 9. Luật Functor composition: phản ví dụ từ map và null

Luật composition thường được viết:

```text
map(g, map(f, m)) = map(g ∘ f, m)

Trong Java:
m.map(f).map(g) ≡ m.map(f.andThen(g))
```

Với các hàm **thuần, tổng quát trên miền giá trị hợp lệ và không trả null**, hai cách thường tương đương.

Ví dụ tốt:

```java
import java.util.Locale;
import java.util.Optional;
import java.util.function.Function;

Function<String, String> trim = String::strip;
Function<String, String> upper =
        value -> value.toUpperCase(Locale.ROOT);

Optional<String> source = Optional.of("  java  ");

Optional<String> left = source.map(trim).map(upper);
Optional<String> right = source.map(trim.andThen(upper));

System.out.println(left);              // Optional[JAVA]
System.out.println(right);             // Optional[JAVA]
System.out.println(left.equals(right)); // true
```

Nhưng `Optional.map` của Java chuyển **kết quả mapper null** thành empty. Bởi vậy, với các hàm Java tùy ý, luật composition **không đúng vô điều kiện**.

### 9.1. Phản ví dụ có thể kiểm chứng

Chọn `f` trả `null`, và `g` **có xử lý null bằng cách tạo một giá trị khác null**:

```java
import java.util.Optional;
import java.util.function.Function;

Function<String, String> f = value -> null;

Function<String, String> g = value ->
        value == null ? "RECOVERED" : value.toUpperCase();

Optional<String> source = Optional.of("abc");

Optional<String> left = source.map(f).map(g);
Optional<String> right = source.map(f.andThen(g));

System.out.println(left);  // Optional.empty
System.out.println(right); // Optional[RECOVERED]

System.out.println(left.equals(right)); // false
```

**Diễn giải từng bước:**

- **Vế trái:** `source.map(f)` gọi `f("abc")` và nhận `null`; `Optional.map` chuyển nó thành `Optional.empty()`. Vì đã empty, `map(g)` **không gọi `g`**.
- **Vế phải:** `f.andThen(g)` là một `Function`. Khi gọi, nó tính `f("abc")` ra `null` rồi **vẫn chuyển `null` vào `g`**. `g(null)` trả `"RECOVERED"`. Chỉ sau đó `Optional.map` mới bọc kết quả thành `Optional[RECOVERED]`.

Sơ đồ:

```mermaid
flowchart TD
    A["Optional.of('abc')"] --> B["map(f)"]
    B --> C["f('abc') = null"]
    C --> D["Optional.empty()"]
    D --> E["map(g) bỏ qua g"]
    E --> F["Kết quả trái: empty"]
    A --> G["map(f.andThen(g))"]
    G --> H["f('abc') = null"]
    H --> I["g(null) = 'RECOVERED'"]
    I --> J["Kết quả phải: Optional[RECOVERED]"]
```

Đây là một **giới hạn rất cụ thể** khi đem luật Functor áp dụng cho `Optional.map` với những `Function` Java được phép trả null. Trong nhiều mô hình Functor lý thuyết, hàm `f : A → B` là hàm **toàn phần trên miền B hợp lệ**, trong đó `null` không được coi như giá trị `B` có thể lặng lẽ chuyển thành “vắng mặt”. Java cho phép những hàm như `f` ở trên, còn `Optional.map` tự diễn giải kết quả null như một hiệu ứng thiếu dữ liệu.

**Kết luận đúng mức:** Không phải “Optional không thể dùng kiểu Functor”, cũng không phải “Functor laws luôn đúng cho mọi lambda Java”. Các luật cho phép suy luận trong một **miền hàm và hợp đồng rõ ràng**, ví dụ các phép biến đổi thuần không trả null.

### 9.2. Vì sao không nên chỉ kiểm tra vài ví dụ rồi khẳng định luật đúng?

Nếu `g(null)` ném `NullPointerException`, vế phải có thể ném lỗi trong khi vế trái trả empty. Nếu `g(null)` trả null, cả hai vế có thể cùng empty dù `f` đã vi phạm yêu cầu non-null. Do đó một vài test pass **không chứng minh** tính tổng quát của quy luật.

Khi refactor `m.map(f).map(g)` thành `m.map(f.andThen(g))`, hãy xem liệu `f` có thể trả null không và `g` xử lý null thế nào. Đây là một **thay đổi ngữ nghĩa thực sự** chứ không phải chỉ thay đổi cú pháp.

## 10. Ba quy luật Monad và điều kiện hợp lệ của flatMap

`flatMap` nhận một hàm dạng:

```text
f : A → Optional<B>
```

Đối với cách dùng có thể suy luận theo quy luật Monad, `f` phải là một hàm **hợp lệ và nhất quán**: với mỗi đầu vào mà nó được gọi, nó trả một **Optional không null**, và nếu muốn phép thay thế giữ nguyên hành vi quan sát được, hàm nên thuần, không phụ thuộc tác dụng phụ và không có hành vi ngoại lệ bất thường.

Chọn hai hàm minh họa:

```java
import java.util.Optional;
import java.util.function.Function;

Function<String, Optional<Integer>> nonBlankLength =
        value -> value.isBlank()
                ? Optional.empty()
                : Optional.of(value.length());

Function<Integer, Optional<String>> positiveLabel =
        number -> number > 0
                ? Optional.of("length=" + number)
                : Optional.empty();
```

Hai hàm trên **không trả null Optional**. `nonBlankLength` biến chuỗi rỗng/trắng thành empty một cách có chủ đích; `positiveLabel` cũng có nhánh empty hợp lệ.

### 10.1. Left identity

Dạng luật:

```text
pure(a).flatMap(f) = f(a)
```

Với `a` không null, chọn `pure(a) = Optional.of(a)`:

```java
String value = "FP";

Optional<Integer> left =
        Optional.of(value).flatMap(nonBlankLength);

Optional<Integer> right =
        nonBlankLength.apply(value);

System.out.println(left);               // Optional[2]
System.out.println(left.equals(right)); // true
```

Đây là phép thay thế hợp lệ vì `nonBlankLength` **luôn trả Optional**, kể cả khi chọn nhánh empty.

Nếu viết `f = x -> null` rồi kỳ vọng một Optional hợp lệ ở vế phải, ta đã **ra ngoài miền hàm mà luật đang mô tả**: `Optional.of(value).flatMap(f)` ném `NullPointerException`, còn `f.apply(value)` trả tham chiếu `null` không phải một Optional hợp lệ.

### 10.2. Right identity

Dạng luật:

```text
m.flatMap(pure) = m
```

Trong Java, với các giá trị present khác null, có thể dùng `Optional::of` làm `pure`:

```java
Optional<String> some = Optional.of("FP");
Optional<String> none = Optional.empty();

System.out.println(
        some.flatMap(Optional::of).equals(some)
); // true

System.out.println(
        none.flatMap(Optional::of).equals(none)
); // true
```

`Optional::of` chỉ được áp dụng khi Optional chứa một giá trị khác null. Với empty, `flatMap` không gọi mapper.

### 10.3. Associativity

Dạng luật:

```text
m.flatMap(f).flatMap(g)
    =
m.flatMap(x -> f(x).flatMap(g))
```

Ví dụ:

```java
Optional<String> source = Optional.of("Java");

Optional<String> left = source
        .flatMap(nonBlankLength)
        .flatMap(positiveLabel);

Optional<String> right = source.flatMap(
        value -> nonBlankLength.apply(value)
                .flatMap(positiveLabel)
);

System.out.println(left);               // Optional[length=4]
System.out.println(left.equals(right)); // true
```

Hai cách nhóm vẫn cho cùng kết quả vì `f` và `g` đáp ứng hợp đồng trả Optional hợp lệ.

**Khi nào điều kiện này bị phá?**

- Một mapper `flatMap` trả tham chiếu `null` thay vì `Optional.empty()`.
- Một mapper dựa vào biến mutable hoặc đồng hồ khiến cùng đầu vào tạo kết quả khác nhau.
- Mapper thực hiện I/O/ghi log/ghi DB khiến việc nhóm hoặc tối ưu hóa có tác dụng quan sát được bên ngoài.
- Mapper ném ngoại lệ không được mô hình hóa; phép toán không còn là một phép biến đổi toàn phần trên miền đã giả định.

Với ngoại lệ hoặc tác dụng phụ, đôi khi hai biểu thức vẫn có cùng kết quả hoặc cùng ngoại lệ trong một trường hợp cụ thể. Nhưng **không được tự suy ra** rằng chúng có các tính chất đại số lý tưởng khi thay đổi ngữ cảnh, thứ tự gọi hoặc chiến lược thực thi.

### 10.4. Không nhầm map với flatMap trong phát biểu luật

`map` nhận `A → B` và có hành vi **null → empty**. `flatMap` nhận `A → Optional<B>` và **không chấp nhận null Optional**. Chính sự khác nhau ở hợp đồng mapper khiến các phản ví dụ về `map` không thể áp dụng máy móc cho mọi phép `flatMap`.

## 11. Tác dụng phụ làm việc suy luận theo luật kém hữu ích

Ngay cả khi không có null, một mapper có thể ghi log hoặc tăng biến đếm:

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

Optional<String> value = Optional.of("A");

Optional<String> transformed = value.map(text -> {
    calls.incrementAndGet();
    return text.toLowerCase();
});
```

Kết quả `Optional[a]` có thể đúng, nhưng phép tính không thuần vì **thay đổi trạng thái `calls`**. Hai cách refactor có thể cho cùng giá trị Optional nhưng số lần thực thi tác dụng phụ hoặc thứ tự tác dụng phụ có thể khác khi kết hợp với `null`, điều kiện lọc hoặc cách gọi khác.

Trong lập trình hàm, khi nói “hai chương trình tương đương”, cần xét **các điều người ngoài quan sát được**, không chỉ `Optional.equals`. Đó là lý do các quy luật thường được dùng để suy luận trong một miền hàm thuần.

Nếu cần log, xuất sự kiện hoặc ghi DB, nên tổ chức những hiệu ứng ấy ở **ranh giới nghiệp vụ** rõ ràng; đừng coi một pipeline `Optional.map` là cách tự động quản lý và trì hoãn hiệu ứng.

## 12. Ví dụ độc lập Java 17: thích ứng dữ liệu nullable ở ranh giới

Giả sử một hệ thống có API lưu trữ cũ trả `null` khi không tìm thấy khách hàng, đồng thời dữ liệu địa chỉ đôi khi vắng mặt. Ta muốn biến các khả năng thiếu dữ liệu này thành `Optional` ở điểm tích hợp, rồi dùng `flatMap` trong lõi nghiệp vụ.

Mã dưới đây lưu thành `OptionalNullContractsDemo.java` và chạy với Java 17+:

```java
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Function;

public class OptionalNullContractsDemo {

    record Address(String city) {
        Address {
            Objects.requireNonNull(city, "city");
        }
    }

    // Địa chỉ có thể null vì mô phỏng dữ liệu cũ.
    record LegacyCustomer(String id, Address address) {}

    static final class LegacyRepository {
        private final Map<String, LegacyCustomer> records = Map.of(
                "C1", new LegacyCustomer(
                        "C1", new Address("  Hà Nội  ")
                ),
                "C2", new LegacyCustomer("C2", null)
        );

        // Quy ước cũ: trả null nếu không tìm thấy.
        LegacyCustomer findNullable(String id) {
            Objects.requireNonNull(id, "id");
            return records.get(id);
        }
    }

    static final class CustomerRepository {
        private final LegacyRepository legacy;

        CustomerRepository(LegacyRepository legacy) {
            this.legacy = Objects.requireNonNull(legacy);
        }

        // Ranh giới mới: không bao giờ trả null Optional.
        Optional<LegacyCustomer> findById(String id) {
            return Optional.ofNullable(legacy.findNullable(id));
        }
    }

    // Một khách hàng có thể thiếu địa chỉ.
    static Optional<String> normalizedCity(
            LegacyCustomer customer
    ) {
        return Optional.ofNullable(customer.address())
                .map(Address::city)
                .map(String::strip)
                .filter(city -> !city.isBlank())
                .map(city -> city.toUpperCase(Locale.ROOT));
    }

    // Hợp thành hai bước có thể vắng mặt.
    static Optional<String> cityOf(
            String id,
            CustomerRepository repository
    ) {
        return repository.findById(id)
                .flatMap(OptionalNullContractsDemo::normalizedCity);
    }

    public static void main(String[] args) {
        CustomerRepository repository =
                new CustomerRepository(new LegacyRepository());

        System.out.println(cityOf("C1", repository));
        // Optional[HÀ NỘI]

        System.out.println(cityOf("C2", repository));
        // Optional.empty (tìm thấy khách hàng nhưng thiếu địa chỉ)

        System.out.println(cityOf("UNKNOWN", repository));
        // Optional.empty (không tìm thấy khách hàng)

        // map không bảo đảm composition nếu mapper tùy ý trả null.
        Function<String, String> f = ignored -> null;
        Function<String, String> g = value ->
                value == null ? "RECOVERED" : value;

        Optional<String> source = Optional.of("A");
        System.out.println(source.map(f).map(g));
        // Optional.empty

        System.out.println(source.map(f.andThen(g)));
        // Optional[RECOVERED]
    }
}
```

### 12.1. Điều gì đã được cải thiện?

- `LegacyRepository.findNullable` vẫn giữ hợp đồng cũ; `CustomerRepository.findById` chuyển **null của API cũ** thành một Optional hợp lệ tại ranh giới.
- `normalizedCity` xử lý trường địa chỉ tùy chọn bằng `ofNullable`, sau đó `map` thực hiện các bước biến đổi chuỗi. `Address.city` được bảo đảm không null nhờ constructor.
- `cityOf` dùng `flatMap` vì `normalizedCity` đã trả `Optional<String>`; không tạo `Optional<Optional<String>>`.
- Không có bất kỳ bước nào **trả null Optional**. Mọi nhánh không có thành phố đều được biểu diễn bằng `Optional.empty()`.

### 12.2. Giới hạn nghiệp vụ của Optional.empty

Kết quả cho `C2` và `UNKNOWN` đều là `Optional.empty()`, nhưng **nguyên nhân khác nhau**:

- `C2`: có khách hàng nhưng thiếu địa chỉ.
- `UNKNOWN`: không có khách hàng.

Nếu giao diện chỉ cần hiển thị thành phố khi có, việc gộp hai trường hợp thành empty có thể được chấp nhận. Nhưng nếu một quy trình giao hàng cần phân biệt **không tồn tại tài khoản** và **khách hàng chưa khai báo địa chỉ**, API cần trả một kiểu kết quả giàu thông tin hơn, ví dụ các trạng thái enum, sealed interface hoặc `Result` mang mã lỗi.

Đừng dùng `orElse("UNKNOWN")` để giải quyết mọi thiếu dữ liệu một cách mơ hồ nếu nguồn gốc của sự vắng mặt có ảnh hưởng đến hành vi nghiệp vụ.

## 13. Optional trong Stream: phần tử null và phần tử Optional null

Java 9+ cho phép chuyển một Optional thành Stream có **0 hoặc 1 phần tử**:

```java
import java.util.List;
import java.util.Optional;

List<Optional<String>> values = List.of(
        Optional.of("A"),
        Optional.empty(),
        Optional.of("B")
);

List<String> presentValues = values.stream()
        .flatMap(Optional::stream)
        .toList();

System.out.println(presentValues); // [A, B]
```

Điều này giúp chuyển một danh sách các khả năng có/không thành danh sách **chỉ chứa giá trị hiện diện**. Nó hoạt động khi **các phần tử của danh sách là Optional không null**.

Nếu một `Stream<Optional<String>>` thực sự chứa một **tham chiếu Optional bằng null**, `Optional::stream` không phải phép xử lý null an toàn và có thể ném `NullPointerException`. Chẳng hạn một danh sách từ API cũ có thể chứa null; nên validate hoặc sửa nguồn trước thay vì coi “null Optional” là một trạng thái bình thường.

### 13.1. Stream.findFirst không chuyển phần tử null thành Optional.empty

Một khác biệt đáng chú ý giữa `Optional.map` và một terminal operation của Stream:

```java
import java.util.stream.Stream;

// Ném NullPointerException khi phần tử được chọn là null:
// Optional<String> first = Stream.<String>of(null, "A").findFirst();
```

`findFirst` trả `Optional<T>` của phần tử đã chọn. Vì một Optional present không thể chứa `null`, việc phần tử được chọn là null khiến thao tác này ném `NullPointerException` — **không** đơn giản coi như stream rỗng.

Nếu nguồn cho phép null và nghiệp vụ muốn **bỏ qua phần tử null**, hãy lọc rõ ràng:

```java
import java.util.Objects;

Optional<String> firstNonNull = Stream.<String>of(null, "A")
        .filter(Objects::nonNull)
        .findFirst();

System.out.println(firstNonNull); // Optional[A]
```

Đừng suy rộng quy tắc “`map` gặp null thì empty” cho tất cả API có kiểu trả về Optional.

## 14. Giá trị dự phòng và tác động của việc rời khỏi Optional

Một pipeline có thể trả `Optional<T>` cho tầng gọi, hoặc **kết thúc ngữ cảnh Optional** để lấy một `T`.

Các lựa chọn có ý nghĩa khác nhau:

| Phương thức | Trả về | Khi thiếu dữ liệu |
| --- | --- | --- |
| `orElse(value)` | `T` | Dùng giá trị dự phòng đã được đánh giá |
| `orElseGet(supplier)` | `T` | Gọi Supplier khi cần dự phòng |
| `orElseThrow()` | `T` | Ném `NoSuchElementException` |
| `orElseThrow(exceptionSupplier)` | `T` | Ném ngoại lệ do Supplier cung cấp |
| `ifPresent(consumer)` | `void` | Không làm gì khi empty |
| `ifPresentOrElse(consumer, runnable)` | `void` | Chạy nhánh vắng mặt (Java 9+) |
| `or(optionalSupplier)` | `Optional<T>` | Thử một nguồn Optional khác (Java 9+) |
| `stream()` | `Stream<T>` | Stream rỗng (Java 9+) |

Nếu nghiệp vụ cần bắt buộc có dữ liệu, `orElseThrow` với một ngoại lệ thích hợp sẽ rõ ràng hơn `get()` không kiểm tra:

```java
String city = cityOf("C1", repository)
        .orElseThrow(
                () -> new IllegalStateException(
                        "City required for delivery"
                )
        );
```

Mã trên giả định `cityOf` và `repository` của ví dụ chương trình trước. Khi thiếu dữ liệu, ngoại lệ nêu rõ yêu cầu bị vi phạm.

Nếu thiếu dữ liệu là trường hợp bình thường, giữ `Optional` hoặc trả giá trị dự phòng có ý nghĩa. **Tránh quay về `null`** bằng `orElse(null)` chỉ để làm cho giao diện trông giống API cũ, trừ khi có ranh giới tương thích được nêu rõ.

## 15. Kiểm thử quy luật với điều kiện hợp lệ

Thay vì chỉ kiểm tra một ví dụ “đúng”, nên kiểm thử cả **đường có dữ liệu**, **đường empty** và **đường có null từ API cũ**. Đồng thời, kiểm tra luật trên miền hàm được định nghĩa rõ.

Dưới đây là một ví dụ test bằng Java `assert` về các trường hợp hợp lệ; khi chạy ứng dụng cần bật assertion bằng tùy chọn `-ea`, hoặc thay bằng JUnit assertions trong dự án:

```java
import java.util.List;
import java.util.Optional;
import java.util.function.Function;

public class OptionalLawsCheck {
    public static void main(String[] args) {
        Function<String, String> trim = String::strip;
        Function<String, String> exclaim = value -> value + "!";

        List<Optional<String>> cases = List.of(
                Optional.empty(),
                Optional.of("  A  "),
                Optional.of("B")
        );

        for (Optional<String> value : cases) {
            // Functor identity
            assert value.map(Function.identity()).equals(value);

            // Functor composition với các hàm không trả null.
            assert value.map(trim).map(exclaim)
                    .equals(value.map(trim.andThen(exclaim)));

            // Monad right identity
            assert value.flatMap(Optional::of).equals(value);
        }

        Function<String, Optional<Integer>> f =
                value -> value.isBlank()
                        ? Optional.empty()
                        : Optional.of(value.length());

        Function<Integer, Optional<String>> g =
                length -> Optional.of("length=" + length);

        Optional<String> source = Optional.of("Java");

        // Monad associativity
        assert source.flatMap(f).flatMap(g)
                .equals(source.flatMap(
                        text -> f.apply(text).flatMap(g)
                ));

        // Monad left identity
        assert Optional.of("Java").flatMap(f)
                .equals(f.apply("Java"));

        // Phản ví dụ: map composition không đúng tùy ý với null.
        Function<String, String> returnsNull = ignored -> null;
        Function<String, String> repairsNull =
                text -> text == null ? "fallback" : text;

        assert !source.map(returnsNull).map(repairsNull)
                .equals(source.map(
                        returnsNull.andThen(repairsNull)
                ));
    }
}
```

**Giới hạn của kiểu test này:** Một tập ví dụ hữu hạn không chứng minh được quy luật cho **mọi** hàm Java. Test dùng để phát hiện sai sót và diễn đạt các điều kiện thiết kế; phát biểu tổng quát vẫn phải dựa vào hợp đồng của API và miền giá trị hợp lệ.

Nếu muốn kiểm thử dựa trên tính chất (*property-based testing*), hãy sinh nhiều giá trị và chỉ chọn những hàm thuộc miền đã xác định. Không thể lấy những callback trả null, có ngoại lệ và hiệu ứng tùy ý rồi đòi hỏi đầy đủ các quy luật đại số của hàm thuần.

## 16. Đánh đổi thiết kế: Optional giúp gì và không giúp gì?

| Lợi ích | Giới hạn cần nhớ |
| --- | --- |
| Diễn đạt kết quả **có thể thiếu** ngay trong kiểu trả về | Không biểu diễn lý do thiếu dữ liệu |
| `map`/`flatMap` giảm nhu cầu kiểm tra `null` lặp lại | `map` và `flatMap` khác nhau khi mapper trả null |
| Hợp thành các bước tìm kiếm, kiểm tra, biến đổi | Callback ném ngoại lệ hoặc có tác dụng phụ không tự trở thành thuần |
| `or` và `orElseGet` diễn đạt giá trị dự phòng có điều kiện | Supplier có thể trả null hoặc gây hiệu ứng |
| `Optional.stream` tích hợp với Stream API | `Stream.findFirst` không chấp nhận phần tử null được chọn |
| Có thể suy luận theo Functor/Monad trong miền hàm hợp lệ | `map` composition có phản ví dụ khi phép biến đổi trả null |
| Hạn chế việc truyền null qua nhiều tầng | Không ngăn chính tham chiếu `Optional` là null |
| Có thể giúp API rõ nghĩa hơn | Không nên mặc định dùng Optional cho mọi trường, tham số hoặc collection |

### 16.1. Khi nào không nên dùng Optional?

- **Trường bắt buộc luôn có giá trị:** dùng kiểu dữ liệu non-null kèm validate thay vì `Optional` chỉ để tránh kiểm tra hợp đồng.
- **Mọi giá trị đều có thể vắng mặt vì nhiều lý do khác nhau:** cân nhắc kiểu kết quả giàu thông tin, không gộp mọi nguyên nhân vào empty.
- **Đối tượng JavaBean, ORM hoặc serialization có quy ước riêng:** cần xem khả năng tương thích, thay vì nhúng `Optional` vào mọi field. `Optional` được thiết kế chủ yếu cho **kết quả trả về có thể vắng mặt**.
- **Danh sách nhiều kết quả:** một `List<T>` rỗng thường đủ biểu diễn “không có phần tử”; `Optional<List<T>>` chỉ cần khi bản thân **sự có mặt của danh sách** mang ý nghĩa riêng.
- **Vùng xử lý số nguyên nguyên thủy:** có thể dùng `OptionalInt`, `OptionalLong` hoặc `OptionalDouble` để tránh boxing, nhưng API của chúng không hoàn toàn giống `Optional<T>` generic.

Mấu chốt là chọn kiểu bộc lộ đúng **ý nghĩa nghiệp vụ**, không dùng `Optional` như lớp bọc trang trí cho mọi giá trị.

## 17. Những nhầm lẫn thường gặp

**“Optional.of(null) là Optional.empty.”** Sai. `Optional.of(null)` ném `NullPointerException`; phải dùng `ofNullable` nếu null là giá trị đầu vào được phép.

**“Optional.map luôn ném lỗi nếu mapper trả null.”** Sai. `map` chuyển kết quả mapper null thành `Optional.empty()` khi mapper được gọi.

**“Optional.flatMap cũng tự chuyển kết quả mapper null thành empty.”** Sai. `flatMap` đòi hỏi mapper trả một Optional **không null**; nếu trả null khi được gọi, nó ném `NullPointerException`.

**“Nếu Optional.empty thì truyền `map(null)` cũng không sao.”** Sai. `map` kiểm tra tham chiếu mapper trước và ném `NullPointerException` dù không có giá trị để ánh xạ.

**“orElseGet luôn bảo đảm kết quả không null.”** Sai. Supplier có thể trả `null`; `orElseGet` trả nguyên giá trị đó khi Optional empty.

**“orElse và orElseGet đều trì hoãn tính giá trị dự phòng.”** Sai. Biểu thức đối số của `orElse` được đánh giá ngay theo quy tắc gọi hàm Java; `orElseGet` chỉ gọi Supplier khi cần.

**“Optional.map tuân theo luật composition với mọi Function của Java.”** Sai. Nếu `f` trả null và `g` xử lý null bằng giá trị khác null, `m.map(f).map(g)` khác `m.map(f.andThen(g))`.

**“Optional.flatMap không thể thất bại vì nó mô hình hóa Monad.”** Sai. Mapper vẫn có thể ném ngoại lệ hoặc vi phạm hợp đồng khi trả null Optional.

**“Bài kiểm tra luật pass với vài giá trị là đủ chứng minh luật luôn đúng.”** Sai. Phải xác định miền hàm, tính thuần, điều kiện non-null và ý nghĩa của phép tương đương.

**“Optional.empty luôn nghĩa là không tìm thấy khách hàng.”** Sai. Nó cũng có thể do filter không đạt hoặc một mapper trả null. Lý do đã bị gộp trừ khi mô hình khác ghi nhận.

**“findFirst sẽ chuyển phần tử null đầu tiên thành empty.”** Sai. Khi phần tử được chọn là null, `findFirst` ném `NullPointerException`.

**“Có Optional thì không thể có null trong chương trình.”** Sai. Java vẫn cho phép tham chiếu Optional bằng null, các callback có thể trả null, và một số phương thức dự phòng có thể trả null ra ngoài.

## 18. Bài tập vận dụng

### Bài 1 — Điền kết quả chính xác

Dự đoán kết quả hoặc ngoại lệ:

```java
Optional<String> a = Optional.ofNullable(null);
Optional<String> b = Optional.of("x").map(v -> null);
Optional<String> c = Optional.empty().flatMap(v -> null);
String d = Optional.<String>empty().orElse(null);

// Những dòng này sẽ ném ngoại lệ nếu bỏ comment:
// Optional<String> e = Optional.of(null);
// Optional<String> f = Optional.of("x").flatMap(v -> null);
// Optional<String> g = Optional.<String>empty().map(null);
```

**Gợi ý đáp án:** `a`, `b` và `c` đều là `Optional.empty()`; `d` là `null`. Các biểu thức `e`, `f`, `g` ném `NullPointerException` nhưng **vì những lý do và thời điểm khác nhau**.

### Bài 2 — Kiểm chứng Functor composition

Cho:

```java
Function<String, String> f = text -> null;
Function<String, String> g =
        text -> text == null ? "DEFAULT" : text + "!";

Optional<String> source = Optional.of("A");
```

Hãy tính `source.map(f).map(g)` và `source.map(f.andThen(g))`. Viết lời giải từng bước, không chỉ dựa vào output. Sau đó sửa `f` thành một hàm **luôn trả String khác null**, ví dụ `String::strip`, và giải thích vì sao phản ví dụ không còn áp dụng.

### Bài 3 — Mapper flatMap hợp lệ

Một API cũ `String findCityNullable(String id)` trả `null` nếu không tìm thấy. Hãy viết hàm:

```java
Optional<String> findCity(String id)
```

dùng `Optional.ofNullable`. Sau đó hợp thành với một `Optional<Customer>` qua `flatMap` mà không bao giờ trả `null` Optional.

### Bài 4 — Kiểm tra Monad associativity

Định nghĩa hai hàm:

```java
Function<String, Optional<Integer>> parsePositive;
Function<Integer, Optional<String>> formatNonZero;
```

Trong đó `parsePositive` trả empty khi chuỗi không phải số nguyên dương hợp lệ và `formatNonZero` trả empty khi đầu vào bằng 0. Hãy so sánh:

```java
source.flatMap(parsePositive).flatMap(formatNonZero);

source.flatMap(value ->
        parsePositive.apply(value).flatMap(formatNonZero)
);
```

Kiểm tra cả nguồn có dữ liệu hợp lệ, không hợp lệ và `Optional.empty()`. Đảm bảo các hàm trả **Optional hợp lệ** ở mọi nhánh; nếu parser dùng ngoại lệ, hãy xử lý nó tại ranh giới parse theo hợp đồng rõ ràng.

### Bài 5 — orElse so với orElseGet

Một hàm `loadDefaultProfile()` tốn thời gian truy vấn. Vì sao `optional.orElse(loadDefaultProfile())` vẫn gọi hàm dù optional present? Viết lại bằng `orElseGet`, rồi giải thích lúc nào `or` thích hợp hơn.

### Bài 6 — Phân biệt vắng mặt và lỗi

Từ ví dụ `OptionalNullContractsDemo`, hãy đề xuất kiểu kết quả có ba trạng thái:

1. Không tìm thấy khách hàng.
2. Tìm thấy khách hàng nhưng thiếu thành phố.
3. Tìm thấy thành phố hợp lệ.

Có thể dùng `sealed interface` trong Java 17 hoặc một kiểu `Result` do nhóm tự định nghĩa. Giải thích vì sao `Optional<String>` không biểu diễn được cả ba trạng thái theo cách không mất thông tin.

### Bài 7 — Viết kiểm thử tính chất

Viết kiểm thử cho luật `map(Function.identity())` và `flatMap(Optional::of)` với một tập các `Optional<String>` có giá trị/empty. Thêm phản ví dụ composition có null và chú thích **điều kiện miền hàm**. Tại sao không nên dùng so sánh `==` giữa các Optional?

### Câu hỏi tự kiểm tra

**Có được refactor mọi biểu thức `optional.map(f).map(g)` thành `optional.map(f.andThen(g))` vì luật Functor composition không?**

**Không.** Trong Java, `Optional.map` chuyển kết quả null thành empty ngay sau từng bước, còn `Function.andThen` có thể chuyển null từ `f` sang `g` trước khi `Optional.map` xem xét kết quả cuối. Chỉ áp dụng phép thay thế khi đã xác định rõ hợp đồng các hàm, đặc biệt là khả năng trả null, ngoại lệ và tác dụng phụ.

## 19. Tổng kết

`Optional` giúp biểu diễn dữ liệu có thể thiếu và hợp thành những bước xử lý theo phong cách hàm, nhưng nó **không xóa được ngữ nghĩa `null` của Java**. `of` từ chối null; `ofNullable` chuyển null thành empty; `map` chuyển **kết quả mapper null** thành empty; `flatMap` yêu cầu **mapper trả một Optional không null**; còn một số phương thức dự phòng có thể đưa null trở lại chương trình.

Khi đối chiếu các quy luật Functor và Monad, điều quyết định là **miền hàm hợp lệ**. Với những hàm thuần, không trả null ngoài hợp đồng và không làm phát sinh hiệu ứng ẩn, `Optional` hỗ trợ cách suy luận bằng identity, composition và associativity rất hiệu quả. Nhưng nếu cho phép mọi `Function` Java tùy ý trả null, **Functor composition của `Optional.map` có phản ví dụ cụ thể**, nên không được áp dụng luật một cách máy móc.

Hãy xử lý nullable data tại ranh giới, giữ invariant của mô hình nghiệp vụ, dùng `Optional.empty()` cho sự vắng mặt hợp lệ và mô hình hóa lỗi khi cần phân biệt nguyên nhân. Khi đó, `Optional` vừa giúp mã dễ đọc, vừa giúp các phép hợp thành có ý nghĩa và có thể kiểm chứng.
