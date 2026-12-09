# Thiết kế mã kiểm tra cho bản ghi và khối dữ liệu

## Mục tiêu của bài học

Khi ứng dụng lưu dữ liệu xuống tệp, nội dung có thể bị cắt cụt, thay đổi ngoài dự kiến hoặc hỏng trong quá trình ghi, sao chép và khôi phục. Một cơ chế kiểm tra (integrity check) giúp phát hiện những thay đổi đó trước khi ứng dụng tin và sử dụng dữ liệu.

**Checksum** (mã kiểm tra) là giá trị được tính từ một dãy byte theo thuật toán xác định. Khi đọc lại, ứng dụng tính lại giá trị và so sánh với giá trị đã lưu. Nếu hai giá trị khác nhau, dữ liệu không còn khớp với nội dung đã được kiểm tra lúc ghi.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, checksum thường được dùng cho bản ghi, khối dữ liệu, nhật ký nối tiếp, tệp backup hoặc metadata. Thiết kế đúng cần xác định chính xác byte nào được bảo vệ, thuật toán nào phù hợp, checksum được lưu ở đâu và ứng dụng phải làm gì khi xác minh thất bại.

Bài học này trình bày:

- Phân biệt checksum, hash mật mã, MAC và chữ ký số.
- Xác định phạm vi byte cần kiểm tra trong một record hoặc block.
- Thiết kế layout có version, length và checksum.
- Tính CRC32C và SHA-256 trong Java.
- Xác minh dữ liệu theo luồng mà không cần tải toàn bộ vào bộ nhớ.
- Xử lý checksum sai, dữ liệu thiếu và bản ghi bị cắt cụt.
- Quản lý thay đổi thuật toán và khóa.
- Xây dựng ma trận kiểm thử cho tính toàn vẹn.

Các ví dụ Java trong bài dùng Java 11 trở lên. API CRC32C có từ Java 9.

## 1. Tính toàn vẹn dữ liệu và mã kiểm tra

**Integrity** (tính toàn vẹn) trả lời câu hỏi: dữ liệu đọc lại có còn khớp với dữ liệu đã được ghi hoặc xác nhận trước đó không?

Ví dụ, một bản ghi tài khoản chứa số dư 125000. Nếu một byte bị thay đổi do lỗi lưu trữ, nội dung đọc lại có thể trở thành một giá trị khác. Nếu bản ghi có checksum, ứng dụng có thể phát hiện byte hiện tại không còn khớp với checksum đã lưu.

Checksum hữu ích để phát hiện:

- Byte bị thay đổi ngoài dự kiến.
- Bản ghi bị cắt cụt hoặc thiếu một phần.
- Lỗi trong quá trình sao chép hoặc truyền dữ liệu.
- Một khối dữ liệu bị ghi sai hoặc đọc sai.
- Một số dạng hỏng dữ liệu do lỗi thiết bị hoặc phần mềm.

Checksum không tự bảo đảm:

- Nội dung đúng quy tắc nghiệp vụ.
- Dữ liệu đã được ghi bền vững xuống thiết bị.
- Bản ghi thuộc đúng đối tượng nếu không kiểm tra định danh.
- Dữ liệu không bị sửa đổi có chủ đích bởi người có thể tính lại checksum.

Cần kết hợp checksum với parser, validation, ghi nguyên tử, khóa và backup theo yêu cầu của ứng dụng.

### Phân biệt các khái niệm

| Khái niệm | Mục đích | Có khóa bí mật? | Phát hiện lỗi ngẫu nhiên? | Chống sửa đổi có chủ đích? |
|---|---|---:|---:|---:|
| Checksum / CRC | Phát hiện lỗi byte | Không | Có | Không |
| Hash mật mã | Tạo digest có tính chống va chạm cao | Không | Có | Không, nếu attacker thay được cả dữ liệu và digest |
| MAC / HMAC | Xác thực dữ liệu bằng bí mật chung | Có | Có | Có, nếu khóa được bảo vệ |
| Chữ ký số | Xác minh dữ liệu bằng khóa công khai | Có khóa riêng khi ký | Có | Có, nếu khóa riêng được bảo vệ |

Một checksum đúng chỉ chứng minh rằng byte hiện tại khớp với checksum hiện tại. Nếu một tác nhân sửa cả payload và checksum, CRC hoặc hash không khóa vẫn có thể được tính lại.

## 2. Chọn thuật toán phù hợp

Không nên dùng một thuật toán duy nhất cho mọi mục đích. Hãy chọn theo loại lỗi cần phát hiện, mức độ đe dọa, kích thước dữ liệu và chi phí xử lý.

