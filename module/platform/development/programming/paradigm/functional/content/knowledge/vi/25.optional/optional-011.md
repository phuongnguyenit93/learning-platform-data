# Tránh Optional lồng nhau và phân biệt dữ liệu thiếu với lỗi nghiệp vụ

Khi một hàm **có thể không trả được giá trị**, Java thường dùng `Optional<T>` để biểu diễn hai trường hợp: **có giá trị** và **không có giá trị**. Điều này rõ hơn việc dùng `null` không được giải thích. Nhưng khi nhiều bước tra cứu được nối với nhau, ta dễ tạo ra `Optional<Optional<T>>`, hoặc tệ hơn, biến **mọi lỗi** thành `Optional.empty()`. Hai việc ấy dẫn đến những vấn đề khác nhau: **lồng cấu trúc không cần thiết** và **đánh mất ý nghĩa của thất bại**.

Ví dụ, một khách hàng không đăng ký địa chỉ giao hàng là tình huống *dữ liệu có thể thiếu*; nhưng đặt hàng khi tài khoản đã bị khóa là một **lỗi theo quy tắc nghiệp vụ**; database không truy cập được là **lỗi hạ tầng**. Nếu cả ba đều trả `Optional.empty()`, người gọi sẽ không biết nên đề nghị nhập địa chỉ, giải thích vì sao đơn bị từ chối hay thử lại khi dịch vụ hồi phục.

Bài thuộc chương **Optional** trong module **FUNCTIONAL_PROGRAMMING**. Ta sẽ sử dụng tư duy hàm thuần, hàm bậc cao, hợp thành, dữ liệu bất biến và khái niệm **Option/Monad** để quản lý tính có thể thiếu dữ liệu, đồng thời tách rành mạch các luồng lỗi nghiệp vụ và tác dụng phụ ở biên hệ thống.

> **Ngữ cảnh Java:** Phần lớn ví dụ dùng Java 17 trở lên để có thể kết hợp `record` và `sealed interface` khi cần. `Optional`, `map` và `flatMap` có từ Java 8; `Optional.or`, `ifPresentOrElse` và `stream` có từ Java 9; `isEmpty` có từ Java 11. Mỗi đoạn ví dụ được xem như một phạm vi riêng nếu khai báo lại tên kiểu.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Diễn giải chính xác `Optional<T>` là **sự hiện diện hoặc vắng mặt** của một giá trị, không phải một kiểu lỗi tổng quát.
2. Dự đoán khi nào `map` tạo `Optional<Optional<T>>` và dùng `flatMap` để **làm phẳng** mà không mất thông tin có ý nghĩa.
3. Phân biệt những luồng mà `Optional.empty()` là kết quả hợp lệ với những luồng cần **lý do thất bại**.
4. Thiết kế hợp đồng kiểu rõ cho các trường hợp **not found**, **validation error**, **business rule rejection** và **infrastructure failure**.
5. Dùng `Result`/`Either` (qua Java `sealed interface`/`record`) để biểu diễn lỗi như dữ liệu, kết hợp với `Optional` khi *không có dữ liệu* vẫn là kết quả bình thường.
6. Sử dụng `orElse`, `orElseGet`, `or`, `orElseThrow` và `ifPresentOrElse` đúng với ngữ nghĩa **eager/lazy** và tác dụng phụ.
7. Thiết kế các hàm nối nhiều bước đọc dữ liệu, tránh lạm dụng `get`, `isPresent`, `null` và `Optional` trong collection.
8. Kiểm thử từng nhánh lỗi và đánh giá các đánh đổi của mô hình hóa kiểu so với exception trong hệ thống thực tế.

## 2. Optional biểu diễn điều gì?

Về mặt mô hình, `Optional<T>` tương ứng với kiểu lựa chọn:

\[
\operatorname{Option}(T) = \operatorname{None} + \operatorname{Some}(T).
\]

Nó cho biết **có hoặc không có một giá trị thuộc kiểu T**; tự thân nó không lưu **vì sao** không có giá trị.

~~~java
import java.util.Optional;

Optional<String> known = Optional.of("An");
Optional<String> absent = Optional.empty();

System.out.println(known.isPresent()); // true
System.out.println(absent.isPresent()); // false
System.out.println(known.orElse("Khách")); // An
System.out.println(absent.orElse("Khách")); // Khách
~~~

Ba cách tạo phổ biến:

| Cách tạo | Ý nghĩa | Khi giá trị đầu vào là `null` |
|---|---|---|
| `Optional.of(value)` | Khẳng định giá trị phải hiện diện | Ném `NullPointerException` |
| `Optional.ofNullable(value)` | Chuyển nullable value sang Optional | Trả `Optional.empty()` |
| `Optional.empty()` | Tạo kết quả không có giá trị | Không có payload |

**Quy ước quan trọng:** `Optional` không chứa một giá trị `null` bên trong. Nếu cần mô hình «có một giá trị mà bản thân giá trị ấy là null», phải thiết kế kiểu khác hoặc xem lại yêu cầu miền dữ liệu.

~~~java
Optional<String> emptyFromNull =
    Optional.ofNullable(null);

System.out.println(emptyFromNull.isEmpty()); // true
~~~

### Khi nào Optional phù hợp?

Ví dụ, một phương thức tìm kiếm có thể **không thấy kết quả**:

~~~java
record Product(String id, String name) {}

static Optional<Product> findById(
    java.util.Map<String, Product> catalog,
    String id
) {
    return Optional.ofNullable(catalog.get(id));
}
~~~

Trong hợp đồng này, không tồn tại sản phẩm là một **kết quả dự kiến**. Nhưng nếu phương thức còn truy cập một dịch vụ có thể lỗi, `Optional<Product>` **không đủ để giải thích lỗi dịch vụ** trừ khi hợp đồng chọn ném exception hoặc một cơ chế lỗi khác.

## 3. Không có dữ liệu không đồng nghĩa xảy ra lỗi

Hãy phân biệt ba sự kiện:

1. **Không có dữ liệu**: địa chỉ giao hàng tùy chọn chưa được khai báo.
2. **Lỗi nghiệp vụ**: người dùng bị khóa hoặc đơn hàng vượt giới hạn được phép.
3. **Lỗi hạ tầng**: database hết kết nối, dịch vụ thanh toán timeout.

~~~text
Yêu cầu tra cứu / xử lý
           │
           ├── Có dữ liệu / xử lý thành công
           │
           ├── Không có dữ liệu (nếu hợp đồng cho phép)
           │
           ├── Từ chối do quy tắc nghiệp vụ
           │
           └── Không thể xử lý do lỗi hạ tầng
~~~

Nếu trả `Optional.empty()` cho cả ba nhánh sau, chương trình **làm mất thông tin**.

~~~java
// Phản mẫu: mọi thất bại đều biến thành "không có khách hàng".
static Optional<Customer> loadCustomerBad(String id) {
    try {
        return Optional.ofNullable(database.find(id));
    } catch (RuntimeException error) {
        return Optional.empty(); // Che cả timeout và lỗi lập trình.
    }
}
~~~

Đoạn `database.find(id)` là lời gọi minh họa, không có khai báo database trong phạm vi snippet. **Điểm cần tránh** là bắt ngoại lệ quá rộng rồi biến thành `empty`. Người gọi có thể hiểu «khách hàng không tồn tại» trong khi thực tế máy chủ không phản hồi.

### Câu hỏi chọn kiểu trả về

| Câu hỏi | Gợi ý mô hình |
|---|---|
| Vắng mặt là kết quả bình thường duy nhất cần phân biệt? | `Optional<T>` |
| Phép tính luôn tạo ra `T` nếu không có lỗi? | `T` hoặc kiểu lỗi rõ |
| Cần nói **vì sao** thao tác không thành công? | `Result<T,E>`/`Either<E,T>` |
| Vừa có trường hợp **không tìm thấy** bình thường, vừa có lỗi? | `Result<Optional<T>,E>` hoặc kiểu kết quả ba nhánh |
| Lỗi là ngoại lệ bất thường, được chính sách tầng ngoài xử lý? | Có thể dùng exception với hợp đồng rõ |

