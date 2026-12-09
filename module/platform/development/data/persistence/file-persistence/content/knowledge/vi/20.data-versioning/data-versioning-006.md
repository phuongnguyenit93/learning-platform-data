# Thiết kế bộ đọc hỗ trợ nhiều phiên bản dữ liệu

Ứng dụng lưu trữ dữ liệu bằng tệp thường sống lâu hơn một phiên bản phần mềm. Sau nhiều lần phát hành, cùng một storage root có thể chứa snapshot cũ, journal được ghi bởi phiên bản writer mới hơn, index được tạo theo layout trước đó hoặc backup từ một release đã ngừng hỗ trợ. Nếu reader chỉ hiểu một schema duy nhất, việc nâng cấp ứng dụng có thể khiến dữ liệu cũ không đọc được; nếu reader cố đoán format hoặc tự bỏ qua mọi trường lạ, nó có thể diễn giải sai dữ liệu mà không phát hiện.

Một bộ đọc đa phiên bản (multi-version reader) cần nhận diện rõ phiên bản của container/file và schema của từng record, chọn parser tương ứng, chuyển dữ liệu cũ sang model nội bộ bằng quy tắc có kiểm soát, rồi xác minh các invariant trước khi sử dụng. Thiết kế này giúp ứng dụng Java tiếp tục đọc dữ liệu đã ghi bởi những phiên bản trước, hỗ trợ nâng cấp từng bước và phục hồi từ backup mà không phụ thuộc vào việc mọi file được ghi cùng một thời điểm.

## 1. Vì sao reader cần hỗ trợ nhiều phiên bản?

Giả sử ứng dụng có các bản phát hành:

- Release 1 lưu tài khoản với trường số dư là số nguyên.
- Release 2 bổ sung currency và chuyển cách biểu diễn số tiền sang đơn vị nhỏ nhất.
- Release 3 bổ sung trạng thái khóa tài khoản và thay đổi cách lưu timestamp.

Storage có thể còn file được tạo từ release 1 trong khi writer hiện tại đã ghi record theo release 3. Reader phải đọc được cả hai dạng và chuyển chúng về cùng một model nội bộ trước khi service sử dụng.

Các nguyên nhân phổ biến khiến nhiều version cùng tồn tại:

- Dữ liệu được giữ qua nhiều lần nâng cấp phần mềm.
- Journal append liên tục nên record cũ không được rewrite ngay.
- Snapshot được tạo ở một thời điểm, index được rebuild ở thời điểm khác.
- Backup và restore đưa một generation cũ trở lại.
- Nhiều process được nâng cấp rolling, nên writer và reader tạm thời chạy các phiên bản khác nhau.
- Một phần dữ liệu được migrate theo nhu cầu, phần còn lại vẫn giữ schema cũ.

Mục tiêu không phải làm cho mọi reader đọc được mọi định dạng từng tồn tại. Mục tiêu là xác định chính xác tập version được hỗ trợ, từ chối rõ ràng version không thể diễn giải an toàn và có lộ trình migration cho dữ liệu cần tiếp tục sử dụng.

## 2. Phân biệt các loại version

Không nên dùng một trường version duy nhất để đại diện cho mọi thứ. Các phần của storage có thể thay đổi độc lập.

| Loại version | Phạm vi | Ví dụ thay đổi |
|---|---|---|
| File/container format version | Header, framing, length encoding, compression, encryption, checksum layout. | Chuyển từ header cố định sang header có extension. |
| Record schema version | Các field và ý nghĩa payload của một loại record. | Thêm currency hoặc đổi cách biểu diễn amount. |
| Event type version | Payload/semantics của một event cụ thể. | Event chuyển tiền bổ sung fee breakdown. |
| Snapshot format/schema version | Cách serialize state checkpoint. | Thêm metadata dedup hoặc index checkpoint. |
| Index format version | Cấu trúc page, tree, hash bucket và offset encoding. | Chuyển từ index tuyến tính sang B-tree. |
| Manifest version | Cách mô tả generation và file references. | Bổ sung checksum hoặc parent generation. |
| Writer software version | Phiên bản ứng dụng đã ghi file, phục vụ chẩn đoán. | Build/release ID. |

Writer software version không thay thế schema version. Hai build khác nhau có thể ghi cùng schema; ngược lại, cùng một build có thể ghi nhiều schema version trong thời gian migration.

### 2.1. File format version khác record schema version

File format version cho reader biết cách tìm record boundary và giải mã phần container. Record schema version cho biết cách diễn giải payload sau khi đã đọc được record.

Ví dụ, một file có thể dùng:

~~~text
Container format: 2
Record schema:    1, 2, 3 (tùy từng record)
Index format:     4
Writer build:     2026.12.09
~~~

Reader phải hiểu container format 2 trước khi có thể đọc record. Sau đó, nó dispatch từng payload đến parser schema tương ứng. Nếu container format không được hỗ trợ, không thể tìm payload boundary an toàn để thử parser schema.

### 2.2. Version phải gắn với đúng phạm vi

Nếu mỗi record có thể có schema khác nhau, version cần nằm trong envelope của record. Nếu cả file chỉ có một schema duy nhất, version ở file header có thể đủ, nhưng phải ghi rõ quy tắc đó. Không suy ra schema từ tên file, thư mục, timestamp hoặc phiên bản ứng dụng đang chạy.

## 3. Thiết kế envelope ổn định để reader nhận diện version

Reader đa phiên bản cần một phần header nhỏ, ổn định qua các thế hệ format. Header này phải chứa đủ thông tin để chọn parser và kiểm tra giới hạn trước khi cấp phát.

Một envelope khái niệm có thể gồm:

~~~text
magic
containerFormatVersion
headerLength
recordType
recordSchemaVersion
flags
payloadLength
sequence
transactionId
payload
checksum
~~~

Ý nghĩa:

- **magic:** nhận diện loại file/record.
- **containerFormatVersion:** chọn parser container.
- **headerLength:** cho phép header mở rộng mà vẫn giữ phần prefix ổn định.
- **recordType:** xác định loại payload.
- **recordSchemaVersion:** chọn parser schema.
- **flags:** mô tả feature như compression hoặc encryption theo format đã định nghĩa.
- **payloadLength:** xác định byte boundary và giới hạn đọc.
- **sequence/transactionId:** hỗ trợ ordering, idempotency và recovery nếu record thuộc journal.
- **checksum:** phát hiện byte bị thay đổi hoặc ghi thiếu theo phạm vi checksum đã định nghĩa.

Reader phải kiểm tra magic, version, header length và payload length trước khi tạo buffer. Không thử lần lượt mọi parser cho đến khi một parser không ném exception; cách đó dễ chấp nhận nhầm dữ liệu sai format.

### 3.1. Header prefix cần ổn định

Một thiết kế hữu ích là giữ một prefix có kích thước cố định chứa magic, container version và header length. Các field mở rộng nằm sau prefix và được đọc theo header length. Reader cũ có thể bỏ qua phần extension nếu format quy định extension là length-delimited và không làm thay đổi semantics bắt buộc.

Nếu một thay đổi làm thay đổi cách đọc length, byte order, compression hoặc checksum, đó thường là thay đổi container format. Không chỉ tăng record schema version rồi mong parser cũ vẫn tìm đúng record boundary.

### 3.2. Feature flags không phải cách né versioning

Feature flag có thể mô tả tính năng tùy chọn trong cùng format, nhưng phải có quy tắc:

- Bit nào được định nghĩa trong version nào.
- Reader gặp bit không biết phải từ chối hay có thể bỏ qua.
- Feature có làm thay đổi cách parse payload hay không.
- Feature có bắt buộc để hiểu semantics nghiệp vụ hay không.

Nếu bit lạ làm thay đổi cách giải mã payload hoặc kết quả nghiệp vụ, reader phải fail closed. Chỉ bỏ qua flag được định nghĩa rõ là không ảnh hưởng đến phần dữ liệu reader cần xử lý.

## 4. Compatibility: reader cũ và writer mới

Tương thích có nhiều chiều. Một reader mới đọc schema cũ không có nghĩa reader cũ đọc được schema mới.

| Tình huống | Ý nghĩa | Có an toàn không? |
|---|---|---|
| Reader mới đọc dữ liệu cũ | Backward compatibility. | Thường có thể hỗ trợ bằng parser/upcaster. |
| Reader cũ đọc dữ liệu mới | Forward compatibility. | Chỉ an toàn nếu format/schema cho phép bỏ qua extension mà không đổi semantics. |
| Writer mới ghi schema cũ | Writer chọn phiên bản thấp hơn để hỗ trợ reader cũ. | An toàn nếu writer có thể biểu diễn đầy đủ semantics trong schema cũ. |
| Writer cũ ghi trong lúc reader mới chạy | Mixed-version deployment. | Cần reader mới tiếp tục hiểu schema cũ. |
| Writer mới ghi field bắt buộc mà reader cũ không hiểu | Incompatible rollout. | Không cho writer phát hành dữ liệu đó trước khi reader cũ được nâng cấp hoặc ngừng hoạt động. |

### 4.1. Backward compatibility

Reader mới nên đọc các schema cũ trong khoảng hỗ trợ đã công bố. Cách phổ biến là:

1. Nhận diện schema version trong record.
2. Parse payload bằng parser đúng version.
3. Chuyển object cũ qua chuỗi upcaster.
4. Validate canonical model.
5. Đưa model vào business layer.

Không bắt buộc rewrite file ngay khi đọc. Giữ nguyên byte cũ giúp giảm write amplification, tránh migration bất ngờ trong read path và cho phép rollback phần mềm.

### 4.2. Forward compatibility

Reader cũ chỉ có thể đọc dữ liệu mới nếu schema được thiết kế cho việc mở rộng. Ví dụ, một format TLV (type-length-value) cho phép reader bỏ qua field có tag không biết, miễn field đó thực sự optional và không ảnh hưởng semantics mà reader cần.

Nếu schema dùng JSON, parser có thể bỏ qua property lạ về mặt cú pháp, nhưng việc bỏ qua không tự động an toàn. Một field mới như `requiresManualReview=true` có thể thay đổi cách xử lý nghiệp vụ. Reader cũ bỏ qua field đó rồi tiếp tục thanh toán có thể tạo lỗi nghiêm trọng.

### 4.3. Writer phải biết reader nào còn đang hoạt động

Trong rolling deployment, trước khi writer phát record schema mới, cần bảo đảm tất cả reader có thể mở file đều hỗ trợ version đó. Có thể dùng:

- Một deployment barrier: nâng cấp reader trước, sau đó mới bật writer schema mới.
- Metadata capability/minimum-reader version trong manifest.
- Một writer policy chọn schema version thấp nhất mà mọi consumer còn hoạt động hỗ trợ.
- Tách storage root hoặc generation khi hai nhóm phiên bản không thể cùng đọc.

Không suy luận khả năng đọc chỉ từ version của process đang ghi. Reader có thể là process khác, batch job, backup verifier hoặc công cụ recovery.

## 5. Compatibility matrix và chính sách hỗ trợ

Trước khi triển khai parser, lập bảng tương thích cho từng loại dữ liệu. Ví dụ:

| Reader | Schema 1 | Schema 2 | Schema 3 |
|---|---:|---:|---:|
| Reader release A | Đọc | Không hỗ trợ | Không hỗ trợ |
| Reader release B | Đọc + upcast | Đọc | Không hỗ trợ |
| Reader release C | Đọc + upcast | Đọc + upcast | Đọc |

Bảng cần được cụ thể hóa theo container format, record type, snapshot và index. Không phải mọi component cùng hỗ trợ một tập version.

### 5.1. Minimum supported version

Định nghĩa một version cũ nhất mà reader hiện tại còn hỗ trợ. Khi gặp dữ liệu thấp hơn mức đó, reader có thể:

- Chạy migration bằng một công cụ trung gian.
- Restore/convert qua một release hỗ trợ version cũ.
- Từ chối startup và yêu cầu nâng cấp theo lộ trình.

Không tự động xóa version cũ hoặc coi nó là version mới nhất bằng cách sửa header.

### 5.2. Maximum supported version

Reader cũng cần biết version mới nhất mà nó hiểu. Nếu gặp version lớn hơn:

- Nếu format có extension được định nghĩa là optional và parser có thể bỏ qua an toàn, tiếp tục theo capability contract.
- Nếu version mới thay đổi framing hoặc semantics bắt buộc, từ chối rõ ràng.
- Ghi `UNSUPPORTED_VERSION` cùng file, offset, record type và version quan sát được.

Không fallback sang parser gần nhất. Parse thành công một phần không chứng minh semantics được hiểu đúng.

## 6. Parser registry: chọn parser theo version rõ ràng

Không nên viết một parser lớn với nhiều nhánh đoán cấu trúc dựa trên việc field nào xuất hiện. Hãy dùng registry ánh xạ cặp `(recordType, schemaVersion)` đến parser cụ thể.

~~~java
import java.io.IOException;
import java.util.HashMap;
import java.util.Map;

interface VersionedParser<T> {
    T parse(byte[] payload) throws IOException;
}

final class ParserKey {
    final String recordType;
    final int schemaVersion;

    ParserKey(String recordType, int schemaVersion) {
        this.recordType = recordType;
        this.schemaVersion = schemaVersion;
    }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof ParserKey)) {
            return false;
        }
        ParserKey key = (ParserKey) other;
        return schemaVersion == key.schemaVersion
                && recordType.equals(key.recordType);
    }

    @Override
    public int hashCode() {
        return 31 * recordType.hashCode() + schemaVersion;
    }
}

final class ParserRegistry {
    private final Map<ParserKey, VersionedParser<?>> parsers =
            new HashMap<>();

    <T> void register(String recordType, int version,
                      VersionedParser<T> parser) {
        ParserKey key = new ParserKey(recordType, version);
        if (parsers.putIfAbsent(key, parser) != null) {
            throw new IllegalStateException("Parser already registered");
        }
    }

    Object parse(String recordType, int version, byte[] payload)
            throws IOException {
        VersionedParser<?> parser =
                parsers.get(new ParserKey(recordType, version));
        if (parser == null) {
            throw new UnsupportedSchemaException(
                    "Unsupported record type/schema: "
                            + recordType + "/" + version);
        }
        return parser.parse(payload);
    }
}

final class UnsupportedSchemaException extends IOException {
    UnsupportedSchemaException(String message) {
        super(message);
    }
}
~~~

Đây là skeleton minh họa; kết quả là Object nên caller cần chuyển kiểu theo record type đã đăng ký. Trong production, có thể dùng registry riêng cho từng record type hoặc adapter trả về một interface chung để ràng buộc type an toàn hơn. Không để payload vượt giới hạn đi vào parser. Parser chỉ nhận payload đã được container layer kiểm tra boundary/checksum theo format.

### 6.1. Container reader và schema parser là hai lớp

Container reader chịu trách nhiệm:

- Kiểm tra magic, container version và header length.
- Giải mã compression/encryption theo thứ tự được format định nghĩa.
- Kiểm tra payload length và checksum.
- Xác định record type, schema version và sequence.
- Trả payload đã được giới hạn cho schema parser.

Schema parser chịu trách nhiệm:

- Parse payload đúng schema version.
- Kiểm tra kiểu và cấu trúc field.
- Tạo model version cụ thể.

Sau đó, upcaster chuyển model version cụ thể sang canonical model. Việc tách lớp giúp một thay đổi compression không buộc phải viết lại parser nghiệp vụ, và một thay đổi schema không làm container reader đoán framing.

## 7. Upcaster: chuyển schema cũ sang model nội bộ

Upcaster là một bước chuyển đổi có chủ đích từ model đã parse theo schema cũ sang model mới mà business layer hiểu. Upcaster không nên ghi file, gọi mạng hoặc tạo side effect.

Ví dụ:

~~~text
Schema 1:
  accountId
  balance

Schema 2:
  accountId
  balanceMinor
  currency

Schema 3:
  accountId
  balanceMinor
  currency
  status
~~~

Giả sử schema 1 lưu số tiền theo đơn vị USD nguyên và không có currency vì hệ thống cũ chỉ hỗ trợ USD. Canonical model lưu theo cent, nên upcaster có thể nhân 100 theo hợp đồng schema 1. Nếu hệ thống cũ dùng đơn vị khác, phải dùng quy tắc thực tế của format cũ, không đoán từ tên field.

### 7.1. Chuỗi upcaster

Có thể chuyển tuần tự:

~~~text
Schema 1 -> Model 1 -> Upcaster 1to2 -> Model 2
                                      |
                                      v
                              Upcaster 2to3
                                      |
                                      v
                                  Model 3
~~~

