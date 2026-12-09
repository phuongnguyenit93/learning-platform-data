# Mô phỏng bản ghi cuối bị ghi dở và phục hồi phần hợp lệ

Trong một file store dùng nhật ký append-only, process có thể dừng giữa lúc ghi một record. File khi đó có thể chứa nhiều record hoàn chỉnh ở đầu và một record cuối chỉ có header hoặc payload một phần. Nếu ứng dụng coi toàn bộ file là hỏng, dữ liệu đã commit trước đó sẽ bị mất khả năng phục vụ. Nếu ứng dụng bỏ qua byte lỗi rồi tiếp tục đọc tùy tiện, nó có thể diễn giải nhầm payload thành record mới và làm sai sequence hoặc trạng thái nghiệp vụ.

Bài thực hành này mô phỏng WAL có hai record hợp lệ và record thứ ba bị ghi dở. Người học sẽ quét file theo framing và checksum, xác định byte cuối cùng chắc chắn hợp lệ, giữ nguyên file gốc làm evidence, tạo một generation phục hồi chỉ chứa phần hợp lệ, xác minh lại generation đó rồi mới publish. Quy trình chỉ loại bỏ phần đuôi chưa đủ byte theo length đã khai báo; record đầy đủ nhưng sai checksum, sai sequence hoặc sai schema phải được phân loại là corruption và dừng để điều tra.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Bài lab kết nối append, writeFully, force, checksum, recovery, atomic publish, backup, idempotency và kiểm thử crash thành một quy trình có thể lặp lại.

Sau bài học, người học có thể:

- Mô tả failure mode khi process dừng giữa lúc append record.
- Thiết kế frame có magic, sequence, type, length và checksum.
- Phân biệt tail bị truncate với corruption nằm trong một frame đầy đủ.
- Quét WAL và xác định lastGoodOffset.
- Phục hồi các record hoàn chỉnh mà không sửa file gốc.
- Tạo và xác minh recovery generation trên staging.
- Publish generation mới bằng manifest/commit point.
- Xử lý transaction có kết quả chưa rõ và retry bằng idempotency key.
- Viết fault-injection test cho nhiều điểm crash.
- Xác minh dữ liệu sau recovery bằng checksum và invariant nghiệp vụ.

## 1. Kịch bản thực hành

Một ứng dụng lưu hồ sơ dùng file journal. Mỗi thay đổi được append thành một record. Writer ghi đủ frame, gọi force(true), sau đó mới xác nhận request thành công.

Fault-injection harness dừng writer tại AFTER_PARTIAL_PAYLOAD của record sequence 103, trước khi ghi frame CRC, gọi force hoặc gửi ACK. File còn:

- Header journal hợp lệ.
- Record 101 đầy đủ và checksum đúng.
- Record 102 đầy đủ và checksum đúng.
- Prefix của record 103 khai báo payload dài 512 byte.
- Chỉ có 173 byte payload của record 103 được ghi; checksum chưa xuất hiện.
- EOF xảy ra ngay sau 173 byte đó.

Mục tiêu là khôi phục journal chứa record 101 và 102, giữ file gốc có phần đuôi bị ghi dở để điều tra, và không đưa record 103 vào trạng thái đã commit.

## 2. Mô hình lưu trữ

Thư mục store có thể tổ chức như sau:

    store/
      CURRENT
      generations/
        journal-000041.wal
        journal-000042.wal
      quarantine/
      staging/
      backup/

CURRENT trỏ đến manifest/generation active. Khi recovery, tạo generation mới trong staging, xác minh xong rồi publish bằng cách cập nhật manifest hoặc pointer. Không sửa file generation gốc tại chỗ.

Trong bài lab nhỏ, một WAL file là đủ để mô phỏng. Trong hệ thống thật, checkpoint, segment rotation, manifest và backup chain cần được tính vào recovery point.

## 3. Quy tắc commit của journal

Định nghĩa rõ thời điểm một record được coi là đã commit:

1. Writer giữ quyền append độc quyền.
2. Writer ghi đủ prefix, payload và checksum.
3. Writer gọi FileChannel.force(true) theo durability contract.
4. Chỉ sau khi force thành công, ứng dụng mới ACK request.

Nếu process chết giữa bước ghi và force, record có thể thiếu hoặc không bền vững. Nếu force đã hoàn tất nhưng process chết trước khi gửi ACK, record có thể đã commit dù client không nhận được phản hồi. Vì vậy payload cần operationId ổn định để retry không tạo giao dịch trùng.

