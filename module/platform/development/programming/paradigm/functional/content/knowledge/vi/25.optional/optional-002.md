# of, ofNullable, empty và chọn cách tạo theo hợp đồng

## Mục tiêu học tập

Trong Java, không phải mọi lời gọi đều chắc chắn tạo ra một giá trị. Việc tìm khách hàng theo mã có thể không có kết quả; người dùng có thể không nhập tên đệm; một phép tra cứu cấu hình có thể thiếu khóa. Trước đây, nhiều API trả `null` để diễn đạt sự vắng mặt, khiến người gọi phải nhớ kiểm tra `null` ở mọi bước. **`Optional<T>`** là một kiểu chứa mô tả rõ rằng kết quả **có thể có một giá trị kiểu `T` hoặc không có giá trị**.

Tuy nhiên, cách tạo `Optional` cũng là một **quyết định thiết kế hợp đồng**. Ba phương thức tĩnh `Optional.of`, `Optional.ofNullable` và `Optional.empty` không chỉ khác cú pháp: chúng cho người đọc biết hệ thống **có đảm bảo giá trị khác `null` hay không**, liệu `null` từ API cũ **có được phép hiểu là vắng mặt** và **khi nào việc không có dữ liệu là kết quả có chủ ý**.

Sau bài học, người học có thể:

- Phân biệt các kiểu đầu vào và kết quả của `Optional.of(value)`, `Optional.ofNullable(value)` và `Optional.empty()`.
- Giải thích chính xác `Optional.of(null)` ném lỗi, còn `ofNullable(null)` trả empty.
- Chọn factory theo **hợp đồng dữ liệu**, không chọn `ofNullable` theo thói quen để che mọi giá trị `null`.
- Thiết kế API trả `Optional<T>` khi “không tìm thấy” là trường hợp hợp lệ; phân biệt với dữ liệu sai và lỗi hạ tầng.
- Đọc các chuỗi `map`, `flatMap`, `filter`, `orElse`, `orElseGet`, `or`, `stream` mà không lẫn bước **tạo** với bước **tiêu thụ** Optional.
- Tránh các lỗi phổ biến: trả `null` thay cho `Optional.empty()`, dùng `get()` thiếu kiểm tra, lồng `Optional<Optional<T>>` hoặc so sánh Optional bằng `==`.
- Áp dụng với dữ liệu từ repository, form người dùng và API legacy, cùng các biến thể nguyên thủy `OptionalInt`, `OptionalLong`, `OptionalDouble`.

> Bài học dùng Java 8 trở lên. `Optional.stream()` và `Optional.or(...)` có từ Java 9; `Optional.isEmpty()` có từ Java 11; chương trình mẫu hoàn chỉnh dùng `record` và các tiện ích Java 17+. Các đoạn ví dụ độc lập nhằm minh họa hợp đồng; chúng không nhất thiết được ghép nguyên xi vào cùng một tệp.

## 1. Vấn đề: `null` không giải thích được ý định

Giả sử repository có hàm:

```java
Customer findById(String id);
```

Nếu trả về `null`, người gọi phải tự suy luận:

- Có phải khách hàng không tồn tại?
- Truy vấn có thất bại nhưng bị nuốt lỗi?
- Database trả một bản ghi không hợp lệ?
- Hàm có cho phép `null` theo hợp đồng không, hay đó là lỗi lập trình?

Không có chữ ký nào trong ví dụ trên giúp phân biệt các tình huống đó. Nếu gọi ngay:

```java
String email = repository.findById("u-404").email();
```

thì có thể xảy ra `NullPointerException` ở một vị trí xa nguyên nhân thật.

Một API công khai hơn có thể khai báo:

```java
Optional<Customer> findById(String id);
```

Khi ấy, ý nghĩa dự kiến là: *với một mã hợp lệ, kết quả có thể chứa khách hàng hoặc không tìm thấy*. Người gọi phải chủ động xử lý khả năng thiếu giá trị khi lấy dữ liệu.

`Optional<T>` giải quyết **khả năng vắng mặt**. Nó không tự biết vì sao dữ liệu thiếu, không tự xử lý database lỗi và không thay thế việc xác thực mã đầu vào.

### 1.1. Optional là kiểu chứa, không phải giá trị null mới

Ở mức mô hình:

```text
Optional<T>
    ├── Có một giá trị T khác null
    └── Không có giá trị

Ví dụ:
Optional<Customer>
    ├── Customer("u-1", ...)
    └── empty
```

Java `Optional` có thể dùng như một kiểu lựa chọn hai trường hợp, gần với `Option<T>` trong nhiều ngôn ngữ lập trình hàm. Nhưng không nên đồng nhất nó với một kiểu `Result<T, E>` có thể **mang mã lỗi cụ thể**: `Optional.empty()` không cho biết nguyên nhân.

### 1.2. Ba cách tạo quan trọng nhất

```java
Optional<String> definitelyPresent = Optional.of("An");

String maybeNickname = null;
Optional<String> possiblyPresent =
    Optional.ofNullable(maybeNickname);

Optional<String> deliberatelyMissing =
    Optional.empty();
```

Ba biểu thức cùng có kiểu `Optional<String>` nhưng diễn đạt **ba mức chắc chắn của nguồn dữ liệu** khác nhau.

## 2. Bảng so sánh `of`, `ofNullable` và `empty`

| Factory | Tham số đầu vào | Khi đầu vào khác `null` | Khi đầu vào `null` | Thông điệp hợp đồng |
| --- | --- | --- | --- | --- |
| `Optional.of(value)` | `T value` | Optional chứa `value` | **Ném `NullPointerException`** | “Giá trị này phải tồn tại” |
| `Optional.ofNullable(value)` | `T value` | Optional chứa `value` | **Trả Optional rỗng** | “Nguồn này có thể thiếu dưới dạng null” |
| `Optional.empty()` | Không có | Không áp dụng | Không áp dụng | “Kết quả không có giá trị, có chủ ý” |

Có thể minh họa đường đi:

```mermaid
flowchart TD
    V["Giá trị đầu vào"] --> C{"Hợp đồng nguồn?"}
    C -->|"Bắt buộc khác null"| OF["Optional.of(value)"]
    C -->|"null nghĩa là vắng mặt"| ON["Optional.ofNullable(value)"]
    C -->|"Không có giá trị để trả"| EM["Optional.empty()"]
    OF --> NP{"value là null?"}
    NP -->|"Có"| ERR["NullPointerException"]
    NP -->|"Không"| SOME["Optional chứa giá trị"]
    ON --> Q{"value là null?"}
    Q -->|"Có"| NONE["Optional.empty"]
    Q -->|"Không"| SOME
    EM --> NONE
```

**Quy tắc ngắn:** `of` khẳng định *có giá trị*; `ofNullable` chuyển *nullable → Optional*; `empty` chủ động biểu diễn *không có giá trị*. Chọn sai factory có thể đổi hành vi lỗi của chương trình, chứ không chỉ đổi cách viết.

