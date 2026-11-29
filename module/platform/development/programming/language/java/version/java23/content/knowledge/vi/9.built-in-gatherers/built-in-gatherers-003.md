# Bài toán phép biến đổi trung gian có trạng thái

Một số phép biến đổi trên Stream cần nhớ dữ liệu đã gặp trước đó. Ví dụ: gom giao dịch thành từng lô, tính tổng lũy kế, tạo trung bình trượt hoặc gọi một dịch vụ cho nhiều phần tử với số tác vụ đồng thời có giới hạn. Các thao tác như `map` và `filter` xử lý từng phần tử độc lập nên không biểu diễn trực tiếp được những bài toán này.

**Gatherer** mở rộng Stream bằng một loại phép biến đổi trung gian có thể giữ trạng thái, đệm dữ liệu, phát ra không hoặc nhiều kết quả cho mỗi phần tử, và thực hiện hành động khi kết thúc nguồn dữ liệu. Lớp `java.util.stream.Gatherers` cung cấp năm phép biến đổi dựng sẵn. API này được chuẩn hóa từ **JDK 24** theo JEP 485; các ví dụ trong bài dùng API ổn định của JDK 24 trở lên và đối chiếu theo Java SE 26. Không cần bật preview để sử dụng.

## 1. Khi nào phép biến đổi cần trạng thái?

Một phép biến đổi trung gian có trạng thái giữ lại thông tin từ phần tử trước để quyết định cách xử lý phần tử tiếp theo. Có thể nhận ra yêu cầu này qua một số dạng bài toán:

| Nhu cầu | Ví dụ | Kết quả mong muốn |
|---|---|---|
| Gom theo số lượng cố định | Chia 8 bản ghi thành các lô, mỗi lô 3 bản ghi | `[1,2,3]`, `[4,5,6]`, `[7,8]` |
| Nhìn lại một vùng dữ liệu gần nhất | Tính trung bình của 3 lần đo gần nhất | Cửa sổ trượt theo từng phần tử |
| Tích lũy nhưng vẫn giữ từng mốc | Theo dõi tổng tiền sau mỗi giao dịch | `10, 25, 18, 40` |
| Chỉ cần kết quả tổng hợp cuối cùng | Tính tổng hoặc ghép nội dung của toàn bộ nguồn | Một kết quả sau khi xử lý xong |
| Chuyển đổi nhiều phần tử bằng tác vụ có chi phí chờ | Gọi dịch vụ lấy chi tiết cho từng mã sản phẩm | Kết quả theo thứ tự nguồn, với giới hạn tác vụ đồng thời |

Có thể dùng vòng lặp và biến tạm để giải quyết từng bài toán. Tuy nhiên, khi phép biến đổi cần nằm giữa các bước của một Stream pipeline, cách đó thường buộc phải tách pipeline, thu thập dữ liệu vào collection trung gian hoặc viết một lớp xử lý riêng. `Stream.gather(...)` cho phép biểu diễn trực tiếp bước này như một intermediate operation.

### Vị trí của gather trong pipeline

~~~mermaid
flowchart LR
    A["Nguồn dữ liệu"] --> B["filter / map"]
    B --> C["gather(Gatherers...)"]
    C --> D["map / filter tiếp"]
    D --> E["Terminal operation"]
~~~

`gather` là một **stateful intermediate operation**: nó trả về một Stream mới và được thực thi khi terminal operation bắt đầu duyệt pipeline. Kết quả của Gatherer vẫn là một Stream nên có thể tiếp tục `map`, `filter`, `limit`, `toList` hoặc một terminal operation khác.

## 2. Năm phép biến đổi dựng sẵn

Các phép biến đổi được gọi qua lớp `Gatherers`:

~~~java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;
~~~