Không có một kiểu trả về tốt nhất cho mọi hệ thống. **Ý nghĩa nghiệp vụ của các nhánh** mới quyết định kiểu.

## 4. Lồng Optional xuất hiện như thế nào?

Giả sử một người dùng có thể chưa khai báo thông tin liên hệ:

~~~java
import java.util.Optional;

record Contact(String email) {}

record User(String id, Optional<Contact> contact) {}

Optional<User> maybeUser = Optional.of(
    new User("U-1", Optional.of(new Contact("a@example.com")))
);
~~~

Ta muốn lấy email nếu cả user lẫn contact đều hiện diện. Nếu dùng `map` với một hàm **trả Optional**, ta có hai tầng:

~~~java
Optional<Optional<Contact>> nested =
    maybeUser.map(User::contact);
~~~

Kiểu `Optional<Optional<Contact>>` đọc như:

- Tầng ngoài: **có user hay không**.
- Tầng trong: **user có contact hay không**.

Điều đó có thể mang ba trạng thái thực sự:

1. Không có user.
2. Có user, không có contact.
3. Có user và có contact.

Nhưng nhiều pipeline **không cần giữ lại lý do vắng mặt của từng bước**; mục tiêu chỉ là «có contact cuối cùng hay không». Khi ấy hai tầng Optional làm code rối hơn mà không tăng giá trị.

## 5. map khác flatMap ở đúng điểm nào?

Với `Optional<A>`, `map` nhận hàm \(A\rightarrow B\) và trả `Optional<B>`:

\[
\operatorname{map}:
\operatorname{Optional}(A)
\times (A\rightarrow B)
\rightarrow \operatorname{Optional}(B).
\]

~~~java
Optional<String> name = Optional.of("An");

Optional<Integer> length =
    name.map(String::length);

System.out.println(length.orElse(-1)); // 2
~~~

Khi hàm truyền vào **trả Optional<B>**, `map` sẽ bọc kết quả ấy thành một tầng Optional nữa:

~~~java
static Optional<Integer> parsePositive(String text) {
    try {
        int number = Integer.parseInt(text);
        return number > 0
            ? Optional.of(number)
            : Optional.empty();
    } catch (NumberFormatException invalid) {
        return Optional.empty();
    }
}

Optional<String> text = Optional.of("42");

Optional<Optional<Integer>> nested =
    text.map(value -> parsePositive(value));
~~~

Ví dụ giả định phương thức `parsePositive` và mã gọi nằm trong cùng một class. Kết quả lồng nhau là **hệ quả trực tiếp của kiểu trả về của mapper**. Ở đây `parsePositive` được hiểu là bộ lọc «có số nguyên dương hợp lệ hay không», nên chủ động gộp chuỗi sai định dạng và số không dương vào nhánh rỗng. **Nếu người gọi cần biết đầu vào sai vì lý do gì, hãy trả `Result<Integer,ParseError>` thay vì `Optional<Integer>`.**

Với `flatMap`, Java kỳ vọng mapper đã trả một `Optional<B>` và **không bọc thêm tầng**:

\[
\operatorname{flatMap}:
\operatorname{Optional}(A)
\times (A\rightarrow\operatorname{Optional}(B))
\rightarrow\operatorname{Optional}(B).
\]

~~~java
Optional<Integer> flat =
    text.flatMap(value -> parsePositive(value));

System.out.println(flat.orElse(-1)); // 42
~~~

**Quy tắc thực dụng:**

- Mapper trả giá trị thường `B` → dùng `map`.
- Mapper trả `Optional<B>` → thường dùng `flatMap`.

Đây là cùng ý tưởng **bind/flatMap của Monad**: nối các phép tính có ngữ cảnh «có thể thiếu giá trị» mà không sinh thêm một vỏ bọc ở mỗi bước.

## 6. Làm phẳng hai tầng Optional tường minh

Nếu API đã đưa cho bạn `Optional<Optional<T>>` và **thật sự chỉ cần kết quả cuối có/không**, có thể:

~~~java
import java.util.Optional;

Optional<Optional<String>> nested =
    Optional.of(Optional.of("hello"));

Optional<String> flattened =
    nested.flatMap(inner -> inner);

System.out.println(flattened.orElse("none")); // hello
~~~

Một cách diễn đạt khác là:

~~~java
Optional<String> same =
    nested.flatMap(java.util.function.Function.identity());
~~~

Hàm `Function.identity()` chỉ trả đối số đầu vào; ở đây đối số là một `Optional<String>`. Nên chọn cách dễ đọc cho nhóm phát triển.

### Bảng các trường hợp

| Giá trị đầu vào | Sau làm phẳng | Có mất phân biệt không? |
|---|---|---|
| `Optional.empty()` | `Optional.empty()` | Có thể mất nhánh «không có lớp ngoài» |
| `Optional.of(Optional.empty())` | `Optional.empty()` | Có thể mất nhánh «lớp trong trống» |
| `Optional.of(Optional.of("A"))` | `Optional.of("A")` | Không mất nội dung "A" |

Nếu hai loại vắng mặt **có ý nghĩa khác nhau trong miền dữ liệu**, đừng làm phẳng một cách máy móc. Hãy đặt tên cho các trường hợp bằng kiểu rõ ràng, thay vì bắt người đọc đoán trạng thái theo số tầng `Optional`.

## 7. Chuỗi tra cứu nhiều bước: ưu tiên flatMap

Giả sử một hệ thống có thể không có người dùng, người dùng có thể không có profile, và profile có thể không có địa chỉ:

~~~java
import java.util.Optional;

record Address(String city) {}
record Profile(Optional<Address> address) {}
record Account(Optional<Profile> profile) {}

static Optional<String> city(Optional<Account> maybeAccount) {
    return maybeAccount
        .flatMap(Account::profile)
        .flatMap(Profile::address)
        .map(Address::city);
}
~~~

~~~java
Account complete = new Account(
    Optional.of(new Profile(
        Optional.of(new Address("Hà Nội"))
    ))
);

System.out.println(
    city(Optional.of(complete)).orElse("Chưa có")
); // Hà Nội

System.out.println(
    city(Optional.empty()).orElse("Chưa có")
); // Chưa có
~~~

Pipeline biểu đạt: **nếu bước trước có giá trị thì chạy bước kế tiếp; nếu không có thì dừng việc ánh xạ và giữ trạng thái vắng mặt**. Ta không cần `isPresent`, `get` hoặc một cây `if` lồng nhau.

### Khi nào nên thay đổi mô hình dữ liệu?

Nếu một `Account` luôn bắt buộc có `Profile`, đừng khai báo `Optional<Profile>` chỉ vì «đề phòng null». Hãy biểu diễn invariant bằng:

~~~java
record Account(Profile profile) {
    Account {
        java.util.Objects.requireNonNull(profile);
    }
}
~~~

Việc **đặt Optional ở đúng nơi dữ liệu có thể thiếu theo nghiệp vụ** giúp giảm lồng ghép từ gốc, không chỉ dựa vào `flatMap` để làm sạch hậu quả.

## 8. Optional.map và null: không nên cố ý dùng

Java `Optional.map` dùng ngữ nghĩa tương đương `ofNullable` cho kết quả mapper, nên **mapper trả null sẽ cho Optional.empty()**:

~~~java
Optional<String> name = Optional.of("An");

Optional<String> mapped =
    name.map(_name -> null);

System.out.println(mapped.isEmpty()); // true
~~~

Điều này có thể che lỗi trong một mapper vốn **được kỳ vọng phải trả giá trị**:

