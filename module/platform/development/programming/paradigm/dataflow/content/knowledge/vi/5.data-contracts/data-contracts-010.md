# Tuần tự hóa dữ liệu khi đi qua ranh giới tiến trình

Trong một chương trình **dataflow**, một nút tạo ra dữ liệu và các nút khác tiêu thụ dữ liệu ấy thông qua các cạnh của đồ thị. Nếu các nút chạy trong cùng một tiến trình hệ điều hành, chúng có thể trao đổi một đối tượng trong bộ nhớ hoặc thông qua một hàng đợi nội bộ. Nhưng khi hai nút chạy ở **hai tiến trình hệ điều hành khác nhau**, hoặc trên hai máy khác nhau, bên nhận không thể sử dụng trực tiếp tham chiếu đối tượng của bên gửi.

Để chuyển dữ liệu qua ranh giới này, hệ thống thường cần:

1. **Tuần tự hóa (serialization):** biến một giá trị có cấu trúc thành biểu diễn có thể truyền hoặc lưu trữ, thường là chuỗi byte.
2. **Truyền/lưu (transport/storage):** đưa các byte qua socket, message broker, file hoặc giao thức RPC.
3. **Giải tuần tự hóa (deserialization):** đọc biểu diễn đó theo hợp đồng đã thống nhất để khôi phục dữ liệu có ý nghĩa ở phía nhận.

Chủ đề thuộc chương **Dữ liệu và hợp đồng** của module `DATAFLOW_PROGRAMMING`. Một dataflow có thể có pipeline, ghép luồng, lập lịch, backpressure và phân phối tác vụ; để các phần chạy tách biệt mà vẫn phối hợp chính xác, mỗi cạnh vượt ranh giới tiến trình cần một **hợp đồng truyền dữ liệu** rõ ràng.

## 1. Ranh giới nào thực sự cần tuần tự hóa?

Hãy xét pipeline nhận thanh toán, kiểm tra hợp lệ và cập nhật thống kê:

```mermaid
flowchart LR
    A["A. Nhận PaymentEvent<br/>Tiến trình 1"] --> S["Serialize"]
    S --> T["Kênh byte<br/>Network / Broker"]
    T --> D["Deserialize"]
    D --> B["B. Kiểm tra & tổng hợp<br/>Tiến trình 2"]
```

Trong bộ nhớ Java, một giá trị có thể là:

```java
record PaymentEvent(
    String eventId,
    String accountId,
    long amountMinor,
    String currency,
    long occurredAtEpochMillis
) {}
```

Đối tượng `PaymentEvent` ở tiến trình A là một cấu trúc nằm trong không gian địa chỉ của A. Một tham chiếu Java trỏ vào vùng nhớ của A **không có ý nghĩa trực tiếp** trong tiến trình B. Ta cần biến giá trị thành biểu diễn có thể giải mã độc lập với địa chỉ bộ nhớ và vòng đời đối tượng của bên gửi.

Điều này cũng giúp phân biệt hai khái niệm dễ nhầm:

- Trong mô hình dataflow như **Kahn Process Networks**, *process* là một đơn vị tính toán **logic**, có thể được hiện thực bằng thread trong cùng tiến trình hệ điều hành.
- **Ranh giới tiến trình hệ điều hành** là nơi hai chương trình có không gian địa chỉ tách biệt; giao tiếp thường đòi hỏi một cơ chế IPC, RPC, broker, file hoặc shared memory được tổ chức có chủ đích.

Không phải cứ thấy hai nút trên đồ thị là phải tuần tự hóa. Ví dụ, `CompletableFuture.thenApply(...)` trong cùng JVM thường chuyển đối tượng trực tiếp giữa các bước. `Flow.Publisher<T>` và `Flow.Subscriber<T>` trong cùng JVM cũng có thể trao đổi đối tượng `T`. **Serialization xuất hiện khi ranh giới giao tiếp yêu cầu chuyển đổi biểu diễn**, chẳng hạn khi pipeline chuyển sang RPC hoặc broker.

## 2. Cần phân biệt giá trị, biểu diễn và thông điệp

Một bản ghi nghiệp vụ và dạng byte của nó không phải cùng một thứ:

```text
Giá trị logic:
PaymentEvent(eventId="EV-42", amountMinor=125000, currency="VND")

Biểu diễn JSON minh họa:
{"eventId":"EV-42","amountMinor":125000,"currency":"VND"}

Biểu diễn nhị phân minh họa:
[version][eventId-length][eventId-bytes][amount-int64][currency-bytes]...
```

Bản ghi có cùng ngữ nghĩa có thể được mã hóa theo nhiều định dạng khác nhau. Người nhận chỉ khôi phục đúng khi biết **định dạng, phiên bản, kiểu dữ liệu, đơn vị và quy tắc giải mã**.