| API | Dạng biến đổi | Dữ liệu trạng thái dùng để làm gì? |
|---|---|---|
| `windowFixed(size)` | Nhiều phần tử thành một nhóm | Giữ phần tử cho đến khi đủ kích thước cửa sổ |
| `windowSliding(size)` | Nhiều phần tử thành các nhóm chồng lấp | Giữ vùng dữ liệu gần nhất và dịch cửa sổ sau mỗi phần tử |
| `fold(initial, folder)` | Nhiều phần tử thành một kết quả | Cập nhật một bộ tích lũy cho tới hết nguồn |
| `scan(initial, scanner)` | Mỗi phần tử tạo một kết quả tích lũy | Giữ giá trị tích lũy và phát ra từng prefix |
| `mapConcurrent(maxConcurrency, mapper)` | Mỗi phần tử tạo một kết quả | Điều phối các phép chuyển đổi đồng thời bằng virtual thread |

Bốn phép đầu tiên trực tiếp giải quyết bài toán gom nhóm hoặc tích lũy theo lịch sử phần tử. `mapConcurrent` là phép biến đổi dựng sẵn dành cho việc thực thi mapper đồng thời có giới hạn; nó không phải một bộ tích lũy prefix hay cửa sổ dữ liệu.

## 3. windowFixed: gom thành các cửa sổ cố định

`Gatherers.windowFixed(windowSize)` chia các phần tử theo thứ tự gặp thành các nhóm có kích thước cố định. Mỗi phần tử thuộc đúng một nhóm.

~~~java
List<List<Integer>> batches =
        Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
                .gather(Gatherers.windowFixed(3))
                .toList();

System.out.println(batches);
~~~

Kết quả:

~~~text
[[1, 2, 3], [4, 5, 6], [7, 8]]
~~~

Nhóm cuối có thể ít phần tử hơn kích thước đã yêu cầu. Nếu nguồn rỗng, không có cửa sổ nào được phát ra.

### Bài toán thực tế: xử lý giao dịch theo lô

Giả sử hệ thống nhận các mã giao dịch theo thứ tự và cần gửi từng lô 100 giao dịch đến một bước xử lý tiếp theo:

~~~java
List<List<Transaction>> batches =
        transactions.stream()
                .gather(Gatherers.windowFixed(100))
                .toList();
~~~

Mỗi phần tử của `batches` là một nhóm tối đa 100 giao dịch. Nếu muốn xử lý ngay từng lô, có thể đặt thao tác xử lý ở sau Gatherer thay vì giữ toàn bộ kết quả trong một danh sách:

~~~java
transactions.stream()
        .gather(Gatherers.windowFixed(100))
        .forEach(batch -> batchProcessor.process(batch));
~~~

Các danh sách cửa sổ do API phát ra là **unmodifiable**. Không gọi `add`, `remove` hoặc `clear` trên chúng. Nếu bước tiếp theo cần thay đổi danh sách, hãy tạo một bản sao có thể sửa đổi, chẳng hạn `new ArrayList<>(batch)`.

Tham số `windowSize` phải lớn hơn 0; giá trị nhỏ hơn 1 gây `IllegalArgumentException`. Tài liệu API cũng lưu ý các cửa sổ có thể được cấp phát liên tiếp và sớm vì lý do hiệu năng. Chọn kích thước cửa sổ lớn không cần thiết có thể làm tăng mức dùng bộ nhớ trong quá trình đánh giá.

## 4. windowSliding: cửa sổ trượt trên dữ liệu gần nhất

`Gatherers.windowSliding(windowSize)` tạo các nhóm chồng lấp. Khi có phần tử mới, cửa sổ bỏ phần tử cũ nhất và thêm phần tử mới vào cuối.

~~~java
List<List<Integer>> windows =
        Stream.of(1, 2, 3, 4, 5, 6)
                .gather(Gatherers.windowSliding(3))
                .toList();

System.out.println(windows);
~~~

Kết quả:

~~~text
[[1, 2, 3], [2, 3, 4], [3, 4, 5], [4, 5, 6]]
~~~

Với cửa sổ kích thước 3, mỗi kết quả kế tiếp dịch đi một phần tử. Nếu nguồn rỗng thì không có cửa sổ. Nếu tổng số phần tử của nguồn nhỏ hơn kích thước cửa sổ, API phát ra duy nhất một cửa sổ chứa toàn bộ phần tử hiện có.

