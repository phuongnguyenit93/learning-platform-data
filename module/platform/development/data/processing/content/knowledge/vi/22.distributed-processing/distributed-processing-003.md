# Chia dữ liệu theo khóa, khoảng hoặc cách phân phối khác

## 1. Vì sao cần phân phối dữ liệu khi xử lý phân tán?

Trong module **DATA_PROCESSING**, pipeline dữ liệu thường phải đọc từ tệp, collection, truy vấn hoặc luồng sự kiện; sau đó chuẩn hóa, lọc, biến đổi, khử trùng, join, gom nhóm và tổng hợp bằng Java Collections, Stream API hoặc một hệ xử lý batch/streaming phân tán. Một máy không nhất thiết đủ CPU, RAM, I/O hoặc thời gian hoàn thành để xử lý toàn bộ nguồn. **Phân vùng dữ liệu** (*data partitioning*) chia tập bản ghi thành các phần để nhiều worker có thể xử lý độc lập hoặc phối hợp.

Tuy nhiên, phân vùng không chỉ là chia đều số bản ghi. Ta phải giữ đúng **ngữ nghĩa nghiệp vụ**:

- Nếu cần tính tổng đơn hàng theo `customerId`, những bản ghi của cùng khách hàng phải được **gộp kết quả đúng**, dù đi qua các worker khác nhau.
- Nếu cần chọn revision mới nhất của một `orderId`, phải bảo vệ thứ tự và trạng thái theo khóa.
- Nếu cần xử lý một khoảng ngày hoặc tạo tệp sắp xếp toàn cục, **range partitioning** có thể hữu ích.
- Nếu chỉ chạy một phép biến đổi độc lập cho từng record, **round-robin hoặc phân phối theo tải** có thể đủ.
- Nếu một khóa chiếm 70% traffic, hash theo khóa sẽ không tự cân bằng tải dù số partition rất lớn.

Một quyết định phân vùng tốt cần đồng thời giải quyết **tính đúng**, **tài nguyên**, **khả năng mở rộng**, **khả năng phục hồi** và **chi phí chuyển dữ liệu** (*shuffle*).

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **logical partition**, **source partition**, **task/worker**, **node** và **output partition**.
2. So sánh **hash/key partitioning**, **range partitioning**, **round-robin**, **random**, **broadcast**, **custom**, **consistent/rendezvous hashing**.
3. Chọn khóa phù hợp với group, join, dedup, ordering, CDC và event-time window.
4. Thiết kế phân vùng không mất/nhân đôi bản ghi; biết khi nào phải **repartition/shuffle**.
5. Hiểu ảnh hưởng của skew, hot key, hot partition và thay đổi số partition khi chạy.
6. Viết ví dụ Java 17 dùng `List`, `Map`, `Collectors.groupingBy`, hàm hash có version và ranh giới thời gian rõ.
7. Thiết kế partial aggregate, partition-local state, checkpoint, idempotency và resharding.
8. Đo và kiểm thử phân phối dữ liệu trên batch, streaming và cụm nhiều node.

## 2. Phân vùng có nhiều cấp và không nên trộn lẫn

| Khái niệm | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Source partition** | Phân đoạn có thẩm quyền của nguồn dữ liệu | Kafka topic partition 0; file split 10 |
| **Logical processing partition** | Tập bản ghi được gán theo hàm phân phối trong một stage | `partition(customerId) = 3` |
| **Task** | Một đơn vị công việc xử lý một hoặc nhiều partition | Task xử lý partitions 3 và 7 |
| **Worker/executor** | Process/thread/container thực thi task | Worker-2 nhận task partition 3 |
| **Physical node** | Máy/VM/pod host tài nguyên | Node A có hai worker |
| **Output partition** | Phần dữ liệu kết quả được ghi theo một hợp đồng | File `date=2026-11-29/part-0003` |
| **Key group / shard** | Nhóm logic của nhiều keys có thể di chuyển như một đơn vị | Shard 11 được gán cho worker B |
| **Partition plan version** | Phiên bản hàm phân vùng và mapping | `hash-v1/P=8` |

Một `workerId` không phải ID bất biến của bản ghi. Task có thể chuyển từ worker A sang worker B sau rebalance, nhưng **khóa và định danh bản ghi** không được đổi. Tương tự, partition đầu vào Kafka không nhất thiết bằng partition của stage group-by hoặc partition tệp output.

### 2.1. Câu hỏi phải trả lời trước khi phân vùng

- Bản ghi cần đứng cùng khóa với bản ghi nào để giữ đúng phép toán?
- Thứ tự nào phải được giữ: thứ tự nguồn, thứ tự per-key hay thứ tự toàn cục?
- Có cần range query, lọc theo ngày hoặc sort có thứ tự không?
- Số khóa, kích thước và chi phí xử lý mỗi khóa phân phối ra sao?
- Dữ liệu lớn cỡ nào, trần memory/network mỗi worker là bao nhiêu?
- Có thêm/bớt worker hoặc partition trong tương lai không?
- Key/schema/hash/normalization có thay đổi giữa các phiên bản code không?
- Khi retry/resume, có thể tái lập chính xác mapping và checkpoint không?
- Có phép toán cần **all-to-all shuffle** hoặc broadcast dimension không?

**Điểm mấu chốt:** “Phân phối công việc đều” không tự bảo đảm “phép tổng hợp đúng”. Một chiến lược có thể làm đều số bản ghi nhưng phá vỡ tính đồng vị trí của cùng khóa.

## 3. Những bất biến về tính đúng

Giả sử tập nguồn hữu hạn gồm các *occurrence* hợp lệ và hàm gán partition `p(record)` cho đúng một partition đích.

### 3.1. Phủ hết, không chồng lấp ngoài ý muốn

Nếu đây là phân vùng **một-một**:

\[
N_{\text{input occurrences}}
=\sum_{i=0}^{P-1}N_{\text{partition }i}.
\]

Mỗi occurrence phải được chuyển tới **đúng một** partition, không rơi vào hai partition hoặc biến mất. Khi replay, metric về các **attempt** có thể tăng; bất biến này cần áp dụng cho tập occurrence logic của cùng snapshot/epoch, không đếm mọi attempt là dữ liệu mới.

Có ngoại lệ có chủ đích:

- **Broadcast:** mỗi record tham chiếu được sao tới nhiều worker; output copy count lớn hơn input.
- **Hopping windows:** một event có thể tham gia nhiều window.
- **Join một-nhiều hoặc flatMap:** có thể tạo nhiều output từ một input.
- **Replication cho fault tolerance:** tạo nhiều bản lưu vật lý nhưng không được coi đó là nhiều sự kiện nghiệp vụ.

Các phép ngoại lệ phải có bất biến riêng, không ép công thức một-một.

### 3.2. Cùng khóa khi thao tác yêu cầu locality

Với hash partition theo `customerId`:

\[
key(a)=key(b)\Rightarrow partition(a)=partition(b)
\]

**chỉ khi** cùng hàm chuẩn hóa khóa, cùng phiên bản hash, cùng `P` và cùng partition plan. Điều kiện này giúp mọi bản ghi của một khóa **trong phạm vi đầu vào đã được định nghĩa** đến cùng partition.

Nhưng đây không phải yêu cầu cho mọi phép toán. Một sum có thể chia cùng khóa thành nhiều **partial aggregates** rồi merge chính xác, còn thao tác phụ thuộc thứ tự hoặc unique constraint phải có thêm cơ chế kiểm soát.

### 3.3. Một partition không bảo đảm thứ tự toàn cục

Nếu nguồn đã có thứ tự `offset` trong một Kafka partition, việc giữ cùng khóa tại một task có thể hỗ trợ thứ tự theo nguồn, nhưng:

- Có thể có nhiều source partition chứa cùng business key.
- Worker song song hoặc async requests có thể hoàn tất khác thứ tự nhận.
- Timestamp nghiệp vụ (`eventTime`) không bằng offset/processing time.
- Rebalance có thể làm task khác tiếp quản; cần fencing/checkpoint.

Không suy ra “cùng worker” là “cùng thứ tự toàn cục”. Nếu order-sensitive, phải ghi rõ **thứ tự theo nguồn hay revision**, hợp đồng ghi output và khả năng replay.

## 4. So sánh các chiến lược phân vùng

