# Không can thiệp vào nguồn và tránh hàm hành vi có trạng thái

Trong Java, **Stream API** cho phép diễn đạt xử lý dữ liệu bằng một chuỗi phép biến đổi như **filter**, **map**, **sorted** và **collect**. Cú pháp này khiến chương trình giống phép hợp thành các hàm: mỗi bước mô tả *cần biến đổi dữ liệu thế nào* thay vì tự viết vòng lặp quản lý từng phần tử. Tuy nhiên, một pipeline trông gọn gàng vẫn có thể rất khó hiểu nếu callback **sửa dữ liệu nguồn** hoặc **đọc/ghi trạng thái thay đổi bên ngoài**.

Hai quy tắc thiết kế quan trọng nhất là **non-interference** (không can thiệp vào nguồn dữ liệu của stream) và **stateless behavioral parameters** (các hàm hành vi không phụ thuộc trạng thái có thể thay đổi trong quá trình xử lý). Đây không chỉ là lời khuyên thẩm mỹ: Stream có thể **đánh giá lười**, **rút ngắn phép tính**, **tối ưu bỏ qua một số thao tác**, hoặc **xử lý song song**. Tác dụng phụ và trạng thái chia sẻ làm các giả định ấy trở nên mong manh.

Bài thuộc chương **Stream API** của module **FUNCTIONAL_PROGRAMMING**, kết nối các khái niệm pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, lazy evaluation và cách suy luận về tác dụng phụ. Ta sẽ làm rõ non-interference khác gì statelessness, khi nào thay đổi dữ liệu nguồn gây lỗi, cách chọn **map/filter/reduce/collect** thay cho biến tích lũy bên ngoài và cách thiết kế code dễ kiểm thử trong cả stream tuần tự lẫn song song.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả đúng **nguồn dữ liệu (source)**, các **phép toán trung gian**, phép toán **kết thúc** và thời điểm pipeline thực thi.
2. Giải thích **non-interference**: callback và tác nhân bên ngoài không nên sửa nguồn trong lúc stream đang xử lý, trừ trường hợp nguồn có hợp đồng đồng thời tương thích.
3. Phân biệt **lambda stateless**, lambda có **stateful behavior** và lambda có **tác dụng phụ quan sát được**.
4. Nhận diện nguy cơ **ConcurrentModificationException**, kết quả khó dự đoán và **race condition**, nhưng không nhầm một ngoại lệ cụ thể với lời bảo đảm phát hiện mọi lỗi.
5. Thay việc mutate danh sách/biến kết quả bên ngoài bằng **map**, **filter**, **reduce**, **collect** hoặc một nguồn dữ liệu được chụp rõ ràng.
6. Giải thích vì sao **AtomicInteger** hoặc **Collections.synchronizedList** chưa biến một callback phụ thuộc trạng thái thành stateless.
7. Đánh giá đúng hành vi với **parallelStream**, **forEach**, **forEachOrdered**, **peek** và tối ưu hóa của terminal operation.
8. Thiết kế bài kiểm thử xác minh dữ liệu nguồn không đổi, phép biến đổi rõ kiểu và kết quả lặp lại được.

## 1. Mô hình Stream: nguồn, pipeline và đánh giá lười

Một stream diễn đạt chuỗi xử lý theo ba thành phần:

~~~text
Nguồn (source)
    |
    v
filter / map / distinct / sorted ...    <-- intermediate operations
    |
    v
collect / reduce / count / forEach ...  <-- terminal operation
    |
    v
Kết quả hoặc tác dụng phụ có chủ đích
~~~

Ví dụ Java 8+:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.stream.Collectors;

List<String> original = new ArrayList<>(
    Arrays.asList("  alpha ", "  ", " beta ")
);

List<String> normalized = original.stream()
    .map(String::trim)
    .filter(text -> !text.isEmpty())
    .map(text -> text.toUpperCase(Locale.ROOT))
    .collect(Collectors.toList());

System.out.println(normalized); // [ALPHA, BETA]
System.out.println(original);   // [  alpha ,   ,  beta ]
~~~

**original** là nguồn. Ba thao tác **map/filter/map** tạo các bước trung gian; **collect** kích hoạt việc duyệt dữ liệu và tập hợp kết quả. Trong ví dụ, các callback không sửa **original**; chúng chuyển mỗi giá trị thành giá trị mới, hoặc quyết định giữ/bỏ phần tử.

### 1.1. Pipeline không chạy chỉ vì đã được mô tả

~~~java
import java.util.Arrays;
import java.util.stream.Stream;

Stream<String> pipeline = Arrays.asList(" A ", " B ")
    .stream()
    .map(value -> {
        System.out.println("Đang chuẩn hóa " + value);
        return value.trim();
    });

System.out.println("Đã xây pipeline");
// Cho đến đây callback map chưa được gọi.

long size = pipeline.count();
~~~

Stream có cơ chế **lazy evaluation** đối với các thao tác trung gian. Nhưng không nên dùng dòng log bên trong **map** làm bằng chứng rằng callback chắc chắn được gọi mỗi lần terminal operation chạy. Một số terminal operation có thể **tính kết quả mà không cần duyệt toàn bộ nguồn** nếu biết đủ thông tin. Chẳng hạn, với nguồn có kích thước đã biết, **count()** có thể không gọi mapper vì map không thay đổi số phần tử.

Muốn **thấy callback được gọi một cách có chủ đích**, dùng terminal operation thực sự cần giá trị đã biến đổi, chẳng hạn:

~~~java
List<String> normalized = Arrays.asList(" A ", " B ")
    .stream()
    .map(String::trim)
    .collect(java.util.stream.Collectors.toList());
~~~

Quy tắc quan trọng: **đừng đặt hành động thiết yếu vào map/peek chỉ để trông chờ nó sẽ chạy**, và đừng suy luận thứ tự side effects từ thứ tự viết source code nếu Stream có quyền tối ưu hóa hay chạy song song.

### 1.2. Stream là pipeline dùng một lần

~~~java
import java.util.stream.Stream;

Stream<Integer> values = Stream.of(1, 2, 3);
long count = values.count();

// KHÔNG được tái sử dụng stream đã kết thúc:
// long another = values.count(); // Có thể ném IllegalStateException.
~~~

Muốn xử lý lại cùng một tập dữ liệu, hãy **tạo stream mới từ nguồn**. Điều đó khác với việc giữ một pipeline như đối tượng dữ liệu có thể gọi nhiều lần. Nếu nguồn là mutable và đã thay đổi giữa hai lần tạo stream, kết quả cũng có thể khác.

### 1.3. Stream không đồng nghĩa danh sách bất biến

Một lời gọi **source.stream()** không sao chép hay đóng băng toàn bộ nguồn. Với nguồn là ArrayList, một stream thường dựa trên **các phần tử của chính ArrayList** khi được duyệt. Việc có Stream không tự ngăn các tham chiếu khác sửa nguồn.

Vì vậy, muốn suy luận chính xác, ta phải biết **ai sở hữu nguồn**, **nguồn có thể thay đổi không**, và **khi nào terminal operation chạy**.

## 2. Non-interference: không sửa nguồn trong khi xử lý

**Non-interference** là yêu cầu các *behavioral parameters* như lambda truyền vào map/filter không can thiệp vào **nguồn dữ liệu của stream**, khi nguồn không được thiết kế để hỗ trợ việc thay đổi đồng thời trong lúc duyệt.

Ví dụ cần tránh:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<Integer> source = new ArrayList<>(
    Arrays.asList(1, 2, 3, 4, 5)
);

// KHÔNG NÊN LÀM:
// List<Integer> selected = source.stream()
//     .filter(n -> {
//         if (n % 2 == 0) source.remove(n);
//         return n % 2 == 0;
//     })
//     .collect(Collectors.toList());
~~~

Callback **filter** vừa duyệt **source** vừa xóa phần tử từ chính **source**. Trên một số lần chạy, mã kiểu này có thể ném **ConcurrentModificationException**; trường hợp khác có thể cho kết quả khó dự đoán. **Không có bảo đảm rằng mọi can thiệp đều bị phát hiện bằng ngoại lệ**.

### 2.1. Viết đúng bằng phép biến đổi có kết quả mới

~~~java
List<Integer> source = new ArrayList<>(
    Arrays.asList(1, 2, 3, 4, 5)
);

List<Integer> evens = source.stream()
    .filter(n -> n % 2 == 0)
    .collect(Collectors.toList());

System.out.println(evens);  // [2, 4]
System.out.println(source); // [1, 2, 3, 4, 5]
~~~

Ta mô tả **danh sách cần thu được** bằng giá trị kết quả thay vì sửa nguồn trong lúc đang duyệt. Với bài toán cần xóa phần tử ngay trong collection, một lựa chọn khác là dùng **removeIf** như **một thao tác cập nhật riêng biệt** khi không có stream đang duyệt:

~~~java
List<Integer> values = new ArrayList<>(
    Arrays.asList(1, 2, 3, 4, 5)
);

