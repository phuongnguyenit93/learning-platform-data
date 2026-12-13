# Biến thể chưa biết và cách giữ dữ liệu không nhận diện được

Một hệ thống học tập dùng sự kiện để cập nhật tiến độ, cấp chứng chỉ và gửi thông báo. Phiên bản mới của service bắt đầu phát sự kiện `CertificateRevoked`, nhưng một consumer vẫn chạy phiên bản cũ chỉ biết `ProgressAdded` và `TitleChanged`. Consumer cũ phải làm gì khi gặp **một biến thể (*variant*) chưa biết**?

Nếu nó tự chuyển biến thể mới thành `ProgressAdded`, hệ có thể cập nhật sai trạng thái. Nếu vứt toàn bộ sự kiện, nó có thể làm mất dữ liệu cần chuyển tiếp hoặc đối soát. Nếu giữ nguyên bytes nhưng tự động thực thi sau khi nâng cấp, nó lại có thể tạo tác động ngoài ý muốn. Đây là một vấn đề **tiến hóa lược đồ (*schema evolution*)**: phân biệt **dữ liệu không hiểu** với **dữ liệu không hợp lệ**, và quyết định giữ, chuyển tiếp, cách ly hay từ chối theo một hợp đồng rõ ràng.

Trong **Data Oriented Programming (DOP)**, chúng ta ưu tiên biểu diễn dữ liệu bằng các biến thể tường minh, hợp đồng phiên bản và ranh giới mutation rõ ràng. Khi phát triển hệ thống phân tán, không thể giả định mọi producer, consumer, queue, database và bản lưu lịch sử được nâng cấp cùng một thời điểm. Vì vậy, nhiều hệ cần khả năng **đọc có kiểm soát, giữ phần chưa hiểu và không đánh mất ý nghĩa về sau**.

Bài thuộc chương **Tiến hóa lược đồ** của module **DATA_ORIENTED_PROGRAMMING**. Chúng ta sẽ xây dựng một mô hình dữ liệu có biến thể đã biết và biến thể chưa biết, phân tích việc giữ nguyên payload trong JSON và binary wire format, viết **Java 17** minh họa round-trip bảo toàn bytes, rồi xem xét bảo mật, quyền sở hữu bộ nhớ, batch, ECS và kế hoạch kiểm thử tương thích.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **unknown variant**, **unknown field**, **unknown enum value**, **unsupported schema version** và **malformed input**.
2. Chọn chính sách rõ ràng cho dữ liệu chưa hiểu: từ chối, cách ly, lưu nguyên dạng hoặc chuyển tiếp opaque.
3. Thiết kế kiểu tổng hợp dữ liệu có nhánh `Unknown`, thay vì gán bừa một biến thể mặc định.
4. Phân biệt **bảo toàn ý nghĩa logic**, **bảo toàn từng field chưa biết** và **bảo toàn nguyên byte trên wire**.
5. Thiết kế envelope với **type discriminator**, phiên bản framing, độ dài payload và giới hạn tài nguyên.
6. Biết khi nào có thể **skip một variant** nhờ trường length, và khi nào parser buộc phải từ chối.
7. Cài đặt **sealed interface** Java 17 với các record đã biết và một lớp opaque sao chép phòng vệ dữ liệu.
8. Thực hiện chu trình decode–store–encode mà không làm mất bytes của một biến thể chưa biết trong cùng wire protocol.
9. Không tái diễn giải **known type có payload sai** thành `Unknown` để né validation.
10. Đánh giá retention, signature, replay, authorization, observability, hiệu năng và migration trước khi bật forward compatibility.

## 2. “Không biết” có nhiều nghĩa khác nhau

Giả sử một message từ producer mới:

```json
{
  "eventId": 7301,
  "kind": "CertificateRevoked",
  "payload": {
    "certificateId": 556,
    "reason": "EXPIRED"
  }
}
```

Consumer cũ có thể không hiểu `CertificateRevoked`, nhưng vẫn hiểu **envelope**: `eventId`, `kind`, `payload`. Đó là trường hợp **unknown variant**.

Ngược lại, nếu `kind` vẫn là `ProgressAdded` nhưng có thêm trường:

```json
{
  "eventId": 7302,
  "kind": "ProgressAdded",
  "payload": {
    "delta": 3,
    "originDevice": "mobile"
  }
}
```

thì `originDevice` là **unknown field trong một biến thể đã biết**.

Nếu consumer biết biến thể `SetVisibility` và field `mode`, nhưng `mode` có giá trị mới `FOLLOWERS_ONLY`, đó là **unknown enum value**.

Nếu bytes không thể được parse thành JSON hoặc frame nhị phân có length sai, đó là **malformed input**, không phải một biến thể hợp lệ đang chờ phiên bản mới.

### 2.1. Bảng phân biệt

| Tình huống | Consumer cũ hiểu được gì? | Hành vi có thể phù hợp |
| --- | --- | --- |
| Unknown variant | Envelope và type code, không hiểu payload | Giữ opaque/chuyển tiếp/cách ly tùy vai trò |
| Unknown field | Hiểu variant, không hiểu một trường phụ | Giữ extension field hoặc reject nếu nguy hiểm |
| Unknown enum | Hiểu field, không hiểu giá trị miền mới | Explicit `UnknownValue` hoặc fail-closed |
| Unsupported frame version | Không chắc cách đọc cấu trúc bao ngoài | Từ chối/quarantine raw bytes có giới hạn |
| Known variant, payload sai | Biết schema nhưng dữ liệu vi phạm | **Reject**, không giả làm Unknown |
| Truncated/corrupt frame | Không đủ bytes để xác định ranh giới | **Reject**, không đoán phần còn lại |
| Unknown business ID | Decode được nhưng entity không tồn tại | Reconcile/validation nghiệp vụ, không phải unknown variant |

**Nguyên tắc:** chỉ coi payload là “opaque nhưng giữ được” khi **phần bao ngoài đã được xác thực đủ để biết chính xác ranh giới và định danh**.

## 3. Vì sao hệ thống có thể gặp biến thể tương lai?

Nâng cấp nhiều service thường diễn ra theo thời gian:

```text
T0: Producer v1       -> Consumer v1
T1: Producer v2       -> Consumer v1
T2: Producer v2       -> Consumer v2
T3: Replay message v1 -> Consumer v2
```

Trong khoảng T1, consumer v1 có thể nhận biến thể chỉ producer v2 biết. Khi đọc lại event log ở T3, consumer mới vẫn phải hiểu hoặc chuyển đổi dữ liệu cũ.

Nguồn của mismatch:

- Triển khai từng phần và rollback một service.
- Queue giữ message qua nhiều phiên bản.
- File/snapshot được ghi nhiều năm trước.
- Mobile client chưa cập nhật.
- Một tenant dùng feature mới trước tenant khác.
- Consumer theo batch xử lý dữ liệu từ nhiều producer.
- Plugin hoặc đối tác có lịch phát hành riêng.
- Khôi phục dữ liệu từ backup cũ.
- Nhiều service cùng đọc một event stream nhưng không cần hiểu mọi loại sự kiện.

### 3.1. Forward vs backward compatibility

**Backward compatibility** (tùy cách định nghĩa vai trò): reader mới vẫn đọc được dữ liệu của writer cũ.

**Forward compatibility:** reader cũ có cách xử lý an toàn khi gặp dữ liệu từ writer mới.

Không nên chỉ gắn nhãn “backward” hoặc “forward” mà không nêu rõ **phiên bản writer nào, reader nào, và thao tác mong đợi là đọc để hiểu, lưu hay chuyển tiếp**.

Ví dụ:

```text
Reader v1 + Writer v2:
  parse envelope v1-compatible     -> có thể
  hiểu kind mới                    -> không
  giữ và chuyển kind mới nguyên vẹn -> có thể nếu protocol hỗ trợ
  thực thi kind mới                -> không
```

**Forwarding an toàn không đồng nghĩa với processing an toàn.**

## 4. Mô hình tư duy: sum type mở tại ranh giới

Một tập biến thể đóng trong code có thể được diễn giải như kiểu tổng (*sum type*):

```text
EventBody =
    ProgressAdded(delta)
  | TitleChanged(title)
```

Trong Java 17, có thể diễn đạt với `sealed interface` và `record`:

```java
sealed interface EventBody
        permits ProgressAdded, TitleChanged {
}

record ProgressAdded(int delta) implements EventBody {}

record TitleChanged(String title) implements EventBody {}
```

Kiểu sealed giúp compiler và người đọc nhìn thấy các lựa chọn hiện biết. Nhưng một **giao thức tiến hóa** có thể thêm loại mới mà binary đang chạy chưa có class tương ứng.

Để xử lý biến thể chưa biết, mô hình dữ liệu ở **trust boundary** có thể chủ ý chừa một nhánh:

```text
EventBody =
    ProgressAdded(delta)
  | TitleChanged(title)
  | UnknownVariant(typeCode, rawPayload)
```

Nhánh `UnknownVariant` là một **giá trị dữ liệu hợp lệ ở mức truyền tải**, nhưng không được hiểu như một **command nghiệp vụ hợp lệ để thực thi**.

### 4.1. Hai lớp kiểu dữ liệu khác nhau

Một thiết kế quan trọng:

```text
DecodedEnvelope
  = KnownEvent | UnknownVariant
        |
        v
ValidatedExecutableCommand
  = chỉ những biến thể đã được hiểu,
    có quyền, có ràng buộc nghiệp vụ hợp lệ
```

Không ép mọi `DecodedEnvelope` thành `ExecutableCommand`.

Nếu một consumer chỉ phục vụ **tính toán tiến độ**, nó có thể từ chối hoặc cách ly `UnknownVariant`. Nếu một consumer là **relay chuyển sự kiện**, nó có thể cần giữ payload nguyên dạng và chuyển tiếp dù không hiểu.

Vai trò consumer quyết định chính sách, không phải chỉ kiểu dữ liệu.

## 5. Ba mức “giữ dữ liệu”

Từ “preserve” dễ gây nhầm vì có ít nhất ba mức.

### 5.1. Giữ ý nghĩa đã hiểu

Giả sử JSON:

```json
{"kind":"ProgressAdded","payload":{"delta":3}}
```

Sau parse rồi encode lại, consumer có thể đổi khoảng trắng hoặc thứ tự trường:

```json
{
  "payload": {"delta": 3},
  "kind": "ProgressAdded"
}
```

Cùng ý nghĩa logic với parser phù hợp, **khác byte**.