~~~java
// Có thể vô tình biến bug "trả null" thành "không có dữ liệu".
Optional<String> display =
    maybeUser.map(user -> legacyService.displayName(user));
~~~

Ngược lại, mapper của `flatMap` **phải trả một Optional không null**. Nếu mapper trả `null` thay vì `Optional.empty()`, Java ném `NullPointerException`:

~~~java
Optional.of("x")
    .flatMap(value -> Optional.<String>empty()); // Hợp lệ.

// Optional.of("x").flatMap(value -> null);
// Ném NullPointerException.
~~~

**Nguyên tắc:** đừng tạo các hàm công khai với hợp đồng mơ hồ «thỉnh thoảng trả null, thỉnh thoảng Optional». Nếu buộc phải tích hợp API nullable cũ, chuyển đổi một lần ở **biên** bằng `Optional.ofNullable` rồi giữ các tầng sau nhất quán.

## 9. Không phải mọi Optional lồng nhau đều sai

Một `Optional<Optional<T>>` có thể cố ý biểu diễn ba trạng thái:

1. **Không áp dụng thay đổi**.
2. **Có áp dụng và muốn xóa giá trị hiện tại**.
3. **Có áp dụng và đặt giá trị mới**.

Ví dụ một bản vá (*patch*) cấu hình:

~~~java
record PatchRequest(
    java.util.Optional<java.util.Optional<String>> nicknameChange
) {}
~~~

Theo quy ước kỹ thuật:

- `Optional.empty()`: không đề cập nickname.
- `Optional.of(Optional.empty())`: yêu cầu xóa nickname.
- `Optional.of(Optional.of("An"))`: yêu cầu đặt "An".

**Về logic có ba trạng thái**, nhưng việc đặt chúng vào hai tầng Optional khiến API khó hiểu và dễ vô tình `flatMap` làm mất khác biệt.

Một kiểu có tên rõ tốt hơn:

~~~java
sealed interface NicknameUpdate
    permits KeepNickname, ClearNickname, SetNickname {}

record KeepNickname() implements NicknameUpdate {}
record ClearNickname() implements NicknameUpdate {}
record SetNickname(String value) implements NicknameUpdate {
    SetNickname {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "nickname must not be blank"
            );
        }
    }
}
~~~

Đây là một **sum type/ADT** với ba nhánh được đặt tên. Compiler giúp người gọi nhận diện từng trường hợp; không cần nhớ tầng Optional nào biểu diễn hành động gì.

### Không dùng Optional lồng nhau làm đường lỗi

`Optional.empty()` ở tầng ngoài không nên tùy tiện đại diện cho «database lỗi», còn `Optional.empty()` ở tầng trong đại diện cho «không có dữ liệu». Sự phân biệt ấy không tự thể hiện trong kiểu và rất dễ bị bỏ qua. **Dùng kiểu lỗi có nhãn** sẽ đáng tin cậy hơn.

## 10. Hợp đồng tra cứu: không tìm thấy khác thất bại

Xét repository:

~~~java
interface CustomerRepository {
    Optional<Customer> findById(String id);
}
~~~

Chữ ký này đủ rõ **nếu** hợp đồng là: repository thành công khi tra cứu; nếu ID không tồn tại thì trả `empty`; lỗi hạ tầng được xử lý bằng một cơ chế khác, chẳng hạn ném exception chuyên biệt.

Nếu nhóm muốn **lỗi hạ tầng hiện ra trong kiểu trả về**, hãy thay chữ ký:

~~~java
interface CustomerRepository {
    Result<Optional<Customer>, RepositoryError> findById(String id);
}
~~~

Giờ ta có:

\[
\operatorname{Result}(\operatorname{Optional}(Customer), RepositoryError).
\]

Đọc là:

- `Ok(Some(customer))`: đã tra cứu thành công và tìm thấy.
- `Ok(None)`: đã tra cứu thành công nhưng không có khách hàng.
- `Err(error)`: không thể hoàn tất tra cứu đúng hợp đồng.

Mô hình này **không phải Optional lồng nhau**; nó là hai ngữ cảnh có ý nghĩa khác nhau: *tính hiện diện của dữ liệu* và *kết quả thành công/thất bại của tác vụ*.

## 11. Xây dựng Result/Either đơn giản bằng Java

Java chuẩn **không cung cấp `Result<T,E>` tổng quát** tương đương một số thư viện functional. Ta có thể mô hình hóa bằng `sealed interface` và `record` (Java 17+):

~~~java
import java.util.Objects;

sealed interface Result<T, E> permits Ok, Err {}

record Ok<T, E>(T value) implements Result<T, E> {
    Ok {
        Objects.requireNonNull(value, "value");
    }
}

record Err<T, E>(E error) implements Result<T, E> {
    Err {
        Objects.requireNonNull(error, "error");
    }
}
~~~

Ví dụ:

~~~java
enum RepositoryError {
    TIMEOUT,
    UNAVAILABLE,
    ACCESS_DENIED
}

record Customer(String id, boolean active) {}

Result<Optional<Customer>, RepositoryError> found =
    new Ok<>(
        Optional.of(new Customer("C-1", true))
    );

Result<Optional<Customer>, RepositoryError> absent =
    new Ok<>(Optional.empty());

Result<Optional<Customer>, RepositoryError> failed =
    new Err<>(RepositoryError.TIMEOUT);
~~~

Ba giá trị trên **khác nhau theo cấu trúc**; không mất thông tin do cùng một `Optional.empty()`.

### Tại sao sealed interface có lợi?

`Result` chỉ cho phép hai hiện thực `Ok` và `Err` trong phạm vi đã khai báo. Người thiết kế có thể bổ sung thao tác ghép, phân nhánh và kiểm thử đầy đủ. Nếu muốn một hàm trả cả thành công/không tìm thấy/lỗi, cũng có thể tạo **ba record riêng** theo kiểu miền thay vì `Result<Optional<T>,E>`.

**Cẩn trọng:** `Result` ở đây là mẫu tối giản. Các thư viện production có thể cung cấp `map`, `flatMap`, `mapError`, quy tắc variance và các phương thức tiện ích khác. Không nên tạo framework monad phức tạp chỉ vì một phương thức tra cứu nhỏ.

## 12. Khi nào dùng Result<Optional<T>,E>?

Mẫu này hữu ích khi:

- **Không tìm thấy** là kết quả hợp lệ, không đồng nghĩa thao tác thất bại.
- Việc đọc dữ liệu có thể bị lỗi và **người gọi cần phân biệt để quyết định**.
- Một quy trình cần giữ lỗi hạ tầng cụ thể để thử lại, giám sát hoặc hiển thị thông báo khác.

Ví dụ, với cùng một kết quả tra cứu, người gọi muốn diễn giải như sau:

| Trạng thái của `Result<Optional<Customer>,RepositoryError>` | Thông báo thích hợp |
|---|---|
| `Ok(Optional.of(customer))` | "Đã tìm thấy: " kèm ID |
| `Ok(Optional.empty())` | "Không có khách hàng" |
| `Err(RepositoryError.TIMEOUT)` | "Không thể tra cứu vì quá thời gian" |

Nếu phân nhánh thủ công qua `instanceof`, Java có thể yêu cầu nhiều phép ép kiểu generic thiếu an toàn; đặc biệt không nên viết `instanceof Ok<T,E>` với tham số kiểu không thể kiểm tra ở runtime. Thay vì lặp code kiểm tra kiểu ở mọi vị trí, **đưa phép phân nhánh thành một phương thức `fold` của `Result`**. Phương thức ấy nhận hai callback có kiểu rõ ràng: một callback cho thành công và một callback cho lỗi. Mục tiếp theo cung cấp một phiên bản hoàn chỉnh có thể tái sử dụng.

## 13. Result có fold rõ ràng mà không cần ép kiểu

