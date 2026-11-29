# Xử lý kết quả cũ khi chạy lại hoặc thay đổi thuật toán

> **Chương:** Công bố đầu ra  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Phân biệt chạy lại dữ liệu với thay đổi thuật toán; quyết định khi nào giữ, thay thế, rút lại hoặc hiệu chỉnh kết quả đã công bố; quản lý snapshot, phiên bản, staging, kiểm chứng, công bố nguyên tử, rollback và lưu vết để batch, streaming và hệ phân tán không trộn kết quả cũ với kết quả mới.

Một hệ thống xuất báo cáo doanh thu mỗi ngày. Lần chạy đầu, thuật toán **v1** tính tất cả giao dịch PAID, bao gồm giao dịch trên môi trường TEST theo chính sách đã định. Sau đó sản phẩm đổi yêu cầu: thuật toán **v2** chỉ tính giao dịch PAID trên kênh LIVE. Cùng một bộ dữ liệu nguồn, v1 và v2 sẽ cho hai tổng khác nhau.

Nếu pipeline chỉ **append** thêm kết quả v2 vào nơi đã chứa v1, một truy vấn SUM có thể cộng cả hai phiên bản, làm doanh thu phình lên. Nếu ghi đè từng nhóm trực tiếp, người đọc có thể thấy một phần đã là v2 trong khi phần khác vẫn là v1. Nếu xóa kết quả cũ trước khi job mới hoàn tất, lỗi giữa chừng có thể khiến dashboard không còn dữ liệu đúng để phục vụ.

Bài này giải quyết câu hỏi cốt lõi: **Khi chạy lại hoặc đổi thuật toán, kết quả đã công bố cần được xử lý thế nào để người dùng nhìn thấy một phiên bản nhất quán, có thể giải thích và phục hồi?**

## 1. Hiểu đúng “kết quả cũ” và phạm vi cần thay thế

Một kết quả được công bố không chỉ là bảng số liệu. Nó là sản phẩm của những đầu vào và quy tắc cụ thể:

\[
O = F(I,V,D,C),
\]

trong đó:

- **I:** Input snapshot, phạm vi nguồn, source offsets/file checksum và quy tắc nhận diện sự kiện.
- **V:** Version của code, thuật toán, normalize/filter/dedup/group/aggregation.
- **D:** Reference data, catalog, tỷ giá hoặc dimension snapshot dùng khi JOIN.
- **C:** Cấu hình nghiệp vụ, timezone, đơn vị, decimal/rounding, window/cutoff.
- **O:** Kết quả đã tính cho một **dataset scope** rõ ràng.

Hai bản O cũ/mới chỉ nên được so sánh trực tiếp nếu xác định được **chúng phục vụ cùng phạm vi nghiệp vụ hay không**.

Ví dụ một dataset scope:

~~~text
dataset           = daily-revenue-usd
businessDate      = 2026-11-28 (UTC)
currency          = USD
tenant            = demo
outputGrain       = (businessDate, productId)
referenceVersion  = catalog-C17
~~~

Những bản kết quả cùng scope có thể cạnh tranh để trở thành **phiên bản đang phục vụ (active revision)**; còn kết quả thuộc ngày khác, tenant khác hoặc tiền tệ khác có thể tồn tại song song.

### Bốn khái niệm không được đánh đồng

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Run/attempt** | Một lần thực thi công việc | job-879, attempt 2 |
| **Algorithm version** | Quy tắc tính toán được áp dụng | revenue-v1 hoặc revenue-v2 |
| **Output revision** | Bản kết quả bất biến có thể kiểm chứng | R101, R102 |
| **Active publication** | Con trỏ/manifest chỉ ra bản consumer hiện nên đọc | active = R102 |

Một run có thể thất bại mà không tạo revision hợp lệ. Một thuật toán có thể được chạy lại nhiều lần trên cùng snapshot; kết quả tương đương không nhất thiết phải công bố thêm một phiên bản mới. Một revision đã được tạo chưa chắc đã được **publish**.

## 2. Chạy lại cùng thuật toán khác đổi thuật toán

Có ít nhất năm tình huống:

| Tình huống | Đầu vào | Thuật toán | Cách xử lý kết quả cũ |
| --- | --- | --- | --- |
| **Retry cùng attempt** | Không đổi | Không đổi | Không tạo thêm business effect; kiểm tra idempotency |
| **Rerun toàn bộ job** | Cùng snapshot | Cùng version | So kết quả; nếu giống thì thường không cần đổi active |
| **Backfill nguồn mới** | Snapshot/range khác hoặc thêm dữ liệu cũ | Có thể giữ | Tạo revision hoặc correction có provenance |
| **Algorithm migration** | Cùng snapshot | v1 → v2 | Tính đầy đủ v2, so diff và thay bản cũ theo policy |
| **Reference/rule correction** | Cùng facts, dimension hoặc quy tắc sửa | Thay dependency | Tạo revision mới, xét các nhóm bị ảnh hưởng |
| **Schema/output-grain migration** | Có thể cùng dữ liệu | Key/format đổi | Phải thay cả phạm vi dữ liệu, xử lý khóa cũ và compatibility |

**Rerun** nghĩa là tính lại, không mặc nhiên đồng nghĩa **republish**. Một job chạy lại với cùng input/rule có thể dùng để kiểm chứng hệ thống hoặc khôi phục staging sau crash mà không thay kết quả người dùng đang thấy.

**Algorithm change** có thể khiến chênh lệch có chủ đích; không gọi mọi số khác v1 là lỗi. Cần giải thích những điểm khác nhau theo ruleVersion, cùng phạm vi so sánh và các tiêu chí QA được duyệt.

### Vì sao “ghi thêm bản mới” dễ sai?

Giả sử dữ liệu cũ có doanh thu 250 USD, dữ liệu tính lại có 220 USD. Nếu một consumer truy vấn tổng từ hai snapshot mà không lọc revision:

\[
250+220=470\ \mathrm{USD}.
\]

Đây không phải doanh thu mới. Nó là **cùng tập giao dịch được biểu diễn dưới hai thuật toán**. Vì vậy output phải mang revision và cần có cơ chế chọn đúng một bản active hoặc áp delta/retraction có định danh.

## 3. Đặt hợp đồng công bố trước khi viết sink

Một hợp đồng output tối thiểu nên nêu:

- **Dataset ID và grain:** Một dòng đại diện cho cái gì? Ngày + sản phẩm + currency hay một sự kiện?
- **Input scope:** SnapshotId, offsets/cutoff, rule cho deleted/late data và completeness.
- **Algorithm/rule version:** Normalize, filter, join, dedup, aggregate, rounding.
- **Reference version:** Catalog, tỷ giá, lịch sử hiệu lực hoặc dữ liệu enrichment.
- **Output revision:** Bản dữ liệu bất biến, có id và fingerprint.
- **State:** STAGED, VALIDATED, PUBLISHED, SUPERSEDED, REJECTED, ROLLED_BACK hoặc RETAINED theo semantics công bố.
- **Publish policy:** Snapshot replacement, keyed upsert, delta/retraction hoặc correction append-log.
- **Consumer contract:** Reader chọn bản mới nhất bằng cách nào? Có hỗ trợ xóa khóa, rollback, schema cũ?
- **Retention và rollback:** Giữ bản cũ bao lâu, được phép quay lại hay không?
- **Validation:** Những bất biến bắt buộc trước khi đổi con trỏ active.

### Trạng thái kết quả và tính khả kiến

~~~mermaid
stateDiagram-v2
    [*] --> COMPUTING
    COMPUTING --> STAGED: Write isolated candidate
    STAGED --> VALIDATING: Reconcile counts, keys, sums
    VALIDATING --> VALIDATED: All required checks pass
    VALIDATING --> REJECTED: Quality gate fails
    VALIDATED --> PUBLISHED: Atomic publish decision
    PUBLISHED --> SUPERSEDED: New revision becomes active
    SUPERSEDED --> RETAINED: Keep for audit and rollback
    VALIDATED --> REJECTED: Cancel or obsolete before publish
    REJECTED --> [*]
~~~

**PUBLISHED** trong sơ đồ có nghĩa revision đã từng được kích hoạt; sau đó nó có thể là SUPERSEDED. Một snapshot **STAGED** không được coi là phiên bản chính thức chỉ vì tệp hoặc bảng staging đã tồn tại.

### Publication domain và atomicity

Một lần đổi active có thể áp cho:

- Toàn dataset theo ngày.
- Một tenant.
- Một tập partitions được quy định độc lập.
- Một window/event-time key.

Cần nêu **phạm vi nguyên tử**. Nếu hệ chỉ thay từng partition, reader có thể thấy hỗn hợp phiên bản trong một truy vấn nhiều partitions. Nếu yêu cầu báo cáo ngày phải nhất quán toàn ngày, cần publication transaction/manifest cho cả ngày thay vì 100 lệnh upsert độc lập không có isolation thích hợp.

## 4. Chọn một trong bốn chiến lược xử lý kết quả cũ

