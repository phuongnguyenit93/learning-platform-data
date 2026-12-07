# Tính lười và thời điểm bắt đầu duyệt phần tử

Một đoạn Java Stream thường trông như thể các phần tử được xử lý ngay khi ta viết `filter`, `map` hoặc `peek`. Thực tế, **đa số phép biến đổi trung gian của Stream API là lười**: chúng chủ yếu mô tả một *pipeline*, còn việc duyệt phần tử thường chỉ bắt đầu khi một **terminal operation** yêu cầu kết quả.

Hiểu đúng thời điểm đánh giá quan trọng hơn việc nhớ tên API. Nó giúp dự đoán vì sao một lambda chưa chạy, vì sao `findFirst` không đọc hết nguồn, vì sao `sorted` có thể phải chờ nhiều phần tử, vì sao `count()` đôi khi không gọi `map`, và vì sao đặt I/O hay mutation vào `peek` là một thiết kế nguy hiểm.

Bài thuộc chương **Stream API** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ liên hệ tính lười với hàm bậc cao, hợp thành các phép biến đổi thuần, dữ liệu bất biến và ranh giới tác dụng phụ. Ví dụ dùng Java 17 trở lên và chú thích rõ trường hợp Java 9/16; không cần thư viện ngoài JDK.

**Mục tiêu học tập:** Sau bài, bạn có thể phân biệt nguồn, thao tác trung gian và thao tác kết thúc; xác định **thời điểm bắt đầu duyệt**, **thứ tự và mức độ đánh giá các phần tử**; giải thích short-circuit, stateful operation và tối ưu hóa của Stream; sử dụng Stream có nguồn tài nguyên đúng vòng đời; và viết pipeline tránh phụ thuộc vào tác dụng phụ của callback.

> **Ý chính:** “Stream lười” không có nghĩa “không có công việc nào được thực hiện khi tạo Stream”, cũng không có nghĩa “mọi phần tử cuối cùng đều sẽ được duyệt”. Điều được trì hoãn chủ yếu là việc **tiêu thụ phần tử qua pipeline**; lượng công việc thực tế do terminal operation, các bước trung gian và đặc tính nguồn quyết định.

## 1. Ba phần của một pipeline

Một pipeline Stream có ba thành phần:

1. **Nguồn** (*source*): danh sách, mảng, generator, tập tin, `Spliterator`, v.v.
2. **Các thao tác trung gian** (*intermediate operations*): `filter`, `map`, `flatMap`, `distinct`, `sorted`, `limit`, `peek`...
3. **Một thao tác kết thúc** (*terminal operation*): `toList`, `collect`, `reduce`, `findFirst`, `anyMatch`, `count`, `forEach`...

~~~text
source                  intermediate stages                    terminal
  |                           |                                   |
  v                           v                                   v
List<Integer> ----> filter(even) ----> map(square) ----> toList()
                          \                /
                            pipeline lười

Lúc xây pipeline: chủ yếu lưu cấu trúc các phép biến đổi.
Lúc terminal operation: yêu cầu kết quả, nguồn có thể được duyệt.
~~~

Ví dụ:

~~~java
import java.util.List;

List<Integer> numbers = List.of(1, 2, 3, 4, 5, 6);

List<Integer> squaresOfEven = numbers.stream()
        .filter(n -> n % 2 == 0)
        .map(n -> n * n)
        .toList();

System.out.println(squaresOfEven); // [4, 16, 36]
~~~

Trong biểu thức này:

- `numbers.stream()` tạo một Stream từ danh sách.
- `filter` và `map` là **trung gian**: mỗi thao tác trả về một Stream cho phép nối thêm bước khác.
- `toList()` là **kết thúc**: yêu cầu vật chất hóa kết quả vào danh sách.

**Không nên hình dung mặc định** rằng `filter` duyệt toàn bộ danh sách tạo một danh sách tạm, rồi `map` lại duyệt danh sách tạm. Đối với nhiều pipeline tuần tự, Stream có thể **hợp nhất các bước** và xử lý từng phần tử qua nhiều stage trong một lần duyệt.

## 2. Thử nghiệm: lambda ở thao tác trung gian chưa được gọi ngay

Để quan sát sự khác biệt, ta dùng `System.out.println` **chỉ như công cụ thí nghiệm**. Trong thiết kế nghiệp vụ, callback tạo side effect không phải lựa chọn mặc định tốt.

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<Integer> pipeline = List.of(1, 2, 3).stream()
        .map(n -> {
            System.out.println("map " + n);
            return n * 10;
        });

System.out.println("Đã tạo pipeline");
// Tới đây chưa có dòng "map 1", "map 2", "map 3".

List<Integer> result = pipeline.toList();

System.out.println(result); // [10, 20, 30]
~~~

Với Stream tuần tự thông thường trong ví dụ, ta có thể quan sát:

~~~text
Đã tạo pipeline
map 1
map 2
map 3
[10, 20, 30]
~~~

Điểm phân biệt: **lời gọi `map(...)` đã xảy ra**, nhưng **thân lambda mà `map` nhận chưa được đánh giá cho các phần tử**. Nó được gọi khi `toList()` cần lấy kết quả.

Nếu không có thao tác kết thúc, callback có thể không chạy lần nào:

~~~java
Stream<Integer> neverConsumed = List.of(1, 2, 3).stream()
        .map(n -> {
            System.out.println("Đoạn này có thể không chạy");
            return n + 1;
        });

// Không gọi terminal operation.
// Không có yêu cầu duyệt phần tử.
~~~

**Cẩn thận:** Stream không bắt buộc luôn giữ nguyên mọi thao tác trung gian trong kế hoạch thực thi. Trình triển khai được phép bỏ qua một số lời gọi callback khi chứng minh chúng không ảnh hưởng kết quả theo hợp đồng Stream. Phần sau sẽ xem ví dụ `count()`.

## 3. Những việc vẫn xảy ra ngay khi dựng pipeline

Phát biểu “Stream lười” dễ bị hiểu quá mức. Java vẫn đánh giá **đối số của phương thức và biểu thức bên ngoài lambda** theo quy tắc ngôn ngữ thông thường.

~~~java
import java.util.List;
import java.util.function.Function;

static Function<Integer, Integer> createMapper() {
    System.out.println("Tạo mapper");
    return n -> {
        System.out.println("Ánh xạ " + n);
        return n * 2;
    };
}

// Trong thân một phương thức:
var pipeline = List.of(1, 2, 3).stream()
        .map(createMapper());

System.out.println("Pipeline đã tạo");
~~~

`createMapper()` chạy **ngay**, bởi Java cần đánh giá đối số để truyền vào `map`. Nhưng phần thân của lambda `n -> ...` do nó trả về có thể chưa chạy.

Tương tự, câu lệnh này có thể thực thi I/O **trước khi Stream được dùng**:

~~~java
// Không trì hoãn lời gọi readAllLines:
// var stream = Files.readAllLines(path).stream();
~~~

`Files.readAllLines(path)` đọc và vật chất hóa dữ liệu trước khi có Stream từ danh sách. Sự lười của các thao tác trung gian sau đó **không đảo ngược** chi phí đã xảy ra ở bước tạo nguồn.

Với nguồn từ tệp như `Files.lines(path)`, việc **mở nguồn tệp** có thể xảy ra khi gọi `Files.lines`, trong khi nội dung các dòng được lấy dần khi tiêu thụ. Vì vậy, cần phân biệt *mở tài nguyên* và *duyệt phần tử*.

## 4. Thời điểm bắt đầu duyệt và tính đánh giá theo nhu cầu

Với nguồn `List` thông thường, việc duyệt phần tử thường được yêu cầu khi terminal operation bắt đầu. Ví dụ:

~~~java
import java.util.List;
import java.util.stream.Stream;

List<String> names = List.of("An", "Bình", "Chi");

Stream<String> selected = names.stream()
        .filter(name -> name.length() >= 3);

// Chưa duyệt phần tử để lọc.
boolean hasName = selected.findAny();
// Từ đây pipeline được tiêu thụ để tìm một phần tử phù hợp.
~~~

`findAny` chỉ cần **một phần tử phù hợp**, không nhất thiết mọi phần tử. Với Stream tuần tự cụ thể ở trên, việc tìm có thể dừng sau khi gặp `"Bình"`. Nhưng `findAny` không bảo đảm chọn phần tử đầu tiên khi dùng nguồn có thứ tự; nếu cần phần tử đầu tiên theo *encounter order*, hãy dùng `findFirst`.

Một cách nhìn hữu ích:

\[
\text{Result}
=
\operatorname{terminal}
\bigl(\operatorname{pipeline}(\operatorname{source})\bigr).
\]

Các thao tác trung gian định nghĩa **cách biến đổi luồng**; terminal operation quyết định **khi nào và cần bao nhiêu** kết quả.

Điều này có nghĩa hai terminal operations khác nhau trên **hai Stream mới có cùng nguồn** có thể tiêu thụ số phần tử khác nhau, dù các stage `filter`/`map` giống hệt.

## 5. Pipeline thường được hợp nhất theo từng phần tử

Xem ví dụ quan sát thứ tự xử lý trong một stream tuần tự:

~~~java
import java.util.List;

var result = List.of(1, 2, 3).stream()
        .filter(n -> {
            System.out.println("filter " + n);
            return n > 1;
        })
        .map(n -> {
            System.out.println("map " + n);
            return n * 10;
        })
        .toList();

System.out.println(result);
~~~

Với trình triển khai Stream tuần tự thường dùng, thứ tự có thể thấy là:

~~~text
filter 1
filter 2
map 2
filter 3
map 3
[20, 30]
~~~

Điều này minh họa cơ chế **fusion** (hợp nhất các stage), thay vì duyệt toàn bộ nguồn cho mỗi stage. Cần phân biệt **thứ tự dữ liệu được duyệt** với **bảo đảm về side effect của callback**: Stream API không hứa mọi thao tác trung gian luôn được gọi đúng số lần hoặc có thứ tự log giống hệt dưới mọi tối ưu hóa.

Về tư duy lập trình hàm, `filter` và `map` dùng callback **thuần** thường dễ suy luận hơn vì ta không cần dựa vào thời gian thực thi chính xác của callback.

### Mô hình xử lý logic