| Lớp hợp đồng | Câu hỏi phải trả lời | Ví dụ |
|---|---|---|
| **Ngữ nghĩa nghiệp vụ** | Trường dữ liệu có ý nghĩa gì? | `amountMinor` tính bằng đơn vị tiền nhỏ nhất của `currency` |
| **Schema** | Có những trường nào, kiểu và tính bắt buộc ra sao? | `eventId: string`, `amountMinor: int64` |
| **Serialization format** | Giá trị được biến thành byte bằng quy tắc nào? | JSON UTF-8, Protobuf, Avro |
| **Framing** | Phân biệt hai thông điệp liên tiếp như thế nào? | Prefix độ dài 4 byte hoặc mỗi broker record là một message |
| **Transport** | Byte đi qua đâu và có thể bị chia nhỏ không? | TCP stream, RPC, message broker |
| **Delivery** | Lặp, mất, lỗi và thứ tự được xử lý ra sao? | Retry + idempotency theo `eventId` |
| **Resource limits** | Payload/queue/in-flight tối đa bao nhiêu? | Frame không quá 1 MiB |

**Schema** giúp biểu diễn hình dạng dữ liệu; **ngữ nghĩa** giúp tránh sai nghiệp vụ. Hai phía có thể cùng đọc `amount: 125000` nhưng tạo kết quả khác nhau nếu một phía hiểu là VND và phía kia hiểu là số tiền đã quy đổi sang đơn vị khác.

## 3. Chuỗi byte phải đủ để khôi phục giá trị

Khi thiết kế bộ mã hóa/giải mã, hãy làm rõ các quy tắc sau.

### 3.1. Kiểu số, kích thước và thứ tự byte

Một số nguyên có thể được biểu diễn bằng 32 bit, 64 bit hoặc kiểu số có độ dài biến đổi. Với mã hóa nhị phân tùy biến, **endianness** phải thống nhất: chẳng hạn `DataOutputStream.writeInt` và `writeLong` của Java dùng thứ tự byte **big-endian**.

Nếu producer ghi `long` 64 bit nhưng consumer đọc `int` 32 bit, phần dữ liệu còn lại có thể bị diễn giải lệch sang trường tiếp theo. Với các sự kiện tài chính, dùng `double` để biểu diễn số tiền có thể tạo sai số do kiểu dấu phẩy động; nên thống nhất số nguyên đơn vị nhỏ nhất hoặc kiểu decimal với scale xác định.

### 3.2. Chuỗi và Unicode

Với chuỗi, cần thống nhất **UTF-8** hoặc encoding khác. Độ dài chuỗi tính theo **byte** sau khi mã hóa có thể khác số ký tự Unicode. Chẳng hạn một ký tự tiếng Việt có thể chiếm nhiều byte UTF-8.

Vì vậy, nếu gửi trường `name` kèm độ dài, phải quy định rõ đó là số **byte**, không phải số ký tự. Với dữ liệu quan trọng, bộ giải mã nên báo lỗi đối với UTF-8 không hợp lệ, tránh âm thầm thay ký tự làm hỏng khóa hoặc định danh.

### 3.3. Null, thiếu trường và giá trị mặc định

Ba trường hợp sau có thể mang ngữ nghĩa khác nhau:

```json
{}
```

```json
{"discount": null}
```

```json
{"discount": 0}
```

Thiếu trường có thể nghĩa là producer cũ chưa hỗ trợ; `null` có thể biểu diễn “không biết”; `0` là một giá trị hợp lệ. Schema phải quy định rõ trường bắt buộc, optional và cách tính default. Không được tự thay mọi giá trị thiếu bằng 0 nếu việc đó làm thay đổi nghiệp vụ.

### 3.4. Thời gian, đơn vị và timezone

Một timestamp dạng `1765000000000` không tự cho biết đơn vị là **giây** hay **mili giây**. Một chuỗi `2026-12-06 08:15` cũng không xác định timezone nếu thiếu offset hoặc hợp đồng kèm theo.

Một lựa chọn thường gặp là lưu `occurredAtEpochMillis` dưới dạng số nguyên 64 bit tính từ Unix epoch theo UTC, hoặc dùng timestamp ISO 8601 có timezone rõ ràng. Khi giải mã, không được nhầm **event time** (thời gian sự kiện thực sự xảy ra) với **processing time** (thời điểm tiến trình nhận/xử lý).

### 3.5. Danh sách, bản đồ và kiểu phức hợp

Với array, map hoặc record lồng nhau cần biết số phần tử, kiểu phần tử, cách biểu diễn khóa và giới hạn độ sâu. Phần tử nằm trong đồ thị đối tượng có tham chiếu vòng hoặc cùng một đối tượng được chia sẻ bởi nhiều trường không thể mặc nhiên được “khôi phục nguyên vẹn” chỉ nhờ chuyển sang JSON. Nhiều codec truyền **giá trị logic**, không giữ **địa chỉ đối tượng, khóa đồng bộ hoặc identity trong bộ nhớ**.

## 4. Framing: xác định ranh giới từng thông điệp

