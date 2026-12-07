# Tích lũy bằng fold, reduce và aggregate

Trong lập trình **dataflow**, nhiều phép biến đổi xử lý mỗi phần tử đầu vào độc lập, chẳng hạn chuyển đổi tiền tệ bằng `map` hoặc loại giao dịch không hợp lệ bằng `filter`. Nhưng một số kết quả chỉ có thể được tạo ra sau khi **tích lũy thông tin từ nhiều phần tử**: tính tổng doanh thu, đếm lượt truy cập, tìm giá lớn nhất, thống kê trung bình hoặc gộp số liệu theo khách hàng và cửa sổ thời gian.

Ba thuật ngữ thường gặp là **`fold`**, **`reduce`** và **`aggregate`**. Chúng đều có thể kết hợp nhiều dữ liệu thành trạng thái hay kết quả, nhưng khác nhau về **giá trị khởi tạo**, **cách cập nhật**, **cách kết hợp các phần kết quả**, **đơn vị nhóm** và **thời điểm phát đầu ra**. Đây là nội dung thuộc chương **Phép biến đổi** của module **DATAFLOW_PROGRAMMING**, liên hệ trực tiếp đến thiết kế pipeline, đồ thị phụ thuộc, lập lịch, backpressure, xử lý phân tán và triển khai với Java, `CompletableFuture` hoặc Reactive Streams.

## 1. Tích lũy là gì?

Giả sử có các khoản thanh toán hợp lệ:

```text
100, 200, 300 (nghìn đồng)
```

Phép `map(x -> x * 1.1)` có thể tạo một đầu ra riêng cho từng phần tử. Phép tính **tổng** lại cần nhớ kết quả trung gian:

```text
Trạng thái ban đầu: 0
Nhận 100: 0   + 100 = 100
Nhận 200: 100 + 200 = 300
Nhận 300: 300 + 300 = 600
Kết quả: 600 (nghìn đồng)
```

Có thể mô hình hóa nút tích lũy bằng:

```text
state_0 = initialState
state_(i+1) = accumulate(state_i, item_i)
result = finish(state_final)
```

Trong đó, `state` là **trạng thái tích lũy**; hàm `accumulate` cập nhật trạng thái từ phần tử mới; `finish` biến trạng thái thành kết quả cần công bố. `finish` có thể chỉ là phép đồng nhất, ví dụ trả về số tổng, hoặc có thể tính trung bình từ tổng và số lượng.

```mermaid
flowchart LR
    A["Nguồn dữ liệu"] --> B["Lọc / chuẩn hóa"]
    B --> C["Tích lũy trạng thái"]
    C --> D["Xuất kết quả"]
    E["Giá trị khởi tạo"] -.-> C
```

**Điểm cần phân biệt:** nút tích lũy là *stateful transformation* nếu nó giữ thông tin từ các phần tử trước. Dữ liệu có thể đến liên tục, nhưng **kết quả cuối** chỉ có ý nghĩa khi biết phạm vi tích lũy đã hoàn tất: cuối danh sách, cuối lô, cửa sổ thời gian đóng, hoặc một điều kiện kích hoạt được định nghĩa trước.

## 2. `fold`: duyệt lần lượt với trạng thái khởi tạo

**`fold`** thường nhận ba thành phần: giá trị khởi tạo `z`, dãy đầu vào `x1, x2, …, xn` và hàm cập nhật trạng thái `f`:

\[
\operatorname{foldLeft}(z,[x_1,\ldots,x_n],f)
=f(\ldots f(f(z,x_1),x_2)\ldots,x_n)
\]

Một `foldLeft` xử lý phần tử theo thứ tự đã xác định. Kiểu của trạng thái tích lũy **có thể khác** kiểu phần tử đầu vào: ví dụ, từ danh sách `Order` tạo một `Report` gồm tổng tiền, số đơn và tập khách hàng đã thấy.

### Ví dụ

```text
foldLeft(
    initial = 0,
    items = [100, 200, 300],
    update = (sum, amount) -> sum + amount
)
=> 600
```

Với đầu vào rỗng, `foldLeft(z, [], f)` thường trả lại `z`. Điều này có ý nghĩa khi xác định một giá trị mặc định, chẳng hạn tổng của tập rỗng là 0. Tuy nhiên, không phải phép tính nào cũng có trạng thái khởi tạo mang ý nghĩa nghiệp vụ: với giá lớn nhất trong tập rỗng, không nên tự mặc định 0 nếu giá có thể âm.

### Khi nào thứ tự tác động đến kết quả?

`foldLeft` phù hợp cả với phép cập nhật **phụ thuộc thứ tự**. Ví dụ:

```text
foldLeft(100, [10, 20], (state, x) -> state - x)
= (100 - 10) - 20
= 70
```

