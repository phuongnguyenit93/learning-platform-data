# Xử lý dữ liệu không giải mã được mà không bỏ qua âm thầm

Khi đọc dữ liệu từ tệp, ứng dụng phải biến byte thành record, rồi biến record thành dữ liệu mà chương trình hiểu được. Quá trình này có thể thất bại vì frame bị cắt cụt, checksum sai, charset không hợp lệ, payload sai cú pháp, schema chưa được hỗ trợ hoặc dữ liệu vi phạm quy tắc nghiệp vụ. Nếu reader bắt lỗi rồi bỏ qua record, ứng dụng có thể tiếp tục chạy với trạng thái thiếu dữ liệu mà không ai biết.

Không giải mã được là một sự kiện cần được phân loại và ghi nhận. Ứng dụng phải biết record nào lỗi, lỗi ở bước nào, có thể retry hay không, có thể cách ly byte gốc hay phải dừng toàn bộ quá trình. Việc tiếp tục đọc chỉ an toàn khi ranh giới record còn đáng tin cậy và nghiệp vụ cho phép xử lý phần dữ liệu còn lại.

Trong module **DATA_PERSISTENCE_FILE_PERSISTENCE**, tính toàn vẹn dữ liệu phụ thuộc vào framing, charset, định dạng record, checksum, version schema, recovery và backup. Bài học này tập trung vào cách phát hiện lỗi giải mã, giữ bằng chứng, xử lý có chủ đích và ngăn dữ liệu lỗi bị bỏ qua âm thầm.

## 1. Giải mã là một pipeline nhiều bước

Đừng xem giải mã là một lời gọi duy nhất như chuyển byte thành String. Một record bền vững thường đi qua các bước:

~~~text
Tệp / segment
     |
     v
Đọc header và framing
     |
     v
Kiểm tra length và giới hạn
     |
     v
Kiểm tra checksum / authentication
     |
     v
Giải nén nếu có, với giới hạn kích thước
     |
     v
Giải mã charset
     |
     v
Parse cú pháp payload
     |
     v
Kiểm tra schema và version
     |
     v
Kiểm tra quy tắc domain
     |
     v
Áp dụng record vào trạng thái
~~~

Mỗi bước có loại lỗi và khả năng phục hồi khác nhau. Ví dụ, lỗi charset có thể cho biết byte payload không phải UTF-8 hợp lệ; lỗi schema có thể chỉ ra record được tạo bởi phiên bản ứng dụng mới hơn; còn lỗi framing có thể khiến reader không biết byte tiếp theo bắt đầu record nào.

Nên ghi nhận bước thất bại thay vì chỉ trả về một thông báo chung như “không đọc được dữ liệu”.

## 2. Phân biệt các loại lỗi

| Nhóm lỗi | Ví dụ | Ý nghĩa thường gặp | Hướng xử lý ban đầu |
|---|---|---|---|
| I/O | Permission denied, thiết bị tạm thời không sẵn sàng | Không đọc được byte từ storage | Retry có giới hạn hoặc dừng theo mức độ |
| Framing | Length âm, header thiếu byte, frame vượt giới hạn | Không xác định chắc ranh giới record | Dừng scan hoặc quarantine phần còn lại |
| Integrity | CRC/hash không khớp | Byte đã thay đổi, bị ghi dở hoặc đọc sai | Giữ raw bytes, báo lỗi, dùng repair/backup |
| Charset | UTF-8 malformed hoặc unmappable | Byte không hợp lệ theo encoding đã khai báo | Không thay bằng ký tự khác một cách âm thầm |
| Syntax | JSON/XML/CSV sai cấu trúc | Payload không theo grammar được khai báo | Quarantine record nếu boundary đáng tin cậy |
| Schema | Version hoặc field không được hỗ trợ | Reader chưa hiểu format của writer | Dùng migration/reader tương thích hoặc defer |
| Domain validation | ID rỗng, số âm ngoài quy tắc | Payload parse được nhưng không hợp lệ về nghiệp vụ | Reject/quarantine theo policy |
| Semantic conflict | Sequence lặp, tham chiếu không tồn tại | Record mâu thuẫn với trạng thái đã commit | Dừng hoặc xử lý theo quy tắc nghiệp vụ rõ ràng |

