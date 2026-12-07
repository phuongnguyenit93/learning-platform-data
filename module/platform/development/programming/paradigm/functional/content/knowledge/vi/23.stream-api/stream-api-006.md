# limit, skip, takeWhile và dropWhile trong xử lý dãy

Khi xử lý một dãy dữ liệu bằng **Java Stream API**, ta thường không cần toàn bộ các phần tử. Một trang kết quả chỉ hiển thị 20 bản ghi; một bộ đọc nhật ký cần bỏ qua những sự kiện đã xử lý; một dòng số tăng dần chỉ cần lấy dữ liệu trước một ngưỡng; một thuật toán muốn bỏ qua phần khởi đầu chưa hợp lệ rồi xử lý mọi phần còn lại.

Bốn thao tác trung gian đặc biệt hữu ích trong các trường hợp ấy là **`limit`, `skip`, `takeWhile` và `dropWhile`**. Cả bốn đều biến đổi luồng phần tử, nhưng chúng **không có cùng ý nghĩa**:

- `limit(n)` lấy tối đa **`n` phần tử đầu**.
- `skip(n)` bỏ **`n` phần tử đầu**, rồi giữ phần còn lại.
- `takeWhile(predicate)` lấy **tiền tố liên tiếp** còn thỏa điều kiện và dừng ở điểm điều kiện không còn đúng, đối với luồng có thứ tự.
- `dropWhile(predicate)` bỏ **tiền tố liên tiếp** còn thỏa điều kiện rồi giữ toàn bộ phần tiếp theo, đối với luồng có thứ tự.

Sự khác nhau giữa **“lấy/bỏ theo số lượng”** và **“lấy/bỏ theo tiền tố thỏa điều kiện”** là trọng tâm của bài. Nếu nhầm `takeWhile` với `filter`, hoặc áp dụng `dropWhile` lên một nguồn không có thứ tự, chương trình có thể trả một tập kết quả hoàn toàn khác dự kiến dù vẫn biên dịch.

Bài học nằm trong chương **Stream API** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ kết nối ngữ nghĩa của bốn phép toán với tư duy **biến đổi dữ liệu qua hàm**, **lazy evaluation**, **hàm thuần**, **thứ tự quan sát tác dụng phụ**, các quy luật hợp thành và đánh đổi khi tối ưu Java Stream trong hệ thống thật.

Ví dụ sử dụng **Java 17**. `limit`/`skip` có từ Java 8; `takeWhile`/`dropWhile` được thêm ở **Java 9**. Những ví dụ sử dụng `Stream.toList()` cần Java 16 trở lên. Mỗi đoạn mã minh họa một ý riêng; khi ghép vào một tệp Java, hãy đặt `import` và phạm vi lớp/phương thức phù hợp.

## 1. Stream là một phép tính có nguồn, các bước trung gian và điểm tiêu thụ

Một pipeline Stream thường gồm:

~~~text
Nguồn dữ liệu
    │
    ▼
filter / map / limit / skip / takeWhile / dropWhile
    │
    ▼
Terminal operation: toList / count / sum / findFirst ...
    │
    ▼
Giá trị kết quả
~~~

Ví dụ:

~~~java
import java.util.List;

class FirstFourSquares {
    static List<Integer> run() {
        return List.of(1, 2, 3, 4, 5, 6, 7).stream()
            .map(n -> n * n)
            .limit(4)
            .toList();
    }
}

// Kết quả: [1, 4, 9, 16]
~~~

`map` và `limit` là **intermediate operations**: chúng xây dựng pipeline, chưa tự lấy mọi phần tử để trả danh sách. `toList()` là **terminal operation**: nó yêu cầu phần tử để tạo kết quả.

Đa số thao tác trung gian của Stream được **đánh giá lười** (*lazy*): công việc của callback được thực hiện khi terminal operation cần dữ liệu. Vì vậy, câu hỏi “pipeline xử lý bao nhiêu phần tử?” không chỉ phụ thuộc vào nguồn mà còn phụ thuộc **phép toán ở cuối**, thứ tự các bước và việc luồng có encounter order hay không.

### Encounter order là gì?

**Encounter order** là thứ tự mà nguồn hoặc pipeline quy định cho các phần tử:

~~~java
import java.util.List;

List<Integer> numbers = List.of(5, 1, 8, 2);
List<Integer> result = numbers.stream().toList();

System.out.println(result); // [5, 1, 8, 2]
~~~

Stream tạo từ `List` thường có encounter order theo vị trí phần tử. Stream tạo từ một nguồn như `HashSet` không có cam kết encounter order như danh sách. Những thao tác xử lý **tiền tố** cần chú ý điều này: **“đầu dãy” chỉ có ý nghĩa ổn định khi nguồn/pipeline quy định thứ tự phù hợp**.

## 2. limit(n): lấy tối đa n phần tử đầu

`limit(long maxSize)` trả một Stream chỉ chứa **tối đa `maxSize` phần tử đầu** của dòng có thứ tự:

~~~java
import java.util.List;

class LimitExamples {
    static void demo() {
        List<Integer> values = List.of(10, 20, 30, 40, 50);

        System.out.println(values.stream().limit(3).toList());
        // [10, 20, 30]

        System.out.println(values.stream().limit(20).toList());
        // [10, 20, 30, 40, 50]

        System.out.println(values.stream().limit(0).toList());
        // []
    }
}
~~~

Các điểm quan trọng:

1. `limit(3)` không thêm phần tử nếu nguồn chỉ có hai phần tử: kết quả có **tối đa ba**, không phải luôn đúng ba.
2. `limit(0)` tạo luồng kết quả rỗng.
3. `limit(-1)` không hợp lệ và ném `IllegalArgumentException`.
4. Với **ordered stream**, kết quả là **tiền tố theo encounter order**. Với **unordered stream**, chỉ nên dựa vào giới hạn số lượng, không dựa vào danh tính của “ba phần tử đầu”.

~~~java
import java.util.stream.IntStream;

class LimitPrimitive {
    static void demo() {
        int[] selected = IntStream.rangeClosed(1, 10)
            .limit(4)
            .toArray();

        System.out.println(java.util.Arrays.toString(selected));
        // [1, 2, 3, 4]
    }
}
~~~

`limit` hoạt động cả với `Stream<T>`, `IntStream`, `LongStream` và `DoubleStream`; nó không buộc ta phải boxing primitive thành wrapper.

### limit là thao tác trung gian có khả năng dừng sớm

Khi cần đúng năm phần tử từ một nguồn rất dài, `limit(5)` có thể giúp **không cần tiêu thụ toàn bộ nguồn**. Trong thuật ngữ Stream API, `limit` là **stateful short-circuiting intermediate operation**.

Điều này **không bảo đảm** callback phía trước sẽ được gọi **chính xác năm lần** trong mọi pipeline: triển khai có thể tối ưu, phần tử có thể bị `filter` loại, một số nguồn có kích thước biết trước có thể cho phép tối ưu mạnh, và pipeline song song có thể đánh giá vượt nhu cầu rồi bỏ kết quả. Hãy tin **kết quả và hợp đồng Stream**, không dựa vào số lần callback có tác dụng phụ.

## 3. skip(n): bỏ n phần tử đầu

`skip(long n)` loại bỏ **`n` phần tử đầu** của ordered stream, rồi cho các phần tử còn lại đi tiếp.

~~~java
import java.util.List;

class SkipExamples {
    static void demo() {
        List<String> stages = List.of(
            "draft", "review", "approved", "released"
        );

        System.out.println(stages.stream().skip(2).toList());
        // [approved, released]

        System.out.println(stages.stream().skip(0).toList());
        // [draft, review, approved, released]

        System.out.println(stages.stream().skip(100).toList());
        // []
    }
}
~~~

Giống `limit`, đối số âm không hợp lệ:

~~~java
import java.util.stream.Stream;

try {
    Stream.of(1, 2, 3).skip(-2);
} catch (IllegalArgumentException ex) {
    System.out.println("Số lượng cần bỏ không được âm");
}
~~~