values.removeIf(n -> n % 2 == 0);
System.out.println(values); // [1, 3, 5]
~~~

**removeIf** chủ động mutate collection theo hợp đồng của nó. Đây không phải phép biến đổi thuần túy, nhưng ít nhất thao tác ghi được đặt **ở một ranh giới rõ ràng**, không xen vào pipeline Stream của cùng nguồn.

### 2.2. Không phải chỉ lambda mới có thể can thiệp

Một thread khác cũng có thể sửa ArrayList trong khi stream đang thực thi:

~~~java
// Phác thảo tình huống cần tránh:
//
// Thread A: source.stream().filter(...).collect(...)
// Thread B: source.add(newItem) hoặc source.remove(...)
//
// Nếu nguồn không hỗ trợ truy cập đồng thời theo hợp đồng,
// không thể giả định pipeline cho kết quả nhất quán.
~~~

Trình biên dịch Java **không biết** một thread khác có đang sửa source hay không. Một số collection có cơ chế phát hiện thay đổi cấu trúc kiểu *fail-fast*, nhưng đây thường là **nỗ lực phát hiện lỗi**, không phải cơ chế bảo đảm đồng bộ hoặc an toàn dữ liệu.

### 2.3. Sửa phần tử cũng có thể phá suy luận

Giả sử danh sách chứa các đối tượng mutable:

~~~java
class Item {
    String code;

    Item(String code) {
        this.code = code;
    }
}

List<Item> items = Arrays.asList(
    new Item(" a "), new Item(" b ")
);

// Nên tránh khi muốn pipeline biến đổi dữ liệu thuần túy:
// items.stream()
//     .map(item -> {
//         item.code = item.code.trim(); // Sửa đối tượng trong nguồn.
//         return item;
//     })
//     .collect(Collectors.toList());
~~~

Ngay cả khi không thêm/xóa phần tử khỏi danh sách, **thay đổi trạng thái object nằm trong nguồn** có thể làm kết quả của các callback khác thay đổi và gây vấn đề chia sẻ dữ liệu. Nếu phải giữ dữ liệu đầu vào bất biến, hãy tạo **giá trị mới** thay vì sửa item tại chỗ.

~~~java
import java.util.stream.Collectors;

List<Item> normalizedItems = items.stream()
    .map(item -> new Item(item.code.trim()))
    .collect(Collectors.toList());
~~~

Kết quả vẫn dùng class Item mutable trong ví dụ, nên chỉ tạo các object mới **chưa đủ để bảo đảm bất biến sâu**; cần thiết kế đối tượng kết quả bất biến và kiểm soát quyền sở hữu tham chiếu khi yêu cầu thật sự đòi immutability.

## 3. Hàm hành vi stateless khác hàm chỉ “không sửa nguồn”

Một **stateless behavioral parameter** có kết quả **không phụ thuộc vào trạng thái có thể thay đổi trong quá trình thực thi stream**. Quy tắc này liên quan đến non-interference nhưng **không phải một điều duy nhất**.

### 3.1. Lambda stateless

~~~java
import java.util.function.Function;
import java.util.function.Predicate;

Function<Integer, Integer> square = n -> n * n;
Predicate<Integer> positive = n -> n > 0;

List<Integer> squares = Arrays.asList(-2, -1, 0, 2, 3)
    .stream()
    .filter(positive)
    .map(square)
    .collect(Collectors.toList());

System.out.println(squares); // [4, 9]
~~~

**square** và **positive** chỉ phụ thuộc đối số. Với cùng số đầu vào, kết quả có cùng giá trị; hai callback không truy cập trạng thái mutable và không sửa nguồn.

### 3.2. Lambda phụ thuộc biến đếm bên ngoài

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger next = new AtomicInteger(0);

List<Integer> indexed = Arrays.asList(10, 20, 30)
    .stream()
    .map(value -> value + next.getAndIncrement())
    .collect(Collectors.toList());

System.out.println(indexed); // Có thể là [10, 21, 32] khi duyệt tuần tự theo thứ tự.
~~~

Ở đây kết quả của mapper **không chỉ phụ thuộc value**: nó còn phụ thuộc **số lần các callback đã được gọi**. Nếu Stream chạy song song hoặc được tối ưu khác, mối quan hệ giữa phần tử và chỉ số được cấp có thể thay đổi. Vì vậy callback trên là **stateful**.

AtomicInteger khiến phép tăng đếm có tính nguyên tử, nhưng **không làm phép ánh xạ trở thành stateless** và **không bảo đảm cách gán chỉ số ổn định cho từng phần tử** trong parallel stream.

### 3.3. Không sửa nguồn vẫn có thể stateful

~~~java
java.util.concurrent.atomic.AtomicInteger threshold =
    new java.util.concurrent.atomic.AtomicInteger(2);

List<Integer> selected = Arrays.asList(1, 2, 3, 4)
    .stream()
    .filter(n -> n > threshold.getAndIncrement())
    .collect(Collectors.toList());
~~~

Lambda không mutate danh sách nguồn, nhưng **điều kiện filter** lại thay đổi theo trạng thái counter. Đây là lỗi **statelessness** chứ không phải nhất thiết là lỗi sửa cấu trúc source.

Hai câu hỏi cần tách riêng:

| Câu hỏi | Nếu “có” thì rủi ro gì? |
| --- | --- |
| Callback có thay đổi **nguồn stream** không? | Vi phạm non-interference với nguồn không hỗ trợ thay đổi đồng thời |
| Kết quả callback có phụ thuộc **trạng thái thay đổi** không? | Vi phạm statelessness, gây kết quả phụ thuộc lịch/thứ tự chạy |

Một callback còn có thể có tác dụng phụ **không làm đổi giá trị trả về**, ví dụ ghi log. Tác dụng phụ vẫn cần được đánh giá riêng; **stateless**, **pure** và **non-interfering** là những khái niệm liên quan nhưng không đồng nhất.

## 4. Thay trạng thái bên ngoài bằng phép biến đổi tường minh

Phần lớn callback stateful xuất hiện vì người viết cố dùng Stream để mô phỏng **vòng lặp có biến tích lũy**. Cách khắc phục tốt hơn là xác định **dữ liệu đầu ra mong muốn** và chọn phép toán Stream phù hợp.

### 4.1. Muốn tạo danh sách mới: dùng map + collect

Sai về ý tưởng:

~~~java
List<String> output = new ArrayList<>();

// Không nên để map/forEach tùy tiện mutate output:
// source.stream()
//     .map(text -> {
//         output.add(text.trim());
//         return text;
//     })
//     .count();
~~~

Trong ví dụ này, output là **trạng thái ngoài**, còn giá trị do map trả lại không được dùng để xây dựng kết quả. Với count có thể không duyệt mapper, danh sách output có thể không phản ánh ý định. Cách đúng:

~~~java
List<String> source = Arrays.asList(" A ", " B ", " C ");

List<String> output = source.stream()
    .map(String::trim)
    .collect(Collectors.toList());

System.out.println(output); // [A, B, C]
~~~

Ở đây **collect** là nơi tập hợp giá trị; không cần callback tự sửa một danh sách do caller giữ.

### 4.2. Muốn lọc phần tử: dùng filter

~~~java
List<Integer> numbers = Arrays.asList(1, 2, 3, 4, 5, 6);

List<Integer> even = numbers.stream()
    .filter(n -> n % 2 == 0)
    .collect(Collectors.toList());

System.out.println(even); // [2, 4, 6]
~~~

Không cần làm thủ thuật xóa phần tử lẻ từ numbers bên trong filter. Bước filter là **một điều kiện T -> boolean**, nên hãy ưu tiên điều kiện phụ thuộc vào chính T và những giá trị cấu hình ổn định.

### 4.3. Muốn gắn chỉ số: dùng nguồn chỉ số riêng

Java Stream không có **zipWithIndex** trực tiếp trong Stream API cơ bản. Dùng bộ đếm mutable trong map là một cách dễ tạo kết quả không ổn định; với dữ liệu có thứ tự cố định và truy cập theo chỉ số hiệu quả, có thể dùng **IntStream.range**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<String> names = Arrays.asList("Milo", "Luna", "Nova");

List<String> numbered = IntStream.range(0, names.size())
    .mapToObj(index -> index + ": " + names.get(index))
    .collect(Collectors.toList());

System.out.println(numbered);
// [0: Milo, 1: Luna, 2: Nova]
~~~

**index** đến từ nguồn giá trị được xác định tường minh, không phải một counter được cập nhật theo lịch gọi callback. Khi nguồn không đổi, phép tính có thể được suy luận theo từng index độc lập.

Lưu ý: cách này thường thích hợp với **ArrayList** hoặc cấu trúc truy cập chỉ số nhanh. Với **LinkedList**, gọi get(index) lặp lại có thể tốn chi phí lớn. Không dùng cách gắn chỉ số này nếu danh sách đang bị sửa đồng thời; cần một snapshot ổn định hoặc API dữ liệu khác.

### 4.4. Muốn tính tổng hoặc thống kê: dùng primitive stream

