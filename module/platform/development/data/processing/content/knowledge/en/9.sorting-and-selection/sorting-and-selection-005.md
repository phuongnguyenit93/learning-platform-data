# Sắp xếp ổn định và nhu cầu bảo toàn thứ tự tương đối

> **Chương:** Sắp xếp và lựa chọn  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp với Java Collections và Stream API; xem xét batch, streaming, xử lý phân tán, trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Một hệ thống xử lý danh sách giao dịch cần xếp các bản ghi theo mức ưu tiên giảm dần. Nếu ba giao dịch cùng ưu tiên, người dùng mong chúng **giữ nguyên thứ tự nhận vào** để đối soát dễ dàng. Một thuật toán có thể cho ra các mức ưu tiên đúng thứ tự nhưng đảo vị trí ba giao dịch ấy. Khi đó, kết quả vẫn “đã sắp xếp”, nhưng đã phá vỡ yêu cầu nghiệp vụ.

**Sắp xếp ổn định (stable sort)** giải quyết đúng vấn đề này: những phần tử được bộ so sánh coi là *bằng nhau* phải giữ nguyên thứ tự tương đối như trong dãy đầu vào. Tính ổn định đặc biệt hữu ích khi xử lý dữ liệu nhiều tiêu chí, chọn top-K, hiển thị bản ghi đồng hạng và ghép nhiều bước biến đổi. Tuy nhiên, sắp xếp ổn định **không tự tạo ra một thứ tự đầu vào nhất quán** nếu nguồn vốn không có thứ tự hoặc các partition phát dữ liệu không có quy ước gộp chung.

## 1. Kết quả cần đạt

Sau bài này, người học có thể:

1. Phát biểu chính xác tính ổn định bằng comparator và vị trí của các phần tử, phân biệt ổn định với sắp xếp đúng khóa.
2. Giải thích vì sao việc giữ thứ tự tương đối quan trọng trong bảng xếp hạng, lịch xử lý, kiểm toán, lọc và chọn top-K.
3. Dùng các API Java như `List.sort`, `Collections.sort`, `Arrays.sort` cho đối tượng và `Stream.sorted` đúng với hợp đồng ổn định.
4. Phân biệt thứ tự gặp phần tử (*encounter order*), thứ tự khóa trong map, thứ tự xử lý đồng thời và thứ tự toàn cục trong hệ thống phân tán.
5. Kết hợp nhiều khóa theo `Comparator.thenComparing` hoặc nhiều lượt sắp xếp ổn định; biết khi nào cần khóa phụ để bảo đảm tính xác định.
6. Thiết kế pipeline cho batch, streaming/cửa sổ và xử lý phân tán mà không vô tình mất thứ tự; kiểm thử được cả các trường hợp có khóa bằng nhau.

## 2. Ổn định nghĩa là gì?

Giả sử danh sách đầu vào theo thứ tự:

| Vị trí ban đầu | Giao dịch | Mức ưu tiên |
| ---: | --- | ---: |
| 0 | A | 2 |
| 1 | B | 1 |
| 2 | C | 2 |
| 3 | D | 2 |
| 4 | E | 1 |

Sắp xếp **giảm dần theo mức ưu tiên** có thể cho:

- **Ổn định:** `A, C, D, B, E`. Nhóm ưu tiên 2 giữ `A → C → D`, nhóm ưu tiên 1 giữ `B → E`.
- **Không ổn định:** `D, A, C, E, B`. Mọi mức ưu tiên vẫn theo thứ tự giảm dần, nhưng các giao dịch cùng ưu tiên đã đổi vị trí.

Nếu `compare(a, b) == 0`, comparator coi hai phần tử bằng nhau **theo tiêu chí sắp xếp**, ngay cả khi `a.equals(b)` là `false`. Ví dụ, hai đơn hàng khác ID có thể cùng mức ưu tiên.

Phát biểu hình thức: với dãy đầu vào `x₀, x₁, ..., xₙ₋₁`, phép sắp xếp theo comparator `cmp` là ổn định nếu với mọi `i < j` mà `cmp(xᵢ, xⱼ) == 0`, phần tử `xᵢ` vẫn đứng trước `xⱼ` trong đầu ra.

Điều kiện này **không buộc** hai phần tử có mức ưu tiên khác nhau giữ nguyên thứ tự. Bản chất của sắp xếp là di chuyển các phần tử để thỏa thứ tự khóa; tính ổn định chỉ bảo vệ thứ tự *bên trong mỗi nhóm khóa bằng nhau*.

### Đồ họa trực quan

```text
Input (theo thứ tự gặp):       A(2)  B(1)  C(2)  D(2)  E(1)
                                     |           |
Sort ưu tiên giảm dần:         A(2)  C(2)  D(2)  B(1)  E(1)
                              \______ ___/      \___/
                                 A,C,D            B,E
                          thứ tự nội bộ không đổi
```

## 3. Vì sao thứ tự tương đối có ý nghĩa?

### 3.1. Giữ tính nhất quán cho người dùng

Nếu dashboard chỉ yêu cầu “ưu tiên cao trước”, các bản ghi cùng ưu tiên thường cần giữ thứ tự đã hiển thị trước đó. Nếu thứ tự đồng hạng thay đổi ngẫu nhiên mỗi lần làm mới, người dùng khó so sánh và dễ tưởng dữ liệu đã thay đổi.

Tuy nhiên, **ổn định chỉ giữ thứ tự của đầu vào của lần chạy đó**. Nếu nguồn API trả các bản ghi bằng nhau theo thứ tự khác giữa các lần truy vấn, stable sort sẽ bảo toàn *hai thứ tự đầu vào khác nhau* và vẫn cho hai kết quả khác nhau. Khi cần trang kết quả cố định qua nhiều lần chạy, phải thiết kế **khóa phụ xác định**.

### 3.2. Bảo vệ thứ tự đến trong một luồng có thứ tự

Ví dụ, hệ thống nhận hai lệnh cùng ưu tiên trong một partition và có quy tắc “đến trước được xét trước”. Nếu bảng đang xếp theo ưu tiên, stable sort bảo vệ thứ tự hai lệnh trong partition **khi đầu vào đã có thứ tự đến đáng tin cậy**.

