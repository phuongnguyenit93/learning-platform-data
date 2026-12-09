# Kiểm tra dấu nhận diện, phiên bản và kích thước khai báo

Trước khi đọc nội dung của một tệp lưu trữ, ứng dụng cần xác định tệp đó có đúng định dạng mong đợi hay không, phiên bản cấu trúc có được hỗ trợ hay không và các kích thước khai báo có nằm trong giới hạn an toàn hay không. Nếu deserialize ngay một tệp chưa được kiểm tra, ứng dụng có thể đọc nhầm định dạng, cấp phát bộ nhớ quá lớn, đọc vượt ranh giới record hoặc diễn giải dữ liệu cũ theo schema mới.

Một quy trình đọc an toàn bắt đầu bằng dấu nhận diện (magic/signature), tiếp tục với format version và header length, sau đó xác minh payload length, giới hạn kích thước, checksum và cấu trúc record. Chỉ khi các bước kiểm tra đạt yêu cầu mới chuyển payload sang bước deserialize hoặc migration.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Kiểm tra dấu nhận diện, phiên bản và kích thước là một phần của kiểm soát toàn vẹn, recovery và backup: ứng dụng cần phát hiện dữ liệu sai định dạng trước khi ghi đè, truncate hoặc công bố nó như trạng thái hợp lệ.

Sau bài học, người học có thể:

- Giải thích vai trò của magic bytes, format version và header length.
- Phân biệt phiên bản định dạng tệp với phiên bản schema nghiệp vụ.
- Xác minh declared length bằng kích thước thực của tệp.
- Phát hiện số âm, tràn số, header bị cắt và payload chưa đầy đủ.
- Đặt giới hạn cho file, record, chuỗi, số phần tử và độ sâu cấu trúc.
- Kiểm tra checksum trước khi deserialize.
- Xử lý phiên bản cũ, phiên bản mới và field mở rộng có kiểm soát.
- Đọc tệp bằng FileChannel/ByteBuffer mà không nạp toàn bộ dữ liệu vào RAM.
- Thiết kế test cho tệp bị cắt, sửa byte, length sai và header không tương thích.

## 1. Vì sao phải kiểm tra trước khi deserialize?

Một file có đuôi .dat, .bin hoặc .json không chứng minh nội dung bên trong đúng định dạng. Tệp có thể:

- Bị ghi dở khi process chết.
- Bị thay bằng file của một module hoặc phiên bản khác.
- Bị truncate khi copy hoặc restore.
- Có header hợp lệ nhưng payload length bị sửa.
- Có record length vượt quá phần dữ liệu còn lại.
- Chứa version mới mà chương trình cũ không hiểu.
- Bị hỏng một số byte do lỗi thiết bị hoặc truyền tải.
- Được tạo có chủ đích để khiến ứng dụng cấp phát bộ nhớ lớn hoặc chạy vòng lặp quá lâu.

Deserialize trước khi xác minh làm tăng rủi ro. Một length không hợp lệ có thể dẫn đến OutOfMemoryError; một offset tràn có thể làm parser đọc sai vùng; một version không tương thích có thể khiến field bị hiểu nhầm mà không có exception rõ ràng.

Thứ tự xử lý nên là:

    Path/file identity
        -> magic/signature
        -> format version
        -> header length and flags
        -> declared length and bounds
        -> file size and record boundaries
        -> checksum/integrity
        -> structural validation
        -> deserialize
        -> schema migration (if required)
        -> publish/use

Mỗi bước chỉ được sử dụng dữ liệu đã được bước trước xác minh ở mức cần thiết.

## 2. Ba lớp nhận diện cần phân biệt

Một định dạng tệp thường có ít nhất ba loại thông tin:

| Lớp | Ví dụ | Trả lời câu hỏi |
| --- | --- | --- |
| Magic/signature | 4 byte cố định ở đầu file | Đây có phải loại file mà parser này hiểu không? |
| Format version | Major/minor hoặc format revision | Cách mã hóa byte và layout header có tương thích không? |
| Schema version | Version của cấu trúc dữ liệu nghiệp vụ | Các field và ý nghĩa nghiệp vụ có tương thích không? |

Format version thay đổi khi cách biểu diễn vật lý thay đổi, ví dụ đổi byte order, layout header hoặc framing record. Schema version thay đổi khi cấu trúc dữ liệu nghiệp vụ thay đổi, ví dụ thêm field customerTier hoặc đổi ý nghĩa status.

