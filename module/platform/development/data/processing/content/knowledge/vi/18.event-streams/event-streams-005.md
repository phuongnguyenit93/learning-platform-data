# Xử lý từng sự kiện và xử lý theo vi lô

> **Chương:** Luồng sự kiện  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **xử lý từng sự kiện (per-event/record-at-a-time)** và **xử lý theo vi lô (micro-batch)**, xác định điểm giống và khác về đơn vị lập lịch, thời điểm phát kết quả và cách ghi tiến trình.
2. Phân biệt **event**, **delivery**, **micro-batch thực thi**, **batch dữ liệu hữu hạn**, **cửa sổ event time** và **transaction batch**; không coi mọi ranh giới này là một.
3. Thiết kế pipeline nhận sự kiện đã chuẩn hóa, lọc, chống trùng, tổng hợp theo khóa và xử lý sự kiện đến muộn với **state tồn tại qua nhiều vi lô**.
4. Viết ví dụ **Java 17 với Collections/Stream API** mô phỏng xử lý từng event và theo chunk, từ cùng dữ liệu cho **kết quả logic tương đương**.
5. Đánh giá đánh đổi giữa **độ trễ, throughput, overhead, bộ nhớ, kích thước vi lô và số sự kiện đang chờ**; áp dụng backpressure khi tải đến vượt khả năng xử lý.
6. Mô tả **offset, checkpoint, commit, idempotency, replay và exactly-once end-to-end**, phân biệt bảo đảm nội bộ của engine với bảo đảm ở sink.
7. Lập chính sách **event time, watermark, allowed lateness, window state, revision và correction** cho cả hai kiểu xử lý.
8. Kiểm thử số bản ghi, tổng tiền, trạng thái qua ranh giới vi lô, duplicate, out-of-order, crash/restart, thay đổi số worker và dữ liệu tham chiếu.

## 2. Bài toán xuyên suốt: dòng sự kiện thanh toán

Một dịch vụ thanh toán phát các sự kiện theo thời gian. Consumer DATA_PROCESSING cần:

- Validate và chuẩn hóa về bản ghi có kiểu.
- Chỉ giữ `CAPTURED` với đơn vị `VND` để tính tổng tiền đã thu; `FAILED` không phải một khoản đã thu.
- Nhận diện một `eventId` phát lại để không cộng hai lần.
- Tổng hợp theo khóa `(accountId, minuteStartUtc)` dựa trên **thời điểm nghiệp vụ xảy ra**.
- Phát các thay đổi kết quả và lưu trạng thái để có thể khôi phục.

Dữ liệu nhận theo **thứ tự đến consumer**, không nhất thiết theo `occurredAt`:

| Thứ tự nhận | eventId | accountId | eventType | occurredAt (UTC) | amountVnd |
| ---: | --- | --- | --- | --- | ---: |
| 1 | EVT-01 | A | CAPTURED | 10:00:05 | 100000 |
| 2 | EVT-02 | A | CAPTURED | 10:00:40 | 50000 |
| 3 | EVT-03 | B | CAPTURED | 10:00:55 | 70000 |
| 4 | EVT-02 | A | CAPTURED | 10:00:40 | 50000 |
| 5 | EVT-04 | A | FAILED | 10:01:10 | 25000 |
| 6 | EVT-05 | A | CAPTURED | 10:01:02 | 30000 |
| 7 | EVT-06 | B | CAPTURED | 10:00:58 | 20000 |
| 8 | EVT-07 | B | CAPTURED | 10:01:15 | 40000 |

Tất cả timestamps thuộc **ngày 29/11/2026 theo UTC** trong ví dụ. Bản ở vị trí 4 là **delivery lặp** của EVT-02, không phải giao dịch mới. EVT-06 đến sau một bản ghi thuộc phút 10:01 nhưng thực tế xảy ra **phút 10:00**.

Nếu quy tắc dedup là **mỗi eventId CAPTURED chỉ đóng góp một lần**, kết quả mong đợi:

| Khóa nhóm | Số sự kiện CAPTURED phân biệt | Tổng VND |
| --- | ---: | ---: |
| A / 10:00 | 2 | 150000 |
| A / 10:01 | 1 | 30000 |
| B / 10:00 | 2 | 90000 |
| B / 10:01 | 1 | 40000 |
| **Tổng** | **6** | **310000** |

Đối soát:

\[
100000+50000+70000+30000+20000+40000
=310000\ \text{VND}.
\]

Dữ liệu nguồn có **8 deliveries**, gồm **7 deliveries CAPTURED**, **1 FAILED** và **1 delivery CAPTURED bị trùng**. Mọi kiểu xử lý đáp ứng cùng hợp đồng phải cho sáu đóng góp CAPTURED và tổng **310000 VND**, dù cách lập lịch/ghi đích khác nhau.

**Câu hỏi trọng tâm:** consumer nên nhận rồi xử lý **từng event ngay**, hay gom nhiều event thành **vi lô** trước khi thực thi? Lựa chọn đó **không được làm thay đổi nghĩa của dữ liệu**.

## 3. Xử lý từng sự kiện là gì?

### 3.1. Đơn vị xử lý

Với **per-event processing**, khi một event đến hoặc được poll từ nguồn, hệ thống có thể lập tức áp dụng các bước:

~~~text
Nhận 1 event
  -> parse/validate
  -> normalize
  -> filter/routing
  -> dedup theo eventId
  -> cập nhật keyed state
  -> phát update hoặc đánh dấu sẵn sàng xuất
~~~

Một phép biến đổi không trạng thái như `normalize(event)` thường cho kết quả ngay sau bản ghi đó. Một phép có trạng thái như `sumByAccountAndMinute` có thể phát **giá trị tổng mới** của nhóm sau khi nhận event, hoặc giữ tới một trigger khác.

**Xử lý từng event không nhất thiết có nghĩa ghi một request tới database cho mỗi event.** Pipeline có thể xử lý từng bản ghi nhưng **batch I/O**, commit checkpoint theo chu kỳ hoặc gom các cập nhật sink để giảm overhead. “Đơn vị xử lý logic” và “đơn vị ghi vật lý” là hai lựa chọn khác nhau.

### 3.2. Ưu điểm

- Có khả năng **phản ứng nhanh** với sự kiện: cảnh báo gian lận, trạng thái đơn hàng, thiết bị IoT, dashboard gần thời gian thực.
- Các bước `map`/`filter` thuần có thể xử lý ngay, không cần đợi lô đầy hoặc đến tick kế tiếp.
- Stateful processing có thể cập nhật khóa liên quan ngay khi có event hợp lệ; thích hợp với logic timer/CEP hoặc join yêu cầu phản hồi sớm.
- Có thể kiểm soát backpressure theo **bản ghi/partition**, tùy engine và nguồn.

### 3.3. Đánh đổi

- Nếu thực hiện một lần RPC, một transaction và một lần flush cho **mỗi event**, overhead CPU/network/disk có thể cao.
- Nhiều output update liên tục có thể tạo tải cao ở sink và downstream.
- State và timer vẫn phải được quản lý bền vững; xử lý từng event **không đồng nghĩa không giữ trạng thái**.
- Khi consumer chậm hơn nguồn, queue vẫn có thể tăng; việc xử lý “ngay” chỉ có ý nghĩa khi **có đủ năng lực và độ trễ ổn định**.

Ví dụ A/10:00 sau EVT-01 có tổng tạm **100000 VND**, sau EVT-02 là **150000 VND**. Nếu phát cả hai lần, consumer phải hiểu đó là **hai phiên bản tổng của cùng khóa**, không được cộng `100000+150000` như hai khoản giao dịch độc lập.

