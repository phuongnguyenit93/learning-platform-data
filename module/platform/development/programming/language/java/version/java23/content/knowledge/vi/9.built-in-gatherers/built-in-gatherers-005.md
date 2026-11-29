# Chia nhóm bằng `Gatherers.windowFixed`

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích `Gatherers.windowFixed` chia một stream thành các nhóm liên tiếp như thế nào.
- Sử dụng API Gatherers đã ổn định từ JDK 24 mà không bật preview.
- Xử lý cửa sổ cuối có ít phần tử hơn kích thước yêu cầu.
- Phân biệt fixed window với sliding window và với thao tác nhóm theo khóa.
- Tránh các lỗi thường gặp về kích thước cửa sổ, tính bất biến và bộ nhớ.

## Trạng thái API trong Java hiện đại

`Gatherer` là một loại intermediate operation của Stream API: nó nhận các phần tử từ stream đầu vào, có thể giữ trạng thái trong lúc xử lý và phát ra một stream kết quả. Khác với `map`, vốn thường biến đổi từng phần tử riêng lẻ, một gatherer có thể gom nhiều phần tử thành một kết quả hoặc phát ra nhiều kết quả từ một nhóm đầu vào.

Stream Gatherers từng được giới thiệu dưới dạng preview trong JDK 22 qua JEP 461 và tiếp tục preview trong JDK 23 qua JEP 473. JEP 485 hoàn tất tính năng trong JDK 24. `Gatherer`, `Stream.gather` và lớp `Gatherers` vì vậy là API ổn định từ JDK 24; các ứng dụng chạy trên JDK 24 trở lên không cần `--enable-preview` để sử dụng `Gatherers.windowFixed`.

Tài liệu Java SE 27 vẫn công bố `Gatherers.windowFixed(int)` và ghi lớp `Gatherers` có từ JDK 24. Khi đọc ví dụ cũ nhắm đến JDK 22 hoặc 23, hãy kiểm tra xem ví dụ đó có yêu cầu bật preview hay không. Với dự án hiện đại, dùng API ổn định của JDK 24 trở lên và cấu hình source/release theo JDK mà dự án hỗ trợ.

## `windowFixed` giải quyết vấn đề gì?

`Gatherers.windowFixed(int windowSize)` chia các phần tử của stream thành những cửa sổ có kích thước cố định. Mỗi cửa sổ lấy các phần tử liên tiếp theo encounter order (thứ tự xuất hiện) của stream. Các cửa sổ không chồng lấn: khi một cửa sổ đã nhận đủ phần tử, cửa sổ tiếp theo bắt đầu từ phần tử kế tiếp.

Ví dụ, chia tám số thành các cửa sổ, mỗi cửa sổ tối đa ba phần tử:

```java
List<List<Integer>> windows =
    Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
          .gather(Gatherers.windowFixed(3))
          .toList();

System.out.println(windows);
```

Kết quả:

```text
[[1, 2, 3], [4, 5, 6], [7, 8]]
```

Stream đầu vào có kiểu `Stream<Integer>`. Sau `gather(Gatherers.windowFixed(3))`, kiểu kết quả là `Stream<List<Integer>>`: mỗi phần tử đầu ra là một danh sách chứa tối đa ba phần tử của stream đầu vào.

```mermaid
flowchart LR
    A[1 2 3 4 5 6 7 8] --> B[windowFixed 3]
    B --> C[1 2 3]
    B --> D[4 5 6]
    B --> E[7 8]
```

Đây là cách chia theo số lượng phần tử, không phải theo khoảng thời gian. `windowFixed(3)` luôn gom tối đa ba phần tử mỗi nhóm, bất kể chúng được tạo ra cách nhau một mili giây hay một giờ.

## Cách sử dụng

