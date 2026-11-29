# Phần thực hành dùng API Gatherer chính thức của Java 24 trở lên

Stream Gatherers mở rộng Stream API bằng những phép biến đổi trung gian có thể giữ trạng thái, gom nhiều phần tử thành một nhóm, phát ra các kết quả tích lũy hoặc xử lý hàm ánh xạ đồng thời. Thay vì phải rời pipeline để viết vòng lặp riêng cho các bài toán này, ta có thể đặt một `Gatherer` vào giữa pipeline bằng `Stream.gather(...)`, rồi tiếp tục dùng `filter`, `map`, `toList` hoặc các thao tác Stream khác.

Phạm vi thực hành trong bài là năm Gatherer dựng sẵn của JDK: `windowFixed`, `windowSliding`, `fold`, `scan` và `mapConcurrent`. Đây là API chính thức từ Java 24 theo JEP 485. Java 22 (JEP 461) và Java 23 (JEP 473) chỉ là các giai đoạn preview trước khi tính năng được hoàn tất; mã nguồn nhắm đến JDK 24 trở lên không cần `--enable-preview`.

## 1. Chuẩn bị môi trường và cách gọi Gatherer

Các kiểu chính nằm trong package `java.util.stream`:

```java
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;
```

`Gatherers` là lớp tiện ích chứa các factory method dựng sẵn. `Gatherer<T, A, R>` mô tả một phép biến đổi nhận phần tử kiểu `T`, có thể dùng trạng thái nội bộ kiểu `A`, và phát ra phần tử kiểu `R`. Phần trạng thái thường được ẩn trong kiểu trả về bằng dấu `?`, vì người sử dụng chỉ cần chọn Gatherer phù hợp và đặt nó vào pipeline.

`gather` được khai báo trên `Stream<T>`. Nếu dữ liệu đang ở `IntStream`, `LongStream` hoặc `DoubleStream`, hãy chuyển sang object stream bằng `boxed()` trước khi dùng Gatherer, rồi chuyển lại kiểu primitive nếu bước sau cần:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.IntStream;

List<List<Integer>> windows = IntStream.rangeClosed(1, 8)
        .boxed()
        .gather(Gatherers.windowFixed(3))
        .toList();
```

Cú pháp cơ bản:

```java
Stream<R> result = source.gather(Gatherers.windowFixed(3));
```

`gather` là thao tác trung gian có trạng thái. Nó trả về một `Stream` mới; việc xử lý dữ liệu chỉ bắt đầu khi pipeline có thao tác kết thúc như `toList`, `count`, `findFirst` hoặc `forEach`. Vì thế, có thể nối Gatherer với các thao tác Stream khác:

```java
List<Integer> batchSizes = Stream.of(10, 20, 30, 40, 50)
        .gather(Gatherers.windowFixed(2))
        .map(List::size)
        .toList();
// [2, 2, 1]
```

## 2. Nhìn nhanh năm Gatherer dựng sẵn

| Gatherer | Dạng biến đổi | Khi nào dùng |
| --- | --- | --- |
| `windowFixed(n)` | Nhiều phần tử thành các nhóm liên tiếp, mỗi nhóm tối đa `n` phần tử | Chia dữ liệu thành lô cố định để xử lý hoặc gửi theo batch |
| `windowSliding(n)` | Nhiều phần tử thành các cửa sổ chồng lấn | Tính trung bình trượt, kiểm tra xu hướng theo một khoảng liên tiếp |
| `fold(initial, folder)` | Nhiều phần tử thành một kết quả cuối | Tính tổng hợp theo thứ tự hoặc tạo một kết quả có kiểu khác kiểu đầu vào |
| `scan(initial, scanner)` | Mỗi phần tử tạo ra một giá trị tích lũy | Theo dõi số dư, tổng lũy kế hoặc trạng thái sau từng sự kiện |
| `mapConcurrent(maxConcurrency, mapper)` | Ánh xạ từng phần tử với số tác vụ đồng thời có giới hạn | Gọi dịch vụ hoặc thực hiện công việc chờ I/O theo từng phần tử |

Hai phương thức `windowFixed` và `windowSliding` nhận kích thước cửa sổ lớn hơn 0. `fold` và `scan` nhận một `Supplier` tạo giá trị ban đầu và một `BiFunction` cập nhật kết quả. `mapConcurrent` nhận giới hạn đồng thời và hàm ánh xạ.

## 3. Chia dữ liệu thành các batch bằng `windowFixed`

`windowFixed(n)` gom các phần tử theo thứ tự xuất hiện thành những nhóm có tối đa `n` phần tử. Khi số phần tử không chia hết cho `n`, cửa sổ cuối vẫn được phát ra với số phần tử còn lại. Stream rỗng không tạo cửa sổ nào.

Ví dụ, hệ thống nhận các bản ghi đo nhiệt độ và muốn xử lý từng lô ba bản ghi:

```java
import java.util.List;
import java.util.stream.Gatherers;

