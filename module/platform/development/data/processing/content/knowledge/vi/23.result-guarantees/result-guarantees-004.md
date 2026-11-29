# Phạm vi của bảo đảm chính xác một lần (exactly-once)

Một pipeline nhận sự kiện đơn hàng từ message broker, chuẩn hóa mã sản phẩm, loại bản ghi không hợp lệ, join bảng tham chiếu rồi tổng hợp doanh thu theo ngày. Sau khi đã ghi số tiền của sự kiện `E-204` vào database, worker mất kết nối trước khi xác nhận tiến độ cho broker. Khi khởi động lại, broker gửi lại `E-204`. Nếu worker thực hiện `total = total + amount` lần nữa, báo cáo tăng sai. Nếu worker xác nhận đã xử lý sự kiện **trước** khi database ghi thành công rồi bị lỗi, số tiền của sự kiện có thể bị mất.

Các tình huống này dẫn đến câu hỏi: **“Chính xác một lần” là chính xác một lần ở đâu?** Trên mạng, trong code, trong trạng thái của bộ xử lý, tại một bảng database, hay trên toàn bộ chuỗi tác động tới hệ thống bên ngoài?

Trong chương **Bảo đảm kết quả** của module **DATA_PROCESSING**, bài học giải thích **phạm vi** và những điều kiện cần để tuyên bố *exactly-once*. Ta sẽ liên hệ tới chuẩn hóa, lọc, biến đổi, khử trùng lặp, gom nhóm, join và tổng hợp bằng Java Collections/Stream API; đồng thời phân tích batch, streaming, xử lý phân tán, state, cửa sổ thời gian, backpressure, lỗi, replay và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **at-most-once**, **at-least-once** và **exactly-once** theo kết quả/hiệu lực quan sát được, không nhầm với số lần code thực thi.
2. Nêu rõ **ranh giới bảo đảm**: nguồn, operator state, tiến độ nguồn, giao dịch của sink và tác dụng phụ bên ngoài.
3. Phân tích các điểm crash giữa **đọc, biến đổi, ghi kết quả, checkpoint và ack** để xác định nguy cơ mất hoặc đếm trùng.
4. Giải thích vai trò của **atomic commit**, transaction, idempotency key, dedup và checkpoint nhất quán.
5. Nhận diện điều mà cơ chế giao dịch của message broker hoặc framework streaming **có thể** bảo đảm và phần chúng **không tự bảo đảm** ở database/API khác.
6. Đọc ví dụ PostgreSQL + Java 17 dùng JDBC để cập nhật **tiến độ nguồn và tổng hợp trong cùng một transaction**.
7. Áp dụng hợp đồng cho batch, streaming có cửa sổ, join, retraction, dữ liệu đến muộn và thay đổi logic.
8. Viết ma trận kiểm thử sự cố và đối soát kết quả cuối sau retry, restart hoặc rescale.

## 2. Phân biệt một lần thực thi với một lần hiệu lực

Xét một sự kiện đã được định danh ổn định:

```text
Event:
  eventId      = E-204
  category     = PHONE
  currency     = USD
  amountCents  = 1200

Expected business effect:
  PHONE/USD tăng đúng 1200 cent vì E-204
```

Sau khi crash, code có thể:

```text
Attempt 1: đọc E-204 -> tính toán -> ghi kết quả -> mất ACK
Attempt 2: đọc E-204 -> kiểm tra đã commit -> bỏ qua ghi trùng
```

Sự kiện **được đọc và tính toán hai lần**, nhưng **tác dụng bền vững lên bảng tổng chỉ có một lần**. Đây là cách hiểu thực tế của **exactly-once effect** đối với phép tổng hợp này.

### Hai kiểu câu nói cần tránh đánh đồng

| Phát biểu | Có thể đúng không? | Vì sao? |
|---|---|---|
| “Callback xử lý mỗi event đúng một lần vật lý” | Không được mặc định | Retry/replay có thể gọi callback nhiều lần |
| “Mỗi event hợp lệ chỉ đóng góp một lần vào kết quả đã commit” | Có, nếu có cơ chế phù hợp | Dựa vào transaction/idempotency và danh tính event |
| “Một message chỉ được giao tới consumer đúng một lần” | Phụ thuộc giao thức cụ thể | Giao hàng, xử lý và commit là các ranh giới khác nhau |
| “Framework checkpoint thành công nên email chỉ được gửi một lần” | **Không tự suy ra** | Email nằm ngoài transaction của state/checkpoint |
| “Có exactly-once nên tổng doanh thu chắc chắn đúng” | **Sai** | Logic join fanout, currency, mapping, input sai vẫn gây kết quả sai |

**Exactly-once là hợp đồng về hiệu lực trong một phạm vi được chỉ rõ**, không phải phép màu ngăn mọi dòng code chạy lại, ngăn mọi lỗi nghiệp vụ hay làm mọi hệ bên ngoài tham gia cùng một giao dịch.

## 3. Ba ngữ nghĩa xử lý thường gặp

Giả sử một sink tăng tổng khi nhận event:

| Ngữ nghĩa | Cách hiểu về hiệu lực | Rủi ro chính |
|---|---|---|
| **At-most-once** | Event có thể không tạo hiệu lực; nếu tạo thì không quá một lần theo cơ chế đã chọn | Mất event khi lỗi |
| **At-least-once** | Event hợp lệ được thử lại để cuối cùng có hiệu lực nếu nguồn/đích còn sẵn sàng và retry thành công | Có thể tạo hiệu lực nhiều lần |
| **Exactly-once effect** | Mỗi event hợp lệ có đúng một hiệu lực đã commit trong **phạm vi đã định nghĩa**, khi các giả định vận hành được đáp ứng | Phải phối hợp tiến độ nguồn, state, sink và identity |

“At-least-once” không có nghĩa mạng hoặc hệ đích *bất chấp mọi sự cố vẫn chắc chắn* xử lý thành công. Retention nguồn, timeout, lỗi vĩnh viễn, dữ liệu không hợp lệ và giới hạn retry có thể khiến event không hoàn thành. Các từ trên mô tả cách xử lý **trùng hoặc mất khi retry trong một mô hình có điều kiện**, không thay thế SLA và chính sách lỗi.

### 3.1. At-most-once: xác nhận trước khi hoàn tất hiệu lực

```text
1. Đọc E-204 từ nguồn
2. Ack/commit offset ở nguồn
3. Xử lý và ghi database
4. Crash ở giữa bước 2 và 3

=> Nguồn có thể không gửi lại E-204.
=> Thiếu đóng góp 1200 cent.
```

Ưu điểm là tránh một số dạng redelivery; nhược điểm là có thể mất kết quả. Có thể phù hợp với một số telemetry cho phép mất mẫu, nhưng không phù hợp nếu mỗi giao dịch phải được đối soát.

### 3.2. At-least-once: chỉ xác nhận sau khi sink ghi

```text
1. Đọc E-204
2. Ghi database: total += 1200
3. Crash trước khi ack offset
4. Nguồn gửi lại E-204
5. Ghi database: total += 1200 lần nữa

=> Có nguy cơ đếm 2400 thay vì 1200.
```

Cách này có thể giảm nguy cơ mất record nếu replay được, nhưng phải bổ sung **idempotency/dedup** ở đúng phạm vi để không nhân đôi hiệu lực.

### 3.3. Exactly-once effect: kết quả và tiến độ gắn với nhau

Mục tiêu là không tồn tại trạng thái bền vững kiểu:

- **Progress đã đi qua E-204** nhưng **effect chưa commit**.
- **Effect đã commit** và lần replay **lại cộng effect một lần nữa**.

Một cách đạt mục tiêu trong **cùng database transactional** là ghi cả dấu đã xử lý và kết quả **trong một transaction**. Sau commit, cùng `eventId` không được tạo effect thứ hai. Nếu rollback, cả dấu đã xử lý và kết quả đều không được công bố.

## 4. Vẽ ranh giới bảo đảm trước khi nói “end-to-end”

Một pipeline:

```mermaid
flowchart LR
    A[Broker hoặc file nguồn] --> B[Source connector]
    B --> C[Normalize + Filter]
    C --> D[Dedup / Join / Window State]
    D --> E[Sink transactional]
    E --> F[Report hoặc bảng kết quả]
    D --> G[API / email / webhook ngoài]
    H[Checkpoint + source positions] -.-> B
    H -.-> D
    I[Commit protocol] -.-> E
```

Nếu một framework bảo đảm checkpoint của `D` nhất quán với vị trí đọc của `B`, điều đó **chưa đủ** để khẳng định lời gọi API `G` và giao dịch database `E` cũng được commit chính xác một lần.

### 4.1. Phạm vi nào đang được nói đến?