Không phải mọi lỗi đều là corruption. Một record có schema version mới có thể hoàn toàn hợp lệ nhưng reader hiện tại chưa hỗ trợ. Ngược lại, một chuỗi UTF-8 giải mã được vẫn có thể chứa dữ liệu sai nghiệp vụ.

## 3. Không dùng chế độ thay thế để che giấu byte lỗi

Java có thể tạo String từ byte bằng charset:

~~~java
String value = new String(bytes, StandardCharsets.UTF_8);
~~~

Constructor này có thể thay chuỗi byte malformed bằng ký tự thay thế U+FFFD. Điều đó hữu ích cho một số tác vụ hiển thị văn bản không quan trọng, nhưng nguy hiểm khi đọc dữ liệu bền vững: hai payload byte khác nhau có thể trở thành cùng một chuỗi sau khi thay thế, và lỗi gốc không còn rõ ràng.

Với record cần bảo toàn chính xác, hãy dùng CharsetDecoder và yêu cầu báo lỗi khi byte không hợp lệ. Không dùng REPLACE hoặc IGNORE nếu format không cho phép mất thông tin.

## 4. Giải mã UTF-8 theo chế độ strict trong Java

Ví dụ sau yêu cầu decoder báo lỗi nếu input có chuỗi UTF-8 malformed hoặc không thể ánh xạ:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] bytes)
        throws CharacterCodingException {

    return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
}
~~~

Decoder mới được tạo cho mỗi lần giải mã vì CharsetDecoder không được thiết kế để nhiều thread dùng đồng thời. Nếu tái sử dụng decoder, phải reset đúng cách và bảo đảm không có truy cập đồng thời.

Nếu format khai báo charset khác UTF-8, dùng đúng charset đó và cùng chính sách REPORT. Không đoán encoding dựa trên nội dung hiển thị hoặc locale của máy chạy.

## 5. Charset phải là một phần của định dạng

Một record văn bản cần quy định encoding rõ ràng. Ví dụ:

~~~text
magic        : 4 bytes
format       : 2 bytes
sequence     : 8 bytes
payloadLength: 4 bytes
charsetId    : 1 byte
payload      : N bytes
checksum     : 4 bytes
~~~

Quy tắc định dạng phải nói rõ:

- Charset cố định cho toàn bộ log hay có charset ID theo record.
- Length tính theo byte, không phải số ký tự.
- Byte order của các trường số.
- Checksum bao phủ trường nào.
- Có cho phép BOM hay không.
- Quy tắc xử lý byte malformed.
- Schema version và cách tương thích giữa các phiên bản.

Nếu format quy định UTF-8, reader phải giải mã UTF-8 strict. Không thử UTF-8 rồi tự động chuyển sang Windows-1252 hoặc charset mặc định của hệ điều hành nếu lỗi; cách làm đó có thể biến corruption thành dữ liệu có vẻ hợp lệ.

## 6. Kiểm tra framing và checksum trước khi parse

Trước khi giải mã payload, reader cần xác minh:

1. Đã đọc đủ header.
2. Magic và format version được hỗ trợ.
3. Length không âm và không vượt giới hạn cấu hình.
4. Đã đọc đủ payload và checksum.
5. Checksum khớp với các byte được định nghĩa trong format.

Nếu frame chưa đủ byte ở cuối tệp, đó có thể là tail write chưa hoàn chỉnh. Nếu length không hợp lệ ở giữa log, reader có thể đã mất khả năng tìm ranh giới record kế tiếp. Hai tình huống này không nên xử lý giống nhau.

CRC32C hoặc checksum tương tự giúp phát hiện lỗi ngẫu nhiên; nó không xác thực nguồn gửi và không chống được người cố ý sửa dữ liệu rồi tính lại checksum. Nếu cần xác thực, dùng MAC hoặc chữ ký theo thiết kế khóa phù hợp.

## 7. Phân biệt lỗi record với lỗi I/O

Một IOException khi đọc không đồng nghĩa payload malformed. Có thể gặp:

- File bị xóa hoặc đổi tên trong khi reader đang mở.
- Permission hoặc ACL thay đổi.
- Thiết bị lưu trữ trả lỗi tạm thời.
- Filesystem mất kết nối.
- File bị truncate bởi một tiến trình khác.
- Reader đọc được header nhưng không đọc được phần payload tiếp theo.

