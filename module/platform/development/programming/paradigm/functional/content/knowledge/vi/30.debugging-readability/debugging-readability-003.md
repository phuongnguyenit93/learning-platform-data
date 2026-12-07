# Đọc stack trace của lambda và truy tìm phép biến đổi gây lỗi

Trong lập trình hàm với Java, một pipeline có thể trông rất ngắn:

```java
List<Integer> values = rawValues.stream()
    .map(String::trim)
    .map(Integer::parseInt)
    .filter(n -> n > 0)
    .collect(Collectors.toList());
```

Nhưng khi một phần tử có giá trị `"N/A"`, chương trình có thể ném `NumberFormatException`. Stack trace lúc đó không chỉ chứa code nghiệp vụ; nó còn có những khung như `ReferencePipeline`, `Spliterators`, `ReduceOps`, hoặc tên phương thức do compiler tạo: `lambda$...`. Người mới đọc dễ đổ lỗi cho dòng `collect(...)` ở cuối, mặc dù **phép biến đổi gây lỗi là `Integer::parseInt` ở một stage phía trước**.

Bài này hướng dẫn cách đọc thông tin đó như một bản đồ thực thi. Ta sẽ tập trung vào **đối chiếu stack trace với chuỗi phép biến đổi**, thay vì chỉ thêm `try/catch` cho exception biến mất. Tư duy **hàm thuần, dữ liệu bất biến, hợp thành và tác dụng phụ có kiểm soát** sẽ giúp tái hiện, chia nhỏ và truy vết lỗi; đồng thời Java Stream, `Optional` và `CompletableFuture` đem đến những giới hạn cần hiểu về tính lười và ranh giới bất đồng bộ.

**Ngữ cảnh:** chương **Gỡ lỗi và khả năng đọc**, module **FUNCTIONAL_PROGRAMMING**. Các ví dụ chính dùng Java 8 trở lên. Những stack trace hiển thị chỉ là **minh họa hình dạng**: tên phương thức, số dòng, lớp nội bộ và thông tin module thực tế phụ thuộc JDK, compiler, phiên bản thư viện và cách chạy. Đừng kiểm thử logic bằng cách so khớp nguyên văn mọi dòng stack trace.

## Mục tiêu học tập

Sau bài, người học có thể:

1. Xác định **loại exception, thông điệp, điểm ném, call stack, `Caused by` và `Suppressed`**.
2. Giải thích tên phương thức `lambda$...`, method reference và các khung nội bộ Stream trong một stack trace Java.
3. Phân biệt **dòng kích hoạt đánh giá** ở terminal operation với **stage thật sự ném lỗi**.
4. Đọc được đường chạy `filter → map → flatMap → collect` theo dữ liệu và xác định phần tử gây lỗi.
5. Giảm một pipeline dài thành những phép biến đổi **được đặt tên và kiểm thử độc lập**.
6. Thiết kế lỗi có ngữ cảnh nhưng **giữ nguyên `cause`**, không biến mọi lỗi thành `null` hoặc `Optional.empty()`.
7. Hiểu sự khác nhau giữa lỗi trong Stream tuần tự, parallel stream và `CompletableFuture`.
8. Dùng logging, debugger và phép bọc callback có kiểm soát mà không tạo tác dụng phụ làm thay đổi ngữ nghĩa nghiệp vụ.
9. Nhận diện giới hạn của `peek`, lazy evaluation, `findFirst`, `count`, short-circuit và đánh giá lặp lại.
10. Phân biệt lỗi phần tử, lỗi dữ liệu đầu vào, lỗi chương trình và lỗi ở boundary I/O.
11. Xây một quy trình tái hiện lỗi xác định bằng test, dữ liệu bất biến và thông tin chẩn đoán đủ dùng.
12. Áp dụng checklist để khoanh vùng lỗi mà không làm rò rỉ dữ liệu nhạy cảm hoặc che giấu nguyên nhân.

## 1. Stack trace trả lời câu hỏi gì?

Khi có một exception Java chưa được xử lý, runtime thường in thông tin dạng:

```text
Exception in thread "main" java.lang.NumberFormatException:
    For input string: "N/A"
    at java.base/java.lang.NumberFormatException.forInputString(...)
    at java.base/java.lang.Integer.parseInt(...)
    at com.example.ImportJob.lambda$parse$0(ImportJob.java:42)
    at java.base/java.util.stream.ReferencePipeline$3$1.accept(...)
    ...
    at com.example.ImportJob.parse(ImportJob.java:45)
    at com.example.ImportJob.main(ImportJob.java:18)
```

Trong minh họa, `...` đại diện cho những khung chưa liệt kê. Stack trace cho biết **lời gọi nào đang hoạt động khi exception được tạo/ném và đi qua các lời gọi nào**, không nhất thiết cung cấp toàn bộ **lịch sử dữ liệu** đã đi qua pipeline.

Đọc từ trên xuống dưới:

- `java.lang.NumberFormatException`: loại lỗi thực tế.
- `For input string: "N/A"`: thông điệp giúp nhận diện đầu vào hỏng.
- `Integer.parseInt(...)`: thao tác thư viện phát hiện không chuyển được chuỗi thành số.
- `ImportJob.lambda$parse$0(ImportJob.java:42)`: phương thức/lambda trong mã ứng dụng đưa dữ liệu tới parser.
- `ReferencePipeline...accept(...)`: khung của cơ chế thực thi Stream.
- `ImportJob.parse(ImportJob.java:45)`: vị trí bên ngoài đang chạy terminal operation.
- `main(...)`: entry point ở tầng trên.

**Điểm quan trọng:** stack trace gợi ra đường thực thi và vị trí ném lỗi. Nó **không tự chứng minh nguồn gốc dữ liệu `"N/A"`**, không khẳng định thứ tự mọi callback đã chạy, và không báo những phần tử đã bị xử lý thành công trước đó.

## 2. Bốn câu hỏi phải trả lời trước khi sửa code

Với một lỗi trong pipeline, đặt bốn câu hỏi:

1. **Điều gì bị ném?** Loại exception và `message` chính xác là gì?
2. **Nó được ném ở đâu?** Khung mã ứng dụng gần điểm ném nhất nằm ở file và dòng nào?
3. **Stage nào đang chạy?** `map`, `filter`, `flatMap`, `sorted`, terminal operation hay callback async?
4. **Giá trị đầu vào nào đi vào stage ấy?** Có thể tái hiện bằng một phần tử nhỏ hoặc một snapshot bất biến không?

Quy trình đi từ dấu vết kỹ thuật tới dữ liệu nghiệp vụ:

```mermaid
flowchart TD
    A["Exception / stack trace"] --> B["Loại lỗi và cause gốc"]
    B --> C["Khung mã ứng dụng và số dòng"]
    C --> D["Stage: map/filter/flatMap/collector"]
    D --> E["Giá trị đi vào stage"]
    E --> F["Test thuần với input tối thiểu"]
    F --> G["Sửa quy tắc hoặc validation"]
    G --> H["Kiểm tra pipeline và boundary"]
```

Đừng bắt đầu bằng việc **xóa thông báo lỗi**, thêm `catch (Exception e) { return null; }` hoặc đoán rằng `parallelStream` là nguồn gốc của mọi vấn đề.

## 3. Phân biệt exception header, stack frame và nguyên nhân

Một stack trace thường có ba lớp thông tin:

| Thành phần | Ví dụ | Cách hiểu |
| --- | --- | --- |
| Exception class | `NumberFormatException` | Kiểu thất bại |
| Exception message | `For input string: "N/A"` | Dữ kiện do exception cung cấp |
| Stack frame | `ImportJob.lambda$parse$0(ImportJob.java:42)` | Vị trí thực thi trong call stack |
| Cause chain | `Caused by: ...` | Exception nền đã được bọc |
| Suppressed | `Suppressed: IOException` | Lỗi phụ đi kèm exception chính |
| Async wrapper | `CompletionException` | Lớp bao của lỗi bất đồng bộ |
| Native/runtime frame | `ReferencePipeline...accept` | Chi tiết cơ chế thư viện |

Một **stack frame** được hiểu ở mức:

```text
fully.qualified.ClassName.methodName(FileName.java:lineNumber)
```

Trong Java 9+, phần trước class đôi khi có **tên module**, ví dụ `java.base/`. Phần `lineNumber` cần thông tin dòng từ class file và có thể là `Unknown Source` nếu không có metadata phù hợp.

**Mẹo đọc:** phân biệt **nơi exception bắt nguồn** và **nơi nó nổi lên khiến chương trình dừng**. Với Stream lười, hai vị trí thường không nằm cùng một dòng code.

## 4. `lambda$...` là tên gì?

Với Java 8, compiler có thể tạo phương thức phục vụ thân lambda, có tên dạng:

```text
OrderPipeline.lambda$process$0(OrderPipeline.java:37)
```

Một lambda:

```java
orders.stream()
    .map(order -> normalize(order.code()))
    .collect(Collectors.toList());
```

có thể hiện dưới dạng frame `lambda$process$0`. Phần tên gợi rằng lambda nằm trong một phương thức như `process`; hậu tố số là **chi tiết triển khai** và không ổn định khi bạn thêm/xóa lambda hoặc thay compiler.

**Không nên suy ra:**

- `$0` nghĩa là phần tử đầu tiên.
- `$1` nghĩa là stage thứ hai trong pipeline.
- Mỗi lambda luôn có một phương thức với tên cố định.
- Chỉ cần tìm `$0` là biết chắc nguồn lỗi.

Tên method do compiler tạo, cách tổ chức lambda object và runtime call site có thể thay đổi. **Số dòng trong mã ứng dụng, ngữ cảnh source và loại exception quan trọng hơn hậu tố synthetic.**

### Method reference có thể hiện khác lambda viết tường minh

Hai cách:

```java
.map(Integer::parseInt)
```

và:

```java
.map(text -> Integer.parseInt(text))
```

có ngữ nghĩa tương tự cho input hợp lệ, nhưng **hình dạng stack trace có thể khác**. Method reference có thể dẫn tới frame thư viện `Integer.parseInt` và các frame Stream mà không có frame `lambda$...` trong source do bạn viết. Lambda tường minh thường tạo một vị trí source thuận tiện hơn để đặt breakpoint.

