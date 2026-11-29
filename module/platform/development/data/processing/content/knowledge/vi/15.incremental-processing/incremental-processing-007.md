# Xử lý dữ liệu thay đổi đến trễ hoặc sai thứ tự

Khi xử lý tăng dần (*incremental processing*), pipeline không đọc và tính lại toàn bộ dữ liệu sau mỗi lần thay đổi, mà chỉ tiếp nhận những phần dữ liệu mới hoặc những thay đổi kể từ lần xử lý trước. Điều này tiết kiệm I/O, CPU và độ trễ nhưng đặt ra một vấn đề quan trọng: **thứ tự bản ghi đến bộ xử lý không nhất thiết là thứ tự thay đổi nghiệp vụ hoặc thứ tự commit ở nguồn**.

Ví dụ một đơn hàng được sửa giá ba lần, nhưng do mạng, phân vùng, retry hoặc khôi phục từ checkpoint, bản sửa mới nhất lại đến **trước** bản sửa cũ. Nếu mỗi lần nhận đều ghi đè trạng thái hiện tại, đơn có thể bị “quay về quá khứ”. Nếu một sự kiện đến trễ thuộc cửa sổ đã báo cáo, việc bỏ qua nó có thể khiến doanh thu và số lượng sai. Ngược lại, nếu một bản gửi lại bị cộng vào tổng lần nữa, số liệu sẽ bị nhân đôi.

Trong chương **Xử lý tăng dần** của module **DATA_PROCESSING**, bài học này hướng dẫn phân biệt các dạng đến trễ và sai thứ tự, chọn **khóa/phiên bản** đủ tin cậy, thiết kế cập nhật **UPSERT/DELETE**, xử lý sự kiện theo **event time**, quản lý trạng thái, watermark, checkpoint và backpressure. Ví dụ sử dụng Java 17, Java Collections và Stream API; các bảo đảm khi chạy batch, streaming hoặc phân tán được nêu riêng để tránh nhầm logic xử lý bản ghi với khả năng của hệ thống vận hành.

## 1. Một thay đổi có nhiều trục thời gian và thứ tự

Một bản ghi thay đổi thường liên quan đến các mốc **khác nhau**:

| Khái niệm | Ý nghĩa | Có dùng để xác định phiên bản mới nhất không? |
|---|---|---|
| **Event time** | Thời điểm nghiệp vụ xảy ra theo nguồn | Dùng cho cửa sổ/báo cáo; **không mặc định** là thứ tự cập nhật DB |
| **Commit/log position** | Thứ tự được xác nhận trong log của hệ nguồn, ví dụ vị trí CDC | Có thể dùng cho thứ tự thay đổi nếu nguồn bảo đảm và biết phạm vi |
| **Entity revision / sequence** | Phiên bản tăng theo từng thực thể, ví dụ `orderId` | Thích hợp chọn phiên bản sau cùng nếu đơn điệu và không tái sử dụng |
| **Ingestion time** | Thời điểm hệ nhận hoặc broker ghi nhận bản ghi | Hữu ích đo trễ; không luôn phản ánh thứ tự nguồn |
| **Processing time** | Thời điểm worker thực thi logic | Dùng timer/TTL vận hành; không phải bằng chứng nghiệp vụ |
| **Effective time** | Thời điểm một thay đổi có hiệu lực theo nghiệp vụ | Cần cho báo cáo lịch sử/temporal join; có thể bị sửa hồi tố |

Giả sử cùng một đơn hàng `O-17` có các phiên bản đầy đủ (*after-image*) sau:

| Revision | Giá trị hiện tại của đơn | Event time | Thời điểm worker nhận |
|---:|---:|---|---|
| 1 | 1.000 cent | 10:00 | 10:01 |
| 2 | 1.800 cent | 10:02 | **10:08** |
| 3 | 2.500 cent | 10:04 | **10:06** |

Nếu chỉ làm `state.put(orderId, incomingAmount)` theo thứ tự **nhận**, pipeline ghi 1.000 → 2.500 → **1.800**, dù revision 3 mới hơn. Kết quả cuối bị sai.

Với bản ghi là **trạng thái đầy đủ sau thay đổi**, có thể chọn revision cao nhất (và xử lý xung đột rõ ràng) để trạng thái cuối là **2.500 cent**. Nhưng với bản ghi chỉ mang **phép cộng/trừ delta**, không thể dùng chiến lược ấy mà vẫn mong bảo toàn mọi tác động trung gian.

**Nguyên tắc đầu tiên:** phải phân biệt *thứ tự vận chuyển*, *thứ tự sửa đổi dữ liệu* và *thứ tự thời gian nghiệp vụ* trước khi chọn cách xử lý.

## 2. Đến trễ, sai thứ tự, gửi lại và chỉnh sửa hồi tố không phải một hiện tượng

| Hiện tượng | Ví dụ | Nguy cơ | Hành động điển hình |
|---|---|---|---|
| **Out-of-order change** | Revision 3 đến trước revision 2 | Ghi đè phiên bản mới bằng phiên bản cũ | So revision/log position; buffer nếu cần mọi thay đổi |
| **Late event** | Sự kiện lúc 10:03 đến sau lúc phát báo cáo 10:00–10:05 | Thiếu đóng góp hoặc phải sửa kết quả đã phát | Watermark, allowed lateness, upsert/retraction |
| **Redelivery/replay** | Cùng `changeId` được nhận sau timeout | Cộng tác động hai lần | Dedup theo identity/idempotent sink |
| **Correction hồi tố** | Ngày hôm nay sửa khoản tiền của giao dịch tuần trước | Báo cáo lịch sử không còn đúng | Bù trừ đóng góp cũ, tái tính cửa sổ/nhóm |
| **Duplicate từ producer** | Một thao tác có ID mới nhưng thực ra là retry cùng ý định | Hai sự kiện có thể được coi hợp lệ | Cần khóa thao tác nghiệp vụ ổn định |
| **DELETE đến muộn** | Xóa revision 4 tới sau revision 5 đã khôi phục đối tượng | Có thể xóa nhầm phiên bản mới | Giữ revision/tombstone và từ chối stale delete |
| **Missing change** | Nhận v1 rồi v3, không thấy v2 | Mất tác động nếu là delta | Phát hiện gap, replay/backfill hoặc đối soát snapshot |
| **Conflict cùng version** | Hai payload khác nhau cùng revision 7 | Không rõ cái nào đúng | Quarantine, lỗi contract hoặc dùng thứ tự phụ được nguồn bảo đảm |

