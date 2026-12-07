# Mô hình dữ liệu tường minh thay cho null, mã lỗi và giá trị đặc biệt

## 1. Một lỗi thiết kế nhỏ có thể lan ra cả hệ thống

Một API tìm sản phẩm thường được viết rất nhanh:

```java
Product findProduct(String sku) {
    // Không tìm thấy thì trả null.
    return null;
}
```

Trong một service khác, lập trình viên có thể dùng số nguyên:

```java
int lookupPrice(String sku) {
    // -1 nghĩa là không tìm thấy.
    return -1;
}
```

Và một nơi khác lại trả chuỗi:

```java
String getCustomerName(String id) {
    // "" nghĩa là thiếu tên hoặc không có khách hàng?
    return "";
}
```

Ba cách trên đều có một vấn đề chung: **giá trị trả về được dùng để mã hóa một trạng thái khác với chính ý nghĩa của nó**. Để hiểu `null`, `-1` hay chuỗi rỗng, người gọi phải nhớ một quy ước nằm ngoài kiểu. Không phải lúc nào quy ước đó được trình biên dịch kiểm tra.

Khi nghiệp vụ phức tạp hơn, câu hỏi xuất hiện:

- `null` nghĩa là **không tìm thấy**, **chưa tải**, **bị từ chối truy cập** hay **lỗi hệ thống**?
- `-1` có phải giá hợp lệ của một **khoản điều chỉnh/hoàn tiền** hay không?
- Chuỗi rỗng là dữ liệu người dùng thực sự nhập hay sentinel?
- Một giá trị `0` biểu diễn **tồn kho bằng 0**, **không biết tồn kho**, hay **chưa tính**?
- Nếu thao tác thất bại, làm sao caller nhận được **nguyên nhân có kiểu** để xử lý?
- Nếu client quên kiểm sentinel và đem đi nhân, tính tổng hoặc lưu DB, chương trình sai ở đâu?

Bài học này trình bày cách đưa các trường hợp đó vào **mô hình dữ liệu tường minh**: dùng kiểu có ý nghĩa, `Optional` cho trạng thái có/không, `Result`/kiểu tổng cho thành công hoặc lỗi, và những trường hợp chuyên biệt khi có nhiều hơn hai outcome.

Bài thuộc chương **Kiểu và mô hình dữ liệu** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu chung của module là tư duy lập trình hàm qua pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation; suy luận tác dụng phụ, Functor/Monad và đánh đổi khi đưa phong cách hàm vào thiết kế phần mềm.

Tất cả code chính được viết cho **Java 17**, với `record`, `sealed interface`, `Optional`, `Function` và kiểm thử JUnit 5. Java 17 không có `Result<T,E>` tích hợp trong JDK; chúng ta tự định nghĩa một biến thể nhỏ để học về hợp đồng kiểu.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Nhận biết null, sentinel, error code và điều kiện nào biến chúng thành *implicit protocol* nguy hiểm.
2. Phân biệt **vắng mặt bình thường**, **input không hợp lệ**, **lỗi nghiệp vụ**, **lỗi hạ tầng** và **trạng thái chưa được tải**.
3. Chọn đúng giữa `Optional<T>`, `Result<T,E>`, kiểu tổng nhiều nhánh, exception và collection rỗng.
4. Biến những trường hợp không hợp lệ thành **các kiểu hoặc nhánh được đặt tên rõ**.
5. Viết sum type bằng `sealed interface` và `record` mà không cần Java preview feature.
6. Thiết kế factory/constructor bảo toàn invariant dữ liệu.
7. Nối phép biến đổi có thể thất bại bằng `map`/`flatMap` mà không làm mất error code.
8. Hiểu lý do một `Optional.empty()` không phải lúc nào cũng đồng nghĩa lỗi.
9. Phân biệt tình huống **field không được gửi**, **field được gửi null** và **field có giá trị** trong PATCH.
10. Thiết kế migration từ API legacy không làm mất hành vi ngoài ý muốn.
11. Kiểm thử các nhánh thành công, thiếu dữ liệu, lỗi có kiểu, overflow và aliasing.
12. Đánh giá khi nào mô hình tường minh có lợi hơn những quy ước đơn giản trong code cục bộ.

## 2. Hãy phân loại sự thật trước khi chọn kiểu

Một giá trị thiếu không phải lúc nào cũng sai. Một thao tác có lỗi không phải lúc nào cũng có thể xử lý bằng “không có kết quả”.

| Tình huống | Nghĩa nghiệp vụ | Biểu diễn nên cân nhắc |
| --- | --- | --- |
| Người dùng chưa thêm biệt danh | Thiếu thông tin bình thường | `Optional<String>` |
| Tra cứu SKU không có bản ghi | Tìm kiếm không có kết quả | `Optional<Product>` |
| Chuỗi số lượng `"abc"` | Input không hợp lệ | `Result<Quantity,ParseError>` |
| Đơn hàng thiếu tồn kho | Yêu cầu không được chấp nhận | `Result<Quote,StockError>` |
| DB tạm thời không kết nối được | Sự cố hạ tầng | Typed failure / exception theo boundary |
| API chưa từng tải dữ liệu | Trạng thái lifecycle “not loaded” | Kiểu tổng `NotLoaded/Loading/Loaded/Failed` |
| Trường JSON vắng trong PATCH | Người gọi không muốn đổi field | Kiểu `Keep` |
| Trường JSON ghi `null` trong PATCH | Có thể là lệnh xóa field | Kiểu `Clear` |
| Trường JSON có chuỗi | Lệnh đặt giá trị mới | Kiểu `SetValue` |
| Tồn kho thật sự bằng 0 | Giá trị hợp lệ có ý nghĩa | `Quantity(0)` hoặc `int 0` |
| Danh sách tìm kiếm có 0 phần tử | Kết quả rỗng hợp lệ | List rỗng, nếu không có lỗi |

**Nguyên tắc:** chọn kiểu theo **số trường hợp có ý nghĩa** và **những thông tin cần giữ**, không chọn chỉ vì một API ngắn hơn.

### 2.1. Cùng một trạng thái vật lý có thể mang ý nghĩa khác

Một DB query trả 0 dòng có thể là:

- `Optional.empty()` nếu người dùng tra cứu một mặt hàng không tồn tại.
- `Err(NotFound)` nếu đặt hàng buộc phải tham chiếu một mặt hàng tồn tại.
- `List.of()` nếu liệt kê mặt hàng theo bộ lọc nhưng không khớp gì.
- `Err(Forbidden)` nếu chính sách cần che giấu một số tài nguyên, tùy mô hình bảo mật.

Sự khác biệt nằm ở **hợp đồng operation**, không chỉ ở kết quả SQL.

## 3. Vì sao `null` hấp dẫn nhưng khó suy luận?

Java cho phép mọi biến kiểu tham chiếu thông thường chứa `null`:

```java
String name = null;
Product product = null;
Optional<Product> optional = null;
```

Một tham số:

```java
static String normalize(String value) {
    return value.strip();
}
```

được khai báo kiểu `String`, nhưng caller vẫn có thể truyền null. Tại `strip()`, chương trình ném `NullPointerException`.

### 3.1. `null` không nói lý do

```java
Product product = findProduct(sku);
if (product == null) {
    // Không tìm thấy?
    // Không có quyền?
    // Chưa tải?
    // Sự cố hạ tầng?
}
```

Không có thông tin nào trong **giá trị null** giúp phân biệt bốn lý do. Caller phải dựa vào quy ước ngoài hệ thống kiểu.

### 3.2. Null checks dễ lan ra nhiều tầng

```java
if (customer != null) {
    Address address = customer.address();

    if (address != null) {
        String city = address.city();

        if (city != null) {
            // ...
        }
    }
}
```

Chuỗi kiểm tra có thể là dấu hiệu dữ liệu **chưa được chuẩn hóa ở boundary**. Nhưng cũng cần thận trọng: không phải mọi null check đều sai. Ở biên JSON, JDBC hay API legacy, việc **phát hiện null** là cần thiết; mục tiêu là **không để giá trị sentinel tiếp tục lan sâu** mà thiếu ý nghĩa miền.

### 3.3. `null` khác đối tượng rỗng

`List.of()` là một List hợp lệ với 0 phần tử. `Optional.empty()` là một object Optional hợp lệ biểu diễn “vắng”. `null` không phải một instance List hoặc Optional.

Nếu method trả List, API nên xác định: **không tìm thấy kết quả** là List rỗng, hay **chưa thực hiện được việc tìm kiếm** là lỗi? Hai điều đó không nên được mã hóa chung thành null.

## 4. Giá trị đặc biệt (*sentinel*) là một giao thức ngầm

```java
int indexOfCode(String code) {
    // -1 nếu không tồn tại.
    return -1;
}
```

Quy ước `-1` đôi khi hoàn toàn hợp pháp nếu được đặc tả rõ. Bản thân JDK `String.indexOf` cũng dùng `-1` để chỉ không tìm thấy. Vấn đề xuất hiện khi sentinel:

- Là một giá trị có thể được hiểu là dữ liệu hợp lệ.
- Không được ghi trong type signature.
- Lan qua nhiều phép biến đổi mà không được kiểm tra.
- Bị trộn với những mã trạng thái khác.
- Có nghĩa không nhất quán giữa các API.

Ví dụ:

```java
long price = lookupPrice(sku); // -1 nếu lỗi.

long total = price * quantity;

// -1 bị nhân như một khoản tiền thật.
```

### 4.1. Một bảng các sentinel dễ mơ hồ

| Sentinel | Ý nghĩa được gán | Nguy cơ |
| --- | --- | --- |
| `-1` | Không tìm thấy | Có thể là dữ liệu hợp lệ trong miền số có dấu |
| `0` | Chưa biết/không có | 0 có thể là giá trị hợp lệ |
| `""` | Không cung cấp | Rỗng có thể là câu trả lời hợp lệ |
| `null` | Không có/không tải được | Không mang lý do |
| `Integer.MIN_VALUE` | Lỗi | Dễ lọt vào phép tính/so sánh |
| `Double.NaN` | Không có số | NaN còn có nghĩa số học IEEE 754 khác |
| `"UNKNOWN"` | Không biết | Có thể xung đột với input thật |
| `false` | Thất bại | Không phân biệt lỗi, từ chối, bỏ qua |

Không phải mọi sentinel đều sai: với một API rất hẹp, địa chỉ vị trí `-1` có thể là convention lâu đời, rõ ràng và dễ dùng. Tuy nhiên, khi lỗi có nhiều nhánh hoặc kết quả đi qua nhiều tầng, **mô hình tường minh thường an toàn hơn**.

### 4.2. `NaN` có thể là dữ liệu số học, không luôn là lỗi

Trong số học dấu phẩy động, `Double.NaN` xuất hiện từ những phép toán như `0.0 / 0.0`. Dùng nó để thay “không có kết quả” khiến caller khó phân biệt **dữ liệu bị thiếu** và **kết quả toán học không xác định**. Ngoài ra, NaN có quy tắc so sánh khác số thường.

Nếu miền cần biểu diễn thiếu số đo, cân nhắc `OptionalDouble` hoặc một kiểu tổng tách `Measured`, `NotMeasured`, `Failed`; giữ NaN cho ý nghĩa số học nếu nó thật sự thuộc miền.

## 5. Mã lỗi trả về là một dữ liệu có nghĩa khác giá trị nghiệp vụ

Một API C-style có thể có chữ ký:

```java
int readConfig(String key) {
    // 0: OK; 1: missing; 2: forbidden; 3: network
    return 0;
}
```

Nếu giá trị thực cũng là int, người dùng cần **một out-parameter khác** hoặc state global để nhận dữ liệu.

```text
int code = readConfig(key)
int value = getLastValue()
```

Hai lời gọi này có thể mất đồng bộ trong concurrency; dù implement có thread-local, coupling vẫn phức tạp.

### 5.1. Mã lỗi có kiểu là một bước tiến

```java
enum ReadStatus {
    OK, NOT_FOUND, FORBIDDEN, UNAVAILABLE
}
```

Enum ngăn nhầm mã 1 với 2 theo kiểu int trần, nhưng nếu method chỉ trả `ReadStatus`, ta vẫn cần trả payload ở một chỗ khác.

### 5.2. Kết quả tổng hợp status và payload

```text
ReadResult<T> =
    Success(T)
  | NotFound
  | Forbidden
  | Unavailable
```

Một object kết quả duy nhất giữ cả trạng thái và payload. Từng case có thể mang dữ liệu cần thiết, không cần out-parameter hoặc sentinel.

**Đây là chuyển đổi từ giao thức ngầm sang hợp đồng dữ liệu tường minh.**

## 6. Tư duy đại số: khi dữ liệu có nhiều trạng thái, dùng kiểu tổng

Một giá trị có thể tồn tại hoặc vắng mặt:

```text
Maybe<A> = None | Some(A)
```

Một phép tính có thể thành công hoặc lỗi:

```text
Result<A,E> = Ok(A) | Err(E)
```

Một phép tải dữ liệu UI có thể ở bốn pha:

```text
RemoteData<A,E> =
    NotAsked
  | Loading
  | Loaded(A)
  | Failed(E)
```

Chữ **“hoặc”** cho thấy đây là các **kiểu tổng (sum types)**. Trong Java 17, ta có thể biểu diễn bằng `sealed interface` với từng case là một `record`.

### 6.1. Cardinality giúp thấy trạng thái dư thừa

Một model:

```java
record ApiReply(
    boolean success,
    String value,
    String error
) {}
```

cho phép các tổ hợp vô nghĩa:

- success=true và error vẫn có giá trị.
- success=false nhưng value vẫn có giá trị.
- success=true nhưng value=null.
- success=false và error=null.

`Result<Value,Error>` giảm những tổ hợp sai bằng cách chỉ cho **một trong hai nhánh có payload tương ứng**.

### 6.2. Tại sao `record` đơn lẻ chưa đủ?

`record ApiReply(boolean success, String value, String error)` là **product type**: có cả ba component. Nếu nghiệp vụ yêu cầu chỉ một trong hai trạng thái, dùng product type với hai field nullable thường là biểu diễn kém chính xác. Sum type và constructor checks giúp ngăn biểu diễn sai ngay từ đầu.

## 7. Phân biệt bốn ý nghĩa của “không có kết quả”

Một phép tra cứu có thể không mang một giá trị vì nhiều lý do:

- **Absence bình thường:** kết quả được phép không có, ví dụ người dùng chưa đặt biệt danh.

