# Cân bằng tối ưu hóa với hợp đồng dữ liệu và khả năng suy luận

Một chương trình có thể trở nên nhanh hơn nhưng **sai hơn** sau khi tối ưu: danh sách không còn giữ thứ tự, kết quả bị mất phần tử trùng, lỗi cơ sở dữ liệu bị xem như “không tìm thấy”, số tiền bị tràn, hoặc một phiên bản dữ liệu được trả ra ngoài rồi âm thầm thay đổi. Những lỗi này đặc biệt nguy hiểm vì bản tối ưu có thể vẫn vượt qua các bài kiểm thử chỉ so sánh một vài giá trị “đẹp”.

Trong lập trình hàm, **pure function**, dữ liệu bất biến và hợp thành cho phép suy luận về một biểu thức dựa trên đầu vào và đầu ra của nó. Nhưng tối ưu trên JVM còn phải xét **CPU, bộ nhớ, allocation, GC, cache locality, I/O, đồng thời và độ trễ**. Tối ưu tốt không phải là xóa mọi abstraction hoặc tránh mọi object, mà là **giảm chi phí trong khi giữ nguyên hợp đồng mà người sử dụng chương trình có quyền quan sát**.

Chẳng hạn, thay phép gộp danh sách bằng `HashSet` có thể giảm thời gian kiểm tra trùng, nhưng nếu nghiệp vụ cần giữ **thứ tự xuất hiện và số lần lặp**, kết quả không còn tương đương. Tương tự, thay `Math.addExact` bằng `+` có thể giảm một phần kiểm tra nhưng làm mất hợp đồng **báo lỗi khi tràn**. Nếu chuyển một phép tính thuần sang `parallelStream()`, nhiều thread có thể xuất hiện, nhưng dữ liệu không tự nhiên an toàn hơn hoặc kết quả tự nhiên xác định hơn.

**Nguyên tắc xuyên suốt:** Chỉ coi một phép tối ưu là hợp lệ khi các thuộc tính quan sát được vẫn đúng, chi phí đã được đo, và độ phức tạp mới đủ thấp để nhóm có thể tiếp tục suy luận, kiểm thử và bảo trì.

Bài này thuộc chương **Hiệu năng và tài nguyên** trong module **FUNCTIONAL_PROGRAMMING**. Ta kết hợp tư duy lập trình hàm ở mức mô hình ngôn ngữ với các lựa chọn thực tế của Java 17: phép biến đổi thuần, dữ liệu bất biến, API Stream, `Optional`, reducer, bộ đệm mutable cục bộ, cache, đa luồng và benchmark. Các ví dụ Java ngắn là đoạn trong ngữ cảnh; những ví dụ có `main` và khai báo kiểu đi kèm có thể dùng độc lập nếu đặt đúng file/package.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả **hợp đồng dữ liệu** như tập các điều kiện về giá trị, thứ tự, số lượng, lỗi, độ chính xác, quyền sở hữu và khả năng quan sát.
2. Phân biệt **tương đương kết quả** với **tương đương hành vi**, nhất là khi có side effect, thời gian, lỗi và đồng thời.
3. Nhận ra các tối ưu làm thay đổi ngầm `List`, `Set`, `Map`, `Optional`, tính lười, exception hoặc số học.
4. Lựa chọn **mutable local accumulator** và **immutable output** khi cần giữ giao diện an toàn mà tránh copy toàn tập dữ liệu nhiều lần.
5. Phân biệt `map`, `filter`, `reduce`, `collect` và `parallelStream` theo luật hợp thành, tính kết hợp và đặc điểm thực thi.
6. Hiểu vì sao tối ưu số học nguyên, số thực và số tiền cần chính sách tràn, làm tròn và độ chính xác.
7. Thiết kế cache/memoization khi giá trị thật sự ổn định theo key; kiểm soát invalidation, memory retention và lỗi.
8. Nhận diện những tối ưu đồng thời hoặc bất đồng bộ có thể phá thứ tự, tính nhất quán, tính đúng hoặc idempotency.
9. Dùng **differential tests**, property tests và contract tests để so sánh bản chuẩn với bản tối ưu.
10. Đánh giá hiệu năng có cơ sở bằng JMH, profiling và chỉ số end-to-end thay vì một phép đo thời gian đơn lẻ.
11. Giải thích các đánh đổi giữa throughput, p95/p99 latency, peak memory, GC, khả năng suy luận và chi phí bảo trì.
12. Lập quy trình tối ưu an toàn: **xác định hợp đồng → đo baseline → nêu giả thuyết → thay đổi nhỏ → kiểm chứng nghĩa → đo lại → quyết định giữ hay hoàn nguyên**.

## 1. Trước khi tối ưu: điều gì là một phần của hợp đồng?

Hãy xét một API:

```java
List<OrderLine> summarize(List<OrderLine> input);
```

Chỉ nhìn chữ ký chưa đủ biết “tối ưu đúng” nghĩa là gì. Người gọi có thể đang phụ thuộc vào nhiều thuộc tính:

| Chiều của hợp đồng | Câu hỏi cần trả lời | Ví dụ dễ bị phá khi tối ưu |
| --- | --- | --- |
| **Giá trị** | Tổng tiền/số lượng có chính xác không? | Thay phép cộng kiểm tra tràn bằng `+` |
| **Thứ tự** | Kết quả giữ encounter order, được sort hay không cam kết thứ tự? | `findFirst` đổi sang `findAny` |
| **Bội số** | Có giữ phần tử trùng và số lần xuất hiện không? | `List` đổi thành `Set` |
| **Giá trị thiếu** | Empty, `null` và không tìm thấy khác gì nhau? | `Optional.empty()` bị đổi thành `null` |
| **Lỗi** | Lỗi nào phải được báo, có phân loại không? | Bắt mọi exception rồi trả danh sách rỗng |
| **Bất biến/alias** | Bên gọi có thể sửa output không, output có đổi theo input không? | Trả live view thay cho snapshot |
| **Độ chính xác** | Có quy tắc tiền tệ, làm tròn và overflow không? | Dùng `double` thay `BigDecimal` |
| **Tác dụng phụ** | Có ghi log, gửi event, gọi API hay cập nhật dữ liệu không? | Di chuyển code hiệu ứng vào `map` |
| **Thời điểm quan sát** | Lấy snapshot của thời gian/cấu hình ở bước nào? | Gọi `Clock` cho từng dòng sau khi đã bắt đầu xử lý |
| **Đồng thời** | Một request có được chia sẻ state với request khác không? | `parallelStream()` cập nhật `HashMap` dùng chung |
| **Tài nguyên** | Ai đóng Stream, file, connection? | Thay xử lý `try-with-resources` bằng Stream bị trả ra ngoài |

Một thay đổi được gọi là “tối ưu” không chỉ vì nó có vẻ ít dòng hơn hoặc một cấu trúc dữ liệu có độ phức tạp tốt hơn trên giấy. Nó cần giữ **những thuộc tính mà hợp đồng công bố hoặc người dùng hợp lệ được phép dựa vào**.

### 1.1. Phân biệt hợp đồng thực sự với hành vi tình cờ

Không phải mọi thứ quan sát được trong một lần chạy đều là một **bảo đảm**. Ví dụ:

- `HashMap` có thể tình cờ in các khóa theo thứ tự giống lần insert trong một dataset nhỏ, nhưng không bảo đảm encounter order.
- Một callback `thenApply` có thể tình cờ chạy trên thread cụ thể, nhưng đó không nhất thiết là một cam kết của API.
- `Collectors.toList()` có thể trả `ArrayList` ở một triển khai, nhưng tài liệu API không hứa mọi lúc trả mutable `ArrayList`.

Trong thiết kế, nên phân biệt:

1. **Hợp đồng công khai:** điều API/hệ thống thực sự cam kết.
2. **Bất biến miền:** điều dữ liệu cần thỏa (ví dụ số tiền không âm, không tràn).
3. **Chi tiết triển khai:** thứ tự hash bucket, layout object, tên thread, số allocation thực tế.

Tối ưu được quyền thay **chi tiết triển khai** nhưng không được tùy ý đổi **hợp đồng và bất biến miền**.

### 1.2. Viết hợp đồng thành ví dụ cụ thể

Thay vì mô tả mơ hồ “trả đúng danh sách”, hãy viết:

```text
Input: danh sách OrderLine không null, từng OrderLine hợp lệ.
Output: List<SummaryLine> không cho sửa.
Thứ tự output: theo lần xuất hiện đầu tiên của SKU trong input.
SKU trùng: được gộp số lượng theo SKU, không được mất.
Số lượng: long không âm; tràn => ArithmeticException.
Input: không được sửa.
Output: không đổi khi caller sửa danh sách input sau lời gọi.
Empty input: trả danh sách rỗng, không ném lỗi.
I/O: hàm không truy vấn database hoặc gửi sự kiện.
```

Từ bản hợp đồng này, ta mới có đủ căn cứ để chọn `LinkedHashMap`, `HashMap`, `toMap` hay một vòng lặp cục bộ.

## 2. Tương đương quan sát được và khả năng suy luận

Một tối ưu hợp lệ thường được đánh giá theo **tương đương quan sát được** (*observational equivalence*): với mọi đầu vào hợp lệ và trong cùng các giả định môi trường, người gọi **không phân biệt được kết quả/hành vi theo các chiều đã cam kết**.

Với một phép tính thuần \(f: A\to B\), muốn thay bằng \(g: A\to B\), mục tiêu cơ bản là:

\[
\forall x\in D_{\mathrm{valid}},\quad f(x)=g(x).
\]

Ở đây \(D_{\mathrm{valid}}\) là miền đầu vào hợp lệ theo hợp đồng. Dấu bằng cần diễn giải theo **giá trị miền**: có thể so sánh mọi field của record, thứ tự phần tử, các lỗi được cam kết, v.v.; không phải lúc nào cũng là toán tử `==` trên reference Java.

Nếu phép tính có hiệu ứng, chỉ so sánh giá trị trả về là **chưa đủ**:

```java
// Phiên bản A (sơ đồ):
// String result = loadFromPrimary().orElseGet(this::loadFallback);

// Phiên bản B (sơ đồ):
// String backup = loadFallback();
// String result = loadFromPrimary().orElse(backup);
```

Khi nguồn chính đã có giá trị, hai phiên bản có thể trả cùng `String`, nhưng phiên bản B đã **gọi nguồn dự phòng vô ích**, có thể đọc mạng, tăng chi phí hoặc làm thay đổi trạng thái. Vì vậy chúng **không tương đương về dấu vết hiệu ứng** nếu hợp đồng yêu cầu không gọi fallback khi không cần.

### 2.1. Tính thuần khiết giúp chứng minh tối ưu dễ hơn

Một hàm thuần dựa vào **đầu vào rõ ràng** và không sửa state ngoài có thể được kiểm tra bằng luật giá trị. Ví dụ:

```java
static long square(long x) {
    return Math.multiplyExact(x, x);
}
```

Ta biết cùng `x` luôn cho cùng giá trị hoặc cùng lỗi tràn; không có database, đồng hồ hay cache mutable ở ngoài cần xét. Khi thay implementation, phạm vi nghĩa phải bảo toàn tương đối hẹp.

Trái lại, một hàm `calculateTotal(orderId)` tự truy vấn kho dữ liệu, đọc thời gian và làm tròn theo cấu hình động sẽ khó chứng minh tương đương hơn. Tách **functional core / imperative shell** làm đường tối ưu an toàn hơn:

```text
       Imperative shell
  đọc dữ liệu, thời gian, cấu hình
                  |
                  v
           Immutable snapshot
                  |
                  v
            Pure core f(x)
                  |
            tối ưu f -> g
                  |
                  v
            Immutable result
                  |
                  v
       Imperative shell
       lưu/ghi/hiển thị
```

Tối ưu `f` sang `g` trong core giúp tránh thay đổi ngầm về số lần I/O hoặc thứ tự tác dụng phụ của cả ứng dụng.

### 2.2. “Nhanh hơn” không đồng nghĩa “dễ suy luận hơn”

Đôi khi một thuật toán có throughput tốt hơn nhưng thêm cache toàn cục, đồng bộ, lifecycle hoặc invalidation phức tạp. Ngay cả khi các test giá trị đều qua, số lượng trạng thái cần quan sát và số đường lỗi tăng lên có thể khiến hệ thống **khó bảo trì và khó chứng minh đúng**.

Một tối ưu có ích cần xét ít nhất ba trục: **hiệu năng được đo**, **bảo toàn nghĩa**, và **độ phức tạp mới**.

## 3. Thiết lập baseline: đo trước khi thay đổi

Tối ưu không nên bắt đầu bằng câu “Stream chắc chắn chậm” hoặc “immutable chắc chắn tốn RAM”. Nên bắt đầu bằng giả thuyết có thể kiểm chứng:

```text
Quan sát: report theo SKU có allocation cao.
Giả thuyết: tạo nhiều List trung gian làm tăng B/op.
Đối tượng tối ưu: chỉ hàm tổng hợp report.
Không được đổi: thứ tự, bội số, overflow, null, lỗi, immutability.
Chỉ số cần đo: B/op, throughput, latency, heap retention.
Kiểm chứng: cùng dataset + differential tests + JMH/metrics.
Quyết định: giữ chỉ khi lợi ích đủ lớn và không mất nghĩa.
```

Nếu bottleneck thực là truy vấn database, việc thay `Stream.map` bằng vòng lặp có thể **không cải thiện** thời gian end-to-end. Hãy đo trước bằng profiling, tracing và các phép đo phù hợp với hệ thống.

### 3.1. Chỉ số và ràng buộc nên được phân biệt

| Chỉ số | Mục đích | Cần lưu ý |
| --- | --- | --- |
| **Throughput** | Số request hoặc tác vụ xử lý mỗi giây | Có thể tăng dù p99 xấu đi |
| **Average latency** | Thời gian trung bình | Có thể che đuôi phân bố |
| **p95/p99 latency** | Độ trễ của phần request chậm | Cần đo workload end-to-end |
| **Allocation B/op** | Mức cấp phát heap trên mỗi operation | Bị ảnh hưởng JIT và loại input |
| **Peak live memory** | Mức dữ liệu sống lớn nhất | Quan trọng khi giữ snapshot/cache |
| **GC pauses/CPU** | Chi phí thu gom rác và xử lý | Phụ thuộc cấu hình GC và heap |
| **I/O count** | Số query/API/file access | Tối ưu tránh I/O thừa thường đáng kể |
| **Độ phức tạp code** | Số trạng thái, nhánh và coupling mới | Khó quy đổi thành một con số |

