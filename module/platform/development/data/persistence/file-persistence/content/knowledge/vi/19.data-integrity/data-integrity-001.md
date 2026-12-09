# Phân biệt lỗi cấu trúc, lỗi nội dung và lỗi nghiệp vụ

Một tệp có thể đọc được nhưng vẫn chứa dữ liệu sai. Parser có thể đọc đủ byte và giải mã thành công, nhưng một trường lại có giá trị không hợp lệ; các trường đều hợp lệ riêng lẻ nhưng tổng số dư không khớp; hoặc một giao dịch yêu cầu chuyển trạng thái mà đối tượng hiện tại không cho phép. Nếu ứng dụng gom tất cả tình huống này thành một lỗi `IOException` hoặc chỉ kiểm tra checksum, lỗi dữ liệu sẽ khó chẩn đoán và có thể lan sang các thao tác tiếp theo.

Trong lưu trữ bền vững bằng tệp, cần phân biệt ba lớp lỗi:

- **Lỗi cấu trúc:** byte hoặc bố cục tệp không tuân theo format, framing, encoding hay schema vật lý đã định nghĩa.
- **Lỗi nội dung:** record có cấu trúc hợp lệ nhưng giá trị trường, kiểu, miền giá trị hoặc quan hệ dữ liệu không đạt quy tắc chất lượng dữ liệu.
- **Lỗi nghiệp vụ:** dữ liệu hợp lệ về cấu trúc và nội dung, nhưng thao tác hoặc trạng thái tổng thể vi phạm quy tắc của domain.

Ba lớp này cần được phát hiện ở những bước khác nhau và có chính sách xử lý khác nhau. Bài viết trình bày cách phân loại, kiểm tra và phản ứng với từng loại trong ứng dụng Java dùng `Path`, `Files`, record format, journal và snapshot.

## 1. Ba lớp lỗi nằm ở ba câu hỏi khác nhau

Hãy xem một record tài khoản có các trường `accountId`, `currency`, `balanceMinor` và `status`.

| Lớp kiểm tra | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| Cấu trúc | Có thể đọc và diễn giải byte theo format đã công bố không? | Header sai magic, payload bị cắt, length vượt file, UTF-8 không hợp lệ, checksum sai. |
| Nội dung | Các giá trị đã parse có đúng kiểu và hợp lệ độc lập không? | `accountId` rỗng, currency không được hỗ trợ, số dư âm khi schema cấm, status không thuộc enum. |
| Nghiệp vụ | Tập dữ liệu hoặc hành động có hợp lệ trong ngữ cảnh domain không? | Chuyển tiền từ tài khoản bị khóa, số dư không đủ, tổng debit/credit không cân bằng. |

Ví dụ:

```text
File bytes:        hợp lệ
Record framing:    hợp lệ
JSON/object parse: thành công
accountId:         "A-100"
currency:          "VND"
balanceMinor:      -500
status:            "ACTIVE"
```

Record trên có thể không có lỗi cấu trúc nhưng mắc lỗi nội dung nếu schema yêu cầu số dư không âm. Nếu số dư âm được cho phép trong một loại tài khoản thấu chi, bản thân giá trị này không sai; lỗi nghiệp vụ chỉ xuất hiện khi hạn mức thấu chi bị vượt. Vì vậy, không được đặt quy tắc domain tùy tiện vào parser hoặc validator nội dung.

### 1.1. Lỗi cấu trúc không đồng nghĩa với lỗi nghiệp vụ

Nếu record kết thúc giữa payload, parser không thể xác định đầy đủ giá trị để chạy business rule. Đây là lỗi cấu trúc; không thể kết luận số dư hay trạng thái tài khoản sai.

Ngược lại, nếu record có framing và checksum hợp lệ nhưng số dư vi phạm invariant đã cam kết, parser đã hoàn thành nhiệm vụ. Lỗi nằm ở nội dung hoặc nghiệp vụ tùy quy tắc bị vi phạm.

### 1.2. Lỗi nội dung và lỗi nghiệp vụ đôi khi gần nhau

Ranh giới phụ thuộc vào hợp đồng dữ liệu:

- `quantity = -1` có thể là lỗi nội dung nếu trường quantity được định nghĩa không âm ở mọi ngữ cảnh.
- `quantity = 0` có thể hợp lệ về nội dung nhưng không được phép cho lệnh `PlaceOrder`; đây là lỗi nghiệp vụ của thao tác.
- `status = "ARCHIVED"` có thể hợp lệ về nội dung nhưng một lệnh thanh toán không được áp dụng lên đối tượng đã archive; đây là lỗi chuyển trạng thái nghiệp vụ.

Hãy ghi quy tắc ở lớp thấp nhất mà nó luôn đúng. Quy tắc kiểu, định dạng, giới hạn phổ quát thuộc validation nội dung; quy tắc phụ thuộc vào actor, thời điểm, trạng thái hoặc nhiều đối tượng thuộc business layer.

## 2. Pipeline kiểm tra dữ liệu

