# Kết hợp Optional với Stream mà không dùng get thiếu kiểm soát

Khi xử lý dữ liệu trong Java, một phép tra cứu có thể tìm được hoặc không tìm được khách hàng; một thuộc tính email có thể có hoặc vắng mặt; một bước chuyển đổi có thể không tạo ra kết quả. `Optional<T>` diễn đạt **khả năng không có giá trị** đó trong kiểu trả về. Trong khi đó, `Stream<T>` diễn đạt **một chuỗi giá trị có thể biến đổi, lọc và tổng hợp**.

Hai khái niệm kết hợp rất tự nhiên: **một Optional chứa 0 hoặc 1 phần tử; một Stream có thể chứa 0, 1 hoặc nhiều phần tử**. Từ Java 9, `Optional.stream()` cung cấp cầu nối trực tiếp, giúp viết các pipeline như:

```java
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

List<Optional<String>> candidates = List.of(
    Optional.of("An"),
    Optional.empty(),
    Optional.of("Bình")
);

List<String> names = candidates.stream()
    .flatMap(Optional::stream)
    .collect(Collectors.toList());

System.out.println(names); // [An, Bình]
```

Không cần gọi `get()` rồi tự đoán Optional có giá trị hay không. Thay vào đó, các combinator như `map`, `flatMap`, `filter`, `orElseGet` và `orElseThrow` diễn đạt **phải làm gì trong từng trường hợp**.

Bài thuộc chương **Optional** của module **FUNCTIONAL_PROGRAMMING**, với định hướng lập trình hàm: hàm thuần, hợp thành, kiểu dữ liệu bất biến, tác dụng phụ và các đánh đổi thực tế. Trọng tâm không chỉ là cú pháp Stream API, mà là giữ **ý nghĩa của dữ liệu thiếu** khi biến đổi: có lúc nên bỏ phần tử vắng mặt, có lúc phải giữ vị trí, và có lúc thiếu dữ liệu thực chất là một lỗi cần được báo rõ.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích mô hình `Optional<T>` là **0 hoặc 1** giá trị và `Stream<T>` là **0 đến nhiều** phần tử.
2. Sử dụng `Optional.stream()` và `Stream.flatMap(Optional::stream)` để bỏ lớp Optional mà không gọi `get()`.
3. Kết hợp `Stream<T>.map`, `Optional.map` và `Optional.flatMap` theo đúng kiểu đầu vào, đầu ra.
4. Xử lý `Stream.findFirst()`, `findAny()`, `min()`, `max()` và các terminal operation trả Optional một cách an toàn.
5. Phân biệt `orElse`, `orElseGet`, `orElseThrow`, `ifPresent` và `ifPresentOrElse`.
6. Dùng `Stream.ofNullable`, `Optional.ofNullable` và các Optional nguyên thủy theo chính sách `null` rõ ràng.
7. Giải thích vì sao làm phẳng `List<Optional<T>>` đôi khi **làm mất thông tin về vị trí hoặc nguyên nhân thiếu**.
8. Tách trạng thái vắng mặt được mong đợi khỏi lỗi I/O, lỗi dữ liệu và ngoại lệ lập trình.
9. Tránh những tác dụng phụ ẩn trong pipeline hoặc giả định sai về lazy evaluation, thứ tự và song song.
10. Viết và kiểm thử một pipeline từ dữ liệu thư viện có thể `null` đến kết quả miền có kiểu rõ nghĩa.

## 2. Mô hình kiểu: một giá trị tùy chọn là một luồng có 0 hoặc 1 phần tử

Với một giá trị `T`, ta có hai trạng thái:

```java
import java.util.Optional;

Optional<String> present = Optional.of("Java");
Optional<String> absent = Optional.empty();
```

`Optional.of("Java")` chứa một giá trị không null; `Optional.empty()` không chứa giá trị nào. Java không cho Optional có giá trị bên trong là `null`: `Optional.of(null)` ném `NullPointerException`, còn `Optional.ofNullable(null)` tạo Optional rỗng.

Có thể nhìn qua kiểu:

\[
Optional<T> \simeq Empty \mid Present(T)
\]

Còn Stream được xem như một phép tính có thể phát ra dãy giá trị:

\[
Stream<T> \simeq T_1,T_2,\ldots,T_n
\]

Từ Java 9:

\[
Optional<T> \xrightarrow{\text{stream()}} Stream<T>
\]

với hai trường hợp:

- `Optional.empty().stream()` → Stream rỗng.
- `Optional.of(value).stream()` → Stream gồm đúng một phần tử `value`.

```java
import java.util.Optional;

long one = Optional.of("Java").stream().count();
long zero = Optional.<String>empty().stream().count();

System.out.println(one);  // 1
System.out.println(zero); // 0
```

### Cầu nối này có ích ở đâu?

Khi một pipeline có **nhiều giá trị đầu vào** và mỗi giá trị có thể tạo **0 hoặc 1 kết quả hợp lệ**:

```text
Nguồn:       [A, B, C, D]
               |  |  |  |
Optional:    [A', ∅, C', ∅]
               \   |  /
Stream:       [A', C']
```

Chuyển `Optional` thành `Stream` giúp giao cho `flatMap` việc phát ra **không có phần tử** hoặc **một phần tử**, thay vì ép người lập trình tự mở Optional bằng `get()`.

## 3. Vì sao không nên gọi `get()` thiếu kiểm soát?

`Optional.get()` sẽ trả giá trị nếu có, nhưng ném `NoSuchElementException` khi Optional rỗng.

```java
import java.util.Optional;

Optional<String> nickname = Optional.empty();

// Khi thực thi sẽ ném NoSuchElementException:
// String value = nickname.get();
```

Trong code thực tế, lời gọi có thể bị tách xa nơi tạo Optional, nên rất khó xác nhận trường hợp rỗng đã được xử lý hay chưa.

### Kiểm tra `isPresent` rồi `get` có phải luôn sai?

Không: đoạn sau có kiểm tra trước khi lấy giá trị:

```java
Optional<String> maybe = Optional.of("Java");

if (maybe.isPresent()) {
    // String value = maybe.get(); // Có bảo vệ, nhưng nhiều khi không cần.
}
```

Vấn đề là cách viết này dễ bị kéo về kiểu điều khiển thủ công, lặp lại điều kiện và làm mất lợi ích hợp thành. Thường có các API diễn đạt ý định rõ hơn:

| Cần làm | Cách phù hợp |
| --- | --- |
| Biến đổi giá trị nếu tồn tại | `map` |
| Bước tiếp theo cũng trả Optional | `flatMap` |
| Giữ giá trị nếu thỏa điều kiện | `filter` |
| Dùng giá trị mặc định đã có | `orElse` |
| Tính giá trị mặc định khi thật sự cần | `orElseGet` |
| Không có là lỗi của hợp đồng | `orElseThrow` |
| Thực hiện hành động nếu có | `ifPresent` |
| Xử lý cả có và không | `ifPresentOrElse` (Java 9+) |
| Chuyển thành 0/1 phần tử để dùng trong Stream | `stream` (Java 9+) |

**Nguyên tắc:** Thay vì hỏi “làm sao lấy được `T` bất kể hoàn cảnh”, hãy hỏi “**ngữ nghĩa khi vắng mặt là gì?**” rồi chọn phép xử lý tương ứng.

## 4. `Optional.stream()`: chuyển một Optional thành Stream

Ví dụ đơn giản:

```java
import java.util.Optional;
import java.util.stream.Collectors;

Optional<String> code = Optional.of(" fp-01 ");

String normalized = code.stream()
    .map(String::trim)
    .map(String::toUpperCase)
    .collect(Collectors.joining());

System.out.println(normalized); // FP-01
```

Nếu `code` là `Optional.empty()`, `collect(Collectors.joining())` ở pipeline này trả chuỗi rỗng vì Stream không có phần tử. Nhưng **đây là chính sách của collector**, không phải tuyên bố rằng mã bị thiếu và mã rỗng là cùng một trạng thái nghiệp vụ.

Nếu đầu ra thực sự cần giữ thông tin có/không, việc dùng `Optional.map` phù hợp hơn:

```java
Optional<String> normalizedOptional = code
    .map(String::trim)
    .map(String::toUpperCase);
```

### Khi nào dùng `stream`, khi nào dùng `map` trực tiếp?