- **Invalid input:** không thể xử lý vì đầu vào sai, ví dụ SKU chứa ký tự không được phép.

- **Business rejection:** đầu vào có thể hợp lệ nhưng chính sách từ chối, ví dụ tồn kho không đủ.

- **Operational failure:** phụ thuộc ngoài thất bại, ví dụ kết nối DB timeout.

Gộp cả bốn vào `Optional.empty()` làm mất thông tin: caller không biết nên mời người dùng nhập lại, hiển thị “không tìm thấy”, thông báo thiếu tồn kho hay thử lại sau.

### 7.1. Cách đặt câu hỏi đúng

Hãy hỏi: **“Caller cần hành động khác nhau giữa những trường hợp này không?”**

Nếu có, đưa khác biệt vào kiểu. Nếu không và hợp đồng thật sự chỉ cần “có hoặc không”, Optional có thể đủ.

### 7.2. Lỗi hệ thống có nhất thiết phải trở thành Result không?

Không. Một service I/O có thể ném checked exception, trả `CompletableFuture` thất bại hoặc dùng typed result. Việc lựa chọn phụ thuộc vào API boundary, framework, retry/transaction và quy ước dự án. Tuy nhiên, **không được biến lỗi mất kết nối thành `Optional.empty()`** rồi khiến caller tưởng “không có dữ liệu”.

## 8. `Optional<T>`: biểu diễn “có hoặc không” trong Java 17

```java
import java.util.Optional;

static Optional<String> nicknameOf(String userId) {
    if ("u-1".equals(userId)) {
        return Optional.of("Lan");
    }

    return Optional.empty();
}
```

Caller:

```java
Optional<String> nickname =
    nicknameOf("u-2");

String text = nickname.orElse("(chưa có)");
```

`Optional.empty()` là một nhánh **vắng mặt có chủ đích**, khác với việc phương thức trả `null`.

### 8.1. Ba cách xây Optional

```java
Optional<String> present =
    Optional.of("A");

Optional<String> absent =
    Optional.empty();

Optional<String> nullable =
    Optional.ofNullable(externalValue);
```

`Optional.of(null)` ném `NullPointerException`. `Optional.ofNullable(null)` trả empty.

### 8.2. Không trả `null` thay cho `Optional.empty()`

```java
static Optional<String> bad() {
    return null; // Biên dịch được, phá contract.
}
```

Java 17 không có kiểu reference non-null cưỡng chế toàn cục. Vì vậy, ngay cả kiểu `Optional<T>` cũng cần kỷ luật API: **method trả Optional phải trả một instance Optional không null**.

### 8.3. `Optional` không mang mã nguyên nhân

`Optional.empty()` không phân biệt “người dùng chưa có nickname” với “DB timeout”. Nếu cần phân biệt, dùng một kiểu nhiều nhánh hoặc `Result` bao bên ngoài Optional.

## 9. `Optional.map` và `flatMap`: giữ ý nghĩa vắng mặt

Cho:

```java
Optional<String> maybeName =
    Optional.of(" Lan ");

Optional<Integer> length =
    maybeName.map(String::strip)
        .map(String::length);
```

Nếu đầu vào empty, mapper không được gọi. Nếu có giá trị, mapper biến đổi giá trị bên trong Optional.

### 9.1. `map` khi mapper trả null

`Optional.map` dùng ngữ nghĩa chuyển nullable result thành Optional, nên nếu mapper trả `null`, kết quả `map` là empty, không phải `Optional.of(null)`.

```java
Optional<String> result =
    Optional.of("A").map(x -> null);

assert result.isEmpty();
```

Điều này có thể tiện khi null được đặc tả là “không có”, nhưng cũng có thể **che lỗi lập trình** nếu mapper đáng lẽ không bao giờ trả null.

### 9.2. `flatMap` khi callback đã trả Optional

```java
static Optional<String> managerOf(String employee) {
    return "Lan".equals(employee)
        ? Optional.of("Minh")
        : Optional.empty();
}

Optional<String> manager =
    maybeName
        .map(String::strip)
        .flatMap(name -> managerOf(name));
```

Đoạn này giả định `managerOf` được khai báo trong cùng lớp chứa code. `flatMap` tránh tạo `Optional<Optional<String>>`.

### 9.3. `flatMap` yêu cầu mapper trả Optional không null

Khác `map`, một mapper của `Optional.flatMap` phải trả một Optional hợp lệ; nếu trả `null`, `flatMap` ném `NullPointerException`. Điều này giúp phát hiện một số vi phạm hợp đồng của callback.

## 10. `orElse` và `orElseGet` không giống nhau về thời điểm đánh giá

```java
String display = maybe.orElse(
    expensiveFallback()
);
```

Đối số của `orElse` được tính **trước khi gọi method**, kể cả khi `maybe` chứa giá trị. Nếu fallback đọc DB, làm I/O hoặc rất tốn kém, có thể có effect không mong muốn.

```java
String display = maybe.orElseGet(
    () -> expensiveFallback()
);
```

`orElseGet` gọi Supplier **chỉ khi Optional empty**.

### 10.1. Khi nào dùng `orElseThrow`?

Nếu thiếu giá trị là **vi phạm tiền điều kiện** ở tầng hiện tại:

```java
Product product = maybeProduct.orElseThrow(
    () -> new IllegalStateException(
        "product is required"
    )
);
```

Nhưng nếu thiếu là outcome bình thường có thể báo cho người dùng, hãy cân nhắc chuyển Optional thành một `Result.Err` với lỗi có nghĩa thay vì ném unchecked exception để điều khiển luồng thường xuyên.

### 10.2. Fallback phải là chính sách thật

```java
int discount = maybeDiscount.orElse(0);
```

0 chỉ đúng nếu nghiệp vụ nói **không có cấu hình chiết khấu → 0%**. Nếu thiếu cấu hình có nghĩa không thể tính giá, dùng `0` sẽ **che lỗi cấu hình**.

## 11. Có thể trả collection rỗng thay cho null không?

Với API tìm **nhiều sản phẩm**:

```java
static List<Product> searchProducts(String keyword) {
    return List.of();
}
```

Kết quả rỗng diễn đạt **đã tìm kiếm thành công, không có sản phẩm nào khớp**.

Không nên:

```java
// Mơ hồ: null là "không khớp"
// hay "không thể tìm kiếm"?
return null;
```

### 11.1. Một collection rỗng có thể là kết quả có ý nghĩa

`List.of()` khác với “chưa tìm kiếm” hay “lỗi lấy dữ liệu”. Nếu cần cả ba:

```text
SearchState =
    NotStarted
  | Succeeded(List<Product>)
  | Failed(SearchError)
```

Khi `Succeeded(List.of())`, truy vấn **đã hoàn thành** nhưng có 0 kết quả.

### 11.2. Không bọc `Optional<List<T>>` vô điều kiện

`Optional<List<Product>>` có thể biểu diễn:

- Empty: **không có danh sách**.
- Present List rỗng: **có danh sách nhưng không có phần tử**.

Nếu hai trạng thái không khác ý nghĩa, chỉ cần trả `List<Product>`. Nếu khác thật, hãy mô tả rõ hợp đồng và kiểm thử. Không thêm một tầng Optional chỉ để “phòng null”.

## 12. `OptionalInt`, `OptionalLong` và `OptionalDouble`

JDK có các biến thể cho primitive:

```java
OptionalInt position =
    OptionalInt.of(5);

OptionalInt absent =
    OptionalInt.empty();
```

Chúng tránh bọc `Integer`/`Long`/`Double` vào đối tượng trong những API đơn giản.

### 12.1. `OptionalInt.empty()` khác `OptionalInt.of(0)`

```java
OptionalInt zero = OptionalInt.of(0);
OptionalInt none = OptionalInt.empty();

assert zero.isPresent();
assert none.isEmpty();
```

Đây là chính xác vấn đề mà sentinel `0` không giải quyết được khi zero là dữ liệu hợp lệ.

### 12.2. Không phải mọi phép map có cùng API

`OptionalInt` không cung cấp toàn bộ API generic giống `Optional<T>` trong Java 17. Nếu cần các phép biến đổi trả kiểu phức tạp, có thể chuyển bằng accessor có kiểm hoặc thiết kế helper. Đừng giả định các method generic của Optional đều có phiên bản nguyên xi trên `OptionalInt`.

### 12.3. Có chi phí và lợi ích riêng

Primitive Optional giúp tránh một số boxing nhưng vẫn là một kiểu wrapper. Chỉ dùng khi semantics **vắng mặt** phù hợp; không dùng empty để giấu nhiều error code cần phân biệt.

## 13. Null Object pattern: khi nào hữu ích và khi nào che lỗi?

Một thiết kế OOP đôi khi dùng **Null Object**: một implementation không thực hiện hành động thay vì trả null.

```java
interface AuditSink {
    void record(String event);
}

final class NoOpAuditSink implements AuditSink {
    @Override
    public void record(String event) {
        // Có chủ đích: không ghi gì.
    }
}
```

Nếu ứng dụng có tùy chọn “không bật audit”, `NoOpAuditSink` có thể là một **implementation hợp lệ**. Caller không cần check null:

```java
sink.record("order-created");
```

### 13.1. Không dùng No-Op nếu bỏ qua là vi phạm

Nếu audit là yêu cầu bắt buộc cho giao dịch tài chính, trả `NoOpAuditSink` khi hệ thống log hỏng là **che lỗi nghiêm trọng**. Không phải chỗ nào “không làm gì” cũng là identity hợp lệ theo hợp đồng effect.

### 13.2. Null Object khác Optional

- `Optional<AuditSink>`: có hoặc không có dependency.
- `NoOpAuditSink`: có một implementation, với hành vi không ghi theo chính sách.
- `Result<AuditSink,ConfigError>`: việc cấu hình dependency có thể thất bại và cần lý do.

Chúng là ba mô hình khác nhau, không phải các cách viết thay thế nhau trong mọi bài toán.

## 14. Khi nào cần `Result<T,E>` thay vì `Optional<T>`?

Chữ ký:

```text
parseQuantity : String → Optional<Quantity>
```

chỉ trả lời:

```text
Có Quantity?
Không có Quantity?
```

Nếu caller cần biết nguyên nhân:

```text
parseQuantity :
    String → Result<Quantity, QuantityError>
```

giúp phân biệt:

```text
Ok(Quantity)
Err(Missing)
Err(InvalidFormat)
Err(OutOfRange)
```

### 14.1. Ba câu hỏi chọn kiểu

1. **Thiếu giá trị có bình thường không?** Nếu có, Optional có thể phù hợp.
2. **Caller có cần lý do thất bại không?** Nếu có, Result hoặc kiểu tổng nhiều nhánh.
3. **Lỗi có phải trường hợp hiếm, bất thường hoặc vi phạm lập trình không?** Nếu có, exception có thể phù hợp hơn kết quả nghiệp vụ.

### 14.2. `Result` không phải chuẩn JDK 17

Java 17 có `Optional` nhưng không có `java.util.Result<T,E>`. Có thể tự định nghĩa bằng `sealed interface` và records, hoặc chọn thư viện theo quy ước dự án. Ví dụ bài này dùng một implementation nhỏ để hiểu nguyên lý; các hệ thống lớn cần cân nhắc API ổn định, serialization, stack trace, interoperability và standard của tổ chức.

## 15. Kiểu tổng với `sealed interface` và `record` trong Java 17

Bắt đầu bằng một kết quả tối giản:

```java
sealed interface Result<T, E>
    permits Ok, Err {
}

record Ok<T, E>(T value)
    implements Result<T, E> {}

record Err<T, E>(E error)
    implements Result<T, E> {}
```

Ta vừa định nghĩa:

```text
Result<T,E> = Ok(T) | Err(E)
```

Một instance Result thuộc nhánh thành công **hoặc** nhánh lỗi, thay vì một record chứa `success`, `value` và `error` có thể mâu thuẫn.

### 15.1. Kiểm null ở constructor

```java
record Ok<T, E>(T value)
    implements Result<T, E> {

    Ok {
        Objects.requireNonNull(value, "value");
    }
}

record Err<T, E>(E error)
    implements Result<T, E> {

    Err {
        Objects.requireNonNull(error, "error");
    }
}
```

Ở đây hai nhánh yêu cầu payload non-null. Nếu domain cho phép một **thành công không có payload**, dùng một giá trị Unit/Done rõ, không dùng `Ok(null)`.

### 15.2. Vì sao sealed quan trọng?

`sealed` giới hạn những implementation trực tiếp của `Result` theo khai báo, giúp người thiết kế biết bộ nhánh đã công bố. Record là `final` nên không bị phân nhánh tiếp thông thường.

**Giới hạn:** Java 17 không có pattern-switch trên sealed type ở chế độ ổn định mặc định; khi cần xử lý đủ nhánh không bật preview features, dùng method `fold`/visitor hoặc `instanceof` với kiểm tra rõ.

## 16. Mô hình lỗi bằng enum hay bằng kiểu có payload?

Một kiểu lỗi nhỏ:

```java
enum ParseError {
    MISSING,
    INVALID_FORMAT,
    OUT_OF_RANGE
}
```

Ưu điểm: gọn, dễ so sánh, dễ chuyển thành mã UI, không cần nhiều class.

Nếu lỗi cần dữ liệu:

```java
sealed interface ParseIssue
    permits Missing, InvalidFormat, OutOfRange {
}

record Missing()
    implements ParseIssue {}

record InvalidFormat(String expectedSyntax)
    implements ParseIssue {}

record OutOfRange(int minimum, int maximum)
    implements ParseIssue {}
```

Ưu điểm: mỗi case có payload đúng với ý nghĩa. Ví dụ `OutOfRange(1,1000)` ghi được khoảng hợp lệ, không cần một thông điệp tự do được parse lại ở client.

### 16.1. Không dùng exception message làm error code

Thông điệp exception phục vụ chẩn đoán, có thể thay đổi hoặc được bản địa hóa. Một client máy không nên phân nhánh bằng:

```java
if (ex.getMessage().contains("not found")) ...
```

Hãy dùng **mã lỗi ổn định**, enum hoặc kiểu lỗi. Thông điệp hướng người dùng có thể được tạo từ mã lỗi ở UI.

### 16.2. Không đưa dữ liệu nhạy cảm vào lỗi

Khi mô hình lỗi `InvalidToken(String token)`, việc giữ token thô và đưa Result vào log có thể làm lộ thông tin. Lỗi có kiểu cần phân biệt nguyên nhân, **không nhất thiết giữ mọi input gốc**.

