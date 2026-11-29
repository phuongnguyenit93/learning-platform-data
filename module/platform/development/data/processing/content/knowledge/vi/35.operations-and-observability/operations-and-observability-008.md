# Triển khai phiên bản mới có xét lược đồ và trạng thái cũ

## 1. Vì sao triển khai pipeline mới cần quan tâm đến dữ liệu từ phiên bản trước?

Trong hệ thống **DATA_PROCESSING**, một bản phát hành có thể thay đổi cách đọc dữ liệu, chuẩn hóa, lọc, biến đổi, join, gom nhóm hoặc tổng hợp bằng Java Collections và Stream API. Tuy nhiên, tại thời điểm triển khai, hệ thống không bắt đầu từ trạng thái trống: message cũ còn trong broker, batch cũ có thể đang chạy, bảng và kết quả đã công bố vẫn tồn tại, còn tác vụ streaming giữ state, checkpoint, offset và các cửa sổ thời gian chưa đóng.

Ví dụ: phiên bản 1 của pipeline xử lý sự kiện thanh toán với các trường `eventId`, `customerId`, `amountCents`. Phiên bản 2 bổ sung `currency` và thay cách lưu tổng tiền trong state. Nếu chỉ thay file JAR rồi khởi động lại:

- Consumer mới có thể từ chối message chưa có `currency`.
- Job streaming có thể không đọc được snapshot state do serializer hoặc cấu trúc state đổi.
- Bản ghi đã xử lý có thể được tính lại nếu khởi tạo sai offset hoặc mất dedup state.
- Kết quả tổng hợp có thể thay đổi ngữ nghĩa trong khi downstream vẫn đọc theo định dạng cũ.
- Rollback code có thể thất bại vì phiên bản cũ không hiểu dữ liệu/state mà phiên bản mới đã ghi.

**Triển khai an toàn** nghĩa là phiên bản mới có thể tiếp nhận dữ liệu, trạng thái và kết quả hợp lệ từ quá khứ, hoặc có kế hoạch chuyển đổi rõ ràng, kiểm chứng được và có đường khôi phục tương ứng. Đây là bài toán của cả **hợp đồng dữ liệu, tính đúng đắn của pipeline và vận hành**, không chỉ của công cụ triển khai phần mềm.

Sau bài này, người học có thể xác định các ranh giới tương thích, xây dựng kế hoạch nâng cấp lược đồ và state, lựa chọn hình thức cutover, kiểm tra tính nhất quán trước/sau phát hành và quyết định khi nào cần rollback.

## 2. Kiểm kê tất cả thứ mà phiên bản mới phải tiếp nhận

Trước khi thiết kế migration, lập danh sách hiện vật và đường dữ liệu của phiên bản đang chạy:

~~~mermaid
flowchart LR
    A["Nguồn: file, DB, API, event<br/>dữ liệu và schema cũ"] --> B["Reader / deserializer"]
    B --> C["Pipeline<br/>normalize → filter → join<br/>aggregate / window"]
    S["State / checkpoint<br/>timer, dedup, watermark"] <--> C
    C --> D["Writer / serializer"]
    D --> E["Đích: bảng, topic, file<br/>kết quả đã công bố"]
    C --> F["Retry / DLQ / log"]
    E --> G["Consumer downstream"]
~~~

| Thành phần | Cần xem lại khi nâng cấp | Rủi ro thường gặp |
|---|---|---|
| Dữ liệu đầu vào và sự kiện còn tồn | Schema, loại trường, null, enum, version, lịch sử message | Parser mới không đọc được dữ liệu cũ |
| Bảng tham chiếu và dữ liệu join | Khóa join, thay đổi kiểu, bản ghi có hiệu lực theo thời gian | Ghép sai khóa, nhân bản kết quả hoặc bỏ sót |
| Bản ghi trung gian | File staging, shuffle, định dạng ghi tạm, bản ghi chưa commit | Job mới khôi phục từ artifact không tương thích |
| Trạng thái xử lý | Count, sum, dedup set, window, timer, state TTL, serializer | Restore lỗi hoặc tính lại dữ liệu |
| Offset và checkpoint | Vị trí đọc, trạng thái commit, thời điểm snapshot | Đọc thiếu hoặc phát lại ngoài kế hoạch |
| Đầu ra | Schema, khóa, phân vùng, thứ tự, ngữ nghĩa cập nhật/ghi đè | Downstream lỗi hoặc hiển thị hai phiên bản kết quả |
| Các nhánh lỗi | Retry, dead-letter, quarantine | Message cũ phát lại không được nhận diện |
| Vận hành | Throughput, lag, backpressure, alert, dashboard | Không phát hiện sai kết quả dù job vẫn “healthy” |