Hai version có thể thay đổi độc lập. Một file có format version được hỗ trợ vẫn có thể chứa schema version chưa được ứng dụng hiểu. Ngược lại, schema nghiệp vụ có thể giống nhau nhưng được lưu bằng hai format khác nhau.

## 3. Magic bytes và chữ ký định dạng

Magic bytes là chuỗi byte cố định ở vị trí xác định, thường ở đầu tệp. Ví dụ:

    46 50 44 42

Các byte này tương ứng với ký hiệu ASCII FPDB. Trong Java có thể khai báo:

    private static final byte[] MAGIC = {
        0x46, 0x50, 0x44, 0x42
    };

Khi đọc, so sánh byte theo byte. Không chuyển sang String rồi so sánh nếu định dạng quy định byte nhị phân; việc chuyển encoding có thể làm thay đổi dữ liệu hoặc tạo ký tự thay thế.

Magic cần đủ đặc trưng để tránh nhận nhầm với file khác. Bốn byte có thể đủ cho một định dạng nội bộ đơn giản; hệ thống cần chống nhầm lẫn cao hơn có thể dùng signature dài hơn và checksum header.

Magic không phải cơ chế xác thực nguồn gốc. Người tạo file có thể dễ dàng sao chép magic bytes. Nó chỉ giúp nhận diện định dạng và phát hiện một số loại file sai đích.

## 4. Header là hợp đồng của parser

Header nên mô tả cách đọc phần còn lại:

- Magic/signature.
- Format major và minor.
- Header length.
- Flags hoặc feature bits.
- Payload length.
- Checksum header và payload nếu định dạng yêu cầu.
- Schema version hoặc store identity.
- Reserved fields có quy tắc rõ ràng.

Header cần có layout cố định, byte order xác định và giới hạn kích thước. Không dùng Java object serialization mặc định làm hợp đồng lâu dài nếu cần kiểm soát định dạng, tương thích và khả năng kiểm tra trước deserialize.

### 4.1. Ví dụ layout header 32 byte

Một format minh họa có thể định nghĩa:

| Offset | Kích thước | Field | Quy tắc |
| --- | ---: | --- | --- |
| 0 | 4 | Magic | ASCII bytes FPDB |
| 4 | 2 | Major version | Unsigned 16-bit |
| 6 | 2 | Minor version | Unsigned 16-bit |
| 8 | 4 | Header length | Unsigned 32-bit |
| 12 | 4 | Flags | Bit field |
| 16 | 8 | Payload length | Signed 64-bit, phải không âm |
| 24 | 4 | Payload CRC32C | Checksum payload |
| 28 | 4 | Header CRC32C | Checksum toàn header với field này đặt 0 |

Tất cả số nguyên dùng big-endian. Header tối thiểu là 32 byte; phiên bản có extension có thể dài hơn nhưng không vượt giới hạn cấu hình, ví dụ 4096 byte.

Đây là một format minh họa để học cách thiết kế, không phải chuẩn bắt buộc cho mọi ứng dụng. Nếu định dạng hiện có đã được công bố, phải tuân thủ layout và version policy hiện hành.

## 5. Kiểm tra magic trước khi diễn giải các field khác

Parser chỉ nên đọc đủ số byte tối thiểu để xác minh signature:

    static void verifyMagic(ByteBuffer header) throws IOException {
        for (byte expected : MAGIC) {
            if (!header.hasRemaining()) {
                throw new EOFException("Header bị cắt trước magic");
            }
            if (header.get() != expected) {
                throw new IOException("Sai magic/signature");
            }
        }
    }

Nếu file ngắn hơn độ dài magic, đây là header truncated. Nếu đủ byte nhưng không khớp, đây là wrong format hoặc dữ liệu hỏng. Ghi nhận hai trường hợp khác nhau để chẩn đoán.

Không thử nhiều parser tùy tiện cho đến khi một parser “đọc được”. Nếu cần hỗ trợ nhiều format, dùng một registry rõ ràng dựa trên signature/version và giới hạn parser được phép.

## 6. Format version: major và minor

Một chính sách phổ biến:

- Major version thay đổi khi format không còn tương thích ngược.
- Minor version tăng khi thêm tính năng tương thích theo quy tắc đã định.

Ví dụ:

    major = 2
    minor = 4

Parser có thể chấp nhận major 2 và minor từ 0 đến 4. Nếu gặp major 3, parser cũ nên từ chối với lỗi unsupported version thay vì cố diễn giải theo layout cũ.