~~~text
n = 1 -> filter(false) -> bỏ
n = 2 -> filter(true)  -> map(2) -> 20
n = 3 -> filter(true)  -> map(3) -> 30
                                   |
                                   v
                              [20, 30]
~~~

Tập đầu ra không phụ thuộc việc dùng vòng lặp thủ công hay pipeline, nếu các phép biến đổi tương đương và không có tác dụng phụ cần quan sát.

## 6. Short-circuit: kết thúc sớm khi đủ thông tin

Một **short-circuiting terminal operation** có thể trả kết quả mà không duyệt hết nguồn.

| Terminal operation | Điều kiện có thể dừng |
| --- | --- |
| `findFirst()` | Đã tìm được phần tử đầu tiên theo encounter order |
| `findAny()` | Đã tìm được một phần tử |
| `anyMatch(p)` | Đã gặp một phần tử thỏa `p` |
| `allMatch(p)` | Đã gặp một phần tử **không** thỏa `p` |
| `noneMatch(p)` | Đã gặp một phần tử thỏa `p` |

Ví dụ:

~~~java
import java.util.List;

boolean hasNegative = List.of(4, 5, -1, 9, -3).stream()
        .anyMatch(n -> {
            System.out.println("Kiểm tra " + n);
            return n < 0;
        });

System.out.println(hasNegative); // true
~~~

Trong pipeline tuần tự không có stage đặc biệt, khi `anyMatch` gặp `-1` nó đã đủ để trả `true`; những giá trị `9` và `-3` không cần kiểm tra.

**Nhận xét:** kết thúc sớm là một khả năng ngữ nghĩa của thao tác, không phải lời hứa về số lần gọi predicate dưới mọi cấu hình parallel/optimizer. Nếu callback gây side effect, đừng dùng số lượt in log làm một phần của hợp đồng nghiệp vụ.

### Phần tử đầu tiên và phần tử bất kỳ

~~~java
import java.util.Optional;

Optional<Integer> first = List.of(8, 4, 6).stream()
        .findFirst(); // Optional[8]

Optional<Integer> any = List.of(8, 4, 6).parallelStream()
        .findAny(); // Có thể là 8, 4 hoặc 6.
~~~

Khi nguồn có **encounter order**, `findFirst` phải tôn trọng thứ tự đó. `findAny` có thể tận dụng tự do lựa chọn phần tử, đặc biệt trong parallel stream. Đừng viết kiểm thử `findAny() == 8` nếu API không cam kết.

## 7. `limit`, `skip` và nguồn vô hạn

Một **short-circuiting intermediate operation** như `limit(n)` có thể giới hạn số phần tử đầu ra cần được tạo từ nguồn.

~~~java
import java.util.List;
import java.util.stream.Stream;

List<Integer> firstFive = Stream
        .iterate(1, n -> n + 1)
        .map(n -> n * 10)
        .limit(5)
        .toList();

System.out.println(firstFive);
// [10, 20, 30, 40, 50]
~~~

`Stream.iterate(1, n -> n + 1)` có thể sinh một dãy vô hạn về mặt logic. `limit(5)` làm phép tiêu thụ trên trở thành hữu hạn.

Nhưng một nguồn vô hạn **không có giới hạn** có thể không kết thúc:

~~~java
// Không làm điều này nếu không có chiến lược kết thúc:
// Stream.iterate(1, n -> n + 1).toList();
~~~

`skip(n)` bỏ qua `n` phần tử, nhưng thường vẫn phải tiến qua chúng để biết phần tử tiếp theo, trừ khi có tối ưu hóa thích hợp từ nguồn.

~~~java
var values = Stream.iterate(1, n -> n + 1)
        .skip(3)
        .limit(4)
        .toList();

System.out.println(values); // [4, 5, 6, 7]
~~~

**Thứ tự stage ảnh hưởng số phần tử cần xử lý:**

~~~java
// Lấy tối đa 5 số rồi chỉ giữ số chẵn:
var a = Stream.iterate(1, n -> n + 1)
        .limit(5)
        .filter(n -> n % 2 == 0)
        .toList(); // [2, 4]

// Chỉ lấy 5 số chẵn:
var b = Stream.iterate(1, n -> n + 1)
        .filter(n -> n % 2 == 0)
        .limit(5)
        .toList(); // [2, 4, 6, 8, 10]
~~~

`limit` và `filter` **không thể hoán đổi tùy ý**. Các phép biến đổi trong lập trình hàm có luật hợp thành, nhưng chỉ được áp dụng phép viết lại khi hai biểu thức có cùng ngữ nghĩa.

## 8. `takeWhile` và `dropWhile`: dừng theo điều kiện

Java 9 bổ sung `takeWhile` và `dropWhile`. Với một nguồn **có encounter order**, chúng xử lý một **tiền tố** của luồng:

~~~java
import java.util.List;

List<Integer> numbers = List.of(2, 4, 6, 7, 8, 10);

var beforeOdd = numbers.stream()
        .takeWhile(n -> n % 2 == 0)
        .toList(); // [2, 4, 6]

var afterPrefix = numbers.stream()
        .dropWhile(n -> n % 2 == 0)
        .toList(); // [7, 8, 10]
~~~

Đừng nhầm `takeWhile` với `filter`:

- `filter` giữ **mọi phần tử thỏa điều kiện** khi chúng được duyệt.
- `takeWhile` trên nguồn có thứ tự giữ **tiền tố dài nhất** thỏa điều kiện, và dừng phần lấy khi gặp phần tử không thỏa đầu tiên.
- `dropWhile` bỏ tiền tố thỏa điều kiện, rồi giữ phần còn lại, kể cả các giá trị thỏa điều kiện xuất hiện sau đó.

Trong **unordered stream**, đặc biệt song song, ý nghĩa chọn tập con của `takeWhile`/`dropWhile` khác so với “tiền tố” trên danh sách có thứ tự; không được dựa vào thứ tự mà nguồn không cam kết.

## 9. Không phải thao tác trung gian nào cũng có thể truyền qua từng phần tử ngay

Các thao tác như `map` và `filter` thường được gọi là **stateless intermediate operations**: cách xử lý một phần tử không cần nhớ các phần tử khác.

Ngược lại, `sorted`, `distinct` và một số thao tác giới hạn thứ tự là **stateful intermediate operations**, vì để xử lý đúng, chúng có thể cần lưu trạng thái về những phần tử đã thấy.

~~~java
import java.util.List;

var ordered = List.of(9, 1, 7, 3).stream()
        .sorted()
        .limit(2)
        .toList();

System.out.println(ordered); // [1, 3]
~~~

Dù chỉ cần hai phần tử đầu ra, `sorted()` với nguồn danh sách không có trật tự sắp xếp sẵn **cần biết các phần tử khác** để chọn hai phần tử nhỏ nhất một cách đúng đắn. Trình triển khai thường thu thập hoặc sắp xếp dữ liệu trước khi downstream nhận đủ đầu ra.

So sánh:

~~~java
var firstTwoSorted = List.of(9, 1, 7, 3).stream()
        .limit(2)
        .sorted()
        .toList();

System.out.println(firstTwoSorted); // [1, 9]
~~~

`sorted().limit(2)` và `limit(2).sorted()` **khác nghĩa**, không chỉ khác hiệu năng.

### `distinct` có thể cần nhớ các giá trị đã gặp

~~~java
var unique = List.of(1, 1, 2, 3, 2).stream()
        .distinct()
        .toList();

System.out.println(unique); // [1, 2, 3]
~~~

Để loại trùng, `distinct` có thể cần bộ nhớ về các giá trị đã thấy. Trong parallel stream, việc bảo toàn encounter order với `distinct` có thể làm tăng chi phí phối hợp. Tính lười **không đồng nghĩa** với sử dụng bộ nhớ hằng số ở mọi pipeline.

### `flatMap` cũng ảnh hưởng lượng công việc

Một phần tử đầu vào có thể sinh nhiều phần tử đầu ra. `limit` trên downstream có thể dừng sớm, nhưng chính xác bao nhiêu phần tử từ nguồn phụ đã được tạo phụ thuộc cách hiện thực và thứ tự stage.

~~~java
var words = List.of("ab", "cd").stream()
        .flatMap(word -> word.chars().mapToObj(c -> (char) c))
        .limit(3)
        .toList();

System.out.println(words); // [a, b, c]
~~~

Không nên giả định mọi `flatMap` sẽ tiêu thụ trọn tất cả stream con trước khi trả kết quả; cũng không nên dựa vào số lượt gọi supplier hoặc tác dụng phụ của các stream con.

## 10. `count()` có thể trả kết quả mà không gọi `map`/`peek`

Đây là bẫy quan trọng khi quan sát pipeline. Với nguồn có kích thước biết trước, chẳng hạn `List`, `count()` **có thể tính trực tiếp số lượng phần tử** nếu pipeline không làm thay đổi kích thước.

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

long count = List.of("a", "b", "c").stream()
        .map(s -> {
            calls.incrementAndGet();
            return s.toUpperCase();
        })
        .count();

System.out.println(count);       // 3
// calls có thể bằng 0 vì map có thể được bỏ qua.
~~~

Không có lỗi trong Java nếu `map` không chạy ở ví dụ này. Hợp đồng của `count()` chỉ yêu cầu **trả đúng số phần tử**, không yêu cầu làm mọi tác dụng phụ nằm trong các stage trung gian. Java 9 trở lên có các tối ưu hóa kiểu này đối với những pipeline phù hợp.

Tương tự:

~~~java
var count = List.of(1, 2, 3).stream()
        .peek(System.out::println)
        .count(); // Có thể không in phần tử nào.
~~~

**Không dùng `peek` hay `map` để “bắt buộc” ghi audit, thu tiền, gửi email hoặc tăng một counter nghiệp vụ**. Nếu ứng dụng phải thực hiện tác dụng phụ có nghĩa, hãy đặt nó vào một luồng điều phối có hợp đồng riêng, không dựa vào callback trung gian mà Stream được phép bỏ qua.

Một `filter` thường làm thay đổi số phần tử nên `count()` phải xác định có bao nhiêu phần tử được giữ lại; nhưng lượng công việc thực tế còn tùy thuộc đặc tính nguồn và cách tối ưu hóa. Điểm chính không phải “mọi `filter` luôn gọi predicate đúng N lần”, mà là **không suy luận về side effect vượt hợp đồng kết quả của pipeline**.

## 11. `peek`: công cụ quan sát, không phải nơi giữ logic nghiệp vụ

