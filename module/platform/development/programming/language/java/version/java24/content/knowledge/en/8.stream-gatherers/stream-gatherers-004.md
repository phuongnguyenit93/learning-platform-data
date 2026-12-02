# Gom nhóm và cửa sổ trượt bằng `windowFixed` và `windowSliding`

## 1. Mục tiêu, phạm vi và trạng thái của API

Với một `Stream<T>` gồm các phần tử theo thứ tự, đôi khi ta cần xử lý **từng nhóm liên tiếp** thay vì từng phần tử độc lập: chia đơn hàng thành lô, lấy ba kết quả đo gần nhất để tính trung bình, hoặc so sánh mỗi bản ghi với bản ghi liền trước. Java 24 cung cấp hai *gatherer* dựng sẵn:

- **`Gatherers.windowFixed(k)`:** gom **các nhóm liên tiếp không chồng lấn**, tối đa `k` phần tử mỗi nhóm.
- **`Gatherers.windowSliding(k)`:** gom **các cửa sổ chồng lấn**, mỗi cửa sổ mới bỏ phần tử cũ nhất và thêm phần tử tiếp theo.

Đây là các **intermediate operation** trong Stream API, sử dụng thông qua `Stream.gather(...)`. Chúng biến một luồng phần tử `T` thành luồng các `List<T>`, nhờ vậy vẫn có thể nối tiếp `map`, `filter`, `forEach` hay `toList`.

**Trạng thái phiên bản (11/2026):** Stream Gatherers đã **chính thức (final) ở Java 24**, theo **JEP 485**, sau giai đoạn preview ở Java 22/23. Cả `Stream.gather`, `Gatherers.windowFixed` và `Gatherers.windowSliding` đều là API chuẩn từ **JDK 24** và còn được sử dụng trên các JDK mới hơn như Java 25. **Không cần `--enable-preview`**. Tránh nhầm với các tính năng *khác* của Java 24 vẫn đang preview như primitive patterns. Module `JAVA_VERSION_JAVA24` còn khảo sát Class-File API, virtual threads, AOT và mật mã hậu lượng tử; mỗi nhóm có yêu cầu phiên bản riêng, vì thế chỉ xác định trạng thái chuẩn theo từng JEP/API.

> **Ghi chú về tài liệu:** Một số trang hướng dẫn tổng quan của Oracle Java 24 vẫn mang ghi chú “preview feature” từ bản soạn thảo trước khi JEP 485 hoàn tất. Khi có khác biệt, lấy **JEP 485 final** và **Java SE 24 API Specification** của `Gatherers`/`Stream.gather` làm chuẩn: hai hàm windowing đã là API ổn định, không cần flag preview.

## 2. Chuẩn bị môi trường và hiểu chữ ký API

Đảm bảo chương trình **biên dịch và chạy với JDK 24 hoặc bản mới hơn**. Với đúng JDK 24:

```bash
java -version
javac -version
```

Các import thông dụng:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;
```

Chữ ký khái quát (lược bỏ cú pháp chú thích API):

```java
// Hai factory method trong java.util.stream.Gatherers
static <T> Gatherer<T, ?, List<T>> windowFixed(int windowSize);
static <T> Gatherer<T, ?, List<T>> windowSliding(int windowSize);

// Phương thức trung gian trên java.util.stream.Stream<T>
<R> Stream<R> gather(Gatherer<? super T, ?, R> gatherer);
```

`Stream.gather(...)` nhận một `Gatherer` và trả về **Stream mới**. Để buộc xử lý và xem kết quả, dùng terminal operation như `.toList()`. Tham số `windowSize` của **cả hai factory** phải **lớn hơn hoặc bằng 1**; `windowFixed(0)`, `windowSliding(0)` hoặc kích thước âm sẽ ném `IllegalArgumentException`.

**Phân biệt:** `Gatherers.windowFixed(3)` tạo các **nhóm theo số phần tử và thứ tự đi qua**, không phải chia theo giá trị khóa (`Collectors.groupingBy`) hoặc nhóm theo thời gian (`Duration`). Nếu muốn nhóm các đơn hàng theo khách hàng, phải có bước gom theo khóa riêng.

## 3. `windowFixed(k)`: gom thành các nhóm không chồng lấn

Ví dụ, có 8 phần tử và kích thước nhóm 3:

```text
Input:  [1, 2, 3, 4, 5, 6, 7, 8]
          └─────┘  └─────┘  └──┘