List<Integer> temperatures = List.of(18, 20, 19, 22, 24, 23, 25, 21);

List<List<Integer>> batches = temperatures.stream()
        .gather(Gatherers.windowFixed(3))
        .toList();

System.out.println(batches);
// [[18, 20, 19], [22, 24, 23], [25, 21]]
```

Có thể tiếp tục xử lý từng batch mà không cần tự viết vòng lặp chia nhóm:

```java
List<Double> batchAverages = temperatures.stream()
        .gather(Gatherers.windowFixed(3))
        .map(batch -> batch.stream()
                .mapToInt(Integer::intValue)
                .average()
                .orElseThrow())
        .toList();

System.out.println(batchAverages);
// [19.0, 23.0, 23.0]
```

Trong ví dụ này, cửa sổ cuối có hai phần tử nên trung bình của nó là `(25 + 21) / 2 = 23.0`. Nếu nghiệp vụ chỉ chấp nhận batch đủ ba phần tử, có thể lọc cửa sổ cuối sau khi gom:

```java
List<List<Integer>> completeBatches = temperatures.stream()
        .gather(Gatherers.windowFixed(3))
        .filter(batch -> batch.size() == 3)
        .toList();
```

Mỗi cửa sổ được phát ra là một `List` không sửa đổi được. Nếu cần chỉnh sửa nội dung của một cửa sổ, hãy tạo bản sao như `new ArrayList<>(batch)`. JDK không cam kết kiểu triển khai cụ thể hoặc khả năng serialize của các danh sách này. Cửa sổ có kích thước lớn cũng có thể cần nhiều bộ nhớ vì implementation được phép cấp phát vùng nhớ cho cửa sổ sớm.

## 4. Tính toán theo cửa sổ chồng lấn bằng `windowSliding`

`windowSliding(n)` tạo cửa sổ có kích thước `n`; khi chuyển sang cửa sổ kế tiếp, Gatherer bỏ phần tử cũ nhất và thêm phần tử tiếp theo. Đây là dạng cửa sổ trượt thường dùng cho trung bình động, biến động giá hoặc kiểm tra xu hướng của các mẫu liên tiếp.

```java
List<Integer> temperatures = List.of(18, 20, 19, 22, 24, 23, 25, 21);

List<List<Integer>> windows = temperatures.stream()
        .gather(Gatherers.windowSliding(3))
        .toList();

System.out.println(windows);
// [[18, 20, 19], [20, 19, 22], [19, 22, 24],
//  [22, 24, 23], [24, 23, 25], [23, 25, 21]]
```

Để tính trung bình trượt của ba lần đo gần nhất:

```java
List<Double> movingAverages = temperatures.stream()
        .gather(Gatherers.windowSliding(3))
        .map(window -> window.stream()
                .mapToInt(Integer::intValue)
                .average()
                .orElseThrow())
        .toList();