### 5.2. Giữ unknown fields trong mô hình trung gian

Consumer hiểu `delta` nhưng giữ thêm:

```json
{
  "kind": "ProgressAdded",
  "payload": {
    "delta": 3,
    "originDevice": "tablet"
  }
}
```

Khi serialize lại, `originDevice` vẫn tồn tại. Nhưng thứ tự field, whitespace và biểu diễn số có thể đã đổi. Đây là **field-level preservation**, không chắc bytewise preservation.

### 5.3. Giữ nguyên raw bytes

Consumer giữ một payload blob:

```text
typeCode = 700
rawPayload = [0x00, 0xFF, 0x80, ...]
```

Nó không parse payload và khi xuất lại cùng định dạng, dùng **chính những bytes đã lưu**.

Mức này hữu ích nếu consumer chỉ làm relay/archive, hoặc cần reprocess khi phiên bản mới ra mắt. Nhưng nó đòi quản lý:

- Frame và metadata bao ngoài.
- Bytes gốc có phải dữ liệu đã xác thực không.
- Giới hạn kích thước và retention.
- Ownership/lifetime của buffer.
- Chữ ký/hash có ràng buộc trên toàn frame hay payload.
- Liệu việc encode lại header có giữ bitwise toàn frame hay không.

**Giữ raw payload không mặc nhiên giữ nguyên toàn wire frame** nếu header bị chuẩn hóa hoặc protocol có padding, thứ tự field, checksum hay metadata khác.

## 6. Không được giả làm một biến thể mặc định

Một anti-pattern:

```java
switch (kind) {
    case "ProgressAdded" -> addProgress(payload);
    case "TitleChanged" -> changeTitle(payload);
    default -> addProgress(payload); // Sai nghiêm trọng.
}
```

Giá trị unknown có thể là một hành động có **tác động trái ngược**, ví dụ thu hồi chứng chỉ hoặc khóa tài khoản. Gán fallback thành biến thể cũ có thể tạo hiệu ứng không được phép.

Tương tự:

```java
enum Visibility {
    PUBLIC,
    PRIVATE
}
```

Nếu producer mới gửi `OWNER_ONLY`, reader cũ **không được mặc định** về `PUBLIC` chỉ để parse thành công.

### 6.1. Policy explicit

Một xử lý tốt phân loại:

```text
Known, valid, authorized
    -> có thể thực thi

Unknown, envelope valid
    -> store opaque / forward / quarantine / reject

Known, payload invalid
    -> reject

Unknown, envelope invalid
    -> reject

Unauthorized
    -> reject bất kể known/unknown
```

**Unknown là một trạng thái có tên**, không phải một `null` hoặc enum mặc định bị giấu.

## 7. Khi nào giữ unknown là hợp lý?

Các thành phần có thể có nhu cầu khác nhau:

| Thành phần | Giữ unknown? | Thực thi unknown? | Lý do |
| --- | --- | --- | --- |
| Event relay | Thường cân nhắc | Không | Không mất bytes khi chuyển tiếp |
| Event archive | Có thể, có giới hạn | Không | Cần replay/migration |
| Schema gateway | Tùy compatibility contract | Không, trừ khi hiểu | Bảo toàn wire data/extension |
| Dashboard thống kê | Có thể bỏ qua có ghi nhận | Không | Chỉ tính các loại đã biết |
| Command executor | Thường reject/quarantine | **Không** | Không biết side effect |
| Authorization service | Thường fail-closed | **Không** | Unknown có thể ảnh hưởng quyền |
| Audit log | Cân nhắc lưu dạng giới hạn | Không | Truy vết và điều tra |
| ECS/network sync | Chỉ khi protocol định nghĩa | Không ghi vào component chưa biết | Tránh hỏng state |

**Không có quy tắc “luôn giữ”**. Một hệ có giới hạn pháp lý, quyền riêng tư hoặc chống DoS có thể phải từ chối hoặc xóa unknown ngay tại boundary.

### 7.1. Giữ unknown không đồng nghĩa “ignore”

Có ba hành vi rất khác nhau:

- **Ignore and drop:** không lưu, không chuyển tiếp.
- **Preserve but do not interpret:** giữ nguyên dữ liệu và metadata.
- **Interpret using a fallback:** thường nguy hiểm khi không có hợp đồng.

Tài liệu API phải nói rõ đang làm điều nào.

## 8. Để skip unknown, wire format phải có ranh giới

Trong một binary protocol, parser phải biết payload của biến thể mới dài bao nhiêu để nhảy qua nó mà không hiểu cấu trúc bên trong.

Ví dụ format có type và length:

```text
| kind:uint16 | payloadLength:uint32 | payload:bytes |
```

Khi `kind=700` chưa biết, reader vẫn có thể:

1. Đọc `kind`.
2. Đọc `payloadLength`.
3. Kiểm tra `payloadLength <= MAX_PAYLOAD`.
4. Kiểm tra còn đủ bytes.
5. Copy payload vào một opaque value hoặc giữ view theo ownership contract.
6. Không cố đọc field bên trong.
7. Tiếp tục parse frame tiếp theo.

Nếu format chỉ có chuỗi field **không có tag/length hoặc dấu kết thúc xác định**, consumer cũ có thể không biết điểm kết thúc của variant mới. Khi đó việc “skip unknown” có thể **không khả thi**.

### 8.1. Envelope và payload là hai hợp đồng

Thiết kế:

```text
Envelope version = 1
  eventId
  typeCode
  payloadLength
  payloadBytes
```

Producer mới có thể phát `typeCode=700`, trong khi **envelope format vẫn là v1**. Reader cũ đọc được envelope rồi giữ unknown.

Nhưng nếu producer đổi cách encode header, endian hoặc kích thước trường trong **envelope version 2**, reader chỉ hiểu v1 không thể tin rằng nó có thể xác định ranh giới payload. Nên **reject unsupported envelope version** hoặc lưu **toàn raw frame** qua một đường cách ly đã giới hạn, không cố parse bằng layout cũ.

## 9. Quy tắc an toàn trước khi lưu opaque

Một payload unknown vẫn là **bytes chưa đáng tin**. Cần giới hạn ngay:

- `maxFrameBytes`.
- `maxUnknownPayloadBytes`.
- `maxUnknownRecordsPerBatch`.
- `maxUnknownBytesInQueue`.
- `maxOpaqueStorageBytesPerTenant`.
- `maxRetentionAge`.
- `maxParseTime` và read deadline.
- Một policy nhận diện nguồn/tenant được phép dùng loại event mới.

Không nên:

```java
int length = input.getInt();
byte[] opaque = new byte[length];
```

khi chưa kiểm tra `length` và số bytes còn lại.

### 9.1. Unknown không phải nơi chứa payload không giới hạn

Nếu chỉ một loại event cũ đã biết giới hạn 64 bytes, nhưng unknown được phép bất kỳ 2 GiB, attacker có thể dùng nhánh forward-compatibility để vượt giới hạn thông thường.

Giới hạn unknown phải **hữu hạn và có chủ đích**. Nếu cần xử lý payload lớn, dùng cơ chế streaming/blob storage riêng với quota, thay vì tự tạo array theo header.

### 9.2. Tách validation cấu trúc khỏi validation ngữ nghĩa

Với một unknown variant, reader cũ **không biết cách validate các field nội bộ**. Nhưng nó vẫn phải kiểm tra:

- Framing/magic/version.
- Length bounds.
- Identifier envelope.
- Source authentication nếu áp dụng.
- Quota và lifetime.
- Type code không thuộc vùng reserved bất hợp lệ.

Đối với payload opaque, không được tuyên bố “đã xác thực đầy đủ về nghiệp vụ”.

## 10. Dùng Java 17 biểu diễn Known và Unknown

Java 17 hỗ trợ `sealed interface`, `record`, `instanceof` pattern matching và `ByteBuffer` ổn định.

Một mô hình:

```java
sealed interface Body
        permits CountAdded, TitleChanged, OpaqueVariant {
}

record CountAdded(int delta) implements Body {}

record TitleChanged(String title) implements Body {}

final class OpaqueVariant implements Body {
    private final int typeCode;
    private final byte[] payload;

    // Constructor cần validate và clone payload.
}
```

**Lý do không dùng `record Unknown(byte[] payload)`:** record có component `byte[]` không tự trở thành **deeply immutable**. Mảng có thể bị caller sửa sau khi constructor chạy, hoặc caller có thể sửa qua accessor tự sinh.

Một opaque value muốn ổn định qua retry, forwarding hoặc hash cần **defensive copying**, hoặc một representation bất biến/ownership protocol tương đương.

### 10.1. Bất biến của `OpaqueVariant`

Ta muốn:

```text
3 <= typeCode <= 65535
0 <= payload.length <= MAX_PAYLOAD_BYTES
payload thuộc quyền sở hữu của OpaqueVariant
caller không được sửa backing array nội bộ
```

Giới hạn typeCode trong ví dụ dành:

```text
type 0: reserved
type 1: CountAdded
type 2: TitleChanged
type 3..65535: future/unknown
```

Một phiên bản mới có thể gán ý nghĩa cho `700`. Reader cũ **không biết** nó là gì, nhưng biết cách đóng gói lại.

### 10.2. Tránh che một known type bị hỏng

Nếu `typeCode=1` nghĩa là payload `int32 delta > 0`, mà frame chỉ có 3 bytes payload, decoder phải báo lỗi.

**Không được** nói “giải mã `CountAdded` thất bại nên thử `OpaqueVariant`”. Cách ấy biến dữ liệu bất hợp lệ của **loại đã hiểu** thành một unknown được chấp nhận và có thể che dấu payload bị sửa hoặc bug từ producer.

## 11. Java 17 hoàn chỉnh: binary envelope có biến thể opaque

Ta dùng một giao thức minh họa **DVP1** (*Data Variant Protocol v1*):

```text
Header, BIG_ENDIAN, tổng 19 bytes:
  magic           int32    4 bytes  "DVP1"
  envelopeVersion uint8    1 byte   phải bằng 1
  eventId         int64    8 bytes  > 0
  typeCode        uint16   2 bytes  1..65535
  payloadLength   int32    4 bytes  0..256

Payload:
  typeCode = 1:
      delta       int32, phải > 0

  typeCode = 2:
      title       UTF-8, 1..64 bytes, strict decode

  typeCode = 3..65535:
      opaque bytes, không diễn giải

MAX_PAYLOAD_BYTES = 256
MAX_FRAME_BYTES = 19 + 256
```