Một pipeline rõ ràng giúp lỗi được phát hiện sớm và có thể truy ngược nguyên nhân:

```mermaid
flowchart TD
    A[Đọc file và giới hạn kích thước] --> B[Kiểm tra byte, header, framing, checksum]
    B --> C[Giải mã và parse theo format/schema]
    C --> D[Kiểm tra nội dung từng record]
    D --> E[Kiểm tra quan hệ và invariant nghiệp vụ]
    E --> F[Commit hoặc publish state]
    B -->|Lỗi cấu trúc| X[Reject / quarantine / recovery]
    C -->|Lỗi parse hoặc schema| X
    D -->|Lỗi nội dung| Y[Reject / quarantine / migration]
    E -->|Lỗi nghiệp vụ| Z[Reject transaction / investigate]
```

Thứ tự này không chỉ dùng khi đọc. Khi ghi, validate command và nội dung trước; sau khi có lock và đọc state mới nhất, kiểm tra business invariant; chỉ sau đó mới ghi prepare data và commit. Dữ liệu đã lưu cũng cần được kiểm tra lại khi load, restore hoặc migrate vì file có thể bị hỏng sau lần ghi trước.

### 2.1. Các lớp kiểm tra theo thứ tự

1. **File boundary:** file tồn tại, đúng loại, đúng quyền, kích thước nằm trong giới hạn.
2. **Byte integrity:** magic, version, record length, checksum, sequence/framing.
3. **Decoding/parsing:** charset hợp lệ, syntax hợp lệ, schema version được hỗ trợ.
4. **Content validation:** required fields, kiểu, miền giá trị, normalization và reference.
5. **Business validation:** authorization, trạng thái, invariant giữa các record và quy tắc transaction.
6. **Commit/publication:** ghi theo protocol, force theo durability contract, rồi công bố state mới.

Không chuyển service sang `READY` nếu một thành phần bắt buộc chưa qua các bước kiểm tra cần thiết. Nếu hệ thống cho phép một phần dữ liệu bị quarantine và phục vụ phần còn lại, phải xác định rõ tính năng nào vẫn an toàn khi thiếu record đó.

## 3. Nhận diện lỗi cấu trúc

Lỗi cấu trúc xảy ra khi byte hoặc cách tổ chức record không tuân theo format. Các dạng thường gặp:

| Dấu hiệu | Ví dụ | Vì sao là lỗi cấu trúc |
|---|---|---|
| Header không hợp lệ | Magic bytes không khớp, version header bị cắt. | Không nhận diện được format để parse tiếp. |
| Record bị cắt | Header khai báo 200 byte nhưng file chỉ còn 80 byte. | Payload không đủ theo framing. |
| Length sai | Length âm, quá giới hạn hoặc phép cộng offset bị overflow. | Không thể xác định ranh giới record an toàn. |
| Checksum sai | CRC/hash payload không khớp metadata đã commit. | Byte đọc được nhưng tính toàn vẹn không đạt. |
| Encoding sai | UTF-8 có byte sequence không hợp lệ. | Không thể giải mã theo charset đã cam kết. |
| Schema/format không hỗ trợ | File dùng format version mới hơn reader. | Reader không có quy tắc diễn giải byte tương ứng. |
| Framing sai | Record marker hoặc commit boundary không đúng. | Không xác định được record/transaction nào hoàn chỉnh. |

Không phải mọi version không được hỗ trợ đều là corruption. Một file được tạo bởi phần mềm mới có thể hoàn toàn hợp lệ nhưng reader cũ không hiểu. Hãy phân biệt `UNSUPPORTED_VERSION` với `CORRUPT_FORMAT`; hành động phù hợp có thể là nâng cấp reader hoặc chạy migration, thay vì quarantine như byte hỏng.

### 3.1. Kiểm tra length trước khi cấp phát

Không tin length lấy từ file. Kiểm tra giới hạn và file boundary trước khi tạo buffer:

```java
long payloadOffset = Math.addExact(recordOffset, headerBytes);
long recordEnd = Math.addExact(payloadOffset, payloadLength);

if (payloadLength < 0 || payloadLength > MAX_RECORD_BYTES) {
    throw new StructuralException("Invalid record length");
}
if (recordEnd > channel.size()) {
    throw new StructuralException("Truncated record");
}
```

`Math.addExact` giúp phát hiện overflow khi tính offset. Với file rất lớn, không ép length từ `long` sang `int` trước khi xác minh nó nằm trong giới hạn mà buffer có thể biểu diễn.

### 3.2. Checksum kiểm tra byte, không kiểm tra ý nghĩa

CRC32C hoặc cryptographic hash giúp phát hiện byte thay đổi so với checksum đã lưu. Ví dụ CRC32C:

```java
import java.nio.ByteBuffer;
import java.util.zip.CRC32C;

// Đặt phương thức này bên trong utility class.
static long crc32c(ByteBuffer payload) {
    CRC32C crc = new CRC32C();
    ByteBuffer view = payload.asReadOnlyBuffer();
    crc.update(view);
    return crc.getValue();
}
```