Một “tối ưu” giảm allocations nhưng kéo p99 tăng mạnh có thể không phù hợp với dịch vụ tương tác; ngược lại, một batch xử lý nền có thể ưu tiên throughput và tổng bộ nhớ hơn latency của từng item.

### 3.2. Tiền đề và giới hạn phép so sánh

Giữ ổn định Java/JDK, cấu hình heap/GC, CPU, dữ liệu đầu vào, cơ chế khởi động, số thread và workload khi đo các phiên bản. Kết quả **microbenchmark không tự chuyển thành cải thiện end-to-end**. Đặc biệt, không ghi số phần trăm tăng tốc khi chưa có phép đo lặp lại đáng tin.

## 4. Thứ tự và phần tử trùng: tối ưu collection dễ làm đổi nghĩa

Giả sử hệ thống ghi lại chuỗi hành động theo thứ tự:

```java
import java.util.List;

List<String> actions = List.of(
    "login", "view", "view", "logout"
);
```

Nếu một người muốn “loại thao tác thừa” và dùng `HashSet`:

```java
import java.util.HashSet;
import java.util.Set;

Set<String> unique = new HashSet<>(actions);
```

thì ta đã **mất phần tử `view` lặp lại** và mất bảo đảm thứ tự. Nếu đây là lịch sử audit, số lần truy cập và encounter order là dữ liệu nghiệp vụ; tối ưu đó sai.

### 4.1. `distinct()` không phải chỉ là tối ưu bộ nhớ

```java
import java.util.List;

List<String> events =
    List.of("A", "B", "A", "C");

List<String> original = events.stream().toList();
List<String> distinct = events.stream().distinct().toList();

System.out.println(original); // [A, B, A, C]
System.out.println(distinct); // [A, B, C]
```

`distinct` thay đổi **bội số**. Nếu nghiệp vụ thực sự yêu cầu unique, nó hợp lệ, nhưng không phải phép biến đổi giữ nguyên nghĩa so với pipeline trước.

### 4.2. `findFirst` và `findAny`

```java
import java.util.List;
import java.util.Optional;

Optional<Integer> first = List.of(10, 20, 30)
    .parallelStream()
    .findFirst();

Optional<Integer> any = List.of(10, 20, 30)
    .parallelStream()
    .findAny();
```

Với nguồn có encounter order, `findFirst` giữ hợp đồng **phần tử đầu tiên**. `findAny` có thể trả **bất kỳ phần tử** phù hợp và thường cho phép runtime linh hoạt hơn, đặc biệt trong pipeline song song. Đổi API chỉ đúng khi nghiệp vụ thật sự **không quan tâm phần tử nào**.

### 4.3. `Map.copyOf` không bảo đảm iteration order

```java
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, Integer> ordered = new LinkedHashMap<>();
ordered.put("B", 2);
ordered.put("A", 1);

Map<String, Integer> frozen = Map.copyOf(ordered);
```

`frozen` là map unmodifiable, nhưng **không được dựa vào thứ tự duyệt** của nó như thứ tự insert. Nếu contract cần hiển thị `B` rồi `A`, phải chọn **biểu diễn bảo đảm thứ tự**, ví dụ lưu một `List<Entry>` bất biến theo thứ tự hoặc snapshot `LinkedHashMap` được bọc:

```java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, Integer> orderedSnapshot =
    Collections.unmodifiableMap(
        new LinkedHashMap<>(ordered)
    );
```

Ở đây `new LinkedHashMap<>(ordered)` tạo bản copy **độc lập về cấu trúc**, còn `unmodifiableMap` ngăn sửa qua output; `Integer` và `String` là các giá trị bất biến trong ví dụ. Dùng `Collections.unmodifiableMap(ordered)` **không copy** sẽ là live view và không giữ snapshot nếu `ordered` bị sửa.

## 5. Missing, `null` và lỗi: thay kiểu kết quả không vô hại

Trong Java, các giá trị này **không có cùng nghĩa**:

```java
import java.util.Optional;

Optional<String> notFound = Optional.empty();
String nullReference = null;
String defaultValue = "unknown";
```

Một API `Optional<String> findName(id)` thường hứa có thể không tìm thấy. Nếu bản tối ưu bắt lỗi database rồi trả `Optional.empty()`, bên gọi có thể hiểu nhầm “truy vấn thành công nhưng không có dữ liệu”.

### 5.1. Sai lầm: tối ưu bằng cách “không cần throw”

```java
// Phản mẫu:
// Optional<User> find(String id) {
//     try {
//         return db.find(id);
//     } catch (RuntimeException failed) {
//         return Optional.empty();
//     }
// }
```

Đoạn này không chỉ thay đường đi hiệu năng mà thay **hợp đồng lỗi**. Không đọc được không đồng nghĩa không có.

Thiết kế rõ hơn:

```text
Đọc thành công, có giá trị       -> Optional.of(value)
Đọc thành công, không tìm thấy   -> Optional.empty()
Timeout/permission/data error    -> exception hoặc Result.Failure
```

Nếu chính sách cho phép dùng cache khi timeout, hãy **phân loại loại lỗi được phép fallback**, ghi nhận trạng thái “degraded” theo cách thích hợp, không âm thầm đánh đồng với empty.

### 5.2. `List.copyOf` và `Stream.toList` có chính sách `null` khác nhau

```java
import java.util.Arrays;
import java.util.List;

List<String> withNull = Arrays.asList("A", null);

List<String> streamResult = withNull.stream().toList();
System.out.println(streamResult.size()); // 2

// List.copyOf(withNull); // Ném NullPointerException.
```

`Stream.toList()` trả danh sách không cho sửa và **có thể chứa null**; `List.copyOf` từ chối phần tử `null`. Nếu thay `toList()` bằng `List.copyOf(...)` để “tối ưu/chuẩn hóa”, behavior khi nguồn có `null` đã đổi.

Một tối ưu có thể **chủ động thắt chặt hợp đồng** bằng validation, nhưng đó là thay đổi API/miền cần phối hợp người gọi và kiểm thử, không nên được gắn nhãn “refactor tương đương” nếu chưa chứng minh.

## 6. Bất biến dữ liệu và aliasing: sao chép ở đâu cho đúng?

Một collection có thể trả cùng giá trị ngay khi gọi nhưng thay đổi về sau nếu nó giữ một **alias** tới dữ liệu mutable của bên gọi.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

class SnapshotContract {
    public static void main(String[] args) {
        List<String> input =
            new ArrayList<>(List.of("A"));

        List<String> view =
            Collections.unmodifiableList(input);
        List<String> snapshot =
            List.copyOf(input);

        input.add("B");

        System.out.println(view);     // [A, B]
        System.out.println(snapshot); // [A]
    }
}
```

`Collections.unmodifiableList(input)` ngăn caller sửa **qua view**, nhưng vẫn phản ánh sửa đổi của backing list. `List.copyOf(input)` cho snapshot cấu trúc không phản ánh thay đổi tiếp theo của nguồn mutable.

### 6.1. Không suy từ `final` rằng dữ liệu bất biến

```java
final List<String> names =
    new ArrayList<>(List.of("A"));

names.add("B"); // Hợp lệ dù reference final.
```

`final` cố định liên kết tham chiếu; nó không đóng băng object bên trong. Tương tự, record chứa `List<MutableItem>` hoặc `byte[]` có thể vẫn cho caller thay đổi dữ liệu qua alias.

### 6.2. Một bản copy nông không chữa alias của phần tử

```java
import java.util.List;

final class MutableTag {
    String name;
    MutableTag(String name) { this.name = name; }
}

MutableTag tag = new MutableTag("A");
List<MutableTag> snapshot = List.copyOf(List.of(tag));
tag.name = "B";

System.out.println(snapshot.get(0).name); // B
```

Để giữ snapshot bất biến theo dữ liệu công khai, có thể dùng value object bất biến cho phần tử, copy phòng vệ thành phần mutable, hoặc đặt hợp đồng ownership không cho sửa những object còn được chia sẻ. **Không nhất thiết deep-copy cả object graph** nếu từng phần tử đã có hợp đồng bất biến và có thể được chia sẻ an toàn.

### 6.3. Tối ưu copy bằng mutation cục bộ, không lộ buffer

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

static List<String> cleaned(List<String> input) {
    Objects.requireNonNull(input, "input");
    List<String> buffer = new ArrayList<>(input.size());

    for (String value : input) {
        String s = Objects.requireNonNull(value).strip();
        if (!s.isEmpty()) buffer.add(s);
    }

    return List.copyOf(buffer);
}
```

Bộ đệm được cấp phát **cục bộ cho lời gọi**, không được trả ra khi còn mutable. Hàm không sửa input và công bố kết quả không cho sửa. Với đầu vào ổn định, đây vẫn là phép biến đổi có thể suy luận theo giá trị, dù implementation dùng `add`.

**Lưu ý hiệu năng:** `List.copyOf` có thể thêm bước copy khi đóng băng, nhưng không có gì biện minh cho việc tạo **toàn bộ snapshot sau từng phần tử** nếu chỉ cần một kết quả cuối. Đừng tối ưu bằng cách trả luôn `buffer` khi API đã hứa output unmodifiable.

## 7. Hoán đổi `map` và `filter`: phép biến đổi phải giữ đúng miền và lỗi

Với các hàm thuần, toàn phần (*total*), ta có thể phân tích xem một filter có được đẩy lên trước phép map để giảm số phần tử cần chuyển đổi hay không. Nhưng **không có quy tắc tổng quát rằng `filter` và `map` đổi chỗ luôn tương đương**: predicate ở hai phía đang kiểm tra **hai kiểu dữ liệu khác nhau** và thời điểm ném ngoại lệ cũng có thể thay đổi.

### 7.1. Phép tối ưu nhìn có vẻ hợp lý nhưng đổi hành vi

```java
import java.util.List;

List<String> input = List.of("12", "bad", "7");

// Bản gốc: parse mọi phần tử; "bad" gây NumberFormatException.
// List<Integer> original = input.stream()
//     .map(Integer::parseInt)
//     .filter(number -> number > 0)
//     .toList();

// Bản mới: bỏ phần tử sai dạng trước khi parse.
List<Integer> changed = input.stream()
    .filter(text -> text.matches("[0-9]+"))
    .map(Integer::parseInt)
    .toList();

System.out.println(changed); // [12, 7]
```

Về mặt nghiệp vụ, hai phiên bản khác nhau: bản gốc **báo lỗi khi dữ liệu sai**, bản mới **bỏ qua dữ liệu sai**. Trong một báo cáo tài chính hoặc pipeline import, “sai định dạng” thường không đồng nghĩa “không cần xử lý”.

Nếu chính sách mới muốn bỏ dòng sai, đó là một **thay đổi hợp đồng có chủ đích**, cần đặc tả và kiểm thử; không nên gọi nó là refactor tương đương chỉ vì chương trình chạy nhanh hơn.

### 7.2. Điều kiện để đẩy bộ lọc qua phép biến đổi

Giả sử một phép ánh xạ `f: A → B` và một điều kiện `p: B → boolean`. Muốn kiểm tra ngay trên `A`, ta cần một predicate `q: A → boolean` sao cho với mọi đầu vào hợp lệ:

\[
q(a)=p(f(a)).
\]

Ngay cả khi giữ đúng tập phần tử theo giá trị, cần xét thêm:

- `f` có **ném ngoại lệ** với phần tử bị `q` loại trước không?
- `f` hoặc `p` có **side effect**/đọc trạng thái ngoài không?
- Phép biến đổi có làm thay đổi **thứ tự hoặc số lần xuất hiện** không?
- `f` có trả `null` hoặc có trạng thái missing cần phân biệt không?

Nếu `f` là pure và total trên miền hợp lệ, luật về giá trị dễ suy luận hơn. Nếu `f` chỉ xác định trên một phần miền, việc thay đổi **thời điểm đánh giá** của nó có thể thay đổi lỗi.

### 7.3. Ví dụ có thể giữ nghĩa khi điều kiện được chứng minh

```java
import java.util.List;

List<Integer> values = List.of(-3, 0, 2, 7);

List<Integer> after = values.stream()
    .map(x -> x * 2)
    .filter(y -> y > 0)
    .toList();

List<Integer> before = values.stream()
    .filter(x -> x > 0)
    .map(x -> x * 2)
    .toList();

System.out.println(after.equals(before)); // true
```

Trong ví dụ, với số nguyên Java và phép nhân 2 theo ngữ nghĩa tràn của `int`, nếu miền đầu vào có số rất lớn, quan hệ `x > 0 ⇔ x*2 > 0` **không còn luôn đúng**. Vì vậy muốn dùng luật tối ưu như một định lý, phải **giới hạn miền đầu vào** (ví dụ \(-10^6 \le x \le 10^6\)) hoặc sử dụng số học kiểm tra tràn và xử lý lỗi phù hợp.

**Bài học:** một tối ưu hợp lệ phụ thuộc **cả hàm, predicate và miền giá trị**, không chỉ hình dạng pipeline.

## 8. Lazy evaluation: thay trình tự đánh giá có thể đổi số lần thực thi

Java Stream có tính **lười** ở các intermediate operations. Các callback trong `map`, `filter`, `peek` không nhất thiết chạy ngay khi tạo pipeline; chúng được thực thi theo nhu cầu của terminal operation, và một số phép tối ưu của Stream có thể bỏ qua xử lý các phần tử không cần thiết.

### 8.1. `limit` không chỉ giảm số phần tử đầu ra

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

class LazyExample {
    public static void main(String[] args) {
        AtomicInteger calls = new AtomicInteger();

        List<Integer> result = List.of(1, 2, 3, 4, 5)
            .stream()
            .map(x -> {
                calls.incrementAndGet();
                return x * 2;
            })
            .limit(2)
            .toList();

        System.out.println(result); // [2, 4]
        // Trong pipeline tuần tự này, chỉ cần hai phần tử đầu.
    }
}
```

`calls` chỉ nhằm **quan sát trong ví dụ**, không nên là một ràng buộc nghiệp vụ của mapper. Nếu ta di chuyển việc gửi email, ghi số lượt xem hoặc đánh dấu “đã xử lý” vào `map`, một terminal ngắn mạch có thể bỏ qua các hiệu ứng của phần tử còn lại.

### 8.2. `peek` không phù hợp cho hiệu ứng bắt buộc

```java
import java.util.List;

