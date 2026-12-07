# Vòng đời, giới hạn dung lượng và thời hạn giữ trạng thái

Trong một pipeline dataflow, node có trạng thái phải giữ thông tin qua nhiều lần nhận dữ liệu. Ví dụ, node tổng hợp lưu tổng tiền theo tài khoản; node dedup lưu event ID đã xử lý; node join giữ bản ghi đang chờ đối tác; node window lưu aggregate cho từng khoảng thời gian.

Nếu state không được quản lý theo vòng đời, số key và lượng dữ liệu có thể tăng mãi. Hệ thống dần tiêu thụ hết bộ nhớ, checkpoint lâu hơn, phục hồi chậm và có thể gặp lỗi khi scale hoặc restart. Ngược lại, xóa state quá sớm có thể làm mất thông tin cần thiết để xử lý event đến muộn, retry hoặc tiếp tục một phép tính.

**Vòng đời state** xác định khi nào state được tạo, đọc, cập nhật, chốt, hết hạn, dọn khỏi storage và khôi phục. **Giới hạn dung lượng** xác định hệ thống có thể giữ tối đa bao nhiêu state. **Thời hạn giữ (retention/TTL)** xác định state còn có hiệu lực trong bao lâu theo một mốc thời gian được định nghĩa.

Ba khái niệm này cần được thiết kế cùng nhau. TTL không tự giới hạn mọi tài nguyên; capacity không tự cho biết state nào an toàn để xóa; cleanup vật lý có thể diễn ra muộn hơn thời điểm state hết hiệu lực.

Bài học thuộc chương **Trạng thái và phản hồi** của module **DATAFLOW_PROGRAMMING**. Trọng tâm là thiết kế vòng đời state cho node stateful, phân biệt các loại TTL, ước lượng dung lượng, chọn chính sách khi đầy và bảo đảm state được checkpoint, phục hồi và di chuyển đúng.

## 1. Vì sao state cần vòng đời?

Xét node tính tổng số đơn theo từng tài khoản. Mỗi event mới cập nhật một entry:

~~~text
state[accountId] = {
    orderCount,
    totalAmount,
    lastUpdated
}
~~~

Nếu hệ thống nhận một account ID mới mỗi giây và không bao giờ xóa state, số entry tăng theo thời gian. Ngay cả khi mỗi entry nhỏ, hàng triệu hoặc hàng trăm triệu key có thể tiêu thụ nhiều bộ nhớ.

Một số state có vòng đời tự nhiên:

- State của window 10:00–10:05 có thể được chốt sau watermark và allowed lateness.
- State của session có thể hết hạn sau một khoảng không hoạt động.
- State dedup có thể được giữ đến hết thời hạn retry/replay.
- State tạm của một request có thể xóa ngay sau khi hoàn tất.
- State số dư tài khoản có thể cần tồn tại lâu dài theo yêu cầu nghiệp vụ.

~~~mermaid
flowchart LR
    C["Create"] --> U["Update / Read"]
    U --> F["Finalize"]
    F --> E["Expire"]
    E --> D["Cleanup"]
    D --> R["Restore from valid snapshot"]
~~~

Không phải state nào cũng đi qua đủ các bước theo cùng thứ tự. Ví dụ, state session có thể bị xóa khi timeout mà không tạo kết quả final; state aggregate có thể được snapshot trước khi dọn; state tài khoản có thể không có TTL tự động.

## 2. Các giai đoạn trong vòng đời state

Một stateful operator thường có các giai đoạn sau:

| Giai đoạn | Ý nghĩa | Việc cần xác định |
|---|---|---|
| **Create** | Tạo state lần đầu cho key/window/session | Giá trị khởi tạo, schema và owner |
| **Read** | Đọc state để tính output | Quy tắc consistency và quyền truy cập |
| **Update** | Thay đổi state sau input hoặc timer | Atomicity, ordering và version |
| **Finalize** | Chốt kết quả của một phạm vi | Điều kiện hoàn tất, ví dụ watermark |
| **Expire** | State không còn hợp lệ theo hợp đồng | Mốc thời gian và chính sách late event |
| **Cleanup** | Giải phóng dung lượng vật lý | Xóa ngay, lazy cleanup hay compaction |
| **Snapshot/checkpoint** | Lưu state để khôi phục | Tính nhất quán với input progress |
| **Restore/migrate** | Khôi phục hoặc chuyển state sang owner mới | Schema, version, partition và timer |

