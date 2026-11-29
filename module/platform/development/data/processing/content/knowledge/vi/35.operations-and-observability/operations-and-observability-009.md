# Điều chỉnh quy mô mà không làm mất tiến độ hoặc trùng kết quả

## 1. Khi thay đổi quy mô, điều gì phải giữ nguyên?

Trong chương **Quan sát và vận hành** của module **DATA_PROCESSING**, một pipeline có thể đọc dữ liệu, chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API. Để xử lý khối lượng tăng, hệ thống thường phải tăng/giảm số worker, thay đổi mức đồng thời, di chuyển partition hoặc phân phối lại trạng thái giữa các máy.

Mục tiêu không chỉ là tăng throughput. Sau một lần **scale-out** (tăng tài nguyên) hoặc **scale-in** (giảm tài nguyên), người vận hành cần chứng minh được:

1. Mọi đơn vị đầu vào đã tiếp nhận đều có đường đi tiếp: đã hoàn tất, được lưu cách ly/loại bỏ theo chính sách, hoặc còn tồn tại trong trạng thái có thể khôi phục.
2. Không có khoảng trống tiến độ bị che giấu bởi offset/checkpoint tăng quá sớm.
3. Một sự kiện được giao lại không tạo **kết quả nghiệp vụ hoặc tác dụng phụ trùng** ngoài hợp đồng.
4. Worker cũ không thể ghi đè trạng thái của worker mới sau khi quyền sở hữu partition đã chuyển.
5. Trạng thái tổng hợp, cửa sổ thời gian, khóa nhóm và dữ liệu tham chiếu được phục hồi nhất quán.
6. Hệ thống có metric, log/audit và thủ tục kiểm chứng để phân biệt backlog tạm thời với mất dữ liệu thật.

Vì vậy, **“không mất tiến độ”** nghĩa là biết chắc phải tiếp tục từ đâu và những công việc nào đã kết thúc; **“không trùng kết quả”** nghĩa là cùng một đơn vị nghiệp vụ không bị công bố/tính toán hai lần do retry, rebalance hoặc chuyển worker. Hai yêu cầu có liên quan nhưng không đồng nhất.

Một pipeline chỉ có một JVM vẫn có thể gặp những lỗi này khi đổi kích thước thread pool hoặc chuyển việc sang `CompletableFuture`; trong xử lý phân tán, rủi ro tăng do có nhiều worker, bộ nhớ riêng và lỗi mạng.

## 2. Phân biệt đầu vào, lần thử, kết quả và tiến độ

Trước khi thiết kế scale, xác định các **đơn vị đếm**:

| Khái niệm | Ví dụ | Điều quan trọng |
| --- | --- | --- |
| Đơn vị đầu vào logic | `source=orders, partition=2, offset=104` | Khóa ổn định để phát hiện replay và đối soát |
| Lần thực thi (*attempt*) | Worker W1 thử lần 1, W2 thử lần 2 | Một đầu vào có thể có nhiều attempt |
| Tác dụng phụ nghiệp vụ | Tạo hóa đơn, ghi bản tổng hợp, gửi event | Phải dùng khóa idempotency hoặc giao dịch thích hợp |
| Kết quả đã công bố | Output được sink xác nhận | Không đồng nghĩa vừa mới gọi hàm gửi |
| Tiến độ bền vững | Last committed offset/checkpoint ID | Cho biết mốc khôi phục an toàn sau restart |
| Trạng thái chưa hoàn tất | Lô đang chạy, retry chờ, window chưa đóng | Không được xem là đã xong chỉ vì đã fetch |

**Lần nhận dữ liệu không phải số đầu ra duy nhất.** Với giao hàng *at-least-once*, cùng `eventId` có thể được đọc nhiều lần. Nếu mỗi lần đều gọi `sum += amount` rồi cộng dồn một tổng toàn cục, kết quả có thể bị nhân đôi. Nếu tăng offset trước khi sink xác nhận, một lần crash lại có thể khiến bản ghi bị bỏ qua hoàn toàn.

Có thể tách ba mốc:

```text
FETCHED / RECEIVED  ->  PROCESSED  ->  OUTPUT COMMITTED  ->  PROGRESS COMMITTED
                          |               |
                          |               +-- bằng chứng ghi ở sink
                          +-- có thể chỉ mới ở RAM
```

Trong hệ thống có thể giao dịch **kết quả cùng tiến độ**, hai bước cuối được commit nguyên tử. Nếu không thể dùng cùng giao dịch, cần một cơ chế xử lý bất định khi crash, ví dụ idempotent sink, transactional outbox, log trạng thái bền vững và đối soát.

## 3. Hai kiểu sự cố đối xứng: mất dữ liệu và xử lý lặp

```mermaid
flowchart TD
    A["Đọc sự kiện E"] --> B["Biến đổi / join / tổng hợp"]
    B --> C["Ghi kết quả tới sink"]
    C --> D{"Sink đã xác nhận?"}
    D -->|"Có"| E["Commit tiến độ có thể khôi phục"]
    D -->|"Chưa / không rõ"| F["Giữ E chưa hoàn tất; điều tra hoặc retry an toàn"]
    E --> G["Nhận sự kiện tiếp theo"]
    F --> C
```

### 3.1. Commit tiến độ quá sớm

Giả sử consumer nhận offset 101, ghi `checkpoint=101` **trước khi** gửi kết quả. Tiến trình chết ngay sau khi ghi checkpoint. Khi restart, nó bắt đầu từ offset 102 và **bỏ mất tác dụng xử lý offset 101**. Đây là lỗi *at-most-once ngoài ý muốn*.

