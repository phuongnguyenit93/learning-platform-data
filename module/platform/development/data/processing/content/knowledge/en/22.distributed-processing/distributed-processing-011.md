# Tính xác định của phép xử lý khi chạy trên nhiều nút

> **Chương:** Xử lý phân tán  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Hiểu khi nào cùng một dữ liệu và quy tắc tạo cùng kết quả dù chạy trên nhiều worker, partition và thứ tự hoàn tất khác nhau; thiết kế chuẩn hóa, lọc, dedup, join, grouping, aggregate và publish có thể tái lập; phân biệt tính xác định với tính đúng một lần, hội tụ, tính kết hợp và kiểm soát thứ tự.

Một pipeline xử lý đơn hàng chạy trên một JVM có thể đọc dữ liệu tuần tự rồi cộng doanh thu theo sản phẩm. Khi mở rộng lên 10 worker, hệ thống phải chia nguồn thành partition, xử lý đồng thời, gửi các kết quả trung gian qua mạng rồi hợp nhất. Worker nhanh hay chậm, thứ tự sự kiện đến, vị trí partition, retry và rebalance đều có thể khác giữa hai lần chạy.

Một yêu cầu quan trọng: **Nếu input snapshot và hợp đồng xử lý không đổi, kết quả nghiệp vụ cuối phải tương đương dù cách phân chia công việc thay đổi.**

Điều này gọi là **tính xác định** (*determinism*) của phép xử lý, theo một ngữ nghĩa tương đương đã được xác định. Không nên đồng nhất nó với thứ tự byte của các file được tạo hoặc với giả định các tác vụ luôn hoàn thành theo cùng một lịch thread.

## 1. Phạm vi của tính xác định

Với input logic \(I\), phiên bản quy tắc \(V\) và tập phụ thuộc \(D\) đã chốt, một pipeline lý tưởng có thể mô tả:

\[
O = F(I,V,D).
\]

Trong đó:

- **I:** Snapshot hoặc tập sự kiện logic, gồm khóa định danh và phiên bản dữ liệu nguồn.
- **V:** Code build, cấu hình nghiệp vụ, normalization, schema, timezone, rounding và quy tắc xử lý.
- **D:** Dimension/reference snapshots, tỷ giá, catalog và các phụ thuộc có ảnh hưởng đến đầu ra.
- **O:** Kết quả được chuẩn hóa theo hợp đồng, ví dụ Map (ngày, sản phẩm) → tổng tiền và số giao dịch.

Khi cùng \(I,V,D\), yêu cầu determinism nghiệp vụ là:

\[
\operatorname{canonical}(F_{P_1}(I,V,D))
=
\operatorname{canonical}(F_{P_2}(I,V,D))
\]

với \(P_1,P_2\) là hai cách chia partition, số worker hoặc thứ tự xử lý **được phép** theo hợp đồng.

**Không phải mọi pipeline đều phải tạo các byte hoàn toàn giống nhau.** Tệp nén có timestamp header hoặc JSON object có thứ tự field khác có thể chứa kết quả nghiệp vụ tương đương. Nếu hệ thống yêu cầu chữ ký/hash byte-for-byte, cần thêm một hợp đồng serialize chuẩn và các phụ thuộc được cố định.

### Ba mức tương đương cần tách riêng

| Mức | Điều so sánh | Ví dụ |
| --- | --- | --- |
| **Business/semantic determinism** | Giá trị theo business key, rule và scope | Tổng ngày 395.00 USD, số event unique 9 |
| **Canonical representation determinism** | Dạng biểu diễn đã chuẩn hóa, có thứ tự rõ | Dòng output sort theo (ngày, productId), scale tiền cố định |
| **Bit-for-bit reproducibility** | Byte đầu ra giống hoàn toàn | UTF-8, newline, thứ tự field, compressor metadata cố định |

Chọn tiêu chí phù hợp và ghi rõ trong acceptance tests. Khi báo cáo tiền, không được xem lệch 0.01 là “tương đương gần đúng” nếu hợp đồng yêu cầu chính xác hai chữ số thập phân.

## 2. Stateless không tự bảo đảm deterministic; deterministic không tự bảo đảm exactly-once

| Thuộc tính | Trả lời câu hỏi nào? | Ví dụ |
| --- | --- | --- |
| **Stateless** | Có cần giữ lịch sử các event trước không? | Trim và parse từng event |
| **Deterministic** | Cùng input, config và dependencies có ra cùng kết quả không? | Tính fee theo rate đã chốt |
| **Idempotent effect** | Thử lại cùng logical operation có làm tăng tác động không? | Upsert payment theo eventId |
| **Associative** | Có thể đổi cách đặt ngoặc khi gộp không? | Sum số nguyên trong giới hạn |
| **Commutative** | Đổi thứ tự các thành phần gộp có làm đổi kết quả không? | Sum các khoản tiền chính xác |
| **Convergent** | Các bản sao áp dụng update cuối cùng có hội tụ không? | Một loại merge state có quy tắc giải xung đột đúng |
| **Exactly-once effect** | Logical event tạo bao nhiêu tác động đã commit trong phạm vi đã nêu? | Một payment được tính một lần sau redelivery |

Một hàm không giữ state có thể gọi Instant.now() và trả kết quả khác ở lần replay. Ngược lại, một phép tổng hợp stateful vẫn có thể deterministic nếu state khôi phục đúng, input identity cố định và phép gộp đủ tính chất.

Một hàm map deterministic áp lên E01 hai lần sẽ tạo hai bản output giống nhau. Nếu sink append cả hai, **kết quả nghiệp vụ bị tính lặp**. Vì vậy cần tách **determinism của tính toán** khỏi **idempotency và transaction của tác động**.

## 3. Vì sao chạy nhiều nút dễ làm lộ tính không xác định?

~~~mermaid
flowchart TD
    A["Immutable input snapshot"] --> B["Normalize + validate"]
    B --> C["Partition / shuffle"]
    C --> W1["Worker 1"]
    C --> W2["Worker 2"]
    C --> W3["Worker 3"]
    W1 --> P["Partial results"]
    W2 --> P
    W3 --> P
    P --> M["Merge + dedup + aggregate"]
    M --> V["Validate canonical result"]
    V --> O["Versioned sink / publish"]
~~~

Các nguồn không xác định có thể xuất hiện ở:

1. **Thứ tự nhận:** Broker có thể đảm bảo thứ tự trong một partition nhưng không phải thứ tự toàn topic.
2. **Thứ tự hoàn thành:** Thread/worker chậm nhanh khác nhau, network và GC biến động.
3. **Repartition:** Tăng số worker thay đổi cách gán event vào shard.
4. **Retry/replay:** Một logical event có nhiều delivery attempts.
5. **Racing writes:** Hai task cùng ghi một key mà không có ownership/version check.
6. **Side effects ngoài:** Tra tỷ giá hiện tại, gọi API, dùng đồng hồ máy hoặc random không có seed.
7. **Số học:** Floating-point và cách làm tròn có thể phụ thuộc thứ tự gộp.
8. **Schema/serialization:** Null, locale, timezone, collation, Unicode normalization khác nhau.
9. **State/window:** Watermark, TTL và thời điểm final có thể làm tập event được chấp nhận thay đổi.
10. **Publish:** Một reader có thể thấy output từ hai revision nếu thay con trỏ không nguyên tử.

**Một scheduler deterministic không phải giải pháp chính.** Thực tế khó giữ một lịch thread hoặc network giống hệt qua mọi lần chạy. Thiết kế tốt làm cho kết quả **không phụ thuộc lịch chạy** trong phạm vi được hứa.

## 4. Xác định trước đơn vị đầu vào và khóa logic

Một dòng dữ liệu có ít nhất ba dạng danh tính cần phân biệt:

| Danh tính | Mục đích | Ví dụ |
| --- | --- | --- |
| Source position | Dò vị trí nhận và khôi phục | (topic, partition, offset) |
| Logical event key | Nhận diện cùng một event dù redelivery | (tenantId, eventId) |
| Business entity/version | Phân biệt trạng thái hoặc thay đổi của thực thể | (orderId, orderVersion) |

Hai message ở hai offset có thể là **cùng event** nếu nguồn phát lại một eventId. Ngược lại, hai giao dịch khác nhau có cùng amount hoặc cùng productId **không phải duplicate**.

### Hợp đồng canonicalization

Một ví dụ contract thanh toán:

- eventId được trim rìa nếu nguồn định nghĩa khoảng trắng rìa là không có ý nghĩa.
- Product ID uppercase bằng Locale.ROOT **nếu** nguồn quy định không phân biệt hoa/thường.
- eventTime parse theo UTC hoặc timestamp có offset rõ ràng.
- amount parse bằng BigDecimal và chuẩn hóa scale = 2, không làm tròn ngầm ngoài hợp đồng.
- eventId rỗng, amount không hợp lệ hoặc schema sai được xử lý theo policy và có reason.
- Cùng eventId nhưng canonical payload khác phải **báo conflict**, không chọn bản “đến trước” tùy worker.

Các phép normalize độc lập trên từng event thường stateless và deterministic khi cùng rule/config. Nhưng **đổi chuẩn hóa ID** có thể làm thay đổi cách partition và dedup; cần ghi version.

### Snapshot là tập có ranh giới

Với batch, pin file checksum/inputSnapshotId và reference snapshot. Với streaming, cần xác định dải source offsets, event-time cutoff và state/checkpoint nếu đối soát snapshot. Một stream vô hạn không có tập đóng tự nhiên, vì vậy “cùng input” phải được định nghĩa bằng một **phạm vi đã chốt**.

## 5. Tính kết hợp và giao hoán của phép gộp

Khi xử lý nhiều nút, thường tính partial aggregates rồi merge:

\[
S_{\mathrm{final}} = S_1 \oplus S_2 \oplus \cdots \oplus S_n.
\]

Nếu muốn gộp theo bất cứ cây nào mà vẫn như nhau, phép \(\oplus\) nên có:

- **Associativity:** \((a\oplus b)\oplus c=a\oplus(b\oplus c)\).
- **Commutativity:** \(a\oplus b=b\oplus a\) nếu thứ tự các partials có thể đảo.
- **Identity:** Có phần tử đơn vị \(e\), sao cho \(e\oplus a=a\).
- **Quy tắc duplicate:** Nếu cùng logical event xuất hiện ở hai partials, không được tính hai lần.

Một phép **sum trên số nguyên không tràn** hoặc **BigDecimal chính xác với precision không bị giới hạn bởi MathContext** có thể phù hợp để hợp nhất, khi các giá trị đầu vào đã có cùng đơn vị.

| Phép toán | Có thể gộp partial tùy cây? | Lưu ý |
| --- | --- | --- |
| Count | Có, với cộng số nguyên trong giới hạn | Duplicate làm tăng count sai |
| Sum tiền BigDecimal | Có, nếu scale/rounding policy nhất quán | Không cộng lẫn USD/EUR |
| Min/Max theo value | Có | Cần tiebreak nếu trả **bản ghi** |
| Average | Có nếu giữ (sum,count) | Không lấy average của averages không trọng số |
| Top-K | Có nếu dùng merge operator đúng và tiebreak ổn định | Không chỉ chọn K tùy thứ tự |
| Set union | Có với identity/canonicalization chuẩn | Nguy cơ memory lớn |
| String concatenation | Associative nhưng thường không commutative | Thứ tự là một phần kết quả |
| Subtraction | Không associative/commutative | Phụ thuộc cây gộp |
| Floating-point sum | Không associative chính xác ở máy tính | Thứ tự gộp có thể đổi bit kết quả |
| Percentile/median | Không thể gộp bằng trung bình median | Cần raw data hoặc mergeable sketch cụ thể |
| Distinct count | Có thể dùng set chính xác hoặc sketch | Sketch có version/accuracy và merge contract |

### Vì sao average-of-averages sai?

Có ba số \(10,20,90\). Một node nhận 10 và 20, trung bình = 15. Node khác nhận 90, trung bình = 90.

Nếu trung bình hai kết quả node:

\[
\frac{15+90}{2}=52{,}5,
\]

nhưng trung bình của ba sự kiện là:

\[
\frac{10+20+90}{3}=40.
\]

Phải giữ trạng thái **(sum,count)** rồi merge:

\[
(\mathrm{sum}_1,\mathrm{count}_1)
\oplus
(\mathrm{sum}_2,\mathrm{count}_2)
=
(\mathrm{sum}_1+\mathrm{sum}_2,\mathrm{count}_1+\mathrm{count}_2).
\]

Chỉ sau khi merge xong mới tính average = totalSum / totalCount với quy tắc rounding. Làm tròn ở từng node có thể làm kết quả cuối khác.

### Số học dấu phẩy động là một trường hợp đặc biệt

Với IEEE 754 double, phép cộng không associative bit-for-bit. Chẳng hạn ở một độ lớn nhất định:

\[
(10^{16}+(-10^{16}))+1=1,
\]

nhưng:

\[
10^{16}+((-10^{16})+1)\approx0
\]

do số 1 bị mất khi cộng với giá trị rất lớn. Hai cây reduce khác nhau có thể ra bit khác nhau.

Với tiền, ưu tiên **minor units dạng số nguyên có kiểm tra tràn** hoặc BigDecimal theo contract chính xác. Với dữ liệu khoa học dùng double, hãy xác định tolerance hoặc dùng chiến lược reduction cố định/compensated summation thích hợp; không tự tuyên bố byte-for-byte khi reduce song song không ổn định.

## 6. Thứ tự là dữ liệu nếu thao tác cần thứ tự

Có những phép gộp không thể đổi thứ tự vô điều kiện:

~~~text
Event O01 v1: status=CREATED, eventTime=09:00
Event O01 v2: status=PAID,    eventTime=09:03
~~~

Nếu “giữ bản đến cuối cùng theo thứ tự xử lý”, worker nào hoàn thành muộn sẽ thắng, và một bản replay có thể làm trạng thái quay lại CREATED.

Cần xác định một **thứ tự toàn phần có nghĩa**, ví dụ:

~~~text
(orderVersion, sourceSequence, eventId)
~~~

và dùng quy tắc chọn **max theo thứ tự đó**, sau khi kiểm tra cùng key/version có payload xung đột hay không. Nếu nguồn chỉ cung cấp eventTime với độ phân giải giây, hai thay đổi có thể cùng timestamp; phải có tiebreak hoặc conflict policy, không tự dựa vào thứ tự Map iteration.

**Không tùy ý dùng eventId làm tiebreak nghiệp vụ** nếu eventId không phản ánh thứ tự sửa đổi. Nó chỉ có thể giúp tạo thứ tự trình bày ổn định hoặc giải quyết *tiebreak đã được hợp đồng cho phép*. Thứ tự trạng thái cần do nguồn authoritative xác định.

### Top-K cũng cần tiebreak

Nếu hai sản phẩm có doanh thu bằng nhau, top-1 trả A hoặc B tùy cách reduce nếu comparator chỉ so doanh thu. Một comparator đầy đủ có thể là:

1. Doanh thu giảm dần.
2. ProductId tăng dần (nếu quy định về tie đã được đồng ý).

Như vậy thứ tự dữ liệu thay đổi không làm kết quả top-K thay đổi.

## 7. Fixture phân tán: Cùng dữ liệu, nhiều topologies

Giả sử snapshot S42 có **11 raw messages**, trong đó 9 event logic và 2 replay cùng payload. Đơn vị là USD, eventId ổn định xuyên retry, ngày nghiệp vụ đã xác định.

| Message | eventId | Ngày UTC | Product | Amount | Diễn giải |
| ---: | --- | --- | --- | ---: | --- |
| 1 | E01 | 2026-11-26 | A | 100.00 | Unique |
| 2 | E02 | 2026-11-26 | A | 40.00 | Unique |
| 3 | E03 | 2026-11-26 | B | 30.00 | Unique |
| 4 | E04 | 2026-11-27 | B | 50.00 | Unique |
| 5 | E05 | 2026-11-27 | A | 20.00 | Unique |
| 6 | E06 | 2026-11-27 | C | 10.00 | Unique |
| 7 | E07 | 2026-11-28 | C | 70.00 | Unique |
| 8 | E08 | 2026-11-28 | B | 60.00 | Unique |
| 9 | E09 | 2026-11-28 | A | 15.00 | Unique |
| 10 | E03 | 2026-11-26 | B | 30.00 | Replay của E03 |
| 11 | E09 | 2026-11-28 | A | 15.00 | Replay của E09 |

Kết quả chuẩn theo (ngày, product):

| Ngày | A (USD) | B (USD) | C (USD) | Total |
| --- | ---: | ---: | ---: | ---: |
| 26/11 | 140.00 | 30.00 | 0.00 | 170.00 |
| 27/11 | 20.00 | 50.00 | 10.00 | 80.00 |
| 28/11 | 15.00 | 60.00 | 70.00 | 145.00 |
| **Tổng** | **175.00** | **140.00** | **80.00** | **395.00** |

