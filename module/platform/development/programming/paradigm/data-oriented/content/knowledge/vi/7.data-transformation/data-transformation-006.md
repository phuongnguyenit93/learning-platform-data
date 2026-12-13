# Tích lũy kết quả bằng reduce, fold và bộ thu thập

Khi xử lý dữ liệu, nhiều phép tính có cùng một hình dạng: **đi qua một tập phần tử, cập nhật một kết quả đang được xây dựng rồi trả về kết quả cuối cùng**. Tính tổng thời gian học, đếm bài hoàn thành, tìm giá trị lớn nhất, nhóm sự kiện theo khóa học và dựng báo cáo đều là những ví dụ về *tích lũy* (aggregation/reduction).

Trong **Data Oriented Programming (DOP)**, phép tích lũy được diễn đạt qua hợp đồng dữ liệu đầu vào, quy tắc kết hợp và kết quả đầu ra. Thay vì đặt phương thức tính báo cáo bên trong từng đối tượng sự kiện, ta có thể viết hàm chuyển đổi nhận các bản ghi và tạo giá trị thống kê. Cách làm này giúp giảm trạng thái biến đổi chia sẻ, dễ kiểm tra tính đúng đắn và có cơ sở để đánh giá hiệu năng theo kích thước, cách bố trí và mẫu truy cập dữ liệu.

Bài học thuộc chương **Biến đổi dữ liệu**, làm rõ ba nhóm công cụ:

- **`reduce`:** kết hợp nhiều phần tử thành một kết quả theo phép toán có quy tắc rõ.
- **`fold`:** duyệt từ trái hoặc phải cùng một giá trị khởi đầu, có thể tích lũy sang một kiểu kết quả khác.
- **Bộ thu thập (`Collector`):** đóng gói việc tạo vùng kết quả tạm, nhận từng phần tử, kết hợp các kết quả tạm và hoàn thiện đầu ra.

Ví dụ chính sử dụng **Java 17**. Các nguyên lý về phép kết hợp, bất biến và xử lý theo lô cũng áp dụng cho nhiều ngôn ngữ khác.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận biết một bài toán có thể giải bằng tích lũy từ tập dữ liệu.
2. Phân biệt phép `reduce` có/không có giá trị khởi đầu, `foldLeft`, `foldRight` và `collect`.
3. Giải thích phần tử đơn vị (*identity*), tính kết hợp (*associativity*) và lý do chúng quyết định tính đúng đắn khi xử lý song song.
4. Dùng Stream API để tính tổng, đếm, tìm cực trị và nhóm dữ liệu.
5. Tạo `Collector` riêng, dùng trạng thái mutable **cục bộ** rồi xuất bản kết quả có hợp đồng rõ ràng.
6. Nhận diện lỗi do side effect, phép cộng số thực, tràn số, thiếu thứ tự hoặc combiner sai.
7. Lựa chọn giữa loop, `reduce`, `fold` và `Collector` theo tính dễ hiểu, yêu cầu nghiệp vụ và chi phí xử lý thực tế.

## 2. Một bài toán xuyên suốt: báo cáo sự kiện học tập

Giả sử hệ thống thu thập các lượt học:

| learnerId | courseId | secondsSpent | outcome |
| --- | --- | ---: | --- |
| U01 | JAVA | 60 | STARTED |
| U02 | JAVA | 90 | COMPLETED |
| U03 | SQL | 120 | COMPLETED |
| U01 | JAVA | 30 | COMPLETED |

Ta cần trả lời:

- Tổng thời gian học của tất cả sự kiện là bao nhiêu?
- Có bao nhiêu lượt `COMPLETED`?
- Mỗi khóa học có tổng bao nhiêu giây và bao nhiêu lượt hoàn thành?
- Nếu dữ liệu là một luồng lớn hoặc được chia thành nhiều lô, có thể kết hợp các kết quả từng lô như thế nào?

Trước hết, biểu diễn bản ghi có kiểu và điều kiện hợp lệ:

~~~java
import java.util.Objects;

enum Outcome {
    STARTED, COMPLETED
}

record LearningEvent(
        String learnerId,
        String courseId,
        long secondsSpent,
        Outcome outcome
) {
    LearningEvent {
        learnerId = Objects.requireNonNull(
                learnerId, "learnerId"
        ).strip();
        courseId = Objects.requireNonNull(
                courseId, "courseId"
        ).strip();
        Objects.requireNonNull(outcome, "outcome");

        if (learnerId.isEmpty() || courseId.isEmpty()) {
            throw new IllegalArgumentException("ID không được rỗng");
        }
        if (secondsSpent < 0) {
            throw new IllegalArgumentException("Thời gian không được âm");
        }
    }
}
~~~

Một bản ghi bất biến giúp hàm tích lũy yên tâm đọc các trường đã được kiểm tra **trong phạm vi hợp đồng này**. Bản thân record không xác thực khóa học có tồn tại trong cơ sở dữ liệu hay một sự kiện có bị lặp trong kho lưu trữ hay không; những ràng buộc liên bản ghi cần được xử lý ở ranh giới khác.

## 3. Từ vòng lặp đến phép reduce

Cách quen thuộc để tính tổng giây học là dùng biến tích lũy trong một vòng lặp:

~~~java
long total = 0L;

for (LearningEvent event : events) {
    total = Math.addExact(total, event.secondsSpent());
}
~~~

Ở mỗi bước, chương trình áp dụng một quy tắc:

~~~text
accumulator_next = accumulator_current + current.secondsSpent

Ban đầu: 0
Bản ghi 1: 0 + 60        = 60
Bản ghi 2: 60 + 90       = 150
Bản ghi 3: 150 + 120     = 270
Bản ghi 4: 270 + 30      = 300
~~~

