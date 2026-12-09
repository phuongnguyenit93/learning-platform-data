# Xử lý đổi tên, đổi kiểu và loại bỏ trường

Định dạng record của một kho dữ liệu dạng tệp thường sống lâu hơn một phiên bản ứng dụng. Qua thời gian, mô hình nghiệp vụ thay đổi: tên trường không còn phù hợp, kiểu dữ liệu cũ không đủ phạm vi, hoặc một trường không còn được sử dụng. Nếu thay đổi schema mà không có quy tắc tương thích, reader mới có thể không đọc được dữ liệu cũ; reader cũ có thể hiểu sai dữ liệu mới; quá trình migration có thể làm mất thông tin hoặc để các file trong cùng kho ở nhiều trạng thái khác nhau.

Quản lý phiên bản dữ liệu (data versioning) xác định cách một record được ghi, nhận diện, đọc và chuyển đổi qua nhiều phiên bản schema. Đổi tên, đổi kiểu và loại bỏ trường cần có kế hoạch tương thích cho reader/writer, quy tắc migration, cách xử lý dữ liệu chưa chuyển đổi và điểm công bố phiên bản mới.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, schema evolution phải phối hợp với framing, record format, append-only log, index, snapshot, atomic replace, checksum và crash recovery. Bài học này tập trung vào thay đổi cấu trúc record mà vẫn giữ dữ liệu cũ có thể đọc được và tránh mất dữ liệu khi migration bị gián đoạn.

## 1. Schema là hợp đồng lưu trữ

Schema mô tả cấu trúc và ý nghĩa của dữ liệu được serialize:

- Tên hoặc ID của trường.
- Kiểu dữ liệu và phạm vi giá trị.
- Trường bắt buộc, tùy chọn hoặc nullable.
- Giá trị mặc định và ý nghĩa khi thiếu trường.
- Định dạng văn bản, byte order và charset.
- Quy tắc enum, timestamp, tiền tệ và số thập phân.
- Phiên bản schema và cách chuyển đổi từ phiên bản trước.

Ví dụ một record khách hàng:

~~~json
{
  "schemaVersion": 1,
  "customerId": 42,
  "customerName": "Nguyen An",
  "age": 31,
  "legacyStatus": "ACTIVE"
}
~~~

Sau một thời gian, mô hình mới có thể dùng displayName thay customerName, customerId dạng chuỗi để hỗ trợ ID có chữ, và statusCode thay legacyStatus. Những thay đổi này không chỉ là đổi tên biến trong Java. Dữ liệu cũ trên đĩa vẫn mang schema cũ và phải được diễn giải theo đúng hợp đồng tại thời điểm ghi.

## 2. Phiên bản schema phải được lưu cùng dữ liệu

Reader cần biết record được mã hóa theo schema nào. Có thể đặt version ở header của mỗi record:

~~~text
magic          : 4 bytes
formatVersion  : 2 bytes
schemaVersion  : 2 bytes
recordLength   : 4 bytes
sequence       : 8 bytes
payload        : N bytes
checksum       : 4 bytes
~~~

Nếu một tệp chỉ chứa một schema version duy nhất, version có thể nằm ở header tệp. Với append-only log có thể chứa record được ghi ở nhiều thời điểm, version theo từng record thường linh hoạt hơn. Nếu dùng cả version ở file header và record header, phải quy định quan hệ giữa hai giá trị và cách xử lý khi không khớp.

Không suy schema version từ tên file, thời gian sửa đổi, phiên bản ứng dụng đang chạy hoặc số thứ tự thư mục. Version là metadata dữ liệu và phải được lưu trong format có kiểm tra integrity.

Phân biệt:

| Version | Vai trò |
|---|---|
| File format version | Cách đọc framing, header, checksum và byte layout |
| Schema version | Cấu trúc và ý nghĩa của payload |
| Application version | Phiên bản chương trình tạo hoặc đọc dữ liệu |
| Generation | Thế hệ snapshot/segment/index đã được công bố |

Một application version mới có thể vẫn đọc schema version cũ; một schema version mới có thể được ghi bởi nhiều application build khác nhau. Không gộp các khái niệm này thành một số duy nhất nếu vòng đời của chúng khác nhau.

## 3. Nguyên tắc thay đổi schema an toàn