Một thay đổi ở Java record chỉ là **thay đổi cấu trúc object trong bộ nhớ**. Nó không chứng minh rằng Avro/Protobuf/JSON, schema bảng, định dạng checkpoint hoặc record trên broker cũng tương thích. Mỗi lớp có hợp đồng và quy tắc nâng cấp riêng.

## 3. Phân biệt tương thích lược đồ với tương thích ngữ nghĩa

### 3.1. Các hướng tương thích

Trong ngữ cảnh trao đổi dữ liệu:

- **Backward compatibility:** reader mới đọc được dữ liệu do writer cũ tạo.
- **Forward compatibility:** reader cũ đọc được dữ liệu do writer mới tạo.
- **Full compatibility:** cả hai chiều trên được hỗ trợ trong phạm vi phiên bản được công bố.

Các thuật ngữ có thể được diễn đạt từ góc nhìn writer hoặc reader trong từng công cụ. Khi thiết kế, hãy viết rõ **cặp writer–reader** được phép giao tiếp; không dựa duy nhất vào tên một chế độ của schema registry.

| Cặp giao tiếp | Điều cần xác minh | Ví dụ |
|---|---|---|
| Writer v1 → Reader v1 | Hệ cũ tiếp tục chạy đúng | Dữ liệu hiện hữu được đọc như trước |
| Writer v1 → Reader v2 | Reader mới xử lý backlog cũ | Trường bổ sung có default hợp lệ |
| Writer v2 → Reader v1 | Consumer cũ hoạt động khi producer đã nâng cấp | Reader cũ bỏ qua trường bổ sung **nếu codec/hợp đồng hỗ trợ** |
| Writer v2 → Reader v2 | Đường mới chạy đúng | Giá trị, validate và semantics mới chính xác |

Ví dụ schema sự kiện (dùng JSON để minh họa **nội dung**, không mặc định rằng JSON có quy tắc tương thích giống Avro hoặc Protobuf). Dữ liệu phiên bản v1:

~~~json
{
  "eventId": "e-101",
  "customerId": "c-7",
  "amountCents": 1250
}
~~~

Dữ liệu phiên bản v2:

~~~json
{
  "schemaVersion": 2,
  "eventId": "e-102",
  "customerId": "c-7",
  "amountCents": 850,
  "currency": "USD"
}
~~~

Reader v2 chỉ có thể gán `currency = "USD"` cho dữ liệu v1 nếu hợp đồng nguồn bảo đảm **mọi sự kiện v1 đều tính bằng USD**. Nếu dữ liệu cũ có nhiều đơn vị tiền, một giá trị mặc định tưởng như thuận tiện sẽ âm thầm làm sai tổng.

### 3.2. Các loại thay đổi và hành vi mong muốn

| Thay đổi | Rủi ro | Cách triển khai phù hợp |
|---|---|---|
| Thêm trường tùy chọn | Consumer cũ có thể không chấp nhận trường lạ | Kiểm chứng codec/reader; đặt default có ý nghĩa |
| Đổi tên một trường | Reader cũ/mới không tìm thấy tên quen thuộc | Giữ alias hoặc đọc song song cả hai tên trong giai đoạn chuyển đổi |
| Đổi kiểu `long` → `String` | Decode, sort, tính toán có thể sai | Bổ sung trường mới, chuyển đổi có kiểm tra và ngừng dùng trường cũ theo lộ trình |
| Đổi đơn vị tiền/đơn vị thời gian | Dữ liệu parse được nhưng giá trị sai | Thêm field đơn vị/version và phép biến đổi có kiểm chứng |
| Đổi khóa partition hoặc khóa join | Phân phối state, kết quả join, idempotency thay đổi | Migration khóa/state và kiểm thử phát lại |
| Thêm/đổi enum | Reader cũ không hiểu giá trị mới | Có chính sách unknown value hoặc rollout producer sau consumer |
| Xóa trường | Downstream hoặc dữ liệu lịch sử còn cần | Đo usage, thông báo deprecation, chỉ contract khi đã an toàn |
| Thay đổi output schema | Consumer phía sau không tương thích | Phát song song version có kiểm soát hoặc dùng adapter tương thích |

**Tương thích cấu trúc không đảm bảo tương thích kết quả.** Một field mới có thể giữ đúng kiểu dữ liệu nhưng làm thay đổi ý nghĩa lọc, thời gian cửa sổ, làm tròn số hoặc thứ tự ưu tiên bản ghi trùng. Trong pipeline xử lý dữ liệu, cần kiểm tra cả **hợp đồng nghiệp vụ**.

### 3.3. Dùng expand–migrate–contract

Với thay đổi có thể triển khai tăng dần:

1. **Expand:** reader/consumer chấp nhận cả v1 và v2; schema đích có thể nhận trường mới mà consumer cũ vẫn chạy được.
2. **Migrate:** triển khai reader trước, sau đó writer/producer phát v2; đọc và kiểm chứng backlog, state và downstream trong thời gian cả hai version cùng tồn tại.
3. **Contract:** chỉ ngừng đọc/ghi v1 và xóa alias khi hết backlog, hết thời gian replay, consumer đã chuyển đổi và không còn dữ liệu tương thích cũ phải phục vụ.

Một hệ thống có nhiều downstream cần xem **mọi consumer liên quan** trước khi đổi writer. Schema registry có thể ngăn một số thay đổi không tương thích về cấu trúc, nhưng không phát hiện tất cả thay đổi ngữ nghĩa hoặc phụ thuộc vào state.

## 4. Trạng thái cũ: thứ khó nâng cấp hơn mã nguồn

Một pipeline batch thuần Java có thể chỉ cần đọc lại dữ liệu lịch sử bằng code mới. Pipeline **streaming hoặc incremental** thường phải tiếp tục từ state còn lưu:

- Tổng cộng dồn, bộ đếm, kết quả group/join, bảng lookup và materialized view.
- Tập khóa đã xử lý cho deduplication/idempotency.
- State theo key/window, event-time timer và pending trigger.
- Checkpoint/savepoint, offset nguồn, state TTL và metadata khôi phục.
- Các kết quả đã công bố mà sink sẽ cập nhật hoặc ghi tiếp.

### 4.1. Ba lớp cần phân biệt

**Logical state schema:** ý nghĩa dữ liệu trong state (ví dụ `count` và `sumCents`; hay thêm `currency`).

**Physical serializer:** cách biến state thành bytes. Đổi Java record, class name, thư viện codec hoặc serializer có thể khiến dữ liệu cũ không giải mã được dù vẫn có các field tương đương.

**Operator/partition identity:** state được gắn với operator ID, key serializer, partition và topology. Khi đổi tên operator hoặc thay cách phân phối key, framework có thể không tìm được state tương ứng hoặc cần migration chuyên dụng.

Do đó, chuyển v1 sang v2 có thể đòi hỏi **bộ đọc state cũ và một bước chuyển đổi**; chỉ đổi kiểu object trong chương trình mới không đủ. Khả năng restore, rescale hoặc đổi serializer phải kiểm tra theo framework và phiên bản đang chạy.

### 4.2. Giữ bất biến nghiệp vụ khi đổi state

Giả sử state v1 chứa tổng `sumCents` và số sự kiện `count`, còn v2 thêm `currency` và `stateVersion`.

| Bất biến | Vì sao quan trọng |
|---|---|
| Tổng tiền và số lượng được giữ nguyên khi migrate | Tránh báo cáo đột ngột tăng/giảm |
| Không đổi đơn vị mà không chuyển đổi | 100 cent khác 100 đơn vị tiền chính |
| Key vẫn được ánh xạ một-một hoặc có quy tắc merge/split rõ ràng | Tránh mất state khi đổi partition/join key |
| Dedup horizon vẫn đáp ứng replay window | Tránh tính lại bản ghi sau restart |
| Event-time timer và watermark được xử lý theo semantics framework | Tránh đóng hoặc mở lại cửa sổ sai |
| Offset/checkpoint khớp với sink commit | Tránh “mất” hoặc “nhân đôi” output |

**Không mọi thay đổi state đều chuyển đổi tự động được.** Nếu v2 thay một phép tổng hợp không thể suy ra từ state v1, có thể cần xây dựng lại state từ dữ liệu lịch sử hoặc tổ chức chạy song song; điều đó đòi hỏi quyền replay, tài nguyên và thời gian tương ứng.

### 4.3. Checkpoint, savepoint và điểm cutover

Trước khi dừng phiên bản cũ, cần xác định:

1. Điểm khôi phục nào đã hoàn tất và chứa đúng state/offset cần giữ?
2. Sink đã commit tới đâu? Checkpoint của source có khớp với kết quả được nhìn thấy ở đích không?
3. Định dạng snapshot có tương thích với v2 hay cần job migrate?
4. Có thể khởi động lại v1 từ chính snapshot đó không? Nếu không, cần giữ một snapshot v1 **được xác nhận và bảo vệ** trước khi migrate.
5. Có dữ liệu in-flight, window chưa đóng, retry hoặc output pending cần xử lý riêng không?

Checkpoint có thể được tạo tự động nhằm phục hồi lỗi, còn savepoint/snapshot thủ công có thể phục vụ nâng cấp theo kế hoạch tùy framework. Không coi các tên gọi là bảo đảm chung: cách giữ, thay đổi topology và mức độ tương thích phụ thuộc vào engine và serializer cụ thể.