| Chiến lược | Cách làm | Khi phù hợp | Bẫy lớn |
| --- | --- | --- | --- |
| **Snapshot replacement + atomic pointer** | Ghi revision mới riêng, validate, chuyển con trỏ active | Batch report, dataset read nhiều dòng | Pointer và dữ liệu phải khả kiến nhất quán |
| **Keyed full-state upsert** | Ghi giá trị mới theo (scope,key,revision) | Materialized view hỗ trợ replace theo khóa | Khóa không còn ở v2 phải được xóa/tombstone |
| **Delta/retraction changelog** | Phát phần chênh new-old theo khóa | Streaming aggregate, hệ downstream hiểu updates | Duplicate delta hoặc áp sai thứ tự làm sai tổng |
| **Append immutable revisions** | Giữ mọi bản, consumer chọn active/latest hợp lệ | Audit, data lake, event-sourced/report snapshots | SUM mọi revisions sẽ nhân doanh thu |

Một hệ có thể **kết hợp** append immutable history với active pointer: lưu mọi revision để audit nhưng chỉ expose một bản đã validate cho truy vấn chính.

### Phương án nguy hiểm: Xóa trước, ghi sau

~~~text
DELETE old published rows
WRITE new rows, one partition at a time
~~~

Nếu job dừng giữa chừng, người dùng thấy thiếu dữ liệu hoặc hỗn hợp. Với transaction đủ phạm vi, thao tác xóa+ghi có thể atomic; nhưng với file store/partitions rộng thường khó bao trùm toàn bộ. An toàn hơn là ghi candidate riêng và đổi manifest/con trỏ **sau** khi dữ liệu đã đầy đủ.

### Phương án nguy hiểm: Chỉ upsert những khóa có trong v2

Giả sử thuật toán v1 tạo nhóm X, Y, Z. Thuật toán v2 bỏ hẳn nhóm Y. Nếu upsert chỉ X và Z, bản ghi Y cũ **vẫn tồn tại** và bị tính trong báo cáo mới.

Phải xử lý **tập khóa bị mất**:

\[
K_{\mathrm{removed}}=K_{\mathrm{old}}\setminus K_{\mathrm{new}}.
\]

Với keyed view, các khóa này cần tombstone/delete theo version đúng. Với full snapshot replacement, reader chuyển hoàn toàn sang tập khóa mới nên Y không còn xuất hiện trong view active.

## 5. Bộ dữ liệu mẫu: Cùng facts, hai quy tắc doanh thu

Ta dùng ngày 2026-11-28 UTC, currency USD, và hai thuật toán:

- **v1:** Tính tổng các giao dịch có status **PAID** (bao gồm kênh LIVE và TEST).
- **v2:** Tính tổng các giao dịch **PAID và LIVE**; không cộng TEST theo quy tắc mới.

Hai quy tắc đều tường minh; thay đổi từ v1 sang v2 là **thay hợp đồng**, không mặc nhiên kết luận v1 từng triển khai sai.

### 5.1. Input snapshot S42

| Row | eventId | productId | status | channel | Amount USD | Ghi chú |
| ---: | --- | --- | --- | --- | ---: | --- |
| 1 | E01 | A | PAID | LIVE | 100.00 | Unique |
| 2 | E02 | A | PAID | LIVE | 40.00 | Unique |
| 3 | E03 | B | PAID | LIVE | 50.00 | Unique |
| 4 | E04 | B | PAID | TEST | 30.00 | v1 nhận, v2 loại |
| 5 | E05 | C | PAID | LIVE | 20.00 | Unique |
| 6 | E06 | A | PAID | LIVE | 10.00 | Unique |
| 7 | E07 | C | PENDING | LIVE | 25.00 | Cả hai loại |
| 8 | E03 | B | PAID | LIVE | 50.00 | Replay E03 |
| 9 | E06 | A | PAID | LIVE | 10.00 | Replay E06 |

Có **9 raw messages, 7 eventIds duy nhất, 2 replays**. Cùng ID nhưng canonical payload khác phải gây conflict hoặc đi theo quy tắc version đã định; không tự chọn bản đến trước.

### 5.2. So sánh kết quả

| productId | v1 SUM USD | v1 COUNT | v2 SUM USD | v2 COUNT | Delta SUM (v2−v1) |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 150.00 | 3 | 150.00 | 3 | 0.00 |
| B | 80.00 | 2 | 50.00 | 1 | -30.00 |
| C | 20.00 | 1 | 20.00 | 1 | 0.00 |
| **Tổng** | **250.00** | **6** | **220.00** | **5** | **-30.00** |

- **R101:** Snapshot kết quả thuật toán v1, tổng 250.00 USD.
- **R102:** Snapshot kết quả thuật toán v2, tổng 220.00 USD.
- Chênh lệch -30.00 USD đúng bằng E04=30.00 thuộc kênh TEST.

**Delta của báo cáo không phải giao dịch thanh toán mới.** Nếu downstream là bảng fact/ledger, không tạo một payment -30 USD. Nếu downstream là materialized aggregate hỗ trợ delta, hãy phát điều chỉnh có key, version và operationId, chỉ áp một lần.

### 5.3. Rerun giống hệt có thể là no-op

Chạy lại v1 trên S42 cùng schema, normalization, reference và ruleVersion phải tạo cùng Map A/B/C và tổng 250.00. Nếu hai kết quả canonical tương đương, không cần tạo business publication effect mới. Nếu khác, phải điều tra việc input/reference không được pin, xử lý floating-point, clock/random hoặc race điều phối; không ghi đè mù bản đang phục vụ.

## 6. Staging trước, validation rồi công bố nguyên tử

~~~mermaid
flowchart TD
    I["Pin S42, v2, reference version"] --> C["Compute candidate for full scope"]
    C --> S["Write isolated staging R102"]
    S --> V["Validate row counts, keys and totals"]
    V --> D{"Quality gate passed?"}
    D -- "No" --> F["Reject candidate, keep R101 active"]
    D -- "Yes" --> P["Atomic CAS publish pointer"]
    P --> R["Readers choose R102"]
    R --> H["Retain R101 for audit / rollback"]
    F --> Q["Repair / rerun with versioned evidence"]
~~~

Các bước quan trọng:

1. **Staging isolation:** Không lộ candidate chưa hoàn tất cho consumer.
2. **Completion barrier:** Tất cả required shards/partitions đã xong, không thiếu phần dữ liệu bắt buộc.
3. **Quality gate:** Đối soát raw, unique, filtered, per-group sum/count, currency và reference snapshot.
4. **Manifest:** Danh sách toàn bộ partitions/files và checksum của revision mới.
5. **Visibility:** Manifest và dữ liệu đều bền vững/khả kiến trước khi đổi active.
6. **Atomic publication:** Chỉ đổi con trỏ khi expected generation và revision khớp.
7. **Retention:** Giữ bản cũ cho audit và rollback; không xóa dữ liệu còn reader đang dùng.
8. **Failure isolation:** Job tính R102 lỗi không được khiến R101 biến mất.

### Atomicity phụ thuộc hệ lưu trữ

Một filesystem có thể có rename nguyên tử trong phạm vi nhất định. Object storage có semantics khác; database có thể dùng transaction/CAS; một table format có transaction log/manifest để thay snapshot. Không được suy rằng upload xong file cuối cùng là cả dataset đã được công bố nguyên tử.

**Hợp đồng consumer** cần bảo đảm mỗi truy vấn đọc **một revision hoàn chỉnh**. Nếu cần atomicity trên cả ngày, không chỉ atomic từng productId mà để các khóa thuộc nhiều version cùng tồn tại trong một truy vấn.

## 7. Reader phải ghim active revision cho một phiên đọc

Ví dụ cấu trúc:

~~~text
revision_store/
  R101/manifest + immutable data
  R102/manifest + immutable data

publication_pointer:
  datasetScope = demo/2026-11-28/USD
  generation   = 2
  active       = R102
~~~

Reader lấy pointer **một lần**, mở manifest và đọc toàn bộ nhóm/partitions thuộc revision đó. Nếu pointer đổi giữa lúc truy vấn, reader có thể hoàn thành truy vấn trên bản cũ đã pin hoặc restart cả truy vấn theo policy, **không kết hợp nửa R101 và nửa R102**.

### Generation khác revision ID

Khi rollback có phê duyệt, con trỏ có thể quay về dữ liệu R101, nhưng **generation không được giảm**:

~~~text
generation=1 active=R101
generation=2 active=R102
generation=3 active=R101  (rollback được ghi nhận)
~~~

Revision ID định danh dữ liệu bất biến; generation định danh **thứ tự các quyết định publish**. Điều đó giúp chặn writer cũ dùng compare-and-swap và giải thích rõ một lần rollback là một hành động mới, không phải hệ thống quay ngược thời gian.

### Consumer cache và TTL

Một số dashboard cache bản active 30 giây. Sau khi pointer đổi, có thể có người thấy R101 và người thấy R102 trong khoảng ngắn. Cần hợp đồng rõ về cache invalidation, propagation delay, UI display version và tính nhất quán theo phiên đọc.

Không gọi “mọi consumer đã nhìn thấy R102” ngay khi commit pointer nếu kiến trúc dùng caches/replication hoặc materialized views bất đồng bộ. Phân biệt **publication committed** với **consumer convergence confirmed**.

## 8. Java 17: Tính hai revision, kiểm tra diff và chuyển active an toàn

Ví dụ Java 17 dưới đây dùng **Collections, Stream API và các record bất biến** để minh họa:

- Đọc snapshot hữu hạn S42 và chuẩn hóa từng event.
- Dedup theo eventId sau khi canonicalization; duplicate khác payload gây conflict.
- Tính v1 và v2 độc lập, **không sửa trạng thái của R101 khi tính R102**.
- Aggregate theo (businessDate, productId) bằng BigDecimal và (sum,count).
- Tính delta từng nhóm, đối soát total/count trước publication.
- Stage hai revisions và chỉ đổi **active pointer** bằng compare-and-swap trên generation.
- Thử writer cũ dùng expected generation sai, phải bị từ chối.
- Rollback về R101 với **generation mới**, sau đó kích hoạt lại R102.
- Recompute cùng S42/v1 phải bằng kết quả R101, không tạo thêm logical effect.

Chương trình không sử dụng thư viện ngoài; đây là **mô phỏng trong RAM**, không phải giao thức transactional publication đầy đủ cho object store hay database production.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class VersionedOutputPublicationDemo {
    record Raw(
        String eventId,
        String businessDate,
        String productId,
        String status,
        String channel,
        String amount,
        String currency
    ) {}

    record Payment(
        String eventId,
        LocalDate day,
        String productId,
        String status,
        String channel,
        BigDecimal amount,
        String currency
    ) {}

    record GroupKey(
        LocalDate day, String productId
    ) implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int d = day.compareTo(other.day);
            return d != 0
                ? d : productId.compareTo(other.productId);
        }
    }

    record Stats(BigDecimal sum, long count) {
        Stats {
            Objects.requireNonNull(sum);
            if (count < 0) {
                throw new IllegalArgumentException(
                    "Negative count"
                );
            }
        }

        static Stats zero() {
            return new Stats(new BigDecimal("0.00"), 0L);
        }

        static Stats from(Payment p) {
            return new Stats(p.amount(), 1L);
        }

        Stats plus(Stats other) {
            return new Stats(
                sum.add(other.sum),
                Math.addExact(count, other.count)
            );
        }
    }

    record ReportRevision(
        String revisionId,
        String inputSnapshotId,
        String algorithmVersion,
        int rawCount,
        int uniqueCount,
        SortedMap<GroupKey, Stats> groups
    ) {
        ReportRevision {
            groups = Collections.unmodifiableSortedMap(
                new TreeMap<>(groups)
            );
        }

        long acceptedCount() {
            return groups.values().stream()
                .mapToLong(Stats::count)
                .sum();
        }

        BigDecimal total() {
            return groups.values().stream()
                .map(Stats::sum)
                .reduce(
                    new BigDecimal("0.00"),
                    BigDecimal::add
                );
        }

        int replayCount() {
            return rawCount - uniqueCount;
        }
    }

    static String nonblank(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException(
                "Missing required field"
            );
        }
        return raw.trim();
    }

    static Payment normalize(Raw r) {
        String eventId = nonblank(r.eventId());
        LocalDate day = LocalDate.parse(
            nonblank(r.businessDate())
        );
        String product = nonblank(r.productId())
            .toUpperCase(Locale.ROOT);
        String status = nonblank(r.status())
            .toUpperCase(Locale.ROOT);
        String channel = nonblank(r.channel())
            .toUpperCase(Locale.ROOT);
        String currency = nonblank(r.currency())
            .toUpperCase(Locale.ROOT);

        if (!Set.of("A", "B", "C").contains(product)
                || !Set.of("PAID", "PENDING").contains(status)
                || !Set.of("LIVE", "TEST").contains(channel)
                || !"USD".equals(currency)) {
            throw new IllegalArgumentException(
                "Unsupported canonical field"
            );
        }

        BigDecimal amount = new BigDecimal(
            nonblank(r.amount())
        ).setScale(2, RoundingMode.UNNECESSARY);

        if (amount.signum() <= 0) {
            throw new IllegalArgumentException(
                "Amount must be positive"
            );
        }

        return new Payment(
            eventId, day, product,
            status, channel, amount, currency
        );
    }

    static Payment identicalOrFail(
            Payment first, Payment second) {
        if (!first.equals(second)) {
            throw new IllegalStateException(
                "Conflicting eventId: " + first.eventId()
            );
        }
        return first;
    }

    static ReportRevision compute(
            List<Raw> source,
            String revisionId,
            String algorithmVersion) {
        if (!Set.of("v1", "v2")
                .contains(algorithmVersion)) {
            throw new IllegalArgumentException(
                "Unknown algorithm version"
            );
        }

        // Dedup toàn input snapshot trước khi aggregate.
        Map<String, Payment> unique =
            source.stream()
                .map(VersionedOutputPublicationDemo::normalize)
                .collect(Collectors.toMap(
                    Payment::eventId,
                    Function.identity(),
                    VersionedOutputPublicationDemo::
                        identicalOrFail,
                    TreeMap::new
                ));

        // Hai version chỉ khác predicate, không sửa facts.
        SortedMap<GroupKey, Stats> grouped =
            unique.values().stream()
                .filter(p -> p.status().equals("PAID"))
                .filter(p -> algorithmVersion.equals("v1")
                    || p.channel().equals("LIVE"))
                .collect(Collectors.toMap(
                    p -> new GroupKey(
                        p.day(), p.productId()
                    ),
                    Stats::from,
                    Stats::plus,
                    TreeMap::new
                ));

        return new ReportRevision(
            revisionId,
            "S42",
            algorithmVersion,
            source.size(),
            unique.size(),
            grouped
        );
    }

    // Demo mô phỏng atomic pointer; chưa hỗ trợ nhiều JVM.
    static final class Repository {
        private final Map<String, ReportRevision> staged =
            new HashMap<>();

        private String activeRevisionId;
        private long generation;

        void stage(ReportRevision candidate) {
            ReportRevision old = staged.putIfAbsent(
                candidate.revisionId(), candidate
            );
            if (old != null && !old.equals(candidate)) {
                throw new IllegalStateException(
                    "Revision ID reused with different data"
                );
            }
        }

        synchronized boolean publish(
                String revisionId,
                long expectedGeneration) {
            if (generation != expectedGeneration) {
                throw new IllegalStateException(
                    "STALE_PUBLICATION_GENERATION"
                );
            }

            if (!staged.containsKey(revisionId)) {
                throw new IllegalArgumentException(
                    "Revision not staged"
                );
            }

            if (Objects.equals(
                    activeRevisionId, revisionId)) {
                return false; // Đã active, không ghi lại.
            }

            // Trong production phải validate trước bước này.
            activeRevisionId = revisionId;
            generation = Math.addExact(generation, 1L);
            return true;
        }

        synchronized ReportRevision active() {
            return activeRevisionId == null
                ? null : staged.get(activeRevisionId);
        }

        synchronized long generation() {
            return generation;
        }
    }

    static Raw r(
            String id, String product,
            String status, String channel, String amount) {
        return new Raw(
            id, "2026-11-28", product,
            status, channel, amount, "USD"
        );
    }

    static void printDifferences(
            ReportRevision oldRevision,
            ReportRevision newRevision) {
        SortedSet<GroupKey> keys = new TreeSet<>();
        keys.addAll(oldRevision.groups().keySet());
        keys.addAll(newRevision.groups().keySet());

        for (GroupKey key : keys) {
            Stats before = oldRevision.groups()
                .getOrDefault(key, Stats.zero());
            Stats after = newRevision.groups()
                .getOrDefault(key, Stats.zero());

            BigDecimal delta = after.sum()
                .subtract(before.sum());
            long countDelta = Math.subtractExact(
                after.count(), before.count()
            );

            System.out.println(
                "DIFF " + key.day() + "/" + key.productId()
                + " amount=" + delta
                + " count=" + countDelta
            );
        }
    }

    public static void main(String[] args) {
        List<Raw> input = List.of(
            r("E01", "A", "PAID",    "LIVE", "100.00"),
            r("E02", "A", "PAID",    "LIVE", "40.00"),
            r("E03", "B", "PAID",    "LIVE", "50.00"),
            r("E04", "B", "PAID",    "TEST", "30.00"),
            r("E05", "C", "PAID",    "LIVE", "20.00"),
            r("E06", "A", "PAID",    "LIVE", "10.00"),
            r("E07", "C", "PENDING", "LIVE", "25.00"),
            r("E03", "B", "PAID",    "LIVE", "50.00"),
            r("E06", "A", "PAID",    "LIVE", "10.00")
        );

        ReportRevision oldRevision =
            compute(input, "R101", "v1");
        ReportRevision newRevision =
            compute(input, "R102", "v2");
        ReportRevision sameRerun =
            compute(input, "R101", "v1");

        if (!oldRevision.equals(sameRerun)
                || oldRevision.rawCount() != 9
                || oldRevision.uniqueCount() != 7
                || oldRevision.replayCount() != 2
                || oldRevision.acceptedCount() != 6
                || newRevision.acceptedCount() != 5
                || oldRevision.total().compareTo(
                    new BigDecimal("250.00")
                ) != 0
                || newRevision.total().compareTo(
                    new BigDecimal("220.00")
                ) != 0) {
            throw new AssertionError(
                "Unexpected revision values"
            );
        }

        Repository repository = new Repository();
        repository.stage(oldRevision);
        repository.stage(newRevision);
        repository.stage(sameRerun); // Idempotent staging.

        // Lần đầu công bố.
        repository.publish("R101", 0L);

        // Migration chỉ đổi pointer sau khi đã validate.
        repository.publish("R102", 1L);

        // Worker cũ không thể ghi đè revision mới.
        boolean staleRejected = false;
        try {
            repository.publish("R101", 1L);
        } catch (IllegalStateException ex) {
            staleRejected = true;
        }

        // Rollback tạo generation mới, không xóa lịch sử.
        repository.publish("R101", 2L);
        // Sau kiểm tra, có thể kích hoạt lại R102.
        repository.publish("R102", 3L);

        if (!staleRejected
                || repository.generation() != 4L
                || !repository.active().equals(newRevision)) {
            throw new AssertionError(
                "Publication CAS / rollback failed"
            );
        }

        System.out.println(
            "raw=" + oldRevision.rawCount()
            + " unique=" + oldRevision.uniqueCount()
            + " replay=" + oldRevision.replayCount()
        );
        System.out.println(
            "R101 accepted=" + oldRevision.acceptedCount()
            + " total=" + oldRevision.total()
        );
        System.out.println(
            "R102 accepted=" + newRevision.acceptedCount()
            + " total=" + newRevision.total()
        );
        printDifferences(oldRevision, newRevision);
        System.out.println(
            "staleWriterRejected=" + staleRejected
        );
        System.out.println(
            "active=" + repository.active().revisionId()
            + " generation=" + repository.generation()
        );
    }
}
~~~