## 17. Xử lý Result bằng `fold`: caller phải nói rõ cả hai nhánh

Một helper tưởng tượng:

```java
<R> R fold(
    Function<E, R> onError,
    Function<T, R> onSuccess
);
```

Sử dụng:

```java
String message = result.fold(
    error -> "ERR:" + error.code(),
    value -> "OK:" + value
);
```

`fold` cho phép caller **biến một kiểu tổng thành một giá trị R** bằng cách xử lý đầy đủ các nhánh.

### 17.1. `fold` không phải ngoại lệ được giấu

Không có `throw` bắt buộc trong `fold`. Nếu error được xử lý thành thông báo, đó là một outcome bình thường. Nếu một caller muốn chuyển Err thành exception ở boundary, nó có thể làm vậy có chủ đích.

### 17.2. Đừng khuyến khích `get` ném lỗi chung ở mọi nơi

Nếu kiểu Result có `getOrThrow`, caller có thể liên tục biến lỗi có kiểu thành exception mơ hồ và làm mất lợi ích của model. Nên dùng `fold`, `map`, `flatMap` hoặc pattern handling được thiết kế nhất quán; chỉ chuyển sang exception ở nơi contract thật sự đòi.

## 18. `map` trên Result: biến đổi thành công mà giữ nguyên lỗi

Với:

```text
Result<A,E>
f : A → B
```

ta muốn:

```text
map(f) : Result<A,E> → Result<B,E>
```

Quy tắc:

```text
Ok(a).map(f)  = Ok(f(a))
Err(e).map(f) = Err(e)
```

Ví dụ:

```java
Result<Quantity, ParseError> parsed = ...;

Result<Integer, ParseError> doubled =
    parsed.map(quantity ->
        quantity.value() * 2
    );
```

Nếu `parsed` là Err, mapper không được gọi. Điều này tạo ra chuỗi biến đổi dữ liệu mà **không phải lặp lại cùng một if-error branch** ở từng bước.

### 18.1. Không xem Result là phép bắt mọi lỗi

Nếu `f(a)` ném unchecked exception hoặc trả null trong một implementation cấm null, `map` không tự “hấp thụ” exception đó thành Err trừ khi API chủ động định nghĩa vậy. Kết quả lỗi có kiểu nên thể hiện **những lỗi dự kiến được công bố**, không phải hứa bắt mọi sự cố JVM.

### 18.2. Luật Functor cần điều kiện

Với các mapper thuần, không trả null và hợp miền:

```text
result.map(identity) = result

result.map(f).map(g)
    = result.map(f.andThen(g))
```

Đây là một cách kiểm chứng implementation `map`, không thay cho kiểm tra **chính sách lỗi** của domain.

## 19. `flatMap`: nối các bước có thể thất bại mà không lồng Result

Cho:

```text
parseQuantity:
    String → Result<Quantity, ParseError>

validateStock:
    Quantity → Result<ReservedQuantity, ParseError>
```

Nếu dùng `map`:

```text
parseQuantity(raw)
    .map(validateStock)
```

ta có dạng lồng nhau:

```text
Result<Result<ReservedQuantity,ParseError>,ParseError>
```

Nếu dùng `flatMap`, ta nhận:

```text
Result<ReservedQuantity,ParseError>
```

Quy tắc:

```text
Ok(a).flatMap(f)  = f(a)
Err(e).flatMap(f) = Err(e)
```

### 19.1. Lỗi nên được truyền tiếp như dữ liệu

```java
Result<Quantity, Error> parsed =
    parseQuantity(raw);

Result<Quote, Error> quote =
    parsed.flatMap(quantity ->
        calculateQuote(quantity)
    );
```

Nếu parse lỗi, `calculateQuote` không chạy. Điều này đặc biệt hữu ích để tách **xác thực dữ liệu thô** khỏi **phép tính thuần dựa vào dữ liệu đã kiểm chứng**.

### 19.2. Nếu các bước có loại lỗi khác nhau?

Có thể:

- Chuyển chúng về một **sum type lỗi chung** có ý nghĩa.
- Map lỗi từng bước sang lỗi của workflow.
- Thiết kế một abstraction nâng cao hỗ trợ nhiều nhánh lỗi.

Không dùng unchecked cast giữa `ErrorA` và `ErrorB` để chiều kiểu và đánh mất thông tin.

## 20. Fail-fast và tích lũy lỗi là hai hợp đồng khác nhau

`flatMap` thông thường **fail-fast**: sau Err đầu tiên, bước sau không chạy. Phù hợp khi bước sau phụ thuộc giá trị thành công của bước trước.

Ví dụ:

```text
parse quantity
     │ Ok(quantity)
     ▼
check inventory
     │ Ok(reserved)
     ▼
calculate total
```

Nếu bước parse sai, bước check inventory không có Quantity hợp lệ để làm việc.

Nhưng một form có email, tên và mật khẩu là ba field **có thể kiểm độc lập**. Caller có thể cần tất cả lỗi cùng lúc:

```text
Validation<Signup, List<FieldError>>
```

Một kiểu `Validation` theo phong cách Applicative có thể **tích lũy lỗi** theo một phép gộp (thường nối danh sách), thay vì dừng ở lỗi đầu tiên.

### 20.1. Không cố dùng Optional để giấu nhiều lỗi

`Optional.empty()` không có chỗ chứa danh sách lỗi. Nếu bài toán thực sự cần báo tất cả trường bị sai, dùng một kiểu kết quả phù hợp ngay từ thiết kế.

### 20.2. Một lỗi có thể vừa là code vừa là dữ liệu

`FieldError("email",INVALID_FORMAT)` giữ **field** và **lý do**; giá trị này có thể được tổng hợp, nhóm, hiển thị và kiểm thử như dữ liệu bất biến.

## 21. Lỗi dự kiến khác exception lập trình

Một phép parse input người dùng:

```text
parseSku("???") → Err(InvalidSku)
```

đây là lỗi **dự kiến**, thường không cần exception cho flow bình thường.

Nhưng:

```java
Objects.requireNonNull(
    internalConfig, "internalConfig"
);
```

có thể dùng `NullPointerException` để báo caller nội bộ vi phạm hợp đồng. Với những invariant không bao giờ được phép sai ở code đã được xác thực, exception đôi khi rõ hơn Result liên tục.

### 21.1. Khi nào ném exception?

Cân nhắc exception nếu:

- Đây là lỗi lập trình/vi phạm bất biến nội bộ.
- API/JDK/framework dùng exception như hợp đồng chuẩn.
- Caller không có một nhánh phục hồi nghiệp vụ bình thường.
- Sự cố hạ tầng cần đi qua tầng xử lý lỗi chung.

Cân nhắc typed Result nếu:

- Lỗi là nhánh nghiệp vụ bình thường.
- Caller cần mã nguyên nhân/payload.
- Các phép tính được hợp thành và xử lý thuần.
- Hệ thống cần unit test từng trạng thái thất bại.

Không có một quy tắc “tất cả exception đều xấu”. Mục tiêu là **không đánh tráo lỗi bình thường thành giá trị sentinel mơ hồ**.

## 22. Vì sao `Boolean` cũng có thể là một sentinel ẩn?

```java
boolean submit(Order order) {
    // true: thành công
    // false: ???
}
```

`false` có thể là:

- Đơn hàng không hợp lệ.
- Không đủ tồn kho.
- Người dùng chưa xác thực.
- Đã được gửi trước đó (idempotency).
- Lỗi DB tạm thời.

Nếu caller cần biết hành động tiếp theo, Boolean không đủ thông tin.

### 22.1. Một kiểu có chủ đích

```text
SubmissionResult =
    Accepted(SubmissionId)
  | Rejected(Reason)
  | AlreadySubmitted(SubmissionId)
```

Điều này giúp phân biệt **thành công mới**, **lệnh lặp được nhận diện** và **từ chối** mà không đẩy caller vào việc suy đoán từ true/false.

### 22.2. Khi Boolean là lựa chọn đúng

Một predicate như `isAdult(Person)` hoặc `containsSku(Sku)`, nếu có kết quả Boolean thật sự và không cần lý do, hoàn toàn nên trả `boolean`. Đừng bọc mọi phép so sánh thành `Result<Boolean,Error>` vô điều kiện.

## 23. Phân biệt “không tìm thấy” với “không được phép xem”

Một API có:

```text
loadDocument(id, user)
```

có thể cần các case:

```text
Found(Document)
NotFound
Forbidden
Unavailable
```

Nhưng với một số hệ thống, trả khác biệt `Forbidden` và `NotFound` có thể làm lộ sự tồn tại tài nguyên. Chính sách bảo mật có thể **cố ý gộp hai lỗi khi trả HTTP cho caller bên ngoài**, trong khi log nội bộ có phân biệt theo quyền.

**Mô hình lỗi tường minh không đồng nghĩa phơi bày mọi nguyên nhân cho mọi người dùng.**

### 23.1. Các tầng có thể có error model khác nhau

```text
Internal:
    DocumentError.NotFound
    DocumentError.Forbidden
    DocumentError.BackendTimeout

External HTTP:
    404 (theo chính sách)
    503
```

Ánh xạ từ kiểu lỗi nội bộ ra response công khai phải tôn trọng authorization, privacy và yêu cầu API stability.

## 24. Trạng thái chưa tải và trạng thái tải lỗi không phải Optional empty

Một ứng dụng UI có:

```java
Optional<List<Product>> products;
```

Nhưng UI cần biết:

- Chưa yêu cầu tải.
- Đang tải.
- Tải xong (có thể danh sách rỗng).
- Tải thất bại.

Dùng kiểu tổng:

```java
sealed interface LoadState<T>
    permits NotRequested, Loading,
            Loaded, LoadFailed {
}

record NotRequested<T>()
    implements LoadState<T> {}

record Loading<T>()
    implements LoadState<T> {}

record Loaded<T>(T value)
    implements LoadState<T> {}

record LoadFailed<T>(String reason)
    implements LoadState<T> {}
```

Với constructor checks, mỗi nhánh biểu diễn đúng một trạng thái.

### 24.1. Một List rỗng là thành công hợp lệ

`Loaded<>(List.of())` có nghĩa “đã tải, không có phần tử”. Nó khác `NotRequested`, `Loading` và `LoadFailed`.

### 24.2. Lỗi có code thay vì thông báo tự do

Trong production, `LoadFailed(String reason)` có thể được thay bằng `LoadFailed(LoadError error)` với các mã `TIMEOUT`, `FORBIDDEN`, `NETWORK`. Dùng message cho hiển thị, không nên parse nó để quyết định điều khiển chương trình.

## 25. Trạng thái API PATCH: thiếu field và field null không giống nhau

Giả sử một request cập nhật nickname. Ba ý nghĩa:

1. **Không gửi field:** giữ nickname cũ.
2. **Gửi `"nickname": null`:** xóa nickname.
3. **Gửi `"nickname": "Lan"`:** đặt nickname mới.

`Optional<String>` chỉ có hai trạng thái present/empty, nên **không đủ để giữ nguyên cả ba ý nghĩa** nếu phép deserialize đã làm mất thông tin có/không có field.

### 25.1. Một kiểu tổng có ba nhánh

```java
sealed interface NicknamePatch
    permits KeepNickname, ClearNickname,
            SetNickname {
}

record KeepNickname()
    implements NicknamePatch {}

record ClearNickname()
    implements NicknamePatch {}

record SetNickname(String value)
    implements NicknamePatch {

    SetNickname {
        Objects.requireNonNull(value, "nickname");

        if (value.isBlank()) {
            throw new IllegalArgumentException(
                "nickname is blank"
            );
        }
    }
}
```

Hàm áp dụng:

```java
record Profile(
    String id,
    Optional<String> nickname
) {
    Profile {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(
            nickname, "nickname"
        );
    }
}

static Profile applyNickname(
    Profile original,
    NicknamePatch patch
) {
    Objects.requireNonNull(original, "original");
    Objects.requireNonNull(patch, "patch");

    if (patch instanceof KeepNickname) {
        return original;
    }

    if (patch instanceof ClearNickname) {
        return new Profile(
            original.id(), Optional.empty()
        );
    }

    if (patch instanceof SetNickname set) {
        return new Profile(
            original.id(),
            Optional.of(set.value())
        );
    }

    throw new IllegalStateException(
        "unhandled patch"
    );
}
```

Ở đây `Profile` là một snapshot bất biến. Việc đặt nickname trả **Profile mới** thay vì sửa object cũ.

### 25.2. Đọc đúng luật của protocol

Ví dụ chỉ áp dụng nếu API contract xác định null là **lệnh xóa**. Một giao thức khác có thể quy định JSON null là input không hợp lệ. Phải xem schema/protocol thực tế trước khi áp dụng tri-state.

### 25.3. Tầng parse phải giữ thông tin “field hiện diện hay không”

Nếu deserializer gộp missing và explicit null thành cùng một Java null, phía domain **không thể khôi phục phân biệt đã mất**. Vì vậy việc mô hình hóa tri-state phải bắt đầu từ HTTP/JSON adapter, không chỉ thay kiểu ở service.

## 26. Đặt tên kiểu phản ánh ý nghĩa miền, không chỉ kỹ thuật

So:

```java
Result<Long, String> result;
```

với:

```java
Result<Quote, QuoteIssue> result;
```

Bản thứ hai truyền đạt:

- Giá trị thành công là một báo giá, không phải số long bất kỳ.
- Lỗi thuộc tập trạng thái nghiệp vụ `QuoteIssue`.
- Các nhánh có thể mang thông tin cần phục hồi/hiển thị.
- Caller không cần đoán đơn vị của tiền, ngữ nghĩa dấu âm hay format lỗi.

### 26.1. Kiểu mạnh cho đơn vị đo

```java
record PriceCents(long value) {
    PriceCents {
        if (value < 0) {
            throw new IllegalArgumentException(
                "negative price"
            );
        }
    }
}
```

Không dùng `-1` làm “price not found”, vì `PriceCents` chỉ đại diện giá hợp lệ. **Không tìm thấy giá** được biểu diễn bên ngoài bằng Optional hoặc Result.

### 26.2. Không tạo kiểu vô nghĩa cho mọi biến

Một phép so sánh đơn giản trả `boolean` không cần một Result mới. Một phép cộng cục bộ của hai `int` trong thuật toán đã kiểm miền không phải lúc nào cũng cần wrapper. Dùng kiểu miền khi nó loại trạng thái sai hoặc làm rõ một hợp đồng có thật.

## 27. Mô hình đầu vào trước khi biến đổi: raw value khác domain value