## 5. Chọn phương án triển khai theo khả năng tương thích

| Phương án | Khi phù hợp | Điều phải bảo vệ |
|---|---|---|
| Rolling upgrade | V1/v2 cùng lúc đọc được dữ liệu, có tương thích state và giao thức | Consumer–producer overlap, commit và state ownership |
| Dừng–snapshot–migrate–khởi động | Thay đổi serializer/topology cần chuyển state rõ ràng | Snapshot/offset/sink cutover nhất quán, downtime được chấp nhận |
| Blue–green | Hai môi trường tách biệt, có thể xác minh trước khi chuyển traffic | Chỉ một bên xuất kết quả chính thức; tránh ghi đôi |
| Shadow / dual-run | Muốn so sánh kết quả trên cùng dữ liệu mà chưa đổi output chính | Sink shadow riêng, cùng input logic, tiêu chí so sánh |
| Rebuild state từ nguồn lịch sử | State cũ không chuyển được nhưng còn dữ liệu replay | Replay horizon, chi phí tính toán, độ đúng và idempotency |

Rolling upgrade của một web service stateless thường đơn giản hơn nâng cấp một streaming job stateful. **Không khởi chạy hai job cùng ghi vào một đích với cùng khóa nếu chưa thiết kế cơ chế fencing, versioning hoặc idempotency.** Nhiều producer cùng cập nhật tổng cộng dồn có thể nhân đôi dữ liệu dù cả hai job đều chạy “thành công”.

### Một thứ tự rollout an toàn điển hình

~~~mermaid
flowchart TD
    A["Kiểm kê schema / state / downstream"] --> B["Thêm reader tương thích v1 và v2"]
    B --> C["Snapshot / backup có thể kiểm chứng"]
    C --> D["Shadow test và kiểm tra migrate state"]
    D --> E{"Đạt correctness + SLO?"}
    E -- "Không" --> F["Sửa adapter / migration"]
    F --> D
    E -- "Có" --> G["Dừng hoặc fence writer cũ"]
    G --> H["Restore/migrate state + offset"]
    H --> I["Kích hoạt writer mới / cutover"]
    I --> J["Quan sát output, lag, checkpoint"]
    J --> K{"Đạt tiêu chí hậu triển khai?"}
    K -- "Không" --> L["Dừng publish, áp dụng rollback plan"]
    K -- "Có" --> M["Giữ compatibility qua replay window"]
~~~

Thứ tự chi tiết tùy vai trò producer/consumer và cơ chế chuyển đổi, nhưng hai nguyên tắc không thay đổi: **đọc được dữ liệu còn tồn** và **kiểm soát một đường công bố kết quả chính thức** tại điểm chuyển đổi.

## 6. Ví dụ Java 17: chuyển sự kiện và state v1 sang v2

Ví dụ dưới đây minh họa phần **chuyển đổi logic** sau khi dữ liệu v1 đã được giải mã bằng bộ đọc tương ứng. Ta giả định hợp đồng cũ khẳng định tất cả giao dịch v1 là USD. Nếu không có cam kết này, phải lấy đơn vị tiền từ metadata khác hoặc xử lý ngoại lệ; không được tự gán USD.

Tệp `VersionedPipelineMigration.java` có thể chạy bằng Java 17 và không cần thư viện ngoài:

~~~java
import java.util.Objects;

public class VersionedPipelineMigration {
    record EventV1(String eventId, String customerId, long amountCents) {}

    record EventV2(
            int schemaVersion,
            String eventId,
            String customerId,
            long amountCents,
            String currency
    ) {}

    record AggregateStateV1(long eventCount, long totalCents) {}

    record AggregateStateV2(
            int stateVersion,
            long eventCount,
            long totalCents,
            String currency
    ) {}

    private static final int CURRENT_VERSION = 2;
    private static final String LEGACY_CURRENCY = "USD";

    static EventV2 upgradeEvent(Object decodedEvent) {
        if (decodedEvent instanceof EventV2 v2) {
            validateEvent(v2);
            return v2; // Gọi lại conversion không đổi giá trị.
        }
        if (decodedEvent instanceof EventV1 v1) {
            EventV2 upgraded = new EventV2(
                    CURRENT_VERSION, v1.eventId(), v1.customerId(),
                    v1.amountCents(), LEGACY_CURRENCY);
            validateEvent(upgraded);
            return upgraded;
        }
        throw new IllegalArgumentException("Unsupported event version");
    }

    static AggregateStateV2 upgradeState(Object decodedState) {
        if (decodedState instanceof AggregateStateV2 v2) {
            validateState(v2);
            return v2;
        }
        if (decodedState instanceof AggregateStateV1 v1) {
            AggregateStateV2 upgraded = new AggregateStateV2(
                    CURRENT_VERSION, v1.eventCount(),
                    v1.totalCents(), LEGACY_CURRENCY);
            validateState(upgraded);
            return upgraded;
        }
        throw new IllegalArgumentException("Unsupported state version");
    }