Đầu ra trọng tâm:

~~~text
raw=9 unique=7 replay=2
R101 accepted=6 total=250.00
R102 accepted=5 total=220.00
DIFF 2026-11-28/A amount=0.00 count=0
DIFF 2026-11-28/B amount=-30.00 count=-1
DIFF 2026-11-28/C amount=0.00 count=0
staleWriterRejected=true
active=R102 generation=4
~~~

### Những điểm mã minh họa

1. **Normalized facts không đổi:** Hai thuật toán đều bắt đầu từ cùng tập eventId unique. Không sửa raw source khi tính v2.
2. **Rule version quyết định filter:** v1 nhận PAID; v2 nhận PAID+LIVE.
3. **BigDecimal giữ tiền chính xác:** setScale(2, UNNECESSARY) phát hiện giá trị vượt precision contract thay vì làm tròn ngầm.
4. **Immutable revision:** Bản ghi và SortedMap kết quả không bị worker khác cập nhật sau stage.
5. **Revision ID tái sử dụng có guard:** Cùng R101 mà dữ liệu khác sẽ bị từ chối thay vì ghi đè.
6. **Pointer CAS:** Publication thế hệ 1 không được thực hiện sau khi active đã chuyển sang thế hệ 2.
7. **Rollback:** Kích hoạt lại R101 không xóa R102; generation tăng tiếp.
8. **Diff theo union keys:** Nếu một nhóm mất hoàn toàn ở v2, giá trị v2 mặc định là zero để phát hiện cần delete/tombstone.
9. **Stream API chỉ dùng trên collection hữu hạn:** Không có connector thật, durable state, distributed checkpoint hoặc transactional sink.

### Giới hạn của lớp Repository

Repository giữ staging và publication pointer trong RAM; nó dùng synchronized cho đường publish, **không chứng minh atomicity giữa nhiều máy** hoặc giữa dữ liệu phân tán và pointer trên object storage. Production phải có atomic CAS/transaction/lease/fencing từ hệ quản lý metadata thích hợp, và đảm bảo manifest/data đã bền vững trước publication.

Chương trình gọi stage mà chưa có trạng thái QA lưu bền vững; ở production, chỉ revision có validation record PASS và đầy đủ shard manifests mới được phép publish.

## 9. So sánh hai revisions: full-state, delta và tombstone

Chênh lệch giữa bản cũ và bản mới có thể được biểu diễn theo khóa output:

\[
\Delta(k)=O_{\mathrm{new}}(k)-O_{\mathrm{old}}(k).
\]

Với fixture:

\[
\Delta(A)=0,\quad
\Delta(B)=-30,\quad
\Delta(C)=0.
\]

Nếu lưu **full-state** trong một materialized view, giá trị B của R102 phải là **50.00**, không phải cộng thêm -30 theo kiểu một bản thanh toán. Nếu lưu **delta**, phải ghi \(-30\) có định danh thao tác và bảo đảm chỉ được áp đúng một lần.

### Full-state update và change delta là hai hợp đồng khác

~~~text
FULL_STATE_UPSERT:
  key       = (2026-11-28, B, USD)
  revision  = R102
  sum       = 50.00
  count     = 1

AGGREGATE_DELTA:
  key             = (2026-11-28, B, USD)
  fromRevision    = R101
  toRevision      = R102
  operationId     = R101-to-R102-B
  deltaSum        = -30.00
  deltaCount      = -1
~~~

Consumer của full-state phải **replace**; consumer của delta phải **apply once** trên đúng trạng thái cha. Không được vừa upsert 50 rồi trừ thêm 30, vì như vậy kết quả B thành 20 sai.

### Delta cần điều kiện tiền đề

Nếu consumer đang ở R100 thay vì R101, áp delta R101→R102 có thể sai vì delta được tính so với một baseline khác. Nên ghi:

- Source revision và target revision.
- Operation ID để dedup.
- Before/after fingerprint hoặc expected current revision.
- Logical group key và metric schema.
- Policy khi bản out-of-order đến.

Một giao thức có thể dùng **compare-and-swap** trên key/revision, hoặc consumer tái dựng từ một full snapshot R102 khi thiếu chuỗi delta.

### Tombstone khi một nhóm không còn tồn tại

Ví dụ trong một biến thể v3, product B bị chuyển hoàn toàn sang bucket sản phẩm mới hoặc chỉ gồm các event bị loại. Khi đó \(K_{\mathrm{new}}\) không chứa khóa B.

Với một view cập nhật trực tiếp:

~~~text
UPSERT new revision rows
TOMBSTONE old keys absent from new revision
VALIDATE materialized view has exactly expected keys
ACTIVATE revision
~~~

Các thao tác phải có ranh giới publication nhất quán. Nếu reader có thể nhìn thấy UPSERT nhưng chưa thấy TOMBSTONE, nó có thể cộng thêm B cũ. Full snapshot replacement xử lý naturally bằng việc con trỏ mới không chứa B.

### Khi có nhiều metric cùng một key

Nếu một nhóm chứa sum, count, average và uniqueCustomers, chúng phải được cập nhật đồng nhất theo revision. Chỉ sửa sum mà giữ count cũ khiến average suy ra sai. Với average, nên lưu **sum+count** để tính lại sau khi thay dữ liệu; không cộng/chỉnh average theo delta mà không có trạng thái merge đúng.

## 10. Khi thuật toán đổi cả khóa, schema hoặc đơn vị đầu ra

Thay một predicate như v1→v2 tương đối đơn giản vì grain vẫn là (ngày, productId). Thay thuật toán có thể còn đổi:

- Product alias/canonicalization: từ SKU-OLD thành SKU-NEW.
- Grouping: từ theo product sang theo category.
- Window: từ giờ UTC sang ngày theo Asia/Ho_Chi_Minh.
- Currency: từ amount gốc sang số tiền đã quy đổi.
- Rounding: từ per-event rounding sang round sau aggregate.
- JOIN: từ catalog hiện tại sang as-of catalog theo eventTime.
- Top-K threshold, approximate sketches, dedup identity.
- Output fields, nullability, numeric scale và format.

Trong các trường hợp ấy, **không thể dùng một lệnh UPDATE amount cho các khóa cũ** nếu keyspace/schema đã khác. Phải xác định rõ migration plan cho dataset cũ và consumer.

### Ví dụ thay đổi grain

~~~text
v1:
  key=(date, productId)
  A=150, B=80, C=20

v2:
  key=(date, categoryId)
  CATEGORY_1=230, CATEGORY_2=20
~~~

Các con số này chỉ minh họa phép gộp A+B/C theo giả định mapping cố định. Không được cho hai keyspaces xuất hiện đồng thời như thể chúng là cùng một bảng facts. Phải có namespace/schema version hoặc dataset ID riêng, rồi công bố materialized view mới qua manifest.

### Compatibility với consumer

| Thay đổi | Nguy cơ | Lựa chọn |
| --- | --- | --- |
| Thêm trường optional | Reader cũ bỏ qua hoặc bị parse fail | Schema compatibility test |
| Xóa/đổi tên field bắt buộc | Reader cũ hỏng | Versioned endpoint/table hoặc dual read |
| Đổi đơn vị USD sang cents | Tất cả giá trị khác hệ số 100 | Đổi field/type và semantic version |
| Đổi key product→category | Consumer dùng key cũ không tìm ra dữ liệu | Migration adapter hoặc dataset mới |
| Đổi timezone/cutoff | Một event đổi ngày/window | Rebuild toàn affected range |
| Đổi NULL semantics | COUNT/SUM khác | Golden dataset và quality gate |
| Đổi metric thành estimate | Các phép so chính xác không còn đúng | Nêu tolerance/algorithm version |

**Schema-compatible không đồng nghĩa semantic-compatible.** Hai bản cùng field totalAmount có thể tính theo hai quy tắc khác nhau. Do vậy luôn pin cả data schema và **business metric definition**.

### Dual-publish khi chuyển người dùng dần

Có thể xuất song song **hai dataset namespaces độc lập** (ví dụ daily-revenue-v1 và daily-revenue-v2) để consumers chuyển dần. Đây không phải công bố hai revisions của cùng metric rồi SUM chung.