Một thay đổi schema an toàn nên tuân theo các nguyên tắc:

1. Không thay đổi ý nghĩa của trường hiện hữu mà không tăng version hoặc có migration rõ ràng.
2. Reader mới phải đọc được các version còn nằm trong retention.
3. Writer chỉ phát dữ liệu mà các reader đang được phép chạy có thể xử lý.
4. Không bỏ field hoặc byte chưa hiểu nếu format yêu cầu bảo toàn chúng.
5. Chuyển đổi kiểu phải kiểm tra overflow, precision, null và giá trị không hợp lệ.
6. Migration phải có checkpoint, log lỗi và khả năng chạy lại.
7. Chỉ loại bỏ trường sau khi mọi writer/reader cần trường đó đã được nâng cấp.
8. Giữ backup có thể restore trước khi thực hiện migration phá hủy.

Một cách triển khai thường dùng là expand–migrate–contract:

~~~text
EXPAND
  Reader hỗ trợ cả schema cũ và mới
  Writer bắt đầu ghi dạng mới hoặc ghi song song theo policy
       |
       v
MIGRATE
  Backfill record cũ
  Xác minh số lượng, checksum và ý nghĩa dữ liệu
       |
       v
CONTRACT
  Ngừng ghi/đọc trường cũ
  Loại bỏ field cũ sau thời gian tương thích
~~~

Không rút ngắn các pha chỉ vì ứng dụng mới đã được deploy. File dữ liệu có thể tồn tại nhiều năm và được đọc bởi công cụ backup, repair hoặc phiên bản ứng dụng cũ được khởi chạy lại.

## 4. Đổi tên trường: tên mới không tự thay thế tên cũ

Giả sử schema v1 có customerName và schema v2 đổi thành displayName. Nếu reader v2 chỉ tìm displayName, nó sẽ không đọc được record v1. Nếu writer v2 chỉ ghi displayName trong khi một reader cũ vẫn cần customerName, quá trình rolling upgrade có thể gây lỗi.

Một lộ trình an toàn:

1. Định nghĩa displayName là trường mới, giữ customerName trong schema tương thích.
2. Nâng reader để ưu tiên displayName và fallback sang customerName khi đọc v1.
3. Nếu cần chạy đồng thời reader cũ, writer chỉ ghi cả hai trường khi reader cũ chấp nhận field chưa biết và schema version vẫn nằm trong phạm vi nó hỗ trợ. Nếu reader cũ strict hoặc từ chối schema version mới, giữ writer cũ cho đến khi reader cũ được rút khỏi hệ thống; không thể làm reader tương thích chỉ bằng cách thêm alias.
4. Backfill record cũ để tạo displayName.
5. Đo số record còn thiếu displayName và số reader/writer còn phụ thuộc customerName.
6. Ngừng ghi customerName sau khi không còn consumer cũ.
7. Loại customerName khỏi schema ở version sau khi dữ liệu, backup và tool vận hành không còn cần nó.

Không giữ hai trường mãi mãi nếu chúng có thể lệch nhau. Cần quy định trường nào là canonical trong từng schema version và xử lý khi cả hai cùng tồn tại nhưng khác giá trị.

## 5. Ví dụ đọc tên mới và fallback tên cũ

Ví dụ pseudo-code Java cho một map đã parse từ JSON:

~~~java
import java.util.Map;
import java.util.Objects;

static String readDisplayName(Map<String, Object> fields) {
    Objects.requireNonNull(fields, "fields");

    Object newValue = fields.get("displayName");
    Object oldValue = fields.get("customerName");

    if (newValue != null && oldValue != null
            && !newValue.equals(oldValue)) {
        throw new IllegalArgumentException(
                "displayName và customerName không nhất quán");
    }

    Object selected = newValue != null ? newValue : oldValue;
    if (!(selected instanceof String value) || value.isBlank()) {
        throw new IllegalArgumentException("Tên khách hàng không hợp lệ");
    }
    return value;
}
~~~

Đây là phần xử lý sau parse, không phải JSON parser hoàn chỉnh. Pattern matching trong instanceof yêu cầu Java 16 trở lên. Nếu format cho phép giá trị null tường minh, cần phân biệt field vắng mặt với field có giá trị null; Map.get đơn thuần không phân biệt hai trường hợp này. Việc ghi cả hai alias chỉ an toàn nếu reader cũ chấp nhận field mới và không từ chối schema version hoặc payload có field lạ.

