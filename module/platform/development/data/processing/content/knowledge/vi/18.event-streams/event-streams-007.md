# Tổng hợp có trạng thái theo khóa

## 1. Từ GroupBy theo lô đến tổng hợp trên luồng sự kiện

Trong **DATA_PROCESSING**, pipeline đọc, chuẩn hóa, lọc, biến đổi, join và tổng hợp dữ liệu bằng Java Collections, Stream API hoặc các nền tảng batch, streaming và xử lý phân tán. Khi dữ liệu là một tập hữu hạn, có thể nhóm một lần rồi trả kết quả. Khi nguồn liên tục phát sự kiện, câu hỏi thay đổi:

> Với mỗi sự kiện mới của một khóa, làm thế nào cập nhật **kết quả đang giữ** mà không tính lại toàn bộ lịch sử, không đếm bản gửi lại, và vẫn khôi phục đúng sau sự cố?

Ví dụ, một hệ thống theo dõi **giá trị đơn hàng hiện hành theo khu vực trong từng tenant**. Sự kiện có thể tạo đơn, sửa số tiền, chuyển khu vực hoặc xóa đơn. Mỗi lần thay đổi, báo cáo hiện hành phải được cập nhật từ trạng thái cũ sang trạng thái mới.

Với một batch đã chốt:

~~~java
// Ví dụ trên tập bản ghi hiện hành, đã làm sạch và không trùng đơn.
Map<String, Long> totalByRegion = currentOrders.stream()
        .collect(java.util.stream.Collectors.groupingBy(
                Order::region,
                java.util.stream.Collectors.summingLong(
                        Order::amountCents)));
~~~

Trong **streaming**, `currentOrders` có thể quá lớn hoặc không bao giờ “kết thúc”. Ta thường lưu **trạng thái theo khóa (keyed state)** và cập nhật từng phần khi có sự kiện. Nhưng cập nhật đúng không đồng nghĩa lúc nào cũng gọi `sum += event.amount`. Nếu event là bản sửa của một đơn đã tính, phải **rút đóng góp cũ** rồi mới áp đóng góp mới.

**Mục tiêu bài học:** phân biệt khóa thực thể và khóa tổng hợp, xác định state cần lưu, thiết kế update/retraction/idempotency, hiểu event time, window, checkpoint, backpressure, và kiểm chứng tính đúng trong Java 17 cũng như xử lý phân tán.

## 2. Keyed stateful aggregation là gì?

**Tổng hợp có trạng thái theo khóa** (*keyed stateful aggregation*) duy trì một trạng thái `S_k` cho từng khóa `k`. Khi nhận sự kiện `e` liên quan đến khóa, pipeline áp dụng hàm cập nhật:

\[
S_k^{new}=update(S_k^{old},e)
\]

Với các sự kiện **độc lập, được phép cộng một lần**, trạng thái cộng đơn giản có thể là:

\[
S_k=(sum_k,count_k)
\]

\[
(sum_k,count_k)
\xrightarrow{\ e.amount=v\ }
(sum_k+v,count_k+1)
\]

Tuy nhiên, khi sự kiện biểu thị **cập nhật trạng thái thực thể**, giá trị `v` có thể là **ảnh mới của đơn** (*upsert*), không phải một giao dịch tăng thêm. Nếu đơn DH01 đã đóng góp 100, rồi sửa thành 130, thì:

\[
sum_{new}=sum_{old}-100+130
\]

không phải `sum_old + 130`.

### 2.1. Tổng hợp không trạng thái và có trạng thái

| Tiêu chí | Batch GroupBy trên snapshot | Stream aggregation có state |
| --- | --- | --- |
| Tập đầu vào | Hữu hạn, có ranh giới chốt | Có thể vô hạn, liên tục thay đổi |
| Nơi giữ dữ liệu | Collection, file/snapshot trong một lần chạy | Keyed state tồn tại qua nhiều sự kiện và checkpoint |
| Kết quả | Thường tính xong rồi xuất một lần | Có thể phát cập nhật liên tục hoặc theo cửa sổ |
| Sự kiện lặp | Khử trùng trước tổng hợp theo hợp đồng | Cần nhớ ID/version hoặc sink idempotent |
| Sự kiện sửa/xóa | Tính lại snapshot hoặc delta | Upsert/retraction/update state |
| Thời gian | Có thể chốt một khoảng trước khi chạy | Event time, watermark, late data và retention |
| Khôi phục | Đọc lại batch/part từ checkpoint | Khôi phục state **cùng vị trí nguồn** rồi replay |
| Tài nguyên | Được giải phóng khi job kết thúc | Phải kiểm soát số khóa, TTL, state size liên tục |

**Stateful không có nghĩa bắt buộc lưu mọi sự kiện.** Với tổng đơn thuần, state có thể chỉ là `(sum,count)` mỗi khóa. Nhưng nếu phép đo cần sửa/xóa đóng góp của từng đơn, pipeline còn phải biết **đóng góp cũ theo từng thực thể** hoặc có một nguồn thay đổi cung cấp cả `before` và `after` đáng tin cậy.

## 3. Xác định khóa: thực thể, nhóm và cửa sổ

Một hệ thống có thể cần nhiều kiểu khóa cùng lúc:

| Loại khóa | Ví dụ | Chức năng |
| --- | --- | --- |
| **Khóa sự kiện** | `eventId = E103` | Nhận diện bản gửi lại cùng event |
| **Khóa thực thể** | `(tenantId, orderId)` | Lưu bản đơn hiện hành và revision đã áp |
| **Khóa tổng hợp** | `(tenantId, region)` | Lưu tổng tiền, số đơn theo khu vực/tenant |
| **Khóa cửa sổ** | `(tenantId, region, windowStart)` | Tổng hợp trong một khoảng event time |
| **Khóa vị trí nguồn** | `(topic, partition, offset)` | Khôi phục và đối soát phần log đã đọc |

**Không hoán đổi các khóa này cho nhau.**

- Nếu `orderId` chỉ duy nhất bên trong một tenant, nhóm theo `orderId` sẽ trộn thực thể từ tenant khác.
- Nếu dùng `orderId` để khử trùng sự kiện, các lần sửa hợp lệ của cùng đơn sẽ bị coi là bản sao.
- Nếu dùng `eventId` làm khóa tổng hợp doanh thu, mỗi event thành một nhóm, không tạo được báo cáo vùng.
- Nếu group theo `region` mà quên `tenantId`, một báo cáo có thể trộn dữ liệu những tenant phải được tách biệt.
- Nếu muốn thống kê trong cửa sổ 5 phút nhưng bỏ `windowStart` khỏi khóa, các cửa sổ sẽ cộng dồn sai vào nhau.

### 3.1. Khóa ghép nên có kiểu rõ ràng

Trong Java 17:

~~~java
record OrderKey(String tenantId, String orderId) {}
record GroupKey(String tenantId, String region) {}
record WindowKey(GroupKey group, java.time.Instant windowStart) {}
~~~

Các `record` tạo `equals()` và `hashCode()` theo thành phần, tránh va chạm do nối chuỗi như `("AB","C")` và `("A","BC")` đều thành `"ABC"` nếu chỉ nối trực tiếp.

Khóa phải được **validate và chuẩn hóa theo hợp đồng nguồn**. Không tự chuyển chữ hoa/thường, bỏ số 0 đầu hoặc thay null bằng chuỗi `UNKNOWN` nếu điều đó có thể hợp nhất hai thực thể khác nhau.

## 4. Hai mô hình đầu vào dẫn đến hai kiểu cập nhật khác nhau