Nếu đảo thứ tự phần tử mà phép cập nhật có phụ thuộc vị trí, kết quả có thể đổi. Một ví dụ dễ thấy là xây dựng chuỗi từ trái sang phải hoặc xử lý một chuỗi sự kiện cần giữ đúng trình tự. Hãy phân biệt rõ **fold tuần tự theo thứ tự** với một phép giảm có thể **tự do chia nhỏ rồi gộp lại**.

### `foldLeft` và `foldRight`

Một số ngôn ngữ/thư viện cung cấp cả `foldLeft` (tích lũy từ trái sang phải) và `foldRight` (tích lũy từ phải sang trái). Nếu hàm không có tính kết hợp, kết quả có thể khác:

```text
foldLeft(0,  [1,2,3], subtraction) = ((0 - 1) - 2) - 3 = -6
foldRight(0, [1,2,3], subtraction) = 1 - (2 - (3 - 0)) = 2
```

Các thư viện không nhất thiết thống nhất cách gọi tham số hay kiểu của hàm `foldRight`; hãy kiểm tra API đang dùng.

## 3. `reduce`: kết hợp các phần tử thành một kết quả

Trong cách dùng phổ biến, **`reduce`** áp dụng một toán tử nhị phân để kết hợp nhiều phần tử thành một giá trị:

```text
reduce([100, 200, 300], sum)
=> sum(sum(100, 200), 300)
=> 600
```

Khác với `fold`, nhiều API `reduce` **không yêu cầu giá trị khởi tạo** và lấy phần tử đầu làm điểm bắt đầu. Với đầu vào rỗng, loại reduce đó không có kết quả và thường trả về `Optional.empty()`, giá trị tùy chọn, hoặc lỗi theo hợp đồng API.

Tuy nhiên, tên API không có ý nghĩa tuyệt đối: Java Streams cũng cung cấp `reduce(identity, accumulator)`, có giá trị khởi tạo tương tự fold. Một số framework còn định nghĩa `reduce` trên stream có trạng thái và phát kết quả cập nhật sau mỗi phần tử. Luôn dựa vào **hợp đồng của operator cụ thể**.

### So sánh ý nghĩa

| Đặc điểm | `fold` | `reduce` | `aggregate` |
| --- | --- | --- | --- |
| Ý tưởng trung tâm | Tích lũy từ trạng thái khởi tạo | Kết hợp các phần tử/kết quả | Tổng hợp theo phạm vi, có thể dùng trạng thái phong phú |
| Giá trị khởi tạo | Thường có | Có thể có hoặc không | Thường có initializer hoặc trạng thái rỗng |
| Kiểu trạng thái | Có thể khác kiểu input | Thường cùng kiểu input trong bản reduce đơn giản | Có thể là cấu trúc chuyên biệt |
| Thứ tự | Fold tuần tự thường xác định thứ tự | Phụ thuộc API và cách phân vùng | Phụ thuộc operator, khóa, cửa sổ và runtime |
| Chia nhỏ để chạy song song | Không tự động an toàn nếu hàm phụ thuộc thứ tự | An toàn khi phép gộp thỏa luật phù hợp | Có thể thiết kế `add` và `merge` để tổng hợp song song |
| Đầu vào rỗng | Thường trả trạng thái ban đầu | Có thể không có kết quả hoặc trả identity | Tùy định nghĩa của phạm vi và cách phát kết quả |
| Ví dụ | Tạo báo cáo tổng hợp | Tìm tổng, min, max | Tổng hợp theo khách hàng/cửa sổ, thống kê nhiều chỉ số |

Ba khái niệm **có vùng giao nhau**; bảng mô tả cách dùng thường gặp, không phải ranh giới cứng áp dụng cho mọi thư viện.

## 4. Tính kết hợp và phần tử đơn vị: nền tảng giảm song song

Dataflow có thể chia đầu vào cho nhiều worker, rồi ghép các kết quả cục bộ. Để cách ghép không làm sai kết quả, phép gộp thường cần đáp ứng những luật đại số nhất định.

### Tính kết hợp (*associativity*)

Một phép `combine` có tính kết hợp nếu:

\[
(a\oplus b)\oplus c = a\oplus(b\oplus c)
\]

Ví dụ, cộng số nguyên (trong miền không tràn số) có tính kết hợp:

```text
(100 + 200) + 300 = 100 + (200 + 300) = 600
```

Vì vậy có thể gom từng nhóm rồi gộp:

```mermaid
flowchart LR
    A["100, 200"] --> B["Worker 1: sum = 300"]
    C["300"] --> D["Worker 2: sum = 300"]
    B --> E["Gộp kết quả = 600"]
    D --> E
```

Ngược lại, phép trừ **không kết hợp**:

```text
(100 - 200) - 300 = -400
100 - (200 - 300) = 200
```