    static AggregateStateV2 addEvent(
            AggregateStateV2 current, EventV2 event) {
        validateState(current);
        validateEvent(event);
        if (!Objects.equals(current.currency(), event.currency())) {
            throw new IllegalArgumentException("Currency mismatch");
        }

        // Demo đơn giản: state chỉ cộng các event đã được dedup ở upstream.
        return new AggregateStateV2(
                CURRENT_VERSION,
                Math.addExact(current.eventCount(), 1),
                Math.addExact(current.totalCents(), event.amountCents()),
                current.currency());
    }

    private static void validateEvent(EventV2 event) {
        if (event.schemaVersion() != CURRENT_VERSION
                || event.eventId() == null || event.eventId().isBlank()
                || event.customerId() == null
                || event.customerId().isBlank()
                || event.currency() == null
                || event.currency().isBlank()) {
            throw new IllegalArgumentException("Invalid event");
        }
    }

    private static void validateState(AggregateStateV2 state) {
        if (state.stateVersion() != CURRENT_VERSION
                || state.eventCount() < 0
                || state.currency() == null
                || state.currency().isBlank()) {
            throw new IllegalArgumentException("Invalid state");
        }
    }

    public static void main(String[] args) {
        // Giả lập object đã được giải mã theo schema v1.
        AggregateStateV1 oldState = new AggregateStateV1(3, 1_000);
        EventV1 oldEvent = new EventV1("e-4", "customer-7", 250);

        AggregateStateV2 restored = upgradeState(oldState);
        EventV2 normalizedEvent = upgradeEvent(oldEvent);
        AggregateStateV2 next = addEvent(restored, normalizedEvent);

        if (next.eventCount() != 4 || next.totalCents() != 1_250
                || !"USD".equals(next.currency())) {
            throw new AssertionError("Migration changed the result");
        }
        if (!upgradeState(restored).equals(restored)) {
            throw new AssertionError("Migration is not idempotent");
        }

        System.out.println("Migrated state: " + next);
    }
}
~~~

### Những điều ví dụ chứng minh và chưa chứng minh

Code dùng `instanceof` để hỗ trợ hai kiểu object **sau khi chúng đã được giải mã**; nó không tự khôi phục byte snapshot cũ từ Kafka, database hay checkpoint của một framework. Trong thực tế cần bộ đọc/schema/serializer v1, bước chuyển đổi sang model v2 và bộ ghi tương ứng. Nếu serializer cũ không còn khả dụng, chương trình mới có thể dừng trước khi chạy tới `upgradeState`.

Hàm `addEvent` cố ý chỉ xử lý cộng dồn. Nó giả định upstream đã **dedup** theo `eventId` và cơ chế commit output được điều phối. Việc `upgradeState` gọi lại không đổi dữ liệu không làm cho toàn pipeline trở thành *exactly-once*: cần bảo đảm ở nguồn, checkpoint, state và sink.

Khi phiên bản mới thay đổi key, tiền tệ, định nghĩa window hay quy tắc tổng hợp, cần một phép chuyển đổi tương ứng và nhiều ca kiểm thử hơn. Nếu state chứa các cửa sổ, ngoài tổng còn phải quan tâm watermark, timer, late events và TTL; không được lấy state cũ rồi coi như window vừa bắt đầu.

### Test migration nên bao phủ những gì?

| Ca kiểm thử | Kỳ vọng |
|---|---|
| Event v1 còn thiếu trường mới | Reader/migration cho kết quả theo hợp đồng v1 |
| Event v2 hợp lệ | Giữ nguyên dữ liệu, schema version rõ ràng |
| Snapshot state v1 | Khôi phục đúng count, sum, key và đơn vị |
| Snapshot state v2 | Không đổi khi chạy conversion lần nữa |
| Version lạ hoặc payload hỏng | Báo lỗi có kiểm soát, không âm thầm mặc định sai |
| Tiền tệ/key không tương thích | Không cộng sai; cần nhánh xử lý dữ liệu lỗi |
| Replay event quanh cutover | Không tạo kết quả trùng khi dedup/state được khôi phục |
| Window chưa đóng và late event | Kết quả theo chính sách event time/allowed lateness |
| Khôi phục từ checkpoint thật | Serializer, operator ID và offset thực tương thích |
| Rollback | Đọc lại được snapshot đã lưu và xử lý output theo kế hoạch |

Với Java Collections/Stream API, có thể chạy fixture v1 và v2 qua cùng pipeline chuẩn hóa rồi so sánh output. Với stateful streaming, cần thêm kiểm thử tích hợp trong framework thật để kiểm tra restore và thời điểm commit.

