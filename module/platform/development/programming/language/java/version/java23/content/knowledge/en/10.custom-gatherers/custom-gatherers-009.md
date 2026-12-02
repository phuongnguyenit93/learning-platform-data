# Ghép các Gatherer bằng `andThen`

`Gatherer.andThen` cho phép nối đầu ra của một gatherer vào đầu vào của gatherer tiếp theo, tạo thành một phép biến đổi nhiều giai đoạn. Cách ghép này hữu ích khi mỗi giai đoạn có một trách nhiệm riêng, chẳng hạn chuẩn hóa dữ liệu, lọc phần tử, tính giá trị tích lũy rồi định dạng kết quả.

Stream Gatherers xuất hiện dưới dạng preview trước khi được hoàn tất trong Java 24 qua JEP 485. Vì vậy, `Gatherer.andThen` và `Stream.gather()` là API ổn định từ Java 24; trên JDK 24 trở lên không cần bật `--enable-preview`. Khi học nội dung Java 23, cần nhớ rằng API khi đó còn là preview, còn ví dụ hiện tại nên dùng bản ổn định của JDK đang triển khai.

## 1. Cú pháp và ý nghĩa kiểu dữ liệu

Chữ ký phương thức trong Java SE 27:

```java
default <RR> Gatherer<T, ?, RR> andThen(
        Gatherer<? super R, ?, ? extends RR> that)
```

Với `Gatherer<T, A, R>`:

- `T` là kiểu phần tử đầu vào của gatherer thứ nhất.
- `A` là kiểu trạng thái nội bộ của gatherer; thường được ẩn bằng `?` khi khai báo biến.
- `R` là kiểu đầu ra của gatherer thứ nhất và phải tương thích với kiểu đầu vào của gatherer tiếp theo.
- `RR` là kiểu đầu ra cuối cùng sau khi áp dụng gatherer thứ hai.

`andThen` kết nối đầu ra của gatherer hiện tại vào đầu vào của `that`. Thứ tự xử lý đi từ trái sang phải: gatherer bên trái chạy trước, gatherer bên phải nhận những phần tử mà bước trước thực sự phát ra. Không mặc định mỗi đầu vào tạo đúng một đầu ra: gatherer thứ nhất có thể lọc bỏ, phát nhiều phần tử hoặc giữ dữ liệu trong state để phát muộn hơn khi đủ điều kiện hay khi finisher chạy. Giai đoạn sau chỉ xử lý các phần tử được phát ra từ giai đoạn trước.

Ví dụ tổng quát:

```java
Gatherer<T, ?, R> first = ...;
Gatherer<R, ?, U> second = ...;
Gatherer<T, ?, U> combined = first.andThen(second);
```

Kiểu đầu ra `R` của `first` phải phù hợp với kiểu đầu vào của `second`. Có thể dùng wildcard để chấp nhận kiểu cha/con tương thích theo chữ ký API, nhưng không thể ghép tùy ý hai gatherer có kiểu dữ liệu không liên quan.

## 2. Ví dụ tự tạo hai gatherer rồi ghép lại

Giả sử ứng dụng nhận tên khách hàng từ file hoặc API. Ta muốn bỏ khoảng trắng ở hai đầu, bỏ chuỗi rỗng, rồi thêm nhãn trước khi gửi xuống bước tiếp theo. Tách hai thao tác thành hai gatherer giúp mỗi bước có thể tái sử dụng độc lập.

```java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class ComposeGatherersExample {
    public static void main(String[] args) {
        Gatherer<String, ?, String> normalizeAndFilter =
                Gatherer.<String, String>of((unused, raw, downstream) -> {
                    String value = raw.strip();
                    return value.isEmpty() || downstream.push(value);
                });

        Gatherer<String, ?, String> addLabel =
                Gatherer.<String, String>of((unused, value, downstream) ->
                        downstream.push("customer:" + value));

        Gatherer<String, ?, String> prepareCustomer =
                normalizeAndFilter.andThen(addLabel);

        List<String> result = Stream.of(" An ", "   ", " Bình ")
                .gather(prepareCustomer)
                .toList();

        System.out.println(result);
    }
}
```

Kết quả:

```text
[customer:An, customer:Bình]
```

Trong gatherer đầu tiên, `strip()` chuẩn hóa chuỗi. Nếu chuỗi rỗng, integrator trả `true` để tiếp tục nhận phần tử tiếp theo nhưng không phát gì xuống downstream. Nếu chuỗi có nội dung, `downstream.push(value)` phát giá trị đã chuẩn hóa; giá trị boolean trả về từ `push` được chuyển tiếp để tôn trọng yêu cầu dừng của downstream. Gatherer thứ hai chỉ thêm tiền tố cho những chuỗi đã qua bước đầu.

