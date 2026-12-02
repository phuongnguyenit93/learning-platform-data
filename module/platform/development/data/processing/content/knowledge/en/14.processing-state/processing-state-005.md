# Phân biệt trạng thái nghiệp vụ với vị trí tiến độ

> **Chương:** Trạng thái xử lý  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Phân biệt trạng thái của thực thể nghiệp vụ với vị trí đọc/ghi của pipeline; hiểu version, event identity, source offset, checkpoint, state store, watermark và ranh giới commit; thiết kế xử lý đúng khi chạy batch, streaming và phân tán, kể cả lúc retry hoặc khôi phục sau sự cố.

Một consumer nhận sự kiện **OrderCreated**, **OrderPaid** và **OrderShipped** từ log phân vùng. Nó có thể đã đọc tới offset 1.000 nhưng đơn O1 vẫn **CREATED**; cũng có thể đơn O1 đã **SHIPPED** trong khi consumer đang lag nhiều bản tin ở các partition khác.

Hai câu hỏi hoàn toàn khác nhau:

- **Trạng thái nghiệp vụ:** Đơn hàng hoặc thanh toán hiện đang ở trạng thái nào? Ví dụ O1 = SHIPPED.
- **Vị trí tiến độ:** Pipeline đã xử lý an toàn tới đâu trong từng nguồn? Ví dụ partition 0 có nextOffset = 105.

Còn một nhóm thứ ba thường được gọi chung là state: **trạng thái xử lý của toán tử**, như tập eventId đã thấy, các nhóm tổng hợp theo cửa sổ, hay bộ đệm chờ JOIN. Ba loại dữ liệu có thể được lưu chung trong checkpoint, nhưng không đồng nghĩa.

## 1. Ba loại state, ba câu hỏi khác nhau

| Loại | Câu hỏi | Khóa / giá trị ví dụ | Ai quyết định ý nghĩa? |
| --- | --- | --- | --- |
| Business state | Đơn O1 đã thanh toán hay giao hàng chưa? | orderId → status, businessVersion | Quy tắc nghiệp vụ |
| Operator state | Sự kiện này đã xử lý chưa? Cửa sổ nào đang tích lũy? | eventId → fingerprint; window → sum | Hợp đồng xử lý |
| Progress position | Có thể tiếp tục đọc nguồn từ đâu? | (topic, partition) → nextOffset | Nguồn + giao thức commit/checkpoint |

**Business state** được xác định từ các sự kiện và quy tắc chuyển trạng thái. Ví dụ chỉ cho phép chuyển CREATED → PAID → SHIPPED.

**Operator state** hỗ trợ thuật toán: dedup, groupingBy, join chờ đối ứng, count, sum hoặc window. Một projection nghiệp vụ có thể nằm trong operator state vật lý, nhưng không phải mọi operator state đều là trạng thái nghiệp vụ.

**Progress position** biểu diễn ranh giới xử lý tại nguồn. Với log phân vùng, vị trí chỉ có nghĩa cùng **topic + partition**; không thể so offset thuộc hai partition như một thứ tự nghiệp vụ toàn cục.

Một hệ thống nên dùng tên riêng như **orderStatus**, **eventDedupState** và **committedNextOffset**, thay vì gộp tất cả vào một trường status.

## 2. Bộ dữ liệu mẫu: bảy thông điệp, sáu sự kiện logic

Giả sử nguồn có hai partition, mỗi partition bắt đầu từ offset 0 trong fixture. Mỗi order được đưa về một partition nhất quán theo khóa orderId. EventId duy nhất trong phạm vi nguồn minh họa, và một bản phát lại có thể xuất hiện ở offset mới.

| Thứ tự nhận | Partition | Offset | eventId | orderId | Version | Kind | Kết quả nghiệp vụ |
| ---: | ---: | ---: | --- | --- | ---: | --- | --- |
| 1 | 0 | 0 | E01 | O1 | 1 | CREATE | O1 → CREATED |
| 2 | 1 | 0 | E02 | O3 | 1 | CREATE | O3 → CREATED |
| 3 | 0 | 1 | E03 | O2 | 1 | CREATE | O2 → CREATED |
| 4 | 0 | 2 | E04 | O1 | 2 | PAY | O1 → PAID |
| 5 | 1 | 1 | E05 | O3 | 2 | PAY | O3 → PAID |
| 6 | 0 | 3 | E04 | O1 | 2 | PAY | Replay E04; không đổi O1 |
| 7 | 0 | 4 | E06 | O1 | 3 | SHIP | O1 → SHIPPED |

Sau khi xử lý đủ dữ liệu:

| Kết quả | Giá trị | Diễn giải |
| --- | --- | --- |
| Order O1 | SHIPPED, version 3 | Đã giao hàng |
| Order O2 | CREATED, version 1 | Chưa có PAY hợp lệ |
| Order O3 | PAID, version 2 | Đã thanh toán |
| Event logic duy nhất | 6 | E01–E06 |
| Replay | 1 | E04 ở offset 3 của partition 0 |
| Partition 0 | nextOffset = 5 | Offset 0–4 đã được xử lý theo fixture |
| Partition 1 | nextOffset = 2 | Offset 0–1 đã được xử lý theo fixture |

Bản replay **không** làm đơn O1 chuyển PAID lần hai, nhưng sau khi nhận diện và ghi nhận an toàn, nó **vẫn làm tiến độ** của partition 0 tăng. Vì vậy:

\[
\mathrm{businessVersion}(O1)=3
\]

không có quan hệ toán học bắt buộc với:

\[
\mathrm{nextOffset}(partition0)=5.
\]

Một số đếm sự kiện logic, một số đếm vị trí log, một số đếm trạng thái thực thể — chúng không thể thay cho nhau.

~~~mermaid
flowchart LR
    A["Log: topic + partition + offset"] --> B["Read / decode"]
    B --> C["Validate + dedup"]
    C --> D["Apply business transitions"]
    C --> E["Operator state: seen IDs"]
    D --> F["Business state theo orderId"]
    F --> G["Serving sink"]
    B --> H["Source position per partition"]
    E --> I["Checkpoint"]
    F --> I
    H --> I
~~~

Sơ đồ minh họa những phần dữ liệu liên quan; việc gộp chúng trong một checkpoint **không tự làm cho sink bên ngoài được ghi nguyên tử**. Cần một giao thức commit/idempotency có bảo đảm rõ ràng.

## 3. Business state tuân theo quy tắc nghiệp vụ