### Bài toán thực tế: trung bình trượt của cảm biến

Một hệ thống giám sát có thể muốn làm mượt dữ liệu nhiệt độ bằng trung bình của ba lần đo gần nhất:

~~~java
record Reading(double temperature) {}

List<Double> movingAverages =
        Stream.of(20.0, 22.0, 21.0, 24.0, 23.0)
                .gather(Gatherers.windowSliding(3))
                .map(window -> window.stream()
                        .mapToDouble(Double::doubleValue)
                        .average()
                        .orElseThrow())
                .toList();

System.out.println(movingAverages);
~~~

Kết quả gần đúng:

~~~text
[21.0, 22.333333333333332, 22.666666666666668]
~~~

Mỗi cửa sổ được chuyển thành một giá trị trung bình bằng `map`. Bước tính toán này diễn ra sau khi Gatherer đã tạo nhóm, nên phần tính trung bình không cần tự quản lý lịch sử phần tử.

`windowSliding` cũng trả về các danh sách không thể sửa đổi. Tài liệu API không cam kết kiểu triển khai cụ thể hoặc khả năng tuần tự hóa của các danh sách này. Khi thu thập tất cả cửa sổ bằng `toList()`, cần tính đến việc terminal operation sẽ giữ lại toàn bộ các kết quả cửa sổ.

## 5. fold: tích lũy thành một kết quả cuối

`Gatherers.fold(initial, folder)` thực hiện phép tích lũy có thứ tự. Supplier `initial` tạo giá trị ban đầu; hàm `folder` nhận bộ tích lũy hiện tại và phần tử kế tiếp, sau đó trả về trạng thái mới.

~~~java
List<Integer> totals =
        Stream.of(10, 20, 30, 40)
                .gather(Gatherers.fold(
                        () -> 0,
                        (current, value) -> current + value
                ))
                .toList();

System.out.println(totals);
~~~

Kết quả:

~~~text
[100]
~~~

Nếu không có exception trong quá trình xử lý, `fold` chỉ phát ra một phần tử. Với nguồn rỗng, giá trị khởi tạo được phát ra như kết quả của phép fold:

~~~java
List<Integer> emptyTotal =
        Stream.<Integer>empty()
                .gather(Gatherers.fold(() -> 0, Integer::sum))
                .toList();

// [0]
~~~

### Dùng fold để xây dựng một báo cáo

Ví dụ ghép các dòng nhật ký thành một chuỗi:

~~~java
String report =
        Stream.of("started", "validated", "completed")
                .gather(Gatherers.fold(
                        StringBuilder::new,
                        (builder, event) -> builder
                                .append(event)
                                .append(System.lineSeparator())
                ))
                .map(StringBuilder::toString)
                .findFirst()
                .orElse("");

System.out.println(report);
~~~

Ở ví dụ này, `StringBuilder::new` tạo một bộ tích lũy mới cho mỗi lần thực thi Gatherer. Hàm `folder` cập nhật bộ tích lũy và trả lại chính đối tượng đó. Sau khi fold hoàn tất, kết quả được chuyển thành String rồi tiếp tục đi qua Stream pipeline.

`fold` phù hợp khi chỉ cần kết quả tổng hợp cuối cùng. Đây là phép biến đổi trung gian nên kết quả vẫn là một phần tử của Stream; có thể tiếp tục xử lý nó trước terminal operation. Nếu mục tiêu chỉ là lấy một giá trị cuối cùng và không cần một Stream ở giữa, hãy cân nhắc các terminal operation như `reduce` hoặc `collect`.

## 6. scan: phát ra từng giá trị tích lũy

`Gatherers.scan(initial, scanner)` cũng giữ một giá trị tích lũy, nhưng khác `fold` ở cách phát kết quả: sau mỗi phần tử đầu vào, nó phát ra giá trị tích lũy mới. Đây là phép **prefix scan**.

~~~java
List<Integer> runningTotals =
        Stream.of(10, -3, 5, 8)
                .gather(Gatherers.scan(
                        () -> 0,
                        Integer::sum
                ))
                .toList();