`peek` nhận `Consumer<T>` và trả một Stream. Nó thường được dùng để xem phần tử đi qua pipeline:

~~~java
var result = List.of(1, 2, 3).stream()
        .peek(n -> System.out.println("Nguồn: " + n))
        .map(n -> n * 2)
        .toList();
~~~

Nếu stream được tiêu thụ và các stage chạy theo cách thông thường, dòng log xuất hiện khi phần tử đi qua. Nhưng tài liệu Stream cho phép **tối ưu bỏ các stage** nếu kết quả không bị ảnh hưởng. Với short-circuit, chỉ một phần nguồn có thể được duyệt; với parallel stream, thứ tự log có thể khác thứ tự kết quả.

Vì vậy:

- Dùng `peek` để **debug** có chủ đích, không đặt nghiệp vụ vào đó.
- Đừng coi số dòng log là bằng chứng số phần tử bắt buộc đã xử lý.
- Với pipeline tạo dữ liệu, kiểm tra **giá trị đầu ra** thay vì dựa vào side effect ở stage.
- Nếu cần audit có độ tin cậy, tách thành một bước I/O rõ ràng và kiểm soát lỗi, retry, tính đúng-một-lần theo thiết kế hệ thống.

`peek` không phải một phép biến đổi dữ liệu như `map`; nó chỉ quan sát giá trị, và việc quan sát ấy không nên là một phụ thuộc của tính đúng nghiệp vụ.

## 12. Lazy không đồng nghĩa với caching: một Stream chỉ tiêu thụ một lần

Một Stream **không phải danh sách kết quả được lưu sẵn** và cũng không phải một nguồn có thể lặp lại không giới hạn bằng cùng một đối tượng Stream.

~~~java
import java.util.stream.Stream;

Stream<Integer> stream = Stream.of(1, 2, 3);

long count = stream.count(); // 3

// KHÔNG HỢP LỆ KHI CHẠY:
// var values = stream.toList();
// Có thể ném IllegalStateException: stream đã được thao tác/đóng.
~~~

Sau một terminal operation, Stream đã được tiêu thụ; muốn chạy pipeline khác, hãy tạo **Stream mới** từ nguồn.

~~~java
import java.util.List;

List<Integer> source = List.of(1, 2, 3);

long total = source.stream().mapToLong(Integer::longValue).sum();

List<Integer> doubled = source.stream()
        .map(n -> n * 2)
        .toList();
~~~

Ở đây `source` là một danh sách bất biến và có thể tạo nhiều Stream độc lập từ nó. Không nên lưu cùng một `Stream` làm trường dữ liệu dùng nhiều lần.

Nếu cần **tái dùng kết quả** mà không chạy lại các phép biến đổi, hãy vật chất hóa chúng vào một cấu trúc phù hợp:

~~~java
List<Integer> cached = source.stream()
        .map(n -> n * 2)
        .toList();

// cached có thể đọc nhiều lần.
System.out.println(cached.size());
System.out.println(cached.get(0));
~~~

`Stream.toList()` (Java 16+) trả một danh sách **không sửa được**. Nhưng danh sách vẫn có thể chứa **đối tượng phần tử mutable**; `toList()` không tự tạo bản sao sâu của mọi phần tử.

## 13. Nguồn có tài nguyên: `Files.lines` và `try-with-resources`

Khi nguồn là tệp, cần phân biệt:

1. **Mở nguồn:** có thể xảy ra ngay khi gọi `Files.lines(path)`.
2. **Đọc/phân tích các dòng:** thường xảy ra khi terminal operation tiêu thụ Stream.
3. **Đóng nguồn:** phải được quản lý rõ, ngay cả khi dừng sớm hoặc gặp lỗi.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

static List<String> readFirstNonBlankLines(
        Path path,
        long maxLines
) throws IOException {
    if (maxLines < 0) {
        throw new IllegalArgumentException("maxLines phải không âm");
    }

    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(line -> !line.isBlank())
                .limit(maxLines)
                .toList();
    }
}
~~~

Dùng `try-with-resources` giúp bảo đảm đóng Stream/tài nguyên liên quan khi rời phạm vi, **kể cả khi chỉ lấy vài dòng**.

Một số điểm cần nhớ:

- `Files.lines(path)` có thể ném **checked `IOException` ngay lúc mở**.
- Lỗi I/O xảy ra **trong lúc tiêu thụ** một Stream lười có thể được báo qua **`UncheckedIOException`**.
- Không nên trả một Stream phụ thuộc nguồn tệp từ một `try` đã đóng tài nguyên trước khi người gọi tiêu thụ.
- Không phải mọi Stream từ `List` hay mảng đều cần đóng; quản lý close đặc biệt quan trọng với nguồn `Files.lines`, JDBC, socket và nguồn giữ tài nguyên.
- `findFirst` hoặc `limit` có thể dừng duyệt sớm nhưng **không tự thay thế việc đóng tài nguyên**.

### Tránh trả một Stream khi nguồn đã đóng

~~~java
// Phản ví dụ: Stream trả ra phụ thuộc một nguồn đã đóng.
//
// static Stream<String> broken(Path path) throws IOException {
//     try (Stream<String> lines = Files.lines(path)) {
//         return lines.filter(s -> !s.isBlank());
//     }
// }
//
// Người gọi tiêu thụ stream sau khi close -> có thể gặp lỗi.
~~~

