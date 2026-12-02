# Phân biệt xử lý một lượt với cần đọc lại dữ liệu

Trong pipeline **DATA_PROCESSING**, hai giải pháp có thể tạo ra **cùng một kết quả** nhưng dùng lượng bộ nhớ, I/O, CPU và thời gian rất khác nhau. Ví dụ, để tính tổng doanh thu, chương trình có thể vừa đọc từng giao dịch vừa cộng tiền. Ngược lại, để chuẩn hóa **từng** giao dịch theo trung bình của **toàn bộ** tập dữ liệu, chương trình phải biết trung bình cuối cùng trước khi xuất kết quả chính xác: hoặc lưu các giao dịch, hoặc đọc lại nguồn, hoặc chọn một giao thức phát kết quả có thể cập nhật.

Sự khác nhau đó là trọng tâm của bài **“Phân biệt xử lý một lượt với cần đọc lại dữ liệu”** trong chương **Thuật toán và tài nguyên**. Nó ảnh hưởng trực tiếp đến cách sử dụng Java Collections và Stream API, thiết kế batch/streaming/phân tán, giới hạn bộ nhớ, checkpoint, cửa sổ thời gian, backpressure, lỗi và khả năng kiểm chứng kết quả.

Bài học sẽ phân biệt **số lượt quét dữ liệu** (*passes*), **số giai đoạn của pipeline** (*stages*), **lượng trạng thái giữ lại** (*state*) và **khả năng đọc lại nguồn** (*replayability*). Đây là các khía cạnh liên quan nhưng không thể dùng thay cho nhau.

## 1. Một lượt và nhiều lượt: định nghĩa chính xác

Một **lượt đọc/quét** (*pass*) là quá trình đi qua các phần tử của một tập dữ liệu hoặc nguồn theo phạm vi xác định. Trong một thuật toán **one-pass**, mỗi phần tử thường chỉ cần được quan sát một lần để xây dựng trạng thái hoặc kết quả mong muốn.

~~~text
One-pass:

Nguồn:       e1 ─ e2 ─ e3 ─ e4 ─ e5 ─ ... ─ eN
              │    │    │    │    │          │
              v    v    v    v    v          v
          cập nhật accumulator / trạng thái
                          │
                          v
                     Kết quả cuối
~~~

Một thuật toán **two-pass** có thể đọc dữ liệu lần thứ nhất để tính thống kê hoặc xây dựng metadata, rồi đọc lần thứ hai để áp dụng thống kê đó:

~~~text
Two-pass:

Lượt 1:   e1 → e2 → ... → eN  →  Tính global mean = μ
                                           │
Lượt 2:   e1 → e2 → ... → eN  ─────────────┘
             │    │         │
             v    v         v
          Xuất (x - μ) cho mỗi giá trị x
~~~

Một thuật toán **multi-pass** có thể cần nhiều lượt hơn hai, ví dụ một phương pháp lặp đến hội tụ, quét nhiều vòng trên tập dữ liệu lớn hoặc thực hiện external sorting trên dữ liệu nằm trên đĩa.

Tuy nhiên, số lượt quét **không** tự quyết định lượng bộ nhớ:

- Một thuật toán **one-pass** có thể lưu **toàn bộ N phần tử** vào List/Map: vẫn là một lượt đọc nguồn nhưng bộ nhớ là O(N).
- Một thuật toán **two-pass** có thể chỉ giữ vài giá trị thống kê: bộ nhớ làm việc O(1) nhưng I/O nguồn tăng gấp đôi.
- Một thuật toán **one-pass** có thể kết hợp với state theo khóa, khiến bộ nhớ tăng theo **số khóa duy nhất**, số cửa sổ hoặc dữ liệu chưa ghép.
- Một pipeline có 5 phép `map/filter` liên tiếp không nhất thiết quét nguồn 5 lần; Java Stream API có thể thực hiện nhiều bước trong **một lần duyệt**.

### Bảng phân biệt nhanh

| Tiêu chí | Xử lý một lượt | Cần đọc lại hoặc nhiều lượt |
|---|---|---|
| Nguồn được đọc | Thường một lượt trên phạm vi xác định | Hai hoặc nhiều lượt, hoặc dữ liệu đã được lưu để duyệt lại |
| Trạng thái | Có thể O(1), O(K), O(số khóa), thậm chí O(N) | Tùy thuật toán; có thể rất nhỏ |
| Thời gian | Thường phù hợp dữ liệu đến liên tục | Có thêm I/O/CPU và có thể trì hoãn đầu ra |
| Nguồn không phát lại được | Thuận lợi hơn nếu state đủ | Phải lưu trung gian hoặc đổi thuật toán |
| Snapshot nhất quán | Không nhất thiết cần scan lại | Rất quan trọng nếu lần 2 phải phản ánh **cùng tập dữ liệu** |
| Ví dụ | Đếm, tổng, min/max, running average, top-K giới hạn | Xuất từng bản ghi sau khi biết thống kê toàn tập mà không giữ bản ghi; nhiều thuật toán lặp; external sort |

**Điểm cốt lõi:** lựa chọn “một lượt hay đọc lại” phải xuất phát từ **yêu cầu kết quả** và **ngân sách tài nguyên**, không phải từ việc có dùng `Stream` hay không.

## 2. Đừng nhầm “nhiều bước xử lý” với “nhiều lượt đọc nguồn”

Trong Java Stream API:

~~~java
long answer = orders.stream()
        .filter(order -> order.isPaid())
        .flatMap(order -> order.lines().stream())
        .filter(line -> line.quantity() > 0)
        .mapToLong(line -> line.quantity())
        .sum();
~~~

Đoạn mã là **minh họa cấu trúc**: kiểu `orders`, `Order` và `Line` được giả định đã khai báo. Pipeline có các bước lọc, trải phẳng, lọc tiếp, ánh xạ và tổng hợp. Với stream tuần tự và nguồn hữu hạn, mỗi phần tử nguồn có thể đi qua chuỗi xử lý này theo một traversal duy nhất; `flatMap` tạo thêm phần tử con, nhưng không buộc đọc lại từng Order.

Ngược lại:

~~~java
long count = orders.stream().count();
long total = orders.stream()
        .mapToLong(Order::amountCents)
        .sum();
~~~

Đoạn này **tạo hai stream mới từ cùng Collection**, có thể duyệt Collection hai lần. Kiểu `Order` ở ví dụ cần có phương thức `amountCents()`; đây cũng là mã minh họa API. Lưu ý riêng: trên một số nguồn và đặc tính `SIZED`, `count()` có thể được tối ưu để lấy kích thước mà không cần duyệt từng phần tử; vì vậy **đừng suy ra số lần đọc vật lý từ số terminal operation** nếu chưa hiểu nguồn và tối ưu của thư viện.

Một pipeline phân tán có ba stage (parse → groupByKey → aggregate) cũng **không đồng nghĩa** đã đọc lại nguồn ba lần. Các stage có thể được thực thi liên tục, shuffle hoặc lấy dữ liệu từ các bản trung gian. Chỉ khi thuật toán hoặc engine phải **quét lại dữ liệu đã lưu**, đó mới là một lượt đọc lại theo nghĩa vật lý phù hợp.

### Bốn trục đánh giá độc lập

1. **Source passes**: nguồn gốc được đọc mấy lần?
2. **Data traversals**: dữ liệu đã lưu trong bộ nhớ/đĩa được duyệt mấy lần?
3. **State size**: bao nhiêu phần tử/khóa/window đang được giữ?
4. **Output semantics**: kết quả tạm thời có được phép sửa, hay đầu ra phải đúng ngay khi phát?

Việc phân biệt bốn trục giúp chọn kiến trúc chính xác hơn cách nói chung chung “dùng stream nên chỉ một lượt”.

## 3. Những phép tính phù hợp với xử lý một lượt

Các phép tổng hợp có thể cập nhật từ **trạng thái hiện tại và phần tử mới** thường phù hợp với xử lý một lượt.

