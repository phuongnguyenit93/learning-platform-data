# Giá trị tùy chọn, thuộc tính đối tượng và ranh giới API hoặc lưu trữ

Một hệ thống quản lý khách hàng lưu thông tin `id`, tên hiển thị và biệt danh. Mỗi khách hàng **có thể chưa có biệt danh**; một truy vấn theo ID **có thể không tìm thấy khách hàng**; còn một yêu cầu cập nhật từng phần **có thể không gửi trường biệt danh**, gửi `null` để xóa hoặc gửi chuỗi mới để thay thế. Cả ba tình huống liên quan đến sự vắng mặt của dữ liệu, nhưng **không có cùng ý nghĩa nghiệp vụ**.

Trong Java, `Optional<T>` diễn đạt một giá trị **có mặt hoặc không có mặt**:

~~~java
import java.util.Optional;

Optional<String> nickname = Optional.of("Lan");
Optional<String> noNickname = Optional.empty();

System.out.println(nickname.orElse("Chưa đặt"));   // Lan
System.out.println(noNickname.orElse("Chưa đặt")); // Chưa đặt
~~~

`Optional` rất có ích khi một **phương thức trả về** có thể không có kết quả hợp lệ. Tuy nhiên, việc đưa `Optional` vào mọi **field**, **tham số**, **JSON DTO**, **entity ORM** hoặc **cột cơ sở dữ liệu** thường tạo thêm vấn đề: công cụ tuần tự hóa không tự hiểu ngữ nghĩa, trạng thái “không gửi field” khác “gửi null”, và `Optional` không thay thế việc thiết kế hợp đồng API hay schema lưu trữ.

Bài thuộc chương **Optional** của module **FUNCTIONAL_PROGRAMMING**. Trọng tâm là dùng tư duy **hàm thuần**, **giá trị bất biến**, **hợp thành `map`/`flatMap`**, **phân tách tác dụng phụ** và mô hình hóa dữ liệu để tránh những giả định ẩn ở ranh giới ứng dụng.

Sau bài học, bạn có thể:

- Phân biệt **không có giá trị**, **không tìm thấy entity**, **thuộc tính nullable** và **field không xuất hiện trong request**.
- Chọn lúc nào nên trả `Optional<T>`, lúc nào nên dùng DTO, kiểu miền hoặc kết quả có lỗi (`Either`/`Result`).
- Sử dụng `of`, `ofNullable`, `empty`, `map`, `flatMap`, `filter`, `orElse`, `orElseGet`, `orElseThrow`, `or` và `stream` đúng ngữ nghĩa.
- Phân tích ưu/nhược khi `Optional` là **field**, **tham số**, thành phần của `record` hoặc phần tử của collection.
- Xử lý nhất quán các ranh giới **REST/JSON**, **SQL/JPA**, **repository**, **domain model** và **service**.
- Thiết kế yêu cầu cập nhật từng phần đủ **ba trạng thái**: giữ nguyên, xóa, đặt giá trị.
- Kiểm thử tính đúng đắn và các trường hợp biên mà `Optional.empty()` có thể che giấu.

Các ví dụ dùng Java 17 trở lên. Ví dụ về JSON/JPA trình bày **hợp đồng và lớp chuyển đổi khái niệm**, không giả định framework cụ thể hay phụ thuộc thư viện chưa được nêu rõ.

## 1. `Optional<T>` biểu diễn điều gì?

Về mặt mô hình dữ liệu, `Optional<T>` giống một kiểu tổng (*sum type*) với hai nhánh:

~~~text
Optional<T>
   ├── Empty         : không có T
   └── Present(value): có một T khác null
~~~

Trong các ngôn ngữ hàm, ý tưởng này thường có tên `Maybe<T>` hoặc `Option<T>`. Java chọn tên `Optional<T>` và cung cấp phương thức để thao tác với sự hiện diện hoặc vắng mặt mà không liên tục viết `if (x != null)`.

~~~java
import java.util.Optional;

Optional<Integer> maybeAge = Optional.of(27);

int age = maybeAge
    .filter(value -> value >= 0)
    .orElseThrow(() -> new IllegalArgumentException("Tuổi không hợp lệ"));

System.out.println(age); // 27
~~~

**Giới hạn cốt lõi:** `Optional<T>` chỉ có **hai trạng thái**. Bản thân nó không chứa:

- Nguyên nhân tại sao dữ liệu vắng mặt.
- Mã lỗi và thông báo lỗi nghiệp vụ.
- Tín hiệu phân biệt **field không được gửi** và **field được gửi rõ ràng là `null`**.
- Phiên bản, nguồn gốc hay trạng thái tải dữ liệu.

Nếu những thông tin đó quan trọng, phải dùng **mô hình có nhiều nhánh hơn** hoặc các trường metadata rõ ràng.

### 1.1. Optional không phải một wrapper cho `null`

~~~java
Optional<String> absent = Optional.empty();
Optional<String> alsoAbsent = Optional.ofNullable(null);

System.out.println(absent.isEmpty());      // true
System.out.println(alsoAbsent.isPresent()); // false
~~~

`Optional` có mặt chỉ khi chứa một giá trị **khác null**. Không có “`Optional.present(null)`” hợp lệ qua API public chuẩn. Vì vậy, nếu cần phân biệt **`null` được gửi một cách có chủ đích** với **trường không xuất hiện**, một `Optional<String>` đơn lẻ không đủ.

### 1.2. Không phải mọi “giá trị mặc định” đều là “vắng mặt”

Các giá trị `0`, `false`, `""`, `List.of()` và `Optional.empty()` khác nhau:

| Biểu diễn | Ý nghĩa thường gặp | Có giống vắng mặt không? |
| --- | --- | --- |
| `0` | Số lượng thực sự bằng 0 | Không mặc nhiên |
| `false` | Thuộc tính boolean đã biết là false | Không mặc nhiên |
| `""` | Chuỗi có độ dài 0 | Chỉ nếu miền định nghĩa như vậy |
| `List.of()` | Danh sách xác định là rỗng | Thường khác “không biết danh sách” |
| `Optional.empty()` | Không có một giá trị `T` được cung cấp | Có, theo hợp đồng Optional |
| `null` | Sentinel Java có thể mang nhiều nghĩa khác nhau | Phải được định nghĩa tại ranh giới |

Thiết kế tốt không tự động đổi tất cả chuỗi rỗng hoặc số 0 thành `Optional.empty()`. Đó là **quyết định nghiệp vụ** cần kiểm tra rõ.

## 2. Bốn loại vắng mặt rất dễ bị đánh đồng

Giả sử bảng khách hàng có cột `nickname` cho phép `NULL`.

~~~text
Trường hợp A: customer id = C42 không tồn tại.
Trường hợp B: customer C42 tồn tại, nickname = NULL.
Trường hợp C: PATCH /customers/C42 không có key "nickname".
Trường hợp D: PATCH /customers/C42 có "nickname": null.
~~~

Bốn sự kiện khác nhau:

| Tình huống | Cách diễn đạt mong muốn |
| --- | --- |
| Không tìm thấy hàng/entity | `Optional<Customer>.empty()` trong API repository |
| Có entity, thuộc tính chưa có giá trị | `Customer.nickname()` trả `Optional.empty()` hoặc domain value tương ứng |
| Request cập nhật **không gửi** trường | Lệnh **giữ nguyên** thuộc tính |
| Request gửi `null` theo hợp đồng cho phép xóa | Lệnh **xóa giá trị** thuộc tính |

Với trường hợp C và D, nếu viết:

~~~java
Optional<String> requestedNickname = Optional.ofNullable(rawValue);
~~~

thì **cả hai đều thành `Optional.empty()`** khi `rawValue` là null, dù một bên không có trường và một bên có trường với giá trị null. Sự khác biệt đã **mất không thể phục hồi** từ `requestedNickname` đơn lẻ.

**Nguyên tắc:** trước khi biến nullable value thành Optional, phải xác định liệu **nguồn dữ liệu có ngữ nghĩa riêng cho “field có tồn tại hay không”**.

## 3. Tạo Optional: `empty`, `of` và `ofNullable`

Ba factory quan trọng:

~~~java
import java.util.Optional;

Optional<String> noValue = Optional.empty();
Optional<String> known = Optional.of("Java");

String possiblyNull = null;
Optional<String> converted = Optional.ofNullable(possiblyNull);
~~~

| Factory | Đầu vào | Kết quả |
| --- | --- | --- |
| `Optional.empty()` | Không cần đối số | Vắng mặt |
| `Optional.of(value)` | **Phải khác null** | Có mặt; `null` gây `NullPointerException` |
| `Optional.ofNullable(value)` | Có thể `null` | `null` thành empty, khác null thành present |

### 3.1. Không dùng `of` để chuyển dữ liệu nullable từ database

~~~java
String nicknameColumn = null;

// Ném NullPointerException:
// Optional<String> wrong = Optional.of(nicknameColumn);

Optional<String> correct = Optional.ofNullable(nicknameColumn);
~~~

`ofNullable` chính xác khi **SQL `NULL` có nghĩa là không có giá trị thuộc tính** và ta chấp nhận ánh xạ đó sang Optional.

Ngược lại, khi một invariant đòi chuỗi **luôn hiện diện**, `Optional.of` hoặc `Objects.requireNonNull` giúp **phát hiện vi phạm hợp đồng** thay vì âm thầm biến dữ liệu hỏng thành vắng mặt.

### 3.2. Không trả `null` thay vì `Optional.empty()`

~~~java
// Thiết kế sai:
// Optional<String> findNickname() { return null; }

// Thiết kế đúng:
Optional<String> findNickname() {
    return Optional.empty();
}
~~~

**Tham chiếu Optional bản thân không nên là null**. Nếu API khai báo trả `Optional<T>`, caller cần có thể gọi `.map`, `.orElse`, `.isPresent` mà không phải kiểm tra `if (optional != null)`.

### 3.3. `Optional` là kiểu bất biến nhưng không đóng băng T

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> mutableTags = new ArrayList<>(List.of("java"));
Optional<List<String>> tags = Optional.of(mutableTags);

mutableTags.add("fp");
System.out.println(tags.orElseThrow()); // [java, fp]
~~~

Không thể đổi Optional từ present sang empty, nhưng **object mà nó chứa vẫn có thể thay đổi**. Để bảo vệ cấu trúc list:

~~~java
Optional<List<String>> safeTags =
    Optional.of(List.copyOf(mutableTags));
~~~

`List.copyOf` không deep-copy phần tử mutable. Trong ví dụ phần tử là `String`, kiểu dữ liệu bất biến.

## 4. Tiêu thụ Optional: mặc định, lỗi và tác dụng phụ

Khi có `Optional<T>`, việc lựa chọn xử lý vắng mặt nên thể hiện **hợp đồng nghiệp vụ**.

~~~java
Optional<String> nickname = Optional.empty();

String display = nickname.orElse("Chưa có biệt danh");
System.out.println(display);
~~~

Một số cách phổ biến:

| Phương thức | Khi không có giá trị |
| --- | --- |
| `orElse(fallback)` | Trả giá trị đã được **đánh giá sẵn** |
| `orElseGet(supplier)` | Chỉ **gọi supplier khi empty** |
| `orElseThrow()` | Ném `NoSuchElementException` |
| `orElseThrow(exceptionSupplier)` | Tạo và ném ngoại lệ theo hợp đồng |
| `or(supplier)` | Chọn một **Optional khác** một cách lazy |
| `ifPresent(consumer)` | Chạy hành động khi present; không tạo giá trị mới |
| `ifPresentOrElse(consumer, runnable)` | Xử lý hai nhánh bằng hành động |
| `isPresent`/`isEmpty` | Hỏi trạng thái; thường cần ít hơn khi dùng `map`/`flatMap` |

### 4.1. Bẫy eager evaluation của `orElse`

~~~java
static String expensiveFallback() {
    System.out.println("Tính fallback");
    return "Khách";
}

Optional<String> present = Optional.of("Lan");

String a = present.orElse(expensiveFallback());
// Vẫn in "Tính fallback", dù a = "Lan".

String b = present.orElseGet(() -> expensiveFallback());
// Không gọi fallback; b = "Lan".
~~~

Trong Java, các đối số phương thức thường được **đánh giá trước khi gọi**. `orElse(expensiveFallback())` vì thế không lazy. Với fallback đắt, có I/O hoặc có tác dụng phụ, `orElseGet` là lựa chọn phù hợp hơn.

**Không nên** dùng việc chọn `orElseGet` để giấu một thao tác mạng trong phần tính toán thuần; hãy cân nhắc đưa việc tải dữ liệu sang tầng service/repository có trách nhiệm về hiệu ứng.

### 4.2. `orElseThrow`: vắng mặt là lỗi theo hợp đồng caller

~~~java
static String requireNickname(Optional<String> nickname) {
    return nickname.orElseThrow(
        () -> new IllegalStateException("Nickname chưa được thiết lập")
    );
}
~~~

`Optional.empty()` không phải lúc nào cũng là lỗi. Chỉ ném exception khi **ngữ cảnh gọi yêu cầu giá trị phải tồn tại**. Trong API tìm kiếm, empty có thể hoàn toàn bình thường; trong một bước nghiệp vụ bắt buộc có ID đã được xác thực, empty có thể là bất biến bị vi phạm.

### 4.3. Không lạm dụng `get()`

~~~java
// Dễ ném NoSuchElementException ngoài dự kiến:
// String value = nickname.get();

String value = nickname.orElse("Mặc định");
~~~

`get()` có thể hợp lệ khi có bằng chứng giá trị present, nhưng làm code dễ quên nhánh empty. Thường `map`, `flatMap`, `orElseGet`, `orElseThrow` hoặc pattern rõ ràng sẽ an toàn và diễn đạt ý định tốt hơn.

### 4.4. `ifPresent` là hành động, không phải phép biến đổi giá trị

~~~java
nickname.ifPresent(System.out::println);
~~~

`ifPresent` hữu dụng tại **lớp biên I/O** hoặc khi phải thực hiện hành động, nhưng kết quả là `void`. Nếu mục tiêu là tính một giá trị mới trong functional core, dùng `map`:

~~~java
Optional<Integer> length = nickname.map(String::length);
~~~

## 5. Hợp thành với `map`, `filter` và `flatMap`

Một trong những lợi ích của Optional là có thể nối các phép tính **không cần phân nhánh thủ công cho empty**.

~~~java
Optional<String> input = Optional.of("  Lan  ");

Optional<String> normalized = input
    .map(String::strip)
    .filter(name -> !name.isEmpty())
    .map(String::toUpperCase);

System.out.println(normalized.orElse("Không có")); // LAN
~~~

| Thao tác | Kiểu hàm đưa vào | Khi Optional empty |
| --- | --- | --- |
| `map` | `T -> U` | Không gọi mapper, trả empty |
| `filter` | `T -> boolean` | Không gọi predicate, trả empty |
| `flatMap` | `T -> Optional<U>` | Không gọi mapper, trả empty |

### 5.1. `map` với mapper trả `null` tự trở thành empty

~~~java
Optional<String> present = Optional.of("A");
Optional<String> changed = present.map(s -> (String) null);

System.out.println(changed.isEmpty()); // true
~~~

`Optional.map` sử dụng ngữ nghĩa tương tự `ofNullable` cho kết quả mapper. Nó **không tạo Optional chứa null**.

**Đánh đổi:** thao tác này có thể che một bug nếu mapper **không được phép trả null**. Nếu một bước xử lý bắt buộc có giá trị, nên validate và báo lỗi rõ, thay vì vô tình biến null không hợp lệ thành empty.

### 5.2. Khi nào phải dùng `flatMap`?

Giả sử:

~~~java
record Address(String city) {}
record Customer(String id, Optional<Address> address) {}

Optional<Customer> maybeCustomer = Optional.of(
    new Customer("C41", Optional.of(new Address("Đà Nẵng")))
);
~~~

Nếu:

~~~java
Optional<Optional<Address>> nested =
    maybeCustomer.map(Customer::address);
~~~

ta có **hai tầng ngữ cảnh**: có khách hàng hay không, và có địa chỉ hay không. Nếu chỉ muốn một `Optional<Address>`:

~~~java
Optional<Address> address =
    maybeCustomer.flatMap(Customer::address);

Optional<String> city = address.map(Address::city);
System.out.println(city.orElse("Chưa có thành phố")); // Đà Nẵng
~~~

`flatMap` kết hợp hai bước có thể thiếu dữ liệu mà không tạo `Optional<Optional<T>>`. Đây là phép nối có cấu trúc gần với **bind** trong tư duy Monad, nhưng ngữ nghĩa cụ thể ở đây là **0 hoặc 1 giá trị**.

### 5.3. Mapper của `flatMap` không được trả `null`

~~~java
Optional<String> value = Optional.of("A");

// SAI: mapper trả null thay vì Optional<String>.
// value.flatMap(s -> null); // Ném NullPointerException.

Optional<String> safe =
    value.flatMap(s -> Optional.ofNullable(loadPossiblyNull(s)));
~~~

Ở ví dụ cuối, `loadPossiblyNull` là phương thức được giả định tồn tại tại ranh giới dữ liệu; nếu truy vấn I/O, nên hiểu đây là thao tác có hiệu ứng, không phải một phép tính thuần chỉ vì nằm trong `flatMap`.

### 5.4. Giữ các nhánh xử lý ở mức giá trị

~~~java
static Optional<String> nonBlank(String raw) {
    return Optional.ofNullable(raw)
        .map(String::strip)
        .filter(s -> !s.isEmpty());
}
~~~

`nonBlank` là một hàm **thuần** trên `String`: cùng input cho cùng Optional, không thay đổi biến ngoài. Tuy nhiên, việc coi `""` là không có giá trị là **chính sách của hàm này**; nó không phải định nghĩa chung của mọi Optional.

## 6. `Optional` không thay thế kết quả có lỗi

Tìm một bài đăng theo ID:

~~~java
Optional<Post> findById(String id);
~~~

Nếu “không có bài đăng” là một trường hợp bình thường, return `Optional<Post>` phù hợp. Nhưng nếu truy vấn có thể **thất bại vì database mất kết nối**, `Optional.empty()` không nên được dùng để che sự cố đó.

~~~text
findById("P1")
   ├── Có bản ghi        -> Optional.of(post)
   ├── Không có bản ghi  -> Optional.empty()
   └── Database lỗi      -> báo lỗi/exception/Result phù hợp
~~~

Ví dụ thiết kế sai:

~~~java
// Anti-pattern: che lỗi hạ tầng thành "không tìm thấy".
// try {
//     return repository.findById(id);
// } catch (SQLException ex) {
//     return Optional.empty();
// }
~~~

Nó biến một vấn đề **hạ tầng đang lỗi** thành thông tin **dữ liệu không tồn tại**, có thể khiến tầng trên trả HTTP 404 thay vì 5xx hoặc thực hiện quyết định nghiệp vụ sai.

### 6.1. Khi cần nhiều trạng thái, dùng kiểu kết quả phù hợp

Tùy hệ thống, có thể dùng:

~~~text
Result<Optional<Customer>, DatabaseError>
       |
       +-- Error(DatabaseError)  : truy vấn lỗi
       +-- Ok(Optional.empty())  : truy vấn thành công, không tìm thấy
       +-- Ok(Optional.of(...))  : truy vấn thành công, tìm thấy
~~~

Java chuẩn không cung cấp một `Result<T,E>` tổng quát tương đương `Either` trong thư viện lõi. Có thể định nghĩa bằng `sealed interface` và `record`, dùng thư viện đã chọn hoặc giữ exception theo hợp đồng. Điều quan trọng là **phân biệt lỗi với vắng mặt**.

## 7. Ranh giới API: Optional phù hợp nhất với kiểu trả về có thể thiếu

Một nguyên tắc được dùng rộng rãi trong Java: **ưu tiên `Optional<T>` làm return type** cho phương thức trả **tối đa một giá trị** và thiếu giá trị là tình huống caller phải xử lý.

~~~java
interface UserRepository {
    Optional<User> findById(String id);
}

record User(String id, String displayName) {}
~~~

Với hợp đồng này, người gọi có thể viết:

~~~java
String name = repository.findById("U10")
    .map(User::displayName)
    .orElse("Người dùng chưa tồn tại");
~~~

`repository` trong snippet là một instance được cung cấp từ lớp hạ tầng, và `findById` có thể gây I/O; bản thân chuỗi `map`/`orElse` chỉ là cách **diễn đạt xử lý kết quả**, không khiến lời gọi repository trở thành thuần.

### 7.1. Không phải mọi method đều cần Optional

| Trường hợp | Kiểu trả về thường hợp lý | Lý do |
| --- | --- | --- |
| Tra cứu một entity có thể không thấy | `Optional<Entity>` | Thiếu giá trị là kết quả bình thường |
| Liệt kê 0..n phần tử | `List<Entity>` hoặc `Stream<Entity>` | **Collection rỗng** diễn đạt không có phần tử |
| Lấy ID đã là bất biến bắt buộc | `Id` / `String` non-null | Không cần tạo khả năng thiếu vô nghĩa |
| Tác vụ có thể lỗi với mã chi tiết | `Result<T,E>` hoặc exception có hợp đồng | Optional không mang thông tin lỗi |
| Một số trường có thể thiếu trong DTO | Schema/DTO được thiết kế riêng | Optional field không tự có hợp đồng serialize |
| PATCH có thể không gửi, gửi null, gửi giá trị | Kiểu cập nhật 3 trạng thái | Optional chỉ có 2 nhánh |

### 7.2. API public và JavaBeans có thể cần cân nhắc riêng

Nếu một framework tìm property bằng getter hoặc field, không nên giả định getter trả `Optional<String>` sẽ tự chuyển thành **property String nullable** theo cách mọi framework đều hiểu. Các framework reflection, binding, serialization và ORM có cơ chế hỗ trợ khác nhau.