~~~java
List<Integer> amounts = Arrays.asList(5, 10, 15);

int total = amounts.stream()
    .mapToInt(Integer::intValue)
    .sum();

long count = amounts.stream()
    .filter(n -> n > 5)
    .count();

System.out.println(total); // 30
System.out.println(count); // 2
~~~

Không cần **AtomicInteger sum** đặt ngoài pipeline rồi increment trong forEach. Dùng **sum**, **count**, **average**, **min/max** hoặc reduce biểu đạt kết quả trực tiếp và có những hợp đồng rõ về kết hợp.

### 4.5. Muốn phân nhóm dữ liệu: dùng Collector

~~~java
import java.util.Map;
import java.util.List;
import java.util.Arrays;
import java.util.stream.Collectors;

List<String> words = Arrays.asList(
    "apple", "ant", "banana", "book", "cat"
);

Map<Character, List<String>> byFirstLetter = words.stream()
    .collect(Collectors.groupingBy(word -> word.charAt(0)));

System.out.println(byFirstLetter.get('a')); // [apple, ant]
~~~

Classifier **word -> word.charAt(0)** không cần biết nhóm đã được tạo đến đâu. Collector chịu trách nhiệm xây dựng các nhóm, thay vì để callback tự thay đổi một HashMap nằm bên ngoài. **groupingBy** có thể dùng bộ nhớ và dữ liệu trạng thái *bên trong collector*, nhưng đó là cơ chế gom kết quả có hợp đồng riêng, không phải callback tự chia sẻ một Map tùy ý.

### 4.6. Các thao tác stateful do thư viện quản lý không bị cấm

Java Stream có một số **stateful intermediate operations** như **distinct**, **sorted** và trong những ngữ cảnh nhất định **limit/skip**. Chúng có thể cần nhớ phần tử đã thấy, sắp xếp hoặc quản lý vị trí, nhưng được Stream API triển khai theo hợp đồng riêng.

~~~java
List<Integer> sortedUnique = Arrays.asList(3, 1, 3, 2, 1)
    .stream()
    .distinct()
    .sorted()
    .collect(Collectors.toList());

System.out.println(sortedUnique); // [1, 2, 3]
~~~

**Không được đánh đồng “tránh callback stateful” với “không bao giờ dùng sorted/distinct”.** Điều cần tránh là **trạng thái tự tạo bên ngoài mà kết quả lambda phụ thuộc vào**, trong khi thư viện không thể quản lý nó an toàn. Các thao tác built-in có state vẫn có thể tốn bộ nhớ hoặc giảm khả năng tối ưu song song; cần đo khi dữ liệu lớn.

## 5. Tác dụng phụ trong Stream: forEach, forEachOrdered và peek

**Tác dụng phụ** là hành vi có thể quan sát ngoài giá trị trả về: ghi log, sửa danh sách, cập nhật biến dùng chung, gọi API hoặc ghi cơ sở dữ liệu. Không phải mọi tác dụng phụ đều bị cấm, nhưng chúng cần **vị trí và hợp đồng rõ ràng**.

### 5.1. forEach là terminal operation dành cho hành động

~~~java
Arrays.asList("A", "B", "C")
    .stream()
    .forEach(System.out::println);
~~~

**forEach** được thiết kế để thực hiện một hành động với các phần tử. Việc in ra console là tác dụng phụ có chủ đích. Nhưng nếu mục tiêu là **thu thập dữ liệu đầu ra**, dùng collect sẽ thể hiện ý định rõ hơn:

~~~java
List<String> uppercase = Arrays.asList("a", "b", "c")
    .stream()
    .map(String::toUpperCase)
    .collect(Collectors.toList());
~~~

Trong **parallel stream**, forEach không nhất thiết thực hiện theo thứ tự xuất hiện (*encounter order*), và hành động có thể chạy trên nhiều thread. Với stream có thứ tự, ngay cả khi muốn xử lý tuần tự rõ ràng, nên kiểm tra liệu side effect phải được **tách ra sau khi collect** hay không.

### 5.2. forEachOrdered giữ thứ tự quan sát theo encounter order

~~~java
import java.util.stream.IntStream;

IntStream.rangeClosed(1, 5)
    .parallel()
    .forEachOrdered(System.out::println);
// Với stream có encounter order: in 1, 2, 3, 4, 5.
~~~

**forEachOrdered** bảo đảm hành động được thực hiện theo encounter order **nếu stream có encounter order**. Nó cũng tạo quan hệ *happens-before* giữa các hành động kế tiếp trong thứ tự ấy, nhưng **không hứa mọi callback chạy cùng một thread**. Việc ép thứ tự có thể làm giảm lợi ích chạy song song.

Không nên dùng forEachOrdered để lấp một thiết kế mà bản chất cần **tính toán có thứ tự và trả kết quả**. Khi đó, thuật toán tuần tự rõ ràng hoặc dữ liệu có chỉ số có thể dễ hiểu hơn.

### 5.3. peek hữu ích cho quan sát, không phù hợp logic cốt lõi

~~~java
List<Integer> values = Arrays.asList(1, 2, 3)
    .stream()
    .peek(n -> System.out.println("Nhận " + n))
    .map(n -> n * 2)
    .collect(Collectors.toList());
~~~

**peek** thường dùng để quan sát phần tử đi qua một điểm trong pipeline khi debug. Không nên dùng để lưu đơn hàng, tính chỉ số, ghi trạng thái giao dịch hoặc làm bất kỳ thao tác mà chương trình **bắt buộc phải thực hiện**.

### 5.4. Vì sao peek/map có thể không chạy ở một số pipeline?

~~~java
import java.util.Arrays;

long amount = Arrays.asList("A", "B", "C")
    .stream()
    .peek(System.out::println)
    .count();

// Không được lấy việc có/không có dòng log làm điều kiện nghiệp vụ.
~~~

Trong triển khai Java hiện đại với nguồn có kích thước đã biết, **count** có thể tính số phần tử mà không cần thực thi thao tác peek. Java Stream API cho phép **tối ưu bỏ qua các thao tác trung gian khi chứng minh chúng không ảnh hưởng kết quả**, kể cả việc side effect bên trong callback không được chạy trong những trường hợp ấy.

Những terminal operation như **forEach/forEachOrdered** là trường hợp có hợp đồng thực thi hành động theo phần tử tương ứng, nhưng các callback trung gian vẫn không nên gánh tác dụng phụ thiết yếu. **Không có bảo đảm chung rằng side effect của behavioral parameter trung gian luôn được chạy đủ mọi phần tử hoặc đúng thứ tự mong đợi**.

### 5.5. Khi I/O là yêu cầu chính, chọn ranh giới minh bạch

Ví dụ gửi một loạt thông báo không có phụ thuộc giữa các phần tử:

~~~java
// Phác thảo: notifier được cấp bởi tầng I/O.
// messages.stream()
//     .filter(this::isEligible)
//     .forEach(notifier::send);
~~~

Ý tưởng có thể hợp lệ nếu **mục tiêu thực sự là chạy hành động cho các phần tử** và tầng điều phối đã định rõ cơ chế xử lý lỗi, retry, trùng lặp, giới hạn tải và thứ tự. Nhưng Stream không tự cung cấp transaction, idempotency hoặc exactly-once delivery. Với I/O quan trọng, thường nên:

1. **Tính tập công việc** bằng hàm thuần túy.
2. **Xác thực và ghi nhận** những công việc cần thực hiện.
3. **Thực thi ở ranh giới I/O có kiểm soát**, có xử lý lỗi, backpressure, retry hoặc transaction theo yêu cầu.

Nhờ vậy, Stream xử lý dữ liệu; lớp shell điều phối tác dụng phụ.

## 6. Parallel stream phơi bày rủi ro trạng thái chia sẻ

Một pipeline tuần tự có callback stateful đôi khi **có vẻ hoạt động đúng** vì các callback được gọi theo thứ tự quen thuộc. Việc chuyển sang **parallel()** có thể khiến lỗi lộ rõ.

### 6.1. Không ghi vào ArrayList dùng chung bằng forEach song song

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;

List<Integer> output = new ArrayList<>();

// KHÔNG AN TOÀN:
// IntStream.range(0, 10_000)
//     .parallel()
//     .forEach(output::add);
~~~

**ArrayList** không an toàn cho thao tác thêm phần tử đồng thời như trên. Có thể gặp thiếu dữ liệu, kết quả sai, ngoại lệ hoặc hành vi không mong muốn. Không nên coi việc một lần chạy cho đúng số lượng là bằng chứng an toàn.

Thay bằng Collector:

~~~java
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<Integer> output = IntStream.range(0, 10_000)
    .parallel()
    .boxed()
    .collect(Collectors.toList());

System.out.println(output.size()); // 10000
~~~

Với **IntStream.range** có encounter order và collector này, danh sách kết quả giữ encounter order. **Collectors.toList()** không công bố một bảo đảm tổng quát về kiểu triển khai, khả năng sửa đổi hoặc thread safety của danh sách trả về; không nên phụ thuộc vào những đặc tính chưa được hứa.