\[
11\ \mathrm{raw}=9\ \mathrm{unique}+2\ \mathrm{replay}.
\]

Nếu dedup bị reset trên từng partition/chunk và hai replay nằm ở nhánh khác, tổng có thể sai. Một hệ đúng phải dựa trên **logical event identity** và merge có kiểm chứng.

### Thử nhiều cách chia công việc

- Topology A: 2 worker partitions.
- Topology B: 3 worker partitions.
- Topology C: 4 worker partitions.
- Topology D: 5 worker partitions.
- Với mỗi topology, có thể đảo/shuffle thứ tự nhận của cùng 11 messages.

Kết quả canonical cần luôn là **9 event unique, 2 replay và tổng 395.00 USD**, với từng ngày/product giữ nguyên. Thứ tự worker kết thúc không được xuất hiện trong quy tắc tính tiền.

## 8. Java 17: Dedup và aggregate ổn định qua nhiều partition

Ví dụ sau dùng **Java Collections và Stream API** để mô phỏng xử lý trên 2–5 nút. Mỗi partition được tính độc lập bằng parallelStream, trả về Map cục bộ rồi hợp nhất trên một ranh giới đã kiểm chứng.

Các giả định được **cố định trước**:

- Cùng một danh sách raw messages, không sinh thêm/sửa nguồn.
- eventId là logical identity trong snapshot; mọi replay cùng ID phải có cùng **canonical payload**.
- Amount USD chính xác 2 chữ số thập phân; không làm tròn không được khai báo.
- Ngày nghiệp vụ được parse từ LocalDate ISO 8601.
- ProductId được chuẩn hóa A/B/C theo hợp đồng.
- Map kết quả được sort theo (day,productId); comparator là toàn phần.
- Mỗi worker tạo state cục bộ, không ghi vào một HashMap toàn cục dùng chung.
- Chỉ dùng hàm hợp nhất sum/count có tính kết hợp/giao hoán trên miền dữ liệu hợp lệ.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class DistributedDeterminismDemo {
    record Raw(
        String eventId,
        String dayText,
        String productId,
        String amountText
    ) {}

    record Payment(
        String eventId,
        LocalDate day,
        String productId,
        BigDecimal amount
    ) {}

    record GroupKey(
        LocalDate day, String productId
    ) implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            if (byDay != 0) {
                return byDay;
            }
            return productId.compareTo(other.productId);
        }
    }

    record Aggregate(BigDecimal sum, long count) {
        Aggregate {
            Objects.requireNonNull(sum);
            if (count < 0) {
                throw new IllegalArgumentException(
                    "Negative count"
                );
            }
        }

        Aggregate plus(Aggregate other) {
            return new Aggregate(
                sum.add(other.sum),
                Math.addExact(count, other.count)
            );
        }

        static Aggregate of(Payment payment) {
            return new Aggregate(payment.amount(), 1L);
        }
    }

    record Summary(
        SortedMap<GroupKey, Aggregate> groups,
        int rawCount,
        int uniqueCount
    ) {
        Summary {
            groups = Collections.unmodifiableSortedMap(
                new TreeMap<>(groups)
            );
        }

        int replays() {
            return rawCount - uniqueCount;
        }

        BigDecimal grandTotal() {
            return groups.values().stream()
                .map(Aggregate::sum)
                .reduce(
                    new BigDecimal("0.00"),
                    BigDecimal::add
                );
        }
    }

    static String required(String input) {
        if (input == null || input.isBlank()) {
            throw new IllegalArgumentException(
                "Missing required value"
            );
        }
        return input.trim();
    }

    static Payment normalize(Raw raw) {
        Objects.requireNonNull(raw);

        String id = required(raw.eventId());
        LocalDate day = LocalDate.parse(
            required(raw.dayText())
        );
        String product = required(raw.productId())
            .toUpperCase(Locale.ROOT);

        if (!Set.of("A", "B", "C").contains(product)) {
            throw new IllegalArgumentException(
                "Unknown product: " + product
            );
        }

        BigDecimal amount = new BigDecimal(
            required(raw.amountText())
        ).setScale(2, RoundingMode.UNNECESSARY);

        if (amount.signum() <= 0) {
            throw new IllegalArgumentException(
                "Amount must be positive"
            );
        }

        return new Payment(id, day, product, amount);
    }

    // Duplicate hợp lệ phải giống hệt canonical payload.
    // Merge này không tùy tiện chọn phần tử đến trước.
    static Payment sameOrFail(Payment a, Payment b) {
        if (!a.equals(b)) {
            throw new IllegalStateException(
                "Conflicting eventId: " + a.eventId()
            );
        }
        return a;
    }

    static Map<String, Payment> localDedup(
            List<Payment> shard) {
        return shard.stream().collect(
            Collectors.toMap(
                Payment::eventId,
                Function.identity(),
                DistributedDeterminismDemo::sameOrFail,
                TreeMap::new
            )
        );
    }

    static Summary execute(
            List<Raw> input, int nodeCount) {
        if (nodeCount <= 0) {
            throw new IllegalArgumentException(
                "nodeCount must be positive"
            );
        }

        // Normalize trước khi chọn shard: identity canonical.
        List<Payment> canonical = input.stream()
            .map(DistributedDeterminismDemo::normalize)
            .toList();

        List<List<Payment>> partitions =
            new ArrayList<>();
        for (int i = 0; i < nodeCount; i++) {
            partitions.add(new ArrayList<>());
        }

        // Demo routing nội bộ Java, không phải network shuffle.
        for (Payment payment : canonical) {
            int shardId = Math.floorMod(
                payment.eventId().hashCode(), nodeCount
            );
            partitions.get(shardId).add(payment);
        }

        // Mỗi worker chỉ xử lý state cục bộ.
        List<Map<String, Payment>> partials =
            partitions.parallelStream()
                .map(DistributedDeterminismDemo::localDedup)
                .toList();

        // Global reconcile: validate duplicate cả xuyên shard.
        TreeMap<String, Payment> unique =
            new TreeMap<>();
        for (Map<String, Payment> partial : partials) {
            partial.forEach(
                (id, payment) ->
                    unique.merge(
                        id, payment,
                        DistributedDeterminismDemo::sameOrFail
                    )
            );
        }

        // Mergeable aggregate = (exact sum, count).
        SortedMap<GroupKey, Aggregate> grouped =
            unique.values().stream().collect(
                Collectors.toMap(
                    payment -> new GroupKey(
                        payment.day(), payment.productId()
                    ),
                    Aggregate::of,
                    Aggregate::plus,
                    TreeMap::new
                )
            );

        return new Summary(
            grouped, input.size(), unique.size()
        );
    }

    static Raw r(
            String id, String day,
            String product, String amount) {
        return new Raw(id, day, product, amount);
    }

    public static void main(String[] args) {
        List<Raw> source = List.of(
            r("E01","2026-11-26","A","100.00"),
            r("E02","2026-11-26","A","40.00"),
            r("E03","2026-11-26","B","30.00"),
            r("E04","2026-11-27","B","50.00"),
            r("E05","2026-11-27","A","20.00"),
            r("E06","2026-11-27","C","10.00"),
            r("E07","2026-11-28","C","70.00"),
            r("E08","2026-11-28","B","60.00"),
            r("E09","2026-11-28","A","15.00"),
            r("E03","2026-11-26","B","30.00"),
            r("E09","2026-11-28","A","15.00")
        );

        Summary baseline = execute(source, 2);

        // Thay số partitions và đảo thứ tự input:
        // Canonical business result phải giữ nguyên.
        List<Raw> shuffled = new ArrayList<>(source);
        Collections.shuffle(shuffled, new Random(37));

        for (int nodes : List.of(2, 3, 4, 5)) {
            Summary direct = execute(source, nodes);
            Summary reordered = execute(shuffled, nodes);

            if (!baseline.equals(direct)
                    || !baseline.equals(reordered)) {
                throw new AssertionError(
                    "Different result with nodes=" + nodes
                );
            }
        }

        // Cùng ID nhưng canonical payload khác phải báo lỗi,
        // không dùng first-wins theo thứ tự đến.
        List<Raw> conflict = new ArrayList<>(source);
        conflict.add(
            r("E03","2026-11-26","B","31.00")
        );
        boolean conflictRejected = false;
        try {
            execute(conflict, 3);
        } catch (IllegalStateException ex) {
            conflictRejected = true;
        }
        if (!conflictRejected) {
            throw new AssertionError(
                "Conflicting duplicate was accepted"
            );
        }

        // Thống kê theo product để đối chiếu tổng các ngày.
        SortedMap<String, BigDecimal> byProduct =
            baseline.groups().entrySet().stream()
                .collect(Collectors.toMap(
                    entry -> entry.getKey().productId(),
                    entry -> entry.getValue().sum(),
                    BigDecimal::add,
                    TreeMap::new
                ));

        if (baseline.rawCount() != 11
                || baseline.uniqueCount() != 9
                || baseline.replays() != 2
                || baseline.grandTotal().compareTo(
                    new BigDecimal("395.00")
                ) != 0) {
            throw new AssertionError(
                "Expected fixture totals not met"
            );
        }

        System.out.println(
            "raw=" + baseline.rawCount()
            + " unique=" + baseline.uniqueCount()
            + " replays=" + baseline.replays()
        );
        baseline.groups().forEach(
            (key, value) -> System.out.println(
                key.day() + "/" + key.productId()
                + "=" + value.sum()
                + " count=" + value.count()
            )
        );
        System.out.println("byProduct=" + byProduct);
        System.out.println(
            "grandTotal=" + baseline.grandTotal()
        );
        System.out.println("testedNodes=2,3,4,5");
        System.out.println(
            "conflictingDuplicateRejected="
            + conflictRejected
        );
    }
}
~~~