Nếu tự ý phân vùng rồi gộp bằng phép trừ, kết quả có thể khác cách fold tuần tự ban đầu.

### Phần tử đơn vị (*identity*)

Một giá trị `e` là phần tử đơn vị của phép gộp `⊕` nếu:

\[
e\oplus a=a\quad\text{và}\quad a\oplus e=a
\]

Các cặp quen thuộc:

| Phép gộp | Phần tử đơn vị | Ghi chú |
| --- | --- | --- |
| Cộng số | `0` | Cẩn thận tràn số và sai số dấu phẩy động |
| Nhân số | `1` | Cẩn thận tràn số |
| Nối danh sách | Danh sách rỗng `[]` | Cần giữ thứ tự nếu thứ tự mang ý nghĩa |
| Hợp tập hợp | Tập rỗng `∅` | Có thể gộp phần tử trùng |
| `max` trên miền hữu hạn | Giá trị nhỏ nhất hợp lệ hoặc kiểu tùy chọn | Không nên tùy tiện chọn 0 |

Phép gộp có tính kết hợp và phần tử đơn vị tạo thành một **monoid** trên miền dữ liệu tương ứng. Đây là cấu trúc hữu ích cho các reduction phân tán vì có thể tính từng phân vùng và gộp lại.

### Tính giao hoán (*commutativity*) là yêu cầu khác

`a ⊕ b = b ⊕ a` là **giao hoán**. Khi runtime có thể thay đổi thứ tự các phần kết quả, giao hoán giúp bảo toàn giá trị. Nối chuỗi là phép kết hợp nhưng **không giao hoán**: `"ab" + "cd"` khác `"cd" + "ab"`. Vì vậy, nếu đầu ra yêu cầu đúng thứ tự, runtime phải giữ thứ tự gốc hoặc mang thông tin vị trí để sắp xếp khi gộp.

Đối với số dấu phẩy động, phép cộng có thể cho kết quả hơi khác khi đổi cách nhóm do làm tròn. Với tiền tệ, ưu tiên số nguyên theo đơn vị nhỏ nhất hoặc `BigDecimal` với chính sách làm tròn rõ ràng. Khi cần kết quả bit-for-bit ổn định, phải kiểm soát thứ tự kết hợp, kiểu số và chính sách chạy song song.

### Trạng thái có thể thay đổi (*mutable state*) cần được quản lý

Một collector có thể dùng danh sách hoặc map mutable để tích lũy. Khi chạy song song, **mỗi phân vùng phải có trạng thái riêng**, sau đó gộp qua hàm combiner an toàn. Không dùng chung một `ArrayList` hoặc `HashMap` mutable như identity chia sẻ giữa các worker nếu API không bảo đảm đồng bộ. Việc “toán tử chạy được” chưa đảm bảo kết quả đúng khi tăng số luồng.

## 5. `aggregate`: trạng thái tổng hợp theo nhóm, khóa hoặc cửa sổ

Thuật ngữ **`aggregate`** thường chỉ một phép tổng hợp tổng quát hơn: mỗi đầu vào cập nhật một trạng thái, rồi một hàm kết thúc chuyển trạng thái đó thành đầu ra. Tùy framework, operator còn có thể nhóm theo khóa, tách theo cửa sổ, hỗ trợ gộp trạng thái phân vùng hoặc phát kết quả nhiều lần.

Hãy hình dung một phép tổng hợp có bốn thành phần:

```text
create()              -> trạng thái ban đầu
add(state, item)       -> trạng thái sau khi nhận một phần tử
merge(stateA, stateB)  -> gộp hai trạng thái từng phân vùng
finish(state)          -> kết quả cho người dùng
```

Ở một số API, `aggregate` chỉ có hàm `add` và không hỗ trợ `merge`; khi đó runtime không thể tùy ý tổng hợp hai phần dữ liệu bằng cách gộp trạng thái. Một phép tổng hợp cần chạy phân tán hiệu quả thường thiết kế được `merge` thỏa tính kết hợp.

### Ví dụ: tính trung bình bằng tổng và số lượng

Muốn tính giá trị trung bình, trạng thái nên giữ cả:

```text
State = (sum, count)
initial = (0, 0)
add((sum, count), x) = (sum + x, count + 1)
merge((s1, c1), (s2, c2)) = (s1 + s2, c1 + c2)
finish((sum, count)) = sum / count, nếu count > 0
```

Với các phần tử `[100, 200, 900]`:

| Phân vùng | Phần tử | Trạng thái cục bộ |
| --- | --- | --- |
| P1 | `[100, 200]` | `(300, 2)` |
| P2 | `[900]` | `(900, 1)` |
| **Gộp** | Tất cả | **`(1200, 3)`** |