Minor version cao hơn chỉ có thể được chấp nhận nếu format định nghĩa rõ cách bỏ qua extension không bắt buộc. Nếu minor 5 thêm một flag thay đổi ý nghĩa của payload mà parser cũ không hiểu, việc tiếp tục đọc là không an toàn.

Không dùng so sánh version bằng chuỗi như "2.10" và "2.9"; so sánh các thành phần số hoặc một encoding version được định nghĩa.

## 7. Format version khác schema version

Ví dụ:

    formatVersion = 2.4
    schemaVersion = 7

Format 2.4 mô tả cách lưu byte, header và record. Schema 7 mô tả các field nghiệp vụ bên trong payload.

Khi mở file:

1. Xác minh format version.
2. Parse payload theo format.
3. Xác minh schema version.
4. Chọn schema reader hoặc migration phù hợp.
5. Chỉ publish dữ liệu sau khi migration hoàn tất và được kiểm tra.

Không chạy schema migration trước khi format parser xác nhận payload framing và length. Migration không thể sửa một file bị cắt hoặc có offset sai.

## 8. Header length và extension fields

Header length cho phép mở rộng header mà không phá vỡ vị trí payload. Parser cần:

- Từ chối header length nhỏ hơn kích thước tối thiểu.
- Từ chối header length lớn hơn giới hạn cấu hình.
- Xác minh file thực sự có đủ header bytes.
- Xác minh checksum trên đúng phạm vi byte đã định nghĩa.
- Parse field đã biết.
- Bỏ qua extension không bắt buộc theo quy tắc version.
- Từ chối extension có critical flag mà parser không hiểu.

Không dùng header length trực tiếp làm kích thước mảng trước khi kiểm tra giới hạn. Một giá trị unsigned 32-bit có thể lớn hơn nhiều so với bộ nhớ cho phép của ứng dụng.

Nếu format dùng TLV (type-length-value), mỗi TLV cũng cần kiểm tra length, giới hạn và phần còn lại của header trước khi đọc value.

## 9. Flags và reserved fields

Flags cho phép bật tính năng như compression, encryption hoặc checksum mode. Parser phải biết:

- Bit nào được định nghĩa.
- Bit nào là bắt buộc phải hiểu.
- Bit nào có thể bỏ qua.
- Các tổ hợp bit nào không hợp lệ.

Ví dụ, nếu bit 0 nghĩa là payload compressed và bit 1 nghĩa là payload encrypted, parser không được giải nén trước khi xác minh encryption mode hoặc ngược lại. Thứ tự transform phải được format quy định.

Reserved fields nên được ghi bằng 0 và parser hiện tại nên kiểm tra chúng theo policy. Nếu field reserved khác 0, có thể đó là format mới hoặc file hỏng. Không bỏ qua tùy tiện nếu việc bỏ qua có thể làm sai cách diễn giải payload.

## 10. Declared length và kích thước thực

Payload length là dữ liệu do file tự khai báo. Nó chưa đáng tin cho đến khi được so sánh với kích thước thực và giới hạn ứng dụng.

Với format chỉ có một header và một payload:

    expectedFileSize = headerLength + payloadLength

Kiểm tra:

- payloadLength không âm.
- payloadLength không vượt MAX_PAYLOAD_BYTES.
- headerLength nằm trong khoảng hợp lệ.
- phép cộng không bị tràn số.
- expectedFileSize khớp kích thước thực nếu format không cho phép trailer.

Nếu format có trailer hoặc padding, quy tắc phải chỉ rõ kích thước tối thiểu/tối đa và cách xác định trailer. Không chấp nhận trailing bytes ngẫu nhiên chỉ vì payload parse được.

## 11. Tránh integer overflow và unsigned conversion sai

Một lỗi nguy hiểm:

    long expected = headerLength + payloadLength;

Nếu phép cộng tràn, expected có thể thành số âm hoặc nhỏ hơn giá trị thực. Hãy dùng Math.addExact:

    long expected;
    try {
        expected = Math.addExact(headerLength, payloadLength);
    } catch (ArithmeticException e) {
        throw new IOException("Kích thước khai báo bị tràn", e);
    }

Với unsigned 32-bit trong Java int:

    long headerLength = Integer.toUnsignedLong(rawHeaderLength);

Không ép trực tiếp rawHeaderLength sang int rồi dùng làm array size. Java array length là int có dấu; giới hạn cấu hình phải nhỏ hơn giới hạn mảng và phù hợp heap.

