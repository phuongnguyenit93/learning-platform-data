# Xây dựng bộ mã hóa và giải mã với kiểm tra định dạng

Một repository lưu trữ trên tệp cần có bộ mã hóa và giải mã xác định rõ cách chuyển dữ liệu nghiệp vụ thành byte và cách khôi phục byte thành record. Nếu writer và reader không thống nhất về header, version, byte order, record length, checksum hoặc giới hạn kích thước, file có thể được ghi thành công nhưng không đọc lại được, hoặc một file hỏng lại được chấp nhận như dữ liệu hợp lệ.

Codec phải làm nhiều hơn việc gọi putInt() và getInt(). Nó cần kiểm tra magic/version, từ chối feature không hỗ trợ, kiểm soát length trước khi cấp phát, đọc đủ byte, phát hiện truncate, xác minh checksum, xác thực record type và bảo vệ invariant của sequence. Encoder cũng phải tạo output theo cùng contract, giới hạn kích thước và chỉ publish file sau khi ghi, force và xác minh hoàn tất.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Bộ codec là nền tảng cho ghi nguyên tử, kiểm soát toàn vẹn, versioning, backup và recovery; vì vậy format cần ổn định, có thể kiểm thử và không phụ thuộc layout object trong bộ nhớ.

Sau bài học, người học có thể:

- Thiết kế format nhị phân có magic, version, header và record framing.
- Xây dựng API encode/decode với contract rõ ràng.
- Quy định byte order, kiểu số, flags và encoding chuỗi.
- Kiểm tra length và giới hạn trước khi cấp phát bộ nhớ.
- Đọc/ghi đủ byte trên channel và phát hiện zero-progress.
- Tính và xác minh CRC32C trên đúng vùng byte.
- Phân biệt lỗi cấu trúc, integrity, schema và invariant nghiệp vụ.
- Xử lý version và record type không được hỗ trợ.
- Dùng codec chung cho repository, validator, backup và restore.
- Ghi file tạm, force, kiểm tra và publish theo commit protocol.
- Xây dựng golden vectors, round-trip, mutation và property tests.

## 1. Vai trò của encoder và decoder

Encoder chuyển model lưu trữ thành byte theo một format đã công bố. Decoder thực hiện chiều ngược lại và phải từ chối byte không tuân theo format.

Một codec tốt có các thuộc tính:

- Deterministic: cùng dữ liệu và cùng version tạo cùng byte output nếu format yêu cầu canonical encoding.
- Bounded: không cấp phát hoặc xử lý vượt giới hạn đã định.
- Strict: không âm thầm bỏ qua byte hoặc field bắt buộc không hiểu.
- Versioned: nhận biết format version và policy tương thích.
- Verifiable: có thể kiểm tra framing, checksum và invariant.
- Symmetric: encoder tạo đúng format mà decoder hiểu.

Encoder không nên quyết định transaction commit. Nó chỉ tạo bytes; repository chịu trách nhiệm force và publish theo durability protocol.

## 2. Tách model, payload codec và file codec

Nên chia thành ba lớp:

| Thành phần | Trách nhiệm |
| --- | --- |
| Domain/storage model | Biểu diễn record mà ứng dụng cần |
| Payload codec | Mã hóa field của từng record type |
| File codec | Header, framing, version, length, checksum và EOF |

Ví dụ UserRecord có thể được encode bởi UserPayloadCodec. FileCodec thêm record type, sequence, length và CRC32C. Cách tách này cho phép thay đổi payload schema có kiểm soát mà không viết lại logic đọc header và checksum.

Không ghi trực tiếp Java object memory layout hoặc serialize tùy ý domain object graph. Object layout có thể đổi theo JDK, class version và runtime; file format phải độc lập với những thay đổi đó.

## 3. Định nghĩa format mẫu dùng trong bài

Để ví dụ có thể đối chiếu, bài dùng một format nhị phân đơn giản:

**Header file: 28 byte**

