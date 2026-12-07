# Tính tương đương giữa thu thập tuần tự và song song

Trong Java Stream API, cùng một pipeline có thể được xử lý **tuần tự** hoặc **song song**. Ví dụ, từ danh sách giao dịch, ta có thể thu tổng số tiền, nhóm giao dịch theo trạng thái hoặc tập hợp danh sách mã đơn hàng bằng **collect**. Một yêu cầu rất quan trọng là: **đổi cách chia và kết hợp công việc không được làm sai ý nghĩa của kết quả**.

Điều này không có nghĩa hai lần chạy phải thực hiện đúng một chuỗi lời gọi callback, cùng thứ tự luồng hay cùng tốc độ. **Tính tương đương của phép thu thập** liên quan đến **giá trị kết quả theo hợp đồng của collector**, với điều kiện nguồn, hàm biến đổi và phép kết hợp đáp ứng những ràng buộc cần thiết. Một danh sách có thứ tự, một tập hợp không có thứ tự và một bản đồ nhóm dữ liệu có cách đánh giá tính tương đương khác nhau.

Bài thuộc chương **Collector** của module **FUNCTIONAL_PROGRAMMING**. Ta vận dụng tư duy pure function, dữ liệu bất biến, hàm bậc cao, phép hợp thành, quy luật đại số và suy luận về tác dụng phụ để hiểu vì sao **supplier**, **accumulator**, **combiner**, **finisher** phải phối hợp đúng. Từ đó, bạn có thể sử dụng collector chuẩn, viết collector tùy chỉnh an toàn và biết khi nào không nên mong đợi kết quả song song giống tuần tự đến từng chi tiết biểu diễn.

Các ví dụ cơ bản dùng **Java 8+**; ví dụ cần tính năng từ phiên bản mới sẽ được ghi chú riêng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích thu thập tuần tự và song song khác nhau ở **cách phân chia, tích lũy và kết hợp**.
2. Trình bày các thành phần của Collector và ý nghĩa của **identity**, **associativity** và **equivalence**.
3. Phân biệt **kết quả bằng nhau theo giá trị** với **cùng đối tượng**, **cùng thứ tự gặp phần tử**, **cùng lịch thực thi** và **cùng tác dụng phụ**.
4. Hiểu vai trò của các đặc tính **UNORDERED**, **CONCURRENT** và **IDENTITY_FINISH**.
5. Viết collector tùy chỉnh dùng accumulator mutable **được quản lý theo hợp đồng**, không chia sẻ một container ngoài pipeline.
6. Phát hiện collector hỏng vì combiner sai, identity sai, trạng thái dùng chung, hàm gộp không có tính kết hợp hoặc giả định sai về thứ tự.
7. Kiểm thử kết quả của collector trên dữ liệu tuần tự, song song, tập rỗng và nhiều cách phân hoạch khác nhau.
8. Đánh giá đánh đổi về hiệu năng, bộ nhớ, số thực, yêu cầu thứ tự và nhu cầu kiểm toán/I/O.

## 1. Cùng một ý định, hai cách thực thi

Giả sử có danh sách các khoản thanh toán, muốn tính tổng bằng **Collectors.summingLong**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<Long> amounts = Arrays.asList(120L, 80L, 300L, 50L);

long sequential = amounts.stream()
    .collect(Collectors.summingLong(Long::longValue));

long parallel = amounts.parallelStream()
    .collect(Collectors.summingLong(Long::longValue));

System.out.println(sequential); // 550
System.out.println(parallel);   // 550
~~~

Với nguồn dữ liệu ổn định và mapper không có tác dụng phụ, hai phép thu thập tính cùng một phép tổng nguyên. Đây là ví dụ đơn giản về **sự tương đương về giá trị**; nó không yêu cầu JVM tạo cùng số lượng tác vụ ở hai lần chạy.

### 1.1. Hình dung quá trình tuần tự

~~~text
Nguồn: [120, 80, 300, 50]

supplier -> bộ tích lũy ban đầu: 0

accumulate(120) -> 120
accumulate( 80) -> 200
accumulate(300) -> 500
accumulate( 50) -> 550

finisher -> 550
~~~

Một phép thu thập tuần tự có thể duyệt các phần tử và cập nhật **một vùng tích lũy do collector tạo**.

### 1.2. Hình dung quá trình song song

~~~text
Nguồn: [120, 80, 300, 50]
            /            \
       [120, 80]      [300, 50]
          |               |
       acc A = 200      acc B = 350
            \            /
             combiner
                 |
                 v
              acc = 550
                 |
               finisher
                 |
                 v
                550
~~~

Đây là **một cách phân chia minh họa**, không phải lịch thực thi được JVM cam kết. Runtime có thể chia nguồn thành số phân vùng khác, xử lý trên những thread khác, hoặc chọn cách kết hợp trung gian khác.

Điểm then chốt: nếu muốn kết quả song song có nghĩa như tuần tự, collector phải cho phép **tích lũy từng phần và gộp những phần ấy mà không làm sai giá trị**.

### 1.3. Đừng nhầm collect với forEach

~~~java
List<Long> data = Arrays.asList(1L, 2L, 3L, 4L);

// Không dùng làm cách thu tổng:
// long[] sharedTotal = {0L};
// data.parallelStream().forEach(n -> sharedTotal[0] += n);

long total = data.parallelStream()
    .collect(Collectors.summingLong(Long::longValue));
~~~

Trong đoạn sai, **sharedTotal** là trạng thái bên ngoài bị nhiều callback cập nhật, không có cơ chế gộp đúng và không an toàn khi chạy song song. Với collector chuẩn, việc tích lũy và kết hợp nằm trong hợp đồng của Stream API.

## 2. Mô hình Collector<T, A, R>

Collector trong Java có ba tham số kiểu:

~~~text
Collector<T, A, R>
          |  |  |
          |  |  +--- Kết quả công bố ra ngoài
          |  +------ Kiểu container tích lũy trung gian
          +--------- Kiểu phần tử từ Stream
~~~

Ví dụ, muốn thu các chuỗi vào một ArrayList rồi trả danh sách có thể biểu diễn:

~~~java
Collector<String, List<String>, List<String>>
~~~

Ở đây **T = String**, **A = List<String>**, **R = List<String>**. Tuy nhiên, có những collector mà **A và R khác nhau**: A có thể là một cấu trúc đếm/tổng, còn R là giá trị trung bình đã tính.

### 2.1. Năm thành phần trong hợp đồng

| Thành phần | Vai trò | Ví dụ với danh sách |
| --- | --- | --- |
| **supplier** | Tạo container tích lũy mới | Tạo ArrayList rỗng |
| **accumulator** | Đưa một phần tử T vào container A | list.add(item) |
| **combiner** | Hợp nhất hai container A | left.addAll(right), trả left |
| **finisher** | Biến container A thành kết quả R | Trả list, hoặc tạo bản kết quả bất biến |
| **characteristics** | Công bố thuộc tính cho Stream runtime | IDENTITY_FINISH, UNORDERED, CONCURRENT nếu đúng |

Các giao diện hàm liên quan:

~~~java
Supplier<A> supplier();
BiConsumer<A, T> accumulator();
BinaryOperator<A> combiner();
Function<A, R> finisher();
Set<Collector.Characteristics> characteristics();
~~~

Đây là **các chữ ký khái niệm** của Collector sau khi thay T, A, R. Supplier tạo A, accumulator nhận A và T, combiner nhận hai A rồi trả A, finisher trả R.

### 2.2. Kết quả trung gian có thể mutable

Trong lập trình hàm, ta thường ưu tiên hàm biến giá trị thành giá trị mới. Nhưng **Collector cố ý hỗ trợ mutable reduction**: mỗi vùng tích lũy có thể là một ArrayList, HashMap hoặc bộ đếm có trạng thái cục bộ.

Điều này **không mâu thuẫn** với mong muốn giảm tác dụng phụ khó quan sát. Điểm khác nhau là **ai sở hữu trạng thái và khi nào trạng thái được công bố**:

- **Supplier** tạo vùng tích lũy cho quá trình thu thập.
- **Accumulator** thao tác trên vùng được giao, thay vì sửa một biến toàn cục tùy ý.
- **Combiner** hợp nhất những vùng tích lũy độc lập theo luật.
- **Finisher** công bố kết quả theo hợp đồng; có thể tạo giá trị bất biến để ngăn truy cập mutable bên trong.

Stream API quản lý vòng đời các container theo hợp đồng collector. Khi dùng collector không đồng thời (*non-concurrent*), container tích lũy được quản lý theo cơ chế **serial thread confinement** trong quá trình accumulation; việc kết hợp diễn ra sau khi các phần cần thiết đã tích lũy. Điều này khác với tự cho nhiều callback cùng ghi vào một ArrayList bên ngoài.

### 2.3. Collector.of cơ bản

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