Trước khi chọn state, cần xác định ý nghĩa sự kiện.

### 4.1. Append-only facts: mỗi sự kiện là một đóng góp độc lập

Ví dụ `PaymentReceived(eventId, region, amountCents)`: nếu mỗi thanh toán hợp lệ là **một sự kiện kinh tế riêng**, ta cộng giá trị đúng một lần theo `eventId`.

~~~text
E01: region=HCM, amount=10000 -> sumHCM += 10000, countHCM += 1
E02: region=HCM, amount=20000 -> sumHCM += 20000, countHCM += 1
E02: phát lại cùng eventId        -> KHÔNG cộng thêm
~~~

Đơn vị quan sát là **thanh toán**, không phải “một đơn hàng hiện hành”. Nếu có sự kiện hoàn tiền, hợp đồng có thể yêu cầu một **giao dịch âm độc lập** hoặc một sự kiện điều chỉnh tham chiếu thanh toán gốc.

### 4.2. Changelog/upsert: mỗi sự kiện thay trạng thái thực thể

Ví dụ `OrderUpdated(orderId, revision, region, amount, deleted)`: mỗi sự kiện mang **ảnh mới** của cùng đơn. Phải giữ state thực thể và thay đóng góp cũ:

~~~text
DH01 v1: HCM, 10000, active -> HCM (+10000, +1)
DH01 v2: HCM, 15000, active -> HCM (-10000, -1), rồi (+15000, +1)
DH01 v3: HN,  15000, active -> HCM (-15000, -1), HN (+15000, +1)
DH01 v4: HN,  15000, deleted -> HN (-15000, -1)
~~~

Nếu chỉ xử lý `sum += amount` ở mỗi revision, một đơn sẽ bị tính nhiều lần. Nếu lọc tombstone **trước** khi chọn revision mới nhất, bản active cũ có thể bị “phục sinh”.

### 4.3. Bảng quyết định

| Câu hỏi nghiệp vụ | Đơn vị quan sát | State thường cần |
| --- | --- | --- |
| Tổng tiền các giao dịch thanh toán duy nhất | `eventId` | Dedup event, sum/count theo nhóm |
| Doanh thu của các đơn đang hoạt động | Một `orderId` hiện hành | Current state theo order, sum/count theo vùng |
| Số lần đơn chuyển sang trạng thái SHIPPED | Sự kiện chuyển trạng thái | Event ID, điều kiện chuyển trạng thái và bộ đếm |
| Trung bình số đơn theo khu vực trong 5 phút | Đơn/sự kiện trong từng cửa sổ được định nghĩa | `(region, window) -> (sum,count)`, quy tắc late event |
| Đỉnh giá trị giao dịch theo khách | Sự kiện hợp lệ hoặc trạng thái hiện hành | Max theo khóa, có thể cần cấu trúc bổ sung để xử lý xóa |

**Grain của chỉ số** phải được chốt trước khi thiết kế map hay state store. Cùng một đầu vào changelog có thể dùng để dựng trạng thái hiện hành hoặc để đếm các sự kiện, nhưng hai công thức không giống nhau.

## 5. Ví dụ xuyên suốt: doanh thu hiện hành theo tenant và vùng

Giả sử luồng gửi ảnh đơn hàng có thẩm quyền theo từng revision. Trường `amountCents` là số nguyên không âm trong **đơn vị nhỏ nhất của tiền tệ đã chốt**; `deleted` cho biết bản cập nhật xóa thực thể khỏi báo cáo active. `revision` tăng theo **mỗi orderId trong tenant**.

| Thứ tự nhận | eventId | Khóa đơn | Revision | Region | amountCents | deleted | Ý nghĩa |
| ---: | --- | --- | ---: | --- | ---: | --- | --- |
| 1 | E01 | (A,DH01) | 1 | HCM | 10000 | false | Tạo DH01 |
| 2 | E02 | (A,DH02) | 1 | HCM | 20000 | false | Tạo DH02 |
| 3 | E03 | (B,DH01) | 1 | HN | 7000 | false | Đơn khác tenant |
| 4 | E04 | (A,DH01) | 2 | HCM | 15000 | false | Sửa số tiền |
| 5 | E05 | (A,DH02) | 2 | HN | 20000 | false | Chuyển vùng |
| 6 | E06 | (A,DH01) | 3 | HCM | 15000 | true | Xóa đơn |
| 7 | E02 | (A,DH02) | 1 | HCM | 20000 | false | Phát lại E02 |
| 8 | E07 | (A,DH01) | 2 | HCM | 15000 | false | Revision cũ đến sau |
| 9 | E08 | (A,DH03) | 1 | HCM | **0** | false | Đơn hợp lệ giá trị 0 |

Sau tất cả sự kiện, trạng thái hiện hành:

| Khóa đơn | Revision chọn | Trạng thái | Vùng | Đóng góp hiện hành |
| --- | ---: | --- | --- | ---: |
| (A,DH01) | 3 | Đã xóa | HCM | Không góp |
| (A,DH02) | 2 | Active | HN | 20000 |
| (A,DH03) | 1 | Active | HCM | 0 |
| (B,DH01) | 1 | Active | HN | 7000 |

Kết quả keyed aggregation:

| Khóa nhóm | sumCents | count | average khi count > 0 |
| --- | ---: | ---: | ---: |
| (A,HCM) | 0 | **1** | 0 |
| (A,HN) | 20000 | 1 | 20000 |
| (B,HN) | 7000 | 1 | 7000 |
| **Toàn bộ** | **27000** | **3** | **9000** |

Lưu ý: nhóm `(A,HCM)` có một **đơn giá trị 0**, không phải nhóm rỗng; do đó `count=1`. Bản revision 2 cũ đến sau revision 3 không làm DH01 hoạt động trở lại. Bản gửi lại E02 cũng không làm tổng tăng thêm 20000.

### 5.1. Cập nhật các trạng thái trung gian

| Khi xử lý xong | A/HCM (sum,count) | A/HN (sum,count) | B/HN (sum,count) |
| --- | --- | --- | --- |
| E01 | (10000,1) | — | — |
| E02 | (30000,2) | — | — |
| E03 | (30000,2) | — | (7000,1) |
| E04 | (35000,2) | — | (7000,1) |
| E05 | (15000,1) | (20000,1) | (7000,1) |
| E06 | — | (20000,1) | (7000,1) |
| E02 phát lại | Không đổi | Không đổi | Không đổi |
| E07 revision cũ | Không đổi | Không đổi | Không đổi |
| E08 | **(0,1)** | (20000,1) | (7000,1) |

Dấu `—` nghĩa là state nhóm không có phần tử hoặc đã được dọn khi `count=0`. Giữ hay xóa state nhóm rỗng là lựa chọn triển khai; nếu cần hiển thị nhóm không có dữ liệu theo danh mục, có thể tạo đầu ra `(0,0)` nhưng **trung bình không xác định** khi count=0.

## 6. Thiết kế state: cần giữ những gì và vì sao?

Một pipeline trong ví dụ có thể duy trì ít nhất ba loại state:

| State | Khóa | Giá trị | Mục đích |
| --- | --- | --- | --- |
| **Entity state** | `OrderKey` | Revision, region, amount, deleted | Biết đóng góp cũ để retract/update |
| **Aggregate state** | `GroupKey` | `(sumCents,count)` | Trả báo cáo theo nhóm mà không quét mọi đơn |
| **Dedup state** | `eventId` | Nội dung/fingerprint sự kiện đã thấy | Không phát hiệu ứng phụ hai lần khi retry |
| **Source progress** (ngoài hoặc cùng checkpoint) | Partition/source ID | Next offset/commit position | Biết sẽ đọc lại từ đâu sau lỗi |