List<String> values = List.of("A", "B", "C");

long count = values.stream()
    .peek(value -> System.out.println("seen: " + value))
    .count();

System.out.println(count); // 3
```

Với nguồn có kích thước biết trước, `count()` **có thể được tối ưu mà không duyệt từng phần tử**, vì vậy các callback `peek` **không được bảo đảm chạy**. Đây là lý do Stream API khuyến khích callback không can thiệp và side-effect-free. Nếu nghiệp vụ yêu cầu ghi sự kiện cho từng phần tử, hãy tổ chức đường hiệu ứng riêng có quy tắc xử lý lỗi, retry và số lần thực hiện.

### 8.3. Tính toán lại hay lưu trung gian?

```java
import java.util.List;

List<String> source = List.of("  A ", "  B ");

// Mỗi terminal operation tạo một traversal mới:
long nonBlank = source.stream()
    .map(String::strip)
    .filter(s -> !s.isEmpty())
    .count();

List<String> normalized = source.stream()
    .map(String::strip)
    .filter(s -> !s.isEmpty())
    .toList();
```

Nếu cần nhiều phép thống kê trên cùng dữ liệu, có thể **tính một lần rồi tái sử dụng snapshot**, nhưng đổi lại tăng memory retention. Nếu dữ liệu rất lớn và chỉ cần tổng hợp, một vòng duyệt duy nhất với accumulator cục bộ có thể tránh giữ toàn bộ danh sách mới. **Sự đánh đổi là giữa số lần tính, lượng bộ nhớ sống và việc phải bảo toàn hợp đồng thứ tự/lỗi.**

## 9. `reduce`, monoid và điều kiện để xử lý song song an toàn

Một phép gộp có thể được chia nhỏ rồi kết hợp lại nếu toán tử gộp có **tính kết hợp** (*associativity*) và có **phần tử đơn vị đúng**. Đây là cơ sở quan trọng để nhiều thuật toán song song thực hiện reduction.

Với phép cộng số nguyên toán học:

\[
(a+b)+c = a+(b+c),\qquad a+0=0+a=a.
\]

Nhưng code chạy trên kiểu số hữu hạn, có overflow, làm tròn và exception. Vì vậy phải xác định **hợp đồng số học cụ thể** trước khi áp dụng luật trừu tượng.

### 9.1. Phép trừ không có tính kết hợp

```java
import java.util.List;

int sequential = List.of(1, 2, 3, 4)
    .stream()
    .reduce(0, (a, b) -> a - b);

int parallel = List.of(1, 2, 3, 4)
    .parallelStream()
    .reduce(0, (a, b) -> a - b);

System.out.println(sequential); // -10
// Không được dựa vào parallel == -10.
```

Do phép trừ không kết hợp, cách nhóm các phần tử có thể làm thay đổi kết quả. `reduce` song song không có phép màu để sửa một toán tử gộp sai luật. Nếu logic nghiệp vụ yêu cầu một thứ tự cộng/trừ cụ thể, không được tự đổi thành parallel reduction.

### 9.2. Phần tử đơn vị phải đúng

```java
import java.util.List;

long sum = List.of(2L, 3L)
    .stream()
    .reduce(0L, Long::sum);

long wrong = List.of(2L, 3L)
    .parallelStream()
    .reduce(10L, Long::sum);

System.out.println(sum); // 5
// wrong không biểu diễn phép tổng có đơn vị 0.
```

`10L` không phải đơn vị của phép cộng. Trong reduce song song, mỗi nhánh có thể dùng identity để khởi tạo phần tích lũy, nên một identity sai gây kết quả sai phụ thuộc cách phân chia công việc. Kể cả tuần tự, `reduce(10L, Long::sum)` cũng cho kết quả **cộng thêm 10** — không phải tổng thông thường.

### 9.3. `Math.addExact` và luật kết hợp dưới ràng buộc miền

`Math.addExact(long,long)` ném `ArithmeticException` khi phép cộng vượt phạm vi `long`. Với **các số không âm** mà tổng toán học nằm trong miền `long`, mọi tổng phụ của một nhóm con cũng nằm trong miền, nên việc gom nhóm bằng phép cộng exact vẫn cho tổng chính xác.

Với **các số có dấu tùy ý**, các cách nhóm khác nhau có thể **ném ngoại lệ ở bước trung gian khác nhau** dù tổng toán học cuối vẫn có thể biểu diễn được. Ví dụ:

```java
long max = Long.MAX_VALUE;

// (max + 1) + (-1) sẽ ném ở phép cộng đầu.
// max + (1 + (-1)) có thể trả max.
```

Vì vậy, không được tuyên bố mọi biến đổi reduction là tương đương về ngoại lệ chỉ vì phép cộng số nguyên toán học có tính kết hợp. Muốn bảo toàn hợp đồng báo lỗi/không báo lỗi **không phụ thuộc grouping**, có thể dùng `BigInteger` cho tổng trung gian rồi kiểm tra phạm vi ở cuối, nếu nghiệp vụ cho phép cách đó.

### 9.4. Không giấu state dùng chung trong accumulator

```java
// Phản mẫu nếu parallelStream dùng chung HashMap bên ngoài:
// Map<String, Long> totals = new HashMap<>();
// lines.parallelStream().forEach(line ->
//     totals.merge(line.sku(), line.quantity(), Long::sum)
// );
```

Nếu cần parallel collect, sử dụng Collector/combiner đúng hợp đồng và kiểm tra reducer không phụ thuộc thứ tự, hoặc phân vùng dữ liệu với bộ chứa riêng rồi gộp ở một bước rõ. **Mutable accumulation cục bộ do một worker sở hữu** khác với **shared mutation không đồng bộ**.

## 10. Số thực: đổi thứ tự cộng có thể đổi giá trị

Số thực dạng `double` tuân theo số học dấu phẩy động hữu hạn. Phép cộng **không kết hợp chính xác** do làm tròn:

```java
class FloatingPointOrder {
    public static void main(String[] args) {
        double a = 1.0e16;
        double b = -1.0e16;
        double c = 1.0;

        double left = (a + b) + c;
        double right = a + (b + c);

        System.out.println(left);  // 1.0
        System.out.println(right); // 0.0
    }
}
```

Nếu một thống kê dùng `DoubleStream.sum()` hoặc reduction với phép cộng double, thay đổi **thứ tự, nhóm phần tử hoặc chiến lược tính** có thể thay đổi một số bit kết quả. Điều này có thể chấp nhận trong tính toán xấp xỉ với error budget rõ, nhưng không được coi là tương đương tuyệt đối khi contract yêu cầu kết quả bit-for-bit.

### 10.1. Xác định mức chính xác cần bảo vệ

Ba dạng hợp đồng có thể khác nhau:

1. **Chính xác theo số nguyên:** ví dụ tiền ở đơn vị nhỏ nhất, phép cộng kiểm tra tràn.
2. **Chính xác theo decimal/rounding policy:** ví dụ quy tắc thuế với `BigDecimal` và chế độ làm tròn.
3. **Xấp xỉ có giới hạn sai số:** ví dụ mô phỏng khoa học cho phép sai số tương đối và tuyệt đối được công bố.

Nếu test chỉ so sánh `double` bằng `==` cho dữ liệu đẹp, nó không phát hiện sai khác ở vùng gần giới hạn hoặc khi phân bố dữ liệu thay đổi. Nhưng ngược lại, một phép so sánh tolerance không được dùng tùy tiện để bỏ qua lỗi trong **tài chính có quy tắc cents chính xác**.

### 10.2. `BigDecimal` cũng có hợp đồng scale

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

System.out.println(a.compareTo(b) == 0); // true
System.out.println(a.equals(b));         // false
```

`compareTo` so sánh giá trị số, còn `equals` xét cả scale. Nếu “tối ưu” bằng cách chuẩn hóa `stripTrailingZeros()` rồi dùng làm khóa Map, có thể thay đổi semantics về equality/hashing. Đó là quyết định hợp đồng cần kiểm soát, không chỉ là thay đổi bộ nhớ.

## 11. Giá trị tiền: ưu tiên hợp đồng chính xác hơn phép tính “rẻ”

Giả sử nghiệp vụ tính tổng cents của mỗi dòng:

```java
long itemCents = Math.multiplyExact(unitCents, quantity);
long totalCents = Math.addExact(runningTotal, itemCents);
```

So với:

```java
long itemCents = unitCents * quantity;
long totalCents = runningTotal + itemCents;
```

phiên bản sau bỏ kiểm tra tràn. Với dữ liệu nhỏ, hai phiên bản cho cùng kết quả; với dữ liệu cực lớn, phiên bản sau có thể **tràn và trả số sai**, thậm chí âm. Nếu hợp đồng yêu cầu phát hiện overflow, tối ưu đúng không được bỏ `Math.multiplyExact`/`Math.addExact` chỉ vì muốn giảm chi phí.

### 11.1. Hãy xây dựng một kiểu giá trị chặn dữ liệu không hợp lệ

```java
import java.util.Objects;

record OrderLine(String sku, long unitCents, int quantity) {
    OrderLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || unitCents < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
    }

    long amountCents() {
        return Math.multiplyExact(unitCents, (long) quantity);
    }
}
```

Khi đã có `OrderLine` hợp lệ và bất biến, code tổng hợp không cần kiểm tra đi kiểm tra lại mọi field trong từng mapper. Điều đó giúp cả tính đúng lẫn tối ưu, nhưng vẫn cần kiểm tra overflow **sau phép nhân**, vì hai số không âm hợp lệ không đảm bảo tích nằm trong `long`.

### 11.2. Đừng “tăng tốc” bằng số thực cho cents

```java
// Phản mẫu nếu nghiệp vụ cần cents chính xác:
// double total = 0.0;
// for (OrderLine line : lines) {
//     total += line.unitCents() * line.quantity() / 100.0;
// }
```

Với các phép toán tiền tệ, việc đổi `long cents` sang `double` cần một **quyết định về sai số, overflow, rounding và số chữ số**, không chỉ benchmark. Một tối ưu hợp lệ phải tôn trọng kiểu giá trị và bất biến miền; nếu buộc thay kiểu, đó là thay đổi thiết kế phải được duyệt và kiểm thử độc lập.

## 12. Case study Java 17: tối ưu gộp đơn hàng mà vẫn giữ hợp đồng

Ta xây dựng một hàm tổng hợp danh sách dòng hàng thành tổng tiền theo SKU. Đây là bài toán đủ nhỏ để đọc một lần, nhưng chứa những ràng buộc dễ bị phá khi tối ưu.

**Hợp đồng:**

1. Mỗi dòng có `sku` không rỗng, giá đơn vị `unitCents >= 0`, số lượng `quantity > 0`.
2. SKU trùng phải được **gộp tổng tiền**, không được mất hoặc tính lặp sai.
3. Danh sách SKU trong kết quả giữ **thứ tự xuất hiện đầu tiên** trong input.
4. Tổng theo SKU và grand total tính bằng **`Math.multiplyExact`/`Math.addExact`**; tràn số phải báo lỗi, không trả giá trị sai.
5. Input không bị sửa; output là snapshot không cho sửa.
6. Input rỗng trả báo cáo với **0 cents** và danh sách rỗng.
7. Phép tính không tự đọc file, mạng, thời gian hay global mutable state.

Ta so sánh một bản **baseline dễ hiểu nhưng quét lại dữ liệu** với bản **optimized dùng bộ đệm `LinkedHashMap` cục bộ**.

### 12.1. Mã Java đầy đủ