Một kênh byte kiểu TCP cung cấp **luồng byte**, không giữ ranh giới giữa các lần ứng dụng gọi `send`. Một lần `read` có thể nhận nửa thông điệp, một thông điệp đầy đủ hoặc byte của nhiều thông điệp liên tiếp.

```mermaid
sequenceDiagram
    participant P as Producer
    participant N as TCP byte stream
    participant C as Consumer
    P->>N: Ghi frame A (200 byte)
    P->>N: Ghi frame B (120 byte)
    N->>C: 50 byte đầu
    N->>C: 270 byte còn lại
    Note over C: Tái ghép A và B theo quy tắc framing
```

Vì thế cần một quy tắc framing rõ ràng:

- **Length-prefix:** đầu thông điệp chứa số byte của payload, sau đó đúng số byte ấy.
- **Delimiter:** dùng ký tự phân cách, nhưng phải xử lý ký tự phân cách xuất hiện trong payload.
- **Định dạng tự phân định:** codec có cấu trúc cho phép đọc trọn một thông điệp, nếu giao thức triển khai hỗ trợ.
- **Ranh giới message do transport cung cấp:** nhiều broker và RPC framework đã giữ sẵn khung ở tầng ứng dụng.

Ví dụ framing với length-prefix 4 byte:

```text
[00 00 00 0B] [11 byte payload] [00 00 00 05] [5 byte payload]
       11 byte                             5 byte
```

Trước khi cấp phát bộ nhớ theo length-prefix, consumer phải kiểm tra **giá trị hợp lệ và kích thước tối đa**. Nếu coi một giá trị độ dài do nguồn không đáng tin gửi đến là tin cậy, parser có thể cấp phát quá nhiều bộ nhớ hoặc bị từ chối dịch vụ.

Một **message broker record** có thể đóng vai trò frame logic; khi đó ứng dụng thường cần thống nhất codec và schema của record, nhưng không cần tự thêm một prefix độ dài nếu broker đã cung cấp ranh giới message.

## 5. Chọn định dạng serialization

| Định dạng / cách biểu diễn | Điểm mạnh | Điểm đánh đổi | Phù hợp khi |
|---|---|---|---|
| **JSON UTF-8** | Dễ quan sát, hỗ trợ rộng, có thể debug bằng công cụ thông thường | Payload dài; kiểu số/thời gian và null cần hợp đồng chặt chẽ | API, tích hợp nhiều ngôn ngữ, yêu cầu dễ đọc |
| **Protocol Buffers** | Schema định nghĩa rõ, mã hóa nhị phân gọn, hỗ trợ sinh mã nhiều ngôn ngữ | Cần quản lý `.proto`, field number, version và quy tắc tương thích | RPC và message streaming có hợp đồng schema |
| **Apache Avro** | Schema định nghĩa dữ liệu; hỗ trợ cơ chế writer/reader schema resolution | Đòi hỏi quản trị schema và quy tắc evolution phù hợp | Hệ thống dữ liệu, log sự kiện, trao đổi batch |
| **CBOR / MessagePack** | Mã hóa nhị phân cho cấu trúc dữ liệu tổng quát, thường gọn hơn JSON | Khó đọc trực tiếp; vẫn phải xác định schema ngữ nghĩa | Payload nhỏ, thiết bị hoặc giao tiếp nhị phân |
| **Định dạng nhị phân tùy biến** | Kiểm soát layout và chi phí mã hóa | Dễ sai offset, endianness, backward compatibility và bảo mật | Giao thức giới hạn, yêu cầu đặc biệt đã kiểm chứng |

Không có định dạng “tối ưu” trong mọi hệ thống. Hãy xét **khả năng tương thích, hiệu năng thực đo, ecosystem, bảo mật, công cụ debug, schema registry** và chính sách nâng cấp, không chỉ số byte trung bình.

Ví dụ, JSON dễ đọc nhưng nếu không quy định `amountMinor` phải là số nguyên trong phạm vi hỗ trợ, một consumer JavaScript có thể không bảo toàn chính xác mọi `int64` lớn. Với Protobuf, việc dùng lại field number cho ý nghĩa mới có thể dẫn đến đọc sai dữ liệu cũ, nên cần quy trình duy trì schema cẩn thận.

## 6. Schema evolution khi producer và consumer triển khai khác thời điểm

Hệ thống phân tán thường có khoảng thời gian mà producer mới và consumer cũ cùng tồn tại, hoặc dữ liệu cũ vẫn lưu trong broker trong khi consumer đã nâng cấp.

Hai câu hỏi cần kiểm tra riêng:

- **Backward compatibility:** consumer mới có đọc được dữ liệu do producer cũ ghi hay không?
- **Forward compatibility:** consumer cũ có đọc được dữ liệu do producer mới ghi hay không?

Tên gọi có thể được dùng khác đôi chút trong công cụ schema; khi triển khai, cần ghi rõ **chiều producer → consumer** trong test để tránh hiểu nhầm.

Ví dụ sự kiện phiên bản 1:

```json
{
  "eventId": "EV-42",
  "accountId": "AC-7",
  "amountMinor": 125000,
  "currency": "VND"
}
```

Phiên bản 2 bổ sung `sourceChannel`:

```json
{
  "eventId": "EV-42",
  "accountId": "AC-7",
  "amountMinor": 125000,
  "currency": "VND",
  "sourceChannel": "mobile"
}
```

Nếu `sourceChannel` là trường tùy chọn có default hợp lý và consumer cũ được thiết kế để bỏ qua trường không biết, thay đổi thường dễ tương thích hơn việc **đổi kiểu `amountMinor` từ số nguyên sang chuỗi** hoặc đổi ý nghĩa trường hiện có. Tuy nhiên, tính tương thích thực sự còn phụ thuộc **codec, schema resolution và logic nghiệp vụ**, không thể kết luận chỉ bằng việc nhìn JSON.

| Thay đổi | Rủi ro | Hướng xử lý |
|---|---|---|
| Thêm trường optional với default rõ | Reader cũ không hỗ trợ unknown field | Thử cả reader cũ và mới theo đúng codec |
| Xóa trường bắt buộc | Consumer cũ có thể từ chối message | Giai đoạn chuyển đổi/deprecate và schema mới |
| Đổi tên trường | Reader dựa vào tên hoặc field number có thể mất dữ liệu | Dùng alias/migration khi định dạng hỗ trợ |
| Đổi kiểu số hoặc đơn vị tiền | Giải mã lỗi hoặc **đọc được nhưng sai nghĩa** | Phiên bản mới, field mới, chuyển đổi tường minh |
| Tái sử dụng field number Protobuf | Dữ liệu cũ bị hiểu sai | Giữ số field đã dùng, đánh dấu reserved khi xóa |
| Đổi quy tắc null/default | Thay đổi kết quả nghiệp vụ | Kiểm thử với message thiếu trường và trường null |

Một quy trình nâng cấp đáng tin cậy thường gồm: đặt version/schema ID, kiểm tra compatibility trước khi phát hành, chạy **contract tests** qua nhiều cặp writer/reader, triển khai phía đọc có hỗ trợ schema mới trước (khi phù hợp), rồi mới chuyển phía ghi. Nếu dữ liệu được lưu lâu dài, phải xét cả reader tương lai đọc lại dữ liệu lịch sử.

## 7. Khi lỗi xảy ra ở bước nào?

```mermaid
flowchart LR
    A["Đối tượng A"] -->|Validate| V["Schema / Contract"]
    V -->|Serialize| S["Byte payload"]
    S -->|Transport| T["Kênh"]
    T -->|Frame + Decode| D["Đối tượng B"]
    D -->|Business logic| O["Kết quả"]
```

Các lỗi cần phân loại để chọn cách xử lý phù hợp:

| Nơi phát hiện | Lỗi ví dụ | Cách xử lý thường phù hợp |
|---|---|---|
| **Validate trước serialize** | `eventId` rỗng, số tiền âm | Từ chối dữ liệu tại nguồn, báo lỗi rõ |
| **Serialize** | Giá trị không nằm trong phạm vi được hỗ trợ | Sửa bản ghi/schema hoặc mã hóa có kiểm soát |
| **Transport / framing** | Kết nối bị ngắt, frame thiếu byte, size quá lớn | Timeout, retry theo hợp đồng, giới hạn tài nguyên |
| **Deserialize** | Phiên bản chưa hỗ trợ, UTF-8 không hợp lệ, trường bắt buộc thiếu | Dead-letter/quarantine hoặc từ chối có thể quan sát |
| **Business logic** | Thanh toán đã xử lý, tài khoản bị khóa | Áp dụng quy tắc nghiệp vụ, idempotency |
| **Ack/commit** | Xử lý xong nhưng mất phản hồi | Có thể phải gửi lại; sink cần chịu được trùng lặp |

Đặc biệt, **serialize/deserialize thành công không đồng nghĩa đã xử lý nghiệp vụ thành công**. Một message có schema hợp lệ vẫn có thể chứa giao dịch không hợp lệ. Và **acknowledgement** ở tầng broker có thể chỉ xác nhận đã lưu hoặc đã chuyển giao message, không nhất thiết chứng minh transaction trong CSDL đã commit.

## 8. Ví dụ Java 17: encode/decode với version, UTF-8 và length-prefix

Ví dụ sau minh họa **một giao thức byte tự định nghĩa** để hiểu các nguyên tắc framing. Trong ứng dụng thực tế nên ưu tiên một codec và giao thức đã được kiểm chứng khi phù hợp.

Thông điệp được đóng gói:

```text
FRAME:
[4-byte payloadLength][PAYLOAD]

PAYLOAD v1:
[4-byte MAGIC = 0x44464C57]["version": 1 byte]
[4-byte eventIdLength][eventId UTF-8]
[4-byte accountIdLength][accountId UTF-8]
[8-byte amountMinor]
[4-byte currencyLength][currency UTF-8]
[8-byte occurredAtEpochMillis]
```

