# Ghép giao dịch với danh mục tham chiếu có bản ghi không khớp

## 1. Bối cảnh bài thực hành

Trong module **DATA_PROCESSING**, pipeline thường nhận giao dịch từ hệ thống nghiệp vụ rồi **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp** bằng Java Collections hoặc Stream API. Khi mở rộng lên batch, streaming hoặc xử lý phân tán, pipeline còn phải quản lý trạng thái, cửa sổ thời gian, backpressure, lỗi và kiểm chứng kết quả.

Bài thực hành này đặt ra một tình huống rất phổ biến: nguồn giao dịch có mã sản phẩm (`productCode`), còn danh mục tham chiếu chứa tên sản phẩm và nhóm hàng. Không phải mã nào của giao dịch cũng có trong danh mục. Có mã bị bỏ trống, mã viết khác chữ hoa/chữ thường, mã tham chiếu bị trùng, hoặc danh mục chưa được cập nhật kịp.

Nếu dùng `inner join` hoặc `filter` mà không quan sát số bản ghi bị loại, doanh thu từ các giao dịch không khớp có thể biến mất khỏi báo cáo. Nếu dùng một `Map` và ghi đè tùy ý khi danh mục có khóa trùng, cùng một giao dịch có thể nhận hai nhóm sản phẩm khác nhau giữa các lần chạy. Mục tiêu là thiết kế một luồng **không làm mất dấu dữ liệu** và cho phép người vận hành xử lý được từng loại bất thường.

Sau bài này, người học sẽ có thể:

- Xác định quy tắc khóa join, độ đầy đủ và tính duy nhất của danh mục.
- Chọn `inner join`, `left join`, `anti join` hoặc tách luồng matched/unmatched theo đúng yêu cầu.
- Tạo pipeline Java 17 tự chứa với Collections/Stream API, kiểm soát bản ghi không khớp và tham chiếu trùng.
- Tính tổng theo nhóm **chỉ từ các bản ghi được ghép hợp lệ**, đồng thời đối soát số lượng, doanh thu và nguyên nhân không ghép được.
- Mở rộng cách làm sang batch, streaming, join theo thời gian, trạng thái chờ, replay và checkpoint.

## 2. Đầu vào và yêu cầu nghiệp vụ

Giả sử đầu vào gồm hai tập:

**Giao dịch** (`transactions`):

| transactionId | productCode | amountCents | eventTime |
| --- | --- | ---: | --- |
| T01 | ` p-01 ` | 1.000 | 2026-01-10T09:00:00Z |
| T02 | P-02 | 2.000 | 2026-01-10T09:01:00Z |
| T03 | P-404 | 3.000 | 2026-01-10T09:02:00Z |
| T04 | P-03 | 4.000 | 2026-01-10T09:03:00Z |
| T05 | rỗng | 5.000 | 2026-01-10T09:04:00Z |
| T06 | P-01 | -1 | 2026-01-10T09:05:00Z |
| T07 | P-02 | 500 | 2026-01-10T09:06:00Z |

**Danh mục** (`product_catalog`):

| productCode | productName | category |
| --- | --- | --- |
| P-01 | Bàn phím | Thiết bị |
| P-02 | Bánh | Thực phẩm |
| P-03 | Áo | Thời trang |
| ` p-03 ` | Áo kiểu mới | Khác |

Các quy tắc của bài:

1. `productCode` được chuẩn hóa bằng trim và viết hoa với `Locale.ROOT` ở **cả hai nguồn**; điều này có nghĩa ` p-01 ` và `P-01` cùng khóa.
2. `transactionId` không được rỗng, thời điểm giao dịch phải có, `amountCents` không âm. Đây là hợp đồng của **luồng mua hàng** trong bài; refund/chargeback muốn dùng số âm phải có mô hình nghiệp vụ và quy tắc riêng.
3. Một khóa danh mục chỉ hợp lệ khi có **đúng một** bản ghi tham chiếu hợp lệ. Hai dòng `P-03` và ` p-03 ` cùng khóa sau chuẩn hóa nên là **tham chiếu mơ hồ**, không được tùy tiện chọn dòng đầu hoặc dòng cuối.
4. Giao dịch có khóa chưa tồn tại được giữ trong luồng **unmatched**; giao dịch có khóa rỗng, khóa tham chiếu mơ hồ cũng cần có lý do rõ ràng.
5. Giao dịch sai hợp đồng như `T06` được đưa sang **rejected**, tách khỏi unmatched: đây là lỗi kiểm tra bản ghi, chưa phải lỗi tìm tham chiếu.
6. Tổng doanh thu theo nhóm sản phẩm chỉ tính từ **matched**. Báo cáo phải nêu cả số lượng và tổng tiền chưa được phân loại để không nhầm đây là toàn bộ doanh thu đầu vào.

Với dữ liệu trên, kết quả mong đợi là:

| Luồng | Giao dịch | Lý do |
| --- | --- | --- |
| Matched | T01, T02, T07 | P-01/P-02 khớp duy nhất |
| Unmatched | T03 | UNKNOWN_PRODUCT_CODE |
| Unmatched | T04 | AMBIGUOUS_REFERENCE |
| Unmatched | T05 | MISSING_PRODUCT_CODE |
| Rejected | T06 | INVALID_TRANSACTION (số tiền âm) |

Doanh thu từ matched: **Thiết bị = 1.000 cents**, **Thực phẩm = 2.500 cents**. Tổng matched = **3.500 cents**. Tổng tiền của unmatched hợp lệ = **12.000 cents** (3.000 + 4.000 + 5.000); không cộng số tiền âm từ rejected vào doanh thu. Đây chỉ là **doanh thu đã phân loại**, không phải doanh thu đầy đủ của bảy bản ghi.

## 3. Hiểu đúng các loại join

Join kết hợp hai nguồn theo một khóa hoặc quan hệ đã định nghĩa. Với giao dịch là phía trái (L) và danh mục là phía phải (R):

| Phép join | Kết quả khi mã giao dịch không tìm thấy danh mục | Dùng khi nào |
| --- | --- | --- |
| **Inner join** | Giao dịch không xuất hiện trong đầu ra | Chỉ cần các bản ghi có đối tác; phải đo số bản ghi bị loại |
| **Left outer join** | Giao dịch vẫn xuất hiện, thuộc tính danh mục là null/không có | Cần giữ toàn bộ giao dịch và phân tích ngoại lệ |
| **Left anti join** | Chỉ lấy giao dịch **không có** đối tác ở phía phải | Xây dựng luồng thiếu tham chiếu |
| **Left semi join** | Chỉ lấy giao dịch có ít nhất một đối tác, không mang cột bên phải | Kiểm tra sự tồn tại, lọc đầu vào theo danh mục |

Không phải tất cả engine, API hoặc truy vấn đều có tên `anti join` hay `semi join`; bảng mô tả *ngữ nghĩa*. Với Java Collections, có thể triển khai tương đương bằng tra cứu `Map` và phân loại bản ghi.

Ví dụ, SQL minh họa cách giữ giao dịch và đánh dấu không khớp:

~~~sql
SELECT
  t.transaction_id,
  t.product_code,
  p.category,
  CASE WHEN p.product_code IS NULL THEN 'UNMATCHED'
       ELSE 'MATCHED'
  END AS join_status
FROM transactions AS t
LEFT JOIN product_catalog AS p
  ON UPPER(TRIM(t.product_code)) = UPPER(TRIM(p.product_code));
~~~

**Cảnh báo về cardinality:** SQL ở trên **chưa kiểm tra khóa trùng của danh mục**. Nếu P-03 có hai bản ghi tham chiếu, một giao dịch P-03 thành **hai dòng sau join**, có thể làm doanh thu bị nhân đôi. Tập thực hành yêu cầu xử lý trùng trước khi join.

Một quy tắc kiểm tra danh mục:

~~~sql
SELECT UPPER(TRIM(product_code)) AS normalized_code, COUNT(*) AS row_count
FROM product_catalog
GROUP BY UPPER(TRIM(product_code))
HAVING COUNT(*) > 1;
~~~

Truy vấn chỉ minh họa để tìm khóa trùng. Trong thực tế còn phải xác nhận tham chiếu nào đang còn hiệu lực tại thời điểm giao dịch, vì danh mục có thể mang phiên bản lịch sử.

## 4. Kiến trúc pipeline và các nhánh đầu ra

~~~text
                      +---------------------------+
Danh mục sản phẩm ---->| Validate + chuẩn hóa mã  |
                      | Unique index / duplicates|
                      +-------------+-------------+
                                    |
                                    v
Giao dịch -> Validate -> Chuẩn hóa -> Lookup theo mã sản phẩm
               |                    |
               v                    +------ MATCHED ------> Enriched -> Aggregate
          REJECTED                  |
                                    +------ UNMATCHED ----> Lý do + hàng chờ xử lý
                                                |
                                                +--> Quản trị danh mục / backfill

                         Reconciliation + metrics + sink kiểm soát
~~~

Luồng **unmatched** không nên tự đặt category = `OTHER`, vì điều đó có thể che lỗi chất lượng danh mục. Chỉ dùng nhóm mặc định nếu đây là **chính sách nghiệp vụ đã được duyệt**, có cờ dữ liệu thiếu và không được biến giao dịch chưa phân loại thành giao dịch đã phân loại hợp lệ.

Luồng **rejected** cũng cần bảo vệ và cơ chế xử lý: ghi mã lỗi, nguồn, ID kỹ thuật được phép và vị trí đầu vào; tránh ghi thẳng payload chứa dữ liệu nhạy cảm vào log. Không gộp lỗi thiếu tham chiếu, lỗi parser và lỗi số tiền âm vào một nhãn chung làm mất nguyên nhân.

### Tiêu chí hoàn tất của bài thực hành

