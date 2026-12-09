# Dùng mã kiểm tra (checksum) để phát hiện hỏng bản ghi và phân đoạn

## 1. Vì sao dữ liệu tệp cần checksum?

Tệp lưu trữ là một dãy byte. Sau khi ghi, byte có thể bị thay đổi do nhiều nguyên nhân: process dừng giữa lúc ghi, lỗi thiết bị, lỗi filesystem, truyền bản sao không đầy đủ, phần mềm ghi sai offset hoặc dữ liệu bị sửa ngoài dự kiến.

Nếu ứng dụng chỉ kiểm tra tệp có tồn tại và đọc được, nó có thể đưa dữ liệu sai vào trạng thái nghiệp vụ mà không nhận ra. Một bản ghi có thể có đủ số byte nhưng payload đã bị đổi. Một segment có thể thiếu một phần ở giữa hoặc bị ghép nhầm với segment khác.

**Checksum** là giá trị được tính từ nội dung dữ liệu. Khi đọc lại, ứng dụng tính lại checksum và so sánh với giá trị đã lưu. Nếu hai giá trị không khớp, dữ liệu đã thay đổi hoặc bị đọc sai theo cách checksum có thể phát hiện.

Trong lưu trữ bền vững bằng tệp, checksum nên được dùng ở ít nhất hai cấp:

- **Record checksum:** kiểm tra từng bản ghi, giúp xác định chính xác record nào có vấn đề.
- **Segment checksum/digest:** kiểm tra toàn bộ phân đoạn, giúp phát hiện thiếu, đổi thứ tự, ghép nhầm hoặc hỏng metadata của segment.

Checksum phát hiện lỗi; nó không tự sửa dữ liệu, không bảo đảm dữ liệu đã được force xuống thiết bị và không thay thế backup.

## 2. Checksum, hash và xác thực dữ liệu khác nhau thế nào?

Các thuật ngữ có liên quan nhưng không đồng nghĩa:

| Cơ chế | Mục đích | Ví dụ |
| --- | --- | --- |
| Checksum/CRC | Phát hiện lỗi ngẫu nhiên khi lưu hoặc truyền byte | CRC32C |
| Cryptographic hash | Tạo dấu vân tay khó tìm va chạm có chủ đích | SHA-256 |
| MAC | Kiểm tra nội dung và xác thực bên tạo có khóa bí mật | HMAC-SHA-256 |
| Chữ ký số | Xác minh nội dung bằng khóa công khai | RSA/ECDSA/EdDSA signatures |

CRC32C nhanh và phù hợp kiểm tra record trong log. SHA-256 phù hợp tạo digest cho segment hoặc snapshot. Nếu cần phát hiện người có chủ đích sửa cả dữ liệu lẫn checksum, CRC hoặc hash không khóa là chưa đủ: người đó có thể tính lại giá trị mới. Khi đó cần MAC hoặc chữ ký số và quản lý khóa phù hợp.

Không nên gọi mọi hash là checksum bảo mật. Mục tiêu của bài này là phát hiện hỏng dữ liệu lưu trữ ngoài ý muốn.

## 3. Chọn thuật toán checksum cho bản ghi

Một record thường cần kiểm tra nhanh khi append và replay. CRC32C là lựa chọn phổ biến:

- Tính nhanh trên dữ liệu nhị phân.
- Có triển khai tối ưu phần cứng trên nhiều nền tảng.
- Phù hợp phát hiện nhiều lỗi ngẫu nhiên như bit flip hoặc byte bị thay đổi.
- Có sẵn trong Java từ phiên bản 9 qua java.util.zip.CRC32C.

CRC32C tạo giá trị 32 bit. Vì kích thước kết quả hữu hạn, vẫn có thể xảy ra va chạm: hai nội dung khác nhau có thể cho cùng CRC. Do đó CRC32C là cơ chế phát hiện lỗi, không phải bằng chứng tuyệt đối rằng nội dung đúng.