Một máy trạng thái đơn hàng minh họa:

~~~mermaid
stateDiagram-v2
    [*] --> CREATED: CREATE v1
    CREATED --> PAID: PAY
    CREATED --> CANCELLED: CANCEL
    PAID --> SHIPPED: SHIP
    SHIPPED --> [*]
    CANCELLED --> [*]
~~~

Nghiệp vụ quyết định hành động nào hợp lệ:

- CREATE tạo đơn mới, version 1.
- PAY chỉ hợp lệ khi đơn đang CREATED, đưa về PAID.
- SHIP chỉ hợp lệ khi đơn đã PAID.
- CANCEL trong ví dụ chỉ hợp lệ khi đơn còn CREATED.
- Version tăng cho mỗi thay đổi hợp lệ của cùng đơn; eventId mới phân biệt một thay đổi logic mới với bản gửi lại.

**Không dùng offset để kiểm tra chuỗi nghiệp vụ.** Một lệnh SHIP có offset lớn hơn lệnh CREATE không chứng minh sự kiện PAY đã diễn ra. Nếu business version v3 đến khi projection chỉ có v1, pipeline có thể phải buffer v3, tra snapshot nguồn hoặc quarantine do thiếu v2; không được tự suy đoán trạng thái trung gian.

Mô hình này là **chuyển trạng thái từ sự kiện**. Nếu nguồn gửi **full after-image** với version authoritative thì projection có thể chọn bản mới nhất theo contract; nhưng đây là ngữ nghĩa khác, không phải mọi update đều là delta và không phải mọi bản lớn version nhất đều đủ để chứng minh đã thực hiện các bước nghiệp vụ.

### Business state tồn tại độc lập với consumer

Một đơn vẫn có thể ở trạng thái CREATED dù cả log đã được đọc hết. Ngược lại, consumer đang chậm một partition nhưng O1 đã SHIPPED nếu mọi sự kiện liên quan đã được xử lý nhất quán.

Khi xem dashboard, **độ mới của projection** khác với **trạng thái nghiệp vụ**. Muốn khẳng định “đây là trạng thái mới nhất”, cần biết ranh giới dữ liệu và phiên bản nguồn đã phản ánh, không chỉ đọc nhãn SHIPPED.

## 4. Progress position mô tả phạm vi nguồn, không mô tả đơn hàng

| Nguồn | Loại vị trí | Ý nghĩa |
| --- | --- | --- |
| Log có partition | topic, partition, offset | Vị trí bản tin trong một partition |
| File | fileId/checksum, byteOffset hoặc lineNumber | Đã đọc/xác nhận tới đâu của bản file cụ thể |
| Database CDC | LSN/binlog position, transaction boundary | Tiến độ nhận thay đổi từ log dữ liệu |
| API cursor | token/cursor kèm ngữ cảnh truy vấn | Ranh giới trang đã nhận/commit |
| Batch | snapshotId, chunkId và ranh giới dòng | Chunk nào đã xử lý |
| Checkpoint | checkpointId kèm source positions/state | Ảnh chụp nhất quán để khôi phục |

Trong một hệ kiểu Kafka, committed offset thường được hiểu là **offset của bản ghi tiếp theo**. Ví dụ đã xử lý và commit an toàn offset 0–4 thì nextOffset là 5. Nhưng các API có thể hiển thị **last processed offset**, **last fetched offset** hoặc **log end**. Luôn nêu chính xác định nghĩa khi công bố metrics.

### Đọc không đồng nghĩa hoàn tất

Một pipeline có ít nhất bốn ranh giới:

1. **Fetched:** Đã lấy bản tin từ nguồn vào bộ nhớ.
2. **Processed:** Đã chạy các hàm validate/transform.
3. **Durably applied:** Đã ghi quyết định hoặc trạng thái cần thiết vào nơi bền vững.
4. **Checkpointed/committed:** Có bằng chứng resume từ vị trí được công bố mà không mất tác động đã cam kết.

Những ranh giới này không nhất thiết bằng nhau. Nếu consumer **fetch** đến offset 100 nhưng chỉ checkpoint an toàn đến offset 90, khi crash có thể phải replay 91–100.

**Một con số progress cao không chứng minh business state đã được ghi thành công vào database.** Điều đó chỉ đúng nếu giao thức nguồn/state/sink được phối hợp để bảo đảm tác động của các bản tin tương ứng.

### Offset không phải thứ tự toàn cục hay event time

Offset 50 của partition 0 không có ý nghĩa xảy ra “trước” offset 40 của partition 1. Offset tăng theo thứ tự ghi của một partition, không đảm bảo eventTime tăng. Một event phát sinh lúc 09:04 có thể xuất hiện sau event 09:05 vì kết nối mạng, retry hoặc đẩy dữ liệu theo lô.

Do đó offset không thay business version, eventTime hoặc watermark.

## 5. Operator state: trạng thái trung gian của thuật toán

Một module DATA_PROCESSING có thể chứa:

| Operator state | Khóa | Mục đích |
| --- | --- | --- |
| Dedup | (sourceId, eventId) | Chặn bản gửi lại |
| Projection | orderId → status/version | Dựng trạng thái nghiệp vụ |
| Grouping/aggregate | (productId, windowId) → sum/count | Tính metric theo nhóm |
| Join pending | (tenantId, productId) → facts | Chờ tham chiếu đến muộn |
| Timer | windowId / entityId | Kích hoạt đóng cửa sổ hoặc timeout |
| Retry | (destination, eventId) | Theo dõi ghi sink chưa hoàn tất |

Operator state có thể tăng theo số khóa và số cửa sổ, nên cần kiểm soát TTL, compaction và checkpoint. Nhưng **TTL dedup hết hạn không có nghĩa một đơn tự động bị hủy**. Tương tự, việc xóa state window sau publish không đồng nghĩa thanh toán nghiệp vụ mất giá trị.

Một snapshot có thể chứa cả ba loại thông tin, nhưng nhiệm vụ của chúng khác nhau:

~~~text
ordersById:
  O1 = (status=SHIPPED, version=3)
  O2 = (status=CREATED, version=1)
  O3 = (status=PAID, version=2)

dedupSeenEventIds:
  E01, E02, E03, E04, E05, E06

nextOffsets:
  partition 0 -> 5
  partition 1 -> 2
~~~

