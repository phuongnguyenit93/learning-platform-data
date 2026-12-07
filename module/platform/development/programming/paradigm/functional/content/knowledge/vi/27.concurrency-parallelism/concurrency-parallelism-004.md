# Thứ tự dữ liệu và các đánh đổi khi xử lý song song

Khi biến một phép xử lý tuần tự thành song song, nhiều người chỉ thêm `.parallel()` và mong ứng dụng chạy nhanh hơn mà vẫn làm mọi việc **đúng thứ tự cũ**. Nhưng “thứ tự” không phải một khái niệm duy nhất: thứ tự phần tử **đầu vào**, thứ tự các tác vụ **được thực thi**, thứ tự callback **gây tác dụng phụ** và thứ tự **kết quả quan sát được** có thể rất khác nhau.

~~~java
import java.util.List;

List<Integer> numbers = List.of(1, 2, 3, 4);

List<Integer> squares = numbers.parallelStream()
    .map(n -> n * n)
    .toList();

System.out.println(squares); // [1, 4, 9, 16]

numbers.parallelStream().forEach(System.out::println);
// Có thể in 3, 2, 4, 1 hoặc một thứ tự khác.
~~~

**Vì sao không mâu thuẫn?** `List` có **encounter order** và `Stream.toList()` bảo toàn thứ tự ấy trong kết quả. Ngược lại, `forEach` trên parallel stream **không cam kết thứ tự thực hiện hành động**. Hai câu lệnh đang yêu cầu **hai hợp đồng khác nhau**.

Bài thuộc chương **Đồng thời và song song**, module **FUNCTIONAL_PROGRAMMING**. Nó dùng các nguyên lý hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, luật kết hợp của phép gom, đánh giá lười và quản lý tác dụng phụ để lý giải lúc nào song song hóa an toàn, lúc nào phải giữ thứ tự và khi nào chi phí duy trì thứ tự không đáng trả.

Sau bài học, bạn sẽ:

- Phân biệt **concurrency** với **parallelism**, rồi phân biệt *encounter order*, *execution order*, *result order* và *side-effect order*.
- Giải thích vì sao `parallelStream().map(...).toList()` có thể giữ thứ tự dù hàm `map` chạy ở nhiều luồng.
- Chọn đúng `forEach`, `forEachOrdered`, `findFirst`, `findAny`, `limit`, `skip`, `takeWhile`, `distinct`, `sorted`, `unordered`.
- Hiểu tác động của **nguồn dữ liệu**, `Spliterator`, **collector**, luật kết hợp và sự chia nhỏ công việc đến kết quả.
- Tránh shared mutable state, callback có I/O, phụ thuộc đồng hồ và các thao tác không an toàn khi parallel.
- Tính toán đánh đổi CPU, bộ nhớ, đồng bộ, độ trễ, tính tái lập và giới hạn của định luật Amdahl.
- Thiết kế một báo cáo có **phép tổng hợp song song không phụ thuộc thứ tự** nhưng **đầu ra được sắp rõ ràng**, rồi kiểm thử tuần tự/song song.

Ví dụ chủ yếu dùng **Java 17**. Những đoạn độc lập được ghi rõ; snippet ngắn giả định các biến/import đã khai báo trong ngữ cảnh kèm theo. Không có yêu cầu phải chạy thử chương trình trong bước viết tài liệu này.

## 1. Đồng thời không đồng nghĩa với song song

Hai thuật ngữ nền tảng:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Concurrency — tính đồng thời** | Nhiều công việc có vòng đời chồng lấp, có thể được xen kẽ | Một luồng CPU chuyển qua lại giữa nhiều tác vụ I/O |
| **Parallelism — tính song song** | Nhiều công việc được thực hiện **đồng thời về thời gian thực** trên tài nguyên khác nhau | Hai lõi xử lý hai phần của một mảng cùng lúc |

Một hệ thống có thể concurrent nhưng không có nhiều phép tính thực sự chạy cùng thời điểm nếu chỉ có một lõi; cũng có thể dùng nhiều lõi để tính song song mà không cần nhiều yêu cầu mạng.

~~~text
Concurrency trên một worker (mô hình xen kẽ):
Thời gian -->  A A B B A A B B

Parallelism trên hai worker:
Worker 1 -->  A A A A
Worker 2 -->  B B B B
~~~

Đây chỉ là **sơ đồ mô hình**. Các luồng thực tế có preemption, scheduling, contention và chi phí chuyển ngữ cảnh; Java Stream API không hứa số worker cụ thể.

### 1.1. CPU-bound và I/O-bound

- **CPU-bound:** biến đổi ảnh, tính toán số, xử lý dữ liệu trong bộ nhớ. Tách việc trên các lõi có thể hữu ích nếu mỗi phần đủ lớn và độc lập.
- **I/O-bound:** truy vấn database, đọc mạng, đợi phản hồi. Nhiều tác vụ có thể chồng lấp thời gian chờ, nhưng `parallelStream()` không mặc nhiên là công cụ điều phối I/O phù hợp.

Đánh giá song song hóa phải dựa trên **bản chất công việc**, không chỉ dựa vào số phần tử trong list.

## 2. Bốn loại thứ tự cần tách riêng

Xem nguồn `List.of("A", "B", "C", "D")`.

| Tên gọi | Câu hỏi | Điều có thể cam kết |
| --- | --- | --- |
| **Encounter order** | Nguồn/pipeline coi phần tử nào đứng trước phần tử nào? | `List.stream()` có thứ tự `A,B,C,D` |
| **Execution order** | Worker thực sự xử lý phần tử nào trước? | Parallel có thể chạy `C` trước `A` |
| **Result order** | Giá trị cuối có thứ tự nào? | `toList()` trên ordered stream trả theo encounter order |
| **Side-effect order** | Log/console/database được cập nhật theo thứ tự nào? | `parallel().forEach(...)` không bảo đảm thứ tự |

~~~text
Encounter order:  A --- B --- C --- D

Worker X:        C ------- D
Worker Y:        A -- B

Result toList(): A --- B --- C --- D
Print forEach(): C --- A --- B --- D  (một lịch trình khả dĩ)
~~~

Hãy nhớ: **đầu ra vẫn có thể đúng thứ tự, dù tác vụ tính phần tử chạy ngoài thứ tự**. Ngược lại, một callback được gọi có thứ tự không có nghĩa toàn bộ pipeline chỉ dùng một luồng.

### 2.1. Không nhầm “thứ tự hoàn thành” với “thứ tự nguồn”

Nếu một phần tử mất 100 ms còn phần tử khác mất 1 ms, worker xử lý phần tử sau có thể hoàn thành trước. Framework có thể **đệm và hợp nhất** các kết quả để trả đúng thứ tự yêu cầu.

~~~text
Input:      x1        x2        x3
Duration:  100 ms     1 ms      20 ms
Complete:        x2   x3              x1
Output:    [f(x1), f(x2), f(x3)]  nếu terminal operation giữ order
~~~

Giữ thứ tự ở đầu ra có thể đòi thêm **buffering** hoặc **chờ các nhánh chậm**, tạo chi phí so với bài toán chấp nhận kết quả theo bất kỳ thứ tự nào.

## 3. Encounter order đến từ đâu?

Không phải mọi nguồn Stream đều có thứ tự encounter rõ ràng.

| Nguồn hoặc thao tác | Đặc điểm thứ tự |
| --- | --- |
| `ArrayList.stream()` / `List.parallelStream()` | Có encounter order theo vị trí trong list |
| `List.of(...)` | Có encounter order theo thứ tự phần tử |
| `IntStream.range(a,b)` | Có thứ tự tăng từ `a` tới `b-1` |
| `LinkedHashSet.stream()` | Có thứ tự theo chính sách iteration của `LinkedHashSet` |
| `TreeSet.stream()` | Có thứ tự theo comparator/natural ordering |
| `HashSet.stream()` | Không bảo đảm encounter order |
| `HashMap.entrySet().stream()` | Không hứa một thứ tự duyệt cụ thể |
| `Stream.generate(...)` | Nguồn không có encounter order được cam kết |
| `.unordered()` | **Bỏ ràng buộc encounter order** của pipeline nếu có |
| `.sorted(comparator)` | Tạo thứ tự theo comparator, kể cả từ nguồn unordered |

**Không có thứ tự được cam kết không đồng nghĩa ngẫu nhiên.** Một `HashSet` có thể lặp lại cùng thứ tự nhiều lần trong môi trường thử nghiệm, nhưng API không hứa sự ổn định đó giữa các lần chạy, kích thước, phiên bản Java hay thao tác cấu trúc.

### 3.1. Có order ở Collection nhưng không phải theo thời gian thực

`LinkedHashMap` thường duyệt theo insertion order (hoặc access order khi được cấu hình), không tự có nghĩa là **thứ tự thời điểm nghiệp vụ**. `TreeSet` dựa trên comparator, không dựa vào thời gian tạo object.

Nếu báo cáo cần thứ tự giao dịch theo thời gian, hãy lưu **timestamp/sequence có định nghĩa** và sắp xếp theo trường đó, không suy diễn từ iteration order tình cờ của một `Map`.

### 3.2. `unordered()` không phải hàm xáo trộn

~~~java
import java.util.List;

List<Integer> source = List.of(1, 2, 3, 4);

List<Integer> result = source.parallelStream()
    .unordered()
    .toList();
~~~

Không được kết luận `result` **bắt buộc** bị đảo hoặc ngẫu nhiên. `.unordered()` chỉ **gỡ yêu cầu giữ encounter order**, cho phép các thao tác phía sau có nhiều lựa chọn thực thi hơn. Kết quả quan sát có thể vẫn là `[1,2,3,4]` trên một lần chạy.

### 3.3. `sorted` có thể thiết lập lại thứ tự kết quả

~~~java
List<Integer> sorted = source.parallelStream()
    .unordered()
    .sorted()
    .toList();

System.out.println(sorted); // [1, 2, 3, 4]
~~~

Sau `sorted()`, kết quả có thứ tự theo comparator/natural order, **không phải thứ tự encounter ban đầu**. Nếu comparator so hai phần tử trả 0, thứ tự tương đối của chúng có thể phụ thuộc đặc tính ordered/unordered của đầu vào và hợp đồng ổn định của `sorted`.

## 4. Ordered parallel map: tính toán phân tán, kết quả có thứ tự

Ví dụ thực hành:

~~~java
import java.util.List;

record Item(int id, int quantity) {}
record Processed(int id, int doubledQuantity) {}

List<Item> items = List.of(
    new Item(10, 3),
    new Item(11, 4),
    new Item(12, 5)
);

List<Processed> processed = items.parallelStream()
    .map(item -> new Processed(
        item.id(), Math.multiplyExact(item.quantity(), 2)
    ))
    .toList();

System.out.println(processed);
// [Processed[id=10, doubledQuantity=6],
//  Processed[id=11, doubledQuantity=8],
//  Processed[id=12, doubledQuantity=10]]
~~~

Hai tính chất khác nhau:

1. Mỗi phép `map` nhận **một `Item`**, tạo `Processed` mới, không sửa input.
2. Nguồn là `List` có encounter order; `toList()` trả kết quả theo thứ tự ấy, dù các phép `map` **có thể** chạy song song và theo lịch trình khác nhau.

Đây là trường hợp song song hóa tương đối dễ suy luận nhờ **hàm biến đổi thuần** và **dữ liệu đầu vào ổn định**.

