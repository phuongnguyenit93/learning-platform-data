# Ghép dữ liệu bằng phân vùng hoặc phát bảng nhỏ tới các nút

Trong một pipeline DATA_PROCESSING, dữ liệu thường được đọc từ nhiều nguồn, chuẩn hóa, lọc, biến đổi rồi **ghép (join)** để làm giàu trước khi nhóm hoặc tổng hợp. Ví dụ, luồng giao dịch hàng trăm triệu dòng cần ghép với bảng danh mục sản phẩm để lấy ngành hàng. Khi xử lý trên một máy, ta có thể dựng `Map<ProductKey, Product>` rồi tra cứu; nhưng trên nhiều nút, dữ liệu giao dịch và bảng tham chiếu **không nhất thiết đang ở cùng nút**. Một phép join đúng về SQL có thể trở thành thao tác **shuffle qua mạng** rất đắt, hoặc có thể làm tại từng nút nếu bảng tham chiếu đủ nhỏ để **broadcast**.

Trong chương **Xử lý phân tán**, bài này tập trung vào hai chiến lược nền tảng:

1. **Partitioned / repartition / shuffle hash join:** đưa các bản ghi có cùng khóa join ở hai phía về **cùng partition/owner**, sau đó join cục bộ.
2. **Broadcast hash join:** phát một bản sao **bảng nhỏ** tới các worker đang giữ bảng lớn, để worker join với dữ liệu lớn **tại chỗ**.

Người học sẽ phân biệt tính đúng đắn với tối ưu hiệu năng, ước lượng chi phí mạng và bộ nhớ, xử lý composite key, null, join 1:N/N:M, skew, bảng tham chiếu thay đổi, event-time, checkpoint và lỗi phân tán. Ví dụ Java 17 sử dụng **Java Collections và Stream API** để mô phỏng hai chiến lược trên một JVM; mô phỏng giúp kiểm logic nhưng **không được gọi là distributed engine** khi chưa có shuffle network, scheduler, state backend và recovery thật.

> **Nguyên tắc:** lựa chọn broadcast hay shuffle không được làm thay đổi **tập kết quả theo cùng một snapshot và join contract**. Mọi tối ưu phải bảo toàn điều kiện ghép, số lượng match, phạm vi tenant, ngữ nghĩa null/outer join và quy tắc replay.

## 1. Vì sao join trên nhiều nút khó hơn join trên một máy?

Giả sử có bảng `Purchases` chứa giao dịch và bảng `Catalog` chứa danh mục:

```text
Purchases (lớn)
purchaseId | tenantId | sku   | amountCents
P1         | T1       | SKU-A | 1000
P2         | T1       | SKU-B | 2000
P3         | T1       | SKU-A | 2500
P4         | T2       | SKU-A | 1500
P5         | T1       | SKU-C |  700

Catalog (nhỏ, snapshot v1)
tenantId | sku   | category
T1       | SKU-A | BOOK
T1       | SKU-B | OFFICE
T2       | SKU-A | DEVICE
```

Nhu cầu: làm giàu từng giao dịch bằng `category` của **đúng tenant và SKU**. Với `LEFT JOIN`, P5 không tìm được sản phẩm nhưng vẫn phải xuất hiện với `category = null`; với `INNER JOIN`, P5 không xuất hiện.

Đầu vào có thể nằm trên ba worker:

```text
Worker A: P1, P4
Worker B: P2, P3
Worker C: P5, bảng Catalog v1
```

Nếu worker A chỉ tra bảng tham chiếu cục bộ, nó không có `T1/SKU-A`, dù khóa này có thật ở worker C. **Không có bản ghi ở local state không đồng nghĩa không có bản ghi ở toàn hệ thống.** Join phân tán phải giải quyết **data locality** trước khi xác định có match.

### Hợp đồng kết quả mẫu

```sql
SELECT p.purchase_id, p.tenant_id, p.sku,
       p.amount_cents, c.category
FROM purchases AS p
LEFT JOIN catalog AS c
  ON p.tenant_id = c.tenant_id
 AND p.sku = c.sku;
```

| Purchase | Khóa | Category | Lý do |
|---|---|---|---|
| P1 | T1/SKU-A | BOOK | Match tham chiếu của T1 |
| P2 | T1/SKU-B | OFFICE | Match của T1 |
| P3 | T1/SKU-A | BOOK | Cùng SKU với P1 nhưng **giao dịch độc lập** |
| P4 | T2/SKU-A | DEVICE | Không lấy BOOK của T1 |
| P5 | T1/SKU-C | `null` | LEFT JOIN giữ bản ghi không có reference |

Kết quả có **5 dòng LEFT JOIN**, **4 dòng INNER JOIN**. Tổng `amountCents` của tất cả dòng LEFT JOIN là `7.700`, còn tổng của 4 dòng có match là `7.000`. Hai chiến lược join phải cho kết quả tương đương về nội dung và cardinality; **thứ tự trả dòng không được giả định giống nhau**.

## 2. Chốt ngữ nghĩa trước khi chọn execution plan

Trước khi tối ưu mạng, xác nhận:

| Câu hỏi | Điều phải khai báo |
|---|---|
| **Join key là gì?** | `(tenantId, sku)`, có chuẩn hóa case, khoảng trắng và phiên bản khóa không? |
| **Loại join?** | INNER, LEFT, RIGHT, FULL, SEMI, ANTI hay temporal/as-of? |
| **Cardinality?** | Reference có đúng một dòng/key hay cho phép nhiều match? |
| **Null có match không?** | SQL equality thông thường: `NULL = NULL` không được coi true |
| **Snapshot?** | Cùng phiên bản Catalog nào trên mọi worker; bản đang đổi có được join trực tiếp không? |
| **Thời gian?** | Category tại hiện tại hay có hiệu lực **tại event-time** của giao dịch? |
| **Grain đầu ra?** | Một dòng/purchase, một dòng/match, hay một kết quả aggregate? |
| **Replay và update?** | `purchaseId`/`eventId` ổn định không; CDC update/delete có revision không? |
| **Lỗi dữ liệu?** | Duplicate dimension key, missing reference, malformed key và conflict xử lý thế nào? |

**Không chọn plan dựa riêng vào tên bảng “small”.** Một dimension nhìn có 10.000 hàng nhưng mỗi hàng chứa JSON vài MB vẫn có thể quá lớn để broadcast. Ngược lại, một bảng nhiều triệu hàng đã được lọc thành vài nghìn khóa tham chiếu hợp lệ có thể broadcast được, nếu ước lượng vật lý chính xác và nằm trong ngân sách.

### Khóa tổng hợp phải có namespace

Trong ví dụ, `T1/SKU-A` và `T2/SKU-A` là **hai khóa khác nhau**. Nếu chỉ hash/join theo `sku`, P4 có thể lấy nhầm `BOOK` từ T1 hoặc sinh **hai match** từ T1 và T2. Nên định nghĩa một kiểu khóa chuẩn như `JoinKey(tenantId, sku)`. Các worker phải dùng **cùng logic chuẩn hóa và cùng trường khóa**, không để một phía chuyển thành chữ hoa còn phía kia giữ chữ thường.

## 3. Partitioned join: đưa hai phía về cùng owner

**Co-partitioning** nghĩa là mọi bản ghi của hai phía có cùng khóa join đều được đặt trên **cùng một partition logic**, dùng một hàm phân vùng nhất quán.

\[
p(k)=\operatorname{floorMod}(h(k),N)
\]

với `k` là khóa join chuẩn hóa, `h` là hàm hash đã được chọn và `N` là số partition. Mỗi worker xử lý một hoặc nhiều partition; ánh xạ partition logic → worker có thể thay đổi khi rescale.

```text
Purchases (nhiều nút)                 Catalog (nhiều nút)
       |                                     |
       v                                     v
 hash(tenantId,sku)                     hash(tenantId,sku)
       |                                     |
       +-------------- SHUFFLE --------------+
                      |
       +--------------+--------------+
       |              |              |
   Partition 0     Partition 1    Partition 2
    P, C keys       P, C keys      P, C keys
       |              |              |
    local join      local join     local join
       +--------------+--------------+
                      |
                    output
```

### Các bước thực thi cơ bản

1. **Chuẩn hóa và validate khóa** ở hai phía theo cùng schema, tenant và collation.
2. **Xác định partition bằng cùng hàm** `p(k)`. Nếu nguồn đã co-partition đúng contract, có thể bỏ qua hoặc giảm shuffle.
3. **Trao đổi qua mạng** các record không nằm đúng partition.
4. Tại mỗi partition, chọn một phía để **build hash index**, phía còn lại làm **probe**.
5. Phát đúng số match theo loại join; với LEFT JOIN, record trái không match vẫn phát một hàng với trường phải thiếu.
6. Nếu downstream cần tổng theo một **khóa khác**, có thể phải repartition thêm để aggregate đúng.

### Vì sao phân vùng hai phía cùng key là đủ?

Với mọi cặp `(l,r)` thỏa `key(l)=key(r)=k`, hai phía được gửi tới cùng `p(k)`. Như vậy **mọi cặp có thể match đều gặp nhau** trong một owner, miễn là không bỏ rơi bản ghi khi trao đổi, không đổi version hàm hash giữa chừng và key normalization giống nhau.

