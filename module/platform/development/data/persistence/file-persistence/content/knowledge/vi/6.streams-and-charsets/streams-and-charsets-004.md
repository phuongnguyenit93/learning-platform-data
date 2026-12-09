# Xử lý đọc chưa đủ dữ liệu và dấu kết thúc luồng

## Mục tiêu của bài học

Khi đọc dữ liệu từ tệp trong Java, ứng dụng không được giả định rằng một lần gọi đọc sẽ trả về toàn bộ số byte hoặc ký tự mà nó mong muốn. Một lần đọc có thể chỉ trả về một phần dữ liệu. Khi không còn dữ liệu để đọc, API thường báo dấu kết thúc luồng (end of stream, EOF). Hai hiện tượng này cần được xử lý đúng để tránh mất bản ghi, phân tích dữ liệu dở dang hoặc nhầm một tệp bị cắt cụt thành một tệp hợp lệ.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, luồng đọc thường được dùng để nạp bản ghi, đọc nhật ký, khôi phục trạng thái hoặc kiểm tra dữ liệu đã lưu. Cách nhận biết EOF phải gắn với định dạng bản ghi và điểm commit của dữ liệu. EOF chỉ cho biết luồng không còn byte hoặc ký tự để đọc; nó không tự chứng minh bản ghi cuối cùng đã hoàn chỉnh.

Các ví dụ Java trong bài dùng Java 11 trở lên.

Bài học này tập trung vào:

- Ý nghĩa của giá trị trả về từ các API đọc trong Java.
- Vì sao đọc thiếu dữ liệu trong một lần gọi là điều bình thường.
- Cách đọc đủ một header, payload hoặc bản ghi có độ dài xác định.
- Cách phân biệt EOF hợp lệ với bản ghi bị cắt cụt.
- Cách đọc văn bản, dòng và UTF-8 qua ranh giới bộ đệm.
- Cách phục hồi nhật ký hoặc tệp khi tiến trình dừng giữa lúc ghi.
- Cách kiểm thử các tình huống đọc thiếu dữ liệu và EOF.

## 1. Luồng dữ liệu và EOF

**Stream** (luồng) biểu diễn một chuỗi dữ liệu được đọc hoặc ghi theo thứ tự. Với tệp, dữ liệu thường được đọc từ byte đầu đến byte cuối. Một luồng có thể cung cấp dữ liệu theo từng phần; ứng dụng đọc dần cho đến khi gặp EOF hoặc hoàn thành yêu cầu nghiệp vụ.

Trong Java, hai nhóm API thường gặp là:

| API | Đơn vị đọc | Dấu hiệu kết thúc |
|---|---|---|
| InputStream | Byte | Giá trị -1 |
| Reader | Ký tự | Giá trị -1 |
| ReadableByteChannel / FileChannel | Byte qua ByteBuffer | Giá trị -1 |
| BufferedReader.readLine() | Một dòng văn bản | null khi không còn dòng nào |

EOF không phải ký tự đặc biệt nằm trong mọi tệp. Đối với InputStream và Reader, EOF là giá trị trả về của phương thức đọc. Đối với tệp thông thường, nó xuất hiện khi vị trí đọc đã tới cuối dữ liệu hiện có.

Một tệp rỗng có thể trả EOF ngay ở lần đọc đầu tiên. Một tệp có dữ liệu trả các byte hoặc ký tự trước, rồi mới trả EOF. Không được dùng byte 0 hoặc ký tự NUL để thay thế cho EOF: cả hai đều có thể là dữ liệu hợp lệ trong một số định dạng.

### EOF ở cấp luồng và điểm kết thúc bản ghi

Cần phân biệt hai khái niệm:

- **EOF của luồng:** không còn dữ liệu để đọc từ nguồn hiện tại.
- **Ranh giới bản ghi:** vị trí mà định dạng dữ liệu quy định một bản ghi đã hoàn tất.

Nếu tệp chứa một JSON document, EOF có thể là điểm kết thúc tài liệu sau khi parser xác nhận cấu trúc hợp lệ. Nếu tệp chứa nhiều bản ghi nối tiếp, EOF chỉ hợp lệ khi xuất hiện đúng ranh giới giữa hai bản ghi. Nếu EOF xuất hiện giữa header hoặc payload, bản ghi đó chưa hoàn chỉnh.

## 2. Một lần đọc có thể trả về ít dữ liệu hơn yêu cầu

Giả sử ứng dụng cần đọc 100 byte. Nó gọi InputStream.read(buffer, 0, 100). Kết quả có thể là 12, 40 hoặc 100 byte. Giá trị trả về cho biết số byte thực tế đã đọc trong lần gọi đó.

Không được giả định rằng số byte trả về luôn bằng số byte yêu cầu. Luồng có thể chia dữ liệu thành nhiều phần do cách bộ đệm, hệ điều hành, thiết bị hoặc nguồn dữ liệu cung cấp.