## 6. Đổi kiểu dữ liệu là thay đổi có rủi ro cao

Đổi kiểu không chỉ là ép kiểu trong code. Ví dụ:

| Kiểu cũ | Kiểu mới | Rủi ro |
|---|---|---|
| int | long | Overflow đã xảy ra trước khi migration; sign và range |
| long | String | Quy tắc biểu diễn, leading zero, locale |
| String | UUID | Dữ liệu cũ không đúng định dạng |
| float/double | BigDecimal | Mất precision đã xảy ra ở dữ liệu cũ |
| epoch seconds | ISO-8601 | Time zone, đơn vị và độ chính xác |
| enum text | numeric code | Code có thể thay đổi hoặc trùng |
| nullable | required | Record cũ thiếu trường |
| single value | collection | Thứ tự, duplicate và cách biểu diễn rỗng |

Trước khi chuyển đổi, định nghĩa rõ:

- Miền giá trị hợp lệ của kiểu cũ và kiểu mới.
- Cách xử lý null, missing, empty và default.
- Quy tắc làm tròn hoặc từ chối nếu độ chính xác không đủ.
- Quy tắc parse và canonical representation.
- Hành vi với giá trị cũ không hợp lệ.
- Có cần giữ giá trị gốc để audit hay rollback không.

Không dùng cast hoặc parse mặc định rồi bỏ qua exception. Một giá trị không chuyển đổi được phải được báo cáo và cách ly theo policy.

## 7. Ví dụ đổi int sang long có kiểm tra

Nếu schema cũ lưu số lượng trong int và schema mới dùng long, việc đọc giá trị cũ sang long là mở rộng miền biểu diễn:

~~~java
static long migrateQuantity(Object oldValue) {
    if (!(oldValue instanceof Integer value)) {
        throw new IllegalArgumentException(
                "quantity v1 phải là Integer");
    }
    return value.longValue();
}
~~~

Ví dụ trên giả định decoder schema v1 ánh xạ trường quantity thành Integer. Đổi từ int sang long không khôi phục được giá trị đã overflow trước khi ghi. Nếu writer cũ đã tính 2,147,483,648 trong int và kết quả bị tràn thành số âm, migration chỉ thấy số âm đã lưu. Cần kiểm tra domain và nguồn nghiệp vụ để sửa dữ liệu bị hỏng.

Nếu đổi long sang int, phải kiểm tra range trước:

~~~java
static int narrowToInt(long value) {
    if (value < Integer.MIN_VALUE || value > Integer.MAX_VALUE) {
        throw new ArithmeticException("Giá trị vượt miền int");
    }
    return (int) value;
}
~~~

Không ép kiểu trực tiếp khi dữ liệu có thể vượt miền đích.

## 8. Đổi số thực sang số thập phân chính xác

Nếu dữ liệu tiền tệ đang lưu double, chuyển sang BigDecimal không thể khôi phục chính xác giá trị thập phân ban đầu nếu binary floating-point đã làm tròn. Không dùng BigDecimal(double) rồi giả định đó là giá trị nghiệp vụ gốc.

Các lựa chọn:

- Nếu có nguồn chuẩn khác, dựng lại số tiền từ nguồn đó.
- Nếu nghiệp vụ đã quy định scale, chuyển qua biểu diễn chuỗi có kiểm soát và xác minh.
- Nếu format cũ lưu số nguyên đơn vị nhỏ nhất, giữ nguyên đơn vị và chuyển sang kiểu rộng hơn.
- Nếu không thể khôi phục chính xác, ghi nhận sai số hoặc từ chối migration để xử lý thủ công.

Ví dụ đọc chuỗi decimal:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

static BigDecimal parseMoney(String text) {
    BigDecimal amount = new BigDecimal(text);
    return amount.setScale(2, RoundingMode.UNNECESSARY);
}
~~~

UNNECESSARY khiến migration thất bại nếu giá trị có nhiều chữ số thập phân hơn scale được phép thay vì âm thầm làm tròn. Nếu nghiệp vụ cho phép rounding, phải chọn và ghi rõ rounding mode.

## 9. Đổi đơn vị và biểu diễn thời gian