System.out.println(movingAverages);
// [19.0, 20.333333333333332, 21.666666666666668,
//  23.0, 24.0, 23.0]
```

Cần phân biệt quy tắc cửa sổ trượt với cửa sổ cố định:

- Nếu stream rỗng, không có cửa sổ.
- Nếu toàn bộ stream có ít phần tử hơn kích thước cửa sổ, `windowSliding` phát đúng một cửa sổ chứa tất cả phần tử đó.
- Nếu stream có ít nhất `n` phần tử, chỉ các cửa sổ đủ `n` phần tử được phát ra; phần đuôi không tạo thêm cửa sổ ngắn.

Ví dụ `Stream.of(1, 2).gather(Gatherers.windowSliding(3))` tạo `[[1, 2]]`, trong khi `Stream.of(1, 2, 3, 4).gather(Gatherers.windowSliding(3))` tạo `[[1, 2, 3], [2, 3, 4]]`. Quy tắc này khác `windowFixed`, vốn luôn phát cửa sổ cuối chưa đủ phần tử.

## 5. Tạo một kết quả cuối bằng `fold`

`fold(initial, folder)` nhận lần lượt từng phần tử, cập nhật một giá trị tổng hợp và chỉ phát ra một kết quả cuối cùng. Giá trị ban đầu được tạo bởi `Supplier`; hàm `folder` nhận kết quả đang có và phần tử tiếp theo rồi trả về kết quả mới.

Ví dụ tính tổng giá trị giao dịch:

```java
import java.util.List;
import java.util.stream.Gatherers;

List<Long> amounts = List.of(120L, 80L, -30L, 50L);

long netAmount = amounts.stream()
        .gather(Gatherers.fold(() -> 0L, Long::sum))
        .findFirst()
        .orElse(0L);

System.out.println(netAmount); // 220
```

Vì `fold` phát một kết quả, `findFirst()` là một cách lấy giá trị đó. Có thể dùng `toList()` nếu muốn giữ kết quả dưới dạng danh sách một phần tử. Nếu đầu vào rỗng, giá trị khởi tạo đóng vai trò kết quả của phép gấp.

`fold` cũng có thể đổi kiểu dữ liệu từ đầu vào sang đầu ra. Ví dụ, chuyển một luồng số thành một chuỗi:

```java
String csv = List.of(12, 25, 31).stream()
        .gather(Gatherers.fold(
                () -> "",
                (text, value) -> text.isEmpty()
                        ? Integer.toString(value)
                        : text + "," + value))
        .findFirst()
        .orElse("");

System.out.println(csv); // 12,25,31
```

`fold` phù hợp khi kết quả cuối phụ thuộc thứ tự xử lý hoặc không có cách kết hợp an toàn hai kết quả từng phần. Nếu chỉ cần phép rút gọn kết hợp được, như tổng số nguyên với phép cộng, `reduce` hoặc `collect` có thể diễn đạt trực tiếp hơn. Điểm hữu ích của `fold` là nó vẫn là một bước trung gian: sau khi gấp, pipeline có thể tiếp tục dùng `map`, `filter` hoặc một Gatherer khác.

## 6. Phát ra từng giá trị tích lũy bằng `scan`

`scan(initial, scanner)` cũng cập nhật một giá trị tích lũy, nhưng khác `fold` ở chỗ nó phát kết quả sau mỗi phần tử đầu vào. Giá trị khởi tạo chỉ dùng để bắt đầu phép tính; nó không tự được phát ra thành phần tử đầu tiên.

Ví dụ theo dõi số dư sau mỗi giao dịch:

```java
List<Long> changes = List.of(120L, 80L, -30L, 50L);

List<Long> balances = changes.stream()
        .gather(Gatherers.scan(() -> 1_000L, Long::sum))
        .toList();

System.out.println(balances);
// [1120, 1200, 1170, 1220]
```

Với giá trị đầu là `1000`, Gatherer cộng giao dịch thứ nhất rồi phát `1120`, tiếp tục phát `1200`, `1170` và `1220`. Nếu cần hiển thị cả số dư ban đầu, có thể thêm nó vào luồng kết quả bằng `Stream.concat`:

```java
import java.util.stream.Stream;

List<Long> balancesIncludingOpening = Stream.concat(
        Stream.of(1_000L),
        changes.stream().gather(Gatherers.scan(() -> 1_000L, Long::sum)))
        .toList();

