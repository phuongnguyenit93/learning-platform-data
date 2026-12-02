# Đối chiếu kết quả tuần tự với kết quả song song

Trong chương **Kiểm thử** của module **DATA_PROCESSING**, ta cần bảo đảm pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp dữ liệu vẫn cho kết quả đúng khi chuyển từ vòng lặp Java Collections hoặc Stream API tuần tự sang `parallelStream()`, `ExecutorService`, các worker batch, hoặc hệ thống streaming/phân tán. Tăng số luồng có thể cải thiện thông lượng, nhưng cũng có thể làm lộ lỗi chia sẻ trạng thái, gộp kết quả sai, thiếu bản ghi, tính trùng và kết quả thay đổi theo thứ tự thực thi.

**Đối chiếu tuần tự–song song** là dùng một cách tính tham chiếu dễ kiểm tra làm *oracle* và so kết quả với các cách xử lý song song trên **cùng tập dữ liệu, cùng quy tắc và cùng phạm vi thời gian**. Ngoài so đầu ra cuối, ta phải kiểm tra các bất biến trung gian, trạng thái, chính sách lỗi và khả năng khôi phục.

Sau bài này, bạn có thể:

- Xác định điều kiện để kết quả của hai cách chạy được xem là tương đương.
- Viết chương trình Java 17 đối chiếu vòng lặp tuần tự, `parallelStream()` và chia lô bằng `ExecutorService`/`Future`.
- Kiểm thử tổng số dòng, tập khóa, kết quả gom nhóm và tổng giá trị theo từng nhóm.
- Nhận diện ảnh hưởng của thứ tự, `reduce` không kết hợp, số thực dấu phẩy động và trạng thái chia sẻ.
- Tạo dữ liệu biên, hoán vị thứ tự, chạy lặp và phát hiện lỗi không ổn định theo lịch thực thi.
- Mở rộng cách đối chiếu cho batch có restart, dữ liệu streaming theo window và xử lý phân tán nhiều partition.

## 1. Phải thống nhất “kết quả giống nhau” nghĩa là gì

Không phải mọi pipeline đều cần hai danh sách có cùng thứ tự. Tiêu chí đối chiếu phụ thuộc hợp đồng của bước xử lý:

| Bài toán | Tiêu chí tương đương | Khi nào phải lưu ý thêm? |
| --- | --- | --- |
| Lọc giao dịch | Cùng tập ID và giá trị được giữ, không mất hoặc dư item | Nếu cho phép bản ghi trùng, phải so **đa tập** (số lần xuất hiện), không chỉ `Set` |
| Chuẩn hóa | Cùng đầu ra cho từng ID nguồn | Unicode, timezone, null, rounding |
| Khử trùng lặp | Một bản ghi thắng duy nhất theo business key và thứ tự ưu tiên | Hai phiên bản hòa nhau cần tie-breaker xác định |
| Join 1:1 hoặc N:1 | Cùng số dòng, cùng khóa khớp/không khớp, cùng giá trị | Join fan-out hoặc mất khóa |
| `groupingBy` / tổng hợp | Cùng map từ khóa nhóm đến số lượng và tổng | Thứ tự duyệt `Map` thường không có ý nghĩa |
| Sắp xếp | Cùng thứ tự theo comparator đã định nghĩa | Comparator chưa phân giải các giá trị bằng nhau |
| Báo cáo có thứ tự | Cùng các dòng ở đúng vị trí được quy định | Cần xác định rõ `ORDER BY` hoặc khóa sắp xếp |
| Ghi dữ liệu nhiều partition | Cùng trạng thái đích sau commit và cùng số bản ghi đã xử lý | Retry, idempotency, checkpoint |

Ví dụ `Map.of("HN", 3, "HCM", 2)` và `Map.of("HCM", 2, "HN", 3)` là **hai map bằng nhau theo `Map.equals`**, dù thứ tự in khác. Ngược lại, với log giao dịch theo đúng trình tự thời gian, đổi vị trí hai sự kiện có thể làm kết quả sai về ngữ nghĩa.

Các mức đối chiếu nên sử dụng phối hợp:

1. **Từng bản ghi:** ID, trường chuẩn hóa, phiên bản được chọn và kết quả join.
2. **Theo nhóm:** `count`, `sum`, các khóa nhóm phải có/không được có.
3. **Toàn batch/window:** tổng số item đầu vào, đã lọc, thành công, bị loại và thất bại.
4. **Hệ thống đích:** trạng thái đã commit, ID ghi trùng, các lần retry và checkpoint.

So một tổng duy nhất là chưa đủ: nhóm HN thiếu 100.000 VND, nhóm HCM dư 100.000 VND thì tổng toàn hệ thống vẫn bằng nhau.

## 2. Chọn một oracle tuần tự có thể kiểm chứng

Oracle thường là cách tính đơn giản bằng một vòng lặp, có ít trạng thái và dễ đọc. Đừng dùng nguyên xi cùng một thuật toán phức tạp cho cả tuần tự lẫn song song rồi mặc định hai kết quả trùng nhau nghĩa là đúng: **cả hai có thể cùng chứa một lỗi nghiệp vụ**.

Một bài kiểm thử đáng tin cậy gồm ba lớp:

- **Ví dụ có đáp án tính tay:** Tập nhỏ với từng kết quả mong đợi, dùng để xác nhận đúng quy tắc lọc và tổng hợp.
- **Oracle tuần tự:** Tính đầu ra tham chiếu cho nhiều trường hợp dữ liệu lớn hơn.
- **Biến đổi song song:** Chạy cùng nguồn qua `parallelStream()` hoặc chia lô, đối chiếu oracle và các bất biến.

Ví dụ nghiệp vụ: chỉ tính các giao dịch có `status = PAID`, giữ cả giao dịch số tiền bằng 0, bỏ `CANCELLED` và `PENDING`, rồi thống kê theo `region`. Tiền tính theo **đồng Việt Nam nguyên** bằng `long`; mọi phép cộng dùng `Math.addExact` để phát hiện tràn số thay vì im lặng trả tổng sai.

