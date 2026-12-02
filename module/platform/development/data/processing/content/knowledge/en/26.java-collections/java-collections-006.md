# Quy tắc xử lý khóa trùng khi hợp nhất dữ liệu

> **Chương:** Collections trong Java  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Nhận diện va chạm khóa khi nạp, gộp và tổng hợp dữ liệu; chọn chính sách đúng giữa báo lỗi, dedup, giữ phiên bản mới, gộp trường, tích lũy hoặc ghi nhận xung đột; sử dụng Java 17 Map, Set, Collections và Stream API; bảo toàn tính xác định, dữ liệu nguồn và trạng thái khi chuyển từ batch một JVM sang streaming hoặc xử lý phân tán.

Một pipeline hợp nhất danh mục sản phẩm từ nhiều file, snapshot và nhánh xử lý. Hai dòng cùng có productId=SKU-A. Một dòng là giá sản phẩm phiên bản 1, dòng còn lại là giá phiên bản 2; một dòng thứ ba là bản phát lại của phiên bản 2. Nếu lập trình viên chỉ gọi Map.put(), giá trị nào đến cuối sẽ ghi đè giá trị trước. Kết quả có thể phụ thuộc thứ tự đọc file, lịch chạy thread hoặc thời điểm nhận gói tin.

Ngược lại, nếu hai dòng cùng productId là **hai giao dịch thanh toán độc lập**, ghi đè sẽ làm mất doanh thu. Phải phân biệt **khóa định danh thực thể**, **khóa định danh phiên bản/sự kiện** và **khóa nhóm tổng hợp** trước khi chọn cách xử lý trùng.

Câu hỏi chính không phải “Java có hàm nào tự xử lý khóa trùng?”, mà là: **Hai giá trị gặp cùng khóa có quan hệ nghiệp vụ gì, và kết quả đúng phải là gì khi đổi thứ tự hoặc chia việc trên nhiều worker?**

## 1. Khóa trùng là hiện tượng bình thường; chính sách hợp nhất mới là nghiệp vụ

Một Map ánh xạ mỗi khóa K tới **tối đa một giá trị V tại một thời điểm**. Khi nhiều dòng đầu vào tạo cùng K, cần lựa chọn một trong các hợp đồng:

- **Strict uniqueness:** Hai dòng cùng khóa là lỗi; báo xung đột thay vì ghi đè.
- **Exact replay:** Hai bản cùng identity và canonical payload giống hệt; chỉ một tác động nghiệp vụ.
- **Versioned update:** Cùng thực thể, phiên bản khác nhau; chọn sourceVersion mới hơn.
- **Source precedence:** Hai nguồn cung cấp cùng trường; chọn nguồn authoritative theo quy tắc đã phê duyệt.
- **Multi-value grouping:** Một khóa có nhiều bản ghi hợp lệ, cần List/Set hoặc cấu trúc con.
- **Aggregation:** Một khóa nhóm có nhiều contributions độc lập; tính sum/count/min/max bằng phép gộp phù hợp.
- **Tombstone:** Phiên bản mới xác nhận thực thể đã bị xóa; không hồi sinh vì bản cũ đến muộn.
- **Conflict:** Cùng khóa/phiên bản nhưng giá trị không tương thích; tách lỗi và điều tra.

Map.merge có thể biểu diễn nhiều quy tắc trên nhưng **không tự quyết định** quy tắc nào đúng với nghiệp vụ.

### Những loại khóa dễ bị nhầm

| Loại khóa | Ví dụ | Ý nghĩa | Cách dùng |
| --- | --- | --- | --- |
| Business entity key | productId=SKU-A | Một thực thể qua nhiều thời điểm | Versioned state, tombstone |
| Logical event key | (sourceId,eventId) | Một giao dịch/thay đổi logic | Dedup replay, conflict |
| Aggregate group key | (day,productId,currency) | Nhóm có nhiều giao dịch độc lập | Sum/count |
| Source position | (topic,partition,offset) | Vị trí nguồn để checkpoint/replay | Inbox, progress, không thay eventId |
| Versioned identity | (productId,sourceVersion) | Một thay đổi cụ thể | Kiểm tra canonical payload |
| Join key | order.customerId → customer.id | Liên hệ datasets | Kiểm tra cardinality |

**Không dùng productId để dedup payments:** Hai khoản mua cùng một sản phẩm thường là hai event hợp lệ; phải phân biệt bằng payment eventId rồi mới tổng hợp theo productId.

## 2. Va chạm khóa khác va chạm mã băm

Hai khóa được HashMap coi là cùng nhau khi equals() trả true, với hashCode() nhất quán. Hash collision chỉ là hai khóa khác nhau có hashCode giống nhau; HashMap vẫn phân biệt chúng bằng equals.

~~~java
Map<String, Integer> amounts = new HashMap<>();
amounts.put("FB", 1);
amounts.put("Ea", 2);

// "FB" và "Ea" có hashCode bằng nhau,
// nhưng không equals nhau.
System.out.println(amounts.size()); // 2
~~~

Trong pipeline, “khóa trùng” nên chỉ **cùng logical key sau canonicalization**, không phải cùng hash bucket.

### equals, hashCode và mutable key

- Record của Java thường tạo equals/hashCode từ các components; những components dùng làm key cần có semantics nhất quán.
- Nếu một object dùng làm HashMap key bị sửa trường tham gia equals/hashCode, lookup có thể không tìm lại được entry.
- Với TreeMap, Comparator định nghĩa khóa tương đương: compare(a,b)==0 có thể khiến hai khóa khác nhau theo equals bị coi là một key.
- Comparator chỉ so giá sản phẩm không thích hợp làm khóa product: hai SKU khác nhau có thể cùng giá.
- Nếu ID không phân biệt chữ hoa/thường theo nguồn, hãy normalize trước khi tạo key; không tự uppercase nếu nguồn coi SKU-A và sku-a là hai thực thể khác nhau.

Đổi thuật toán normalize ID có thể khiến nhiều khóa từng khác nhau thành một khóa. Đó là **migration dữ liệu và identity contract**, không chỉ thay một lời gọi String.

## 3. Những API Map có thể vô tình che xung đột

| API | Khi khóa đã có giá trị | Nguy cơ |
| --- | --- | --- |
| put(k,v) | Thay giá trị cũ bằng v | Last-arrival-wins |
| putAll(other) | Ghi từng entry của Map khác | Ghi đè không kiểm tra |
| putIfAbsent(k,v) | Giữ giá trị đang có nếu khác null | First-arrival-wins, che conflict |
| merge(k,v,fn) | Kết hợp old/new qua fn | Sai khi merge law không phù hợp |
| compute(k,fn) | Tính lại từ current value | fn trả null xóa entry |
| computeIfAbsent(k,fn) | Tạo value nếu chưa có value khác null | Không tự bảo vệ race ngoài Map |
| replace(k,v) | Chỉ thay key có sẵn | Không tự kiểm tra version |
| replace(k,expected,new) | Thay khi current khớp expected | CAS cục bộ không phải transaction liên hệ thống |
| Map.of / Map.ofEntries | Factory từ các cặp hằng | Duplicate key bị từ chối |

### put ghi đè thầm lặng

~~~java
Map<String, String> status = new HashMap<>();
status.put("ORDER-1", "CREATED");
status.put("ORDER-1", "PAID");
System.out.println(status.get("ORDER-1")); // PAID
~~~

Đảo thứ tự hai lời gọi sẽ trả CREATED. Nếu sự kiện bản cũ đến muộn, kết quả bị đảo ngược. Với event updates, cần **sourceSequence/version authoritative** hoặc state merge có quy tắc.

### putIfAbsent không đủ để phát hiện duplicate sai

~~~java
Map<String, BigDecimal> seen = new HashMap<>();
seen.putIfAbsent("E01", new BigDecimal("100.00"));
seen.putIfAbsent("E01", new BigDecimal("90.00"));
~~~

Kết quả vẫn là 100.00, nhưng dữ liệu có **cùng eventId khác amount** đã bị che giấu. Dedup an toàn phải so canonical payload của cùng logical identity; nếu khác, báo CONFLICT hoặc áp version-resolution policy.

### null có ngữ nghĩa đặc biệt

HashMap cho phép null key/value, nhưng Map.merge yêu cầu đối số value khác null. Nếu remapping function trả null, merge sẽ **xóa entry**. compute trả null cũng có thể xóa entry. putIfAbsent xem một khóa với value null như chưa có value.

Vì vậy không dùng null cho mọi trạng thái DELETED, MISSING, INVALID, NOT_YET_LOADED. Dùng enum/record/tombstone có version, đặc biệt khi một bản cũ có thể đến muộn.

## 4. Collectors.toMap bắt buộc có chính sách khi khóa trùng

~~~java
record Product(String id, int price) {}
List<Product> source = List.of(
    new Product("A", 100),
    new Product("A", 110)
);