### 6.2. SynchronizedList không giải quyết statelessness

~~~java
import java.util.Collections;
import java.util.ArrayList;

List<Integer> output =
    Collections.synchronizedList(new ArrayList<Integer>());

IntStream.range(0, 1_000)
    .parallel()
    .forEach(output::add);
~~~

Ở đây, các lời gọi add thông qua wrapper được đồng bộ theo hợp đồng của synchronizedList. Nhưng thứ tự phần tử trong output **không được bảo đảm theo thứ tự nguồn**, và callback vẫn thực hiện side effect lên danh sách bên ngoài. Nếu bài toán cần một danh sách kết quả có thứ tự, **collect** rõ nghĩa và dễ bảo trì hơn.

Synchronized wrapper cũng không tự khiến **mọi chuỗi thao tác phức hợp** trở nên nguyên tử, không khắc phục vấn đề dữ liệu nguồn bị sửa ngoài thời điểm cho phép, và không thay thế kiểm soát vòng đời.

### 6.3. AtomicInteger an toàn một thao tác nhưng không ổn định về ghép cặp

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

AtomicInteger sequence = new AtomicInteger();

List<String> labels = IntStream.range(0, 8)
    .parallel()
    .mapToObj(n -> sequence.getAndIncrement() + ":" + n)
    .collect(Collectors.toList());
~~~

Mỗi phép incrementAndGet hoặc getAndIncrement có thể là **thao tác nguyên tử**, nhưng phần tử n nào nhận chỉ số nào phụ thuộc **thứ tự callback thật sự được chạy**. Một danh sách labels được collect theo encounter order vẫn có thể chứa các chỉ số gán **không tăng theo n**.

Nếu muốn chỉ số ổn định, dùng trực tiếp giá trị n từ IntStream.range:

~~~java
List<String> labels = IntStream.range(0, 8)
    .parallel()
    .mapToObj(n -> n + ":" + n)
    .collect(Collectors.toList());
~~~

### 6.4. Không mặc định parallel luôn nhanh hơn

Parallel stream có chi phí tách công việc, phối hợp task, cấp phát, kết hợp kết quả và tranh chấp tài nguyên. Với lượng dữ liệu nhỏ, callback rất nhẹ, I/O chặn hoặc thao tác yêu cầu encounter order, chi phí có thể **lớn hơn lợi ích**.

Hãy đo độ trễ và throughput trên workload đại diện; nếu phần lớn công việc là **I/O**, parallelStream không tự là giải pháp điều phối bất đồng bộ đáng tin cậy. Các hệ thống cần giới hạn kết nối, retry và timeout thường phù hợp với **executor hoặc cơ chế async có chính sách riêng**.

## 7. Reduce và collect: tích lũy kết quả đúng cách

Rất nhiều callback stateful tồn tại chỉ để **tính tổng, nối chuỗi, tạo danh sách hoặc gộp thống kê**. Stream API có công cụ riêng cho các bài toán này.

### 7.1. Reduce: kết hợp các giá trị bằng phép toán thích hợp

~~~java
import java.util.Arrays;

int sum = Arrays.asList(1, 2, 3, 4)
    .stream()
    .reduce(0, Integer::sum);

System.out.println(sum); // 10
~~~

Với reduction song song, phép kết hợp phải tuân thủ các điều kiện về **identity**, **associativity** và không can thiệp nguồn. Nếu callback phụ thuộc trạng thái mutable hoặc phép toán không kết hợp, kết quả có thể phụ thuộc cách Stream chia nhóm dữ liệu.

Ví dụ phép trừ **không có tính kết hợp**:

~~~java
int subtraction = Arrays.asList(1, 2, 3)
    .stream()
    .reduce(0, (left, right) -> left - right);
// Kết quả khi duyệt tuần tự: -6.
// Không lấy phép trừ này làm phép reduce song song đúng nghĩa.
~~~

Đối với **double**, ngay cả phép cộng cũng không luôn kết hợp hoàn toàn theo **bit** vì làm tròn số thực. Cần xác định yêu cầu sai số, độ ổn định và có thể chọn chiến lược tổng hợp phù hợp cho bài toán tài chính/khoa học.

### 7.2. Không dùng reduce với một container mutable chung

~~~java
import java.util.ArrayList;
import java.util.List;

// MẪU CẦN TRÁNH:
// List<String> result = source.parallelStream().reduce(
//     new ArrayList<String>(),
//     (list, item) -> {
//         list.add(item);
//         return list;
//     },
//     (left, right) -> {
//         left.addAll(right);
//         return left;
//     }
// );
~~~

Overload reduce có **identity dạng một giá trị**, không phải lời hứa tạo **mỗi luồng một container mới**. Mutate identity hoặc accumulator như trên phá hợp đồng reduction thích hợp và đặc biệt nguy hiểm khi chạy song song.

Nếu muốn **thu thập vào một danh sách**, dùng:

~~~java
List<String> result = source.parallelStream()
    .collect(Collectors.toList());
~~~

### 7.3. Collect được thiết kế cho mutable reduction có quản lý

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;
import java.util.stream.Collectors;

List<String> names = Arrays.asList(" A ", " B ", " C ")
    .parallelStream()
    .map(String::trim)
    .collect(Collectors.toList());
~~~

Collector có các thành phần như **supplier**, **accumulator**, **combiner** và (tùy trường hợp) **finisher**. Nó có thể dùng **trạng thái mutable cục bộ trong container kết quả**, nhưng các thao tác được tổ chức theo hợp đồng collector; đó không đồng nghĩa lambda map/filter được phép ghi tùy tiện vào một ArrayList ngoài pipeline.

Một collector ba đối số đơn giản:

~~~java
List<String> result = Arrays.asList("a", "b", "c")
    .parallelStream()
    .collect(
        ArrayList::new,
        List::add,
        List::addAll
    );
~~~

Mỗi phép tích lũy nhận container do cơ chế collect tạo và phối hợp theo hợp đồng; **không có một ArrayList toàn cục do người gọi chia sẻ cho mọi callback**. Với nhu cầu thông thường, **Collectors.toList()** có ý định rõ hơn việc tự viết collector.

### 7.4. Kết quả cần trạng thái không có nghĩa callback phải stateful

~~~java
import java.util.Map;
import java.util.stream.Collectors;

Map<Integer, Long> countsByLength = Arrays.asList(
    "a", "b", "ab", "cat", "to"
).stream().collect(
    Collectors.groupingBy(
        String::length,
        Collectors.counting()
    )
);

System.out.println(countsByLength); // {1=2, 2=2, 3=1} (thứ tự key không cam kết)
~~~

**String::length** là classifier stateless; collector quản lý việc cập nhật số đếm bên trong. Đừng tự tạo HashMap dùng chung và sửa nó từ filter/map chỉ để mô phỏng groupingBy.

## 8. Cách tạo nguồn ổn định và lựa chọn collection phù hợp

Tránh sửa nguồn trong lúc stream chạy là cần thiết, nhưng **một nguồn dễ bị sửa từ nơi khác** vẫn làm kết quả khó lặp lại. Khi dữ liệu mang tính nghiệp vụ và cần kiểm thử chính xác, nên xem xét **quyền sở hữu (ownership)** và **snapshot**.

### 8.1. Sao chép collection trước khi xử lý

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.stream.Collectors;

List<String> source = new ArrayList<>(
    Arrays.asList("a", "b", "c")
);

List<String> snapshot = Collections.unmodifiableList(
    new ArrayList<>(source)
);

List<String> result = snapshot.stream()
    .map(String::toUpperCase)
    .collect(Collectors.toList());

source.add("d");

System.out.println(snapshot); // [a, b, c]
System.out.println(result);   // [A, B, C]
~~~

**new ArrayList<>(source)** chụp lại cấu trúc và các tham chiếu phần tử tại một thời điểm. Wrapper **Collections.unmodifiableList** ngăn ghi thông qua tham chiếu snapshot. Nhưng đây chỉ là **bản sao nông (shallow copy)**: nếu phần tử là object mutable được chia sẻ, object ấy vẫn có thể bị sửa.

Nếu source đang được một thread khác ghi đồng thời trong lúc sao chép, thao tác tạo bản sao **không tự tạo snapshot nguyên tử**. Phải dùng cơ chế đồng bộ hoặc collection có hợp đồng snapshot/concurrent phù hợp với hệ thống.

### 8.2. Unmodifiable view không có nghĩa snapshot

~~~java
List<String> source = new ArrayList<>(
    Arrays.asList("a", "b")
);

List<String> view = Collections.unmodifiableList(source);

source.add("c");
System.out.println(view); // [a, b, c]
~~~

View chỉ **không cho sửa qua chính biến view**; nó vẫn phản ánh thay đổi của danh sách gốc. Nếu mục tiêu là cố định đầu vào, hãy **sao chép rồi bọc**, hoặc chọn một kiểu collection bất biến thích hợp.

### 8.3. List.of và List.copyOf theo phiên bản Java