Không thay toàn bộ method reference bằng lambda chỉ để “làm đẹp” trace. Hãy đặt tên các bước nghiệp vụ và dùng instrumentation có chủ đích khi cần.

## 5. Những frame Stream nội bộ nói điều gì?

Một stack trace của pipeline tuần tự có thể chứa:

```text
java.util.stream.ReferencePipeline$3$1.accept(...)
java.util.stream.ReferencePipeline$2$1.accept(...)
java.util.ArrayList$ArrayListSpliterator.forEachRemaining(...)
java.util.stream.AbstractPipeline.copyInto(...)
java.util.stream.AbstractPipeline.wrapAndCopyInto(...)
java.util.stream.ReduceOps$ReduceOp.evaluateSequential(...)
java.util.stream.AbstractPipeline.evaluate(...)
java.util.stream.ReferencePipeline.collect(...)
```

Các tên trên chỉ minh họa. Nội bộ JDK có thể đổi giữa các phiên bản; không nên **đoán rằng `$3` luôn là `map`** hoặc `$2` luôn là `filter` mà không đối chiếu source JDK cụ thể.

Ta có thể đọc **vai trò tổng quát**:

- `Spliterator`: cơ chế đi qua/phân chia nguồn.
- `Sink.accept`/`ReferencePipeline...accept`: một phần tử đang được chuyển qua stage.
- `AbstractPipeline`: xây dựng/thực thi pipeline.
- `ReduceOps`, `FindOps`, `ForEachOps`: các terminal operation tương ứng tùy đường chạy.
- `collect`, `reduce`, `findFirst`, `forEach`: nơi có yêu cầu thực hiện pipeline.

**Thực hành hữu ích:** khi thấy nhiều frame JDK, tìm **frame mã ứng dụng gần điểm ném lỗi nhất** rồi đối chiếu với stage. Đừng mất thời gian sửa `ReferencePipeline` vì nó xuất hiện trong trace.

## 6. Lazy evaluation: stage khai báo trước, chạy ở terminal

Một pipeline Stream thường đánh giá **lười** các thao tác trung gian:

```java
Stream<Integer> pipeline = raw.stream()
    .map(Integer::parseInt)
    .filter(n -> n > 0);

// Chưa tiêu thụ Stream.
List<Integer> result = pipeline.collect(Collectors.toList());
```

Giả sử `raw = ["10", "N/A", "30"]`. Exception thường xuất hiện khi terminal `collect(...)` bắt đầu duyệt, không phải tại dòng gán `pipeline`.

Sơ đồ:

```mermaid
sequenceDiagram
    participant App as Application
    participant Stream as Stream pipeline
    participant Mapper as Integer.parseInt
    App->>Stream: Tạo map/filter
    Note over Stream: Chưa duyệt phần tử
    App->>Stream: collect(...)
    Stream->>Mapper: parseInt("10")
    Mapper-->>Stream: 10
    Stream->>Mapper: parseInt("N/A")
    Mapper--xStream: NumberFormatException
    Stream--xApp: Exception lan lên terminal
```

Vì vậy một trace có cả `lambda$...` và `collect(...)` **không có nghĩa `collect` trực tiếp làm hỏng giá trị**. `collect` chỉ kích hoạt phần công việc mà mapper đã mô tả.

### Điều này khác phép gọi eager

```java
List<Integer> parsed = new ArrayList<>();

for (String text : raw) {
    parsed.add(Integer.parseInt(text));
}
```

Trong vòng lặp mệnh lệnh, lỗi được ném ngay tại vòng lặp tương ứng. Stream thường chuyển thời điểm đánh giá sang terminal, nhưng phép parse gây lỗi vẫn là **cùng một phép tính**.

## 7. Terminal operation không nhất thiết duyệt mọi phần tử

Không phải cứ có terminal là mọi callback đều chạy một lần cho mỗi phần tử.

```java
List<String> raw = Arrays.asList("10", "N/A", "30");

Optional<Integer> first = raw.stream()
    .map(Integer::parseInt)
    .findFirst();
```

Với nguồn List có encounter order và pipeline tuần tự, `findFirst()` có thể trả `Optional.of(10)` mà **không đánh giá `"N/A"`**. Nhưng:

```java
List<Integer> all = raw.stream()
    .map(Integer::parseInt)
    .collect(Collectors.toList());
```

cần các kết quả của toàn bộ nguồn nên sẽ gặp `"N/A"`.

Điều này có nghĩa:

- Cùng mapper có thể “không lỗi” với một terminal và lỗi với terminal khác.
- Đổi thứ tự stage `limit`/`filter` có thể thay những phần tử được đánh giá.
- Trên parallel stream, công việc có thể được lên lịch cho nhiều phần tử; **đừng dựa vào số lần callback để ghi hiệu ứng nghiệp vụ**.
- `count()` có thể tận dụng đặc tính kích thước nguồn để không gọi mapper khi không cần giá trị mapper; đừng dùng side effect của `map`/`peek` làm bộ đếm bắt buộc.

**Đọc trace cùng với terminal và điều kiện short-circuit**; không kết luận “mapper không có lỗi” chỉ vì một lần `findFirst()` thành công.

## 8. Lỗi thuộc phần tử hay thuộc công thức?

Với phép parse:

```java
Integer.parseInt("12");  // Thành công
Integer.parseInt("N/A"); // NumberFormatException
```

Ta cần phân biệt:

- **Dữ liệu không hợp lệ nhưng dự kiến:** nhập chữ vào trường chỉ nhận số.
- **Bug của phép biến đổi:** dùng `substring` với index sai, chia cho 0 do sai công thức.
- **Sai hợp đồng giữa các stage:** stage trước tạo `null`, stage sau gọi method trên `null`.
- **Hiệu ứng môi trường:** mapper gọi DB/HTTP, nhận timeout hoặc exception I/O.
- **Race condition:** callback đọc object mutable bị thread khác sửa.

Các nhóm này có cách xử lý khác nhau. Dữ liệu không hợp lệ có thể được xác thực và trả lỗi có cấu trúc. Bug nên được sửa tại phép biến đổi. I/O cần xử lý tại boundary. Race cần bảo đảm snapshot hoặc đồng bộ.

**Không đổi tất cả exception thành `Optional.empty()`**: “không có dữ liệu hợp lệ” và “database đang hỏng” không phải một kết quả nghiệp vụ.

## 9. Từ trace tới một phần tử gây lỗi

Một pipeline dài thường làm mất dấu giá trị đầu vào:

```java
List<Long> totals = rows.stream()
    .map(String::trim)
    .map(String::toUpperCase)
    .map(CsvRow::parse)
    .map(Invoice::totalCents)
    .collect(Collectors.toList());
```

`CsvRow` và `Invoice` là kiểu giả định. Nếu trace chỉ ra `NumberFormatException` trong `CsvRow.parse`, chưa biết chính xác hàng nào gây lỗi nếu không có thông tin đầu vào.

Có thể tách thành một function có context:

```java
static Invoice parseRow(String raw, int rowIndex) {
    try {
        return CsvRow.parse(raw.trim());
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException(
            "Invalid numeric field at row=" + rowIndex,
            ex
        );
    }
}
```

**Giữ nguyên `ex` làm cause** để caller có thể đọc `Caused by: NumberFormatException` và stack trace gốc. Thông điệp ngoài thêm **vị trí dòng**, không cần in toàn bộ dữ liệu có thể nhạy cảm.

Trong hệ thống nhận dữ liệu từ người dùng, ghi `rowIndex`/mã bản ghi/loại trường thường an toàn và hữu ích hơn ghi toàn bộ payload.

## 10. Đừng bọc exception mà làm mất nguyên nhân

Sai:

```java
try {
    return parse(raw);
} catch (Exception ex) {
    throw new IllegalStateException("Import failed");
}
```

Vì bỏ `ex`, caller chỉ thấy wrapper mới và không còn `Caused by` dẫn về exception gốc.

Tốt hơn:

```java
try {
    return parse(raw);
} catch (NumberFormatException ex) {
    throw new IllegalArgumentException(
        "Import failed at field=quantity",
        ex
    );
}
```

Những điều cần cân nhắc:

1. Chỉ bắt loại lỗi **mà boundary này biết cách diễn giải**.
2. Thông điệp thêm ngữ cảnh có cấu trúc như stage, row ID, field.
3. Giữ cause gốc.
4. Không bọc cùng một lỗi ở mọi tầng thành nhiều message lặp lại.
5. Không log nguyên stack trace rồi rethrow ở tất cả tầng: có thể tạo bản ghi trùng.
6. Không bắt `Throwable` hoặc `Error` để “nuốt hết” lỗi hạ tầng nghiêm trọng.

### Cause chain là gì?

Ví dụ:

```text
java.lang.IllegalArgumentException:
    Import failed at field=quantity, row=18
    at app.ImportService.parseRow(ImportService.java:72)
    ...
Caused by: java.lang.NumberFormatException:
    For input string: "N/A"
    at java.lang.Integer.parseInt(Integer.java:...)
    at app.CsvRow.parse(CsvRow.java:35)
    ...
```

Đọc từ ngoài vào trong: wrapper nói **hành động nghiệp vụ thất bại**, cause nói **lỗi kỹ thuật cụ thể**. Dấu `... 5 more` trong trace Java nghĩa là các frame chung với trace bao ngoài được rút gọn, **không phải thông tin bị mất**.

## 11. Đặt tên stage để stack trace dễ đọc hơn

Một pipeline ngắn ban đầu có thể viết:

```java
List<Order> result = raw.stream()
    .map(x -> parse(x))
    .map(x -> enrich(x))
    .filter(x -> allowed(x))
    .collect(Collectors.toList());
```

Nhưng nếu từng lambda dài hàng chục dòng, khi lỗi xảy ra trace thường chỉ cung cấp tên `lambda$...` và **dòng trong lambda**, còn người đọc phải xác định nó thuộc phép biến đổi nào.

Một cách tổ chức:

```java
List<Order> result = raw.stream()
    .map(OrderParser::parse)
    .map(OrderEnricher::enrich)
    .filter(OrderPolicy::allowed)
    .collect(Collectors.toList());
```

Trong đó các lớp/phương thức là thành phần miền giả định. Khi một exception xuất hiện ở `OrderParser.parse`, tên khung dễ truyền đạt **giai đoạn nghiệp vụ** hơn một lambda ẩn danh khổng lồ.