- Đang có **một Optional** và cần biến đổi thành **một Optional khác** → ưu tiên `Optional.map`/`flatMap`.
- Đang cần đưa một Optional vào **pipeline Stream** → `Optional.stream` hữu ích.
- Đang có **một Stream nhiều phần tử**, mỗi phần tử tạo Optional → `flatMap(Optional::stream)` là cầu nối đặc biệt hiệu quả về mặt biểu đạt.

Không cần chuyển Optional qua Stream rồi quay về Optional nếu không có phép tính nào yêu cầu Stream ở giữa.

## 5. `Stream<Optional<T>>`: làm phẳng bằng `flatMap(Optional::stream)`

Đây là mẫu quan trọng nhất:

```java
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

List<Optional<Integer>> readings = List.of(
    Optional.of(12),
    Optional.empty(),
    Optional.of(8),
    Optional.of(5)
);

int sum = readings.stream()              // Stream<Optional<Integer>>
    .flatMap(Optional::stream)            // Stream<Integer>
    .mapToInt(Integer::intValue)          // IntStream
    .sum();                               // int

System.out.println(sum); // 25
```

Sơ đồ kiểu:

```mermaid
flowchart LR
  A["Stream<Optional<Integer>>"] -->|"flatMap(Optional::stream)"| B["Stream<Integer>"]
  B -->|"mapToInt(Integer::intValue)"| C["IntStream"]
  C -->|"sum()"| D["int"]
```

Tại sao dùng `flatMap` thay cho `map`?

```java
// Vẫn còn lớp lồng:
// Stream<Stream<Integer>> nested =
//     readings.stream().map(Optional::stream);
```

`map(Optional::stream)` tạo **một Stream con cho mỗi Optional**, nên kết quả là `Stream<Stream<Integer>>`. `flatMap` nối các Stream con lại thành `Stream<Integer>`, bỏ qua Stream con rỗng.

### Đếm giá trị hiện có

```java
long presentCount = readings.stream()
    .flatMap(Optional::stream)
    .count();

System.out.println(presentCount); // 3
```

`presentCount` đếm **giá trị có mặt**, không phải số vị trí ban đầu của danh sách (là 4). Sự khác nhau này có thể quan trọng trong báo cáo dữ liệu thiếu.

## 6. Đang có `Stream<T>`: mỗi phần tử được tra cứu thành một Optional

Giả sử ta có các mã người dùng và một hàm tìm email:

```java
import java.util.Map;
import java.util.Optional;

Map<String, String> emails = Map.of(
    "U-01", "an@example.test",
    "U-03", "binh@example.test"
);

static Optional<String> lookupEmail(
        Map<String, String> source,
        String userId) {
    return Optional.ofNullable(source.get(userId));
}
```

`Map.get` trả `null` nếu không có ánh xạ cho khóa (và cũng có thể trả null cho giá trị được lưu là null nếu loại Map cho phép). Ở ví dụ dùng `Map.of`, Map không cho giá trị null, nên `null` nghĩa là thiếu khóa.

Dùng hàm tra cứu trong pipeline:

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> userIds = List.of("U-01", "U-02", "U-03");

List<String> foundEmails = userIds.stream()
    .map(id -> lookupEmail(emails, id))  // Stream<Optional<String>>
    .flatMap(Optional::stream)           // Stream<String>
    .collect(Collectors.toList());

System.out.println(foundEmails);
// [an@example.test, binh@example.test]
```

Không cần:

```java
// Cách vòng vèo:
// .filter(optional -> optional.isPresent())
// .map(optional -> optional.get())
```

Cặp `filter(isPresent)` + `map(get)` có thể tránh lỗi nếu viết đúng, nhưng diễn đạt kém trực tiếp hơn `flatMap(Optional::stream)` và dễ khiến người đọc sử dụng lại `get` ở nơi không còn điều kiện bảo vệ.

### Có thể thay bằng `mapMulti` không?

Từ Java 16, `Stream.mapMulti` cho phép một phần tử đầu vào phát **0 hoặc nhiều** đầu ra mà không cần tạo Stream con cho mỗi phần tử. Ví dụ chuyên biệt `Optional` sẽ được trình bày ở phần hiệu năng. Với Java 9–15, `flatMap(Optional::stream)` là mẫu rõ ràng, phổ biến.

## 7. Java 8: chuyển Optional thành Stream mà không gọi `get`

`Optional.stream()` có từ **Java 9**. Nếu dự án dùng Java 8, có thể xây Stream rỗng hoặc một phần tử qua `map` và `orElseGet`:

```java
import java.util.Optional;
import java.util.stream.Stream;

static <T> Stream<T> optionalToStream(Optional<T> optional) {
    return optional.map(Stream::of).orElseGet(Stream::empty);
}
```

Sử dụng:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<Optional<String>> words = Arrays.asList(
    Optional.of("Java"),
    Optional.empty(),
    Optional.of("FP")
);

List<String> present = words.stream()
    .flatMap(opt -> optionalToStream(opt))
    .collect(Collectors.toList());
```

**Chú ý:** Ví dụ giả định `optionalToStream` là phương thức `static` của lớp đang chứa đoạn mã. Nếu helper nằm trong lớp khác, dùng tên lớp ấy; hoặc viết trực tiếp:

```java
List<String> present = words.stream()
    .flatMap(opt -> opt.map(Stream::of).orElseGet(Stream::empty))
    .collect(Collectors.toList());
```

Điều này không dùng `get()` và tương thích Java 8. Nhưng nếu dự án đã dùng Java 9+, nên ưu tiên `Optional::stream` vì ngắn hơn và là API chuẩn.

### Không nhất thiết phải biến mọi Optional thành Stream

Trong Java 8, nếu chỉ cần xử lý **một Optional**, `map`, `flatMap`, `filter`, `orElse` và `orElseGet` đã có đủ. Chỉ dùng helper Stream khi đang thực sự hợp thành với `Stream.flatMap`.

## 8. `Optional.map` và `Optional.flatMap` khác nhau thế nào?

Cho một phép chuẩn hóa trả giá trị:

```java
import java.util.Optional;

Optional<String> raw = Optional.of("  Java  ");

Optional<String> normalized = raw
    .map(String::trim)
    .map(String::toUpperCase);

System.out.println(normalized); // Optional[JAVA]
```

`map` nhận callback:

\[
T \rightarrow U
\]

và cho kết quả `Optional<U>`. Nhưng nếu callback cũng trả Optional:

```java
import java.util.Optional;

static Optional<Integer> parsePositiveInt(String text) {
    try {
        int value = Integer.parseInt(text);
        return value > 0 ? Optional.of(value) : Optional.empty();
    } catch (NumberFormatException invalid) {
        return Optional.empty();
    }
}
```

thì dùng `map` tạo Optional lồng nhau:

```java
Optional<Optional<Integer>> nested =
    Optional.of("12").map(text -> parsePositiveInt(text));
```

Giả sử `parsePositiveInt` nằm trong cùng lớp. Nếu muốn một `Optional<Integer>`, dùng `flatMap`:

```java
Optional<Integer> value = Optional.of("12")
    .flatMap(text -> parsePositiveInt(text));

System.out.println(value.orElse(-1)); // 12
```

Trả `Optional.empty()` cho số không hợp lệ là **một chính sách cố ý bỏ nguyên nhân lỗi parse**; nếu cần báo chính xác vì sao đầu vào sai, nên dùng kết quả lỗi có cấu trúc.

Kiểu khái quát:

| Callback | Thao tác trên `Optional<T>` | Kết quả |
| --- | --- | --- |
| `T → U` | `map` | `Optional<U>` |
| `T → Optional<U>` | `map` | `Optional<Optional<U>>` |
| `T → Optional<U>` | `flatMap` | `Optional<U>` |

Đây là biểu hiện thực dụng của **Functor** (`map` bên trong ngữ cảnh) và **Monad** (`flatMap` nối những phép tính có thể vắng mặt). Không cần xây typeclass phức tạp để hưởng lợi từ mô hình đó trong Java.

### Một chi tiết quan trọng về `null`

`Optional.map` xử lý một kết quả mapper trả `null` như **vắng mặt**:

```java
Optional<String> empty = Optional.of("A")
    .map(value -> (String) null);

System.out.println(empty.isPresent()); // false
```

Trong khi đó, `Optional.flatMap` đòi mapper trả **một đối tượng Optional không null**. Nếu callback trả `null` thay vì `Optional.empty()`, `flatMap` ném `NullPointerException`. Không để `null` thay thế lén hợp đồng Optional.

## 9. Nối `Optional.flatMap` với `Stream.flatMap`