Đừng dùng các từ “late” và “duplicate” như một loại lỗi duy nhất. Một event nghiệp vụ đến trễ nhưng có ID mới và hợp lệ **không phải duplicate**. Một bản gửi lại có thể được nhận rất sớm; nó vẫn là duplicate về **danh tính thay đổi**. Cùng `entityId` cũng không phải cùng event: một đơn hàng có thể được tạo, sửa, thanh toán và hủy qua nhiều thay đổi hợp lệ.

## 3. Hợp đồng dữ liệu thay đổi: cần biết điều gì trước khi áp dụng?

Một bản ghi thay đổi điển hình có thể chứa:

```text
sourceId       = "order-service"
entityId       = "O-17"
changeId       = "chg-03"             # ổn định qua các lần gửi lại
revision       = 3                    # tăng theo entity
operation      = UPSERT              # UPSERT | DELETE
after          = {amountCents: 2500, orderTime: "..."}  # full image
eventTime      = "2026-11-29T10:04:00Z"
receivedAt     = "2026-11-29T10:06:00Z"
schemaVersion  = 1
```

Hợp đồng tối thiểu phải trả lời:

1. **Danh tính đối tượng:** khóa `(sourceId, entityId)` hay cần thêm `tenantId`/namespace? Một entity có thể tái sử dụng ID sau khi xóa không?
2. **Danh tính thay đổi:** `changeId` có giữ nguyên khi producer retry không? Có trường hợp một thay đổi xuất hiện trên nhiều topic không?
3. **Thứ tự đáng tin:** `revision` tăng theo từng entity, `sourceSequence` hay vị trí commit trong log? Nó có duy nhất, đơn điệu và có phạm vi nào?
4. **Dạng payload:** mỗi UPSERT là **trạng thái đầy đủ** sau thay đổi, **patch**, hay **delta**? Có cả before-image không?
5. **DELETE:** tombstone có phiên bản không? Khi xóa, còn phải giữ dấu vết phiên bản đến bao lâu?
6. **Thời gian:** `eventTime`, `effectiveTime`, `receivedAt` được khai báo rõ về múi giờ, độ phân giải và khả năng thay đổi không?
7. **Missing/replay/conflict:** làm sao biết thiếu phiên bản? Nếu cùng revision nhưng khác payload thì fail hay chọn theo thứ tự nguồn nào?
8. **Phạm vi đầu ra:** cần trạng thái mới nhất, cần phát **từng thay đổi**, hay cần báo cáo lịch sử theo event-time?
9. **Bảo đảm vận hành:** offset/checkpoint, transaction ở sink, khả năng replay và thời hạn state retention ra sao?

**Không lấy `receivedAt` hay `System.currentTimeMillis()` làm revision thay thế** khi nguồn có cơ chế thứ tự đáng tin. Đồng hồ giữa các node có thể lệch; hai commit có thể cùng timestamp; retry làm thay đổi thời điểm nhận nhưng không tạo thay đổi mới.

### Thứ tự toàn cục và thứ tự theo khóa

`revision` có thể chỉ tăng trong từng `entityId`: revision 7 của đơn A **không so được** với revision 9 của đơn B về “cái nào được commit trước”. Nhiều partition Kafka có offset độc lập, không mặc nhiên tạo một thứ tự toàn cục. Một hệ CDC có log position/transaction metadata có thể cung cấp thứ tự commit trong một phạm vi xác định, nhưng phải kiểm hợp đồng cụ thể và cách xử lý transaction đa bảng/đa shard.

## 4. Hai chiến lược xử lý phụ thuộc dạng thay đổi

### 4.1. UPSERT chứa trạng thái đầy đủ: giữ revision mới nhất

Với một entity, nếu mỗi thay đổi mang **toàn bộ trạng thái sau khi commit**, ta có thể duy trì:

```text
state[entityKey] = (maxAppliedRevision, latestAfterImageOrTombstone)
```

Quy tắc:

- `incoming.revision > stored.revision`: áp dụng trạng thái mới.
- `incoming.revision < stored.revision`: **STALE**, không ghi đè; vẫn có thể ghi metric.
- `incoming.revision == stored.revision` và payload/change identity giống: **REPLAY**.
- `incoming.revision == stored.revision` nhưng payload khác: **CONFLICT**, không chọn tùy ý.
- UPSERT sau DELETE chỉ được phép khi revision cao hơn và **hợp đồng cho phép tái tạo** đối tượng.

Cách này cho **trạng thái cuối cùng đúng theo revision lớn nhất đã quan sát** mà không buộc nhận đủ mọi revision trước đó, *nếu* payload là full after-image và không cần thực thi side effect bắt buộc cho mỗi thay đổi. Nếu revision 3 đến trước revision 2, có thể nhận revision 3 ngay; revision 2 sau đó bị bỏ vì cũ.

**Giới hạn:** giữ snapshot mới nhất không chứng minh đã xử lý đầy đủ các sự kiện trung gian. Nếu nghiệp vụ cần phát hóa đơn cho mỗi lần thay đổi, ghi audit đầy đủ, trừ tồn kho bằng mỗi delta, hoặc xử lý transition có side effect, không được âm thầm bỏ revision bị trễ.

### 4.2. Delta/patch: phải bảo đảm đúng chuỗi thao tác

Giả sử nguồn phát các thao tác trên số dư:

```text
v1: đặt số dư ban đầu = 100
v2: trừ 20
v3: nhân đôi

Thứ tự đúng: (100 - 20) × 2 = 160
Đảo v2 và v3: (100 × 2) - 20 = 180   # sai
```

Với delta/patch không giao hoán, cần **áp dụng đủ những thay đổi theo thứ tự nguồn** hoặc dùng một cơ chế tái dựng snapshot đáng tin. Các lựa chọn:

- Buffer theo `entityKey` và revision, chỉ áp dụng revision kế tiếp khi đã đủ tiền đề.
- Phát hiện gap, retry lấy thay đổi thiếu, hồi phục từ log/checkpoint hoặc nạp lại after-image.
- Đặt giới hạn số bản ghi chờ, thời hạn chờ và xử lý overflow/quarantine.
- Nếu thiết kế hỗ trợ toán tử giao hoán/CRDT, có thể giảm phụ thuộc thứ tự **trong những điều kiện toán học và nghiệp vụ đã chứng minh**, không mặc định mọi phép cộng có thể replay vô hạn.