Không phải lúc nào tên trong trace cũng hiện đúng lời gọi method reference; **debugger và source code** vẫn cần được đối chiếu. Tuy vậy, việc đặt tên method làm cho những bước riêng **có thể test trực tiếp** và làm rõ hợp đồng ở cấp mã.

### Khi nào giữ lambda tường minh?

Với biểu thức đơn giản:

```java
.filter(n -> n > 0)
.map(n -> n * n)
```

lambda thường rõ hơn một loạt helper nhỏ chỉ để đổi tên. Nhưng khi đoạn xử lý có validation, branch, exception hoặc gọi hệ thống ngoài, **hàm có tên và test riêng** thường đáng giá.

Đừng đặt `step1`, `step2`, `transform2` nếu có thể dùng tên miền như `parseQuantity`, `normalizeSku`, `calculateTax`.

## 12. Đọc lỗi trong `map`: mapper nào là thủ phạm?

Ví dụ:

```java
List<String> values = Arrays.asList(
    "  3 ",
    "  8 ",
    " N/A "
);

List<Integer> doubled = values.stream()
    .map(String::trim)
    .map(Integer::parseInt)
    .map(n -> n * 2)
    .collect(Collectors.toList());
```

Với `" N/A "`, trình tự:

```text
raw = " N/A "
  -> trim            = "N/A"
  -> parseInt         = exception
  -> n * 2            không được gọi cho phần tử này
  -> collect          đang kích hoạt xử lý
```

Đọc trace nên suy ra **stage parse**, không phải stage nhân đôi. Nếu source line trỏ về `map(Integer::parseInt)`, đó là vị trí phù hợp để kiểm tra cả đầu ra của `trim` và hợp đồng parser.

### Biện pháp chẩn đoán ít xâm lấn

Tách parser thành một hàm:

```java
static int parseQuantity(String raw) {
    try {
        return Integer.parseInt(raw);
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException(
            "quantity must be a valid integer",
            ex
        );
    }
}
```

Sau đó:

```java
.map(MyParser::parseQuantity)
```

Hàm parser có thể test độc lập với `"3"`, `"N/A"`, `""`, `"2147483648"` và các đầu vào khác. `MyParser` là class giả định chứa `parseQuantity`.

**Không cần thêm `try/catch` quanh mọi `map` nếu lỗi đã đủ rõ**. Mục tiêu là cung cấp ngữ cảnh khi lỗi đi qua một **ranh giới có ý nghĩa**, không biến stack trace thành chuỗi wrapper dài.

## 13. Đọc lỗi trong `filter`: predicate cũng có thể ném exception

Một predicate không bắt buộc chỉ trả `true`/`false` bình thường:

```java
List<User> active = users.stream()
    .filter(user -> user.status().equals("ACTIVE"))
    .collect(Collectors.toList());
```

Nếu `user.status()` trả `null`, câu lệnh `.equals` gây `NullPointerException`.

Ở đây `User` là kiểu giả định. Stack trace có thể chỉ đến thân lambda trong `filter`, đi qua khung nội bộ `ReferencePipeline...accept`, rồi đến terminal.

Cách sửa **phụ thuộc hợp đồng**:

```java
.filter(user -> "ACTIVE".equals(user.status()))
```

Cách này biến `null` thành `false`; hợp lý nếu trạng thái rỗng được xem là “không active”. Nhưng nếu `null` là **dữ liệu bẩn phải báo lỗi**, việc trả `false` sẽ che mất sự cố.

Một lựa chọn giữ lỗi:

```java
static boolean isActive(User user) {
    String status = Objects.requireNonNull(
        user.status(),
        "user.status must not be null"
    );
    return status.equals("ACTIVE");
}
```

**Đừng chỉ thay hướng gọi `.equals` vì tránh NPE rồi coi bài toán hoàn tất**. Quyết định có nên **bỏ phần tử lỗi, trả validation error hay dừng pipeline** cần được xác định theo yêu cầu nghiệp vụ.

## 14. `flatMap`: trace có thể đi qua nhiều tầng Stream

Một `flatMap` thường nhận một phần tử và trả **một Stream mới**:

```java
List<String> tokens = lines.stream()
    .flatMap(line -> Arrays.stream(line.split(",")))
    .map(String::trim)
    .collect(Collectors.toList());
```

Khi một callback bên trong nhánh `flatMap` ném lỗi, stack trace có thể chứa nhiều khung xử lý Stream, bởi pipeline ngoài đang duyệt một pipeline con.

Ví dụ phác thảo:

```java
List<Long> amounts = documents.stream()
    .flatMap(document -> document.rows().stream())
    .map(row -> parseAmount(row.amountText()))
    .collect(Collectors.toList());
```

`Document`, `Row` và `parseAmount` là các thành phần giả định. Nếu `parseAmount` thất bại, nên xác định:

- **Document** nào sinh ra Row đó?
- **Row** có ID hoặc vị trí nào?
- `amountText()` đã được chuẩn hóa chưa?
- Lỗi nằm ở bước **mở rộng dữ liệu** hay **đọc số**?

Một giải pháp là giữ ngữ cảnh qua dữ liệu trung gian:

```java
final class LocatedRow {
    final String documentId;
    final int rowIndex;
    final String rawAmount;

    LocatedRow(
        String documentId,
        int rowIndex,
        String rawAmount
    ) {
        this.documentId = documentId;
        this.rowIndex = rowIndex;
        this.rawAmount = rawAmount;
    }
}
```

Sau đó `flatMap` trả `Stream<LocatedRow>`, thay vì loại bỏ ID nguồn quá sớm. Một mapper có thể báo `documentId` và `rowIndex` khi parse lỗi.

**Nguyên tắc:** khi tách một phần tử thành nhiều phần tử, giữ **provenance** (thông tin nguồn gốc) đủ lâu để truy vết những bước biến đổi có thể thất bại.

## 15. Lỗi trong `Optional.map` và `flatMap`

`Optional` thường dùng để xử lý dữ liệu có thể vắng mặt:

```java
Optional<Integer> result = input
    .map(String::trim)
    .map(Integer::parseInt);
```

Nếu `input = Optional.empty()`, các mapper không chạy và `result` rỗng. Nếu `input = Optional.of("N/A")`, `parseInt` vẫn ném `NumberFormatException`; `Optional.map` **không tự bắt mọi exception**.

Một cạm bẫy khác:

```java
Optional<String> out = input.map(x -> null);
```

Với input có giá trị, `Optional.map` xử lý kết quả `null` như `Optional.empty()`. Nếu muốn phân biệt **“mapper lỗi khi trả null”** với **“không có dữ liệu”**, một API khác hoặc validation tường minh sẽ phù hợp hơn.

### `Optional.flatMap` đòi callback trả `Optional` không null

```java
Optional<String> out = input.flatMap(
    x -> null
);
```

Với `input` có giá trị, callback `flatMap` trả `null` sẽ gây `NullPointerException`, thay vì được chuyển thành `Optional.empty()` như `map`.

Lỗi này nằm ở **hợp đồng callback**: `flatMap` yêu cầu mapper trả một `Optional` khác `null`.

### Lỗi của `orElseThrow`

```java
User user = users.findById(id)
    .orElseThrow(() ->
        new IllegalArgumentException("Unknown user: " + id)
    );
```

`User`, `users` và `id` là các thành phần giả định. Nếu exception ném ở `orElseThrow`, lỗi không có nghĩa mapper trước đó ném; nó có thể là **trạng thái Optional rỗng** được chủ động chuyển thành exception.

Cần xem sự vắng mặt có phải **kết quả nghiệp vụ dự kiến** hay biểu hiện của lỗi dữ liệu/logic upstream.

## 16. Lỗi trong collector có thể không xuất phát từ mapper

Không phải mọi lỗi hiện tại terminal operation đều do `map`.

Ví dụ `Collectors.toMap` không được chỉ định cách xử lý duplicate key:

```java
Map<String, User> byEmail = users.stream()
    .collect(Collectors.toMap(
        User::email,
        Function.identity()
    ));
```

Nếu hai `User` có cùng email, Collector có thể ném `IllegalStateException` vì **khóa trùng**.

Ví dụ trace rút gọn:

```text
java.lang.IllegalStateException: Duplicate key ...
    at java.util.stream.Collectors...
    at java.util.stream.ReduceOps...
    at java.util.stream.ReferencePipeline.collect(...)
    at app.UserImport.load(UserImport.java:52)
```

Tùy phiên bản JDK, thông điệp về duplicate key có thể khác; không nên viết code phụ thuộc vào nguyên văn message. **Stage gây thất bại lúc này là collector**, không phải một mapper parse số.

Cách xử lý:

```java
Map<String, User> byEmail = users.stream()
    .collect(Collectors.toMap(
        User::email,
        Function.identity(),
        (first, second) -> {
            throw new IllegalArgumentException(
                "Duplicate email in input"
            );
        }
    ));
```

Ví dụ này **chỉ thêm thông điệp miền**, chưa giải quyết nghiệp vụ. Nếu muốn **chọn bản mới nhất**, hãy viết merge policy có luật và tie-breaker rõ, thay vì lấy tùy tiện `first` hoặc `second` khi thứ tự không được bảo đảm.

**Câu hỏi thực sự:** email trùng là lỗi dữ liệu phải báo, hay là tình huống cần kết hợp/chọn record?

## 17. Lỗi trong `sorted`, comparator và giả định sắp xếp

Một phép so sánh có thể ném exception:

```java
List<Order> sorted = orders.stream()
    .sorted(Comparator.comparing(Order::dueDate))
    .collect(Collectors.toList());
```

Nếu `dueDate()` có thể trả `null`, comparator được tạo bằng `comparing` có thể gây NPE khi so sánh, tùy dữ liệu và đường chạy.

Nếu `null` được cho phép và cần nằm cuối:

```java
Comparator<Order> byDueDate =
    Comparator.comparing(
        Order::dueDate,
        Comparator.nullsLast(Comparator.naturalOrder())
    );
```

Ở đây `Order::dueDate` trả kiểu có thứ tự tự nhiên tương ứng, ví dụ `LocalDate`.

Ngoài exception, comparator có thể **sai hợp đồng** (không bắc cầu hoặc bất nhất), khiến sort cho kết quả khó đoán hoặc một số implementation có thể ném:

```text
IllegalArgumentException:
Comparison method violates its general contract!
```