Entity state và aggregate state **cần được cập nhật nhất quán**. Nếu giảm tổng HCM rồi crash trước khi chuyển entity state sang revision mới, lúc replay có thể trừ một lần nữa. Nếu ghi entity state trước nhưng tổng chưa cập nhật, có thể mất đóng góp mới.

Với nhiều nguồn hoặc nhiều partition, dedup ID phải có **phạm vi**: nếu `eventId` chỉ duy nhất bên trong source, khóa dedup đúng là `(sourceId,eventId)`, không phải một chuỗi eventId toàn hệ thống.

### 6.1. Hàm chuyển state cho một bản cập nhật

Ký hiệu bản đang lưu là `old`, ảnh mới là `next`:

1. Kiểm tra khóa, schema, revision và số tiền.
2. Nếu `eventId` đã xử lý với cùng payload: **no-op**.
3. Nếu cùng eventId nhưng payload khác: **conflict**, không tiếp tục.
4. Nếu revision mới thấp hơn revision hiện hành: **stale event**, không ghi đè.
5. Nếu revision bằng nhau và nội dung giống: **duplicate revision**, no-op.
6. Nếu revision bằng nhau nhưng nội dung khác: **revision conflict**, quarantine hoặc dừng.
7. Nếu revision cao hơn: rút đóng góp old (nếu old active), thêm đóng góp next (nếu next active), ghi state mới, rồi xác nhận nguồn theo hợp đồng commit.

~~~mermaid
flowchart TD
    A["Nhận event + khóa thực thể"] --> B["Validate schema/key/version"]
    B --> C{"eventId đã thấy?"}
    C -- "Có, cùng payload" --> D["No-op: duplicate"]
    C -- "Có, khác payload" --> X["Conflict / quarantine"]
    C -- "Chưa" --> E{"So revision với entity state"}
    E -- "Thấp hơn" --> F["Stale: không làm lùi state"]
    E -- "Bằng và giống" --> D
    E -- "Bằng và khác" --> X
    E -- "Cao hơn / chưa có" --> G["Stage: retract old, apply next"]
    G --> H["Commit entity + aggregate + dedup state"]
    H --> I["Publish update theo hợp đồng"]
~~~

Trong hệ thống thực, có thể dùng change log mang cả `before` và `after` hoặc keyed state store có transaction/checkpoint để thay việc tra cứu old. Dù theo cách nào, **không** được gộp first/last theo thứ tự worker một cách ngẫu nhiên khi yêu cầu là max revision có thẩm quyền.

## 7. Java 17: một mô hình tổng hợp theo khóa có cập nhật và rút đóng góp

Ví dụ sau chạy trong **một JVM**, lưu state bằng Java Collections. Nó minh họa cập nhật **ảnh trạng thái hiện hành** của một đơn mỗi khi nhận event. Khi sửa, chuyển vùng hay xóa, tổng theo vùng được điều chỉnh. Các bản gửi lại và revision cũ không thay đổi kết quả.

Giả định nghiệp vụ:

- `(tenantId,orderId)` là khóa thực thể; `(tenantId,region)` là khóa nhóm.
- `eventId` được giả định duy nhất **trên toàn nguồn minh họa**.
- `revision` tăng với từng thực thể; cùng revision phải có **cùng payload**, gồm thời gian sự kiện, vùng, số tiền và cờ xóa.
- Tombstone trong ví dụ vẫn mang đầy đủ các trường; một nguồn CDC thực tế có thể dùng schema tombstone khác.
- Bản ghi đã chuẩn hóa, tiền ở `amountCents`; tất cả đều cùng đơn vị tiền tệ.
- Code cố tình giữ toàn bộ event ID trong `HashMap` để dễ kiểm chứng trên một tập nhỏ; **không thích hợp cho stream vô hạn nếu thiếu retention**.

~~~java
import java.time.Instant;
import java.util.*;

public final class KeyedStatefulAggregation {
    private KeyedStatefulAggregation() {}

    public record OrderKey(String tenantId, String orderId) {}
    public record GroupKey(String tenantId, String region) {}

    public record OrderUpdate(
            String eventId,
            OrderKey key,
            long revision,
            Instant occurredAt,
            String region,
            long amountCents,
            boolean deleted) {}

    public record Current(
            long revision,
            Instant occurredAt,
            String region,
            long amountCents,
            boolean deleted) {}

    public record Totals(long sumCents, long count) {
        public Totals {
            if (sumCents < 0 || count < 0
                    || (count == 0 && sumCents != 0)) {
                throw new IllegalArgumentException("Invalid totals");
            }
        }

        public Totals add(long value) {
            return new Totals(
                    Math.addExact(sumCents, value),
                    Math.addExact(count, 1L));
        }

        public Totals subtract(long value) {
            if (count == 0L) {
                throw new IllegalStateException("Cannot retract empty group");
            }
            return new Totals(
                    Math.subtractExact(sumCents, value),
                    Math.subtractExact(count, 1L));
        }
    }

    public static final class Processor {
        private static final Totals ZERO = new Totals(0L, 0L);
        private static final Comparator<GroupKey> GROUP_ORDER =
                Comparator.comparing(GroupKey::tenantId)
                          .thenComparing(GroupKey::region);

        // Hai state này phải tương thích ở cùng ranh giới commit.
        private final Map<OrderKey, Current> orders = new HashMap<>();
        private final Map<GroupKey, Totals> totals = new HashMap<>();

        // Chỉ minh họa: không có TTL hoặc persistent state.
        private final Map<String, OrderUpdate> seenEvents = new HashMap<>();
        private long applied = 0L;
        private long duplicates = 0L;
        private long stale = 0L;

        private static void requireId(String value, String name) {
            if (value == null || value.isBlank()) {
                throw new IllegalArgumentException("Missing " + name);
            }
        }

        private static Current checked(OrderUpdate update) {
            Objects.requireNonNull(update, "update");
            requireId(update.eventId(), "eventId");
            Objects.requireNonNull(update.key(), "order key");
            requireId(update.key().tenantId(), "tenantId");
            requireId(update.key().orderId(), "orderId");
            requireId(update.region(), "region");
            Objects.requireNonNull(update.occurredAt(), "occurredAt");

            if (update.revision() <= 0 || update.amountCents() < 0) {
                throw new IllegalArgumentException(
                        "Invalid version or amount");
            }
            return new Current(
                    update.revision(),
                    update.occurredAt(),
                    update.region(),
                    update.amountCents(),
                    update.deleted());
        }