## 4. Xử lý theo vi lô là gì?

### 4.1. Gom một tập nhỏ trước khi thực thi

Với **micro-batch processing**, nguồn liên tục được đọc nhưng hệ thống tạo các **lô nhỏ** theo thời gian, số bản ghi hoặc ngưỡng khác. Mỗi lô trải qua một lượt thực thi, có thể tạo output/commit sau khi xử lý lô.

~~~text
Poll liên tục / đọc một vùng dữ liệu mới
  -> tạo micro-batch B1
  -> transform / join / aggregate với state hiện hành
  -> ghi output và đánh dấu tiến trình B1

  -> tạo micro-batch B2
  -> dùng tiếp state sau B1
  -> ghi output và tiến trình B2
~~~

Vi lô có thể được kích hoạt theo:

- **Thời gian:** ví dụ cố gắng lập lịch mỗi 200 ms hoặc 2 giây, tùy engine.
- **Số phần tử:** ví dụ khi đã có 1.000 event.
- **Giới hạn byte/tài nguyên:** dừng lấy thêm khi buffer đạt ngưỡng.
- **Kết hợp các ngưỡng:** đủ số event **hoặc** hết thời gian chờ, giúp tránh lô chờ mãi khi lưu lượng thấp.

**Không phải engine nào cũng triển khai tất cả các kiểu trigger; cú pháp và commit semantics phải tra theo hệ thống thực tế.**

### 4.2. Chia ví dụ thành vi lô kích thước tối đa 3

Với tám deliveries ở mục 2, ta có thể mô phỏng:

| Vi lô | Deliveries | CAPTURED mới | CAPTURED lặp | FAILED |
| --- | --- | ---: | ---: | ---: |
| B1 | EVT-01, EVT-02, EVT-03 | 3 | 0 | 0 |
| B2 | EVT-02 (lặp), EVT-04, EVT-05 | 1 | 1 | 1 |
| B3 | EVT-06, EVT-07 | 2 | 0 | 0 |
| **Tổng** | **8** | **6** | **1** | **1** |

Các tổng đóng góp mới theo vi lô:

~~~text
B1: 100000 + 50000 + 70000 = 220000
B2: 30000                    =  30000
B3: 20000 + 40000            =  60000
--------------------------------------
Toàn run                         310000 VND
~~~

**Quan trọng:** đây là **vi lô theo số deliveries** cho mục đích học tập. Trong hệ thống thực, trigger theo thời gian có thể tạo kích thước B1/B2/B3 khác nhau. Kết quả KPI **không nên phụ thuộc** sự kiện bị chia vào lô nào.

### 4.3. Một nhóm có thể kéo dài qua nhiều vi lô

Khóa `(B,10:00)` nhận EVT-03 trong **B1** (+70000), rồi EVT-06 trong **B3** (+20000). Tổng cuối là **90000**.

Nếu mỗi micro-batch `GROUP BY` rồi publish hai kết quả **70000** và **20000** mà consumer coi cả hai là hai tổng cuối độc lập, báo cáo có thể sai. Cần biết output là:

- **Delta**: cộng 70000 rồi +20000, kèm ID để tránh cộng lặp.
- **Upsert total**: B1 công bố 70000, B3 **thay thế** bằng 90000.
- **Finalized window**: chờ cửa sổ được chốt theo event-time policy rồi mới phát một kết quả cuối, nếu nghiệp vụ cho phép.

Đó là ba **chế độ output khác nhau**; không được dùng lẫn.

## 5. Phân biệt những loại ranh giới thường bị nhầm

| Khái niệm | Định nghĩa | Tác động |
| --- | --- | --- |
| **Event** | Một thay đổi/thông báo nghiệp vụ với ID/kiểu/timestamp | Đơn vị dữ liệu logic |
| **Delivery** | Một lần event được giao cho consumer | Một event có thể được giao nhiều lần |
| **Per-event operation** | Một lời gọi xử lý trên một delivery | Có thể cập nhật state và tạo output |
| **Micro-batch** | Một nhóm deliveries được thực thi trong một lần/tick | Đơn vị lập lịch/tài nguyên/tiến trình |
| **Window event time** | Tập sự kiện thuộc một khoảng thời gian nghiệp vụ | Đơn vị tính KPI/tổng hợp theo thời gian |
| **Batch hữu hạn** | Phạm vi dữ liệu đã chốt với điểm kết thúc | Có thể đọc lại/tái tính toàn bộ |
| **Chunk trong RAM** | Tối đa C record giữ cùng lúc để tối ưu bộ nhớ | Không tự quy định commit/window |
| **Transaction batch** | Nhiều ghi đích được commit theo một giao dịch | Atomicity tùy sink/giao thức |

**Một vi lô không phải một cửa sổ event time.**

Ví dụ B3 có EVT-06 xảy ra phút 10:00 và EVT-07 phút 10:01, nên **cùng vi lô nhưng khác cửa sổ nghiệp vụ**. Ngược lại, EVT-03 ở B1 và EVT-06 ở B3 thuộc **cùng cửa sổ B/10:00**.

Nếu dùng “thời điểm vi lô bắt đầu” thay cho `occurredAt` để gán nhóm, kết quả sẽ phụ thuộc scheduler hoặc lúc hệ thống bận, không còn là KPI “phút xảy ra thanh toán”.

## 6. Kiến trúc và mô hình lập lịch

### 6.1. Hai nhánh thực thi trên cùng một hợp đồng

~~~mermaid
flowchart TB
    S["Broker / event log"] --> N["Parse + validate + normalize"]
    N --> X{"Chiến lược thực thi"}
    X --> E["Per-event: xử lý từng delivery"]
    X --> B["Micro-batch: lấy lô bounded"]
    E --> K["Keyed dedup + window aggregate state"]
    B --> K
    K --> W["Output delta / upsert / finalized"]
    W --> C["Sink + commit/checkpoint"]
    N --> Q["Quarantine dữ liệu lỗi theo contract"]
~~~

Cả hai nhánh **phải dùng cùng chuẩn hóa khóa, quy tắc lọc, dedup, event time và business revision** nếu muốn so kết quả. Khác biệt được quan sát chủ yếu ở **đơn vị thực thi, lịch phát/ghi, overhead và độ trễ**.

### 6.2. Per-event không loại trừ batching ở sink

Một engine xử lý từng event có thể duy trì keyed state và đồng thời gom các thao tác ghi sink:

~~~text
E1 -> update state -> enqueue upsert
E2 -> update state -> enqueue upsert
E3 -> update state -> enqueue upsert
                         |
                         v
                 ghi 3 upsert một lần
~~~

Nếu ba upsert cùng một khóa, sink có thể chỉ cần **phiên bản cuối** theo chính sách, nhưng phải cẩn thận với consumer cần thấy từng thay đổi hoặc side effects. Chẳng hạn, phát “tổng mới = 150000” có thể thay thế “tổng trước = 100000”, không được làm mất sự kiện gốc nếu downstream là nhật ký kiểm toán từng khoản.

### 6.3. Micro-batch không loại trừ xử lý từng record bên trong

Một vi lô thường vẫn thực thi `map`, `filter` và `flatMap` **trên từng bản ghi** của lô. Nó có thể sử dụng vectorization, batch I/O hoặc parallel partition để tối ưu. Vì vậy hai cách không phải đối lập tuyệt đối ở mọi tầng.

**Đơn vị commit/checkpoint** cũng không nhất thiết trùng chính xác với micro-batch: điều này phụ thuộc engine, nguồn, hạ tầng đích và cấu hình transaction.

## 7. Hợp đồng sự kiện và trạng thái

### 7.1. Schema canonical