// Lỗi Duplicate key: không có merge function.
Map<String, Integer> prices = source.stream()
    .collect(Collectors.toMap(
        Product::id,
        Product::price
    ));
~~~

Mặc định ném lỗi là hữu ích khi hợp đồng yêu cầu một dòng duy nhất cho mỗi key. Đừng sửa lỗi này bằng một merge function tùy ý mà không biết dữ liệu có phải update, replay hay payment contribution.

### Các chính sách có thể được mã hóa

~~~java
// Giữ bản gặp trước: phụ thuộc encounter order.
(a, b) -> a

// Giữ bản gặp sau: cũng phụ thuộc order.
(a, b) -> b

// Chọn max: chỉ đúng khi business thực sự muốn MAX.
(a, b) -> Math.max(a, b)

// Cộng contributions: chỉ đúng khi các phần tử độc lập.
(a, b) -> Math.addExact(a, b)

// Chỉ nhận replay có canonical payload giống nhau.
(a, b) -> {
    if (!a.equals(b)) {
        throw new IllegalStateException("Conflicting key");
    }
    return a;
}
~~~

Chọn max price có thể **sai** nếu lần cập nhật mới là giảm giá từ 100 xuống 80. Chọn min cũng không phải quy tắc chung. **Version + authority + conflict policy** mới quyết định bản hiện hành.

### Supplier của toMap thay đổi Map cụ thể

~~~java
Map<String, Long> rowCounts = source.stream()
    .collect(Collectors.toMap(
        Product::id,
        ignored -> 1L,
        Long::sum,
        TreeMap::new
    ));
~~~

Đây là số **rows theo productId**, không phải giá trị hiện hành. TreeMap tạo thứ tự khóa ổn định cho báo cáo; nó không giải quyết business conflict. Null valueMapper thường không hợp lệ với Collectors.toMap trong triển khai chuẩn; hãy định nghĩa cách lọc/phân loại null trước khi collect.

## 5. groupingBy khác toMap và không khử replay

Một product có nhiều order lines hợp lệ có thể cần List:

~~~java
record Line(
    String eventId, String product, BigDecimal amount
) {}

List<Line> lines = List.of(
    new Line("E01", "A", new BigDecimal("100.00")),
    new Line("E02", "A", new BigDecimal("40.00")),
    new Line("E03", "B", new BigDecimal("50.00"))
);

Map<String, List<Line>> byProduct = lines.stream()
    .collect(Collectors.groupingBy(Line::product));

Map<String, Long> counts = lines.stream()
    .collect(Collectors.groupingBy(
        Line::product, Collectors.counting()
    ));
~~~

Nếu E01 được đưa vào List thêm một lần do source redelivery, groupingBy/counting **vẫn đếm hai lần**. Trước aggregate nghiệp vụ, dedup theo logical eventId; không dùng productId làm event identity.

| Nhu cầu | Công cụ | Quy tắc còn phải xác định |
| --- | --- | --- |
| Một value authoritative mỗi key | toMap + merge function | Version, conflict, tombstone |
| Mọi values của một group | groupingBy(toList) | Retention và memory |
| Đếm deliveries | groupingBy(counting) | Khác unique event count |
| Giữ tập IDs | groupingBy(mapping(toSet)) | Canonical equals/hashCode |
| Tổng tiền theo group | toMap(sum) hoặc reducing | Event dedup, currency, precision |
| Nhiều versions cùng key | Map<Key,NavigableMap<Version,V>> | Conflict cùng version, TTL |

groupingBy(toList) có thể tiêu tốn bộ nhớ tuyến tính theo số records. Nếu chỉ cần sum/count, dùng state nhỏ sau khi đảm bảo mỗi logical event không bị tính lặp.

## 6. Viết hợp đồng merge trước khi chọn cấu trúc dữ liệu

Một hợp đồng nên xác định:

1. **Input grain:** Row là entity snapshot, change event, order line hay payment?
2. **Canonical key:** Trim/uppercase/collation/namespace như thế nào?
3. **Identity:** Unique là productId hay (productId,version)/(tenantId,eventId)?
4. **Replay:** Cùng identity/payload có thể lặp; cách đếm và lưu evidence?
5. **Conflict:** Cùng identity nhưng payload khác phải lỗi, quarantine hay resolve?
6. **Source authority:** Nếu hai nguồn cung cấp thông tin khác nhau, nguồn nào có quyền?
7. **Version ordering:** SourceSequence/version có authoritative không; có tie-break không?
8. **Tombstone:** Bản xóa có version; replay cũ có được tạo lại entity không?
9. **Merge algebra:** Associative/commutative/idempotent đối với những dữ liệu nào?
10. **Temporal scope:** Latest theo event time, source version hay processing time?
11. **Output:** Active view, audit versions, conflict side output và metrics nào?
12. **Recovery:** Cùng dữ liệu chạy lại/chia shard khác có cho cùng kết quả không?

Nguồn có thể cấp sourceVersion đáng tin. Đồng hồ của hai worker thì không: **bản đến sau không nhất thiết mới hơn**.

## 7. Fixture: Danh mục có replay, cập nhật và tombstone

Giả sử pipeline hợp nhất snapshot và changelog của một danh mục sản phẩm USD. Mỗi dòng có sku, version, source, priceUSD và deleted.

- **sku:** Khóa thực thể.
- **(sku,version):** Khóa của một lần cập nhật logic.
- **Cùng (sku,version), cùng canonical payload:** Bản phát lại hợp lệ.
- **Cùng (sku,version), payload khác:** Conflict; không dùng first-wins.
- **Version cao hơn:** Thay phiên bản cũ, kể cả khi **giá giảm** hoặc bản mới là tombstone.
- **Tombstone:** Ghi deleted=true, version cao; giá 0.00 trong fixture chỉ là quy ước, không phải sản phẩm đang bán giá 0.
- **Source:** ERP trong fixture; các quy tắc nguồn khác nhau sẽ được bàn thêm.

### 7.1. Dữ liệu đầu vào

| Row | sku (raw) | Version | Source | Price USD | Deleted | Ý nghĩa |
| ---: | --- | ---: | --- | ---: | --- | --- |
| 1 | sku-a | 1 | ERP | 100.00 | false | Bản A cũ |
| 2 | SKU-B | 1 | ERP | 50.00 | false | Bản B cũ |
| 3 | SKU-C | 1 | ERP | 20.00 | false | Bản C cũ |
| 4 | SKU-A | 1 | ERP | 100.00 | false | Replay A v1 |
| 5 | SKU-A | 2 | ERP | 110.00 | false | A cập nhật |
| 6 | SKU-B | 2 | ERP | 55.00 | false | B cập nhật |
| 7 | SKU-C | 2 | ERP | 25.00 | false | C cập nhật |
| 8 | SKU-D | 1 | ERP | 15.00 | false | D đang active |
| 9 | SKU-C | 2 | ERP | 25.00 | false | Replay C v2 |
| 10 | SKU-E | 1 | ERP | 30.00 | false | E mới |
| 11 | SKU-D | 2 | ERP | 0.00 | true | D bị xóa |
| 12 | SKU-F | 1 | ERP | 8.00 | false | F mới |

### 7.2. Cách đối soát

| Đại lượng | Giá trị |
| --- | ---: |
| Raw rows | 12 |
| Unique versioned identities (sku,version) | 10 |
| Exact replays | 2 |
| Số sku keys | 6 |
| Older distinct revisions bị superseded | 4 |
| Latest records, gồm tombstone | 6 |
| Latest tombstone | 1 |
| Sản phẩm active | 5 |
| Tổng giá của 5 sản phẩm active | 228.00 USD |

Các bản mới nhất:

~~~text
SKU-A -> v2 price=110.00 ACTIVE
SKU-B -> v2 price=55.00  ACTIVE
SKU-C -> v2 price=25.00  ACTIVE
SKU-D -> v2 deleted=true TOMBSTONE
SKU-E -> v1 price=30.00  ACTIVE
SKU-F -> v1 price=8.00   ACTIVE

activePriceSum = 110 + 55 + 25 + 30 + 8 = 228.00 USD
~~~

**Tổng giá niêm yết không phải doanh thu.** Nó chỉ là checksum của Map hợp nhất; doanh thu cần lấy từ các thanh toán có eventId duy nhất và JOIN với thông tin giá/dimension theo thời gian hiệu lực được phép.

### 7.3. Vì sao giữ tombstone?

Khi D v2 deleted=true được áp rồi D v1 đến muộn, gọi Map.remove("SKU-D") và quên version của tombstone có thể cho D v1 hồi sinh. Giữ D v2 trong **state hợp nhất**, nhưng loại D khỏi **view sản phẩm đang bán**.

Tombstone có thể được compact theo retention/replay horizon và nguồn authoritative, nhưng không được xóa quá sớm nếu còn bản cũ có thể được replay.

## 8. Java 17: Quy tắc chọn phiên bản mới nhất và chặn xung đột