### 3.2. Ghi thành công nhưng mất ACK

Consumer xử lý offset 101, sink đã ghi kết quả, nhưng mạng đứt trước khi consumer nhận ACK. Consumer chưa thể xác nhận tiến độ nên đọc lại offset 101. Nếu sink chỉ hỗ trợ thao tác “cộng thêm 100” mà không có khóa idempotency, **100 có thể được cộng hai lần**.

Thiết kế an toàn cần chấp nhận rằng retry và replay có thể xảy ra, sau đó làm cho tác dụng phụ của replay **không làm thay đổi kết quả logic đã xác nhận**.

### 3.3. Worker cũ và worker mới cùng xử lý

Trong một lần rebalance, W1 xử lý partition P nhưng bị chậm hoặc mất liên lạc. Bộ điều phối chuyển P cho W2. W2 khôi phục checkpoint và bắt đầu xử lý. Nếu W1 bất ngờ chạy tiếp rồi ghi output hoặc checkpoint, kết quả có thể bị ghi đè, thứ tự thay đổi hoặc thông tin tiến độ lùi.

Chỉ gửi lệnh hủy tới W1 là chưa đủ: yêu cầu hủy có thể đến muộn hoặc không đến. Cần **cơ chế fencing ở nơi commit**, để worker mang thế hệ quyền sở hữu cũ bị từ chối.

## 4. Năm bất biến cho quá trình scale an toàn

| Bất biến | Phát biểu kiểm chứng | Dấu hiệu vi phạm |
| --- | --- | --- |
| **I1 — Bảo toàn đầu vào** | Mỗi bản ghi logic nằm trong tập đã hoàn tất, đang chờ hoặc đã kết thúc theo chính sách được ghi nhận | Mất offset, thiếu đầu vào sau rebalance |
| **I2 — Checkpoint không vượt kết quả** | Không công bố tiến độ bền vững vượt qua những bản ghi chưa có trạng thái kết thúc bền vững | Checkpoint tăng nhưng sink thiếu output |
| **I3 — Idempotency** | Replay cùng khóa nghiệp vụ không tạo thêm một tác dụng phụ có hiệu lực | Count/sum tăng khi gửi lại event |
| **I4 — Một chủ sở hữu hợp lệ** | Tại thời điểm commit, chỉ owner có epoch/fencing token mới nhất được phép ghi | Worker W1 ghi sau khi P thuộc W2 |
| **I5 — Khôi phục nhất quán** | State, window, offset và các phiên bản rule/reference được đồng bộ ở cùng ranh giới khôi phục | Tổng sau restart khác tổng trước restart |

Với pipeline có `groupingBy`, join một–nhiều hoặc tổng hợp theo cửa sổ, số bản ghi **đầu ra** không bằng số **đầu vào**. Khi đối soát I1/I2, phải dùng cùng đơn vị đo, hoặc lineage nối các bản ghi đầu vào với các đầu ra/tổng hợp có liên quan.

Không thể bảo đảm I3 chỉ bằng một `Set` các ID trong RAM nếu yêu cầu sống qua crash. Danh sách ID đã xử lý cần có vòng đời, phạm vi, retention và lưu trữ phù hợp; nếu trạng thái dedup bị mất hoặc hết hạn trước khi sự kiện có thể phát lại, kết quả vẫn có thể trùng.

## 5. Checkpoint: ghi lại điểm khôi phục có ý nghĩa

Một checkpoint nên xác định **đơn vị tiến độ và trạng thái tương ứng**:

- `sourceId`, `partitionId` hoặc shard logic;
- offset/cursor **đã hoàn tất bền vững**, không chỉ offset đã đọc;
- phiên bản schema, ruleset và dữ liệu tham chiếu cần để tái tạo kết quả;
- snapshot của trạng thái nhóm, window, dedup, timer và watermark khi có xử lý stateful;
- `checkpointId` hoặc transaction ID, thời điểm hoàn tất và định danh lần chạy.

Ví dụ:

```json
{
  "runId": "run-2026-11-29",
  "checkpointId": "ckpt-0042",
  "source": "sales-events",
  "partition": 2,
  "lastCommittedOffset": 104,
  "rulesetVersion": "sales-v7",
  "referenceSnapshot": "customers-s42",
  "stateSnapshotRef": "state/ckpt-0042/partition-2",
  "ownerEpoch": 18
}
```

Đây là **schema minh họa**, không phải hợp đồng tự động của Kafka hoặc một engine cụ thể.

**Chú ý cách biểu diễn offset:** ví dụ trong bài dùng `lastCommittedOffset` là offset cuối cùng **đã xử lý thành công**, nên khi khôi phục sẽ thử offset kế tiếp. Với Kafka consumer API, giá trị offset được commit thông thường là **offset kế tiếp cần tiêu thụ**, tức `lastProcessedOffset + 1`. Trộn hai cách biểu diễn có thể gây lỗi lệch một bản ghi.

### 5.1. Theo dõi tiến độ liên tục khi hoàn tất sai thứ tự

Giả sử các task cho offset 11, 12, 13 chạy đồng thời. Task 13 có thể hoàn tất trước task 12. Không được commit mốc **13** nếu offset 12 chưa có trạng thái cuối, trừ khi hệ thống có hợp đồng ghi nhận khoảng trống riêng và khôi phục chúng chính xác.

