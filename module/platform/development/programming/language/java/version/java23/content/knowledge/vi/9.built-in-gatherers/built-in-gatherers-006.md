# Cửa sổ trượt bằng `Gatherers.windowSliding`

> Phạm vi áp dụng: JDK 24 trở lên. Stream Gatherers được hoàn tất theo JEP 485 trong Java 24. Trên JDK 25–27, `Stream.gather(...)` và `Gatherers.windowSliding(...)` là API ổn định, không cần bật `--enable-preview`.

`Gatherers.windowSliding(int windowSize)` chia các phần tử của một stream thành những cửa sổ có phần tử chồng lấp. Sau cửa sổ đầu tiên, mỗi cửa sổ kế tiếp bỏ phần tử cũ nhất của cửa sổ trước rồi nhận thêm phần tử tiếp theo từ stream. Gatherer giữ thứ tự gặp phần tử (*encounter order*) và phát ra một `Stream<List<T>>` để các bước tiếp theo tiếp tục xử lý.

Đây là cách phù hợp để tính trung bình trượt, phát hiện xu hướng qua các mẫu liên tiếp, so sánh những nhóm giao dịch liền kề hoặc phân tích chuỗi sự kiện theo số lượng phần tử. Kích thước cửa sổ được tính theo số phần tử, không phải theo thời gian.

## 1. Cách hoạt động

Ví dụ có tám số và kích thước cửa sổ là ba:

```java
Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
      .gather(Gatherers.windowSliding(3))
      .toList();
```

Kết quả:

```text
[[1, 2, 3],
 [2, 3, 4],
 [3, 4, 5],
 [4, 5, 6],
 [5, 6, 7],
 [6, 7, 8]]
```

Các cửa sổ liên tiếp chia sẻ hai phần tử. Khi chuyển từ `[1, 2, 3]` sang `[2, 3, 4]`, phần tử `1` rời cửa sổ và phần tử `4` được thêm vào. Quá trình tiếp tục cho đến khi không còn phần tử mới.

`windowSliding` là một intermediate operation nhiều đầu vào – nhiều đầu ra (*many-to-many*). Nó không kết thúc pipeline. Các thao tác như `map`, `filter`, `toList` hoặc `forEach` vẫn có thể nối tiếp sau `gather(...)`.

## 2. Ví dụ chạy hoàn chỉnh