Cần phân biệt **expire** và **cleanup**:

- *Expire* là thời điểm state không còn được phép sử dụng theo ngữ nghĩa.
- *Cleanup* là lúc hệ thống thực sự giải phóng dung lượng lưu trữ.

Một entry có thể đã hết hạn về logic nhưng vẫn còn trong file hoặc bảng cho đến đợt compaction tiếp theo. Ngược lại, nếu cleanup xóa entry trước khi hết hạn, hệ thống có thể mất dữ liệu cần cho correctness.

Ví dụ: dedup key hết hạn sau 24 giờ. Khi đủ 24 giờ, consumer không còn coi key đó là bằng chứng chống retry theo hợp đồng. Việc xóa row khỏi storage có thể diễn ra sau đó; nhưng thao tác đọc phải biết entry đã hết hiệu lực và không được dùng nó như state còn sống.

## 3. Chọn đúng phạm vi state trước khi đặt TTL

TTL chỉ có ý nghĩa khi biết state thuộc phạm vi nào.

| Scope | Ví dụ | Điều kiện kết thúc thường gặp |
|---|---|---|
| **Theo request** | Dữ liệu tạm trong một lần xử lý | Request hoàn tất hoặc timeout |
| **Theo key** | Tổng theo accountId, dedup theo eventId | Key không hoạt động đủ lâu hoặc hết retention |
| **Theo key + window** | Tổng doanh thu theo cửa hàng trong 5 phút | Window final và hết allowed lateness |
| **Theo session** | Trạng thái phiên người dùng | Session timeout hoặc sự kiện kết thúc |
| **Theo partition** | State cục bộ của một shard | Partition bị xóa hoặc chuyển owner |
| **Toàn operator** | Thống kê chung của một node | Theo vòng đời operator hoặc chính sách nghiệp vụ |

Nếu state được chia theo key, cần quy định key có duy nhất trong toàn hệ thống hay chỉ trong tenant/source. Nếu key chỉ duy nhất trong tenant, khóa state có thể phải là (tenantId, key). Nếu không, hai tenant có cùng ID có thể ghi đè state của nhau.

State theo partition còn phụ thuộc ownership. Khi partition chuyển sang worker khác, state phải được chuyển hoặc khôi phục từ backend trước khi worker mới nhận input tương ứng.

## 4. Phân biệt các loại TTL và retention

Không có một loại TTL phù hợp cho mọi state. Cần ghi rõ TTL được tính từ mốc nào và sự kiện nào làm mới thời hạn.

### 4.1. TTL theo thời gian không hoạt động (idle/inactivity TTL)

Entry hết hạn nếu không được cập nhật trong một khoảng thời gian.

~~~text
expired when:
  now - lastUpdated >= idleTTL
~~~

Ví dụ session được giữ trong 30 phút sau lần hoạt động cuối. Mỗi event hợp lệ cập nhật lastUpdated, làm thời hạn inactivity được tính lại.

Cần xác định thao tác đọc có làm mới TTL hay chỉ thao tác ghi mới làm mới. Nếu một dashboard liên tục đọc state, refresh-on-read có thể khiến entry không bao giờ hết hạn dù không còn event nghiệp vụ.

### 4.2. TTL tuyệt đối kể từ lúc tạo

Entry hết hạn sau một khoảng cố định tính từ thời điểm tạo, bất kể nó có được cập nhật hay đọc hay không.

~~~text
expired when:
  now - createdAt >= absoluteTTL
~~~

Loại này phù hợp với token tạm, kết quả trung gian hoặc metadata có vòng đời cố định. Nếu entry được cập nhật thường xuyên nhưng vẫn phải hết hạn theo thời điểm tạo, không được vô tình reset TTL sau mỗi lần ghi.

### 4.3. Retention theo event time

Với stream processing, state có thể được giữ theo thời gian sự kiện. Ví dụ window 10:00–10:05 được giữ đến khi watermark vượt qua window end cộng allowed lateness.

~~~text
state can be finalized when:
  watermark >= windowEnd + allowedLateness
~~~

Watermark là tín hiệu tiến độ event time của engine, không phải bằng chứng tuyệt đối rằng không còn event cũ hơn. Nếu event đến sau khi state đã final và cleanup, cần chính sách rõ: drop, side output, correction hoặc chạy reconciliation.

### 4.4. Retention theo thời hạn nghiệp vụ