Nếu ứng dụng cần chạy trên Java 8, CRC32C không có sẵn trong JDK chuẩn; cần nâng runtime hoặc chọn thư viện/thuật toán được dự án hỗ trợ. Không âm thầm thay CRC32C bằng CRC32 vì hai thuật toán có kết quả khác nhau và phải được phân biệt bằng format version hoặc algorithm ID.

## 4. Xác định chính xác byte nào được bảo vệ

Checksum chỉ có ý nghĩa khi định dạng nói rõ nó bao phủ byte nào. Với record nhị phân, có thể dùng cấu trúc:

~~~text
+----------+---------+-------+----------+---------+----------+-------------+
| Magic    | Version | Flags | Sequence | Length  | Payload  | CRC32C      |
+----------+---------+-------+----------+---------+----------+-------------+
| Commit marker                                                        |
+------------------------------------------------------------------------+
~~~

Ví dụ định nghĩa cụ thể:

| Trường | Kích thước | Có nằm trong CRC32C? |
| --- | ---: | --- |
| Magic | 4 byte | Có |
| Version | 2 byte | Có |
| Flags | 2 byte | Có |
| Sequence | 8 byte | Có |
| Payload length | 4 byte | Có |
| Payload | N byte | Có |
| CRC32C | 4 byte | Không, đây là giá trị cần so sánh |
| Commit marker | 4 byte | Kiểm tra riêng bằng hằng số |

Header có 20 byte, trailer có 8 byte, tổng kích thước record là:

\[
RecordSize = 20 + PayloadLength + 8
\]

Tất cả số nguyên trong ví dụ được mã hóa big-endian. Checksum bao phủ header và payload, không bao phủ chính trường CRC. Commit marker được so sánh riêng; segment digest ở cấp cao hơn sẽ bao phủ toàn bộ byte record, bao gồm cả CRC và marker.

Một định dạng khác có thể chọn phạm vi khác, nhưng writer và reader phải dùng cùng một quy tắc cố định.

## 5. Không chỉ checksum payload

Nếu checksum chỉ bao phủ payload, các trường điều khiển có thể bị đổi mà checksum vẫn khớp. Ví dụ:

- Sequence thay đổi nhưng payload giữ nguyên.
- Payload length thay đổi.
- Flags thay đổi cách diễn giải payload.
- Version bị đổi sang schema khác.

Vì vậy checksum record nên bao phủ các trường quyết định cách diễn giải dữ liệu, cùng với payload. Magic cũng có thể được bao phủ để bảo vệ dấu nhận dạng định dạng.

Không bao gồm trường checksum của chính nó. Nếu có trailer marker, có thể kiểm tra marker riêng hoặc đưa marker vào phạm vi checksum theo một quy tắc đã định. Tránh để writer và reader hiểu khác nhau về phạm vi byte.

## 6. Ví dụ mã hóa record với CRC32C trong Java

Ví dụ dưới đây dùng header 20 byte, payload tối đa 16 MiB và trailer 8 byte. CRC32C bao phủ toàn bộ header cùng payload:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.zip.CRC32C;

final class RecordCodec {
    static final int MAGIC = 0x464C4F47; // "FLOG"
    static final short VERSION = 1;
    static final int END_MARKER = 0x434F4D54; // "COMT"

    static final int HEADER_BYTES = 20;
    static final int TRAILER_BYTES = 8;
    static final int MAX_PAYLOAD_BYTES = 16 * 1024 * 1024;

    static byte[] encode(long sequence, byte[] payload)
            throws IOException {

        if (sequence <= 0) {
            throw new IOException("Sequence phải lớn hơn 0");
        }
        if (payload == null || payload.length > MAX_PAYLOAD_BYTES) {
            throw new IOException("Payload không hợp lệ hoặc vượt giới hạn");
        }

        final int totalBytes;
        try {
            totalBytes = Math.addExact(
                    Math.addExact(HEADER_BYTES, payload.length),
                    TRAILER_BYTES);
        } catch (ArithmeticException e) {
            throw new IOException("Kích thước record bị tràn số", e);
        }

        ByteBuffer record = ByteBuffer.allocate(totalBytes)
                .order(ByteOrder.BIG_ENDIAN);

        record.putInt(MAGIC);
        record.putShort(VERSION);
        record.putShort((short) 0); // Flags hiện chưa được định nghĩa.
        record.putLong(sequence);
        record.putInt(payload.length);
        record.put(payload);

        CRC32C crc = new CRC32C();
        crc.update(record.array(), 0, HEADER_BYTES + payload.length);

        record.putInt((int) crc.getValue());
        record.putInt(END_MARKER);
        return record.array();
    }
}
~~~