Code này mô phỏng merge các dòng của fixture trên 1, 2, 3, 4 và 5 nhánh. Các nhánh chỉ tạo Map cục bộ rồi hợp nhất. Code phân biệt **replay cùng revision** với **bản revision cũ bị supersede**; dùng BigDecimal, không so double để kiểm tra giá.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class DuplicateKeyMergeDemo {
    record Raw(
        String sku, long version, String source,
        String priceText, boolean deleted
    ) {}

    record Update(
        String sku, long version, String source,
        BigDecimal price, boolean deleted
    ) {}

    record RevisionKey(String sku, long version) {}

    record Result(
        SortedMap<String, Update> latestBySku,
        int rawRows,
        int uniqueRevisions,
        int identicalReplays
    ) {
        Result {
            latestBySku = Collections.unmodifiableSortedMap(
                new TreeMap<>(latestBySku)
            );
        }

        int supersededRevisions() {
            return uniqueRevisions - latestBySku.size();
        }

        long tombstones() {
            return latestBySku.values().stream()
                .filter(Update::deleted).count();
        }

        SortedMap<String, BigDecimal> activePrices() {
            SortedMap<String, BigDecimal> out =
                new TreeMap<>();
            latestBySku.forEach((key, item) -> {
                if (!item.deleted()) {
                    out.put(key, item.price());
                }
            });
            return out;
        }

        BigDecimal activeTotal() {
            return activePrices().values().stream()
                .reduce(
                    new BigDecimal("0.00"),
                    BigDecimal::add
                );
        }
    }

    static String required(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException(
                "Missing required value"
            );
        }
        return raw.trim();
    }

    static Update normalize(Raw raw) {
        Objects.requireNonNull(raw);
        String sku = required(raw.sku())
            .toUpperCase(Locale.ROOT);
        String source = required(raw.source())
            .toUpperCase(Locale.ROOT);

        if (!sku.matches("SKU-[A-Z]")) {
            throw new IllegalArgumentException(
                "Invalid SKU: " + sku
            );
        }
        if (raw.version() <= 0L) {
            throw new IllegalArgumentException(
                "Version must be positive"
            );
        }
        if (!Set.of("ERP", "CRM").contains(source)) {
            throw new IllegalArgumentException(
                "Unsupported source"
            );
        }

        BigDecimal price = new BigDecimal(
            required(raw.priceText())
        ).setScale(2, RoundingMode.UNNECESSARY);

        if (raw.deleted()) {
            if (price.signum() != 0) {
                throw new IllegalArgumentException(
                    "Tombstone price must be 0.00"
                );
            }
        } else if (price.signum() <= 0) {
            throw new IllegalArgumentException(
                "Active price must be positive"
            );
        }

        return new Update(
            sku, raw.version(), source,
            price, raw.deleted()
        );
    }

    // Cùng logical revision phải có cùng dữ liệu.
    // Nếu source khác nhưng payload giống, chọn provenance
    // theo thứ tự từ điển để giảm phụ thuộc encounter order.
    static Update sameRevisionOrFail(Update a, Update b) {
        if (!a.sku().equals(b.sku())
                || a.version() != b.version()
                || a.deleted() != b.deleted()
                || !a.price().equals(b.price())) {
            throw new IllegalStateException(
                "CONFLICT_SAME_REVISION: "
                + a.sku() + "@" + a.version()
            );
        }

        return a.source().compareTo(b.source()) <= 0
            ? a : b;
    }

    // Latest-by-version, không latest-by-arrival.
    static Update chooseLatest(Update a, Update b) {
        if (!a.sku().equals(b.sku())) {
            throw new IllegalArgumentException(
                "Wrong merge key"
            );
        }

        if (a.version() > b.version()) {
            return a;
        }
        if (b.version() > a.version()) {
            return b;
        }
        return sameRevisionOrFail(a, b);
    }

    // Mô phỏng nhiều workers: phân chia theo index để
    // buộc các bản cùng sku có thể nằm ở shard khác nhau.
    // Trong production thường shuffle theo canonical key.
    static SortedMap<String, Update> mergeOnShards(
            List<Update> normalized, int shards) {
        if (shards <= 0) {
            throw new IllegalArgumentException(
                "shards must be positive"
            );
        }

        List<List<Update>> partitions =
            new ArrayList<>();
        for (int i = 0; i < shards; i++) {
            partitions.add(new ArrayList<>());
        }
        for (int i = 0; i < normalized.size(); i++) {
            partitions.get(i % shards).add(
                normalized.get(i)
            );
        }

        List<Map<String, Update>> partials =
            partitions.parallelStream()
                .map(part -> part.stream().collect(
                    Collectors.toMap(
                        Update::sku,
                        Function.identity(),
                        DuplicateKeyMergeDemo::chooseLatest,
                        TreeMap::new
                    )
                ))
                .toList();

        SortedMap<String, Update> finalMap =
            new TreeMap<>();
        for (Map<String, Update> part : partials) {
            part.forEach(
                (sku, item) -> finalMap.merge(
                    sku, item,
                    DuplicateKeyMergeDemo::chooseLatest
                )
            );
        }
        return finalMap;
    }

    static Result calculate(List<Raw> source, int shards) {
        List<Update> normalized = source.stream()
            .map(DuplicateKeyMergeDemo::normalize)
            .toList();

        // Key là (sku,version), KHÔNG phải chỉ sku.
        Map<RevisionKey, Update> distinctVersions =
            new HashMap<>();
        int replays = 0;

        for (Update item : normalized) {
            RevisionKey key = new RevisionKey(
                item.sku(), item.version()
            );
            if (distinctVersions.containsKey(key)) {
                replays++;
            }
            distinctVersions.merge(
                key, item,
                DuplicateKeyMergeDemo::sameRevisionOrFail
            );
        }

        SortedMap<String, Update> latest =
            mergeOnShards(normalized, shards);

        return new Result(
            latest, source.size(),
            distinctVersions.size(), replays
        );
    }

    static Raw r(
            String sku, long version,
            String source, String price,
            boolean deleted) {
        return new Raw(
            sku, version, source, price, deleted
        );
    }

    public static void main(String[] args) {
        List<Raw> input = List.of(
            r("sku-a", 1, "ERP", "100.00", false),
            r("SKU-B", 1, "ERP", "50.00",  false),
            r("SKU-C", 1, "ERP", "20.00",  false),
            r("SKU-A", 1, "ERP", "100.00", false),
            r("SKU-A", 2, "ERP", "110.00", false),
            r("SKU-B", 2, "ERP", "55.00",  false),
            r("SKU-C", 2, "ERP", "25.00",  false),
            r("SKU-D", 1, "ERP", "15.00",  false),
            r("SKU-C", 2, "ERP", "25.00",  false),
            r("SKU-E", 1, "ERP", "30.00",  false),
            r("SKU-D", 2, "ERP", "0.00",   true),
            r("SKU-F", 1, "ERP", "8.00",   false)
        );

        Result baseline = calculate(input, 1);
        List<Raw> shuffled = new ArrayList<>(input);
        Collections.shuffle(shuffled, new Random(41));

        for (int shards : List.of(1, 2, 3, 4, 5)) {
            if (!baseline.equals(calculate(input, shards))
                    || !baseline.equals(
                        calculate(shuffled, shards)
                    )) {
                throw new AssertionError(
                    "Partition/order-dependent result"
                );
            }
        }

        List<Raw> conflict = new ArrayList<>(input);
        conflict.add(
            r("SKU-C", 2, "ERP", "26.00", false)
        );

        boolean conflictRejected = false;
        try {
            calculate(conflict, 3);
        } catch (IllegalStateException ex) {
            conflictRejected = true;
        }

        if (baseline.rawRows() != 12
                || baseline.uniqueRevisions() != 10
                || baseline.identicalReplays() != 2
                || baseline.latestBySku().size() != 6
                || baseline.supersededRevisions() != 4
                || baseline.tombstones() != 1
                || baseline.activePrices().size() != 5
                || baseline.activeTotal().compareTo(
                    new BigDecimal("228.00")
                ) != 0
                || baseline.latestBySku()
                    .get("SKU-D").version() != 2L
                || !baseline.latestBySku()
                    .get("SKU-D").deleted()
                || !conflictRejected) {
            throw new AssertionError(
                "Merge/reconciliation failed"
            );
        }

        System.out.println(
            "raw=" + baseline.rawRows()
            + " uniqueRevisions="
            + baseline.uniqueRevisions()
            + " replays=" + baseline.identicalReplays()
        );
        System.out.println(
            "skuKeys=" + baseline.latestBySku().size()
            + " superseded="
            + baseline.supersededRevisions()
            + " tombstones=" + baseline.tombstones()
        );
        System.out.println(
            "active=" + baseline.activePrices()
        );
        System.out.println(
            "activePriceTotal=" + baseline.activeTotal()
        );
        System.out.println("testedShards=1,2,3,4,5");
        System.out.println(
            "sameRevisionConflictRejected="
            + conflictRejected
        );
    }
}
~~~

