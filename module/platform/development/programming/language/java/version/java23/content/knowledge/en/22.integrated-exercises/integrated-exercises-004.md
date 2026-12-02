# Xử lý luồng dữ liệu bằng Gatherer trên JDK 24 trở lên

## Mục tiêu thực hành

Trong bài này, bạn sẽ xây dựng một thao tác trung gian tùy chỉnh để gom các phần tử của Stream thành từng batch có kích thước cố định. Mỗi batch là một danh sách bất biến; batch cuối cùng vẫn được phát ra nếu còn ít phần tử hơn kích thước yêu cầu. Bạn sẽ dùng Gatherer để xử lý luồng dữ liệu, kiểm thử dữ liệu rỗng và batch chưa đủ phần tử, sau đó so sánh cách chạy tuần tự với cách chạy song song.

Sau khi hoàn thành, bạn có thể:

- Giải thích vai trò của initializer, integrator, combiner và finisher.
- Viết Gatherer có trạng thái để phát batch ngay khi đủ phần tử.
- Dùng downstream để chuyển kết quả sang bước tiếp theo và dừng khi downstream không còn nhận dữ liệu.
- Giải thích vì sao batch theo ranh giới toàn luồng cần xử lý đặc biệt khi Stream chạy song song.
- Kiểm thử các trường hợp rỗng, đủ batch, batch cuối chưa đầy và kích thước không hợp lệ.
- Nhận biết khi nào nên dùng Gatherers.windowFixed có sẵn thay cho code tùy chỉnh.

## 1. Phiên bản Java và trạng thái API

Gatherer từng được giới thiệu dưới dạng Preview, sau đó trở thành API ổn định:

| Phiên bản | JEP | Trạng thái |
|---|---:|---|
| JDK 22 | JEP 461 — Stream Gatherers | Preview lần đầu |
| JDK 23 | JEP 473 — Stream Gatherers (Second Preview) | Preview lần thứ hai |
| JDK 24 | JEP 485 — Stream Gatherers | Hoàn tất, API ổn định |
| JDK 25–27 | — | API tiếp tục ổn định |

Bài thực hành dùng API chính thức từ **JDK 24 trở lên**, đối chiếu tài liệu Java SE 27. Các kiểu Gatherer, Gatherer.Integrator, Gatherer.Downstream, Gatherers và phương thức Stream.gather nằm trong module java.base, package java.util.stream. Không cần --enable-preview và không cần thêm module.

Nếu dự án còn chạy JDK 22 hoặc 23, ví dụ trong bài không thể biên dịch như API stable. Khi đó phải dùng đúng phiên bản Preview tương ứng và các cờ Preview của JDK đó; không nên mang cấu hình Preview cũ sang JDK 24 trở lên.

## 2. Bài toán: gom dữ liệu thành batch

Giả sử hệ thống nhận các bản ghi theo thứ tự:

~~~text
1, 2, 3, 4, 5, 6, 7, 8
~~~

Với kích thước batch là 3, kết quả mong muốn:

~~~text
[[1, 2, 3], [4, 5, 6], [7, 8]]
~~~

Batch cuối có thể chưa đầy. Nếu luồng rỗng, không tạo batch nào. Nếu số phần tử chia hết cho kích thước batch, không tạo thêm batch rỗng.

Đây là một thao tác nhiều phần tử đầu vào tạo thành một phần tử đầu ra (many-to-one), có trạng thái vì cần nhớ các phần tử đang chờ đủ batch. Với Stream API thông thường, có thể tự viết vòng lặp bên ngoài pipeline; Gatherer cho phép đóng gói logic này thành một intermediate operation và kết hợp nó với các thao tác Stream khác.

## 3. Bốn thành phần của Gatherer

Một Gatherer được mô tả bằng tối đa bốn hàm:

| Thành phần | Kiểu vai trò | Nhiệm vụ trong bài batching |
|---|---|---|
| Initializer | Supplier<A> | Tạo buffer mới cho một lần xử lý hoặc một partition |
| Integrator | Gatherer.Integrator<A,T,R> | Nhận phần tử đầu vào, cập nhật buffer và phát batch khi buffer đầy |
| Combiner | BinaryOperator<A> | Ghép hai trạng thái khi Gatherer được phép chạy song song |
| Finisher | BiConsumer<A, Downstream<? super R>> | Phát batch cuối còn dư khi upstream kết thúc |

Trong chữ ký Gatherer<T,A,R>:

- T là kiểu phần tử đầu vào.
- A là kiểu trạng thái trung gian.
- R là kiểu phần tử đầu ra.

Với bài này, T là Integer, A là ArrayList<Integer> đang giữ các phần tử chưa đủ batch, và R là List<Integer>.

Integrator nhận state, element và downstream. Nó trả về true nếu muốn nhận phần tử tiếp theo, false nếu muốn dừng tích hợp. downstream.push(result) trả về false khi bước sau không nhận thêm kết quả; hãy truyền trạng thái đó ra khỏi integrator để hỗ trợ short-circuit.

Finisher chỉ chạy khi upstream đã kết thúc. Đây là nơi phát batch cuối chưa đầy. Nếu buffer rỗng, finisher không phát gì.

Combiner chỉ có ý nghĩa khi Gatherer hỗ trợ parallel evaluation. Combiner phải kết hợp hai trạng thái theo đúng ngữ nghĩa của phép biến đổi. Không thể tùy tiện thêm left.addAll(right) cho mọi Gatherer: việc ghép state phải bảo toàn thứ tự và ranh giới kết quả.

## 4. Viết Gatherer tuần tự có bộ đệm giới hạn

Phiên bản đầu tiên dùng Gatherer.ofSequential. Nó phát từng batch ngay khi đủ phần tử, do đó buffer chỉ cần chứa tối đa batchSize phần tử. Không cung cấp combiner nghĩa là Gatherer này chỉ được đánh giá tuần tự.

Tạo file GathererBatchingExercise.java với nội dung sau:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class GathererBatchingExercise {

    static <T> Gatherer<T, ArrayList<T>, List<T>> batchSequential(
            int batchSize) {
        requirePositive(batchSize);

        return Gatherer.<T, ArrayList<T>, List<T>>ofSequential(
                () -> new ArrayList<>(batchSize),
                (buffer, element, downstream) -> {
                    buffer.add(element);

                    if (buffer.size() < batchSize) {
                        return true;
                    }

                    List<T> batch = immutableCopy(buffer);
                    buffer.clear();
                    return downstream.push(batch);
                },
                (buffer, downstream) -> {
                    if (!buffer.isEmpty()) {
                        downstream.push(immutableCopy(buffer));
                    }
                }
        );
    }

    static <T> Gatherer<T, ArrayList<T>, List<T>> batchParallelAtEnd(
            int batchSize) {
        requirePositive(batchSize);

        return Gatherer.<T, ArrayList<T>, List<T>>of(
                ArrayList::new,
                (state, element, downstream) -> {
                    state.add(element);
                    return true;
                },
                (left, right) -> {
                    left.addAll(right);
                    return left;
                },
                (state, downstream) -> {
                    for (int from = 0; from < state.size();) {
                        int length = Math.min(batchSize, state.size() - from);
                        int to = from + length;

                        if (!downstream.push(
                                immutableCopy(state.subList(from, to)))) {
                            break;
                        }

                        from = to;
                    }
                }
        );
    }

    private static <T> List<T> immutableCopy(List<T> values) {
        return Collections.unmodifiableList(new ArrayList<>(values));
    }

    private static void requirePositive(int batchSize) {
        if (batchSize < 1) {
            throw new IllegalArgumentException(
                    "batchSize must be greater than zero");
        }
    }

    private static void checkEquals(
            String label, Object expected, Object actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    label + ": expected " + expected + " but got " + actual);
        }
        System.out.println(label + " = " + actual);
    }

    private static void checkInvalidSize() {
        try {
            batchSequential(0);
            throw new AssertionError("batch size 0 must be rejected");
        } catch (IllegalArgumentException expected) {
            System.out.println("invalid batch size = PASS");
        }
    }

    public static void main(String[] args) {
        List<Integer> source = List.of(1, 2, 3, 4, 5, 6, 7, 8);
        List<List<Integer>> expected = List.of(
                List.of(1, 2, 3),
                List.of(4, 5, 6),
                List.of(7, 8)
        );

        List<List<Integer>> sequential = source.stream()
                .gather(batchSequential(3))
                .toList();
        checkEquals("sequential", expected, sequential);

        List<List<Integer>> parallel = source.parallelStream()
                .gather(batchParallelAtEnd(3))
                .toList();
        checkEquals("parallel", expected, parallel);

        List<List<Integer>> empty = Stream.<Integer>empty()
                .gather(batchSequential(3))
                .toList();
        checkEquals("empty", List.of(), empty);

        List<List<Integer>> exact = Stream.of(1, 2, 3, 4, 5, 6)
                .gather(batchSequential(3))
                .toList();
        checkEquals(
                "exact",
                List.of(List.of(1, 2, 3), List.of(4, 5, 6)),
                exact);

        List<List<Integer>> partial = Stream.of(1, 2)
                .gather(batchSequential(3))
                .toList();
        checkEquals("partial", List.of(List.of(1, 2)), partial);

        List<List<Integer>> builtIn = source.stream()
                .gather(Gatherers.windowFixed(3))
                .toList();
        checkEquals("built-in windowFixed", expected, builtIn);

        checkInvalidSize();
        System.out.println("All checks passed.");
    }
}
~~~