Kết quả đúng là `1200 / 3 = 400`. Nếu mỗi worker chỉ gửi trung bình cục bộ, rồi lấy trung bình của `150` và `900`, kết quả sẽ thành `525` — **sai vì hai nhóm có số phần tử khác nhau**. Muốn tổng hợp phân tán chính xác, phải gộp thống kê **đủ thông tin**, chẳng hạn `(sum,count)`, rồi mới tính trung bình.

Với tập rỗng, `(0,0)` là trạng thái hợp lệ nhưng phép chia cho 0 không hợp lệ. `finish` nên trả kiểu tùy chọn, trạng thái không có kết quả hoặc lỗi nghiệp vụ được định nghĩa rõ; không tự động trả 0 như thể trung bình có giá trị thực.

### Nhóm theo khóa (*keyed aggregation*)

Giả sử mỗi sự kiện chứa `customerId` và `amountVnd`. Ta muốn tính tổng cho từng khách hàng:

```mermaid
flowchart LR
    A["Giao dịch đầu vào"] --> B["Đọc customerId"]
    B --> C["Phân vùng theo khóa"]
    C --> D["Trạng thái khách hàng A"]
    C --> E["Trạng thái khách hàng B"]
    C --> F["Trạng thái khách hàng khác"]
    D --> G["Đầu ra tổng hợp"]
    E --> G
    F --> G
```

Mỗi khóa có một trạng thái riêng. Không được cộng giao dịch của khách hàng A vào state của B. Trong ứng dụng phân tán, các sự kiện cùng khóa thường được chuyển tới cùng phân vùng logic hoặc được tổng hợp cục bộ rồi hợp nhất theo khóa.

### Tổng hợp theo cửa sổ (*windowed aggregation*)

Một luồng sự kiện có thể không bao giờ kết thúc. Nếu chỉ tính một `reduce` toàn bộ luồng và chờ `onComplete`, kết quả cuối có thể **không bao giờ được phát**. Vì vậy streaming thường tổng hợp theo cửa sổ:

```text
keyBy(customerId)
  -> window(eventTime, 1 phút)
  -> aggregate(
         create = (0, 0),
         add    = cộng amount và tăng count,
         merge  = cộng hai trạng thái,
         finish = tính tổng và trung bình
     )
  -> sink
```

Đây là **pseudocode** mô tả ngữ nghĩa, không phải API chuẩn của một thư viện cụ thể.

Cửa sổ có thể được xác định bằng thời gian xử lý (*processing time*), thời gian sự kiện (*event time*), số phần tử hoặc phiên hoạt động. Với cửa sổ event time, watermark thường giúp runtime quyết định khi nào đã đến thời điểm phát kết quả theo chính sách. Sự kiện đến muộn có thể bị loại, đưa vào nhánh riêng hoặc làm kết quả đã phát được cập nhật; điều này tùy cấu hình lateness và trigger.

Đừng đánh đồng **cửa sổ đóng** với **toàn bộ luồng kết thúc**. Các cửa sổ có thể liên tục hoàn tất và phát kết quả trong khi luồng vẫn hoạt động.

## 6. Ví dụ Java 17: `reduce` và tổng hợp bằng trạng thái

Java Streams có hai nhóm API hữu ích:

- `reduce` kết hợp phần tử bằng phép toán có hợp đồng rõ ràng. Khi chạy song song, phép gộp phải thỏa những luật tương ứng.
- `collect` dùng `Collector` để tích lũy vào cấu trúc, thường thích hợp cho `groupingBy`, thống kê nhiều trường hoặc trạng thái mutable có combiner đúng.

Ví dụ sau dùng **trạng thái immutable** để tránh chia sẻ state mutable giữa các nhánh chạy song song:

```java
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class AggregationDemo {
    record Payment(String region, long amountVnd) {}

    record Stats(long sum, long count) {
        static Stats empty() {
            return new Stats(0L, 0L);
        }

        Stats merge(Stats other) {
            return new Stats(
                sum + other.sum,
                count + other.count
            );
        }

        double average() {
            if (count == 0L) {
                throw new IllegalStateException("Không có phần tử");
            }
            return (double) sum / count;
        }
    }

    public static void main(String[] args) {
        List<Payment> payments = List.of(
            new Payment("Bac", 100),
            new Payment("Nam", 200),
            new Payment("Bac", 300)
        );

        // Reduce có identity: tập rỗng trả về 0.
        long total = payments.stream()
            .map(Payment::amountVnd)
            .reduce(0L, Long::sum);

        // Reduce không có identity: tập rỗng trả Optional.empty().
        Optional<Long> largest = payments.stream()
            .map(Payment::amountVnd)
            .reduce(Long::max);

        // Mỗi phần tử thành Stats(amount, 1); các Stats có thể gộp.
        Stats all = payments.parallelStream()
            .map(p -> new Stats(p.amountVnd(), 1L))
            .reduce(Stats.empty(), Stats::merge);

        // Aggregate theo khóa vùng bằng groupingBy + reducing downstream.
        Map<String, Stats> byRegion = payments.parallelStream()
            .collect(Collectors.groupingBy(
                Payment::region,
                Collectors.reducing(
                    Stats.empty(),
                    p -> new Stats(p.amountVnd(), 1L),
                    Stats::merge
                )
            ));

        System.out.println("Total: " + total);
        System.out.println("Largest: " + largest);
        System.out.println("All: " + all);
        System.out.println("Average: " + all.average());
        System.out.println("Regions: " + new TreeMap<>(byRegion));
    }
}
```