Mọi trường số dùng **big-endian** qua `DataOutputStream/DataInputStream`; độ dài chuỗi là **số byte UTF-8**. Ví dụ giới hạn frame 4096 byte và mỗi trường text 128 byte. Một frame đầy đủ được nhận bởi `decodeFrame`; việc đọc từ socket theo nhiều lượt để tạo đủ frame là trách nhiệm của tầng transport.

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Objects;

public class DataflowWireDemo {
    private static final int MAGIC = 0x44464C57; // "DFLW"
    private static final int VERSION = 1;
    private static final int MAX_FRAME_BYTES = 4096;
    private static final int MAX_TEXT_BYTES = 128;

    record PaymentEvent(
            String eventId,
            String accountId,
            long amountMinor,
            String currency,
            Instant occurredAt) {}

    static void validate(PaymentEvent event) {
        Objects.requireNonNull(event, "event");
        if (event.eventId() == null || event.eventId().isBlank()
                || event.accountId() == null || event.accountId().isBlank()
                || event.currency() == null || event.currency().isBlank()
                || event.occurredAt() == null || event.amountMinor() <= 0) {
            throw new IllegalArgumentException("PaymentEvent không hợp lệ");
        }
    }

    static void writeText(DataOutputStream out, String value)
            throws IOException {
        byte[] utf8 = value.getBytes(StandardCharsets.UTF_8);
        if (utf8.length > MAX_TEXT_BYTES) {
            throw new IOException("Trường text vượt giới hạn");
        }
        out.writeInt(utf8.length);
        out.write(utf8);
    }