Một số state phải được giữ theo quy định hoặc hợp đồng nghiệp vụ, không phụ thuộc lần truy cập cuối. Ví dụ idempotency key phải còn hiệu lực trong toàn bộ thời gian client có thể retry; dữ liệu đối soát cần tồn tại theo kỳ lưu trữ.

Retention nghiệp vụ thường cần timestamp/expiry được lưu bền vững và chính sách xóa có kiểm soát. Không nên thay bằng cache TTL ngắn.

### 4.5. So sánh

| Loại | Mốc bắt đầu | Có được làm mới? | Ví dụ |
|---|---|---|---|
| Idle TTL | Lần cập nhật/hoạt động cuối | Theo quy tắc refresh | Session không hoạt động |
| Absolute TTL | Thời điểm tạo | Thường không | Token tạm |
| Event-time retention | Event time/window boundary | Theo watermark và lateness | Window aggregate |
| Business retention | Mốc nghiệp vụ đã quy định | Theo quy tắc nghiệp vụ | Idempotency, đối soát |

Đừng chỉ ghi “TTL = 24 giờ” trong tài liệu thiết kế. Hãy ghi rõ 24 giờ tính từ lúc tạo, lần ghi cuối, lần truy cập cuối, event time hay mốc nghiệp vụ nào.

## 5. Clock và đơn vị thời gian

Với TTL đo khoảng thời gian trong cùng một process, **System.nanoTime()** phù hợp hơn đồng hồ lịch vì nó dùng để đo elapsed time và không bị điều chỉnh theo giờ hệ thống. Không dùng nanoTime làm timestamp để lưu bền vững hoặc trao đổi giữa các máy.

Với expiry được lưu vào database hoặc cần so sánh giữa nhiều process, thường lưu một timestamp tuyệt đối theo UTC (ví dụ epoch milliseconds hoặc timestamp có timezone). Khi đó cần xét clock skew giữa các máy và cách xử lý khi đồng hồ bị điều chỉnh.

Với event-time window, sử dụng event timestamp và watermark của engine. Không thay watermark bằng **System.currentTimeMillis()** vì processing time và event time có ngữ nghĩa khác nhau.

Luôn ghi rõ đơn vị: giây, mili giây hay nano giây. Một giá trị 30000 có thể là 30 giây nếu tính mili giây hoặc chỉ 30 micro giây nếu tính nano giây.

## 6. Giới hạn dung lượng state theo nhiều chiều

Chỉ giới hạn số key có thể chưa đủ. Một key có thể chứa một collection lớn, nhiều window hoặc payload phức tạp.

| Giới hạn | Bảo vệ điều gì? | Ví dụ |
|---|---|---|
| **Max keys/entries** | Cardinality | Tối đa 1 triệu account key |
| **Max bytes** | Tổng dung lượng state | Không quá 2 GiB state/partition |
| **Max value size** | Entry đơn lẻ | Một join key không giữ quá 1 MiB |
| **Max windows per key** | State thời gian | Mỗi account tối đa 20 window mở |
| **Max active sessions** | Số phiên hoạt động | Tối đa 50.000 session |
| **Max timers** | Công việc hẹn giờ | Giới hạn timer đang đăng ký |
| **Max pending updates** | Hàng đợi thay đổi state | Tối đa 10.000 update chờ |
| **Checkpoint budget** | Chi phí snapshot | Kích thước và thời gian checkpoint tối đa |

Cần tính ngân sách ở cấp **node, partition và toàn operator**. Nếu mỗi worker được phép giữ 1 GiB và có 20 worker, tổng state có thể lên tới 20 GiB chưa tính checkpoint và bản sao phục hồi.

### 6.1. Ước lượng số entry

Giả sử một pipeline tạo 1.500 key mới mỗi giây và giữ mỗi key trong 10 phút:

~~~text
activeKeys ≈ 1.500 × 600 = 900.000 keys
~~~

Nếu mỗi entry có chi phí trung bình 160 byte:

~~~text
stateBytes ≈ 900.000 × 160
           = 144.000.000 bytes
           ≈ 137,3 MiB
~~~

Đây chỉ là ước lượng. Trong JVM, object header, HashMap table, reference, alignment và allocator có thể làm footprint thực tế lớn hơn. State backend dạng serialized cũng có index, key encoding, metadata và write amplification. Hãy đo bằng dữ liệu đại diện và sử dụng P95/P99 kích thước entry nếu payload biến động.