Kết quả với dữ liệu mẫu:

```text
Total: 600
Largest: Optional[300]
All: Stats[sum=600, count=3]
Average: 200.0
Regions: {Bac=Stats[sum=400, count=2], Nam=Stats[sum=200, count=1]}
```

Trong ví dụ, `Stats::merge` kết hợp hai trạng thái bằng cộng `sum` và `count`, nên có thể gộp từng nhánh. `TreeMap` chỉ dùng để hiển thị các vùng theo thứ tự ổn định; `groupingBy` không hứa hẹn thứ tự duyệt của `Map` kết quả.

### Vì sao `reduce` với state mutable thường dễ sai?

Không nên viết:

```java
// Ví dụ SAI về mô hình song song; không sử dụng.
// List<Integer> shared = new ArrayList<>();
// values.parallelStream().reduce(
//     shared,
//     (list, value) -> { list.add(value); return list; },
//     (a, b) -> { a.addAll(b); return a; }
// );
```

Identity `shared` là một đối tượng mutable, có thể bị các nhánh dùng chung; phép cập nhật in-place không phù hợp với hợp đồng reduction không trạng thái của `Stream.reduce`. Với bài toán tạo danh sách, dùng `collect(Collectors.toList())` hoặc một `Collector` thích hợp. Với thống kê cộng dồn, dùng trạng thái immutable như `Stats` hoặc collector có supplier cấp trạng thái riêng cho mỗi phân vùng.

**Lưu ý về số học:** ví dụ dùng kiểu `long` để minh họa. Với dữ liệu có thể vượt giới hạn `long`, cần kiểm tra overflow hoặc dùng kiểu số lớn hơn; với giao dịch tài chính, quy ước đơn vị và làm tròn phải được nêu rõ.

### Phiên bản `fold` trong API Java Streams

Java không gọi phương thức bên dưới là `fold`, nhưng overload `reduce(identity, accumulator, combiner)` có thể dùng **kiểu trạng thái khác** kiểu dữ liệu đầu vào:

```java
// Có thể đặt trong main của AggregationDemo ở trên.
Stats folded = payments.stream().reduce(
    Stats.empty(),
    (state, payment) ->
        state.merge(new Stats(payment.amountVnd(), 1L)),
    Stats::merge
);
// folded: Stats[sum=600, count=3]
```

Ở đây:

- **`identity`:** `Stats.empty()` trả state trung tính.
- **`accumulator`:** thêm một `Payment` vào `Stats`.
- **`combiner`:** gộp hai `Stats` nếu pipeline được phân chia.

Đối với overload ba tham số, accumulator và combiner phải tương thích theo hợp đồng của `Stream.reduce`; state immutable và phép gộp có tính kết hợp giúp phép tổng hợp hoạt động đúng khi đổi giữa chạy tuần tự và song song.

## 7. `CompletableFuture`: đợi nhiều tác vụ rồi tổng hợp

Trong một đồ thị DAG của các tác vụ bất đồng bộ, các nhánh có thể tính giá trị độc lập. Nút tổng hợp chỉ đủ điều kiện khi các nhánh cần thiết đã hoàn tất. `CompletableFuture.allOf` mô tả một **barrier**: đợi các future được cung cấp kết thúc trước khi xử lý kết quả.

```mermaid
flowchart LR
    A["Tính nhánh A"] --> D["allOf"]
    B["Tính nhánh B"] --> D
    C["Tính nhánh C"] --> D
    D --> E["reduce / aggregate"]
    E --> F["Kết quả"]
```

Giả sử mỗi nhánh trả một khoản tiền `Long`. Có thể viết phương thức tổng hợp bằng trạng thái `Stats` đã định nghĩa ở phần trước:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