Cần:

1. Định nghĩa rõ endpoint/dataset và phạm vi của từng bản.
2. Bảo đảm mỗi consumer chọn một semantic version nhất quán.
3. Ghi số consumer đã chuyển, test compatibility và cutoff.
4. Ngừng hỗ trợ bản cũ theo kế hoạch retention/migration.
5. Không xóa bản cũ khi còn consumers cần hoặc rollback chưa hết hạn.

## 11. Streaming: Provisional, final và correction lịch sử

Streaming aggregate thường công bố **nhiều revisions của cùng cửa sổ**:

~~~text
windowKey = (2026-11-28T09:00Z, 5m, productId=B)

rev1 PROVISIONAL sum=50.00 count=1
rev2 CORRECTION  sum=80.00 count=2
rev3 FINAL       sum=80.00 count=2
~~~

Đây là ba phiên bản trạng thái của **một** key, không phải ba giao dịch để cộng thành 210.

### Algorithm migration trên streaming window

Giả sử rev3 FINAL tính theo v1 và có TEST payment 30.00. Sau khi thay thuật toán sang v2, backfill window trên cùng source snapshot cho B=50.00.

Cần phân biệt:

- **Cập nhật do late event trong cùng thuật toán:** Tăng/giảm sum theo event-time allowed lateness và revision contract.
- **Cập nhật do đổi thuật toán:** Recompute theo v2, tạo algorithmVersion mới và output revision/correction có lineage.
- **Thay input do correction nghiệp vụ:** Có source event update/delete đã được phê duyệt, cần retraction hoặc rebuild.
- **Thay reference snapshot:** JOIN/lookup mới làm fact chuyển nhóm; có thể phải sửa nhiều keys.

Không nên “mở lại” mọi window đã final chỉ vì deploy code mới nếu không có migration plan và state lineage. Một streaming engine có thể cần backfill riêng rồi chuyển serving view sang revision mới.

### Watermark không phải bằng chứng chính xác vĩnh viễn

Window finality nghĩa là “đóng theo chính sách hiện hành”, không nhất thiết không thể có backfill/correction nhiều ngày sau. Nếu một sự kiện trễ không được cộng vào v1 vì nằm ngoài allowed lateness, khi chuyển v2 cũng phải quyết định **có bao gồm sự kiện ấy không**.

Hai lần tính muốn đối chiếu cùng input phải pin:

- Input event IDs và source offsets/range.
- EventTime/window spec và timezone.
- Watermark trace/cutoff nếu accepted set phụ thuộc nó.
- Allowed lateness, dedup horizon và late side decisions.
- Rule/algorithm/reference versions.

Không so batch full reprocess trên mọi event với streaming final đã cố ý loại events quá hạn rồi gọi chênh lệch là “lỗi migration” nếu input scope khác.

### Changelog và thứ tự update

Khi sink nhận rev4 trước rev3 do mạng, không được để rev3 ghi đè rev4. Có thể dùng (windowKey, algorithmVersion, revision, writerEpoch) và một thứ tự được định nghĩa để chỉ chấp nhận output hợp lệ.

**AlgorithmVersion v2 không nên được so sánh bằng thứ tự chữ cái tùy tiện với v1.** Phải có migration plan, publication generation hoặc metadata cho biết version nào có quyền trở thành active trong scope ấy.

## 12. Batch rerun, incremental backfill và phạm vi thay thế

Một batch report ngày 28/11 có thể được chia theo product, tenant hoặc source chunk. Khi chạy lại, không nhất thiết phải tính lại mọi ngày, nhưng cần biết **phạm vi output bị ảnh hưởng**.

### Các chiến lược phổ biến

| Tình huống | Phạm vi recompute | Ranh giới publication |
| --- | --- | --- |
| Retry cùng chunk bị timeout | Chunk đó, trên cùng input/rule | Giữ staging idempotent; không publish partial |
| Backfill một ngày | Ngày bị ảnh hưởng | Replace toàn ngày nếu report cần nhất quán |
| Sửa product dimension một nhóm | Những ngày/nhóm có fact phụ thuộc | Rebuild affected scopes và các key bị rút |
| Thay filter v1→v2 | Tất cả dates/scope bị chi phối bởi filter | Versioned migration/canary rồi publish |
| Thay business timezone | Các window gần biên ngày/timezone | Repartition theo ngày mới; kiểm chứng source coverage |
| Thay dedup identity | Có thể toàn lịch sử trong replay horizon | Rebuild canonical facts; không chỉ trừ chênh cục bộ |
| Thay tỷ giá | Những facts sử dụng rate version cũ | Pin reference version rồi recompute |

### Chunk đã commit không đồng nghĩa toàn dataset đã publish

Giả sử có bốn chunks:

| Chunk | Trạng thái R102 | Có thể làm gì? |
| --- | --- | --- |
| C0 | STAGED_VALID | Reuse nếu cùng snapshot/rule/checksum |
| C1 | FAILED | Retry theo logical chunk key |
| C2 | STAGED_VALID | Reuse có validation |
| C3 | PENDING | Chưa đủ điều kiện |

Không công bố R102 như bản hoàn chỉnh khi C1 và C3 chưa xong. Nếu R101 vẫn hợp lệ theo chính sách phục vụ, giữ nó active cho đến khi job R102 vượt quality gate.

### Source cursor và output revision là hai tiến độ khác nhau

Một batch có thể đã đọc hết file nhưng chưa ghi staging; hoặc staging hoàn tất nhưng chưa publish. Tách:

1. Fetched/processed source ranges.
2. Durable validated chunk outputs.
3. Complete candidate manifest.
4. Published active generation.

**Không đánh dấu toàn bộ source range là đã công bố** chỉ vì cursor đã tới cuối. Khi phục hồi, metadata phải chỉ ra bước nào đã commit để không bỏ dữ liệu hoặc chạy lại tạo duplicate.

### Backfill cần bảo vệ phiên bản đang phục vụ

Một backfill R102 có thể kéo dài hàng giờ, trong lúc R101 vẫn phục vụ. Mỗi chunk staging của R102 nên nằm trong namespace riêng; khi hoàn tất, kiểm tra số lượng và chỉ kích hoạt sau quyết định publication.

Nếu backfill tính lại chỉ một ngày, cần biết data snapshot ngày ấy có liên quan tới các metric tích lũy tuần/tháng không. Có thể phải cập nhật thêm những scopes dẫn xuất theo dependency graph hoặc đánh dấu chúng stale chờ rebuild.

## 13. JOIN/reference snapshot đổi: Kết quả cũ cần sửa ở cả nhóm đi và nhóm đến

Thuật toán có thể không đổi, nhưng bảng tham chiếu dùng để enrichment/JOIN đã đổi. Cùng payment E100 có thể chuyển category từ A sang B do reference correction, khiến hai nhóm cùng bị ảnh hưởng.

Ví dụ:

~~~text
Fact: E100 amount=40.00 USD, product=SKU-7
R101 reference snapshot C17:
  SKU-7 -> CATEGORY_A
R102 reference snapshot C18:
  SKU-7 -> CATEGORY_B
~~~

Khi làm materialized daily revenue theo category, cần:

- Rút 40.00 khỏi CATEGORY_A.
- Thêm 40.00 vào CATEGORY_B.
- Ghi referenceVersion mới cho cả hai nhóm.
- Kiểm tra tổng toàn currency/ngày vẫn như cũ nếu chỉ đổi category.
- Ghi lineage từ E100 và source reference correction.

**Chỉ upsert CATEGORY_B mà không rút khỏi CATEGORY_A sẽ nhân đôi tác động ở báo cáo.**

### Snapshot của reference và thời gian hiệu lực

Một temporal/as-of JOIN có thể dùng:

\[
\mathrm{match}(product,t)=
\{d\mid d.product=product,\ d.validFrom\leq t<d.validTo\}.
\]

Cần xác định liệu dùng dimension theo **event time**, theo ngày công bố hay theo phiên bản snapshot của catalog. Một transaction/source snapshot không kiểm soát reference có thể cho hai kết quả khác nhau giữa các worker chỉ vì chúng gọi API vào hai thời điểm.

Với dimension có valid-time intervals overlapping, một fact có thể JOIN thành hai rows. Không được gọi số mới là “đúng thuật toán mới” trước khi đối soát cardinality; có thể là lỗi dữ liệu tham chiếu.

### Materialized view phụ thuộc nhau

~~~mermaid
flowchart TD
    F["Canonical payment facts"] --> D["Daily revenue by product"]
    F --> C["Revenue by category"]
    D --> W["Weekly revenue"]
    C --> H["Category dashboard"]
    W --> M["Monthly report"]
~~~

Nếu daily revenue được sửa theo v2 nhưng weekly report vẫn lấy v1, giao diện nhiều cấp có thể tự mâu thuẫn. Một publication plan cần nêu:

- Derived datasets nào được rebuild.
- Có cho phép reader nhìn thấy version khác nhau giữa dashboard và report không?
- Cần atomic activation theo một **release manifest** chứa nhiều datasets hay chấp nhận eventual consistency có nhãn STALE?
- Có giới hạn thời gian để các downstream materialized views bắt kịp?
- Consumer nào cần read-after-publish hay chỉ cần eventual convergence?