System.out.println(runningTotals);
~~~

Kết quả:

~~~text
[10, 7, 12, 20]
~~~

Giá trị ban đầu `0` được dùng để tính prefix đầu tiên, nhưng bản thân nó không được phát ra như một phần tử độc lập. Nguồn có 4 phần tử thì ví dụ tạo 4 giá trị tích lũy. Nếu nguồn rỗng, không có giá trị prefix nào được phát ra.

### Bài toán thực tế: số dư sau mỗi giao dịch

Với danh sách biến động số dư, có thể tạo chuỗi số dư sau từng giao dịch:

~~~java
List<Long> balances =
        Stream.of(500L, -120L, 80L, -30L)
                .gather(Gatherers.scan(
                        () -> 0L,
                        Long::sum
                ))
                .toList();

// [500, 380, 460, 430]
~~~

Đầu ra có thể tiếp tục được lọc hoặc chuyển đổi, ví dụ tìm các mốc số dư thấp hơn ngưỡng:

~~~java
List<Long> lowBalances =
        Stream.of(500L, -120L, 80L, -430L, 100L)
                .gather(Gatherers.scan(() -> 0L, Long::sum))
                .filter(balance -> balance < 100L)
                .toList();

// [30]
~~~

`scan` phù hợp cho dashboard, tiến độ xử lý, số dư, số lượng tích lũy và các phép tính mà mỗi trạng thái trung gian đều có ý nghĩa. Nếu chỉ cần tổng cuối cùng, `fold` tạo ít kết quả trung gian hơn.

## 7. mapConcurrent: chuyển đổi đồng thời có giới hạn

`Gatherers.mapConcurrent(maxConcurrency, mapper)` thực thi mapper đồng thời với số tác vụ tối đa được cấu hình, sử dụng virtual threads. API giữ thứ tự gặp của Stream trong kết quả, kể cả khi các tác vụ hoàn tất theo thứ tự khác nhau.

~~~java
List<ProductDetails> details =
        productIds.stream()
                .gather(Gatherers.mapConcurrent(
                        8,
                        catalogClient::fetchDetails
                ))
                .toList();
~~~

Ví dụ này giới hạn tối đa 8 phép lấy chi tiết sản phẩm đang được xử lý đồng thời. Nếu yêu cầu cho mã sản phẩm thứ ba hoàn tất trước yêu cầu thứ hai, kết quả phát ra vẫn theo thứ tự của `productIds`.

Phép biến đổi này hữu ích cho công việc có thời gian chờ như gọi HTTP, đọc dữ liệu từ dịch vụ khác hoặc truy vấn nguồn bên ngoài. Nó giúp tăng số yêu cầu đang chờ xử lý mà không cần tự xây dựng executor và hàng đợi tác vụ cho một bước map đơn giản.

Các điểm cần lưu ý:

- `maxConcurrency` phải lớn hơn 0; nếu nhỏ hơn 1, API ném `IllegalArgumentException`.
- Mapper không được là `null`.
- Kết quả giữ encounter order, không phải thứ tự hoàn tất tác vụ.
- Khi downstream không còn cần kết quả, các tác vụ đang chạy được thử hủy theo cơ chế best-effort.
- Nếu mapper hoàn tất bất thường cho một kết quả cần phát ra downstream, exception tương ứng được ném lại dưới dạng `RuntimeException`; các tác vụ còn lại sẽ được yêu cầu hủy.
- Giới hạn concurrency nên phù hợp với quota và khả năng chịu tải của dịch vụ đích.

Mapper có thể chạy đồng thời trên nhiều virtual thread. Tránh cập nhật một biến mutable dùng chung bên trong mapper nếu không có cơ chế đồng bộ phù hợp. Tốt hơn là để mỗi lần gọi mapper tạo và trả về kết quả riêng, sau đó dùng các bước Stream tiếp theo để tổng hợp.

## 8. Chọn đúng phép biến đổi

Có thể chọn nhanh theo dạng kết quả mong muốn:

| Câu hỏi | Dùng API |
|---|---|
| Cần chia dữ liệu thành các lô rời nhau? | `windowFixed(size)` |
| Cần các nhóm chồng lấp, nhìn lại N phần tử gần nhất? | `windowSliding(size)` |
| Chỉ cần một kết quả tích lũy cuối cùng? | `fold(initial, folder)` |
| Cần giá trị tích lũy sau từng phần tử? | `scan(initial, scanner)` |
| Cần gọi mapper đồng thời với số tác vụ giới hạn và giữ thứ tự kết quả? | `mapConcurrent(maxConcurrency, mapper)` |

### fold, scan và reduce khác nhau thế nào?

| API | Loại thao tác | Đầu ra |
|---|---|---|
| `Stream.reduce(...)` | Terminal operation | Một kết quả cuối, không còn Stream để nối tiếp |
| `Gatherers.fold(...)` | Stateful intermediate operation | Một phần tử tổng hợp trong Stream |
| `Gatherers.scan(...)` | Stateful intermediate operation | Một phần tử tích lũy cho mỗi phần tử đầu vào |

Nếu chỉ cần kết quả cuối cùng, terminal reduction thường đơn giản hơn. Nếu muốn đưa kết quả tổng hợp qua thêm các bước Stream, `fold` giữ nó trong pipeline. Nếu cần quan sát toàn bộ các mốc tích lũy, chọn `scan`.

## 9. Thứ tự, song song và bộ nhớ

### Thứ tự xử lý

Các phép cửa sổ dựa trên encounter order: thứ tự các phần tử mà nguồn Stream cung cấp. `fold` là phép tích lũy có thứ tự; `scan` tạo prefix theo thứ tự đó. Không đổi nguồn thành unordered nếu kết quả phụ thuộc vào lịch sử hoặc thứ tự phần tử.

`mapConcurrent` có thể chạy mapper đồng thời nhưng vẫn giữ encounter order ở đầu ra. Điều này giúp bước tiếp theo nhận kết quả theo thứ tự đầu vào trong khi các tác vụ có thể hoàn tất không theo thứ tự.

### Parallel Stream không tự động làm mọi Gatherer chạy song song

Một Gatherer có thể có trạng thái riêng, bộ tích lũy, hàm tích hợp phần tử, hàm kết hợp các trạng thái và hàm kết thúc. Để xử lý một Gatherer theo kiểu chia nguồn thành các phân vùng rồi hợp nhất, cần có combiner đúng ngữ nghĩa. Gatherer dùng combiner mặc định chỉ được đánh giá tuần tự. Vì vậy, việc gọi `parallel()` trên nguồn không bảo đảm mọi phép Gatherer sẽ được phân vùng và chạy song song.

`mapConcurrent` là trường hợp có cơ chế đồng thời riêng: mapper được thực thi bằng virtual threads với giới hạn `maxConcurrency`. Không cần biến toàn bộ Stream thành parallel stream chỉ để dùng giới hạn đồng thời này.

### Quản lý bộ nhớ

- `windowFixed` và `windowSliding` cần giữ dữ liệu để tạo cửa sổ; tránh chọn kích thước lớn hơn yêu cầu.
- Các cửa sổ được trả về là danh sách không thể sửa đổi. Không phụ thuộc vào kiểu triển khai hoặc khả năng serialize của chúng.
- Dùng `toList()` sẽ giữ toàn bộ kết quả trong bộ nhớ. Với nguồn lớn, cân nhắc xử lý từng cửa sổ ở downstream thay vì thu thập tất cả.
- `fold` chỉ phát một kết quả tổng hợp, còn `scan` phát kết quả cho từng phần tử. Nếu không cần lịch sử prefix, dùng `fold` để tránh giữ các giá trị tích lũy trung gian ở bước thu thập cuối.
- Với `mapConcurrent`, không đặt `maxConcurrency` quá cao so với quota dịch vụ, số kết nối hoặc bộ nhớ cần cho từng tác vụ.

## 10. Kết hợp Gatherer trong pipeline