Hợp đồng công khai nên nêu rõ **định dạng wire**, **nullability**, **trạng thái thiếu** và **cách sinh mã client** thay vì chỉ dựa vào Java generic type.

## 8. Vì sao `Optional<T>` làm tham số thường không thuận tiện?

Ví dụ:

~~~java
void sendGreeting(Optional<String> nickname) { ... }
~~~

Caller phải viết:

~~~java
sendGreeting(Optional.of("Lan"));
sendGreeting(Optional.empty());
~~~

Điều này đôi khi hợp lý trong một API thuần thao tác **trên Optional như một giá trị**, nhưng với phương thức nghiệp vụ thông thường nó có thể gây:

- Phiền toái: caller phải tự bọc giá trị đơn giản.
- Mơ hồ: caller có thể **truyền `null` thay vì Optional.empty()**.
- Không nói rõ optional nghĩa là **không cung cấp**, **giữ nguyên**, **dùng mặc định** hay **xóa**.
- Không đủ trạng thái cho thao tác cập nhật từng phần.

### 8.1. Giải pháp tùy hợp đồng

Khi có hai chế độ:

~~~java
void sendGreeting() {
    sendGreetingWithName("Khách");
}

void sendGreetingWithName(String name) {
    // ...
}
~~~

Khi dữ liệu cấu hình có nhiều lựa chọn, dùng **value object**:

~~~java
record GreetingOptions(String nickname, boolean formal) {}
~~~

Nếu `nickname` được phép null theo hợp đồng DTO, constructor và lớp xử lý phải nêu rõ điều đó. Khi cần ba trạng thái PATCH, hãy dùng **ADT** (kiểu có nhiều nhánh) thay vì Optional parameter.

**Không biến “đừng bao giờ dùng Optional parameter” thành luật tuyệt đối.** Nếu một hàm bậc cao thật sự nhận một `Optional<T>` để xử lý giá trị Optional như dữ liệu, đó có thể là chữ ký đúng. Quyết định dựa trên **trách nhiệm của API**, không chỉ thói quen.

## 9. Đưa Optional vào field của object: tiện lợi và rủi ro

Xét một record:

~~~java
import java.util.Optional;

record Profile(String id, String displayName, Optional<String> nickname) {}
~~~

Nó có ưu điểm: caller nhìn thấy `nickname` có thể thiếu và không phải đoán một `String` có null hay không. Với **mô hình ứng dụng tạm thời, không serialize, không quản lý bởi ORM**, cách này có thể là quyết định có chủ ý.

Tuy nhiên, một `Optional` field **không mặc nhiên là lựa chọn tốt cho mọi entity hoặc DTO**:

1. `Optional` trong Java **không triển khai `Serializable`**. Một object graph gồm Optional có thể thất bại nếu dùng Java Object Serialization mặc định.
2. JavaBeans/ORM/JPA không có hợp đồng chung rằng field `Optional<T>` tương ứng trực tiếp với một cột `T NULL`.
3. Các bộ ánh xạ JSON cần quy tắc riêng để phân biệt **field vắng mặt**, **field null** và **Optional.empty**.
4. Constructor mặc định của record **không tự cấm** truyền `null` làm tham chiếu Optional; có thể có `nickname == null` nếu người tạo record vi phạm giả định.
5. Dữ liệu bao trong Optional có thể là **object mutable**, dù chính Optional là kiểu bất biến.
6. Dùng nhiều Optional field chưa chắc làm model dễ đọc hơn: có khi các trạng thái vắng mặt mang **ý nghĩa khác nhau** và cần tên kiểu riêng.

### 9.1. Nếu quyết định dùng Optional trong một record, bảo vệ invariant

~~~java
import java.util.Objects;
import java.util.Optional;

record ProfileView(
    String id,
    String displayName,
    Optional<String> nickname
) {
    ProfileView {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(displayName, "displayName");
        Objects.requireNonNull(nickname, "nickname");
    }
}
~~~

Như vậy, field `nickname` luôn giữ **một Optional khác null**. Nhưng việc này không giải quyết các vấn đề **serialization/schema/ORM**; hãy xem `ProfileView` là mô hình Java nội bộ hoặc trả về từ service khi điều kiện ấy được nêu rõ.

### 9.2. Giữ field nullable bên trong, trả Optional qua accessor

Một thiết kế khác:

~~~java
import java.util.Objects;
import java.util.Optional;

final class CustomerProfile {
    private final String id;
    private final String nickname; // null có nghĩa chưa đặt biệt danh.

    CustomerProfile(String id, String nickname) {
        this.id = Objects.requireNonNull(id, "id");
        this.nickname = nickname;
    }

    String id() {
        return id;
    }

    Optional<String> nickname() {
        return Optional.ofNullable(nickname);
    }
}
~~~

Ở đây **null được giới hạn trong implementation của một object bất biến**, còn API truy cập trả Optional. Ưu điểm là không để caller gặp `null` ở return type; nhược điểm là object nội bộ **vẫn dùng nullable field**, cần quy tắc rõ và các công cụ ánh xạ vẫn phải được cấu hình/kiểm thử theo schema thực.

**Không phải khuyến nghị “nhét null vào mọi domain object”.** Nếu việc có/không có biệt danh là một trạng thái miền quan trọng, có thể diễn đạt bằng kiểu riêng ở mục sau.

### 9.3. Dùng kiểu miền để biểu đạt các trạng thái có ý nghĩa

Java 17 có sealed types để mô hình hóa trạng thái:

~~~java
sealed interface Nickname permits NoNickname, NamedNickname {}

record NoNickname() implements Nickname {}

record NamedNickname(String value) implements Nickname {
    NamedNickname {
        java.util.Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("Nickname không được trống");
        }
    }
}

record Customer(String id, Nickname nickname) {
    Customer {
        java.util.Objects.requireNonNull(id, "id");
        java.util.Objects.requireNonNull(nickname, "nickname");
    }
}
~~~

Không có `null` hoặc `Optional` field trong `Customer`. Hai nhánh `NoNickname` và `NamedNickname` có ý nghĩa rõ ràng; có thể thêm các hành vi và ràng buộc mà một Optional chung chung không truyền đạt hết.

**Đánh đổi:** cần nhiều kiểu hơn, phải viết adapter ra/vào database và JSON. Chỉ nên chọn khi mô hình rõ ràng đem lại lợi ích về invariant, khả năng mở rộng hoặc độ tin cậy.

## 10. `Optional` là value-based class: đừng phụ thuộc identity

Tài liệu Java xác định `Optional` là một **value-based class**. Hãy xử lý nó như một **giá trị** và không dựa vào danh tính đối tượng bên trong runtime:

~~~java
Optional<String> a = Optional.empty();
Optional<String> b = Optional.empty();

System.out.println(a.equals(b)); // true
~~~

**Không viết**:

~~~java
// Không nên dựa vào:
// a == b
// System.identityHashCode(a) như ID lâu dài
// synchronized (a) { ... }
~~~

Trong một phiên bản JDK, hai biến empty có thể trỏ tới cùng instance; đó **không phải hợp đồng** bạn được dùng làm logic nghiệp vụ. Với Optional present, `.equals` so **trạng thái và giá trị bên trong** theo `equals` của `T`; `hashCode` cũng có hợp đồng giá trị tương ứng.

### 10.1. Optional bất biến nhưng không bảo đảm dữ liệu bên trong bất biến

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

List<String> mutable = new ArrayList<>(List.of("A"));
Optional<List<String>> maybe = Optional.of(mutable);

System.out.println(maybe.orElseThrow()); // [A]
mutable.add("B");
System.out.println(maybe.orElseThrow()); // [A, B]
~~~

Điều đó cho thấy `Optional` **không giải quyết vấn đề mutable data**. Nếu `T` là object mutable được dùng làm khóa hash hoặc thành phần value object, thay đổi nó có thể còn làm thay đổi equality/hash của object chứa Optional.

## 11. Ranh giới SQL: không có hàng khác cột NULL

Một truy vấn:

~~~sql
SELECT customer_id, display_name, nickname
FROM customers
WHERE customer_id = ?;
~~~

có ít nhất ba kết quả nghiệp vụ:

~~~text
0 hàng                  -> Không tìm thấy khách hàng.
1 hàng, nickname NULL   -> Khách hàng có, biệt danh chưa đặt.
1 hàng, nickname "Lan"  -> Khách hàng có, biệt danh = "Lan".
~~~

Một API repository hợp lý:

~~~java
record CustomerRow(
    String customerId,
    String displayName,
    String nickname // Nullable theo schema database.
) {}

interface CustomerRowRepository {
    Optional<CustomerRow> findById(String id);
}
~~~

`Optional<CustomerRow>` biểu diễn **có hàng hoặc không có hàng**. Trong **hàng đã tìm thấy**, `nickname` có thể null và cần xử lý ở tầng ánh xạ:

~~~java
static Optional<String> nicknameOf(CustomerRow row) {
    return Optional.ofNullable(row.nickname());
}
~~~

**Không nên gộp hai chiều thành một `Optional<String>` ngay từ repository** nếu caller cần phân biệt **không có hàng** với **hàng có nickname null**.

### 11.1. Ví dụ hai loại vắng mặt bị mất thông tin

~~~java
static Optional<String> findNickname(String id, CustomerRowRepository repo) {
    return repo.findById(id)
        .flatMap(row -> Optional.ofNullable(row.nickname()));
}
~~~

`findNickname` trả empty trong **hai trường hợp**:

1. Không có `CustomerRow` với ID yêu cầu.
2. Có `CustomerRow` nhưng `nickname` là null.

Nếu API của bạn chỉ cần “có biệt danh hay không?”, phép gộp này có thể **đúng mục đích**. Nhưng nếu cần trả **404 khi khách hàng không tồn tại** và **200 khi khách hàng có nickname trống**, đừng dùng return type ấy làm nguồn duy nhất để quyết định.

### 11.2. Cột SQL `NULL` và toán tử so sánh

Trong SQL thông thường:

~~~sql
-- Không dùng để tìm nickname NULL:
SELECT * FROM customers WHERE nickname = NULL;

-- Dùng phép kiểm tra NULL:
SELECT * FROM customers WHERE nickname IS NULL;
~~~

`NULL` tham gia **logic ba giá trị** (true/false/unknown) ở SQL. Nó không phải cùng một thứ với `Optional.empty()` trong Java: SQL xử lý cả điều kiện truy vấn, phép nối, aggregate và quy tắc schema. Adapter phải quyết định ánh xạ **SQL NULL → giá trị miền vắng mặt** theo nghiệp vụ.

### 11.3. Ranh giới database có tác dụng phụ và lỗi

Truy vấn database có thể lỗi do timeout, mất kết nối hoặc lỗi quyền truy cập. Một repository không nên đổi tất cả exception thành `Optional.empty()`; việc đó làm mất khác biệt **truy vấn lỗi** và **truy vấn thành công nhưng 0 hàng**.

Quy tắc này giữ ranh giới giữa **logic xử lý Optional ở application/domain** và **I/O hạ tầng**.

## 12. Dùng Optional với JPA/ORM: đừng suy luận từ chữ ký Java