Một frame có đủ byte và checksum hợp lệ là ứng viên replay theo format này, nhưng byte trên file không chứng minh writer ban đầu đã gọi force hoặc gửi ACK. Nếu recovery chọn replay frame đó, recovery generation mới sẽ force và publish thay đổi ấy; operation có thể trở thành committed dù caller chưa nhận ACK. Vì vậy recovery phải giữ operation ID để đối soát và retry không tạo duplicate.

## 4. Định dạng file header

Bài lab dùng header cố định 16 byte, mọi số nguyên theo BIG_ENDIAN:

| Field | Kích thước | Quy tắc |
| --- | ---: | --- |
| Magic | 4 byte | ASCII FLOG |
| Major version | 2 byte | Unsigned 16-bit |
| Minor version | 2 byte | Unsigned 16-bit |
| Header length | 4 byte | Signed 32-bit, bằng 16 |
| Header CRC32C | 4 byte | CRC của 12 byte đầu |

Decoder phải xác minh magic, version, header length và CRC trước khi quét frame. Header thiếu hoặc sai checksum là lỗi của file header; không diễn giải thành journal rỗng.

## 5. Định dạng record frame

Mỗi frame gồm prefix 24 byte, payload và CRC32C 4 byte:

| Field | Kích thước | Quy tắc |
| --- | ---: | --- |
| Frame magic | 4 byte | ASCII FRM1 |
| Sequence | 8 byte | Signed 64-bit dương, tăng liên tục |
| Type | 1 byte | Mã record type |
| Flags | 1 byte | Chỉ các bit được định nghĩa |
| Reserved | 2 byte | Phải bằng 0 trong version này |
| Payload length | 4 byte | Signed 32-bit không âm |
| Prefix CRC32C | 4 byte | CRC của 20 byte đầu prefix |
| Payload | N byte | Dữ liệu record |
| Frame CRC32C | 4 byte | CRC của toàn bộ prefix 24 byte và payload |

Tổng kích thước frame là 24 + payloadLength + 4. Prefix CRC cho phép xác minh các field, đặc biệt là payload length, trước khi tin chúng. Frame CRC kiểm tra toàn bộ prefix cùng payload. Mỗi CRC field không nằm trong vùng được hash của chính nó.

## 6. Ví dụ payload

Record PUT_PROFILE có thể chứa:

- operationId: UUID 16 byte.
- profileIdLength: unsigned 16-bit.
- profileId: UTF-8, giới hạn theo schema.
- valueLength: signed 32-bit không âm.
- value: UTF-8 hoặc payload nhị phân có giới hạn.

Record DELETE_PROFILE có thể chỉ chứa operation ID và profile ID. Record type quyết định payload codec. Không lấy tên class từ file để tạo object bằng reflection.

## 7. Giới hạn đầu vào

Ví dụ giới hạn cho lab:

    static final int HEADER_BYTES = 16;
    static final int PREFIX_BYTES = 24;
    static final int CRC_BYTES = 4;
    static final int MAX_PAYLOAD_BYTES = 8 * 1024 * 1024;
    static final long MAX_FILE_BYTES = 4L * 1024 * 1024 * 1024;
    static final long MAX_RECORDS = 50_000_000L;

Các giới hạn này chỉ là cấu hình minh họa. Production phải chọn theo workload và memory budget. Kiểm tra length trước khi cấp phát hoặc đọc payload. Dùng Math.addExact() để phát hiện overflow khi tính frame length.

## 8. Vì sao phải giữ nguyên file gốc?

File gốc là evidence cho biết writer đã dừng ở byte nào. Truncate tại chỗ ngay khi phát hiện tail có thể:

- Xóa bằng chứng về payload dở.
- Làm mất khả năng so sánh với backup.
- Khiến lần recovery sau không thể kiểm tra quyết định ban đầu.
- Gây hỏng thêm nếu chẩn đoán tail chưa chính xác.

Quy trình lab không chỉnh sửa file nguồn. Nó tạo một recovery copy chứa byte từ đầu file đến lastGoodOffset, sau đó validate và publish copy đó như generation mới.

## 9. Chuẩn bị writer append an toàn

Chỉ một writer được append tại một thời điểm. Có thể phối hợp:

- Lock trong JVM để tuần tự hóa thread.
- FileLock hoặc lock service để phối hợp process.
- Writer epoch/fencing token nếu có failover.
- Sequence được cấp dưới cùng writer coordinator.

Không xóa lock file để giải phóng lock. Mọi writer phải dùng cùng protocol và xác minh fencing token tại commit boundary.

## 10. Ghi đủ byte trước khi force