**Quy tắc phân biệt:** Khi đọc một trường, hỏi nó trả lời **trạng thái nghiệp vụ**, **trạng thái thuật toán**, hay **vị trí tiếp tục đọc nguồn**. Tránh đặt tên chung chung là stateOffset hoặc currentStatus nếu đối tượng thực sự chứa nhiều khái niệm.

## 6. Hợp đồng trước khi triển khai

| Câu hỏi | Cách định nghĩa | Ví dụ |
| --- | --- | --- |
| Entity identity là gì? | Phạm vi duy nhất của thực thể | (tenantId, orderId) |
| Event identity là gì? | Khóa ổn định qua retry/replay | (sourceId, eventId) |
| Version lấy từ đâu? | Chuỗi thay đổi của thực thể | O1 v1, v2, v3 |
| Progress được đo ở đâu? | Nguồn/partition/cursor | topic + partition |
| Khi nào event được coi đã apply? | Khi state/sink đã có tác động bền vững | Commit cùng transaction/checkpoint |
| Khi nào cursor được advance? | Sau quyết định xử lý có thể khôi phục an toàn | Tránh bỏ qua sự kiện chưa ghi |
| Lỗi dữ liệu được xử lý thế nào? | Quarantine/dead-letter hoặc dừng | Có reason, nguồn, position |
| Replay ngoài dedup TTL thì sao? | Rebuild hoặc idempotent sink bền vững | Không tự cộng dồn lại |
| State được snapshot như thế nào? | Schema/ruleVersion, state, positions | Checkpoint C17 |
| Khi nào kết quả được publish? | Quality gate, consistency và cutoff | PublishedSnapshot D |

Nếu nguồn có nhiều tenant, không dùng orderId hoặc eventId riêng lẻ khi chúng chỉ duy nhất trong phạm vi từng tenant. Nếu có hai topic độc lập, phải lưu tiến độ theo từng topic, không gộp một con số duy nhất.

## 7. Java 17: Ba Map riêng cho state và tiến độ

Ví dụ Java 17 dưới đây mô phỏng bảy thông điệp ở phần 2:

- **orders:** orderId → business state gồm version và status.
- **seenEvents:** eventId → fingerprint của thay đổi logic, dùng nhận diện replay.
- **nextOffsets:** partition → vị trí tiếp theo của nguồn.

Với demo này, mỗi partition bắt đầu ở offset 0 và chứa các offset liên tiếp; eventId duy nhất toàn nguồn; mỗi đơn chỉ xuất hiện trong một partition; version phải tăng tuần tự. Một hệ thực có thể chứa offset gaps (ví dụ log được compact), nhiều namespace và các bản cập nhật out-of-order; không áp dụng nguyên xi quy tắc fixture ấy cho mọi broker.

~~~java
import java.util.*;
import java.util.stream.Collectors;

public class BusinessStateVsProgressDemo {
    enum Kind { CREATE, PAY, SHIP, CANCEL }
    enum Status { CREATED, PAID, SHIPPED, CANCELLED }
    enum Outcome { APPLIED, REPLAY }

    record InputEvent(
        int partition, long offset, String eventId,
        String orderId, long version, Kind kind
    ) {}

    record OrderState(long version, Status status) {}

    // Không chứa offset: một replay có thể nằm ở offset mới.
    record EventFingerprint(
        String orderId, long version, Kind kind
    ) {}

    record Snapshot(
        Map<String, OrderState> orders,
        Map<String, EventFingerprint> seenEvents,
        Map<Integer, Long> nextOffsets
    ) {
        Snapshot {
            orders = Map.copyOf(orders);
            seenEvents = Map.copyOf(seenEvents);
            nextOffsets = Map.copyOf(nextOffsets);
        }
    }

    static final class Engine {
        private final Map<String, OrderState> orders =
            new HashMap<>();
        private final Map<String, EventFingerprint> seen =
            new HashMap<>();
        private final Map<Integer, Long> nextOffsets =
            new HashMap<>();

        Engine() {}

        Engine(Snapshot checkpoint) {
            orders.putAll(checkpoint.orders());
            seen.putAll(checkpoint.seenEvents());
            nextOffsets.putAll(checkpoint.nextOffsets());
        }

        static String required(String value, String field) {
            if (value == null || value.isBlank()) {
                throw new IllegalArgumentException("Missing " + field);
            }
            return value.trim();
        }

        static OrderState nextBusinessState(
                OrderState current, InputEvent event) {
            if (current == null) {
                if (event.kind() != Kind.CREATE
                        || event.version() != 1) {
                    throw new IllegalStateException(
                        "Expected CREATE v1 for new order"
                    );
                }
                return new OrderState(1, Status.CREATED);
            }

            if (event.version() != current.version() + 1) {
                throw new IllegalStateException(
                    "Missing or stale order version: "
                    + event.orderId()
                );
            }

            if (current.status() == Status.CREATED
                    && event.kind() == Kind.PAY) {
                return new OrderState(
                    event.version(), Status.PAID
                );
            }
            if (current.status() == Status.PAID
                    && event.kind() == Kind.SHIP) {
                return new OrderState(
                    event.version(), Status.SHIPPED
                );
            }
            if (current.status() == Status.CREATED
                    && event.kind() == Kind.CANCEL) {
                return new OrderState(
                    event.version(), Status.CANCELLED
                );
            }
            throw new IllegalStateException(
                "Invalid business transition: "
                + event.orderId()
            );
        }

        Outcome handle(InputEvent event) {
            Objects.requireNonNull(event);
            String eventId = required(event.eventId(), "eventId");
            String orderId = required(event.orderId(), "orderId");
            Objects.requireNonNull(event.kind(), "kind");

            if (event.partition() < 0 || event.offset() < 0) {
                throw new IllegalArgumentException(
                    "Negative source position"
                );
            }

            long expected = nextOffsets.getOrDefault(
                event.partition(), 0L
            );
            if (event.offset() != expected) {
                throw new IllegalStateException(
                    "Expected offset " + expected
                    + " on partition " + event.partition()
                );
            }

            EventFingerprint fingerprint =
                new EventFingerprint(
                    orderId, event.version(), event.kind()
                );
            EventFingerprint old = seen.get(eventId);

            if (old != null) {
                if (!old.equals(fingerprint)) {
                    throw new IllegalStateException(
                        "Conflicting eventId: " + eventId
                    );
                }

                // Replay được xác nhận: chỉ vị trí tiến độ tăng.
                nextOffsets.put(
                    event.partition(), event.offset() + 1
                );
                return Outcome.REPLAY;
            }

            OrderState before = orders.get(orderId);
            OrderState after = nextBusinessState(before, event);

            // Cùng một thao tác tuần tự trong RAM.
            // Chưa phải một durable/transactional commit.
            orders.put(orderId, after);
            seen.put(eventId, fingerprint);
            nextOffsets.put(
                event.partition(), event.offset() + 1
            );
            return Outcome.APPLIED;
        }