Protocol này cho **đúng một event trên một frame**, không có compression, checksum hoặc signature. Header v1 có kích thước cố định và mỗi payload dài tối đa 256 bytes. Những con số là quyết định của ví dụ, không phải thông số chuẩn của DOP.

### 11.1. Chương trình mẫu

Lưu thành **`UnknownVariantDemo.java`**, biên dịch bằng JDK 17 trở lên:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Objects;

public final class UnknownVariantDemo {
    private UnknownVariantDemo() {}

    private static final int MAGIC = 0x44565031; // DVP1
    private static final int ENVELOPE_VERSION = 1;
    private static final int TYPE_COUNT_ADDED = 1;
    private static final int TYPE_TITLE_CHANGED = 2;

    private static final int HEADER_BYTES =
            Integer.BYTES + Byte.BYTES + Long.BYTES
                    + Short.BYTES + Integer.BYTES; // 19

    private static final int MAX_PAYLOAD_BYTES = 256;
    private static final int MAX_TITLE_BYTES = 64;
    private static final int MAX_FRAME_BYTES =
            HEADER_BYTES + MAX_PAYLOAD_BYTES;

    private static final ByteOrder ORDER =
            ByteOrder.BIG_ENDIAN;

    public sealed interface Body
            permits CountAdded, TitleChanged, OpaqueVariant {
    }

    public record CountAdded(int delta) implements Body {
        public CountAdded {
            if (delta <= 0) {
                throw new IllegalArgumentException(
                        "delta phải dương"
                );
            }
        }
    }

    public record TitleChanged(String title) implements Body {
        public TitleChanged {
            if (title == null || title.isBlank()) {
                throw new IllegalArgumentException(
                        "title không được rỗng"
                );
            }
            if (title.codePoints()
                    .anyMatch(Character::isISOControl)) {
                throw new IllegalArgumentException(
                        "title chứa control character"
                );
            }

            int byteCount = encodeUtf8(title).length;
            if (byteCount < 1
                    || byteCount > MAX_TITLE_BYTES) {
                throw new IllegalArgumentException(
                        "title quá dài theo UTF-8 bytes"
                );
            }
        }
    }

    public static final class OpaqueVariant implements Body {
        private final int typeCode;
        private final byte[] payload;

        public OpaqueVariant(
                int typeCode, byte[] payload
        ) {
            if (typeCode <= TYPE_TITLE_CHANGED
                    || typeCode > 0xFFFF) {
                throw new IllegalArgumentException(
                        "Unknown typeCode không hợp lệ"
                );
            }
            Objects.requireNonNull(payload, "payload");

            if (payload.length > MAX_PAYLOAD_BYTES) {
                throw new IllegalArgumentException(
                        "Opaque payload quá lớn"
                );
            }

            this.typeCode = typeCode;
            this.payload = payload.clone();
        }

        public int typeCode() {
            return typeCode;
        }

        public int byteCount() {
            return payload.length;
        }

        // Không cho caller nắm quyền ghi array nội bộ.
        public byte[] payloadBytes() {
            return payload.clone();
        }

        @Override
        public String toString() {
            // Không dump raw bytes tùy ý vào log.
            return "OpaqueVariant[typeCode=" + typeCode
                    + ", bytes=" + payload.length + "]";
        }
    }

    public record Event(
            long eventId, Body body
    ) {
        public Event {
            if (eventId <= 0) {
                throw new IllegalArgumentException(
                        "eventId phải dương"
                );
            }
            Objects.requireNonNull(body, "body");
        }
    }

    private record EncodedBody(
            int typeCode, byte[] payload
    ) {}

    public enum Handling {
        PROCESS_KNOWN,
        STORE_OR_FORWARD_ONLY
    }

    public static Handling classify(Event event) {
        Objects.requireNonNull(event, "event");

        return event.body() instanceof OpaqueVariant
                ? Handling.STORE_OR_FORWARD_ONLY
                : Handling.PROCESS_KNOWN;
    }

    private static byte[] encodeUtf8(String value) {
        try {
            ByteBuffer encoded = StandardCharsets.UTF_8
                    .newEncoder()
                    .onMalformedInput(
                            CodingErrorAction.REPORT
                    )
                    .onUnmappableCharacter(
                            CodingErrorAction.REPORT
                    )
                    .encode(CharBuffer.wrap(value));

            byte[] data = new byte[encoded.remaining()];
            encoded.get(data);
            return data;
        } catch (CharacterCodingException e) {
            throw new IllegalArgumentException(
                    "Chuỗi Unicode không hợp lệ", e
            );
        }
    }

    private static String decodeUtf8(byte[] bytes) {
        try {
            return StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(
                            CodingErrorAction.REPORT
                    )
                    .onUnmappableCharacter(
                            CodingErrorAction.REPORT
                    )
                    .decode(ByteBuffer.wrap(bytes))
                    .toString();
        } catch (CharacterCodingException e) {
            throw new IllegalArgumentException(
                    "Payload UTF-8 không hợp lệ", e
            );
        }
    }

    private static EncodedBody encodeBody(Body body) {
        if (body instanceof CountAdded added) {
            byte[] bytes = ByteBuffer
                    .allocate(Integer.BYTES)
                    .order(ORDER)
                    .putInt(added.delta())
                    .array();

            return new EncodedBody(
                    TYPE_COUNT_ADDED, bytes
            );
        }

        if (body instanceof TitleChanged renamed) {
            return new EncodedBody(
                    TYPE_TITLE_CHANGED,
                    encodeUtf8(renamed.title())
            );
        }

        if (body instanceof OpaqueVariant unknown) {
            return new EncodedBody(
                    unknown.typeCode(),
                    unknown.payloadBytes()
            );
        }

        throw new IllegalArgumentException(
                "Body không được hỗ trợ"
        );
    }

    public static byte[] encode(Event event) {
        Objects.requireNonNull(event, "event");

        EncodedBody part = encodeBody(event.body());
        byte[] payload = part.payload();

        if (payload.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException(
                    "Payload vượt giới hạn"
            );
        }

        int length = Math.addExact(
                HEADER_BYTES, payload.length
        );

        ByteBuffer output = ByteBuffer
                .allocate(length)
                .order(ORDER);

        output.putInt(MAGIC);
        output.put((byte) ENVELOPE_VERSION);
        output.putLong(event.eventId());
        output.putShort((short) part.typeCode());
        output.putInt(payload.length);
        output.put(payload);

        return output.array();
    }

    public static Event decode(byte[] frame) {
        Objects.requireNonNull(frame, "frame");

        if (frame.length < HEADER_BYTES
                || frame.length > MAX_FRAME_BYTES) {
            throw new IllegalArgumentException(
                    "Frame size không hợp lệ"
            );
        }

        ByteBuffer input = ByteBuffer
                .wrap(frame)
                .order(ORDER);

        int magic = input.getInt();
        int version = Byte.toUnsignedInt(input.get());
        long eventId = input.getLong();
        int typeCode =
                Short.toUnsignedInt(input.getShort());
        int payloadLength = input.getInt();

        if (magic != MAGIC
                || version != ENVELOPE_VERSION) {
            throw new IllegalArgumentException(
                    "Envelope không được hỗ trợ"
            );
        }

        if (eventId <= 0 || typeCode == 0
                || payloadLength < 0
                || payloadLength > MAX_PAYLOAD_BYTES
                || input.remaining() != payloadLength) {
            throw new IllegalArgumentException(
                    "Header hoặc payload length sai"
            );
        }

        byte[] bodyBytes = new byte[payloadLength];
        input.get(bodyBytes);

        Body body;

        if (typeCode == TYPE_COUNT_ADDED) {
            if (bodyBytes.length != Integer.BYTES) {
                throw new IllegalArgumentException(
                        "CountAdded phải có 4 bytes"
                );
            }

            int delta = ByteBuffer
                    .wrap(bodyBytes)
                    .order(ORDER)
                    .getInt();

            body = new CountAdded(delta);
        } else if (typeCode == TYPE_TITLE_CHANGED) {
            if (bodyBytes.length < 1
                    || bodyBytes.length > MAX_TITLE_BYTES) {
                throw new IllegalArgumentException(
                        "TitleChanged length sai"
                );
            }

            body = new TitleChanged(
                    decodeUtf8(bodyBytes)
            );
        } else {
            // Unknown: giữ bytes, không đoán ý nghĩa.
            body = new OpaqueVariant(
                    typeCode, bodyBytes
            );
        }

        return new Event(eventId, body);
    }

    private static void expectRejected(Runnable action) {
        boolean rejected = false;

        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }

        if (!rejected) {
            throw new AssertionError(
                    "Dữ liệu sai phải bị từ chối"
            );
        }
    }

    public static void main(String[] args) {
        Event known = new Event(
                101L, new CountAdded(5)
        );

        Event knownAfter = decode(encode(known));
        if (!known.equals(knownAfter)) {
            throw new AssertionError(
                    "Known variant round-trip sai"
            );
        }

        Event renamed = new Event(
                102L, new TitleChanged("Học dữ liệu")
        );
        if (!renamed.equals(decode(encode(renamed)))) {
            throw new AssertionError(
                    "TitleChanged round-trip sai"
            );
        }

        // Payload của loại tương lai hoàn toàn opaque.
        // C3 28 là chuỗi UTF-8 sai; opaque không được
        // ép parse nó thành text.
        byte[] futureBytes = {
                0x00, 0x20, (byte) 0xC3,
                0x28, 0x00, (byte) 0xFF
        };

        OpaqueVariant future =
                new OpaqueVariant(700, futureBytes);

        // Thay đổi array nguồn không được ảnh hưởng
        // dữ liệu bên trong OpaqueVariant.
        futureBytes[0] = 99;

        byte[] wire = encode(new Event(202L, future));
        Event received = decode(wire);

        if (!(received.body()
                instanceof OpaqueVariant unknown)) {
            throw new AssertionError(
                    "Type mới phải được giữ là Unknown"
            );
        }

        if (unknown.typeCode() != 700
                || unknown.byteCount() != 6
                || unknown.payloadBytes()[0] != 0) {
            throw new AssertionError(
                    "Payload opaque không được giữ đúng"
            );
        }

        // Accessor trả defensive copy.
        byte[] leakedCopy = unknown.payloadBytes();
        leakedCopy[0] = 42;

        if (unknown.payloadBytes()[0] != 0) {
            throw new AssertionError(
                    "Caller đã sửa backing array nội bộ"
            );
        }

        if (classify(received)
                != Handling.STORE_OR_FORWARD_ONLY) {
            throw new AssertionError(
                    "Không được thực thi variant unknown"
            );
        }

        // Với cùng envelope format DVP1 và không có
        // metadata biến đổi, round-trip giữ toàn frame.
        byte[] forwarded = encode(received);

        if (!Arrays.equals(wire, forwarded)) {
            throw new AssertionError(
                    "Unknown payload bị mất khi forward"
            );
        }

        // Header length bắt đầu tại offset 15.
        byte[] invalidLength = wire.clone();
        ByteBuffer.wrap(invalidLength)
                .order(ORDER)
                .putInt(15, MAX_PAYLOAD_BYTES + 1);

        expectRejected(() -> decode(invalidLength));

        // Biến type 700 thành type 1 nhưng payload
        // có 6 bytes, không phải 4: phải reject,
        // KHÔNG fallback thành Unknown.
        byte[] invalidKnown = wire.clone();
        ByteBuffer.wrap(invalidKnown)
                .order(ORDER)
                .putShort(13, (short) TYPE_COUNT_ADDED);

        expectRejected(() -> decode(invalidKnown));

        // Envelope version 2 không được tự đoán.
        byte[] invalidVersion = wire.clone();
        invalidVersion[4] = 2;
        expectRejected(() -> decode(invalidVersion));

        // Frame bị cắt.
        byte[] truncated =
                Arrays.copyOf(wire, wire.length - 1);
        expectRejected(() -> decode(truncated));

        // Type code 0 là reserved.
        byte[] reserved = wire.clone();
        ByteBuffer.wrap(reserved)
                .order(ORDER)
                .putShort(13, (short) 0);

        expectRejected(() -> decode(reserved));

        // Known text phải dùng UTF-8 strict.
        byte[] invalidText =
                encode(new Event(
                        303L, new TitleChanged("OK")
                ));

        invalidText[HEADER_BYTES] = (byte) 0xC3;
        invalidText[HEADER_BYTES + 1] = (byte) 0x28;
        expectRejected(() -> decode(invalidText));

        System.out.println(
                "Known round-trips: passed"
        );
        System.out.println(
                "Unknown type: " + unknown.typeCode()
        );
        System.out.println(
                "Opaque bytes: " + unknown.byteCount()
        );
        System.out.println(
                "Byte-exact same-protocol forward: passed"
        );
        System.out.println(
                "Invalid frames rejected: passed"
        );
    }
}
```

### 11.2. Cách chạy

```bash
javac UnknownVariantDemo.java
java UnknownVariantDemo
```

Đầu ra dự kiến:

```text
Known round-trips: passed
Unknown type: 700
Opaque bytes: 6
Byte-exact same-protocol forward: passed
Invalid frames rejected: passed
```

Không dùng `System.out.println(rawPayload)` để in tùy ý dữ liệu từ bên ngoài. Ví dụ chỉ in mã loại và số byte đã qua giới hạn.

### 11.3. Điều chương trình **chứng minh ở mức logic**

- Hai loại đã biết được giải mã thành value object với validation.
- `typeCode=700` được giữ dưới dạng opaque, không bị ép thành một loại cũ.
- Bytes opaque có thể chứa giá trị **không phải UTF-8**, vì parser cũ không biết nội dung.
- `encode(decode(wire))` giữ nguyên frame cho unknown trong **format DVP1 cụ thể**.
- Payload bất biến theo contract nhờ clone khi nhận và khi trả.
- Header sai, known type hỏng, version không hỗ trợ và text sai bị từ chối.
- Phân loại `STORE_OR_FORWARD_ONLY` ngăn caller diễn giải unknown thành hành động nghiệp vụ.

### 11.4. Giới hạn phải công bố

Ví dụ **không phải một event store production**:

- `Event` chưa có tenant ID hoặc source authentication.
- Chưa có signature/MAC/checksum.
- Chưa định nghĩa retention và quota lưu trữ.
- Chưa có durable persistence, transaction hay retry.
- Chưa có semantic migration của type mới.
- Chưa có batching hoặc I/O bất đồng bộ.
- Chưa có replay/idempotency xuyên restart.
- Chưa xử lý version của **payload riêng từng type** ngoài typeCode/envelopeVersion.

Đây là ví dụ về **bảo toàn opaque payload ở ranh giới dữ liệu**, không hứa tự động tương thích mọi giao thức trong tương lai.

## 12. Vì sao ví dụ có thể round-trip byte-exact?

Đối với format DVP1:

```text
MAGIC cố định
VERSION cố định
eventId giữ nguyên
typeCode giữ nguyên
payloadLength suy lại từ cùng byte array
payload bytes giữ nguyên
```

Với **cùng trình tự field, endian và không có padding/canonicalization**, encode lại tạo cùng dãy bytes.

Nhưng một giao thức khác có thể có:

- Header timestamp mới trong mỗi lần encode.
- Padding tùy writer.
- Checksums hoặc signatures tính lại.
- Field order không cố định.
- Nén thay đổi theo mức nén.
- Metadata tracing do relay bổ sung.
- Noncanonical integer encoding có nhiều biểu diễn cho cùng giá trị.

Khi ấy, **giữ raw payload** không đủ để bảo đảm **raw envelope giống từng byte**. Nếu yêu cầu byte-exact toàn message (ví dụ kiểm tra chữ ký trên raw bytes), phải giữ **chính full frame original**, hoặc dùng canonicalization/re-signing được protocol công nhận.

### 12.1. Semantic preservation vs bytewise preservation

| Mục tiêu | Lưu gì? | Có thể thay đổi gì? |
| --- | --- | --- |
| Hiểu đúng known event | Parsed value | Thứ tự field/format khi encode |
| Giữ extension fields | Value + extension map | Whitespace, số, field ordering |
| Giữ unknown variant payload | Type code + raw payload | Header/metadata ngoài payload |
| Giữ full raw message | Toàn bộ bytes gốc | Không, nếu cần byte-identical |
| Reprocess sau upgrade | Raw payload + provenance + schema version | Cần migration và quyền trước commit |

Tuyên bố về khả năng forward cần nêu **chính xác mức nào**.

## 13. Không được chuyển malformed known thành unknown

Ví dụ:

```text
typeCode = 1  (CountAdded)
payload = 3 bytes
```

Mã loại **đã được biết**, nhưng payload thiếu một byte so với `int32`. Nếu parser làm:

```text
try parse CountAdded
catch:
    return Unknown(type=1, rawBytes)
```

nó đã cho phép một variant sai contract đi sâu vào hệ dưới danh nghĩa unknown.

Rủi ro:

- Bỏ qua validation của một loại nhạy cảm.
- Che lỗi producer/version.
- Relay lại payload sai mà các service khác có thể xử lý khác nhau.
- Gây parser differential giữa các hệ.
- Khi nâng cấp, code tái xử lý nhầm dữ liệu hỏng thành event hợp lệ.

**Quy tắc:** branch theo `typeCode` trước; known type phải validate theo schema; chỉ code **chưa được registry nhận diện** mới đi vào `Unknown`.

### 13.1. Mã loại trùng hoặc định nghĩa lại

Nếu version mới thay nghĩa `typeCode=1` từ `CountAdded(delta)` sang `RevokeAccess(reason)`, reader cũ sẽ diễn giải sai nghiêm trọng.

Không tái sử dụng type code cho một ngữ nghĩa không tương thích trong cùng protocol/version compatibility domain. Nên có **registry và quy tắc cấp mã**, kể cả khi chỉ là tài liệu nội bộ.

## 14. Unknown enum không giống unknown variant

Một enum bên trong loại đã biết:

```json
{
  "kind": "SetVisibility",
  "payload": {
    "mode": "FOLLOWERS_ONLY"
  }
}
```

Consumer cũ biết `SetVisibility` nhưng chưa biết `FOLLOWERS_ONLY`.

Có thể biểu diễn:

```text
Visibility =
    PUBLIC
  | PRIVATE
  | UnknownVisibility(rawCode)