Tạo file `OrderReportExample.java` trên Java 17:

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class OrderReportExample {
    record Line(String sku, long unitCents, int quantity) {
        Line {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || unitCents < 0 || quantity <= 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }

        long amountCents() {
            return Math.multiplyExact(unitCents, (long) quantity);
        }
    }

    record SkuTotal(String sku, long cents) {
        SkuTotal {
            Objects.requireNonNull(sku, "sku");
            if (cents < 0) {
                throw new IllegalArgumentException("Negative total");
            }
        }
    }

    record Report(List<SkuTotal> rows, long grandTotalCents) {
        Report {
            rows = List.copyOf(rows);
            if (grandTotalCents < 0) {
                throw new IllegalArgumentException("Negative grand total");
            }
        }
    }

    // Baseline: mỗi SKU được tổng hợp bằng một lượt duyệt input.
    static Report baseline(List<Line> input) {
        Objects.requireNonNull(input, "input");

        List<String> skuOrder = input.stream()
            .map(line -> Objects.requireNonNull(line, "line").sku())
            .distinct()
            .toList();

        List<SkuTotal> rows = skuOrder.stream()
            .map(sku -> {
                long total = input.stream()
                    .filter(line -> line.sku().equals(sku))
                    .mapToLong(Line::amountCents)
                    .reduce(0L, Math::addExact);
                return new SkuTotal(sku, total);
            })
            .toList();

        long grandTotal = rows.stream()
            .mapToLong(SkuTotal::cents)
            .reduce(0L, Math::addExact);

        return new Report(rows, grandTotal);
    }

    // Optimized: gộp một lần, giữ encounter order bằng LinkedHashMap.
    static Report optimized(List<Line> input) {
        Objects.requireNonNull(input, "input");

        Map<String, Long> local = new LinkedHashMap<>();

        for (Line line : input) {
            Objects.requireNonNull(line, "line");
            local.merge(
                line.sku(),
                line.amountCents(),
                Math::addExact
            );
        }

        List<SkuTotal> rows = new ArrayList<>(local.size());
        long grandTotal = 0L;
        for (Map.Entry<String, Long> entry : local.entrySet()) {
            rows.add(new SkuTotal(entry.getKey(), entry.getValue()));
            grandTotal = Math.addExact(grandTotal, entry.getValue());
        }

        return new Report(rows, grandTotal);
    }

    public static void main(String[] args) {
        List<Line> source = new ArrayList<>(List.of(
            new Line("PEN", 250L, 2),
            new Line("BOOK", 1_500L, 1),
            new Line("PEN", 250L, 3)
        ));

        Report expected = baseline(source);
        Report actual = optimized(source);

        if (!expected.equals(actual)) {
            throw new AssertionError(
                "Optimized changed the contract"
            );
        }

        System.out.println(actual);
        // Report[rows=[SkuTotal[sku=PEN, cents=1250],
        // SkuTotal[sku=BOOK, cents=1500]], grandTotalCents=2750]

        // Caller sửa input về sau không làm thay đổi output cũ.
        source.add(new Line("OTHER", 100L, 1));
        if (actual.rows().size() != 2) {
            throw new AssertionError("Output changed after return");
        }

        // API output không cho sửa qua List.
        try {
            actual.rows().clear();
            throw new AssertionError("Output should be unmodifiable");
        } catch (UnsupportedOperationException expectedError) {
            // Đúng contract.
        }

        System.out.println("PASS");
    }
}
```

### 12.2. Giải thích vì sao hai cách giữ cùng nghĩa trên miền hợp lệ

**Bản baseline:**

1. `map(Line::sku).distinct()` lấy các SKU theo **lần xuất hiện đầu tiên** vì Stream tuần tự có encounter order từ `List`.
2. Với từng SKU, duyệt mọi dòng và cộng các amount phù hợp.
3. Dùng `Math.multiplyExact` trong `amountCents()` và `Math.addExact` cho tổng.
4. Tạo `Report` và đóng băng danh sách qua constructor.

**Bản optimized:**

1. `LinkedHashMap` giữ **thứ tự lần đầu insert key**, còn `merge` cập nhật giá trị của key hiện có.
2. Duyệt mỗi dòng một lần, cộng amount vào tổng của SKU tương ứng.
3. Duyệt entries theo thứ tự insert, tạo `SkuTotal` theo đúng thứ tự được yêu cầu.
4. Cộng grand total bằng số học exact và tạo `Report` đóng băng kết quả.

Do `unitCents >= 0`, `quantity > 0`, mỗi amount và tổng đều không âm. Với các đầu vào cho tổng toán học nằm trong miền `long`, cách nhóm khác nhau không đổi kết quả. Với dữ liệu vượt phạm vi, cả hai được thiết kế **ném `ArithmeticException`**, thay vì trả số sai. Hợp đồng **không cam kết thứ tự kiểm tra lỗi** nếu input đồng thời chứa nhiều lỗi độc lập.

### 12.3. So sánh độ phức tạp

Gọi \(n\) là số dòng và \(u\) là số SKU khác nhau, với \(0\le u\le n\).

- Bản baseline tạo danh sách SKU duy nhất rồi **duyệt \(n\) dòng cho mỗi SKU**. Tổng hợp nhóm tốn khoảng \(O(nu)\), trong trường hợp gần như mỗi dòng một SKU có thể là \(O(n^2)\).
- Bản optimized duyệt \(n\) dòng và thực hiện các thao tác hash map kỳ vọng gần \(O(1)\) mỗi dòng, rồi duyệt \(u\) nhóm để tạo output: **thời gian kỳ vọng \(O(n+u)\)**, bỏ qua chi phí băm chuỗi phụ thuộc độ dài SKU và các yếu tố implementation.
- Bản optimized cần bộ đệm map với \(O(u)\) entries và danh sách output với \(O(u)\) phần tử. Bản baseline tạo danh sách SKU và danh sách kết quả, nhưng quét input nhiều lần.

\[
T_{\mathrm{baseline}}(n,u)=O(nu),\qquad
\mathbb{E}[T_{\mathrm{optimized}}(n,u)]=O(n+u).
\]

**Không biến big-O thành tuyên bố số mili-giây.** Với dữ liệu rất nhỏ, cách dùng `LinkedHashMap` có thể không đáng thêm abstraction; performance thực phụ thuộc hash cost, allocation, JIT, cache locality và tần suất gọi. Bậc độ phức tạp chỉ cho một giả thuyết đáng đo, không cho biết mức cải thiện cụ thể.

### 12.4. Những tối ưu “có vẻ nhanh hơn” nhưng không đúng hợp đồng

| Thay đổi | Rủi ro |
| --- | --- |
| `LinkedHashMap` → `HashMap` | Mất bảo đảm thứ tự SKU đầu tiên |
| `List<SkuTotal>` → `Set<SkuTotal>` | Thay hình dạng/thứ tự dữ liệu và semantics duplicate |
| `Math::addExact` → `Long::sum` | Không còn báo lỗi tràn như hợp đồng |
| `Report.rows` trả `ArrayList` mutable | Người gọi có thể sửa báo cáo đã trả |
| `Map.merge` trên một shared static map | Kết quả các request có thể ảnh hưởng nhau |
| `input.parallelStream().forEach(local::merge)` | `LinkedHashMap` không an toàn cho nhiều writer đồng thời |
| Bắt mọi exception rồi trả `new Report(List.of(), 0)` | Dữ liệu hỏng bị báo là báo cáo rỗng hợp lệ |
| Dùng `double` để cộng tiền | Có nguy cơ sai số/đổi semantics số học |

### 12.5. Giới hạn của ví dụ

Một `List<Line>` bị thread khác sửa **đồng thời trong lúc hàm đang duyệt** không được bảo đảm snapshot nhất quán; hợp đồng giả định input ổn định trong lời gọi. Một stream từ database đòi kiểm soát isolation, cursor và lỗi I/O riêng. Hai bản cùng tạo report in-memory, không giải quyết consistency của nguồn bên ngoài.

Mục tiêu của ví dụ là cho thấy **tối ưu cấu trúc thuật toán ở trong pure core** có thể giảm duyệt/cấp phát mà vẫn giữ bản sắc dữ liệu, thay vì chỉ đổi `stream()` thành `for` theo cảm tính.

## 13. Bậc chi phí, trạng thái cục bộ và cơ hội tối ưu có giới hạn

Không phải mọi object trung gian đều là bottleneck. Nhưng một số mô hình có chi phí dễ nhìn:

### 13.1. Copy toàn bộ sau mỗi append

```java
import java.util.ArrayList;
import java.util.List;

static List<Integer> repeatedCopy(int n) {
    List<Integer> result = List.of();
    for (int i = 0; i < n; i++) {
        List<Integer> next = new ArrayList<>(result);
        next.add(i);
        result = List.copyOf(next);
    }
    return result;
}
```

Việc copy các danh sách có độ dài `0,1,2,...,n−1` tạo tổng công việc:

\[
\sum_{i=0}^{n-1}i=\frac{n(n-1)}{2}=O(n^2).
\]

Nếu yêu cầu chỉ là trả **một snapshot cuối cùng**, một buffer cục bộ:

```java
import java.util.ArrayList;
import java.util.List;

static List<Integer> buildThenFreeze(int n) {
    if (n < 0) throw new IllegalArgumentException("Negative size");

    List<Integer> buffer = new ArrayList<>(n);
    for (int i = 0; i < n; i++) {
        buffer.add(i);
    }
    return List.copyOf(buffer);
}
```

có tổng chi phí tuyến tính theo \(n\) trong mô hình `ArrayList` (append amortized, freeze một lần). Hợp đồng output vẫn unmodifiable. Nhưng nếu hệ thống cần **mọi phiên bản trung gian còn hợp lệ sau mỗi bước** để làm undo/history, hai cách không còn cùng yêu cầu; khi đó cần cân nhắc persistent data structures có structural sharing.

### 13.2. Không sao chép khi không cần, nhưng đừng trả alias mutable

```java
// Sai nếu API hứa snapshot độc lập mà source có thể được sửa:
// if (inputAlreadySorted) return input;
```

Nếu cần snapshot bất biến, có thể dùng `List.copyOf(input)` cho cấu trúc; API có quyền tái sử dụng một source đã là unmodifiable list phù hợp. **Không nên giả định luôn có allocation hay không có allocation** — hãy dựa vào contract và phép đo. Với phần tử mutable, vẫn cần bất biến ở cấp phần tử.

### 13.3. Dùng đúng kiểu lưu trữ

Khi chỉ cộng hàng triệu giá trị nguyên, `long[]` hoặc `LongStream` có thể giảm boxing trong các phép tính so với `List<Long>` với wrapper, tùy dữ liệu nguồn. Nhưng trả mảng mutable cho caller sẽ đổi hợp đồng bất biến; có thể tính **một kết quả tổng hợp bất biến** rồi trả `long`, hoặc dùng defensive copy nếu cần xuất cả mảng.

Lựa chọn representation chịu ảnh hưởng:

- Số phần tử và số phiên bản được giữ.
- Mẫu truy cập: tuần tự, random lookup, cập nhật theo khóa.
- Hệ số hằng: object headers, pointer chasing, băng thông bộ nhớ.
- JIT/escape analysis, allocation và GC.
- Dữ liệu có cần đi qua thư viện/serialization khác không.

**Đừng tối ưu bỏ một allocation nhưng tạo thêm hai lượt I/O hoặc tăng p99.**

## 14. Cache và memoization: nhanh hơn chỉ khi key biểu diễn đủ ngữ nghĩa

**Memoization** lưu kết quả của một hàm để lời gọi sau với cùng đầu vào không phải tính lại. Với một hàm thuần `f(x)`, ý tưởng cơ bản là:

```text
cache[x] có giá trị? -- Có --> trả cache[x]
          |
         Không
          |
        tính f(x)
          |
      lưu cache[x], trả kết quả
```

Điều kiện quan trọng là **đầu vào thực sự xác định đầu ra**. Nếu hàm còn phụ thuộc cấu hình, thời gian, tỷ giá, phiên bản catalog hay database, thì cache chỉ theo một phần tham số có thể trả dữ liệu **cũ hoặc sai**.

### 14.1. Cache key phải bao gồm phiên bản dữ liệu ảnh hưởng kết quả

Giả sử giá một SKU phụ thuộc vào **phiên bản bảng giá**. Cache chỉ theo SKU sẽ có nguy cơ trả giá của phiên bản cũ:

```java
// Không đủ nếu catalog có nhiều phiên bản:
// Map<String, Long> priceBySku;
```

Ta có thể biểu diễn key đầy đủ:

```java
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.ToLongFunction;

record PriceKey(String sku, long catalogVersion) {
    PriceKey {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || catalogVersion < 0) {
            throw new IllegalArgumentException("Invalid price key");
        }
    }
}

final class VersionedPriceMemo {
    private final ConcurrentHashMap<PriceKey, Long> values =
        new ConcurrentHashMap<>();

    long getOrCompute(
        PriceKey key,
        ToLongFunction<PriceKey> pureCalculation
    ) {
        Objects.requireNonNull(key, "key");
        Objects.requireNonNull(pureCalculation, "pureCalculation");
        return values.computeIfAbsent(
            key,
            k -> pureCalculation.applyAsLong(k)
        );
    }
}
```

Đây là ví dụ **hàm tính thuần từ `PriceKey`**. `ConcurrentHashMap` cho phép nhiều thread truy cập theo hợp đồng concurrency của nó, nhưng cache vẫn là **state mutable bên trong implementation**, có chi phí bộ nhớ và vòng đời.

**Điều kiện:** nếu `pureCalculation` còn tự đọc giá hiện tại từ database mà `catalogVersion` không thực sự xác định snapshot được đọc, thì key vẫn **chưa đủ** để bảo đảm kết quả lặp lại. Tên biến “pureCalculation” chỉ nêu ý định, kiểu `ToLongFunction` không cưỡng chế tính thuần khiết.

### 14.2. Chi phí và rủi ro

| Lợi ích tiềm năng | Chi phí/rủi ro |
| --- | --- |
| Giảm tính toán lặp hoặc truy vấn đắt | Dữ liệu cache có thể stale |
| Cải thiện latency khi hit | Tăng live heap và áp lực GC |
| Có thể tránh cùng tính lại một số key | Contention khi nhiều thread vào cùng key |
| Giảm tải downstream | Invalidation, eviction, TTL, observability phức tạp |
| Cho phép tái sử dụng giá trị bất biến | Key/value mutable có thể phá semantics equality |

Cache trên `ConcurrentHashMap` như ví dụ là **không giới hạn dung lượng**. Nếu số cặp SKU–version tăng mãi, live memory cũng có thể tăng mãi. Hệ thống thật cần **giới hạn, eviction/TTL, metric hit–miss và policy vô hiệu hóa**, không chỉ thêm `computeIfAbsent` rồi gọi là tối ưu.

### 14.3. Không nhầm absent với lỗi

Nếu repository trả `Optional<Product>`, một `Optional.empty()` do **truy vấn thành công nhưng không có bản ghi** có thể được cache theo chính sách ngắn hạn; còn timeout không tự tương đương với empty. Không nên bắt mọi exception rồi cache `Optional.empty()` để “tránh gọi lại nguồn lỗi”.

Ngoài ra, `ConcurrentHashMap` không nhận `null` làm value. Nếu cần cache trạng thái “không có giá trị”, dùng kiểu có thể biểu diễn absence như `Optional<T>` trong value (với hợp đồng và TTL phù hợp), hoặc thư viện cache hỗ trợ negative caching có kiểm soát.

### 14.4. Không đưa side effect bắt buộc chỉ một lần vào hàm tính cache

`computeIfAbsent` là công cụ cache, không phải transaction/gửi thông báo “exactly once” cho cả hệ thống. Không dùng mapping function để gửi email, thực hiện thanh toán hoặc ghi audit như một hiệu ứng mà nghiệp vụ yêu cầu **chỉ được xảy ra một lần**, vì lifecycle, lỗi và cạnh tranh cần được xử lý ở nơi khác.

## 15. Đổi sang song song có thể làm sai hợp đồng

Một phép biến đổi trên các phần tử độc lập có thể **có cơ hội** chạy song song. Nhưng **không phụ thuộc dữ liệu** chưa đủ để bảo đảm **không phụ thuộc hiệu ứng**.

### 15.1. Phản mẫu: cập nhật bộ chứa mutable dùng chung

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> shared = new ArrayList<>();

List.of(1, 2, 3, 4).parallelStream()
    .forEach(value -> shared.add(value * 2));
```

Đây là phản mẫu: `ArrayList` không hỗ trợ nhiều writer gọi `add` đồng thời không đồng bộ. Hành vi có thể mất dữ liệu, thứ tự bất định hoặc lỗi. **Đầu vào bất biến không tự làm đầu ra được cập nhật qua alias trở nên thread-safe.**

Viết theo hướng tạo giá trị:

```java
import java.util.List;

List<Integer> result = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(value -> value * 2)
    .toList();
```

Pipeline này dùng phép biến đổi không sửa state ngoài; `Stream.toList()` trả danh sách không cho sửa. Với nguồn List có encounter order, `toList()` giữ encounter order; thực thi song song không đồng nghĩa kết quả được xếp theo thời điểm thread hoàn tất.

