# Giữ bộ kiểm tra, sao lưu và phục hồi dùng chung quy tắc định dạng

Một file store thường có nhiều đường đi đọc dữ liệu: ứng dụng đọc record để phục vụ request, validator quét file để phát hiện corruption, backup đọc generation để tạo bản sao, và restore đọc bản backup để dựng lại store. Nếu mỗi đường đi tự định nghĩa header, version, length, checksum hoặc quy tắc tương thích riêng, chúng có thể đưa ra kết luận mâu thuẫn. Validator có thể chấp nhận một file mà restore từ chối; backup có thể bỏ qua record mà ứng dụng vẫn cần; restore có thể diễn giải byte theo một version khác với writer.

Giải pháp là định nghĩa một format contract duy nhất và dùng chung parser, giới hạn, checksum rules, schema policy và bộ fixture kiểm thử. Validator, backup và restore có thể có mục tiêu vận hành khác nhau, nhưng phải thống nhất cách diễn giải byte. Backup cần bảo toàn artifact đã commit; restore cần xác minh artifact trước khi publish; validator cần báo đúng lỗi mà reader/restore sẽ gặp.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Format contract phải gắn với ghi nguyên tử, force, kiểm soát toàn vẹn, versioning, backup và crash recovery để các công cụ quản trị không vô tình làm thay đổi ý nghĩa dữ liệu.

Sau bài học, người học có thể:

- Thiết kế format contract làm nguồn chuẩn cho writer, reader, validator, backup và restore.
- Chuẩn hóa byte order, magic, version, header, record framing và checksum coverage.
- Dùng giới hạn kích thước và parser streaming để tránh cấp phát không kiểm soát.
- Phân biệt validation cấu trúc, integrity, schema và invariant nghiệp vụ.
- Xây dựng chính sách tương thích version rõ ràng.
- Backup file/generation đã commit mà không thay đổi byte ngoài ý muốn.
- Ghi manifest backup có size, digest, format version và dependency.
- Restore vào staging, xác minh và publish bằng commit point an toàn.
- Tạo bộ conformance fixture dùng chung cho mọi công cụ.
- Kiểm thử corruption, version mismatch, partial write, backup chain và recovery.

## 1. Một format contract, nhiều consumer

Format contract là tài liệu và implementation xác định chính xác byte nào có nghĩa gì. Các thành phần cần dùng chung contract:

| Thành phần | Trách nhiệm |
| --- | --- |
| Writer | Sinh byte đúng format và version được hỗ trợ |
| Reader | Parse byte theo contract và giới hạn |
| Validator | Kiểm tra cùng framing, version, checksum và schema |
| Backup | Chọn artifact đã commit, sao chép và xác minh theo contract |
| Restore | Xác minh backup, parse lại format và dựng store đúng semantics |
| Recovery | Chọn generation/checkpoint/log range nhất quán |
| Migration | Chuyển format version có kiểm soát và giữ nguồn rollback |

Không để validator, backup và restore tự viết lại các offset hoặc checksum algorithm bằng các hằng số riêng. Chúng nên gọi chung thư viện format hoặc một implementation tham chiếu được kiểm thử.

## 2. Tách format contract khỏi application model

Format trên đĩa là giao thức lưu trữ bền vững. Domain object có thể thay đổi theo nhu cầu ứng dụng, nhưng byte format cần có version và quy tắc tương thích độc lập.

Ví dụ, class UserRecord có thể được đổi tên hoặc chia thành nhiều class. Điều đó không bắt buộc file format phải đổi nếu schema record trên đĩa vẫn giữ nguyên.

Nên tách:

- Domain model: object mà nghiệp vụ sử dụng.
- Storage DTO: dữ liệu được ánh xạ sang format.
- Format codec: encode/decode byte.
- Validation policy: giới hạn và invariant được áp dụng.
- Backup/restore orchestration: chọn artifact, sao chép và publish.

Không serialize tùy ý toàn bộ domain object graph làm format lâu dài. Format rõ ràng giúp công cụ restore có thể đọc dữ liệu ngay cả khi class model đã thay đổi.

## 3. Đặc tả format phải kiểm tra được

Đặc tả cần mô tả:

- Magic bytes và file type.
- Major/minor format version.
- Byte order.
- Header length và các field bắt buộc.
- Record type, flags và record length.
- Encoding của chuỗi.
- Checksum algorithm và chính xác byte range được hash.
- Maximum file/record/string/collection size.
- Unknown field/record policy.
- Compression/encryption envelope nếu có.
- Commit marker, manifest và dependency.

Mỗi field phải có offset hoặc thứ tự, độ rộng, signedness, byte order và ý nghĩa. Tránh mô tả mơ hồ như “length là số byte của record” mà không nói length có bao gồm header/checksum hay không.

Đặc tả nên có golden byte fixture để code Java, công cụ vận hành và implementation khác có thể kiểm tra cùng một kết quả.

## 4. Ví dụ layout của file

Một file record store có thể dùng layout minh họa:

| Field | Kích thước | Quy tắc |
| --- | ---: | --- |
| Magic | 4 bytes | Nhận diện loại file |
| Major version | 2 bytes | Thay đổi khi format không tương thích |
| Minor version | 2 bytes | Bổ sung tương thích theo policy |
| Header length | 4 bytes | Bao gồm các field header đã định nghĩa |
| Flags | 4 bytes | Bit feature đã công bố |
| Payload length | 8 bytes | Số byte payload, không bao gồm header |
| Header checksum | 4 bytes | Checksum trên vùng header được chỉ định |
| Payload | N bytes | Chuỗi record có framing |

Đây chỉ là ví dụ. Một hệ thống có thể dùng footer hoặc manifest riêng. Điều quan trọng là mọi consumer áp dụng cùng một định nghĩa về offset, length, version và checksum.

## 5. Byte order và kiểu số phải cố định

Java ByteBuffer mặc định dùng BIG_ENDIAN, nhưng code nên đặt rõ để format không phụ thuộc trạng thái buffer:

    ByteBuffer header = ByteBuffer.allocate(HEADER_BYTES)
        .order(ByteOrder.BIG_ENDIAN);

Đặc tả phải xác định:

- Integer là signed hay unsigned.
- Độ rộng 2/4/8 byte.
- Byte order.
- Cách biểu diễn enum và flags.
- Cách xử lý giá trị reserved.

Không ghi Java object memory layout trực tiếp xuống file. Layout object không phải format ổn định giữa JDK, architecture hoặc phiên bản ứng dụng.

## 6. Record framing

Payload có thể gồm nhiều record nối tiếp. Mỗi record cần ranh giới có thể xác định:

    +------------+-------+------------+--------------+----------+
    | type (1B)  | flags | length (4B)| sequence (8B)| payload  |
    +------------+-------+------------+--------------+----------+
                                                        |
                                                        v
                                                checksum (4B)

Đặc tả phải nói length tính payload hay toàn record, checksum bao phủ field nào và record có alignment/padding hay không.

Framing giúp parser phát hiện record bị cắt, length sai và byte thừa. Không dựa vào việc đọc đến EOF nếu format cần phân biệt EOF hợp lệ với record cuối bị truncate.

## 7. Giới hạn kích thước là một phần của format policy

Parser phải giới hạn trước khi cấp phát:

- Maximum file size.
- Maximum header length.
- Maximum record length.
- Maximum number of records.
- Maximum string/byte field length.
- Maximum nesting depth nếu payload có cấu trúc lồng nhau.
- Maximum total decoded bytes.

Ví dụ:

    final class FormatLimits {
        static final long MAX_FILE_BYTES = 1L << 30;
        static final int MAX_HEADER_BYTES = 4096;
        static final int MAX_RECORD_BYTES = 16 * 1024 * 1024;
        static final long MAX_RECORDS = 10_000_000L;
    }

Các số trên chỉ minh họa. Giới hạn thực tế phải dựa trên workload, memory budget, backup size và threat model. Validator và restore phải dùng cùng giới hạn hoặc một policy được version hóa rõ ràng; không để validator rộng hơn reader production.

## 8. Parser streaming và kiểm tra length trước allocation

Không đọc length từ file rồi lập tức tạo byte array mà chưa kiểm tra:

    int length = input.readInt();
    byte[] payload = new byte[length];