## 7. Capacity pressure không đồng nghĩa state đã hết hạn

Đây là một quyết định quan trọng về correctness.

Giả sử state dedup của một event phải được giữ trong 48 giờ vì producer có thể retry trong khoảng đó. Sau 12 giờ, bộ nhớ đầy. Xóa entry cũ nhất để nhường chỗ sẽ làm một retry hợp lệ trong 36 giờ tiếp theo bị coi là event mới. Side effect có thể xảy ra lần nữa.

Do đó:

- **Expired state:** đã hết hiệu lực theo hợp đồng; có thể được dọn.
- **Live state:** vẫn cần cho correctness; không tự động xóa chỉ vì capacity đầy.
- **Cache state:** có thể tái tạo và được phép eviction nếu hợp đồng chấp nhận cache miss.
- **Approximate state:** có thể mất độ chính xác theo chính sách được công bố.
- **Durable business state:** cần giữ theo retention nghiệp vụ và quy trình xóa có kiểm soát.

Khi capacity đạt ngưỡng mà state vẫn còn hiệu lực, cân nhắc theo thứ tự phù hợp với hệ thống:

1. Dọn state đã hết hạn.
2. Nén hoặc compact representation nếu không đổi ngữ nghĩa.
3. Spill state sang storage bền vững.
4. Thêm partition/worker nếu state có thể phân phối.
5. Backpressure hoặc giảm tốc nguồn.
6. Reject/admission control khi không còn capacity an toàn.
7. Chỉ eviction state còn hiệu lực nếu nghiệp vụ cho phép và có chính sách phục hồi rõ.

Không dùng LRU như cơ chế xóa mặc định cho state correctness-critical. LRU dựa trên lần truy cập gần nhất, không biết event còn có thể replay hay không.

## 8. Cleanup: lazy, eager và compaction

State hết hạn về logic có thể được dọn theo nhiều cách:

- **Lazy cleanup:** kiểm tra expiry khi đọc/ghi key; nếu đã hết hạn thì xóa ngay lúc truy cập.
- **Periodic cleanup:** chạy tác vụ nền quét các entry đến hạn.
- **Timer-based cleanup:** đăng ký timer cho từng key/window/session.
- **Backend TTL/compaction:** storage đánh dấu entry hết hạn và thu hồi dung lượng trong đợt compaction.
- **Partition cleanup:** xóa toàn bộ state khi partition hoặc phạm vi dữ liệu kết thúc.

Mỗi cách có đánh đổi:

| Cách dọn | Ưu điểm | Hạn chế |
|---|---|---|
| Lazy | Ít công việc nền | Entry không được truy cập lại có thể chiếm chỗ lâu |
| Periodic scan | Dễ hiểu, có thể dọn hàng loạt | Quét lớn gây spike CPU/I/O |
| Timer | Dọn gần thời điểm hết hạn | Quá nhiều timer cũng tiêu thụ state và scheduler |
| Compaction | Phù hợp backend log-structured | Dung lượng vật lý có thể chỉ giảm sau một thời gian |
| Partition cleanup | Xóa cả phạm vi nhanh | Chỉ an toàn khi toàn bộ partition thực sự kết thúc |

Một thiết kế thường kết hợp nhiều cách: kiểm tra expiry khi đọc để bảo đảm ngữ nghĩa, periodic cleanup để giải phóng entry không còn truy cập, và compaction của backend để thu hồi byte vật lý.

Cần tránh một tác vụ cleanup quét toàn bộ state cùng lúc trong giờ cao điểm. Có thể chia batch, giới hạn thời gian chạy hoặc phân tán theo partition.

## 9. State backend: RAM, local disk hay kho dùng chung?

| Backend | Đặc điểm | Phù hợp khi |
|---|---|---|
| **In-memory** | Độ trễ thấp, đơn giản, mất state khi process restart nếu không snapshot | State tạm, có thể tái tạo hoặc demo |
| **Embedded/local disk** | State gần worker, có thể hỗ trợ snapshot/compaction | State lớn, cần truy cập nhanh theo partition |
| **Remote key-value/database** | Chia sẻ giữa instance, có thể bền vững | Nhiều worker cần cùng state hoặc cần durability |
| **Append-only log + materialized state** | Có lịch sử thay đổi và khả năng replay | Event sourcing, audit và phục hồi |