Điều này không làm biến mất phép kiểm **uniqueness/cardinality** của bảng tham chiếu. Nếu có ba bản catalog cùng key hợp lệ trong join N:M, một giao dịch có thể sinh ba dòng kết quả tại partition tương ứng.

### Khi nào partitioned join thuận lợi?

- Hai phía đều lớn, không đủ RAM để nhân bản một phía tới mọi worker.
- Cần join N:M hoặc outer join mà cả hai phía đều phải xác định matched/unmatched trên toàn dữ liệu.
- Đầu vào đã chia theo cùng key, cùng số partition và contract hashing: tận dụng **co-location**, tiết kiệm shuffle.
- Xử lý streaming keyed state, nhiều sự kiện trên cả hai phía cần chờ nhau theo event-time.
- Có thể spill hash index hoặc dùng sort-merge/external join khi một partition không vừa RAM.

**Giới hạn:** một khóa rất nóng **không thể được chia tùy tiện giữa nhiều partition** nếu một worker phải thấy mọi cặp match của khóa ấy. Cần xử lý skew riêng, không chỉ tăng số worker.

## 4. Broadcast join: phát bảng nhỏ tới các nút giữ dữ liệu lớn

Khi bảng `Catalog` đủ nhỏ, có thể phát **cùng một snapshot đã xác nhận** cho mọi worker xử lý `Purchases`:

```text
                         Catalog snapshot v1
                                |
                     broadcast / replication
               +----------------+----------------+
               |                |                |
           Worker A         Worker B         Worker C
           Catalog v1       Catalog v1       Catalog v1
           P1, P4           P2, P3           P5
               |                |                |
          local lookup      local lookup     local lookup
               +----------------+----------------+
                                |
                              output
```

Mỗi worker dựng `Map<JoinKey, CatalogRow>` cục bộ và tra các fact đang có. Các bản ghi lớn **không cần bị repartition theo join key** chỉ để ghép với catalog v1.

### Điều kiện quan trọng

1. **Bảng broadcast phải vừa bộ nhớ của từng worker** sau khi deserialize, tạo hash index và giữ cùng các state khác. Kích thước file nén không phải kích thước Java heap thực tế.
2. Worker phải nhận **cùng snapshot/version có ý nghĩa nghiệp vụ**. Nếu A dùng v1 còn B dùng v2, cùng một purchase có thể được phân loại khác nhau tùy nút.
3. Khóa lookup phải có **ngữ nghĩa đúng**. Nếu nghiệp vụ cho phép N:M, không được ép bảng nhỏ vào `Map<Key,SingleValue>` và làm mất các match khác.
4. Với LEFT JOIN mà **bảng lớn ở phía trái**, mỗi fact có thể kiểm local reference để phát matched hoặc unmatched. Nhưng RIGHT/FULL JOIN có những yêu cầu bổ sung sẽ giải thích ở mục 11.
5. Mọi worker phải có xử lý khi snapshot không tải được, checksum/version sai, thiếu key, hoặc bảng dimension lớn hơn hạn mức.

### Broadcast không đồng nghĩa lưu bản tham chiếu mãi mãi

Nếu Catalog thay đổi liên tục, mỗi bản broadcast cần lifecycle: build, kiểm schema và checksum, công bố version mới, chuyển giao atomically ở mốc hợp đồng, dọn version cũ khi không còn sự kiện cần dùng. Đừng để mỗi task âm thầm đọc “latest reference” tại thời điểm khác nhau trong cùng một batch snapshot.

### Khi nào broadcast thường hữu ích?

- Fact rất lớn, reference sau lọc thật sự nhỏ.
- Fact đang ở các partition khác nhau và shuffle fact sẽ tốn nhiều băng thông.
- Join thiên về **N:1 enrichment**, mỗi fact tra một reference duy nhất.
- Bảng tham chiếu đã chốt hoặc có snapshot/version có thể phát nhất quán.
- RAM đủ cho **mỗi** bản sao, kể cả khi worker xử lý nhiều job đồng thời.

## 5. So sánh chi phí dữ liệu di chuyển và RAM

Đặt:

- `F` = số byte fact cần xử lý.
- `D` = số byte dimension sau lọc và chuẩn hóa.
- `W` = số worker nhận bản broadcast.
- `S` = số byte phải trao đổi khi shuffle hai phía theo key.
- `H(D)` = dung lượng thực của hash index sau khi giải mã và tạo object trong RAM; có thể lớn hơn `D`.

Một cách hình dung **chi phí mạng**:

\[
\text{Partitioned join: } C_{\text{network}}\approx S
\]

\[
\text{Broadcast join: } C_{\text{network}}\approx (W-1)D
\]

Công thức broadcast là **mô hình đơn giản** giả định có một bản dimension sẵn và cần gửi thêm `W-1` bản; chi phí thực phụ thuộc topology, multicast/tree broadcast, caching, placement, compression và việc snapshot dimension đã có ở đâu. Với partitioned join, `S` có thể **gần bằng 0** nếu cả hai phía đã co-partition; cũng có thể gần `F+D` nếu phải di chuyển hầu hết record. Vì vậy không lấy công thức đơn giản làm cam kết băng thông thực tế.

### Ví dụ định lượng

Giả sử:

| Đại lượng | Giá trị giả định |
|---|---:|
| Fact `F` | 1 TiB |
| Dimension `D` sau lọc | 50 MiB |
| Số worker `W` | 16 |
| Dimension broadcast cần tạo thêm | 15 bản |

Với giả định đơn giản trên, lượng dữ liệu dimension phải truyền thêm khoảng `15 × 50 MiB = 750 MiB`. Nếu fact đã nằm rải trên 16 worker, broadcast có thể tránh việc di chuyển phần lớn **1 TiB fact**. Tuy nhiên, **mỗi worker** cần đủ RAM cho hash index dimension và các dữ liệu khác. Nếu hash index sau deserialize tiêu tốn 180 MiB/worker, tổng RAM của 16 bản sao là khoảng 2.880 MiB; đây là **ước tính ví dụ**, không phải tỉ lệ overhead cố định cho Java.

Ngược lại, nếu cả Fact và Catalog đã **co-partition** theo `(tenantId,sku)`, shuffle có thể rất ít; broadcast lại gửi thêm các bản dimension không cần thiết. Nếu dimension sau lọc phình lên 4 GiB, phát tới 16 worker có thể gây áp lực băng thông, GC và bộ nhớ lớn hơn nhiều.

### Bảng quyết định nhanh

| Tiêu chí | Partitioned/shuffle join | Broadcast join |
|---|---|---|
| Dữ liệu di chuyển | Shuffle những record chưa đúng owner | Nhân bản bảng nhỏ tới các worker |
| RAM cho bảng build | Chia theo partition, có thể spill | Mỗi worker giữ một bản hash index |
| Hai phía đều lớn | Thường hợp lý hơn | Rủi ro cao |
| Fact cực lớn, dimension nhỏ | Có thể tốn shuffle không cần thiết | Thường hiệu quả |
| Hai phía đã co-partition | Tận dụng sẵn | Có thể broadcast dư |
| Key bị skew | Một partition/hot key có thể nghẽn | Fact ở nhiều worker, nhưng lookup/hot key vẫn cần giám sát |
| LEFT JOIN fact→dimension N:1 | Được | Thường đơn giản |
| RIGHT/FULL OUTER JOIN | Có thể xử lý unmatched tại owner | Cần phối hợp trạng thái match toàn cục |
| Dimension thay đổi liên tục | Có thể quản lý keyed state/changelog | Cần protocol snapshot/version và refresh |
| Chi phí lỗi/restart | Shuffle/state có thể cần phục hồi | Mọi worker có thể phải nạp lại dimension |

**Optimizer** có thể dựa trên thống kê, kích thước sau lọc, phân phối key, memory budget, thứ tự join và state hiện tại để chọn chiến lược. Thống kê thiếu hoặc lỗi thời có thể khiến chọn broadcast cho bảng quá lớn; production nên có guard/fallback khi build vượt ngân sách, không OOM rồi mất quyền retry.

## 6. Java 17: mô phỏng hai chiến lược với cùng một hợp đồng

Phần này viết **một lớp Java 17 hoàn chỉnh có thể biên dịch** bằng standard library. Dữ liệu đầu vào chứa các `Purchase` và `Catalog` dạng immutable record; join dùng `JoinKey(tenantId, sku)` để tránh trộn tenant. Snapshot Catalog được định danh bằng `snapshotId="catalog-v1"`.

Hai hàm:

- `partitionedLeftJoin`: hash-partition **cả fact và catalog** theo cùng khóa; mỗi shard build chỉ mục catalog cục bộ rồi probe fact.
- `broadcastLeftJoin`: partition **chỉ fact** để phân công việc; với mỗi shard, dựng **một bản chỉ mục của toàn bộ catalog snapshot**.

Vì chỉ mô phỏng trong một JVM, các shard ở đây là **`List` trong RAM**, không có network, distributed owner, checkpoint hoặc durability. Bài tập chứng minh **tính tương đương về kết quả** theo cùng snapshot, không benchmark chi phí mạng thật.

### 6.1. Mô hình và thuật toán

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;
import java.util.stream.Collectors;

public final class JoinStrategiesDemo {
    private JoinStrategiesDemo() {}

