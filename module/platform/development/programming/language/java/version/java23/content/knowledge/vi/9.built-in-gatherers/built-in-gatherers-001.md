# Gatherer có sẵn trong Stream API

`Gatherer` mở rộng Stream API bằng cách cho phép một bước trung gian biến đổi luồng đầu vào thành luồng đầu ra. Một gatherer có thể giữ trạng thái giữa các phần tử, phát ra không hoặc nhiều kết quả cho mỗi phần tử, gom nhiều phần tử thành một kết quả, hoặc thực hiện hành động khi luồng đầu vào kết thúc. Java cung cấp sẵn năm gatherer thông dụng trong lớp `java.util.stream.Gatherers`.

Về lịch sử, Stream Gatherers ở trạng thái preview lần hai trong Java 23 (JEP 473) và được hoàn tất trong Java 24 (JEP 485). Vì vậy, khi phát triển trên Java 24 trở lên, hãy dùng API ổn định `Gatherer`, `Gatherers` và `Stream.gather()`; không cần bật `--enable-preview`. Dòng trạng thái trong metadata mô tả giai đoạn Java 23, còn các ví dụ dưới đây dùng API đã ổn định.

## Nhận biết ba thành phần

- `Gatherer<T, A, R>` mô tả phép biến đổi: `T` là kiểu phần tử đầu vào, `A` là kiểu trạng thái nội bộ (có thể ẩn bằng `?`), `R` là kiểu phần tử đầu ra.
- `Gatherers` là lớp tiện ích chứa các cài đặt có sẵn.
- `Stream.gather(Gatherer)` áp dụng gatherer như một thao tác trung gian trong pipeline. Kết quả vẫn là một `Stream`, nên có thể nối tiếp với `map`, `filter`, `toList` hoặc thao tác khác.

Ví dụ tối thiểu:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

List<List<Integer>> batches = Stream.of(10, 20, 30, 40, 50, 60, 70)
        .gather(Gatherers.windowFixed(3))
        .toList();

// [[10, 20, 30], [40, 50, 60], [70]]
```

## Năm gatherer có sẵn

### `windowFixed(int windowSize)` — chia thành các nhóm cố định

Gatherer này gom các phần tử theo thứ tự xuất hiện thành từng nhóm có tối đa `windowSize` phần tử. Nhóm cuối vẫn được phát ra dù không đủ kích thước; luồng rỗng không tạo nhóm nào.

```java
List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
        .gather(Gatherers.windowFixed(3))
        .toList();

// [[1, 2, 3], [4, 5, 6], [7, 8]]
```

Phù hợp khi cần chia dữ liệu thành lô để ghi theo batch, gửi từng nhóm đến một bước xử lý tiếp theo hoặc xử lý danh sách theo từng trang. `windowSize` phải lớn hơn 0; nếu không, phương thức ném `IllegalArgumentException`.

### `windowSliding(int windowSize)` — tạo cửa sổ trượt

Mỗi cửa sổ kế tiếp giữ lại các phần tử của cửa sổ trước, bỏ phần tử cũ nhất rồi thêm phần tử tiếp theo. Vì vậy, các cửa sổ có phần tử chồng lặp.

```java
List<List<Integer>> windows = Stream.of(10, 20, 30, 40, 50)
        .gather(Gatherers.windowSliding(3))
        .toList();

// [[10, 20, 30], [20, 30, 40], [30, 40, 50]]
```

Đây là lựa chọn phù hợp cho tính trung bình trượt, phân tích chuỗi sự kiện theo từng khoảng liên tiếp hoặc phát hiện xu hướng trên dữ liệu có thứ tự. Nếu luồng rỗng thì không có cửa sổ; nếu số phần tử ít hơn `windowSize`, gatherer tạo một cửa sổ chứa toàn bộ số phần tử hiện có. `windowSize` cũng phải lớn hơn 0.

### `fold(Supplier<R> initial, BiFunction<? super R, ? super T, ? extends R> folder)` — gộp toàn bộ luồng thành một kết quả

`fold` duy trì một giá trị tích lũy và cập nhật giá trị đó cho từng phần tử theo thứ tự gặp. Khi xử lý hoàn tất, gatherer phát ra một kết quả duy nhất. Nếu luồng đầu vào rỗng, giá trị khởi tạo được dùng làm kết quả.

```java
String path = Stream.of("orders", "2026", "11")
        .gather(Gatherers.fold(
                () -> "",
                (result, part) -> result.isEmpty()
                        ? part
                        : result + "/" + part))
        .findFirst()
        .orElse("");

// orders/2026/11
```

`fold` hữu ích khi phép gộp phụ thuộc thứ tự hoặc không thể định nghĩa hàm kết hợp (`combiner`) phù hợp. Vì đây là thao tác gộp theo thứ tự, không nên chọn nó với kỳ vọng tự động có lợi từ xử lý song song. Với phép tổng hợp đơn giản, kết hợp được và chỉ cần kết quả cuối, `Stream.reduce` hoặc `collect` thường diễn đạt ý định rõ hơn.

### `scan(Supplier<R> initial, BiFunction<? super R, ? super T, ? extends R> scanner)` — phát ra các giá trị tích lũy từng bước

`scan` cũng giữ giá trị tích lũy, nhưng khác `fold` ở chỗ nó phát ra kết quả sau mỗi phần tử đầu vào. Giá trị khởi tạo là điểm bắt đầu tính toán, không được phát ra riêng.

```java
List<Integer> runningTotals = Stream.of(120, 80, -30, 50)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList();