## 3. `Optional.of(value)`: đầu vào phải khác `null`

Chữ ký ở mức ý tưởng:

```java
public static <T> Optional<T> of(T value);
```

Ví dụ:

```java
Optional<Integer> port = Optional.of(8080);
Optional<String> mode = Optional.of("production");

System.out.println(port.isPresent()); // true
System.out.println(mode.orElse("default")); // "production"
```

Khi dùng `of`, người viết tuyên bố rõ rằng giá trị đầu vào **phải** có mặt. Nếu vi phạm:

```java
String email = null;

// Optional<String> invalid = Optional.of(email);
// Ném NullPointerException ngay tại lời gọi of(email).
```

Đây là lỗi **có chủ đích của hợp đồng factory**, không phải lỗi của `Optional`. Nó giúp phát hiện dữ liệu `null` tại một ranh giới mà lẽ ra không được xuất hiện.

### 3.1. Vì sao `of` hữu ích hơn `ofNullable` trong một số trường hợp?

Xét dữ liệu từ một hàm có cam kết luôn trả kết quả:

```java
static String applicationName() {
    return "Learning Platform";
}

Optional<String> name = Optional.of(applicationName());
```

Dù không cần bọc một giá trị luôn có vào Optional chỉ để trang trí, nếu API bao ngoài **bắt buộc trả Optional**, dùng `of` giữ lại tín hiệu “không được null”. Nếu `applicationName()` vô tình trả `null` sau khi refactor, `of` báo vi phạm ngay.

Ngược lại:

```java
Optional<String> name =
    Optional.ofNullable(applicationName());
```

sẽ đổi lỗi bất thường thành `Optional.empty()`, khiến caller có thể tưởng rằng việc không có tên ứng dụng là trạng thái nghiệp vụ hợp lệ.

**Không nên tự động thay `of` bằng `ofNullable` để tránh exception** nếu null thực chất là một lỗi dữ liệu phải được sửa.

### 3.2. Kiểu generic được suy luận từ giá trị

```java
Optional<String> text = Optional.of("hello");
Optional<Long> number = Optional.of(42L);
```

Java suy luận `T` là `String` và `Long`. Với kiểu primitive, generic phải dùng wrapper như `Integer`, `Long`, `Double`; các biến thể `OptionalInt`, `OptionalLong`, `OptionalDouble` có thể phù hợp hơn trong pipeline số.

### 3.3. `of` không sao chép hoặc đóng băng object

```java
List<String> mutable = new ArrayList<>();
mutable.add("A");

Optional<List<String>> wrapped =
    Optional.of(mutable);

mutable.add("B");

System.out.println(wrapped.orElseThrow());
// [A, B]
```

`Optional` chứa **tham chiếu tới list**, không tự snapshot hoặc biến list thành bất biến. Nếu cần dữ liệu ổn định, hãy dùng kiểu dữ liệu bất biến hoặc tạo bản sao với chính sách sở hữu rõ:

```java
Optional<List<String>> safeSnapshot =
    Optional.of(List.copyOf(mutable));
```

`List.copyOf` (Java 10+) trả list không thể chỉnh sửa qua API thông thường, nhưng không deep-copy các phần tử mutable bên trong.

## 4. `Optional.ofNullable(value)`: chuyển nguồn có thể null sang Optional

Chữ ký:

```java
public static <T> Optional<T> ofNullable(T value);
```

Phương thức này xử lý cả hai trường hợp:

```java
Optional<String> one = Optional.ofNullable("An");
Optional<String> two = Optional.ofNullable(null);

System.out.println(one.isPresent()); // true
System.out.println(two.isEmpty());   // true, Java 11+
```

Ở đây, `null` được chuyển thành **trạng thái không có giá trị** thay vì gây exception.

### 4.1. Trường hợp phù hợp: nối với API legacy có null nghĩa là “không tìm thấy”

Giả sử một repository cũ có hợp đồng:

```java
// Legacy: trả null khi không tìm thấy, ném exception nếu truy vấn lỗi.
Customer findNullableById(String id);
```

Có thể viết adapter hiện đại:

```java
Optional<Customer> findById(String id) {
    Objects.requireNonNull(id, "id");
    return Optional.ofNullable(
        legacyRepository.findNullableById(id)
    );
}
```

Khi ấy việc dùng `ofNullable` có ý nghĩa rõ ràng: **chuyển chính sách null của API cũ thành kiểu kết quả tường minh**. Nếu repository ném exception vì DB lỗi, exception vẫn được lan truyền; nó không bị `ofNullable` nuốt.

### 4.2. Trường hợp phù hợp: trường biểu mẫu được phép bỏ trống

```java
String middleNameFromForm = null;

Optional<String> middleName =
    Optional.ofNullable(middleNameFromForm);

String display = middleName.orElse("(không có tên đệm)");
```

Nếu tên đệm là thông tin tùy chọn, null ở ranh giới nhập dữ liệu có thể có nghĩa hợp lệ. Dùng `ofNullable` giúp biểu diễn rõ tình huống đó ở phần còn lại của chương trình.

Tuy nhiên, **chuỗi rỗng** `""` không tự trở thành empty:

```java
Optional<String> blank =
    Optional.ofNullable("");

// blank.isPresent() == true.
```

Nếu ứng dụng coi chuỗi rỗng hoặc chỉ có khoảng trắng là “không cung cấp”, cần đưa **quy tắc chuẩn hóa** thành một bước riêng:

```java
static Optional<String> normalizedNickname(String raw) {
    return Optional.ofNullable(raw)
        .map(String::strip)            // Java 11+
        .filter(s -> !s.isEmpty());
}

normalizedNickname(null);    // empty
normalizedNickname("  ");    // empty
normalizedNickname(" An ");  // Optional chứa "An"
```

`ofNullable` chỉ nhận biết `null`. Nó **không tự** hiểu các điều kiện nghiệp vụ như chuỗi trắng, giá trị âm, mã hết hạn hoặc tên không hợp lệ.

### 4.3. Dùng ofNullable có thể che mất lỗi hợp đồng

Ví dụ một hàm `loadRequiredSettings()` theo thiết kế **không bao giờ** trả null. Nếu dùng:

```java
Optional<Settings> settings =
    Optional.ofNullable(loadRequiredSettings());
```

thì có thể biến lỗi lập trình hoặc cấu hình thành tình huống “thiếu cấu hình” tưởng như hợp lệ. Nếu hợp đồng cần settings luôn tồn tại, hãy **khẳng định đầu vào khác null** bằng `Objects.requireNonNull` (hoặc `Optional.of` nếu thật sự cần Optional trong API).

Câu hỏi cần đặt ra không phải “dùng factory nào để tránh NPE?” mà là **“null từ nguồn này được phép đại diện cho điều gì?”**

## 5. `Optional.empty()`: chủ động biểu diễn không có kết quả

Chữ ký:

```java
public static <T> Optional<T> empty();
```