`Math.addExact` phát hiện tràn số kiểu `long` bằng ngoại lệ, thay vì âm thầm tràn sang một giá trị khác. Vì `secondsSpent` được kiểm tra không âm, tổng tích lũy có ý nghĩa tăng dần, nên việc phát hiện tràn cũng biểu lộ vi phạm hợp đồng số liệu.

Phép toán trên có thể được diễn đạt với **primitive stream**:

~~~java
long total = events.stream()
        .mapToLong(LearningEvent::secondsSpent)
        .reduce(0L, Math::addExact);

System.out.println(total); // 300
~~~

Trong ví dụ:

- `mapToLong` lấy trường số cần tính; không bắt buộc phải tạo một danh sách số trung gian.
- `0L` là **identity**: thêm 0 không thay đổi kết quả.
- `Math::addExact` là quy tắc kết hợp hai số `long` và kiểm tra tràn.
- `reduce` trả về một số `long` cuối cùng, không phơi bày biến mutable chung ra bên ngoài.

Với dữ liệu nhỏ, loop hoặc `reduce` đều hợp lý. Lựa chọn dựa trên khả năng diễn đạt mục đích và đo đạc thực tế, không phải vì một cú pháp mặc nhiên chạy nhanh hơn.

### 3.1. Reduce là gì về mặt khái niệm?

Cho dãy phần tử `[x1, x2, ..., xn]`, giá trị bắt đầu `e` và phép kết hợp `⊕`, một phép tích lũy tuần tự có thể được hình dung như:

~~~text
acc0 = e
acc1 = acc0 ⊕ x1
acc2 = acc1 ⊕ x2
...
accn = acc(n-1) ⊕ xn
~~~

Ví dụ tính tổng:

~~~text
e = 0
⊕ = phép cộng
reduce([60, 90, 120, 30]) = 300
~~~

Tuy nhiên, **`Stream.reduce` trong Java có hợp đồng mạnh hơn một phép lặp tuần tự bất kỳ**: hàm kết hợp phải phù hợp để hệ thống có thể chia dữ liệu thành các phần rồi ghép kết quả mà vẫn đúng.

## 4. Identity và tính kết hợp: điều kiện để reduce đáng tin cậy

Hai tính chất nền tảng là:

**Phần tử đơn vị (identity).** Với mọi giá trị `x` hợp lệ:

~~~text
e ⊕ x = x
x ⊕ e = x
~~~

**Tính kết hợp (associativity).** Với mọi `a`, `b`, `c` hợp lệ:

~~~text
(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)
~~~

Các ví dụ điển hình:

| Phép kết hợp | Identity | Kết hợp? | Ghi chú |
| --- | --- | --- | --- |
| Cộng số nguyên trong miền phù hợp | `0` | Có | Cần chọn chiến lược chống tràn |
| Nhân số nguyên trong miền phù hợp | `1` | Có | Có thể tràn số |
| Lấy lớn nhất trong tập số nguyên | Giá trị nhỏ nhất phù hợp với miền, nếu có | Có | Có thể dùng `Optional` thay vì tự chọn sentinel |
| Nối chuỗi | Chuỗi rỗng | Có | Thứ tự phần tử vẫn ảnh hưởng kết quả |
| Phép trừ | Không có identity hai phía cho mọi số | Không | Không phù hợp với yêu cầu của `Stream.reduce` tổng quát |
| Phép chia | Không có identity hai phía chung | Không | Thứ tự nhóm ảnh hưởng kết quả |
| Cộng `double` theo phép tính máy | `0.0` theo trực giác | **Không hoàn toàn** | Làm tròn khiến thay đổi thứ tự nhóm có thể thay đổi kết quả |

Tính kết hợp **không đồng nghĩa giao hoán**. Nối chuỗi có tính kết hợp: `("a" + "b") + "c"` bằng `"a" + ("b" + "c")`, nhưng `"ab"` không bằng `"ba"`. Khi dữ liệu có thứ tự nghiệp vụ, cần giữ encounter order hoặc xác định thứ tự rõ ràng.

### 4.1. Vì sao tính kết hợp quan trọng với chia lô?

Giả sử dãy thời gian học chia thành hai phần:

~~~text
Batch A: [60, 90]       -> tổng A = 150
Batch B: [120, 30]      -> tổng B = 150

Combine(150, 150)       -> 300
~~~

Nếu `⊕` kết hợp và `e` là identity, kết quả tổng bằng phép duyệt tuần tự. Nhờ vậy, hệ thống có thể giảm từng lô riêng rồi ghép các kết quả.

~~~mermaid
flowchart TD
    A["60, 90, 120, 30"] --> B["Batch 1: 60, 90"]
    A --> C["Batch 2: 120, 30"]
    B --> D["Reduce: 150"]
    C --> E["Reduce: 150"]
    D --> F["Combine: 300"]
    E --> F
~~~

Ngược lại, với phép trừ:

~~~text
((10 - 3) - 2) = 5
10 - (3 - 2)   = 9
~~~

Kết quả tùy cách nhóm, nên không thể tự do ghép các nhóm. `Stream.reduce` yêu cầu hàm kết hợp có tính kết hợp; không nên dùng `reduce` song song với phép trừ để “ép” nó hoạt động như một vòng lặp trái.

### 4.2. Lưu ý về kiểu số

Phép cộng `double` không có tính kết hợp toán học tuyệt đối trong thực thi máy:

~~~text
(1e16 + (-1e16)) + 1.0 = 1.0
1e16 + ((-1e16) + 1.0) = 0.0   (có thể do làm tròn)
~~~

Do đó phép tổng hợp số thực có thể khác một vài bit tùy thứ tự tính, phân lô hoặc cấu trúc thực thi. Với số tiền, không dùng `double` tùy tiện; cân nhắc số nguyên theo đơn vị nhỏ nhất hoặc `BigDecimal` cùng quy tắc độ chính xác rõ ràng.