Một trường thời gian có thể đổi từ epoch seconds sang epoch milliseconds hoặc ISO-8601. Sai đơn vị có thể tạo thời điểm lệch hàng nghìn lần. Hãy gắn đơn vị vào tên trường hoặc schema:

~~~text
createdAtEpochSeconds : long
createdAtEpochMillis  : long
createdAtIso8601      : string
~~~

Khi chuyển đổi:

- Kiểm tra giá trị trong miền thời gian hợp lệ của ứng dụng.
- Không nhân seconds với 1000 nếu có nguy cơ overflow.
- Quy định UTC hay offset/time zone.
- Xác định có giữ nanoseconds hay chỉ milliseconds.
- Kiểm tra dữ liệu null hoặc sentinel cũ.

Ví dụ:

~~~java
static long secondsToMillis(long seconds) {
    return Math.multiplyExact(seconds, 1_000L);
}
~~~

Math.multiplyExact ném ArithmeticException khi overflow, giúp migration không tạo timestamp sai mà không báo lỗi.

## 10. Loại bỏ trường: ngừng dùng trước, xóa sau

Một trường không còn xuất hiện trong model Java vẫn có thể tồn tại trong file, backup hoặc record cũ. Loại bỏ an toàn cần nhiều bước:

1. Đánh dấu field là deprecated trong schema và tài liệu.
2. Ngừng dùng field trong logic nghiệp vụ mới.
3. Nâng reader để không còn phụ thuộc field, nhưng vẫn đọc được version cũ.
4. Nâng writer để ngừng ghi field hoặc ghi trạng thái chuyển tiếp theo policy.
5. Backfill/normalize record cũ nếu cần.
6. Xác minh không còn tool, backup restore path hoặc consumer nào yêu cầu field.
7. Tăng schema version và loại field khỏi schema mới.
8. Chỉ loại byte vật lý khi migration, retention và backup policy cho phép.

Loại field khỏi object model và xóa byte khỏi tệp là hai việc khác nhau. Nếu file là append-only log, không sửa record cũ tại chỗ; có thể ghi record mới hoặc compact sang generation mới.

## 11. Field vắng mặt, null và default không giống nhau

Ba trạng thái này có thể mang ý nghĩa khác nhau:

| Trạng thái | Ví dụ | Ý nghĩa có thể có |
|---|---|---|
| Missing | Không có key displayName | Writer cũ chưa biết field |
| Null | displayName: null | Writer biết field nhưng không có giá trị |
| Default | displayName: "" hoặc 0 | Giá trị được đặt theo quy tắc schema |

Nếu migration tự thay missing và null bằng cùng một default, có thể làm mất ý nghĩa nghiệp vụ. Hãy định nghĩa default theo version và ghi rõ nó là default lúc đọc hay giá trị được materialize khi migration.

Default lúc đọc không nhất thiết cần ghi lại file. Materialize default là thay đổi dữ liệu, cần migration và commit như mọi thay đổi khác.

## 12. Thay đổi enum và mã trạng thái

Enum thường được lưu dưới dạng tên hoặc mã:

~~~json
{
  "status": "IN_PROGRESS"
}
~~~

Đổi tên enum hoặc tái sử dụng numeric code có thể khiến reader cũ diễn giải sai. Quy tắc an toàn:

- Không tái sử dụng code đã phát hành cho một ý nghĩa khác.
- Giữ mapping alias cho enum cũ trong thời gian tương thích.
- Unknown enum value phải có policy: preserve, defer hoặc reject.
- Không tự chuyển mọi giá trị lạ thành UNKNOWN nếu điều đó làm mất ý nghĩa nghiệp vụ.
- Nếu enum có trạng thái terminal/non-terminal, migration phải giữ đúng chuyển trạng thái.

## 13. Bảo toàn field chưa biết

Một reader trung gian có thể đọc schema mới hơn nhưng không hiểu một số field. Nếu nó đọc rồi serialize lại chỉ các field đã biết, field lạ sẽ biến mất.

Với format cần forward compatibility, cân nhắc:

- TLV (type-length-value) hoặc field ID để reader nhận biết boundary.
- Lưu raw bytes của unknown field.
- Giữ extension map trong model.
- Chỉ rewrite record khi serializer có thể round-trip unknown fields.