### 4.1. Một pipeline có thứ tự không đòi mọi bước thực thi tuần tự

Framework có thể chia nguồn thành các phân đoạn, tính toán, rồi hợp nhất phân đoạn theo đúng thứ tự. Không được suy từ `toList()` trả đúng vị trí rằng `map` trên phần tử thứ nhất nhất định chạy trước phần tử thứ hai.

**Tính đúng đắn là hợp đồng kết quả**, không phải khẳng định về từng thao tác lập lịch nội bộ.

### 4.2. Khi thứ tự đầu ra không quan trọng

Nếu phép tính cuối là một tổng hợp giao hoán, chỉ cần tập phần tử hay map thống kê theo khóa, có thể bỏ yêu cầu thứ tự ở điểm thích hợp. Điều này có thể giúp thực thi song song linh hoạt hơn, nhưng **không bảo đảm tăng tốc**. Chi tiết còn phụ thuộc các thao tác stateful, collector và cấu trúc dữ liệu.

## 5. `forEach` và `forEachOrdered`: cùng hành động, khác hợp đồng

Một nguồn ordered:

~~~java
import java.util.stream.IntStream;

IntStream.rangeClosed(1, 5)
    .parallel()
    .forEach(System.out::println);
// Có thể in theo bất kỳ thứ tự thực thi nào.
~~~

Nếu yêu cầu callback được thực hiện theo **encounter order**:

~~~java
IntStream.rangeClosed(1, 5)
    .parallel()
    .forEachOrdered(System.out::println);
// In các dòng theo thứ tự 1, 2, 3, 4, 5.
~~~

Trong ordered stream, `forEachOrdered` bảo đảm các **action** được thực hiện theo encounter order. Java cũng có quan hệ *happens-before* giữa thực thi action cho phần tử trước và action cho phần tử tiếp theo theo thứ tự encounter. Nhưng:

- Một **luồng worker duy nhất** không được API bảo đảm cho mọi action.
- Các bước `map`/`filter` **trước đó vẫn có thể chạy ngoài thứ tự** và ở nhiều luồng.
- Việc ép thứ tự side effect có thể tăng **chờ đợi/đồng bộ**, làm giảm lợi ích parallel.

### 5.1. `forEachOrdered` không biến mọi callback thành an toàn

~~~java
List<Integer> source = List.of(1, 2, 3, 4);

source.parallelStream()
    .map(n -> {
        // Vẫn là thao tác trung gian có thể thực hiện song song.
        return n * n;
    })
    .forEachOrdered(System.out::println);
~~~

Nếu `map` ở trên tự sửa một `HashMap` dùng chung, `forEachOrdered` ở cuối **không bảo vệ side effect trong `map`**. Nó chỉ quy định thứ tự thực thi action của chính terminal operation.

### 5.2. Với tác dụng phụ quan trọng, ưu tiên ranh giới rõ

Thay vì gửi email ngay trong parallel pipeline:

~~~java
// Không khuyến nghị cho tác vụ cần bảo đảm thứ tự, retry, đúng một lần:
// messages.parallelStream().forEach(mailService::send);
~~~

hãy tính **danh sách lệnh/giao dịch** như dữ liệu, sắp xếp theo chính sách nếu cần, rồi có một lớp điều phối I/O riêng xử lý thứ tự, retry, idempotency và lỗi từng lệnh. `forEachOrdered` **không tự cung cấp transaction hoặc exactly-once delivery**.

## 6. `findFirst` và `findAny`: chính xác có “đầu tiên” không?

Trong một ordered stream, `findFirst()` tôn trọng **phần tử đầu tiên theo encounter order**:

~~~java
import java.util.List;
import java.util.Optional;

List<Integer> numbers = List.of(5, 3, 9, 1);

Optional<Integer> firstOdd = numbers.parallelStream()
    .filter(n -> n % 2 == 1)
    .findFirst();

System.out.println(firstOdd.orElseThrow()); // 5
~~~

Với `findAny()`, Java cho phép chọn **một phần tử đáp ứng**, không nhất thiết là phần tử đầu tiên:

~~~java
Optional<Integer> anyOdd = numbers.parallelStream()
    .filter(n -> n % 2 == 1)
    .findAny();
// Có thể là 5, 3, 9 hoặc 1.
~~~

| Phương thức | Hợp đồng chính |
| --- | --- |
| `findFirst()` | Trả phần tử đầu tiên theo encounter order nếu stream có encounter order |
| `findAny()` | Trả một phần tử bất kỳ; cho phép tối ưu hóa non-deterministic khi parallel |
| `unordered().findFirst()` | Không còn ràng buộc “đầu tiên” từ nguồn đã bỏ order |

**Không được** giả định `findAny` trên stream tuần tự luôn trả phần tử đầu, dù hiện tượng đó thường xuất hiện trong thực nghiệm. Hợp đồng chỉ yêu cầu **một giá trị phù hợp**.

### 6.1. Khi nào chọn `findAny`?

Khi chỉ cần **xác định có một phần tử thỏa điều kiện** hoặc lấy **bất kỳ đối tượng phù hợp nào**, không đòi bản ghi đầu tiên. Nếu chỉ cần biết có tồn tại hay không, `anyMatch` còn thể hiện mục tiêu rõ hơn:

~~~java
boolean hasNegative = List.of(4, -1, 7).parallelStream()
    .anyMatch(n -> n < 0); // true
~~~

Nếu yêu cầu nghiệp vụ là **giao dịch sớm nhất theo timestamp**, “đầu tiên” phải gắn với một **thứ tự nghiệp vụ đã định nghĩa**, có thể cần sort hoặc so `min` theo `(timestamp, id)` thay vì dựa vào thứ tự tình cờ của `HashSet`.

## 7. `limit`, `skip` và `unordered()`: lợi ích đổi lấy ngữ nghĩa

`limit(n)` và `skip(n)` phụ thuộc mạnh vào encounter order khi nguồn có order.

~~~java
import java.util.List;
import java.util.stream.IntStream;

List<Integer> firstTen = IntStream.range(0, 100_000)
    .parallel()
    .limit(10)
    .boxed()
    .toList();

System.out.println(firstTen);
// [0,1,2,3,4,5,6,7,8,9]
~~~

Để trả **đúng mười phần tử đầu** của ordered stream, framework có thể phải phối hợp các phân đoạn dù phần tử sau xử lý xong trước. Điều này có thể làm `limit` và `skip` tốn kém trên một số pipeline song song có order.

~~~java
List<Integer> arbitraryTen = IntStream.range(0, 100_000)
    .parallel()
    .unordered()
    .limit(10)
    .boxed()
    .toList();
// Được phép là 10 phần tử bất kỳ trong nguồn, không cam kết [0..9].
~~~

**`unordered()` chỉ phù hợp khi yêu cầu thật sự cho phép bất kỳ mười phần tử nào.** Nếu UI cần “mười dòng đầu theo ngày tạo”, gọi `unordered()` có thể thay đổi sản phẩm sai ngữ nghĩa dù benchmark nhanh hơn.

### 7.1. `skip` cũng có chi phí giữ vị trí

~~~java
List<Integer> page = IntStream.range(0, 1000)
    .parallel()
    .skip(100)
    .limit(20)
    .boxed()
    .toList();
// Có đúng các phần tử 100..119 từ nguồn ordered.
~~~

Song song không có nghĩa “phân trang bằng skip/limit sẽ nhanh hơn”. Với dữ liệu lớn từ database, nên sử dụng **phân trang tại nguồn**, thứ tự nghiệp vụ và giải pháp cursor/keyset phù hợp, thay vì luôn đọc tất cả vào bộ nhớ rồi `.parallel().skip(...)`.

### 7.2. `unordered()` không giúp mọi pipeline

Tháo ràng buộc order chỉ **mở cơ hội tối ưu**. Nếu phép tính vốn không có phần cần đồng bộ vì order, hoặc overhead phân vùng/merge thống trị, thay đổi này có thể không cải thiện tốc độ.

Đo benchmark trước khi coi nó là tối ưu chắc chắn; đọc lại yêu cầu để chắc kết quả tùy ý thực sự hợp lệ.

## 8. `takeWhile` và `dropWhile`: tiền tố của luồng có thứ tự

Java 9 bổ sung hai thao tác trung gian:

- `takeWhile(predicate)`: giữ **tiền tố liên tục dài nhất** mà mọi phần tử đều thỏa điều kiện của một **ordered stream**.
- `dropWhile(predicate)`: bỏ **tiền tố liên tục dài nhất** thỏa điều kiện của ordered stream, giữ phần còn lại.

~~~java
import java.util.List;

List<Integer> values = List.of(2, 4, 6, 7, 8, 10);

List<Integer> taken = values.parallelStream()
    .takeWhile(n -> n % 2 == 0)
    .toList();
System.out.println(taken); // [2,4,6]

List<Integer> dropped = values.parallelStream()
    .dropWhile(n -> n % 2 == 0)
    .toList();
System.out.println(dropped); // [7,8,10]
~~~

**Không nhầm với `filter`:**

~~~java
List<Integer> allEven = values.stream()
    .filter(n -> n % 2 == 0)
    .toList();
System.out.println(allEven); // [2,4,6,8,10]
~~~

`takeWhile` không tiếp tục chọn số 8 và 10 sau khi gặp 7 vì nó xử lý **tiền tố**, không phải “mọi phần tử thỏa điều kiện”.

### 8.1. Khi nguồn đã unordered

Với unordered stream, `takeWhile`/`dropWhile` được phép có hành vi **ít ràng buộc hơn**: có thể chọn hoặc loại **một tập con** của những phần tử thỏa predicate theo hợp đồng, không còn khái niệm tiền tố đầu nguồn. Vì vậy, **không được dùng `unordered()`** nếu xử lý sự kiện cần chính xác “mọi phần tử cho đến sự kiện đầu tiên vi phạm điều kiện”.

### 8.2. Hiệu năng trong parallel

Ràng buộc **tiền tố dài nhất** có thể đòi quan sát vị trí phần tử và phối hợp giữa các nhánh. Parallel `takeWhile`/`dropWhile` trên nguồn ordered đôi khi chậm hơn tuần tự; khi không cần order, một pipeline bỏ thứ tự có thể dễ tối ưu hơn nhưng **thay ngữ nghĩa**.

## 9. `distinct`: ổn định phần tử đầu hay chỉ lấy một đại diện?

`distinct()` loại phần tử trùng theo `equals`/`hashCode` đối với stream chứa object. Với ordered stream, thao tác này **ổn định**: nếu nhiều phần tử bằng nhau, nó giữ phần tử xuất hiện **đầu tiên theo encounter order**.

~~~java
import java.util.List;

List<String> words = List.of("A", "B", "A", "C", "B");

List<String> unique = words.parallelStream()
    .distinct()
    .toList();

System.out.println(unique); // [A, B, C]
~~~

Để bảo toàn lần xuất hiện đầu khi xử lý song song, framework có thể phải dùng **rào cản, đệm hoặc phối hợp** qua các nhánh. Tùy dữ liệu, `distinct` trên ordered parallel stream có thể đắt hơn trên unordered stream.

~~~java
List<String> anyOrder = words.parallelStream()
    .unordered()
    .distinct()
    .toList();
// Tập nội dung là A, B, C; thứ tự đầu ra không được cam kết.
~~~

### 9.1. “Đại diện đầu tiên” có thể là yêu cầu nghiệp vụ