| Yêu cầu | Trạng thái cần giữ (điển hình) | Một lượt được không? | Ghi chú |
|---|---|---|---|
| `count` | Bộ đếm | Có | Kiểm tra tràn bộ đếm trong dữ liệu cực lớn |
| `sum` | Tổng tích lũy | Có | Dùng kiểu số và chính sách overflow phù hợp |
| `min/max` | Giá trị cực trị và cờ đã có phần tử | Có | Không công bố sentinel nếu tập rỗng |
| Trung bình của các giá trị hợp lệ | Tổng và số lượng, hoặc running mean | Có | Trên tập rỗng average không xác định |
| Phương sai của các giá trị số | `count,mean,M2` với Welford | Có | Có sai số số thực cần kiểm soát |
| Histogram có số ô cố định | Mỗi bucket một bộ đếm | Có | Bộ nhớ O(số bucket) |
| Top-K lớn nhất/nhỏ nhất | Heap gồm tối đa K phần tử | Có | Bộ nhớ O(K), không cần sort toàn tập |
| Đếm distinct chính xác | Set các khóa đã gặp | Có | Bộ nhớ O(số khóa khác nhau) |
| Đếm distinct gần đúng | Cấu trúc sketch phù hợp | Có | Có sai số được công bố |
| Lọc/ánh xạ từng phần tử | Không cần giữ phần tử khác | Có | Trừ khi predicate phụ thuộc thống kê toàn cục |
| Tổng hợp theo key | Map key → accumulator | Có | Bộ nhớ theo số nhóm/cửa sổ |
| Join streaming theo key và khoảng | State phía đối tác hoặc hai phía | Có thể | Bộ nhớ, thứ tự đến và watermark là yếu tố chính |

Đặc tính quan trọng là **có thể cập nhật trạng thái khi bản ghi đến**, không phải nhất thiết phải tạo một số kết quả ngay lập tức. Chẳng hạn tính tổng tiền một lượt có thể chờ đến cuối batch mới xuất tổng, dù không cần đọc lại dữ liệu.

### Một lượt không có nghĩa là O(1) bộ nhớ

Nếu có 10 triệu khóa nhóm và mỗi khóa giữ một accumulator nhỏ, tổng state vẫn có thể chiếm lượng RAM lớn. Nếu cần nhận diện trùng lặp chính xác của 100 triệu ID trong một phạm vi rộng, một `HashSet` dùng bộ nhớ tăng theo số ID đã thấy. Do đó, “xử lý từng bản ghi một lần” không phải bằng chứng rằng pipeline đáp ứng ngân sách bộ nhớ.

## 4. Java 17: một lượt để tính trung bình và phương sai

Một kỹ thuật hữu ích là **thuật toán Welford**, cho phép cập nhật trung bình và phương sai khi từng giá trị đi qua, không cần giữ toàn bộ danh sách hay quét lại nguồn.

Đặt:

- `n` là số giá trị hợp lệ đã xử lý.
- `mean` là trung bình chạy.
- `M2` là tổng bình phương độ lệch được cập nhật theo Welford.
- Khi thêm `x`: tính `delta = x - mean_old`, `mean_new = mean_old + delta/n_new`, rồi `M2_new = M2_old + delta × (x - mean_new)`.
- Phương sai tổng thể `variance = M2/n` khi `n > 0`; phương sai mẫu `M2/(n-1)` khi `n > 1`.

Ví dụ Java 17 độc lập, đặt trong `OnePassStatistics.java`:

~~~java
import java.util.List;
import java.util.OptionalDouble;

public final class OnePassStatistics {

    static final class Accumulator {
        private long count;
        private double mean;
        private double m2;

        void accept(double value) {
            if (!Double.isFinite(value)) {
                throw new IllegalArgumentException(
                        "Value must be a finite number");
            }

            long nextCount = Math.addExact(count, 1L);
            double delta = value - mean;
            double nextMean = mean + delta / nextCount;
            double delta2 = value - nextMean;

            m2 += delta * delta2;
            mean = nextMean;
            count = nextCount;
        }

        long count() {
            return count;
        }

        OptionalDouble mean() {
            return count == 0
                    ? OptionalDouble.empty()
                    : OptionalDouble.of(mean);
        }

        OptionalDouble populationVariance() {
            return count == 0
                    ? OptionalDouble.empty()
                    : OptionalDouble.of(m2 / count);
        }

        OptionalDouble sampleVariance() {
            return count < 2
                    ? OptionalDouble.empty()
                    : OptionalDouble.of(m2 / (count - 1));
        }
    }

    public static void main(String[] args) {
        Accumulator acc = new Accumulator();

        for (double measurement : List.of(10.0, 20.0, 30.0)) {
            acc.accept(measurement);
        }

        System.out.println("count=" + acc.count());
        System.out.println("mean=" + acc.mean().orElseThrow());
        System.out.println("population variance="
                + acc.populationVariance().orElseThrow());
        System.out.println("sample variance="
                + acc.sampleVariance().orElseThrow());
    }
}
~~~

Kết quả gần đúng (sai số hiển thị phụ thuộc biểu diễn `double`):

~~~text
count=3
mean=20.0
population variance=66.66666666666667
sample variance=100.0
~~~

**Đặc điểm tài nguyên:**

- Thời gian cập nhật cho mỗi giá trị là O(1), tổng thời gian O(N).
- Trạng thái chỉ có ba biến số, nên bộ nhớ làm việc O(1) đối với kiểu `double` và `long` có kích thước cố định.
- Không cần giữ List trong thuật toán; List ở `main` chỉ là dữ liệu mẫu nhỏ.
- Trên tập rỗng, `mean/variance` trả `OptionalDouble.empty()` thay vì số 0 không có ý nghĩa.
- Ví dụ từ chối `NaN` và vô hạn; với dữ liệu sản xuất cần thêm chính sách xử lý giá trị thiếu, outlier và lỗi parse.
- `m2` vẫn có thể chịu sai số hoặc overflow số thực với giá trị cực lớn; “một lượt” không có nghĩa “chính xác vô hạn”.

Nếu chạy **song song**, không được để nhiều thread gọi `accept` trên cùng `Accumulator` mutable mà không đồng bộ. Cần các accumulator cục bộ và công thức ghép Welford đúng; chỉ cộng trực tiếp hai giá trị `mean` là **sai**.

## 5. Có thể ghép kết quả một lượt từ nhiều partition

Giả sử một pipeline phân tán đọc ba partition:

~~~text
Partition A: [10, 20]       → count=2, sum=30
Partition B: [30]           → count=1, sum=30
Partition C: []             → count=0, sum=0
                                        |
                                        v
Kết hợp: count=3, sum=60, average=20
~~~

Chỉ cần mỗi worker đọc partition của mình **một lần**, sau đó ghép các accumulator. Nếu muốn tính average, phải ghép **sum và count**, không lấy trung bình không trọng số giữa các average cục bộ.

~~~text
globalSum   = sum(partialSum)
globalCount = sum(partialCount)
globalAvg   = globalSum / globalCount
~~~

với điều kiện `globalCount > 0`. Với Welford, có thể ghép hai trạng thái bằng công thức kết hợp theo count, mean và M2; không được tùy tiện cộng hai M2 mà bỏ qua chênh lệch giữa hai mean.

### Vì sao phép toán kết hợp được lại quan trọng?

Một phép tổng hợp có thể ghép các accumulator giúp:

- giảm lượng dữ liệu phải shuffle;
- tính song song trên nhiều worker;
- tránh gửi mọi bản ghi thô tới một máy;
- cho phép worker xử lý local state theo một lượt;
- giảm chi phí tái xử lý khi có checkpoint phù hợp.

Tuy nhiên, với `double`, phép cộng không có tính kết hợp tuyệt đối do làm tròn; thay thứ tự ghép có thể làm khác vài chữ số cuối. Với số tiền, cần kiểu số và quy tắc chính xác thích hợp, chẳng hạn `BigDecimal` hoặc số nguyên ở đơn vị tiền nhỏ nhất có kiểm tra tràn.

## 6. Java Stream là một đối tượng tiêu thụ một lần