| Chiến lược | Quy tắc | Ưu điểm | Nhược điểm / lưu ý |
| --- | --- | --- | --- |
| **Hash by key** | `floorMod(hash(key), P)` | Cùng key tới cùng partition; thường phân phối khá đều khi key đa dạng | Skew/hot key; đổi P làm remap nhiều key |
| **Range** | Ranh giới `[lower,upper)` | Hữu ích cho range scan, sort, partition pruning | Hot range; cần ước lượng quantile và biên ổn định |
| **Round-robin** | Luân phiên 0,1,...,`P-1` | Cân bằng **số lượng record** nếu chi phí đồng đều | Cùng key có thể ở nhiều partition; không giữ order/dedup local |
| **Random** | Chọn đích ngẫu nhiên | Đơn giản, giảm tập trung theo key | Khó tái lập khi retry; không hỗ trợ key locality |
| **Least-loaded/adaptive** | Chọn worker dựa trên tải | Có thể giảm mất cân bằng động | Dễ phá key locality; cần feedback và version |
| **Consistent hash** | Ánh xạ key trên vòng băm và virtual nodes | Giảm phần key phải di chuyển khi thêm/bớt node so với modulo trong một số mô hình | Cần thống nhất hash ring/weights/version; virtual-node skew |
| **Rendezvous hashing** | Chọn node có score cao nhất cho key | Dễ diễn đạt phân bổ và thay membership | Tính score cho nhiều node; cần hash/version/membership thống nhất |
| **Composite key** | Hash `(tenantId,orderId)` | Phản ánh ngữ nghĩa nhiều trường | Serialize/canonicalize phải rõ để tránh collision do nối chuỗi |
| **Custom domain routing** | Theo vùng, ngày, loại dữ liệu, SLA | Tối ưu locality, compliance hoặc chi phí | Skew, phức tạp, cần fallback |
| **Broadcast dimension** | Sao một bảng tham chiếu tới nhiều worker | Tránh shuffle fact khi dimension nhỏ | Tốn RAM; cần version/snapshot và consistency |
| **Hybrid hash + range** | Chia ngày rồi hash theo key bên trong | Pruning theo ngày và song song theo key | Cần hai cấp ownership, plan và checkpoint |

Không có chiến lược tối ưu cho mọi mục tiêu. Một workload có thể dùng **range để lưu trữ** nhưng **hash để xử lý group-by**; hai cấp phân vùng không nhất thiết giống nhau.

## 5. Phân vùng theo khóa: hash partitioning

Một phép phân phối thường gặp:

\[
partition(k)=\operatorname{floorMod}(H(k),P),
\]

trong đó:

- `k`: khóa logic đã được chuẩn hóa.
- `H`: thuật toán hash có phiên bản, kết quả integer.
- `P > 0`: số partition logic.
- `floorMod`: phép modulo không âm ngay cả khi hash âm.

### 5.1. Khi nào dùng?

Hash theo khóa phù hợp cho:

- `groupingBy(customerId)`, sum/count theo khách hàng.
- Dedup hoặc state latest theo `eventId/orderId`.
- Join hai nguồn lớn cùng khóa, khi có thể dùng cùng partition plan.
- Keyed windows `(customerId, windowStart)` khi cần gom state theo customer.
- Một số workload CDC cần state của entity nằm cùng owner.

Nhưng **chọn key sai** làm locality sai. Ví dụ order updates phải được áp dụng theo `orderId`; dùng `customerId` có thể tạo hot key rất lớn, còn dùng `eventId` làm mỗi event đi một partition khác nhau nên không gom được state của cùng đơn hàng.

### 5.2. Chọn khóa nghiệp vụ không phải chuyện hình thức

| Nhu cầu | Key gợi ý | Lưu ý |
| --- | --- | --- |
| Tổng doanh thu khách hàng | `(customerId,currency)` hoặc `customerId` tùy phạm vi state | Bảo toàn currency và key normalization |
| Latest revision của đơn hàng | `orderId` | Có ordering/version guard |
| Dedup sự kiện | `(sourceSystem,eventId)` | Không nhất thiết cùng orderId |
| Sessionization theo người dùng | `userId` | Cần state, session gap và late data |
| Join payment–order | `orderId` | Hai phía dùng cùng canonical key |
| Báo cáo theo kho hàng | `warehouseId` | Cẩn thận một kho chiếm hầu hết traffic |
| Tổng hợp theo cửa sổ và nhóm | `(groupKey,windowKey)` nếu muốn phân tán per-window | Chuyển giữa windows, cần grouping contract |

Nếu phải cập nhật **một trạng thái xuyên nhiều cửa sổ theo customer**, partition theo `(customerId,windowStart)` có thể phân tách state của cùng customer. Nếu chỉ tính các cửa sổ độc lập, đó có thể là tối ưu phù hợp. Phải bắt đầu từ *state ownership*.

### 5.3. Cùng khóa không có nghĩa phân phối đều

Một hàm hash tốt phân phối **nhiều khóa độc lập** tương đối đều. Nếu 1 customer tạo 70% records, toàn bộ 70% vẫn tới **một partition** để giữ key locality. Hash khác hoặc tăng P không chữa hot key nếu không thay mô hình tính toán (ví dụ partial aggregate có thể merge).

### 5.4. Đừng phụ thuộc hash không ổn định hoặc khác ngôn ngữ

Định nghĩa hash phải nêu:

- Cách serialize khóa thành bytes: UTF-8, delimiter/length-prefix, thứ tự các trường.
- Unicode normalization, trim, case folding và xử lý null.
- Thuật toán hash + seed + version.
- Integer sign/overflow, modulo hoặc mapping.
- Số partition `P`, membership/ownership version.
- Mức thay đổi cho phép khi đổi runtime/ngôn ngữ.

Không dùng `Object.hashCode()` của một đối tượng tùy biến làm khóa phân vùng bền vững giữa JVM nếu implement có thể thay đổi. `String.hashCode()` trong Java có công thức xác định, nhưng **không mặc nhiên là chuẩn hash chung** với producer Python, Go hoặc Kafka partitioner; phải thống nhất hàm cụ thể.

## 6. Phân vùng theo khoảng: range partitioning

Với một tập ranh giới được sắp tăng:

~~~text
bounds = [2026-11-29T17:00:00Z,
          2026-11-30T17:00:00Z]

p0: eventTime < bound[0]
p1: bound[0] <= eventTime < bound[1]
p2: eventTime >= bound[1]
~~~

Giữ quy tắc **cận dưới bao gồm, cận trên không bao gồm** giúp record đúng tại ranh giới chỉ thuộc **một** partition. Ví dụ 17:00Z ngày 29/11 tương ứng 00:00 ngày 30/11 tại Việt Nam; đây chỉ là ví dụ range theo `Instant`, không tự động là lịch businessDate nếu có cutoff khác.

### 6.1. Lợi ích của range partition

- **Partition pruning:** truy vấn một khoảng chỉ phải đọc các partition liên quan.
- **Partial sort:** mỗi partition chứa một khoảng của trường sort; nếu **mỗi partition tự được sort** và các khoảng không chồng lấp, có thể ghép theo thứ tự range để tạo output có thứ tự toàn cục.
- **Backfill theo thời gian:** dễ xác định ngày/tháng cần tính lại.
- **Range scan/retention:** lưu trữ và xóa theo kỳ dễ hơn.
- **Tối ưu I/O:** đọc các khoảng địa lý/số ID phù hợp với nơi lưu.

Range partition chỉ quyết định **membership**, không tự sắp xếp phần tử bên trong. Hai partition có đúng ranh giới nhưng dữ liệu trong mỗi partition vẫn unordered thì nối chúng không cho danh sách đã sort hoàn chỉnh.

### 6.2. Biên phải do hợp đồng nguồn quyết định

Với khóa số và khoảng:

~~~text
p0: id < 1000
p1: 1000 <= id < 2000
p2: id >= 2000
~~~

Record `id=1000` thuộc p1. Nếu code của hai task dùng `<= 1000` cùng lúc, có thể **nhân đôi** tại ranh giới. Nếu một bên dùng `<1000` và bên kia dùng `>1000`, có thể **bỏ sót**.

Cần lưu `bounds` theo version, xác minh **tăng nghiêm ngặt**, không có null/NaN không được định nghĩa, và có chính sách cho out-of-range/oversized record.

### 6.3. Range skew và dữ liệu không đều

Nếu 90% giao dịch thuộc hôm nay còn 10% thuộc tháng trước, chia đều theo **độ dài thời gian** không làm đều số record. Có thể:

- Dùng histogram/quantiles để chọn range boundaries gần cân bằng theo số record/bytes/cost.
- Chia nhỏ hot range theo subrange hoặc thêm hash buckets.
- Tách range storage với hash processing, shuffle khi cần.
- Theo dõi chi phí thực tế, không chỉ record count.

