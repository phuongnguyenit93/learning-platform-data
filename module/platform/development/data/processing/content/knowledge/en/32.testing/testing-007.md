# Kiểm thử phép chia nhỏ rồi hợp nhất vẫn giữ kết quả

## 1. Tại sao phải kiểm thử tính bất biến khi chia–gộp?

Trong chương **Kiểm thử** của module **DATA_PROCESSING**, một pipeline dữ liệu thường đọc, chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API. Khi khối lượng tăng, ta có thể chia đầu vào thành nhiều phần (*chunk*, *partition*, *shard*), xử lý độc lập rồi hợp nhất kết quả. Mô hình này cũng xuất hiện trong `parallelStream()`, xử lý batch, streaming theo khóa và xử lý phân tán.

Một tối ưu hóa chia–gộp chỉ đúng khi **đầu ra nghiệp vụ vẫn tương đương với cách xử lý toàn bộ đầu vào**, với cùng dữ liệu, phiên bản quy tắc và mốc so sánh. Ví dụ:

```text
Đầu vào: [FOOD 10.00, BOOKS 3.25, FOOD 2.50, FOOD 4.00, BOOKS 1.25]

Xử lý trực tiếp:
  FOOD  -> 16.50
  BOOKS ->  4.50

Chia hai phần:
  P1: [FOOD 10.00, BOOKS 3.25, FOOD 2.50]
  P2: [FOOD 4.00, BOOKS 1.25]

Tổng từng phần:
  P1: FOOD=12.50, BOOKS=3.25
  P2: FOOD= 4.00, BOOKS=1.25

Sau khi hợp nhất:
  FOOD=16.50, BOOKS=4.50
```

Việc ví dụ trên cho kết quả đúng chưa đủ để chứng minh thuật toán luôn đúng. Cần kiểm tra số phần thay đổi, phần rỗng, khóa xuất hiện ở nhiều phần, quy tắc lọc, thứ tự gộp, retry, sai số số học và những phép tổng hợp không thể ghép trực tiếp từ kết quả cục bộ.

Bài này hướng dẫn xây dựng **oracle** độc lập, mô hình trạng thái có thể gộp, kiểm tra điều kiện toán học, viết ví dụ Java 17 có thể chạy, sau đó mở rộng kiểm thử sang batch, streaming và hệ thống phân tán.

## 2. Hợp đồng tính đúng khi chia và hợp nhất

Gọi `X` là tập đầu vào (có tính đến số lần xuất hiện của từng bản ghi), `F(X)` là kết quả khi xử lý trực tiếp, và `P1, ..., Pk` là những phần được chia từ `X`. Gọi `A(Pi)` là **trạng thái tổng hợp** của phần `Pi`; `merge` kết hợp các trạng thái, còn `finish` tạo kết quả cuối.

Tính chất cần kiểm thử:

```text
F(X) == finish(merge(A(P1), A(P2), ..., A(Pk)))
```

Phương trình có ý nghĩa khi đầu vào đã chia được bảo toàn:

- Mỗi bản ghi thuộc phạm vi xử lý xuất hiện đúng số lần được quy định, không mất ở ranh giới partition và không bị nhân đôi.
- Các phần dùng cùng chuẩn hóa, schema, version quy tắc, snapshot tham chiếu và các tham số nghiệp vụ.
- Đầu ra được so theo **ngữ nghĩa**: Map theo tập khóa, danh sách theo thứ tự hoặc multiset tùy hợp đồng, số tiền theo quy tắc precision/scale.
- Trạng thái chỉ được so tại **mốc hoàn tất tương ứng**: cùng batch, checkpoint, cửa sổ đã đóng hoặc snapshot nhất quán.

Đối với bộ gộp được phép hợp nhất theo cây, cần kiểm tra:

```text
merge(merge(a, b), c) == merge(a, merge(b, c))  // kết hợp
merge(identity, a) == a == merge(a, identity)  // phần tử đơn vị
```

Nếu scheduler có thể thay đổi **thứ tự** merge, còn phải có `merge(a, b) == merge(b, a)` (tính giao hoán), hoặc cố định một thứ tự được phép. Nối chuỗi, chẳng hạn, có tính kết hợp nhưng không giao hoán: `"ab"` khác `"ba"`.