Quy tắc cơ bản của InputStream khi độ dài yêu cầu lớn hơn 0:

- Trả về số byte đã đọc, từ 1 đến độ dài yêu cầu.
- Trả về -1 nếu đã tới EOF trước khi đọc được byte nào.
- Nếu độ dài yêu cầu bằng 0, phương thức trả về 0.

Reader có nguyên tắc tương tự nhưng đếm ký tự thay vì byte.

### Ví dụ đọc sai

~~~java
byte[] header = new byte[8];

int count = input.read(header);

if (count != 8) {
    throw new IOException("Không đọc đủ header");
}
~~~

Đoạn mã trên có thể báo lỗi dù nguồn vẫn còn dữ liệu. Nếu lần đọc chỉ trả về 3 byte, ứng dụng phải tiếp tục đọc 5 byte còn lại. Chỉ khi luồng thật sự kết thúc trước khi đủ 8 byte thì mới kết luận header bị thiếu.

### Đọc trong vòng lặp

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;

static void readFully(InputStream input, byte[] target)
        throws IOException {
    int offset = 0;

    while (offset < target.length) {
        int count = input.read(target, offset, target.length - offset);

        if (count == -1) {
            throw new EOFException("Nguồn kết thúc trước khi đủ dữ liệu");
        }

        offset += count;
    }
}
~~~

Vòng lặp tiếp tục từ vị trí đã đọc. Khi đủ byte, offset bằng độ dài mảng. Nếu EOF xuất hiện trước đó, phương thức ném EOFException để báo dữ liệu không đầy đủ.

Trong thực tế, có thể dùng DataInputStream.readFully hoặc InputStream.readNBytes tùy phiên bản Java và cách xử lý mong muốn. Dù dùng API nào, ứng dụng vẫn phải xác minh số byte nhận được có đúng với độ dài bản ghi hay không.

## 3. Các API đọc và cách hiểu giá trị trả về

### InputStream.read()

Phương thức đọc một byte và trả về một số nguyên từ 0 đến 255. Trả về -1 khi EOF. Dùng kiểu int để phân biệt đầy đủ 256 giá trị byte với -1.

~~~java
int value;

while ((value = input.read()) != -1) {
    int unsignedByte = value;
    // Xử lý unsignedByte.
}
~~~

Không ép về byte trước khi kiểm tra EOF. Nếu chuyển -1 sang byte, giá trị có thể trở thành -1 và bị nhầm với byte dữ liệu có bit cao nhất bằng 1.

### InputStream.read(byte[], off, len)

Phương thức này đọc tối đa len byte vào mảng từ vị trí off. Giá trị trả về là số byte đã đọc hoặc -1 nếu EOF xuất hiện trước khi có byte nào.

~~~java
byte[] buffer = new byte[4096];
int count;

while ((count = input.read(buffer, 0, buffer.length)) != -1) {
    process(buffer, 0, count);
}
~~~

Hàm process phải xử lý đúng count byte. Không được xử lý toàn bộ buffer.length nếu lần đọc chỉ cung cấp một phần dữ liệu vì phần còn lại có thể chứa giá trị cũ hoặc chưa được ghi.

### InputStream.readNBytes()

Từ Java 9, readNBytes có thể đọc tối đa số byte được yêu cầu và trả về mảng chứa dữ liệu thực nhận. Nếu EOF đến sớm, mảng trả về ngắn hơn.

~~~java
byte[] payload = input.readNBytes(expectedLength);

if (payload.length != expectedLength) {
    throw new EOFException("Payload bị cắt cụt");
}
~~~

Phương thức này thuận tiện khi cần một mảng có kích thước đúng bằng dữ liệu đã nhận. Với dữ liệu lớn hoặc kích thước do đầu vào không tin cậy kiểm soát, cần giới hạn expectedLength trước khi cấp phát bộ nhớ.

### DataInputStream.readFully()

DataInputStream cung cấp readFully để đọc đủ số byte được yêu cầu. Nếu EOF đến trước khi đủ, phương thức ném EOFException.

~~~java
import java.io.DataInputStream;
import java.io.EOFException;
import java.io.IOException;

static byte[] readPayload(DataInputStream input, int length)
        throws IOException {
    if (length < 0 || length > 4 * 1024 * 1024) {
        throw new IOException("Độ dài payload không hợp lệ");
    }

    byte[] payload = new byte[length];
    input.readFully(payload);
    return payload;
}
~~~

Giới hạn 4 MiB trong ví dụ là chính sách minh họa. Ứng dụng cần chọn giới hạn dựa trên kích thước bản ghi tối đa, ngân sách bộ nhớ và yêu cầu nghiệp vụ.