Quantile partitioning theo dữ liệu quan sát có thể thay bounds theo từng run; cần **plan version** để retry/resume và đọc output đúng.

## 7. Round-robin, random và phân phối theo tải

### 7.1. Round-robin

~~~text
P = 3
input:  a b c d e f g h
part:   0 1 2 0 1 2 0 1
~~~

Round-robin phân phối khá đều theo **số record** với một chuỗi đầu vào và bộ đếm duy nhất. Nhưng nếu mỗi worker có bộ đếm riêng, nếu nguồn được đọc khác thứ tự, hoặc có nhiều producer độc lập, bản ghi có thể đi tới các đích khác giữa retry.

**Phù hợp:** parse/validate/normalize độc lập theo record khi phép tính không yêu cầu key locality. **Không phù hợp trực tiếp:** dedup xuyên record, join theo key hoặc update state của cùng order mà không có bước repartition tiếp theo.

### 7.2. Random distribution

Chọn partition ngẫu nhiên giúp tránh phụ thuộc thứ tự nguồn ở một số workload, nhưng khó tái lập khi replay. Nếu random được seed theo **event identity + plan version**, phân phối trở thành deterministic (một dạng hash) thay vì random mỗi attempt.

Không dựa vào `Random.nextInt(P)` với seed lấy từ thời gian hiện tại để quyết định owner của state cần phục hồi, vì sau restart mapping có thể đổi.

### 7.3. Least-loaded/adaptive routing

Một router có thể gửi bản ghi mới tới worker đang ít task/CPU nhất. Điều này hữu ích cho các **stateless tasks**, nhưng nếu hai events của cùng customer đến hai worker khác nhau mà mỗi worker giữ aggregate riêng, tính toán sẽ sai trừ khi có bước merge.

Cũng cần cân nhắc **feedback trễ** và “herd behavior”: nhiều router cùng thấy node A nhẹ tải rồi đồng loạt đẩy vào A. Hạn mức inflight, capacity feedback, retry và circuit breaker phải được điều phối.

## 8. Java 17: ba chiến lược phân vùng chạy được

Ví dụ dưới đây dùng `List`, `Map`, `Stream API`, `Instant` và `BigDecimal`. Mục tiêu là minh họa **quy tắc mapping nhất quán trong một partition plan** chứ không giả lập cả cluster hoặc bảo đảm checkpoint.

Hợp đồng:

- `customerId` đã canonical hóa (trim và yêu cầu không trống); ví dụ dùng chuỗi ASCII đơn giản.
- Hash **FNV-1a 32-bit trên UTF-8** là một quy ước minh họa có tên/version; không tự đồng nhất với partitioner của Kafka/Spark/Flink.
- `Math.floorMod` giữ partition ID không âm cả khi hash âm.
- Range boundaries tăng nghiêm ngặt, ranh giới `[start,end)`.
- Round-robin dùng vị trí trong danh sách input **đã có thứ tự**, không cam kết ổn định trên nhiều worker hoặc các lần đọc khác thứ tự.
- Amount là USD để tập trung vào phân vùng; `BigDecimal` không dùng `double` để cộng tiền.

~~~java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class PartitionStrategiesExample {

    record Payment(
        String eventId,
        String customerId,
        Instant occurredAt,
        BigDecimal amount
    ) {}

    static String canonicalKey(Payment p) {
        Objects.requireNonNull(p, "payment");
        if (p.customerId() == null) {
            throw new IllegalArgumentException("Null customerId");
        }
        String key = p.customerId().trim();
        if (key.isEmpty()) {
            throw new IllegalArgumentException("Empty customerId");
        }
        return key;
    }

    // FNV-1a 32-bit phiên bản minh họa; Java int overflow
    // được định nghĩa rõ theo phép toán số nguyên 32-bit.
    static int fnv1a32(String value) {
        int hash = 0x811c9dc5;
        for (byte b : value.getBytes(StandardCharsets.UTF_8)) {
            hash ^= (b & 0xff);
            hash *= 0x01000193;
        }
        return hash;
    }

    static int byKey(Payment p, int partitions) {
        if (partitions <= 0) {
            throw new IllegalArgumentException("partitions > 0");
        }
        return Math.floorMod(
            fnv1a32(canonicalKey(p)), partitions);
    }

    // Bounds tăng nghiêm ngặt. Mỗi bound bắt đầu
    // một partition mới; record đúng bound thuộc phía sau.
    static int byRange(Instant timestamp, List<Instant> bounds) {
        Objects.requireNonNull(timestamp, "timestamp");
        Objects.requireNonNull(bounds, "bounds");
        for (int i = 0; i < bounds.size(); i++) {
            Instant bound = Objects.requireNonNull(
                bounds.get(i), "range bound");
            if (i > 0 && !bound.isAfter(bounds.get(i - 1))) {
                throw new IllegalArgumentException(
                    "Bounds must be strictly increasing");
            }
        }
        int index = 0;
        while (index < bounds.size()
                && !timestamp.isBefore(bounds.get(index))) {
            index++;
        }
        return index;
    }

    static <T> Map<Integer, List<T>> partition(
            List<T> input,
            java.util.function.ToIntFunction<T> router) {
        return input.stream().collect(Collectors.groupingBy(
            router::applyAsInt,
            TreeMap::new,
            Collectors.toList()
        ));
    }

    public static void main(String[] args) {
        List<Payment> rows = List.of(
            new Payment("e1", "A",
                Instant.parse("2026-11-29T16:59:59Z"),
                new BigDecimal("10.00")),
            new Payment("e2", "A",
                Instant.parse("2026-11-29T17:00:00Z"),
                new BigDecimal("5.00")),
            new Payment("e3", "B",
                Instant.parse("2026-11-30T16:59:59Z"),
                new BigDecimal("7.50")),
            new Payment("e4", "C",
                Instant.parse("2026-11-30T17:00:00Z"),
                new BigDecimal("3.00")),
            new Payment("e5", "A",
                Instant.parse("2026-11-30T17:00:01Z"),
                new BigDecimal("2.50"))
        );

        Map<Integer, List<Payment>> keyPartitions =
            partition(rows, p -> byKey(p, 3));

        // Cùng canonical customerId A tới cùng partition.
        int pA = byKey(rows.get(0), 3);
        if (byKey(rows.get(1), 3) != pA
                || byKey(rows.get(4), 3) != pA) {
            throw new AssertionError("Key locality broken");
        }
        System.out.println(keyPartitions.keySet());
        System.out.println("A partition: " + pA);

        List<Instant> bounds = List.of(
            Instant.parse("2026-11-29T17:00:00Z"),
            Instant.parse("2026-11-30T17:00:00Z")
        );
        Map<Integer, List<Payment>> ranges =
            partition(rows, p -> byRange(p.occurredAt(), bounds));
        System.out.println(
            ranges.entrySet().stream()
                .map(e -> e.getKey() + ":" + e.getValue().size())
                .toList()
        );
        // [0:1, 1:2, 2:2]

        int count = 3;
        Map<Integer, List<Payment>> roundRobin =
            IntStream.range(0, rows.size()).boxed()
                .collect(Collectors.groupingBy(
                    i -> Math.floorMod(i, count),
                    TreeMap::new,
                    Collectors.mapping(rows::get,
                        Collectors.toList())
                ));
        System.out.println(
            roundRobin.entrySet().stream()
                .map(e -> e.getKey() + ":" + e.getValue().size())
                .toList()
        );
        // [0:2, 1:2, 2:1]
    }
}
~~~

### 8.1. Điều mã chứng minh và chưa chứng minh

Ví dụ cho thấy:

1. Key `A` được hash lặp lại ra một partition khi **key và plan giữ nguyên**.
2. Range partition chia theo ranh giới bất biến: e2 đúng ranh giới 17:00 thuộc partition kế.
3. Round-robin cân bằng số record khi input đã là một danh sách có thứ tự.
4. `Collectors.groupingBy` tạo các danh sách theo partition trong RAM — **chỉ hợp lý cho tập minh họa nhỏ**, không phải kiến trúc xử lý nguồn vô hạn.

Ví dụ **không** có source checkpoint, network shuffle, phân tán thực sự, durable state hoặc idempotent sink. Để vận hành production, cần đọc/ghi tuần tự có giới hạn, quản lý batch/queue và giao thức phục hồi.

### 8.2. Hash consistency và Unicode

Dù FNV-1a sử dụng UTF-8 ổn định, hai chuỗi nhìn giống nhau có thể có dạng Unicode khác, ví dụ ký tự có dấu dựng sẵn so với base + combining mark. Nếu `customerId` là văn bản người dùng nhập, có thể cần `Normalizer.normalize(key, Form.NFC)` và chính sách case folding theo domain. Không tự chuyển mã định danh nhạy phân biệt hoa/thường sang lowercase nếu nguồn định nghĩa `AbC` và `abc` là hai customer khác nhau.

