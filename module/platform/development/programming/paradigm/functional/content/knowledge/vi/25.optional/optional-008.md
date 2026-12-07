# Xử lý nhiều giá trị tùy chọn có quan hệ hoặc độc lập

## 1. Khi một giá trị tùy chọn không còn là toàn bộ bài toán

`java.util.Optional<T>` biểu diễn hai khả năng: **có một giá trị kiểu `T`** hoặc **không có giá trị**. Khi chỉ tìm một khách hàng, ta có thể dùng `Optional<Customer>` mà không phải trả `null`. Tuy nhiên, ứng dụng thực tế thường làm việc với **nhiều kết quả có thể thiếu** cùng lúc.

Ví dụ, một màn hình giao hàng cần:

- Tìm khách hàng từ mã khách hàng; sau đó mới có thể tìm địa chỉ giao hàng của **chính khách hàng ấy**.
- Lấy mã bưu chính và số lượng từ hai trường nhập **độc lập**; chỉ tạo yêu cầu khi **cả hai** đều hợp lệ.
- Chọn email công việc, nếu không có thì dùng email cá nhân.
- Thu thập kết quả parse nhiều dòng; quyết định **bỏ qua dòng lỗi** hay **từ chối toàn bộ lô**.

Bốn yêu cầu này trông giống nhau vì đều có `Optional`, nhưng **quan hệ giữa các giá trị** khác nhau. Chọn sai cách nối sẽ làm mất dữ liệu, che nguyên nhân thất bại hoặc thực hiện công việc không cần thiết.

Bài thuộc chương **Optional**, trong module **FUNCTIONAL_PROGRAMMING**, với mục tiêu nắm tư duy lập trình hàm ở mức mô hình ngôn ngữ: pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, tác dụng phụ, Functor/Monad và những đánh đổi trong thiết kế phần mềm. Ví dụ sử dụng **Java 17**; những API xuất hiện từ Java 9 hoặc Java 16 sẽ được ghi rõ.

Trước tiên, hãy nhận diện bốn loại quan hệ:

| Quan hệ | Ý nghĩa | Công cụ thường phù hợp |
| --- | --- | --- |
| **Phụ thuộc** | Bước sau cần giá trị do bước trước tạo | `flatMap` và `map` |
| **Độc lập nhưng cùng bắt buộc** | Mỗi giá trị được tạo riêng; chỉ kết hợp nếu đủ tất cả | `map2`/`zip` tự định nghĩa, `flatMap` + `map`, `sequence` |
| **Phương án thay thế** | Ưu tiên nguồn A; nếu thiếu mới thử B | `or` hoặc `orElseGet` theo kiểu kết quả |
| **Chấp nhận một phần** | Không cần tất cả có giá trị; giữ những giá trị hiện diện | `Optional.stream`, báo cáo riêng phần thiếu |

**Thông điệp chính:** Không có một “pipeline Optional” đúng cho mọi tình huống. Cấu trúc chương trình phải phản ánh **dữ liệu nào phụ thuộc dữ liệu nào**, **giá trị nào bắt buộc** và **ý nghĩa của sự thiếu vắng**.

### Mục tiêu sau bài học

1. Phân biệt phụ thuộc dữ liệu với độc lập về mặt nghiệp vụ.
2. Dùng `map` và `flatMap` để nối kết quả Optional mà không tạo lồng nhau ngoài ý muốn.
3. Kết hợp hai hoặc nhiều Optional độc lập theo quy tắc **tất cả phải có**.
4. Chọn **giá trị có sẵn đầu tiên** theo thứ tự ưu tiên và kiểm soát lazy evaluation.
5. Chuyển `List<Optional<T>>` sang `Optional<List<T>>` khi cần toàn bộ kết quả; so sánh với việc chỉ lấy những giá trị hiện diện.
6. Viết `sequence` và `traverse` bằng Java 17, bảo toàn thứ tự và các bất biến.
7. Biết lúc nào `Optional` không còn đủ vì cần ghi nhận **tất cả lỗi**, vị trí lỗi hoặc trạng thái xử lý bất đồng bộ.
8. Thiết kế mã dễ đọc, có kiểu rõ và test được mà không giả định Optional tự xử lý I/O, đồng thời hoặc tràn số.

## 2. Hợp đồng của `Optional<T>` trước khi bắt đầu hợp thành

Trong Java:

```java
import java.util.Optional;

Optional<String> present = Optional.of("hello");
Optional<String> absent = Optional.empty();

Optional<String> fromInput =
    Optional.ofNullable(possiblyNullString);
```

Các factory có khác biệt quan trọng:

- `Optional.of(value)` yêu cầu `value` **khác `null`**; nếu null thì ném `NullPointerException`.
- `Optional.ofNullable(value)` trả `Optional.empty()` khi `value == null`.
- `Optional.empty()` biểu diễn thiếu giá trị mà không lưu nguyên nhân.

`Optional` là **kiểu giá trị có thể vắng mặt**, không phải kiểu báo lỗi. Không tìm thấy khách hàng, đầu vào chưa được cung cấp và dữ liệu không hợp lệ đều có thể bị quy về `empty` nếu người thiết kế cố chọn như vậy; nhưng những nguyên nhân này không giống nhau về nghiệp vụ.

### 2.1. Cách làm việc với Optional không cần `get()`

```java
Optional<String> maybeName = Optional.of("Lan");

String upper = maybeName
    .map(String::toUpperCase)
    .orElse("UNKNOWN");

// upper == "LAN"
```

`get()` sẽ ném `NoSuchElementException` khi Optional rỗng. Trong một pipeline, nên dùng `map`, `flatMap`, `filter`, `or`, `orElseGet`, `ifPresent` hoặc `orElseThrow` theo hợp đồng cần diễn đạt, thay vì gọi `get()` một cách đoán trước.

### 2.2. `Optional` không làm dữ liệu bên trong bất biến

```java
import java.util.ArrayList;
import java.util.List;

List<String> shared =
    new ArrayList<>(List.of("A"));

Optional<List<String>> wrapped =
    Optional.of(shared);

shared.add("B");

System.out.println(wrapped.orElseThrow());
// [A, B]
```

Bản thân Optional không cung cấp thao tác thay thế nội dung, nhưng nó **giữ tham chiếu tới cùng List**. Nếu cần snapshot cấu trúc danh sách:

```java
Optional<List<String>> snapshot =
    Optional.of(List.copyOf(shared));
```

`List.copyOf` ngăn việc thêm/xóa thông qua danh sách kết quả và tách thay đổi cấu trúc từ danh sách nguồn, nhưng không sao chép sâu các phần tử mutable.

## 3. Trước khi viết code, vẽ quan hệ giữa các giá trị

Hai sơ đồ dưới đây là cơ sở của cả bài.

### 3.1. Các bước phụ thuộc nhau

```text
CustomerId
    │ findCustomer(id)
    ▼
Optional<Customer>
    │ nếu Some(customer), findAddress(customer)
    ▼
Optional<Address>
    │ nếu Some(address), lấy thành phố
    ▼
Optional<String>
```

Không thể tìm địa chỉ của “khách hàng đã tìm thấy” khi `findCustomer` trả rỗng. Bước sau **phụ thuộc về dữ liệu** vào đầu ra của bước trước.

### 3.2. Các đầu vào độc lập, cùng cần thiết

```text
RawPostalCode ── normalize ──> Optional<PostalCode> ─┐
                                                      │
RawQuantity   ── parse ──────> Optional<Integer> ─────┤
                                                      ▼
                                             combine if all present
                                                      │
                                                      ▼
                                            Optional<ShippingRequest>
```

Hai phép kiểm tra có thể được tính riêng: không cần có số lượng trước mới chuẩn hóa mã bưu chính, hay ngược lại. Tuy nhiên, **kết quả cuối đòi cả hai**.

Sự độc lập về dữ liệu **không đồng nghĩa** callback bắt buộc phải chạy song song, cũng không đồng nghĩa Java tự đánh giá cả hai. Cách xây biểu thức quyết định thời điểm tính toán và có thể ảnh hưởng khả năng dừng sớm.

## 4. Hai phép toán cốt lõi: `map` và `flatMap`

### 4.1. `map` biến đổi giá trị được chứa

```java
Optional<String> raw = Optional.of("  HELLO  ");

Optional<String> normalized =
    raw.map(value -> value.trim().toLowerCase());

System.out.println(normalized);
// Optional[hello]
```

Hình thức kiểu:

```text
map : Optional<A> × (A → B) → Optional<B>
```

Khi Optional rỗng, mapper **không chạy** và kết quả rỗng.

```java
Optional<Integer> absent = Optional.empty();

Optional<Integer> doubled =
    absent.map(n -> n * 2);

// Optional.empty()
```

### 4.2. `flatMap` nối một phép toán cũng trả Optional

```java
static Optional<Integer> parsePositiveInt(String raw) {
    if (raw == null || !raw.matches("[1-9][0-9]*")) {
        return Optional.empty();
    }

    try {
        return Optional.of(Integer.parseInt(raw));
    } catch (NumberFormatException exception) {
        return Optional.empty();
    }
}
```

Phép `parsePositiveInt` từ `String` sang `Optional<Integer>` đã biểu diễn khả năng thất bại. Nếu dùng `map`:

```java
Optional<String> input = Optional.of("12");

Optional<Optional<Integer>> nested =
    input.map(value -> parsePositiveInt(value));
```

Ta có hai lớp Optional:

```text
Optional<String>
    .map(String → Optional<Integer>)
        =
Optional<Optional<Integer>>
```

Nếu muốn **một lớp Optional**:

```java
Optional<Integer> value =
    input.flatMap(text -> parsePositiveInt(text));

// Optional[12]
```

Dạng kiểu:

```text
flatMap : Optional<A> × (A → Optional<B>) → Optional<B>
```

**Phân biệt:** `map` không phải “sai” khi mapper trả Optional; đôi khi lồng nhiều lớp là đúng ngữ nghĩa. Nhưng nếu mục tiêu là nối các bước có thể thiếu giá trị và dừng ngay khi thiếu, `flatMap` thường là cấu trúc cần dùng.

### 4.3. Điều kiện null của hai phép toán khác nhau

`Optional.map` sử dụng chính sách tương đương `ofNullable` đối với **kết quả mapper**: nếu mapper trả `null`, Optional kết quả **rỗng**. Ngược lại, callback đưa vào `Optional.flatMap` phải trả một **Optional khác null**; trả `null` sẽ gây `NullPointerException`.

```java
Optional<String> source = Optional.of("A");

Optional<String> dropped =
    source.map(x -> (String) null);

// Optional.empty()

// Ném NullPointerException:
// source.flatMap(x -> (Optional<String>) null);
```

Không nên dùng `map` trả null như một cơ chế che lỗi lập trình. Nếu “không tìm thấy” là trường hợp bình thường, hãy trả `Optional.empty()` từ API nơi sinh giá trị; nếu mapper không được phép trả null, hãy kiểm tra invariant thay vì âm thầm cho mất dữ liệu.