## 7. Quy trình triển khai có thể kiểm chứng

### Giai đoạn A — Chuẩn bị và chặn thay đổi nguy hiểm

**1. Ghi phiên bản và phạm vi:** xác định code version, schema version, serializer, trạng thái job, state backend, partition key, input offsets, output schema và toàn bộ consumer liên quan.

**2. Phân loại thay đổi:** chỉ code xử lý; thêm field tương thích; đổi ngữ nghĩa; thay kiểu dữ liệu; thay key/topology; hay migration state không tương thích. Mỗi loại có ngưỡng rủi ro và hình thức thử nghiệm khác nhau.

**3. Chốt baseline:** lưu khối lượng đầu vào, tổng theo khóa, số bản ghi lỗi, độ trễ, lag, state size, checkpoint duration, tỷ lệ retry, checksum output và các chỉ số nghiệp vụ trước triển khai.

**4. Tạo bản khôi phục:** xác nhận snapshot/checkpoint và version đầu ra cần thiết đã được lưu, có quyền truy cập, có thời hạn bảo vệ phù hợp và **đã thử restore** trong môi trường cô lập. Một đường dẫn tới file snapshot chưa đủ để chứng minh restore được.

**5. Chuẩn bị kế hoạch rollback và cutover:** xác định người ra quyết định, tiêu chí dừng, cách đóng writer cũ, cách cô lập writer mới và cách phục hồi dữ liệu/offset nếu cần.

### Giai đoạn B — Thử tính tương thích và migration

**6. Contract tests:** chạy ma trận writer v1/v2 và reader v1/v2 theo những cặp thực sự cần hỗ trợ. Kiểm tra schema, default, unknown field và giá trị biên.

**7. Replay tests:** dùng dữ liệu lịch sử đi qua normalize/filter/join/aggregate, đối chiếu expected output và các bất biến về số lượng, số tiền, khóa và tính duy nhất.

**8. State restoration:** restore snapshot v1 trong môi trường test, thực hiện migration, rồi xử lý tiếp một đoạn sự kiện đã biết. Kiểm tra timer, state TTL, dedup, watermark và update đầu ra.

**9. Shadow run nếu phù hợp:** chạy v2 cùng nguồn logic với v1 nhưng ghi vào **đích thử nghiệm riêng**. So sánh theo cửa sổ và key; với stream có độ trễ, chỉ so khi các cửa sổ đủ điều kiện hoàn tất. Sai khác chấp nhận được phải được định nghĩa từ trước.

### Giai đoạn C — Cutover

**10. Chặn ghi chồng:** dừng writer cũ hoặc sử dụng fencing token/generation ID để sink từ chối writer không còn quyền công bố; xác nhận các request/transaction cũ đã hoàn tất hoặc được xử lý theo hợp đồng.

**11. Ghi nhận mốc chuyển đổi:** lưu snapshot/offset, version schema, ID job, thời điểm và generation của sink. Với sink transactional, dùng cơ chế commit tương ứng; không giả định checkpoint và cập nhật database ở hai hệ tự động nguyên tử.

**12. Khởi chạy v2:** restore/migrate từ điểm đã chọn hoặc replay được kiểm soát; kiểm tra rằng reader mới đọc được backlog cũ. Bật đầu ra chính thức sau khi tất cả điều kiện gate đạt yêu cầu.

**13. Quan sát trong cửa sổ canary:** đối chiếu output, lag, error rate, checkpoint success và tail latency. Với batch, so sánh kết quả theo run ID/version và bảo đảm chỉ một run được công bố là “current”.

### Giai đoạn D — Hoàn tất

**14. Giữ đường tương thích:** duy trì khả năng đọc v1 trong thời gian còn dữ liệu cũ, retry, retention hoặc nhu cầu replay; không xóa serializer/migration script ngay sau khi v2 chạy ổn.

**15. Thu hồi đường cũ có điều kiện:** khi chứng minh không còn writer/reader cũ và dữ liệu cần khôi phục không phụ thuộc vào chúng, mới tháo alias, xóa phần code cũ, cập nhật schema policy và theo dõi vận hành dài hạn.

## 8. Rollback: trở lại code cũ chưa chắc trở lại trạng thái cũ

Giả sử v2 đã ghi state với serializer mới, đổi khóa và xuất kết quả theo version 2. Khi phát hiện sai tổng, redeploy JAR v1 có thể khiến v1 **không đọc được checkpoint v2**. Ngay cả khi v1 chạy lại từ checkpoint v1, những sự kiện đã đi qua v2 có thể bị phát lại và tạo output trùng.

Một kế hoạch rollback thực tế cần xác định:

1. **Dừng công bố:** tắt writer v2 hoặc revoke quyền publish bằng fencing; giữ lại log và metadata phục vụ điều tra.
2. **Chọn mốc khôi phục:** xác định snapshot v1 có thể restore và ranh giới offset/sink tương ứng.
3. **Xử lý kết quả v2:** nếu dùng bảng/version mới có thể chuyển con trỏ kết quả hiện hành về phiên bản cũ; nếu ghi đè cùng bảng, cần cơ chế khôi phục hoặc bù trừ đã chuẩn bị.
4. **Tái xử lý phần chênh lệch:** replay từ offset an toàn và bảo vệ sink bằng key/idempotency/transaction phù hợp. Không để job cũ và job mới cùng ghi một bản tổng.
5. **Kiểm chứng:** so sánh counts, totals, số bản ghi lỗi, offset đã commit, lag và các kết quả downstream trước khi mở lại traffic.

**Rollback không mặc nhiên là thao tác đảo ngược migration.** Nếu phiên bản mới tạo dữ liệu mà v1 không thể biểu diễn hoặc dữ liệu lịch sử không còn để replay, có thể chỉ thực hiện được *roll-forward fix* (phát hành bản sửa v2) hoặc phục hồi theo phương án được thiết kế riêng. Cần xác định giới hạn này **trước** cutover.

### Ví dụ về fence writer

Nếu sink lưu `activeGeneration = 12` và v1 đang ghi với generation 12, khi cutover có thể chuyển quyền ghi sang generation 13 cho v2. Mỗi thao tác publish phải được sink kiểm tra generation trong cùng ranh giới nhất quán với ghi dữ liệu; khi đó writer v1 bị từ chối sau khi hết quyền. Một cờ cấu hình ở phía client mà sink không xác minh không bảo vệ được khỏi request đang bay trên mạng hoặc worker cũ chưa dừng.

Đối với bảng kết quả theo version, cách khác là ghi `output_version=v2-candidate` và chỉ đổi con trỏ `current_version` sau khi xác minh dữ liệu. Phương án này đặc biệt có ích với batch và materialized view có thể xuất lại.

## 9. Quan sát vận hành sau triển khai

Một job có trạng thái **RUNNING** chưa chắc tạo kết quả đúng. Theo dõi cả sức khỏe hệ thống và tính đúng đắn của dữ liệu.

| Tín hiệu | Phát hiện điều gì | Hướng xử lý nếu bất thường |
|---|---|---|
| Decode / schema errors theo version | Message cũ hoặc format mới không đọc được | Tạm dừng writer mới, kiểm tra adapter và schema |
| Restore/migration failures | State serializer hoặc operator mapping không tương thích | Dừng cutover, thử restore từ snapshot an toàn |
| Input records, filtered, invalid, DLQ | Tỷ lệ lọc hoặc lỗi tăng bất thường | So sánh v1/v2 theo từng reason code |
| Output count, checksum, sum theo khóa | Sai lệch dữ liệu dù job vẫn chạy | Chặn publish/rollback theo tiêu chí đã chốt |
| Consumer lag, queue depth, watermark lag | Backlog và cửa sổ không kết thúc | Kiểm tra throughput, skew, backpressure |
| Checkpoint duration/success | Rủi ro mất tiến độ và restore | Kiểm tra state size, I/O và tài nguyên |
| State bytes, TTL eviction, dedup hits | State phình to hoặc bị dọn sớm | Kiểm tra key serializer, window và TTL |
| CPU, heap, GC, p95/p99 latency | Hồi quy hiệu năng khi deploy | So sánh theo cùng workload và giới hạn tài nguyên |
| Sink retry, duplicate/rejected writes | Ghi trùng hoặc xung đột generation | Kiểm tra fencing, idempotency, commit |
| Downstream consumer errors | Hệ phía sau chưa tương thích | Ngừng contract, phối hợp nâng cấp consumer |

Các chỉ số cần có nhãn version phù hợp như `service_version`, `schema_version` và `job_generation` để phân biệt v1/v2. Tránh gắn các ID có cardinality rất cao (ví dụ event ID hoặc customer ID) vào metric; thông tin chi tiết có thể ghi trong trace/log đã giới hạn và được bảo vệ phù hợp.

**Ví dụ tiêu chí gate (chỉ mang tính minh họa):** Trong giai đoạn shadow, tổng tiền theo từng khóa không sai khác ngoài quy tắc làm tròn đã công bố, tỷ lệ decode error không tăng, lag không vượt mức SLO và checkpoint thành công liên tục. Ngưỡng thật phải xuất phát từ baseline và yêu cầu hệ thống; một giá trị p95 tốt không bù được dữ liệu bị mất.