Để tránh ép kiểu generic, ta thiết kế phương thức abstract trong `Result` và triển khai tại mỗi record. Đây là một phiên bản **độc lập, hoàn chỉnh**, thay cho mẫu tối giản ở mục 11 khi cần API có thể biên dịch và dùng lại:

~~~java
import java.util.Objects;
import java.util.function.Function;

sealed interface Result<T, E>
    permits Ok, Err {

    <R> R fold(
        Function<? super T, ? extends R> onOk,
        Function<? super E, ? extends R> onErr
    );
}

record Ok<T, E>(T value) implements Result<T, E> {
    Ok {
        Objects.requireNonNull(value);
    }

    @Override
    public <R> R fold(
        Function<? super T, ? extends R> onOk,
        Function<? super E, ? extends R> onErr
    ) {
        return onOk.apply(value);
    }
}

record Err<T, E>(E error) implements Result<T, E> {
    Err {
        Objects.requireNonNull(error);
    }

    @Override
    public <R> R fold(
        Function<? super T, ? extends R> onOk,
        Function<? super E, ? extends R> onErr
    ) {
        return onErr.apply(error);
    }
}
~~~

Sử dụng:

~~~java
Result<Optional<Customer>, RepositoryError> lookup =
    new Ok<>(Optional.empty());

String message = lookup.fold(
    maybeCustomer -> maybeCustomer
        .map(customer -> "Tìm thấy " + customer.id())
        .orElse("Không tìm thấy"),
    error -> "Lỗi repository: " + error
);

System.out.println(message); // Không tìm thấy
~~~

`fold` tách hai nhánh **thành công** và **lỗi** mà không dùng `instanceof`/cast trong code nghiệp vụ. Khi nhánh thành công chứa Optional, ta tiếp tục xử lý **có/không có dữ liệu** bằng `map`/`orElse`.

**Điểm mấu chốt:** Không bắt buộc phải chọn giữa Optional và Result. Chúng biểu diễn **hai chiều thông tin khác nhau**, có thể kết hợp nếu hợp đồng yêu cầu.

## 14. Từ lỗi nghiệp vụ đến kiểu có tên

Ví dụ một tác vụ **đặt hàng** cần khách hàng tồn tại, còn hoạt động và đơn hàng không vượt giới hạn:

~~~java
sealed interface OrderError
    permits CustomerMissing, AccountBlocked, LimitExceeded {}

record CustomerMissing(String customerId)
    implements OrderError {}

record AccountBlocked(String customerId)
    implements OrderError {}

record LimitExceeded(long limitCents, long requestedCents)
    implements OrderError {}

record OrderAccepted(String customerId, long totalCents) {}
~~~

Ta có thể viết một hàm **nghiệp vụ thuần** nhận khách hàng và tổng tiền:

~~~java
static Result<OrderAccepted, OrderError> decideOrder(
    Customer customer,
    long requestedCents,
    long limitCents
) {
    if (!customer.active()) {
        return new Err<>(new AccountBlocked(customer.id()));
    }
    if (requestedCents < 0 || requestedCents > limitCents) {
        return new Err<>(
            new LimitExceeded(limitCents, requestedCents)
        );
    }
    return new Ok<>(
        new OrderAccepted(customer.id(), requestedCents)
    );
}
~~~

Khi không tìm thấy khách hàng, **quy trình đặt hàng** có thể coi đó là lỗi nghiệp vụ, mặc dù **phép tra cứu** coi nó là tình huống vắng mặt bình thường.

Vì thế:

- Ở tầng repository: `Optional<Customer>` có thể là đúng.
- Ở tầng lệnh «đặt hàng cho khách hàng bắt buộc tồn tại»: `CustomerMissing` là lỗi có tên.

**Cùng một sự kiện thực tế nhưng ý nghĩa thay đổi theo ngữ cảnh.** Không nên quyết định tất cả trường hợp thiếu dữ liệu đều là lỗi, cũng không nên quyết định mọi trường hợp không tìm thấy đều là kết quả hợp lệ.

## 15. Chuyển Optional.empty thành lỗi ở đúng ranh giới

Một helper để yêu cầu dữ liệu bắt buộc có thể chuyển Optional thành Result:

~~~java
import java.util.Optional;
import java.util.function.Supplier;

static <T, E> Result<T, E> requireValue(
    Optional<T> maybeValue,
    Supplier<? extends E> error
) {
    return maybeValue.<Result<T, E>>map(
        value -> new Ok<>(value)
    ).orElseGet(
        () -> new Err<>(error.get())
    );
}
~~~

Sử dụng:

~~~java
Optional<Customer> lookup = Optional.empty();

Result<Customer, OrderError> requiredCustomer =
    requireValue(
        lookup,
        () -> new CustomerMissing("C-404")
    );
~~~

`error` là `Supplier` để **chỉ tạo lỗi khi thật sự không có dữ liệu**. Không phải mọi trường hợp `empty` đều cần chuyển thành lỗi; chỉ làm vậy khi **hợp đồng của thao tác đang thực hiện yêu cầu giá trị phải tồn tại**.

### Vì sao không dùng orElseThrow ở mọi nơi?

~~~java
Customer customer = lookup.orElseThrow(
    () -> new IllegalArgumentException("Missing customer")
);
~~~

Đoạn này hợp lệ khi tầng gọi chọn **exception-based error handling**. Nhưng nếu lỗi mất khách hàng là kết quả dự kiến cần hiển thị hoặc tổng hợp cùng lỗi nghiệp vụ khác, `Result` có thể giúp luồng xử lý hiển thị ngay trong chữ ký.

## 16. Dùng Optional.orElse đúng với eager evaluation

Hai lời gọi sau khác nhau về **thời điểm tính mặc định**:

~~~java
Optional<String> maybeName = Optional.of("An");

String name1 = maybeName.orElse(buildDefaultName());
String name2 = maybeName.orElseGet(
    () -> buildDefaultName()
);
~~~

`orElse(defaultValue)` nhận **giá trị đối số đã được tính**; Java phải đánh giá `buildDefaultName()` trước khi gọi `orElse`, ngay cả khi Optional đã có "An". `orElseGet(supplier)` chỉ gọi supplier khi Optional rỗng.

Một ví dụ tự chứa:

~~~java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

String eager = Optional.of("An").orElse(
    "Guest-" + calls.incrementAndGet()
);
System.out.println(calls.get()); // 1

String lazy = Optional.of("An").orElseGet(
    () -> "Guest-" + calls.incrementAndGet()
);
System.out.println(calls.get()); // Vẫn 1.
~~~

**Nguyên tắc:** dùng `orElseGet` khi fallback có chi phí hoặc tác dụng phụ, và `orElse` khi giá trị mặc định đơn giản, đã có sẵn. Dù vậy, không nên lạm dụng fallback để che lỗi cần được phân biệt.

## 17. Optional.or: thử nguồn thay thế nhưng không che lỗi

`Optional.or` (Java 9+) nhận một `Supplier<Optional<T>>`, chỉ gọi nếu Optional hiện tại rỗng:

~~~java
Optional<String> primary = Optional.empty();

Optional<String> selected = primary.or(
    () -> Optional.of("dự phòng")
);

System.out.println(selected.orElse("không có")); // dự phòng
~~~

Điều này phù hợp với **nhiều nguồn giá trị thay thế**:

~~~java
static Optional<String> preferredLocale(
    Optional<String> requestLocale,
    Optional<String> profileLocale,
    Optional<String> appLocale
) {
    return requestLocale
        .or(() -> profileLocale)
        .or(() -> appLocale);
}
~~~

Nhưng **không nên** diễn giải `Optional.empty()` từ một nguồn là «nguồn ấy lỗi thì im lặng dùng nguồn khác», trừ khi chính sách nghiệp vụ thực sự cho phép lỗi ấy được bỏ qua và được giám sát phù hợp. `or` chỉ biểu diễn **thiếu giá trị**, không mang lỗi hạ tầng.