## 5. Phụ thuộc dữ liệu: tìm khách hàng rồi mới tìm địa chỉ

Đặt một mô hình Java 17 nhỏ:

```java
record Customer(String id, String name) {}

record Address(String street, String city) {}
```

Hai helper nhận dữ liệu ổn định từ caller:

```java
import java.util.Map;
import java.util.Optional;

static Optional<Customer> findCustomer(
    String id,
    Map<String, Customer> customers
) {
    if (id == null) {
        return Optional.empty();
    }

    return Optional.ofNullable(customers.get(id));
}

static Optional<Address> findAddress(
    Customer customer,
    Map<String, Address> addressesByCustomerId
) {
    return Optional.ofNullable(
        addressesByCustomerId.get(customer.id())
    );
}
```

Giả sử hai Map là **snapshot đầu vào đã được kiểm tra**, không sửa đồng thời. Không có I/O hay trạng thái toàn cục trong hai phép tìm kiếm; cùng snapshot và cùng ID thì kết quả xác định.

### 5.1. Cách mệnh lệnh với kiểm tra từng bước

```java
static Optional<String> findCityImperative(
    String customerId,
    Map<String, Customer> customers,
    Map<String, Address> addresses
) {
    Optional<Customer> customer =
        findCustomer(customerId, customers);

    if (customer.isEmpty()) {
        return Optional.empty();
    }

    Optional<Address> address =
        findAddress(customer.orElseThrow(), addresses);

    if (address.isEmpty()) {
        return Optional.empty();
    }

    return Optional.of(address.orElseThrow().city());
}
```

Mã có thể đúng theo các invariant hiện tại, nhưng có các kiểm tra thiếu giá trị lặp lại và dùng `orElseThrow` để mở lớp Optional sau mỗi lần kiểm tra.

### 5.2. Dùng `flatMap` để phản ánh quan hệ phụ thuộc

```java
static Optional<String> findCity(
    String customerId,
    Map<String, Customer> customers,
    Map<String, Address> addresses
) {
    return findCustomer(customerId, customers)
        .flatMap(customer ->
            findAddress(customer, addresses))
        .map(Address::city);
}
```

Dòng dữ liệu:

1. `findCustomer` trả `Optional<Customer>`.
2. Nếu rỗng, callback của `flatMap` không chạy.
3. Nếu có Customer, `findAddress` dùng chính Customer đó và trả `Optional<Address>`.
4. Nếu có Address, `map(Address::city)` trả `Optional<String>`.

Đây là đặc điểm quan trọng của cách nối kiểu **Monad**: bước sau không thể chạy với một giá trị trung gian chưa tồn tại.

### 5.3. Phân biệt ba trạng thái có thể bị nén lại

Trong ví dụ, `Optional<String>` rỗng có thể mang một trong hai ý nghĩa:

- Không tìm được Customer.
- Có Customer nhưng không có Address.

Nếu caller cần thông báo lỗi chính xác, **một Optional rỗng là không đủ**. Khi đó nên dùng `Result<String, LookupProblem>` hoặc kiểu kết quả miền giữ lỗi có cấu trúc. `flatMap` chỉ quyết định cách nối, không tự phát minh thông tin về nguyên nhân thiếu dữ liệu.

## 6. Nhiều bước phụ thuộc: ngắn nhưng không nên khó đọc

Ví dụ một quy trình theo chuỗi:

```text
customerId
  → findCustomer
  → findAddress(customer)
  → validateServiceArea(address)
  → calculateZone(address)
```

Mỗi bước sau cần đầu ra bước trước. Ta có thể viết:

```java
record ServiceZone(String code) {}

static Optional<Address> serviceable(Address address) {
    return address.city().isBlank()
        ? Optional.empty()
        : Optional.of(address);
}

static Optional<ServiceZone> zoneOf(Address address) {
    return switch (address.city()) {
        case "Ha Noi" -> Optional.of(new ServiceZone("NORTH"));
        case "Da Nang" -> Optional.of(new ServiceZone("CENTRAL"));
        default -> Optional.empty();
    };
}

static Optional<ServiceZone> findZone(
    String customerId,
    Map<String, Customer> customers,
    Map<String, Address> addresses
) {
    return findCustomer(customerId, customers)
        .flatMap(c -> findAddress(c, addresses))
        .flatMap(address -> serviceable(address))
        .flatMap(address -> zoneOf(address));
}
```

`switch` biểu thức với nhãn chuỗi được hỗ trợ trong Java 17. Ví dụ chỉ dùng ba nhánh để minh họa; không được hiểu đây là bảng vùng giao hàng thực tế.

Nếu chuỗi `flatMap` trở thành nhiều bước kiểm tra khó hiểu, trích những hàm miền có tên rõ, hoặc dừng lại ở những ranh giới có nghĩa. **Không cần biến mọi biểu thức `if` thành một monad helper** nếu cách đó che quy tắc nghiệp vụ.

## 7. Độc lập nhưng cùng bắt buộc: kết hợp hai Optional

Giả sử một biểu mẫu có hai trường độc lập:

- Email đã chuẩn hóa.
- Số điện thoại đã chuẩn hóa.

Nghiệp vụ cần tạo một `Contact` **chỉ khi cả hai tồn tại**.

```java
record Contact(String email, String phone) {}

Optional<String> email =
    Optional.of("lan@example.test");

Optional<String> phone =
    Optional.of("0900000000");
```

Kết hợp bằng `flatMap` và `map`:

```java
Optional<Contact> contact =
    email.flatMap(e ->
        phone.map(p ->
            new Contact(e, p)
        )
    );
```

Nếu một trong hai Optional rỗng, kết quả là `Optional.empty()`.

| `email` | `phone` | `contact` |
| --- | --- | --- |
| Some | Some | Some(Contact) |
| Some | None | None |
| None | Some | None |
| None | None | None |

**Điểm khác với chuỗi phụ thuộc:** `phone` không được tính từ `e`. Chúng là **hai giá trị độc lập**, chỉ có **điều kiện tạo kết quả** cần cả hai. Cách viết `flatMap` ở đây là một cách kết hợp các ngữ cảnh, không có nghĩa bản chất nghiệp vụ của phone phụ thuộc vào email.

### 7.1. Tại sao không gọi `email.orElseThrow()` và `phone.orElseThrow()`?

```java
// Không nên mở Optional sớm chỉ để gom hai giá trị.
Contact badDesign = new Contact(
    email.orElseThrow(),
    phone.orElseThrow()
);
```

Đoạn này ném exception nếu bất kỳ giá trị nào thiếu, thay vì trả một `Optional<Contact>` cho caller xử lý thiếu dữ liệu theo cách rõ ràng.

Nếu “thiếu một trường” là **trạng thái hợp lệ của quá trình nhập**, giữ Optional. Nếu việc thiếu là **vi phạm hợp đồng bắt buộc và cần ném lỗi**, hãy quyết định điều đó ở ranh giới nghiệp vụ, không để việc gọi `get` hoặc `orElseThrow` ngẫu nhiên quyết định.

## 8. Viết `map2`: abstraction nhỏ cho hai đầu vào độc lập

Java `Optional` không có sẵn phương thức `zip` hoặc `map2` cho hai Optional. Ta có thể tự viết một helper hẹp.

### 8.1. Implementation Java 17

```java
import java.util.Objects;
import java.util.Optional;
import java.util.function.BiFunction;

static <A, B, R> Optional<R> map2(
    Optional<A> first,
    Optional<B> second,
    BiFunction<? super A, ? super B, ? extends R> combine
) {
    Objects.requireNonNull(first, "first");
    Objects.requireNonNull(second, "second");
    Objects.requireNonNull(combine, "combine");

    return first.flatMap(a ->
        second.map(b ->
            Objects.requireNonNull(
                combine.apply(a, b),
                "combined result"
            )
        )
    );
}
```

`map2` có hợp đồng:

```text
map2:
    Optional<A>
    × Optional<B>
    × (A, B → R)
    → Optional<R>
```

Nếu bất kỳ Optional nào rỗng, không gọi `combine`. Nếu cả hai có giá trị, gọi `combine` đúng một lần theo implementation này khi kết quả được tính bình thường.

Ta chủ ý **từ chối kết quả `null` từ `combine`** bằng `requireNonNull`. Nếu bỏ kiểm tra đó, `Optional.map` có thể chuyển kết quả null thành empty, khiến lỗi mapper bị hiểu nhầm là “một trong hai đầu vào thiếu”.

### 8.2. Sử dụng `map2` với record

```java
Optional<Contact> contact =
    map2(email, phone, Contact::new);
```

Nơi sử dụng nói được ý định: **kết hợp hai giá trị tùy chọn bằng constructor**, thay vì phải đọc cấu trúc callback lồng nhau mỗi lần.

### 8.3. Không nhất thiết trích helper ngay lần đầu

Nếu dự án chỉ có một chỗ kết hợp hai Optional, cách viết trực tiếp bằng `flatMap` và `map` có thể dễ đọc hơn. `map2` đáng trích khi hợp đồng “tất cả phải có; ghép bằng hàm thuần” lặp lại và có kiểm thử bảo vệ.

## 9. `zip`: tạo một cặp thay vì tính kết quả cuối ngay

Nếu hai giá trị cần giữ riêng để xử lý sau, có thể tạo một kiểu cặp:

```java
record Pair<A, B>(A first, B second) {}

static <A, B> Optional<Pair<A, B>> zip(
    Optional<A> first,
    Optional<B> second
) {
    return map2(first, second, Pair::new);
}
```

Sử dụng:

```java
Optional<Pair<String, String>> pair =
    zip(email, phone);

Optional<Contact> contactFromPair =
    pair.map(p -> new Contact(p.first(), p.second()));
```

`zip` và `map2` gần nhau về ngữ nghĩa:

- `zip` giữ **hai giá trị** trong một cấu trúc trung gian.
- `map2` áp dụng ngay hàm kết hợp để trả **một kiểu kết quả R**.

Không cần tự tạo nhiều lớp `Tuple1`, `Tuple2`, `Tuple3` nếu record có tên miền như `Contact` hoặc `ShippingRequest` đã diễn đạt rõ hơn.

## 10. Ba giá trị bắt buộc: `map3` hoặc ghép trực tiếp

Giả sử cần mã quốc gia, mã bưu chính và khối lượng để tính tuyến vận chuyển:

```java
record ShippingInput(
    String country,
    String postalCode,
    int weightGrams
) {}

Optional<String> country = Optional.of("VN");
Optional<String> postalCode = Optional.of("700000");
Optional<Integer> weight = Optional.of(500);
```

Ghép trực tiếp:

```java
Optional<ShippingInput> input =
    country.flatMap(c ->
        postalCode.flatMap(p ->
            weight.map(w ->
                new ShippingInput(c, p, w)
            )
        )
    );
```