- Mọi giao dịch đầu vào phải được phân loại vào **đúng một** nhánh: matched, unmatched hoặc rejected.
- Danh mục trùng khóa sau chuẩn hóa phải được báo lỗi; không có giao dịch nào bị nhân bản chỉ vì trùng tham chiếu.
- Các giao dịch không khớp vẫn truy vết được để sửa danh mục hoặc backfill.
- Doanh thu nhóm chỉ tính matched; báo cáo bao gồm cả quy mô unmatched và rejected.
- Chạy lại với cùng đầu vào, quy tắc và danh mục snapshot phải cho cùng kết quả.

## 5. Hiện thực Java 17: kiểm tra, lập index, join và tổng hợp

Ví dụ sau dùng Java 17 và các API chuẩn. Trình tự là **chuẩn hóa danh mục → kiểm tra tính duy nhất → validate giao dịch → phân luồng → aggregate**. Mã nguồn minh họa logic batch trong bộ nhớ; không tự cung cấp commit giao dịch, checkpoint hay exactly-once của sink.

~~~java
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public final class TransactionCatalogJoin {
    public record Transaction(
            String transactionId, String productCode,
            long amountCents, Instant eventTime) {}

    public record Product(
            String productCode, String productName, String category) {}

    public record EnrichedTransaction(
            String transactionId, String productCode,
            String productName, String category,
            long amountCents, Instant eventTime) {}

    public enum UnmatchedReason {
        MISSING_PRODUCT_CODE, UNKNOWN_PRODUCT_CODE, AMBIGUOUS_REFERENCE
    }

    public record UnmatchedTransaction(
            Transaction original, UnmatchedReason reason) {}

    public record RejectedTransaction(
            Transaction original, String reason) {}

    public record Outcome(
            List<EnrichedTransaction> matched,
            List<UnmatchedTransaction> unmatched,
            List<RejectedTransaction> rejected,
            Map<String, Long> revenueByCategory,
            List<String> referenceProblems) {
        public Outcome {
            matched = List.copyOf(matched);
            unmatched = List.copyOf(unmatched);
            rejected = List.copyOf(rejected);
            revenueByCategory = Map.copyOf(revenueByCategory);
            referenceProblems = List.copyOf(referenceProblems);
        }
    }

    private record CatalogIndex(
            Map<String, Product> byCode,
            Set<String> ambiguousCodes,
            List<String> problems) {}

    private static String code(String raw) {
        return raw == null ? "" : raw.trim().toUpperCase(Locale.ROOT);
    }

    private static boolean blank(String s) {
        return s == null || s.isBlank();
    }

    private static CatalogIndex createIndex(List<Product> catalog) {
        Map<String, Product> unique = new HashMap<>();
        Set<String> ambiguous = new HashSet<>();
        List<String> problems = new ArrayList<>();

        for (Product product : catalog) {
            if (product == null || blank(product.productCode())
                    || blank(product.productName())
                    || blank(product.category())) {
                problems.add("INVALID_REFERENCE_ROW");
                continue;
            }

            String key = code(product.productCode());
            if (ambiguous.contains(key)) {
                continue;
            }
            Product normalized = new Product(
                    key, product.productName().trim(), product.category().trim());

            Product previous = unique.putIfAbsent(key, normalized);
            if (previous != null) {
                unique.remove(key);
                ambiguous.add(key); // Không tùy ý chọn một trong hai bản ghi.
                problems.add("DUPLICATE_REFERENCE_CODE:" + key);
            }
        }

        return new CatalogIndex(
                Map.copyOf(unique), Set.copyOf(ambiguous), List.copyOf(problems));
    }

    public static Outcome execute(
            List<Transaction> transactions, List<Product> catalog) {
        Objects.requireNonNull(transactions);
        Objects.requireNonNull(catalog);
        CatalogIndex index = createIndex(catalog);

        List<EnrichedTransaction> matched = new ArrayList<>();
        List<UnmatchedTransaction> unmatched = new ArrayList<>();
        List<RejectedTransaction> rejected = new ArrayList<>();

        for (Transaction transaction : transactions) {
            if (transaction == null || blank(transaction.transactionId())
                    || transaction.eventTime() == null
                    || transaction.amountCents() < 0) {
                rejected.add(new RejectedTransaction(
                        transaction, "INVALID_TRANSACTION"));
                continue;
            }

            String key = code(transaction.productCode());
            if (key.isEmpty()) {
                unmatched.add(new UnmatchedTransaction(transaction,
                        UnmatchedReason.MISSING_PRODUCT_CODE));
                continue;
            }
            if (index.ambiguousCodes().contains(key)) {
                unmatched.add(new UnmatchedTransaction(transaction,
                        UnmatchedReason.AMBIGUOUS_REFERENCE));
                continue;
            }

            Product product = index.byCode().get(key);
            if (product == null) {
                unmatched.add(new UnmatchedTransaction(transaction,
                        UnmatchedReason.UNKNOWN_PRODUCT_CODE));
                continue;
            }

            matched.add(new EnrichedTransaction(
                    transaction.transactionId(), key,
                    product.productName(), product.category(),
                    transaction.amountCents(), transaction.eventTime()));
        }

        Map<String, Long> totals = matched.stream().collect(
                Collectors.toMap(
                        EnrichedTransaction::category,
                        EnrichedTransaction::amountCents,
                        Math::addExact,
                        TreeMap::new));

        return new Outcome(matched, unmatched, rejected,
                totals, index.problems());
    }
}
~~~