Nếu length âm, quá lớn hoặc overflow khi cộng header/checksum, parser có thể lỗi hoặc cấp phát quá nhiều.

Trình tự an toàn:

1. Đọc đủ fixed header.
2. Parse magic/version/flags/length.
3. Kiểm tra length trong giới hạn.
4. Kiểm tra phép cộng kích thước không overflow.
5. Kiểm tra file còn đủ byte theo framing nếu biết size.
6. Đọc payload theo chunk hoặc buffer giới hạn.
7. Tính checksum khi đọc.
8. Xác nhận record boundary và EOF policy.

Streaming giúp validator và backup xử lý file lớn với memory usage ổn định.

## 9. Một parser dùng chung cho validator và restore

Thiết kế một API đọc theo format:

    interface FormatReader {
        FileHeader readHeader(ReadableByteChannel channel)
            throws IOException;

        void readRecords(
            ReadableByteChannel channel,
            FileHeader header,
            RecordConsumer consumer
        ) throws IOException;
    }

Validator có thể dùng consumer chỉ đếm record và kiểm tra invariant. Restore có thể dùng consumer ghi record vào staging store. Cả hai nhận cùng framing, length và checksum behavior.

Nếu restore cần thêm kiểm tra semantic, nó có thể bổ sung policy sau parse; không được tự diễn giải lại byte layout.

## 10. Phân biệt các lớp validation

Validation nên chia tầng:

| Tầng | Kiểm tra | Ví dụ lỗi |
| --- | --- | --- |
| Container/file | Magic, version, header length | Sai file type |
| Structural | Record framing, length, EOF | Record bị truncate |
| Integrity | CRC/digest/signature | Byte bị thay đổi |
| Schema | Field/type/required feature | Version không hỗ trợ |
| Logical | Sequence, reference, uniqueness | Record trùng ID |
| Transactional | Commit marker, checkpoint, WAL continuity | Transaction chưa commit |
| Operational | Dependency, key, manifest, permission | Không thể restore/cutover |

Một file có checksum đúng vẫn có thể chứa record logic sai. Một file parse được vẫn có thể không thuộc một transaction đã commit.

## 11. Checksum coverage phải giống nhau

Checksum chỉ có ý nghĩa nếu mọi consumer hash cùng vùng byte:

- Header checksum có bao gồm magic/version/length không?
- Record checksum có bao gồm type, flags, sequence và payload không?
- File digest có bao gồm footer không?
- Manifest digest có bao gồm tên file và generation ID không?

Ghi rõ thuật toán, byte order của checksum field và quy tắc so sánh.

CRC32C phù hợp phát hiện lỗi ngẫu nhiên với chi phí thấp. SHA-256 có thể dùng làm digest nội dung mạnh hơn. MAC/chữ ký số cần thiết khi phải xác thực nguồn gốc hoặc chống sửa đổi có chủ đích. Không gọi CRC là chữ ký và không xem checksum lưu cạnh file là bằng chứng chống attacker có thể sửa cả hai.

## 12. Dùng chung checksum implementation

Không sao chép công thức checksum vào ba module validator, backup và restore. Cung cấp một helper hoặc codec duy nhất:

    interface DigestCalculator {
        void update(ByteBuffer bytes);
        byte[] finish();
    }

Helper cần quy định:

- Algorithm và provider.
- Byte range được cập nhật.
- Cách reset/reuse.
- Digest length.
- Encoding khi ghi manifest.
- So sánh constant-time khi digest dùng như authentication tag.

Đối với checksum CRC dùng phát hiện corruption, constant-time comparison thường không phải yêu cầu bảo mật; đối với MAC/tag xác thực, dùng API so sánh phù hợp để tránh timing leak.

## 13. Format version và compatibility policy

Định nghĩa rõ major/minor:

- Major version: thay đổi không tương thích, reader cũ phải từ chối.
- Minor version: chỉ bổ sung theo quy tắc tương thích đã công bố.
- Feature flags: bật tính năng cụ thể; reader phải từ chối flag bắt buộc không hiểu.

Không giả định version mới hơn luôn đọc được. Reader cần kiểm tra version trước khi parse phần payload.