Nếu có ba đến năm giá trị cùng bắt buộc, callback lồng có thể khó nhìn. Có thể trích helper `map3` nhưng phải giữ kiểu:

```java
@FunctionalInterface
interface TriFunction<A, B, C, R> {
    R apply(A first, B second, C third);
}

static <A, B, C, R> Optional<R> map3(
    Optional<A> a,
    Optional<B> b,
    Optional<C> c,
    TriFunction<? super A, ? super B, ? super C, ? extends R> combine
) {
    java.util.Objects.requireNonNull(a, "a");
    java.util.Objects.requireNonNull(b, "b");
    java.util.Objects.requireNonNull(c, "c");
    java.util.Objects.requireNonNull(combine, "combine");

    return a.flatMap(x ->
        b.flatMap(y ->
            c.map(z ->
                java.util.Objects.requireNonNull(
                    combine.apply(x, y, z),
                    "combined result"
                )
            )
        )
    );
}
```

Nơi dùng:

```java
Optional<ShippingInput> input =
    map3(country, postalCode, weight, ShippingInput::new);
```

`TriFunction` **không có sẵn** trong `java.util.function` của JDK; ta đã tự định nghĩa interface nhỏ này. Chỉ tạo abstraction ba tham số khi có nhu cầu dùng lại thực sự, tránh hình thành một thư viện generic quá rộng chỉ để thay vài biểu thức rõ ràng.

## 11. Độc lập không có nghĩa tất cả phải bắt buộc

Giả sử người dùng có thể cung cấp email, số điện thoại, cả hai hoặc không cung cấp cái nào, và mọi trạng thái đều hợp lệ.

Nếu ta viết:

```java
Optional<Contact> contact =
    map2(email, phone, Contact::new);
```

thì khi chỉ có email, kết quả là empty và **đánh mất email**. Đây là bug nghiệp vụ nếu chỉ cần giữ các kênh liên hệ hiện có.

Mô hình đúng hơn là **record chứa hai tùy chọn độc lập**:

```java
record ContactChannels(
    Optional<String> email,
    Optional<String> phone
) {
    ContactChannels {
        java.util.Objects.requireNonNull(email, "email");
        java.util.Objects.requireNonNull(phone, "phone");
    }
}
```

Sử dụng:

```java
ContactChannels channels = new ContactChannels(
    Optional.of("lan@example.test"),
    Optional.empty()
);

// email có, phone không: trạng thái hợp lệ.
```

So sánh:

| Nhu cầu | Kiểu kết quả phù hợp |
| --- | --- |
| Bắt buộc có **cả email và phone** | `Optional<Contact>` |
| Cho phép từng kênh thiếu riêng | `ContactChannels` chứa hai Optional |
| Bắt buộc có **ít nhất một kênh** | Kiểu dữ liệu bảo đảm điều kiện “ít nhất một” hoặc validation |
| Chỉ muốn chọn kênh ưu tiên | Một `Optional<String>` sau phép lựa chọn |

**Mấu chốt:** Quy tắc “bắt buộc tất cả” và quy tắc “mỗi trường có thể thiếu” là hai hợp đồng khác nhau. Không nên dùng `zip` làm mất dữ liệu chỉ vì nó trông gọn.

### 11.1. Lưu Optional làm trường có đánh đổi

`Optional` được thiết kế đặc biệt thuận tiện cho **kiểu trả về** có thể vắng mặt. Dùng nó làm component của record có thể chấp nhận được trong một mô hình nội bộ có kiểm soát, nhưng cần cân nhắc serialization, persistence, framework binding, API công khai và `Optional` không phải một kiểu Serializable chuẩn.

Với domain lớn, một sum type có tên rõ, record chuyên biệt hoặc lớp chứa invariant có thể tốt hơn. Không nên thay mọi trường nullable của entity/JPA bằng `Optional` một cách máy móc.

## 12. Có ít nhất một giá trị: đừng nhầm với “cả hai”

Với `email` và `phone`:

```java
boolean hasAnyContact =
    email.isPresent() || phone.isPresent();

boolean hasBothContacts =
    email.isPresent() && phone.isPresent();
```

Hai mệnh đề logic khác nhau:

```text
Ít nhất một:   email OR phone
Có cả hai:     email AND phone
```

Nếu chỉ cần biết “có kênh nào không”, `hasAnyContact` là đủ. Nếu phải trả về một giá trị liên hệ cụ thể, cần **quy tắc ưu tiên** hoặc kiểu biểu diễn cả hai.

### 12.1. Khi có hai kênh, quy tắc lựa chọn là nghiệp vụ

Nếu ưu tiên email và chỉ dùng phone khi email thiếu:

```java
Optional<String> preferred = email.or(() -> phone);
```

Nếu ưu tiên phone:

```java
Optional<String> preferred = phone.or(() -> email);
```

Kết quả khác nhau khi **cả hai đều hiện diện**. Do đó, `or` không phải một phép gộp giao hoán có thể đảo thứ tự tùy ý.

Nếu yêu cầu *chỉ một trong hai* được cung cấp, cần kiểm tra thêm:

```java
boolean exactlyOne =
    email.isPresent() != phone.isPresent();
```

Biểu thức XOR đúng cho hai boolean, nhưng không tự cho biết lỗi nào cần hiển thị khi có cả hai hoặc không có cái nào.

## 13. `Optional.or`: thử nguồn dự phòng theo thứ tự ưu tiên

Từ Java 9, `Optional.or` có chữ ký khái niệm:

```java
Optional<T> or(
    java.util.function.Supplier<? extends Optional<? extends T>> supplier
)
```

Nó trả **chính Optional hiện tại** khi có giá trị, chỉ gọi supplier khi Optional rỗng; supplier phải trả một Optional khác null.

Ví dụ:

```java
import java.util.Optional;

static Optional<String> workEmail(String userId) {
    return Optional.empty(); // dữ liệu mẫu
}

static Optional<String> personalEmail(String userId) {
    return Optional.of("lan@example.test");
}

Optional<String> chosen =
    workEmail("C-01")
        .or(() -> personalEmail("C-01"));

// Optional[lan@example.test]
```

**Điểm quan trọng:** `or` giữ **kiểu Optional** và thích hợp để tìm nguồn dự phòng. Nó khác `map2` vì chỉ cần **một** giá trị hiện diện.

### 13.1. Ưu tiên nguồn và lazy evaluation

```java
static Optional<String> primary() {
    System.out.println("primary requested");
    return Optional.of("main@example.test");
}

static Optional<String> backup() {
    System.out.println("backup requested");
    return Optional.of("backup@example.test");
}

Optional<String> chosen =
    primary().or(() -> backup());

// Chỉ gọi primary; supplier của backup không chạy.
```

`backup()` được đặt **bên trong supplier**, nên có thể tránh tính toán khi primary đã có giá trị.

### 13.2. Đừng tính sẵn nguồn phụ nếu muốn thực sự lười

```java
Optional<String> first = primary();
Optional<String> second = backup(); // Đã chạy ngay.

Optional<String> chosen = first.or(() -> second);
```

Ở đây `or` không gọi supplier khi first có giá trị, nhưng **phép tính `backup()` đã xảy ra trước đó**. Tính lười là tính chất của **cách xây biểu thức**, không phải phép màu của Optional.

## 14. `orElse`, `orElseGet` và `or` khác nhau thế nào?

Ba phương thức giải quyết hai loại câu hỏi khác nhau:

| Phương thức | Đầu vào dự phòng | Kiểu kết quả | Khi nào dự phòng được tạo/gọi? |
| --- | --- | --- | --- |
| `orElse(T other)` | Một giá trị `T` | `T` | Đối số biểu thức được tính trước lời gọi |
| `orElseGet(Supplier<T>)` | Hàm tạo `T` | `T` | Supplier chỉ chạy khi Optional rỗng |
| `or(Supplier<Optional<T>>)` | Hàm tạo Optional dự phòng | `Optional<T>` | Supplier chỉ chạy khi Optional rỗng |

Ví dụ:

```java
Optional<String> chosen = Optional.of("primary");

String a = chosen.orElse(expensiveDefault());
// expensiveDefault() đã được gọi trước khi orElse thực thi.

String b = chosen.orElseGet(() -> expensiveDefault());
// expensiveDefault() không chạy.

Optional<String> c = chosen.or(() ->
    Optional.of(expensiveDefault())
);
// Supplier không chạy; c vẫn là Optional[primary].
```

Nếu dự phòng là một hằng số không đắt, `orElse` rõ ràng. Nếu cần tìm bản ghi dự phòng hoặc thực hiện I/O, `or`/`orElseGet` giúp **không làm công việc thừa** theo thứ tự ưu tiên, nhưng I/O đó vẫn là tác dụng phụ và cần hợp đồng lỗi riêng.

### 14.1. Không dùng `orElse(null)` nếu muốn giữ ý nghĩa thiếu

```java
String emailOrNull = chosen.orElse(null);
```

Câu lệnh này đưa trạng thái vắng mặt trở lại biểu diễn `null`, có thể phù hợp ở **ranh giới API cũ**, nhưng không nên biến thành quy ước mặc định trong code miền nếu mục tiêu là giữ dữ liệu có kiểu Optional.

## 15. Các lựa chọn thay thế không giống những kết quả độc lập cùng cần

Ví dụ ba email ưu tiên:

```java
Optional<String> preferredEmail =
    workEmail("C-01")
        .or(() -> personalEmail("C-01"))
        .or(() -> Optional.of("support@example.test"));
```

Đây là **lựa chọn có thứ tự**, không phải phép hợp nhất ba giá trị. Kết quả chỉ giữ một email.

Ngược lại, nếu cần **cả ba bằng chứng** đã được thu thập (ví dụ ba chữ ký kiểm duyệt độc lập) thì `or` là sai: nó có thể bỏ qua hai giá trị còn lại khi tìm được một giá trị đầu tiên. Khi đó cần `map3`, `sequence` hoặc một kiểu báo cáo thu đủ dữ liệu.

### 15.1. Bảng quyết định nhanh

| Câu hỏi thực tế | Cách biểu diễn |
| --- | --- |
| Có giá trị A thì dùng A; không thì B | `A.or(() -> B)` |
| Bước B cần dữ liệu của A | `A.flatMap(a -> B(a))` |
| Cả A lẫn B phải có để tạo C | `map2(A, B, combine)` |
| A/B đều có thể thiếu, cần giữ cả hai | Record chứa hai Optional hoặc kiểu miền phù hợp |
| Có ít nhất một trong hai | `A.isPresent() || B.isPresent()`, kèm invariant nếu cần |
| Một trong hai không có thì cần nêu lỗi cụ thể | Validation/Result có lỗi, không chỉ Optional |

## 16. Danh sách nhiều Optional: bốn cấu trúc mang nghĩa khác nhau

Các kiểu sau không tương đương:

```text
Optional<List<T>>
List<Optional<T>>
List<T>
Optional<T>
```