Định dạng có giới hạn payload để reader không cấp phát bộ nhớ vô hạn nếu trường length bị hỏng. Math.addExact giúp phát hiện tràn số khi tính tổng kích thước.

CRC được tính sau khi header và payload đã được đặt vào buffer, nhưng trước khi ghi trường CRC và marker. Writer phải dùng đúng thứ tự byte và phạm vi đã định nghĩa.

## 7. Xác minh CRC32C khi đọc record

Reader cần kiểm tra độ dài trước khi cấp phát hoặc truy cập payload. Một trình xác minh cho mảng byte đã chứa đúng một record:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;
import java.util.zip.CRC32C;

final class RecordReader {
    static final class DecodedRecord {
        final long sequence;
        final byte[] payload;

        DecodedRecord(long sequence, byte[] payload) {
            this.sequence = sequence;
            this.payload = payload;
        }
    }

    static DecodedRecord decodeRecord(byte[] encoded) throws IOException {
        if (encoded == null
                || encoded.length < RecordCodec.HEADER_BYTES
                        + RecordCodec.TRAILER_BYTES) {
            throw new IOException("Record thiếu header hoặc trailer");
        }

        ByteBuffer input = ByteBuffer.wrap(encoded)
                .order(ByteOrder.BIG_ENDIAN);

        int magic = input.getInt();
        short version = input.getShort();
        short flags = input.getShort();
        long sequence = input.getLong();
        int payloadLength = input.getInt();

        if (magic != RecordCodec.MAGIC) {
            throw new IOException("Magic không hợp lệ");
        }
        if (version != RecordCodec.VERSION) {
            throw new IOException("Version record không được hỗ trợ");
        }
        if (flags != 0) {
            throw new IOException("Flags không được hỗ trợ");
        }
        if (sequence <= 0) {
            throw new IOException("Sequence không hợp lệ");
        }
        if (payloadLength < 0
                || payloadLength > RecordCodec.MAX_PAYLOAD_BYTES) {
            throw new IOException("Payload length không hợp lệ");
        }

        long expectedSize = (long) RecordCodec.HEADER_BYTES
                + payloadLength + RecordCodec.TRAILER_BYTES;

        if (expectedSize != encoded.length) {
            throw new IOException("Kích thước record không khớp payload length");
        }

        int crcOffset = RecordCodec.HEADER_BYTES + payloadLength;
        int storedCrc = input.getInt(crcOffset);
        int marker = input.getInt(crcOffset + Integer.BYTES);

        CRC32C crc = new CRC32C();
        crc.update(encoded, 0, crcOffset);

        if ((int) crc.getValue() != storedCrc) {
            throw new IOException("CRC32C không khớp");
        }
        if (marker != RecordCodec.END_MARKER) {
            throw new IOException("Commit marker không hợp lệ");
        }

        byte[] payload = Arrays.copyOfRange(
                encoded, RecordCodec.HEADER_BYTES, crcOffset);

        return new DecodedRecord(sequence, payload);
    }
}
~~~

Đây là ví dụ codec cho một mảng đã chứa trọn record. Khi đọc từ FileChannel, scanner phải đọc đủ header trước, xác minh length và giới hạn, rồi mới đọc phần còn lại. Nếu EOF xuất hiện trước khi đủ byte, đó là record cuối chưa hoàn chỉnh; nếu đủ byte nhưng CRC sai, phải phân loại là corruption hoặc lỗi record.