Hai gatherer đều được tạo bằng `Gatherer.of` dạng stateless. Chúng không giữ trạng thái giữa các phần tử. Với gatherer cần ghi nhớ dữ liệu, có thể dùng các overload `Gatherer.of(...)` có `initializer`, `combiner` và `finisher`, hoặc `Gatherer.ofSequential(...)` nếu chỉ hỗ trợ xử lý tuần tự.

## 3. Ghép các gatherer có sẵn: `scan` rồi `fold`

Không chỉ gatherer tự tạo mới có thể ghép. Có thể kết hợp các gatherer có sẵn trong `Gatherers` để tạo pipeline nhiều giai đoạn. Ví dụ, `scan` tạo tổng lũy kế sau từng phần tử, sau đó `fold` nối các tổng thành một chuỗi duy nhất:

```java
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

Gatherer<Integer, ?, Integer> runningTotals =
        Gatherers.scan(() -> 100, Integer::sum);

Gatherer<Integer, ?, String> joinTotals =
        Gatherers.fold(
                () -> "",
                (result, value) -> result.isEmpty()
                        ? Integer.toString(value)
                        : result + ";" + value);

String summary = Stream.of(1, 2, 3, 4, 5, 6, 7, 8, 9)
        .gather(runningTotals.andThen(joinTotals))
        .findFirst()
        .orElse("");

System.out.println(summary);
```

Kết quả:

```text
101;103;106;110;115;121;128;136;145
```

`scan` bắt đầu từ `100` và phát một tổng lũy kế sau mỗi phần tử. `fold` nhận các tổng đó theo thứ tự, gộp thành một chuỗi và phát một kết quả khi hoàn tất. Vì `fold` là gatherer many-to-one, dùng `findFirst()` để lấy kết quả đơn; `toList()` cũng được nếu muốn nhận danh sách có tối đa một phần tử.

## 4. `andThen` tương đương với nhiều lần gọi `Stream.gather`

Hai cách viết sau có cùng ý nghĩa về mặt xử lý:

```java
Stream.of(1, 2, 3, 4, 5)
        .gather(runningTotals)
        .gather(joinTotals)
        .findFirst();
```

```java
Stream.of(1, 2, 3, 4, 5)
        .gather(runningTotals.andThen(joinTotals))
        .findFirst();
```

Cách thứ nhất thể hiện rõ từng giai đoạn ngay trong stream pipeline. Cách thứ hai đóng gói các giai đoạn thành một gatherer có thể đặt tên, truyền vào phương thức khác hoặc tái sử dụng ở nhiều pipeline. Chọn cách viết theo nhu cầu đọc hiểu và tái sử dụng của ứng dụng.

Có thể nối nhiều hơn hai gatherer bằng cách gọi `andThen` liên tiếp:

```java
Gatherer<T, ?, FinalResult> pipeline =
        validate.andThen(normalize)
                .andThen(enrich)
                .andThen(toResult);
```

Kiểu đầu ra của mỗi bước phải tương thích với kiểu đầu vào của bước kế tiếp. Nếu chuỗi ghép dài, nên đặt tên cho các giai đoạn hoặc tách thành các biến có kiểu rõ ràng để dễ kiểm tra lỗi generic và hiểu luồng dữ liệu.

## 5. Trạng thái, finisher và dừng sớm

Mỗi gatherer vẫn giữ trách nhiệm riêng đối với trạng thái của nó:

- Gatherer có trạng thái dùng initializer để tạo trạng thái cho lần đánh giá pipeline.
- Integrator nhận đầu vào của giai đoạn đó, cập nhật trạng thái và có thể phát ra không, một hoặc nhiều phần tử.
- Finisher của một giai đoạn có thể phát thêm phần tử khi upstream kết thúc; các phần tử đó tiếp tục được chuyển vào giai đoạn kế tiếp trước khi pipeline hoàn tất bước finisher tương ứng ở phía sau.
- Nếu downstream báo không cần thêm dữ liệu, tín hiệu dừng được truyền qua pipeline theo hợp đồng của Gatherer.

Vì vậy, ghép hai gatherer không đồng nghĩa với việc gộp hai biến trạng thái thành một biến. Mỗi giai đoạn vẫn có trạng thái và vòng đời riêng. Khi viết gatherer tùy biến, không chia sẻ hoặc giữ tham chiếu tới state hay `Gatherer.Downstream` ngoài thời gian gọi hàm mà API cho phép.

Hãy chú ý gatherer có finisher. Ví dụ `windowFixed` có thể phát cửa sổ cuối cùng chưa đủ kích thước khi đầu vào kết thúc; nếu ghép thêm gatherer xử lý danh sách, gatherer sau cũng cần nhận cửa sổ cuối đó. Khi kiểm thử pipeline ghép, cần có trường hợp stream rỗng, một phần tử, đủ một nhóm và nhóm cuối chưa đầy để kiểm tra cả đường xử lý thông thường lẫn finisher.