// Đặt bên trong AggregationDemo, dùng record Stats của ví dụ trước.
static CompletableFuture<Stats> summarize(
    List<CompletableFuture<Long>> branches
) {
    CompletableFuture<Void> ready = CompletableFuture.allOf(
        branches.toArray(new CompletableFuture<?>[0])
    );

    // Hàm bên trong chỉ thực thi khi barrier thành công.
    return ready.thenApply(ignored ->
        branches.stream()
            .map(CompletableFuture::join)
            .map(value -> new Stats(value, 1L))
            .reduce(Stats.empty(), Stats::merge)
    );
}
```

Nếu một nhánh hoàn tất ngoại lệ, `allOf` cũng hoàn tất ngoại lệ và `thenApply` ở trên không chạy bình thường. Cần có chính sách khi thiếu đầu vào: fail-fast theo yêu cầu nghiệp vụ, retry, giá trị dự phòng hoặc chỉ tổng hợp những nhánh thành công. **Không âm thầm coi lỗi là 0**, vì làm vậy thay đổi ý nghĩa của phép tổng hợp.

Với danh sách nhánh rỗng, `allOf` hoàn tất ngay và hàm trả `Stats.empty()`. Điều này đúng cho **tổng và số lượng**, nhưng `average()` vẫn phải xử lý `count == 0`. Nếu có hàng triệu nhánh, không nên tạo toàn bộ future cùng lúc; cần giới hạn độ song song để tránh quá tải executor, bộ nhớ hoặc hệ thống downstream.

### Vì sao không `join()` từng nhánh ngay khi tạo?

```java
// Cách sau làm giảm khả năng song song nếu future được tạo từng lượt:
// for (Input item : inputs) {
//     Long value = CompletableFuture
//         .supplyAsync(() -> compute(item), executor)
//         .join(); // Chờ trước khi tạo tác vụ tiếp theo.
// }
```

Thay vào đó, hãy tạo những future độc lập trong giới hạn tài nguyên, rồi tổng hợp sau một barrier. Nếu phần tử thứ hai phụ thuộc đầu ra của phần tử thứ nhất, cần mô tả quan hệ tuần tự bằng `thenCompose` hoặc cách tương đương; không tự ý chạy song song khi phụ thuộc dữ liệu chưa thỏa mãn.

## 8. Reactive Streams: tích lũy theo từng `onNext` và phát khi có điều kiện

Trong một subscription Reactive Streams, `onNext(item)` có thể cập nhật state nhiều lần. `onComplete()` báo nguồn đã kết thúc bình thường; `onError(cause)` báo kết thúc vì lỗi. Nếu muốn công bố **một kết quả duy nhất khi nguồn hữu hạn hoàn tất**, ta có thể tích lũy trong subscriber và phát kết quả ở `onComplete`.

Java cung cấp giao diện `java.util.concurrent.Flow.Subscriber`:

```java
import java.util.concurrent.Flow;

public final class SumSubscriber implements Flow.Subscriber<Long> {
    private Flow.Subscription subscription;
    private long sum = 0L;
    private long count = 0L;

    @Override
    public void onSubscribe(Flow.Subscription s) {
        subscription = s;
        subscription.request(1); // Yêu cầu phần tử đầu tiên.
    }

    @Override
    public void onNext(Long amount) {
        sum += amount;
        count++;
        subscription.request(1); // Sau khi xử lý mới cấp thêm demand.
    }

    @Override
    public void onError(Throwable error) {
        System.err.println("Tổng hợp thất bại: " + error);
    }