Một chuỗi nhận từ HTTP:

```java
String rawSku = request.queryParam("sku");
```

không nên bị xem ngay là `Sku` hợp lệ. Nó có thể là null, blank, sai alphabet hoặc quá dài.

Hợp đồng:

```text
parseSku :
    String? → Result<Sku, InputIssue>
```

Dấu `?` ở đây là ký hiệu minh họa cho tham số Java có thể nhận null; Java 17 không có cú pháp non-null/nullable type chuẩn như một số ngôn ngữ khác.

### 27.1. Constructor làm “cửa vào” hợp lệ

```java
record Sku(String value) {
    Sku {
        Objects.requireNonNull(value, "sku");

        if (!value.matches("[A-Z0-9-]{1,20}")) {
            throw new IllegalArgumentException(
                "bad normalized sku"
            );
        }
    }
}
```

Sau khi có `Sku` hợp lệ, hàm tìm kiếm không cần kiểm lại String trống hay ký tự đặc biệt mỗi lần.

### 27.2. Parse có thể làm sạch nhưng không được đánh tráo nghĩa

```java
String normalized =
    raw.strip().toUpperCase(Locale.ROOT);
```

Có thể hợp lý nếu SKU được đặc tả **không phân biệt chữ hoa/thường**. Nếu SKU thực tế phân biệt case hoặc khoảng trắng, việc normalize sẽ làm mất dữ liệu hợp lệ. Đặc tả miền quyết định phép chuyển đổi.

## 28. Ngăn sentinel đi sâu bằng một boundary tường minh

Một kiến trúc thực dụng:

```text
Legacy / JSON / SQL / External API
              │
              ▼
        Raw representation
  null, "-1", error code, "NA"
              │
              ▼
    Parse & normalize & validate
              │
       ┌──────┴──────┐
       ▼             ▼
   Domain Value   Typed Error
       │             │
       ▼             ▼
   Pure core      Error policy
       │             │
       └──────┬──────┘
              ▼
       Application shell
       UI / HTTP / DB / event
```

Chìa khóa là **dịch một lần ở biên**:

- Ở adapter legacy, chấp nhận những biểu diễn cũ vì tương thích.
- Ngay sau adapter, chuyển thành `Optional`, `Result` hoặc kiểu miền.
- Không để `-1` hoặc `null` tiếp tục làm “tín hiệu” giữa các hàm core.
- Khi xuất trả API cũ, nếu cần giữ contract, chuyển ngược tại **adapter đầu ra**, không làm bẩn toàn bộ mô hình miền.

### 28.1. Chuyển đổi không phải lúc nào cũng bảo toàn đủ thông tin

Nếu hệ thống cũ dùng `-1` cho cả “not found” và “permission denied”, adapter **không thể khôi phục nguyên nhân thật** khi chỉ có một con số. Phải tìm nguồn thông tin bổ sung, hoặc biểu diễn lỗi chung một cách trung thực và đặt kế hoạch nâng cấp protocol.

### 28.2. Thiết kế lỗi cần phiên bản

Khi thay response từ `null` sang `Result`/HTTP error mới, client cũ có thể hỏng. Cần lộ trình migration, tài liệu error codes, test contract và versioning phù hợp.

## 29. Những câu hỏi cần hỏi trước khi chọn sentinel/Optional/Result

| Câu hỏi | Ảnh hưởng lên kiểu |
| --- | --- |
| Một giá trị vắng có được xem là thành công? | `Optional<T>` / empty collection |
| Có nhiều nguyên nhân thất bại cần phân biệt? | `Result<T,E>` |
| Thành công có nhiều dạng? | Sum type nhiều nhánh |
| Trường có missing/null/value? | Tri-state patch |
| Kết quả có đơn vị đo/range? | Domain wrapper |
| Lỗi có payload? | Sealed error cases hoặc record lỗi |
| Caller cần phục hồi/retry? | Error code ổn định, phân biệt lỗi tạm thời |
| Có side effects không? | Boundary xử lý effect |
| Có cần giữ API cũ? | Adapter, contract tests |
| Có nhiều field validation độc lập? | Validation tích lũy lỗi |
| Có dữ liệu nhạy cảm? | Tránh nhúng vào error payload/log |
| Dữ liệu bị đọc đồng thời? | Immutability và ownership |

## 30. Case study: tra cứu sản phẩm, báo giá và ba tầng kết quả

Hãy thiết kế một API báo giá sản phẩm. Đầu vào:

- `rawSku`: chuỗi do HTTP/CLI cung cấp, có thể null hoặc sai cú pháp.
- `quantity`: số lượng được yêu cầu.
- `Catalog`: một snapshot danh sách sản phẩm bất biến.

Những outcome cần phân biệt:

1. SKU không được cung cấp.
2. SKU có ký tự không hợp lệ.
3. SKU hợp lệ nhưng **không có sản phẩm** trong catalog.
4. Số lượng không hợp lệ.
5. Số lượng vượt tồn kho.
6. Phép nhân tiền bị overflow.
7. Báo giá hợp lệ.

Không thể mã hóa đủ bằng `long` và giá `-1`. Không nên biến mọi thất bại thành `Optional.empty()`, vì các nhánh khác nhau đòi hành động khác nhau.

### 30.1. Hai hợp đồng có ý nghĩa riêng

Tra cứu trên **SKU đã hợp lệ**:

```text
find:
    Sku → Optional<Product>
```

Vắng mặt là một kết quả bình thường của tìm kiếm: catalog không có sản phẩm đó.

Báo giá cho yêu cầu của khách:

```text
quote:
    RawSku × RequestedQuantity
        → Result<Quote, QuoteIssue>
```

Khi khách yêu cầu mua SKU không tồn tại, đây là **lỗi thực hiện yêu cầu**: `ProductNotFound`. Khi khách nhập số lượng quá lớn, đây là `InsufficientStock`. Hai nhánh không thể bị gộp thành null một cách an toàn.

### 30.2. Sơ đồ luồng dữ liệu

```text
rawSku, quantity
        │
        ├── quantity <= 0 ──> Err(InvalidQuantity)
        │
        ▼
      parseSku
        │
        ├── null/blank ────> Err(MissingSku)
        ├── bad format ────> Err(InvalidSku)
        │
        ▼
      Ok(Sku)
        │
        ▼
    Catalog.find
        │
        ├── Optional.empty ──> Err(ProductNotFound)
        │
        ▼
      Product
        │
        ├── stock too low ──> Err(InsufficientStock)
        │
        ▼
   multiplyExact
        │
        ├── overflow ──────> Err(AmountOverflow)
        │
        ▼
       Ok(Quote)
```

Quan trọng: **cùng một trạng thái “không có sản phẩm”** được mô hình bằng Optional ở cấp tra cứu, nhưng thành typed error ở cấp operation báo giá. Đây là chuyển nghĩa đúng theo hợp đồng, không phải sự thiếu nhất quán.

## 31. Chọn những value object cần thiết trước khi viết thuật toán

### 31.1. `Sku`: chuỗi được chuẩn hóa và kiểm cú pháp

```java
record Sku(String value) {
    Sku {
        Objects.requireNonNull(value, "sku");

        if (!value.matches("[A-Z0-9-]{1,20}")) {
            throw new IllegalArgumentException(
                "invalid normalized sku"
            );
        }
    }
}
```

Invariant:

- Không null.
- Tối đa 20 ký tự.
- Chỉ gồm A–Z, 0–9 và dấu gạch nối.
- Đã ở dạng chữ hoa theo quy ước hệ thống mẫu.

`Sku` không chứa trạng thái “không tìm thấy”. Nó chỉ đại diện một **mã đã hợp lệ**.

### 31.2. `Product`: giá và tồn kho có ý nghĩa riêng

```java
record Product(
    Sku sku,
    long unitPriceCents,
    int available
) {
    Product {
        Objects.requireNonNull(sku, "sku");

        if (unitPriceCents < 0L) {
            throw new IllegalArgumentException(
                "negative unit price"
            );
        }

        if (available < 0) {
            throw new IllegalArgumentException(
                "negative stock"
            );
        }
    }
}
```

`available == 0` **là dữ liệu tồn kho hợp lệ**, không phải sentinel “không biết tồn kho”. Nếu cần “chưa đồng bộ tồn kho”, model một trạng thái khác thay vì dùng `-1` mà không có type contract.

### 31.3. `Quote`: kết quả đã tính

```java
record Quote(
    Sku sku,
    int quantity,
    long totalCents
) {
    Quote {
        Objects.requireNonNull(sku, "sku");

        if (quantity <= 0 || totalCents < 0L) {
            throw new IllegalArgumentException(
                "invalid quote"
            );
        }
    }
}
```

Code mẫu dùng long cents, không tính tax/discount/currency. Hệ thống thật có thể cần `Money(currency, amount)` hoặc `BigDecimal` theo hợp đồng làm tròn. Tránh coi chương trình minh họa là bộ tính tiền sản xuất hoàn chỉnh.

## 32. Modeling lỗi: case nào cần payload?

Một thiết kế tường minh:

```text
QuoteIssue =
    MissingSku
  | InvalidSku
  | InvalidQuantity(requested)
  | ProductNotFound(sku)
  | InsufficientStock(available)
  | AmountOverflow
```

Các nhánh mang dữ liệu khác nhau:

- `InvalidQuantity(requested)` giúp UI giải thích lượng đã yêu cầu.
- `ProductNotFound(sku)` có thể gợi ý SKU được normalize để hỗ trợ người dùng.
- `InsufficientStock(available)` giúp UI hỏi khách giảm số lượng.
- `AmountOverflow` không cần nhúng một giá trị bị wraparound vào lỗi.

### 32.1. Không chứa dữ liệu nhạy cảm vô cớ

Ví dụ với SKU không phải bí mật. Nếu code lỗi liên quan token, mật khẩu, thông tin thanh toán, không nên giữ raw input trong `toString()` của record vì nó có thể đi vào log.

### 32.2. Mã ổn định dành cho client

Có thể cung cấp:

```java
interface ErrorWithCode {
    String code();
}
```

Mỗi case lỗi trả một chuỗi mã cố định. UI có thể chuyển mã thành thông báo; chương trình máy không cần parse một câu văn được bản địa hóa.

## 33. Chương trình Java 17 hoàn chỉnh — dữ liệu và lỗi là các giá trị

Lưu toàn bộ code dưới đây thành `ExplicitDataModelDemo.java` trong **dự án thực hành riêng** nếu muốn biên dịch/chạy. Đây là ví dụ **tự chứa** chỉ dùng Java 17 tiêu chuẩn, không cần preview features.