### Đọc luồng xử lý

1. requirePositive từ chối kích thước bằng 0 hoặc âm ngay khi tạo Gatherer.
2. Initializer tạo một ArrayList mới với capacity bằng kích thước batch.
3. Integrator thêm phần tử hiện tại vào buffer.
4. Nếu buffer chưa đầy, integrator trả true để nhận phần tử tiếp theo.
5. Khi buffer đầy, code tạo một bản sao bất biến, xóa buffer và đẩy batch xuống downstream.
6. Nếu downstream trả false, integrator cũng trả false để dừng upstream.
7. Khi upstream kết thúc, finisher phát phần còn dư nếu buffer không rỗng.

immutableCopy tạo bản sao trước khi buffer bị xóa. Nếu đưa trực tiếp buffer xuống downstream rồi gọi clear(), các batch đã phát có thể cùng tham chiếu một danh sách bị thay đổi, khiến kết quả sai. Bản sao bất biến giữ dữ liệu của từng batch ổn định. Cách tạo bản sao này cũng cho phép phần tử đầu vào là null; nếu dùng List.copyOf, cần chấp nhận rằng phần tử null sẽ gây NullPointerException.

## 5. Dùng Gatherer trong Stream pipeline

Phương thức main ở trên áp dụng Gatherer như một intermediate operation:

~~~java
List<List<Integer>> batches = source.stream()
        .gather(batchSequential(3))
        .toList();
~~~

Kết quả:

~~~text
[[1, 2, 3], [4, 5, 6], [7, 8]]
~~~

gather là intermediate operation nên pipeline vẫn lazy. Gatherer chỉ thực thi khi terminal operation như toList() được gọi. Mỗi batch được chuyển xuống bước tiếp theo ngay khi đủ ba phần tử; không cần đợi toàn bộ source kết thúc mới phát batch.

Có thể kết hợp với các intermediate operation khác:

~~~java
List<List<Integer>> evenBatches = source.stream()
        .filter(number -> number % 2 == 0)
        .gather(batchSequential(2))
        .toList();
~~~

Kết quả:

~~~text
[[2, 4], [6, 8]]
~~~

Batching diễn ra sau filter, vì vậy chỉ những phần tử còn lại sau lọc mới được tính vào kích thước batch.

## 6. Vì sao không thể ghép batch song song một cách ngây thơ?

Giả sử source có thứ tự 1 đến 8, kích thước batch là 3. Một parallel stream có thể chia source thành các partition:

~~~text
Partition trái:  [1, 2, 3, 4]
Partition phải:  [5, 6, 7, 8]
~~~

Nếu mỗi partition tự phát batch khi đủ ba phần tử, partition trái phát [1, 2, 3], partition phải phát [5, 6, 7]; hai phần dư là 4 và 8. Ghép hai phần dư sau đó không thể sửa lại các batch đã phát. Kết quả sẽ sai so với ranh giới batch của toàn bộ encounter order:

~~~text
Sai: [[1, 2, 3], [5, 6, 7], [4, 8]]
Đúng: [[1, 2, 3], [4, 5, 6], [7, 8]]
~~~

Vì vậy, một combiner chỉ nối các buffer còn dư không đủ để làm cho Gatherer batching tuần tự trở nên đúng trong parallel stream. Output đã gửi xuống downstream không thể được thu hồi khi các partition được kết hợp.

Có hai lựa chọn thực tế:

- Dùng Gatherer tuần tự có buffer giới hạn nếu cần phát kết quả sớm và kiểm soát bộ nhớ.
- Nếu thật sự cần parallel evaluation với batch theo encounter order toàn cục, giữ trạng thái partition cho đến khi combiner ghép xong, rồi mới phát batch trong finisher. Cách này dùng bộ nhớ tỷ lệ với toàn bộ số phần tử.

## 7. Biến thể có combiner cho parallel stream

Phiên bản batchParallelAtEnd cung cấp đủ initializer, integrator, combiner và finisher qua Gatherer.of. Integrator chỉ tích lũy phần tử vào state; nó không phát batch sớm. Combiner nối state trái với state phải. Sau khi các partition được kết hợp, finisher mới chia state hoàn chỉnh thành batch.

Combiner thực hiện phép nối danh sách. Với ordered stream, các partition được kết hợp theo encounter order, nên left.addAll(right) giữ đúng thứ tự phần tử. State phải độc lập trong từng partition; không dùng một ArrayList static hoặc chia sẻ chung cho nhiều integrator. Sau khi state được đưa vào combiner, state bên phải không được tái sử dụng như một state đang tích lũy.

### Trade-off của phiên bản song song

Phiên bản này có thể được đánh giá song song vì đã cung cấp combiner, nhưng nó giữ tất cả phần tử trong state cho đến finisher. Nếu source có n phần tử, bộ nhớ tích lũy là O(n), chưa kể các bản sao batch đầu ra. Nó cũng không phát batch sớm và không phù hợp với stream vô hạn.

Đây là ví dụ để học ngữ nghĩa combiner, không phải lời khuyên rằng parallel luôn nhanh hơn. Với thao tác batching đơn giản, chi phí chia partition và ghép danh sách có thể lớn hơn lợi ích xử lý song song. Đo workload thực tế trước khi chọn.

Không gọi unordered() nếu yêu cầu batch phải theo đúng thứ tự đầu vào. Với unordered stream, không có encounter order toàn cục để xác định ranh giới batch ổn định. Nếu thứ tự không quan trọng, cần định nghĩa rõ một quy tắc gom nhóm khác thay vì dựa vào thứ tự tình cờ của các partition.

## 8. Kết quả kiểm thử

Code hoàn chỉnh ở trên kiểm tra:

| Trường hợp | Đầu vào | Kết quả mong đợi |
|---|---|---|
| Sequential | 1 đến 8, batch size 3 | [[1, 2, 3], [4, 5, 6], [7, 8]] |
| Parallel ordered | 1 đến 8, batch size 3 | [[1, 2, 3], [4, 5, 6], [7, 8]] |
| Empty | Không có phần tử | [] |
| Exact | 1 đến 6, batch size 3 | [[1, 2, 3], [4, 5, 6]] |
| Partial | 1, 2, batch size 3 | [[1, 2]] |
| Built-in | 1 đến 8, Gatherers.windowFixed(3) | [[1, 2, 3], [4, 5, 6], [7, 8]] |
| Invalid size | batch size 0 | IllegalArgumentException |

Kết quả console mong đợi:

~~~text
sequential = [[1, 2, 3], [4, 5, 6], [7, 8]]
parallel = [[1, 2, 3], [4, 5, 6], [7, 8]]
empty = []
exact = [[1, 2, 3], [4, 5, 6]]
partial = [[1, 2]]
built-in windowFixed = [[1, 2, 3], [4, 5, 6], [7, 8]]
invalid batch size = PASS
All checks passed.
~~~

Các test xác nhận batch cuối chưa đầy vẫn được phát trong finisher, source rỗng không sinh batch, và số phần tử chia hết cho batch size không tạo batch rỗng.

## 9. Biên dịch và chạy

Lưu toàn bộ code vào file GathererBatchingExercise.java. Dùng JDK 24 trở lên. Nếu đang cài JDK 27, có thể biên dịch với API target 24:

~~~bash
javac --release 24 GathererBatchingExercise.java
java GathererBatchingExercise
~~~

Hoặc biên dịch trực tiếp theo JDK hiện tại:

~~~bash
javac GathererBatchingExercise.java
java GathererBatchingExercise
~~~

Không thêm --enable-preview. Nếu compiler báo không tìm thấy Gatherer, Gatherers hoặc Stream.gather, kiểm tra java -version và javac -version; JDK đang dùng có thể thấp hơn 24 hoặc JAVA_HOME và PATH đang trỏ tới hai bản JDK khác nhau.

## 10. So sánh với Gatherers.windowFixed

JDK 24 đã cung cấp Gatherers.windowFixed(int) để gom phần tử theo nhóm có kích thước cố định. Nó đã xử lý các trường hợp empty và partial window, trả về các danh sách không thể sửa đổi, và ném IllegalArgumentException khi kích thước nhỏ hơn 1.

| Tiêu chí | Custom batchSequential | Custom batchParallelAtEnd | Gatherers.windowFixed |
|---|---|---|---|
| Phát batch khi đủ phần tử | Có | Không, đợi finisher | API tự quản lý |
| Batch cuối chưa đầy | Finisher phát | Finisher phát | Có |
| Empty source | Không có batch | Không có batch | Không có batch |
| Parallel evaluation | Không; dùng ofSequential | Có combiner | API tích hợp |
| Bộ nhớ state | O(batchSize) | O(n) | Do implementation quản lý |
| Tùy biến metadata hoặc quy tắc flush | Có thể mở rộng | Có thể mở rộng | Chỉ dùng hành vi được API cung cấp |

Trong ứng dụng thực tế, ưu tiên Gatherers.windowFixed nếu yêu cầu đúng là fixed-size window. Tự viết Gatherer khi cần logic riêng, ví dụ:

- Đóng batch khi gặp ranh giới nhóm hoặc thay đổi key.
- Phát batch khi đủ kích thước hoặc khi một điều kiện nghiệp vụ được thỏa mãn.
- Đính kèm metadata như sequence number, thời điểm flush hoặc nguyên nhân flush.
- Áp dụng quy tắc loại bỏ, kiểm tra hoặc biến đổi dữ liệu trong lúc tích lũy.

Tài liệu JDK 27 lưu ý windowFixed có thể cấp phát các window liền kề và eager để tăng hiệu quả. Window size quá lớn trên stream nhỏ có thể làm tăng bộ nhớ dùng trong thời gian đánh giá thao tác. Không chọn window size lớn tùy tiện.

## 11. Mở rộng bài tập

### Bài tập A: batch theo key liên tiếp

Cho đầu vào:

~~~text
("A", 10), ("A", 11), ("B", 20), ("B", 21), ("A", 12)
~~~

Hãy tạo Gatherer phát một batch khi key thay đổi. Kết quả mong muốn:

~~~text
[("A", 10), ("A", 11)]
[("B", 20), ("B", 21)]
[("A", 12)]
~~~

Gợi ý: state cần giữ key hiện tại và buffer. Khi nhận phần tử có key khác, phát buffer cũ trước, sau đó bắt đầu buffer mới. Finisher phát buffer cuối. Vì ranh giới nhóm phụ thuộc encounter order, hãy bắt đầu với ofSequential.