FileChannel.write() có thể ghi ít hơn số byte còn lại trong buffer. Writer phải lặp cho đến khi buffer cạn:

    static void writeFully(
            FileChannel channel,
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

Sau khi ghi prefix, payload và CRC, writer gọi force(true). Nếu write, force hoặc close thất bại, không ACK thành công. Lỗi close có thể xuất hiện muộn và phải được giữ trong exception chain.

## 11. Append một frame

Trình tự append:

1. Validate model và payload.
2. Encode payload trong giới hạn.
3. Cấp sequence tiếp theo dưới writer lock.
4. Tạo prefix với sequence/type/flags/length.
5. Tính prefix CRC32C trên 20 byte đầu prefix.
6. Tính frame CRC32C trên prefix 24 byte cùng payload.
7. Ghi đủ prefix, payload và frame CRC.
8. Force channel theo durability contract.
9. Ghi audit/metrics và ACK request.

Nếu channel được mở với vị trí append, vẫn cần writer coordination. Không để nhiều process tự chọn size() rồi ghi mà không có lock/fencing.

## 12. Fault injection cho record cuối

Tạo một writer test có thể dừng sau một số byte:

    enum StopPoint {
        AFTER_PREFIX,
        AFTER_PARTIAL_PAYLOAD,
        BEFORE_CRC,
        AFTER_FULL_FRAME_BEFORE_FORCE,
        AFTER_FORCE_BEFORE_ACK
    }

Test writer nhận stopAfterBytes hoặc callback hook. Không dùng Runtime.halt() trong unit test thông thường nếu có thể mô phỏng bằng channel wrapper; crash process thật nên là integration test riêng.

Với scenario chính, ghi record 101 và 102 đầy đủ, sau đó ghi prefix record 103 cùng 173 byte đầu của payload rồi đóng/terminate process.

## 13. Fixture trước khi recovery

Ví dụ inventory:

| Thành phần | Offset | Byte thực tế | Trạng thái |
| --- | ---: | ---: | --- |
| Header | 0 | 16 | Hợp lệ |
| Frame 101 | 16 | 24 + 80 + 4 = 108 | Hợp lệ |
| Frame 102 | 124 | 24 + 120 + 4 = 148 | Hợp lệ |
| Prefix 103 | 272 | 24 | Hợp lệ, prefix CRC đúng |
| Payload 103 | 296 | 173 | Chưa đủ 512 |
| Frame CRC 103 | 808 dự kiến | 0 | Chưa được ghi |

File thực tế có 469 byte: 16 + 108 + 148 + 24 + 173. Frame 103 cần tổng 540 byte nhưng chỉ có 197 byte từ offset 272 đến EOF.

lastGoodOffset phải là 272, tức vị trí bắt đầu frame 103. Recovery copy giữ header và hai frame đầu.

## 14. Phân biệt incomplete tail và corruption

Đây là quy tắc quan trọng nhất:

| Tình trạng tại boundary kế tiếp | Phân loại | Hành động |
| --- | --- | --- |
| EOF trước khi đủ 24 byte prefix | Prefix cuối chưa xác minh vì chưa đủ byte để kiểm CRC | Không tự động cắt; cần bằng chứng độc lập append chưa commit |
| Prefix đủ byte nhưng prefix CRC sai | Corruption/format error | Dừng, giữ evidence |
| Prefix hợp lệ, payload/frame CRC còn thiếu theo length | Tail frame bị ghi dở | Chỉ loại khi chứng minh sequence chưa ACK/commit; nếu UNKNOWN thì NEEDS_REVIEW |
| Prefix CRC đúng nhưng magic/type/flags sai | Corruption/format error | Dừng, giữ evidence |
| Length âm hoặc vượt giới hạn | Corruption/invalid input | Dừng, không tự cắt |
| Sequence sai | Corruption/log gap | Dừng, điều tra |
| Frame đủ byte nhưng CRC sai | Integrity failure | Dừng, không tự cắt |
| Payload đủ CRC nhưng schema sai | Schema/data error | Dừng, không tự cắt |

Payload/trailer còn thiếu sau prefix đầy đủ có prefix CRC hợp lệ chỉ là incomplete-tail candidate, chưa tự động được phép loại. Trước khi phục hồi, phải đối chiếu commit receipt, last-acknowledged sequence hoặc durable operation journal để chứng minh sequence đó chưa được ACK/commit. Nếu sequence đã ACK, hoặc commit state vẫn UNKNOWN, giữ source và chuyển NEEDS_REVIEW/backup recovery; không làm mất một write đã được xác nhận. Nếu prefix cuối chưa đủ 24 byte, scanner không thể xác minh length hoặc sequence nên cũng mặc định NEEDS_REVIEW. Chỉ được loại phần đuôi khi evidence độc lập chứng minh append chưa commit, source đã được fence và không có writer khác. Một frame đầy đủ nhưng sai checksum có thể là bit rot hoặc hỏng ở giữa file; không được âm thầm loại bỏ.

## 15. Thuật toán scan

Scanner làm việc theo thứ tự:

1. Xác minh file header.
2. Đặt offset sau header và expected sequence.
3. Nếu số byte còn lại nhỏ hơn prefix, trả PARTIAL_PREFIX_UNVERIFIED; chỉ cho phép recovery khi có bằng chứng độc lập append chưa commit.
4. Đọc prefix 24 byte, xác minh prefix CRC rồi kiểm tra magic/type/flags/length/sequence.
5. Tính frame length bằng phép cộng an toàn.
6. Nếu EOF trước khi đủ frame length, ghi nhận INCOMPLETE_TAIL_CANDIDATE; chỉ cho phép bỏ tail sau khi đối chiếu receipt/last-acknowledged sequence và chứng minh record chưa ACK/commit.
7. Nếu đủ byte, tính CRC theo luồng và so với CRC lưu.
8. Validate payload schema/invariant.
9. Chỉ khi mọi kiểm tra đạt mới cập nhật lastGoodOffset.
10. Lặp đến EOF hoặc lỗi.

Scanner không sửa file và không bỏ qua frame lỗi để tìm frame tiếp theo.

## 16. Hàm đọc đủ byte tại offset

Đọc theo vị trí tường minh để scanner không phụ thuộc channel position:

    static boolean readFullyAt(
            FileChannel channel,
            ByteBuffer target,
            long startOffset) throws IOException {

        long position = startOffset;
        int zeroProgress = 0;
        while (target.hasRemaining()) {
            int count = channel.read(target, position);
            if (count < 0) {
                return false;
            }
            if (count == 0) {
                if (++zeroProgress > 16) {
                    throw new IOException("Read không tiến triển");
                }
                Thread.yield();
            } else {
                position += count;
                zeroProgress = 0;
            }
        }
        return true;
    }

Hàm trả false khi EOF đến trước khi buffer đầy. Với source snapshot đã freeze, EOF bất ngờ ở vùng được cho là đủ byte cần được ghi nhận như lỗi I/O hoặc thay đổi source, không tự suy đoán.

## 17. Quét prefix và kiểm tra length

Pseudocode:

    long offset = HEADER_BYTES;
    long lastGoodOffset = HEADER_BYTES;
    long expectedSequence = firstSequence;

    while (offset < fileSize) {
        long remaining = fileSize - offset;
        if (remaining < PREFIX_BYTES) {
            return partialPrefixUnverified(lastGoodOffset, offset, fileSize);
        }

        byte[] rawPrefix = readPrefixAt(channel, offset);
        verifyPrefixCrc(rawPrefix);
        FramePrefix prefix = decodePrefix(rawPrefix);
        validateMagicTypeFlagsAndSequence(prefix, expectedSequence);

        long frameBytes = Math.addExact(
            (long) PREFIX_BYTES + CRC_BYTES,
            (long) prefix.payloadLength()
        );

        if (remaining < frameBytes) {
            return incompleteTail(lastGoodOffset, offset, fileSize);
        }

        verifyPayloadAndCrc(channel, offset, prefix, rawPrefix);
        validatePayloadSchema(channel, offset, prefix);

        offset = Math.addExact(offset, frameBytes);
        lastGoodOffset = offset;
        expectedSequence = Math.addExact(expectedSequence, 1L);
    }

    return cleanEnd(lastGoodOffset);

readPrefixAt, decodePrefix, verifyPayloadAndCrc và các result type là helper của ứng dụng. Điều kiện quan trọng là chỉ cập nhật lastGoodOffset sau khi cả frame đã qua tất cả kiểm tra.

## 18. Tính CRC theo luồng

Prefix CRC bao phủ 20 byte đầu prefix. Có thể kiểm tra trước khi parse length:

    static void verifyPrefixCrc(byte[] prefix) throws IOException {
        if (prefix.length != PREFIX_BYTES) {
            throw new IOException("Prefix length không hợp lệ");
        }
        CRC32C crc = new CRC32C();
        crc.update(prefix, 0, 20);

        int stored = ByteBuffer.wrap(prefix, 20, 4)
            .order(ByteOrder.BIG_ENDIAN)
            .getInt();
        if ((int) crc.getValue() != stored) {
            throw new IOException("WAL_PREFIX_CHECKSUM_MISMATCH");
        }
    }

Prefix CRC bao phủ 20 byte đầu prefix. Sau khi xác minh prefix CRC, frame CRC bao phủ toàn bộ 24 byte prefix và payload. Không cần đọc toàn bộ payload vào RAM:

    CRC32C crc = new CRC32C();
    crc.update(rawPrefix, 0, rawPrefix.length);

    long payloadOffset = frameOffset + PREFIX_BYTES;
    long remaining = payloadLength;
    ByteBuffer chunk = ByteBuffer.allocate(64 * 1024);

    while (remaining > 0) {
        int wanted = (int) Math.min(chunk.capacity(), remaining);
        chunk.clear();
        chunk.limit(wanted);
        if (!readFullyAt(channel, chunk, payloadOffset)) {
            throw new EOFException("Payload bị truncate");
        }
        chunk.flip();
        crc.update(chunk);
        payloadOffset += wanted;
        remaining -= wanted;
    }

CRC32C.update(ByteBuffer) có từ JDK 9. Nếu module hỗ trợ runtime cũ hơn, dùng implementation CRC32C tương thích đã được kiểm thử; không thay thuật toán mà vẫn giữ cùng format identifier.

Sau payload, đọc 4 byte CRC theo BIG_ENDIAN và so sánh với (int) crc.getValue(). Chỉ khi khớp mới chuyển sang schema validation.

## 19. Xử lý sequence và payload schema

Với WAL mẫu, sequence phải tăng liên tục:

    nextSequence = previousSequence + 1

Dùng Math.addExact() để phát hiện overflow khi tăng sequence. Nếu protocol cho phép sequence gap, phải định nghĩa rõ loại record nào tạo gap hợp lệ và cách recovery chứng minh không mất log.

Payload validation cần kiểm tra:

- Record type có codec.
- Length của từng field nằm trong giới hạn.
- UTF-8 hợp lệ nếu dùng UTF-8.
- Operation ID và record ID đúng format.
- Không còn trailing bytes ngoài schema.
- Invariant nghiệp vụ của record đạt.

Checksum đúng chỉ chứng minh byte không bị thay đổi theo checksum đó; nó không chứng minh payload hợp lệ về mặt nghiệp vụ.

## 20. Kết quả scan và lastGoodOffset

Scan result nên chứa:

- Store ID và generation ID.
- File size tại lúc scan.
- Header version.
- Số record hợp lệ.
- Sequence đầu/cuối hợp lệ.
- lastGoodOffset.
- Tail byte count.
- Trạng thái CLEAN hoặc INCOMPLETE_TAIL.
- Corruption/error code nếu có.

Không dùng một boolean valid duy nhất. Cần phân biệt file kết thúc sạch với file có tail bị ghi dở, và với file có corruption.

## 21. Khi nào không được tự động cắt tail?

Không tự động cắt khi:

- Header không hợp lệ hoặc thiếu.
- Prefix cuối chưa đủ 24 byte và không có evidence độc lập chứng minh append chưa commit.
- Tail frame chưa hoàn chỉnh nhưng sequence đã ACK hoặc commit state vẫn UNKNOWN.
- Prefix đầy đủ nhưng magic/type/flags sai.
- Length vượt giới hạn hoặc gây overflow.
- Sequence không liên tục.
- Frame đủ byte nhưng checksum sai.
- Payload schema/invariant sai.
- Có lỗi đọc I/O hoặc source thay đổi trong lúc scan.
- Không xác định được file thuộc generation nào.

Trong các trường hợp đó, giữ source, đánh dấu QUARANTINED/NEEDS_REVIEW và phục hồi từ backup hoặc recovery protocol đã phê duyệt. Không tìm magic kế tiếp rồi bỏ qua bytes lỗi vì có thể che giấu mất record.

## 22. Tạo recovery copy

Khi scan trả INCOMPLETE_TAIL_CANDIDATE hoặc PARTIAL_PREFIX_UNVERIFIED, tất cả frame trước đó hợp lệ và evidence độc lập chứng minh sequence tail chưa ACK/commit:

1. Giữ source ở read-only.
2. Tạo file mới bằng CREATE_NEW trong staging.
3. Copy đúng byte range [0, lastGoodOffset).
4. Force file đích.
5. Đóng channel.
6. Scan lại recovery copy.
7. Xác minh recovery copy kết thúc sạch và sequence đúng.

Không truncate source tại chỗ trong bài lab. Recovery copy phải có generation ID mới và liên kết provenance đến source generation.

## 23. Copy prefix hợp lệ theo chunk

Ví dụ helper copy một prefix:

    static void copyPrefix(
            FileChannel source,
            FileChannel target,
            long validLength) throws IOException {

        long position = 0;
        ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);

        while (position < validLength) {
            int wanted = (int) Math.min(
                buffer.capacity(), validLength - position
            );
            buffer.clear();
            buffer.limit(wanted);

            if (!readFullyAt(source, buffer, position)) {
                throw new EOFException("Source ngắn hơn scan result");
            }
            buffer.flip();
            writeFully(target, buffer);
            position += wanted;
        }
        target.force(true);
    }

