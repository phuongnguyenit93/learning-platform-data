# Ghép phần tử theo vị trí bằng zip

Trong lập trình dataflow, nhiều pipeline nhận dữ liệu từ hai hoặc nhiều nguồn độc lập rồi cần kết hợp chúng thành một kết quả. **`zip`** là phép kết hợp ghép phần tử theo vị trí: phần tử thứ nhất của nguồn A đi cùng phần tử thứ nhất của nguồn B, phần tử thứ hai đi cùng phần tử thứ hai, và cứ tiếp tục như vậy.

Ví dụ, hai luồng chứa tên học viên và điểm số theo cùng thứ tự có thể được ghép thành luồng kết quả `(tên, điểm)`. Phép `zip` không tự tìm học viên trùng tên, không ghép theo timestamp và cũng không chờ các giá trị “đến cùng lúc”. Nó ghép theo **vị trí tương ứng trong từng luồng**.

Bài thuộc chương **Kết hợp luồng** của module `DATAFLOW_PROGRAMMING`, tập trung vào ngữ nghĩa của `zip`, điều kiện tạo cặp, hành vi khi nguồn lệch độ dài hoặc tốc độ, và cách áp dụng trong Java, `CompletableFuture` cùng Reactive Streams.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích quy tắc ghép phần tử thứ `i` của mỗi nguồn thành một kết quả.
2. Xác định số phần tử đầu ra của `zip` với các nguồn hữu hạn và giải thích điều gì xảy ra khi một nguồn kết thúc sớm.
3. Phân biệt `zip` với `merge`, `concat`, `combineLatest` và `join` theo khóa/thời gian.
4. Thiết kế cách ghép nhiều stream có tốc độ phát khác nhau, hiểu buffer, demand và backpressure.
5. Sử dụng ví dụ Java để ghép danh sách, `CompletableFuture.thenCombine` để kết hợp hai kết quả đơn và Reactor `Flux.zip` để ghép stream.
6. Nhận biết rủi ro lệch thứ tự, dữ liệu thiếu, duplicate, lỗi nguồn và side effect khi ghép luồng.

## 2. Ngữ nghĩa của phép zip

### 2.1. Ghép theo chỉ số logic

Cho hai luồng hữu hạn:

\[
A=[a_1,a_2,\ldots,a_m]
\]

\[
B=[b_1,b_2,\ldots,b_n]
\]

Phép `zip` tạo các cặp:

\[
\operatorname{zip}(A,B)
=[(a_1,b_1),(a_2,b_2),\ldots,(a_k,b_k)]
\]

trong đó:

\[
k=\min(m,n)
\]

Đây là quy tắc thông dụng của zip trên các nguồn hữu hạn: chỉ tạo cặp khi **mỗi nguồn đều có phần tử tương ứng**. Những phần tử còn dư ở nguồn dài hơn không tạo được cặp và thường không xuất hiện trong output; cách hủy/tiêu thụ phần còn dư cụ thể phụ thuộc thư viện.

Ví dụ:

| Vị trí | Luồng A: tên | Luồng B: điểm | Kết quả zip |
| ---: | --- | ---: | --- |
| 1 | An | 8 | (An, 8) |
| 2 | Bình | 9 | (Bình, 9) |
| 3 | Chi | 7 | (Chi, 7) |
| 4 | Dũng | — | Không có cặp |

Với `A` có 4 phần tử và `B` có 3 phần tử, output có 3 cặp. Giá trị Dũng không có phần tử điểm tương ứng nên không được ghép.

~~~mermaid
flowchart LR
    A["A: An, Bình, Chi, Dũng"] --> Z["zip theo vị trí"]
    B["B: 8, 9, 7"] --> Z
    Z --> O["(An,8), (Bình,9), (Chi,7)"]
~~~

### 2.2. Zip nhiều hơn hai nguồn