| Phạm vi | Câu hỏi kiểm chứng |
|---|---|
| **Giao nhận nguồn** | Khi crash, event có được replay? Offset/ack được quản lý ở đâu? |
| **Operator state** | State `HashMap`, keyed state, timer, watermark có khôi phục đúng snapshot? |
| **Kết quả nội bộ** | Một partial aggregate hoặc join pair có bị apply nhiều lần sau retry? |
| **Sink trong cùng transaction** | Progress và dữ liệu đích có commit/rollback cùng nhau? |
| **Sink ngoài transaction** | Có idempotency key, fencing, dedup hoặc cơ chế xác nhận riêng? |
| **Consumer đọc kết quả** | Có thấy kết quả tạm, aborted transaction hoặc revision cũ? |
| **Tác động nghiệp vụ cuối** | Có gửi email/charge tiền/gọi API hai lần dù bảng báo cáo đúng? |

Một thiết kế phải chỉ rõ **nguồn sự thật**, **identity**, **bắt đầu và kết thúc transaction**, **đường phục hồi**, **phạm vi ID** và **những side effect không nằm trong bảo đảm**.

### 4.2. “Một lần” đối với bản ghi nào?

Giả sử source có các event:

```text
E-204: OrderPlaced
E-204: bản gửi lại giống hệt do retry
E-205: OrderCorrected với số tiền mới
```

`E-204` gửi lại chỉ nên có một đóng góp. Nhưng `E-205` là **sự kiện sửa hợp lệ**, có thể cần rút đóng góp cũ và áp đóng góp mới. Không được coi mọi sự kiện có cùng `orderId` là duplicate.

**Business key**, **event ID**, **revision**, **source partition/offset** và **idempotency key** là những khái niệm khác nhau. Phải định nghĩa chúng trước khi tạo unique constraint hoặc bảng dedup.

## 5. Ma trận các điểm crash

Xét quá trình xử lý một event:

```text
read -> normalize -> update state -> write sink -> commit -> ack
```

| Điểm crash | Điều có thể còn lại | Điều kiện để không mất/nhân đôi |
|---|---|---|
| Trước khi đọc event | Chưa có hiệu lực | Nguồn còn event và cho đọc lại |
| Sau khi đọc, trước khi tính | Có dữ liệu trong RAM | Replay được, chưa ack thành công |
| Giữa lúc cập nhật state | Có thể có state tạm | Checkpoint/transaction không chứa cập nhật dở |
| Sau cập nhật RAM, trước khi ghi sink | State RAM không bền vững | Khôi phục state và source position nhất quán |
| Sau ghi sink, trước ghi marker | Sink có thể đã nhận effect | Transaction chung hoặc idempotent retry |
| Sau ghi marker, trước ghi sink | Progress đi trước effect | Không cho phép commit marker đơn lẻ |
| Sau transaction commit, trước ACK nguồn | Effect đã bền vững, nguồn có thể replay | Replay phải skip dựa trên committed progress/ID |
| Sau ACK nguồn | Nguồn không còn gửi lại theo progress | Phải chắc chắn effect bền vững theo hợp đồng |
| Sink timeout không rõ đã commit chưa | Kết quả bất định ở client | Query theo idempotency key/transaction ID, không cộng mù |

**Ranh giới đặc biệt nguy hiểm** là khoảng giữa **hai hệ không có transaction chung**: broker và database, database và email service, hoặc hai database khác nhau. Việc gọi hai API theo thứ tự không tạo atomicity giữa chúng.

## 6. Atomicity, idempotency và dedup là những công cụ khác nhau

### 6.1. Atomicity: hoặc tất cả, hoặc không gì cả

Một transaction cập nhật:

```text
1. INSERT processed_event(eventId)
2. UPDATE category_total
3. UPDATE consumer_progress
COMMIT
```

Nếu tất cả nằm trong **cùng transactional database** và transaction được dùng đúng, một lỗi trước commit dẫn tới rollback cả ba. Nếu commit thành công, cả ba trạng thái được công bố cùng nhau theo mức isolation và durability của database.

Nếu bước 2 gửi HTTP request ra ngoài, rollback database **không thu hồi HTTP request** ấy. Khi đó transaction chỉ bao phủ bảng trong database, không bao phủ effect bên ngoài.

### 6.2. Idempotency: lặp một lần hay nhiều lần có cùng hiệu lực

Ví dụ cho tổng một cửa sổ:

```text
Không idempotent:
  UPDATE report SET total = total + 1200

Có thể idempotent:
  UPSERT report[windowKey, revision] = completeNewValue
```

Nhưng một `UPSERT` không tự bảo đảm đúng. Nếu lần retry cũ có `revision=4` chạy sau lần mới `revision=5` và ghi đè `total`, kết quả cuối vẫn sai. Cần **quy tắc version/compare-and-set** hoặc giao dịch bảo đảm chỉ nhận revision phù hợp.

Một API có idempotency key cũng cần hợp đồng **thời gian giữ key**: nếu key hết hạn trước khi dữ liệu có thể replay, thao tác cũ có thể được thực hiện lại sau retention.

### 6.3. Dedup: nhận biết thông điệp đã được áp

Một bảng có unique key:

```sql
CREATE TABLE processed_events (
    event_id TEXT PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Đây chỉ là **ý tưởng nhận diện event**, chưa phải kiến trúc hoàn chỉnh. Bảng ID giúp chống áp lại event nếu việc **ghi ID và ghi effect nằm cùng transaction**. Nếu hai thao tác tách riêng:

```text
Ghi eventId trước -> crash trước effect => có thể mất effect
Ghi effect trước  -> crash trước eventId => có thể nhân đôi effect
```

Không dùng một `HashSet` trong RAM làm bằng chứng dedup bền vững sau khi restart. Và không dùng Bloom filter để quyết định bỏ giao dịch quan trọng: false positive có thể khiến event mới bị coi là đã xử lý.

## 7. Transaction kết hợp tiến độ nguồn và output

Một mô hình đáng chú ý là đặt **tiến độ xử lý nguồn** và **kết quả đầu ra** vào **cùng database**:

```mermaid
flowchart TD
    A[Nhận batch đã sắp theo source offset] --> B[BEGIN transaction]
    B --> C[Khóa dòng progress của source partition]
    C --> D[Event đã commit theo offset / eventId?]
    D -->|Đã commit| E[Không cộng effect lần nữa]
    D -->|Mới| F[Ghi processed_event + cập nhật totals]
    E --> G[Cập nhật next_offset]
    F --> G
    G --> H{Mọi cập nhật hợp lệ?}
    H -->|Có| I[COMMIT progress + effect cùng nhau]
    H -->|Không| J[ROLLBACK toàn bộ]
    I --> K[ACK nguồn khi thích hợp]
    J --> L[Retry / quarantine theo chính sách]
```

Nếu client chết ngay sau `COMMIT` nhưng trước `ACK` nguồn, nguồn có thể gửi lại batch. Lần xử lý sau đọc **progress đã commit** và không cộng lại effect. Nếu transaction rollback, progress và effect đều chưa commit, có thể replay.

Điều kiện để mô hình này đúng:

- Nguồn có thể replay đủ lâu, và snapshot/record identity không bị thay đổi ngoài hợp đồng.
- Progress đại diện cho một **prefix đầu vào đã xử lý đầy đủ**, không phải offset lớn nhất từng thấy giữa các task chưa hoàn tất.
- Effect và progress nằm trong một transaction đủ isolation/durability, cùng cơ sở dữ liệu hoặc một hệ có commit protocol phù hợp.
- Có kiểm soát đồng thời giữa nhiều consumer/attempt xử lý cùng partition.
- Bản ghi có ID ổn định và quy tắc dedup/revision phù hợp.
- Cơ chế ACK với nguồn **không xảy ra trước** khi đảm bảo kết quả đã bền vững.
- Downstream đọc kết quả ở mức isolation phù hợp, không coi dữ liệu chưa commit là kết quả cuối.

## 8. SQL thực tế: một projection có tiến độ và tác dụng cùng transaction

Ví dụ này dùng **PostgreSQL**. Ta quản lý một *projection* tổng hợp doanh thu theo `(currency, category)`. Tiến độ theo từng source partition và nhật ký ID đã xử lý nằm **trong cùng PostgreSQL database** với các tổng.

### 8.1. Schema

```sql
-- Tiến độ đã commit của từng partition cho từng projection.
CREATE TABLE projection_progress (
    projection_id      TEXT NOT NULL,
    source_partition   TEXT NOT NULL,
    next_offset        BIGINT NOT NULL CHECK (next_offset >= 0),
    PRIMARY KEY (projection_id, source_partition)
);

-- Dấu vết một event đã góp phần vào projection.
CREATE TABLE projection_events (
    projection_id      TEXT NOT NULL,
    event_id           TEXT NOT NULL,
    source_partition   TEXT NOT NULL,
    source_offset      BIGINT NOT NULL CHECK (source_offset >= 0),
    currency           TEXT NOT NULL,
    category           TEXT NOT NULL,
    amount_cents       BIGINT NOT NULL,
    PRIMARY KEY (projection_id, event_id),
    UNIQUE (projection_id, source_partition, source_offset)
);