**“Bỏ” không có nghĩa là “xóa khỏi nguồn”.** Với một danh sách bất biến hoặc một mảng thông thường, `skip` chỉ định phần nào của pipeline được chuyển tiếp; nó không sửa collection đầu vào.

~~~java
import java.util.List;

List<Integer> original = List.of(1, 2, 3, 4);
List<Integer> suffix = original.stream().skip(2).toList();

System.out.println(suffix);   // [3, 4]
System.out.println(original); // [1, 2, 3, 4]
~~~

### skip không phải phép tìm kiếm theo nội dung

`skip(2)` bỏ hai phần tử bất kể **giá trị** của chúng. Nếu ý định là “bỏ mọi số âm ở đầu” thì cần một điều kiện theo tiền tố, không phải một số lượng cố định. Ta sẽ sử dụng `dropWhile` cho nhu cầu đó ở mục 6.

## 4. Kết hợp skip và limit để tạo một trang kết quả

Một ứng dụng đơn giản của hai phép toán là phân trang một dãy đã có thứ tự:

~~~java
import java.util.List;

class PagingExample {
    static void demo() {
        List<String> codes = List.of(
            "A", "B", "C", "D", "E", "F", "G", "H"
        );

        List<String> page = codes.stream()
            .skip(3)
            .limit(3)
            .toList();

        System.out.println(page); // [D, E, F]
    }
}
~~~

Với **chỉ số trang bắt đầu từ 0**:

\[
\operatorname{offset} = \operatorname{pageIndex}\times \operatorname{pageSize}
\]

Sau đó:

\[
\operatorname{page}(source)
= source.\operatorname{skip}(offset).\operatorname{limit}(pageSize)
\]

Hàm có tên giúp kiểm soát tham số:

~~~java
import java.util.List;

class Paging {
    static <T> List<T> page(
        List<T> items,
        long pageIndex,
        long pageSize
    ) {
        if (pageIndex < 0 || pageSize <= 0) {
            throw new IllegalArgumentException(
                "pageIndex >= 0 and pageSize > 0 are required"
            );
        }

        long offset = Math.multiplyExact(pageIndex, pageSize);

        return items.stream()
            .skip(offset)
            .limit(pageSize)
            .toList();
    }

    static void demo() {
        List<Integer> values = List.of(0, 1, 2, 3, 4, 5, 6);
        System.out.println(page(values, 0, 3)); // [0, 1, 2]
        System.out.println(page(values, 1, 3)); // [3, 4, 5]
        System.out.println(page(values, 2, 3)); // [6]
    }
}
~~~

`Math.multiplyExact` phát hiện tràn `long`; nếu tích vượt phạm vi, nó ném `ArithmeticException`, một trường hợp cần đưa về lỗi đầu vào phù hợp tại ranh giới API. `pageSize` có thể cần **giới hạn tối đa** để tránh yêu cầu trả quá nhiều dữ liệu.

### Phân trang phải dựa trên một thứ tự ổn định

Nếu tập dữ liệu không có thứ tự xác định, “trang 2” không có ý nghĩa ổn định. Nếu nguồn đang thay đổi giữa các lần gọi, offset pagination cũng có thể **bỏ sót hoặc lặp phần tử** dù Stream xử lý chính xác từng snapshot.

Ví dụ một danh sách mới chèn phần tử vào đầu giữa lúc người dùng tải trang 1 và trang 2: offset của những phần tử cũ sẽ dịch chuyển. Cần **snapshot, khóa sắp xếp nhất quán hoặc cursor/keyset pagination** nếu ứng dụng cần phân trang ổn định giữa các lần đọc.

**Quan trọng:** `list.stream().skip(...).limit(...)` là cách cắt dữ liệu **đã ở trong bộ nhớ**. Nếu bản ghi nằm trong database, nên cân nhắc đẩy phân trang và sắp xếp vào truy vấn; tải hàng triệu dòng rồi `skip` trong Java không phải tối ưu I/O.

## 5. takeWhile(predicate): lấy một tiền tố liên tiếp

`takeWhile` được thêm ở **Java 9**. Trên **ordered stream**, nó trả **tiền tố dài nhất** có các phần tử liên tiếp từ đầu thỏa `predicate`. Khi gặp phần tử đầu tiên **không thỏa**, phần tử đó và tất cả phần tử ở sau **không nằm trong kết quả**.

~~~java
import java.util.List;

class TakeWhileExample {
    static void demo() {
        List<Integer> samples = List.of(1, 2, 3, 9, 4, 5);

        System.out.println(
            samples.stream().takeWhile(n -> n < 6).toList()
        );
        // [1, 2, 3]
    }
}
~~~

Phần tử `9` làm điều kiện `n < 6` thất bại. Dù các phần tử `4` và `5` ở sau vẫn thỏa điều kiện, `takeWhile` **không đưa chúng vào kết quả**.

### Tiền tố, không phải toàn bộ phần tử hợp lệ

Sự khác biệt với `filter`:

~~~java
import java.util.List;

List<Integer> values = List.of(1, 2, 3, 9, 4, 5);

List<Integer> prefix = values.stream()
    .takeWhile(n -> n < 6)
    .toList();

List<Integer> selected = values.stream()
    .filter(n -> n < 6)
    .toList();

System.out.println(prefix);   // [1, 2, 3]
System.out.println(selected); // [1, 2, 3, 4, 5]
~~~

**`takeWhile` trả lời “đi được bao xa từ đầu khi điều kiện vẫn đúng?”**, còn **`filter` trả lời “những phần tử nào thỏa điều kiện ở bất kỳ vị trí nào?”**.

### Ba tình huống biên

~~~java
import java.util.stream.IntStream;

System.out.println(
    IntStream.of(2, 3, 4).takeWhile(n -> n < 10)
        .boxed().toList()
); // [2, 3, 4]: tất cả đều thỏa.

System.out.println(
    IntStream.of(20, 3, 4).takeWhile(n -> n < 10)
        .boxed().toList()
); // []: phần tử đầu tiên đã không thỏa.

System.out.println(
    IntStream.empty().takeWhile(n -> n < 10)
        .boxed().toList()
); // []: nguồn rỗng.
~~~

`takeWhile` là **stateful short-circuiting intermediate operation** đối với mô hình Stream. Trên nguồn ordered, nó hữu ích khi điều kiện mô tả một **ranh giới của dãy**.

## 6. dropWhile(predicate): bỏ một tiền tố liên tiếp

`dropWhile` cũng có từ Java 9. Trên **ordered stream**, nó bỏ **tiền tố dài nhất** liên tiếp từ đầu còn thỏa điều kiện, rồi **giữ tất cả phần tử còn lại**, kể cả những phần tử về sau lại thỏa điều kiện.

~~~java
import java.util.List;

class DropWhileExample {
    static void demo() {
        List<Integer> samples = List.of(1, 2, 3, 9, 4, 5);

        System.out.println(
            samples.stream().dropWhile(n -> n < 6).toList()
        );
        // [9, 4, 5]
    }
}
~~~

`dropWhile` bỏ `1,2,3`. Khi gặp `9`, nó **ngừng bỏ theo điều kiện**, nhưng **không loại riêng từng phần tử vi phạm về sau**: mọi phần tử sau điểm chuyển đều được giữ, bao gồm `4` và `5`.

### So sánh với filter phủ định

~~~java
import java.util.List;

List<Integer> data = List.of(1, 2, 3, 9, 4, 5);

System.out.println(
    data.stream().dropWhile(n -> n < 6).toList()
); // [9, 4, 5]

System.out.println(
    data.stream().filter(n -> n >= 6).toList()
); // [9]
~~~

`filter(n -> n >= 6)` loại **mọi phần tử nhỏ hơn 6** ở bất kỳ vị trí nào, còn `dropWhile(n -> n < 6)` chỉ bỏ **đoạn đầu**.