Muốn hai service Java/Go/Python cùng tính partition, phải chia sẻ **hợp đồng serialization/hash/test vectors**. Không suy từ tên “FNV” là đã đầy đủ khi chưa thống nhất signedness, encoding, seed và modulo.

### 8.3. Composite key phải serialize không mơ hồ

Không nên nối tùy tiện:

~~~text
tenant="AB", order="C" -> "ABC"
tenant="A",  order="BC" -> "ABC"   // collision do encoding
~~~

Có thể dùng length-prefix hoặc định dạng byte canonical:

~~~text
len(tenant) || UTF8(tenant) || len(order) || UTF8(order)
~~~

Có thể có hash collision của thuật toán hash, nhưng **collision hash** chỉ làm hai khóa khác nhau cùng partition; nó **không được** làm hai khóa khác nhau bị coi là **cùng business key** trong state. Mã dedup/group phải so sánh khóa thật, không chỉ hash 32-bit.

## 9. Hash partition: skew, hot key và giới hạn cân bằng

Giả sử 1 triệu events phân phối theo customerId:

| Khách hàng | Events | Tỷ lệ |
| --- | ---: | ---: |
| A | 700.000 | 70% |
| B | 120.000 | 12% |
| C | 80.000 | 8% |
| Các khách còn lại | 100.000 | 10% |
| **Tổng** | **1.000.000** | **100%** |

Nếu partition theo customerId và tất cả A phải xử lý tuần tự, **một partition luôn nhận ít nhất 70%** traffic. Tăng P từ 4 lên 32 không làm các sự kiện A tự phân bố ra 32 nơi. Những partition khác có thể rảnh trong khi A quá tải.

### 9.1. Phân biệt các kiểu skew

- **Key frequency skew:** một khóa xuất hiện quá nhiều.
- **Size skew:** số record tương tự nhưng một partition có nhiều payload lớn.
- **Compute skew:** một số record hoặc key cần xử lý phức tạp hơn.
- **State skew:** một nhóm giữ state lớn bất thường, dù input rate không cao.
- **Temporal skew:** các hot range/window thay đổi theo giờ hoặc theo mùa.
- **Join skew:** một khóa join có fanout lớn, gây output bùng nổ.
- **Partitioning skew:** hàm routing/biên range khiến nhiều key dồn một đích.

Không chỉ đếm `records_per_partition` rồi kết luận cân bằng; cần đo bytes, CPU, task duration, state bytes, spill và network shuffle.

### 9.2. Hot key salting có điều kiện

Nếu phép tính là **SUM/COUNT** có thể chia thành partial aggregates:

1. Trước tiên dedup theo event identity trên phạm vi cần thiết.
2. Với hot customer A, tạo subkey `(customerId, saltBucket)`.
3. Phân phối các subkey qua nhiều partition.
4. Tính partial sum/count theo subkey.
5. Merge partials theo customerId bằng phép cộng chính xác và idempotent.

Một salt có thể tính **deterministic từ eventId** để replay của cùng sự kiện đi cùng subkey:

\[
salt=\operatorname{floorMod}(H(eventId),S).
\]

Nhưng salt **không tự tạo dedup xuyên bucket** nếu producer phát hai logical duplicates với eventId khác nhau. Với phép toán phụ thuộc thứ tự hoặc state không thể merge, không được tự salting rồi xem kết quả là đúng.

### 9.3. Khi salting không phù hợp

- Latest revision với yêu cầu thứ tự chính xác theo `orderId` cần một cơ chế merge có version guard; salting mù quáng phá state ownership.
- Sessionization có event gần nhau có thể yêu cầu state của cả session và late merge.
- Một transaction cần atomicity per customer không thể chia tùy ý mà không có giao thức.
- Median/percentile chính xác không được merge chỉ bằng trung bình các partial medians.

Hãy chứng minh phép toán có **tính kết hợp** và bản partial có thể merge đúng. Với `AVG`, giữ `(sum,count)`, không lấy trung bình các trung bình bucket có kích thước khác nhau.

## 10. Consistent hashing, rendezvous hashing và thay đổi số worker

Hash modulo `P` đơn giản nhưng khi đổi P, nhiều khóa có thể chuyển partition. Với stateful pipeline, việc đổi mapping có thể kéo theo lượng **state cần di chuyển** lớn và khả năng xử lý trùng/mất nếu hai worker cùng nhận một khóa.

### 10.1. Consistent hashing

Consistent hashing gán cả key và node/virtual node lên một không gian hash chung, rồi chọn node theo quy tắc vòng băm. Khi thêm/bớt node, nhiều khóa **có thể giữ owner cũ** thay vì remap toàn bộ như modulo trong một số cấu hình.

Nhưng cần xác định:

- Thuật toán hash, ring construction và `virtualNodesPerWorker`.
- Membership version và trọng số node.
- Cách tái cân bằng để không mất thứ tự/state.
- Quy tắc khi node lỗi, tự hồi phục hoặc rollout code khác version.
- Kết quả khi hai coordinator nhìn thấy membership khác nhau.

Ring chỉ cho biết **nơi nên đi tới**, không tự di chuyển state, không tạo transaction và không bảo đảm exactly-once.

### 10.2. Rendezvous (highest-random-weight) hashing

Với tập worker có danh tính ổn định:

\[
owner(key)=\arg\max_{node\in Nodes} H(key,node).
\]

Thêm node mới chủ yếu thu hút những key có score thắng node cũ; những key còn lại có thể giữ owner. Hash và danh sách node phải được mọi participant hiểu giống nhau. Biến thể weighted rendezvous cần công thức weight rõ để tránh lệch capacity.

Không dùng node's ephemeral process ID làm định danh bền vững của shard; sau restart ID thay đổi có thể làm toàn bộ mapping rung lắc.

### 10.3. Logical shards tách khỏi physical workers

Một kiến trúc ổn định hơn có thể:

~~~text
event/customer key
  -> stable logical shard (0..1023)
      -> current owner worker (A/B/C/D)
~~~

Khi worker tăng từ 4 lên 8, có thể **đổi mapping shard→worker** mà không đổi key→logical shard. State vẫn phải được di chuyển/chuyển giao an toàn, nhưng partition plan của event không nhất thiết phải thay.

Phương pháp này hữu ích khi có nhiều key groups, song số logical shards và hash version vẫn phải được cố định/ghi lại theo hợp đồng để có thể restore checkpoint.

## 11. Repartition và shuffle trong pipeline

**Repartition** là thay cách phân phối giữa hai stage; **shuffle** là chi phí trao đổi dữ liệu giữa workers/partitions để thực hiện phân phối mới. Không phải mọi `map/filter` đều cần shuffle.

~~~mermaid
flowchart LR
    A["Source partitions"] --> B["Parse / normalize"]
    B --> C["Keyed repartition by customerId"]
    C --> D["Group + aggregate local state"]
    D --> E["Partial/final output"]
    F["Order source"] --> G["Repartition by orderId"]
    G --> H["Join/lookup stage"]
    C -.->|"network shuffle when plan changes"| D
~~~

### 11.1. Narrow vs wide dependencies

- **Narrow/local:** `map`, `filter` và nhiều phép xử lý record độc lập có thể giữ partition hiện tại.
- **Wide/shuffle:** `groupByKey`, một số `reduceByKey`, `distinct`, joins lớn và global sort có thể cần đưa các keys có liên quan tới cùng nơi.

Việc shuffle thực tế tùy framework, input partitioner, optimizer, broadcast threshold và cách lưu intermediate. Không tuyên bố “mọi join đều shuffle cả hai bên” hoặc “mọi reduce đều truyền tất cả raw records”.

### 11.2. Giảm dữ liệu shuffle bằng partial aggregate

Nếu phép toán có thể merge:

~~~text
Worker 1: A -> sum 10.00, count 1
Worker 2: A -> sum 15.00, count 2
Worker 3: B -> sum  7.50, count 1

Shuffle only partials
  A -> sum 25.00, count 3
  B -> sum  7.50, count 1
~~~

Gửi partial aggregates thay vì từng raw event có thể giảm network khi có nhiều duplicate keys. Nhưng cần **đúng kiểu dữ liệu** và **idempotency của partial**. Nếu worker retry và cùng partial được merge hai lần, tổng bị nhân đôi.

### 11.3. Chi phí cần cân nhắc