Hai phương thức cùng tên nhưng làm việc ở **hai lớp ngữ cảnh khác nhau**.

Ví dụ dữ liệu thô có thể không có email, và quy trình xác thực trả Optional:

```java
import java.util.Optional;

static Optional<String> normalizeEmail(String raw) {
    if (raw == null) return Optional.empty();

    String trimmed = raw.trim();
    return trimmed.contains("@")
        ? Optional.of(trimmed.toLowerCase(java.util.Locale.ROOT))
        : Optional.empty();
}
```

Nếu đang có **một Optional<String>**:

```java
Optional<String> email = Optional.of("  AN@EXAMPLE.TEST  ")
    .flatMap(raw -> normalizeEmail(raw));
```

Nếu đang có **một Stream<String>**:

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> inputs = List.of(
    "AN@EXAMPLE.TEST", "invalid", "  BINH@EXAMPLE.TEST "
);

List<String> valid = inputs.stream()
    .map(raw -> normalizeEmail(raw))
    .flatMap(Optional::stream)
    .collect(Collectors.toList());

System.out.println(valid);
// [an@example.test, binh@example.test]
```

Trong trường hợp thứ hai, `Stream.flatMap` nhận callback trả `Stream<String>` sau khi ta đã chuyển `Optional<String>` thành 0/1 phần tử.

### Có thể viết gọn trong một `flatMap` của Stream

```java
List<String> valid = inputs.stream()
    .flatMap(raw -> normalizeEmail(raw).stream())
    .collect(Collectors.toList());
```

Tương đương về kết quả đối với ví dụ thuần, và thường dễ đọc. Không cần `Stream.map` riêng nếu pipeline chỉ biến một chuỗi thành Optional rồi phát 0 hoặc 1 chuỗi đã chuẩn hóa.

**Quy tắc:** Hãy nhìn **kiểu mà callback phải trả**. `Optional.flatMap` cần `Optional<U>`; `Stream.flatMap` cần `Stream<U>`. Cả hai cùng làm phẳng một ngữ cảnh lồng, nhưng không thể hoán đổi tùy tiện.

## 10. `Optional.filter`: kiểm tra điều kiện mà không mở giá trị

`Optional.filter` nhận `Predicate<T>`:

```java
import java.util.Optional;

Optional<String> candidate = Optional.of("an@example.test");

Optional<String> companyEmail = candidate
    .filter(email -> email.endsWith("@example.test"));

System.out.println(companyEmail.isPresent()); // true
```

Nếu có giá trị nhưng không thỏa điều kiện, kết quả là `Optional.empty()`. Nếu đã rỗng, predicate không chạy.

Áp dụng vào Stream:

```java
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

List<Optional<String>> candidateEmails = List.of(
    Optional.of("an@example.test"),
    Optional.of("guest@outside.test"),
    Optional.empty()
);

List<String> internal = candidateEmails.stream()
    .map(opt -> opt.filter(
        value -> value.endsWith("@example.test")
    ))
    .flatMap(Optional::stream)
    .collect(Collectors.toList());

System.out.println(internal); // [an@example.test]
```

Có thể viết theo cách khác:

```java
List<String> internal = candidateEmails.stream()
    .flatMap(Optional::stream)
    .filter(value -> value.endsWith("@example.test"))
    .collect(Collectors.toList());
```

Nếu các phép lọc thuần, cả hai cùng giữ những email đạt điều kiện. Cách thứ hai thường đơn giản hơn vì đã làm phẳng Optional trước khi lọc bằng Stream.

### Dữ liệu không đạt điều kiện có phải “không có dữ liệu” không?

Hãy phân biệt:

- Không tìm thấy email.
- Tìm thấy email nhưng không phải email công ty.
- Email không hợp lệ do định dạng sai.

Dùng `filter` biến cả “thiếu” và “có nhưng không đạt điều kiện” thành `Optional.empty()`. Đây là **chính sách mất thông tin có chủ đích**; nếu ứng dụng cần báo khác nhau, hãy dùng kiểu kết quả có nhãn hoặc lỗi miền.

## 11. `findFirst` và `findAny` trả Optional, không phải giá trị chắc chắn

Một số terminal operation trên Stream đối tượng trả Optional:

```java
import java.util.List;
import java.util.Optional;

List<String> names = List.of("An", "Bình", "Chi");

Optional<String> firstLongName = names.stream()
    .filter(name -> name.length() >= 4)
    .findFirst();

System.out.println(firstLongName.orElse("Không tìm thấy"));
// Bình
```

Nếu không có phần tử thỏa điều kiện, `findFirst` trả `Optional.empty()`.

### Dùng `orElseThrow` khi không có là lỗi hợp đồng

```java
String selected = names.stream()
    .filter(name -> name.equals("Bình"))
    .findFirst()
    .orElseThrow(() -> new IllegalArgumentException(
        "Không có tên phù hợp"
    ));
```

Điều này rõ hơn lời gọi `get()`: người đọc thấy **vắng mặt là một lỗi có thông điệp và loại exception được chọn**.

### `findAny` khác `findFirst`

```java
Optional<String> any = names.parallelStream()
    .filter(name -> name.length() > 0)
    .findAny();
```

- `findFirst` cố chọn phần tử đầu theo **encounter order** nếu Stream có thứ tự.
- `findAny` cho phép chọn một phần tử phù hợp bất kỳ, nhất là khi chạy song song.

Không dùng `findAny` nếu nghiệp vụ cần phần tử đầu tiên cố định. Cả hai đều trả Optional vì Stream có thể rỗng sau lọc.

### Tránh `null` trước `findFirst`

`findFirst` và `findAny` không thể trả Optional chứa `null`. Nếu phần tử được chọn là `null`, terminal operation có thể ném `NullPointerException`.

```java
import java.util.Arrays;
import java.util.Objects;

List<String> source = Arrays.asList(null, "An");

Optional<String> firstPresent = source.stream()
    .filter(Objects::nonNull)
    .findFirst();

System.out.println(firstPresent.orElse("Không có")); // An
```

Bỏ `null` ở đây chỉ đúng nếu hợp đồng cho phép. Nếu `null` biểu thị dữ liệu lỗi, cần validate và báo lỗi thay vì lặng lẽ lọc.

## 12. `min`, `max`, `reduce` cũng có thể tạo Optional

Không phải chỉ tra cứu mới có trường hợp thiếu giá trị. Một Stream rỗng không có phần tử nhỏ nhất hoặc lớn nhất:

```java
import java.util.Comparator;
import java.util.Optional;
import java.util.stream.Stream;

Optional<Integer> max = Stream.<Integer>empty()
    .max(Comparator.naturalOrder());

System.out.println(max.isPresent()); // false
```

Với phép `reduce` không có identity:

```java
Optional<Integer> total = Stream.of(2, 3, 5)
    .reduce(Integer::sum);

System.out.println(total.orElse(0)); // 10
```

Trên Stream rỗng, kết quả `reduce` không có identity là Optional rỗng. Nhưng khi có identity phù hợp:

```java
int sum = Stream.<Integer>empty()
    .reduce(0, Integer::sum);

System.out.println(sum); // 0
```

Sự khác nhau đến từ **hợp đồng toán học**: phép cộng có phần tử đơn vị `0` nên có thể trả `0` ngay cả với tập rỗng; còn `max` không có phần tử lớn nhất khi không có phần tử.

### Không tạo giá trị giả vô nghĩa

`max.orElse(0)` chỉ đúng nếu `0` được chấp nhận làm fallback trong ngữ cảnh. Nếu số âm là dữ liệu hợp lệ, `0` có thể lớn hơn mọi phần tử thực và khiến người dùng hiểu sai. Giữ `Optional<Integer>` hoặc báo “không có dữ liệu” thường chính xác hơn.

## 13. `orElse` và `orElseGet`: eager so với lazy

Hai API này trông giống nhau, nhưng khác thời điểm **tính giá trị mặc định**:

```java
import java.util.Optional;

static String expensiveDefault() {
    System.out.println("Đang tạo giá trị dự phòng");
    return "Mặc định";
}

Optional<String> available = Optional.of("Đã có");

// expensiveDefault() được gọi để tính tham số, dù Optional có giá trị.
String a = available.orElse(expensiveDefault());

// Supplier chỉ được gọi khi Optional rỗng.
String b = available.orElseGet(() -> expensiveDefault());