Giả sử hai bản ghi được coi là bằng nhau theo `id`, nhưng các trường khác biểu diễn **ảnh chụp khác thời điểm**. Dùng `distinct()` với equality chỉ theo ID có thể quyết định giữ bản ghi nào:

~~~text
Input ordered:
  (id=U1, name="Lan cũ")
  (id=U1, name="Lan mới")

Nếu equality chỉ theo id:
  distinct ordered -> giữ ảnh chụp đầu tiên.
~~~

Đây chỉ là **sơ đồ nghiệp vụ**, không phải khai báo `record` Java mặc định: một `record` hai component sẽ so cả hai. Nếu cần “giữ bản ghi mới nhất theo thời gian”, hãy viết **quy tắc chọn đại diện tường minh** (ví dụ theo `updatedAt` và tie-breaker), không thay stream thành unordered rồi để lịch chạy chọn ngẫu nhiên.

### 9.2. Va chạm hash và tính đúng đắn

`distinct()` không đơn thuần coi **cùng hash là cùng giá trị**: equality mới quyết định phần tử tương đương. Tuy nhiên, kiểu dữ liệu vi phạm hợp đồng `equals`/`hashCode` có thể làm kết quả không đúng. Việc chạy parallel **không chữa được một mô hình khóa sai**.

## 10. `sorted`: thứ tự được định nghĩa bằng comparator, không phải tiến độ worker

`sorted()` là **stateful intermediate operation**; muốn sắp xếp, hệ thống thường cần quan sát nhiều phần tử, tạo dữ liệu trung gian và phối hợp qua các nhánh.

~~~java
import java.util.Comparator;
import java.util.List;

record Item(String code, int priority) {}

List<Item> items = List.of(
    new Item("B", 2),
    new Item("A", 1),
    new Item("C", 2)
);

List<Item> sorted = items.parallelStream()
    .sorted(
        Comparator.comparingInt(Item::priority)
            .thenComparing(Item::code)
    )
    .toList();

System.out.println(sorted);
// [Item[code=A, priority=1],
//  Item[code=B, priority=2],
//  Item[code=C, priority=2]]
~~~

Comparator ở đây xây **thứ tự toàn phần theo các khóa đang xét**: ưu tiên nhỏ trước; cùng ưu tiên thì theo code. Một tie-breaker rõ ràng giúp tránh việc những bản ghi khác nhau có cùng mức so `0` rồi phụ thuộc tính ổn định của sort hoặc encounter order đầu vào.

### 10.1. Stability của sorted phụ thuộc ordered source

Với **ordered stream**, sort của Stream API có đặc tính **stable**: những phần tử comparator xem bằng nhau giữ thứ tự tương đối theo encounter order. Với **unordered stream**, không có cam kết stability tương ứng.

~~~java
record Ticket(String id, int priority) {}

List<Ticket> tickets = List.of(
    new Ticket("T1", 2),
    new Ticket("T2", 2),
    new Ticket("T3", 1)
);

List<Ticket> byPriority = tickets.parallelStream()
    .sorted(Comparator.comparingInt(Ticket::priority))
    .toList();

System.out.println(byPriority);
// [Ticket[id=T3, priority=1],
//  Ticket[id=T1, priority=2],
//  Ticket[id=T2, priority=2]]
~~~

Hai vé T1/T2 cùng priority nên giữ encounter order của ordered List nguồn. Nếu dữ liệu đến từ `HashSet`, yêu cầu “giữ T1 trước T2” **không có căn cứ** nếu không bổ sung tie-breaker.

### 10.2. Comparator không được đọc trạng thái mutable thay đổi

~~~java
// Không nên:
// .sorted((a, b) -> Integer.compare(
//     externalMutableScores.get(a.id()),
//     externalMutableScores.get(b.id())
// ))
~~~

Nếu bảng điểm đổi trong khi sort, phép so cùng cặp có thể cho kết quả khác, vi phạm giả thiết của thuật toán sorting về tính nhất quán/transitivity. Cách an toàn hơn là tạo **snapshot bất biến** của khóa xếp hạng trước khi sort, hoặc dừng mutation trong suốt phép tính.

### 10.3. Duy trì thứ tự có chi phí

Sort trên tập lớn đòi phân bổ bộ nhớ và trao đổi giữa các nhánh; không thể chỉ gọi `.parallel()` rồi mặc định nhanh hơn. Khi chỉ cần top 10 phần tử trên hàng triệu bản ghi, có thể cân nhắc giải pháp chọn top K bằng heap và combiner hợp lệ thay vì full sort, nhưng triển khai phức tạp hơn và vẫn phải có tie-breaker chính xác.

## 11. Collector, `toList` và chuyện thứ tự kết quả

Một phép `collect` được thiết kế tốt có thể dùng **container mutable nội bộ theo từng nhánh**, rồi combine thành một kết quả theo hợp đồng.

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> result = List.of("A", "B", "C", "D")
    .parallelStream()
    .map(String::toLowerCase)
    .collect(Collectors.toList());

System.out.println(result); // [a, b, c, d]
~~~

Ở đây:

- `Collectors.toList()` **không bảo đảm implementation cụ thể hay mutability** của List trả về.
- Với ordered stream, kết quả các phần tử được gom theo encounter order.
- Framework có thể tích lũy trong các container riêng ở các nhánh rồi **gộp đúng luật**, không phải luôn nhiều luồng sửa cùng một `ArrayList`.

Nếu cần `List` không cho sửa cấu trúc, Java 16+ có `Stream.toList()`:

~~~java
List<String> frozen = List.of("A", "B", "C", "D")
    .parallelStream()
    .map(String::toLowerCase)
    .toList();

// frozen.add("e"); // UnsupportedOperationException
~~~

Đầu ra không cho sửa **không tự deep-freeze** object con nếu phần tử có mutable state.

### 11.1. `toSet` không có cam kết thứ tự duyệt

~~~java
import java.util.Set;

Set<String> unique = List.of("B", "A", "B", "C")
    .parallelStream()
    .collect(Collectors.toSet());
~~~

Không nên viết test yêu cầu iteration order là `B,A,C` hoặc `A,B,C`. Nếu kết quả thật sự là một tập, hãy kiểm tra **nội dung theo equality**, không kiểm tra thứ tự không được cam kết.

### 11.2. `toMap` và duplicate key

~~~java
record Sale(String region, long cents) {}

List<Sale> sales = List.of(
    new Sale("HCM", 100),
    new Sale("HN", 200),
    new Sale("HCM", 300)
);

java.util.Map<String, Long> totals = sales.parallelStream()
    .collect(Collectors.toMap(
        Sale::region,
        Sale::cents,
        Long::sum
    ));

System.out.println(totals.get("HCM")); // 400
~~~

Phải cung cấp **merge function** khi khóa có thể trùng; overload `toMap(keyMapper, valueMapper)` không có merge sẽ ném lỗi duplicate key.

**Cảnh báo:** `Long::sum` dùng số học `long` có thể tràn; việc thêm parallel không cung cấp kiểm tra overflow. Nếu tổng phải chính xác cho mọi giá trị hợp lệ, thiết kế miền số học riêng, ví dụ `BigInteger`.

### 11.3. Thứ tự duyệt Map không tự phản ánh thứ tự nguồn

`Collectors.groupingBy` và `toMap` mặc định không hứa một loại Map với thứ tự duyệt nhất định. Cần tách:

~~~text
Thứ tự phần tử đầu vào
        ≠
Thứ tự các key Map kết quả
        ≠
Thứ tự các value trong một list nhóm
~~~

Nếu UI cần kết quả theo region tăng dần, hãy **sort các entry/DTO cuối** hoặc yêu cầu đúng implementation/comparator ở nơi thích hợp. Không dựa vào thứ tự hash table tình cờ.

## 12. `groupingBy` so với `groupingByConcurrent`

Giả sử cần đếm số log theo category:

~~~java
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

record LogEvent(String category) {}

List<LogEvent> logs = List.of(
    new LogEvent("INFO"),
    new LogEvent("WARN"),
    new LogEvent("INFO")
);

Map<String, Long> grouped = logs.parallelStream()
    .collect(Collectors.groupingBy(
        LogEvent::category,
        Collectors.counting()
    ));

ConcurrentMap<String, Long> concurrent = logs.parallelStream()
    .collect(Collectors.groupingByConcurrent(
        LogEvent::category,
        Collectors.counting()
    ));

System.out.println(grouped.get("INFO"));    // 2
System.out.println(concurrent.get("INFO")); // 2
~~~

| Collector | Đặc điểm chính | Thứ tự |
| --- | --- | --- |
| `groupingBy` | Gom nhóm thường, có thể kết hợp các map trung gian | Kiểu Map/iteration order mặc định không cam kết; downstream có thể giữ order khi được yêu cầu |
| `groupingByConcurrent` | Collector **concurrent, unordered** | Không cam kết encounter order bên trong nhóm như cách ordered collector thông thường |

`groupingByConcurrent` **có thể** hiệu quả hơn cho một số bài toán song song, nhưng không phải luôn tốt hơn: nhiều phần tử tranh chấp vài khóa sẽ gây contention; với nhiều khóa, bộ nhớ và chi phí hashing có thể lớn. Phải đo trên số lượng và phân phối khóa thực.

### 12.1. ConcurrentMap không biến mọi value thành thread-safe

~~~java
ConcurrentMap<String, List<LogEvent>> lists = logs.parallelStream()
    .collect(Collectors.groupingByConcurrent(LogEvent::category));
~~~

Map là `ConcurrentMap`, nhưng **List value không được bảo đảm an toàn để người gọi tùy ý sửa đồng thời sau collect**. Cơ chế Collector có thể quản lý tích lũy đúng trong quá trình reduction mà không cấp quyền sử dụng value như một concurrent collection bên ngoài.

### 12.2. `toConcurrentMap` không cam kết giữ bản ghi “đầu tiên”

~~~java
ConcurrentMap<String, Long> sums = sales.parallelStream()
    .collect(Collectors.toConcurrentMap(
        Sale::region,
        Sale::cents,
        Long::sum
    ));
~~~

Phép tổng là ứng viên tốt khi phép gộp đáp ứng luật và không cần thứ tự; nhưng không nên dùng merge kiểu `(first, second) -> first` rồi tưởng “first” là bản ghi gặp đầu tiên trong nguồn ordered. Với một concurrent collector unordered, **thứ tự merge không phải thứ tự encounter bắt buộc**.

Nếu nghiệp vụ cần **bản ghi ưu tiên cao nhất**, hãy tạo quy tắc so sánh **không phụ thuộc thứ tự merge**, với tie-breaker rõ, thay vì chọn giá trị tình cờ được tích lũy trước.

## 13. `reduce` song song: luật kết hợp là điều kiện, không phải mẹo

Một phép reduction dùng:

~~~java
import java.util.List;

int sum = List.of(1, 2, 3, 4).parallelStream()
    .reduce(0, Integer::sum);

System.out.println(sum); // 10
~~~

Khái niệm nền:

~~~text
identity: e
combine:  op

identity law:
  op(e, a) = a
  op(a, e) = a

associativity:
  op(op(a,b),c) = op(a,op(b,c))
~~~

Trong đại số, một tập hợp với phép toán kết hợp và phần tử đơn vị là **monoid**. Tư duy monoid đặc biệt hữu ích cho song song: chia dữ liệu, tính từng phần, rồi gộp mà vẫn giữ kết quả tương đương theo phép toán.

### 13.1. Associativity khác commutativity