Các quyết định quan trọng trong đoạn code:

1. `code()` áp dụng **cùng một quy tắc chuẩn hóa** cho giao dịch và danh mục, tránh bỏ sót vì khoảng trắng hoặc chữ hoa/chữ thường.
2. `createIndex()` dùng `Map` để tra cứu nhanh, nhưng phát hiện khóa trùng bằng `putIfAbsent`. Khi một khóa có nhiều dòng tham chiếu, xóa khóa khỏi `unique` và đưa vào `ambiguousCodes`: lookup sẽ không tự chọn một dòng tùy thứ tự đầu vào.
3. Giao dịch không hợp đồng được chuyển sang `rejected` **trước khi lookup**; bản ghi hợp lệ nhưng mã thiếu/không khớp/mơ hồ đi vào `unmatched`.
4. `Collectors.toMap(..., Math::addExact, TreeMap::new)` gom doanh thu theo category và báo lỗi nếu cộng `long` tràn số; ví dụ không cho phép bỏ qua overflow một cách im lặng.
5. `Outcome` trả về các danh sách/map bất biến ở lớp ngoài, thuận lợi cho kiểm thử và tránh sửa ngẫu nhiên dữ liệu kết quả.

**Phạm vi minh họa:** index này bỏ qua dòng danh mục không hợp lệ, ghi lỗi trong `referenceProblems` và chỉ phát hiện trùng giữa các dòng hợp lệ. Nếu tổ chức cần chặn toàn bộ job khi có bất kỳ dòng tham chiếu lỗi, hãy kiểm tra `referenceProblems` tại bước **publication gate**; ví dụ hiện trả kết quả để người học phân tích nhưng chưa tự xuất ra hệ thống chính thức.

Mã thực tế cần thêm kiểm soát transaction ID trùng nếu nguồn hỗ trợ giao hàng at-least-once; tiền tệ, dấu của giao dịch hoàn/trừ, giới hạn số tiền; schema version; hợp đồng loại bỏ khoảng trắng Unicode (nếu cần); và chính sách xử lý trạng thái tham chiếu lịch sử.

## 6. Kiểm thử JUnit 5 với bản ghi không khớp và danh mục trùng

Unit test phải kiểm tra **đồng thời nhánh đầu ra, nguyên nhân và aggregate**; chỉ assert số matched là chưa đủ.

~~~java
import org.junit.jupiter.api.Test;
import java.time.Instant;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;

class TransactionCatalogJoinTest {
    @Test
    void keepsUnmatchedTransactionsAndDoesNotDuplicateRevenue() {
        Instant now = Instant.parse("2026-01-10T09:00:00Z");
        List<TransactionCatalogJoin.Transaction> transactions = List.of(
                new TransactionCatalogJoin.Transaction("T01", " p-01 ", 1000, now),
                new TransactionCatalogJoin.Transaction("T02", "P-02", 2000, now),
                new TransactionCatalogJoin.Transaction("T03", "P-404", 3000, now),
                new TransactionCatalogJoin.Transaction("T04", "P-03", 4000, now),
                new TransactionCatalogJoin.Transaction("T05", " ", 5000, now),
                new TransactionCatalogJoin.Transaction("T06", "P-01", -1, now),
                new TransactionCatalogJoin.Transaction("T07", "P-02", 500, now));

        List<TransactionCatalogJoin.Product> catalog = List.of(
                new TransactionCatalogJoin.Product("P-01", "Bàn phím", "Thiết bị"),
                new TransactionCatalogJoin.Product("P-02", "Bánh", "Thực phẩm"),
                new TransactionCatalogJoin.Product("P-03", "Áo", "Thời trang"),
                new TransactionCatalogJoin.Product(" p-03 ", "Áo mới", "Khác"));

        TransactionCatalogJoin.Outcome result =
                TransactionCatalogJoin.execute(transactions, catalog);

        assertEquals(3, result.matched().size());
        assertEquals(3, result.unmatched().size());
        assertEquals(1, result.rejected().size());
        assertEquals(7, result.matched().size()
                + result.unmatched().size() + result.rejected().size());

        assertEquals(Map.of("Thiết bị", 1000L, "Thực phẩm", 2500L),
                result.revenueByCategory());
        assertEquals(List.of(
                TransactionCatalogJoin.UnmatchedReason.UNKNOWN_PRODUCT_CODE,
                TransactionCatalogJoin.UnmatchedReason.AMBIGUOUS_REFERENCE,
                TransactionCatalogJoin.UnmatchedReason.MISSING_PRODUCT_CODE),
                result.unmatched().stream()
                        .map(TransactionCatalogJoin.UnmatchedTransaction::reason)
                        .toList());
        assertTrue(result.referenceProblems().stream()
                .anyMatch(problem ->
                        problem.startsWith("DUPLICATE_REFERENCE_CODE:")));
    }
}
~~~