Với `r` nguồn hữu hạn, zip chỉ tạo một bộ kết quả khi tất cả nguồn đều có phần tử ở vị trí tiếp theo:

\[
\operatorname{zip}(S_1,\ldots,S_r)
\]

Số bộ kết quả tối đa là:

\[
k=\min(|S_1|,\ldots,|S_r|)
\]

Ví dụ ghép ba luồng `productId`, `quantity` và `unitPrice`:

~~~text
productId:  [P-01, P-02, P-03]
quantity:   [2,    1,    4   ]
unitPrice:  [5.00, 8.00, 3.50]

zip → [(P-01, 2, 5.00),
       (P-02, 1, 8.00),
       (P-03, 4, 3.50)]
~~~

Kết quả có thể được map tiếp thành dòng đơn hàng. Tuy nhiên, ghép theo vị trí chỉ đúng khi ba nguồn đã được tạo theo **cùng quy tắc thứ tự và cùng ý nghĩa vị trí**.

### 2.3. Vị trí không phải thời điểm đến

Hai nguồn bất đồng bộ có thể phát phần tử tại các thời điểm khác nhau:

~~~text
Thời gian      Source A          Source B          Zip output
t1             A1                —                 —
t2             A2                B1                (A1, B1)
t3             —                 B2                (A2, B2)
t4             A3                B3                (A3, B3)
~~~

Khi B1 tới ở t2, zip có thể ghép B1 với A1 đã được giữ lại từ t1. Nó không ghép A2 với B1 chỉ vì hai phần tử có thời điểm đến gần nhau.

**Quy tắc cốt lõi:** zip ghép theo thứ tự phần tử của từng nguồn; thời điểm phát chỉ ảnh hưởng khi nào cặp có thể được tạo, không quyết định cặp nào tương ứng.

~~~mermaid
sequenceDiagram
    participant A as Source A
    participant B as Source B
    participant Z as zip
    A->>Z: A1
    A->>Z: A2
    Note over Z: Giữ A1, A2 trong hàng đợi
    B->>Z: B1
    Z-->>Z: Ghép A1 với B1
    B->>Z: B2
    Z-->>Z: Ghép A2 với B2
~~~

## 3. Ví dụ thực tế: ghép dữ liệu cảm biến

Một hệ thống có hai nguồn phát cùng số đo theo thứ tự lấy mẫu:

- Luồng nhiệt độ: `T1, T2, T3`.
- Luồng độ ẩm: `H1, H2, H3`.

Mỗi cặp tạo một bản ghi môi trường:

~~~mermaid
flowchart LR
    T["Temperature stream"] --> Z["zip"]
    H["Humidity stream"] --> Z
    Z --> M["map: tạo EnvironmentReading"]
    M --> S["Sink"]
~~~

Nếu hai nguồn được bảo đảm cùng thứ tự lấy mẫu, `zip` tạo:

| Vị trí | Nhiệt độ | Độ ẩm | Bản ghi |
| ---: | ---: | ---: | --- |
| 1 | 28.5°C | 70% | (28.5, 70) |
| 2 | 29.0°C | 68% | (29.0, 68) |
| 3 | 29.2°C | 67% | (29.2, 67) |

Nếu cảm biến độ ẩm bỏ lỡ mẫu thứ hai nhưng luồng chỉ phát các giá trị còn lại `[70, 67]`, zip sẽ tạo:

~~~text
(T1, 70)
(T2, 67)
~~~

Cặp thứ hai sai về mặt nghiệp vụ nếu `67` vốn là độ ẩm tại lần lấy mẫu thứ ba. Zip không thể tự nhận biết dữ liệu bị thiếu; nó chỉ ghép vị trí thứ hai của hai nguồn.

Để ghép chính xác, hệ thống có thể cần **sequence number**, timestamp hoặc sample ID. Nếu các nguồn có thể mất mẫu độc lập, ghép theo ID/thời gian bằng một phép join có quy tắc rõ ràng thường phù hợp hơn zip thuần túy.