Fixed: [1, 2, 3] [4, 5, 6] [7, 8]
```

Mỗi phần tử thuộc **đúng một cửa sổ**; các nhóm đầy đủ có `k` phần tử và **nhóm cuối có thể ngắn hơn**. Với luồng rỗng, kết quả là luồng cửa sổ rỗng (không có nhóm).

**Mã Java 24:**

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class FixedWindows {
    public static void main(String[] args) {
        List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
                .gather(Gatherers.windowFixed(3))
                .toList();

        System.out.println(windows);
    }
}
```

Kết quả:

```text
[[1, 2, 3], [4, 5, 6], [7, 8]]
```

**Tại sao có `[7, 8]`?** `windowFixed` **không tự loại bỏ phần còn dư**. Khi nguồn kết thúc, nó phát phần cuối chưa đầy. Nếu nghiệp vụ yêu cầu chỉ xử lý các lô đủ đúng `k` phần tử, hãy lọc theo kích thước **sau bước gather**:

```java
var fullBatches = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
        .gather(Gatherers.windowFixed(3))
        .filter(batch -> batch.size() == 3)
        .toList();

System.out.println(fullBatches); // [[1, 2, 3], [4, 5, 6]]
```

Việc bỏ lô cuối có thể làm **mất dữ liệu**. Với xử lý đơn hàng, gửi thông báo hoặc ghi cơ sở dữ liệu, thường cần xử lý luôn lô cuối thay vì âm thầm bỏ nó.

## 4. `windowSliding(k)`: cửa sổ chồng lấn trượt từng phần tử

Khác với `windowFixed`, cửa sổ trượt dịch **một phần tử mỗi lần**:

```text
Input:    [1, 2, 3, 4, 5]
            └─────┘            [1, 2, 3]
               └─────┘         [2, 3, 4]
                  └─────┘      [3, 4, 5]
```

Ví dụ:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class SlidingWindows {
    public static void main(String[] args) {
        List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.windowSliding(3))
                .toList();

        System.out.println(windows);
    }
}
```

Kết quả:

```text
[[1, 2, 3], [2, 3, 4], [3, 4, 5]]
```

**Cơ chế:**

1. Gatherer nhận các phần tử tới khi có đủ `k` phần tử để phát cửa sổ đầy đủ đầu tiên.
2. Mỗi phần tử tiếp theo khiến cửa sổ dịch một bước: bỏ phần tử lâu nhất, thêm phần tử mới.
3. Khi đã từng có cửa sổ đủ `k` phần tử, kết thúc nguồn **không tạo các cửa sổ đuôi ngắn** như `[4, 5]` hay `[5]`.
4. **Ngoại lệ quan trọng:** nếu toàn bộ nguồn **không rỗng nhưng ngắn hơn `k`**, nó tạo **đúng một cửa sổ chứa tất cả phần tử của nguồn**. Nó không phát một cửa sổ cho mỗi tiền tố.

Ví dụ đặc biệt:

```java
System.out.println(
    Stream.of(1, 2)
          .gather(Gatherers.windowSliding(3))
          .toList()
); // [[1, 2]]