Một cách an toàn là chỉ đẩy mốc **liên tục** (*contiguous completed prefix*). Ví dụ đã hoàn tất 11 và 13 nhưng 12 còn chờ, mốc an toàn vẫn là 11. Sau khi 12 hoàn tất bền vững, mốc có thể tiến tới 13.

Tác vụ song song theo offset trên cùng partition vì vậy cần bộ theo dõi hoàn tất theo thứ tự, hoặc thiết kế giữ thứ tự theo khóa/partition. Tăng concurrency không làm nghĩa vụ này biến mất.

### 5.2. State và checkpoint phải cùng thế hệ

Với tổng theo customer/window, không đủ để lưu mỗi offset. Nếu lưu `checkpoint=100` nhưng snapshot của map tổng hợp chỉ chứa dữ liệu tới offset 97, các sự kiện 98–100 không còn được replay sau restart: tổng bị thiếu. Ngược lại, nếu snapshot đã chứa 100 nhưng checkpoint mới là 97, replay có thể **cộng lại** 98–100.

Giải pháp tùy kiến trúc: snapshot state nhất quán với checkpoint; transactional state store; changelog có thể replay an toàn; hoặc cơ chế dedup/retraction được thiết kế rõ. Snapshot cần gắn ID, checksum và trạng thái hoàn tất; không đánh dấu checkpoint thành công khi một phần state tương ứng chưa được lưu đủ.

## 6. Chuyển quyền sở hữu với lease, epoch và fencing

Một partition có thể được sở hữu bởi một worker trong một **thế hệ** (*generation/epoch*):

```text
P2: (owner=W1, epoch=17)
         |
         | rebalance hoặc scale-out
         v
P2: (owner=W2, epoch=18)
```

Các lệnh ghi tới checkpoint hoặc sink cần mang fencing token tương ứng. Nếu W1 gửi lệnh commit với epoch 17 sau khi W2 nhận epoch 18, nơi lưu dữ liệu phải từ chối vì epoch cũ.

Cần phân biệt:

- **Lease/heartbeat:** giúp điều phối phát hiện worker có thể đã chết hoặc không còn quyền sở hữu.
- **Epoch/fencing token:** giúp **nơi ghi dữ liệu** nhận ra lệnh muộn từ owner cũ, ngay cả khi worker chưa thực sự chết.
- **Graceful drain:** cố gắng hoàn tất hoặc dừng nhận tác vụ trước khi chuyển quyền; giúp giảm replay nhưng không thể thay thế fencing khi có lỗi mạng.

Việc tăng một biến epoch trong ứng dụng **không tự bảo vệ sink ngoài**. Giao dịch hoặc API đích phải kiểm tra token/epoch, hoặc dùng một writer/proxy có trách nhiệm fencing đúng hợp đồng. Với hệ thống có nhiều tài nguyên đích, cần thiết kế phạm vi fencing cho từng tài nguyên và cơ chế đối soát riêng.

## 7. Idempotency: trùng lần thử không đồng nghĩa trùng kết quả

Một thao tác `f` là idempotent khi áp dụng lại không làm đổi trạng thái cuối về mặt hợp đồng: `f(f(x)) = f(x)`. Cần áp dụng ý tưởng này vào **tác dụng phụ**.

| Tác vụ | Rủi ro khi replay | Thiết kế thường dùng |
| --- | --- | --- |
| `INSERT` output có khóa nghiệp vụ ổn định | Tạo hai dòng | `UNIQUE` + upsert theo key và phiên bản |
| Cộng vào số dư/tổng doanh thu | Cộng lặp | Sổ cái sự kiện đã áp dụng hoặc phép cập nhật có transaction/idempotency key |
| Gửi sự kiện ra broker | Producer retry tạo hai message có thể quan sát | Khóa sự kiện ổn định, transaction/idempotent producer trong phạm vi hỗ trợ; consumer dedup |
| Ghi file/batch | Sinh nhiều file kết quả cho một run | File tạm + publish manifest phiên bản/atomic rename nơi được hỗ trợ |
| Gửi HTTP tới dịch vụ ngoài | Gọi hai lần | API nhận `Idempotency-Key` có hợp đồng retention/lookup kết quả |
| Ghi tổng hợp theo window | Cộng nhiều lần cùng contribution | Contribution ID, version/window revision hoặc upsert giá trị tổng được xác định |

**Khóa idempotency phải được định nghĩa theo tác dụng phụ**, không chỉ theo lần chạy. Nếu cùng `eventId` có thể phát sinh hai output hợp lệ ở hai loại báo cáo khác nhau, khóa có thể là `(eventId, outputType, ruleVersion)`. Nếu `tenantId` tham gia vào phạm vi duy nhất, phải đưa vào khóa từ nguồn đã xác thực. Không dùng `attemptId`, random UUID mới sinh khi retry hoặc timestamp hiện tại làm khóa duy nhất cho **cùng** tác dụng phụ cần chống trùng.

Với dữ liệu thay đổi và được xử lý lại có chủ đích, không dùng idempotency key khiến kết quả mới bị bỏ qua một cách âm thầm. Cần có phiên bản kết quả, revision, `supersedes` hoặc thao tác điều chỉnh minh bạch.

### 7.1. At-least-once và exactly-once

Đối với nhiều nguồn dữ liệu, đảm bảo thực tế là **at-least-once**: nếu chưa chắc sự kiện đã hoàn tất, nguồn có thể giao lại. Idempotent sink giúp đạt hiệu ứng một lần về mặt nghiệp vụ đối với phạm vi được thiết kế.