Tập mẫu:

| ID | Region | Status | Amount VND | Có tính? |
| --- | --- | --- | ---: | --- |
| T01 | HN | PAID | 100000 | Có |
| T02 | HCM | PAID | 200000 | Có |
| T03 | HN | PAID | 150000 | Có |
| T04 | HCM | CANCELLED | 500000 | Không |
| T05 | DN | PAID | 90000 | Có |
| T06 | HCM | PAID | 300000 | Có |
| T07 | HN | PENDING | 999000 | Không |
| T08 | HCM | PAID | 0 | Có |

Kết quả mong đợi:

| Vùng | Số giao dịch PAID | Tổng VND |
| --- | ---: | ---: |
| DN | 1 | 90000 |
| HCM | 3 | 500000 |
| HN | 2 | 250000 |
| **Tất cả** | **6** | **840000** |

Việc có giao dịch 0, hai trạng thái cần loại và nhiều giao dịch cùng vùng giúp phát hiện những lỗi mà tập dữ liệu toàn giá trị dương, cùng trạng thái có thể bỏ sót.

## 3. Ví dụ Java 17 chạy độc lập: tuần tự, parallel stream và thread pool

Mã dưới đây dùng **chỉ Java standard library của JDK 17**. Nó:

1. Tạo dữ liệu bất biến.
2. Tính bằng vòng lặp `for` tuần tự.
3. Tính bằng `parallelStream()` và collector có phép gộp kết hợp.
4. Chia dữ liệu thành các lô để gửi vào `ExecutorService`, thu `Future` và gộp kết quả.
5. So cả ba cách với đáp án đã tính tay.
6. Đảo thứ tự dữ liệu nhiều lần để phát hiện thuật toán phụ thuộc vào thứ tự khi nghiệp vụ không cho phép.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.stream.Collectors;

public class SequentialParallelParity {
    record Tx(String id, String region, String status, long amountVnd) {}