### Ba tình huống biên

~~~java
import java.util.stream.IntStream;

System.out.println(
    IntStream.of(1, 2, 3).dropWhile(n -> n < 10)
        .boxed().toList()
); // []: bỏ cả nguồn.

System.out.println(
    IntStream.of(20, 1, 2).dropWhile(n -> n < 10)
        .boxed().toList()
); // [20, 1, 2]: phần tử đầu không thỏa.

System.out.println(
    IntStream.empty().dropWhile(n -> n < 10)
        .boxed().toList()
); // []: nguồn rỗng.
~~~

`dropWhile` là **stateful intermediate operation**, nhưng **không nên đồng nhất nó với khả năng dừng sớm toàn pipeline như `takeWhile`**. Nó còn có thể cần chuyển tiếp toàn bộ phần đuôi khi terminal operation yêu cầu, và trên một nguồn mà tất cả phần tử đều khớp, nó phải duyệt để xác định có phần tử kết thúc tiền tố hay không.

## 7. takeWhile và dropWhile chia một ordered stream thành hai phần

Với một dãy có thứ tự cố định `xs` và một predicate `p` **thuần, xác định**, ta có thể định nghĩa:

\[
\begin{aligned}
\text{prefix} &= \operatorname{takeWhile}(p,\ xs)\\
\text{suffix} &= \operatorname{dropWhile}(p,\ xs)
\end{aligned}
\]

Với dãy **hữu hạn**:

\[
xs = \text{prefix}\mathbin{+\!\!+}\text{suffix}
\]

Trong đó `++` là phép nối danh sách. Chỗ cắt chính là **phần tử đầu tiên không thỏa `p`**:

~~~text
           Các phần tử có thứ tự
     1 ── 2 ── 3 ── 9 ── 4 ── 5
     └───────┘    └───────────┘
      takeWhile       dropWhile
       n < 6           n < 6
~~~

Ví dụ kiểm tra bằng Java:

~~~java
import java.util.ArrayList;
import java.util.List;

class PrefixPartition {
    static void demo() {
        List<Integer> source = List.of(1, 2, 3, 9, 4, 5);

        List<Integer> prefix = source.stream()
            .takeWhile(n -> n < 6)
            .toList();

        List<Integer> suffix = source.stream()
            .dropWhile(n -> n < 6)
            .toList();

        List<Integer> reconstructed = new ArrayList<>(prefix);
        reconstructed.addAll(suffix);

        System.out.println(reconstructed.equals(source)); // true
    }
}
~~~

**Tại sao phải gọi `source.stream()` hai lần?** Một đối tượng Stream đã được tiêu thụ bởi terminal operation không được dùng lại. Muốn lấy cả tiền tố và hậu tố qua hai phép toán độc lập, ta tạo **hai stream mới từ cùng snapshot dữ liệu** hoặc xây dựng một bộ phân chia một lượt có hợp đồng rõ ràng.

Nếu nguồn là một hàng đợi đang thay đổi, một kết nối đọc một lần hoặc một luồng sự kiện sống, không nên giả định hai lần tạo Stream quan sát **chính xác cùng một dãy**. Tính chất tái tạo ở trên yêu cầu **cùng dãy có thứ tự và cùng predicate xác định**.

### Dùng điều kiện nào để cắt?

Một ví dụ hay gặp là dữ liệu đã sắp xếp theo thời gian:

~~~text
08:00, 08:10, 08:30, 09:00, 09:05
                ↑
       Ranh giới 08:30
~~~

Khi các bản ghi được sắp xếp **tăng dần**, `takeWhile(time < 08:30)` lấy những bản ghi trước mốc; `dropWhile(time < 08:30)` lấy phần bắt đầu từ mốc. Nếu thứ tự bị đảo hoặc có bản ghi đến muộn, kết quả không còn là “tất cả bản ghi trước/sau mốc” theo ý nghĩa tập hợp.

## 8. filter và takeWhile chỉ tương đương trong điều kiện phù hợp

Với **một dãy tăng dần theo giá trị** và predicate `n < bound`, mọi phần tử khớp sẽ đứng trước phần tử không khớp. Khi đó:

~~~java
import java.util.stream.IntStream;

int[] taken = IntStream.rangeClosed(1, 10)
    .takeWhile(n -> n < 6)
    .toArray();

int[] filtered = IntStream.rangeClosed(1, 10)
    .filter(n -> n < 6)
    .toArray();

System.out.println(java.util.Arrays.equals(taken, filtered));
// true: cùng [1, 2, 3, 4, 5]
~~~

Nhưng **đây là tính chất của dữ liệu và predicate**, không phải luật tổng quát của Stream. Ví dụ:

~~~java
import java.util.List;

List<Integer> unsorted = List.of(1, 2, 9, 3, 4);

System.out.println(
    unsorted.stream().takeWhile(n -> n < 6).toList()
); // [1, 2]

System.out.println(
    unsorted.stream().filter(n -> n < 6).toList()
); // [1, 2, 3, 4]
~~~

Hãy dùng `takeWhile` khi **điểm cắt có ý nghĩa theo thứ tự**. Dùng `filter` khi muốn **kiểm tra độc lập từng phần tử**. Nếu một tập hợp không bảo đảm thứ tự nhưng yêu cầu lọc theo điều kiện, `filter` thường thể hiện mục đích đúng hơn.

### takeWhile không tự sắp xếp dữ liệu

`takeWhile(n -> n < 6)` không có nghĩa “lấy mọi phần tử nhỏ hơn 6 và xếp lên trước”. Nó **chỉ quan sát dãy theo thứ tự hiện có**.

Khi nguồn hữu hạn và thực sự cần xử lý theo thứ tự tăng dần, có thể sắp xếp có chủ đích:

~~~java
import java.util.List;

List<Integer> selected = List.of(9, 2, 4, 1, 8).stream()
    .sorted()
    .takeWhile(n -> n < 6)
    .toList();

System.out.println(selected); // [1, 2, 4]
~~~

Tuy nhiên, `sorted()` là thao tác **stateful** thường cần thu thập dữ liệu trước khi trả kết quả sắp xếp. Với nguồn vô hạn, đặt `sorted()` trước `takeWhile` **có thể khiến pipeline không cho ra kết quả**, vì không thể sắp xếp toàn bộ một dãy vô hạn thông thường.

## 9. Lazy evaluation: pipeline không chạy tại lúc khai báo

~~~java
import java.util.List;
import java.util.stream.Stream;

class LazyPipeline {
    static void demo() {
        List<String> trace = new java.util.ArrayList<>();

        Stream<Integer> pipeline = Stream.of(1, 2, 3, 4)
            .map(n -> {
                trace.add("map:" + n);
                return n * 2;
            })
            .limit(2);

        System.out.println(trace); // []

        List<Integer> result = pipeline.toList();

        System.out.println(result); // [2, 4]
        System.out.println(trace);  // Quan sát thực nghiệm; đừng dùng làm hợp đồng nghiệp vụ.
    }
}
~~~

Trước `toList()`, các callback `map` chưa chạy vì pipeline chưa có terminal operation. Trong một pipeline tuần tự đơn giản với nguồn như trên, ta thường thấy các bước được kéo theo nhu cầu của `limit(2)`. Nhưng **không được dựa vào số lần thực thi callback có hiệu ứng làm hợp đồng**: Stream API cho phép tối ưu một số giai đoạn, còn pipeline có trạng thái hoặc song song có thể đánh giá khác.

`trace.add(...)` là **tác dụng phụ** chỉ để quan sát khi học. Trong mã nghiệp vụ, callback của `map` nên chỉ tạo giá trị mới từ dữ liệu đầu vào. Nếu việc ghi log hay phát sự kiện bắt buộc, hãy đặt nó ở một ranh giới I/O được điều phối rõ.

### Một Stream chỉ dành cho một lần tiêu thụ

~~~java
import java.util.stream.Stream;

Stream<Integer> stream = Stream.of(1, 2, 3);
long count = stream.limit(2).count(); // 2