```java
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Function;

public final class ExplicitDataModelDemo {
    private ExplicitDataModelDemo() {}

    // Một SKU đã chuẩn hóa và hợp lệ.
    public record Sku(String value) {
        public Sku {
            Objects.requireNonNull(value, "sku");

            if (!value.matches("[A-Z0-9-]{1,20}")) {
                throw new IllegalArgumentException(
                    "invalid normalized SKU"
                );
            }
        }
    }

    // Giá và tồn kho là dữ liệu thực, không dùng -1.
    public record Product(
        Sku sku,
        long unitPriceCents,
        int available
    ) {
        public Product {
            Objects.requireNonNull(sku, "sku");

            if (unitPriceCents < 0L || available < 0) {
                throw new IllegalArgumentException(
                    "negative price or stock"
                );
            }
        }
    }

    public record Quote(
        Sku sku,
        int quantity,
        long totalCents
    ) {
        public Quote {
            Objects.requireNonNull(sku, "sku");

            if (quantity <= 0 || totalCents < 0L) {
                throw new IllegalArgumentException(
                    "invalid quote"
                );
            }
        }
    }

    // Các lỗi nghiệp vụ là một kiểu tổng.
    public sealed interface QuoteIssue
        permits MissingSku, InvalidSku,
                InvalidQuantity, ProductNotFound,
                InsufficientStock, AmountOverflow {

        String code();
    }

    public record MissingSku()
        implements QuoteIssue {

        @Override
        public String code() {
            return "MISSING_SKU";
        }
    }

    public record InvalidSku()
        implements QuoteIssue {

        @Override
        public String code() {
            return "INVALID_SKU";
        }
    }

    public record InvalidQuantity(int requested)
        implements QuoteIssue {

        @Override
        public String code() {
            return "INVALID_QUANTITY";
        }
    }

    public record ProductNotFound(Sku requested)
        implements QuoteIssue {

        public ProductNotFound {
            Objects.requireNonNull(
                requested, "requested"
            );
        }

        @Override
        public String code() {
            return "PRODUCT_NOT_FOUND";
        }
    }

    public record InsufficientStock(int available)
        implements QuoteIssue {

        public InsufficientStock {
            if (available < 0) {
                throw new IllegalArgumentException(
                    "negative stock"
                );
            }
        }

        @Override
        public String code() {
            return "INSUFFICIENT_STOCK";
        }
    }

    public record AmountOverflow()
        implements QuoteIssue {

        @Override
        public String code() {
            return "AMOUNT_OVERFLOW";
        }
    }

    // Result<T,E> = Ok(T) | Err(E).
    public sealed interface Result<T, E>
        permits Ok, Err {

        <R> R fold(
            Function<? super E, ? extends R> onError,
            Function<? super T, ? extends R> onSuccess
        );

        default <U> Result<U, E> map(
            Function<? super T, ? extends U> mapper
        ) {
            Objects.requireNonNull(
                mapper, "mapper"
            );

            return this.<Result<U, E>>fold(
                error -> new Err<U, E>(error),
                value -> new Ok<U, E>(
                    Objects.requireNonNull(
                        mapper.apply(value),
                        "mapped value"
                    )
                )
            );
        }

        default <U> Result<U, E> flatMap(
            Function<? super T,
                     ? extends Result<U, E>> next
        ) {
            Objects.requireNonNull(next, "next");

            return this.<Result<U, E>>fold(
                error -> new Err<U, E>(error),
                value -> Objects.requireNonNull(
                    next.apply(value),
                    "flatMap result"
                )
            );
        }
    }

    public record Ok<T, E>(T value)
        implements Result<T, E> {

        public Ok {
            Objects.requireNonNull(
                value, "ok value"
            );
        }

        @Override
        public <R> R fold(
            Function<? super E, ? extends R> onError,
            Function<? super T, ? extends R> onSuccess
        ) {
            Objects.requireNonNull(
                onError, "onError"
            );
            Objects.requireNonNull(
                onSuccess, "onSuccess"
            );

            return onSuccess.apply(value);
        }
    }

    public record Err<T, E>(E error)
        implements Result<T, E> {

        public Err {
            Objects.requireNonNull(
                error, "error"
            );
        }

        @Override
        public <R> R fold(
            Function<? super E, ? extends R> onError,
            Function<? super T, ? extends R> onSuccess
        ) {
            Objects.requireNonNull(
                onError, "onError"
            );
            Objects.requireNonNull(
                onSuccess, "onSuccess"
            );

            return onError.apply(error);
        }
    }

    // Dữ liệu thô có thể thiếu hoặc sai format.
    public static Result<Sku, QuoteIssue>
    parseSku(String raw) {
        if (raw == null || raw.isBlank()) {
            return new Err<>(new MissingSku());
        }

        String normalized =
            raw.strip().toUpperCase(Locale.ROOT);

        if (!normalized.matches("[A-Z0-9-]{1,20}")) {
            return new Err<>(new InvalidSku());
        }

        return new Ok<>(
            new Sku(normalized)
        );
    }

    // Snapshot Catalog: List và Product đều bất biến
    // theo những component được định nghĩa ở đây.
    public record Catalog(List<Product> products) {

        public Catalog {
            products = List.copyOf(products);

            long uniqueSkuCount =
                products.stream()
                    .map(Product::sku)
                    .distinct()
                    .count();

            if (uniqueSkuCount != products.size()) {
                throw new IllegalArgumentException(
                    "duplicate SKU"
                );
            }
        }

        // Không tìm thấy là outcome bình thường của lookup.
        public Optional<Product> find(Sku sku) {
            Objects.requireNonNull(sku, "sku");

            return products.stream()
                .filter(product ->
                    product.sku().equals(sku)
                )
                .findFirst();
        }

        // Báo giá biến absence thành lỗi của yêu cầu mua.
        public Result<Quote, QuoteIssue> quote(
            String rawSku,
            int quantity
        ) {
            // Quy tắc ưu tiên lỗi: kiểm quantity trước.
            if (quantity <= 0) {
                return new Err<>(
                    new InvalidQuantity(quantity)
                );
            }

            return parseSku(rawSku).flatMap(sku -> {
                Optional<Product> found = find(sku);

                if (found.isEmpty()) {
                    return new Err<Quote, QuoteIssue>(
                        new ProductNotFound(sku)
                    );
                }

                Product product = found.orElseThrow();

                if (quantity > product.available()) {
                    return new Err<Quote, QuoteIssue>(
                        new InsufficientStock(
                            product.available()
                        )
                    );
                }

                try {
                    long totalCents =
                        Math.multiplyExact(
                            product.unitPriceCents(),
                            (long) quantity
                        );

                    return new Ok<Quote, QuoteIssue>(
                        new Quote(
                            product.sku(),
                            quantity,
                            totalCents
                        )
                    );
                } catch (ArithmeticException ex) {
                    return new Err<Quote, QuoteIssue>(
                        new AmountOverflow()
                    );
                }
            });
        }
    }

    public static String render(
        Result<Quote, QuoteIssue> result
    ) {
        Objects.requireNonNull(
            result, "result"
        );

        return result.fold(
            issue -> "ERR:" + issue.code(),
            quote -> "OK:"
                + quote.sku().value()
                + ":" + quote.totalCents()
        );
    }

    public static void main(String[] args) {
        Catalog catalog = new Catalog(
            List.of(
                new Product(
                    new Sku("A-1"), 2_500L, 5
                ),
                new Product(
                    new Sku("BIG"),
                    Long.MAX_VALUE, 3
                )
            )
        );

        String success = render(
            catalog.quote(" a-1 ", 3)
        );

        String missing = render(
            catalog.quote(null, 1)
        );

        String unavailable = render(
            catalog.quote("UNKNOWN", 1)
        );

        String stock = render(
            catalog.quote("A-1", 6)
        );

        String overflow = render(
            catalog.quote("BIG", 2)
        );

        if (!success.equals("OK:A-1:7500")
            || !missing.equals("ERR:MISSING_SKU")
            || !unavailable.equals(
                "ERR:PRODUCT_NOT_FOUND"
            )
            || !stock.equals(
                "ERR:INSUFFICIENT_STOCK"
            )
            || !overflow.equals(
                "ERR:AMOUNT_OVERFLOW"
            )) {
            throw new AssertionError(
                "unexpected outcome"
            );
        }

        System.out.println(success);
        System.out.println(missing);
        System.out.println(unavailable);
        System.out.println(stock);
        System.out.println(overflow);
    }
}
```

Kết quả mong đợi:

```text
OK:A-1:7500
ERR:MISSING_SKU
ERR:PRODUCT_NOT_FOUND
ERR:INSUFFICIENT_STOCK
ERR:AMOUNT_OVERFLOW
```

### 33.1. Vì sao trong một chương trình có cả Optional và Result?

`Catalog.find(Sku)` dùng `Optional<Product>` vì **tra cứu không tìm thấy là outcome bình thường**.

`Catalog.quote(String,int)` dùng `Result<Quote,QuoteIssue>` vì yêu cầu báo giá phải trả **một báo giá hợp lệ hoặc nguyên nhân từ chối có kiểu**.

Không cần biến mọi lookup thành Err, cũng không được biến mọi nghiệp vụ thất bại thành empty.

### 33.2. Vì sao không có `null` trong Result?

Constructor `Ok` và `Err` đều dùng `Objects.requireNonNull`. Điều này có nghĩa `new Ok<>(null)` là vi phạm hợp đồng. Muốn mô hình một giá trị optional bên trong Success, dùng `Ok(Optional.empty())` nếu nghiệp vụ thật sự yêu cầu.

### 33.3. Vì sao lỗi không giữ mọi dữ liệu đầu vào?

`InvalidSku` là nhánh lỗi không chứa raw SKU. Điều này giúp giảm nguy cơ vô tình ghi dữ liệu từ input vào log. Nếu UI cần hiện cú pháp mong đợi, nó có thể dựa vào mã lỗi, schema và chính sách validation, không nhất thiết trả lại toàn bộ raw text trong lỗi.

### 33.4. Vì sao `Catalog` dùng `List.copyOf`?

- Chặn caller sửa cấu trúc danh sách catalog sau constructor.
- Không làm `Product` bên trong thành immutable tự động.
- Nhưng `Product` trong demo chỉ chứa `Sku`, `long` và `int`; `Sku` cũng là immutable value object theo component.
- Kiểm tra SKU trùng để `find` có kết quả duy nhất theo chính sách catalog.

### 33.5. Tính thuần có điều kiện miền

Các phép `parseSku`, `find`, `quote` trong demo không gọi DB, clock hoặc random, và chỉ xử lý snapshot bất biến. Chúng phù hợp với functional core theo phạm vi bài. Tuy nhiên `parseSku` vẫn dùng regex, Unicode/Locale policy cụ thể và thao tác có thể gặp sự cố runtime ngoài dự kiến. “Pure” không phải lời hứa hệ thống sẽ không thể gặp bất kỳ lỗi JVM nào.

## 34. Đọc kết quả bằng tay trước khi chạy code

Catalog:

```text
A-1:
  price = 2.500 cents
  stock = 5

BIG:
  price = Long.MAX_VALUE cents
  stock = 3
```

Với `quote(" a-1 ",3)`:

1. Quantity 3 hợp lệ.
2. SKU được chuẩn hóa thành `"A-1"`.
3. Catalog tìm thấy Product A-1.
4. 3 không vượt tồn kho 5.
5. Giá: `2_500 × 3 = 7_500` cents.
6. Trả `Ok(Quote(Sku("A-1"),3,7500))`.

Với `quote("A-1",6)`:

1. Quantity 6 là số dương.
2. Sản phẩm có stock 5.
3. Trả `Err(InsufficientStock(5))`.
4. **Không tính thành tiền**.

Với `quote("BIG",2)`:

1. Giá là `Long.MAX_VALUE` và stock đủ.
2. `Math.multiplyExact(Long.MAX_VALUE,2L)` ném `ArithmeticException`.
3. Chỉ phép tính tiền này được bắt và chuyển thành `Err(AmountOverflow)`.
4. Không có giá trị tiền âm bị wraparound.

### 34.1. Thứ tự ưu tiên lỗi là một phần hợp đồng

Nếu cả SKU sai và số lượng âm, chương trình kiểm quantity trước, trả `InvalidQuantity`. Một hệ thống khác có thể chọn validate SKU trước hoặc tích lũy cả hai lỗi. **Không có thứ tự “đúng tuyệt đối”** nếu chưa có đặc tả; điều quan trọng là ghi rõ và kiểm thử.

## 35. Khi kết quả có nhiều dạng thành công

Không phải mọi operation đều là `Ok` hoặc `Err` đơn giản. Ví dụ submit một đơn hàng có ba outcome hợp lệ:

```text
SubmissionOutcome =
    Created(SubmissionId)
  | AlreadyExists(SubmissionId)
  | Rejected(RejectReason)
```

`AlreadyExists` có thể là **idempotent success** khi client gửi lại request cùng khóa. Nếu gộp `AlreadyExists` thành Error mà caller luôn retry, ta có thể tạo vòng lặp không cần thiết.

### 35.1. Kiểu tường minh giúp caller ra quyết định

```java
sealed interface SubmissionOutcome
    permits Created, AlreadyExists, Rejected {
}

record Created(String id)
    implements SubmissionOutcome {}

record AlreadyExists(String id)
    implements SubmissionOutcome {}

record Rejected(String reasonCode)
    implements SubmissionOutcome {}
```

Caller có thể chọn hiển thị thông báo, trả HTTP status hoặc quyết định retry riêng từng case.

### 35.2. Không phơi bày mọi internal case lên public API

Có thể map `Created` và `AlreadyExists` thành cùng một HTTP response nếu client chỉ cần ID; song domain vẫn phân biệt để làm metrics đúng. Mô hình bên trong và response bên ngoài có thể khác nhau vì **hợp đồng của mỗi boundary khác nhau**.

## 36. Một mô hình lifecycle cho việc tải dữ liệu

Giả sử service UI:

```text
LoadState<Product> =
    NotRequested
  | Loading
  | Loaded(Product)
  | Failed(LoadError)
```

Nếu dùng hai biến:

```java
boolean loading;
Product product;
```

ta có những tổ hợp vô nghĩa: loading=true nhưng product đã khác null, hoặc loading=false và product=null nhưng không rõ đã lỗi hay chưa bắt đầu.

Một kiểu tổng giúp UI xét đúng nhánh:

```java
sealed interface ProductLoad
    permits NotRequested, Loading,
            Loaded, Failed {
}

record NotRequested()
    implements ProductLoad {}

record Loading()
    implements ProductLoad {}

record Loaded(Product product)
    implements ProductLoad {
    Loaded {
        Objects.requireNonNull(product);
    }
}

record Failed(String code)
    implements ProductLoad {
    Failed {
        Objects.requireNonNull(code);
    }
}
```

### 36.1. Kiểu không tự đảm bảo transition hợp lệ

`NotRequested → Loaded` có thể hợp lệ nếu dữ liệu nằm trong cache. `Failed → Loading` có thể là retry. Nếu một số chuyển đổi bị cấm, cần **hàm transition có kiểu và Result lỗi** chứ không chỉ sealed hierarchy.

## 37. Tách lỗi bên ngoài với lỗi nội bộ

Một database gateway có thể ném `SQLException`. Domain không nhất thiết muốn mang SQL exception đi khắp hệ thống:

```text
SQLException(SQLState, vendorCode)
    │
    ▼
InfrastructureError(temporary / permanent)
    │
    ▼
ApplicationError(UNAVAILABLE)
    │
    ▼
HTTP 503 / retry policy
```

Không phải mọi thông tin đều được đẩy ra client:

- Internal: có thể cần mã SQL, correlation ID, retry hint.
- Domain: cần biết dữ liệu chưa xác nhận được.
- Public API: cần status/mã lỗi đã ổn định và không rò rỉ chi tiết hạ tầng.

### 37.1. Không bỏ stack trace khi cần chẩn đoán

Một Result chỉ có `Err("DB_FAILED")` đôi khi làm mất nguyên nhân gốc. Imperative shell có thể lưu cause trong log/trace nội bộ và chỉ truyền một lỗi có kiểu đã được sanitization vào domain/public response.

### 37.2. Phải phân biệt lỗi có thể retry

`MISSING_SKU` và `INVALID_QUANTITY` không nên tự retry cùng input. `SERVICE_UNAVAILABLE` có thể retry theo backoff, nhưng chỉ khi operation an toàn/idempotent và có giới hạn. Error model rõ cho phép **quy tắc retry theo từng lớp lỗi**.

## 38. Migrating từ API legacy trả `null`

Giả sử code cũ:

```java
Product oldFind(String sku) {
    // Trả null khi không có sản phẩm.
}
```

Một adapter tạm thời:

```java
Optional<Product> find(String sku) {
    return Optional.ofNullable(
        oldFind(sku)
    );
}
```

Chỉ đúng **nếu hợp đồng cũ xác nhận null luôn nghĩa là “không tìm thấy”**.

Nếu null đôi khi nghĩa là “lỗi truy vấn” hoặc “không có quyền”, `Optional.ofNullable` làm mất thông tin. Đừng dùng nó như một công cụ thần kỳ “sửa mọi null”.

### 38.1. Adapter phải mô tả nghĩa thật của dữ liệu cũ

```text
Legacy output:
  null

Known meaning:
  not found → Optional.empty

Unknown/overloaded meaning:
  cannot safely refine without more evidence
```

Nếu không biết nguyên nhân, hãy ghi nhận **lỗ hổng thông tin** và nâng cấp API/telemetry; không tự bịa lỗi `NotFound` rồi cho rằng đó là dữ liệu chắc chắn.

### 38.2. Migration tăng dần

1. Ghi rõ hợp đồng cũ và các sentinel hiện có.
2. Viết characterization tests trước khi đổi implementation.
3. Thêm adapter có kiểu ở boundary.
4. Thay call sites bên trong từng phần.
5. Chặn sentinel mới đi sâu vào core.
6. Cập nhật public contract và client theo versioning nếu cần.
7. Chỉ xóa API cũ khi các phụ thuộc đã chuyển xong.

Không sửa một public method từ `Product` nullable sang `Optional<Product>` mà không đánh giá **source/binary/API compatibility**.

## 39. Migrating từ error code số nguyên

Một API cũ:

```java
int requestStatus() {
    // 0=success, 1=bad input,
    // 2=not found, 3=unavailable
    return 2;
}
```