Mỗi bước có input/output version rõ ràng, dễ kiểm thử và dễ loại bỏ khi hết thời hạn hỗ trợ. Nếu số version tăng nhiều, có thể viết adapter trực tiếp từ một số version cũ sang canonical model, nhưng phải giữ cùng semantics và có test tương đương.

### 7.2. Upcaster phải xác định

Với cùng payload cũ, upcaster phải tạo cùng model mới. Không dùng:

- Đồng hồ hiện tại để tự điền createdAt.
- Random ID cho field còn thiếu.
- Cấu hình có thể thay đổi để diễn giải payload lịch sử.
- HTTP lookup để tìm dữ liệu tham chiếu tại thời điểm replay.
- Locale mặc định của máy để parse số/ngày.

Nếu dữ liệu cũ thiếu một thông tin mà schema mới cần, hãy dùng default được quy định cho version cũ hoặc đánh dấu UNKNOWN/NOT_RECORDED nếu semantics cho phép. Nếu không thể suy ra an toàn, từ chối record và yêu cầu migration/manual repair.

### 7.3. Default phải phụ thuộc version

Không áp dụng default hiện tại cho mọi record cũ. Ví dụ, nếu schema 1 không có status, có thể quy định rằng mọi account được tạo theo schema 1 mặc định là ACTIVE vì đó là semantics của hệ thống lúc ấy. Nhưng nếu schema 2 cho phép FROZEN, việc field status vắng mặt trong schema 2 có thể là lỗi nội dung chứ không còn được default.

Hãy viết rõ:

| Schema | Field vắng mặt | Cách diễn giải |
|---|---|---|
| 1 | currency | USD theo hợp đồng schema 1. |
| 1 | status | ACTIVE nếu đây là semantics được xác nhận của version cũ. |
| 2 | currency | Lỗi nội dung nếu field bắt buộc trong schema 2. |
| 3 | status | Chỉ default nếu schema 3 quy định rõ; nếu không, reject. |

Không nhầm field vắng mặt, field có giá trị null và field có chuỗi rỗng. Ba trạng thái này có thể mang ý nghĩa khác nhau.

## 8. Unknown fields, enum và record type mới

Khả năng bỏ qua field lạ phụ thuộc format và semantics.

### 8.1. Unknown optional fields

Với TLV hoặc format có length-delimited field, reader có thể skip field chưa biết mà không làm mất boundary. Với JSON, parser có thể bỏ qua property chưa biết. Tuy nhiên:

- Field phải được định nghĩa là optional đối với reader cũ.
- Field không được làm thay đổi invariant mà reader cũ có trách nhiệm bảo vệ.
- Nếu reader có thể ghi lại record, phải quyết định có giữ nguyên field lạ không.

### 8.2. Preserve unknown fields khi read-modify-write

Một reader cũ có thể đọc record mới, chỉ sửa một field đã biết rồi ghi lại. Nếu serializer chỉ ghi các field mà nó hiểu, các field mới sẽ bị mất. Đây là lỗi data loss dù thao tác update có vẻ thành công.

Các chiến lược:

- Giữ raw payload/unknown field set và copy nguyên vẹn khi ghi lại.
- Không cho reader cũ ghi record có unknown field.
- Dùng patch/update format chỉ ghi field thay đổi, không serialize lại toàn record.
- Bắt buộc migrate lên schema mà writer hiểu đầy đủ trước khi sửa.

Không giả định parser bỏ qua unknown field thì serializer tự giữ được field đó.

### 8.3. Unknown enum values

Nếu gặp enum value chưa biết, không tự map về giá trị mặc định như ACTIVE. Điều đó có thể biến trạng thái SUSPENDED_BY_POLICY thành trạng thái được phép giao dịch.

Có thể giữ raw enum token và cho phép pass-through nếu operation không cần hiểu semantics. Với thao tác thay đổi trạng thái hoặc quyết định bảo mật, fail closed cho đến khi reader hiểu giá trị đó.

### 8.4. Unknown record type

Journal có thể chứa event type mới mà reader cũ không biết. Nếu event có thể thay đổi state, bỏ qua nó làm replay tạo state sai. Chỉ skip record type khi protocol định nghĩa rõ đó là metadata/extension không ảnh hưởng state và record vẫn có framing/checksum hợp lệ. Còn lại, dừng replay với lỗi unsupported event type.

## 9. Versioning cho snapshot, journal, index và manifest

Mỗi thành phần cần có chính sách version riêng:

| Thành phần | Version cần lưu | Quy tắc reader |
|---|---|---|
| Snapshot | Container format + snapshot schema. | Parse snapshot version, upcast state, xác minh checkpoint. |
| Journal | Container format + schema/event version theo record. | Parse từng record, giữ sequence/transaction semantics, upcast event. |
| Index | Index format + key schema + source generation. | Chỉ dùng nếu format được hỗ trợ và source fingerprint khớp. |
| Manifest | Manifest format + generation metadata. | Chọn parser manifest trước khi mở file được tham chiếu. |
| Backup catalog | Catalog format + backup generation. | Xác minh manifest và toàn bộ file thuộc backup. |

Không dùng upcaster event để đọc index format hỏng. Index thường là dữ liệu dẫn xuất; nếu format index cũ không hỗ trợ, rebuild từ snapshot/journal đã xác minh có thể an toàn hơn migration trực tiếp.

### 9.1. Index version và source version phải cùng được kiểm tra

Index có thể được parse thành công nhưng được tạo từ layout generation cũ. Reader cần xác minh:

- Index format version được hỗ trợ.
- Key schema version tương thích với cách query hiện tại.
- Source generation/fingerprint khớp snapshot/segment đang pin.
- Index watermark không vượt committed source watermark.
- Nếu index thấp hơn journal tail, có delta overlay/replay được thiết kế rõ.