Không nên tuyên bố “exactly-once cho mọi hệ thống” chỉ vì đang dùng Kafka transactions, Java `CompletableFuture` hoặc checkpoint của một streaming engine. Khả năng này phụ thuộc **biên giao dịch**: nguồn, state store, sink và các tác dụng phụ ngoài có tham gia cùng cơ chế hay không. Email, HTTP API hay DB ngoài phạm vi giao dịch vẫn có thể tạo side effect lặp khi replay.

Một mô hình dễ hiểu nếu dùng một cơ sở dữ liệu có transaction:

```text
BEGIN TRANSACTION
  IF event_id chưa có trong processed_events:
      INSERT output với khóa xác định
      INSERT processed_events(event_id)
  UPDATE checkpoint cho partition (chỉ tiến qua mốc liên tục)
COMMIT
```

Đây là pseudocode, không phải SQL chạy được trên mọi hệ quản trị. Phải kết hợp kiểm tra owner/epoch, ràng buộc unique, xử lý xung đột transaction và thứ tự commit. Nếu checkpoint nguồn nằm ở hệ thống khác, không thể mặc định toàn bộ thao tác trên là atomic xuyên hệ thống; lúc đó dùng replay idempotent và reconciliation hoặc giao thức giao dịch thích hợp.

## 8. Quy trình scale-out/scale-in an toàn

### 8.1. Tăng worker (scale-out)

1. **Đo nút thắt:** throughput, backlog, consumer lag, CPU, connection và giới hạn sink. Tăng worker không giải quyết được mọi nghẽn.
2. **Xác định đơn vị phân công:** partition, shard, key range hoặc tập task có trạng thái. Số partition hữu ích giới hạn mức song song theo partition trong nhiều hệ thống.
3. **Chuẩn bị worker mới:** kiểm tra tương thích schema, ruleset, cấu hình, phân quyền và khả năng đọc snapshot/state.
4. **Thỏa thuận chuyển giao:** worker cũ ngừng nhận thêm việc thuộc phạm vi chuyển đi, cố gắng drain hoặc hủy có kiểm soát, lưu tiến độ an toàn.
5. **Tăng epoch / thu hồi quyền cũ:** bộ điều phối phát owner mới; sink/checkpoint chặn commit từ epoch cũ.
6. **Khôi phục:** worker mới nạp state/checkpoint tương ứng và tiếp tục đọc từ mốc an toàn; chấp nhận replay hợp lệ.
7. **Xác minh:** offset không lùi sai, không có mất/nhân đôi output; consumer lag rồi giảm ổn định, số lỗi và retry nằm trong giới hạn.

Không được cho worker mới xử lý một partition stateful với state rỗng chỉ vì worker đó vừa khởi động thành công. Nếu state snapshot chưa khôi phục xong, partition vẫn ở trạng thái chưa sẵn sàng.

### 8.2. Giảm worker (scale-in)

1. Đánh dấu worker dự kiến rời nhóm là **draining**; ngừng cấp công việc mới.
2. Hoàn tất/ghi nhận các công việc đang chạy trong giới hạn thời gian shutdown; đối với tác vụ không kết thúc đúng hạn, bảo đảm chúng sẽ được replay hoặc có trạng thái bền vững.
3. Lưu snapshot/checkpoint an toàn và commit tiến độ đúng giao thức.
4. Thu hồi quyền bằng epoch/fencing, bàn giao partition cùng vị trí khôi phục, rồi mới giải phóng tài nguyên.
5. Theo dõi worker còn lại: concurrency, queue, p95/p99, memory, lag và khả năng chịu tải sau khi giảm quy mô.

Với `ExecutorService`, `shutdown()` ngừng nhận task mới nhưng không đợi tất cả task hoàn thành; `awaitTermination()` giúp đợi một thời hạn. `shutdownNow()` chỉ **cố gắng** ngắt các task. Nếu task đang thực hiện blocking I/O không hỗ trợ interrupt, hoặc đã gửi tác dụng phụ ngoài hệ thống, không thể suy ra dữ liệu đã được rollback. Graceful shutdown phải kết hợp cơ chế nguồn/sink và idempotency.

## 9. Ví dụ Java 17: chuyển worker, replay và fencing

Ví dụ sau mô phỏng một nguồn có **hai partition**, offset liên tiếp bắt đầu từ 0. Các bản ghi hợp lệ được chuẩn hóa category và công bố thành `Output`. Hệ thống lần lượt:

1. W1 sở hữu hai partition, xử lý offset đầu tiên của mỗi partition.
2. Scale-out: chuyển partition 0 cho W2 và partition 1 cho W3 bằng cách tăng `epoch`.
3. Cố ý cho W1 gửi lệnh muộn; nơi commit từ chối owner cũ.
4. W2 ghi một bản ghi thành công nhưng mô phỏng việc **mất ACK**, nên thử lại chính bản ghi đó.
5. Hai worker chạy đồng thời; cuối cùng kiểm tra offset, số output duy nhất và tổng theo danh mục.

Chương trình **độc lập trên Java 17+**, dùng `synchronized` để mô phỏng một commit nguyên tử **trong một tiến trình JVM**. Đây **không phải ví dụ lưu bền sau crash**: mọi map nằm trong RAM. Trong production, thay `Store` bằng transaction/state store/sink có durability, kiểm tra fencing token tại nơi ghi và khôi phục checkpoint khi worker chết.