        Snapshot snapshot() {
            return new Snapshot(orders, seen, nextOffsets);
        }
    }

    static InputEvent e(
        int partition, long offset, String eventId,
        String orderId, long version, Kind kind
    ) {
        return new InputEvent(
            partition, offset, eventId,
            orderId, version, kind
        );
    }

    public static void main(String[] args) {
        List<InputEvent> input = List.of(
            e(0, 0, "E01", "O1", 1, Kind.CREATE),
            e(1, 0, "E02", "O3", 1, Kind.CREATE),
            e(0, 1, "E03", "O2", 1, Kind.CREATE),
            e(0, 2, "E04", "O1", 2, Kind.PAY),
            e(1, 1, "E05", "O3", 2, Kind.PAY),
            e(0, 3, "E04", "O1", 2, Kind.PAY), // replay
            e(0, 4, "E06", "O1", 3, Kind.SHIP)
        );

        Engine firstRun = new Engine();
        for (int i = 0; i < 4; i++) {
            firstRun.handle(input.get(i));
        }

        // Ảnh chụp nhất quán trong RAM, không phải checkpoint thật.
        Snapshot checkpoint = firstRun.snapshot();

        int replayCount = 0;
        for (int i = 4; i < input.size(); i++) {
            if (firstRun.handle(input.get(i)) == Outcome.REPLAY) {
                replayCount++;
            }
        }
        Snapshot finalState = firstRun.snapshot();

        // Giả lập crash: bỏ các cập nhật sau checkpoint,
        // restore snapshot rồi phát lại đoạn log tương ứng.
        Engine recovered = new Engine(checkpoint);
        for (int i = 4; i < input.size(); i++) {
            recovered.handle(input.get(i));
        }
        if (!finalState.equals(recovered.snapshot())) {
            throw new AssertionError("Recovery mismatch");
        }

        System.out.println(
            "checkpointOffsets="
            + new TreeMap<>(checkpoint.nextOffsets())
        );
        System.out.println(
            "finalOffsets="
            + new TreeMap<>(finalState.nextOffsets())
        );
        System.out.println(
            "uniqueEvents=" + finalState.seenEvents().size()
            + ", replayAfterCheckpoint=" + replayCount
        );

        finalState.orders().entrySet().stream()
            .sorted(Map.Entry.comparingByKey())
            .forEach(entry -> System.out.println(
                entry.getKey() + "="
                + entry.getValue().status()
                + " v" + entry.getValue().version()
            ));

        Map<Status, Long> counts =
            finalState.orders().values().stream()
                .collect(Collectors.groupingBy(
                    OrderState::status,
                    () -> new EnumMap<Status, Long>(
                        Status.class
                    ),
                    Collectors.counting()
                ));
        System.out.println("statusCounts=" + counts);
        System.out.println("recoveryMatches=true");
    }
}
~~~

Các dòng kết quả chính:

~~~text
checkpointOffsets={0=3, 1=1}
finalOffsets={0=5, 1=2}
uniqueEvents=6, replayAfterCheckpoint=1
O1=SHIPPED v3
O2=CREATED v1
O3=PAID v2
statusCounts={CREATED=1, PAID=1, SHIPPED=1}
recoveryMatches=true
~~~

### Phân tích mã

1. **nextBusinessState** xét trạng thái và version của order, không dùng partition hay offset.
2. **EventFingerprint** bỏ offset khỏi identity vì replay có thể nằm ở offset khác; với nguồn khác nhau phải bổ sung namespace cho eventId.
3. **nextOffsets** có một giá trị cho mỗi partition. Replay E04 không thay trạng thái O1 nhưng làm progress tiến từ offset 3 tới 4.
4. **Snapshot** sao chép ba Map thành các Map không thể sửa qua API; tất cả dữ liệu được chụp ở cùng ranh giới logic.
5. **Recovery** đọc lại từ checkpoint trước khi xử lý các sự kiện còn lại và chứng minh cùng state cuối trong mô phỏng.
6. **Stream API** chỉ dùng để thống kê trạng thái trên snapshot ổn định, không dùng parallelStream cập nhật trực tiếp Map mutable chung.

**Giới hạn:** Demo chỉ dùng RAM, không có broker, database hoặc sink thật; Snapshot không tự có độ bền, việc cập nhật ba Map không phải một giao dịch nguyên tử với hệ thống ngoài. Khi gặp offset không mong đợi, thiếu version, dữ liệu không hợp lệ hoặc conflict, hàm ném lỗi **trước khi tăng progress** của sự kiện ấy. Hệ thực tế cần retry, pending, quarantine hoặc quyết định đã commit phù hợp.

## 8. Checkpoint nhất quán phải gắn state với positions

Giả sử worker phải:

1. Áp PAY v2 làm O1 chuyển CREATED → PAID.
2. Xác nhận với nguồn đã xử lý offset tương ứng.

Khi crash giữa hai bước, có bốn tình huống:

| Business state đã bền vững | Position đã commit | Rủi ro |
| --- | --- | --- |
| Chưa | Chưa | Có thể đọc lại và xử lý |
| Có | Chưa | Đọc lại, có thể áp cùng PAY hai lần |
| Chưa | Có | **Mất PAY** vì sẽ bỏ qua bản tin chưa được áp |
| Có | Có | Hợp lệ nếu cùng ranh giới và output đã được bảo đảm |

Đặc biệt nguy hiểm là **đã commit offset trước khi ghi state/sink**, dẫn tới mất tác động nghiệp vụ. Trường hợp state ghi trước offset có thể tạo duplicate effect khi retry nếu không có dedup/idempotency.

Checkpoint có thể được mô tả:

\[
C_k = (P_k,\ S_k,\ V_k)
\]

trong đó:

- \(P_k\): Source positions của các partition/cursor tại ranh giới khôi phục.
- \(S_k\): Business projection và operator state (dedup, window, pending join...).
- \(V_k\): Schema, ruleVersion và metadata cần tái lập phép biến đổi.

Khi restore, phải dùng **các phần thuộc cùng checkpoint**. Không lấy business state mới nhất từ một nơi và source offsets cũ không liên hệ rồi giả định đồng nhất.