- `Optional<List<T>>`: **cả danh sách** có hoặc không; nếu có, danh sách được phép rỗng.
- `List<Optional<T>>`: **từng vị trí** có hoặc không; danh sách vẫn giữ số vị trí ban đầu.
- `List<T>`: các giá trị hiện diện, không lưu chỗ đã thiếu.
- `Optional<T>`: chỉ một giá trị, có thể là kết quả tìm kiếm.

Ví dụ:

```java
import java.util.List;
import java.util.Optional;

List<Optional<String>> fields = List.of(
    Optional.of("A"),
    Optional.empty(),
    Optional.of("C")
);
```

Ba vị trí ban đầu là `Some("A")`, `None`, `Some("C")`. Nếu biến thành `List<String>` bằng cách bỏ None, sẽ chỉ còn hai phần tử và **mất thông tin vị trí số 2 đã thiếu**.

## 17. Chỉ lấy các giá trị hiện diện: `Optional.stream`

Từ Java 9, `Optional.stream()` trả:

- Stream có đúng một phần tử khi Optional có giá trị.
- Stream rỗng khi Optional thiếu.

Ta có thể dùng nó với `Stream.flatMap`:

```java
List<Optional<String>> fields = List.of(
    Optional.of("A"),
    Optional.empty(),
    Optional.of("C")
);

List<String> present = fields.stream()
    .flatMap(Optional::stream)
    .toList();

// [A, C]
```

`Stream.toList()` là API chuẩn từ Java 16; trên Java 17 có thể dùng trực tiếp. Danh sách trả bởi `Stream.toList()` không cho phép sửa cấu trúc.

### 17.1. Đây là “bỏ giá trị thiếu”, không phải “bắt buộc tất cả”

`flatMap(Optional::stream)` có thể rất đúng khi:

- Hiển thị các email đã có.
- Thu các mã sản phẩm parse thành công nếu **được phép bỏ dòng lỗi**.
- Gom các dữ liệu gợi ý không bắt buộc.

Nhưng sai khi:

- Một giao dịch phải có đủ tất cả trường.
- Một batch phải từ chối nếu bất kỳ dòng nào lỗi.
- Báo cáo phải hiển thị vị trí các ô còn thiếu.
- Bỏ thiếu khiến tổng số bản ghi, thứ tự hoặc khóa bị sai.

Đặc biệt, **trả về `List<T>` sau khi bỏ None không cho biết có bao nhiêu giá trị đã bị loại**, trừ khi thống kê riêng.

### 17.2. Giữ số lượng đầu vào và số lượng có giá trị

```java
long totalSlots = fields.size();

long presentSlots = fields.stream()
    .filter(Optional::isPresent)
    .count();

long missingSlots = totalSlots - presentSlots;

// totalSlots = 3, presentSlots = 2, missingSlots = 1
```

Với dữ liệu lớn hoặc có I/O, cần quyết định liệu phép thống kê có thể được thực hiện trong cùng một vòng duyệt hay cần báo cáo riêng, thay vì lặp quá nhiều lần chỉ để lấy count.

## 18. Bắt buộc tất cả hiện diện: `sequence`

Khi mỗi Optional đại diện một phần bắt buộc, ta muốn biến đổi:

```text
List<Optional<T>>
        │ sequence
        ▼
Optional<List<T>>
```

Hợp đồng:

- Nếu **mọi phần tử có giá trị**, trả `Optional.of(List<T>)`, giữ thứ tự.
- Nếu **bất kỳ phần tử nào thiếu**, trả `Optional.empty()`.
- Nếu danh sách đầu vào rỗng, trả `Optional.of(List.of())`, **không phải** Optional.empty.

### 18.1. Implementation Java 17

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

static <T> Optional<List<T>> sequence(
    List<Optional<T>> values
) {
    Objects.requireNonNull(values, "values");

    List<T> result = new ArrayList<>(values.size());

    for (Optional<T> value : values) {
        Objects.requireNonNull(value, "element Optional");

        if (value.isEmpty()) {
            return Optional.empty();
        }

        result.add(value.orElseThrow());
    }

    return Optional.of(List.copyOf(result));
}
```

Mã dùng một accumulator mutable **cục bộ**, không sửa `values` hoặc phần tử Optional. `List.copyOf` tạo một danh sách kết quả không cho sửa cấu trúc, nhưng không tự sao chép sâu các object `T` mutable. Với giả định không ai sửa `values` đồng thời và không có mutation bên ngoài làm sai dữ liệu, cách triển khai dễ kiểm thử và có kết quả xác định.

### 18.2. Ví dụ có đủ giá trị

```java
Optional<List<Integer>> all = sequence(List.of(
    Optional.of(2),
    Optional.of(4),
    Optional.of(6)
));

// Optional[[2, 4, 6]]
```

### 18.3. Ví dụ có phần tử thiếu

```java
Optional<List<Integer>> missing = sequence(List.of(
    Optional.of(2),
    Optional.empty(),
    Optional.of(6)
));

// Optional.empty()
```

### 18.4. Tập rỗng: tại sao kết quả là Some(danh sách rỗng)?

```java
Optional<List<Integer>> emptyInput =
    sequence(List.of());

// Optional[[]], không phải Optional.empty().
```

Theo logic “**mọi phần tử phải có**”, một danh sách không có phần tử **không chứa phần tử thiếu**, nên điều kiện đạt. Đây là giá trị đơn vị của phép xây danh sách, không phải lỗi.

Nhưng nếu nghiệp vụ đòi **ít nhất một bản ghi**, điều kiện đó phải được kiểm tra thêm trước hoặc sau `sequence`. Sự đúng về đại số không tự thay thế bất biến nghiệp vụ về số lượng tối thiểu.

## 19. `sequence` và việc dừng sớm

Implementation `sequence` ở trên trả `Optional.empty()` ngay khi phát hiện giá trị thiếu. Nếu các Optional đã được tạo sẵn, điều đó chỉ giúp tránh **đọc các phần tử còn lại**, chứ **không hoàn tác chi phí tạo các Optional ban đầu**.

```java
Optional<Integer> a = expensiveParse("invalid");
Optional<Integer> b = expensiveParse("10"); // Đã chạy.
Optional<Integer> c = expensiveParse("20"); // Đã chạy.

Optional<List<Integer>> all = sequence(List.of(a, b, c));
```

Dù `sequence` gặp empty ở phần tử đầu, `expensiveParse` cho b/c vẫn đã hoàn tất.

Nếu mục tiêu là **dừng ngay quá trình parse** khi một mục không hợp lệ, cần kết hợp **biến đổi và thu thập** trong một hàm như `traverse`, hoặc dùng mô hình supplier và xác định thứ tự đánh giá.

### 19.1. Fail-fast không phải accumulate-all

`sequence` kiểu Optional chỉ trả **có đủ hoặc không đủ**, không biết:

- Phần tử nào thiếu.
- Có bao nhiêu phần tử thiếu.
- Lý do từng phần tử thất bại.
- Có thể xử lý những phần tử hợp lệ còn lại không.

Nếu cần báo tất cả lỗi, phải dùng kiểu báo cáo/Validation có cấu trúc thay vì cố ép mọi thông tin vào một `Optional.empty()`.

## 20. `traverse`: vừa biến đổi vừa yêu cầu tất cả thành công

Cho:

```text
List<A> × (A → Optional<B>)
             │ traverse
             ▼
       Optional<List<B>>
```

`traverse` là phiên bản tiện lợi của “`map` từng phần tử thành Optional rồi `sequence`”, nhưng có thể **dừng sớm trước khi gọi mapper cho phần tử phía sau**.

### 20.1. Implementation Java 17

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Function;

static <A, B> Optional<List<B>> traverse(
    List<A> inputs,
    Function<? super A, Optional<B>> mapper
) {
    Objects.requireNonNull(inputs, "inputs");
    Objects.requireNonNull(mapper, "mapper");

    List<B> output = new ArrayList<>(inputs.size());

    for (A input : inputs) {
        Optional<B> value = Objects.requireNonNull(
            mapper.apply(input),
            "mapper returned null Optional"
        );

        if (value.isEmpty()) {
            return Optional.empty();
        }

        output.add(value.orElseThrow());
    }

    return Optional.of(List.copyOf(output));
}
```

Ví dụ:

```java
Optional<List<Integer>> allNumbers =
    traverse(
        List.of("2", "4", "6"),
        text -> parsePositiveInt(text)
    );

// Optional[[2, 4, 6]]
```

Nếu có chuỗi không hợp lệ:

```java
Optional<List<Integer>> failed =
    traverse(
        List.of("2", "bad", "6"),
        text -> parsePositiveInt(text)
    );

// Optional.empty()
```

Sau `"bad"`, vòng lặp dừng và **không gọi mapper** cho `"6"`. Điều này hữu ích nếu mapper là phép tính CPU thuần tốn kém; nhưng nếu nghiệp vụ cần thu **mọi nguyên nhân lỗi**, dừng sớm là chính sách không phù hợp.

### 20.2. `sequence` là một trường hợp đặc biệt của `traverse`

Về mặt khái niệm:

```text
sequence(values)
    =
traverse(values, identity)
```

Trong biểu thức trên, mỗi phần tử đầu vào của traverse đã là một `Optional<T>`, và mapper chỉ trả lại chính Optional ấy. Đây là mối liên hệ quan trọng giữa Functor/Applicative/Traversable: chuyển một **danh sách các ngữ cảnh** thành **một ngữ cảnh chứa danh sách**.

Không phải mọi container hoặc mọi hiệu ứng trong Java đều có một `traverse` chuẩn sẵn. Đoạn mã của bài là helper chuyên cho `List` và `Optional`, vừa đủ dùng khi dự án có nhu cầu tương ứng.

## 21. Đừng đánh mất vị trí: thu thông tin ô thiếu

Nếu mục tiêu là xác định **các vị trí thiếu**, không nên chỉ dùng `flatMap(Optional::stream)`.

```java
import java.util.List;
import java.util.Optional;
import java.util.stream.IntStream;

List<Optional<String>> columns = List.of(
    Optional.of("SKU"),
    Optional.empty(),
    Optional.of("100"),
    Optional.empty()
);

List<Integer> missingIndices = IntStream
    .range(0, columns.size())
    .filter(index -> columns.get(index).isEmpty())
    .boxed()
    .toList();

// [1, 3] theo chỉ số bắt đầu từ 0.
```

Nếu thông báo cho người dùng cuối, có thể đổi sang số cột bắt đầu từ 1.

### 21.1. Báo cáo giữ dữ liệu hợp lệ và thiếu

```java
record MissingColumn(int index, String field) {}

record RowInspection(
    List<String> availableValues,
    List<MissingColumn> missing
) {
    RowInspection {
        availableValues = List.copyOf(availableValues);
        missing = List.copyOf(missing);
    }
}
```