| Thuật toán/cơ chế | Đặc điểm | Trường hợp phù hợp |
|---|---|---|
| CRC32 | CRC 32-bit, nhanh, phổ biến | Định dạng cũ hoặc hệ thống đã quy định CRC32 |
| CRC32C | CRC 32-bit dùng đa thức Castagnoli, thường có tăng tốc phần cứng | Phát hiện lỗi ngẫu nhiên trong record, block hoặc log |
| SHA-256 | Hash mật mã 256-bit | Digest của tệp, nội dung backup hoặc dữ liệu cần fingerprint |
| HMAC-SHA-256 | MAC dựa trên SHA-256 và khóa bí mật | Xác thực record giữa các thành phần có chung khóa |
| Chữ ký số | Dùng khóa riêng để ký, khóa công khai để xác minh | Dữ liệu cần xác minh nguồn phát hành mà bên nhận không giữ khóa bí mật chung |

### CRC32 và CRC32C

CRC (Cyclic Redundancy Check) được thiết kế để phát hiện lỗi bit và một số mẫu lỗi theo đặc tính của đa thức. CRC thường nhanh và có chi phí lưu trữ thấp. CRC32C dùng biến thể Castagnoli và được hỗ trợ trực tiếp bằng java.util.zip.CRC32C.

CRC32C tạo giá trị 32-bit. Trong Java, getValue() trả về long không âm để biểu diễn giá trị unsigned 32-bit.

CRC phù hợp với lỗi ngẫu nhiên, nhưng không có khả năng xác thực chống kẻ tấn công chủ động. Nếu một tệp có thể bị sửa bởi người không tin cậy, cần HMAC, chữ ký số hoặc cơ chế mã hóa có xác thực.

### SHA-256

SHA-256 tạo digest 256-bit. Digest có thể dùng để kiểm tra một tệp backup hoặc xác định nội dung có thay đổi hay không.

Hash không khóa không xác thực nguồn gốc. Nếu dữ liệu và digest cùng nằm trong vùng mà attacker có thể thay đổi, attacker có thể tính digest mới cho dữ liệu đã sửa.

### HMAC và chữ ký số

HMAC-SHA-256 dùng khóa bí mật được chia sẻ giữa bên tạo và bên xác minh. Bên không có khóa không thể dễ dàng tạo một MAC hợp lệ cho nội dung mới.

Chữ ký số dùng khóa riêng để ký và khóa công khai để xác minh. Bên nhận không cần giữ bí mật chung với bên phát hành. Chữ ký phù hợp cho gói dữ liệu, bản cập nhật hoặc artifact cần xác minh nguồn phát hành.

Khóa bí mật và khóa riêng phải được quản lý riêng khỏi tệp dữ liệu. Không lưu khóa cùng thư mục backup hoặc nhúng trực tiếp vào mã nguồn.

## 3. Xác định phạm vi byte cần được bảo vệ

Trước khi tính checksum, cần trả lời: chính xác những byte nào thuộc nội dung được bảo vệ?

Một record nhị phân có thể có layout:

~~~text
+----------+---------+-------+--------------+----------+----------+
| Magic    | Version | Flags | PayloadLength| Sequence | Payload  |
+----------+---------+-------+--------------+----------+----------+
| 4 bytes  | 2 bytes | 2 B   | 4 bytes      | 8 bytes  | N bytes  |
+----------+---------+-------+--------------+----------+----------+
|                       Checksum (4 bytes)                       |
+-----------------------------------------------------------------+
~~~

Một quy tắc đơn giản là tính checksum trên toàn bộ header và payload, sau đó lưu checksum ở trailer (phần cuối record). Trường checksum không được đưa vào chính phép tính của nó.

Trong ví dụ này, checksum bao phủ:

- Magic number để nhận diện định dạng.
- Version để phát hiện thay đổi phiên bản.
- Flags để phát hiện thay đổi cờ.
- PayloadLength để phát hiện độ dài bị sửa.
- Sequence để phát hiện record bị thay thế hoặc sắp xếp sai nếu sequence là một phần ngữ nghĩa.
- Toàn bộ payload.

Checksum không bao phủ chính bốn byte trailer chứa checksum.

### Vì sao cần bảo vệ header?

Nếu checksum chỉ tính trên payload, một lỗi ở trường length hoặc version có thể khiến ứng dụng đọc sai ranh giới trước khi kiểm tra payload. Nếu header nằm trong phạm vi checksum, ứng dụng có thể phát hiện header đã thay đổi sau khi đọc đủ record.

Tuy nhiên, ứng dụng vẫn phải kiểm tra giới hạn length trước khi cấp phát bộ nhớ. Checksum chỉ có thể được xác minh sau khi đã đọc dữ liệu cần thiết; nó không thay thế bước kiểm tra đầu vào an toàn.

### Bao gồm định danh logic khi cần

