# map, flatMap và filter trên giá trị tùy chọn

Trong Java, `Optional<T>` biểu diễn một giá trị **có thể có hoặc không có** mà không cần dùng `null` như một tín hiệu ngầm ở nơi gọi. Thay vì lặp lại những câu lệnh `if (value != null)`, ta có thể áp dụng các phép biến đổi qua **`map`**, nối các phép tính có khả năng không trả giá trị qua **`flatMap`**, và giữ hoặc loại một giá trị bằng **`filter`**.

Ba phương thức này phản ánh tư duy của **Functional Programming**: phép tính được diễn đạt thành những hàm nhỏ, các bước ghép lại thành một pipeline, còn trạng thái “không có dữ liệu” được truyền qua pipeline theo một quy tắc nhất quán. Tuy nhiên, `Optional` **không phải cơ chế bắt mọi ngoại lệ**, và lambda truyền vào các phương thức của nó cũng **không tự động là pure function**. Việc hiểu đúng chữ ký, quy tắc với `null` và hành vi đánh giá là điều kiện để dùng `Optional` an toàn.

Bài học thuộc chương **Optional**, trong module **FUNCTIONAL_PROGRAMMING**: nắm tư duy hàm thuần khiết, dữ liệu bất biến, hàm bậc cao, hợp thành, xử lý tác dụng phụ và liên hệ đến Functor/Monad. Các ví dụ chủ yếu tương thích **Java 8**; các API bổ sung từ Java 9/11 sẽ được ghi rõ. Chủ đề trực tiếp là **`map`, `flatMap` và `filter` trên giá trị tùy chọn**, vì vậy ta sẽ đi từ ngữ nghĩa từng phép đến các chuỗi xử lý dữ liệu thực tế.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Tạo `Optional` đúng bằng `of`, `ofNullable` và `empty`, phân biệt giá trị thiếu với lỗi dữ liệu.
2. Giải thích chữ ký và kết quả của `Optional.map`, `Optional.flatMap` và `Optional.filter`.
3. Chọn **`map` khi hàm trả giá trị thường**, **`flatMap` khi hàm trả `Optional`**, và **`filter` khi cần kiểm tra điều kiện**.
4. Mô tả chính xác việc **bỏ qua callback khi Optional rỗng**, quy tắc với `null` và sự lan truyền ngoại lệ.
5. Ghép các phép biến đổi thành pipeline không cần lồng nhiều `if` hoặc `Optional<Optional<T>>`.
6. Liên hệ `map` với Functor và `flatMap` với Monad dưới những **điều kiện** cần thiết.
7. Phân biệt kết quả rỗng với lỗi có nguyên nhân; chọn `Result`/`Either` khi `Optional` không đủ thông tin.
8. Kiểm thử các nhánh có giá trị, rỗng, dữ liệu không hợp lệ và những phép biến đổi có tác dụng phụ.

## 1. Nền tảng: một giá trị có thể hiện diện hoặc vắng mặt

Một `Optional<String>` chỉ biểu diễn hai khả năng:

```text
Optional<String>
     |
     +-- present: có một String khác null
     |
     +-- empty:   không có String
```

Java cung cấp ba cách tạo thường gặp:

```java
import java.util.Optional;

Optional<String> a = Optional.of("Lan");
Optional<String> b = Optional.empty();
Optional<String> c = Optional.ofNullable(null);

System.out.println(a.isPresent()); // true
System.out.println(b.isPresent()); // false
System.out.println(c.isPresent()); // false
```

Điểm khác biệt:

| Lời gọi | Ý nghĩa | Khi đối số là `null` |
|---|---|---|
| `Optional.of(value)` | Khẳng định giá trị phải hiện diện | Ném `NullPointerException` |
| `Optional.ofNullable(value)` | Chấp nhận đầu vào có thể null | Trả `Optional.empty()` |
| `Optional.empty()` | Chủ động biểu diễn không có giá trị | Không có đối số |

Không có một trạng thái “`Optional` chứa `null`” hợp lệ theo hợp đồng chuẩn. `Optional.ofNullable(null)` là **rỗng**, không phải một container hiện diện với giá trị `null`.

### 1.1. Vì sao không chỉ dùng `null`?

Xét lời gọi:

```java
String nickname = repository.findNickname(userId);
System.out.println(nickname.trim());
```

Nếu `findNickname` trả `null` khi không tìm thấy, lời gọi `trim()` sẽ ném `NullPointerException`. Thông tin rằng “không tìm thấy là tình huống bình thường” bị ẩn trong quy ước của một giá trị tham chiếu.

Một API khác có thể biểu diễn rõ hơn:

```java
Optional<String> nickname = repository.findNickname(userId);
```

Người gọi nhìn thấy ngay kết quả **có thể rỗng**, và phải quyết định có biến đổi, thay thế, bỏ qua hoặc báo lỗi theo ngữ cảnh.

### 1.2. `Optional` dùng để nói “có/không”, không nói “vì sao”

`Optional.empty()` có thể biểu diễn *không có biệt danh*, *không có bản ghi phù hợp* hoặc *không thỏa điều kiện*. Nhưng nếu ứng dụng cần phân biệt **ID sai định dạng**, **không có quyền truy cập**, **mất mạng** và **không tìm thấy**, tất cả cùng thành `empty` sẽ làm mất nguyên nhân. Khi đó, một kiểu kết quả như `Result<T,E>` hoặc `Either<E,T>` sẽ diễn đạt lỗi tốt hơn.

## 2. `map`: biến đổi giá trị ở bên trong

Chữ ký khái quát của `Optional<T>.map`:

```java
<U> Optional<U> map(
        Function<? super T, ? extends U> mapper
)
```

Hàm `mapper` biến một giá trị `T` thành `U`. `map` sử dụng nó **chỉ khi Optional hiện diện** và trả một `Optional<U>`:

```text
Optional<T> -- map(T -> U) --> Optional<U>
     |                           |
  present                     present nếu U != null
  empty   ----------------->   empty
```

Ví dụ:

```java
import java.util.Optional;

Optional<String> name = Optional.of("  Lan  ");

Optional<Integer> length = name.map(String::trim)
                               .map(String::length);

System.out.println(length); // Optional[3]
```

`String::trim` có kiểu gần với `String → String`, còn `String::length` có kiểu gần với `String → Integer` khi dùng với `Function`. Kết quả cuối được **bọc lại trong Optional**, không phải một số `int` độc lập.

### 2.1. Khi đầu vào rỗng

```java
Optional<Integer> length = Optional
        .<String>empty()
        .map(String::length);

System.out.println(length.isPresent()); // false
```

`String::length` **không được gọi** vì không có chuỗi đầu vào. Ta không cần viết `if (name.isPresent())` để tự kiểm tra trước mỗi bước.

### 2.2. `map` có thể đổi kiểu