Không deserialize hoặc áp dụng payload vào state trước khi checksum và framing được xác minh.

## 8. Xử lý partial write và partial read

Một lần gọi FileChannel.write() có thể ghi ít byte hơn buffer còn lại. Writer phải lặp đến khi buffer hết:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

final class ChannelWrites {
    static void writeFully(FileChannel channel, ByteBuffer buffer)
            throws IOException {

        int zeroWrites = 0;

        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);

            if (written == 0) {
                if (++zeroWrites > 16) {
                    throw new IOException("Không có tiến triển khi ghi");
                }
                Thread.yield();
                continue;
            }

            zeroWrites = 0;
        }
    }
}
~~~

Reader cũng cần lặp cho đến khi đủ byte hoặc gặp EOF. Không được giả định một lần read() sẽ trả về toàn bộ header hoặc payload.

Checksum chỉ có thể xác minh đúng phần byte đã đọc. Nếu thiếu byte, không tính checksum trên phần dữ liệu thiếu rồi coi đó là record hợp lệ.

Nếu write thất bại giữa record, đánh dấu writer cần recovery. Không append record tiếp theo ngay sau phần dở dang.

## 9. CRC32C không thay thế force và commit marker

Ba cơ chế giải quyết ba vấn đề khác nhau:

| Cơ chế | Câu hỏi được trả lời |
| --- | --- |
| Framing/length | Record bắt đầu và kết thúc ở đâu? |
| Checksum | Byte đã đọc có khớp với byte đã ghi checksum không? |
| Commit marker | Record có đủ cấu trúc theo định dạng không? |
| FileChannel.force() | Ứng dụng đã yêu cầu đồng bộ dữ liệu theo chính sách durability chưa? |

Một record có CRC đúng vẫn có thể chỉ nằm trong page cache. Một record có marker đúng không chứng minh đã được force. Một record đã force vẫn có thể có payload sai nếu writer đã tính checksum trên dữ liệu sai ngay từ đầu.

Vì vậy, thứ tự thường là: tạo record, tính checksum, ghi đầy đủ, force theo chính sách commit, rồi mới xác nhận durable cho caller.

## 10. Checksum ở cấp segment

Record checksum phát hiện lỗi từng bản ghi, nhưng chưa kiểm tra toàn bộ cấu trúc segment. Một segment có thể bị:

- Mất một record hoàn chỉnh.
- Lặp lại một record.
- Đổi thứ tự hai record.
- Ghép nhầm phần đầu và phần cuối từ hai segment.
- Sửa metadata header/footer.
- Cắt bỏ một đoạn ở giữa nhưng các record còn lại vẫn có CRC hợp lệ.

Có thể tạo digest cho toàn bộ nội dung segment. Ví dụ:

~~~text
+--------------------------------------+
| Segment header + header checksum    |
+--------------------------------------+
| Record 1 + record CRC + marker       |
+--------------------------------------+
| Record 2 + record CRC + marker       |
+--------------------------------------+
| ...                                  |
+--------------------------------------+
| Record N + record CRC + marker       |
+--------------------------------------+
| Segment footer                       |
| first/last sequence                  |
| record count / data byte count       |
| SHA-256 digest                       |
| footer checksum                      |
+--------------------------------------+
~~~

Digest segment được tính trên byte header và tất cả byte record theo đúng thứ tự, bao gồm record checksum và marker, nhưng không bao gồm footer. Footer chứa digest, sequence đầu/cuối, số record và tổng byte. Footer nên có checksum riêng để phát hiện hỏng metadata footer.

Khi reader scan segment sealed, nó vừa xác minh từng record vừa cập nhật digest. Cuối segment, reader so sánh digest tính lại với digest trong footer.

## 11. Dùng SHA-256 cho digest segment

SHA-256 tạo digest 256 bit, hữu ích để nhận diện nội dung segment và phát hiện thay đổi. Java cung cấp qua MessageDigest:

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

final class SegmentDigest {
    private final MessageDigest digest;