System.out.println(a); // Đã có
System.out.println(b); // Đã có
```

Điểm cần nhớ:

- `orElse(T other)` nhận **một giá trị đã được đánh giá trước khi gọi phương thức**, theo quy tắc Java bình thường.
- `orElseGet(Supplier<? extends T>)` nhận **một hàm cung cấp giá trị** và chỉ gọi Supplier khi Optional rỗng.

### Khi nào chọn cách nào?

```java
String role = maybeRole.orElse("GUEST");
```

Dùng `orElse` khi fallback đơn giản, rẻ và đã sẵn có. Với đối tượng cần tính hoặc I/O:

```java
String role = maybeRole.orElseGet(
    () -> loadRoleFromFallbackSource()
);
```

Nhưng **có được gọi I/O không** vẫn là vấn đề kiến trúc. `orElseGet` chỉ quyết định sự lười tính, không tự làm I/O thuần, an toàn hay có khả năng retry.

### Tránh `orElse(null)` khi API có thể trả Optional

```java
String value = optional.orElse(null);
```

Đoạn này có thể hợp lệ ở ranh giới buộc dùng API nullable, nhưng nếu truyền giá trị sang nhiều bước mà không kiểm tra, nó đưa rủi ro `NullPointerException` trở lại.

Nếu cần trả Optional tiếp, hãy giữ Optional; nếu cần null vì thư viện cũ, hãy đánh dấu rõ **ranh giới chuyển đổi** và hạn chế thời gian tồn tại của biến nullable.

## 14. `orElseThrow`: biến absence thành lỗi có ý nghĩa

Khi thiếu dữ liệu là trường hợp **không thể tiếp tục** theo hợp đồng nghiệp vụ, ném exception có thông tin rõ ràng tốt hơn `get` không kiểm soát.

```java
import java.util.Optional;

static String requireEmail(Optional<String> email, String userId) {
    return email.orElseThrow(
        () -> new IllegalStateException(
            "Email bắt buộc cho người dùng " + userId
        )
    );
}
```

Với Java 8 đã có dạng `orElseThrow(Supplier<? extends X>)`. Dạng **không truyền tham số**:

```java
String value = Optional.of("Java").orElseThrow();
```

được giới thiệu trong **Java 10** và ném `NoSuchElementException` nếu rỗng. Khi cần biểu diễn lỗi nghiệp vụ, nên dùng **supplier exception tùy biến** thay vì chỉ chuyển từ `get` sang no-arg `orElseThrow()` mà không nói rõ nguyên nhân.

### Không ném exception cho mọi trường hợp thiếu

Nếu một biệt danh là trường tùy chọn, việc không có biệt danh thường không phải lỗi. Khi đó:

```java
String displayName = nickname.orElse("Khách");
```

có thể hợp lý. Ngược lại, thiếu mã đơn hàng bắt buộc sau khi dữ liệu đã được xác thực có thể là lỗi bất biến miền.

**Thiết kế API bắt đầu từ ý nghĩa absence**, không bắt đầu từ việc chọn phương thức có tên ngắn nhất.

## 15. `ifPresent`, `ifPresentOrElse` và ranh giới tác dụng phụ

Nếu chỉ cần thực hiện một hành động khi có dữ liệu:

```java
import java.util.Optional;

Optional<String> email = Optional.of("an@example.test");
email.ifPresent(value -> System.out.println("Email: " + value));
```

`ifPresent` có SAM `Consumer<? super T>`, thường dùng với hành động không trả kết quả. Nếu cần xử lý cả hai trường hợp, từ Java 9 có:

```java
email.ifPresentOrElse(
    value -> System.out.println("Email: " + value),
    () -> System.out.println("Chưa có email")
);
```

Nhưng đây là **điểm thực thi hành động**, không phải phép biến đổi tạo dữ liệu mới. Nếu đang xây pipeline thuần, ưu tiên `map` tạo giá trị đầu ra:

```java
String label = email
    .map(value -> "Email: " + value)
    .orElse("Chưa có email");
```

Sau đó ghi log hoặc trình bày ở ranh giới UI:

```java
System.out.println(label);
```

Điều này giúp phần tính nhãn kiểm thử độc lập, không cần mock console hoặc service gửi thông báo.

### Không dùng `ifPresent` để âm thầm lấp dữ liệu vào biến mutable

```java
// Kém rõ và khó duy trì:
// List<String> result = new ArrayList<>();
// optional.ifPresent(result::add);
```

Nếu mục tiêu là tạo Stream hoặc List từ một Optional, dùng `optional.stream()` (Java 9+) rồi `collect` sẽ diễn đạt **dữ liệu đầu ra** rõ ràng hơn. Tuy nhiên, một `Consumer` tại biên thật sự cần tác dụng phụ thì `ifPresent` vẫn là lựa chọn hợp lệ.

## 16. `Optional.or`: tìm một Optional khác khi vắng mặt

Khi fallback cũng là một phép **tra cứu có thể không tìm thấy**, `Optional.or` (Java 9+) giữ nguyên kiểu Optional:

```java
import java.util.Map;
import java.util.Optional;

Map<String, String> primary = Map.of(
    "U-01", "primary@example.test"
);

Map<String, String> secondary = Map.of(
    "U-02", "secondary@example.test"
);

Optional<String> result = Optional
    .ofNullable(primary.get("U-02"))
    .or(() -> Optional.ofNullable(secondary.get("U-02")));

System.out.println(result);
// Optional[secondary@example.test]
```

`or` nhận một `Supplier<? extends Optional<? extends T>>`. Supplier chỉ được gọi khi Optional thứ nhất rỗng.

### Khác với `orElseGet`

- `orElseGet` cần Supplier trả **T**, nên đầu ra là `T`.
- `or` cần Supplier trả **Optional<T>** (hoặc biến thể tương thích), nên đầu ra vẫn là `Optional<T>`.

`or` hữu ích khi tra cứu nhiều nguồn mà **nguồn nào cũng có thể không có kết quả**. Tuy nhiên, nếu nguồn thứ nhất thất bại do lỗi I/O chứ không đơn thuần không có dữ liệu, đừng đánh đồng lỗi đó thành `Optional.empty()` để chuyển sang nguồn thứ hai mà không có chính sách phục hồi.

## 17. `Stream.ofNullable` và `Optional.ofNullable`

Từ Java 9, `Stream.ofNullable(value)` tạo Stream 0 hoặc 1 phần tử:

```java
import java.util.stream.Stream;

String possible = null;

long n = Stream.ofNullable(possible).count();
System.out.println(n); // 0
```

Về ý tưởng, nó tương ứng với:

```java
long n = Optional.ofNullable(possible).stream().count();
```

Cả hai đều có thể giúp chuyển **một giá trị nullable** thành luồng không chứa null.

### Áp dụng khi lấy thuộc tính có thể null

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

List<String> rawEmails = java.util.Arrays.asList(
    "an@example.test", null, "binh@example.test"
);

List<String> present = rawEmails.stream()
    .flatMap(Stream::ofNullable)
    .collect(Collectors.toList());

System.out.println(present);
// [an@example.test, binh@example.test]
```

Cách này bỏ giá trị null như một dạng **vắng mặt**, không báo lỗi. Với input sai cần được phát hiện, hãy kiểm tra và trả lỗi rõ trước khi làm phẳng.

### `Stream.of(null)` không thay thế `ofNullable`

`Stream.of((String) null)` tạo **một Stream có một phần tử null**, không phải Stream rỗng. Khác biệt này dễ dẫn đến `NullPointerException` ở `map`, `findFirst` hoặc collector.

Dùng `Stream.ofNullable` khi ý định là **không phát phần tử nếu giá trị null**.

## 18. `OptionalInt`, `OptionalLong` và `OptionalDouble` khi kết hợp Stream

Các stream nguyên thủy có những terminal operation trả kiểu Optional chuyên biệt:

```java
import java.util.OptionalInt;
import java.util.stream.IntStream;

OptionalInt first = IntStream.of(10, 20)
    .filter(n -> n > 15)
    .findFirst();

System.out.println(first.orElse(-1)); // 20
```

Từ Java 9, `OptionalInt.stream()` trả `IntStream` 0 hoặc 1 phần tử:

```java
import java.util.OptionalInt;
import java.util.stream.IntStream;

int total = OptionalInt.of(42)
    .stream()
    .sum();

System.out.println(total); // 42
```

Các kiểu tương ứng:

| Optional nguyên thủy | Phương thức `stream()` | Phần tử |
| --- | --- | --- |
| `OptionalInt` | `IntStream` | `int` |
| `OptionalLong` | `LongStream` | `long` |
| `OptionalDouble` | `DoubleStream` | `double` |