-- Kết quả được duy trì cùng transaction.
CREATE TABLE projection_totals (
    projection_id      TEXT NOT NULL,
    currency           TEXT NOT NULL,
    category           TEXT NOT NULL,
    event_count        BIGINT NOT NULL CHECK (event_count >= 0),
    total_cents        BIGINT NOT NULL,
    PRIMARY KEY (projection_id, currency, category)
);
```

**Phạm vi ID:** `(projection_id, event_id)` phải nhận diện duy nhất **một sự kiện bất biến**. Nếu một event được sửa bằng revision, phải phát sự kiện sửa mới có ID/revision được định nghĩa riêng và logic **retract/correction**, không ghi đè dữ liệu cũ dưới cùng ID rồi coi là duplicate.

**Phạm vi tiến độ:** ví dụ học tập dùng nguồn giả lập có offset `0,1,2,...` **liên tiếp trong từng partition**. Nguồn thật như Kafka có thể quan sát các **khoảng nhảy offset** do compaction, control record, aborted transaction hoặc lọc/đọc theo cơ chế riêng; không được áp quy tắc “offset mới luôn phải bằng next_offset” của ví dụ này cho mọi Kafka topic. Với nguồn thật, adapter phải cung cấp hợp đồng **prefix của các record có thể đọc** và tiến độ tương ứng.

### 8.2. Ghi kết quả khi eventId chưa xuất hiện

Trong một transaction, quy trình logic:

```sql
-- 1. Tạo/khóa progress theo (projection_id, source_partition).
-- 2. Kiểm tra source offset và tính prefix đã xử lý.

-- 3. Thử ghi event vào nhật ký theo unique key.
INSERT INTO projection_events (
    projection_id, event_id, source_partition, source_offset,
    currency, category, amount_cents
)
VALUES (
    'sales-v1', 'E-204', 'sales-0', 0,
    'USD', 'PHONE', 1200
)
ON CONFLICT (projection_id, event_id) DO NOTHING;

-- 4. CHỈ NẾU insert ở bước 3 tạo đúng một dòng:
INSERT INTO projection_totals (
    projection_id, currency, category, event_count, total_cents
)
VALUES ('sales-v1', 'USD', 'PHONE', 1, 1200)
ON CONFLICT (projection_id, currency, category)
DO UPDATE SET
    event_count = projection_totals.event_count
                  + EXCLUDED.event_count,
    total_cents = projection_totals.total_cents
                  + EXCLUDED.total_cents;

-- 5. Cập nhật progress của partition (không shown ở đoạn SQL ngắn).
-- 6. COMMIT tất cả trong cùng transaction.
```

Đoạn SQL trên **minh họa thứ tự**; bước 4 phải phụ thuộc vào số dòng **thật sự được insert** ở bước 3. Nếu event đã có, **không** cập nhật totals lần nữa. Ví dụ Java tiếp theo thực hiện điều kiện đó và cập nhật progress.

Không đặt toàn bộ công việc vào một transaction khổng lồ theo mọi dữ liệu từ trước tới nay. Có thể commit **batch nhỏ có ranh giới rõ**, đo thời gian khóa, WAL, contention, latency và khả năng retry.

## 9. Java 17 + JDBC: effect và progress cùng transaction

Ví dụ hoàn chỉnh dưới đây sử dụng Java 17 và JDBC. Cần database đã tạo ba bảng ở mục 8, một PostgreSQL JDBC driver tương thích và biến môi trường kết nối khi chạy. Đây là minh họa **từ một luồng nguồn có partition và offset liền nhau**; nó tập trung vào atomicity và idempotency, không phải consumer Kafka hoàn chỉnh.

Mỗi event có `eventId` bất biến, `offset`, `currency`, `category` và `amountCents`. Producer/adapter phải đảm bảo record của một partition được giao đầy đủ theo offset, không nhảy qua những record chưa xử lý.

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

public class ExactlyOnceScopeJdbcDemo {
    record Event(
            String eventId,
            long offset,
            String currency,
            String category,
            long amountCents
    ) {}

    static void validate(Event event) {
        Objects.requireNonNull(event, "event");
        if (event.offset() < 0 || event.offset() == Long.MAX_VALUE
                || event.eventId() == null
                || !event.eventId().matches("[A-Za-z0-9_-]+")
                || event.currency() == null
                || !event.currency().matches("[A-Z]{3}")
                || event.category() == null
                || !event.category().matches("[A-Z0-9_-]+")) {
            throw new IllegalArgumentException(
                    "Event thiếu identity/offset/category hợp lệ");
        }
    }

    static long lockProgress(
            Connection db, String projection, String partition
    ) throws SQLException {
        try (PreparedStatement insert = db.prepareStatement(
                "INSERT INTO projection_progress "
                + "(projection_id, source_partition, next_offset) "
                + "VALUES (?, ?, 0) ON CONFLICT DO NOTHING")) {
            insert.setString(1, projection);
            insert.setString(2, partition);
            insert.executeUpdate();
        }

        try (PreparedStatement select = db.prepareStatement(
                "SELECT next_offset FROM projection_progress "
                + "WHERE projection_id=? AND source_partition=? "
                + "FOR UPDATE")) {
            select.setString(1, projection);
            select.setString(2, partition);
            try (ResultSet rs = select.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("Thiếu progress");
                }
                return rs.getLong(1);
            }
        }
    }

    static void verifySameEvent(
            Connection db, String projection, Event event
    ) throws SQLException {
        try (PreparedStatement select = db.prepareStatement(
                "SELECT currency, category, amount_cents "
                + "FROM projection_events "
                + "WHERE projection_id=? AND event_id=?")) {
            select.setString(1, projection);
            select.setString(2, event.eventId());
            try (ResultSet rs = select.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("Missing dedup row");
                }
                if (!rs.getString(1).equals(event.currency())
                        || !rs.getString(2).equals(event.category())
                        || rs.getLong(3) != event.amountCents()) {
                    throw new SQLException(
                            "Cùng eventId nhưng payload thay đổi");
                }
            }
        }
    }

    static void applyIfNew(
            Connection db,
            String projection,
            String partition,
            Event event
    ) throws SQLException {
        int inserted;
        try (PreparedStatement insert = db.prepareStatement(
                "INSERT INTO projection_events "
                + "(projection_id, event_id, source_partition, "
                + "source_offset, currency, category, amount_cents) "
                + "VALUES (?, ?, ?, ?, ?, ?, ?) "
                + "ON CONFLICT (projection_id, event_id) DO NOTHING")) {
            insert.setString(1, projection);
            insert.setString(2, event.eventId());
            insert.setString(3, partition);
            insert.setLong(4, event.offset());
            insert.setString(5, event.currency());
            insert.setString(6, event.category());
            insert.setLong(7, event.amountCents());
            inserted = insert.executeUpdate();
        }

        if (inserted == 0) {
            // Đã có dấu ID -> kiểm tra không có event khác
            // lạm dụng cùng ID. Không cộng doanh thu lần hai.
            verifySameEvent(db, projection, event);
            return;
        }

        try (PreparedStatement upsert = db.prepareStatement(
                "INSERT INTO projection_totals "
                + "(projection_id, currency, category, "
                + "event_count, total_cents) "
                + "VALUES (?, ?, ?, 1, ?) "
                + "ON CONFLICT (projection_id, currency, category) "
                + "DO UPDATE SET "
                + "event_count = projection_totals.event_count "
                + "+ EXCLUDED.event_count, "
                + "total_cents = projection_totals.total_cents "
                + "+ EXCLUDED.total_cents")) {
            upsert.setString(1, projection);
            upsert.setString(2, event.currency());
            upsert.setString(3, event.category());
            upsert.setLong(4, event.amountCents());
            upsert.executeUpdate();
        }
    }

    static void saveProgress(
            Connection db, String projection, String partition,
            long nextOffset
    ) throws SQLException {
        try (PreparedStatement update = db.prepareStatement(
                "UPDATE projection_progress SET next_offset=? "
                + "WHERE projection_id=? AND source_partition=?")) {
            update.setLong(1, nextOffset);
            update.setString(2, projection);
            update.setString(3, partition);
            if (update.executeUpdate() != 1) {
                throw new SQLException("Progress bị mất");
            }
        }
    }

    static void processPartition(
            String url, String user, String password,
            String projection, String partition,
            List<Event> input,
            boolean failBeforeCommit
    ) throws SQLException {
        if (projection == null || projection.isBlank()
                || partition == null || partition.isBlank()) {
            throw new IllegalArgumentException(
                    "Projection/partition không hợp lệ");
        }

        List<Event> ordered = new ArrayList<>(input);
        for (Event event : ordered) {
            validate(event);
        }
        ordered.sort(Comparator.comparingLong(Event::offset));

        // Mỗi lần xử lý dùng connection/transaction riêng.
        try (Connection db = DriverManager.getConnection(
                url, user, password)) {
            db.setAutoCommit(false);
            try {
                // FOR UPDATE bảo vệ tiến độ cùng partition
                // khỏi hai worker commit cạnh tranh.
                long next = lockProgress(db, projection, partition);

                for (Event event : ordered) {
                    if (event.offset() < next) {
                        continue; // Offset đã commit từ lần trước.
                    }
                    if (event.offset() != next) {
                        throw new IllegalStateException(
                                "Nguồn bị thiếu offset: " + next);
                    }

                    applyIfNew(db, projection, partition, event);
                    next = Math.addExact(next, 1L);
                }

                saveProgress(db, projection, partition, next);

                if (failBeforeCommit) {
                    throw new IllegalStateException(
                            "Injected crash BEFORE COMMIT");
                }

                // Effect + dedup marker + progress commit cùng nhau.
                db.commit();
            } catch (SQLException | RuntimeException ex) {
                try {
                    db.rollback();
                } catch (SQLException rollbackError) {
                    ex.addSuppressed(rollbackError);
                }
                throw ex;
            }
        }
    }

    static void showTotals(
            String url, String user, String password,
            String projection
    ) throws SQLException {
        try (Connection db = DriverManager.getConnection(
                url, user, password);
             PreparedStatement query = db.prepareStatement(
                "SELECT currency, category, event_count, total_cents "
                + "FROM projection_totals "
                + "WHERE projection_id=? ORDER BY currency, category")) {
            query.setString(1, projection);
            try (ResultSet rs = query.executeQuery()) {
                while (rs.next()) {
                    System.out.println(
                            rs.getString(1) + "/" + rs.getString(2)
                            + " count=" + rs.getLong(3)
                            + " cents=" + rs.getLong(4));
                }
            }
        }
    }

    public static void main(String[] args) throws SQLException {
        String url = System.getenv("JDBC_URL");
        String user = System.getenv("JDBC_USER");
        String password = System.getenv("JDBC_PASSWORD");
        if (url == null || user == null || password == null) {
            System.out.println(
                    "Cần JDBC_URL, JDBC_USER, JDBC_PASSWORD");
            return;
        }

        // Dùng projection ID riêng trong database học tập.
        String projection = "sales-demo-v1";
        List<Event> part0 = List.of(
                new Event("E-01", 0, "USD", "PHONE", 1200),
                new Event("E-02", 1, "USD", "LAPTOP", 2500),
                new Event("E-03", 2, "USD", "PHONE", 300),
                new Event("E-04", 3, "USD", "PHONE", -100),
                new Event("E-05", 4, "USD", "BOOK", 500)
        );

        try {
            processPartition(url, user, password,
                    projection, "sales-0", part0, true);
        } catch (IllegalStateException expected) {
            System.out.println("ROLLBACK trước COMMIT");
        }

        processPartition(url, user, password,
                projection, "sales-0", part0, false);
        // Mô phỏng broker gửi lại đúng batch sau COMMIT.
        processPartition(url, user, password,
                projection, "sales-0", part0, false);

        // Một eventId đã có lại xuất hiện ở partition khác.
        // Dedup theo ID sẽ không cộng E-03 lần thứ hai.
        processPartition(url, user, password,
                projection, "sales-1",
                List.of(new Event("E-03", 0, "USD", "PHONE", 300)),
                false);

        showTotals(url, user, password, projection);
    }
}
```