Nếu record có thể bị sao chép giữa các file hoặc vị trí, hãy cân nhắc đưa object ID, block index, tenant ID hoặc generation vào vùng được bảo vệ. Điều này giúp phát hiện việc tráo một record hợp lệ sang vị trí hoặc đối tượng khác.

Không nên đưa physical offset vào checksum nếu dữ liệu cần được di chuyển mà vẫn giữ nguyên nội dung hợp lệ. Hãy bảo vệ những thuộc tính có ý nghĩa logic theo định dạng.

## 4. Quy tắc tuần tự hóa trước khi tính checksum

Checksum được tính trên byte, không phải trên khái niệm đối tượng trong Java. Vì vậy, cùng một dữ liệu logic phải được chuyển thành cùng một chuỗi byte nếu muốn checksum ổn định.

Một số nguyên tắc:

- Chọn byte order rõ ràng, chẳng hạn big-endian.
- Chọn charset tường minh cho văn bản, thường là UTF-8.
- Quy định cách biểu diễn số, boolean, null và trường tùy chọn.
- Quy định thứ tự trường nếu định dạng có thể sắp xếp trường.
- Quy định cách xử lý khoảng trắng, newline và BOM nếu là văn bản.
- Không dùng Object.hashCode() hoặc String.hashCode() làm checksum lưu trữ.
- Không dựa vào charset mặc định hoặc thứ tự duyệt của một map không có quy tắc ổn định.

Ví dụ, hai JSON document sau có thể mang cùng ý nghĩa nhưng byte khác nhau:

~~~json
{"id":"u-1","active":true}
~~~

~~~json
{
  "active": true,
  "id": "u-1"
}
~~~

Nếu checksum được tính trên byte gốc, hai tài liệu có checksum khác nhau. Điều đó không sai: checksum đang xác nhận chính xác cách biểu diễn đã lưu.

Nếu mục tiêu là checksum theo ngữ nghĩa JSON, ứng dụng cần một quy tắc canonical serialization thống nhất trước khi tính hash. Không nên tự bỏ khoảng trắng hoặc sắp xếp trường theo cách không được đặc tả.

## 5. Định nghĩa layout và phiên bản checksum

Một record format nên xác định các thuộc tính sau:

| Thuộc tính | Ví dụ | Vì sao cần |
|---|---|---|
| Magic | FPR1 | Nhận diện đúng loại record |
| Format version | 1 | Chọn parser và layout |
| Checksum algorithm | CRC32C | Biết cách tính lại |
| Checksum width | 4 byte | Biết số byte trailer |
| Byte order | Big-endian | Đọc/ghi trường số nhất quán |
| Coverage | Header + payload | Biết phạm vi được bảo vệ |
| Length limit | 4 MiB | Ngăn cấp phát quá lớn |
| Record sequence | Số tăng dần | Phát hiện thiếu hoặc sai thứ tự nếu cần |

Không nên suy luận thuật toán từ kích thước checksum. Nhiều thuật toán có cùng độ dài hoặc cách lưu tương tự. Hãy quy định algorithm ID hoặc gắn thuật toán với format version.

Nếu cần đổi CRC32C sang HMAC-SHA-256, hãy thiết kế phiên bản format mới hoặc metadata thuật toán rõ ràng. Reader cần biết cách đọc dữ liệu cũ trong giai đoạn chuyển tiếp.

## 6. Tính CRC32C cho một record trong Java

Ví dụ sau dùng header 20 byte big-endian:

- Magic: 4 byte.
- Version: 2 byte.
- Flags: 2 byte.
- Payload length: 4 byte.
- Sequence: 8 byte.

CRC32C bao phủ toàn bộ header và payload. Checksum được ghi thành 4 byte big-endian ở cuối record.

~~~java
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.zip.CRC32C;

static final int MAGIC = 0x46505231;
static final short FORMAT_VERSION = 1;
static final int MAX_PAYLOAD_BYTES = 4 * 1024 * 1024;

static byte[] createHeader(long sequence, byte[] payload) {
    if (payload == null) {
        throw new IllegalArgumentException("Payload không được null");
    }
    if (sequence < 0) {
        throw new IllegalArgumentException("Sequence không được âm");
    }
    if (payload.length > MAX_PAYLOAD_BYTES) {
        throw new IllegalArgumentException("Payload quá lớn");
    }

    ByteBuffer header = ByteBuffer.allocate(20)
        .order(ByteOrder.BIG_ENDIAN);

    header.putInt(MAGIC);
    header.putShort(FORMAT_VERSION);
    header.putShort((short) 0); // Flags
    header.putInt(payload.length);
    header.putLong(sequence);

    return header.array();
}