Khi biết chắc rằng **không có giá trị cần trả**, dùng `empty()` thay vì tạo một `Optional` từ `null`:

```java
static Optional<String> couponFor(boolean eligible) {
    if (!eligible) {
        return Optional.empty();
    }

    return Optional.of("WELCOME");
}
```

Ở đây, nhánh không đủ điều kiện không phải lỗi kỹ thuật; nó chỉ không có mã giảm giá theo quy tắc ví dụ.

### 5.1. Kiểu generic của empty

```java
Optional<Customer> missingCustomer = Optional.empty();
Optional<Integer> missingAge = Optional.empty();
```

Compiler dùng kiểu đích để suy luận `T`. Khi một biểu thức generic phức tạp cần tường minh:

```java
Optional<Customer> missing =
    Optional.<Customer>empty();
```

`Optional.empty()` không chứa `null` như một **giá trị có mặt**: nó biểu diễn **không có giá trị**.

### 5.2. Không giả định empty là một singleton theo danh tính

```java
Optional<String> a = Optional.empty();
Optional<String> b = Optional.ofNullable(null);

System.out.println(a.equals(b)); // true
```

Dù một implementation có thể tái sử dụng một instance cho empty, tài liệu Java không bảo đảm rằng `Optional.empty()` luôn trả **cùng object** trong mọi tình huống. **Không dùng `a == b` để kiểm tra Optional rỗng.**

Thay vào đó:

```java
boolean missing = a.isEmpty();      // Java 11+
boolean equivalent = a.equals(b);   // So sánh theo nội dung
```

Trong Java 8, có thể viết `!a.isPresent()` thay cho `isEmpty()`.

### 5.3. Optional là value-based class

`Optional` được xem là **value-based**: nên so sánh theo giá trị (`equals`) và không dựa vào danh tính instance. Không dùng một `Optional` làm khóa để `synchronized` hoặc dựa vào `System.identityHashCode` cho logic nghiệp vụ; việc dùng identity-sensitive operations với value-based classes có thể tạo hành vi không mong muốn.

Về thiết kế, điều quan trọng là **có/không có một giá trị**, chứ không phải wrapper Optional nào được cấp phát.

## 6. Chọn factory theo hợp đồng, không theo mẹo cú pháp

Xét ba câu hỏi khi viết một API trả `Optional<T>`:

1. **Giá trị `T` ở nhánh hiện tại chắc chắn khác null?** Nếu đúng và API cần Optional, dùng `Optional.of(value)`.
2. **Giá trị đến từ ranh giới cho phép null mang nghĩa “không có”?** Dùng `Optional.ofNullable(value)`.
3. **Luồng quyết định biết chắc không có kết quả?** Dùng `Optional.empty()`.

Bảng tình huống:

| Tình huống | Factory thường thích hợp | Giải thích |
| --- | --- | --- |
| Đã tạo `new Customer(...)` hợp lệ | `of(customer)` | Giá trị bắt buộc khác null |
| Repository legacy trả null khi không tìm thấy | `ofNullable(found)` | Chuyển null hợp lệ ở ranh giới |
| `Map.get(key)` và null được hiểu là thiếu | `ofNullable(map.get(key))` | Mô hình 0 hoặc 1 giá trị |
| Không đạt tiêu chí trả coupon | `empty()` | Không phát giá trị có chủ ý |
| Giá trị cấu hình bắt buộc nhưng API trả null do lỗi | Thường **báo lỗi**, không âm thầm `empty` | Thiếu dữ liệu bắt buộc không phải “vắng mặt hợp lệ” |
| Lỗi database hoặc mất kết nối | Ngoại lệ/`Result` có mã lỗi | Không nên biến lỗi thành empty |
| Parse chuỗi sai định dạng cần thông báo | `Result`/validation | Empty không giữ nguyên nhân |
| Trường tùy chọn từ request, null là bỏ qua | `ofNullable(value)` | Phù hợp ý nghĩa form |
| Chuỗi có thể rỗng hoặc whitespace | `ofNullable` rồi chuẩn hóa và `filter` | Quy tắc nghiệp vụ khác kiểm tra null |

Một lỗi thiết kế hay gặp:

```java
try {
    return Optional.ofNullable(database.query(id));
} catch (Exception error) {
    return Optional.empty(); // Dễ làm mất thông tin sự cố!
}
```

Nếu `database.query(id)` thất bại vì timeout, chuyển sang empty sẽ khiến caller tưởng **không tìm thấy bản ghi**. Thay vào đó, xác định hợp đồng xử lý lỗi rõ ràng: ném ngoại lệ hạ tầng đã định nghĩa, trả một kiểu `Result` hoặc lưu thông tin lỗi cho tầng gọi.

## 7. “Không tìm thấy”, “dữ liệu không hợp lệ” và “hạ tầng lỗi” không giống nhau

Một thao tác tìm khách hàng nhận mã `id` có thể có ít nhất ba kết quả:

- `id` hợp lệ nhưng không có khách hàng tương ứng.
- `id` không hợp lệ (null, rỗng hoặc sai định dạng).
- Truy vấn không thể thực hiện do hạ tầng gặp lỗi.

`Optional<Customer>` **chỉ biểu diễn được có khách hàng hoặc không có**. Nó không mang chi tiết để phân biệt mọi tình huống nói trên.

### 7.1. Một hợp đồng API rõ ràng

```java
static Optional<Customer> findCustomer(String id) {
    Objects.requireNonNull(id, "id");
    if (id.isBlank()) {
        throw new IllegalArgumentException("id rỗng");
    }

    Customer found = legacyRepository.findNullableById(id);
    return Optional.ofNullable(found);
}
```

Trong hợp đồng minh họa:

- `id == null`: lỗi tham số, ném `NullPointerException` từ `requireNonNull`.
- `id.isBlank()`: lỗi tham số, ném `IllegalArgumentException`.
- Không có bản ghi: repository trả null, adapter trả `Optional.empty()`.
- Có bản ghi: trả `Optional.of(customer)` thông qua `ofNullable`.
- Truy vấn thất bại: exception hạ tầng được lan truyền hoặc được chuyển thành lỗi có kiểu ở tầng phù hợp.

Chính sách exception có thể khác theo dự án, nhưng phải **nhất quán và được công bố**, không để factory quyết định hộ toàn bộ ngữ nghĩa.

### 7.2. Khi cần lý do thất bại, hãy dùng kiểu tổng rõ ràng

Một ví dụ khái niệm:

```java
sealed interface LookupResult<T>
    permits Found, NotFound, LookupFailed {}

record Found<T>(T value) implements LookupResult<T> {}

record NotFound<T>() implements LookupResult<T> {}

record LookupFailed<T>(String message)
    implements LookupResult<T> {}
```

Với Java 17, sealed hierarchy + record có thể diễn đạt **ba biến thể**; nếu dùng `Result<T,E>`, ta có thể phân biệt thành công/thất bại bằng dữ liệu. `Optional<T>` thường thích hợp hơn khi **chỉ có absence hợp lệ, không cần chẩn đoán chi tiết**.