Checksum đúng chỉ cho biết payload khớp với checksum được so sánh. Nếu dữ liệu sai đã được ghi cùng checksum mới, checksum vẫn đúng. CRC cũng không chống người có quyền sửa cả payload lẫn checksum. Khi cần xác thực nguồn hoặc chống sửa đổi có chủ đích, cần MAC/chữ ký và quản lý khóa phù hợp.

### 3.3. Encoding phải được giải mã nghiêm ngặt

Không thay byte UTF-8 sai bằng ký tự thay thế rồi tiếp tục lưu dữ liệu như thể không có lỗi. Với dữ liệu cần round-trip chính xác, hãy dùng decoder báo lỗi khi gặp malformed hoặc unmappable input:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

// Đặt phương thức này bên trong utility class.
static String decodeUtf8Strict(byte[] bytes)
        throws CharacterCodingException {
    CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);
    return decoder.decode(ByteBuffer.wrap(bytes)).toString();
}
```

Trong ứng dụng thực tế, giới hạn kích thước trước khi tạo `byte[]`; với file lớn, dùng decoder streaming. Nếu format cho phép BOM hoặc một dạng normalization cụ thể, quy định rõ trong format version.

## 4. Nhận diện lỗi nội dung

Sau khi parse thành object, hãy kiểm tra các trường độc lập với trạng thái giao dịch hiện tại.

### 4.1. Required field và kiểu dữ liệu

Ví dụ record yêu cầu:

- `accountId`: chuỗi không rỗng, đúng quy tắc ID.
- `currency`: mã currency nằm trong tập hỗ trợ.
- `balanceMinor`: số nguyên trong miền biểu diễn cho phép.
- `status`: một giá trị enum đã định nghĩa.
- `createdAt`: timestamp theo đơn vị và timezone đã quy định.

Không âm thầm chuyển `"100"` thành `100` nếu schema yêu cầu integer. Coercion không nhất quán có thể khiến hai phiên bản ứng dụng diễn giải cùng file khác nhau.

### 4.2. Miền giá trị và normalization

Các kiểm tra thường gặp:

- Chuỗi không vượt giới hạn byte/ký tự.
- ID không chứa ký tự bị cấm hoặc đường dẫn traversal.
- Số nằm trong miền được schema cho phép.
- Timestamp có đơn vị rõ ràng, không nhầm giây với mili giây.
- Enum thuộc tập giá trị được hỗ trợ.
- Unicode được chuẩn hóa theo quy tắc ổn định nếu domain yêu cầu.
- Trường optional có semantics rõ khi vắng mặt, `null` hoặc rỗng.

Giới hạn cần được đặt ở đúng đơn vị. Ví dụ giới hạn payload file tính bằng byte khác giới hạn độ dài tên hiển thị tính bằng code point. Không dùng `String.length()` làm byte length UTF-8.

### 4.3. Quan hệ tham chiếu

Một record có thể hợp lệ về từng trường nhưng tham chiếu đến đối tượng không tồn tại:

```text
invoice.customerId = "C-900"
customer C-900 không có trong source generation
```

Nếu customer bắt buộc phải tồn tại trong cùng source view, đây là lỗi nội dung/quan hệ dữ liệu. Khi kiểm tra, phải dùng một snapshot nhất quán của các file liên quan; nếu đọc file customer từ generation khác, validator có thể báo lỗi giả hoặc bỏ sót lỗi thật.

Các loại quan hệ thường kiểm tra:

- Foreign reference tồn tại.
- Parent/child liên kết hai chiều đúng.
- ID unique trong phạm vi quy định.
- Không có cycle nếu cấu trúc yêu cầu DAG/tree.
- Record thuộc đúng tenant/partition.
- Reference không trỏ đến object đã bị tombstone nếu schema cấm.

### 4.4. Nội dung hợp lệ phải ổn định qua phiên bản

Khi schema thay đổi, một giá trị hợp lệ theo version cũ có thể không còn hợp lệ theo version mới. Ghi rõ `schemaVersion` và chạy migration/upcaster có kiểm soát. Không tự áp validator mới lên mọi file cũ rồi xóa/quarantine dữ liệu hợp lệ lịch sử.

Nếu trường mới được thêm, xác định default/missing semantics. Nếu enum mới được thêm, reader cũ phải từ chối rõ hoặc xử lý theo chính sách forward compatibility đã thiết kế; không map mọi giá trị lạ thành `UNKNOWN` nếu việc đó làm mất ý nghĩa nghiệp vụ.

## 5. Nhận diện lỗi nghiệp vụ

Lỗi nghiệp vụ phụ thuộc vào domain, trạng thái hiện tại, quyền của actor hoặc mối quan hệ giữa nhiều đối tượng. Các ví dụ:

- Tài khoản `SUSPENDED` không được phép chuyển tiền.
- Số dư không đủ để thực hiện debit.
- Một order đã `SHIPPED` không được quay lại `DRAFT`.
- Tổng debit và credit của một transaction phải cân bằng.
- Hạn mức tín dụng sau giao dịch không được vượt ngưỡng.
- Một transaction ID đã commit không được áp dụng lại như giao dịch mới.
- Người gọi không có quyền thay đổi record thuộc tenant khác.

Những quy tắc này thường cần đọc nhiều record và trạng thái mới nhất. Vì vậy, chúng phải được kiểm tra sau khi đã lấy lock hoặc pin một source snapshot phù hợp, ngay trước khi tạo commit record.

### 5.1. Invariant trên một đối tượng

Ví dụ tài khoản có trạng thái và balance:

```text
ACTIVE -> có thể debit/credit theo policy
FROZEN -> không cho debit
CLOSED -> không cho phát sinh giao dịch mới
```

Record `status = FROZEN` có thể hoàn toàn hợp lệ về nội dung. Lệnh debit thất bại vì vi phạm state transition, không phải vì file hỏng.

### 5.2. Invariant giữa nhiều đối tượng

Ví dụ chuyển tiền:

\[
balance_{source}^{new} = balance_{source}^{old} - amount
\]

\[
balance_{destination}^{new} = balance_{destination}^{old} + amount
\]

Với cùng một currency và không có phí, tổng số dư phải được bảo toàn. Nếu transaction có phí, quy tắc cân bằng phải tính cả ledger/fee account. Không kiểm tra invariant bằng cách đọc từng file ở các thời điểm khác nhau; dùng lock toàn bộ object hoặc snapshot/manifest generation nhất quán.

### 5.3. Phân biệt command bị từ chối và dữ liệu đã lưu bị sai

Một command mới vi phạm business rule thường được từ chối mà không ghi commit. Điều đó không nhất thiết có nghĩa storage đã corrupt.

Ngược lại, nếu journal chứa một transaction đã commit nhưng khi replay lại vi phạm invariant vốn phải được bảo đảm tại commit, đây là dấu hiệu nghiêm trọng: bug ở phiên bản writer, sai thứ tự replay, schema mismatch hoặc dữ liệu bị thay đổi. Không lặng lẽ bỏ transaction đã commit rồi tiếp tục như bình thường.

## 6. Phân loại bằng error taxonomy rõ ràng

Đừng dùng một exception chung cho mọi lỗi. Error code giúp log, metric, API response và recovery chọn đúng hành động.

| Nhóm | Error code ví dụ | Ý nghĩa | Phản ứng mặc định |
|---|---|---|---|
| Cấu trúc | `FILE_MISSING` | File bắt buộc không tồn tại. | Kiểm tra manifest/backup; không tự tạo file rỗng. |
| Cấu trúc | `BAD_MAGIC`, `TRUNCATED_RECORD` | Header/framing không hợp lệ. | Dừng parse vùng bị ảnh hưởng; recovery/quarantine. |
| Cấu trúc | `CHECKSUM_MISMATCH` | Byte không khớp checksum đã commit. | Cách ly hoặc phục hồi từ backup/replica. |
| Cấu trúc | `UNSUPPORTED_FORMAT_VERSION` | Reader không hiểu format version. | Nâng cấp reader hoặc migration. |
| Nội dung | `REQUIRED_FIELD_MISSING` | Thiếu trường bắt buộc. | Reject record hoặc quarantine theo policy. |
| Nội dung | `INVALID_FIELD_RANGE` | Giá trị nằm ngoài miền schema. | Reject; không tự clamp giá trị. |
| Nội dung | `REFERENCE_NOT_FOUND` | Reference bắt buộc không tồn tại trong source view. | Kiểm tra snapshot/generation và dữ liệu nguồn. |
| Nghiệp vụ | `INSUFFICIENT_BALANCE` | Không đủ điều kiện debit. | Từ chối command, không commit. |
| Nghiệp vụ | `INVALID_STATE_TRANSITION` | Chuyển trạng thái không được phép. | Từ chối command hoặc điều tra transaction đã commit. |
| Nghiệp vụ | `INVARIANT_VIOLATION` | Trạng thái tổng thể vi phạm domain invariant. | Chặn publish/READY; điều tra nguồn và writer. |

Error code phải ổn định, message có thể thay đổi. Không đưa payload nhạy cảm, token, số tài khoản đầy đủ hoặc dữ liệu cá nhân vào message/log. Ghi vị trí record, generation, sequence, field path và correlation ID khi phù hợp.

### 6.1. Phân biệt lỗi dữ liệu và lỗi hạ tầng

`AccessDeniedException`, disk I/O error, file lock timeout hoặc filesystem unavailable không tự động là lỗi cấu trúc/nội dung. Đây là lỗi vận hành/hạ tầng. Không quarantine file chỉ vì ứng dụng tạm thời không có quyền đọc hoặc thiết bị đang lỗi.

Tương tự, `NoSuchFileException` cần được diễn giải theo manifest: file không được tham chiếu có thể là file tùy chọn; file được manifest commit tham chiếu mà biến mất là lỗi storage/recovery.

## 7. Java: tách parser, content validator và business validator

Thiết kế API tách ba trách nhiệm giúp code không biến parser thành nơi chứa mọi quy tắc domain.

Các đoạn code trong phần này là các class/method fragment để minh họa trách nhiệm; đặt chúng trong các class riêng của ứng dụng và bổ sung package/API cụ thể khi triển khai.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class StructuralException extends IOException {
    StructuralException(String message) {
        super(message);
    }
    StructuralException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class ContentValidationException extends Exception {
    ContentValidationException(String message) {
        super(message);
    }
}

final class BusinessRuleViolation extends Exception {
    BusinessRuleViolation(String message) {
        super(message);
    }
}

final class AccountRecord {
    final String accountId;
    final String currency;
    final long balanceMinor;
    final String status;

    AccountRecord(String accountId, String currency,
                  long balanceMinor, String status) {
        this.accountId = accountId;
        this.currency = currency;
        this.balanceMinor = balanceMinor;
        this.status = status;
    }
}

static String readUtf8File(Path path, long maxBytes)
        throws IOException {
    if (maxBytes < 0 || maxBytes >= Integer.MAX_VALUE) {
        throw new IllegalArgumentException("maxBytes is outside supported range");
    }

    byte[] bytes;
    try (InputStream input = Files.newInputStream(path)) {
        // Đọc tối đa maxBytes + 1 để phát hiện file vượt giới hạn mà không nạp vô hạn.
        bytes = input.readNBytes((int) maxBytes + 1);
    }
    if (bytes.length > maxBytes) {
        throw new StructuralException("File size outside allowed range");
    }

    CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);
    try {
        return decoder.decode(ByteBuffer.wrap(bytes)).toString();
    } catch (CharacterCodingException malformed) {
        throw new StructuralException("Invalid UTF-8 encoding", malformed);
    }
}
```

