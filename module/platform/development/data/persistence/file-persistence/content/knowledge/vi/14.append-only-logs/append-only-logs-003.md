# Thiết kế bản ghi tạo, cập nhật và xóa

Append-only log lưu thay đổi bằng cách **thêm bản ghi mới vào cuối tệp** thay vì sửa trực tiếp bản ghi cũ. Với mỗi đối tượng nghiệp vụ, thao tác tạo, cập nhật và xóa được biểu diễn thành một sự kiện riêng. Khi cần dựng lại trạng thái hiện tại, ứng dụng đọc log theo thứ tự và áp dụng lần lượt các sự kiện.

Thiết kế này giữ lại lịch sử thay đổi, giúp kiểm tra ai đã thay đổi dữ liệu, phục hồi sau crash và tái tạo chỉ mục. Đổi lại, log tăng dần theo thời gian, reader phải xử lý nhiều phiên bản của cùng một đối tượng và thao tác xóa cần được biểu diễn rõ ràng. Nếu xóa một bản ghi bằng cách chỉ bỏ nó khỏi bộ nhớ hoặc xóa một file phụ, lần replay sau có thể làm đối tượng xuất hiện trở lại.

Một thiết kế đáng tin cậy cần định nghĩa rõ cấu trúc frame, loại thao tác, định danh đối tượng, sequence, version, payload, checksum và quy tắc replay. Bài này dùng ba loại sự kiện `CREATE`, `UPDATE` và `DELETE`, với payload của `CREATE`/`UPDATE` chứa snapshot đầy đủ của đối tượng; `DELETE` tạo tombstone để ghi nhận đối tượng đã bị xóa.

## Append-only log hoạt động như thế nào?

Mỗi thao tác tạo một frame mới ở cuối tệp:

```text
records.log
+----------------+----------------+----------------+----------------+
| CREATE A       | UPDATE A       | CREATE B       | DELETE A       |
+----------------+----------------+----------------+----------------+
       seq=1           seq=2           seq=3           seq=4
```

Trạng thái hiện tại không nhất thiết nằm trong một vị trí cố định của log. Nó được tính bằng cách replay các sự kiện theo sequence:

```text
CREATE A {name: "An", balance: 100}
UPDATE A {name: "An", balance: 150}
CREATE B {name: "Bình", balance: 80}
DELETE A

Trạng thái sau replay:
  A -> tombstone (đã xóa)
  B -> {name: "Bình", balance: 80}
```

Log là nguồn lịch sử có thứ tự. Một index hoặc map trong bộ nhớ có thể giữ trạng thái mới nhất để tra cứu nhanh, nhưng index có thể được dựng lại từ log nếu bị mất hoặc hỏng.

## Xác định ngữ nghĩa của ba thao tác

Trước khi chọn định dạng byte, cần định nghĩa ý nghĩa nghiệp vụ của từng operation. Ví dụ dưới đây sử dụng snapshot đầy đủ cho `CREATE` và `UPDATE`:

| Operation | Điều kiện hợp lệ | Nội dung bản ghi | Kết quả replay |
|---|---|---|---|
| `CREATE` | ID chưa từng tồn tại trong phạm vi định danh | Snapshot ban đầu, `entityVersion = 1` | Tạo trạng thái active mới |
| `UPDATE` | Đối tượng đang active và version hiện tại khớp điều kiện cập nhật | Snapshot đầy đủ sau cập nhật, version tăng một | Thay snapshot hiện tại bằng snapshot mới |
| `DELETE` | Đối tượng đang active và version hiện tại hợp lệ | Tombstone, thường không cần payload nghiệp vụ | Đánh dấu ID đã xóa |

Ví dụ:

```text
seq=101 CREATE customer-42 entityVersion=1 payload={...}
seq=109 UPDATE customer-42 entityVersion=2 payload={...}
seq=114 UPDATE customer-42 entityVersion=3 payload={...}
seq=121 DELETE customer-42 entityVersion=4 payload=<empty>
```

Sequence là thứ tự toàn cục trong log. `entityVersion` là phiên bản của riêng đối tượng. Hai giá trị này giải quyết hai câu hỏi khác nhau: sequence cho biết sự kiện được ghi trước hay sau; entity version cho biết đối tượng đã trải qua bao nhiêu lần thay đổi hợp lệ.

### Snapshot đầy đủ hay delta?

Có hai cách biểu diễn cập nhật:

- **Snapshot event:** payload chứa toàn bộ trạng thái mới của đối tượng. Replay chỉ cần thay trạng thái hiện tại bằng snapshot mới nhất. Cách này dễ phục hồi và ít phụ thuộc vào lịch sử trước đó, nhưng có thể ghi lặp nhiều dữ liệu.
- **Delta/event:** payload chỉ chứa thay đổi, ví dụ `balance += 50` hoặc `address changed`. Replay phải áp dụng đúng reducer theo đúng thứ tự. Cách này tiết kiệm byte và giàu ngữ nghĩa hơn, nhưng phụ thuộc mọi sự kiện trước đó và phiên bản logic xử lý.

Không trộn hai semantics mà không có trường định dạng chỉ rõ. Bài này dùng snapshot cho `UPDATE` để ví dụ replay đơn giản và tránh phải suy diễn các thay đổi cũ.

Nếu dùng delta, sự kiện nên mô tả ý định nghiệp vụ rõ ràng, chẳng hạn `Deposit(amount=50, currency="VND")`, thay vì một patch tùy tiện không có quy tắc áp dụng. Reducer cần có version và được giữ tương thích để log cũ vẫn replay đúng sau khi ứng dụng nâng cấp.

## Định danh đối tượng và idempotency

Mỗi bản ghi cần có `entityId` ổn định. Không dùng tên hiển thị hoặc vị trí trong danh sách làm ID vì các giá trị đó có thể thay đổi. UUID, ID do ứng dụng sinh hoặc khóa nghiệp vụ bất biến thường phù hợp hơn.

Ngoài `entityId`, nên có `eventId` hoặc `requestId` duy nhất cho mỗi yêu cầu logic. Caller có thể timeout sau khi writer đã append và force thành công nhưng trước khi nhận phản hồi. Khi caller retry cùng request ID, hệ thống tra cứu log hoặc index để trả kết quả cũ thay vì append một thao tác nghiệp vụ lần nữa.

Quy tắc idempotency:

1. Mỗi yêu cầu logic có một `requestId` ổn định qua các lần retry.
2. `requestId` được lưu trong frame và được giữ trong index đã replay.
3. Nếu cùng request ID xuất hiện lại với cùng nội dung, trả receipt đã commit trước đó.
4. Nếu cùng request ID nhưng payload hoặc entity khác, báo conflict; không âm thầm coi là retry hợp lệ.
5. Kiểm tra trùng và append phải được tuần tự hóa để hai retry đồng thời không cùng tạo hai sự kiện.

Chỉ lưu request ID trong một `HashMap` RAM là chưa đủ vì map mất khi process restart. Nguồn sự thật phải có thể dựng lại từ log hoặc snapshot/manifest bền vững.

## Thiết kế frame cho CREATE, UPDATE và DELETE

Một frame cần đủ thông tin để reader xác định ranh giới, loại sự kiện và nội dung mà không phải đoán. Một bố cục minh họa dùng big-endian:

| Offset tương đối | Kích thước | Trường | Ý nghĩa |
|---:|---:|---|---|
| 0 | 4 byte | Magic | Nhận diện frame, ví dụ `FLOG` |
| 4 | 2 byte | Format version | Phiên bản encoding của frame |
| 6 | 1 byte | Operation | `1=CREATE`, `2=UPDATE`, `3=DELETE` |
| 7 | 1 byte | Flags | Cờ tính năng; bit chưa biết phải được xử lý theo đặc tả |
| 8 | 8 byte | Sequence | Thứ tự sự kiện trong log |
| 16 | 16 byte | Event ID | UUID của yêu cầu/sự kiện |
| 32 | 4 byte | Entity ID length | Số byte của ID UTF-8 |
| 36 | 4 byte | Payload length | Số byte payload |
| 40 | 8 byte | Entity version | Phiên bản mới của đối tượng |
| 48 | 8 byte | Timestamp | Thời điểm tạo sự kiện theo Unix epoch milliseconds |
| 56 | biến đổi | Entity ID | ID được mã hóa UTF-8 |
| tiếp theo | biến đổi | Payload | Snapshot hoặc nội dung theo operation |
| cuối | 4 byte | CRC32 | Kiểm tra byte từ đầu frame đến hết payload |

Header cố định trong ví dụ dài 56 byte. Tổng kích thước frame là:

\[
56 + entityIdLength + payloadLength + 4
\]

`CREATE` và `UPDATE` có payload snapshot. `DELETE` có payload rỗng trong ví dụ này; nếu cần lưu lý do xóa hoặc actor, có thể thêm metadata trong payload hoặc trường mở rộng được version hóa.