### Runbook ngắn khi phát hiện sai lệch

~~~text
Phát hiện error / sai checksum / lag vượt ngưỡng
    ↓
Xác định version, runId, offsets và checkpoint liên quan
    ↓
Tạm dừng writer mới hoặc thu hồi quyền publish
    ↓
Giữ dữ liệu đối chiếu, kiểm tra input → state → output
    ↓
Quyết định rollback hay sửa tiến lên theo khả năng restore
    ↓
Khôi phục/replay theo kế hoạch và xác minh kết quả
    ↓
Mở lại công bố, tiếp tục theo dõi trong cửa sổ ổn định
~~~

Trong quá trình điều tra, tránh ghi nguyên payload nhạy cảm vào log và không thay đổi thủ công offset/checkpoint nếu chưa nắm quan hệ với sink commit. Tài liệu hóa quyết định cùng bằng chứng để lần nâng cấp tiếp theo kiểm soát được rủi ro.

## 10. Tình huống thực hành: nâng cấp luồng tổng hợp doanh thu

Giả sử hệ thống v1 nhận thanh toán với `eventId`, `customerId`, `amountCents`; tính tổng theo khách hàng và theo cửa sổ 5 phút. Consumer v1 còn tồn tại, checkpoint v1 lưu tổng và dedup state; sự kiện có thể đến muộn 2 phút. V2 bổ sung `currency`, thêm một output theo đơn vị tiền và thay serializer của state.

Hãy xây dựng kế hoạch triển khai trả lời các câu hỏi:

1. Consumer v1 có đọc được sự kiện v2 không? Reader v2 xử lý backlog v1 thế nào nếu mọi giao dịch v1 là USD? Nếu nguồn cũ không bảo đảm USD, phải làm gì?
2. Bản snapshot v1 cần giữ những field nào để restore đúng tổng, dedup state, window, timer và vị trí đã xử lý?
3. Đổi key từ `customerId` sang cặp `(customerId, currency)` có thể tách một state cũ thành nhiều state mới không? Nếu có, cần dữ liệu lịch sử nào để làm đúng?
4. Làm sao chạy shadow v2 trên cùng input nhưng không xuất hai lần vào bảng doanh thu chính thức?
5. Mốc nào cho phép tắt writer v1 và mở writer v2? Làm sao ràng buộc offset nguồn với output đã commit?
6. Trước khi rollback v2, phải kiểm tra điều gì về checkpoint v2, output mới, snapshot v1 và dữ liệu cần replay?
7. Những metric nào phải so sánh giữa v1 và v2 để chứng minh cả độ đúng dữ liệu và khả năng vận hành?

Một phương án tốt sẽ có **sơ đồ thứ tự triển khai**, **ma trận tương thích**, **bằng chứng restore state**, **kế hoạch công bố một lần** và **tiêu chí dừng hoặc rollback rõ ràng**.

## 11. Checklist trước khi phát hành

- [ ] Đã kiểm kê input schema, intermediate format, output schema, downstream, state, checkpoint, offset, retry và DLQ.
- [ ] Đã xác nhận cặp writer–reader v1/v2 nào cần chạy cùng lúc và kiểm thử tương thích cả cấu trúc lẫn ngữ nghĩa.
- [ ] Đã xác định thay đổi kiểu, đơn vị, key, partition, window, dedup và state TTL.
- [ ] Có bộ đọc/serializer state cũ, migration được thử bằng snapshot thật hoặc kế hoạch rebuild từ nguồn.
- [ ] Có snapshot/offset/sink cutover point có thể khôi phục; đã thử restore trong môi trường cô lập.
- [ ] Có fixture lịch sử và test replay qua toàn bộ normalize, filter, join, group, aggregate và output.
- [ ] Shadow/canary không gây tác dụng phụ lên kết quả chính thức; chỉ writer được cấp quyền mới công bố.
- [ ] Có baseline và gate cho correctness, decode errors, lag, watermark, checkpoint, retry, CPU/memory và latency.
- [ ] Đã chuẩn bị rollback gồm code, state, offset, output và ranh giới an toàn; nhận diện trường hợp chỉ có thể roll forward.
- [ ] Giữ tương thích với backlog/replay/downstream cho đến khi đủ bằng chứng để contract schema cũ.

Triển khai phiên bản mới của một pipeline dữ liệu là **nối tiếp một lịch sử xử lý đang tồn tại**. Khi thiết kế version theo cả schema, state và kết quả; thử restore/replay trước khi cutover; kiểm soát quyền ghi; và quan sát chất lượng dữ liệu sau triển khai, hệ thống có thể thay đổi logic Java, topology batch/streaming hay chiến lược phân tán mà vẫn bảo vệ được tính đúng đắn của dữ liệu quá khứ và hiện tại.