Ngay cả `Math.addExact` với số nguyên cũng có thể ném ngoại lệ nếu tổng một phần bị tràn. Ví dụ thời gian không âm bảo đảm các tổng một phần không vượt tổng cuối cùng; nếu bài toán cho phép số âm bù trừ lớn, cần xác định miền số và chính sách tràn kỹ hơn.

## 5. Hai biến thể reduce phổ biến trong Java Stream

### 5.1. Reduce có identity

~~~java
long sum = events.stream()
        .mapToLong(LearningEvent::secondsSpent)
        .reduce(0L, Math::addExact);

long completed = events.stream()
        .filter(e -> e.outcome() == Outcome.COMPLETED)
        .count();
~~~

Với stream rỗng, `reduce(0L, ...)` trả về `0L`. Đây là kết quả phù hợp khi tổng của tập rỗng được định nghĩa bằng 0.

### 5.2. Reduce không có identity

Một phép tìm giá trị lớn nhất từ danh sách bất kỳ có thể không có phần tử khởi đầu tự nhiên, đặc biệt nếu chưa biết cận dưới của miền giá trị:

~~~java
import java.util.OptionalLong;

OptionalLong maximum = events.stream()
        .mapToLong(LearningEvent::secondsSpent)
        .max();

maximum.ifPresent(System.out::println);
~~~

Java cũng hỗ trợ `stream.reduce(BinaryOperator<T>)`, trả về `Optional<T>`:

~~~java
import java.util.Optional;

Optional<LearningEvent> longest = events.stream()
        .reduce((a, b) ->
                a.secondsSpent() >= b.secondsSpent() ? a : b
        );
~~~

Trường hợp không có phần tử, kết quả là `Optional.empty()`, tránh phải dựng giá trị giả. Với hai sự kiện có cùng thời lượng, phép chọn trong ví dụ thiên về đối số thứ nhất; nếu muốn kết quả ổn định độc lập thứ tự chia lô, cần quy tắc xử lý hòa rõ ràng, ví dụ so thêm ID định danh duy nhất.

**Không tái sử dụng stream:** một `Stream` Java đã thực hiện terminal operation như `reduce` hay `collect` không thể được dùng lần nữa. Nếu cần nhiều phép tính, tạo stream mới từ collection hoặc gom chúng trong một phép thu thập phù hợp.

## 6. Fold: kết hợp theo hướng duyệt có chủ đích

Ở các ngôn ngữ hàm, *fold* thường là khái niệm tổng quát để tích lũy:

- **`foldLeft`:** kết hợp từ trái sang phải, truyền accumulator làm đối số đầu.
- **`foldRight`:** kết hợp từ phải sang trái, truyền accumulator làm đối số sau.
- Accumulator có thể mang **kiểu khác kiểu phần tử**: từ danh sách số tạo chuỗi, bản đồ, record thống kê hoặc cấu trúc cây.

Trong Java không có hai phương thức `foldLeft`/`foldRight` trực tiếp trên `Stream` với cùng hợp đồng như nhiều thư viện hàm. Có thể định nghĩa một triển khai tuần tự rõ ràng trên `List`:

~~~java
import java.util.List;
import java.util.function.BiFunction;

static <T, R> R foldLeft(
        List<T> values, R initial,
        BiFunction<R, T, R> combine
) {
    R result = initial;
    for (T value : values) {
        result = combine.apply(result, value);
    }
    return result;
}

static <T, R> R foldRight(
        List<T> values, R initial,
        BiFunction<T, R, R> combine
) {
    R result = initial;
    for (int i = values.size() - 1; i >= 0; i--) {
        result = combine.apply(values.get(i), result);
    }
    return result;
}
~~~

Các phương thức trên được trình bày như phương thức `static` đặt trong một lớp Java. Ví dụ:

~~~java
var numbers = List.of(1, 2);

int left = foldLeft(
        numbers, 10, (acc, number) -> acc - number
);
int right = foldRight(
        numbers, 10, (number, acc) -> number - acc
);

System.out.println(left);  // (10 - 1) - 2 = 7
System.out.println(right); // 1 - (2 - 10) = 9
~~~

Kết quả khác nhau vì phép trừ không kết hợp. Đây là **điều được mong đợi** khi thiết kế fold có hướng duyệt xác định.

### 6.1. Fold và reduce không phải hai từ hoàn toàn thay thế nhau

Có thể xem `reduce` như một họ phép tích lũy, còn `foldLeft`/`foldRight` làm rõ thứ tự đưa phần tử vào hàm. Trong Java Stream, phép `reduce` yêu cầu accumulator thích hợp cho hợp đồng giảm, đặc biệt khi dùng song song. Fold tuần tự có thể chạy một quy tắc không kết hợp và tạo kiểu kết quả mới, miễn là ta chấp nhận thứ tự duyệt cố định.

Ví dụ từ `List<String>` tạo một bản mô tả có số phần tử và tổng số ký tự:

~~~java
record TextStats(int count, int characters) {}

TextStats stats = foldLeft(
        List.of("Java", "DOP", "data"),
        new TextStats(0, 0),
        (acc, text) -> new TextStats(
                Math.addExact(acc.count(), 1),
                Math.addExact(acc.characters(), text.length())
        )
);

System.out.println(stats); // TextStats[count=3, characters=11]
~~~

Đây là phép biến đổi thuần túy; mỗi bước tạo `TextStats` mới. Nó dễ kiểm tra nhưng có thể cấp phát nhiều record trung gian khi dữ liệu rất lớn. Phần tiếp theo sẽ dùng bộ thu thập để tích lũy trong một vùng mutable cục bộ rồi tạo kết quả bất biến một lần.