Các quy tắc bắt buộc:

- Byte order được cố định là big-endian.
- `entityIdLength` phải lớn hơn 0 và không vượt giới hạn, ví dụ 1 KiB.
- `payloadLength` không âm và không vượt giới hạn ứng dụng, ví dụ 16 MiB.
- Sequence bắt đầu từ giá trị dương và tăng đơn điệu.
- Entity version bắt đầu từ 1 và tăng đúng một sau mỗi thay đổi hợp lệ.
- CRC32 bao phủ header, entity ID và payload; không bao phủ chính trường CRC.
- Reader phải kiểm tra độ dài trước khi cấp phát buffer.
- Reader phải từ chối operation code hoặc format version không hỗ trợ.

CRC32 giúp phát hiện lỗi byte ngẫu nhiên, không chống được sửa đổi có chủ đích. Nếu log có thể bị thay đổi bởi tác nhân không tin cậy, cần HMAC hoặc chữ ký số với khóa được bảo vệ.

## Quy tắc chuyển trạng thái khi replay

Replay là nơi xác định một chuỗi sự kiện có hợp lệ hay không. Không nên chỉ đọc frame và ghi đè map theo ID mà bỏ qua loại operation hoặc version.

| Trạng thái hiện tại | Sự kiện | Điều kiện | Trạng thái mới |
|---|---|---|---|
| Chưa thấy ID | `CREATE v1` | Version bằng 1 | Active với snapshot mới |
| Active vN | `UPDATE vN+1` | Version kế tiếp chính xác | Active với snapshot mới |
| Active vN | `DELETE vN+1` | Version kế tiếp chính xác | Tombstone vN+1 |
| Active | `CREATE` lần nữa | ID đã tồn tại | Conflict hoặc log không hợp lệ |
| Chưa thấy ID | `UPDATE` | Thiếu CREATE trước đó | Conflict hoặc log không hợp lệ |
| Tombstone | `UPDATE` | Đối tượng đã xóa | Từ chối; không tự hồi sinh |
| Tombstone | `DELETE` lặp lại | Cùng request ID | Idempotent nếu đúng cùng sự kiện |
| Tombstone | `CREATE` cùng ID | ID đã được dùng | Từ chối hoặc yêu cầu generation/ID mới |

Việc không tái sử dụng ID sau khi xóa giúp tránh một sự kiện cũ hoặc một replica chậm làm sống lại đối tượng đã xóa. Nếu nghiệp vụ bắt buộc tái sử dụng ID, hãy thêm `generation` hoặc incarnation ID và coi mỗi lần tạo là một đối tượng logic mới.

### Tại sao DELETE cần tombstone?

Nếu chỉ xóa trạng thái khỏi map, replay sẽ không còn dấu hiệu cho biết ID từng tồn tại và đã bị xóa. Một bản sao cũ hoặc một sự kiện cập nhật đến muộn có thể làm đối tượng xuất hiện lại.

Tombstone là bản ghi xóa bền vững:

```text
DELETE entityId=customer-42 entityVersion=4
```

Khi replay, map giữ trạng thái `DELETED` thay vì xóa hoàn toàn khóa. Tombstone cũng cho phép API trả lời “đối tượng đã bị xóa” khác với “đối tượng chưa từng tồn tại”.

Không xóa tombstone khỏi mọi snapshot nếu vẫn còn khả năng một log cũ, replica chậm hoặc backup được restore đưa sự kiện trước đó trở lại. Chỉ loại bỏ tombstone khi hệ thống có watermark/retention rõ ràng chứng minh không còn nguồn dữ liệu cũ có thể replay hoặc đồng bộ vào kho hiện tại.

## Ví dụ Java: biểu diễn và mã hóa một event record

Đoạn mã sau minh họa định nghĩa operation và encode frame theo bố cục ở trên. Mã dùng Java 17 trở lên cho `record`; byte order được đặt rõ ràng.

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.zip.CRC32;

enum Operation {
    CREATE(1), UPDATE(2), DELETE(3);

    final int code;

    Operation(int code) {
        this.code = code;
    }
}

record LogEvent(
    long sequence,
    UUID eventId,
    Operation operation,
    String entityId,
    long entityVersion,
    long timestampMillis,
    byte[] payload
) {
    LogEvent {
        if (sequence <= 0 || entityVersion <= 0) {
            throw new IllegalArgumentException("sequence/version phải dương");
        }
        if (eventId == null || operation == null || entityId == null
                || entityId.isBlank() || payload == null) {
            throw new IllegalArgumentException("Trường event không hợp lệ");
        }
        if (operation == Operation.DELETE && payload.length != 0) {
            throw new IllegalArgumentException("DELETE phải có payload rỗng");
        }
        payload = payload.clone();
    }

    @Override
    public byte[] payload() {
        return payload.clone();
    }
}