Từ Java 9, có thể tạo danh sách không sửa được bằng **List.of**; từ Java 10 có **List.copyOf**:

~~~java
// Java 9+:
List<String> fixed = List.of("a", "b", "c");

// Java 10+:
List<String> copied = List.copyOf(source);
~~~

**List.of** không cho thêm/xóa/thay phần tử và không nhận null. **List.copyOf** tạo kết quả không sửa được, nhưng có thể tái sử dụng object nguồn nếu nguồn đã là collection không sửa được tương thích. Những API này **không đóng băng sâu** trạng thái object nằm trong danh sách. Với mã hỗ trợ Java 8, dùng cách sao chép và wrapper như mục 8.1.

### 8.4. Không phải mọi nguồn đều có cùng hợp đồng đồng thời

Một số cấu trúc được thiết kế để stream vẫn có thể duyệt khi nguồn thay đổi đồng thời. Ví dụ, **ConcurrentHashMap** hỗ trợ duyệt theo cơ chế *weakly consistent*; **CopyOnWriteArrayList** dùng chiến lược snapshot cho iterator/spliterator theo hợp đồng của nó. Nhưng ý nghĩa là:

- Trình duyệt có thể nhìn thấy một số thay đổi và bỏ qua một số thay đổi, tùy hợp đồng và thời điểm.
- Thường **không bảo đảm một ảnh chụp giao dịch duy nhất** của toàn bộ cấu trúc đang thay đổi.
- Các lambda truyền vào stream vẫn nên **stateless** và phải phù hợp tính chất nguồn.

~~~java
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<String, Integer> stock =
    new ConcurrentHashMap<>();
stock.put("A", 5);
stock.put("B", 8);

long positiveCount = stock.values()
    .stream()
    .filter(quantity -> quantity > 0)
    .count();
~~~

Ví dụ có thể chạy hợp lệ trên nguồn concurrent, nhưng nếu các thread khác thay đổi stock trong khi duyệt, **positiveCount không nhất thiết thể hiện một snapshot nguyên tử**. Không suy ra số lượng hàng còn lại chính xác cho giao dịch kinh doanh chỉ từ việc collection là thread-safe.

### 8.5. Chụp cả dữ liệu đầu vào và ngữ cảnh nghiệp vụ

Một callback có thể không sửa nguồn nhưng vẫn đọc **cấu hình mutable**:

~~~java
class PricingConfig {
    int minimum;

    PricingConfig(int minimum) {
        this.minimum = minimum;
    }
}

PricingConfig config = new PricingConfig(100);

// Callback phụ thuộc cấu hình có thể thay đổi:
// source.stream()
//     .filter(price -> price >= config.minimum);
~~~

Nếu config.minimum thay đổi trong khi stream xử lý, hai phần tử có thể được kiểm tra với **hai ngưỡng khác nhau**. Khi mong muốn một chính sách ổn định, hãy **chụp giá trị một lần** trước khi tạo pipeline:

~~~java
final int minimum = config.minimum;

List<Integer> accepted = Arrays.asList(80, 100, 120)
    .stream()
    .filter(price -> price >= minimum)
    .collect(Collectors.toList());
~~~

Đọc snapshot một lần tạo điều kiện để lambda chỉ phụ thuộc **price** và **minimum đã cố định**. Nếu việc đọc cấu hình phải nhất quán với nhiều trường khác, cần chụp một object cấu hình bất biến đồng bộ phù hợp, không chụp từng trường riêng rẽ rồi mặc định chúng thuộc cùng phiên bản.

## 9. Ví dụ hoàn chỉnh Java 8: xử lý dữ liệu không thay đổi nguồn

Ta xây dựng một chương trình nhỏ để tính doanh thu của các đơn đã được thanh toán và tạo danh sách mã đơn hợp lệ. Đây là tình huống giúp kiểm tra cả **dữ liệu nguồn**, **hàm stateless** và **kết quả collector**.

### 9.1. Mô hình đơn hàng bất biến

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.stream.Collectors;

public final class NonInterferingOrders {
    static final class Order {
        private final String id;
        private final long amountCents;
        private final boolean paid;

        Order(String id, long amountCents, boolean paid) {
            if (id == null || id.trim().isEmpty()) {
                throw new IllegalArgumentException("ID rỗng");
            }
            if (amountCents < 0L) {
                throw new IllegalArgumentException("Số tiền âm");
            }
            this.id = id;
            this.amountCents = amountCents;
            this.paid = paid;
        }

        String getId() {
            return id;
        }

        long getAmountCents() {
            return amountCents;
        }

        boolean isPaid() {
            return paid;
        }
    }

    static long paidTotal(List<Order> orders) {
        return orders.stream()
            .filter(Order::isPaid)
            .mapToLong(Order::getAmountCents)
            .sum();
    }

    static List<String> paidOrderIds(List<Order> orders) {
        return orders.stream()
            .filter(Order::isPaid)
            .map(order -> order.getId().trim())
            .map(id -> id.toUpperCase(Locale.ROOT))
            .collect(Collectors.toList());
    }

    public static void main(String[] args) {
        List<Order> source = new ArrayList<>(Arrays.asList(
            new Order(" o-1 ", 1_000L, true),
            new Order(" o-2 ", 2_500L, false),
            new Order(" o-3 ", 3_000L, true)
        ));

        List<Order> stableInput = Collections.unmodifiableList(
            new ArrayList<>(source)
        );

        long total = paidTotal(stableInput);
        List<String> ids = paidOrderIds(stableInput);

        if (total != 4_000L) {
            throw new AssertionError("Sai tổng tiền: " + total);
        }
        if (!ids.equals(Arrays.asList("O-1", "O-3"))) {
            throw new AssertionError("Sai danh sách ID: " + ids);
        }
        if (source.size() != 3 || stableInput.size() != 3) {
            throw new AssertionError("Đã sửa nguồn");
        }

        System.out.println(total); // 4000
        System.out.println(ids);   // [O-1, O-3]
    }
}
~~~

Ở đây các trường **final** và không có setter; Order không chứa những tham chiếu mutable được công bố cho caller. Vì vậy mô hình ví dụ đủ đơn giản để được xem như đối tượng bất biến. Trong ứng dụng thật, cần xét dữ liệu lồng, kiểu tiền tệ, overflow của long, làm tròn và các ràng buộc nghiệp vụ khác.

### 9.2. Vì sao pipeline này dễ suy luận?

- **Nguồn:** stableInput được chụp riêng, không bị pipeline thay đổi.
- **filter:** chỉ đọc trạng thái paid của từng Order.
- **mapToLong:** chỉ đọc amountCents; không ghi vào biến total bên ngoài.
- **map:** tạo String mới từ ID thay vì sửa Order.
- **collect:** tập hợp kết quả vào một collection do Stream quản lý.
- **Tác dụng phụ:** in console chỉ nằm trong main, sau khi kết quả đã được tính.

Chương trình có thể kiểm thử **paidTotal** và **paidOrderIds** bằng dữ liệu giả; không cần cơ sở dữ liệu hoặc API mạng. Việc tính tổng vẫn cần xem xét **tràn số nguyên long** khi dữ liệu lớn; muốn phát hiện overflow có thể dùng Math.addExact trong một phép reduce phù hợp với thiết kế, hoặc một kiểu tiền tệ hỗ trợ giới hạn/số lớn hơn.

### 9.3. Nếu thay callback bằng hành vi stateful?

Một cách viết không nên dùng:

~~~java
// Không khuyến nghị:
// long[] total = {0L};
// orders.stream()
//     .filter(Order::isPaid)
//     .forEach(order -> total[0] += order.getAmountCents());
~~~

Đoạn này biến mảng total thành **trạng thái chia sẻ ngoài stream**. Nó có thể cho kết quả mong đợi khi chạy tuần tự trong một số điều kiện, nhưng khó tái cấu trúc an toàn sang song song và không thể hiện phép tổng hợp ở mức giá trị. **mapToLong(...).sum()** rõ mục đích hơn.

## 10. Non-interference không phải “mọi bước đều độc lập về vị trí”

Trong một pipeline, có thể tồn tại quan hệ **phụ thuộc thứ tự**, **cắt ngắn** và **giữ/bỏ phần tử**. Statelesness của callback không phủ nhận những tính chất đó.

### 10.1. Short-circuit có thể chỉ đọc một phần nguồn

~~~java
import java.util.Arrays;

boolean containsNegative = Arrays.asList(4, 3, -1, 2)
    .stream()
    .anyMatch(n -> n < 0);

System.out.println(containsNegative); // true
~~~

**anyMatch** có thể dừng ngay khi đã tìm thấy phần tử phù hợp. Nếu callback của anyMatch vừa gửi một thông báo mỗi lần được gọi, số lượng thông báo sẽ phụ thuộc **những phần tử được kiểm tra**, không nhất thiết là toàn bộ nguồn.

Tương tự, findFirst, findAny, allMatch, noneMatch và limit có thể tác động lượng công việc cần xử lý. **Tác dụng phụ bên trong callback không phải sổ cái chính xác về mọi phần tử của nguồn**.