Retry chỉ phù hợp với lỗi được xác định là tạm thời và khi thao tác đọc có thể lặp lại an toàn. Không retry vô hạn một record có checksum sai hoặc charset malformed; cùng một byte đầu vào thường sẽ tiếp tục thất bại.

Nếu lỗi I/O khiến không biết đã đọc đến offset nào, không tăng checkpoint một cách phỏng đoán. Đóng channel, mở lại theo protocol và xác minh offset/sequence trước khi tiếp tục.

## 8. Lỗi charset, syntax, schema và domain khác nhau thế nào?

Ví dụ một payload có thể qua từng tầng như sau:

~~~text
Bytes:        hợp lệ
UTF-8:        hợp lệ
JSON syntax:  hợp lệ
Schema v9:    reader chỉ hỗ trợ đến v7
Domain:       chưa được kiểm tra
~~~

Đây không phải lỗi byte. Reader có thể cần nâng cấp hoặc dùng migration tương ứng. Nếu ép parse bằng schema cũ, field mới có thể bị bỏ qua hoặc ý nghĩa bị diễn giải sai.

Một ví dụ khác:

~~~text
Bytes:        hợp lệ
UTF-8:        hợp lệ
JSON syntax:  hợp lệ
Schema v3:    được hỗ trợ
Domain:       accountId rỗng, không hợp lệ
~~~

Đây là lỗi validation. Việc parse thành công không cho phép áp dụng record vào trạng thái.

Hãy gắn lỗi với đúng stage để đội vận hành biết nên sửa writer, decoder, schema migration hay dữ liệu nguồn.

## 9. Unknown version và forward compatibility

Khi reader gặp schema hoặc record type chưa biết:

- Không giả định đó là corruption nếu format cho phép version mới.
- Không giải mã bằng schema gần giống rồi bỏ field không hiểu.
- Giữ raw frame cùng metadata để reader mới có thể xử lý sau.
- Có thể dừng replay nếu record ảnh hưởng đến trạng thái của các record tiếp theo.
- Chỉ bỏ qua unknown type khi protocol quy định rõ type đó không ảnh hưởng state machine và thao tác skip được audit.

Forward compatibility cần được thiết kế trong format, chẳng hạn length-prefixed fields, field IDs, version migration hoặc quy tắc unknown-field preservation. Không thể tạo ra compatibility bằng cách catch mọi exception.

## 10. Không bỏ qua âm thầm: các chính sách xử lý

Sau khi phân loại lỗi, ứng dụng cần chọn một disposition tường minh:

| Chính sách | Khi phù hợp | Hành vi bắt buộc |
|---|---|---|
| STOP_AND_REPORT | Record ảnh hưởng state, framing hỏng hoặc commit không rõ | Dừng thao tác/replay, giữ offset và báo lỗi |
| RETRY | Lỗi I/O được xác định là tạm thời | Retry có giới hạn, backoff và giữ nguyên checkpoint |
| QUARANTINE | Boundary tin cậy, record lỗi có thể tách riêng | Lưu raw bytes và metadata bền vững trước khi tiến tiếp |
| DEFER_UNSUPPORTED | Schema/type mới chưa được hỗ trợ | Giữ record, đánh dấu reader version không tương thích |
| SKIP_WITH_AUDIT | Chỉ khi nghiệp vụ cho phép mất record và sequence không bị phá | Ghi skip marker, reason, offset và trạng thái degraded |
| REPAIR_FROM_SOURCE | Có nguồn dữ liệu độc lập đáng tin cậy | Khôi phục bằng quy trình có kiểm chứng, không sửa byte tại chỗ |

Mặc định an toàn là dừng hoặc quarantine. SKIP_WITH_AUDIT là ngoại lệ phải được chủ hệ thống cho phép; không được dùng như cách xử lý mặc định cho mọi lỗi.

## 11. Khi nào có thể tiếp tục đọc record sau lỗi?

Có thể cân nhắc tiếp tục nếu tất cả điều kiện sau được đáp ứng:

1. Header và length của frame hiện tại hợp lệ.
2. Reader xác định được chính xác offset của frame kế tiếp.
3. Record lỗi độc lập với trạng thái do record trước tạo ra, hoặc nghiệp vụ có quy tắc xử lý gap rõ ràng.
4. Sequence/gap được ghi nhận và không làm sai checkpoint.
5. Raw bytes cùng metadata đã được lưu bền vững nếu policy yêu cầu.
6. Caller hoặc operator biết luồng dữ liệu đang ở trạng thái degraded.