## 6. `andThen` không tự bật xử lý song song

`andThen` chỉ mô tả cách nối các phép biến đổi. Nó không tự biến một gatherer tuần tự thành gatherer có thể xử lý song song. Khả năng chạy song song phụ thuộc vào cách từng gatherer được xây dựng, đặc biệt là `combiner`:

- Gatherer dùng `defaultCombiner()` chỉ được đánh giá tuần tự, kể cả khi stream có gọi `parallel()`.
- Gatherer có combiner tùy chỉnh có thể hỗ trợ xử lý song song nếu việc chia partition và kết hợp trạng thái được định nghĩa đúng.
- Không nên giả định ghép hai gatherer sẽ tự tạo ra một chiến lược song song hiệu quả. Hãy đọc hợp đồng của từng gatherer và đo hiệu năng với dữ liệu thực tế.

Ngoài ra, API không cam kết rằng dùng `andThen` luôn nhanh hơn gọi `.gather(first).gather(second)`. Một implementation của Stream có thể nhận biết các gatherer liên tiếp và kết hợp chúng thành một thao tác fused, nhưng việc tối ưu này không bắt buộc. Hãy dùng `andThen` để biểu đạt quan hệ giữa các bước; chỉ kết luận về hiệu năng sau khi đo benchmark.

## 7. Khi nào nên ghép và khi nào nên giữ pipeline tách rời?

| Tình huống | Cách viết nên cân nhắc | Lý do |
| --- | --- | --- |
| Hai bước thường luôn đi cùng nhau và tạo thành một phép biến đổi có tên | `first.andThen(second)` | Đóng gói thành một gatherer có thể tái sử dụng |
| Muốn người đọc nhìn thấy rõ từng giai đoạn trong một pipeline ngắn | `.gather(first).gather(second)` | Dễ lần theo kiểu dữ liệu và kết quả từng bước |
| Một bước chỉ là ánh xạ hoặc lọc đơn giản | `map` hoặc `filter` | API Stream chuẩn ngắn gọn hơn |
| Cần bước biến đổi phức tạp với trạng thái, buffering hoặc finisher | Gatherer tùy biến rồi ghép bằng `andThen` | Có thể mô hình hóa thao tác không phù hợp với `map`/`filter` |
| Cần xử lý song song | Kiểm tra combiner của từng gatherer trước | `andThen` không tự tạo khả năng parallel |

Không cần tạo gatherer chỉ để bọc một lệnh `map` hoặc `filter` đơn giản. Gatherer phát huy giá trị khi một giai đoạn cần trạng thái, phát nhiều kết quả, gom nhiều đầu vào thành một kết quả, hoặc thực hiện hành động khi kết thúc luồng. Ghép gatherer giúp chia logic thành các bước nhỏ mà vẫn giữ được khả năng kết hợp trong Stream API.

## 8. Lỗi thường gặp khi dùng `andThen`

- **Ghép sai kiểu:** đầu ra của bước trước không tương thích với đầu vào bước sau. Hãy khai báo kiểu `Gatherer<T, ?, R>` rõ ràng ở các điểm ghép để compiler chỉ ra lỗi sớm.
- **Đảo thứ tự:** `a.andThen(b)` có nghĩa là `a` chạy trước rồi đến `b`, không phải ngược lại.
- **Hiểu nhầm số lượng đầu ra:** một gatherer có thể lọc bỏ hoặc phát nhiều phần tử; gatherer sau nhận đầu ra thực tế của bước trước chứ không mặc định nhận đúng một phần tử cho mỗi đầu vào ban đầu.
- **Bỏ qua finisher:** dữ liệu được phát ở cuối stream cũng phải đi qua các bước sau; hãy kiểm thử cửa sổ cuối hoặc dữ liệu được flush khi hoàn tất.
- **Cho rằng andThen tự song song hóa:** kiểm tra combiner của các gatherer; default combiner chỉ cho phép chạy tuần tự.
- **Kỳ vọng chắc chắn có tối ưu fusion:** không suy ra hiệu năng từ cách viết; đo benchmark nếu hiệu năng là yêu cầu quan trọng.
- **Truyền `null`:** `andThen(null)` ném `NullPointerException`; khởi tạo và kiểm tra cấu hình gatherer trước khi dựng pipeline.

## Tài liệu tham khảo

- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html): chữ ký, kiểu generic và hợp đồng của `andThen`.
- [Stream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html): phương thức `gather` áp dụng một gatherer vào stream.
- [Gatherers — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html): các gatherer có sẵn như `scan` và `fold`.
- [Stream Gatherers — Java SE 25 Developer's Guide](https://docs.oracle.com/en/java/javase/25/core/stream-gatherers.html): ví dụ ghép gatherer bằng `andThen` và cách viết tương đương với nhiều lần gọi `gather`.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485): trạng thái hoàn tất Stream Gatherers trong Java 24.