Với unsigned 64-bit, Java long không biểu diễn toàn bộ miền giá trị. Nếu format dùng unsigned 64-bit, cần một cách parse và so sánh riêng; nếu không cần miền lớn hơn Long.MAX_VALUE, quy định payload length là signed non-negative 64-bit để đơn giản và rõ ràng.

## 12. Giới hạn kích thước là một phần của format contract

Không chỉ dựa vào kích thước file hiện tại. Một file có thể khai báo payload lớn hơn file thực, hoặc file lớn hợp lệ nhưng vượt ngân sách bộ nhớ của ứng dụng.

Đặt giới hạn cụ thể:

| Thành phần | Giới hạn ví dụ | Lý do |
| --- | ---: | --- |
| Header | 4 KiB | Tránh header phình bất thường |
| Payload | 256 MiB | Giới hạn cho format snapshot minh họa |
| Record | 8 MiB | Tránh một record chiếm bộ nhớ quá lớn |
| String | 1 MiB UTF-8 | Giới hạn decode |
| Record count | 10 triệu | Giới hạn CPU và cấu trúc |
| Collection entries | Theo domain | Tránh số lượng phần tử vô hạn |

Các con số chỉ là ví dụ. Chọn giới hạn theo workload, heap, dung lượng và yêu cầu nghiệp vụ. Ghi giới hạn vào cấu hình có version hoặc policy rõ ràng, không để mỗi parser tự đặt một ngưỡng khác nhau.

## 13. So sánh với Files.size và FileChannel.size

Files.size(path) lấy kích thước theo provider tại thời điểm gọi. FileChannel.size() lấy kích thước qua channel đã mở. Nếu file có thể bị thay đổi đồng thời, hai giá trị có thể khác nhau hoặc thay đổi sau lần kiểm tra.

Với file immutable đã publish, có thể:

1. Mở channel.
2. Đọc size từ channel.
3. Parse header từ cùng channel.
4. Kiểm tra expected size với size đã đọc.
5. Giữ file immutable trong suốt quá trình đọc.

Với file có writer, cần khóa hoặc cơ chế snapshot/version để reader không đọc file trong lúc nó bị truncate/replace. Chỉ kiểm tra size một lần không loại bỏ được race nếu file vẫn có thể thay đổi.

## 14. Phát hiện header và payload bị cắt

Phân biệt các trường hợp:

| Trường hợp | Dấu hiệu |
| --- | --- |
| File rỗng | Không có byte nào |
| Header truncated | Có ít hơn số byte header tối thiểu |
| Header extension truncated | Có base header nhưng thiếu phần headerLength khai báo |
| Payload truncated | File ngắn hơn headerLength + payloadLength |
| Unexpected trailing bytes | File dài hơn kích thước format cho phép |
| Record truncated | Record length vượt số byte còn lại trong payload |

Parser nên trả lỗi có vị trí và loại cụ thể. Không trả về một object rỗng hoặc giá trị mặc định khi file bị cắt, vì điều đó có thể khiến ứng dụng ghi đè dữ liệu hợp lệ bằng state không đầy đủ.

## 15. Record framing và length-prefix

Nếu payload gồm nhiều record, mỗi record cần framing để xác định ranh giới:

    recordLength
    recordType
    recordVersion
    recordChecksum
    recordPayload

Trước khi đọc payload:

1. Xác minh còn đủ byte cho record header.
2. Đọc recordLength và kiểm tra không âm.
3. Kiểm tra recordLength không vượt MAX_RECORD_BYTES.
4. Kiểm tra recordLength không vượt payload bytes còn lại.
5. Đọc hoặc stream đúng số byte.
6. Xác minh checksum.
7. Kiểm tra type/version.
8. Deserialize record payload.

Không dùng length-prefix trực tiếp làm kích thước byte[] trước khi xác minh. Với record lớn, xử lý theo luồng để giới hạn bộ nhớ.

## 16. Checksum header và payload

Checksum giúp phát hiện thay đổi ngoài ý muốn:

- Header checksum phát hiện magic/version/length/flags bị sửa.
- Payload checksum phát hiện nội dung bị thay đổi hoặc ghi dở.
- Record checksum giúp xác định vùng record hỏng.

Checksum cần có phạm vi byte chính xác. Ví dụ, header checksum tính trên toàn bộ header sau khi đặt field checksum thành 0. Payload checksum tính trên chính xác payloadLength byte bắt đầu sau header.