Đoạn `readUtf8File` là phương thức đặt bên trong utility class. Nó đọc tối đa `maxBytes + 1` byte để phát hiện file vượt giới hạn mà không nạp vô hạn; `InputStream.readNBytes` cần Java 9 trở lên. Giới hạn này ngăn file quá lớn làm cấp phát không kiểm soát, nhưng không tự tạo snapshot nhất quán nếu writer có thể sửa file trong lúc đọc. Hãy pin immutable generation hoặc giữ lock thích hợp. Với file lớn, dùng streaming parser và giới hạn tổng byte/record thay vì cấp phát cả file.

### 7.1. Content validator

Sau khi parser tạo object, validator kiểm tra trường mà không phụ thuộc vào tài khoản khác hoặc trạng thái transaction:

```java
import java.util.Set;

static void validateAccountContent(AccountRecord account)
        throws ContentValidationException {
    if (account.accountId == null || account.accountId.isBlank()) {
        throw new ContentValidationException("REQUIRED_FIELD_MISSING: accountId");
    }
    if (account.currency == null
            || !Set.of("VND", "USD", "EUR").contains(account.currency)) {
        throw new ContentValidationException("INVALID_CURRENCY");
    }
    if (account.status == null
            || !Set.of("ACTIVE", "FROZEN", "CLOSED").contains(account.status)) {
        throw new ContentValidationException("INVALID_STATUS");
    }
}
```