### 10.2. findFirst và findAny khác nhau khi chạy song song

~~~java
import java.util.OptionalInt;
import java.util.stream.IntStream;

OptionalInt first = IntStream.range(0, 1_000)
    .parallel()
    .filter(n -> n % 37 == 0 && n > 0)
    .findFirst();

OptionalInt any = IntStream.range(0, 1_000)
    .parallel()
    .filter(n -> n % 37 == 0 && n > 0)
    .findAny();

System.out.println(first.orElse(-1)); // 37
// any có thể là một bội số 37 khác, tùy lúc xử lý.
~~~

Với nguồn range có encounter order, findFirst vẫn mang nghĩa **phần tử đầu theo thứ tự** thỏa predicate. FindAny được phép trả **bất kỳ phần tử phù hợp** nào, thuận lợi hơn cho xử lý song song. Predicate n -> ... vẫn stateless trong cả hai; chính terminal operation xác định chính sách lựa chọn.

### 10.3. sorted và distinct có state nội bộ nhưng callback vẫn nên thuần

~~~java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;

List<String> sorted = Arrays.asList("bb", "a", "ccc", "bb")
    .stream()
    .distinct()
    .sorted(Comparator.comparingInt(String::length))
    .collect(Collectors.toList());
~~~

Comparator **String::length** không dựa trên bộ đếm hay biến mutable. Phép sorted có thể cần lưu phần tử bên trong, nhưng comparator nên cung cấp **quan hệ so sánh ổn định**, tuân theo các ràng buộc của Comparator. Nếu comparator thay đổi kết quả giữa hai lần so sánh cùng cặp phần tử do biến global, sorted có thể trả kết quả sai hoặc vi phạm giả định thuật toán.

Với các phần tử có cùng độ dài, thứ tự tie trong sorted phụ thuộc hợp đồng của thao tác và nguồn có thứ tự hay không. Đừng dùng biến đếm bên ngoài comparator để “tự bẻ” thứ tự tie; hãy dùng **thenComparing** với khóa ổn định khi nghiệp vụ cần thứ tự phụ.

### 10.4. Tính toán có trạng thái cần mô hình hóa tường minh

Không phải bài toán nào cũng diễn đạt tốt chỉ với map/filter độc lập. Ví dụ:

- Tính số dư lũy kế sau từng giao dịch theo **thứ tự thời gian**.
- Tìm phiên đầu tiên vượt ngưỡng sau khi tích lũy các giá trị trước đó.
- Xử lý workflow mà bước sau phụ thuộc **kết quả I/O của bước trước**.

Đó là những bài toán có trạng thái hoặc có phụ thuộc thực sự. Thay vì lén dùng counter/mutable holder trong map, hãy cân nhắc:

1. **Vòng lặp tuần tự rõ ràng** với trạng thái cục bộ và kết quả được công bố sau cùng.
2. **reduce** nếu chỉ cần một giá trị tổng hợp và phép kết hợp thích hợp.
3. Một **state transition thuần túy** từ State và Input sang State mới, điều phối ở vòng lặp/fold có trật tự.
4. Một abstraction chuyên biệt như workflow/state machine hoặc thư viện scan nếu cần **mọi trạng thái trung gian**.

Lập trình hàm không có nghĩa xóa bỏ mọi trạng thái. Nó khuyến khích **đưa trạng thái thành dữ liệu và quy tắc chuyển đổi tường minh**, thay vì che trạng thái chia sẻ trong lambda mà Stream được phép gọi theo những lịch khác nhau.

## 11. Các sai lầm thường gặp và cách sửa

### 11.1. Sửa collection nguồn trong filter

~~~java
// Sai: vừa duyệt vừa sửa source.
// source.stream()
//     .filter(n -> {
//         if (n == 0) source.remove(n);
//         return n > 0;
//     })
//     .collect(Collectors.toList());
~~~

**Sửa:** lọc để tạo danh sách mới:

~~~java
List<Integer> positive = source.stream()
    .filter(n -> n > 0)
    .collect(Collectors.toList());
~~~

Nếu mục tiêu là **cập nhật source**, hãy thực hiện thao tác cập nhật riêng, có quyền sở hữu nguồn rõ ràng, trước hoặc sau stream; không lồng nó vào callback của stream trên chính nguồn ấy.

### 11.2. Dùng map chỉ để sửa một biến ngoài

~~~java
// Sai về ý nghĩa:
// int[] sum = {0};
// source.stream()
//     .map(n -> { sum[0] += n; return n; })
//     .count();
~~~

**Sửa:** chuyển trực tiếp phần tử thành giá trị cần tính, rồi dùng sum/reduce:

~~~java
int sum = source.stream()
    .mapToInt(Integer::intValue)
    .sum();
~~~

Đây vừa là biểu diễn đúng nghiệp vụ vừa tránh dựa vào việc mapper có được thực thi trong một terminal operation tối ưu.

### 11.3. Sử dụng counter để đánh số trong parallel map

~~~java
// Không nên:
// AtomicInteger counter = new AtomicInteger();
// values.parallelStream()
//     .map(v -> counter.getAndIncrement() + ":" + v);
~~~

**Sửa:** nếu có dữ liệu nguồn được đánh chỉ số và cần thứ tự ổn định, dùng IntStream.range và đọc theo chỉ số trên snapshot. Nếu chỉ cần gắn ID không liên quan thứ tự, hãy thiết kế rõ chính sách ID thay vì giả định counter phản ánh encounter order.

### 11.4. Nghĩ synchronizedList biến forEach thành phép collect đúng

~~~java
// Có thể tránh race trên mỗi add nhưng không giải quyết thứ tự:
// List<T> output = Collections.synchronizedList(new ArrayList<T>());
// source.parallelStream().forEach(output::add);
~~~

**Sửa:** dùng collect khi mục tiêu là thu tập kết quả. Nếu cần phối hợp ghi vào tài nguyên bên ngoài, dùng một ranh giới side effect được thiết kế để kiểm soát đồng thời và xử lý lỗi.

### 11.5. Dựa vào thứ tự log trong peek

~~~java
// Không coi đây là pipeline gửi audit đáng tin cậy:
// source.stream()
//     .peek(value -> auditService.write(value))
//     .map(transform)
//     .count();
~~~

**Sửa:** tính kết quả hoặc kế hoạch hành động trước; audit ở ranh giới thực thi có hợp đồng chính xác. Peek có thể dùng cho debug, không dùng để hoàn thành yêu cầu nghiệp vụ bắt buộc.

### 11.6. Trộn truy xuất đồng hồ vào callback

~~~java
// Phụ thuộc vào trạng thái thời gian có thể đổi từng lần gọi:
// events.stream()
//     .filter(event -> event.expiresAtMs > System.currentTimeMillis());
~~~

**Sửa:** chụp thời điểm một lần tại biên:

~~~java
final long nowMs = System.currentTimeMillis();

// Giả sử Event.getExpiresAtMs() đọc một trường cố định:
// events.stream()
//     .filter(event -> event.getExpiresAtMs() > nowMs);
~~~

Việc đọc đồng hồ nằm **ngoài pipeline**, còn predicate phụ thuộc một snapshot có tên. Nhưng snapshot thời gian không biến một collection mutable đang bị thread khác cập nhật thành nguồn an toàn; cần xét cả hai yếu tố.

### 11.7. Dùng comparator có trạng thái thay đổi

~~~java
// Không nên:
// AtomicInteger n = new AtomicInteger();
// items.stream()
//     .sorted((a, b) -> n.incrementAndGet() % 2 == 0 ? -1 : 1);
~~~

Comparator phải cung cấp quan hệ so sánh nhất quán theo hợp đồng của nó. Thứ tự quyết định bởi số lần compare được gọi không ổn định; thuật toán sắp xếp có quyền so sánh cùng cặp nhiều lần theo chiến lược riêng.

**Sửa:** so sánh theo khóa bất biến:

~~~java
List<String> sorted = Arrays.asList("bb", "a", "ccc")
    .stream()
    .sorted(java.util.Comparator
        .comparingInt(String::length)
        .thenComparing(java.util.Comparator.naturalOrder()))
    .collect(Collectors.toList());

System.out.println(sorted); // [a, bb, ccc]
~~~

### 11.8. Nhầm container do collector quản lý với trạng thái ngoài

Collector được phép dùng **mutable reduction** theo hợp đồng. Điều đó **không** có nghĩa một lambda filter/map tùy ý có thể sửa cùng một HashMap ngoài luồng duyệt. Hãy chọn **Collectors.toList**, **groupingBy**, **toMap**, **joining**, **summarizingInt** hoặc collector phù hợp thay vì “tự làm collector” bằng side effect.

### 11.9. Cho rằng parallelStream luôn giữ thứ tự in hoặc gọi callback