```java
import java.util.Locale;

Optional<String> code = Optional.of(" sku-a ");

Optional<String> normalized = code
        .map(String::trim)
        .map(s -> s.toUpperCase(Locale.ROOT));

Optional<Integer> size = normalized.map(String::length);

System.out.println(normalized.get()); // SKU-A
System.out.println(size.get());       // 5
```

Đoạn mã dùng `get()` chỉ để hiển thị một tình huống **chắc chắn present** đã biết khi viết ví dụ. Trong API thông thường, nếu không có bảo đảm present từ hợp đồng, dùng `get()` một cách trực tiếp có thể ném `NoSuchElementException`. Các cách tiêu thụ an toàn sẽ được trình bày ở phần sau.

### 2.3. Quy tắc chính xác khi mapper trả `null`

Đây là một điểm quan trọng của Java:

```java
Optional<String> present = Optional.of("A");

Optional<String> result = present.map(s -> null);

System.out.println(result.isPresent()); // false
```

`Optional.map` xử lý kết quả callback bằng ngữ nghĩa tương đương `Optional.ofNullable(...)`. Nếu mapper trả `null`, kết quả của `map` là **`Optional.empty()`**, không phải `Optional.of(null)` và không tự ném `NullPointerException` do kết quả đó.

Điều này giúp tích hợp một API cũ **có thể trả `null`**, nhưng cần cân nhắc: khi mapper trả null do lỗi lập trình ngoài dự kiến, việc tự chuyển thành empty có thể **che mất vấn đề**. Tốt hơn là chuẩn hóa đầu vào ở biên, ghi rõ hợp đồng và dùng `Optional` thật sự cho tình huống vắng mặt.

### 2.4. `map` không tự bắt ngoại lệ

```java
Optional<Integer> parsed = Optional.of("abc")
        .map(Integer::parseInt);

// Ném NumberFormatException; không trả Optional.empty().
```

`Integer.parseInt("abc")` ném `NumberFormatException`, và `map` **truyền ngoại lệ ra ngoài**. `Optional` mô hình hóa *thiếu giá trị*, không có nghĩa là mọi lỗi trong callback đều biến thành empty.

## 3. `flatMap`: nối phép tính đã trả `Optional`

`flatMap` dành cho trường hợp **hàm biến đổi đã trả một `Optional<U>`**:

```java
<U> Optional<U> flatMap(
        Function<? super T, Optional<U>> mapper
)
```

Chữ ký trên minh họa dạng Java 8; ở các phiên bản mới hơn, generic của tham số mapper có thể cho phép những dạng wildcard rộng hơn. Bản chất không đổi:

```text
Optional<T> -- flatMap(T -> Optional<U>) --> Optional<U>
```

Nếu Optional ban đầu rỗng, mapper không được gọi. Nếu hiện diện, mapper được gọi và `flatMap` dùng **chính Optional mà mapper trả về**, thay vì bọc thêm một lớp Optional.

### 3.1. Vấn đề của `map` khi hàm đã trả `Optional`

Giả sử có một hàm parse an toàn:

```java
import java.util.Optional;

static Optional<Integer> parseInteger(String input) {
    try {
        return Optional.of(Integer.parseInt(input.trim()));
    } catch (NumberFormatException ex) {
        return Optional.empty();
    }
}
```

Hàm `parseInteger` nhận `String` và trả `Optional<Integer>`: chuỗi không phải số nguyên hợp lệ thì trả empty. Bây giờ dùng `map`:

```java
Optional<String> raw = Optional.of("42");

Optional<Optional<Integer>> nested = raw.map(
        Example::parseInteger
);
```

Ở đây `Example` là tên lớp giả định chứa phương thức `static parseInteger`. Nếu làm việc trong chính lớp ấy, có thể dùng `Example::parseInteger` hoặc lambda `s -> parseInteger(s)`. Điểm chính là **kiểu kết quả**:

```text
Optional<String>
      |
      | map(String -> Optional<Integer>)
      v
Optional<Optional<Integer>>
```

Ta đã có **hai tầng Optional**: tầng ngoài cho chuỗi đầu vào, tầng trong cho kết quả parse. Nếu mục đích chỉ là “có một số nguyên hay không”, kiểu lồng nhau thường làm việc xử lý rườm rà.

### 3.2. Dùng `flatMap` để tránh lồng Optional

```java
Optional<String> raw = Optional.of("42");

Optional<Integer> parsed = raw.flatMap(
        s -> parseInteger(s)
);

System.out.println(parsed); // Optional[42]
```

Phép biến đổi:

```text
Optional<String>
      |
      | flatMap(String -> Optional<Integer>)
      v
Optional<Integer>
```

Hàm `flatMap` không “cố mở” Optional bằng `get()`, không đánh mất nhánh rỗng và không tạo thêm lớp vỏ. Nó chính là phép nối cần thiết khi ghép nhiều **hàm có thể thất bại theo nghĩa thiếu giá trị**.

### 3.3. `flatMap` khác `map` khi mapper trả `null`

```java
Optional<String> source = Optional.of("A");

Optional<String> viaMap = source.map(s -> null);
// viaMap == Optional.empty() theo nghĩa giá trị.

// Ném NullPointerException:
Optional<String> viaFlatMap = source.flatMap(
        s -> null
);
```

**`flatMap` yêu cầu mapper trả một đối tượng `Optional` khác null.** Muốn biểu diễn vắng mặt, mapper phải trả `Optional.empty()`, không phải `null`.

```java
Optional<String> valid = source.flatMap(
        s -> Optional.empty()
);
```

Quy tắc này làm rõ hợp đồng: nếu một hàm khai báo trả `Optional<T>` mà lại trả `null`, đó là **vi phạm hợp đồng của hàm**, không phải một cách hợp lệ để biểu diễn “không có giá trị”.

## 4. `filter`: giữ hoặc loại giá trị theo điều kiện

`Optional.filter` nhận một `Predicate<? super T>`:

```java
Optional<T> filter(Predicate<? super T> predicate)
```

Nếu đang có giá trị:

- Predicate trả `true` → giữ lại giá trị trong Optional.
- Predicate trả `false` → chuyển thành `Optional.empty()`.

Nếu Optional ban đầu rỗng, predicate không được đánh giá và kết quả vẫn rỗng.

```java
import java.util.Optional;

Optional<Integer> value = Optional.of(12);

Optional<Integer> positive = value.filter(n -> n > 0);
Optional<Integer> aboveTwenty = value.filter(n -> n > 20);

System.out.println(positive);    // Optional[12]
System.out.println(aboveTwenty); // Optional.empty
```

Khác với `map`, `filter` **không chuyển sang kiểu phần tử mới**: nó chỉ quyết định **giữ hay bỏ** một giá trị `T` có sẵn.

### 4.1. `filter` trên giá trị rỗng

```java
Optional<Integer> empty = Optional.empty();

Optional<Integer> stillEmpty = empty.filter(n -> n > 0);

System.out.println(stillEmpty.isPresent()); // false
```