        // synchronized để demo an toàn trong một JVM;
        // KHÔNG thay thế transaction/checkpoint bền vững.
        public synchronized void onEvent(OrderUpdate update) {
            Current incoming = checked(update);

            OrderUpdate priorEvent = seenEvents.get(update.eventId());
            if (priorEvent != null) {
                if (!priorEvent.equals(update)) {
                    throw new IllegalStateException(
                            "Conflicting eventId: " + update.eventId());
                }
                duplicates = Math.addExact(duplicates, 1L);
                return;
            }

            Current old = orders.get(update.key());
            if (old != null) {
                if (incoming.revision() < old.revision()) {
                    seenEvents.put(update.eventId(), update);
                    stale = Math.addExact(stale, 1L);
                    return;
                }
                if (incoming.revision() == old.revision()) {
                    if (!incoming.equals(old)) {
                        throw new IllegalStateException(
                                "Conflicting revision for " + update.key());
                    }
                    seenEvents.put(update.eventId(), update);
                    duplicates = Math.addExact(duplicates, 1L);
                    return;
                }
            }

            // Stage trạng thái các nhóm bị ảnh hưởng TRƯỚC khi thay
            // map chính, để phép cộng/trừ lỗi không áp dở một nhóm.
            Map<GroupKey, Totals> affected = new HashMap<>();

            if (old != null && !old.deleted()) {
                GroupKey oldGroup = new GroupKey(
                        update.key().tenantId(), old.region());
                Totals oldTotals = totals.getOrDefault(oldGroup, ZERO);
                affected.put(oldGroup,
                        oldTotals.subtract(old.amountCents()));
            }

            if (!incoming.deleted()) {
                GroupKey newGroup = new GroupKey(
                        update.key().tenantId(), incoming.region());
                Totals base = affected.getOrDefault(
                        newGroup, totals.getOrDefault(newGroup, ZERO));
                affected.put(newGroup,
                        base.add(incoming.amountCents()));
            }

            // Commit logic trong RAM: mọi phép toán số học đã PASS.
            // Một kho dữ liệu bền vững cần transaction riêng.
            for (var entry : affected.entrySet()) {
                if (entry.getValue().count() == 0L) {
                    totals.remove(entry.getKey());
                } else {
                    totals.put(entry.getKey(), entry.getValue());
                }
            }
            orders.put(update.key(), incoming);
            seenEvents.put(update.eventId(), update);
            applied = Math.addExact(applied, 1L);
        }

        public synchronized SortedMap<GroupKey, Totals> snapshot() {
            SortedMap<GroupKey, Totals> copy =
                    new TreeMap<>(GROUP_ORDER);
            copy.putAll(totals);
            return Collections.unmodifiableSortedMap(copy);
        }

        public synchronized Current current(OrderKey key) {
            return orders.get(key);
        }

        public synchronized long appliedCount() { return applied; }
        public synchronized long duplicateCount() { return duplicates; }
        public synchronized long staleCount() { return stale; }
    }

    private static Instant at(String time) {
        return Instant.parse("2026-11-29T" + time + "Z");
    }

    public static void main(String[] args) {
        var a1 = new OrderKey("A", "DH01");
        var a2 = new OrderKey("A", "DH02");
        var a3 = new OrderKey("A", "DH03");
        var b1 = new OrderKey("B", "DH01");

        List<OrderUpdate> input = List.of(
                new OrderUpdate("E01", a1, 1, at("09:00:00"),
                        "HCM", 10000, false),
                new OrderUpdate("E02", a2, 1, at("09:01:00"),
                        "HCM", 20000, false),
                new OrderUpdate("E03", b1, 1, at("09:02:00"),
                        "HN", 7000, false),
                new OrderUpdate("E04", a1, 2, at("09:03:00"),
                        "HCM", 15000, false),
                new OrderUpdate("E05", a2, 2, at("09:04:00"),
                        "HN", 20000, false),
                new OrderUpdate("E06", a1, 3, at("09:05:00"),
                        "HCM", 15000, true),
                new OrderUpdate("E02", a2, 1, at("09:01:00"),
                        "HCM", 20000, false), // Retry E02.
                new OrderUpdate("E07", a1, 2, at("09:03:00"),
                        "HCM", 15000, false), // Old revision.
                new OrderUpdate("E08", a3, 1, at("09:06:00"),
                        "HCM", 0, false));     // Zero is valid.

        Processor processor = new Processor();
        input.forEach(processor::onEvent);

        processor.snapshot().forEach((key, value) ->
                System.out.println(key + " => " + value));

        System.out.println("Applied=" + processor.appliedCount());
        System.out.println("Duplicate=" + processor.duplicateCount());
        System.out.println("Stale=" + processor.staleCount());
        System.out.println("DH01 deleted="
                + processor.current(a1).deleted());
    }
}
~~~

Kết quả dự kiến (theo `GroupKey` tăng dần):

~~~text
GroupKey[tenantId=A, region=HCM] => Totals[sumCents=0, count=1]
GroupKey[tenantId=A, region=HN] => Totals[sumCents=20000, count=1]
GroupKey[tenantId=B, region=HN] => Totals[sumCents=7000, count=1]
Applied=7
Duplicate=1
Stale=1
DH01 deleted=true
~~~

### 7.1. Điều cần chú ý trong code

**Hai khóa khác nhau:** `OrderKey` xác định entity state để lấy đóng góp cũ; `GroupKey` xác định nơi ghi tổng. Khi DH02 chuyển HCM → HN, chương trình trừ ở nhóm cũ và cộng ở nhóm mới.

**Dùng bản ghi bất biến:** `Current` và `Totals` là record; không chỉnh sửa trực tiếp field trong map. Việc cập nhật tính giá trị mới rồi thay vào cấu trúc. Điều này giảm nguy cơ đối tượng đang giữ trong nhiều nơi bị sửa ngầm.

**Tách bản gửi lại và phiên bản cũ:** E02 gửi lại cùng event ID/payload là duplicate; E07 là event khác nhưng version thấp hơn phiên bản đang lưu, được xem là stale. Cả hai **không** được làm thay đổi tổng.

**Cùng revision nhưng payload khác:** chương trình từ chối, không chọn tùy tiện “bản đến cuối”. Nếu một event ID bị tái sử dụng với nội dung khác, cũng từ chối.

**Đơn số tiền 0:** `add(0)` tăng count nhưng giữ sum, vì một đơn hợp lệ có giá trị 0 khác một nhóm không có đơn.

**Tránh cập nhật dở khi số học lỗi:** phần `affected` tính trước tổng nhóm bị tác động; chỉ khi tất cả phép cộng/trừ có kết quả hợp lệ mới thay hai map. Dù vậy, đây chỉ là **tính nhất quán logic trong bộ nhớ của một tiến trình**; không bảo vệ khỏi crash ở giữa nhiều lệnh ghi hoặc đảm bảo transaction trên kho ngoài.

**Không có nguồn bền vững:** code không lưu offset, không xuất sink và giữ map `seenEvents` mãi mãi. Nó không tuyên bố đạt exactly-once end-to-end hoặc vận hành an toàn trên stream vô hạn. Phần sau trình bày các thành phần còn thiếu.

## 8. Tổng hợp theo thời gian: khóa còn gồm cửa sổ

Không phải chỉ số nào cũng là **tổng trạng thái hiện hành tích lũy vô hạn**. Nếu cần “số sự kiện hợp lệ trong mỗi 5 phút”, phải gắn **event-time window** vào khóa.

Một cửa sổ tumbling 5 phút theo UTC có thể dùng:

\[
W(t)=\left\lfloor\frac{epochSeconds(t)}{300}\right\rfloor\cdot300
\]

Khóa trở thành `(tenantId, region, windowStart)`. Các sự kiện tại `09:00:00` và `09:04:59` thuộc cửa sổ `[09:00,09:05)`, còn `09:05:00` thuộc cửa sổ tiếp theo.

~~~java
import java.time.Instant;

static Instant fiveMinuteWindowStart(Instant eventTime) {
    long seconds = eventTime.getEpochSecond();
    long startSeconds = Math.floorDiv(seconds, 300L) * 300L;
    return Instant.ofEpochSecond(startSeconds);
}
~~~