Các kiểu ví dụ này không bắt buộc thay thế exception hạ tầng. Thiết kế cần xét cả chính sách retry, logging, bảo mật thông tin lỗi và hợp đồng API.

## 8. Trả Optional ở ranh giới, đừng trả `null` thay cho Optional

Khi đã công bố:

```java
Optional<Customer> findCustomer(String id);
```

thì mọi đường trả kết quả phải cung cấp **một Optional khác null**. Đây là quy ước cực kỳ quan trọng. Sai:

```java
static Optional<String> broken(boolean found) {
    if (!found) {
        return null; // Vi phạm hợp đồng Optional!
    }

    return Optional.of("A");
}
```

Đúng:

```java
static Optional<String> correct(boolean found) {
    if (!found) {
        return Optional.empty();
    }

    return Optional.of("A");
}
```

Nếu caller nhận `null` thay vì `Optional.empty()`, lời gọi `optional.map(...)` hoặc `optional.orElse(...)` vẫn có thể gây `NullPointerException`. Bao ngoài Optional mà bên trong vẫn trả null cho trạng thái vắng mặt **làm mất lợi ích của kiểu trả về**.

### 8.1. Optional không phải kiểu trường bắt buộc của mọi DTO

Khuyến nghị thực dụng trong API Java là ưu tiên `Optional<T>` cho **kiểu trả về của phương thức có thể không có kết quả**. Việc dùng `Optional` làm:

- Tham số của mọi phương thức,
- Trường trong entity hoặc DTO,
- Phần tử của tất cả collection,
- Trường serialize trực tiếp sang JSON,

không phải lúc nào cũng thích hợp. Cần xem quy ước thư viện, framework, serialization và ý nghĩa miền. Nhiều API public nhận `Optional<T>` như tham số khiến caller phải tự tạo Optional chỉ để gọi một phương thức; overload hoặc kiểu dữ liệu miền riêng có thể rõ hơn.

Đặc biệt, Java `Optional` không implements `Serializable`; do đó dùng nó trong object yêu cầu Java native serialization cần được đánh giá kỹ. Điều đó không có nghĩa mọi framework JSON đều không hỗ trợ Optional, bởi framework có thể có module riêng.

### 8.2. Đừng bọc mọi giá trị vào Optional

Nếu một phương thức bảo đảm luôn trả một `Customer` hợp lệ, chữ ký:

```java
Customer currentAuthenticatedCustomer();
```

có thể rõ hơn:

```java
Optional<Customer> currentAuthenticatedCustomer();
```

nếu việc không có khách hàng được xác thực **không phải trạng thái hợp lệ** ở tầng ứng dụng đó. Optional nên biểu diễn **một khả năng thực sự trong hợp đồng**, không phải sự phòng ngừa chung chung trước mọi lỗi.

## 9. Optional được tạo rồi: cách tiêu thụ đúng

Việc chọn factory chỉ quyết định **có hay không có giá trị**. Sau đó, người dùng Optional cần quyết định **làm gì** với từng khả năng.

### 9.1. `isPresent` và `ifPresent`

```java
Optional<String> nickname = Optional.of("An");

if (nickname.isPresent()) {
    System.out.println(nickname.orElseThrow());
}

nickname.ifPresent(System.out::println);
```

`ifPresent` nhận `Consumer<T>` và chỉ thực thi khi có giá trị. Nó tiện cho hành động tại ranh giới như hiển thị hoặc ghi log, nhưng không phải lựa chọn duy nhất để xử lý dữ liệu.

### 9.2. `orElse`: lấy giá trị hoặc fallback

```java
String displayName = Optional.ofNullable(rawNickname)
    .orElse("Khách");

System.out.println(displayName);
```

`orElse(defaultValue)` trả giá trị đang có; nếu Optional empty, trả fallback. Giá trị fallback đã được **đánh giá trước khi gọi `orElse`** theo quy tắc đánh giá đối số của Java.

### 9.3. `orElseGet`: tạo fallback khi thật sự cần

```java
String name = Optional.of("An")
    .orElseGet(() -> loadDefaultName());
```

`loadDefaultName()` không được gọi trong ví dụ trên vì Optional đã có giá trị. So sánh:

```java
String name = Optional.of("An")
    .orElse(loadDefaultName());
```

`loadDefaultName()` được gọi để tính đối số `orElse` **ngay cả khi không cần dùng fallback**. Với fallback có I/O, cấp phát lớn hoặc tác dụng phụ, khác biệt này rất quan trọng.

`orElseGet` không làm fallback thuần; nó chỉ **trì hoãn** việc thực thi đến khi Optional rỗng. Trong logic nghiệp vụ thuần, tốt nhất fallback cũng là phép tính xác định dựa trên dữ liệu đã truyền.

### 9.4. `orElseThrow`: absence là lỗi ở ranh giới cụ thể

```java
Customer customer = findCustomer("u-1")
    .orElseThrow(() ->
        new IllegalStateException("Không có khách hàng cần thiết")
    );
```

Nếu hợp đồng tại nơi gọi yêu cầu bắt buộc có khách hàng, chuyển Optional empty thành exception có nghĩa. `orElseThrow()` không tham số có từ Java 10; biến thể nhận supplier exception có từ Java 8.

Không nên dùng `orElseThrow` ngay ở mọi nơi nếu vắng mặt vốn là kết quả hợp lệ cần xử lý bằng cách khác.

### 9.5. Tránh `get()` không kiểm tra

```java
Optional<String> empty = Optional.empty();

// empty.get() ném NoSuchElementException.
```

`get()` không làm mất khả năng vắng mặt. Nếu biết chắc Optional có giá trị, vẫn cần một invariant cụ thể giải thích lý do. Thường `map`, `orElse`, `ifPresent` hoặc `orElseThrow` giúp biểu đạt chủ ý tốt hơn.

## 10. `map`: biến đổi giá trị nếu nó có mặt

`Optional.map` nhận hàm `T → U`, chỉ áp dụng khi Optional có giá trị:

```java
Optional<String> raw = Optional.of("  An  ");

Optional<String> trimmed =
    raw.map(String::trim);

System.out.println(trimmed.orElse("")); // "An"
```

Nếu Optional rỗng:

```java
Optional<String> missing = Optional.<String>empty();

Optional<Integer> length =
    missing.map(String::length);

System.out.println(length.isPresent()); // false
```

`map` giữ **ý nghĩa ngữ cảnh có/không**. Đây là liên hệ trực tiếp với **Functor**: `map(identity)` phải giữ nguyên ý nghĩa Optional, và kết hợp nhiều `map` tương ứng với hợp thành hàm thuần trong miền thích hợp.

### 10.1. Một chi tiết quan trọng: mapper trả null

Theo hợp đồng Java `Optional.map`, nếu mapper trả `null`, kết quả là Optional rỗng:

```java
Optional<String> present = Optional.of("A");

Optional<Integer> result = present.map(value -> null);

System.out.println(result.isEmpty()); // true, Java 11+
```