Collector<String, List<String>, List<String>> intoList =
    Collector.of(
        () -> new ArrayList<String>(),
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

Ba đối số của **Collector.of** gồm supplier, accumulator, combiner. Overload ba đối số cung cấp collector có **identity finisher**: kiểu kết quả và kiểu tích lũy đều là List<String>, nên không cần bước chuyển đổi kết quả đặc biệt.

~~~java
import java.util.Arrays;
import java.util.List;

List<String> result = Arrays.asList("a", "b", "c")
    .parallelStream()
    .collect(intoList);

System.out.println(result); // [a, b, c]
~~~

Khi nguồn có **encounter order** như List và collector không được đánh dấu UNORDERED, việc gộp đúng hướng giúp giữ thứ tự kết quả. Không được đảo **left** và **right** tùy tiện nếu ý nghĩa kết quả cần giữ thứ tự.

## 3. Identity: container rỗng không được làm sai kết quả

Đối với một collector, **identity** yêu cầu một container tích lũy đã có dữ liệu vẫn tương đương khi được kết hợp với **một container mới rỗng** do supplier tạo.

Tượng trưng:

~~~text
a = vùng tích lũy sau khi đã đưa một số phần tử vào
e = supplier.get()  (container mới, chưa tích lũy gì)

combiner(a, e) ≡ a
~~~

Dấu **≡** là **tương đương theo hợp đồng quan sát của collector**, không bắt buộc hai biến cùng tham chiếu object. Với collector dựa trên danh sách có thứ tự, kết quả tương đương nghĩa là phần tử và thứ tự tương ứng bằng nhau; với collector UNORDERED, quan hệ tương đương có thể bỏ qua thứ tự.

### 3.1. Ví dụ đúng: gộp với danh sách rỗng

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<String> left = new ArrayList<>(
    Arrays.asList("A", "B")
);

List<String> empty = new ArrayList<>();

left.addAll(empty);
System.out.println(left); // [A, B]
~~~

Với phép nối danh sách, danh sách rỗng là phần tử đơn vị. Khi gộp hai danh sách có thứ tự, **nối nội dung của nhánh phải vào sau nhánh trái** là cách kết hợp tự nhiên.

### 3.2. Ví dụ sai: supplier có dữ liệu mặc định

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.stream.Collector;

Collector<String, List<String>, List<String>> broken =
    Collector.of(
        () -> new ArrayList<String>(
            Collections.singletonList("DEFAULT")
        ),
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

Supplier tạo vùng tích lũy có sẵn **DEFAULT**. Nếu song song tách thành ba nhánh, mỗi nhánh có thể mang một bản DEFAULT; việc gộp sẽ nhân bản giá trị. Một phép collect tuần tự có thể chỉ thêm DEFAULT một lần, nên hai cách phân hoạch **không còn tương đương**.

Đây không phải lỗi vì supplier “không dùng new”; lỗi nằm ở chỗ **giá trị khởi tạo không đóng vai trò đơn vị của phép gộp**.

### 3.3. Identity cho thống kê

Với phép tổng nguyên:

~~~text
container rỗng: sum = 0
combine(a, b): sum = a.sum + b.sum

sum + 0 = sum
~~~

Với phép nhân, đơn vị thường là 1 chứ không phải 0. Với phép nối chuỗi, đơn vị là chuỗi rỗng. Identity phụ thuộc **phép toán và ngữ nghĩa kết quả**, không phải một giá trị mặc định dùng được cho mọi bài toán.

## 4. Associativity: nhóm kết quả thế nào cũng phải đúng

Điều kiện **associativity** bảo đảm kết quả từ việc tích lũy tuần tự tất cả phần tử tương đương với việc chia nguồn thành các phần, tích lũy riêng rồi gộp lại theo thứ tự phù hợp.

Với những phần dữ liệu A, B, C:

~~~text
(A ⊕ B) ⊕ C ≡ A ⊕ (B ⊕ C)
~~~

Trong đó **⊕** đại diện cho cách gộp container theo **combiner**. Tính kết hợp **không đồng nghĩa giao hoán**:

~~~text
Được đổi cách nhóm: (A ++ B) ++ C = A ++ (B ++ C)
Không được tùy tiện đảo: A ++ B ≠ B ++ A
~~~

### 4.1. Ví dụ nối danh sách

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.ArrayList;

List<String> a = Arrays.asList("A");
List<String> b = Arrays.asList("B", "C");
List<String> c = Arrays.asList("D");

List<String> left = new ArrayList<>();
left.addAll(a);
left.addAll(b);
left.addAll(c);

List<String> right = new ArrayList<>();
right.addAll(a);
right.addAll(b);
right.addAll(c);

System.out.println(left.equals(right)); // true
~~~

Với nối danh sách, khi **giữ nguyên thứ tự phần tử**, kết quả không đổi dù phân nhóm khác nhau. Trong thực tế, combiner cho danh sách thường mutate container trái rồi nối container phải; luật này nói về **giá trị kết quả**, không yêu cầu mọi phép nối đều tạo object mới.

### 4.2. Một combiner hỏng do đảo thứ tự

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

Collector<String, List<String>, List<String>> badOrder =
    Collector.of(
        () -> new ArrayList<String>(),
        List::add,
        (left, right) -> {
            right.addAll(left); // Nhánh phải bị đặt trước nhánh trái.
            return right;
        }
    );
~~~

Khi thu tuần tự, có thể không cần gọi combiner. Nhưng khi thu song song, combiner có thể đảo vị trí các phân vùng: kết quả không còn giữ encounter order của nguồn, dù collector **chưa công bố UNORDERED**. Đây là vi phạm tương đương với kết quả dự kiến của collector có thứ tự. Hơn nữa, giữ left/right đúng hướng còn quan trọng với các phép xử lý không giao hoán như nối chuỗi.

### 4.3. Một combiner hỏng do dùng phép trừ

~~~java
import java.util.stream.Collector;

Collector<Integer, int[], Integer> brokenSum =
    Collector.of(
        () -> new int[1],
        (box, value) -> box[0] += value,
        (left, right) -> {
            left[0] -= right[0]; // Sai: trừ thay vì cộng.
            return left;
        },
        box -> box[0]
    );
~~~

Accumulator cộng phần tử vào tổng cục bộ, còn combiner lại **trừ tổng của nhánh khác**. Nếu nguồn được xử lý tuần tự, combiner có thể không được sử dụng và kết quả **trông có vẻ đúng**. Nhưng khi runtime chia thành nhiều vùng tích lũy, giá trị phụ thuộc cách gộp, vì combiner không tương thích ý nghĩa phép cộng.

**Không được kết luận collector đúng chỉ vì một lần chạy parallel tình cờ khớp sequential.** Cần kiểm tra **quy luật và dữ liệu phân hoạch**, không chỉ vài đầu vào đơn giản.

## 5. Equivalence: “giống nhau” được hiểu như thế nào?

Điều kiện identity và associativity nói tới **tương đương**, không phải “từng byte trong bộ nhớ, từng lời gọi hay từng thứ tự thread giống nhau”. Ta cần xác định kiểu kết quả và hợp đồng của collector.

### 5.1. Với List từ nguồn có thứ tự

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<String> source = Arrays.asList(
    "first", "second", "third", "fourth"
);

List<String> sequential = source.stream()
    .map(String::toUpperCase)
    .collect(Collectors.toList());

List<String> parallel = source.parallelStream()
    .map(String::toUpperCase)
    .collect(Collectors.toList());

System.out.println(sequential.equals(parallel)); // true
~~~

Nguồn List có **encounter order**. Collector toList chuẩn không được công bố UNORDERED; phép collect giữ thứ tự phần tử của stream có thứ tự trong danh sách kết quả. Hai danh sách được coi là bằng nhau khi có **cùng phần tử, cùng vị trí theo equals**.

**Không nên suy ra** các lời gọi String::toUpperCase chạy tuần tự theo thứ tự ấy trong quá trình xử lý song song. **Thứ tự kết quả sau collect** và **thứ tự callback được scheduler thực thi** là hai chuyện khác nhau.

### 5.2. Với Set, thứ tự duyệt không phải nội dung hợp đồng

~~~java
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;

Set<String> a = Arrays.asList("A", "B", "A")
    .stream()
    .collect(Collectors.toSet());

Set<String> b = Arrays.asList("A", "B", "A")
    .parallelStream()
    .collect(Collectors.toSet());

System.out.println(a.equals(b)); // true
~~~

Set so sánh theo **các phần tử có mặt**, không yêu cầu cùng thứ tự duyệt. **Collectors.toSet()** là collector **UNORDERED**, và API không cam kết cụ thể loại Set, thứ tự duyệt, khả năng sửa đổi hay thread safety của Set được trả về.

Nếu UI cần **thứ tự hiển thị cố định**, một Set không thứ tự có thể **tương đương về tập phần tử** nhưng không đủ yêu cầu nghiệp vụ. Khi ấy cần bước sắp xếp tường minh hoặc collector có ràng buộc thứ tự thích hợp.

### 5.3. Với Map, thứ tự entry không phải quan hệ bằng nhau

~~~java
import java.util.Arrays;
import java.util.Map;
import java.util.stream.Collectors;

Map<Integer, Long> counts1 = Arrays.asList(
    "a", "bb", "c", "dd", "eee"
).stream().collect(
    Collectors.groupingBy(
        String::length,
        Collectors.counting()
    )
);

Map<Integer, Long> counts2 = Arrays.asList(
    "a", "bb", "c", "dd", "eee"
).parallelStream().collect(
    Collectors.groupingBy(
        String::length,
        Collectors.counting()
    )
);

System.out.println(counts1.equals(counts2)); // true
// Cả hai biểu diễn cùng mapping: 1 -> 2, 2 -> 2, 3 -> 1.
~~~

**Map.equals** kiểm tra ánh xạ khóa → giá trị, không đòi thứ tự duyệt entry. Nếu downstream collector tạo danh sách, **thứ tự bên trong từng danh sách** có thể vẫn quan trọng; không được bỏ qua chỉ vì container ngoài là Map.

### 5.4. Với chuỗi ghép, thứ tự thường là một phần của kết quả

~~~java
String first = Arrays.asList("A", "B", "C")
    .stream()
    .collect(Collectors.joining("-"));

String second = Arrays.asList("A", "B", "C")
    .parallelStream()
    .collect(Collectors.joining("-"));

System.out.println(first);  // A-B-C
System.out.println(second); // A-B-C
~~~

Chuỗi nối là **kết quả có thứ tự**. Không thể thay A-B-C bằng C-A-B rồi tuyên bố tương đương nếu yêu cầu là xuất thông tin theo thứ tự encounter.

### 5.5. Với dữ liệu số thực, cần xác định mức tương đương

~~~java
import java.util.Arrays;

double leftAssociated =
    (1.0e16 + (-1.0e16)) + 1.0;

double rightAssociated =
    1.0e16 + ((-1.0e16) + 1.0);

System.out.println(leftAssociated);  // 1.0
System.out.println(rightAssociated); // 0.0
~~~

Lý do: **double** sử dụng số thực dấu phẩy động có làm tròn, nên phép cộng **không có tính kết hợp tuyệt đối theo bit**. Parallel reduction có thể nhóm các số hạng khác tuần tự; một số kết quả có thể khác ở những bit cuối, hoặc đáng kể nếu dữ liệu chênh lệch độ lớn và triệt tiêu nhau.

Vì vậy, với **Collectors.summingDouble**, **averagingDouble** hay các phép gộp floating point, không nên coi **bitwise equality** là bảo đảm tổng quát cho mọi dữ liệu và mọi lịch xử lý. Cần định nghĩa yêu cầu sai số; khi cần số tiền chính xác, có thể dùng **số nguyên đơn vị nhỏ nhất**, **BigDecimal** với chính sách làm tròn rõ, hoặc phép toán có thuộc tính đại số phù hợp.

### 5.6. Tương đương kết quả không phải tương đương tác dụng phụ

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

List<Integer> values = Arrays.asList(1, 2, 3, 4);
List<Integer> result = values.parallelStream()
    .map(value -> {
        calls.incrementAndGet();
        return value * 2;
    })
    .collect(Collectors.toList());
~~~

Ngay cả khi **result** mang nội dung mong đợi, callback ở đây vẫn có side effect bên ngoài. Việc thu được danh sách đúng không chứng minh thay đổi bộ đếm là thiết kế đáng tin cậy cho mục đích nghiệp vụ. Một số pipeline hợp lệ có thể tối ưu bỏ qua callback ở các ngữ cảnh khác, và các callback song song không cam kết thứ tự thực thi.

**Kết luận:** hãy thiết kế hợp đồng kết quả theo dữ liệu (List có thứ tự, Set theo phần tử, Map theo ánh xạ, tổng số theo mô hình số học), không dùng nhật ký side effects hay danh tính object làm thước đo tính đúng của Collector.

## 6. Ba đặc tính Collector và tác động đến phép thu thập

Collector có ba giá trị **Characteristics** thường gặp:

| Đặc tính | Ý nghĩa | Không đồng nghĩa với |
| --- | --- | --- |
| **UNORDERED** | Phép thu thập không cam kết giữ encounter order của đầu vào | Runtime luôn đổi thứ tự hoặc mọi kết quả đều giống nhau theo List.equals |
| **CONCURRENT** | Accumulator có thể nhận cùng container từ nhiều thread một cách an toàn | Collector tự tạo nhiều thread hoặc parallel luôn nhanh |
| **IDENTITY_FINISH** | Container tích lũy có thể được dùng trực tiếp làm kết quả mà không cần biến đổi finisher thực sự | Kết quả bất biến hoặc không thể bị sửa |

### 6.1. UNORDERED là tuyên bố về ngữ nghĩa

Nếu collector trả **Set**, thứ tự phần tử không phải nội dung kết quả. Vì vậy, UNORDERED có thể phù hợp. Nhưng collector tạo **List để hiển thị theo encounter order** không nên tự đánh dấu UNORDERED.

~~~java
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;

Set<Integer> values = Arrays.asList(3, 1, 2, 3)
    .parallelStream()
    .collect(Collectors.toSet());

System.out.println(values.contains(1)); // true
System.out.println(values.size());       // 3
// Không giả định thứ tự in Set.
~~~

Đặc tính UNORDERED cho phép các tối ưu dựa trên giả định thứ tự không quan trọng. Nó **không** có nghĩa một collector đang làm mất dữ liệu hoặc đang trả những giá trị ngẫu nhiên.

### 6.2. CONCURRENT nói về accumulator, không phải chỉ supplier

Với collector CONCURRENT, Stream có thể để **nhiều thread gọi accumulator trên cùng một container kết quả**. Vì vậy, việc cộng vào một int[] bình thường hoặc thêm vào ArrayList không đồng bộ **không an toàn** nếu collector được công bố CONCURRENT và có khả năng được tích lũy theo cách đó.

~~~java
// KHÔNG ĐÚNG: đánh dấu CONCURRENT
// khi accumulator ghi vào ArrayList không thread-safe.
//
// Collector.of(
//     ArrayList::new,
//     List::add,
//     (left, right) -> { left.addAll(right); return left; },
//     Collector.Characteristics.CONCURRENT
// );
~~~

Ngược lại, **Collectors.toList()** vẫn có thể dùng với parallelStream dù **không CONCURRENT**. Runtime có thể sử dụng **nhiều container độc lập**, tích lũy riêng trong từng container rồi dùng combiner để gộp. Do đó, “không concurrent” **không có nghĩa chỉ dùng được với stream tuần tự**.

### 6.3. UNORDERED và CONCURRENT tương tác với nguồn có thứ tự

Với Stream có encounter order, việc sử dụng **concurrent reduction trên cùng container** chỉ phù hợp khi **collector không yêu cầu encounter order**, hoặc khi **stream được đánh dấu unordered**.

~~~java
import java.util.Arrays;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

ConcurrentMap<Integer, Long> counts = Arrays.asList(
    "a", "bb", "c", "ddd"
).parallelStream().collect(
    Collectors.groupingByConcurrent(
        String::length,
        Collectors.counting()
    )
);
~~~

**groupingByConcurrent** là collector **CONCURRENT** và **UNORDERED**; kết quả có kiểu ConcurrentMap. Việc nó có thể tổng hợp các nhóm hiệu quả **không bảo đảm thứ tự phần tử hoặc thứ tự các nhóm**.

Nếu dùng **groupingByConcurrent(classifier)** với downstream mặc định tạo List, có thể nhận **các phần tử đúng nhóm nhưng thứ tự bên trong từng List không được cam kết giống bản groupingBy tuần tự**. Không được coi kết quả giống nhau theo Map.equals khi giá trị Map là các List có thứ tự khác nhau; trước khi so sánh, phải xác định quan hệ tương đương theo yêu cầu nghiệp vụ.

### 6.4. IDENTITY_FINISH không phải lời hứa trả object mới

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

Collector<String, List<String>, List<String>> listCollector =
    Collector.of(
        () -> new ArrayList<String>(),
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

Ở đây **container tích lũy chính là kết quả**. Không có bước chuyển đổi từ A sang một R khác; collector có IDENTITY_FINISH. Điều này **không bảo đảm List được trả về là unmodifiable**, và cũng không có nghĩa phải giữ cùng danh tính với một đối tượng nguồn.

Ngược lại, nếu collector kết thúc bằng cách tính trung bình hoặc đóng gói một DTO bất biến, **A và R khác nhau** và không được khai báo IDENTITY_FINISH:

~~~java
// A là StatsMutable, R là StatsSummary.
// Finisher chuyển A -> R; không thể gắn IDENTITY_FINISH
// nếu việc chuyển đổi là thiết yếu.
~~~

### 6.5. Không công bố đặc tính chỉ để hy vọng nhanh hơn

Các characteristic là **cam kết ngữ nghĩa cho runtime**. Nếu collector không thực sự hỗ trợ CONCURRENT mà bị đánh dấu CONCURRENT, bạn có thể tạo race condition. Nếu collector phụ thuộc encounter order nhưng bị đánh dấu UNORDERED, kết quả có thể đổi thứ tự không mong muốn. Nếu finisher quan trọng nhưng đánh dấu IDENTITY_FINISH, runtime có thể bỏ qua finisher và cho kết quả sai kiểu hoặc sai hợp đồng.

**Ưu tiên collector chuẩn** khi đã có phép toán phù hợp; chỉ thêm characteristic cho custom collector sau khi hiểu và xác minh những yêu cầu tương ứng.

## 7. Thu thập có thứ tự và không có thứ tự

Một số khác biệt thường bị nhầm:

| Trường hợp | Điều kỳ vọng hợp lý |
| --- | --- |
| List có thứ tự + map thuần + Collectors.toList() | List giữ encounter order, dù xử lý song song |
| List có thứ tự + Collectors.joining() | Chuỗi nối theo encounter order |
| List có thứ tự + Collectors.toSet() | Cùng tập phần tử, không có cam kết thứ tự duyệt |
| List có thứ tự + Collectors.groupingBy(classifier) | Map nhóm đúng; thứ tự duyệt key không được hứa; downstream tùy loại |
| List có thứ tự + Collectors.groupingByConcurrent(classifier) | Nhóm theo key; có thể không bảo toàn thứ tự trong danh sách nhóm |
| Stream.unordered() + collector phụ thuộc thứ tự | Không được dựa vào encounter order cố định cho kết quả |
| Song song + Collectors.toConcurrentMap(...) | Cần key/merge đúng hợp đồng; không mặc định các thao tác gộp có thứ tự |

### 7.1. Sắp xếp trước collect khi kết quả phải có trật tự

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<String> sorted = Arrays.asList(
    "bb", "ccc", "a"
).parallelStream()
    .sorted()
    .collect(Collectors.toList());

System.out.println(sorted); // [a, bb, ccc]
~~~

**sorted** thiết lập thứ tự có ý nghĩa khi đầu vào cần thứ tự rõ. Trong một số bài toán, thay vì buộc collector dùng encounter order của nguồn, có thể chọn **sắp xếp kết quả cuối** để được trật tự ổn định.

### 7.2. unordered() không phải lệnh xáo trộn

~~~java
List<Integer> values = Arrays.asList(3, 1, 2);

List<Integer> result = values.parallelStream()
    .unordered()
    .collect(Collectors.toList());
~~~

**unordered()** gỡ bỏ ràng buộc encounter order khi có thể, **không yêu cầu runtime đảo hay xáo trộn phần tử**. Kết quả đôi khi vẫn trông giống thứ tự nguồn; điều đó không phải cam kết để dựa vào trong nghiệp vụ.

Nếu cần sắp xếp ổn định, hãy **chủ động sorted** theo một comparator đủ để phân biệt các phần tử, hoặc giữ pipeline có thứ tự và collector phù hợp.

### 7.3. Bẫy trong toMap: hàm gộp giá trị xung đột khóa

~~~java
import java.util.Arrays;
import java.util.Map;
import java.util.stream.Collectors;

Map<String, Integer> maxByKey = Arrays.asList(
    "A:3", "B:4", "A:7", "B:2"
).parallelStream().collect(
    Collectors.toMap(
        item -> item.substring(0, 1),
        item -> Integer.parseInt(item.substring(2)),
        Integer::max
    )
);

System.out.println(maxByKey.get("A")); // 7
System.out.println(maxByKey.get("B")); // 4
~~~

**Integer::max** có tính kết hợp và giao hoán đối với các giá trị số nguyên này. Với việc tổng hợp theo key không phụ thuộc thứ tự, hàm gộp như max là lựa chọn tốt.

Một hàm gộp **lấy giá trị đầu tiên**:

~~~java
// Tính theo một khái niệm "đầu tiên" không ổn định
// nếu đưa vào collector unordered/concurrent:
//
// (left, right) -> left
~~~

Đây có thể là phép gộp có tính kết hợp, nhưng **không giao hoán**: nếu đổi thứ tự đối số, kết quả khác. Khi yêu cầu phải chọn bản ghi theo **thời gian, độ ưu tiên hoặc thứ tự cụ thể**, cần thiết kế quy tắc so sánh rõ ràng (ví dụ chọn timestamp nhỏ nhất, rồi tie-break theo ID) thay vì cho rằng “left luôn là bản ghi đầu tiên trong nguồn” với mọi chế độ xử lý.

## 8. Tự viết Collector có kết quả bất biến

Ta xây dựng collector để tính **số lượng giao dịch** và **tổng tiền tính bằng đơn vị nhỏ nhất**. Trong quá trình xử lý, có thể dùng container mutable để tích lũy. Nhưng ra ngoài, ta chỉ trả một **summary bất biến**.

### 8.1. Mô hình dữ liệu

~~~java
final class Summary {
    final long count;
    final long totalCents;

    Summary(long count, long totalCents) {
        this.count = count;
        this.totalCents = totalCents;
    }
}

final class Accumulator {
    long count;
    long totalCents;
}
~~~

Ở đây:

- **Accumulator** là kiểu trung gian A; các trường được phép thay đổi trong phạm vi collector.
- **Summary** là kiểu kết quả R; các trường final và kiểu primitive giúp tránh chia sẻ state mutable.
- Tách hai kiểu cho thấy **A không nhất thiết bằng R**.

### 8.2. Supplier, accumulator, combiner và finisher

~~~java
import java.util.stream.Collector;

Collector<Long, Accumulator, Summary> summaryCollector =
    Collector.of(
        Accumulator::new,
        (acc, cents) -> {
            acc.count += 1;
            acc.totalCents += cents;
        },
        (left, right) -> {
            left.count += right.count;
            left.totalCents += right.totalCents;
            return left;
        },
        acc -> new Summary(acc.count, acc.totalCents)
    );
~~~

Phân tích:

1. Supplier tạo **Accumulator(0,0)**, là identity cho cả hai phép cộng.
2. Mỗi phần tử cents làm **count tăng 1** và **totalCents tăng cents**.
3. Combiner cộng riêng **count** và **totalCents** từ hai nhánh, trả container đã gộp.
4. Finisher tạo **Summary mới**. Collector này **không có IDENTITY_FINISH**, vì kiểu A và R khác nhau.

Theo mô hình đại số, trạng thái tích lũy là cặp:

~~~text
Stats = (count, total)
identity = (0, 0)

(c1, t1) ⊕ (c2, t2) = (c1 + c2, t1 + t2)

(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)
~~~

Phép gộp hai cặp có tính kết hợp theo **số học nguyên lý tưởng**. Với **long**, cần quan tâm tràn số; trong Java, cộng long có wraparound theo quy tắc số nguyên, nên kết quả có thể không còn đại diện tổng tiền thực. Dù phép cộng modulo có thể cho giá trị nhất quán giữa cách nhóm, nghiệp vụ tài chính **không được chấp nhận âm thầm overflow**.

Nếu dữ liệu thật yêu cầu an toàn, hãy xác thực **cents không âm**, kiểm tra giới hạn tổng, hoặc sử dụng **BigInteger/BigDecimal** và một chính sách rõ ràng. Với phép cộng có **Math.addExact**, lỗi overflow có thể xảy ra ở các phép cộng trung gian; nếu cả số âm và dương cùng xuất hiện, một số cách nhóm có thể overflow dù tổng cuối vẫn nằm trong giới hạn. Khi cần cùng hành vi cho mọi phân hoạch, phải xem xét cả **quan hệ lỗi**, không chỉ giá trị tổng khi không lỗi.

### 8.3. So sánh thu thập tuần tự và song song

~~~java
import java.util.Arrays;
import java.util.List;

List<Long> amounts = Arrays.asList(
    100L, 200L, 50L, 150L
);

Summary sequential = amounts.stream()
    .collect(summaryCollector);

Summary parallel = amounts.parallelStream()
    .collect(summaryCollector);

System.out.println(sequential.count);      // 4
System.out.println(sequential.totalCents); // 500
System.out.println(parallel.count);        // 4
System.out.println(parallel.totalCents);   // 500
~~~

Hai Summary **không bắt buộc cùng một object**. Nếu muốn so sánh toàn bộ kết quả, ta cần so sánh các trường hoặc triển khai equals/hashCode có ngữ nghĩa:

~~~java
boolean equivalent =
    sequential.count == parallel.count &&
    sequential.totalCents == parallel.totalCents;

System.out.println(equivalent); // true
~~~

### 8.4. Ví dụ hoàn chỉnh chạy bằng Java 8

Đoạn dưới đây gom tất cả kiểu cần thiết vào một file **CollectorEquivalenceDemo.java**. Có thể tự biên dịch và chạy độc lập sau khi đặt đúng tên file.

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public final class CollectorEquivalenceDemo {
    static final class Acc {
        long count;
        long total;
    }

    static final class Summary {
        final long count;
        final long total;

        Summary(long count, long total) {
            this.count = count;
            this.total = total;
        }

        @Override
        public String toString() {
            return "Summary(" + count + ", " + total + ")";
        }
    }

    static Collector<Long, Acc, Summary> summaryCollector() {
        return Collector.of(
            Acc::new,
            (acc, value) -> {
                acc.count++;
                acc.total += value;
            },
            (left, right) -> {
                left.count += right.count;
                left.total += right.total;
                return left;
            },
            acc -> new Summary(acc.count, acc.total)
        );
    }

    static boolean sameSummary(Summary a, Summary b) {
        return a.count == b.count && a.total == b.total;
    }

    public static void main(String[] args) {
        List<Long> amounts = Arrays.asList(
            100L, 200L, 50L, 150L, 0L
        );

        Summary sequential = amounts.stream()
            .collect(summaryCollector());
        Summary parallel = amounts.parallelStream()
            .collect(summaryCollector());

        if (!sameSummary(sequential, parallel)) {
            throw new AssertionError("Thu thập không tương đương");
        }

        if (sequential.count != 5L ||
            sequential.total != 500L) {
            throw new AssertionError("Tổng hợp sai");
        }

        Summary empty = java.util.Collections.<Long>emptyList()
            .stream()
            .collect(summaryCollector());
        if (empty.count != 0L || empty.total != 0L) {
            throw new AssertionError("Identity sai");
        }

        List<String> input = Arrays.asList("A", "B", "C");
        List<String> left = input.stream()
            .collect(Collectors.toList());
        List<String> right = input.parallelStream()
            .collect(Collectors.toList());
        if (!left.equals(right)) {
            throw new AssertionError("Encounter order không được giữ");
        }

        System.out.println(sequential); // Summary(5, 500)
        System.out.println(parallel);   // Summary(5, 500)
        System.out.println("PASS");
    }
}
~~~

**Lưu ý phạm vi ví dụ:** Các khoản tiền đều không âm, nhỏ và tổng nằm trong giới hạn long; chúng minh họa quy luật gộp, không phải một thư viện tài chính đầy đủ. Chương trình không đo benchmark và không chứng minh mọi collector khác đều đúng. Việc kiểm tra cùng một input chỉ là **một trường hợp thử**, cần kết hợp với phân tích luật tổng quát.

## 9. Kiểm thử hợp đồng collector có hệ thống

Thử **sequential** và **parallel** trên một tập dữ liệu là cần thiết, nhưng **chưa đủ** để tìm những collector có combiner hỏng. Một collector đôi khi chạy song song mà vẫn chỉ cần một phân vùng, hoặc lỗi chỉ lộ ra với dữ liệu lớn/đặc biệt.

### 9.1. Các câu hỏi cần kiểm thử

| Quy tắc | Kiểm thử quan trọng |
| --- | --- |
| Supplier là identity | Thu tập rỗng; kết hợp container có dữ liệu với container rỗng |
| Accumulator và combiner tương thích | Một nhánh có toàn bộ dữ liệu so với hai/nhiều nhánh |
| Associativity | So sánh (A ⊕ B) ⊕ C và A ⊕ (B ⊕ C) |
| Đúng kiểu kết quả | A và R khác nhau có finisher phù hợp |
| Ordered | Dữ liệu A, B, C giữ đúng thứ tự khi cần |
| Unordered | So sánh theo Set/Map/multiset thích hợp thay vì List.equals mù quáng |
| Concurrent | Accumulator an toàn khi cùng container được truy cập đồng thời |
| Statelessness | Callback không phụ thuộc counter/tài nguyên mutable ngoài |
| Biên dữ liệu | Empty, 1 phần tử, trùng lặp, null theo hợp đồng, số lớn, lỗi |

### 9.2. Thử bằng phân hoạch thủ công

Với một phép tổng nguyên, ta có thể dựng trực tiếp các kết quả phân đoạn:

~~~java
import java.util.Arrays;
import java.util.List;

List<Integer> a = Arrays.asList(1, 2);
List<Integer> b = Arrays.asList(3);
List<Integer> c = Arrays.asList(4, 5);

int sumA = a.stream().mapToInt(Integer::intValue).sum();
int sumB = b.stream().mapToInt(Integer::intValue).sum();
int sumC = c.stream().mapToInt(Integer::intValue).sum();

int leftGrouped = (sumA + sumB) + sumC;
int rightGrouped = sumA + (sumB + sumC);

System.out.println(leftGrouped);  // 15
System.out.println(rightGrouped); // 15
~~~

Với custom collector, có thể làm tương tự bằng cách gọi **supplier**, **accumulator**, **combiner**, **finisher** trên các container riêng. Cách này **ép sự xuất hiện của combiner** để kiểm tra đường đi mà một lần parallelStream không chắc đã sử dụng.

### 9.3. Gọi trực tiếp các thành phần của Collector để thử luật

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.function.BiConsumer;
import java.util.function.BinaryOperator;
import java.util.function.Supplier;
import java.util.stream.Collector;

Collector<Integer, List<Integer>, List<Integer>> c =
    Collector.of(
        () -> new java.util.ArrayList<Integer>(),
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );

Supplier<List<Integer>> supply = c.supplier();
BiConsumer<List<Integer>, Integer> add = c.accumulator();
BinaryOperator<List<Integer>> merge = c.combiner();

List<Integer> all = supply.get();
for (int n : new int[] {1, 2, 3, 4}) {
    add.accept(all, n);
}

List<Integer> first = supply.get();
add.accept(first, 1);
add.accept(first, 2);

List<Integer> second = supply.get();
add.accept(second, 3);
add.accept(second, 4);

List<Integer> split = merge.apply(first, second);

if (!all.equals(split)) {
    throw new AssertionError("Vi phạm equivalence");
}
~~~

Hai container first và second được tạo **độc lập**. Điều này quan trọng: dùng lại **cùng một container** ở hai nhánh không mô phỏng đúng cách thu thập phân đoạn thông thường.

### 9.4. Kiểm tra empty input và các kích thước khác nhau

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.stream.Collectors;

List<List<Integer>> cases = Arrays.asList(
    Collections.<Integer>emptyList(),
    Collections.singletonList(7),
    Arrays.asList(1, 2),
    Arrays.asList(1, 1, 1, 1),
    Arrays.asList(3, 2, 1, 0, -1)
);

for (List<Integer> values : cases) {
    List<Integer> sequential = values.stream()
        .collect(Collectors.toList());
    List<Integer> parallel = values.parallelStream()
        .collect(Collectors.toList());

    if (!sequential.equals(parallel)) {
        throw new AssertionError("Sai tại " + values);
    }
}
~~~

Với collector tổng hợp số thực, hãy thêm dữ liệu triệt tiêu như 1e16, -1e16, 1 và dùng **tiêu chí sai số hợp lý**, không đòi luôn giống bitwise nếu thuật toán không cam kết điều đó.

### 9.5. Property-based testing bổ trợ nhưng không thay luật

Có thể phát sinh nhiều danh sách, nhiều cách chia vùng và nhiều thứ tự merge hợp lệ để tìm phản ví dụ. Tuy nhiên, những phép thử hữu hạn không chứng minh một luật cho **mọi input**. Ta cần đọc và suy luận đúng:

- container identity thật sự trung hòa combiner;
- accumulator cho kết quả phân đoạn tương thích combiner;
- combiner có tính kết hợp theo quan hệ kết quả công bố;
- những đặc tính UNORDERED/CONCURRENT/IDENTITY_FINISH có trung thực hay không.

Đây là tư duy **algebraic laws** được áp dụng vào một API cụ thể của Java.

## 10. Collector đồng thời: khi nhiều thread thật sự dùng chung một accumulator

Không phải collector song song nào cũng là collector **CONCURRENT**. Hai phương án có thể cùng được sử dụng với parallelStream nhưng có cơ chế khác nhau:

~~~text
Phương án A — Collector không CONCURRENT

  Thread 1 ---> A1
  Thread 2 ---> A2
  Thread 3 ---> A3
                 |
     combine(A1, A2, A3)
                 |
             finisher

Phương án B — Collector CONCURRENT
 (khi được dùng ở ngữ cảnh cho phép concurrent reduction)

  Thread 1 --\
  Thread 2 ----> A chung (accumulator phải an toàn đồng thời)
  Thread 3 --/
                 |
             finisher
~~~

Hai mô hình là **minh họa hợp đồng và cơ hội tối ưu**, không cam kết JVM luôn thực thi đúng cấu trúc thread như vậy.

### 10.1. Một collector CONCURRENT đúng nghĩa cho phép tổng hợp không thứ tự

Với tổng các số nguyên không phụ thuộc encounter order, có thể dùng **LongAdder** để các lần thêm từ nhiều thread cùng cập nhật một container:

~~~java
import java.util.concurrent.atomic.LongAdder;
import java.util.stream.Collector;

Collector<Long, LongAdder, Long> concurrentTotal =
    Collector.of(
        LongAdder::new,
        (adder, value) -> adder.add(value),
        (left, right) -> {
            left.add(right.sum());
            return left;
        },
        LongAdder::sum,
        Collector.Characteristics.CONCURRENT,
        Collector.Characteristics.UNORDERED
    );
~~~

**Phân tích:**

- **Supplier** tạo LongAdder mới, tổng ban đầu bằng 0.
- **Accumulator** sử dụng phép add của LongAdder, được thiết kế cho cập nhật đồng thời.
- **Combiner** cộng tổng của nhánh phải vào nhánh trái nếu cần gộp các container riêng.
- **Finisher** đọc tổng thành Long sau khi phép thu thập hoàn tất.
- **CONCURRENT** khai báo rằng các lời gọi accumulator trên cùng container được hỗ trợ.
- **UNORDERED** khai báo rằng thứ tự các số hạng không ảnh hưởng ý nghĩa tổng hợp nguyên.
- Không có **IDENTITY_FINISH**, vì A = LongAdder còn R = Long.

~~~java
import java.util.Arrays;
import java.util.List;

List<Long> amounts = Arrays.asList(10L, 20L, 30L);

long sequential = amounts.stream().collect(concurrentTotal);
long parallel = amounts.parallelStream().collect(concurrentTotal);

System.out.println(sequential); // 60
System.out.println(parallel);   // 60
~~~

**Lưu ý:** LongAdder.sum() không phải một snapshot nguyên tử khi nhiều thread khác **đang đồng thời cập nhật** LongAdder. Trong Collector, finisher được dùng khi kết thúc accumulation theo giao thức thu thập, vì vậy kết quả cuối có ý nghĩa; đừng đưa LongAdder đang bị sửa cho một thành phần khác rồi giả định mọi lần sum giữa chừng là ảnh chụp nhất quán.

Đây là ví dụ để hiểu **CONCURRENT**, không phải đề xuất thay Collectors.summingLong bằng LongAdder trong mọi trường hợp. Collector concurrent có thể có chi phí tranh chấp, cấp phát, số lượng thread và đánh đổi khác; cần benchmark với dữ liệu thật.

### 10.2. Vì sao một custom Collector có ArrayList không được gắn CONCURRENT?

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

Collector<String, List<String>, List<String>> listCollector =
    Collector.of(
        () -> new ArrayList<String>(),
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

Collector này **phù hợp với parallelStream** nếu tuân thủ hợp đồng gộp và không tự chia sẻ container ngoài, vì Stream có thể tích lũy vào những list độc lập. Nhưng nếu **tự đánh dấu CONCURRENT**, runtime có thể để nhiều thread gọi **List.add** trên cùng ArrayList, dẫn tới race hoặc mất dữ liệu.

Chỉ đánh dấu CONCURRENT khi **bản thân accumulator và container** có hợp đồng an toàn với việc cùng được dùng bởi nhiều thread. Dùng AtomicInteger trong callback hay bọc một phần dữ liệu bằng synchronizedList **không tự chứng minh toàn bộ collector an toàn** đối với mọi thao tác.

### 10.3. groupingBy hay groupingByConcurrent?

~~~java
import java.util.Arrays;
import java.util.Map;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

Map<Integer, Long> normal = Arrays.asList(
    "a", "bb", "ccc", "dd", "a"
).parallelStream().collect(
    Collectors.groupingBy(
        String::length,
        Collectors.counting()
    )
);

ConcurrentMap<Integer, Long> concurrent = Arrays.asList(
    "a", "bb", "ccc", "dd", "a"
).parallelStream().collect(
    Collectors.groupingByConcurrent(
        String::length,
        Collectors.counting()
    )
);

System.out.println(normal.equals(concurrent)); // true
~~~

Với classifier thuần túy và downstream **counting**, kết quả mang cùng số lượng theo key. Nhưng nếu downstream tạo **List phần tử**, groupingByConcurrent có thể bỏ qua thứ tự encounter trong từng nhóm. Không được chọn phiên bản concurrent chỉ vì tên có vẻ “nhanh hơn”; yêu cầu thứ tự, loại container và chi phí gộp bản đồ phải được cân nhắc.

### 10.4. Có cần UNORDERED để chạy parallel?

**Không.** Collectors.toList và joining có thể làm việc với parallelStream khi nguồn ordered và vẫn giữ thứ tự kết quả. UNORDERED chỉ cho phép runtime không phải duy trì encounter order cho collector trong trường hợp nó thực sự không quan trọng.

Nếu dữ liệu cuối là danh sách hiển thị sự kiện theo thời gian, **đừng bỏ yêu cầu order** chỉ để có thêm cơ hội chạy concurrent. Nếu dữ liệu là tập mã định danh hoặc bảng đếm không phụ thuộc thứ tự, UNORDERED có thể phù hợp hơn.

## 11. Lỗi, null và ranh giới các phép toán

### 11.1. Collector không tự giải quyết ngoại lệ

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<String> rawNumbers = Arrays.asList("12", "bad", "30");

// Có thể ném NumberFormatException:
// long total = rawNumbers.parallelStream()
//     .collect(Collectors.summingLong(Long::parseLong));
~~~

Nếu mapper ném ngoại lệ, collect không tự biến lỗi thành một **Result** hoặc giá trị mặc định. Ở chế độ song song, các task khác có thể đã xử lý một phần dữ liệu trước khi lỗi được quan sát; không được suy từ ngoại lệ rằng **mọi side effect trước đó đều được hoàn tác**.

Khi dữ liệu đầu vào không tin cậy, có thể **xác thực trước** rồi dùng một phép tổng hợp trên các giá trị đã được chuyển đổi, hoặc định nghĩa kiểu biểu diễn thành công/thất bại.

### 11.2. Null phải theo hợp đồng từng collector

Không có quy tắc “mọi collector đều chấp nhận null”. Ví dụ:

- **Collectors.toList()** có thể chứa phần tử null.
- **Collectors.joining()** có ngữ nghĩa chuyển đổi các CharSequence thành chuỗi; không nên mặc định xử lý null theo ý định nghiệp vụ nếu nguồn có null.
- **Collectors.toMap()** thường có ràng buộc không cho phép giá trị null trong cách tạo Map của API; key/null và merge cần xét cụ thể theo overload.
- **groupingBy** có thể ném lỗi khi classifier trả khóa null, tùy hợp đồng triển khai.

Trong hệ thống thật, nên **xác định policy của null trước khi collect**: từ chối, lọc bỏ, thay bằng giá trị riêng, hoặc sử dụng Optional/type domain. Đừng dùng dữ liệu chứa null làm phép kiểm thử “đương nhiên phải tương đương” nếu đường xử lý vốn không hỗ trợ null.

### 11.3. Trùng khóa trong toMap

~~~java
import java.util.Arrays;
import java.util.Map;
import java.util.stream.Collectors;

// KHÔNG CÓ merge function, sẽ gặp lỗi khi cùng key:
// Map<Integer, String> invalid = Arrays.asList(
//     "aa", "bb"
// ).stream().collect(
//     Collectors.toMap(String::length, s -> s)
// );
~~~

Nếu nhiều phần tử có cùng key, overload toMap không có merge function sẽ **ném lỗi trùng khóa**, dù tuần tự hay song song. Muốn gộp, định nghĩa **merge function** tương thích phép toán:

~~~java
Map<Integer, Long> counts = Arrays.asList(
    "aa", "bb", "c"
).parallelStream().collect(
    Collectors.toMap(
        String::length,
        ignored -> 1L,
        Long::sum
    )
);

System.out.println(counts.get(2)); // 2
System.out.println(counts.get(1)); // 1
~~~

Hàm gộp Long::sum có tính kết hợp đối với kết quả đếm nguyên trong giới hạn phù hợp. Nếu cần chọn giá trị theo “bản ghi đầu tiên”, cần xét thứ tự nguồn và collector cụ thể, không dựa vào lịch gộp trên những collector unordered/concurrent.

### 11.4. Kiểu kết quả bất biến sau khi thu thập

Một List được trả bởi Collectors.toList thường được dùng như giá trị kết quả, nhưng API **không hứa nó không sửa được**. Nếu cần ngăn sửa cấu trúc từ caller, có thể dùng Collectors.collectingAndThen:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.stream.Collectors;

List<String> fixed = Arrays.asList("a", "b", "c")
    .parallelStream()
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        values -> Collections.unmodifiableList(
            new ArrayList<>(values)
        )
    ));
~~~

**collectingAndThen** gọi finisher bổ sung sau kết quả downstream. Kết quả là một danh sách **không sửa được ở mức cấu trúc**; các phần tử String cũng bất biến trong ví dụ. Nếu phần tử là object mutable, wrapper không tạo bất biến sâu. Cơ chế này tồn tại từ **Java 8**.

Trên Java 10+ có Collectors.toUnmodifiableList, và Java 16+ có Stream.toList; các API ấy có những hợp đồng cụ thể về khả năng sửa đổi/null/thứ tự, không nên xem là thay thế hoàn toàn cho nhau nếu không đọc kỹ yêu cầu phiên bản.

## 12. Hiệu năng và quyết định giữa tuần tự với song song

**Đúng về đại số** là điều kiện cần để collector an toàn với parallel stream, nhưng **không đủ** để parallel nhanh hơn.

### 12.1. Các nguồn chi phí song song

- Tách nguồn thành các phần và lập lịch task.
- Tạo nhiều accumulator; có thể tăng áp lực cấp phát bộ nhớ.
- Kết hợp các kết quả trung gian; ví dụ groupingBy với Map lớn có thể phải gộp nhiều key.
- Tranh chấp đồng thời nếu dùng collector CONCURRENT.
- Giữ encounter order, sắp xếp, kết hợp theo thứ tự.
- Tác dụng phụ I/O, khóa, contention hoặc cache misses trong callback.

### 12.2. Khi thu tuần tự có thể tốt hơn

Với vài trăm phần tử và phép xử lý chỉ vài phép cộng, **chi phí parallel** thường không đáng. Khi collector cần gộp nhiều cấu trúc lớn hoặc nghiệp vụ yêu cầu thứ tự nghiêm ngặt, thu tuần tự có thể dễ đọc và ổn định hơn.

### 12.3. Khi song song có thể có lợi

Nếu dữ liệu rất lớn, nguồn dễ chia, phép biến đổi từng phần tử tương đối tốn CPU, các hàm stateless, và combiner đủ hiệu quả, parallel stream có thể cải thiện thời gian. Cần **đo trên tải thật** và không mặc định rằng **groupingByConcurrent** luôn nhanh hơn **groupingBy**.

### 12.4. Đo gì ngoài thời gian?

Khi lựa chọn, nên quan sát:

| Tiêu chí | Ý nghĩa |
| --- | --- |
| **Correctness** | Kết quả có tương đương theo hợp đồng hay không |
| **Latency** | Thời gian hoàn thành một lần thu thập |
| **Throughput** | Số phần tử hoặc tác vụ hoàn thành theo thời gian |
| **Allocation** | Số container, map, list và object trung gian |
| **Contention** | Tranh chấp cập nhật khi dùng concurrent collector |
| **Memory footprint** | Dung lượng cần cho vùng tích lũy và gộp |
| **Ordering constraints** | Chi phí giữ encounter order |
| **Failure behavior** | Cách ngoại lệ được lan truyền, dữ liệu/side effect đã xử lý |

Benchmark phải **cô lập setup, warm-up, JIT, GC và điều kiện cạnh tranh CPU** ở mức phù hợp; một phép đo System.nanoTime đơn lẻ không đủ để kết luận. Với Java có thể dùng JMH khi bước đánh giá hiệu năng thật sự cần thiết, nhưng bài này không yêu cầu chạy benchmark.

## 13. Checklist thiết kế và những ngộ nhận phổ biến

### 13.1. Kiểm tra không chỉ combiner mà cả accumulator

Chỉ yêu cầu **combiner có tính kết hợp** là **chưa đủ**. Accumulator cũng phải tương thích với ý nghĩa của việc gộp dữ liệu từng phần.

Xét bộ xử lý muốn ghép các chữ số thành một số:

~~~java
import java.util.stream.Collector;

Collector<Integer, int[], Integer> brokenDigits =
    Collector.of(
        () -> new int[1],
        (acc, digit) -> acc[0] = 10 * acc[0] + digit,
        (left, right) -> {
            left[0] += right[0]; // Sai với phép ghép chữ số.
            return left;
        },
        box -> box[0]
    );
~~~

Ở đây **combiner cộng số nguyên**, tự nó là một phép kết hợp. Nhưng accumulator lại “ghép chữ số” bằng cách nhân 10 rồi cộng. Ví dụ:

~~~text
Tuần tự các chữ số [1, 2, 3]:
  0 -> 1 -> 12 -> 123

Chia thành [1, 2] và [3]:
  nhánh trái: 12
  nhánh phải: 3
  combiner cộng: 12 + 3 = 15

15 ≠ 123
~~~

Vậy collector sai dù combiner độc lập có tính kết hợp và identity 0 cho phép cộng. **Luật tương đương phải liên kết cả ba phần: supplier, accumulator, combiner**, chứ không chỉ thử một binary operator tùy ý.

Nếu thật sự cần ghép chữ số thành số, trạng thái trung gian phải chứa đủ thông tin như **giá trị** và **số chữ số**, để combiner biết nhân 10 theo độ dài nhánh phải. Còn nếu chỉ cần một String gồm chữ số, có thể thu vào StringBuilder với phép nối giữ thứ tự. Phải chọn một đại số dữ liệu phù hợp bài toán.

### 13.2. Supplier phải tạo vùng tích lũy độc lập

Không được đóng gói một list mutable duy nhất rồi trả về nó mọi lần supplier được gọi:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

List<String> shared = new ArrayList<>();

// CẦN TRÁNH:
// Collector<String, List<String>, List<String>> broken =
//     Collector.of(
//         () -> shared, // Mọi lần cùng một container.
//         List::add,
//         (a, b) -> { a.addAll(b); return a; }
//     );
~~~

Khi Stream cần nhiều vùng tích lũy, cùng một danh sách bị dùng lại ở các nhánh khác nhau. Không chỉ dễ race mà combiner có thể **gộp một container với chính nó** và nhân bản dữ liệu. **Supplier phải tạo container mới phù hợp mỗi lần được gọi.** Ngay cả khi collector có đặc tính CONCURRENT, điều đó **không hợp thức hóa** một supplier luôn trả lại cùng một ArrayList mutable toàn cục.

### 13.3. Không đặt I/O bắt buộc trong accumulator hoặc finisher

~~~java
// Không nên thiết kế accumulator để gửi email cho từng phần tử
// chỉ vì collect cuối cùng trả về một danh sách đúng.
//
// (list, order) -> {
//     mailer.send(order);
//     list.add(order);
// }
~~~

Hợp đồng collector tập trung vào kết quả thu thập, không cung cấp **exactly-once delivery**, rollback nếu một nhánh lỗi, thứ tự I/O toàn cục hay cơ chế retry. Nếu nghiệp vụ cần gửi thông báo, hãy tính **dữ liệu quyết định/hành động** trước, rồi điều phối I/O bằng một tầng có trách nhiệm rõ ràng.

### 13.4. Nhận diện phép gộp có thứ tự và không thứ tự

| Phép tổng hợp | Kết hợp | Giao hoán | Thứ tự có ý nghĩa? |
| --- | --- | --- | --- |
| Tổng số nguyên trong giới hạn biểu diễn | Có theo mô hình toán học | Có | Không |
| Đếm phần tử | Có | Có | Không |
| Min/max với quan hệ so sánh ổn định | Có | Có | Không |
| Hợp tập hợp | Có | Có | Không |
| Nối List | Có | Không nói chung | Có |
| Nối chuỗi | Có | Không nói chung | Có |
| Phép trừ | Không | Không | Có và phụ thuộc nhóm |
| Cộng double | Không tuyệt đối theo bit | Có ở mức toán học lý tưởng; IEEE có ngoại lệ NaN/zero | Nhóm có thể ảnh hưởng kết quả |
| Chọn phần tử “đầu” bằng hàm merge trái | Có theo nghĩa chọn đối số trái | Không | Có nếu “đầu” là ngữ nghĩa |

Không dùng bảng như lời hứa mọi phép gộp **luôn an toàn**. Ví dụ phép cộng số nguyên thực tế có giới hạn tràn và kiểu kết quả; min/max còn phụ thuộc comparator có ổn định/đúng hợp đồng hay không; Set phải có equals/hashCode phù hợp.

### 13.5. Cây quyết định cho một collector

~~~mermaid
flowchart TD
  A["Cần kết quả gì?"] --> B{"Có collector chuẩn phù hợp?"}
  B -->|"Có"| C["Ưu tiên collector chuẩn"]
  B -->|"Không"| D["Định nghĩa T, A, R"]
  D --> E["Supplier tạo identity mới"]
  E --> F["Accumulator đưa T vào A"]
  F --> G["Combiner gộp các A theo luật"]
  G --> H["Finisher công bố R"]
  H --> I{"Có cần encounter order?"}
  I -->|"Có"| J["Giữ thứ tự; không gắn UNORDERED"]
  I -->|"Không"| K["Xem xét UNORDERED nếu đúng"]
  J --> L["Kiểm tra identity và equivalence"]
  K --> L
  L --> M{"Accumulator có an toàn trên cùng A khi concurrent?"}
  M -->|"Có và cần"| N["Cân nhắc CONCURRENT"]
  M -->|"Không"| O["Dùng container riêng và combiner"]
  N --> P["Thử nhiều phân hoạch + benchmark"]
  O --> P
  C --> P
~~~

### Checklist trước khi dùng parallelStream.collect

1. **Nguồn dữ liệu ổn định?** Không sửa source trong khi stream xử lý trừ khi nguồn có hợp đồng phù hợp.
2. **Callback stateless và không can thiệp?** Mapper, classifier, comparator không dựa counter hoặc mutate dữ liệu chia sẻ.
3. **Supplier trả container phù hợp mỗi lần?** Không tái dùng một ArrayList global.
4. **Identity thật sự trung hòa combiner?** Empty input cho kết quả đúng.
5. **Accumulator tương thích combiner?** Chia đôi nguồn rồi gộp phải tương đương xử lý liên tục.
6. **Combiner có tính kết hợp?** Không chọn phép trừ hay cách gộp phụ thuộc thứ tự nhóm sai.
7. **Finisher có đúng kiểu và chính sách?** Không đánh dấu IDENTITY_FINISH nếu cần chuyển A → R.
8. **Collector có cần giữ thứ tự?** Chỉ dùng UNORDERED khi nghiệp vụ cho phép.
9. **Có thật sự an toàn đồng thời?** Chỉ đánh dấu CONCURRENT nếu accumulator/container đáp ứng.
10. **Tương đương nghĩa là gì?** List.equals, Set.equals, Map.equals, sai số số thực hay quan hệ domain khác?
11. **Lỗi và tác dụng phụ ra sao?** Collect không có transaction hoặc exactly-once side-effect guarantee.
12. **Đã đo hiệu năng chưa?** Parallel không tự nhanh hơn; làm đúng trước rồi tối ưu.

## 14. Bài tập thực hành

### Bài 1 — Hai cách thu tổng

Cho danh sách số nguyên [2, 4, 6, 8]. Hãy tính tổng thu tuần tự và mô phỏng phân chia [2,4] / [6,8] rồi gộp. Chỉ ra **supplier, accumulator, combiner** tương ứng nếu dùng Collectors.summingInt.

### Bài 2 — Identity

Một collector ghép chuỗi dùng supplier luôn trả StringBuilder chứa tiền tố "START". Khi stream song song chia thành ba nhánh, điều gì có thể xảy ra? Giải thích vì sao một tiền tố nghiệp vụ nên được thêm ở **finisher** hoặc sau thu thập, thay vì vào mỗi accumulator identity.

### Bài 3 — Associativity và thứ tự

Cho ba danh sách A = ["a"], B = ["b","c"], C = ["d"]. So sánh **(A ++ B) ++ C** và **A ++ (B ++ C)**. Có thể đổi thành C ++ A ++ B mà vẫn nói đúng theo luật associativity không?

### Bài 4 — Combiner hỏng

Cho:

~~~java
Collector<Integer, int[], Integer> broken =
    Collector.of(
        () -> new int[1],
        (box, n) -> box[0] += n,
        (left, right) -> {
            left[0] -= right[0];
            return left;
        },
        box -> box[0]
    );
~~~

Với nguồn [1,2,3,4], dự đoán kết quả thu tuần tự và một kết quả có thể thu được nếu chia hai nhánh [1,2], [3,4] rồi gọi combiner.

### Bài 5 — Kiểm tra cả accumulator và combiner

Vì sao collector ghép chữ số ở mục 13.1 **sai** dù combiner dùng phép cộng có tính kết hợp? Cần thêm thông tin nào vào trạng thái để có thể kết hợp chính xác hai đoạn chữ số theo thứ tự?

### Bài 6 — Tương đương của Set

Tập hợp tạo bởi **Collectors.toSet()** tuần tự và song song có các phần tử A, B, C nhưng thứ tự in khác nhau. Có thể kết luận collector sai không? Nếu kết quả dùng để hiển thị theo thứ tự thời gian, cần thay đổi thiết kế gì?

### Bài 7 — Tương đương của Map

Với **groupingBy(String::length, counting())**, hai Map có cùng số đếm cho mỗi độ dài nhưng thứ tự duyệt entry khác nhau. Hãy chọn phép so sánh phù hợp. Nếu giá trị của Map lại là các List và thứ tự phần tử khác nhau, có được dùng Map.equals để tuyên bố hai kết quả tương đương không?

### Bài 8 — UNORDERED và encounter order

Cho danh sách ordered ["A","B","C"], hãy so sánh hợp đồng của **toList**, **toSet** và **joining(",")**. Những collector nào có quyền bỏ qua encounter order trong ý nghĩa kết quả?

### Bài 9 — CONCURRENT

Một collector có supplier ArrayList::new, accumulator List::add, combiner addAll. Nó có thể sử dụng với parallelStream không? Có thể thêm **Collector.Characteristics.CONCURRENT** một cách an toàn không? Vì sao?

### Bài 10 — groupingByConcurrent

So sánh:

~~~java
Collectors.groupingBy(
    String::length,
    Collectors.counting()
)

Collectors.groupingByConcurrent(
    String::length,
    Collectors.counting()
)
~~~

Nếu mapper/classifier thuần túy và dữ liệu ổn định, kết quả số đếm cần tương đương theo tiêu chí gì? Khi downstream chuyển thành List, thứ tự trong từng nhóm có còn được cam kết như bản groupingBy ordered không?

### Bài 11 — IDENTITY_FINISH

Một collector tích lũy vào đối tượng **MutableStats(count,total)** rồi kết thúc bằng cách tạo **ImmutableStats(count,total)**. Có được khai báo **IDENTITY_FINISH** không? Nếu muốn trả một List là chính container tích lũy, đặc tính này có thể phù hợp trong trường hợp nào?

### Bài 12 — Thử luật bằng phân hoạch

Tự viết một collector thu các String thành List giữ thứ tự. Dùng **collector.supplier()**, **accumulator()**, **combiner()** để thử:

1. Gộp container có dữ liệu với container rỗng.
2. Thu toàn bộ ["A","B","C","D"] vào một container.
3. Thu ["A","B"] và ["C","D"] riêng rồi gộp.
4. So sánh kết quả theo List.equals.

Vì sao thử trực tiếp combiner có thể phát hiện lỗi mà một lần parallelStream trên tập dữ liệu nhỏ không thấy?

### Bài 13 — Số thực và sai số

Tính hai biểu thức:

~~~java
double a = (1e16 + (-1e16)) + 1.0;
double b = 1e16 + ((-1e16) + 1.0);
~~~

Hai giá trị có thể khác không? Với yêu cầu thống kê khoa học, nên thiết kế phép so sánh và chính sách số học như thế nào? Với số tiền chính xác, bạn ưu tiên kiểu số nào?

### Bài 14 — Trùng khóa toMap

Cho các phần tử ["A:1", "A:2", "B:3"]. Hãy thu Map từ chữ cái đứng trước dấu hai chấm đến **tổng** các giá trị bên phải. Chọn merge function phù hợp. Nếu thay bằng **(left,right) -> left** rồi chuyển sang collector concurrent/unordered, điều gì không còn được bảo đảm?

### Bài 15 — Supplier không tạo container mới

Một custom collector dùng một ArrayList global và supplier **() -> sharedList**. Hãy mô tả vì sao collector này sai ngay cả khi **combiner** có biểu thức left.addAll(right). Thiết kế lại supplier.

### Bài 16 — Hiệu năng thực tế

Một pipeline thu 100 số nguyên bằng phép tổng. Một pipeline khác xử lý hàng triệu bản ghi và gom theo key, mỗi phần tử cần tính toán CPU đáng kể. Trường hợp nào đáng thử parallel hơn? Nêu ít nhất bốn chi phí hoặc rủi ro cần đo.

### Bài 17 — Side effects và I/O

Một custom collector gửi email trong accumulator rồi trả một danh sách người nhận. Nếu một nhánh của parallelStream ném ngoại lệ, có thể cam kết **không email nào đã gửi** không? Có thể cam kết mỗi email được gửi đúng một lần không? Hãy đề xuất cách chia phần tính toán và thực thi.

### Bài 18 — Thiết kế summary bất biến

Viết collector nhận Long là số tiền **đơn vị nhỏ nhất không âm**, tích lũy hai giá trị count và total, rồi trả Summary với các trường final. Hãy chỉ ra:

1. T và R là gì; A là gì?
2. Vì sao identity là (0,0)?
3. Vì sao combiner cộng từng thành phần?
4. Vì sao không khai báo IDENTITY_FINISH?
5. Giới hạn nào của kiểu long cần được kiểm tra?

## 15. Gợi ý đáp án và tiêu chí đối chiếu

**Bài 1.** Tổng là 20. Nhánh [2,4] cho 6, nhánh [6,8] cho 14, combiner cộng ra 20. Supplier tạo tổng 0; accumulator cộng một số vào tổng cục bộ; combiner cộng hai tổng. Không kết luận số nhánh JVM sẽ dùng đúng như ví dụ.

**Bài 2.** Supplier thêm "START" ở **mỗi vùng tích lũy**. Khi gộp ba nhánh, tiền tố có thể xuất hiện ba lần, làm sai ý nghĩa của kết quả. Identity đúng với nối chuỗi nên là chuỗi rỗng; muốn thêm tiền tố đúng một lần, thực hiện ở finisher hoặc sau khi có kết quả hoàn chỉnh. Nếu tiền tố thuộc dữ liệu nguồn, phải mô hình hóa nó có chủ đích thay vì đặt sẵn vào mọi accumulator.

**Bài 3.** Cả hai cách nhóm giữ thứ tự và đều cho ["a","b","c","d"]. Đảo thành C ++ A ++ B có thể cho ["d","a","b","c"], không tương đương theo List.equals. Tính kết hợp cho phép **đổi nhóm**, không cho phép **đổi thứ tự**.

**Bài 4.** Thu tuần tự cho tổng 10. Nếu nhánh trái tích lũy 1+2 = 3, nhánh phải 3+4 = 7, combiner lấy 3-7 = -4. Collector sai vì combiner không tương thích phép tổng; kết quả thực tế không được đảm bảo chỉ từ một lịch phân hoạch giả định.

**Bài 5.** Accumulator ghép chữ số theo giá trị **10 × current + digit**, trong khi combiner chỉ cộng hai giá trị. Với [1,2] và [3], kết quả nhánh là 12 và 3, cộng thành 15 thay vì 123. Để gộp đúng phải lưu thêm **độ dài của đoạn** và dùng công thức **left.value × 10^(right.length) + right.value**, kèm xử lý overflow nếu biểu diễn bằng kiểu số hữu hạn. Đây là ví dụ luật liên kết accumulator với combiner.

**Bài 6.** Không thể kết luận sai nếu cả hai chứa đúng các phần tử theo **Set.equals**. Nhưng không được dùng Set không thứ tự để hiển thị theo thứ tự thời gian rồi trông chờ iteration order. Có thể dùng List có thứ tự/sorted với comparator nghiệp vụ, hoặc sắp xếp Set thành danh sách trước khi hiển thị.

**Bài 7.** Với Map<Integer,Long>, so sánh **Map.equals** theo key và số đếm là phù hợp. Nếu các giá trị là List có thứ tự khác nhau, **Map.equals có thể false** vì List.equals quan tâm vị trí; muốn coi chúng tương đương bất kể thứ tự, phải định nghĩa phép so sánh domain tương ứng, chẳng hạn multiset của từng nhóm, không kết luận Map.equals tự bỏ qua thứ tự List.

**Bài 8.** Với nguồn List ordered và collector toList, kết quả giữ encounter order. Joining(",") ghép theo thứ tự đó. ToSet biểu diễn tập phần tử, nên thứ tự duyệt không thuộc hợp đồng. UNORDERED là đặc tính có thể phù hợp cho toSet, không phù hợp nếu nghiệp vụ buộc các phần tử nối theo thứ tự.

**Bài 9.** Có, collector dùng các container riêng và combiner đúng có thể hoạt động với parallelStream. Không được tự đánh dấu CONCURRENT cho accumulator List::add trên ArrayList thông thường, vì nó không an toàn nếu nhiều thread cùng sửa một container.

**Bài 10.** Với **counting**, hai kiểu grouping tính cùng ánh xạ key → count khi classifier thuần túy và nguồn ổn định. Khi giá trị downstream là List, groupingByConcurrent là **UNORDERED** và không hứa thứ tự phần tử trong từng nhóm giống groupingBy dùng nguồn ordered.

**Bài 11.** Không thể khai báo IDENTITY_FINISH nếu cần chuyển **MutableStats** sang **ImmutableStats**. IDENTITY_FINISH phù hợp khi container tích lũy được dùng **trực tiếp** làm kết quả, chẳng hạn List được supplier tạo và accumulator bổ sung phần tử; đặc tính này **không** khẳng định List không sửa được.

**Bài 12.** Có thể dùng:

~~~java
Collector<String, List<String>, List<String>> collector =
    Collector.of(
        () -> new ArrayList<String>(),
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );

List<String> a = collector.supplier().get();
List<String> b = collector.supplier().get();

collector.accumulator().accept(a, "A");
collector.accumulator().accept(a, "B");
collector.accumulator().accept(b, "C");
collector.accumulator().accept(b, "D");

List<String> combined = collector.combiner().apply(a, b);
// combined = [A, B, C, D]
~~~

Container mới rỗng phải không làm đổi nội dung khi gộp. Việc **trực tiếp gọi combiner** khiến nhánh xử lý khó thấy trong một lần thu tuần tự hoặc parallel nhỏ trở nên có thể kiểm tra chủ động.

**Bài 13.** a có giá trị 1.0; b có thể là 0.0 theo quy tắc làm tròn double trong ví dụ. Khi dùng floating point nên xác định sai số chấp nhận được và ổn định số học; khi cần giá trị chính xác theo tiền tệ, có thể dùng **long đếm đơn vị nhỏ nhất khi bảo đảm không overflow**, hoặc BigDecimal với chính sách precision/rounding phù hợp.

**Bài 14.** Ví dụ:

~~~java
import java.util.Arrays;
import java.util.Map;
import java.util.stream.Collectors;

Map<String, Integer> totals = Arrays.asList(
    "A:1", "A:2", "B:3"
).parallelStream().collect(
    Collectors.toMap(
        item -> item.substring(0, 1),
        item -> Integer.parseInt(item.substring(2)),
        Integer::sum
    )
);

System.out.println(totals.get("A")); // 3
System.out.println(totals.get("B")); // 3
~~~

Chọn “giá trị bên trái” không giao hoán; ở ngữ cảnh unordered/concurrent, kết quả gắn với cách runtime kết hợp, không tương đương với quy tắc “chọn bản ghi sớm nhất theo thời gian” nếu chưa có timestamp và tie-break rõ ràng.

**Bài 15.** Supplier phải tạo **container tích lũy mới phù hợp**. Nếu trả sharedList, các vùng làm việc có thể cùng tham chiếu, gộp một list với chính nó, gây trùng dữ liệu hoặc race. Dùng **ArrayList::new** hoặc **() -> new ArrayList<>()** trong ngữ cảnh generic phù hợp.

**Bài 16.** Pipeline lớn, CPU-intensive và dễ phân chia đáng thử parallel hơn; pipeline 100 số nguyên thường quá nhỏ. Cần đo tách task, allocation/GC, combiner/merge, contention, giữ encounter order, ảnh hưởng các tác vụ khác và chất lượng kết quả. Không mặc định groupingByConcurrent sẽ luôn thắng.

**Bài 17.** Không thể bảo đảm chưa email nào gửi hoặc mọi email gửi đúng một lần chỉ dựa trên collector. Các side effect đã chạy trước lỗi có thể không hoàn tác. Nên **tạo kế hoạch/danh sách người nhận** bằng hàm thuần và collector, rồi thực thi I/O ở tầng riêng có quy tắc retry, deduplication, idempotency, timeout và logging phù hợp.

**Bài 18.** T = Long, A = kiểu tích lũy mutable chứa count/total, R = kiểu Summary bất biến. Identity (0,0) trung hòa phép cộng. Combiner cộng count và total từ hai vùng độc lập. Không IDENTITY_FINISH vì cần biến A thành R. Cần xác thực dữ liệu không âm, xử lý overflow của long và các yêu cầu tài chính/nghiệp vụ.

## 16. Tổng kết và các quy tắc cần nhớ

| Quy tắc | Câu hỏi thực hành |
| --- | --- |
| **Identity** | Container rỗng có là phần tử đơn vị khi gộp không? |
| **Associativity** | Đổi cách nhóm gộp có làm sai kết quả không? |
| **Accumulator–combiner compatibility** | Chia nguồn ra rồi gộp có tương đương tích lũy liên tục không? |
| **Equivalence** | So sánh đúng theo List, Set, Map, số học hay quy tắc domain chưa? |
| **Ordering** | Thứ tự encounter có phải một phần của kết quả không? |
| **Concurrent safety** | Có được nhiều thread cùng cập nhật một A không? |
| **Identity finish** | Có thực sự không cần chuyển A thành R không? |
| **Non-interference / statelessness** | Callback có thay đổi nguồn hoặc phụ thuộc state mutable ngoài không? |
| **Failure / side effects** | Có đang trông chờ collect bảo đảm rollback hay exactly-once không? |
| **Performance** | Parallel có lợi thực tế sau khi đo không? |

### Ghi nhớ ngắn

- **Thu thập song song** có thể phân chia nguồn, tạo nhiều vùng tích lũy rồi dùng **combiner**. Runtime không cam kết một cách phân hoạch cố định.
- **Collector đúng** cần supplier cho identity, accumulator tương thích combiner và phép gộp có tính kết hợp theo quan hệ kết quả cần công bố. **Chỉ riêng combiner có tính kết hợp chưa đủ**.
- **Tính tương đương** tùy loại kết quả. List ordered cần đúng thứ tự; Set so sánh theo phần tử; Map theo ánh xạ; số thực cần chính sách sai số phù hợp.
- **CONCURRENT** cho phép nhiều thread cập nhật cùng một accumulator khi ngữ cảnh thu thập cho phép, còn collector không CONCURRENT vẫn có thể dùng song song qua **vùng tích lũy độc lập**.
- **UNORDERED** nói rằng thứ tự encounter không quan trọng với kết quả; **IDENTITY_FINISH** nói rằng có thể dùng trực tiếp A làm R. Không thêm characteristic để “tăng tốc” nếu không đúng.
- **Mutable reduction** được phép trong collector theo hợp đồng sở hữu container. Nó không phải giấy phép dùng global ArrayList, counter hoặc I/O side effects tùy ý trong callback.
- **Các quy luật đại số** giúp đánh giá khả năng xử lý song song; **kiểm thử và benchmark** giúp phát hiện lỗi thực tế và đo chi phí, nhưng không thay thế được quy luật.

Khi cần quyết định một Collector có thể chuyển từ **stream()** sang **parallelStream()** hay không, đừng chỉ hỏi “lần thử này có ra cùng kết quả không?”. Hãy hỏi chính xác hơn: **“Tôi có thể chia dữ liệu theo bất kỳ cách hợp lệ nào, tích lũy từng phần, kết hợp các phần theo hợp đồng mà vẫn nhận kết quả tương đương về ngữ nghĩa không?”**. Câu trả lời cho câu hỏi ấy là nền tảng của thu thập đúng và an toàn trong Java Stream API.