Đoạn này dựa trên epoch UTC và sử dụng số giây; nếu cần độ chính xác nano, cách **định danh cửa sổ** vẫn ổn vì mọi phần lẻ giây thuộc cùng khoảng 5 phút, nhưng cần giữ `Instant` gốc cho phép so biên. Trong dự án thật, còn phải chốt **timezone của cửa sổ lịch** nếu yêu cầu “mỗi giờ theo ngày địa phương”, đặc biệt tại khu vực có DST.

### 8.1. Tumbling, sliding và session windows

| Loại cửa sổ | Đặc điểm | Ví dụ |
| --- | --- | --- |
| **Tumbling** | Các cửa sổ không chồng lặp, cùng độ dài | `[09:00,09:05)`, `[09:05,09:10)` |
| **Sliding/hopping** | Một sự kiện có thể đóng góp vào nhiều cửa sổ | 10 phút, trượt mỗi 5 phút |
| **Session** | Biên cửa sổ phụ thuộc khoảng ngắt hoạt động theo khóa | Phiên truy cập đóng sau 30 phút không có sự kiện |
| **Global/unbounded** | State tích lũy liên tục cho khóa | Tổng hiện hành theo vùng |

Nếu dùng sliding window, **một sự kiện có thể hợp lệ trong nhiều cửa sổ**. Không được suy ra tổng số count trên tất cả cửa sổ bằng số event duy nhất toàn nguồn, vì các cửa sổ cố ý chồng nhau.

Nếu dùng session window, sự kiện đến muộn có thể **nối hai phiên đã bị tách trước đó**; state phải có khả năng hợp nhất cửa sổ và sửa kết quả đã phát. Không thể chỉ giữ một counter theo phút rồi coi đã giải quyết session semantics.

### 8.2. State per-window không giống entity-current state

Bài toán “doanh thu của các đơn **đang hoạt động**” ở phần 7 dùng state theo `OrderKey` và tổng theo `GroupKey`. Bài toán “tổng **sự kiện** phát sinh trong mỗi cửa sổ” dùng state theo `WindowKey`.

Nếu muốn tính **ảnh trạng thái hiện hành tại cuối từng cửa sổ**, chỉ nhóm event theo event time là chưa đủ: phải định nghĩa cơ chế chọn phiên bản và ảnh chụp tại mốc thời gian, xử lý sự kiện out-of-order và cập nhật cửa sổ lịch sử khi có late correction.

## 9. Event time, processing time và watermark

Ba loại thời gian cần phân biệt:

- **Event time:** thời điểm sự kiện xảy ra trong nghiệp vụ, có thể đến muộn.
- **Ingestion time:** thời điểm hệ nguồn phân tích nhận event.
- **Processing time:** thời điểm worker đang xử lý event.

Ví dụ E10 xảy ra 09:03 nhưng chỉ được xử lý lúc 09:09. Nếu nhóm theo **event time**, E10 thuộc cửa sổ `[09:00,09:05)`. Nếu nhóm theo **processing time**, nó có thể thuộc `[09:05,09:10)`. Hai kết quả đều có nghĩa khi hợp đồng khác nhau, nhưng không được đổi từ cách này sang cách khác mà không phiên bản hóa chỉ số.

### 9.1. Watermark giải quyết câu hỏi nào?

Watermark là tín hiệu ước lượng tiến độ **event time** của luồng, tùy engine và chiến lược cho phép trễ. Nó có thể được dùng để quyết định **khi nào phát kết quả theo cửa sổ, dọn state hoặc xem một late event là quá hạn**.

Ví dụ chính sách của ứng dụng:

~~~text
window:       [09:00, 09:05)
watermark:    09:07
allowedLate:  03 phút sau khi cửa sổ kết thúc

eventTime=09:04:50 đến khi watermark=09:07
    -> có thể cập nhật kết quả cửa sổ nếu policy còn cho phép

eventTime=09:03:30 đến khi watermark=09:12
    -> ngoài hạn giữ state trong chính sách minh họa
    -> side output / quarantine / correction workflow
~~~

Đây là **chính sách minh họa**, không phải quy tắc mặc định của mọi engine. Cách engine kết hợp watermark, grace period, trigger và state TTL có thể khác nhau; phải xác minh theo công cụ vận hành thực tế. Nếu state đã dọn, không thể tự làm lại chính xác cửa sổ cũ chỉ nhờ event mới đến.

### 9.2. Watermark không thay checkpoint nguồn

Ví dụ:

~~~text
Committed Kafka next-offset (partition 0): 1200
Current watermark: 2026-11-29T09:05:00Z
Processing time:  2026-11-29T09:10:30Z
~~~

Ba giá trị phục vụ ba mục đích: **đọc lại từ đâu**, **ước lượng cửa sổ đã tiến đến đâu**, và **thời điểm xử lý thực tế**. Một event có offset 1201 vẫn có thể có event time 09:02. Không được dùng watermark 09:05 để bỏ qua source offset chưa commit, hoặc dùng offset 1200 để khẳng định mọi sự kiện trước 09:05 đã đến đủ.

## 10. State TTL, retention và dữ liệu tăng vô hạn

Stateful aggregation không có giới hạn tự nhiên nếu khóa mới luôn xuất hiện. Ví dụ map `seenEvents` trong code sẽ giữ mọi event ID từng nhận. Với 10 triệu ID, bộ nhớ không chỉ bao gồm ký tự ID mà còn có overhead object, bảng băm, payload, capacity và GC.

Cần xác định riêng vòng đời cho từng loại state:

| State | Khi nào có thể dọn? | Điều kiện an toàn |
| --- | --- | --- |
| Dedup event ID | Sau dedup horizon đã chốt | Retry/replay cũ hơn horizon được xử lý theo chính sách khác |
| Entity current state | Khi thực thể hết hiệu lực và không cần bảo vệ khỏi revision cũ | Có tombstone/version retention đủ dài hoặc cơ chế nguồn khác |
| Aggregate state theo vùng không cửa sổ | Khi nhóm không còn phần tử hoặc business reset | Tránh xóa state còn cần truy vấn |
| Aggregate state theo cửa sổ | Sau watermark/grace và thời điểm công bố được chốt | Có chính sách late correction hoặc bỏ có dấu vết |
| Join state chờ nguồn còn lại | Theo cửa sổ chờ và retention của hai luồng | Có cách xử lý unmatched/late match |
| Source checkpoint | Theo vòng đời job/source generation | Tương thích retention nguồn và replay |

**TTL không phải bảo đảm “không còn sự kiện trễ”.** Nếu dedup TTL là 24 giờ nhưng nguồn có thể retry event sau 3 ngày, bản gửi lại có thể được coi như mới. Nếu xóa tombstone của DH01 quá sớm, một revision 2 cũ có thể được nhận như thực thể mới và **phục sinh đơn đã xóa**.

Cách xử lý có thể gồm tăng retention, dùng version guard tại sink, giữ checkpoint/snapshot đầy đủ hơn hoặc có quy trình backfill/đối soát. Không có một giá trị TTL áp dụng đúng cho mọi doanh nghiệp.

## 11. Trạng thái có cấu trúc và chi phí bộ nhớ

Với N thực thể, G nhóm và E event ID còn được giữ, mô hình đơn giản có dung lượng liên quan:

\[
Memory \approx N\cdot bytesPerEntity
       + G\cdot bytesPerAggregate
       + E\cdot bytesPerDedup
       + buffer/queue/overhead
\]

Đây là **ước lượng dạng mô hình**, không phải công thức chính xác cho heap Java. Kích thước thật chịu ảnh hưởng object header, Strings, map buckets, GC, số partition, serialization và bản sao trạng thái.