Predicate không cần nhận `null` chỉ vì Optional rỗng. Nó **không được gọi** trong trường hợp này.

### 4.2. Ghép nhiều điều kiện

```java
Optional<Integer> score = Optional.of(85);

Optional<Integer> validScore = score
        .filter(n -> n >= 0)
        .filter(n -> n <= 100)
        .filter(n -> n >= 60);

System.out.println(validScore); // Optional[85]
```

Với predicate thuần khiết, có thể xem chuỗi `filter` như việc áp dụng đồng thời các điều kiện:

\[
\operatorname{filter}(p)\circ\operatorname{filter}(q)
\quad\text{tương ứng với}\quad p(x)\land q(x)
\]

theo thứ tự đánh giá thích hợp. Khi một điều kiện thất bại, các callback ở những bước phía sau sẽ không nhận giá trị nữa. Không nên dựa vào số lần gọi predicate như một tác dụng phụ nghiệp vụ.

### 4.3. Một `false` không mang lý do bị loại

```java
Optional<String> email = Optional.of("bad-email");

Optional<String> accepted = email
        .filter(s -> s.contains("@"));

System.out.println(accepted); // Optional.empty
```

Từ `Optional.empty()`, người gọi không biết **đầu vào vốn không tồn tại** hay **có tồn tại nhưng sai điều kiện**. Nếu cần hiển thị lỗi “Email thiếu ký tự @” khác với “Chưa nhập email”, một kiểu validation có lý do sẽ rõ hơn `filter`.

## 5. So sánh nhanh `map`, `flatMap` và `filter`

| Phương thức | Callback | Kết quả | Dùng khi |
|---|---|---|---|
| `map` | `T → U` | `Optional<U>` | Biến đổi giá trị đang có |
| `flatMap` | `T → Optional<U>` | `Optional<U>` | Nối bước có thể trả empty |
| `filter` | `T → boolean` | `Optional<T>` | Giữ hoặc loại giá trị |

Ví dụ tối giản cùng một nguồn:

```java
Optional<String> source = Optional.of(" 42 ");

Optional<Integer> byMap = source.map(String::length);
// Optional[4]: chuỗi gốc có 4 ký tự, kể cả hai khoảng trắng.

Optional<Integer> byFlatMap = source.flatMap(
        s -> parseInteger(s)
);
// Optional[42].

Optional<String> byFilter = source.filter(
        s -> s.trim().length() == 2
);
// Optional hiện diện, chứa chính chuỗi gốc " 42 ".
```

### 5.1. Câu hỏi chọn API

**Callback trả gì?**

- Một giá trị bình thường như `String`, `Integer`, `Address` → thường dùng `map`.
- Một `Optional<U>` đã biểu diễn khả năng thiếu giá trị → dùng `flatMap` để không lồng hai lớp.
- Một điều kiện `boolean` mà khi sai cần bỏ giá trị → dùng `filter`.

Việc trả `boolean` từ `map` vẫn hợp lệ nếu mục tiêu là **giữ kết quả kiểm tra dưới dạng `Optional<Boolean>`**; nhưng nếu mục tiêu là **loại bỏ giá trị không thỏa**, `filter` mới biểu đạt đúng ý định.

## 6. Pipeline thực tế: chuẩn hóa, parse và kiểm tra giá trị

Xét dữ liệu từ biểu mẫu: một chuỗi có thể vắng mặt, có khoảng trắng, sai định dạng hoặc không đạt điều kiện. Ta có thể ghép các bước:

```java
import java.util.Optional;

static Optional<Integer> parsePositiveInt(String raw) {
    return Optional.ofNullable(raw)
            .map(String::trim)
            .filter(s -> !s.isEmpty())
            .flatMap(s -> parseInteger(s))
            .filter(number -> number > 0);
}
```

Diễn giải từng bước:

1. `ofNullable(raw)`: nếu chuỗi đầu vào là `null` thì pipeline bắt đầu ở trạng thái rỗng.
2. `map(String::trim)`: bỏ khoảng trắng nếu có chuỗi.
3. `filter(s -> !s.isEmpty())`: loại chuỗi chỉ chứa khoảng trắng.
4. `flatMap(parseInteger)`: parse số nguyên, trả empty khi không parse được.
5. `filter(number -> number > 0)`: chỉ giữ số nguyên dương.

### 6.1. Theo dõi bốn đầu vào

| Đầu vào | Sau trim | Sau kiểm tra rỗng | Sau parse | Kết quả cuối |
|---|---|---|---|---|
| `" 27 "` | `"27"` | Có giá trị | `Optional[27]` | `Optional[27]` |
| `" -4 "` | `"-4"` | Có giá trị | `Optional[-4]` | `Optional.empty` |
| `"abc"` | `"abc"` | Có giá trị | `Optional.empty` | `Optional.empty` |
| `null` | Không gọi map | Empty | Không gọi parse | `Optional.empty` |
| `"   "` | `""` | Empty | Không gọi parse | `Optional.empty` |

Lợi ích của pipeline là **không phải lặp lại kiểm tra null/empty ở từng hàm**. Mỗi bước tập trung vào một nhiệm vụ và tự động bỏ qua khi giá trị đã vắng mặt.

### 6.2. Giới hạn về thông tin lỗi

`parsePositiveInt("abc")` và `parsePositiveInt("-4")` đều trả empty, nhưng ý nghĩa khác nhau: không đúng định dạng so với không nằm trong miền hợp lệ. Nếu giao diện cần phản hồi từng lỗi, nên dùng một hàm validation trả kiểu kết quả có lỗi, không ép tất cả thành `Optional.empty()`.

## 7. Pipeline với dữ liệu lồng nhau: người dùng và thông tin liên hệ

Một ca rất phổ biến: muốn lấy email của khách hàng, nhưng **không chắc có khách hàng, có hồ sơ liên hệ hay có email**.

Ta mô hình hóa bằng lớp dữ liệu đơn giản:

```java
import java.util.Objects;
import java.util.Optional;

final class Contact {
    private final String email; // Có thể null tại ranh giới dữ liệu cũ.

    Contact(String email) {
        this.email = email;
    }

    Optional<String> email() {
        return Optional.ofNullable(email);
    }
}

final class Customer {
    private final long id;
    private final Contact contact; // Có thể thiếu.

    Customer(long id, Contact contact) {
        this.id = id;
        this.contact = contact;
    }

    long id() {
        return id;
    }

    Optional<Contact> contact() {
        return Optional.ofNullable(contact);
    }
}
```

Các getter `contact()` và `email()` trả `Optional` theo hợp đồng; phần lưu trữ bên trong dùng nullable để minh họa một nguồn dữ liệu cũ. Trong hệ thống thật, có thể thay thế các trường bằng một mô hình dữ liệu bất biến rõ ràng hơn.