Trong một số hệ sinh thái, các phương thức truy vấn repository hỗ trợ `Optional<Entity>` làm return type. Nhưng điều đó **không đồng nghĩa** mọi ORM/JPA provider có thể ánh xạ một persistent field `Optional<String>` trực tiếp sang cột `VARCHAR NULL` mà không cần quy ước hay converter.

~~~java
// Mã khái niệm: không xem là entity JPA portable mặc định.
// @Entity
// class PersonEntity {
//     @Id Long id;
//     Optional<String> nickname; // Không nên tự mặc định ORM biết mapping này.
// }
~~~

Một thiết kế thường đơn giản hơn ở tầng persistence:

~~~java
// Hình dung persistence entity có kiểu trường gần với schema:
// @Column(nullable = true)
// private String nickname;
~~~

Sau đó, tầng repository/mapper chuyển sang return type hoặc domain model phù hợp:

~~~java
Optional<String> nickname = Optional.ofNullable(entity.getNickname());
~~~

Ví dụ giả định getter `getNickname()` tồn tại ở entity tương ứng. Đây là **quy tắc adapter**, không phải lý do để domain model phải phơi null cho toàn ứng dụng.

### 12.1. Vì sao không dùng Optional field như một công cụ migration schema?

Thay:

~~~text
VARCHAR NULL  ->  Optional<String>
~~~

có vẻ hấp dẫn, nhưng vấn đề schema còn gồm:

- `NOT NULL`/default constraints, unique indexes, foreign keys.
- Quy tắc khi record không tồn tại.
- Dữ liệu cũ và migration.
- Phân biệt update **không đổi field** với update **gán NULL**.
- Kiểu dữ liệu của driver và ORM converter.

`Optional` là **một phần của Java API**, không phải schema migration tool hoặc tín hiệu tự động để thay đổi cột.

### 12.2. Tránh lộ persistence entity trực tiếp qua REST

Một entity ORM có thể chứa quan hệ lazy-loaded, proxy hoặc field phục vụ persistence. Nếu serialize trực tiếp entity, có thể phát sinh lỗi lazy loading, vòng tham chiếu, lộ dữ liệu và hợp đồng API không ổn định.

DTO tường minh thường giúp kiểm soát **trường nào được phép xuất hiện**, **null có nghĩa gì** và **lớp nào được phép gọi I/O**.

## 13. JSON: `field` vắng mặt, `null` và giá trị là ba trạng thái

So ba payload:

~~~json
{}
~~~

~~~json
{"nickname": null}
~~~

~~~json
{"nickname": "Lan"}
~~~

Đối với một endpoint cập nhật từng phần, chúng có thể lần lượt mang nghĩa:

| JSON | Ý nghĩa PATCH minh họa |
| --- | --- |
| `{}` | Không thay đổi biệt danh |
| `{"nickname":null}` | Xóa biệt danh |
| `{"nickname":"Lan"}` | Đặt biệt danh là `Lan` |

**Lưu ý:** đây là **hợp đồng minh họa**; không phải mọi HTTP PATCH, JSON Merge Patch hoặc JSON Patch đều có ngữ nghĩa giống nhau. Ví dụ, RFC 7396 (JSON Merge Patch) định nghĩa cách xử lý `null` theo quy tắc riêng; RFC 6902 (JSON Patch) biểu diễn các thao tác bằng một danh sách operation. API phải công bố giao thức cụ thể.

### 13.1. `Map.get` làm mất khác biệt absent/null

Giả sử JSON đã được parse thành map mà **vẫn giữ được key có giá trị null**:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Object> payload = new HashMap<>();
payload.put("nickname", null);

System.out.println(payload.containsKey("nickname")); // true
System.out.println(payload.get("nickname"));         // null
System.out.println(payload.get("missing"));          // null
~~~

`get` trả null **cho cả key vắng mặt và key hiện diện với value null**. Vì vậy:

~~~java
Optional<Object> value =
    Optional.ofNullable(payload.get("nickname"));
~~~

đã đánh mất thông tin về **sự hiện diện của key**.

Nếu đầu vào cho phép cả hai, bước decode phải kiểm tra `containsKey` **trước** khi chuyển thành Optional hoặc domain value.

### 13.2. JSON serialization không tự hiểu Optional của Java

Các bộ ánh xạ JSON có thể có:

- Module/tính năng hỗ trợ `Optional` (ví dụ hệ Jackson có module hỗ trợ JDK 8).
- Chính sách **bỏ field rỗng**, ghi `null`, ghi giá trị, hoặc cấu hình inclusion riêng.
- Các kiểu binding khác nhau khi deserialize field vắng mặt và field `null`.

Không nên khẳng định `Optional.empty()` **luôn** thành key vắng mặt, **luôn** thành `null`, hay **luôn** thành `{}`. Kết quả phụ thuộc **thư viện, module, annotation và cấu hình cụ thể**; cần integration test trên phiên bản thực tế.

### 13.3. DTO phản ánh hợp đồng wire, không phải toàn bộ domain model

Một response:

~~~json
{
  "id": "C41",
  "displayName": "Lan",
  "nickname": null
}
~~~

có thể phù hợp nếu API quy định luôn hiện diện `nickname` và cho phép null. Cũng có API quy định **bỏ hẳn `nickname`** khi chưa thiết lập. Cả hai đều hợp lệ **nếu được công bố và triển khai nhất quán**; đừng suy ra một chính sách từ riêng sự hiện diện của `Optional` trong Java.

## 14. PATCH cần ba trạng thái: giữ nguyên, xóa và đặt mới

`Optional<String>` chỉ diễn đạt:

~~~text
Empty | Present("Lan")
~~~

Nhưng PATCH có thể cần:

~~~text
Keep                  : không thay đổi
Clear                 : xóa giá trị cũ
SetValue("Lan")       : thay bằng giá trị mới
~~~

Đây là một **kiểu tổng có ba nhánh**. Java 17 có thể mô hình hóa bằng sealed interface và records:

~~~java
sealed interface NicknameChange
    permits KeepNickname, ClearNickname, SetNickname {}

record KeepNickname() implements NicknameChange {}
record ClearNickname() implements NicknameChange {}
record SetNickname(String value) implements NicknameChange {
    SetNickname {
        java.util.Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("Nickname không được trống");
        }
    }
}
~~~

Chỉ khi đã giải mã **key có/không và value có/null** từ JSON thành đúng nhánh, business logic mới áp dụng:

~~~java
static NicknameChange decodeChange(Map<String, Object> payload) {
    if (!payload.containsKey("nickname")) {
        return new KeepNickname();
    }
    Object raw = payload.get("nickname");
    if (raw == null) {
        return new ClearNickname();
    }
    if (!(raw instanceof String text)) {
        throw new IllegalArgumentException("nickname phải là String hoặc null");
    }
    return new SetNickname(text);
}
~~~

Các kiểu `NicknameChange`, `KeepNickname` ... và `Map` ở đây là những định nghĩa đã trình bày trong cùng phạm vi ví dụ; mã **hoàn chỉnh có thể chạy** được cung cấp ở phần case study.

### 14.1. Tại sao `Optional<Optional<String>>` thường không phải giải pháp tốt?

Về số học kiểu, `Optional<Optional<T>>` có thể phân biệt:

~~~text
Outer empty             -> thiếu thông tin
Outer present(inner empty) -> có thông tin rằng giá trị vắng mặt
Outer present(inner present(T)) -> có T
~~~

Nhưng trong Java:

- Chữ ký khó đọc, `map`/`flatMap` rất dễ **làm phẳng mất một trạng thái**.
- Việc parse JSON `null` vào hai tầng Optional **không tự động bảo đảm** đúng ba nhánh.
- Không có tên nghiệp vụ như `Keep`, `Clear`, `SetNickname`.
- API tooling/serialization có thể không hiểu kiểu lồng theo ý định.

Với PATCH, **ADT có các nhánh mang tên nghiệp vụ** thường đáng tin và dễ mở rộng hơn. `Optional<Optional<T>>` chỉ nên dùng nếu người viết hiểu rõ và có hợp đồng hai tầng tương ứng; không tự xem nó là chuẩn biểu diễn PATCH.

### 14.2. Một Optional field có thể làm mất thông tin trước khi vào domain

Nếu web framework đã deserialize cả `{}` và `{"nickname":null}` thành `nickname = Optional.empty()` trong request DTO, domain **không thể khôi phục** trường hợp nào đã xảy ra. Vì vậy, **đừng chờ tới lúc apply PATCH** mới nghĩ đến phân biệt null/absent; thông tin phải được giữ **ngay từ tầng decoder**.

## 15. HTTP response: từ Optional đến 200, 404 hay lỗi hạ tầng

Một service tìm khách hàng:

~~~java
Optional<Customer> found = customerService.findById(id);
~~~

Đây là mã khái niệm; các kiểu `Customer`, `customerService` và `id` được cung cấp bởi ứng dụng. Tầng HTTP có thể ánh xạ theo hợp đồng:

~~~text
findById(id) => Optional.of(customer)
    -> HTTP 200 cùng response DTO

findById(id) => Optional.empty()
    -> HTTP 404 (nếu endpoint có ngữ nghĩa tra cứu một resource)

findById(id) => lỗi database
    -> xử lý lỗi hạ tầng, có thể HTTP 5xx tùy quy tắc API
~~~

**Không phải mọi Optional.empty đều nên thành 404.** Với endpoint `/customers/search?name=...`, một danh sách kết quả rỗng có thể vẫn là HTTP 200; với endpoint trả thuộc tính tùy chọn trong một object tồn tại, empty có thể biểu diễn **field null/absent trong HTTP 200**.

### 15.1. Giữ lớp HTTP và domain không phụ thuộc nhau

Một thiết kế nhiều lớp:

~~~text
HTTP Request (JSON)
     |
     v
Adapter: decode + validate
     |
     v
Command / Domain model
     |
     v
Service: quy tắc nghiệp vụ
     |
     v
Repository (I/O, SQL)
     |
     v
Kết quả domain / Optional<Domain>
     |
     v
Adapter: HTTP status + response DTO
~~~

`Optional` hữu ích ở **giao diện giữa những lớp** khi ngữ nghĩa là “0 hoặc 1 kết quả”. Nhưng việc field có xuất hiện trong JSON, việc update cột `NULL` hay việc chuyển mã lỗi thành status HTTP phải được thực hiện bởi **adapter có hợp đồng riêng**.

### 15.2. Một method đơn giản có thể che hai chiều vắng mặt

~~~java
Optional<String> getNickname(String customerId);
~~~

Không rõ:

- `empty` là **khách hàng không tồn tại**?
- Hay là **khách hàng tồn tại nhưng chưa có nickname**?

Nếu caller cần phân biệt, hãy dùng:

~~~java
Optional<CustomerView> findCustomer(String customerId);
~~~

với `CustomerView` có trường/khả năng truy cập nickname tùy chọn theo hợp đồng, hoặc một kiểu `LookupResult` nhiều nhánh riêng.

## 16. Giá trị tùy chọn trong collection và Stream API