- **Associative (kết hợp):** `(a op b) op c = a op (b op c)`.
- **Commutative (giao hoán):** `a op b = b op a`.

Nối chuỗi là **kết hợp** nhưng **không giao hoán**:

~~~text
("A" + "B") + "C" = "A" + ("B" + "C") = "ABC"
"A" + "B" != "B" + "A"
~~~

Do đó, một reduction nối chuỗi có thể **hợp nhất theo cây** mà vẫn đúng với ordered stream nếu giữ thứ tự các đoạn. Không được **đảo các đoạn tùy ý** chỉ vì phép nối kết hợp.

Với phép tổng số nguyên toán học, cộng vừa kết hợp vừa giao hoán, nên thứ tự các phần không quan trọng. Nhưng khi dùng kiểu số hữu hạn phải xét **tràn số** và yêu cầu phát hiện lỗi.

### 13.2. Không dùng phép trừ làm combiner tùy ý

~~~java
int value = List.of(10, 4, 2).parallelStream()
    .reduce(0, (a, b) -> a - b);
~~~

Phép trừ **không kết hợp** và 0 cũng không là phần tử đơn vị **hai phía** cho phép trừ: `0 - 10 != 10`. Kết quả phụ thuộc cách chia/ghép phần, nên biểu thức không thỏa hợp đồng reduction để xử lý song song an toàn về ngữ nghĩa.

Nếu bài toán là “10 trừ tổng các giá trị tiếp theo”, hãy mô tả riêng:

~~~java
int initial = 10;
int subtract = List.of(4, 2).parallelStream()
    .reduce(0, Integer::sum);

int result = initial - subtract; // 4, khi miền số học phù hợp
~~~

### 13.3. Không dùng mutable identity cho `reduce`

~~~java
import java.util.ArrayList;

// Anti-pattern cho parallel reduction:
List<Integer> wrong = List.of(1, 2, 3).parallelStream()
    .reduce(
        new ArrayList<Integer>(),
        (list, n) -> {
            list.add(n);
            return list;
        },
        (a, b) -> {
            a.addAll(b);
            return a;
        }
    );
~~~

Object identity của `reduce` có thể được dùng ở nhiều nhánh; mutate nó trong accumulator phá luật và có thể gây race/nhân đôi dữ liệu. Hãy dùng:

~~~java
List<Integer> correct = List.of(1, 2, 3).parallelStream()
    .collect(Collectors.toList());
~~~

`collect` được thiết kế cho **mutable reduction có container do framework quản lý**, khác việc một `reduce` dùng identity mutable chung.

## 14. Tính chính xác số học và khả năng tái lập

Trong số học thực lý tưởng, cộng là kết hợp. Trong `double` trên máy, **phép làm tròn** khiến:

~~~java
double a = 1.0e16;
double b = -1.0e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
~~~

Vì `b+c` bị làm tròn thành `-1.0e16`, rồi cộng `a` cho 0.0. Cách nhóm phép cộng vì thế làm thay đổi kết quả. Parallel reduction có thể nhóm khác nhau theo cách chia nhánh và thuật toán; **không nên cam kết bitwise-identical** giữa mọi cách chạy chỉ vì dùng `sum()` trên double.

### 14.1. `DoubleStream.sum()` có chiến lược riêng

JDK có thể dùng kỹ thuật cộng bù để cải thiện độ chính xác của `DoubleStream.sum()`/`Collectors.summingDouble`, nhưng kết quả vẫn chịu các quy tắc số thực máy và có thể phụ thuộc thứ tự cộng. Không dùng một phép tính dấu phẩy động đơn giản để **chứng minh tính tái lập tuyệt đối** của pipeline song song.

Nếu cần tổng tiền:

- Dùng **đơn vị tiền nhỏ nhất dạng số nguyên** khi có quy tắc tiền tệ rõ và kiểm tra overflow.
- Dùng `BigInteger` nếu tổng nguyên có thể vượt `long`.
- Dùng `BigDecimal` cho thập phân với scale và rounding policy được định nghĩa, và **không làm tròn tùy ý ở mỗi nhánh** nếu cần tính toán kết hợp chính xác.

### 14.2. `Math.addExact` và tính kết hợp từng bước

`Math.addExact` phát hiện overflow. Với dữ liệu gồm cả số dương và số âm:

~~~text
Long.MAX_VALUE + 1 + (-1)
~~~

một cách nhóm có thể **ném overflow tại bước trung gian**, còn một cách nhóm khác có thể đưa `1 + (-1)` thành 0 trước khi cộng với `Long.MAX_VALUE` và không ném. Vậy phép cộng `long` kèm *throw-on-overflow* là **phép toán từng phần** không có tính kết hợp đầy đủ trên mọi chuỗi nếu cho phép các tổng trung gian vượt phạm vi.

Với dữ liệu **không âm**, nếu tổng cuối nằm trong phạm vi `long`, mọi tổng từng phần không âm cũng nằm trong phạm vi. Với miền cho phép cộng trừ bất kỳ và đòi kết quả chính xác, `BigInteger` giúp tránh khác biệt overflow theo cách nhóm.

### 14.3. Tái lập thứ tự là một thuộc tính riêng

**Deterministic order** không tự bảo đảm **deterministic numerical result**. Ngược lại, tổng `BigInteger` có thể cho kết quả đúng độc lập thứ tự cộng, dù map key iteration order không được cam kết.

Hãy xác định **cần tái lập cái gì**:

~~~text
Thứ tự dòng output? -> sorted key + tie-breaker
Tập phần tử output? -> equality/set contract
Tổng số học?        -> kiểu số + associative operation
Side effect?        -> I/O protocol + transaction/idempotency
Execution schedule? -> thường không được kiểm soát bởi Stream API
~~~

## 15. Shared mutable state phá tính độc lập của phép tính

Đây là một anti-pattern điển hình:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> source = java.util.stream.IntStream
    .range(0, 100_000)
    .boxed()
    .toList();

List<Integer> shared = new ArrayList<>();
source.parallelStream().forEach(shared::add); // KHÔNG AN TOÀN
~~~

`ArrayList` không có hợp đồng ghi đồng thời cho nhiều luồng. Kết quả có thể **mất phần tử**, sai `size`, lỗi truy cập hoặc trạng thái nội bộ không nhất quán. Thứ tự thêm cũng không được bảo đảm.

### 15.1. Đồng bộ hóa giải quyết race nhưng không tự giải quyết ngữ nghĩa

~~~java
List<Integer> synchronizedList =
    java.util.Collections.synchronizedList(new ArrayList<>());

source.parallelStream().forEach(synchronizedList::add);
~~~

Wrapper đồng bộ hóa mỗi thao tác `add`, nhưng:

- Nhiều luồng tranh chấp **một container dùng chung**.
- Thứ tự `add` phụ thuộc lịch chạy, không phải encounter order.
- Phép tính có **side effect bên ngoài pipeline**.
- Hiệu năng có thể kém vì khóa và contention.

Thay bằng:

~~~java
List<Integer> snapshot = source.parallelStream()
    .map(n -> Math.multiplyExact(n, 2))
    .toList();
~~~

Framework xử lý tích lũy; caller nhận **kết quả mới** theo encounter order của source. Đoạn `map` thuần, không sửa biến ngoài.

### 15.2. `AtomicInteger` không biến một pipeline thành thuần

~~~java
java.util.concurrent.atomic.AtomicInteger counter =
    new java.util.concurrent.atomic.AtomicInteger();

source.parallelStream().forEach(x -> counter.incrementAndGet());
~~~

Counter có phép tăng atomic nên tránh lost update của chính bộ đếm, nhưng phép xử lý vẫn phụ thuộc **shared mutable state** và tạo contention. Nếu chỉ muốn đếm, dùng:

~~~java
long count = source.parallelStream().count();
~~~

Nếu cần metric vận hành trong một hệ thống đang hoạt động, atomic counter có thể hợp lý; hãy giữ nó ở ranh giới giám sát, đừng đưa nó thành phụ thuộc ẩn của hàm biến đổi nghiệp vụ.

### 15.3. `ThreadLocal` cũng không thay thế luật Collector

`ThreadLocal` gắn state với thread, không gắn state với một **tác vụ logic**. Fork-join worker có thể phục vụ nhiều phép tính và được tái sử dụng; vòng đời dữ liệu, cleanup, merge và handling exception vẫn phải được thiết kế.

Nếu mục tiêu là tính toán thuần theo tập đầu vào, **collector có supplier/accumulator/combiner hợp lệ** thường rõ ràng hơn một tập `ThreadLocal` khó kiểm soát.

## 16. Tác dụng phụ, đánh giá lười và ngắn mạch

Stream trung gian như `map`, `filter`, `peek` có tính **lazy**: các hành vi có thể được trì hoãn tới terminal operation. Với short-circuiting terminal như `anyMatch`, `findAny`, `findFirst`, `limit`, không nên mong mọi phần tử đều đi qua mọi callback.

~~~java
List<Integer> numbers = List.of(1, 2, 3, 4, 5);

boolean found = numbers.parallelStream()
    .filter(n -> n > 0)
    .anyMatch(n -> n == 3);

System.out.println(found); // true
~~~

Không thể dựa vào biểu thức này để khẳng định predicate được gọi **đúng một lần cho mọi phần tử**. Khi kết quả đã đủ quyết định, framework có thể dừng hoặc không tiến hành công việc tiếp theo; trong parallel có thể có một số công việc đang chạy đồng thời trước khi việc dừng được quan sát.

### 16.1. `peek` không phải cơ chế audit

~~~java
long count = numbers.stream()
    .peek(n -> System.out.println("processed " + n))
    .count();
~~~

Với nguồn `List` có kích thước đã biết, một implementation có thể xác định `count()` mà **không cần duyệt từng phần tử**, nên callback của `peek` có thể **không được gọi**. Ngay cả khi `peek` chạy, callback trong parallel không có cam kết thứ tự thực thi chung.

**Không đặt gửi email, thanh toán hoặc audit log bắt buộc** trong `peek`, `map` hay `filter` rồi kỳ vọng exactly-once.

### 16.2. Khó rollback side effect khi một nhánh thất bại

~~~text
Worker 1: đã ghi DB cho phần tử A
Worker 2: đã ghi DB cho phần tử B
Worker 3: phát hiện exception ở C

Kết quả terminal: exception
Các ghi DB của A/B: không tự động rollback
~~~

Muốn bảo đảm transaction, phải điều phối I/O trong một lớp có hợp đồng transaction/retry/idempotency. Parallel Stream không phải transaction manager.

### 16.3. Non-interference: không sửa nguồn trong lúc duyệt

~~~java
List<Integer> mutableSource = new ArrayList<>(
    List.of(1, 2, 3, 4)
);

// Anti-pattern:
// mutableSource.parallelStream().map(n -> {
//     mutableSource.add(n * 10);
//     return n;
// }).toList();
~~~

Các callback Stream cần không can thiệp vào nguồn khi traversal trừ trường hợp nguồn có chính sách đồng thời đặc biệt. Nguyên tắc này độc lập với việc pipeline tuần tự hay song song: **source mutation có thể làm traversal sai hoặc không nhất quán**.

## 17. Cấu trúc nguồn, `Spliterator` và khả năng chia nhánh

Parallel Stream cần **chia nguồn dữ liệu** thành những phần có thể xử lý độc lập. Trong Java, `Spliterator` cung cấp một giao diện để duyệt và chia tách phần tử:

~~~text
                   Source
                     |
                trySplit()
                 /       \
             Part A     Part B
             /   \       /   \
           A1    A2    B1    B2
             \   /       \   /
             combine -> final result
~~~

Đây là hình dung theo cây, **không phải** cam kết về số nhánh, độ lớn của mỗi nhánh, thread thực thi hay thứ tự lịch chạy.

### 17.1. Những đặc tính của Spliterator

| Characteristic | Ý nghĩa đối với xử lý |
| --- | --- |
| `ORDERED` | Nguồn có encounter order, ảnh hưởng `findFirst`, `limit`, `toList`, `forEachOrdered` |
| `SIZED` | Biết số phần tử còn lại chính xác tại thời điểm phù hợp |
| `SUBSIZED` | Các spliterator tách ra cũng có kích thước chính xác |
| `SORTED` | Phần tử có thứ tự theo comparator/natural order |
| `DISTINCT` | Phần tử không trùng theo equality được đặc tả |
| `IMMUTABLE` | Nguồn có tính bất biến theo hợp đồng của spliterator |
| `CONCURRENT` | Nguồn có thể hỗ trợ cập nhật đồng thời theo hợp đồng của nó |

Các đặc tính này có **định nghĩa API cụ thể**; đừng tự gắn nhãn vào custom spliterator chỉ để tăng tốc khi nguồn không thực sự thỏa.

### 17.2. Vì sao `IntStream.range` dễ chia hơn nhiều nguồn khác?

~~~java
long count = java.util.stream.IntStream.range(0, 10_000_000)
    .parallel()
    .filter(n -> n % 2 == 0)
    .count();

System.out.println(count); // 5_000_000
~~~

Dãy số có giới hạn xác định dễ chia thành **phân đoạn chỉ số**. Một nguồn file có record dài/ngắn không đều hoặc stream phụ thuộc I/O có thể khó chia đều, dù có cùng tổng số phần tử.

### 17.3. Load balancing không miễn phí

Nếu một nhánh chứa toàn phần tử khó xử lý, các worker còn lại có thể rảnh khi nó chưa xong. Fork-join/work stealing có thể phân phối lại công việc ở một số tình huống, nhưng vẫn tốn chi phí lên lịch và trao đổi.

Một thuật toán có **mỗi phần tử tốn lượng CPU tương đối đều**, không chia sẻ trạng thái và có nguồn chia tốt thường dễ tận dụng parallel hơn thuật toán có một bước dài tuần tự hoặc dữ liệu cực lệch.

## 18. ForkJoinPool và sự tranh chấp tài nguyên

Parallel streams trong cách dùng thông thường trên Java thường sử dụng **ForkJoinPool.commonPool** để thực thi công việc song song. Đây là tài nguyên **được chia sẻ với các tác vụ khác** trong cùng JVM, nên không thể chỉ nhìn thấy số core rồi mặc định một parallel stream sở hữu riêng toàn bộ core.

~~~text
Ứng dụng:
  Request A ----\
  Batch B -------+--> các tác vụ ForkJoinPool/commonPool
  Report C -----/

Khả năng cùng chạy phụ thuộc worker khả dụng,
khối lượng việc, giới hạn tài nguyên và chính sách thực thi.
~~~

### 18.1. Không đưa I/O blocking quy mô lớn vào `parallelStream` như giải pháp mặc định

~~~java
// Minh họa thiết kế cần cân nhắc:
// ids.parallelStream()
//    .map(id -> remoteClient.fetch(id)) // network blocking
//    .toList();
~~~

Khi nhiều worker chờ network, các công việc CPU khác trong pool có thể bị ảnh hưởng. Số kết nối, rate limit, timeout, retry, backpressure và yêu cầu hủy tác vụ cần một cơ chế quản lý riêng.

Cho các tác vụ I/O độc lập, một `ExecutorService` có **giới hạn concurrency rõ**, `CompletableFuture` với executor riêng, hoặc một API bất đồng bộ được quản lý phù hợp thường dễ kiểm soát hơn. Trong Java 17, không nên tự giả định có các API virtual thread đã chuẩn hóa trong các phiên bản Java mới hơn.

### 18.2. Parallel stream không phải batch scheduler tổng quát

Không dùng nó như một cách “thực thi job bất kỳ không giới hạn” cho thao tác thanh toán, gửi email hoặc mutation có transaction. Stream hợp với **phép biến đổi/tổng hợp dữ liệu**, trong khi worker queue/job scheduler có trách nhiệm riêng về retry, giám sát, giới hạn tải và vòng đời.

### 18.3. Không can thiệp cấu hình pool toàn JVM chỉ để sửa một pipeline

Thay đổi cấu hình common pool hoặc số worker có thể ảnh hưởng toàn bộ ứng dụng. Với hệ thống production, phải xem xét **khối lượng công việc chung, cách gọi stream, môi trường container và mục tiêu độ trễ**, không chỉ tối ưu một benchmark đơn lẻ.

## 19. Đánh đổi thời gian: định luật Amdahl

Giả sử một chương trình mất thời gian `T` ở chế độ tuần tự. Tỷ lệ **p** có thể song song hóa lý tưởng, phần còn lại **1 − p** vẫn tuần tự. Nếu có **N** worker tính toán, tốc độ tăng tối đa lý tưởng theo Amdahl:

\[
S(N) = \frac{1}{(1-p) + \frac{p}{N}}.
\]

Đây là **mô hình lý tưởng**, bỏ qua overhead phân chia, gộp, đồng bộ, cấp phát và tranh chấp bộ nhớ.

Ví dụ **90%** thời gian có thể song song, với **8 worker**:

\[
S(8) = \frac{1}{0.1 + 0.9/8}
     \approx 4.71.
\]

Ngay trong điều kiện lý tưởng, không thể kết luận nhanh gấp 8 lần. Phần 10% tuần tự là giới hạn đáng kể.

### 19.1. Bảng tốc độ lý tưởng khi p = 0,9

| Số worker N | Tốc độ tối đa lý tưởng | Nhận xét |
| --- | ---: | --- |
| 1 | 1,00× | Mốc tuần tự |
| 2 | 1,82× | Tăng rõ nhưng chưa gấp đôi |
| 4 | 3,08× | Đã bị phần tuần tự hạn chế |
| 8 | 4,71× | Thêm 4 worker chỉ thêm khoảng 1,63× so với N=4 |
| 16 | 6,40× | Lợi ích biên giảm |
| Tiến tới vô hạn | Tới gần 10,00× | Bị giới hạn bởi 10% tuần tự |

Các số này chỉ là **giới hạn từ mô hình Amdahl**, không phải benchmark Java. Trong thực tế, `T_parallel` có thể gồm cả **tạo task, phân chia, combine, wait, memory traffic** và đôi khi còn lớn hơn `T_sequential`.

### 19.2. Mô hình chi phí thực dụng

~~~text
T_parallel =
    T_split
  + T_parallel_work
  + T_coordination
  + T_combine
  + T_memory
  + T_other
~~~

Một mô hình này giúp đặt câu hỏi:

- `T_parallel_work` có đủ lớn để bù overhead?
- Có rào cản order ở `limit`, `distinct`, `sorted`?
- Combiner có phải nối/merge các map lớn không?
- Các worker có truy cập cùng cache line hoặc cấu trúc dữ liệu không?
- Nguồn được chia đều không?
- GC và cấp phát container trung gian có tăng mạnh không?

Song song hóa **thay cơ cấu chi phí**, không chỉ chia tổng thời gian cho số lõi.

## 20. Đánh đổi thứ tự, tính đúng đắn và hiệu năng

Để quyết định có nên giữ order, phải phân biệt **yêu cầu nghiệp vụ** và **thói quen kỹ thuật**.

| Nhu cầu | Bảo toàn thứ tự ở đâu? | Hướng thiết kế |
| --- | --- | --- |
| Phát danh sách kết quả theo thứ tự input | Kết quả `List` | Dùng ordered source + `map`/`toList` |
| In log theo thứ tự input | Action terminal | `forEachOrdered` nếu thực sự cần, chấp nhận chi phí |
| Tìm bản ghi đầu tiên theo input | Short-circuit result | `findFirst` trên nguồn ordered |
| Tìm bất kỳ bản ghi phù hợp | Không yêu cầu vị trí | `findAny` hoặc `anyMatch` |
| Tổng tiền theo khóa | Thứ tự cộng không nên quan trọng về mặt miền | Phép cộng chính xác/kết hợp, group rồi sort output nếu cần |
| Lấy một tập ID không trùng | Thứ tự không có ý nghĩa | Set/`distinct` trên unordered khi chấp nhận |
| Lấy N bản ghi sớm nhất theo timestamp | Thứ tự **nghiệp vụ** | Sort/min/top K theo timestamp + tie-breaker |
| Gửi email theo thứ tự và bảo đảm retry | Trình tự hiệu ứng I/O | Tách khỏi parallel stream sang workflow điều phối |
| Báo cáo phải tái lập y hệt | Cả dữ liệu và serialize order | Ổn định input, kiểu số, comparator, output canonicalization |

### 20.1. Sắp xếp kết quả ở cuối thay vì ép thứ tự mọi bước

Giả sử phép tính nhóm không cần thứ tự, nhưng UI phải hiển thị các nhóm theo tên. Một thiết kế hiệu quả về ngữ nghĩa:

~~~text
Input events
    |
    v
filter/map không side effect
    |
    v
parallel aggregation theo key
    |
    v
Map<K, Total>   (không cam kết thứ tự duyệt)
    |
    v
entrySet().stream().sorted(by key)
    |
    v
List<Row>  (thứ tự hiển thị được định nghĩa rõ)
~~~

Không cần ép **thứ tự hoàn thành của mỗi phép cộng** nếu tổng dựa trên phép toán kết hợp chính xác. Nhưng cuối pipeline phải **định nghĩa thứ tự output** bằng comparator theo khóa có ý nghĩa.

### 20.2. Sắp xếp ở cuối không phải luôn có chi phí thấp hơn

Nếu luồng lớn đã phải sort theo yêu cầu khác hoặc nghiệp vụ thực sự phụ thuộc “lần đầu tiên”, việc xử lý unordered rồi sort kết quả có thể mất thông tin. Cần phân biệt bài toán **tổng hợp không thứ tự** với bài toán **chọn phần tử theo thứ tự nguồn**.

### 20.3. Chọn độ tái lập cần thiết

Một báo cáo tổng theo vùng chỉ cần các **giá trị BigInteger bằng nhau** và danh sách vùng sorted. Một hệ thống audit có thể cần **thứ tự sự kiện nguyên bản, ID sự kiện và dấu thời gian**. Cùng câu hỏi “kết quả có deterministic không?” dẫn tới hợp đồng khác nhau.

## 21. Benchmark: đo chênh lệch, không đo cảm giác

Một phép đo đáng tin cần tách ít nhất:

1. **Nhiệt JVM và JIT warmup:** lần chạy đầu có thể bị chi phí class loading/JIT.
2. **Khối lượng đầu vào:** vài chục, vài nghìn hay hàng triệu phần tử có break-even khác nhau.
3. **Phân phối dữ liệu:** nhiều khóa nhóm hay ít khóa? Phần tử có cùng chi phí CPU không?
4. **Số core và tải nền:** máy đang chạy các dịch vụ khác? JVM có bị giới hạn CPU trong container không?
5. **GC và allocation:** parallel tạo nhiều container/đệm?
6. **Loại thao tác:** CPU-bound, I/O-bound, stateful hay pure map?
7. **Thứ tự và collector:** có rào cản `distinct`, `limit`, `findFirst`, `sorted`?
8. **Độ đúng:** chỉ so tốc độ khi **hai cách cho cùng ý nghĩa kết quả**.