System.out.println(balancesIncludingOpening);
// [1000, 1120, 1200, 1170, 1220]
```

`scan` phù hợp với biểu đồ số dư, tổng lũy kế, số lượng đang xử lý hoặc bất kỳ pipeline nào cần trạng thái sau từng sự kiện. Nếu chỉ cần tổng cuối, dùng `fold` để không tạo ra các giá trị trung gian không cần thiết.

## 7. Ánh xạ đồng thời có giới hạn bằng `mapConcurrent`

`mapConcurrent(maxConcurrency, mapper)` chạy hàm ánh xạ cho các phần tử bằng virtual thread, với số tác vụ đồng thời tối đa do `maxConcurrency` quy định. Kết quả vẫn được phát theo encounter order của stream, ngay cả khi các tác vụ hoàn tất theo thứ tự khác nhau.

Ví dụ dưới đây mô phỏng việc tra cứu hồ sơ có độ trễ I/O:

```java
import java.util.List;
import java.util.stream.Gatherers;

List<Integer> customerIds = List.of(101, 102, 103, 104, 105);

List<String> profiles = customerIds.stream()
        .gather(Gatherers.mapConcurrent(3, BuiltInGatherersPractice::loadProfile))
        .toList();

System.out.println(profiles);
// [profile-101, profile-102, profile-103, profile-104, profile-105]
```

Phương thức ánh xạ được khai báo trong lớp chứa pipeline:

```java
private static String loadProfile(int id) {
    try {
        Thread.sleep(100); // Mô phỏng thao tác chờ I/O
        return "profile-" + id;
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Profile lookup interrupted", ex);
    }
}
```

Trong ví dụ, tối đa ba lần tra cứu được thực hiện đồng thời. Tác vụ tra cứu sau có thể hoàn thành trước tác vụ trước, nhưng danh sách đầu ra vẫn giữ thứ tự ID ban đầu. `Thread.sleep` chỉ mô phỏng độ trễ; trong ứng dụng thật, `loadProfile` có thể gọi HTTP client đồng bộ, đọc dịch vụ hoặc thực hiện thao tác I/O có chặn.

Khi áp dụng:

1. Chọn `maxConcurrency` theo giới hạn kết nối, quota của dịch vụ đích, bộ nhớ và khả năng chịu tải của hệ thống. Giá trị phải lớn hơn 0.
2. Ưu tiên tác vụ chờ I/O. Virtual thread giúp tổ chức nhiều thao tác chờ đồng thời; nó không làm một phép tính CPU nặng chạy nhanh hơn bằng cách tăng số lõi xử lý.
3. Không dùng biến mutable dùng chung trong `mapper` nếu nhiều lời gọi có thể truy cập đồng thời. Mỗi lần ánh xạ nên độc lập hoặc phải có cơ chế đồng bộ phù hợp.
4. Xử lý exception trong mapper theo hợp đồng của ứng dụng. Nếu một mapper hoàn tất bất thường khi kết quả cần được phát, `mapConcurrent` ném lại lỗi dưới dạng `RuntimeException` và hủy các tác vụ còn lại.
5. Việc hủy tác vụ đang chạy là best-effort. Khi downstream dừng nhận dữ liệu sớm, Gatherer sẽ cố gắng hủy các tác vụ đang thực hiện; không được giả định mọi lời gọi I/O bên ngoài đều bị dừng ngay lập tức.

`mapConcurrent` không đồng nghĩa với `parallelStream()`. Đây là một Gatherer chủ động thực hiện hàm mapper đồng thời bằng virtual thread và giới hạn số tác vụ đang chạy. Nó hữu ích cho các tác vụ chờ I/O có thể thực hiện độc lập; với tính toán CPU-bound, cần đo đạc và chọn mô hình xử lý song song phù hợp.

## 8. Kết hợp các Gatherer bằng `andThen`

`Gatherer.andThen(...)` nối đầu ra của Gatherer thứ nhất vào đầu vào của Gatherer thứ hai. Kết quả là một Gatherer mới, có thể đặt trong pipeline như một bước duy nhất.

Ví dụ, tính tổng lũy kế của từng giao dịch rồi ghép các số dư thành một chuỗi báo cáo:

```java
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class ComposeGatherersDemo {
    public static void main(String[] args) {
        Gatherer<Long, ?, Long> runningBalance =
                Gatherers.scan(() -> 0L, Long::sum);

        Gatherer<Long, ?, String> joinBalances =
                Gatherers.fold(
                        () -> "",
                        (text, balance) -> text.isEmpty()
                                ? Long.toString(balance)
                                : text + ", " + balance);

        String timeline = Stream.of(120L, 80L, -30L, 50L)
                .gather(runningBalance.andThen(joinBalances))
                .findFirst()
                .orElse("");

        System.out.println(timeline); // 120, 200, 170, 220
    }
}
```

Có thể viết hai bước tách biệt bằng `.gather(runningBalance).gather(joinBalances)`. Hai cách biểu diễn có cùng ý nghĩa về mặt nối các phép biến đổi; dùng `andThen` khi muốn đóng gói một chuỗi Gatherer thành một phép biến đổi có thể tái sử dụng.

## 9. Bài thực hành tổng hợp

Tạo file `BuiltInGatherersPractice.java` với nội dung sau. Chương trình minh họa đủ năm Gatherer dựng sẵn bằng một bộ dữ liệu nhất quán:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class BuiltInGatherersPractice {
    public static void main(String[] args) {
        List<Integer> temperatures = List.of(18, 20, 19, 22, 24, 23, 25, 21);

        var fixedWindows = temperatures.stream()
                .gather(Gatherers.windowFixed(3))
                .toList();
        System.out.println("Fixed windows: " + fixedWindows);

        var movingAverages = temperatures.stream()
                .gather(Gatherers.windowSliding(3))
                .map(window -> window.stream()
                        .mapToInt(Integer::intValue)
                        .average()
                        .orElseThrow())
                .toList();
        System.out.println("Moving averages: " + movingAverages);

        List<Long> changes = List.of(120L, 80L, -30L, 50L);

        var balances = changes.stream()
                .gather(Gatherers.scan(() -> 1_000L, Long::sum))
                .toList();
        System.out.println("Balances: " + balances);

        long totalChange = changes.stream()
                .gather(Gatherers.fold(() -> 0L, Long::sum))
                .findFirst()
                .orElse(0L);
        System.out.println("Total change: " + totalChange);

        List<Integer> customerIds = List.of(101, 102, 103, 104, 105);
        var profiles = customerIds.stream()
                .gather(Gatherers.mapConcurrent(
                        3, BuiltInGatherersPractice::loadProfile))
                .toList();
        System.out.println("Profiles: " + profiles);
    }

    private static String loadProfile(int id) {
        try {
            Thread.sleep(100);
            return "profile-" + id;
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Lookup interrupted", ex);
        }
    }
}
```