Tổng matched = 3.500 cents, không có dòng `T04` bị nhân đôi do danh mục P-03 trùng. Bản ghi `T03` và `T05` vẫn hiện diện trong unmatched; `T06` không lọt vào aggregate. Đây là cơ sở để bổ sung kiểm thử liên quan batch, streaming hoặc phục hồi.

### Các bất biến cần kiểm tra

Giả sử `N` là số bản ghi giao dịch đầu vào (tính cả bản ghi lỗi), `M` là matched, `U` là unmatched và `R` là rejected:

\[
N = M + U + R
\]

Trong bài thực hành, khi mỗi giao dịch nằm ở đúng một nhánh, phép đối soát phải luôn đúng. Còn tổng tiền:

\[
\text{matchedAmount} =
\sum_{\text{mỗi bản ghi matched}} \text{amountCents}
= \sum_{\text{mỗi category}} \text{revenueByCategory}
\]

Không so sánh tổng tiền đầu vào với tổng matched nếu còn unmatched hoặc rejected; chênh lệch đó là **bản chất của phân luồng** và cần báo thành các mục riêng.

Khi danh mục có khóa trùng, invariant bổ sung là mỗi giao dịch chỉ tạo tối đa **một** bản ghi enriched ở nhánh matched; giao dịch bị lỗi mơ hồ sẽ đi unmatched để xử lý chất lượng tham chiếu.

## 7. Thiết kế chính sách cho bản ghi không khớp

Không có một chính sách duy nhất phù hợp mọi hệ thống; chọn theo mức quan trọng nghiệp vụ và khả năng bổ sung danh mục.

| Tình huống | Xử lý đề xuất | Điều cần tránh |
| --- | --- | --- |
| Mã giao dịch rỗng | Tách unmatched và báo nguồn | Tự chọn mã sản phẩm bất kỳ |
| Mã không có trong danh mục | Giữ bản ghi, đánh dấu UNKNOWN, đưa queue/backfill | Âm thầm bỏ giao dịch |
| Khóa danh mục bị trùng | Cách ly khóa mơ hồ hoặc fail job theo policy | Lấy dòng đầu/cuối không có quy tắc |
| Giao dịch sai schema/số tiền | Rejected, thông báo lỗi kiểm tra | Gắn nhãn UNKNOWN làm che lỗi dữ liệu nguồn |
| Danh mục cập nhật chậm | Retry/backfill có giới hạn theo phiên bản | Chờ vô hạn trong state |
| Lỗi kho danh mục hoặc network | Retry có backoff, circuit breaker, báo lỗi kỹ thuật | Biến lỗi hạ tầng thành “mã không tồn tại” |
| Dữ liệu tham chiếu thay đổi theo thời gian | Join *as-of* bằng thời gian hiệu lực | Dùng phiên bản mới cho sự kiện cũ một cách mặc định |

Ở luồng unmatched, metadata hữu ích gồm mã giao dịch được phép, khóa chuẩn hóa (đã qua kiểm soát dữ liệu nhạy cảm), lý do, phiên bản danh mục, thời gian lần đầu thấy và số lần retry. Thiết kế trạng thái xử lý: `PENDING`, `RESOLVED`, `EXPIRED`, `MANUAL_REVIEW`. Mỗi lần retry phải idempotent để không tạo nhiều kết quả doanh thu cho cùng giao dịch.

Chính sách giữ **unmatched hữu hạn** cần xác định TTL và hành động sau thời hạn: cách ly lâu dài có kiểm soát, gửi cảnh báo, phân loại thủ công hoặc bỏ theo hợp đồng. Không tự xóa giao dịch hợp lệ khi vượt TTL nếu luật/quy trình yêu cầu giữ; mặt khác cũng không giữ trạng thái vô hạn làm tăng bộ nhớ và chi phí.

## 8. Thực hành với streaming: danh mục thay đổi và late reference

Trong batch, ta có thể chụp một phiên bản danh mục cố định và join với toàn bộ giao dịch. Streaming phức tạp hơn: giao dịch có thể đến trước bản ghi tham chiếu tương ứng; danh mục cũng có thể được cập nhật, sửa lỗi, xóa hoặc đổi nhóm.

Hai cách phổ biến:

| Thiết kế | Ưu điểm | Rủi ro |
| --- | --- | --- |
| **Broadcast/versioned reference state** | Tra cứu nhanh tại worker, không gọi dịch vụ ngoài cho từng event | Cần phân phối cập nhật đúng thứ tự và checkpoint state |
| **Async lookup tới reference service** | Danh mục có một nguồn quản lý tập trung | Lỗi mạng, timeout, quota, backpressure; cùng event có thể đọc phiên bản khác nhau |