```java
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;

public class SafeRescaleDemo {
    record Event(
        String eventId, int partition, long offset,
        String category, long amountCents
    ) {}

    record Output(String eventId, String category, long amountCents) {}
    record Lease(int partition, String owner, long epoch) {}

    enum CommitResult { COMMITTED, ALREADY_COMMITTED }

    static final class StaleOwnerException extends RuntimeException {
        StaleOwnerException(String message) {
            super(message);
        }
    }

    static final class Store {
        private final Map<Integer, Lease> owners = new HashMap<>();
        private final Map<Integer, Long> lastCommitted = new HashMap<>();
        private final Map<String, Output> outputs = new HashMap<>();

        synchronized Lease assign(int partition, String worker) {
            Lease previous = owners.get(partition);
            long epoch = previous == null ? 1 : previous.epoch() + 1;
            Lease lease = new Lease(partition, worker, epoch);
            owners.put(partition, lease);
            return lease;
        }

        synchronized CommitResult commit(Event event, Lease lease) {
            if (event.partition() != lease.partition()) {
                throw new IllegalArgumentException("Wrong partition");
            }

            // Fencing phải diễn ra TRƯỚC cả kiểm tra replay.
            if (!Objects.equals(owners.get(event.partition()), lease)) {
                throw new StaleOwnerException(
                    "Old epoch cannot commit: " + lease);
            }

            long last = lastCommitted.getOrDefault(
                event.partition(), -1L);

            if (event.offset() <= last) {
                return CommitResult.ALREADY_COMMITTED;
            }
            if (event.offset() != last + 1L) {
                throw new IllegalStateException(
                    "Offset gap: last=" + last
                    + ", incoming=" + event.offset());
            }
            if (event.amountCents() <= 0) {
                throw new IllegalArgumentException(
                    "Fixture requires positive amounts");
            }

            String normalized =
                event.category().strip().toUpperCase(Locale.ROOT);
            Output candidate = new Output(
                event.eventId(), normalized, event.amountCents());

            // Khóa sự kiện ổn định: retry không tạo output thứ hai.
            Output existing = outputs.get(event.eventId());
            if (existing != null && !existing.equals(candidate)) {
                throw new IllegalStateException(
                    "Conflicting eventId: " + event.eventId());
            }

            // Trong ví dụ, cả output và offset nằm dưới cùng lock.
            // Production cần transaction BỀN VỮNG phù hợp.
            outputs.putIfAbsent(event.eventId(), candidate);
            lastCommitted.put(event.partition(), event.offset());
            return CommitResult.COMMITTED;
        }

        synchronized Map<Integer, Long> checkpoints() {
            return Map.copyOf(lastCommitted);
        }

        synchronized List<Output> outputSnapshot() {
            return List.copyOf(outputs.values());
        }
    }

    public static void main(String[] args) throws Exception {
        List<Event> p0 = List.of(
            new Event("p0-0", 0, 0, " food ", 10),
            new Event("p0-1", 0, 1, "BOOKS", 30),
            new Event("p0-2", 0, 2, "Food", 50)
        );
        List<Event> p1 = List.of(
            new Event("p1-0", 1, 0, "food", 20),
            new Event("p1-1", 1, 1, "books", 40)
        );

        Store store = new Store();

        // Trước scale-out: W1 giữ cả hai partition.
        Lease w1p0 = store.assign(0, "W1");
        Lease w1p1 = store.assign(1, "W1");
        store.commit(p0.get(0), w1p0);
        store.commit(p1.get(0), w1p1);

        // Handoff: owner mới nhận epoch cao hơn.
        Lease w2p0 = store.assign(0, "W2");
        Lease w3p1 = store.assign(1, "W3");

        try {
            store.commit(p0.get(1), w1p0);
            throw new AssertionError("Stale worker was not fenced");
        } catch (StaleOwnerException expected) {
            System.out.println("stale owner rejected");
        }

        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Future<?> worker2 = pool.submit(() -> {
                Event e = p0.get(1);
                store.commit(e, w2p0); // Đã ghi thành công.

                // Mô phỏng ACK thất lạc: caller phát lại E.
                CommitResult replay = store.commit(e, w2p0);
                if (replay != CommitResult.ALREADY_COMMITTED) {
                    throw new AssertionError("Replay duplicated output");
                }
                System.out.println("replayed=" + replay);
                store.commit(p0.get(2), w2p0);
            });

            Future<?> worker3 = pool.submit(
                () -> store.commit(p1.get(1), w3p1));

            worker2.get();
            worker3.get();
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        }

        Map<String, Long> totals = store.outputSnapshot().stream()
            .collect(Collectors.groupingBy(
                Output::category,
                Collectors.summingLong(Output::amountCents)
            ));

        if (!totals.equals(Map.of("FOOD", 80L, "BOOKS", 70L))) {
            throw new AssertionError("Wrong totals: " + totals);
        }
        if (store.outputSnapshot().size() != 5
                || !store.checkpoints().equals(Map.of(0, 2L, 1, 1L))) {
            throw new AssertionError("Lost progress / duplicate output");
        }

        System.out.println(
            "checkpoints=" + new TreeMap<>(store.checkpoints()));
        System.out.println("totals=" + new TreeMap<>(totals));
        System.out.println("outputs=" + store.outputSnapshot().size());
        System.out.println("PASS: rescale, replay and dedup");
    }
}
```