    record Stats(long count, long amountVnd) {
        Stats add(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                Math.addExact(amountVnd, other.amountVnd)
            );
        }
    }

    static boolean paidAndValid(Tx tx) {
        if (tx == null || tx.region() == null
                || tx.region().isBlank() || tx.amountVnd() < 0) {
            throw new IllegalArgumentException("Dữ liệu giao dịch không hợp lệ");
        }
        return "PAID".equals(tx.status());
    }

    // Oracle: chỉ dùng vòng lặp, không chia sẻ trạng thái giữa các luồng.
    static Map<String, Stats> sequential(List<Tx> rows) {
        Map<String, Stats> totals = new HashMap<>();
        for (Tx tx : rows) {
            if (paidAndValid(tx)) {
                totals.merge(
                    tx.region(),
                    new Stats(1L, tx.amountVnd()),
                    Stats::add
                );
            }
        }
        return Map.copyOf(totals);
    }

    // Collector tự quản lý các kết quả cục bộ và gọi combiner khi cần.
    static Map<String, Stats> parallel(List<Tx> rows) {
        Map<String, Stats> result = rows.parallelStream()
            .filter(SequentialParallelParity::paidAndValid)
            .collect(Collectors.groupingBy(
                Tx::region,
                Collectors.reducing(
                    new Stats(0L, 0L),
                    tx -> new Stats(1L, tx.amountVnd()),
                    Stats::add
                )
            ));
        return Map.copyOf(result);
    }

    // Một phiên bản chia lô, chạy tối đa 3 worker riêng.
    static Map<String, Stats> withFutures(List<Tx> rows)
            throws InterruptedException, ExecutionException, TimeoutException {

        ExecutorService pool = Executors.newFixedThreadPool(3);
        List<Future<Map<String, Stats>>> jobs = new ArrayList<>();
        try {
            final int chunkSize = 3;
            for (int start = 0; start < rows.size(); start += chunkSize) {
                int end = Math.min(start + chunkSize, rows.size());
                List<Tx> chunk = List.copyOf(rows.subList(start, end));
                jobs.add(pool.submit(() -> sequential(chunk)));
            }

            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(5);
            Map<String, Stats> combined = new HashMap<>();

            for (Future<Map<String, Stats>> job : jobs) {
                long remaining = deadline - System.nanoTime();
                if (remaining <= 0L) {
                    throw new TimeoutException("Quá hạn toàn batch");
                }
                Map<String, Stats> partial =
                    job.get(remaining, TimeUnit.NANOSECONDS);
                partial.forEach((region, stats) ->
                    combined.merge(region, stats, Stats::add)
                );
            }
            return Map.copyOf(combined);
        } catch (InterruptedException | ExecutionException
                | TimeoutException | RuntimeException e) {
            for (Future<Map<String, Stats>> job : jobs) {
                job.cancel(true);
            }
            throw e;
        } finally {
            pool.shutdownNow();
        }
    }

    static void assertSame(String label,
            Map<String, Stats> expected, Map<String, Stats> actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                label + " khác: expected=" + expected + ", actual=" + actual
            );
        }
    }

    public static void main(String[] args) throws Exception {
        List<Tx> rows = List.of(
            new Tx("T01", "HN",  "PAID",      100_000L),
            new Tx("T02", "HCM", "PAID",      200_000L),
            new Tx("T03", "HN",  "PAID",      150_000L),
            new Tx("T04", "HCM", "CANCELLED", 500_000L),
            new Tx("T05", "DN",  "PAID",       90_000L),
            new Tx("T06", "HCM", "PAID",      300_000L),
            new Tx("T07", "HN",  "PENDING",   999_000L),
            new Tx("T08", "HCM", "PAID",            0L)
        );

        Map<String, Stats> expected = Map.of(
            "HN",  new Stats(2L, 250_000L),
            "HCM", new Stats(3L, 500_000L),
            "DN",  new Stats(1L,  90_000L)
        );

        assertSame("Đáp án tính tay vs tuần tự",
                expected, sequential(rows));
        assertSame("Đáp án tính tay vs parallelStream",
                expected, parallel(rows));
        assertSame("Đáp án tính tay vs Future",
                expected, withFutures(rows));
        assertSame("Nguồn rỗng", Map.of(), parallel(List.of()));

        // Bất biến: hoán vị đầu vào không đổi kết quả tổng hợp.
        for (int seed = 0; seed < 50; seed++) {
            List<Tx> shuffled = new ArrayList<>(rows);
            Collections.shuffle(shuffled, new Random(seed));

            assertSame("Sequential seed=" + seed,
                    expected, sequential(shuffled));
            assertSame("Parallel seed=" + seed,
                    expected, parallel(shuffled));
        }

        long totalCount = expected.values().stream()
            .mapToLong(Stats::count).sum();
        long totalAmount = expected.values().stream()
            .mapToLong(Stats::amountVnd).sum();
        if (totalCount != 6L || totalAmount != 840_000L) {
            throw new AssertionError("Sai bất biến tổng count/amount");
        }

        System.out.println("PASS: tuần tự = parallelStream = Future");
        System.out.println("PASS: 50 hoán vị và tổng theo vùng");
    }
}
```

Kết quả khi mọi phép đối chiếu đạt:

```text
PASS: tuần tự = parallelStream = Future
PASS: 50 hoán vị và tổng theo vùng
```

**Giải thích các lựa chọn quan trọng:**

- `Tx` và `Stats` là Java `record`, dùng các giá trị bất biến. `List.of` chứa dữ liệu thử; `List.copyOf` tạo danh sách chunk không thể sửa cấu trúc trong lúc worker xử lý.
- Oracle tuần tự dùng `Map.merge` trên map **riêng của một lần gọi**, không phải map dùng chung của nhiều thread.
- `parallelStream()` dùng `Collectors.groupingBy` và `reducing`, nhờ vậy framework tự tạo/kết hợp kết quả cục bộ theo hợp đồng collector. Không cần gọi `synchronized` hoặc cập nhật `HashMap` chung trong lambda.
- `Stats.add` cộng count và amount; phép cộng số nguyên có kiểm tra tràn phù hợp với tổng các số không âm của ví dụ. Đây là phép kết hợp, có phần tử trung hòa `Stats(0,0)`.
- `Map.equals` so đúng tập khóa và giá trị `Stats`, không phụ thuộc thứ tự in của `HashMap`. So tổng chung mà bỏ qua map từng vùng sẽ bỏ sót các sai lệch bù trừ.
- Phiên bản `Future` gửi tất cả chunk rồi mới nhận kết quả, đặt **deadline chung cho batch**, dùng `cancel(true)` khi lỗi và đóng thread pool. `cancel(true)` chỉ yêu cầu hủy; tác vụ thực tế phải hợp tác với interrupt nếu muốn dừng kịp thời.
- Vòng kiểm tra 50 hạt giống là **bài thử có thể lặp lại**; nó không chứng minh không có race condition trong mọi lịch thực thi. Muốn kiểm thử stress thật sự, cần dữ liệu đủ lớn, nhiều lần chạy, thay đổi số worker và sử dụng công cụ kiểm tra concurrency phù hợp.

**Giới hạn của oracle:** `sequential` và `parallel` cùng sử dụng hàm `paidAndValid`, nên nếu hàm này chứa quy tắc lọc sai thì cả hai có thể sai giống nhau. Bảng đáp án tính tay, test riêng cho status/giá trị biên và kiểm chứng độc lập bằng SQL giúp phát hiện lỗi chung đó.

## 4. Những bất biến cần kiểm trước khi so kết quả

Một pipeline có nhiều phép biến đổi nên ghi lại những counter có ý nghĩa:

```text
rawCount
  → validatedCount + rejectedCount
  → selectedCount + filteredCount
  → dedupCount + supersededCount
  → matchedCount + unmatchedCount
  → aggregated groups
```

Các quan hệ ở đây chỉ hợp lệ khi **mỗi dòng thuộc đúng một nhánh phân loại của từng bước**. Với join một-nhiều hoặc xử lý phát ra nhiều item trên một đầu vào, không thể áp dụng bất biến số dòng 1:1 một cách máy móc.

| Công đoạn | Bất biến gợi ý | Lỗi có thể phát hiện |
| --- | --- | --- |
| Chuẩn hóa | Mỗi input hợp lệ ánh xạ đến một output đúng quy tắc | Đổi sai mã, sai timezone, bỏ sót |
| Lọc | `inputCount = keptCount + filteredCount` | Mất/dư dòng, logic `filter` sai |
| Dedup | `raw = selected + superseded` khi không có reject khác | Chọn sai key, giữ nhiều bản thắng |
| Join N:1 | `leftRows = matched + unmatched` và không fan-out | Trùng dimension, khóa không ghép |
| Aggregate | Tổng count và sum các nhóm bằng tập item đóng góp | Mất nhóm, đếm trùng, gộp sai |
| Partition | Hợp các khóa partition bằng khóa nguồn, không giao nhau | Phân vùng thiếu/chồng lặp |
| Writer | Khóa output duy nhất, số dòng commit đúng chính sách | Retry ghi trùng hoặc ghi thiếu |

Trong ví dụ Java, đối chiếu theo `region` mới là bước quan trọng nhất. Nếu chỉ so `sum(amountVnd)`, một lỗi chuyển nhầm mã `HN` thành `HCM` có thể không làm đổi tổng 840.000 VND.

### Kiểm tra cùng snapshot

Hai lần chạy chỉ so được khi dùng cùng tập input logic:

- Với DB, cần cùng transaction snapshot hoặc nguồn dữ liệu snapshot ổn định; hai truy vấn trên bảng đang thay đổi có thể trả dữ liệu khác nhau dù thuật toán đúng.
- Với file, dùng file version/checksum và cùng cấu hình parser.
- Với API, mock/record response hoặc chốt dữ liệu đầu vào đã nhận; gọi API hai lần có thể gặp dữ liệu thay đổi.
- Với streaming, cần cùng tập event và cùng cửa sổ đã được chốt theo watermark/chính sách độ trễ cho phép.

Không thể kết luận xử lý song song sai chỉ vì phiên bản tuần tự chạy lúc 10:00 còn phiên bản song song chạy lúc 10:05 trên hai snapshot khác nhau.

## 5. Rủi ro 1: Chia sẻ dữ liệu mutable giữa các worker

Một lỗi điển hình:

```java
// SAI: HashMap và phép cập nhật này không an toàn khi gọi đồng thời.
Map<String, Long> sums = new HashMap<>();
rows.parallelStream()
    .filter(tx -> "PAID".equals(tx.status()))
    .forEach(tx -> sums.merge(
        tx.region(), tx.amountVnd(), Long::sum
    ));