    @Override
    public void onComplete() {
        System.out.println("Tổng = " + sum + ", số phần tử = " + count);
    }
}
```

Đây là subscriber minh họa; ứng dụng thực cần quy định chính sách tràn `long`, vòng đời subscription, hủy và ghi nhận kết quả cho downstream. Subscriber này **không phát intermediate result**. Một luồng sự kiện chạy liên tục có thể không bao giờ gọi `onComplete`, nên không thể dựa vào đó để lấy báo cáo định kỳ.

Đối với streaming liên tục, có ba cách thường gặp:

1. **`scan` / running accumulation:** phát trạng thái sau mỗi phần tử hoặc mỗi lần cập nhật theo hợp đồng operator.
2. **Windowed aggregate:** phát tổng hợp cho từng cửa sổ khi trigger/watermark đáp ứng điều kiện.
3. **Stateful keyed aggregate:** giữ state theo khóa và phát cập nhật khi có điều kiện nghiệp vụ, ví dụ số dư hoặc tổng số lần nhấp.

Tên API và hình thức phát đầu ra khác nhau giữa các thư viện. Chẳng hạn, một số operator `reduce` chỉ trả kết quả cuối sau khi nguồn hoàn tất; trong khi `scan` phát các trạng thái trung gian. Vì vậy, với nguồn vô hạn, **chọn đúng thời điểm phát kết quả** quan trọng ngang với công thức tính.

### Backpressure trong phép tổng hợp

`request(n)` là demand do subscriber cấp, điều khiển số phần tử upstream được phép gửi theo hợp đồng Reactive Streams. Một phép tổng hợp nhiều đầu vào thành một đầu ra vẫn phải quan tâm đến:

- Tốc độ nhận và cập nhật trạng thái ở upstream;
- Số trạng thái đang lưu theo khóa/cửa sổ;
- Dung lượng buffer cho phần tử đến nhanh hoặc đến lệch thứ tự;
- Khả năng downstream tiếp nhận các kết quả tổng hợp, nhất là khi nhiều cửa sổ đóng cùng lúc.

Backpressure **không thay thế giới hạn kích thước trạng thái**. Ví dụ, ngay cả khi tốc độ đầu vào có giới hạn, một tập khóa mới liên tục xuất hiện vẫn có thể làm `Map<key, state>` lớn vô hạn nếu không có TTL, eviction, đóng cửa sổ hoặc chính sách lưu trữ thích hợp.

## 9. Tích lũy trong hệ phân tán: đúng công thức vẫn chưa đủ

Trong môi trường phân tán, một phép gộp đúng về đại số có thể vẫn cho kết quả sai vì dữ liệu **bị lặp, mất hoặc đến muộn**.

### Dữ liệu lặp và retry

Phép cộng có tính kết hợp và giao hoán, nhưng **không có tính lũy đẳng**:

```text
sum(100, 200) = 300
sum(100, 200, 200) = 500  // 200 được xử lý lại.
```

Với pipeline có khả năng giao sự kiện ít nhất một lần (*at-least-once*), một bản ghi có thể được phát lại sau retry hoặc phục hồi. Nếu nghiệp vụ đòi hỏi tổng chính xác, cần thiết kế idempotency/deduplication dựa trên mã giao dịch hoặc áp dụng cơ chế checkpoint/commit có bảo đảm phù hợp của nền tảng. Tính kết hợp của phép cộng **không tự loại bỏ trùng lặp**.

### Checkpoint và trạng thái

Một phép tổng hợp theo khóa/cửa sổ có thể giữ nhiều state đang hoạt động. Khi worker hỏng, runtime cần khôi phục state tương ứng với vị trí đã xử lý của các nguồn để tránh mất hoặc cộng trùng. Việc checkpoint state mà không đồng bộ với offset/sự kiện đầu vào có thể dẫn đến kết quả không nhất quán sau phục hồi.

Nếu sink ghi kết quả ra hệ thống bên ngoài, **exactly-once trong nội bộ một framework không tự bảo đảm exactly-once cho mọi side effect bên ngoài**. Cần kiểm tra cơ chế commit/transaction hoặc tính idempotent của sink.

### Thứ tự và thời gian

- **Cộng, đếm, min/max:** thường không phụ thuộc thứ tự giá trị, nhưng vẫn chịu ảnh hưởng bởi duplicate, tràn số và cách xử lý dữ liệu thiếu.
- **Nối chuỗi, xây danh sách, lấy “giá trị cuối”:** phải xác định thứ tự, timestamp hoặc version; thứ tự arrival không nhất thiết là thứ tự sự kiện.
- **Cửa sổ event time:** cần định nghĩa watermark, allowed lateness, sửa kết quả đã phát hay bỏ sự kiện trễ.
- **Tổng hợp có điều kiện:** nếu sự kiện lỗi hoặc không hợp lệ bị lọc ra, phải ghi rõ nó ảnh hưởng thế nào đến count và mẫu số của thống kê.

Khi cần đầu ra tái lập, hãy lưu rõ thứ tự tính, chính sách làm tròn và thông tin phiên bản; không dựa vào lịch chạy tình cờ của các worker.

## 10. Chọn toán tử và tránh lỗi thường gặp

| Nhu cầu | Lựa chọn thường phù hợp | Điểm cần chú ý |
| --- | --- | --- |
| Duyệt danh sách theo thứ tự và xây state khác kiểu phần tử | `foldLeft` | Seed, thứ tự, side effect và độ sâu dữ liệu |
| Tổng/min/max trên tập hữu hạn | `reduce` | Identity, tập rỗng, tính kết hợp nếu chạy song song |
| Tính tổng và trung bình cùng lúc | `aggregate` với `(sum,count)` | Không lấy trung bình các trung bình cục bộ |
| Tính doanh thu theo khách hàng | `keyBy` / `groupBy` + aggregate | Phân vùng theo khóa, quản lý state, skew |
| Số liệu theo phút trên luồng không kết thúc | Windowed aggregate | Trigger, watermark, lateness và TTL |
| Cập nhật tổng sau từng sự kiện | `scan` / running aggregate | Tần suất phát, demand, ghi state |
| Tập hợp kết quả từ các future độc lập | `allOf` + reduce/aggregate | Lỗi từng nhánh, giới hạn số future |
| Thu thập phần tử thành `List` hoặc `Map` | `collect` / collector phù hợp | Không dùng shared mutable identity với `reduce` |

Các sai lầm đáng tránh:

1. **Dùng phép gộp không kết hợp rồi chạy song song:** kết quả có thể thay đổi khi đổi số worker.
2. **Chọn identity sai:** ví dụ lấy `max` với identity 0 trên tập số âm sẽ cho kết quả sai.
3. **Gộp các giá trị trung bình cục bộ bằng trung bình đơn giản:** bỏ qua kích thước từng nhóm.
4. **Chờ kết thúc của stream vô hạn để xuất báo cáo:** nút giữ state nhưng không công bố kết quả.
5. **Giữ state theo khóa không giới hạn:** gây tăng bộ nhớ và áp lực lên checkpoint.
6. **Nhầm kết thúc, timeout và lỗi:** phát kết quả cuối thiếu dữ liệu hoặc che giấu thất bại.
7. **Bỏ qua dữ liệu trùng khi retry:** tổng bị tăng dù phép cộng có tính kết hợp.
8. **Bỏ qua hợp đồng của `null` và trường thiếu:** tự động xem dữ liệu lỗi như số 0 có thể làm sai thống kê.

## 11. Bài tập tự kiểm tra

**Câu 1.** Tính `foldLeft(10, [2,3], (acc,x) -> acc - x)`. Nếu chia dãy thành hai phân vùng rồi dùng phép trừ để gộp kết quả, có chắc giữ nguyên kết quả không?

*Đáp án:* Kết quả fold tuần tự là `(10 - 2) - 3 = 5`. Phép trừ không có tính kết hợp nên không được tùy ý thay đổi thứ tự nhóm hoặc cách gộp.

**Câu 2.** `reduce` không seed trên danh sách rỗng có trả về số 0 không?

*Đáp án:* Không nhất thiết. Ví dụ `Java Stream.reduce(BinaryOperator)` trả `Optional.empty()`. Với `reduce(0, sum)`, danh sách rỗng trả về 0 vì identity được chỉ định.

**Câu 3.** Worker A xử lý `[10,20,30]`, worker B xử lý `[100]`. Trung bình toàn bộ là bao nhiêu? Vì sao không lấy trung bình của hai giá trị trung bình cục bộ?

*Đáp án:* Tổng là `160`, số phần tử là `4`, trung bình `40`. Trung bình của `20` và `100` là `60`, sai vì hai nhóm có kích thước khác nhau. Phải gộp `(sum,count)`.

**Câu 4.** Một Publisher liên tục phát giao dịch và không bao giờ gửi `onComplete`. Có nên dùng một `reduce` chỉ phát đầu ra khi hoàn tất để tính doanh thu theo phút?

*Đáp án:* Không. Hãy dùng windowed aggregate hoặc trigger định kỳ, với chính sách xử lý thời gian sự kiện, lateness và state.

**Câu 5.** Một giao dịch 200 được xử lý, rồi bị phát lại sau sự cố. Chỉ dùng toán tử cộng có bảo đảm tổng đúng không?

*Đáp án:* Không. Cần cơ chế chống trùng/deduplication hoặc bảo đảm xử lý và commit phù hợp. Phép cộng có tính kết hợp nhưng không lũy đẳng.

**Câu 6.** Hai worker cùng dùng một `ArrayList` mutable làm identity cho `reduce` chạy song song. Rủi ro là gì?

*Đáp án:* Có thể gặp race condition, trùng phần tử, sai thứ tự hoặc vi phạm hợp đồng reduction. Hãy dùng collector cấp trạng thái độc lập cho từng phân vùng hoặc state immutable với combiner đúng.

## Ghi nhớ

**`fold`** nhấn mạnh việc bắt đầu từ một trạng thái và cập nhật lần lượt qua các phần tử. **`reduce`** nhấn mạnh phép kết hợp các phần tử hoặc kết quả trung gian, thường cần tính kết hợp và identity đúng để chạy song song an toàn. **`aggregate`** diễn tả việc tổng hợp bằng trạng thái riêng, có thể có các bước khởi tạo, cộng dồn, gộp phân vùng và kết thúc, thường theo khóa hoặc cửa sổ.

Trong dataflow thực tế, để một phép tích lũy vừa **đúng** vừa **vận hành ổn định**, phải xác định phạm vi tổng hợp, xử lý dữ liệu rỗng, thuộc tính đại số của phép gộp, thời điểm phát đầu ra, khả năng backpressure, giới hạn state và cơ chế phục hồi khi có lỗi hoặc sự kiện trùng. Một công thức tổng đúng trên một máy chỉ trở thành phép tổng hợp phân tán đáng tin cậy khi các hợp đồng đó được mô tả và thực thi rõ ràng.