Ví dụ policy:

| Reader | File | Kết quả |
| --- | --- | --- |
| v1 | v1 | Đọc bình thường |
| v1 | v2 major | Từ chối rõ ràng |
| v2 | v1 | Đọc qua compatibility adapter nếu hỗ trợ |
| v2 | v2 minor có field optional mới | Bỏ qua field theo quy tắc nếu được phép |
| v2 | Unknown required feature | Từ chối |

Validator, backup và restore phải báo cùng format compatibility status. Backup có thể lưu giữ byte version cũ mà không cần hiểu payload, nhưng restore phải có reader/migration phù hợp trước khi mở store.

## 14. Unknown field và unknown record

Đặc tả cần phân biệt:

- Unknown optional field: có thể bỏ qua nếu length/framing cho phép.
- Unknown required field: phải từ chối vì reader không thể bảo đảm semantics.
- Unknown record type: bỏ qua chỉ khi format tuyên bố record đó optional và không ảnh hưởng transaction/invariant.
- Unknown feature flag: từ chối nếu flag được đánh dấu required.

Không tự bỏ qua record lạ để validator báo PASS. Điều đó có thể khiến restore mất dữ liệu mà ứng dụng mới cần.

## 15. Canonical encoding và deterministic output

Nếu cùng một logical state có thể được encode thành nhiều byte representation, checksum của file có thể khác dù dữ liệu logic tương đương. Điều này ảnh hưởng deduplication, signature, golden fixture và so sánh backup.

Nếu cần deterministic encoding, định nghĩa:

- Thứ tự field.
- Thứ tự record khi không có sequence tự nhiên.
- Chuẩn hóa string/Unicode.
- Cách encode null/empty/default.
- Quy tắc số thực nếu có.
- Quy tắc reserved bits và padding.

Không sắp xếp lại record nếu thứ tự có ý nghĩa transaction hoặc replay.

## 16. Validation cấu trúc không thay thế invariant nghiệp vụ

Sau parse, có thể cần xác minh:

- Record ID duy nhất.
- Sequence tăng theo quy tắc.
- Reference trỏ đến record tồn tại.
- Index khớp nguồn record.
- Tombstone và version không mâu thuẫn.
- Checkpoint không vượt applied log.
- Transaction commit marker bao phủ đúng record.

Validator dùng cùng format reader nhưng cần nhận cùng logical validation rules mà restore sẽ áp dụng trước publish. Nếu validator chỉ parse file, tên kết quả nên là STRUCTURE_VALID thay vì STORE_VALID.

## 17. Backup phải xác định rõ đối tượng được sao lưu

Backup có thể là:

- Byte copy của immutable generation.
- Snapshot nhất quán của nhiều file.
- Logical export record đã parse.
- Full backup cộng incremental/WAL archive.

Các dạng này không tương đương. Với byte copy, mục tiêu là giữ nguyên byte của artifact đã commit. Với logical export, writer mới tạo một artifact theo schema/export contract và cần validation riêng.

Không gọi một bản sao file đang được writer sửa là backup nhất quán. Backup phải pin generation hoặc dùng snapshot barrier/consistent cut theo protocol.

## 18. Backup byte-preserving và không reserialize

Nếu backup là bản sao byte-level:

1. Chọn generation đã commit từ manifest.
2. Pin generation để cleanup không xóa trong lúc copy.
3. Sao chép byte sang staging backup.
4. Tính digest của source và destination.
5. Xác minh size và digest khớp.
6. Ghi backup manifest.
7. Force artifact/manifest theo durability contract.
8. Publish backup set bằng commit point.
9. Giải phóng pin sau khi backup đã commit.

Không parse rồi serialize lại trong đường backup byte-preserving. Re-serialization có thể đổi field order, padding, encoding hoặc version và làm mất khả năng byte-for-byte đối chiếu với source.

## 19. Backup manifest là một phần của format contract

Manifest backup nên ghi:

- Backup set ID và format của manifest.
- Store ID và generation ID.
- File path tương đối, size và digest.
- Original file format major/minor.
- Checkpoint/LSN và WAL range.
- Dependency giữa snapshot và log segment.
- Compression/encryption algorithm và key identifier.
- Tool/application version tạo backup.
- Timestamp và trạng thái verification.