```

Đây là đoạn minh họa riêng giả định `rows` có kiểu `List<Tx>` và đã import các lớp liên quan. `HashMap` không hỗ trợ ghi đồng thời theo cách trên. Hai worker có thể cùng đọc giá trị cũ rồi ghi đè kết quả của nhau, dẫn đến **lost update** hoặc các hành vi không được bảo đảm.

Sửa theo hướng giảm chia sẻ trạng thái:

```java
Map<String, Long> sums = rows.parallelStream()
    .filter(tx -> "PAID".equals(tx.status()))
    .collect(Collectors.groupingBy(
        Tx::region,
        Collectors.summingLong(Tx::amountVnd)
    ));
```

`groupingBy` trong stream song song sử dụng cơ chế collector để kết hợp các kết quả trung gian theo hợp đồng, thay cho side effect ghi vào map chung. Nếu phép cộng có thể tràn `long`, `summingLong` không tự báo lỗi tràn; trong bài toán tiền cần yêu cầu kiểm soát overflow như ví dụ `Stats.add` hoặc dùng `BigDecimal`.

Có thể dùng `ConcurrentHashMap` và các phép `merge` atomic khi thật sự cần shared state, nhưng phải hiểu thread safety của **toàn bộ quá trình** và không mặc nhiên xem concurrent collection là giải pháp cho mọi bài toán. Với phép tính độc lập có thể reduce, xử lý cục bộ rồi gộp thường dễ kiểm chứng hơn.

## 6. Rủi ro 2: Phép gộp không kết hợp hoặc phụ thuộc thứ tự

Với xử lý song song, framework có thể chia dữ liệu thành nhiều phần rồi gộp theo một cây khác với thứ tự của vòng lặp. Phép gộp dùng trong `reduce`/collector cần đáp ứng hợp đồng tương ứng, đặc biệt là:

- **Tính kết hợp (associativity):** `combine(combine(a,b),c) = combine(a,combine(b,c))`.
- **Phần tử trung hòa (identity):** `combine(identity,a) = a` và `combine(a,identity) = a`.
- **Không side effect** gây phụ thuộc thứ tự hoặc trạng thái chia sẻ.

Phép cộng số nguyên chính xác trong phạm vi không tràn có tính kết hợp; phép trừ thì không. Ví dụ:

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Vì vậy dùng phép trừ làm phép gộp của `reduce` là sai hợp đồng khi mong đợi một kết quả bất biến theo cách phân vùng.

Với `long`, tràn số cũng cần lưu ý: phép cộng Java bình thường có thể wrap-around. `Math.addExact` báo lỗi khi một phép cộng trung gian vượt phạm vi; nếu dữ liệu gồm nhiều số âm và dương, một thứ tự gộp có thể tràn dù kết quả toán học cuối nằm trong phạm vi. Khi miền giá trị lớn hoặc có thể triệt tiêu nhau, dùng `BigInteger`/`BigDecimal` hoặc chiến lược kiểm soát miền giá trị nhất quán.

### Dấu phẩy động có thể cho sai khác nhỏ

Số `double` không có tính kết hợp tuyệt đối theo số học trên máy tính:

```java
double left  = (1.0e16 + (-1.0e16)) + 1.0; // 1.0
double right = 1.0e16 + ((-1.0e16) + 1.0); // 0.0
```

Phép tính tuần tự có thể gom theo một thứ tự, còn song song gom theo thứ tự khác; kết quả `sum()` trên dữ liệu dấu phẩy động có thể khác ở một vài bit, hoặc khác đáng kể với tập số có độ lớn chênh lệch.

Đối chiếu theo **sai số có ý nghĩa nghiệp vụ** nếu bài toán cho phép:

```java
static boolean approximatelyEqual(
        double expected,
        double actual,
        double absoluteTolerance,
        double relativeTolerance) {
    if (!Double.isFinite(expected) || !Double.isFinite(actual)) {
        return false;
    }
    double difference = Math.abs(expected - actual);
    double scale = Math.max(Math.abs(expected), Math.abs(actual));
    return difference <= absoluteTolerance + relativeTolerance * scale;
}
```

Đoạn mã trên là cách minh họa một tiêu chí so sánh hỗn hợp; `absoluteTolerance` và `relativeTolerance` phải được định nghĩa từ yêu cầu độ chính xác, không chọn quá lớn để che lỗi. Với dữ liệu tiền tệ, nên ưu tiên số nguyên theo đơn vị nhỏ nhất hoặc `BigDecimal` với quy tắc rounding thống nhất, thay vì áp dụng một epsilon tùy tiện.

### Thứ tự không được bảo đảm

`parallelStream().forEach(...)` không hứa giữ encounter order của nguồn. Nếu yêu cầu kết quả theo thứ tự, hãy:

- Giữ chỉ số/khóa thứ tự ở bản ghi đầu ra rồi sắp xếp theo comparator đầy đủ.
- Dùng `forEachOrdered` khi thật sự cần side effect theo encounter order, chấp nhận chi phí đồng bộ và khả năng mất lợi ích song song.
- Với truy vấn SQL, dùng `ORDER BY` nếu hợp đồng yêu cầu thứ tự; không dựa vào thứ tự hàng mặc định.

Đối với `findAny()`, việc một luồng chọn item A còn luồng khác chọn B có thể hoàn toàn hợp lệ theo API. Nếu nghiệp vụ yêu cầu một item xác định, cần quy tắc chọn rõ như `min`/`max` theo comparator có tie-breaker, hoặc `findFirst()` trên nguồn có encounter order xác định khi phù hợp.

## 7. Rủi ro 3: Dedup và join có thể đổi kết quả khi chia partition

Một pipeline dữ liệu thường có nhiều bước hơn `filter → groupBy`. Khi thêm dedup hoặc join, phải kiểm tra **grain** (một dòng đại diện cho gì) và khóa nghiệp vụ.

### 7.1. Dedup cần hàm chọn bản ghi thắng ổn định

Giả sử một `orderId` có nhiều phiên bản. Nếu mỗi partition chọn bản đến đầu tiên rồi gộp các map theo quy tắc "giữ giá trị cũ", bản thắng có thể phụ thuộc thứ tự partition hoàn tất.

Một chính sách xác định hơn là chọn `versionNo` lớn nhất, nếu bằng nhau chọn `ingestSeq` lớn nhất, với `ingestSeq` duy nhất trong tập đối soát. Ví dụ khái niệm Java:

```java
record Event(String orderId, long versionNo, long ingestSeq) {}