- Network bytes và serialization/deserialization CPU.
- Disk spill và merge-sort khi buffer vượt RAM.
- Số task nhỏ, overhead scheduling và manifest.
- Một số partition quá lớn so với số còn lại.
- Data locality của file/object storage và vùng mạng.
- Chi phí đọc reference dimension nếu broadcast.
- Checkpoint/snapshot sau repartition và thời gian phục hồi.

Nếu tăng số partition giúp đều hơn nhưng tạo hàng trăm nghìn file nhỏ, network requests và scheduling overhead có thể lớn hơn lợi ích. Cần chọn theo workload và đo đạc.

## 12. Join phân tán: co-partition, shuffle và broadcast

Join làm rõ sự khác biệt giữa **cân bằng tải** và **đặt dữ liệu liên quan gần nhau**. Giả sử hai nguồn:

~~~text
Payments: (paymentId, orderId, amount)
Orders:   (orderId, customerId, status)
~~~

Muốn join theo `orderId`, hai phía phải có cách **gặp nhau theo cùng khóa**, không chỉ cùng số worker.

### 12.1. Co-partitioned join

Nếu cả hai nguồn được chia theo `orderId` với cùng canonical key, thuật toán hash, số partition và partition plan version, mỗi task có thể join trong partition tương ứng:

~~~text
payment(order-17) -> partition 2
order(order-17)   -> partition 2
~~~

Cùng `P=8` **chưa đủ** để suy ra hai nguồn co-partition: nếu một bên dùng Java String.hashCode và bên kia FNV-1a, cùng khóa có thể vào hai partition khác nhau. Nếu không tương thích, cần repartition một hoặc cả hai phía hoặc dùng phương pháp join khác.

### 12.2. Shuffle join

Nếu nguồn A phân vùng theo customerId còn nguồn B phân vùng theo orderId:

~~~text
Payments by customerId --\
                           -> repartition by orderId -> join
Orders by orderId --------/
~~~

Repartition có thể tạo network shuffle, serialization, spill và checkpoint cost. Có thể lọc dữ liệu không cần thiết trước shuffle hoặc giảm số cột gửi qua network **khi không thay đổi ngữ nghĩa join**. Không đẩy điều kiện lọc qua outer join tùy tiện: vị trí filter có thể thay kết quả null/unmatched records.

### 12.3. Broadcast join

Khi dimension nhỏ và bất biến trong một snapshot, có thể broadcast bảng tra cứu `Orders` tới các workers xử lý Payments. Ưu điểm là tránh shuffle fact lớn, nhưng mỗi worker giữ một bản tham chiếu trong RAM và phải quản lý `dimensionSnapshotId`, update consistency và invalidation.

Không broadcast dimension lớn vô hạn, hoặc dùng bảng tham chiếu thay đổi theo thời gian mà không có snapshot/version. Nếu join có thời gian hiệu lực, partitioning chỉ quyết định dữ liệu nằm đâu; còn phải chọn đúng phiên bản với `validFrom <= eventTime < validTo`.

### 12.4. Join skew

Một khóa join có fanout cực lớn có thể tạo **output explosion**. Ví dụ một orderId khớp 100.000 rows ở một phía và 2.000 rows ở phía kia có thể sinh 200 triệu combinations nếu join many-to-many đúng theo điều kiện. Chia hash theo key không làm mất chi phí này.

Cần giám sát `join_matches_per_key`, output bytes và tính đúng fanout, không dùng dedup để che kết quả nhiều-nhiều hợp lệ.

## 13. Dedup, grouping và state ownership

### 13.1. Dedup theo event identity

Nếu mỗi sự kiện chỉ được tính một lần, key có thẩm quyền có thể là `(sourceSystem,eventId)`. Phân vùng theo `customerId` không đủ bảo đảm mọi bản sao cùng eventId gặp nhau, nhất là khi payload xung đột hoặc customerId sửa đổi.

Một pipeline có thể cần:

~~~text
source
 -> repartition by (sourceSystem,eventId)
 -> dedup + conflict handling
 -> repartition by orderId
 -> apply latest order state / join
 -> repartition by (customerId,currency)
 -> aggregate
~~~

Mỗi lần shuffle có chi phí, nhưng phục vụ **bất biến khác nhau**. Nếu nguồn đã có unique constraint/dedup bền vững với cùng scope, có thể không cần bước dedup toàn cục thứ hai; phải chứng minh contract.

### 13.2. Grouping cục bộ không phải grouping toàn cục

~~~java
Map<String, Long> counts = payments.stream()
    .collect(Collectors.groupingBy(
        Payment::customerId,
        Collectors.counting()));
~~~

Đoạn này giả định `payments` là tập hữu hạn và `Payment` có `customerId()`. Trong pipeline phân tán, `groupingBy` tại từng worker chỉ tạo **partial** cho những record worker đã nhận. Nếu cùng customer nằm ở nhiều partitions, cần merge partial đúng hoặc repartition để cùng key tới một owner.

### 13.3. Những phép có thể merge

- **SUM:** merge partial sums, dùng `BigDecimal` với amount tài chính.
- **COUNT:** merge counts, kiểm tra overflow khi phù hợp.
- **AVG:** merge `(sum,count)`, chia ở cuối; không lấy trung bình các trung bình batch.
- **MIN/MAX:** merge extrema theo comparator và tie-breaker đầy đủ.
- **DISTINCT COUNT:** không cộng partial counts khi các partition có thể chứa cùng phần tử.
- **MEDIAN chính xác:** không lấy median của partial medians.
- **FIRST/LAST:** cần thứ tự sự kiện hoặc revision đã định nghĩa, không dùng thứ tự worker hoàn tất.
- **SESSION:** có thể cần merge/retract khi session qua nhiều cửa sổ hoặc late event nối hai đoạn.

### 13.4. Key-group state

Một engine streaming có thể lưu:

~~~text
key: (customerId, windowStart, currency)
value: {sum, count, dedup metadata, revision}
~~~

State thuộc một logical shard và có thể di chuyển giữa workers khi rebalance. **Source offsets** của Kafka không nhất thiết gắn 1:1 với key-groups sau shuffle. Checkpoint phải ghi nhận source progress, state snapshot/timers và output commit theo semantics của engine.

## 14. Java 17: hot-key salting và partial aggregation

Một hot customer có 70% traffic vẫn có thể được chia thành nhiều **partial sums**, nếu phép toán cho phép merge. Ví dụ Java 17 sau chạy độc lập, dedup `eventId` trước khi tính salt, merge `(sum,count)` theo customerId. Nó minh họa logic, không tự triển khai cluster/checkpoint.

~~~java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class SaltedAggregateExample {

    record Payment(
        String eventId, String customerId, BigDecimal amount
    ) {}

    record SaltedKey(String customerId, int salt) {}

    record Summary(long count, BigDecimal total) {
        Summary merge(Summary other) {
            return new Summary(
                Math.addExact(count, other.count()),
                total.add(other.total()));
        }
    }

    static int fnv1a32(String value) {
        int hash = 0x811c9dc5;
        for (byte b : value.getBytes(StandardCharsets.UTF_8)) {
            hash ^= (b & 0xff);
            hash *= 0x01000193;
        }
        return hash;
    }

    static int saltFor(String eventId, int buckets) {
        if (buckets <= 0) {
            throw new IllegalArgumentException("buckets > 0");
        }
        return Math.floorMod(fnv1a32(eventId), buckets);
    }

    static Map<String, Summary> aggregate(
            List<Payment> rows, int buckets) {

        Map<String, Payment> seen = new HashMap<>();
        Map<SaltedKey, Summary> partials = new HashMap<>();

        for (Payment p : rows) {
            Objects.requireNonNull(p, "payment");
            if (p.eventId() == null || p.eventId().isBlank()
                    || p.customerId() == null
                    || p.customerId().isBlank()
                    || p.amount() == null
                    || p.amount().scale() != 2
                    || p.amount().signum() < 0) {
                throw new IllegalArgumentException("Invalid payment");
            }

            Payment old = seen.putIfAbsent(p.eventId(), p);
            if (old != null) {
                if (!old.equals(p)) {
                    throw new IllegalStateException(
                        "Same eventId, conflicting payload");
                }
                continue;
            }

            SaltedKey key = new SaltedKey(
                p.customerId(), saltFor(p.eventId(), buckets));
            partials.merge(
                key, new Summary(1L, p.amount()), Summary::merge);
        }

        Map<String, Summary> merged = new HashMap<>();
        for (Map.Entry<SaltedKey, Summary> e :
                partials.entrySet()) {
            merged.merge(
                e.getKey().customerId(),
                e.getValue(),
                Summary::merge);
        }
        return Map.copyOf(merged);
    }

    public static void main(String[] args) {
        List<Payment> rows = List.of(
            new Payment("e1", "A",
                new BigDecimal("10.00")),
            new Payment("e2", "A",
                new BigDecimal("5.00")),
            new Payment("e2", "A",
                new BigDecimal("5.00")), // duplicate
            new Payment("e3", "A",
                new BigDecimal("7.50")),
            new Payment("e4", "B",
                new BigDecimal("3.00"))
        );

        Map<String, Summary> output = aggregate(rows, 4);
        System.out.println(output.get("A"));
        // Summary[count=3, total=22.50]
        System.out.println(output.get("B"));
        // Summary[count=1, total=3.00]

        if (!output.equals(aggregate(rows, 8))) {
            throw new AssertionError("Totals differ by salt count");
        }
    }
}
~~~