CRC32C nhanh và phù hợp phát hiện lỗi ngẫu nhiên. SHA-256 tạo fingerprint mạnh hơn nhưng tốn CPU hơn. Không checksum nào tự xác thực người tạo file; nếu cần chống sửa đổi có chủ đích, dùng MAC hoặc chữ ký số với key được quản lý riêng.

## 17. Không deserialize trước khi checksum đạt

Thứ tự an toàn:

    read header
    validate magic/version/length
    validate header checksum
    validate file size
    stream payload and validate payload checksum
    parse record boundaries
    deserialize

Nếu payload quá lớn để giữ trong RAM, có thể:

- Stream qua checksum trước, sau đó mở lại và deserialize theo luồng.
- Copy payload vào một file staging riêng rồi xác minh hash và parse trên staging.
- Dùng parser hỗ trợ stream với giới hạn rõ ràng.

Không đưa object nửa parse vào state đang hoạt động. Deserialize vào object tạm, kiểm tra invariant rồi mới publish.

## 18. Ví dụ Java: đọc đầy đủ header bằng FileChannel

FileChannel.read có thể đọc ít byte hơn yêu cầu. Cần lặp cho đến khi buffer đầy hoặc EOF:

    static void readFully(FileChannel channel, ByteBuffer buffer)
            throws IOException {
        int zeroReads = 0;
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer);
            if (count < 0) {
                throw new EOFException("File kết thúc giữa header");
            }
            if (count == 0) {
                if (++zeroReads > 16) {
                    throw new IOException("FileChannel không tiến triển khi đọc");
                }
                Thread.yield();
            } else {
                zeroReads = 0;
            }
        }
    }

Với regular file channel, read thường tiến triển; nếu dùng provider đặc biệt có thể cần chính sách timeout hoặc giới hạn retry phù hợp. Ví dụ dùng giới hạn 16 lần không tiến triển liên tiếp để tránh vòng lặp vô hạn; điều chỉnh theo provider nếu hợp đồng của nó cho phép trạng thái chờ lâu hơn.

## 19. Ví dụ Java: xác minh header và kích thước

Đoạn mã minh họa dưới đây giả định format header 32 byte ở mục 4.1, big-endian, header extension tối đa 4096 byte và payload length là signed non-negative 64-bit.

    static Header readAndValidateHeader(
            FileChannel channel) throws IOException {

        final int BASE_HEADER = 32;
        final long MAX_HEADER = 4096;
        final long MAX_PAYLOAD = 256L * 1024 * 1024;

        long actualFileSize = channel.size();
        if (actualFileSize < BASE_HEADER) {
            throw new EOFException("File ngắn hơn header tối thiểu");
        }

        byte[] baseBytes = new byte[BASE_HEADER];
        ByteBuffer base = ByteBuffer.wrap(baseBytes)
            .order(ByteOrder.BIG_ENDIAN);
        channel.position(0);
        readFully(channel, base);

        ByteBuffer fields = ByteBuffer.wrap(baseBytes)
            .order(ByteOrder.BIG_ENDIAN);

        for (byte expected : MAGIC) {
            if (fields.get() != expected) {
                throw new IOException("Sai magic");
            }
        }

        int major = Short.toUnsignedInt(fields.getShort());
        int minor = Short.toUnsignedInt(fields.getShort());
        long headerLength = Integer.toUnsignedLong(fields.getInt());
        int flags = fields.getInt();
        long payloadLength = fields.getLong();
        long payloadCrc = Integer.toUnsignedLong(fields.getInt());
        long headerCrc = Integer.toUnsignedLong(fields.getInt());

        if (major != SUPPORTED_MAJOR) {
            throw new IOException("Unsupported format major: " + major);
        }
        if (minor > SUPPORTED_MINOR && !supportsUnknownMinorExtensions()) {
            throw new IOException("Unsupported format minor: " + minor);
        }
        if (headerLength < BASE_HEADER || headerLength > MAX_HEADER) {
            throw new IOException("Header length ngoài giới hạn");
        }
        if (payloadLength < 0 || payloadLength > MAX_PAYLOAD) {
            throw new IOException("Payload length ngoài giới hạn");
        }
        validateFlags(flags);

        long expectedFileSize;
        try {
            expectedFileSize = Math.addExact(headerLength, payloadLength);
        } catch (ArithmeticException e) {
            throw new IOException("File length bị tràn số", e);
        }

        if (expectedFileSize != actualFileSize) {
            throw new IOException("Kích thước file không khớp header");
        }

        byte[] fullHeader = new byte[(int) headerLength];
        ByteBuffer all = ByteBuffer.wrap(fullHeader);
        channel.position(0);
        readFully(channel, all);
        ByteBuffer.wrap(fullHeader).order(ByteOrder.BIG_ENDIAN)
            .putInt(28, 0);
        verifyHeaderCrc(fullHeader, headerCrc);

        return new Header(
            major, minor, headerLength, flags,
            payloadLength, payloadCrc
        );
    }