Ví dụ khung TLV:

~~~text
fieldId: 2 bytes
wireType: 1 byte
length: 4 bytes
value: N bytes
~~~

Reader không biết field ID vẫn có thể bỏ qua đúng length khi chỉ cần đọc, hoặc giữ nguyên raw TLV khi cần ghi lại. Điều này chỉ an toàn khi length và framing đã được xác minh.

## 14. Compatibility giữa reader và writer

Phải kiểm tra cả hai hướng tương thích:

- **Backward compatibility:** reader mới đọc được dữ liệu cũ.
- **Forward compatibility:** reader cũ xử lý được dữ liệu mới trong phạm vi protocol cho phép.
- **Writer compatibility:** writer mới không tạo dữ liệu mà reader đang chạy không thể hiểu.

Ma trận ví dụ:

| Reader | Data v1 | Data v2 |
|---|---|---|
| Reader v1 | Đọc được | Có thể không đọc được nếu field/kiểu mới bắt buộc |
| Reader v2 | Đọc được qua fallback/migration | Đọc được |

Không nên bật writer v2 ngay khi một instance reader v2 đã chạy. Trong hệ thống nhiều instance, cần biết phiên bản reader cũ còn hoạt động hay không. Nếu reader v1 vẫn có thể mở store, writer phải tiếp tục phát format mà v1 hỗ trợ hoặc ngăn phiên bản cũ khởi động.

## 15. Expand–migrate–contract cho đổi tên field

Ví dụ đổi customerName thành displayName:

**Expand**

- Reader mới đọc displayName trước, fallback customerName.
- Writer có thể ghi cả hai trường trong giai đoạn chuyển tiếp.
- Nếu cả hai tồn tại nhưng khác nhau, phát lỗi consistency thay vì chọn ngẫu nhiên.

**Migrate**

- Duyệt record v1 theo checkpoint.
- Ghi displayName từ customerName.
- Xác minh số record, checksum và nội dung.
- Ghi migration progress bền vững để có thể tiếp tục sau crash.

**Contract**

- Xác nhận không còn reader/writer cần customerName.
- Ngừng ghi customerName.
- Chuyển schema version.
- Loại field cũ trong generation mới hoặc khi compaction.

Nếu writer tạm ghi hai field, phải quy định field nào có thẩm quyền. Một writer lỗi có thể ghi hai giá trị khác nhau; reader cần phát hiện và cách ly trường hợp đó.

## 16. Migration dữ liệu: lazy hay eager?

Có hai cách phổ biến:

| Cách | Mô tả | Ưu điểm | Rủi ro |
|---|---|---|---|
| Lazy migration | Chuyển record khi được đọc hoặc cập nhật | Phân tán chi phí, không cần quét toàn bộ ngay | Dữ liệu nhiều version tồn tại lâu; reader phức tạp |
| Eager migration | Quét và chuyển toàn bộ record theo batch | Sau migration, schema đồng nhất hơn | Tốn I/O, cần checkpoint, có thể kéo dài |

Lazy migration phù hợp khi dữ liệu cũ ít được truy cập và reader có thể hỗ trợ nhiều version. Eager migration phù hợp khi cần loại bỏ version cũ hoặc thay đổi layout lớn. Có thể kết hợp cả hai: eager cho dữ liệu nóng, lazy cho archive.

## 17. Thiết kế migration có checkpoint

Migration batch cần ghi nhận tiến độ:

~~~text
migrationId: rename-customer-name-v2
sourceSchema: 1
targetSchema: 2
lastCommittedKey: customer-009812
processed: 9812
failed: 3
state: RUNNING
~~~

Checkpoint nên gắn với key/sequence ổn định, không chỉ dựa vào vị trí byte nếu compaction có thể thay đổi offset. Mỗi batch phải idempotent: chạy lại batch đã commit không tạo record trùng hoặc ghi đè dữ liệu mới hơn.

Đối với append-only log, migration có thể ghi record mới với schema version mới và một migration sequence. Với segment-based store, có thể tạo generation mới, xác minh rồi publish manifest. Không sửa byte cũ tại chỗ nếu điều đó làm mất khả năng recovery.

## 18. Ví dụ dispatcher theo schema version

Một reader có thể chọn decoder/migration theo version:

~~~java
import java.io.IOException;