static long calculateRecordCrc(byte[] header, byte[] payload) {
    CRC32C crc = new CRC32C();
    crc.update(header, 0, header.length);
    crc.update(payload, 0, payload.length);
    return crc.getValue();
}

static void writeRecord(
        OutputStream destination,
        long sequence,
        byte[] payload) throws IOException {

    byte[] header = createHeader(sequence, payload);
    long crcValue = calculateRecordCrc(header, payload);

    DataOutputStream output = new DataOutputStream(destination);
    output.write(header);
    output.write(payload);
    output.writeInt((int) crcValue);
}
~~~

DataOutputStream.writeInt() ghi số nguyên theo big-endian, khớp với byte order đã chọn cho header. Ép long checksum về int giữ lại đúng 32 bit thấp; khi đọc lại, cần chuyển giá trị int sang unsigned để so sánh.

Method writeRecord không đóng destination; quyền sở hữu stream vẫn thuộc caller. Caller cần flush hoặc đóng stream ở lớp quản lý tài nguyên phù hợp. Nếu ghi vào tệp quan trọng, cần kết hợp quy trình ghi tạm, đồng bộ và công bố theo yêu cầu durability.

### Xác minh checksum

Sau khi reader đã đọc đủ header, payload và bốn byte checksum, có thể xác minh:

~~~java
import java.util.zip.CRC32C;

static boolean verifyRecordCrc(
        byte[] header,
        byte[] payload,
        int storedChecksum) {

    long expected = Integer.toUnsignedLong(storedChecksum);
    long actual = calculateRecordCrc(header, payload);

    return actual == expected;
}
~~~

header phải là đúng 20 byte đã đọc từ tệp, không phải một header được tái tạo từ các trường mà chưa xác minh. Nếu tái tạo header, lỗi parse hoặc chuyển đổi có thể làm mất byte gốc cần được bảo vệ.

Trước khi cấp phát payload, reader phải kiểm tra magic, version và payload length theo giới hạn đã quy định. Sau khi đọc đủ payload và trailer, xác minh CRC rồi mới chuyển payload sang parser hoặc đưa vào trạng thái đang hoạt động.

## 7. Đọc và xác minh record đúng thứ tự

Một reader an toàn nên thực hiện theo thứ tự:

1. Đọc byte đầu tiên của header để phân biệt EOF sạch giữa hai record với record bắt đầu.
2. Nếu đã bắt đầu record, đọc đủ phần header còn lại.
3. Kiểm tra magic, version, flags và length.
4. Từ chối length âm hoặc vượt giới hạn trước khi cấp phát.
5. Đọc đủ payload.
6. Đọc đủ checksum trailer.
7. Tính lại checksum trên đúng byte header và payload.
8. So sánh checksum.
9. Chỉ khi checksum khớp mới parse payload và xác thực nghiệp vụ.

Nếu EOF xảy ra sau khi đã đọc một phần header, payload hoặc trailer, record bị cắt cụt. Không được xem mọi EOFException là EOF sạch. EOF sạch chỉ được chấp nhận khi xảy ra trước byte đầu tiên của record mới, theo định dạng nối record.

### Không dùng dữ liệu trước khi xác minh

Nếu parser tạo đối tượng và cập nhật trạng thái ứng dụng trước khi checksum được xác minh, dữ liệu hỏng có thể đã ảnh hưởng đến hệ thống. Với record có checksum, hãy xác minh byte trước rồi mới deserialize, hoặc parse vào vùng tạm chưa được công bố.

Checksum không thay thế validation. Sau khi checksum hợp lệ, ứng dụng vẫn phải kiểm tra schema, ID, version nghiệp vụ và các ràng buộc dữ liệu.

## 8. Tính checksum theo luồng cho khối dữ liệu lớn

Không phải lúc nào cũng cần tải toàn bộ block vào một mảng byte. Với file lớn, có thể cập nhật checksum theo từng chunk.

Ví dụ tính CRC32C cho header và đúng payloadLength byte:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.util.zip.CRC32C;

static long calculateBlockCrc(
        byte[] header,
        InputStream payload,
        int payloadLength) throws IOException {

    if (payloadLength < 0 || payloadLength > MAX_PAYLOAD_BYTES) {
        throw new IOException("Độ dài block không hợp lệ");
    }

    CRC32C crc = new CRC32C();
    crc.update(header, 0, header.length);

    byte[] buffer = new byte[8192];
    int remaining = payloadLength;

    while (remaining > 0) {
        int requested = Math.min(buffer.length, remaining);
        int count = payload.read(buffer, 0, requested);

        if (count == -1) {
            throw new EOFException("Block bị cắt cụt");
        }

        crc.update(buffer, 0, count);
        remaining -= count;
    }

    return crc.getValue();
}
~~~