Ví dụ sau chạy trực tiếp trên JDK 24 trở lên:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class SlidingWindowDemo {
    public static void main(String[] args) {
        List<List<Integer>> windows = Stream.of(10, 20, 30, 40, 50)
                .gather(Gatherers.windowSliding(3))
                .toList();

        windows.forEach(System.out::println);
    }
}
```

Kết quả:

```text
[10, 20, 30]
[20, 30, 40]
[30, 40, 50]
```

Kiểu dữ liệu của pipeline thay đổi theo từng bước:

| Biểu thức | Kiểu kết quả |
| --- | --- |
| `Stream.of(10, 20, 30, 40, 50)` | `Stream<Integer>` |
| `.gather(Gatherers.windowSliding(3))` | `Stream<List<Integer>>` |
| `.toList()` | `List<List<Integer>>` |

Tham số `3` yêu cầu cửa sổ có tối đa ba phần tử. Với nguồn có ít nhất ba phần tử, mỗi cửa sổ được phát ra sau khi đã nhận đủ ba phần tử. Mỗi lần nhận thêm một phần tử, cửa sổ trượt đi một vị trí.

## 3. Xử lý stream rỗng và stream ngắn hơn cửa sổ

`windowSliding` có hành vi cụ thể ở các trường hợp biên:

| Đầu vào | `windowSize` | Kết quả |
| --- | ---: | --- |
| Stream rỗng | `3` | Không có cửa sổ: `[]` |
| `[10, 20]` | `3` | Một cửa sổ chứa tất cả phần tử: `[[10, 20]]` |
| `[10, 20, 30]` | `3` | Một cửa sổ đủ kích thước: `[[10, 20, 30]]` |
| `[10, 20, 30, 40]` | `3` | Hai cửa sổ: `[[10, 20, 30], [20, 30, 40]]` |
| `[10, 20, 30]` | `1` | Mỗi phần tử là một cửa sổ riêng |

Nếu stream không rỗng và có ít phần tử hơn `windowSize`, gatherer phát ra đúng một cửa sổ ngắn chứa toàn bộ phần tử. Khi stream có ít nhất `windowSize` phần tử, các cửa sổ có đủ kích thước và trượt từng vị trí; gatherer không phát thêm các cửa sổ đuôi ngắn sau cửa sổ đầy đủ cuối cùng.

Tham số phải lớn hơn hoặc bằng `1`. Nếu `windowSize` nhỏ hơn `1`, phương thức ném `IllegalArgumentException` ngay khi tạo gatherer.

## 4. Tính số cửa sổ

Gọi `n` là số phần tử đầu vào và `k` là `windowSize` hợp lệ. Số cửa sổ được phát ra là:

\[
W(n,k)=
\begin{cases}
0 & n=0 \\
1 & 0<n<k \\
n-k+1 & n\ge k
\end{cases}
\]

Ví dụ, với `n = 8` và `k = 3`, có `8 - 3 + 1 = 6` cửa sổ. Với `n = 2` và `k = 3`, chỉ có một cửa sổ ngắn chứa hai phần tử.

Đối với stream vô hạn, số cửa sổ cũng vô hạn nếu pipeline tiếp tục tiêu thụ toàn bộ nguồn. Có thể đặt một thao tác short-circuit như `limit(...)` ở sau `gather(...)` để chỉ lấy số cửa sổ cần thiết:

```java
List<List<Long>> firstFiveWindows = Stream.iterate(1L, n -> n + 1)
        .gather(Gatherers.windowSliding(3))
        .limit(5)
        .toList();
```

Pipeline này chỉ cần phát năm cửa sổ đầu tiên. `limit` đặt sau `gather` giới hạn số cửa sổ đầu ra; nếu đặt `limit` trước `gather`, nó sẽ giới hạn số phần tử đầu vào và do đó thay đổi cả số cửa sổ có thể tạo ra.

## 5. So sánh với `Gatherers.windowFixed`

`windowFixed` và `windowSliding` đều gom phần tử theo thứ tự gặp thành các `List`, nhưng cách di chuyển cửa sổ khác nhau:

| Đặc điểm | `windowFixed(3)` | `windowSliding(3)` |
| --- | --- | --- |
| Cách chia | Các nhóm không chồng lấp | Các nhóm chồng lấp, trượt một phần tử mỗi lần |
| Phần tử được dùng lại | Không | Có, hai phần tử cuối của cửa sổ trước tiếp tục nằm trong cửa sổ sau |
| Đầu vào `1..8` | `[[1,2,3], [4,5,6], [7,8]]` | `[[1,2,3], [2,3,4], [3,4,5], [4,5,6], [5,6,7], [6,7,8]]` |
| Nhóm cuối khi nguồn dài hơn kích thước | Có thể ngắn hơn `windowSize` | Không phát cửa sổ đuôi ngắn |

Chọn `windowFixed` khi cần chia dữ liệu thành các lô độc lập, chẳng hạn gửi từng nhóm bản ghi theo batch. Chọn `windowSliding` khi mỗi kết quả cần ngữ cảnh của những phần tử liền trước, chẳng hạn tính trung bình trượt hoặc so sánh xu hướng qua các khoảng liên tiếp.

## 6. Tính trung bình trượt

Sau khi tạo các cửa sổ, có thể dùng `map` để biến mỗi cửa sổ thành một giá trị tổng hợp. Ví dụ tính trung bình của ba lần đo liên tiếp:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class MovingAverageDemo {
    public static void main(String[] args) {
        List<Double> averages = Stream.of(10.0, 20.0, 30.0, 40.0, 50.0)
                .gather(Gatherers.windowSliding(3))
                .filter(window -> window.size() == 3)
                .map(window -> window.stream()
                        .mapToDouble(Double::doubleValue)
                        .average()
                        .orElseThrow())
                .toList();

        System.out.println(averages);
    }
}
```