final class LogCodec {
    static final byte[] MAGIC = { 'F', 'L', 'O', 'G' };
    static final short FORMAT_VERSION = 1;
    static final int FIXED_HEADER = 56;
    static final int CRC_SIZE = Integer.BYTES;
    static final int MAX_ENTITY_ID_BYTES = 1024;
    static final int MAX_PAYLOAD_BYTES = 16 * 1024 * 1024;

    private LogCodec() {}

    static byte[] encode(LogEvent event) {
        byte[] entityId = event.entityId()
            .getBytes(StandardCharsets.UTF_8);
        byte[] payload = event.payload();

        if (entityId.length == 0 || entityId.length > MAX_ENTITY_ID_BYTES) {
            throw new IllegalArgumentException("entityId length không hợp lệ");
        }
        if (payload.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("payload quá lớn");
        }

        int totalLength = Math.addExact(
            Math.addExact(FIXED_HEADER, entityId.length),
            Math.addExact(payload.length, CRC_SIZE)
        );
        ByteBuffer buffer = ByteBuffer.allocate(totalLength)
            .order(ByteOrder.BIG_ENDIAN);

        buffer.put(MAGIC);
        buffer.putShort(FORMAT_VERSION);
        buffer.put((byte) event.operation().code);
        buffer.put((byte) 0); // Flags hiện chưa được định nghĩa.
        buffer.putLong(event.sequence());
        buffer.putLong(event.eventId().getMostSignificantBits());
        buffer.putLong(event.eventId().getLeastSignificantBits());
        buffer.putInt(entityId.length);
        buffer.putInt(payload.length);
        buffer.putLong(event.entityVersion());
        buffer.putLong(event.timestampMillis());
        buffer.put(entityId);
        buffer.put(payload);

        CRC32 crc = new CRC32();
        crc.update(buffer.array(), 0, buffer.position());
        buffer.putInt((int) crc.getValue());
        return buffer.array();
    }
}
```

Constructor của `LogEvent` kiểm tra các điều kiện cơ bản và clone payload để caller không thể sửa byte sau khi tạo event. Trong ứng dụng thực tế, cần kiểm tra thêm giới hạn thời gian, quy tắc ID, operation/version và schema payload trước khi encode.

## Append frame và xác nhận ghi

Một frame được append bằng cách ghi toàn bộ buffer ở cuối log. `FileChannel.write()` có thể ghi ít byte hơn lượng còn lại, nên phải lặp cho đến khi buffer hết. Nếu cần xác nhận durable, gọi `force(true)` trước khi trả receipt.

```java
static long appendUnderExclusiveWriter(
        FileChannel log,
        LogEvent event) throws IOException {

    byte[] encoded = LogCodec.encode(event);
    ByteBuffer buffer = ByteBuffer.wrap(encoded);

    long offset = log.size();
    log.position(offset);
    while (buffer.hasRemaining()) {
        log.write(buffer);
    }

    log.force(true);
    return offset;
}
```

Tên hàm nhấn mạnh điều kiện quan trọng: caller phải bảo đảm chỉ có một writer được quyền append tại thời điểm này. Có thể thực hiện bằng một single-writer thread trong JVM, kết hợp khóa JVM và `FileLock` nếu nhiều process cùng ghi. Nếu nhiều process cùng dùng log, phải lấy khóa chung trước khi đọc sequence/offset và giữ khóa qua cả bước append; chỉ khóa riêng lời gọi `write()` là chưa đủ.

Sequence trong ví dụ được cấp bởi writer. Khi khởi động lại, writer phải phục hồi sequence lớn nhất từ phần log hợp lệ trước khi nhận request. Nếu nhiều process có thể ghi, sequence phải được đọc/cập nhật dưới cùng giao thức khóa liên tiến trình. Không khởi tạo sequence về 1 khi tiếp tục append vào log cũ.

Nếu `write()` hoặc `force()` ném lỗi, không thể luôn kết luận rằng không byte nào đã được ghi. Caller không nhận `DURABLE`; recovery phải quét log và tra `eventId` để xác định event đã commit chưa. Retry dùng cùng event ID để tránh áp dụng hai lần.

## Replay và dựng trạng thái hiện tại

Reader quét log từ đầu đến cuối theo thứ tự byte. Với mỗi frame, nó:

1. Đọc đủ header cố định.
2. Kiểm tra magic và format version.
3. Đọc các trường length và kiểm tra giới hạn trước khi cấp phát.
4. Đọc đủ entity ID, payload và checksum.
5. Tính lại CRC32 và so sánh.
6. Kiểm tra sequence tăng theo quy tắc.
7. Kiểm tra event ID chưa được áp dụng hoặc là retry trùng hợp lệ.
8. Áp dụng chuyển trạng thái CREATE/UPDATE/DELETE.
9. Cập nhật index và sequence cuối đã xác minh.

Pseudocode:

```text
state = empty map
seenEvents = empty set
lastSequence = 0