Vì vậy, `map` hoạt động giống dùng `ofNullable` cho **giá trị trả về của mapper**. Tuy nhiên, nếu mapper có hợp đồng bắt buộc khác null, kết quả null có thể đang bị **che thành absence**. Hãy quyết định rõ null có được phép mang nghĩa đó hay không.

### 10.2. `filter` không biến false thành lỗi có mô tả

```java
Optional<String> nickname =
    Optional.ofNullable(rawNickname)
        .map(String::strip)
        .filter(s -> s.length() >= 2);
```

Nếu độ dài không đạt, Optional empty. Nhưng từ Optional này ta không biết nó rỗng vì **đầu vào vốn null** hay vì **chuỗi quá ngắn**. Nếu cần thông báo cụ thể, dùng một cấu trúc validation hoặc `Result` có thông tin lý do.

## 11. `flatMap`: tránh Optional lồng nhau

`Optional.flatMap` dùng khi hàm biến đổi một giá trị đang có thành **một Optional khác**. Thay vì để kết quả có hai lớp Optional, phép toán này nối hai bước thành một ngữ cảnh duy nhất.

Giả sử một phép biến đổi vốn đã trả `Optional<U>`:

```java
static Optional<Integer> parsePositive(String text) {
    if (text == null || text.isBlank()) {
        return Optional.empty();
    }

    try {
        int value = Integer.parseInt(text);
        return value > 0
            ? Optional.of(value)
            : Optional.empty();
    } catch (NumberFormatException error) {
        return Optional.empty();
    }
}
```

Nếu dùng `map`:

```java
Optional<String> raw = Optional.of("42");

Optional<Optional<Integer>> nested =
    raw.map(MyClass::parsePositive);
```

`MyClass` trong đoạn trên là **tên lớp giả định** chứa `parsePositive`; xem chương trình độc lập cuối bài để có ví dụ đầy đủ. Kết quả có hai lớp Optional, làm việc tiêu thụ khó hơn.

Dùng `flatMap`:

```java
Optional<Integer> parsed =
    raw.flatMap(MyClass::parsePositive);
```

Đọc theo mô hình:

```text
map     : Optional<T> + (T → U)           → Optional<U>
flatMap : Optional<T> + (T → Optional<U>) → Optional<U>
```

### 11.1. Null trong flatMap khác map

```java
Optional<String> source = Optional.of("A");

// source.map(s -> null) → Optional.empty()

// source.flatMap(s -> null)
// Ném NullPointerException vì mapper của flatMap phải
// trả một Optional khác null.
```

Nếu callback được khai báo trả `Optional<U>`, hãy trả `Optional.empty()` khi thiếu dữ liệu, **không trả `null`**.

### 11.2. Vì sao parse trả empty không luôn tốt?

Hàm `parsePositive` ở trên gộp “rỗng”, “không phải số” và “không dương” vào một kết quả empty. Chỉ nên thiết kế như vậy khi caller **chỉ cần biết có số dương hợp lệ hay không**. Nếu cần phân biệt lỗi, hãy dùng kiểu kết quả khác để không đánh mất thông tin.

## 12. `Optional.or` và `Optional.stream`: nối lựa chọn và pipeline

### 12.1. `or` chọn một Optional thay thế (Java 9+)

```java
Optional<String> preferred = Optional.empty();

Optional<String> chosen = preferred.or(
    () -> Optional.of("tên dự phòng")
);

System.out.println(chosen.orElse("ẩn danh"));
// "tên dự phòng"
```

`or` khác `orElse`:

- `orElse` trả **`T`**, không phải Optional.
- `or` trả **`Optional<T>`** và chỉ gọi supplier khi nguồn ban đầu empty.
- Supplier của `or` **phải trả Optional khác null**.

Ví dụ thứ tự nguồn dữ liệu:

```java
Optional<String> displayName =
    preferredNickname()
        .or(() -> nicknameFromProfile())
        .or(() -> Optional.of("Ẩn danh"));
```

Nếu một nhánh đã có giá trị, các supplier sau không cần chạy. Đây là cách hợp thành nhiều nguồn **tùy chọn**, không phải cách tự động bắt mọi exception từ nguồn trước.

### 12.2. `stream` đổi Optional thành luồng 0/1 phần tử (Java 9+)

```java
List<Optional<String>> names = List.of(
    Optional.of("An"),
    Optional.empty(),
    Optional.of("Bình")
);

List<String> presentNames = names.stream()
    .flatMap(Optional::stream)
    .collect(Collectors.toList());

// ["An", "Bình"]
```

`Optional.stream()` trả:

- Stream 1 phần tử nếu có giá trị.
- Stream rỗng nếu không có giá trị.

Nhờ đó, `flatMap(Optional::stream)` làm phẳng một danh sách chứa các kết quả tùy chọn mà không phải gọi `get()` nguy hiểm.

Từ Java 16+, một cách khác là `mapMulti` với `optional.ifPresent(out)`; nhưng chọn cách nào còn tùy phiên bản JDK và mức dễ đọc của pipeline.

## 13. Ranh giới API: `Map.get` và dữ liệu nullable

Một ví dụ phổ biến:

```java
Map<String, String> phoneById = Map.of(
    "u-1", "0900000000",
    "u-2", "0911111111"
);

Optional<String> phone =
    Optional.ofNullable(phoneById.get("u-404"));

// empty vì key không có.
```

`Map.get` trả null khi không có mapping. Nhưng với những loại Map **cho phép chứa value null**, `get(key) == null` có thể có hai nghĩa:

1. Không tồn tại key.
2. Có key nhưng giá trị được gán là null.

Nếu cần phân biệt hai trường hợp, chỉ dùng `Optional.ofNullable(map.get(key))` là **không đủ**. Cần kiểm tra `containsKey` hoặc dùng mô hình dữ liệu rõ ràng hơn:

```java
Map<String, String> legacyMap = new HashMap<>();
legacyMap.put("u-1", null);

System.out.println(legacyMap.containsKey("u-1")); // true
System.out.println(legacyMap.get("u-1"));          // null

Optional<String> value =
    Optional.ofNullable(legacyMap.get("u-1"));

// value là empty, không giữ được thông tin key có tồn tại.
```

Không nên ép mọi khác biệt về trạng thái miền nghiệp vụ vào một Optional khi dữ liệu có **hơn hai tình huống** cần phân biệt.

### 13.1. Repository và ranh giới thông tin

Một API repository có thể công bố:

```java
Optional<User> findById(UserId id);
```

Nó nên xử lý các trường hợp thống nhất:

- Không tìm thấy: trả empty.
- Tìm thấy: trả Optional chứa User hợp lệ.
- Truy vấn thất bại: báo lỗi theo chính sách, không giả dạng empty.
- ID sai: kiểm tra ở ranh giới trước khi tra cứu.