Không nên vội “sửa” bằng cách bắt exception rồi bỏ qua. Hãy kiểm tra những tính chất:

```text
sgn(compare(a,b)) = -sgn(compare(b,a))
Nếu a <= b và b <= c thì a <= c
Các giá trị bằng nhau được xử lý nhất quán
```

Đây là ví dụ của **kiểm thử luật** trong lập trình hàm: tách comparator thành hàm có thể kiểm tra qua dữ liệu nhỏ, thay vì phụ thuộc toàn bộ pipeline để phát hiện lỗi.

## 18. Lỗi `reduce` và accumulator có trạng thái

Một pipeline:

```java
int sum = numbers.stream()
    .reduce(0, Integer::sum);
```

dễ suy luận bởi có phép cộng với identity phù hợp trên miền số đang xét. Nhưng:

```java
int result = numbers.parallelStream()
    .reduce(0, (a, b) -> a - b);
```

phép trừ **không kết hợp** và `0` không là identity hai phía. Kết quả có thể khác theo cách chia/gộp, dù **không có exception**.

Một lỗi nữa là dùng `reduce` để sửa một list dùng chung:

```java
List<Integer> accumulated = numbers.parallelStream()
    .reduce(
        new ArrayList<Integer>(),
        (acc, n) -> {
            acc.add(n);
            return acc;
        },
        (a, b) -> {
            a.addAll(b);
            return a;
        }
    );
```

Mẫu này phá các điều kiện của reduction khi identity mutable có thể được tái sử dụng và bị sửa. Nó có thể gây lỗi dữ liệu/race và stack trace không nhất thiết có ngoại lệ rõ ràng.

Thay bằng:

```java
List<Integer> accumulated = numbers.parallelStream()
    .collect(Collectors.toList());
```

**Không phải lỗi nào trong pipeline cũng sinh stack trace**. Nếu output bị sai âm thầm, việc kiểm thử luật `identity`, `associativity`, không chia sẻ mutable state và bất biến đầu ra mới là công cụ tìm lỗi.

## 19. Parallel stream: trace có thể xuất hiện ở worker thread

Với:

```java
List<Integer> parsed = raw.parallelStream()
    .map(Integer::parseInt)
    .collect(Collectors.toList());
```

khi mapper ném lỗi, runtime có thể chạy phần việc ở một thread thuộc pool; trace thực tế có thể chứa `ForkJoinTask`, `ForkJoinPool` và các khung chia công việc, hoặc exception được chuyển tiếp về caller terminal.

Hình dạng minh họa:

```text
java.lang.NumberFormatException: ...
    at java.lang.Integer.parseInt(...)
    at app.ImportJob.lambda$parseParallel$0(...)
    at java.util.stream.ReferencePipeline...
    at java.util.concurrent.ForkJoinTask...
```

Tùy JDK và đường chạy, exception có thể được **bọc hoặc trình bày khác**, và các phần việc khác có thể đã bắt đầu khi một phần việc thất bại.

**Đừng suy ra:**

- Phần tử in cuối log là phần tử gây lỗi.
- Exception đầu tiên về caller là lỗi duy nhất từng xảy ra.
- Các callback khác chưa được thực thi.
- Có thể tái hiện thứ tự log của mọi worker.
- Đổi sang tuần tự là giải pháp cuối cùng cho một race.

### Một kỹ thuật khoanh vùng

Nếu có thể tái hiện cùng snapshot:

```java
List<Integer> sequential = raw.stream()
    .map(Integer::parseInt)
    .collect(Collectors.toList());
```

Việc chuyển sang `stream()` có thể giúp trace và thứ tự xử lý **dễ theo dõi hơn**, nhưng nếu lỗi **chỉ xuất hiện do chia sẻ mutable state**, việc chuyển sang tuần tự có thể làm race **biến mất tạm thời**. Cần giữ test song song và sửa nguyên nhân thật ở dữ liệu/callback.

## 20. Log và `peek`: dùng để quan sát, không để điều khiển nghiệp vụ

Một cách điều tra thường gặp:

```java
List<Integer> result = raw.stream()
    .peek(s -> logger.debug("raw={}", s))
    .map(Integer::parseInt)
    .collect(Collectors.toList());
```

`logger` là logging API giả định. Lệnh `peek` có thể hữu ích để **quan sát tạm thời** phần tử đi qua một stage, nhưng:

- Stream là **lười**: chưa có terminal thì `peek` không bắt buộc chạy.
- Một số pipeline/terminal có thể **bỏ qua việc duyệt stage** nếu kết quả không phụ thuộc nó, ví dụ đếm trên nguồn biết kích thước.
- Parallel stream không bảo đảm thứ tự log theo encounter order.
- Nếu message làm lộ dữ liệu riêng tư, instrumentation trở thành vấn đề bảo mật.
- Log có thể tự ném lỗi trong một số đường xử lý đặc biệt hoặc gây overhead lớn.
- `peek` không bảo đảm callback đúng một lần cho mỗi phần tử theo mọi biến đổi pipeline.

**Không dùng `peek` để ghi audit, gửi thông báo, thu tiền hoặc thiết lập dữ liệu bắt buộc.** Những hành động ấy cần orchestration rõ tại boundary.

### Đoạn log có mục đích

Nếu cần log bước parse, đặt sau validation hoặc trong một wrapper có **ngữ cảnh có cấu trúc**:

```java
static int parseWithContext(
    String stage,
    String recordId,
    String text
) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException(
            "stage=" + stage + ", recordId=" + recordId,
            ex
        );
    }
}
```

Ở đây `recordId` nên là mã ổn định không nhạy cảm, hoặc đã được biến đổi để tránh tiết lộ thông tin.

**Instrumentation không nên vô tình thay logic**: tránh tự sửa input, gọi lại mapper để “xem giá trị” hoặc kiểm tra một supplier có side effect làm tăng số lần thực hiện.

## 21. Làm sao giữ thông tin nguồn gốc khi dữ liệu đổi kiểu?

Trong pipeline:

```text
String dòng thô
  -> Invoice
  -> Money
  -> Long tổng tiền
```

Sau khi trở thành `Long`, một lỗi ở collector có thể khó truy ra **dòng thô nào** đã tạo số đó.

Một lựa chọn là bao dữ liệu trung gian bằng thông tin nguồn:

```java
final class Located<T> {
    final String sourceId;
    final long lineNumber;
    final T value;

    Located(String sourceId, long lineNumber, T value) {
        this.sourceId = sourceId;
        this.lineNumber = lineNumber;
        this.value = value;
    }

    <R> Located<R> map(Function<? super T, ? extends R> f) {
        return new Located<>(
            sourceId,
            lineNumber,
            f.apply(value)
        );
    }
}
```

Nếu `f` thuần và `value` ổn định, `Located.map` giữ thông tin nguồn mà không cần log mỗi stage:

```java
Located<String> raw = new Located<>("file-A", 18, "42");

Located<Integer> parsed = raw.map(Integer::parseInt);
```

Nếu mapper có thể ném exception, cần một lớp **điểm bắt lỗi có mục đích** để thêm `sourceId`/`lineNumber` khi bọc cause, hoặc mô hình hóa lỗi thành giá trị.

### Đánh đổi

- Metadata được giữ lâu hơn, có **chi phí bộ nhớ và API**.
- Tên `sourceId` có thể nhạy cảm; cần chính sách logging phù hợp.
- `Located<T>` không biến mapper có I/O thành thuần.
- Đừng tạo một wrapper phức tạp nếu hệ thống đơn giản và stack trace đã đủ để chẩn đoán.

**Giữ provenance khi nó giúp truy vết và bảo đảm hợp đồng**, không phải chỉ để tăng số lớp.

## 22. Lỗi dữ liệu có cấu trúc tốt hơn nuốt exception

Nếu lỗi parse là điều **dự kiến thường gặp** trong import, một pipeline fail-fast bằng `NumberFormatException` có thể không phù hợp. Thay vì nuốt lỗi:

```java
List<Integer> values = rows.stream()
    .map(row -> {
        try {
            return Integer.parseInt(row);
        } catch (NumberFormatException ex) {
            return null; // Che mất lý do và vị trí.
        }
    })
    .collect(Collectors.toList());
```

ta có thể trả **một kiểu kết quả**:

```text
ParseResult<T> =
    Success(T)
  | Failure(code, sourceId, rowIndex)
```

Sau đó:

```text
RawRow -> ParseResult<Invoice>
```

Ứng dụng có thể:

- **Fail-fast:** dừng khi gặp `Failure` đầu tiên.
- **Accumulate:** giữ danh sách lỗi cho người dùng sửa nhiều hàng cùng lúc.
- **Partial success:** dùng kết quả hợp lệ và báo rõ hàng bị từ chối.
- **Retry:** chỉ dành cho hiệu ứng hạ tầng có thể lặp an toàn, không dành cho lỗi dữ liệu cố định.

Việc chọn chính sách phải rõ: `Optional.empty()` không nói tại sao thất bại, còn `Result<T,E>` giúp lưu thông tin nghiệp vụ nếu thiết kế phù hợp.

**Không gom lỗi hệ thống như DB timeout vào “số tiền không hợp lệ”**. Lỗi dữ liệu và lỗi hạ tầng cần đường xử lý khác nhau.

## 23. Các hợp đồng stage giúp xác định nơi lỗi phải được xử lý

Để pipeline dễ debug, hãy ghi rõ đầu vào/đầu ra:

| Stage | Kiểu | Tiền điều kiện | Lỗi mong đợi |
| --- | --- | --- | --- |
| `trim` | `String -> String` | Input không null | Null input nếu vi phạm hợp đồng |
| `parseQuantity` | `String -> Result<Int,ParseError>` | Chuỗi được chuẩn hóa | Số không hợp lệ hoặc tràn |
| `validateQuantity` | `Int -> Result<PositiveInt,ValidationError>` | Có số nguyên | Số lượng không dương |
| `price` | `(PositiveInt, Price) -> Quote` | Giá hợp lệ | Overflow nếu chưa mô hình hóa |
| `save` | `Quote -> Effect` | Quote hợp lệ | Timeout, lỗi DB, conflict |

Viết stage như một hàm có **hợp đồng tường minh** giúp phân biệt:

- Input đã hỏng từ stage trước.
- Stage đang áp sai tiền điều kiện.
- Chính sách lỗi chưa được mô hình hóa.
- I/O đã bị trộn vào phép tính thuần.

Đặc biệt, việc đưa **validation trước phép toán nguy hiểm** thường hiệu quả hơn việc để exception ném ngẫu nhiên rồi cố diễn giải stack trace.

## 24. `CompletableFuture`: stack trace có hai thời điểm

Với Stream tuần tự, một terminal operation thường kích hoạt đánh giá ngay trên luồng gọi hiện tại. Với `CompletableFuture`, một bước có thể được **đăng ký ở thread A** nhưng **thực thi ở thread B** sau đó.

```java
CompletableFuture<Integer> future =
    CompletableFuture.supplyAsync(() ->
        Integer.parseInt("N/A")
    );
```

Khi tạo `future`, biểu thức lambda được cung cấp cho một tác vụ bất đồng bộ. Lỗi xảy ra ở **lúc worker chạy supplier**, không phải nhất thiết ở ngay dòng đăng ký.

Tại điểm nhận kết quả:

```java
int value = future.join();
```

`join()` ném **`CompletionException`** cho thất bại bất đồng bộ dạng exceptional completion (hoặc có thể có các hành vi ngoại lệ đặc biệt như cancellation). `get()` có hợp đồng khác: nó ném **`ExecutionException`** cho lỗi tác vụ, và cũng có `InterruptedException` trong kiểu lỗi checked.

```java
try {
    future.join();
} catch (CompletionException ex) {
    Throwable root = ex.getCause();
    // root thường là NumberFormatException trong ví dụ.
}
```

Một stack trace minh họa:

```text
java.util.concurrent.CompletionException:
    java.lang.NumberFormatException: For input string: "N/A"
    at java.util.concurrent.CompletableFuture...
    at app.AsyncImport.run(AsyncImport.java:49)
Caused by: java.lang.NumberFormatException:
    For input string: "N/A"
    at java.lang.Integer.parseInt(...)
    at app.AsyncImport.lambda$run$0(AsyncImport.java:25)
    at java.util.concurrent.CompletableFuture$AsyncSupply.run(...)
    ...
```

**Điểm chẩn đoán:** `join()` là **nơi caller quan sát lỗi**; `lambda$run$0` và `Integer.parseInt` trong cause có thể là **nơi phép tính thật sự thất bại**.

Không mặc định `CompletionException` luôn có đúng một lớp cause hoặc mọi `CompletionException` đều phải được bóc đi; library và code của bạn có thể bọc lỗi nhiều tầng.

## 25. `thenApply`, `thenCompose`, `handle` và nơi phát sinh lỗi

Một chuỗi bất đồng bộ:

```java
CompletableFuture<RawOrder> source = gateway.load(orderId);

CompletableFuture<Long> result = source
    .thenApply(OrderParser::parse)
    .thenApply(PricingRules::totalCents);
```

Các kiểu `RawOrder`, `OrderParser`, `PricingRules` và `gateway` là thành phần giả định.

Phân biệt ba tình huống:

1. `gateway.load(...)` thất bại: hai `thenApply` **không chạy bình thường**, chuỗi kết quả có thể hoàn tất lỗi.
2. `OrderParser.parse` ném exception: bước tính giá phía sau không được chạy bình thường.
3. `PricingRules.totalCents` ném exception: source và parser có thể đã hoàn tất, lỗi phát sinh tại bước tính giá.

**Đọc `Caused by` và vị trí phương thức nghiệp vụ** thay vì đổ lỗi cho `join()` ở cuối.

### `thenCompose` nối một tác vụ bất đồng bộ khác

```java
CompletableFuture<Quote> issued = gateway.load(orderId)
    .thenCompose(order -> quoteGateway.issue(order));
```

Với callback trả `CompletableFuture<Quote>`, `thenCompose` làm phẳng Future lồng nhau. Nếu `quoteGateway.issue(...)` thất bại, stack trace có thể có khung tại gateway và một chuỗi CompletionException ở nơi join/get; không có bảo đảm một call stack liên tục xuyên mọi mốc async.

### `handle` có thể che lỗi nếu dùng không cẩn thận

```java
CompletableFuture<Integer> result = future.handle(
    (value, error) -> error == null ? value : 0
);
```

Việc trả `0` cho mọi exception **chuyển lỗi thành dữ liệu bình thường**. Điều đó có thể là một fallback có chủ đích, nhưng cũng có thể che lỗi nghiêm trọng như dữ liệu bị mất hoặc DB timeout.

Khi thiết kế recovery, cần phân biệt **loại lỗi nào được phục hồi**, lý do tại sao, và nguồn nào ghi nhận failure. Không nên coi mọi `CompletionException` là lỗi “không tìm thấy dữ liệu”.

## 26. Debug async: giữ ngữ cảnh qua ranh giới scheduling

Với pipeline đồng bộ, call stack thường nối từ caller tới mapper. Với callback chạy sau trên executor, **call stack lúc đăng ký có thể đã kết thúc**; exception trong callback có thể không có frame của nơi đăng ký.

Một phương án là giữ **context data**:

```java
final class ImportContext {
    final String requestId;
    final String stage;

    ImportContext(String requestId, String stage) {
        this.requestId = requestId;
        this.stage = stage;
    }
}
```

Khi tạo tác vụ:

```java
ImportContext ctx =
    new ImportContext("request-123", "parseQuantity");

CompletableFuture<Integer> future =
    CompletableFuture.supplyAsync(() -> {
        try {
            return Integer.parseInt(rawQuantity);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                "requestId=" + ctx.requestId
                    + ", stage=" + ctx.stage,
                ex
            );
        }
    });
```

`rawQuantity` là chuỗi đã nhận từ boundary; chỉ đưa **ID và tên stage** vào message, không ghi toàn bộ thông tin người dùng.

Khi lỗi lên đến caller:

```java
try {
    future.join();
} catch (CompletionException ex) {
    Throwable cause = ex.getCause();
    // Ghi nhận loại lỗi, request ID và bước xử lý
    // trong một điểm logging phù hợp.
}
```

### Correlation ID không thay stack trace

Correlation ID giúp **liên kết các event/log giữa thread hoặc service**. Stack trace giúp tìm **đường ném exception**. Cần cả hai khi sự cố đi qua nhiều asynchronous boundaries.

Nếu hệ thống dùng logging context theo thread, lưu ý **thread pool tái sử dụng thread**: không được giả định thread-local context tự truyền đúng sang callback khác. Phải truyền/khôi phục context có kiểm soát hoặc dùng API context propagation phù hợp.

## 27. `Suppressed`: lỗi phụ khi đóng tài nguyên

Java có trường `Throwable.getSuppressed()` để giữ các exception phụ, đặc biệt dễ gặp trong `try-with-resources`.

Ví dụ:

```java
try (BufferedReader reader =
         Files.newBufferedReader(path)) {

    String first = reader.readLine();
    throw new IllegalStateException("Invalid input");
}
```

`path` là một `Path` đã được chuẩn bị. Nếu trong lúc xử lý ném `IllegalStateException`, đồng thời việc `close()` của reader cũng ném `IOException`, Java thường giữ exception xử lý là **exception chính**, còn lỗi đóng tài nguyên trở thành **suppressed**.

Hình dạng minh họa:

```text
java.lang.IllegalStateException: Invalid input
    at app.ReadJob.process(ReadJob.java:...)
    ...
    Suppressed: java.io.IOException: Close failed
        at app.Resource.close(Resource.java:...)
        ...
```

Khi điều tra:

- Đọc **exception chính** để biết điều gì làm tác vụ thất bại.
- Đọc **suppressed** để nhận ra thất bại bổ sung ở bước dọn dẹp.
- Không bỏ qua lỗi đóng resource trong hệ thống cần độ tin cậy.
- Không lẫn `Suppressed:` với `Caused by:`; một bên là **lỗi phụ**, một bên là **chuỗi nguyên nhân**.

Không phải mọi resource đều ném lỗi ở `close`, và ví dụ `BufferedReader` ở trên chỉ minh họa một tình huống có thể phát sinh suppressed exception, không tuyên bố nó chắc chắn xảy ra.

## 28. Checked exception trong lambda: đừng che mất thông tin

`java.util.function.Function<T,R>` khai báo:

```java
R apply(T value);
```

nên không có `throws IOException`. Vì vậy một lambda trong `Stream.map` không thể trực tiếp truyền một checked exception như `IOException` lên caller mà không có cách xử lý hoặc bọc hợp lệ.

Ví dụ:

```java
List<String> texts = paths.stream()
    .map(path -> Files.readString(path))
    .collect(Collectors.toList());
```

`Files.readString` có từ Java 11 và khai báo checked `IOException`; đoạn trên **không biên dịch** nếu không có xử lý. Với Java 8, có thể dùng `Files.readAllBytes(path)` hoặc `Files.readAllLines(path)` và cũng phải xử lý IOException.

Một phương án Java 8 minh họa bọc có cause:

```java
static List<String> readLines(Path path) {
    try {
        return Files.readAllLines(
            path,
            StandardCharsets.UTF_8
        );
    } catch (IOException ex) {
        throw new UncheckedIOException(
            "Cannot read file at configured input path",
            ex
        );
    }
}
```

`UncheckedIOException` giữ `IOException` là cause, giúp stack trace vẫn có thông tin lỗi gốc. Nhưng **biến checked thành unchecked không làm I/O thuần**; nó chỉ đổi cách lỗi được biểu diễn/truyền đi.

### Chọn kiến trúc theo mục tiêu

Nếu pipeline xử lý nhiều path và cần báo **tất cả file lỗi**, có thể tạo một `Result<Lines,ReadError>` cho mỗi path, rồi thu các lỗi thành danh sách.

Nếu đọc filesystem là một boundary có hiệu ứng lớn, thường rõ hơn khi **đọc ở adapter/application layer**, sau đó truyền snapshot bất biến tới các hàm biến đổi thuần.

**Không dùng `catch (IOException ex) { return Collections.emptyList(); }`** trừ khi “file lỗi phải được coi như file rỗng” thực sự là chính sách nghiệp vụ được cho phép.

## 29. Chương trình Java 8 hoàn chỉnh: tìm bản ghi và stage gây lỗi

Chương trình sau minh họa toàn bộ kỹ thuật:

- Các stage có **tên rõ**.
- Dữ liệu đầu vào và kết quả là value object bất biến ở mức field.
- Bản chạy **fail-fast** giữ cause và bổ sung `rowId`/`stage`.
- Bản chạy **tích lũy lỗi** trả giá trị kết quả thay vì nuốt exception.
- Không phụ thuộc database, logger hay thư viện bên ngoài.

Lưu thành `DebugLambdaPipelineDemo.java`, biên dịch bằng JDK 8+:

```text
javac DebugLambdaPipelineDemo.java
java DebugLambdaPipelineDemo
```

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

public final class DebugLambdaPipelineDemo {

    // Value object đầu vào có ID để truy vết.
    static final class InputRow {
        final String rowId;
        final String quantityText;

        InputRow(String rowId, String quantityText) {
            this.rowId = Objects.requireNonNull(rowId);
            this.quantityText =
                Objects.requireNonNull(quantityText);
        }
    }

    // Output chỉ chứa dữ liệu đã xác thực.
    static final class ParsedRow {
        final String rowId;
        final int quantity;

        ParsedRow(String rowId, int quantity) {
            this.rowId = rowId;
            this.quantity = quantity;
        }
    }

    static final class StageFailure
        extends RuntimeException {

        final String stage;
        final String rowId;

        StageFailure(
            String stage,
            String rowId,
            Throwable cause
        ) {
            super(
                "stage=" + stage + ", rowId=" + rowId,
                cause
            );
            this.stage = stage;
            this.rowId = rowId;
        }
    }

    // Một kiểu kết quả nhỏ cho pipeline có thể lỗi.
    static final class ParseOutcome {
        final String rowId;
        final Integer quantity;
        final String errorCode;

        private ParseOutcome(
            String rowId,
            Integer quantity,
            String errorCode
        ) {
            this.rowId = rowId;
            this.quantity = quantity;
            this.errorCode = errorCode;
        }

        static ParseOutcome success(
            String rowId,
            int quantity
        ) {
            return new ParseOutcome(
                rowId, quantity, null
            );
        }

        static ParseOutcome rejected(
            String rowId,
            String errorCode
        ) {
            return new ParseOutcome(
                rowId, null, errorCode
            );
        }

        boolean isSuccess() {
            return errorCode == null;
        }
    }

    static InputRow normalize(InputRow raw) {
        return new InputRow(
            raw.rowId,
            raw.quantityText.trim()
        );
    }

    // Pure trên đầu vào hợp lệ, nhưng có thể ném lỗi
    // ở dữ liệu không thể chuyển thành số.
    static ParsedRow parseOrThrow(InputRow row) {
        try {
            return new ParsedRow(
                row.rowId,
                Integer.parseInt(row.quantityText)
            );
        } catch (NumberFormatException ex) {
            throw new StageFailure(
                "parseQuantity",
                row.rowId,
                ex
            );
        }
    }

    static boolean isPositive(ParsedRow row) {
        return row.quantity > 0;
    }

    static ParseOutcome parseSafely(InputRow original) {
        InputRow row = normalize(original);

        final int n;
        try {
            n = Integer.parseInt(row.quantityText);
        } catch (NumberFormatException ex) {
            return ParseOutcome.rejected(
                row.rowId, "INVALID_INTEGER"
            );
        }

        if (n <= 0) {
            return ParseOutcome.rejected(
                row.rowId, "NON_POSITIVE"
            );
        }

        return ParseOutcome.success(row.rowId, n);
    }

    // Mỗi stage có tên, terminal là nơi kích hoạt.
    static List<ParsedRow> failFast(
        List<InputRow> input
    ) {
        return input.stream()
            .map(DebugLambdaPipelineDemo::normalize)
            .map(DebugLambdaPipelineDemo::parseOrThrow)
            .filter(DebugLambdaPipelineDemo::isPositive)
            .collect(Collectors.toList());
    }

    static List<ParseOutcome> allResults(
        List<InputRow> input
    ) {
        return input.stream()
            .map(DebugLambdaPipelineDemo::parseSafely)
            .collect(Collectors.toList());
    }

    public static void main(String[] args) {
        List<InputRow> rows = Arrays.asList(
            new InputRow("A", " 4 "),
            new InputRow("B", "N/A"),
            new InputRow("C", " 0 ")
        );

        try {
            failFast(rows);
        } catch (StageFailure ex) {
            System.out.println(
                "FAIL " + ex.getMessage()
            );
            System.out.println(
                "CAUSE "
                    + ex.getCause()
                        .getClass()
                        .getSimpleName()
            );
        }

        for (ParseOutcome item : allResults(rows)) {
            if (item.isSuccess()) {
                System.out.println(
                    "SUCCESS " + item.rowId
                        + "=" + item.quantity
                );
            } else {
                System.out.println(
                    "REJECT " + item.rowId
                        + "=" + item.errorCode
                );
            }
        }
    }
}
```

Kết quả dự kiến:

```text
FAIL stage=parseQuantity, rowId=B
CAUSE NumberFormatException
SUCCESS A=4
REJECT B=INVALID_INTEGER
REJECT C=NON_POSITIVE
```

### Chương trình cho thấy gì?

1. `failFast` ném `StageFailure` ở **stage parse**, mặc dù lỗi chỉ xuất hiện khi terminal `collect` chạy.
2. `StageFailure` **giữ `NumberFormatException`** làm cause, đồng thời gắn `rowId=B`.
3. `allResults` trả một **giá trị mô tả lỗi** thay vì biến dữ liệu `"N/A"` thành `null` bí ẩn.
4. `isPositive` là hàm quyết định nhỏ, dễ test; nhưng khi muốn giải thích vì sao một bản ghi bị loại, không nên âm thầm dùng `filter` nếu người dùng cần **mã lỗi `NON_POSITIVE`**.
5. Mỗi pipeline chạy trên cùng danh sách `InputRow` **không bị sửa** và các phần tử chứa `String` bất biến, nên có thể tái hiện lỗi với input ổn định.
6. Program không in raw payload; nó dùng `rowId` và mã lỗi cho chẩn đoán.

**Giới hạn:** đây là mô hình học thuật minh họa Java 8, chưa có parser CSV hoàn chỉnh, I/O, structured logging, quốc tế hóa thông báo, cơ chế chống tấn công từ input hay xử lý transactional import. Những trách nhiệm đó thuộc boundary và nghiệp vụ cụ thể.

## 30. Debugger: nơi đặt breakpoint có ích

Khi có source code và khả năng chạy lại, debugger có thể rút ngắn thời gian xác định lỗi.

### Chiến lược A — breakpoint tại frame mã ứng dụng

Đọc stack trace:

```text
at app.OrderPipeline.lambda$load$2(OrderPipeline.java:83)
```

Mở `OrderPipeline.java:83`, đặt breakpoint hoặc exception breakpoint rồi xem:

- `row` hiện tại có ID gì?
- Trường nào đang `null` hoặc sai format?
- Giá trị đi vào và ra khỏi stage trước là gì?
- Callback có đọc biến mutable/clock không?

Không dựa vào `$2` để suy stage thứ ba; hãy xem **source tại line 83**.

### Chiến lược B — exception breakpoint

Trong IDE, cấu hình dừng khi một loại exception cụ thể được ném, ví dụ `NumberFormatException` hoặc `NullPointerException`, có thể giúp thấy **điểm phát sinh đầu tiên** trước khi error được bọc.

Nhưng chú ý:

- Nhiều thư viện có thể ném và **bắt exception hợp lệ trong luồng bình thường**, khiến debugger dừng nhiều lần.
- Bắt mọi `Throwable` có thể làm quá trình gỡ lỗi rất nhiễu.
- Async callbacks có thể chạy ở thread khác; phải xem thread/executor và context phù hợp.
- Một nguồn có dữ liệu cá nhân không nên tự ý xuất toàn bộ giá trị ra console khi debug.

### Chiến lược C — tách pure stage để test trực tiếp

Thay vì chạy cả HTTP → DB → Stream → API, tạo một test:

```java
InputRow bad = new InputRow("B", "N/A");

try {
    parseOrThrow(normalize(bad));
    throw new AssertionError("Expected StageFailure");
} catch (StageFailure ex) {
    if (!"parseQuantity".equals(ex.stage)) {
        throw new AssertionError("Wrong stage");
    }
    if (!"B".equals(ex.rowId)) {
        throw new AssertionError("Wrong row");
    }
    if (!(ex.getCause() instanceof NumberFormatException)) {
        throw new AssertionError("Cause was lost");
    }
}
```

Snippet này được đặt trong ngữ cảnh class `DebugLambdaPipelineDemo` để truy cập các nested type/method; nếu test ở class khác thì cần dùng tên lớp hoặc visibility phù hợp.

Tách stage thuần giúp **lỗi không phải tái hiện qua mạng hoặc database**. Nhưng vẫn cần thêm integration tests cho nơi đọc dữ liệu và triển khai luồng đầy đủ.

## 31. Tái hiện lỗi với dữ liệu bất biến và phép tính thuần

Trong một service có DB/HTTP, một lỗi có thể khó lặp lại vì giá, quyền truy cập, clock hoặc dữ liệu ngoài đã thay đổi. Tư duy lập trình hàm đưa ra một hướng tiếp cận:

```text
Dữ liệu từ môi trường
    -> tạo snapshot ở boundary
    -> áp dụng phép biến đổi thuần
    -> quan sát value hoặc error
```

Để tái hiện:

1. Ghi lại **mã tham chiếu** và trạng thái đủ dùng để tái tạo input, theo chính sách bảo vệ dữ liệu.
2. Cố định những phụ thuộc có thể thay đổi: thời gian, config, phiên bản rule, locale, timezone.
3. Chuyển về một test cho **stage nhỏ nhất** đang gây lỗi.
4. Dùng cùng snapshot, so kết quả cũ/mới.
5. Kiểm tra trường hợp biên và lỗi tương tự, không chỉ đúng một record.
6. Chỉ sau đó kiểm tra lại luồng điều phối, database và API.

Ví dụ:

```java
static boolean expired(
    Instant deadline,
    Instant now
) {
    return !now.isBefore(deadline);
}
```

Thay vì gọi `Instant.now()` bên trong predicate, đưa thời gian vào thành dữ liệu. Khi test ở mốc biên, không cần chờ đúng thời gian thực.

### Cố định môi trường cũng quan trọng

Một parser có thể phụ thuộc `Locale.getDefault()` hoặc timezone hệ thống. Hai máy có thể parse/format khác nhau dù input text giống nhau. Với code miền cần tính xác định, hãy **truyền `Locale`, `ZoneId`, chính sách làm tròn** hoặc dùng quy ước cố định theo hợp đồng.

**Tính thuần không biến lỗi sai thành đúng**, nhưng giúp lỗi **phát lại trên cùng dữ liệu**, nhờ đó giảm phạm vi cần điều tra.

## 32. Khi kết quả sai nhưng không có stack trace

Một pipeline có thể hoàn tất bình thường nhưng trả kết quả sai:

```java
List<Integer> result = values.stream()
    .filter(n -> n >= 0)
    .map(n -> n * 2)
    .collect(Collectors.toList());