API nằm trong package `java.util.stream`. Ví dụ hoàn chỉnh:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class FixedWindowDemo {
    public static void main(String[] args) {
        List<List<Integer>> windows =
            Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
                  .gather(Gatherers.windowFixed(3))
                  .toList();

        windows.forEach(System.out::println);
    }
}
```

Chạy trên JDK 24 trở lên bằng cách biên dịch và chạy ứng dụng Java thông thường. Không cần cờ preview:

```bash
javac FixedWindowDemo.java
java FixedWindowDemo
```

`windowFixed` trả về một `Gatherer<TR, ?, List<TR>>`. Tham số kiểu `TR` là kiểu phần tử đầu vào và cũng là kiểu phần tử bên trong mỗi cửa sổ. Dấu `?` thể hiện kiểu trạng thái nội bộ do implementation quản lý; ứng dụng không cần tự tạo hay truy cập trạng thái đó.

## Quy tắc chia cửa sổ

`windowSize` phải lớn hơn hoặc bằng 1. Nếu truyền 0 hoặc số âm, phương thức ném `IllegalArgumentException` ngay khi tạo gatherer.

| Stream đầu vào | `windowFixed(3)` tạo ra |
|---|---|
| Rỗng | Không có cửa sổ nào |
| `[1, 2]` | `[[1, 2]]` |
| `[1, 2, 3]` | `[[1, 2, 3]]` |
| `[1, 2, 3, 4]` | `[[1, 2, 3], [4]]` |
| `[1, 2, 3, 4, 5, 6]` | `[[1, 2, 3], [4, 5, 6]]` |
| `[1, 2, 3, 4, 5, 6, 7, 8]` | `[[1, 2, 3], [4, 5, 6], [7, 8]]` |

Nếu stream rỗng, không phát ra cửa sổ rỗng. Nếu số phần tử không chia hết cho `windowSize`, cửa sổ cuối vẫn được phát ra với số phần tử còn lại. Đây là hành vi cần lưu ý khi xử lý theo lô: lô cuối có thể nhỏ hơn các lô trước.

### Chỉ nhận các cửa sổ đủ kích thước

Một số hệ thống chỉ chấp nhận lô có đủ số bản ghi. Có thể lọc bỏ cửa sổ cuối chưa đầy sau khi gom:

```java
int batchSize = 3;

List<List<Integer>> completeBatches =
    Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
          .gather(Gatherers.windowFixed(batchSize))
          .filter(batch -> batch.size() == batchSize)
          .toList();
```

Kết quả là `[[1, 2, 3], [4, 5, 6]]`; cửa sổ `[7, 8]` bị loại. Chỉ làm như vậy khi nghiệp vụ thật sự yêu cầu bỏ phần dư. Với xử lý dữ liệu thông thường, giữ lại cửa sổ cuối thường an toàn hơn vì không làm mất bản ghi.

## Ứng dụng thực tế: tính tổng theo từng lô

`windowFixed` có thể đứng giữa các intermediate operation khác. Ví dụ, chia số thành từng nhóm ba phần tử rồi tính tổng từng nhóm:

```java
List<Integer> batchTotals =
    Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
          .gather(Gatherers.windowFixed(3))
          .map(batch -> batch.stream()
                             .mapToInt(Integer::intValue)
                             .sum())
          .toList();

System.out.println(batchTotals);
```

Kết quả:

```text
[6, 15, 15]
```

Nhóm cuối `[7, 8]` vẫn được tính, nên tổng cuối là `15`. Pipeline gồm ba bước: đọc phần tử, gom thành cửa sổ, sau đó biến mỗi cửa sổ thành một giá trị tổng.

Trong ứng dụng xử lý dữ liệu, cách dùng tương tự có thể áp dụng cho việc gom bản ghi trước khi ghi theo batch, gửi nhiều thông điệp trong một request hoặc xử lý các nhóm công việc có giới hạn số phần tử. Ví dụ dạng xử lý từng lô:

```java
List<String> records = List.of("R1", "R2", "R3", "R4", "R5");

records.stream()
       .gather(Gatherers.windowFixed(2))
       .forEachOrdered(batch -> System.out.println("Batch: " + batch));