Nếu framing hỏng, không biết byte tiếp theo là header hay payload. Tự tìm magic bytes trong payload có thể nhận nhầm chuỗi trùng mẫu thành ranh giới mới. Trong trường hợp đó, dừng scan hoặc chuyển phần đuôi sang quarantine theo protocol.

Với event log có sequence liên tục, bỏ record N rồi áp dụng N+1 có thể làm sai trạng thái. Chỉ tiếp tục nếu ứng dụng định nghĩa được cách xử lý sequence gap và có thể chứng minh kết quả vẫn hợp lệ.

## 12. Giữ raw bytes trước khi cách ly

Khi payload không giải mã được, đừng chỉ lưu thông báo exception. Cần giữ đủ dữ liệu để phân tích hoặc thử giải mã bằng phiên bản reader mới:

- Raw frame hoặc raw payload chính xác.
- Đường dẫn segment và byte offset.
- Sequence hoặc record ID nếu đọc được.
- Length khai báo và length thực tế.
- Format/schema/charset version nếu đọc được.
- Checksum mong đợi và checksum tính lại.
- Failure stage và exception class.
- Reader build/version và thời điểm phát hiện.

Không ghi raw payload nhạy cảm vào log ứng dụng thông thường. Quarantine cần ACL, encryption-at-rest, retention và audit phù hợp với dữ liệu được lưu.

Nếu raw frame quá lớn hoặc chứa bí mật, cân nhắc lưu trong vùng quarantine được bảo vệ và chỉ log một fingerprint/hash cùng metadata đã redacted.

## 13. Quarantine phải hoàn tất trước khi checkpoint tiến lên

Một thứ tự an toàn:

~~~text
Đọc frame tại offset N
        |
        v
Phát hiện decode failure
        |
        v
Ghi raw frame + metadata vào quarantine
        |
        v
Force và công bố quarantine artifact
        |
        v
Ghi audit/skip decision theo policy
        |
        v
Chỉ khi policy cho phép mới tiến checkpoint
~~~

Nếu ứng dụng tăng checkpoint trước rồi mới ghi quarantine, crash giữa hai bước có thể khiến record bị bỏ qua vĩnh viễn mà không còn bằng chứng.

Nếu ghi quarantine thất bại, giữ checkpoint ở vị trí cũ và báo lỗi. Khi retry, dùng một quarantine ID ổn định, ví dụ hash của store ID + segment ID + offset + raw frame checksum, để tránh tạo vô hạn bản sao cho cùng một record.

## 14. Metadata cho một quarantine record

Một envelope quarantine có thể có dạng:

~~~json
{
  "quarantineVersion": 1,
  "source": {
    "segmentId": "segment-0008",
    "offset": 16384,
    "sequence": 9021
  },
  "decode": {
    "stage": "CHARSET",
    "charset": "UTF-8",
    "readerVersion": "2.4.1",
    "error": "MalformedInputException"
  },
  "integrity": {
    "declaredLength": 128,
    "actualLength": 128,
    "checksumValid": true
  },
  "rawPayload": "base64-encoded-bytes"
}
~~~

Đây là ví dụ cấu trúc minh họa; trong triển khai, raw bytes có thể được lưu ở phần nhị phân riêng để tránh base64 làm tăng kích thước. Không đưa nội dung bí mật vào trường error hoặc log.

## 15. Ví dụ mô hình failure context trong Java

Ví dụ dùng record, yêu cầu Java 16 trở lên:

~~~java
import java.nio.file.Path;

enum DecodeStage {
    FRAMING,
    CHECKSUM,
    DECOMPRESSION,
    CHARSET,
    SYNTAX,
    SCHEMA,
    DOMAIN
}

record DecodeContext(
        Path source,
        long offset,
        long sequence,
        int declaredLength,
        String formatVersion,
        String charsetName) {}

record DecodeFailure(
        DecodeStage stage,
        DecodeContext context,
        String errorCode,
        String exceptionType) {}
~~~