Không nên dùng tính ổn định để ngầm tuyên bố công bằng FIFO trên nhiều nguồn đồng thời nếu chưa định nghĩa “đến trước” theo một timestamp, sequence number hoặc thứ tự chung do hệ thống phân xử cung cấp.

### 3.3. Kết hợp thứ tự nhiều tiêu chí

Bảng tổng hợp trước tiên được sắp theo thời gian tăng dần; sau đó sắp ổn định theo mức ưu tiên giảm dần. Trong mỗi nhóm ưu tiên, thứ tự thời gian từ lượt sắp trước vẫn được giữ.

Điều này tạo thứ tự đa khóa bằng cách sắp từ **khóa phụ trước, khóa chính sau**. Nếu dùng thuật toán không ổn định ở lượt cuối, kết quả lượt trước có thể bị phá.

### 3.4. Giải thích lựa chọn top-K

Khi danh sách đã sắp ổn định theo điểm giảm dần, `limit(K)` ưu tiên các bản ghi xuất hiện trước trong nhóm đồng điểm ở vị trí ranh giới. Đây là một chính sách có ý nghĩa nếu “thứ tự đầu vào” là thông tin nghiệp vụ đáng tin cậy. Với báo cáo phải tái lập độc lập với đầu vào, nên thêm khóa phụ rõ ràng.

## 4. API Java nào bảo đảm sắp xếp ổn định?

| API | Đặc tính quan trọng | Chú ý |
| --- | --- | --- |
| `List.sort(Comparator)` | Sắp xếp **ổn định** các phần tử trong list | Thay đổi chính list; list phải cho phép `set` |
| `Collections.sort(List, Comparator)` | Sắp xếp **ổn định** | Thao tác trên list gốc; API thường quy về `List.sort` |
| `Arrays.sort(T[], Comparator)` | Sắp xếp **ổn định** cho mảng đối tượng | Khác với xử lý mảng kiểu nguyên thủy |
| `Stream.sorted(Comparator)` | **Ổn định trên ordered stream** | Với unordered stream, không bảo đảm ổn định |
| `Stream.sorted()` | Ổn định trên ordered stream với thứ tự tự nhiên | Phần tử phải hỗ trợ so sánh theo thứ tự tự nhiên |
| `PriorityQueue` | Không cung cấp thứ tự FIFO cho các phần tử có cùng mức ưu tiên | Lấy phần tử theo comparator; thứ tự đồng hạng không được bảo đảm |
| `HashMap` / `HashSet` | Không bảo đảm encounter order theo thứ tự thêm | Lấy `values()` hoặc `stream()` làm nguồn không tạo thứ tự gốc đáng tin |
| `LinkedHashMap` / `LinkedHashSet` | Duy trì một thứ tự duyệt được định nghĩa theo cấu hình cấu trúc | Có ích khi cần giữ insertion order, nhưng phải kiểm tra cách cập nhật / truy cập |

**Không suy diễn tính ổn định từ tên thuật toán chung.** Với API Java, hãy dựa vào hợp đồng cụ thể của overload và loại dữ liệu. `Arrays.sort(int[])` chỉ có các giá trị `int`, không có payload đi kèm để quan sát “thứ tự tương đối của hai phần tử cùng giá trị”; nếu cần bảo toàn ID gắn với từng số, hãy sắp đối tượng chứa cả khóa và ID.

### List gốc và kết quả mới

```java
List<Row> input = new ArrayList<>(rows);
input.sort(Comparator.comparingInt(Row::priority)); // Sửa input

List<Row> sortedCopy = rows.stream()
    .sorted(Comparator.comparingInt(Row::priority))
    .toList(); // Tạo list kết quả không sửa được (Java 16+)
```

Hai cách trên có thể dùng cùng một comparator ổn định, nhưng khác về **quyền sở hữu dữ liệu**. Trong pipeline nhiều stage, việc sort list gốc có thể khiến stage khác quan sát thứ tự bị thay đổi. Nếu list được chia sẻ, thường nên dùng bản sao hoặc `Stream.sorted().toList()` để công đoạn trước không bị ảnh hưởng.

## 5. Ví dụ Java 17: chứng minh tính ổn định bằng ID

Đoạn sau chạy độc lập với Java 17 trở lên. `Row` chứa ID, vùng, mức ưu tiên, thời điểm sự kiện và chỉ số gặp phần tử đã có trong nguồn; `record` giúp mô hình dữ liệu đầu vào rõ ràng.

```java
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;

public class StableSortingDemo {
    record Row(
        String id,
        String region,
        int priority,
        Instant eventTime,
        long arrivalIndex
    ) {
        Row {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(eventTime, "eventTime");
        }
    }

    private static List<String> ids(List<Row> rows) {
        return rows.stream().map(Row::id).toList();
    }

    static List<Row> stablePriorityDescending(List<Row> rows) {
        return rows.stream()
            .sorted(Comparator.comparingInt(Row::priority).reversed())
            .toList();
    }

    static List<Row> priorityThenTime(List<Row> rows) {
        Comparator<Row> order = Comparator
            .comparingInt(Row::priority).reversed()
            .thenComparing(Row::eventTime)
            .thenComparingLong(Row::arrivalIndex)
            .thenComparing(Row::id);

        return rows.stream().sorted(order).toList();
    }

    public static void main(String[] args) {
        Instant t0 = Instant.parse("2026-11-29T01:00:00Z");

        List<Row> rows = List.of(
            new Row("A", "HCM", 2, t0.plusSeconds(30), 0),
            new Row("B", "HN",  1, t0.plusSeconds(10), 1),
            new Row("C", "HCM", 2, t0.plusSeconds(20), 2),
            new Row("D", "HCM", 2, t0.plusSeconds(40), 3),
            new Row("E", "HN",  1, t0.plusSeconds(50), 4)
        );

        List<Row> stable = stablePriorityDescending(rows);
        if (!ids(stable).equals(List.of("A", "C", "D", "B", "E"))) {
            throw new AssertionError("Stable sort lost relative order");
        }

        List<Row> priorityAndTime = priorityThenTime(rows);
        if (!ids(priorityAndTime)
                .equals(List.of("C", "A", "D", "B", "E"))) {
            throw new AssertionError("Wrong multi-key order");
        }

        // Lượt 1 sắp theo thời gian, lượt 2 sắp ổn định theo
        // ưu tiên: kết quả bằng thứ tự multi-key ở ví dụ này.
        List<Row> twoPass = rows.stream()
            .sorted(Comparator.comparing(Row::eventTime))
            .sorted(Comparator.comparingInt(Row::priority).reversed())
            .toList();

        if (!ids(twoPass).equals(ids(priorityAndTime))) {
            throw new AssertionError("Two-pass sort differs");
        }

        System.out.println(ids(stable));         // [A, C, D, B, E]
        System.out.println(ids(priorityAndTime)); // [C, A, D, B, E]
        System.out.println(ids(twoPass));         // [C, A, D, B, E]
    }
}
```