```mermaid
flowchart TD
    X["X: tập đầu vào"] --> B["F(X): xử lý trực tiếp"]
    X --> P["Chia P1, P2, ..., Pk"]
    P --> A["Tính A(Pi) tại từng phần"]
    A --> M["merge các trạng thái"]
    M --> R["finish → kết quả phân vùng"]
    B --> C{"So sánh theo hợp đồng"}
    R --> C
    C -->|"Bằng nhau"| OK["PASS"]
    C -->|"Khác nhau"| F["FAIL: điều tra partition/merge"]
```

**Tính bất biến khi chia–gộp khác với kiểm thử hiệu năng.** Thuật toán có thể nhanh nhưng sai; có thể đúng mà vẫn chạy chậm hơn vì overhead chia và điều phối. Trước hết cần chứng minh độ đúng, sau đó mới benchmark.

## 3. Chọn trạng thái trung gian có thể hợp nhất

| Nghiệp vụ | Trạng thái cục bộ | Phép hợp nhất đúng | Lỗi thường gặp |
| --- | --- | --- | --- |
| Đếm | `count` | Cộng count | Đếm trùng bản ghi khi retry |
| Tổng | `sum` | Cộng sum | Tràn số, làm tròn trước khi merge |
| Tổng theo khóa | `Map<K, sum>` | Gộp từng khóa | Chuẩn hóa khóa khác nhau ở mỗi phần |
| Trung bình | `(sum, count)` | Cộng cả hai, chia một lần sau cùng | Lấy trung bình của trung bình |
| Min/max | Giá trị tùy chọn hoặc có cờ `hasValue` | Chọn min/max; xử lý phần rỗng | Dùng mặc định 0 sai cho dữ liệu âm |
| Distinct chính xác | `Set<K>` | Hợp tập, lấy `size` | Cộng số distinct mỗi phần |
| Histogram | `Map<bucket, count>` | Cộng theo bucket | Ranh giới bucket không đồng nhất |
| Top-K | Tập ứng viên tối thiểu cần thiết | Hợp ứng viên rồi chọn lại K với cùng comparator | Mất kết quả ở điểm hòa/tie-break |
| Phương sai | `n`, mean và trạng thái `M2` | Công thức kết hợp phù hợp | Cộng phương sai từng phần |
| Chuỗi có thứ tự | Danh sách cùng thông tin thứ tự | Nối theo thứ tự gốc | Hợp nhất không thứ tự |

Ví dụ với trung bình: `P1=[1,2]` (trung bình 1,5) và `P2=[100]` (trung bình 100). Trung bình hai trung bình bằng **50,75**, trong khi trung bình toàn bộ là `103/3 = 34,333...`. Trạng thái cần gộp là `sum=103, count=3`, rồi mới chia.

Tương tự, nếu `P1=["A","B"]`, `P2=["B","C"]`, cộng distinct của từng phần cho `2+2=4`, sai với distinct toàn cục bằng 3. Cần hợp tập khóa hoặc dùng sketch tương thích để ước lượng khi chính xác tuyệt đối không khả thi.

Với `double`, tính kết hợp có thể không đúng từng bit do làm tròn dấu phẩy động, kể cả khi phép toán cộng có tính kết hợp về mặt số học. Đối với tiền tệ, ưu tiên kiểu số chính xác phù hợp như `BigDecimal` hoặc đơn vị tiền nguyên; nếu dùng số thực thì định nghĩa tolerance theo nghiệp vụ trước khi kiểm thử.

## 4. Xây dựng oracle độc lập và phương pháp so sánh

Một bài kiểm thử tốt không chỉ gọi cùng một helper hai lần. Nếu cả baseline và bản phân vùng đều dùng chung hàm sai, hai kết quả có thể vẫn bằng nhau.

Nên có ba lớp xác nhận:

1. **Kết quả biết trước:** một fixture nhỏ có đáp án tính thủ công, gồm khóa trùng, bản ghi không hợp lệ và nhiều giá trị số.
2. **Baseline tuần tự:** một cách triển khai dễ đọc, độc lập về cấu trúc (ví dụ vòng `for`), chạy trên toàn bộ dữ liệu.
3. **Phiên bản chia–gộp:** một cách tổng hợp cục bộ qua Stream API hoặc worker, rồi merge theo hợp đồng.