Kết quả trọng tâm dự kiến:

~~~text
raw=12 uniqueRevisions=10 replays=2
skuKeys=6 superseded=4 tombstones=1
active={SKU-A=110.00, SKU-B=55.00, SKU-C=25.00, SKU-E=30.00, SKU-F=8.00}
activePriceTotal=228.00
testedShards=1,2,3,4,5
sameRevisionConflictRejected=true
~~~

### Cách đọc kết quả

1. **12 raw rows** không phải 12 products hoặc 12 unique updates.
2. Hai phiên bản lặp cùng (sku,version) được kiểm tra payload và chỉ tính một lần về revision identity.
3. Bốn bản version cũ vẫn có thể được lưu trong changelog/audit, nhưng latest Map chỉ chọn sáu bản hiện hành.
4. SKU-D có latest tombstone nên bị loại khỏi active view, không xóa dấu vết version 2 ở state.
5. Bản cập nhật C v2 giá 26.00 trái với v2 giá 25.00 bị từ chối, bất kể thứ tự hay worker xử lý.
6. Giá trị activePriceTotal chỉ là checksum trên danh mục, không phải tổng giao dịch.
7. Mô phỏng cùng input trên 1–5 shards và thứ tự đảo cho cùng Map và metadata.

**Giới hạn:** Các Map/Result chỉ tồn tại trong RAM. Chưa có Kafka offsets, database transactions, distributed ownership, source schema migration hoặc checkpoint. Mã mô phỏng chia shards bằng vị trí danh sách để kiểm tra cross-shard merge; production nên dùng canonical business key, source sequence và cơ chế shuffle/state ownership rõ ràng.
## 9. Bảng quyết định: Mỗi loại khóa cần một phép gộp khác

Không thể chọn quy tắc hợp nhất chỉ vì kiểu dữ liệu là Map<String, BigDecimal>. Cần hiểu dữ liệu biểu diễn **state**, **event** hay **aggregate**.

| Ngữ cảnh | Khóa | Khi có hai values | Quy tắc thích hợp |
| --- | --- | --- | --- |
| Snapshot customer master | customerId | Hai bản ghi cùng snapshot | Strict unique hoặc conflict |
| Product changelog | productId | v1 và v2 | Chọn sourceVersion mới nhất, giữ tombstone |
| Product changelog | (productId,sourceVersion) | Hai payload khác nhau | Conflict, không tự chọn |
| Payment ingest | (tenantId,eventId) | Cùng event cùng nội dung | Idempotent dedup |
| Payment ingest | (tenantId,eventId) | Amount khác | Conflict hoặc correction có version |
| Payment aggregate | (day,product,currency) | Hai payments khác ID | Sum/count sau dedup |
| Join order→items | orderId | Nhiều items hợp lệ | One-to-many grouping, không ghi đè |
| Join order→customer | customerId | Hai customer rows cùng version | Cardinality violation hoặc SCD temporal rule |
| Inventory change | (sku,sequence) | Hai updates cùng sequence | Conflict |
| Inventory balance | sku | Các delta +5, −2 | Cộng nếu delta identities unique, thứ tự không quan trọng |
| Latest order status | orderId | CREATE v1, PAID v2 | Chọn sequence authoritative |
| Top-K sản phẩm | rank key | Hai totals bằng nhau | Comparator đầy đủ và tie policy |
| Lookup cache | cacheKey | Cache entry cũ và mới | TTL/version policy; không tự overwrite ngẫu nhiên |
| Metric labels | reasonCode | Nhiều lỗi cùng loại | Counting phù hợp; không dùng làm dedup event |

Một Map có thể dùng **hai lớp khóa** để tránh mất thông tin: Map<ProductId, NavigableMap<Version, Update>> giữ lịch sử, còn Map<ProductId, Update> latest chỉ là view đã hợp nhất. Nếu cần audit, không thể lấy một latest Map duy nhất thay cho changelog đầy đủ.

### Có được dùng first-wins hoặc last-wins không?

Có, nếu hợp đồng **thực sự định nghĩa thứ tự** và việc chọn theo thứ tự có ý nghĩa. Ví dụ khi đọc một file cấu hình có thứ tự rõ, dòng cuối có thể được cho phép ghi đè dòng trước. Nhưng với broker nhiều partitions, parallel stream hay speculative execution, **thứ tự hoàn tất của worker không phải thứ tự nghiệp vụ**.

Cần lưu thứ tự authoritative từ nguồn, chẳng hạn changeSequence, database LSN hoặc eventVersion, rồi merge theo giá trị ấy. Nếu nguồn không cung cấp đủ thông tin để giải quyết xung đột, giữ trạng thái CONFLICT thay vì tạo ra “sự thật” tùy lịch chạy.

## 10. Tính chất đại số của merge function

Khi một worker xử lý nhánh A và worker khác xử lý nhánh B, kết quả có thể được gộp theo nhiều cây. Để cho phép parallel/distributed reduce an toàn, cần xét:

\[
(a\oplus b)\oplus c = a\oplus(b\oplus c)
\]

(**associativity**) và:

\[
a\oplus b=b\oplus a
\]

(**commutativity**) nếu thứ tự partials có thể đảo.

Nếu cùng event bị giao lại, tính chất **idempotency** của merge có thể hữu ích:

\[
a\oplus a=a.
\]

Ba tính chất là **khác nhau**:

| Merge | Associative? | Commutative? | Idempotent? | Cảnh báo |
| --- | --- | --- | --- | --- |
| Max trên số có thứ tự | Có | Có | Có | Max price không nhất thiết là latest |
| Min trên số có thứ tự | Có | Có | Có | Min không dùng cho event state tùy ý |
| Exact sum BigDecimal | Có trên miền không làm tròn/tràn | Có | Không | Cộng duplicate sẽ nhân tiền |
| Count bằng số nguyên | Có nếu không tràn | Có | Không | Duplicate làm tăng count |
| Set union | Có | Có | Có | Identity/canonicalization phải đúng |
| String concatenation | Có | Không | Không | Thứ tự tạo ra dữ liệu khác |
| First argument | Có | Không | Có | Arrival-order dependent |
| Last argument | Có | Không | Có | Arrival-order dependent |
| Latest-by-version hợp lệ | Có | Có | Có trên miền không conflict | Version tie payload khác phải reject |
| Double sum IEEE 754 | Không chính xác tuyệt đối | Có về toán học, có caveat NaN/bit | Không | Kết quả máy tính phụ thuộc merge tree |
| Average-of-averages | Không theo trung bình chung | Không phù hợp | Không | Cần giữ (sum,count) |

### Chứng minh trực giác cho latest-by-version

Nếu mỗi SKU có các versions được sắp theo một thứ tự toàn phần đáng tin, chọn version cao nhất là phép max trên version. Khi có tie:

- Nếu canonical payload bằng nhau, trả về một biểu diễn ổn định.
- Nếu payload khác nhau, báo **CONFLICT_SAME_REVISION**.

Trên tập dữ liệu **không conflict**, dù phân nhóm khác nhau, cuối cùng vẫn có cùng version lớn nhất. Nếu cùng version có payload khác, pipeline không được tự chọn mà phải chặn/reconcile. Đó là điều kiện cho phép nói merge deterministic, **không phải bằng chứng mọi dữ liệu thực tế đều sạch**.

### Vì sao cộng số tiền không chống trùng?

~~~text
Worker 1: payment E01 amount=100.00
Worker 2: replay payment E01 amount=100.00
Merge sum: 200.00  <- sai nghiệp vụ
~~~

BigDecimal.add là associative/commutative với phép cộng exact phù hợp, nhưng **không idempotent**. Phải dedup theo eventId hoặc ghi fact theo stable identity trước khi tổng hợp; không mong một toán tử SUM tự bỏ replay.

### Average cần trạng thái gộp được

Với ba giá trị 10, 20, 90: worker A có average=15 của hai phần tử, worker B có average=90 của một phần tử. Trung bình hai averages bằng 52,5, không phải trung bình thật 40.

Đúng hơn:

\[
(\mathrm{sum},\mathrm{count}) =
(10+20,2)\oplus(90,1)=(120,3).
\]

Sau merge, average=120/3=40 theo rounding policy. Không làm tròn average tại mỗi shard rồi lại average-of-averages.

## 11. Merge từng trường và ưu tiên nguồn phải có quy tắc độc lập

Khi một product được enrichment từ ERP và CRM, có thể ERP authoritative cho price/currency, còn CRM authoritative cho marketingName. Một phương án không phù hợp là chọn **cả record** của một nguồn duy nhất và bỏ các trường khác.

Ví dụ:

~~~text
ERP (SKU-A, version 7):
  price=110.00 USD
  marketingName=null

CRM (SKU-A, version 9):
  price=null
  marketingName="Gói A cao cấp"
~~~

Nếu chỉ chọn record có version lớn nhất **giữa hai hệ không chia cùng version domain**, CRM v9 có thể ghi đè ERP price thành null. Điều đó sai nếu price chỉ có authority từ ERP.