### 15.2. `forEach` và `forEachOrdered` không đồng nghĩa

```java
import java.util.List;

List.of("A", "B", "C")
    .parallelStream()
    .forEach(System.out::println);

List.of("A", "B", "C")
    .parallelStream()
    .forEachOrdered(System.out::println);
```

`forEach` trong Stream song song không cam kết thứ tự thực hiện theo encounter order. `forEachOrdered` yêu cầu thực hiện tác vụ theo encounter order nếu nguồn có thứ tự, nhưng **điều đó có thể giảm cơ hội thực thi song song hiệu quả**, và callback có hiệu ứng vẫn phải tuân thủ an toàn luồng, tài nguyên và hợp đồng riêng.

### 15.3. Không suy rằng parallel reduction giữ cùng lỗi

Nếu accumulator không kết hợp, có side effect, hoặc phép cộng có overflow phụ thuộc nhóm, đổi từ `stream()` sang `parallelStream()` có thể đổi **giá trị, loại lỗi được quan sát hoặc thời điểm hiệu ứng**. Chỉ nên làm khi:

1. Đã xác định rõ luật **identity và associativity** trên miền dữ liệu/hợp đồng.
2. Callback stateless/non-interfering hoặc dùng Collector có combiner đúng.
3. Không có yêu cầu thứ tự mà parallel mode có thể làm mất.
4. Thư viện gọi trong callback an toàn khi chạy đồng thời.
5. Benchmark chứng minh lợi ích so với overhead scheduling, contention và băng thông.

### 15.4. Snapshot và publication

Một số hệ thống tối ưu đọc bằng việc **công bố snapshot bất biến** để nhiều reader không cần khóa quanh từng phần tử. Nhưng việc đưa reference snapshot sang thread khác vẫn cần một cơ chế **safe publication** phù hợp.

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;

final class ConfigSnapshots {
    private final AtomicReference<List<String>> current =
        new AtomicReference<>(List.of());

    List<String> snapshot() {
        return current.get();
    }

    void replace(List<String> newConfig) {
        current.set(List.copyOf(newConfig));
    }
}
```

Đoạn này công bố một snapshot danh sách `String` qua `AtomicReference`; reader nhận một phiên bản ổn định, writer phải tạo bản mới. Đây là một đánh đổi: **đọc rẻ hơn, ghi cần copy và giữ phiên bản cũ có thể tăng live heap**.

Nếu trạng thái gồm nhiều field phải nhất quán với nhau, cần gói chúng vào **một value object bất biến** và publish một reference; cập nhật nhiều field độc lập không tự thành một transaction.

### 15.5. Lambda CAS có thể được đánh giá lại

```java
// Đừng đặt side effect nghiệp vụ vào AtomicReference.updateAndGet:
// state.updateAndGet(old -> {
//     notification.send("updated"); // Có thể gửi nhiều lần!
//     return makeNewState(old);
// });
```

Khi có tranh chấp, hàm updater có thể chạy lại sau lần CAS không thành công. Điều này làm ranh giới giữa **hàm biến đổi trạng thái thuần khiết** và **hiệu ứng phát sự kiện** trở nên rất quan trọng. Một bài tối ưu dùng CAS có thể nhanh hơn khóa trong tình huống nào đó, nhưng không được đặt hiệu ứng không-idempotent vào nơi có thể retry.

## 16. Lazy I/O và vòng đời tài nguyên: ít allocation không bù được leak

Chuyển việc đọc file từ `readAllLines` sang Stream lười có thể giảm peak memory, nhưng Stream cần được **đóng đúng thời điểm**.

### 16.1. Tổng hợp file theo dòng không giữ toàn bộ file trong RAM

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

final class FileStatistics {
    static long countNonBlank(Path path) throws IOException {
        try (Stream<String> lines = Files.lines(path)) {
            return lines
                .filter(line -> !line.isBlank())
                .count();
        }
    }
}
```

`Files.lines` tạo một Stream có nguồn I/O cần đóng; `try-with-resources` đảm bảo đóng khi ra khỏi scope. Dữ liệu được tiêu thụ theo pipeline, không phải giữ toàn bộ danh sách dòng trong bộ nhớ chỉ để đếm.

**Giới hạn:** lỗi đọc ở giai đoạn xử lý Stream có thể xuất hiện dưới dạng ngoại lệ liên quan I/O, bao gồm `UncheckedIOException` theo hợp đồng Java API; cần phân loại và báo đúng. Không nên bắt mọi exception rồi trả `0` vì “đếm lỗi” không đồng nghĩa “file không có dòng”.

### 16.2. Phản mẫu: trả Stream đang gắn với tài nguyên đã đóng

```java
// Sai: Stream được trả ra nhưng file đã đóng khi rời try.
// Stream<String> broken(Path path) throws IOException {
//     try (Stream<String> stream = Files.lines(path)) {
//         return stream;
//     }
// }
```

Nếu muốn cho bên gọi xử lý Stream lười, phải thiết kế **ai có trách nhiệm đóng** và lifecycle khi phát sinh lỗi; một lựa chọn khác là nhận callback xử lý bên trong scope có tài nguyên hoặc trả một value object thống kê đủ dùng.

### 16.3. Hoãn tính toán có thể kéo dài thời gian giữ tài nguyên

Lazy evaluation không có nghĩa dữ liệu miễn phí. Một iterator/cursor mở lâu có thể giữ database connection, lock hoặc memory. Việc tối ưu allocation bằng cách giữ một nguồn lười cần được đo cùng **thời gian giữ connection, backpressure, timeout và khả năng đóng khi hủy**.

### 16.4. Tạo nhiều tác vụ async không phải tối ưu vô hạn

`CompletableFuture.supplyAsync(() -> blockingQuery())` có thể giúp thread gọi tiếp tục, nhưng worker vẫn bị chặn trong truy vấn. Bắn hàng nghìn task đồng thời vào một downstream có pool kết nối giới hạn có thể tăng queue, timeout và p99 thay vì cải thiện throughput. Phải kiểm soát **số tác vụ đang chạy, executor, semaphore/rate limit và deadline**.

Đây là một ví dụ khác của việc giữ **hợp đồng tài nguyên và lỗi**: tối ưu “chạy song song” không được đẩy hệ thống vào từ chối request hoặc trả kết quả rỗng giả.

## 17. Cache, snapshot và tối ưu đều cần chính sách vòng đời

Một tối ưu không chỉ tiêu CPU khi chạy, mà còn ảnh hưởng **dữ liệu sống (*live set*)**:

```text
Memoization không giới hạn  -> cache lớn dần, khó GC
Giữ 100 snapshot           -> nhiều phiên bản không được thu hồi
Copy-on-write              -> mỗi lần ghi có thể tạo array mới
Persistent structure       -> giảm copy nhờ chia sẻ nhưng giữ nút chung
Lazy cursor                -> có thể giữ tài nguyên ngoài heap hoặc kết nối
Buffer cục bộ              -> memory peak tăng trong lúc xây; sau lời gọi có thể thu hồi
```

Đặc tính bền vững của một tối ưu cần được đánh giá dưới workload kéo dài, không chỉ microbenchmark chạy 1000 phần tử một lần.

### 17.1. Cân bằng throughput và memory

Một cache giúp trả kết quả nhanh hơn khi hit nhưng làm tăng heap và GC pressure. Một snapshot immutable giảm nhu cầu khóa đọc nhưng mỗi write tạo bản mới. Một thuật toán streaming giảm peak memory nhưng có thể tăng số lần đọc lại nếu phải tính nhiều phép thống kê độc lập.

Hãy ghi rõ **ngân sách** nếu có:

- Heap tối đa và peak memory cho mỗi batch/request.
- Số bản snapshot/cache entry được giữ.
- Throughput tối thiểu và p99 tối đa.
- Số query/network calls được phép.
- Mức lỗi, timeout và tần suất retry cho downstream.
- Giới hạn độ phức tạp code mà nhóm có thể duy trì.

Không cần bịa một con số chung như “cache luôn dùng 10% heap”. Ngân sách phải dựa trên **tài nguyên, tải và mục tiêu vận hành** thực tế.

### 17.2. Hiệu năng thay đổi khi thay đổi dữ liệu

Một thuật toán `HashMap` có thể hoạt động tốt khi có rất nhiều khóa khác nhau; khi đa số bản ghi cùng một key, contention, cách gộp và phân phối workload có thể thay đổi. Một thuật toán sắp xếp có thể tốt với dữ liệu gần được sort nhưng khác trên dữ liệu ngẫu nhiên. Benchmark nên có **nhiều phân bố** thay vì chỉ một input “đẹp”.

### 17.3. Chi phí suy luận là một tài nguyên của nhóm

Một hệ thống với cache có TTL, fallback theo lỗi, multi-threaded mutation và hai tầng invalidation đòi nhiều kiểm thử và runbook hơn một pure function đơn giản. Độ phức tạp mới có thể là giá phải trả xứng đáng khi bottleneck thực rất lớn, nhưng cần được **ghi lại cùng kết quả benchmark**. Nếu lợi ích nhỏ hoặc biến mất ở production workload, loại bỏ tối ưu có thể là quyết định kỹ thuật tốt hơn.

## 18. Differential testing: so sánh bản chuẩn và bản tối ưu

**Differential testing** chạy cùng input qua hai implementation rồi so sánh kết quả theo hợp đồng. Nó đặc biệt hữu ích khi tối ưu một hàm thuần:

```text
                     Input hợp lệ
                     /          \
                    v            v
             baseline(input)  optimized(input)
                    |            |
                    +-----+------+
                          |
                  So sánh giá trị
                  + các bất biến
                  + lỗi nếu xảy ra
```

Không chỉ test một ví dụ có ba phần tử. Với một hàm tổng hợp, cần input rỗng, một SKU, nhiều SKU, SKU trùng, số lượng lớn, giá bằng 0, giá lớn, thứ tự trộn và các trường hợp tràn số.

### 18.1. Ví dụ kiểm thử hàng loạt bằng Java 17

Đặt file `OrderReportContractTest.java` **cùng package** với `OrderReportExample.java` ở mục 12:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

public class OrderReportContractTest {
    private static void compare(
        List<OrderReportExample.Line> input
    ) {
        OrderReportExample.Report baseline =
            OrderReportExample.baseline(input);
        OrderReportExample.Report optimized =
            OrderReportExample.optimized(input);

        if (!baseline.equals(optimized)) {
            throw new AssertionError(
                "Mismatch for input: " + input
            );
        }
    }

    private static void expectOverflow(Runnable action) {
        try {
            action.run();
            throw new AssertionError("Expected ArithmeticException");
        } catch (ArithmeticException expected) {
            // Phát hiện tràn đúng kiểu theo contract.
        }
    }

    public static void main(String[] args) {
        compare(List.of());
        compare(List.of(
            new OrderReportExample.Line("A", 0L, 1)
        ));
        compare(List.of(
            new OrderReportExample.Line("B", 50L, 2),
            new OrderReportExample.Line("A", 20L, 3),
            new OrderReportExample.Line("B", 10L, 5)
        ));

        Random random = new Random(20261207L);
        for (int trial = 0; trial < 1000; trial++) {
            int n = random.nextInt(80);
            List<OrderReportExample.Line> lines =
                new ArrayList<>(n);

            for (int i = 0; i < n; i++) {
                String sku = "SKU-" + random.nextInt(12);
                long unitCents = random.nextInt(10_000);
                int quantity = 1 + random.nextInt(20);

                lines.add(new OrderReportExample.Line(
                    sku, unitCents, quantity
                ));
            }

            compare(lines);
        }

        List<OrderReportExample.Line> overflow = List.of(
            new OrderReportExample.Line("A", Long.MAX_VALUE, 1),
            new OrderReportExample.Line("A", 1L, 1)
        );

        expectOverflow(() -> OrderReportExample.baseline(overflow));
        expectOverflow(() -> OrderReportExample.optimized(overflow));

        System.out.println("PASS");
    }
}
```

Seed cố định làm tập test tái lập. Nhưng **1000 input tự sinh không chứng minh tương đương cho mọi input**: test chỉ là bằng chứng thực nghiệm trong miền sinh dữ liệu. Bằng chứng tốt hơn còn cần **lập luận về invariants, thứ tự và tính kết hợp** như mục 12.

### 18.2. Vì sao không chỉ so sánh một tổng số?

Hai report đều có `grandTotalCents = 2750` nhưng một report có thể trả thứ tự `BOOK, PEN` thay vì `PEN, BOOK`; hoặc dùng output List mutable. Nếu test chỉ assert grand total, nó bỏ sót những thuộc tính hợp đồng khác.

Với record `Report` của ví dụ, `equals` so sánh danh sách theo **thứ tự**, nên phát hiện được lỗi đó. Nhưng cần thêm test:

```java
OrderReportExample.Report report =
    OrderReportExample.optimized(
        List.of(new OrderReportExample.Line("A", 10L, 1))
    );

try {
    report.rows().clear();
    throw new AssertionError("Result should be unmodifiable");
} catch (UnsupportedOperationException expected) {
    // Hợp đồng snapshot đúng.
}
```

Nó kiểm tra **khả năng sửa của output** mà một phép so sánh `equals` không phát hiện được. Nếu input có object con mutable, cần kiểm tra alias của cả object con.

### 18.3. Test lỗi theo chính sách, không chỉ “có exception”

Một bản tối ưu có thể bắt `ArithmeticException` rồi trả `Long.MAX_VALUE` như một giá trị bão hòa (*saturating arithmetic*). Đó là một **chính sách số học khác** so với “overflow thì thất bại”.

Trong test, nên assert:

- Với input hợp lệ không tràn → cùng giá trị theo hợp đồng.
- Với input tràn → cả hai báo lỗi kiểu đã công bố.
- Với input null/field không hợp lệ → lỗi validation, không âm thầm thành empty.
- Với input chứa nhiều lỗi, nếu contract không cam kết lỗi nào phát hiện trước, **không khóa test vào thứ tự lỗi tình cờ**.

Điểm cuối giúp tách **bất biến bắt buộc** khỏi **chi tiết implementation**; tránh làm test quá giòn khi refactor hợp lệ.

## 19. Property-based và metamorphic testing để kiểm chứng sâu hơn

Ngoài so sánh baseline, có thể kiểm tra các **luật miền** mà implementation nào cũng phải thỏa. Đây là cách tiếp cận bổ sung, không phải vật thay thế cho test ví dụ hoặc phép chứng minh.

### 19.1. Luật tổng các nhóm bằng grand total

Với các dòng hợp lệ và tổng không tràn:

\[
\sum_{\mathrm{sku}\in U}\mathrm{totalBySku}(\mathrm{sku})
=\mathrm{grandTotal}.
\]

Một test có thể duyệt `report.rows()` và cộng `SkuTotal.cents` bằng `Math.addExact` rồi so sánh `grandTotalCents()`. Nếu bản tối ưu bỏ sót một SKU khi merge, luật này có thể vẫn đúng nếu grand total cũng được tính sai theo cùng cách; vì vậy **kết hợp nhiều invariant**, không chỉ một.

### 19.2. Luật về thứ tự lần đầu xuất hiện

Tạo một danh sách SKU theo thứ tự gặp lần đầu trong input và so với thứ tự các `SkuTotal` của output. Với test, có thể dùng `LinkedHashSet` như một oracle phụ trợ, nhưng hãy nhớ rằng việc test và implementation cùng sử dụng một chiến lược dữ liệu có thể cùng mắc một lỗi tư duy; tốt nhất có thêm các trường hợp mong đợi viết tay.

```java
import java.util.LinkedHashSet;
import java.util.List;