    static String readText(DataInputStream in) throws IOException {
        int length = in.readInt();
        if (length < 0 || length > MAX_TEXT_BYTES || length > in.available()) {
            throw new IOException("Độ dài text không hợp lệ");
        }
        byte[] bytes = new byte[length];
        in.readFully(bytes);
        try {
            return StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes))
                    .toString();
        } catch (CharacterCodingException ex) {
            throw new IOException("UTF-8 không hợp lệ", ex);
        }
    }

    static byte[] encode(PaymentEvent event) throws IOException {
        validate(event);

        ByteArrayOutputStream payloadBytes = new ByteArrayOutputStream();
        try (DataOutputStream payload = new DataOutputStream(payloadBytes)) {
            payload.writeInt(MAGIC);
            payload.writeByte(VERSION);
            writeText(payload, event.eventId());
            writeText(payload, event.accountId());
            payload.writeLong(event.amountMinor());
            writeText(payload, event.currency());
            payload.writeLong(event.occurredAt().toEpochMilli());
        }

        byte[] content = payloadBytes.toByteArray();
        if (content.length == 0 || content.length > MAX_FRAME_BYTES) {
            throw new IOException("Payload vượt giới hạn");
        }

        ByteArrayOutputStream frameBytes = new ByteArrayOutputStream();
        try (DataOutputStream frame = new DataOutputStream(frameBytes)) {
            frame.writeInt(content.length); // Prefix độ dài 4 byte.
            frame.write(content);
        }
        return frameBytes.toByteArray();
    }

    static PaymentEvent decodeFrame(byte[] frameBytes) throws IOException {
        Objects.requireNonNull(frameBytes, "frameBytes");

        if (frameBytes.length < Integer.BYTES) {
            throw new IOException("Thiếu length-prefix");
        }

        try (DataInputStream frame = new DataInputStream(
                new ByteArrayInputStream(frameBytes))) {
            int length = frame.readInt();

            // Ví dụ nhận toàn bộ frame, nên kiểm tra chính xác số byte.
            if (length <= 0 || length > MAX_FRAME_BYTES
                    || length != frameBytes.length - Integer.BYTES) {
                throw new IOException("Frame length không hợp lệ");
            }

            byte[] content = new byte[length];
            frame.readFully(content);

            try (DataInputStream payload = new DataInputStream(
                    new ByteArrayInputStream(content))) {
                if (payload.readInt() != MAGIC) {
                    throw new IOException("Sai magic header");
                }
                if (payload.readUnsignedByte() != VERSION) {
                    throw new IOException("Version chưa được hỗ trợ");
                }

                String eventId = readText(payload);
                String accountId = readText(payload);
                long amount = payload.readLong();
                String currency = readText(payload);
                long epochMillis = payload.readLong();

                if (payload.available() != 0) {
                    throw new IOException("Payload chứa byte dư");
                }

                PaymentEvent event = new PaymentEvent(eventId, accountId,
                        amount, currency, Instant.ofEpochMilli(epochMillis));
                validate(event);
                return event;
            }
        }
    }

    public static void main(String[] args) throws IOException {
        PaymentEvent original = new PaymentEvent(
                "EV-42", "AC-7", 125000, "VND",
                Instant.parse("2026-12-06T08:15:00Z"));

        byte[] frame = encode(original);
        PaymentEvent restored = decodeFrame(frame);

        System.out.println("Kích thước frame: " + frame.length + " byte");
        System.out.println("Khôi phục đúng: " + original.equals(restored));
        System.out.println(restored);
    }
}
```

Lưu thành `DataflowWireDemo.java`, sau đó chạy `javac DataflowWireDemo.java` và `java DataflowWireDemo` (Java 17+). Chương trình in `Khôi phục đúng: true` cùng nội dung record.

**Những đặc tính đã mô phỏng:**

- **Version và magic header:** decoder phát hiện thông điệp sai giao thức hoặc không hỗ trợ version.
- **Length-prefix:** giúp nhận diện payload của từng thông điệp khi trao đổi trên một byte stream.
- **UTF-8 nghiêm ngặt:** giải mã thất bại nếu byte không đại diện chuỗi UTF-8 hợp lệ.
- **Độ dài có giới hạn:** từ chối length và text quá lớn trước khi tạo mảng tương ứng.
- **Đơn vị thời gian rõ ràng:** timestamp ở dạng số mili giây tính từ Unix epoch UTC.
- **Validation:** sau khi decode, bản ghi vẫn phải được kiểm tra theo hợp đồng nghiệp vụ.

**Giới hạn của ví dụ:** hàm `decodeFrame` nhận *toàn bộ frame* đã được thu thập sẵn. Đây không phải mã đọc socket hoàn chỉnh, không có authentication, encryption, checksum, phân vùng, retry, xử lý dữ liệu cũ hay tương thích nhiều version. `DataInputStream.available()` trong ví dụ chỉ được dùng trên `ByteArrayInputStream` đã có đầy đủ payload; không dùng `available()` làm dấu hiệu một frame đã nhận đủ từ socket thật.

## 9. Schema và contract test khi kết nối hai tiến trình

Một chương trình test codec không chỉ kiểm tra rằng `decode(encode(x))` trả lại `x`. Điều đó cần thiết nhưng chưa đủ: nếu **cả encoder và decoder cùng hiểu sai một quy tắc**, round-trip có thể vẫn thành công trong cùng ngôn ngữ.

Nên có các nhóm kiểm tra sau:

1. **Golden payload:** một byte sequence chuẩn được tạo từ một encoder cụ thể và reader độc lập đọc được nó.
2. **Cross-language:** Java producer và Go/Python/JavaScript consumer cho ra cùng giá trị và đơn vị.
3. **Compatibility:** producer v1 → consumer v2, producer v2 → consumer v1 khi hợp đồng yêu cầu.
4. **Boundary values:** chuỗi rỗng, UTF-8 đa byte, `long` lớn, null/optional, kích thước tối đa.
5. **Malformed payload:** length âm, frame thiếu, version lạ, UTF-8 lỗi, trường thiếu, trường dư.
6. **Semantics:** timezone, currency, precision, default, khóa định danh và thứ tự.

Ví dụ về test ngữ nghĩa quan trọng: producer gửi số tiền `125000` kèm `currency="VND"`; reader phải giữ đúng đơn vị tiền. Nếu thay đổi sang `amountDecimal`, cần xác định chính xác quy tắc quy đổi và xử lý dữ liệu lịch sử.

## 10. Retry, thứ tự và idempotency nằm ngoài serialization

Giả sử worker A gửi `PaymentEvent EV-42` cho worker B. B ghi thành công nhưng phản hồi bị mất, nên A gửi lại cùng frame.

```mermaid
sequenceDiagram
    participant A as Producer A
    participant B as Consumer B
    participant DB as Database
    A->>B: EV-42 (frame 1)
    B->>DB: Commit EV-42
    DB-->>B: Thành công
    Note over A,B: Phản hồi bị mất
    A->>B: Retry EV-42 (frame 2)
    B->>DB: Kiểm tra idempotency key EV-42
    DB-->>B: Đã xử lý; không ghi trùng
    B-->>A: Ack