### Cần quyết định *thời điểm nào* của danh mục

Giả sử P-02 đổi category từ “Thực phẩm” sang “Hàng khuyến mãi” lúc 11:00.

- **Current snapshot join:** dùng giá trị danh mục tại thời điểm xử lý. Replay giao dịch 09:00 vào chiều có thể cho nhóm mới.
- **As-of/event-time join:** dùng phiên bản danh mục có hiệu lực tại `transaction.eventTime`, ví dụ các khoảng `validFrom <= eventTime < validTo`. Replay có thể tái hiện nhóm cũ nếu lịch sử danh mục đầy đủ.

Hai lựa chọn có mục tiêu khác nhau. Muốn thống kê lịch sử chính xác, thường cần danh mục **có phiên bản và thời hạn hiệu lực**, cùng quy tắc xử lý khi thiếu phiên bản. Nếu business chủ ý tính theo phân loại mới nhất, current snapshot join phải được ghi rõ để người đọc không ngạc nhiên khi báo cáo lịch sử thay đổi.

~~~text
Giao dịch T08 (P-02, eventTime 09:00)
                  |
                  v
     Tra cứu phiên bản danh mục
         tại eventTime = 09:00
                  |
                  v
          P-02 -> Thực phẩm

Giao dịch T09 (P-02, eventTime 12:00)
                  |
                  v
     Tra cứu phiên bản danh mục
         tại eventTime = 12:00
                  |
                  v
       P-02 -> Hàng khuyến mãi
~~~

Đối với temporal join, kiểm tra cả **không chồng khoảng hiệu lực**, **không có lỗ hổng ngoài chính sách**, **múi giờ và định dạng timestamp**, **bản ghi đến muộn**, **xóa tham chiếu** và **độ trễ cập nhật danh mục**. Watermark giúp điều phối event time nhưng không tự điền giá trị danh mục còn thiếu.

### State, timeout và watermark

Nếu cần chờ reference tới sau, mỗi giao dịch không khớp có thể được giữ trong keyed state theo `productCode`, kết hợp timer để hết hạn sau khoảng đã thỏa thuận. Cần:

- Định rõ điều kiện retry hoặc rejoin khi danh mục cập nhật.
- Giới hạn số bản ghi chờ và thời gian lưu; dùng backpressure/throttling khi backlog tăng.
- Kiểm tra idempotency khi reference tới đúng lúc timeout hoặc khi replay event.
- Đưa state chờ và vị trí nguồn vào checkpoint nhất quán; kiểm thử restore sau lỗi.
- Phân biệt **unknown thật** với **lookup lỗi tạm thời**; không coi timeout dịch vụ là mã không tồn tại.

Với dữ liệu theo event time, chọn chính sách allowed lateness, watermark và thời hạn giữ phiên bản tham chiếu. Một sự kiện đến sau thời điểm đóng cửa sổ có thể cần correction/side output tùy cam kết của sink, chứ không được tự ý cập nhật tổng đã công bố mà không có mô hình cập nhật.

## 9. Batch, phân tán và bảo đảm kết quả

### Batch và chạy lại

Khi đọc hai file hoặc hai bảng nguồn, hãy lưu `catalogSnapshotId` và `inputBatchId` cùng kết quả. Nếu danh mục thay đổi giữa chừng trong một job, một số partition có thể đọc phiên bản trước, số khác đọc phiên bản sau. Một **snapshot nhất quán** giúp kết quả tái hiện được.

Với batch khối lượng lớn, có thể dùng hash join, sort-merge join hoặc broadcast join khi danh mục đủ nhỏ, phụ thuộc engine và dung lượng bộ nhớ. Bài toán nghiệp vụ vẫn không đổi: chuẩn hóa khóa, kiểm tra quan hệ 1–1 của danh mục theo phiên bản và giữ ngoại lệ.

### Xử lý phân tán

Khi thay đổi partition hoặc số worker:

- Danh mục broadcast phải nhất quán hoặc có phiên bản quan sát được tại từng task.
- Dữ liệu giao dịch và reference state theo cùng key phải được định tuyến đúng; hot key có thể làm một worker quá tải.
- Backpressure ở join, queue unmatched và sink phải được đo riêng.
- Đầu ra matched/unmatched/rejected cần cơ chế ghi có khả năng retry an toàn, theo cam kết at-least-once hoặc exactly-once của hệ thống.

Không nhầm `exactly-once` của state/checkpoint với exactly-once của hệ thống nhận kết quả bên ngoài. Với sink append-only, replay có thể tạo thêm bản ghi nếu không có transaction hoặc idempotent key. Khóa idempotent có thể xây từ `sourceSystem`, `transactionId`, `joinPolicyVersion` (tùy nghiệp vụ); không dùng một giá trị thiếu phạm vi và không đủ duy nhất.

### Hiệu năng Java Collections và Stream API

