# Nhận diện trừu tượng hóa quá mức, lớp bọc lồng nhau và tên gọi mơ hồ

Lập trình hàm khuyến khích dùng **hàm nhỏ**, **hợp thành**, **kiểu dữ liệu biểu diễn ngữ cảnh** và **hàm bậc cao**. Đây là những công cụ hữu ích để giữ logic dễ suy luận. Tuy nhiên, khi áp dụng máy móc, chúng cũng có thể tạo ra một codebase mà người đọc phải mở rất nhiều hàm, giải mã nhiều lớp `Optional`/`Result`/`Future` và đoán ý nghĩa của các tên như `process`, `handle`, `apply` hoặc `data` trước khi hiểu một quy tắc đơn giản.

**Trừu tượng hóa quá mức** (*over-abstraction*) không có nghĩa “cứ nhiều lớp là sai”. Vấn đề xuất hiện khi **chi phí hiểu, gỡ lỗi và thay đổi lớn hơn giá trị mà abstraction đem lại**. Một lớp bọc có thể rất quan trọng nếu nó phân biệt lỗi với vắng mặt; lớp bọc khác lại chỉ lặp thêm một thao tác không có hợp đồng riêng. Một tên hàm ngắn có thể rõ trong một biểu thức toán học, nhưng mơ hồ khi đi qua nhiều tầng nghiệp vụ.

Bài học nằm trong chương **Gỡ lỗi và khả năng đọc** của module **`FUNCTIONAL_PROGRAMMING`**. Chúng ta tiếp tục sử dụng tư duy **pure function**, **dữ liệu bất biến**, **hợp thành hàm**, **lazy evaluation** và các ngữ cảnh kiểu Functor/Monad, nhưng đánh giá chúng từ góc nhìn **người phải đọc stack trace, thay đổi chính sách nghiệp vụ và truy nguyên một lỗi thực tế**.

Các ví dụ dùng **Java 17** và các API có sẵn trong JDK. Một số đoạn là phác họa để thảo luận thiết kế; các ví dụ có nhãn “chạy độc lập” cung cấp đầy đủ kiểu cần thiết.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận diện **abstraction không tạo giá trị**: lớp chuyển tiếp thuần túy, generic hóa sớm, pipeline phải nhảy qua nhiều method và các callback chỉ che đi hành vi.
- Phân biệt **kiểu bọc có ý nghĩa** với **kiểu bọc thừa**; đặc biệt hiểu các trường hợp `Optional<Optional<T>>`, `Stream<Stream<T>>` và `CompletableFuture<CompletableFuture<T>>`.
- Giải thích vì sao `CompletableFuture<Result<Optional<T>>>` có thể là **mô hình hợp lệ**, không tự động là dấu hiệu thiết kế xấu.
- Chọn `map` và `flatMap`/`thenCompose` theo **kiểu trả về của mapper**, không theo cảm giác “functional”.
- Viết tên cho hàm, biến và kiểu diễn đạt **đầu vào, đầu ra, lý do thiếu và hiệu ứng**.
- Tách **logic thuần** khỏi **điều phối I/O**, giảm số điểm cần đặt breakpoint và số ngữ cảnh phải đoán.
- Refactor một pipeline khó hiểu thành các bước miền nghiệp vụ có tên, giữ nguyên các phân biệt về lỗi, thứ tự, thời hạn và tác dụng phụ.
- Xây bộ test bảo vệ ngữ nghĩa trước khi loại bỏ abstraction; đánh giá một refactor có thực sự dễ đọc hơn không.

## 2. Nguyên tắc trung tâm: một abstraction phải trả lời câu hỏi

Một abstraction tốt thường giúp trả lời ít nhất một câu hỏi cụ thể:

- **Khái niệm nghiệp vụ nào đang được biểu diễn?** Ví dụ `ValidatedOrder`, `ShippingPolicy`.
- **Biến thể nào được che giấu?** Ví dụ `PriceCatalog` có thể dùng adapter JDBC hoặc REST.
- **Bất biến nào được bảo vệ?** Ví dụ một `record` kiểm tra quantity dương.
- **Hiệu ứng hoặc ngữ cảnh nào được làm tường minh?** Ví dụ `Optional<T>` cho khả năng vắng mặt, `CompletableFuture<T>` cho hoàn tất bất đồng bộ.
- **Trùng lặp thực sự nào được loại bỏ?** Ví dụ một hàm tính thuế dùng chung có quy tắc rõ ràng.

Nếu một lớp chỉ đổi `A` thành `B` rồi `B` lập tức trở lại `A`, không che giấu thay đổi, không giữ bất biến và cũng không đặt tên một ý nghĩa mới, có thể nó đang **đưa thêm khoảng cách giữa người đọc và hành vi thật**.

### 2.1. Ví dụ lớp trung gian không tăng ý nghĩa

```java
interface Calculator {
    long calculate(long value);
}

final class CalculatorWrapper {
    private final Calculator calculator;

    CalculatorWrapper(Calculator calculator) {
        this.calculator = calculator;
    }

    long process(long input) {
        return calculator.calculate(input);
    }
}
```

Đây không mặc nhiên là code sai: `CalculatorWrapper` có thể trở thành adapter để đo thời gian, giới hạn truy cập hoặc xử lý lỗi ở một ranh giới hợp lệ. Nhưng **trong phiên bản hiện tại**, `process` chỉ chuyển tiếp, tên gọi không diễn đạt quy tắc mới và buộc người đọc mở thêm một lớp để biết điều gì đang xảy ra.

Nếu chỉ có một implementation và một use case, có thể gọi trực tiếp một hàm nghiệp vụ rõ nghĩa:

```java
static long discountedAmount(long amountVnd, int percent) {
    // Quy tắc cụ thể sẽ được định nghĩa ở domain.
    return Math.subtractExact(
            amountVnd,
            Math.multiplyExact(amountVnd, percent) / 100L
    );
}
```

Hàm trên vẫn cần hợp đồng `amountVnd >= 0` và `0 <= percent <= 100` ở ranh giới; mục đích là minh họa **tên và phép tính có ý nghĩa trực tiếp**, không đề xuất thay toàn bộ kiến trúc bằng static methods.

## 3. Ba nhóm dấu hiệu cần cảnh giác

| Nhóm dấu hiệu | Biểu hiện thường thấy | Câu hỏi chẩn đoán |
| --- | --- | --- |
| **Trừu tượng hóa quá mức** | Nhiều lớp `Handler`/`Processor`/`Executor` chuyển tiếp, generic trên một trường hợp | Xóa một tầng có làm mất hợp đồng thật không? |
| **Lớp bọc lồng nhau** | `Optional<Optional<T>>`, `Future<Future<T>>`, `List<Optional<T>>` khó đọc | Mỗi lớp bọc biểu diễn điều gì? Có đang mang hai ý nghĩa khác nhau không? |
| **Tên gọi mơ hồ** | `f`, `data`, `ctx`, `process`, `transform`, `result2` | Người mới nhìn chữ ký có đoán được việc và lỗi không? |

Đừng dùng số lượng lớp hoặc số lượng dấu `<...>` làm **thước đo tuyệt đối**. Một workflow tích hợp có thể cần ba lớp ngữ cảnh tách biệt vì có **ba khả năng độc lập**: bất đồng bộ, lỗi nghiệp vụ và không tìm thấy. Vấn đề là chúng có được **giải thích và xử lý đúng chỗ** hay không.

Một cách thử nhanh:

> Nếu bỏ một abstraction, liệu ta có đánh mất thông tin, bất biến, khả năng thay thế thực tế hoặc quyền sở hữu hiệu ứng không?

Nếu **không**, tầng đó là ứng viên để đơn giản hóa. Nếu **có**, cần sửa cách đặt tên hoặc cách trình bày thay vì xóa bừa.

## 4. Độ khó đọc là một chi phí thực tế

Hãy xem cùng một quy tắc dưới hai dạng:

```java
// Phác họa có các kiểu do ứng dụng tự định nghĩa.
return payload.stream()
        .map(this::f)
        .flatMap(this::g)
        .filter(this::p)
        .map(this::h)
        .findFirst()
        .map(this::j)
        .orElse(defaultValue());
```

Với người chưa biết những method nội bộ, muốn giải thích một lỗi phải đọc ít nhất sáu nơi. Chữ `f`, `g`, `p` và `h` không nói rõ:

- Bước nào **lọc** dữ liệu theo nghiệp vụ?
- Bước nào có thể tạo **nhiều phần tử**?
- Bước nào **có thể thất bại**?
- Bước nào thực hiện **I/O**?
- Vì sao chỉ lấy **phần tử đầu tiên**?
- `defaultValue()` có tính tốn kém hoặc tác dụng phụ không?

Một pipeline có thể ngắn về số dòng nhưng **dài về hành trình đọc**. Số dòng ít không tự đồng nghĩa khả năng đọc tốt.

Dạng dễ hiểu hơn có thể dùng biến trung gian:

```java
// Phác họa với các kiểu miền do ứng dụng định nghĩa.
List<Line> validLines = rejectInvalidLines(payload);
List<PricedLine> pricedLines = priceLines(validLines, catalog);
Optional<PricedLine> highestPriority =
        firstEligibleLine(pricedLines, eligibilityPolicy);
```

Đoạn này chưa thể chạy độc lập; giá trị của nó là chỉ ra **tên đặt theo công việc**, thay vì buộc người đọc đoán nghĩa từ toán tử `map` và `flatMap`.

Nhưng cần cân bằng: nếu `rejectInvalidLines` **âm thầm bỏ qua** các dòng sai thay vì báo lỗi, tên đó có thể gây hiểu nhầm. Tên phải phản ánh **hợp đồng thật** chứ không chỉ dễ nghe.