Comparator<Event> byVersion = Comparator
    .comparingLong(Event::versionNo)
    .thenComparingLong(Event::ingestSeq);

Map<String, Event> newest = events.parallelStream()
    .collect(Collectors.toMap(
        Event::orderId,
        java.util.function.Function.identity(),
        java.util.function.BinaryOperator.maxBy(byVersion)
    ));
```

Đoạn này giả định `events` là danh sách `Event` và import `Map`, `Comparator`, `Collectors`. Toàn bộ code phải dùng một chính sách chọn bản ghi thắng nhất quán; nếu vẫn có hai bản cùng `versionNo` và `ingestSeq` nhưng nội dung khác nhau, cần một tie-breaker bổ sung hoặc báo dữ liệu mâu thuẫn.

**Bài kiểm thử:** Hoán đổi thứ tự đầu vào, thay số partition, rồi xác nhận cùng tập `orderId` và cùng phiên bản thắng. Nếu dedup theo `orderId` nhưng partition theo `region` và một đơn có thể đổi vùng, hai partition có thể cùng giữ đơn đó; phải đối soát uniqueness ở mức toàn cục.

### 7.2. Join cần kiểm tra cardinality và unmatched

Giả sử `orders` có 1.000 dòng và `customers` có hai dòng cùng `customerId = C01`. Một phép join 1:N ngoài ý muốn sẽ nhân số đơn của C01 và tổng doanh thu. So:

- Số dòng đầu vào và đầu ra theo từng khóa `orderId`.
- Số khóa không khớp (`unmatched`).
- Số bản ghi fan-out khi một đơn ghép nhiều dòng.
- Tổng doanh thu trước/sau join khi số tiền được kỳ vọng bảo toàn.

Trong Java, dựng `Map<customerId, Customer>` có thể làm mất dấu dữ liệu dimension trùng nếu dùng merge tùy tiện; cần kiểm tra uniqueness trước. Trong SQL, kiểm tra `GROUP BY customer_id HAVING COUNT(*) > 1` và đối soát `LEFT JOIN` để thấy unmatched. Với quan hệ 1:N **hợp lệ**, phải định nghĩa cách phân bổ giá trị và so kết quả ở grain đúng, thay vì bắt buộc một đơn chỉ có một dòng.

## 8. Thiết kế bộ kiểm thử đủ mạnh

### 8.1. Kiểm thử với dữ liệu biên

| Dữ liệu thử | Điều cần khẳng định |
| --- | --- |
| Danh sách rỗng | Hai phiên bản đều trả cấu trúc rỗng hoặc giá trị identity đúng |
| Chỉ một phần tử | Không lỗi chia chunk, tổng đúng |
| Số lượng không chia hết chunk size | Chunk cuối không bị bỏ sót |
| Tất cả bị filter | Không phát sinh nhóm giả |
| Số tiền 0, trạng thái khác `PAID` | Đúng chính sách filter/aggregation |
| Nhiều item cùng khóa nhóm | Combiner gộp đúng count và sum |
| Số tiền lớn gần `Long.MAX_VALUE` | Phát hiện overflow hoặc dùng kiểu lớn hơn |
| Khóa `null`/rỗng, status sai | Báo lỗi hoặc quarantine theo hợp đồng |
| Nhiều phiên bản cùng `orderId` | Giữ đúng bản thắng có tie-breaker |
| Lookup missing hoặc dimension trùng | Kiểm soát unmatched/fan-out |
| Chạy lặp với thứ tự dữ liệu khác | Kết quả bất biến nếu nghiệp vụ không phụ thuộc thứ tự |

Nên kiểm thử **từng bước** và cả pipeline cuối. Ví dụ nếu `normalization` gộp mã `"hcm"` thành `"HCM"`, phải xác minh theo ID sau chuẩn hóa trước khi tính tổng; tổng cuối có thể đúng nhưng nhóm sai.

### 8.2. Kiểm thử dựa trên thuộc tính (property-based / metamorphic)

Thay vì chỉ so một vài ví dụ, thiết lập những thuộc tính đúng với mọi đầu vào hợp lệ.

**Bất biến hoán vị** cho tổng theo nhóm:

\[
f(\operatorname{shuffle}(D)) = f(D)
\]

**Bất biến chia–gộp** cho phép tổng hợp kết hợp, khi `A` và `B` là hai phần **không trùng nhau** của dữ liệu:

\[
f(A \cup B) = \operatorname{merge}(f(A), f(B))
\]

**Bất biến chọn tập con:** Khi thêm một giao dịch `CANCELLED` vào nguồn mà quy tắc chỉ tính `PAID`, kết quả tổng hợp phải giữ nguyên.

**Bất biến đồng nhất phiên bản:** Khi thêm một bản sao sự kiện có cùng `eventId` vào pipeline có dedup theo event ID, trạng thái đích sau dedup không thay đổi.

Các thuộc tính phải phù hợp với bài toán: nếu hệ thống đếm mọi event thực nhận, thêm sự kiện trùng có thể **phải** làm tăng count; nếu phép gộp là phép trừ hoặc logic có side effect, chia–gộp không có ý nghĩa.

### 8.3. Randomized tests và seed có thể tái hiện

Khi tạo dữ liệu giả, dùng hạt giống `Random(seed)` cố định và ghi seed nếu bài thử thất bại. Đa dạng:

- Số item và kích thước partition/chunk.
- Phân bố khóa: vài khóa tập trung (skew) hoặc rất nhiều nhóm.
- Tỷ lệ filter, duplicate, unmatched, giá trị 0 và các giá trị biên.
- Thứ tự input, độ trễ tác vụ, số worker.

Ví dụ sinh dữ liệu:

```java
Random random = new Random(12345L);
List<Tx> generated = new ArrayList<>();
String[] regions = {"HN", "HCM", "DN"};
for (int i = 0; i < 100_000; i++) {
    String region = regions[random.nextInt(regions.length)];
    String status = random.nextInt(5) == 0 ? "CANCELLED" : "PAID";
    long amount = random.nextInt(10_000);
    generated.add(new Tx("T-" + i, region, status, amount));
}