Chuyển status thành enum:

```java
enum LegacyCode {
    OK,
    BAD_INPUT,
    NOT_FOUND,
    UNAVAILABLE
}
```

Adapter:

```java
static LegacyCode decodeStatus(int code) {
    return switch (code) {
        case 0 -> LegacyCode.OK;
        case 1 -> LegacyCode.BAD_INPUT;
        case 2 -> LegacyCode.NOT_FOUND;
        case 3 -> LegacyCode.UNAVAILABLE;
        default -> throw new IllegalArgumentException(
            "unknown status code"
        );
    };
}
```

### 39.1. Unknown code là một lựa chọn cần thiết kế

Nếu bên ngoài có thể gửi một mã mới chưa biết, `throw` có thể làm hỏng backward compatibility. Một lựa chọn khác:

```text
DecodeResult =
    KnownStatus(LegacyCode)
  | UnknownStatus(int)
```

Cách đó giữ được mã nguyên bản để log/telemetry, đồng thời không giả mạo nó thành `OK` hay `NOT_FOUND`.

### 39.2. Không suy rằng mã 0 luôn là thành công

Chỉ áp dụng những mapping đã được **protocol định nghĩa**. Trong một hệ khác, `0` có thể là giá trị dữ liệu bình thường, lỗi hoặc trạng thái chờ.

## 40. Numeric sentinel và phép tính: phản ví dụ overflow/mất nghĩa

Một hệ thống đơn giá dùng `-1` là không tìm thấy:

```java
long cents = legacyPrice(sku);
long subtotal = cents * quantity;
```

Nếu quên check:

```text
cents=-1, quantity=3

subtotal=-3
```

Con số `-3` có thể bị đưa vào kế toán như một khoản điều chỉnh sai.

Đổi hợp đồng:

```text
findPrice : Sku → Optional<PriceCents>
```

và:

```text
calculate : PriceCents × Quantity
    → Result<TotalCents,Overflow>
```

### 40.1. Dùng `Math.multiplyExact` chưa đủ một mình

`Math.multiplyExact` phát hiện overflow nhưng **không kiểm số âm có hợp lệ hay không**. Phải kiểm range ở constructor của `PriceCents` và `Quantity`. Mỗi tầng có một trách nhiệm.

### 40.2. Giới hạn của long cents

Một số hệ thống cần số thập phân và currency/rounding policy. Không thay `long` bằng `double` rồi giả định đã giải quyết vấn đề. Chọn kiểu số theo hợp đồng tài chính, không chỉ theo convenience.

## 41. Thiết kế API JSON: thiếu field, null và giá trị rỗng

Một request:

```json
{}
```

và:

```json
{"nickname": null}
```

và:

```json
{"nickname": ""}
```

có thể mang ba nghĩa khác nhau.

### 41.1. Không hợp nhất khi chưa biết contract

- Missing có thể là **không sửa**.
- Explicit null có thể là **xóa** hoặc **lỗi**.
- Empty string có thể là **đặt chuỗi rỗng** hoặc **lỗi validation**.

Một adapter JSON phải phân biệt **field có hiện diện** và **field có giá trị gì** trước khi chuyển thành `NicknamePatch`.

### 41.2. Không dùng Optional làm field JPA/DTO một cách máy móc

`Optional<T>` được thiết kế chủ yếu cho **return type** của method có thể không trả giá trị. Dùng Optional như field trong entity/serialization có thể phát sinh tương tác framework không mong muốn; xem khả năng hỗ trợ và schema thực tế. Trong domain model, một kiểu tổng chuyên biệt đôi khi rõ hơn.

### 41.3. Cần test cả deserialize/serialize

Dù core xử lý tri-state đúng, nếu JSON adapter gộp missing/null trước khi gọi domain, contract đã mất. Viết test HTTP boundary với cả ba payload.

## 42. SQL NULL là ngữ nghĩa ba giá trị, không phải Java Optional

Trong SQL, biểu thức so sánh với NULL có thể cho kết quả **UNKNOWN** thay vì true/false theo logic ba giá trị của SQL:

```sql
SELECT * FROM products WHERE price = NULL;
```

Điều kiện `price = NULL` không hoạt động như phép so sánh null của Java; thông thường cần:

```sql
SELECT * FROM products WHERE price IS NULL;
```

### 42.1. SQL NULL và dữ liệu miền không giống nhau một-một

Một cột nullable có thể đại diện dữ liệu thiếu, chưa biết, chưa áp dụng hoặc trường dùng tùy loại hàng. Cần giải nghĩa từ schema và nghiệp vụ trước khi chuyển thành Optional/Result.

### 42.2. JDBC có thể trả giá trị primitive trông như sentinel

Với `ResultSet.getInt(...)`, SQL NULL có thể được chuyển thành `0` ở primitive return; caller cần kiểm `wasNull()` theo JDBC API để phân biệt NULL với zero thật.

```java
int stock = rs.getInt("stock");
boolean missing = rs.wasNull();
```

Hai dòng phải được dùng đúng cùng luồng đọc column; không nên làm mất thông tin NULL khi chuyển từ DB sang domain.

### 42.3. Database error khác thiếu dòng

`SELECT` trả không có row và truy vấn ném `SQLException` là hai outcome khác. Không chuyển cả hai thành `Optional.empty()`.

## 43. Cache: vắng mặt cũng cần mô hình và vòng đời

Một cache trả `null` có thể mang hai nghĩa:

- **Cache miss:** chưa có entry, cần gọi nguồn.
- **Cached absence:** đã hỏi nguồn và biết không có object.

Nếu cache dùng null cho cả hai, ứng dụng không biết có cần đọc lại hay không.

### 43.1. Một mô hình khả dĩ

```text
CacheEntry<T> =
    NotCached
  | CachedValue(T)
  | CachedMissing(expiry)
```

Trường `expiry` phản ánh rằng **“không tìm thấy” hôm qua có thể thành “đã có” hôm nay**.

### 43.2. Negative caching và freshness

Caching absence có thể giảm tải, nhưng phải có TTL/invalidation và chính sách consistency. Bản thân `Optional.empty()` không biểu diễn **thời điểm cache hết hạn**, nên một type giàu thông tin hơn có thể cần thiết ở tầng cache.

## 44. Đừng để mô hình lỗi can thiệp sai vào concurrency

Một `Result<Quote,QuoteIssue>` là giá trị bất biến không có nghĩa việc **giữ hàng** hay **trừ tồn kho** là atomic.

Ví dụ:

```text
t0: stock = 1
client A: quote → Ok
client B: quote → Ok
client A: reserve → success
client B: reserve → must fail
```

Hai `Quote` có thể đều hợp lệ trên snapshot riêng, nhưng chỉ một lượt giữ hàng thực sự thành công.

### 44.1. Tách kiểm tra thuần và cập nhật có hiệu ứng

```text
Functional core:
    request + catalogSnapshot
    → Result<Quote,QuoteIssue>

Imperative shell:
    reserveInventory(quote)
    → Result<Reservation,ReservationIssue>
```

Tầng reservation cần transaction, compare-and-set, lock hoặc cơ chế điều phối phù hợp. Không tự cho rằng typed result thay được database concurrency control.

### 44.2. Phân biệt lỗi cạnh tranh

`ReservationIssue.Conflict` có thể khác `QuoteIssue.InsufficientStock`. Việc chia lỗi theo trách nhiệm giúp caller quyết định **nên retry có giới hạn**, yêu cầu làm mới hay báo người dùng.

## 45. JUnit 5: kiểm tra thành công và từng nhánh lỗi

Các test sau giả định lớp `ExplicitDataModelDemo` ở mục 33 đã được đặt trong cùng package với test. Thêm **JUnit Jupiter 5** vào dự án thực hành; snippet Java 17 không bật preview.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

import org.junit.jupiter.api.Test;

class ExplicitDataModelDemoTest {
    private static ExplicitDataModelDemo.Catalog catalog() {
        return new ExplicitDataModelDemo.Catalog(
            List.of(
                new ExplicitDataModelDemo.Product(
                    new ExplicitDataModelDemo.Sku("A-1"),
                    2_500L,
                    5
                ),
                new ExplicitDataModelDemo.Product(
                    new ExplicitDataModelDemo.Sku("BIG"),
                    Long.MAX_VALUE,
                    3
                )
            )
        );
    }

    @Test
    void validQuoteHasRealPrice() {
        var result = catalog().quote(" a-1 ", 3);

        assertEquals(
            "OK:A-1:7500",
            ExplicitDataModelDemo.render(result)
        );
    }

    @Test
    void missingSkuIsNotProductNotFound() {
        assertEquals(
            "ERR:MISSING_SKU",
            ExplicitDataModelDemo.render(
                catalog().quote(null, 1)
            )
        );

        assertEquals(
            "ERR:MISSING_SKU",
            ExplicitDataModelDemo.render(
                catalog().quote("  ", 1)
            )
        );
    }

    @Test
    void badSyntaxIsDifferentFromAbsentProduct() {
        assertEquals(
            "ERR:INVALID_SKU",
            ExplicitDataModelDemo.render(
                catalog().quote("???", 1)
            )
        );

        assertEquals(
            "ERR:PRODUCT_NOT_FOUND",
            ExplicitDataModelDemo.render(
                catalog().quote("NO-SUCH-SKU", 1)
            )
        );
    }

    @Test
    void insufficientStockKeepsItsReason() {
        var result = catalog().quote("A-1", 6);

        assertEquals(
            "ERR:INSUFFICIENT_STOCK",
            ExplicitDataModelDemo.render(result)
        );

        assertEquals(
            5,
            result.fold(
                issue -> {
                    if (issue instanceof
                        ExplicitDataModelDemo
                            .InsufficientStock problem) {
                        return problem.available();
                    }
                    return -1;
                },
                quote -> -1
            )
        );
    }

    @Test
    void priceOverflowDoesNotWrapAround() {
        var result = catalog().quote("BIG", 2);

        assertEquals(
            "ERR:AMOUNT_OVERFLOW",
            ExplicitDataModelDemo.render(result)
        );
    }

    @Test
    void invalidQuantityHasItsOwnError() {
        assertEquals(
            "ERR:INVALID_QUANTITY",
            ExplicitDataModelDemo.render(
                catalog().quote("A-1", 0)
            )
        );
    }

    @Test
    void findAndQuoteUseDifferentContracts() {
        var c = catalog();
        var unknown =
            new ExplicitDataModelDemo.Sku("UNKNOWN");

        assertTrue(c.find(unknown).isEmpty());

        assertEquals(
            "ERR:PRODUCT_NOT_FOUND",
            ExplicitDataModelDemo.render(
                c.quote("UNKNOWN", 1)
            )
        );
    }

    @Test
    void catalogCopiesSourceListStructure() {
        var source = new ArrayList<
            ExplicitDataModelDemo.Product
        >();

        source.add(
            new ExplicitDataModelDemo.Product(
                new ExplicitDataModelDemo.Sku("A-1"),
                2_500L,
                5
            )
        );

        var c =
            new ExplicitDataModelDemo.Catalog(source);

        source.clear();

        assertTrue(
            c.find(
                new ExplicitDataModelDemo.Sku("A-1")
            ).isPresent()
        );
    }

    @Test
    void duplicateSkuCannotEnterCatalog() {
        var item = new ExplicitDataModelDemo.Product(
            new ExplicitDataModelDemo.Sku("A-1"),
            2_500L,
            5
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> new ExplicitDataModelDemo.Catalog(
                List.of(item, item)
            )
        );
    }
}
```

### 45.1. Không đánh đồng test mã lỗi và test payload lỗi

`assertEquals("ERR:INSUFFICIENT_STOCK", ...)` chỉ kiểm **mã**. Test sử dụng `instanceof InsufficientStock` còn kiểm **available=5**. Cả hai đều có ích nếu caller dùng thông tin tồn kho để đề xuất giảm quantity.

### 45.2. Vì sao test source list mutation?

Nếu constructor `Catalog` giữ tham chiếu List mutable từ caller, một nguồn có thể `clear` sau khi tạo Catalog và khiến quote mất sản phẩm. Test làm rõ **tính bất biến cấu trúc** mà một pure core cần dựa vào.

### 45.3. Test đang dùng snapshot, không chứng minh hệ thống tồn kho live

Ngay cả khi catalog không đổi giữa hai lời gọi, DB thật có thể giảm tồn kho. Đây là hành vi snapshot có chủ đích. Reservation/transaction vẫn cần kiểm tra tại imperative shell.

## 46. JUnit 5: kiểm tra luật của `map` và `flatMap`

Những test sau cũng có thể đặt **bên trong `ExplicitDataModelDemoTest`** ở mục 45.

```java
@Test
void mapIdentityPreservesBothBranches() {
    ExplicitDataModelDemo.Result<
        ExplicitDataModelDemo.Sku,
        ExplicitDataModelDemo.QuoteIssue
    > ok =
        ExplicitDataModelDemo.parseSku("A-1");

    ExplicitDataModelDemo.Result<
        ExplicitDataModelDemo.Sku,
        ExplicitDataModelDemo.QuoteIssue
    > err =
        ExplicitDataModelDemo.parseSku(null);

    assertEquals(
        ok,
        ok.map(Function.identity())
    );

    assertEquals(
        err,
        err.map(Function.identity())
    );
}

@Test
void mapSkipsCallbackOnError() {
    var error =
        ExplicitDataModelDemo.parseSku(null);

    var called = new AtomicInteger();

    var lengths = error.map(sku -> {
        called.incrementAndGet();
        return sku.value().length();
    });

    assertEquals(0, called.get());

    assertEquals(
        "MISSING_SKU",
        lengths.fold(
            issue -> issue.code(),
            value -> "UNEXPECTED_SUCCESS"
        )
    );
}

@Test
void flatMapSkipsCallbackOnError() {
    var error =
        ExplicitDataModelDemo.parseSku("???");

    var called = new AtomicInteger();

    var chained = error.flatMap(sku -> {
        called.incrementAndGet();

        return new ExplicitDataModelDemo.Ok<
            Integer,
            ExplicitDataModelDemo.QuoteIssue
        >(sku.value().length());
    });

    assertEquals(0, called.get());

    assertEquals(
        "INVALID_SKU",
        chained.fold(
            issue -> issue.code(),
            value -> "UNEXPECTED_SUCCESS"
        )
    );
}