## 7. Bộ thu thập (`Collector`): tích lũy nhiều loại kết quả

Trong Java Stream, **`collect`** thường phù hợp khi kết quả là một collection, một map nhóm hoặc một cấu trúc thống kê cần cập nhật nhiều trường.

So với `reduce`, collector mô tả quy trình gồm:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `supplier` | Tạo accumulator rỗng riêng cho lượt tích lũy | `HashMap::new` |
| `accumulator` | Nhận một phần tử vào accumulator | Tăng bộ đếm trong map |
| `combiner` | Gộp hai accumulator đã được xử lý riêng | Cộng số đếm của hai map |
| `finisher` | Chuyển accumulator sang kết quả công khai | Tạo record, tạo bản sao bất biến |
| `characteristics` | Thông tin bổ sung về hành vi collector | `UNORDERED`, `CONCURRENT`, `IDENTITY_FINISH` khi thực sự đúng |

Phần lớn ứng dụng nên bắt đầu với các collector có sẵn, vì chúng đã thể hiện rõ ý định.

### 7.1. Đếm theo khóa học với `groupingBy` và `counting`

~~~java
import java.util.Map;
import java.util.stream.Collectors;

Map<String, Long> eventCountByCourse = events.stream()
        .collect(Collectors.groupingBy(
                LearningEvent::courseId,
                Collectors.counting()
        ));
~~~

`groupingBy` dùng `courseId` làm khóa, `counting` đếm số phần tử trong từng nhóm. Không cần người dùng tự tạo một `Map` mutable chung ở ngoài stream.

### 7.2. Tổng thời gian theo khóa học

~~~java
Map<String, Long> secondsByCourse = events.stream()
        .collect(Collectors.groupingBy(
                LearningEvent::courseId,
                Collectors.summingLong(LearningEvent::secondsSpent)
        ));
~~~

`summingLong` tiện cho báo cáo thông thường, nhưng phép cộng số nguyên theo kiểu `long` có thể tràn nếu tổng vượt miền biểu diễn. Nếu cần chính sách **phát hiện tràn**, có thể chọn collector riêng dùng `Math.addExact` hoặc kiểu số có miền lớn hơn. Một hàm thư viện dễ đọc không tự quyết định thay chính sách đúng đắn của nghiệp vụ.

### 7.3. Thu danh sách kết quả sau lọc

~~~java
import java.util.List;

List<String> completedLearnerIds = events.stream()
        .filter(e -> e.outcome() == Outcome.COMPLETED)
        .map(LearningEvent::learnerId)
        .toList(); // Java 16+: danh sách không cho sửa qua API.
~~~

`Stream.toList()` từ Java 16 tạo danh sách không cho sửa qua API. Nếu muốn cấm phần tử `null`, `Collectors.toUnmodifiableList()` kiểm tra điều này trong quá trình thu thập. Trong cả hai trường hợp, nếu phần tử là đối tượng mutable thì bản thân phần tử vẫn có thể thay đổi.

**Chọn collector theo kết quả mong muốn:**

- Một số: `sum`, `count`, `reduce`.
- Một giá trị tùy chọn: `max`, `min`, `reduce(BinaryOperator)`.
- Một tập: `toSet`, `toUnmodifiableSet`.
- Một bản đồ theo khóa: `toMap`; cần quy định xử lý khóa trùng.
- Nhiều nhóm: `groupingBy` kết hợp downstream collector.
- Một record thống kê nhiều chỉ số: `Collector` tự định nghĩa khi các collector có sẵn khó diễn đạt gọn.

## 8. Viết Collector riêng để dựng snapshot thống kê

Giả sử mỗi khóa học cần hai chỉ số: tổng giây học và số lượt hoàn thành. Dùng hai lần `groupingBy` riêng rẽ sẽ quét dữ liệu hai lần. Ta có thể gom cả hai trong **một accumulator cục bộ cho mỗi nhóm**.

Ví dụ sau là **chương trình độc lập trên Java 17**, có thể lưu thành `CourseReportDemo.java`:

~~~java
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public final class CourseReportDemo {
    private CourseReportDemo() {}

    enum Outcome { STARTED, COMPLETED }

    record LearningEvent(
            String learnerId,
            String courseId,
            long secondsSpent,
            Outcome outcome
    ) {
        LearningEvent {
            learnerId = Objects.requireNonNull(
                    learnerId, "learnerId"
            ).strip();
            courseId = Objects.requireNonNull(
                    courseId, "courseId"
            ).strip();
            Objects.requireNonNull(outcome, "outcome");

            if (learnerId.isEmpty() || courseId.isEmpty()
                    || secondsSpent < 0) {
                throw new IllegalArgumentException(
                        "Sự kiện không hợp lệ"
                );
            }
        }
    }

    record Summary(long totalSeconds, long completedEvents) {}

    // Chỉ là trạng thái trung gian, không lộ ra API công khai.
    private static final class SummaryAccumulator {
        long seconds;
        long completed;

        void add(LearningEvent event) {
            seconds = Math.addExact(
                    seconds, event.secondsSpent()
            );
            if (event.outcome() == Outcome.COMPLETED) {
                completed = Math.addExact(completed, 1L);
            }
        }

        SummaryAccumulator merge(SummaryAccumulator other) {
            seconds = Math.addExact(seconds, other.seconds);
            completed = Math.addExact(completed, other.completed);
            return this;
        }

        Summary finish() {
            return new Summary(seconds, completed);
        }
    }

    private static Collector<
            LearningEvent, SummaryAccumulator, Summary
    > summaryCollector() {
        return Collector.of(
                SummaryAccumulator::new,
                SummaryAccumulator::add,
                SummaryAccumulator::merge,
                SummaryAccumulator::finish
        );
    }

    public static Map<String, Summary> report(
            List<LearningEvent> events
    ) {
        Objects.requireNonNull(events, "events");

        Map<String, Summary> result = events.stream()
                .collect(Collectors.groupingBy(
                        LearningEvent::courseId,
                        TreeMap::new,
                        summaryCollector()
                ));

        // Sao chép để kết quả ngoài API không sửa được.
        return Collections.unmodifiableMap(
                new TreeMap<>(result)
        );
    }

    public static void main(String[] args) {
        var events = List.of(
                new LearningEvent(
                        "U01", "JAVA", 60, Outcome.STARTED
                ),
                new LearningEvent(
                        "U02", "JAVA", 90, Outcome.COMPLETED
                ),
                new LearningEvent(
                        "U03", "SQL", 120, Outcome.COMPLETED
                ),
                new LearningEvent(
                        "U01", "JAVA", 30, Outcome.COMPLETED
                )
        );

        System.out.println(report(events));
        // {JAVA=Summary[totalSeconds=180, completedEvents=2],
        //  SQL=Summary[totalSeconds=120, completedEvents=1]}
    }
}
~~~