for each verified frame in byte order:
    require frame.sequence > lastSequence

    if frame.eventId already exists:
        require same event content
        skip duplicate application
    else:
        current = state[frame.entityId]

        CREATE: require current is absent and version == 1
                state[id] = ACTIVE(snapshot)
        UPDATE: require current is ACTIVE
                require version == current.version + 1
                state[id] = ACTIVE(newSnapshot)
        DELETE: require current is ACTIVE
                require version == current.version + 1
                state[id] = TOMBSTONE(version)

        remember frame.eventId
    lastSequence = frame.sequence
```

Pseudocode cần được điều chỉnh nếu log dùng delta event, transaction batch hoặc sequence có thể có khoảng trống. Nếu sequence được thiết kế tăng liên tục, reader nên phát hiện khoảng trống; nếu sequence có thể có gap do reservation hoặc retry, chỉ cần kiểm tra tính đơn điệu và quy tắc commit được định nghĩa rõ.

### Không bỏ qua lỗi giữa log

Nếu frame cuối bị cắt cụt do crash, recovery có thể xác định phần tail chưa hoàn chỉnh và cắt log về offset của frame cuối hợp lệ theo chính sách. Nhưng nếu CRC sai ở giữa log, không nên tự động bỏ qua frame đó rồi tiếp tục với frame sau: các sự kiện sau có thể phụ thuộc trạng thái bị thiếu. Hãy dừng, cách ly log hoặc phục hồi từ backup/journal.

Trước khi truncate tail, cần giữ exclusive ownership của log và xác minh đó thực sự là tail chưa hoàn chỉnh. Nếu writer khác còn hoạt động, việc cắt có thể xóa dữ liệu đang được ghi.

## CREATE: tạo đối tượng mới

`CREATE` mở đầu vòng đời một ID. Payload nên chứa trạng thái ban đầu đầy đủ hoặc sự kiện tạo đủ thông tin để reducer dựng trạng thái.

Ví dụ snapshot:

```json
{
  "customerId": "customer-42",
  "name": "An",
  "status": "ACTIVE",
  "creditLimit": 5000000
}
```

Quy tắc:

- ID chưa tồn tại trong lịch sử đã commit.
- Entity version bắt đầu từ 1.
- Event ID duy nhất và được lưu để xử lý retry.
- Payload được xác thực schema trước khi append.
- Nếu CREATE bị retry cùng request ID, trả receipt cũ.
- Nếu cùng ID nhưng request ID khác, từ chối hoặc xử lý theo chính sách nghiệp vụ; không ghi đè đối tượng cũ.

Nếu cần tạo lại một đối tượng đã xóa, ưu tiên ID mới. Nếu ID phải tái sử dụng, thêm generation để phân biệt vòng đời cũ và mới.

## UPDATE: cập nhật đối tượng

`UPDATE` phải xác định đối tượng nào được cập nhật và phiên bản nào đang được sửa. Nếu không kiểm tra version, hai caller có thể cập nhật dựa trên cùng một snapshot cũ và ghi đè thay đổi của nhau.

Một request update có thể mang `expectedVersion`:

```text
entityId       = customer-42
expectedVersion= 2
newVersion     = 3
operation      = UPDATE
payload        = full snapshot after update
```

Writer chỉ append khi trạng thái hiện tại vẫn có version 2. Nếu đã lên version 3, request phải nhận conflict hoặc được tính toán lại dựa trên trạng thái mới. `expectedVersion` có thể nằm trong payload hoặc metadata frame; điều quan trọng là reader/writer đều áp dụng cùng quy tắc.

### Full snapshot update

Với snapshot đầy đủ, mỗi UPDATE thay thế toàn bộ trạng thái hiện tại. Replay đơn giản và có thể dựng trạng thái mới nhất mà không cần chạy logic nghiệp vụ phức tạp.

### Delta update

Với delta, payload mô tả thay đổi. Ví dụ `IncreaseBalance(500)` có thể được replay bằng phép cộng. Delta tiết kiệm dung lượng nhưng yêu cầu reducer ổn định, event schema version hóa và thứ tự chính xác. Một thay đổi reducer sau này có thể làm cùng log cho kết quả khác nếu không giữ logic tương thích.

Không trộn snapshot và delta trong cùng operation code mà không có trường `payloadKind` hoặc version xác định semantics.

## DELETE: xóa bằng tombstone

Trong append-only log, xóa không có nghĩa là sửa hoặc loại bỏ bản ghi cũ. Ứng dụng append một event `DELETE`:

```text
seq=121
operation=DELETE
entityId=customer-42
entityVersion=4
payloadLength=0
```

Khi replay, trạng thái trở thành tombstone. Các truy vấn thông thường không trả đối tượng active, nhưng hệ thống vẫn biết ID đã từng tồn tại và đã bị xóa.

Tombstone có ích cho:

- Ngăn event UPDATE cũ làm sống lại đối tượng.
- Phân biệt `NOT_FOUND` với `DELETED` nếu nghiệp vụ cần.
- Đồng bộ giữa replica hoặc import backup theo watermark.
- Giữ audit trail về thời điểm và actor xóa.
- Phục hồi sau crash mà không cần suy luận từ việc thiếu một bản ghi.

Không xóa vật lý payload cũ ngay khi append tombstone. Việc loại bỏ dữ liệu cũ thuộc quy trình compaction/retention riêng. Nếu yêu cầu xóa dữ liệu cá nhân theo quy định, append-only log cần có chính sách mã hóa theo khóa, crypto-shredding hoặc compaction xóa vật lý phù hợp; tombstone đơn thuần chỉ ẩn dữ liệu khỏi trạng thái hiện tại, không xóa byte cũ khỏi thiết bị.

## Xử lý event trùng và thứ tự cập nhật

Event trùng có thể xuất hiện khi caller retry, worker gửi lại message hoặc recovery replay một batch chưa nhận được ACK. Cần phân biệt:

- **Cùng event ID, cùng nội dung:** retry của cùng một thao tác; không áp dụng lần thứ hai.
- **Cùng event ID, khác nội dung:** xung đột hoặc lỗi nghiêm trọng; từ chối.
- **Event ID khác nhưng cùng entity version:** hai cập nhật cạnh tranh; chỉ một sự kiện được commit cho version đó.
- **Sequence thấp hơn sự kiện đã áp dụng:** dữ liệu sai thứ tự hoặc duplicate; xử lý theo quy tắc log, không âm thầm ghi đè.

Với một writer duy nhất, sequence được cấp theo thứ tự append. Với nhiều writer, cần một giao thức điều phối sequence và vùng ghi; `AtomicLong` trong một JVM không thể tạo sequence toàn cục giữa nhiều process.

Nếu log được chia thành nhiều partition, sequence có thể chỉ có ý nghĩa trong từng partition. Khi đó không được suy ra thứ tự toàn cục giữa các partition nếu không có timestamp/causal metadata hoặc coordinator riêng.

## Transaction nhiều sự kiện

Một frame đơn lẻ có thể là đơn vị commit logic nếu reader chỉ áp dụng frame hoàn chỉnh có checksum hợp lệ và writer chỉ ACK sau khi force theo hợp đồng. Tuy nhiên, việc append byte không tự nguyên tử ở mức vật lý: crash có thể để lại frame cuối bị cắt cụt. Nếu một giao dịch cần cập nhật nhiều entity, append lần lượt nhiều frame cũng không tự tạo giao dịch chung; crash sau frame thứ nhất có thể để lại trạng thái chỉ cập nhật một phần.

Nếu cần transaction nhiều record, có thể dùng batch marker:

```text
BEGIN_TX txId=T-77 expectedRecords=2
  UPDATE account-A ...
  UPDATE account-B ...