static List<String> expectedFirstSeen(
    List<OrderReportExample.Line> lines
) {
    LinkedHashSet<String> keys = new LinkedHashSet<>();
    for (OrderReportExample.Line line : lines) {
        keys.add(line.sku());
    }
    return List.copyOf(keys);
}
```

Nếu hợp đồng đổi thành **sort theo SKU** hoặc **không cam kết thứ tự**, luật này cũng phải đổi. Không tự tối ưu thứ tự rồi viết lại test để làm hợp đồng biến mất.

### 19.3. Metamorphic property: chia một dòng thành hai dòng cùng SKU

Nếu một dòng có `quantity = q1 + q2` với `q1 > 0`, `q2 > 0`, việc thay dòng ấy bằng **hai dòng liền kề có cùng SKU và cùng đơn giá** không nên đổi tổng SKU và grand total, cũng không đổi thứ tự xuất hiện đầu tiên của các SKU:

```java
import java.util.List;

var one = List.of(
    new OrderReportExample.Line("A", 200L, 5),
    new OrderReportExample.Line("B", 100L, 1)
);

var split = List.of(
    new OrderReportExample.Line("A", 200L, 2),
    new OrderReportExample.Line("A", 200L, 3),
    new OrderReportExample.Line("B", 100L, 1)
);

if (!OrderReportExample.optimized(one).equals(
      OrderReportExample.optimized(split))) {
    throw new AssertionError("Split changed total");
}
```

Điều kiện cần: cùng SKU, cùng đơn giá, số lượng dương, không vượt phạm vi số học; và hai dòng đặt cùng vị trí tương đối với các SKU khác để giữ thứ tự đầu tiên. Đây là **thuộc tính miền** mạnh hơn việc so sánh ngẫu nhiên một kết quả.

### 19.4. Hoán vị input có thể đổi thứ tự output dù không đổi tổng

Nếu hai dòng SKU A và B đổi vị trí lần đầu, tổng theo SKU vẫn giữ nguyên nhưng **thứ tự output đổi** theo hợp đồng. Vì vậy không được assert toàn bộ `Report.equals` bất biến dưới mọi hoán vị. Chỉ những thuộc tính độc lập với order, như map tổng theo SKU và grand total, mới có thể được kiểm tra không đổi.

Đây là cách bài kiểm thử giúp suy luận đúng **phạm vi của luật** thay vì giả định mọi thứ trong lập trình hàm đều giao hoán.

### 19.5. Test hiệu ứng khi tối ưu pipeline có I/O

Nếu tối ưu có liên quan repository, HTTP, cache hoặc notification sender, cần thêm **spy/fake** kiểm tra số lần gọi, thứ tự, retry, lỗi, timeout và side effects. Differential test chỉ so sánh giá trị cuối **không đảm bảo** hai implementation tương đương về số I/O và hành vi khi lỗi.

## 20. Benchmark JMH: kiểm chứng cải thiện trong điều kiện có kiểm soát

Chỉ sau khi bài toán và hợp đồng rõ, mới dùng benchmark để đánh giá giả thuyết. Với JVM, **JMH** hỗ trợ warm-up, đo lặp, fork và chống các tối ưu làm phép đo trở nên vô nghĩa.

### 20.1. Khung benchmark cho hai implementation

Đặt file `OrderReportBenchmark.java` trong module benchmark có dependency **JMH** và đặt **cùng package** với `OrderReportExample` ở mục 12. Đây là mẫu để tích hợp; **không tự chạy chỉ với Java standard library**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 3)
@Measurement(iterations = 5)
@Fork(2)
public class OrderReportBenchmark {
    @Param({"100", "2000"})
    public int size;

    @Param({"10", "500"})
    public int skuVariety;

    private List<OrderReportExample.Line> input;

    @Setup(Level.Trial)
    public void setUp() {
        Random random = new Random(123456L);
        List<OrderReportExample.Line> local =
            new ArrayList<>(size);

        for (int i = 0; i < size; i++) {
            local.add(new OrderReportExample.Line(
                "SKU-" + random.nextInt(skuVariety),
                random.nextInt(10_000),
                1 + random.nextInt(5)
            ));
        }

        input = List.copyOf(local);
    }

    @Benchmark
    public Object baseline() {
        return OrderReportExample.baseline(input);
    }

    @Benchmark
    public Object optimized() {
        return OrderReportExample.optimized(input);
    }
}
```

Hai phương thức benchmark trả `Object` chỉ để **tránh phơi bày kiểu record lồng nhau không public cho mã harness được JMH sinh ở package khác**; mỗi lời gọi thực tế vẫn trả một `OrderReportExample.Report` đầy đủ. JMH tiêu thụ giá trị trả từ benchmark theo cơ chế của harness, giúp tránh một số trường hợp **dead-code elimination**. Dataset được tạo ngoài phần đo bằng `@Setup`, nên benchmark tập trung vào hàm tổng hợp. Kết quả có thể khác khi kích thước, số SKU và JDK thay đổi.

### 20.2. Những điều cần ghi lại khi công bố kết quả

- Phiên bản JDK, JMH, hệ điều hành, CPU, heap/GC.
- Các giá trị `size` và `skuVariety`, phân bố SKU và số lượng.
- Cấu hình fork, warm-up, số lần đo, số thread.
- Chế độ đo: average time, throughput, sample time hoặc single-shot.
- Allocation B/op/GC profiler nếu đó là giả thuyết.
- Tình trạng tải hệ thống và biến động kết quả qua các lần chạy.

JMH giúp đo **hàm cục bộ**; không tự cho biết p99 của toàn hệ thống có database, network, connection pool và deadline. Nếu mục tiêu là giảm p99 của API, cần thêm **load test, tracing và metric production** đại diện.

### 20.3. Đừng điền số “ước lượng” thành kết quả đo

Một bảng như “baseline 12 ms, optimized 2 ms” **không có giá trị** nếu chưa thực sự chạy benchmark trong môi trường mô tả. Từ phân tích \(O(nu)\) và \(O(n+u)\) có thể nêu **dự đoán hướng thay đổi** khi số SKU tăng, nhưng không được bịa một tỷ lệ tăng tốc cụ thể.

### 20.4. Đo cùng semantics

Các phép đo so sánh phải dùng:

- Cùng tập input hợp lệ.
- Cùng đầu ra về thứ tự, giá trị, mutability.
- Cùng hợp đồng overflow và lỗi.
- Cùng điều kiện cache (hit/miss), warm-up và chi phí setup.
- Cùng số lần giữ snapshot/histories nếu đo memory.

Nếu một bản bỏ validation/defensive copy và bản kia không được phép bỏ, hai benchmark đang so sánh **hai hợp đồng khác nhau**. Không nên dùng kết quả ấy để thay thế bản đúng bằng bản nhanh nhưng không an toàn.

## 21. Tối ưu thành một quy trình có thể kiểm tra và hoàn nguyên

Một quy trình tốt không chỉ tạo ra code nhanh hơn, mà còn trả lời rõ **vì sao sửa, thay đổi nào được phép, kiểm chứng ra sao, và khi nào phải rollback**.

### 21.1. Bảy bước đề xuất

1. **Xác định vấn đề thực tế.** Ví dụ: p99 của endpoint vượt mục tiêu, batch vượt memory budget, hoặc allocation B/op làm tăng GC.

2. **Chốt hợp đồng dữ liệu.** Mô tả input hợp lệ, thứ tự, duplicate, missing/error, overflow, bất biến, tính nhất quán và side effects.

3. **Đo baseline.** Dùng profiling/tracing/JMH/load test phù hợp; giữ input và môi trường đại diện.

4. **Viết giả thuyết tối ưu hẹp.** “Hàm đang quét \(n\) dòng cho mỗi SKU; dùng một `LinkedHashMap` cục bộ để giảm số lượt quét, nhưng giữ thứ tự lần gặp đầu tiên.”

5. **Đổi một nhóm quyết định nhỏ.** Tránh đồng thời đổi thuật toán, số học, cache, concurrency và error handling; khi có lỗi sẽ khó biết nguyên nhân.

6. **Kiểm chứng nghĩa trước, đo lại sau.** Unit, differential, property/contract test phải qua; sau đó mới so sánh hiệu năng, memory và hệ quả vận hành.

7. **Giữ hoặc hoàn nguyên theo tiêu chí đã định.** Nếu lợi ích không đủ bù complexity hoặc phá p99/độ chính xác, rollback hoặc chọn giải pháp đơn giản hơn.

### 21.2. Mẫu ghi lại một tối ưu

```text
Tên: Rút ngắn thời gian tổng hợp theo SKU

Vấn đề:
  Báo cáo lớn phải duyệt lại danh sách cho từng SKU.

Hợp đồng không được đổi:
  - SKU order = thứ tự xuất hiện đầu tiên.
  - Duplicates được gộp, không mất giá trị.
  - long cents + Math.addExact/Math.multiplyExact.
  - Output unmodifiable snapshot.
  - Input không bị sửa; không I/O.

Giả thuyết:
  Baseline O(n*u); dùng LinkedHashMap cục bộ kỳ vọng O(n+u).

Kiểm chứng:
  - Golden cases, empty, duplicate, overflow.
  - Differential/property tests trên nhiều phân bố.
  - JMH: size, skuVariety, B/op, latency/op.
  - Load test endpoint nếu mục tiêu end-to-end.

Rủi ro:
  Hashing/GC, memory peak, chưa xử lý upstream consistency.

Quyết định:
  Giữ nếu số đo cho thấy lợi ích trên workload mục tiêu
  và không có regression nghĩa/tài nguyên quan trọng.
```

Việc ghi rõ *không được đổi* giúp một code reviewer kiểm tra bản tối ưu mà không phải suy đoán ý định từ những dòng thay đổi.

### 21.3. Có cần feature flag/canary không?

Với thay đổi nằm trong một pure helper nhỏ và có test mạnh, việc triển khai có thể đơn giản. Với cache toàn hệ thống, scheduling mới, chính sách timeout hoặc cấu trúc dữ liệu dùng cho hàng triệu request, một **canary/feature flag** có thể hữu ích để đo error rate, p95/p99 và memory trên lưu lượng thật, rồi rollback nếu có sai lệch.

Tuy nhiên, việc duy trì **hai implementation đang chạy lâu dài** cũng tăng complexity. Feature flag không thay thế test; cần có kế hoạch loại bỏ nhánh cũ khi đã xác nhận đúng và hiệu quả.

### 21.4. Tài liệu hóa sự đánh đổi

Một thay đổi có thể:

- Giảm CPU nhưng tăng live heap.
- Giảm trung bình latency nhưng làm p99 xấu khi cache miss.
- Giữ giá trị nhưng đổi thứ tự callback/exception.
- Tăng throughput nhưng tăng tải lên database.
- Giảm allocation nhưng thêm ownership khó kiểm soát.

Đừng báo cáo duy nhất “nhanh hơn X%” rồi bỏ qua những chỉ số khác. Nếu việc thay đổi làm nhiều người trong nhóm khó giải thích behavior khi gặp lỗi, đó cũng là một chi phí phải được nhìn nhận.

## 22. Ma trận quyết định: tối ưu gì trước, giữ hợp đồng nào?

| Triệu chứng | Hướng điều tra/tối ưu có thể thử | Hợp đồng phải kiểm tra lại |
| --- | --- | --- |
| Copy toàn danh sách sau từng append | Mutable local buffer rồi freeze một lần | Output vẫn unmodifiable và snapshot |
| Quét danh sách nhiều lần để gộp nhóm | Một lượt gộp trong `LinkedHashMap`/collector phù hợp | Thứ tự lần đầu, duplicate, overflow |
| Allocation do boxing số lượng lớn | Primitive array/`LongStream` hoặc accumulator | Độ chính xác, overflow, mutability |
| Nhiều nguồn I/O bị gọi dù không cần | Lazy fallback, phân tách bước phụ thuộc | Số I/O, missing/error, thứ tự ưu tiên |
| Tính toán lặp lại với cùng input | Memoization/cache có key đủ thông tin | Stale data, invalidation, error caching |
| Read-heavy/write-rare snapshot | Copy-on-write hoặc atomic snapshot publication | Deep immutability, visibility, version |
| Write-heavy, nhiều cập nhật | Owned mutable state, partition/batching | Concurrency, lost updates, transaction |
| Tác vụ độc lập nhưng chạy nối tiếp | Khởi động độc lập, kết hợp future/collector phù hợp | Thứ tự, lỗi, hủy, tài nguyên, idempotency |
| Pipeline Stream nhiều trung gian | Fusion/loop/collector có kiểm chứng | Exception, laziness, null, encounter order |
| Dữ liệu rất lớn gây OOM | Streaming/batch/online aggregation | Độ đầy đủ, đóng tài nguyên, partial failure |
| p99 cao do downstream | Tracing, concurrency cap, timeout/retry policy | Lỗi, khả dụng, tránh overload, idempotency |
| Giá trị decimal sai lệch | Kiểu số/rounding và phép gộp phù hợp | Chính xác, scale, số tiền, thứ tự đánh giá |
| GC tăng khi giữ nhiều phiên bản | Giới hạn cache/history, structural sharing | Snapshot cũ hợp lệ, ownership, eviction |