Record này có thể chứa các giá trị hiện diện và danh sách lỗi để hiển thị, nhưng **không giữ phép ánh xạ chính xác từ từng giá trị hiện diện về vị trí gốc**. Nếu cần, nên gắn cả chỉ số trong một record `IndexedValue<T>` thay vì chỉ lưu `List<String>`.

Ví dụ:

```java
record IndexedValue<T>(int index, T value) {}

List<IndexedValue<String>> available =
    IntStream.range(0, columns.size())
        .filter(i -> columns.get(i).isPresent())
        .mapToObj(i -> new IndexedValue<>(
            i,
            columns.get(i).orElseThrow()
        ))
        .toList();
```

Giữ chỉ số là bắt buộc trong các bài toán CSV, form nhiều trường, dữ liệu batch hoặc kết quả song song cần khôi phục thứ tự đầu vào.

## 22. Chấp nhận một phần hay từ chối tất cả: bảng chọn chính sách

Với ba đầu vào `["1", "bad", "3"]`:

| Mục tiêu | Phép xử lý phù hợp | Kết quả mong muốn |
| --- | --- | --- |
| Lấy những số parse được | `map(parse)` rồi `flatMap(Optional::stream)` | `[1, 3]` |
| Bắt buộc parse được cả ba | `traverse`/`sequence` | `Optional.empty()` |
| Báo chính xác phần tử lỗi | Indexed validation/report | Lỗi tại vị trí 1 |
| Tích lũy mọi lỗi | Validation với danh sách lỗi | Tất cả vị trí lỗi |
| Dừng ở lỗi đầu, giữ nguyên nhân | `Result<List<Integer>,Problem>` fail-fast | Lỗi đầu tiên có mã |
| Xử lý một phần và giữ cả lỗi | Batch report gồm successes/errors | `[1,3]` và lỗi tại vị trí 1 |

Không có lựa chọn nào “mang phong cách FP” hơn tất cả. Đúng hay sai phụ thuộc vào **hợp đồng nghiệp vụ**, đặc biệt khi xử lý tiền, dữ liệu định danh hoặc giao dịch phải bảo đảm tính nguyên tử.

### 22.1. Trường hợp bắt buộc không ghi dữ liệu khi có lỗi

Nếu một batch nhập kho phải được chấp nhận **toàn bộ hoặc không chấp nhận gì**, nên hoàn thành validation trước khi thực hiện I/O. `Optional.empty()` có thể báo thất bại tổng quát, nhưng thường chưa đủ cho UI; lúc đó một `Result<List<ValidRow>,List<RowIssue>>` hoặc cấu trúc Validation sẽ rõ ràng hơn.

Đừng đưa thao tác ghi DB vào mapper của `traverse` rồi hy vọng dừng sớm sẽ rollback những bản ghi đã ghi trước đó. Optional **không phải transaction**.

## 23. `Optional.filter` giúp diễn đạt một yêu cầu bổ sung

`filter` giữ giá trị hiện tại nếu predicate true, nếu false thì biến thành Optional rỗng.

```java
Optional<Integer> quantity = parsePositiveInt("5");

Optional<Integer> smallQuantity =
    quantity.filter(value -> value <= 10);

// Optional[5]
```

Có thể dùng trong bước phụ thuộc:

```java
Optional<Integer> quantityForSmallParcel =
    parsePositiveInt("12")
        .filter(q -> q <= 10);

// Optional.empty()
```

**Cảnh báo:** `empty` giờ có thể đến từ **không parse được** hoặc **vượt giới hạn 10**. Nếu caller cần biết nguyên nhân, trả `Result<Integer,QuantityProblem>` thay vì xóa cả hai trường hợp thành None.

### 23.1. Predicate cũng nên thuần

```java
Optional<String> normalized = Optional.of("  ABC  ")
    .map(String::trim)
    .filter(value -> !value.isEmpty());
```

Các bước ở đây chỉ phụ thuộc giá trị vào và không tạo tác dụng phụ. Nếu predicate ghi log hoặc gửi sự kiện, thay đổi pipeline có thể ảnh hưởng thời điểm/số lần tác dụng phụ; nên tách I/O ra ranh giới điều phối.

## 24. Case study: chuẩn bị yêu cầu thanh toán từ ba nguồn độc lập

Ta cần ba trường để tạo một yêu cầu nội bộ:

1. Khách hàng hợp lệ từ mã khách hàng.
2. Mã bưu chính được chuẩn hóa.
3. Số lượng sản phẩm là số nguyên dương.

Các phép kiểm tra có thể chạy độc lập trên **snapshot dữ liệu đầu vào**; kết quả cuối chỉ hợp lệ khi **cả ba có giá trị**.

### 24.1. Mô hình miền Java 17

```java
record RawCheckout(
    String customerId,
    String postalCode,
    String quantityText
) {}

record Customer(String id, String name) {}

record CheckoutInput(
    Customer customer,
    String postalCode,
    int quantity
) {}
```

`RawCheckout` là giá trị từ ranh giới ngoài, có thể chứa `null`. `CheckoutInput` được tạo từ các giá trị đã kiểm tra. Để bảo vệ invariant khi có caller khác tạo trực tiếp, trong hệ thống thật nên thêm compact constructor kiểm tra null, định dạng postal và quantity > 0.

### 24.2. Ba phép kiểm tra riêng

```java
import java.util.Locale;
import java.util.Map;
import java.util.Optional;

static Optional<Customer> lookupCustomer(
    String id,
    Map<String, Customer> customers
) {
    if (id == null || id.isBlank()) {
        return Optional.empty();
    }

    return Optional.ofNullable(customers.get(id));
}

static Optional<String> normalizePostalCode(String raw) {
    return Optional.ofNullable(raw)
        .map(value -> value.trim().toUpperCase(Locale.ROOT))
        .filter(value -> value.matches("[A-Z0-9 -]{3,12}"));
}

// Hàm parsePositiveInt đã được định nghĩa ở phần 4.
```

Định dạng `[A-Z0-9 -]{3,12}` chỉ để minh họa; **không phải** quy tắc chính xác của mọi hệ thống bưu chính. Trong sản phẩm thật cần dùng validator theo quốc gia và quy tắc địa phương, không suy từ ví dụ này.

### 24.3. Kết hợp bằng `map3`

```java
static Optional<CheckoutInput> prepareCheckout(
    RawCheckout raw,
    Map<String, Customer> customers
) {
    if (raw == null) {
        return Optional.empty();
    }

    Optional<Customer> customer =
        lookupCustomer(raw.customerId(), customers);

    Optional<String> postal =
        normalizePostalCode(raw.postalCode());

    Optional<Integer> quantity =
        parsePositiveInt(raw.quantityText());

    return map3(
        customer,
        postal,
        quantity,
        CheckoutInput::new
    );
}
```

Điểm thiết kế:

- Ba phép kiểm tra được gọi **trước** `map3`, dù một phép thất bại.
- `map3` không gọi constructor `CheckoutInput` nếu bất kỳ Optional nào rỗng.
- Không có I/O trong ví dụ; `customers` được giả định là snapshot ổn định.
- `Optional.empty()` không cho biết thiếu customer, postal hay quantity. Hợp đồng này chỉ phù hợp nếu caller **chỉ cần biết có thể tạo yêu cầu hay không**.

### 24.4. Ví dụ đầu ra

```java
Map<String, Customer> customers = Map.of(
    "C-1", new Customer("C-1", "Lan")
);

RawCheckout valid = new RawCheckout(
    "C-1", " 700000 ", "2"
);

Optional<CheckoutInput> prepared =
    prepareCheckout(valid, customers);

// Optional[CheckoutInput[customer=Customer[id=C-1, name=Lan],
//                        postalCode=700000, quantity=2]]
```

Khi `quantityText` là `"0"` hoặc `"not-a-number"`, hàm trả empty. Nếu yêu cầu chỉ cần một cờ để bật/tắt nút gửi form, đây có thể là hợp đồng chấp nhận được. Nếu phải hiện **thông báo cho đúng từng trường**, nên dùng kiểu validation với mã lỗi.

## 25. Nếu bước sau phụ thuộc kết quả `CheckoutInput`?

Ví dụ, sau khi chuẩn bị đầu vào ta phải tìm một chính sách giao hàng theo địa chỉ đã chuẩn hóa, rồi tính phí:

```java
record ShippingRate(long feeVnd) {}

static Optional<ShippingRate> findRate(
    CheckoutInput input,
    Map<String, ShippingRate> ratesByPostalCode
) {
    return Optional.ofNullable(
        ratesByPostalCode.get(input.postalCode())
    );
}
```

Bây giờ đây là **quan hệ phụ thuộc**:

```java
Optional<ShippingRate> rate =
    prepareCheckout(valid, customers)
        .flatMap(input ->
            findRate(input, ratesByPostalCode)
        );
```

Không thể tìm phí dựa trên `input.postalCode()` nếu `prepareCheckout` không tạo được `CheckoutInput`. Vì vậy có thể kết hợp hai phong cách trong cùng một workflow:

```text
Các nguồn độc lập
   ├── Customer?
   ├── PostalCode?
   └── Quantity?
         │ map3 (cần tất cả)
         ▼
Optional<CheckoutInput>
         │ flatMap (phụ thuộc đầu ra)
         ▼
Optional<ShippingRate>
```

Đây thường là thiết kế tốt: **kết hợp độc lập ở một ranh giới**, rồi nối các bước phụ thuộc bên ngoài.

## 26. Độc lập về dữ liệu không có nghĩa phải chạy đồng thời

Cả ba phép kiểm tra `lookupCustomer`, `normalizePostalCode` và `parsePositiveInt` là độc lập về logic, nhưng mã `prepareCheckout` gọi chúng **tuần tự**, theo thứ tự các câu lệnh khai báo.

Nếu một phép là truy vấn mạng:

```java
Optional<Customer> customer =
    remoteCustomerLookup(id); // Có thể chặn/I/O.

Optional<String> postal =
    normalizePostalCode(rawPostal);

Optional<Integer> quantity =
    parsePositiveInt(rawQuantity);
```

thì việc khởi tạo cả ba Optionals trước khi ghép có thể làm công việc thừa. Nếu mục tiêu **dừng ngay sau thất bại đầu tiên**, có thể viết bằng các supplier hoặc đặt lời gọi vào callback `flatMap`:

```java
Optional<CheckoutInput> prepared =
    lookupCustomer(raw.customerId(), customers)
        .flatMap(customer ->
            normalizePostalCode(raw.postalCode())
                .flatMap(postal ->
                    parsePositiveInt(raw.quantityText())
                        .map(quantity ->
                            new CheckoutInput(
                                customer,
                                postal,
                                quantity
                            )
                        )
                )
        );
```

Trong ví dụ này ba phép kiểm tra **vẫn độc lập về mặt dữ liệu**, nhưng được **đánh giá có điều kiện** theo thứ tự đã viết. Chọn cách nào tùy yêu cầu:

- Ưu tiên **fail-fast và tránh công việc đắt**: có thể đánh giá lười theo chuỗi.
- Ưu tiên **thu mọi lỗi độc lập**: phải chạy toàn bộ validation, không dừng ở lỗi đầu.
- Ưu tiên **giảm độ trễ I/O độc lập**: có thể chạy bất đồng bộ, điều phối hoàn tất và lỗi riêng.

**Đừng nhầm “Applicative-like combination” với cam kết runtime về parallel hoặc eager/lazy**. Cách dựng và thực thi các Optional mới quyết định công việc đã xảy ra lúc nào.

## 27. `Optional` và lỗi có kiểu: lúc nào phải chuyển sang `Result`?

`Optional.empty()` diễn đạt sự vắng mặt, không có trường `errorCode` hay `fieldName`. Nếu một checkout có ba lỗi độc lập:

- Mã khách hàng không tồn tại.
- Mã bưu chính sai định dạng.
- Số lượng không hợp lệ.

thì `Optional<CheckoutInput>` chỉ nói “không thể tạo checkout”, nhưng người dùng cần biết **lỗi nào phải sửa**.

Một kiểu lỗi có cấu trúc:

```java
record FieldIssue(
    String field,
    String code
) {}

record CheckoutErrorReport(
    List<FieldIssue> issues
) {
    CheckoutErrorReport {
        issues = List.copyOf(issues);

        if (issues.isEmpty()) {
            throw new IllegalArgumentException(
                "report must contain an issue"
            );
        }
    }
}
```

Để thể hiện **thành công hoặc thất bại**, có thể dùng sum type:

```java
sealed interface Validation<T>
    permits Validation.Valid, Validation.Invalid {

    record Valid<T>(T value) implements Validation<T> {}

    record Invalid<T>(CheckoutErrorReport report)
        implements Validation<T> {}
}
```

Khi có lỗi, trả `Validation.Invalid<CheckoutInput>` với các `FieldIssue`. Cách này tránh đánh mất nguyên nhân và giúp biểu đạt chính sách **thu tất cả lỗi**.

### 27.1. Fail-fast và accumulate-all là hai thuật toán khác nhau

- **Fail-fast:** gặp lỗi đầu tiên thì dừng, phù hợp khi bước sau phụ thuộc bước trước hoặc không cần xét hết.
- **Accumulate-all:** đánh giá **mọi kiểm tra độc lập**, nối tất cả lỗi, phù hợp với form và batch validation.

Trong ngôn ngữ FP, việc gộp các kết quả độc lập và tích lũy lỗi thường liên hệ đến **Applicative/Validation**, còn nối các phép tính phụ thuộc với khả năng dừng sớm liên hệ đến **Monad/flatMap**. Đây là hai lựa chọn về **ngữ nghĩa**, không chỉ cách viết cú pháp.

### 27.2. Không thể tích lũy lỗi từ dữ liệu chưa tồn tại

Nếu việc xác định phí giao hàng cần `CheckoutInput` đã hợp lệ, không thể vừa thiếu checkout vừa “thu lỗi chi tiết của việc tính phí theo checkout” mà không có một phương án xác thực thay thế. **Lỗi độc lập** có thể thu cùng lúc; **lỗi phụ thuộc** chỉ xác định được khi có dữ liệu cần thiết.

## 28. `Result<Option<T>,E>`: thiếu dữ liệu khác thất bại truy vấn

Đôi khi có ba trạng thái tách biệt:

1. Truy vấn thành công và tìm thấy khách hàng.
2. Truy vấn thành công nhưng **không** tìm thấy.
3. Truy vấn thất bại do mạng, quyền truy cập hoặc hạ tầng.

Kiểu có thể mô tả:

```text
Result<Option<Customer>, LookupError>
    ├── Ok(Some(customer)) : tìm thấy
    ├── Ok(None)           : không tìm thấy, truy vấn vẫn thành công
    └── Err(error)         : truy vấn thất bại
```

`Optional<Customer>` chỉ mô tả hai trạng thái đầu, nên **không đủ** nếu caller cần biết truy vấn có lỗi hay không.

Java JDK không cung cấp một generic `Result<T,E>` dạng `Ok/Err` chuẩn giống mô hình này; ta có thể tự định nghĩa bằng `record` + `sealed interface`, hoặc dùng một thư viện có hợp đồng rõ. Không nên coi exception I/O là `Optional.empty()` chỉ vì cách đó viết ngắn.

## 29. Nhiều Optional trong tác vụ bất đồng bộ

Khi hai phép lấy dữ liệu thật sự **độc lập nhưng bất đồng bộ**, kiểu mang thêm một lớp ngữ cảnh:

```text
CompletableFuture<Optional<A>>
CompletableFuture<Optional<B>>
```

Nếu cả hai đã hoàn tất bình thường, ta có thể dùng `thenCombine` để kết hợp **hai Optional** theo `map2`.

```java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;

CompletableFuture<Optional<String>> emailFuture =
    CompletableFuture.completedFuture(
        Optional.of("lan@example.test")
    );

CompletableFuture<Optional<String>> phoneFuture =
    CompletableFuture.completedFuture(
        Optional.of("0900000000")
    );

CompletableFuture<Optional<Contact>> contactFuture =
    emailFuture.thenCombine(
        phoneFuture,
        (email, phone) -> map2(email, phone, Contact::new)
    );

Optional<Contact> contact = contactFuture.join();
```

Ở đây:

- `thenCombine` gộp **hai future đã hoàn thành bình thường**, truyền hai giá trị Optional vào hàm kết hợp.
- `map2` chỉ tạo Contact nếu **cả hai Optional có giá trị**.
- Nếu một future hoàn thành **exceptionally**, kết quả không tự biến thành `Optional.empty()`.
- Việc hai future chạy đồng thời hay không phụ thuộc cách chúng được tạo và executor; `thenCombine` **không tự khởi tạo tác vụ mới**.

### 29.1. Tác vụ phụ thuộc: `thenCompose`

Nếu phải nạp khách hàng trước rồi mới nạp địa chỉ theo khách hàng:

```java
CompletableFuture<Optional<Customer>> customerFuture =
    loadCustomerAsync("C-01");

CompletableFuture<Optional<Address>> addressFuture =
    customerFuture.thenCompose(maybeCustomer ->
        maybeCustomer
            .map(customer -> loadAddressAsync(customer))
            .orElseGet(() ->
                CompletableFuture.completedFuture(
                    Optional.empty()
                )
            )
    );
```

Ở ví dụ này, `loadCustomerAsync` và `loadAddressAsync` là **API minh họa** với kiểu trả tương ứng:

```java
// CompletableFuture<Optional<Customer>>
//     loadCustomerAsync(String id);
//
// CompletableFuture<Optional<Address>>
//     loadAddressAsync(Customer customer);
```

`thenCompose` nối một bước cũng trả CompletableFuture để tránh `CompletableFuture<CompletableFuture<...>>`. `Optional.map` chỉ gọi `loadAddressAsync` khi có Customer. `orElseGet` dựng future chứa Optional rỗng khi không có Customer.

**Có hai lớp thiếu/thất bại khác nhau:** Optional thiếu dữ liệu; CompletableFuture có thể hoàn thành exceptionally. Không được quy chụp cả hai là “không tìm thấy”.

### 29.2. Đừng đưa tác dụng phụ vào mapper chỉ vì nó chạy “có điều kiện”

Lambda `flatMap` có thể thực hiện I/O, nhưng làm vậy khiến phần tính toán phụ thuộc trạng thái bên ngoài. Với các workflow bất đồng bộ, hãy giữ các thao tác truy cập mạng ở tầng điều phối, mô hình hóa lỗi/timeout/retry và chỉ dùng pure function để kết hợp **giá trị đã có** khi hợp đồng cho phép.

## 30. Optional và chính sách patch: vắng mặt chưa chắc có một ý nghĩa

Một API cập nhật hồ sơ có thể cần ba trạng thái cho một trường:

1. Trường **không xuất hiện trong request**: giữ giá trị cũ.
2. Trường **xuất hiện với yêu cầu xóa**: xóa giá trị cũ.
3. Trường **xuất hiện với giá trị mới**: thay thế.

`Optional<String>` chỉ có Some/None nên không đủ nếu cả “không gửi trường” và “yêu cầu xóa” đều mang ý nghĩa riêng.

Một mô hình Java 17 rõ hơn:

```java
sealed interface FieldUpdate<T>
    permits FieldUpdate.Unchanged,
            FieldUpdate.Clear,
            FieldUpdate.SetTo {

    record Unchanged<T>() implements FieldUpdate<T> {}

    record Clear<T>() implements FieldUpdate<T> {}

    record SetTo<T>(T value) implements FieldUpdate<T> {
        SetTo {
            java.util.Objects.requireNonNull(value, "value");
        }
    }
}
```

Bây giờ kiểu miền phân biệt rõ:

```java
FieldUpdate<String> a =
    new FieldUpdate.Unchanged<>();

FieldUpdate<String> b =
    new FieldUpdate.Clear<>();

FieldUpdate<String> c =
    new FieldUpdate.SetTo<>("new@example.test");
```

Không cần ép mọi trạng thái vào `Optional<Optional<T>>` chỉ để tránh tạo kiểu có tên. Khi miền nghiệp vụ có ba trạng thái thực, **sum type ba nhánh** thường dễ đọc hơn và ít gây nhầm hơn.

## 31. Kiểu API: khi nào nhận Optional làm tham số?

Một API phổ biến:

```java
Optional<Customer> findCustomer(String id);
```

rất rõ khi kết quả có thể không có. Nhưng phương thức:

```java
void updateCustomer(
    Optional<String> email,
    Optional<String> phone
);
```

có thể khiến caller khó hiểu:

- `Optional.empty()` nghĩa là không cập nhật hay xóa trường?
- Có bắt buộc ít nhất một kênh?
- Truyền `null` cho chính tham số Optional thì sao?
- Nếu có cả hai, chọn kênh ưu tiên nào?

Vì thế cần cân nhắc **record tham số có tên, sum type patch hoặc các overload chuyên biệt** theo yêu cầu. Optional là một công cụ tốt, không phải thiết kế API hoàn chỉnh cho mọi tình huống.

### 31.1. Optional là value-based class

Không nên dựa vào identity của Optional bằng `==`, khóa đồng bộ trên chính Optional hoặc giả định hai `Optional.empty()` là **cùng một instance** theo hợp đồng. So sánh giá trị bằng `equals`, sử dụng `isPresent`/`isEmpty` hoặc các phép toán tổ hợp.

```java
boolean sameValue =
    Optional.of("A").equals(Optional.of("A"));

// true
```

## 32. Quy luật hợp thành và điều kiện áp dụng

`Optional` có các phép `map` và `flatMap` gợi nhắc tới Functor và Monad. Với callback thuần, có kết thúc và **tuân hợp đồng không-null**, một số luật hữu ích:

### 32.1. Functor identity

```text
optional.map(identity) = optional
```