Nếu có `T` giao dịch và `C` bản ghi danh mục, lập hash index `Map` theo mã chuẩn hóa thường có chi phí kỳ vọng **O(C + T)** về số lần tra cứu, và dùng bộ nhớ khoảng O(C) cộng đầu ra. Điều kiện là thao tác hash tương đối ổn định và dữ liệu vừa bộ nhớ. Dùng nested loops giữa giao dịch và danh mục dễ thành O(T × C).

Không nên dùng `parallelStream()` để sửa trực tiếp cùng một `ArrayList`, `HashMap` không đồng bộ trong bước phân luồng. Nếu cần song song, ưu tiên thiết kế partition độc lập, bộ gom thread-safe đúng ngữ nghĩa hoặc các collector phù hợp, rồi đối soát kết quả. Hiệu năng luôn phải đi kèm tính nhất quán.

## 10. Giám sát chất lượng dữ liệu và khả năng quan sát

Ngoài số lượng matched, cần đo tỷ lệ không khớp và nguyên nhân:

\[
\text{matchRate} = \frac{M}{N - R}
\quad\text{khi } N-R>0
\]

\[
\text{unmatchedRate} = \frac{U}{N - R}
\quad\text{khi } N-R>0
\]

\[
\text{rejectedRate} = \frac{R}{N}
\quad\text{khi } N>0
\]

Với ví dụ: N = 7, M = 3, U = 3, R = 1. `matchRate = 3/6 = 50%` và `rejectedRate = 1/7 ≈ 14,3%`. Hai tỷ lệ đầu có mẫu số là giao dịch **hợp lệ về cấu trúc**, còn tỷ lệ rejected dùng toàn bộ đầu vào. Khi mẫu số bằng 0, báo **không xác định** thay vì 100% hoặc 0% tùy tiện.

| Metric | Ý nghĩa |
| --- | --- |
| `join_input_transactions_total` | Số giao dịch nhận vào |
| `join_matched_transactions_total` | Số giao dịch khớp duy nhất |
| `join_unmatched_transactions_total{reason=...}` | Phân loại thiếu mã, mã lạ, tham chiếu mơ hồ |
| `join_rejected_transactions_total{reason=...}` | Lỗi dữ liệu đầu vào |
| `join_reference_duplicate_keys` | Số khóa tham chiếu trùng ở snapshot |
| `join_unmatched_pending_records` | Số bản ghi đang chờ rejoin/retry |
| `join_unmatched_oldest_age_seconds` | Tuổi bản ghi unmatched đang chờ lâu nhất |
| `join_reference_lookup_latency_seconds` | Độ trễ tra cứu khi dùng reference service |
| `join_sink_pending_commits` | Số đợt ghi kết quả chưa được ACK/commit |

Nhãn metric chỉ nên chứa `pipeline`, `reason`, `referenceVersion` và các dimension có cardinality thấp. **Không** đưa `transactionId`, số tài khoản, email hoặc giá trị thuộc dữ liệu nhạy cảm vào metric label.

Cảnh báo cần phân biệt sự cố danh mục và hạ tầng. Nếu tỷ lệ UNKNOWN tăng ngay sau khi có sản phẩm mới, cần kiểm tra đồng bộ danh mục. Nếu lookup timeout tăng nhưng số mã UNKNOWN thấp, vấn đề có thể nằm ở dịch vụ reference. Nếu sau upgrade có nhiều AMBIGUOUS_REFERENCE, có thể pipeline chuẩn hóa khóa đã thay đổi hoặc danh mục thiếu điều kiện thời gian hiệu lực.

## 11. Kiểm thử nâng cao và xử lý sự cố

### Test cases cần bổ sung

| Nhóm | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Chuẩn hóa | `" p-01 "` và `"P-01"` | Cùng key đã thống nhất |
| Khóa null/rỗng | Null, chỉ dấu cách | Unmatched: MISSING_PRODUCT_CODE |
| Khóa không tồn tại | `P-404` | Unmatched: UNKNOWN_PRODUCT_CODE |
| Danh mục trùng | `P-03` và ` p-03 ` | Không nhân đôi giao dịch; báo AMBIGUOUS_REFERENCE |
| Dữ liệu sai | `amountCents < 0` theo hợp đồng bài | Rejected, không cộng doanh thu |
| Phân vùng | Cùng mã xuất hiện ở nhiều worker | Tổng sau merge bằng kết quả tuần tự |
| Replay | Một giao dịch bị giao lại | Idempotency theo hợp đồng, không tính tiền hai lần |
| Reference update | Giao dịch cũ, danh mục mới | Current/as-of join đúng theo chính sách |
| Hệ thống tra cứu lỗi | Lookup timeout/network | Retry hoặc lỗi kỹ thuật, không đánh nhầm UNKNOWN |
| State restore | Crash khi có unmatched pending | Phục hồi và rejoin không mất/nhân đôi giao dịch |
| Overflow | Tổng một category vượt `long` | Phát hiện lỗi hoặc dùng kiểu dữ liệu tiền phù hợp |
| Bảo mật | Payload chứa PII | Log, DLQ, metric không làm lộ giá trị nhạy cảm |