// Không được sử dụng lại cùng stream:
// stream.skip(1).toList();
// Có thể ném IllegalStateException vì pipeline đã được tiêu thụ.
~~~

Nếu nguồn là một `List` hoặc mảng có thể đọc lại, tạo Stream **mới** cho lần xử lý tiếp theo. Nếu nguồn là tài nguyên chỉ đọc một lần, hãy lựa chọn pipeline hoặc cơ chế lưu kết quả phù hợp trước khi tiêu thụ.

## 10. Dãy vô hạn: limit và takeWhile giúp tạo kết quả hữu hạn

Một luồng có thể có **số phần tử không giới hạn**. Java cung cấp `Stream.iterate`, `IntStream.iterate` và `Stream.generate` để mô tả các nguồn như vậy.

### limit chặn theo số lượng

~~~java
import java.util.stream.IntStream;

int[] firstFive = IntStream.iterate(1, n -> n + 1)
    .limit(5)
    .toArray();

System.out.println(java.util.Arrays.toString(firstFive));
// [1, 2, 3, 4, 5]
~~~

Nguồn `iterate(1, n -> n + 1)` về mặt ý tưởng sinh số liên tiếp không có điểm dừng do nguồn quy định. `limit(5)` chỉ yêu cầu phần cần thiết để có tối đa năm phần tử đầu.

### takeWhile chặn theo giá trị

~~~java
import java.util.stream.IntStream;

int[] beforeSix = IntStream.iterate(1, n -> n + 1)
    .takeWhile(n -> n < 6)
    .toArray();

System.out.println(java.util.Arrays.toString(beforeSix));
// [1, 2, 3, 4, 5]
~~~

Ở đây điều kiện sẽ trở thành `false` tại `6`, nên phép lấy tiền tố kết thúc. **Điều kiện phải thật sự có điểm kết thúc trên dãy đang dùng** nếu muốn terminal operation hoàn thành.

### Có thể dùng iterate có điều kiện của Java 9

~~~java
import java.util.stream.IntStream;

int[] bounded = IntStream.iterate(
    1,
    n -> n < 6,
    n -> n + 1
).toArray();

System.out.println(java.util.Arrays.toString(bounded));
// [1, 2, 3, 4, 5]
~~~

Overload ba đối số này tự mô tả **một nguồn hữu hạn có điều kiện dừng**. `takeWhile` hữu ích khi nguồn đã được cung cấp từ nơi khác hoặc pipeline cần cắt theo điều kiện tại một giai đoạn.

### Chú ý đến tràn số ở nguồn không giới hạn

`IntStream.iterate(1, n -> n + 1)` dùng số nguyên `int`; nếu chạy đủ lâu, phép cộng có thể tràn. Ví dụ nhỏ phía trên kết thúc trước thời điểm đó. Với một dãy số dài về mặt nghiệp vụ, hãy xác định giới hạn và kiểu số đúng; “vô hạn” của Stream không biến `int` thành số nguyên toán học không giới hạn.

## 11. dropWhile trên nguồn vô hạn có thể không bao giờ trả phần tử

`dropWhile` phải **tìm phần tử đầu tiên không thỏa** để bắt đầu chuyển dữ liệu xuống phía sau. Trên một nguồn tăng dần, nó có thể hoạt động hữu ích:

~~~java
import java.util.stream.IntStream;

int[] selected = IntStream.iterate(1, n -> n + 1)
    .dropWhile(n -> n < 100)
    .limit(3)
    .toArray();

System.out.println(java.util.Arrays.toString(selected));
// [100, 101, 102]
~~~

`dropWhile(n -> n < 100)` bỏ 99 phần tử đầu, rồi `limit(3)` chỉ lấy ba phần tử sau điểm cắt.

Nhưng có một trường hợp nguy hiểm:

~~~java
import java.util.stream.IntStream;

// Không chạy trong bài thực hành thông thường:
// IntStream.generate(() -> 1)
//     .dropWhile(n -> n == 1)
//     .limit(3)
//     .toArray();
~~~

Nguồn liên tục tạo `1`, mọi phần tử đều thỏa điều kiện cần bỏ. `dropWhile` sẽ **không bao giờ tìm được phần tử đầu tiên được giữ**, nên `limit(3)` ở phía sau **không thể cứu** pipeline để tạo ba phần tử.

Tương tự:

~~~java
import java.util.stream.IntStream;

// Không chạy: takeWhile luôn true trên nguồn vô hạn.
// IntStream.iterate(1, n -> n + 1)
//     .takeWhile(n -> true)
//     .count();
~~~

Trong thiết kế Stream từ nguồn có thể vô hạn, cần biết liệu **điều kiện dừng có thật sự đạt được**, và phép toán ở phía sau có thể dừng sớm hay không. Một terminal operation đòi hỏi toàn bộ dữ liệu không thể trả về nếu pipeline không có biên kết thúc hữu hạn phù hợp.

## 12. Thứ tự các thao tác thay đổi kết quả

Phép hợp thành trong Stream thường **không giao hoán**: đặt `skip`, `limit`, `filter` hoặc `takeWhile` ở vị trí khác nhau có thể làm thay đổi kết quả.

### limit rồi skip khác skip rồi limit

~~~java
import java.util.stream.IntStream;

System.out.println(
    IntStream.rangeClosed(1, 8)
        .limit(4)
        .skip(2)
        .boxed().toList()
); // [3, 4]

System.out.println(
    IntStream.rangeClosed(1, 8)
        .skip(2)
        .limit(4)
        .boxed().toList()
); // [3, 4, 5, 6]
~~~

Diễn giải:

- `limit(4).skip(2)`: trước tiên **giới hạn trong bốn phần tử**, rồi bỏ hai phần đầu của nhóm ấy.
- `skip(2).limit(4)`: trước tiên bỏ hai phần tử đầu toàn nguồn, sau đó **lấy bốn phần tử tiếp theo**.

Với phân trang, dạng thứ hai `skip(offset).limit(size)` thường là ý định đúng.

### filter rồi limit khác limit rồi filter

~~~java
import java.util.stream.IntStream;

System.out.println(
    IntStream.rangeClosed(1, 10)
        .filter(n -> n % 2 == 0)
        .limit(3)
        .boxed().toList()
); // [2, 4, 6]

System.out.println(
    IntStream.rangeClosed(1, 10)
        .limit(3)
        .filter(n -> n % 2 == 0)
        .boxed().toList()
); // [2]
~~~

Nếu yêu cầu là “**ba số chẵn đầu tiên**”, hãy lọc trước rồi giới hạn. Nếu yêu cầu là “**trong ba phần tử đầu, lấy những số chẵn**”, hãy giới hạn trước rồi lọc.

### takeWhile trước map khác takeWhile sau map

~~~java
import java.util.stream.IntStream;

int[] first = IntStream.of(1, 2, 3, 4)
    .takeWhile(n -> n < 3)
    .map(n -> n * 10)
    .toArray();

int[] second = IntStream.of(1, 2, 3, 4)
    .map(n -> n * 10)
    .takeWhile(n -> n < 30)
    .toArray();

System.out.println(java.util.Arrays.toString(first));  // [10, 20]
System.out.println(java.util.Arrays.toString(second)); // [10, 20]
~~~

Hai ví dụ cho cùng kết quả **vì điều kiện được đổi nhất quán**. Nếu giữ nguyên predicate `n < 3` sau `map(n -> n*10)`, kết quả sẽ rỗng. Khi đổi thứ tự giai đoạn, cần xét **kiểu, giá trị và tính đơn điệu của phép biến đổi**, không chỉ vị trí dòng mã.

### sorted trước takeWhile có thể cần xử lý toàn bộ nguồn

~~~java
import java.util.List;

List<Integer> ordered = List.of(5, 1, 4, 2, 9).stream()
    .sorted()
    .takeWhile(n -> n < 6)
    .toList();