Khi một luồng chứa nhiều `Optional<T>`, `Optional.stream()` (Java 9+) giúp chuyển từng Optional thành **Stream chứa 0 hoặc 1 phần tử**:

~~~java
import java.util.List;
import java.util.Optional;

List<Optional<String>> results = List.of(
    Optional.of("A"),
    Optional.empty(),
    Optional.of("B")
);

List<String> available = results.stream()
    .flatMap(Optional::stream)
    .toList();

System.out.println(available); // [A, B]
~~~

`Optional.stream()` giúp hợp thành hai ý tưởng:

~~~text
List<Optional<T>>
   -> Stream<Optional<T>>
   -> flatMap(Optional::stream)
   -> Stream<T>
   -> collect/toList
~~~

### 16.1. `Optional<List<T>>` khác `List<Optional<T>>`

| Kiểu | Ngữ nghĩa |
| --- | --- |
| `Optional<List<T>>` | **Cả danh sách** có thể vắng mặt |
| `List<Optional<T>>` | Danh sách có mặt, nhưng **mỗi vị trí** có thể thiếu giá trị |
| `List<T>` rỗng | Danh sách có mặt và không có phần tử |
| `Optional.empty()` | Không có đối tượng danh sách nào theo hợp đồng Optional |

Không nên tùy tiện thay `Optional<List<T>>` bằng `List<T>` nếu API cần phân biệt **chưa tải danh sách** với **đã tải và xác nhận danh sách rỗng**. Ngược lại, nếu việc tra cứu trả 0..n kết quả và “không có kết quả” là hoàn toàn bình thường, trả `List.of()` thường đơn giản hơn `Optional<List<T>>`.

### 16.2. Một phần tử thiếu không phải lúc nào cũng nên bị bỏ

~~~java
List<Optional<Integer>> measurements = List.of(
    Optional.of(10), Optional.empty(), Optional.of(20)
);

List<Integer> values = measurements.stream()
    .flatMap(Optional::stream)
    .toList();
~~~

`values` là `[10, 20]`, **mất thông tin** rằng có ba vị trí đo với một giá trị vắng mặt ở vị trí giữa. Nếu vị trí/thời gian quan trọng, nên giữ `List<Optional<Integer>>` hoặc một model `Measurement(timestamp, availability)` thay vì flatten.

**Kết luận:** `flatMap(Optional::stream)` là kỹ thuật tiện dụng, nhưng việc bỏ giá trị thiếu có **ngữ nghĩa nghiệp vụ** cần được chấp nhận có chủ đích.

## 17. `OptionalInt`, `OptionalLong`, `OptionalDouble`

Java cung cấp các Optional chuyên biệt cho primitive:

~~~java
import java.util.OptionalInt;
import java.util.OptionalLong;
import java.util.OptionalDouble;

OptionalInt age = OptionalInt.of(25);
OptionalLong totalCents = OptionalLong.empty();
OptionalDouble average = OptionalDouble.of(8.5);
~~~

Ưu điểm: tránh boxing một primitive thành object wrapper trong một số tình huống và có API chuyên biệt như `getAsInt`, `orElse`, `orElseGet`.

~~~java
OptionalInt maximum = java.util.stream.IntStream.of(3, 7, 2).max();
int largest = maximum.orElseThrow();
System.out.println(largest); // 7
~~~

Những kiểu này **không có toàn bộ API generic** của `Optional<T>`; ví dụ không có các overload `map`/`flatMap` tổng quát giống `Optional<T>`. Chúng có thể phù hợp cho return type từ phép tổng hợp primitive stream, nhưng không cần biến mọi `Integer` nullable trong DTO thành OptionalInt field.

### 17.1. `OptionalDouble` không giải quyết đặc tính số thực

~~~java
OptionalDouble maybeAverage = java.util.stream.DoubleStream
    .of(1.0, 2.0, 3.0)
    .average();
~~~

Nó diễn đạt **có/không có trung bình** (đặc biệt khi stream rỗng), không sửa vấn đề `NaN`, overflow, infinity hay sai số làm tròn. Một **kết quả số học hợp lệ** và **sự hiện diện của kết quả** là hai câu hỏi khác nhau.

## 18. Hiệu năng, allocation và mức độ biểu đạt

`Optional` là giá trị ở mức API, **không phải định dạng lưu trữ có kích thước bằng đúng một bit** hoặc cam kết không cấp phát. JVM có thể tối ưu nhiều tình huống, nhưng ứng dụng không nên dựa vào identity hoặc giả định JIT luôn xóa được mọi object wrapper.

Một số nguyên tắc:

- Trong **return type của ứng dụng**, lợi ích diễn đạt “0 hoặc 1” thường quan trọng hơn vài chi phí nhỏ.
- Trong **vòng lặp cực nóng**, dữ liệu rất lớn hoặc mảng primitive, có thể cân nhắc kiểu primitive/sentinel có hợp đồng rõ hoặc `OptionalInt`, nhưng cần benchmark phù hợp.
- Trong **entity ORM**, việc dùng Optional field có thể làm công cụ mapping/serialization phức tạp hơn lợi ích của nó.
- Với **wire DTO**, kích thước và chính sách omit/null phụ thuộc format/schema, không phải chỉ một generic type.
- Với **domain model**, điều quan trọng là invariant và quan hệ giữa các trạng thái chứ không phải “càng nhiều Optional càng functional”.

### 18.1. “Optional ở mọi nơi” không phải đích của Functional Programming

Tư duy FP mong muốn:

~~~text
Kiểu dữ liệu có nghĩa
    + biến đổi dễ suy luận
    + phụ thuộc tường minh
    + tác dụng phụ được kiểm soát
    + trạng thái không hợp lệ khó biểu diễn
~~~

`Optional` chỉ là **một công cụ**. Nếu một thuộc tính có ba, bốn hoặc nhiều trạng thái nghiệp vụ, kiểu miền nhiều nhánh tốt hơn. Nếu một collection có thể rỗng và đó là kết quả bình thường, không nhất thiết cần Optional bọc collection. Nếu một hàm bắt buộc luôn có giá trị, trả `T` non-null và validate invariant có thể rõ ràng hơn.

## 19. Case study Java 17: đọc và cập nhật biệt danh qua các ranh giới

Ta xây dựng một ví dụ chạy độc lập nhằm làm rõ **đường đi của dữ liệu**:

~~~text
JSON-like input (Map<String,Object>)
    |
    | containsKey + kiểm tra kiểu
    v
NicknamePatch = Keep | Clear | SetText
    |
    | pure function apply
    v
Customer domain value (immutable)
    |
    | explicit adapter
    v
CustomerRow (nullable column) -> Repository (I/O boundary)

Repository.findById
    |
    v
Optional<Row>  --map(adapter)--> Optional<Customer>
    |
    v
Service / HTTP boundary quyết định 200, 404 hoặc lỗi
~~~

Yêu cầu:

1. Khách hàng **không tồn tại** được biểu diễn bằng `Optional.empty()` từ repository.
2. Một khách hàng có hoặc không có biệt danh. Domain model **không dùng `null` làm field nghiệp vụ**.
3. DTO của persistence cho phép `nickname == null` vì cột SQL có thể `NULL`.
4. Request cập nhật có ba trạng thái: **không gửi nickname → giữ nguyên**; **gửi null → xóa**; **gửi String hợp lệ → đặt mới**.
5. Phần chuyển trạng thái domain phải là **hàm thuần** và trả object bất biến mới.
6. Repository chịu trách nhiệm I/O và mutation; không được biến lỗi I/O thành “không tìm thấy”.

### 19.1. Chương trình minh họa đầy đủ

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class OptionalBoundaryDemo {

    // Domain: hai trạng thái có nghĩa cho thuộc tính.
    sealed interface Nickname permits Missing, Named {}

    record Missing() implements Nickname {}

    record Named(String value) implements Nickname {
        Named {
            Objects.requireNonNull(value, "value");
            if (value.isBlank()) {
                throw new IllegalArgumentException("Nickname không được trống");
            }
        }
    }

    // Domain value: không có nullable field.
    record Customer(String id, String displayName, Nickname nickname) {
        Customer {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(displayName, "displayName");
            Objects.requireNonNull(nickname, "nickname");
            if (id.isBlank() || displayName.isBlank()) {
                throw new IllegalArgumentException("Dữ liệu customer không hợp lệ");
            }
        }

        Optional<String> nicknameValue() {
            return nickname instanceof Named named
                ? Optional.of(named.value())
                : Optional.empty();
        }

        Customer withNickname(Nickname next) {
            return new Customer(id, displayName, next);
        }
    }

    // Command: ba trạng thái không thể bị nhầm với nhau.
    sealed interface NicknamePatch permits Keep, Clear, SetText {}

    record Keep() implements NicknamePatch {}
    record Clear() implements NicknamePatch {}

    record SetText(String value) implements NicknamePatch {
        SetText {
            Objects.requireNonNull(value, "value");
            value = value.strip();
            if (value.isEmpty()) {
                throw new IllegalArgumentException("Nickname không được trống");
            }
        }
    }

    // Adapter phía request: có key khác với value null.
    static NicknamePatch decodePatch(Map<String, Object> request) {
        Objects.requireNonNull(request, "request");

        if (!request.containsKey("nickname")) {
            return new Keep();
        }

        Object raw = request.get("nickname");
        if (raw == null) {
            return new Clear();
        }
        if (!(raw instanceof String text)) {
            throw new IllegalArgumentException(
                "nickname phải là chuỗi hoặc null"
            );
        }
        return new SetText(text);
    }

    // Functional core: cùng Customer + Patch -> cùng Customer.
    static Customer apply(Customer before, NicknamePatch patch) {
        Objects.requireNonNull(before, "before");
        Objects.requireNonNull(patch, "patch");

        if (patch instanceof Keep) {
            return before;
        }
        if (patch instanceof Clear) {
            return before.withNickname(new Missing());
        }
        if (patch instanceof SetText replacement) {
            return before.withNickname(new Named(replacement.value()));
        }
        throw new IllegalStateException("Trạng thái PATCH không được hỗ trợ");
    }

    // DTO persistence: nickname nullable theo schema SQL.
    record CustomerRow(String id, String displayName, String nickname) {}

    static Customer fromRow(CustomerRow row) {
        Objects.requireNonNull(row, "row");
        Nickname nickname = row.nickname() == null
            ? new Missing()
            : new Named(row.nickname());

        return new Customer(row.id(), row.displayName(), nickname);
    }

    static CustomerRow toRow(Customer customer) {
        Objects.requireNonNull(customer, "customer");
        return new CustomerRow(
            customer.id(),
            customer.displayName(),
            customer.nicknameValue().orElse(null)
        );
    }

    // Chỉ trình bày hợp đồng; triển khai thật có thể dùng SQL/ORM.
    interface CustomerRepository {
        Optional<CustomerRow> findById(String id);
        void save(CustomerRow row);
    }

    // In-memory adapter mô phỏng lưu trữ.
    static final class InMemoryRepository implements CustomerRepository {
        private final Map<String, CustomerRow> rows = new HashMap<>();

        @Override
        public Optional<CustomerRow> findById(String id) {
            return Optional.ofNullable(rows.get(id));
        }

        @Override
        public void save(CustomerRow row) {
            rows.put(row.id(), row);
        }
    }

    // Query: Optional ở return type của repository/service.
    static Optional<Customer> findCustomer(
            CustomerRepository repository, String id) {
        Objects.requireNonNull(repository, "repository");
        Objects.requireNonNull(id, "id");

        return repository.findById(id)
            .map(OptionalBoundaryDemo::fromRow);
    }

    // Imperative shell: đọc và ghi ở đây; apply là pure.
    static Optional<Customer> update(
            CustomerRepository repository,
            String id,
            Map<String, Object> request) {
        Objects.requireNonNull(repository, "repository");
        Objects.requireNonNull(id, "id");

        NicknamePatch patch = decodePatch(request);
        Optional<Customer> found = findCustomer(repository, id);
        if (found.isEmpty()) {
            return Optional.empty();
        }

        Customer before = found.orElseThrow();
        if (patch instanceof Keep) {
            return Optional.of(before); // Không ghi lại không cần thiết.
        }

        Customer after = apply(before, patch);
        repository.save(toRow(after));
        return Optional.of(after);
    }

    public static void main(String[] args) {
        InMemoryRepository repository = new InMemoryRepository();
        repository.save(new CustomerRow("C41", "Lan", null));

        // Không có hàng: Optional.empty().
        System.out.println(findCustomer(repository, "missing").isEmpty());
        // true

        // Có hàng, cột nickname NULL: customer vẫn có mặt.
        Customer current = findCustomer(repository, "C41")
            .orElseThrow();
        System.out.println(current.nicknameValue().isEmpty());
        // true

        // JSON-like {} -> giữ nguyên.
        update(repository, "C41", Map.of());

        // JSON-like {"nickname":"  Bé Na  "} -> đặt giá trị.
        Customer changed = update(
            repository,
            "C41",
            Map.of("nickname", "  Bé Na  ")
        ).orElseThrow();
        System.out.println(changed.nicknameValue().orElseThrow());
        // Bé Na

        // Map.of không cho null; dùng HashMap để mô phỏng JSON null.
        Map<String, Object> clearRequest = new HashMap<>();
        clearRequest.put("nickname", null);

        Customer cleared = update(
            repository, "C41", clearRequest
        ).orElseThrow();
        System.out.println(cleared.nicknameValue().isEmpty());
        // true

        // ID không tồn tại vẫn khác với nickname thiếu:
        System.out.println(findCustomer(repository, "unknown").isEmpty());
        // true
    }
}
~~~