Giải thích:

1. `stablePriorityDescending` chỉ so sánh `priority`. Với `A`, `C` và `D`, comparator trả 0 cho mọi cặp vì chúng đều có priority 2; sorted giữ nguyên `A → C → D`.
2. `priorityThenTime` so sánh **priority giảm dần**, tiếp đến **eventTime tăng dần**, `arrivalIndex` rồi `id`. Vì các bản ghi ưu tiên 2 có thời gian khác nhau, thứ tự nhóm này trở thành `C → A → D`. Đây là hành vi **đúng theo comparator đa khóa**, không phải stable sort bị lỗi.
3. `twoPass` thực hiện sắp thời gian trước, sau đó sắp ưu tiên ổn định. Lượt sau giữ thứ tự thời gian *giữa các phần tử có priority bằng nhau*. Đây là kỹ thuật **sort khóa phụ trước, khóa chính sau**.
4. `arrivalIndex` trong ví dụ là một chỉ số có trật tự do tập dữ liệu cấp. Nó không tự trở thành sequence toàn cục khi dữ liệu đến từ nhiều partition. `id` là tie-break cuối cùng cho trường hợp comparator khác bằng nhau, với giả định ID là giá trị ổn định và duy nhất.
5. Không có thao tác nào sửa `rows`: `Stream.sorted` tạo kết quả mới; tính ổn định được kiểm tra qua **thứ tự ID**, không chỉ qua dãy `priority`.

### Việc thêm khóa phụ có thể thay đổi ý nghĩa

Nếu yêu cầu là “mức ưu tiên giảm dần, giữ đúng thứ tự đến”, chỉ cần comparator theo priority và một **đầu vào có thứ tự đến đáng tin cậy**. Nếu thêm `thenComparing(Row::eventTime)`, các bản ghi cùng ưu tiên sẽ được xếp lại theo thời gian, phá vỡ chính sách “giữ thứ tự đến” dù danh sách vẫn được stable sort.

Ngược lại, nếu yêu cầu là “mức ưu tiên giảm dần, cùng ưu tiên thì event time sớm trước”, comparator đa khóa mới là đúng. **Ổn định và thứ tự đa khóa là hai hợp đồng khác nhau**: ổn định bảo vệ các phần tử mà comparator thực sự coi là bằng nhau, còn khóa phụ làm nhiều phần tử hết bằng nhau theo comparator.

## 6. Từ một comparator đến nhiều tiêu chí

Java cung cấp những phương thức chính:

```java
Comparator<Row> comparator = Comparator
    .comparingInt(Row::priority).reversed()
    .thenComparing(Row::eventTime)
    .thenComparing(Row::id);
```

Đọc từ trái sang phải: ưu tiên lớn trước; nếu cùng ưu tiên, sự kiện sớm trước; nếu vẫn cùng thời gian, ID theo thứ tự từ điển.

### Những lỗi comparator phổ biến

**Dùng phép trừ để so sánh số nguyên:**

```java
// Sai: có thể tràn int.
Comparator<Row> bad = (a, b) -> b.priority() - a.priority();

// Đúng: dùng phương thức so sánh không bị tràn.
Comparator<Row> good =
    Comparator.comparingInt(Row::priority).reversed();
```

**Quên xử lý null:** nếu `eventTime` có thể thiếu, `Comparator.comparing(Row::eventTime)` có thể ném `NullPointerException`. Cần quy định trước liệu bản ghi thiếu thời gian nên vào luồng lỗi, nằm cuối bảng xếp hạng, hay bị loại. Nếu nghiệp vụ chấp thuận để null ở cuối:

```java
Comparator<Row> byTimeNullLast = Comparator.comparing(
    Row::eventTime,
    Comparator.nullsLast(Comparator.naturalOrder())
);
```

Trong ví dụ class hoàn chỉnh phía trên, constructor đã cấm `eventTime = null` nên không cần comparator xử lý null ở đó.

**Comparator không tuân thủ hợp đồng:** comparator phải nhất quán về dấu, phản đối xứng và bắc cầu. Ví dụ, nếu bộ so sánh tuyên bố `A < B`, `B < C` nhưng `C < A`, kết quả có thể sai hoặc sort phát exception. Comparator không cần bắt buộc phù hợp với `equals` cho mọi trường hợp sort, nhưng với cấu trúc như `TreeSet` và `TreeMap`, `compare(a, b) == 0` khiến hai khóa bị xem là trùng và có thể làm mất phần tử ngoài ý muốn.

**Đảo danh sách đã sort thay vì đảo comparator:**

```java
// Giả sử rows đã sort tăng dần theo priority, các cặp bằng
// nhau đang giữ đúng thứ tự đến.
List<Row> ascending = rows.stream()
    .sorted(Comparator.comparingInt(Row::priority))
    .toList();

// Sai về chính sách giữ thứ tự đồng hạng:
List<Row> reversedList = new java.util.ArrayList<>(ascending);
java.util.Collections.reverse(reversedList);

// Đúng: sắp trực tiếp bằng comparator đảo chiều.
List<Row> descending = rows.stream()
    .sorted(Comparator.comparingInt(Row::priority).reversed())
    .toList();
```

`Collections.reverse` đảo cả thứ tự các phần tử đồng hạng; còn comparator `reversed()` vẫn trả 0 cho các phần tử có khóa bằng nhau, để stable sort giữ thứ tự gốc trong nhóm.

## 7. Tính ổn định chỉ có ý nghĩa khi đầu vào có thứ tự

### 7.1. Ordered stream và unordered stream