Hàm trên chỉ đọc đúng số byte của payload. Nếu nguồn kết thúc trước khi đủ, nó báo EOFException. Caller đọc checksum trailer sau đó và so sánh với kết quả.

Với block lớn hơn giới hạn ví dụ, hãy dùng một giới hạn khác phù hợp và kiểm soát tài nguyên. Không được tin payloadLength từ tệp trước khi kiểm tra giới hạn.

### Vì sao phải giữ trạng thái checksum giữa các chunk?

CRC32C duy trì trạng thái nội bộ. Mỗi lần gọi update tiếp tục tính trên phần byte tiếp theo. Kết quả cuối cùng tương đương với việc tính trên toàn bộ dãy byte liên tục, miễn là các chunk được đưa vào đúng thứ tự và không bỏ sót byte.

Không tạo một CRC mới cho từng chunk rồi chỉ so sánh riêng từng giá trị nếu định dạng chỉ lưu một checksum toàn block. Nếu cần checksum từng chunk, đó là một định dạng khác và cần lưu ranh giới cùng checksum cho từng chunk.

## 9. SHA-256 cho tệp hoặc block

Khi cần digest mật mã, Java cung cấp MessageDigest. SHA-256 có thể được dùng cho một tệp backup hoặc nội dung block.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(InputStream input)
        throws IOException, NoSuchAlgorithmException {

    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[8192];
    int count;

    while ((count = input.read(buffer)) != -1) {
        digest.update(buffer, 0, count);
    }

    return digest.digest();
}
~~~

Hàm đọc đến EOF và trả về digest 32 byte. Nếu định dạng yêu cầu đúng một số byte, caller phải kiểm tra length và không chỉ dựa vào EOF. Nếu stream là một phần của record có header, digest cần bao phủ đúng các byte đã được đặc tả, không nhất thiết chỉ payload.

Khi lưu digest, có thể lưu byte thô 32 byte hoặc biểu diễn hex 64 ký tự. Nếu dùng hex, cần quy định chữ thường/chữ hoa và cách parse nhất quán.

### So sánh digest

Khi so sánh digest do hệ thống khác cung cấp, dùng MessageDigest.isEqual(expected, actual) thay vì tự viết vòng lặp dừng ở byte đầu tiên khác nhau. Đảm bảo cả hai mảng có đúng độ dài theo thuật toán đã chọn.

SHA-256 không có khóa bí mật. Nếu attacker có thể thay cả tệp lẫn file chứa digest, digest không chứng minh được nội dung chưa bị sửa đổi có chủ đích. Dùng HMAC hoặc chữ ký số khi cần xác thực.

## 10. HMAC-SHA-256 để xác thực dữ liệu

HMAC kết hợp hash mật mã với một khóa bí mật. Chỉ thành phần có khóa mới có thể tạo MAC hợp lệ cho nội dung mới.

Ví dụ tính HMAC-SHA-256:

~~~java
import java.security.GeneralSecurityException;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

static byte[] calculateHmac(
        SecretKey secretKey,
        byte[] header,
        byte[] payload) throws GeneralSecurityException {

    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(secretKey);
    mac.update(header);
    mac.update(payload);

    return mac.doFinal();
}
~~~

Khi xác minh, tính lại HMAC trên cùng byte và so sánh với tag đã lưu:

~~~java
import java.security.MessageDigest;

static boolean verifyHmac(
        byte[] expectedTag,
        byte[] actualTag) {

    return MessageDigest.isEqual(expectedTag, actualTag);
}
~~~

Trong thực tế, header nên chứa hoặc liên kết với key ID và phiên bản thuật toán. Key ID phải nằm trong vùng được xác thực để attacker không thể thay đổi thông tin chọn khóa mà không bị phát hiện.

### Quản lý khóa HMAC

- Không lưu khóa bí mật cạnh dữ liệu mà khóa đang bảo vệ.
- Dùng kho bí mật hoặc cơ chế quản lý khóa phù hợp với môi trường triển khai.
- Giới hạn quyền truy cập khóa theo vai trò.
- Có quy trình xoay khóa và nhận diện phiên bản khóa.
- Không ghi khóa hoặc HMAC key material vào log.
- Khi xác minh thất bại, không tự động thử khóa bất kỳ hoặc bỏ qua kiểm tra.

HMAC cung cấp xác thực giữa các bên cùng giữ bí mật. Nó không cho phép người nhận công khai xác minh mà không có khóa bí mật chung.

## 11. Chữ ký số cho dữ liệu cần xác minh nguồn phát hành

Nếu dữ liệu được tạo bởi một bên và phân phối cho nhiều bên nhận, chữ ký số có thể phù hợp hơn HMAC. Bên phát hành ký bằng private key; bên nhận dùng public key để xác minh.