### 21.1. Vì sao không chỉ dùng `System.nanoTime()` đo một lần?

~~~java
// Minh họa đo sơ bộ, KHÔNG phải benchmark chuẩn.
long start = System.nanoTime();
long value = java.util.stream.IntStream.range(0, 1_000_000)
    .parallel()
    .mapToLong(n -> (long) n * n)
    .sum();
long elapsed = System.nanoTime() - start;

System.out.println(value);
System.out.println(elapsed);
~~~

Một phép đo này bị nhiễu bởi JIT, tải hệ thống, CPU scaling, GC và nhiều yếu tố khác. Nếu cần kết luận về vi tối ưu Java, dùng **JMH** với warmup, nhiều iteration/fork, tiêu thụ kết quả để tránh dead-code elimination và phân tích phân phối thời gian.

Không nên chỉ thay `.stream()` thành `.parallelStream()` trong một benchmark rồi kết luận tổng quát về mọi bài toán. **Thứ tự đầu ra và giá trị số học** phải được kiểm tra là tương đương trước khi so thời gian.

### 21.2. Một bảng quyết định chọn parallel

| Tín hiệu | Có lợi cho parallel? | Chú ý |
| --- | --- | --- |
| Nguồn lớn, chia tốt, mỗi phần tử nhiều CPU | Có thể | Benchmark thực tế |
| Nguồn nhỏ, mỗi phần tử chỉ cộng/trừ đơn giản | Thường không | Overhead có thể chiếm phần lớn |
| `findFirst`/`limit` trên ordered source | Có thể kém hiệu quả | Phải giữ tiền tố |
| `distinct` ordered trên tập lớn | Có thể có rào cản đắt | Có thật cần “giữ lần xuất hiện đầu”? |
| `groupingByConcurrent` với ít key nóng | Có thể contention | Phân phối key quan trọng |
| Biến đếm dùng chung / mutable map dùng chung | Không nên | Race và contention |
| I/O blocking, API rate limit | Không mặc định | Cần quản lý concurrency riêng |
| Phép tính thuần, độc lập, không cần thứ tự | Ứng viên tốt | Kiểm tra kiểu số, nguồn, collector |

## 22. Case study Java 17: tổng hợp song song, xuất báo cáo đúng thứ tự

### 22.1. Yêu cầu nghiệp vụ

Một hệ thống bán hàng nhận danh sách các sự kiện `Sale`, mỗi sự kiện có:

~~~text
eventId       : mã sự kiện
region        : vùng bán hàng
sequence      : số thứ tự nghiệp vụ
amountCents   : số tiền không âm theo đơn vị nhỏ nhất
~~~

Cần hai kết quả:

1. **Tổng tiền theo region**, tính được từ một stream song song, cho kết quả chính xác và **không phụ thuộc thứ tự input hoặc cách chia nhánh**.
2. **Danh sách sự kiện theo trình tự nghiệp vụ**, sort `sequence` tăng dần, có tie-breaker rõ khi trùng sequence.

Các điều kiện thiết kế:

- Không có biến đếm/map mutable dùng chung bên ngoài stream.
- Mỗi `Sale` là record với thành phần bất biến (`String`, `long`).
- Không dùng `double` cho tiền; tổng dùng `BigInteger` để tránh overflow `long`.
- Không phụ thuộc thứ tự duyệt của map do `groupingBy` tạo.
- Báo cáo vùng cuối được sort theo `region` để UI có **thứ tự xác định**.
- Nhánh đầu tiên tính số liệu **không đòi “region nào hoàn thành trước”**; nhánh thứ hai có **thứ tự hiển thị nghiệp vụ**.
- Không gọi database hoặc gửi email trong callback.

### 22.2. Mã Java 17 độc lập

~~~java
import java.math.BigInteger;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class ParallelOrderReport {

    record Sale(
        String eventId,
        String region,
        long sequence,
        long amountCents
    ) {
        Sale {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(region, "region");
            if (eventId.isBlank() || region.isBlank()
                    || sequence < 0 || amountCents < 0) {
                throw new IllegalArgumentException("Invalid sale");
            }
        }
    }

    record RegionTotal(String region, BigInteger totalCents) {}

    // Có thể thay đổi chế độ chạy để kiểm thử tính tương đương.
    static List<RegionTotal> summarize(
            List<Sale> input, boolean parallel) {
        Objects.requireNonNull(input, "input");

        Stream<Sale> stream = parallel
            ? input.parallelStream()
            : input.stream();

        Map<String, BigInteger> sums = stream.collect(
            Collectors.groupingBy(
                Sale::region,
                Collectors.mapping(
                    sale -> BigInteger.valueOf(sale.amountCents()),
                    Collectors.reducing(
                        BigInteger.ZERO,
                        BigInteger::add
                    )
                )
            )
        );

        return sums.entrySet().stream()
            .map(entry -> new RegionTotal(
                entry.getKey(),
                entry.getValue()
            ))
            .sorted(Comparator.comparing(RegionTotal::region))
            .toList();
    }

    // Đây là thứ tự nghiệp vụ được thiết kế, không phải
    // thứ tự worker thực thi map/filter trong parallel stream.
    static List<Sale> chronology(List<Sale> input) {
        Objects.requireNonNull(input, "input");
        return input.parallelStream()
            .sorted(
                Comparator.comparingLong(Sale::sequence)
                    .thenComparing(Sale::eventId)
                    .thenComparing(Sale::region)
                    .thenComparingLong(Sale::amountCents)
            )
            .toList();
    }

    public static void main(String[] args) {
        List<Sale> events = List.of(
            new Sale("E03", "HN", 30, 200),
            new Sale("E01", "HCM", 10, 100),
            new Sale("E04", "HCM", 40, 400),
            new Sale("E02", "HN", 20, 300),
            new Sale("E05", "DN", 50, 50)
        );

        List<RegionTotal> parallel = summarize(events, true);
        List<RegionTotal> sequential = summarize(events, false);

        System.out.println(parallel);
        // [RegionTotal[region=DN, totalCents=50],
        //  RegionTotal[region=HCM, totalCents=500],
        //  RegionTotal[region=HN, totalCents=500]]

        System.out.println(parallel.equals(sequential));
        // true

        List<Sale> timeline = chronology(events);
        System.out.println(
            timeline.stream().map(Sale::eventId).toList()
        );
        // [E01, E02, E03, E04, E05]

        System.out.println(events.get(0).eventId());
        // E03: nguồn không bị sắp xếp tại chỗ.
    }
}
~~~

Ví dụ cần **Java 17**, không cần dependency bổ sung. `summarize` trả `List<RegionTotal>` không cho sửa cấu trúc theo hợp đồng `Stream.toList`; record chứa `String` và `BigInteger` bất biến nên phù hợp làm **giá trị báo cáo**.

### 22.3. Vì sao dùng `BigInteger`?

Ở bước gộp:

~~~java
Collectors.mapping(
    sale -> BigInteger.valueOf(sale.amountCents()),
    Collectors.reducing(BigInteger.ZERO, BigInteger::add)
)
~~~

`BigInteger.ZERO` là identity của phép cộng; `BigInteger::add` trả **BigInteger mới**. Phép cộng số nguyên chính xác có tính kết hợp:

\[
(a+b)+c = a+(b+c).
\]

Trong miền số nguyên, kết quả tổng không phụ thuộc cách framework nhóm các nhánh. Với `long`, tổng có thể overflow; với `double`, kết quả có thể thay đổi vài chữ số do làm tròn. Chọn BigInteger giúp ưu tiên **tính đúng đắn**; đánh đổi là cấp phát/tính toán đắt hơn số nguyên primitive, nên lựa chọn kiểu số phải theo phạm vi tiền và hiệu năng thực.

### 22.4. Vì sao không `unordered()` ở mọi nơi?

Nhánh `summarize` chỉ cần tổng theo region, không cần thứ tự sự kiện khi cộng BigInteger. Có thể xem xét `.unordered()` nếu phép toán và collector cho phép, sau khi benchmark; bài giữ API đơn giản vì **đúng ngữ nghĩa và lợi ích từ parallel không phụ thuộc việc gọi `.unordered()`**.

Nhánh `chronology` cần **thứ tự nghiệp vụ**, nên phải sort. Gọi `.unordered()` mà không có comparator thiết lập lại order phù hợp hoặc dùng `forEach` để xây list bằng side effect sẽ không giữ được hợp đồng này.

### 22.5. Vì sao sort các region sau grouping?

`groupingBy` không cam kết thứ tự duyệt key của map. Nếu chỉ viết:

~~~java
// Không bảo đảm thứ tự key theo vùng:
// sums.entrySet().stream().map(...).toList()
~~~

thì report có thể có cùng tổng nhưng thứ tự khác. `sorted(Comparator.comparing(RegionTotal::region))` đưa **thứ tự ra thành một quy tắc có thể kiểm thử**.

### 22.6. Tie-breaker và dữ liệu trùng thứ tự

`chronology` sort theo:

~~~text
(sequence, eventId, region, amountCents)
~~~

Nếu hai sự kiện chỉ cùng `sequence`, phần `eventId` sẽ phân thứ tự. Nếu cả `eventId` và `region` trùng nhưng số tiền khác, phần `amountCents` phân thứ tự. Khi mọi thành phần cùng giá trị, hai record là bằng nhau theo giá trị, nên việc đổi thứ tự của hai instance không làm đổi nội dung chuỗi record quan sát được.

Trong production, nên có invariant rõ về **tính duy nhất của eventId** và nguồn dữ liệu đã được xác thực. Một comparator tốt không thể thay hệ thống cấp ID hoặc tự phát hiện record trùng nghiệp vụ.

### 22.7. Vẫn cần giới hạn tài nguyên

`groupingBy` có thể tạo một Map cho rất nhiều vùng khác nhau; `sorted` giữ dữ liệu cần thiết để sort. Với nguồn cực lớn, một tác vụ streaming theo batch, tổng hợp phân tán hoặc xử lý ở database có thể phù hợp hơn.

Mục tiêu của case study là **phân tách hai hợp đồng thứ tự** và kiểm soát phép tổng hợp, không chứng minh rằng `.parallelStream()` luôn nhanh.

## 23. Kiểm thử ngữ nghĩa song song và tính tái lập

Với concurrency, một lần chạy không lỗi **không chứng minh** rằng không có data race hoặc mọi thứ tự lịch chạy đều cho kết quả đúng. Kiểm thử nên tập trung vào **hợp đồng đầu ra**, dùng dữ liệu có trường hợp dễ gây sai.

### 23.1. JUnit cho case study