Không có backend tốt nhất cho mọi trường hợp. Hãy xét latency, throughput, consistency, durability, chi phí checkpoint, khả năng backup/restore, migration và operational complexity.

Nếu state được lưu trong RAM nhưng cần sống qua restart, phải có checkpoint/snapshot hoặc cơ chế tái tạo đáng tin cậy từ nguồn. Nếu state ở remote store, cần giới hạn request, connection pool và xử lý lỗi mạng; việc dùng store chung không tự giải quyết race condition.

## 10. Checkpoint, restore và retention phải nhất quán

Checkpoint lưu state tại một ranh giới tiến độ xử lý. Khi phục hồi, state phải khớp với offset/sequence của input tương ứng.

~~~mermaid
flowchart LR
    I["Input offset k"] --> P["Stateful operator"]
    P --> S["State version k"]
    P --> O["Output / sink"]
    S --> C["Checkpoint"]
    I --> C
    C --> R["Restore state + offset"]
    R --> N["Continue from next input"]
~~~

Nếu checkpoint giữ state đã áp dụng event E nhưng offset lại cho phép đọc lại E, event có thể được cộng hai lần. Nếu offset tiến xa hơn state, event có thể bị bỏ sót.

TTL cũng cần quy tắc khi restore:

- Nếu lưu **absolute expiry timestamp**, entry có thể đã hết hạn trong thời gian job dừng; restore phải kiểm tra expiry theo clock được chọn.
- Nếu lưu **remaining TTL**, cần xác định thời gian downtime có được tính vào TTL không.
- Với **event-time state**, cần khôi phục watermark và timer tương ứng.
- Với **business retention**, không nên reset thời hạn chỉ vì job restart.
- Với **idle TTL**, cần xác định downtime có được tính là thời gian không hoạt động hay không.

Checkpoint có thể tạm thời làm tăng dung lượng vì snapshot và state đang hoạt động cùng tồn tại. Cần tính checkpoint storage, incremental snapshot và compaction vào ngân sách.

## 11. State migration khi scale out/in

Khi partition được chuyển sang worker khác, state và metadata liên quan phải đi cùng nhau.

Một quy trình an toàn thường gồm:

1. Xác định partition/key range cần di chuyển.
2. Ngừng giao input mới cho owner cũ hoặc thiết lập ranh giới handoff.
3. Chụp state nhất quán với offset/sequence.
4. Chuyển state, timer, watermark và metadata TTL cần thiết.
5. Khôi phục tại owner mới và kiểm tra schema/version.
6. Chuyển ownership và tiếp tục nhận input.
7. Giám sát duplicate, late event, lag và thời gian phục hồi.

Không chỉ chuyển giá trị aggregate. Một window state có thể còn timer, trigger, watermark và allowed-lateness metadata. Một dedup store có thể cần expiry timestamp. Nếu thiếu các metadata này, state được khôi phục có thể sống quá lâu hoặc bị dọn quá sớm.

## 12. Schema evolution và state compatibility

State được lưu lâu có thể tồn tại qua nhiều lần deploy. Khi cấu trúc state thay đổi, phiên bản code mới cần đọc được state cũ hoặc có bước migration.

Ví dụ state cũ:

~~~json
{
  "accountId": "AC-7",
  "totalMinor": 125000
}
~~~

State mới bổ sung số lượng giao dịch:

~~~json
{
  "accountId": "AC-7",
  "totalMinor": 125000,
  "transactionCount": 3
}
~~~

Cần định nghĩa default/migration cho field mới, cách xử lý field bị xóa/đổi kiểu và khả năng rollback. Với state store lớn, migration toàn bộ cùng lúc có thể tạo spike I/O và kéo dài downtime; có thể cần lazy migration theo key hoặc chạy job chuyển đổi theo partition.

Mỗi snapshot/state record nên có schema version hoặc metadata tương đương để biết cách giải mã. Không tái sử dụng một field number hoặc đổi ý nghĩa field cũ mà không có kế hoạch tương thích.

## 13. Ví dụ Java 17: keyed state có idle TTL và giới hạn số key

Ví dụ dưới đây minh họa một state store trong một JVM:

- State được tạo khi key xuất hiện lần đầu.
- Mỗi lần cập nhật sẽ làm mới idle TTL.
- Entry hết hạn được dọn trước khi thêm key mới.
- Nếu vẫn đầy vì các entry còn hiệu lực, thao tác thêm key mới bị từ chối.
- Không âm thầm eviction state còn hiệu lực.