    record JoinKey(String tenantId, String sku) {
        JoinKey {
            if (tenantId == null || tenantId.isBlank()
                    || sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("Invalid join key");
            }
        }
    }

    record Purchase(
        String purchaseId, JoinKey key, long amountCents
    ) {
        Purchase {
            if (purchaseId == null || purchaseId.isBlank()
                    || key == null || amountCents < 0) {
                throw new IllegalArgumentException("Invalid purchase");
            }
        }
    }

    record Catalog(
        JoinKey key, String category, String snapshotId
    ) {
        Catalog {
            if (key == null
                    || category == null || category.isBlank()
                    || snapshotId == null || snapshotId.isBlank()) {
                throw new IllegalArgumentException("Invalid catalog");
            }
        }
    }

    // category == null biểu diễn không match trong LEFT JOIN.
    record Joined(Purchase purchase, String category) {}

    private static <T> List<List<T>> partition(
            List<T> items,
            int shardCount,
            Function<T, JoinKey> keyOf) {
        if (shardCount <= 0) {
            throw new IllegalArgumentException("Invalid shard count");
        }
        Objects.requireNonNull(items, "items");
        Objects.requireNonNull(keyOf, "keyOf");

        List<List<T>> shards = new ArrayList<>();
        for (int i = 0; i < shardCount; i++) {
            shards.add(new ArrayList<>());
        }
        for (T item : items) {
            JoinKey key = Objects.requireNonNull(
                keyOf.apply(item), "missing join key"
            );
            int owner = Math.floorMod(key.hashCode(), shardCount);
            shards.get(owner).add(item);
        }
        return shards;
    }

    private static Map<JoinKey, Catalog> buildCatalogIndex(
            List<Catalog> rows, String expectedSnapshot) {
        Map<JoinKey, Catalog> index = new HashMap<>();
        for (Catalog row : rows) {
            if (!row.snapshotId().equals(expectedSnapshot)) {
                throw new IllegalStateException(
                    "Mixed catalog snapshots"
                );
            }
            Catalog previous = index.putIfAbsent(row.key(), row);
            if (previous != null) {
                // Không âm thầm chọn một trong hai bản catalog.
                throw new IllegalStateException(
                    "Duplicate catalog key: " + row.key()
                );
            }
        }
        return index;
    }

    private static List<Joined> probeLeft(
            List<Purchase> facts, Map<JoinKey, Catalog> index) {
        List<Joined> results = new ArrayList<>(facts.size());
        for (Purchase purchase : facts) {
            Catalog ref = index.get(purchase.key());
            results.add(new Joined(
                purchase, ref == null ? null : ref.category()
            ));
        }
        return results;
    }

    static List<Joined> partitionedLeftJoin(
            List<Purchase> facts, List<Catalog> dimension,
            int shards, String snapshot) {
        var factShards = partition(facts, shards, Purchase::key);
        var dimShards = partition(dimension, shards, Catalog::key);
        List<Joined> results = new ArrayList<>();
        for (int shard = 0; shard < shards; shard++) {
            var localIndex =
                buildCatalogIndex(dimShards.get(shard), snapshot);
            results.addAll(probeLeft(factShards.get(shard), localIndex));
        }
        return results;
    }

    static List<Joined> broadcastLeftJoin(
            List<Purchase> facts, List<Catalog> dimension,
            int shards, String snapshot) {
        // Shard fact chỉ để chia công việc, không shuffle dimension.
        var factShards = partition(facts, shards, Purchase::key);
        List<Joined> results = new ArrayList<>();
        for (int shard = 0; shard < shards; shard++) {
            // Mỗi worker giữ một bản index riêng của cùng snapshot.
            var replicatedIndex =
                buildCatalogIndex(dimension, snapshot);
            results.addAll(probeLeft(
                factShards.get(shard), replicatedIndex
            ));
        }
        return results;
    }

    private static Map<String, Joined> byPurchaseId(
            List<Joined> rows) {
        // Throw nếu có output trùng purchaseId trong hợp đồng N:1.
        return rows.stream().collect(Collectors.toMap(
            j -> j.purchase().purchaseId(), Function.identity()
        ));
    }

    public static void main(String[] args) {
        List<Purchase> facts = List.of(
            new Purchase("P1", new JoinKey("T1", "SKU-A"), 1000),
            new Purchase("P2", new JoinKey("T1", "SKU-B"), 2000),
            new Purchase("P3", new JoinKey("T1", "SKU-A"), 2500),
            new Purchase("P4", new JoinKey("T2", "SKU-A"), 1500),
            new Purchase("P5", new JoinKey("T1", "SKU-C"), 700)
        );
        List<Catalog> catalog = List.of(
            new Catalog(new JoinKey("T1", "SKU-A"), "BOOK", "catalog-v1"),
            new Catalog(new JoinKey("T1", "SKU-B"), "OFFICE", "catalog-v1"),
            new Catalog(new JoinKey("T2", "SKU-A"), "DEVICE", "catalog-v1")
        );

        List<Joined> shuffled =
            partitionedLeftJoin(facts, catalog, 3, "catalog-v1");
        List<Joined> broadcast =
            broadcastLeftJoin(facts, catalog, 3, "catalog-v1");

        Map<String, Joined> a = byPurchaseId(shuffled);
        Map<String, Joined> b = byPurchaseId(broadcast);
        if (!a.equals(b) || a.size() != 5
                || !"BOOK".equals(a.get("P1").category())
                || !"DEVICE".equals(a.get("P4").category())
                || a.get("P5").category() != null) {
            throw new AssertionError("Join plans disagree");
        }

        long matchedCount = shuffled.stream()
            .filter(j -> j.category() != null).count();
        long leftTotal = shuffled.stream()
            .mapToLong(j -> j.purchase().amountCents())
            .reduce(0L, Math::addExact);
        long matchedTotal = shuffled.stream()
            .filter(j -> j.category() != null)
            .mapToLong(j -> j.purchase().amountCents())
            .reduce(0L, Math::addExact);

        if (matchedCount != 4
                || leftTotal != 7700L
                || matchedTotal != 7000L) {
            throw new AssertionError("Incorrect join totals");
        }
        System.out.println("Both strategies: 5 LEFT JOIN rows");
    }
}
```

### 6.2. Tại sao ví dụ được thiết kế như vậy?

1. `JoinKey` gộp **tenant và SKU**. Hai tenant dùng cùng SKU được route theo hai khóa khác nhau; khi broadcast, lookup cũng theo khóa đầy đủ.
2. `partition(...)` dùng **một** phép hash cho fact và dimension. Với các record cùng `JoinKey`, chúng rơi vào cùng shard. `Math.floorMod` tránh giá trị âm từ `hashCode()`.
3. `buildCatalogIndex` **phát hiện** khóa dimension trùng và trộn snapshot; nó **không** âm thầm ghi đè bằng `Map.put`. Bài đang mô tả join **N:1**.
4. `probeLeft` phát một dòng cho mỗi purchase, kể cả khi không có catalog; với INNER JOIN, có thể lọc các dòng `category == null` **nếu category của bản match được bảo đảm không null**, như contract ví dụ.
5. `broadcastLeftJoin` dựng index riêng trên mỗi shard, cho thấy **chi phí lặp lại dữ liệu nhỏ**. Một engine thật có thể cache/broadcast qua network, nhưng vẫn phải có giới hạn memory và version.
6. `byPurchaseId` dùng `Collectors.toMap` để phát hiện output trùng `purchaseId` theo hợp đồng grain một dòng/purchase. Không so trực tiếp thứ tự các `List`, vì hai plan có thể thay đổi partition và thứ tự kết quả.
7. `Math.addExact` làm overflow tổng cent thành lỗi rõ ràng thay vì tạo số liệu tài chính sai.

### 6.3. Giới hạn của Java demo

- **Một JVM:** `List<List<T>>` chỉ giả lập phân vùng; không có truyền qua mạng, serialization, checkpoint, retry, worker failure hoặc nguồn thật.
- **Snapshot tĩnh:** một `catalog-v1` bất biến. Không có việc cập nhật dimension, CDC, temporal join hay lựa chọn phiên bản theo event-time.
- **N:1 reference:** nếu key catalog trùng, demo fail; không dùng cho N:M mà không đổi dữ liệu chỉ mục thành `Map<Key,List<Catalog>>`.
- **Không có null join key:** constructor từ chối khóa null/blank; production phải định nghĩa rõ xử lý `null` theo SQL hoặc API nguồn, không tự đổi null thành chuỗi `"null"`.
- **Không có dedup source:** giả định `purchaseId` xác định một giao dịch hợp lệ và input đã được kiểm replay. Mã `byPurchaseId` phát hiện output trùng nhưng không thay thế giao thức idempotency.
- **Không đo chi phí vật lý:** việc copy index vào RAM một JVM không mô phỏng băng thông shuffle/broadcast, cache, GC hay RAM mỗi worker.
- **Không có update sink:** kết quả là danh sách trong bộ nhớ; muốn ghi ra ngoài an toàn cần output key, idempotency, progress/checkpoint và xử lý lỗi.

Khi dùng framework phân tán, có thể biểu diễn ý tưởng này bằng repartition/join hoặc broadcast state/broadcast hash join tương ứng; cú pháp và bảo đảm thực tế tùy engine. Không phải một lời gọi `parallelStream()` là đã có routing, shuffle, state ownership và recovery giữa các máy.

## 7. Join 1:1, N:1 và N:M quyết định số dòng kết quả

Tối ưu join chỉ đúng nếu giữ nguyên **multiplicity** (số bản ghi match trên mỗi khóa).

| Hợp đồng | Ví dụ | Số output có thể có |
|---|---|---|
| **1:1** | Một purchase ID ghép với đúng một dòng hoàn tiền cùng ID | Tối đa một match mỗi phía |
| **N:1** | Nhiều purchase ghép một catalog theo `(tenantId,sku)` | Mỗi purchase tối đa một match |
| **1:N** | Một đơn ghép nhiều dòng chi tiết đơn hàng | Một đơn có nhiều output |
| **N:M** | Nhiều order-line ghép nhiều dòng chương trình khuyến mãi trên khóa chưa đầy đủ | Một khóa có thể tạo số cặp rất lớn |

Với equality join không có điều kiện khác, số cặp match của một khóa `k` là:

\[
J(k)=L(k)\times R(k)
\]

trong đó `L(k)` và `R(k)` là số record có khóa `k` ở mỗi phía. Nếu có 1.000 fact và 300 reference cùng key, phép join có thể tạo **300.000 output**, dù chỉ có **một** join key.

### Khóa trùng trong bảng reference có thể làm sai tổng

Giả sử `Catalog` của ví dụ vô tình có **hai** dòng `T1/SKU-A` đều match. P1 và P3 mỗi dòng ghép **hai lần**. LEFT JOIN có thể tăng từ 5 dòng lên **7 dòng**, và khi cộng `amountCents` sau join, tổng tăng thêm `1.000 + 2.500 = 3.500` cent, từ `7.700` thành `11.200` cent. Đây không phải lỗi do network hay framework; là lỗi **ràng buộc cardinality**.

Các lựa chọn đúng phụ thuộc hợp đồng:

1. Nếu Catalog phải unique, **phát hiện duplicate key**, báo lỗi và xử lý dữ liệu nguồn; không mặc nhiên “lấy dòng đầu” theo thứ tự không xác định.
2. Nếu N:M là chủ đích, lưu **`Map<Key,List<Reference>>`** hoặc cấu trúc tương đương, phát **đủ** các match; phải thiết kế output grain và fan-out limit.
3. Nếu reference có lịch sử hiệu lực, dùng điều kiện **temporal/as-of** để chọn đúng revision tại `eventTime` thay vì ghép tất cả phiên bản.
4. Nếu chỉ cần biết có reference, dùng **SEMI JOIN / EXISTS** và tránh sinh mọi cặp. Nếu cần chọn một reference, phải có tie-break theo thứ tự nguồn/hiệu lực được chứng minh.

**Không dùng `SUM(DISTINCT amountCents)` để chữa nhân đôi**: hai purchase độc lập có thể cùng số tiền. Khử trùng phải dựa trên **event identity/operation ID** hoặc sửa lại hợp đồng join, không dựa trên một scalar có thể trùng hợp hợp lệ.

### Khi nào aggregate nên làm trước join?

Nếu chỉ cần tổng tiền theo `tenantId,sku` và category là thuộc tính N:1 bất biến tại snapshot, có thể **group fact cục bộ trước**, merge partial theo khóa rồi join số nhóm nhỏ hơn với dimension:

```text
Fact rất lớn
   -> partial SUM/COUNT by (tenantId,sku)
   -> merge theo cùng khóa
   -> join với Catalog unique
   -> category aggregates