Một chữ ký thường bao phủ digest hoặc byte nội dung theo thuật toán chữ ký đã chọn. Phần metadata như algorithm ID, key ID, version và context cũng cần được liên kết vào dữ liệu được ký.

Chữ ký số hữu ích cho:

- Gói dữ liệu được phát hành cho nhiều hệ thống.
- Bản backup chuyển giữa các tổ chức.
- File cấu hình hoặc manifest cần xác minh người phát hành.
- Artifact được lưu trữ lâu dài và xác minh sau này.

Chữ ký số không tự mã hóa nội dung. Người có quyền đọc tệp vẫn có thể đọc payload trừ khi có lớp mã hóa riêng. Chữ ký cũng không thay thế việc kiểm tra version, length và cấu trúc trước khi sử dụng.

## 12. Checksum theo record, block hay toàn tệp

Phạm vi checksum ảnh hưởng khả năng phát hiện lỗi và chi phí phục hồi.

| Phạm vi | Ưu điểm | Hạn chế |
|---|---|---|
| Mỗi record | Có thể xác định record lỗi; đọc độc lập | Tăng overhead trailer trên từng record |
| Mỗi block | Phù hợp dữ liệu lớn; đọc hoặc phục hồi theo vùng | Cần quản lý block index và ranh giới |
| Toàn tệp | Đơn giản cho kiểm tra toàn bộ artifact | Muốn xác minh thường phải đọc toàn bộ; khó xác định vị trí lỗi |
| Manifest của nhiều block | Có thể xác minh danh sách block và phiên bản | Manifest cần được bảo vệ và cập nhật nhất quán |

### Checksum mỗi record

Phù hợp với log hoặc file chứa nhiều record độc lập. Khi một record lỗi, ứng dụng có thể xác định sequence hoặc offset tương ứng.

### Checksum mỗi block

Phù hợp với file lớn, backup nhiều phần hoặc dữ liệu truy cập theo vị trí. Mỗi block có thể có index, length và checksum riêng.

Khi block được chuyển sang vị trí khác, checksum chỉ bao phủ payload sẽ không phát hiện việc tráo block. Nếu vị trí hoặc danh tính block có ý nghĩa, hãy đưa block index, object ID hoặc generation vào vùng được bảo vệ.

### Checksum toàn tệp

Phù hợp để xác minh bản backup sau khi sao chép. Tuy nhiên, nó không cho biết block nào bị lỗi. Nếu cần khôi phục từng vùng, có thể kết hợp checksum block và digest toàn tệp.

### Merkle tree

Với tập dữ liệu rất lớn, Merkle tree tổng hợp hash của các block thành một root hash. Khi có root hash đáng tin cậy, có thể xác minh một block bằng proof gồm các hash ở những nhánh liên quan thay vì đọc toàn bộ tệp.

Merkle tree hữu ích cho dữ liệu chia chunk, đồng bộ một phần hoặc xác minh nội dung từ nguồn không tải toàn bộ. Root hash vẫn cần được bảo vệ bằng chữ ký, HMAC hoặc một kênh tin cậy nếu chống sửa đổi có chủ đích.

## 13. Xử lý checksum không khớp

Khi checksum không khớp, không được tiếp tục sử dụng payload như thể nó hợp lệ.

Một quy trình xử lý có thể gồm:

1. Dừng parse hoặc công bố record hiện tại.
2. Ghi nhận file, offset, record sequence và algorithm version.
3. Phân biệt checksum sai với dữ liệu bị cắt cụt hoặc lỗi I/O.
4. Đưa record hoặc file vào trạng thái lỗi/quarantine theo chính sách.
5. Thử khôi phục từ bản backup hoặc generation đã xác minh.
6. Nếu là log nối thêm, xác định record lỗi nằm ở đuôi chưa commit hay ở giữa dữ liệu.
7. Không tự động ghi lại checksum mới trên payload hiện tại vì việc đó có thể hợp thức hóa dữ liệu đã hỏng.

### Không tự sửa checksum để bỏ qua lỗi

Nếu checksum sai, tính lại checksum rồi ghi đè lên trailer không khôi phục nội dung gốc. Nó chỉ tạo checksum khớp với dữ liệu đang có, kể cả khi dữ liệu đã bị hỏng.

Chỉ tạo checksum mới khi nội dung được tái tạo từ nguồn đáng tin cậy hoặc sau một thao tác cập nhật hợp lệ đã được xác thực.

### Phân biệt lỗi checksum và lỗi nghiệp vụ

Checksum hợp lệ nhưng số dư âm, ID trùng hoặc trạng thái không được phép vẫn là dữ liệu không hợp lệ về nghiệp vụ. Ngược lại, payload đúng nghiệp vụ nhưng checksum sai vẫn phải bị từ chối cho đến khi có quy trình xác minh/khôi phục.