Với database thử nghiệm chưa có dữ liệu của `sales-demo-v1`, kết quả kỳ vọng:

```text
ROLLBACK trước COMMIT
USD/BOOK count=1 cents=500
USD/LAPTOP count=1 cents=2500
USD/PHONE count=3 cents=1400
```

Tổng cuối là `4400` cent với năm sự kiện duy nhất. Lần thử đầu rollback **cả event log, totals và progress**; lần kế tiếp commit, các lần phát lại cùng offset hoặc cùng `eventId` không cộng thêm effect.

### 9.1. Vì sao ví dụ có phạm vi được bảo đảm rõ?

1. **PostgreSQL là nơi commit duy nhất** cho `projection_progress`, `projection_events` và `projection_totals`.
2. `SELECT ... FOR UPDATE` khóa progress của partition để hai attempt không đồng thời tiến cùng một cursor và double-process prefix đó.
3. Unique key `(projection_id,event_id)` chống đóng góp hai lần khi cùng sự kiện xuất hiện ở nhiều partition. Khi insert bị bỏ qua, code kiểm tra nội dung đã ghi không mâu thuẫn với event mới.
4. Phép cộng chỉ xảy ra nếu insert nhật ký event thành công trong **cùng transaction**.
5. Nếu một bước lỗi, rollback không công bố bất kỳ phần nào của batch.
6. Nếu commit thành công nhưng client chưa nhận ACK, khi phát lại database vẫn có progress/event markers để chống áp effect lần nữa.

### 9.2. Những điều demo **không** bảo đảm

- Không thực hiện consume/commit Kafka thật; đoạn code giả định một **nguồn có offset liên tiếp**. Kafka thực tế có thể có gap, log compaction và nhiều consumer rebalance; adapter phải quản lý prefix/offset đúng API.
- Không có **fencing theo thế hệ consumer** ở bên ngoài database. Row lock bảo vệ việc cập nhật progress; còn việc giành quyền sở hữu partition, tránh worker cũ tiếp tục gọi external API và xác nhận offset phải được thiết kế riêng.
- Không xử lý event-time window, join nhiều luồng, state ngoài PostgreSQL hoặc correction/retraction. Nếu cần những phép đó, phải giữ tương ứng trong transaction/checkpoint hoặc thiết kế idempotent result.
- Không có gửi email, gọi payment API, object storage hay broker output. **Không tuyên bố exactly-once cho các side effect ấy**.
- Không có retry cho deadlock, serialization failure, lock timeout và lỗi kết nối bất định sau `COMMIT`. Trong production cần kiểm tra trạng thái transaction bằng khóa bền vững và retry có giới hạn; **đừng tự suy rằng timeout nghĩa là rollback**.
- Nguồn phải đủ ổn định; nếu event cùng ID nhưng payload thay đổi, code **báo lỗi**. Sửa dữ liệu hợp lệ phải được mô hình hóa thành revision/correction theo hợp đồng, không âm thầm bỏ qua.
- Đoạn code không hạn chế batch size, timeout, kết nối hay memory của input `List`; production phải có bounded batch/in-flight, backpressure và các ngưỡng tài nguyên.
- Một projection có thể xử lý nhiều partition và cùng group key. PostgreSQL dùng row-level concurrency control cho aggregate; các khóa nóng vẫn có thể tạo lock contention, phải đo và tối ưu mà không phá tính đúng.
- Kích thước `projection_events` tăng theo số event; nếu xóa marker quá sớm trong khi nguồn còn có thể replay, bảo đảm dedup xuyên partition có thể bị mất. Cần chính sách retention/compaction phù hợp hợp đồng.
- Đây là **mẫu sử dụng transaction**, không phải chứng minh tính chính xác nghiệp vụ của mọi bước chuẩn hóa, map, join hoặc tỷ giá. QA chuyên môn và kiểm chứng trên nguồn thật là công việc riêng.

## 10. Checkpoint nhất quán: bảo đảm của operator state có giới hạn

Đối với streaming có state, framework thường quản lý:

```text
source offsets/positions
    + keyed state (dedup, join, aggregate)
    + timers/window state
    + checkpoint metadata
```

Mục tiêu của một checkpoint nhất quán là khi khôi phục, **vị trí nguồn và state tương ứng cùng một prefix dữ liệu**. Nếu state đã cộng event E-204 nhưng offset khôi phục vẫn đứng trước E-204, replay có thể cộng lại lần hai. Nếu offset đã tiến qua E-204 nhưng state chưa lưu hiệu lực, kết quả bị thiếu.

### 10.1. Minh họa ranh giới checkpoint

```text
Input offsets: 0 1 2 3 4 5 6 7 ...

Checkpoint C:
  source next position = 5
  state includes all accepted effects for offsets 0..4

Crash after processing 5,6 but before C2:
  restore checkpoint C
  replay offsets 5,6,...
```

Các phép tính cho offset 5,6 có thể được thực hiện lại. **Chúng không được tạo hiệu lực bền vững trùng ở output đã công bố**, nếu muốn bảo đảm exactly-once effect. Muốn vậy, sink phải phối hợp với checkpoint hoặc có cơ chế idempotency riêng.

### 10.2. Checkpoint và sink phải được phối hợp