record StoredPayload(int schemaVersion, byte[] payload) {}

interface PayloadDecoder<T> {
    T decode(byte[] payload) throws IOException;
}

final class VersionedReader<T> {
    private final PayloadDecoder<T> v1;
    private final PayloadDecoder<T> v2;

    VersionedReader(
            PayloadDecoder<T> v1,
            PayloadDecoder<T> v2) {
        this.v1 = v1;
        this.v2 = v2;
    }

    T read(StoredPayload stored) throws IOException {
        return switch (stored.schemaVersion()) {
            case 1 -> v1.decode(stored.payload());
            case 2 -> v2.decode(stored.payload());
            default -> throw new IOException(
                    "Schema version không được hỗ trợ: "
                            + stored.schemaVersion());
        };
    }
}
~~~

Ví dụ dùng record và switch expression, yêu cầu Java 17 trở lên. Decoder v1 và v2 nên có kiểm tra length, charset, checksum ở lớp framing trước khi parse payload. Không dùng decoder v2 để đoán dữ liệu v1 nếu không có migration được định nghĩa.

## 19. Ví dụ migration có kiểm tra và không ghi đè nguồn

Migration nên tạo output mới, xác minh rồi mới công bố. Mẫu dưới đây minh họa kiểm tra version và gọi hàm chuyển đổi; phần ghi tệp được giao cho publisher có durability policy:

~~~java
import java.io.IOException;
import java.util.Objects;

record MigrationResult(int sourceVersion, int targetVersion, byte[] payload) {}

interface SchemaMigration {
    MigrationResult migrate(StoredPayload source) throws IOException;
}

static MigrationResult migrateToV2(
        StoredPayload source,
        SchemaMigration migration) throws IOException {

    Objects.requireNonNull(source);
    Objects.requireNonNull(migration);

    if (source.schemaVersion() != 1) {
        throw new IOException("Migration này chỉ nhận schema v1");
    }

    MigrationResult result = migration.migrate(source);
    if (result.sourceVersion() != 1 || result.targetVersion() != 2) {
        throw new IOException("Migration trả về version không đúng");
    }
    if (result.payload() == null) {
        throw new IOException("Migration trả về payload null");
    }
    return result;
}
~~~

Migration function phải xác minh field cũ, chuyển đổi theo quy tắc đã định nghĩa và báo lỗi khi dữ liệu không thể chuyển. Publisher bên ngoài cần ghi temp, force, kiểm tra checksum, commit generation và cập nhật manifest. Không coi việc hàm migrate trả về thành công là dữ liệu đã được lưu bền vững.

## 20. Xử lý record không chuyển đổi được

Không phải mọi record cũ đều hợp lệ. Ví dụ một field numeric chứa chuỗi không phải số, một timestamp nằm ngoài miền, hoặc hai alias có giá trị mâu thuẫn.

Chính sách cần phân biệt:

- **Reject:** dừng migration nếu record ảnh hưởng tính đúng đắn của store.
- **Quarantine:** giữ raw record và metadata để điều tra.
- **Repair from source:** lấy lại giá trị từ nguồn độc lập đã xác minh.
- **Defer:** giữ record cũ và đánh dấu migration chưa hoàn tất.
- **Skip with audit:** chỉ khi nghiệp vụ cho phép và có ghi nhận rõ record bị bỏ qua.

Không thay giá trị không parse được bằng 0, chuỗi rỗng hoặc null một cách tự động. Default sai có thể hợp lệ về cú pháp nhưng làm thay đổi ý nghĩa nghiệp vụ.

## 21. Xác minh migration

Sau mỗi batch hoặc generation, cần kiểm tra:

- Số record nguồn, số record đã chuyển, số record lỗi và số record bị quarantine.
- Tất cả record đích có schema version mong muốn.
- Key và sequence không bị mất hoặc trùng.
- Giá trị nghiệp vụ quan trọng giữ nguyên theo quy tắc chuyển đổi.
- Checksum và framing của record đích hợp lệ.
- Unknown fields được giữ nếu protocol yêu cầu.
- Index trỏ đúng location mới.
- Snapshot/manifest ghi đúng generation và checkpoint.
- Có thể đọc lại dữ liệu đích bằng reader mới.