### Phối hợp với sink ngoài

Checkpoint nội bộ chưa đủ khi ghi tới database, queue hoặc API bên ngoài. Tùy nền tảng, cần một trong các cách:

- Giao dịch phối hợp state, offset và sink nếu hệ thống hỗ trợ.
- Idempotent upsert theo entity key + version; replay không làm thay đổi kết quả cuối.
- Transactional outbox/inbox: ghi nghiệp vụ và dấu idempotency trong cùng giao dịch.
- Ghi staging rồi replace/merge kết quả batch nguyên tử sau validation.
- Changelog/revision với khóa logic rõ, consumer xử lý retraction đúng một lần.

Không tuyên bố “exactly-once end-to-end” chỉ vì framework có tùy chọn checkpoint. Bảo đảm phụ thuộc nguồn, state, sink, side output và ranh giới commit thực tế.

## 9. Status kết thúc khác vị trí xử lý hoàn tất

| Tình huống | Business state | Progress | Kết luận |
| --- | --- | --- | --- |
| O1 đã SHIPPED, worker khác đang lag | SHIPPED | Chưa theo kịp toàn bộ nguồn | O1 có thể đúng, dashboard tổng chưa chắc mới |
| O2 chưa có PAY, log đã đọc hết | CREATED | Bắt kịp snapshot | Không tự đổi O2 thành PAID |
| PAY đã fetched, chưa commit state | Chưa xác nhận PAID | Read cursor tiến, durable cursor chưa | Chưa được công bố PAID |
| Worker restore checkpoint cũ | State ở thời điểm checkpoint | Replay từ vị trí tương ứng | Phải chờ bắt kịp trước khi kết luận mới nhất |
| Cửa sổ đã phát provisional | Metric tạm | Source offset có thể cao | Chưa được coi window final |

Vì vậy dashboard nên hiển thị **businessStatus + businessVersion**, đồng thời có **source snapshot/cutoff, commit status, processing lag** khi cần đánh giá độ mới dữ liệu.

## 10. Version, replay và sai thứ tự là ba khái niệm độc lập

- **Event identity:** Bản tin này là sự kiện logic đã thấy hay một thay đổi mới? Dùng eventId trong phạm vi duy nhất.
- **Entity version:** Thay đổi đứng thứ mấy của thực thể? Dùng version/sequence đáng tin.
- **Source progress:** Bản tin nằm ở đâu trong log? Dùng topic + partition + offset/cursor.

Một bản PAY v2 có thể đến sau SHIP v3 ở thứ tự nhận nhưng chưa từng được xử lý; nó là **late/out-of-order**, không tự động là replay. Nếu thiếu v2, một state machine cần buffer hoặc xác minh nguồn trước khi áp SHIP. Nếu nhận cùng eventId v2 lần hai, đó mới là replay theo identity.

Với phép xử lý **full after-image**, projection có thể chọn phiên bản cao nhất nếu contract cho phép; với **delta/patch/command**, có thể bắt buộc áp theo thứ tự và có trạng thái nền. Không dùng một chiến lược cho mọi dạng sự kiện.

**Cũng không dùng processing time làm thứ tự nghiệp vụ** khi nguồn cung cấp version/effective time có bảo đảm. Source offset tăng trong partition phản ánh thứ tự log, không nhất thiết là event time hay thứ tự toàn cục của nhiều partition.

## 11. Batch: Tiến độ file khác trạng thái kết quả

Một job batch đọc tệp 1 triệu dòng có thể báo:

~~~text
inputSnapshot = file-2026-11-29.csv, checksum X
lastParsedRow = 650000
lastCommittedChunkEndRow = 600000
batchJobStatus = RUNNING
~~~

Nếu chỉ lưu cursor **650.000** nhưng bảng kết quả mới ghi an toàn đến dòng **600.000**, việc restart từ 650.001 có thể làm mất tác động của 50.000 dòng. Đã **parse** không có nghĩa đã **commit**.

Một pipeline batch nên có:

1. **Snapshot đầu vào cố định:** file ID, checksum, schema/ruleVersion, danh sách nguồn tham chiếu.
2. **Định danh chunk:** batchId, chunkId, khoảng dòng hoặc offset.
3. **State kết quả:** Các đơn hàng, bảng tổng hoặc bản ghi đã chuẩn hóa từ những dòng được chấp nhận.
4. **Commit rõ ràng:** Ghi staging và xác nhận chunk thành công, hoặc ghi đầu ra cùng dấu xử lý trong một giao dịch.
5. **Khả năng replay:** Nếu crash sau ghi nhưng trước khi xác nhận, chạy lại chunk không cộng kết quả hai lần.
6. **Publish gate:** Chỉ đánh dấu batch hoàn tất khi các bất biến đối soát số dòng và kết quả PASS.

**BatchId** không phải businessStatus của từng đơn. **Chunk hoàn tất** cũng không có nghĩa mọi đơn trong chunk đã SHIPPED. Bản ghi được xử lý đúng có thể giữ businessStatus CREATED vì chưa có sự kiện PAY.

### Khi dữ liệu lỗi xuất hiện giữa batch

Giả sử dòng 605.000 có amount sai định dạng. Job không nên đơn giản tăng lastCommittedRow để bỏ qua mà không ghi lại lý do. Nếu hợp đồng cho skip bản ghi sai, hãy lưu quyết định **INVALID_AMOUNT** vào quarantine có metadata (file, row, batchId, ruleVersion), rồi mới công bố rằng dòng ấy đã được xử lý theo chính sách.

Ngược lại, lỗi tạm thời như database không phản hồi phải được retry/backoff và không nên bị ghi thành lỗi dữ liệu của khách hàng.

## 12. Streaming: Offset, event time, watermark và trạng thái cửa sổ

Một pipeline tính tổng thanh toán PAID trong cửa sổ 5 phút theo event time có thể lưu đồng thời:

| Thông tin | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Business state | Payment P01 = PAID | Sự thật nghiệp vụ của khoản thanh toán |
| Operator window state | (SP1, [09:00,09:05)) → sum=120.00 | Tổng các event đã được chấp nhận thuộc cửa sổ |
| Event time | 09:04:50 | Khi giao dịch phát sinh theo nguồn |
| Watermark | 09:06:00 | Tín hiệu tiến độ event time theo cấu hình |
| Source nextOffset | partition 0 → 105 | Vị trí tiếp theo khi resume |