**Dòng quyết định thực tế** có thể biểu diễn:

```text
Có bottleneck đã đo?
     |
     +-- Không --> chưa tối ưu theo cảm tính;
     |            xác định workload, quan sát số liệu.
     |
     +-- Có
          |
          v
     Hợp đồng đã đặc tả rõ?
          |
          +-- Không --> làm rõ order/duplicate/error/
          |            null/immutability/precision.
          |
          +-- Có
               |
               v
          Tối ưu cục bộ, pure core được không?
               |
               +-- Có --> ưu tiên tối ưu hẹp,
               |           differential tests.
               |
               +-- Không --> cần thiết kế riêng
                            I/O, cache, concurrency,
                            lifecycle và rollback.
               |
               v
          Kiểm chứng nghĩa PASS?
               |
               +-- Không --> sửa hoặc rollback.
               |
               +-- Có
                    |
                    v
               Đo lại có lợi trên workload mục tiêu?
                    |
                    +-- Không --> giữ bản dễ hiểu.
                    |
                    +-- Có --> cân bằng chi phí vận hành,
                               bảo trì và triển khai.
```

### 22.1. Khi nào chọn code dễ hiểu thay vì bản tối ưu phức tạp?

Nếu một hàm chạy vài lần mỗi ngày trên vài chục phần tử, một bản Stream ngắn, đúng nghĩa và dễ kiểm thử có thể tốt hơn hệ thống cache nhiều tầng. Nếu một batch chạy hàng triệu dòng mỗi giờ và gây OOM, mutable local accumulator hoặc streaming aggregation có thể đáng thêm code.

Không có một công thức “luôn dùng Stream” hay “luôn dùng loop”. Bản dễ đọc nhất **đáp ứng SLA và ngân sách tài nguyên** thường là lựa chọn tốt; chỉ tăng complexity khi có lợi ích thực và cơ chế chứng minh đúng.

## 23. Những ngộ nhận khi tối ưu chương trình theo phong cách hàm

| Ngộ nhận / phản mẫu | Cách hiểu đúng |
| --- | --- |
| “Output bằng nhau ở một input là refactor tương đương.” | Cần xét miền hợp lệ, lỗi, thứ tự, duplicate, alias, side effect và concurrency. |
| “Ít dòng Java hơn nghĩa là nhanh hơn.” | Độ dài mã nguồn không chứng minh bậc độ phức tạp hay số tài nguyên dùng. |
| “`Stream` luôn chậm hơn loop.” | Tùy workload, pipeline, JIT, allocation và phép toán; cần đo. |
| “`Stream` luôn nhanh hơn loop vì tối ưu hóa nội bộ.” | Cũng không; overhead, boxing và traversal có thể khác. |
| “Tối ưu `map` trước `filter` luôn đúng.” | Có thể đổi kiểu, exception, thứ tự hiệu ứng và giá trị nếu không chứng minh điều kiện. |
| “`peek` phải chạy cho mọi phần tử.” | Stream có tính lười; một số terminal operation có thể bỏ traversal/callback không cần thiết. |
| “`distinct` chỉ bỏ chi phí, không đổi dữ liệu.” | Nó đổi bội số phần tử, là ngữ nghĩa nghiệp vụ nếu duplicate quan trọng. |
| “`HashMap` sẽ giữ thứ tự như dữ liệu nhỏ trong test.” | Không có hợp đồng encounter order; chọn `LinkedHashMap`/List khi thứ tự cần bảo đảm. |
| “`Map.copyOf` giữ insertion order.” | Unmodifiable không đồng nghĩa ordered. |
| “`final` hoặc record là dữ liệu bất biến sâu.” | Object con/mảng vẫn có thể mutable; cần quyền sở hữu/copy phòng vệ. |
| “`Collections.unmodifiableList` tạo snapshot.” | Nó có thể là live view của source mutable. |
| “`List.copyOf` luôn làm một copy mới.” | JDK có quyền tái sử dụng collection unmodifiable phù hợp; đừng dựa vào identity. |
| “`Stream.toList` và `List.copyOf` xử lý `null` giống nhau.” | `List.copyOf` từ chối phần tử null; `Stream.toList` cho phép. |
| “Tối ưu bằng `+` thay `Math.addExact` không ảnh hưởng giá trị hợp lệ.” | Có thể xóa hợp đồng báo lỗi tràn số. |
| “Phép cộng `double` luôn kết hợp nên song song vẫn bit-for-bit.” | Làm tròn khiến thứ tự/grouping ảnh hưởng kết quả. |
| “Identity của `reduce` chỉ là một giá trị bắt đầu tùy thích.” | Identity phải đúng luật đơn vị của phép gộp nếu muốn reduction hợp lệ. |
| “`parallelStream()` tự bảo đảm mọi cập nhật mutable an toàn.” | Không; shared mutation cần thiết kế đồng bộ/Collector đúng. |
| “Callback mang kiểu `Function` luôn là pure function.” | Callback có thể đọc/ghi state ngoài và ném lỗi. |
| “Cache một hàm theo vài tham số là luôn đúng.” | Key phải bao gồm mọi dữ liệu ảnh hưởng kết quả hoặc có invalidation rõ. |
| “Cache càng lớn càng nhanh.” | Tăng memory/GC, stale data và contention; hit rate phải đo. |
| “Bắt mọi lỗi rồi trả empty giúp hệ thống ổn định hơn.” | Nó có thể che lỗi hạ tầng và phá hợp đồng missing/error. |
| “Lazy Stream luôn tiết kiệm tài nguyên.” | Nguồn có thể giữ file/cursor/connection lâu hơn nếu lifecycle sai. |
| “Có `CompletableFuture` là I/O thật sự non-blocking.” | Worker vẫn có thể bị chặn nếu API nền là blocking. |
| “Async/parallel luôn nhanh hơn tuần tự.” | Scheduler, queue, contention và tài nguyên downstream có thể tăng độ trễ. |
| “Tối ưu loại bỏ hết mutation thì luôn tốt nhất.” | Mutation cục bộ có kiểm soát có thể giữ output bất biến với ít copy hơn. |
| “Persistent structure không tốn allocation.” | Vẫn có nút/path mới và memory retention khi giữ nhiều phiên bản. |
| “Microbenchmark cải thiện tức endpoint p99 cải thiện.” | End-to-end còn mạng, database, lock, GC và workload khác. |
| “Một lần `System.nanoTime` đủ chứng minh tốc độ.” | JVM cần warm-up/fork/đo lặp và benchmark đại diện. |
| “Nếu test nhanh hơn thì không cần test tính đúng nữa.” | Tốc độ không chứng minh giá trị/lỗi/side effect đúng; phải kiểm chứng nghĩa trước. |
| “Optimization không cần rollback vì chỉ đổi code nội bộ.” | Cache, concurrency và thứ tự lỗi có thể gây regression production; cần quan sát và khả năng hoàn nguyên khi rủi ro lớn. |

## 24. Bài tập thực hành có lời giải

### Bài 1 — một tối ưu có giữ nguyên hợp đồng không?

API nhận `List<String> events` và trả cùng lịch sử sau khi chuẩn hóa chữ hoa/chữ thường. Một người đề nghị dùng `HashSet` để loại phần tử lặp và giảm bộ nhớ.

**Câu hỏi:** nếu có hai sự kiện giống nhau liên tiếp, đề nghị này hợp lệ không?

**Đáp án:** **không** nếu hợp đồng là lịch sử đủ từng sự kiện. `HashSet` thay đổi bội số và không cam kết thứ tự. Chỉ hợp lệ khi contract được thiết kế là **tập hợp các sự kiện duy nhất không quan tâm order**; khi đó đó là thay đổi semantics có chủ đích, không phải một refactor trung tính.

### Bài 2 — nhận diện sự khác nhau giữa view và snapshot

```java
List<String> input = new ArrayList<>(List.of("A"));
List<String> a = Collections.unmodifiableList(input);
List<String> b = List.copyOf(input);

input.add("B");
```

**Câu hỏi:** `a` và `b` có nội dung gì sau khi thêm?

**Đáp án:** `a` là `[A,B]` vì wrapper trỏ tới backing list. `b` là `[A]` vì có snapshot cấu trúc. Cả hai đều ngăn chỉnh sửa qua chính reference kết quả, nhưng chỉ `b` không phản ánh việc nguồn mutable đổi về sau.

### Bài 3 — tối ưu `map/filter` có còn đúng không?

Phiên bản A parse tất cả String bằng `Integer.parseInt` rồi filter các số dương. Phiên bản B filter chuỗi bằng regex chữ số trước khi parse.

**Câu hỏi:** với input `["3", "bad"]` có tương đương không?

**Đáp án:** không. A ném `NumberFormatException` khi gặp `"bad"`, B loại phần tử sai trước khi parse và có thể thành công. Việc chuyển **input sai** thành **dữ liệu bị bỏ qua** thay đổi hợp đồng lỗi. Muốn đổi phải có chính sách miền cho phép và test riêng.

### Bài 4 — vì sao `findAny` không luôn thay `findFirst`?

```java
List<Integer> items = List.of(10, 20, 30);
```

**Câu hỏi:** API hứa trả giá trị đầu tiên theo encounter order. Có thể chuyển sang `parallelStream().findAny()` để nhanh hơn không?

**Đáp án:** không, vì `findAny` cho phép chọn phần tử bất kỳ phù hợp. Nếu “đầu tiên” là hợp đồng, vẫn phải giữ `findFirst` hoặc thiết kế phép tìm tương đương. Chỉ dùng `findAny` khi nghiệp vụ thật sự không quan tâm giá trị nào trong các ứng viên.

### Bài 5 — phép gộp không kết hợp

```java
List<Integer> values = List.of(1, 2, 3, 4);
int total = values.parallelStream()
    .reduce(0, (a, b) -> a - b);
```

**Câu hỏi:** tại sao không thể suy `total == -10`?

**Đáp án:** phép trừ không kết hợp. Parallel reduction có thể chia/gộp phần dữ liệu theo cây khác với fold tuần tự, khiến giá trị thay đổi. Không dùng dạng này nếu contract yêu cầu phép trừ tuần tự theo đúng encounter order.

### Bài 6 — đơn vị của phép cộng

```java
long total = List.of(2L, 3L)
    .parallelStream()
    .reduce(10L, Long::sum);
```

**Câu hỏi:** identity `10L` có đúng không?

**Đáp án:** không. Với phép cộng, đơn vị là `0`, vì \(a+0=0+a=a\). `10` làm sai nghĩa “tổng của các phần tử”, đặc biệt khi phép reduce song song chia thành nhiều phần tích lũy. Dùng `reduce(0L, Long::sum)` nếu không cần báo overflow, hoặc `Math::addExact` nếu dữ liệu và contract phù hợp.

### Bài 7 — tràn số là một phần hợp đồng

```java
long amount = Math.multiplyExact(unitCents, (long) quantity);
```

**Câu hỏi:** một tối ưu bỏ `Math.multiplyExact` để thay bằng `unitCents * quantity` có tương đương trên mọi input hợp lệ không?

**Đáp án:** không, trừ khi domain bảo đảm tích nằm trong phạm vi `long`. Hai số không âm vẫn có thể nhân tràn; phép nhân `*` theo Java có thể trả giá trị tràn, còn `Math.multiplyExact` ném `ArithmeticException`. Nếu muốn tối ưu, phải chứng minh giới hạn giá trị trước hoặc giữ kiểm tra.

### Bài 8 — tính kết hợp của `double`

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;
```

**Câu hỏi:** so sánh `(a+b)+c` và `a+(b+c)`.

**Đáp án:** thường là `1.0` so với `0.0` trong ngữ nghĩa `double` Java, do làm tròn. Vì vậy một parallel reduction hoặc thay đổi thứ tự cộng có thể đổi kết quả. Cần xác định liệu nghiệp vụ yêu cầu chính xác tuyệt đối hay cho phép sai số trong ngưỡng.

### Bài 9 — nhận diện độ phức tạp

Phiên bản A có \(n\) dòng và \(u\) SKU, quét toàn \(n\) dòng cho mỗi SKU. Phiên bản B dùng một `LinkedHashMap` cục bộ để gộp mỗi dòng một lần.

**Câu hỏi:** bậc thời gian trong mô hình thông thường?

**Đáp án:** A khoảng \(O(nu)\); B kỳ vọng khoảng \(O(n+u)\) nếu thao tác hash map kỳ vọng gần \(O(1)\), chưa tính chi phí băm String. Nếu \(u\) gần \(n\), A có thể thành \(O(n^2)\). Nhưng cần benchmark để biết mức chênh lệch thực và vẫn phải giữ thứ tự/overflow.

### Bài 10 — giữ thứ tự khi gộp

Input SKU: `["B", "A", "B", "C"]`. Hợp đồng đầu ra yêu cầu thứ tự xuất hiện đầu tiên.

**Câu hỏi:** nên dùng cấu trúc Java nào để gộp theo key mà giữ thứ tự?

**Đáp án:** `LinkedHashMap` với iteration order theo lần insert key. Khi cập nhật giá trị cho key đã có bằng `merge` theo chế độ insertion order mặc định, thứ tự lần đầu vẫn giữ. Dùng `HashMap` không có bảo đảm ấy. Cũng có thể thu kết quả vào `List` theo thứ tự của một oracle khác nhưng cần kiểm soát chi phí.

### Bài 11 — khi nào mutation cục bộ vẫn phù hợp với FP?

Một hàm nhận `List<String>`, tạo `ArrayList` mới, thêm tên đã chuẩn hóa rồi trả `List.copyOf(buffer)`. Hàm không sửa input, không giữ buffer ngoài scope và không đọc external state.

**Câu hỏi:** có thể coi nó là phép biến đổi thuần về hành vi công khai không?

**Đáp án:** có, với tiền đề input ổn định trong lời gọi, callback không có hiệu ứng và kết quả chỉ phụ thuộc đầu vào. Mutation là chi tiết triển khai bị cô lập. Ngược lại, nếu hàm trả chính buffer mutable hoặc sửa input, các bên ngoài có thể quan sát sự thay đổi.

### Bài 12 — cache theo key thiếu dữ liệu

```java
long price(String sku) {
    return cache.computeIfAbsent(sku, this::readCurrentPrice);
}
```

**Câu hỏi:** vì sao không an toàn nếu giá thay đổi theo catalog version?

**Đáp án:** cùng SKU có thể có giá khác ở các phiên bản khác nhau, nên cache chỉ theo SKU không biểu diễn đủ đầu vào quyết định kết quả. Cần key gồm SKU và version/snapshot, hoặc invalidation có hợp đồng rõ, giới hạn dung lượng và xử lý stale data theo chính sách. Không đặt hiệu ứng không-idempotent vào mapping function.

### Bài 13 — cache trạng thái không tìm thấy

Một repository thất bại vì timeout; code bắt lỗi rồi lưu `Optional.empty()` vào cache 24 giờ.

**Câu hỏi:** hợp đồng nào đã bị phá?

**Đáp án:** đã biến **truy vấn thất bại** thành **truy vấn thành công nhưng không tìm thấy**. Những lời gọi sau sẽ không có cách phân biệt lỗi hạ tầng với thiếu dữ liệu. Nếu có negative caching, nó chỉ nên áp dụng cho trường hợp **không tìm thấy sau truy vấn thành công**, với TTL/chính sách phù hợp.

### Bài 14 — tại sao `parallelStream().forEach(shared::add)` sai?

```java
List<Integer> shared = new ArrayList<>();
numbers.parallelStream().forEach(shared::add);
```

**Đáp án:** `ArrayList` không cho nhiều thread ghi vào cùng instance một cách an toàn. Có thể mất phần tử hoặc lỗi. Hãy dùng phép biến đổi thuần tạo giá trị/Collector đúng hợp đồng rồi thu output, hoặc một cấu trúc concurrent với chính sách order và lỗi rõ. Đừng chỉ thêm `synchronized` mà bỏ qua chi phí contention và semantics.

### Bài 15 — thử tính lười của `peek`

```java
long count = List.of("A", "B", "C")
    .stream()
    .peek(System.out::println)
    .count();