writeFully phải xử lý short write và zero-progress có giới hạn. validLength lấy từ scan result của cùng source snapshot; không tính lại bằng cách tìm byte pattern.

## 24. Revalidate recovery copy

Sau copy, chạy scanner độc lập trên file mới:

- Header hợp lệ.
- Không có incomplete tail.
- Số record bằng số record scan trước recovery.
- Sequence cuối bằng sequence cuối hợp lệ của source.
- File size đúng bằng lastGoodOffset.
- CRC và payload schema đều đạt.
- Business invariant đạt.

Kết quả mong đợi trong fixture:

| Kiểm tra | Source | Recovery copy |
| --- | --- | --- |
| Header | Hợp lệ | Hợp lệ |
| Record 101 | Hợp lệ | Hợp lệ |
| Record 102 | Hợp lệ | Hợp lệ |
| Record 103 | Incomplete tail | Không có |
| EOF | Giữa frame 103 | Đúng boundary |
| Last sequence | 102 | 102 |

Không publish nếu recovery copy vẫn có tail, checksum mismatch hoặc sequence sai.

## 25. Publish generation phục hồi

Sau khi recovery copy được xác minh:

1. Đặt tên generation mới không trùng.
2. Ghi manifest temp tham chiếu generation đó.
3. Manifest ghi source generation, source digest, lastGoodOffset, last sequence, số record và số byte bị loại.
4. Force generation và manifest temp.
5. Publish manifest/CURRENT theo atomic commit protocol.
6. Đồng bộ directory metadata nếu platform contract hỗ trợ và yêu cầu.
7. Chỉ sau commit point mới coi generation mới là active.