```

Cách này có thể giảm lượng bản ghi cần shuffle/join, nhưng chỉ bảo toàn ngữ nghĩa nếu **join cardinality, filter và grain** cho phép. Ví dụ, nếu filter phụ thuộc từng event-time hay reference có nhiều version, không được gộp theo SKU rồi làm mất thông tin cần chọn đúng bản tham chiếu. Với AVG, cần merge `(sum,count)`, không cộng hoặc lấy trung bình tùy ý của các trung bình.

## 8. Join key, null, normalization và phân vùng ổn định

**Các bước chuẩn hóa khóa phải giống nhau ở hai phía**. Giả sử fact có `" sku-a "` còn catalog có `"SKU-A"`; nếu quy tắc nghiệp vụ coi chúng là một SKU, hãy chuẩn hóa trước khi `hash` và trước khi `equals`. Nếu phân vùng theo giá trị gốc nhưng join theo giá trị đã chuẩn hóa, cùng key logic có thể rơi vào **hai owner khác nhau**.

Những rủi ro chính:

| Rủi ro | Hậu quả | Cách xử lý |
|---|---|---|
| Tenant thiếu trong key | Cross-tenant match, tăng fan-out, rò thông tin | Dùng composite key đúng namespace |
| Khoảng trắng/case khác nhau | Không match dù cùng SKU nghiệp vụ | Chuẩn hóa có version ở cả hai phía |
| Unicode normalization khác | Khóa nhìn giống nhưng byte khác | Contract encoding/normalization rõ |
| `null` ở SQL equality | Không match theo `=`, dù hai phía cùng null | Dùng semantics SQL hoặc null-safe equality khi được yêu cầu |
| Hash khác phiên bản/node | Hai phía có thể tới owner khác | Dùng partitioner/schema version thống nhất, có migration |
| Decimal/UUID/timestamp ép kiểu khác | Sai định danh key | Định nghĩa kiểu dữ liệu, units và canonical representation |
| Hot key có nhiều record | Một partition bị quá tải | Skew handling theo đúng semantics |

### Null là một lựa chọn ngữ nghĩa, không phải khóa giả

Theo điều kiện SQL `a = b`, nếu hai phía có `NULL` thì biểu thức so sánh thường cho `UNKNOWN`, không được tính là match. Nếu tự chuyển mọi null thành chuỗi `"NULL"` rồi hash, ta có thể ghép **tất cả record thiếu key** với nhau, gây fan-out khổng lồ và kết quả sai.

Với **INNER JOIN**, record thiếu khóa có thể được lọc theo chính sách validation. Với **LEFT JOIN**, nếu điều kiện join không match do key null, fact trái có thể vẫn phải xuất hiện với trường phải null. Nếu yêu cầu null-safe equality hoặc một giá trị “unknown” nghiệp vụ thực sự dùng chung, đó phải là một **hợp đồng khác**, được kiểm thử cụ thể.

### Không dùng hash Java làm contract phân tán mặc định

`JoinStrategiesDemo` dùng `JoinKey.hashCode()` để minh họa. Một hệ thống thật cần **partitioner ổn định được version hóa**, tránh phụ thuộc vào cách serialization, số partition vật lý hay thay đổi routing giữa các lần chạy. Có thể dùng số **logical key groups** cố định rồi ánh xạ chúng sang worker để rescale, nhưng việc đổi hash/key normalization vẫn cần quy trình migrate state và dữ liệu.

**Co-partitioning** không chỉ nghĩa “hai bảng cùng có 16 partition”. Hai phía phải dùng **cùng partition key, hash/partitioner version và mapping** tương thích. Nếu một phía partition theo `sku`, phía kia theo `(tenantId,sku)`, cùng số partition không đảm bảo cùng key gặp nhau.

## 9. Skew: một khóa nóng phá cân bằng dù có nhiều worker

Phép `hash(key) % N` có thể phân phối đều **số khóa** nhưng không đều **số bản ghi hoặc số byte**, nhất là khi một SKU rất phổ biến:

```text
Worker 0:  5% records
Worker 1:  7% records
Worker 2: 83% records (SKU-HOT)
Worker 3:  5% records
```

Worker 2 trở thành *straggler*: các worker khác rảnh nhưng job vẫn chờ nó. Với shuffle hash join, hot key có thể làm:

- Mỗi worker của một phía phải chờ partition hot.
- Hash index/pending buffer của một owner vượt RAM.
- Phép N:M tạo rất nhiều cặp output, không thể giải chỉ bằng tăng số partition.
- Kết quả cuối chịu **tail latency** của worker chậm nhất.

### Cách xử lý skew mà vẫn đúng ngữ nghĩa

**Với enrichment N:1** (một catalog row/key), có thể rải các fact của hot key theo nhiều subpartition/salt và **nhân bản đúng dòng reference** tương ứng tới các subpartition đó:

```text
P(key=HOT, salt=0) -> worker 0 + Catalog(HOT, salt=0)
P(key=HOT, salt=1) -> worker 1 + Catalog(HOT, salt=1)
P(key=HOT, salt=2) -> worker 2 + Catalog(HOT, salt=2)