Một repository lưu người dùng theo ID:

```java
import java.util.Map;
import java.util.Optional;

final class CustomerRepository {
    private final Map<Long, Customer> customers;

    CustomerRepository(Map<Long, Customer> customers) {
        this.customers = new java.util.HashMap<>(customers);
    }

    Optional<Customer> findById(long id) {
        return Optional.ofNullable(customers.get(id));
    }
}
```

Giờ ta viết:

```java
static Optional<String> findNormalizedEmail(
        CustomerRepository repository,
        long customerId
) {
    return repository.findById(customerId)
            .flatMap(Customer::contact)
            .flatMap(Contact::email)
            .map(String::trim)
            .filter(email -> !email.isEmpty())
            .map(s -> s.toLowerCase(java.util.Locale.ROOT));
}
```

### 7.1. Vì sao dùng `flatMap` ở hai bước đầu?

- `Customer::contact` trả `Optional<Contact>`, nên phải dùng `flatMap` nếu muốn kết quả còn một tầng Optional.
- `Contact::email` trả `Optional<String>`, nên tiếp tục dùng `flatMap`.
- `String::trim` trả `String`, nên dùng `map`.
- Điều kiện `!email.isEmpty()` trả boolean để quyết định **giữ chuỗi**, nên dùng `filter`.

Nếu dùng:

```java
Optional<Optional<Contact>> nested = repository
        .findById(customerId)
        .map(Customer::contact);
```

ta lại gặp `Optional<Optional<Contact>>`, làm các bước sau khó ghép.

### 7.2. Những trường hợp pipeline trả empty

Pipeline trên trả `Optional.empty()` khi:

- Repository không có người dùng với ID yêu cầu.
- Có người dùng nhưng không có `Contact`.
- Có contact nhưng không có email.
- Email chỉ chứa khoảng trắng sau khi `trim`.

Trường hợp email hợp lệ, kết quả là chuỗi email đã chuẩn hóa. Nếu cần **phân biệt nguyên nhân**, việc trả chung `Optional<String>` không đủ; cần kết quả có nhãn hoặc báo lỗi cụ thể.

### 7.3. Tính bất biến của `Optional` không lan sang đối tượng bên trong

`Optional<Customer>` không cho ta thao tác “đổi giá trị nằm trong” nó như sửa một danh sách. Nhưng nếu `Customer` hoặc `Contact` có trạng thái mutable và được chia sẻ, người khác vẫn có thể thay đổi đối tượng chứa bên trong. **Optional không tự sao chép hoặc đóng băng đối tượng được bọc**. Muốn một pipeline thực sự dễ suy luận và lặp lại được, dữ liệu đầu vào cần có hợp đồng ổn định phù hợp.

## 8. Rút gọn nhánh điều kiện mà không gọi `get()` sớm

Một cách viết thủ công:

```java
String raw = loadNameOrNull();

if (raw == null) {
    return "Khách vô danh";
}

String trimmed = raw.trim();
if (trimmed.isEmpty()) {
    return "Khách vô danh";
}

return trimmed;
```

Đoạn trên là thân phương thức minh họa, `loadNameOrNull()` biểu diễn một API trả giá trị nullable. Có thể viết tương đương, rõ mô hình thiếu dữ liệu:

```java
static String displayName(String raw) {
    return Optional.ofNullable(raw)
            .map(String::trim)
            .filter(s -> !s.isEmpty())
            .orElse("Khách vô danh");
}
```

Ta không cần `get()` trước khi biết kết quả còn present. `orElse` định nghĩa một **giá trị thay thế** cuối pipeline.

### 8.1. `orElse` và `orElseGet` có chi phí đánh giá khác nhau

```java
Optional<String> name = Optional.of("Lan");

String a = name.orElse(createFallbackName());
String b = name.orElseGet(() -> createFallbackName());
```

Giả sử `createFallbackName()` là một phương thức tạo chuỗi dự phòng:

- Với `orElse(createFallbackName())`, **biểu thức đối số được đánh giá trước** khi gọi `orElse`, ngay cả khi `name` đã có giá trị.
- Với `orElseGet(() -> createFallbackName())`, supplier chỉ được gọi **nếu Optional rỗng**.

Khi tạo fallback tốn chi phí hoặc có tác dụng phụ, sự khác biệt này rất quan trọng. Nhưng giải pháp tốt nhất vẫn là tránh tác dụng phụ không cần thiết trong hàm tạo giá trị mặc định.

### 8.2. `orElseThrow` khi vắng mặt là lỗi ở tầng gọi

```java
Customer customer = repository.findById(customerId)
        .orElseThrow(() ->
                new java.util.NoSuchElementException(
                        "Không tìm thấy khách hàng: " + customerId
                )
        );
```

Ở đây việc **không tìm thấy** không còn được phép tiếp tục như giá trị rỗng: tầng gọi quyết định ném ngoại lệ với thông điệp rõ ràng. Đây là lựa chọn tại **ranh giới nghiệp vụ**, không phải thay đổi bản chất của `Optional`.

### 8.3. `ifPresent` là bước thực hiện hành động, không phải `map`

```java
findNormalizedEmail(repository, customerId)
        .ifPresent(email -> System.out.println(email));
```

`ifPresent` trả `void` và phù hợp khi **thực hiện hành động nếu có giá trị**. Nó không trả `Optional<U>` để nối bước tiếp như `map`. Nếu muốn biến đổi email thành chuỗi khác, dùng `map` trước; chỉ thực hiện I/O ở bước cuối khi cần.

## 9. Bảng diễn tiến của pipeline: giá trị và callback

Giả sử:

```java
Optional<String> source = Optional.of("  A  ");

Optional<Integer> result = source
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .map(String::length);
```

Ta có chuỗi:

```text
Optional["  A  "]
   |
   | map(trim)
   v
Optional["A"]
   |
   | filter(not empty)
   v
Optional["A"]
   |
   | map(length)
   v
Optional[1]
```

Nếu thay đầu vào thành `Optional.empty()`, mọi bước giữ kết quả empty; các callback xử lý giá trị không được gọi.

### 9.1. Rỗng là trạng thái lan truyền theo pipeline

Từ phía người gọi, điều đó giống một **nhánh điều khiển có cấu trúc**:

```text
Có giá trị ──> thực hiện bước 1 ──> bước 2 ──> kết quả
Rỗng      ─────────────────────────────────> rỗng
                     (bỏ qua callback)
```

Điểm mạnh của `Optional` là các bước biến đổi không phải lặp mã “nếu null thì trả null” và không cần ném ngoại lệ để biểu diễn thiếu dữ liệu bình thường.

### 9.2. Callback không tự trở thành bất đồng bộ

`Optional.map` và `Optional.flatMap` là những thao tác **đồng bộ** trên container `Optional`. Nếu mapper trả `CompletableFuture<U>`:

```java
Optional<java.util.concurrent.CompletableFuture<String>> future =
        Optional.of("A")
                .map(code ->
                        java.util.concurrent.CompletableFuture
                                .completedFuture("SKU-" + code)
                );
```

Kết quả là **`Optional<CompletableFuture<String>>`**, không tự biến thành `CompletableFuture<Optional<String>>`. `flatMap` của `Optional` cũng không nhận một callback trả `CompletableFuture` nếu kiểu đích yêu cầu `Optional<U>`. Muốn phối hợp các ngữ cảnh này, cần một thao tác chuyển đổi/tổ chức bất đồng bộ riêng.

## 10. Các luật Functor của `map` và giới hạn cần lưu ý

Ở mức mô hình lập trình hàm, `map` thường tương ứng với ánh xạ của **Functor**. Hai luật quan trọng là:

**Luật đồng nhất** (*identity*):

\[
\operatorname{map}(\operatorname{id})(m) = m.
\]

**Luật hợp thành** (*composition*):

\[
\operatorname{map}(g)(\operatorname{map}(f)(m))
=\operatorname{map}(g\circ f)(m).
\]

Nếu `m` là một `Optional<T>` và `f`, `g` là các hàm **thuần khiết, toàn phần và không trả null**, hai luật này thể hiện điều ta mong đợi: biến đổi từng bước hay hợp thành hàm rồi biến đổi cho cùng kết quả có thể quan sát.

### 10.1. Luật đồng nhất

```java
import java.util.function.Function;

Optional<String> original = Optional.of("Lan");

Optional<String> mapped = original.map(
        Function.identity()
);

System.out.println(mapped.equals(original)); // true
```

`Optional.equals` so sánh **giá trị chứa bên trong** (hoặc cùng empty), nên phù hợp để kiểm tra kết quả theo giá trị. Không dùng `==` làm tiêu chí bất biến của `Optional`; đây là đối tượng **value-based** và không nên dựa vào danh tính instance.

### 10.2. Luật hợp thành khi mapper không trả null

```java
import java.util.function.Function;

Function<String, String> f = String::trim;
Function<String, Integer> g = String::length;

Optional<String> input = Optional.of("  Lan ");

Optional<Integer> steps = input.map(f).map(g);
Optional<Integer> combined = input.map(
        f.andThen(g)
);

System.out.println(steps.equals(combined)); // true
```

Trong ví dụ, `trim` luôn trả `String` không null khi nhận đầu vào hợp lệ; `length` trả `int` được boxing thành `Integer`. Không có trạng thái ngoài bị sửa hay ngoại lệ bất thường.

### 10.3. Bẫy: `map` của Java tự chuyển kết quả null thành empty

Xét hai hàm:

```java
Function<String, String> returnNull = s -> null;
Function<String, String> acceptNull = s ->
        s == null ? "fallback" : "actual";

Optional<String> source = Optional.of("A");

Optional<String> steps = source
        .map(returnNull)
        .map(acceptNull);

Optional<String> combined = source.map(
        returnNull.andThen(acceptNull)
);

System.out.println(steps);    // Optional.empty
System.out.println(combined); // Optional[fallback]
```

Hai kết quả **không bằng nhau**: đường thứ nhất biến null thành empty ở giữa pipeline, nên `acceptNull` không được gọi; đường thứ hai hợp thành hàm Java thông thường, truyền null vào `acceptNull` rồi tạo `"fallback"` trước khi `Optional.map` bọc kết quả.

Do đó, **không thể viện dẫn luật Functor một cách vô điều kiện cho mọi `Function` trả null trên Java `Optional.map`**. Muốn suy luận theo luật, cần quy định miền hàm phù hợp (đặc biệt **không trả null**) và không có tác dụng phụ/ngoại lệ làm thay đổi điều quan sát.

## 11. Các luật Monad của `flatMap`

`flatMap` trong Java gắn với cách hiểu **Monad** cho kiểu tùy chọn: nó cho phép nối một hàm `T → Optional<U>` mà vẫn giữ một tầng `Optional`.

Với hàm đơn vị `pure(x) = Optional.of(x)` cho `x` khác null, cùng các hàm `f`, `g` **thuần khiết, toàn phần và luôn trả một Optional khác null**, ta kỳ vọng:

1. **Đơn vị trái:** `pure(x).flatMap(f) == f(x)`.
2. **Đơn vị phải:** `m.flatMap(pure) == m`.
3. **Kết hợp:** `m.flatMap(f).flatMap(g) == m.flatMap(x -> f(x).flatMap(g))`.

Ở đây `==` ký hiệu **bằng nhau về giá trị**, không phải toán tử `==` so sánh tham chiếu trong Java.

### 11.1. Đơn vị trái

```java
import java.util.function.Function;

Function<Integer, Optional<Integer>> positive = n ->
        n > 0 ? Optional.of(n) : Optional.empty();

Optional<Integer> left = Optional.of(7).flatMap(positive);
Optional<Integer> right = positive.apply(7);

System.out.println(left.equals(right)); // true
```

### 11.2. Đơn vị phải

```java
Optional<Integer> m = Optional.of(7);

Optional<Integer> same = m.flatMap(Optional::of);

System.out.println(same.equals(m)); // true
```

Với `Optional.empty()`, `flatMap` cũng cho empty và không gọi mapper. Không có giá trị `null` bên trong một Optional hiện diện, nên `Optional::of` có thể nhận giá trị khi được gọi đúng qua `flatMap`.

### 11.3. Luật kết hợp

```java
Function<String, Optional<Integer>> parse =
        s -> parseInteger(s);

Function<Integer, Optional<Integer>> onlyPositive = n ->
        n > 0 ? Optional.of(n) : Optional.empty();

Optional<String> input = Optional.of("12");

Optional<Integer> left = input
        .flatMap(parse)
        .flatMap(onlyPositive);

Optional<Integer> right = input.flatMap(
        s -> parse.apply(s).flatMap(onlyPositive)
);

System.out.println(left.equals(right)); // true
```

Các luật này giúp đổi cách nhóm của **các phép tính có thể thiếu giá trị**, nhờ đó ta có thể viết pipeline dài mà không cần quan tâm mỗi bước được bọc trong bao nhiêu lần kiểm tra present.

### 11.4. Khi nào các luật không còn là bảo đảm về hành vi?

Nếu `flatMap` nhận một mapper trả `null`, Java ném `NullPointerException` chứ không xem đó là empty. Nếu mapper ghi log, tăng biến toàn cục, đọc thời gian hoặc ném ngoại lệ, một phép biến đổi đại số có thể thay đổi điều quan sát được. Vì vậy liên hệ Functor/Monad ở đây là **mô hình suy luận có điều kiện**, không phải cơ chế tự động kiểm chứng purity của Java.

## 12. `filter` và luật kết hợp điều kiện

Với predicate thuần khiết `p` và `q`:

```java
Optional<Integer> value = Optional.of(12);

Optional<Integer> steps = value
        .filter(n -> n > 0)
        .filter(n -> n % 2 == 0);

Optional<Integer> combined = value.filter(
        n -> n > 0 && n % 2 == 0
);

System.out.println(steps.equals(combined)); // true
```

Ta có thể xem hai cách viết là tương đương về **giá trị được giữ/lược bỏ**. Kỹ thuật này hữu ích khi muốn **tách điều kiện thành các hàm nhỏ dễ kiểm thử**, rồi kết hợp chúng tại nơi sử dụng.

### 12.1. Thứ tự điều kiện vẫn có thể quan trọng

```java
Optional<String> result = Optional.of("test@example.com")
        .filter(s -> !s.isEmpty())
        .filter(s -> s.contains("@"));
```

Nếu điều kiện đầu trả false, điều kiện sau không được gọi. Về giá trị boolean thuần khiết, có thể ghép bằng `&&`. Nhưng nếu predicate có tác dụng phụ hoặc ném lỗi, đổi thứ tự predicate có thể đổi **thứ tự tác dụng phụ hoặc thời điểm ngoại lệ**.

### 12.2. Predicate null không phải “điều kiện luôn sai”

```java
// Ném NullPointerException:
// Optional.empty().filter(null);
```

Java kiểm tra tham số predicate khác null; tương tự, `map(null)` và `flatMap(null)` không phải cách viết hợp lệ để biểu diễn “bỏ qua bước”. **Lambda/method reference phải là một đối tượng callback hợp lệ**, kể cả khi Optional rỗng.

## 13. Khi nào không nên dùng `Optional`?

`Optional` là công cụ biểu diễn vắng mặt, không phải giải pháp chung cho mọi trường hợp có điều kiện.

### 13.1. Không dùng empty để che mọi lỗi

```java
static Optional<String> unsafeLookup(String id) {
    try {
        return Optional.of(remoteServiceCall(id));
    } catch (Exception ex) {
        return Optional.empty(); // Che mọi lỗi của hệ thống.
    }
}
```

Đoạn trên là **phản ví dụ**: `remoteServiceCall` đại diện API mạng giả định. Nếu lỗi là timeout, từ chối quyền hoặc lỗi lập trình, trả empty làm người gọi tưởng rằng bản ghi đơn thuần không tồn tại.

Chính sách tốt hơn có thể là:

- `Optional<T>` cho tình huống **không tìm thấy là bình thường**.
- `Result<T,E>`/`Either<E,T>` cho lỗi dự kiến có nguyên nhân và cần xử lý.
- Ngoại lệ cho lỗi bất thường hoặc lỗi kỹ thuật theo hợp đồng thư viện.

### 13.2. Không dùng `Optional<List<T>>` nếu chỉ có “rỗng” và “có phần tử”

Nếu phương thức truy vấn luôn có thể trả **một danh sách**, và “không có phần tử” chỉ là danh sách rỗng, kiểu:

```java
List<Customer> findActiveCustomers();
```

thường đơn giản hơn:

```java
Optional<List<Customer>> findActiveCustomers();
```

Tuy nhiên, nếu ứng dụng cần phân biệt “chưa tải danh sách” với “đã tải và danh sách rỗng”, `Optional<List<T>>` có thể mang ý nghĩa thật. Lựa chọn phụ thuộc miền dữ liệu, không phải quy tắc cấm tuyệt đối.

### 13.3. Không lạm dụng `Optional` làm field hoặc tham số ở mọi nơi

`Optional` được Java thiết kế đặc biệt hữu ích như **kiểu trả về** của phương thức khi cần thể hiện không có kết quả. Nó không phải lúc nào cũng phù hợp để lưu trong mọi field, truyền qua mọi constructor, serialize vào JSON hay làm khóa của một mô hình dữ liệu.

Nếu framework, thư viện mapping/serialization hoặc hợp đồng API đang dùng có quy ước rõ, hãy theo quy ước đó; tránh đổi hàng loạt mọi trường nullable thành `Optional<T>` mà không xét khả năng tương thích và sự đơn giản.

### 13.4. `Optional` không làm đối tượng bên trong bất biến

```java
import java.util.ArrayList;
import java.util.List;

List<String> shared = new ArrayList<>();
Optional<List<String>> wrapped = Optional.of(shared);

shared.add("A");

System.out.println(wrapped.get()); // [A]
```

Tính chất value-based của Optional không làm `ArrayList` trở thành bất biến. Khi cần snapshot, phải **sao chép dữ liệu vào cấu trúc phù hợp** trước khi bọc nó.

## 14. Tích hợp với Stream API

Một danh sách kết quả tùy chọn có thể chứa nhiều `Optional.empty()`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

List<String> rawIds = Arrays.asList("10", "abc", "30");

List<Optional<Integer>> parsed = rawIds.stream()
        .map(s -> parseInteger(s))
        .collect(Collectors.toList());
```

Nếu muốn **giữ các giá trị parse thành công và bỏ các empty**, cách viết phụ thuộc phiên bản Java.

### 14.1. Java 8: lọc present rồi lấy giá trị

```java
List<Integer> numbers = rawIds.stream()
        .map(s -> parseInteger(s))
        .filter(Optional::isPresent)
        .map(Optional::get)
        .collect(Collectors.toList());

System.out.println(numbers); // [10, 30]
```

Ở đây `get()` chỉ được gọi **sau bước `filter(Optional::isPresent)` trên cùng pipeline**, nên các giá trị đi tới bước đó đều hiện diện. Dù vậy, đây là mô hình đọc hơi dài, và không nên tách `get()` khỏi kiểm tra present nếu không có bảo đảm tương ứng.

### 14.2. Java 9 trở lên: `Optional.stream()`

Từ **Java 9**, `Optional.stream()` chuyển:

```text
Optional.of(x)  -> Stream.of(x)
Optional.empty  -> Stream.empty()
```

Vì vậy:

```java
List<Integer> numbers = rawIds.stream()
        .map(s -> parseInteger(s))
        .flatMap(Optional::stream)
        .collect(Collectors.toList());