```

`forEachOrdered` gọi hàm xử lý theo thứ tự encounter order của các lô. Trong ứng dụng thực tế, có thể thay phần `println` bằng hàm ghi dữ liệu hoặc gửi request. Mỗi lô có tối đa số phần tử đã cấu hình; lô cuối có thể nhỏ hơn. Với thao tác ghi dữ liệu hoặc gửi request, cần quyết định rõ cách xử lý lỗi và retry cho từng lô.

## Phân biệt `windowFixed` và `windowSliding`

Cả hai phương thức đều có sẵn trong `Gatherers`, nhưng tạo ra các nhóm khác nhau:

| Đặc điểm | `windowFixed(3)` | `windowSliding(3)` |
|---|---|---|
| Cách di chuyển | Bắt đầu nhóm mới sau mỗi ba phần tử | Mỗi nhóm mới dịch một phần tử |
| Chồng lấn | Không | Có |
| Ví dụ với `[1, 2, 3, 4, 5, 6]` | `[[1, 2, 3], [4, 5, 6]]` | `[[1, 2, 3], [2, 3, 4], [3, 4, 5], [4, 5, 6]]` |
| Trường hợp phù hợp | Batch, chunk, nhóm bản ghi liên tiếp | Tính toán trên các đoạn liên tiếp có chung phần tử |

Chọn `windowFixed` khi mỗi phần tử chỉ thuộc một nhóm. Chọn `windowSliding` khi một phần tử cần xuất hiện trong nhiều cửa sổ kế tiếp, chẳng hạn tính toán trên các chuỗi ba giá trị liên tiếp.

## Khác với `Collectors.groupingBy`

`windowFixed` chia theo vị trí phần tử trong encounter order. `Collectors.groupingBy` chia theo một khóa do ứng dụng tính từ từng phần tử.

Ví dụ, nếu cần gom đơn hàng theo mã khách hàng, dùng `groupingBy`:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class OrderGrouping {
    record Order(String customerId) {}

    static Map<String, List<Order>> groupByCustomer(List<Order> orders) {
        return orders.stream()
                     .collect(Collectors.groupingBy(Order::customerId));
    }
}
```

Nếu cần lấy từng nhóm 100 đơn hàng liên tiếp để gửi xử lý theo lô, dùng `windowFixed(100)`. Hai thao tác giải quyết hai bài toán khác nhau và không thay thế cho nhau.

## Thứ tự và cách tiêu thụ kết quả

`windowFixed` tạo các nhóm theo encounter order. Với nguồn có thứ tự như `List.stream()` hoặc `Stream.of(...)`, các phần tử trong mỗi cửa sổ và thứ tự các cửa sổ bám theo thứ tự đó. Nếu nguồn không có thứ tự xác định, chẳng hạn stream từ một tập hợp không cam kết encounter order, không nên giả định các lô sẽ có thứ tự nghiệp vụ ổn định. Nếu cần thứ tự cụ thể, hãy sắp xếp theo tiêu chí phù hợp trước khi gom.

`gather` là intermediate operation nên pipeline chỉ thực sự được thực thi khi có terminal operation như `toList()`, `forEachOrdered()` hoặc `count()`. Nếu dùng `toList()`, danh sách ngoài sẽ giữ toàn bộ cửa sổ trong bộ nhớ. Với dữ liệu lớn, có thể xử lý từng cửa sổ ở terminal operation thay vì thu thập tất cả cửa sổ vào một danh sách lớn.

Nếu đầu vào là stream vô hạn, các cửa sổ đủ kích thước vẫn có thể được phát ra lần lượt. Tuy nhiên, cửa sổ cuối chưa đủ phần tử chỉ được phát ra khi stream kết thúc. Một stream vô hạn không kết thúc nên không thể phát ra phần dư cuối cùng.

## Tính bất biến của danh sách đầu ra và bộ nhớ

Mỗi cửa sổ do `Gatherers.windowFixed` tạo ra là một `List` không hỗ trợ sửa đổi. Các thao tác như `add`, `remove`, `clear` hoặc `set` sẽ ném `UnsupportedOperationException`. API không cam kết kiểu implementation cụ thể hay khả năng tuần tự hóa của các danh sách đó.