System.out.println(
    Stream.<Integer>empty()
          .gather(Gatherers.windowSliding(3))
          .toList()
); // []
```

Quy tắc “nguồn ngắn hơn kích thước cửa sổ → một cửa sổ ngắn” được mô tả trực tiếp trong **Java 24 API Specification**. Nhiều sơ đồ cửa sổ trượt chỉ minh họa các cửa sổ đầy đủ và dễ khiến người học bỏ sót trường hợp này.

## 5. Đối chiếu hai gatherer và các trường hợp biên

Giả sử các phần tử đầu vào theo thứ tự là `[1, 2, 3, 4, 5]` trừ các dòng ghi rõ nguồn khác.

| Nguồn | `k` | `windowFixed(k)` | `windowSliding(k)` |
| --- | ---: | --- | --- |
| `[1, 2, 3, 4, 5]` | 3 | `[[1, 2, 3], [4, 5]]` | `[[1, 2, 3], [2, 3, 4], [3, 4, 5]]` |
| `[1, 2, 3, 4, 5]` | 2 | `[[1, 2], [3, 4], [5]]` | `[[1, 2], [2, 3], [3, 4], [4, 5]]` |
| `[1, 2, 3, 4, 5]` | 1 | `[[1], [2], [3], [4], [5]]` | `[[1], [2], [3], [4], [5]]` |
| `[1, 2, 3, 4, 5]` | 5 | `[[1, 2, 3, 4, 5]]` | `[[1, 2, 3, 4, 5]]` |
| `[1, 2]` | 3 | `[[1, 2]]` | `[[1, 2]]` |
| `[]` | 3 | `[]` | `[]` |
| Bất kỳ | 0 hoặc âm | `IllegalArgumentException` | `IllegalArgumentException` |

### Công thức số cửa sổ cho đầu vào hữu hạn

Gọi `n` là số phần tử của nguồn và `k >= 1`:

- **Fixed:** nếu `n = 0` thì có 0 cửa sổ; nếu `n > 0` thì có **`ceil(n / k)`** cửa sổ, bao gồm nhóm cuối có thể thiếu.
- **Sliding:** nếu `n = 0` thì có 0 cửa sổ; nếu `0 < n < k` thì có **1 cửa sổ**; nếu `n >= k` thì có **`n - k + 1` cửa sổ**.
- Nếu muốn **chỉ cửa sổ có đúng `k` phần tử**, lọc `.filter(w -> w.size() == k)` sau `gather(...)`.

| Đặc điểm | `windowFixed` | `windowSliding` |
| --- | --- | --- |
| Các cửa sổ có giao nhau? | Không | Có, trừ `k = 1` |
| Bước dịch | `k` phần tử một lần | 1 phần tử một lần |
| Một phần tử nguồn thuộc mấy cửa sổ? | Đúng 1 | Có thể xuất hiện trong nhiều cửa sổ |
| Khi `n >= k` và có phần cuối thiếu | Vẫn phát cửa sổ cuối ngắn | Không phát các đuôi ngắn sau cửa sổ đầy đủ |
| Khi `0 < n < k` | Một cửa sổ ngắn | Một cửa sổ ngắn |
| Dùng cho | Xử lý theo lô, chia trang theo số lượng | Trung bình động, xu hướng, so sánh lân cận |

## 6. Ứng dụng 1 – Chia đơn hàng thành lô

Ví dụ, một hệ thống gửi các mã đơn hàng theo nhóm tối đa ba mã:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class OrderBatches {
    public static void main(String[] args) {
        List<String> orders = List.of(
                "ORD-101", "ORD-102", "ORD-103", "ORD-104", "ORD-105");

        orders.stream()
                .gather(Gatherers.windowFixed(3))
                .forEach(batch -> System.out.println("Xử lý lô: " + batch));
    }
}
```

Đầu ra:

```text
Xử lý lô: [ORD-101, ORD-102, ORD-103]
Xử lý lô: [ORD-104, ORD-105]
```

Trong ứng dụng thực tế, thay `println` bằng hàm xử lý một lô. Nếu API bên ngoài đòi danh sách **có thể chỉnh sửa**, hãy tạo bản sao `new ArrayList<>(batch)`, vì `List` mà gatherer xuất ra **không cho phép thêm/xóa/sửa phần tử**.

**Phạm vi của ví dụ:** nhóm này chia theo **số phần tử**, không bảo đảm đúng một số byte, một số giây, cùng khách hàng hay cùng giao dịch. Khi gửi request theo lô, còn cần xử lý lỗi từng lô, retry và giới hạn kích thước của hệ thống đích.

## 7. Ứng dụng 2 – Tính trung bình động ba giá trị gần nhất