Đầu ra chính dự kiến:

~~~text
raw=11 unique=9 replays=2
2026-11-26/A=140.00 count=2
2026-11-26/B=30.00 count=1
2026-11-27/A=20.00 count=1
2026-11-27/B=50.00 count=1
2026-11-27/C=10.00 count=1
2026-11-28/A=15.00 count=1
2026-11-28/B=60.00 count=1
2026-11-28/C=70.00 count=1
byProduct={A=175.00, B=140.00, C=80.00}
grandTotal=395.00
testedNodes=2,3,4,5
conflictingDuplicateRejected=true
~~~

### Cần hiểu đúng giới hạn ví dụ

- Đây là một mô phỏng phân vùng trong JVM. **parallelStream không tự thực hiện distributed shuffle, broker offsets, checkpoint hoặc exactly-once sink**.
- Hàm String.hashCode của Java có đặc tả ổn định trên chuỗi Java; modulo theo nodeCount chỉ là cách routing demo. Hệ thật cần pin thuật toán hash/serialization/partition version và có kế hoạch di chuyển state khi đổi số partitions.
- Vì normalize được thực hiện **trước routing**, các ID tương đương theo contract sẽ đến cùng phân vùng logic. Nếu hệ thật route theo raw ID nhưng dedup theo normalized ID, có thể đưa hai bản tương đương tới hai worker khác nhau.
- Mỗi shard chỉ giữ Map cục bộ. Không dùng shared HashMap không đồng bộ bên trong parallelStream.
- Tổng hợp chạy trên **9 event duy nhất** sau dedup; không dùng tổng theo deliveries làm số liệu nghiệp vụ.
- Kết quả map theo khóa được sắp bằng TreeMap, tránh coi thứ tự HashMap iteration là tiêu chuẩn serialize.
- Việc thử shuffle và 2–5 topologies là **kiểm thử tính chất** trên fixture, không chứng minh mọi workload production đã deterministic.
- Code chưa có durable state, watermark, failure injection hoặc transaction publish; các phần này thuộc thiết kế hệ phân tán thực.

## 9. Vì sao bước dedup và phép reduce phải đặt đúng chỗ?

Một lỗi thường gặp là mỗi worker cộng tiền trước, rồi coordinator chỉ cộng partial sums:

~~~text
Worker 1: E03=30 → sum(B)=30
Worker 2: E03 replay=30 → sum(B)=30
Coordinator: sum(B)=60
~~~

Sau khi chỉ còn **hai con số 30**, coordinator không biết đó là hai thanh toán khác nhau hay cùng một event bị lặp. Nếu nguồn cho phép redelivery, cần:

1. **Dedup trước aggregate** ở nơi có đủ phạm vi identity; hoặc
2. Ghi đóng góp theo eventId và merge với unique key, sau đó mới tính tổng; hoặc
3. Có một giao thức state/sink bảo đảm event đã được áp tối đa một lần ở phạm vi nghiệp vụ.

Không thể chữa một tổng đã mất identity chỉ bằng commutative addition. **Sum associative và commutative trên tiền, nhưng không idempotent đối với cùng một payment được cộng hai lần.**

### Merge duplicate đúng là một phép kiểm tra

Nếu hai bản có cùng eventId và cùng canonical payload, merge ra chính bản ấy, bất kể thứ tự:

\[
\mathrm{merge}(e,e)=e.
\]

Nếu hai bản cùng key nhưng payload khác, **không được âm thầm chọn first/last** trừ khi hợp đồng có version và comparator authoritative. Với dữ liệu immutable events, đó là conflict cần phát hiện.

Một quy tắc first-wins phụ thuộc lịch worker, rất dễ làm kết quả thay đổi giữa hai lần chạy. Một quy tắc chọn bản có eventTime lớn nhất vẫn không đủ nếu nguồn có hai bản khác nhau nhưng cùng timestamp.

### Tránh nhầm việc giữ đúng một event với xử lý update hợp lệ

Trong CDC, cùng entityId nhưng sourceVersion tăng là **một update hợp lệ**, không phải replay. Khóa dedup có thể là (entityId, changeSequence), còn view hiện tại chọn phiên bản lớn nhất có quy tắc xung đột. Một system chỉ giữ một eventId cũ cho mọi update sẽ làm mất sửa đổi nghiệp vụ.

## 10. Stream API: Ordering, side effects và parallel reduction

Java Stream API có hai khái niệm khác nhau:

- **Encounter order:** Thứ tự logic mà nguồn cung cấp, ví dụ List có thứ tự.
- **Execution order:** Thứ tự các lambda thực sự chạy trên threads.

Với parallel stream, execution order có thể thay đổi. Các terminal operations như forEach có thể gọi callback không theo encounter order. Nếu cần biểu diễn kết quả có thứ tự, dùng comparator hoặc cơ chế đảm bảo order có chủ đích.

### Phản ví dụ: Ghi vào shared mutable Map

~~~java
// Không dùng: HashMap không thread-safe
Map<String, BigDecimal> totals = new HashMap<>();
payments.parallelStream().forEach(payment -> {
    BigDecimal old = totals.getOrDefault(
        payment.productId(), BigDecimal.ZERO
    );
    totals.put(
        payment.productId(),
        old.add(payment.amount())
    );
});
~~~

Hành vi có thể mất update, race hoặc lỗi bộ nhớ; không phải deterministic. Chuyển sang ConcurrentHashMap riêng lẻ cũng chưa đủ nếu vẫn dùng chuỗi get + put không nguyên tử, chưa xét duplicate identity.

### Cách phù hợp: Collector có merge law rõ

~~~java
Map<String, BigDecimal> totals =
    uniquePayments.parallelStream().collect(
        Collectors.toMap(
            Payment::productId,
            Payment::amount,
            BigDecimal::add,
            TreeMap::new
        )
    );
~~~

Chỉ áp trên uniquePayments (đã dedup), có cùng currency, BigDecimal được chuẩn hóa; phép merge sum dùng chính xác và collector tự quản lý partial maps. Không có side effects vào một Map chung ở ngoài Stream.

### findAny, findFirst và chọn bản ghi

- **findAny:** Được phép trả bất cứ phần tử thích hợp; không dùng để chọn bản authoritative khi có nhiều ứng viên.
- **findFirst:** Phụ thuộc encounter order nếu nguồn có thứ tự; thứ tự đó có thể không ổn định giữa các topology thực.
- **min/max:** Có thể deterministic khi comparator là toàn phần và xử lý tie/conflict theo contract.
- **limit/skip:** Nếu nguồn unordered hoặc thay partitioning, chọn “100 bản đầu tiên” có thể không giữ cùng tập. Muốn sampling ổn định, dùng stable hash/rank theo eventId và ruleVersion.

Không dùng System.currentTimeMillis, random không seed hoặc gọi service live trong lambda rồi gọi kết quả là tái lập được. Nếu sampling là quyết định nghiệp vụ, nên dùng một deterministic hash trên (eventId, seed, algorithmVersion) và pin thuật toán.