## 5. Lớp bọc là gì và mỗi lớp có nghĩa gì?

Trong Java, một số kiểu biểu diễn ngữ cảnh xung quanh dữ liệu:

| Kiểu | Ý nghĩa chính | Câu hỏi nên đặt khi thấy |
| --- | --- | --- |
| `Optional<T>` | Có hoặc không có một giá trị `T` | Thiếu dữ liệu vì lý do nào? |
| `List<T>` | Một tập hữu hạn phần tử theo thứ tự | Thứ tự/độ trùng có quan trọng không? |
| `Stream<T>` | Pipeline duyệt phần tử, có thể lazy và dùng một lần | Khi nào dữ liệu được tiêu thụ và tài nguyên đóng? |
| `CompletableFuture<T>` | Giá trị sẽ hoàn tất, có thể thành công hoặc thất bại | Ai sở hữu task, timeout, cancel và executor? |
| `Supplier<T>` | Phép tính cung cấp `T` khi được gọi | Nó có tính lại, đọc trạng thái hay có side effect không? |
| `Result<T,E>` / `Either<E,T>` | Giá trị hoặc lỗi được mô hình hóa như dữ liệu | Loại lỗi nào là dự kiến, cách chuyển lỗi ở đâu? |
| `Map<K,V>` | Ánh xạ khóa–giá trị | Key trùng/null/thứ tự có ý nghĩa gì? |

`Result`/`Either` **không phải kiểu generic chuẩn có sẵn trong JDK 17**; khi dùng, phải xác định kiểu từ thư viện hoặc tự định nghĩa. Không được viết ví dụ như thể `java.util.Result` tồn tại.

Mỗi lớp bọc chỉ hữu ích nếu người đọc biết **ngữ nghĩa** của nó. Đọc một chữ ký như:

```java
CompletableFuture<Optional<Customer>>
```

có thể diễn giải: “một thao tác bất đồng bộ trả kết quả tìm khách hàng; khi hoàn tất bình thường có thể không tìm thấy, còn lỗi bất thường có thể đi theo exceptional completion”.

Đó là một mô hình hợp lệ. Không nên bỏ `Optional` chỉ để kiểu ngắn hơn nếu nghiệp vụ cần phân biệt **không tìm thấy** với **lỗi truy vấn**.

## 6. `Optional<Optional<T>>`: thừa hay có ý nghĩa?

Giả sử:

```java
Optional<String> source = Optional.of(" C01 ");

Optional<Optional<String>> nested =
        source.map(code -> lookupCustomerName(code.strip()));
```

Đoạn phác họa giả định `lookupCustomerName(String)` trả `Optional<String>`. Vì `map` bọc **kết quả mapper** vào Optional, ta có `Optional<Optional<String>>`.

Nếu thật sự muốn **chỉ một mức có/không**, dùng `flatMap`:

```java
Optional<String> name = source.flatMap(
        code -> lookupCustomerName(code.strip())
);
```

### 6.1. Chọn map hay flatMap bằng kiểu hàm

```text
map:     (T → U)             + Optional<T> → Optional<U>

flatMap: (T → Optional<U>)   + Optional<T> → Optional<U>
```

Khi lambda trả `Optional<U>`, `map` tạo hai lớp; `flatMap` loại một lớp theo **hợp đồng của kiểu**.

Nhưng đừng hiểu thành “mọi `Optional<Optional<T>>` đều phải xóa”. Có trường hợp muốn biểu diễn ba trạng thái:

```text
Optional.empty()
    → không có bản ghi thiết lập

Optional.of(Optional.empty())
    → có bản ghi nhưng chưa thiết lập giá trị

Optional.of(Optional.of("vi"))
    → có bản ghi với ngôn ngữ "vi"
```

Mặc dù có thể dùng hai Optional để biểu diễn ba trạng thái, đây **thường là dấu hiệu nên chọn một kiểu miền có tên rõ hơn**, ví dụ:

```java
sealed interface LanguageSetting
        permits NotConfigured, ConfiguredEmpty, ConfiguredValue {}

record NotConfigured() implements LanguageSetting {}

record ConfiguredEmpty() implements LanguageSetting {}

record ConfiguredValue(String language) implements LanguageSetting {
    ConfiguredValue {
        java.util.Objects.requireNonNull(language);
    }
}
```

Người đọc không còn phải nhớ “Optional bên ngoài empty nghĩa là gì, Optional bên trong empty nghĩa là gì”. Tên của kiểu miền diễn đạt trực tiếp.

### 6.2. Đừng xóa sự phân biệt có giá trị

Một pipeline có thể đang dùng:

```text
not configured ≠ configured but blank
```

Nếu thay tất cả bằng một `Optional<String>`, bạn **làm mất thông tin**. Trước khi flatten, phải xác định điều gì cần giữ.

Câu hỏi review đúng không phải “có hai Optional à?” mà là:

> Hai mức vắng mặt có hai nguyên nhân nghiệp vụ khác nhau không? Nếu có, kiểu dữ liệu nào biểu diễn các nguyên nhân đó rõ nhất?

## 7. `List<Optional<T>>` và `Optional<List<T>>` khác nhau

Hai kiểu sau **không tương đương**:

```java
List<Optional<Customer>>
Optional<List<Customer>>
```

Với `List<Optional<Customer>>`, từng vị trí có thể mang một kết quả tìm kiếm riêng. Điều này có thể quan trọng nếu hệ thống cần giữ **căn chỉnh theo request gốc**:

```text
Các ID đầu vào:     [C1, C2, C3]
Kết quả theo ID:    [Some(A), None, Some(B)]
```

Nếu dùng:

```java
List<Customer> found = results.stream()
        .flatMap(Optional::stream)
        .toList();
```

ta đã **bỏ các vị trí không tìm thấy**. Tương thích hay không tùy nghiệp vụ. Nếu bên gọi cần biết **C2 bị thiếu**, cách flatten này có thể gây lỗi ánh xạ vị trí.

Ngược lại, `Optional<List<Customer>>` có thể phân biệt:

- **Không có danh sách nào được cung cấp**.
- **Có danh sách nhưng rỗng**.
- **Có danh sách chứa khách hàng**.

Nếu dữ liệu luôn có danh sách, không có nguyên nhân riêng cho “không có list”, `List<Customer>` rỗng thường đủ. Nhưng nếu “chưa tải dữ liệu” khác “đã tải và không tìm thấy”, một trạng thái miền rõ nghĩa có thể cần thiết.

### 7.1. Giữ tương quan thay vì chỉ giữ giá trị

Khi một batch lookup cần giải thích từng ID, kiểu sau có thể dễ debug hơn một danh sách Optional theo chỉ số:

```java
record LookupItem(
        String requestedId,
        Optional<String> customerName
) {}
```

Nếu còn cần phân biệt nhiều lỗi như quyền truy cập bị từ chối hoặc truy vấn lỗi, có thể chọn một kiểu kết quả miền phong phú hơn Optional.

Tên `requestedId` giữ dấu vết nguồn ngay trong dữ liệu, tránh phụ thuộc vào vị trí của hai list được truyền riêng rẽ.

## 8. `Stream<Stream<T>>` và nguy cơ làm rối pipeline

Với các nhóm dữ liệu:

```java
List<List<Integer>> groups = List.of(
        List.of(1, 2),
        List.of(3, 4)
);
```

Nếu dùng `map`:

```java
Stream<Stream<Integer>> nested =
        groups.stream().map(List::stream);
```

Khi mục tiêu là nối tất cả phần tử thành một pipeline, `flatMap` phù hợp:

```java
List<Integer> all = groups.stream()
        .flatMap(List::stream)
        .toList();

System.out.println(all); // [1, 2, 3, 4]
```

Nhưng có thể **cần giữ cấu trúc nhóm** nếu mỗi nhóm là một đơn hàng, một trang hoặc một đơn vị nghiệp vụ. Flatten khi ấy làm mất ranh giới giữa các nhóm.

### 8.1. Stream còn có ngữ nghĩa thời điểm thực thi

`Stream` trong Java thông thường:

- Có các intermediate operations lazy như `map`/`filter`.
- Chỉ được dùng một lần cho một terminal operation.
- Không tự động đóng nguồn cần tài nguyên sau `toList()`.
- Có thể tối ưu pipeline theo cách không gọi tất cả callback nếu kết quả vẫn đúng theo hợp đồng.

Do đó một method tên `loadAndTransform` mà thực ra **chỉ trả Stream** có thể gây hiểu nhầm: nó chưa chắc đã “load” dữ liệu khi method trả về.

Ví dụ:

```java
Stream<String> normalized = values.stream()
        .map(String::strip);

// Chưa có terminal operation; map chưa nhất thiết chạy.
List<String> materialized = normalized.toList();
```

Nếu nguồn là `Files.lines(path)`, nơi tạo nguồn phải quản lý việc đóng tài nguyên, chẳng hạn `try-with-resources`. Đừng bọc Stream qua nhiều tầng rồi không biết **ai sở hữu việc đóng**.

### 8.2. Tránh dùng peek như bản vá gỡ lỗi chắc chắn

`peek` có ích để quan sát một số pipeline trong lúc phát triển, nhưng không nên dựa vào callback của `peek` để thực hiện nghiệp vụ hay để đảm bảo mọi phần tử đã được log:

```java
long count = List.of("A", "B", "C").stream()
        .peek(System.out::println)
        .count();
```