```

Tuy nhiên, chính sách phụ thuộc field:

- **Field hiển thị không quyết định quyền:** có thể giữ unknown để render “Chế độ mới” và forward.
- **Field quyết định quyền truy cập:** nếu không hiểu mode, **không mặc định PUBLIC**; nên fail-closed, quarantine hoặc từ chối thực thi.
- **Field chỉ dùng audit:** có thể lưu raw value trong metadata có giới hạn.

### 14.1. Vì sao default enum dễ mất thông tin?

Nếu parser chuyển mọi enum chưa biết thành `OTHER`, rồi encoder viết lại `OTHER`, giá trị nguồn `FOLLOWERS_ONLY` bị mất.

Nếu cần round-trip, representation phải giữ:

```text
UnknownVisibility(rawValue = "FOLLOWERS_ONLY")
```

chứ không chỉ ghi `OTHER`.

### 14.2. Không dùng chuỗi tùy ý làm giá trị trusted

Một raw enum token có thể rất dài hoặc chứa ký tự không phù hợp. Dù không hiểu nghĩa, parser vẫn phải giới hạn byte length, character set và nguồn, đồng thời tránh dùng raw token làm SQL, path hoặc tên file mà không escape/validate.

## 15. Unknown fields trong một known variant

Giả sử consumer biết:

```json
{
  "kind": "CountAdded",
  "payload": {
    "delta": 3,
    "source": "mobile"
  }
}
```

`source` được thêm sau khi consumer được phát hành.

Có những chính sách:

**Drop unknown fields:**

```text
decode -> CountAdded(delta=3)
encode -> {"delta":3}
```

Đơn giản nhưng mất thông tin.

**Preserve extension fields:**

```text
CountAdded(
  delta=3,
  unknownFields={"source":"mobile"}
)
```

Cho phép relay nâng cấp một phần mà không làm mất dữ liệu.

**Reject unknown fields:**

Phù hợp khi contract strict hoặc dữ liệu nhạy cảm, nhưng giảm forward compatibility.

### 15.1. Extension map phải được ràng buộc

Một `Map<String,Object>` giữ field không biết vẫn cần:

- Max entries.
- Max nested depth.
- Max total bytes.
- Duplicate key policy.
- Key normalization policy.
- Kiểu giá trị được phép.
- Không chứa các field core có tên trùng qua alias/case.
- Chính sách ghi đè khi người gửi đưa cả field mới và field cũ.

Đừng cho phép extension map chiếm mọi bộ nhớ chỉ vì muốn tương thích.

### 15.2. Field-level preservation không đồng nghĩa byte-exact

Nếu JSON parser chuyển:

```json
{"amount": 1e3}
```

thành number rồi serialize lại thành:

```json
{"amount": 1000}
```

giá trị có thể tương đương trong miền đó nhưng bytes khác. Tương tự field ordering, whitespace, cách escape Unicode và duplicate fields có thể thay đổi.

Nếu cần **chữ ký trên raw JSON**, phải có canonicalization được định nghĩa chung hoặc giữ raw original, không kỳ vọng object tree tự tái tạo byte-identical.

## 16. JSON envelope và unknown discriminator

Một thiết kế JSON thường dùng:

```json
{
  "schemaVersion": 1,
  "eventId": 202,
  "kind": "CertificateRevoked",
  "payload": {
    "certificateId": 556,
    "reason": "EXPIRED"
  }
}
```

Reader cũ có thể:

1. Parse envelope với byte/depth/field limits.
2. Validate `schemaVersion=1` nếu đây là version envelope được hỗ trợ.
3. Validate `eventId`.
4. Đọc `kind` như chuỗi có giới hạn.
5. So `kind` với registry loại đã hiểu.
6. Nếu unknown, giữ `kind` + `payload` dưới dạng raw bytes hoặc JSON tree có giới hạn.
7. Không thực thi unknown.
8. Forward hoặc archive theo policy.

### 16.1. Hình dạng dữ liệu gợi ý

```text
DecodedEnvelope {
    eventId: long
    schemaVersion: int
    body:
      KnownCountAdded(delta)
      | KnownTitleChanged(title)
      | UnknownJsonVariant(kind, rawPayload)
}
```

Nếu cần giữ đúng **raw bytes của `payload`**, một streaming JSON parser phải cung cấp slice/offset phù hợp hoặc một tầng capture nguyên input; không phải thư viện nào cũng expose đúng phạm vi bytes sau khi parse.

Giữ toàn JSON request cũng có thể đơn giản hơn khi buộc phải bảo toàn chữ ký trên raw message, nhưng tốn storage và yêu cầu giới hạn/mã hóa phù hợp.

### 16.2. Không chỉ nhìn discriminator rồi bỏ validate

Một message có `kind="CertificateRevoked"` nhưng `eventId=-1`, `schemaVersion=999`, payload 1 GiB hoặc duplicate JSON keys phải **bị kiểm tra tại envelope boundary** trước khi lưu opaque.

Unknown variant không phải cánh cửa bỏ qua framing/security.

## 17. Protobuf và binary unknown fields

Nhiều binary serialization format dùng **field tags** hoặc **type-length-value (TLV)**, giúp parser biết một field chưa biết dài bao nhiêu và có thể skip hoặc giữ bytes.

Ví dụ khái niệm:

```text
fieldTag | wireType | value bytes
```

Nếu consumer không nhận ra fieldTag nhưng hiểu wireType, nó có thể:

- Skip field theo đúng wire length.
- Preserve unknown field theo cơ chế thư viện.
- Serialize lại cùng dữ liệu theo policy của format/library.

### 17.1. Không nhầm unknown fields với unknown union case

Trong Protobuf, khả năng giữ unknown fields và cách biểu diễn một case của `oneof` khi field tag chưa được định nghĩa có những chi tiết phụ thuộc runtime/API. Không nên giả định một `oneof` không có case đã biết có nghĩa **không hề có field mới ở wire**.

Một consumer cũ có thể giữ unknown bytes nhưng **không biết đó có phải một case mới của `oneof`** hay chỉ là unknown field. Do đó một dispatcher cần hiểu contract cụ thể thay vì suy từ `oneofCase == NOT_SET` rằng sender cố tình không cung cấp variant.

### 17.2. Không phải mọi parse/transform đều giữ unknown

Unknown fields có thể bị mất khi:

- Chuyển message sang một DTO không chứa extension fields.
- Serialize qua JSON adapter không giữ unknown tương đương.
- Gọi những API xóa unknown fields.
- Map qua một phiên bản schema khác làm rơi field.
- Chuyển từ binary sang map rồi dựng message mới.
- Dùng runtime/library có chính sách khác.

**Phải test round-trip qua đúng các bước pipeline**, không chỉ test `parseFrom` rồi `toByteArray` tại cùng một điểm.

### 17.3. Giá trị của schema registry

Dùng ID schema/type code có quản lý giúp:

- Giảm rủi ro reuse mã cũ với nghĩa mới.
- Biết consumer nào hiểu biến thể nào.
- Kiểm tra backward/forward compatibility.
- Gắn phiên bản chính xác khi replay.
- Điều phối triển khai producer/consumer.

Registry không thay thế khả năng xử lý input hỏng hoặc authorization; nó chỉ cung cấp **thông tin hợp đồng**.

## 18. Avro/JSON Schema và union tiến hóa

Một schema có union:

```text
Event = ProgressAdded | TitleChanged
```

Khi writer thêm `CertificateRevoked`, reader cũ có thể không có branch tương ứng.

Khả năng resolve phụ thuộc:

- Format encode union branch như thế nào.
- Reader schema có fallback/default theo contract hay không.
- Có thể nhận diện và skip bytes của branch mới không.
- Thư viện hỗ trợ unknown-value preservation hay không.
- Việc chuyển qua một representation trung gian có làm mất tag không.

Không nên tuyên bố **mọi union của mọi format tự hỗ trợ unknown variant**. Phải kiểm tra tài liệu theo **phiên bản thư viện/format đang dùng** và thử với writer mới–reader cũ thực tế.

Một envelope có payload opaque **tách khỏi union nghiệp vụ** có thể giúp compatibility hơn, nhưng thêm chi phí metadata, validation và governance.

## 19. Unsupported envelope version là trường hợp đặc biệt

Dữ liệu:

```text
version = 2
header bytes thay đổi
```

Nếu reader chỉ hiểu v1, nó không biết `payloadLength` nằm ở đâu hoặc có ý nghĩa gì. Nhảy theo offset v1 có thể đọc một con số sai và yêu cầu allocation lớn.

Vì vậy:

- Nếu magic/version được đặt ở vị trí ổn định theo một **outer framing contract**, có thể nhận diện version chưa hỗ trợ rồi reject/route.
- Nếu chưa biết boundary của toàn message, không cố parse phần còn lại như v1.
- Nếu cần archive raw frame, phải giới hạn bytes bằng lớp framing bên ngoài đáng tin (ví dụ transport quota) trước khi giữ.
- Không đổi `version=2` thành `version=1` rồi parse thử nếu chưa có migration xác định.

**Tương thích giữa những variant mới bên trong cùng envelope khác hoàn toàn với tương thích giữa hai wire framing versions.**

## 20. Bảo toàn opaque qua nhiều bước pipeline

Một message có thể đi qua:

```text
Producer v3
    |
    v
Gateway v1
    |
    v
Queue
    |
    v
Archive
    |
    v
Replay consumer v4
```

Để giữ unknown:

1. Gateway biết ranh giới frame, kiểm tra quota và source.
2. Gateway lưu `eventId`, `typeCode`, `envelopeVersion`, raw payload theo ownership rõ.
3. Queue không deserialize rồi dựng lại theo DTO chỉ chứa known fields.
4. Archive giữ metadata cần giải thích payload về sau.
5. Replay consumer mới biết type code và schema version tương ứng.
6. Trước khi thực thi, consumer kiểm tra quyền, idempotency, thời hạn và policy replay.

### 20.1. Những metadata quan trọng

Một opaque record có thể cần:

```text
tenantId
sourceSystem
eventId
typeCode / discriminator
envelopeVersion
payloadSchemaId (nếu có)
rawPayloadBytes
receivedAt
sourceAuthenticationMetadata
contentHash (nếu cần integrity/dedup)
retentionClass
processingState
```

Không phải mọi ứng dụng cần đủ tất cả. Nhưng chỉ giữ raw bytes **không kèm schema ID hoặc nguồn** có thể khiến không ai giải mã được sau nhiều năm.

### 20.2. Tách identity khỏi raw payload

`eventId` xác định **hành động logic**; payload hash xác định **nội dung byte**. Hai khái niệm khác nhau.

Nếu cùng `eventId` đến với payload khác, có thể là:

- Producer bug.
- Reuse ID.
- Canonicalization khác.
- Thực sự bị sửa dữ liệu.
- Một bản schema migration làm bytes thay nhưng logic tương đương theo contract.

Cần chính sách cụ thể thay vì tự coi mọi trường hợp là duplicate hợp lệ.

## 21. Reprocess sau khi service được nâng cấp

Giả sử gateway v1 lưu:

```text
typeCode=700
rawPayload=[...]
processingState=UNKNOWN_STORED
```

Sau này service v4 hiểu type 700.

Có thể có hai mục tiêu:

**Chỉ giải thích để hiển thị/audit:**

```text
opaque -> parse v4 -> display / analytical view
```

**Thực thi tác động nghiệp vụ đã từng bỏ qua:**

```text
opaque -> parse v4 -> authorization/replay policy
      -> idempotency -> transaction -> commit
```

Mục tiêu thứ hai **không được tự động thực hiện** chỉ vì code mới nhận diện được type.

### 21.1. Vì sao tự động replay nguy hiểm?

Một unknown cũ có thể:

- Đã hết hiệu lực.
- Đến từ tenant không còn quyền.
- Đã được xử lý bởi service khác.
- Có tác động không phù hợp với trạng thái hiện tại.
- Phụ thuộc các sự kiện trước/sau theo sequence.
- Yêu cầu migration version không còn có sẵn.
- Mang chỉ thị từng được phép giữ để audit nhưng không được phép thực thi.

Cần policy:

```text
replayAllowed
sourceAuthorized
businessTimeWindowValid
notAlreadyApplied
sequenceDependenciesSatisfied
schemaMigrationValidated
```

Tất cả phải được kiểm tra trước commit, với transaction/dedup thích hợp.

### 21.2. Unknown và event-sourcing

Nếu một event log có loại sự kiện chưa biết ảnh hưởng đến aggregate state, **bỏ qua nó khi rebuild state** có thể cho snapshot sai, ngay cả khi parser không crash.

Vì vậy, một event-sourced aggregate thường cần:

- Dừng rebuild khi gặp sự kiện ảnh hưởng state mà code chưa hiểu.
- Hoặc định nghĩa rõ các loại event không liên quan tới aggregate đó.
- Hoặc có upcaster/migrator chính thức để đưa event cũ/mới về representation đã hiểu.

**Không nên coi “skip an toàn ở mức byte” là “skip an toàn ở mức nghiệp vụ”.**

## 22. Bảo mật: unknown cần default-deny ở đường thực thi

Mọi trường unknown có thể chứa hành động hoặc dữ liệu nhạy cảm mà consumer cũ không nhận thức được.

Các điểm cần cảnh giác:

- Một enum quyền mới bị default thành `PUBLIC`.
- Unknown field bị bỏ trước khi kiểm tra chữ ký nhưng được thêm lại sau.
- Một gateway cũ cho phép message loại mới đi tới executor không đủ kiểm tra.
- Một type code mới được dùng lại từ code cũ có semantics khác.
- Một variant unknown chứa URL/path được thực thi bởi một processor khác.
- Một blob unknown được lưu không có quota, gây DoS.
- Raw payload chứa PII nhưng archive giữ lâu hơn policy dữ liệu thông thường.

### 22.1. Bảo toàn dữ liệu không đồng nghĩa cho phép hành động

Một kiến trúc hợp lý:

```text
Untrusted wire bytes
        |
        v