Với thay đổi kiểu dữ liệu, cần kiểm tra min/max, null count, precision/scale, số giá trị overflow và số giá trị bị từ chối. Đối với đổi tên, so sánh giá trị canonical trước/sau theo key.

## 22. Rollback và backup trước migration

Migration có thể khó đảo ngược, đặc biệt khi loại field hoặc giảm độ chính xác. Trước khi chạy:

1. Tạo backup độc lập và kiểm tra checksum.
2. Thử restore vào môi trường tách biệt.
3. Ghi schema version, application version và checkpoint.
4. Xác định migration có thể chạy ngược hay chỉ có thể restore.
5. Giữ source generation đến khi target generation được xác minh và retention cho phép.

Một migration rename thường có thể đảo ngược nếu giá trị cũ được giữ. Chuyển long sang int có thể mất dữ liệu nếu đã loại các giá trị ngoài range. Chuyển double sang decimal có thể không khôi phục được precision ban đầu. Không tuyên bố rollback khả thi nếu thông tin đã bị loại bỏ.

## 23. Loại byte cũ khỏi append-only log

Append-only log không sửa record cũ tại chỗ. Khi loại field:

- Writer mới ngừng ghi field cũ sau giai đoạn tương thích.
- Reader mới vẫn có thể đọc record cũ.
- Compaction tạo segment mới chỉ chứa schema được hỗ trợ hoặc giữ nguyên schema version theo policy.
- Snapshot ghi checkpoint và schema version của trạng thái.
- Segment cũ chỉ được xóa khi reader, backup và recovery không còn phụ thuộc.

Nếu yêu cầu audit cần lịch sử nguyên gốc, có thể giữ raw event cũ dù projection hiện tại đã loại field. Việc xóa field khỏi read model không đồng nghĩa xóa lịch sử lưu trữ.

## 24. Quản lý version trong index và manifest

Index hoặc manifest cũng có schema riêng. Nếu thay cấu trúc index, phải version nó độc lập với record payload:

~~~json
{
  "manifestVersion": 3,
  "generation": 18,
  "recordSchemaMin": 1,
  "recordSchemaMax": 4,
  "checkpointSequence": 92000
}
~~~

Reader cần biết manifest version được hỗ trợ và dừng rõ ràng nếu version không tương thích. Không đọc manifest mới bằng parser cũ rồi bỏ field chưa biết nếu field đó ảnh hưởng đến cách chọn segment hoặc checkpoint.

Khi index có thể rebuild từ log, cần lưu version và checkpoint của index snapshot. Index cũ có thể bị bỏ và dựng lại bằng reader hiểu schema mới, miễn là dữ liệu nguồn còn đủ.

## 25. Theo dõi và vận hành schema evolution

Nên quan sát:

- Số record theo schema version.
- Tỷ lệ read fallback từ field cũ sang field mới.
- Số record còn thiếu field mới.
- Số writer/reader theo application version.
- Migration progress, throughput và checkpoint.
- Số conversion failure, overflow và quarantine.
- Số record có cả alias nhưng giá trị khác nhau.
- Số segment/backup còn phụ thuộc schema cũ.

Chỉ bắt đầu contract khi số liệu chứng minh không còn consumer cần trường cũ và mọi nguồn dữ liệu trong retention đã được xử lý. Một đợt deploy thành công không đủ để chứng minh toàn bộ kho đã chuyển version.

## 26. Kiểm thử đổi tên, đổi kiểu và loại bỏ trường

Các test nên bao gồm:

1. Reader mới đọc record cũ có field name cũ.
2. Reader cũ gặp record mới trong từng giai đoạn rollout.
3. Hai alias cùng tồn tại và có cùng giá trị.
4. Hai alias cùng tồn tại nhưng khác giá trị.
5. Field mới missing, null, empty và default.
6. int sang long với min/max và giá trị đã overflow ở writer cũ.
7. long sang int trong range và ngoài range.
8. Decimal với scale hợp lệ và scale vượt giới hạn.
9. Timestamp seconds/millis và overflow khi nhân.
10. Unknown enum value và numeric code cũ.
11. Unknown field được preserve qua read/write round-trip.
12. Migration crash giữa các batch và tiếp tục từ checkpoint.
13. Migration chạy lại không tạo duplicate.
14. Record không chuyển đổi được được quarantine, không tự thay bằng default.
15. Snapshot/manifest publish crash trước và sau commit.
16. Restore backup trước migration và đọc bằng reader cũ.
17. Compaction loại byte cũ nhưng vẫn giữ record cần cho backup/audit.
18. Index và manifest version không tương thích được phát hiện rõ.