Khi so kết quả, `HashMap.equals` có thể phù hợp nếu kiểu giá trị có semantics `equals` đúng. Tuy nhiên `BigDecimal("1.0").equals(BigDecimal("1.00"))` trả `false` dù hai số bằng nhau theo `compareTo`. Vì thế phép so phải được định nghĩa rõ: so **giá trị số** hay so cả biểu diễn/scale.

Đối với output là danh sách **không yêu cầu thứ tự**, `Set` không phải oracle đầy đủ: nó làm mất số lần xuất hiện. So một **multiset** bằng `Map<Value, Long>` tần suất, hoặc chuẩn hóa và so danh sách đã sort nếu comparator hợp lệ. Với dữ liệu theo thứ tự, phải kiểm tra encounter order, không chỉ tập giá trị.

## 5. Ví dụ Java 17 hoàn chỉnh

Yêu cầu: từ các giao dịch, lọc `amount > 0`, chuẩn hóa category, tính số giao dịch và tổng số tiền theo category. Trạng thái cục bộ `Stats(count, sum)` có hàm `merge` để gộp an toàn và `average` để lấy trung bình **sau khi đã hợp nhất**.

Chương trình tự chạy với Java 17+, không cần JUnit. Các lệnh kiểm tra ném `AssertionError` khi kết quả sai, kể cả khi không bật cờ JVM `-ea`.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.stream.Collectors;

public class PartitionMergePropertyDemo {
    record Sale(String eventId, String category, BigDecimal amount) {}

    record Stats(long count, BigDecimal sum) {
        static Stats empty() {
            return new Stats(0L, BigDecimal.ZERO);
        }

        Stats merge(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                sum.add(other.sum)
            );
        }