Với nguồn có kích thước biết trước, `count()` có thể xác định kết quả mà không duyệt từng phần tử; **`peek` không được bảo đảm chạy** trong mọi trường hợp. Vì vậy, để truy vết logic, đôi khi biến trung gian, một unit test cho hàm mapper hoặc instrumentation tại ranh giới terminal operation đáng tin cậy hơn.

## 9. `CompletableFuture<CompletableFuture<T>>` và thenCompose

Với một thao tác trả future:

```java
CompletableFuture<String> id =
        CompletableFuture.completedFuture("C1");

CompletableFuture<CompletableFuture<String>> nested =
        id.thenApply(customerId -> fetchNameAsync(customerId));
```

`fetchNameAsync` là API giả định trả `CompletableFuture<String>`. `thenApply` giữ nguyên kiểu trả về của mapper, nên có future lồng.

Nếu mong muốn một future hoàn tất với tên:

```java
CompletableFuture<String> name =
        id.thenCompose(customerId -> fetchNameAsync(customerId));
```

`thenCompose` biểu diễn hợp thành của hai bước bất đồng bộ phụ thuộc nhau, tương tự vai trò flatten của `flatMap`.

**Nhưng flatten kiểu không tự giải quyết vòng đời.** Cần phân biệt:

- Future hoàn tất bình thường hay ngoại lệ?
- Có timeout ở từng bước hay deadline tổng?
- Hủy future ở ngoài có thực sự hủy HTTP request hoặc tác vụ nền không?
- Có một executor hoặc tài nguyên dùng chung cần được sở hữu riêng không?

Java `CompletableFuture.cancel(true)` **không bảo đảm ngắt supplier đang chạy**; tham số `mayInterruptIfRunning` không điều khiển việc thực thi trong implementation này. Một refactor thay cấu trúc future phải giữ hợp đồng về lỗi, timeout và cancellation, không chỉ làm chữ ký ngắn đi.

### 9.1. Đừng che lỗi thành vắng mặt

Cách viết tiện nhưng dễ làm mất nghĩa:

```java
CompletableFuture<Optional<Customer>> result =
        fetchCustomerAsync(id)
                .thenApply(Optional::ofNullable)
                .exceptionally(error -> Optional.empty());
```

Đây là đoạn minh họa có `fetchCustomerAsync`, `id` và `Customer` do ứng dụng định nghĩa. Nếu mọi lỗi (timeout, lỗi mạng, lỗi parse, bug) đều đổi thành `Optional.empty()`, bên gọi không phân biệt được **không tìm thấy** và **hệ thống hỏng**.

Thay thế chỉ hợp lý nếu **hợp đồng nghiệp vụ xác định rõ mọi lỗi ấy tương đương vắng mặt** — trường hợp hiếm với dữ liệu quan trọng. Thông thường, để lỗi không dự kiến tiếp tục lan truyền, còn kết quả không tìm thấy được mô hình hóa riêng.

## 10. Nhiều lớp ngữ cảnh đôi khi hoàn toàn hợp lý

Xét một kiểu giả định:

```java
CompletableFuture<Result<Optional<Customer>, LookupFailure>>
```

Nó có thể biểu diễn ba chiều độc lập:

1. **CompletableFuture:** Khi nào kết quả sẵn sàng?
2. **Result:** Tra cứu thành công về nghiệp vụ hay thất bại với loại lỗi dự kiến?
3. **Optional:** Nếu tra cứu thành công, có khách hàng hay không?

```text
Async completion
    └── Business result
          ├── Failure(error)
          └── Success(value)
                ├── None
                └── Some(customer)
```

Nếu các trạng thái thật sự cần thiết, bỏ bớt một lớp có thể khiến lỗi bị lẫn vào “không tìm thấy” hoặc khiến API đồng bộ giả tạo.

Nhưng kiểu phức tạp có thể là dấu hiệu cần **một kiểu kết quả miền có tên**:

```java
sealed interface CustomerLookup
        permits CustomerFound, CustomerMissing, LookupRejected {}

record CustomerFound(Customer value) implements CustomerLookup {}

record CustomerMissing(String id) implements CustomerLookup {}

record LookupRejected(String reason) implements CustomerLookup {}
```

Đây là đoạn minh họa với kiểu `Customer` do ứng dụng định nghĩa. API khi đó có thể trả:

```java
CompletableFuture<CustomerLookup>
```

Hai cách có thể cùng diễn đạt một tập trạng thái, nhưng **kiểu miền làm từng nhánh có tên dễ đọc** hơn nếu nhóm luôn xử lý ba trạng thái cùng nhau.

### 10.1. Trade-off của kiểu miền

Ưu điểm:

- Tên `CustomerMissing` và `LookupRejected` tự mô tả ý nghĩa.
- Kiểm thử từng trạng thái có tên thay vì bóc nhiều lớp.
- Có thể gắn dữ liệu chẩn đoán như requested ID, mã lỗi hoặc chi tiết an toàn.

Đánh đổi:

- Tăng số kiểu cần định nghĩa và bảo trì.
- Nếu mỗi use case chỉ có đúng một chỗ xử lý và các lớp kiểu có sẵn đã rõ nghĩa, có thể không đáng tạo thêm sealed hierarchy.
- Không nên lưu `Throwable` chứa thông tin nhạy cảm vào DTO trả cho người dùng.

**Nguyên tắc:** Dùng kiểu chung khi **ngữ cảnh thực sự chung**; dùng kiểu miền khi **các trạng thái có ý nghĩa nghiệp vụ và tên riêng**.

## 11. “Chồng wrapper” khác “chồng trách nhiệm”

Hai method có thể cùng trả `Optional<T>` nhưng chịu trách nhiệm khác nhau:

```java
Optional<Customer> findById(String id);  // adapter tra cứu
Optional<String> displayName(Customer c); // quy tắc tên hiển thị
```

Hợp thành bằng `flatMap` có thể rõ ràng:

```java
Optional<String> display = findById(id)
        .flatMap(this::displayName);
```

Không có gì quá mức nếu mỗi method có hợp đồng riêng. Ngược lại, một method `transformResult` vừa truy vấn database, quyết định fallback, ghi log, gửi email và dựng JSON có **nhiều trách nhiệm** dù nó chỉ trả `String`.

Vì vậy, đừng chỉ đếm lớp bọc; hãy hỏi:

- Đây có phải **một phép biến đổi dữ liệu** hay **một chuỗi hiệu ứng**?
- Method có cùng một lý do để thay đổi không?
- Người đọc có đoán được ý nghĩa từ tên và chữ ký không?
- Thứ tự hiệu ứng có quan trọng và có đang bị ẩn trong callback không?

## 12. Nhận diện tên gọi mơ hồ

Một số tên ngắn có ích trong phạm vi nhỏ:

```java
numbers.stream().map(x -> x * 2)
```

`x` ở đây chỉ nằm trong một lambda ngắn, miền giá trị rất rõ.

Nhưng các tên sau gây khó khăn nếu xuất hiện ở một use case nhiều tầng:

```java
Result process(Context ctx, Object data);
List<Object> transform(List<Object> items);
void handle(Event event);
boolean check(Order order);
```

Người đọc phải hỏi:

- “process” làm gì? validate, thanh toán, lưu hay gửi?
- “handle” có tạo side effect không?
- “check” trả đúng/sai theo quy tắc gì?
- “data” chứa những đơn vị và bất biến nào?
- “result” biểu diễn success, failure hay fallback?

### 12.1. Tên theo hành động và kết quả

| Tên mơ hồ | Tên rõ hơn nếu đúng hành vi |
| --- | --- |
| `process(order)` | `calculateQuote(order)`, `submitOrder(order)` hoặc `persistOrder(order)` |
| `handle(error)` | `classifyLookupFailure(error)` |
| `getCustomer(id)` | `findCustomerById(id)` hoặc `requireCustomerById(id)` |
| `check(order)` | `isEligibleForFreeShipping(order)` |
| `run(data)` | `normalizeSkuCodes(data)` |
| `doAsync(request)` | `fetchCustomerAsync(request)` |
| `mapValue(value)` | `toPricedLine(value)` |
| `convert(input)` | `parseCurrencyAmount(input)` |
| `data` | `requestedLines`, `pricedLines`, `shippingPolicy` |
| `result` | `quote`, `lookupOutcome`, `validationErrors` |
| `fallback` | `cachedPrice`, `defaultCurrency`, `unavailableResponse` |

Tên chỉ đúng nếu **method thật sự làm đúng điều được đặt tên**. Chẳng hạn `requireCustomerById` thường hàm ý rằng thiếu khách hàng sẽ gây lỗi có chủ đích, còn `findCustomerById` thường mô tả khả năng vắng mặt.

### 12.2. Đặt tên theo ngữ nghĩa lỗi

```java
Optional<Customer> findCustomerById(String id);
Customer requireCustomerById(String id);
CompletableFuture<Customer> fetchCustomerAsync(String id);
```

Ba chữ ký gửi thông điệp khác nhau:

- `find`: vắng mặt có thể là bình thường.
- `require`: giá trị được yêu cầu; nhánh thiếu cần được mô hình hóa bằng ngoại lệ hoặc hợp đồng trả lỗi.
- `fetchAsync`: kết quả có thể đến sau; cần xem cả exceptional completion.

Không phải mọi dự án đều cần cùng quy tắc tên; quan trọng là **nhất quán trong cùng codebase** và không dùng một tên duy nhất cho các hợp đồng khác nhau.

## 13. Tên của hàm thuần phải phân biệt với hiệu ứng

Hai phương thức:

```java
Quote calculateQuote(ValidatedBasket basket);
SavedOrder createOrder(ValidatedBasket basket);
```

Thường nên được hiểu khác nhau:

- `calculateQuote`: tính giá trị từ dữ liệu, lý tưởng không ghi trạng thái.
- `createOrder`: có thể tạo và lưu đơn, cấp ID hoặc giao tiếp database; cần tài liệu hợp đồng rõ ràng.

Nếu `calculateQuote` âm thầm gửi email, tên gây hiểu nhầm nghiêm trọng. Nếu `createOrder` chỉ tạo một record trong bộ nhớ, tên có thể hợp lý nhưng cần cân nhắc `newOrder`/`toOrderDraft` để rõ chưa lưu.

**Tên phương thức không thay thế kiểm tra side effect.** Nhưng tên tốt giảm số giả định sai khi refactor hoặc gỡ lỗi.

### 13.1. Tên boolean và phủ định kép

Tránh:

```java
if (!notInvalid(order)) {
    // ...
}
```

Dễ đọc hơn:

```java
if (isValidOrder(order)) {
    // ...
}
```

Hoặc nếu có nhiều lỗi, một boolean `isValid` có thể quá yếu; dùng `validateOrder` trả danh sách lỗi/kiểu kết quả phù hợp.

Mục đích là để **ngữ nghĩa của branch rõ ngay tại vị trí dùng**, không ép mọi validation trở thành boolean.

## 14. Hàm bậc cao: giảm trùng lặp hay tăng độ vòng vèo?

Hàm bậc cao là hàm nhận hoặc trả một hàm khác. Trong lập trình hàm, chúng hữu ích khi một **mẫu xử lý thực sự được lặp lại**.

Ví dụ:

```java
static <T> List<T> select(
        List<T> values,
        java.util.function.Predicate<? super T> predicate
) {
    return values.stream().filter(predicate).toList();
}
```

Nhưng nếu codebase đã có `Stream.filter`, một helper `select` chỉ chuyển tiếp có thể không mang thêm giá trị — trừ khi nó thêm invariant, policy hoặc cấu trúc chung.

Một abstraction có ý nghĩa hơn:

```java
static List<Order> eligibleOrders(
        List<Order> orders,
        EligibilityPolicy policy
) {
    return orders.stream()
            .filter(policy::accepts)
            .toList();
}
```

Các kiểu `Order`, `EligibilityPolicy` là kiểu miền do ứng dụng định nghĩa. Tên `eligibleOrders` đặt vấn đề nghiệp vụ trước, còn `policy` diễn đạt chiến lược có thể thay.

### 14.1. Generic hóa quá sớm

Dấu hiệu:

```java
interface Operation<A, B, C, D> {
    D execute(A input, B context, C configuration);
}
```

Nếu chỉ có một use case với đúng một bộ kiểu và không có biến thể thật, người dùng phải giải mã generic không cần thiết.

Giải pháp có thể đơn giản là:

```java
Quote calculateQuote(
        ValidatedBasket basket,
        ShippingPolicy policy
);
```

Generic nên xuất hiện khi **các cấu trúc thật sự độc lập với kiểu** và mang lại khả năng tái sử dụng đáng kể. Không dùng generic chỉ vì một abstraction trông “cao cấp” hơn.

### 14.2. Currying và composition không phải mục tiêu tự thân

```java
Function<ShippingPolicy, Function<Basket, Quote>> build =
        policy -> basket -> calculateQuote(basket, policy);
```

Nếu cần cấu hình trước policy rồi áp dụng cho nhiều giỏ, currying có thể hữu ích. Nhưng nếu chỉ có một lời gọi, chữ ký đơn giản:

```java
Quote quote = calculateQuote(basket, policy);
```

thường rõ hơn.

Khi có nhiều lambda lồng nhau, hãy thử hỏi: **Việc trả hàm có thực sự mang một hành vi dùng lại được hay chỉ đổi hai tham số thành hai cặp ngoặc?**

## 15. Một dấu hiệu đặc biệt: abstraction làm mất thông tin gỡ lỗi

Giả sử một pipeline:

```java
Optional<String> label = findOrder(id)
        .map(this::extractCustomerId)
        .flatMap(this::findCustomer)
        .map(this::displayName);
```

Khi trả `Optional.empty()`, người điều tra có thể không biết:

- Không tìm thấy order?
- Order không có customer ID?
- Không tìm thấy customer?
- Khách hàng không có display name?

Nếu giao diện chỉ cần hiển thị tên khi có, việc gộp empty có thể chấp nhận. Nhưng nếu cần giải thích cho người dùng hoặc vận hành, **một Optional duy nhất đã làm mất thông tin nguyên nhân**.

Cần chọn một trong các phương án:

1. Giữ `Optional` nếu vắng mặt được coi như một kết quả duy nhất và không cần phân biệt.
2. Dùng một kiểu kết quả miền có các nhánh lỗi/tình trạng cụ thể.
3. Tách các bước và ghi nhận diagnostic **tại boundary** theo một chính sách an toàn, không giấu logger trong mọi hàm thuần.

### 15.1. Tên trung gian giúp đặt breakpoint đúng chỗ

Thay vì một biểu thức dài:

```java
return fetch(input)
        .thenCompose(this::validateAsync)
        .thenApply(this::normalize)
        .thenCompose(this::persistAsync)
        .exceptionally(this::fallback);
```

hãy cân nhắc:

```java
CompletableFuture<RawOrder> fetched = fetch(input);

CompletableFuture<ValidatedOrder> validated =
        fetched.thenCompose(this::validateAsync);

CompletableFuture<NormalizedOrder> normalized =
        validated.thenApply(this::normalize);

CompletableFuture<SavedOrder> saved =
        normalized.thenCompose(this::persistAsync);

return saved.exceptionally(this::recoverKnownFailure);
```

Đây là đoạn phác họa với các kiểu/hàm do ứng dụng định nghĩa. Nó dài hơn, nhưng tạo **điểm quan sát có tên** và cho phép đặt breakpoint hoặc gắn contextual diagnostics tại những ranh giới quan trọng.

Điểm nguy hiểm vẫn còn nếu `recoverKnownFailure` **nuốt mọi lỗi**; chia dòng không tự làm chính sách lỗi đúng. Tên khiến mục đích dễ kiểm tra hơn, nhưng code review vẫn phải xác minh hành vi.

## 16. Ví dụ trước refactor: đúng toán tử, khó đọc hợp đồng

Giả sử cần báo giá một giỏ. Những dữ liệu có khả năng:

- Có nhiều dòng yêu cầu: `sku`, `quantity`.
- Mỗi SKU được tra giá ở catalog.
- SKU không tồn tại là lỗi nghiệp vụ cần chỉ rõ mã nào.
- Tràn số tiền là lỗi tính toán cần phân biệt.
- Catalog có thể gặp lỗi I/O; không nên đổi lỗi hạ tầng thành “không có SKU”.

Một thiết kế quá chú trọng pipeline có thể xuất hiện:

```java
// Phác họa minh họa mùi thiết kế: không phải chương trình độc lập.
Optional<Long> total = requestedLines.stream()
        .map(line -> catalog.findUnitPriceVnd(line.sku())
                .stream()
                .mapToObj(price -> price * line.quantity())
                .findFirst())
        .flatMap(Optional::stream)
        .reduce(Long::sum);
```

Các vấn đề đáng chú ý:

1. `map` tạo các Optional trung gian, rồi `flatMap(Optional::stream)` bỏ dòng SKU không có giá — **biến dữ liệu thiếu thành bỏ qua âm thầm**.
2. `price * quantity` có thể **tràn `long` âm thầm**.
3. `reduce(Long::sum)` trả `Optional<Long>` dù nghiệp vụ có thể cần phân biệt **giỏ rỗng** với tổng bằng `0`.
4. Không còn biết SKU nào thiếu sau khi flatten.
5. Chưa rõ lỗi hạ tầng được xử lý ở đâu.
6. Pipeline trông ngắn nhưng khó giải thích chính xác kết quả sai.

Ở đây **không phải Stream API sai**. Vấn đề là ứng dụng đang dùng các toán tử như `flatMap` để **làm mất trạng thái lỗi mà hợp đồng cần giữ**.

Một thiết kế dễ đọc hơn sẽ:

- Kiểm tra input tại kiểu giá trị.
- Lấy giá ở adapter và **dừng bằng trạng thái lỗi có tên** nếu SKU không tồn tại.
- Chuyển các dòng hợp lệ thành `PricedLine` bất biến.
- Gọi một hàm thuần để tính tổng với phép toán chống tràn.
- Trả một kiểu kết quả cho các nhánh nghiệp vụ và để lỗi I/O không dự kiến được xử lý ở boundary tương ứng.

## 17. Ví dụ Java 17 chạy độc lập: refactor theo ý nghĩa nghiệp vụ

Lưu mã sau thành `ReadableQuotePipelineDemo.java`, chạy với Java 17. Nó dùng **ít lớp bọc hơn trên đường xử lý chính**, nhưng vẫn giữ sự phân biệt giữa **giỏ hợp lệ**, **SKU không tồn tại**, **tràn số** và **lỗi bất thường từ catalog**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.OptionalLong;

public final class ReadableQuotePipelineDemo {

    private ReadableQuotePipelineDemo() {}