Ví dụ dùng JUnit Jupiter, đặt cùng package với `ParallelOrderReport` và khai báo dependency JUnit trong dự án:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ParallelOrderReportTest {

    private static List<ParallelOrderReport.Sale> sample() {
        return List.of(
            new ParallelOrderReport.Sale("E03", "HN", 30, 200),
            new ParallelOrderReport.Sale("E01", "HCM", 10, 100),
            new ParallelOrderReport.Sale("E04", "HCM", 40, 400),
            new ParallelOrderReport.Sale("E02", "HN", 20, 300),
            new ParallelOrderReport.Sale("E05", "DN", 50, 50)
        );
    }

    @Test
    void sequentialAndParallelAggregationAgree() {
        assertEquals(
            ParallelOrderReport.summarize(sample(), false),
            ParallelOrderReport.summarize(sample(), true)
        );
    }

    @Test
    void outputsSortedRegions() {
        var result = ParallelOrderReport.summarize(sample(), true);

        assertEquals(
            List.of("DN", "HCM", "HN"),
            result.stream()
                .map(ParallelOrderReport.RegionTotal::region)
                .toList()
        );
        assertEquals(
            BigInteger.valueOf(500),
            result.get(1).totalCents()
        );
    }

    @Test
    void chronologyUsesBusinessSequenceNotInputOrder() {
        var timeline = ParallelOrderReport.chronology(sample());

        assertEquals(
            List.of("E01", "E02", "E03", "E04", "E05"),
            timeline.stream()
                .map(ParallelOrderReport.Sale::eventId)
                .toList()
        );
    }

    @Test
    void aggregationDoesNotDependOnInputOrder() {
        List<ParallelOrderReport.Sale> original = sample();
        List<ParallelOrderReport.Sale> reversed =
            new ArrayList<>(original);
        java.util.Collections.reverse(reversed);

        assertEquals(
            ParallelOrderReport.summarize(original, true),
            ParallelOrderReport.summarize(reversed, true)
        );
    }

    @Test
    void totalsCanExceedLongWithoutOverflow() {
        long max = Long.MAX_VALUE;
        List<ParallelOrderReport.Sale> large = List.of(
            new ParallelOrderReport.Sale("A", "HN", 1, max),
            new ParallelOrderReport.Sale("B", "HN", 2, max)
        );

        BigInteger expected =
            BigInteger.valueOf(max).multiply(BigInteger.TWO);

        assertEquals(
            expected,
            ParallelOrderReport.summarize(large, true)
                .get(0).totalCents()
        );
    }

    @Test
    void emptyInputProducesEmptyOutput() {
        assertEquals(
            List.of(),
            ParallelOrderReport.summarize(List.of(), true)
        );
    }
}
~~~

Đây là test **giá trị** và chính sách thứ tự, không phụ thuộc worker nào xử lý phần tử đầu tiên.

### 23.2. Property-based testing

Cho danh sách `Sale` hợp lệ, có thể sinh nhiều bộ dữ liệu và kiểm tra:

~~~text
1. summarize(data, false) == summarize(data, true)
2. summarize(data, true) == summarize(permutation(data), true)
3. Các region trong report được sắp tăng theo comparator.
4. Tổng mỗi region bằng tổng số học chính xác của mọi Sale thuộc region.
5. chronology(data) không làm thay đổi data.
6. chronology(data) được sắp theo (sequence, eventId, region, amount).
7. Dữ liệu đầu vào không bị sửa sau khi gọi các hàm.
8. Kết quả empty input cũng là empty output.
~~~

Trong test về permutation, mọi phép tổng dùng BigInteger chính xác nên việc đảo thứ tự không đổi tổng. Nếu bài toán thay BigInteger bằng **phép chọn “lấy bản ghi đầu tiên”**, property số 2 **không nhất thiết đúng** và phải được viết lại theo hợp đồng nghiệp vụ.

### 23.3. Kiểm thử `findFirst`/`findAny`

- Với ordered source, `findFirst` có thể được kiểm tra bằng giá trị kỳ vọng ở vị trí đầu.
- Với `findAny`, chỉ kiểm tra giá trị trả về **thuộc tập phần tử thỏa predicate**; không viết test giả định nó luôn là phần tử đầu.
- Với `unordered().limit(n)`, kiểm tra kích thước/tập con và điều kiện hợp lệ, **không yêu cầu đúng tiền tố**.
- Với `forEachOrdered`, có thể kiểm tra thứ tự action trên ordered source, nhưng đừng đặt stateful side effect trong các bước trung gian rồi suy chúng cũng có thứ tự.

### 23.4. Dùng stress test đúng mục đích

Một lỗi race có thể chỉ xuất hiện khi CPU bận hoặc tập dữ liệu đủ lớn. Stress test giúp **tăng khả năng phát hiện**, nhưng không phải chứng minh tính thread-safe.

Để kiểm soát tính đúng đắn, vẫn cần:

- Hợp đồng API rõ.
- Dữ liệu input/value ổn định hoặc bất biến.
- Không có shared mutation ngoài collector.
- Collector và combiner thỏa các luật.
- Kiểm thử kết quả độc lập lịch chạy.

## 24. Những ngộ nhận phổ biến

| Ngộ nhận | Sự thật |
| --- | --- |
| “Thêm `.parallel()` thì stream mất thứ tự đầu ra.” | Với nguồn ordered và terminal giữ order, kết quả vẫn theo encounter order. |
| “`toList()` đúng thứ tự nghĩa là `map` chạy tuần tự.” | Execution order có thể khác hoàn toàn result order. |
| “`forEach` trên parallel stream vẫn in theo input.” | Không có cam kết thứ tự hành động. |
| “`forEachOrdered` làm mọi bước trong pipeline chạy một luồng.” | Nó chỉ quy định thứ tự terminal action trên ordered source. |
| “`HashSet` luôn duyệt theo một thứ tự quen thuộc.” | API không cam kết encounter order. |
| “`unordered()` xáo trộn dữ liệu.” | Nó **bỏ ràng buộc order**, không bắt buộc xáo trộn. |
| “`unordered().limit(10)` vẫn lấy 10 phần tử đầu.” | Có thể lấy bất kỳ 10 phần tử phù hợp. |
| “`findAny` luôn là phần tử đầu khi chạy tuần tự.” | Hợp đồng cho phép lấy bất kỳ phần tử. |
| “`findFirst` luôn rẻ như `findAny`.” | Giữ phần tử đầu trên ordered parallel source có thể tốn phối hợp. |
| “`takeWhile` tương đương `filter`.” | Với ordered stream, `takeWhile` lấy **tiền tố liên tục**, không lọc mọi vị trí. |
| “`distinct` chỉ cần hash nên không phụ thuộc thứ tự.” | Ordered `distinct` phải ổn định phần tử đại diện đầu tiên. |
| “`sorted` làm các phần tử comparator bằng nhau tự có thứ tự nghiệp vụ.” | Cần hiểu source order/stability và tie-breaker. |
| “Map từ `groupingBy` duyệt theo thứ tự input.” | Không có bảo đảm map iteration order mặc định. |
| “`groupingByConcurrent` luôn vừa nhanh hơn vừa giữ order.” | Concurrent/unordered; có thể gặp contention, không bảo đảm thứ tự. |
| “`ConcurrentMap<String,List<T>>` làm mọi List thread-safe.” | Chỉ có hợp đồng map concurrent; value list cần xét riêng. |
| “`reduce` dùng bất kỳ phép toán nào cũng an toàn song song.” | Cần identity và associativity phù hợp. |
| “Phép cộng double luôn cho đúng cùng bit khi đổi cách chia.” | Floating-point rounding khiến cách nhóm có thể đổi kết quả. |
| “Một `AtomicInteger` làm pipeline trở thành thuần.” | Nó chỉ đồng bộ counter; shared mutable side effect vẫn tồn tại. |
| “SynchronizedList giải quyết cả thứ tự.” | Có thể bảo vệ add, nhưng thứ tự add phụ thuộc lịch chạy. |
| “`peek` luôn chạy một lần mỗi phần tử.” | Lazy optimization/short-circuit có thể làm một số callback không chạy. |
| “Parallel stream tự rollback tác dụng phụ khi exception.” | I/O bên ngoài không được transaction hóa bởi Stream. |
| “Pool có 8 worker thì nhanh gấp 8.” | Amdahl, overhead và contention đặt giới hạn. |
| “Benchmark một lần với nanoTime đủ để kết luận.” | Cần warmup, nhiều mẫu, JMH và kiểm tra kết quả tương đương. |
| “`parallelStream` là lựa chọn mặc định cho network I/O.” | Blocking I/O cần giới hạn tài nguyên, timeout và điều phối phù hợp. |
| “Tính deterministic nghĩa là kiểm soát thứ tự worker chạy.” | Ta thường xác định **hợp đồng output**, không điều khiển lịch chạy nội bộ. |

## 25. Bài tập thực hành có lời giải

### Bài 1 — Thứ tự xử lý và thứ tự đầu ra

~~~java
List<Integer> values = List.of(2, 4, 6, 8);
List<Integer> squares = values.parallelStream()
    .map(n -> n * n)
    .toList();
~~~

**Câu hỏi:** các callback `map` có phải chạy theo 2,4,6,8? `squares` bằng gì?

**Lời giải:** callback **không bắt buộc** chạy theo thứ tự đó. Vì nguồn List ordered và terminal `toList` giữ encounter order, kết quả là `[4,16,36,64]`.

### Bài 2 — Hai terminal operations

So `source.parallelStream().forEach(action)` và `source.parallelStream().forEachOrdered(action)` với nguồn List ordered.

**Lời giải:** `forEach` không cam kết thứ tự action; `forEachOrdered` thực hiện action theo encounter order. Điều này không cam kết các `map`/`filter` trước đó chạy tuần tự hoặc I/O trong action có transaction.

### Bài 3 — `findFirst` và `findAny`

~~~java
List<Integer> nums = List.of(7, 3, 5, 9);
~~~

Hai cách:

~~~java
nums.parallelStream().findFirst();
nums.parallelStream().findAny();
~~~

**Lời giải:** `findFirst` trả `7`; `findAny` được phép trả bất kỳ phần tử nào trong `7,3,5,9`. Không viết test buộc `findAny` luôn bằng 7.

### Bài 4 — `limit` có yêu cầu tiền tố

~~~java
IntStream.range(0, 100).parallel().limit(5).boxed().toList();
~~~

Và:

~~~java
IntStream.range(0, 100).parallel().unordered()
    .limit(5).boxed().toList();
~~~

**Lời giải:** pipeline đầu phải lấy `[0,1,2,3,4]` vì encounter order. Pipeline sau được phép lấy **5 số bất kỳ** thuộc `[0,99]`, không bắt buộc là tiền tố. `unordered()` không cam kết sẽ đổi thứ tự trên mọi lần chạy.

### Bài 5 — `takeWhile` so với `filter`

Cho `[2,4,5,6,8]`, điều kiện `n % 2 == 0`.

**Lời giải:** `takeWhile` trên ordered stream cho `[2,4]`; `filter` cho `[2,4,6,8]`. `takeWhile` dừng tiền tố tại phần tử 5 đầu tiên không thỏa.

### Bài 6 — `distinct` ordered

Nguồn là `List.of("A","B","A","C","B")`. `parallelStream().distinct().toList()` ra gì?

**Lời giải:** `[A,B,C]`. Với ordered stream, `distinct` ổn định theo lần xuất hiện đầu. Nếu thêm `.unordered()`, tập giá trị vẫn gồm `A,B,C` nhưng thứ tự duyệt không có cam kết tương tự.

### Bài 7 — Sort theo ưu tiên

Hai task có priority bằng nhau nhưng ID khác nhau. UI muốn thứ tự luôn theo priority rồi ID. Có nên chỉ `sorted(comparingInt(Task::priority))` không?

**Lời giải:** Không đủ nếu nguồn có thể unordered hoặc UI cần thứ tự độc lập nguồn. Dùng:

~~~java
Comparator<Task> order = Comparator
    .comparingInt(Task::priority)
    .thenComparing(Task::id);