Với báo cáo tài chính liên kết nhiều bảng, có thể cần **release boundary chung**; không suy rằng CAS riêng từng bảng đủ cho toàn bộ trang báo cáo.

## 14. Công bố phân tán: Giữ một thế hệ duy nhất khi nhiều worker cạnh tranh

Trong hệ nhiều worker, một job có thể mất heartbeat và được chạy lại bởi một attempt mới. Worker cũ vẫn có thể hoàn thành staging hoặc gửi publish request sau đó.

~~~mermaid
sequenceDiagram
    participant A as Worker A (old attempt)
    participant B as Worker B (new attempt)
    participant C as Publication coordinator
    participant S as Revision storage
    participant R as Reader
    A->>S: Stage candidate R102
    A--xC: Heartbeat timeout
    C->>B: Assign new attempt, epoch=13
    B->>S: Stage validated R103
    B->>C: Publish R103 expected generation=1
    C->>C: Check epoch, validation, CAS
    C->>R: Active generation=2, R103
    A->>C: Late publish R102 expected generation=1
    C-->>A: Reject stale generation/epoch
    R->>S: Read only R103 manifest
~~~

Hai bảo vệ bổ trợ nhau:

- **Generation CAS:** Nếu active đã thay đổi, một writer với expectedGeneration cũ không được ghi đè.
- **Lease/epoch/fencing:** Chỉ owner hiện hành có quyền xuất bản, kể cả khi writer cũ kịp gọi trước khi một pointer khác được commit.

Nếu chỉ dùng CAS mà không có quy tắc owner, một writer cũ có thể thắng CAS trước khi worker mới kịp công bố, dù coordinator đã hủy nó. Vì vậy publication coordinator phải xét **job validity/lease và validation**, không chỉ expectedGeneration.

### Manifest per-shard và barrier trước commit

Một revision R102 tính bởi ba shard:

~~~text
R102:
  shard-A -> immutable data + checksum PASS
  shard-B -> immutable data + checksum PASS
  shard-C -> FAILED or missing
~~~

Khi shard C thiếu, không được publish R102 dưới tên “FULL” cho toàn dataset. Nếu business cho phép PARTIAL, phải dùng một scope/quality label khác và báo coverage; không tự thay bản full R101 bằng bản partial mà reader không biết.

Barrier công bố kiểm tra:

1. Danh sách required shardIds từ task plan đã pin.
2. Đúng một output hợp lệ cho mỗi logical shard, bất kể attempts.
3. Tổng số raw/accepted/filter/replay và sum theo invariants.
4. Output schema, checksum, encryption/accessibility và manifest.
5. Version và reference snapshot đồng nhất giữa shards.
6. Không còn pending retry/quarantine có thể thay đổi dữ liệu theo strict contract.
7. Thao tác publication vẫn thuộc epoch/generation được cho phép.

### File store và orphan staging

Worker cũ có thể ghi tệp staging sau khi bị fence. Không được để reader khám phá tệp đó qua directory listing rồi tự ghép. Reader cần lấy **danh sách chính thức từ manifest của active revision**, không list mọi file có cùng prefix.

Orphan staging có thể được dọn sau retention và khi chắc chắn không còn reader/recovery tham chiếu. Xóa theo wildcard ngay khi hủy có thể xóa nhầm output của attempt đang hợp lệ nếu key chưa tách runId/attemptId.

## 15. Các khoảng lỗi khi ghi bản mới và đổi active pointer

Một publication flow có nhiều khoảng giữa thao tác, mỗi khoảng cần chiến lược phục hồi.

| Điểm thất bại | Trạng thái có thể còn lại | Cách khôi phục |
| --- | --- | --- |
| Trước khi ghi staging | R101 vẫn active | Tính lại R102 từ S42 |
| Trong khi ghi một shard | Staging không đầy đủ | Retry shard idempotent; không publish |
| Sau ghi staging, trước validation | Candidate tồn tại nhưng chưa PASS | Chạy validation từ manifest; không expose |
| Sau validation, trước pointer CAS | R102 VALIDATED, R101 active | Kiểm tra generation/lease rồi thử publish |
| Sau CAS thành công, trước ACK | R102 có thể đã active | Đọc pointer để biết outcome; không publish mù |
| Sau CAS, trước notify/cache invalidation | Reader/caches có thể còn R101 | Retry notification idempotent, monitor convergence |
| Sau R102 active, trước cleanup R101 | Cả hai revisions tồn tại | Điều này **hợp lệ**; retain history |
| Trong lúc rollback | Cần quyết định publication mới | CAS với generation mới, không ghi đè lịch sử |
| Worker cũ tiếp tục stage/publish | Có candidate của stale attempt | Fencing, không cho active |
| Manifest R102 có file mất/không đọc được | R102 có nguy cơ không phục vụ được | Ngăn publish trước; nếu đã publish, incident + rollback có kiểm soát |

### CAS thành công nhưng client không nhận ACK

Giả sử coordinator gửi CAS từ generation 1/R101 sang generation 2/R102. DB đã commit nhưng kết nối rớt trước ACK.

Không được lập tức chạy CAS generation 2 sang generation 3 như thể thất bại cũ không xảy ra. Phải đọc pointer authoritative:

- Nếu active=R102, generation=2 và metadata đúng, coi publication đã thành công.
- Nếu vẫn R101/generation=1, có thể retry CAS theo policy.
- Nếu active=R103 của một job khác, phải báo conflict/obsolete candidate, không ghi đè.
- Nếu metadata store không sẵn sàng, giữ UNKNOWN_OUTCOME và điều tra hoặc retry idempotent với operationId.

**Timeout không đồng nghĩa commit chưa xảy ra.** Đây là nguyên tắc giống khi ghi payment sink, nhưng áp vào publication decision.

### Không dùng “best effort replace” cho nhiều file

Một job có thể upload 50/100 data parts xong rồi worker chết. Việc đưa prefix đó thành active sẽ để reader thiếu 50 phần. Publication phải chờ **completeness evidence**: required shard list, data part checksums, row counts và manifest validation.

### Phục hồi sau crash không được nhân hiệu ứng

Mỗi publish attempt có thể mang:

~~~text
publicationOperationId
datasetScope
sourceRevision
targetRevision
expectedGeneration
writerEpoch
validationRecordId
runId
attemptId
~~~

Khi retry, giữ **operation ID và target revision** ổn định nếu đó vẫn là cùng quyết định logic. Không sinh một revision hoàn toàn mới sau mỗi timeout nếu không có kế hoạch lineage; điều đó tăng history và khiến consumer khó hiểu đâu là bản được chấp thuận.

## 16. Rollback: Kích hoạt lại bản cũ khác hoàn tác tất cả side effects

Một rollback thường là một **quyết định serving mới** trỏ lại revision đã từng được công bố:

~~~text
R101 v1 -> generation 1
R102 v2 -> generation 2
rollback R101 -> generation 3 (active R101, keep R102 history)
~~~

Điều này chỉ đảo việc **chọn output phục vụ**, không tự hoàn tác:

- Các emails/notifications đã gửi khi R102 active.
- Một batch export đã được tải hoặc gửi qua FTP.
- Một báo cáo in giấy đã dùng số v2.
- Downstream database đã materialize delta mà không hỗ trợ quay lui.
- Một API consumer đã dùng R102 để ra quyết định nghiệp vụ.

Cần đánh giá **reversibility của từng sink** và quy trình correction/bù trừ riêng cho tác động đã ra ngoài.

### Điều kiện rollback an toàn

1. R101 còn khả dụng, manifest/data và checksum hợp lệ.
2. Schema của R101 còn được consumers hiện tại hỗ trợ.
3. Có người/quy trình được quyền xác nhận việc quay về metric v1.
4. CAS trên current generation để chặn writer chạy muộn.
5. Audit log lưu reason, actor, thời điểm, lineage và bản before/after.
6. Không tái sử dụng generation cũ.
7. Đánh dấu các exports/downstream artifacts phụ thuộc R102 có thể cần correction.
8. Theo dõi cache invalidation và read consistency.
9. Đối soát after rollback (giá trị kỳ vọng của bản đang active).
10. Có kế hoạch đưa bản sửa mới trở lại production nếu rollback chỉ là tạm thời.

### Rollback algorithm có thể không còn tương thích với data mới

Nếu v2 tạo thêm field bắt buộc hoặc đổi keyspace, reader đã nâng cấp có thể không hiểu v1. Khi đó rollback pointer sang R101 không đủ; có thể cần adapter/schema compatibility hoặc tạo **R104 hotfix** trên giao diện mới nhưng với business logic đã được duyệt.

**Không luôn có “nút rollback trong một giây”.** Nên tập dượt kịch bản thật trước khi phụ thuộc nó để bảo vệ SLA.

### Giữ lịch sử chứ không phá chứng cứ

Không overwrite byte của R102 bằng R101 sau rollback. Cần giữ audit để giải thích vì sao báo cáo từng hiển thị 220.00 rồi quay về 250.00. Một bản revision bị supersede vẫn có thể cần cho kiểm toán, so sánh và sửa các consumers đã xử lý nó.

## 17. Metrics, audit và quan sát quá trình thay kết quả

Khi một revision mới được tạo, không chỉ cần biết job có báo SUCCESS hay không. Cần biết nó đã **tính xong**, **qua kiểm chứng**, **được publish**, **consumer đã bắt kịp**, hay **bị rollback**.