### 14.1. Điều kiện để salting đúng

- Event-level dedup phải có hiệu lực **xuyên mọi salt bucket**, không chỉ bên trong từng bucket.
- `saltFor(eventId,buckets)` là deterministic để replay một event giữ cùng salt khi plan giữ nguyên.
- Subkeys phải thực sự được phân phối qua các physical workers; nếu mọi salt rơi vào cùng partition thì không giảm tải.
- Partial outputs cần ID/version và được merge idempotent để retry một partial không cộng thêm lần nữa.
- `BigDecimal` hỗ trợ cộng thập phân chính xác; với `double`, thứ tự cộng có thể ảnh hưởng sai số.
- Demo giữ `Map<eventId,Payment>` trong RAM; production phải dùng dedup state/TTL hoặc unique store phù hợp.

Nếu phép toán đòi **thứ tự revision per customer**, session state hoặc transaction nguyên tử, không tự salting mà không có giải pháp kết hợp state/ordering có chứng minh đúng.

### 14.2. Thay số salt buckets

Output của chương trình có thể giữ nguyên khi đổi 4 → 8 buckets, nhưng mapping **event→partial owner** sẽ đổi. Trong production, thay plan có thể buộc di chuyển state và cập nhật checkpoint; việc tổng tiền bất biến trong ví dụ không chứng minh migration tự an toàn.

## 15. Batch phân tán: file splits, SQL ranges và snapshot

Batch có input hữu hạn và thường có thể lập manifest chia việc từ đầu:

~~~text
runId: daily-payment-run-42
inputSnapshotId: payments-s42
partitionPlanVersion: range-v1
parts:
  p0: file-A.csv, [byte0, byte1048576)
  p1: file-A.csv, [byte1048576, byte2097152)
  p2: file-B.csv, [byte0, byte524288)
~~~

Đây là minh họa ranh giới byte. **Không chia CSV tùy tiện theo byte** nếu record có quoted newline hoặc UTF-8 multi-byte, vì có thể cắt đôi record. Cần parser có khả năng đồng bộ theo record hoặc manifest chỉ tới ranh giới được xác minh. Với định dạng nén không splittable, phải xem codec và metadata.

### 15.1. SQL range partitioning

~~~sql
-- p0, p1, p2 chia theo khóa số, cận trên loại trừ.
SELECT id, customer_id, amount
FROM payments_snapshot
WHERE id < 1000
ORDER BY id;

SELECT id, customer_id, amount
FROM payments_snapshot
WHERE id >= 1000 AND id < 2000
ORDER BY id;

SELECT id, customer_id, amount
FROM payments_snapshot
WHERE id >= 2000
ORDER BY id;
~~~

Một `id=1000` chỉ ở p1. Nếu `id` có thể null, các điều kiện trên không trả những hàng null — phải có nhánh/policy rõ. `ORDER BY id` cho thứ tự xác định nếu ID unique. Nếu bảng nguồn đang thay đổi, còn cần **snapshot isolation/export/manifest** để ba queries đọc cùng dữ liệu theo hợp đồng.

### 15.2. Chia theo bytes và chi phí xử lý

Hai partitions có 100.000 rows có thể có thời gian khác nhau mạnh vì một bên chứa JSON lớn, join có fanout, gọi API chậm hoặc có hot keys. Cần đo `partition_bytes`, `task_duration`, `spill`, `cpu`, `output_fanout`, không chỉ `rowCount`.

### 15.3. Retry một partition trong cùng run

~~~text
run-42:
  p0 -> part-0 committed
  p1 -> attempt-1 timeout, attempt-2 committed
  p2 -> part-2 committed

Final output manifest:
  part-0, part-1-from-attempt-2, part-2
~~~

Không ghép output của **cả hai attempts p1** nếu chúng là hai bản của cùng logical partition. Manifest cần xác minh snapshot, plan version, row count, checksum và commit marker. Partial output của attempt lỗi được bỏ qua hoặc cleanup theo retention.

### 15.4. Quá ít và quá nhiều partitions

Quá ít partitions gây task lớn, không tận dụng song song hoặc vượt RAM. Quá nhiều gây scheduling overhead, nhiều small files, network channels, checkpoint metadata và một số task rỗng. Có thể benchmark P theo bội số của số worker, nhưng không xem đây là quy tắc tuyệt đối; một số nền tảng cố định logical key-groups để phục hồi state.

## 16. Streaming phân tán: source partition và keyed state

Streaming có thể cần nhiều lần phân vùng khác nhau trong cùng pipeline:

~~~text
Kafka payment source partitions
    -> normalize / validate
    -> repartition by (sourceSystem,eventId) to dedup
    -> repartition by orderId to join/order state
    -> repartition by (customerId,currency) for revenue
    -> event-time windows / aggregate
    -> sink partitions / database
~~~

Một Kafka source partition **không đương nhiên** là logical partition của mọi stage. Repartition tạo chi phí shuffle/network và thay cách state được sở hữu.

### 16.1. Key, partition và thứ tự trong Kafka

- Kafka có thứ tự offset **trong một topic partition**, không có thứ tự toàn cục cho mọi partitions.
- Producer có chiến lược chọn partition theo key nhưng thuật toán phụ thuộc client/config/version.
- Thay số partitions có thể khiến event **mới** của một key đến một partition khác với dữ liệu cũ.
- Nếu nhiều source partitions chứa cùng business key, offset của từng partition không tự là thứ tự revision toàn cục.
- Event time khác source offset và processing time: một record ở offset mới vẫn có thể có eventTime cũ.

Nếu tăng Kafka partitions, phải kiểm tra lại key routing, consumer rebalance, thứ tự per key, state locality và cách checkpoint; không chỉ thay con số cấu hình.

### 16.2. Stateful operator và checkpoint

Ví dụ keyed state:

~~~text
orderId = O17
latestRevision = 7
status = PAID
lastAppliedSourcePosition = (topic, partition, offset)
lastOutputVersion = 3
~~~

Khi logical key-group chuyển từ worker A sang B, cần bàn giao **state snapshot, timer/window metadata, dedup state, source progress và output version** theo contract framework. Processing key-group có thể nhận event sau shuffle từ nhiều source partitions; không đánh đồng một key-group với một Kafka partition.

### 16.3. Windows, late events và backpressure

Nếu chỉ cần tổng độc lập theo `(customerId,windowStart,currency)`, có thể partition theo group key này. Nhưng sessionization hoặc state xuyên nhiều windows có thể yêu cầu giữ tất cả sự kiện cùng customer ở một owner hoặc có stage merge chính xác.

Watermark phản ánh **tiến độ event time**, không phải số bản ghi/partition. Partition chậm/idle và event đến muộn có thể ảnh hưởng trigger, grace và state TTL. Khi downstream chậm, shuffle buffers và source lag có thể tăng; cần bounded queues, inflight limits, backpressure và checkpoint đúng.

## 17. Resharding/rebalance: thay ownership mà không mất dữ liệu

Thêm worker, đổi số partitions, đổi hash hoặc tách hot range có thể làm **mapping key→owner** thay đổi. Với stateful processing, đây là bài toán **chuyển giao trạng thái** và quyền ghi, không chỉ thay `floorMod`.

### 17.1. Tình huống race

~~~text
t0  Key A do worker-1 sở hữu, latestRevision=17
t1  Coordinator chuyển A sang worker-2
t2  Worker-2 bắt đầu nhận revision=18
t3  Worker-1 chưa dừng, vẫn ghi revision=19
t4  Worker-2 restore state chỉ tới revision=17
~~~

Nếu hai workers đều được ghi, một update cũ có thể ghi đè update mới dù mọi phép hash đều đúng. Cần fencing/owner generation và version guard.

### 17.2. Quy trình handoff minh họa