## 11. Join có thể làm kết quả đổi dù sum và dedup đúng

Một phép JOIN với bảng tham chiếu thay đổi theo thời gian có thể phá determinism khi các worker tra **giá trị hiện tại** vào lúc riêng của chúng.

Ví dụ:

~~~text
Payment P01:
  eventTime=2026-11-26T09:00:00Z
  productId=SKU-7
  amount=100.00 USD

Category history:
  SKU-7 = A, valid [2026-11-01, 2026-11-28)
  SKU-7 = B, valid [2026-11-28, ... )
~~~

Nếu worker 1 tra catalog ngày 26/11 và worker 2 tra ngày 29/11, cùng P01 có thể được gắn category khác nhau dù payment không đổi.

### Temporal/as-of JOIN theo hợp đồng

Với event time \(t\) và dimension có các khoảng hiệu lực không giao nhau:

\[
\mathrm{dimension}(key,t)
=
\mathrm{row}\ \text{where } validFrom\leq t<validTo.
\]

Cần pin **reference snapshot/version** và quy tắc chọn đúng bản theo valid-time. Nếu data warehouse có dimension được sửa hồi tố, reprocess phải nhận diện các fact bị ảnh hưởng và cập nhật aggregates downstream.

~~~sql
SELECT p.event_id, p.amount, d.category
FROM payments p
JOIN product_category_history d
  ON p.product_id = d.product_id
 AND p.event_time >= d.valid_from
 AND p.event_time <  d.valid_to
WHERE p.input_snapshot_id = :snapshot_id
  AND d.reference_snapshot_id = :ref_snapshot_id;
~~~

Đây là SQL minh họa. Với valid_to null cho khoảng mở, engine cần điều kiện rõ; với dimension overlapping intervals, có thể JOIN ra nhiều rows và nhân tiền.

### Join cardinality là một bất biến

Nếu mỗi payment phải khớp **đúng một** dimension record theo productId + eventTime, hãy kiểm tra count per event trước khi sum.

Hai dimension rows cùng khớp P01 có thể tạo hai dòng 100.00. Một SUM sau JOIN sẽ thành 200.00, dù cộng BigDecimal hoàn toàn deterministic. **Determinism không đồng nghĩa kết quả nghiệp vụ đúng** nếu mô hình quan hệ hoặc dữ liệu tham chiếu bị sai.

### Lookup theo network có thể không pure

Nếu remote lookup nhận request rồi trả snapshot mới hơn sau một retry, cùng event có thể ra category khác dù code không đổi. Cần API hỗ trợ as-of/version hoặc lưu enrichment decision theo key/version để replay dùng cùng dữ liệu.

## 12. Windowing: Determinism phải nêu rõ cutoff, watermark và finality

Một event có:

~~~text
eventId=E50
eventTime=09:04:20
processingArrival=09:07:30
amount=20.00
~~~

về nghiệp vụ thuộc window **[09:00,09:05)**. Nhưng nếu window đã final trước khi event tới, chính sách streaming có thể gửi nó vào late side output thay vì cộng vào window.

Có hai mục tiêu khác nhau:

1. **Deterministic window assignment:** Tính windowStart từ eventTime, timezone và window spec cố định.
2. **Deterministic accepted set/output:** Các event nào đã được chấp nhận trước final phụ thuộc watermark progression, grace/allowed lateness, nguồn và replay/cutoff.

Nếu chỉ cố định *tập event ids* mà không cố định arrival/order và watermark trace, hai run streaming với chính sách “loại event sau khi final” có thể tạo accepted set khác nhau. Điều đó không nhất thiết là lỗi cài đặt; nó là kết quả của **ngữ nghĩa thời gian vận hành** đã chọn.

### Để kiểm thử replay đúng phạm vi

Một test streaming cần pin:

- Input records và source positions.
- Event time trong mỗi record.
- Processing/arrival order hoặc lịch trigger nếu policy phụ thuộc nó.
- Watermark trace, idle partition policy và allowed lateness.
- Window specification, timezone và state TTL.
- RuleVersion, reference snapshot, output revision semantics.

Sau khi pin đủ các điều này, phải so state/output theo cùng ranh giới; không lấy batch full recompute trên tất cả events so trực tiếp với stream final đã cố ý đẩy quá muộn sang side output rồi tuyên bố code sai.

### Output sửa lại vẫn phải deterministic theo revision

Một cửa sổ có thể phát provisional=100, correction=120, final=120. Đây là ba **snapshot/revisions**, không phải ba giao dịch để cộng thành 340.

Sink cần keyed upsert hoặc changelog/retraction có operationId và semantics rõ. Khi mạng giao revision 2 trước revision 1, reader không được lấy revision cũ ghi đè giá trị mới; dùng revision/epoch với comparator đúng contract.

## 13. Phân vùng, shuffle và scale-out: Vị trí state thay đổi, giá trị không được đổi

Trong xử lý phân tán, chọn partition từ một event là phép ánh xạ:

\[
p(e)=\mathrm{partition}(\mathrm{canonicalKey}(e)).
\]

Số worker quyết định một event được xử lý ở đâu, nhưng **không nên quyết định số tiền của event đó**.

### Stable partitioning không nhất thiết stable placement

Khi tăng số partitions từ 2 lên 5, phép modulo có thể chuyển phần lớn keys sang shard khác. Kết quả theo business key vẫn phải giống sau khi state/chunk được di chuyển hoặc tái dựng hợp lệ.

Với production, cần định nghĩa:

- Thuật toán hash và phiên bản, canonical serialized bytes và seed đã chốt.
- Logical partitions/key groups, phân biệt với số physical workers.
- Mapping logical partition → worker theo epoch.
- State migration và source offsets tương ứng.
- Ownership, lease và fencing ngăn hai worker ghi cùng key.
- Điều kiện worker mới nhận traffic sau restore.

**Hash ổn định không có nghĩa owner không thay đổi.** Consistent hashing/key-group mapping giúp giảm lượng state cần chuyển, nhưng không tự giải quyết dedup hoặc late commit.

### Chọn partition key phải phục vụ đúng state

| Key | Lợi ích | Rủi ro |
| --- | --- | --- |
| eventId | Replay cùng ID dễ về cùng shard | Aggregate product cần shuffle |
| productId | Group theo sản phẩm dễ | Hot product gây skew |
| (day,productId) | Phù hợp daily aggregate | Hot group vẫn quá tải |
| Random | Phân tải tương đối đều | Dedup phải hợp nhất xuyên shards |
| Source partition | Dễ theo dõi offset | Business key phân tán |
| Canonical business key | Routing theo contract | Đổi normalization/hash cần migrate |

Nếu hai worker có cùng key nghiệp vụ nhưng state độc lập, local sum vẫn có thể đúng nhưng global sum sai nếu coordinator bỏ sót một partial hoặc ghi đè không hợp lệ.

### Hot key và local combine

Nếu một product chiếm 80% giao dịch, một worker giữ tất cả contributions có thể nghẽn. Có thể chia partial aggregate theo (productId, shardId) rồi combine. Điều kiện: phép combine associative trên miền dữ liệu và những phần input không bị tính lặp. **Tách shard không được tạo thêm doanh thu từ một replay.**

### Global ordering có chi phí

Nhiều partition không có thứ tự toàn cục mặc định. Nếu nghiệp vụ đòi một sequence duy nhất, cần nguồn thứ tự authoritative, sequencer hoặc merge theo khóa có đủ thông tin, có thể cần buffer và cutoff. Nếu chỉ cần sum/count commutative, không nên ép thứ tự toàn cục làm giảm throughput.

## 14. Stateful processing, checkpoint và replay xác định

State của một operator window có thể chứa:

~~~text
key=(productId, windowStart)
sum=...
count=...
seenEventIds=...
lastAppliedSourceSequence=...
windowFinality=...
outputRevision=...
~~~

Nếu worker lỗi, checkpoint phải cho phép khôi phục **cả state và tiến độ nguồn tương ứng**. Chỉ lưu Map tổng tiền nhưng không lưu dedup/offset có thể tính lặp; chỉ lưu offset mà thiếu sum đã tính sẽ mất tiền.

### Consistent cut

Checkpoint cần phản ánh một ranh giới hợp lệ xuyên operators, inflight messages và source positions. Tùy framework, cơ chế có thể là aligned barriers, unaligned checkpoints với inflight buffers, hoặc transactional snapshots. Không lấy “offset lớn nhất đã fetch” làm điểm khôi phục.