| Metric/trường | Đo gì? | Lưu ý |
| --- | --- | --- |
| output_candidate_created_total | Số candidate revisions được tạo | Không phải số revisions đang phục vụ |
| output_candidate_validation_failures_total | Số bản không qua quality gate | Nhóm reasonCode có giới hạn |
| output_revision_published_total | Số lần active thay đổi thành công | Retry CAS không được tính như publish mới |
| output_revision_superseded_total | Bản bị thay active | Không tự xóa ngay history |
| output_rollback_total | Số quyết định quay về nội dung bản cũ | Ghi người duyệt và phạm vi |
| active_publication_generation | Generation của scope hiện hành | Giúp phát hiện stale writer |
| publication_cas_conflicts_total | Lần CAS không đạt expected state | Cần phân biệt concurrent update hợp lệ |
| publication_unknown_outcome_total | ACK mất, chưa xác định commit | Theo dõi reconciliation |
| candidate_incomplete_shards | Số required shards chưa có output | Chặn publish full |
| candidate_row_count / key_count | Số rows và groups của candidate | So với manifest và baseline |
| candidate_input_coverage | Phạm vi nguồn đã đối soát | Không gọi 90% là 100% |
| old_vs_new_sum_delta | Chênh metric giữa revisions | Theo scope/currency, không trộn tiền |
| old_vs_new_count_delta | Chênh số logical events | Giải thích filter/duplicate |
| removed_output_keys_total | Số khóa có ở old nhưng thiếu ở new | Cảnh báo missing tombstone |
| added_output_keys_total | Số khóa mới | Có thể do grouping/join thay đổi |
| manifest_checksum_mismatch_total | Lỗi đọc/đối soát data parts | Không publish |
| publish_latency_seconds | Thời gian từ validated đến active | Không đồng nghĩa consumer đã nhìn thấy |
| consumer_convergence_lag_seconds | Thời gian tới khi consumer/caches theo kịp | Nếu kiến trúc đo được |
| stale_snapshot_reads_total | Truy vấn vẫn dùng revision cũ theo chính sách | Không mặc nhiên sai nếu reader đã pin |
| orphan_staging_bytes | Dung lượng candidate thất bại hoặc bỏ dở | Cleanup không ảnh hưởng active |
| revision_retention_age_days | Thời gian giữ history | Hỗ trợ rollback và audit |
| idempotent_publish_retries_total | Attempts được nhận diện đã hoàn tất | Không tạo publication effect mới |

### Audit record tối thiểu

~~~text
publicationOperationId
datasetScope
inputSnapshotId
sourceRange/cutoff
algorithmVersion
normalizationVersion
referenceVersion
schemaVersion
oldActiveRevision
newActiveRevision
oldGeneration
newGeneration
validationRecordId
manifestFingerprint
businessDeltaSummary
actor / approvalReference
publishReason: ALGORITHM_CHANGE
publishOutcome: COMMITTED | REJECTED | UNKNOWN
publishedAt
rollbackOfPublicationId (optional)
~~~

Không dùng full payment payload hoặc customer identity làm nhãn metrics. Khi cần trace từng event gây chênh lệch, ghi lineage/audit riêng có phân quyền và retention.

### Nhận diện chênh lệch bất thường

Trong fixture, v1→v2 làm:

\[
\mathrm{sumDelta}=-30,\quad
\mathrm{countDelta}=-1,\quad
\mathrm{removedKeys}=0.
\]

Cả ba groups A/B/C vẫn tồn tại. Nếu một migration thực tế dự kiến loại đúng kênh TEST nhưng báo tổng tăng 4.000%, đó là một tín hiệu cần dừng publish và điều tra, không chỉ ghi "validation PASS" vì schema parse được.

Nếu điều kiện nghiệp vụ thay đổi đáng kể, delta lớn có thể là hợp lệ; cần so với **dự kiến của policy và tập sự kiện gây delta**, không dùng một ngưỡng phần trăm duy nhất cho mọi thuật toán.

## 18. Bộ kiểm thử: Một bản cũ, một bản mới, không trộn và không tính lặp

Một hệ thống chỉ test compute() trả đúng 220.00 là chưa đủ. Cần test các trường hợp reader, version, staging, CAS, rollback và failure giữa các bước.

### 18.1. Golden fixture và bất biến

Với 9 raw messages của snapshot S42:

\[
N_{\mathrm{raw}}=N_{\mathrm{unique}}+N_{\mathrm{replay}}
=7+2=9.
\]

V1:

\[
T_{v1}=150+80+20=250.00\ \mathrm{USD},
\quad C_{v1}=6.
\]

V2:

\[
T_{v2}=150+50+20=220.00\ \mathrm{USD},
\quad C_{v2}=5.
\]

Diff:

\[
T_{v2}-T_{v1}=-30.00,\quad C_{v2}-C_{v1}=-1.
\]

Với trường hợp này, mọi chênh lệch được giải thích bởi đúng **E04=30.00 USD ở TEST**. Nếu E04 được xử lý hai lần do replay, diff có thể sai; cần dedup trước khi tính cả hai thuật toán.

### 18.2. Ma trận kiểm thử chức năng

| Tình huống | Điều kiện / thao tác | Kết quả kỳ vọng |
| --- | --- | --- |
| Compute v1 | S42, v1 | A=150,B=80,C=20, total=250 |
| Compute v2 | S42, v2 | A=150,B=50,C=20, total=220 |
| Recompute v1 | Cùng source/rule | Canonical result bằng R101 |
| Rerun cùng revision ID | Cùng payload | Idempotent staging |
| Trùng revision ID nhưng khác payload | R101 bị tái sử dụng sai | Conflict, không overwrite |
| Raw duplicate event | E03/E06 xuất hiện hai lần | Chỉ một business effect mỗi eventId |
| EventId conflict | E03=50 và E03=60 | Dừng/route conflict theo policy |
| v1/v2 cùng key | Nhóm B thay đổi | Delta -30, count -1 |
| Key chỉ có ở old | Nhóm bị loại hoàn toàn | Tombstone hoặc snapshot replacement |
| Key chỉ có ở new | Nhóm được thêm | Upsert mới đúng scope |
| Currency khác | Có EUR trong cùng nguồn | Không SUM chung USD |
| Algorithm version thiếu | Không rõ filter | Không publish |
| Reference version khác | C17 vs C18 | Nhận diện dependency change |
| Shard C chưa xong | Required partition missing | R102 không được publish FULL |
| Staging file thiếu | Manifest trỏ tới file không có | Validation FAIL |
| Checksum sai | Data part bị lỗi | Không đổi active |
| R102 validate FAIL | R101 đang active | Giữ R101 |
| R102 validate PASS | Expected gen=1 | CAS đưa active sang R102/gen2 |
| Stale writer | expected gen=1 sau gen2 | Reject |
| Publish R102 lần nữa | Đã active, same op | No-op/idempotent theo contract |
| CAS ACK mất | Pointer đã là R102 | Đọc lại authoritative state, không publish mù |
| Hai jobs cùng scope | R102 vs R103 cùng đua | Một commit hợp lệ theo policy |
| Reader đang đọc R101 | Pointer đổi sang R102 giữa truy vấn | Reader hoàn tất cùng R101 hoặc restart toàn bộ |
| Reader mới | Sau activation | Chọn R102 và manifest đầy đủ |
| Cache chưa hội tụ | Consumer còn R101 | Theo dõi lag/label; không trộn trong một query |
| Rollback có phê duyệt | Gen2/R102 → R101 | Gen3/R101, giữ history |
| Rollback không tương thích schema | Reader chỉ hiểu v2 | Dừng/adapter/hotfix, không quay con trỏ mù |
| Keyspace thay đổi | product→category | Không để hai grains bị SUM chung |
| Late window correction | rev3 FINAL, backfill v2 | Revision/correction có lineage |
| Output update tới sai thứ tự | rev4 tới trước rev3 | Không ghi đè bằng rev3 |
| Crash khi stage | Chưa đủ data parts | Active R101 không đổi |
| Crash sau CAS trước ACK | Outcome mơ hồ | Reconcile, không tăng generation sai |
| Worker cũ gửi publish sau revoke | Stale epoch | Reject |
| Retry job đã commit | Same publicationOpId | Không có hai effects |
| History cleanup | Reader còn pin R101 | Không xóa R101 trước retention |
| Multi-dataset release | Daily và weekly không cùng version | Ghi STALE hoặc atomic release boundary |
| Incremental backfill | Chỉ một ngày bị sửa | Recompute đúng affected scopes, không bỏ monthly dependency |

### 18.3. Fault injection theo thứ tự thời gian

1. **Trước khi staging:** Job lỗi ở normalize hoặc parse; R101 vẫn active.
2. **Sau một data part:** Crash khi đã ghi một trong ba shards; manifest R102 không được VALIDATED.
3. **Sau mọi data parts, trước manifest:** Có orphan files nhưng reader không được tự list để sử dụng.
4. **Sau manifest, trước validation:** Candidate tồn tại, chưa được phép active.
5. **Sau validation, trước CAS:** Cơ hội cho job khác publish; CAS cần kiểm tra expected generation/epoch.
6. **CAS thành công rồi mất ACK:** Worker đọc pointer, nhận diện đã commit.
7. **Sau CAS, trước cache notification:** Data đúng ở authoritative store nhưng consumer có thể stale; cần theo dõi convergence.
8. **Reader đang đọc khi pointer đổi:** Không được lấy A từ R101 và B từ R102.
9. **Stale worker hoàn thành muộn:** Không được ghi đè revision mới.
10. **Rollback khi một export đã gửi:** Serving view quay lại nhưng export cũ không tự mất.
11. **Dọn staging khi retry đồng thời:** Không xóa nhầm data parts của run hợp lệ.
12. **Phát lại source records:** Không nhân payment hoặc aggregate khi cùng eventId được tính lại.