Một event **phát sinh 09:04:50** nhưng được nhận lúc **09:06:10** vẫn thuộc **[09:00,09:05)** nếu nghiệp vụ dùng event time. Nó có thể nằm ở một offset lớn hơn event phát sinh 09:05:30; offset không xác định cửa sổ.

### Watermark không phải committed offset

**Watermark** dùng để đánh giá tiến độ thời gian sự kiện và kích hoạt/chốt cửa sổ theo chính sách. Nó **không bảo đảm tuyệt đối** nguồn đã gửi mọi sự kiện. **Committed offset** xác định tiến độ đọc một nguồn cụ thể, nhưng không chứng minh mọi cửa sổ event time đã đủ.

Một consumer có thể tăng offset rất nhanh nhưng watermark tăng chậm vì một partition hoặc nguồn khác bị chậm. Ngược lại, engine có thể xử lý nguồn idle theo chính sách watermark mà không cần có cùng số lượng bản ghi tăng tương ứng.

**Allowed lateness** quyết định mức chấp nhận các sự kiện đến muộn để sửa kết quả. **State TTL** quyết định giữ state bao lâu. Hai tham số này không nhất thiết bằng độ dài cửa sổ hoặc thời gian dedup.

### Provisional/final không phải CREATED/SHIPPED

- **Business finality:** Một trạng thái như SHIPPED hoặc CANCELLED theo quy tắc nghiệp vụ.
- **Window finality:** Một kết quả tổng hợp được chốt theo watermark, allowed lateness và chính sách correction.
- **Progress completeness:** Consumer đã đạt ranh giới nguồn/snapshot mong muốn với output đã commit.

Một khoản thanh toán có thể là PAID trong khi báo cáo cửa sổ của nó vẫn provisional. Một cửa sổ final vẫn có thể chứa những đơn CREATED nếu metric đang đếm đơn tạo mới, không phải thanh toán.

## 13. Grouping, join và aggregate phụ thuộc dữ liệu đã được áp đúng

Trong DATA_PROCESSING, pipeline thường có:

~~~mermaid
flowchart LR
    A["Input events"] --> B["Normalize + validate"]
    B --> C["Dedup + business transition"]
    C --> D["Join reference data"]
    D --> E["Group by product/window"]
    E --> F["Sum/count state"]
    F --> G["Upsert/publish"]
~~~

Một phép **sum** có tính kết hợp nhưng vẫn có thể sai nếu nguồn chứa replay. Ví dụ:

1. E01 ghi nhận payment 100.00, tổng tăng 100.00.
2. Worker crash sau ghi tổng nhưng trước khi commit offset.
3. E01 được đọc lại; nếu chỉ thực hiện total = total + amount, tổng tăng lên 200.00.

**Dedup theo event identity** và **ghi sink idempotent** là các bảo đảm riêng với tính kết hợp của phép gộp. GroupingBy(productId) không thay thế việc dedup.

Một mô hình key minh bạch:

~~~text
EventKey:      (sourceId, eventId)         -> dedup identity
BusinessKey:   (tenantId, paymentId)       -> nghiệp vụ
AggregateKey:  (productId, windowId)       -> window state
ProgressKey:   (topic, partition)          -> source position
~~~

### Khi có correction

Nếu payment P01 đổi từ 100.00 thành 90.00 theo một version hợp lệ, thay đổi tổng là:

\[
\Delta = 90-100=-10.
\]

Business state/amount có thể **giảm**, nhưng source progress vẫn tiến theo event correction mới. Không giảm offset để biểu diễn một khoản hoàn trả hoặc cập nhật số tiền.

Nếu dimension của một temporal JOIN đến muộn, số tiền có thể phải rút khỏi nhóm category cũ và thêm vào category mới, trong khi **event identity và progress** không đổi. Đó là correction của **projection/aggregate**, không phải một nguồn mới phải được đọc lại từ offset 0.

## 14. Phân tán: Source partitions và keyed state có thể không trùng

Trong hệ nhiều worker:

~~~mermaid
flowchart TB
    A["Log source partitions"] --> B["Read stage"]
    B --> C["Shuffle by orderId"]
    C --> D["Keyed order state"]
    C --> E["Dedup/operator state"]
    D --> F["Sink"]
    B --> G["Progress per source partition"]
    D --> H["Checkpoint"]
    E --> H
    G --> H
~~~

- **Source partition:** Quyết định vị trí offset, thứ tự ghi log cục bộ và cách đọc.
- **Keyed state partition:** Quyết định nơi xử lý các sự kiện cùng orderId hoặc cùng window key.
- **Worker:** Một tiến trình đang sở hữu phần việc; có thể đổi sau rebalance.
- **Checkpoint:** Chụp mapping operator state và source progress nhất quán để khôi phục sau restart.

Sau repartition, worker xử lý O1 có thể không phải worker đọc source partition ban đầu. Một rebalance **không phải một business transition**; O1 không được đổi từ PAID thành CREATED chỉ vì đổi worker.

### Hot key và backpressure

Nếu một order có hàng triệu bản cập nhật, keyed state của nó có thể thành **hot key**, làm một worker quá tải. Nếu downstream sink chậm, queue sẽ tăng; backpressure giới hạn tốc độ nguồn để bảo vệ bộ nhớ, nhưng làm tăng lag.

Đo riêng:

- Source lag theo partition.
- Input/output throughput và queue depth.
- State size theo key/window.
- Checkpoint duration và số lần thất bại.
- Sink delivery latency và retry.
- Business transition failures.

**Lag tăng không phải bằng chứng đơn hàng bị lỗi nghiệp vụ.** Nó chỉ báo pipeline chưa theo kịp; đánh giá đúng sai của order status cần biết version và tính đầy đủ dữ liệu nguồn đã áp dụng.

### Nhiều nguồn và join

Một hệ ghép Payment và Inventory có thể có hai tập offsets khác nhau. Khi Payment đã tới phiên bản mới nhưng Inventory chậm, join vẫn pending. Không thể coi “Payment topic đã đọc hết” là bằng chứng cả hai phía đã đầy đủ.

Khi cần materialize trạng thái theo event time, phải giữ reference version, watermark và cách xử lý late dimension riêng. Vị trí tiến độ của một nguồn không thay thế điều kiện đầy đủ của nguồn khác.

## 15. Phân loại lỗi: Không tăng tiến độ chỉ để thoát lỗi