**forEach** trên parallel stream không bảo đảm encounter order. **forEachOrdered** có quy tắc thứ tự nhưng có thể làm giảm tính song song. **collect** trên nguồn ordered và collector có hợp đồng order phù hợp có thể giữ thứ tự giá trị đầu ra, nhưng không suy ra callback chạy cùng một thread hay mọi side effect trung gian xảy ra theo thứ tự ấy.

### 11.10. Cho rằng unmodifiableList là bất biến sâu

Một view unmodifiable có thể bị ảnh hưởng bởi tham chiếu gốc, và bản sao nông vẫn giữ object phần tử mutable. Nếu nghiệp vụ cần một snapshot nhất quán, phải đánh giá **cả cấu trúc collection, các object lồng và cơ chế đồng bộ lúc chụp**.

## 12. Quy trình thiết kế Stream an toàn trong thực tế

### Bước 1 — Xác định nguồn

Nguồn là collection, array, file, database cursor hay stream vô hạn? Nguồn có **encounter order** không? Nó có bị sửa trong lúc xử lý không? Ai sở hữu việc ghi?

Nếu nguồn mutable và có thể được thread khác thay đổi, hãy thiết kế **snapshot hoặc đồng bộ theo hợp đồng nguồn** trước khi xử lý quan trọng.

### Bước 2 — Viết đầu ra mong muốn như một giá trị

Muốn danh sách các mã đơn đã chuẩn hóa? Dùng **filter/map/collect**. Muốn tổng số tiền? Dùng **mapToLong/sum** hoặc reduce hợp lệ. Muốn nhóm? Dùng **groupingBy**. Đừng bắt đầu từ một biến kết quả mutable bên ngoài.

### Bước 3 — Kiểm tra từng lambda

Với mỗi callback, hỏi:

- Nó **chỉ đọc tham số và giá trị cấu hình ổn định** chứ?
- Nó có **ghi vào source** hoặc sửa object đang được chia sẻ không?
- Nó có dùng counter, cache mutable hoặc trạng thái đổi theo thời gian không?
- Nếu được gọi theo thứ tự khác, gọi nhiều lần hoặc không gọi trong một tối ưu hợp lệ, **đúng/sai nghiệp vụ** có thay đổi không?

### Bước 4 — Xác định terminal operation và thứ tự

Không phải mọi pipeline đều duyệt tất cả phần tử. Các phép **anyMatch**, **findFirst**, **findAny**, **limit** hay **count** có hợp đồng và tối ưu khác nhau. Xác định rõ bạn cần **một giá trị**, **một collection** hay **thực hiện hành động**.

### Bước 5 — Chọn sequential hay parallel theo dữ liệu

Hãy bắt đầu với pipeline rõ nghĩa và đo lường. Chỉ bật parallel khi phần việc đủ lớn, callback đủ độc lập và nguồn/collector phù hợp. Kiểm tra kết quả cả khi đổi sang parallel để phát hiện những giả định ẩn.

### Bước 6 — Đặt I/O ở ranh giới có chủ đích

Một pipeline tính toán thuần túy có thể trả **danh sách quyết định/hành động**; một tầng điều phối riêng gọi repository, logger, API hoặc message broker. Tác dụng phụ quan trọng cần hợp đồng về thứ tự, lỗi, retry, idempotency và giám sát. Stream API không tự cung cấp những bảo đảm đó.

### Bước 7 — Kiểm thử đầu vào, đầu ra và điều không được phép xảy ra

Kiểm tra **source không bị sửa** khi yêu cầu giữ nguyên; kiểm tra output đúng và có kiểu phù hợp; kiểm tra với input trống, phần tử trùng, phần tử biên, nhiều phần tử và trường hợp chạy song song nếu hỗ trợ.

Không nên lấy việc **không thấy ConcurrentModificationException** làm bằng chứng non-interference. Hãy dùng review chữ ký, quyền sở hữu tham chiếu và các phép thử có chủ đích.

### Bảng chọn giải pháp

| Yêu cầu | Ưu tiên | Tránh |
| --- | --- | --- |
| Chuyển từng phần tử | map + collect | Sửa collection nguồn trong map |
| Lọc theo điều kiện | filter | Xóa phần tử trong filter |
| Gắn chỉ số cố định | IntStream.range trên nguồn ổn định | AtomicInteger trong parallel map |
| Tính tổng/đếm | sum, count, reduce hợp lệ | Counter/holder ngoài pipeline |
| Phân nhóm | Collectors.groupingBy | HashMap chung cập nhật từ filter |
| Loại trùng và sắp xếp | distinct, sorted với comparator ổn định | Comparator phụ thuộc state mutable |
| Xem log lúc debug | peek thận trọng | Đặt I/O bắt buộc trong peek |
| Gọi hành động trên từng phần tử | forEach/forEachOrdered với chính sách rõ | Giả định có transaction/đúng một lần |
| Duyệt nguồn concurrent | Hợp đồng concurrent hoặc snapshot phù hợp | Dùng ArrayList mutable chia sẻ tùy ý |
| Xử lý trạng thái tuần tự thực | Fold/state transition, vòng lặp rõ ràng | Ép map thành vòng lặp có biến ngoài |

## 13. Bài tập thực hành

### Bài 1 — Tìm lỗi non-interference

Cho:

~~~java
List<Integer> data = new ArrayList<>(
    Arrays.asList(1, 2, 3, 4)
);

// data.stream()
//     .filter(n -> {
//         if (n == 2) data.remove(n);
//         return n % 2 == 0;
//     })
//     .collect(Collectors.toList());
~~~

Vì sao code không an toàn? Nếu không thấy ngoại lệ trên máy của bạn, có thể kết luận nó đúng không? Viết lại để thu danh sách số chẵn mà không sửa data.

### Bài 2 — Phân biệt non-interference và statelessness

~~~java
AtomicInteger step = new AtomicInteger();

List<Integer> transformed = Arrays.asList(10, 20, 30)
    .stream()
    .map(n -> n + step.getAndIncrement())
    .collect(Collectors.toList());
~~~

Lambda có sửa nguồn không? Nó có stateless không? Kết quả có giữ cách ghép từng giá trị với chỉ số khi đổi sang parallelStream không?

### Bài 3 — Tìm cách thay thế counter ngoài

Từ danh sách gồm 10, 20, 30, hãy tạo ba chuỗi "0:10", "1:20", "2:30" mà không dùng biến đếm mutable trong callback. Khi nào IntStream.range có chi phí không phù hợp với kiểu collection nguồn?

### Bài 4 — Dự đoán side effect của count

~~~java
long count = Arrays.asList("a", "b", "c")
    .stream()
    .peek(System.out::println)
    .count();
~~~

Có thể khẳng định ba lời gọi println chắc chắn xảy ra không? Vì sao không nên đặt ghi audit trong peek?

### Bài 5 — Chọn map, filter hay collect

Thiết kế một pipeline nhận danh sách mã sản phẩm thô; bỏ mã rỗng sau trim, chuẩn hóa chữ hoa bằng Locale.ROOT và trả danh sách mới. Chứng minh dữ liệu nguồn không bị sửa.

### Bài 6 — Song song và ArrayList

Vì sao đoạn code sau không an toàn?

~~~java
List<Integer> out = new ArrayList<>();
// IntStream.range(0, 10000)
//     .parallel()
//     .forEach(out::add);
~~~

Viết lại bằng **boxed** và **Collectors.toList()**. Danh sách kết quả có giữ encounter order không?

### Bài 7 — AtomicInteger có biến callback thành stateless?

Phân tích:

~~~java
AtomicInteger counter = new AtomicInteger();

List<String> tags = IntStream.range(0, 100)
    .parallel()
    .mapToObj(n -> counter.getAndIncrement() + ":" + n)
    .collect(Collectors.toList());
~~~

AtomicInteger giải quyết vấn đề gì và **không** giải quyết vấn đề gì? Hãy tạo tags ổn định, không phụ thuộc lịch chạy thread.

### Bài 8 — Reduce không có tính kết hợp

Tính thủ công:

~~~text
((0 - 1) - 2) - 3

0 - ((1 - 2) - 3)
~~~

Hai cách nhóm có cho cùng kết quả không? Vì sao dùng phép trừ làm reduction song song là nguy hiểm?

### Bài 9 — Phân biệt reduce và collect

Một lập trình viên dùng **reduce(new ArrayList<>(), accumulator có list.add, combiner có list.addAll)** trên parallelStream. Hãy giải thích lỗi mô hình và viết lại để tạo danh sách bằng Collector chuẩn.

### Bài 10 — Snapshot và unmodifiable view

Cho:

~~~java
List<String> origin = new ArrayList<>(
    Arrays.asList("a", "b")
);
List<String> view = Collections.unmodifiableList(origin);
origin.add("c");
~~~

View chứa gì? Hãy tạo một **bản sao không sửa được ở mức cấu trúc** mà không thấy "c" được thêm sau đó. Bản sao ấy có làm bất biến sâu mọi object phần tử không?

### Bài 11 — Đồng hồ và cấu hình