Checksum index đúng không chứng minh index khớp dữ liệu hiện tại.

### 9.2. Manifest phải nói rõ khả năng reader tối thiểu

Manifest có thể ghi minimumReaderVersion hoặc capability requirements khi generation sử dụng tính năng mà reader cũ không hiểu. Reader kiểm tra trước khi mở dữ liệu. Trường này không thay thế parser version trong từng file; nó là một điều kiện tương thích bổ sung cho toàn generation.

## 10. Migration chiến lược và không phá hủy dữ liệu

Có ba cách phổ biến để chuyển dữ liệu cũ.

| Chiến lược | Cách làm | Khi phù hợp |
|---|---|---|
| Read-time upcasting | Đọc schema cũ và chuyển sang model hiện tại trong RAM. | Dữ liệu cũ vẫn được giữ; chưa cần rewrite. |
| Lazy migration | Khi record được cập nhật, ghi phiên bản mới theo transaction/atomic replace. | Record được truy cập không đồng đều; có thể chuyển dần. |
| Bulk/offline migration | Quét toàn bộ source, tạo generation mới, validate rồi publish. | Thay đổi lớn về format/layout hoặc cần loại bỏ version cũ. |

### 10.1. Read-time upcasting

Ưu điểm là không thay đổi byte nguồn, dễ rollback ứng dụng và không tạo write amplification khi startup. Hạn chế là reader phải giữ parser/upcaster cho các version cũ trong suốt thời gian dữ liệu đó còn tồn tại.

Read-time upcasting không nên tự ghi đè file cũ. Nếu cần ghi migration result, hãy thực hiện trong một luồng migration riêng có commit protocol.

### 10.2. Lazy migration

Khi record được cập nhật:

1. Đọc record cũ bằng parser/upcaster.
2. Kiểm tra content/business invariants.
3. Tạo record mới theo schema hiện tại.
4. Ghi temp/journal và force theo durability policy.
5. Commit bằng journal record hoặc atomic pointer/generation.
6. Chỉ sau commit mới coi record mới là phiên bản hiện hành.

Nếu record không bao giờ được truy cập, nó có thể tiếp tục ở version cũ. Vì vậy, phải có metric về số record còn ở từng version và thời hạn hỗ trợ.

### 10.3. Bulk migration

Bulk migration nên tạo generation mới thay vì sửa tại chỗ:

1. Pin source manifest/generation.
2. Đọc và validate mọi snapshot/journal record cần chuyển.
3. Upcast/migrate sang schema mới.
4. Ghi snapshot/segment/index generation mới.
5. Validate structural, content và business invariants.
6. Ghi manifest mới và publish pointer theo commit protocol.
7. Giữ generation cũ để rollback/restore theo retention policy.

Nếu migration chạy lâu trong lúc writer vẫn hoạt động, cần chốt checkpoint và replay delta sau checkpoint vào generation mới trước khi publish. Không publish generation đã migrate từ một snapshot cũ mà bỏ các write mới hơn.

### 10.4. Không migrate tại chỗ

Sửa header hoặc payload trực tiếp trong file hiện hành có thể để lại trạng thái không đọc được nếu crash giữa chừng. Tạo output generation riêng giúp nguồn cũ vẫn nguyên vẹn cho đến khi commit pointer.

### 10.5. Migration phải idempotent hoặc có checkpoint

Nếu migration bị crash, lần chạy lại phải biết phần nào đã hoàn tất. Có thể tạo generation ID duy nhất, ghi progress metadata ngoài current pointer hoặc chạy lại từ source bất biến. Không sửa source trong lúc migration để tránh kết quả khác nhau qua mỗi lần retry.

## 11. Rolling upgrade: mở rộng trước, chuyển dữ liệu sau

Một chiến lược triển khai phổ biến là **expand-migrate-contract**.

~~~text
Giai đoạn 1 — Expand
  Reader mới hiểu schema cũ và schema mới.
  Writer vẫn ghi schema cũ.

Giai đoạn 2 — Migrate readers
  Nâng cấp mọi process, batch job và recovery tool.
  Xác minh không còn reader chỉ hiểu schema cũ.

Giai đoạn 3 — Switch writer
  Bật writer ghi schema mới.
  Theo dõi record version và lỗi compatibility.

Giai đoạn 4 — Migrate data
  Lazy hoặc bulk migrate dữ liệu cũ.
  Xác minh backup/restore và index.

Giai đoạn 5 — Contract
  Chỉ bỏ parser cũ khi không còn file/backup/restore point cần nó.
~~~

Không bật writer mới ngay sau khi một process reader đã được nâng cấp nếu các process cũ vẫn có thể đọc cùng storage root. Cần tính cả tool ngoài ứng dụng: backup verifier, admin utility, batch importer và disaster recovery image.

### 11.1. Writer chọn version thấp nhất chung

Trong thời gian rolling upgrade, writer có thể tiếp tục ghi schema cũ dù binary mới đã hỗ trợ schema mới. Chỉ bật schema mới khi capability của mọi reader còn hoạt động đã được xác minh. Capability registry phải được cập nhật đáng tin cậy; một process đã chết hoặc một backup tool không đăng ký có thể vẫn là consumer cần hỗ trợ.

### 11.2. Rollback phần mềm

Rollback binary không tự động rollback dữ liệu. Nếu writer mới đã ghi schema 3, binary cũ chỉ đọc schema 1 và 2 có thể không khởi động được.

Các lựa chọn:

- Giữ reader mới tương thích schema cũ và chưa bật writer schema mới cho đến khi rollback window kết thúc.
- Dùng writer feature gate để có thể dừng ghi schema mới trước khi rollback.
- Có downgrade migration được định nghĩa và kiểm thử nếu schema mới có thể chuyển ngược mà không mất semantics.
- Restore một backup generation tương thích, nếu quy trình restore cho phép và có thể chấp nhận mất các write sau backup.