```

Nếu yêu cầu chỉ lấy **số dương**, điều kiện `n >= 0` là bug logic, nhưng Java không ném exception.

Một hướng phát hiện:

- Viết **ví dụ đối chiếu** input → expected output, gồm `-1`, `0`, `1`.
- Ghi các **invariant**: “mọi output phải tương ứng một input dương”.
- Tách `isPositive(int n)` thành predicate có tên và test.
- So sánh hai cách viết tương đương bằng một **hàm thuần** khi luật cho phép.
- Dùng property-based testing để tìm nhiều trường hợp biên.
- Đối với collector/reduction, kiểm tra các luật về identity, associativity và không có trạng thái dùng chung.

### Một lỗi do mutation mà stack trace không nói gì

```java
List<Integer> shared = new ArrayList<>();

values.parallelStream()
    .forEach(shared::add);
```

`ArrayList` không được thiết kế cho nhiều thread thêm phần tử không đồng bộ. Kết quả có thể thiếu phần tử hoặc sai mà **không nhất thiết ném exception**.

Thay bằng:

```java
List<Integer> collected = values.parallelStream()
    .collect(Collectors.toList());
```

Dùng Collector đúng hợp đồng thay vì tự cập nhật shared list. Khi trace không có, **kiểm thử tính chất và hiểu ngữ nghĩa song song** quan trọng hơn việc thêm `try/catch`.

## 33. Cách đọc stack trace trong hệ thống production

Một stack trace hiếm khi là **toàn bộ dữ kiện** cần thiết. Trong môi trường thực tế, hãy kết hợp:

| Nguồn thông tin | Câu trả lời |
| --- | --- |
| Exception class + message | Lỗi thuộc kiểu nào? |
| Frame mã ứng dụng | Phương thức/stage nào ném? |
| `Caused by` | Nguồn gốc kỹ thuật hay nghiệp vụ? |
| `Suppressed` | Dọn dẹp tài nguyên có lỗi phụ không? |
| Request/correlation ID | Lỗi thuộc yêu cầu nào qua nhiều thread/service? |
| Record ID/line number | Phần tử nào của pipeline gây lỗi? |
| Phiên bản code/config | Lỗi có liên quan triển khai mới không? |
| Snapshot input đã chuẩn hóa | Có thể tái hiện không? |
| Metrics/trace timing | Có timeout, GC, tranh chấp hoặc độ trễ? |
| Unit/integration tests | Lỗi là phép tính hay tương tác môi trường? |

**Lưu ý bảo mật:** chỉ log các trường cần thiết, đã được phép. Không tự in password, token, dữ liệu thanh toán hoặc toàn bộ hồ sơ người dùng để “debug nhanh”. Một lỗi import có thể cần `rowId`, tên field, mã lỗi; không phải nguyên nội dung bản ghi.

### Khi nào cần log stack trace?

Ở một ranh giới có trách nhiệm xử lý lỗi, ví dụ HTTP exception handler hoặc job scheduler, thường nên ghi **một log lỗi có cause và correlation ID đầy đủ**. Các tầng thấp có thể thêm context bằng exception/message có cấu trúc, nhưng tránh log cùng exception như một sự kiện thất bại mới ở mọi tầng khi chỉ rethrow.

Nếu gặp `OutOfMemoryError` hoặc những lỗi nghiêm trọng khác, đừng cố xem đó như lỗi validation thông thường rồi tiếp tục như không có chuyện gì xảy ra. Cần cơ chế xử lý và vận hành thích hợp.

### Khác biệt debug và vận hành

Trong test local, `printStackTrace()` có thể đủ. Trong production, nên ưu tiên logging framework/công cụ quan sát có chính sách lưu trữ và lọc dữ liệu. Không cần thêm framework chỉ để hiểu khái niệm **đọc stack trace**; chọn theo hệ thống đang dùng.

## 34. Mười bước truy tìm phép biến đổi gây lỗi

Một quy trình có thể lặp:

1. **Đọc exception cuối và toàn bộ `Caused by`**, không dừng ở `CompletionException`/wrapper ngoài.
2. **Xác định frame mã ứng dụng gần điểm ném**, chú ý file và dòng.
3. **Nhận diện pipeline và terminal operation** đang khiến đánh giá xảy ra.
4. **Ánh xạ frame đến stage**: `map`, `filter`, `flatMap`, `sorted`, collector, callback async.
5. **Kiểm tra hợp đồng đầu vào/đầu ra** của stage đó; nullable? numeric format? positive? timezone?
6. **Xác định phần tử hoặc request** bằng row ID, correlation ID, source line; không suy từ thứ tự log thread.
7. **Tái hiện trong test nhỏ**, với snapshot/clock/config cố định.
8. **Sửa đúng nguyên nhân**: validation, parser, comparator, collector merge, data race hoặc boundary I/O.
9. **Giữ nguyên cause và thông tin chẩn đoán** khi phải bọc exception; không nuốt lỗi thành `null`.
10. **Kiểm thử lại toàn bộ đường đi** gồm terminal, nhánh rỗng, phần tử lỗi, parallel/async nếu có và integration boundary.

```mermaid
flowchart TD
    A["Có stack trace"] --> B["Đọc exception/cause/suppressed"]
    B --> C["Frame mã ứng dụng + số dòng"]
    C --> D{"Có async/parallel?"}
    D -->|Có| E["Liên kết correlation ID và input"]
    D -->|Không| F["Đối chiếu stage và terminal"]
    E --> F
    F --> G["Reproduce với input nhỏ"]
    G --> H{"Lỗi dữ liệu hay bug?"}
    H -->|Dữ liệu| I["Validation/Result phù hợp"]
    H -->|Bug| J["Sửa hàm/contract/đồng bộ"]
    I --> K["Tests + integration"]
    J --> K
```

**Không nên xác định thủ phạm bằng số lượng `lambda$...` trong trace.** Cần ghép thông tin stack frame với **source, dữ liệu và ngữ nghĩa pipeline**.

## 35. Bài tập có lời giải

### Bài 1. Tìm stage ném `NumberFormatException`

Cho:

```java
List<Integer> result = Arrays.asList("1", "N/A").stream()
    .map(String::trim)
    .map(Integer::parseInt)
    .map(n -> n * 10)
    .collect(Collectors.toList());
```

**Hỏi:** phép biến đổi nào gây lỗi và lúc nào nó được chạy?

**Đáp án:** `Integer::parseInt` nhận `"N/A"` và ném `NumberFormatException`. Pipeline trung gian được dựng trước, còn khi gọi `collect(...)` mới cần duyệt phần tử và kích hoạt mapper. `n -> n * 10` chưa chạy cho phần tử `"N/A"`.

### Bài 2. `lambda$process$1` có phải phần tử thứ hai?

**Đáp án:** Không. Đây là tên phương thức do compiler tạo để phục vụ lambda; hậu tố không biểu thị vị trí phần tử. Phải dùng dòng source và context pipeline để xác định stage.

### Bài 3. Vì sao trace có `ReferencePipeline...accept`?

**Đáp án:** Đó là khung nội bộ JDK khi một phần tử đi qua stage Stream. Nó thường không phải nơi chứa quy tắc nghiệp vụ cần sửa. Tìm frame ứng dụng và method ném lỗi.

### Bài 4. Có phải terminal `collect` sai?

Một stack trace bắt đầu ở `Integer.parseInt` và có `ReferencePipeline.collect` ở cuối.

**Đáp án:** Không mặc định. `collect` là điểm kích hoạt đánh giá; lỗi cụ thể nằm ở thao tác parse. Tuy nhiên collector **cũng có thể tự ném lỗi** như duplicate key, nên phải kiểm tra exception và khung tương ứng.

### Bài 5. `findFirst()` không lỗi, `collect()` có lỗi

Nguồn `["7", "bad", "9"]`, mapper `Integer::parseInt`.

**Đáp án:** Với Stream tuần tự, `findFirst()` có thể chỉ cần phần tử `"7"` rồi dừng trước `"bad"`, còn `collect(toList())` cần các phần tử và gặp lỗi. Không suy rằng parser đúng cho mọi input chỉ từ `findFirst()`.

### Bài 6. Lỗi `filter` do `null`

```java
.filter(u -> u.status().equals("ACTIVE"))
```

Nếu `status()` trả `null`, exception nào có thể xuất hiện?

**Đáp án:** `NullPointerException`. Có thể dùng `"ACTIVE".equals(u.status())` khi null được xem là không active; nếu null là dữ liệu sai phải báo, hãy dùng validation tường minh và trả lỗi có ý nghĩa.

### Bài 7. `Optional.map` có bắt exception không?

```java
Optional.of("bad").map(Integer::parseInt);
```

**Đáp án:** Không. Với Optional có giá trị, mapper chạy và `NumberFormatException` có thể lan ra. `Optional` không phải một `Try` tự bắt exception.

### Bài 8. `Optional.flatMap` trả `null` thì sao?

```java
Optional.of("x").flatMap(x -> null);
```

**Đáp án:** `NullPointerException` vì callback `flatMap` cần trả một `Optional` khác `null`. Không nhầm với `Optional.map`, nơi mapper trả null thành `Optional.empty()`.

### Bài 9. Collector có thể ném lỗi khi nào?

```java
Collectors.toMap(User::email, Function.identity())
```

**Đáp án:** Với các khóa email trùng khi không có merge function, collector có thể ném `IllegalStateException`. Hợp đồng miền cần quyết định trùng là lỗi hay phải gộp/chọn record.

### Bài 10. Vì sao bọc exception mà bỏ cause là không tốt?

```java
catch (NumberFormatException ex) {
    throw new IllegalStateException("Import failed");
}
```

**Đáp án:** Mất thông tin `NumberFormatException` gốc và stack trace tại điểm parse. Nên dùng constructor nhận cause: `new IllegalStateException("Import failed", ex)` và thêm context hữu ích như stage/row ID nếu được phép.

### Bài 11. `join()` ném `CompletionException`: lỗi nằm đâu?

```java
CompletableFuture<Integer> future =
    CompletableFuture.supplyAsync(() ->
        Integer.parseInt("N/A")
    );