~~~mermaid
sequenceDiagram
    participant S as Source
    participant W as Keyed worker
    participant C as Checkpoint store
    participant O as Sink
    S->>W: Event E05 at source offset 200
    W->>W: Normalize, dedup, update state
    W->>C: State + consistent source position
    C-->>W: Checkpoint durable
    W->>O: Commit output using engine sink protocol
    O-->>W: Confirm sink effect
    Note over S,O: Commit ordering depends on engine and sink
~~~

Sơ đồ minh họa các thành phần phải phối hợp, **không áp đặt cùng một thứ tự commit cho mọi engine**. Một số sink cần giao thức transaction theo checkpoint mới tránh hở giữa state và output.

| Điểm crash | Rủi ro | Điều kiện khôi phục |
| --- | --- | --- |
| Sau fetch, trước tính | Event được giao lại | Chưa advance progress |
| Sau cập nhật RAM, trước checkpoint | State mới mất | Replay từ checkpoint |
| Sau checkpoint, trước sink commit | State có mà output thiếu | Sink/checkpoint commit protocol phù hợp |
| Sau sink commit, trước ACK | Source replay | Idempotent/transactional effect |
| Sau revision 2, trước notify | Consumer nhận lại revision | Version check và ordering |
| Rebalance khi old worker còn chạy | Hai owners ghi | Lease/epoch/fencing |
| State schema không tương thích | Restore sai | Migration hoặc rebuild đã kiểm chứng |

**Deterministic transform không tự bảo đảm exactly-once sink.** Nếu sink append mỗi lần thử, replay cùng input vẫn có thể làm tổng tăng.

### State migration có phiên bản

Khi đổi state từ (sum) sang (sum,count), checkpoint cũ có thể không đủ tính average chính xác. Cần migration có invariant hoặc rebuild từ raw/changelog, không tự đưa state cũ vào code mới và gọi là deterministic.

Ghi stateSchemaVersion, sourceSnapshotId, ruleVersion, referenceVersion, checkpointId và kiểm tra compatibility.

## 15. Side effects, consistency và kết quả đến sai thứ tự

Một worker cũ có thể gửi output sau worker mới:

~~~text
Worker A, epoch=10: total(A)=140.00, revision=3
Worker B, epoch=11: total(A)=175.00, revision=4
Network delivers B first, then A
~~~

Nếu sink dùng “lần đến cuối thắng”, kết quả cuối lại 140.00. Sink phải kiểm tra ownership epoch, revision và lineage, không dựa vào processing timestamp giữa các máy có thể lệch đồng hồ.

### Output version có ranh giới rõ

~~~text
datasetId
logicalKey=(day, productId, currency)
inputSnapshotId
ruleVersion
referenceSnapshotId
writerEpoch
outputRevision
value
validationStatus
~~~

Sink có thể conditional upsert: chỉ chấp nhận revision mới và lineage hợp lệ. Nếu cùng (logicalKey,revision) nhưng payload khác, cần báo conflict, không tự chọn worker gửi trước.

### Ba khái niệm không thể thay thế nhau

1. **At-least-once delivery:** Một event có thể được xử lý nhiều attempts.
2. **Exactly-once effect trong phạm vi sink:** Một logical operation chỉ có một tác động đã commit nhờ transaction/idempotency/coordination.
3. **Deterministic calculation:** Cùng input, rule và dependencies tạo cùng kết quả.

Một hàm Stream map tính tiền rồi gửi email có thể deterministic về tiền nhưng gửi hai email khi replay. Tách **pure transformation** khỏi side-effect executor có operationId.

### Staging và publish toàn batch

Các shard ghi staging theo (runId,taskKey,outputRevision). Coordinator đợi đủ required shards và validation trước khi atomic publish một revision. Nếu shard C lỗi nhưng A/B thành công, không công bố báo cáo thiếu C như final. Khi retry, staging đã hợp lệ chỉ được reuse nếu cùng input snapshot, schema, rule và dependencies.

### Transactional outbox

Nếu cập nhật DB rồi phát event downstream, ghi business change và outbox trong một DB transaction. Publisher giao message có retry/idempotency key; consumer vẫn phải dedup vì ACK mất có thể gây redelivery. Không giữ transaction DB mở trong chuỗi HTTP retry kéo dài.

## 16. Reproducibility manifest: Không để dependency ẩn quyết định kết quả

Một lần chạy muốn kiểm toán và tái lập cần lưu các chiều metadata:

~~~yaml
runId: sample-run-S42-v3
dataset: daily-payment-summary
inputSnapshotId: S42
inputFingerprint: sha256-canonical-input-manifest
logicalIdentityContract: tenantId-eventId-v1
schemaVersion: payment-clean-v3
normalizationVersion: normalize-v2
algorithmVersion: daily-sum-v3
codeBuild: example-build-revision
referenceSnapshotId: catalog-C17
eventTimeZone: UTC
windowSpecVersion: day-utc-v1
dedupPolicy: identical-payload-or-conflict
decimalPolicy: USD-scale-2-exact
partitionHashVersion: key-hash-v1
outputRevision: R7
publishPolicy: validate-then-swap
~~~

Đây là manifest **minh họa**, không phải cấu hình cho một framework cụ thể. Các phiên bản phải trỏ tới artifact/snapshot bất biến có thể tìm lại được.

| Phụ thuộc | Nếu không pin | Cách kiểm soát |
| --- | --- | --- |
| Input | File/CDC đổi trong lúc chạy | Snapshot ID, checksum, source ranges |
| Algorithm | Code đổi rounding/dedup | Build và semantic rule version |
| Config | Feature flags/threshold đổi | Config snapshot |
| Reference | JOIN lấy bản hiện tại khác nhau | As-of/reference snapshot |
| Timezone/locale | Parse ngày/tiền khác | ZoneId, Locale, canonical form |
| Precision | Reduction order làm lệch bit | Exact math hoặc tolerance contract |
| Sampling | Random thay đổi | Stable hash + seed/version |
| Partition scheme | State placement đổi | Hash/serializer version và migration |
| Window policy | Accepted late set thay đổi | Watermark trace/cutoff/lateness |
| State schema | Checkpoint không restore | Migration version |
| Sink | Revision cũ ghi đè mới | Conditional write + fencing |

**Chỉ dùng một nhãn algorithmVersion là chưa đủ** nếu dimension hoặc input snapshot bị cập nhật hồi tố. Cùng tên version nhưng \(I\) hoặc \(D\) khác thì không còn cùng phép tính.

### Canonical fingerprint

Để so hash giữa các run:

1. Chọn chính xác những trường thuộc output logic.
2. Chuẩn hóa decimal, timestamp, null và Unicode theo contract.
3. Sắp xếp record bằng khóa đầy đủ.
4. Định nghĩa thứ tự field và UTF-8 encoding.
5. Định nghĩa newline, escape và cách serialize BigDecimal.
6. Hash chính **canonical bytes** đã xuất bản.
7. Giữ cả count/sum, manifest và digest để điều tra khi khác.

Không hash trực tiếp serialization ngẫu nhiên của HashMap hay file có metadata timestamp rồi coi đó là bằng chứng semantic determinism. Khi byte khác, trước hết cần phân biệt **sai dữ liệu** với **khác cách định dạng**.

## 17. Khi tối ưu hiệu năng làm lộ tính không xác định

Một pipeline nhiều nút phải cân bằng throughput, độ trễ và tính tái lập. Một tối ưu tốt khi chạy tuần tự có thể gây kết quả khác khi xử lý theo partials.

| Tối ưu | Lợi ích | Rủi ro | Biện pháp |
| --- | --- | --- | --- |
| Parallel map/filter | Tăng CPU throughput | Lambda dùng shared mutable state | Dùng pure functions và state riêng |
| Parallel reduce | Tính aggregate nhanh | Merge không associative hoặc dùng double | Merge law, exact arithmetic/tolerance |
| Repartition | Tăng workers | Keyed state chuyển sai, duplicate | Snapshot/migration/fencing |
| Local pre-aggregation | Giảm shuffle | Dedup chưa xong, count bị nhân | Aggregate trên unique contributions |
| Speculative execution | Giảm latency của worker chậm | Hai attempts cùng xuất output | Stable task key, one logical commit |
| Caching reference | Giảm lookup | Cache nodes khác version | Pinned reference snapshot |
| Async enrichment | Tăng concurrency | Response đến khác thứ tự; lookup mutable | Version/as-of query, output ordering policy |
| Micro-batching | Giảm sink overhead | Source progress không nhất quán | Commit range và idempotency |
| Early window trigger | Có kết quả sớm | Revision cũ ghi đè mới | Window key/revision + sink conditional update |
| Approximate sketch | Giảm state | Merge không tương thích, seed không cố định | Algorithm/seed/version/tolerance |
| Random sampling | Giảm số dữ liệu xử lý | Mỗi worker chọn mẫu khác | Stable key-based sampling |