### Reader.read()

Reader trả về một giá trị char dưới dạng int, hoặc -1 khi EOF. Khi đọc một ký tự, vẫn cần dùng int cho đến khi đã kiểm tra dấu kết thúc.

~~~java
int character;

while ((character = reader.read()) != -1) {
    char value = (char) character;
    // Xử lý value.
}
~~~

### Reader.read(char[], off, len)

Giá trị trả về là số ký tự thực tế đọc được hoặc -1 khi EOF. Giống như đọc byte, phải xử lý đúng số ký tự thực nhận.

~~~java
char[] buffer = new char[2048];
int count;

while ((count = reader.read(buffer, 0, buffer.length)) != -1) {
    processCharacters(buffer, 0, count);
}
~~~

## 4. Phân biệt EOF sạch với dữ liệu bị cắt cụt

Đây là điểm quan trọng nhất khi đọc dữ liệu bền vững.

Giả sử một bản ghi nhị phân có cấu trúc:

~~~text
+------------------+-------------------+------------------+
| Length (4 bytes) | Payload (N bytes) | Checksum (4 byte)|
+------------------+-------------------+------------------+
~~~

Nếu EOF xuất hiện trước khi đọc được byte đầu tiên của một header mới, luồng đã kết thúc đúng tại ranh giới bản ghi. Nếu đã đọc một phần header rồi EOF xuất hiện, header bị cắt cụt. Nếu header hoàn chỉnh nhưng payload chưa đủ, bản ghi bị cắt cụt. Nếu payload đủ nhưng checksum chưa đủ, bản ghi cũng chưa hoàn chỉnh.

| Vị trí gặp EOF | Cách diễn giải |
|---|---|
| Trước byte đầu tiên của header mới | EOF sạch giữa hai bản ghi |
| Giữa header | Header bị cắt cụt |
| Sau header, giữa payload | Payload bị cắt cụt |
| Sau payload, giữa checksum | Phần kiểm tra toàn vẹn bị cắt cụt |
| Sau toàn bộ bản ghi hợp lệ | EOF sạch sau bản ghi hoàn chỉnh |

Không nên bắt mọi EOFException rồi trả về null. Cách làm đó có thể biến một bản ghi bị ghi dở thành trường hợp "không có dữ liệu", khiến ứng dụng bỏ qua lỗi và chấp nhận trạng thái không đầy đủ.

### Vì sao không dùng readInt() để nhận biết EOF sạch?

DataInputStream.readInt() đọc bốn byte. Nếu EOF xuất hiện trước khi có đủ bốn byte, nó ném EOFException. Ngoại lệ này không cho caller biết nó xảy ra trước byte đầu tiên hay sau khi đã đọc một phần header.

Muốn phân biệt hai tình huống, hãy đọc byte đầu tiên riêng:

1. Gọi read() để đọc byte đầu header.
2. Nếu kết quả là -1, trả về trạng thái không còn bản ghi.
3. Nếu có byte đầu, dùng readFully để đọc phần header còn lại.
4. Nếu phần còn lại không đủ, giữ lỗi EOFException để báo bản ghi bị cắt cụt.

## 5. Đọc bản ghi có header độ dài và checksum

Ví dụ sau dùng header 4 byte big-endian biểu diễn độ dài payload, tiếp theo là payload và checksum CRC32 4 byte. Giá trị null chỉ được trả về khi EOF xảy ra trước byte đầu tiên của header.

~~~java
import java.io.DataInputStream;
import java.io.IOException;
import java.util.zip.CRC32;

static final int MAX_RECORD_BYTES = 4 * 1024 * 1024;

static byte[] readFrame(DataInputStream input) throws IOException {
    int first = input.read();

    if (first == -1) {
        return null; // EOF sạch giữa hai bản ghi.
    }

    byte[] header = new byte[4];
    header[0] = (byte) first;

    // Nếu header còn thiếu, readFully ném EOFException.
    input.readFully(header, 1, 3);

    int length =
        ((header[0] & 0xff) << 24)
        | ((header[1] & 0xff) << 16)
        | ((header[2] & 0xff) << 8)
        | (header[3] & 0xff);

    if (length < 0 || length > MAX_RECORD_BYTES) {
        throw new IOException("Độ dài bản ghi không hợp lệ: " + length);
    }

    byte[] payload = new byte[length];
    input.readFully(payload);

    byte[] checksumBytes = new byte[4];
    input.readFully(checksumBytes);

    long expectedChecksum =
        ((long) (checksumBytes[0] & 0xff) << 24)
        | ((long) (checksumBytes[1] & 0xff) << 16)
        | ((long) (checksumBytes[2] & 0xff) << 8)
        | (long) (checksumBytes[3] & 0xff);

    CRC32 crc = new CRC32();
    crc.update(payload, 0, payload.length);

    if (crc.getValue() != expectedChecksum) {
        throw new IOException("Checksum của bản ghi không khớp");
    }

    return payload;
}
~~~