Nếu muốn cho người gọi xử lý Stream, hợp đồng API phải quy định **ai chịu trách nhiệm close**. Một lựa chọn khác là thực hiện terminal operation trong phạm vi quản lý tài nguyên và trả giá trị đã vật chất hóa.

## 14. Short-circuit không phải hủy tác dụng phụ

`findFirst` hoặc `limit(3)` có thể giảm số phần tử cần lấy, nhưng không đồng nghĩa **hủy được tác vụ bên ngoài đã khởi động**.

Nếu lambda `map` gọi API, mở tệp hoặc thay đổi database, việc dừng pipeline không bảo đảm toàn bộ tác vụ ấy có cơ chế hoàn nguyên. Trong parallel stream, nhiều công việc có thể đã được khởi động trước khi điều kiện kết thúc được thỏa.

~~~java
// Không phù hợp làm nghiệp vụ có side effect quan trọng:
//
// boolean paid = orders.parallelStream()
//     .map(order -> chargeCreditCard(order))
//     .anyMatch(PaymentResult::successful);
~~~

Với nghiệp vụ thu tiền, bạn cần quản lý rõ **giao dịch, idempotency key, retry, hủy và kết quả từng yêu cầu**. Không nên suy ra “chỉ một khoản thu xảy ra” từ `anyMatch`.

Ý tưởng lập trình hàm ở đây là **tách quyết định thuần** (`order -> eligibility`) khỏi **thực thi tác dụng phụ** (gửi yêu cầu thanh toán). Stream phù hợp cho biến đổi, chọn lọc và tổng hợp dữ liệu; những hiệu ứng cần độ tin cậy cao nên có bước điều phối riêng.

## 15. Parallel Stream thay đổi kế hoạch duyệt

Với `parallelStream()` hoặc `.parallel()`, runtime có thể chia dữ liệu và xử lý trên nhiều luồng. Tuy nhiên:

- `parallel()` **không tự chạy pipeline** khi chưa có terminal operation.
- Thứ tự **đánh giá callback** không nhất thiết là thứ tự gặp phần tử.
- Kết quả của một số terminal operation vẫn phải tôn trọng encounter order nếu hợp đồng yêu cầu, ví dụ `toList()` trên nguồn có thứ tự; điều đó không đồng nghĩa thứ tự log.
- `findAny`, `unordered()` và một số phép giới hạn có thể được hưởng lợi từ việc không cần giữ thứ tự.
- Các thao tác stateful như `sorted`, `distinct` có thể cần thêm bộ nhớ, đồng bộ hoặc rào cản phối hợp.
- Tác dụng phụ trên cấu trúc mutable dùng chung có thể tạo race condition.

Ví dụ tránh cập nhật danh sách chung trong callback:

~~~java
import java.util.List;

// Không an toàn:
// List<Integer> output = new ArrayList<>();
// List.of(1, 2, 3).parallelStream()
//     .forEach(n -> output.add(n * 2));

// Nên để Stream thu thập kết quả:
List<Integer> output = List.of(1, 2, 3).parallelStream()
        .map(n -> n * 2)
        .toList();

System.out.println(output); // [2, 4, 6]
~~~

`toList()` trả kết quả theo encounter order của nguồn có thứ tự, dù `map` có thể chạy trên các luồng khác nhau. Không dùng thứ tự `System.out.println` trong `map` để kiểm tra tính đúng của kết quả.

### Không phải cứ parallel là nhanh hơn

Với pipeline nhỏ hoặc thao tác rất rẻ, chi phí chia công việc, đồng bộ và gom kết quả có thể lớn hơn lợi ích. Với I/O chặn, dùng parallel Stream có thể tạo tác động khó đoán lên thread pool. Quyết định chạy song song cần căn cứ **khối lượng dữ liệu, chi phí phép tính, tài nguyên và đo lường thực tế**.

## 16. Khi nào dùng vòng lặp thay vì Stream?

Một vòng lặp có thể là lựa chọn tốt hơn khi:

- Cần một quy trình phức tạp với ràng buộc **thứ tự side effect** rõ ràng.
- Cần dừng, quản lý tài nguyên hoặc phục hồi lỗi theo từng bước và cơ chế Stream làm mã khó đọc.
- Phải kiểm soát rất chặt cấp phát/bộ nhớ trong đường xử lý hiệu năng cao.
- Các thao tác cần phụ thuộc dữ liệu phức tạp không phù hợp để diễn đạt bằng `map`/`filter`.

Ví dụ một phép tìm thuần bằng vòng lặp:

~~~java
import java.util.List;
import java.util.Optional;

static Optional<Integer> firstEven(List<Integer> values) {
    for (int value : values) {
        if (value % 2 == 0) {
            return Optional.of(value);
        }
    }
    return Optional.empty();
}
~~~

Phiên bản Stream:

~~~java
static Optional<Integer> firstEvenStream(List<Integer> values) {
    return values.stream()
            .filter(value -> value % 2 == 0)
            .findFirst();
}
~~~