### Speculative execution và task identity

Một task chậm có thể được chạy hai lần trên hai worker, lấy kết quả của attempt đến sớm. Dù hai attempt tính cùng kết quả, **không được append cả hai** như những phần độc lập. Coordinator hoặc sink cần chấp nhận **một logical effect** theo taskKey/outputRevision và fencing token thích hợp.

### Cache version và non-deterministic enrichment

Nếu worker 1 dùng catalog C17 còn worker 2 dùng C18 thì không còn cùng dependency set. Giảm latency bằng cache chỉ hợp lệ khi mọi worker biết và dùng **reference version đã pin**, hoặc kết quả enrichment được lưu cùng provenance và có quy trình sửa khi reference đổi.

### Approximation cần hợp đồng riêng

Với sketch ước lượng cardinality hoặc percentile, hai cấu hình có thể cho kết quả hơi khác. Không gọi mọi chênh lệch “nondeterministic lỗi” nếu thuật toán đã được thiết kế xấp xỉ, nhưng phải nêu:

- Accuracy/error bound, mức tin cậy hoặc tolerance phù hợp.
- Seed và hash algorithm ổn định nếu cần tái lập.
- Merge compatibility giữa sketch instances.
- Cách xử lý cùng event xuất hiện nhiều lần.
- Phiên bản serialize/checkpoint và thay đổi reference.
- Acceptance test đúng với tính chất của thuật toán, không lấy kết quả chính xác giả làm oracle nếu chỉ có ước lượng.

**Xấp xỉ không phải giấy phép để mất dữ liệu không báo.** Hệ thống vẫn phải xác định input scope và trạng thái completeness độc lập với sai số của sketch.

### Determinism và backpressure

Nếu nguồn gửi 10.000 event/s nhưng sink chỉ commit 8.000 event/s, backlog có thể tăng 2.000 event/s. Sau 60 giây là khoảng **120.000 events chưa theo kịp**, trong mô hình đơn giản chưa tính buffering/retention.

Để không thay đổi accepted set tùy ý:

- Dùng bounded queue và backpressure tới nguồn.
- Dùng retry budget, timeout và giới hạn inflight requests.
- Đảm bảo queued/pending events còn đường replay bền vững.
- Không tự đẩy watermark giả để giảm state khi downstream chậm.
- Nếu load shedding/sampling được phép, ghi policy và coverage vào manifest.

**Tính xác định không loại bỏ bài toán capacity.** Một pipeline ra kết quả đúng khi thử trên 100 events vẫn có thể bỏ dữ liệu hoặc timeout ở tải sản xuất nếu queue và checkpoint không được thiết kế.

## 18. Kiểm chứng tính xác định bằng bất biến và fault injection

Không chỉ chạy hai lần rồi so tổng. Một kế hoạch QA cần kiểm tra giá trị **từng khóa**, số input, duplicate, phiên bản và ranh giới trạng thái.

### 18.1. Bất biến cho fixture

Tập raw chứa 11 messages:

\[
N_{\mathrm{raw}}=
N_{\mathrm{unique}}+N_{\mathrm{replays}}
=9+2=11.
\]

Số event unique theo ngày:

\[
N_{26/11}=3,\quad N_{27/11}=3,\quad N_{28/11}=3.
\]

Tổng mỗi ngày:

\[
T_{26/11}=170,\quad T_{27/11}=80,\quad T_{28/11}=145.
\]

Tổng toàn snapshot:

\[
T=170+80+145=395\ \mathrm{USD}.
\]

Theo sản phẩm:

\[
T_A=175,\quad T_B=140,\quad T_C=80,\quad
T_A+T_B+T_C=395.
\]

Tất cả phép đối soát phải dùng cùng snapshot, cùng currency, cùng canonicalization và cùng ruleVersion. Số **raw deliveries** không được thay thành số **unique business events** khi tính tiền.

### 18.2. Ma trận kiểm thử chức năng

| Test | Thay đổi có chủ đích | Kết quả kỳ vọng |
| --- | --- | --- |
| Topology 2 nút | Chia theo hash eventId | 9 unique, tổng 395.00 |
| Topology 3, 4, 5 nút | Thay cách phân vùng | Cùng từng (day,product) |
| Đảo thứ tự input | Shuffle cùng multiset | Cùng Summary canonical |
| Thay thứ tự shard merge | Merge partials ngược | Kết quả tương đương |
| Chạy nhiều threads | parallelStream với local state | Không race hoặc lost update |
| Replay E03/E09 | Cùng ID/payload | Không nhân tổng/count |
| Replay tới partition khác | Thay routing/version ở test | Global dedup vẫn không nhân effect |
| Cùng eventId khác amount | E03=31.00 thay vì 30.00 | Conflict, không first-wins |
| Amount 10.0 vs 10.00 | Contract normalize về scale 2 | Canonical equality như nhau |
| Amount 10.005 | Không làm tròn ngầm | Invalid/quarantine theo contract |
| eventId có khoảng trắng | Contract trim | Route và dedup dựa trên ID canonical |
| Product case khác | A và a theo policy | Kết quả theo một canonical product |
| Unknown product | Product D | Invalid, không tự merge vào A/B/C |
| Currency khác | USD và EUR | Không cộng chung tổng tiền |
| Null field | ID hoặc timestamp thiếu | Decision rõ, không mất dòng không dấu vết |
| Group A/B ngang tổng | Top-K tiebreak | Thứ tự/giá trị ổn định |
| Latest record trùng timestamp | Hai versions cùng time | Dùng authoritative sequence hoặc conflict |
| Average theo chunks khác nhau | 10,20,90 | Merge sum/count ra 40, không ra 52.5 |
| Double sum non-associative | Giá trị lệch scale lớn | Contract tolerance hoặc exact strategy |
| JOIN dimension đổi version | C17 vs C18 | Run khác dependency, không so như cùng input |
| Temporal JOIN overlapping | Một fact khớp hai rows | Data quality failure, không nhân tiền |
| EventTime đảo thứ tự | Cùng timestamp data | Window key ổn định |
| Watermark trace khác | Chốt window khác | Không tuyên bố accepted set giống nếu policy phụ thuộc trace |
| State schema nâng phiên bản | sum → (sum,count) | Migration/rebuild; không restore giả |
| Sink nhận rev2 trước rev1 | Mạng reorder | Latest revision vẫn rev2 |
| Stale worker sau rebalance | Epoch cũ | Reject late commit |
| Replay sau mất ACK | Same logical event | One effect tại sink |
| Speculative duplicate task | Hai attempts cùng taskKey | Một logical publish |
| Empty shard/partition | Không có event | Identity aggregate, không phát payment giả |
| Backpressure kéo dài | Sink chậm hơn nguồn | Dữ liệu pending còn nơi replay, lag được đo |

### 18.3. Property-based/metamorphic tests

Thay vì chỉ fixture cố định, sinh nhiều tập thanh toán hợp lệ với **seed được ghi lại**, cùng source identity contract và decimal rules. Với mỗi tập:

1. Tạo một kết quả tham chiếu tuần tự từ tập event unique.
2. Chia event vào 1, 2, 3, 5, 8 partitions.
3. Shuffle thứ tự input và thứ tự merge partials.
4. Thêm replay giống hệt ở những source positions khác.
5. So Map theo từng key (day,productId,currency), count và sum.
6. Thêm một conflict cùng eventId nhưng payload khác; assert fail đúng reason.
7. Nếu phép merge là kết hợp/giao hoán, thử luật trên nhiều bộ partial states:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c)
\]

\[
a\oplus b=b\oplus a.
\]

8. Chạy lại cùng seed, ruleVersion và fixture để mọi lỗi có thể tái hiện.

**Không so Set nếu cần kiểm tra multiplicity**: Set tự xóa replay có thể che một lỗi ở bước ingest. Nên so multiset của deliveries và Map unique business events riêng.

### 18.4. Fault injection cho state và sink

Một test recovery nên gây lỗi tại:

1. Sau fetch nhưng trước normalize.
2. Sau normalize nhưng trước cập nhật state.
3. Sau cập nhật RAM nhưng trước checkpoint.
4. Sau checkpoint nhưng trước sink commit.
5. Sau sink commit nhưng trước source ACK.
6. Trong lúc chuyển key-group sang worker khác.
7. Khi worker cũ tiếp tục ghi với epoch hết hạn.
8. Trong lúc một output revision đang được publish.
9. Khi reference snapshot hoặc serializer không tìm thấy.
10. Khi queue quá tải/backpressure và late events cùng xảy ra.

Với mỗi điểm lỗi, ghi **source range**, **checkpoint**, **output revision**, **attempts** và **business result**. Kết quả sau phục hồi phải khớp oracle theo input/policy tương ứng, không chỉ chứng minh job đã restart thành công.

### 18.5. So sánh batch và streaming đúng phạm vi

Nếu batch oracle đọc toàn bộ 11 raw rồi dedup thành 9 unique, trong khi streaming window policy đưa một số event đến quá hạn sang side output, hai đường có **accepted set khác nhau**. Muốn kết luận determinism, phải:

- So trên **cùng event IDs và cutoff**; hoặc
- So cả kết quả streaming và các late side decisions/corrections; hoặc
- Dùng batch oracle áp lại chính sách thời gian giống streaming.

**Không quy mọi chênh lệch với batch thành lỗi của phép reduce** khi sự khác nhau thực sự đến từ input scope hoặc finality policy.

## 19. Bài thực hành tăng dần

### Bài 1 — Định nghĩa mức tính xác định

Cho hai output có cùng Map doanh thu nhưng thứ tự dòng CSV đảo khác nhau. Hãy phân biệt business equivalence, canonical representation và bit-for-bit reproducibility.

**Đạt khi:** Nêu được khi nào phải sort field/record và pin serialize version.

### Bài 2 — Phép gộp có luật nào?

Xem sum, count, average, subtract, string concatenate, max theo amount và first-wins. Với mỗi phép, xác định associativity/commutativity, phần tử đơn vị và điều kiện tie.

**Đạt khi:** Chỉ ra average-of-averages sai; thiết kế state (sum,count).

### Bài 3 — Chạy Java 17 với nhiều topologies

Sử dụng DistributedDeterminismDemo. Chạy lần lượt nodeCount=2,3,4,5 và xáo trộn input nhiều lần với các seed khác nhau.

**Đạt khi:** Mọi Summary giữ đúng 9 unique, 2 replay, 8 group keys và 395.00 USD; kiểm tra từng ngày/product.

### Bài 4 — Phá tính xác định có chủ đích

Thay sameOrFail bằng “return a” (first-wins), sau đó tạo hai bản E03 khác amount và đảo thứ tự input. Quan sát tại sao output có thể thay đổi.

**Đạt khi:** Giải thích được first-wins dùng lịch xử lý làm tiebreak ngầm và vì sao conflict phải chặn lại.

### Bài 5 — Thử floating-point reduction

Tạo ba giá trị double \(10^{16},-10^{16},1\), gộp theo hai cây khác nhau. Viết lại bằng BigDecimal hoặc nêu tolerance policy hợp lệ cho loại dữ liệu.

**Đạt khi:** Phân biệt không associative bit-for-bit với tính đúng theo business contract.

### Bài 6 — Temporal JOIN và reference snapshot

Cho product SKU-7 đổi category từ A sang B có hiệu lực 28/11, và payment ngày 26/11. So kết quả live lookup với as-of JOIN.

**Đạt khi:** Pin snapshot/as-of valid-time, kiểm tra cardinality một fact → một dimension row.

### Bài 7 — Window event-time và late policy

Cho sự kiện E50 thuộc window 09:00–09:05 đến sau provisional. So window assignment với accepted set khi grace=0 và grace=2 phút, cùng watermark trace.

**Đạt khi:** Biết vì sao window key vẫn deterministic nhưng accepted set có thể khác theo policy.

### Bài 8 — Speculative execution và stale worker

Hai worker chạy cùng taskKey; epoch=10 tạo rev3, epoch=11 tạo rev4 nhưng sink nhận rev4 trước rev3. Thiết kế conditional upsert và task ownership.

**Đạt khi:** Rev4 không bị ghi đè bởi rev3, một logical effect và provenance còn nguyên.

### Bài 9 — State/checkpoint recovery

Mô phỏng worker đã cập nhật aggregate rồi crash trước checkpoint và sink write. Khôi phục từ checkpoint cũ, replay event rồi xuất revision idempotent.

**Đạt khi:** Output sau restore khớp batch oracle trên cùng snapshot, không double count hay bỏ sót.

### Bài 10 — Kiểm thử tính chất và scale-out

Viết test generator cho 10.000 events gồm replay và skewed product keys. So theo 1, 2, 4, 8 partitions, kiểm tra resource/backpressure và canonical hash của output.

**Đạt khi:** So business result theo từng key, không chỉ hash/total; dùng seed và manifest để tái lập khi phát hiện lỗi.

## 20. Checklist trước khi triển khai xử lý xác định trên nhiều nút

- [ ] Xác định rõ semantic determinism, canonical representation hay bit-for-bit reproducibility.
- [ ] Pin input snapshot/source ranges và logical event identity contract.
- [ ] Pin algorithm/config/schema/normalization/reference versions ảnh hưởng output.
- [ ] Chuẩn hóa amount, currency, timezone và ID trước khi routing/dedup.
- [ ] Không dùng random/time/external live lookup không phiên bản cho business output cần replay.
- [ ] Không để mutable shared Map trong parallelStream hoặc callbacks không đồng bộ.
- [ ] Chọn merge operator có associativity/commutativity phù hợp cách chia việc.
- [ ] Kiểm tra overflow, decimal precision và rounding policy khi merge partials.
- [ ] Không tính average-of-averages thiếu trọng số.
- [ ] Không tổng hợp trước khi giải quyết duplicate identity nếu có khả năng replay.
- [ ] Cùng ID khác payload phải có conflict/version resolution contract, không first-wins tùy lịch.
- [ ] Các phép latest/top-K có comparator và tiebreak được nguồn hoặc nghiệp vụ chấp thuận.
- [ ] Không mặc định encounter/execution order của parallel stream bằng thứ tự mạng.
- [ ] Partition hash/serializer version được ghi và có migration khi scale.
- [ ] Hot keys được xử lý bằng partial combine không chồng lấn logical events.
- [ ] JOIN dùng pinned reference/as-of semantics và kiểm tra cardinality.
- [ ] Window sử dụng event time, watermark, lateness và cutoff theo policy đã nêu.
- [ ] State/checkpoint/source positions được khôi phục ở cùng một ranh giới nhất quán.
- [ ] Rebalance/speculative execution có ownership, lease và fencing chống stale writers.
- [ ] Sink có idempotent key, revision ordering hoặc transaction phù hợp.
- [ ] Staging và published revision tách biệt; publish sau validation đầy đủ.
- [ ] Nếu có external side effects, dùng outbox/inbox hoặc protocol retry không nhân tác động.
- [ ] Output canonical có sorting, field order, decimal/time format và hash version rõ.
- [ ] Metrics tách attempts, raw deliveries, unique events và committed effects.
- [ ] Backpressure/queue/TTL không được làm mất event chưa được xử lý bền vững.
- [ ] Test nhiều partitions, input permutations, partial merge orders và replay.
- [ ] Test conflicting duplicates, floating-point reduction, reference/timezone drift.
- [ ] Inject crash ở checkpoint/sink/ACK, rebalance và publish để kiểm chứng phục hồi.
- [ ] Batch oracle và streaming result được so trên cùng scope hoặc có đối soát side outputs.
- [ ] Ghi manifest và validation summary để giải thích mọi chênh lệch giữa hai runs.

**Điểm cốt lõi:** Tính xác định khi chạy trên nhiều nút không đòi mọi worker luôn có **cùng lịch chạy**. Nó đòi kết quả nghiệp vụ không phụ thuộc thứ tự hợp nhất hoặc vị trí xử lý khi input, code, cấu hình và tham chiếu đã chốt. Trong DATA_PROCESSING, cần phối hợp **canonical identity, phép gộp đúng luật, dedup, as-of JOIN, số học nhất quán, checkpoint, fencing, idempotent sink và kiểm chứng đa topology**. Khi các yếu tố đó được thiết kế rõ, batch, streaming và hệ phân tán có thể tăng quy mô hoặc phục hồi lỗi mà vẫn giữ **cùng kết quả cho cùng dữ liệu và cùng hợp đồng xử lý**.