Đoạn trên là **một chương trình Java 17 độc lập**. Trong production, `CustomerRepository` có thể được triển khai bằng JDBC, JPA hoặc thư viện khác; ví dụ dùng `HashMap` để minh họa ranh giới mà không phụ thuộc server/framework.

### 19.2. Những điểm thiết kế đáng chú ý

**Domain không nullable:** `Customer` chứa `Nickname` với hai kiểu con. `Missing` có nghĩa không có biệt danh; `Named` bắt buộc chuỗi khác null và không trống. `Customer.nicknameValue()` trả Optional cho caller cần xử lý tiện lợi.

**Row nullable:** `CustomerRow.nickname` có thể null vì đó là **giao diện gần với cột SQL nullable**. `fromRow` là nơi chuyển `null` sang `Missing`, và `toRow` chuyển `Missing` về null **một cách có chủ ý**.

**PATCH ba trạng thái:** `decodePatch` kiểm tra `containsKey` trước `get`; `Optional.ofNullable` không được dùng tại đây vì sẽ gộp absent và null. `SetText` chuẩn hóa chuỗi trước khi đưa vào domain.

**Functional core và imperative shell:** `apply(before, patch)` không I/O, không sửa `before`, trả giá trị mới. `update` truy cập repository và là hàm có **tác dụng phụ**; những hiệu ứng này nằm ở ranh giới đã đặt tên.

**Không che lỗi persistence:** nếu `repository.save` trong triển khai thật lỗi, phương thức phải báo lỗi theo hợp đồng hạ tầng; không được giả thành `Optional.empty()`.

**Không khẳng định atomicity:** ví dụ in-memory không giải quyết race, cập nhật đồng thời hoặc lost update. Trong production, có thể cần transaction, optimistic locking/version hoặc chính sách nhất quán rõ ràng. `Optional` không cung cấp transaction.

### 19.3. Bảng vết qua các ranh giới

| Request / tình huống | Giải mã | Tác động lên domain | Quan sát kết quả |
| --- | --- | --- | --- |
| Tìm ID không tồn tại | Không phải request cập nhật | Không có entity | `Optional.empty()` |
| Đọc ID tồn tại, nickname SQL NULL | `fromRow` → `Missing` | Không sửa | `Optional<Customer>` present; `nicknameValue()` empty |
| PATCH `{}` | `Keep` | Giữ nguyên | Không cần `save` |
| PATCH `{"nickname":null}` | `Clear` | `Missing` | Row được lưu có nickname NULL |
| PATCH `{"nickname":"Lan"}` | `SetText("Lan")` | `Named("Lan")` | Row được lưu có chuỗi `"Lan"` |
| PATCH nickname là số | Decode lỗi | Không cập nhật | Validation error |
| Truy vấn/lưu database lỗi | Lỗi I/O | Không được biến thành not-found | Xử lý lỗi hạ tầng |

Đó là lý do việc **đặt một Optional vào mọi field** không giải quyết toàn bộ vấn đề: mỗi **ranh giới** phải bảo toàn thông tin mà hợp đồng cần.

## 20. Kiểm thử ranh giới với JUnit

Trong dự án dùng JUnit Jupiter, có thể kiểm tra từng đặc tính. Ví dụ đặt test **cùng package** với `OptionalBoundaryDemo` và bổ sung JUnit vào dependencies:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class OptionalBoundaryDemoTest {

    @Test
    void missingRowAndMissingFieldAreDifferent() {
        var repository = new OptionalBoundaryDemo.InMemoryRepository();
        repository.save(
            new OptionalBoundaryDemo.CustomerRow("C1", "Lan", null)
        );

        assertTrue(
            OptionalBoundaryDemo.findCustomer(repository, "C999").isEmpty()
        );

        Optional<OptionalBoundaryDemo.Customer> found =
            OptionalBoundaryDemo.findCustomer(repository, "C1");
        assertTrue(found.isPresent());
        assertTrue(found.orElseThrow().nicknameValue().isEmpty());
    }

    @Test
    void omittedPatchDoesNotClearExistingNickname() {
        var repository = new OptionalBoundaryDemo.InMemoryRepository();
        repository.save(
            new OptionalBoundaryDemo.CustomerRow("C1", "Lan", "Nấm")
        );

        OptionalBoundaryDemo.Customer updated =
            OptionalBoundaryDemo.update(
                repository, "C1", Map.of()
            ).orElseThrow();

        assertEquals("Nấm", updated.nicknameValue().orElseThrow());
    }

    @Test
    void explicitNullClearsButAbsentDoesNot() {
        var repository = new OptionalBoundaryDemo.InMemoryRepository();
        repository.save(
            new OptionalBoundaryDemo.CustomerRow("C1", "Lan", "Nấm")
        );

        Map<String, Object> patch = new HashMap<>();
        patch.put("nickname", null);

        OptionalBoundaryDemo.Customer updated =
            OptionalBoundaryDemo.update(
                repository, "C1", patch
            ).orElseThrow();

        assertTrue(updated.nicknameValue().isEmpty());
    }

    @Test
    void newNicknameIsNormalizedBeforeSaving() {
        var repository = new OptionalBoundaryDemo.InMemoryRepository();
        repository.save(
            new OptionalBoundaryDemo.CustomerRow("C1", "Lan", null)
        );

        OptionalBoundaryDemo.Customer updated =
            OptionalBoundaryDemo.update(
                repository, "C1", Map.of("nickname", "  Bé Na  ")
            ).orElseThrow();

        assertEquals("Bé Na", updated.nicknameValue().orElseThrow());
    }

    @Test
    void invalidValueFailsInsteadOfBecomingEmpty() {
        var repository = new OptionalBoundaryDemo.InMemoryRepository();
        repository.save(
            new OptionalBoundaryDemo.CustomerRow("C1", "Lan", null)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> OptionalBoundaryDemo.update(
                repository, "C1", Map.of("nickname", 123)
            )
        );
    }

    @Test
    void pureApplyDoesNotMutateOriginal() {
        var original = new OptionalBoundaryDemo.Customer(
            "C1", "Lan", new OptionalBoundaryDemo.Named("A")
        );

        var changed = OptionalBoundaryDemo.apply(
            original, new OptionalBoundaryDemo.SetText("B")
        );

        assertEquals("A", original.nicknameValue().orElseThrow());
        assertEquals("B", changed.nicknameValue().orElseThrow());
    }
}
~~~

Đây là một bộ kiểm thử hành vi, không phụ thuộc danh tính của `Optional` hoặc tên class runtime của lambda. Trong thực tế cần thêm **integration tests** cho lớp HTTP parser và ORM để chắc chắn chúng không làm mất khác biệt absent/null trước khi dữ liệu tới `decodePatch`.

### 20.1. Kiểm thử lỗi hạ tầng phải khác không tìm thấy

Một fake repository có thể ném exception trong `findById` để xác minh service **không chuyển nó thành `Optional.empty()`**. Khi nối với HTTP, lỗi database thường thuộc nhánh 5xx hoặc chính sách xử lý lỗi cụ thể, không được coi là resource không tồn tại.

### 20.2. Kiểm thử PATCH trên dữ liệu thật phải có ba ca tối thiểu

~~~text
1. {}                   -> giữ nickname hiện tại
2. {"nickname": null}   -> xóa nickname hiện tại
3. {"nickname": "Lan"}  -> thay nickname hiện tại
~~~

Thêm ca invalid type, chuỗi trống, ID không tồn tại, bản ghi có nickname NULL từ trước, và cập nhật đồng thời nếu ứng dụng có khả năng đó.

### 20.3. Kiểm thử tính bất biến và tính idempotent

Hàm `apply` không sửa Customer cũ. Với những lệnh như `Clear` hoặc `SetText("Lan")`, áp dụng hai lần lên cùng bản ghi có thể cho **cùng giá trị cuối**; nhưng điều này **không tự khiến toàn bộ HTTP request idempotent** nếu `save` ghi audit, tăng version, gửi sự kiện hoặc phát sinh hiệu ứng khác. Phải phân biệt **phép đổi trạng thái thuần** với toàn bộ hiệu ứng hạ tầng.

## 21. Các lỗi thiết kế thường thấy khi chuyển qua ranh giới

### 21.1. Trả `Optional<Optional<T>>` mà không định nghĩa tầng nào có nghĩa gì

~~~java
Optional<Optional<String>> nested = Optional.of(Optional.empty());
~~~

Kiểu này có thể đúng khi ứng dụng thật sự cần hai chiều khả năng thiếu, nhưng không nên tạo một cách tình cờ do `map` thay vì `flatMap`, hoặc dùng thay PATCH ba trạng thái khi không có codec và tài liệu rõ.