~~~java
import java.time.Duration;
import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;
import java.util.OptionalLong;

public class BoundedStateStoreDemo {
    record Entry(long totalMinor, long lastUpdatedNanos) {}

    static final class CapacityExceededException
            extends RuntimeException {
        CapacityExceededException(String message) {
            super(message);
        }
    }

    static final class KeyedStateStore {
        private final Map<String, Entry> states = new HashMap<>();
        private final long idleTtlNanos;
        private final int maxKeys;

        KeyedStateStore(Duration idleTtl, int maxKeys) {
            if (idleTtl.isZero() || idleTtl.isNegative() || maxKeys <= 0) {
                throw new IllegalArgumentException("TTL/capacity không hợp lệ");
            }
            this.idleTtlNanos = idleTtl.toNanos();
            this.maxKeys = maxKeys;
        }

        // Mỗi lần cập nhật thành công sẽ làm mới idle TTL.
        synchronized long add(
                String key, long amountMinor, long nowNanos) {
            if (key == null || key.isBlank() || amountMinor <= 0) {
                throw new IllegalArgumentException("Input không hợp lệ");
            }

            expireIdleEntries(nowNanos);

            Entry previous = states.get(key);
            if (previous == null && states.size() >= maxKeys) {
                throw new CapacityExceededException(
                        "State store đã đầy; không xóa key còn hiệu lực");
            }

            long oldTotal = previous == null ? 0 : previous.totalMinor();
            long newTotal = Math.addExact(oldTotal, amountMinor);
            states.put(key, new Entry(newTotal, nowNanos));
            return newTotal;
        }

        synchronized OptionalLong get(String key, long nowNanos) {
            Entry entry = states.get(key);
            if (entry == null) {
                return OptionalLong.empty();
            }

            if (isExpired(entry, nowNanos)) {
                states.remove(key);
                return OptionalLong.empty();
            }

            // Đọc không làm mới TTL trong ví dụ này.
            return OptionalLong.of(entry.totalMinor());
        }

        synchronized int cleanup(long nowNanos) {
            return expireIdleEntries(nowNanos);
        }

        private int expireIdleEntries(long nowNanos) {
            int removed = 0;
            Iterator<Map.Entry<String, Entry>> iterator =
                    states.entrySet().iterator();

            while (iterator.hasNext()) {
                Entry entry = iterator.next().getValue();
                if (isExpired(entry, nowNanos)) {
                    iterator.remove();
                    removed++;
                }
            }
            return removed;
        }

        private boolean isExpired(Entry entry, long nowNanos) {
            // Phù hợp đo elapsed time trong cùng process.
            return nowNanos - entry.lastUpdatedNanos() >= idleTtlNanos;
        }

        synchronized int size() {
            return states.size();
        }
    }

    public static void main(String[] args) {
        long second = 1_000_000_000L;
        KeyedStateStore store =
                new KeyedStateStore(Duration.ofSeconds(10), 2);

        System.out.println(store.add("AC-1", 100_000, 0));
        System.out.println(store.add("AC-2", 50_000, second));

        try {
            store.add("AC-3", 20_000, 2 * second);
        } catch (CapacityExceededException ex) {
            System.out.println("Rejected: " + ex.getMessage());
        }

        // Sau 11 giây, AC-1 và AC-2 đều đã idle đủ TTL.
        System.out.println("Expired entries: "
                + store.cleanup(11 * second));

        System.out.println(store.add("AC-3", 20_000, 11 * second));
        System.out.println("Active keys: " + store.size());
        System.out.println("AC-3 total: "
                + store.get("AC-3", 12 * second).orElseThrow());
    }
}
~~~

Lưu thành **BoundedStateStoreDemo.java**, sau đó chạy **javac BoundedStateStoreDemo.java** và **java BoundedStateStoreDemo** (Java 17 trở lên). Kết quả mẫu:

~~~text
100000
50000
Rejected: State store đã đầy; không xóa key còn hiệu lực
Expired entries: 2
20000
Active keys: 1
AC-3 total: 20000
~~~

**Điều ví dụ minh họa:**

- Store có tối đa hai key.
- TTL là 10 giây tính từ lần cập nhật cuối.
- Khi thêm AC-3 lúc giây thứ 2, AC-1 và AC-2 vẫn còn hiệu lực nên thao tác bị từ chối.
- Khi cleanup ở giây thứ 11, cả hai key đã hết idle TTL và được xóa.
- AC-3 sau đó được tạo thành công.