## 4. Điều gì xảy ra khi nguồn phát lệch nhau?

### 4.1. Một nguồn hoàn tất sớm

Giả sử:

~~~text
A = [A1, A2, A3, A4]
B = [B1, B2]
~~~

Zip tạo `(A1,B1)` và `(A2,B2)`. Khi B hoàn tất, không còn phần tử B để tạo cặp tiếp theo. Trong các API zip phổ biến, output hoàn tất và phần dư A không được ghép.

Đối với nguồn vô hạn hoặc stream không biết trước thời điểm kết thúc, việc hoàn tất của một nguồn có thể khiến zip kết thúc sớm theo ngữ nghĩa của thư viện. Cần kiểm tra hợp đồng cụ thể, đặc biệt với các publisher có khả năng không phát giá trị nào.

### 4.2. Một nguồn chưa phát phần tử

Nếu A đã phát `A1` nhưng B chưa phát `B1`, zip chưa thể phát output. A1 phải được giữ lại cho tới khi có phần tử tương ứng từ B hoặc luồng kết thúc/hủy.

Nếu B không bao giờ phát và cũng không hoàn tất, cặp đầu tiên có thể phải chờ vô thời hạn. Đây là vấn đề về tiến triển, timeout và tài nguyên, không phải lỗi ghép vị trí.

### 4.3. Một nguồn phát nhanh hơn

~~~text
A phát: A1, A2, A3, A4, A5, ...
B phát: B1 -------- B2 -------- B3 ...

Zip:
       (A1, B1)
       (A2, B2)
       (A3, B3)
~~~

Các giá trị A đến trước có thể được giữ trong queue cho đến khi B bắt kịp. Trong một implementation streaming, queue/prefetch và demand quyết định lượng dữ liệu đang chờ. Nếu tốc độ hai nguồn chênh lệch lâu dài, buffer có thể tăng, độ trễ cao hoặc một nguồn bị điều tiết.

### 4.4. Nhiều nguồn và điều kiện kết thúc

Với ba nguồn A, B, C, một output chỉ có thể tạo khi cả ba đều có phần tử. Nếu C kết thúc sau hai phần tử, các phần tử A/B ở vị trí thứ ba trở đi không thể tạo tuple hoàn chỉnh.

| Tình trạng nguồn | Hành vi logic của zip |
| --- | --- |
| Mọi nguồn đều có phần tử kế tiếp | Lấy một phần tử từ mỗi nguồn và tạo tuple |
| Một nguồn tạm thời chưa có phần tử | Chờ nguồn đó, giữ các phần tử tương ứng đã nhận |
| Một nguồn hoàn tất và không thể cung cấp phần tử tiếp theo | Không thể tạo thêm tuple; zip thường hoàn tất |
| Một nguồn báo lỗi | Zip thường truyền lỗi và hủy/không tiếp tục các nguồn còn lại; chi tiết tùy framework |
| Downstream hủy | Zip dừng theo giao thức hủy và giải phóng tài nguyên theo implementation |

## 5. Phân biệt zip với các phép kết hợp luồng khác

| Phép toán | Quy tắc kết hợp | Ví dụ sử dụng |
| --- | --- | --- |
| **`zip`** | Ghép phần tử thứ `i` của mỗi nguồn | Tên học viên + điểm theo cùng thứ tự |
| **`merge`** | Chuyển tiếp phần tử từ các nguồn khi chúng phát | Hợp nhất log từ nhiều dịch vụ |
| **`concat`** | Tiêu thụ lần lượt từng nguồn | Đọc file A xong rồi file B |
| **`combineLatest`** | Khi một nguồn phát, kết hợp với giá trị mới nhất của các nguồn còn lại sau khi chúng đã có giá trị | Dashboard hiển thị nhiệt độ và độ ẩm mới nhất |
| **`join`** | Ghép theo khóa, điều kiện hoặc khoảng thời gian | Đơn hàng với thông tin khách hàng theo customerId |
| **`reduce`/`aggregate`** | Gộp nhiều phần tử thành trạng thái/kết quả | Tính tổng doanh thu |