    // DTO miền: một dòng hàng hợp lệ.
    public record RequestedLine(String sku, int quantity) {
        public RequestedLine {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid requested line"
                );
            }
        }
    }

    // Giá đã tra cứu từ nguồn có thẩm quyền.
    public record PricedLine(
            String sku,
            long unitPriceVnd,
            int quantity
    ) {
        public PricedLine {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() ||
                    unitPriceVnd < 0L ||
                    quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid priced line"
                );
            }
        }
    }

    public record ShippingPolicy(
            long freeShippingFromVnd,
            long standardFeeVnd
    ) {
        public ShippingPolicy {
            if (freeShippingFromVnd < 0L ||
                    standardFeeVnd < 0L) {
                throw new IllegalArgumentException(
                        "Invalid shipping policy"
                );
            }
        }
    }

    public record Quote(
            long subtotalVnd,
            long shippingFeeVnd,
            long totalVnd
    ) {}

    public enum RejectionCode {
        EMPTY_BASKET,
        UNKNOWN_SKU,
        AMOUNT_OVERFLOW
    }

    // Chỉ mô hình hóa kết quả nghiệp vụ dự kiến.
    public sealed interface QuoteOutcome
            permits QuoteReady, QuoteRejected {}

    public record QuoteReady(Quote quote)
            implements QuoteOutcome {
        public QuoteReady {
            Objects.requireNonNull(quote, "quote");
        }
    }

    public record QuoteRejected(
            RejectionCode code,
            String detail
    ) implements QuoteOutcome {
        public QuoteRejected {
            Objects.requireNonNull(code, "code");
            Objects.requireNonNull(detail, "detail");
        }
    }

    // Port: không buộc domain vào database/HTTP.
    public interface PriceCatalog {
        OptionalLong findUnitPriceVnd(String sku);
    }

    public static final class FixedPriceCatalog
            implements PriceCatalog {

        private final Map<String, Long> prices = Map.of(
                "BOOK", 100_000L,
                "PEN", 40_000L
        );

        @Override
        public OptionalLong findUnitPriceVnd(String sku) {
            Long price = prices.get(sku);

            return price == null
                    ? OptionalLong.empty()
                    : OptionalLong.of(price);
        }
    }

    // Pure core: chỉ tính với những dòng đã có giá.
    public static Quote calculateQuote(
            List<PricedLine> input,
            ShippingPolicy policy
    ) {
        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(policy, "policy");

        List<PricedLine> lines = List.copyOf(input);

        if (lines.isEmpty()) {
            throw new IllegalArgumentException(
                    "Priced lines must not be empty"
            );
        }

        long subtotal = lines.stream()
                .mapToLong(line -> Math.multiplyExact(
                        line.unitPriceVnd(),
                        (long) line.quantity()
                ))
                .reduce(0L, Math::addExact);

        long fee = subtotal >= policy.freeShippingFromVnd()
                ? 0L
                : policy.standardFeeVnd();

        return new Quote(
                subtotal,
                fee,
                Math.addExact(subtotal, fee)
        );
    }

    // Application shell: điều phối I/O và phân loại lỗi.
    public static QuoteOutcome quoteRequestedBasket(
            List<RequestedLine> requested,
            PriceCatalog catalog,
            ShippingPolicy policy
    ) {
        Objects.requireNonNull(requested, "requested");
        Objects.requireNonNull(catalog, "catalog");
        Objects.requireNonNull(policy, "policy");

        List<RequestedLine> lines = List.copyOf(requested);

        if (lines.isEmpty()) {
            return new QuoteRejected(
                    RejectionCode.EMPTY_BASKET,
                    "Basket contains no lines"
            );
        }

        List<PricedLine> priced = new ArrayList<>();

        for (RequestedLine line : lines) {
            OptionalLong unitPrice =
                    catalog.findUnitPriceVnd(line.sku());

            if (unitPrice.isEmpty()) {
                return new QuoteRejected(
                        RejectionCode.UNKNOWN_SKU,
                        line.sku()
                );
            }

            priced.add(new PricedLine(
                    line.sku(),
                    unitPrice.getAsLong(),
                    line.quantity()
            ));
        }

        try {
            return new QuoteReady(
                    calculateQuote(List.copyOf(priced), policy)
            );
        } catch (ArithmeticException overflow) {
            return new QuoteRejected(
                    RejectionCode.AMOUNT_OVERFLOW,
                    "Total exceeds long range"
            );
        }
    }

    public static void main(String[] args) {
        PriceCatalog catalog = new FixedPriceCatalog();

        ShippingPolicy policy =
                new ShippingPolicy(300_000L, 20_000L);

        QuoteOutcome success = quoteRequestedBasket(
                List.of(
                        new RequestedLine("BOOK", 2),
                        new RequestedLine("PEN", 1)
                ),
                catalog,
                policy
        );

        System.out.println(success);
        // QuoteReady[quote=Quote[subtotalVnd=240000,
        // shippingFeeVnd=20000, totalVnd=260000]]

        QuoteOutcome missing = quoteRequestedBasket(
                List.of(new RequestedLine("UNKNOWN", 1)),
                catalog,
                policy
        );

        System.out.println(missing);
        // QuoteRejected[code=UNKNOWN_SKU, detail=UNKNOWN]

        QuoteOutcome empty = quoteRequestedBasket(
                List.of(), catalog, policy
        );

        System.out.println(empty);
        // QuoteRejected[code=EMPTY_BASKET,
        // detail=Basket contains no lines]
    }
}
```

### 17.1. Vì sao ví dụ dễ đọc hơn?

| Trước | Sau |
| --- | --- |
| Mất SKU thiếu sau `flatMap(Optional::stream)` | `QuoteRejected(UNKNOWN_SKU, sku)` giữ nguyên nguyên nhân |
| `Optional<Long>` vừa đại diện “giỏ rỗng” vừa “có tổng” | `QuoteOutcome` nêu rõ các trạng thái nghiệp vụ |
| Nhân/cộng có thể overflow âm thầm | `Math.multiplyExact`/`Math.addExact` và lỗi `AMOUNT_OVERFLOW` |
| Pipeline dồn I/O vào mapper | Vòng lặp tại shell chỉ rõ điểm tra catalog |
| Tên tổng quát `process`/`result` | `quoteRequestedBasket` và `calculateQuote` |
| Logic phụ thuộc catalog | Pure core chỉ nhận `PricedLine` và `ShippingPolicy` |

**Vòng lặp không làm chương trình kém “functional”.** Nó nằm ở shell thực hiện I/O và thu thập dữ liệu, còn phép tính ở core vẫn có đầu vào/đầu ra bất biến và có thể kiểm thử như một hàm thuần. Mục đích của phong cách hàm là **kiểm soát hiệu ứng và dễ suy luận**, không phải cấm `for`.

### 17.2. Phân biệt lỗi nghiệp vụ và lỗi hạ tầng

`PriceCatalog` trong ví dụ dùng `OptionalLong.empty()` cho **SKU không tồn tại**. Nếu một implementation thật ném ngoại lệ vì mất kết nối DB, `quoteRequestedBasket` **không bắt mọi ngoại lệ rồi biến thành `UNKNOWN_SKU`**.

Điều đó có chủ đích:

- `UNKNOWN_SKU` là kết quả nghiệp vụ dự kiến.
- `AMOUNT_OVERFLOW` là lỗi tính giá không thể biểu diễn trong `long` theo hợp đồng hiện tại.
- Lỗi kết nối, xác thực hoặc transaction không nên bị che thành “SKU không tồn tại”.

Ứng dụng thực tế có thể bọc lỗi hạ tầng vào `Result` hoặc một trạng thái vận hành riêng. Ranh giới HTTP/UI phải phân loại thêm, không trả trực tiếp mọi thông tin lỗi nội bộ cho người dùng.

### 17.3. Một số đánh đổi vẫn tồn tại

Ví dụ không xử lý giá thay đổi giữa các lần tra catalog, nguyên tắc khóa giá, thuế, chiết khấu hay đồng tiền nhiều loại. Nó giả định giá được lấy từ nguồn có thẩm quyền và chính sách vận chuyển được chốt trước khi tính.

Nếu tổng số dòng rất lớn, cần xem việc `List.copyOf` và tạo danh sách `PricedLine` có đáp ứng ngân sách bộ nhớ không. **Dễ đọc** không tự động đồng nghĩa **tối ưu hiệu năng**; mục tiêu là làm rõ nơi đo và nơi thay đổi thuật toán.

## 18. Khi nào nên giữ Stream và khi nào dùng vòng lặp?

| Tình huống | Cách trình bày thường rõ |
| --- | --- |
| Lọc/map dữ liệu độc lập, hàm thuần, lỗi không phải vấn đề chính | Stream pipeline ngắn |
| Cần trả lỗi cụ thể tại phần tử đầu tiên không hợp lệ | Vòng lặp hoặc một collector/Result có hợp đồng rõ |
| Muốn tính nhiều aggregation trên cùng dữ liệu | Snapshot rồi nhiều phép tính hoặc collector phù hợp |
| Bước có I/O, retry, timeout, transaction | Application service/adapter có tên và quyền sở hữu rõ |
| Cần dừng sớm có lý do nghiệp vụ | Vòng lặp hoặc API short-circuit thể hiện được lý do |
| Pipeline có 6–8 bước và khó quan sát | Chia thành các bước miền có tên, không nhất thiết chia mỗi `map` thành method |
| Pipeline có `Stream<Stream<T>>` vì map trả Stream | Cân nhắc `flatMap` nếu ranh giới nhóm không cần giữ |
| Dữ liệu rất lớn hoặc nguồn gắn tài nguyên | Xem lifecycle, laziness, memory và thứ tự trước khi quyết định |

Đây là **heuristic**, không phải bảng bắt buộc. Một collector tích lũy lỗi rõ ràng có thể phù hợp hơn vòng lặp nếu thư viện dự án cung cấp một kiểu `Validation` có quy tắc đã thống nhất. Ngược lại, một vòng lặp dài chứa nhiều logic nghiệp vụ lẫn I/O cũng cần được tách.

## 19. Gỡ lỗi theo dòng dữ liệu và dòng hiệu ứng

Một workflow dễ debug phải cho phép trả lời hai đường đi khác nhau:

1. **Dòng dữ liệu:** Giá trị nào từ đâu đến, biến đổi thành gì?
2. **Dòng hiệu ứng:** Khi nào truy vấn, ghi, log, retry, timeout hoặc gửi sự kiện?

```mermaid
flowchart TD
    A["Request lines"] --> B["Catalog lookup (I/O)"]
    B --> C{"SKU có giá?"}
    C -->|Không| D["QuoteRejected: UNKNOWN_SKU"]
    C -->|Có| E["PricedLine bất biến"]
    E --> F["calculateQuote: pure core"]
    F --> G{"Số học hợp lệ?"}
    G -->|Không| H["QuoteRejected: AMOUNT_OVERFLOW"]
    G -->|Có| I["QuoteReady"]
    B -. "Lỗi hạ tầng" .-> J["Ranh giới xử lý lỗi hệ thống"]