Một pipeline lọc sự kiện theo System.currentTimeMillis() ngay trong predicate. Hãy mô tả rủi ro gần thời điểm hết hạn và thiết kế lại để dùng một timestamp chụp một lần.

### Bài 12 — forEach và forEachOrdered

Cho **IntStream.range(0,5).parallel()**. Hãy so sánh thứ tự được bảo đảm của **forEach(System.out::println)** và **forEachOrdered(System.out::println)**. Có thể suy ra tất cả callback của forEachOrdered chạy cùng một thread không?

### Bài 13 — ConcurrentHashMap có nghĩa snapshot không?

Một dịch vụ đếm các giá trị dương trong ConcurrentHashMap khi thread khác vẫn cập nhật số lượng. Việc dùng map concurrent có bảo đảm phép đếm phản ánh một trạng thái tức thời duy nhất không? Nếu nghiệp vụ cần số liệu giao dịch chính xác, cần thêm cơ chế gì?

### Bài 14 — Kiểm thử hàm thuần

Viết phương thức **List<String> normalize(List<String> source)** dùng trim, bỏ chuỗi rỗng, viết hoa. Tạo input cố định, gọi hàm hai lần, so sánh kết quả và bảo đảm source không đổi. Có thể dùng **Stream.toList()** trên Java 8 không?

### Bài 15 — Khi không nên dùng Stream

Bạn cần tính **số dư sau từng giao dịch theo thứ tự**, rồi đưa tất cả số dư trung gian ra danh sách. Đây có phải một phép map độc lập trên từng giao dịch không? Hãy chọn thiết kế có trạng thái tuần tự tường minh hoặc một phép scan/fold phù hợp, và giải thích vì sao counter ngoài trong map không phải câu trả lời tốt.

## 14. Gợi ý đáp án và đối chiếu

**Bài 1.** Callback đang xóa phần tử khỏi cùng danh sách đang được stream duyệt; có thể gây lỗi hoặc kết quả không đáng tin cậy. Không thấy ngoại lệ không chứng minh đúng. Sửa:

~~~java
List<Integer> even = data.stream()
    .filter(n -> n % 2 == 0)
    .collect(Collectors.toList());
~~~

**Bài 2.** Lambda không sửa nguồn nhưng phụ thuộc counter tăng dần, nên **stateful**. Với parallelStream, thứ tự gán chỉ số cho phần tử không được bảo đảm giống bản tuần tự.

**Bài 3.** Dùng IntStream.range:

~~~java
List<Integer> data = Arrays.asList(10, 20, 30);

List<String> result = IntStream.range(0, data.size())
    .mapToObj(i -> i + ":" + data.get(i))
    .collect(Collectors.toList());
~~~

Với LinkedList, get(i) lặp lại có thể gây chi phí bậc hai; một vòng lặp tuần tự có chỉ số hoặc cấu trúc dữ liệu khác có thể hợp lý hơn.

**Bài 4.** Không. Count có thể tận dụng kích thước đã biết và bỏ qua peek. Không dùng peek để đảm bảo ghi audit hoặc các side effect nghiệp vụ.

**Bài 5.** Ví dụ:

~~~java
List<String> result = source.stream()
    .map(String::trim)
    .filter(s -> !s.isEmpty())
    .map(s -> s.toUpperCase(Locale.ROOT))
    .collect(Collectors.toList());
~~~

Không có phép sửa source hay object nguồn nếu phần tử là String bất biến.

**Bài 6.** ArrayList không an toàn với nhiều lời gọi add song song. Dùng:

~~~java
List<Integer> out = IntStream.range(0, 10_000)
    .parallel()
    .boxed()
    .collect(Collectors.toList());
~~~

Với nguồn IntStream.range ordered và collector này, kết quả giữ encounter order, nhưng không phụ thuộc việc callback được gọi theo thứ tự ấy.

**Bài 7.** AtomicInteger bảo đảm cập nhật chỉ số nguyên tử, **không** bảo đảm phần tử n nhận số thứ tự n. Sửa:

~~~java
List<String> tags = IntStream.range(0, 100)
    .parallel()
    .mapToObj(n -> n + ":" + n)
    .collect(Collectors.toList());
~~~

**Bài 8.** **((0 - 1) - 2) - 3 = -6**; **0 - ((1 - 2) - 3) = 4**. Phép trừ không kết hợp, nên cách nhóm trong reduce song song có thể làm thay đổi kết quả.

**Bài 9.** Identity là một ArrayList mutable dùng chung theo mô hình reduce; đột biến nó phá yêu cầu hợp thành và đặc biệt không an toàn khi kết hợp song song. Sửa:

~~~java
List<String> result = source.parallelStream()
    .collect(Collectors.toList());
~~~

**Bài 10.** View sẽ thấy [a, b, c] vì nó bọc origin gốc. Tạo snapshot:

~~~java
// Chụp trước khi origin.add("c") nếu chỉ muốn [a, b].
List<String> fixed = Collections.unmodifiableList(
    new ArrayList<>(origin)
);
~~~

Với object phần tử mutable, đây vẫn là shallow copy.

**Bài 11.** Đọc đồng hồ ở từng callback có thể khiến phần tử được kiểm tra với các thời điểm khác nhau, đặc biệt gần ranh giới hết hạn. Chụp một lần trước:

~~~java
final long nowMs = System.currentTimeMillis();
// Sau đó dùng nowMs trong predicate.
~~~

Dữ liệu sự kiện và chính sách vẫn cần ổn định.

**Bài 12.** ForEach trên parallel stream không bảo đảm thứ tự. ForEachOrdered giữ encounter order khi nguồn có thứ tự, nhưng không hứa chạy trên một thread duy nhất.

**Bài 13.** ConcurrentHashMap không tự bảo đảm một snapshot nguyên tử khi dữ liệu thay đổi đồng thời. Nếu cần tính đúng theo giao dịch, phải dùng snapshot nhất quán, transaction/locking, versioning hoặc cơ chế tổng hợp theo yêu cầu hệ thống.

**Bài 14.** Có thể viết normalize bằng map/filter/collect, so sánh bằng equals và kiểm tra source bằng bản sao ban đầu. **Stream.toList()** chỉ có từ Java 16, không có trong Java 8; trên Java 8 dùng **collect(Collectors.toList())**.

**Bài 15.** Số dư trung gian phụ thuộc số dư trước đó, không phải map độc lập. Dùng vòng lặp tuần tự với biến cục bộ và tạo list đầu ra, hoặc abstraction scan/fold có trạng thái được mô hình hóa tường minh. Không dùng counter ngoài trong parallel map để giả vờ các bước độc lập.

## Ghi nhớ

- **Non-interference**: không sửa **nguồn stream** trong lúc xử lý, trừ những trường hợp nguồn có hợp đồng concurrent được thiết kế rõ ràng. ConcurrentModificationException không phải cơ chế phát hiện mọi vi phạm.
- **Stateless behavioral parameters**: kết quả của map/filter/comparator không nên phụ thuộc vào trạng thái mutable thay đổi giữa các lần gọi. **Không sửa nguồn** chưa chắc đã **stateless**.
- **Lambda thuần túy** giúp dễ suy luận nhưng cú pháp lambda không tự loại bỏ I/O, đồng hồ hoặc biến toàn cục. AtomicInteger/synchronizedList có thể giải quyết một phần race nhưng không biến một callback stateful thành stateless.
- Dùng **map/filter** để biến đổi/lọc, **reduce/sum/count** để tổng hợp, **collect/groupingBy** để tập hợp kết quả; tránh tự mutate một danh sách/counter ngoài pipeline.
- **peek** dùng thận trọng cho quan sát; **map/peek có thể bị bỏ qua trong tối ưu hợp lệ**. Không đặt side effect nghiệp vụ bắt buộc vào callback trung gian.
- **forEach** là terminal operation để thực hiện hành động; **forEachOrdered** giữ encounter order khi có, nhưng không đồng nghĩa chạy trên một thread hoặc có transaction.
- **parallelStream** làm rủi ro trạng thái chia sẻ rõ hơn; không mặc định parallel nhanh hơn hoặc an toàn hơn. Chọn nguồn, collector và chiến lược đồng thời theo hợp đồng thật.
- **Collections.unmodifiableList** trên danh sách gốc chỉ là view; snapshot cấu trúc cần sao chép. Bản sao nông không tự làm object phần tử bất biến.
- Khi bài toán thật sự phụ thuộc trạng thái theo thứ tự, hãy **mô hình hóa trạng thái tường minh**, dùng fold/vòng lặp thích hợp, thay vì che state trong một callback mà Stream có quyền đánh giá khác đi.

Thiết kế Stream tốt là thiết kế trong đó **nguồn dữ liệu có quyền sở hữu rõ**, **mỗi callback thể hiện một phép biến đổi có thể suy luận độc lập**, và **mọi tác dụng phụ quan trọng có ranh giới thực thi riêng**. Nhờ đó, các tối ưu lười, short-circuit và khả năng song song của Stream API trở thành công cụ có thể sử dụng an toàn, thay vì nguồn gốc của kết quả khó dự đoán.