Ngay cả với phép cộng giao hoán, **gửi lại cùng delta sẽ cộng hai lần** nếu không dedup theo `changeId`. Tính giao hoán **không đồng nghĩa idempotent**. Một nguồn CDC có before/after-image giúp tính delta bù trừ mà không cần replay thao tác cũ, nhưng vẫn phải xử lý version và lỗi trùng.

## 5. Java 17: áp dụng after-image có bảo vệ phiên bản

Ví dụ sau mô phỏng bảng materialized **đơn hàng hiện hành**, mỗi UPSERT mô tả **đầy đủ** giá trị sau sửa: `amountCents` là số cent USD dương và `orderTime` là thời điểm nghiệp vụ cần giữ. `DELETE` xóa trạng thái hoạt động nhưng vẫn giữ **tombstone có revision** để ngăn bản sửa cũ hồi sinh bản ghi.

Mục tiêu là phân biệt **APPLIED**, **STALE**, **REPLAY** và **CONFLICT**; trường `receivedAt` chỉ phục vụ quan sát và **không** tham gia đánh giá đồng nhất của thay đổi.

### 5.1. Mô hình thay đổi và state

```java
import java.time.Instant;

record OrderKey(String sourceId, String orderId) {}

enum ChangeKind { UPSERT, DELETE }

record OrderChange(
    OrderKey key,
    long revision,
    String changeId,
    ChangeKind kind,
    Long amountCents,
    Instant orderTime,
    Instant receivedAt
) {}

// Nội dung nghiệp vụ của một revision; không chứa metadata nhận.
record AfterImage(
    ChangeKind kind, Long amountCents, Instant orderTime
) {}

record VersionedState(
    long revision, String changeId, AfterImage after
) {}

enum ApplyDecision { APPLIED, STALE, REPLAY, CONFLICT }

record ActiveOrder(OrderKey key, long amountCents, Instant orderTime) {}
```

Với kiểu trên, `AfterImage(DELETE, null, null)` biểu diễn tombstone. `VersionedState` giữ revision của cả bản ghi đã xóa, còn `ActiveOrder` chỉ đại diện cho UPSERT đang hiệu lực.

### 5.2. Bộ cập nhật in-memory có kiểm tra revision

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

final class LatestOrderStore {
    private final Map<OrderKey, VersionedState> state = new HashMap<>();

    private static AfterImage validate(OrderChange c) {
        if (c == null || c.key() == null
                || c.key().sourceId() == null
                || c.key().sourceId().isBlank()
                || c.key().orderId() == null
                || c.key().orderId().isBlank()
                || c.revision() <= 0
                || c.changeId() == null
                || c.changeId().isBlank()
                || c.kind() == null
                || c.receivedAt() == null) {
            throw new IllegalArgumentException("Invalid change metadata");
        }

        if (c.kind() == ChangeKind.UPSERT) {
            if (c.amountCents() == null || c.amountCents() <= 0
                    || c.orderTime() == null) {
                throw new IllegalArgumentException("Invalid UPSERT after-image");
            }
        } else {
            if (c.amountCents() != null || c.orderTime() != null) {
                throw new IllegalArgumentException(
                    "DELETE must have no after-image values"
                );
            }
        }
        return new AfterImage(
            c.kind(), c.amountCents(), c.orderTime()
        );
    }

    // Đồng bộ hóa đơn giản cho ví dụ trong một JVM.
    synchronized ApplyDecision apply(OrderChange change) {
        AfterImage incoming = validate(change);
        VersionedState previous = state.get(change.key());

        if (previous != null) {
            if (change.revision() < previous.revision()) {
                return ApplyDecision.STALE;
            }
            if (change.revision() == previous.revision()) {
                boolean sameChange =
                    Objects.equals(previous.changeId(), change.changeId())
                    && Objects.equals(previous.after(), incoming);
                return sameChange
                    ? ApplyDecision.REPLAY
                    : ApplyDecision.CONFLICT;
            }
        }

        state.put(change.key(), new VersionedState(
            change.revision(), change.changeId(), incoming
        ));
        return ApplyDecision.APPLIED;
    }

    synchronized List<ActiveOrder> activeOrders() {
        return state.entrySet().stream()
            .filter(e -> e.getValue().after().kind()
                == ChangeKind.UPSERT)
            .map(e -> new ActiveOrder(
                e.getKey(),
                e.getValue().after().amountCents(),
                e.getValue().after().orderTime()
            ))
            .toList();
    }

    synchronized long currentTotalCents() {
        return activeOrders().stream()
            .mapToLong(ActiveOrder::amountCents)
            .reduce(0L, Math::addExact);
    }
}
```

**Giải thích cơ chế:**

1. `validate` xác nhận khóa, revision, loại thay đổi và after-image; dữ liệu sai bị từ chối **trước** khi cập nhật.
2. Chỉ revision lớn hơn mới có quyền thay state. Revision nhỏ hơn không được làm lùi trạng thái.
3. Cùng revision cần so cả `changeId` và `AfterImage`; việc metadata vận chuyển `receivedAt` khác nhau **không** tạo bản sửa nghiệp vụ mới.
4. DELETE **không** xóa entry khỏi `Map` ngay; entry tombstone giữ `revision` để bản UPSERT cũ không được áp dụng sau DELETE.
5. Tổng tiền được **tính lại từ materialized state hiện hành**, nên không tăng do replay/stale change. Cách này dễ kiểm chứng nhưng có chi phí `O(numberOfActiveOrders)` cho mỗi lần đọc tổng.

**Giới hạn của ví dụ:** `synchronized` chỉ bảo vệ các thao tác trong **một JVM**, không thay thế transaction giữa state/sink hay keyed state phân tán. `HashMap` không bền qua restart. Nếu khởi động lại với state rỗng, một revision cũ có thể được nhận như mới. Việc lưu checkpoint/restore và phiên bản cấu trúc state là trách nhiệm của runtime hoặc kho bền. Trong ví dụ, revision có thể **nhảy số** vì mỗi UPSERT là full after-image; nếu nguồn phát patch/delta hoặc yêu cầu side effect trên mọi revision, **không dùng** quy tắc này để bỏ qua gap.

### 5.3. Minh họa revision sai thứ tự, replay và DELETE muộn

```java
import java.time.Instant;