```

Sơ đồ này có nhiều node hơn một pipeline một dòng, nhưng mỗi node diễn đạt một **quyết định hoặc ranh giới có thể giải thích**.

### 19.1. Đặt breakpoint theo trách nhiệm

Trong ví dụ báo giá:

- **`quoteRequestedBasket`**: kiểm tra nguồn SKU và nhánh lỗi.
- **`calculateQuote`**: kiểm tra phép tính tiền.
- **Controller/adapter** ở ứng dụng thật: kiểm tra mapping JSON và response.
- **PriceCatalog** thực tế: kiểm tra query/timeout/cache.

Nếu tất cả trách nhiệm nằm trong một lambda dài, breakpoint có thể khó hiểu vì lời gọi hoãn thực thi hoặc chạy trong thread khác.

### 19.2. Đặt log tại ranh giới, không biến lõi thành hiệu ứng

Hãy giữ:

```java
Quote quote = calculateQuote(pricedLines, policy);
```

và log từ shell khi cần:

```java
logger.info("Quote computed for request {}", requestId);
```

Đây là ví dụ cấu trúc với `logger`/`requestId` do ứng dụng định nghĩa. Không nên đưa `logger` vào `calculateQuote` chỉ để gỡ lỗi vì sẽ làm mọi phép tính trong unit test/batch cùng gây hiệu ứng.

Khi log lỗi thực tế:

- Ưu tiên **mã lỗi, correlation ID, tên bước và thông tin đã được ẩn danh**.
- Tránh ghi thẳng dữ liệu nhạy cảm, token, email hoặc toàn bộ payload không cần thiết.
- Không phụ thuộc duy nhất vào thứ tự log từ parallel Stream/async callbacks.
- Không coi logging là cơ chế quản lý transaction hoặc retry.

## 20. Kiểm thử bảo vệ ngữ nghĩa trước refactor

Trước khi xóa wrapper hoặc đổi `map` thành `flatMap`, cần xác định **cái gì phải giữ nguyên**.

Với use case báo giá, các trường hợp tối thiểu:

| Trường hợp | Kết quả mong đợi | Lý do |
| --- | --- | --- |
| Hai dòng hợp lệ, tổng 240.000 | `QuoteReady(total=260.000)` | Phí 20.000 vì chưa đạt ngưỡng |
| Tổng đúng 300.000 | Phí 0 | Kiểm tra `>=` thay vì `>` |
| Giỏ rỗng | `EMPTY_BASKET` | Không biến thành tổng bằng 0 |
| SKU không tồn tại | `UNKNOWN_SKU` và mã SKU | Không im lặng loại bỏ |
| Giá lớn tràn khi nhân | `AMOUNT_OVERFLOW` | Không wrap số |
| Catalog ném lỗi I/O | Lỗi hạ tầng tiếp tục lan truyền/chuyển ở boundary | Không che thành UNKNOWN_SKU |
| Đảo thứ tự dòng hợp lệ | Tổng không đổi | Pure subtotal không phụ thuộc thứ tự |
| Nguồn được sửa sau khi tạo snapshot | Giá trị đã chốt không bị đổi | Kiểm tra quyền sở hữu dữ liệu |

Một refactor “đẹp hơn” nhưng làm mất nhánh `UNKNOWN_SKU` là **regression**, dù code ngắn đi đáng kể.

### 20.1. JUnit 5 cho phiên bản đọc được

Giả sử `ReadableQuotePipelineDemo` ở cùng package test:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.OptionalLong;
import org.junit.jupiter.api.Test;

class ReadableQuotePipelineDemoTest {

    private static final ReadableQuotePipelineDemo.ShippingPolicy POLICY =
            new ReadableQuotePipelineDemo.ShippingPolicy(
                    300_000L, 20_000L
            );

    @Test
    void returnsQuoteForKnownProducts() {
        var outcome = ReadableQuotePipelineDemo.quoteRequestedBasket(
                List.of(
                        new ReadableQuotePipelineDemo.RequestedLine(
                                "BOOK", 2
                        ),
                        new ReadableQuotePipelineDemo.RequestedLine(
                                "PEN", 1
                        )
                ),
                new ReadableQuotePipelineDemo.FixedPriceCatalog(),
                POLICY
        );

        assertEquals(
                new ReadableQuotePipelineDemo.QuoteReady(
                        new ReadableQuotePipelineDemo.Quote(
                                240_000L, 20_000L, 260_000L
                        )
                ),
                outcome
        );
    }

    @Test
    void preservesUnknownSkuReason() {
        var outcome = ReadableQuotePipelineDemo.quoteRequestedBasket(
                List.of(
                        new ReadableQuotePipelineDemo.RequestedLine(
                                "MISSING", 1
                        )
                ),
                new ReadableQuotePipelineDemo.FixedPriceCatalog(),
                POLICY
        );

        assertEquals(
                new ReadableQuotePipelineDemo.QuoteRejected(
                        ReadableQuotePipelineDemo.RejectionCode.UNKNOWN_SKU,
                        "MISSING"
                ),
                outcome
        );
    }

    @Test
    void rejectsEmptyBasket() {
        var outcome = ReadableQuotePipelineDemo.quoteRequestedBasket(
                List.of(),
                new ReadableQuotePipelineDemo.FixedPriceCatalog(),
                POLICY
        );

        assertEquals(
                ReadableQuotePipelineDemo.RejectionCode.EMPTY_BASKET,
                ((ReadableQuotePipelineDemo.QuoteRejected) outcome)
                        .code()
        );
    }

    @Test
    void detectsLongOverflow() {
        ReadableQuotePipelineDemo.PriceCatalog expensive =
                sku -> OptionalLong.of(Long.MAX_VALUE);

        var outcome = ReadableQuotePipelineDemo.quoteRequestedBasket(
                List.of(
                        new ReadableQuotePipelineDemo.RequestedLine(
                                "BIG", 2
                        )
                ),
                expensive,
                POLICY
        );

        assertEquals(
                ReadableQuotePipelineDemo.RejectionCode.AMOUNT_OVERFLOW,
                ((ReadableQuotePipelineDemo.QuoteRejected) outcome)
                        .code()
        );
    }

    @Test
    void doesNotConflateInfrastructureFailureWithUnknownSku() {
        ReadableQuotePipelineDemo.PriceCatalog unavailable =
                sku -> {
                    throw new IllegalStateException(
                            "Catalog connection unavailable"
                    );
                };

        assertThrows(
                IllegalStateException.class,
                () -> ReadableQuotePipelineDemo.quoteRequestedBasket(
                        List.of(
                                new ReadableQuotePipelineDemo.RequestedLine(
                                        "BOOK", 1
                                )
                        ),
                        unavailable,
                        POLICY
                )
        );
    }
}
```

### 20.2. Điều gì được kiểm tra?

- **Giá trị thành công** không thay đổi.
- **Nguyên nhân từ chối** còn nguyên, không bị flatten nhầm.
- **Tràn số** không âm thầm sinh kết quả sai.
- **Lỗi hệ thống** không bị ngụy trang thành lỗi nghiệp vụ.

Đây là những kiểm tra quan trọng hơn việc “số lượng lớp wrapper giảm từ 3 xuống 1”.

### 20.3. Test không thay thế review abstraction

Một bộ test có thể pass dù tên vẫn mơ hồ hoặc kiến trúc vẫn lồng rất sâu. Đánh giá khả năng đọc còn cần:

- Theo dõi một use case từ entry point đến kết quả.
- Đếm số lần phải nhảy qua các method chỉ để hiểu một quy tắc.
- Hỏi người không viết code giải thích vai trò từng tầng.
- Xác minh mỗi wrapper có tên và hợp đồng nhất quán.
- Kiểm tra nơi chuyển lỗi, null, thời gian chờ và ownership.
- Tìm biến đổi có thể làm mất thông tin.

Đây là đánh giá bằng **lý do kỹ thuật và chi phí bảo trì**, không chỉ bằng độ dài file.

## 21. Quy trình refactor từng bước

### Bước 1 — Viết hợp đồng đầu vào, đầu ra và lỗi

Trước khi đổi cú pháp, trả lời:

- Đầu vào hợp lệ là gì?
- Không tìm thấy khác với lỗi như thế nào?
- Thứ tự phần tử có quan trọng không?
- Tác vụ có lazy/async hoặc cần đóng tài nguyên không?
- Ai sở hữu nguồn dữ liệu, executor, connection?
- Có side effect nào phải giữ nguyên?

Nếu không có hợp đồng, việc flatten wrapper rất dễ phá ngữ nghĩa mà compiler không báo.

### Bước 2 — Vẽ dòng dữ liệu và ranh giới