Ví dụ chỉ để hình dung: nếu 2 triệu entity state thực tế đo được trung bình 180 byte mỗi entry, riêng phần đó là `360000000 byte ≈ 343 MiB`, chưa tính dedup, aggregate, queue, overhead khác và headroom cho GC. Muốn quyết định RAM, cần **đo dưới workload thật**, không lấy số 180 byte làm kích thước chuẩn.

### 11.1. Cập nhật theo khóa nóng (hot key)

Nếu 70% sự kiện đều vào cùng `(tenantId, region)`, một partition giữ key đó có thể thành nút nghẽn. Một số tối ưu có điều kiện:

- Tăng hiệu quả xử lý bằng **local pre-aggregation**, nếu phép toán có thể kết hợp.
- Chia nhỏ khóa tổng hợp thành nhiều shard (`salt`) và gộp lại, **chỉ khi không phá yêu cầu thứ tự hay phép rút đóng góp cũ**.
- Phân vùng theo **entity key** để thao tác update/retraction của cùng đơn đến một owner, rồi phát delta đến tầng aggregate theo `GroupKey`.
- Thay `sum long` bằng kiểu phù hợp nếu nguy cơ tràn; dùng `BigDecimal`/`BigInteger` khi hợp đồng số học cần.

**Không tự salt khóa orderId** khi phải so revision theo đúng một thực thể; nếu hai phiên bản cùng order bị gửi tới hai owner độc lập, cả hai có thể cộng đóng góp mà không biết trạng thái của nhau.

## 12. Keyed state và xử lý phân tán

### 12.1. Partition theo khóa đúng

Trong một engine stream phân tán, keyed state thường nằm trên worker sở hữu partition tương ứng. Để xử lý tất cả revision của một đơn theo cùng trạng thái, có thể **keyBy(OrderKey)** trước bước dựng current state. Sau khi tạo delta theo nhóm, có thể **keyBy(GroupKey)** ở bước tổng hợp:

~~~mermaid
flowchart LR
    A["Event stream / partitions"] --> B["Validate + normalize"]
    B --> C["Partition theo OrderKey"]
    C --> D["Entity state: version, old contribution"]
    D --> E["Emit delta (-old, +new)"]
    E --> F["Repartition theo GroupKey"]
    F --> G["Aggregate state: sum, count"]
    G --> H["Upsert/changelog output"]
~~~

Ở pipeline hai tầng, mỗi cập nhật thực thể có thể phát **hai delta**: trừ ở nhóm cũ, cộng ở nhóm mới. Cần bảo đảm việc phát delta, cập nhật entity state, nhận delta ở tầng sau và checkpoint/commit sink **nhất quán** theo giới hạn của engine. Nếu chỉ một delta được ghi còn delta kia mất, tổng giữa các nhóm sai dù mỗi map hoạt động đúng.

### 12.2. State cục bộ không tự chia sẻ giữa worker

`HashMap` trong JVM của worker A không tự được worker B thấy. Khi rebalance hoặc scale:

1. Chốt trạng thái và vị trí nguồn tại ranh giới checkpoint phù hợp.
2. Chuyển quyền sở hữu key/partition và state sang worker mới.
3. Ngăn worker cũ tiếp tục commit sau khi mất quyền (fencing/epoch).
4. Khôi phục và tiếp tục từ đúng nguồn.
5. Kiểm tra không mất/lặp cập nhật sau chuyển.

Một số stream engine cung cấp state backend, repartition và checkpoint phối hợp sẵn; **mức exactly-once phụ thuộc cả connector/source/sink cụ thể**. Không suy ra toàn hệ thống an toàn chỉ vì dùng `keyBy`.

### 12.3. Snapshot nhất quán qua nhiều khóa

`ConcurrentHashMap.compute` bảo vệ cập nhật một khóa trong JVM, nhưng không tự tạo **transaction hai khóa** hoặc snapshot toàn cục nguyên tử. Chuyển một đơn từ HCM sang HN yêu cầu điều chỉnh hai group state; người đọc không được vô tình coi trạng thái “đã trừ HCM nhưng chưa cộng HN” là báo cáo đã commit.

Có thể dùng một state owner và ảnh chốt, transaction trên state store, hoặc thay hai phép cập nhật bằng một changelog có idempotency rồi công bố ở ranh giới commit được kiểm chứng. Trong luồng phân tán, tính đúng còn phụ thuộc cơ chế phát/nhận delta và thứ tự checkpoint của các stage.

## 13. Checkpoint, replay và đúng một lần là ba khái niệm liên quan

Một trình xử lý có thể nhận event ít nhất một lần (**at-least-once delivery**). Sau lỗi, nguồn có thể phát lại cùng event; state cục bộ đã được khôi phục hoặc chưa. Để tránh tính trùng cần thiết kế theo một trong những cơ chế phù hợp:

- **Dedup theo eventId** trong state có phạm vi retention đã chốt.
- **Revision guard** cho bản cập nhật thực thể.
- **Idempotent upsert** ở đầu ra theo khóa có thẩm quyền.
- **Checkpoint/transaction** phối hợp giữa source position, operator state và sink khi nền tảng hỗ trợ.

Ví dụ trạng thái ở checkpoint:

~~~text
source next offset  = 120
entity state        = DH01 version 3, deleted=true
aggregate A/HCM     = sum=0, count=1
dedup state         = các event ID trong horizon
sink commit         = output version 19
~~~

Nếu crash xảy ra, **khôi phục cả những phần tương ứng**. Nếu nguồn đã commit đến offset 120 nhưng aggregate state chỉ tương ứng đến 116, có thể mất đóng góp của 117–119. Nếu aggregate state đã chứa 117–119 nhưng reader quay lại 116 mà thiếu dedup/version guard, có thể tính lặp.

**Checkpoint không được đi trước phần state/output đã commit**. Đọc xong một event hoặc bỏ vào queue không đồng nghĩa đã xử lý an toàn. Nếu sink ghi được nhưng checkpoint chưa cam kết, replay phải không phát side effect trùng. Cơ chế transaction hoặc idempotent sink cần được kiểm tra bằng thử nghiệm chèn lỗi đúng tại ranh giới này.

## 14. Backpressure, lỗi dữ liệu và giới hạn tốc độ

Nếu nguồn nhận 1.000 sự kiện/giây, operator keyed state chỉ xử lý 700 sự kiện/giây, backlog lý tưởng tăng `300 sự kiện/giây` khi tốc độ ổn định. Queue có 3.000 phần tử và ban đầu rỗng có thể đầy trong khoảng **10 giây** theo mô hình đơn giản này.

Một queue có giới hạn tạo cơ sở cho **backpressure**; nó không tự làm pipeline nhanh hơn. Không giải quyết bằng cách tăng queue vô hạn hoặc **bỏ event** để dashboard hiển thị lag thấp.

Một lỗi event có thể xảy ra ở nhiều tầng:

| Lỗi | Ví dụ | Cách xử lý cần chốt |
| --- | --- | --- |
| Schema/kiểu | Số tiền sai kiểu hoặc thiếu khóa | Reject/quarantine với lý do; không tự đổi 0 |
| Trùng ID khác payload | E01 có hai nội dung | Conflict, báo nguồn/cách ly |
| Revision không hợp lệ | Revision âm hoặc bằng 0 | Không áp vào state; phân loại lỗi |
| Cùng revision khác payload | Hai trạng thái mâu thuẫn | Không chọn bản đến cuối ngẫu nhiên |
| Tràn số khi cộng | `long` vượt giới hạn | Dừng/đưa lỗi hoặc chuyển kiểu số theo hợp đồng |
| State store lỗi | Không đọc/ghi state, checkpoint thất bại | Retry an toàn từ checkpoint, không commit tiến độ |
| Sink lỗi | Cập nhật trạng thái nhưng không công bố | Khôi phục/ghi lại theo commit protocol |
| Sự kiện quá trễ | Đến sau khi window state đã dọn | Side output, correction hoặc loại theo policy có dấu vết |