    SegmentDigest() {
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("JDK không hỗ trợ SHA-256", e);
        }
    }

    void update(byte[] bytes) {
        digest.update(bytes);
    }

    byte[] finish() {
        return digest.digest();
    }
}
~~~

Writer cập nhật digest bằng header đã mã hóa và từng record byte theo thứ tự append. Khi seal segment, gọi finish() để lấy digest và ghi vào footer.

Reader tạo digest mới, đọc lại chính xác các byte được định nghĩa trong phạm vi segment, rồi so sánh bằng MessageDigest.isEqual(expected, actual).

Không tái sử dụng cùng một MessageDigest cho segment tiếp theo mà quên reset. digest() hoàn tất phép tính và reset trạng thái theo API; mỗi segment cần một phiên digest riêng hoặc khởi tạo lại rõ ràng.

## 12. Header và footer cũng phải được bảo vệ

Nếu chỉ bảo vệ record, header hoặc footer vẫn có thể bị sửa mà không phát hiện ngay. Ví dụ segment ID bị thay đổi hoặc footer khai báo sai sequence cuối.

Một định dạng segment nên bảo vệ:

- Header: magic, format version, segment ID, first sequence và flags.
- Footer: record count, first/last sequence, data byte count và segment digest.
- Manifest: generation ID, tên segment, sequence range, kích thước và checksum/digest.

Có thể dùng CRC32C cho header/footer nhỏ, và SHA-256 cho toàn bộ segment. Khi reader xác minh footer, phải kiểm tra cả checksum footer lẫn digest segment.

Không đưa trường checksum của footer vào chính checksum footer. Phạm vi byte phải được định nghĩa chính xác trong format specification.

## 13. Checksum phát hiện mất record và đảo thứ tự ra sao?

Giả sử segment có record sequence 100, 101, 102 và 103. Một lỗi sao chép làm mất record 102:

~~~text
Nguồn:       100 -> 101 -> 102 -> 103
Bản lỗi:     100 -> 101 ------> 103
~~~

CRC của record 100, 101 và 103 vẫn có thể hợp lệ, vì nội dung từng record không thay đổi. Nhưng kiểm tra sequence phát hiện thiếu 102; digest segment cũng không khớp vì chuỗi byte đã thay đổi.

Nếu hai record bị đảo:

~~~text
Nguồn:       100 -> 101 -> 102 -> 103
Bản lỗi:     100 -> 102 -> 101 -> 103
~~~

CRC từng record vẫn hợp lệ. Sequence order và digest segment phát hiện sự thay đổi thứ tự.

Do đó, record checksum, sequence validation và segment digest bổ sung cho nhau. Không nên chỉ dùng một trong ba.

## 14. Checksum không tự phát hiện mọi dạng mất hoặc thay thế segment

Nếu toàn bộ một segment bị xóa khỏi thư mục, không thể tính checksum của tệp không còn tồn tại. Cần metadata cấp cao hơn như manifest để biết segment nào phải có.

Manifest nên chứa danh sách segment ID, sequence range, kích thước và digest. Khi khởi động, ứng dụng đối chiếu danh sách dự kiến với các tệp thực tế để phát hiện segment bị thiếu hoặc thừa.

Nếu manifest và segment đều bị sửa đồng thời, checksum không khóa có thể được tính lại. Với nhu cầu chống giả mạo, cần một anchor đáng tin cậy như MAC, chữ ký số hoặc digest được lưu ở miền tin cậy khác.

Một hash chain có thể liên kết segment hiện tại với digest segment trước:

~~~text
H0 = hash(header_1 || nội dung segment 1)
H1 = hash(H0 || header_2 || nội dung segment 2)
H2 = hash(H1 || header_3 || nội dung segment 3)
~~~

Nếu manifest lưu digest cuối ở nơi đáng tin cậy, việc xóa hoặc đổi thứ tự segment có thể bị phát hiện. Nếu kẻ sửa dữ liệu có thể sửa cả toàn bộ chain và anchor, hash chain đơn thuần không cung cấp xác thực.