```text
Raw input
  └─ validate → ValidatedInput
      └─ lookup (I/O) → EnrichedInput / LookupFailure
          └─ calculate (pure) → Value
              └─ persist/return (I/O)
```

Có thể phác trên giấy hoặc trong mô tả PR. Chỉ cần một sơ đồ nhỏ đã giúp lộ tầng trung gian không làm gì.

### Bước 3 — Ghi “lý do tồn tại” của mỗi lớp

Một bảng review:

| Abstraction | Nó bảo vệ gì? | Quyết định |
| --- | --- | --- |
| `ValidatedInput` | Ngăn dữ liệu sai qua domain | Giữ |
| `PriceCatalog` | Che implementation của nguồn giá | Giữ nếu có adapter/I/O |
| `PipelineExecutor<T>` | Chỉ gọi một method khác, không có chính sách | Cân nhắc bỏ |
| `Optional<Optional<T>>` | Không có hai nghĩa vắng mặt độc lập | `flatMap` hoặc kiểu miền |
| `Result<Optional<T>,E>` | Lỗi khác không tìm thấy | Giữ, hoặc chuyển sang kiểu miền có tên |
| `Function<Object,Object>` | Xóa mất kiểu/ý nghĩa nghiệp vụ | Thay bằng chữ ký chuyên biệt |

Không “refactor theo phong trào”; ghi lý do giữ/xóa để người review có thể phản biện.

### Bước 4 — Đặt tên theo ngữ nghĩa trước khi đổi thuật toán

Nhiều khi việc đổi `process` thành `priceRequestedLines` và `normalize` thành `normalizeSkuCode` đã cải thiện khả năng đọc mạnh mà không cần thay cơ chế thực thi.

### Bước 5 — Giảm độ lồng một cách có kiểm soát

- `Optional<Optional<T>>` do mapper trả Optional: cân nhắc `flatMap`.
- `Stream<Stream<T>>` do mapper trả Stream: cân nhắc `flatMap` **nếu** không cần giữ ranh giới nhóm.
- `CompletableFuture<CompletableFuture<T>>`: dùng `thenCompose` khi muốn một future đầu ra.
- Nhiều trạng thái khác nghĩa: cân nhắc sealed hierarchy mang tên miền.

### Bước 6 — Tách phép tính thuần khỏi orchestration

Đưa logic giá/trạng thái nghiệp vụ vào hàm nhận dữ liệu bất biến; để truy vấn, retry, log và transaction tại shell/adapter.

Đừng biến một method trả `CompletableFuture` thành một method gọi `join()` chỉ để **chữ ký trông đơn giản**: đó là biến bất đồng bộ thành blocking và có thể gây tắc nghẽn.

### Bước 7 — So sánh hành vi, không chỉ so sánh số dòng

Chạy test các trường hợp thành công, thiếu, lỗi, overflow và thứ tự. Nếu có async/I/O, kiểm tra timeout, cancel và cleanup theo hợp đồng.

Đánh giá thành công khi **người đọc giải thích được đường dữ liệu và đường lỗi nhanh hơn** mà chức năng vẫn đúng, không phải khi PR xóa được nhiều dòng nhất.

## 22. Khi nào KHÔNG nên đơn giản hóa thêm?

Có những trường hợp giữ abstraction là lựa chọn đúng.

### 22.1. Một lớp bảo vệ bất biến thật

```java
record NonBlankSku(String value) {
    NonBlankSku {
        java.util.Objects.requireNonNull(value);
        if (value.isBlank()) {
            throw new IllegalArgumentException("Blank SKU");
        }
    }
}
```

Dù là một record chỉ bọc `String`, nó **đặt tên và bảo vệ bất biến**. Xóa để truyền `String` khắp hệ thống có thể khiến lỗi quay lại.

### 22.2. Port là ranh giới thay đổi thực tế

```java
interface PriceCatalog {
    OptionalLong findUnitPriceVnd(String sku);
}
```

Port có thể giúp thay nguồn giá, kiểm thử bằng fake và giữ I/O ngoài pure core. Đừng xóa chỉ vì hiện mới có một adapter nếu việc phân tách dependency là chủ đích rõ ràng.

### 22.3. Nhiều lớp ngữ cảnh giữ nhiều loại thông tin

`CompletableFuture<Optional<Customer>>` không phải thừa nếu cả bất đồng bộ và không tìm thấy đều quan trọng.

`Result<Optional<Customer>,LookupFailure>` không phải thừa nếu “không tìm thấy” khác “bị từ chối”. Tuy nhiên, cần **tài liệu về nhánh lỗi** hoặc một kiểu miền có tên nếu cấu trúc tổng quát gây khó đọc.

### 22.4. Lớp adapter chuyển ngữ nghĩa giữa hai hệ thống

Một adapter có thể chuyển `null` của API cũ thành `Optional.empty()` và ánh xạ ngoại lệ đúng chính sách. Nó tạo **ranh giới an toàn**, không phải lớp bọc vô nghĩa.

### 22.5. Hàm bậc cao diễn đạt một policy lặp lại

Nếu nhiều use case cần cùng retry policy, validation accumulation hoặc phép giảm kết hợp, một abstraction chuyên biệt có thể tránh trùng lặp **hợp đồng**. Nhưng phải tách các phép tính thuần khỏi hiệu ứng và xử lý lỗi/cancellation tương ứng; không để một tên `execute` nuốt toàn bộ ngữ nghĩa.

## 23. Checklist review khả năng đọc và gỡ lỗi

Trước khi chấp nhận một pipeline có nhiều lớp, hãy kiểm tra:

- [ ] Người đọc biết **kiểu dữ liệu chính** ở mỗi bước.
- [ ] Mỗi method/abstraction có **lý do tồn tại có thể giải thích**.
- [ ] Tên method nói rõ **hành động, nhánh thiếu và khả năng có hiệu ứng**.
- [ ] `map`, `flatMap` và `thenCompose` được chọn theo kiểu mapper.
- [ ] Không flatten `Optional`/`Result` làm mất một nguyên nhân nghiệp vụ cần giữ.
- [ ] Không che lỗi hạ tầng thành `Optional.empty()` hoặc “success”.
- [ ] Tác dụng phụ được quản lý ở boundary; pure core không âm thầm ghi I/O.
- [ ] Stream có terminal, encounter order và quyền sở hữu tài nguyên rõ.
- [ ] Async workflow có người quản lý timeout, cancel và executor.
- [ ] Các kiểu bất biến không giữ alias mutable nguy hiểm.
- [ ] Có test cho thành công, nhánh thiếu, lỗi, biên và overflow.
- [ ] Refactor không thay đổi hành vi quan sát được chỉ để giảm số dòng.
- [ ] Có thể đặt breakpoint ở một bước có tên và biết dữ liệu gì cần quan sát.
- [ ] Không cần mở năm lớp chỉ để tìm một phép cộng hoặc so sánh đơn giản.

Checklist là công cụ review, **không phải luật đếm điểm**. Một dự án có lý do mạnh để giữ nhiều lớp vẫn có thể dễ bảo trì khi từng lớp rõ nghĩa.

## 24. Những nhầm lẫn thường gặp

**“Nhiều abstraction chứng tỏ kiến trúc tốt.”** Không. Abstraction tốt phải giảm độ phức tạp ở một ranh giới, không chỉ đẩy nó sang nhiều file.

**“Ít dòng code thì dễ đọc.”** Không nhất thiết. Một pipeline một dòng có thể giấu nhiều callback, hiệu ứng và nhánh lỗi.

**“Có nested Optional là luôn sai.”** Không. Có thể cần phân biệt nhiều trạng thái; vấn đề là có nên dùng kiểu miền có tên thay cho hai tầng Optional hay không.

**“Có thể thay `List<Optional<T>>` bằng `List<T>` mà không ảnh hưởng.”** Chỉ khi việc bỏ vị trí thiếu được nghiệp vụ cho phép.

**“`Optional<List<T>>` và `List<Optional<T>>` giống nhau.”** Không. Một kiểu mô hình hóa sự hiện diện của cả danh sách, kiểu kia mô hình hóa sự hiện diện của từng phần tử.

**“Thay `map` bằng `flatMap` luôn làm code tốt hơn.”** Không. Phải căn cứ vào kiểu hàm, và xem việc flatten có làm mất ranh giới nhóm/trạng thái không.

**“`thenCompose` giúp tự hủy mọi tác vụ upstream.”** Không. Hợp thành future không tự giải quyết tài nguyên hay cancellation.

**“Bắt mọi exception rồi trả empty giúp pipeline sạch.”** Không. Nó có thể xóa phân biệt quan trọng giữa không tìm thấy và lỗi hệ thống.

**“Một sealed interface luôn đẹp hơn nested generic.”** Không. Nó có chi phí số kiểu; chỉ đáng khi có trạng thái miền cần đặt tên.

**“Không nên dùng vòng lặp vì dự án theo FP.”** Không. Vòng lặp tại shell hoặc mutation cục bộ có thể dễ hiểu hơn và vẫn giữ lõi nghiệp vụ thuần.

**“Logger trong `map` là cách chắc chắn xem mọi phần tử.”** Không. Stream lazy và có tối ưu hóa; phải hiểu terminal operation.

**“Tên `process` là đủ nếu class tên `Processor`.”** Không. Trong use case thực, người đọc vẫn cần biết **xử lý gì** và có hiệu ứng nào.

**“Đặt tên dài nhất có thể là tốt nhất.”** Không. Tên nên đủ phân biệt ý nghĩa trong phạm vi, tránh thừa lặp với kiểu/class.

**“Tách mỗi dòng thành method là tăng khả năng tái sử dụng.”** Không. Những method không có khái niệm riêng có thể chỉ gây nhảy qua file.