| Field | Bytes | Ý nghĩa |
| --- | ---: | --- |
| Magic | 4 | Nhận diện file store |
| Major version | 2 | Unsigned 16-bit |
| Minor version | 2 | Unsigned 16-bit |
| Flags | 4 | Unsigned 32-bit feature flags |
| Payload length | 8 | Signed 64-bit không âm, tổng byte của vùng record |
| Record count | 4 | Unsigned 32-bit |
| Header CRC32C | 4 | Unsigned 32-bit CRC của 24 byte đầu |

**Record prefix: 16 byte**

| Field | Bytes | Ý nghĩa |
| --- | ---: | --- |
| Type | 1 | Unsigned 8-bit record type |
| Flags | 1 | Unsigned 8-bit flags |
| Reserved | 2 | Unsigned 16-bit, phải bằng 0 trong version này |
| Payload length | 4 | Signed 32-bit không âm, số byte payload |
| Sequence | 8 | Signed 64-bit không âm, số thứ tự record |

Sau prefix là payload có độ dài đã khai báo, tiếp theo là CRC32C 4 byte tính trên toàn bộ prefix và payload. Tất cả số nguyên dùng BIG_ENDIAN. Payload length không bao gồm record prefix hoặc CRC.

Đây là format minh họa. Khi dùng trong sản phẩm, đặc tả phải cố định mọi offset, signedness, reserved bits, checksum coverage và EOF policy.

## 4. Magic bytes và nhận diện file

Magic bytes giúp phân biệt file store với file khác hoặc file bị đọc nhầm. Decoder phải kiểm tra magic trước khi xử lý length hoặc payload.

Nếu magic không khớp:

- Báo lỗi FORMAT_MAGIC_INVALID.
- Không thử đoán format dựa trên extension.
- Không tự chuyển sang parser khác nếu không có registry được cấu hình rõ.
- Giữ nguyên file để điều tra.

Magic không phải cơ chế xác thực nguồn gốc. Attacker có thể sao chép magic vào file giả; checksum, chữ ký và trust boundary có vai trò riêng.

## 5. Version và feature flags

Major version xác định tương thích cấu trúc. Minor version chỉ được dùng cho thay đổi tương thích theo policy đã công bố. Feature flags mô tả các tính năng payload hoặc record mà reader cần hiểu.

Decoder cần:

1. Đọc major/minor.
2. Từ chối major không hỗ trợ.
3. Kiểm tra minor theo compatibility matrix.
4. Từ chối unknown required flags.
5. Chỉ bỏ qua unknown optional flags khi format cho phép.

Không giả định version cao hơn luôn tương thích. Validator và restore phải dùng cùng policy để tránh trường hợp một công cụ báo hợp lệ trong khi ứng dụng từ chối.

## 6. Byte order và biểu diễn số

Byte order phải được đặt tường minh. Java ByteBuffer mặc định là BIG_ENDIAN, nhưng nên gọi order() để làm rõ contract:

    ByteBuffer header = ByteBuffer.allocate(HEADER_BYTES)
        .order(ByteOrder.BIG_ENDIAN);

Đặc tả phải xác định:

- Độ rộng mỗi số nguyên.
- Signed hay unsigned.
- Byte order.
- Cách biểu diễn boolean, enum và flags.
- Giá trị reserved.
- Quy tắc overflow và giá trị ngoài miền.

Ví dụ format mẫu dùng unsigned interpretation cho CRC32C 32 bit, nhưng lưu trong Java int. Khi so sánh, chuyển sang long bằng Integer.toUnsignedLong().

## 7. Record type registry

Không lấy tên class từ file rồi gọi reflection để tạo object. Dùng registry tường minh:

    enum RecordType {
        USER((byte) 1),
        INDEX_ENTRY((byte) 2),
        TOMBSTONE((byte) 3);

        final byte code;

        RecordType(byte code) {
            this.code = code;
        }
    }

Decoder ánh xạ code sang payload codec đã đăng ký. Record type lạ phải bị từ chối, trừ khi format định nghĩa rõ một nhóm record optional có thể bỏ qua an toàn.