Việc dùng Optional **không tự đảm bảo** kết quả được phép tiết lộ cho người gọi; kiểm tra quyền truy cập và chính sách bảo mật phải được thực hiện ở nơi thích hợp.

## 14. Primitive Optional và chi phí boxing

Vì `Optional<T>` dùng generic, các primitive như `int` hoặc `long` được đóng hộp thành `Integer`, `Long`. Java có ba kiểu chuyên dụng:

| Kiểu | Tạo khi có giá trị | Tạo rỗng | Kiểm tra |
| --- | --- | --- | --- |
| `OptionalInt` | `OptionalInt.of(int)` | `OptionalInt.empty()` | `isPresent()` / `isEmpty()` |
| `OptionalLong` | `OptionalLong.of(long)` | `OptionalLong.empty()` | `isPresent()` / `isEmpty()` |
| `OptionalDouble` | `OptionalDouble.of(double)` | `OptionalDouble.empty()` | `isPresent()` / `isEmpty()` |

Ví dụ:

```java
OptionalInt age = OptionalInt.of(25);
OptionalInt unknownAge = OptionalInt.empty();

System.out.println(age.orElse(0)); // 25
System.out.println(unknownAge.orElse(0)); // 0
```

Không có overload `OptionalInt.ofNullable(...)`: kiểu `int` không nhận được `null`. Nếu nguồn là `Integer` nullable, có thể quyết định:

```java
Integer boxedAge = null;

OptionalInt age = boxedAge == null
    ? OptionalInt.empty()
    : OptionalInt.of(boxedAge);
```

Điều này tránh diễn đạt sai rằng primitive tự mang trạng thái null.

### 14.1. Khi nào nên dùng OptionalInt?

`IntStream.findFirst()`, `IntStream.max()` hoặc `IntStream.average()` dùng các kết quả chuyên biệt tương ứng. Trong pipeline lượng lớn dữ liệu primitive, chúng giúp tránh boxing không cần thiết. Nhưng với API miền nghiệp vụ thông thường, chọn kiểu phù hợp **về khả năng đọc và hợp đồng** quan trọng hơn việc tối ưu giả định.

`OptionalDouble.of(Double.NaN)` vẫn là Optional có giá trị (NaN), không phải empty. **Giá trị số đặc biệt** và **absence** là hai khái niệm độc lập.

## 15. Một ví dụ nghiệp vụ: tùy chọn và bắt buộc trong hồ sơ người dùng

Giả sử thông tin người dùng gồm:

- Mã người dùng: **bắt buộc**.
- Email: **bắt buộc**.
- Biệt danh nhập từ form: **tùy chọn**.
- Kết quả tìm người dùng theo ID: **có thể không tồn tại**.

Đầu vào khác nhau cần cách tạo Optional khác nhau.

### 15.1. Thuộc tính bắt buộc: xác thực, không đổi thành empty

```java
record User(String id, String email) {
    User {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(email, "email");
        if (id.isBlank() || email.isBlank()) {
            throw new IllegalArgumentException(
                "id và email phải có nội dung"
            );
        }
    }
}
```

Không có lý do để biến email bắt buộc thành `Optional.empty()` ngay trong constructor này; thiếu email là **vi phạm invariant** của `User`.

### 15.2. Thuộc tính tùy chọn: chuẩn hóa tại ranh giới

```java
static Optional<String> parseNickname(String raw) {
    return Optional.ofNullable(raw)
        .map(String::strip)
        .filter(s -> !s.isEmpty());
}
```

`raw == null` hoặc toàn khoảng trắng đều cho empty theo chính sách hồ sơ. Nếu nickname có chiều dài tối thiểu và cần **thông báo lỗi**, đừng dùng filter để âm thầm bỏ giá trị sai; hãy dùng validation tường minh.

### 15.3. Tra cứu người dùng theo ID

```java
static Optional<User> findUser(
    Map<String, User> users,
    String id
) {
    Objects.requireNonNull(users, "users");
    Objects.requireNonNull(id, "id");

    if (id.isBlank()) {
        throw new IllegalArgumentException("id rỗng");
    }

    return Optional.ofNullable(users.get(id));
}
```

Phương thức dùng `ofNullable` vì hợp đồng `Map.get` trả null cho key vắng mặt. Trong một `Map` chứa các `User` non-null, đây là cầu nối hợp lý từ API nullable tới API Optional.

### 15.4. Biểu diễn tên hiển thị

```java
static String displayName(
    User user,
    Optional<String> nickname
) {
    Objects.requireNonNull(user, "user");
    Objects.requireNonNull(nickname, "nickname");

    return nickname.orElse(user.email());
}
```

Đây là một ví dụ nhỏ nhận Optional làm tham số cho mục đích minh họa. Trong API ứng dụng thật, có thể cân nhắc dùng một **giá trị hồ sơ có kiểu** với trường nickname rõ ràng hoặc một phương thức nhận dữ liệu gốc đã chuẩn hóa, thay vì yêu cầu mọi caller bọc tham số thành Optional.

### 15.5. Không dùng Optional để che sự cố DB

Nếu repository thật trả `Optional<User>`, việc xây API nên phân biệt lỗi mạng, timeout, hủy giao dịch và “không tồn tại”. `Optional.empty()` chỉ nên đại diện cho **trạng thái vắng mặt đã định nghĩa** trong hợp đồng, không phải nơi gửi mọi lỗi chưa xử lý.

## 16. Chương trình Java 17+ hoàn chỉnh

Đặt mã sau trong tệp `OptionalFactoriesDemo.java` và chạy với JDK 17 trở lên. Chương trình minh họa ba factory, chuẩn hóa biệt danh, lookup nullable, xử lý thiếu giá trị và phép làm phẳng Optional trong Stream.