**“Viết code generic giúp tái sử dụng tự động.”** Không. Abstraction quá chung có thể xóa mất các đơn vị, lỗi và bất biến nghiệp vụ.

**“Test pass chứng minh abstraction dễ bảo trì.”** Không. Test xác nhận hợp đồng đã kiểm tra; khả năng đọc còn đòi hỏi đánh giá bằng người đọc và đường truy vết thực.

**“Refactor đúng là xóa nhiều lớp nhất có thể.”** Không. Đúng hơn là **giữ các khác biệt có ý nghĩa và loại các tầng không phục vụ mục đích**.

## 25. Bài tập vận dụng

### Bài 1 — Phân biệt lớp bọc có nghĩa và lớp bọc thừa

Cho ba chữ ký:

```java
Optional<Optional<String>> a(String id);
Optional<List<String>> b(String id);
List<Optional<String>> c(List<String> ids);
```

Hãy đề xuất ít nhất một hợp đồng hợp lệ cho từng chữ ký. Với `a`, khi nào nên đổi sang `flatMap`, khi nào nên tạo sealed interface mô hình hóa ba trạng thái?

### Bài 2 — Dự đoán kiểu sau map/flatMap

```java
Optional<String> id = Optional.of("C1");

Optional<Optional<Integer>> nested =
        id.map(code -> Optional.of(code.length()));

Optional<Integer> flat =
        id.flatMap(code -> Optional.of(code.length()));
```

Hãy giải thích vì sao có hai mức ở `nested` nhưng chỉ một mức ở `flat`. Nếu mapper trả `null` thay vì `Optional.empty()` thì `map` và `flatMap` khác nhau ra sao?

### Bài 3 — Dữ liệu bị mất do flatten

Một batch tra cứu ba ID trả danh sách ba `Optional<Customer>` theo đúng vị trí. Nếu `flatMap(Optional::stream)` thành `List<Customer>`, bên gọi mất thông tin nào? Hãy thiết kế `LookupItem(requestedId, outcome)` để bảo toàn tương quan.

### Bài 4 — Stream<Stream<T>>

Cho `List<List<Integer>>` gồm ba nhóm dữ liệu. Hãy viết:

1. Pipeline trả `Stream<Stream<Integer>>`.
2. Pipeline trả `List<Integer>` bằng `flatMap`.
3. Một tình huống nghiệp vụ khiến **không được flatten** vì cần biết phần tử thuộc nhóm nào.

### Bài 5 — Future lồng và lỗi

Một method `loadProfileAsync` trả `CompletableFuture<Profile>`. Tại sao `future.thenApply(this::loadProfileAsync)` tạo future lồng? Viết lại bằng `thenCompose`. Nêu ít nhất hai điều **không được** suy ra về timeout/cancellation khi chữ ký đã gọn hơn.

### Bài 6 — Đặt tên thay vì process

Cho:

```java
Object process(Object data);
void handle(Object event);
boolean check(Order order);
```

Đặt lại tên và kiểu cho ba nghiệp vụ cụ thể: tính báo giá, ghi sự kiện audit, kiểm tra đủ điều kiện miễn phí ship. Giải thích vì sao không thể đặt tên tốt khi chưa biết **hợp đồng và hiệu ứng thực**.

### Bài 7 — Nguyên nhân lỗi bị gộp

Một pipeline `findOrder(id).flatMap(this::findCustomer).map(this::displayName)` trả `Optional.empty()`. Hãy liệt kê ba nguyên nhân có thể xảy ra. Đề xuất kiểu kết quả miền nếu yêu cầu giao diện phải hiển thị thông báo khác nhau cho từng nguyên nhân.

### Bài 8 — Refactor code báo giá

Dựa trên `ReadableQuotePipelineDemo`, hãy viết lại phiên bản dùng `Stream` nhưng **không được bỏ qua SKU thiếu**. Nếu chọn `Result` để tích lũy lỗi, hãy mô tả rõ kiểu `Result` tự định nghĩa hoặc thư viện sử dụng; không giả định JDK có `Result` generic.

### Bài 9 — Kiểm thử chống mất thông tin

Viết JUnit 5 test cho:

- Giỏ rỗng trả `EMPTY_BASKET`.
- SKU không tồn tại trả `UNKNOWN_SKU` và đúng SKU.
- Tràn số trả `AMOUNT_OVERFLOW`.
- Lỗi catalog không đổi thành `UNKNOWN_SKU`.

Giải thích vì sao các test ấy quan trọng khi refactor một pipeline flatten.

### Bài 10 — Mô hình hóa ba trạng thái

Một cấu hình người dùng có ba trường hợp: chưa tạo, đã tạo nhưng cố ý xóa giá trị, đã tạo với giá trị. So sánh:

```java
Optional<Optional<String>>
```

với một `sealed interface` có ba record. Cách nào dễ đọc hơn khi API có nhiều nơi xử lý? Cách nào ít phải tạo kiểu hơn? Nêu tiêu chí lựa chọn.

### Bài 11 — Tránh generic hóa sớm

Dự án có duy nhất một hàm tính phí vận chuyển nhưng một developer tạo `Pipeline<A,B,C,D>` với bốn type parameters và ba adapter chỉ chuyển tiếp. Hãy đề xuất chữ ký miền trực tiếp; chỉ ra điều kiện thực tế nào đủ để giữ generic abstraction.

### Bài 12 — Gỡ lỗi Stream lazy

Một pipeline có `peek(System.out::println).count()`. Vì sao không thể kết luận “không có log nghĩa là không có phần tử”? Hãy đề xuất cách kiểm tra đúng số phần tử và cách đặt diagnostic không phụ thuộc `peek` để thực hiện tác dụng phụ nghiệp vụ.

### Bài 13 — Currying có lợi ở đâu?

So sánh:

```java
Quote quote(Basket basket, ShippingPolicy policy);
```

và:

```java
Function<Basket, Quote> withPolicy(ShippingPolicy policy);
```

Khi nào việc cấu hình một policy rồi xử lý hàng trăm giỏ giúp `withPolicy` có ý nghĩa? Khi nào dạng hai tham số dễ đọc hơn?

### Bài 14 — Bảo toàn hiệu ứng khi refactor

Một service gửi email sau khi tính báo giá. Một refactor chuyển việc gửi email vào `Stream.map`, rồi thay terminal `toList` bằng `count`. Hãy phân tích vì sao số email có thể thay đổi hoặc mất, và đề xuất tổ chức **pure core + shell** với bước gửi thông báo có chủ đích.

### Bài 15 — Đánh giá thay đổi bằng người đọc

Chọn một method dài trong dự án (không cần sửa dự án thật trong bài tập). Viết mô tả “trước” và “sau” gồm:

1. Tên method và kiểu đầu vào/đầu ra.
2. Những abstraction nó đi qua.
3. Các nhánh lỗi/thiếu dữ liệu.
4. Những hiệu ứng và tài nguyên.
5. Số bước cần theo dấu để trả lời “vì sao kết quả này xuất hiện?”.
6. Bộ test bảo vệ trước khi refactor.

Không chỉ đếm dòng. Hãy giải thích **người bảo trì hiểu được điều gì nhanh hơn** sau thay đổi.

### Câu hỏi tự kiểm tra

**Khi thấy `CompletableFuture<Result<Optional<T>, E>>`, có nên luôn bỏ bớt các wrapper để code ngắn hơn không?**

**Không.** Mỗi lớp có thể biểu diễn một khía cạnh độc lập: kết quả đến sau, lỗi được mô hình hóa và dữ liệu có thể vắng mặt. Cần phân tích hợp đồng trước. Nếu nhiều nhánh có ý nghĩa miền riêng, có thể dùng một kiểu kết quả có tên để dễ đọc; nếu các lớp thật sự dư thừa, mới flatten bằng phép toán đúng. **Đơn giản hóa chỉ tốt khi không làm mất thông tin hoặc che đi hiệu ứng quan trọng.**

## 26. Tổng kết

**Trừu tượng hóa tốt làm giảm lượng kiến thức phải giữ trong đầu; trừu tượng hóa quá mức làm điều ngược lại.** Trong lập trình hàm, `map`, `flatMap`, `thenCompose`, higher-order function và các kiểu như `Optional`/`Stream`/`CompletableFuture` đều là công cụ có ích. Chúng chỉ trở nên khó bảo trì khi được lồng ghép mà không xác định rõ **ngữ nghĩa của từng lớp, lỗi nào được giữ, dữ liệu nào bị bỏ và hiệu ứng xảy ra ở đâu**.

Khi code khó gỡ lỗi, hãy bắt đầu bằng ba câu hỏi:

1. **Tầng abstraction này bảo vệ điều gì?** Nếu không có biến thể, bất biến, trách nhiệm hoặc hợp đồng nào, hãy cân nhắc bỏ.
2. **Lớp bọc này đang mang thông tin gì?** Đừng flatten nếu nó phân biệt những trạng thái nghiệp vụ quan trọng; hãy đặt tên cho trạng thái nếu cấu trúc generic quá khó hiểu.
3. **Tên gọi có giúp theo dấu dòng dữ liệu và dòng hiệu ứng không?** Đổi `process`/`handle` thành tên gắn với nghiệp vụ, chia pipeline thành các bước đủ nghĩa và giữ phép tính thuần ở core.

Đích đến không phải là code ngắn nhất hay nhiều abstraction nhất. Đích đến là **một thiết kế mà người mới có thể lần theo kết quả, nêu lý do lỗi, sửa một quy tắc và chứng minh sự thay đổi bằng test mà không phải đoán ý nghĩa của quá nhiều lớp bọc và tên gọi**.