### Xây canonical record từ field-level owners

Một hợp đồng hợp lý:

| Field | Owner | Merge rule |
| --- | --- | --- |
| sku | Common canonical identity | Normalize, conflict nếu source identity khác |
| price | ERP | Latest ERP priceVersion |
| currency | ERP | Phải tương thích priceVersion |
| marketingName | CRM | Latest CRM nameVersion |
| activeStatus | ERP | Latest ERP lifecycle version/tombstone |
| category | Catalog reference | As-of/refSnapshot version |
| updatedAt | Nguồn metadata | Không dùng làm tie-break trừ khi có contract |

Khi đó có thể dùng nhiều Map riêng theo (sku,domain,version) hoặc một state có provenance của từng field. Không áp version 9 của CRM để so với version 7 của ERP nếu chúng dùng hai bộ đếm không tương thích.

### Null là “không cung cấp” hay “xóa trường”?

Nếu CRM gửi marketingName=null, hai ý nghĩa có thể khác nhau:

1. **Not provided:** Đừng thay đổi field trước đó.
2. **Clear field:** Xóa giá trị đang có theo một update version mới.

Không gộp hai ý nghĩa này thành một null thô nếu dữ liệu có patch semantics. Dùng trạng thái explicit như ABSENT, SET(value), CLEAR với version, hoặc JSON Patch/CDC operation được chuẩn hóa.

### Source precedence khi cùng version có conflict

Có thể có chính sách ERP>MANUAL>CRM cho trường price, nhưng phải nêu:

- Precedence dùng khi version bằng nhau hay luôn ưu tiên nguồn authoritative?
- Phiên bản được tạo bởi nguồn nào?
- Trong một source authoritative, hai payload cùng version khác nhau có được phép không?
- Khi source bị lỗi, có được fallback không, và fallback có nhãn quality?
- Khi source chính phục hồi, giá fallback cũ bị thay thế như thế nào?

Nếu không có hợp đồng, cùng SKU/version nhưng giá khác nên được **cách ly và điều tra**, không tự lấy max, min hoặc last.

## 12. Comparator, null, BigDecimal và key chuẩn hóa

### BigDecimal.equals không giống compareTo

~~~java
BigDecimal a = new BigDecimal("10.0");
BigDecimal b = new BigDecimal("10.00");

System.out.println(a.equals(b));         // false
System.out.println(a.compareTo(b) == 0);  // true
~~~

BigDecimal.equals xét cả scale; compareTo xét thứ tự số học. Đối với canonical payment/price, nên xác định scale thống nhất:

~~~java
BigDecimal canonicalPrice = new BigDecimal("10.0")
    .setScale(2, RoundingMode.UNNECESSARY);
~~~

Nếu hợp đồng cho phép làm tròn thì phải nêu rõ RoundingMode, thời điểm làm tròn và version. Không dùng double rồi đổi sang BigDecimal tùy ý để coi là giá tiền chính xác.

### TreeMap và BigDecimal làm key

TreeMap dùng Comparator hoặc natural ordering để quyết định key equality. Hai BigDecimal 10.0 và 10.00 có compareTo==0 nên được xem là **cùng một khóa** trong TreeMap<BigDecimal,V>, dù equals khác nhau. Trong HashMap<BigDecimal,V>, chúng là hai khóa khác.

Điều đó có thể phá logic khi đổi loại Map. Với key tiền hoặc measurement, phải **canonicalize scale hoặc định nghĩa key semantics**, không trông chờ HashMap và TreeMap tự cho cùng tập keys.

### Case-folding và Unicode

Java String.toUpperCase() không truyền Locale có thể phụ thuộc default locale; với mã kỹ thuật theo contract uppercase ASCII nên dùng Locale.ROOT. Nhưng Unicode normalization, whitespace, dấu gạch nối và cách viết SKU phải được định nghĩa theo nguồn.

Ví dụ trong code, SKU-A và sku-a được hợp nhất vì contract cố ý không phân biệt hoa/thường. Điều đó **không được áp tự động** cho mọi database có identifier case-sensitive.

### Null key, null value và Optional

- Map.of, Map.copyOf không chấp nhận null keys/values.
- HashMap hỗ trợ null nhưng dễ che tình trạng field thiếu.
- ConcurrentHashMap không hỗ trợ null keys/values.
- Optional mô tả giá trị có/không nhưng không tự thay thế tombstone có version.
- Một record tường minh gồm value, status và version có thể an toàn hơn Map<String,Object> không rõ kiểu.

Nên validate/routing invalid rows trước khi đưa vào Map nghiệp vụ. Nếu null có ý nghĩa xóa dữ liệu, biểu diễn một **deletion event** rõ ràng thay vì Map.merge trả null rồi đánh mất thông tin version.

## 13. Map.merge, compute và remove: Cạm bẫy với tombstone

Trong Java, hàm remapping của Map.merge trả null thì entry **bị xóa**:

~~~java
Map<String, String> value = new HashMap<>();
value.put("SKU-D", "ACTIVE");

value.merge("SKU-D", "DELETE", (oldValue, newValue) -> null);

System.out.println(value.containsKey("SKU-D")); // false
~~~

Nếu xóa ngay trong state mà không giữ version của deletion, một bản update cũ đến muộn có thể được xem như lần tạo mới.

### Tombstone nên là một giá trị có phiên bản

~~~java
record CurrentState(long version, boolean deleted, String value) {}

Map<String, CurrentState> state = new HashMap<>();
state.put("SKU-D", new CurrentState(2, true, null));

// Một update cũ v1 đến sau:
CurrentState incoming = new CurrentState(1, false, "ACTIVE");

state.merge("SKU-D", incoming, (oldState, newState) ->
    oldState.version() >= newState.version()
        ? oldState : newState
);

// D vẫn bị xóa vì v2 > v1.
~~~

Trong ví dụ ngắn, nếu **cùng version nhưng khác payload**, nên bổ sung kiểm tra conflict như trong code đầy đủ; toán tử trên chỉ nhằm minh họa vì sao giữ version của tombstone.

### computeIfAbsent và side effects

~~~java
Map<String, List<String>> bySku = new HashMap<>();
bySku.computeIfAbsent("SKU-A", ignored -> new ArrayList<>())
    .add("update-v1");
~~~

Hữu ích cho gom nhóm trong một thread, nhưng không phù hợp nếu nhiều threads đồng thời mutate ArrayList. Một ConcurrentHashMap bảo vệ entry của map không tự biến ArrayList bên trong thành thread-safe.

Không gọi API trả tiền, gửi email hoặc commit DB trong hàm compute/merge rồi giả định nó sẽ được gọi đúng một lần khi retry/concurrency. Với ConcurrentHashMap, cần hiểu semantics atomicity của phép compute và giữ remapping function ngắn, không có side effects không thể retry.

## 14. Hợp nhất song song: toConcurrentMap không tự giải quyết logic

Nếu nhiều threads cùng cập nhật HashMap bằng get rồi put:

~~~java
// Không an toàn cho parallel stream:
Map<String, Long> counts = new HashMap<>();

events.parallelStream().forEach(e -> {
    long current = counts.getOrDefault(e.productId(), 0L);
    counts.put(e.productId(), current + 1L);
});
~~~

Kết quả có race và lost update. synchronized hoặc ConcurrentHashMap có thể giúp atomicity cục bộ, nhưng còn phải chọn đúng **operation identity** và merge function.

### Collector concurrent cần toán tử hợp lệ

~~~java
ConcurrentMap<String, Long> counts =
    events.parallelStream().collect(
        Collectors.toConcurrentMap(
            Event::productId,
            ignored -> 1L,
            Long::sum
        )
    );
~~~

Đoạn trên đếm **deliveries** theo productId. Nếu một eventId được replay, count vẫn tăng. Để đếm unique business events, cần dedup theo eventId hoặc dùng tập IDs với state phù hợp.

### Mô hình an toàn hơn cho nhiều workers

~~~mermaid
flowchart LR
    A["Input events"] --> N["Normalize identity"]
    N --> P["Partition by canonical key"]
    P --> W1["Worker 1: local map"]
    P --> W2["Worker 2: local map"]
    P --> W3["Worker 3: local map"]
    W1 --> G["Global merge with explicit policy"]
    W2 --> G
    W3 --> G
    G --> V["Conflict + completeness validation"]
    V --> O["Versioned output"]
~~~

Trong một JVM, toMap(..., mergeFunction) với parallelStream thường có thể tự dùng các partial maps phù hợp. Trong hệ phân tán, việc shuffle, state ownership, checkpoint và idempotent sink phải do engine/protocol thực hiện; Stream API không tự đảm nhiệm các chức năng đó.

### Tính đúng khi chia dữ liệu khác nhau

Nếu merge function phụ thuộc “bản gặp cuối” mà scheduler thay thứ tự shard, kết quả có thể khác. Để khẳng định distributed determinism, thử:

- Cùng input chia thành 1, 2, 3, 5 partitions.
- Shuffle thứ tự input và merge partials.
- Tạo replay giống hệt.
- Chèn conflict cùng version và xác nhận bị từ chối.
- Thêm tombstone rồi phát lại phiên bản cũ.

Với fixture, kết quả cần luôn có 5 SKU active, một tombstone, giá tổng 228.00, không phụ thuộc topology.

## 15. Batch: Hợp nhất nhiều file mà không làm mất bản ghi

Một batch có thể nhận catalog snapshot, changelog và bảng corrections trong ba file. Chúng có thể cùng chứa SKU-A nhưng mang **những vai trò khác nhau**: snapshot nêu trạng thái tại một thời điểm, changelog có thứ tự thay đổi, correction phải có bằng chứng và phiên bản.

### Quy trình batch an toàn

1. Pin input snapshot, các tên file, checksum, source ranges và reference/ruleVersion.
2. Normalize key và value; đưa dữ liệu sai schema vào nhánh invalid có reason/source row.
3. Dedup theo **(sku,sourceVersion)**, kiểm tra cùng revision có payload giống nhau.
4. Chọn latest-by-version để tạo state hiện hành theo mỗi sku.
5. Giữ tombstone của bản xóa, lọc tombstone khỏi active view.
6. Đối soát raw = unique revisions + replays, unique revisions = superseded + latest keys.
7. Ghi staging riêng, kiểm tra completeness và conflict trước khi publish.
8. Lưu lineage của các rows/versions đóng góp vào kết quả; không xóa history không có retention policy.
9. Khi rerun, dùng stable keys và idempotent write, không append bản mới như thêm sản phẩm khác.
10. Với output nhiều nhóm, chỉ publish khi các required chunks đều đạt hợp đồng.

### Thay vì putAll theo thứ tự file

~~~java
Map<String, Update> latest = new HashMap<>();

// Anti-pattern: file nào đọc sau sẽ thắng,
// bất kể dữ liệu cũ hay mới.
for (Update u : firstFile) {
    latest.put(u.sku(), u);
}
for (Update u : secondFile) {
    latest.put(u.sku(), u);
}
~~~

Nếu secondFile là một snapshot cũ do copy chậm, dữ liệu có thể bị quay lùi. Thay bằng hàm mergeLatest theo source version đáng tin, và chặn conflict cùng version. **Tên file hoặc thời gian download không tự là business version**.

### Cần giữ tất cả versions để điều tra?

Một cấu trúc nested Map:

~~~java
Map<String, NavigableMap<Long, Update>> history =
    new TreeMap<>();

for (Update u : canonicalUpdates) {
    NavigableMap<Long, Update> revisions =
        history.computeIfAbsent(
            u.sku(), ignored -> new TreeMap<>()
        );

    revisions.merge(
        u.version(), u,
        DuplicateKeyMergeDemo::sameRevisionOrFail
    );
}
~~~

Đoạn ngắn dùng Update và merge helper của ví dụ Java 17 trước đó. lastEntry() trả version lớn nhất theo số học, bao gồm tombstone. Tuy nhiên giữ mọi history trong bộ nhớ có chi phí cao: production cần persistent history/changelog và retention có kiểm chứng.

### Chunk và chất lượng đầu ra

Nếu 1.000 rows có 998 hợp lệ và 2 rows conflict, có ít nhất hai hợp đồng:

| Hợp đồng | Quyết định |
| --- | --- |
| Strict snapshot | Fail/reject candidate; không publish dữ liệu thiếu |
| Tolerant có quarantine | Lưu hai conflicts bền vững, ghi coverage; chỉ publish partial nếu contract cho phép |

Một chunk đã hoàn thành vòng lặp Java nhưng side output/quarantine chưa bền vững **chưa thể** được coi là chunk đã commit an toàn. Đừng lấy max processed row index làm progress nếu một chunk trước vẫn lỗi.

### JOIN trước hay sau khi dedup?

Khi JOIN payment với catalog, trước tiên nên dedup payment theo eventId, sau đó tra version catalog đúng theo eventTime hoặc snapshot. Nếu JOIN vào nhiều product versions cùng SKU mà không có as-of predicate, một payment có thể nhân thành nhiều dòng và bị SUM lặp.

Hợp đồng cardinality như một payment → đúng một dimension row phải được kiểm tra trước khi aggregate.

## 16. Streaming và CDC: Khóa trùng chính là lịch sử thay đổi

Trong changelog, nhiều bản cùng sku là bình thường:

~~~text
sourceSeq=101  SKU-A price=100.00
sourceSeq=105  SKU-A price=110.00
sourceSeq=109  SKU-D deleted=true
sourceSeq=103  SKU-A price=103.00  (đến muộn)
~~~

Nếu state chỉ dùng Map.put theo arrival order, update sourceSeq=103 có thể ghi đè version 105. Keyed state phải chọn phiên bản lớn hơn dựa trên **sourceSequence authoritative**, kiểm tra conflict và giữ tombstone với version.

### Offset nguồn không tự là entity version

Broker offset chỉ có ý nghĩa trong một partition; offset từ hai partitions khác nhau không mặc nhiên so được để xác định thay đổi nào mới hơn của cùng SKU. Nếu updates cùng SKU có thể tới nhiều partitions/sources, cần sequence do nguồn cấp cho entity hoặc version-resolution rule đủ mạnh.

Không dùng processing timestamp của worker làm nguồn sự thật khi hai node có thể có đồng hồ lệch hoặc I/O khác tốc độ.

### Checkpoint và replay

Nếu worker áp SKU-A v2 trong RAM rồi chết trước checkpoint, event có thể được giao lại từ source. Một state merge idempotent theo version có thể phục hồi đúng khi source position và state được đồng bộ an toàn.

Ngược lại, nếu offset đã commit qua v2 nhưng state v2 chưa bền vững, restart có thể mất update. Nếu sink đã commit v2 nhưng ACK mất, retry phải có stable idempotency key, không append thành một thay đổi thứ hai.

Checkpoint/source offset/state/sink cần được phối hợp theo giao thức engine. **Map trong một JVM không tự bảo đảm exactly-once end-to-end.**

### Compacted log và tombstone

Một CDC topic được compact có thể giữ latest values và tombstones. Nếu tombstone hết retention quá sớm, worker restore từ bản snapshot cũ có thể làm SKU đã xóa xuất hiện lại.

Tách retention của source log, tombstone, dedup key và checkpoint; tất cả cần phù hợp replay horizon và chính sách migration.

### Đổi thuật toán canonicalization

Nếu chuẩn SKU chuyển từ case-sensitive sang case-insensitive, hai keys cũ có thể thành một key mới. Cần rebuild/migrate state, kiểm tra conflict và đổi hash/partition ownership có kiểm soát. Không chỉ deploy một normalize function mới rồi hy vọng state của phiên bản cũ tự được khóa lại.

## 17. Phân tán: Merge đúng ở worker vẫn cần sink bảo vệ

Khi hệ được rebalance, hai workers có thể tạm cùng xử lý SKU-A:

~~~text
Worker A epoch=7: SKU-A version=1 price=100.00
Worker B epoch=8: SKU-A version=2 price=110.00

Sink nhận B trước: version 2 active.
Sink nhận A sau : phải reject stale version 1.
~~~

Hàm mergeLatest trong RAM của mỗi worker không bảo đảm sink sẽ từ chối update cũ. Cần **conditional update** theo sourceVersion, idempotent operation identity và fencing/epoch nếu có thể có stale workers.

### Bốn dạng version không nên nhầm

| Version | Ý nghĩa |
| --- | --- |
| Business/source version | Thứ tự cập nhật một thực thể |
| Worker epoch/lease | Quyền xử lý/ghi của attempt |
| Output revision | Bản kết quả đã validate và công bố |
| Schema/normalization version | Cách diễn giải payload và keys |

Worker epoch cao hơn không có nghĩa business version mới hơn. Cần kiểm tra cả quyền worker lẫn thứ tự dữ liệu.

### Giao thức nhận update ở sink

Một write có thể mang:

~~~text
datasetId
canonicalKey=SKU-A
sourceVersion=2
payloadFingerprint=...
deleted=false
writerEpoch=8
logicalOperationId=ERP/SKU-A/version-2
outputRevision=R102
~~~

Một policy phù hợp:

1. Chỉ writer còn lease/epoch hợp lệ được ghi.
2. SourceVersion nhỏ hơn current: không ghi đè; có thể xác nhận stale update.
3. SourceVersion bằng current, payload giống: idempotent replay.
4. SourceVersion bằng current, payload khác: conflict.
5. SourceVersion lớn hơn: áp state mới atomically, giữ version và provenance.
6. Tombstone là một state version, không phải xóa lịch sử vô điều kiện.

Nếu hai workers đồng thời kiểm tra current rồi ghi, read-then-write có race. Dùng unique constraints, database transaction, atomic compare-and-swap hoặc key ownership được fencing; không dựa vào synchronized block trên từng JVM khác nhau.