Kết quả kỳ vọng (hai worker có thể chạy xen kẽ; các dòng báo trạng thái vẫn xuất hiện trước bảng tổng):

```text
stale owner rejected
replayed=ALREADY_COMMITTED
checkpoints={0=2, 1=1}
totals={BOOKS=70, FOOD=80}
outputs=5
PASS: rescale, replay and dedup
```

### 9.1. Vì sao mô hình này giữ được kết quả?

- **Fencing:** `assign` tăng `epoch`; `commit` từ W1 bị từ chối sau handoff. Kiểm tra xảy ra trước cả nhánh “đã commit” để owner cũ không còn quyền tác động.
- **Tiến độ liên tục:** mỗi partition chỉ chấp nhận offset kế tiếp so với `lastCommitted`; một khoảng trống bị phát hiện thay vì bỏ qua.
- **Chống trùng:** `eventId` là khóa output ổn định. Sau khi `p0-1` đã commit, replay offset 1 được nhận diện là đã hoàn tất và không tạo output mới.
- **Bảo toàn kết quả:** mỗi output duy nhất được chuẩn hóa, rồi dùng Java Stream API `groupingBy`/`summingLong` để tính `FOOD=80`, `BOOKS=70`; kết quả được so với oracle tính sẵn.
- **Mức đồng thời:** hai partition được xử lý trên `ExecutorService` hai luồng. `Store` đồng bộ hóa thao tác commit, nhưng không dùng chung map để cập nhật từ ngoài lock.

**Giới hạn đặc biệt:** `synchronized` chỉ ngăn can thiệp đồng thời **trong cùng JVM**, không lưu dữ liệu sau sự cố mất điện và không phải fencing giữa nhiều process/máy. `Map.copyOf` và `List.copyOf` tạo snapshot bất biến trong bộ nhớ; chúng không phải checkpoint có durability. Ví dụ cũng giả định đầu vào có offset liên tiếp, event ID duy nhất và mỗi event tạo tối đa một output. Khi có bản ghi bị loại/cách ly, cần lưu trạng thái kết thúc tương ứng cùng tiến độ. Với pipeline có join và window, cần đồng bộ cả state và lineage.

### 9.2. Cách nâng cấp từ ví dụ sang dịch vụ thật

Một phiên bản có cơ sở dữ liệu có thể duy trì bảng logic:

```text
partition_ownership(
    partition_id, owner_id, epoch
)

partition_checkpoint(
    partition_id, last_committed_offset, state_snapshot_id
)

processed_event(
    input_event_id, output_key, disposition, committed_at
)

published_output(
    output_key, payload_ref, revision, commit_id
)
```

Trong một transaction, kiểm tra epoch hiện hành, điều kiện tăng offset và khóa unique trên `input_event_id`/`output_key`; ghi output, trạng thái xử lý và checkpoint. Cần xác định isolation/concurrency phù hợp để hai transaction từ hai worker không cùng qua kiểm tra rồi commit trái hợp đồng. Nếu dữ liệu được gửi sang một sink khác không thuộc transaction, dùng transactional outbox, dedup của consumer và đối soát trạng thái công bố.

## 10. State khi scale: grouping, join, window và phân vùng theo khóa

Trong module DATA_PROCESSING, thay đổi quy mô không chỉ chuyển việc đọc. Nó còn có thể chuyển **trạng thái** của pipeline.

### 10.1. `groupingBy` và tổng hợp phân vùng

Nếu một worker tính tổng cho một nhóm khách hàng, tách nhóm sang nhiều worker đòi hỏi trạng thái tổng hợp có phép merge hợp lệ. Với `sum` và `count`, có thể gộp các trạng thái cục bộ; với `average`, nên giữ `(sum,count)` rồi chia sau. Đếm distinct không được cộng các số distinct cục bộ khi khóa có thể xuất hiện ở nhiều shard.

Quy trình rebalance phải bảo đảm không có hai worker cùng áp dụng một contribution rồi hợp nhất đôi lần. Nếu tổng được cập nhật bởi message với cùng ID sau failover, hệ thống cần dedup contribution, checkpoint/transaction hoặc logic upsert giá trị tổng theo revision.

### 10.2. Join với dữ liệu tham chiếu

Khi repartition để join, hai phía phải dùng chiến lược khóa tương thích hoặc có cơ chế shuffle/broadcast. Ngoài offset, lời giải thích kết quả còn phụ thuộc snapshot tham chiếu đã đọc. Khi đổi worker, không được vô tình kết hợp phần đầu dùng snapshot C1 và phần sau dùng snapshot C2 mà không có quy tắc phiên bản.

Một phép join một–nhiều có thể tạo nhiều output. Khi replay, khóa idempotency phải phân biệt từng cặp output hợp lệ; chỉ dùng `inputEventId` cho mọi hàng kết quả sẽ làm mất bản ghi, còn dùng UUID mới cho mỗi attempt sẽ gây trùng.

### 10.3. Streaming theo cửa sổ thời gian

Với window 5 phút, state cần mang `groupKey`, `windowId`, accumulator, watermark/timer và quy tắc xử lý late event. Khi scale, snapshot phải chứa đủ thông tin để worker mới biết cửa sổ nào còn mở, cửa sổ nào đã phát kết quả, và những update/retraction nào cần gửi.

Không nên đợi window đóng rồi lưu một checkpoint offset xa hơn state. Nếu sau failover worker replay những sự kiện đã góp vào cửa sổ, phép cộng lần hai làm tổng sai trừ khi trạng thái/dedup được phục hồi nhất quán. Với event-time, cùng một sự kiện ở ranh giới cửa sổ phải thuộc cùng window sau đổi worker.