@Test
void foldReturnsAValueFromEitherBranch() {
    var success =
        ExplicitDataModelDemo.parseSku("A-1");

    var failure =
        ExplicitDataModelDemo.parseSku("???");

    assertEquals(
        "OK:A-1",
        success.fold(
            issue -> "ERR:" + issue.code(),
            sku -> "OK:" + sku.value()
        )
    );

    assertEquals(
        "ERR:INVALID_SKU",
        failure.fold(
            issue -> "ERR:" + issue.code(),
            sku -> "OK:" + sku.value()
        )
    );
}
```

### 46.1. Vì sao kiểm callback không được gọi ở Err?

Khi sai input, callback tính toán bước tiếp theo có thể thực hiện phép nhân, gọi một function tốn CPU hoặc làm việc nguy hiểm nếu không có giá trị hợp lệ. Mô hình `flatMap` fail-fast đảm bảo callback chỉ nhận **giá trị thành công**.

### 46.2. Bộ test luật cần cả hai nhánh

Một implementation `map` có thể đúng với `Ok` nhưng vô tình làm mất `Err` hoặc đổi error. Test phải kiểm nhánh thành công **và** nhánh lỗi.

### 46.3. Không so identity của hai function

Luật `map(identity)` nói rằng **giá trị Result** không đổi. Nó không yêu cầu instance `Function.identity()` phải cùng reference hoặc mọi lambda có implementation equality giống nhau.

## 47. Property-based testing: sinh cả dữ liệu hợp lệ và không hợp lệ

Với case study, nhóm dữ liệu đầu vào nên gồm:

| Nhóm | Mẫu |
| --- | --- |
| Null/blank | `null`, `""`, `"   "` |
| Cú pháp sai | `"?"`, `"a b"`, `"a_b"` |
| Cú pháp hợp lệ không tìm thấy | `"UNKNOWN"` |
| Có sản phẩm và đủ tồn kho | `"A-1"`, quantity 1..5 |
| Số lượng sai | 0, -1, `Integer.MIN_VALUE` |
| Thiếu tồn kho | quantity 6 khi available 5 |
| Giá lớn | `"BIG"`, quantity 2 |
| Chuẩn hóa SKU | `" a-1 "`, `"A-1"` |
| Sản phẩm giá 0 | Thêm Product có price=0 vào catalog |
| Trùng SKU | Catalog constructor nhận hai Product cùng SKU |

### 47.1. Một property về chuẩn hóa

Nếu chính sách cho phép chuẩn hóa case và khoảng trắng:

```text
parseSku(" a-1 ")
    =
parseSku("A-1")
```

về **giá trị Result**. Điều này chỉ đúng trong domain SKU demo; không coi là quy luật Unicode chung cho mọi mã.

### 47.2. Một property về giá

Với Product A-1 có giá 2500 và stock=5:

```text
for quantity ∈ [1,5]:
    quote("A-1", quantity)
    = Ok(totalCents = 2500 × quantity)
```

Có thể test cho mọi số nguyên 1..5 (miền hữu hạn nhỏ), hoặc sinh nhiều bộ giá/stock từ generator.

### 47.3. Một property về bảo toàn error

```text
parseSku(raw).map(f)
```

không được đổi error code nếu parse thất bại, và không gọi `f`. Không cần biết f tính gì; chỉ cần nó tuân hợp đồng kiểu và không vi phạm null/exception contract.

### 47.4. Sinh lỗi không đồng nghĩa toàn bộ trường hợp đều là failure

Một `Product` có `available=0` là **giá trị hợp lệ** của inventory snapshot. Chỉ operation `quote(...,quantity>0)` mới trả thiếu tồn kho. Không chuyển stock=0 thành sentinel “product not found”.

## 48. Kiểm thử lỗi ở ranh giới JSON, JDBC và HTTP

Unit tests của core không đủ nếu lỗi xuất hiện **trước khi giá trị vào domain**.

### 48.1. JSON

Kiểm tra ba request PATCH:

```json
{}
```

```json
{"nickname":null}
```

```json
{"nickname":"Lan"}
```

Phải bảo đảm adapter cho ra:

```text
KeepNickname
ClearNickname
SetNickname("Lan")
```

nếu schema quy định tương ứng. Nếu thư viện deserialize gộp missing/null thành cùng object field null, phải thay cách parse để giữ thông tin.

### 48.2. JDBC

Nếu SQL column tồn kho nullable, test `NULL` và `0` là hai trường hợp khác. Với primitive result getter, kiểm `ResultSet.wasNull()` ngay sau khi đọc column theo contract JDBC.

### 48.3. HTTP

Một API từ chối báo giá do `INVALID_SKU` có thể trả 400, còn thiếu tài nguyên có thể trả 404, tùy hợp đồng. Test đúng **HTTP status**, response code và redaction — không chỉ kiểm chuỗi từ `render` trong core.

### 48.4. Concurrency

Một snapshot quote `Ok` không cam kết reservation sẽ thành công. Test integration cần mô phỏng nhiều client tranh chấp tồn kho và kiểm rằng persistence chỉ ghi thành công đúng số lượng cho phép.

## 49. Luật suy luận liên quan đến Functor/Monad

Dưới tiền điều kiện các mapper/continuation **thuần, toàn phần trên miền**, không trả null nếu Result không cho null:

### 49.1. Functor identity

```text
r.map(id) = r
```

Cho cả `Ok` và `Err`.

### 49.2. Functor composition

```text
r.map(f).map(g)
    =
r.map(f.andThen(g))
```

Không thay thứ tự f/g. Nếu `f` ném exception hoặc trả null, cả semantics exception/hợp đồng cần được xem riêng.

### 49.3. Monad left identity

```text
Ok(x).flatMap(f) = f(x)
```

### 49.4. Monad right identity

```text
r.flatMap(x -> Ok(x)) = r
```

Ở Java generic, có thể cần viết kiểu đầy đủ cho `Ok<T,E>` để compiler suy luận đúng error type.

### 49.5. Monad associativity

```text
r.flatMap(f).flatMap(g)
    =
r.flatMap(x -> f(x).flatMap(g))
```

Những luật này giúp refactor chuỗi xử lý lỗi mà không đổi kết quả theo giá trị. Chúng **không thay** test logic thực tế như mã error, ưu tiên validation hoặc overflow.

### 49.6. Vì sao Optional và Result khác nhau ở luật map?

Cả hai có map/flatMap, nhưng **ngữ nghĩa null của mapper khác** theo API cụ thể. `Optional.map` có thể biến mapper result null thành empty; Result demo **ném NullPointerException** nếu mapper trả null. Không thể thay hai context cho nhau vô điều kiện chỉ vì cả hai có method tên `map`.

## 50. Tính thuần và ranh giới tác dụng phụ

Một hàm:

```text
quote : Request × CatalogSnapshot
    → Result<Quote, QuoteIssue>
```

phù hợp làm **functional core** nếu:

- CatalogSnapshot và các product component đều bất biến.
- Hàm không mutate request/catalog.
- Không đọc clock, random, global mutable state.
- Không gọi DB hoặc gửi request ngoài.
- Kết quả/error do input quyết định trong miền đã định.

Một service:

```text
reserveInventory : Quote
    → IO<Result<Reservation,Error>>