Mỗi fact chỉ tới một salt.
Reference được phát bản sao tới mọi salt cần dùng.
```

Cách này có thể tăng song song probe mà không tạo thêm match cho mỗi fact, **nếu** routing và replication reference đúng hợp đồng. Không được tự nhân cả hai phía rồi join mọi bản sao: sẽ nhân số kết quả.

**Với N:M**, việc chia một khóa thành nhiều subpartition phức tạp hơn: mỗi cặp hợp lệ phải gặp nhau **đúng một lần**. Có thể cần kỹ thuật block/cell partitioning, replication có kiểm soát hoặc bộ ghép chuyên dụng. Dù tăng song song, **số output `L(k)×R(k)` vẫn tồn tại về mặt nghiệp vụ**; không một thuật toán partition nào làm biến mất yêu cầu phát đủ cặp nếu đặc tả muốn mọi match.

### Các lựa chọn khác

- Phát hiện heavy hitters trước bằng thống kê/tập mẫu đủ tin cậy.
- Broadcast bảng tham chiếu nhỏ để **fact giữ nguyên phân phối hiện tại**, tránh ép toàn bộ hot SKU về một nút.
- Local pre-aggregate trước shuffle nếu phép tổng và join semantics cho phép.
- Cấp tài nguyên riêng/giới hạn output-in-flight cho key nóng.
- Hash repartition thêm theo khóa thứ cấp **chỉ nếu** điều kiện join vẫn đúng.
- Spill/external sort để tránh OOM khi một partition lớn hơn RAM.

Đừng chọn broadcast chỉ vì gặp skew nếu bảng tham chiếu không vừa bộ nhớ mỗi worker. Và đừng tự bỏ bớt match vì output nhiều nếu người dùng cần báo cáo chính xác.

## 10. Network shuffle, memory budget và chiến lược spill

Một join phân tán thường tiêu tốn **nhiều loại tài nguyên cùng lúc**:

| Tài nguyên | Partitioned join | Broadcast join |
|---|---|---|
| Network | Shuffle hai phía nếu chưa co-partition | Replicate dimension và refresh khi cần |
| Heap/state | Hash index cục bộ, buffer input, output | Bản copy dimension + index **trên mỗi worker** |
| CPU | Hash, serialize, deserialize, build/probe | Build index lặp lại, probe local |
| Disk | Shuffle spill, external join hoặc backend state | Cache/broadcast spill nếu engine hỗ trợ |
| Checkpoint | State/keyed buffers, source positions | Reference snapshot/version và state local |
| Latency | Bị ảnh hưởng bởi exchange và straggler | Có thể giảm network fact, nhưng chờ broadcast barrier |

Giả sử worker có **2 GiB RAM khả dụng cho operator**, hash index broadcast sau deserialize tốn **1,7 GiB**, còn fact buffers, join output và runtime cần khoảng **0,6 GiB**. Tổng dự kiến **2,3 GiB** vượt ngân sách, dù file dimension tải xuống chỉ 500 MiB. Lựa chọn broadcast là không an toàn nếu không có cơ chế spill/thay plan đáng tin.

### Đặt quota theo nhiều chiều

- `maxDimensionBytes` trước và sau deserialize.
- `maxHashIndexEntries`, `maxJoinStateBytes` và `maxPendingPerKey`.
- `maxShuffleBytesInFlight`, `maxNetworkRequests` và buffer receive.
- `maxOutputRowsInFlight` và `maxOutputBytesInFlight` do fan-out.
- `maxConcurrentBuilds` khi worker chạy nhiều join/query cùng lúc.
- `maxRetryAttempts` và giới hạn tuổi của chunk thất bại.

**Bytes trên đĩa và bytes trong heap không bằng nhau.** Java object, buckets của `HashMap`, metadata và garbage collection tạo overhead; hãy benchmark trên dữ liệu thật và có headroom. Việc spill còn cần kiểm dung lượng đĩa, băng thông I/O, file tạm được dọn sau failure và khả năng retry không mất record.

### Nếu broadcast vượt hạn mức giữa chừng

Một runtime có thể chuyển sang shuffle plan khi dimension lớn hơn dự kiến **nếu nó hỗ trợ adaptive join an toàn và có ranh giới rollback/commit rõ**. Không được chạy nửa output bằng broadcast rồi chuyển shuffle và append lại toàn bộ mà không có idempotency; có thể sinh output trùng. Khi không có adaptive fallback an toàn, hãy fail sớm, phát metric và thực hiện retry với plan khác trên cùng snapshot.

## 11. INNER/LEFT đơn giản hơn RIGHT/FULL với broadcast

Với **LEFT JOIN** từ Purchases (bảng lớn) sang Catalog (bảng nhỏ), từng worker giữ purchase và có **toàn bộ** catalog snapshot. Nó có thể quyết định một purchase không match ngay tại node đó, vì kiểm trên đầy đủ bảng phải.

Với **RIGHT OUTER JOIN** hoặc **FULL OUTER JOIN**, phải biết một dòng Catalog có **match ở bất kỳ worker nào** hay không. Nếu mỗi worker tự nhìn các purchase **cục bộ** rồi phát những catalog key “chưa match”, cùng một catalog có thể:

- Được match trên worker A.
- Được worker B và C phát nhầm là **unmatched reference**.
- Tạo **nhiều dòng sai** cho cùng dòng bảng nhỏ.

Ví dụ:

```text
Catalog key T1/SKU-A broadcast tới A, B, C
P1 với T1/SKU-A chỉ ở worker A

Worker A: T1/SKU-A matched.
Worker B: không thấy P1 -> tưởng unmatched (SAI nếu phát ngay).
Worker C: không thấy P1 -> tưởng unmatched (SAI nếu phát ngay).
```

**Giải pháp:** đối với RIGHT/FULL JOIN, cần một cơ chế **hợp nhất dấu matched toàn cục** theo catalog key/row identity rồi chỉ phát unmatched sau barrier/commit, hoặc chọn **partitioned outer join** để mỗi khóa có một owner xác định. Với N:M, cần dấu matched theo **row identity** nếu có nhiều dòng reference cùng khóa, không chỉ theo key.

| Join type | Broadcast fact lớn + dimension nhỏ | Điều kiện lưu ý |
|---|---|---|
| INNER | Thuận lợi | Chỉ phát những match đúng |
| LEFT, fact là bên trái | Thuận lợi | Catalog copy phải đầy đủ và đúng version |
| SEMI/EXISTS | Thuận lợi | Chỉ cần biết tồn tại match, không phát mọi cặp |
| LEFT ANTI | Thuận lợi | Không có match trong snapshot đầy đủ |
| RIGHT / FULL | Cần phối hợp toàn cục | Không để từng worker tự phát unmatched dimension |
| Temporal/as-of | Có thể, nếu dimension nhỏ | Index nhiều version và event-time rules rõ |

Không phải mọi engine đều hỗ trợ mọi join type trong broadcast mode; một optimizer có thể từ chối hoặc đổi plan vì lý do ngữ nghĩa. **Plan hint không được dùng để cưỡng ép một execution plan sai.**

### Filter sau LEFT JOIN có thể đổi ngữ nghĩa

Đoạn SQL:

```sql
SELECT p.purchase_id, c.category
FROM purchases p
LEFT JOIN catalog c ON p.tenant_id = c.tenant_id
                   AND p.sku = c.sku
WHERE c.category = 'BOOK';
```

đã loại các dòng `category IS NULL` nên không còn giữ đầy đủ unmatched facts. Nếu muốn giữ unmatched nhưng chỉ cho catalog `BOOK` match, điều kiện có thể thuộc `ON`, tùy mục tiêu nghiệp vụ:

```sql
SELECT p.purchase_id, c.category
FROM purchases p
LEFT JOIN catalog c ON p.tenant_id = c.tenant_id
                   AND p.sku = c.sku
                   AND c.category = 'BOOK';
```

Đừng quy lỗi “LEFT JOIN làm mất P5” cho cơ chế broadcast nếu thực tế SQL filter sau join đã loại nó. Các phép push-down/filter và join reorder cũng phải bảo toàn ngữ nghĩa outer join.

## 12. Bảng tham chiếu thay đổi: snapshot, phiên bản và temporal join

Một Catalog ở ví dụ là **snapshot bất biến `catalog-v1`**. Trong vận hành, bảng tham chiếu có thể được cập nhật do đổi tên sản phẩm, ngành hàng, trạng thái bán, giá hay tenant rule. Cần phân biệt ba nhu cầu:

| Nhu cầu | Hợp đồng đúng |
|---|---|
| **Batch chốt tại mốc T** | Mọi worker join với **cùng snapshot/catalog version** tương ứng mốc T |
| **Luồng làm giàu bằng trạng thái mới nhất** | Định nghĩa mốc chuyển version/commit của update và quyền replay |
| **Temporal/as-of join** | Chọn reference có hiệu lực tại `eventTime`/effective time của từng fact |

Ví dụ Catalog có lịch sử:

```text
T1/SKU-A:
  category=BOOK,  validFrom=2026-01-01, validTo=2026-07-01
  category=MEDIA, validFrom=2026-07-01, validTo=+infinity

Purchase P1: eventTime=2026-06-01 -> BOOK
Purchase P2: eventTime=2026-09-01 -> MEDIA
```

Nếu chỉ broadcast hàng mới nhất `MEDIA` và join mọi purchase lịch sử, P1 sẽ bị phân loại sai. Cần **chỉ mục versioned reference** và chọn một khoảng hiệu lực thỏa `validFrom <= eventTime < validTo`, hoặc tái dựng snapshot as-of theo hợp đồng. Các khoảng hiệu lực không được chồng lấn nếu contract yêu cầu N:1 tại mỗi thời điểm; nếu chồng lấn, phải báo conflict hay cho phép N:M một cách tường minh.

### Chuyển snapshot broadcast an toàn

Một giao thức khái niệm:

```text
Coordinator chuẩn bị Catalog v2
  |
  +-> kiểm schema, keys, duplicates, checksum
  +-> tải v2 tới tất cả worker cần dùng
  +-> worker xác nhận v2 đã sẵn sàng
  |
  +-> công bố activation boundary / epoch v2
  |
  +-> facts sau boundary dùng v2 theo contract
  +-> facts trước boundary/replay dùng version thích hợp
  |
  +-> dọn v1 khi không còn event cần join bằng v1