Không xóa source hoặc file quarantine. Giữ source cho backup, audit và điều tra theo retention policy.

## 26. Ý nghĩa của byte bị loại

Trong fixture, byte bị loại là toàn bộ frame 103 từ offset 272 đến EOF, gồm prefix, payload một phần và phần frame CRC chưa tồn tại. Không giữ 173 byte payload như một record riêng vì payload chưa đủ length và chưa có checksum hoàn chỉnh.

Ghi rõ:

- discardedStartOffset = 272
- discardedBytes = sourceSize - 272
- lastGoodSequence = 102
- incompleteSequence = 103

Không xóa evidence; discard chỉ có nghĩa recovery generation không đưa tail vào trạng thái active.

## 27. Record cuối đầy đủ nhưng checksum sai

Đây là trường hợp khác với fixture:

- Prefix đầy đủ và prefix CRC đúng.
- Payload đủ length.
- CRC field có mặt.
- CRC tính lại không khớp.

Không tự coi đây là incomplete tail. Có thể là bit rot, lỗi thiết bị, memory corruption hoặc torn write có đủ byte nhưng nội dung sai. Giữ source, báo integrity failure và dùng backup/repair protocol có kiểm soát.

Chỉ một policy được đặc tả rõ, có bằng chứng và được phê duyệt mới được phép xử lý checksum mismatch ở tail theo cách khác. Default của lab là dừng.