Với một danh sách `OptionalInt`:

```java
import java.util.List;
import java.util.OptionalInt;

List<OptionalInt> measurements = List.of(
    OptionalInt.of(10),
    OptionalInt.empty(),
    OptionalInt.of(20)
);

int sum = measurements.stream()
    .flatMapToInt(OptionalInt::stream)
    .sum();

System.out.println(sum); // 30
```

`flatMapToInt` tránh việc chuyển từng `int` thành `Integer` trong luồng kết quả.

### Không phải Optional nguyên thủy có đầy đủ API generic

`OptionalInt`/`OptionalLong`/`OptionalDouble` không có cùng toàn bộ tập `map`/`flatMap` generic như `Optional<T>`. Khi cần chuyển kiểu hoặc hợp thành phép tính phức tạp, có thể:

- Chuyển sang primitive Stream bằng `stream()` rồi dùng `map`/`mapToObj` phù hợp.
- Xử lý tại terminal với `orElse`, `orElseGet`, `ifPresent` hoặc `orElseThrow` theo phiên bản Java.
- Dùng `Optional<Integer>` nếu API miền thực sự cần tổ hợp kiểu generic, cân nhắc chi phí boxing.

Không cố gắng gọi `OptionalInt.map` như thể đó là `Optional<Integer>.map`.

## 19. Hai hình dạng khác nhau: `Stream<Optional<T>>` và `Optional<Stream<T>>`

Hai kiểu này có ý nghĩa rất khác:

- `Stream<Optional<T>>`: có **nhiều vị trí**, mỗi vị trí có thể chứa hoặc không chứa giá trị.
- `Optional<Stream<T>>`: **toàn bộ Stream** có thể tồn tại hoặc không tồn tại.

```text
Stream<Optional<T>>
  vị trí 1 -> Present(T)
  vị trí 2 -> Empty
  vị trí 3 -> Present(T)

Optional<Stream<T>>
  Empty
  hoặc Present(Stream<T>)
```

Với dạng thứ nhất, `flatMap(Optional::stream)` phù hợp khi muốn **bỏ các vị trí vắng mặt**.

Với dạng thứ hai, `Optional.stream()` tạo `Stream<Stream<T>>` có 0 hoặc 1 phần tử; nếu thật sự cần một `Stream<T>`, có thể:

```java
import java.util.Optional;
import java.util.stream.Stream;

Optional<Stream<String>> maybeSource =
    Optional.of(Stream.of("A", "B"));

Stream<String> values = maybeSource
    .orElseGet(Stream::empty);

System.out.println(values.count()); // 2
```

Lưu ý `Stream` là tài nguyên **chỉ được tiêu thụ một lượt** và đôi khi giữ tài nguyên I/O. Bao Stream trong Optional không tự biến nó thành một collection có thể dùng lại; hãy thiết kế ownership và vòng đời rõ ràng.

### Có thật sự cần `Optional<Stream<T>>`?

Thường không cần nếu ý nghĩa chỉ là “không có dữ liệu thì Stream rỗng”. Nhưng nó có thể hữu ích khi **không thể truy cập nguồn** khác với **nguồn truy cập được nhưng có 0 phần tử**. Nếu hai trường hợp cần phân biệt và thất bại có nguyên nhân, có thể cần một kiểu kết quả có nhãn hoặc lỗi có cấu trúc thay vì Optional.

## 20. Không phải lúc nào cũng nên làm phẳng: giữ vị trí và dấu vết thiếu dữ liệu

Giả sử ba cảm biến báo dữ liệu:

```java
import java.util.List;
import java.util.Optional;

List<Optional<Integer>> sensorReadings = List.of(
    Optional.of(25),
    Optional.empty(),
    Optional.of(28)
);
```

Nếu viết:

```java
List<Integer> values = sensorReadings.stream()
    .flatMap(Optional::stream)
    .collect(java.util.stream.Collectors.toList());

// [25, 28]
```

ta đã **làm mất thông tin cảm biến số 2 không có kết quả**. Điều đó có thể không sao khi chỉ tính trung bình các phép đo hợp lệ; nhưng lại sai nếu cần hiển thị chính xác ba vị trí cảm biến.

### Giữ nguyên vị trí

```java
List<String> labels = sensorReadings.stream()
    .map(opt -> opt.map(String::valueOf).orElse("Thiếu"))
    .collect(java.util.stream.Collectors.toList());

// [25, Thiếu, 28]
```

Cách này cho một đầu ra trên mỗi đầu vào.

### Giữ cả ID và trạng thái

Một mô hình mạnh hơn là lưu ID cảm biến cùng trạng thái:

```java
final class SensorReading {
    private final String sensorId;
    private final Optional<Integer> value;

    SensorReading(String sensorId, Optional<Integer> value) {
        this.sensorId = java.util.Objects.requireNonNull(sensorId);
        this.value = java.util.Objects.requireNonNull(value);
    }

    String sensorId() { return sensorId; }
    Optional<Integer> value() { return value; }
}
```

Nếu cần **nguyên nhân** vì sao không có phép đo (mất kết nối, sai dữ liệu, chưa kích hoạt), chỉ có `Optional.empty()` là chưa đủ. Lúc đó nên dùng một union trạng thái có nhãn hoặc `Result<Measurement, FailureReason>`.

**Nguyên tắc quyết định:** Dùng `flatMap(Optional::stream)` khi **bỏ vị trí rỗng là đúng ngữ nghĩa**. Nếu mỗi vị trí có giá trị độc lập, cần giữ cấu trúc hoặc tạo nhãn trạng thái.

## 21. Phân biệt “vắng mặt hợp lệ” với “thất bại”

Một sai lầm thường gặp là bắt tất cả ngoại lệ rồi trả Optional rỗng:

```java
// Rủi ro: lỗi I/O bị biến thành "không có dữ liệu".
// static Optional<String> read(Path path) {
//     try {
//         return Optional.of(Files.readString(path));
//     } catch (IOException ignored) {
//         return Optional.empty();
//     }
// }
```

Nếu API không tìm thấy hồ sơ theo hợp đồng, `Optional.empty()` thường phù hợp. Nhưng nếu **không thể truy cập database** hoặc **mạng lỗi**, đó không nhất thiết là “không tìm thấy”.

Nên phân biệt:

| Trạng thái | Kiểu biểu diễn có thể phù hợp |
| --- | --- |
| Tra cứu thành công, có giá trị | `Optional.of(value)` |
| Tra cứu thành công, không có bản ghi | `Optional.empty()` |
| Dữ liệu đầu vào sai | `Result<T, ValidationError>` hoặc exception miền |
| Truy vấn thất bại do kết nối/timeout | Exception hạ tầng hoặc `Result<T, InfrastructureError>` |
| Thao tác bị hủy | Kênh hủy/exception theo hợp đồng async |

### Vì sao không dùng Optional làm nơi chứa lý do lỗi?

`Optional<T>` không có trường `reason`. Một khi kết quả chuyển thành empty, người gọi **không phân biệt được vì sao rỗng**. Nếu ứng dụng cần thông báo chính xác hoặc retry, đừng thu gọn các trạng thái khác nhau thành empty quá sớm.

### Ví dụ với mã hàng không tồn tại

Nếu API `findById` trả `Optional<Product>`:

```java
Optional<Product> found = repository.findById(id);
```

thì việc không tìm thấy có thể bình thường. Nhưng `repository` có thể ném exception khi DB lỗi; tầng điều phối cần xử lý riêng. `Optional` **không che phủ ngoại lệ của phương thức**.

Đoạn này minh họa hợp đồng kiểu; `Product`, `repository` và `id` là các kiểu/biến do ứng dụng định nghĩa, không phải API Java SE có sẵn.

## 22. Lazy evaluation: Optional khác Stream ở thời điểm thực thi

Các thao tác `map`, `flatMap` và `filter` trên **một Optional** thực hiện callback tương ứng ngay tại lời gọi khi Optional có giá trị. Ngược lại, nhiều thao tác trung gian trên **Stream** chỉ xây pipeline và chờ terminal operation.

```java
import java.util.Optional;

Optional<String> source = Optional.of("java");

Optional<String> upper = source.map(value -> {
    System.out.println("Optional.map chạy");
    return value.toUpperCase();
});

// Dòng "Optional.map chạy" đã được in.
```

Với Stream:

```java
import java.util.stream.Stream;

Stream<String> prepared = Stream.of("java")
    .map(value -> {
        System.out.println("Stream.map chạy");
        return value.toUpperCase();
    });

// Chưa in "Stream.map chạy" từ lambda map.

String result = prepared.findFirst().orElse("none");
// Khi terminal operation duyệt pipeline, callback mới chạy.
```

### `Optional.stream()` có làm Optional “lười” trở lại không?

`Optional.stream()` chuyển **giá trị đã có** thành Stream có 0 hoặc 1 phần tử. Nó không biến việc tra cứu hoặc tính Optional trước đó thành một tác vụ lười:

```java
Optional<String> computed = expensiveLookup(); // Đã gọi lookup.
Stream<String> later = computed.stream();       // Chỉ tạo Stream từ kết quả.
```

Muốn trì hoãn toàn bộ phép tra cứu, dùng `Supplier<Optional<T>>` hoặc một abstraction tác vụ phù hợp; phải nêu rõ thời điểm gọi Supplier và số lần nó có thể được gọi.

### Short-circuit: không phải mọi phần tử đều cần được xét

`findFirst`, `anyMatch` và `limit` có thể kết thúc pipeline trước khi duyệt hết nguồn. Vì vậy, không dùng `map`/`flatMap` để thực hiện I/O bắt buộc cho **mọi phần tử**, bởi pipeline có thể dừng sớm hoặc tối ưu hóa một số bước.

Giữ callback càng thuần càng tốt giúp suy luận về kết quả mà không phụ thuộc vào dấu vết tác dụng phụ.

## 23. Song song, thứ tự và việc chọn một Optional

Với Stream có thứ tự, `findFirst` tôn trọng phần tử đầu tiên theo encounter order khi có thể. `findAny` cố ý cho phép chọn bất kỳ phần tử nào phù hợp.

```java
import java.util.List;
import java.util.Optional;

List<Optional<String>> values = List.of(
    Optional.empty(),
    Optional.of("A"),
    Optional.of("B")
);

Optional<String> first = values.parallelStream()
    .flatMap(Optional::stream)
    .findFirst();

System.out.println(first.orElse("none")); // A
```

Ở đây `List` có thứ tự, `flatMap` giữ thứ tự gặp trong pipeline có thứ tự, nên `findFirst` lấy "A" đầu tiên còn lại.

Nếu đổi thành `findAny`:

```java
Optional<String> any = values.parallelStream()
    .flatMap(Optional::stream)
    .findAny();
```

không nên mặc định kết quả luôn là "A". Khi nghiệp vụ chỉ cần một giá trị bất kỳ, `findAny` có thể cho phép tối ưu tốt hơn.

### Không sửa trạng thái bên ngoài từ callback song song

```java
// Không an toàn nếu shared là ArrayList bị mutate đồng thời:
// List<String> shared = new ArrayList<>();
// values.parallelStream()
//     .flatMap(Optional::stream)
//     .forEach(shared::add);
```

Thay vì cập nhật collection chung, ưu tiên terminal operation có collector phù hợp như `collect(Collectors.toList())`. Việc dùng `Optional.stream()` không làm callback bất kỳ tự trở thành thread-safe.

### Stream có thứ tự và Optional giữ nguyên giá trị ra sao?

`flatMap(Optional::stream)` giữ các giá trị có mặt theo encounter order trong một pipeline tuần tự có nguồn có thứ tự. Nhưng nếu nguồn ban đầu không có thứ tự như một số tập hợp hoặc pipeline gọi `unordered()`, đừng dựa vào thứ tự kết quả.

## 24. Hiệu năng và `mapMulti` (Java 16+)

`flatMap(Optional::stream)` rất rõ về mặt ý nghĩa, nhưng về mô hình API mỗi Optional tạo một Stream rỗng hoặc một phần tử. Đối với những pipeline lớn, ta có thể cân nhắc `Stream.mapMulti` (Java 16+) để phát 0 hoặc 1 giá trị mà không cần tạo Stream con tường minh:

```java
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

List<Optional<String>> source = List.of(
    Optional.of("A"),
    Optional.empty(),
    Optional.of("B")
);

List<String> result = source.stream()
    .<String>mapMulti((opt, downstream) ->
        opt.ifPresent(downstream)
    )
    .collect(Collectors.toList());

System.out.println(result); // [A, B]
```

Ở đây:

- `mapMulti` nhận một `BiConsumer` có thể gọi `downstream.accept` không lần nào hoặc nhiều lần.
- `opt.ifPresent(downstream)` phát đúng một giá trị khi Optional có mặt.
- Không cần gọi `Optional.get()`.
- Dạng `.<String>mapMulti(...)` giúp Java suy luận kiểu đầu ra rõ ràng.

### Có nên đổi hết sang `mapMulti`?

Không nhất thiết. `flatMap(Optional::stream)` là cách viết **ngắn, tiêu chuẩn và dễ nhận diện** từ Java 9. `mapMulti` có thể hữu ích khi số lượng phần tử rất lớn, hoặc mỗi phần tử phát nhiều kết quả và muốn hạn chế các Stream con.

**Đừng khẳng định một cú pháp luôn nhanh hơn**: JVM có thể tối ưu hóa nhiều cấp phát; benchmark cần xét nguồn, JIT, collector, kích thước dữ liệu và công việc chính của pipeline. Lựa chọn đơn giản, dễ bảo trì thường đáng ưu tiên cho tới khi có phép đo cụ thể.

## 25. Một ví dụ xuyên suốt có thể biên dịch trên Java 11+

Ví dụ sau biểu diễn dữ liệu thư viện có thể thiếu email bằng một trường `String` nullable ở biên; domain API cung cấp `Optional<String>`. Pipeline chọn email có mặt và tạo nhãn hiển thị mà không gọi `get()`.

```java
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.stream.Collectors;

public class OptionalStreamDemo {
    static final class Customer {
        private final String id;
        private final String rawEmail; // Nullable ở ranh giới dữ liệu.

        Customer(String id, String rawEmail) {
            this.id = Objects.requireNonNull(id);
            this.rawEmail = rawEmail;
        }

        String id() {
            return id;
        }

        Optional<String> email() {
            return Optional.ofNullable(rawEmail)
                .map(String::trim)
                .filter(value -> !value.isBlank());
        }
    }

    static Optional<Customer> findCustomer(
            List<Customer> customers,
            String id) {
        return customers.stream()
            .filter(customer -> customer.id().equals(id))
            .findFirst();
    }

    static List<String> availableEmails(List<Customer> customers) {
        return customers.stream()
            .map(Customer::email)
            .flatMap(Optional::stream)
            .collect(Collectors.toList());
    }

    static String displayEmail(List<Customer> customers, String id) {
        return findCustomer(customers, id)
            .flatMap(Customer::email)
            .map(value -> "Email: " + value)
            .orElse("Không có email");
    }

    public static void main(String[] args) {
        List<Customer> customers = List.of(
            new Customer("U-01", " an@example.test "),
            new Customer("U-02", null),
            new Customer("U-03", "  "),
            new Customer("U-04", "binh@example.test")
        );

        System.out.println(availableEmails(customers));
        // [an@example.test, binh@example.test]

        System.out.println(displayEmail(customers, "U-01"));
        // Email: an@example.test

        System.out.println(displayEmail(customers, "U-02"));
        // Không có email

        System.out.println(displayEmail(customers, "UNKNOWN"));
        // Không có email
    }
}
```

### Điều gì đã được cải thiện?

- `Customer.email()` chỉ biểu diễn có/không có email sau khi loại chuỗi trắng.
- `availableEmails` nhận nhiều Customer, mỗi Customer tạo một Optional, rồi làm phẳng thành danh sách các email có mặt.
- `findCustomer` trả Optional để giữ trường hợp không có mã khách hàng.
- `displayEmail` dùng `flatMap` vì `Customer.email` cũng trả Optional; cuối pipeline dùng `orElse` để đưa ra nhãn phù hợp tầng hiển thị.
- Không có lời gọi `Optional.get()` nào trong đường xử lý thành công hoặc thất bại.

### Giới hạn có chủ ý của ví dụ

`email()` chỉ kiểm tra không rỗng, chưa xác thực định dạng email đầy đủ. `displayEmail` cố ý **gộp hai tình huống** “không tìm thấy khách hàng” và “khách hàng không có email” thành một nhãn. Nếu ứng dụng cần báo rõ hai trường hợp, hãy tách nhánh với kiểu kết quả phù hợp, không dùng nhãn chung này ở tầng nghiệp vụ quan trọng.