Caller có thể đọc lần lượt:

~~~java
byte[] frame;

while ((frame = readFrame(input)) != null) {
    processRecord(frame);
}
~~~

Ví dụ dùng CRC32 để phát hiện lỗi dữ liệu ngoài dự kiến; CRC không phải cơ chế xác thực chống sửa đổi có chủ đích. Nếu cần xác thực nguồn dữ liệu, hãy dùng MAC hoặc chữ ký số theo mô hình bảo mật của ứng dụng.

Định dạng thực tế cần quy định rõ byte order, phiên bản, giới hạn kích thước, checksum bao phủ những byte nào và cách xử lý bản ghi không hợp lệ. Không được lấy độ dài trực tiếp từ tệp rồi cấp phát mảng mà không kiểm tra giới hạn.

## 6. EOF và bản ghi văn bản theo dòng

Với dữ liệu dạng dòng, ký tự xuống dòng thường là dấu phân cách giữa các bản ghi. JSON Lines là một ví dụ: mỗi dòng chứa một JSON object.

~~~text
{"id":"u-001","active":true}
{"id":"u-002","active":false}
{"id":"u-003","active":true}
~~~

BufferedReader.readLine() trả về:

- Một String nếu đọc được một dòng.
- null nếu EOF xuất hiện và không còn ký tự nào để tạo thành dòng.

Một chi tiết quan trọng: nếu tệp kết thúc bằng nội dung nhưng không có ký tự xuống dòng cuối cùng, readLine() vẫn trả về dòng cuối đó. Ví dụ:

~~~text
{"id":"u-001"}
{"id":"u-002"}
~~~

Nếu byte cuối của tệp là dấu đóng ngoặc nhọn chứ không phải newline, readLine() vẫn trả về dòng thứ hai trước khi lần gọi tiếp theo trả null.

Điều này có nghĩa là "không có newline cuối tệp" không tự động đồng nghĩa với bản ghi bị cắt cụt. Với định dạng cho phép dòng cuối không có newline, ứng dụng có thể chấp nhận nếu parser xác nhận bản ghi hợp lệ. Nếu định dạng yêu cầu mỗi bản ghi phải kết thúc bằng newline, ứng dụng phải tự kiểm tra điều kiện đó thay vì dựa vào readLine().

### Đọc từng dòng và xác thực

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void readJsonLines(Path file) throws IOException {
    try (BufferedReader reader =
             Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
        String line;
        long lineNumber = 0;

        while ((line = reader.readLine()) != null) {
            lineNumber++;

            if (line.isBlank()) {
                continue; // Chỉ bỏ dòng trống nếu định dạng cho phép.
            }

            validateJsonRecord(line, lineNumber);
        }
    }
}
~~~

validateJsonRecord đại diện cho parser và bước kiểm tra schema của ứng dụng. Không nên bỏ qua mọi dòng lỗi rồi tiếp tục mà không có chính sách rõ ràng; làm vậy có thể che giấu dữ liệu bị hỏng ở giữa tệp.

### Giới hạn độ dài dòng

Một dòng rất dài có thể làm ứng dụng cấp phát quá nhiều bộ nhớ. Với dữ liệu không hoàn toàn đáng tin cậy, cần giới hạn độ dài bản ghi. BufferedReader.readLine() không cung cấp giới hạn độ dài trực tiếp; có thể tự đọc theo buffer và từ chối khi số ký tự vượt ngưỡng, hoặc dùng parser dạng streaming có hỗ trợ giới hạn.

## 7. Đọc UTF-8 qua ranh giới bộ đệm

Một ký tự Unicode có thể chiếm nhiều byte trong UTF-8. Ví dụ, một ký tự tiếng Việt có dấu thường được mã hóa thành nhiều byte. Một lần đọc byte có thể kết thúc ở giữa chuỗi byte của một ký tự.

Không nên tạo String mới từ từng mảng byte đọc được rồi ghép chuỗi nếu mỗi mảng có thể kết thúc giữa một ký tự UTF-8:

~~~java
// Không an toàn khi các chunk có thể cắt giữa một ký tự UTF-8.
String part = new String(bytes, StandardCharsets.UTF_8);
~~~

Nếu chunk kết thúc giữa một chuỗi byte, decoder của lần gọi đó có thể thay phần không hoàn chỉnh bằng ký tự thay thế. Khi chunk tiếp theo chứa byte còn lại, ứng dụng không còn đủ thông tin để ghép lại ký tự ban đầu.

### Dùng InputStreamReader