Nên dùng property-based test sinh nhiều tổ hợp giao dịch và danh mục: với mọi tập đầu vào, invariant `N = M + U + R` phải đúng và không có transaction hợp lệ nào xuất hiện ở cả matched lẫn unmatched. Sinh ngẫu nhiên danh mục có khóa chuẩn hóa trùng để bắt lỗi chọn ngẫu nhiên một dòng.

### Kịch bản phục hồi

1. Chạy nguồn cố định để lấy baseline ba luồng đầu ra và tổng tiền.
2. Hoàn tất checkpoint khi còn bản ghi unmatched đang chờ retry.
3. Chèn lỗi worker ngay sau khi ghi một phần đầu ra.
4. Restore state và tiến độ nguồn cùng checkpoint hợp lệ; replay phần còn lại.
5. Kiểm tra trạng thái chờ, lịch sử retry, kết quả sink đã commit và tổng tiền cuối cùng so với baseline.

Nếu sink không hỗ trợ transaction, thiết kế idempotent upsert theo khóa nghiệp vụ ổn định hoặc cơ chế chống trùng phù hợp. Không được chỉ xem số event đã xử lý mà bỏ qua kết quả đã ghi ra ngoài.

## 12. Bài tập mở rộng

1. **Thay đổi yêu cầu:** cho phép giao dịch hoàn tiền với `amountCents` âm; bổ sung `transactionType` và xây quy tắc rõ về dấu trước khi tổng hợp.
2. **Chất lượng danh mục:** thử danh mục có cùng mã nhưng hai dòng trùng hoàn toàn. Quyết định có cho phép deduplicate hay bắt buộc cách ly; giải thích hậu quả với audit.
3. **Temporal join:** thêm `validFrom` và `validTo` vào danh mục; viết thuật toán chọn phiên bản bao phủ `eventTime`, phát hiện chồng lấn.
4. **Chờ reference:** xây pending queue có TTL và cơ chế rejoin khi danh mục có bản ghi mới; test timeout và duplicate delivery.
5. **Tính đúng đắn:** tổng hợp doanh thu theo ngày ở múi giờ được quy định. Kiểm tra sự kiện ở biên ngày, timezone, event đến muộn và correction.
6. **Vận hành:** đặt SLO cho unmatched rate, theo dõi tuổi bản ghi chờ và mô phỏng tham chiếu cập nhật chậm khiến backlog tăng.

### Checklist trước khi công bố kết quả

- [ ] Đã xác định rõ quy tắc chuẩn hóa khóa, null/blank và schema.
- [ ] Danh mục được xác minh tính duy nhất theo khóa và thời gian hiệu lực.
- [ ] Không có bản ghi nào bị mất dấu; mỗi giao dịch thuộc đúng một nhánh.
- [ ] Unmatched có lý do, phiên bản danh mục và cách xử lý tiếp theo.
- [ ] Rejected tách riêng lỗi dữ liệu nguồn, có kiểm soát PII/log.
- [ ] Tổng nhóm và số lượng đối soát được với đầu vào, không tính lặp tham chiếu.
- [ ] Sink và cơ chế replay/idempotency đã được kiểm chứng nếu chạy streaming.
- [ ] Có metrics, cảnh báo và quy trình backfill khi danh mục được sửa.
- [ ] Đã kiểm tra dữ liệu cũ sau nâng cấp schema hoặc thay đổi mapping.

## 13. Câu hỏi tự kiểm tra

1. Vì sao `inner join` có thể làm báo cáo doanh thu nhỏ hơn thực tế mà vẫn không báo lỗi?
2. Khi hai dòng tham chiếu có cùng khóa sau chuẩn hóa, chọn một dòng bất kỳ có thể gây ra những sai lệch nào?
3. Tại sao không nên gộp bản ghi sai số tiền vào cùng nhóm với bản ghi thiếu mã sản phẩm?
4. Nếu muốn replay giao dịch lịch sử nhưng danh mục đã đổi nhóm sản phẩm, cần lưu thông tin gì để tái hiện kết quả?
5. Vì sao báo cáo `matchedAmount` cần được công bố kèm số unmatched và rejected?
6. Trong streaming, khi danh mục tới sau giao dịch, làm thế nào để vừa xử lý pending state vừa không nhân đôi đầu ra sau restore?

Bài thực hành khép lại bằng một nguyên tắc: **join có trách nhiệm không chỉ tạo bản ghi đã ghép, mà còn phải giữ và giải thích được bản ghi không ghép được**. Chuẩn hóa khóa nhất quán, kiểm tra tham chiếu trùng, phân luồng matched/unmatched/rejected, đối soát và thiết kế replay giúp pipeline Java và các hệ thống xử lý dữ liệu mở rộng vẫn tạo ra kết quả có thể tin cậy và truy vết.