**Giải thích những điểm quan trọng:**

1. `LearningEvent` là dữ liệu có hợp đồng rõ ràng, gồm các component ổn định.
2. `SummaryAccumulator` là **trạng thái tạm nội bộ** chỉ dùng để tính toán. Không trả class này cho bên gọi.
3. `supplier` tạo một accumulator mới; `add` nhận sự kiện; `merge` hợp nhất hai accumulator; `finish` tạo record `Summary`.
4. Với `groupingBy`, downstream collector được áp dụng cho từng nhóm `courseId`.
5. `TreeMap` đưa khóa vào thứ tự tự nhiên khi xuất báo cáo, giúp trình bày ổn định. Bản đồ kết quả được sao chép rồi bọc `unmodifiableMap`; các `Summary` không chứa component mutable.
6. `Math.addExact` kiểm soát tràn số. Theo giả thiết `secondsSpent >= 0` và đếm sự kiện không âm, việc chia lô không sinh một tổng trung gian lớn hơn tổng cuối nếu tổng cuối còn vừa miền `long`.

**Mấu chốt của DOP:** một hệ thống có thể dùng mutation **trong phạm vi sở hữu của một phép tính** rồi trả về giá trị ngoài API mang ý nghĩa bất biến. Điều này giảm trạng thái biến đổi chia sẻ mà không phải tạo record mới sau từng sự kiện.

### 8.1. Vì sao `merge` phải đúng?

Khi chạy stream song song, thư viện có thể tạo hai accumulator độc lập:

~~~text
Worker A -> SummaryAccumulator(seconds=150, completed=1)
Worker B -> SummaryAccumulator(seconds=150, completed=2)

merge(A, B) -> SummaryAccumulator(seconds=300, completed=3)
finish()    -> Summary(totalSeconds=300, completedEvents=3)
~~~

`merge` phải gộp đúng **mọi trường**; quên gộp `completed` sẽ tạo báo cáo thiếu. Hàm kết hợp cũng phải tương thích với việc phân lô theo những cách khác nhau. Với số đếm nguyên không âm, phép cộng hợp lệ giúp giữ hợp đồng.

Chỉ khai báo đặc tính `CONCURRENT` khi accumulator thực sự hỗ trợ nhiều luồng cập nhật **cùng một container** an toàn và đúng. Trong collector trên, `SummaryAccumulator` không thread-safe; nó không khai báo `CONCURRENT`, nên stream framework quản lý việc tích lũy và hợp nhất những container thích hợp.

## 9. Bẫy quan trọng: không dùng reduce để sửa container mutable

Một lỗi phổ biến là sử dụng `reduce` ba tham số để thêm phần tử vào một collection được truyền làm identity:

~~~java
// Ví dụ SAI: không dùng trong ứng dụng.
var wrong = events.parallelStream().reduce(
        new java.util.ArrayList<String>(),
        (list, event) -> {
            list.add(event.courseId()); // Sửa chính accumulator.
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
);
~~~

**Vì sao sai?** `reduce(identity, accumulator, combiner)` được thiết kế cho phép giảm tuân thủ các quy tắc về identity, tính kết hợp, tương thích giữa accumulator và combiner, đồng thời hàm phải không gây tác động phụ lên nguồn dữ liệu hoặc chia sẻ state không kiểm soát. Trả về rồi sửa cùng một list identity có thể làm hỏng giả định khi xử lý song song; nhiều phần việc có thể dùng chung tham chiếu mutable đó. Kết quả có thể sai hoặc phát sinh lỗi.

Cách đúng là dùng **`collect`** vì collector tạo container riêng và có cơ chế kết hợp thích hợp:

~~~java
var ids = events.parallelStream()
        .map(LearningEvent::courseId)
        .collect(java.util.stream.Collectors.toList());
~~~

Hoặc nếu muốn kết quả không cho sửa và giữ encounter order phù hợp:

~~~java
var ids = events.stream()
        .map(LearningEvent::courseId)
        .toList();
~~~

Nếu muốn phép biến đổi trả về **một record mới mỗi bước** và không quan tâm chi phí, có thể tạo accumulator bất biến; nhưng nếu kết quả là collection lớn, `collect` thường gần với bản chất bài toán hơn.

### 9.1. Phân biệt reduce ba tham số với collect ba tham số

Java có hai dạng ba tham số dễ nhầm:

~~~text
reduce(identity, accumulator, combiner)
collect(supplier, accumulator, combiner)
~~~

Ở `reduce`, `identity` là **một giá trị** và accumulator kết hợp để trả về **giá trị mới**. Với `collect`, `supplier` là **hàm tạo container mới**, accumulator có thể mutate container được cấp riêng, và combiner gộp các container tạm.

Không được sao chép cơ học một accumulator mutate từ `collect` sang `reduce`. Điều quan trọng là hợp đồng của API, không phải số tham số trông tương tự.

## 10. Kết hợp phép tính cần giữ thứ tự với phép tính có thể chia lô

Không phải bài toán tổng hợp nào cũng có thể xử lý không quan tâm thứ tự.

**Có thể chia và ghép khi quy tắc đúng:** đếm phần tử, cộng tổng các giá trị phù hợp, hợp nhất tập ID hoặc ghép các thống kê có phép `merge` hợp lệ.

**Cần thứ tự:** xây nhật ký theo thời gian, xác định bản ghi “cuối cùng”, tính số dư sau một chuỗi giao dịch có quy tắc trạng thái, hoặc đánh giá một biểu thức không kết hợp.

Ví dụ “sự kiện học cuối cùng” phải xác định rõ:

- “Cuối” theo thời gian `completedAt` hay theo thứ tự nhận?
- Nếu hai sự kiện cùng timestamp thì so sánh bằng ID/số thứ tự nào?
- Nếu nguồn là stream unordered thì thứ tự nào được bảo đảm?

Một quy tắc chọn “mới nhất” có khóa so sánh tổng thứ tự rõ ràng có thể thực hiện bằng `max`; còn phụ thuộc logic “trạng thái sau mỗi bước” có thể cần fold tuần tự hoặc xử lý theo khóa có thứ tự.

**Khi dùng `parallelStream`**, Java có thể phân chia dữ liệu và ghép các kết quả trung gian. Hãy ưu tiên phép tích lũy có tính kết hợp và không có tác động phụ; đừng dựa vào thứ tự thực thi của các lambda hay tình cờ chạy đúng trên một bộ dữ liệu nhỏ.

## 11. Trạng thái trong DOP: cục bộ để tính toán, ổn định khi công bố

Một pipeline thường có hình dạng:

~~~mermaid
flowchart TD
    A["Sự kiện từ API / file / message"] --> B["Xác thực và chuẩn hóa"]
    B --> C["Danh sách hoặc dòng LearningEvent"]
    C --> D["map / filter / partition"]
    D --> E["reduce / fold / collect"]
    E --> F["Summary record và snapshot kết quả"]
    F --> G["Báo cáo / API / cache có kiểm soát"]
~~~

Ở mỗi ranh giới, hãy trả lời các câu hỏi:

1. **Dữ liệu đầu vào có hợp lệ không?** Type/record chưa tự kiểm tra các ràng buộc xuyên nhiều bản ghi như trùng sự kiện hoặc khóa tham chiếu không tồn tại.
2. **Phép tích lũy là gì?** Một số, bộ đếm nhiều trường, bản đồ nhóm hay danh sách?
3. **Có phải giữ thứ tự không?** Quy tắc chọn “cuối cùng” khác quy tắc đếm.
4. **Có dữ liệu chia sẻ mutable không?** Không cập nhật một map dùng chung từ nhiều nhánh stream nếu không có thiết kế đồng bộ phù hợp.
5. **Bên ngoài nhận gì?** Record hoặc collection có hợp đồng rõ ràng; tránh trả accumulator mutable đang được dùng để tính tiếp.
6. **Có cần tái sử dụng kết quả giữa các batch?** Định nghĩa hàm merge và phiên bản để kết hợp hoặc cập nhật báo cáo có kiểm soát.

Một phép giảm thuần theo đầu vào dễ kiểm thử:

~~~text
aggregate(events) -> summary
aggregate(events) -> cùng summary (nếu đầu vào và quy tắc không đổi)
~~~

Nếu thay vì đó tích lũy vào biến toàn cục, kết quả còn phụ thuộc vào những lệnh trước và việc nhiều luồng chạy đan xen. Điều này làm hành vi khó tái hiện, đặc biệt khi kiểm thử và phát lại dữ liệu.

## 12. Reduce/fold/collector liên quan gì đến batch, bộ nhớ và SIMD?

Trong DOP, **biểu diễn dữ liệu** và **mẫu truy cập** quyết định đáng kể chi phí. Cùng một phép cộng có thể chạy trên object, mảng primitive hoặc dữ liệu theo cột.

### 12.1. Giảm chi phí bằng primitive stream và vòng lặp

Với một triệu sự kiện Java, cách sau có thể phải truy cập từng object:

~~~java
long total = events.stream()
        .mapToLong(LearningEvent::secondsSpent)
        .sum();
~~~

`mapToLong` tạo luồng primitive ở giai đoạn trung gian, tránh boxing các `Long` trung gian theo cách điển hình của `map(LearningEvent::secondsSpent)` rồi thu thập boxed values. Nhưng danh sách record **vẫn có các object**; Java record không tự khiến dữ liệu nằm liên tục như mảng struct.

Nếu dữ liệu đầu vào vốn là `long[] durations`, một vòng lặp primitive có thể vừa rõ vừa tiết kiệm overhead:

~~~java
static long checkedTotal(long[] durations) {
    long result = 0L;
    for (long duration : durations) {
        if (duration < 0) {
            throw new IllegalArgumentException("duration âm");
        }
        result = Math.addExact(result, duration);
    }
    return result;
}
~~~

Đây cũng là **reduce về mặt ý nghĩa**, dù không gọi phương thức `reduce`. Không nên buộc mọi thuật toán thành một chuỗi Stream nếu loop diễn đạt hợp đồng tốt hơn.

### 12.2. Array of Structures (AoS) và Structure of Arrays (SoA)

Giả sử báo cáo chỉ cần `secondsSpent`:

~~~text
AoS logic:
  Event(U01, JAVA, 60, STARTED)
  Event(U02, JAVA, 90, COMPLETED)
  Event(U03, SQL, 120, COMPLETED)

SoA:
  learnerIds: [U01, U02, U03]
  courseIds:  [JAVA, JAVA, SQL]
  durations:  [ 60,   90, 120]
  outcomes:   [ S,    C,   C  ]
~~~

SoA có thể giúp quét cột số liên tục mà không cần đọc những trường không liên quan. Nhưng nó đòi hỏi các cột thống nhất chỉ số, có chi phí chuyển đổi từ record và làm một số tác vụ truy cập toàn bản ghi phức tạp hơn. Với tập dữ liệu nhỏ hoặc báo cáo đọc nhiều trường, AoS có thể hợp lý.

Phép tích lũy theo nhóm vẫn cần biểu diễn khóa: `Map<courseId,SummaryAccumulator>`, sorting theo khóa hoặc index tùy khối lượng. **Bố trí bộ nhớ tối ưu không thay thế quy tắc kết hợp đúng.**

### 12.3. Batch và SIMD

**Batch processing** cho phép chia dữ liệu thành các khối, giảm từng khối rồi ghép kết quả. Muốn kết quả đúng, hàm `merge` phải thỏa hợp đồng về identity/tính kết hợp tương ứng. Đếm và cộng tổng là ví dụ thường phù hợp.

**SIMD** (Single Instruction, Multiple Data) cho phép xử lý nhiều số bằng lệnh phần cứng phù hợp. Dãy số primitive đồng nhất và tính toán tuyến tính có thể tạo điều kiện vectorization, nhưng không bảo đảm Java/JVM luôn vector hóa chỉ vì dùng `reduce` hoặc `sum`. Kiểm tra điều kiện, truy cập map không đều, tràn số cần xử lý và nhánh điều kiện có thể ảnh hưởng chiến lược tối ưu.

Với **ECS** (Entity–Component–System), một system có thể reduce một số thuộc tính component của nhiều entity; các component theo cột có thể hỗ trợ quét hiệu quả. Tuy nhiên, ECS và SIMD là lựa chọn kiến trúc/hiệu năng, không phải yêu cầu để giải thích hoặc dùng `reduce`.

### 12.4. Đo đúng thứ cần tối ưu

Khi benchmark các phương án, cần xem xét:

- Số bản ghi, số khóa nhóm và phân bố số bản ghi trên mỗi khóa.
- Tỷ lệ lọc, số trường cần đọc, kiểu số và chính sách tràn.
- Chi phí boxing, allocation, GC và số container trung gian.
- Mẫu truy cập bộ nhớ, locality và chi phí tạo index hoặc chuyển đổi AoS/SoA.
- Độ trễ toàn pipeline, chứ không chỉ thời gian một lần cộng.
- Số luồng, độ lớn batch, chi phí chia/gộp, tranh chấp và thay đổi thứ tự.
- Tính đúng đắn: kết quả ở hai chiến lược phải phù hợp với hợp đồng đã định, kể cả dữ liệu rỗng và trường hợp xung đột.

Một `parallelStream` có thể chậm hơn stream tuần tự nếu tập dữ liệu nhỏ, hàm xử lý nhẹ hoặc chi phí phân chia/gộp lớn. Chỉ bật song song sau khi xác nhận tính đúng đắn và đo trên hệ thống mục tiêu.

## 13. Sai lầm thường gặp

**Sai lầm 1 — Coi reduce là phép lặp với bất kỳ hàm nào.** Java Stream yêu cầu phép kết hợp thích hợp; phép trừ hoặc logic phụ thuộc thứ tự không nên dùng như một reducer tùy ý trong xử lý song song.

**Sai lầm 2 — Dùng identity sai.** Khởi đầu tổng bằng `1` thay vì `0` khiến kết quả lệch. Nếu cùng identity được áp dụng cho nhiều phần song song, sai số có thể tăng theo số phần.

**Sai lầm 3 — Dùng reduce để mutate list/map.** Identity mutable dùng chung và accumulator có side effect có thể vi phạm hợp đồng giảm. Dùng `collect` với supplier riêng, accumulator và combiner đúng.

**Sai lầm 4 — Combiner quên một trường.** Nếu chỉ gộp `seconds` mà bỏ `completed`, báo cáo của mỗi nhóm có thể trông đúng ở tuần tự nhưng sai khi chia lô.

**Sai lầm 5 — Dựa vào thứ tự trong `HashMap`.** Bảng băm không bảo đảm thứ tự duyệt theo khóa; nếu cần báo cáo ổn định, hãy sắp xếp hoặc dùng `TreeMap` với comparator phù hợp.

**Sai lầm 6 — Coi phép cộng `double` hoàn toàn kết hợp.** Sai số làm tròn có thể khiến kết quả khác theo cách chia lô. Định nghĩa yêu cầu chính xác và chọn biểu diễn số phù hợp.

**Sai lầm 7 — Bỏ qua trường hợp stream rỗng.** `reduce(identity, op)` trả identity, còn `reduce(op)` trả `Optional.empty()`; phía gọi phải biết ý nghĩa tập rỗng.

**Sai lầm 8 — Giả định collector luôn trả collection bất biến.** `Collectors.toList()` không cam kết kiểu cụ thể hoặc tính mutable. Nếu API yêu cầu snapshot, hãy hoàn thiện bằng collection bất biến hoặc bản sao bảo vệ.

**Sai lầm 9 — Tối ưu parallel trước khi kiểm tra dữ liệu.** Lỗi trùng, tham chiếu không hợp lệ hoặc hàm reducer sai hợp đồng vẫn là lỗi, dù SIMD hay đa luồng có nhanh hơn.

**Sai lầm 10 — Viết pipeline quá dài và khó kiểm tra.** Một vòng lặp đặt tên biến rõ ràng đôi khi dễ hiểu hơn nhiều lớp `map`/`flatMap`/`collect` lồng nhau. DOP chú trọng hợp đồng và luồng dữ liệu, không bắt buộc một kiểu cú pháp.

## 14. Bài tập thực hành

**Bối cảnh:** một dịch vụ phân tích có một triệu `LearningEvent`, cần báo cáo theo `courseId`:

- `totalSeconds`: tổng số giây học, yêu cầu phát hiện tràn số.
- `completedCount`: số sự kiện có `outcome == COMPLETED`.
- `distinctLearners`: số học viên khác nhau của từng khóa.
- `latestEvent`: sự kiện mới nhất nếu có trường `occurredAt`.

### Yêu cầu

1. Với từng chỉ số, xác định dùng `reduce`, `fold` hay `Collector` sẽ dễ hiểu hơn, và vì sao.
2. Viết `Collector` tích lũy `totalSeconds` và `completedCount` trong một lượt, dùng accumulator cục bộ và finisher trả record bất biến.
3. Bổ sung `Set<String>` để đếm học viên phân biệt. Hàm `merge` phải gộp tập như thế nào khi xử lý song song?
4. Xác định thứ tự đối với `latestEvent`. Nếu trùng `occurredAt`, đề xuất một khóa phụ để tạo quy tắc so sánh ổn định.
5. Thử dữ liệu rỗng, một sự kiện, trùng learner, hai khóa khác nhau, tổng rất lớn và input có `null`. Chỉ ra đầu vào nào hợp lệ theo hợp đồng và cách báo lỗi.
6. So sánh chạy tuần tự, parallel stream và xử lý theo lô từ cơ sở dữ liệu. Nêu cách kiểm tra hai phương án trả kết quả tương đương theo chính sách số liệu.

### Gợi ý lời giải

- `totalSeconds` và `completedCount` có thể cộng dồn bằng phép kết hợp có identity phù hợp; hai chỉ số nên gộp trong một `Collector` nếu báo cáo cùng nhóm.
- `distinctLearners` cần tích lũy một tập khóa; dùng `Set` riêng trong mỗi accumulator, `merge` dùng `addAll` trên một tập sở hữu cục bộ. Khi xuất kết quả, chỉ trả số lượng hoặc một bản sao bất biến, không lộ tập có thể tiếp tục sửa.
- `latestEvent` cần trường thời gian và khóa so sánh phụ; nếu chỉ dựa vào thứ tự đến của message mà không bảo đảm thứ tự nguồn, kết quả có thể không ổn định.
- Để tránh kết quả sai khi chia lô, so sánh báo cáo trên các phép chia khác nhau và xác nhận combiner/identity đúng. Nếu bài toán không cho phép tràn số, dùng `Math.addExact` hoặc kiểu số lớn hơn theo nhu cầu.
- Nếu nhóm có số học viên phân biệt cực lớn, bộ nhớ của `Set` tăng theo số khóa; có thể cân nhắc thuật toán thống kê xấp xỉ **chỉ khi** hợp đồng cho phép kết quả xấp xỉ và sai số đã được công bố.

### Thử thách mở rộng: tự viết fold

Dùng `foldLeft` ở mục 6 để tích lũy một `TextStats` và so sánh với một collector có accumulator mutable. Đo số record tạm được tạo, chi phí GC và thời gian xử lý cho các danh sách `1.000`, `100.000` và `1.000.000` phần tử. Giải thích vì sao một phiên bản nhiều cấp phát vẫn có thể dễ kiểm thử và đủ nhanh trong tình huống dữ liệu nhỏ.

## 15. Câu hỏi tự kiểm tra

1. Identity và associativity của một reducer là gì? Cho một ví dụ đúng và một ví dụ sai.
2. Vì sao `reduce(0L, Math::addExact)` và `max()` khác nhau ở kết quả cho stream rỗng?
3. `foldLeft` khác `foldRight` như thế nào khi toán tử là phép trừ?
4. Vì sao Java `Stream.reduce` không phải lựa chọn an toàn cho accumulator mutable như `ArrayList`?
5. Một `Collector` cần supplier, accumulator, combiner và finisher để làm gì?
6. Vì sao không được đánh dấu `CONCURRENT` cho accumulator không thread-safe?
7. Có thể dùng `groupingBy` kết hợp `counting` hoặc `summingLong` như thế nào?
8. Kết quả tổng `double` khi chạy parallel có thể khác tuần tự vì sao?
9. Khi nào cần duy trì encounter order và khi nào có thể bỏ qua thứ tự?
10. Tại sao phép thu thập theo batch có thể dùng bộ nhớ liên tục/SoA, nhưng API đầu ra vẫn là record bất biến?

## 16. Tổng kết

**Reduce** là phép gộp các phần tử theo quy tắc kết hợp và identity rõ ràng. **Fold** nhấn mạnh hướng duyệt và cho phép tích lũy sang kiểu kết quả khác. **Collector** mô tả quá trình tạo, cập nhật, hợp nhất và hoàn thiện một cấu trúc kết quả, đặc biệt hữu ích khi nhóm dữ liệu hoặc tính nhiều chỉ số cùng lúc.

Trong Data Oriented Programming, hãy chọn công cụ phản ánh đúng **hợp đồng của dữ liệu** và **mẫu xử lý**. Tích lũy có thể dùng trạng thái mutable cục bộ để tiết kiệm cấp phát, rồi xuất bản kết quả ngoài API có ý nghĩa rõ ràng. Để xử lý song song hoặc phân lô an toàn, cần đảm bảo quy tắc ghép hợp lệ, kiểm soát tác động phụ và thứ tự. Hiệu năng của reduce, fold, collector, SoA hay SIMD phải được đánh giá từ **tính đúng đắn trước, rồi đo đạc trên workload thực tế**.