### 5.1. Zip và merge

Với:

~~~text
A = [A1, A2]
B = [B1, B2]
~~~

Zip tạo:

~~~text
[(A1, B1), (A2, B2)]
~~~

Merge chuyển tiếp các phần tử của cả hai nguồn, ví dụ:

~~~text
A1, B1, A2, B2
~~~

Thứ tự merge thực tế phụ thuộc thời điểm phát và scheduler. Merge **không tạo cặp** và không yêu cầu hai nguồn có số lượng phần tử bằng nhau.

### 5.2. Zip và combineLatest

Giả sử hai nguồn nhiệt độ và độ ẩm phát:

~~~text
Temperature: T1 -------- T2 -------------
Humidity:    ----- H1 ---------- H2 ------
~~~

Zip tạo cặp theo thứ tự:

~~~text
(T1, H1), (T2, H2)
~~~

CombineLatest thường tạo kết quả mỗi khi một nguồn phát sau khi cả hai nguồn đã có ít nhất một giá trị:

~~~text
(T1, H1)
(T2, H1)
(T2, H2)
~~~

Vì thế, combineLatest phù hợp khi muốn hiển thị **trạng thái mới nhất**, còn zip phù hợp khi muốn ghép **các mẫu tương ứng theo thứ tự**.

### 5.3. Zip và join theo khóa

Nếu dữ liệu có ID:

~~~text
A = [(id=1, name=An), (id=2, name=Bình)]
B = [(id=2, score=9), (id=1, score=8)]
~~~

Zip tạo:

~~~text
[(An, 9), (Bình, 8)]  // Sai ghép nếu hai vị trí không cùng ID
~~~

Join theo khóa tạo:

~~~text
[(An, 8), (Bình, 9)]  // Đúng theo ID
~~~

Đây là khác biệt rất quan trọng: **zip không kiểm tra khóa tương ứng**. Nếu hai luồng được sắp xếp độc lập hoặc có thể mất bản ghi, join theo key là cách diễn đạt đúng hơn.

## 6. Java 17: ghép danh sách theo vị trí

Java 17 không cung cấp sẵn một phương thức `Stream.zip` trong Java SE. Với hai danh sách hữu hạn, có thể ghép theo chỉ số bằng vòng lặp hoặc `IntStream`. Cần quyết định rõ chính sách khi hai danh sách khác độ dài.

### 6.1. Ghép đến độ dài ngắn hơn

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;

public class ZipLists {
    record Student(String name) {}
    record Score(int value) {}
    record Result(String name, int score) {}

    static List<Result> zipToShortest(
            List<Student> students,
            List<Score> scores) {
        int size = Math.min(students.size(), scores.size());

        return IntStream.range(0, size)
            .mapToObj(i -> new Result(
                students.get(i).name(),
                scores.get(i).value()
            ))
            .toList();
    }

    public static void main(String[] args) {
        List<Student> students = List.of(
            new Student("An"),
            new Student("Bình"),
            new Student("Chi")
        );
        List<Score> scores = List.of(
            new Score(8),
            new Score(9)
        );

        System.out.println(zipToShortest(students, scores));
        // [Result[name=An, score=8], Result[name=Bình, score=9]]
    }
}
~~~

Cách này có ngữ nghĩa **truncate-to-shortest**: phần dư của danh sách dài hơn không xuất hiện trong kết quả.

### 6.2. Bắt buộc hai danh sách bằng độ dài

Nếu mỗi học viên phải có đúng một điểm, âm thầm bỏ phần dư có thể che giấu lỗi dữ liệu. Khi đó nên kiểm tra:

~~~java
static <A, B> void requireSameSize(List<A> left, List<B> right) {
    if (left.size() != right.size()) {
        throw new IllegalArgumentException(
            "Cannot zip lists with different sizes"
        );
    }
}
~~~