Một điểm dễ nhầm trong Java là **`Stream<T>` không phải một Collection có thể duyệt lại nhiều lần**.

~~~java
import java.util.stream.Stream;

Stream<Integer> stream = Stream.of(10, 20, 30);

long count = stream.count();  // Terminal operation tiêu thụ stream.

// Không hợp lệ: cố sử dụng lại stream đã tiêu thụ.
// int total = stream.mapToInt(Integer::intValue).sum();
// Có thể ném IllegalStateException.
~~~

Sau terminal operation, phải tạo **stream mới từ một nguồn có thể truy cập lại**, hoặc gộp các thống kê vào một lần duyệt.

~~~java
import java.util.List;

List<Integer> values = List.of(10, 20, 30);

long count = values.stream().count();
int total = values.stream().mapToInt(Integer::intValue).sum();
~~~

Hai lời gọi `values.stream()` tạo hai stream khác nhau. Ở đây nguồn là `List` có thể duyệt lại; ví dụ nhằm giải thích sự khác biệt giữa **đối tượng Stream một lần dùng** và **nguồn Collection có thể được duyệt nhiều lần**.

### Dùng một terminal collector để tính nhiều thống kê

~~~java
import java.util.IntSummaryStatistics;
import java.util.List;

List<Integer> values = List.of(10, 20, 30);

IntSummaryStatistics stats = values.stream()
        .mapToInt(Integer::intValue)
        .summaryStatistics();

System.out.println(stats.getCount());   // 3
System.out.println(stats.getSum());     // 60
System.out.println(stats.getAverage()); // 20.0
System.out.println(stats.getMin());     // 10
System.out.println(stats.getMax());     // 30
~~~

Đây là **một lượt duyệt logic** để thu `count/sum/avg/min/max`. Nhưng cần biết `IntSummaryStatistics` trên tập rỗng có min/max là sentinel kỹ thuật và average là `0.0`; phải kiểm tra `count>0` trước khi công bố average/min/max nghiệp vụ.

**Đừng tạo nhiều terminal operation chỉ vì API có các phương thức riêng biệt**, nếu tất cả có thể lấy từ cùng accumulator mà vẫn giữ đúng ngữ nghĩa.

## 7. Khi nào yêu cầu đầu ra buộc phải giữ hoặc đọc lại dữ liệu?

Có những bài toán mà **thông tin cuối cùng của cả tập dữ liệu** ảnh hưởng tới đầu ra của **từng bản ghi**. Ví dụ:

> Với N điểm đo, hãy xuất `centeredValue = value - globalMean` cho **mỗi** điểm, theo đúng global mean của toàn bộ tập dữ liệu.

Nếu chưa đọc những điểm về sau, không biết trung bình cuối cùng. Do đó, không thể vừa đọc phần tử đầu tiên vừa phát **giá trị đã trừ global mean cuối cùng** một cách chính xác nếu không có giả định bổ sung.

Các lựa chọn:

1. **Hai lượt nguồn:** lượt 1 tính mean; lượt 2 đọc các điểm lần nữa để xuất `x-mean`.
2. **Một lượt nguồn + lưu toàn bộ điểm:** lượt 1 đọc vào List hoặc file tạm đồng thời tính mean; sau đó duyệt lại dữ liệu đã lưu.
3. **Phát kết quả tạm có khả năng sửa:** một stream phát provisional values rồi cập nhật/retract khi mean thay đổi; hợp đồng đầu ra đã khác yêu cầu “mỗi bản ghi xuất một lần và ngay lập tức”.
4. **Chấp nhận xấp xỉ/ước lượng:** dùng mean của dữ liệu lịch sử hoặc cập nhật mean chạy; kết quả sẽ không đúng với mean cuối của tập hiện tại.

**Không có thuật toán ma thuật nào tạo ngay kết quả cuối phụ thuộc dữ liệu chưa quan sát mà không giữ thông tin, không đọc lại hoặc không cho phép sửa/xấp xỉ.** Tuy nhiên, vẫn có thể chỉ đọc nguồn **một lần** nếu sẵn sàng dùng O(N) bộ nhớ/đĩa để lưu dữ liệu trung gian.

### Ví dụ minh họa

~~~text
Dữ liệu: [10, 20, 30]
Global mean = 20

Đầu ra mong muốn:
10 → -10
20 →   0
30 → +10
~~~

Nếu nhìn thấy `10` đầu tiên, ta không thể biết rằng mean cuối sẽ là 20 chỉ từ giá trị đó. Trường hợp này khác **running mean**, vì running mean sau phần tử đầu tiên là 10, sau phần tử thứ hai là 15, và sau phần tử thứ ba là 20.

## 8. Java 17: đọc file hai lượt để chuẩn hóa theo global mean

Ví dụ sau có thể đặt vào file `TwoPassCentering.java` và chạy với một tệp UTF-8 gồm mỗi dòng một số hữu hạn (cho phép dòng trống). Nó **không đọc toàn bộ file vào RAM**: lượt đầu tính thống kê, lượt sau xuất các giá trị đã trừ trung bình.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.DoubleSummaryStatistics;
import java.util.stream.Stream;

public final class TwoPassCentering {

    private static double parseValue(String line) {
        double value = Double.parseDouble(line.strip());
        if (!Double.isFinite(value)) {
            throw new IllegalArgumentException(
                    "Non-finite measurement: " + line);
        }
        return value;
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java TwoPassCentering <input-file>");
        }

        Path input = Path.of(args[0]);
        final double mean;

        // Lượt 1: tính thống kê từ toàn bộ file.
        try (Stream<String> lines =
                     Files.lines(input, StandardCharsets.UTF_8)) {

            DoubleSummaryStatistics stats = lines
                    .filter(line -> !line.isBlank())
                    .mapToDouble(TwoPassCentering::parseValue)
                    .summaryStatistics();

            if (stats.getCount() == 0) {
                throw new IllegalStateException(
                        "Cannot center an empty data set");
            }
            mean = stats.getAverage();
        }

        // Lượt 2: tạo Stream mới bằng cách mở file lại.
        try (Stream<String> lines =
                     Files.lines(input, StandardCharsets.UTF_8)) {

            lines.filter(line -> !line.isBlank())
                    .mapToDouble(TwoPassCentering::parseValue)
                    .forEachOrdered(value ->
                            System.out.println(value - mean));
        }
    }
}
~~~

Nếu file chứa:

~~~text
10
20
30
~~~

đầu ra của lượt 2 là:

~~~text
-10.0
0.0
10.0
~~~

Nhận xét kỹ thuật:

- `Files.lines(...)` gắn với tài nguyên file nên ví dụ dùng **`try-with-resources`** ở từng lượt.
- Phải gọi `Files.lines(...)` **hai lần**, không sử dụng lại stream của lượt 1.
- `DoubleSummaryStatistics.getAverage()` trả `0.0` cho tập rỗng, nên kiểm tra `getCount()==0` trước khi dùng.
- `forEachOrdered` giữ encounter order của stream có thứ tự; không bảo đảm tính nguyên tử của việc in kết quả khi chương trình bị ngắt giữa chừng.
- Lọc dòng trống ở **cả hai lượt** theo cùng quy tắc; nếu chính sách parse khác nhau, số phần tử và thống kê sẽ không tương ứng.
- Đây là minh họa xử lý dữ liệu hữu hạn bằng số `double`, không phải mẫu tính tiền chính xác.

**Giả định thiết yếu:** nội dung file **không thay đổi giữa hai lượt**. Trong hệ thống thật, nên đọc từ một snapshot bất biến, object có version/ETag đã khóa hoặc staging file được chốt. Kiểm tra riêng `lastModifiedTime`/kích thước không đủ để chứng minh hai lượt thấy cùng nội dung. Nếu nguồn thay đổi ở giữa, lượt 2 có thể xuất giá trị theo mean của **một tập khác**, tạo kết quả không còn đúng với tập dữ liệu nào.

### Nếu nguồn là HTTP API hoặc database cursor?