Ví dụ dùng `String.isBlank()` và `Set.of()` cần Java 11/9 trở lên tương ứng. Nếu domain cho phép số dư âm, validator không nên cấm nó; hạn mức âm thuộc policy nghiệp vụ của loại tài khoản.

### 7.2. Business validator

Business validator nhận trạng thái hiện tại và command, sau khi caller đã có lock/snapshot nhất quán:

```java
static void validateDebit(AccountRecord current, long amountMinor)
        throws BusinessRuleViolation {
    if (amountMinor <= 0) {
        throw new BusinessRuleViolation("INVALID_AMOUNT");
    }
    if (!"ACTIVE".equals(current.status)) {
        throw new BusinessRuleViolation("ACCOUNT_NOT_ACTIVE");
    }
    if (current.balanceMinor < amountMinor) {
        throw new BusinessRuleViolation("INSUFFICIENT_BALANCE");
    }
}
```

Đoạn code là ví dụ cho tài khoản không có thấu chi. Nếu có overdraft, business validator cần nhận thêm limit và policy tương ứng. Không gọi hàm này trên record chưa qua structural parsing và content validation.

## 8. Xác minh invariant giữa nhiều record

Một record đơn lẻ có thể hợp lệ nhưng toàn kho không nhất quán. Ví dụ:

- Hai record cùng một unique ID.
- Invoice tham chiếu customer không tồn tại.
- Parent record đã xóa nhưng child vẫn được coi là active.
- Journal đã commit transaction nhưng index không chứa transaction ID.
- Snapshot checkpoint lớn hơn sequence journal đầu tiên.
- Tổng debit/credit trong ledger không cân bằng.