## 15. Phân biệt tail incomplete với checksum mismatch

Sau crash, scanner có thể gặp nhiều tình huống:

| Tình trạng | Cách diễn giải |
| --- | --- |
| EOF trước khi đủ header | Record cuối chưa có đủ header |
| Header hợp lệ nhưng thiếu payload/trailer theo length | Tail có thể bị cắt cụt |
| Đủ byte nhưng CRC32C sai | Record đã đọc đủ nhưng nội dung không khớp checksum |
| Marker sai | Record không hợp lệ hoặc bị hỏng |
| Sequence lặp/nhảy | Có thể mất, trùng hoặc đảo record |
| Footer segment thiếu | Segment chưa được seal hoàn chỉnh |
| Footer đủ nhưng digest sai | Nội dung segment hoặc metadata không khớp |

Tail thiếu byte ở cuối có thể được xử lý bằng truncate về offset record hợp lệ cuối, dưới khóa độc quyền và theo chính sách recovery.

Record đủ chiều dài nhưng CRC sai không nên tự động bỏ qua. Nó có thể do bit rot, ghi sai, torn write hoặc hỏng ở vùng giữa. Hãy dừng scan, giữ bằng chứng và phục hồi từ replica/backup hoặc quy trình salvage được phê duyệt.

Không tìm magic kế tiếp để tự đồng bộ lại sau corruption. Payload có thể chứa magic byte và gây nhận diện nhầm ranh giới.

## 16. Scrubbing: kiểm tra dữ liệu định kỳ

Nếu chỉ xác minh checksum khi ứng dụng đọc record, các segment ít được truy cập có thể bị hỏng trong thời gian dài mà không ai phát hiện.

**Scrubbing** là quá trình đọc định kỳ các segment/snapshot, xác minh record checksum, segment digest, sequence và manifest. Scrubber giúp phát hiện bit rot hoặc lỗi copy trước khi dữ liệu cần dùng.

Một quy trình scrub:

1. Lấy snapshot danh sách segment hoặc pin generation để retention không xóa trong lúc đọc.
2. Đọc từng segment sealed theo thứ tự.
3. Xác minh header, record framing, CRC và sequence.
4. Tính lại segment digest và so sánh footer.
5. Đối chiếu kích thước và digest với manifest.
6. Ghi nhận kết quả, offset lỗi và segment ID.
7. Nếu lỗi, đánh dấu segment degraded/quarantined và cảnh báo.
8. Phục hồi từ replica/backup đã xác minh nếu có.

Scrubbing tiêu thụ I/O đọc. Có thể chạy theo lịch, giới hạn băng thông và ưu tiên segment cũ hoặc ít được đọc.

## 17. Phát hiện hỏng khác với sửa chữa dữ liệu

Checksum cho biết dữ liệu không khớp, nhưng không cho biết byte đúng phải là gì. Để sửa chữa cần một nguồn bản sao đáng tin cậy:

- Replica độc lập có checksum hợp lệ.
- Backup đã được kiểm tra restore.
- Snapshot khác có cùng generation/sequence.
- Một bản sao segment được lưu ở miền lỗi khác.

Quy trình repair nên:

1. Ngừng ghi hoặc cô lập vùng dữ liệu bị ảnh hưởng.
2. Ghi nhận segment ID, record sequence và offset lỗi.
3. Giữ bản hỏng để điều tra.
4. Tìm replica/backup có generation và sequence tương thích.
5. Xác minh checksum của bản thay thế.
6. Công bố bản phục hồi theo quy trình atomic publish.
7. Cập nhật manifest sau khi dữ liệu thay thế đã sẵn sàng.
8. Chạy scrub lại toàn bộ phạm vi liên quan.

Không tự động sửa bằng cách lấy payload từ một record khác chỉ vì sequence giống nhau; cần xác minh định danh và nguồn bản sao.

## 18. Kiểm tra checksum trong backup và restore

Backup phải bảo toàn cả dữ liệu và metadata checksum. Khi sao chép:

- Tính digest của nguồn hoặc đọc digest đã xác minh.
- Copy sang tệp tạm tại đích.
- Force bản sao nếu hợp đồng backup yêu cầu durability.
- Tính lại checksum/digest ở đích.
- So sánh với nguồn.
- Công bố backup manifest sau khi tất cả thành phần đã được xác minh.

Trong restore, không chỉ tin manifest backup. Hãy xác minh từng segment và snapshot trước khi đưa vào live store.

Nếu copy bị ngắt giữa chừng, tệp đích có thể tồn tại nhưng thiếu byte. Chỉ dựa vào kích thước là chưa đủ; checksum và format validation phải chạy trước publication.

## 19. Checksum và concurrency khi ghi log

Nếu nhiều writer cùng append, cần đảm bảo checksum được tính trên đúng byte record mà writer thực sự ghi. Không được chia record thành nhiều thao tác không có giao thức khóa rồi để các byte xen kẽ.

Một writer nên:

1. Cấp sequence dưới khóa.
2. Serialize payload.
3. Mã hóa header và payload.
4. Tính CRC trên byte đã mã hóa.
5. Giữ khóa trong suốt writeFully.
6. Cập nhật segment digest theo đúng thứ tự byte.
7. Force theo chính sách commit.
8. Chỉ sau đó mới xác nhận durable.

Nếu write hoặc force thất bại, không tiếp tục dùng digest trong bộ nhớ như thể segment vẫn đồng bộ với tệp. Recovery phải scan byte trên đĩa và dựng lại digest từ record hợp lệ.

Với nhiều process, dùng single writer hoặc kết hợp khóa trong JVM với FileLock trên lock file ổn định. Checksum không thay thế khóa và không ngăn lost update.

## 20. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Checksum chỉ bao phủ payload | Header/sequence/length có thể bị sửa | Bao phủ các trường điều khiển và payload |
| Không giới hạn payload length | Header lỗi có thể gây cấp phát bộ nhớ quá lớn | Kiểm tra giới hạn trước cấp phát |
| Không cố định byte order | Writer và reader tính checksum khác nhau | Định nghĩa big-endian/little-endian rõ |
| Dùng CRC như cơ chế xác thực | Người sửa dữ liệu có thể tính lại CRC | Dùng MAC/chữ ký khi cần chống giả mạo |
| Không checksum footer | Metadata segment có thể sai mà không phát hiện | Bảo vệ footer riêng |
| Chỉ checksum từng record | Mất/đảo record có thể không bị phát hiện | Thêm sequence và segment digest |
| Chỉ checksum segment | Khó định vị record hỏng | Có record CRC |
| Bỏ qua CRC mismatch | Dữ liệu sai đi vào state | Dừng, quarantine và phục hồi |
| Truncate mọi lỗi checksum | Có thể xóa dữ liệu hợp lệ sau vùng hỏng | Chỉ truncate tail incomplete theo policy |
| Không scrub segment cũ | Bit rot có thể tồn tại lâu | Scrub định kỳ |
| Cập nhật digest trong RAM rồi tiếp tục sau write lỗi | Digest không còn phản ánh byte trên đĩa | Recovery dựng lại digest |
| Xem checksum đúng là dữ liệu durable | Có thể mất dữ liệu sau power loss | Force theo commit policy |
| Không kiểm tra manifest | Không phát hiện segment bị thiếu | Đối chiếu inventory và digest |

## 21. Kiểm thử checksum và phát hiện corruption

Một bộ kiểm thử nên có:

| Tình huống | Điều cần xác minh |
| --- | --- |
| Payload rỗng | CRC vẫn được tính trên header |
| Payload UTF-8 nhiều byte | Length và CRC dùng byte đã mã hóa |
| Thay một bit trong payload | Record CRC không khớp |
| Thay sequence | CRC không khớp |
| Thay payload length | Reader từ chối trước cấp phát quá lớn |
| Thay CRC field | Reader phát hiện mismatch |
| Thay commit marker | Reader từ chối record |
| Cắt tệp tại từng offset | Scanner phân loại tail incomplete |
| Đổi thứ tự hai record | Sequence và segment digest phát hiện |
| Xóa một record giữa segment | Sequence range và digest phát hiện |
| Ghép hai segment khác nhau | Segment ID/digest/manifest không khớp |
| Sửa footer | Footer checksum hoặc digest validation thất bại |
| Copy backup thiếu byte | Digest đích không khớp |
| Scrub segment cũ | Phát hiện corruption dù không có reader nghiệp vụ |
| Recovery sau checksum mismatch | Không âm thầm bỏ record hoặc tự truncate vùng giữa |

Có thể tạo fixture bằng cách copy tệp hợp lệ rồi lật một bit tại offset đã biết. Không sửa dữ liệu gốc dùng cho các test khác. Kiểm thử thêm các giá trị length âm, quá giới hạn và gây overflow để bảo đảm scanner từ chối an toàn.

## 22. Quy trình kiểm soát toàn vẹn từ ghi đến đọc

Một luồng xử lý tiêu chuẩn:

~~~text
Serialize payload
       |
       v
Tạo header + sequence + length
       |
       v
Tính CRC32C của header và payload
       |
       v
Ghi CRC + commit marker
       |
       v
writeFully vào log
       |
       v
force theo durability policy
       |
       v
ACK caller
       |
       v
Reader xác minh CRC trước khi apply
       |
       v
Scrubber xác minh segment digest định kỳ
~~~

Ở cấp segment, khi seal:

1. Dừng append.
2. Tính digest trên header và toàn bộ record byte theo thứ tự.
3. Ghi footer gồm sequence range, record count, byte count và digest.
4. Ghi checksum footer.
5. Force segment.
6. Công bố tên sealed và cập nhật manifest theo giao thức.
7. Reader xác minh footer và digest trước khi tin segment.

Nếu có lỗi ở bất kỳ bước nào, giữ nguồn cũ và chạy recovery. Không publish segment mới hoặc xóa input trước khi checksum/digest được xác minh.

## 23. Checklist trước khi đưa vào ứng dụng

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Định dạng record có checksum không? | Có trường CRC/checksum rõ |
| Phạm vi byte được bảo vệ là gì? | Version, flags, sequence, length và payload |
| Byte order đã cố định chưa? | Writer/reader thống nhất |
| Payload length có giới hạn không? | Kiểm tra trước cấp phát |
| Reader xác minh trước deserialize/apply không? | Dữ liệu sai không đi vào state |
| Có segment digest không? | Phát hiện mất, đổi thứ tự hoặc ghép segment |
| Header/footer có được bảo vệ không? | Có checksum riêng hoặc nằm trong digest |
| Manifest có inventory và digest không? | Phát hiện segment thiếu/thừa |
| Tail incomplete khác CRC mismatch không? | Recovery policy riêng |
| Có scrub định kỳ không? | Phát hiện hỏng dữ liệu ít được đọc |
| Có replica/backup để repair không? | Có nguồn phục hồi đã xác minh |
| Checksum có bị nhầm với durability không? | Force và ACK có hợp đồng riêng |
| Có cần chống sửa đổi có chủ đích không? | MAC/chữ ký và quản lý khóa nếu cần |
| Đã test bit flip, truncate và reorder chưa? | Có corruption test |
| Đã xác minh backup/restore chưa? | Digest được kiểm tra ở đích |

Checksum ở cấp record giúp phát hiện bản ghi bị thay đổi và khoanh vùng lỗi; digest ở cấp segment giúp phát hiện thiếu, đổi thứ tự hoặc ghép nhầm dữ liệu trong cả phân đoạn. Khi định nghĩa chính xác phạm vi byte, kiểm tra trước khi deserialize, xác minh footer/manifest và scrub định kỳ, ứng dụng có thể phát hiện corruption sớm. Muốn sửa dữ liệu cần replica hoặc backup đã xác minh; muốn chống giả mạo cần MAC/chữ ký; muốn bảo đảm durability vẫn phải dùng force và giao thức commit riêng.