1. Chốt old/new partition plan versions, phạm vi keys/shards phải di chuyển.
2. Cấp generation/fencing token mới, ngăn stale worker commit sau cutover.
3. Quiesce hoặc đánh dấu source progress đã commit của owner cũ.
4. Snapshot state, timer, dedup metadata và output versions.
5. Restore state tới owner mới, kiểm tra checksum/schema/version.
6. Chuyển giao source positions/đầu vào đang chờ để không bỏ sót hoặc replay sai.
7. Chuyển quyền sink write bằng conditional commit hay transaction phù hợp.
8. Tiếp tục xử lý event với revision guard/idempotency.
9. Đối soát counts, sums, checkpoints và latest revisions.
10. Chỉ dọn state cũ sau retention/recovery horizon.

Framework có thể hỗ trợ savepoint/checkpoint/rebalance tự động; nên dùng cơ chế có sẵn và hiểu giới hạn thay vì tự lập giao thức handoff không cần thiết.

### 17.3. Shadow migration và dual-write

Có thể cho worker mới chạy **shadow computation** để so với kết quả hiện hành trước publish. Shadow output nằm namespace khác và không phát business side effect. **Dual-write** tự nó không đảm bảo an toàn: hai workers cùng cập nhật bút toán hoặc tổng tiền có thể nhân đôi. Phải có leader/epoch và version guard.

## 18. Partitioning, checkpoint và idempotency

Phân vùng quyết định **dữ liệu đi đâu**, không tự bảo đảm **đã ghi bền vững**.

### 18.1. Crash sau sink commit

~~~text
Source offset 100
 -> repartition theo orderId
 -> task K cập nhật state trong RAM
 -> sink ghi thành công
 -> worker crash trước checkpoint
 -> source replay offset 100
~~~

Nếu sink dùng `total = total + amount` không có idempotency, replay sẽ cộng thêm. Có thể dùng unique event identity, versioned upsert, transaction/source-state-sink coordination, durable ledger/outbox hoặc output manifest với partial ID. Fencing ngăn owner cũ ghi sau rebalance.

### 18.2. Hash collision không phải duplicate

Hai business keys khác nhau có thể trùng hash hoặc chung partition. Dedup phải so sánh **canonical business identity**, không dùng `hash32` hay partition ID làm unique key.

### 18.3. Exactly-once có phạm vi

Framework có thể hỗ trợ checkpoint/state exactly-once nội bộ, nhưng external HTTP hoặc database khác chưa chắc nằm trong transaction đó. Cần mô tả guarantee end-to-end theo source → shuffle → state → sink, và xử lý commit ambiguous, partial success, replay.

### 18.4. Một partition fail không làm run hoàn tất

Batch chỉ publish manifest khi đủ required parts, đúng snapshot/plan version và đối soát. Streaming checkpoint phải phản ánh các source positions liên quan; không dùng `maxOffset` của toàn topic để giả định mọi source partitions đã hoàn tất.

## 19. Đo skew, shuffle và chọn số partitions

| Nhóm metric | Ví dụ | Câu hỏi |
| --- | --- | --- |
| Input | `records_per_partition`, `bytes_per_partition` | Có dữ liệu lệch không? |
| CPU | `task_duration_p95/p99`, `cpu_seconds` | Task nào kéo dài toàn job? |
| Memory | `state_bytes_by_keygroup`, `heap_peak`, `spill_bytes` | Hot state có vượt RAM không? |
| Network | `shuffle_read_bytes`, `shuffle_write_bytes` | Repartition tốn I/O bao nhiêu? |
| Join | `join_matches_per_key`, `output_fanout_p99` | Có hot join output bùng nổ? |
| Queue | `queue_depth`, `backpressure_duration` | Bottleneck ở đâu? |
| Source | `consumer_lag_by_partition`, `oldest_offset_age` | Có nguy cơ vượt retention? |
| Recovery | `checkpoint_duration`, `restore_time` | Đáp ứng RTO không? |
| Correctness | `duplicates`, `missing_partitions`, `output_conflicts` | Có mất/trùng output không? |
| Routing | `partition_plan_version`, `reshard_count` | Plan nào đang có hiệu lực? |

### 19.1. Skew ratio theo số lượng

\[
SkewRatio=\frac{\max_i N_i}{(\sum_i N_i)/P}.
\]

Nếu 8 partitions có trung bình 125.000 records và partition nặng nhất 700.000, tỷ lệ lệch theo count là **5,6**. Đây không phải CPU skew hay memory skew: một partition ít record chứa JSON lớn vẫn có thể đắt hơn.

### 19.2. Benchmark chọn P

1. Chốt snapshot/policy và workload đại diện, gồm payload lớn và hot key.
2. Có baseline single-worker hoặc nguồn authoritative để đối soát.
3. Thử P=4/8/16/32 nếu kiến trúc cho phép.
4. Đo throughput committed, p99 latency, shuffle bytes, spill, memory và checkpoint.
5. Fault-injection: một worker crash, rebalance, sink timeout, replay và hot partition.
6. Đối soát sum/count/join result theo input snapshot, không chỉ task success.
7. Chọn P theo SLO, tài nguyên, cost và recovery, không chỉ CPU utilization cao.
8. Với state dài hạn, tính cả chi phí migration khi thay P.

**P không bắt buộc bằng số workers.** Nhiều logical shards có thể được map lên ít workers để dễ cân bằng nhưng quá nhiều shards tạo overhead, metadata, channels và small files.

## 20. Ma trận kiểm thử các chiến lược phân vùng

| Test | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Hash với P=1 | Mọi record tới partition 0 |
| T02 | P=0 hoặc âm | Reject cấu hình |
| T03 | Hash trả integer âm | `floorMod` vẫn trả ID không âm |
| T04 | Cùng canonical key/cùng plan | Cùng partition |
| T05 | Hai keys khác nhau có hash collision | Không bị dedup nhầm |
| T06 | Key null/blank | Reject/quarantine theo policy |
| T07 | Unicode NFC/NFD tương đương theo policy | Cùng canonical encoding |
| T08 | Java và service ngôn ngữ khác | Golden hash test vectors khớp |
| T09 | Composite key (AB,C) và (A,BC) | Serialization phân biệt |
| T10 | Range biên 1000 | id=1000 thuộc range phía sau |
| T11 | Bounds range không tăng | Reject plan |
| T12 | Record có key null/out-of-range | Có policy, không mất âm thầm |
| T13 | EventTime đúng UTC 17:00 bound | Thuộc partition mới |
| T14 | Round-robin 5 records, P=3 | Phân phối 2,2,1 khi input order cố định |
| T15 | Round-robin cùng customer nhiều partitions | Local sum không bị coi là global sum |
| T16 | Random routing sau replay | Không dùng tùy tiện cho state owner |
| T17 | Một customer tạo 70% records | Phát hiện hot key/skew |
| T18 | Salted SUM/COUNT hot key | Kết quả merge bằng baseline |
| T19 | Đổi saltBuckets 4→8 | Sum/count logic giữ nguyên; migration được kiểm tra |
| T20 | AVG từ partials kích thước khác nhau | Merge sum/count thay average of averages |
| T21 | DISTINCT COUNT có keys trùng partitions | Không cộng local distinct counts trực tiếp |
| T22 | Global sort qua range partitions | Mỗi part sort và ranges không overlap |
| T23 | Co-partitioned join hai nguồn | Cùng canonical key/hash/P/version |
| T24 | Hai nguồn cùng P nhưng hash khác | Cần repartition hoặc phương án join khác |
| T25 | Broadcast dimension thay snapshot | Có version/consistency check |
| T26 | Join hot key fanout lớn | Đo giới hạn output/memory |
| T27 | Kafka source partitions tăng | Không giả định key không đổi owner |
| T28 | Key-group được chuyển worker | Restore state/timers/source progress đúng |
| T29 | Stale worker ghi sau rebalance | Fencing từ chối |
| T30 | Sink commit xong, worker crash | Replay idempotent |
| T31 | CSV split gặp quoted newline | Không cắt/mất record |
| T32 | SQL range có null ID | Xử lý null theo policy |
| T33 | Output part retry hai lần | Manifest chọn một bản hợp lệ |
| T34 | Hopping window một event ở nhiều windows | Đối soát số assignments, không one-to-one |
| T35 | Late event sau plan migration | Correction theo đúng state/window |
| T36 | Hot partition queue tăng | Backpressure và memory budget đủ |
| T37 | P quá lớn với input nhỏ | Benchmark thấy overhead/small files |
| T38 | Hash algorithm version thay đổi | Không áp checkpoint cũ vào mapping mới |
| T39 | Snapshot nguồn đổi giữa attempts | Dừng retry cùng run hoặc tạo new run |
| T40 | Partial aggregate retry hai lần | Không merge trùng partial |
| T41 | Routing theo tenant/workload | Có fallback, fairness và quota |
| T42 | Multi-currency trong group | Giữ currency, đối soát riêng |
| T43 | Range chứa 90% data | Quantile hoặc hybrid routing |
| T44 | Node chứa keyed state bị lỗi | Restore từ checkpoint/replay |
| T45 | Tăng P nhưng sink có giới hạn chung | Không giả định throughput tăng vô hạn |