Framing + source validation + quotas
        |
        v
DecodedEnvelope
   |                 |
   v                 v
Known               Unknown
   |                 |
   v                 v
Authorization       Store/quarantine/forward
   |
   v
Business validation
   |
   v
Commit
```

**Không nối nhánh Unknown vào Commit** nếu không có một bước reinterpretation đã được kiểm soát sau nâng cấp.

### 22.2. Retention và quyền riêng tư

Một hệ “giữ unknown để khỏi mất dữ liệu” có thể vô tình giữ:

- Token.
- Thông tin định danh cá nhân.
- Trường bí mật mới mà consumer cũ chưa biết.
- Payload vi phạm retention policy.
- Dữ liệu của tenant đã yêu cầu xóa.

Retention, encryption at rest, access control, redaction và deletion phải áp dụng cho **opaque payload**, không chỉ known fields.

**Unknown không phải vùng dữ liệu nằm ngoài chính sách quản trị.**

## 23. Chữ ký, hash và canonicalization

Nếu một message có chữ ký trên **raw bytes**, việc parse rồi serialize lại có thể làm chữ ký không còn hợp lệ ngay cả khi giữ toàn giá trị logic.

Ví dụ JSON:

```json
{"a":1,"b":2}
```

và:

```json
{"b":2,"a":1}
```

có thể cho các object map tương đương theo hợp đồng, nhưng hash trên raw bytes khác.

### 23.1. Ba chiến lược

**Giữ full raw frame:** phù hợp khi cần chuyển tiếp bytes đã được ký mà không sửa.

**Canonical representation:** producer/consumer có một chuẩn canonical hóa chung trước khi ký; chỉ áp dụng khi protocol định nghĩa chính xác.

**Re-sign tại gateway:** gateway xác thực message đầu vào, chuyển đổi theo policy và ký message đầu ra bằng danh tính của nó; cần audit chain và quyền rõ.

Không nên kết hợp các chiến lược này tùy tiện. Nếu một gateway thay unknown payload nhưng vẫn đính kèm chữ ký gốc, nó có thể khiến phía nhận hiểu sai trạng thái xác thực.

### 23.2. Hash dùng để dedup hay integrity?

- Hash payload có thể hỗ trợ kiểm tra nội dung byte.
- Hash không tự chứng minh người gửi được phép.
- CRC không thay MAC/chữ ký.
- Hai payload cùng ý nghĩa nhưng khác encoding có thể có hash khác.
- Với dữ liệu bí mật, hash không đủ thay chính sách bảo vệ nội dung gốc.

Cần xác định mục tiêu và phạm vi bytes được hash.

## 24. Unknown payload và quyền sở hữu bộ nhớ

Ở chương trình Java, `OpaqueVariant` sao chép `byte[]` trong constructor và accessor.

Lý do:

```text
Parser đọc bytes vào buffer A
        |
        v
OpaqueVariant clone -> bytes B
        |
        v
Parser tái sử dụng A
        |
        v
OpaqueVariant vẫn giữ bytes B
```

Nếu chỉ lưu `ByteBuffer.slice()` trên backing memory đang được pool tái sử dụng, một phần unknown có thể thay đổi sau khi đã qua validation.

### 24.1. Copy có khi là điều kiện của correctness

Bảo toàn raw bytes thường cần một trong hai mô hình:

**Owned immutable copy:** `OpaqueVariant` tự giữ array riêng và không công bố reference mutable.

**Ownership transfer/borrow có lifetime:** caller không được sửa/recycle buffer khi opaque đang giữ view; mọi reader dùng chung protocol đồng bộ.

Với payload nhỏ (ví dụ ≤256 bytes), một bản clone đơn giản thường dễ kiểm chứng hơn thiết kế borrow/pool phức tạp.

### 24.2. Slice nhỏ giữ backing allocation lớn

Một slice 128 bytes từ direct buffer 64 MiB có thể giữ **cả parent allocation** sống lâu. Nếu archive giữ unknown trong thời gian dài, copy 128 bytes sang array độc lập có thể giảm peak memory nhiều hơn so với “zero-copy”.

**Không tối ưu số lần copy bằng cách đánh đổi ownership hoặc retention không có giới hạn.**

## 25. Unknown trong batch và partial success

Một batch có:

```text
E1: CountAdded      -> known
E2: typeCode=700    -> unknown
E3: TitleChanged    -> known
E4: typeCode=701    -> unknown
```

Các chiến lược:

**Strict all-or-nothing:** nếu executor không hiểu E2/E4, từ chối cả batch trước khi commit.

**Relay mode:** chuyển tất cả frame nguyên dạng, không cố thực thi.

**Partial acceptance có trạng thái từng item:** thực thi E1/E3 và lưu/quarantine E2/E4, trả outcome theo `eventId`.

### 25.1. Đừng chỉ báo “batch succeeded”

Response cần phân biệt:

```text
E1 -> APPLIED
E2 -> PRESERVED_UNKNOWN
E3 -> APPLIED
E4 -> QUARANTINED_UNKNOWN
```

`PRESERVED_UNKNOWN` **không có nghĩa APPLIED**. Nếu client xem nó là đã tạo tác động nghiệp vụ, hệ sẽ có sai lệch.

### 25.2. Retry và ID

Nếu mất acknowledgment sau commit E1/E3, retry cùng batch phải dùng **event ID ổn định**. Backend cần dedup receipt cùng transaction với tác động nghiệp vụ.

Đối với unknown, hệ phải định nghĩa retry là:

- Đã lưu raw payload, trả acknowledgment tương ứng.
- Hay chưa nhận để thực thi và cần retry khi consumer nâng cấp.
- Hay permanent rejection.

**Không biến unknown thành một lỗi transient để retry vô hạn** khi consumer không có khả năng hiểu type ấy.

## 26. Unknown và SoA, ECS, layout dữ liệu

Sau khi parse, một pipeline DOP có thể lưu các known records trong **Structure of Arrays (SoA)**:

```text
eventIds[]       long
typeCodes[]      int
deltas[]         int   (chỉ có nghĩa với CountAdded)
```

Nhưng unknown không có schema đủ để đặt vào các cột known.

Một mô hình tách:

```text
Known processing store:
  eventIds[]
  deltas[]

Opaque store:
  eventIds[]
  typeCodes[]
  offsets[]
  lengths[]
  rawPayloadBuffer
```

Khi lưu opaque trong một buffer chung, phải giữ bất biến:

```text
0 <= offsets[i]
0 <= lengths[i]
offsets[i] + lengths[i] <= rawPayloadBuffer.limit
```

và `eventIds[i]`, `typeCodes[i]`, `offsets[i]`, `lengths[i]` cùng thuộc **một event**. Nên dùng toán học kiểm tra overflow trước khi tính `offset + length`.

### 26.1. Không bỏ unknown chỉ vì hot loop không dùng

Hot loop chỉ xử lý `CountAdded` có thể **lọc các known records** để tăng locality/SIMD. Nhưng phần unknown cần đi qua một luồng **forward/archive/error** riêng theo hợp đồng; lọc khỏi hot loop không đồng nghĩa xóa khỏi hệ thống.

### 26.2. ECS và component chưa biết

Một ECS/network replication protocol có thể nhận:

```text
entityId=101
componentType=FuturePhysicsComponent
payload=[...]
```

Một engine cũ không biết layout hoặc semantics của component mới:

- Không được ghi bytes đó vào layout của Position hay Velocity.
- Không được coi slot/chunk offset từ mạng là định danh ổn định.
- Có thể lưu opaque component data nếu protocol/lifetime/permission cho phép.
- Cần giữ entity ID và component type ID.
- Chỉ materialize khi một phiên bản engine thực sự có schema tương ứng.
- Khi entity bị xóa, policy xử lý opaque components phải rõ.

**Tối ưu layout không cho phép đoán cấu trúc của dữ liệu chưa biết.**

## 27. Migration và upcasting phải có hợp đồng

Khi một schema thay đổi, có thể cần hàm chuyển:

```text
OldEvent -> CanonicalEvent
```

Ví dụ:

```text
v1: CountAdded(int delta)
v2: CountAdded(long delta, sourceSystem)
```

Một upcaster có thể chuyển `delta` từ `int` sang `long` và đặt `sourceSystem="legacy"` nếu đó là quy tắc có thẩm quyền.

Nhưng với một unknown variant:

```text
kind=700, bytes=[...]
```

consumer cũ **không thể tự xây upcaster đúng** nếu chưa có schema. Lúc này, mục tiêu hợp lý có thể là **giữ raw** thay vì suy diễn.

### 27.1. Sau khi có schema mới

Một chuỗi xử lý:

1. Xác định schema/typeCode/version gốc.
2. Đọc raw payload bằng decoder mới.
3. Validate schema và dữ liệu nội bộ.
4. Upcast nếu có migration chính thức.
5. Kiểm tra quyền, version, time/sequence và idempotency.
6. Chỉ commit tác động khi policy replay cho phép.
7. Giữ audit về nguồn và kết quả reprocessing.

Không được tự động “nâng cấp dữ liệu” bằng cách parse rồi ghi đè raw original mà không có khả năng rollback/audit khi migration sai.

### 27.2. Quy tắc tương thích khi thêm biến thể

Nếu một service cũ cần **thực thi toàn bộ event stream**, thêm loại sự kiện mới có tác động state thường là **breaking change về mặt ngữ nghĩa**, ngay cả khi wire framing vẫn đọc được.

Nếu consumer cũ chỉ là relay, cùng thay đổi có thể là **forward-compatible về mặt truyền tải**.

Khả năng tương thích phải được xét theo **năng lực và trách nhiệm của từng consumer**, không chỉ theo kết quả parser.

## 28. Quan sát và đo lường unknown variants

Giữ unknown nhưng không đo tỷ lệ gặp chúng có thể tạo “bãi dữ liệu” không ai xử lý.

Metrics nên có:

- Số unknown events theo `typeCode`, source và tenant (cân nhắc cardinality).
- Tổng bytes opaque được lưu.
- Tuổi dữ liệu unknown lâu nhất.
- Số records chờ schema/migration.
- Tỷ lệ malformed known vs unknown well-formed.
- Số unknown bị reject vì quota.
- Số unknown được forward/quarantine/expired.
- Số unknown đã reprocess thành công/thất bại.
- Queue depth và in-flight bytes.
- P95/P99 latency của decode/forward.

### 28.1. Không đưa type name tùy ý vào metrics label

Nếu `kind` là chuỗi do client kiểm soát:

```text
kind="random-unique-123456"
```

mỗi request có thể tạo một time series mới. Đây là rủi ro **high-cardinality metrics**.

Có thể:

- Đếm tổng unknown.
- Giới hạn top-N type codes đã xác thực.
- Ghi source/type trong structured logs có quota/redaction.
- Không dùng raw payload hay token làm label.

### 28.2. Logging cần giới hạn

Không dump unknown bytes ra console hoặc log tập trung, vì nội dung có thể chứa PII, secrets hoặc payload rất lớn.

Thông tin an toàn hơn:

```text
eventId (nếu policy cho phép)
typeCode
envelopeVersion
payloadByteCount
source/correlationId đã kiểm soát
status=QUARANTINED
```

Nếu cần forensic payload, dùng vùng lưu có quyền, thời hạn và audit truy cập thay vì log phổ thông.

## 29. Kiểm thử compatibility và round-trip

Một bộ test tốt phải vượt xa việc `decode(encode(known)) == known`.

### 29.1. Ma trận phiên bản

| Writer | Reader | Dữ liệu | Kỳ vọng |
| --- | --- | --- | --- |
| v1 | v1 | Known type | Decode đúng |
| v2 | v1 | Known type cùng semantics | Decode đúng theo v1 contract |
| v2 | v1 | Type mới, envelope v1 | Opaque preservation hoặc policy từ chối rõ |
| v1 | v2 | Old type | Decode/upcast đúng |
| v2 | v1 | Envelope v2 không hỗ trợ | Reject/quarantine raw theo outer boundary |
| v1 | v1 | Known type malformed | Reject, **không fallback unknown** |
| v2 | v1 | Unknown rất lớn | Reject trước allocation |
| v2 | v1 | Unknown có bytes không phải UTF-8 | Giữ opaque nếu payload cho phép bytes bất kỳ |

### 29.2. Property-based test

Với mọi `typeCode` chưa biết trong miền hợp lệ và payload bytes được giới hạn:

```text
encode(decode(encode(Event(id, Unknown(type, raw)))))
  == encode(Event(id, Unknown(type, raw)))