```java
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.stream.Collectors;

public class OptionalFactoriesDemo {

    record User(String id, String email) {
        User {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(email, "email");
            if (id.isBlank() || email.isBlank()) {
                throw new IllegalArgumentException(
                    "id và email không được rỗng"
                );
            }
        }
    }

    static final Map<String, User> USERS = Map.of(
        "u-1", new User("u-1", "an@example.test"),
        "u-2", new User("u-2", "binh@example.test")
    );

    static Optional<User> findUser(String id) {
        Objects.requireNonNull(id, "id");
        if (id.isBlank()) {
            throw new IllegalArgumentException("id rỗng");
        }

        // Map.get trả null khi ID không có trong Map.
        return Optional.ofNullable(USERS.get(id));
    }

    static Optional<String> parseNickname(String raw) {
        return Optional.ofNullable(raw)
            .map(String::strip)
            .filter(s -> !s.isEmpty());
    }

    static Optional<String> coupon(boolean eligible) {
        if (!eligible) {
            return Optional.empty();
        }

        // Giá trị đã biết và khác null.
        return Optional.of("WELCOME");
    }

    static String labelFor(String id, String rawNickname) {
        Optional<User> user = findUser(id);

        // Một ID không có bản ghi là absence hợp lệ.
        // Ở đây người gọi chọn fallback để hiển thị.
        String defaultName = user.map(User::email)
            .orElse("Khách");

        return parseNickname(rawNickname)
            .orElse(defaultName);
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Optional<String> known = Optional.of("An");
        Optional<String> nullable = Optional.ofNullable(null);
        Optional<String> absent = Optional.empty();

        check(known.isPresent(), "of phải có giá trị");
        check(nullable.isEmpty(), "ofNullable(null) phải rỗng");
        check(absent.isEmpty(), "empty phải rỗng");
        check(nullable.equals(absent), "hai Optional rỗng bằng nhau");

        check(findUser("u-1").isPresent(), "phải tìm thấy u-1");
        check(findUser("u-404").isEmpty(), "u-404 phải vắng mặt");

        check(parseNickname("  An  ").orElseThrow().equals("An"),
            "phải chuẩn hóa nickname");
        check(parseNickname("   ").isEmpty(),
            "chuỗi toàn khoảng trắng phải rỗng");

        check(coupon(false).isEmpty(), "không đủ điều kiện");
        check(coupon(true).orElseThrow().equals("WELCOME"),
            "phải trả coupon");

        System.out.println(labelFor("u-1", null));
        // an@example.test

        System.out.println(labelFor("u-1", "  Bắp  "));
        // Bắp

        System.out.println(labelFor("u-404", null));
        // Khách

        List<Optional<User>> lookupResults = List.of(
            findUser("u-1"),
            findUser("u-404"),
            findUser("u-2")
        );

        List<String> emails = lookupResults.stream()
            .flatMap(Optional::stream)
            .map(User::email)
            .collect(Collectors.toList());

        System.out.println(emails);
        // [an@example.test, binh@example.test]
    }
}
```

### 16.1. Vì sao chương trình chọn ba factory khác nhau?

- `Optional.of("An")`: literal được biết chắc không null.
- `Optional.ofNullable(null)`: mô phỏng nguồn nullable, chuyển null thành empty.
- `Optional.empty()`: chủ động mô tả việc không có giá trị.
- `findUser` dùng `ofNullable(USERS.get(id))`: Map trả null khi key không tồn tại.
- `parseNickname` dùng `ofNullable(raw)`: trường form có thể null theo hợp đồng.
- `coupon(false)` trả `empty()`: quyết định nghiệp vụ không phát coupon.
- `coupon(true)` dùng `of("WELCOME")`: mã coupon đã xác định và khác null.

Các phép gọi còn lại sử dụng `map`, `filter`, `orElse` và `Optional::stream` để biến đổi kết quả mà không ép buộc caller gọi `get()` thiếu kiểm tra.

### 16.2. Những gì ví dụ chưa giải quyết

Ví dụ dùng `Map.of` trong bộ nhớ, không có database thật; nó chưa minh họa authorization, retry, lỗi I/O, cập nhật đồng thời hoặc dữ liệu do người dùng cung cấp có thể độc hại. Những phần đó cần đặt ở ranh giới thực thi và bảo mật riêng. `Optional` chỉ mô hình hóa **một khả năng thiếu dữ liệu**, không phải toàn bộ giao thức nghiệp vụ.

## 17. Các nhầm lẫn phổ biến

1. **“`Optional.of(null)` sẽ tạo Optional rỗng.”** Sai: nó ném `NullPointerException`.
2. **“`Optional.ofNullable(x)` luôn là lựa chọn an toàn nhất.”** Sai khi null là lỗi hợp đồng phải được phát hiện thay vì coi như vắng mặt.
3. **“`Optional.empty()` chứa giá trị null.”** Sai: nó biểu diễn **không có giá trị**.
4. **“Hai Optional rỗng luôn là cùng một object.”** Không được dựa vào danh tính; dùng `equals` hoặc `isEmpty`.
5. **“Có thể trả `null` từ phương thức đã khai báo `Optional<T>`.”** Sai về thiết kế hợp đồng: caller kỳ vọng wrapper Optional không null.
6. **“Optional xóa hết NullPointerException trong Java.”** Sai: object bên ngoài vẫn có thể null, các mapper và method reference vẫn có thể gây lỗi.
7. **“`ofNullable("")` là empty.”** Sai: chuỗi rỗng là một String khác null, nên Optional vẫn present.
8. **“`ofNullable` tự chuẩn hóa khoảng trắng và kiểm tra định dạng.”** Sai: đó là logic riêng qua `map/filter` hoặc validation.
9. **“Optional.empty có nghĩa database gặp lỗi.”** Không nhất thiết; trong hợp đồng lookup, empty thường chỉ là không tìm thấy.
10. **“Optional có thể thay Result trong mọi trường hợp.”** Sai: Optional không mang lý do lỗi.
11. **“`map` và `flatMap` trên Optional luôn giống nhau.”** Sai khi callback trả `Optional<U>`; `map` tạo Optional lồng.
12. **“`Optional.map` với mapper trả null ném lỗi giống `flatMap`.”** Sai: `map` chuyển kết quả null thành empty; `flatMap` yêu cầu mapper trả Optional khác null.
13. **“`orElse(expensive())` chỉ gọi expensive khi Optional rỗng.”** Sai: đối số được đánh giá trước, kể cả khi có giá trị.
14. **“`Optional.get()` là cách tiêu thụ nên dùng ở mọi nơi.”** Sai: `get()` trên empty ném `NoSuchElementException` và có thể che ý định xử lý absence.
15. **“Một Map.get null luôn chứng minh key không tồn tại.”** Sai nếu Map cho phép value null.
16. **“Optional tự làm object bên trong bất biến.”** Sai: nó giữ tham chiếu tới giá trị, kể cả object mutable.
17. **“OptionalInt có phương thức ofNullable.”** Sai: primitive không nhận null; chọn giữa `of` và `empty`.
18. **“Optional.stream có từ Java 8.”** Sai: có từ Java 9.
19. **“Dùng Optional làm tham số, field và DTO ở mọi nơi luôn tốt hơn.”** Không phải quy tắc chung; cần xét API, framework và miền dữ liệu.
20. **“Optional là cách thay catch(Exception) -> empty.”** Sai: nuốt lỗi hệ thống thành absence sẽ gây khó giám sát và xử lý sai.

## 18. Bài tập thực hành

**Bài 1 — Chọn factory.** Một hàm vừa tạo `new User("u-1", ...)` thành công và cần trả `Optional<User>`. Nên dùng `of` hay `ofNullable`? Vì sao?

**Bài 2 — Nguồn nullable.** Repository legacy trả `null` khi không tìm thấy, ném exception khi DB lỗi. Viết adapter trả `Optional<Customer>` đúng hợp đồng.

**Bài 3 — Không có giá trị có chủ ý.** Một hệ thống chỉ phát mã ưu đãi khi khách hàng đạt điều kiện. Viết hàm `Optional<String> coupon(boolean eligible)` và dùng cả `of`, `empty` ở những nhánh phù hợp.