Một event sai không nên bị nuốt bằng `catch(Exception ignored)`. Nếu pipeline muốn tiếp tục, phải biết event đã được **giải quyết** qua nhánh lỗi đủ bền vững rồi mới nâng vị trí nguồn vượt qua nó.

## 15. Tổng, đếm, trung bình và phép toán khó retract

Không phải mọi phép tổng hợp đều có chi phí cập nhật giống nhau.

| Phép tổng hợp | State gợi ý | Thêm một giá trị | Rút một giá trị cũ |
| --- | --- | --- | --- |
| Sum | `sum` | `sum += v` | `sum -= v` nếu biết v cũ |
| Count | `count` | `count += 1` | `count -= 1` |
| Mean | `(sum,count)` | Cộng cả hai | Rút cả hai rồi tính `sum/count` |
| Min/Max | Cực trị hiện hành, có thể thêm multiset | Cập nhật cực trị | **Khó** nếu giá trị bị xóa chính là cực trị |
| Distinct count | Tập ID hoặc cấu trúc ước lượng | Đánh dấu ID | Cần xử lý xóa/trùng; nhiều sketch không hỗ trợ retract đơn giản |
| Top-K | Heap hoặc ordered index | Thêm ứng viên | Cần tra, sửa/xóa và có thể bổ sung ứng viên thay thế |

**Giữ mỗi giá trị trung bình** là không đủ để gộp nhóm có kích thước khác nhau. Hãy giữ `(sum,count)`, rồi chia khi `count > 0`. Khi `count = 0`, trung bình **không xác định**, không tự ghi 0.

Nếu dùng `double`, thứ tự cộng khác nhau giữa các partition có thể tạo sai số vì dấu phẩy động nhị phân không kết hợp chính xác. Với tiền, nên dùng **số nguyên đơn vị nhỏ nhất** có kiểm soát tràn hoặc `BigDecimal/BigInteger` phù hợp và làm tròn ở ranh giới đã chốt.

### 15.1. Hàm merge phải phù hợp đại số

Với các tập sự kiện **không chồng lặp** và phép cộng chính xác:

\[
(S_1,N_1)\oplus(S_2,N_2)
=(S_1+S_2,N_1+N_2)
\]

Phép ghép này có tính kết hợp, giúp pre-aggregate cục bộ rồi merge phân tán. Nhưng **phép gộp đúng về toán không loại được duplicate**. Nếu hai partition đều tính cùng một event vì retry, `sum/count` vẫn bị nhân đôi.

Với trạng thái thực thể có revision và retract, việc merge không chỉ là cộng tất cả ảnh đơn: trước hết phải chọn **một bản hiện hành** hoặc áp các delta hợp lệ đúng một lần.

## 16. Quan sát stateful pipeline trong vận hành

Những metric nên đo và gắn với `job/streamId`, source generation, partition, rule version và checkpoint nếu phù hợp:

| Metric | Câu hỏi cần trả lời |
| --- | --- |
| `input_events_per_second` | Nguồn đang đưa vào bao nhiêu sự kiện? |
| `processed_events_per_second` | Operator thật sự xử lý bao nhiêu? |
| `source_lag` | Còn bao nhiêu event/byte chưa commit? |
| `state_key_count` | Có bao nhiêu entity/group/window trong state? |
| `state_size_bytes` | State backend/RAM/đĩa đang chiếm bao nhiêu? |
| `dedup_hits` | Bao nhiêu bản gửi lại được phát hiện? |
| `stale_revision_count` | Bao nhiêu sự kiện cũ đã bị bỏ ghi đè? |
| `revision_conflict_count` | Có xung đột cùng version hay không? |
| `retraction_count` | Bao nhiêu lần rút đóng góp cũ? |
| `window_late_count` | Bao nhiêu sự kiện đến trễ theo event time? |
| `too_late_count` | Bao nhiêu event vượt grace/retention? |
| `watermark_lag` | Tiến độ event time so với nguồn/xử lý? |
| `checkpoint_duration` / `checkpoint_age` | State và nguồn được chốt có kịp không? |
| `queue_depth` / `backpressure_time` | Downstream có theo kịp không? |
| `quarantine_count` / `sink_retry_count` | Có lỗi dữ liệu hoặc output đang retry? |
| `aggregate_reconciliation_error` | Sum/count so với snapshot tham chiếu lệch bao nhiêu? |

**Không chỉ nhìn throughput**: pipeline có thể xử lý 10.000 event/giây nhưng tính sai nếu mỗi revision được cộng thành một đơn mới. Nên đối soát theo khóa thực thể, theo nhóm và theo một snapshot đã chốt khi có khả năng.

Nếu `state_key_count` tăng vô hạn dù cửa sổ đã đóng, có thể thiếu TTL hoặc chức năng cleanup. Nếu `watermark_lag` lớn, có thể có partition chậm hoặc nguồn ngắt quãng; cần hiểu chính sách idle partition của engine thay vì tự tăng watermark để xóa state.

## 17. Kiểm thử tính đúng của tổng hợp có trạng thái

### 17.1. Ma trận kiểm thử

| Tình huống | Điều kiện PASS |
| --- | --- |
| Tạo một đơn mới | Sum tăng theo amount, count tăng 1 |
| Đơn hợp lệ amount = 0 | Sum giữ nguyên, count tăng 1 |
| Sửa tiền cùng vùng | Trừ amount cũ, cộng mới; count không đổi |
| Chuyển vùng | Trừ sum/count vùng cũ, cộng vùng mới |
| Xóa/tombstone | Rút đóng góp active; không phục sinh bản cũ |
| Cùng eventId, payload giống | No-op và có thể tăng metric duplicate |
| Cùng eventId, payload khác | Phát hiện conflict, không áp ngẫu nhiên |
| Revision thấp hơn đến muộn | Không ghi đè state revision cao |
| Cùng revision khác payload | Reject/quarantine |
| Hai tenant có cùng orderId | Không trộn entity và aggregate |
| Đảo thứ tự sự kiện khác version | Cuối cùng chọn max-version có thẩm quyền, không phụ thuộc thứ tự nhận |
| Event trễ thuộc cửa sổ còn nhận | Cập nhật cửa sổ đúng event time |
| Event quá trễ khi state đã dọn | Thực hiện late policy có dấu vết |
| TTL dedup hết hạn | Không tự tuyên bố dedup vô hạn |
| Retry sau crash | Không nhân đôi side effect đã commit |
| Rebalance đổi worker | State/offset và quyền sở hữu key nhất quán |
| Chia nhiều partition | Kết quả sau merge đúng khi không chồng lặp |
| Sum vượt miền `long` | Phát hiện tràn, không âm thầm wrap-around |
| Backpressure làm queue đầy | Không bỏ event hợp lệ không có chủ đích |
| Chạy lại cùng source cut/rule | Kết quả theo khóa nghiệp vụ tương đương |

### 17.2. Những bất biến quan trọng

Đối với báo cáo **một đơn hiện hành, không bị xóa đóng góp đúng một lần**, cần kiểm chứng:

1. **Tổng số count ở các nhóm** bằng số entity state đang active, nếu nhóm không giao nhau và bao phủ toàn tập.
2. **Tổng sum ở các nhóm** bằng tổng `amountCents` của các entity active hiện hành.
3. Mỗi `OrderKey` có **tối đa một Current**; revision hiện hành không giảm khi nhận sự kiện cũ.
4. Một entity active xuất hiện ở **đúng một GroupKey** theo region hiện hành.
5. Một entity deleted không đóng góp vào nhóm active, nhưng phiên bản/tombstone vẫn được giữ theo retention.
6. Gửi lại cùng event ID/payload không thay đổi `orders` hoặc `totals`.
7. Cùng eventId/revision có payload xung đột không làm state thay đổi một phần.
8. Khi chuyển region, tổng sum/count **toàn tenant** không đổi nếu chỉ đổi vùng và amount giữ nguyên.
9. Khi update amount, tổng mới bằng tổng cũ **trừ amount cũ cộng amount mới**.
10. Sau khôi phục checkpoint, cùng source position và state tạo kết quả tương đương; metric vận hành không thay thế bằng chứng về tính đúng.

### 17.3. Test Java minh họa

~~~java
// Đặt trong phương thức test với class KeyedStatefulAggregation.
var processor = new KeyedStatefulAggregation.Processor();
var key = new KeyedStatefulAggregation.OrderKey("A", "DH01");

var v1 = new KeyedStatefulAggregation.OrderUpdate(
        "E01", key, 1,
        java.time.Instant.parse("2026-11-29T09:00:00Z"),
        "HCM", 10000, false);
var v2 = new KeyedStatefulAggregation.OrderUpdate(
        "E02", key, 2,
        java.time.Instant.parse("2026-11-29T09:01:00Z"),
        "HN", 15000, false);
var deleted = new KeyedStatefulAggregation.OrderUpdate(
        "E03", key, 3,
        java.time.Instant.parse("2026-11-29T09:02:00Z"),
        "HN", 15000, true);

processor.onEvent(v1);
processor.onEvent(v2);
processor.onEvent(v2);      // Retry cùng event ID.
processor.onEvent(deleted);
processor.onEvent(v1);      // Retry sau bản xóa.

if (!processor.snapshot().isEmpty()
        || !processor.current(key).deleted()
        || processor.current(key).revision() != 3L
        || processor.duplicateCount() != 2L) {
    throw new AssertionError("Wrong keyed state or replay behavior");
}
~~~

Trong kiểm thử thực tế nên thêm **property-based tests**, nhiều thứ tự nhận dữ liệu, xung đột cùng revision, tràn số, thay đổi partition, giả lập crash và kiểm tra state/checkpoint/sink có cùng ranh giới commit. Đoạn trên là **minh họa chức năng của bộ xử lý trong RAM**, không phải vòng Content QA chuyên môn hay bằng chứng exactly-once của hệ thống.

## 18. Bài tập tự kiểm tra

Một hệ thống xử lý luồng sự kiện cho các đơn của tenant T:

| Event | orderId | Revision | Region | amountCents | Trạng thái |
| --- | --- | ---: | --- | ---: | --- |
| E01 | DH01 | 1 | HCM | 10000 | Active |
| E02 | DH02 | 1 | HCM | 20000 | Active |
| E03 | DH01 | 2 | HN | 12000 | Active |
| E04 | DH02 | 2 | HCM | 20000 | Deleted |
| E05 | DH01 | 1 | HCM | 10000 | Active (đến muộn) |

**Câu hỏi 1.** Sau E01 và E02, `(T,HCM)` có state nào? — `sum=30000,count=2`.

**Câu hỏi 2.** Khi E03 tới, có cộng thêm 12000 vào HN rồi giữ nguyên HCM không? — **Không**. Cần rút DH01 ở HCM (`-10000,-1`) rồi cộng vào HN (`+12000,+1`). Khi đó HCM là `(20000,1)`, HN là `(12000,1)`.

**Câu hỏi 3.** Khi E04 xóa DH02, HCM còn gì? — `sum=0,count=0`, có thể dọn state nhóm rỗng. HN vẫn `(12000,1)`.

**Câu hỏi 4.** E05 là bản revision 1 của DH01 đến sau revision 2. Có được đưa lại DH01 về HCM không? — **Không**. Revision 1 cũ không thắng revision 2 theo hợp đồng nguồn.

**Câu hỏi 5.** Nếu E05 trùng `eventId` đã xử lý với cùng payload, có được cộng lại không? — **Không**. Bản gửi lại là no-op. Nếu cùng eventId nhưng payload khác, cần xử lý xung đột.

**Câu hỏi 6.** Nếu phải tính “số sự kiện xảy ra mỗi 5 phút”, có dùng luôn state đơn hiện hành trên không? — **Không đủ**. Phải định nghĩa đơn vị sự kiện, `eventTime`, `windowStart`, cách xử lý duplicate và event đến muộn.

**Câu hỏi 7.** Nếu dedup state chỉ giữ ID trong 24 giờ nhưng event có thể replay sau 3 ngày, có bảo đảm không tính trùng không? — **Không chỉ nhờ dedup state đó**. Cần điều chỉnh retention hoặc dùng idempotent sink/version guard và cơ chế hồi phục tương ứng.

**Câu hỏi 8.** Một worker ghi xong aggregate state nhưng chưa commit source offset rồi crash: lần chạy lại phải làm gì? — Phải khôi phục từ checkpoint nhất quán và replay an toàn, không cộng lại những đóng góp đã được công bố. Cần giao thức state/checkpoint/sink cụ thể.

## 19. Checklist thiết kế keyed aggregation

Trước khi triển khai tổng hợp có trạng thái theo khóa, hãy xác định:

- **Grain:** Đếm sự kiện, thực thể hiện hành hay kết quả theo cửa sổ?
- **Key:** Event ID, entity key, group key và window key có đầy đủ tenant/nguồn không?
- **Update:** Event là delta độc lập, ảnh after, hay cặp before/after? Sửa/xóa cần retract gì?
- **Version:** Revision có thẩm quyền từ nguồn nào? Xử lý stale/conflict ra sao?
- **Time:** Event time, ingestion time, watermark, allowed lateness và ranh giới cửa sổ?
- **State:** Entity state, aggregate state, dedup state sống bao lâu, được lưu ở đâu?
- **Resources:** Có giới hạn RAM/đĩa, TTL, hot key và backpressure?
- **Distributed:** Key partition, chuyển owner, snapshot state, checkpoint và sink commit có nhất quán?
- **Correctness:** Có bất biến sum/count, test replay, late event, delete, cross-tenant và đối soát snapshot?
- **Output:** Kết quả là append, upsert hay changelog? Consumer biết khi nào nhận bản điều chỉnh không?

**Kết luận:** **Tổng hợp có trạng thái theo khóa** giúp pipeline luồng sự kiện cập nhật kết quả liên tục mà không quét lại toàn bộ dữ liệu. Nhưng phép tính chỉ đáng tin khi phân biệt đúng **khóa sự kiện, khóa thực thể, khóa tổng hợp và khóa cửa sổ**, giữ đủ state để **thêm, sửa, rút đóng góp**, và liên kết **state với checkpoint, retention và đầu ra**. Với hợp đồng rõ ràng và các bất biến được kiểm chứng, Java Collections/Stream API hoặc một nền tảng streaming phân tán mới có thể tổng hợp hiệu quả mà không bỏ sót, cộng trùng hay làm lùi trạng thái nghiệp vụ.