```

**Không mặc định** rằng A chuyển sang v2 trong khi B còn v1 là chấp nhận được. Nếu output cần tái lập, phải lưu `catalogSnapshotId` hoặc version ở kết quả/metadata checkpoint và có thể phục hồi bản tham chiếu đã dùng. Activation boundary có thể là transaction offset, epoch hoặc snapshot cutoff, **không nhất thiết là đồng hồ máy**.

### CDC và update/delete

Khi dimension được cập nhật qua CDC, bản revision 3 có thể tới trước revision 2; DELETE cũng có thể được giao lại. Nếu materialize latest reference, cần `(entityKey,revision)`, version guard và tombstone tương ứng. Với delta/patch cần giữ thứ tự cần thiết hoặc replay phần thiếu. Broadcast một map reference không thể tự giải quyết replay, out-of-order changelog hay temporal correction.

### Khi lịch sử thay đổi làm output cũ cần sửa

Một cập nhật hồi tố có thể làm những purchase đã join tuần trước cần đổi category và các aggregate theo category cũ/mới phải được **bù trừ**:

```text
old contribution: category=BOOK, amount=1000
new contribution: category=MEDIA, amount=1000

sum[BOOK]  -= 1000
sum[MEDIA] += 1000
```

Cần giữ before-image/provenance hoặc có đường backfill để tái tính; không chỉ ghi đè bản category hiện tại rồi để tổng lịch sử tự sửa. Việc chọn broadcast hay partitioned **không thay thế** chính sách historical correction.

## 13. Batch, stream–table join và stream–stream join không giống nhau

Một từ “join” nhưng ba bối cảnh có cách giữ dữ liệu khác nhau.

### 13.1. Batch hữu hạn trên snapshot đã chốt

Với batch, cả Fact và Catalog có ranh giới hữu hạn. Có thể:

1. Chốt `factSnapshotId` và `catalogSnapshotId`.
2. Ước lượng fact/dimension sau filter và phân phối key.
3. Chọn broadcast hoặc repartition/sort-merge.
4. Join toàn bộ snapshot, đối soát output/missing/duplicate.
5. Publish kết quả của run khi mọi partition đã hoàn thành và được xác nhận.

Nếu một partition thất bại, task có thể chạy lại trên **cùng snapshot/version**; output cần khóa ổn định để không append hai lần cùng partition. Với kết quả lớn, có thể ghi staging per-partition rồi publish manifest sau khi tất cả hoàn tất.

### 13.2. Stream–table enrichment

Một luồng `Purchases` liên tục ghép vào Catalog ít thay đổi:

```text
Purchase stream -> [worker giữ Catalog snapshot] -> enriched events
                            ^
                       broadcast vN
```

Broadcast table phù hợp khi reference nhỏ. Nhưng cần khai báo **event được ghép với phiên bản nào** khi vN đổi sang vN+1. Có thể chọn processing-time lookup “đọc reference hiện tại” hoặc event-time/as-of lookup; hai cách **không cùng ngữ nghĩa**.

Nếu một event được replay sau khi Catalog đổi, nhưng lần chạy lại dùng reference mới, output có thể khác. Cần version pinning, materialized temporal state hoặc policy tái tính/correction đã xác nhận.

### 13.3. Stream–stream join

Hai luồng event đều phát liên tục và có thể đến sai thứ tự:

```text
Orders stream --\
                 +--> partition by orderId --> keyed join state
Payments stream-/
```

Ở đây không có “bảng phải nhỏ và tĩnh” mặc định để broadcast. Join thường giữ **pending state cả hai phía** theo join key và điều kiện thời gian. Nếu Order lúc 10:02 tới sau Payment lúc 10:03, operator vẫn phải ghép nếu chúng còn trong interval cho phép.

Ví dụ hợp đồng:

\[
t_{\mathrm{order}}\le t_{\mathrm{payment}}
<t_{\mathrm{order}}+10\text{ phút}.
\]

Để dọn một Order chưa match, cần xét watermark/progress của **Payment** và allowed lateness; để dọn một Payment đang chờ, cần xét watermark/progress của **Order** theo khoảng đối xứng phù hợp. **Watermark của worker nhận nhanh không chứng minh phía còn lại đã xong.** Với LEFT/OUTER JOIN, phát unmatched quá sớm có thể đòi retraction khi match đến muộn.

### Broadcast state trong streaming

Một số engine có **broadcast state** để gửi các thay đổi reference đến mọi worker. Đây không hoàn toàn giống **broadcast hash join trên snapshot batch**:

- Reference state được cập nhật qua event/CDC, không chỉ dựng một lần.
- Các worker có thể nhận update và fact **xen kẽ**; phải xác định thứ tự xử lý, version và activation boundary.
- Broadcast events cũng có thể replay, bị thiếu hoặc arrive out-of-order; state cần checkpoint và dedup/version guard.
- Khi phát lại output, phải biết reference version đã tham gia join để tái lập hoặc bù trừ.

**Không suy luận** rằng broadcast một change stream tự tạo bản snapshot nhất quán toàn cluster. Cần semantics cụ thể của runtime về checkpoint, state update và thứ tự.

## 14. Shuffle, owner và rescale: đúng dữ liệu còn phải đúng trạng thái

Một distributed keyed join có thể có các **logical partitions/key groups** độc lập với số worker vật lý:

```text
joinKey -> stable hash -> logical partition 17
                                  |
                      owner assignment epoch 10
                                  |
                               Worker A

rescale / rebalance:
logical partition 17 -> owner assignment epoch 11 -> Worker B
```

Khi chuyển owner:

- Chuyển hoặc restore **hash index, pending join state, dedup markers, version và timers** liên quan.
- Bàn giao tiến độ nguồn/offset và các output đã commit hoặc đang pending.
- Ngăn worker cũ ghi kết quả từ epoch cũ sau khi owner mới hoạt động (**fencing**).
- Bảo đảm tất cả record của cùng key vẫn được xử lý trong cùng miền state sau mapping mới.

Nếu hai worker cùng tin mình là owner của một partition, chúng có thể phát hai output hoặc sử dụng hai bản reference khác nhau. `HashMap` cục bộ không bảo vệ chống split-brain. Có thể cần coordinator có epoch, lease, state store/sink hỗ trợ conditional write và checkpoint barrier theo runtime.

### Bản ghi đến sai thứ tự khi repartition

Shuffle không tự xếp event theo **event-time** hay **revision**. Nếu một entity phát v3 rồi v2, chúng gặp cùng owner nhưng owner vẫn phải dùng revision/commit position để chọn trạng thái đúng. Với patch/delta không giao hoán, cần xác định sequence/gap, buffering và replay. Với after-image đầy đủ, version guard ngăn update cũ ghi đè state mới.

### Đồng thời giữa nhiều join owner

Các key khác nhau có thể xử lý song song, nhưng:

- Khi downstream group theo **category** (khác join key), nhiều worker sẽ tạo partial results cho cùng category; cần bước merge/repartition đúng.
- Nếu một transaction cập nhật hai key có invariant chung, partition theo key riêng không tạo transaction giữa hai key.
- Khi dimension broadcast, mỗi worker có bản sao chỉ **đọc** theo snapshot; update version nên đi qua cơ chế chuyển quyền công bố/activation, không để mỗi thread sửa object mutable chia sẻ tùy ý.

Một chương trình dùng `parallelStream()` trên một `List` có thể tăng parallelism **trong một JVM** nhưng không tạo shuffle network, partition ownership, checkpoint hay fencing giữa các máy.

## 15. Checkpoint, sink và phép join chạy lại sau lỗi

Giả sử task của partition 4 đã join 100.000 purchases và ghi kết quả; task gặp lỗi **sau khi sink commit nhưng trước khi checkpoint nguồn**:

```text
Read partition 4, batch B
  -> join với Catalog v1
  -> sink commit enriched rows của B
  -> CRASH trước commit offset/checkpoint

Restart:
  -> đọc lại B
  -> join lại với Catalog v1
  -> thử ghi lại output B
```

Nếu sink append vô điều kiện, mỗi purchase có thể có hai hàng. Nếu batch được replay với Catalog v2 thay vì v1, cùng một khóa output còn có thể có **nội dung khác**, dẫn đến update lặng lẽ sai. Cần thiết kế **cả hai**: output idempotency và version pinning/correction policy.

### Khóa idempotency và xác nhận đầu ra

Một hợp đồng cho enriched output N:1 có thể dùng:

```text
businessKey = (sourceId, purchaseId)
sourceVersion = purchaseRevision hoặc stable eventId
referenceVersion = catalogSnapshotId (khi cần reproducibility)
outputSchemaVersion = transformVersion
output = (businessKey, sourceVersion, referenceVersion,
          category, amountCents, ...)