System.out.println(numbers); // [10, 30]
```

Lưu ý: `flatMap` trong đoạn này là **`Stream.flatMap`**, không phải `Optional.flatMap`. Hai phương thức cùng biểu diễn thao tác nối/loại bớt lớp container, nhưng chúng hoạt động trên **hai kiểu container khác nhau**:

- `Optional.flatMap` nhận `T → Optional<U>`.
- `Stream.flatMap` nhận `T → Stream<U>`.

Việc `Optional.stream()` tạo Stream 0 hoặc 1 phần tử giúp kết nối hai thế giới này một cách rõ ràng.

### 14.3. Nếu thiếu dữ liệu là lỗi, đừng âm thầm bỏ phần tử

Ví dụ trên bỏ chuỗi `"abc"` và chỉ lấy `10`, `30`. Điều đó phù hợp khi yêu cầu là “lấy những giá trị hợp lệ”. Nếu yêu cầu là “mọi ID trong file phải hợp lệ”, bỏ `abc` làm mất vị trí lỗi và có thể che lỗi nhập liệu. Khi đó, hãy trả **kết quả xác thực kèm lỗi** hoặc dừng với một lỗi được mô tả rõ.

## 15. Java 8, Java 9 và Java 11: các API liên quan

| API | Phiên bản | Vai trò |
|---|---|---|
| `Optional.map`, `flatMap`, `filter` | Java 8 | Biến đổi, nối phép tính tùy chọn, lọc |
| `Optional.of`, `ofNullable`, `empty` | Java 8 | Tạo giá trị tùy chọn |
| `Optional.isPresent`, `ifPresent`, `get` | Java 8 | Kiểm tra và tiêu thụ |
| `Optional.orElse`, `orElseGet`, `orElseThrow(Supplier)` | Java 8 | Fallback hoặc ném lỗi |
| `Optional.stream` | Java 9 | Chuyển Optional thành Stream 0/1 phần tử |
| `Optional.or(Supplier<Optional<T>>)` | Java 9 | Tìm Optional dự phòng một cách lười |
| `Optional.ifPresentOrElse` | Java 9 | Hai nhánh hành động có/không |
| `Optional.isEmpty` | Java 11 | Kiểm tra trạng thái rỗng |
| `Optional.orElseThrow()` không tham số | Java 10 | Lấy hoặc ném `NoSuchElementException` |

**Không nên nhầm** `Optional.isEmpty()` của Java 11 với `String.isEmpty()` đã có từ trước, và không nên dùng `Optional.stream()` trong mã bắt buộc chạy Java 8 nếu chưa có phương án tương đương.

### 15.1. `or` khác `orElse`

Từ Java 9:

```java
Optional<String> primary = Optional.empty();

Optional<String> fallback = primary.or(
        () -> Optional.of("guest")
);

System.out.println(fallback); // Optional[guest]
```

`or` trả **một Optional**, không mở container; supplier chỉ được gọi nếu Optional ban đầu rỗng và phải trả một **Optional khác null**. Ngược lại, `orElse` trả giá trị `T` và biểu thức fallback của nó được đánh giá theo quy tắc gọi phương thức Java.

## 16. Kiểm thử `map`, `flatMap` và `filter`

Khi viết API dùng Optional, không chỉ kiểm tra đường đi dữ liệu “đẹp”. Tối thiểu nên kiểm tra:

1. **Có giá trị:** mapper được gọi với giá trị đúng.
2. **Không có giá trị:** callback không chạy, kết quả vẫn empty.
3. **`map` trả null:** kết quả là empty.
4. **`flatMap` trả empty:** kết quả là empty, không lồng Optional.
5. **`flatMap` trả null:** Java ném `NullPointerException`.
6. **`filter` trả false:** giá trị bị loại; true thì giữ.
7. **Callback ném lỗi:** lỗi được truyền ra, không bị biến thành empty ngoài ý muốn.
8. **Không có tác dụng phụ ngoài hợp đồng:** không gọi repository hoặc gửi thông báo khi pipeline đã rỗng.

### 16.1. Test bước biến đổi bị bỏ qua khi empty

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

Optional<Integer> result = Optional.<String>empty()
        .map(s -> {
            calls.incrementAndGet();
            return s.length();
        });

if (result.isPresent() || calls.get() != 0) {
    throw new AssertionError("Callback phải được bỏ qua");
}
```

Trong kiểm thử, biến đếm là một **công cụ quan sát**. Nó không phải ví dụ khuyến khích viết callback có side effect trong xử lý nghiệp vụ.

### 16.2. Test `flatMap` không tạo lồng Optional

```java
Optional<Integer> parsed = Optional.of("5")
        .flatMap(s -> parseInteger(s));

if (!parsed.equals(Optional.of(5))) {
    throw new AssertionError("Parse sai kết quả");
}
```

### 16.3. Test luật hợp thành và sự khác biệt null

```java
Optional<String> input = Optional.of("  A  ");

Optional<Integer> a = input
        .map(String::trim)
        .map(String::length);

Optional<Integer> b = input.map(
        s -> s.trim().length()
);

if (!a.equals(b)) {
    throw new AssertionError("Luật hợp thành bị vi phạm");
}
```

Phép so sánh có ý nghĩa với các hàm thuần khiết luôn trả giá trị phù hợp. Ở phần Functor, ta đã thấy một trường hợp cố ý trả `null` khiến hai cách hợp thành **không tương đương** với Java `Optional.map`.

### 16.4. Kiểm tra trường hợp null mapper một cách chủ động

```java
boolean rejected = false;

try {
    Optional.of("A").flatMap(s -> null);
} catch (NullPointerException expected) {
    rejected = true;
}

if (!rejected) {
    throw new AssertionError("flatMap phải từ chối null Optional");
}
```

Mã test này xác minh **hợp đồng API**, không phải gợi ý nên trả null từ một phương thức đã khai báo `Optional<T>`.

## 17. Các sai lầm thường gặp

| Sai lầm | Vì sao sai hoặc thiếu rõ ràng | Cách tốt hơn |
|---|---|---|
| `optional.map(f)` với `f: T → Optional<U>` rồi để kết quả lồng | Tạo `Optional<Optional<U>>` | Dùng `flatMap(f)` |
| `flatMap(x -> null)` để biểu diễn vắng mặt | Vi phạm hợp đồng, ném `NullPointerException` | Trả `Optional.empty()` |
| Nghĩ `map` luôn biến lỗi thành empty | Ngoại lệ từ callback vẫn được ném | Xử lý lỗi theo hợp đồng riêng |
| Gọi `get()` ngay sau mỗi bước | Có thể ném `NoSuchElementException` | Ghép pipeline; tiêu thụ ở ranh giới |
| Dùng `filter` rồi cần biết lý do bị loại | Empty không mang lý do | Dùng validation/`Result` |
| `orElse(expensiveFallback())` dù thường có dữ liệu | Fallback được đánh giá trước lời gọi | Dùng `orElseGet` nếu cần lazy |
| Đưa I/O vào `map` chỉ vì cú pháp ngắn | Callback có side effect, khó suy luận | Tách bước biến đổi và bước I/O |
| Tin rằng `Optional<T>` làm `T` bất biến | Đối tượng bên trong vẫn có thể mutable | Defensive copy hoặc value object |
| Dùng `Optional` cho mọi field/collection | Phức tạp hóa API không cần thiết | Chọn theo hợp đồng miền dữ liệu |
| Áp dụng luật Functor bất chấp mapper trả null | `map` có ngữ nghĩa ofNullable ở mỗi bước | Dùng hàm total, pure, non-null |