| Phần hệ thống | Cần điều gì? |
|---|---|
| Replayable source | Có thể đọc lại sau restart từ checkpoint |
| Checkpoint | Chụp state và source positions một cách nhất quán |
| Stateful operator | Restore đủ keyed state/timer và metadata/version |
| Sink transactional | Chỉ công bố output tương ứng với checkpoint thành công theo commit protocol |
| Sink idempotent | Duplicate replay không tạo effect mới theo key/revision |
| External side effect | Cần hợp đồng bổ sung; checkpoint đơn lẻ chưa đủ |

**Checkpoint đúng của framework không tự biến một lệnh `HTTP POST` tùy ý thành exactly-once**. Nếu callback gọi API trước khi checkpoint hoàn tất, framework có thể rollback state và chạy lại callback, còn API ngoài đã nhận request lần đầu.

### 10.3. 2-phase commit ở mức ý tưởng

Trong một số hệ, sink hỗ trợ một giao thức hai giai đoạn:

```text
1. Ghi output vào transaction/staging cho checkpoint C.
2. PREPARE: kết quả chưa hiện với consumer cuối.
3. Checkpoint C hoàn tất một cách nhất quán.
4. COMMIT: sink công bố output của C.
5. Sau crash, coordinator quyết định commit/abort
   transaction dựa vào trạng thái đã lưu.
```

Điều này đòi hỏi sink có transaction hoặc commit protocol thích hợp, lưu transaction IDs bền vững, hỗ trợ phục hồi, xử lý timeouts/orphan transactions và giữ đúng isolation. **Không thể áp trực tiếp 2PC lên email hoặc HTTP API không hỗ trợ giao dịch**.

Những hệ thống có thể dùng transactional log, snapshot/table commit hay idempotent upsert thay cho 2PC cổ điển; cơ chế chi tiết phụ thuộc framework và sink được chọn.

## 11. Exactly-once ở Kafka và hệ xử lý streaming: hiểu đúng phạm vi

### 11.1. Kafka producer idempotence và transactions

Kafka cung cấp cơ chế producer idempotence và giao dịch có thể giúp tránh duplicate record khi producer retry, đồng thời phối hợp việc ghi vào nhiều topic/partition và cập nhật consumer offsets **trong transaction Kafka** cho các mẫu read–process–write phù hợp.

Nhưng cần phân biệt:

- **Idempotent producer** xử lý những lần gửi lại thuộc phạm vi producer/protocol của Kafka; không tự dedup những **business event** có ID trùng do nhiều producer hoặc nguồn phát lặp.
- **Kafka transaction** có thể tạo atomic visibility cho output topic và offsets được gắn vào transaction khi dùng đúng API và consumer isolation như `read_committed`.
- Nếu ứng dụng đọc Kafka rồi ghi **PostgreSQL, gửi email hoặc gọi hệ thanh toán**, transaction Kafka **không tự bao phủ** các effect ngoài Kafka.
- Một consumer dùng isolation không phù hợp có thể nhìn thấy record không mong muốn từ transaction bị abort theo cơ chế cụ thể.

Vì vậy, câu “Kafka có exactly-once” **không** có nghĩa bất kỳ pipeline Kafka → arbitrary external API đều có exactly-once effect.

### 11.2. Flink hoặc engine tương đương

Một engine streaming có checkpoint nhất quán có thể bảo đảm state nội bộ không mất/nhân đôi hiệu lực khi khôi phục **trong mô hình nguồn replay được và cấu hình phù hợp**. Đầu ra end-to-end vẫn phụ thuộc vào connector/sink:

| Sink | Cần làm rõ |
|---|---|
| Transactional database sink | Commit cùng checkpoint hoặc dùng pattern progress+effect trong DB |
| Kafka sink transactional | Transaction IDs, epoch/fencing, checkpoint và isolation |
| Files/table storage | Staging, manifest, transaction log/snapshot publish |
| Redis/counter tăng dần | Tăng delta khi replay có đếm trùng không? |
| Email/webhook | Có idempotency token và cách tra cứu effect hay không? |
| Dashboard chỉ append | Có đọc nhiều revision như nhiều giao dịch không? |

Không suy kết quả từ tên sản phẩm. Cần đọc **hợp đồng của connector và phiên bản đang sử dụng**, vì một framework có thể cung cấp chính sách khác nhau cho từng sink và mode xử lý.

## 12. Transactional outbox, inbox và side effect bên ngoài

Không phải mọi hệ đều hỗ trợ transaction chung giữa nguồn và đích. Khi có database và message broker, hai mẫu thường gặp:

### 12.1. Transactional outbox

Trong **một database transaction**:

```text
BEGIN
  cập nhật nghiệp vụ
  INSERT outbox(id, payload, status)
COMMIT
```

Một relay đọc outbox và gửi message ra broker. Nếu relay crash sau khi gửi nhưng trước khi đánh dấu đã gửi, nó có thể gửi lại **cùng message ID**. Vì thế **outbox tránh được khe hở giữa cập nhật database và ý định phát message**, nhưng delivery ra broker vẫn thường **at-least-once**; consumer cần dedup/idempotency.

### 12.2. Transactional inbox

Consumer nhận message, lưu ID vào **inbox/processed marker** cùng transaction cập nhật nghiệp vụ:

```text
BEGIN
  INSERT inbox(messageId) ON CONFLICT DO NOTHING
  nếu mới: áp effect nghiệp vụ
COMMIT
```

Nếu broker giao lại ID cũ, consumer không áp effect lần nữa. Cần giữ marker đủ lâu cho khoảng thời gian replay, và dùng unique key/trạng thái giao dịch nhất quán.

### 12.3. Email, webhook, payment API

Nếu một service **không hỗ trợ idempotency key**, không có transaction hoặc không cho kiểm tra kết quả theo request ID, thì client không thể nói chung chung rằng retry sau timeout sẽ có hiệu lực đúng một lần. Một response timeout có thể xảy ra **sau khi bên kia đã thực hiện effect**.

Các lựa chọn tùy tác động:

- Dùng API có idempotency key được lưu bền vững với TTL đủ dài.
- Truy vấn trạng thái giao dịch trước khi retry khi bên ngoài hỗ trợ.
- Thiết kế workflow có **bù trừ (compensation)** và đối soát hậu kiểm.
- Dùng outbox/inbox và trạng thái nghiệp vụ rõ, chấp nhận rằng delivery có thể lặp nhưng effect cần được kiểm soát ở đích.
- Nếu không đạt được bảo đảm, **công bố giới hạn** thay vì đặt nhãn exactly-once cho toàn chuỗi.

## 13. Batch và việc “chỉ chạy một lần”

Batch hữu hạn có thể chia dữ liệu thành các **work unit** bất biến: file, ngày, source partition hoặc khoảng offset. Kết quả mỗi unit được ghi tạm, xác minh rồi commit. Khi restart, chỉ skip những unit đã commit với fingerprint nguồn và logic version phù hợp.

```text
unit U-17:
  sourceSnapshot = snapshot-041
  logicVersion   = sales-v3
  output         = staging/U-17/attempt-2
  commitMarker   = COMMITTED with checksum
```

### 13.1. Tính đúng trong batch

- Nếu unit chưa commit, chạy lại toàn unit phải **không** để lại effect trùng.
- Nếu unit đã commit, lần chạy lại cần đọc/xác minh artifact rồi skip.
- Kết quả tổng có thể được dựng từ **mỗi committed unit đúng một lần**.
- Nếu sửa nguồn hoặc logic, không reuse kết quả cũ dưới cùng version mà không kiểm tra.
- Với nhiều file output, cần commit protocol/manifest nhất quán; một file tạm chưa phải completed.

Một batch chạy đúng một lần **trong một lịch chạy không lỗi** chưa chứng minh exactly-once sau retry/crash. Cần chủ động gây lỗi trước/sau các điểm commit.

### 13.2. Exactness của aggregate khi phân chia

`SUM/COUNT` có thể tính partial rồi merge nếu mọi phần dữ liệu đúng phạm vi:

```text
globalSum = SUM(partialSum của các unit đã commit)
```

Nhưng:

- `AVG` phải merge `(sum,count)`, không cộng các average.
- `COUNT(DISTINCT)` không cộng distinct count của các unit có thể có giao nhau.
- Join nhiều-nhiều có thể nhân bản ghi **đúng theo quan hệ** hoặc do lỗi uniqueness; exactly-once không làm fanout biến mất.
- Với tiền nhiều currency, không cộng các đơn vị khác nhau.
- Correction phải có version và rút đóng góp cũ, không chỉ thêm bản mới.

Exactly-once chỉ xử lý **số lần áp effect của input đã được định nghĩa**; tính đúng của thuật toán xử lý dữ liệu còn phải kiểm chứng riêng.

## 14. Streaming theo cửa sổ: một event một lần, kết quả có thể nhiều phiên bản

Một cửa sổ năm phút:

```text
W0 = [10:00, 10:05)
```

Kết quả có thể phát:

```text
10:05 ON_TIME  W0 count=2 total=300 revision=1
10:06 UPSERT   W0 count=3 total=350 revision=2
10:07 FINAL    W0 count=3 total=350 revision=3
```