future.join();
```

**Đáp án:** Caller quan sát `CompletionException` tại `join`, nhưng cause có thể là `NumberFormatException` ném trong supplier async. Cần kiểm tra `getCause()` và frame ở callback thực thi.

### Bài 12. `get()` và `join()` có cùng exception wrapper không?

**Đáp án:** Không hoàn toàn. `get()` thường ném `ExecutionException` cho tác vụ thất bại và có `InterruptedException`; `join()` thường ném `CompletionException` cho exceptional completion. Có thêm những trường hợp đặc biệt như cancellation. Cần đọc cause để biết lỗi gốc.

### Bài 13. `Caused by` khác `Suppressed` thế nào?

**Đáp án:** `Caused by` diễn đạt nguyên nhân nền của wrapper; `Suppressed` giữ lỗi phụ, thường gặp khi cleanup resource trong try-with-resources thất bại cùng lúc với một lỗi chính.

### Bài 14. `peek` có bảo đảm chạy ở mọi phần tử không?

**Đáp án:** Không. Stream là lười, có short-circuit và tối ưu tùy terminal/nguồn. `peek` hữu ích cho debug tạm, không là nơi phù hợp cho audit/side effect nghiệp vụ bắt buộc.

### Bài 15. `parallelStream` log dòng cuối có nghĩa gì?

Một parallel pipeline log bản ghi `"R9"` cuối cùng rồi ném lỗi.

**Đáp án:** Không thể kết luận `"R9"` là bản ghi gây lỗi chỉ từ **thứ tự log giữa các thread**. Cần ID trong exception, snapshot dữ liệu và source của callback ném lỗi.

### Bài 16. Vì sao một pure function giúp debug?

**Đáp án:** Một hàm thuần với input bất biến có thể chạy lại trên cùng dữ liệu mà không cần database hay đồng hồ hệ thống; test dễ xác định lỗi đến từ quy tắc hay từ bước lấy dữ liệu. Nhưng hàm thuần vẫn có thể chứa bug.

### Bài 17. Chỉ đổi parallel thành sequential có đủ sửa race?

**Đáp án:** Không. Nó có thể che race trong test hiện tại nhưng không sửa shared mutable state. Cần thay thiết kế accumulator, dùng collector đúng luật hoặc đồng bộ theo hợp đồng.

### Bài 18. Có nên ghi toàn bộ dữ liệu đầu vào khi parse lỗi?

**Đáp án:** Không mặc định. Dữ liệu có thể chứa thông tin nhạy cảm. Ưu tiên mã bản ghi, tên field, loại lỗi và correlation ID theo chính sách quan sát; chỉ ghi payload khi được phép và có bảo vệ thích hợp.

### Bài 19. Khi nào dùng lỗi có cấu trúc thay vì exception?

Một batch import có 100 dòng, người dùng cần biết **mọi dòng sai** để sửa trong một lần.

**Đáp án:** Có thể dùng `ParseResult<T>`/`Validation<T>` trả mã lỗi và vị trí cho từng dòng rồi tổng hợp. Fail-fast exception phù hợp hơn khi đầu vào phải dừng ngay hoặc là lỗi chương trình bất ngờ. Quyết định theo yêu cầu sản phẩm.

### Bài 20. Phép giảm có thể trả sai mà không ném exception không?

```java
numbers.parallelStream()
    .reduce(0, (a, b) -> a - b);
```

**Đáp án:** Có. Phép trừ không kết hợp, nên cách nhóm phép giảm thay đổi kết quả. Đây là lỗi **ngữ nghĩa đại số**, không nhất thiết có stack trace; cần kiểm tra luật của accumulator.

### Bài 21. `flatMap` làm mất nguồn gốc dòng

Một document được tách thành nhiều row rồi parse, nhưng exception chỉ nói `"invalid quantity"`.

**Đáp án:** Giữ `documentId`, `rowIndex` trong value object trung gian hoặc gắn context lúc parse để biết dòng nguồn. Nếu cần log, tránh in toàn bộ document khi chứa dữ liệu nhạy cảm.

### Bài 22. `sorted` thất bại vì ngày hạn null

```java
.sorted(Comparator.comparing(Order::dueDate))
```

**Đáp án:** Nếu null hợp lệ, dùng `Comparator.nullsFirst/nullsLast` theo chính sách. Nếu null vi phạm invariant, validation phải báo rõ nguồn dữ liệu trước sort.

### Bài 23. Trường hợp có exception gốc nhưng không có frame đăng ký async

Một callback Future chạy trên executor khác và lỗi; trace không có dòng HTTP controller ban đầu.

**Đáp án:** Không mặc định trace bị hỏng. Call stack tại worker không nhất thiết chứa nơi đăng ký callback. Dùng correlation ID, context propagation và trace/log liên kết các bước.

### Bài 24. Lỗi của phương thức `map` trên kiểu dữ liệu tự xây

Một kiểu `Box<T>` có `map(f)` đôi khi gọi mapper hai lần, khiến hệ thống gửi email hai lần nếu callback có I/O. Có thể chỉ sửa bằng `try/catch` không?

**Đáp án:** Không. Đây là vấn đề **hợp đồng thực thi và side effect**. Nên kiểm thử số lần callback, xem lại thiết kế `map` theo luật và tách I/O khỏi phép biến đổi thuần khi phù hợp.

## 36. Checklist gỡ lỗi lambda và pipeline

1. **Đã đọc tên exception và message đầy đủ chưa?**
2. **Đã lần theo `Caused by` tới nguyên nhân gốc chưa?**
3. **Có `Suppressed` đáng chú ý không?** Lỗi đóng tài nguyên?
4. **Frame mã ứng dụng đầu tiên gần điểm ném nằm đâu?**
5. **`lambda$...` đang thuộc phương thức và dòng source nào?**
6. **Có nhầm tên synthetic `$0` với index dữ liệu hoặc thứ tự stage không?**
7. **Pipeline nào đang chạy?** Có `map`, `filter`, `flatMap`, `sorted`, collector nào?
8. **Terminal operation nào kích hoạt đánh giá?** `collect`, `findFirst`, `count`, `forEach`?
9. **Có short-circuit hoặc tối ưu khiến một số callback không chạy không?**
10. **Stage thực sự ném lỗi hay collector tạo lỗi?**
11. **Input của stage có thể là `null`, số sai format, dữ liệu thiếu hoặc ngoại lệ không?**
12. **Có giữ row ID, document ID hoặc source position không?**
13. **Có loại bỏ provenance quá sớm trong `flatMap` không?**
14. **Có phương thức tên miền rõ để đặt breakpoint/test riêng không?**
15. **Có thể tái hiện với một snapshot bất biến nhỏ không?**
16. **Có kiểm tra clock, locale, timezone, config hoặc DB snapshot không?**
17. **Có bọc exception nhưng đánh mất cause không?**
18. **Có log cùng lỗi quá nhiều lần ở các tầng khác nhau không?**
19. **Có dùng `peek` hoặc log callback làm hành động nghiệp vụ bắt buộc không?**
20. **Có log dữ liệu nhạy cảm hoặc toàn bộ payload không cần thiết không?**
21. **Có phụ thuộc concurrency/parallel scheduling không?**
22. **Có data race do shared mutable accumulator không?**
23. **Có async boundary làm đứt call stack không?**
24. **Với `CompletableFuture`, đã xem `CompletionException`/`ExecutionException` và cause chưa?**
25. **Với I/O, checked exception có được bọc và giữ context đúng không?**
26. **Lỗi là dữ liệu dự kiến hay bug/hạ tầng?** Có đang nuốt exception vào `Optional.empty()` sai nghĩa không?
27. **Comparator, merge function và reducer có đúng luật không?**
28. **Nếu không có exception, đã kiểm tra invariant/output đúng chưa?**
29. **Có test nhánh rỗng, phần tử lỗi, biên và đường hợp thành không?**
30. **Đã xác minh lại end-to-end sau khi sửa stage nhỏ nhất chưa?**

## 37. Tổng kết: từ call stack tới phép biến đổi cụ thể

Để đọc stack trace của lambda, cần nhớ ba lớp khác nhau:

**Lớp 1 — Dấu vết thực thi:** exception class, message, `Caused by`, `Suppressed`, stack frame và source line. Các tên `lambda$...`, `ReferencePipeline...` hoặc `ForkJoinTask...` là những gợi ý về cách Java đang chạy chứ không tự nêu quy tắc nghiệp vụ sai.

**Lớp 2 — Ngữ nghĩa pipeline:** stage nào **được mô tả**, terminal nào **kích hoạt đánh giá**, có short-circuit hay async không, dữ liệu nào đi qua `map`, `filter`, `flatMap` và collector. Một dòng `collect` trong trace không có nghĩa collector luôn là thủ phạm.

**Lớp 3 — Hợp đồng dữ liệu và tác dụng phụ:** đầu vào có hợp lệ, có bị mutate, có phụ thuộc clock/DB, có giữ được record ID và có cần trả lỗi có cấu trúc thay vì ném exception không.

**Kết luận:** Tư duy lập trình hàm giúp gỡ lỗi có hệ thống: **tách mỗi phép biến đổi thành hàm nhỏ, có tên, có input/output tường minh, kiểm thử được bằng dữ liệu ổn định**. Từ đó, một stack trace dài của Stream hay lambda trở thành chuỗi dấu hiệu để tìm **đúng stage, đúng phần tử và đúng nguyên nhân**, thay vì là một danh sách khung JDK khó hiểu. Ở ranh giới I/O hoặc bất đồng bộ, phải bổ sung context, giữ cause, quản lý resource và kiểm soát side effect. Stack trace giúp tìm nơi thất bại; **mô hình dữ liệu và phép biến đổi rõ nghĩa mới giúp sửa lỗi bền vững**.