### 17.1. Một quy tắc rất ngắn để nhớ

```text
Đầu vào là Optional<T>:

T -> U             dùng map
T -> Optional<U>   dùng flatMap
T -> boolean       dùng filter để giữ/bỏ T
```

Nếu một API không đúng ba hình dạng này, hãy xem lại **kiểu của callback và kiểu kết quả cần có** trước khi cố ép nó vào pipeline Optional.

## 18. Bài tập tự kiểm tra

**Câu 1.** Phân biệt `Optional.of(null)` và `Optional.ofNullable(null)`. Kết quả của từng lời gọi là gì?

**Câu 2.** Với `Optional<String> text = Optional.of("  Java  ")`, dùng `map` để trả `Optional<Integer>` chứa độ dài chuỗi sau khi `trim`.

**Câu 3.** `Optional<String> x = Optional.empty()`. Callback trong `x.map(s -> s.length())` có được gọi không? Vì sao?

**Câu 4.** Cho `parseInteger(String): Optional<Integer>`. Vì sao `raw.map(s -> parseInteger(s))` tạo kiểu lồng? Viết cách sửa.

**Câu 5.** `Optional.of("A").map(s -> null)` trả gì? So sánh với `Optional.of("A").flatMap(s -> null)`.

**Câu 6.** Với `Optional<Integer> score = Optional.of(85)`, viết pipeline chỉ giữ số trong khoảng 0..100 và lớn hơn hoặc bằng 60.

**Câu 7.** Vì sao `filter(s -> s.contains("@"))` không phù hợp khi hệ thống phải phân biệt “email không có” và “email sai định dạng”?

**Câu 8.** Một phương thức `findCustomer(id)` trả `Optional<Customer>`; `Customer.contact()` trả `Optional<Contact>`; `Contact.email()` trả `Optional<String>`. Viết pipeline để lấy email đã trim mà không tạo Optional lồng.

**Câu 9.** `Optional.of("abc").map(Integer::parseInt)` có trả empty không? Nếu không, điều gì xảy ra?

**Câu 10.** `present.orElse(createFallback())` và `present.orElseGet(() -> createFallback())` khác nhau khi `present` đã có giá trị như thế nào?

**Câu 11.** Vì sao luật `m.map(f).map(g) == m.map(g ∘ f)` có thể **không đúng** khi `f` trả null và `g` vẫn xử lý được null?

**Câu 12.** Phát biểu ba luật Monad chính cho `flatMap` dưới giả định các callback trả Optional hợp lệ, thuần khiết.

**Câu 13.** Từ `Stream<String>`, parse từng chuỗi thành `Optional<Integer>`. Trong Java 9+, hãy nêu cách chỉ giữ các số parse thành công mà không dùng `Optional.get()`.

**Câu 14.** `Optional.map` có làm phép gọi network trong mapper trở thành pure function không? Hãy giải thích.

**Câu 15.** Nếu chỉ cần trả danh sách khách hàng có thể rỗng, vì sao `List<Customer>` thường rõ hơn `Optional<List<Customer>>`?

**Câu 16.** `Optional.empty().filter(null)` có xem null như predicate trả false không? Cần phân biệt điều này với hành vi bỏ qua callback trên Optional rỗng như thế nào?

<details>
<summary>Đáp án gợi ý</summary>

1. `Optional.of(null)` ném `NullPointerException`; `Optional.ofNullable(null)` trả `Optional.empty()`.
2. `text.map(String::trim).map(String::length)`, kết quả là `Optional[4]`.
3. Không; Optional rỗng giữ empty và không gọi mapper xử lý giá trị.
4. `map` bọc kết quả `Optional<Integer>` vào Optional ngoài. Dùng `raw.flatMap(s -> parseInteger(s))`.
5. `map` trả `Optional.empty()` vì dùng ngữ nghĩa `ofNullable`. `flatMap` ném `NullPointerException` vì mapper không trả một Optional hợp lệ.
6. `score.filter(n -> n >= 0).filter(n -> n <= 100).filter(n -> n >= 60)`.
7. Cả hai tình huống thành empty; không còn thông tin phân biệt. Cần kiểu kết quả validation có lý do.
8. `findCustomer(id).flatMap(Customer::contact).flatMap(Contact::email).map(String::trim)`, có thể `filter(s -> !s.isEmpty())`.
9. Không. `Integer.parseInt("abc")` ném `NumberFormatException` và `map` không bắt lỗi này.
10. `orElse` đánh giá fallback ngay khi gọi hàm, dù kết quả không dùng; `orElseGet` chỉ gọi supplier khi Optional rỗng.
11. `map(f)` đổi null thành empty ngay, làm `g` không được gọi; hợp thành `g(f(x))` có thể nhận null và trả một giá trị khác empty.
12. Đơn vị trái `pure(x).flatMap(f) = f(x)`; đơn vị phải `m.flatMap(pure) = m`; kết hợp `m.flatMap(f).flatMap(g) = m.flatMap(x -> f(x).flatMap(g))`, hiểu dấu bằng theo giá trị.
13. `stream.map(s -> parseInteger(s)).flatMap(Optional::stream)` (Java 9+). Đây là `Stream.flatMap` phối hợp `Optional.stream`.
14. Không. Mapper vẫn có thể gọi network hoặc sửa trạng thái; Optional chỉ quản lý hai nhánh hiện diện/vắng mặt.
15. Danh sách rỗng đã biểu diễn “không có phần tử”. Chỉ dùng Optional ngoài nếu cần phân biệt **không có danh sách** với **có danh sách nhưng rỗng**.
16. Không. Tham số predicate null bị từ chối bằng `NullPointerException` dù Optional rỗng. Khi callback **hợp lệ**, nó không được gọi nếu Optional rỗng.

</details>

## Ghi nhớ

- **`map`** biến `Optional<T>` thành `Optional<U>` khi callback trả giá trị `U`; nếu callback trả `null`, kết quả trở thành empty.
- **`flatMap`** nối callback `T → Optional<U>` mà không tạo `Optional<Optional<U>>`; callback phải trả một `Optional` khác null.
- **`filter`** giữ nguyên giá trị nếu predicate đúng, hoặc biến thành empty nếu sai; nó không ghi lại nguyên nhân bị loại.
- Khi Optional rỗng, các callback **hợp lệ** của `map`, `flatMap`, `filter` không được gọi; callback ném ngoại lệ thì ngoại lệ vẫn có thể truyền ra.
- Các luật **Functor/Monad** hữu ích để suy luận về pipeline với những hàm **thuần khiết, toàn phần, không trả null/Optional null**; riêng `Optional.map` của Java cần lưu ý quy tắc `ofNullable`.
- `Optional` biểu diễn **thiếu giá trị**, không phải một hệ thống xử lý mọi lỗi. Hãy chọn kiểu lỗi có cấu trúc khi người gọi cần biết **vì sao** thao tác không thành công.