`or` cũng yêu cầu supplier trả **Optional không null**; nếu callback trả null, Java sẽ ném `NullPointerException`.

## 18. orElseThrow, ifPresentOrElse và xử lý ở rìa

Khi một đầu vào **bắt buộc hiện diện** theo hợp đồng:

~~~java
static String requireName(Optional<String> maybeName) {
    return maybeName.orElseThrow(
        () -> new IllegalArgumentException(
            "Tên là bắt buộc"
        )
    );
}
~~~

Lựa chọn ném exception có thể phù hợp ở **biên validation** hoặc nơi API dùng exception có chủ đích. Quan trọng là giữ đúng **loại lỗi và ngữ cảnh**.

Nếu muốn thực hiện hành động theo hai nhánh:

~~~java
Optional<String> maybeCode = Optional.of("A1");

maybeCode.ifPresentOrElse(
    code -> System.out.println("Có mã: " + code),
    () -> System.out.println("Không có mã")
);
~~~

`ifPresentOrElse` trả `void` và thường dùng ở **biên tác dụng phụ** (log, UI, gọi dịch vụ). Với logic thuần trả giá trị, `map`/`orElseGet` hoặc `Result.fold` thường dễ hợp thành hơn.

### Hạn chế Optional.get

~~~java
// Dễ lỗi nếu không chứng minh được giá trị hiện diện.
// String value = maybeCode.get();
~~~

`get()` ném `NoSuchElementException` khi Optional rỗng. Không có lý do phải viết chuỗi:

~~~java
if (maybeCode.isPresent()) {
    return maybeCode.get();
}
return "unknown";
~~~

trong khi:

~~~java
return maybeCode.orElse("unknown");
~~~

diễn đạt cùng ý định trực tiếp hơn. Tất nhiên, có những trường hợp dùng `get` sau kiểm tra hợp lệ, nhưng **không nên biến nó thành cách xử lý mặc định của Optional**.

## 19. Tại sao List<Optional<T>> thường là mùi thiết kế?

Nếu ta muốn thu các kết quả **thực sự có giá trị**, danh sách Optional thường cần được làm phẳng:

~~~java
import java.util.List;
import java.util.Optional;

List<Optional<String>> maybeNames = List.of(
    Optional.of("An"),
    Optional.empty(),
    Optional.of("Bình")
);

List<String> names = maybeNames.stream()
    .flatMap(Optional::stream)
    .toList();

System.out.println(names); // [An, Bình]
~~~

`Optional.stream()` (Java 9+) sinh stream **0 hoặc 1 phần tử**, rất thuận tiện để bỏ các giá trị trống trong pipeline. Đây là phép biến đổi:

\[
\operatorname{List}(\operatorname{Option}(T))
\rightarrow\operatorname{List}(T)
\]

khi chính sách là **bỏ các phần tử không hiện diện**.

### Khi nào không được bỏ phần tử rỗng?

Nếu mỗi vị trí trong danh sách ứng với **một dòng dữ liệu**, bỏ `Optional.empty()` có thể làm mất chỉ số và khó liên hệ lỗi với dòng gốc:

~~~java
record RowResult(int line, Optional<String> value) {}
~~~

Khi mỗi dòng cần lỗi cụ thể, nên dùng:

~~~java
record RowError(int line, String message) {}
// Một kết quả có kiểu Result<RowValue, RowError> cho từng dòng
// giữ lại cả dữ liệu và vị trí của lỗi.
~~~

Không nên tự động `flatMap(Optional::stream)` trước khi xem **việc bỏ dữ liệu có đúng ý nghĩa** hay không.

## 20. Optional trong record, field và tham số: cân nhắc hợp đồng

Java `Optional` được thiết kế chủ yếu để diễn đạt **kiểu trả về có thể không có giá trị**. Không phải lúc nào cũng cần dùng nó cho mọi field hoặc mọi tham số:

~~~java
record UserProfile(String id, Optional<String> nickname) {}
~~~

Mẫu này có thể có chủ đích, nhưng cần xét:

- Khả năng tương thích với framework serialization/ORM đang dùng.
- Chi phí thêm tầng bao bọc ở các object sống lâu.
- Constructor có cho phép chính `nickname` bằng `null` không? Nếu có, ta tạo ra **ba cách biểu diễn** thay vì hai.
- Kiểu field có thể được diễn đạt rõ hơn bằng một ADT với invariant riêng không?

Một cách giảm trạng thái không hợp lệ:

~~~java
import java.util.Objects;
import java.util.Optional;

record Profile(String id, Optional<String> nickname) {
    Profile {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(nickname, "nickname");
    }
}
~~~

Không nên khai báo `Optional` chỉ để khỏi xác định invariant miền. Nếu nickname **bắt buộc**, dùng `String nickname` có validation; nếu nickname **tùy chọn**, Optional có thể hợp lý nhưng vẫn cần thống nhất conventions của dự án.

### Đừng nhận Optional ở mọi phương thức

~~~java
// Thường dễ gọi và khó dùng sai hơn:
static String greeting(String name) {
    return "Xin chào, " + name;
}
~~~

Nếu phương thức có logic chọn mặc định, một overload nhận giá trị thường hoặc một kiểu mô hình hóa trạng thái cụ thể có thể rõ hơn ép tất cả người gọi tạo `Optional.of(...)`.

## 21. Optional với primitive: OptionalInt, OptionalLong, OptionalDouble

Với kết quả số có thể thiếu, Java có:

~~~java
import java.util.OptionalInt;
import java.util.stream.IntStream;

OptionalInt firstEven = IntStream.of(1, 3, 4, 6)
    .filter(n -> n % 2 == 0)
    .findFirst();

System.out.println(firstEven.orElse(-1)); // 4
~~~

`OptionalInt` giúp tránh boxing từ `int` sang `Integer` và giữ rõ ý nghĩa vắng mặt. Các loại tương tự `OptionalLong`, `OptionalDouble`. Chúng không có đầy đủ mọi tổ hợp API như `Optional<T>`; nếu cần chuỗi flatMap phức tạp, hãy chọn cách biểu diễn phù hợp thay vì giả định method nào cũng tồn tại.

**Không dùng số mặc định như `-1` để thay thế Optional** khi `-1` có thể là dữ liệu hợp lệ hoặc làm người đọc khó đoán «không tìm thấy» đang được mã hóa bằng số nào.

## 22. Optional và exception: hai chiến lược có thể phối hợp

Không cần biến tất cả exception thành Result; cũng không cần ép mọi lỗi đi qua exception:

| Tình huống | Một lựa chọn có cơ sở |
|---|---|
| Tra cứu thành công nhưng không thấy | `Optional.empty()` |
| Đầu vào không hợp lệ theo API (vi phạm tiền điều kiện) | `IllegalArgumentException` hoặc validation result |
| Từ chối đặt hàng là kết quả nghiệp vụ dự kiến | `Result<OrderAccepted,OrderError>` |
| Lỗi lập trình như dereference sai | Exception, sửa bug; không che bằng `empty` |
| Timeout hoặc database không phản hồi | Exception chuyên biệt hoặc `Result<Optional<T>,RepoError>` |
| API legacy trả null nếu không có | Chuyển bằng `Optional.ofNullable` ở biên |
| Thao tác bất đồng bộ có thể lỗi | `CompletableFuture<Result<Optional<T>,E>>` hoặc future hoàn tất ngoại lệ theo hợp đồng |

Đặc biệt với `CompletableFuture<Optional<T>>`, một `Optional.empty()` **không thể thay thế** việc `Future` hoàn tất bất thường vì lỗi. Nếu cần phân biệt lỗi theo kiểu, hãy dùng kiểu kết quả có nhánh lỗi rõ hoặc thiết kế xử lý ngoại lệ ở tầng ngoài.

### Không biến lỗi lập trình thành «không thấy»

~~~java
// Phản mẫu:
try {
    return Optional.of(service.read(id));
} catch (Exception any) {
    return Optional.empty();
}
~~~