LatestOrderStore store = new LatestOrderStore();
OrderKey key = new OrderKey("order-service", "O-17");
Instant base = Instant.parse("2026-11-29T10:00:00Z");

OrderChange v3 = new OrderChange(
    key, 3L, "change-3", ChangeKind.UPSERT,
    2500L, base.plusSeconds(240), base.plusSeconds(360)
);
OrderChange v2 = new OrderChange(
    key, 2L, "change-2", ChangeKind.UPSERT,
    1800L, base.plusSeconds(120), base.plusSeconds(480)
);
OrderChange v3Retry = new OrderChange(
    key, 3L, "change-3", ChangeKind.UPSERT,
    2500L, base.plusSeconds(240), base.plusSeconds(600)
);
OrderChange v4Delete = new OrderChange(
    key, 4L, "change-4", ChangeKind.DELETE,
    null, null, base.plusSeconds(720)
);

ApplyDecision d1 = store.apply(v3);        // APPLIED
ApplyDecision d2 = store.apply(v2);        // STALE
ApplyDecision d3 = store.apply(v3Retry);   // REPLAY
long beforeDelete = store.currentTotalCents(); // 2500
ApplyDecision d4 = store.apply(v4Delete);  // APPLIED
long afterDelete = store.currentTotalCents();  // 0
ApplyDecision d5 = store.apply(v3);        // STALE

// Revision 3 đã quan sát, revision 2 đến sau không ghi đè.
// DELETE revision 4 có hiệu lực; UPSERT revision 3 không hồi sinh order.
```

Nếu hai bản cùng revision 3 mang hai amount khác nhau, hàm trả `CONFLICT` để caller đưa vào nhánh điều tra, **không** chọn bản đến sau. Các biến `d1`–`d5` và hai tổng tạo cơ sở cho bài kiểm thử ở phần sau.

## 6. Tổng hợp tăng dần: phải bù trừ đóng góp cũ

Mô hình `LatestOrderStore` tính lại tổng tiền bằng cách quét state hiện hành. Khi cần xử lý rất nhiều đơn liên tục, một hệ thống có thể giữ **aggregate tăng dần** theo khách hoặc ngày. Lúc ấy update không chỉ “cộng amount mới”; phải **rút đóng góp cũ** và thêm đóng góp mới.

Gọi `contribution(old)` là giá trị mà phiên bản đang lưu đưa vào nhóm, `contribution(new)` là giá trị của phiên bản mới hợp lệ:

\[
 A_{\text{new}} =
 A_{\text{old}}
 - \operatorname{contribution}(\text{old})
 + \operatorname{contribution}(\text{new}).
\]

Với một order:

| Thay đổi hợp lệ | Trạng thái trước | Trạng thái sau | Delta của tổng hiện hành |
|---|---:|---:|---:|
| `INSERT v1` | Không có | 1.000 | +1.000 |
| `UPDATE v2` | 1.000 | 1.800 | **+800**, không phải +1.800 |
| `UPDATE v3` | 1.800 | 2.500 | **+700**, không phải +2.500 |
| `DELETE v4` | 2.500 | Không còn | **-2.500** |
| Replay `v3` sau `v4` | Không còn, tombstone v4 | Không đổi | **0** |

Nếu v3 đến **trước** v2 và chứa **full after-image**, phép chuyển từ trạng thái v1 sang v3 cần áp dụng `+1500`; khi v2 đến sau, coi là stale và không áp dụng. Kết quả hiện hành vẫn là 2.500. Nhưng nếu v3 chỉ là `+700` chứ **không** mang trạng thái mới, không thể bỏ qua delta v2 `+800` trừ khi đã có snapshot đủ mới hoặc chiến lược tổng hợp khác được chứng minh.

### Khi thay đổi khóa nhóm hoặc thời gian nghiệp vụ

Giả sử đơn `O-17` ở revision 2 được ghi cho **ngày 29/11** với 1.800 cent. Revision 3 sửa cả thời gian nghiệp vụ sang **ngày 30/11**, số tiền 2.500 cent:

```text
Before:  (day=2026-11-29, amount=1800)
After:   (day=2026-11-30, amount=2500)

date[2026-11-29] -= 1800   // rút khỏi nhóm cũ
date[2026-11-30] += 2500   // thêm vào nhóm mới
```

Chỉ cập nhật nhóm ngày mới sẽ làm ngày cũ vẫn chứa đóng góp đã lỗi thời. Khi nhóm theo `customerId`, currency, partition hay cửa sổ event-time, áp dụng nguyên tắc tương tự: **remove old contribution, add new contribution**.

**Điều kiện để cập nhật đúng:** state phải còn giữ **old value** và **old group key** hoặc có cách dựng lại giá trị cũ. Phép cập nhật state revision, tổng nhóm và ghi sink cần được phối hợp nguyên tử hoặc bằng giao thức idempotent/changelog, nếu không crash giữa hai bước có thể làm lệch số liệu. `Math.subtractExact` và `Math.addExact` giúp phát hiện overflow/underflow số nguyên ở cấp JVM; không tự cung cấp giao dịch phân tán.

### Tránh cách sửa sai bằng `SUM(DISTINCT amount)`

Hai đơn hàng khác ID cùng 1.800 cent vẫn là hai đơn hợp lệ. `SUM(DISTINCT amount)` có thể xóa mất một khoản tiền thật, còn `COUNT(*)` trên changelog có thể đếm nhiều revision của cùng đơn. Phải chọn đúng **grain** (một dòng hiện hành cho một entity hay một sự kiện thay đổi) và đúng khóa theo hợp đồng.

## 7. Khi nào phải chờ các revision còn thiếu?

**Revision tăng** chỉ cho biết thứ tự, không tự đảm bảo mọi revision đã đến. Có hai trường hợp:

**Trường hợp A — full after-image, chỉ cần trạng thái hiện tại:** đang giữ v1, nhận v3 trước v2. Có thể áp dụng v3 ngay, bỏ v2 khi nó đến. Hệ thống cần công bố rằng những trạng thái trung gian không được phát thành tác động nghiệp vụ độc lập; lịch sử đầy đủ cần lưu ở changelog/audit riêng.

**Trường hợp B — patch/delta hoặc cần xử lý mọi transition:** đang giữ v1, nhận v3 nhưng thiếu v2. Phải chờ hoặc truy xuất v2 trước, vì:

```text
State ban đầu = 100
v2: SUBTRACT 20
v3: MULTIPLY 2