Với dữ liệu đo liên tiếp `[10, 20, 30, 40, 50]` và cửa sổ ba phần tử:

- Cửa sổ 1: `[10, 20, 30]` → trung bình 20.
- Cửa sổ 2: `[20, 30, 40]` → trung bình 30.
- Cửa sổ 3: `[30, 40, 50]` → trung bình 40.

Mã Java 24:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class MovingAverage {
    public static void main(String[] args) {
        List<Integer> temperatures = List.of(10, 20, 30, 40, 50);
        int windowSize = 3;

        List<Double> averages = temperatures.stream()
                .gather(Gatherers.windowSliding(windowSize))
                .filter(window -> window.size() == windowSize)
                .map(window -> window.stream()
                        .mapToInt(Integer::intValue)
                        .average()
                        .orElseThrow())
                .toList();

        System.out.println(averages); // [20.0, 30.0, 40.0]
    }
}
```

Ở đây `filter(window -> window.size() == windowSize)` giúp tránh coi **nguồn ngắn hơn ba phần tử** là một cửa sổ đủ chuẩn. Khi nguồn dài ít nhất ba phần tử, các cửa sổ do `windowSliding(3)` phát đều đủ ba phần tử, nên filter không loại thêm dữ liệu.

**Lưu ý độ phức tạp:** tính trung bình bằng cách duyệt lại toàn bộ từng cửa sổ là dễ đọc, nhưng với dữ liệu lớn có thể phải cộng lại cùng phần tử ở nhiều cửa sổ. Nếu yêu cầu throughput rất cao và kích thước `k` lớn, cân nhắc thuật toán **rolling sum** duy trì tổng khi thêm/bỏ một phần tử hoặc tự xây gatherer. Với số thực, rolling sum cũng cần đánh giá sai số tích lũy và chính sách precision.

### So sánh hai phần tử liên tiếp

Với cửa sổ `k = 2`, có thể phát hiện mức thay đổi giữa các mẫu liền kề:

```java
List<Double> differences = List.of(20.0, 21.5, 19.0, 23.0)
        .stream()
        .gather(Gatherers.windowSliding(2))
        .filter(pair -> pair.size() == 2)
        .map(pair -> pair.get(1) - pair.get(0))
        .toList();

System.out.println(differences); // [1.5, -2.5, 4.0]
```

Nếu chỉ có một mẫu, `windowSliding(2)` trả một cửa sổ ngắn; filter ở ví dụ này bỏ nó vì không có đủ hai mẫu để tính độ chênh.

## 8. Cửa sổ là một intermediate operation: tiếp tục nối pipeline

`gather` **không phải terminal operation**. Có thể gắn các phép biến đổi phía sau:

```java
var totals = List.of(2, 4, 6, 8, 10)
        .stream()
        .gather(Gatherers.windowFixed(2))
        .map(batch -> batch.stream()
                .mapToInt(Integer::intValue)
                .sum())
        .toList();

System.out.println(totals); // [6, 14, 10]
```

Cửa sổ `[10]` cuối cùng vẫn được tính tổng là 10. Nếu muốn **lọc lô cuối thiếu**, đặt `filter` trước `map`.

### Cẩn thận khi dùng lại stream

`Stream` chỉ dùng cho **một chuỗi thao tác/terminal operation**. Không nên giữ một đối tượng stream, gọi `toList()` sau fixed rồi tái sử dụng stream đó cho sliding:

```java
List<Integer> values = List.of(1, 2, 3, 4, 5);

var fixed = values.stream()
        .gather(Gatherers.windowFixed(3))
        .toList();

var sliding = values.stream() // tạo stream mới
        .gather(Gatherers.windowSliding(3))
        .toList();
```

### Với `IntStream`: chuyển sang `Stream<Integer>` khi cần gather

`gather` là phương thức của **`Stream<T>`**, không phải `IntStream`, `LongStream` hay `DoubleStream`. Ví dụ với `IntStream`:

```java
import java.util.stream.IntStream;
import java.util.stream.Gatherers;