Cả hai biểu diễn cùng ý nghĩa khi `values` hợp lệ, không bị sửa trong lúc duyệt và có encounter order. Stream làm nổi bật **điều kiện chọn và kết quả cần tìm**; vòng lặp có thể dễ đọc hơn khi thuật toán cần nhiều bước quản lý trạng thái hoặc xử lý lỗi.

**Đừng xem Stream là định nghĩa của lập trình hàm.** Nó chỉ là một API hỗ trợ phong cách khai báo trên dữ liệu; tư duy quan trọng là các phép biến đổi thuần, bất biến và ngữ nghĩa rõ ràng của phép hợp thành.

## 17. Kiểm thử tính lười và kiểm thử kết quả

Khi cần kiểm tra một API do mình viết có trì hoãn đến lúc terminal operation hay không, có thể dùng một bộ đếm **trong test**, nhưng không nên biến bộ đếm ấy thành một phần kết quả nghiệp vụ.

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

AtomicInteger calls = new AtomicInteger();

Stream<Integer> pipeline = List.of(1, 2, 3).stream()
        .filter(n -> {
            calls.incrementAndGet();
            return n > 1;
        });

System.out.println(calls.get()); // 0, chưa có terminal operation.

List<Integer> output = pipeline.toList();
System.out.println(output);       // [2, 3]
~~~

Thử nghiệm cho thấy **khi nào** callback có thể được gọi trong tình huống này. Nhưng không nên viết kiểm thử của một pipeline bất kỳ đòi `map` hay `peek` phải chạy đúng `N` lần, vì optimizer có thể bỏ qua những stage không ảnh hưởng kết quả.

### Kiểm thử tính đúng dựa trên dữ liệu

| Tình huống | Điều nên kiểm tra |
| --- | --- |
| Không có terminal operation | Pipeline chưa được yêu cầu tiêu thụ |
| `filter` rồi `toList` | Tập giá trị đầu ra đúng |
| `findFirst` | Phần tử đầu tiên phù hợp theo encounter order |
| `findAny` trong parallel | Kết quả thuộc tập được phép, không ép một vị trí |
| `sorted().limit(n)` | `n` giá trị đầu của tập đã sắp xếp |
| `limit(n).sorted()` | Chỉ sắp xếp tối đa `n` phần tử đầu |
| `count` với nguồn `SIZED` | Số lượng đúng; không kỳ vọng side effect trong `map` |
| Nguồn `Files.lines` | Tài nguyên được đóng khi thành công, lỗi hoặc dừng sớm |
| Pipeline song song | Kết quả hợp lệ; không phụ thuộc thứ tự log callback |

Đây là cách kiểm thử gần với **suy luận bằng ngữ nghĩa**, thay vì suy luận từ chi tiết triển khai của một phiên bản JVM cụ thể.

## 18. Các nhầm lẫn thường gặp

| Nhận định | Cách hiểu chính xác |
| --- | --- |
| “Gọi `map` là thực hiện phép ánh xạ ngay.” | `map` trả một Stream trung gian; callback thường chạy khi có terminal operation. |
| “Tạo Stream không làm gì cả.” | Các đối số ngoài lambda được đánh giá ngay; nguồn I/O có thể được mở ngay. |
| “Từng stage xử lý toàn bộ nguồn rồi mới tới stage kế.” | Stateless stages thường có thể được hợp nhất theo từng phần tử. |
| “Terminal operation luôn duyệt hết Stream.” | Short-circuit có thể dừng sớm; một số tối ưu hóa thậm chí không duyệt nguồn. |
| “`count()` luôn gọi `peek` và `map`.” | Với nguồn có kích thước biết trước, những callback không ảnh hưởng số lượng có thể bị bỏ qua. |
| “`limit(5)` luôn khiến toàn pipeline chỉ đọc 5 phần tử.” | Các bước trước như `filter` hoặc `sorted` có thể cần nhiều phần tử hơn. |
| “`sorted().limit(2)` và `limit(2).sorted()` giống nhau.” | Không, vì giới hạn đặt trước hay sau sắp xếp có ý nghĩa khác nhau. |
| “`peek` phù hợp để gửi sự kiện nghiệp vụ.” | Không, vì callback có thể bị bỏ qua hoặc thực thi khác thứ tự. |
| “Stream được dùng lại nhiều lần như List.” | Một Stream có vòng đời tiêu thụ một lần; tạo Stream mới từ nguồn khi cần. |
| “`Stream.toList()` tạo một danh sách mutable.” | Từ Java 16, danh sách trả về không cho sửa cấu trúc qua API. |
| “`Files.lines` chỉ mở file khi terminal chạy.” | Việc mở nguồn có thể xảy ra lúc gọi `Files.lines`; đọc dòng được đánh giá lười. |
| “Dừng sớm là tự hủy mọi I/O đã khởi động.” | Không; quản lý hủy và tài nguyên là trách nhiệm khác. |
| “`parallel()` tự bảo đảm nhanh hơn.” | Hiệu năng phụ thuộc kích thước dữ liệu, stage và chi phí điều phối. |
| “Dùng Stream nghĩa là mã tự động thuần.” | Lambda vẫn có thể làm I/O hoặc sửa trạng thái chia sẻ. |

## 19. Bài tập thực hành