Manifest cần có checksum hoặc chữ ký theo threat model. Nếu manifest có thể bị thay đổi cùng artifact, digest không xác thực nguồn gốc; cân nhắc ký manifest hoặc lưu catalog ở trust domain độc lập.

## 20. Backup artifact và backup envelope

Nếu backup được nén hoặc mã hóa, tách:

- Original format: byte file store.
- Backup envelope: thuật toán nén, mã hóa, nonce/IV, key ID và envelope version.
- Backup manifest: quan hệ giữa artifact, source generation và recovery metadata.

Pipeline thường là:

    original bytes -> compress -> encrypt -> backup object

Restore thực hiện theo chiều ngược:

    backup object -> authenticate/decrypt -> decompress -> original bytes

Xác minh digest của encrypted object và digest của original bytes ở đúng lớp. Không so digest của ciphertext với checksum nội bộ của file gốc.

## 21. Validator phải xác minh đúng mức mà backup/restore cam kết

Định nghĩa các mức kết quả:

| Status | Ý nghĩa |
| --- | --- |
| STRUCTURE_VALID | Header và framing hợp lệ |
| INTEGRITY_VALID | Checksum/digest đạt |
| SCHEMA_SUPPORTED | Version và feature được hỗ trợ |
| LOGIC_VALID | Invariant record/store đạt |
| RECOVERY_READY | Dependency và WAL/checkpoint đủ để restore |

Không dùng một boolean valid=true cho mọi mức. Backup catalog cần biết artifact đã được copy hay đã được verify; restore cần biết có thể mở store hay chỉ mới giải mã được bytes.

## 22. Restore phải dùng cùng parser và limits

Restore nên gọi chung format reader/validator:

1. Xác minh backup manifest.
2. Xác minh artifact digest.
3. Decrypt/decompress vào staging theo giới hạn.
4. Kiểm tra original file size.
5. Parse header/version bằng shared reader.
6. Validate record framing/checksum.
7. Kiểm tra schema và logical invariants.
8. Replay WAL nếu cần.
9. Kiểm tra transaction/checkpoint consistency.
10. Publish generation sau khi đạt toàn bộ điều kiện.

Không dùng parser restore permissive hơn validator production. Nếu restore cần hỗ trợ version cũ, compatibility adapter phải được đăng ký và kiểm thử rõ ràng.

## 23. Restore staging và atomic publish

Không giải nén trực tiếp lên store active:

    backup source
        |
        v
    isolated staging directory
        |
        v
    decrypt / decompress
        |
        v
    shared format validation
        |
        v
    WAL replay and invariant checks
        |
        v
    force and write manifest
        |
        v
    atomic publish / CURRENT switch

Staging cần có dung lượng dự phòng và nằm trên FileStore phù hợp với commit strategy. Nếu publish dùng atomic move, source và target phải ở cùng filesystem theo capability đã kiểm tra. Không xóa store active trước khi staging được xác minh và commit.

## 24. Shared code: FormatSpec

Một lớp immutable có thể giữ các hằng số và limits chung:

    final class FormatSpec {
        static final byte[] MAGIC = {
            'F', 'S', 'T', 'R'
        };
        static final int MAJOR = 1;
        static final int MINOR = 0;
        static final ByteOrder BYTE_ORDER = ByteOrder.BIG_ENDIAN;
        static final int HEADER_BYTES = 28;
        static final long MAX_FILE_BYTES = 1L << 30;
        static final int MAX_RECORD_BYTES = 16 * 1024 * 1024;

        private FormatSpec() {}
    }

Ví dụ này chỉ minh họa nơi đặt contract. Trong production, tránh để mảng MAGIC có thể bị sửa từ bên ngoài; trả defensive copy hoặc dùng hằng byte riêng. Mỗi version cần spec/codec tương ứng thay vì thay đổi hằng số làm reader cũ diễn giải sai.

## 25. Shared code: đọc đủ byte và kiểm tra record length