COMMIT_TX txId=T-77
```

Replay chỉ áp dụng các event trong batch khi tìm thấy `COMMIT_TX` hợp lệ và checksum/record count khớp. Nếu crash trước commit marker, bỏ qua toàn bộ batch chưa commit. Writer cần force theo đúng thứ tự và ACK chỉ sau khi commit marker được force.

Một cách khác là ghi snapshot generation mới cho toàn bộ trạng thái liên quan rồi công bố manifest atomically. Lựa chọn phụ thuộc kích thước giao dịch, chi phí replay và mức độ phức tạp cần chấp nhận.

## Compaction và snapshot

Append-only log tăng không giới hạn nếu không có chính sách compaction. Sau một thời gian, cùng một entity có thể có hàng trăm UPDATE nhưng chỉ snapshot cuối còn cần cho trạng thái hiện tại.

Compaction có thể:

1. Chọn một sequence checkpoint `S`.
2. Replay log đến `S` và tạo snapshot của trạng thái hiện tại, gồm cả tombstone còn cần giữ.
3. Ghi snapshot vào tệp tạm, force và xác minh.
4. Công bố snapshot generation mới.
5. Ghi manifest chứa snapshot generation và `lastIncludedSequence = S`.
6. Sau khi manifest được công bố bền vững và backup hợp lệ, mới loại bỏ segment log cũ hơn `S` theo chính sách.

Sau restart, reader nạp snapshot rồi replay các event có sequence lớn hơn checkpoint. Không xóa tombstone nếu vẫn còn replica, backup hoặc segment cũ có thể đưa event cũ trở lại.

Compaction không nên chạy đồng thời với writer theo cách có thể bỏ sót event mới. Có thể khóa writer trong lúc chốt checkpoint, hoặc dùng segment rotation: đóng segment hiện tại tại sequence `S`, writer chuyển sang segment mới, compactor xử lý các segment đã đóng.

## Đồng bộ, ACK và crash recovery

Một event chỉ nên được xác nhận durable sau khi frame hoàn chỉnh đã được ghi và force theo hợp đồng. `write()` có thể ghi một phần; `force(true)` yêu cầu đồng bộ nội dung và metadata tệp nhưng không biến frame thành giao dịch nguyên tử.

Nếu crash xảy ra:

| Thời điểm crash | Trạng thái có thể còn lại | Hành động recovery |
|---|---|---|
| Trước append | Không có frame mới | Caller có thể retry |
| Giữa frame | Tail có thể bị cắt cụt | Dừng ở frame cuối hợp lệ; truncate tail theo chính sách |
| Sau write, trước force | Byte có thể còn trong cache hoặc đã được ghi một phần | Không coi là durable; scan/checksum sau restart |
| Sau force, trước ACK | Event có thể đã bền vững nhưng caller không biết | Tra event ID, trả receipt cũ khi retry |
| Sau ACK durable | Event phải được phục hồi theo hợp đồng durability | Nếu không có, đây là lỗi nghiêm trọng của storage contract |

Nếu force thất bại, kết quả có thể không xác định: một phần dữ liệu có thể đã được ghi. Không ACK durable và không lập tức ghi lại cùng request như event mới. Recovery phải tìm event ID trước khi quyết định retry.

## Chỉ mục và trạng thái đọc nhanh

Replay toàn bộ log cho mỗi lần tra cứu có thể chậm. Ứng dụng thường duy trì một index ánh xạ `entityId` sang snapshot mới nhất, offset cuối hoặc tombstone.

Index là dữ liệu dẫn xuất. Có thể lưu index xuống tệp riêng để khởi động nhanh, nhưng cần checkpoint sequence và checksum. Khi index hỏng hoặc sequence không khớp log, hãy dựng lại từ snapshot/log thay vì tin index một cách mù quáng.

Nếu index cập nhật bất đồng bộ, API phải phân biệt event đã durable với event đã searchable qua index. Nếu caller cần đọc ngay sau ghi, writer có thể cập nhật index trong cùng vùng điều phối trước khi complete future, hoặc API đọc có thể chờ index đạt sequence yêu cầu.

## Version hóa schema và tương thích

Log có thể tồn tại qua nhiều phiên bản ứng dụng. Mỗi frame nên có format version; payload cũng có thể có schema version riêng. Khi thay đổi schema:

- Giữ reader cho các version cũ còn trong retention.
- Chuyển đổi payload cũ sang mô hình hiện tại khi replay.
- Không đổi ngữ nghĩa của một event cũ mà không version hóa reducer.
- Từ chối version không hỗ trợ thay vì đoán cấu trúc.
- Kiểm tra unknown flags và field theo chính sách tương thích.
- Khi compaction, có thể ghi snapshot theo schema mới nhưng phải lưu checkpoint và bảo đảm log sau checkpoint vẫn đọc được.

Format version mô tả cách đọc frame; schema version mô tả cách hiểu payload nghiệp vụ. Hai version có thể thay đổi độc lập.

## Bảo mật và giới hạn dữ liệu

Log phải được xem là dữ liệu không tin cậy khi đọc từ đĩa, kể cả khi chỉ process nội bộ ghi nó. Tệp có thể bị cắt, hỏng, chỉnh sửa hoặc được khôi phục từ backup cũ.

Reader cần:

- Giới hạn `entityIdLength` và `payloadLength` trước khi cấp phát.
- Kiểm tra phép cộng kích thước frame không tràn số.
- Xác thực magic, format version, operation, flags và checksum.
- Kiểm tra entity ID đúng encoding và quy tắc nghiệp vụ.
- Không thực thi payload như code hoặc deserialize Java object không tin cậy.
- Dùng allowlist cho serializer và schema.
- Giữ quyền ghi log chỉ cho tiến trình tin cậy.

CRC32 phát hiện hỏng ngẫu nhiên nhưng không bảo vệ chống sửa đổi có chủ đích. Nếu cần xác thực nguồn, dùng HMAC/chữ ký số. Nếu payload chứa dữ liệu nhạy cảm, cân nhắc mã hóa có xác thực và quản lý khóa theo version.

## Kiểm thử thiết kế CREATE, UPDATE và DELETE

Các ca kiểm thử nên bao gồm:

1. CREATE mới tạo entity version 1; CREATE cùng ID lần nữa bị từ chối.
2. UPDATE yêu cầu đúng expected version; cập nhật stale version bị conflict.
3. DELETE tạo tombstone; truy vấn không trả entity active.
4. UPDATE sau DELETE bị từ chối và không làm sống lại entity.
5. Retry cùng event ID và cùng nội dung không áp dụng hai lần.
6. Cùng event ID nhưng payload khác bị từ chối.
7. Frame bị cắt ở mọi vị trí byte; recovery chỉ chấp nhận prefix hợp lệ.
8. CRC sai ở frame cuối và ở giữa log có hành vi khác nhau theo chính sách.
9. Sequence lặp, giảm hoặc nhảy được phát hiện theo quy tắc đã định nghĩa.
10. Crash sau force nhưng trước ACK; retry trả receipt cũ.
11. Compaction giữ tombstone cần thiết và không bỏ event sau checkpoint.
12. Transaction nhiều frame thiếu commit marker không được replay một phần.
13. Snapshot/index hỏng có thể được dựng lại từ log.
14. Payload quá lớn hoặc length âm bị từ chối trước khi cấp phát.

Kiểm thử cần xác minh trạng thái sau khi đóng tiến trình và mở lại log, không chỉ kiểm tra kết quả trong RAM ngay sau append.

## Quy trình thiết kế record

Trước khi triển khai, hãy trả lời:

1. **Định danh nào được lưu?** Chọn entity ID bất biến và event/request ID để idempotency.
2. **UPDATE là snapshot hay delta?** Quy định semantics và schema version.
3. **DELETE có tombstone không?** Xác định thời gian giữ và điều kiện loại bỏ.
4. **Sequence được cấp ở đâu?** Một writer hay coordinator; không dùng bộ đếm cục bộ cho nhiều process.
5. **Frame có ranh giới rõ không?** Magic, version, length, payload và checksum.
6. **Replay xác thực điều gì?** Operation transition, entity version, event ID và sequence.
7. **ACK ở mốc nào?** Sau write hay sau force/commit; caller retry bằng cách nào?
8. **Transaction nhiều record xử lý ra sao?** Commit marker hoặc manifest nếu cần all-or-nothing.
9. **Log tăng vô hạn thì sao?** Snapshot, segment rotation và compaction có checkpoint.
10. **Crash recovery và backup được kiểm thử thế nào?** Xác minh cả tail dở dang, tombstone và event đã ACK.

## Kết luận

Trong append-only log, `CREATE` khởi tạo đối tượng, `UPDATE` ghi trạng thái mới hoặc delta, còn `DELETE` ghi tombstone để replay không làm sống lại dữ liệu đã xóa. Mỗi event cần entity ID, event ID, sequence, entity version, payload có schema và checksum. Reader phải xác thực frame rồi áp dụng chuyển trạng thái theo thứ tự; writer cần tuần tự hóa append và chỉ ACK theo mốc durability đã cam kết. Snapshot, index và compaction giúp đọc nhanh và giới hạn kích thước log, nhưng phải giữ checkpoint cùng tombstone cần thiết để phục hồi đúng. Thiết kế rõ semantics của ba operation ngay từ đầu giúp lịch sử có thể replay, kiểm tra và khôi phục một cách nhất quán.