## 26. Tách trường hợp “không tìm thấy khách” và “thiếu email”

Nếu hệ thống muốn phân biệt lý do, ta có thể dùng **kiểu kết quả có nhãn**, thay vì làm phẳng quá sớm.

Một ví dụ sử dụng `sealed interface` và `record` trên Java 17+:

```java
// Java 17+.
sealed interface EmailLookupResult {
    record Found(String email) implements EmailLookupResult {}
    record CustomerMissing(String id) implements EmailLookupResult {}
    record EmailMissing(String id) implements EmailLookupResult {}
}
```

**Lưu ý phiên bản:** `sealed interface` được hỗ trợ chính thức từ **Java 17**, còn `record` từ **Java 16**. Đối với Java 11, có thể dùng interface cùng các lớp final bình thường với cùng ý nghĩa.

Triển khai phân nhánh tường minh:

```java
static EmailLookupResult lookupDetailed(
        List<OptionalStreamDemo.Customer> customers,
        String id) {
    Optional<OptionalStreamDemo.Customer> found =
        OptionalStreamDemo.findCustomer(customers, id);

    if (found.isEmpty()) {
        return new EmailLookupResult.CustomerMissing(id);
    }

    return found.flatMap(OptionalStreamDemo.Customer::email)
        .<EmailLookupResult>map(EmailLookupResult.Found::new)
        .orElseGet(() -> new EmailLookupResult.EmailMissing(id));
}
```

`found.isEmpty()` có từ Java 11. Ở đây, nhánh kiểm tra `found.isEmpty()` xuất hiện **trước khi** Optional khách hàng được làm phẳng thành email, nên ta còn biết nguyên nhân thiếu.

Có thể tránh `get()` hoàn toàn bằng `flatMap` và `map`, hoặc dùng pattern matching/switch của Java mới hơn ở ranh giới tiêu thụ kết quả khi phiên bản dự án cho phép.

**Kết luận thiết kế:** Muốn báo lỗi chi tiết thì cần **giữ thông tin trạng thái trước khi chuyển tất cả thành Optional.empty()**. `flatMap(Optional::stream)` phù hợp cho nhu cầu bỏ absence; nó không thể tự khôi phục lý do đã bị loại.

## 27. Kiểm thử các hợp đồng quan trọng

Một pipeline Optional + Stream nên được kiểm thử **cả trường hợp có và không có dữ liệu**.

### Các trường hợp nên bao phủ

- Optional có giá trị → phát đúng một phần tử.
- Optional rỗng → không phát phần tử.
- Nhiều Optional → giữ đúng số và thứ tự các giá trị có mặt nếu nguồn có thứ tự.
- Tập đầu vào rỗng → kết quả rỗng, không ném exception bất ngờ.
- Giá trị `null` ở ranh giới → chuyển thành vắng mặt hoặc lỗi theo hợp đồng.
- `findFirst`/`max` trên Stream rỗng → Optional rỗng.
- `orElseGet` → Supplier chỉ chạy khi Optional rỗng.
- `flatMap` → callback phải trả Optional khác `null`.
- Trường hợp cần giữ vị trí → không làm mất nhãn/ID đầu vào.
- Lỗi I/O → không bị chuyển âm thầm thành Optional rỗng.
- Callback có side effect → hiểu rõ thời điểm chạy và số lần gọi.
- Primitive Optional → chuyển sang primitive Stream đúng kiểu.

### Ví dụ JUnit 5

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class OptionalStreamTest {
    @Test
    void flattensOnlyPresentValues() {
        List<String> result = List.of(
            Optional.of("A"),
            Optional.<String>empty(),
            Optional.of("B")
        ).stream()
         .flatMap(Optional::stream)
         .collect(Collectors.toList());

        assertEquals(List.of("A", "B"), result);
    }

    @Test
    void emptyOptionalDoesNotThrow() {
        String label = Optional.<String>empty()
            .map(String::toUpperCase)
            .orElse("không có");

        assertEquals("không có", label);
    }

    @Test
    void fallbackSupplierIsLazy() {
        AtomicInteger calls = new AtomicInteger();

        String value = Optional.of("existing")
            .orElseGet(() -> {
                calls.incrementAndGet();
                return "fallback";
            });

        assertEquals("existing", value);
        assertEquals(0, calls.get());
    }

    @Test
    void emptyFindFirstIsExplicit() {
        Optional<Integer> selected = List.of(1, 2, 3)
            .stream()
            .filter(n -> n > 10)
            .findFirst();

        assertTrue(selected.isEmpty());
    }
}
```

JUnit 5 là một **thư viện kiểm thử**, không phải thành phần Java SE. Các ví dụ kiểm thử này minh họa hành vi, chưa thay thế Content QA chuyên môn hoặc bộ kiểm thử tích hợp của dự án.

## 28. Các sai lầm và ngộ nhận thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Gọi `optional.get()` khi chưa kiểm tra | `NoSuchElementException` | `map`, `flatMap`, `orElseThrow` hoặc `stream` |
| `filter(isPresent).map(get)` trong Stream mọi nơi | Dài, dễ tách khỏi điều kiện bảo vệ | `flatMap(Optional::stream)` |
| `map(Optional::stream)` rồi nghĩ đã có `Stream<T>` | Tạo `Stream<Stream<T>>` | Dùng `flatMap` khi cần làm phẳng |
| `Optional.map` với callback trả Optional rồi không làm phẳng | `Optional<Optional<T>>` | `Optional.flatMap` |
| `Optional.flatMap` callback trả null | Ném `NullPointerException` | Trả `Optional.empty()` |
| Gọi `Optional.stream` trên Java 8 | Không có API này | Helper `map(Stream::of).orElseGet(Stream::empty)` |
| Dùng `orElse(expensiveCall())` và nghĩ là lazy | Fallback vẫn được tính | `orElseGet(() -> expensiveCall())` |
| Chuyển mọi `IOException` thành empty | Mất nguyên nhân thất bại | Giữ exception hoặc lỗi có kiểu |
| Dùng `max.orElse(0)` bất chấp miền dữ liệu | Trộn absence với giá trị 0 | Giữ Optional hoặc fallback được công bố |
| Làm phẳng readings rồi cho rằng vẫn giữ vị trí | Mất vị trí bị thiếu | Giữ ID/vị trí hoặc báo nhãn |
| `Stream.of(null)` được hiểu là Stream rỗng | Vẫn chứa một phần tử null | `Stream.ofNullable` |
| `findFirst` trên phần tử null và nghĩ trả empty | Có thể ném NPE | Validate/filter null theo hợp đồng |
| `OptionalInt` có cùng `map`/`flatMap` như Optional generic | API chuyên biệt khác | Dùng primitive Stream hoặc API phù hợp |
| Dùng `ifPresent` để sửa danh sách bên ngoài trong pipeline | Làm tính toán phụ thuộc side effect | Hợp thành giá trị, dùng collector |
| Tái sử dụng cùng một `Stream` sau terminal operation | Stream đã tiêu thụ | Tạo Stream mới từ nguồn hoặc tổng hợp chung |
| `findAny` trên parallel luôn giống `findFirst` | Có thể chọn phần tử khác | Chọn theo yêu cầu thứ tự |
| Tạo `Optional<Stream<T>>` rồi tưởng Stream dùng lại được | Stream vẫn dùng một lượt | Rõ ownership/lifecycle |
| Ép dùng `mapMulti` khi pipeline nhỏ | Tăng độ phức tạp vô ích | Ưu tiên `Optional::stream` dễ hiểu |

## 29. Quy trình lựa chọn API không dùng `get` thiếu kiểm soát

Trước khi xử lý một Optional trong Stream, hãy lần lượt trả lời:

1. **Đầu vào có dạng gì?** `Optional<T>`, `Stream<T>`, `Stream<Optional<T>>` hay `Optional<Stream<T>>`?
2. **Kết quả cần có dạng gì?** Một `T`, một `Optional<U>`, một `Stream<U>`, một báo cáo hay một danh sách giữ đủ vị trí?
3. **Thiếu dữ liệu có hợp lệ không?** Nếu có, giữ empty hoặc tạo fallback phù hợp; nếu không, có thể `orElseThrow`.
4. **Có cần giữ lý do hoặc vị trí thiếu không?** Nếu có, đừng làm phẳng quá sớm.
5. **Callback trả gì?** `T → U` dùng `map`; `T → Optional<U>` dùng `Optional.flatMap`; `T → Stream<U>` dùng `Stream.flatMap`.
6. **Đang dùng Java mấy?** `Optional.stream` và `Stream.ofNullable` cần Java 9+, `mapMulti` cần Java 16+.
7. **Có `null` ở nguồn không?** Kiểm tra/chuyển tại ranh giới, không đưa null vào Optional như giá trị hợp lệ.
8. **Có I/O hay exception không?** Phân biệt absence với lỗi; không lấy Optional.empty làm cơ chế che lỗi chung.
9. **Tính toán có lười không?** Optional.map chạy ngay nếu có giá trị; Stream.map thường đợi terminal.
10. **Có chạy song song không?** Không cập nhật collection chung không đồng bộ; chọn `findFirst` khi cần thứ tự.
11. **Có nên dùng primitive Optional không?** Với số học đơn giản, `OptionalInt.stream` có thể tránh wrapper; với generic composition, `Optional<T>` có API khác.
12. **Kiểm thử các nhánh ra sao?** Thử cả có, không, rỗng, null, lỗi, fallback và thứ tự.

## 30. Bài tập thực hành

### Bài 1 — Từ nhiều Optional đến List

Cho:

```java
List<Optional<String>> values = List.of(
    Optional.of("A"),
    Optional.empty(),
    Optional.of("B")
);
```

Hãy tạo `List<String>` chứa đúng "A" và "B" mà không gọi `get()`.

**Đáp án:**

```java
List<String> result = values.stream()
    .flatMap(Optional::stream)
    .collect(java.util.stream.Collectors.toList());