```

đối với protocol DVP1 đã định nghĩa.

Điều kiện:

- Event ID dương.
- Type code hợp lệ và chưa dành cho known.
- Payload length ≤256.
- Envelope version=1.
- Không có metadata thay đổi giữa các lần encode.

Đây là thuộc tính **bytewise round-trip trong phạm vi nhỏ**, không phải tuyên bố cho mọi protocol.

### 29.3. Mutation test và malformed input

Bắt đầu từ frame hợp lệ, thử:

- Cắt frame ở mọi offset.
- Đổi magic.
- Đổi envelope version thành 2.
- Đổi typeCode từ unknown thành known nhưng giữ payload sai.
- Đặt typeCode=0.
- Đặt payloadLength âm, cực lớn, nhỏ hơn bytes thực.
- Đổi known UTF-8 thành malformed bytes.
- Dùng unknown payload chứa NUL, FF, byte không phải UTF-8.
- Đổi `eventId` thành 0.
- Đổi bytes nguồn sau khi tạo `OpaqueVariant` để kiểm tra defensive copy.
- Sửa array do accessor trả về và kiểm tra opaque gốc không đổi.
- Chạy decode–encode nhiều lần để phát hiện dữ liệu bị rơi.
- Chuyển opaque qua queue/archive adapter để phát hiện loss.

### 29.4. Test về tác động nghiệp vụ

Cần assert:

```text
unknown variant -> không gọi business mutation
unknown variant -> có outcome theo policy
unknown variant -> không tự tăng counter tiến độ
malformed known -> reject chứ không quarantine như valid unknown
replay unknown sau upgrade -> phải đi qua authorization/idempotency
```

Đặc biệt quan trọng khi code nâng cấp registry loại mới: tránh để hành vi của dữ liệu lưu cũ **tự thay đổi không kiểm soát**.

## 30. Benchmark và đánh đổi thiết kế

Một hệ giữ raw unknown có thể dùng:

- `byte[]` clone riêng mỗi event.
- Một buffer chung chứa nhiều payload cùng offsets/lengths.
- Direct/off-heap buffer với ownership theo batch.
- Storage blob/object store kèm metadata.
- JSON tree có extension fields.
- Bản copy của toàn raw frame.

Các lựa chọn có chi phí khác nhau:

| Lựa chọn | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Clone `byte[]` nhỏ | Dễ hiểu, ownership rõ | Allocation và copy |
| Shared byte buffer + offsets | Ít header/object, locality | Lifetime, compact, TOCTOU |
| Direct buffer view | Có thể giảm copy ở I/O phù hợp | Native memory và ownership |
| Full raw frame | Giữ chữ ký/raw replay | Storage lớn hơn, indexing khó |
| Parsed JSON tree | Dễ truy cập field | Không giữ bitwise raw bytes |
| Drop unknown | Đơn giản, ít memory | Mất dữ liệu, không forward |
| Quarantine durable | Dễ điều tra và nâng cấp | Retention, quyền, vận hành |

### 30.1. Cần đo gì?

- Bytes/s encode/decode.
- Allocation bytes/event.
- CPU time cho strict parser và validation envelope.
- Chi phí clone vs borrow.
- Peak heap/native memory.
- Số event opaque tồn đọng.
- P95/P99 latency khi queue có unknown.
- Throughput forward/replay.
- Chi phí chuyển JSON tree → binary → JSON.
- Kích thước lưu trữ theo retention.
- Tính đúng khi retry/partial failure.

**Không chọn zero-copy view chỉ vì nhanh hơn trong microbenchmark** nếu nó giữ một parent buffer lớn sống lâu hoặc để producer sửa payload sau validation.

## 31. Sai lầm thường gặp

**1 — Biến unknown thành một known default.** Có thể gây tác động nghiệp vụ sai.

**2 — Đồng nhất unknown variant và malformed input.** Một bên có envelope hợp lệ, bên kia không đạt contract framing.

**3 — Fallback known payload parse error sang Unknown.** Che input hỏng hoặc bug producer.

**4 — Giữ raw payload nhưng vứt type code.** Không thể biết decoder nào cần dùng về sau.

**5 — Giữ type code nhưng không giữ schema/envelope version cần thiết.** Dễ reinterpret sai.

**6 — Tin rằng mọi wire format có thể skip unknown branch.** Cần tag/length hoặc framing tương đương.

**7 — Cho rằng giữ extension map là byte-exact.** Whitespace, number, field order và normalization có thể đổi.

**8 — Cho rằng Protobuf/Avro/JSON adapters luôn giữ unknown qua mọi conversion.** Phải test đúng runtime và pipeline.

**9 — Cho rằng unknown `oneof` nghĩa là sender không gửi variant.** Reader có thể không nhận ra field tag mới.

**10 — Cho rằng parse envelope v1 được nghĩa là parse được envelope v2.** Header có thể khác.

**11 — Tự thực thi unknown sau upgrade.** Có thể gây replay side effect không được phép.

**12 — Bỏ unknown khi rebuild event-sourced aggregate.** Có thể dựng state sai.

**13 — Đặt unknown enum bảo mật thành `PUBLIC`.** Vi phạm fail-closed.

**14 — Không có byte/queue/retention quota cho opaque.** Tạo lỗ hổng tài nguyên.

**15 — Giữ unknown payload lâu hơn chính sách PII/secrets.** Vi phạm quản trị dữ liệu.

**16 — Dump raw payload vào log.** Rủi ro lộ dữ liệu và log amplification.

**17 — Dùng raw kind string làm metrics label.** High cardinality không giới hạn.

**18 — Trả `ALREADY_APPLIED` khi chỉ lưu unknown.** Đã lưu khác đã thực thi.

**19 — Coi một raw payload hash là chứng minh quyền gửi.** Integrity và authentication khác nhau.

**20 — Serialize lại JSON rồi mong chữ ký raw bytes vẫn hợp lệ.** Cần canonicalization hoặc full raw frame.

**21 — Dùng `record Unknown(byte[])` mà không clone.** Array mutable bị sửa sau parse.

**22 — Giữ slice nhỏ trên parent buffer rất lớn.** Có thể tăng retained memory.

**23 — Gửi unknown type thẳng vào ECS component store đã biết.** Layout/semantics không tương thích.

**24 — Reuse type code cũ cho nghĩa mới.** Có thể làm reader cũ xử lý sai nhưng không báo lỗi.

**25 — Chỉ test known variants.** Không thấy data loss ở đường forwarding tương lai.

**26 — Chỉ test round-trip tại parser, không test qua queue/archive/migration.** Extension bytes có thể rơi ở adapter.

**27 — Nghĩ mọi consumer cần cùng policy unknown.** Relay khác command executor và authorization service.

**28 — Coi preservation như cơ chế bảo mật.** Giữ bytes không thay kiểm tra nguồn, quyền hoặc quota.

## 32. Bài tập thực hành

### 32.1. Bài 1 — Phân loại dữ liệu lạ

Xét các input:

```text
A. typeCode=700, frame DVP1 hợp lệ, payload 12 bytes
B. typeCode=1, payload chỉ 3 bytes
C. typeCode=2, payload chứa UTF-8 lỗi
D. typeCode=0, payload rỗng
E. envelopeVersion=2, header theo format không biết
F. typeCode=701, payloadLength=2 GiB
```

Hãy phân loại unknown hợp lệ, malformed known, unsupported frame, reserved code hoặc resource violation. Hãy nêu policy lưu/forward/execute cho từng trường hợp.

**Gợi ý:** chỉ A có thể giữ opaque theo DVP1 v1 và quota minh họa. Đừng biến B/C thành Unknown.

### 32.2. Bài 2 — Known vs Unknown trong Java

Mở rộng `UnknownVariantDemo` với loại mới:

```text
typeCode=3
CountReset(newValue: int32)
```

1. Thêm `CountReset` vào sealed interface/registry.
2. Validate `newValue >= 0`.
3. Sửa decoder/encoder.
4. Test payload type 3 hợp lệ.
5. Test payload type 3 bị cắt phải reject.
6. Test `typeCode=700` vẫn giữ opaque.
7. Giải thích vì sao code đã giữ type 3 ở phiên bản cũ cần migration/reprocessing có kiểm soát.

### 32.3. Bài 3 — Round-trip unknown

Tạo 1.000 `OpaqueVariant` với type codes từ 100 đến 1.099 và payload dài 0..256 bytes.

1. Encode, decode, encode lại.
2. So toàn bộ frame theo bytes.
3. Cho payload chứa `0x00`, `0xFF`, UTF-8 invalid.
4. Thay đổi byte array nguồn sau constructor.
5. Thay array nhận từ accessor.
6. Đảm bảo `OpaqueVariant` không thay đổi.

**Gợi ý:** dùng deterministic random seed để test có thể tái lập.

### 32.4. Bài 4 — JSON unknown variant

Một reader v1 biết `CountAdded`, `TitleChanged` nhưng nhận:

```json
{
  "schemaVersion": 1,
  "eventId": 777,
  "kind": "CertificateRevoked",
  "payload": {
    "certificateId": 10,
    "reason": "EXPIRED"
  }
}
```

1. Những field envelope nào reader v1 có thể kiểm tra?
2. Nó có được tự gọi logic hủy chứng chỉ không?
3. Nếu chỉ giữ parsed JSON tree, có chắc xuất lại cùng bytes không?
4. Nếu cần forward signed raw JSON, lưu những bytes nào?
5. Đặt giới hạn payload/nesting và retention như thế nào?

### 32.5. Bài 5 — Unknown enum về quyền

Một API nhận:

```json
{"visibility": "FOLLOWERS_ONLY"}
```

Consumer chỉ hiểu `PUBLIC` và `PRIVATE`.

1. Vì sao default `PUBLIC` nguy hiểm?
2. Có nên dùng `UNKNOWN(rawValue)` để hiển thị không?
3. Quyền truy cập thực tế nên được xử lý thế nào?
4. Khi consumer nâng cấp và hiểu `FOLLOWERS_ONLY`, dữ liệu cũ có tự cấp quyền không?
5. Cần test nào để xác minh hệ fail-closed?

### 32.6. Bài 6 — Unknown fields và mất dữ liệu khi chuyển đổi

Producer gửi:

```json
{
  "kind": "CountAdded",
  "payload": {
    "delta": 3,
    "source": "mobile",
    "traceVersion": 2
  }
}
```

Reader cũ chỉ dùng `delta`, nhưng là relay.

1. Thiết kế extension map có giới hạn.
2. Khi nào extension map được serialize lại?
3. Vì sao whitespace/field order không được bảo toàn?
4. Nếu relay chuyển sang binary rồi lại về JSON, cần kiểm tra gì?
5. Nếu `traceVersion` là trường có semantics bảo mật, có nên tự bỏ qua không?

### 32.7. Bài 7 — Event-sourced aggregate

Một log:

```text
E1: CountAdded(+3)
E2: Unknown type 700
E3: CountAdded(+2)
```

Nếu E2 có thể thay đổi cách tính tổng:

1. Có được rebuild aggregate chỉ từ E1/E3 không?
2. Nếu E2 là event không liên quan aggregate, cần contract gì để skip?
3. Nếu E2 được lưu opaque, cần metadata nào?
4. Khi code mới hiểu E2, có được tự commit side effect không?
5. Lập quy trình replay có version/idempotency.

### 32.8. Bài 8 — Quota cho opaque payload

Một gateway nhận 10.000 unknown events/giây, mỗi event 200 bytes payload, retention 7 ngày.

1. Tính tổng bytes payload một ngày.
2. Ước lượng dung lượng payload trong 7 ngày nếu không giảm/tái nén/xóa.
3. Những overhead nào còn thiếu?
4. Chọn quota per tenant và global.
5. Khi quota đầy, forward, reject, backpressure hay dead-letter theo policy nào?

**Gợi ý:** `10.000 * 200 = 2.000.000 bytes/s`; một ngày có 86.400 giây.

### 32.9. Bài 9 — Ownership và direct buffer

Một parser giữ `slice()` 128 bytes từ parent direct buffer 64 MiB, sau đó producer trả parent về pool.

1. Có khả năng payload thay đổi không?
2. `asReadOnlyBuffer()` có ngăn producer sửa backing memory không?
3. Copy 128 bytes có lợi gì?
4. Khi nào có thể dùng ownership transfer thay copy?
5. Test TOCTOU và retained memory như thế nào?

### 32.10. Bài 10 — Ma trận compatibility

Thiết kế ba phiên bản:

```text
v1: CountAdded, TitleChanged
v2: thêm CertificateIssued
v3: thêm CertificateRevoked
```

Giả sử envelope vẫn DVP1.

1. Với mỗi writer/reader pair, ghi known/unknown outcome.
2. Consumer nào được forward, consumer nào phải reject?
3. Làm sao test không mất unknown payload qua gateway v1?
4. Nếu v3 đổi header, điều gì xảy ra với reader v1?
5. Cần registry/rollout policy gì để triển khai an toàn?

### 32.11. Bài 11 — Signed payload

Một sự kiện unknown được ký trên raw JSON bytes.

1. Vì sao parse và serialize lại có thể phá chữ ký?
2. Khi nào cần lưu full raw frame?
3. Có nên re-sign sau khi gateway thêm metadata không?
4. Phân biệt raw payload hash với source authentication.
5. Nếu lưu raw bytes, cần chính sách retention/PII nào?

### 32.12. Bài 12 — Thiết kế API và observability

Thiết kế một API gateway nhận unknown variants:

```text
Input: batch of events
Output: item outcomes
```

Hãy đưa ra:

- Enum trạng thái có `APPLIED`, `PRESERVED_UNKNOWN`, `REJECTED`, `UNKNOWN_COMMIT` nếu cần.
- Giới hạn frame, count, bytes, depth, queue và retention.
- Metrics không bị high cardinality.
- Replay/quarantine workflow.
- Phân quyền truy cập opaque archive.
- Test malformed known không bị biến thành unknown.

## 33. Câu hỏi tự kiểm tra

1. Unknown variant khác unknown field như thế nào?
2. Unknown enum có thể nguy hiểm với field authorization không?
3. Tại sao malformed known payload không được fallback thành Unknown?
4. Vì sao type discriminator phải được giữ cùng payload?
5. Envelope version có giống payload type code không?
6. Khi nào reader cũ có thể skip unknown binary payload?
7. Nếu không có length hoặc framing rõ, điều gì có thể xảy ra?
8. `UnknownVariant(typeCode, bytes)` có phải lệnh được phép thực thi không?
9. Vì sao cần defensive copy của `byte[]`?
10. Java `record` với component `byte[]` có tự bất biến sâu không?
11. Giữ JSON tree có đảm bảo raw bytes được bảo toàn không?
12. Field-level preservation khác bitwise preservation ra sao?
13. Vì sao raw message signature có thể hỏng sau re-serialization?
14. Có thể coi schema version 2 là version 1 để thử decode không?
15. Vì sao không nên reuse type code cho ngữ nghĩa mới?
16. Vai trò event relay khác command executor thế nào?
17. Unknown trong event-sourced rebuild có thể ảnh hưởng state ra sao?
18. Vì sao xử lý unknown ở tầng transport khác xử lý unknown ở tầng business?
19. Replay opaque sau upgrade có cần idempotency và authorization không?
20. Khi retention unknown kéo dài, rủi ro PII và quota là gì?
21. Unknown enum phải giữ raw value ra sao để round-trip?
22. Tại sao parser Protobuf không nhất thiết biết unknown field thuộc oneof case mới?
23. Khi nào upcaster có thể dùng cho một variant cũ?
24. Vì sao không thể tạo migration đúng cho payload chưa có schema?
25. Unknown trong batch có được xem là `APPLIED` chỉ vì đã lưu không?
26. Làm sao không làm mất unknown ở adapter queue/archive?
27. Vì sao một slice nhỏ có thể giữ parent buffer rất lớn?
28. Metric label nào có thể gây high cardinality?
29. Một bài test round-trip unknown cần kiểm tra những biến đổi nào?
30. Forward compatibility có phải cùng một nghĩa với semantic compatibility không?
31. Vì sao Data Oriented Programming khuyến khích nhánh Unknown tường minh?
32. Điều kiện nào cho phép tối ưu layout SoA/ECS mà vẫn giữ opaque payload đúng?

## 34. Tổng kết

**Biến thể chưa biết và cách giữ dữ liệu không nhận diện được** là bài toán thực tế của **tiến hóa lược đồ** trong hệ thống nhiều phiên bản. Reader cũ có thể không biết một hành động mới nhưng vẫn hiểu envelope, type code và độ dài payload. Khi có framing và giới hạn thích hợp, nó có thể **giữ raw bytes trong một nhánh `Unknown` tường minh** để chuyển tiếp, lưu trữ hoặc giải mã sau khi có schema mới.

Bảo toàn unknown đòi nhiều điều hơn một nhánh `default`: cần **phân biệt malformed input với future variant**, giữ discriminator và metadata, kiểm soát byte count/retention, quản lý ownership của buffer, xác định mức bảo toàn **logic/field/byte**, và không để unknown đi vào đường thực thi nghiệp vụ. Với field ảnh hưởng quyền hoặc state machine, phải **fail-closed** hoặc cách ly thay vì tự chọn default có thể gây tác động sai.

Theo tư duy **Data Oriented Programming**, hãy biểu diễn **Known | Unknown** dưới dạng dữ liệu có hợp đồng, tách parse/relay khỏi authorization/commit, giữ quyền sở hữu mutation rõ ràng, rồi tối ưu layout, locality, SoA/ECS, batching hay SIMD cho phần dữ liệu đã hiểu. **Tương thích tốt không phải là “đọc được mọi thứ”, mà là biết chính xác phần nào hiểu được, phần nào phải giữ nguyên, phần nào phải từ chối và khi nào mới được phép xử lý.**