## 8. Giới hạn là một phần của codec contract

Giới hạn cần có:

- MAX_FILE_BYTES.
- MAX_RECORD_BYTES.
- MAX_RECORD_COUNT.
- MAX_HEADER_BYTES.
- MAX_STRING_BYTES.
- MAX_COLLECTION_ITEMS.
- Maximum total decoded bytes.

Ví dụ:

    final class CodecLimits {
        static final long MAX_FILE_BYTES = 512L * 1024 * 1024;
        static final long MAX_PAYLOAD_BYTES = MAX_FILE_BYTES - 28;
        static final int MAX_RECORD_BYTES = 8 * 1024 * 1024;
        static final long MAX_RECORD_COUNT = 5_000_000L;
    }

Các số chỉ minh họa. Giới hạn thật phải dựa trên kích thước dữ liệu hợp lệ, memory budget, latency và threat model. Validator, reader và restore cần dùng cùng policy hoặc policy versioned có giải thích.

## 9. Kiểm tra length trước allocation

Không cấp phát theo length chưa được kiểm tra:

    int length = input.readInt();
    byte[] payload = new byte[length];

Một file hỏng có thể khai báo length âm, rất lớn hoặc gây overflow khi cộng header, payload và checksum.

Thứ tự an toàn:

1. Đọc fixed header vào buffer có kích thước cố định.
2. Parse length.
3. Kiểm tra length không âm.
4. Kiểm tra length không vượt MAX_RECORD_BYTES.
5. Dùng Math.addExact() để tính tổng kích thước.
6. So sánh với remaining bytes hoặc file size nếu có.
7. Sau đó mới cấp phát buffer bounded hoặc stream payload.

Nếu file lớn, không đọc toàn bộ vào byte array. Dùng streaming channel và buffer có kích thước giới hạn.

## 10. API encode/decode có contract rõ ràng

Một API có thể tách:

    interface FileCodec {
        void encode(
            FileChannel output,
            Iterable<StoredRecord> records
        ) throws IOException;

        DecodedFile decode(
            FileChannel input,
            CodecLimits limits
        ) throws IOException;
    }

Phải ghi rõ ownership của channel. Ví dụ trên không tự đóng channel; caller quản lý try-with-resources. Điều này giúp repository có thể giữ channel mở để force hoặc phối hợp với lock.

Với file lớn, thay Iterable bằng Iterator hoặc Stream có lifecycle rõ ràng. Không giữ toàn bộ record trong RAM chỉ để encode một file.

## 11. Đọc đủ byte từ channel