Các kiểm tra toàn kho cần chạy trên một source view nhất quán: manifest generation, snapshot, journal watermark và index tương ứng. Không quét từng file trong khi writer có thể thay đổi manifest hoặc compaction đang diễn ra.

### 8.1. Kiểm tra uniqueness

Khi rebuild index, duplicate key có thể do dữ liệu nội dung lỗi hoặc do index builder không áp dụng đúng update semantics. Cần xác định key unique trong phạm vi nào: toàn store, tenant, partition hay chỉ trong một trạng thái hiện hành.

Nếu format là append-only, một key có thể xuất hiện nhiều lần vì update hợp lệ. Lỗi chỉ xuất hiện nếu hai record cùng version/sequence hoặc cùng unique business key đang active theo quy tắc domain. Không coi mọi duplicate trong journal là corruption.

### 8.2. Kiểm tra cross-file consistency

Manifest nên ghi generation và checksum của các file liên quan. Validator kiểm tra:

- Snapshot và journal tạo thành sequence liên tục theo protocol.
- Index tham chiếu đúng source generation/layout.
- Record ID/offset trong index nằm trong file được manifest công bố.
- Applied transaction IDs và journal commit watermark không mâu thuẫn.
- Các file thuộc cùng generation được publish theo một commit point.

Checksum từng file đúng vẫn không đảm bảo chúng thuộc cùng generation. Phải xác minh quan hệ giữa file qua manifest/source fingerprint.

## 9. Chính sách xử lý theo loại lỗi

Không phải lỗi nào cũng nên tự sửa hoặc dừng toàn bộ store. Hành động cần dựa trên khả năng xác định ranh giới record, mức độ quan trọng và nguồn phục hồi.

| Loại lỗi | Hành động thường phù hợp | Điều cần tránh |
|---|---|---|
| Header/checksum sai ở snapshot bắt buộc | Dừng recovery, giữ artifact, restore/repair từ nguồn tin cậy. | Tự tạo snapshot rỗng hoặc bỏ qua file. |
| Journal tail chưa hoàn chỉnh | Xử lý theo commit/framing protocol dưới recovery lock; bỏ phần chưa commit nếu được chứng minh. | Cắt file chỉ dựa vào EOF mà không kiểm tra commit boundary. |
| Corruption ở giữa journal | Dừng replay và điều tra/restore; không nhảy qua record tùy tiện. | Bỏ qua record giữa file rồi tiếp tục sequence. |
| Format version mới | Nâng cấp reader hoặc chạy migration đã kiểm thử. | Gắn nhãn corruption hoặc hạ version byte bằng tay. |
| Một record sai field, ranh giới record vẫn tin cậy | Reject/quarantine record theo policy; ghi vị trí và nguồn. | Sửa giá trị tự động mà không có quy tắc phục hồi. |
| Reference thiếu | Xác minh generation/restore; quarantine hoặc repair theo quan hệ đã định. | Tạo đối tượng giả để làm validator qua. |
| Command vi phạm business rule | Từ chối command trước commit. | Ghi transaction rồi mới báo thất bại. |
| Committed transaction vi phạm invariant | Chặn READY/reader liên quan, điều tra writer/schema/replay. | Lặng lẽ bỏ transaction đã commit. |

### 9.1. Khi nào quarantine là phù hợp?

Quarantine phù hợp khi có thể xác định chắc chắn ranh giới record và tách record lỗi khỏi phần còn lại mà không làm sai transaction semantics. Ví dụ một import file độc lập chứa một dòng sai schema có thể chuyển dòng đó sang quarantine cùng error code.

Với journal transaction nhiều record, nếu một record trong transaction thiếu hoặc hỏng thì không thể tùy tiện quarantine riêng record đó rồi replay các record còn lại. Cần xác định transaction đã commit chưa và có thể phục hồi toàn bộ transaction từ replica/backup hay không.

### 9.2. Không tự động “sửa” dữ liệu không rõ nguyên nhân

Các thao tác như clamp số âm về 0, thay currency lạ thành default, bỏ field không parse được hoặc xóa duplicate có thể làm mất thông tin. Chỉ thực hiện repair khi có quy tắc xác định, có audit trail và có thể kiểm chứng kết quả. Nếu không, giữ bản gốc, cách ly và yêu cầu quy trình phục hồi rõ ràng.

## 10. Ghi dữ liệu có kiểm tra trước khi commit

Để giảm dữ liệu sai được lưu bền vững:

1. Parse/validate request ở boundary.
2. Lấy lock hoặc pin source generation.
3. Đọc state mới nhất.
4. Chạy business validation trên state đó.
5. Serialize payload theo schema version đã chọn.
6. Ghi prepare/temp/journal record có length và checksum.
7. Force theo durability contract.
8. Ghi commit record hoặc publish manifest.
9. Chỉ công bố state mới sau commit.

Validation trước khi ghi không loại bỏ nhu cầu validation khi đọc. Disk lỗi, phần mềm cũ, restore nhầm generation hoặc thao tác ngoài ứng dụng có thể làm file thay đổi sau commit.