Đúng: 160
Sai khi áp v3 rồi v2: 180
```

Hướng xử lý delta theo revision **liên tiếp trong từng key**:

```text
expectedRevision = lastAppliedRevision + 1
if incoming.revision == expectedRevision:
    apply delta atomically; increment lastAppliedRevision
    drain buffered changes while next revision is available
else if incoming.revision > expectedRevision:
    buffer by revision, request missing segment
else:
    recognize replay/stale; verify change identity if possible
```

Đây là pseudocode, **không phải** một thuật toán có thể sao chép nguyên xi cho mọi nguồn: một số producer có sequence toàn cục với các số bị bỏ qua trên từng entity; ở đó `lastRevision + 1` **không** phải revision kế tiếp hợp lệ cho entity. Cần contract xác nhận sequence **liên tiếp theo khóa**, hoặc phải dùng cơ chế offset/log/query thích hợp để biết có thực sự thiếu thay đổi.

**Giới hạn buffer là bắt buộc.** Nếu v2 không bao giờ đến, v3 không được treo vô hạn. Đặt ngưỡng số key chờ, độ dài hàng đợi, thời hạn chờ; khi quá hạn có thể lấy snapshot mới, yêu cầu replay, chuyển key sang quarantine hoặc fail công đoạn theo yêu cầu độ đúng. Không tự bỏ gap rồi tiếp tục áp patch không có căn cứ.

### “Cập nhật mới nhất thắng” có thực sự nghĩa là last-write-wins?

“Last” phải chỉ rõ là **lần commit cuối ở nguồn** hay **lần đến consumer cuối**. Quy tắc “last received wins” trên dữ liệu đến sai thứ tự gần như chắc chắn làm lùi phiên bản. Nếu nhiều producer được phép ghi đồng thời và không có thứ tự total được nguồn bảo đảm, việc chọn theo timestamp cần một chính sách conflict resolution/chủ sở hữu rõ ràng; không ngầm coi timestamp hệ thống là một clock toàn cục hoàn hảo.

## 8. Event-time, watermark và dữ liệu đến muộn

Vấn đề **sai thứ tự revision** khác vấn đề **sự kiện đến muộn so với cửa sổ event-time**. Một UPSERT có revision cao nhất vẫn có thể sửa lại giao dịch thuộc **cửa sổ quá khứ**.

Giả sử cửa sổ tổng tiền `[10:00, 10:05)` đã phát giá trị lúc hệ thống nhận watermark tới 10:05. Sau đó, một sự kiện với `eventTime=10:03` tới. Việc nó được xử lý hay không phụ thuộc hợp đồng **allowed lateness** và trạng thái cửa sổ còn được giữ.

```text
Event time:  10:00 -------- 10:03 -------- 10:05 -------- 10:07
                                E            window end    allowed lateness end
                                |
Processing time:        ... later arrival ...
                                |
Watermark:  tiến độ event-time do runtime xác định
```

Một thiết kế có thể:

1. Phát kết quả **tạm** khi watermark đạt mốc kết thúc cửa sổ.
2. Tiếp nhận và bù trừ các bản ghi muộn còn trong allowed lateness.
3. Phát **UPDATE/retraction/upsert** với cùng khóa cửa sổ thay vì append một tổng mới không có liên hệ.
4. Sau khi vượt mốc hoàn tất theo hợp đồng, dừng cập nhật thông thường; dữ liệu quá muộn chuyển sang nhánh đối soát/backfill hoặc chính sách loại có ghi nhận.

**Watermark là tín hiệu tiến độ event-time, không chứng minh tuyệt đối rằng mọi event cũ đều đã tới.** Hơn nữa, watermark **không xếp thứ tự revision trong CDC** và không thay thế kiểm tra `changeId` hoặc version. Một sự kiện đến muộn hợp lệ có thể có revision mới nhất; một bản sửa revision cũ có thể đến ngay trong cửa sổ hiện tại nhưng vẫn phải bị coi là stale.

### Correction hồi tố vượt cửa sổ

Nếu hôm nay nhận revision mới sửa `orderTime` hoặc amount của đơn tuần trước, việc sửa doanh thu ngày cũ có thể nằm **ngoài allowed lateness thông thường**. Khi đó cần một đường **historical correction/backfill**:

- Xác định cửa sổ/nhóm cũ và mới bị ảnh hưởng.
- Tìm trạng thái trước/sau đúng phiên bản.
- Phát điều chỉnh hoặc tái tính báo cáo lịch sử từ snapshot/changelog đáng tin.
- Gắn `revision/runId` và bảo đảm sink có thể thay thế giá trị cũ.

Đây là quyết định nghiệp vụ về **khả năng sửa lịch sử**, không chỉ là “đợi watermark lâu hơn”. Để báo cáo đã chốt vĩnh viễn, có thể dùng bút toán điều chỉnh ở kỳ sau thay vì viết lại kỳ trước; hai cách có ngữ nghĩa khác nhau và phải được công bố.

## 9. CDC, backfill và việc chuyển từ snapshot sang thay đổi tăng dần

Trong pipeline từ cơ sở dữ liệu, *change data capture* (CDC) đọc các thay đổi từ log/luồng sự kiện. Khi khởi động lần đầu, hệ thống thường cần **snapshot ban đầu** rồi mới xử lý CDC tiếp theo. Nếu phối hợp sai ranh giới, có thể **bỏ sót** một update phát sinh giữa lúc chụp và lúc bắt đầu theo dõi, hoặc **áp dụng hai lần** cùng một thay đổi.

Mô hình khái niệm:

```text
T0: bắt đầu snapshot nhất quán / xác định mốc log
  |
  +---- đọc trạng thái bảng tại mốc snapshot
  |
  +---- ghi lại hoặc buffer changes theo commit/log position
  |
T1: snapshot hoàn tất
  |
  +---- chuyển tiếp sang CDC không có gap / xử lý overlap idempotent
  |
  +---- duy trì checkpoint vị trí log cùng state