Failure context nên dùng mã lỗi ổn định để dashboard và alert có thể nhóm lỗi. Exception message có thể thay đổi theo JDK hoặc thư viện; không nên dùng nguyên văn message làm machine-readable error code.

## 16. Bọc lỗi charset thành lỗi có ngữ cảnh

Ví dụ sau giữ nguyên cause và gắn vị trí record:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

final class RecordDecodeException extends Exception {
    private final DecodeContext context;
    private final DecodeStage stage;

    RecordDecodeException(
            DecodeContext context,
            DecodeStage stage,
            String message,
            Throwable cause) {
        super(message, cause);
        this.context = context;
        this.stage = stage;
    }

    DecodeContext context() {
        return context;
    }

    DecodeStage stage() {
        return stage;
    }
}

static String decodePayload(
        byte[] payload,
        DecodeContext context) throws RecordDecodeException {

    try {
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(payload))
                .toString();
    } catch (CharacterCodingException exception) {
        throw new RecordDecodeException(
                context,
                DecodeStage.CHARSET,
                "Payload không phải UTF-8 hợp lệ",
                exception);
    }
}
~~~

Ví dụ giả định format quy định UTF-8. Nếu charset được lưu trong header, hãy resolve từ allowlist charset ID đã định nghĩa; không truyền tên charset tùy ý từ payload vào decoder mà không kiểm tra.

## 17. Đừng gom mọi lỗi vào một catch rồi tiếp tục

Mẫu nguy hiểm:

~~~java
try {
    processRecord(record);
} catch (Exception ignored) {
    // Tiếp tục record kế tiếp.
}
~~~

Mẫu này xóa mất thông tin về loại lỗi, offset và trạng thái commit. Nó còn có thể bắt cả lỗi lập trình, lỗi cấu hình hoặc lỗi I/O rồi làm ứng dụng tiếp tục trong trạng thái sai.

Hãy bắt exception ở ranh giới có thể quyết định policy:

- CharacterCodingException: lỗi charset.
- Parser exception: lỗi cú pháp payload.
- UnsupportedSchemaException: reader chưa hỗ trợ version.
- ChecksumMismatchException: lỗi integrity.
- IOException: lỗi storage hoặc đọc file.
- DomainValidationException: dữ liệu parse được nhưng vi phạm quy tắc nghiệp vụ.

Nếu không thể xác định disposition an toàn, để lỗi lan lên caller hoặc dừng replay thay vì nuốt lỗi.

## 18. Sequence, offset và checkpoint

Checkpoint biểu thị vị trí mà ứng dụng tin rằng đã xử lý xong. Với record hợp lệ, checkpoint chỉ tiến sau khi trạng thái được áp dụng bền vững theo policy. Với record lỗi, checkpoint chỉ được tiến nếu đã có quyết định xử lý được ghi nhận bền vững.

Một checkpoint có thể lưu:

- Segment ID.
- Byte offset ngay sau record cuối cùng đã xử lý.
- Sequence cuối đã commit.
- Generation/manifest version.
- Reader/schema version.

Không chỉ lưu số record đã đọc; khi file có variable-length frames, offset là cần thiết để xác định vị trí byte. Khi segment rotate, checkpoint cần gắn với generation để tránh offset cũ bị áp dụng lên file khác.

Nếu record được quarantine và policy cho phép bỏ qua, audit marker phải ghi rõ sequence gap. Không cập nhật checkpoint như thể record đã được áp dụng thành công.

## 19. Retry và idempotency

Một lỗi có thể xảy ra sau khi record đã được áp dụng nhưng trước khi checkpoint được lưu. Khi restart, ứng dụng có thể đọc lại record. Vì vậy:

- Apply operation cần idempotent hoặc có transaction marker.
- Dùng record ID/sequence để phát hiện record đã áp dụng.
- Quarantine artifact dùng ID ổn định để retry không tạo bản sao không kiểm soát.
- Audit marker và checkpoint phải được commit theo protocol nhất quán.
- IOException sau commit có thể để caller không biết kết quả; tra cứu transaction ID trước khi áp dụng lại.

Retry không sửa được lỗi dữ liệu xác định. Đừng retry vô hạn malformed UTF-8 hoặc schema version không hỗ trợ; hãy chuyển sang quarantine/defer/stop policy.

## 20. Dữ liệu nén và mã hóa