## 14. Tính toàn vẹn khi cập nhật và ghi nguyên tử

Checksum giúp phát hiện dữ liệu thay đổi; nó không làm cho thao tác ghi trở thành nguyên tử.

Một quy trình cập nhật tệp có thể là:

1. Tạo byte header và payload mới.
2. Tính checksum trên đúng phạm vi đã định nghĩa.
3. Ghi header, payload và checksum vào tệp tạm.
4. Đọc lại hoặc xác minh nội dung tệp tạm nếu yêu cầu kiểm soát cao.
5. Gọi FileChannel.force(true) theo mức durability cần thiết.
6. Công bố tệp mới bằng ATOMIC_MOVE nếu hệ thống tệp hỗ trợ.
7. Khi khởi động, xác minh checksum trước khi sử dụng tệp.

Nếu tiến trình dừng giữa lúc ghi tệp tạm, tệp chính cũ vẫn là bản đang hoạt động theo giao thức công bố. Nếu tệp mới đã được công bố nhưng checksum không hợp lệ, ứng dụng phải chuyển sang recovery; không được mặc định nội dung mới luôn tốt chỉ vì rename thành công.

Với log append-only, checksum ở cuối record giúp phát hiện record cuối bị ghi dở. Chỉ cắt phần đuôi chưa hoàn chỉnh khi định dạng và điểm commit cho phép. Checksum sai ở giữa log cần được xử lý như lỗi toàn vẹn nghiêm trọng, không xem là EOF bình thường.

## 15. Thay đổi thuật toán và di trú định dạng

Thuật toán hoặc phạm vi checksum có thể cần thay đổi theo thời gian. Ví dụ, phiên bản đầu dùng CRC32C, phiên bản sau cần HMAC-SHA-256.

Không nên thay thuật toán rồi đọc mọi record theo cách mới mà không có metadata. Hãy lưu:

- Format version.
- Checksum algorithm ID.
- Checksum length.
- Byte order nếu checksum được lưu dưới dạng số.
- Coverage rule.
- Key ID hoặc key version nếu dùng HMAC.
- Quy tắc xử lý dữ liệu cũ.

### Quy trình di trú

1. Xác định định dạng cũ và mới.
2. Viết reader có thể xác minh record theo đúng thuật toán của từng version.
3. Kiểm tra record cũ trước khi chuyển đổi.
4. Tạo byte theo format mới và tính checksum/MAC mới.
5. Ghi vào generation hoặc tệp tạm.
6. Xác minh toàn bộ dữ liệu đã chuyển đổi.
7. Công bố version mới theo quy trình an toàn.
8. Giữ backup và khả năng rollback cho đến khi restore đã được thử nghiệm.

Nếu dùng HMAC, cần quản lý key version. Khi xoay khóa, reader có thể cần giữ nhiều khóa trong giai đoạn chuyển tiếp để xác minh dữ liệu cũ, nhưng writer chỉ dùng khóa hiện hành theo chính sách. Không giữ khóa cũ vô thời hạn nếu chính sách bảo mật yêu cầu thu hồi.

## 16. Kiểm thử thuật toán và phạm vi checksum

Kiểm thử checksum cần xác minh cả thuật toán lẫn thiết kế layout.

### Kiểm thử vector chuẩn

Với CRC32C, chuỗi byte ASCII 123456789 có giá trị CRC32C chuẩn 0xE3069283. Đây là test vector hữu ích để phát hiện lỗi chọn thuật toán, byte đầu vào hoặc cách triển khai.

Với SHA-256, nên dùng test vector công khai đã được chuẩn hóa. Không chỉ kiểm tra rằng hai lần tính trên cùng dữ liệu cho kết quả giống nhau; một implementation sai nhưng ổn định vẫn có thể vượt qua kiểm thử đó.

### Ma trận kiểm thử

| Nhóm kiểm thử | Tình huống | Kết quả mong đợi |
|---|---|---|
| Test vector | CRC32C của 123456789 | 0xE3069283 |
| Dữ liệu rỗng | Payload có 0 byte | Kết quả đúng theo thuật toán và layout |
| Bit flip | Đổi một bit trong payload | Xác minh thất bại |
| Header corruption | Đổi version, length hoặc sequence | Checksum thất bại sau khi header được đọc an toàn |
| Trailer corruption | Đổi một byte checksum | Xác minh thất bại |
| Truncation | Thiếu một byte header, payload hoặc trailer | Báo record không hoàn chỉnh |
| Wrong length | Length vượt giới hạn | Từ chối trước khi cấp phát |
| Wrong algorithm | Đọc record bằng thuật toán không đúng version | Không xác minh thành công |
| Byte order | Ghi big-endian, đọc theo little-endian | Test phát hiện sai quy ước |
| Chunk boundary | Cùng dữ liệu nhưng chia chunk với kích thước khác | Checksum cuối giống nhau |
| Record swap | Đổi hai record hoặc block có định danh | Phát hiện nếu ID/sequence nằm trong phạm vi bảo vệ |
| HMAC wrong key | Xác minh bằng khóa khác | MAC không hợp lệ |
| HMAC tampering | Sửa payload rồi giữ tag cũ | Xác minh thất bại |
| Key rotation | Đọc record theo key version cũ và ghi bằng key hiện hành | Reader chọn đúng khóa theo metadata |
| Restore | Khôi phục bản backup đã kiểm tra | Digest/checksum và validation đều đạt |