### 18.4. Kiểm thử tính xác định giữa các topologies

Cùng S42/v2, chia event theo 1, 2, 3, 5 partitions; đảo thứ tự nhận và thứ tự merge partials. Dùng **BigDecimal chính xác**, dedup theo eventId và merge (sum,count). Kết quả canonical phải luôn có 5 events và tổng 220.00 USD.

Nếu dùng double, thứ tự gộp có thể thay đổi bit kết quả. Cần nêu tolerance hoặc deterministic reduction strategy, đặc biệt với báo cáo yêu cầu khớp từng cent.

### 18.5. Không chỉ so tổng toàn cục

Hai reports có thể có cùng total 220.00 nhưng phân nhóm sai: A bị tăng 10, B bị giảm 10. Vì vậy so:

- Raw count, distinct eventIds, replay/conflict count.
- Accepted/filter/quarantine/deferred counts.
- Tập keys old/new và nhóm bị delete.
- Sum/count theo **từng** day/product/currency.
- Grand total, group total và schema/units.
- InputSnapshot, ruleVersion, referenceVersion, outputRevision.
- Publication pointer/generation và consumer read path.

Một quality gate chỉ kiểm tra tổng tiền có thể không phát hiện JOIN gây dịch chuyển tiền giữa các nhóm hoặc nhóm cũ còn nằm trong sink.

## 19. Bài thực hành từ rerun tới triển khai publication

### Bài 1 — Rerun cùng thuật toán

Chạy Java 17 demo trên S42/v1 hai lần, giữ cùng snapshot và normalized facts. So ReportRevision và kiểm tra stage cùng R101 không nhân số dòng.

**Đạt khi:** Kết quả canonical vẫn 250.00 USD; không gọi run thứ hai là payment mới hoặc append thêm 250 USD.

### Bài 2 — Chuyển thuật toán v1 sang v2

Dùng fixture, tính per-product sum/count, diff và giải thích E04=30.00. Thiết kế một trang release note cho consumer về metric definition.

**Đạt khi:** v1 250, v2 220; B giảm 30; không phát một payment âm giả.

### Bài 3 — Thêm nhóm bị xóa hoàn toàn

Chuyển E05 là giao dịch TEST duy nhất của product C; với v2, nhóm C không còn hợp lệ. Thiết kế tombstone hoặc full snapshot replacement để C không sót lại trong view active.

**Đạt khi:** Không chỉ upsert A/B rồi để lại C cũ; reader nhìn đúng keyset v2.

### Bài 4 — Đổi grain từ product sang category

Dùng reference snapshot C17, gom A+B thành CATEGORY_1 và C thành CATEGORY_2. Lập manifest schema v3, versioned endpoint hoặc adapter.

**Đạt khi:** Không SUM kết quả theo product lẫn theo category như cùng grain; có test tương thích consumer.

### Bài 5 — Hai workers tranh publish

Worker A stage R102, mất lease; worker B stage R103 và trở thành owner mới. Cho A publish muộn với generation cũ.

**Đạt khi:** R103 không bị ghi đè; guard gồm CAS, lease/epoch và validation trạng thái job.

### Bài 6 — Crash sau CAS trước ACK

Giả lập pointer đã active R102 nhưng coordinator không nhận xác nhận. Viết thuật toán reconciliation bằng đọc pointer authoritative và publicationOperationId.

**Đạt khi:** Không tạo generation/thay đổi dữ liệu thêm một lần nếu commit đã thành công.

### Bài 7 — Batch backfill bị thiếu một shard

R102 có ba shards A/B/C, trong đó C lỗi. Thiết kế staging manifest và quality gate để R101 tiếp tục active.

**Đạt khi:** Không publish partial như FULL và có retry plan theo chunk identity.

### Bài 8 — Streaming window và algorithm correction

Window B đã FINAL=80.00 theo v1. Sau migration v2, B=50.00. Thiết kế correction/upsert hoặc snapshot replacement với revision + cutoff + ruleVersion.

**Đạt khi:** Không SUM 80 và 50; không nhầm delta -30 với giao dịch payment.

### Bài 9 — Quay lại phiên bản cũ

Sau khi R102 active ở generation 2, mô phỏng rollback sang R101 rồi re-activate R102 như Java demo. Mô tả tác động đến cache và một export đã được gửi khi R102 active.

**Đạt khi:** Generation tăng 1→2→3→4; nội dung revisions bất biến; hiểu rằng export bên ngoài cần correction riêng.

### Bài 10 — Thiết kế runbook migration production

Lập kế hoạch cho một lần đổi rule ảnh hưởng 365 ngày báo cáo: xác định data snapshots, affected scopes, staging capacity, validation, canary/dual-publish, atomic activation, monitors, rollback và retention.

**Đạt khi:** Không trộn version theo ngày/tenant ngoài phạm vi được cho phép; có quy trình rõ khi consumer chưa tương thích và khi job thất bại giữa các bước.

## 20. Checklist xử lý kết quả cũ khi chạy lại hoặc thay đổi thuật toán

- [ ] Phân biệt run/attempt, algorithm version, output revision và publication generation.
- [ ] Xác định dataset scope và grain để biết bản nào thay thế bản nào.
- [ ] Pin input snapshot/source cutoff và reference data version khi recompute.
- [ ] Pin schema, normalization, dedup, currency, rounding, timezone và window rules.
- [ ] Rerun cùng scope/rule phải đối chiếu canonical result trước khi republish.
- [ ] Cùng output revision ID nhưng payload khác phải báo conflict.
- [ ] Không cộng kết quả của nhiều revisions như những payment events độc lập.
- [ ] Chọn rõ full snapshot replacement, keyed upsert, delta hay changelog.
- [ ] Với delta, có operationId và expected from/to revision để áp đúng một lần.
- [ ] Với keyed upsert, xử lý tombstone cho keys biến mất ở version mới.
- [ ] Khi đổi grain/keyspace, có schema/endpoint migration cho consumer.
- [ ] Không xóa kết quả cũ trước khi candidate mới có manifest đầy đủ và validation PASS.
- [ ] Ghi staging vào namespace riêng theo run/revision/attempt khi cần.
- [ ] Manifest liệt kê đủ required shards, data parts, row counts và checksums.
- [ ] Chỉ kích hoạt revision sau khi mọi required shard/side decision đạt tiêu chí.
- [ ] Công bố bằng CAS/transaction phù hợp, nêu rõ atomic scope.
- [ ] Reader pin một active revision và chỉ đọc manifest của revision đó.
- [ ] Ghi publication generation tăng đơn điệu, kể cả khi rollback nội dung về bản cũ.
- [ ] Có lease/epoch/fencing để worker cũ không late-publish.
- [ ] Kiểm tra current state khi CAS mất ACK, không tạo publication mới mù.
- [ ] Không suy rằng pointer commit nghĩa mọi cache/consumer đã hội tụ.
- [ ] Theo dõi cache invalidation và consumer convergence lag.
- [ ] Giữ lịch sử revisions có lineage, validation record, actor/reason và timestamps.
- [ ] Không xóa data parts còn reader, rollback hoặc kiểm toán tham chiếu.
- [ ] Rollback phải kiểm tra schema compatibility và các side effects đã ra ngoài.
- [ ] Thay reference version có kế hoạch sửa cả nhóm cũ lẫn nhóm mới.
- [ ] Batch backfill phải xác định affected scopes và derived datasets phụ thuộc.
- [ ] Streaming correction phải phân biệt late event với algorithm/reference migration.
- [ ] Sink ghi output bằng idempotent key/revision, không nhân effect khi replay.
- [ ] Đối soát raw, unique, accepted/filter, groups, sums/counts và keysets.
- [ ] So canonical semantic values; nếu cần byte-for-byte, có canonical serialization.
- [ ] Test crash trước/sau staging, manifest, validation, CAS, ACK và rollback.
- [ ] Test stale worker, concurrency, partial shard, missing tombstone và mixed-revision read.
- [ ] Có runbook canary, dual-publish, approval, rollback, monitoring và retention.

**Điểm cốt lõi:** Kết quả của một lần chạy lại không được tự động **cộng thêm** vào dữ liệu đã công bố. Đổi thuật toán có thể tạo ra một phiên bản hợp lệ mới cho cùng facts; việc lựa chọn phiên bản nào là active phải là **một quyết định publication có scope, lineage, validation và tính nguyên tử rõ ràng**. Trong DATA_PROCESSING, kết hợp **immutable snapshots, staging, manifest, diff/tombstone, idempotent revisions, CAS/fencing, checkpoint, rollback và đối soát** giúp các pipeline batch, streaming và phân tán thay kết quả cũ một cách có kiểm soát, không mất dữ liệu, không nhân số liệu và có thể giải thích mọi thay đổi cho consumer.