InputStreamReader duy trì trạng thái giải mã giữa các lần đọc, nên có thể xử lý ký tự UTF-8 trải qua ranh giới bộ đệm.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void readUtf8Text(Path file) throws IOException {
    try (BufferedReader reader = new BufferedReader(
            new InputStreamReader(
                Files.newInputStream(file),
                StandardCharsets.UTF_8))) {

        char[] buffer = new char[1024];
        int count;

        while ((count = reader.read(buffer)) != -1) {
            processCharacters(buffer, 0, count);
        }
    }
}
~~~

Nếu ứng dụng cần từ chối dữ liệu UTF-8 sai thay vì thay thế ký tự lỗi, hãy cấu hình CharsetDecoder với CodingErrorAction.REPORT.

~~~java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

var decoder = StandardCharsets.UTF_8.newDecoder()
    .onMalformedInput(CodingErrorAction.REPORT)
    .onUnmappableCharacter(CodingErrorAction.REPORT);

try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(input, decoder))) {
    // Đọc và xác thực nội dung.
}
~~~

Với decoder nghiêm ngặt, một chuỗi byte UTF-8 không hoàn chỉnh ở cuối luồng sẽ được báo lỗi khi decoder hoàn tất quá trình giải mã. Đây là cách phát hiện dữ liệu văn bản bị cắt cụt ở giữa một ký tự.

## 8. Charset và byte không đồng nghĩa với ký tự

Tệp được lưu dưới dạng byte. Reader chuyển byte thành ký tự theo charset đã chọn. Vì vậy, ứng dụng phải biết định dạng dùng UTF-8, UTF-16 hay một charset khác; không nên dựa vào charset mặc định của máy.

Một số điểm cần nhớ:

- Độ dài byte không bằng số ký tự.
- Một ký tự Unicode có thể gồm nhiều code unit trong Java String.
- Một code point UTF-8 có thể trải qua nhiều lần đọc byte.
- Ký tự xuống dòng có thể được biểu diễn bằng LF hoặc CRLF tùy định dạng.
- BOM có thể xuất hiện ở đầu một số văn bản; ứng dụng phải quy định có chấp nhận hay không.
- Khi dữ liệu không hợp lệ, cần quyết định từ chối, đưa vào vùng cách ly hay phục hồi theo chính sách.

Với bản ghi nhị phân, không chuyển byte sang String nếu không có định dạng văn bản. Với bản ghi văn bản, hãy dùng charset tường minh và parser phù hợp.

## 9. Không dùng available() để kiểm tra EOF hoặc kích thước tệp

InputStream.available() trả về ước lượng số byte có thể đọc mà không phải chờ. Nó không phải tổng số byte còn lại và không phải cách đáng tin cậy để kiểm tra EOF.

Ví dụ sai:

~~~java
while (input.available() > 0) {
    int value = input.read();
    process(value);
}
~~~

Đoạn mã có thể dừng sớm dù vẫn còn dữ liệu, đặc biệt với một số loại stream không cung cấp toàn bộ dữ liệu ngay lập tức.

Hãy đọc cho đến khi read() trả -1 hoặc dùng API đọc đủ theo độ dài đã biết.

Nếu đang đọc tệp thông thường và cần biết kích thước ban đầu, có thể dùng Files.size(path). Tuy nhiên, kích thước có thể thay đổi nếu một tiến trình khác đang ghi tệp. Kích thước tệp cũng không thay thế việc kiểm tra ranh giới bản ghi và checksum.

## 10. skip() cũng có thể bỏ qua ít byte hơn yêu cầu

InputStream.skip(n) cố gắng bỏ qua tối đa n byte, nhưng có thể bỏ qua ít hơn. Nếu định dạng yêu cầu bỏ qua chính xác một vùng byte, cần lặp cho đến khi đủ hoặc EOF.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;

static void skipFully(InputStream input, long bytesToSkip)
        throws IOException {
    if (bytesToSkip < 0) {
        throw new IllegalArgumentException("Số byte cần bỏ qua không được âm");
    }

    long remaining = bytesToSkip;

    while (remaining > 0) {
        long skipped = input.skip(remaining);

        if (skipped > 0) {
            remaining -= skipped;
            continue;
        }

        // Một số stream không skip được dù vẫn còn dữ liệu.
        if (input.read() == -1) {
            throw new EOFException("EOF khi đang bỏ qua dữ liệu");
        }

        remaining--;
    }
}
~~~

Nếu skip trả 0, ví dụ trên đọc bỏ một byte để bảo đảm vòng lặp có tiến triển. Cần dùng cách này khi bỏ qua dữ liệu tuần tự; nếu cần truy cập ngẫu nhiên trong tệp, FileChannel.position() có thể phù hợp hơn.

## 11. Đọc bằng FileChannel và ByteBuffer