assertSame("Generated data",
           sequential(generated), parallel(generated));
```

Đoạn sinh dữ liệu giả định đặt trong lớp `SequentialParallelParity` đã có các import và phương thức tương ứng. Giá trị `amount` không âm và tổng không vượt `long` trong tập thử này. Việc dùng nhiều item làm tăng cơ hội thực thi song song, nhưng một lần PASS không thể chứng minh mọi interleaving đều an toàn.

Để tránh các bài kiểm thử chập chờn, **đừng assert số mili-giây hoặc thứ tự hoàn tất thread**. Hãy assert kết quả, bất biến, thời hạn hợp lý và tình trạng tài nguyên sau khi chạy. Thử nghiệm hiệu năng nên tách khỏi kiểm thử tính đúng.

## 9. Kiểm thử `Future`, hủy, timeout và lỗi từng partition

Phiên bản `withFutures` minh họa tính toán độc lập và gộp kết quả trên một thread. Khi áp dụng thực tế, cần kiểm tra thêm:

1. **Tác vụ thất bại:** Lỗi trong `Callable` được bọc trong `ExecutionException` ở `Future.get()`; không được âm thầm bỏ chunk lỗi và xuất báo cáo thiếu.
2. **Timeout toàn batch:** Deadline không được reset sau mỗi `Future.get()`. Nếu hết hạn, phải có chính sách hủy tác vụ và trạng thái batch.
3. **Interrupt:** Nếu luồng điều phối bị ngắt, cần dừng chờ, khôi phục cờ interrupt ở nơi bắt ngoại lệ phù hợp, và thu hồi tài nguyên.
4. **Retry:** Nếu task được chạy lại, output không được ghi trùng; dùng transaction hoặc idempotency key.
5. **Nguồn lỗi giữa chừng:** Với reader có trạng thái, không được đánh dấu checkpoint đã hoàn thành trước khi writer thật sự commit.
6. **Quá tải:** Hàng đợi của `newFixedThreadPool` mặc định không giới hạn dung lượng; lượng công việc lớn cần bounded queue hoặc backpressure.

Khi một batch có 100 partition và partition thứ 20 lỗi, hai phiên bản tuần tự và song song có thể đã làm những tập việc **khác nhau trước khi dừng**. Không so số item đã *từng được bắt đầu xử lý* rồi kết luận sai; hãy so **trạng thái đã commit** và kết quả sau cùng theo cùng chính sách retry/rollback.

Nếu có side effect như gửi HTTP request, ghi file hoặc phát sự kiện, một `Future` bị hủy không tự thu hồi side effect đã xảy ra. Cần xác minh trực tiếp hệ thống đích và thiết kế ghi lại an toàn.

## 10. Khi dữ liệu có thứ tự, thời gian và trạng thái

### Batch có dữ liệu hữu hạn

Có thể so kết quả sau khi mọi chunk đã xử lý và commit. Đối với pipeline xử lý DB, giữ cùng snapshot hoặc cùng `batchId`, đối chiếu các bảng đầu ra theo khóa duy nhất và kiểm tra số lần ghi. Nếu cần báo cáo sắp xếp, chỉ so danh sách đã sắp theo comparator xác định.

### Streaming theo cửa sổ

Khi xử lý dữ liệu theo event time, không thể so cửa sổ đang mở với kết quả batch cuối ngày rồi yêu cầu bằng nhau. Phải định nghĩa:

- Ranh giới window theo event time, timezone và quy tắc bao gồm mốc đầu/cuối.
- Watermark, allowed lateness và thời điểm coi một cửa sổ là hoàn tất.
- Chính sách correction/retraction hoặc upsert khi dữ liệu đến muộn.
- Cách khử trùng lặp khi cùng `eventId` được gửi lại.

Một cách kiểm chứng là ghi lại tập sự kiện chuẩn của một cửa sổ đã chốt, tính oracle tuần tự, rồi so với trạng thái cuối của streaming sink cho **chính window đó**. Nếu sink phát nhiều phiên bản kết quả theo thời gian, phải so phiên bản đã được cập nhật cuối cùng, không cộng tất cả thông điệp upsert như thể mỗi thông điệp là một giao dịch mới.

### Phân tán nhiều máy

Không chỉ so tổng cuối: kiểm tra mỗi khóa nghiệp vụ được giao đúng partition hoặc có cơ chế dedup toàn cục. Một bản ghi được đọc hai lần ở hai partition có thể dẫn tới tổng lớn hơn dù mỗi worker cục bộ đều tính đúng.

Hãy kiểm tra theo ba tầng:

1. **Local:** Mỗi worker/partition tính đúng số lượng, tổng và tập ID.
2. **Merge:** Combiner toàn cụm cho kết quả đúng bất kể thứ tự hoàn tất của worker.
3. **Sink:** Không thiếu, không trùng sau retry, failover, rescale hoặc restart.

Các kết quả cần đi kèm metadata `runId`, `partitionId`, snapshot/offset và phiên bản quy tắc. Đây là nền tảng để truy vết nguyên nhân khi đầu ra song song lệch oracle tuần tự.

## 11. Quy trình điều tra khi hai kết quả khác nhau

Khi test phát hiện lệch, đừng vội thêm `synchronized` vào mọi chỗ. Hãy xác định mức chênh và công đoạn đầu tiên tạo ra nó:

```mermaid
flowchart TD
    A["Kết quả tuần tự và song song khác nhau"] --> B{"Cùng input/snapshot?"}
    B -->|Không| C["Chốt input rồi chạy lại"]
    B -->|Có| D{"Khác tập ID, count hay chỉ sum?"}
    D -->|Khác ID/count| E["Kiểm tra filter, dedup, join, partition, retry"]
    D -->|Chỉ sum| F["Kiểm tra combiner, overflow, floating-point, rounding"]
    E --> G["Đối soát per-key/per-stage"]
    F --> G
    G --> H{"Có shared mutable state?"}
    H -->|Có| I["Loại side effect; dùng kết quả cục bộ và reduce"]
    H -->|Không| J["Xem thứ tự, khóa, transaction và lỗi từng tác vụ"]