Nếu cần sửa cấu trúc một cửa sổ, hãy tạo bản sao có thể thay đổi:

```java
import java.util.ArrayList;
import java.util.List;

public class BatchCopies {
    static List<Integer> mutableCopy(List<Integer> window) {
        List<Integer> mutableBatch = new ArrayList<>(window);
        mutableBatch.add(99);
        return mutableBatch;
    }
}
```

Tính bất biến này áp dụng cho cấu trúc danh sách, không tự động làm cho các đối tượng nằm bên trong trở thành bất biến. Nếu một cửa sổ chứa các object có thể thay đổi, mã vẫn có thể gọi phương thức thay đổi trạng thái của chính những object đó.

Javadoc cũng lưu ý rằng vì lý do hiệu năng, các cửa sổ có thể được cấp phát liền nhau và ngay từ sớm. Chọn kích thước cửa sổ quá lớn, đặc biệt với stream nhỏ, có thể làm tăng đáng kể lượng bộ nhớ sử dụng trong thời gian pipeline được đánh giá. Hãy chọn `windowSize` theo giới hạn thực tế của lô và đo bộ nhớ khi xử lý dữ liệu lớn.

## Lỗi thường gặp

- **Cho rằng mọi cửa sổ đều đủ kích thước:** cửa sổ cuối có thể ngắn hơn. Kiểm tra `batch.size()` nếu nghiệp vụ yêu cầu đủ số phần tử.
- **Truyền kích thước bằng 0 hoặc số âm:** `windowFixed` ném `IllegalArgumentException`; kiểm tra cấu hình trước khi tạo pipeline.
- **Sửa trực tiếp danh sách cửa sổ:** danh sách này không sửa đổi được. Tạo `new ArrayList<>(window)` khi cần bản sao mutable.
- **Dùng để nhóm theo thuộc tính:** `windowFixed` không nhóm theo khóa; dùng `Collectors.groupingBy` cho bài toán phân loại theo thuộc tính.
- **Nhầm số phần tử với thời gian:** cửa sổ có kích thước 100 là 100 phần tử, không phải 100 giây. Bài toán time window cần mô hình xử lý theo thời gian phù hợp.
- **Thu thập quá nhiều kết quả bằng `toList()`:** danh sách ngoài giữ tất cả cửa sổ. Với dữ liệu lớn, cân nhắc xử lý từng cửa sổ ngay trong terminal operation.
- **Giả định thứ tự từ nguồn unordered:** thứ tự nhóm chỉ có ý nghĩa khi nguồn có encounter order hoặc pipeline áp đặt thứ tự trước đó.

## Kết luận

`Gatherers.windowFixed` là intermediate operation ổn định từ JDK 24, dùng để chia stream thành các nhóm liên tiếp không chồng lấn theo encounter order. Kích thước mỗi nhóm do `windowSize` quyết định; stream rỗng không tạo nhóm, còn nhóm cuối có thể chứa ít phần tử hơn. Danh sách cửa sổ không sửa đổi được và kích thước cửa sổ quá lớn có thể tiêu tốn bộ nhớ. Khi cần chia dữ liệu thành batch theo số lượng phần tử, đây là API chuẩn có sẵn trong Stream API hiện đại.

## Tài liệu tham khảo

- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — hoàn tất Stream Gatherers trong JDK 24.
- [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461) — lần preview đầu tiên trong JDK 22.
- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — lần preview thứ hai trong JDK 23.
- [Java SE 27 API — `Gatherers`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html) — hợp đồng API hiện hành của `windowFixed`, bao gồm cửa sổ cuối, danh sách không sửa đổi được và lưu ý bộ nhớ.
- [Java SE 27 API — `Stream.gather`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)) — phương thức intermediate operation áp dụng Gatherer lên stream.
- [Oracle Java 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — ghi nhận Stream Gatherers trong các thay đổi thư viện của JDK 24.