var windows = IntStream.rangeClosed(1, 5)
        .boxed() // IntStream -> Stream<Integer>
        .gather(Gatherers.windowSliding(3))
        .toList();

System.out.println(windows);
// [[1, 2, 3], [2, 3, 4], [3, 4, 5]]
```

`boxed()` chuyển giá trị nguyên thủy thành wrapper. Đây là một chi phí cần cân nhắc khi xử lý lượng dữ liệu số rất lớn; có thể so sánh với thuật toán dùng mảng/vòng lặp hoặc thư viện primitive chuyên dụng nếu hiệu năng là yêu cầu chính.

## 9. Các hành vi cần nhớ khi vận hành thực tế

### 9.1. Thứ tự đầu vào quyết định nội dung cửa sổ

Hai factory tạo các nhóm theo **encounter order** của nguồn. Với nguồn có thứ tự như `List.stream()`, kết quả theo thứ tự của danh sách. Nếu dữ liệu đến từ `HashSet`, gọi `unordered()` hoặc xử lý có đặc tính không xác định thứ tự, **không nên dựa vào một chuỗi cửa sổ cố định**. Muốn phân tích thời gian, hãy bảo đảm nguồn được sắp xếp theo timestamp trước khi gather; **`windowSliding(k)` không tự sắp xếp, không tự phát hiện khoảng thời gian và không phải sliding time window**.

### 9.2. Danh sách cửa sổ là unmodifiable

Theo Java 24 API Specification, **từng `List` cửa sổ được tạo ra là unmodifiable**:

```java
var windows = Stream.of("A", "B", "C")
        .gather(Gatherers.windowFixed(2))
        .toList();

// windows.get(0) chứa ["A", "B"]
// windows.get(0).add("D"); // ném UnsupportedOperationException