**Bài 1 — xác định thời điểm thực thi.** Cho `Stream<Integer> s = List.of(1,2,3).stream().map(n -> n * 2)`. Ở dòng này các phép nhân đã bắt buộc được thực thi chưa? Chuyện gì thay đổi khi gọi `s.toList()`?

**Bài 2 — biểu thức nằm ngoài lambda.** Cho `map(createMapper())`, trong đó `createMapper()` ghi log rồi trả lambda. Log ở `createMapper()` xảy ra khi dựng pipeline hay khi terminal operation chạy? Còn log bên trong lambda trả về?

**Bài 3 — dừng sớm.** Với nguồn `List.of(3,5,8,10)`, gọi `anyMatch(n -> n % 2 == 0)`. Kết quả là gì? Trên pipeline tuần tự đơn giản, có cần kiểm tra `10` không?

**Bài 4 — đổi thứ tự stage.** So sánh `Stream.iterate(1,n->n+1).limit(5).filter(n->n%2==0)` với `Stream.iterate(1,n->n+1).filter(n->n%2==0).limit(5)`. Hai danh sách đầu ra là gì, và vì sao khác nhau?

**Bài 5 — stateful operation.** Với `List.of(9,1,7,3)`, tính kết quả của `sorted().limit(2)` và `limit(2).sorted()`. Vì sao pipeline đầu có thể phải xem nhiều phần tử nguồn hơn?

**Bài 6 — lỗi về `peek`.** Một hệ thống đặt `sendEmail(order)` trong `peek` rồi gọi `count()`. Tại sao không thể dựa vào nó để bảo đảm gửi một email cho mỗi đơn hàng?

**Bài 7 — dùng lại Stream.** Sau khi `stream.findFirst()`, có thể gọi `stream.toList()` trên cùng một biến không? Viết lại bằng cách tạo Stream mới từ cùng nguồn `List`.

**Bài 8 — source I/O.** Phân biệt thời điểm mở tệp và thời điểm tiêu thụ dòng khi dùng `Files.lines(path)`. Viết `try-with-resources` để chỉ lấy ba dòng không rỗng mà vẫn đóng tài nguyên.

**Bài 9 — song song.** Tại sao `parallelStream().forEach(sharedArrayList::add)` nguy hiểm? Thay bằng cách nào để thu thập kết quả? Có thể dựa vào thứ tự log trong `map` để kiểm tra thứ tự phần tử kết quả không?

**Bài 10 — chọn công cụ.** Viết hai phiên bản tìm số chẵn đầu tiên: một bằng vòng `for`, một bằng `stream().filter(...).findFirst()`. Nêu điều kiện để chúng tương đương về giá trị.

**Bài 11 — tối ưu hóa `count`.** Vì sao `List.of(1,2,3).stream().map(f).count()` có thể không gọi `f`? Nếu `f` ghi audit bắt buộc, nên chuyển logic này đến đâu?

**Bài 12 — nguồn vô hạn.** Tạo năm số đầu từ `Stream.iterate(1,n->n+1)`. Điều gì có thể xảy ra nếu bỏ `limit(5)` rồi gọi `toList()`? Khi dùng `takeWhile`, kết quả phụ thuộc điều kiện dừng như thế nào?

**Gợi ý đối chiếu:** Bài 1: chưa bắt buộc gọi mapper ở lúc tạo pipeline; terminal tiêu thụ để tạo kết quả. Bài 2: `createMapper()` chạy ngay; thân lambda chạy khi được yêu cầu tiêu thụ và không bị bỏ qua. Bài 3: `true`, có thể dừng ở `8`. Bài 4: `[2,4]` và `[2,4,6,8,10]`. Bài 5: `[1,3]` và `[1,9]`; `sorted` cần xét các phần tử khác. Bài 6: `count` có thể bỏ `peek`; tách audit thành I/O có hợp đồng riêng. Bài 7: không; phải tạo Stream mới. Bài 8: `Files.lines` mở nguồn, các dòng được lấy khi tiêu thụ; dùng `try-with-resources`. Bài 9: race condition, dùng `map(...).toList()`, không dựa thứ tự callback. Bài 10: cùng nguồn có thứ tự, predicate tương đương, không mutation can thiệp. Bài 11: tối ưu từ kích thước nguồn; audit không thuộc callback trung gian. Bài 12: có thể không kết thúc/kiệt tài nguyên; điều kiện `limit`/`takeWhile` phải khiến nguồn được kết thúc hữu hạn.

---

**Ghi nhớ:** Trong Java Stream API, **các thao tác trung gian thường trì hoãn xử lý phần tử**, và **terminal operation** là nơi việc tiêu thụ pipeline thường bắt đầu. Nhưng một terminal có thể kết thúc sớm, các stateful stages có thể cần đệm nhiều phần tử, và optimizer có thể bỏ qua callback không ảnh hưởng kết quả. Vì thế, cần phân biệt **lúc dựng pipeline**, **lúc mở nguồn tài nguyên**, **lúc duyệt phần tử** và **lúc đóng nguồn**. Hãy giữ callback biến đổi dữ liệu càng thuần càng tốt, đừng đặt tác dụng phụ bắt buộc trong `peek`/`map`, và chọn Stream hay vòng lặp dựa trên độ rõ nghĩa cùng hợp đồng thực thi.