```

Cần quyết định:

- **Replay cùng run/version:** ghi cùng output một lần có hiệu lực, conflict nếu payload khác mà không có giải thích hợp lệ.
- **Recompute run mới:** thay thế output cũ theo version hoặc publish một snapshot/run mới; không append như giao dịch độc lập.
- **CDC update/delete:** retract/UPSERT theo entity version, không tự cộng lại sau-image.
- **Join N:M:** output key phải phân biệt **cặp match** hoặc grain được chọn; chỉ `purchaseId` là không đủ nếu một purchase có nhiều match hợp lệ.

### Bất biến checkpoint

Checkpoint không được vượt những input mà output tương ứng hoặc nhánh lỗi bắt buộc chưa được xử lý an toàn. Với nhiều partition, có thể cần **vector offsets** và thông tin checkpoint của keyed/broadcast state, thay vì một số duy nhất. Với batch song song, chỉ nâng **contiguous confirmed frontier** khi toàn bộ chunk trước ranh giới đều có kết quả được xác nhận.

Một số hệ hỗ trợ transaction kết hợp state, offset và sink; một số chỉ hỗ trợ at-least-once rồi yêu cầu idempotent sink. **Không tự tuyên bố exactly-once end-to-end** chỉ vì đã dùng một phép join phân tán hay một state backend có checkpoint.

### Cửa sổ lỗi điển hình

| Điểm lỗi | Rủi ro | Phục hồi an toàn |
|---|---|---|
| Trước shuffle | Input chưa đến đúng owner | Replay từ source position đã lưu |
| Trong network exchange | Một số partition nhận thiếu hoặc lặp | Exchange protocol/replay có key và barrier |
| Sau build index trong RAM | Mất index khi worker chết | Dựng lại từ snapshot đúng version hoặc restore state |
| Sau join, trước sink | Output mới nằm trong RAM | Replay và tính lại theo snapshot/state nhất quán |
| Sink commit, checkpoint chưa lưu | Duplicate output khi replay | Upsert/idempotency/transaction |
| Commit outcome không rõ | Timeout nhưng remote có thể đã ghi | Tra commit marker hoặc retry idempotent |
| Rescale khi state pending | Event ở owner cũ và owner mới | Fencing + restore checkpoint/state/offset |
| Chuyển Catalog v1→v2 giữa replay | Output không tái lập | Version pinning hoặc correction path rõ |

## 16. Backpressure và xử lý lỗi khi join không theo kịp

Một join có thể nghẽn ở bước network shuffle, build dimension index, probe, phát output hoặc ghi sink. Chỉ tăng worker không nhất thiết giải quyết: có thể bị hot key, thiếu băng thông hoặc dimension build quá lớn.

```text
Source ----> [bounded repartition queue] ----> join owner
                  ^                            |
                  |                            v
           backpressure upstream      [bounded output buffer]
                                               |
                                               v
                                         sink commit
                                               |
                                               v
                                           checkpoint
```

### Chính sách khi đạt giới hạn

| Điều kiện | Hành động phù hợp | Hành động nguy hiểm |
|---|---|---|
| Shuffle queue đầy | Pause nguồn, giới hạn in-flight, retry/batch bền | Drop record rồi commit offset |
| Broadcast dimension vượt RAM | Fail sớm, chuyển plan nếu có rollback, spill có giới hạn | OOM rồi ghi một phần output như hoàn chỉnh |
| Một key tạo quá nhiều match | Stream output từng lô, backpressure và quota bytes | Cắt bừa số match mà vẫn báo chính xác |
| Missing reference | LEFT JOIN null/side output hoặc retry theo policy | Dùng catalog khác tenant |
| Hai reference cùng key khi N:1 | Quarantine/fail, điều tra nguồn | Lấy ngẫu nhiên bản đầu/cuối |
| Snapshot khác version giữa workers | Barrier/retry trên cùng snapshot | Trộn output giữa v1 và v2 không metadata |
| Sink timeout không rõ commit | Tra marker/retry theo stable key | Append lại không có idempotency |
| Worker/partition mất tiến độ | Restore state và offset theo protocol | Khởi động map rỗng và nhận replay như mới |

**Backpressure không tự biến queue RAM thành bền vững.** Nếu source đã ack trước khi dữ liệu được tiếp nhận bền, crash vẫn có thể làm mất input. Quyền sở hữu retry chỉ được chuyển từ nguồn sang stage khác khi giao thức handoff bảo đảm điều ấy.

### Khi join phải đợi reference

Với stream–table enrichment, có thể chọn bỏ unmatched qua LEFT JOIN hoặc **chờ Catalog xuất hiện** nếu nghiệp vụ yêu cầu reference bắt buộc. Nếu chờ, cần:

- Giới hạn số pending theo key, bytes và thời gian.
- Deadline theo processing-time hoặc watermark/event-time tùy ngữ nghĩa.
- Xác định cách phát unmatched/quarantine khi hết hạn.
- Checkpoint pending state để crash không làm mất record.
- Xử lý reference đến muộn bằng update/retraction nếu output trước đó đã công bố.

Không tự biến mọi missing reference thành “lỗi tạm thời” rồi giữ dữ liệu vô hạn; cũng không tự drop khi deadline hết nếu hợp đồng yêu cầu đối soát.

## 17. Bảo mật và quyền truy cập trong broadcast

Phát một bảng nhỏ tới **mọi worker** là một quyết định **phân phối dữ liệu**, không chỉ tối ưu tốc độ. Bảng tham chiếu có thể chứa giá nội bộ, thuộc tính khách hàng hoặc dữ liệu riêng của tenant.

Các biện pháp cần cân nhắc:

- **Giới hạn phạm vi broadcast:** chỉ những worker/job/tenant cần thiết, theo đúng quyền truy cập.
- **Projection và filter trước broadcast:** chỉ gửi cột/khóa cần cho join; không phát toàn bộ row chứa thông tin nhạy cảm không liên quan.
- **Tenant-aware key và authorization:** `tenantId` trong join key bảo vệ khỏi ghép nhầm nhưng **không thay thế access control** khi worker có khả năng đọc mọi tenant.
- **Mã hóa và bảo vệ dữ liệu trung gian:** kênh shuffle/broadcast, storage/cache/checkpoint phù hợp môi trường.
- **Thu hồi phiên bản và cleanup:** dọn broadcast cache/snapshot cũ theo chính sách retention; không để dữ liệu nhạy cảm còn ở worker không còn quyền sử dụng.
- **Log/metrics tối thiểu:** tránh in cả payload nhạy cảm hoặc từng ID khách hàng làm metric label có cardinality rất lớn.

Một broadcast join nhanh nhưng mở rộng quyền truy cập trái phép **không** phải một tối ưu chấp nhận được.

## 18. Đo đạc và chọn chiến lược dựa trên dữ liệu thật

Không benchmark chỉ bằng tổng thời gian chạy của hai `List` trong một JVM rồi kết luận broadcast luôn nhanh. Muốn so trên cluster cần đo theo từng stage:

| Metric | Mục đích |
|---|---|
| `fact_rows` / `fact_bytes` sau filter | Kích thước fact thật sự đi vào join |
| `dimension_rows` / `dimension_bytes` sau filter | Ngưỡng có thể broadcast |
| `dimension_hash_index_bytes` | RAM thực mỗi bản reference sau build |
| `shuffle_bytes_sent/received` | Chi phí exchange, tránh đo mỗi tổng file |
| `broadcast_bytes_per_worker` / `broadcast_wait_time` | Chi phí replicate và barrier |
| `partition_rows_max/avg` | Skew theo số record |
| `partition_bytes_max/avg` | Skew theo bytes, phát hiện payload lớn |
| `hot_key_rows` / `hot_key_latency` | Phát hiện straggler do khóa nóng |
| `join_matches` / `unmatched_left` / `unmatched_right` | Đối soát kết quả theo loại join |
| `join_fanout_ratio` | Phát hiện nhân số dòng so với grain mong đợi |
| `spill_bytes` / `spill_io_latency` | Join vượt RAM, external processing |
| `join_output_bytes_inflight` | Rủi ro fan-out làm nghẽn sink |
| `sink_commit_rate` / `sink_ack_latency` | Đo throughput đã ghi bền |
| `checkpoint_duration` / `restore_duration` | Chi phí phục hồi/đồng bộ |
| `reference_snapshot_version` | Phát hiện worker dùng version khác |

### Quy trình benchmark hợp lý

1. Chốt **cùng một snapshot fact và catalog**, cùng chuẩn hóa khóa, filter, loại join và version của transform.
2. Chạy partitioned và broadcast ở các cấu hình worker khác nhau; đo **network, peak memory, skew, CPU, p95/p99 stage time và sink throughput**.
3. Bổ sung dữ liệu có **hot key**, reference key trùng, payload lớn, null, nhiều tenant và giá trị thời gian biên.
4. Đối soát **cùng output grain** trước khi so tốc độ; một plan bỏ unmatched sẽ có vẻ nhanh nhưng sai.
5. Thử failure: kill worker, restart từ checkpoint, rebalance trong lúc Catalog đổi version.
6. Khi thay thống kê hoặc number of workers, chạy lại capacity planning; mức “bảng nhỏ” có thể không còn nhỏ.

### Không tối ưu sai mục tiêu

Nếu downstream chỉ cần `EXISTS` hay tổng theo nhóm, đôi khi dùng **semi-join hoặc pre-aggregation** giảm dữ liệu hơn nhiều so với đổi shuffle thành broadcast. Nếu reference luôn được dùng lại ở nhiều job, **cache snapshot** có thể tiết kiệm network; nhưng cần version/retention. Nếu SQL lọc bỏ 99% dimension trước join, cần đánh giá bảng **sau filter**, không phải kích thước nguyên gốc.

## 19. Kiểm thử đúng về mặt dữ liệu và khả năng phục hồi

### Kiểm thử Java trên cùng tập dữ liệu với nhiều số shard

Có thể thêm các kiểm tra sau **bên trong `main` của `JoinStrategiesDemo`**, nơi có sẵn `facts` và `catalog`:

```java
for (int shardCount : List.of(1, 2, 3, 5, 16)) {
    var byPartition =
        partitionedLeftJoin(facts, catalog, shardCount, "catalog-v1");
    var byBroadcast =
        broadcastLeftJoin(facts, catalog, shardCount, "catalog-v1");
    if (!byPurchaseId(byPartition).equals(byPurchaseId(byBroadcast))) {
        throw new AssertionError(
            "Plan equivalence failed at shards=" + shardCount
        );
    }
}