```

Các dấu hiệu và hướng kiểm tra:

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh |
| --- | --- | --- |
| Kết quả khác nhau giữa các lần chạy cùng input | Race condition, biến mutable chung, thứ tự chọn tùy ý | Bỏ side effect, chạy nhiều seed/partition, kiểm tra `findAny` và dedup |
| Chỉ lệch vài đơn vị nhỏ ở tổng số thực | Cách nhóm phép cộng `double` khác | So với ngưỡng số học phù hợp; dùng `BigDecimal` nếu cần chính xác |
| Thiếu item ở cuối batch | Chia chunk sai chỉ số, không xử lý chunk cuối | Kiểm tra item count và tập ID, test kích thước không chia hết |
| Tổng lớn hơn oracle | Join fan-out, duplicate/retry, merge lặp | So counts theo khóa, lineage và số lần ghi |
| Tổng nhỏ hơn oracle | Filter sai, exception bị nuốt, unmatched bị bỏ | So tập ID bị loại, lỗi từng chunk và count |
| Tổng đúng nhưng nhóm sai | Chuẩn hóa khóa sai, join dimension sai | So map từng nhóm và từng ID |
| Chỉ khác thứ tự danh sách | Không bảo đảm encounter order | Đọc lại hợp đồng: sort theo khóa hay so đa tập |
| Chỉ lệch khi input thật đang thay đổi | Không cùng snapshot | Chốt version nguồn, window, checkpoint |
| Chỉ lệch sau restart | Checkpoint/commit sai, sink thiếu idempotency | Đối chiếu trạng thái đã commit theo run/partition |

Nếu có một seed gây sai, lưu seed, input tối thiểu, số worker, kích thước chunk và log ID liên quan để tái hiện. Khi có thể, thu nhỏ tập gây lỗi xuống vài bản ghi để thấy trực tiếp phép biến đổi hoặc interleaving sai.

## 12. Đối soát bằng SQL khi kết quả được ghi vào DB

Nếu cả hai phiên bản ghi vào hai bảng kết quả có cùng schema, hãy đối chiếu trên **cùng một snapshot và khóa nghiệp vụ**, ví dụ `seq_results` và `parallel_results` đều có `region`, `order_count`, `revenue_vnd`.

### 12.1. Phát hiện nhóm thiếu hoặc sai giá trị

```sql
SELECT
    COALESCE(s.region, p.region) AS region,
    s.order_count AS sequential_count,
    p.order_count AS parallel_count,
    s.revenue_vnd AS sequential_revenue,
    p.revenue_vnd AS parallel_revenue
FROM seq_results s
FULL OUTER JOIN parallel_results p
    ON s.region = p.region
WHERE s.region IS NULL
   OR p.region IS NULL
   OR s.order_count IS DISTINCT FROM p.order_count
   OR s.revenue_vnd IS DISTINCT FROM p.revenue_vnd;
```

Đây là cú pháp phù hợp với PostgreSQL, giả định `region` không `NULL` và duy nhất trong mỗi bảng. `IS DISTINCT FROM` giúp so cả trường hợp một phía có `NULL`. Nếu truy vấn trả 0 dòng, hai bảng khớp **theo các cột đã chọn**; vẫn cần đối chiếu ràng buộc duy nhất, tổng hàng và metadata.

### 12.2. So đa tập bản ghi bằng `EXCEPT ALL` hai chiều

```sql
SELECT order_id, amount_vnd FROM seq_detail
EXCEPT ALL
SELECT order_id, amount_vnd FROM parallel_detail;