Một helper đọc đầy đủ fixed-size buffer:

    static void readFully(
            ReadableByteChannel channel,
            ByteBuffer buffer) throws IOException {

        int zeroProgress = 0;
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer);
            if (count < 0) {
                throw new EOFException("Record bị truncate");
            }
            if (count == 0) {
                if (++zeroProgress > 16) {
                    throw new IOException("Channel không tiến triển");
                }
                Thread.yield();
            } else {
                zeroProgress = 0;
            }
        }
    }

Sau khi parse length:

    if (recordLength < 0
            || recordLength > FormatSpec.MAX_RECORD_BYTES) {
        throw new IOException("Record length ngoài giới hạn");
    }

Trước khi tính tổng:

    long total = Math.addExact(
        headerLength,
        Math.addExact(recordLength, checksumLength)
    );

Math.addExact giúp phát hiện integer overflow. Với file lớn, ưu tiên streaming payload thay vì tạo một byte array có kích thước bằng toàn bộ file.

## 26. Shared code: validation result có phân loại

Không trả boolean duy nhất:

    enum ValidationLevel {
        STRUCTURE,
        INTEGRITY,
        SCHEMA,
        LOGICAL,
        RECOVERY_READY
    }

    final class ValidationReport {
        final ValidationLevel highestLevel;
        final List<ValidationIssue> issues;

        ValidationReport(
                ValidationLevel highestLevel,
                List<ValidationIssue> issues) {
            this.highestLevel = highestLevel;
            this.issues = Collections.unmodifiableList(
                new ArrayList<>(issues)
            );
        }
    }

ValidationIssue nên có code ổn định, file/record ID, byte offset và severity. Không đưa payload nhạy cảm vào message. Các consumer có thể quyết định hành động dựa trên code nhưng không được diễn giải lại byte format.

## 27. Chia sẻ thư viện hay chia sẻ executable?

Có hai mô hình:

**Shared library:** ứng dụng, validator, backup và restore gọi cùng codec/validation module. Ưu điểm là type-safe và không có khác biệt do process riêng; cần quản lý dependency/version đồng bộ.

**Reference validator executable/service:** mọi công cụ gửi artifact đến một validator chuẩn. Ưu điểm là policy tập trung; cần xác minh service version, availability, trust boundary và khả năng xử lý file lớn.

Có thể kết hợp: shared library cho parser/codec và một conformance suite bắt buộc cho mọi consumer. Tránh copy-paste implementation giữa các repository.

## 28. Schema evolution và migration

Khi thay đổi format:

1. Tạo version/spec mới.
2. Định nghĩa compatibility matrix.
3. Thêm reader hoặc adapter cho version cũ nếu cần.
4. Thêm golden fixtures của cả version cũ và mới.
5. Kiểm thử validator, backup và restore cùng fixtures.
6. Chạy migration trên bản sao.
7. Validate output bằng reader version mới.
8. Publish generation mới sau commit point.
9. Giữ backup nguồn theo retention.

Không để backup tool tự nâng version trong lúc copy. Backup byte-preserving giữ nguyên source; migration là một operation riêng có output format và provenance rõ.

## 29. Compatibility matrix dùng chung

Một bảng policy nên được version hóa:

| Format | App reader | Validator | Backup | Restore |
| --- | --- | --- | --- | --- |
| v1 | Read/write theo policy | Validate v1 | Copy v1 | Restore v1 |
| v2 | Adapter v1 nếu hỗ trợ | Validate v1/v2 | Copy byte version | Restore v2 hoặc migrate |
| Unknown major | Reject | Unsupported | Có thể archive opaque nếu policy cho phép | Không publish |
| Unknown required feature | Reject | Reject | Không báo verified | Reject |

Backup opaque một artifact không hiểu format chỉ có thể được gọi là archived/copied, không phải semantically verified. Phải ghi rõ trạng thái này trong catalog.

## 30. Golden fixtures và conformance suite

Tạo fixture chuẩn:

- File hợp lệ nhỏ nhất.
- File có nhiều record.
- Mỗi record type được hỗ trợ.
- Mỗi major/minor version.
- Optional field/feature.
- Unknown optional và unknown required.
- Checksum đúng và sai.
- Truncate ở header, record và footer.
- Length âm, overflow và vượt giới hạn.
- Record sequence sai.
- File có trailing bytes theo từng EOF policy.