```

Hai frame có cùng dữ liệu không có nghĩa backend tự chống ghi trùng. Cần cơ chế **idempotency/deduplication** dựa trên định danh ổn định như `eventId` cùng với giao dịch hoặc ràng buộc uniqueness phù hợp.

Tương tự, **serialization không bảo đảm ordering** khi các message được gửi qua nhiều partition, retry hoặc nhiều consumer. Nếu thứ tự theo `accountId` là yêu cầu nghiệp vụ, phải quy định partition key, trình tự xử lý và cách xử lý message đến muộn hoặc bị gửi lại.

Nên phân biệt bốn mốc:

```text
Đã encode ≠ đã gửi ≠ đã nhận/đã lưu broker ≠ đã xử lý và commit nghiệp vụ
```

`CompletableFuture` có thể biểu diễn kết quả của lời gọi RPC; hoàn tất future chỉ mang ý nghĩa mà client/RPC định nghĩa. Nó không tự tạo bảo đảm exactly-once xuyên qua tiến trình và cơ sở dữ liệu.

## 11. Serialization ảnh hưởng thế nào đến hiệu năng và backpressure?

Khi một cạnh dataflow đi qua mạng, mỗi phần tử cần CPU để encode/decode, byte để truyền và bộ nhớ để giữ buffer. Các chi phí thường gặp gồm:

- **CPU:** chuyển đổi object ↔ bytes, kiểm tra schema, nén/giải nén.
- **Cấp phát:** mảng byte, chuỗi, bản ghi và bản sao dữ liệu.
- **Network:** số byte thực truyền, round trip, batch và header.
- **Queue/buffer:** khi consumer chậm, thông điệp phải chờ ở tiến trình nguồn, broker hoặc tiến trình đích.
- **GC/latency:** object và byte array tồn tại lâu hơn khi hàng đợi tăng.

Ví dụ nguồn phát 2.000 sự kiện/giây, mỗi payload trung bình 512 byte chưa tính framing và header:

```text
Tốc độ payload = 2.000 × 512 = 1.024.000 byte/giây
              ≈ 1,02 MB/giây (thập phân).
```

Nếu một hàng đợi giữ 10.000 sự kiện, chỉ payload đã chiếm khoảng `10.000 × 512 = 5.120.000 byte` (~4,88 MiB), chưa tính overhead đối tượng, index và buffer của transport. Dùng batch có thể giảm overhead mỗi lượt gửi, nhưng cũng tăng **độ trễ gom lô** và **phạm vi phải xử lý lại** khi một batch lỗi.

### Khi nào cần backpressure?

Giả sử producer phát 2.000 sự kiện/giây còn consumer chỉ decode và xử lý được 1.500 sự kiện/giây. Nếu không điều tiết hoặc mất dữ liệu, backlog tăng khoảng **500 sự kiện/giây**. Dù codec rất gọn, chênh lệch này vẫn làm queue tăng không giới hạn về mặt mô hình.

Trong Reactive Streams, `Subscriber.request(n)` điều tiết số **phần tử `T`** publisher được phát. Nếu `T` là `byte[]` chứa một frame, `request(10)` nghĩa là tối đa 10 frame, **không phải 10 byte**. Nếu một frame chứa cả batch, phải giới hạn thêm byte/bản ghi trong mỗi batch; demand theo số frame một mình không bảo đảm giới hạn byte.

Nên đo **payload bytes/sec, kích thước P95/P99, thời gian serialize/deserialize, queue depth, in-flight bytes, retry và decode failures**. Chọn codec cần dựa trên tải thật và ngưỡng độ trễ, không chỉ kích thước một bản ghi mẫu.

## 12. Bảo mật và dữ liệu nhạy cảm ở ranh giới tiến trình

Payload đến từ mạng hoặc broker có thể bị lỗi hoặc không đáng tin. Parser là **bề mặt tiếp nhận dữ liệu**, vì vậy cần kiểm soát:

- **Giới hạn size, count và độ sâu:** từ chối chuỗi quá dài, danh sách lồng sâu, số phần tử vượt ngưỡng hoặc payload nén bung ra quá lớn.
- **Validation kiểu và ngữ nghĩa:** kiểm tra schema, enum, range, timestamp, identifier; không dùng dữ liệu chưa validate để tạo lệnh hoặc đường dẫn.
- **Quyền truy cập và xác thực:** xác minh producer/consumer được phép gửi hoặc nhận loại dữ liệu đó.
- **Bảo vệ khi truyền và lưu:** TLS hoặc cơ chế mã hóa và kiểm soát quyền phù hợp với hạ tầng.
- **Không deserialization đối tượng tùy ý:** tránh giải tuần tự hóa object graph từ nguồn không tin cậy bằng Java native serialization hoặc cơ chế cho phép tải lớp/thực thi logic không kiểm soát.
- **Không ghi log toàn bộ payload nhạy cảm:** log schema ID, kích thước, lỗi, trace ID và metadata đã được cho phép; che hoặc loại bỏ thông tin cá nhân/bí mật.

Một byte stream hợp lệ về framing vẫn có thể là payload độc hại về kích thước, kiểu hoặc ngữ nghĩa. Ngược lại, mã hóa TLS bảo vệ kênh truyền **không thay thế** xác thực nguồn, phân quyền hay validation dữ liệu.

## 13. Áp dụng vào pipeline phân tán

Ví dụ một pipeline xử lý thanh toán qua broker:

```mermaid
flowchart LR
    P["Producer<br/>PaymentEvent"] --> V["Validate schema"]
    V --> E["Encode + metadata"]
    E --> Q["Broker topic / partition"]
    Q --> D["Decode + version"]
    D --> C["Consumer business logic"]
    C --> DB["Database / Sink"]