Không giảm số version trong header để giả vờ payload mới là payload cũ. Downgrade chỉ hợp lệ khi có phép chuyển đổi semantics được chứng minh.

## 12. Java: đọc envelope và dispatch parser

Ví dụ dưới đây minh họa cách tách header từ payload và kiểm tra version trước khi dispatch. Format minh họa có header cố định gồm magic, container version, record type code, schema version và payload length; production cần bổ sung byte order, checksum, giới hạn record, sequence và transaction boundary.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;

final class RecordEnvelope {
    final int containerVersion;
    final int recordType;
    final int schemaVersion;
    final byte[] payload;

    RecordEnvelope(int containerVersion, int recordType,
                   int schemaVersion, byte[] payload) {
        this.containerVersion = containerVersion;
        this.recordType = recordType;
        this.schemaVersion = schemaVersion;
        this.payload = payload;
    }
}

static void readFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int count = channel.read(buffer);
        if (count < 0) {
            throw new EOFException("Truncated record");
        }
        if (count == 0) {
            throw new IOException("File read made no progress");
        }
    }
    buffer.flip();
}

static RecordEnvelope readEnvelope(FileChannel channel)
        throws IOException {
    final int MAGIC = 0x46505231;
    final int HEADER_BYTES = 4 + 2 + 2 + 2 + 4;
    final int MAX_PAYLOAD = 8 * 1024 * 1024;

    ByteBuffer header = ByteBuffer.allocate(HEADER_BYTES)
            .order(ByteOrder.BIG_ENDIAN);
    readFully(channel, header);

    int magic = header.getInt();
    int containerVersion = Short.toUnsignedInt(header.getShort());
    int recordType = Short.toUnsignedInt(header.getShort());
    int schemaVersion = Short.toUnsignedInt(header.getShort());
    int payloadLength = header.getInt();

    if (magic != MAGIC) {
        throw new IOException("BAD_MAGIC");
    }
    if (containerVersion != 1) {
        throw new UnsupportedFormatException(
                "Unsupported container version: " + containerVersion);
    }
    if (payloadLength < 0 || payloadLength > MAX_PAYLOAD) {
        throw new IOException("INVALID_PAYLOAD_LENGTH");
    }

    ByteBuffer payloadBuffer = ByteBuffer.allocate(payloadLength);
    readFully(channel, payloadBuffer);
    byte[] payload = new byte[payloadLength];
    payloadBuffer.get(payload);

    return new RecordEnvelope(
            containerVersion, recordType, schemaVersion, payload);
}

final class UnsupportedFormatException extends IOException {
    UnsupportedFormatException(String message) {
        super(message);
    }
}
~~~

Đoạn code chỉ là ví dụ đọc một record tuần tự; cần kiểm tra file size/committed boundary và checksum trước khi chấp nhận record. Header có thể bị cắt, nên production parser cần phân biệt EOF sạch giữa hai record với EOF giữa header. Ví dụ đang coi mọi EOF trong header là record bị cắt để làm rõ trường hợp đơn giản.

### 12.1. Dispatch theo record type và schema version

Sau khi container layer trả envelope đã xác minh, schema registry chọn parser:

~~~java
Object decode(RecordEnvelope envelope,
              ParserRegistry registry) throws IOException {
    String type = recordTypeName(envelope.recordType);
    return registry.parse(type, envelope.schemaVersion, envelope.payload);
}
~~~

Nếu không có parser cho cặp type/version, trả lỗi unsupported rõ ràng. Không gọi parser version cao nhất rồi thử lùi dần.

## 13. Java: upcast model cũ sang canonical model

Giả sử schema 1 lưu số tiền theo đơn vị cũ và schema 2 dùng minor unit cùng currency. Ví dụ sau cho thấy một chuỗi chuyển đổi rõ ràng; hệ số chuyển đổi phải đúng với hợp đồng dữ liệu thực tế.

~~~java
final class AccountV1 {
    final String id;
    final long balanceWholeUnits;

    AccountV1(String id, long balanceWholeUnits) {
        this.id = id;
        this.balanceWholeUnits = balanceWholeUnits;
    }
}

final class AccountV2 {
    final String id;
    final long balanceMinor;
    final String currency;

    AccountV2(String id, long balanceMinor, String currency) {
        this.id = id;
        this.balanceMinor = balanceMinor;
        this.currency = currency;
    }
}

final class AccountModel {
    final String id;
    final long balanceMinor;
    final String currency;
    final String status;

    AccountModel(String id, long balanceMinor,
                 String currency, String status) {
        this.id = id;
        this.balanceMinor = balanceMinor;
        this.currency = currency;
        this.status = status;
    }
}

static AccountV2 upcastV1ToV2(AccountV1 old) {
    long minor = Math.multiplyExact(old.balanceWholeUnits, 100L);
    return new AccountV2(old.id, minor, "USD");
}

static AccountModel upcastV2ToCurrent(AccountV2 old) {
    return new AccountModel(
            old.id, old.balanceMinor, old.currency, "ACTIVE");
}
~~~

Ví dụ dùng Math.multiplyExact để tránh overflow. Default USD và ACTIVE chỉ đúng nếu schema 1/2 có hợp đồng lịch sử bảo đảm những semantics đó. Nếu không chứng minh được, không tự gán default; trả lỗi migration/validation hoặc giữ trạng thái unknown có chủ đích.

### 13.1. Validate canonical model sau upcast