### 10.1. Không dùng `assert` cho validation dữ liệu

Java `assert` có thể bị tắt khi chạy JVM nếu không bật assertions. Nó phù hợp cho giả định nội bộ trong development, không phù hợp để bảo vệ dữ liệu đầu vào hoặc persisted record. Hãy dùng kiểm tra tường minh và exception/error result ổn định.

### 10.2. Không commit một phần khi nhiều đối tượng liên quan

Nếu một transaction cập nhật nhiều file, business validation phải hoàn tất cho toàn bộ tập object trước khi commit. Sau commit journal, nếu apply base files chưa hoàn tất, reader phải dùng committed overlay hoặc store phải ở trạng thái recovery-required. Không trả dữ liệu đọc trực tiếp từ các file đã cập nhật một phần.

## 11. Khởi động, restore và migration

Integrity validation cần có trong nhiều điểm vòng đời:

- **Startup:** xác minh manifest, snapshot, journal và index trước `READY`.
- **Read path:** kiểm tra framing/checksum của record nếu format và hiệu năng yêu cầu.
- **Before commit:** validate command/content và business invariants dưới lock/snapshot.
- **Backup:** xác minh checksum và tính nhất quán của generation được sao lưu.
- **Restore:** kiểm tra toàn bộ file thuộc cùng backup manifest trước khi đưa vào dùng.
- **Migration:** đọc bằng schema cũ, validate, chuyển đổi, validate schema mới rồi publish generation mới.

Không chạy migration tại chỗ bằng cách sửa file đang được reader dùng. Tạo output generation riêng, validate và publish bằng manifest/pointer commit. Giữ nguồn cũ cho rollback theo retention policy.

### 11.1. Kiểm tra định kỳ

Một background scrubber có thể quét checksum, record framing và invariant theo batch. Scrubber nên pin generation bất biến hoặc dùng lock phù hợp; nếu source thay đổi giữa lúc scan, kết quả có thể trộn generation.

Scrubber cần giới hạn I/O và tránh tranh chấp với writer. Ghi nhận generation, offset, record ID và error code; không log payload nhạy cảm. Nếu phát hiện corruption, đánh dấu thành phần liên quan và kích hoạt recovery policy thay vì tự sửa âm thầm.

## 12. Quan sát và chẩn đoán

Một báo cáo integrity hữu ích nên có:

- Storage generation, manifest hash và schema/format version.
- File/segment ID và byte offset hoặc record sequence.
- Lớp lỗi: `STRUCTURAL`, `CONTENT`, `BUSINESS` hay `INFRASTRUCTURE`.
- Error code ổn định và field path nếu có.
- Transaction ID/correlation ID nếu có thể ghi an toàn.
- Hành động đã thực hiện: reject, quarantine, recovery-required, restore hoặc migration.
- Số record đã scan, hợp lệ, lỗi và bị quarantine.
- Thời điểm, duration và phiên bản validator.

Phân biệt metric giữa checksum mismatch, parse failure, content violation và business rejection. Nếu chỉ có metric `invalid_data_total`, đội vận hành không biết nên điều tra thiết bị lưu trữ, parser, migration hay quy tắc domain.

Không ghi dữ liệu bí mật vào log. Với ID nhạy cảm, dùng token hóa hoặc hash có kiểm soát; với field path, ghi tên field chứ không ghi giá trị.

## 13. Kiểm thử ba lớp lỗi

Test cần chứng minh mỗi lớp được phân loại đúng và không bị xử lý nhầm:

| Tình huống | Lớp mong đợi | Kết quả cần xác minh |
|---|---|---|
| File bị cắt giữa header | Cấu trúc | Parser dừng với `TRUNCATED_HEADER`. |
| Payload length vượt giới hạn | Cấu trúc | Từ chối trước khi cấp phát buffer lớn. |
| Checksum sai | Cấu trúc/toàn vẹn byte | Không parse/publish record như dữ liệu hợp lệ. |
| UTF-8 malformed | Cấu trúc/encoding | Decoder báo lỗi, không thay bằng ký tự thay thế. |
| Format version chưa hỗ trợ | Tương thích cấu trúc | Báo unsupported version, không gắn nhãn byte corruption. |
| Thiếu `accountId` | Nội dung | Parser thành công, content validator từ chối. |
| Currency không hỗ trợ | Nội dung | Báo `INVALID_CURRENCY`. |
| Reference không tồn tại | Nội dung/quan hệ | Kiểm tra trên source view nhất quán và báo reference error. |
| Account FROZEN bị debit | Nghiệp vụ | Từ chối command, không ghi commit. |
| Số dư không đủ | Nghiệp vụ | Từ chối transaction trước commit. |
| Tổng ledger không cân bằng | Nghiệp vụ/invariant | Không publish state và tạo cảnh báo integrity. |
| Journal commit hợp lệ nhưng base apply bị ngắt | Recovery | Chặn đọc partial base state; replay idempotent. |
| Restore snapshot và index khác generation | Toàn vẹn liên file | Từ chối cặp file dù checksum riêng đều đúng. |