Biên dịch và chạy bằng JDK 24 trở lên:

```bash
javac BuiltInGatherersPractice.java
java BuiltInGatherersPractice
```

Không cần thêm dependency hoặc bật preview. Kết quả dự kiến:

```text
Fixed windows: [[18, 20, 19], [22, 24, 23], [25, 21]]
Moving averages: [19.0, 20.333333333333332, 21.666666666666668, 23.0, 24.0, 23.0]
Balances: [1120, 1200, 1170, 1220]
Total change: 220
Profiles: [profile-101, profile-102, profile-103, profile-104, profile-105]
```

Để tự kiểm tra, hãy thay đổi kích thước cửa sổ, xóa bớt phần tử cuối, đổi số dư ban đầu, thay `maxConcurrency` và tạo một mapper có thể ném exception. Quan sát cách mỗi Gatherer thay đổi số lượng đầu ra và cách `mapConcurrent` giữ thứ tự kết quả.

## 10. Chọn Gatherer hay thao tác Stream/Collector thông thường?

Gatherer là một thao tác trung gian: nó biến đổi một stream thành stream khác, có thể giữ trạng thái và phát ra không, một hoặc nhiều phần tử cho mỗi phần tử đầu vào. `Collector` được dùng ở cuối pipeline thông qua `collect(...)` để tạo một kết quả cuối như `List`, `Map` hoặc một giá trị tổng hợp.

| Nhu cầu | Nên chọn |
| --- | --- |
| Lọc, ánh xạ một-một, sắp xếp hoặc loại trùng thông thường | Các thao tác Stream như `filter`, `map`, `sorted`, `distinct` |
| Gom dữ liệu thành batch hoặc cửa sổ trượt trong pipeline | `windowFixed` hoặc `windowSliding` |
| Phát ra trạng thái tích lũy sau mỗi phần tử | `scan` |
| Tạo một giá trị tổng hợp rồi tiếp tục pipeline | `fold` |
| Chạy một mapper có chặn I/O đồng thời với giới hạn rõ ràng | `mapConcurrent` |
| Kết thúc pipeline bằng `Map`, `List`, grouping hoặc reduction | `collect(Collector)` |