Sau khi xác nhận bằng nhau, có thể dùng `IntStream.range(0, left.size())` để tạo tuple. Chọn chính sách theo yêu cầu nghiệp vụ:

- **Shortest:** chấp nhận chỉ tạo cặp đến khi nguồn ngắn nhất hết.
- **Strict:** báo lỗi nếu số lượng không bằng nhau.
- **Pad/default:** bổ sung giá trị mặc định hoặc kiểu biểu diễn thiếu, nếu nghiệp vụ cho phép.
- **Keyed join:** nếu cần ghép theo ID, không dùng vị trí.

### 6.3. Ghép không đồng nghĩa với ghép hai Stream bất kỳ

Hai `Stream` Java có thể là lazy, có thể không có kích thước đã biết, và có thể có đặc tính song song khác nhau. Không nên gọi `stream1.count()` rồi tạo lại nguồn nếu stream chỉ dùng một lần hoặc có side effect. Ví dụ ghép danh sách ở trên dựa trên `List` có chỉ số ổn định; nó không phải implementation tổng quát cho mọi `Stream`.

## 7. `CompletableFuture`: zip của hai kết quả đơn

`CompletableFuture<T>` đại diện cho một kết quả hoàn tất, không phải chuỗi nhiều phần tử. Khi có hai future độc lập và cần kết hợp cả hai kết quả, `thenCombine` có vai trò tương tự **zip một lần**:

~~~mermaid
flowchart LR
    A["Future<A>"] --> C["thenCombine"]
    B["Future<B>"] --> C
    C --> O["Future<C>"]
~~~

Ví dụ:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class CombineTwoFutures {
    record Profile(String name) {}
    record Score(int value) {}
    record Summary(String name, int score) {}

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Profile> profile =
                CompletableFuture.supplyAsync(
                    () -> new Profile("An"), executor
                );

            CompletableFuture<Score> score =
                CompletableFuture.supplyAsync(
                    () -> new Score(9), executor
                );

            CompletableFuture<Summary> summary = profile.thenCombine(
                score,
                (p, s) -> new Summary(p.name(), s.value())
            );

            System.out.println(summary.join());
            // Summary[name=An, score=9]
        } finally {
            executor.shutdown();
        }
    }
}
~~~

`thenCombine` đợi cả hai future hoàn tất thành công rồi áp dụng hàm kết hợp. Nếu một future hoàn tất bất thường, future kết hợp cũng hoàn tất bất thường và hàm kết hợp không chạy theo nhánh thành công.

**Không nhầm `thenCombine` với `allOf`:** `allOf` đợi nhiều future hoàn tất nhưng trả `CompletableFuture<Void>`, không tự thu thập các kết quả. Còn `thenCombine` ghép kết quả của hai future thành một giá trị. Đây là kết hợp hai kết quả đơn, không có khái niệm phần tử thứ `i` của một stream dài.

## 8. Reactive Streams: zip các Publisher

Các thư viện Reactive Streams như Project Reactor cung cấp toán tử zip để ghép phần tử theo thứ tự của từng Publisher. Ví dụ dùng `Flux.zip`:

~~~java
import reactor.core.publisher.Flux;

public class ReactorZipExample {
    record Student(String name) {}
    record Score(int value) {}
    record Result(String name, int score) {}

    public static void main(String[] args) {
        Flux<Student> students = Flux.just(
            new Student("An"),
            new Student("Bình"),
            new Student("Chi")
        );

        Flux<Score> scores = Flux.just(
            new Score(8),
            new Score(9)
        );

        Flux<Result> results = Flux.zip(
            students,
            scores,
            (student, score) ->
                new Result(student.name(), score.value())
        );

        results.subscribe(System.out::println);
        // Result[name=An, score=8]
        // Result[name=Bình, score=9]
    }
}
~~~