Upcaster có thể tạo object mới nhưng không đảm bảo object đó hợp lệ. Sau chuỗi upcast, chạy content validator cho canonical model, rồi chạy business invariant ở nơi có đầy đủ source state và lock/snapshot cần thiết.

Không đặt business rule phụ thuộc vào thời điểm hiện tại vào upcaster. Một record lịch sử phải được chuyển đổi theo semantics lúc nó được ghi, không theo policy đang bật hôm nay.

## 14. Snapshot và journal cần được đọc cùng một quy tắc version

Snapshot có thể được ghi theo schema mới hơn journal cũ. Reader cần:

1. Parse manifest version để xác định generation.
2. Parse snapshot container/schema version.
3. Upcast snapshot state về canonical model.
4. Đọc journal theo container version và schema version của từng record.
5. Upcast event trước khi reducer áp dụng.
6. Replay theo sequence/transaction boundary.
7. Validate state và index generation.

Không yêu cầu snapshot và mọi journal record có cùng schema version. Điều quan trọng là mỗi thành phần được đọc theo version riêng và kết quả được đưa về cùng semantics nội bộ.

### 14.1. Event semantics phải được giữ nguyên

Upcaster không được thay đổi ý nghĩa event cũ. Ví dụ event AmountDeposited trong schema 1 có thể ghi số tiền gross; schema 2 tách gross và fee. Upcaster cần biết event cũ có fee bằng 0 hay fee được lưu ở record khác. Không tự suy luận từ quy tắc hiện tại.

Nếu không thể xác định semantics cũ, dừng replay và yêu cầu migration/repair có kiểm chứng. Bỏ event hoặc gán default sai có thể làm state khác với state đã commit.

### 14.2. Unknown event type trong journal

Nếu event type mới ảnh hưởng state, reader cũ không được skip. Một journal replay chỉ đúng khi mọi event state-changing trong committed range được hiểu. Reader có thể tiếp tục chỉ khi protocol đánh dấu rõ record đó là extension không ảnh hưởng state hoặc nằm ngoài partition/feature mà reader chịu trách nhiệm.

## 15. Migration và publish generation mới

Khi cần rewrite dữ liệu, hãy dùng generation mới:

~~~text
generation-12/
  snapshot-v2.snap
  journal-v2.log
  index-v4.idx
  manifest.json

generation-13.tmp/
  snapshot-v3.tmp
  journal-v3.tmp
  index-v5.tmp
  manifest.tmp
~~~

Trình tự:

1. Pin source generation 12.
2. Đọc bằng parser cũ và upcast theo chuỗi đã đăng ký.
3. Ghi snapshot/journal/index theo format mới vào generation tạm.
4. Force file theo durability contract.
5. Mở lại bằng reader mới và validate cấu trúc, nội dung, nghiệp vụ.
6. Tạo manifest mới tham chiếu toàn bộ file đã xác minh.
7. Publish manifest/pointer bằng commit protocol.
8. Giữ generation cũ cho rollback và backup theo retention.

Nếu migration chạy lâu trong lúc writer vẫn hoạt động, cần chốt checkpoint và replay delta sau checkpoint vào generation mới trước khi publish. Không publish generation đã migrate từ một snapshot cũ mà bỏ các write mới hơn.

## 16. Version support và deprecation policy

Parser cũ tạo chi phí bảo trì. Cần chính sách rõ về thời gian giữ hỗ trợ:

- Ghi nhận số lượng record/file theo từng version.
- Xác định version tối thiểu được reader hiện tại hỗ trợ.
- Xác định release nào ngừng ghi version cũ.
- Xác định khi nào backup cũ được hết hạn hoặc được migrate.
- Chỉ xóa parser cũ khi không còn dữ liệu, backup, restore point hoặc tool cần nó.
- Lưu fixture mẫu của mỗi version còn hỗ trợ.

Một version có thể không còn xuất hiện trong dữ liệu online nhưng vẫn tồn tại trong backup nhiều tháng. Nếu disaster recovery cần restore backup đó, reader phải còn parser hoặc có một công cụ migration độc lập được giữ và kiểm thử.

### 16.1. Telemetry theo version

Theo dõi:

- Số file/record theo container version.
- Số record theo schema/event version.
- Số lần upcast theo từng bước.
- Số version không hỗ trợ.
- Số record đã lazy-migrate.
- Thời gian parse/upcast và lỗi validation sau upcast.
- Số backup/restore point còn phụ thuộc parser cũ.

Telemetry giúp quyết định khi nào có thể loại bỏ một parser. Không chỉ dựa trên việc production hiện tại không thấy record cũ.

## 17. Kiểm thử bộ đọc đa phiên bản

Mỗi version cần fixture cố định được tạo bởi writer tương ứng hoặc một bộ fixture độc lập đã kiểm chứng.

| Tình huống | Kết quả cần xác minh |
|---|---|
| Reader mới đọc file version cũ | Parse và upcast thành canonical model đúng. |
| Reader đọc version hiện tại | Không thay đổi semantics. |
| Reader gặp version mới hơn không hỗ trợ | Báo unsupported rõ ràng, không đoán parser. |
| Container version không hỗ trợ | Dừng trước khi parse payload. |
| Schema version không có parser | Báo unsupported schema/record type. |
| Field optional mới | Reader cũ chỉ bỏ qua nếu contract bảo đảm an toàn. |
| Unknown field rồi read-modify-write | Field được preserve hoặc thao tác bị từ chối. |
| Unknown enum/state | Không map sang default nguy hiểm. |
| Upcaster thiếu field cũ | Dùng default theo version hoặc từ chối rõ. |
| Upcaster chạy hai lần | Không tạo side effect hoặc thay đổi kết quả. |
| Snapshot và journal khác schema version | Cả hai được upcast về cùng canonical semantics. |
| Index version cũ | Rebuild/migrate từ source đã xác minh. |
| Migration crash trước pointer commit | Generation cũ vẫn current. |
| Migration crash sau pointer commit | Generation mới được recovery xác minh. |
| Rollback binary sau khi writer mới đã ghi | Hành vi được kiểm soát bằng feature gate/compatibility policy. |