Một event được đưa vào bước nghiệp vụ nên có tối thiểu:

| Field | Ý nghĩa | Kiểm tra |
| --- | --- | --- |
| `eventId` | ID định danh sự kiện, không phải mỗi delivery | Không rỗng; uniqueness theo phạm vi nguồn |
| `accountId` | Khóa tài khoản | Hợp lệ theo namespace/tenant |
| `eventType` | `CAPTURED`, `FAILED` hoặc loại đã định nghĩa | Không tự chấp nhận giá trị lạ |
| `occurredAt` | Event time của nguồn | Parse có timezone/offset rõ |
| `amountVnd` | Số tiền VND nguyên, trong miền contract | Kiểm tra overflow/range |
| `sourcePartition`/`sourceOffset` | Vị trí giao nhận từ broker | Dùng theo quy tắc thứ tự của nguồn |
| `schemaVersion` | Phiên bản cấu trúc/ngữ nghĩa event | Chuyển đổi về canonical đúng |

Ví dụ chỉ xử lý `CAPTURED` để tính KPI; `FAILED` có thể vẫn được chuyển sang nhánh giám sát riêng. **Không đồng nhất eventId với offset**: một event nghiệp vụ có thể được giao lại, hoặc xuất qua nhiều nguồn, trong khi offset mô tả vị trí của **bản ghi vật lý trong một phân vùng log**.

### 7.2. State để dedup và aggregate

Một pipeline có thể có:

~~~text
dedupState[eventId] = normalized event fingerprint / revision
aggregateState[(accountId, minuteStartUtc)] =
    (count, totalVnd, outputRevision)
~~~

Khi nhận CAPTURED hợp lệ:

1. Kiểm tra event ID có tồn tại trong dedup state không.
2. Nếu cùng ID và cùng nội dung, coi là delivery lặp và **không cộng lại**.
3. Nếu cùng ID nhưng nội dung mâu thuẫn, báo conflict; không tự xem là UPDATE hợp lệ.
4. Nếu mới, tạo khóa theo `eventTime`, cập nhật count/sum và ghi nhận ID đã áp dụng **trong cùng ranh giới khôi phục**.
5. Phát output theo định dạng delta/upsert/final mà consumer hiểu.

Để xử lý **UPDATE/DELETE/compensating events**, cần phân biệt `eventId` và `paymentId/revision`, cùng before/after hoặc đóng góp cũ. Mô hình “mỗi eventId CAPTURED mới cộng tiền” chỉ đúng trong **giả định append-only đã xác nhận**.

### 7.3. State xuyên vi lô

Một lỗi thường gặp:

~~~text
B1 có EVT-03: B/10:00 += 70000
B2 không có B/10:00
B3 có EVT-06: B/10:00 += 20000

SAI: tạo lại map rỗng cho mỗi lô rồi coi mỗi map là tổng cuối.
ĐÚNG: giữ/restore state của B/10:00 và cập nhật thành 90000,
      hoặc merge các partial aggregates đúng contract.
~~~

Trong ví dụ Java mục 8, `Processor` giữ nguyên qua mọi vi lô. Ngoài JVM thật, state cần bền vững và được phân vùng/khôi phục nhất quán với source progress.

## 8. Java 17: so sánh hai cách từ cùng một tập deliveries

### 8.1. Phạm vi demo

Chương trình Java 17 dưới đây cố tình **không dùng broker hay framework streaming**. Nó nhận một `List<Event>` hữu hạn để mô phỏng cùng một thứ tự deliveries và áp dụng hai cách:

- **Per-event:** gọi `accept(event)` riêng cho mỗi delivery.
- **Micro-batch:** chia deliveries thành nhóm kích thước tối đa 3 rồi gọi `accept` cho từng event **bên trong lô**, giữ cùng `Processor` qua các lô.
- Sau cùng so **toàn bộ các nhóm**, count, sum và số duplicate; phân biệt lịch phát báo cáo với ngữ nghĩa kết quả.

Một số giả định: tất cả bản ghi đã chuẩn hóa về `Instant`; eventId duy nhất trong tập CAPTURED trừ các lần giao lại chính bản ghi; không có update/delete/chargeback; không chốt/evict state; xử lý tuần tự. Ví dụ **không triển khai checkpoint, watermark hay exactly-once của broker/sink**.