System.out.println(ordered); // [1, 2, 4, 5]
~~~

Kết quả có vẻ chỉ gồm bốn phần tử, nhưng để bảo đảm đã sắp xếp toàn bộ nguồn hữu hạn, `sorted` nói chung phải xét phần tử ở các vị trí khác. Không nên tính chi phí bằng “số phần tử kết quả” mà quên các giai đoạn trước điểm cắt.

## 13. Ordered, unordered và parallel: khi nào tiền tố có nghĩa?

Các thao tác tiền tố dựa trên khái niệm **encounter order**. Một nguồn có thể là ordered hoặc unordered; gọi `unordered()` còn cho phép pipeline **bỏ ràng buộc thứ tự** trong những trường hợp phù hợp.

### Ordered stream: tiền tố được xác định

~~~java
import java.util.List;

List<Integer> values = List.of(1, 2, 9, 3, 4);

System.out.println(
    values.stream().takeWhile(n -> n < 6).toList()
); // [1, 2]
~~~

Vì `List` mang encounter order, `takeWhile` có nghĩa “lấy đến trước `9`”.

### Unordered stream: không có tiền tố duy nhất được bảo đảm

Trên một stream **không có encounter order**, đặc tả của `takeWhile` cho phép chọn một **tập con bất kỳ của những phần tử thỏa predicate**, không bắt buộc lấy một tiền tố nhất định. Với `dropWhile`, triển khai có thể bỏ **một tập con bất kỳ của những phần tử thỏa predicate**; những phần tử không thỏa vẫn cần được giữ.

~~~java
import java.util.List;

List<Integer> values = List.of(1, 2, 9, 3, 4);

List<Integer> unspecifiedPrefix = values.stream()
    .unordered()
    .takeWhile(n -> n < 6)
    .toList();

// Không dự đoán chính xác phần tử nào sẽ được chọn.
// Không dùng kết quả trên làm "mọi phần tử trước số 9".
~~~

Đừng giả định một lần chạy tình cờ trả `[1,2]` nghĩa là nó sẽ làm như thế ở mọi JDK, mọi cấu hình hay mọi lần chạy.

**Khi đầu bài đòi hỏi tiền tố thực sự, giữ ordered stream.** Khi đầu bài chỉ quan tâm tới một số phần tử bất kỳ và không cần thứ tự, `unordered()` có thể cho phép tối ưu tốt hơn, nhưng phải chấp nhận **kết quả lựa chọn không được xác định theo vị trí**.

### limit/skip trên unordered stream

~~~java
import java.util.List;

List<Integer> arbitraryThree = List.of(1, 2, 3, 4, 5)
    .parallelStream()
    .unordered()
    .limit(3)
    .toList();

System.out.println(arbitraryThree.size()); // 3
// Không dựa vào việc đây luôn là [1, 2, 3].
~~~

Ở đây số phần tử được giới hạn, nhưng danh tính/phân bố những phần tử được chọn không theo một encounter order đã cam kết.

### Parallel ordered streams có thể tốn kém hơn

Để lấy hoặc bỏ đúng một tiền tố trong pipeline **song song có thứ tự**, runtime phải bảo toàn ý nghĩa các phần tử đầu theo encounter order. Điều đó có thể phát sinh **đồng bộ, đệm hoặc phối hợp giữa các phần việc**, nhất là với `takeWhile`/`dropWhile`.

Nếu bỏ encounter order vẫn đúng nghiệp vụ, `unordered()` đôi khi cải thiện hiệu năng. Nhưng **đừng bỏ thứ tự chỉ để tăng tốc** nếu kết quả được dùng cho phân trang, phân tích log theo thời gian hoặc một quy tắc cần ranh giới dãy chính xác.

## 14. Callback phải không can thiệp và tránh trạng thái dùng chung

Stream API đưa ra yêu cầu quan trọng với nhiều callback: **non-interfering** (không sửa nguồn trong khi pipeline đang duyệt) và thường **stateless** (không phụ thuộc trạng thái mutable đang đổi). Khi điều kiện dừng phụ thuộc một biến thay đổi trong callback, ngữ nghĩa tiền tố trở nên khó suy luận.

Ví dụ predicate thuần:

~~~java
import java.util.function.IntPredicate;

IntPredicate beforeThreshold = n -> n < 100;
~~~

Với cùng `n` và cùng ngưỡng được giữ cố định, kết quả predicate ổn định.

Ví dụ cần tránh:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

AtomicInteger seen = new AtomicInteger();

// Không nên dùng predicate có trạng thái kiểu này để
// giả lập limit(3).
int[] values = IntStream.rangeClosed(1, 10)
    .takeWhile(n -> seen.incrementAndGet() <= 3)
    .toArray();
~~~

Ở pipeline tuần tự cụ thể, ta có thể quan sát một kết quả giống giới hạn số lượng. Nhưng predicate đã biến “giá trị có thỏa điều kiện?” thành “đây là lần gọi thứ mấy?”, phụ thuộc vào cách runtime thực thi. Khi chạy song song hoặc tối ưu pipeline, số lần và thứ tự gọi predicate **không nên được xem là hợp đồng**. Muốn giới hạn ba phần tử, dùng `limit(3)`.

### Không sửa nguồn trong lúc đang stream

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> data = new ArrayList<>(List.of(1, 2, 3, 4));

// Không nên làm:
// data.stream()
//     .filter(n -> {
//         data.remove(Integer.valueOf(n));
//         return n % 2 == 0;
//     })
//     .toList();
~~~

Sửa collection nguồn trong khi traversal có thể gây `ConcurrentModificationException` hoặc hành vi ngoài dự kiến. Muốn biến đổi dữ liệu bất biến, hãy **tạo kết quả mới** và quyết định cập nhật nguồn ở một ranh giới riêng.

### peek chỉ để quan sát/debug, không phải nơi đặt hành động bắt buộc

~~~java
import java.util.stream.IntStream;

long count = IntStream.range(0, 100)
    .peek(n -> System.out.println("seen " + n))
    .count();
~~~

Với nguồn `SIZED` và một số terminal operation như `count()`, triển khai Stream có thể xác định số lượng **mà không duyệt và gọi từng `peek`** nếu đúng hợp đồng kết quả. Vì vậy, **không dùng `peek` để tạo log nghiệp vụ bắt buộc, phát event hoặc cập nhật counter đáng tin cậy**.

Tác dụng phụ bên trong `takeWhile`/`dropWhile` cũng không nên được dùng như một bộ đếm “chắc chắn đã đọc đúng bao nhiêu phần tử”. Hãy tách **kiểm tra điều kiện** khỏi **thực thi công việc có hiệu ứng**.

## 15. Ca thực tế: cắt một dãy sự kiện theo thời gian

Giả sử ta có các sự kiện log đã được sắp theo thời gian tăng dần. Ta cần lấy các sự kiện trong khoảng **[startInclusive, endExclusive)**.

~~~java
import java.util.List;

record Event(long epochSeconds, String message) {}

class EventWindow {
    static List<Event> between(
        List<Event> eventsOrderedByTime,
        long startInclusive,
        long endExclusive
    ) {
        if (endExclusive < startInclusive) {
            throw new IllegalArgumentException("invalid interval");
        }

        return eventsOrderedByTime.stream()
            .dropWhile(e -> e.epochSeconds() < startInclusive)
            .takeWhile(e -> e.epochSeconds() < endExclusive)
            .toList();
    }

    static void demo() {
        List<Event> events = List.of(
            new Event(10, "boot"),
            new Event(20, "ready"),
            new Event(25, "connected"),
            new Event(40, "shutdown")
        );

        System.out.println(
            between(events, 20, 40).stream()
                .map(Event::message)
                .toList()
        );
        // [ready, connected]
    }
}
~~~

Diễn giải:

1. `dropWhile(e -> e.epochSeconds() < startInclusive)` bỏ các sự kiện trước mốc bắt đầu.
2. `takeWhile(e -> e.epochSeconds() < endExclusive)` giữ sự kiện từ mốc bắt đầu cho đến trước mốc kết thúc.
3. Không có phép ghi log hoặc sửa dữ liệu bên trong callback; mỗi phép biến đổi chỉ đọc giá trị.

**Điều kiện tiên quyết quan trọng:** `eventsOrderedByTime` phải **thật sự có encounter order tăng dần theo `epochSeconds`**. Tên biến không chứng minh điều đó. Nếu một sự kiện có timestamp nhỏ hơn xuất hiện sau khi pipeline gặp một sự kiện đã vượt mốc kết thúc, `takeWhile` sẽ dừng và **bỏ qua sự kiện đến muộn**.

### Nếu dữ liệu không được sắp xếp?

Nếu chỉ cần “tất cả sự kiện có timestamp trong khoảng”, bất kể thứ tự đầu vào, `filter` mới là thao tác phù hợp:

~~~java
import java.util.List;

static List<Event> betweenUnordered(
    List<Event> events,
    long startInclusive,
    long endExclusive
) {
    return events.stream()
        .filter(e ->
            e.epochSeconds() >= startInclusive &&
            e.epochSeconds() < endExclusive
        )
        .toList();
}
~~~

Nếu kết quả phải được sắp tăng dần theo timestamp, thêm `sorted(java.util.Comparator.comparingLong(Event::epochSeconds))` ở điểm phù hợp với **nguồn hữu hạn**. Chi phí sắp xếp và yêu cầu bộ nhớ cần được cân nhắc, đặc biệt khi sự kiện được lấy từ một kho dữ liệu lớn.

## 16. Ca thực tế: đọc tiếp sau một dấu mốc

Một ứng dụng xử lý sự kiện tuần tự có thể muốn bỏ những phần tử **đã xử lý**. Nếu các sự kiện đã tăng theo số thứ tự `sequence`:

~~~java
import java.util.List;

record Message(long sequence, String payload) {}

class ResumeAfter {
    static List<Message> pending(
        List<Message> ordered,
        long lastProcessed,
        int maxBatch
    ) {
        if (maxBatch < 0) {
            throw new IllegalArgumentException("maxBatch must be >= 0");
        }

        return ordered.stream()
            .dropWhile(m -> m.sequence() <= lastProcessed)
            .limit(maxBatch)
            .toList();
    }
}
~~~

Ở đây:

- `dropWhile(m -> m.sequence() <= lastProcessed)` bỏ phần đã xử lý **nằm đầu dãy**.
- `limit(maxBatch)` lấy một lô có giới hạn số phần tử.

Nếu dữ liệu đã tăng theo `sequence` và không bị trùng thứ tự theo quy tắc lưu trữ, hai phép toán có ý nghĩa “tiếp tục sau cursor”. Nếu thứ tự không được bảo đảm, `dropWhile` **không tương đương** với “lọc mọi phần tử có sequence lớn hơn cursor”.

### Stream không cung cấp cơ chế bảo đảm xử lý đúng một lần

Ví dụ trên chỉ chọn **lô phần tử để xử lý**. Nó không lưu `lastProcessed`, không xác nhận thành công, không xử lý hủy hay timeout. Khi nhiều worker đọc cùng dữ liệu hoặc một worker bị crash sau khi thực hiện hiệu ứng nhưng trước khi cập nhật cursor, có thể **xử lý trùng**.

Để đảm bảo tính đúng đắn vận hành cần thiết kế việc lưu cursor, checkpoint, idempotency key, giao dịch hoặc cơ chế hàng đợi tương ứng. **Phép toán thuần trên Stream không thay thế giao thức đồng bộ và lưu trạng thái.**

## 17. Hiệu năng: lấy ít phần tử không luôn có nghĩa duyệt ít dữ liệu

Độ phức tạp phụ thuộc **nguồn**, **thứ tự các giai đoạn**, **kiểu terminal operation** và **việc cần giữ thứ tự**.

| Pipeline | Ý nghĩa | Điểm cần cân nhắc |
| --- | --- | --- |
| `list.stream().limit(k)` | Lấy tối đa k phần tử đầu | Nguồn có thể hỗ trợ bỏ qua phần còn lại; một số tối ưu phụ thuộc đặc tính nguồn |
| `list.stream().skip(n)` | Bỏ n phần tử đầu | Có thể cần đi qua/định vị n phần tử; không phải truy vấn DB có index |
| `stream.filter(p).limit(k)` | Lấy k phần tử thỏa đầu tiên | Có thể cần xét nhiều hơn k phần tử nguồn để tìm đủ phần tử hợp lệ |
| `stream.takeWhile(p)` | Lấy tiền tố khớp điều kiện | Có thể dừng ở điểm cắt trên nguồn ordered tuần tự; phụ thuộc predicate và nguồn |
| `stream.dropWhile(p).limit(k)` | Bỏ tiền tố rồi lấy k phần tiếp | Nếu tiền tố rất dài, vẫn phải vượt qua tiền tố trước khi trả dữ liệu |
| `stream.sorted().limit(k)` | Lấy k phần tử đầu của dãy đã sắp | `sorted` có thể cần xử lý toàn bộ nguồn trước khi tạo kết quả |
| `parallelStream().skip/limit/takeWhile` | Giữ hợp đồng tiền tố khi song song | Bảo toàn encounter order có thể tạo chi phí phối hợp lớn |

### skip offset lớn không tương đương truy cập ngẫu nhiên tối ưu

~~~java
import java.util.List;

List<Integer> result = values.stream()
    .skip(1_000_000)
    .limit(20)
    .toList();
~~~

Đoạn mã chỉ diễn đạt **phải bỏ một triệu phần tử của luồng**, không cam kết thời gian `O(1)` cho mọi source. Một số `Spliterator` có hỗ trợ chia lát hiệu quả hơn, nhưng không được coi đó là khả năng chung của mọi Stream.

Nếu nguồn là dữ liệu trong database có index, hãy xét câu truy vấn theo **cursor hoặc khóa sắp xếp** thay vì tải dữ liệu lớn vào bộ nhớ rồi bỏ bằng Java. Nếu nguồn là một `ArrayList` nhỏ đã có sẵn, gọi `subList` với chỉ số đã kiểm tra có thể đơn giản hơn tạo pipeline, tùy nhu cầu dữ liệu và việc chia sẻ view.

### Cần benchmark trước khi khẳng định nhanh

Đo lường thực tế cần biết:

- Nguồn là `ArrayList`, `LinkedList`, `IntStream.range`, file hay generator?
- Nguồn đã ordered hay chưa? Có chạy `parallel()` không?
- Predicate có tốn CPU, đọc môi trường hoặc thực hiện I/O không?
- Terminal operation là `toList()`, `count()`, `findFirst()` hay phép tổng hợp khác?
- Dữ liệu phân bố thế nào: điểm cắt gần đầu, gần cuối hay không bao giờ xảy ra?

Với đường xử lý nóng, có thể dùng JMH và đo cả thời gian, cấp phát, GC. Một kết quả microbenchmark không chứng minh phương án đó tối ưu ở mọi nguồn và mọi kích thước dữ liệu.

## 18. Các luật và tính chất giúp suy luận về pipeline

Với **ordered stream hữu hạn**, cùng nguồn ổn định và các thao tác không phụ thuộc trạng thái ngoài, ta có một số trực giác hữu ích.

### Giới hạn hai lần

\[
\operatorname{limit}(a,\operatorname{limit}(b,xs))
= \operatorname{limit}(\min(a,b),xs)
\]

Với `a,b >= 0`, việc giới hạn nhiều lần tương đương giới hạn theo giá trị nhỏ hơn:

~~~java
import java.util.List;

List<Integer> source = List.of(1, 2, 3, 4, 5);

System.out.println(
    source.stream().limit(4).limit(2).toList()
); // [1, 2]
~~~

### Bỏ hai lần

Với các giá trị không âm và tổng không vượt miền `long`:

\[
\operatorname{skip}(a,\operatorname{skip}(b,xs))
= \operatorname{skip}(a+b,xs)
\]

~~~java
import java.util.List;

List<Integer> source = List.of(1, 2, 3, 4, 5, 6);

System.out.println(
    source.stream().skip(1).skip(2).toList()
); // [4, 5, 6]
~~~

Nếu tính `a+b` bằng `long` có thể tràn, hãy xác thực miền hoặc dùng `Math.addExact` trước khi thay đổi biểu thức.

### takeWhile và dropWhile là hai mặt của điểm cắt

Với nguồn ordered hữu hạn, predicate thuần và dữ liệu không đổi:

\[
xs =
\operatorname{takeWhile}(p,xs)
\mathbin{+\!\!+}
\operatorname{dropWhile}(p,xs)
\]

Đây là **luật theo giá trị**, không phải tuyên bố hai pipeline có tác dụng phụ được phép chạy hoặc gộp tùy ý. Hai phép đọc từ một nguồn sống có thể quan sát dữ liệu khác nhau; một callback có hiệu ứng có thể khiến kết quả hoặc dấu vết khác nhau.

### Không có luật giao hoán tùy ý

~~~text
limit(4) rồi skip(2) ≠ skip(2) rồi limit(4)
filter(p) rồi limit(3) ≠ limit(3) rồi filter(p)
takeWhile(p) ≠ filter(p) trên dãy tùy ý
dropWhile(p) ≠ filter(not p) trên dãy tùy ý
~~~

Những phản ví dụ đã xuất hiện ở các mục trước. Khi tái cấu trúc pipeline, phải chứng minh theo **kiểu dữ liệu, encounter order, điều kiện của predicate và terminal operation**.

## 19. Kiểm thử: kiểm tra cả ranh giới lẫn giả định về thứ tự

Các phép toán này có những trường hợp biên cần được kiểm thử rõ ràng.

### Kiểm thử limit và skip

~~~java
import java.util.List;

class StreamBoundaryTest {
    static void run() {
        List<Integer> values = List.of(1, 2, 3, 4, 5);

        if (!values.stream().limit(0).toList().isEmpty()) {
            throw new AssertionError("limit(0) should be empty");
        }
        if (!values.stream().skip(0).toList().equals(values)) {
            throw new AssertionError("skip(0) should keep data");
        }
        if (!values.stream().skip(99).toList().isEmpty()) {
            throw new AssertionError("skip beyond end should be empty");
        }
        if (!values.stream().skip(2).limit(2).toList()
                .equals(List.of(3, 4))) {
            throw new AssertionError("incorrect page");
        }
    }
}
~~~

### Kiểm thử takeWhile và dropWhile

~~~java
import java.util.List;

class PrefixBoundaryTest {
    static void run() {
        List<Integer> numbers = List.of(1, 2, 8, 3, 4);

        List<Integer> taken = numbers.stream()
            .takeWhile(n -> n < 5)
            .toList();

        List<Integer> dropped = numbers.stream()
            .dropWhile(n -> n < 5)
            .toList();

        if (!taken.equals(List.of(1, 2))) {
            throw new AssertionError("incorrect prefix");
        }
        if (!dropped.equals(List.of(8, 3, 4))) {
            throw new AssertionError("incorrect suffix");
        }
    }
}
~~~

### Thuộc tính cần thử với nhiều dãy

1. `limit(n)` trả không quá `n` phần tử.
2. `skip(n)` giữ phần tử có vị trí từ `n` trở đi khi ordered stream đủ dài.
3. `takeWhile(p)` trên ordered stream trả **một tiền tố** và tất cả phần tử trong tiền tố thỏa `p`.
4. `dropWhile(p)` trên ordered stream trả **hậu tố bắt đầu tại phần tử đầu tiên không thỏa `p`**.
5. Nối tiền tố từ `takeWhile` với hậu tố từ `dropWhile` tái tạo dãy hữu hạn ban đầu khi predicate thuần.
6. Các đối số âm của `limit` và `skip` gây lỗi.
7. Với dãy không tăng dần, `takeWhile(p)` có thể khác `filter(p)`.
8. Không kiểm thử unordered/parallel stream bằng cách đòi hỏi một thứ tự mà hợp đồng **không bảo đảm**.

Các phép kiểm thử trên xác nhận **hợp đồng giá trị**. Chúng không thay cho kiểm thử tích hợp với nguồn thực, nơi có thể gặp lỗi I/O, dữ liệu thay đổi, hủy hoặc tình huống stream không kết thúc.

## 20. Những sai lầm thường gặp

| Cách viết hoặc giả định | Vấn đề | Hướng khắc phục |
| --- | --- | --- |
| `takeWhile(p)` để lọc mọi phần tử thỏa `p` | Nó dừng sau phần tử đầu tiên không khớp trên ordered stream | Dùng `filter(p)` nếu cần mọi phần tử |
| `dropWhile(p)` như `filter(p.negate())` | Nó chỉ bỏ tiền tố khớp, không bỏ các phần tử khớp về sau | Chọn theo yêu cầu tiền tố hay toàn bộ tập |
| `limit(k).skip(offset)` để phân trang | Đã giới hạn trước khi bỏ, có thể thiếu phần tử | Thường dùng `skip(offset).limit(k)` |
| Phân trang trên `Set` unordered | Không có trang ổn định theo vị trí | Tạo/duy trì encounter order ổn định |
| Tin `limit` làm mọi pipeline chỉ xử lý k phần tử | `filter`, `sorted`, song song và nguồn có đặc tính khác | Xem toàn pipeline, đo thực tế |
| `dropWhile` trên nguồn vô hạn luôn thỏa điều kiện | Không tìm được phần tử đầu được giữ nên có thể không kết thúc | Đặt giới hạn/điều kiện dừng từ nguồn hoặc thiết kế khác |
| `sorted().takeWhile(...)` trên nguồn vô hạn | Sắp xếp toàn nguồn có thể không hoàn tất | Dùng nguồn hữu hạn hoặc logic không cần sort toàn bộ |
| `unordered().takeWhile(p)` rồi hiểu là tiền tố cố định | Không có encounter order cần giữ | Giữ ordered stream nếu phụ thuộc vị trí |
| Predicate thay đổi counter dùng chung | Kết quả phụ thuộc cách thực thi | Predicate thuần, dùng `limit` cho số lượng |
| Ghi log/gửi API trong `peek` rồi gọi `count` | Callback có thể không chạy như kỳ vọng | Điều phối hiệu ứng bên ngoài pipeline |
| Dùng lại cùng một Stream sau terminal operation | Stream đã tiêu thụ | Tạo Stream mới từ nguồn có thể đọc lại |
| `skip` lớn rồi tưởng truy cập DB hiệu quả | Đã tải dữ liệu hoặc phải vượt nhiều phần tử | Sắp xếp/phân trang ở hệ lưu trữ khi phù hợp |
| Truyền đối số âm hoặc offset tràn | Lỗi runtime hoặc dữ liệu sai | Kiểm tra miền, dùng `Math.multiplyExact` |
| Bỏ qua nguồn đang thay đổi | Trang/cursor có thể lặp hoặc bỏ sót bản ghi | Snapshot, revision, cursor và chính sách nhất quán |

Một phép biến đổi đúng về mặt cú pháp không chắc đúng **ý nghĩa nghiệp vụ**. Trước khi chọn `takeWhile` hay `dropWhile`, hãy mô tả một **dãy phản ví dụ không được sắp xếp** và hỏi kết quả mong muốn là tiền tố/hậu tố hay một tập phần tử bất kỳ.

## 21. Bài tập thực hành

Hãy tự dự đoán **thứ tự và số lượng kết quả** trước khi chạy mã. Với các bài dùng Stream, giữ callback thuần trừ khi đề yêu cầu quan sát hiệu ứng.

### Bài 1 — limit và skip trên danh sách có thứ tự

Cho `List.of("A", "B", "C", "D", "E", "F")`. Xác định kết quả của:

~~~java
values.stream().limit(3).toList();
values.stream().skip(2).toList();
values.stream().limit(3).skip(2).toList();
values.stream().skip(2).limit(3).toList();
~~~

Giải thích vì sao hai pipeline cuối không tương đương.

### Bài 2 — Phân trang có kiểm tra dữ liệu

Viết `page(List<T>, long pageIndex, long pageSize)` dùng `skip` và `limit`. Yêu cầu kiểm tra `pageIndex >= 0`, `pageSize > 0`, thêm giới hạn kích thước trang nếu cần và tránh tràn khi tính offset. Thử trang cuối **không đủ số phần tử** và trang vượt cuối nguồn.

### Bài 3 — takeWhile, filter và dãy không tăng

Với `[1, 2, 9, 3, 4, 10]` và predicate `n < 6`, so sánh `takeWhile` với `filter`. Giải thích vì sao không thể nói “`takeWhile` lấy tất cả số nhỏ hơn 6” khi dữ liệu không tăng dần.

### Bài 4 — dropWhile và phần đuôi

Với `[0, 0, 0, 5, 0, 6]`, dùng `dropWhile(n -> n == 0)`. Kết quả phải giữ **số 0 xuất hiện sau số 5**. So sánh với `filter(n -> n != 0)` và mô tả chính xác điều kiện sử dụng mỗi cách.

### Bài 5 — Hai nửa của điểm cắt

Với một danh sách số và predicate thuần, lấy `takeWhile` và `dropWhile` bằng **hai stream mới từ cùng danh sách**, rồi nối kết quả để tái tạo nguồn. Thử dãy rỗng, tất cả thỏa, phần tử đầu không thỏa và điều kiện chuyển từ đúng sang sai rồi lại đúng.

### Bài 6 — Dãy không giới hạn

Sử dụng `IntStream.iterate(1, n -> n + 1)` để tạo:

- Mười số đầu tiên bằng `limit`.
- Các số từ 100 tới 104 bằng `dropWhile` rồi `limit`.
- Các số nhỏ hơn 50 bằng `takeWhile`.

Giải thích vì sao `IntStream.generate(() -> 1).dropWhile(n -> n == 1).limit(5).toArray()` không tạo ra kết quả.

### Bài 7 — Thứ tự thao tác với filter

Từ `IntStream.rangeClosed(1, 20)`, viết hai pipeline: “lấy năm số chẵn đầu tiên” và “trong năm số đầu tiên, chỉ giữ số chẵn”. Chỉ ra nơi đặt `filter` và `limit`. Giải thích vì sao kết quả có số phần tử khác nhau.

### Bài 8 — Dữ liệu sự kiện theo thời gian

Định nghĩa record `Event(long timestamp, String message)` và một danh sách đã sắp tăng theo `timestamp`. Dùng `dropWhile` rồi `takeWhile` để lấy sự kiện thuộc khoảng `[start, end)`. Thêm một sự kiện có timestamp cũ ở **cuối danh sách**, rồi giải thích vì sao tiền đề ordered-by-time đã bị phá. Viết lại bằng `filter` nếu không thể dựa vào thứ tự.

### Bài 9 — Unordered và parallel

Tạo Stream bằng `List.of(...).parallelStream().unordered()` rồi dùng `limit(3)` và `takeWhile`. Không cố đoán danh tính phần tử trả về; hãy viết những khẳng định **đúng theo hợp đồng** của hai phép toán. Giải thích tình huống nào `unordered()` là tối ưu hợp lệ và tình huống nào nó phá nghiệp vụ.

### Bài 10 — Hiệu ứng và short-circuit

Tạo pipeline có `map` ghi dấu vết vào một danh sách, rồi `limit(3).toList()`. Quan sát kết quả trên một nguồn tuần tự; sau đó cân nhắc nguồn `SIZED` với terminal `count()` và một pipeline song song. Vì sao số lần ghi dấu vết **không nên là hợp đồng**? Thiết kế cách ghi sự kiện bắt buộc ở một ranh giới khác.

### Bài 11 — Tái cấu trúc theo luật

Với nguồn ordered hữu hạn và `a, b >= 0`, so sánh `limit(a).limit(b)` với `limit(min(a,b))`. So sánh `skip(a).skip(b)` với `skip(a+b)` sau khi kiểm tra tràn. Tìm một phản ví dụ cho `limit(a).skip(b)` và `skip(b).limit(a)`.

### Bài 12 — Đánh đổi phân trang thật

Một ứng dụng có hàng triệu bản ghi trong database, cần hiển thị từng trang 25 phần tử với thứ tự theo ID. So sánh việc tải toàn bộ về Java rồi `skip/limit` với việc phân trang ở DB. Thảo luận hiệu quả offset lớn, tính nhất quán khi thêm bản ghi, và khi nào dùng cursor/keyset pagination phù hợp.

## 22. Checklist chọn phép toán xử lý dãy

Trước khi viết pipeline, hãy lần lượt trả lời:

1. **Nguồn có encounter order không?** Nếu không, không nên nói tới “tiền tố đầu dãy” như một tập xác định.
2. **Cần giới hạn theo số lượng hay theo điều kiện?** Chọn `limit/skip` hoặc `takeWhile/dropWhile`.
3. **Điều kiện có ý nghĩa tiền tố không?** Nếu cần mọi phần tử thỏa điều kiện, dùng `filter`.
4. **Có bảo đảm dữ liệu được sắp đúng thứ tự không?** Đừng lấy tên biến hoặc giả định từ một lần chạy làm bằng chứng.
5. **Nguồn có thể vô hạn không?** Hãy bảo đảm terminal operation có điểm kết thúc; chú ý `dropWhile` trên nguồn luôn khớp.
6. **Thứ tự các giai đoạn có đúng nghiệp vụ không?** `filter`, `sorted`, `skip`, `limit` và `takeWhile` không được tự ý hoán đổi.
7. **Callback có thuần và không can thiệp vào nguồn không?** Tránh trạng thái mutable bên ngoài và hiệu ứng bắt buộc trong pipeline.
8. **Có cần parallel không?** Cân nhắc chi phí bảo toàn encounter order và correctness trước khi tối ưu.
9. **Dữ liệu nằm trong bộ nhớ hay ở hệ thống ngoài?** Đừng dùng Java `skip` để thay thế phân trang ở database khi không hợp lý.
10. **Đã thử các trường hợp biên chưa?** Nguồn rỗng, phần tử đầu sai, tất cả đúng, điểm cắt giữa dãy, offset lớn và dữ liệu không có thứ tự.

## Ghi nhớ

**`limit` và `skip` cắt dãy theo số lượng; `takeWhile` và `dropWhile` cắt dãy theo một tiền tố liên tiếp thỏa điều kiện trên nguồn có thứ tự.** `takeWhile` lấy phần trước điểm cắt, `dropWhile` giữ phần từ điểm cắt trở đi. `filter` khác cả hai vì nó xét **mọi phần tử** chứ không chỉ xác định một ranh giới trong dãy.

Các thao tác Stream là một phần của **pipeline đánh giá lười**: callback không chạy chỉ vì pipeline được khai báo, một Stream không được tái sử dụng sau terminal operation, và việc dừng sớm không bảo đảm số lần tác dụng phụ trong callback. Trên nguồn unordered hoặc parallel, không nên suy diễn về **tiền tố ổn định** ngoài những gì hợp đồng API bảo đảm.

Để dùng chúng đúng trong hệ thống thực, hãy xác định **thứ tự dữ liệu**, **điều kiện dừng**, **nghĩa vụ xử lý hiệu ứng**, **tính nhất quán của nguồn** và **chi phí của toàn pipeline**. Một hàm thuần nhỏ trong Stream có thể làm mã Java dễ suy luận hơn, nhưng không tự thay thế phân trang ở database, giao thức cursor, kiểm soát đồng thời hay yêu cầu kiểm thử vận hành.