        BigDecimal average(int scale) {
            if (count == 0) {
                throw new IllegalStateException("Empty group");
            }
            return sum.divide(
                BigDecimal.valueOf(count), scale, RoundingMode.HALF_UP
            );
        }
    }

    static String key(Sale sale) {
        return sale.category().strip().toUpperCase(Locale.ROOT);
    }

    static boolean accepted(Sale sale) {
        return sale.amount().signum() > 0;
    }

    // Baseline: hai Map tuần tự, độc lập với reducer của shard.
    static Map<String, Stats> baseline(List<Sale> input) {
        Map<String, Long> counts = new HashMap<>();
        Map<String, BigDecimal> sums = new HashMap<>();
        for (Sale sale : input) {
            if (!accepted(sale)) continue;
            String group = key(sale);
            counts.merge(group, 1L, Math::addExact);
            sums.merge(group, sale.amount(), BigDecimal::add);
        }

        Map<String, Stats> result = new HashMap<>();
        counts.forEach((group, count) ->
            result.put(group, new Stats(count, sums.get(group))));
        return result;
    }

    // Kết quả cục bộ có thể hợp nhất, không đụng state chung.
    static Map<String, Stats> aggregatePart(List<Sale> part) {
        return part.stream()
            .filter(PartitionMergePropertyDemo::accepted)
            .collect(Collectors.toMap(
                PartitionMergePropertyDemo::key,
                sale -> new Stats(1L, sale.amount()),
                Stats::merge
            ));
    }

    static Map<String, Stats> mergeAll(
            List<Map<String, Stats>> partials) {
        Map<String, Stats> result = new HashMap<>();
        for (Map<String, Stats> partial : partials) {
            partial.forEach((group, stats) ->
                result.merge(group, stats, Stats::merge));
        }
        return result;
    }

    // Chia liên tiếp hoặc xen kẽ. Cho phép số shard > số dòng.
    static List<List<Sale>> split(
            List<Sale> input, int k, boolean roundRobin) {
        if (k <= 0) throw new IllegalArgumentException("Invalid k");

        List<List<Sale>> parts = new ArrayList<>();
        for (int p = 0; p < k; p++) {
            parts.add(new ArrayList<>());
        }
        for (int i = 0; i < input.size(); i++) {
            int partition = roundRobin
                ? i % k
                : (int) ((long) i * k / input.size());
            parts.get(partition).add(input.get(i));
        }
        return parts;
    }

    // Mỗi eventId xuất hiện đúng số lần có trong input.
    static void checkInputMultiset(
            List<Sale> input, List<List<Sale>> parts) {
        Map<String, Long> expected = new HashMap<>();
        Map<String, Long> actual = new HashMap<>();
        for (Sale sale : input) {
            expected.merge(sale.eventId(), 1L, Long::sum);
        }
        for (List<Sale> part : parts) {
            for (Sale sale : part) {
                actual.merge(sale.eventId(), 1L, Long::sum);
            }
        }
        if (!expected.equals(actual)) {
            throw new AssertionError("Input lost/duplicated: " + actual);
        }
    }

    // So theo số học và tập khóa, không dựa vào thứ tự HashMap.
    static void checkEquivalent(
            Map<String, Stats> expected,
            Map<String, Stats> actual,
            String scenario) {
        if (!expected.keySet().equals(actual.keySet())) {
            throw new AssertionError(scenario + ": keys differ");
        }
        for (String key : expected.keySet()) {
            Stats x = expected.get(key);
            Stats y = actual.get(key);
            if (x.count() != y.count()
                    || x.sum().compareTo(y.sum()) != 0) {
                throw new AssertionError(
                    scenario + ": " + key + " expected="
                    + x + ", actual=" + y);
            }
        }
    }

    static List<Sale> fixture() {
        return List.of(
            new Sale("s/1", " food ", new BigDecimal("10.00")),
            new Sale("s/2", "books", new BigDecimal("3.25")),
            new Sale("s/3", "FOOD", new BigDecimal("2.50")),
            new Sale("s/4", "books", new BigDecimal("-1.00")),
            new Sale("s/5", "food", new BigDecimal("0.00")),
            new Sale("s/6", "TECH", new BigDecimal("100.00")),
            new Sale("s/7", "books", new BigDecimal("1.25")),
            new Sale("s/8", "food", new BigDecimal("4.00")),
            new Sale("s/9", "tech", new BigDecimal("2.00"))
        );
    }

    static void testDataset(List<Sale> input) {
        Map<String, Stats> expected = baseline(input);
        for (int k : new int[] {1, 2, 3, 5, 11}) {
            for (boolean roundRobin : new boolean[] {false, true}) {
                List<List<Sale>> parts = split(input, k, roundRobin);
                checkInputMultiset(input, parts);

                List<Map<String, Stats>> partials = new ArrayList<>();
                for (List<Sale> part : parts) {
                    partials.add(aggregatePart(part));
                }

                String scenario = "k=" + k
                    + ", roundRobin=" + roundRobin;
                checkEquivalent(expected, mergeAll(partials), scenario);

                Collections.shuffle(
                    partials, new Random(20261129L + k
                        + (roundRobin ? 100L : 0L)));
                checkEquivalent(
                    expected, mergeAll(partials), scenario + "/shuffle");
            }
        }
    }

    public static void main(String[] args) {
        List<Sale> sample = fixture();
        Map<String, Stats> answer = baseline(sample);

        // Oracle cố định được tính độc lập từ fixture.
        checkEquivalent(Map.of(
            "FOOD", new Stats(3, new BigDecimal("16.50")),
            "BOOKS", new Stats(2, new BigDecimal("4.50")),
            "TECH", new Stats(2, new BigDecimal("102.00"))
        ), answer, "known fixture");

        testDataset(sample);
        testDataset(List.of());              // Tập rỗng.
        testDataset(sample.subList(0, 1));   // Một phần tử.

        List<Sale> generated = new ArrayList<>();
        String[] categories = {"FOOD", "books", "TECH", "Food"};
        for (int i = 0; i < 200; i++) {
            String amount = (i % 13 == 0 ? "-" : "")
                + (i % 97) + ".00";
            generated.add(new Sale(
                "gen/" + i, categories[i % categories.length],
                new BigDecimal(amount)));
        }
        testDataset(generated);
        Collections.reverse(generated);
        testDataset(generated);

        System.out.println(
            "PASS: baseline == split/merge on all scenarios");
        System.out.println(
            "FOOD average = " + answer.get("FOOD").average(2));
    }
}
```

Kết quả kỳ vọng:

```text
PASS: baseline == split/merge on all scenarios
FOOD average = 5.50
```

Giải thích:

- `Stats.merge` có phép cộng `count` và `sum`. `Stats.empty()` là phần tử đơn vị và không sinh thêm nhóm mới khi merge shard rỗng.
- `baseline` dùng vòng lặp tuần tự và hai Map; `aggregatePart` dùng `Stream.filter` và `Collectors.toMap`, với merge function rõ ràng.
- `checkInputMultiset` xác nhận việc chia giữ đúng số lần xuất hiện theo `eventId`. Trong fixture, các ID được tạo duy nhất cho từng bản ghi nguồn. Nếu có duplicate thực sự do redelivery, cần hợp đồng dedup trước bước này.
- `checkEquivalent` không phụ thuộc thứ tự của Map, so cả count lẫn tổng tiền theo giá trị số học.
- `testDataset` kiểm tra 5 số lượng shard, hai cách chia, merge thông thường và thứ tự merge bị xáo trộn bằng seed tái hiện được. Tập rỗng, một bản ghi và 200 bản ghi cũng được kiểm tra.
- `Math.addExact` làm lộ tình huống overflow của `long` thay vì để số đếm âm im lặng.
- `average` chỉ được tính ở đầu ra sau khi đã gộp toàn bộ sum/count. Làm tròn trung bình cục bộ trước rồi lấy trung bình giữa các shard sẽ không giữ kết quả.

Ví dụ kiểm thử **logic trong bộ nhớ**; nó không tự chứng minh hệ thống xử lý song song an toàn về luồng, không đo throughput, và chưa mô phỏng lỗi DB/broker hay khả năng khôi phục checkpoint.

## 6. Những lỗi cần chủ động kích hoạt

### 6.1. Mất hoặc đếm hai lần tại ranh giới

Khi một shard bị thiếu trong merge, output có thể mất doanh thu. Nếu bản ghi vô tình xuất hiện trong hai shard, output có thể bị tăng. Vì vậy test cần kiểm tra **số lần xuất hiện của đầu vào** trước cả bước tổng hợp; chỉ so kết quả cuối có thể che lỗi nếu hai sai lệch tình cờ bù nhau.

Nếu có hai giao dịch cùng số tiền nhưng `eventId` khác nhau, cả hai phải được tính. Chuyển từ `List` sang `Set<BigDecimal>` sẽ làm mất một giao dịch. Ngược lại, bản ghi cùng `eventId` được broker giao lại cần quy tắc idempotency/dedup có phạm vi xuyên shard.

### 6.2. Sai tính kết hợp hoặc thứ tự

Phép trừ không kết hợp: `(10 - 3) - 2 = 5`, nhưng `10 - (3 - 2) = 9`. Dùng phép trừ để reduce dữ liệu theo cây có thể thay đổi output theo cách chia. Nối chuỗi có tính kết hợp nhưng không giao hoán; nếu nghiệp vụ muốn thứ tự `A-B-C`, không được xáo trộn thứ tự merge.

Phép cộng `double` có thể khác nhau do làm tròn khi thứ tự cộng đổi. Kiểm tra giới hạn sai số nghiệp vụ, và phân biệt so bằng nhau chính xác với so gần bằng nhau.

### 6.3. Không nhất quán khi chuẩn hóa khóa

`" food "`, `"FOOD"`, `"food"` được gộp vào `FOOD` khi dùng `strip().toUpperCase(Locale.ROOT)`. Nếu shard áp dụng khác locale, khác quy tắc null hoặc khác version normalize, output có thể tách thành nhiều nhóm. Kiểm thử nên có chữ hoa/thường, khoảng trắng, Unicode và trường hợp thiếu khóa.

### 6.4. Lạm dụng side effect trong parallel stream

Không dùng chung `HashMap` và tăng biến `long` từ `parallelStream().forEach(...)` khi chưa bảo đảm đồng bộ. Việc chạy đôi lúc cho đúng output không chứng minh an toàn. Ưu tiên collector có merge contract phù hợp hoặc trạng thái riêng của từng worker, sau đó hợp nhất ở ranh giới rõ ràng.

## 7. Kiểm thử theo tính chất thay vì chỉ vài ví dụ

Có thể coi số lượng shard, cách chia và thứ tự merge là những biến đổi **không được phép đổi kết quả** đối với phép tổng hợp giao hoán:

| Biến đổi kiểm thử | Tính chất |
| --- | --- |
| Một shard chứa tất cả bản ghi | Trùng kết quả baseline |
| `k` lớn hơn số bản ghi | Phần rỗng không làm đổi kết quả |
| Chia xen kẽ thay vì liên tiếp | Kết quả không đổi |
| Chuyển một bản ghi sang shard khác, vẫn giữ bội số | Kết quả không đổi |
| Thêm một shard rỗng | `merge(identity, a) = a` |
| Thay đổi thứ tự merge | Kết quả không đổi nếu phép merge giao hoán |
| Các bản ghi cùng khóa xuất hiện ở nhiều shard | Tổng theo khóa vẫn đúng |
| Hoán vị đầu vào | Kết quả không đổi nếu nghiệp vụ không phụ thuộc thứ tự |
| Thêm bản ghi bị lọc hợp lệ theo chính sách | Tổng các bản ghi được chấp nhận không đổi |

Một kiểm thử dựa trên thuộc tính (*property-based testing*) có thể tạo hàng trăm bộ dữ liệu/phân vùng bằng seed xác định và lưu seed thất bại. Khi xảy ra mismatch, cố gắng rút gọn dữ liệu và giảm số shard để tìm phản ví dụ nhỏ. Không nhất thiết cần thư viện bên ngoài mới làm được cách thử này; chương trình mục 5 đã minh họa dạng kiểm tra biến hình (*metamorphic testing*) đơn giản.

Dù chạy nhiều seed, vẫn giữ ít nhất một **oracle tính thủ công** để phát hiện trường hợp baseline và bản chia–gộp cùng mắc một lỗi.

## 8. Khi phân vùng thay đổi cả ý nghĩa phép xử lý

### 8.1. Join

Với `orders JOIN customers ON customerId`, nếu orders được chia theo `orderId` còn customers chia theo `customerId`, hai dòng khớp có thể nằm ở hai shard khác nhau. **Join nội bộ từng shard rồi nối kết quả** sẽ mất cặp này.

Cần thiết kế phân phối dữ liệu: repartition hai phía theo cùng join key, broadcast bảng tham chiếu nhỏ nếu phù hợp, hoặc dùng cơ chế shuffle của engine. Test nên đặt một order và customer có `customerId` bằng nhau vào hai shard khác nhau ở phân hoạch ban đầu; xác nhận kết quả `inner join`, `left join`, trường hợp null và bội số quan hệ một–nhiều đều tương đương baseline.

### 8.2. Grouping và top-K

Sau `groupingBy(customerId)`, số hàng đầu ra thường nhỏ hơn số dòng đầu vào. Không dùng số lượng đầu ra để kết luận mất dữ liệu; cần đối soát số dòng được chấp nhận và lineage từ từng input đến nhóm.

Với top-K, chọn top-K cục bộ rồi gộp có thể đúng khi mỗi phần giữ **đủ ứng viên** và mọi phần dùng cùng comparator/tie-breaker, nhưng việc phân trang toàn cục hoặc giới hạn cục bộ tùy tiện dễ mất kết quả ở ranh giới. Cần test quanh vị trí thứ K và nhiều phần tử bằng điểm.

### 8.3. Window trong streaming

Cửa sổ 5 phút thường cần cả `groupKey` và `windowId` trong khóa trạng thái. Sự kiện lúc `10:04:59` và `10:05:00` thuộc hai cửa sổ khác nhau theo quy tắc nửa mở `[start, end)`. Nếu mỗi shard tự xác định timezone, watermark hoặc quy tắc thời gian khác nhau, kết quả merge sẽ sai.

Khi so kết quả streaming, phải chốt **cùng tập offset và cùng mốc watermark/checkpoint**, so các cửa sổ đã đóng hoặc tính đến những update/retraction theo chính sách late event. Không đòi snapshot của hai luồng vô hạn ở hai thời điểm khác nhau phải bằng nhau.

### 8.4. Phép biến đổi phụ thuộc thứ tự và trạng thái

Quy tắc như “ba lỗi liên tiếp”, “số dư sau mỗi giao dịch” hoặc “bản ghi gần nhất” không tự giữ kết quả khi phân vùng tùy ý. Cần bảo toàn thứ tự trong từng khóa, có trạng thái merge đủ thông tin (nếu thiết kế được), và kiểm thử tie-breaker. Nếu chưa có merge contract đúng, cần hạn chế phạm vi chia thay vì giả định mọi công đoạn đều song song hóa an toàn.

## 9. Kiểm thử tích hợp: retry, lỗi và xử lý phân tán

Tính chất trong bộ nhớ là nền tảng, nhưng pipeline có I/O và worker phân tán còn gặp lỗi khác:

| Tầng kiểm thử | Kịch bản | Cách xác nhận |
| --- | --- | --- |
| Unit/property | Thay đổi số shard, thứ tự merge, dữ liệu rỗng | Trùng oracle và input multiset |
| Concurrent | Nhiều worker gộp cùng lúc | Không có lost update/race condition |
| Integration | Đọc file, DB, message broker và ghi sink | Đối soát số bản ghi, manifest, xác nhận ghi |
| Fault injection | Crash sau khi ghi nhưng trước ack | Retry không tạo output trùng |
| Streaming | Checkpoint, watermark, late event | Cùng kết quả trên cùng tập input đã chốt |
| Distributed | Rebalance, đổi worker, task replay | Kết quả logic không đổi |
| Performance | Shard nhỏ/lớn, skew, hot key | Đo throughput, CPU, bộ nhớ và độ trễ |

**At-least-once** có thể khiến một đầu vào được xử lý nhiều lần. Nếu chỉ cộng các `count` cục bộ mà không theo dõi khóa logic và idempotency, bản ghi gửi lại sẽ được tính lặp. Kiểm thử phải phân biệt `attemptCount` với `uniqueProcessedCount`, quan sát output đã được sink xác nhận và đánh giá khả năng phục hồi sau worker lỗi.

Đối với pipeline có fan-out, join hoặc group, không thể yêu cầu số dòng đầu ra luôn bằng số dòng đầu vào. Cần đối soát các đơn vị tương thích: input đọc, loại bỏ, cách ly, chấp nhận, đầu ra dự kiến và đầu ra công bố, kết hợp lineage để giải thích quan hệ một–nhiều hoặc nhiều–một.

## 10. Bài tập thực hành

**Bài tập A — Nhiều cách chia:** sửa chương trình Java 17 để sinh ít nhất 100 phép chia với seed tái hiện được; xác nhận mỗi phép chia giữ input multiset và cho tổng doanh thu theo category đúng với baseline.

**Bài tập B — Phép gộp sai:** đổi `Stats(sum, count)` thành một trường `average`. Dùng `[1,2]` và `[100]` chứng minh sai lệch; sau đó khôi phục trạng thái `sum/count` và chỉ làm tròn một lần ở kết quả cuối.

**Bài tập C — Distinct giữa các shard:** tạo dữ liệu khách hàng trùng trên nhiều shard; chứng minh cộng distinct cục bộ bị sai, rồi kiểm tra hợp các tập giá trị cho kết quả đúng.

**Bài tập D — Join và cửa sổ:** xây dựng một cặp `order/customer` ban đầu nằm khác shard nhưng join key giống nhau, và hai sự kiện ở hai phía ranh giới cửa sổ. Thiết kế lại cách phân vùng/khóa trạng thái sao cho kết quả đối chiếu được với baseline.

**Bài tập E — Retry:** mô phỏng worker đã ghi output nhưng chưa ack rồi xử lý lại cùng `eventId`. Kiểm tra cơ chế idempotency không công bố trùng, đồng thời metric lần thử vẫn phản ánh đã có retry.

Bài kiểm thử đạt yêu cầu khi chứng minh **đầu vào không mất/nhân đôi**, trạng thái gộp giữ đúng ngữ nghĩa, kết quả bằng oracle ở nhiều cách chia và những tình huống đặc biệt được kiểm soát. Đây là điều kiện để mở rộng DATA_PROCESSING từ Java Stream tuần tự sang xử lý song song, streaming hoặc phân tán mà không làm thay đổi kết quả nghiệp vụ.