```

**Câu hỏi:** chương trình có bắt buộc in đủ A, B, C không?

**Đáp án:** không. `count` có thể lấy kích thước trực tiếp từ nguồn mà không duyệt từng phần tử nếu pipeline cho phép, nên callback `peek` không nhất thiết chạy. Side effect nghiệp vụ phải nằm trong đường điều phối rõ ràng, không dựa vào số lần mapper/peek chạy.

### Bài 16 — kiểm thử thay đổi thuật toán

Có hai hàm `baseline(input)` và `optimized(input)` cùng trả `Report`. Chỉ test một input gồm hai dòng, hai SKU khác nhau đã đủ chưa?

**Đáp án:** chưa. Cần ít nhất: input rỗng, SKU trùng, một SKU, thứ tự lần gặp đầu, giá/quantity bằng biên hợp lệ, overflow, input không bị sửa, output không cho sửa, nguồn chứa giá trị không hợp lệ, và nhiều input sinh ngẫu nhiên có seed để so sánh. Differential tests cần kết hợp property tests và lập luận về luật dữ liệu.

### Bài 17 — viết một metamorphic test

Một dòng `("A", 100 cents, quantity=5)` được thay bằng hai dòng liền kề `("A",100,2)` và `("A",100,3)`.

**Câu hỏi:** với hợp đồng gộp SKU, kết quả nên thay đổi không?

**Đáp án:** không, miễn không có overflow và mọi số lượng hợp lệ. Tổng cho SKU A vẫn 500 cents, grand total không đổi và thứ tự xuất hiện đầu tiên của SKU vẫn như trước. Đây là một quan hệ đầu vào–đầu ra có thể dùng để test mà không cần tự tính toàn bộ kết quả kỳ vọng.

### Bài 18 — tối ưu I/O không được làm rò rỉ tài nguyên

Một phương thức muốn tránh đọc toàn bộ file nên trả trực tiếp `Files.lines(path)` cho bên gọi. Có vấn đề gì?

**Đáp án:** Stream lười giữ tài nguyên cần đóng; contract phải quy định **ai sở hữu và đóng Stream**. Nếu phương thức đóng file trước khi trả, Stream không còn hợp lệ; nếu không đóng và caller quên, có thể rò rỉ tài nguyên. Một phương án an toàn cho bài toán đếm là tính `count()` bên trong `try-with-resources` rồi trả `long`.

### Bài 19 — đánh đổi throughput và p99

Sau khi thêm cache, throughput tăng nhưng p99 tăng mạnh mỗi khi cache miss do một lock chung. Có nên tuyên bố tối ưu thành công?

**Đáp án:** phụ thuộc **mục tiêu đã đặt**. Nếu đây là API có SLA p99 nghiêm ngặt, thay đổi có thể không đạt yêu cầu dù throughput cao hơn. Cần đo theo hit/miss, contention, memory, GC và tải đại diện; thay đổi cache/lock hoặc rollback nếu không đạt tiêu chí.

### Bài 20 — lên kế hoạch tối ưu thay vì sửa ngay

Một báo cáo xử lý vài triệu giao dịch có memory spike và thời gian chạy lớn. Đội đang cân nhắc thay Stream bằng vòng lặp và thêm cache.

**Đáp án gợi ý:**

1. Đặc tả đầu vào, đầu ra, thứ tự, duplicate, overflow và điều kiện lỗi.
2. Dùng profiling để xác định memory spike do danh sách trung gian, cache hay nguồn dữ liệu.
3. Viết baseline test và differential/property tests.
4. Thử **một** thay đổi đơn giản: mutable local accumulator + freeze một lần nếu chỉ cần report cuối.
5. Đo allocation B/op, peak heap, throughput và p99 trên dữ liệu đại diện.
6. Chỉ cân nhắc cache nếu có **phép tính lặp lại theo key ổn định** và kế hoạch invalidation/lifetime.
7. Giữ hoặc rollback dựa trên hợp đồng và các chỉ số đã đặt; ghi rõ trade-off để người khác có thể bảo trì.

### Bài 21 — kiểm tra loại “tương đương”

Hai hàm cùng trả `Optional["vi"]`. Hàm A chỉ truy cập database khi cache không có giá trị; hàm B luôn gọi database để “làm mới” rồi trả cùng kết quả.

**Câu hỏi:** có thể kết luận hai hàm tương đương không?

**Đáp án:** chỉ nếu hợp đồng cố ý **không quan tâm** số I/O, side effect, lỗi và thời điểm đọc. Trong ứng dụng thực, gọi database thêm có thể thay đổi độ trễ, tải hệ thống và đường lỗi; còn kết quả có thể đổi khi dữ liệu ngoài thay đổi. Về mặt giá trị ở một input cụ thể chúng giống nhau, nhưng chưa tương đương về hành vi quan sát được.

### Bài 22 — data contract hay tối ưu thuật toán?

`List.copyOf(source)` đang từ chối phần tử `null`. Một bản mới thay bằng `source.stream().toList()` vì benchmark cho thấy nhanh hơn.

**Câu hỏi:** cần kiểm tra gì trước khi nhận thay đổi?

**Đáp án:** `Stream.toList()` có thể chứa null, còn `List.copyOf` ném `NullPointerException` nếu nguồn có phần tử null. Nếu contract yêu cầu từ chối dữ liệu không hợp lệ, bản mới đã **đổi hợp đồng**. Cần giữ validation rõ hoặc chứng minh qua invariant rằng không thể có null, đồng thời kiểm tra mutability, order và side effects.

## 25. Checklist trước khi chấp nhận một tối ưu

### 25.1. Hợp đồng dữ liệu

1. **Input hợp lệ đã được định nghĩa chưa?** Có cho `null`, giá trị âm, dữ liệu trùng, thứ tự bất kỳ hoặc bản ghi chưa validate không?
2. **Giá trị output có được so sánh đủ sâu không?** Không chỉ grand total, mà cả danh sách nhóm, thứ tự, số lần xuất hiện và metadata.
3. **Thứ tự có phải hợp đồng không?** Nếu có, tránh dùng cấu trúc không cam kết iteration order hoặc `findAny` thay `findFirst`.
4. **Bội số có ý nghĩa không?** Không dùng `distinct`/`Set` nếu duplicate phải được giữ hoặc gộp theo quy tắc cụ thể.
5. **Missing và failure có được phân biệt không?** Đừng biến database timeout, lỗi xác thực hoặc sai schema thành `Optional.empty()`.
6. **Các ngoại lệ có giữ đúng chính sách không?** Overflow, invalid argument, missing resource và I/O error không được tùy ý nuốt.
7. **Quy tắc số học rõ chưa?** `long`, `BigDecimal`, `double` có precision, scale, overflow và rounding khác nhau.
8. **Nullability có đổi không?** `List.copyOf`, `Stream.toList` và một số collector xử lý null khác nhau.
9. **Đầu ra có cùng mutability/ownership không?** Snapshot khác view, `final` khác deep immutable.
10. **Tác dụng phụ có được bảo toàn không?** Tối ưu không được tự ý thay số lần I/O, order, retry hay hiệu ứng bắt buộc.

### 25.2. Tính đúng trong lập trình hàm và đồng thời

11. **Callback có thuần/total trên miền cần thiết không?** Chỉ hoán đổi `map`/`filter`/`reduce` sau khi xét giá trị và exception.
12. **Phép gộp có đúng identity/associativity không?** Nhất là khi dùng parallel reduction.
13. **Các thao tác có độc lập cả dữ liệu và hiệu ứng không?** Hai task có input riêng vẫn có thể cùng sửa tài nguyên.
14. **Có shared mutable accumulator không?** Tránh cập nhật `ArrayList`/`HashMap` chung trong parallel stream.
15. **Có mutable alias trong input/output không?** Kiểm tra cả phần tử lồng nhau, mảng và record.
16. **Có giới hạn về thời điểm lấy snapshot không?** Đồng hồ, phiên bản catalog và nguồn transaction cần hợp đồng nhất quán.
17. **CAS updater/memoization callback có side effect không?** Không đặt hiệu ứng “chỉ một lần” vào callback có thể bị retry hoặc sử dụng theo lifecycle cache.
18. **Có thể tách phần tối ưu vào pure core không?** Giữ I/O và policy retry/timeout ở imperative shell.

### 25.3. Hiệu năng, tài nguyên và vận hành

19. **Đã đo bottleneck trước khi sửa chưa?** Dùng profiler, tracing, metrics và dữ liệu đúng workload.
20. **Có giả thuyết định lượng hoặc bậc độ phức tạp không?** Ví dụ quét \(O(nu)\) → kỳ vọng \(O(n+u)\).
21. **Có benchmark đúng hợp đồng không?** Baseline/candidate phải cùng output mutability, error semantics và test data.
22. **Đã đo nhiều chiều chưa?** Throughput, p95/p99, allocation, peak heap, GC, CPU và số I/O.
23. **Có xét lifecycle cache/snapshot không?** Eviction/TTL/history và memory retained rất quan trọng.
24. **Có đóng tài nguyên đầy đủ không?** Stream/file/cursor/connection cần ownership rõ.
25. **Async và parallel có giới hạn tải không?** Executor, backpressure, timeout I/O và giới hạn downstream không tự có.
26. **Code mới có đáng đổi lấy độ phức tạp không?** Nếu lợi ích nhỏ, giữ bản đơn giản đúng nghĩa có thể tốt hơn.
27. **Có đường rollback/canary nếu rủi ro lớn không?** Quan sát dữ liệu/exception, latency, GC và error rate sau triển khai.

### 25.4. Kiểm thử và bằng chứng

28. **Có golden examples viết tay không?** Empty, duplicate, order, null, overflow và lỗi nguồn.
29. **Có differential tests không?** Chạy cùng input qua baseline và candidate, so toàn bộ output/exception theo hợp đồng.
30. **Có property/metamorphic tests không?** Ví dụ tổng nhóm bằng grand total, chia dòng giữ tổng, thứ tự lần xuất hiện đầu.
31. **Có kiểm tra alias và bất biến không?** Sửa input sau lời gọi không được đổi snapshot; caller không được sửa output nếu bị cấm.
32. **Có test các dấu vết side effect không?** Spy/fake đo số lần I/O, thứ tự, retry, không chỉ giá trị trả về.
33. **Có kiểm tra cạnh tranh và tài nguyên ở đúng tầng không?** Unit tests cho core, integration tests cho adapter và load tests cho bottleneck end-to-end.
34. **Kết quả benchmark có tái lập không?** Ghi JDK, CPU, JVM flags, dataset, warm-up, fork và môi trường.
35. **Không có phép chứng minh nào bị cường điệu hóa chứ?** Differential tests cho thêm bằng chứng; không thay thế hoàn toàn lập luận về mọi input hợp lệ.

## 26. Tóm tắt tư duy thiết kế

Khi cân nhắc một tối ưu, hãy đặt ba câu hỏi theo đúng thứ tự:

**Thứ nhất, “Điều gì không được phép thay đổi?”** Hãy công bố hợp đồng dữ liệu: giá trị, thứ tự, phần tử trùng, lỗi, precision, ownership, snapshot và side effect. Trong FP, việc tách dữ liệu bất biến và pure functions giúp trả lời câu này rõ hơn.

**Thứ hai, “Chi phí thực đang nằm ở đâu?”** Một vòng lặp copy toàn bộ mỗi lần append có thể làm chi phí bậc hai; một cache có thể giảm CPU nhưng tăng live memory; một Stream lười có thể giảm buffer nhưng giữ kết nối lâu; một parallel reduction có thể tăng throughput nhưng làm sai thứ tự hoặc lỗi. Phải xác định **workload thực** trước khi tối ưu.

**Thứ ba, “Bằng chứng nào cho thấy thay đổi đáng giữ?”** Kết hợp lập luận về thuật toán và bất biến với **differential/property tests**, benchmark JMH và các phép đo end-to-end khi cần. Ghi rõ rủi ro và đường rollback. Nếu bản tối ưu khó suy luận mà lợi ích không rõ, bản đơn giản thường đáng giữ hơn.

Đích đến không phải một chương trình “không có allocation” hay “không có mutable variable”. Đích đến là chương trình **đúng theo hợp đồng, sử dụng tài nguyên có kiểm soát và có thể giải thích khi chạy trong điều kiện thật**. Với Java và tư duy lập trình hàm, việc giữ **core thuần khiết, trạng thái mutable ở phạm vi sở hữu rõ ràng, output bất biến tại ranh giới** thường tạo nền tảng tốt để tối ưu mà không đánh mất khả năng suy luận.