SELECT order_id, amount_vnd FROM parallel_detail
EXCEPT ALL
SELECT order_id, amount_vnd FROM seq_detail;
```

`EXCEPT ALL` giữ số lần xuất hiện khác nhau của mỗi dòng, giúp phát hiện ghi trùng mà `EXCEPT` thông thường có thể che. Hai chiều là cần thiết vì một chiều chỉ phát hiện những dòng dư từ một phía. Trong hệ thống có bản ghi được phép trùng theo hợp đồng, đây là lựa chọn chính xác hơn việc chuyển hai danh sách thành `Set`.

### 12.3. Kiểm tra tổng quan

```sql
SELECT COUNT(*) AS group_count,
       COALESCE(SUM(order_count), 0) AS transaction_count,
       COALESCE(SUM(revenue_vnd), 0) AS revenue
FROM parallel_results;
```

Với dữ liệu mẫu, kỳ vọng `group_count = 3`, `transaction_count = 6` và `revenue = 840000`. So tổng chỉ là **một lớp kiểm chứng**; truy vấn per-key ở trên mới tìm được lỗi bù trừ giữa nhóm.

## 13. Tách kiểm thử tính đúng khỏi đo hiệu năng

Một pipeline song song có thể đúng nhưng chậm hơn tuần tự vì:

- Tập dữ liệu quá nhỏ, chi phí chia task và gộp kết quả lớn hơn chi phí xử lý.
- Nhiều worker tranh chấp cache, khóa, CPU hoặc connection pool.
- Công việc chủ yếu chờ DB/API, trong khi downstream đã có concurrency/rate limit.
- Số nhóm lớn, dữ liệu lệch khóa (skew) hoặc phải shuffle nhiều giữa các partition.
- Bộ nhớ trung gian, garbage collector và thread scheduling tạo overhead.

**Không viết unit test kiểu `parallelTime < sequentialTime`**: phép đo ngắn dễ nhiễu và phụ thuộc máy chạy. Trước hết kiểm tra tính đúng bằng các bất biến; sau đó đo riêng với dữ liệu đủ lớn, warm-up, điều kiện tài nguyên ổn định và benchmark phù hợp (ví dụ JMH cho Java). Khi dùng DB/API, đo cả throughput, latency p95/p99, lỗi, hàng đợi và mức sử dụng tài nguyên.

Đặc biệt, `parallelStream()` dùng cơ chế thực thi song song của JVM (thông thường dựa trên `ForkJoinPool.commonPool`). Không nên mặc nhiên dùng nó để gọi hàng nghìn HTTP request blocking hoặc JDBC query mà thiếu giới hạn truy cập. Số luồng đồng thời và tải downstream là hai vấn đề khác nhau; dùng thread pool riêng, semaphore, rate limiter và backpressure khi cần.

## 14. Bài tập tự thực hành

**Bài 1 — Phát hiện lỗi `HashMap` dùng chung.** Chạy một phép tính tổng trên vài trăm nghìn bản ghi bằng `parallelStream().forEach` cập nhật `HashMap` không đồng bộ, rồi so với oracle. Thay bằng `groupingBy` với collector phù hợp và kiểm chứng theo từng nhóm. Không dựa vào việc lần chạy sai có luôn tái hiện được.

**Bài 2 — Phép gộp sai.** Thử một phép `reduce` dùng phép trừ rồi thay đổi số partition/đầu vào. Giải thích vì sao phép trừ không có tính kết hợp. Chuyển sang một phép gộp có identity và associativity đúng.

**Bài 3 — Dữ liệu dấu phẩy động.** Tạo tập gồm các số `1.0e16`, `-1.0e16`, `1.0`, so sánh các cách nhóm phép cộng và kết quả parallel. Viết bộ kiểm thử với sai số tuyệt đối/tương đối được xác nhận; nêu lý do không dùng `double` cho tổng tiền.

**Bài 4 — Dedup song song.** Sinh một danh sách sự kiện có nhiều `orderId` và `versionNo`, thậm chí có phiên bản bằng nhau. Định nghĩa tie-breaker; xác nhận chạy tuần tự, song song và đảo thứ tự input đều giữ cùng bản ghi thắng. Ghi lại các bản bị thay thế.

**Bài 5 — Join và aggregation.** Cho một bảng khách hàng bị trùng khóa và một đơn không ghép được. So tuần tự với song song theo từng `orderId`, số matched/unmatched và tổng theo vùng. Chứng minh vì sao chỉ so tổng sau join không đủ.

**Bài 6 — Batch restart.** Chia dữ liệu thành bốn chunk; giả lập lỗi sau hai chunk đã commit. Cho chạy lại bằng chính sách idempotent, rồi so tập khóa và tổng tiền ở sink với oracle tính trên snapshot gốc. Kiểm tra cả khi một chunk được gửi lại hai lần.

**Bài 7 — Streaming window.** Từ một danh sách event có timestamp và ID, tạo tổng theo cửa sổ 5 phút theo event time. Cho event đến trễ và bị replay, xác định watermark và chính sách update; so trạng thái cuối từng cửa sổ với oracle tuần tự khi cửa sổ đã chốt.

## Ghi nhớ

Đối chiếu kết quả tuần tự và song song là một phép **kiểm thử tính đúng**, không phải phép đo tốc độ. Hãy chốt cùng nguồn dữ liệu, viết oracle đơn giản và đáp án tính tay, rồi so theo **khóa, số lượng, giá trị và các bất biến của từng công đoạn**. Khi kết quả không phụ thuộc thứ tự, kiểm thử bằng hoán vị và chia–gộp; khi nghiệp vụ đòi thứ tự hoặc chọn bản ghi thắng, phải định nghĩa tiêu chí xác định.

Trong **DATA_PROCESSING**, các nguyên tắc này áp dụng từ Java Collections/Stream API tới `ExecutorService`, pipeline batch, streaming và hệ thống phân tán. Tránh shared mutable state, dùng phép gộp kết hợp, kiểm soát overflow/rounding và kiểm tra trạng thái đã commit sau lỗi hoặc retry. Chỉ khi các phép đối chiếu và quality gate đạt yêu cầu mới nên tin kết quả tổng hợp song song.