### 21.2. Dùng một `Optional<String>` cho mọi cách thiếu dữ liệu

~~~text
Không tìm thấy user       -> empty
User có nickname null     -> empty
Request không gửi field   -> empty
Request gửi field null    -> empty
Database timeout          -> empty
~~~

Thiết kế này bỏ mất nguyên nhân. Một số tình huống có thể cố ý được **coalesce** nếu caller chỉ quan tâm “có nickname không”; nhưng **không được gộp** khi hành vi xử lý khác nhau.

### 21.3. Dùng `Optional` như một collection nhiều phần tử

`Optional<T>` chứa **tối đa một giá trị**; nếu truy vấn có 0..n phần tử, dùng `List<T>`/`Stream<T>` phù hợp hơn. `Optional<List<T>>` chỉ nên dùng khi cần diễn đạt **sự vắng mặt của chính collection**.

### 21.4. Gắn Optional field vào entity persistence mà không kiểm tra framework

Một Java type có `Optional<String>` không tự động nói cột DB là `VARCHAR NULL` hoặc JSON property phải bỏ khi empty. Kiểm tra mapping ở **lớp hạ tầng**, viết integration test và làm rõ schema.

### 21.5. Giấu hiệu ứng vào `orElseGet` hoặc `map` rồi gọi là thuần

~~~java
Optional<User> user = cache.findById(id)
    .or(() -> database.findById(id));
~~~

Nếu các phương thức `findById` ở đây trả `Optional<User>`, `Optional.or` lazy gọi database khi cache empty. Đây có thể là **chính sách cache fallback hợp lý** trong service. Nhưng việc nó có `or` không thay đổi thực tế rằng **truy cập database có I/O**. Cần quản lý lỗi, race, cache invalidation và transaction khi thích hợp.

### 21.6. Dùng `orElse` thay `orElseGet` với fallback gây I/O

~~~java
// database.fetchDefault() vẫn chạy dù primary present:
// primary.orElse(database.fetchDefault());

// Chỉ gọi khi empty:
// primary.orElseGet(database::fetchDefault);
~~~

Hai biểu thức có thể cho cùng kết quả nhưng **khác số lần hiệu ứng** và hiệu năng.

### 21.7. So identity của Optional hoặc đồng bộ trên nó

`Optional` là value-based. Không dùng `==` để quyết định “cùng giá trị Optional”, không giữ identity hash làm khóa lâu dài và không dùng `synchronized(optional)` làm giao thức khóa.

### 21.8. Chỉ dùng `isPresent()` rồi luôn gọi `get()`

~~~java
if (nickname.isPresent()) {
    System.out.println(nickname.get().strip());
}
~~~

Không sai về ngữ nghĩa nếu Optional không đổi giữa hai lời gọi, nhưng cách viết này thường dài và dễ phát sinh quên nhánh empty. `nickname.map(String::strip).ifPresent(System.out::println)` hoặc một phép tính trả giá trị thể hiện ý định tốt hơn trong các tình huống tương ứng.

### 21.9. Đổi Optional.empty thành mã lỗi mà không xét endpoint

Không tìm thấy entity qua `GET /customers/{id}` có thể là 404; không có phần tử qua `GET /customers?filter=...` có thể là HTTP 200 với `[]`. Không có một phép ánh xạ status HTTP duy nhất từ mọi Optional.

### 21.10. Nghĩ `Optional.empty` là snapshot an toàn của một hệ thống đang thay đổi

Một repository trả empty tại thời điểm truy vấn **không bảo đảm** entity vĩnh viễn không tồn tại. Với cập nhật cạnh tranh hoặc caching, cần chính sách nhất quán/transaction và xử lý các thao tác xảy ra sau đó.

## 22. Bảng quyết định theo từng ranh giới

Nếu phân vân nên dùng Optional ở đâu, trước hết hãy viết ra **ngữ nghĩa và số trạng thái** cần diễn đạt.

| Ranh giới hoặc nhu cầu | Biểu diễn thường phù hợp | Điều không nên tự giả định |
| --- | --- | --- |
| Phương thức tra cứu 0 hoặc 1 entity | `Optional<Entity>` return | Empty không có nghĩa database lỗi |
| Phương thức trả một giá trị bắt buộc | `T` non-null + validation | Không cần Optional chỉ để “phòng xa” |
| Phương thức trả nhiều kết quả | `List<T>`, `Stream<T>` | Empty list khác “không tải được” nếu có ý nghĩa riêng |
| Truy xuất thuộc tính có thể thiếu trong model nội bộ | Optional accessor hoặc kiểu miền rõ | Không nhất thiết phải lưu `Optional<T>` như field |
| Field trong ORM entity | Kiểu được ORM/schema hỗ trợ; nullable khi schema cho phép | `Optional<T>` field không tự tương ứng cột nullable |
| Lớp DTO ra/vào JSON | Schema + codec/null policy tường minh | Empty không tự bảo đảm omit hay serialize null |
| PATCH có absent/null/value | `Keep` / `Clear` / `SetValue` | `Optional<T>` chỉ có hai trạng thái |
| Truy vấn SQL không có hàng | `Optional<Row>` / kết quả truy vấn | Không giống có hàng với cột NULL |
| Kết quả có lỗi chi tiết | `Result<T,E>` hoặc exception có hợp đồng | Không ép mọi failure thành empty |
| Danh sách optional value cần bỏ phần tử thiếu | `flatMap(Optional::stream)` | Flatten làm mất thông tin vị trí thiếu |
| Số primitive có thể thiếu | `OptionalInt/Long/Double` khi phù hợp | Không tự giải quyết sai số, NaN, overflow |
| Domain entity với state thay đổi | Khóa định danh và trạng thái rõ | Không dùng Optional field thay transaction/version |

### 22.1. Đánh đổi cụ thể của Optional field

| Lựa chọn | Ưu điểm | Nhược điểm |
| --- | --- | --- |
| `record X(Optional<T> field)` | Thể hiện có/không rõ ở Java API nội bộ | Cần cấm `null` Optional; mapping/serialization có thể phức tạp |
| `private T nullableField` + getter `Optional<T>` | Hữu ích khi tích hợp schema nullable và che null ra ngoài | Vẫn có nullable representation nội bộ, cần duy trì invariant |
| `sealed interface State` với `Absent`/`Present` | Tên trạng thái miền rõ, có thể validate và thêm hành vi | Thêm kiểu/adapter, đôi khi quá phức tạp cho field đơn giản |
| DTO với `T` nullable theo schema | Đơn giản với một số serializer/ORM | API Java phải xử lý null tại ranh giới |
| PATCH command 3 nhánh | Bảo toàn absent/null/value và ý định nghiệp vụ | Phải decode và kiểm thử cẩn thận |

Không có một cách duy nhất áp dụng mọi nơi. Trong một ứng dụng nhỏ với API nội bộ, `Optional` field có thể đủ tốt. Trong hệ thống cần JSON public, migration schema, ORM hoặc cập nhật từng phần, **mô hình ranh giới tường minh** thường giảm lỗi về lâu dài.

### 22.2. Một quy tắc thiết kế dễ nhớ

~~~text
Optional     -> 0 hoặc 1 giá trị.
Collection   -> 0 đến nhiều giá trị.
Result/Either-> thành công hoặc lỗi có thông tin.
Patch ADT    -> không đổi / xóa / đặt giá trị.
Domain ADT   -> các trạng thái có ý nghĩa của miền.
SQL/JSON     -> biểu diễn lưu trữ/giao tiếp, cần adapter.
~~~

Hãy đặt **đúng kiểu ở đúng nơi**. Đó là nguyên tắc quan trọng hơn việc loại bỏ mọi `null` khỏi cú pháp Java bằng mọi giá.

## 23. Bài tập thực hành có lời giải

### Bài 1 — Chọn factory của Optional

Một phương thức nhận `String nickname` từ cột nullable của database. Viết phép đổi sang `Optional<String>`; phân biệt với trường hợp có invariant nickname luôn non-null.

**Lời giải:**

~~~java
Optional<String> optional = Optional.ofNullable(nickname);

// Chỉ dùng khi đã có hợp đồng nickname phải khác null:
// Optional<String> required = Optional.of(nickname);
~~~

`ofNullable` chuyển null thành empty. `of` phát hiện null bằng `NullPointerException`, hữu ích nếu null là lỗi invariant chứ không phải sự vắng mặt hợp lệ.

### Bài 2 — Mặc định eager và lazy

Đoạn sau có gọi `expensive()` khi nickname present không?

~~~java
Optional<String> nickname = Optional.of("Lan");
String value = nickname.orElse(expensive());
~~~

**Lời giải:** **Có**, vì đối số `expensive()` được đánh giá trước khi gọi `orElse`. Nếu muốn chỉ chạy khi empty:

~~~java
String value = nickname.orElseGet(() -> expensive());
~~~

Ở đây `expensive()` là hàm do ứng dụng định nghĩa; nếu nó có I/O, nó vẫn thuộc về boundary effect.

### Bài 3 — Phân biệt `map` và `flatMap`

Cho:

~~~java
record Address(String city) {}
record User(Optional<Address> address) {}
Optional<User> user = Optional.of(
    new User(Optional.of(new Address("Huế")))
);
~~~

`user.map(User::address)` trả kiểu gì? Làm sao lấy `Optional<String>` thành phố?

**Lời giải:** `Optional<Optional<Address>>`. Dùng:

~~~java
Optional<String> city = user
    .flatMap(User::address)
    .map(Address::city);
~~~

`flatMap` hợp nhất hai tầng khả năng thiếu thay vì để Optional lồng nhau.

### Bài 4 — `map` trả null

~~~java
Optional<Integer> value = Optional.of(5)
    .map(n -> (Integer) null);
~~~

Kết quả có ném lỗi không?

**Lời giải:** `value` là **`Optional.empty()`**, vì `Optional.map` biến kết quả null của mapper thành empty. Tuy nhiên, nếu null là bug, cách ánh xạ này có thể che giấu lỗi; cần validate theo hợp đồng.

### Bài 5 — Return type tìm kiếm

Một repository tra một khách hàng theo ID, có thể không tìm thấy, và một phương thức khác trả toàn bộ khách hàng theo điều kiện lọc. Nên chọn kiểu trả về nào?

**Lời giải:** `Optional<Customer> findById(String id)` và `List<Customer> search(Filter criteria)` (hoặc Stream nếu hợp đồng/lifecycle phù hợp). Search 0 kết quả thường được biểu diễn bằng list rỗng, không cần `Optional<List<Customer>>`.

### Bài 6 — SQL không có hàng so với cột NULL

Trong bảng `customers`, ID `"C1"` tồn tại nhưng `nickname` là SQL NULL. ID `"C9"` không tồn tại. Nếu `findById` trả `Optional<CustomerRow>`, phân biệt hai trường hợp thế nào?