### Retry phân tán và partial aggregates

Một payment có thể được hai task attempts xử lý do timeout. Nếu cả hai phát partial sum=100 và coordinator cộng cả hai, sẽ ghi 200 sai.

Cần stable logical task/output key và idempotent publication. Ví dụ staging một kết quả cho mỗi (snapshotId,taskKey,revision), coordinator chỉ nhận **một** partial hợp lệ cho mỗi logical task trước khi merge. Nếu tập events của hai logical tasks có thể chồng lấn, cần dedup theo eventId tại ranh giới đúng.

### Hot keys và bounded memory

Map giữ K distinct keys có bộ nhớ tăng theo K; List giữ mọi raw rows có thể tăng theo N. Ở tải lớn, cần:

- Giới hạn batch size, concurrent tasks và số records trong queue.
- Spill/external sort hoặc keyed state store bền vững.
- Theo dõi map cardinality, heap/GC, checkpoint size, restore latency.
- Chia partition theo canonical key; xử lý hot key bằng partial merge hợp lệ.
- TTL/compaction cho version history nhưng vẫn bảo vệ tombstone/replay horizon.
- Rate limit và backpressure khi sink không theo kịp.

**Backpressure không làm phép gộp sai trở thành đúng.** Nó chỉ điều tiết tải. Ngược lại, merge policy đúng không giúp khi hàng đợi vô hạn gây OOM trước khi kết thúc.

## 18. Bất biến, giám sát và kiểm thử quy tắc khóa trùng

Một pipeline có thể chạy không ném exception nhưng vẫn làm mất values do put ghi đè. Vì vậy cần **đối soát raw rows, logical identities, exact replays, phiên bản cũ, bản đang active và conflicts**.

### 18.1. Bất biến đếm của fixture

Với 12 raw rows:

\[
N_{\mathrm{raw}} =
N_{\mathrm{uniqueRevisions}}+
N_{\mathrm{replays}}=10+2=12.
\]

Trong 10 revision identities, có 6 phiên bản mới nhất theo SKU và 4 phiên bản cũ bị supersede:

\[
N_{\mathrm{uniqueRevisions}} =
N_{\mathrm{latest}}+
N_{\mathrm{superseded}}=6+4.
\]

Trong sáu latest states, năm active và một tombstone:

\[
N_{\mathrm{latest}} =
N_{\mathrm{active}}+
N_{\mathrm{tombstones}}=5+1.
\]

Tổng giá của năm active products:

\[
110+55+25+30+8=228.00\ \mathrm{USD}.
\]

Không coi tổng giá niêm yết này là doanh thu; chỉ dùng để kiểm tra state của fixture.

### 18.2. Bất biến conflict và chọn version

Đối với cùng cặp (sku,version), có đúng một canonical business payload:

\[
\operatorname{mergeVersion}((K,v,x),(K,v,y))
=
\begin{cases}
(K,v,x), & x=y,\\
\mathrm{CONFLICT}, & x\ne y.
\end{cases}
\]

Các điều kiện:

- Replay cùng identity/payload không tạo thêm logical update.
- Một sourceVersion cũ không ghi đè bản lớn hơn.
- Bản version mới có deleted=true chặn old active replay.
- Version bằng nhau nhưng payload khác phải report conflict, không first/last-wins.
- Merge trên tập không conflict phải cho cùng latest Map khi thay partition/order.

### 18.3. Metrics nên tách rõ các loại collisions

| Metric | Đo gì? |
| --- | --- |
| raw_rows_total | Rows nhận được kể cả replays |
| canonical_key_count | Keys theo canonical entity identity |
| unique_revision_count | Số cặp (sku,version) distinct |
| exact_replay_count | Các rows lặp same version/payload |
| superseded_revision_count | Phiên bản cũ, không còn latest |
| same_version_conflict_total | Payload khác cùng version |
| latest_tombstone_count | Keys mới nhất đã bị xóa |
| active_key_count | Keys còn hiện hành |
| invalid_key_count | Thiếu hoặc sai dạng canonical key |
| stale_update_rejected_total | Version thấp hơn bị từ chối |
| duplicate_sink_attempts_total | Các ghi lại không làm thêm logical effect |
| source_ownership_conflict_total | Worker cũ/đồng thời tranh quyền |
| checkpoint_restore_failures_total | Restore state/offset không thành công |
| output_key_count | Số keys đã được công bố đúng grain |

Không đưa eventId hoặc raw payload vào metric labels cardinality cao. Khi cần điều tra từng SKU/row, lưu audit/provenance theo quyền và retention thích hợp.

### 18.4. Ma trận kiểm thử

| Test | Input/tình huống | Kết quả đúng |
| --- | --- | --- |
| Một key, một version | A v1 | Một state |
| Exact replay | A v1 được gửi hai lần | Một revision identity |
| Update mới | A v1=100, A v2=110 | A v2=110 |
| Update giảm giá | A v1=100, A v2=80 | A v2=80, không max price |
| Old update đến muộn | v2 trước v1 | v2 vẫn active |
| Conflict cùng version | C v2=25 và C v2=26 | Reject/route conflict |
| Nguồn khác cùng canonical payload | ERP và CRM đồng ý | Quy tắc provenance ổn định nếu cho phép |
| Nguồn khác cùng version payload khác | ERP=55, CRM=50 | Conflict hoặc authority policy tường minh |
| Case normalization | sku-a và SKU-A | Một key nếu contract case-insensitive |
| Case-sensitive nguồn | sku-a khác SKU-A | Không gộp tùy tiện |
| Null SKU | Key thiếu | Invalid có reason |
| Price precision | 10.005 với scale 2 UNNECESSARY | Reject |
| BigDecimal 10.0 và 10.00 | Canonical scale hai chữ số | Giá trị bằng sau normalize |
| Tombstone v2 | D bị xóa | Không ở active view |
| Tombstone rồi replay v1 | D active cũ tới muộn | D không hồi sinh |
| Same-version tombstone/active | D v2 có deleted khác nhau | Conflict |
| Hash collision | Hai String cùng hash, không equals | Hai keys khác nhau |
| TreeMap comparator thiếu thành phần | Hai SKUs cùng price | Không được gộp nhầm |
| Mutable key | Object thay trường hash | Phát hiện lookup bất ổn |
| putAll đảo thứ tự file | Old/new khác order | Không phụ thuộc arrival-order |
| toMap không có merge | Duplicate SKU | Exception rõ |
| groupingBy payment theo product | Hai events khác ID | Không bị coi là duplicate |
| payment replay | E01 đến hai lần | Chỉ một logical effect |
| Parallel 1–5 shards | Các updates được chia khác | Cùng latest Map |
| Empty partition | Một shard rỗng | Không tạo sản phẩm giả |
| Same snapshot rerun | 12 raw rows | Cùng 5 active và 228.00 |
| Sink ACK mất | Update đã commit nhưng gửi lại | Idempotent theo logical update key |
| Worker bị revoke | Late write với epoch cũ | Sink từ chối |
| Identity migration | Canonicalization version thay đổi | Rebuild/resolve conflict |
| Join có hai dimension matches | Same payment nhân ra hai rows | Cardinality error |
| Checkpoint crash | Source/state lệch | Restore từ safe boundary |
| Tombstone retention quá ngắn | Old replay | Có cơ chế ngăn hồi sinh |

### 18.5. Property-based tests

Tạo nhiều Updates có seed cố định và chỉ sinh cùng-version replay hợp lệ. Với mỗi key, thử các phép:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c),
\]

\[
a\oplus b=b\oplus a,
\]

\[
a\oplus a=a.
\]

Với latest-by-version, các luật này áp trên miền input **không xung đột** khi cùng version có payload đồng nhất và provenance tie-break ổn định. Khi chèn conflict, phải kiểm tra hệ thống **báo conflict** với mọi thứ tự, không bắt một giá trị ngẫu nhiên.

### 18.6. Fault injection và recovery

Cho hệ lỗi tại các thời điểm:

1. Sau parse, trước khi đưa row vào Map.
2. Sau local Map update, trước checkpoint.
3. Sau checkpoint, trước sink write.
4. Sau sink COMMIT, trước source ACK.
5. Sau một partial shard, trước khi global merge.
6. Khi replay cùng update identity đang diễn ra.
7. Sau khi worker mất lease nhưng vẫn gửi output.
8. Khi tombstone mới áp rồi snapshot cũ được phát lại.
9. Khi đổi normalization khiến hai keys cũ trùng nhau.
10. Khi queue/backpressure làm một shard tụt lại.

Kiểm tra không chỉ job restart, mà **key/value, tombstone, version và source progress sau phục hồi** phải khớp oracle trên cùng snapshot và ruleVersion.

## 19. Bài thực hành theo độ khó tăng dần

### Bài 1 — Tìm đúng loại khóa

Cho ba datasets: customer snapshots, payment events và order lines. Với từng dataset, hãy chỉ rõ entity key, logical event identity, source position và aggregate group key.