Một response stream HTTP, database cursor đang tiến hay consumer queue thường **không hỗ trợ tự tua lại**. Đọc thêm một lượt đòi hỏi:

- gọi lại API với snapshot/version thích hợp;
- mở cursor/truy vấn mới và có cách giữ snapshot nhất quán;
- hoặc **ghi dữ liệu vào kho tạm bền vững** trong lượt đầu rồi đọc lại kho đó.

Không được giả định mọi đối tượng `InputStream` đều hỗ trợ `mark/reset` hoặc rằng `reset` có thể tua lại một tập dữ liệu lớn. Cơ chế `markSupported()`/`reset()` của stream byte chỉ có giá trị trong giới hạn cụ thể của implementation, không thay thế thiết kế snapshot/replay.

## 9. Phân loại thuật toán theo số lượt và bộ nhớ

Một số bài toán không thể đánh giá chỉ bằng tên toán tử. Cần hiểu **điều kiện đầu ra và cách thực hiện**.

| Bài toán | Triển khai khả thi | Source passes | Trạng thái/bộ nhớ điển hình |
|---|---|---:|---|
| Đếm/tổng/min/max | Accumulator | 1 | O(1) |
| Trung bình/phương sai | Running mean/Welford | 1 | O(1) |
| Top-K trên dữ liệu hữu hạn | Heap kích thước K | 1 | O(K) |
| Distinct exact | Set khóa đã gặp | 1 | O(U) với U khóa duy nhất |
| Distinct approximate | Sketch như HyperLogLog | 1 | Có giới hạn theo cấu hình và sai số |
| Xuất tất cả bản ghi theo thứ tự tăng | In-memory sort | 1 từ nguồn, sau đó duyệt bộ nhớ | O(N) trong RAM |
| Xuất tất cả bản ghi theo thứ tự tăng khi RAM thiếu | External merge sort | Có thể 1 lượt nguồn; nhiều lượt đĩa trung gian | Bộ nhớ có giới hạn, I/O đĩa lớn |
| Xuất mỗi bản ghi sau khi biết global mean | Đọc 2 lần cùng snapshot | 2 | O(1) hoặc theo buffer |
| Cùng yêu cầu, nguồn không replay | Ghi staging file rồi đọc staging | 1 lượt nguồn + lượt staging | Tốn đĩa theo N |
| Median exact bất kỳ dữ liệu hữu hạn | Giữ dữ liệu rồi select/sort, hoặc thuật toán external | Có thể 1 lượt nguồn | Thường cần bộ nhớ/kho lưu theo N |
| Median approximate | Quantile sketch thích hợp | 1 | Bộ nhớ giới hạn theo sai số |
| Join theo key với bảng dimension nhỏ | Load dimension vào Map, quét fact | 1 lượt mỗi phía trong thiết kế này | O(kích thước dimension) |
| Join hai stream vô hạn | Keyed/windowed state với TTL | 1 lượt liên tục mỗi nguồn | Theo số bản ghi còn trong thời hạn join |
| Một thuật toán lặp đến hội tụ | Lặp qua state/dữ liệu nhiều vòng | Tùy kiến trúc | Phụ thuộc thuật toán và dữ liệu trung gian |

U là số khóa duy nhất, N là số bản ghi đầu vào, K là số kết quả muốn giữ.

**Không khẳng định rằng tính median chính xác “bắt buộc hai lượt nguồn”.** Có thể chỉ đọc nguồn một lượt rồi **giữ toàn bộ dữ liệu**, sau đó chọn phần tử trung vị. Vấn đề là không thể nói chung rằng median chính xác trên dữ liệu tùy ý chỉ cần vài biến cố định như mean, trừ khi có giả định bổ sung về miền giá trị hoặc cấu trúc đầu vào.

## 10. Top-K là ví dụ điển hình về một lượt nhưng không cần sắp xếp toàn bộ

Giả sử cần **5 giá trị lớn nhất** trong một luồng hữu hạn có 100 triệu số. Cách đơn giản:

~~~java
List<Integer> topFive = values.stream()
        .sorted(Comparator.reverseOrder())
        .limit(5)
        .toList();
~~~

Mẫu trên giả định `values` và `Comparator` đã được khai báo/import. `sorted()` là toán tử **stateful**: với một stream không có sẵn thứ tự phù hợp, nó thường phải giữ dữ liệu cần thiết để sắp xếp, không phải cách tiết kiệm bộ nhớ khi N rất lớn. Không được nghĩ rằng `limit(5)` sau `sorted()` khiến chương trình chỉ đọc 5 bản ghi.

Trong khi đó, một **min-heap kích thước K** có thể giữ 5 số lớn nhất đã nhìn thấy sau mỗi bản ghi:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public final class OnePassTopK {

    public static List<Integer> largestK(
            Iterable<Integer> input, int k) {
        if (k < 0) {
            throw new IllegalArgumentException("k < 0");
        }
        if (k == 0) {
            return List.of();
        }

        PriorityQueue<Integer> minHeap =
                new PriorityQueue<>(k);

        for (Integer value : input) {
            if (value == null) {
                throw new IllegalArgumentException("null value");
            }

            if (minHeap.size() < k) {
                minHeap.add(value);
            } else if (value > minHeap.peek()) {
                minHeap.poll();
                minHeap.add(value);
            }
        }

        List<Integer> result = new ArrayList<>(minHeap);
        result.sort(Comparator.reverseOrder());
        return result;
    }

    public static void main(String[] args) {
        System.out.println(largestK(
                List.of(5, 12, 7, 20, 9, 20), 3));
        // [20, 20, 12]
    }
}
~~~

**Đặc điểm:** quét đầu vào một lượt, O(N log K) thời gian điển hình và O(K) bộ nhớ. `PriorityQueue` không được duyệt theo thứ tự đã sắp, nên ví dụ sort danh sách kết quả cuối.

Lưu ý:

- Có **hai số 20** và cả hai được giữ vì đây là top-K **giá trị theo từng lần xuất hiện**, không phải distinct top-K.
- Nếu muốn K phần tử lớn nhất **phân biệt theo ID**, phải giữ khóa định danh/Comparator phù hợp.
- Nếu muốn **tất cả phần tử đồng hạng ở vị trí K**, đầu ra có thể nhiều hơn K, cần chính sách khác.
- Nếu các giá trị đã chọn bị sửa/xóa trong streaming, heap đơn giản không tự thu hồi một phần tử đang nằm trong heap; cần state phù hợp, retraction hoặc tính lại.
- Khi K rất lớn, O(K) vẫn có thể vượt RAM.

## 11. Một lượt đọc nhưng cần nhiều dữ liệu lưu trữ: sort, join và dedup

### Sắp xếp toàn bộ

Để **phát kết quả theo thứ tự tăng toàn cục**, không thể xuất ngay phần tử đầu tiên nếu không biết sẽ có phần tử nhỏ hơn xuất hiện về sau. Có thể chỉ đọc nguồn **một lượt**, giữ các phần tử vào bộ nhớ hoặc staging, sắp xếp rồi xuất. Vì thế “cần biết dữ liệu về sau” **không nhất thiết đồng nghĩa với “phải đọc lại nguồn”**.

Nếu dữ liệu vượt RAM, external merge sort thường tạo các run đã sắp trên đĩa rồi merge theo nhiều lượt I/O. Khi đó có thể có nhiều pass **trên đĩa trung gian**, dù nguồn gốc chỉ được đọc một lần.

### Join và làm giàu

Một join theo key có thể:

- Nạp bảng dimension nhỏ vào `HashMap` rồi quét fact một lượt.
- Dùng sort-merge join, cần sort hai phía nếu chúng chưa có thứ tự phù hợp.
- Dùng streaming keyed join và giữ state đối tác tới khi xuất hiện bản ghi khớp.
- Dùng indexed lookup từ DB/API theo từng fact, đổi chi phí RAM thành I/O/latency mạng.

Việc cần nhiều state hoặc hai nguồn **không tự biến join thành thuật toán hai lượt trên cùng nguồn**. Phải mô tả số lượt **trên mỗi phía**, số lần lookup, số bản ghi giữ state và tính đúng của join.