```java
List<Row> orderedRows = List.copyOf(rows);

List<Row> preservesTies = orderedRows.stream()
    .sorted(Comparator.comparingInt(Row::priority))
    .toList();
```

`List` thường có encounter order xác định: phần tử ở chỉ số 0, 1, 2... Đối với ordered stream, `sorted` có hợp đồng ổn định. Nhưng khi lấy dữ liệu từ `HashSet` hoặc gọi `unordered()`:

```java
List<Row> noGuaranteedTieOrder = rows.stream()
    .unordered()
    .sorted(Comparator.comparingInt(Row::priority))
    .toList();
```

Không nên khẳng định thứ tự các phần tử cùng priority của `noGuaranteedTieOrder` sẽ theo thứ tự của `rows`. `unordered()` cho phép pipeline bỏ ràng buộc encounter order; stable sort không có thứ tự đầu vào có nghĩa vụ bảo vệ.

### 7.2. `HashMap` không tạo thứ tự lịch sử của dữ liệu

Sau khi group:

```java
Map<String, List<Row>> grouped = rows.stream()
    .collect(Collectors.groupingBy(Row::region));
```

`Collectors.groupingBy` mặc định không cam kết kiểu map hoặc thứ tự duyệt các khóa. Không được suy ra thứ tự vùng `HCM`, `HN` từ thứ tự các dòng nguồn. Nếu yêu cầu giữ **thứ tự xuất hiện đầu tiên của từng vùng** khi chạy tuần tự trên ordered stream, có thể chọn:

```java
Map<String, List<Row>> groupedInEncounterOrder = rows.stream()
    .collect(Collectors.groupingBy(
        Row::region,
        LinkedHashMap::new,
        Collectors.toList()
    ));
```

Cần thêm `import java.util.Map;`, `import java.util.LinkedHashMap;` và `import java.util.stream.Collectors;` cho hai đoạn ví dụ. Việc chọn `LinkedHashMap` bảo đảm thứ tự duyệt khóa theo cấu trúc map trong quá trình tích lũy tuần tự; nó **không sắp xếp các dòng bên trong mỗi nhóm theo priority**. Nếu cần thứ tự riêng cho từng nhóm, áp dụng sắp xếp ổn định lên list của từng nhóm theo comparator đã định.

### 7.3. `distinct`, `limit` và thứ tự đầu vào

Trên ordered stream, `distinct` giữ đại diện xuất hiện đầu tiên cho các phần tử được `equals` coi là trùng. Trên unordered stream, đại diện nào được chọn có thể không xác định. Nếu các sự kiện trùng theo `eventId` nhưng khác các trường khác, `distinct` không đủ: phải có một chính sách dedup theo khóa nghiệp vụ, số phiên bản và cách xử lý xung đột.

`limit(k)` chỉ chọn `k` phần tử đầu theo encounter order (khi nguồn có thứ tự). Do đó:

```java
List<Integer> values = List.of(5, 9, 7);

List<Integer> topTwo = values.stream()
    .sorted(Comparator.reverseOrder())
    .limit(2)
    .toList(); // [9, 7]

List<Integer> firstTwo = values.stream()
    .limit(2)
    .sorted(Comparator.reverseOrder())
    .toList(); // [9, 5]
```

Đổi thứ tự `sorted` và `limit` đổi **ý nghĩa chọn lựa**, không chỉ đổi hiệu năng.

## 8. Kết hợp ổn định với chọn top-K và xử lý đồng hạng

Giả sử cần lấy **3 khách hàng có doanh thu cao nhất**. Nếu vị trí thứ ba có hai khách hàng bằng doanh thu, hệ thống phải trả lời “đồng hạng được giải quyết thế nào?”.

Ba chính sách phổ biến:

| Chính sách | Kết quả khi có đồng hạng | Khi phù hợp |
| --- | --- | --- |
| Stable top-K theo encounter order | Chọn phần tử vào sớm hơn trong danh sách đầu vào có thứ tự | Danh sách hiển thị, hàng đợi có thứ tự đến đã được xác định |
| Top-K với tie-break tường minh | Chọn theo khóa phụ như `customerId`, `eventTime`, sequence | Báo cáo cần tái lập giữa các lần chạy và partition |
| Top-K **bao gồm mọi đồng hạng tại ngưỡng** | Có thể trả về hơn K phần tử | Bảng xếp hạng muốn giữ đầy đủ các trường hợp ngang điểm |

Ví dụ:

```text
Điểm giảm dần: A(100), B(90), C(80), D(80), E(70)
K = 3

Stable top-3:         A, B, C  (C đứng trước D ở nguồn)
All ties at threshold:A, B, C, D  (có 4 phần tử)
Deterministic top-3:  do comparator khóa phụ quyết định
```

Nếu gọi `sorted(...).limit(3)` trên một tập có encounter order không ổn định, “C hay D được chọn” có thể khác giữa các lần chạy. Thêm comparator tie-break rõ ràng hoặc thay đổi chính sách chọn đồng hạng giúp kết quả có thể giải thích.

### Mẫu top-K có tie-break xác định

```java
Comparator<Row> rankOrder = Comparator
    .comparingInt(Row::priority).reversed()
    .thenComparing(Row::eventTime)
    .thenComparing(Row::id);

List<Row> top3 = rows.stream()
    .sorted(rankOrder)
    .limit(3)
    .toList();
```

Đối với tập rất lớn, `sorted(...).limit(k)` có thể cần giữ/sắp nhiều phần tử để lấy ít phần tử. Một heap kích thước K hoặc top-K collector có thể giảm bộ nhớ, nhưng **PriorityQueue không bảo đảm thứ tự đồng hạng**. Khi triển khai tối ưu, phải giữ đúng comparator tổng thể và sắp lại kết quả cuối nếu sink cần thứ tự đã xếp hạng.

### Pagination có thể sai dù đã stable sort

Ví dụ trang 1 lấy 10 dòng và trang 2 lấy 10 dòng tiếp theo từ hai truy vấn độc lập. Nếu dữ liệu nguồn thay đổi giữa hai truy vấn, stable sort không ngăn dòng bị lặp hoặc mất giữa các trang. Để phân trang bền vững, cân nhắc snapshot/as-of version và khóa cuối cùng duy nhất. Keyset pagination cần một **thứ tự tổng thể** để xác định vị trí tiếp theo; nếu comparator chỉ so sánh priority thì nhiều dòng đồng hạng không có ranh giới duy nhất.