ReadableByteChannel.read() có thể đọc ít hơn số byte yêu cầu. Decoder phải lặp đến khi buffer đầy hoặc EOF:

    static void readFully(
            ReadableByteChannel channel,
            ByteBuffer buffer) throws IOException {

        int zeroProgress = 0;
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer);
            if (count < 0) {
                throw new EOFException("File bị truncate");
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

Giới hạn zero-progress tránh vòng lặp vô hạn nếu provider hoặc test double liên tục trả 0. Với non-blocking channel, cần thiết kế readiness/select thay vì dùng vòng lặp blocking đơn giản này.

## 12. Ghi đủ byte

WritableByteChannel.write() cũng có thể ghi ít hơn số byte trong buffer:

    static void writeFully(
            WritableByteChannel channel,
            ByteBuffer buffer) throws IOException {

        int zeroProgress = 0;
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer);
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

Không coi một lần write() trả về mà không ném lỗi là đã ghi hết payload. Test cần mô phỏng short write và zero-progress.

## 13. Tính CRC32C cho header

Header CRC bao phủ 24 byte đầu: magic, version, flags, payload length và record count. CRC field không nằm trong vùng được hash.

    static int crc32c(byte[] bytes, int offset, int length) {
        CRC32C crc = new CRC32C();
        crc.update(bytes, offset, length);
        return (int) crc.getValue();
    }

CRC32C có trong JDK 9 trở lên. Nếu module phải chạy trên runtime cũ hơn, cần một implementation CRC32C tương thích đã được kiểm chứng hoặc nâng runtime; không thay bằng CRC32 mà vẫn giữ cùng format identifier.

Khi encode:

1. Ghi 24 byte đầu vào buffer.
2. Tạo byte array hoặc duplicate chứa đúng 24 byte đó.
3. Tính CRC32C.
4. Ghi CRC vào 4 byte cuối.

Khi decode, tính lại trên cùng 24 byte và so sánh. Nếu hai phía khác coverage dù cùng thuật toán, mọi file sẽ bị báo lỗi hoặc corruption không được phát hiện.

## 14. CRC32C cho record

CRC record bao phủ prefix 16 byte cộng payload. CRC field 4 byte không nằm trong vùng hash.

    static int recordCrc(byte[] prefix, byte[] payload) {
        CRC32C crc = new CRC32C();
        crc.update(prefix, 0, prefix.length);
        crc.update(payload, 0, payload.length);
        return (int) crc.getValue();
    }

Với payload rất lớn, cập nhật CRC theo chunk thay vì gom thành một mảng lớn. CRC32C phát hiện lỗi ngẫu nhiên; nó không chống attacker có thể thay payload và tính lại CRC.

## 15. Khi nào cần digest hoặc MAC?

Chọn integrity primitive theo threat model:

| Cơ chế | Mục đích |
| --- | --- |
| CRC32C | Phát hiện lỗi byte ngẫu nhiên với chi phí thấp |
| SHA-256 | Digest nội dung để đối chiếu hoặc nhận diện artifact |
| HMAC | Xác thực integrity bằng secret key |
| Digital signature | Xác minh nguồn gốc bằng public key |

Không gọi CRC là chữ ký. Nếu manifest và file đều nằm trong vùng attacker có thể sửa, checksum đặt cạnh file không chứng minh nguồn gốc.

## 16. Decoder header theo thứ tự

Decoder đọc đúng 28 byte header, kiểm tra CRC và version trước khi xử lý payload:

    static FileHeader decodeHeader(
            ReadableByteChannel channel,
            CodecLimits limits) throws IOException {

        ByteBuffer raw = ByteBuffer.allocate(28)
            .order(ByteOrder.BIG_ENDIAN);
        readFully(channel, raw);
        raw.flip();

        byte[] bytes = new byte[28];
        raw.get(bytes);

        ByteBuffer fields = ByteBuffer.wrap(bytes)
            .order(ByteOrder.BIG_ENDIAN);

        byte[] magic = new byte[4];
        fields.get(magic);
        if (!Arrays.equals(magic, MAGIC)) {
            throw new FormatException("FORMAT_MAGIC_INVALID");
        }

        int major = Short.toUnsignedInt(fields.getShort());
        int minor = Short.toUnsignedInt(fields.getShort());
        long flags = Integer.toUnsignedLong(fields.getInt());
        long payloadLength = fields.getLong();
        long recordCount = Integer.toUnsignedLong(fields.getInt());
        long expectedCrc = Integer.toUnsignedLong(fields.getInt());

        long actualCrc = Integer.toUnsignedLong(
            crc32c(bytes, 0, 24)
        );
        if (actualCrc != expectedCrc) {
            throw new FormatException("HEADER_CHECKSUM_MISMATCH");
        }

        validateVersionAndFlags(major, minor, flags);
        if (payloadLength < 0
                || payloadLength > limits.maxPayloadBytes
                || recordCount > limits.maxRecordCount) {
            throw new FormatException("HEADER_LIMIT_EXCEEDED");
        }

        return new FileHeader(
            major, minor, flags, payloadLength, recordCount
        );
    }

Đây là ví dụ rút gọn; MAGIC, FormatException, FileHeader và CodecLimits là kiểu của ứng dụng. Khi dùng FileChannel, cần so sánh kích thước file với HEADER_BYTES + payloadLength bằng Math.addExact() trước khi parse sâu.

## 17. Decoder record

Với mỗi record:

1. Đọc đủ prefix 16 byte.
2. Parse type, flags, reserved, payload length và sequence.
3. Từ chối reserved bits không được hỗ trợ.
4. Kiểm tra record length.
5. Đọc payload và CRC.
6. Tính CRC trên raw prefix và payload.
7. So sánh CRC.
8. Dispatch theo record type registry.
9. Validate payload schema và logical rules.

Không dispatch trước khi checksum đạt. Nếu payload codec tạo object trước checksum, object đó không được đưa vào application state hoặc side effect.

## 18. Kiểm tra sequence và record count

Header khai báo record count. Decoder cần đếm số record thực tế và xác nhận bằng nhau. Sequence cần theo quy tắc đã định nghĩa, ví dụ tăng đơn điệu hoặc có gap hợp lệ theo record type.

Không giả định sequence bắt đầu từ 1 nếu format không nói vậy. Không dùng timestamp thay thế sequence khi cần xác định thứ tự transaction.

Sau record cuối:

- Số record thực tế phải bằng header count.
- Số byte đã tiêu thụ phải bằng payload length.
- EOF phải đúng policy.
- Không có trailing bytes ngoài format.

Điều này phát hiện header khai báo sai count, record bị thiếu và byte thừa.

## 19. Unknown record type và reserved flags

Nếu type không có trong registry:

- Từ chối mặc định.
- Chỉ skip khi format version định nghĩa record đó optional và framing vẫn cho phép bỏ qua.
- Không bỏ qua transaction record, tombstone hoặc metadata ảnh hưởng recovery.

Reserved bits phải bằng 0 trong version hiện tại. Khi thêm feature, tăng version hoặc định nghĩa bit tương thích. Không diễn giải reserved bit theo ý riêng của từng tool.

## 20. Mã hóa chuỗi UTF-8

Format cần xác định UTF-8 và quy tắc xử lý byte không hợp lệ. Java String.getBytes(UTF_8) có thể thay thế một số chuỗi surrogate lỗi tùy API path; nếu yêu cầu strict validation, dùng CharsetEncoder với CodingErrorAction.REPORT.

Khi decode, dùng CharsetDecoder với REPORT để từ chối malformed hoặc unmappable input:

    CharsetDecoder decoder = StandardCharsets.UTF_8
        .newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

Giới hạn byte length trước khi decode. Giới hạn ký tự sau decode cũng có thể cần thiết vì số byte và số UTF-16 code units không bằng nhau.

## 21. Null, empty và default phải khác nhau rõ ràng

Format phải phân biệt:

- Field không xuất hiện.
- Field xuất hiện với length 0.
- Field có giá trị null.
- Field có giá trị mặc định.

Không dùng length 0 để biểu diễn null nếu format không quy định rõ. Với field optional, dùng presence flag hoặc field tag. Khi schema evolve, quy tắc default phải ổn định để reader cũ và mới hiểu cùng một dữ liệu.

## 22. Payload codec theo record type

Ví dụ registry:

    interface PayloadCodec<T> {
        byte[] encode(T value) throws IOException;
        T decode(ByteBuffer payload) throws IOException;
    }

Registry giữ mapping từ code sang codec đã biết:

    Map<Byte, PayloadCodec<?>> codecs = new HashMap<>();
    codecs.put(USER_CODE, userCodec);
    codecs.put(INDEX_CODE, indexCodec);

Không nạp class theo tên lấy từ file. Mỗi codec cần tự kiểm tra field length, enum range, nullability và trailing bytes trong payload.

## 23. Không chấp nhận trailing bytes trong payload một cách vô tình

Sau khi decode payload, xác minh buffer đã được tiêu thụ đúng theo schema:

    if (payloadBuffer.hasRemaining()) {
        throw new FormatException("PAYLOAD_TRAILING_BYTES");
    }

Nếu schema có extension fields, parser phải đọc theo tag/length và áp dụng unknown-field policy. Không bỏ qua byte còn lại chỉ để test pass.

## 24. Encode record có giới hạn

Encoder cần xác minh payload trước khi ghi:

- Payload không null nếu schema yêu cầu.
- Payload length không vượt MAX_RECORD_BYTES.
- Record type có codec.
- Flags chỉ chứa bit được hỗ trợ.
- Sequence hợp lệ.
- Tổng payload không vượt MAX_FILE_BYTES.

Một record payload có thể được encode thành byte array nếu có giới hạn nhỏ và rõ. Với payload lớn, dùng streaming encoder và cập nhật checksum theo chunk.

## 25. Viết header khi chưa biết payload length

Nếu file header chứa tổng payload length và record count, encoder có thể:

1. Tạo temp file mới.
2. Ghi 28 byte placeholder header.
3. Encode từng record nối tiếp và đếm byte/count.
4. Kiểm tra giới hạn tổng.
5. Tạo header cuối cùng và CRC.
6. Ghi đè header tại offset 0.
7. Force temp file.
8. Validate temp bằng decoder.
9. Publish bằng atomic replace theo repository protocol.

Placeholder chỉ tồn tại trong file staging. Nếu process crash trước khi ghi header cuối, file đó không được manifest tham chiếu và không được coi là committed.

## 26. Encoder streaming trên FileChannel

Pseudo-code:

    channel.position(HEADER_BYTES);
    long payloadBytes = 0;
    long recordCount = 0;

    for (StoredRecord record : records) {
        ByteBuffer encoded = encodeRecord(record, limits);
        int size = encoded.remaining();
        payloadBytes = Math.addExact(payloadBytes, size);

        if (payloadBytes > limits.maxPayloadBytes) {
            throw new FormatException("FILE_LIMIT_EXCEEDED");
        }

        writeFully(channel, encoded);
        recordCount++;
    }

    ByteBuffer header = encodeHeader(payloadBytes, recordCount);
    channel.position(0);
    writeFully(channel, header);
    channel.force(true);

Đây là skeleton; production cần kiểm tra recordCount không vượt limit, xử lý exception/close, xác minh output bằng decoder và chỉ publish temp sau validation. Không ghi trực tiếp vào file active.

## 27. Decoder không nên tạo side effect

Decoder nên là pure transformation từ bytes thành record hoặc validation events. Nó không nên:

- Ghi file khác.
- Cập nhật index active.
- Gọi service bên ngoài.
- Gửi message.
- Publish record vào repository trước khi checksum/schema đạt.

Restore có thể dùng RecordConsumer để ghi vào staging, nhưng consumer chỉ được gọi sau khi record hiện tại đã qua framing và checksum. Publish toàn bộ store chỉ diễn ra sau khi mọi validation và transaction checks đạt.

## 28. Phân loại lỗi codec

Dùng error code ổn định:

| Code | Ý nghĩa |
| --- | --- |
| FORMAT_MAGIC_INVALID | Magic không khớp |
| FORMAT_VERSION_UNSUPPORTED | Major/minor không hỗ trợ |
| FORMAT_FLAGS_UNSUPPORTED | Có required feature lạ |
| FORMAT_LENGTH_INVALID | Length âm, overflow hoặc vượt limit |
| FORMAT_TRUNCATED | EOF trước boundary |
| HEADER_CHECKSUM_MISMATCH | Header CRC sai |
| RECORD_CHECKSUM_MISMATCH | Record CRC sai |
| RECORD_TYPE_UNKNOWN | Type không có trong registry |
| RECORD_SEQUENCE_INVALID | Sequence sai quy tắc |
| PAYLOAD_SCHEMA_INVALID | Payload không đúng schema |
| PAYLOAD_TRAILING_BYTES | Còn byte chưa được giải thích |
| FILE_TRAILING_BYTES | Có byte thừa ngoài file framing |

Không dùng exception message làm API. Exception nên mang error code, file ID, record index và byte offset; tránh log payload nhạy cảm.

## 29. Tích hợp codec với repository

Repository chịu trách nhiệm:

- Resolve Path trong storage root theo policy.
- Mở file bằng FileChannel.
- Giữ lock hoặc generation pin phù hợp.
- Gọi codec.
- Kiểm tra file identity và metadata nếu cần.
- Force và publish theo commit protocol.
- Ghi audit/metrics.

Codec chịu trách nhiệm:

- Diễn giải byte.
- Kiểm tra format/version/length/checksum.
- Encode/decode payload.
- Báo lỗi có cấu trúc.

Tách trách nhiệm giúp test codec không cần filesystem thật và test repository có thể inject I/O failures.

## 30. Đọc file an toàn từ Path

Mở FileChannel READ và dùng cùng handle để kiểm tra size và decode:

    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {

        long size = channel.size();
        if (size < HEADER_BYTES || size > limits.maxFileBytes) {
            throw new FormatException("FILE_SIZE_INVALID");
        }

        DecodedFile decoded = codec.decode(channel, limits);
    }

Điều này tránh một số race giữa Files.size(path) rồi mở lại path. Nếu writer có thể thay đổi cùng file, vẫn cần immutable generation hoặc lock/pin protocol. File size check không thay thế payload length validation.

## 31. Ghi an toàn bằng temp file và atomic publish

Một quy trình repository:

1. Tạo temp file duy nhất trong cùng directory với target.
2. Encode bằng codec.
3. Force temp file.
4. Đọc lại temp bằng decoder dùng cùng format contract.
5. Xác minh record count, sequence và digest.
6. Atomic move temp sang generation name hoặc cập nhật manifest/pointer.
7. Đồng bộ directory metadata nếu durability contract và platform cho phép.
8. Chỉ sau commit point mới trả thành công.

Nếu ATOMIC_MOVE không được hỗ trợ, không âm thầm copy rồi delete mà vẫn tuyên bố atomic. Dùng generation/manifest protocol đã được thiết kế hoặc từ chối operation.

## 32. Golden byte vectors

Golden vector là file byte cố định với expected decoded result. Chúng giúp phát hiện thay đổi ngoài ý muốn trong encoder.

Tối thiểu cần:

- Header hợp lệ tối thiểu.
- Một record cho mỗi type.
- Nhiều record và sequence.
- Giá trị biên của integer.
- Chuỗi UTF-8 hợp lệ.
- Field optional và empty.
- Version cũ được hỗ trợ.
- File checksum đúng.

Test encoder phải so byte output với golden vector. Test decoder phải đọc golden vector độc lập, không chỉ decode output vừa được encoder tạo.

## 33. Round-trip test và oracle độc lập

Round-trip:

    model -> encode -> bytes -> decode -> model

Round-trip chỉ chứng minh encoder và decoder đồng ý với nhau. Nếu cả hai cùng dùng sai offset hoặc checksum coverage, test vẫn có thể pass.

Vì vậy cần oracle độc lập:

- Golden bytes được tạo theo đặc tả.
- Expected field values viết tường minh.
- Test vector từ implementation tham chiếu khác nếu có.
- Kiểm tra offset/length bằng assertions độc lập.

So sánh logical model và byte representation theo đúng contract.

## 34. Mutation và corruption tests

Tạo fixture lỗi bằng cách thay đổi:

- Magic.
- Major/minor version.
- Flags/reserved bits.
- Header length/payload length.
- Record type.
- Record sequence.
- Payload byte.
- Header/record CRC.
- EOF ở giữa header/prefix/payload/CRC.
- Trailing bytes.

Mỗi mutation cần expected error code và byte offset. Không chỉ assert IOException chung chung.

## 35. Property-based và fuzz testing

Property test có thể sinh record hợp lệ trong giới hạn rồi kiểm tra:

- Decode(Encode(model)) tương đương model.
- Encode cùng model tạo byte giống nhau nếu canonical.
- Decode không vượt limits.
- Input bất kỳ hoặc malformed không làm process crash/OOM.
- Parser luôn tiến triển hoặc trả lỗi có giới hạn.

Fuzz test nên chạy trong process có memory/time budget. Ghi seed và input gây lỗi để tái lập. Không fuzz trực tiếp trên file dữ liệu production.

## 36. Kiểm thử giới hạn và integer overflow

Các trường hợp:

- Length bằng 0.
- Length bằng MAX_RECORD_BYTES.
- Length lớn hơn giới hạn một byte.
- Length âm.
- Header length cộng payload length overflow.
- Record count vượt giới hạn.
- Tổng payload vượt MAX_FILE_BYTES.
- File nhỏ hơn header.
- File size lớn hơn declared total.

Dùng Math.addExact() và kiểm tra signed/unsigned conversion. Không chuyển long thành int trước khi xác minh giá trị nằm trong miền int.

## 37. Version compatibility tests

Tạo matrix:

| Reader | File | Kết quả |
| --- | --- | --- |
| v1 | v1 | Đọc |
| v1 | v2 major | Reject |
| v2 | v1 | Đọc qua adapter nếu hỗ trợ |
| v2 | v2 minor optional feature | Đọc theo policy |
| v2 | Unknown required flag | Reject |

Validator, backup và restore cần dùng cùng compatibility policy. Backup opaque có thể copy artifact chưa hiểu nhưng phải ghi trạng thái COPIED_UNVERIFIED, không ghi VALID.

## 38. Streaming test cho file lớn

Kiểm tra:

- Memory usage không tăng theo toàn bộ file size.
- Buffer có giới hạn.
- Record lớn nhất hợp lệ được đọc/ghi.
- Record vượt limit bị từ chối trước allocation.
- Short read/write được xử lý.
- Channel error giữa payload được báo đúng.
- Checksum được cập nhật theo chunk.

Dùng dữ liệu lớn trong volume test giới hạn và theo dõi thời gian. Không làm đầy disk hoặc tạo file không giới hạn trên runner dùng chung.

## 39. Crash test ở commit boundary

Inject crash:

- Khi đang ghi payload.
- Sau khi ghi records nhưng trước header cuối.
- Sau khi ghi header nhưng trước force.
- Sau force nhưng trước validation.
- Sau validation nhưng trước publish.
- Sau move/pointer commit nhưng trước response.

Sau restart:

- File temp chưa commit không được đọc như active.
- Target cũ vẫn hợp lệ nếu commit chưa xảy ra.
- Generation mới được nhận nếu commit point đã xảy ra và metadata hợp lệ.
- Retry không tạo duplicate generation.
- Recovery nhận diện được trạng thái bằng manifest/journal.

## 40. Checklist xây dựng codec

- [ ] Có đặc tả byte format và version.
- [ ] Magic, header size, byte order và field width cố định.
- [ ] Record framing có length và sequence rõ.
- [ ] Checksum coverage được định nghĩa chính xác.
- [ ] Limits được kiểm tra trước allocation.
- [ ] readFully/writeFully xử lý short I/O và zero-progress.
- [ ] Unknown version/type/flags có policy.
- [ ] UTF-8 và null/empty/default có quy tắc rõ.
- [ ] Payload codec không nạp class theo tên từ file.
- [ ] Decoder không tạo side effect trước validation.
- [ ] Error code và byte offset được báo rõ.
- [ ] Repository quản lý lock, force và commit point.
- [ ] Temp file được validate trước publish.
- [ ] Golden vectors và oracle độc lập tồn tại.
- [ ] Mutation, fuzz, limits và crash tests được chạy.

Một bộ mã hóa và giải mã đáng tin cậy cần có format contract rõ ràng, kiểm tra byte theo đúng thứ tự và giới hạn mọi tài nguyên đầu vào. Encoder phải tạo byte theo version và framing đã công bố; decoder phải xác minh header, length, checksum, record type, sequence và schema trước khi đưa dữ liệu vào repository. Khi codec được kiểm thử bằng golden vectors, mutation, fuzz và crash tests, repository có thể dựa vào nó để ghi nguyên tử, backup và recovery mà không diễn giải dữ liệu theo những quy tắc khác nhau.