Đây là **ba phiên bản của cùng kết quả cửa sổ**, không phải ba lần cộng thêm 300, 350, 350 vào doanh thu. Một hệ **append-only** không phân biệt revision có thể tạo số liệu sai dù mỗi bản cập nhật đều được hệ thống chuyển đi exactly-once.

### 14.1. Ba khóa không được đánh đồng

| Khóa | Mục đích |
|---|---|
| `eventId` hoặc `sourcePartition+offset` | Phân biệt event đầu vào/replay |
| `(groupKey,windowStart,windowEnd,logicVersion)` | Phân biệt **bản tổng hợp** |
| `revision/transactionId` | Phân biệt **phiên bản cập nhật** của cùng bản tổng hợp |

Nếu sink nhận revision 3 trước revision 2 do truyền khác thứ tự, phải ngăn revision 2 ghi đè kết quả mới hơn. Một số hệ dùng changelog/upsert/retraction; một số chỉ phát final. Cần giữ chính xác hợp đồng của downstream.

### 14.2. Watermark, late event và exactly-once

**Watermark không phải cơ chế dedup.** Một event có thể bị replay trong cửa sổ còn mở; nếu không nhận diện ID, tổng sẽ tăng hai lần. Ngược lại, một event hợp lệ đến sau hạn final có thể bị xử lý theo đường `TOO_LATE`/side output, không góp vào kết quả chính theo **chính sách đã công bố**.

Vì thế, ngay cả một pipeline có bảo đảm exactly-once effect trong phạm vi **các event được chấp nhận**, nó vẫn có thể:

- Chuyển event rất muộn sang luồng đối soát;
- Phát nhiều revision của cùng cửa sổ;
- Cần backfill hoặc correction cho một partition quá khứ;
- Thay đổi kết quả khi logic/schema/reference version đổi.

Không tuyên bố rằng exactly-once đồng nghĩa “không bao giờ có dữ liệu muộn” hoặc “báo cáo final sẽ không bao giờ được sửa”.

## 15. Join, dedup, retraction và thứ tự: nơi bảo đảm dễ bị hiểu sai

### 15.1. Join một-nhiều và nhiều-nhiều

Nếu một order hợp lệ được join với ba dòng sản phẩm tương ứng ba bản ghi tham chiếu và join rule cho phép ba match, kết quả có thể gồm ba dòng dù input order chỉ một lần. Đây không phải lỗi retry; đó là **cardinality của join**.

Nếu bảng tham chiếu đáng lẽ mỗi `productId` chỉ có một dòng, ba match lại là **lỗi uniqueness hoặc version dữ liệu**, không được giải quyết bằng cách bật exactly-once.

### 15.2. Stable identity cho cặp join

Một cặp join có thể được định danh bằng:

```text
(leftEventId, rightEventId, joinRuleVersion)
```

Nếu hai phía replay, sink có thể upsert/insert với unique key để tránh phát effect trùng. Nhưng phải xác định:

- Các event ID có ổn định và duy nhất trong phạm vi cần dùng không?
- Một event có thể tham gia nhiều cặp hợp lệ không?
- Khi một phía được correction, cặp cũ có cần rút lại không?
- Có event nào đến muộn sau khi state interval join đã bị dọn không?

Một `Set<leftEventId>` để dedup đầu ra join có thể **làm mất các match hợp lệ** khi một left event có nhiều right event.

### 15.3. Thứ tự và phép toán không giao hoán

Với `SUM(long)` không overflow, đóng góp từ nhiều partition có thể được cộng theo thứ tự khác nhau mà ra cùng số. Nhưng:

- `FIRST/LAST` cần tie-break theo event time/sequence;
- `double` có sai số làm tròn phụ thuộc thứ tự;
- update/delete/retraction cần biết bản trước của fact;
- CEP liên tiếp phụ thuộc chuỗi sự kiện, không chỉ tập ID;
- aggregate có kết quả phụ thuộc snapshot mapping phải cố định version.

Exactly-once effect không tự cung cấp thứ tự event time, cũng không tự làm các phép toán không kết hợp trở thành kết hợp.

## 16. Tính xác định và tính tái lập

Giả sử cùng E-204 được xử lý lần đầu lúc 10:00 và retry lúc 10:02:

```java
// Nguy hiểm nếu yêu cầu tái lập đúng cùng output khi retry:
Instant processedAt = Instant.now();
double exchangeRate = rateService.currentRate();
String bucket = randomBucket();
```

Nếu lần retry tạo output khác, cơ chế dedup theo event ID có thể ngăn effect trùng nhưng lại phải quyết định **phiên bản kết quả nào được commit**. Khi cần reproducibility, nên:

- Sử dụng `eventTime` thay cho thời gian thực thi nếu phù hợp nghiệp vụ.
- Chốt `mappingVersion`, `schemaVersion`, `FX rate version` và logic version.
- Dùng stable ID/seed cho các quyết định cần tái lập.
- Giữ input snapshot, event payload và nguồn tham chiếu đủ để backfill.
- Không tự gọi dịch vụ ngoài có state thay đổi mà không lưu kết quả/phiên bản theo hợp đồng.

**Deterministic processing** giúp tái lập, nhưng **không thay thế atomic sink**. Ngược lại, transaction/idempotency bảo vệ effect trong một phạm vi, nhưng **không sửa logic nghiệp vụ sai** hoặc input thay đổi giữa các lần retry.

## 17. Xử lý phân tán và các attempt cạnh tranh

Khi nhiều worker xử lý cùng partition do rebalance, lease timeout hoặc retry, có thể xảy ra:

```text
Worker A lấy lease thế hệ 7, xử lý chậm.
Lease hết hạn.
Worker B lấy lease thế hệ 8, xử lý cùng dữ liệu.
Worker A quay lại và cố ghi output cũ.
```

Chỉ có “lease hết hạn” không đủ ngăn A ghi muộn. Có thể cần:

- **Fencing token/epoch:** sink từ chối ghi từ thế hệ cũ.
- Khóa hàng hoặc transaction với constraint để chỉ một commit hợp lệ.
- Compare-and-set trên source progress hoặc result revision.
- Output staging theo attempt và publish chỉ một attempt thắng.
- Idempotency key cho event/result để duplicate work không tạo duplicate effect.

### 17.1. Tiến độ nhiều partition

Nếu partition 0 đã commit offset đến 100 và partition 1 đến 40, không có một giá trị `globalLastOffset=100` thay thế được cả hai. Progress phải gắn với **định danh partition/nguồn và phiên bản** phù hợp.

Nếu xử lý song song nhiều record **trong cùng partition**, không được commit offset lớn nhất khi những offset nhỏ hơn còn đang xử lý. Cần **contiguous processed prefix**, hoặc một cơ chế đánh dấu kết quả riêng cho từng record với quy tắc tổng hợp tiến độ an toàn.

### 17.2. Shuffle, retry và speculative execution

Trong batch phân tán, mapper có thể gửi block shuffle rồi crash. Task retry có thể tạo lại block; reducer phải nhận đúng attempt/commit marker hoặc dedup partial phù hợp. Nếu reducer cộng partial từ hai attempt của cùng unit, output có thể bị nhân hai lần.

Trong streaming, rescaling cần migrate keyed state, timer, source positions và metadata tương ứng. Chỉ đổi `hash(key) mod workerCount` rồi tạo state rỗng có thể làm mất dedup history, interval join pending events và cửa sổ đang mở.

### 17.3. Backpressure không được làm mất bảo đảm

Khi sink quá tải, hàng đợi trong RAM đầy:

- Tạm dừng hoặc giảm poll, giữ message chưa ack ở nguồn có replay/retention.
- Giới hạn in-flight records/bytes và retry budget.
- Dùng durable queue khi cần hấp thụ burst dài.
- Không xác nhận source offset chỉ vì event đã vào `ArrayBlockingQueue`.
- Nếu cần bỏ dữ liệu theo chính sách telemetry, phải đổi hợp đồng độ chính xác và đối soát riêng.

Một hệ có exactly-once effect **không mặc nhiên có throughput vô hạn**. Nếu nguồn đến nhanh hơn sink lâu dài, phải có backpressure hoặc mở rộng tài nguyên mà vẫn giữ các ranh giới commit.

## 18. Kiểm thử bảo đảm bằng sự cố có chủ đích

**Test không có lỗi** chỉ chứng minh rằng chương trình cho output đúng trên một lịch thực thi; nó không chứng minh bảo đảm sau replay.

### 18.1. Ground truth

Với tập hữu hạn đã chốt:

```text
E-01 USD PHONE  +1200
E-02 USD LAPTOP +2500
E-03 USD PHONE   +300
E-04 USD PHONE   -100
E-05 USD BOOK    +500
```

Kết quả theo ID hợp lệ duy nhất:

| Nhóm | Count | Tổng cent |
|---|---:|---:|
| USD/PHONE | 3 | 1.400 |
| USD/LAPTOP | 1 | 2.500 |
| USD/BOOK | 1 | 500 |
| **Tổng** | **5** | **4.400** |

Lần xử lý lại cùng ID/payload sau crash **không được** đổi các tổng. Nếu một event là correction hợp lệ có ID mới, baseline phải cập nhật theo hợp đồng correction trước khi so sánh.

### 18.2. Ma trận điểm gây lỗi

| Trường hợp thử | Điều phải kiểm tra |
|---|---|
| Crash trước khi đọc event | Nguồn còn replay được, không có effect thiếu |
| Crash sau đọc trước cập nhật state | Replay tạo cùng kết quả cuối |
| Crash giữa cập nhật dedup marker và totals trong transaction | Cả hai rollback |
| Crash sau ghi totals trước cập nhật progress trong transaction | Không có trạng thái commit một nửa |
| Commit thành công nhưng mất ACK | Replay không tăng totals |
| Timeout không rõ COMMIT thành công | Tra theo progress/event marker; không cộng mù |
| Hai worker cùng xử lý một partition | Chỉ một chuỗi commit hợp lệ, không mất prefix |
| Một eventId xuất hiện ở hai partition | Chỉ một đóng góp nếu là cùng business event |
| Cùng eventId nhưng payload khác | Báo mâu thuẫn hoặc xử lý revision theo hợp đồng |
| Một record có offset nhỏ hơn committed prefix | Không áp effect lại |
| Missing source record giữa prefix | Không nhảy offset/ack tùy tiện |
| Kafka transaction bị abort | Consumer theo isolation phù hợp không tính output bị abort |
| Sink không có transaction | Idempotency/recovery được kiểm thử riêng |
| Outbox relay gửi trùng | Inbox/consumer không tạo duplicate effect |
| Join có fanout hợp lệ | So đúng **đa tập cặp** thay vì chỉ số dòng |
| Late event sau window final | Theo side-output/recompute policy |
| UPSERT revision đến không theo thứ tự | Revision cũ không đè bản mới |
| Checkpoint/restore giữa window | State/timer/source positions cùng ranh giới |
| Scale lại worker | Keyed state và progress được di chuyển nhất quán |
| Dedup marker hết hạn nhưng nguồn còn replay | Phát hiện rủi ro trùng, điều chỉnh retention |
| Downstream chậm/backpressure | Không ack sớm hoặc drop data ngoài hợp đồng |
| Đổi mapping/logic version | Không reuse output cũ dưới danh tính không tương thích |

### 18.3. Kiểm thử tính chất

Với cùng tập event ID duy nhất và không có correction:

```text
Effect(run input một lần)
  = Effect(run input rồi replay toàn bộ)
  = Effect(run input rồi crash/restart nhiều lần)
```

Trong baseline chính xác, so kết quả **theo từng khóa/currency/window và event ID**, không chỉ tổng số dòng. Một lỗi thiếu E-01 nhưng cộng đôi E-05 có thể tạo count tương tự trong một số dữ liệu; chỉ đếm tổng không phát hiện đủ.

Khi test dữ liệu rất muộn, **tập event được chấp nhận** phải được xác định bởi watermark/allowed-lateness policy. Không yêu cầu hai lịch nhận event khác nhau có output bằng nhau nếu policy cố ý coi một số event là quá muộn ở một lịch.

### 18.4. Kiểm thử idempotency trên sink

Một kiểm thử thực tế nên quan sát:

- Unique key/constraint có chặn cùng event ID?
- Progress có được commit cùng aggregate không?
- Hai request đồng thời cùng ID có thể cùng tạo effect không?
- Nếu timeout sau commit, query có tìm thấy dấu đã xử lý?
- Nếu version cũ đến sau version mới, sink có từ chối?
- Nếu transaction rollback, output và marker còn lại ở trạng thái nào?
- Nếu dedup retention kết thúc, nguồn có thể phát lại event cũ không?

Khi dùng external API, phải kiểm thử **theo tài liệu idempotency của nhà cung cấp**, không suy diễn rằng HTTP `POST` chỉ được thực hiện một lần do phía client gửi một lần.

## 19. Metric và bằng chứng vận hành

| Metric/nhật ký | Câu hỏi nó trả lời |
|---|---|
| `source_records_read` | Nguồn đã giao bao nhiêu record, tính cả redelivery? |
| `distinct_event_ids_committed` | Có bao nhiêu ID có effect đã commit? |
| `duplicate_events_skipped` | Có bao nhiêu lần replay/dedup? |
| `transaction_commits` / `rollbacks` | Tần suất commit/rollback thực tế |
| `source_progress_by_partition` | Mỗi partition đã commit prefix tới đâu? |
| `checkpoint_age` / `restore_count` | Có phục hồi từ checkpoint nhất quán không? |
| `sink_idempotency_conflicts` | Có nhiều attempt cùng ID không? |
| `sink_revision_conflicts` | Bản cập nhật cũ tới sau bản mới? |
| `late_events` / `very_late_events` | Event bị tách khỏi đường chính theo thời gian |
| `window_upserts` / `retractions` | Output đã phát có bị cập nhật không? |
| `outbox_pending` / `inbox_duplicates` | Relay có backlog/gửi trùng không? |
| `state_bytes` / `dedup_retention_age` | State và dấu ID có được giữ đủ lâu? |
| `retry_rate` / `backpressure_time` | Lỗi sink có gây tăng tải không? |
| `reconciliation_diff` | Kết quả cuối có sai so với dữ liệu nguồn hợp lệ không? |

Một hệ có thể có `duplicate_events_skipped > 0` **mà vẫn đạt exactly-once effect**: đó là dấu hiệu retry đã xảy ra nhưng effect trùng được ngăn. Ngược lại, metric duplicate bằng 0 không chứng minh không có duplicate, vì hệ có thể không phát hiện hoặc không đo.

Không đưa `eventId` và mọi khóa khách hàng làm nhãn time-series metric: cardinality quá cao. Dùng metric tổng hợp, audit log có kiểm soát và query theo ID khi cần điều tra.

## 20. Quy trình thiết kế một bảo đảm có thể kiểm chứng

### Bước 1 — Định nghĩa hiệu lực

Ghi rõ hiệu lực cần đúng một lần:

```text
Mỗi OrderCreated event hợp lệ có eventId duy nhất
được ghi vào bảng ledger đúng một lần
và tạo một đóng góp lên tổng doanh thu
theo cùng currency và phiên bản logic.
```

Đừng viết chung chung “pipeline exactly-once” mà không chỉ ra bảng/row/API và khóa nghiệp vụ.

### Bước 2 — Xác định phạm vi và giả định

Source nào replay được? Offset/ID có ổn định không? Retention bao lâu? Đích nào hỗ trợ transaction? Đích nào chỉ hỗ trợ idempotency token? Dữ liệu có correction, late event, nhiều currency hoặc version mapping không?

### Bước 3 — Chọn commit protocol

Đối với một database: cân nhắc **effect+processed marker+progress cùng transaction**. Với Kafka-to-Kafka: cân nhắc transaction Kafka khi phù hợp. Với file/table storage: dùng staging/manifest/snapshot commit. Với external API: dùng idempotency/đối soát/compensation theo hợp đồng.

### Bước 4 — Định nghĩa đường khôi phục

Khi crash ở từng điểm, dữ liệu nào còn bền vững và nguồn sẽ phát lại từ đâu? Một transaction không rõ kết quả khi timeout được tra theo ID như thế nào? Lease cũ bị fencing ra sao? Checkpoint có chứa timer/window state và mapping version không?

### Bước 5 — Bảo vệ tài nguyên

Giới hạn số record/byte in-flight, transaction duration, queue, connection, retry và retention marker. Nút nghẽn sink cần backpressure, không ack sớm hay drop record để đạt chỉ số throughput đẹp.

### Bước 6 — Tạo bằng chứng

Chạy baseline, replay, crash injection, contention nhiều worker, late/correction, version migration và đối soát theo khóa/ID. Ghi rõ những phạm vi **không được bảo đảm** và cách xử lý ngoại lệ.

## 21. Những sai lầm thường gặp