Nếu payload được nén hoặc mã hóa, pipeline cần thứ tự và giới hạn rõ:

- Xác minh frame length trước khi cấp phát.
- Kiểm tra checksum hoặc authentication tag theo format.
- Giải mã mã hóa theo protocol; với authenticated encryption, chỉ sử dụng plaintext sau khi tag được xác minh.
- Giải nén với giới hạn output để chống dữ liệu nén phình lớn.
- Sau đó mới decode charset và parse payload.

Một authentication failure khác với charset failure. Không thử charset khác để “cứu” payload khi tag xác thực không hợp lệ. Không giải nén dữ liệu không tin cậy với giới hạn kích thước vô hạn.

## 21. Schema migration và sửa lỗi có kiểm soát

Nếu lỗi do schema version cũ/mới, hướng xử lý có thể là:

1. Nâng cấp reader để hỗ trợ version.
2. Dùng migration function có version rõ ràng.
3. Giữ raw record và chờ công cụ migration.
4. Từ chối mở store nếu version không tương thích và không có migration an toàn.

Migration nên đọc dữ liệu cũ, tạo dữ liệu mới trong generation khác, xác minh rồi publish theo quy trình commit. Không sửa trực tiếp raw record lỗi tại chỗ vì có thể làm mất bằng chứng và khiến backup không còn khớp.

Nếu khôi phục từ backup, ghi nhận nguồn backup, checkpoint và checksum. Sau restore, chạy integrity scan và kiểm tra record trước khi cho writer hoạt động.

## 22. Quan sát và cảnh báo

Một hệ thống bền vững nên theo dõi:

- Số decode failure theo stage và error code.
- Số record được quarantine, defer, retry hoặc skip-with-audit.
- Segment/offset/sequence của lỗi đầu tiên.
- Tỷ lệ lỗi theo schema/reader version.
- Số lần checksum mismatch và framing failure.
- Tuổi của quarantine backlog.
- Số lần recovery dừng vì unknown commit state.
- Checkpoint lag và sequence gap.

Alert nên phân biệt lỗi đơn lẻ trong một record không quan trọng với lỗi framing/checksum hàng loạt có thể chỉ ra storage corruption. Không gửi raw payload vào metrics label hoặc alert.

## 23. Runbook khi phát hiện record không giải mã được

1. Ghi lại store ID, segment, offset, sequence và reader version.
2. Xác định lỗi xảy ra ở framing, checksum, charset, syntax, schema hay domain.
3. Giữ raw frame nếu có thể đọc được boundary.
4. Kiểm tra cùng segment có lỗi lặp lại hay không.
5. So sánh checksum và byte với backup độc lập nếu có.
6. Xác định writer version đã tạo record và format version tương ứng.
7. Chọn stop, retry, quarantine, defer hoặc repair theo policy.
8. Không xóa raw evidence trước khi xác minh restore/repair.
9. Sau repair, replay từ checkpoint đã biết và kiểm tra sequence continuity.
10. Ghi nhận nguyên nhân gốc và thay đổi cần thiết trong writer/reader.

Nếu nhiều record liên tiếp hỏng, dừng luồng xử lý và kiểm tra thiết bị/filesystem, quá trình copy/restore, serializer và version tương thích. Không tiếp tục bỏ qua từng record để giảm số lỗi hiển thị.

## 24. Kiểm thử xử lý decode failure

Các test nên bao gồm:

1. UTF-8 hợp lệ và malformed tại đầu, giữa, cuối payload.
2. Byte sequence không hợp lệ được báo lỗi thay vì thay bằng U+FFFD.
3. Charset ID không được hỗ trợ.
4. Header/length bị cắt cụt và length vượt giới hạn.
5. Checksum sai trước khi parse.
6. Payload có UTF-8 hợp lệ nhưng syntax sai.
7. Syntax hợp lệ nhưng schema version không hỗ trợ.
8. Schema hợp lệ nhưng domain validation thất bại.
9. Unknown record type được defer hoặc xử lý theo policy.
10. Quarantine write/force/move thất bại; checkpoint không được tiến.
11. Crash sau quarantine publish nhưng trước audit/checkpoint; retry không tạo duplicate.
12. Crash sau apply nhưng trước checkpoint; replay không áp dụng trùng.
13. Reader không thể tiếp tục khi framing mất ranh giới.
14. Skip-with-audit tạo gap marker và trạng thái degraded rõ ràng.
15. Raw bytes trong quarantine khớp chính xác với frame nguồn.
16. Log/metrics không chứa payload nhạy cảm.