Mỗi fixture có expected result và digest được lưu trong test source control. Writer, validator, backup và restore phải chạy cùng bộ fixture hoặc test contract tương đương.

## 31. Round-trip test độc lập

Round-trip:

    logical records
        -> writer
        -> file bytes
        -> validator
        -> backup
        -> restore
        -> reader
        -> logical records

So sánh kết quả với oracle độc lập được tạo từ input fixture, không chỉ gọi cùng một serializer để tạo expected output. Nếu writer và reader cùng có một bug, round-trip nội bộ vẫn có thể pass.

Kiểm tra:

- Logical records và sequence.
- File size và digest khi backup byte-preserving.
- Manifest/dependency.
- Checkpoint/WAL replay.
- Business invariant sau restore.

## 32. Corruption và mutation tests

Đột biến byte có kiểm soát:

- Thay magic/version.
- Thay header length/payload length.
- Thay type/flags.
- Cắt file ở mọi boundary.
- Thay payload mà không cập nhật checksum.
- Thay checksum.
- Thêm trailing bytes.
- Lặp hoặc đảo sequence.

Validator và restore phải cho kết quả tương thích theo cùng policy. Nếu validator báo integrity valid nhưng restore reject cùng artifact, phải giải thích khác biệt bằng một tầng validation rõ ràng; không để behavior bất ngờ.

## 33. Kiểm thử backup không thay đổi source

Trước backup:

- Pin generation đã commit.
- Ghi source size và digest.
- Ghi manifest version và checkpoint.

Sau backup:

- Xác minh source size/digest không đổi.
- Xác minh destination size/digest khớp.
- Xác minh manifest mô tả đúng source version.
- Xác minh backup set chỉ được publish sau khi đủ artifact.
- Giải phóng pin sau commit.

Inject lỗi giữa copy, checksum, manifest write, force và publish. Backup dở không được xuất hiện như backup hoàn chỉnh; source phải còn nguyên.

## 34. Kiểm thử restore dùng cùng rule với validator

Chạy cùng artifact qua validator và restore:

- Valid fixture phải qua cả hai ở các level được công bố.
- Corrupt fixture phải bị từ chối tại cùng boundary.
- Unsupported version phải có cùng compatibility status.
- File vượt limits phải bị từ chối trước allocation không kiểm soát.
- Restore không được publish nếu logical/transactional validation thất bại.

Có thể restore dùng thêm business checks, nhưng các kiểm tra format/integrity cốt lõi phải được chia sẻ. Báo cáo nên tách STRUCTURE_VALID, INTEGRITY_VALID, LOGIC_VALID và RECOVERY_READY.

## 35. Kiểm thử incremental backup và dependency chain

Incremental backup cần ghi rõ base generation và range thay đổi:

- Base snapshot ID và digest.
- Previous backup ID.
- WAL/log sequence bắt đầu và kết thúc.
- Segment list và checksum.
- Schema/format version.
- Dependency chain.

Test:

- Thiếu một incremental segment.
- Chain trỏ sai base.
- WAL gap hoặc overlap.
- Một segment bị thay digest.
- Restore áp dụng incremental hai lần.
- Restore dừng giữa chừng rồi retry.

Restore phải phát hiện chain không đầy đủ và không publish một state thiếu dữ liệu. Retry cần idempotent hoặc chạy trên staging mới.

## 36. Integrity của manifest và provenance

Manifest cần bảo vệ mối liên hệ giữa:

- Store/generation ID.
- File path và digest.
- Format version.
- Checkpoint/sequence.
- Backup set và dependency.

Nếu threat model bao gồm attacker có thể sửa backup, ký manifest bằng key được bảo vệ độc lập hoặc lưu catalog trong trust domain khác. Kiểm tra chữ ký trước khi tin path, algorithm và dependency do manifest cung cấp.

Không cho manifest không tin cậy quyết định path tùy ý trên filesystem. Path phải được resolve dưới backup root theo policy, từ chối traversal và symlink ngoài phạm vi.

## 37. Compression, encryption và format boundary

Đặt giới hạn ở cả hai phía:

- Kích thước ciphertext/object.
- Kích thước plaintext sau decrypt/decompress.
- Tỷ lệ giải nén tối đa.
- CPU/time budget.
- Key ID và algorithm được hỗ trợ.

Một artifact nhỏ có thể giải nén thành dữ liệu rất lớn. Không cấp phát theo uncompressed length chưa được kiểm tra. Sau giải mã/giải nén, chạy shared format parser trên original bytes.

Nếu encryption key bị thiếu hoặc authentication tag không hợp lệ, dừng restore. Không chuyển lỗi giải mã thành file rỗng.

## 38. Error taxonomy dùng chung

Dùng code lỗi ổn định:

| Code | Ý nghĩa | Hành động |
| --- | --- | --- |
| FORMAT_MAGIC_INVALID | Sai loại file | Reject |
| FORMAT_VERSION_UNSUPPORTED | Version không hỗ trợ | Chọn reader/migration phù hợp |
| FORMAT_LENGTH_INVALID | Length sai hoặc vượt limit | Reject và giữ evidence |
| FORMAT_TRUNCATED | EOF trước boundary | Corruption |
| CHECKSUM_MISMATCH | Integrity thất bại | Quarantine/restore |
| UNKNOWN_REQUIRED_FEATURE | Reader không hiểu feature bắt buộc | Reject |
| SCHEMA_INVALID | Field/type không hợp lệ | Reject |
| LOGICAL_INVARIANT_FAILED | Dữ liệu logic mâu thuẫn | Không publish |
| BACKUP_DEPENDENCY_MISSING | Thiếu base/log/key | Backup set chưa restore-ready |
| RESTORE_PUBLISH_FAILED | Staging chưa được commit | Giữ active store cũ |

Validator, backup và restore nên dùng chung error code cho cùng nguyên nhân. Log thêm operation ID, file ID, offset và version; không dựa vào message string để automation.

## 39. Observability và audit

Ghi nhận:

- Format major/minor.
- Reader/writer/tool version.
- File/generation/backup ID.
- Validation level và issue code.
- Bytes scanned/copied/restored.
- Checksum algorithm và digest identifier.
- Recovery checkpoint/WAL range.
- Stage duration và outcome.
- Manifest signature verification.

Không log payload hoặc secret. Với một artifact lớn, log tiến độ theo chunk và chỉ publish kết quả verified khi toàn bộ file/chain đạt điều kiện.

## 40. Checklist format contract dùng chung

- [ ] Có đặc tả format versioned, field offset/length và byte order rõ.
- [ ] Writer/reader/validator dùng chung codec hoặc reference implementation.
- [ ] Limits được định nghĩa và áp dụng trước allocation.
- [ ] Checksum coverage và algorithm được thống nhất.
- [ ] Unknown field/record/feature có policy.
- [ ] Schema và logical invariants được tách tầng.
- [ ] Backup chọn generation đã commit và pin trong lúc copy.
- [ ] Byte-preserving backup không reserialize source.
- [ ] Backup manifest ghi digest, version và dependencies.
- [ ] Compression/encryption envelope có limits và version riêng.
- [ ] Restore xác minh artifact và dùng shared parser.
- [ ] Restore chạy trên staging và publish sau validation.
- [ ] Compatibility matrix và migration được kiểm thử.
- [ ] Golden fixtures được dùng bởi validator, backup và restore.
- [ ] Corruption, truncation, length overflow và chain gap được test.
- [ ] Backup/restore retry và crash recovery được xác minh.
- [ ] Error code và validation level nhất quán.
- [ ] Source artifact không bị thay đổi trong backup.

Giữ validator, backup và restore dùng chung quy tắc định dạng bắt đầu từ một format contract có version, framing, limits và integrity rules rõ ràng. Validator và restore phải dùng cùng parser và policy cốt lõi; backup phải bảo toàn đúng artifact đã commit và ghi manifest mô tả đầy đủ nguồn gốc, version cùng dependency. Khi mọi consumer chạy cùng conformance fixtures và restore chỉ publish sau khi integrity, schema, transaction và invariant đạt, hệ thống tránh được tình trạng mỗi công cụ hiểu một kiểu về cùng dữ liệu.