**Giới hạn:** đây là state store trong bộ nhớ của một JVM, không có checkpoint, persistence, phân tán, timer backend hay event-time watermark. **System.nanoTime()** chỉ phù hợp đo thời gian trôi qua trong cùng process; không lưu giá trị này vào snapshot để so sánh sau restart. Hệ thống thật cần lưu expiry timestamp theo một quy ước bền vững, hoặc khôi phục lại TTL theo chính sách đã công bố. Ví dụ dùng quét toàn bộ map khi cleanup nên có chi phí O(n), chỉ phù hợp minh họa hoặc state nhỏ.

## 14. Quan sát state và cảnh báo capacity

Các chỉ số cần theo dõi theo operator và partition:

| Metric | Ý nghĩa | Cảnh báo khi |
|---|---|---|
| Active keys/entries | Số entry đang có hiệu lực | Tăng liên tục hoặc vượt ngân sách |
| State bytes | Dung lượng logic/physical | Tiến gần quota |
| Entry size P95/P99 | Phân bố kích thước entry | Một số key phình bất thường |
| Oldest state age | Tuổi state cũ nhất | Vượt retention dự kiến |
| Expired entries | Số entry hết hạn | Tăng đột biến hoặc cleanup tụt |
| Cleanup lag | Khoảng cách expire → cleanup | Dung lượng vật lý không giảm |
| Eviction/rejection count | State bị loại hoặc update bị từ chối | Tăng ngoài dự kiến |
| Checkpoint bytes/duration | Chi phí snapshot | Tăng theo thời gian |
| Restore duration | Thời gian khôi phục | Vượt recovery objective |
| Migration bytes/time | Chi phí chuyển partition | Rebalance kéo dài |
| Late-event count | Event đến sau watermark/finality | Tăng bất thường |
| State update failures | Lỗi khi cập nhật state | Có thể làm sai tiến độ |

Nên cảnh báo theo cả **tỷ lệ sử dụng** và **xu hướng tăng**. State tăng đều có thể dự báo sớm vấn đề trước khi đạt 100% capacity. Với backend log-structured, theo dõi cả dung lượng logic và dung lượng đĩa thực tế; xóa tombstone chưa chắc giải phóng byte ngay trước compaction.

## 15. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Ghi “TTL 24 giờ” nhưng không nói mốc tính | Producer và consumer hiểu khác nhau | Chỉ rõ create time, last write, event time hay business time |
| Dùng idle TTL cho state cần giữ theo nghiệp vụ | Key ít hoạt động bị xóa dù còn cần | Retention theo hợp đồng nghiệp vụ |
| Dùng processing-time TTL cho event-time window | Dọn state trước khi late event hợp lệ đến | Watermark + allowed lateness |
| Xóa LRU khi state store đầy | Retry/replay có thể áp dụng side effect lần nữa | Giữ live state; spill, backpressure hoặc reject |
| Chỉ giới hạn số key | Một key chứa collection rất lớn | Giới hạn bytes/value size/windows per key |
| Chỉ expire logic, không cleanup | Storage vật lý tiếp tục phình | Lazy/periodic cleanup và compaction |
| Cleanup toàn bộ state trong một lượt lớn | Spike CPU/I/O và latency | Cleanup theo batch/partition |
| Refresh TTL khi đọc ngoài ý muốn | Entry không bao giờ hết hạn | Định nghĩa refresh-on-read hay write-only |
| Restore state nhưng reset TTL | State sống lâu hơn retention | Lưu expiry hoặc downtime policy |
| Chuyển state mà bỏ timer/watermark | Window/session hoạt động sai sau migration | Chuyển đầy đủ metadata và progress |
| Checkpoint state không khớp offset | Mất hoặc xử lý lặp input | Snapshot nhất quán state + input progress |
| Evict state còn hiệu lực khi capacity đầy | Kết quả nghiệp vụ sai | Capacity failure policy rõ ràng |

## 16. Quy trình thiết kế vòng đời và dung lượng state

Trước khi triển khai một stateful node, hãy xác định:

1. **State scope:** toàn operator, key, partition, window hay session?
2. **State schema:** lưu trường nào, kiểu dữ liệu, version và default ra sao?
3. **Lifecycle:** khi nào create, update, finalize, expire và cleanup?
4. **TTL semantics:** idle, absolute, event-time hay business retention? Đọc có refresh không?
5. **Late/replay horizon:** nguồn có thể phát lại hoặc gửi muộn trong bao lâu?
6. **Capacity:** max keys, bytes, value size, timers, windows và checkpoint budget?
7. **Capacity pressure:** dọn expired, spill, backpressure, reject hay eviction được phép?
8. **Backend:** RAM, local disk hay remote store? Durability và consistency ra sao?
9. **Recovery:** state, offset, watermark, timer và TTL được khôi phục thế nào?
10. **Migration:** partition ownership và state được bàn giao ra sao?
11. **Observability:** metric nào báo trước state growth, cleanup lag và restore chậm?
12. **Testing:** thử state lớn, key nóng, clock/late event, crash, replay, expiry và capacity full.

Một hợp đồng state tốt phải cho biết không chỉ state chứa gì, mà còn **ai sở hữu, sống bao lâu, lớn tối đa bao nhiêu và chuyện gì xảy ra khi không còn chỗ**.

## 17. Bài tập vận dụng

Một pipeline xử lý sự kiện thanh toán có các yêu cầu:

- Dedup state theo (tenantId, eventId).
- Producer có thể retry trong tối đa 48 giờ.
- Mỗi tenant có thể phát 2.000 event mới mỗi phút.
- Mỗi entry chiếm trung bình 180 byte theo ước lượng ban đầu.
- Hệ thống chạy 4 worker, state được chia theo tenant.
- Bộ nhớ state được cấp tối đa 512 MiB cho toàn operator.

**Câu hỏi:**

1. Vì sao TTL 6 giờ không đáp ứng yêu cầu retry 48 giờ?
2. Nếu giữ 2.000 key/phút trong 48 giờ cho một tenant, số key tối đa theo giả định tốc độ không đổi là bao nhiêu?
3. State payload ước lượng cho số key đó là bao nhiêu byte/MiB, chưa tính overhead?
4. Có nên xóa entry cũ nhất khi đạt 512 MiB không?
5. Nếu cleanup chỉ chạy mỗi 10 phút, điều gì có thể xảy ra với dung lượng vật lý?
6. Khi scale từ 4 lên 8 worker, cần chuyển những metadata nào cùng dedup key?
7. Nếu checkpoint được restore sau 12 giờ downtime, TTL nên được tính thế nào?

**Đáp án gợi ý:**

1. Retry hợp lệ có thể đến sau 6 giờ nhưng trước 48 giờ; key đã bị xóa sẽ không còn ngăn được xử lý lặp.
2. 2.000 × 60 × 48 = 5.760.000 key cho một tenant, theo giả định tốc độ liên tục.
3. 5.760.000 × 180 = 1.036.800.000 byte, khoảng 988,8 MiB, chưa tính overhead. Riêng một tenant đã vượt ngân sách 512 MiB theo giả định này; cần đánh giá lại rate, retention, representation, quota hoặc backend.
4. Không nếu entry vẫn còn trong retry horizon và cần cho correctness. Nên spill, tăng/partition capacity, backpressure hoặc reject theo chính sách.
5. Entry đã hết hạn có thể vẫn chiếm dung lượng vật lý cho tới lượt cleanup; cleanup lag có thể làm state backend đầy dù số entry còn hiệu lực đã giảm.
6. Dedup key/value, expiry metadata, partition ownership, checkpoint/offset progress và schema version; nếu có timer thì phải chuyển timer tương ứng.
7. Phải theo chính sách đã công bố: absolute expiry có thể hết hạn trong downtime; idle TTL có thể hoặc không tính downtime; event-time retention cần khôi phục watermark. Không reset TTL tùy tiện khi restart.

### Ghi nhớ

**State cần vòng đời rõ, capacity nhiều chiều và retention đúng theo ngữ nghĩa.** Phân biệt idle TTL, absolute TTL, event-time retention và thời hạn nghiệp vụ; phân biệt state đã expire với state chỉ đang gây áp lực bộ nhớ. Chỉ dọn state khi hợp đồng cho phép, giới hạn cả key lẫn byte, và phối hợp cleanup với checkpoint, restore và migration. Khi capacity đầy mà state còn hiệu lực, backpressure, spill hoặc reject an toàn hơn việc âm thầm xóa dữ liệu cần cho correctness.