### Khử trùng lặp

`HashSet.add(key)` có thể nhận diện khóa đã thấy trong **một lượt**, nhưng lưu tất cả khóa của stream vô hạn làm state tăng không giới hạn. TTL hoặc windowed dedup giảm state nhưng thay đổi phạm vi bảo đảm. Nếu phải chống trùng tuyệt đối qua nhiều tháng, có thể cần kho key bền vững hoặc unique constraint thay vì Set chỉ nằm trong RAM.

## 12. Chi phí tài nguyên: một ví dụ định lượng

Giả sử có N = **100 triệu bản ghi**, kích thước payload trung bình **200 byte** (chưa tính overhead object, index hay serialization). Tổng lượng dữ liệu thô là:

~~~text
100.000.000 × 200 byte = 20.000.000.000 byte ≈ 20 GB
~~~

Các lựa chọn cho bài toán cần xuất lại từng bản ghi sau khi biết global mean:

| Lựa chọn | Đọc nguồn | Bộ nhớ trung gian | I/O khác |
|---|---:|---|---|
| Giữ toàn bộ trong RAM | 1 lượt ≈ 20 GB | Ít nhất tương ứng dữ liệu thô, thường **lớn hơn nhiều** do object overhead | Duyệt lại RAM |
| Đọc cùng snapshot hai lượt | 2 lượt ≈ 40 GB dữ liệu từ nguồn | Nhỏ nếu xử lý streaming | Không phải lưu toàn bộ |
| Ghi staging file rồi đọc | 1 lượt nguồn ≈ 20 GB | Có thể dùng RAM nhỏ | Ghi ≈ 20 GB + đọc staging ≈ 20 GB |
| Phát running mean và kết quả tạm | 1 lượt | Nhỏ theo accumulator | Có thể phát **nhiều update/retraction**, không còn cùng ngữ nghĩa |

Các con số là **ước lượng dung lượng thô**, không phải RAM thực đo hoặc chi phí cloud chuẩn. Việc đọc lại một nguồn từ xa có thể tốn phí request, băng thông mạng và tải DB; staging trên ổ địa phương có thể ít đắt mạng nhưng tốn đĩa và công tác dọn; lưu RAM có thể dẫn tới `OutOfMemoryError` hoặc GC kéo dài.

### CPU, latency và thông lượng

- One-pass đơn giản có thể đạt độ trễ thấp và thực hiện biến đổi ngay khi đọc.
- Multi-pass thường thêm thời gian chờ hoàn thành lượt đầu, rồi mới bắt đầu phát đầu ra cuối cùng.
- Tuy nhiên **one-pass lưu cả dữ liệu để sort** vẫn phải chờ đủ N trước khi phát dữ liệu đã sắp, nên không hẳn có latency thấp.
- Source I/O có thể là nút thắt: đọc cùng bảng DB hai lượt có thể gây tải lớn hơn tổng chi phí tính toán.
- Cache giúp tránh I/O mạng lặp lại nhưng **không làm mất chi phí bộ nhớ/đĩa** và yêu cầu quản lý phiên bản.

## 13. Khả năng đọc lại: Collection, file, database, broker và API

| Loại nguồn | Có thể đọc lại không? | Điều kiện cần kiểm tra |
|---|---|---|
| `List` bất biến trong bộ nhớ | Có thể duyệt nhiều lần | Không bị thay đổi ngầm; đủ RAM |
| `Stream<T>` đã dùng terminal operation | **Không** dùng lại chính stream | Tạo stream mới từ nguồn có thể dùng lại |
| `Iterator`/`Spliterator` một lần | Thường không tua lại | Cần tạo iterator mới hoặc cache |
| File bất biến | Có thể mở lại | Cùng version/checksum/snapshot, quản lý tài nguyên |
| `InputStream` qua network | Thường một lần | Không suy ra có thể `reset()`; phải lưu hoặc yêu cầu lại |
| Cursor/result set DB | Tùy loại, thường đọc tiến | Snapshot isolation, tuổi transaction, fetch size |
| Truy vấn database chạy lại | Có thể thực hiện | **Chưa chắc cùng tập dữ liệu** khi bảng thay đổi |
| API phân trang | Có thể request lại | Snapshot token, ETag/version, cursor hợp lệ và độ trễ cập nhật |
| Broker/commit log | Có thể replay trong retention | Offset/partition, retention, compaction, ACL, checkpoint |
| Live sensor/thiết bị | Có thể không replay | Lưu sự kiện trước khi áp dụng thuật toán cần đọc lại |

**Một nguồn hỗ trợ gọi lại không nhất thiết hỗ trợ đọc lại chính xác**. Nếu database thay đổi giữa hai lượt, lượt 1 có thể tính mean trên snapshot A còn lượt 2 xuất hàng của snapshot B. Kết quả lúc đó sai ngay cả khi code không lỗi.

### Thiết kế snapshot ổn định

Để hai lượt trên cùng tập, cần một cơ chế như:

- file/object bất biến với version hoặc checksum đã xác nhận;
- transaction/snapshot đọc nhất quán phù hợp hệ quản trị và thời gian xử lý;
- snapshot ID hoặc as-of version trên API;
- staging dataset có manifest, số bản ghi và trạng thái hoàn tất;
- vị trí log và quy trình handoff khi chuyển từ snapshot sang stream.

Không được mặc định `COUNT(*)`, `updated_at` hoặc thời gian chạy query là bằng chứng đủ rằng hai lượt thấy dữ liệu giống nhau.

## 14. Bounded batch và streaming vô hạn khác nhau ở mốc hoàn tất

### Batch hữu hạn

Với file/snapshot đã chốt, thuật toán two-pass có mốc kết thúc rõ ràng. Lượt 1 có thể tính thống kê, xác minh tổng số bản ghi, ghi metadata; lượt 2 xử lý và ghi đầu ra sau khi thống kê đã cố định.

Một quy trình đáng tin cậy:

~~~text
[Chốt snapshot nguồn + version]
               |
               v
[Lượt 1: parse/validate, thống kê]
               |
               v
[Commit metadata: count, mean, snapshotId]
               |
               v
[Lượt 2: đọc cùng snapshotId]
               |
               v
[Transform + ghi sink idempotent]
               |
               v
[Đối soát và commit trạng thái COMPLETED]
~~~

Nếu ở lượt 1 phát hiện giá trị sai và loại khỏi tính mean, lượt 2 **phải áp dụng đúng cùng chính sách validation và lọc**, tránh có những phần tử được phát nhưng không tham gia thống kê hoặc ngược lại.

### Streaming vô hạn

Một luồng sự kiện liên tục **không có giá trị global mean cuối cùng** trừ khi giới hạn phạm vi hoặc định nghĩa kết quả theo thời điểm. Các lựa chọn:

1. **Running statistics:** tính và công bố trung bình tích lũy tại mỗi thời điểm, là kết quả đúng cho **prefix** đã quan sát, không phải toàn bộ luồng tương lai.
2. **Windowed statistics:** tính mean cho mỗi cửa sổ hữu hạn như `[10:00,10:05)`, sau đó công bố khi watermark/chính sách kết thúc cho phép.
3. **Bản cập nhật kết quả:** phát kết quả tạm rồi upsert/retract khi dữ liệu mới đến.
4. **Lưu state hoặc staging để đọc lại một cửa sổ:** phù hợp khi cần áp dụng thống kê cuối cùng lên từng event trong cửa sổ.
5. **Ước lượng:** dùng sketch hoặc mô hình online với sai số và điều kiện hợp đồng.

Không nói “streaming thì không thể đọc lại”: broker có thể replay theo offset nếu log còn lưu, còn window state có thể được duyệt lại. Nhưng **global result trên stream không có điểm kết thúc** khác về ngữ nghĩa với batch hữu hạn, và việc replay không giải quyết thiếu mốc final.

## 15. Event time, watermark và dữ liệu đến muộn