| Tình huống | Business state | Progress | Hướng xử lý |
| --- | --- | --- | --- |
| Event hợp lệ | Apply transition | Tiến sau commit an toàn | Persist state/output |
| Replay y hệt | Không đổi | Có thể tiến sau xác nhận | Ghi duplicate counter |
| Thiếu trường quan trọng | Không apply | Chỉ tiến sau quarantine bền vững theo policy | INVALID_SCHEMA |
| Version nghiệp vụ bị thiếu | Chưa áp v3 nếu cần v2 | Tạm dừng/chờ theo policy | Pending hoặc repair |
| Transition không hợp lệ | Không tự ép trạng thái | Dừng/quarantine có lý do | REJECTED_TRANSITION |
| Sink tạm lỗi | Chưa xác nhận tác động | Không commit vượt ranh giới an toàn | Retry/backoff |
| Worker crash | Restore state checkpoint | Resume từ source position tương ứng | Replay và đối soát |
| Dedup state đã hết TTL | Có nguy cơ tính lặp | Progress vẫn có thể tiến | Rebuild hoặc idempotency bền vững |

Lỗi **dữ liệu** cần được phân biệt với lỗi **hạ tầng**. Ví dụ sai kiểu số có thể cách ly; timeout database cần retry, không đẩy vào INVALID_AMOUNT.

**Một quyết định bỏ qua cũng phải được xác nhận an toàn.** Nếu lệnh bị từ chối theo policy, lưu reason cùng source position và event identity ở dead-letter/quarantine trước khi advance progress; nếu không, hệ thống có thể tuyên bố đã hoàn tất mà không truy được bản ghi bị loại.

## 16. Bất biến kiểm chứng cả nghiệp vụ lẫn tiến độ

### 16.1. Đếm message so với event logic

Fixture có 7 bản tin, trong đó E04 được gửi lại một lần:

\[
N_{\mathrm{messages}} =
N_{\mathrm{logicalEvents}}+N_{\mathrm{replays}} = 6+1=7.
\]

Đối soát sự kiện logic không phải phép trừ offset với nhau; phải dựa vào identity và phạm vi dữ liệu được chốt.

### 16.2. Đếm trạng thái nghiệp vụ hiện hành

~~~text
O1 = SHIPPED, version=3
O2 = CREATED, version=1
O3 = PAID, version=2

ordersTotal = 3
CREATED = 1
PAID = 1
SHIPPED = 1
CANCELLED = 0
~~~

\[
N_{\mathrm{orders}} = \sum_{status}N_{\mathrm{ordersInStatus}} = 3.
\]

Replay không được làm tăng số order. PAY v2 chuyển O1 CREATED → PAID nhưng không tạo thêm một order. SHIP v3 chuyển tiếp từ PAID → SHIPPED, chứ không xóa lịch sử v2.

### 16.3. Progress của mỗi partition

~~~text
partition 0: offsets 0,1,2,3,4 => nextOffset=5
partition 1: offsets 0,1     => nextOffset=2
~~~

Với **riêng fixture liên tiếp từ offset 0**, có 5 + 2 = 7 bản tin. Không tổng quát hóa thành “cộng committed offsets bằng số message” cho log thật vì có offsets bắt đầu khác 0, compaction, retention, gaps hoặc phần log không thuộc phạm vi.

### 16.4. Replay/checkpoint phải khôi phục đúng

Với checkpoint **C** chứa cả state và vị trí cùng ruleVersion, nếu log còn đủ và sink có semantics đúng:

\[
\mathrm{apply}(\mathrm{restore}(C),\mathrm{eventsAfter}(C))
=
\mathrm{expectedFinalState}.
\]

Kiểm thử cần so ba loại thông tin: business state, operator/dedup state và source progress. Kiểm tra snapshot Java trong RAM chứng minh **logic mô phỏng**, không chứng minh một production sink có giao dịch.

### 16.5. Tình huống đối soát sai một phía

Một hệ thống có thể báo O1=SHIPPED đúng trước khi crash nhưng commit offset sai, dẫn tới mất các sự kiện của O2. Ngược lại, offsets có thể hoàn toàn chính xác trong log nhưng business state sai do thiếu chuyển trạng thái hoặc join nhầm phiên bản tham chiếu. Vì vậy cần **hai bộ assertion độc lập**, không chỉ một phép đo.

## 17. Bộ kiểm thử lỗi và tính nhất quán

| Test case | Kết quả cần có |
| --- | --- |
| CREATE O1 v1 | CREATED v1 |
| PAY O1 v2 | PAID v2 |
| SHIP O1 v3 | SHIPPED v3 |
| Replay PAY E04 ở offset mới | O1 không đổi; progress vẫn tăng nếu xác nhận an toàn |
| Cùng eventId nhưng payload khác | CONFLICT, không áp tùy tiện |
| SHIP v3 tới trước PAY v2 | Chặn/buffer/repair theo hợp đồng |
| Version v1 đến sau v3 | Không ghi đè trạng thái mới |
| O2 không có PAY khi đã đọc hết snapshot | O2 vẫn CREATED |
| Hai partition cùng offset số 0 | Không nhầm là một message |
| Checkpoint sau bốn event | Source positions {0=3, 1=1} |
| Xử lý hết bảy event | Source positions {0=5, 1=2} |
| Crash sau ghi state, trước commit offset | Replay không tạo tác động nghiệp vụ thứ hai |
| Commit offset trước khi ghi sink | Test phát hiện nguy cơ mất output |
| Quarantine event lỗi rồi skip | Có reason/source position bền vững |
| Late event thuộc cửa sổ cũ | Window xử lý theo policy, không dựa offset |
| Dedup TTL hết hạn | Có quy trình backfill/rebuild hoặc idempotency khác |
| Rebalance worker | Business state không đổi khi khôi phục |
| Source lag cao | Cảnh báo tiến độ, không đổi orderStatus |
| Batch không có bản ghi | Không tự sinh transition |
| Chạy lại bằng ruleVersion mới | Có version/rebuild, không trộn snapshot |

**Đừng chỉ test happy path.** Quan trọng nhất là thời điểm giữa ghi state và commit offset, xử lý bản replay sau restart, thiếu version, cập nhật reference đến muộn và sink từ chối ghi.

## 18. Metrics và dashboard nên tách theo nhiệm vụ