```

Một hợp đồng cạnh `Producer → Consumer` nên ghi ít nhất:

| Thành phần | Quyết định mẫu |
|---|---|
| **Đơn vị truyền** | Một `PaymentEvent` trên một broker record |
| **Schema** | `PaymentEvent.v1`, trường bắt buộc, default |
| **Codec** | Protobuf với schema ID đã công bố |
| **Định danh** | `eventId` ổn định qua retry |
| **Đơn vị tiền** | `amountMinor` kiểu `int64` + `currency` |
| **Timestamp** | Unix epoch milliseconds UTC |
| **Partition key** | `accountId` khi cần thứ tự theo tài khoản |
| **Size limit** | Không quá 1 MiB cho một message |
| **Delivery** | At-least-once; consumer ghi idempotent |
| **Error handling** | Retry lỗi tạm thời; quarantine lỗi decode không thể phục hồi |
| **Compatibility** | Kiểm tra writer/reader khi nâng cấp schema |
| **Backpressure** | Giới hạn inflight và queue; theo dõi lag |
| **Observability** | Trace/correlation ID, latency, size, decode errors |

Các giá trị trong bảng là **mẫu thiết kế**, không phải cấu hình mặc định của một broker cụ thể. Nếu cần gắn metadata như `traceId`, `schemaId`, `contentType`, `encoding` hoặc `eventId`, hãy quyết định trường nào nằm ở **header** và trường nào ở **payload**. Cả hai phía phải thống nhất cách đọc chúng; tránh trộn lẫn trace ID với khóa định danh nghiệp vụ.

Trong pipeline ghép luồng, cần giữ cùng `orderId`, `accountId` hoặc khóa ghép giữa các record sau encode/decode. Nếu dữ liệu được chia thành nhiều partition, quy tắc ghép theo event time, watermark và chính sách sự kiện đến muộn vẫn phải được định nghĩa ở tầng xử lý, không do codec quyết định.

## 14. Bài tập tự kiểm tra

Một hệ thống có hai tiến trình Java chạy trên hai máy. A phát `OrderEvent` vào một TCP connection, B đọc rồi ghi CSDL. A dùng định dạng:

```text
[4-byte length][1-byte version][UTF-8 orderId][8-byte amount]
```

Trong quá trình thử nghiệm, B đôi khi nhận một nửa message, đôi khi nhận hai message trong một lần `read`. Sau khi nâng version, một số message bị từ chối; khi timeout, thỉnh thoảng xuất hiện đơn hàng trùng.

**Câu hỏi:**

1. Vì sao một lần TCP `read` không thể mặc nhiên coi là một message?
2. Định dạng trên còn thiếu quy tắc nào để B biết trường `orderId` kết thúc ở đâu?
3. B cần làm gì trước khi cấp phát mảng byte dựa trên length-prefix?
4. Nếu A thêm một trường mới, có thể khẳng định B phiên bản cũ đọc được không?
5. Vì sao serializer chuẩn và TCP tin cậy vẫn không tự bảo đảm không ghi trùng khi retry?
6. Nếu chuyển `OrderEvent` thành JSON, cần thống nhất những vấn đề nào của số tiền và timestamp?
7. Nếu dùng `Flow.Publisher<byte[]>`, `request(5)` cấp quyền nhận tối đa bao nhiêu **phần tử**?

**Đáp án gợi ý:**

1. TCP chỉ cung cấp luồng byte; dữ liệu có thể bị chia hoặc gộp theo các lần nhận. B phải tái ghép frame đúng length-prefix.
2. Cần thêm độ dài `orderId`, dấu phân cách có escaping hoặc schema tự phân định; chỉ biết UTF-8 và độ dài toàn frame chưa đủ để tách chắc chắn mọi trường.
3. Kiểm tra length dương, nhỏ hơn giới hạn tối đa được cấu hình, không overflow và tuân theo điều kiện protocol.
4. Không. Phải thử compatibility với codec, schema và reader cũ; cách xử lý unknown field phụ thuộc định dạng.
5. Có thể xảy ra tình huống B đã commit nhưng phản hồi bị mất, A gửi lại; cần `eventId`/idempotency và hợp đồng commit/ack phù hợp.
6. Quy định kiểu số (tránh mất precision), đơn vị tiền, currency, cách diễn giải null/default và chuẩn timestamp có timezone/đơn vị rõ.
7. Tối đa **5 phần tử `byte[]`**, không phải 5 byte. Kích thước mỗi phần tử cần giới hạn riêng.

### Ghi nhớ

**Tuần tự hóa** giải quyết việc biến dữ liệu có cấu trúc thành một biểu diễn có thể chuyển qua ranh giới tiến trình; **framing** xác định ranh giới từng message; **schema và hợp đồng ngữ nghĩa** giúp hai phía khôi phục cùng giá trị. Muốn một pipeline dataflow phân tán vận hành đúng, còn phải thiết kế rõ version compatibility, giới hạn payload, lỗi và retry, ordering, idempotency, backpressure và bảo mật. Chuyển được byte qua mạng mới là một phần của bài toán: quan trọng hơn là **bên nhận hiểu và xử lý đúng cùng một dữ liệu**.