```

### Bài 2 — Vì sao `map` chưa đủ?

`values.stream().map(Optional::stream)` trả Stream có kiểu gì?

**Đáp án:** `Stream<Stream<String>>`. Mỗi Optional tạo một Stream con; dùng `flatMap(Optional::stream)` nếu muốn một `Stream<String>`.

### Bài 3 — Một Optional và callback trả Optional

Cho:

```java
Optional<String> raw = Optional.of("15");
static Optional<Integer> parse(String s) {
    try {
        return Optional.of(Integer.parseInt(s));
    } catch (NumberFormatException ex) {
        return Optional.empty();
    }
}
```

Dùng `map` hay `flatMap` để nhận `Optional<Integer>`?

**Đáp án:** `raw.flatMap(s -> parse(s))` nếu helper `parse` được định nghĩa trong cùng lớp, hoặc tham chiếu đến đúng lớp chứa helper. `map` sẽ tạo Optional lồng nhau.

### Bài 4 — Giá trị fallback được tính khi nào?

`Optional.of("A").orElse(expensive())` có gọi `expensive()` không? Cách nào trì hoãn?

**Đáp án:** Có, Java đánh giá tham số trước khi gọi `orElse`. Dùng `orElseGet(() -> expensive())` để chỉ gọi khi Optional rỗng.

### Bài 5 — Stream rỗng và `findFirst`

`Stream.<String>empty().findFirst()` trả gì? Cách nào báo lỗi rõ thay vì `get()`?

**Đáp án:** `Optional.empty()`. Có thể dùng `orElseThrow(() -> new IllegalArgumentException("Không tìm thấy"))` nếu thiếu là lỗi nghiệp vụ.

### Bài 6 — Java 8

Dự án dùng Java 8, không thể gọi `Optional.stream()`. Viết cách chuyển `Optional<T>` sang `Stream<T>` không dùng `get()`.

**Đáp án:** `optional.map(Stream::of).orElseGet(Stream::empty)`, ví dụ trong `flatMap(opt -> opt.map(Stream::of).orElseGet(Stream::empty))`.

### Bài 7 — Dữ liệu cảm biến bị thiếu

Có `List<Optional<Integer>>` gồm ba vị trí, vị trí thứ hai rỗng. Nếu cần báo cáo theo từng cảm biến, có nên dùng `flatMap(Optional::stream)` để tạo danh sách chỉ còn hai số?

**Đáp án:** Không nếu cần giữ vị trí. Hãy giữ Optional theo vị trí hoặc ánh xạ mỗi vị trí thành một bản ghi có ID và trạng thái, ví dụ `"Thiếu"` cho giá trị trống.

### Bài 8 — Sử dụng primitive Optional

Có `List<OptionalInt>` và muốn cộng các số hiện có bằng `IntStream`. Viết pipeline.

**Đáp án:** `values.stream().flatMapToInt(OptionalInt::stream).sum()`, yêu cầu Java 9+.

### Bài 9 — Null và `findFirst`

Nguồn `Arrays.asList(null, "A")` có thể gọi `stream().findFirst()` an toàn để nhận Optional rỗng không?

**Đáp án:** Không. Khi phần tử được chọn là null, `findFirst` có thể ném `NullPointerException`. Nếu null được hiểu là thiếu, dùng `filter(Objects::nonNull)` hoặc `flatMap(Stream::ofNullable)` (Java 9+).

### Bài 10 — Optional hay lỗi có cấu trúc?

Một API truy vấn database thất bại vì timeout, nhưng trả `Optional.empty()`. Tại sao không phù hợp?

**Đáp án:** Timeout là lỗi truy cập, khác với tra cứu thành công nhưng không tìm thấy bản ghi. Cần giữ exception hoặc biểu diễn lỗi có kiểu để tầng điều phối có thể retry/báo lỗi đúng.

### Bài 11 — Thứ tự song song

Với `List.of(Optional.of("A"), Optional.of("B"))`, sau `parallelStream().flatMap(Optional::stream).findAny()` có bảo đảm kết quả là "A" không?

**Đáp án:** Không. `findAny` có thể chọn phần tử bất kỳ phù hợp. Dùng `findFirst` nếu cần phần tử đầu theo thứ tự của List.

### Bài 12 — Giữ hai trường hợp thiếu khác nhau

Một khách hàng không tồn tại, hoặc khách có tồn tại nhưng email rỗng. Vì sao `findCustomer(...).flatMap(Customer::email)` không phân biệt được hai trường hợp?

**Đáp án:** Cả hai đều trở thành `Optional.empty()`. Nếu ứng dụng cần báo rõ lý do, phải phân nhánh trước khi làm phẳng hoặc trả một kiểu kết quả có trạng thái riêng.

### Bài 13 — Phép tổng hợp không có giá trị

`Stream.<Integer>empty().max(Comparator.naturalOrder())` có nên dùng `orElse(0)` không?

**Đáp án:** Chỉ khi `0` là fallback được nghiệp vụ chấp nhận. Nếu tập dữ liệu có số âm hoặc báo cáo cần diễn đạt không có dữ liệu, `Optional.empty()` mang ý nghĩa chính xác hơn.

## 31. Tổng kết

`Optional<T>` biểu diễn **0 hoặc 1 giá trị**; `Stream<T>` biểu diễn một chuỗi giá trị. **`Optional.stream()` (Java 9+) là cầu nối tự nhiên**, đặc biệt với mẫu `Stream<Optional<T>>.flatMap(Optional::stream)`: mỗi Optional có mặt phát một phần tử, Optional rỗng không phát phần tử nào. Cách này tránh gọi `get()` thiếu kiểm soát và giúp pipeline Stream dễ đọc hơn.

Khi một callback trả Optional, dùng `Optional.flatMap` để không tạo Optional lồng; khi callback trả Stream, dùng `Stream.flatMap`. Với kết quả terminal như `findFirst`, `max` hoặc `reduce`, hãy quyết định rõ nên giữ Optional, dùng fallback lười bằng `orElseGet` hay coi vắng mặt là lỗi thông qua `orElseThrow`. Với dữ liệu `null` ở ranh giới, `ofNullable` giúp diễn đạt chuyển đổi có chủ ý; với các Optional nguyên thủy, dùng `stream()` chuyên biệt khi phù hợp.

Quan trọng hơn cú pháp: **không phải mọi giá trị vắng mặt đều nên bị bỏ đi**. Nếu vị trí, nguyên nhân lỗi hoặc trạng thái nghiệp vụ còn ý nghĩa, làm phẳng Optional có thể khiến thông tin đó biến mất. Hãy giữ dữ liệu bất biến khi có thể, tách I/O và ngoại lệ khỏi logic chuyển đổi thuần, kiểm tra lazy evaluation và thứ tự, rồi chọn API phản ánh đúng hợp đồng. **Mục tiêu là xử lý absence bằng thiết kế kiểu và phép hợp thành rõ ràng, chứ không chỉ thay một lời gọi `get()` bằng cú pháp khác.**