**Lời giải:** `"C1"` trả **present `CustomerRow`** và thuộc tính `row.nickname()` nullable; `"C9"` trả **empty**. Không làm phẳng thành `Optional<String>` nếu caller cần trả 404 cho ID vắng mặt nhưng HTTP 200 cho hàng có nickname NULL.

### Bài 7 — Optional field có tự serialize JSON không?

Một record có `Optional<String> nickname`. Có thể khẳng định JSON luôn viết `"nickname": null` khi Optional empty không?

**Lời giải:** **Không.** Kết quả phụ thuộc bộ serialize, module hỗ trợ Optional và cấu hình inclusion/null handling. Phải công bố schema và kiểm thử trên stack thực tế; không dựa vào kiểu Java để suy ra format wire.

### Bài 8 — PATCH absent khác null

Cho ba JSON:

~~~json
{}
~~~

~~~json
{"nickname": null}
~~~

~~~json
{"nickname": "Lan"}
~~~

Giả sử hợp đồng PATCH là giữ/xóa/đặt. Biểu diễn ba trường hợp bằng kiểu miền nào?

**Lời giải:** `Keep`, `Clear`, `SetText("Lan")`. Một `Optional<String>` chỉ có hai nhánh nên không đủ nếu giữ nguyên và xóa cần hành vi khác nhau.

### Bài 9 — Không dùng Map.get để phân biệt absent/null

~~~java
Map<String, Object> payload = new HashMap<>();
payload.put("nickname", null);
~~~

Làm sao phân biệt trường `"nickname"` hiện diện với value null và trường `"nickname"` vắng mặt?

**Lời giải:**

~~~java
boolean supplied = payload.containsKey("nickname"); // true
Object value = payload.get("nickname");               // null
~~~

Kết hợp **`containsKey` trước** với `get`. `Optional.ofNullable(payload.get("nickname"))` làm cả absent và null thành empty.

### Bài 10 — Đừng che lỗi hạ tầng

Một phương thức bắt `SQLException` rồi trả `Optional.empty()`. Vấn đề là gì?

**Lời giải:** Nó khiến caller không phân biệt **không có dữ liệu** với **database không hoạt động**. Phải báo lỗi hạ tầng theo exception hoặc kiểu Result phù hợp; `Optional.empty()` chỉ dùng cho sự vắng mặt **theo hợp đồng**.

### Bài 11 — Optional trong danh sách

~~~java
List<Optional<Integer>> samples = List.of(
    Optional.of(10),
    Optional.empty(),
    Optional.of(20)
);
~~~

`samples.stream().flatMap(Optional::stream).toList()` trả gì? Có rủi ro về ý nghĩa dữ liệu không?

**Lời giải:** `[10, 20]`. Nó bỏ mục vắng mặt. Nếu thứ tự vị trí đo hoặc timestamp có ý nghĩa, việc bỏ một phần tử có thể làm mất thông tin; cần giữ cấu trúc có trạng thái thiếu.

### Bài 12 — Optional bên trong hay bên ngoài List?

Giải thích khác nhau giữa `Optional<List<String>>` và `List<Optional<String>>`.

**Lời giải:** Cái đầu nói **cả collection có thể không có**, cái sau nói **collection có mặt nhưng từng vị trí có thể thiếu**. `Optional.empty()` bên ngoài không có cùng ý nghĩa với `List.of()` rỗng nếu API phân biệt “chưa tải” và “đã tải, không có phần tử”.

### Bài 13 — Kiểm thử invariant của record Optional

~~~java
record UserView(Optional<String> nickname) {}
~~~

Vì sao vẫn cần constructor kiểm tra non-null?

**Lời giải:** Caller có thể tạo `new UserView(null)`. `Optional<T>` là kiểu tham chiếu, nên Java không tự cấm biến Optional nhận null. Có thể dùng:

~~~java
record UserView(Optional<String> nickname) {
    UserView {
        java.util.Objects.requireNonNull(nickname, "nickname");
    }
}
~~~

### Bài 14 — Optional không đồng nghĩa deep immutable

Cho:

~~~java
List<String> tags = new ArrayList<>(List.of("A"));
Optional<List<String>> maybeTags = Optional.of(tags);
tags.add("B");
~~~

`maybeTags.orElseThrow()` có thấy `"B"` không?

**Lời giải:** **Có**, Optional chỉ giữ tham chiếu đến list mutable. Nếu cần bảo vệ cấu trúc, tạo snapshot `List.copyOf(tags)` tại ranh giới, và nếu phần tử mutable thì cần chính sách deep copy/invariant riêng.

### Bài 15 — Optional value-based

Có nên dùng `a == b` để xác định hai `Optional.empty()` cùng trạng thái và đồng bộ bằng `synchronized(a)` không?

**Lời giải:** **Không.** `Optional` là value-based class. Dùng `a.equals(b)` khi muốn so giá trị, và dùng một đối tượng khóa có vòng đời rõ ràng nếu thật sự cần synchronization. Không dựa vào identity hoặc singleton empty.

### Bài 16 — Thiết kế service không phụ thuộc JSON

Một service nhận cả JSON request lẫn domain model. Hãy đề xuất cách tách:

**Gợi ý lời giải:** adapter HTTP **decode JSON** thành `NicknamePatch` (`Keep/Clear/SetText`), service nhận **command có kiểu**, gọi một **hàm thuần** tạo Customer mới, rồi repository lưu. Service không nên đoán absent/null từ `Optional<String>` đã mất thông tin; logic domain cũng không cần biết HTTP status.

### Bài 17 — Khi nào dùng `OptionalInt`?

`IntStream.max()` với nguồn rỗng trả gì? Khi nào thích hợp chuyển sang `int`?

**Lời giải:** Trả `OptionalInt.empty()`. Caller phải chọn mặc định (`orElse`) hoặc yêu cầu tồn tại (`orElseThrow`); dùng `getAsInt()` mù quáng trên stream rỗng sẽ ném lỗi. `OptionalInt` giúp diễn đạt một kết quả primitive có thể thiếu, không phải wrapper cho mọi field số.

### Bài 18 — Đọc code kết hợp cache và database

~~~java
Optional<User> result = cached.or(() -> repository.findById(id));
~~~

Trong điều kiện `cached` đã present, repository có bị gọi không? Phép tính đã trở thành hàm thuần chưa?

**Lời giải:** `Optional.or` **lazy**, không gọi supplier nếu `cached` present. Nếu empty, supplier có thể gọi repository. Tuy nhiên, lời gọi I/O đó vẫn là tác dụng phụ của boundary; `Optional.or` chỉ cung cấp cơ chế fallback, không bảo đảm purity.

## 24. Checklist khi thiết kế Optional ở ranh giới hệ thống

Trước khi quyết định lưu/đưa Optional qua một lớp, hãy kiểm tra:

1. **Có tối đa một giá trị thật không?** Nếu là 0..n, ưu tiên collection.
2. **Empty có nghĩa chính xác gì?** Không tìm thấy entity, thuộc tính chưa đặt, chưa tải, hay lỗi?
3. **Lỗi hạ tầng có được phân biệt với vắng mặt không?** Không nuốt exception thành empty.
4. **Có cần thông tin nguyên nhân không?** Dùng `Result/Either` hoặc kiểu miền thay vì Optional hai nhánh.
5. **Đây là return type, field hay parameter?** Optional thường diễn đạt return type tốt; field/parameter cần cân nhắc thêm.
6. **Field Optional có thể bị truyền null không?** Đã có validation constructor/invariant chưa?
7. **Nếu field được serialize, format wire đã được định nghĩa chưa?** JSON omit/null/value có test không?
8. **ORM có hỗ trợ kiểu field này không?** Nullable column và converter có hợp đồng không?
9. **Không có hàng đã được phân biệt với cột NULL chưa?** Có làm phẳng quá sớm không?
10. **PATCH có ba trạng thái không?** Key absent, key null và giá trị phải được giữ từ decoder.
11. **Có dùng `Map.get` thay vì `containsKey` khi cần phân biệt absent/null không?**
12. **Có dùng `orElse` với fallback đắt hoặc có I/O không?** Cân nhắc `orElseGet`/`or`.
13. **Có dùng `flatMap` đúng khi mapper trả Optional không?** Tránh vô tình tạo nested Optional.
14. **Có bỏ vị trí thiếu khi flatten `Optional.stream` không?** Đó có đúng nghiệp vụ không?
15. **Có giữ Optional như value-based class không?** Không dựa vào identity, hash identity hoặc synchronization.
16. **T có bất biến không?** Optional không deep-copy value; kiểm soát mutable object con.
17. **Thuần hay có tác dụng phụ?** Repository, JSON/HTTP và lưu trữ ở lớp biên; xử lý trạng thái miền có thể là hàm thuần.
18. **Trạng thái không hợp lệ có bị nuốt thành empty không?** Invalid input cần validation rõ.
19. **Có concurrency/transaction/version không?** Optional không thay cơ chế đảm bảo nhất quán.
20. **Đã kiểm thử ba nhánh PATCH, row missing, column NULL, lỗi repository, serialization và nullability chưa?**

## 25. Tổng kết: Optional là một công cụ mô hình hóa, không phải schema

`Optional<T>` rất hữu ích khi một phép tính hoặc truy vấn trả **0 hoặc 1 giá trị**. Các toán tử `map`, `filter`, `flatMap`, `or` và `orElseGet` cho phép hợp thành những bước xử lý mà không phải viết một mạng lưới `if (x != null)`. Đây là một ứng dụng thực tế của tư duy FP: **đưa khả năng thiếu vào kiểu dữ liệu** để các nhánh được nhìn thấy trong thiết kế API.

Tuy nhiên, **khả năng thiếu** không chỉ có một nghĩa. Cần phân biệt:

~~~text
Optional.empty() ở return type  -> không có một giá trị kết quả
SQL không có row                 -> entity không tồn tại
SQL row với column NULL          -> entity có thuộc tính chưa có giá trị
JSON field không xuất hiện       -> request không gửi trường
JSON field có giá trị null       -> request gửi null theo hợp đồng
Failure/timeout                  -> lỗi, không phải missing value bình thường
~~~

Khi cần nhiều hơn hai trạng thái, hãy dùng **kiểu miền hoặc command có những nhánh mang tên rõ**. Ở ranh giới Java–database–JSON, cần adapter tường minh để biến đổi biểu diễn mà không đánh mất thông tin trước khi xử lý nghiệp vụ.

**Kết luận:** Thiết kế tốt không phải thay tất cả `null` bằng `Optional`, mà là chọn **đúng kiểu cho đúng ý nghĩa**: `Optional` ở những API trả 0..1 giá trị, collection cho 0..n, `Result/Either` cho lỗi có thông tin, kiểu miền cho trạng thái nghiệp vụ và **PATCH ADT cho giữ/xóa/đặt giá trị**. Dữ liệu bất biến giúp việc suy luận ổn định; **functional core** xử lý giá trị, còn **HTTP, ORM, truy vấn và lưu trữ** quản lý tác dụng phụ ở ranh giới. Đó là nền tảng để ứng dụng Java vừa tận dụng Functional Programming vừa tránh những lỗi khó phát hiện về trạng thái thiếu dữ liệu.