### 10.4. Số partition, khóa nóng và backpressure

Tăng worker vượt quá số partition độc lập có thể không tăng thông lượng. Một `hot key` cũng có thể khiến một partition chậm hơn phần còn lại. Không tùy tiện băm lại khóa stateful mà không có kế hoạch chuyển state và bảo toàn thứ tự. Nếu cần thay partition scheme, phải có thủ tục migration, mapping version và nghiệm thu dữ liệu.

Backpressure và giới hạn `maxInFlight` giúp tránh đẩy vô hạn task vào queue khi worker mới chưa sẵn sàng hoặc sink chậm. Thời gian scale thường làm throughput giảm tạm thời; cần buffer hữu hạn, pause/resume nguồn, timeout và cơ chế không mất dữ liệu.

## 11. Metric và tín hiệu vận hành để quan sát scale

Không chỉ dùng `worker_count` để kết luận scale thành công. Một bảng quan sát tối thiểu nên có:

| Metric / sự kiện | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| `input_received_total` | Lần nhận | Phát hiện replay; không dùng thay số bản ghi duy nhất |
| `input_committed_total` | Đầu vào logic có trạng thái bền vững | Theo dõi tiến độ nghiệp vụ |
| `output_published_total` | Output được đích xác nhận | Phân biệt với attempted sends |
| `duplicate_attempt_total` | Số attempt bị nhận diện trùng | Tăng khi rebalance/retry, nhưng không được tạo output thứ hai |
| `checkpoint_age_seconds` | Giây | Checkpoint đứng yên quá lâu có thể báo nghẽn |
| `consumer_lag` / `backlog` | Message hoặc byte | Có theo kịp tốc độ nguồn không? |
| `inflight_tasks`, `queue_depth` | Tác vụ | Điều tiết tải và phát hiện thiếu worker |
| `rebalance_duration_seconds` | Giây | Thời gian ngừng nhận/khôi phục state |
| `state_restore_duration_seconds` | Giây | Chi phí hồi phục state trước khi xử lý |
| `stale_owner_rejected_total` | Lần bị từ chối | Fencing hoạt động, hoặc worker cũ chưa ngừng đúng hạn |
| `sink_retry_total`, `sink_error_total` | Lần thử / lỗi | Nhận diện nút thắt phía đích |
| `p95/p99_end_to_end_latency` | Thời gian mỗi đơn vị đầu vào | Tác động của pause, queue, batching và retry |
| `worker_cpu`, `heap_used`, `connection_pool_wait` | Tài nguyên | Phân biệt CPU-bound, GC và I/O bottleneck |

Nên phân biệt **counter** (tăng theo sự kiện lịch sử) với **gauge** (trạng thái hiện thời). Một worker chết giữa lúc xử lý không nhất thiết làm counter tích lũy giảm; cần theo dõi metric offset/checkpoint và đối soát trên nguồn dữ liệu bền. Không gắn `eventId` hoặc `requestId` vào label metric có cardinality cao; dùng log/audit có tham chiếu và quyền truy cập phù hợp.

Để đánh giá kết quả sau scale, cần chốt phạm vi quan sát: khoảng offset đã xử lý, checkpoint cùng thế hệ, hoặc tập input theo một batch đóng. **Chỉ so hai số đếm tại hai thời điểm khác nhau** có thể tạo báo động sai do dữ liệu đang vào liên tục.

Một vài cảnh báo nên dựa trên **xu hướng**, không chỉ một giá trị tức thời:

- Consumer lag tăng liên tục sau thời gian ổn định dự kiến.
- Checkpoint age tăng trong khi nguồn vẫn có dữ liệu và worker báo “healthy”.
- Tỷ lệ retry/duplicate attempt tăng mạnh sau rebalance.
- `stale_owner_rejected_total` tăng kéo dài sau khi chuyển quyền.
- Output thành công giảm, còn số lần nhận/attempt tăng.
- Thời gian restore state kéo dài khiến worker mới chưa nhận việc đúng lịch.

## 12. Runbook vận hành khi điều chỉnh quy mô

### Trước khi thay đổi

1. Ghi nhận `runId`, tập partition, checkpoint và version cấu hình/snapshot hiện hành.
2. Xác minh sink có cơ chế idempotency, checkpoint đủ bền, worker mới tương thích phiên bản.
3. Đo baseline: throughput, lag, p95/p99, queue, retry, CPU, heap, trạng thái connection.
4. Đặt mục tiêu và điều kiện rollback: ví dụ backlog không giảm, lỗi sink tăng, checkpoint không tiến hoặc invariant dữ liệu bị vi phạm.
5. Chọn mức thay đổi từng bước, tránh đổi cùng lúc concurrency, partitioning, rule nghiệp vụ và schema.

### Trong lúc thay đổi

1. Điều phối chuyển quyền theo partition; theo dõi `DRAINING -> REVOKED -> RESTORING -> ACTIVE`.
2. Kiểm tra fencing token và việc từ chối epoch cũ ở nơi commit.
3. Xác minh mỗi partition chỉ có một owner đang hoạt động theo hợp đồng.
4. Theo dõi lag, queue depth, state restore và số attempt trùng.
5. Nếu xảy ra lỗi, **ưu tiên bảo toàn trạng thái bền vững** hơn cố công bố tiến độ giả để dashboard đẹp.