### 17.1. Golden-file tests

Lưu fixture byte chính xác cho từng container/schema version. Test đọc fixture và so sánh canonical model với expected result. Không chỉ serialize rồi deserialize bằng cùng implementation mới, vì hai chiều có thể cùng mắc một lỗi và test vẫn pass.

### 17.2. Property-based tests

Sinh payload hợp lệ cho từng schema, serialize bằng writer tương ứng, parse bằng reader hỗ trợ version đó rồi so canonical model. Tạo thêm payload có field thiếu, length sai, enum lạ, unknown field và checksum sai để xác minh phân loại lỗi.

### 17.3. Migration tests

Chạy migration trên bản sao dữ liệu đại diện, so invariant trước/sau, kiểm tra index và journal sequence, sau đó thử rollback và restore. Fault injection tại các điểm ghi, force, manifest publish và pointer switch để chứng minh không mất generation cũ khi commit chưa hoàn tất.

## 18. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Dùng writer build version làm schema version | Reader không biết payload thực sự theo format nào. | Lưu version cho từng layer dữ liệu. |
| Một parser cho mọi version và đoán theo field | Có thể diễn giải sai payload hợp lệ. | Dispatch theo container/type/schema version. |
| Thử parser liên tục đến khi không lỗi | Parser có thể chấp nhận nhầm dữ liệu. | Chọn parser xác định từ header đã xác minh. |
| Bỏ mọi field lạ | Mất semantics hoặc data khi read-modify-write. | Chỉ skip field optional theo contract; preserve unknown nếu cần. |
| Map enum lạ về default | Có thể cấp quyền/thực hiện hành động sai. | Giữ raw value hoặc fail closed. |
| Default field cũ theo policy hiện tại | Dữ liệu lịch sử đổi ý nghĩa. | Default theo schema version. |
| Upcaster gọi dịch vụ ngoài | Replay phụ thuộc trạng thái hiện tại và tạo side effect. | Upcaster thuần, xác định. |
| Rewrite file cũ ngay trong read path | Tăng latency và nguy cơ crash giữa ghi. | Tách read-time upcast khỏi migration. |
| Writer mới bật trước khi reader cũ được nâng cấp | Process cũ không đọc được dữ liệu mới. | Expand-migrate-contract và capability gate. |
| Bỏ parser cũ khi online data đã migrate | Backup cũ không thể restore. | Kiểm tra toàn bộ retention/restore horizon. |
| Chỉ test round-trip bằng serializer hiện tại | Không chứng minh tương thích fixture lịch sử. | Golden-file và cross-version tests. |

## 19. Checklist thiết kế reader đa phiên bản

- [ ] Tách container format, record schema, event, snapshot, index và manifest version.
- [ ] Header prefix có magic, version và length ổn định.
- [ ] Reader kiểm tra length/limit trước khi cấp phát hoặc parse.
- [ ] Parser được chọn xác định theo version, không thử đoán.
- [ ] Có compatibility matrix và minimum/maximum supported version.
- [ ] Reader mới hỗ trợ các version cũ trong retention window.
- [ ] Forward compatibility chỉ áp dụng cho extension được chứng minh là optional.
- [ ] Unknown fields được preserve hoặc reader từ chối write-back.
- [ ] Unknown enum/event type không bị map sang default nguy hiểm hoặc skip tùy tiện.
- [ ] Default/missing/null semantics được định nghĩa theo từng schema version.
- [ ] Upcaster thuần, xác định, có version input/output và test riêng.
- [ ] Canonical model được validate sau upcast.
- [ ] Business invariant được kiểm tra trên source state nhất quán.
- [ ] Snapshot, journal và index được version hóa độc lập.
- [ ] Migration tạo generation mới, validate rồi publish bằng manifest/pointer.
- [ ] Rolling upgrade nâng reader trước khi writer phát schema mới.
- [ ] Rollback binary có policy cho dữ liệu đã ghi bằng schema mới.
- [ ] Parser cũ chỉ bị loại khi backup/restore horizon không còn cần.
- [ ] Có golden fixtures, property tests, migration tests và fault injection.

## Kết luận

Một bộ đọc đa phiên bản cần nhận diện rõ version ở từng lớp dữ liệu: container, record schema, event, snapshot, index và manifest. Container reader xác minh framing rồi dispatch payload đến parser đúng version. Upcaster chuyển model cũ sang canonical model bằng quy tắc thuần, xác định và giữ nguyên semantics lịch sử. Unknown field chỉ được bỏ qua khi contract bảo đảm an toàn; unknown enum hoặc event ảnh hưởng nghiệp vụ phải được xử lý thận trọng.

Hãy xác định compatibility matrix, minimum/maximum supported version và retention horizon trước khi triển khai. Trong rolling upgrade, nâng cấp reader trước rồi mới bật writer version mới. Khi cần rewrite dữ liệu, tạo generation mới, validate đầy đủ và publish bằng manifest/pointer commit; không sửa file hiện hành tại chỗ. Kiểm thử bằng golden fixtures từ nhiều writer version, migration crash và backup/restore. Với các quy tắc đó, ứng dụng Java có thể tiến hóa schema theo thời gian mà vẫn đọc được dữ liệu cũ, phát hiện rõ dữ liệu không tương thích và bảo vệ trạng thái đã commit.