~~~

`Task` là kiểu nghiệp vụ giả định có accessor `priority()` và `id()` phù hợp. Tie-breaker tạo thứ tự rõ giữa hai task khác ID.

### Bài 8 — Group map có thứ tự?

`parallelStream().collect(groupingBy(Event::category, counting()))` có chắc Map duyệt theo thứ tự category trong List nguồn không?

**Lời giải:** **Không.** Map iteration order mặc định không được hứa. Nếu cần hiển thị A→Z, hãy map các entry thành DTO rồi `sorted` theo key, hoặc dùng chiến lược map có comparator được chỉ định rõ.

### Bài 9 — `groupingByConcurrent` với List

Sau `groupingByConcurrent(Event::category)`, có thể cho nhiều thread tự sửa `result.get("A")` không?

**Lời giải:** Không được tự giả định. Dù map là `ConcurrentMap`, các value `List` không nhất thiết thread-safe cho mutation sau khi collect.

### Bài 10 — Kiểm tra luật combine

Một reduction dùng `identity=0`, `op(a,b)=a-b`. Nó có thích hợp cho parallel `reduce` không?

**Lời giải:** Không, phép trừ không kết hợp và 0 không là identity hai phía. Cần viết lại bài toán bằng phép kết hợp hợp lệ hoặc giữ một trình tự tính có ngữ nghĩa rõ.

### Bài 11 — Nối chuỗi có thể song song không?

`"A" + "B" + "C"` có thể được ghép theo nhóm `(A+B)+C` hoặc `A+(B+C)` không? Có thể đổi nhóm `C+(A+B)` không?

**Lời giải:** Hai cách đầu đều `"ABC"` vì nối chuỗi kết hợp. Đổi thứ tự thành `"CAB"` làm sai thứ tự, vì nối chuỗi **không giao hoán**. Với ordered output, combiner phải giữ thứ tự các đoạn.

### Bài 12 — Số thực

~~~java
double a = 1.0e16, b = -1.0e16, c = 1.0;
~~~

So `(a+b)+c` và `a+(b+c)`.

**Lời giải:** Thường cho `1.0` và `0.0` theo IEEE 754 double của Java. Sai khác do làm tròn, cho thấy phép cộng floating-point không kết hợp chính xác; parallel reduction có thể làm thay đổi cách nhóm.

### Bài 13 — Mutable accumulator

~~~java
List<Integer> shared = new ArrayList<>();
values.parallelStream().forEach(shared::add);
~~~

Lỗi chính là gì? Có phải thêm `Collections.synchronizedList` giúp thứ tự đúng không?

**Lời giải:** `ArrayList` không an toàn cho concurrent `add`; có race. `synchronizedList` có thể bảo vệ mỗi `add` khỏi race nhưng **không cam kết encounter order** và có contention. Dùng `values.parallelStream().toList()` khi muốn kết quả mới giữ order.

### Bài 14 — `peek` để audit

Vì sao không nên dùng `.peek(auditService::record).count()` để bảo đảm audit cho mọi phần tử?

**Lời giải:** `peek` là intermediate operation, có thể bị bỏ qua khi terminal `count` xác định kết quả từ nguồn có size và không cần duyệt. Parallel/short-circuit có thể làm khác thứ tự/tần suất callback. Audit bắt buộc phải nằm trong workflow I/O có hợp đồng rõ.

### Bài 15 — Amdahl

Giả sử 90% công việc song song hóa lý tưởng và có 8 worker. Tốc độ tối đa lý tưởng theo Amdahl xấp xỉ bao nhiêu?

**Lời giải:**

\[
\frac{1}{(1-0.9)+0.9/8}
=\frac{1}{0.2125}\approx 4.71.
\]

Đây là **tốc độ lý tưởng**, chưa tính overhead. Không thể tự kết luận thực tế nhanh 4,71 lần.

### Bài 16 — Case study báo cáo

Cho các sự kiện:

~~~text
(E3, HN, amount=200)
(E1, HCM, amount=100)
(E4, HCM, amount=400)
(E2, HN, amount=300)
(E5, DN, amount=50)
~~~

Nếu muốn report vùng theo tên tăng dần, có giá trị nào?

**Lời giải:**

~~~text
DN  -> 50
HCM -> 500
HN  -> 500
~~~

Thứ tự này đến từ `.sorted(comparing(RegionTotal::region))` **sau** phép tổng hợp, không phải thứ tự worker hoàn thành.

### Bài 17 — Vì sao BigInteger được dùng?

Hai sự kiện cùng vùng có `amountCents = Long.MAX_VALUE`. Tổng chính xác là gì, và vì sao không nên dùng `Long::sum` nếu miền cho phép?

**Lời giải:** Tổng là `2 * Long.MAX_VALUE`, vượt giới hạn `long`. `Long::sum` có thể tràn; `BigInteger.valueOf(max).multiply(BigInteger.TWO)` cho kết quả số nguyên chính xác và phép cộng kết hợp trên miền số nguyên.

### Bài 18 — Tìm bản ghi sớm nhất

Ứng dụng nhận sự kiện từ một `HashSet`, rồi gọi `.parallelStream().findFirst()` để lấy bản ghi cũ nhất. Sai ở đâu?

**Lời giải:** `HashSet` không có encounter order bảo đảm và “đầu tiên” trong iteration không có nghĩa timestamp nhỏ nhất. Cần `min(Comparator.comparing(Event::timestamp).thenComparing(Event::id))` với các trường hợp lệ hoặc sort theo cùng comparator rồi lấy đầu, thay vì dựa vào `findFirst`.

### Bài 19 — I/O blocking

Có 100.000 yêu cầu HTTP ra ngoài. Có nên dùng `ids.parallelStream().forEach(client::get)` và coi đó là cơ chế retry/giới hạn tải không?

**Lời giải:** Không nên. Parallel stream không cung cấp concurrency limit riêng, rate limit, timeout, backpressure hoặc transaction. Một executor có giới hạn, client bất đồng bộ và pipeline xử lý lỗi/đặt lịch phù hợp rõ ràng hơn.

### Bài 20 — Chọn điều cần kiểm thử

Với một parallel report, có cần khẳng định worker xử lý `E1` trước `E2` không?

**Lời giải:** Không. Kiểm thử **ngữ nghĩa đầu ra**: tổng đúng và độc lập permutation, danh sách sort đúng theo comparator, không sửa input, không có shared mutation, error/overflow được xử lý. Thứ tự lịch worker không phải hợp đồng của Stream.

## 26. Checklist trước khi bật xử lý song song

Hãy tự trả lời:

1. **Công việc CPU-bound hay I/O-bound?** Có thật phù hợp với parallel stream không?
2. **Nguồn có encounter order không?** `List`, `TreeSet`, `HashSet`, dữ liệu database hay file?
3. **Yêu cầu nào cần thứ tự?** Input, output, side effect, thứ tự nghiệp vụ hay chỉ thứ tự duyệt Map?
4. **Có thể nới order không?** `.unordered()` có làm sai `findFirst`, `limit`, `takeWhile` hoặc “lấy bản ghi đầu” không?
5. **Callback có stateless, non-interfering không?** Có đọc/sửa biến mutable dùng chung không?
6. **Đầu vào có ổn định trong thời gian thực thi không?** Object, map, list, comparator có bị luồng khác thay đổi?
7. **Collector có đúng luật identity/associativity không?** Có dùng nhầm mutable identity với `reduce`?
8. **Loại số có phù hợp không?** Overflow `long`, sai số `double`, scale/rounding của `BigDecimal`?
9. **Có quan tâm phần tử đại diện đầu không?** `distinct`, duplicate-key merge, comparator trả 0?
10. **Có cần tie-breaker?** Nếu sort theo timestamp/priority, dữ liệu trùng khóa được xử lý ra sao?
11. **`groupingByConcurrent` có thật hữu ích không?** Bao nhiêu key nóng và mức contention?
12. **Bộ nhớ trung gian bao nhiêu?** Sort, distinct, map grouping và list output có thể tăng footprint.
13. **Nguồn có dễ chia tách không?** `Spliterator` có các đặc tính cần thiết, chi phí chia có thấp không?
14. **Có tác vụ blocking dài trong common pool không?** Có làm các công việc khác bị đói tài nguyên?
15. **Có short-circuit không?** Không dùng `peek`/`map` để bảo đảm action trên mọi phần tử.
16. **Có tác dụng phụ không thể rollback không?** Chuyển chúng sang ranh giới I/O có giao dịch/retry/idempotency phù hợp.
17. **Có đo bằng workload thực không?** Warmup, JIT, GC, p95 latency, JMH, concurrency load?
18. **Có kiểm tra kết quả tuần tự/song song tương đương chưa?** So giá trị theo contract, không so lịch worker.
19. **Có đo độ tái lập?** Re-run/permutation với input chuẩn, test float và overflow, test output canonical.
20. **Có tài liệu hóa đánh đổi không?** Lựa chọn order, collector và giới hạn số worker phải phục vụ yêu cầu nghiệp vụ.

## 27. Tổng kết: giữ thứ tự khi cần, bỏ ràng buộc khi được phép

“Xử lý song song” không mang nghĩa “mọi phần tử bị xáo trộn”, và “thứ tự đúng” không mang nghĩa “mọi callback phải chạy tuần tự”.

~~~text
                  Chọn đúng hợp đồng
                           |
            +--------------+---------------+
            |                              |
     Cần thứ tự nghiệp vụ?            Chỉ cần tổng/tập?
            |                              |
            v                              v
  Ordered source / Comparator     Stateless operations
  findFirst / toList / sort       Associative reduction
  forEachOrdered khi buộc có     Unordered khi được phép
            |                              |
            +--------------+---------------+
                           |
                           v
                Kiểm tra tính đúng đắn
                  + benchmark thực tế
~~~

Các phương thức Stream thể hiện những hợp đồng khác nhau: `forEach` không giữ thứ tự action, `forEachOrdered` giữ thứ tự action trên ordered stream, `findFirst` cần encounter order để xác định “đầu tiên”, `findAny` không ràng buộc như vậy, `distinct` ordered ổn định đại diện đầu tiên, còn `sorted` tạo thứ tự theo comparator. `unordered()` có thể mở cơ hội tối ưu nhưng **không bao giờ là lời khuyên mặc định nếu kết quả phải giữ tiền tố hoặc thứ tự nghiệp vụ**.

Ở tầng phép tính, **hàm thuần** và **giá trị bất biến** làm mỗi nhánh độc lập hơn; **phép giảm kết hợp với identity đúng** cho phép chia/gộp; **collector** quản lý mutation nội bộ thay vì ghi vào một bộ tích lũy chung. Với số thực và kiểu số hữu hạn, phải xét sai số/tràn số trước khi tuyên bố kết quả tái lập.

Cuối cùng, **parallel không bảo đảm nhanh hơn**: số worker, phần tuần tự, chi phí chia/ghép, đồng bộ, giới hạn bộ nhớ và hoạt động I/O có thể nuốt hết lợi ích. Hãy bảo toàn thứ tự nơi nghiệp vụ đòi hỏi, **chỉ nới thứ tự khi ngữ nghĩa cho phép**, kiểm thử kết quả theo hợp đồng và đo trên dữ liệu thật. Đó là cách áp dụng Functional Programming vào xử lý song song mà vẫn giữ phần mềm **đúng, dễ suy luận và kiểm soát được tác dụng phụ**.