Ví dụ cần dependency Reactor; `Flux` không thuộc Java SE. Với hai nguồn có độ dài 3 và 2, zip chỉ tạo hai kết quả. Nguồn hoàn tất sớm khiến không thể tạo cặp tiếp theo.

### 8.1. Zip nhiều nguồn trong Reactor

Reactor cũng hỗ trợ ghép nhiều Publisher thành tuple hoặc dùng hàm kết hợp phù hợp với số nguồn. Cần kiểm tra overload của phiên bản thư viện đang dùng. Khi có nhiều nguồn, một tuple chỉ được phát khi tất cả nguồn có giá trị tương ứng.

Một trường hợp thực tế là ghép dữ liệu cấu hình, hồ sơ và hạn mức:

~~~text
profilePublisher  ─┐
quotaPublisher    ─┼─ zip → AccountView
settingsPublisher ─┘
~~~

Nếu một nguồn không có dữ liệu, cần quyết định nghiệp vụ: không phát AccountView, cung cấp default có chủ đích, hoặc chuyển sang nhánh lỗi. Không tự ý dùng giá trị mặc định có thể làm dữ liệu trông hợp lệ nhưng sai.

### 8.2. Java Flow không có sẵn operator zip

Java SE có `java.util.concurrent.Flow` với `Publisher`, `Subscriber`, `Subscription` và `Processor`. API này định nghĩa giao thức Reactive Streams ở mức nền tảng nhưng **không cung cấp sẵn `Publisher.zip`**. Muốn zip, cần tự triển khai một Processor điều phối hàng đợi của từng nguồn và demand, hoặc dùng thư viện có operator đã được kiểm thử.

Không nên viết một bộ zip tự chế nếu không xử lý đầy đủ: backpressure, queue, lỗi, hủy, kết thúc, thread-safety và giải phóng tài nguyên.

## 9. Backpressure và bộ đệm của zip

### 9.1. Vì sao zip cần buffer?

Giả sử A phát nhanh hơn B:

~~~text
A: A1 A2 A3 A4 A5 A6 ...
B:             B1       B2 ...
~~~

Khi A1 tới trước, zip chưa thể tạo tuple vì thiếu B1. Nó cần giữ A1. Nếu A2, A3 tiếp tục đến, các phần tử đó cũng phải được giữ đúng thứ tự để ghép với B2, B3.

Vì vậy, zip là điểm **ghép đồng bộ về số lượng phần tử**, dù các nguồn có thể phát bất đồng bộ. Một nguồn chậm có thể làm các phần tử từ nguồn nhanh phải chờ.

### 9.2. Backpressure điều tiết lượng dữ liệu đang chờ

Reactive Streams có giao thức demand qua `Subscription.request(n)`. Zip có thể phối hợp nhu cầu downstream với các nguồn, và implementation có thể dùng prefetch/queue để lấy trước một lượng phần tử. Chi tiết phụ thuộc thư viện.

Các điểm cần quan sát:

- Số phần tử đang chờ ở queue của từng nguồn.
- Tốc độ phát và tốc độ ghép thành tuple.
- Prefetch và dung lượng buffer.
- Độ trễ của nguồn chậm nhất.
- Số yêu cầu downstream còn demand.
- Hành vi khi một nguồn bị nghẽn hoặc ngừng phát.

**Backpressure không tự sửa sai lệch ngữ nghĩa.** Nếu nguồn A bỏ mất record thứ hai, zip vẫn có thể ghép A3 với B2. Backpressure chỉ điều tiết tốc độ/nhu cầu; nó không nhận biết record nào đáng lẽ phải đi cùng nhau.

### 9.3. Chọn timeout và xử lý nguồn chậm

Nếu nghiệp vụ yêu cầu mọi cặp phải có trong một khoảng thời gian, cần thiết kế timeout hoặc chính sách dữ liệu thiếu. Có thể:

- Phát lỗi khi một nguồn không cung cấp phần tử trong hạn.
- Bổ sung giá trị mặc định nếu điều đó có ý nghĩa nghiệp vụ.
- Chuyển phần tử không ghép được sang nhánh xử lý riêng.
- Dùng join theo ID/timestamp có quy tắc lateness thay cho zip.
- Giới hạn prefetch/concurrency và theo dõi queue để tránh tích tụ bộ nhớ.

Timeout của toàn stream và timeout cho từng phần tử là hai chính sách khác nhau; cần xác định timeout bắt đầu từ thời điểm nào và điều gì xảy ra với phần tử đã chờ.

## 10. Lỗi, hủy và side effect

### 10.1. Một nguồn báo lỗi

Trong các thư viện reactive phổ biến, lỗi từ một nguồn zip thường được chuyển tới downstream và có thể dẫn tới hủy các nguồn còn lại. Nhưng chính sách chi tiết như delay error, ưu tiên lỗi, xử lý lỗi từng nguồn hoặc fallback tùy API.

Nếu cần giữ kết quả từ nguồn còn lại khi một nguồn lỗi, hãy biểu diễn lỗi như một giá trị hoặc dùng nhánh fallback rõ ràng trước khi zip. Ví dụ một Publisher hồ sơ có thể phát `Result<Profile, Error>` thay vì kết thúc toàn bộ luồng ngay khi lỗi.

### 10.2. Hủy subscription

Khi downstream hủy, zip nên dừng việc nhận và ghép dữ liệu theo giao thức. Tuy nhiên, một thao tác I/O đã bắt đầu có thể không hủy được ngay. Với tài nguyên bên ngoài, cần kiểm tra khả năng cancellation và đóng kết nối/giải phóng tài nguyên của thư viện.

### 10.3. Không đặt side effect không idempotent trong phép ghép

Một phép zip có thể được subscribe lại, nguồn cold có thể thực thi lại, hoặc message có thể được replay tùy hệ thống. Nếu hàm kết hợp thực hiện thanh toán/gửi email, tác động có thể lặp khi pipeline chạy lại.

Nên giữ hàm kết hợp tập trung vào tạo giá trị kết quả, rồi chuyển tác động ra sink có idempotency key, transaction hoặc cơ chế retry được thiết kế rõ. Zip không bảo đảm exactly-once cho side effect.

## 11. Những lỗi thiết kế thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Ghép sai hồ sơ và điểm | Hai nguồn có thứ tự khác nhau | Ghép theo ID hoặc sắp xếp theo cùng quy tắc trước zip |
| Mất phần tử cuối | Một nguồn ngắn hơn | Chọn strict, shortest, pad hoặc xử lý phần dư |
| Kết quả không phát | Một nguồn không phát phần tử đầu tiên hoặc chưa hoàn tất | Kiểm tra source, timeout và trạng thái subscription |
| Buffer tăng liên tục | Một nguồn phát nhanh, nguồn khác chậm | Backpressure, prefetch giới hạn, queue metric hoặc đổi sang join |
| Output đến trễ | Zip phải chờ nguồn chậm nhất ở mỗi vị trí | Đo latency theo nguồn; xem lại yêu cầu ghép |
| Duplicate tạo tuple trùng | Nguồn replay hoặc gửi lại record | Dedup theo event ID trước hoặc sau zip theo ngữ nghĩa |
| Sai dữ liệu do timestamp lệch | Tưởng zip ghép theo thời gian | Dùng time-window join hoặc quy tắc ghép timestamp |
| Pipeline lỗi toàn bộ | Một source báo lỗi | Xác định fail-fast, fallback, side output hoặc delay-error |
| Gọi API nhiều lần ngoài dự kiến | Subscribe/retry làm nguồn hoặc hàm ghép chạy lại | Tách side effect và dùng idempotency |

## 12. Bài tập thực hành

Một hệ thống quản lý học viên có hai luồng:

~~~text
students = [An, Bình, Chi, Dũng]
scores   = [8, 9, 7]
~~~

Yêu cầu:

1. Viết kết quả `zip(students, scores)` và xác định phần tử không có cặp.
2. Nếu nghiệp vụ yêu cầu mỗi học viên phải có điểm, chọn chính sách nào: shortest, strict, pad hay keyed join? Giải thích.
3. Nếu scores đến theo thứ tự `[Chi:7, An:8, Bình:9]`, vì sao zip theo vị trí tạo kết quả sai?
4. Với hai Publisher bất đồng bộ, A phát nhanh 1.000 phần tử/giây và B phát 10 phần tử/giây, giải thích tác động lên queue và độ trễ.
5. Nếu B hoàn tất sau hai phần tử, zip có thể phát bao nhiêu cặp? Điều gì xảy ra với phần dư của A?
6. Viết Java 17 dùng `IntStream.range` để zip hai danh sách đến độ dài ngắn hơn.
7. Dùng `CompletableFuture.thenCombine` để kết hợp một `Profile` và một `Score`. Giải thích vì sao đây chỉ là ghép hai kết quả đơn, không phải zip stream.
8. Đề xuất cách ghép dữ liệu nhiệt độ và độ ẩm khi mỗi cảm biến có thể mất mẫu hoặc phát lại mẫu.

### Gợi ý đối chiếu

- Với ví dụ ban đầu, kết quả là `[(An,8), (Bình,9), (Chi,7)]`; Dũng không có điểm tương ứng.
- Nếu yêu cầu đủ điểm cho mọi học viên, **strict** thường phù hợp để phát hiện lỗi số lượng; nếu dữ liệu đến độc lập hoặc thứ tự khác nhau, cần **keyed join** theo mã học viên.
- Nếu scores được sắp xếp khác thứ tự, zip vẫn ghép vị trí 1 với vị trí 1, không tự dò tên.
- A nhanh hơn B có thể khiến queue của A tích tụ; backpressure/prefetch giới hạn giúp kiểm soát lượng dữ liệu đang chờ nhưng không giải quyết thiếu mẫu.
- B chỉ có hai phần tử thì tối đa hai cặp; phần dư của A không thể tạo tuple.
- Với sensor, nên mang theo sample ID hoặc event-time và dùng join theo khóa/cửa sổ nếu cần đồng bộ dữ liệu thực.
- `thenCombine` chờ hai future hoàn tất rồi tạo một kết quả; muốn ghép nhiều phần tử theo vị trí phải dùng abstraction stream.

## 13. Ghi nhớ

- **`zip` ghép phần tử thứ `i` của mỗi nguồn**, không ghép theo thời điểm đến, giá trị hay khóa.
- Với các nguồn hữu hạn, zip thông dụng tạo tối đa số cặp bằng **độ dài ngắn nhất**; nguồn kết thúc sớm khiến không thể tạo thêm tuple.
- **`merge`** hợp nhất phần tử, **`concat`** nối lần lượt, **`combineLatest`** dùng giá trị mới nhất và **`join`** ghép theo điều kiện/khóa.
- Khi nguồn phát lệch tốc độ, zip cần giữ phần tử chờ; cần quan sát queue, prefetch, latency và backpressure.
- `CompletableFuture.thenCombine` ghép hai kết quả đơn; Reactive Streams library cung cấp zip cho các Publisher; Java `Flow` không có operator zip dựng sẵn.
- Nếu thứ tự/độ dài không đáng tin, hãy ghép theo ID hoặc timestamp với chính sách rõ ràng, thay vì giả định zip có thể tự sửa dữ liệu.

Khi chọn `zip`, hãy xác nhận **các nguồn có cùng quy tắc thứ tự và cùng ý nghĩa vị trí hay không**. Nếu không, cần một phép join theo khóa/thời gian hoặc cơ chế đồng bộ dữ liệu phù hợp để tránh ghép nhầm.