### Bài tập B: batch theo điều kiện thời gian

Mở rộng logic để flush khi đủ batchSize hoặc khi một điều kiện thời gian được kiểm tra tại lúc nhận phần tử tiếp theo. Xác định rõ đây là event-time, processing-time hay thời điểm quan sát của ứng dụng; Gatherer không tự tạo timer nền để flush khi upstream không phát thêm phần tử.

### Bài tập C: cửa sổ trượt

Thử thay Gatherers.windowFixed(3) bằng Gatherers.windowSliding(3):

~~~java
List<List<Integer>> sliding = source.stream()
        .gather(Gatherers.windowSliding(3))
        .toList();
System.out.println(sliding);
~~~

Với đầu vào từ 1 đến 8, các window đầy đủ sẽ chồng lấn nhau:

~~~text
[[1, 2, 3], [2, 3, 4], [3, 4, 5], [4, 5, 6], [5, 6, 7], [6, 7, 8]]
~~~

Khác với fixed batching, mỗi phần tử có thể xuất hiện trong nhiều window. Hãy cân nhắc chi phí lưu trữ và sao chép khi window size lớn.

## 12. Nguyên tắc khi thiết kế Gatherer

- Khởi tạo state mới cho mỗi lần xử lý; không dùng mutable state static hoặc chia sẻ giữa các pipeline.
- Chỉ phát bản sao hoặc dữ liệu bất biến nếu state sẽ tiếp tục được sửa.
- Dùng finisher cho phần dữ liệu còn dư hoặc thao tác cần thực hiện đúng một lần khi upstream kết thúc.
- Trả về false từ integrator khi downstream từ chối thêm kết quả hoặc khi thuật toán chủ động short-circuit.
- Chỉ cung cấp combiner nếu có thể định nghĩa phép kết hợp state đúng với ngữ nghĩa toàn luồng.
- Với ordered stream, bảo toàn encounter order trong combiner nếu ranh giới batch phụ thuộc thứ tự.
- Không giả định parallel() tự làm một Gatherer tuần tự trở thành song song; Gatherer dùng default combiner chỉ được đánh giá tuần tự.
- Không gom toàn bộ stream vào state nếu source có thể vô hạn hoặc nếu cần bounded memory.
- Ưu tiên Gatherers có sẵn như windowFixed, windowSliding, fold, scan hoặc mapConcurrent khi chúng đáp ứng yêu cầu.
- Đo hiệu năng trước khi chọn parallel; việc chia partition và kết hợp state có chi phí.

## Kết luận

Gatherer mở rộng Stream bằng một intermediate operation có thể giữ state, phát nhiều kết quả và thực hiện thao tác cuối khi upstream kết thúc. Với batching tuần tự, initializer tạo buffer, integrator phát batch khi đầy và finisher phát phần còn dư; cách này giữ bộ nhớ ở mức O(batchSize). Với parallel batching theo encounter order, combiner phải kết hợp state theo đúng thứ tự và ví dụ trong bài trì hoãn phát kết quả đến finisher, đổi lại cần O(n) bộ nhớ. Nếu chỉ cần fixed-size window thông thường, Gatherers.windowFixed từ JDK 24 là lựa chọn ổn định và ngắn gọn hơn.

## Tài liệu tham khảo

- [JEP 461 — Stream Gatherers (Preview), JDK 22](https://openjdk.org/jeps/461)
- [JEP 473 — Stream Gatherers (Second Preview), JDK 23](https://openjdk.org/jeps/473)
- [JEP 485 — Stream Gatherers (Final), JDK 24](https://openjdk.org/jeps/485)
- [Java SE 27 API — Gatherer](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html)
- [Java SE 27 API — Gatherer.Integrator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html)
- [Java SE 27 API — Gatherer.Downstream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html)
- [Java SE 27 API — Gatherers](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html)
- [Java SE 27 API — Stream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 27 — Stream Gatherers](https://docs.oracle.com/en/java/javase/27/core/stream-gatherers.html)