Kết quả:

```text
[20.0, 30.0, 40.0]
```

`filter(window -> window.size() == 3)` bảo đảm chỉ tính trung bình trên cửa sổ đủ ba phần tử. Với ví dụ này, nguồn có nhiều phần tử hơn kích thước cửa sổ nên tất cả cửa sổ đều đầy đủ; bộ lọc trở nên hữu ích khi nguồn có thể ngắn hơn cửa sổ hoặc khi pipeline có thể nhận dữ liệu không đồng nhất.

## 7. Kết hợp với các thao tác Stream khác

Các intermediate operation có thể đặt trước hoặc sau `gather`, nhưng vị trí của chúng làm thay đổi dữ liệu mà cửa sổ nhìn thấy.

**Lọc trước khi tạo cửa sổ:**

```java
List<List<Integer>> positiveWindows = Stream.of(-2, 1, 2, -1, 3, 4, 5)
        .filter(value -> value > 0)
        .gather(Gatherers.windowSliding(2))
        .toList();
```

Kết quả là `[[1, 2], [2, 3], [3, 4], [4, 5]]`. Cửa sổ được tạo từ chuỗi sau lọc `[1, 2, 3, 4, 5]`; những số âm không tham gia vào bất kỳ cửa sổ nào.

**Lọc sau khi tạo cửa sổ:**

```java
List<List<Integer>> windowsWithoutSmallValues = Stream.of(-2, 1, 2, -1, 3, 4, 5)
        .gather(Gatherers.windowSliding(2))
        .filter(window -> window.stream().allMatch(value -> value > 0))
        .toList();
```

Ở đây cửa sổ được tạo từ toàn bộ chuỗi đầu vào trước. Sau đó pipeline chỉ giữ các cửa sổ mà mọi phần tử đều dương. Kết quả là `[[1, 2], [3, 4], [4, 5]]`.

Có thể nối `map`, `filter`, `distinct` hoặc một gatherer khác sau `windowSliding` tùy bài toán. Hãy đặt từng thao tác tại vị trí tương ứng với ý nghĩa dữ liệu: lọc trước nếu phần tử không hợp lệ không được tham gia cửa sổ; lọc sau nếu cần tạo cửa sổ trên chuỗi gốc rồi đánh giá từng nhóm.

## 8. Tính bất biến của danh sách cửa sổ

Mỗi `List<T>` do `windowSliding` phát ra là danh sách không thể sửa đổi. Gọi phương thức thay đổi như `add`, `remove`, `set` hoặc `clear` trên cửa sổ sẽ ném `UnsupportedOperationException`.

```java
var windows = Stream.of(1, 2, 3, 4)
        .gather(Gatherers.windowSliding(2))
        .toList();

var firstWindow = windows.get(0);
// firstWindow.add(99); // UnsupportedOperationException

var mutableCopy = new java.util.ArrayList<>(firstWindow);
mutableCopy.add(99);     // Hợp lệ: đang sửa bản sao riêng
```

`Stream.toList()` cũng trả về danh sách ngoài không thể sửa đổi. Nếu cần sửa một cửa sổ, hãy tạo bản sao bằng `new ArrayList<>(window)`. Danh sách không thể sửa đổi chỉ bảo vệ cấu trúc danh sách; nó không làm cho các đối tượng nằm bên trong trở thành bất biến. Nếu phần tử là một object có trạng thái mutable, mã vẫn có thể thay đổi trạng thái của object đó thông qua tham chiếu.