Các hằng và helper SUPPORTED_MAJOR, SUPPORTED_MINOR, MAGIC, validateFlags, supportsUnknownMinorExtensions, verifyHeaderCrc và record Header là phần của implementation. Khai báo record Header dùng cú pháp Java 16 trở lên; với Java 8 hoặc Java 11, dùng một lớp immutable thông thường. Hàm phải chạy trên channel mở ở chế độ READ. Trong code production, kiểm tra header checksum trước khi tin các extension bytes; ví dụ này chỉ dùng các field base đã giới hạn để quyết định kích thước tối đa rồi mới đọc header đầy đủ.

Nếu file có thể bị writer thay đổi đồng thời, cần giữ immutable generation hoặc lock phù hợp trong toàn bộ quá trình đọc. Không coi một lần channel.size() là snapshot nếu writer vẫn có thể sửa cùng file.

## 20. Ví dụ Java: checksum payload theo luồng

Sau khi header được xác minh và file size khớp, tính CRC32C trên payload:

    static long crc32cPayload(
            FileChannel channel,
            long headerLength,
            long payloadLength) throws IOException {

        CRC32C crc = new CRC32C();
        ByteBuffer buffer = ByteBuffer.allocate(64 * 1024);
        channel.position(headerLength);

        long remaining = payloadLength;
        int zeroReads = 0;
        while (remaining > 0) {
            buffer.clear();
            buffer.limit((int) Math.min(buffer.capacity(), remaining));
            int count = channel.read(buffer);
            if (count < 0) {
                throw new EOFException("Payload bị cắt");
            }
            if (count == 0) {
                if (++zeroReads > 16) {
                    throw new IOException("FileChannel không tiến triển khi đọc payload");
                }
                Thread.yield();
                continue;
            }
            zeroReads = 0;
            crc.update(buffer.array(), 0, count);
            remaining -= count;
        }

        return crc.getValue();
    }

    long actualPayloadCrc = crc32cPayload(
        channel, header.headerLength(), header.payloadLength()
    );
    if (actualPayloadCrc != header.payloadCrc()) {
        throw new IOException("Payload checksum mismatch");
    }

CRC32C có từ Java 9. Với Java 8, dùng CRC32 hoặc thư viện checksum tương ứng theo format đã định nghĩa. Không đổi thuật toán checksum mà không tăng version hoặc có cơ chế nhận diện thuật toán.

## 21. Trailing bytes và padding

Nếu định dạng quy định file kết thúc ngay sau payload, kích thước thực phải bằng headerLength + payloadLength. Nếu cho phép trailer, header cần khai báo hoặc format phải định nghĩa chính xác trailer.

Không bỏ qua byte thừa chỉ vì parser đọc xong payload. Byte thừa có thể là:

- Một record khác chưa được parser hiểu.
- Footer hoặc signature bị bỏ qua.
- Dữ liệu ghi dở hoặc nối nhầm hai file.
- Dấu hiệu file bị sửa.

Nếu format hỗ trợ extension ở cuối, parser phải xác định loại và length của extension, áp dụng giới hạn, checksum và version policy. Không để parser cũ âm thầm bỏ qua dữ liệu có thể ảnh hưởng ngữ nghĩa.

## 22. Forward compatibility và unknown fields

Để hỗ trợ format mở rộng, có thể dùng TLV hoặc field ID:

    type
    length
    value

Parser cũ có thể bỏ qua field không critical sau khi xác minh length nằm trong vùng còn lại. Với field critical, parser phải từ chối nếu không hiểu.

Một cách mã hóa là dành một bit trong type làm critical flag:

- critical = 0: parser không biết có thể skip theo length.
- critical = 1: parser không biết phải reject.

Quy tắc này cần được định nghĩa ngay từ đầu. Không tự suy luận rằng field lạ là không quan trọng.

## 23. Migration phiên bản và bảo toàn file gốc