### 13.1. Property-based và fault-injection tests

Property-based tests có thể sinh record hợp lệ rồi biến đổi một thuộc tính tại một thời điểm: cắt byte, đổi length, thay checksum, bỏ field, đổi enum, tạo duplicate hoặc thay trạng thái domain. Kỳ vọng là lỗi được phân loại đúng lớp.

Fault injection đặt tại các điểm ghi prepare, force, commit, apply file và publish cache. Sau restart, so sánh tập transaction đã commit với state phục hồi. Không chỉ kiểm tra parser không ném exception; cần xác minh dữ liệu không hợp lệ không được âm thầm đưa vào state đang phục vụ.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách làm đúng |
|---|---|---|
| Checksum đúng nghĩa là dữ liệu hợp lệ | Checksum chỉ xác minh byte so với checksum được lưu. | Kiểm tra schema, nội dung và business invariant riêng. |
| Parser đọc được nghĩa là record hợp lệ | Parse chỉ xác nhận cú pháp/format. | Chạy content validator sau parse. |
| Mọi giá trị âm đều sai | Có domain cho phép số âm như thấu chi/điều chỉnh. | Đặt rule theo schema và domain context. |
| Mọi duplicate đều là corruption | Journal có thể chứa nhiều phiên bản hợp lệ của cùng key. | Xét uniqueness scope, sequence và tombstone semantics. |
| Bỏ qua record lỗi để startup nhanh | Có thể bỏ transaction đã commit hoặc làm mất invariant. | Phân loại tail, corruption giữa file và record độc lập. |
| Tự sửa giá trị lạ thành default | Làm mất dữ liệu và che nguyên nhân. | Quarantine/repair có audit và quy tắc rõ. |
| `assert` đủ để bảo vệ dữ liệu | Assertions có thể bị tắt. | Validation tường minh. |
| Mỗi file hợp lệ thì toàn kho hợp lệ | Các file có thể thuộc generation khác nhau hoặc tham chiếu sai. | Kiểm tra manifest và cross-file invariant. |
| Business rejection là storage corruption | Command không hợp lệ có thể bị từ chối bình thường. | Tách command validation khỏi persisted-state validation. |

## 15. Checklist triển khai

- [ ] Có định nghĩa format version, schema version, framing và commit boundary.
- [ ] File/record size được giới hạn trước cấp phát.
- [ ] Header, length, checksum và encoding được kiểm tra nghiêm ngặt.
- [ ] Unsupported version được phân biệt với corruption.
- [ ] Parser chỉ chịu trách nhiệm byte/format/schema parsing.
- [ ] Content validator kiểm tra required fields, type, range, normalization và reference.
- [ ] Business validator kiểm tra trạng thái, quyền và invariant theo source snapshot/lock.
- [ ] Cross-file validation dùng một manifest generation nhất quán.
- [ ] Error taxonomy tách `STRUCTURAL`, `CONTENT`, `BUSINESS` và lỗi hạ tầng.
- [ ] Chính sách reject/quarantine/recovery/migration được xác định cho từng loại.
- [ ] Không tự động clamp/default/drop dữ liệu không rõ nguyên nhân.
- [ ] Journal transaction đã commit không bị bỏ qua âm thầm khi replay lỗi.
- [ ] State/cache chỉ được publish sau commit và validation cần thiết.
- [ ] Startup/restore/migration chỉ chuyển `READY` khi invariant bắt buộc đạt.
- [ ] Có scrubber, metric và log không chứa payload nhạy cảm.
- [ ] Có test riêng cho cấu trúc, nội dung, nghiệp vụ, cross-file và crash recovery.

## Kết luận

Lỗi cấu trúc cho biết byte, framing, encoding hoặc format không thể được đọc theo hợp đồng. Lỗi nội dung cho biết record đã parse được nhưng giá trị trường hoặc quan hệ dữ liệu không đạt schema/data-quality rule. Lỗi nghiệp vụ cho biết command hay trạng thái tổng thể vi phạm quy tắc domain trong một ngữ cảnh cụ thể. Phân biệt đúng ba lớp giúp ứng dụng biết khi nào cần phục hồi file, quarantine record, migration, từ chối command hoặc chặn store để điều tra.

Trong Java, hãy tách file/record parser khỏi content validator và business validator. Kiểm tra byte length, checksum và charset nghiêm ngặt trước khi parse; xác minh trường và reference sau parse; kiểm tra invariant nhiều đối tượng dưới lock hoặc source snapshot nhất quán trước commit. Checksum không chứng minh ý nghĩa dữ liệu, và parser thành công không chứng minh nghiệp vụ đúng. Chỉ công bố state sau khi các lớp kiểm tra bắt buộc và commit protocol hoàn tất; nếu một transaction đã commit nhưng apply bị gián đoạn, recovery phải hoàn tất nó một cách idempotent thay vì bỏ qua hoặc phục vụ trạng thái một phần.