FileChannel đọc byte vào ByteBuffer. Giá trị trả về là số byte đã đọc hoặc -1 khi EOF. Một lần đọc có thể không lấp đầy buffer.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void readChannelFully(FileChannel channel, ByteBuffer target)
        throws IOException {
    while (target.hasRemaining()) {
        int count = channel.read(target);

        if (count == -1) {
            throw new EOFException("Tệp kết thúc trước khi đủ dữ liệu");
        }

        if (count == 0) {
            throw new IOException("Đọc không tiến triển");
        }
    }
}
~~~

Với FileChannel thông thường đọc tệp cục bộ, thao tác là blocking. Nếu dùng channel không blocking, giá trị 0 có thể là trạng thái tạm thời; khi đó không nên lặp bận (busy loop), mà cần dùng Selector hoặc cơ chế chờ phù hợp.

Sau khi đọc, ByteBuffer ở chế độ write có position tại cuối dữ liệu vừa ghi. Muốn đọc các byte trong buffer, gọi flip() để chuyển sang chế độ đọc:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(1024);
readChannelFully(channel, buffer);

buffer.flip();

while (buffer.hasRemaining()) {
    byte value = buffer.get();
    // Xử lý byte.
}
~~~

Nếu định dạng yêu cầu đúng một số byte, hãy cấp buffer có kích thước phù hợp hoặc đọc từng trường theo độ dài đã xác định. Nếu EOF xuất hiện giữa một trường, báo bản ghi bị thiếu thay vì xử lý buffer chưa đầy như dữ liệu hoàn chỉnh.

### Ghi cũng có thể ghi chưa đủ trong một lần

FileChannel.write(ByteBuffer) có thể chỉ ghi một phần buffer. Khi ghi bản ghi hoặc tệp tạm, phải lặp cho đến khi buffer đã được tiêu thụ:

~~~java
import java.io.IOException;

while (buffer.hasRemaining()) {
    int written = channel.write(buffer);

    if (written == 0) {
        throw new IOException("Ghi không tiến triển");
    }
}
~~~

Với tệp quan trọng, sau khi ghi đủ nội dung có thể gọi force(true) theo yêu cầu durability. Ghi đủ buffer chỉ cho biết mọi byte đã được chuyển qua API ghi; nó không tự chứng minh dữ liệu đã bền vững trước mất điện.

## 12. Phục hồi khi bản ghi cuối bị cắt cụt

Với nhật ký chỉ nối thêm (append-only log), tiến trình có thể dừng khi đang ghi một bản ghi. Khi khởi động lại, ứng dụng cần xác định ranh giới cuối cùng đã xác thực.

Một bản ghi có thể chứa:

~~~text
[length][sequence][payload][checksum]
~~~

Trong quá trình quét:

1. Ghi nhớ offset bắt đầu của bản ghi.
2. Đọc header đủ byte.
3. Kiểm tra length nằm trong giới hạn.
4. Đọc đủ payload và checksum.
5. Xác thực sequence, định dạng và checksum.
6. Chỉ sau khi tất cả bước thành công mới cập nhật offset hợp lệ cuối cùng.

Nếu EOF xảy ra giữa header hoặc payload cuối, đó có thể là phần ghi dở ở đuôi tệp. Ứng dụng có thể giữ lại bản sao để điều tra và cắt bỏ phần đuôi không hoàn chỉnh theo chính sách recovery đã định nghĩa.

Nếu checksum sai hoặc một bản ghi ở giữa tệp không hợp lệ, không nên tự động xem đó là EOF sạch rồi cắt bỏ mọi dữ liệu phía sau. Đây có thể là hỏng dữ liệu, ghi đè sai hoặc lỗi phần cứng. Cần phân biệt lỗi ở đuôi chưa hoàn chỉnh với lỗi toàn vẹn ở một bản ghi đã có đủ byte.

### Minh họa offset hợp lệ

~~~text
| Record 1 hợp lệ | Record 2 hợp lệ | Record 3 bị cắt cụt |
0                 ^                  ^
                  lastValidOffset   EOF
~~~

Nếu định dạng và chính sách cho phép phục hồi bằng cách bỏ phần đuôi dở dang, lastValidOffset là vị trí bắt đầu vùng cần xử lý. Trước khi truncate, cần bảo đảm không có tiến trình khác đang ghi và phải giữ lại bản sao nếu yêu cầu kiểm toán hoặc điều tra sự cố.

### Không phải mọi EOF ở cuối đều có thể tự động bỏ qua

- Tệp JSON document bị cắt cụt thường không phải tài liệu hợp lệ.
- Dòng JSON Lines cuối không có newline có thể vẫn hợp lệ nếu parser xác nhận nội dung hoàn chỉnh.
- Bản ghi nhị phân có length và checksum phải đủ toàn bộ trường mới được công nhận.
- Tệp cấu hình có thể cần giữ bản trước nếu bản mới không parse được.
- Nhật ký append-only có thể cho phép loại bỏ phần đuôi chưa commit theo một quy tắc rõ ràng.