**Đạt khi:** Không dùng customerId hoặc productId để xóa các payment events độc lập.

### Bài 2 — Thử put, putIfAbsent và merge

Tạo Map<String,Integer> có key A xuất hiện ba lần. Thử thay thứ tự records, dùng put, putIfAbsent, merge và compute. Sau đó thử merge function trả null.

**Đạt khi:** Biết rõ giá trị bị ghi đè, khi nào xóa entry và vì sao một thao tác đúng API chưa chắc đúng nghiệp vụ.

### Bài 3 — toMap đối chiếu groupingBy

Với E01/A/100, E02/A/40 và E03/B/50, tạo Map theo eventId, Map theo productId và summary sum/count. Thêm một replay E01.

**Đạt khi:** Tổng A sau dedup là 140; hai payments cùng A không phải lỗi duplicate event.

### Bài 4 — Chạy Java 17 fixture

Chạy DuplicateKeyMergeDemo trên 12 updates. Thay số shard 1–5 và shuffle input với nhiều random seeds.

**Đạt khi:** Kết quả luôn có 10 unique revisions, 2 replays, 6 latest keys gồm một tombstone, 5 active và giá tổng 228.00 USD.

### Bài 5 — Tạo conflict cùng version

Thêm SKU-C version 2 giá 26.00 bên cạnh version 2 giá 25.00. Đảo thứ tự hai rows và thử chạy nhiều shards.

**Đạt khi:** Cả hai đều bị chặn với CONFLICT_SAME_REVISION, không chọn 25 hoặc 26 tùy worker.

### Bài 6 — Tombstone và bản cũ đến muộn

Cho D v2 deleted=true rồi nhận lại D v1 active. So kết quả khi dùng Map.remove đơn giản và latest-by-version giữ tombstone.

**Đạt khi:** Giải thích được vì sao bản cũ không được hồi sinh D và cần giữ version state.

### Bài 7 — Hợp nhất dữ liệu hai nguồn

ERP authoritative cho price/currency; CRM authoritative cho marketingName. Hai hệ có version riêng. Hãy thiết kế field-level merge có provenance và semantics SET/CLEAR/ABSENT.

**Đạt khi:** Không so version của CRM với version ERP như một thứ tự toàn cục; không dùng null để xóa trường không rõ ý nghĩa.

### Bài 8 — Comparator và BigDecimal

Tạo HashMap và TreeMap có khóa BigDecimal 10.0 và 10.00. Thử String ID có khác biệt chữ hoa/thường và comparator chỉ so một trường không đủ.

**Đạt khi:** Biết phân biệt equals với compareTo, chuẩn hóa key theo contract và không làm mất SKU khác nhau vì comparator sai.

### Bài 9 — Parallel collector

Dùng Stream API với parallelStream để gom các payment events unique thành Stats(sum,count). Thêm replay, thay partitioning và loại bỏ shared HashMap mutable.

**Đạt khi:** Kết quả không phụ thuộc lịch thread; không double count và không average-of-averages.

### Bài 10 — CDC và checkpoint

Worker đã cập nhật SKU-A v2 nhưng crash trước checkpoint. Nguồn phát lại v2 và v1 theo thứ tự khác. Thiết kế state restore, idempotent sink và source progress.

**Đạt khi:** SKU-A vẫn v2, không mất source update và không nhân logical effect.

### Bài 11 — Worker cũ và tombstone

Worker A epoch 4 giữ D v1. Worker B epoch 5 đã ghi D v2 deleted=true. A gửi update v1 tới sink sau rebalance.

**Đạt khi:** Sink từ chối stale writer và old business version; D không xuất hiện trong active view.

### Bài 12 — Migration khóa canonical

Trước đây sku-a và SKU-A là hai keys riêng; thuật toán mới gộp chúng. Tình cờ cả hai có cùng sourceVersion nhưng giá khác.

**Đạt khi:** Có kế hoạch rekey/rebuild, conflict management, dữ liệu lịch sử không bị ghi đè âm thầm và output revision mới được xác minh.

### Bài 13 — Dữ liệu lớn và giới hạn tài nguyên

Sinh 100.000 updates với seed cố định, gồm nhiều versions, replays và conflicts. Xử lý theo chunk và so kết quả với một oracle tuần tự đã dedup đúng.

**Đạt khi:** Raw/replay/older/latest counts đối soát, kết quả có thể tái hiện và không load dữ liệu vượt memory budget.

### Bài 14 — Thiết kế quality gate trước publication

Một báo cáo dùng catalog latest, có 5 SKU active nhưng một bản cùng version conflict. Hãy xác định khi nào phải fail toàn report, khi nào có thể quarantine và cách ghi coverage.

**Đạt khi:** Không gọi report FULL khi required source records chưa có quyết định bền vững.

## 20. Checklist quy tắc xử lý khóa trùng

- [ ] Xác định grain của input: entity snapshot, event, change, join row hay aggregate contribution.
- [ ] Phân biệt entity key, logical eventId, versioned key, grouping key và source position.
- [ ] Chuẩn hóa key theo hợp đồng và ghi normalization/schema version.
- [ ] Kiểm tra equals/hashCode; tránh dùng mutable key trong HashMap.
- [ ] Với TreeMap, Comparator phải thể hiện đúng logical key equality.
- [ ] Không nhầm hash collision với khóa trùng thực sự.
- [ ] Không dùng put/putAll để ghi đè dữ liệu quan trọng một cách im lặng.
- [ ] Không dùng putIfAbsent làm dedup nếu chưa xác minh canonical payload.
- [ ] Với Collectors.toMap, có merge function đúng hoặc để strict duplicate báo lỗi.
- [ ] Với groupingBy, không nhầm nhiều contributions hợp lệ với một event bị replay.
- [ ] Phân biệt exact replay, version update, conflict, tombstone và group aggregation.
- [ ] Cùng logical revision nhưng payload khác phải có conflict/version-resolution policy.
- [ ] Chọn latest bằng sourceVersion authoritative, không bằng arrival time hoặc worker completion.
- [ ] Giữ tombstone có version để replay cũ không làm thực thể hồi sinh.
- [ ] Không dùng null của Map.merge để thay thế deletion event có provenance.
- [ ] Không cộng payment contributions trước khi giải quyết duplicate eventId.
- [ ] Kiểm tra associativity, commutativity và idempotency của merge theo miền dữ liệu.
- [ ] Không giả định SUM là idempotent khi một sự kiện được gửi lại hai lần.
- [ ] Dùng BigDecimal hoặc minor units có kiểm tra tràn cho tiền.
- [ ] Chuẩn hóa currency, scale, rounding, timezone và group key trước khi aggregate.
- [ ] Average được tạo từ merge(sum,count), không từ average-of-averages.
- [ ] Null, missing và dữ liệu invalid có reason/source location, không biến mất âm thầm.
- [ ] Source precedence được định nghĩa theo từng field/version domain.
- [ ] Với JOIN, kiểm tra cardinality/as-of version, tránh nhân output.
- [ ] Không mutate shared HashMap/ArrayList trong parallelStream không đồng bộ.
- [ ] Hiểu toConcurrentMap/ConcurrentHashMap chỉ giải quyết concurrency cục bộ, không chọn business policy.
- [ ] Kiểm thử nhiều partitions, thứ tự input và merge trees khác nhau.
- [ ] Đối soát raw, unique revisions, replays, superseded, latest, tombstones và active.
- [ ] Conflicts phải được phát hiện; có quarantine/audit hoặc fail nếu required.
- [ ] Không commit source progress vượt những decisions/output chưa bền vững.
- [ ] Streaming checkpoint khôi phục keyed state và source positions từ cùng ranh giới.
- [ ] Rebalance có lease/epoch/fencing; sink từ chối stale writer/version.
- [ ] Rerun dùng idempotent output key/revision; không append như business effect mới.
- [ ] Tombstone/dedup retention phù hợp replay horizon và backfill policy.
- [ ] Theo dõi key cardinality, hot keys, memory, GC, lag, conflicts và stale updates.
- [ ] Test crash trước/sau state, checkpoint, sink commit, ACK và publish.
- [ ] Tập kết quả cuối được kiểm chứng theo input snapshot, ruleVersion và cùng unit.

**Điểm cốt lõi:** Khóa trùng không mặc nhiên là dữ liệu lỗi, và một phương thức Java không tự quyết định kết quả đúng. Hãy chọn tường minh **strict uniqueness, exact replay, latest-by-version, source precedence, multi-value grouping, aggregation hoặc conflict/tombstone** theo danh tính và ý nghĩa nghiệp vụ. Trong DATA_PROCESSING, Java Collections và Stream API là công cụ thực thi; còn **canonical keys, merge laws, provenance, dedup, checkpoint, fencing và kiểm chứng** mới giúp pipeline giữ kết quả đúng, tái lập được khi chuyển từ một batch nhỏ sang streaming và xử lý phân tán.