```

Những câu hỏi bắt buộc:

- Snapshot có nhất quán giữa các bảng/trang đọc không? Nó tương ứng với **log position/transaction boundary** nào?
- Các thay đổi phát sinh trong lúc snapshot có được buffer/replay từ đúng ranh giới không?
- Nếu một change hiện ở cả snapshot và CDC, cách nhận diện overlap nào bảo đảm không áp tác động hai lần?
- Có metadata transaction order/commit marker để giữ tính nguyên tử của những cập nhật nhiều bảng không?
- CDC log có retention đủ để bắt kịp khi snapshot/backfill dài không?
- Sau fail/restart, checkpoint nguồn và state materialized có được khôi phục cùng logic không?

Không thể lấy `MAX(updated_at)` làm một cursor **luôn an toàn** cho mọi DB: nhiều dòng có thể cùng timestamp, đồng hồ có thể không đơn điệu theo commit, một update có thể sửa timestamp cũ và DELETE thường không xuất hiện trong query trên bảng đang còn dòng. Nếu chỉ có `updated_at`, cần hiểu giới hạn, thêm khóa phá hòa, overlap có chủ đích, reconciliation và cơ chế đọc tombstone riêng theo khả năng nguồn.

### Backfill lịch sử khi pipeline đã chạy

Một batch backfill có thể mang revision **cũ** đến sau CDC mới. Nếu sink là materialized latest-state, version guard ngăn backfill làm lùi state. Nhưng nếu backfill nhằm **tái tính một báo cáo lịch sử**, không được loại mọi dữ liệu cũ chỉ vì revision nhỏ hơn state hiện tại; phải chạy trong **phạm vi snapshot/as-of và output version riêng**, hoặc tái xây dựng kết quả lịch sử bằng changelog.

**Lựa chọn cập nhật hiện tại** và **tính toán lại lịch sử** là hai công việc khác nhau; dùng một policy “stale → drop” cho cả hai dễ tạo dữ liệu lịch sử không đầy đủ.

## 10. DELETE, tombstone và thời hạn lưu phiên bản

Một DELETE có thể đến muộn hoặc được phát lại. Nếu sau DELETE ta xóa hẳn mọi dấu vết của entity, bản UPSERT cũ đến sau có thể “hồi sinh” đối tượng:

```text
v3 UPSERT: amount=2500
v4 DELETE: entity không còn
    (nếu xóa luôn stored revision)
v2 UPSERT đến muộn: amount=1800
    -> sai: tạo lại entity đã bị xóa
```

Giữ `tombstone = (entityKey, deleted=true, revision=4)` giúp v2 bị từ chối là stale. Nếu nghiệp vụ cho phép tạo lại cùng entityId, lần tái tạo phải mang **revision/epoch lớn hơn**, hoặc khóa định danh mới rõ ràng.

**Tombstone retention** cần được chọn dựa trên:

- Thời hạn replay và outage cần bảo vệ.
- Retention của log CDC và khả năng backfill lịch sử.
- Cam kết không tái sử dụng ID hoặc quy tắc namespace/epoch.
- Có kho version-high-watermark bền vững khác hay không.
- Chính sách xóa dữ liệu/riêng tư áp dụng với bản sao và log.

Nếu tombstone bị TTL sau 24 giờ nhưng nguồn có thể replay bản cũ sau 30 ngày, không được tuyên bố việc xóa sẽ luôn đúng. Có thể cần lưu **minimum version/fence** hoặc kho đánh dấu đã xóa bền vững với miền lưu trữ phù hợp, không chỉ dựa vào một `HashMap` có TTL ngắn.

## 11. Dedup, checkpoint, idempotency và ranh giới commit

Giữ revision mới nhất giúp chống stale, nhưng **chưa tự giải quyết** việc áp side effect ở các bước khác. Hãy xét lỗi:

```text
Receive change v5
   -> update state
   -> write aggregate to sink
   -> commit source offset
        |
        +-- crash sau ghi sink nhưng trước commit offset
        |