## 9. Sắp xếp nhiều lượt và đa khóa: khi nào tương đương?

Giả sử muốn xếp theo **priority giảm dần**, trong mỗi nhóm priority xếp theo **eventTime tăng dần**. Có hai cách:

**Cách A — Comparator đa khóa:**

```java
Comparator<Row> priorityThenTime = Comparator
    .comparingInt(Row::priority).reversed()
    .thenComparing(Row::eventTime);

List<Row> resultA = rows.stream()
    .sorted(priorityThenTime)
    .toList();
```

**Cách B — Hai lượt ổn định:**

```java
List<Row> resultB = rows.stream()
    .sorted(Comparator.comparing(Row::eventTime))
    .sorted(Comparator.comparingInt(Row::priority).reversed())
    .toList();
```

Hai cách cho cùng thứ tự theo các khóa nêu trên **khi cùng comparator, cùng dữ liệu, cùng chính sách null và các phép sort ổn định**. Nếu priority và eventTime đều bằng nhau, cả hai cách giữ encounter order cho các dòng còn đồng hạng.

Không làm ngược kiểu:

```java
// Sai với yêu cầu "priority là khóa chính":
List<Row> wrong = rows.stream()
    .sorted(Comparator.comparingInt(Row::priority).reversed())
    .sorted(Comparator.comparing(Row::eventTime))
    .toList();
```

Ở đây eventTime trở thành **khóa chính** vì lượt sắp cuối có quyền sắp lại các nhóm priority khác nhau.

Khi có nhiều khóa (ví dụ region, priority, eventTime, id), comparator `thenComparing` thường dễ đọc và tránh nhiều lượt sort hơn. Nhiều lượt ổn định vẫn hữu ích khi dữ liệu đã được sắp theo khóa phụ từ stage trước và chỉ cần ưu tiên thêm một khóa chính mới.

## 10. Bối cảnh của pipeline: chuẩn hóa, lọc, join và aggregate

### 10.1. Chuẩn hóa trước khi sắp xếp

Nếu `"hcm"`, `" HCM "` và `"TP.HCM"` được quy định là cùng vùng, cần canonicalize trước phép sắp theo region; nếu không, các bản ghi cùng thực thể có thể bị tách thành nhiều nhóm do chữ hoa, khoảng trắng hoặc bí danh.

Không được “chuẩn hóa” mã định danh bằng cách xóa số 0 đầu hoặc tự suy đoán giá trị thiếu nếu hợp đồng nguồn không cho phép. Thay đổi khóa làm thay đổi comparator và có thể khiến các bản ghi từ hai nhóm khác nhau trở thành đồng hạng giả.

### 10.2. Filter trước và sau sort

Với predicate chỉ dựa trên nội dung bản ghi, không có tác dụng phụ và không phụ thuộc vị trí, `filter(p).sorted(cmp)` và `sorted(cmp).filter(p)` sẽ giữ cùng tập bản ghi và cùng thứ tự sắp trong kết quả, nếu mọi dữ liệu hợp lệ và việc xử lý lỗi được thiết kế tương đương.

Tuy nhiên, **filter dựa vào vị trí hoặc top-K** không có tính chất ấy. `sorted(cmp).limit(K).filter(p)` không tương đương `filter(p).sorted(cmp).limit(K)`: cách đầu có thể trả ít hơn K dòng vì có thể loại sau khi đã chọn top-K.

### 10.3. Join thường không bảo toàn encounter order

Một phép join có thể làm một bản ghi trái khớp nhiều bản ghi phải (one-to-many), gây tăng số dòng. Kết quả join **không tự bảo đảm** giữ thứ tự nguồn nếu implementation không xác định rõ. Nếu cần thứ tự tương đối sau join, hãy mang theo metadata định vị gốc, ví dụ `sourcePartition`, `sourceOffset`, `lineIndex` hoặc `eventTime`, rồi sort kết quả theo chính sách nghiệp vụ.

Chỉ “sort ổn định sau join” là chưa đủ nếu join trả các dòng theo thứ tự không xác định.

### 10.4. Group và tổng hợp làm mất thông tin thứ tự dòng

Sau `groupingBy(region)`, mỗi vùng có thể có nhiều dòng nguồn. Sau `sum(amount)`, chỉ còn tổng theo vùng; thứ tự giữa các giao dịch trong vùng không thể được khôi phục từ tổng.

Nếu báo cáo muốn hiển thị “5 sự kiện gần nhất của mỗi khu vực” cùng tổng tiền, cần duy trì thêm một cấu trúc riêng cho top-K theo timestamp/ID hoặc xuất list đã xếp hạng. Đừng hy vọng một phép stable sort ở cuối có thể tái tạo thứ tự đã bị aggregate làm mất.

### 10.5. Thứ tự khi ghi kết quả

Một `Map` sau collect có thể có thứ tự duyệt không xác định. Nếu API yêu cầu thứ tự theo tổng tiền giảm dần, hãy biến entry thành list và sort bằng comparator có tie-break:

```java
record RegionTotal(String region, BigDecimal total) {}

List<RegionTotal> ranked = totals.entrySet().stream()
    .map(entry -> new RegionTotal(entry.getKey(), entry.getValue()))
    .sorted(Comparator
        .comparing(RegionTotal::total).reversed()
        .thenComparing(RegionTotal::region))
    .toList();
```

Đoạn ví dụ giả định `totals` là `Map<String, BigDecimal>` và có các import tương ứng. Vì `region` được dùng làm tie-break, kết quả tái lập độc lập với thứ tự duyệt map; nếu hai vùng có cùng doanh thu, vùng có mã từ điển nhỏ hơn đứng trước.

## 11. Batch: ổn định chưa đủ để replay được kết quả

Trong một batch từ `List<Row>` có thứ tự cố định, stable sort theo priority tạo thứ tự đồng hạng cố định. Nhưng trong thực tế:

- Truy vấn SQL **không có `ORDER BY`** không cam kết thứ tự hàng; muốn làm nguồn cho chính sách FIFO, cần một cột hoặc cơ chế thứ tự xác thực.
- Nhiều file hoặc partition đọc song song có thể được ghép theo thứ tự tùy lịch chạy; cần quy tắc merge, không dựa vào thời gian task hoàn thành.
- Nếu dữ liệu có cùng timestamp, timestamp một mình chưa tạo **thứ tự tổng thể**; thêm sequence, offset, ID hoặc tiêu chí nghiệp vụ.
- Nếu comparator có quy tắc thay đổi theo thời gian, version hóa comparator/bảng alias/locale để replay có thể giải thích được.
- `Collections.sort` và `List.sort` sửa danh sách được truyền vào; bảo toàn quyền sở hữu hoặc tạo bản sao nếu các stage khác vẫn cần dữ liệu theo thứ tự gốc.

**Công thức thực hành:** muốn một thứ tự kết quả hoàn toàn tái lập, hãy chọn **nguồn dữ liệu cố định + comparator xác định + tie-break ổn định/duy nhất + phiên bản quy tắc cố định**. Stable sort giúp giữ thứ tự trong nhóm đồng hạng nhưng không thay cho bất kỳ yếu tố nào trong bốn yếu tố đó.

## 12. Streaming: cửa sổ, đến trễ và điều tiết tải

Trong một luồng không giới hạn, “sort toàn bộ rồi xuất” thường không khả thi vì chưa bao giờ có bản ghi cuối. Do đó cần định nghĩa phạm vi hữu hạn: từng batch nhỏ, từng cửa sổ thời gian, top-K theo khóa, hoặc một tập sự kiện trong phiên.

```mermaid
flowchart LR
    A["Event đầu vào"] --> B["Parse, normalize key, validate event time"]
    B --> C["Partition theo key / event-time window"]
    C --> D["State cho cửa sổ hữu hạn"]
    D --> E{"Đủ điều kiện phát theo watermark?"}
    E -->|Có| F["Sort theo comparator + tie-break"]
    F --> G["Publish snapshot với window/version"]
    E -->|Chưa| D
    B --> H["Late/invalid event policy"]
    H --> I["Quarantine, drop hoặc cập nhật kết quả"]
```

### 12.1. Event time khác processing time

**Event time** là thời điểm sự kiện được ghi nhận theo nguồn; **processing time** là khi hệ thống thực sự xử lý. Hai sự kiện có eventTime bằng nhau có thể đến ở hai thời điểm xử lý khác nhau. Một stable sort theo eventTime sẽ giữ **thứ tự gặp trong phạm vi tập đã thu thập**, chứ không xác định sự kiện nào thực sự xảy ra trước khi timestamp bằng nhau.

Nếu nghiệp vụ yêu cầu thứ tự nghiêm ngặt, dùng sequence của nguồn hoặc ID có semantics rõ. Không lấy `Instant.now()` làm khóa phụ để “ổn định” một kết quả lịch sử: retry/backpressure có thể đổi giá trị đó.

### 12.2. Watermark và late event

Trong nhiều hệ thống streaming, watermark dùng để ước lượng rằng phần lớn sự kiện trước mốc thời gian nào đó đã được quan sát. Watermark **không tự cam kết** rằng không còn sự kiện muộn. Chính sách cần định nghĩa:

- Cửa sổ nào được phép sort và công bố;
- Sự kiện đến muộn có bị bỏ, được chuyển luồng lỗi, hay cập nhật kết quả;
- Nếu cập nhật, sink dùng `upsert/retraction` hoặc phát kết quả phiên bản mới như thế nào;
- Tie-break dùng khóa nào khi event time trùng và dữ liệu đến sau.

Thứ tự trong một snapshot cửa sổ có thể đúng hoàn toàn nhưng snapshot vẫn cần phiên bản nếu về sau nhận thêm sự kiện muộn.

### 12.3. Top-K liên tục và giới hạn bộ nhớ

Nếu chỉ cần top 10 theo priority cho mỗi region trong 5 phút, có thể giữ heap hoặc ordered state có giới hạn thay vì lưu mọi sự kiện. Để đồng hạng có kết quả xác định, comparator dùng priority và **tie-break** do nguồn cung cấp. Nếu chính sách là “giữ đủ tất cả phần tử bằng điểm thứ K”, kích thước đầu ra và state có thể lớn hơn K, cần quy định giới hạn tài nguyên.

**Backpressure** làm chậm xử lý, thay đổi thứ tự gặp theo lịch nhận và có thể tăng lượng state đang chờ đóng cửa sổ. Stable sort bảo vệ thứ tự của **dữ liệu đã nhận theo một trật tự cụ thể**, nhưng không giải quyết áp lực bộ nhớ hoặc sự thay đổi thứ tự do mạng. Cần watermark, TTL/state cleanup, giới hạn cửa sổ và chiến lược tải phù hợp.

## 13. Xử lý phân tán: thứ tự toàn cục phải được thiết kế

Các partition có thể bảo toàn thứ tự cục bộ nhưng không tự tạo ra thứ tự toàn cục. Ví dụ:

```text
Partition 0: A(priority=2, offset=10), C(priority=2, offset=11)
Partition 1: B(priority=2, offset=7),  D(priority=2, offset=8)
```

“Sort ổn định” trên mỗi partition giữ `A trước C` và `B trước D`. Nhưng khi merge hai partition, không có đủ thông tin để kết luận `A trước B` hay `B trước A` theo “thứ tự đến toàn hệ thống”, trừ khi có một tiêu chí thứ tự chung.

Tùy yêu cầu, lựa chọn một trong các hợp đồng:

1. **Chỉ bảo toàn thứ tự theo partition:** ghi rõ thứ tự toàn cục là không xác định; phù hợp với xử lý độc lập từng key.
2. **Thứ tự tổng thể theo khóa đã thỏa thuận:** ví dụ `eventTime ASC → sourceId ASC → partitionId ASC → sourceOffset ASC`; xác định rõ khi nào cần đối chiếu timestamp và xử lý tie. Đây là một **thứ tự kỹ thuật**, không nhất thiết là thứ tự thực tế xảy ra.
3. **Thứ tự do coordinator cấp:** nếu nghiệp vụ bắt buộc một thứ tự toàn cục có ý nghĩa, sử dụng một trình cấp sequence duy nhất hoặc một cơ chế phân xử phù hợp; tính toán chi phí và điểm nghẽn.
4. **Top-K phân tán:** giữ candidate top-K cục bộ theo comparator **tổng thể giống nhau**, merge candidate rồi chọn K toàn cục. Nếu tie-break không nhất quán giữa các node, lựa chọn ở ngưỡng K có thể không tái lập.