Chính định dạng dữ liệu quyết định EOF ở vị trí nào là hợp lệ.

## 13. Kết hợp EOF với ghi nguyên tử và điểm commit

Với tệp lưu toàn bộ trạng thái, một quy trình an toàn thường là:

1. Tạo nội dung mới hoàn chỉnh.
2. Ghi vào tệp tạm.
3. Kiểm tra số byte đã ghi.
4. Đồng bộ dữ liệu theo yêu cầu.
5. Công bố tệp mới bằng di chuyển nguyên tử nếu hệ thống tệp hỗ trợ.
6. Khi đọc, xác thực định dạng và nội dung trước khi đưa vào trạng thái ứng dụng.

Nếu tiến trình dừng trước khi công bố, tệp chính cũ vẫn là bản được ứng dụng xem là đang hoạt động theo thiết kế. Tệp tạm có thể còn sót và cần được xử lý lúc khởi động.

Với nhật ký append-only, một lần write có thể không ghi trọn bản ghi. Vì vậy, định dạng cần length, checksum hoặc dấu kết thúc bản ghi để ứng dụng phát hiện phần cuối không hoàn chỉnh. Nếu cần xác nhận commit, hãy quy định rõ thời điểm commit và mức đồng bộ dữ liệu tương ứng.

Atomic move, force và EOF giải quyết các vấn đề khác nhau:

| Cơ chế | Vai trò |
|---|---|
| Đọc đủ (read fully) | Bảo đảm ứng dụng đã nhận đủ byte cho trường hoặc bản ghi |
| EOF | Báo không còn dữ liệu trong luồng hiện tại |
| Length / delimiter | Xác định ranh giới bản ghi |
| Checksum | Phát hiện nội dung bị thiếu hoặc thay đổi ngoài dự kiến |
| Atomic move | Công bố một tệp mới như một thao tác nguyên tử khi nền tảng hỗ trợ |
| force(true) | Yêu cầu đồng bộ nội dung và metadata tệp theo khả năng của hệ thống |

Không cơ chế nào thay thế toàn bộ các cơ chế còn lại.

## 14. Quản lý tài nguyên và lỗi khi đọc

Luôn đóng stream, reader, channel sau khi sử dụng. Dùng try-with-resources để tránh rò rỉ file handle:

~~~java
try (var input = Files.newInputStream(path)) {
    // Đọc và xác thực dữ liệu.
}
~~~

Khi đọc dữ liệu bền vững, nên phân biệt các loại lỗi:

- NoSuchFileException: đường dẫn không tồn tại.
- AccessDeniedException: không có quyền truy cập.
- EOFException: không đủ byte cho một trường hoặc bản ghi đã yêu cầu.
- MalformedInputException: dữ liệu văn bản không hợp lệ theo charset.
- IOException: lỗi I/O khác.
- Lỗi parse hoặc validation: byte đọc đủ nhưng nội dung không đúng định dạng hoặc quy tắc nghiệp vụ.

Không nên bắt IOException chung rồi trả về dữ liệu rỗng. Cách đó làm mất thông tin về lỗi thực tế và có thể khiến ứng dụng ghi đè dữ liệu tốt bằng trạng thái mặc định.

Nếu đọc thất bại, hãy giữ lại thông tin về tệp, offset hoặc số bản ghi đang xử lý, loại lỗi và hành động recovery đã chọn. Tránh đưa dữ liệu nhạy cảm vào log.

## 15. Ma trận kiểm thử đọc thiếu dữ liệu và EOF

| Nhóm kiểm thử | Tình huống | Kết quả mong đợi |
|---|---|---|
| Tệp rỗng | Mở tệp có kích thước 0 | EOF ngay; ứng dụng xử lý theo quy tắc dữ liệu rỗng |
| Đọc từng phần | Stream chỉ trả vài byte mỗi lần | Vòng lặp đọc đủ vẫn nhận đúng dữ liệu |
| EOF sạch | EOF trước header mới | Kết thúc danh sách bản ghi bình thường |
| Header thiếu | Tệp kết thúc giữa header | Báo bản ghi bị cắt cụt |
| Payload thiếu | Header hợp lệ nhưng payload ngắn hơn length | Báo EOFException |
| Checksum thiếu | Payload đủ nhưng checksum thiếu | Không công nhận bản ghi hoàn chỉnh |
| Checksum sai | Đủ byte nhưng checksum không khớp | Báo lỗi toàn vẹn |
| Độ dài bất thường | Length âm hoặc vượt giới hạn | Từ chối trước khi cấp phát bộ nhớ |
| Dòng cuối không newline | Văn bản kết thúc sau nội dung dòng cuối | Xử lý theo chính sách định dạng và kết quả parse |
| UTF-8 chia chunk | Byte của ký tự bị chia giữa hai lần đọc | Decoder streaming tạo đúng ký tự |
| UTF-8 không hợp lệ | Byte cuối là chuỗi mã hóa không hoàn chỉnh | Decoder REPORT báo lỗi |
| FileChannel đọc thiếu | Một lần read không lấp đầy ByteBuffer | Vòng lặp tiếp tục cho đến đủ hoặc EOF |
| FileChannel ghi thiếu | Một lần write không tiêu thụ hết buffer | Vòng lặp ghi tiếp đến khi hết buffer |
| Recovery log | Phần đuôi có bản ghi chưa hoàn chỉnh | Giữ các bản ghi hợp lệ trước đó và xử lý phần đuôi theo chính sách |
| Lỗi giữa tệp | Bản ghi không hợp lệ trước EOF | Không tự động bỏ qua và coi phần sau là hợp lệ |