### 8.2. Code Java 17 đầy đủ

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class PerEventVsMicroBatchExample {

    enum EventType { CAPTURED, FAILED }

    enum Outcome { ACCEPTED, DUPLICATE, FILTERED }

    record Event(
        String eventId,
        String accountId,
        EventType type,
        Instant occurredAt,
        long amountVnd
    ) {
        Event {
            if (eventId == null || eventId.isBlank()
                    || accountId == null || accountId.isBlank()
                    || type == null || occurredAt == null
                    || amountVnd < 0
                    || (type == EventType.CAPTURED && amountVnd == 0)) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    record GroupKey(
        String accountId,
        Instant minuteStartUtc
    ) {}

    record Aggregate(long count, long totalVnd) {}

    static final class Processor {
        private final Map<String, Event> seenCaptured =
            new HashMap<>();

        private final Map<GroupKey, Aggregate> groups =
            new HashMap<>();

        Outcome accept(Event event) {
            if (event.type() != EventType.CAPTURED) {
                return Outcome.FILTERED;
            }

            Event previous = seenCaptured.get(event.eventId());
            if (previous != null) {
                if (!previous.equals(event)) {
                    throw new IllegalStateException(
                        "Conflicting eventId: " + event.eventId()
                    );
                }
                return Outcome.DUPLICATE;
            }

            GroupKey key = new GroupKey(
                event.accountId(),
                event.occurredAt().truncatedTo(ChronoUnit.MINUTES)
            );

            Aggregate before = groups.getOrDefault(
                key, new Aggregate(0L, 0L)
            );

            Aggregate after = new Aggregate(
                Math.addExact(before.count(), 1L),
                Math.addExact(before.totalVnd(), event.amountVnd())
            );

            // Chỉ minh họa một JVM, một thread.
            seenCaptured.put(event.eventId(), event);
            groups.put(key, after);
            return Outcome.ACCEPTED;
        }

        Map<GroupKey, Aggregate> snapshot() {
            return Map.copyOf(groups);
        }

        long uniqueCaptured() {
            return seenCaptured.size();
        }

        long totalVnd() {
            return groups.values().stream()
                .mapToLong(Aggregate::totalVnd)
                .reduce(0L, Math::addExact);
        }

        String display() {
            return groups.entrySet().stream()
                .sorted(
                    Comparator.comparing(
                        (Map.Entry<GroupKey, Aggregate> e) ->
                            e.getKey().accountId()
                    ).thenComparing(
                        e -> e.getKey().minuteStartUtc()
                    )
                )
                .map(e ->
                    e.getKey().accountId() + "@"
                    + e.getKey().minuteStartUtc()
                    + "=" + e.getValue().count()
                    + "/" + e.getValue().totalVnd()
                )
                .collect(Collectors.joining(", "));
        }
    }

    static List<Event> deliveries() {
        return List.of(
            new Event(
                "EVT-01", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:00:05Z"), 100_000L
            ),
            new Event(
                "EVT-02", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:00:40Z"), 50_000L
            ),
            new Event(
                "EVT-03", "B", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:00:55Z"), 70_000L
            ),
            // Delivery lặp của EVT-02.
            new Event(
                "EVT-02", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:00:40Z"), 50_000L
            ),
            new Event(
                "EVT-04", "A", EventType.FAILED,
                Instant.parse("2026-11-29T10:01:10Z"), 25_000L
            ),
            new Event(
                "EVT-05", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:01:02Z"), 30_000L
            ),
            // Event time phút 10:00, đến sau phút 10:01.
            new Event(
                "EVT-06", "B", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:00:58Z"), 20_000L
            ),
            new Event(
                "EVT-07", "B", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:01:15Z"), 40_000L
            )
        );
    }

    public static void main(String[] args) {
        List<Event> source = deliveries();

        // Phương án 1: xử lý từng delivery.
        Processor perEvent = new Processor();
        long perEventDuplicates = 0L;
        long perEventFiltered = 0L;

        for (Event event : source) {
            Outcome result = perEvent.accept(event);
            if (result == Outcome.DUPLICATE) {
                perEventDuplicates++;
            } else if (result == Outcome.FILTERED) {
                perEventFiltered++;
            }
        }

        // Phương án 2: micro-batch tối đa 3 deliveries.
        Processor microBatch = new Processor();
        final int batchSize = 3;

        int batchNumber = 0;
        long totalDuplicates = 0L;
        long totalFiltered = 0L;

        for (int from = 0; from < source.size();
                from += batchSize) {
            int to = Math.min(from + batchSize, source.size());
            List<Event> batch = source.subList(from, to);

            long accepted = 0L;
            long duplicate = 0L;
            long filtered = 0L;

            for (Event event : batch) {
                Outcome result = microBatch.accept(event);
                switch (result) {
                    case ACCEPTED -> accepted++;
                    case DUPLICATE -> duplicate++;
                    case FILTERED -> filtered++;
                }
            }

            totalDuplicates += duplicate;
            totalFiltered += filtered;
            batchNumber++;

            System.out.printf(
                "B%d size=%d accepted=%d duplicate=%d filtered=%d%n",
                batchNumber, batch.size(),
                accepted, duplicate, filtered
            );
        }

        if (!perEvent.snapshot().equals(microBatch.snapshot())
                || perEvent.uniqueCaptured()
                   != microBatch.uniqueCaptured()
                || perEventDuplicates != totalDuplicates
                || perEventFiltered != totalFiltered) {
            throw new AssertionError(
                "Per-event and micro-batch results differ"
            );
        }

        System.out.println(
            "Deliveries=" + source.size()
                + ", uniqueCaptured=" + microBatch.uniqueCaptured()
                + ", duplicate=" + totalDuplicates
                + ", filtered=" + totalFiltered
        );
        System.out.println(
            "Groups: " + microBatch.display()
        );
        System.out.println(
            "TotalVnd=" + microBatch.totalVnd()
        );
        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

Kết quả dự kiến:

~~~text
B1 size=3 accepted=3 duplicate=0 filtered=0
B2 size=3 accepted=1 duplicate=1 filtered=1
B3 size=2 accepted=2 duplicate=0 filtered=0
Deliveries=8, uniqueCaptured=6, duplicate=1, filtered=1
Groups: A@2026-11-29T10:00:00Z=2/150000, A@2026-11-29T10:01:00Z=1/30000, B@2026-11-29T10:00:00Z=2/90000, B@2026-11-29T10:01:00Z=1/40000
TotalVnd=310000
RECONCILIATION=PASS
~~~

### 8.3. Bài học từ code

- `Processor.accept` giữ **state theo eventId** và **state theo GroupKey**, không phải một hàm `map` thuần.
- Khi chạy per-event, state được cập nhật sau **từng delivery**.
- Khi chạy micro-batch, cùng `Processor` được dùng cho B1, B2 và B3. Vì thế nhóm B/10:00 nhận đóng góp của **hai vi lô khác nhau**.
- Bản EVT-02 lặp ở B2 được dedup dựa vào thông tin đã ghi ở B1: **dedup không thể chỉ tồn tại trong phạm vi một vi lô** nếu nguồn có replay xuyên lô.
- EVT-06 ở B3 vẫn thuộc phút 10:00 theo `occurredAt`; không bị đưa vào phút 10:01 vì đến muộn so với một bản ghi khác.
- `Map.copyOf(groups)` cung cấp ảnh nhìn logic để so sánh; **không phải checkpoint bền vững**.
- Một `List<Event>` hữu hạn được sử dụng để **mô phỏng** và kiểm chứng. Hệ thống streaming thực không nên nạp toàn bộ topic/log vào `List`.
- `Math.addExact` giúp phát hiện overflow khi cộng số nguyên; nguồn phải bảo đảm đơn vị tiền và miền giá trị.
- Không có producer/consumer đa luồng hay commit offset trong demo. Việc cả hai map bằng nhau chỉ chứng minh **ngữ nghĩa logic trên dữ liệu mẫu**, chưa chứng minh exactly-once trong production.

### 8.4. Chunk theo số lượng khác vi lô theo thời gian

Vòng `from += batchSize` trên một danh sách mô phỏng **gom tối đa ba deliveries**, không mô phỏng thực tế một engine lập lịch mỗi 200 ms. Engine thực có thể có:

~~~text
batchMaxEvents = 1000
triggerInterval = 200 milliseconds

Nếu batch đủ 1000 trước thời hạn:
    dispatch hoặc tiếp tục theo scheduler đã định nghĩa
Nếu đến hạn mà chỉ có 12 events:
    dispatch 12 events nếu policy cho phép
Nếu không có sự kiện:
    xử lý lô rỗng hoặc bỏ trigger tùy engine
~~~

**Đây là mã giả về chính sách, không phải API chuẩn.** Kích thước và thời điểm commit thực tế còn phụ thuộc backlog, giới hạn nguồn, số partition và engine.

## 9. So sánh độ trễ, throughput và tài nguyên

### 9.1. Độ trễ end-to-end

Độ trễ từ khi xảy ra sự kiện tới khi consumer quan sát kết quả có thể tách:

\[
L_{\text{e2e}}
=L_{\text{source}}+L_{\text{queue}}
+L_{\text{scheduler}}+L_{\text{compute}}
+L_{\text{sink/visibility}}.
\]

Không phải hệ nào cũng có các thành phần đúng như công thức; đây là mô hình để đo.

Với per-event, thường không cần chờ **đến trigger gom vi lô**, nhưng vẫn chờ queue, scheduling CPU, checkpoint/output và sink.

Với micro-batch có tick lý tưởng **200 ms**, một event đến ngẫu nhiên trong chu kỳ có thể phải đợi **từ gần 0 tới gần 200 ms** trước khi lô bắt đầu; dưới giả định đến đều, không backlog, thời gian chờ trung bình vì tick xấp xỉ **100 ms**. Đây chỉ là **ví dụ lý tưởng**, không phải SLA hoặc độ trễ thực của mọi engine. Lô xử lý lâu hơn chu kỳ, sink chậm hoặc watermark window có thể khiến latency lớn hơn nhiều.

### 9.2. Throughput và overhead

Giả sử một lần ghi sink mất overhead cố định `h` cộng thời gian theo mỗi record. Nếu viết một request cho mỗi event, hệ thống chịu overhead này **N lần**. Nếu ghi theo nhóm B record, số lần overhead giảm gần \(N/B\), khi sink hỗ trợ batching phù hợp.

Tuy nhiên:

- Vi lô quá lớn có thể làm tăng **peak memory và GC**, chậm phát kết quả.
- Một số engine per-event cũng **batch network/storage I/O** để đạt throughput tốt.
- Vi lô quá nhỏ có thể tốn nhiều **scheduling/checkpoint/transaction metadata**.
- Nếu keyed state lớn hoặc join nặng, chi phí tính toán và lưu state có thể trội hơn chi phí lập lịch.
- Batch lớn không tự khắc phục **hot key, partition skew, sink quota hoặc network bottleneck**.

### 9.3. Bảng so sánh thực dụng

| Tiêu chí | Per-event | Micro-batch |
| --- | --- | --- |
| **Đơn vị lập lịch chủ đạo** | Một event được đẩy qua operator | Một nhóm events trong mỗi tick/lần chạy |
| **Thời gian chờ gom lô** | Thường không cần | Có thể thêm độ trễ trigger |
| **Overhead mỗi sự kiện** | Có thể cao nếu I/O/commit từng event | Có thể amortize qua lô |
| **Batching I/O** | Vẫn có thể làm | Thường là cơ hội thiết kế rõ |
| **State theo khóa** | Có | Có, tồn tại xuyên các vi lô |
| **Cửa sổ event time** | Hỗ trợ nếu engine phù hợp | Hỗ trợ nếu engine phù hợp |
| **Checkpoint/transaction** | Theo engine và sink | Theo engine và sink; không tự đảm bảo atomic |
| **Late events** | Cần chính sách | Cần chính sách tương tự |
| **Peak memory** | Phụ thuộc queue/state/engine | Phụ thuộc queue/state + batch in-flight |
| **Dữ liệu tăng đột biến** | Cần backpressure/scale | Cần giới hạn lô/backpressure/scale |
| **Tính tái lập** | Phụ thuộc nguồn, state, rule version | Cũng phụ thuộc các yếu tố đó |

**Không có phương án thắng tuyệt đối.** Với cảnh báo cần phản hồi nhanh và stateful per-key, per-event thường có lợi về độ trễ. Với khối lượng lớn cần amortize I/O và có thể chịu độ trễ theo nhịp, micro-batch thường là lựa chọn đáng cân nhắc. Cần benchmark **end-to-end**, không chỉ tốc độ `map`.

## 10. Event time, watermark và xử lý dữ liệu muộn

### 10.1. Ba đồng hồ khác nhau

- **Event time:** thời điểm xảy ra nghiệp vụ trong payload, ví dụ EVT-06 là **10:00:58 UTC**.
- **Ingestion time:** thời điểm broker/hệ thống nhận event.
- **Processing time:** thời điểm operator thực sự xử lý event.

Nếu KPI “tổng thanh toán trong từng phút xảy ra”, dùng **event time** để tạo `minuteStartUtc`. Nếu KPI “bao nhiêu message consumer xử lý trong phút này”, processing time có thể phù hợp. Không dùng một thời điểm thay cho thời điểm kia mà không định nghĩa yêu cầu.

### 10.2. Tại sao EVT-06 có thể sửa cửa sổ cũ?

Giả sử bảng tổng `B/10:00` sau EVT-03 đã có 70000 VND. EVT-06 đến sau nhưng `occurredAt=10:00:58Z`, nên tổng đúng thành **90000 VND**.

Nếu engine đã phát tổng tạm 70000, nó có thể:

1. **Upsert** bản mới 90000 với output revision tăng.
2. Phát một **delta +20000** có idempotency key.
3. Chưa phát kết quả cuối và chờ policy **event-time window**.
4. Nếu window đã đóng ngoài hạn, đưa vào **correction/backfill/quarantine** theo hợp đồng.

Không được tự đưa EVT-06 vào phút 10:01 chỉ vì nó nằm trong B3 sau một event phút 10:01.

### 10.3. Watermark không phải ranh giới vi lô

Watermark là cơ chế ước lượng tiến triển **event time** để engine quản lý timer/window và state retention. Một engine có thể cập nhật watermark sau nhiều events, qua vi lô hoặc theo cơ chế riêng. **Watermark không chứng minh tuyệt đối rằng sẽ không còn sự kiện cũ đến**.

Một vi lô kết thúc **không** đồng nghĩa cửa sổ phút đó đã kết thúc. Vi lô mới vẫn có thể chứa event thuộc một phút trước.

### 10.4. Allowed lateness và vòng đời state

Cần chốt:

- Window là **tumbling/sliding/session** hay một mốc nhóm tự định nghĩa?
- Watermark được tính từ partition nào, xử lý **idle partition** thế nào?
- Kết quả là **early/provisional**, **updated** hay **final**?
- Cho phép event đến trễ bao lâu, tính theo gì?
- Khi nào có thể evict keyed/window state?
- Sau khi state đã evict, có correction/backfill không?
- Dedup horizon có dài đủ cho các event có thể replay không?

Nếu giữ aggregate state **2 giờ** nhưng dedup event ID chỉ **10 phút**, một delivery lặp sau 30 phút có thể bị **cộng thêm** vào tổng đang tồn tại. Thời hạn giữ hai loại state phải nhất quán với replay contract.

## 11. Offset, checkpoint, commit và replay

### 11.1. Xử lý thành công chưa có nghĩa đã commit

Một hệ event streaming thường có ít nhất ba dòng trạng thái:

~~~text
(1) Consumer đã đọc tới source partition/offset nào?
(2) Keyed state/dedup state đã áp dụng tới mốc nào?
(3) Sink đã công bố phiên bản output nào?
~~~

Với per-event hay micro-batch, nếu ba phần **không có một ranh giới khôi phục nhất quán**, cùng event có thể bị bỏ sót hoặc tính hai lần.

Ví dụ:

~~~text
Đọc EVT-02
Áp dụng vào tổng: +50000
Ghi output
Crash trước khi commit offset
Restart: broker giao lại EVT-02
~~~

Nếu dedup state không được khôi phục và sink chỉ append lệnh “cộng thêm 50000”, tổng có thể sai.

### 11.2. Micro-batch có thể dùng tiến trình theo lô

Một vi lô thường có thể ghi nhận:

~~~text
run/epoch = 42
sourceOffsets = {partition-0: 100..125, partition-1: 70..81}
stateVersion = 42
outputCommit = 42
~~~

Đây là **ví dụ khái niệm**, không phải định dạng chuẩn. Khi replay epoch 42, cần xác định các output đã được commit hay chưa và tránh áp dụng lại cùng đóng góp. Thông tin offset **chỉ có nghĩa cùng với partition, snapshot/epoch và kiểu tiến trình của nguồn**.

Một micro-batch thành công về compute nhưng **sink chưa commit** không được đánh dấu hoàn tất, nếu consumer cần nhất quán end-to-end.

### 11.3. Exactly-once không tự đến từ việc “gom vi lô”

| Bảo đảm | Ý nghĩa cần kiểm chứng |
| --- | --- |
| **At-most-once** | Có thể mất event khi lỗi; không tự phù hợp KPI tiền thu |
| **At-least-once** | Event có thể được giao lại; phải xử lý replay |
| **Idempotent effect** | Áp dụng lại cùng sự kiện/commit không đổi kết quả cuối |
| **Exactly-once state processing** | State và source progress có cơ chế khôi phục nhất quán theo engine |
| **Exactly-once end-to-end** | Ngoài engine, sink/output visibility cũng phải ngăn nhân/mất hiệu ứng |

Một số engine cung cấp mức bảo đảm nhất định cho state và nguồn, nhưng sink database, HTTP API hoặc file output có thể cần **transaction, upsert, idempotency key, outbox hoặc commit protocol riêng**. Không đánh đồng lời quảng cáo “exactly-once” của một thành phần với bảo đảm của toàn đường dữ liệu.

### 11.4. Chọn đầu ra có khả năng replay

Với output **tổng theo khóa**, có thể dùng:

~~~text
Key   = (accountId, minuteStartUtc)
Value = (count, totalVnd, revision, sourceCut)
Mode  = UPSERT
~~~

Sau crash, phát lại revision đã ghi phải được sink xử lý **idempotent**, không tạo hai tổng song song cùng được consumer tính cộng. Khi revision mới là tổng thay thế, consumer phải **replace**, không **sum** với revision cũ.

Nếu output là **delta +amount**, mỗi delta cần **định danh bất biến** để không cộng hai lần sau retry. Trong trường hợp có correction/retraction, delta âm hoặc sự kiện bù phải có ngữ nghĩa được quy định, không lấy `negative amount` bất kỳ từ nguồn rồi mặc định đó là hoàn tiền hợp lệ.

## 12. Bản sửa, xóa và dữ liệu tham chiếu

### 12.1. Event ID khác business entity ID

Một thanh toán `paymentId=P1` có thể có nhiều sự kiện:

~~~text
eventId=E1, paymentId=P1, revision=1, status=CAPTURED, amount=100000
eventId=E2, paymentId=P1, revision=2, status=CORRECTED, amount=80000
~~~

Nếu E2 là **snapshot thay thế**, không được cộng 100000 + 80000. Phải **rút đóng góp cũ 100000** rồi thêm 80000, hoặc tái tính theo revision hợp lệ. Nếu E2 là **delta -20000**, phương pháp khác; hợp đồng nguồn phải phân biệt rõ.

Đổi account hoặc event time cũng cần chuyển đóng góp từ **GroupKey cũ sang GroupKey mới**. Tốc độ xử lý per-event hay micro-batch không giải quyết bài toán này thay cho logic revision.

### 12.2. Stream–table enrichment

Khi gắn phân khúc khách vào event, có thể tra dimension:

- **Pinned snapshot** cho toàn run/epoch.
- **Temporal/as-of** theo event time.
- **Latest** tại lúc lookup nếu nghiệp vụ muốn trạng thái hiện tại.

Nếu mỗi micro-batch tự chọn `latest` và reference thay đổi, những event của một kỳ có thể dùng các version khác nhau. Nếu đó không phải chính sách đã được chấp thuận, cần pin snapshot/reference version và ghi vào manifest/checkpoint. Thay đổi dimension có thể yêu cầu **re-enrichment** ngay cả khi không có fact mới.

### 12.3. Stream–stream join

Join giữa `OrderCreated` và `PaymentCaptured` theo `orderId` yêu cầu **state chờ của một hoặc cả hai phía**, giới hạn thời gian và chính sách unmatched. Một đơn đến ở B1, payment tới B4 vẫn có thể match nếu **event-time join window** cho phép; ranh giới vi lô không phải điều kiện loại bỏ.

Nếu không có giới hạn state retention hoặc cách xử lý sự kiện muộn, join state có thể tăng mãi. Khi worker đổi, keyed join state phải được migrate/restore cùng nguồn.

## 13. Backpressure, bộ nhớ và điều tiết tải

### 13.1. Ví dụ tải đến vượt tải xử lý

Giả sử nguồn tạo trung bình **12000 event/giây** nhưng sink chỉ ghi bền vững được **9000 event/giây**. Nếu kéo dài, backlog tăng gần:

\[
12000-9000=3000\ \text{event/giây}.
\]

Sau 60 giây backlog thêm khoảng **180000 deliveries**, chưa kể keyed state. Tăng kích thước vi lô có thể giảm overhead cố định nhưng **không loại được chênh lệch bền vững** nếu sink vẫn có cùng giới hạn.

### 13.2. Bounded micro-batch không tự giới hạn toàn bộ RAM

Một vi lô chỉ có 1000 event nhưng engine cho **20 vi lô in-flight** có thể đang giữ đến **20000 events**, chưa kể:

- State dedup/window/join theo khóa.
- Bản ghi được fan-out hoặc serialized ở nhiều stage.
- Queue giữa các operator.
- Buffer ở network, file writer và sink client.
- Snapshot/checkpoint, heap/off-heap và GC overhead.

Ngân sách khái niệm:

\[
M \approx M_{\text{runtime}} +
M_{\text{in-flight events}} +
M_{\text{keyed/window state}} +
M_{\text{queues}} +
M_{\text{I/O/checkpoint}}.
\]

Nên đo **RSS và heap**, không chỉ số lượng event. Nếu mỗi record có kích thước biến thiên, cần giới hạn **byte/record**, không chỉ count.

### 13.3. Kỹ thuật điều tiết

- Giới hạn **số sự kiện/byte mỗi vi lô** và **số lô đồng thời**.
- Dùng **bounded queues** và cơ chế pause/pull từ broker khi downstream không theo kịp.
- Giới hạn request in-flight tới database/lookup API và dùng retry/backoff hợp lý.
- Cho backlog lưu trong **broker/spool bền vững** thay vì chỉ trong RAM nếu nguồn không thể pause.
- Scale theo partition mà vẫn đo **hot key, skew và sink bottleneck**.
- Khi overload, có chính sách suy giảm dịch vụ được phê duyệt; không **âm thầm bỏ event tài chính hợp lệ** để giảm RAM.

Vi lô có thể là công cụ điều tiết tốt, nhưng cần kiểm tra **thời gian xử lý mỗi lô so với trigger interval**. Nếu lô xử lý trung bình 800 ms mà trigger mỗi 200 ms, backlog có thể tăng hoặc scheduler phải điều chỉnh.

## 14. Partitioning, thứ tự và xử lý phân tán

### 14.1. Thứ tự trong một partition khác thứ tự toàn cục

Một broker có thể bảo đảm thứ tự theo **partition**, nhưng không nhất thiết có thứ tự trên mọi partition. Nếu các sự kiện của cùng `paymentId` hoặc `GroupKey` bị gửi sang nhiều partition, cần quy tắc **version và merging** để không áp dụng revision cũ sau revision mới.

Một vi lô gom record từ nhiều partition **không tạo ra thứ tự toàn cục nghiệp vụ**. Event time vẫn cần dùng theo hợp đồng, không dựa vào vị trí trong danh sách do scheduler chọn.

### 14.2. Keyed state và shuffle

Với tổng theo `(accountId, minuteStartUtc)`, các đóng góp cùng khóa phải đến nơi tổng hợp có thể hợp nhất chính xác:

~~~text
Partition P0 -> local aggregate -> shuffle by GroupKey
Partition P1 -> local aggregate -> shuffle by GroupKey
Partition P2 -> local aggregate -> shuffle by GroupKey
                                  -> merge state
                                  -> publish versioned total
~~~

Local combine tiết kiệm network khi một khóa lặp nhiều lần. Nhưng khi có dedup theo `eventId` hoặc UPDATE chuyển khóa, cần phối hợp **state theo event ID/business ID** với state group-by, tránh cộng trùng ở hai partition.

### 14.3. Hot key và rebalancing

Một tài khoản tạo 80% lưu lượng có thể làm một worker chậm. Có thể áp dụng hai tầng aggregate hoặc chia theo subkey rồi merge cuối, nếu phép tính cho phép. Cần xử lý:

- Cùng eventId đến nhiều nhánh có bị cộng lặp không?
- Ranh giới vi lô/epoch có đổi chủ sở hữu state không?
- Nếu scale từ 2 lên 8 worker, keyed state được redistribute thế nào?
- Checkpoint có tương thích serializer/state version mới không?
- Một vi lô của worker mới có thể nhìn thấy state đã commit của worker cũ không?

Tăng worker không tự bảo đảm thông lượng nếu bottleneck là **một khóa nóng hoặc sink tuần tự**.

## 15. Chọn phương án theo yêu cầu

| Bài toán | Cân nhắc ưu tiên | Hướng phù hợp để thử |
| --- | --- | --- |
| Phát cảnh báo gần như tức thời khi có sự kiện rủi ro | Latency tail rất thấp, timer/CEP | Per-event |
| Dashboard KPI cập nhật theo nhịp vài giây | Throughput và refresh cadence | Micro-batch hoặc event-driven + batched sink |
| Ghi 100000 events/giây vào database hỗ trợ batch insert | Amortize RPC/transaction | Micro-batch hoặc per-event + batch writer |
| Tổng theo cửa sổ event time có nhiều sự kiện muộn | State, watermark, correction | Cả hai có thể làm được |
| Bảng tham chiếu thay đổi liên tục | Version consistency/as-of policy | Cả hai, kèm snapshot/temporal join |
| Sink có giới hạn QPS thấp | Giới hạn in-flight, batch I/O | Tùy SLA; đo end-to-end |
| Hệ có nhiều cập nhật/xóa nghiệp vụ | Revision, before/after, retract | Cả hai, cần logic cập nhật đúng |
| Input ít sự kiện, yêu cầu phản hồi nhanh | Tránh chờ đủ batch | Per-event hoặc batch timeout ngắn |
| Nguồn có backlog lớn sau sự cố | Catch-up throughput và idempotent replay | Tùy engine; benchmark micro-batch và per-event |
| Kết quả phải audit, replay chính xác | Snapshot/offset/state/sink commit | Cả hai, với giao thức khôi phục rõ |

**Quy tắc chọn:** khởi đầu từ **SLA độ trễ và tính đúng nghiệp vụ**, rồi benchmark throughput, tài nguyên và cơ chế recovery. Không chọn vi lô chỉ vì tin rằng “dễ đạt exactly-once”, cũng không chọn per-event chỉ vì giả định “luôn nhanh hơn”.

## 16. Kiểm thử và đối soát

### 16.1. Các bất biến quan trọng

**Bất biến 1 — Logic độc lập ranh giới vi lô.** Với cùng dữ liệu, contract, thứ tự/phiên bản hợp lệ và cùng state, chia 8 deliveries thành `[3,3,2]`, `[1,1,1,1,1,1,1,1]` hay `[5,3]` phải cho cùng **kết quả nhóm cuối**.

**Bất biến 2 — Bảo toàn số lượng sau lọc/dedup.** Với tập minh họa:

\[
8 = 1_{\text{FAILED}} + 1_{\text{duplicate}}
+ 6_{\text{accepted CAPTURED}}.
\]

**Bất biến 3 — Bảo toàn tổng tiền.** Tổng sáu CAPTURED phân biệt là **310000 VND** và bằng tổng các `GroupKey`.

**Bất biến 4 — Đúng event time.** EVT-06 vẫn thuộc B/10:00 dù consumer nhận nó sau EVT-05 thuộc phút 10:01.

**Bất biến 5 — Một bản ghi nghiệp vụ chỉ đóng góp theo contract.** Delivery lặp của EVT-02 không được cộng thêm 50000; nếu cùng eventId nhưng payload khác, phải báo conflict.

**Bất biến 6 — State tồn tại qua ranh giới.** Tổng B/10:00 phải là 90000 sau khi xử lý B3, không chỉ 20000 hoặc hai bản tổng độc lập.

**Bất biến 7 — Replay an toàn.** Nếu crash sau ghi sink nhưng trước checkpoint, khôi phục và replay không được tăng kết quả đã công bố ngoài chủ ý.

**Bất biến 8 — Output có ngữ nghĩa rõ.** Delta, upsert total và kết quả cuối cửa sổ không được trộn lẫn trong consumer.

### 16.2. Ma trận kiểm thử

| Tình huống | Kỳ vọng | Lỗi cần bắt |
| --- | --- | --- |
| 8 deliveries mẫu | 6 CAPTURED phân biệt, tổng 310000 | Bỏ mất hoặc nhân event |
| EVT-02 gửi lại ở vi lô sau | Chỉ cộng một lần | Dedup reset mỗi vi lô |
| Cùng EVT-02 nhưng khác amount | Conflict, không im lặng bỏ | Đánh đồng update và duplicate |
| EVT-04 FAILED | Filter khỏi KPI thu tiền | Cộng sai loại event |
| EVT-06 event time 10:00, đến sau event 10:01 | B/10:00 thành 90000 | Gán theo processing time |
| Micro-batch kích thước 1, 3, 5 | Summary cuối tương đương | State phụ thuộc ranh giới |
| Một vi lô rỗng | Không tạo đóng góp giả | Cộng sai count khi không có dữ liệu |
| Một khóa xuất hiện ở nhiều vi lô | Merge/upsert đúng nhóm | Công bố nhiều tổng cuối |
| Timestamp khác offset nhưng cùng instant | Cùng khóa UTC | So chuỗi timestamp |
| Một partition idle, partition khác tiến nhanh | Window đóng theo watermark policy | Evict state quá sớm |
| Dedup TTL ngắn hơn replay horizon | Có bảo vệ bổ sung hoặc policy rõ | Cộng lặp sau TTL |
| Commit offset trước khi sink ghi bền vững | Không mất event khi crash | Bỏ qua bản chưa ghi |
| Sink ghi xong, checkpoint chưa ghi | Replay idempotent | Output/delta bị nhân |
| UPDATE đổi amount/account | Rút đóng góp cũ, thêm mới | Cộng cả hai revision |
| Dimension nâng version giữa run | Theo chính sách pinned/latest/as-of | Trộn reference version |
| Nhiều partition cùng khóa | Tổng hợp sau shuffle chính xác | Hai state độc lập |
| Scale worker khi còn state | Restore/redistribute đúng | Mất nhóm hoặc cộng đôi |
| Producer nhanh hơn sink | Backpressure, queue bounded | OOM do backlog |
| Trigger interval ngắn hơn thời gian chạy lô | Có cơ chế giới hạn/chống backlog | Vi lô xếp hàng vô hạn |
| Output correction của cửa sổ đã phát | Revision/retraction rõ | Consumer cộng hai tổng mới/cũ |

### 16.3. Đối soát theo dữ liệu mẫu

~~~text
Deliveries:             8
FAILED:                 1 (EVT-04)
Duplicated CAPTURED:    1 (EVT-02)
Accepted CAPTURED:      6

Micro-batch B1: 3 accepted, 0 duplicate, 0 filtered
Micro-batch B2: 1 accepted, 1 duplicate, 1 filtered
Micro-batch B3: 2 accepted, 0 duplicate, 0 filtered

By GroupKey:
  A / 10:00: count=2, sum=150000
  A / 10:01: count=1, sum=30000
  B / 10:00: count=2, sum=90000
  B / 10:01: count=1, sum=40000

Reconcile:
  count = 2+1+2+1 = 6
  sum   = 150000+30000+90000+40000
        = 310000 VND
~~~

Ngoài tổng toàn bộ, hãy **so từng khóa, count, revision, unmatched/error, offset và thời điểm công bố**. Hai pipeline có thể cho cùng grand total nhưng phân sai tiền vào phút/tài khoản.

### 16.4. Những metric cần theo dõi

| Nhóm | Metric |
| --- | --- |
| Input | `recordsIn`, input bytes, source lag, partition offset |
| Lọc/dedup | `filteredEvents`, `duplicateEvents`, conflict count |
| Chất lượng | Invalid schema, wrong currency, late-event rate |
| Per-event | Processing latency/event, operator queue time |
| Micro-batch | Batch size, duration, trigger delay, empty batch ratio |
| State | Active keys/windows, dedup entries, state bytes, TTL evictions |
| Recovery | Checkpoint duration/size, restore time, replay count |
| Sink | Upsert count, commit latency, retry/timeout, output revision |
| Tài nguyên | Heap/RSS, GC pause, in-flight records, queue depth |
| Đúng đắn | Count/sum đối soát, mismatch theo GroupKey, watermark lag |

Không ghi tùy tiện payload tài chính hoặc thông tin cá nhân vào log. Có thể dùng event ID đã được bảo vệ, partition/offset, run/epoch ID, snapshot version và mã lỗi để phục vụ truy vết.

## 17. Quy trình thiết kế trước khi triển khai

Khi lựa chọn per-event hoặc micro-batch, nên trả lời:

1. **KPI/SLA là gì?** Cần phản hồi trong vài ms, vài giây hay theo phút? Là latency event-to-output hay scheduler-to-output?
2. **Event nguồn có thể bị giao lại không?** ID, partition/offset và dedup horizon là gì?
3. **Phép xử lý cần state nào?** Dedup, aggregate, join, window, output revision?
4. **Ranh giới nghiệp vụ là gì?** GroupKey, event-time window và reference validity có độc lập trigger không?
5. **Đầu ra là gì?** Delta, upsert total hay final-window result, consumer diễn giải thế nào?
6. **Lúc nào coi một event/epoch là committed?** Source progress, state và sink phải đồng bộ ra sao?
7. **Tải và tài nguyên?** Peak event rate, max batch bytes, queue, heap/RSS, hot key, sink QPS?
8. **Xử lý late/revision?** Chốt state khi nào, correction đến sau hạn ra sao?
9. **Khi crash hoặc scale?** Restore checkpoint, rebalance, replay và idempotent sink?
10. **Đối soát độc lập?** Có thể so với batch snapshot đúng phạm vi bằng count/sum/version không?

Ví dụ đặc tả ngắn:

> “Pipeline chỉ cộng sự kiện CAPTURED VND đã validate; dedup theo eventId trong phạm vi replay được phê duyệt. GroupKey là (accountId, phút UTC từ occurredAt). Micro-batch tối đa B events hoặc T thời gian theo cấu hình; state dedup và aggregate duy trì xuyên các epoch. Kết quả ghi theo UPSERT key+revision, checkpoint/source progress nhất quán với sink và policy correction cho sự kiện đến muộn. Theo dõi batch duration, lag, active state, duplicate count, output total và end-to-end latency.”

Một thiết kế per-event có thể giữ cùng hợp đồng nghiệp vụ nhưng khác cách lập lịch và cách gom I/O.

## 18. Bài tập vận dụng

**Bài 1 — Phân biệt ranh giới.** Một vi lô chứa sự kiện lúc 10:00:58 và lúc 10:01:03. Cả hai có bắt buộc ở cùng cửa sổ phút nghiệp vụ không?

**Đáp án:** Không. Cùng vi lô thực thi nhưng khác **event-time window** nếu nhóm theo phút UTC.

**Bài 2 — Dedup xuyên lô.** EVT-02 ở B1 và lặp lại ở B2. Vì sao tạo một `HashSet` rỗng cho mỗi vi lô là không đủ?

**Đáp án:** B2 không biết EVT-02 đã áp dụng ở B1; cần state dedup **xuyên vi lô** hoặc nguồn/sink có cơ chế idempotency tương ứng.

**Bài 3 — Cộng tổng tạm.** KPI B/10:00 đã upsert thành 70000, rồi lô sau upsert thành 90000. Consumer nên cộng hai giá trị lại không?

**Đáp án:** Không nếu hai bản là **giá trị tổng thay thế**. Consumer giữ revision mới nhất: 90000. Nếu producer phát delta thì phải có idempotency cho từng delta.

**Bài 4 — Độ trễ trigger.** Micro-batch đặt trigger lý tưởng 200 ms. Dưới giả định event đến đều, không backlog, thời gian đợi tick trung bình xấp xỉ bao nhiêu?

**Đáp án:** Xấp xỉ 100 ms chỉ riêng **thời gian chờ trigger**, chưa tính nguồn, queue, xử lý và sink; thực tế có thể khác.

**Bài 5 — Backpressure.** Nguồn 12000 event/s, sink 9000 event/s. Nếu không điều tiết, sau 60 giây backlog tăng khoảng bao nhiêu?

**Đáp án:** \((12000-9000)\times60=180000\) deliveries. Cần bounded queue, pause/pull, durable broker hoặc mở rộng năng lực sink.

**Bài 6 — Event muộn.** EVT-06 được xử lý sau một event thuộc phút 10:01 nhưng có event time 10:00:58. Nó góp vào nhóm nào?

**Đáp án:** **B/10:00**, theo event time. Nếu cửa sổ đã chốt/evict, tuân late-event/correction policy.

**Bài 7 — Offset và sink.** Lô B2 ghi output thành công nhưng consumer crash trước commit source offset. Vì sao lô B2 có thể được xử lý lại?

**Đáp án:** Nguồn chưa ghi nhận progress đã commit nên có thể giao lại. State và sink phải hỗ trợ khôi phục/idempotent replay, không cộng lại cùng effect.

**Bài 8 — State và micro-batch.** B1 có `A@10:00=100000`, B2 có `A@10:00=50000`. Có được công bố hai dòng là hai tổng cuối không?

**Đáp án:** Không, trừ khi đó là hai delta với ngữ nghĩa riêng. Tổng cuối phải 150000 hoặc có phiên bản UPSERT mới thay bản trước.

**Bài 9 — Tham chiếu đổi phiên bản.** Vi lô B1 dùng phân khúc khách v1, B2 dùng v2 trong một báo cáo cần snapshot cố định. Điều gì sai?

**Đáp án:** **Version drift**. Cần pin reference version theo run/epoch/reporting contract, hoặc chọn temporal join theo yêu cầu nghiệp vụ.

**Bài 10 — UPDATE payment.** Khoản P1 rev1 có amount=100000; rev2 thay bằng 80000. Vì sao chỉ dedup theo eventId không đủ?

**Đáp án:** Hai revision có thể có **eventId khác nhau** và đều vượt qua dedup. Nếu rev2 thay thế rev1, phải rút đóng góp 100000 và cộng 80000 theo business key/revision.

**Bài 11 — Vi lô nhanh hơn per-event?** Nếu engine xử lý từng event nhưng writer gom 1000 lần ghi trước một transaction, còn micro-batch 1000 record phải đợi tick, có thể kết luận micro-batch luôn nhanh hơn không?

**Đáp án:** Không. Cả hai có thể batch I/O; throughput và latency phụ thuộc overhead compute, scheduling, state backend, sink và cấu hình. Phải đo end-to-end.

**Bài 12 — Ngữ nghĩa nhiều partition.** Một khóa xuất hiện trên nhiều partition và nhiều vi lô. Cần gì để kết quả cuối đúng?

**Đáp án:** Quy tắc partition/shuffle hoặc merge keyed state nhất quán, dedup/version hợp lệ, checkpoint, rescaling và output có một bản cuối theo khóa/phiên bản.

---

**Ghi nhớ:** **Xử lý từng sự kiện** có thể cập nhật kết quả ngay khi mỗi event đến; **xử lý theo vi lô** gom một nhóm nhỏ event cho một lượt thực thi, thường nhằm tối ưu overhead và quản lý tiến trình. Hai cách có thể cho **cùng kết quả nghiệp vụ** nếu dùng đúng contract, dedup, khóa, thời gian sự kiện và state. **Ranh giới vi lô không phải ranh giới window**, và gom lô không tự tạo exactly-once. Hệ thống DATA_PROCESSING đáng tin cần đo latency/throughput thực tế và thiết kế **backpressure, checkpoint, replay, idempotent sink, dữ liệu muộn và đối soát** end-to-end.