| Metric | Đo điều gì | Tránh nhầm với |
| --- | --- | --- |
| order_status_count{status} | Số order trong một trạng thái theo snapshot | Số sự kiện cùng loại đã nhận |
| source_next_offset{partition} | Vị trí nguồn theo semantics cụ thể | Business version của order |
| source_lag{partition} | Khoảng cách tới log end theo partition | Độ trễ event time |
| processed_attempts_total | Số lần thử xử lý, có cả retry | Số event logic duy nhất |
| applied_business_events_total | Số event nghiệp vụ được áp theo phạm vi commit | Số message nguồn |
| replay_events_total | Số bản phát lại | Số order |
| invalid_transitions_total | Số chuyển trạng thái không hợp lệ | Lỗi mạng hay sink |
| checkpoint_completed_total | Số checkpoint hoàn tất | Số đơn đã PAID |
| checkpoint_duration_seconds | Thời gian checkpoint | Event time window |
| sink_delivery_failures_total | Số lần ghi sink thất bại | Lỗi nghiệp vụ |
| watermark_lag_seconds | Tiến độ event time | Offset lag |
| pending_windows | Số cửa sổ chưa chốt | Số order chưa thanh toán |

Nhãn metrics nên có số lượng giá trị hữu hạn như status, stage, partition và reasonCode; không đặt eventId hoặc orderId của từng giao dịch làm nhãn metric gây cardinality cao. Chi tiết theo từng entity cần được lưu trong bảng/log có quyền truy cập và retention.

Nếu thấy nhiều đơn CREATED nhưng consumer lag gần 0, có thể đơn thật sự chưa thanh toán. Nếu lag rất lớn nhưng một đơn đã SHIPPED, đơn đó có thể hợp lệ trong khi dashboard tổng chưa mới. Cần so **business version nguồn**, **source snapshot/cutoff**, **committed output** và độ trễ trước khi kết luận.

## 19. Bài thực hành tăng dần

### Bài 1 — Vẽ ba bảng state

Từ 7 dòng ở phần 2, tính từng bước: ordersById, seenEventIds và nextOffsets. Giải thích vì sao một bản replay vẫn có vị trí nguồn mới nhưng không tạo business transition.

**Đạt khi:** Sau cùng có O1=SHIPPED, O2=CREATED, O3=PAID; 6 event logic, 1 replay, progress {0=5,1=2}.

### Bài 2 — Thử code Java

Chạy ví dụ và in snapshot sau từng event. Thêm một bản E04 cùng eventId nhưng khác kind/version ở offset tiếp theo.

**Đạt khi:** Được báo conflict; order không bị cập nhật và progress không nhảy qua lỗi nếu chưa được xử lý theo policy.

### Bài 3 — Thiếu business version

Cho SHIP v3 đến trước PAY v2. Thử một mô hình buffer chờ version, hoặc dùng snapshot after-image authoritative theo hợp đồng khác. So sánh cách xử lý.

**Đạt khi:** Không dùng source offset để sửa hoặc tự đoán version nghiệp vụ.

### Bài 4 — Batch có checkpoint theo chunk

Tạo 1.000 dòng và chia 10 chunk. Mô phỏng worker crash sau khi ghi chunk nhưng trước khi đánh dấu hoàn tất. Dùng khóa idempotent/replace chunk để chạy lại an toàn.

**Đạt khi:** Không bỏ sót hoặc tính lặp; tiến độ commit chỉ phản ánh những chunk có đầu ra đã được xác nhận.

### Bài 5 — Streaming với eventTime khác offset

Cho event phát sinh 09:04 nhưng đến sau event 09:05. Thiết kế window 5 phút, watermark, allowed lateness và dedup một bản replay.

**Đạt khi:** Event thuộc đúng window, replay không cộng thêm và business status không bị đồng nhất với finality của window.

### Bài 6 — Phân tán và phục hồi

Phân vùng theo orderId, mô phỏng rebalance sau checkpoint, một sink chậm và một worker crash. Kiểm chứng state ownership, backpressure, progress per partition và idempotent output.

**Đạt khi:** State cuối giống bản xử lý liên tục và có bằng chứng về nơi commit, không chỉ ảnh chụp RAM.

## 20. Checklist trước khi vận hành

- [ ] Phân biệt **business state**, **operator state** và **source progress**.
- [ ] Khóa thực thể, khóa event và progress key có phạm vi riêng được định nghĩa.
- [ ] Không dùng source offset thay business version hoặc eventTime.
- [ ] Không dùng businessStatus để suy ra vị trí resume.
- [ ] Biết chính xác semantics của fetched/processed/committed nextOffset.
- [ ] Có quy tắc transition, xử lý version thiếu, stale event và replay.
- [ ] Snapshot lưu state và source positions cùng ruleVersion/metadata.
- [ ] Sink có idempotent upsert hoặc giao dịch tương thích với checkpoint.
- [ ] Lỗi dữ liệu được quarantine có reason trước khi tiến cursor theo policy.
- [ ] Batch có snapshot/checksum, chunk commit, publish gate và replay an toàn.
- [ ] Streaming có event time, window, watermark, TTL và allowed lateness rõ ràng.
- [ ] Dedup state tồn tại đủ lâu hoặc có cơ chế khác cho replay/backfill.
- [ ] Rebalance phân tán chuyển state đúng khóa và đảm bảo ownership.
- [ ] Backpressure bảo vệ state/buffer, lag được đo theo từng source.
- [ ] Dashboard tách businessStatus khỏi lag/checkpoint/processing attempts.
- [ ] Kiểm thử crash trước/sau ghi state, trước/sau commit offset và sink lỗi.
- [ ] Đối soát số event logic, số thực thể, status counts và progress riêng.
- [ ] Không khẳng định exactly-once end-to-end nếu sink không có bảo đảm.
- [ ] Có quy trình rebuild khi ruleVersion hoặc dữ liệu tham chiếu đổi.
- [ ] Mỗi tuyên bố “đã hoàn tất” nêu rõ hoàn tất ở ranh giới nào.

**Điểm cốt lõi:** **Trạng thái nghiệp vụ** cho biết thực thể đang ở đâu trong quy trình kinh doanh; **vị trí tiến độ** cho biết pipeline đã xử lý và có thể đọc tiếp từ đâu; **operator state** chứa những dữ liệu trung gian giúp dedup, join, grouping, window và aggregation hoạt động. Trong DATA_PROCESSING, Java Collections và Stream API giúp minh họa các phép biến đổi; khi chạy batch, streaming và phân tán, phải phối hợp business version, state, offset, checkpoint, backpressure và sink để bảo đảm **kết quả nghiệp vụ đúng** mà vẫn **không mất hoặc tính lặp dữ liệu khi khôi phục**.