// [120, 200, 170, 220]
```

Có thể dùng `scan` để tính tổng lũy kế, số dư sau từng giao dịch, số lượng tích lũy hoặc trạng thái biến đổi qua từng sự kiện. Nếu cần cả giá trị ban đầu trong đầu ra, hãy chủ động thêm nó vào pipeline; `scan` chỉ phát ra kết quả sau khi xử lý từng phần tử.

### `mapConcurrent(int maxConcurrency, Function<? super T, ? extends R> mapper)` — ánh xạ đồng thời có giới hạn

`mapConcurrent` gọi hàm ánh xạ cho nhiều phần tử cùng lúc, tối đa `maxConcurrency` tác vụ đang chạy. API sử dụng virtual thread và vẫn giữ thứ tự gặp của stream trong các kết quả đầu ra, kể cả khi các tác vụ hoàn thành theo thứ tự khác nhau.

```java
// Giả sử profileService.load(userId) thực hiện I/O đồng bộ
// và trả về một đối tượng Profile.
List<Profile> profiles = userIds.stream()
        .gather(Gatherers.mapConcurrent(
                8,
                userId -> profileService.load(userId)))
        .toList();
```

Gatherer này phù hợp khi mỗi phần tử cần một thao tác chờ I/O độc lập, chẳng hạn gọi dịch vụ từ xa hoặc truy vấn dữ liệu, và ứng dụng cần giới hạn số tác vụ đồng thời. `maxConcurrency` phải lớn hơn 0. Đây là giới hạn số tác vụ chạy đồng thời, không phải giới hạn số yêu cầu mỗi giây; nếu hệ thống đích có quota theo thời gian, vẫn cần cơ chế điều tiết tốc độ riêng. Khi downstream không cần thêm kết quả, việc hủy tác vụ đang chạy chỉ được thực hiện theo nỗ lực tốt nhất. Nếu mapper phát sinh lỗi khi kết quả cần được chuyển xuống downstream, lỗi được ném lại dưới dạng `RuntimeException` và các tác vụ còn lại được hủy.

## Chọn gatherer theo mục tiêu

| Nhu cầu | Gatherer phù hợp | Đặc điểm đầu ra |
| --- | --- | --- |
| Chia dữ liệu thành các lô không chồng lặp | `windowFixed(n)` | Mỗi nhóm có tối đa `n` phần tử; nhóm cuối có thể ngắn hơn |
| Phân tích các đoạn liên tiếp có phần tử chồng lặp | `windowSliding(n)` | Mỗi cửa sổ dịch đi một phần tử |
| Tính một kết quả tổng hợp cuối cùng theo thứ tự | `fold(initial, folder)` | Một phần tử kết quả |
| Theo dõi giá trị tích lũy sau từng phần tử | `scan(initial, scanner)` | Một kết quả cho mỗi phần tử đầu vào |
| Ánh xạ nhiều phần tử bằng tác vụ đồng thời có giới hạn | `mapConcurrent(limit, mapper)` | Một kết quả cho mỗi phần tử, giữ thứ tự stream |

Không cần dùng gatherer cho phép biến đổi đơn giản đã có thao tác chuyên biệt như `map`, `filter`, `flatMap` hoặc `limit`. Các thao tác sẵn có thường thể hiện ý định trực tiếp hơn.

## Kết hợp gatherer và các lưu ý khi dùng

Có thể nối nhiều bước bằng cách gọi `gather` liên tiếp hoặc kết hợp hai gatherer bằng `andThen`. Hai cách dưới đây tương đương về mặt kết nối pipeline:

```java
stream.gather(first).gather(second);
stream.gather(first.andThen(second));
```

Một số điểm cần kiểm tra khi đưa vào ứng dụng:

- Các danh sách do `windowFixed` và `windowSliding` phát ra là danh sách không thể thay đổi. Nếu cần chỉnh sửa một cửa sổ, hãy tạo bản sao, ví dụ `new java.util.ArrayList<>(window)`.
- Tài liệu API lưu ý các cửa sổ có thể được cấp phát liền nhau và sớm để tối ưu hiệu năng. Kích thước cửa sổ quá lớn có thể tiêu thụ nhiều bộ nhớ trong thời gian đánh giá pipeline.
- `windowFixed`, `windowSliding` và `mapConcurrent` đều yêu cầu tham số kích thước hoặc giới hạn lớn hơn 0; kiểm tra giá trị cấu hình trước khi dựng pipeline nếu giá trị đến từ bên ngoài.
- `Supplier` khởi tạo nên tạo giá trị ban đầu mới cho mỗi lần đánh giá pipeline. Tránh trả về cùng một đối tượng mutable dùng chung giữa các lần chạy.
- `mapConcurrent` giữ thứ tự kết quả theo thứ tự đầu vào. Nếu chỉ quan tâm thời điểm hoàn thành và không cần thứ tự đó, hãy cân nhắc một thiết kế xử lý đồng thời khác phù hợp yêu cầu thay vì giả định gatherer sẽ phát kết quả theo thứ tự hoàn thành.
- Không suy luận rằng gọi `parallel()` sẽ làm mọi gatherer chạy song song. Khả năng song song phụ thuộc vào cách gatherer được cài đặt và hàm kết hợp trạng thái; riêng `mapConcurrent` đã cung cấp cơ chế đồng thời có giới hạn cho mapper.

## Tài liệu tham khảo

- [Gatherers — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html): chữ ký, hành vi và giới hạn của năm gatherer có sẵn.
- [Gatherer — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html): mô hình trạng thái, tích hợp, kết hợp và kết thúc của một gatherer.
- [Stream Gatherers — Java SE 25 Developer's Guide](https://docs.oracle.com/en/java/javase/25/core/stream-gatherers.html): ví dụ sử dụng các gatherer có sẵn và kết hợp pipeline.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485): trạng thái hoàn tất tính năng trong Java 24.
- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473): giai đoạn preview lần hai trong Java 23.