### Kiểm thử theo chunk

Nếu checksum được tính theo luồng, hãy chạy cùng một dữ liệu với nhiều cách chia chunk: 1 byte, 7 byte, 8192 byte và kích thước ngẫu nhiên. Kết quả cuối phải giống nhau khi thứ tự byte không đổi.

### Kiểm thử lỗi ở từng ranh giới

Tạo record rồi cắt lần lượt:

- Giữa magic.
- Giữa version hoặc flags.
- Giữa length.
- Giữa payload.
- Giữa checksum trailer.

Reader phải phân biệt EOF sạch trước record mới với dữ liệu bị cắt cụt sau khi record đã bắt đầu.

## 17. Trình tự triển khai mã kiểm tra

Khi thiết kế checksum cho một định dạng tệp, có thể đi theo trình tự:

1. Xác định loại lỗi cần phát hiện: lỗi ngẫu nhiên hay sửa đổi có chủ đích.
2. Chọn CRC32C, SHA-256, HMAC hoặc chữ ký số theo threat model.
3. Định nghĩa byte serialization và byte order.
4. Xác định chính xác phạm vi header, metadata và payload được bảo vệ.
5. Quy định vị trí, độ dài và byte order của checksum/tag.
6. Đặt giới hạn length trước khi cấp phát hoặc đọc dữ liệu lớn.
7. Tính checksum theo luồng nếu block lớn.
8. Xác minh byte trước khi deserialize hoặc công bố trạng thái.
9. Kết hợp checksum với atomic write, journal và recovery.
10. Ghi algorithm ID, format version và key version vào metadata.
11. Viết test vector, test bit flip, truncation, wrong key và chunk boundary.
12. Thử backup/restore để xác nhận quy trình vận hành.

## Checklist thiết kế

Trước khi đưa checksum vào sử dụng, hãy xác nhận:

- Mục tiêu là phát hiện lỗi ngẫu nhiên hay xác thực chống sửa đổi?
- Thuật toán được chọn có phù hợp với threat model không?
- Header, length, sequence, ID và payload nào nằm trong phạm vi bảo vệ?
- Checksum trailer có được loại khỏi chính phép tính không?
- Byte order và serialization có được quy định rõ không?
- Length có được kiểm tra giới hạn trước khi cấp phát không?
- Reader có đọc đủ record trước khi xác minh không?
- Payload có được xác minh trước khi deserialize hoặc cập nhật trạng thái không?
- CRC/hash có bị nhầm với HMAC hoặc chữ ký số không?
- Khóa HMAC/private key có được quản lý ngoài dữ liệu không?
- Algorithm ID, format version và key version có được lưu không?
- Có quy trình xử lý checksum mismatch và quarantine không?
- Có phân biệt record cuối bị cắt cụt với lỗi checksum ở giữa tệp không?
- Có test vector chuẩn và test lỗi tại từng ranh giới không?
- Backup có checksum và đã thử restore chưa?

## Kết luận

Checksum là một phần của thiết kế định dạng dữ liệu, không phải một trường phụ được thêm vào cuối tệp mà không có quy tắc. Muốn phát hiện lỗi đáng tin cậy, ứng dụng phải xác định byte nào được bảo vệ, cách tuần tự hóa, thuật toán, byte order và cách xử lý khi xác minh thất bại.

CRC32C phù hợp để phát hiện lỗi ngẫu nhiên trong record hoặc block. SHA-256 tạo digest mật mã nhưng không xác thực nguồn nếu digest có thể bị thay cùng dữ liệu. Khi cần chống sửa đổi có chủ đích, hãy dùng HMAC hoặc chữ ký số và quản lý khóa an toàn.

Sau khi xác minh checksum, ứng dụng vẫn cần kiểm tra cấu trúc và quy tắc nghiệp vụ. Kết hợp mã kiểm tra với đọc đủ dữ liệu, giới hạn kích thước, ghi nguyên tử, journal, backup và kiểm thử khôi phục sẽ giúp bảo vệ dữ liệu bền vững trong suốt vòng đời ứng dụng.