Một cửa sổ `[10:00,10:05)` cần chuẩn hóa các giá trị theo mean của chính cửa sổ. Giả sử đã nhận 100 sự kiện và tính mean=20, sau đó nhận thêm một sự kiện có **event time 10:04:59** với giá trị 100 nhưng đến hệ thống lúc 10:10.

Nếu cửa sổ cho phép nhận late event, mean có thể thay đổi. Khi đó:

- Các giá trị đã chuẩn hóa theo mean=20 **không còn đúng** với mean mới.
- Nếu đã phát bản ghi cuối chỉ một lần và sink không thể cập nhật, không thể sửa dữ liệu trước một cách đơn giản.
- Có thể **giữ lại dữ liệu gốc trong window state** rồi tính lại và upsert.
- Có thể **đọc lại log** trong phạm vi cửa sổ, nếu retention/snapshot đủ và replay idempotent.
- Hoặc quy định thời điểm cửa sổ chốt và đưa late event ngoài thời hạn vào side output/backfill.

Watermark không tự tạo khả năng đọc lại; nó là cơ chế quản lý tiến độ event time theo quy tắc engine. **Allowed lateness**, state TTL và nguồn có thể replay phải được thiết kế cùng nhau nếu đầu ra phụ thuộc vào thống kê cuối của cửa sổ.

### Một pass nhưng phải sửa kết quả

Khi mỗi event mới đến, running mean có thể cập nhật một lượt. Tuy nhiên nếu hệ thống công bố một danh sách kết quả “normalized value” cho mọi event cũ, việc mean thay đổi đòi hỏi **cập nhật lại những kết quả đã công bố**. Phép tính mean là một lượt; yêu cầu đồng bộ hóa toàn bộ output lại là một công việc khác. Phải xác định rõ cái gì là một lượt: đọc nguồn, cập nhật state, hay viết/chỉnh sửa kết quả.

## 16. Thuật toán lặp và những bài toán thật sự cần nhiều vòng

Không phải mọi phép tính khó đều cần nhiều lượt, nhưng một số bài toán có cấu trúc **lặp theo trạng thái**:

| Bài toán | Vì sao lặp? | Lưu ý tài nguyên |
|---|---|---|
| K-means cổ điển | Gán mỗi điểm vào centroid, cập nhật centroid rồi lặp tới điều kiện dừng | Mỗi vòng thường quét toàn bộ tập điểm hoặc cache điểm |
| PageRank lặp | Điểm hạng được cập nhật dựa trên hạng vòng trước | Nhiều vòng qua đồ thị/cạnh và trao đổi giữa worker |
| Huấn luyện tối ưu qua epochs | Cập nhật tham số nhiều lần từ dữ liệu | Batch/mini-batch/streaming online có ngữ nghĩa khác |
| Thuật toán fixpoint | Lặp tới khi không còn thay đổi | Cần điều kiện hội tụ hoặc giới hạn số vòng |
| External merge sort | Hợp nhất các run theo nhiều lượt I/O | Không nhất thiết đọc nguồn gốc nhiều lần |

Đây là **nhiều lượt theo thiết kế thuật toán**. Không thể thay toàn bộ bằng một lệnh `Stream.map(...)` mà không thay đổi phương pháp hoặc điều kiện hội tụ. Nhưng cũng không nên tuyên bố “K-means bắt buộc đọc dữ liệu từ DB sau mỗi vòng”: có thể cache/tạo staging, hoặc sử dụng một biến thể streaming/online với thuật toán và bảo đảm khác.

### Có thể dừng sớm không?

Một số phép tìm kiếm chỉ cần **một phần nguồn**:

~~~java
boolean anyInvalid = events.stream()
        .anyMatch(e -> !e.valid());
~~~

`anyMatch` có thể short-circuit khi gặp phần tử thỏa điều kiện. Đây là một terminal operation, nhưng **không có nghĩa đã duyệt hết** tập dữ liệu. Nếu cần đồng thời ghi audit cho **mọi bản ghi**, không được dựa vào một phép kiểm tra dừng sớm.

Tương tự, `findFirst`, `limit`, `takeWhile` có thể không duyệt hết tùy đặc tính nguồn và pipeline. Đo số bản ghi đã **nhìn thấy thực sự**, không suy từ việc đã gọi terminal operation.

## 17. Xử lý phân tán: phân biệt scan, shuffle, spill và replay

Trong môi trường phân tán, chi phí “một lượt” thường phức tạp hơn một vòng lặp Java.

~~~mermaid
flowchart TD
    A[Nguồn: file, DB, log] --> B[Parse / filter / map]
    B --> C[Local accumulator]
    C --> D[Shuffle theo khóa]
    D --> E[Merge partial / aggregate]
    E --> F[Sink]
    D -. Khi thiếu RAM .-> G[Spill trung gian xuống đĩa]
    G -. Merge/read lại .-> E
    F -. Khi retry .-> H[Khôi phục checkpoint]
    H -. Có thể đọc lại .-> A
~~~

Sơ đồ mô tả các **loại I/O khác nhau**, không khẳng định framework cụ thể luôn thực hiện như vậy.

Cần phân biệt:

- **Source scan:** đọc dữ liệu gốc từ DB/file/log.
- **Local scan:** duyệt một collection/cache tại worker.
- **Shuffle:** truyền dữ liệu giữa worker theo key; có thể lưu trung gian.
- **Spill/merge:** ghi/đọc đĩa khi bộ nhớ không đủ.
- **Replay:** đọc lại do retry, lỗi hoặc phục hồi checkpoint.
- **Iterative pass:** vòng tiếp theo do thuật toán cần cập nhật trạng thái.

Một job có một source scan nhưng shuffle nhiều TB hoặc spill nhiều vòng vẫn có thể chậm hơn job có hai source scans nhưng tính toán cục bộ, tùy hạ tầng. **Tối ưu số lượt đọc chỉ là một phần của tối ưu tổng chi phí**.

### Ghép partial và hot key

Nếu mọi worker chỉ gửi một `(sum,count)` cho mỗi key, network thấp hơn việc gửi từng bản ghi. Nhưng một hot key có hàng triệu phần tử vẫn có thể trở thành nút thắt ở final aggregation hoặc state store.

Tối ưu có thể bao gồm local pre-aggregation, partition phụ khi phép toán kết hợp được, incremental combine và giới hạn buffer. Không được phân hoạch ngẫu nhiên theo key rồi bỏ qua những bản ghi phải ghép vào cùng kết quả cuối.

## 18. Checkpoint, retry và bảo đảm sau khi đọc một lượt

Thuật toán đọc nguồn một lượt **không** đồng nghĩa mỗi event sẽ được xử lý và commit đúng một lần. Một lỗi sau khi ghi sink nhưng trước khi checkpoint có thể khiến nguồn bị đọc lại:

~~~text
Đọc E1 → cộng vào aggregate → ghi sink
                                |
                                v
                         Crash trước checkpoint
                                |
                                v
                    Replay E1 từ offset cũ
~~~

Nếu sink sử dụng thao tác `total += amount` không có cơ chế idempotency/retraction, replay có thể **nhân đôi** tổng. Ngược lại, nếu checkpoint tiến qua event trước khi sink thực sự ghi an toàn, lỗi có thể khiến **mất** kết quả.

Vì vậy số lần thực tế nguồn được đọc sau retry có thể lớn hơn số lượt **thuật toán dự kiến**. Cần tách:

- **Algorithmic passes:** số lượt theo logic khi không có lỗi.
- **Physical read attempts:** số lần thực tế đọc vì retries, cache miss hoặc phục hồi.
- **Processing semantics:** at-most-once, at-least-once hay exactly-once trong phạm vi được định nghĩa.
- **Commit semantics:** khi nào kết quả được coi là ghi thành công và checkpoint hợp lệ.

### Multi-pass cần checkpoint những gì?

Với two-pass centering:

1. Lượt 1 phải gắn với **snapshot ID** và trạng thái thống kê cuối, ví dụ count/mean.
2. Lượt 2 phải dùng đúng snapshot ID và cùng chính sách parse/filter.
3. Khi lượt 2 bị ngắt, có thể chạy lại một phần hoặc toàn bộ với sink idempotent theo `(snapshotId,recordId,policyVersion)`.
4. Nếu staging đã bị xóa trước khi retry hoàn tất, không thể bảo đảm phục hồi.
5. Trạng thái **COMPLETED** chỉ được công bố khi sink đã commit, không chỉ vì đã tính được mean.

Với job iterative, còn phải giữ **iteration number** và state từng vòng; không được phục hồi giữa chừng bằng cách ghép trạng thái từ hai vòng khác nhau.

## 19. Một quyết định kiến trúc thực tế cho nguồn không thể replay

Giả sử nguồn là một thiết bị gửi dữ liệu qua kết nối trực tiếp, không lưu lịch sử. Báo cáo cuối ngày cần trả về **mỗi phép đo đã chuẩn hóa theo trung bình của ngày đó**.

Có ba thiết kế khả dĩ:

| Thiết kế | Nguồn đọc lại được? | Cách đáp ứng |
|---|---|---|
| Lưu mọi event vào kho bền vững trước | Không cần nguồn tự replay | Tạo ngày/snapshot trong kho, tính mean rồi đọc staging để chuẩn hóa |
| Xử lý streaming với running mean | Không cần lưu toàn bộ | Chỉ đáp ứng định nghĩa **mean của prefix**, không phải mean cuối ngày |
| Phát provisional + correction | Không cần đọc nguồn lại nếu giữ đủ dữ liệu/metadata | Sink phải hỗ trợ cập nhật các kết quả trước; chi phí sửa có thể cao |

Nếu yêu cầu **đúng mean cuối** và **một lần phát mỗi event**, trong trường hợp nguồn không replay, phải **giữ các event/đủ thông tin để phát lại** ở phía pipeline. Nếu thiết bị chỉ gửi qua network mà không có kho bền vững, một lỗi trước khi lưu event còn có thể làm mất dữ liệu **trước khi thuật toán bắt đầu**.

Thiết kế data processing phải cân nhắc cả độ bền của ingest, không chỉ tối ưu vòng lặp.

## 20. Làm sao chọn giữa RAM, đĩa, I/O và xấp xỉ?

Một bảng lựa chọn nhanh:

| Ràng buộc ưu tiên | Lựa chọn nên cân nhắc | Điều cần kiểm chứng |
|---|---|---|
| RAM thấp, nguồn replay ổn định | Hai lượt nguồn, accumulator nhỏ | Băng thông/I/O, snapshot nhất quán |
| Nguồn chỉ đọc một lần, có đĩa | Staging bền vững rồi xử lý nhiều lượt | Dung lượng đĩa, checksum, cleanup, retention |
| Kết quả có thể xấp xỉ | Sketch, sampling, online algorithm | Sai số, confidence và giới hạn dữ liệu |
| Cần độ trễ thấp theo thời gian thực | Running/windowed state, update/retraction | Event time, late data, sửa kết quả |
| Nguồn lớn nhưng dimension nhỏ | Hash join với dimension cache | Dimension version, memory, cập nhật |
| Cần top-K chính xác với K nhỏ | Heap O(K) một lượt | Tie-breaker và các bản cập nhật/xóa |
| Cần sort toàn bộ dữ liệu vượt RAM | External sort, sort-merge | I/O trung gian, spill, shuffle |
| Cần mọi change event | Change log/CDC hơn là polling snapshot | Retention, checkpoint và sink idempotent |
| Cần chạy lặp đến hội tụ | Cached data, iterative framework | Số vòng, checkpoint và điều kiện dừng |

Không có lựa chọn thắng tuyệt đối. Hai lượt trên file NVMe cục bộ có thể nhanh và an toàn hơn một lượt trên nguồn mạng cộng hàng chục GB RAM. Ngược lại, một lượt ở sát nguồn với accumulator nhỏ có thể tiết kiệm đáng kể tài nguyên nếu kết quả chỉ cần sum/count.

## 21. Kiểm chứng bằng bất biến và bài thử đo tài nguyên

Một thuật toán chạy nhanh nhưng tạo kết quả khác khi chia partition, retry hoặc đổi thứ tự input là chưa đạt. Cần kiểm tra **tính đúng** trước rồi mới đo hiệu năng.

### Bất biến kết quả

Với cùng một snapshot hợp lệ và cùng chính sách:

~~~text
one_pass_sum(input) = reference_sum(input)

mean(input) = sum(input) / count(input)   khi count > 0

two_pass_centering[i] = input[i] - globalMean(input)

sum(partialCount) = totalCount

topK_heap(input,K) = topK_sort_reference(input,K)
  (khi cùng quy tắc tie và duplicate)
~~~

Các bất biến số thực nên kiểm tra với tolerance được định nghĩa theo miền dữ liệu và thuật toán; không dùng so sánh bit-for-bit nếu phép ghép thay đổi thứ tự cộng hoặc có sai số floating point hợp lệ. Với số tiền, dùng biểu diễn thập phân/chính xác theo hợp đồng.

### Ma trận kiểm thử

| Ca thử | Dữ liệu/tình huống | Điều cần xác nhận |
|---|---|---|
| Tập rỗng | Không có phần tử | Count=0; mean/variance không xác định |
| Một phần tử | `[7]` | Mean=7; population variance=0; sample variance không xác định |
| Giá trị bằng nhau | `[5,5,5]` | Variance=0; Top-K giữ đúng số lần xuất hiện |
| Giá trị cực lớn | Double sát giới hạn, sum long lớn | Kiểm soát overflow và sai số |
| `NaN`/vô hạn | Sensor phát dữ liệu bất thường | Validate hoặc route riêng, không đầu độc accumulator |
| K=0 hoặc K>N | Top-K | Kết quả đúng, không truy cập heap rỗng |
| Trùng giá trị ở biên K | Nhiều phần tử đồng điểm | Giữ đúng số lượng/tie-breaker |
| Stream đã tiêu thụ | Gọi 2 terminal operations trên cùng stream | Bị từ chối; tạo stream mới đúng cách |
| Một lượt từ Iterator | Iterator không tua lại | Không giả định có thể đọc lại |
| Dữ liệu thay giữa hai lượt | File bị sửa, API có dữ liệu mới | Phát hiện/khóa snapshot, không công bố kết quả không nhất quán |
| Lọc không nhất quán | Lượt 1 loại null, lượt 2 không loại | Bị phát hiện qua count/schema/checksum |
| Source kết thúc sớm | Kết nối lỗi giữa lượt đọc | Không công bố kết quả hoàn tất |
| Input khổng lồ | N rất lớn so với RAM | Thuật toán bounded-memory không materialize tất cả |
| Khóa nhóm cực nhiều | `groupBy` trên nhiều ID | State tăng theo số nhóm và cảnh báo đúng |
| Phân tán | Chia cùng input thành nhiều partition | Partial aggregate ghép ra kết quả tương đương |
| Hot key | Một khóa nhận phần lớn dữ liệu | Backpressure/state không phá tính đúng |
| Replay sau checkpoint | Event được đọc hai lần | Sink không cộng trùng ngoài hợp đồng |
| Crash giữa lượt 1 và lượt 2 | Metadata đã lưu, staging còn | Phục hồi dùng đúng snapshot/mean |
| Crash giữa lượt 2 | Một phần output đã commit | Retry idempotent, không lặp hay mất output |
| Event đến muộn | Window mean thay đổi | Upsert/retraction/backfill theo policy |
| Log hết retention | Không replay được window cũ | Báo lỗi rõ và có quy trình khôi phục |
| Source không có dữ liệu nhưng chưa EOF | Streaming tạm idle | Không nhầm tạm rỗng với đã final |
| Parallel Stream | Accumulator mutable chia sẻ | Không race; dùng collector/merge đúng hoặc chạy tuần tự |

Các ca thử không chỉ đo đầu ra: cần quan sát **đã đọc bao nhiêu phần tử, đã thực hiện mấy lượt, bộ nhớ đỉnh, số byte spill, throughput, latency và trạng thái commit**.

## 22. Đo đạc để biết thuật toán thật sự đọc bao nhiêu lần