`catch(Exception)` quá rộng có thể nuốt cả `NullPointerException` do bug, lỗi parse, lỗi mạng hoặc lỗi logic. Người dùng sẽ nhận thông báo sai «không tìm thấy» và hệ thống mất tín hiệu để điều tra.

## 23. Nối các phép tính Result bằng flatMap mà giữ lỗi

Mục tiêu của `flatMap` trong Result tương tự Optional: nếu đang ở nhánh `Ok`, chạy bước tiếp; nếu đang ở nhánh `Err`, **giữ lỗi** mà không chạy bước sau.

Một giao diện phong cách hàm có thể định nghĩa:

~~~java
import java.util.function.Function;

sealed interface Result<T, E> permits Ok, Err {
    <R> R fold(
        Function<? super T, ? extends R> onOk,
        Function<? super E, ? extends R> onErr
    );

    default <U> Result<U, E> flatMap(
        Function<? super T, ? extends Result<U, E>> next
    ) {
        return fold(
            next::apply,
            error -> new Err<>(error)
        );
    }
}
~~~

Ở đây `Ok` và `Err` triển khai `fold` như ví dụ hoàn chỉnh ở mục 13. Với giả định `next` không trả null và không phát sinh hiệu ứng ngoài hợp đồng:

\[
\operatorname{flatMap}(\operatorname{Ok}(a),f)=f(a)
\]

\[
\operatorname{flatMap}(\operatorname{Err}(e),f)=\operatorname{Err}(e).
\]

Đây là cách giữ nguyên **lý do thất bại** khi nối nhiều phép tính có thể lỗi. Nó khác `Optional.flatMap` ở chỗ `Optional.empty` chỉ mang thông tin *không có giá trị*, còn `Err(e)` có payload giải thích lỗi.

### Không nhầm với gom nhiều lỗi validation

Một chuỗi `Result.flatMap` thường **dừng ở lỗi đầu tiên**. Nếu nghiệp vụ cần **thu thập tất cả lỗi** (ví dụ năm trường sai trong một biểu mẫu), có thể cần một kiểu `Validation` tích lũy lỗi, một collector hoặc thuật toán khác. Không phải Monad nào cũng tự động gộp nhiều lỗi độc lập.

## 24. Case study: API tra cứu và tạo đơn

Chúng ta thiết kế hai tầng:

1. **Repository**: có thể không tìm thấy khách hàng; có thể lỗi hạ tầng.
2. **Nghiệp vụ**: nếu không tìm thấy, tạo `CustomerMissing`; nếu bị khóa, tạo `AccountBlocked`; nếu hợp lệ, tạo quyết định đặt hàng.

Kiểu dữ liệu:

~~~java
record Customer(String id, boolean active) {}

enum RepoError {
    UNAVAILABLE,
    TIMEOUT
}

sealed interface OrderError
    permits CustomerMissing, AccountBlocked, RepositoryFailure {}

record CustomerMissing(String id) implements OrderError {}
record AccountBlocked(String id) implements OrderError {}
record RepositoryFailure(RepoError cause) implements OrderError {}

record OrderDecision(String customerId, long amountInCents) {}

interface CustomerPort {
    Result<Optional<Customer>, RepoError> find(String id);
}
~~~

Một workflow theo kiểu `fold`:

~~~java
static Result<OrderDecision, OrderError> decide(
    CustomerPort port,
    String id,
    long amountInCents
) {
    Result<Optional<Customer>, RepoError> lookup = port.find(id);

    return lookup.fold(
        maybeCustomer -> maybeCustomer
            .<Result<OrderDecision, OrderError>>map(customer -> {
                if (!customer.active()) {
                    return new Err<>(new AccountBlocked(id));
                }
                return new Ok<>(
                    new OrderDecision(customer.id(), amountInCents)
                );
            })
            .orElseGet(
                () -> new Err<>(new CustomerMissing(id))
            ),
        repoError -> new Err<>(
            new RepositoryFailure(repoError)
        )
    );
}
~~~

Đoạn này **không biến timeout thành not found**. Các nhánh được giữ:

| Kết quả repository | Hành vi workflow |
|---|---|
| `Ok(Optional.of(activeCustomer))` | `Ok(OrderDecision)` |
| `Ok(Optional.of(blockedCustomer))` | `Err(AccountBlocked)` |
| `Ok(Optional.empty())` | `Err(CustomerMissing)` |
| `Err(RepoError.TIMEOUT)` | `Err(RepositoryFailure(TIMEOUT))` |

Trong hệ thống thực tế, điều kiện về số tiền, hạn mức và tính hợp lệ của ID cần được định nghĩa thêm. Ví dụ này tập trung vào **không làm mất phân biệt giữa vắng mặt và lỗi**, không phải hiện thực toàn bộ luồng đặt hàng.

### Ranh giới side effect

`port.find(id)` có thể gọi database, nên `decide` là hàm **điều phối có tác dụng phụ** nếu cổng thật truy cập I/O. Logic quyết định trên `Customer` và `amountInCents` có thể tách thành **hàm thuần** để kiểm thử không cần database:

~~~java
static Result<OrderDecision, OrderError> evaluateCustomer(
    Customer customer,
    long amountInCents
) {
    return customer.active()
        ? new Ok<>(new OrderDecision(customer.id(), amountInCents))
        : new Err<>(new AccountBlocked(customer.id()));
}
~~~

Sự phân tách này tương ứng **functional core / imperative shell**: quyết định nghiệp vụ thuần, truy cập dữ liệu tại biên và lỗi được giữ nguyên theo hợp đồng.

## 25. Kiểm thử các nhánh bằng fake repository

Ta có thể cung cấp phụ thuộc `CustomerPort` như một hàm giả; API có một phương thức trừu tượng nên có thể dùng lambda:

~~~java
CustomerPort found = id -> new Ok<>(
    Optional.of(new Customer(id, true))
);

CustomerPort missing = id ->
    new Ok<>(Optional.empty());

CustomerPort blocked = id -> new Ok<>(
    Optional.of(new Customer(id, false))
);

CustomerPort broken = id ->
    new Err<>(RepoError.TIMEOUT);
~~~

Kiểm bốn nhánh riêng:

~~~java
static void verifyWorkflow() {
    Result<OrderDecision, OrderError> ok =
        decide(
            id -> new Ok<>(Optional.of(new Customer(id, true))),
            "C-1",
            10_000
        );

    Result<OrderDecision, OrderError> missing =
        decide(id -> new Ok<>(Optional.empty()), "C-404", 10_000);

    Result<OrderDecision, OrderError> blocked =
        decide(
            id -> new Ok<>(Optional.of(new Customer(id, false))),
            "C-2",
            10_000
        );

    Result<OrderDecision, OrderError> failure =
        decide(
            id -> new Err<>(RepoError.TIMEOUT),
            "C-3",
            10_000
        );

    assert ok.fold(
        decision -> decision.customerId().equals("C-1"),
        error -> false
    );

    assert missing.fold(
        decision -> false,
        error -> error instanceof CustomerMissing
    );

    assert blocked.fold(
        decision -> false,
        error -> error instanceof AccountBlocked
    );

    assert failure.fold(
        decision -> false,
        error -> error instanceof RepositoryFailure
    );
}
~~~

Chạy chương trình với `-ea` để bật Java assertions, hoặc dùng JUnit trong dự án. Mỗi fake là một **hàm/capability được truyền rõ**, không cần thay repository toàn cục. Những kiểm thử này chỉ kiểm mẫu cụ thể; vẫn cần test integration xác minh adapter database thật phân biệt đúng **không tìm thấy** và **lỗi truy cập**.

## 26. Test Optional.flatMap và các luật liên quan

Với `Optional<T>` và các hàm thuần trả Optional, ta kỳ vọng những luật như:

**Đồng nhất trái**:

\[
\operatorname{Optional.of}(a).\operatorname{flatMap}(f)\equiv f(a).
\]

**Đồng nhất phải**:

\[
m.\operatorname{flatMap}(\operatorname{Optional::of})\equiv m.
\]

**Kết hợp**:

\[
m.\operatorname{flatMap}(f).\operatorname{flatMap}(g)
\equiv
m.\operatorname{flatMap}(x\mapsto f(x).\operatorname{flatMap}(g)).
\]

Trong Java, đây là **tương đương theo giá trị/nhánh**, không phải yêu cầu hai Optional có cùng tham chiếu đối tượng:

~~~java
import java.util.Optional;
import java.util.function.Function;

Function<Integer, Optional<Integer>> positive =
    n -> n > 0 ? Optional.of(n) : Optional.empty();

Function<Integer, Optional<String>> asText =
    n -> Optional.of("N=" + n);

Optional<Integer> m = Optional.of(5);

Optional<String> left = m.flatMap(positive).flatMap(asText);
Optional<String> right = m.flatMap(
    n -> positive.apply(n).flatMap(asText)
);

assert left.equals(right);
~~~

Các luật chỉ có ý nghĩa khi mapper tôn trọng hợp đồng Java (không trả null) và không có tác dụng phụ làm thay đổi hành vi quan sát giữa những cách nhóm. `Optional.flatMap` giúp **hợp thành tính vắng mặt**, không biến callback có side effect thành hàm thuần.

## 27. Phản mẫu thường gặp

| Phản mẫu | Vấn đề | Cách cải thiện |
|---|---|---|
| `maybe.map(x -> findOptional(x))` | Tạo `Optional<Optional<T>>` khi không cần | `flatMap` |
| Gọi `flatMap` trên mọi mapper | Mapper phải trả Optional | `map` với mapper trả giá trị thường |
| `catch(Exception) { return Optional.empty(); }` | Che lỗi hạ tầng và lỗi lập trình | Giữ loại lỗi bằng exception chuyên biệt hoặc Result |
| `Optional.empty()` để nói «từ chối nghiệp vụ» | Mất lý do từ chối | `Err(BusinessError)` |
| `Optional.of(valueMayBeNull)` | Có thể ném NPE | `ofNullable` ở biên nullable nếu null là vắng mặt hợp lệ |
| `Optional.ofNullable(null)` để biểu diễn lỗi parse | Không biết lỗi gì | `Result<T,ParseError>` hoặc exception phù hợp |
| `isPresent()` rồi `get()` khắp nơi | Lồng nhánh, dễ sót empty | `map`, `flatMap`, `orElseGet` |
| `orElse(expensiveOrSideEffect())` | Fallback chạy dù Optional có giá trị | `orElseGet` |
| Dùng `flatMap(Optional::stream)` cho mọi `List<Optional<T>>` | Có thể làm mất vị trí/hồ sơ lỗi | Giữ thông tin dòng/Result khi cần |
| `Optional<Optional<T>>` cho patch ba trạng thái | Khó đọc, dễ làm phẳng mất nhánh | ADT với các trường hợp có tên |
| Dùng Optional ở mọi field và tham số | API nặng, khó với framework | Chọn nơi vắng mặt thuộc hợp đồng |
| Kết quả hạ tầng lỗi bị đổi thành not found | Không thể retry/giám sát đúng | `Result<Optional<T>,E>` |
| `orElseThrow` cho mọi dữ liệu trống | Biến vắng mặt hợp lệ thành exception | Dùng fallback/Option khi hợp đồng cho phép |
| Dùng `Result.flatMap` để gom tất cả lỗi | Thường chỉ giữ lỗi đầu tiên | Validation tích lũy lỗi nếu nghiệp vụ cần |

## 28. Quy trình chọn kiểu trả về

Để thiết kế một hàm có thể không trả về giá trị, tự hỏi theo thứ tự:

1. **Giá trị có thể thiếu theo mô hình dữ liệu không?** Nếu không, trả `T` và bảo vệ invariant.
2. **Vắng mặt có được coi là một kết quả hợp lệ của chức năng này không?** Nếu có, `Optional<T>` có thể đủ.
3. **Hàm có thể thất bại theo lý do mà người gọi cần biết không?** Nếu có, thiết kế `Result<T,E>` hoặc exception rõ.
4. **Có cả vắng mặt bình thường và lỗi?** `Result<Optional<T>,E>` hoặc kiểu ba nhánh là ứng viên phù hợp.
5. **Các nhánh vắng mặt có khác ý nghĩa không?** Dùng các nhánh có tên; đừng để tầng Optional ngầm mã hóa ngữ nghĩa.
6. **Mapper trả kiểu gì?** `T -> U` dùng `map`; `T -> Optional<U>` dùng `flatMap`.
7. **Cần giá trị mặc định?** `orElse` cho giá trị sẵn, `orElseGet` cho fallback lười.
8. **Cần thử nguồn thay thế?** `or` phù hợp nếu đó là *vắng mặt* chứ không phải lỗi cần báo.
9. **Có side effect hay không?** Giữ I/O và xử lý exception ở biên, ưu tiên lõi quyết định thuần.
10. **Có kiểm thử đủ nhánh không?** Ít nhất phải có success, missing, business rejection và infrastructure failure khi chúng đều có thể xảy ra.

## 29. Bài tập vận dụng

**Bài 1 — Chọn map hay flatMap.** Với `Optional<User>` và `User::profile` trả `Optional<Profile>`, hãy nêu kiểu kết quả của `map` và `flatMap`.

**Bài 2 — Làm phẳng.** Viết hai cách chuyển `Optional<Optional<String>>` thành `Optional<String>`. Hai trường hợp rỗng nào sẽ bị hợp nhất?

**Bài 3 — Vắng mặt hay lỗi?** Phân loại: không có avatar, tài khoản bị khóa, tên đăng nhập sai định dạng, database timeout. Với một chức năng hiển thị profile, trường hợp nào có thể là Optional, trường hợp nào cần kiểu lỗi?

**Bài 4 — Không nuốt exception.** Sửa một hàm bắt mọi `RuntimeException` rồi trả `Optional.empty()`. Đề xuất kiểu trả về khi cần phân biệt không tìm thấy và lỗi database.

**Bài 5 — Optional.ofNullable.** `Optional.of(null)` và `Optional.ofNullable(null)` khác nhau ở điểm nào? Khi nào nên dùng từng cách?

**Bài 6 — Bẫy null trong mapper.** Mapper của `Optional.map` trả null dẫn tới gì? Mapper của `Optional.flatMap` trả null dẫn tới gì?

**Bài 7 — Bản vá ba trạng thái.** Vì sao `Optional<Optional<String>>` có thể chứa ba trạng thái hữu ích cho patch? Hãy thiết kế ADT với tên nhánh rõ ràng.

**Bài 8 — Lazy fallback.** Cho một `Optional.of("A")` và `fallback()` tăng biến đếm. So sánh số lần gọi `fallback()` khi dùng `orElse(fallback())` và `orElseGet(() -> fallback())`.

**Bài 9 — Nguồn dự phòng.** Viết một hàm chọn locale từ request → profile → app bằng `Optional.or`. Vì sao không dùng chính cơ chế ấy để che timeout của profile service?

**Bài 10 — Optional.stream.** Chuyển `List<Optional<Integer>>` thành `List<Integer>` bỏ các giá trị rỗng. Nêu tình huống không nên bỏ các vị trí rỗng.

**Bài 11 — Require value.** Viết hàm `requireValue` chuyển `Optional<T>` thành `Result<T,E>` bằng `map` và `orElseGet`. Khi nào nó cần tạo lỗi?

**Bài 12 — Tình huống đặt hàng.** Thiết kế bốn nhánh kết quả cho một workflow: tìm thấy khách hàng hoạt động, không tìm thấy, bị khóa, repository timeout. Có nên dùng một `Optional<OrderDecision>` để biểu diễn cả bốn không?