**Bài 4 — So sánh hai factory.** Dự đoán kết quả của `Optional.of(null)`, `Optional.ofNullable(null)` và `Optional.empty()`. Với giá trị `"An"`, `of` và `ofNullable` khác nhau thế nào về kết quả?

**Bài 5 — Chuỗi trống.** Vì sao `Optional.ofNullable("")` không empty? Viết phép chuẩn hóa để null, chuỗi rỗng và chuỗi toàn khoảng trắng đều được xem là vắng mặt.

**Bài 6 — Bẫy lỗi.** Hàm `loadRequiredConfig()` theo hợp đồng bắt buộc trả object cấu hình, nhưng một bug làm nó trả null. Vì sao `ofNullable` có thể che lỗi? Đề xuất cách phát hiện sớm.

**Bài 7 — Optional trả null.** Sửa phương thức `Optional<String> findCode(...)` đang dùng `return null` khi không tìm thấy. Nêu hậu quả nếu chưa sửa.

**Bài 8 — map và flatMap.** Cho `Optional<String> raw = Optional.of("42")` và `parsePositive(String) → Optional<Integer>`. Viết hai câu lệnh tương ứng với `map` và `flatMap`, nêu kiểu kết quả.

**Bài 9 — map trả null.** Với `Optional.of("A").map(s -> null)` và `Optional.of("A").flatMap(s -> null)`, so sánh hành vi.

**Bài 10 — Fallback.** Vì sao `Optional.of("An").orElse(expensive())` vẫn gọi `expensive()`? Viết lại để không đánh giá fallback khi không cần.

**Bài 11 — Map.get.** Một `HashMap` chứa key `"u-1"` với value null. Làm sao phân biệt “key không tồn tại” và “key tồn tại nhưng value null”? Vì sao một `Optional<String>` không giữ được cả ba trạng thái (vắng key / null / có chuỗi)?

**Bài 12 — Primitive.** Viết OptionalInt có giá trị 25 và OptionalInt rỗng. Nếu nguồn là `Integer` nullable, chuyển nó sang `OptionalInt` như thế nào?

**Bài 13 — Thiết kế lỗi.** Một parser phải báo riêng “chuỗi rỗng”, “không phải số” và “vượt miền int”. Vì sao `Optional<Integer>` chưa đủ? Đề xuất một kiểu kết quả có mã lỗi.

**Bài 14 — Optional.stream.** Cho danh sách `[Optional.of("A"), Optional.empty(), Optional.of("B")]`. Dùng Stream để lấy danh sách `["A","B"]` mà không dùng `get()`.

**Bài 15 — Value-based.** Vì sao không dùng `==` để xác định hai Optional rỗng có giống nhau? Viết phép kiểm tra đúng.

**Bài 16 — Hợp đồng tham số.** Phân tích hai chữ ký `sendNotice(String email)` và `sendNotice(Optional<String> email)`. Khi nào cái thứ hai làm API khó dùng hơn? Nếu email không có là trạng thái hợp lệ, có những cách mô hình nào ngoài Optional parameter?

### Gợi ý đáp án

- **Bài 1:** `Optional.of(user)` khi `user` chắc chắn khác null; dùng `of` khẳng định hợp đồng.
- **Bài 2:** `return Optional.ofNullable(legacyRepository.findNullableById(id));` với kiểm tra `id` trước khi gọi; không bắt mọi exception rồi chuyển thành empty.
- **Bài 3:** `if (!eligible) return Optional.empty(); return Optional.of("WELCOME");`.
- **Bài 4:** `of(null)` ném `NullPointerException`; hai cách sau trả empty. Với `"An"`, cả `of` và `ofNullable` đều trả Optional chứa `"An"`.
- **Bài 5:** `""` là String không null. Dùng `Optional.ofNullable(raw).map(String::strip).filter(s -> !s.isEmpty())`.
- **Bài 6:** `ofNullable` biến lỗi thành empty; dùng `Objects.requireNonNull(config, ...)` hoặc `Optional.of(config)` khi phải trả Optional, tùy thiết kế.
- **Bài 7:** Thay `return null` bằng `return Optional.empty()`. Nếu không, caller gọi `map/orElse` trên wrapper null vẫn có thể ném `NullPointerException`.
- **Bài 8:** `raw.map(MyClass::parsePositive)` cho `Optional<Optional<Integer>>`, còn `raw.flatMap(MyClass::parsePositive)` cho `Optional<Integer>`.
- **Bài 9:** `map` chuyển kết quả mapper null thành empty; `flatMap` ném `NullPointerException` vì mapper phải trả Optional.
- **Bài 10:** Java đánh giá đối số trước khi gọi `orElse`; dùng `orElseGet(() -> expensive())`.
- **Bài 11:** Dùng `containsKey` để phân biệt vắng key với value null; cần một kiểu có ba trạng thái nếu cả ba đều quan trọng.
- **Bài 12:** `OptionalInt.of(25)` và `OptionalInt.empty()`; với `Integer x` nullable, dùng `x == null ? OptionalInt.empty() : OptionalInt.of(x)`.
- **Bài 13:** Dùng kiểu tổng như `Parsed(value) | Invalid(reason)` hoặc `Result<Integer, ParseError>` để giữ nguyên nhân.
- **Bài 14:** `values.stream().flatMap(Optional::stream).collect(Collectors.toList())`.
- **Bài 15:** Optional là value-based, không dựa vào danh tính instance; dùng `a.isEmpty()` hoặc `a.equals(b)`.
- **Bài 16:** Nếu email luôn bắt buộc, `String email` kèm validation rõ hơn; nếu email tùy chọn, có thể dùng overload, record tham số có trạng thái có/không hoặc giá trị miền chuyên biệt tùy API.

## Kết luận

**`Optional.of`, `Optional.ofNullable` và `Optional.empty` đều tạo giá trị `Optional<T>`, nhưng chúng tuyên bố những hợp đồng khác nhau.** `of` yêu cầu đầu vào khác null và báo lỗi nếu vi phạm; `ofNullable` chuyển nguồn nullable có ý nghĩa “vắng mặt” thành Optional; `empty` chủ động biểu diễn không có kết quả. Sự lựa chọn đúng phải bắt đầu từ **ngữ nghĩa dữ liệu và trách nhiệm xử lý lỗi**, không chỉ từ mong muốn tránh `NullPointerException`.

Trong lập trình hàm Java, Optional giúp đặt khả năng thiếu dữ liệu vào kiểu trả về, kết hợp với `map`, `flatMap`, `filter` và các phép chọn fallback để mô tả phép tính rõ ràng. Tuy nhiên, Optional **không tự kiểm tra invariant**, không thay thế `Result` khi cần lý do lỗi, không làm object bên trong bất biến và không biến I/O thành hàm thuần. Sử dụng nó tại **ranh giới thích hợp**, giữ hợp đồng nhất quán và phân biệt sự vắng mặt hợp lệ với lỗi hệ thống sẽ giúp phần mềm dễ suy luận, kiểm thử và bảo trì hơn.