Test nên dùng dữ liệu biên và record thực tế đã được ẩn thông tin nhạy cảm. Kiểm tra cả nội dung, sequence, checksum, checkpoint, index và khả năng restore.

## 27. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Đổi tên field trực tiếp trong model và serializer | Reader cũ không tìm thấy field | Alias/fallback và expand–migrate–contract |
| Đổi kiểu bằng cast | Overflow hoặc mất precision | Kiểm tra miền giá trị và conversion policy |
| Dùng default cho mọi field missing/null | Thay đổi ý nghĩa dữ liệu | Phân biệt missing, null và default |
| Xóa field trước khi nâng mọi reader | Consumer cũ thất bại | Theo dõi reader/writer và retention |
| Reader trung gian bỏ unknown fields khi rewrite | Mất dữ liệu do version mới thêm | Preserve raw unknown fields hoặc không rewrite |
| Chọn schema bằng application version | Đọc nhầm record cũ/mới | Lưu schema version trong format |
| Migration không có checkpoint | Crash phải chạy lại toàn bộ hoặc sai dữ liệu | Batch idempotent và progress bền vững |
| Công bố generation trước khi verify | Reader nhận dữ liệu lỗi | Verify, force và commit trước publish |
| Xóa source ngay sau migration | Không thể rollback/repair | Giữ backup và source generation theo retention |
| Coi rename field là xóa byte cũ | Backup/log vẫn chứa dữ liệu cũ | Tách logical removal khỏi physical reclamation |

## 28. Checklist triển khai

- [ ] Record/file format lưu schema version rõ ràng.
- [ ] Phân biệt format version, schema version, application version và generation.
- [ ] Có reader hỗ trợ các version còn trong retention.
- [ ] Đổi tên bằng alias/fallback trước khi loại tên cũ.
- [ ] Quy định canonical field khi alias cùng tồn tại.
- [ ] Đổi kiểu với range, precision, unit, null và default được định nghĩa.
- [ ] Không âm thầm ép kiểu hoặc thay dữ liệu lỗi bằng default.
- [ ] Loại field theo expand–migrate–contract.
- [ ] Giữ unknown fields nếu reader có thể rewrite record.
- [ ] Migration có ID, checkpoint, audit và idempotency.
- [ ] Backup độc lập và restore test trước migration phá hủy.
- [ ] Verify dữ liệu đích trước khi publish generation.
- [ ] Giữ source generation đến khi rollback/retention không còn cần.
- [ ] Kiểm thử reader/writer compatibility và crash windows.
- [ ] Theo dõi số record còn dùng schema/field cũ trước contract.

## 29. Tự kiểm tra

1. Vì sao schema version phải được lưu trong record hoặc file header?
2. File format version khác schema version như thế nào?
3. Lộ trình expand–migrate–contract giải quyết rủi ro gì khi đổi tên field?
4. Vì sao đổi long sang int cần kiểm tra range trước khi cast?
5. Vì sao BigDecimal(double) không khôi phục chính xác giá trị decimal gốc?
6. Missing, null và default khác nhau ra sao?
7. Khi nào reader phải preserve unknown field?
8. Vì sao không nên loại bỏ field ngay khi model Java không còn dùng nó?
9. Migration checkpoint và idempotency giúp xử lý crash như thế nào?
10. Khi nào có thể loại byte cũ khỏi append-only log hoặc segment?

Đổi tên, đổi kiểu và loại bỏ trường là thay đổi hợp đồng dữ liệu đã được lưu trên đĩa. Hãy version schema rõ ràng, duy trì reader tương thích, chuyển đổi có kiểm tra và dùng expand–migrate–contract để phối hợp writer, reader và dữ liệu tồn tại lâu dài. Chỉ công bố generation mới sau khi migration được xác minh; giữ backup và source generation cho đến khi rollback, reader và retention không còn phụ thuộc. Cách làm này giúp ứng dụng tiến hóa mô hình dữ liệu mà không diễn giải sai hoặc âm thầm làm mất record cũ.