**Bài 13 — Optional trong field.** `record Profile(Optional<String> nickname)` có thể gặp trạng thái không hợp lệ nào nếu constructor không kiểm tra? Nêu cách xác thực.

**Bài 14 — Result.flatMap.** Với `Err(e)`, phép `flatMap(next)` phải làm gì? Khác với `Optional.empty()` ở thông tin nào?

**Bài 15 — Luật Optional.** Chứng minh bằng các nhánh có/không rằng `m.flatMap(Optional::of)` tương đương `m`, với `m` là một Optional hợp lệ.

**Bài 16 — Validation tích lũy.** Một form có ba trường sai và cần hiển thị cả ba thông báo cùng lúc. Vì sao chuỗi `Result.flatMap` dừng lỗi đầu tiên có thể không phù hợp?

**Bài 17 — Kiểm thử.** Liệt kê ít nhất bốn fake repository và các kiểm tra cần có để bảo đảm timeout không bao giờ biến thành «không tìm thấy».

**Bài 18 — Kiến trúc.** Phân biệt tính thuần của một hàm `evaluateCustomer` chỉ nhận dữ liệu với `decide(port,id)` gọi repository. Làm sao giảm số lượng test cần database thật?

### Gợi ý đáp án

1. `map` tạo `Optional<Optional<Profile>>`; `flatMap` tạo `Optional<Profile>`.
2. `nested.flatMap(x -> x)` hoặc `nested.flatMap(Function.identity())`. `None` ở tầng ngoài và `Some(None)` đều thành `None`.
3. Thiếu avatar có thể là vắng mặt hợp lệ. Bị khóa là lỗi/quy tắc nghiệp vụ, tên sai là validation error, timeout là lỗi hạ tầng; ý nghĩa cuối cùng phụ thuộc hợp đồng chức năng.
4. Tách không tìm thấy thành `Ok(Optional.empty())` và lỗi database thành `Err(RepositoryError)` trong `Result<Optional<T>,E>`, hoặc giữ exception chuyên biệt nếu API chọn hướng ấy.
5. `of(null)` ném `NullPointerException`, `ofNullable(null)` trả `Optional.empty()`. `of` cho giá trị bắt buộc hiện diện, `ofNullable` ở biên dữ liệu nullable.
6. `map` biến kết quả null thành Optional rỗng; `flatMap` đòi mapper trả Optional và ném `NullPointerException` nếu mapper trả null.
7. Ba trạng thái là không thay đổi, xóa, đặt giá trị. Dùng `sealed interface NicknameUpdate` với `KeepNickname`, `ClearNickname` và `SetNickname(value)`.
8. `orElse` đánh giá fallback ngay cả khi đã có "A"; `orElseGet` không gọi fallback trong trường hợp đó.
9. `request.or(() -> profile).or(() -> app)` chọn nguồn đầu tiên có giá trị. Timeout là lỗi cần xử lý/giám sát, không phải sự vắng mặt của locale.
10. `values.stream().flatMap(Optional::stream).toList()`. Không nên bỏ nếu cần giữ vị trí dòng hoặc báo lỗi gắn với từng phần tử.
11. `maybe.<Result<T,E>>map(Ok::new).orElseGet(() -> new Err<>(error.get()))`, có thể cần làm rõ suy luận generic bằng lambda. Lỗi chỉ được tạo khi Optional rỗng.
12. Không. Dùng `Ok(OrderDecision)`, `Err(CustomerMissing)`, `Err(AccountBlocked)`, `Err(RepositoryFailure(TIMEOUT))` để mỗi nhánh có ý nghĩa riêng.
13. Trường `nickname` có thể là chính `null` thay vì một Optional hợp lệ; dùng `Objects.requireNonNull(nickname)` trong compact constructor, đồng thời validate payload nếu cần.
14. Không gọi `next`, trả lại `Err(e)`; khác với Optional rỗng vì mang rõ payload lỗi `e`.
15. Nếu `m` rỗng, `flatMap` không gọi mapper và kết quả rỗng; nếu `m=Some(x)`, áp dụng `Optional.of(x)` và nhận `Some(x)`. Cả hai tương đương `m`.
16. `Result.flatMap` thường dừng khi gặp lỗi đầu, không tự tích lũy lỗi độc lập. Dùng một mô hình Validation tích lũy hoặc thu thập lỗi theo trường.
17. Fake trả `Ok(Some(active))`, `Ok(None)`, `Ok(Some(blocked))` và `Err(TIMEOUT)`; kiểm đúng nhánh kết quả, không gọi bước tiếp sau lỗi và không diễn giải timeout thành missing.
18. `evaluateCustomer` có thể thuần với đầu vào bất biến; `decide` có I/O qua port. Unit test phần quyết định với dữ liệu trực tiếp và fake port; integration test tập trung vào adapter repository thật.

## 30. Checklist thiết kế Optional và lỗi

1. **Ý nghĩa vắng mặt:** `Optional.empty()` thực sự nghĩa là «không có dữ liệu hợp lệ» hay đang che một lý do lỗi?
2. **Kiểu kết quả:** Cần `Optional<T>`, `Result<T,E>`, `Result<Optional<T>,E>` hay ADT nhiều nhánh?
3. **Mapper:** Đã chọn `map` cho `T -> U` và `flatMap` cho `T -> Optional<U>` chưa?
4. **Lồng tầng:** `Optional<Optional<T>>` có giữ phân biệt có ý nghĩa hay chỉ là tác dụng phụ của `map`?
5. **Null:** Có chuyển API nullable ở biên thay vì để null lan qua mọi hàm không?
6. **Lỗi có tên:** Not found, business rejection, validation và infrastructure failure có nhãn rõ không?
7. **Fallback:** Dùng `orElseGet` khi mặc định tốn công/có hiệu ứng, và không âm thầm fallback sau lỗi quan trọng?
8. **Exception:** Có đang catch quá rộng hoặc chuyển lỗi thành empty mà mất ngữ cảnh không?
9. **Tính thuần:** Các hàm quyết định trên dữ liệu đã tách khỏi truy cập DB/HTTP hay chưa?
10. **Chuỗi tác vụ:** Với lỗi, các bước tiếp theo có được bỏ qua đúng hợp đồng không?
11. **List/Stream:** Việc dùng `Optional.stream` có làm mất vị trí hoặc lỗi cần hiển thị không?
12. **Optional trong data model:** Có null chính ở field Optional, vấn đề framework hoặc trạng thái dư thừa không?
13. **Luật hợp thành:** Các callback `flatMap` có trả Optional/Result đúng, không dựa vào side effect ẩn không?
14. **Kiểm thử:** Đã có test tách bạch present, empty, business error và infrastructure error chưa?
15. **Sự đơn giản:** Nếu chỉ cần Optional, có đang tự xây abstraction phức tạp không; nếu cần lỗi, có đang ép Optional làm quá nhiều việc không?

**Tổng kết:** `Optional<T>` mô tả **giá trị có thể vắng mặt**; `flatMap` cho phép nối các phép tính trả Optional mà không tạo những tầng `Optional<Optional<T>>` không cần thiết. Nhưng **vắng mặt không phải đồng nghĩa với thất bại**. Lỗi quy tắc nghiệp vụ và lỗi hạ tầng nên được diễn đạt bằng exception có hợp đồng hoặc các nhánh `Result/Either` có tên rõ. Khi cần cả kết quả tra cứu hợp lệ nhưng không tìm thấy và lỗi truy cập, `Result<Optional<T>,E>` là một mô hình có cơ sở. Kết hợp đúng các kiểu ấy với hàm thuần và ranh giới I/O rõ ràng giúp giữ thông tin, kiểm thử đủ nhánh và tránh biến «không tìm thấy» thành chiếc hộp che mọi sự cố.