Trong aggregate, nhiều phép gộp như cộng tiền là phép toán **không phụ thuộc thứ tự** nếu sử dụng số học chính xác và chính sách làm tròn phù hợp. Tuy nhiên, việc chọn “bản ghi đầu tiên”, nối chuỗi có thứ tự hoặc giữ top-K **phụ thuộc thứ tự**. Không nên đánh đồng tính kết hợp của phép cộng với tính ổn định của sắp xếp.

## 14. Hiệu năng và lựa chọn cấu trúc

Một số độ phức tạp tham khảo:

| Phương án | Thời gian điển hình / giới hạn | Bộ nhớ hoặc lưu ý |
| --- | --- | --- |
| Full comparison sort N phần tử | `O(N log N)` cho các thuật toán comparison sort thông dụng | Có thể cần bộ nhớ phụ; Java API/kiểu dữ liệu ảnh hưởng |
| Full sort rồi lấy K | Thường `O(N log N)` | Đơn giản, tốt khi N vừa và muốn danh sách đã xếp đầy đủ |
| Heap giữ K candidate | Thường `O(N log K)` | Giữ khoảng K phần tử; phải xử lý tie-break và sort kết quả để hiển thị |
| Sắp từng nhóm sau group | Tổng chi phí tùy phân bố số lượng phần tử theo nhóm | Cần đủ trạng thái nhóm, ví dụ danh sách sự kiện |
| Sort trong cửa sổ streaming | Chi phí theo số sự kiện mỗi cửa sổ | Không dùng sort vô hạn; cần watermark/TTL/giới hạn state |

Chi phí thực tế còn tùy comparator: so sánh chuỗi dài, chuyển đổi locale, truy vấn dữ liệu tham chiếu trong comparator hoặc parse timestamp mỗi lần compare có thể khiến sort chậm đáng kể. **Parse và chuẩn hóa trước khi sort** để comparator chỉ so sánh các giá trị đã có kiểu rõ ràng và không gây tác dụng phụ.

Không xây comparator bằng thao tác gọi mạng hoặc sửa trạng thái: thuật toán sort có thể gọi comparator nhiều lần và theo thứ tự không được xác định. Nếu comparator đọc một giá trị “hiện tại” có thể thay đổi giữa các lần so sánh, nó có thể vi phạm tính bắc cầu và phá hỏng kết quả.

Nếu chọn heap/top-K để tối ưu, viết test so sánh với baseline `sorted(comparator).limit(K)` trên dữ liệu có nhiều phần tử đồng hạng, dữ liệu đảo thứ tự, nhiều partition và số lượng phần tử ít hơn K.

## 15. Kiểm chứng tính ổn định và tính xác định

Chỉ kiểm tra `priority` có tăng/giảm là **chưa đủ**. Test cần quan sát thứ tự ID của các bản ghi được comparator coi là bằng nhau.

### 15.1. Kiểm tra cụ thể trên ví dụ

```java
// Sử dụng StableSortingDemo.Row và stablePriorityDescending.
List<StableSortingDemo.Row> sample = List.of(
    new StableSortingDemo.Row(
        "A", "HCM", 2, Instant.parse("2026-11-29T01:00:00Z"), 0),
    new StableSortingDemo.Row(
        "B", "HCM", 1, Instant.parse("2026-11-29T01:01:00Z"), 1),
    new StableSortingDemo.Row(
        "C", "HCM", 2, Instant.parse("2026-11-29T01:02:00Z"), 2)
);

List<String> actualIds = StableSortingDemo
    .stablePriorityDescending(sample)
    .stream().map(StableSortingDemo.Row::id).toList();

if (!actualIds.equals(List.of("A", "C", "B"))) {
    throw new AssertionError("Relative order not preserved");
}
```

### 15.2. Bất biến dùng để kiểm tra nhiều dữ liệu

Với input `x₀ ... xₙ₋₁` và output đã sort `y₀ ... yₙ₋₁`:

1. **Permutation:** output có đúng các phần tử của input, không mất, không nhân đôi; kiểm tra theo ID/identity thay vì chỉ số lượng.
2. **Sortedness:** với mọi cặp liền kề, `cmp(yᵢ, yᵢ₊₁) <= 0`.
3. **Stability:** với mọi cặp input `i < j` có `cmp(xᵢ, xⱼ) == 0`, thứ tự hai ID vẫn giống ban đầu trong output.
4. **Tie-break determinism:** cùng tập dữ liệu, cùng comparator tổng thể và cùng version quy tắc phải cho cùng thứ tự ID kể cả đầu vào được hoán vị nếu comparator có khóa duy nhất.
5. **Top-K semantics:** top K theo comparator; nếu có tie ở ngưỡng, kết quả tuân đúng chính sách được công bố.
6. **No side effects:** list/đối tượng nguồn không bị sửa nếu API được quảng bá là tạo kết quả mới.
7. **Window/partition correctness:** các bản ghi đi đúng nhóm/window; thứ tự cục bộ và toàn cục được đo theo hợp đồng chứ không theo lịch task hoàn thành.

### 15.3. Kiểm tra comparator

Để bắt lỗi comparator, sinh nhiều bộ ba `a, b, c`, kiểm tra:

- Nếu `cmp(a,b) > 0` thì `cmp(b,a) < 0`;
- Nếu `cmp(a,b) > 0` và `cmp(b,c) > 0` thì `cmp(a,c) > 0`;
- Nếu `cmp(a,b) == 0`, việc so với một phần tử thứ ba phải có dấu phù hợp theo hợp đồng comparator.

Những điều kiện này bảo vệ API sắp xếp trước lỗi comparator không bắc cầu hoặc phụ thuộc trạng thái động. Không nên làm comparator đọc đồng hồ hệ thống, random hoặc cấu trúc dữ liệu còn đang thay đổi.

### 15.4. Bộ tình huống biên nên có