1. **Hiểu exactly-once là callback không bao giờ chạy lại.** Recovery thường replay và thực thi lặp.
2. **Nói “end-to-end” nhưng chỉ kiểm soát checkpoint ở operator.** Sink/API ngoài vẫn có thể tạo effect trùng.
3. **Ack nguồn trước khi commit effect bền vững.** Crash giữa chừng có thể làm mất event.
4. **Ghi effect trước rồi ack nguồn mà không có idempotency.** Crash trước ACK gây đếm trùng.
5. **Ghi marker processed_event và total bằng hai transaction.** Tạo khoảng trạng thái nửa commit.
6. **Dùng `HashSet` RAM làm nhật ký dedup sau restart.** State có thể biến mất khi crash.
7. **Dùng Bloom filter để bỏ giao dịch như thể kiểm tra chính xác.** False positive có thể làm mất dữ liệu hợp lệ.
8. **Chọn business key thay event ID để dedup mọi cập nhật.** Có thể bỏ các correction/revision hợp lệ.
9. **Giữ dedup marker ngắn hơn khả năng replay.** Event cũ có thể tạo effect mới sau khi marker hết hạn.
10. **Coi timeout là chắc chắn rollback.** Đích có thể đã commit nhưng response bị mất.
11. **Coi Kafka transaction bao phủ mọi database/API.** Giao dịch có ranh giới cụ thể.
12. **Coi outbox là delivery exactly-once trên mọi consumer.** Relay có thể gửi trùng; inbox/idempotency vẫn cần.
13. **Nhầm dữ liệu join nhiều-nhiều với duplicate do retry.** Một event có thể hợp lệ tạo nhiều cặp match.
14. **Append mọi window revision rồi SUM.** Đếm lặp các phiên bản của cùng kết quả.
15. **Không lưu source positions cùng state.** Replay hoặc skip làm số tổng sai.
16. **Chia partition rồi commit offset lớn nhất.** Có thể bỏ các offset nhỏ chưa hoàn thành.
17. **Chỉ dựa vào lease không có fencing.** Worker cũ có thể ghi muộn.
18. **Gọi dịch vụ ngoài không có idempotency trong callback rồi tin vào checkpoint.** Callback retry có thể gọi lại.
19. **Coi exactly-once là bảo đảm dữ liệu đầu vào đúng hoặc không có late event.** Cần validation, mapping, watermark và đối soát.
20. **Tối ưu throughput bằng ack sớm/drop record.** Làm mất bảo đảm kết quả đã cam kết.

## 22. Bài tập vận dụng

**Bài 1 — Phân biệt ngữ nghĩa.** Mô tả at-most-once và at-least-once khi consumer đọc `E-204` rồi cập nhật `total = total + 1200`. Với mỗi ngữ nghĩa, chỉ ra điểm crash gây mất hoặc trùng effect.

**Bài 2 — Phạm vi EOS.** Một framework phục hồi keyed state và Kafka offsets nhất quán nhưng worker còn gửi email xác nhận đơn hàng. Có thể tuyên bố email chỉ gửi một lần không? Đề xuất kiến trúc bổ sung.

**Bài 3 — Transaction.** Vì sao `INSERT processed_events` và `UPDATE totals` phải cùng transaction nếu muốn chống cộng trùng? Tạo hai tình huống crash khi chúng nằm trong hai transaction riêng.

**Bài 4 — Idempotency.** Một API đã nhận request thanh toán nhưng response timeout. Vì sao không được lập tức gửi lại cùng payment với request ID mới? Cần kiểm tra hợp đồng API và trạng thái nào?

**Bài 5 — SQL.** Trong ví dụ PostgreSQL, giải thích vai trò của `PRIMARY KEY(projection_id,event_id)`, `UNIQUE(projection_id,source_partition,source_offset)` và `SELECT ... FOR UPDATE`. Chúng bảo vệ những loại trùng/cạnh tranh khác nhau nào?

**Bài 6 — Crash injection.** Chạy Java demo hai lần với cùng projection ID, lần đầu inject lỗi trước commit. Kiểm tra `projection_progress`, `projection_events` và `projection_totals` sau rollback và sau retry thành công.

**Bài 7 — Offset.** Vì sao ví dụ JDBC yêu cầu offset liền nhau nhưng không được áp máy móc cho mọi Kafka topic? Nêu cách một source adapter phải bảo đảm prefix xử lý trước khi lưu progress.

**Bài 8 — Dedup xuyên partition.** Event `E-03` xuất hiện ở `sales-0` và `sales-1` với cùng payload. Vì sao `(projectionId,eventId)` có thể bảo vệ tổng? Nếu payload khác, phải làm gì?

**Bài 9 — Outbox.** Một service commit database và outbox cùng transaction, relay gửi Kafka rồi crash trước khi đánh dấu đã gửi. Điều gì có thể xảy ra khi relay restart? Thiết kế cách consumer xử lý an toàn.

**Bài 10 — Sink không giao dịch.** Một job ghi kết quả vào API chỉ hỗ trợ `POST` không có idempotency key hoặc tra cứu transaction. Có thể bảo đảm exactly-once effect qua timeout không? Nêu giới hạn và hướng bù trừ/đối soát.

**Bài 11 — Window revision.** Một cửa sổ phát ON_TIME 300, UPSERT 350 rồi FINAL 350. Thiết kế key và cơ chế revision để dashboard hiển thị **350**, không phải 1.000.

**Bài 12 — Join.** Một order có ba payment event khác nhau đều thỏa join. Vì sao dùng unique key chỉ theo `orderId` có thể làm mất cặp hợp lệ? Đề xuất khóa kết quả join.

**Bài 13 — Late event.** Event time thuộc ngày trước nhưng đến sau khi window final và state đã dọn. Bảo đảm exactly-once có tự đưa event vào tổng ngày trước không? Thiết kế side-output/backfill với logic version.

**Bài 14 — Source + state.** Checkpoint giữ state qua offset 100 nhưng source position chỉ tới 99. Điều gì xảy ra khi replay nếu không có dedup? Nêu cách checkpoint phải phối hợp.

**Bài 15 — Hai worker.** Worker A có lease thế hệ 7, worker B có thế hệ 8, A quay lại ghi sau B. Giải thích fencing token và commit condition cần đặt ở đâu.

**Bài 16 — Retention.** Nguồn có thể replay event từ 30 ngày trước nhưng bảng dedup chỉ giữ marker 7 ngày. Rủi ro gì xuất hiện? Đề xuất retention/snapshot hoặc thiết kế identity lâu dài.

**Bài 17 — Logic sai.** Một bảng tham chiếu trùng khóa làm join nhân đôi doanh thu. Vì sao một pipeline exactly-once vẫn có thể báo tổng sai? Lập bộ kiểm thử cardinality và reconciliation.

**Bài 18 — Phân tán.** Batch có ba worker tính partial SUM và một mapper crash sau khi gửi block. Thiết kế attempt ID/commit marker để reducer không cộng partial từ hai attempt của cùng unit.

**Bài 19 — Time và replay.** Một quy tắc xử lý dùng `Instant.now()` để chọn ngày báo cáo. Sau khi restart, cùng event được xử lý vào ngày mới. Làm thế nào bảo đảm kết quả có thể tái lập đúng hợp đồng thời gian?

**Bài 20 — Kiểm chứng tổng thể.** Xây dựng ma trận crash trước/giữa/sau transaction, nguồn gửi trùng, checkpoint restore, sink timeout, event correction và autoscale. Nêu bất biến theo ID, progress và nhóm kết quả cần đo.

### Gợi ý bài 1 và bài 11

**Bài 1:**

```text
At-most-once:
  ACK rồi crash trước UPDATE -> E-204 có thể mất effect.

At-least-once:
  UPDATE rồi crash trước ACK -> replay có thể cộng lần hai.

Exactly-once effect:
  committed marker/progress và effect phối hợp,
  duplicate replay không được cộng lại 1200.
```

**Bài 11:** dùng khóa kết quả `(logicVersion, groupKey, windowStart, windowEnd)` và lưu `revision`. Khi nhận revision mới, thay thế giá trị cũ bằng giá trị mới theo điều kiện version; không xem bản ON_TIME, UPSERT và FINAL là ba đơn hàng khác nhau.

## 23. Ghi nhớ

**Exactly-once không có nghĩa một sự kiện chỉ được thực thi một lần vật lý.** Trong thực tế, một callback có thể chạy nhiều lần vì replay hoặc retry; điều cần bảo đảm là **mỗi sự kiện hợp lệ chỉ có một hiệu lực đã commit trong phạm vi được tuyên bố**. Điều này đòi hỏi nguồn replay được, identity ổn định, state/offset nhất quán và sink có transaction, idempotency hoặc commit protocol phù hợp.

Trong **DATA_PROCESSING**, hãy vạch rõ ranh giới bảo đảm giữa nguồn, chuẩn hóa, dedup, join, aggregate, window, checkpoint và sink. Với database transactional, có thể ghi **effect + processed marker + progress trong một transaction**. Với streaming engine, checkpoint state chỉ là một phần; với Kafka transactions, bảo đảm Kafka không tự bao phủ mọi API ngoài; với outbox, consumer thường vẫn phải chặn duplicate. Đối với dữ liệu đến muộn, revision và correction, kết quả cuối còn phụ thuộc hợp đồng thời gian, phiên bản và thuật toán. **Chỉ công bố exactly-once khi đã mô tả được phạm vi, điều kiện và chứng cứ kiểm thử sự cố**, đồng thời đối soát chính xác số liệu theo event ID, khóa nghiệp vụ, currency và window.