Restart -> replay v5
```

Nếu state và offset được restore ở một phiên bản **trước v5**, v5 có thể lại được coi mới. Nếu sink chỉ `INSERT` thêm số tiền hoặc phát message không có khóa idempotency, tác động bị nhân đôi. Vì vậy cần chọn cơ chế phù hợp:

- Ghi **state + tiến độ nguồn** vào checkpoint nhất quán theo runtime.
- Ghi kết quả bằng **upsert theo khóa kết quả ổn định** và version guard (ví dụ `(sourceId,orderId)` hoặc `(customerId,windowId)`).
- Dùng **transaction/outbox** khi phải phối hợp marker đã xử lý với thay đổi DB hoặc phát message.
- Với các side effect không thể rollback, dùng **idempotency key ở hệ nhận** hoặc quy trình bù trừ rõ ràng.
- Giữ khả năng replay và đối soát khi crash xảy ra ở mọi ranh giới ghi.

Tránh gọi một pipeline “exactly once end-to-end” chỉ vì `state.put` trong Java chạy đồng bộ hoặc vì đã lưu Kafka offset. Bảo đảm còn phụ thuộc sink, transactional boundary, versioning và cách nhận lại dữ liệu.

### Khử giao lại và sai thứ tự là hai phép kiểm riêng

Giả sử nhận:

```text
v2 changeId=c2
v3 changeId=c3
v2 changeId=c2 (gửi lại)
v3 changeId=c3 nhưng payload khác (xung đột)
```

Policy của `LatestOrderStore` trả `STALE` cho v2 sau khi v3 đã được áp dụng; nó **không phân biệt** v2 đến trễ lần đầu và v2 replay lần thứ hai nếu chỉ giữ state mới nhất. Nếu cần thống kê **replay chính xác cho mọi change cũ**, phải giữ dấu `changeId`/log hoặc sử dụng một kho dedup riêng đủ thời hạn. Với v3 cùng revision nhưng payload khác, trả `CONFLICT` ngay vì bản đã lưu vẫn là v3.

**Thứ tự ưu tiên kiểm tra** phụ thuộc yêu cầu: valid schema, identity, revision, content conflict và retention. Không nên biến toàn bộ sự kiện cũ thành “duplicate” trong báo cáo vận hành khi thực tế đó là late arrival chưa từng được xử lý.

## 12. Xử lý phân tán và điều tiết tải

Trong hệ phân tán, những cập nhật của **cùng entity** phải gặp cùng state/version owner hoặc một kho có **compare-and-set/conditional write** nguyên tử. Nếu hai worker áp `v2` và `v3` đồng thời mà chỉ kiểm trong `HashMap` riêng:

```text
Worker A: thấy revision=1, chuẩn bị ghi v2
Worker B: thấy revision=1, chuẩn bị ghi v3
Worker B: ghi v3
Worker A: ghi v2  -> trạng thái bị lùi
```

Một check-then-write không nguyên tử không đủ. Các cách bảo vệ:

- Partition/route theo khóa entity và bảo đảm ownership của keyed state, kèm checkpoint/rescale.
- Conditional update trong DB theo version, ví dụ `UPDATE ... WHERE current_revision < incoming_revision`, đi cùng xử lý trường hợp INSERT/DELETE và conflict.
- Compare-and-set hoặc transaction phù hợp với backend, kiểm kết quả ghi và retry có giới hạn.

**Không có thứ tự toàn cục mặc định** giữa nhiều partition. Khi một thay đổi cần cập nhật nhiều entity/bảng như một transaction, phải dùng cơ chế transaction metadata, commit boundary hoặc reconciliation; việc xếp theo `receivedAt` ở một worker không khôi phục được thứ tự commit liên partition.

### Backpressure và buffer out-of-order

Nếu phải giữ các revision chờ gap, mỗi key có thể tích lũy buffer. Khi nguồn nhanh hơn tốc độ xử lý hoặc upstream thiếu một revision lâu ngày:

| Dấu hiệu | Nguyên nhân có thể | Phản ứng cần thiết |
|---|---|---|
| `pending_versions` tăng liên tục | Gap kéo dài, mất CDC, sink chậm | Re-fetch/replay, timeout và giới hạn state |
| `max_pending_age` lớn | Không thể xác nhận thứ tự | Cảnh báo thiếu tiến độ; đưa key sang reconciliation |
| `hot_key_rate` cao | Một entity có nhiều cập nhật | Phân phối/batch đúng contract, tối ưu state |
| `late_event_rate` tăng | Mạng trễ hoặc watermark không phù hợp | Phân tích độ trễ nguồn/partition, xem late policy |
| `checkpoint_duration` lớn | State/buffer phình | Điều tiết tải, tối ưu backend, không cắt TTL bừa |
| `conflict_count` tăng | Producer cấp lại revision hoặc schema lệch | Cách ly nguồn, đối soát payload và contract |
| `sink_retry_rate` tăng | Ghi kết quả không theo kịp | Idempotent retry, backpressure, giới hạn đồng thời |

Không để `List` chờ vô hạn trong RAM. Cần quota số key, số change và bytes, thời hạn chờ, cách spill/restore nếu cần. Giảm retention hoặc bỏ bản ghi đến trễ để tiết kiệm tài nguyên **là thay đổi ngữ nghĩa**, phải được xác nhận cùng yêu cầu độ đúng.

## 13. Kiểm thử theo thứ tự đến thay vì chỉ kiểm dữ liệu đầu vào

Một bài kiểm thử incremental đúng nên chạy **cùng một tập change qua nhiều thứ tự nhận**, rồi so materialized state và output thuộc cùng hợp đồng. Với full after-image và revision đơn điệu, trạng thái cuối theo mỗi entity phải bằng trạng thái của **revision lớn nhất hợp lệ đã quan sát**, bất kể arrival order.

### Ma trận kiểm thử

| Kịch bản | Thứ tự/điều kiện | Kết quả cần chứng minh |
|---|---|---|
| Đúng thứ tự | v1 → v2 → v3 | Trạng thái hiện hành là v3 |
| Sai thứ tự | v3 → v1 → v2 | Vẫn là v3 nếu payload full after-image |
| Replay đúng payload | v3 → v3 với `receivedAt` mới | `REPLAY`, state/tổng không đổi |
| Conflict cùng revision | v3 amount 2500 → v3 amount 2600 | `CONFLICT`, không ghi đè im lặng |
| DELETE mới hơn | v3 UPSERT → v4 DELETE | Không còn order active, vẫn giữ revision 4 |
| UPSERT cũ sau DELETE | v4 DELETE → v2 UPSERT | `STALE`, không hồi sinh entity |
| UPSERT mới sau DELETE | v4 DELETE → v5 UPSERT | Chỉ áp dụng nếu contract cho phép tái tạo |
| Thiếu revision ở full image | v1 → v3 | Latest state có thể là v3; audit/gap policy rõ |
| Thiếu revision ở delta | v1 → v3, thiếu v2 | Chờ/reconcile, không tùy ý áp patch |
| Đổi group/date | v2 ngày A → v3 ngày B | Trừ old ở A, cộng new ở B |
| Sự kiện đến muộn | Event time trong window cũ, arrival muộn | Theo watermark/allowed lateness, cập nhật hoặc đối soát |
| Sửa hồi tố sau khi chốt | Revision mới sửa báo cáo tháng trước | Đường historical correction hoặc kỳ bù trừ đúng |
| Snapshot/CDC overlap | Change có mặt ở snapshot và log | Không áp tác động nghiệp vụ hai lần |
| Snapshot/CDC gap | Thay đổi giữa snapshot và catch-up | Không bỏ thay đổi đã commit |
| Crash trước/ sau sink | Replay khi restore | Kết quả cuối không nhân tác động do idempotency |
| Multi-worker race | v2 và v3 cùng key xử lý đồng thời | Version guard nguyên tử, không lùi state |
| TTL của tombstone | Replay sau khi marker bị dọn | Không cam kết vượt retention; có fence nếu cần |
| Event ID trùng nguồn | Hai source có cùng entityId/changeId | Namespace khóa đúng, không gộp nhầm |
| Overflow khi bù trừ | Tổng cents quá giới hạn `long` | Bắt lỗi, không cập nhật nửa chừng |

### Kiểm thử trực tiếp với Java 17

Tiếp nối `LatestOrderStore` và các biến ở mục 5.3:

```java
if (d1 != ApplyDecision.APPLIED
        || d2 != ApplyDecision.STALE
        || d3 != ApplyDecision.REPLAY
        || d4 != ApplyDecision.APPLIED
        || d5 != ApplyDecision.STALE
        || beforeDelete != 2500L
        || afterDelete != 0L) {
    throw new AssertionError("Incorrect revision/DELETE handling");
}

LatestOrderStore another = new LatestOrderStore();
// Thứ tự khác nhưng cùng các phiên bản đầy đủ.
another.apply(v2); // APPLIED: 1800
another.apply(v3); // APPLIED: 2500
if (another.currentTotalCents() != 2500L) {
    throw new AssertionError("Latest state depends on arrival order");
}