Nên tạo các tệp kiểm thử với kích thước chính xác: 0 byte, ngắn hơn header một byte, vừa đủ header, ngắn hơn payload một byte, thiếu checksum và đủ một bản ghi. Với UTF-8, tạo dữ liệu có ký tự nhiều byte rồi dùng stream giả lập trả từng byte hoặc từng nhóm byte nhỏ.

## 16. Trình tự xử lý một tệp bản ghi

Khi triển khai reader cho kho dữ liệu, có thể đi theo trình tự:

1. Mở tệp bằng API phù hợp và chỉ định charset nếu là văn bản.
2. Xác định định dạng: tài liệu đơn, dòng phân cách, bản ghi độ dài cố định hay length-prefixed.
3. Đọc đúng header hoặc dấu phân cách theo định dạng.
4. Kiểm tra độ dài trước khi cấp phát bộ nhớ.
5. Đọc đủ payload bằng vòng lặp hoặc API readFully.
6. Xác minh checksum, phiên bản và cấu trúc.
7. Xác thực quy tắc nghiệp vụ trước khi sử dụng dữ liệu.
8. Chỉ xem bản ghi là hoàn chỉnh khi toàn bộ cấu trúc đã được đọc và kiểm tra.
9. Khi EOF xuất hiện, xác định nó ở ranh giới bản ghi hay giữa một bản ghi.
10. Chuyển lỗi sang quy trình recovery phù hợp, không âm thầm thay dữ liệu lỗi bằng giá trị rỗng.

## Checklist thiết kế

Trước khi đưa reader vào sử dụng, hãy xác nhận:

- API đọc trả về -1 hay null để biểu diễn EOF?
- Một lần đọc có thể trả ít hơn số byte yêu cầu không?
- Ranh giới bản ghi được xác định bằng length, delimiter hay cấu trúc tự mô tả?
- EOF ở ranh giới nào được xem là hợp lệ?
- Làm sao phát hiện header, payload hoặc checksum bị thiếu?
- Độ dài tối đa được kiểm tra trước khi cấp phát bộ nhớ chưa?
- Charset được chỉ định rõ chưa?
- Decoder có cần từ chối byte UTF-8 sai không?
- Có giới hạn kích thước dòng và bản ghi không?
- Có dùng available() hoặc giả định skip() luôn đủ không?
- Tệp append-only có quy trình tìm offset hợp lệ cuối cùng không?
- Lỗi giữa tệp có được phân biệt với phần đuôi chưa hoàn chỉnh không?
- Có kiểm thử tệp rỗng, đọc từng phần và lỗi tại từng ranh giới không?
- Tài nguyên có được đóng bằng try-with-resources không?

## Kết luận

Đọc thiếu dữ liệu trong một lần gọi là hành vi bình thường của stream. Ứng dụng cần tiếp tục đọc cho đến khi nhận đủ trường dữ liệu hoặc gặp EOF. EOF chỉ là dấu hiệu nguồn hiện tại đã hết dữ liệu; vị trí xuất hiện của nó mới quyết định dữ liệu có hợp lệ hay đã bị cắt cụt.

Với lưu trữ dạng tệp, hãy thiết kế ranh giới bản ghi rõ ràng bằng độ dài, dấu phân cách hoặc cấu trúc tài liệu. Đọc đủ header và payload, giới hạn kích thước, xác thực checksum và dùng decoder có trạng thái cho văn bản UTF-8. Khi khôi phục, chỉ công nhận bản ghi đã hoàn chỉnh và phân biệt phần đuôi chưa ghi xong với lỗi toàn vẹn xuất hiện ở giữa dữ liệu.

Những quy tắc này giúp ứng dụng đọc đúng dữ liệu đã lưu, phát hiện bản ghi dở dang và khôi phục trạng thái có kiểm soát sau khi tiến trình gặp sự cố.