| Trường hợp | Kỳ vọng |
| --- | --- |
| Danh sách rỗng hoặc một phần tử | Không lỗi; dữ liệu giữ nguyên |
| Tất cả cùng ưu tiên | Stable sort cho đúng thứ tự input |
| Tất cả khác ưu tiên | Đúng comparator; không có yêu cầu đồng hạng |
| Giá trị ưu tiên tại `Integer.MIN_VALUE` và `Integer.MAX_VALUE` | So sánh chính xác; không tràn do phép trừ |
| Nhiều dòng bằng priority nhưng khác ID/thời gian | Giữ encounter order nếu comparator chỉ dùng priority |
| Thêm `thenComparing(eventTime)` | Thứ tự đổi đúng theo khóa phụ |
| Nguồn là `HashSet` hoặc gọi `unordered()` | Không viết test đòi giữ thứ tự chèn của nguồn |
| `limit(K)` cắt giữa nhóm đồng hạng | Thực hiện đúng chính sách chọn đại diện |
| Nhiều partition/replay | Kết quả ổn định theo tie-break tổng thể hoặc giới hạn thứ tự đã công bố |
| Late event trong cửa sổ đã xuất | Có chính sách cập nhật/phiên bản hoặc loại bỏ được truy vết |

## 16. Sai lầm thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Comparator đúng khóa nhưng dùng thuật toán/nguồn không có cam kết ổn định | Đảo thứ tự các bản ghi đồng hạng | Dùng API Java có hợp đồng ổn định và ordered source |
| Cho rằng ổn định có nghĩa “mỗi lần chạy cùng thứ tự” | Batch phụ thuộc thứ tự đọc file/SQL hoặc merge partition | Bổ sung nguồn có thứ tự cố định và tie-break xác định |
| Dùng `Collections.reverse(sortedAscending)` để xếp giảm | Đảo cả thứ tự trong nhóm bằng nhau | Dùng comparator `reversed()` ngay trong stable sort |
| Dùng `PriorityQueue` và nghĩ các phần tử bằng priority sẽ ra FIFO | Chọn đồng hạng thiếu nhất quán | Thêm sequence/tie-break và kiểm tra kết quả pop |
| Sort sau khi đã aggregate | Không còn thứ tự của các sự kiện gốc | Lưu metadata hoặc top-K state trước khi gộp |
| Sort theo chuỗi thô chưa chuẩn hóa | Mã tương đương bị xếp ở các nhóm khác nhau | Parse/canonicalize theo schema trước khi sort |
| Comparator dùng `b - a` | Tràn số làm sai kết quả | Dùng `Integer.compare` / `Comparator.comparingInt` |
| Cho rằng `TreeSet` là danh sách sort giữ nguyên bản ghi đồng khóa | Mất bản ghi khi comparator trả 0 | Dùng `List` cho sort, hoặc comparator có khóa riêng nếu semantics set cho phép |
| Sort vô hạn trong streaming | State tăng vô hạn, backpressure | Giới hạn theo cửa sổ/top-K và chiến lược đóng state |
| Dựa vào thời gian xử lý làm tie-break | Replay và retry cho kết quả khác | Dùng event metadata/sequence/version có ý nghĩa ổn định |

## 17. Bài tập vận dụng

Một hệ thống nhận sự kiện đơn hàng từ ba partition. Mỗi sự kiện có `eventId`, `region`, `priority`, `amount`, `eventTime`, `partitionId` và `offset`. Dashboard cần hiển thị 20 giao dịch ưu tiên nhất cho từng khu vực trong cửa sổ 5 phút và phải giải thích được thứ tự khi nhiều giao dịch đồng ưu tiên.

Yêu cầu:

1. Phân biệt hai hợp đồng: (a) cùng priority giữ encounter order trong từng partition, (b) cùng priority xếp theo event time, rồi partition ID và offset. Chỉ ra hợp đồng nào tạo thứ tự tổng thể và trong điều kiện nào.
2. Viết comparator Java cho mỗi hợp đồng; giải thích khi nào stable sort giữ đúng thứ tự tương đối và khi nào khóa phụ cố ý thay đổi thứ tự.
3. Thiết kế pipeline `read → parse → normalize → filter → assign window → select top 20 → sink`; chỉ rõ điểm dedup theo `eventId` và cách xử lý payload trùng có xung đột.
4. Đưa ra một ví dụ ít nhất sáu giao dịch, có ba sự kiện bằng priority, một sự kiện đến trễ và một sự kiện có vùng là alias `" tp.hcm "`. Tính thứ tự kết quả của mỗi chính sách.
5. Nêu vì sao stable sort trên mỗi partition chưa bảo đảm thứ tự toàn cục, và đề xuất quy tắc merge phù hợp.
6. So sánh `sorted(comparator).limit(20)` với heap giữ 20 ứng viên: về chi phí, tie-break và khả năng tái lập.
7. Viết ít nhất năm test, gồm giữ thứ tự đồng hạng, chọn tại ngưỡng K, comparator với số cực trị, cửa sổ sự kiện, replay và late event.

**Tiêu chí hoàn thành:** một người khác có thể đọc hợp đồng thứ tự để biết chính xác thế nào là “đồng hạng”, bản ghi nào được chọn khi top-K bị cắt ở ngưỡng, thứ tự dữ liệu đến từ đâu và có thể tái lập kết quả sau retry hay không.

## Ghi nhớ

**Sắp xếp ổn định giữ nguyên thứ tự tương đối của các phần tử mà comparator coi là bằng nhau.** Với Java, `List.sort`, `Collections.sort`, `Arrays.sort` cho đối tượng và `Stream.sorted` trên ordered stream là các công cụ hữu ích. Nhưng tính ổn định chỉ bảo vệ **thứ tự đã có**; không tự tạo encounter order cho nguồn unordered, không làm `PriorityQueue` trở thành FIFO và không cung cấp thứ tự toàn cục cho dữ liệu phân tán.

Trong DATA_PROCESSING, hãy chuẩn hóa khóa trước sort, đặt filter và top-K đúng thứ tự, xác định tie-break khi cần kết quả tái lập, phân biệt event time với processing time trong streaming và lưu quy tắc/window/version ở đầu ra. Khi thứ tự là một phần của nghiệp vụ, nó phải được mô tả, kiểm chứng và duy trì xuyên suốt pipeline.