OrderChange conflict = new OrderChange(
    key, 3L, "change-3-conflict", ChangeKind.UPSERT,
    2600L, base.plusSeconds(240), base.plusSeconds(960)
);
if (another.apply(conflict) != ApplyDecision.CONFLICT
        || another.currentTotalCents() != 2500L) {
    throw new AssertionError("Same revision conflict was hidden");
}
```

**Giới hạn kiểm thử:** ví dụ state trong RAM chưa mô phỏng crash, checkpoint, database transaction, buffered delta, stream window hoặc CDC log. Các tình huống đó cần test tích hợp có thể **đổi thứ tự phát, tạm ngắt mạng, replay từ offset cũ, thay đổi cách chia partition, thay snapshot** và so kết quả với một bản tính lại từ nguồn đã chốt.

## 14. Đối soát, metrics và khả năng tái lập

Không nên chỉ giám sát “đã xử lý N change”. Cần ghi cả số change **có tác động** và số change không làm thay state:

| Metric/trường | Ý nghĩa |
|---|---|
| `incoming_change_attempts` | Tổng lượt nhận, bao gồm gửi lại |
| `applied_revision_count` | Số thay đổi có revision mới thực sự cập nhật state |
| `stale_revision_count` | Revision nhỏ hơn latest state của entity |
| `replay_count` | Cùng change identity/payload được phát lại trong phạm vi được theo dõi |
| `same_revision_conflict_count` | Cùng revision nhưng payload/ID không nhất quán |
| `missing_revision_gaps` | Khoảng trống có ý nghĩa theo contract sequence |
| `max_pending_age` / `pending_bytes` | Mức độ buffer do out-of-order/gap |
| `late_event_count` / `late_rejected_count` | Sự kiện muộn được nhận hoặc từ chối theo cửa sổ |
| `historical_corrections` | Số thay đổi sửa báo cáo/cửa sổ đã phát |
| `tombstone_count` / `tombstone_evictions` | Quy mô và việc thu hồi dấu xóa |
| `cdc_offset_lag` / `snapshot_catchup_lag` | Tiến độ so với nguồn |
| `state_restore_failures` / `sink_retry_count` | Rủi ro khôi phục/replay |
| `reconciliation_mismatch_count` | Sai lệch giữa trạng thái tính tăng dần và bản tính lại |

Một số giá trị nên lưu vào metadata kết quả hoặc run: `sourceSnapshotId`, `sourceLogPosition` (hoặc per-partition offsets), `schemaVersion`, `transformVersion`, `watermark/allowedLatenessPolicy`, timezone và version của state. Không đưa `entityId` hay `changeId` riêng lẻ vào nhãn metric cardinality rất cao; dùng log/tracing theo quyền truy cập thích hợp để điều tra.

### Đối soát với bản tính lại

Một pipeline tăng dần tốt cần có **nguồn sự thật hoặc lịch sử đủ để kiểm chứng**:

1. Chọn một snapshot hoặc mốc log đã chốt.
2. Xây materialized state từ full snapshot và toàn bộ change hợp lệ đến mốc ấy.
3. Tính lại tổng theo grain và hợp đồng thời gian.
4. So với state/aggregate incremental **ở cùng cutoff, filter, schema, đơn vị và phiên bản**.
5. Nếu lệch, phân loại nguyên nhân: missed change, replay, stale overwrite, thiếu tombstone, late correction, join fan-out, timezone hoặc lỗi số học.

Đừng so một báo cáo tính theo thời điểm xử lý hiện tại với bản tính lại ở snapshot cũ rồi kết luận sai. Cả hai phía phải dùng cùng **ranh giới dữ liệu** và cùng chính sách cập nhật lịch sử.

## 15. Checklist trước khi triển khai xử lý thay đổi đến trễ

1. **Thay đổi mang after-image, patch hay delta?** Có thể bỏ revision trung gian mà vẫn có state đúng không?
2. **Khóa entity và khóa change là gì?** Namespace, tenant, nguồn và chính sách tái sử dụng ID đã rõ chưa?
3. **Trường nào biểu diễn thứ tự sửa đổi đáng tin?** Per-key revision, log position hay transaction sequence? Có cam kết đơn điệu/liên tiếp không?
4. **Khi revision nhỏ hơn state hiện tại**, bỏ, ghi metric, audit hay phải tái dựng một kết quả lịch sử?
5. **Khi revision bằng nhau nhưng payload khác**, chính sách conflict đã xác định hay vẫn âm thầm lấy bản cuối?
6. **DELETE có tombstone/version không?** Có thể bị hồi sinh bởi UPSERT cũ sau khi cleanup?
7. **Nếu mất revision trong delta**, buffer và reconciliation giới hạn thế nào? Có thể lấy snapshot mới đáng tin không?
8. **Aggregate có rút đóng góp cũ?** Nếu sửa amount, customerId, eventTime hoặc cửa sổ, các nhóm cũ/mới được cập nhật chính xác chưa?
9. **Event-time window xử lý late arrival thế nào?** Watermark, allowed lateness, update/retraction và báo cáo đã chốt có khớp yêu cầu không?
10. **Snapshot-to-CDC handoff** có bảo đảm không gap và overlap được xử lý idempotent không?
11. **Checkpoint, offset, state và sink** phối hợp ra sao khi crash ở từng bước? Có khóa đầu ra ổn định không?
12. **Trong phân tán**, các change cùng entity có owner state hoặc conditional write nguyên tử không?
13. **Buffer/backpressure** có giới hạn về số change, thời gian chờ, bộ nhớ và thời gian phục hồi không?
14. **Đối soát** có thể tái tính từ một snapshot/changelog theo cùng cutoff và version không?

**Kết luận:** xử lý dữ liệu thay đổi đến trễ hoặc sai thứ tự không đơn thuần là “sắp xếp lại danh sách”. Cần xác định **định danh thay đổi, thứ tự nguồn, dạng payload và ngữ nghĩa của đầu ra**. Với full after-image, revision guard và tombstone giúp trạng thái mới nhất không bị ghi lùi; với delta/patch, phải bảo toàn thứ tự và phát hiện thay đổi thiếu; với báo cáo theo event-time, cần cập nhật/bù trừ cửa sổ quá khứ theo watermark và chính sách late data. Khi kết hợp versioning, idempotency, checkpoint, bounded state và đối soát cùng snapshot, pipeline DATA_PROCESSING mới có thể tăng dần hiệu quả mà không đánh đổi tính đúng đắn.