### Sau khi thay đổi

1. Đối chiếu checkpoint nguồn, trạng thái đầu vào đã hoàn tất và output/quarantine thực tế.
2. Chạy lại một tập input/offset cố định trong môi trường test, so kết quả logic với baseline trước scale.
3. Kiểm tra duplicate output và tính ổn định theo idempotency key.
4. So throughput, latency, lỗi và tài nguyên với baseline; chờ đủ thời gian để nhận biết tác động của rebalance.
5. Ghi lại quyết định, thế hệ owner, mốc restore, bất thường và hành động khắc phục.

**Rollback** không có nghĩa lùi offset tùy ý. Nếu version mới đã công bố output hợp lệ hoặc thay đổi state, việc quay lại code/worker cũ phải xem xét tương thích state, schema và trạng thái sink. Cần có cách replay được kiểm soát, migration ngược hoặc quy trình hiệu chỉnh, không đơn giản khởi động bản cũ từ checkpoint bất kỳ.

## 13. Kiểm thử tình huống lỗi trước khi tin vào cơ chế scale

| Thử nghiệm | Đầu vào/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Handoff bình thường | W1 drain, W2 nhận partition | Không còn commit từ W1; W2 tiếp tục đúng checkpoint |
| Crash trước khi ghi sink | Worker chết sau đọc nhưng chưa ghi | Input được replay, không mất kết quả |
| Crash sau khi sink ghi nhưng trước ACK | Sink đã thành công, client không biết | Replay không tạo tác dụng phụ thứ hai |
| Checkpoint đi trước state | Cố tình làm lệch snapshot và offset | Bị phát hiện hoặc ngăn không cho xác nhận |
| Stale worker | W1 gửi commit sau epoch của W2 | Bị từ chối tại nơi ghi |
| Xử lý sai thứ tự | Offset 13 xong trước 12 | Checkpoint không nhảy qua 12 |
| Scale-in có lô đang chạy | Drain có timeout và lô chưa hoàn tất | Lô còn lại được replay/khôi phục an toàn |
| Repartition có hot key | Chuyển owner và state của khóa nóng | Không mất state, không đảo thứ tự trái hợp đồng |
| Window đóng và late event | Rebalance sát watermark | Output final/update đúng version, không cộng trùng |
| Sink hoặc broker chậm | Queue đầy và retry tăng | Backpressure, không làm mất dữ liệu hoặc tăng RAM vô hạn |
| Nhiều lần rebalance liên tục | Chuyển epoch nhiều lần | Chủ cũ không ghi được, trạng thái vẫn khôi phục |
| Đổi số worker khi giữ cùng input | 1, 2, 4, 8 worker | Kết quả logic tương đương, số attempt có thể khác |

Cần đo không chỉ `PASS/FAIL`, mà cả **mức lệch số lượng**, thời gian khôi phục, độ trễ tối đa, số lần replay, số commit bị từ chối và nguồn gây lỗi. Đối với bài test có stateful join/window, phải giữ nguyên tập input, event-time semantics, rule version và reference snapshot thì mới so sánh công bằng.

Các bài kiểm thử fault injection có thể được thực hiện với dữ liệu giả và sink kiểm soát trong môi trường kiểm thử, không phải chủ động làm hỏng dữ liệu người dùng. Phân biệt lỗi được mô phỏng **sau commit** với lỗi **trước commit** để xác minh đúng hai phía của khoảng hở ACK.

## 14. Bài tập vận dụng

**Bài tập A — Thử mất ACK:** trong `SafeRescaleDemo`, phát lại cùng `Event` sau khi `Store.commit` trả về `COMMITTED`. Giải thích vì sao output không tăng và checkpoint không tiến thêm, nhưng một metric attempt vẫn có thể tăng.

**Bài tập B — Phát hiện lỗi checkpoint:** sửa thứ tự mô phỏng thành tăng `lastCommitted` trước khi tạo output, rồi giả lập exception ở giữa. Trình bày cách một lần restart có thể bỏ mất đầu vào và vì sao cần transaction hoặc state bền tương đương.

**Bài tập C — Chuyển partition có trạng thái:** bổ sung `Map<(customerId, windowId), (sum,count)>`. Thiết kế snapshot và checkpoint cùng version; sau rebalance, kiểm tra tổng theo cửa sổ không thay đổi khi replay.

**Bài tập D — Join và dedup:** một sự kiện đơn hàng có thể join ra ba dòng. Thiết kế `outputKey=(orderId,lineId,reportVersion)` để cả ba dòng hợp lệ đều được công bố đúng một lần khi replay.

**Bài tập E — Quan sát scale:** lập runbook cho lần tăng worker từ 2 lên 4. Chọn các metric về lag, checkpoint age, rebalance duration, retry và duplicate output; xác định điều kiện dừng/rollback dựa trên độ đúng và tài nguyên.

**Ghi nhớ:** điều chỉnh quy mô an toàn không phải chỉ tăng số luồng. Pipeline phải **giữ được mốc tiến độ có thể khôi phục, chuyển quyền sở hữu có fencing, chấp nhận replay nhưng ngăn side effect trùng, và đo để chứng minh kết quả vẫn đúng**. Khi kết hợp các bất biến đó với theo dõi backlog, trạng thái cửa sổ, backpressure, lỗi và latency, hệ thống DATA_PROCESSING có thể mở rộng hoặc thu hẹp tài nguyên mà không đánh đổi độ tin cậy của dữ liệu.