```java
import java.util.function.Function;

Optional<Integer> value = Optional.of(4);

boolean holds = value
    .map(Function.identity())
    .equals(value);

// true
```

### 32.2. Functor composition

```text
optional.map(f).map(g)
    =
optional.map(g ∘ f)
```

```java
Optional<Integer> value = Optional.of(4);

Optional<String> separate =
    value.map(n -> n + 1)
         .map(n -> "v=" + n);

Optional<String> together =
    value.map(n -> "v=" + (n + 1));

// Hai kết quả là Optional["v=5"].
```

Cần lưu ý: `Optional.map` chuyển kết quả mapper null thành empty. Nếu một mapper trả null, biểu thức ghép có thể có hành vi khác khi hàm sau được áp dụng tới null. Các luật nên được dùng trên **miền callback tổng, không-null và thuần** phù hợp.

### 32.3. Monad left/right identity và associativity

Với `f: A → Optional<B>` và `g: B → Optional<C>`:

```text
Optional.of(a).flatMap(f) = f(a)

m.flatMap(Optional::of) = m

m.flatMap(f).flatMap(g)
    =
m.flatMap(a -> f(a).flatMap(g))
```

Hai cách nhóm `flatMap` không làm đảo thứ tự tính toán. Các luật **không cho phép** tráo đổi việc đọc địa chỉ và tính phí nếu bước sau phụ thuộc bước trước, cũng không cho phép tự ý chuyển callback có I/O thành thực thi song song.

### 32.4. “Applicative-like” và điều kiện cùng có

`map2`/`map3` là cách biểu đạt **kết hợp nhiều giá trị trong cùng ngữ cảnh Optional**. Nếu một đầu vào thiếu, không có giá trị kết hợp; callback kết hợp không chạy.

Có thể hiện thực bằng `flatMap` và `map`, nhưng không nên suy vì thế các giá trị trở thành **phụ thuộc về dữ liệu**. Ta phải phân biệt **cấu trúc kiểu** với **đồ thị phụ thuộc nghiệp vụ**.

## 33. Hiệu năng và đánh đổi: không phải lúc nào cũng nên thêm helper tổng quát

Các helper `map2`, `map3`, `sequence` và `traverse` có giá trị khi:

- Dự án có nhiều luồng dùng cùng hợp đồng Optional.
- Kiểu trả rõ, không cần ép kiểu.
- Có test đối với mọi trường hợp thiếu.
- Chúng giảm logic `if (x.isPresent())` lặp lại.
- Chúng không che quyết định nghiệp vụ quan trọng.

Nhưng chúng cũng có chi phí:

- Tạo wrapper và lambda có thể phát sinh đối tượng hoặc overhead tùy JVM/JIT.
- Nhiều tầng generic/callback khó đọc khi có quá nhiều nhánh.
- `Optional.empty()` không mang nguyên nhân, nên helper tổng quát có thể che mất lỗi.
- `List.copyOf` chỉ snapshot cấu trúc, không sao chép sâu.
- `traverse` fail-fast chỉ phù hợp một số chính sách validation.
- Không thể dùng `Optional` để thay thế cơ chế transaction, retry hoặc concurrency control.

Nếu một phép kiểm tra có ba điều kiện nghiệp vụ đơn giản, một hàm trả `boolean` hoặc kiểu Result có tên có thể rõ hơn xây hẳn một framework Applicative. **Tổng quát hóa vừa đủ** là mục tiêu của thiết kế bằng hàm.

## 34. Những lỗi thường gặp và cách tránh

### Lỗi 1 — Dùng `map` khi hàm trả Optional

Kết quả có thể là `Optional<Optional<T>>`. Nếu muốn nối bước có thể thiếu, dùng `flatMap`.

### Lỗi 2 — Dùng `flatMap` cho hai nguồn độc lập rồi suy nguồn sau phụ thuộc nguồn trước

Có thể dùng `flatMap` để cài đặt `map2`, nhưng **độc lập về dữ liệu** vẫn là độc lập; ranh giới đánh giá và chính sách thu lỗi phải được chọn riêng.

### Lỗi 3 — Dùng `or` khi cần tất cả dữ liệu

`or` chỉ chọn một nguồn theo ưu tiên; không tạo bản ghi chứa mọi giá trị.

### Lỗi 4 — Dùng `map2` khi chỉ cần một trong hai

`map2` trả empty nếu bất kỳ nguồn nào thiếu. Nếu từng kênh độc lập được phép thiếu, dùng một kiểu lưu cả hai trạng thái.

### Lỗi 5 — Dùng `flatMap(Optional::stream)` rồi cho rằng tất cả đã hợp lệ

Phép đó **bỏ các giá trị thiếu**. Đối với batch bắt buộc đầy đủ, phải dùng `sequence`/`traverse` hoặc validation tương ứng.

### Lỗi 6 — Trả `Optional.empty()` khi danh sách cần xử lý rỗng

Trong `sequence(List.of())`, mọi phần tử đều hiện diện một cách rỗng, nên kết quả là `Optional.of(List.of())`. Chính sách “phải có ít nhất một” là điều kiện nghiệp vụ bổ sung.

### Lỗi 7 — Dùng `orElse(expensive())` với giả định chỉ tính khi thiếu

Đối số của `orElse` được tính trước khi gọi. Dùng `orElseGet` hoặc `or` với supplier để tránh công việc không cần thiết.

### Lỗi 8 — Dùng `Optional.empty` như mã lỗi chung

Không tìm thấy, nhập sai và lỗi hạ tầng có thể cần xử lý khác nhau. Khi cần nguyên nhân, dùng Result/Validation có lỗi có cấu trúc.

### Lỗi 9 — Đưa I/O vào mapper trong `traverse` rồi nghĩ fail-fast sẽ rollback

`traverse` không quản lý transaction. Nếu mapper đã ghi dữ liệu trước khi gặp empty, các side effect ấy vẫn tồn tại.

### Lỗi 10 — Trả `null` từ callback `flatMap`

Callback phải trả một Optional khác null, nếu không sẽ ném `NullPointerException`. Nếu ý định là thiếu dữ liệu, trả `Optional.empty()`.

### Lỗi 11 — Nghĩ Optional tự deep immutable

Optional giữ tham chiếu T. Nếu T mutable và bị sửa ở nơi khác, dữ liệu quan sát qua Optional có thể thay đổi.

### Lỗi 12 — Gọi `get()` mà không có điều kiện bảo vệ

Optional rỗng sẽ ném exception. Dùng API xử lý nhánh rõ hoặc `orElseThrow` tại ranh giới cần một giá trị bắt buộc.

### Lỗi 13 — Bỏ chỉ số lỗi khi gom danh sách

`flatMap(Optional::stream)` làm mất vị trí thiếu. Với dữ liệu có cột/dòng, lưu index hoặc mã trường trong báo cáo.

### Lỗi 14 — Nhầm dữ liệu độc lập với thực thi song song

Hai Optional có thể độc lập nhưng được tính tuần tự. Muốn chạy I/O song song cần công cụ bất đồng bộ riêng và hợp đồng về lỗi/thời điểm.

### Lỗi 15 — Dùng Optional để diễn đạt PATCH ba trạng thái

`Some/None` chỉ có hai nhánh. “Giữ nguyên / xóa / cập nhật” cần một kiểu có ba trạng thái hoặc cấu trúc khác diễn đạt đủ.

## 35. Kiểm thử: bảng chân trị, thiếu dữ liệu và bất biến

### 35.1. Kiểm thử `map2` trên bốn tổ hợp

```java
Optional<String> someA = Optional.of("A");
Optional<String> noneA = Optional.empty();

Optional<Integer> someB = Optional.of(2);
Optional<Integer> noneB = Optional.empty();

boolean both = map2(
    someA, someB, (a, b) -> a + b
).equals(Optional.of("A2"));

boolean missingFirst = map2(
    noneA, someB, (a, b) -> a + b
).isEmpty();

boolean missingSecond = map2(
    someA, noneB, (a, b) -> a + b
).isEmpty();

boolean missingBoth = map2(
    noneA, noneB, (a, b) -> a + b
).isEmpty();

// Cả bốn giá trị boolean đều true.
```

Không cần đoán số lần callback chạy nếu không ảnh hưởng hợp đồng; test cần xác minh **kết quả và chính sách không trả Some khi thiếu bất kỳ đầu vào**.

### 35.2. Kiểm thử thứ tự ưu tiên của `or`

```java
Optional<String> work = Optional.of("work");
Optional<String> personal = Optional.of("personal");

boolean prefersWork = work
    .or(() -> personal)
    .equals(Optional.of("work"));

boolean usesFallback = Optional.<String>empty()
    .or(() -> personal)
    .equals(Optional.of("personal"));

// true và true.
```

Với supplier tốn chi phí hoặc có hiệu ứng, thêm test rằng **supplier không bị gọi khi Optional đầu đã có giá trị**. Nhưng không nên đưa hiệu ứng nghiệp vụ vào supplier chỉ để tận dụng tính lười.

### 35.3. Kiểm thử `sequence`

```java
boolean allPresent = sequence(List.of(
    Optional.of(1),
    Optional.of(2)
)).equals(Optional.of(List.of(1, 2)));

boolean oneMissing = sequence(List.of(
    Optional.of(1),
    Optional.<Integer>empty()
)).isEmpty();

boolean emptyIsSuccess = sequence(
    List.<Optional<Integer>>of()
).equals(Optional.of(List.of()));

// Cả ba đều true.
```

### 35.4. Kiểm thử `traverse` dừng ở phần tử không hợp lệ

```java
import java.util.ArrayList;
import java.util.List;

List<String> visited = new ArrayList<>();

Optional<List<Integer>> result = traverse(
    List.of("1", "bad", "3"),
    raw -> {
        visited.add(raw); // Chỉ dùng quan sát trong test.
        return parsePositiveInt(raw);
    }
);

// result.isEmpty() == true
// visited.equals(List.of("1", "bad")) == true
```

Test này mô tả **implementation tuần tự** ở phần 20, cho phép khẳng định dừng trước phần tử thứ ba. Nó không có nghĩa mọi triển khai `traverse` trong mọi thư viện, đặc biệt phiên bản song song, phải có cùng số lần gọi callback. Trong functional core, mapper nên thuần; side effect ghi vào `visited` chỉ dành cho test quan sát.

### 35.5. Kiểm thử bảo toàn thứ tự

```java
Optional<List<String>> result = traverse(
    List.of("a", "b", "c"),
    raw -> Optional.of(raw.toUpperCase())
);

// Optional[[A, B, C]]
```

Thứ tự đầu ra phải theo thứ tự danh sách đầu vào, không tự sắp lại. Điều này quan trọng khi các phần tử tương ứng với vị trí cột, dòng hay kết quả phân trang.

### 35.6. Kiểm thử input null theo đúng chính sách

`sequence` và `traverse` ở bài chủ ý **từ chối null container hoặc Optional null** bằng `Objects.requireNonNull`. `parsePositiveInt(null)` lại trả empty vì `null` là đầu vào chưa hợp lệ từ ranh giới.