Test nên kiểm tra cả kết quả và side effect: checkpoint, journal, quarantine artifact, audit marker và trạng thái reader sau lỗi.

## 25. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng String constructor rồi tin mọi ký tự | Byte malformed có thể bị thay bằng U+FFFD | CharsetDecoder với REPORT |
| Đoán charset khi decode lỗi | Dữ liệu sai có thể trông hợp lệ | Charset phải do format quy định |
| Catch Exception rồi tiếp tục | Mất lỗi và tạo trạng thái thiếu dữ liệu | Phân loại exception và disposition |
| Chỉ kiểm tra syntax, bỏ checksum | Payload có thể đã bị thay đổi | Xác minh integrity trước parse |
| Coi unknown schema là corruption | Không tương thích version bị xử lý sai | Defer/migrate theo schema policy |
| Quarantine sau khi checkpoint tiến | Record có thể mất bằng chứng sau crash | Quarantine bền vững trước checkpoint |
| Retry vô hạn lỗi deterministic | Tốn tài nguyên và không tiến triển | Phân loại retryable/permanent |
| Bỏ record có sequence rồi áp dụng record sau | Trạng thái replay có thể sai | Dừng hoặc ghi gap theo policy |
| Ghi raw payload vào log | Rò rỉ dữ liệu nhạy cảm | Quarantine bảo vệ, log metadata đã redacted |
| Dựa vào checksum để chống giả mạo | Người sửa dữ liệu có thể tính lại checksum | MAC/chữ ký nếu cần authenticity |

## 26. Checklist triển khai

- [ ] Format quy định framing, byte order, charset và schema version.
- [ ] Kiểm tra length và giới hạn trước khi cấp phát.
- [ ] Kiểm tra checksum/authentication trước parse.
- [ ] Decode charset bằng chế độ REPORT.
- [ ] Phân loại lỗi theo stage và error code ổn định.
- [ ] Phân biệt I/O retryable với decode failure deterministic.
- [ ] Không catch rồi bỏ qua exception âm thầm.
- [ ] Có disposition rõ: stop, retry, quarantine, defer hoặc skip-with-audit.
- [ ] Chỉ tiếp tục khi boundary và sequence semantics còn đáng tin cậy.
- [ ] Lưu raw frame cùng offset/sequence/checksum trong quarantine được bảo vệ.
- [ ] Quarantine hoàn tất trước khi checkpoint tiến.
- [ ] Retry và recovery idempotent theo record/transaction ID.
- [ ] Có metrics, alert, retention và runbook.
- [ ] Kiểm thử malformed input, crash window, checkpoint và side effect.

## 27. Tự kiểm tra

1. Vì sao new String(bytes, UTF_8) không phù hợp để xác minh payload UTF-8 bền vững?
2. Framing failure khác charset failure ở khả năng tìm record kế tiếp như thế nào?
3. Vì sao checksum hợp lệ không chứng minh schema hoặc domain hợp lệ?
4. Unknown schema version nên được xử lý khác malformed byte ra sao?
5. Khi nào reader được phép tiếp tục sau một record lỗi?
6. Vì sao raw frame cần được lưu trước khi checkpoint tiến?
7. Điều gì có thể xảy ra nếu bỏ record N rồi áp dụng N+1 trong event log?
8. Retry phù hợp với loại lỗi nào và không phù hợp với loại lỗi nào?
9. Vì sao quarantine cần bảo vệ quyền truy cập và tránh log raw payload?
10. Những trạng thái nào cần kiểm tra sau khi repair hoặc restore backup?

Không giải mã được phải trở thành một kết quả có thể quan sát và xử lý, không phải một exception bị nuốt. Reader cần xác minh framing và integrity, dùng charset/schema đã khai báo, phân loại lỗi theo stage rồi chọn stop, retry, quarantine, defer hoặc skip-with-audit theo policy. Giữ raw bytes và chỉ tiến checkpoint sau khi quyết định đã được ghi nhận bền vững giúp hệ thống có thể điều tra, repair và replay mà không làm mất dấu dữ liệu lỗi.