### 20.1. Bất biến phủ dữ liệu

Với snapshot hữu hạn, một bước partitioning **một-một** phải giữ:

\[
N_{\mathrm{input}} = \sum_{p=0}^{P-1}N_p.
\]

Với mỗi unique event hợp lệ đóng góp đúng một lần vào SUM của một currency:

\[
\sum_{\mathrm{uniqueValid}} amount
= \sum_{\mathrm{partialGroups}} amount
= \sum_{\mathrm{finalGroups}} amount.
\]

Điều kiện là cùng snapshot, cùng policy, đúng kiểu tiền, không merge partial replay hai lần và không có phép biến đổi nghiệp vụ làm thay đổi amount. Nếu có broadcast, flatMap, join một-nhiều hoặc hopping windows, phải thiết kế bất biến theo số lần phát/assignment thay vì một-một.

### 20.2. Bất biến state

Ngoài số lượng và tổng tiền, phải kiểm tra:

- Mỗi logical key có **một owner được quyền commit** tại mỗi generation theo hợp đồng.
- Mọi source position đã checkpoint được phản ánh trong state/output bền vững hoặc nhánh lỗi được phép.
- Không để hai output manifests cùng xác nhận cùng logical partition của cùng run mà nội dung khác.
- Khi retry, record có cùng business eventId không tạo side effect mới ngoài ý muốn.
- Sau reshard, latest revision và sum/count theo key giống baseline từ snapshot authoritative.

Một phép kiểm thử chỉ so **grand total** chưa đủ: hai sự kiện trùng/mất với cùng amount có thể làm tổng bằng nhau trong khi record identities sai.

## 21. Bài tập thiết kế pipeline phân tán

Một nền tảng DATA_PROCESSING có:

~~~text
Kafka payments + CSV history + Orders CDC
    -> parse / normalize
    -> dedup by (sourceSystem,eventId)
    -> join payment to order by orderId
    -> aggregate by (customerId,currency,businessDate)
    -> write database + Parquet snapshots
~~~

Giả định:

- 12 triệu payment events trong snapshot lịch sử.
- Kafka có 8 source partitions; mong muốn 16 logical processing partitions.
- Một customer chiếm 55% records, làm lệch tải theo key.
- Có CDC UPDATE/DELETE và late events, cùng partial retry sau lỗi.
- Reference dimension khoảng 50.000 rows; output phải đúng USD/EUR.
- Scale workers từ 4 lên 8; sink DB có capacity hữu hạn.
- Backfill có thể chạy song song streaming, không được mất/nhân đôi tiền.

**Yêu cầu:**

1. Vẽ mỗi điểm cần repartition và khóa dùng ở stage dedup, join và aggregate.
2. Vì sao không thể tối ưu mọi phép toán bằng một partition key duy nhất?
3. Định nghĩa canonical serializer/hash/P/version, có test vectors.
4. Chọn range partition theo businessDate với timezone/cutoff và cận nửa mở.
5. Thiết kế co-partition join với Orders; khi nào dimension đủ nhỏ để broadcast?
6. Phát hiện hot key 55%, đề xuất salting/partial SUM khi có thể merge đúng.
7. Phân biệt collision hash với duplicate event logic.
8. Thiết kế source checkpoints theo Kafka partitions và state ownership theo shards.
9. Với CDC UPDATE chuyển customer/ngày, làm sao retract old và apply new groups?
10. Chia CSV theo record boundaries, snapshot/manifest và retry an toàn.
11. Lập kế hoạch scale 4→8 workers, state handoff, fencing và reconciliation.
12. Tăng Kafka partition count 8→16 ảnh hưởng gì tới key routing và ordering?
13. Dashboard cần những metric skew, shuffle, spill, checkpoint, lag và output quality nào?
14. Thử crash sau sink commit trước checkpoint và một partial output bị retry.
15. So kết quả distributed với authoritative baseline theo customer/currency/businessDate.

**Gợi ý lời giải:** dedup theo event identity, repartition theo orderId để join khi không broadcast, rồi repartition theo group key để aggregate. Với hot customer, chỉ split partial SUM/COUNT khi chứng minh merge đúng và giữ dedup xuyên buckets. Plan version, source snapshot, source progress, state shard và output version là những loại danh tính riêng.

### 21.1. Bài tập Java mở rộng

Từ `PartitionStrategiesExample` và `SaltedAggregateExample`:

1. Sinh 10.003 records, 70% thuộc A; đo histogram theo P=4/8/16.
2. Thử round-robin và local grouping rồi giải thích vì sao cần merge partials.
3. Thay range bounds và test event đúng tại cận.
4. Bổ sung Unicode NFC canonicalization và test hai cách biểu diễn một key.
5. Viết composite key encoder length-prefixed với golden vectors.
6. Đo tỷ lệ keys remap khi thay P.
7. Dùng 4/8/16 salt buckets và so SUM/COUNT với baseline.
8. Giả lập partial output retry hai lần; tạo partialId và idempotency ledger.
9. Tạo 1.024 logical shards map lên workers; thay membership không đổi key→shard.
10. Lưu metadata `snapshotId`, `partitionPlanVersion`, source ranges và output manifest.
11. Giả lập stale worker sau migration và kiểm tra fencing.
12. Đối soát kết quả nhiều partitions với một worker trên cùng source snapshot.

## 22. Checklist trước khi triển khai

- [ ] Đã phân biệt source partition, logical shard, task, worker, physical node và output partition.
- [ ] Partition key được chọn theo semantics của dedup, state, ordering, join và grouping.
- [ ] Có canonical encoding, hash algorithm/seed/P/planVersion và golden test vectors.
- [ ] Range bounds có cận nửa mở, xử lý null/out-of-range, được version hóa.
- [ ] Phân biệt phép local với phép cần shuffle, repartition hoặc broadcast.
- [ ] Join hai phía có compatible partitioner hoặc kế hoạch shuffle/broadcast rõ.
- [ ] Theo dõi skew theo records, bytes, CPU, state, fanout và task duration.
- [ ] Chỉ salting khi partial aggregation có thể merge đúng và dedup xuyên salt.
- [ ] Không dùng random/round-robin để ngầm bảo đảm state ownership.
- [ ] Partial outputs có version/idempotent commit; AVG không được tính bằng average-of-averages.
- [ ] Không dùng hash/partition ID thay business identity để dedup.
- [ ] Thay P/hash/membership có state migration, fencing, checkpoint và rollback.
- [ ] Source offsets và keyed state được quản lý độc lập qua shuffle.
- [ ] Batch splits không cắt record, snapshot/manifest được cố định cho retry.
- [ ] Streaming giữ partition ordering, watermark, state TTL và backpressure theo contract.
- [ ] Sink dùng version/unique key hoặc transaction ngăn replay double apply.
- [ ] Đối soát count/sum/join theo key, currency, event-time window và snapshot.
- [ ] Có metric skew, shuffle, spill, consumer lag, checkpoint và restore time.
- [ ] Đã kiểm thử hot key, range boundary, reshard, stale owner, retry và partial commit.
- [ ] Benchmark P theo SLO, tài nguyên, throughput committed và khả năng phục hồi.

**Kết luận:** Chia dữ liệu theo **khóa, khoảng hoặc cách phân phối khác** là quyết định về **nơi bản ghi và trạng thái được xử lý**, không chỉ chia đều số lượng. Hash theo key hỗ trợ state locality nhưng có hot key; range giúp query/sort theo khoảng nhưng có hot range; round-robin phù hợp cho bước độc lập; consistent/rendezvous hashing và logical shards hỗ trợ thay đổi owner nhưng vẫn cần state migration. Trong DATA_PROCESSING, Java Collections/Stream API giúp mô hình hóa các chiến lược partition và partial aggregates, còn hệ batch/streaming phân tán cần shuffle, checkpoint, idempotency, fencing, backpressure và đối soát để giữ tính đúng đắn khi scale, retry hoặc xử lý dữ liệu đến muộn.