List<Catalog> duplicateCatalog = new ArrayList<>(catalog);
duplicateCatalog.add(new Catalog(
    new JoinKey("T1", "SKU-A"), "WRONG", "catalog-v1"
));
boolean duplicateRejected = false;
try {
    broadcastLeftJoin(facts, duplicateCatalog, 3, "catalog-v1");
} catch (IllegalStateException expected) {
    duplicateRejected = true;
}
if (!duplicateRejected) {
    throw new AssertionError("N:1 duplicate reference was hidden");
}

List<Catalog> mixedSnapshot = new ArrayList<>(catalog);
mixedSnapshot.add(new Catalog(
    new JoinKey("T1", "SKU-C"), "NEW", "catalog-v2"
));
boolean versionRejected = false;
try {
    partitionedLeftJoin(facts, mixedSnapshot, 3, "catalog-v1");
} catch (IllegalStateException expected) {
    versionRejected = true;
}
if (!versionRejected) {
    throw new AssertionError("Mixed snapshots were accepted");
}
```

**Giới hạn test:** nó chỉ kiểm hai thuật toán trong RAM và một snapshot. Không chứng minh công suất/băng thông, đúng đắn của network exchange, giao dịch sink hay khả năng khôi phục cluster.

### Ma trận kiểm thử tích hợp

| Kịch bản | Dữ liệu hoặc sự cố | Kết quả mong đợi |
|---|---|---|
| N:1 bình thường | Fact 5 dòng, dimension 3 dòng | LEFT 5 dòng, INNER 4 dòng |
| Hai tenant dùng cùng SKU | T1/SKU-A và T2/SKU-A | Không trộn BOOK và DEVICE |
| Reference không tồn tại | P5/SKU-C | LEFT giữ null, INNER loại P5 |
| Cùng key reference trùng | Hai catalog row T1/SKU-A | Fail N:1 hoặc xử lý N:M đúng hợp đồng |
| Join N:M | 1.000 trái × 300 phải cùng key | 300.000 cặp nếu mọi cặp hợp lệ; kiểm output quota |
| Nhiều shard | 1, 2, 3, 5, 16 shard | Cùng kết quả sau chuẩn hóa thứ tự |
| Null key | Khóa thiếu ở một/both sides | SQL null semantics hoặc reject path đúng |
| Hash skew | 80% fact cùng key | Phát hiện hot owner, không bỏ cặp |
| Salting hot key | Fact chia nhiều salt, ref nhân đúng | Mỗi fact match đúng một reference cho N:1 |
| Broadcast thiếu một worker | Một nút chưa tải Catalog v1 | Không publish output sai/mixed version |
| Version thay đổi giữa job | v1→v2 trong lúc chạy | Pin/activate theo boundary; output tái lập |
| Temporal as-of | Purchase trước/sau thay category | Chọn đúng khoảng hiệu lực |
| RIGHT/FULL với broadcast | Ref có match chỉ trên một worker | Không phát unmatched ref từ worker khác |
| CDC out of order | Revision 3 trước revision 2 | Không ghi đè ref mới bằng ref cũ |
| Streaming order/payment lệch | Event time match, arrival lệch | Match khi còn trong allowed lateness |
| Late event sau cleanup | Đến quá muộn so watermark | Side output/correction, không phát kết quả sai |
| Worker crash sau shuffle | Một partition chưa hoàn tất | Replay không mất input |
| Crash sau sink commit | Offset/checkpoint chưa bền | Retry idempotent, không nhân output |
| Rescale 4→8 worker | Reassign keyed state | Khóa, timers, versions và offsets đúng owner |
| Fail khi RAM không đủ | Broadcast hash index vượt budget | Fail/spill/fallback an toàn, không OOM không kiểm soát |
| Network partition | Hai owner cùng nghĩ mình có quyền ghi | Fencing/epoch ngăn stale output |
| Source replay | Cùng purchaseId/eventId gửi lại | Một tác động trong phạm vi idempotency |
| Security | Dữ liệu T2 không được chia sẻ cho job T1 | Worker và cache tuân thủ quyền truy cập |

### So sánh với bản tham chiếu

Nên xây **kết quả chuẩn trên một snapshot cố định** bằng một implementation có kiểm cardinality/identity; sau đó so cả hai distributed plans theo:

- Tập `(purchaseId,referenceRowId)` match, hoặc `purchaseId` khi N:1.
- Số dòng matched/unmatched/invalid theo loại join.
- Tổng và count **theo đúng grain**, cùng đơn vị, tránh overflow.
- Các phiên bản reference và nguồn đã sử dụng.
- Kết quả sau crash/replay bằng kết quả chưa có lỗi.

Đối với join N:M, một `Map<purchaseId,Joined>` là sai cấu trúc vì một purchase có thể xuất hiện nhiều lần hợp lệ; dùng **multiset/row-pair identity có multiplicity** hoặc dữ liệu đã sort theo khóa kết quả để đối soát. Không ép một kế hoạch thành N:1 để làm số dòng hai phía “bằng nhau”.

## 20. Checklist chọn partitioned hay broadcast join

1. **Join semantics** đã rõ: INNER/LEFT/RIGHT/FULL/SEMI/ANTI hay temporal? Outer join có cần thông tin unmatched toàn cục không?
2. **Join key** có đúng tenant/namespace, null semantics, normalization và partitioner version ở cả hai phía không?
3. **Cardinality** đã xác minh: dimension unique N:1, hay N:M hợp lệ cần mọi cặp?
4. **Snapshot/version** của bảng tham chiếu có được pin trên mọi worker, kể cả khi restart/backfill không?
5. **Fact và dimension đã co-partition** theo cùng key chưa? Shuffle thật sự cần di chuyển bao nhiêu byte?
6. **Bảng nhỏ sau filter** có vừa RAM từng worker sau deserialize/hash build, khi cùng worker chạy nhiều job không?
7. **Broadcast network cost** và số bản sao có tính theo số worker/slot thực tế và phiên bản refresh không?
8. **Skew/hot key** có làm một partition giữ phần lớn data hoặc sinh N:M fan-out khổng lồ không?
9. **Salting/replication** nếu dùng có đảm bảo mọi match hợp lệ xuất hiện đúng một lần không?
10. **Streaming** cần stream–table lookup hay stream–stream join có pending state hai phía? Watermark/allowed lateness ra sao?
11. **CDC/temporal dimension** có version guard, before/after, tombstone, as-of index và historical correction nếu cần?
12. **Output grain** và phép tổng hợp sau join có được bảo vệ khỏi nhân số dòng và replay không?
13. **Checkpoint/state/offset** có phục hồi cùng partition owner, reference snapshot, event-time timers và sink state không?
14. **Retry và sink** có stable output key, idempotency/transaction, kiểm commit outcome không rõ và fencing stale worker không?
15. **Tài nguyên** có quota memory, hash index, pending join, shuffle, output in-flight, retry và disk spill không?
16. **Bảo mật** có giới hạn bảng/cột/tenant được broadcast tới worker và cleanup bản copy cũ không?
17. **Kiểm thử** đã có skew, null, duplicate reference, N:M, RIGHT/FULL, nhiều shard, mixed snapshot, crash/rebalance và output đối soát chưa?
18. **Benchmark** có so confirmed sink throughput, network bytes, peak worker RAM, tail latency và độ chính xác trên cùng dữ liệu không?

**Kết luận:** hai chiến lược join phân tán giải quyết cùng một yêu cầu **đưa dữ liệu cần ghép về cùng nơi**, nhưng thực hiện khác nhau: **partitioned/shuffle join** đưa các bản ghi có cùng khóa ở hai phía tới một owner; **broadcast join** nhân bản bảng tham chiếu nhỏ đến các nút giữ fact lớn. Lựa chọn đúng phụ thuộc chi phí network, RAM từng worker, phân phối khóa, loại join, số match và vòng đời snapshot. Dù chọn cách nào, pipeline DATA_PROCESSING chỉ đáng tin khi giữ nguyên **ngữ nghĩa join và grain**, bảo vệ tenant, xử lý update theo version/event-time, giới hạn state và fan-out, đồng thời phối hợp checkpoint, idempotent sink và đối soát để không mất hoặc nhân dữ liệu khi chạy phân tán.