Vì Gatherer là intermediate operation, có thể nối các bước trước và sau nó. Ví dụ: tạo cửa sổ 3 lần đo, tính trung bình mỗi cửa sổ rồi chỉ giữ các giá trị vượt ngưỡng:

~~~java
List<Reading> readings = List.of(
        new Reading(20.0), new Reading(22.0),
        new Reading(21.0), new Reading(24.0),
        new Reading(26.0)
);

List<Double> highAverages =
        readings.stream()
                .map(Reading::temperature)
                .gather(Gatherers.windowSliding(3))
                .map(window -> window.stream()
                        .mapToDouble(Double::doubleValue)
                        .average()
                        .orElseThrow())
                .filter(average -> average >= 23.0)
                .toList();
~~~

Nhiều Gatherer cũng có thể được ghép bằng `andThen` để tạo một Gatherer kết hợp. Ví dụ, nếu hai Gatherer có kiểu đầu ra/đầu vào tương thích, `first.andThen(second)` kết nối đầu ra của bước đầu vào bước sau. Cách ghép này diễn đạt một chuỗi biến đổi như một đơn vị, nhưng không thay đổi ý nghĩa trạng thái của từng bước.

## 11. Khi nào cần Gatherer tự định nghĩa?

Các phép dựng sẵn đáp ứng những nhu cầu phổ biến: cửa sổ cố định, cửa sổ trượt, tích lũy cuối, prefix scan và map đồng thời. Nếu bài toán cần quy tắc trạng thái khác, ví dụ loại bỏ phần tử trùng liên tiếp, phát kết quả khi gặp ranh giới nhóm hoặc dừng đọc nguồn khi đạt ngưỡng, có thể cần tự định nghĩa `Gatherer`.

Một Gatherer tự định nghĩa thường mô tả bốn thành phần:

| Thành phần | Vai trò |
|---|---|
| `initializer()` | Tạo trạng thái riêng cho một lần xử lý |
| `integrator()` | Nhận phần tử đầu vào, cập nhật trạng thái và có thể phát kết quả xuống downstream |
| `combiner()` | Hợp nhất hai trạng thái khi phép biến đổi hỗ trợ xử lý song song |
| `finisher()` | Phát kết quả còn lại hoặc thực hiện hành động cuối khi hết nguồn |

Integrator có thể trả về `false` để báo rằng không cần nhận thêm phần tử đầu vào. Điều này hỗ trợ short-circuit, nhưng cần thiết kế cẩn thận nếu nguồn hoặc pipeline có thể được chia phân vùng. Không tự viết Gatherer chỉ để thay thế một trong năm phép dựng sẵn đã đáp ứng đúng yêu cầu.

## 12. Checklist khi sử dụng

- [ ] Dùng JDK 24 trở lên; không bật preview cho Stream Gatherers.
- [ ] Xác định kết quả cần là nhóm rời nhau, cửa sổ trượt, tổng cuối, prefix hay phép map đồng thời.
- [ ] Chọn đúng kích thước cửa sổ và xử lý trường hợp nguồn rỗng hoặc ngắn hơn kích thước.
- [ ] Không sửa trực tiếp các danh sách cửa sổ do API trả về.
- [ ] Dùng Supplier để tạo trạng thái ban đầu mới cho mỗi lần đánh giá.
- [ ] Chọn `fold` khi cần kết quả tổng hợp cuối và `scan` khi cần từng mốc tích lũy.
- [ ] Không giả định `parallel()` tự động phân vùng mọi Gatherer; kiểm tra khả năng kết hợp trạng thái.
- [ ] Đặt `mapConcurrent` theo giới hạn dịch vụ đích và không chia sẻ mutable state thiếu đồng bộ trong mapper.
- [ ] Tránh thu thập tất cả cửa sổ hoặc kết quả lớn vào một collection khi có thể xử lý dần ở downstream.

## Tài liệu tham khảo

- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485)
- [Gatherers — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html)
- [Gatherer — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html)
- [Stream.gather — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer))
- [Package java.util.stream — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html)