## 28. Record cuối đầy đủ và checksum đúng nhưng ACK chưa rõ

Process có thể chết sau khi ghi đủ frame CRC nhưng trước force, hoặc sau force(true) nhưng trước khi gửi ACK. Nếu frame đầy đủ và CRC đúng còn hiện diện trong snapshot, scanner chỉ có thể kết luận bytes tạo thành một frame hợp lệ; nó không thể suy ra force/ACK ban đầu chỉ từ file. Recovery policy của bài lab chọn replay frame hợp lệ vào generation mới và force generation đó trước publish. Vì thế operation có thể được commit trong recovery dù caller chưa nhận ACK; nếu frame không còn đầy đủ trong snapshot thì không được replay.

Giải pháp:

- Mỗi request có operation ID ổn định.
- Record WAL chứa operation ID.
- Recovery dựng lại trạng thái operation ID đã áp dụng.
- Retry cùng operation ID trả lại kết quả đã commit thay vì append duplicate.
- Có API/status lookup để client đối soát kết quả chưa rõ.

Không suy luận client timeout nghĩa là transaction chưa commit. Cũng không suy luận frame CRC đúng chứng minh request đã được ACK; receipt/commit metadata và operation ID mới là căn cứ reconciliation.

## 29. Dựng lại application state

Sau khi có WAL sạch:

1. Nạp snapshot/checkpoint hợp lệ nếu có.
2. Xác minh checkpoint sequence.
3. Replay các frame sau checkpoint theo thứ tự.
4. Áp dụng operation ID/idempotency rule.
5. Rebuild derived index nếu index có thể tái tạo.
6. Kiểm tra record count, sequence và business invariant.
7. Ghi snapshot mới nếu recovery protocol yêu cầu.

Không coi WAL parse được là application state đã đúng. Cần xác minh logic sau replay.

## 30. Writer coordination trong lúc recovery

Recovery cần writer gate đóng. Không cho ứng dụng hoặc job nền append vào source trong lúc scan/copy.

Thứ tự:

- Fence writer cũ.
- Đóng channel và hoàn tất handle lifecycle.
- Chụp source snapshot hoặc bảo đảm source immutable.
- Scan source.
- Copy recovery prefix.
- Validate và publish.
- Cấp epoch/fencing token mới.
- Mở writer trên generation phục hồi.

Nếu source có thể thay đổi giữa scan và copy, lastGoodOffset không còn đáng tin. So sánh file identity/size/digest hoặc dùng immutable snapshot để bảo đảm cùng một nguồn.

## 31. Backup trước và sau recovery

Trước recovery, bảo toàn source gốc và tạo forensic copy/backup theo khả năng. Sau recovery:

- Backup generation phục hồi.
- Ghi manifest liên kết source và recovered generation.
- Ghi recovery point và sequence cuối.
- Xác minh restore rehearsal từ backup mới.
- Không retire source/quarantine trước khi retention cho phép.

Backup phải được tạo từ generation đã commit, không copy một file đang bị writer thay đổi.

## 32. Audit và metrics

Ghi nhận tối thiểu:

- Recovery ID và operator.
- Source/target generation.
- Source size và digest.
- Last good offset.
- Last good sequence.
- Incomplete frame sequence.
- Tail byte count.
- Số record scan/replay.
- Checksum/schema failures.
- Thời gian scan/copy/validate/publish.
- Commit point và kết quả cuối.

Không log payload nhạy cảm. Dùng error code ổn định như WAL_TAIL_INCOMPLETE, WAL_CHECKSUM_MISMATCH, WAL_SEQUENCE_GAP và WAL_HEADER_INVALID.

## 33. Kiểm thử fixture cơ bản

Tạo các fixture:

| Fixture | Kỳ vọng |
| --- | --- |
| Header + không record | Clean empty journal nếu format cho phép |
| Header + 1 frame hợp lệ | Clean |
| Header + nhiều frame hợp lệ | Clean |
| Tail ngắn hơn prefix | PARTIAL_PREFIX_UNVERIFIED; cần evidence độc lập hoặc NEEDS_REVIEW |
| Prefix đủ byte nhưng prefix CRC sai | Corruption |
| Prefix hợp lệ + payload thiếu | Incomplete tail |
| Payload đủ + CRC thiếu | Incomplete tail |
| Tail chưa hoàn chỉnh nhưng receipt cho biết đã ACK | NEEDS_REVIEW; không tự cắt |
| Tail chưa hoàn chỉnh và commit state UNKNOWN | NEEDS_REVIEW |
| Frame đủ + CRC sai | Corruption |
| Sequence gap | Corruption |
| Length âm/quá lớn | Invalid frame |
| Magic sai tại boundary | Corruption |
| Header CRC sai | Header corruption |
| Payload schema sai | Schema failure |

Mỗi fixture cần expected status, error code, lastGoodOffset và sequence cuối. Không chỉ assert IOException chung chung.

## 34. Fault injection theo từng điểm ghi

Inject crash hoặc IOException:

- Sau khi tạo file nhưng trước header.
- Giữa header.
- Sau prefix frame.
- Giữa payload.
- Sau payload nhưng trước CRC.
- Sau CRC nhưng trước force.
- Trong force.
- Sau force nhưng trước ACK.
- Sau recovery copy nhưng trước publish manifest.
- Sau publish nhưng trước response.

Xác minh mỗi điểm có trạng thái xác định. Đặc biệt, không trả ACK trước force và không để generation chưa validate được CURRENT tham chiếu.

## 35. Kiểm thử không sửa file gốc

Test recovery cần:

1. Ghi fixture nguồn.
2. Tính source digest trước recovery.
3. Scan và tạo recovery copy.
4. Xác minh source digest sau recovery không đổi.
5. Xác minh recovery copy có size bằng lastGoodOffset.
6. Xác minh source vẫn chứa tail bytes.
7. Xác minh manifest mới trỏ recovery generation.

Đây là bằng chứng quy trình bảo toàn evidence và chỉ thay đổi generation active theo commit protocol.

## 36. Kiểm thử crash/restart và retry

Sau khi recovery:

- Restart reader và mở generation mới.
- Đọc lại record 101/102.
- Xác minh record 103 không xuất hiện như committed.
- Retry operation ID của record 103 nếu client chưa rõ kết quả.
- Xác minh không tạo duplicate.
- Thử append record 103 mới với sequence đúng theo policy.
- Force và restart lần nữa để xác minh durability.

Nếu record 103 thực ra đã force trước khi ACK, fixture phải phản ánh frame đầy đủ và CRC hợp lệ; không được cắt bỏ chỉ vì client timeout.

## 37. Tiêu chí chấp nhận bài lab

Bài lab đạt khi:

- Scanner xác minh header và mọi frame đầy đủ.
- lastGoodOffset đúng bằng đầu frame có prefix CRC hợp lệ nhưng payload/trailer bị thiếu trong fixture chính.
- Prefix chưa đủ 24 byte không bị tự động cắt nếu thiếu evidence append chưa commit.
- Hai record đầu được giữ nguyên byte.
- Tail không được diễn giải thành record hợp lệ.
- Source không bị sửa.
- Recovery copy kết thúc sạch tại frame boundary.
- Record count và sequence được xác minh.
- Manifest mới có provenance và commit point.
- Application state replay đạt invariant.
- Retry không tạo duplicate.
- Record 103 trong fixture được xác nhận chưa ACK tại fault-injection point.
- Tail có sequence đã ACK hoặc commit state UNKNOWN không được tự động loại.
- Corruption ở frame đầy đủ khiến recovery dừng.

## 38. Runbook phục hồi phần hợp lệ

1. Đóng writer gate và fence mọi writer.
2. Bảo toàn source và log vận hành.
3. Xác minh store ID, file header và generation.
4. Scan WAL theo framing, length, sequence và CRC.
5. Nếu prefix đủ và prefix CRC hợp lệ nhưng payload/trailer cuối thiếu, ghi lại offset và byte count; đối chiếu receipt/last-acknowledged sequence. Chỉ tiếp tục nếu chứng minh chưa ACK/commit; nếu đã ACK hoặc UNKNOWN thì chuyển NEEDS_REVIEW. Nếu prefix chưa đủ, cũng cần evidence độc lập append chưa commit.
6. Nếu gặp corruption trong frame đầy đủ, dừng và chuyển quarantine/backup recovery.
7. Copy prefix [0, lastGoodOffset) sang generation mới.
8. Force và scan lại recovery copy.
9. Replay state và kiểm tra business invariant.
10. Ghi manifest provenance và publish bằng commit protocol.
11. Giữ source/quarantine theo retention.
12. Mở writer mới bằng fencing token mới và theo dõi canary.

## 39. Checklist cuối bài

- [ ] Writer ACK chỉ sau force thành công.
- [ ] File format có header, frame magic, sequence, length, prefix CRC và frame CRC.
- [ ] Length được kiểm tra trước allocation.
- [ ] Scanner phân biệt incomplete tail với corruption.
- [ ] lastGoodOffset chỉ cập nhật sau frame hợp lệ hoàn chỉnh.
- [ ] Không bỏ qua frame lỗi để tìm frame kế tiếp.
- [ ] File gốc được giữ nguyên.
- [ ] Recovery copy chỉ chứa prefix hợp lệ.
- [ ] Recovery copy được force và validate lại.
- [ ] Manifest ghi source, offset, sequence và generation mới.
- [ ] Publish có commit point rõ ràng.
- [ ] Replay kiểm tra operation ID và business invariant.
- [ ] Crash, partial write, CRC mismatch và retry đều được test.

Mô phỏng bản ghi cuối bị ghi dở giúp kiểm chứng cách file store bảo toàn các record đã hoàn tất khi process dừng giữa một lần append. Hãy xác định lastGoodOffset bằng framing, length, sequence và checksum; giữ nguyên source; tạo recovery copy chỉ từ phần prefix hợp lệ; rồi validate, replay và publish generation mới. Chỉ incomplete tail ở cuối mới được xử lý theo cách này. Frame đầy đủ nhưng sai checksum, sequence hoặc schema phải dừng để điều tra, nhờ đó recovery không biến corruption thành dữ liệu có vẻ hợp lệ.