```

thuộc **imperative shell**, dù code Java có thể chỉ trả CompletableFuture hoặc ném exception. Hợp đồng effect không được tạo bởi kiểu `Function<T,R>` đơn thuần.

### 50.1. Tại sao typed error giúp testing?

Không cần dựng DB thật để test `InvalidSku`, `ProductNotFound` và `AmountOverflow` trong core. Những lỗi này là **giá trị** nên có thể được so bằng equality, làm oracle cho property tests và áp dụng mapping UI.

### 50.2. Typed error không biến mọi operation thành pure

`Result<Quote,Error>` vẫn có thể được trả từ một hàm đọc DB hoặc ghi log. **Kiểu kết quả mô hình outcome**, còn purity phụ thuộc toàn bộ hành vi thực thi.

## 51. Chi phí và đánh đổi của các kiểu tường minh

| Cách biểu diễn | Ưu điểm | Giới hạn |
| --- | --- | --- |
| `null` | Không cần wrapper | Mơ hồ, NPE, khó hợp thành |
| `-1`/`0` sentinel | Ít allocation | Dễ nhầm dữ liệu với trạng thái |
| `boolean` | Đúng cho predicate đơn giản | Không có lý do từ chối |
| `Optional<T>` | Rõ hiện diện/vắng, map/flatMap | Không chứa error reason |
| `OptionalInt` | Tránh boxing `Integer` trong một số đường | API hạn chế, không mang lỗi |
| `Result<T,E>` | Thành công/lỗi rõ, chain typed | Thêm abstraction, boxing/object |
| `sealed` nhiều outcome | Mô hình chính xác các case | Thêm kiểu, mapping/versioning |
| Exception | Quen thuộc với Java/framework, có cause/stack | Flow lỗi bình thường khó hợp thành theo giá trị |
| Null Object | Caller không cần check trong trường hợp no-op hợp lệ | Có thể che lỗi nếu no-op sai nghĩa |
| Empty collection | Tự nhiên cho tìm kiếm 0 phần tử | Không mô tả failed/not-loaded |
| Tri-state Patch | Giữ missing/null/value | Cần adapter parse tường minh |

### 51.1. Không tối ưu hóa dựa trên đoán

Wrapper và record có thể thêm allocation. JVM có các cơ chế tối ưu trong một số tình huống, nhưng không bảo đảm mọi wrapper được loại bỏ. Nếu xử lý hàng triệu event/giây, đo bằng profiler/JMH với workload đại diện; giữ nguyên semantics lỗi khi tối ưu.

### 51.2. Chi phí nhận thức cũng quan trọng

Một kiểu `Either<Left<Optional<...>>,Right<...>>` lồng quá sâu có thể khó đọc hơn một kiểu tổng riêng có tên miền. Ưu tiên **khả năng hiểu và bảo trì**. Một API ngắn như `Optional<User>` có thể tốt hơn một hệ lớp phức tạp nếu thực sự chỉ có hai trạng thái.

## 52. Lộ trình chuyển đổi an toàn một API có sentinel

Để đổi một method hiện dùng `-1`:

1. **Khảo sát tất cả ý nghĩa của sentinel** từ contract và behavior thực tế, không đoán.
2. **Ghi test đặc trưng (characterization)**: thành công, không tìm thấy, lỗi, giá trị biên, null, overflow.
3. **Tạo kiểu outcome mới** có số nhánh đúng, không cố đưa mọi lỗi vào Optional.
4. **Viết adapter chuyển mã** ngay cạnh API cũ.
5. **Gọi core bằng domain types**, không truyền tiếp sentinel.
6. **Giữ API cũ tạm thời** cho caller chưa chuyển nếu compatibility yêu cầu.
7. **Dịch lỗi ra giao thức client** với mã ổn định và thông tin được phép chia sẻ.
8. **Theo dõi error frequency** và phát hiện các trạng thái chưa được mô hình.
9. **Cập nhật tài liệu/schema**, migration guide và kiểm thử tích hợp.
10. **Xóa sentinel khỏi code mới** chỉ khi tất cả boundary đã được cập nhật đúng.

### 52.1. Ma trận đối chiếu hành vi

| Input/điều kiện | API cũ | API mới | Bằng chứng |
| --- | --- | --- | --- |
| SKU hợp lệ, có hàng | price cents | `Ok(Quote)` | Cùng thành tiền |
| SKU không có | -1/null | `ProductNotFound` | Chính sách tìm kiếm |
| SKU trống | -1/null | `MissingSku` | Test boundary |
| SKU sai cú pháp | -1/null | `InvalidSku` | Validation tests |
| Không đủ tồn kho | -1/null | `InsufficientStock` | Test quantity |
| Lỗi phép nhân | Wrap/throw | `AmountOverflow` | Test số biên |
| DB timeout | Có thể null | Lỗi hạ tầng riêng | Integration tests |

Nếu API cũ không hề phân biệt các lỗi, việc mô hình mới giàu thông tin hơn là **một thay đổi có chủ đích**. Không được mô tả nó là refactor bảo toàn mọi chi tiết khi behavior public đã đổi.

### 52.2. Trường hợp thiếu thông tin cần báo rõ

Nếu log/protocol cũ chỉ ghi `-1` không có cause, việc gán một nhánh lỗi cụ thể có thể là suy đoán. Tùy chiến lược migration, có thể có `UnknownLegacyFailure` tạm thời để giữ đúng mức độ chắc chắn.

## 53. Những lỗi thường gặp khi thay sentinel bằng kiểu mới

### 53.1. Đổi `null` thành `Optional.empty()` mà không kiểm nghĩa

Một null có thể là timeout, không phải absence. Chuyển vô điều kiện sẽ giấu lỗi.

### 53.2. Đổi mọi `false` thành `Err`

Một predicate có kết quả Boolean thật sự không cần Result.

### 53.3. Đưa lỗi vào thông báo String duy nhất

`Err("Something went wrong")` vẫn khó để caller xử lý tự động. Dùng mã hoặc kiểu lỗi ổn định.

### 53.4. Trả `Ok(null)`

Nếu constructor không cấm, ta lại đưa sentinel vào bên trong Result và mất bảo đảm.

### 53.5. Trả null thay cho `Optional.empty()`

`Optional` là một object, không phải annotation nói rằng có thể null. Đây là vi phạm contract.

### 53.6. Lạm dụng `Optional.get()`

`get()` trên empty ném `NoSuchElementException`. Nếu thiếu là outcome bình thường, dùng `map`, `flatMap`, `orElseGet` hoặc chuyển nhánh rõ.

### 53.7. Dùng `orElse(expensiveCall())` không biết nó eager

Fallback chạy ngay cả khi Optional có giá trị. Dùng `orElseGet` khi fallback cần lazy execution.

### 53.8. Gộp missing PATCH với explicit null

Làm mất lệnh giữ nguyên/xóa. Cần parse field presence từ đầu.

### 53.9. Đổi List rỗng thành “lỗi không tìm thấy”

Tìm kiếm trả 0 kết quả thường là thành công, không nhất thiết Err.

### 53.10. Coi HTTP 404 và 403 là các nhánh nhất thiết phải lộ khác nhau

Cần chính sách bảo mật tránh rò rỉ sự tồn tại của tài nguyên.

### 53.11. Bỏ trống error payload cần thiết

`InsufficientStock` có thể cần tồn kho còn lại; không buộc client suy ra từ một thông báo.

### 53.12. Đưa raw token/password vào lỗi record

`toString()` có thể làm lộ dữ liệu nhạy cảm qua log.

### 53.13. Dùng `List.copyOf` để mong đóng băng mutable element

Copy chỉ tách cấu trúc List, không deep-copy từng element.

### 53.14. Coi `Result` là cơ chế transaction

Một kết quả có kiểu không làm việc cập nhật DB atomic.

### 53.15. Coi lỗi có kiểu là thay thế cho exception trong mọi trường hợp

Unchecked programming errors và lỗi vận hành bất thường vẫn cần chính sách exception/monitoring thích hợp.

### 53.16. Thêm quá nhiều lớp trừu tượng không có lợi

Nếu operation chỉ trả một boolean predicate, việc dùng sealed 7 nhánh có thể làm khó đọc. Model đúng **độ phức tạp thực**, không phức tạp giả.

## 54. Bài tập thực hành

### Bài 1 — Phân tích một API nullable

Cho `User findUser(String id)` có thể trả null. Liệt kê mọi nghĩa có thể của null, xác minh contract, chọn Optional hoặc Result. Viết ít nhất ba test.

### Bài 2 — Không tìm thấy hay lỗi truy vấn?

Cho API legacy trả null trong hai trường hợp không tìm thấy và DB timeout. Đề xuất cách nâng cấp protocol để phân biệt. Giải thích tại sao không thể suy nguyên nhân từ null cũ.

### Bài 3 — Sentinel giá tiền

Thay `long lookupPrice(String sku)` dùng `-1` bằng `Optional<PriceCents>` hoặc `Result<PriceCents,PriceError>`. Giải thích khi nào mỗi cách phù hợp.

### Bài 4 — Zero là dữ liệu thật

Một kho hàng có stock=0 hợp lệ. Viết `StockCount` có giá trị 0 và thiết kế outcome khác cho “chưa biết tồn kho”.

### Bài 5 — Empty string và blank string

Một nickname có thể là chuỗi rỗng hay bị cấm? Chọn invariant, viết constructor và test chuỗi `""`, `" "` và null.

### Bài 6 — Optional và fallback

Viết test chứng minh `orElse(expensive())` chạy fallback khi Optional present, còn `orElseGet(() -> expensive())` không chạy.

### Bài 7 — `Optional.map` với null

Cho mapper trả null. Kiểm tra Optional empty và thảo luận việc này có thể che bug như thế nào.

### Bài 8 — `Optional.flatMap`

Viết hàm `managerOf(employee)` trả Optional. Nối từ employee Optional qua `flatMap`, kiểm tra empty propagation.

### Bài 9 — OptionalInt

So `OptionalInt.of(0)` với `OptionalInt.empty()`. Giải thích sự khác biệt về mặt tập giá trị.

### Bài 10 — Collection rỗng

Thiết kế `searchProducts(query)` trả List rỗng khi thành công nhưng không có hàng; thêm kiểu lỗi riêng khi hệ thống tìm kiếm bị lỗi.

### Bài 11 — Null Object

Viết `NoOpAuditSink` và một AuditSink thật. Chỉ ra khi nào No-Op là behavior được phép và khi nào gây vi phạm audit bắt buộc.

### Bài 12 — Sum type nhiều trạng thái

Thay record `ApiReply(success,value,error)` bằng một sealed hierarchy chỉ có Success/Failure; bảo đảm payload/error không null.

### Bài 13 — Enum hay sealed error

Thiết kế lỗi parse SKU bằng enum; sau đó nâng thành sealed errors với payload (minimum/maximum/expected). So ưu/nhược điểm.

### Bài 14 — Typed Result

Tự viết `Result<T,E>` với Ok/Err, `fold`, `map` và `flatMap` cho Java 17. Test hai nhánh.

### Bài 15 — Sự khác nhau giữa map/flatMap

Dùng `parseSku` rồi một callback trả `Result<Quote,Issue>`. So kiểu lồng khi dùng `map` và kiểu được flatten bằng `flatMap`.

### Bài 16 — Missing SKU

Test `parseSku(null)`, `parseSku("")` và `parseSku("  ")` đều cho MissingSku, không ném NullPointerException.

### Bài 17 — Invalid vs not found

Test `quote("???",1)` khác `quote("UNKNOWN",1)`. Giải thích vì sao sai syntax và tra cứu không có bản ghi không đồng nhất.

### Bài 18 — Lỗi stock có payload

Với Product stock=5, yêu cầu 6. Test nhận `InsufficientStock(5)`; UI dùng thông tin có kiểm soát để đề xuất giảm số lượng.

### Bài 19 — Overflow

Thêm Product giá `Long.MAX_VALUE` với stock>=2, báo giá quantity=2 và test `AmountOverflow`.

### Bài 20 — Error precedence

Cho quantity=0 và SKU sai. Xác định mã lỗi mong muốn, cập nhật thứ tự validation có chủ đích và viết regression test.

### Bài 21 — Tri-state PATCH

Thiết kế `KeepNickname`, `ClearNickname`, `SetNickname`. Viết mapping từ missing/null/value ở JSON adapter, rồi test ba hành vi.

### Bài 22 — SQL NULL

Cho một column `stock` kiểu integer nullable. Dùng JDBC `getInt`/`wasNull` và kiểm tra phân biệt NULL với số 0. Không nối trực tiếp DB trong bài kiểm thử unit core.

### Bài 23 — Unknown legacy error code

Mở rộng adapter `decodeStatus` để giữ các mã không biết bằng một case `UnknownStatus(int)` thay vì đoán thành OK.

### Bài 24 — Tầng hạ tầng và domain

Vẽ mapping `SQLException → InfrastructureError → PublicApiError`, nêu chi tiết nào không được công bố ra client.

### Bài 25 — Cache miss vs cached absence

Thiết kế kiểu `CacheEntry<T>` phân biệt NotCached, CachedValue, CachedMissing(expiry). Giải thích freshness và negative cache TTL.

### Bài 26 — Functor laws

Test `result.map(identity) == result` và `map(f).map(g) == map(f.andThen(g))` cho Ok và Err với hàm thuần.

### Bài 27 — Monad laws

Test left/right identity và associativity của `flatMap` cho dữ liệu thành công/lỗi, đảm bảo callback không trả null.

### Bài 28 — Characterization test trước migration

Chọn API trong ứng dụng có sentinel, viết bảng đầu vào/đầu ra cũ. Sau đó thiết kế adapter và kiểm thử mọi nhánh trước khi sửa callers.

### Bài 29 — Functional core/imperative shell

Tách một method vừa đọc DB vừa tính giá thành bước lấy snapshot và hàm thuần trả typed Result. Đánh dấu rõ phần I/O và phần tính toán.

### Bài 30 — Review thiết kế thực tế

Chọn một API dùng null, mã lỗi hoặc giá trị đặc biệt. Trình bày các outcome thực tế, mô hình kiểu thay thế, chính sách compatibility, rủi ro bảo mật, test và chi phí triển khai. Chỉ chấp nhận thay đổi khi mỗi outcome có nghĩa rõ ràng.

## 55. Câu hỏi tự đánh giá

1. Vì sao null có thể che nhiều nguyên nhân khác nhau?
2. Sentinel là gì và tại sao thường là một giao thức ngầm?
3. Khi nào `-1` có thể là sentinel hợp lệ trong một API hẹp?
4. Tại sao dùng `0` để nói “không có tồn kho” có thể gây nhầm lẫn?
5. Empty List khác null như thế nào?
6. `Optional.empty()` có nhất thiết nghĩa là lỗi không?
7. `Optional.of(null)` có hành vi gì?
8. `Optional.ofNullable(null)` trả gì?
9. Một biến `Optional<T>` có thể bằng null trong Java 17 không?
10. `Optional.map` làm gì khi mapper trả null?
11. `Optional.flatMap` làm gì khi callback trả null?
12. `orElse` khác `orElseGet` về thời điểm tính fallback thế nào?
13. Khi nào nên dùng `orElseThrow`?
14. Tại sao không dùng Optional để giấu timeout và forbidden?
15. `OptionalInt.of(0)` khác `OptionalInt.empty()` thế nào?
16. Khi nào List rỗng là kết quả thành công?
17. Khi nào `Optional<List<T>>` có ý nghĩa hơn List đơn thuần?
18. Null Object pattern giải quyết vấn đề gì?
19. Vì sao NoOpAuditSink có thể nguy hiểm nếu audit bắt buộc?
20. Kiểu tổng (*sum type*) diễn đạt điều gì?
21. Product type khác sum type ở đâu?
22. Một record có cờ success, payload, error có thể biểu diễn trạng thái sai nào?
23. `sealed interface` và `record` giúp biểu diễn Result thế nào?
24. Java 17 có `Result<T,E>` chuẩn trong JDK không?
25. Vì sao `Ok(null)` thường là vi phạm contract?
26. Khi nào enum lỗi đủ, khi nào cần sealed error cases có payload?
27. Vì sao mã lỗi không nên là thông điệp văn bản để parse?
28. `fold` trên Result làm gì?
29. `map` trên Err xử lý callback ra sao?
30. `flatMap` trên Err xử lý callback ra sao?
31. Vì sao dùng map với callback đã trả Result tạo Result lồng nhau?
32. Fail-fast khác validation tích lũy lỗi như thế nào?
33. Vì sao không phải mọi exception đều cần chuyển thành Result?
34. Một Boolean có phù hợp với predicate đơn giản không?
35. Vì sao submit(Order) trả false có thể thiếu thông tin?
36. ProductNotFound khác MissingSku ở đâu?
37. ProductNotFound khác InvalidSku ở đâu?
38. Khi nào tìm kiếm không có sản phẩm trả Optional.empty?
39. Khi nào không có sản phẩm trở thành lỗi báo giá?
40. Vì sao stock=0 không nghĩa sản phẩm không tồn tại?
41. Constructor của Sku bảo vệ invariant gì?
42. Vì sao Catalog cần copy List đầu vào?
43. `List.copyOf` có tự làm Product mutable thành immutable không?
44. Tại sao Result không thay cơ chế transaction?
45. Khi nào phép nhân tiền cần Math.multiplyExact?
46. Vì sao overflow phải được thể hiện trong outcome?
47. Thứ tự validation ảnh hưởng error code như thế nào?
48. HTTP PATCH cần phân biệt ba trạng thái nào?
49. Vì sao Optional không đủ để biểu diễn cả missing/null/value của PATCH?
50. Làm thế nào để JSON adapter bảo toàn phân biệt missing và explicit null?
51. SQL NULL khác số 0 thế nào?
52. `ResultSet.wasNull()` dùng để làm gì?
53. Cache miss khác cached absence như thế nào?
54. Vì sao cache absence cần TTL hoặc invalidation?
55. Migration từ API nullable cần test nào trước khi đổi?
56. Vì sao Optional.ofNullable không thể khôi phục lý do của null cũ?
57. Unknown legacy error code nên được xử lý ra sao?
58. Tại sao không nên đưa token thô vào error record?
59. Chúng ta cần phân biệt internal error và public error vì lý do gì?
60. Một API tường minh có khi nào làm chương trình quá phức tạp không?

## 56. Checklist thiết kế trước khi thay null và sentinel

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Giá trị đặc biệt hiện mang nghĩa gì? | Contract và characterization tests |
| Có bao nhiêu outcome thực tế? | Bảng state và workflow |
| Missing có bình thường không? | `Optional` hoặc collection rỗng |
| Lỗi có cần nguyên nhân? | `Result`/error type |
| Có hơn hai nhánh hợp lệ? | Sum type nhiều case |
| Có trạng thái lifecycle? | NotStarted/Loading/Loaded/Failed |
| Có field PATCH ba trạng thái? | Keep/Clear/Set có kiểu |
| Giá trị có sentinel trùng dữ liệu thật? | Domain wrapper, test zero/negative |
| Có lỗi parse/range/overflow? | Typed error và kiểm số biên |
| Có null ở boundary? | Parse và constructor checks |
| Có data mutable qua alias? | Defensive snapshot |
| API có thể thất bại do I/O? | Infrastructure error policy |
| Lỗi có thể retry? | Error code và idempotency policy |
| Có chi tiết cần giữ kín? | Redaction và response mapping |
| Public API có client cũ? | Versioning/migration |
| Có equality theo giá trị? | Records/value objects |
| Có luật map/flatMap cần giữ? | JUnit và property tests |
| Có nhiều validation độc lập? | Validation tích lũy lỗi nếu cần |
| Có concurrent updates? | Transaction/lock/CAS riêng |
| Có chi phí allocation đáng kể? | Profiler/JMH khi cần |
| Có abstraction không cần thiết? | So với API đơn giản đúng nghĩa |

## 57. Kết luận: để trạng thái quan trọng hiện diện trong kiểu

Lập trình hàm khuyến khích làm cho **giá trị và lỗi** trở thành những đối tượng có thể suy luận, hợp thành và kiểm thử. Thay vì truyền `null`, `-1` hoặc một mã lỗi không gắn với payload qua nhiều lớp, ta có thể mô hình:

```text
Có thể vắng mặt:
    Optional<T>

Có thể thất bại với nguyên nhân:
    Result<T,E>

Có nhiều trạng thái đặc thù:
    sealed interface + records

Có dữ liệu hợp lệ trong một miền:
    record + constructor invariant

Có thể nhiều lỗi độc lập:
    Validation + phép gộp lỗi
```

Ba nguyên tắc quan trọng nhất:

1. **Không gộp những trạng thái mà caller phải xử lý khác nhau.** Thiếu nickname, sai SKU, không có sản phẩm và timeout là những outcome có nghĩa khác nhau.
2. **Đóng gói sentinel ở boundary và chuyển thành hợp đồng có kiểu.** Không để null và error code ngầm chạy qua toàn bộ functional core.
3. **Thiết kế theo nghiệp vụ, không theo phong trào “mọi thứ đều Optional/Result”.** Một predicate Boolean vẫn là tốt khi kết quả chỉ là đúng/sai; một List rỗng vẫn là tốt khi truy vấn thành công mà không khớp gì.

Luật `map`/`flatMap`, kiểu bất biến và pure functions giúp mô hình mới dễ hợp thành và test hơn, nhưng chúng không tự giải quyết I/O, concurrency, security, freshness hay compatibility.

**Câu hỏi cuối trước khi trả `null`, `-1` hoặc `false` từ một API:** “Người gọi có biết chính xác trạng thái nào vừa xảy ra, và kiểu kết quả có buộc hoặc giúp họ xử lý đúng điều đó không?” Nếu câu trả lời là không, rất có thể trạng thái ấy cần được biểu diễn tường minh thành dữ liệu có ý nghĩa.