Không cần dùng Gatherer chỉ để thay thế một thao tác Stream đã có. Chọn Gatherer khi bước trung gian cần gom nhiều phần tử, nhớ trạng thái giữa các phần tử, phát kết quả tích lũy hoặc thực hiện ánh xạ đồng thời có giới hạn. Chọn Collector khi mục tiêu là thu toàn bộ kết quả ở cuối pipeline.

## 11. Lưu ý về thứ tự, trạng thái và xử lý song song

- **Pipeline vẫn lazy:** Gatherer chỉ xử lý phần tử khi có terminal operation. Tránh đặt side effect quan trọng vào lambda rồi giả định nó luôn chạy nếu pipeline không tiêu thụ dữ liệu.
- **Tôn trọng encounter order:** Hai Gatherer cửa sổ làm việc theo thứ tự phần tử của nguồn. `mapConcurrent` vẫn phát kết quả theo encounter order dù mapper hoàn tất không theo thứ tự đó.
- **Không tự sửa cửa sổ:** Danh sách được `windowFixed` và `windowSliding` phát ra là không sửa đổi được. Hãy sao chép trước khi thay đổi.
- **Chọn kích thước hợp lý:** Cửa sổ lớn có thể tiêu tốn nhiều bộ nhớ. Với dữ liệu lớn, hãy đánh giá kích thước cửa sổ và cách pipeline tiêu thụ kết quả.
- **Phân biệt concurrency và parallel stream:** `mapConcurrent` có cơ chế chạy mapper đồng thời riêng. Với Gatherer tự viết, việc gọi `.parallel()` không tự bảo đảm xử lý song song; Gatherer phải có combiner phù hợp để ghép trạng thái từng phần.
- **Không chia sẻ trạng thái mutable tùy tiện:** `mapConcurrent` có thể gọi mapper đồng thời. Các biến mutable dùng chung, connection không thread-safe hoặc đối tượng dùng lại giữa nhiều lời gọi phải có chính sách an toàn luồng rõ ràng.
- **Xử lý lỗi và hủy:** Mapper lỗi có thể làm pipeline thất bại. Hủy tác vụ đang chạy khi downstream không cần thêm dữ liệu chỉ là best-effort; tài nguyên bên ngoài vẫn cần timeout và cơ chế đóng phù hợp.

## 12. Lịch sử phiên bản và tài liệu tham khảo

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| Java 22 | [JEP 461](https://openjdk.org/jeps/461) | Preview lần đầu |
| Java 23 | [JEP 473](https://openjdk.org/jeps/473) | Preview lần hai |
| Java 24 | [JEP 485](https://openjdk.org/jeps/485) | Chính thức, không cần bật preview |
| Java 25–27 | Java SE API | API ổn định, có trong `java.base` |

Tài liệu chính thức để tra cứu chữ ký và hành vi API:

- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — mục tiêu và quyết định hoàn tất tính năng trong Java 24.
- [Gatherers — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html) — chữ ký, kết quả, điều kiện đầu vào và hành vi của năm Gatherer dựng sẵn.
- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) — mô hình `Gatherer<T, A, R>`, trạng thái, integrator, combiner, finisher và composition.
- [Stream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html) — phương thức `gather(Gatherer)` và vị trí của nó trong Stream pipeline.
- [The Gatherer API — Dev.java](https://dev.java/learn/api/streams/gatherers/) — hướng dẫn khái niệm và ví dụ thực hành.

Khi làm dự án mới, hãy đặt baseline ở JDK 24 trở lên nếu muốn sử dụng Gatherers mà không phụ thuộc preview. Với JDK 22 hoặc 23, API khi đó chỉ có trạng thái preview tương ứng; các ví dụ preview không phải cấu hình nên giữ cho ứng dụng hiện đại. Nếu dự án đã dùng JDK 24+, có thể áp dụng năm Gatherer dựng sẵn như những thao tác trung gian chuẩn của Stream API.