var mutableCopy = new java.util.ArrayList<>(windows.get(0));
mutableCopy.add("D"); // hợp lệ: ["A", "B", "D"]
```

Điều này chỉ nói về **khả năng thay đổi cấu trúc danh sách**, không có nghĩa các đối tượng bên trong chắc chắn bất biến. API cũng **không hứa** kiểu triển khai cụ thể hoặc khả năng serialization của danh sách kết quả.

### 9.3. Bộ nhớ và số lượng phần tử đầu ra

- Cả hai gatherer cần giữ trạng thái đủ để xây dựng cửa sổ; kích thước cửa sổ lớn có thể dùng nhiều bộ nhớ.
- **Javadoc cảnh báo** cửa sổ có thể được cấp phát **sớm và liền vùng nhớ**. Một `windowSize` rất lớn ngay cả với luồng ngắn cũng có thể tiêu tốn bộ nhớ quá mức trong lúc pipeline chạy.
- `windowFixed(k)` xử lý mỗi phần tử vào một nhóm. Với `n` phần tử, tổng số phần tử xuất hiện trong các danh sách kết quả (trong trường hợp lưu tất cả) là `n`.
- `windowSliding(k)` có các cửa sổ **chồng lấn**. Với `n >= k`, nếu lưu hết cửa sổ, số vị trí phần tử trong kết quả là `k * (n - k + 1)`; do đó gọi `.toList()` cho toàn bộ kết quả có thể tiêu tốn nhiều bộ nhớ hơn đáng kể.
- Khi có thể, **xử lý từng cửa sổ ngay trong pipeline** (`map` rồi `forEach` hoặc collector phù hợp) thay vì luôn giữ lại `List<List<T>>`. Việc sử dụng `map` để tạo tổng/trung bình cũng giúp đầu ra nhỏ hơn.

Ví dụ, nguồn gồm 1.000.000 phần tử với `k = 100` sẽ tạo **999.901 cửa sổ trượt đầy đủ**, tương ứng gần 100 triệu vị trí phần tử nếu vật hóa tất cả các danh sách. Đây là lý do không nên mặc định thu toàn bộ cửa sổ bằng `toList()` trong sản xuất.

### 9.4. Parallel stream không tự động nhanh hơn

Cửa sổ phụ thuộc vào thứ tự và trạng thái qua nhiều phần tử. Dùng `parallelStream()`/`parallel()` **không bảo đảm** phép windowing nhanh hơn; việc xử lý song song của gatherer còn phụ thuộc khả năng kết hợp trạng thái của triển khai. Hãy ưu tiên nguồn **có thứ tự** và thực hiện benchmark với dữ liệu thật trước khi tối ưu. Không thay `forEach` bằng `forEachOrdered` chỉ để “sửa” thứ tự đầu vào đã bị làm mất trước bước gather.

### 9.5. Không phải phép nhóm theo khóa

`windowFixed(3)` trên các đơn hàng `A, B, A, A, B` chia theo **ba vị trí liên tiếp**; nó không gom toàn bộ `A` vào một nhóm. Nếu yêu cầu là `Map<KhachHang, List<DonHang>>`, dùng `Collectors.groupingBy` rồi (nếu cần) dùng `windowFixed` **riêng cho từng danh sách theo khóa**. Làm rõ thứ tự trong mỗi nhóm trước khi tạo cửa sổ trượt.

## 10. Chương trình kiểm chứng đầy đủ trên JDK 24

Tạo tệp **`WindowDemo.java`**:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class WindowDemo {
    public static void main(String[] args) {
        List<Integer> input = List.of(1, 2, 3, 4, 5);

        var fixed = input.stream()
                .gather(Gatherers.windowFixed(3))
                .toList();
        var sliding = input.stream()
                .gather(Gatherers.windowSliding(3))
                .toList();
        var tooShort = Stream.of(1, 2)
                .gather(Gatherers.windowSliding(3))
                .toList();
        var empty = Stream.<Integer>empty()
                .gather(Gatherers.windowSliding(3))
                .toList();
        var singletons = input.stream()
                .gather(Gatherers.windowFixed(1))
                .toList();

        var averages = Stream.of(10, 20, 30, 40, 50)
                .gather(Gatherers.windowSliding(3))
                .map(window -> window.stream()
                        .mapToInt(Integer::intValue)
                        .average()
                        .orElseThrow())
                .toList();

        System.out.println("fixed = " + fixed);
        System.out.println("sliding = " + sliding);
        System.out.println("short sliding = " + tooShort);
        System.out.println("empty = " + empty);
        System.out.println("singletons = " + singletons);
        System.out.println("averages = " + averages);
    }
}
```

Biên dịch và chạy (trên JDK 24):

```bash
javac --release 24 WindowDemo.java
java WindowDemo
```

Kết quả mong đợi:

```text
fixed = [[1, 2, 3], [4, 5]]
sliding = [[1, 2, 3], [2, 3, 4], [3, 4, 5]]
short sliding = [[1, 2]]
empty = []
singletons = [[1], [2], [3], [4], [5]]
averages = [20.0, 30.0, 40.0]
```

Nếu dùng source-file mode có thể chạy `java WindowDemo.java` bằng JDK 24. Không thêm `--enable-preview` cho ví dụ vì các API này **đã chuẩn hóa**. Dù `--release 24` đặt phiên bản API/cú pháp đầu ra, compiler dùng phải hỗ trợ `release 24` và JVM chạy chương trình cũng phải là JDK 24 hoặc phiên bản tương thích mới hơn.