Các chỉ số hữu ích:

| Metric | Điều theo dõi |
|---|---|
| `source_records_read_total` | Số bản ghi đọc thực tế, tính cả retry |
| `source_bytes_read_total` | Dung lượng đọc từ nguồn |
| `source_scan_passes_total` | Số lượt quét nguồn đã mở |
| `intermediate_bytes_written_total` | Dữ liệu staging/spill đã ghi |
| `intermediate_bytes_read_total` | Dữ liệu staging/spill đã đọc lại |
| `records_emitted_total` | Đầu ra đã phát |
| `working_set_bytes` / `heap_used_bytes` | Dùng RAM |
| `group_state_entries` | Số accumulator theo key/window |
| `state_checkpoint_bytes` | Dung lượng state cần lưu |
| `pipeline_latency_seconds` | Độ trễ đầu-cuối |
| `source_read_latency_seconds` | Độ trễ đọc nguồn |
| `shuffle_bytes_total` | Dữ liệu truyền giữa worker |
| `backpressure_time_seconds` | Thời gian xử lý bị điều tiết |
| `retry_records_total` | Bản ghi đọc lại do lỗi |
| `snapshot_mismatch_total` | Phát hiện hai lượt không cùng snapshot |
| `sink_commit_failure_total` | Đầu ra chưa được ghi an toàn |

Không nên dùng `eventId` hoặc tên khách hàng làm metric labels vì cardinality cao. Khi cần điều tra một bản ghi cụ thể, dùng log/trace có kiểm soát, kèm source ID, snapshot ID, cursor và stage.

### Benchmark phải cùng điều kiện

Muốn so một-pass và two-pass có ý nghĩa:

1. Dùng **cùng snapshot**, cùng chính sách validation và cùng output.
2. Đo đủ **toàn bộ thời gian** từ đọc nguồn đến sink commit, không chỉ thời gian của một hàm.
3. Đo RAM đỉnh, GC, bytes đọc/ghi, network, CPU, shuffle và spill.
4. Chạy với dữ liệu có phân bố khóa và kích thước gần thực tế.
5. Đảm bảo kết quả **tương đương về nghiệp vụ**; không so một-pass approximate với two-pass exact rồi chỉ kết luận cái nào nhanh.
6. Đo cả trường hợp lỗi/retry và chi phí khôi phục, không chỉ đường thành công.

Một benchmark rất nhỏ trong RAM có thể cho kết luận ngược hoàn toàn với một job xử lý 20 GB từ DB có giới hạn IOPS.

## 23. Những lỗi thiết kế thường gặp

1. **Cho rằng một pipeline có nhiều `map/filter` là multi-pass.** Nhiều bước có thể chạy trong cùng một traversal.
2. **Dùng lại một `Stream` sau terminal operation.** Stream đã tiêu thụ không được tái sử dụng.
3. **Nghĩ one-pass luôn O(1) RAM.** Set, Map, sort, buffering và join state có thể giữ O(N) dữ liệu.
4. **Nghĩ cần sort thì bắt buộc đọc lại nguồn.** Có thể đọc một lần, lưu rồi sort; chi phí chuyển sang RAM/đĩa.
5. **Nghĩ exact top-K cần sort toàn tập.** Heap O(K) có thể đọc một lượt nếu dữ liệu không có các cập nhật thu hồi phức tạp.
6. **Nghĩ exact median chỉ cần vài biến như sum/count.** Trên dữ liệu tùy ý, thường cần lưu nhiều thông tin hoặc dùng external algorithm.
7. **Tính mean từ các mean cục bộ không có trọng số.** Phải giữ count hoặc dùng quy tắc merge đúng.
8. **Đọc file hai lần mà nguồn thay đổi.** Output không còn tương ứng với thống kê lượt 1.
9. **Gọi lại HTTP/API rồi tưởng cùng snapshot.** Cần version/ETag/snapshot token phù hợp.
10. **Coi replay là một lượt thuật toán bắt buộc.** Retry có thể tăng lượt vật lý do lỗi.
11. **Bỏ qua `try-with-resources` khi đọc file stream.** Có thể rò tài nguyên.
12. **Dùng `sorted().limit(K)` trên stream cực lớn mà không xét state.** Có thể giữ dữ liệu vượt RAM.
13. **Dùng accumulator mutable không đồng bộ với `parallelStream()`.** Tính sai do race.
14. **Tính global mean của stream vô hạn như thể đã có điểm cuối.** Cần cửa sổ/prefix/ước lượng.
15. **Dùng watermark như cơ chế đọc lại dữ liệu.** Watermark không tái tạo sự kiện đã mất.
16. **Đặt TTL quá ngắn để giảm RAM.** Có thể xóa dữ liệu cần để ghép hay sửa kết quả muộn.
17. **Chỉ tối ưu số lượt nguồn mà bỏ qua shuffle/spill/checkpoint.** Tổng I/O có thể vẫn rất cao.
18. **Đánh dấu batch COMPLETED sau lượt 1 dù lượt 2/sink chưa ghi.** Báo thành công sai trạng thái.
19. **Bỏ qua null/NaN khi tính thống kê.** Mean bị sai hoặc accumulator bị nhiễm giá trị vô hạn.
20. **Thay đổi chính sách parse/filter giữa các lượt.** Mean và output không còn cùng tập.

## 24. Checklist quyết định one-pass hay multi-pass

- [ ] Đã mô tả **đầu ra cuối cùng**: tổng hợp, top-K, sort toàn tập, chuẩn hóa từng bản ghi, mô hình lặp hay join.
- [ ] Đã phân biệt số **lượt đọc nguồn**, số lần duyệt dữ liệu lưu, số stage và số lần retry.
- [ ] Đã xác định thuật toán có thể cập nhật accumulator khi mỗi event đến hay không.
- [ ] Đã tính state theo số bản ghi, số khóa, K, số cửa sổ và retention.
- [ ] Đã xác định đầu ra có cần dữ liệu **chưa quan sát** để tính chính xác cho từng bản ghi hay không.
- [ ] Nếu cần đọc lại, nguồn hỗ trợ replay cùng snapshot hay phải tạo staging?
- [ ] Nếu lưu trung gian, đã tính dung lượng RAM/đĩa, cleanup, TTL, checksum và chi phí đọc/ghi?
- [ ] Với Java, đã kiểm soát vòng đời `Stream`, Iterator, file/DB cursor và tài nguyên.
- [ ] Với batch, có snapshot/version, cùng chính sách parse ở mọi lượt, đối soát và checkpoint.
- [ ] Với streaming, đã chọn prefix/window/final/provisional, watermark, late data và cơ chế correction?
- [ ] Với phân tán, các partial aggregate kết hợp đúng, và chi phí shuffle/spill/hot key được đo?
- [ ] Đã thiết kế sink idempotent hoặc transaction để replay không nhân đôi kết quả.
- [ ] Có test tập rỗng, giá trị lỗi, K=0, tie, nguồn thay đổi giữa lượt, crash/restart và dữ liệu muộn.
- [ ] Đã benchmark nguồn I/O, CPU, RAM đỉnh, network/shuffle, spill, backpressure và checkpoint.
- [ ] Nếu dùng xấp xỉ thay cho exact, đã công bố sai số và điều kiện sử dụng.

**Ghi nhớ:** **Một lượt xử lý** nghĩa là thuật toán có thể nhận từng phần tử và cập nhật kết quả/trạng thái mà không buộc quét lại nguồn; nó **không** đồng nghĩa không dùng bộ nhớ hoặc phát kết quả ngay lập tức. **Nhiều lượt** có thể giảm RAM nhưng tăng I/O và đòi hỏi snapshot nhất quán. Trong **DATA_PROCESSING**, lựa chọn đúng phụ thuộc vào yêu cầu kết quả, đặc tính nguồn, số khóa và cửa sổ, khả năng replay, chi phí lưu trung gian, checkpoint và kiểm chứng tính đúng — từ Java Collections và Stream API tới batch, streaming và hệ xử lý phân tán.