Khi gặp version cũ được hỗ trợ, quy trình migration nên:

1. Mở file nguồn ở chế độ đọc.
2. Xác minh magic, format version, length và checksum.
3. Deserialize bằng parser tương ứng version cũ.
4. Kiểm tra invariant của schema cũ.
5. Chuyển đổi sang model mới.
6. Serialize sang file tạm/generation mới.
7. Validate output bằng parser của version mới.
8. Publish qua cơ chế atomic replace hoặc manifest/pointer.
9. Giữ bản cũ theo retention/backup policy.

Không sửa header version của file cũ để giả vờ nó là format mới. Thay version mà không chuyển đổi layout và payload có thể khiến parser mới đọc sai byte.

Nếu version quá mới, từ chối ghi đè. Hãy giữ file, báo unsupported version và yêu cầu chương trình tương thích hoặc công cụ migration phù hợp.

## 24. Kiểm tra đường dẫn và giới hạn tài nguyên

Nếu header hoặc manifest chứa tên file:

- Chỉ chấp nhận relative path theo format.
- Chuẩn hóa và xác minh path nằm trong root được phép.
- Từ chối path traversal như ../.
- Xác định chính sách symbolic link.
- Giới hạn số file và tổng dung lượng.
- Không mở file theo path chưa được xác minh.

Với payload có compression, kiểm tra cả compressed length và uncompressed length. Một file nhỏ có thể giải nén thành dữ liệu rất lớn. Đặt giới hạn tỷ lệ nén, tổng byte sau giải nén, record count và thời gian xử lý.

Với chuỗi, xác minh byte length trước decode UTF-8 và giới hạn số ký tự sau decode. Không giả định số byte bằng số ký tự.

## 25. Kiểm tra file có thay đổi trong lúc đọc

Nếu writer có thể sửa file tại chỗ, parser có thể đọc header cũ và payload mới. Cách xử lý tốt nhất là đọc immutable generation hoặc dùng lock protocol chung.

Nếu không thể đảm bảo immutable:

- Mở một channel duy nhất.
- Lấy lock theo giao thức.
- Đọc size và header qua channel đó.
- Xác minh checksum và record boundaries.
- Kiểm tra lại version/identity trước khi publish dữ liệu vào state.
- Nhả khóa sau khi hoàn tất.

So sánh size và timestamp trước/sau có thể phát hiện một số thay đổi, nhưng không phải cơ chế đồng bộ đầy đủ. Timestamp có độ phân giải và semantics khác nhau giữa filesystem; file có thể thay đổi rồi quay về cùng kích thước.

## 26. Phân loại lỗi để recovery không phá hủy dữ liệu

Parser nên phân biệt các lỗi:

| Lỗi | Diễn giải | Hành động |
| --- | --- | --- |
| Wrong magic | Không đúng loại file hoặc header hỏng | Giữ file, kiểm tra nguồn/format |
| Unsupported major | Parser không hiểu layout | Không ghi đè; dùng reader tương thích |
| Unsupported critical flag | Tính năng bắt buộc chưa được hỗ trợ | Từ chối đọc |
| Header truncated | File ghi dở hoặc copy thiếu | Giữ bản gốc, tìm backup/log |
| Length out of bounds | File hỏng hoặc dữ liệu không đáng tin | Từ chối cấp phát/deserialize |
| Size mismatch | File bị cắt hoặc có byte thừa | Điều tra framing và trạng thái commit |
| Header checksum mismatch | Metadata header bị thay đổi | Không tin length/version |
| Payload checksum mismatch | Nội dung bị hỏng | Không publish payload |
| Record gap/duplicate | Thứ tự hoặc tính đầy đủ không đúng | Recovery theo log protocol |
| Schema unsupported | Format đọc được nhưng model chưa tương thích | Migration hoặc reader version phù hợp |

Không chuyển mọi lỗi thành “file corrupt” chung chung. Mã lỗi, offset và field liên quan giúp xác định lỗi do format, crash, storage hay incompatibility.

## 27. Kiểm thử dữ liệu sai định dạng

Tạo fixture hợp lệ, sau đó tạo bản copy bị biến đổi:

- Magic sai một byte.
- Major version không hỗ trợ.
- Minor version cao với unknown critical flag.
- Header length bằng 0, nhỏ hơn base header hoặc vượt giới hạn.
- Payload length âm.
- Payload length lớn hơn MAX_PAYLOAD.
- headerLength + payloadLength gây overflow.
- File ngắn hơn header.
- Header extension bị cắt.
- Payload bị truncate một byte.
- File có trailing bytes không được format cho phép.
- Header checksum sai.
- Payload checksum sai.
- Record length lớn hơn payload còn lại.
- Record count vượt giới hạn.
- UTF-8 không hợp lệ hoặc string length quá lớn.
- Compression bomb vượt uncompressed limit.

Mỗi test cần xác nhận:

1. Parser trả lỗi cụ thể.
2. Không cấp phát vượt giới hạn.
3. Không deserialize payload chưa được xác minh.
4. Không sửa hoặc truncate file nguồn.
5. Không publish state dở dang.
6. Log chẩn đoán có path/offset/field cần thiết nhưng không lộ dữ liệu nhạy cảm.

## 28. Kiểm thử tương thích phiên bản

Giữ bộ fixture cho từng version:

| Fixture | Parser cũ | Parser hiện tại | Parser mới |
| --- | --- | --- | --- |
| Format major cũ còn hỗ trợ | Theo policy | Đọc/migrate | Đọc/migrate |
| Format major hiện tại | Có thể từ chối | Đọc | Đọc |
| Format major tương lai | Từ chối | Từ chối | Đọc nếu hỗ trợ |
| Minor có optional field | Skip theo policy | Đọc | Đọc |
| Unknown critical field | Từ chối | Từ chối | Đọc nếu biết |
| Schema cũ | Migrate nếu hỗ trợ | Migrate | Migrate |
| Schema tương lai | Từ chối hoặc read-only rõ ràng | Từ chối hoặc read-only rõ ràng | Đọc nếu hỗ trợ |

Không dùng fixture được tạo bởi chính parser đang kiểm thử làm bằng chứng duy nhất. Có fixture độc lập hoặc golden file giúp phát hiện lỗi khi writer và reader cùng thay đổi theo một giả định sai.

## 29. Quan sát trong vận hành

Khi parser từ chối file, ghi log có cấu trúc:

- Store/file identity.
- Format major/minor.
- Header length và payload length nếu đã xác minh được.
- Actual file size.
- Offset lỗi.
- Error category.
- Parser version.
- Transaction/generation ID nếu có.

Không ghi toàn bộ payload hoặc thông tin bí mật vào log. Có thể ghi hash hoặc một phần header đã được lọc để hỗ trợ điều tra.

Metric hữu ích:

- Số file bị wrong magic.
- Số file unsupported version.
- Số length out-of-bounds.
- Số checksum mismatch.
- Số truncated header/payload.
- Số migration thành công/thất bại.
- Kích thước file/record lớn nhất đã xử lý.
- Thời gian parse và checksum.

Theo dõi xu hướng lỗi giúp phát hiện thiết bị lưu trữ hoặc quy trình deploy tạo ra file không tương thích.

## 30. Checklist trước khi chấp nhận một file

- [ ] Đúng store/file identity và đường dẫn nằm trong root cho phép.
- [ ] Đọc đủ magic bytes và khớp signature.
- [ ] Format major được hỗ trợ.
- [ ] Minor version và unknown extension tuân theo compatibility policy.
- [ ] Header length nằm trong giới hạn.
- [ ] Flags và reserved fields hợp lệ.
- [ ] Payload length không âm và không vượt giới hạn.
- [ ] Phép cộng kích thước dùng kiểm tra overflow.
- [ ] Kích thước thực khớp format.
- [ ] Header checksum hợp lệ.
- [ ] Payload checksum hợp lệ.
- [ ] Record length/count và framing hợp lệ.
- [ ] String, collection, compression và nesting nằm trong giới hạn.
- [ ] Schema version được hỗ trợ hoặc có migration.
- [ ] Deserialize vào object tạm và kiểm tra invariant.
- [ ] Chỉ publish state sau khi mọi validation hoàn tất.
- [ ] File gốc được giữ lại nếu phát hiện corruption hoặc version không hỗ trợ.

Kiểm tra dấu nhận diện, phiên bản và kích thước khai báo tạo ra một ranh giới rõ ràng giữa byte chưa đáng tin và dữ liệu có thể được diễn giải. Khi parser xác minh magic, version, length, giới hạn, checksum và framing trước deserialize, ứng dụng giảm nguy cơ đọc nhầm format, cấp phát quá mức hoặc công bố state không đầy đủ; đồng thời giữ được file gốc để recovery và điều tra khi validation thất bại.