## 11. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Giải pháp |
| --- | --- | --- |
| `cannot find symbol: Gatherers` hoặc không có `Stream.gather` | Compiler/API đang thuộc JDK 23 trở xuống; hoặc build đặt `--release` thấp hơn 24 | Dùng JDK hỗ trợ Java 24, đặt release tương ứng, kiểm tra Project SDK/Gradle toolchain/Maven compiler. |
| `cannot find symbol: gather(...)` trên `IntStream` | `IntStream` không có phương thức `gather` | Dùng `.boxed()` để có `Stream<Integer>` rồi mới `gather(...)`. |
| `IllegalArgumentException` khi tạo gatherer | `windowSize <= 0` | Kiểm tra tham số và chặn giá trị không hợp lệ trước khi gọi. |
| `windowFixed` tạo nhóm cuối ngắn | Đây là hợp đồng API, không phải lỗi | Xử lý lô cuối hoặc lọc `size == k` nếu có chủ đích bỏ lô thiếu. |
| `windowSliding` không phát `[4,5]`, `[5]` ở đuôi | Khi đã đủ cửa sổ, nó chỉ phát cửa sổ đủ kích thước | Thiết kế theo sliding đúng nghĩa; nếu cần mọi tiền tố/đuôi, phải dùng cơ chế khác. |
| `windowSliding(3)` trên hai phần tử vẫn trả một nhóm | Hợp đồng API dành cho nguồn không rỗng ngắn hơn `k` | Lọc `window.size() == k` nếu chỉ cho phép nhóm đầy đủ. |
| `UnsupportedOperationException` khi `window.add(...)` | Các cửa sổ là `List` không chỉnh sửa được | Tạo `new ArrayList<>(window)` nếu cần sửa. |
| Kết quả không ổn định giữa lần chạy | Nguồn không có encounter order xác định | Sắp xếp dữ liệu trước gather; tránh `unordered()` trong nghiệp vụ cần thứ tự. |
| Bộ nhớ tăng nhanh khi `.toList()` tất cả cửa sổ trượt | Nhiều cửa sổ chồng lấn, lớn hơn nhiều lần kích thước nguồn | Xử lý/tóm tắt từng cửa sổ, giới hạn `k`, tránh lưu toàn bộ khi không cần. |
| Ví dụ trên JDK 24 bị đề nghị `--enable-preview` | IDE/compiler cấu hình sai hoặc hướng dẫn dùng tài liệu preview cũ | Kiểm tra JDK/release; đối chiếu JEP 485 final và Javadoc Java 24, bỏ flag preview không cần thiết. |

## 12. Bài tập tự kiểm tra

1. Với `[2, 4, 6, 8, 10, 12, 14]` và `k = 3`, hãy dự đoán mọi cửa sổ của `windowFixed` và `windowSliding`. Đáp án: fixed là `[[2, 4, 6], [8, 10, 12], [14]]`; sliding là `[[2, 4, 6], [4, 6, 8], [6, 8, 10], [8, 10, 12], [10, 12, 14]]`.
2. Với nguồn `[7, 8]`, `windowSliding(4)` tạo mấy cửa sổ? **Một**, `[7, 8]`. Làm thế nào để chỉ nhận cửa sổ đủ bốn phần tử? Thêm `filter(window -> window.size() == 4)`, sẽ cho `[]`.
3. Tại sao `windowFixed(2)` thường phù hợp hơn `windowSliding(2)` khi chia một danh sách đơn hàng để gửi API theo lô? Vì fixed **không xử lý cùng phần tử lặp lại qua nhiều nhóm**, còn sliding cố ý tạo các nhóm chồng lấn.
4. Tại sao `windowSliding(1000).toList()` có thể đắt hơn `windowFixed(1000).toList()` với hàng triệu phần tử? Vì mỗi phần tử có thể xuất hiện trong nhiều cửa sổ trượt; tổng kích thước kết quả tăng theo `k`.
5. Java 24 có cần `--enable-preview` để dùng `Gatherers.windowFixed/windowSliding` không? **Không**; JEP 485 đã final trong Java 24.

## Tài liệu chính thức còn áp dụng

- [OpenJDK — JEP 485: Stream Gatherers](https://openjdk.org/jeps/485): đặc tả tính năng được chuẩn hóa trong Java 24.
- [Oracle Java SE 24 — `Gatherers` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html): hợp đồng `windowFixed`, `windowSliding`, các trường hợp nguồn ngắn/rỗng, list không chỉnh sửa được và kích thước không hợp lệ.
- [Oracle Java SE 24 — `Stream.gather` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)): cách biến một Stream thành Stream kết quả và nối các thao tác.
- [Oracle Java SE 25 — `Gatherers` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html): tham khảo để kiểm tra API sau khi nâng lên JDK LTS mới hơn.
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-24.html): xác nhận Stream Gatherers là tính năng mới của JDK 24.