Hai chính sách có ý nghĩa khác nhau: **null input thô** là dữ liệu cần validation; **null thay cho chính Optional** là lỗi vi phạm hợp đồng API.

## 36. Bài tập thực hành

### Bài 1 — Nhận diện quan hệ

Với các tình huống, hãy quyết định dùng `flatMap`, `map2`, `or`, `sequence` hay `Optional.stream`:

1. Tìm nhân viên rồi tìm phòng ban của chính nhân viên đó.
2. Có số nhà và tên đường độc lập, phải đủ cả hai để tạo địa chỉ.
3. Ưu tiên số điện thoại công việc, sau đó số cá nhân.
4. Parse 50 dòng, chỉ chấp nhận nếu cả 50 đều hợp lệ.
5. Hiển thị mọi số điện thoại hiện có, bỏ các trường không cung cấp.

### Bài 2 — `map` tạo Optional lồng nhau

Cho:

```java
Optional<String> text = Optional.of("12");
```

So sánh:

```java
text.map(value -> parsePositiveInt(value));
text.flatMap(value -> parsePositiveInt(value));
```

Viết kiểu trả chính xác của từng biểu thức và giải thích khi nào hai lớp Optional có thể mang ý nghĩa.

### Bài 3 — Ghép hai trường độc lập

Viết record `LoginData(String username, String otp)`. Dùng `map2` để ghép hai Optional. Kiểm tra cả bốn trường hợp Some/None.

### Bài 4 — Ghép ba trường

Tạo `ShippingInput(String country, String postalCode, int weightGrams)` từ ba Optional. Dùng cả `flatMap` lồng và `map3`; giải thích đánh đổi giữa mã ngắn và mức độ abstraction.

### Bài 5 — Hai trường không bắt buộc

Một người dùng có thể chọn email, phone hoặc cả hai. Viết kiểu lưu được đủ bốn tổ hợp, không làm mất dữ liệu khi chỉ có một kênh. Giải thích vì sao `map2` không phù hợp.

### Bài 6 — Thứ tự nguồn dự phòng

Viết một hàm ưu tiên tìm tên ở profile, sau đó ở account, cuối cùng là một giá trị mặc định. Sử dụng `or` và phân biệt với `orElseGet`.

### Bài 7 — Quan sát tính lười

Viết hai helper in một thông báo khi được gọi. Đặt helper phụ trong supplier của `or` và so sánh với cách tính sẵn trước khi dùng `or`. Dự đoán số lần gọi cho trường hợp nguồn chính có giá trị.

### Bài 8 — Hai hướng xử lý danh sách

Với:

```java
List<Optional<Integer>> values = List.of(
    Optional.of(3),
    Optional.empty(),
    Optional.of(7)
);
```

Tạo:

1. `List<Integer>` chỉ có `[3,7]`.
2. `Optional<List<Integer>>` theo quy tắc cần đủ cả ba.
3. Danh sách chỉ số các ô thiếu.

Giải thích vì sao ba kết quả phục vụ ba hợp đồng khác nhau.

### Bài 9 — Sequence với danh sách rỗng

Vì sao `sequence(List.of())` nên là `Optional.of(List.of())`? Thêm bất biến “phải có ít nhất một phần tử” mà không làm thay đổi định nghĩa tổng quát của sequence.

### Bài 10 — Traverse với fail-fast

Viết `traverse` nhận `List<String>` và `parsePositiveInt`. Dùng dữ liệu `["1","bad","3"]`; giải thích vì sao implementation tuần tự dừng trước dòng thứ ba và vì sao điều đó không phù hợp nếu UI cần thu mọi lỗi.

### Bài 11 — Giữ số dòng lỗi

Một CSV có 10 dòng. Tạo báo cáo chứa các dòng parse thành công kèm số dòng gốc và các lỗi kèm vị trí. Không dùng `Optional.stream` theo cách mất index.

### Bài 12 — Xây checkout

Dùng `RawCheckout`, `Customer`, `CheckoutInput` và `prepareCheckout` trong bài. Kiểm thử input hợp lệ, customer không tồn tại, postal không hợp lệ và quantity bằng 0. Sau đó nối bước tìm phí bằng `flatMap`.

### Bài 13 — Nâng cấp từ Optional sang validation lỗi có cấu trúc

Thay `Optional<CheckoutInput>` bằng một kiểu cho phép thành công hoặc danh sách `FieldIssue`. Nêu những kiểm tra có thể chạy độc lập và lỗi nào chỉ xác định được sau khi có CheckoutInput.

### Bài 14 — Phân biệt CompletableFuture và Optional

Viết hai future độc lập trả `Optional<String>`, ghép với `thenCombine` và `map2`. Sau đó viết một tác vụ phụ thuộc bằng `thenCompose`. Giải thích khác biệt giữa **Optional rỗng** và **future thất bại**.

### Bài 15 — PATCH ba trạng thái

Thiết kế `FieldUpdate<T>` có ba nhánh: giữ nguyên, xóa, đặt giá trị mới. Vì sao `Optional<T>` một lớp không diễn đạt đầy đủ ba trạng thái?

### Bài 16 — Trường hợp callback trả null

Thử `Optional.of("x").map(x -> (String) null)` và `Optional.of("x").flatMap(x -> (Optional<String>) null)`. So sánh kết quả và nêu chính sách nên áp dụng để tránh che bug.

### Bài 17 — Test quy luật hợp thành

Với `f: Integer → Optional<Integer>` chỉ chấp nhận số chẵn và `g: Integer → Optional<String>` tạo chuỗi, kiểm tra Monad left/right identity và associativity bằng `equals`. Nêu những điều kiện về pure function và null policy để suy luận đúng.

### Bài 18 — Đánh giá API

Một API nhận `Optional<String> email` để cập nhật hồ sơ. Phân tích những câu hỏi còn mơ hồ: empty là không cập nhật hay xóa? Có cần hỗ trợ lỗi validation? Thử thay bằng record hoặc sealed interface có tên rõ.

## 37. Câu hỏi tự đánh giá

1. `Optional<T>` mô hình hóa thông tin nào và không mô hình hóa thông tin nào?
2. Phân biệt quan hệ **phụ thuộc dữ liệu** với **độc lập nhưng cùng bắt buộc**.
3. Khi nào dùng `map`, khi nào dùng `flatMap`?
4. Vì sao `Optional<Optional<T>>` có thể xuất hiện?
5. `Optional.flatMap` xử lý callback trả null thế nào?
6. `Optional.map` xử lý kết quả mapper là null ra sao?
7. Vì sao `findCustomer(id).flatMap(findAddress)` phản ánh phụ thuộc?
8. `map2` có sẵn trong JDK không?
9. `map2` trả gì khi chỉ một Optional rỗng?
10. Tại sao `zip` khác `or`?
11. Khi cả email và phone đều được phép thiếu riêng, có nên dùng `map2` không?
12. Điều kiện “ít nhất một” khác “cả hai” như thế nào?
13. `Optional.or` có ưu tiên nguồn đầu và dùng supplier lười không?
14. `orElse` và `orElseGet` khác nhau về việc tính giá trị dự phòng?
15. Vì sao tính sẵn backup khiến `or` không giúp tránh chi phí đã xảy ra?
16. `List<Optional<T>>` khác `Optional<List<T>>` thế nào?
17. `Optional.stream` làm gì với Optional rỗng?
18. Vì sao `flatMap(Optional::stream)` có thể làm mất index?
19. `sequence` trả gì khi có một phần tử thiếu?
20. `sequence` trả gì trên danh sách đầu vào rỗng?
21. `traverse` khác `sequence` ở việc gọi mapper và khả năng dừng sớm ra sao?
22. Vì sao fail-fast không thu được tất cả lỗi?
23. Khi nào cần `Result<Option<T>,E>` thay vì Optional đơn?
24. Vì sao Optional không thay thế transaction?
25. Thực thi độc lập có đồng nghĩa thực thi song song không?
26. `thenCombine` và `thenCompose` khác nhau ở quan hệ dữ liệu?
27. Nếu CompletableFuture thất bại, Optional có tự biến thành empty không?
28. Khi nào cần sum type ba nhánh cho PATCH?
29. Vì sao không nên đồng bộ hóa trên Optional?
30. Optional có tự sao chép sâu object bên trong không?
31. Quy luật Monad cho `flatMap` cần điều kiện nào để áp dụng?
32. Làm sao kiểm thử `map2` đầy đủ bốn trường hợp?
33. Một test `traverse` tuần tự nên kiểm tra điều gì ngoài kết quả rỗng?
34. Khi nào một biểu thức `if` rõ ràng tốt hơn thêm helper generic?
35. Hợp đồng nghiệp vụ nào quyết định nên giữ tất cả, chọn ưu tiên hay bỏ thiếu?

## 38. Kết luận: quan hệ giữa các giá trị quyết định cách hợp thành

Hãy bắt đầu từ câu hỏi: **“Những giá trị tùy chọn này có quan hệ gì?”** Sau đó mới chọn phép toán.

```text
Một giá trị A tạo đầu vào để tìm B?
    → flatMap: Optional<A> → (A → Optional<B>)

Hai giá trị A và B độc lập nhưng đều bắt buộc?
    → map2 / zip: Optional<A> × Optional<B> → Optional<R>

Có nhiều nguồn dự phòng theo thứ tự?
    → or: thử nguồn sau khi nguồn trước thiếu

Danh sách Optional, phải đủ mọi phần tử?
    → sequence: List<Optional<T>> → Optional<List<T>>

Danh sách input cần biến đổi và fail-fast?
    → traverse: List<A> × (A → Optional<B>) → Optional<List<B>>

Chỉ muốn những giá trị hiện diện?
    → flatMap(Optional::stream), chấp nhận mất vị trí thiếu
```

`map` và `flatMap` giúp mô tả phép biến đổi mà không lặp kiểm tra `null`/`isPresent`; `map2` và `sequence` làm rõ điều kiện **tất cả phải có**; `or` diễn đạt thứ tự **phương án thay thế**; `Optional.stream` hỗ trợ **chấp nhận một phần**. Mỗi cách có đúng **một ngữ nghĩa dữ liệu**, nên không được thay thế lẫn nhau chỉ vì cú pháp đều ngắn gọn.

Khi cần lỗi chi tiết, tích lũy lỗi, trạng thái cập nhật ba nhánh hoặc kết quả bất đồng bộ, Optional đơn thuần không còn đủ. Khi đó hãy dùng kiểu dữ liệu miền, Validation/Result, CompletableFuture và ranh giới I/O thích hợp. **Tư duy lập trình hàm quan trọng nhất ở đây là biến quan hệ phụ thuộc, tính bắt buộc và sự vắng mặt thành hợp đồng có kiểu, có thể suy luận và kiểm thử**, chứ không phải sử dụng nhiều combinator nhất có thể.