Javadoc không cam kết kiểu triển khai cụ thể hoặc khả năng tuần tự hóa của các danh sách cửa sổ. Vì vậy, không ép kiểu kết quả về một implementation như `ArrayList` và không dựa vào chi tiết nội bộ của danh sách.

## 9. Thứ tự dữ liệu và lưu ý hiệu năng

Các cửa sổ là nhóm phần tử theo *encounter order*. Với nguồn có thứ tự như `List.stream()` hoặc `Stream.of(...)`, thứ tự phần tử trong cửa sổ và thứ tự các cửa sổ phản ánh thứ tự nguồn. Nếu nguồn không có thứ tự gặp được xác định hoặc pipeline chủ động bỏ ràng buộc thứ tự bằng `unordered()`, không nên giả định ý nghĩa thời gian hay vị trí của cửa sổ.

Một cửa sổ trượt là cửa sổ theo số lượng phần tử. `windowSliding(5)` lấy năm phần tử liên tiếp theo encounter order; nó không có nghĩa là năm giây, năm phút hoặc năm ngày. Với dữ liệu có timestamp không đều, cần kiểm tra timestamp hoặc xây dựng logic cửa sổ theo thời gian phù hợp với nghiệp vụ.

Javadoc lưu ý rằng vì lý do hiệu năng, các cửa sổ có thể được cấp phát liền kề và sớm (*contiguously and eagerly*). Chọn kích thước cửa sổ lớn cho stream nhỏ có thể sử dụng nhiều bộ nhớ trong thời gian đánh giá thao tác. Nên chọn `windowSize` vừa đủ cho bài toán và tránh giữ toàn bộ kết quả nếu chỉ cần xử lý từng cửa sổ trong một terminal operation như `forEach`.

Ngoài ra:

- `windowSize` phải lớn hơn `0`; kiểm tra cấu hình trước khi tạo pipeline nếu kích thước đến từ người dùng hoặc file cấu hình.
- Các cửa sổ chồng lấp nên cùng một phần tử có thể xuất hiện trong nhiều kết quả. Không cập nhật trạng thái nghiệp vụ nhiều lần chỉ vì một phần tử xuất hiện trong các cửa sổ khác nhau.
- Nguồn và các intermediate operation trước `gather` quyết định số phần tử thực tế đi vào cửa sổ. Hãy tính cửa sổ sau khi đã áp dụng đúng bước lọc và sắp xếp cần thiết.
- Nếu chỉ cần nhóm không chồng lấp, dùng `windowFixed`; nếu cần cửa sổ theo khoảng thời gian thực, cần logic dựa trên timestamp thay vì chỉ dựa trên số phần tử.

## 10. Trạng thái theo phiên bản Java

| JDK | JEP | Trạng thái Stream Gatherers |
| --- | --- | --- |
| 22 | [JEP 461](https://openjdk.org/jeps/461) | Preview lần 1 |
| 23 | [JEP 473](https://openjdk.org/jeps/473) | Preview lần 2 |
| 24 | [JEP 485](https://openjdk.org/jeps/485) | Tính năng ổn định; `Gatherers` và `Stream.gather` được đưa vào Java SE API |
| 25–27 | — | Tiếp tục là API ổn định, không cần `--enable-preview` |

Vì module học các cải tiến xuất hiện quanh Java 23, cần nhớ rằng Gatherers ở Java 23 vẫn là preview. Mốc áp dụng ổn định là JDK 24. Với ứng dụng hiện đại, hãy đặt JDK mục tiêu từ 24 trở lên để sử dụng API chính thức và tránh phụ thuộc vào bản preview của JDK 22/23.

## Tài liệu tham khảo

- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485)
- [JEP 473 — Stream Gatherers (Second Preview), JDK 23](https://openjdk.org/jeps/473)
- [Gatherers — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html)
- [Stream — Java SE 27 API (`gather`)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html)
- [Stream Gatherers — Java SE 25 Core Libraries Guide](https://docs.oracle.com/en/java/javase/25/core/stream-gatherers.html)
