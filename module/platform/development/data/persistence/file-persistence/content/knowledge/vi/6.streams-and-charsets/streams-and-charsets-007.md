# Phân biệt byte lỗi, ký tự lỗi và dữ liệu không đúng định dạng

Khi đọc một tệp dữ liệu, ứng dụng Java thường đi qua nhiều lớp: đọc byte từ hệ thống tệp, giải mã byte thành ký tự, phân tích ký tự theo định dạng và kiểm tra ý nghĩa của dữ liệu. Một tệp có thể đọc được ở lớp này nhưng hỏng ở lớp tiếp theo. Ví dụ, mọi byte đều được đọc thành công nhưng chuỗi byte không hợp lệ theo UTF-8; hoặc UTF-8 hợp lệ nhưng nội dung JSON sai cú pháp; hoặc JSON đúng cú pháp nhưng trường `pageSize` có giá trị âm.

Vì vậy, không nên gom mọi lỗi đọc dữ liệu thành một khái niệm “file bị lỗi”. Cần phân biệt **lỗi byte hoặc I/O**, **lỗi giải mã ký tự**, **lỗi ký tự theo quy tắc ứng dụng**, **lỗi cú pháp định dạng** và **lỗi ngữ nghĩa**. Phân biệt đúng giúp ứng dụng báo lỗi chính xác, tránh âm thầm làm biến đổi dữ liệu và chọn cách phục hồi phù hợp.

## 1. Luồng xử lý dữ liệu có nhiều lớp

Một tệp văn bản UTF-8 thường đi qua các bước sau:

```mermaid
flowchart TD
    A[Đọc byte từ tệp] --> B{Đọc I/O và framing hợp lệ?}
    B -- Không --> E[Lỗi I/O hoặc bản ghi thiếu]
    B -- Có --> C[Giải mã theo charset]
    C --> D{Byte sequence hợp lệ?}
    D -- Không --> F[Lỗi giải mã ký tự]
    D -- Có --> G[Chuỗi Unicode]
    G --> H{Ký tự đáp ứng chính sách ứng dụng?}
    H -- Không --> I[Lỗi nội dung ký tự]
    H -- Có --> J[Phân tích định dạng]
    J --> K{Cú pháp hợp lệ?}
    K -- Không --> L[Lỗi parser hoặc schema syntax]
    K -- Có --> M[Kiểm tra ngữ nghĩa và bất biến]
    M --> N{Dữ liệu hợp lệ?}
    N -- Không --> O[Lỗi validation]
    N -- Có --> P[Đưa dữ liệu vào ứng dụng]
```

Mỗi bước trả lời một câu hỏi khác nhau:

| Lớp | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| Byte và I/O | Có đọc đủ byte từ nguồn không? | `IOException`, `EOFException`, tệp bị cắt cụt |
| Charset decoding | Dãy byte có hợp lệ theo charset đã chọn không? | UTF-8 có continuation byte sai, chuỗi UTF-16 không hợp lệ |
| Quy tắc ký tự | Các ký tự đã giải mã có được nghiệp vụ cho phép không? | NUL trong tên, ký tự điều khiển bị cấm, surrogate đơn lẻ |
| Cú pháp định dạng | Chuỗi có đúng cấu trúc JSON, CSV, XML hoặc định dạng riêng không? | Thiếu dấu ngoặc, sai dấu phân tách, trường nhị phân thiếu |
| Ngữ nghĩa | Giá trị có đúng miền và bất biến nghiệp vụ không? | Số lượng âm, ID trùng, phiên bản không hỗ trợ |

Lỗi ở lớp sau không nhất thiết có nghĩa lớp trước bị lỗi. Một JSON sai cú pháp vẫn có thể là một tệp UTF-8 hoàn toàn hợp lệ. Ngược lại, một byte sequence UTF-8 hỏng có thể khiến parser chưa bao giờ nhận được chuỗi để phân tích.

## 2. Lớp byte: đọc được byte chưa có nghĩa dữ liệu đầy đủ

`InputStream` đọc dữ liệu dưới dạng byte. Nó không biết byte nào là chữ cái, dấu câu hay ký tự Unicode. Một lần đọc có thể trả về ít byte hơn số byte ứng dụng mong muốn; với stream, cần tiếp tục đọc cho đến khi đủ dữ liệu hoặc gặp EOF.

Ví dụ đọc đủ một cấu trúc có độ dài cố định:

```java
import java.io.DataInputStream;
import java.io.IOException;
import java.io.InputStream;

static byte[] readExactly(InputStream source, int length) throws IOException {
    if (length < 0) {
        throw new IllegalArgumentException("length must be non-negative");
    }

    byte[] result = new byte[length];
    DataInputStream input = new DataInputStream(source);
    input.readFully(result); // ném EOFException nếu không đủ byte
    return result;
}
```

Trong ví dụ này, `EOFException` có nghĩa nguồn kết thúc trước khi cung cấp đủ byte theo cấu trúc mong đợi. Nó không phải lỗi charset. Nếu dữ liệu là bản ghi có độ dài ở đầu, ứng dụng cần kiểm tra độ dài trước khi cấp phát bộ nhớ:

```java
import java.io.DataInputStream;
import java.io.IOException;

static byte[] readLengthPrefixed(DataInputStream input, int maxRecordBytes)
        throws IOException {
    if (maxRecordBytes < 0) {
        throw new IllegalArgumentException("maxRecordBytes must be non-negative");
    }

    int firstHeaderByte = input.read();
    if (firstHeaderByte == -1) {
        // Không có byte header nào: EOF đúng tại ranh giới bản ghi.
        return null;
    }

    byte[] remainingHeader = new byte[3];
    input.readFully(remainingHeader); // EOF ở đây nghĩa là header bị cắt cụt
    int length = (firstHeaderByte << 24)
        | ((remainingHeader[0] & 0xff) << 16)
        | ((remainingHeader[1] & 0xff) << 8)
        | (remainingHeader[2] & 0xff);

    if (length < 0 || length > maxRecordBytes) {
        throw new IOException("Invalid record length: " + length);
    }

    byte[] bytes = new byte[length];
    input.readFully(bytes); // EOF ở đây là bản ghi bị cắt cụt
    return bytes;
}
```

Trong giao thức thực tế, cần phân biệt EOF ở ranh giới bản ghi với EOF giữa một header hoặc payload. Ví dụ trên giả định header là số nguyên 4 byte theo thứ tự big-endian: EOF trước byte header đầu tiên có nghĩa là hết luồng bình thường; EOF sau byte đầu tiên nhưng trước khi đủ ba byte còn lại là header bị cắt cụt. EOF trong `readFully(bytes)` là payload không đầy đủ.

Các lỗi byte thường gặp gồm:

- Tệp bị cắt cụt do tiến trình dừng trong lúc ghi.
- Header khai báo độ dài lớn hơn payload thực tế.
- Bản ghi bị mất ranh giới hoặc sai thứ tự byte theo giao thức.
- Checksum không khớp do dữ liệu bị thay đổi hoặc hỏng.
- Lỗi thiết bị, quyền truy cập hoặc kết nối khi đọc stream.

Checksum nên được kiểm tra trên đúng dãy byte mà định dạng quy định, thường là trước khi giải mã. CRC có thể phát hiện lỗi ngẫu nhiên; nếu cần xác thực nguồn gốc hoặc chống sửa đổi có chủ ý, cần MAC hoặc chữ ký số phù hợp. Không dùng kết quả parse thành công để thay thế kiểm tra toàn vẹn byte.

## 3. Lớp charset: giải mã byte thành Unicode

**Charset** định nghĩa cách ánh xạ giữa dãy byte và ký tự. UTF-8, UTF-16 và ISO-8859-1 là các charset khác nhau. Cùng một dãy byte có thể cho kết quả khác nhau nếu giải mã bằng charset khác.

Ví dụ, byte `C3 A9` là cách mã hóa UTF-8 của ký tự `é`. Nếu diễn giải hai byte đó theo ISO-8859-1, kết quả là hai ký tự `Ã` và `©`. Đây là hiện tượng mojibake: byte sequence vẫn có thể hợp lệ theo charset được chọn, nhưng charset đó không phải charset người ghi đã dùng.

Một decoder không thể luôn phát hiện “chọn nhầm charset”. Nếu dãy byte hợp lệ theo charset được cấu hình, decoder có thể giải mã thành công dù kết quả không đúng ý nghĩa ban đầu. Vì thế, định dạng lưu trữ cần quy định charset rõ ràng; với dữ liệu văn bản mới, UTF-8 thường là lựa chọn tương thích tốt.

### Byte sequence sai định dạng

Với UTF-8, một ký tự có thể được mã hóa bằng một đến bốn byte. Các byte continuation, độ dài chuỗi và giá trị code point phải tuân theo quy tắc UTF-8. Ví dụ, một byte continuation đứng riêng hoặc một chuỗi nhiều byte bị thiếu ở cuối tệp là dữ liệu không hợp lệ.

Nếu decoder được cấu hình báo lỗi, Java có thể ném `MalformedInputException` khi gặp byte sequence không hợp lệ. `UnmappableCharacterException` biểu diễn trường hợp dữ liệu không thể ánh xạ trong charset tương ứng; trong thực tế, lỗi unmappable thường được quan tâm ở chiều mã hóa ký tự thành byte, chẳng hạn ghi ký tự ngoài bảng mã US-ASCII.

### Cấu hình decoder nghiêm ngặt

Khi dữ liệu là bản ghi quan trọng, nên cấu hình decoder để báo lỗi thay vì âm thầm thay thế hoặc bỏ byte:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static String readUtf8Strict(Path path) throws IOException {
    var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

    try (Reader reader = new BufferedReader(
            new InputStreamReader(Files.newInputStream(path), decoder))) {
        StringBuilder text = new StringBuilder();
        char[] buffer = new char[8192];
        int count;
        while ((count = reader.read(buffer)) != -1) {
            text.append(buffer, 0, count);
        }
        return text.toString();
    }
}
```

`CodingErrorAction.REPORT` yêu cầu decoder báo lỗi khi gặp input malformed hoặc không thể ánh xạ. `InputStreamReader` kết nối byte stream với decoder; `BufferedReader` giúp đọc ký tự hiệu quả. `try-with-resources` bảo đảm reader và stream nền được đóng khi đọc xong hoặc khi có lỗi.

Đối với tệp lớn, nên xử lý theo luồng hoặc theo từng bản ghi thay vì dùng `Files.readAllBytes` rồi tạo thêm một bản `String` lớn. Dù đọc toàn bộ hay streaming, nguyên tắc vẫn là chọn charset tường minh và quy định cách xử lý byte sai.

### `REPORT`, `REPLACE` và `IGNORE`

`CodingErrorAction` có ba lựa chọn:

| Chính sách | Hành vi | Rủi ro hoặc cách dùng |
|---|---|---|
| `REPORT` | Ném lỗi khi gặp dữ liệu không hợp lệ | Phù hợp với dữ liệu lưu trữ, định dạng trao đổi và dữ liệu cần toàn vẹn |
| `REPLACE` | Thay dữ liệu lỗi bằng ký tự thay thế, thường là `U+FFFD` khi giải mã | Có thể dùng để hiển thị nội dung không quan trọng, nhưng kết quả đã mất thông tin |
| `IGNORE` | Bỏ qua dữ liệu lỗi | Dễ làm thay đổi nội dung mà không để lại dấu vết; hiếm khi phù hợp với dữ liệu nghiệp vụ |

Ví dụ cấu hình thay thế:

```java
var displayDecoder = StandardCharsets.UTF_8.newDecoder()
    .onMalformedInput(CodingErrorAction.REPLACE)
    .onUnmappableCharacter(CodingErrorAction.REPLACE);
```

Chính sách thay thế có thể hữu ích cho log hoặc giao diện cần hiển thị càng nhiều nội dung càng tốt. Nhưng không nên đọc dữ liệu nghiệp vụ bằng `REPLACE`, sau đó ghi lại chuỗi đã thay thế như thể đó là dữ liệu gốc. Byte sai đã bị biến thành ký tự khác; nếu lưu lại, ứng dụng có thể phá hủy bằng chứng về dữ liệu hỏng và không thể khôi phục nội dung ban đầu.

Tương tự, constructor `new String(bytes, charset)` có thể thay chuỗi byte lỗi bằng ký tự thay thế. Khi cần phát hiện lỗi, hãy dùng `CharsetDecoder` với `REPORT` thay vì dựa vào constructor này.

## 4. Lỗi ký tự sau khi giải mã

Nếu decoder hoàn tất thành công, ứng dụng đã có một chuỗi Java. Nhưng điều đó chưa chứng minh mọi ký tự đều phù hợp với nghiệp vụ.

Một `String` trong Java lưu các đơn vị mã UTF-16. Nó có thể chứa cặp surrogate hợp lệ đại diện cho code point ngoài BMP, nhưng cũng có thể chứa surrogate đơn lẻ nếu được tạo từ dữ liệu trong bộ nhớ hoặc từ các thao tác chuỗi. Một số charset decoder sẽ báo dữ liệu UTF-16 malformed khi gặp surrogate không hợp lệ; tuy nhiên, chuỗi có thể được tạo từ nguồn khác và vẫn cần được kiểm tra.

Ứng dụng cũng có thể cấm một số ký tự điều khiển, NUL, ký tự phân cách hoặc ký tự không được phép trong tên tệp. Đây là quy tắc nội dung của ứng dụng, không phải lúc nào cũng là lỗi charset.

Ví dụ kiểm tra cặp surrogate và ký tự điều khiển:

```java
static void validateTextCharacters(String value) {
    for (int i = 0; i < value.length();) {
        char current = value.charAt(i);

        if (Character.isHighSurrogate(current)) {
            if (i + 1 >= value.length()
                    || !Character.isLowSurrogate(value.charAt(i + 1))) {
                throw new IllegalArgumentException("Unpaired high surrogate");
            }
            int codePoint = Character.toCodePoint(current, value.charAt(i + 1));
            if (Character.isISOControl(codePoint)) {
                throw new IllegalArgumentException("Control character is not allowed");
            }
            i += 2;
        } else if (Character.isLowSurrogate(current)) {
            throw new IllegalArgumentException("Unpaired low surrogate");
        } else {
            if (Character.isISOControl(current)
                    && current != '\n' && current != '\r' && current != '\t') {
                throw new IllegalArgumentException("Control character is not allowed");
            }
            i++;
        }
    }
}
```

Ví dụ này là chính sách minh họa. Một ứng dụng có thể cho phép tab hoặc xuống dòng trong trường mô tả nhưng cấm chúng trong ID, tên tệp hoặc trường một dòng. Không nên cấm mọi ký tự ngoài ASCII; dữ liệu tiếng Việt và nhiều ngôn ngữ cần các code point Unicode hợp lệ.

### Chuẩn hóa Unicode là một vấn đề khác

Hai chuỗi có thể hiển thị giống nhau nhưng có biểu diễn code point khác nhau. Ví dụ, chữ có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc một chữ cái kết hợp với combining mark. Nếu dùng chuỗi làm khóa so sánh, tên tệp hoặc định danh, cần xác định có chuẩn hóa Unicode hay không, thường cân nhắc NFC cho dữ liệu văn bản.

Chuẩn hóa không sửa byte lỗi và không thay thế bước giải mã. Nó là một quy tắc chuẩn hóa chuỗi sau khi đã giải mã thành công. Chỉ áp dụng ở những trường có quy tắc nghiệp vụ cho phép; không tự ý chuẩn hóa nội dung nhị phân hoặc trường mà biểu diễn nguyên gốc có ý nghĩa.

## 5. Lỗi cú pháp định dạng: chuỗi hợp lệ nhưng cấu trúc sai

Sau khi giải mã, ứng dụng có thể phân tích văn bản theo JSON, CSV, XML, properties hoặc định dạng riêng. Lúc này, parser kiểm tra cấu trúc của dữ liệu.

Ví dụ, nội dung sau là chuỗi ASCII/UTF-8 hợp lệ nhưng không phải JSON đúng cú pháp:

```json
{
  "theme": "dark",
  "pageSize":
}
```

Decoder không có lý do để báo lỗi vì tất cả byte đều hợp lệ. Parser JSON mới là thành phần phát hiện giá trị `pageSize` bị thiếu.

Các ví dụ lỗi cú pháp khác:

- CSV có dấu ngoặc kép mở nhưng không đóng.
- XML có thẻ mở và đóng không khớp.
- Tệp properties có escape sequence không hợp lệ theo quy tắc mà ứng dụng áp dụng.
- Định dạng nhị phân khai báo một trường dài 100 byte nhưng phần còn lại của bản ghi chỉ có 20 byte.
- Header có magic number hoặc version không đúng định dạng dự kiến.

Định dạng cần quy định rõ encoding, dấu phân cách, cách escape, độ dài trường, thứ tự byte, phiên bản và cách xử lý trường mở rộng. Parser nên giới hạn độ dài đầu vào, độ sâu lồng nhau và số lượng phần tử để tránh tiêu thụ tài nguyên quá mức từ dữ liệu không tin cậy.

## 6. Lỗi ngữ nghĩa: cú pháp đúng nhưng dữ liệu không hợp lệ

Parser có thể dựng thành công một đối tượng nhưng giá trị vẫn vi phạm quy tắc nghiệp vụ.

Ví dụ JSON:

```json
{
  "userId": "u-42",
  "theme": "dark",
  "pageSize": -5
}
```

Đây là JSON hợp lệ. Nhưng nếu `pageSize` phải nằm trong khoảng từ 1 đến 200, dữ liệu không hợp lệ ở lớp ngữ nghĩa.

Các kiểm tra thường gặp:

- Trường bắt buộc không được thiếu hoặc rỗng.
- Số nằm trong miền cho phép, không tràn khi chuyển kiểu.
- Enum hoặc trạng thái thuộc tập giá trị đã biết.
- ID không trùng và tham chiếu tới đối tượng tồn tại.
- Timestamp, phiên bản và thứ tự sự kiện tuân theo quy tắc.
- Các trường liên quan thỏa bất biến nghiệp vụ.

Không nên dùng việc parser thành công làm bằng chứng rằng dữ liệu an toàn để đưa vào hệ thống. Hãy phân biệt lỗi parse và lỗi validation để có thể báo vị trí cú pháp hoặc trường vi phạm một cách hữu ích.

## 7. Charset sai khác với byte bị hỏng

Đây là một phân biệt dễ bỏ qua. Giả sử tệp được ghi bằng UTF-8 nhưng ứng dụng đọc bằng ISO-8859-1. Dãy byte có thể hoàn toàn hợp lệ theo ISO-8859-1, vì vậy decoder không báo lỗi. Kết quả chỉ là chuỗi sai nghĩa.

Ngược lại, nếu ứng dụng chọn UTF-8 nhưng tệp chứa byte sequence không hợp lệ, decoder strict sẽ báo lỗi. Hai tình huống cần cách xử lý khác nhau:

| Tình huống | Decoder có thể phát hiện? | Cách xử lý |
|---|---|---|
| Byte sequence không hợp lệ theo charset đã chọn | Có, nếu dùng `REPORT` | Đánh dấu dữ liệu malformed, giữ byte gốc và xử lý theo chính sách lỗi |
| Chọn nhầm charset nhưng byte vẫn hợp lệ | Không nhất thiết | Sửa hợp đồng encoding, cấu hình hoặc metadata; xác minh nguồn dữ liệu |
| Tệp bị cắt cụt ở giữa bản ghi ASCII | Decoder có thể vẫn thành công | Parser/framing phát hiện thiếu trường hoặc thiếu kết thúc bản ghi |
| Tệp bị cắt giữa một chuỗi UTF-8 nhiều byte | Strict decoder thường báo malformed ở cuối input | Xác định tệp có thể đang ghi dở hoặc bị cắt cụt |
| UTF-8 hợp lệ nhưng JSON sai cú pháp | Không | Parser JSON báo lỗi cú pháp |
| JSON hợp lệ nhưng giá trị ngoài miền | Không | Validation nghiệp vụ từ chối |

Nếu định dạng hỗ trợ BOM, cần quy định cách xử lý. UTF-8 BOM được giải mã thành `U+FEFF`; decoder UTF-8 không tự động quyết định chính sách loại bỏ BOM cho ứng dụng. Parser có thể chấp nhận hoặc từ chối BOM theo hợp đồng định dạng.

## 8. Phân loại lỗi trong ứng dụng Java

Không nên bắt mọi ngoại lệ rồi trả về một thông báo chung như “không đọc được file”. Hãy giữ thông tin về lớp lỗi:

| Lỗi | Nhóm | Hướng phản hồi |
|---|---|---|
| `NoSuchFileException` | Đường dẫn/tệp | Kiểm tra file có bắt buộc phải tồn tại không |
| `AccessDeniedException` | Quyền I/O | Kiểm tra tài khoản dịch vụ, ACL và mount read-only |
| `EOFException` | Framing/byte thiếu | Xác định EOF hợp lệ hay bản ghi bị cắt cụt |
| `MalformedInputException` | Charset decoding | Giữ byte gốc, từ chối giải mã hoặc đưa vào quarantine |
| `UnmappableCharacterException` | Charset mapping, thường ở chiều encode | Chọn charset phù hợp hoặc từ chối mất dữ liệu |
| Lỗi parser | Cú pháp định dạng | Ghi loại định dạng, vị trí và bản ghi bị lỗi |
| Lỗi validation | Ngữ nghĩa | Báo trường và quy tắc bị vi phạm |
| Checksum mismatch | Toàn vẹn byte | Không dùng bản ghi; phục hồi từ bản sao hoặc nguồn đáng tin cậy |

Khi ghi log, nên có đường dẫn hoặc ID bản ghi, offset byte nếu có, charset, version định dạng và loại lỗi. Tránh ghi toàn bộ nội dung nếu tệp chứa dữ liệu cá nhân, bí mật hoặc thông tin xác thực.

## 9. Chiến lược phục hồi dữ liệu lỗi

Phản ứng phù hợp phụ thuộc vai trò của dữ liệu:

**Tệp cấu hình bắt buộc.** Nếu byte hoặc cú pháp sai, thường nên dừng khởi động với thông báo rõ ràng hoặc dùng bản cấu hình dự phòng đã được xác minh. Không nên âm thầm thay ký tự lỗi rồi ghi đè cấu hình gốc.

**Bản ghi nghiệp vụ.** Từ chối bản ghi hỏng, giữ lại byte gốc để điều tra và đánh dấu bản ghi cần phục hồi. Nếu định dạng hỗ trợ nhiều bản ghi độc lập, có thể tiếp tục sau bản ghi lỗi theo quy tắc framing đã định nghĩa; không tự tìm điểm tiếp theo bằng cách đoán.

**Log hoặc dữ liệu hiển thị.** Có thể chọn `REPLACE` để vẫn hiển thị được phần văn bản đọc được, nhưng phải đánh dấu kết quả là đã thay thế và không dùng chuỗi đó làm dữ liệu chuẩn để ghi lại.

**Snapshot hoặc dữ liệu quan trọng.** Kiểm tra checksum, version và bất biến trước khi công bố. Nếu một tệp không hợp lệ, giữ phiên bản cũ hoặc phục hồi từ snapshot/backup đã xác minh.

Một quy trình an toàn thường là: đọc byte, xác minh độ dài/checksum, giải mã strict, parse, validate, rồi mới công bố dữ liệu vào trạng thái đang hoạt động. Với file persistence, có thể ghi dữ liệu đã xử lý vào vùng tạm và chỉ thay thế bản hiện hành sau khi tất cả kiểm tra thành công.

## 10. Kiểm thử từng lớp lỗi

Kiểm thử nên tạo đầu vào riêng cho từng lớp để xác nhận ứng dụng phát hiện đúng nguyên nhân:

| Đầu vào kiểm thử | Kết quả mong đợi |
|---|---|
| Tệp UTF-8 hợp lệ với tiếng Việt | Giải mã thành công, giữ đúng dấu |
| Byte UTF-8 continuation đứng riêng | Strict decoder báo `MalformedInputException` |
| Byte UTF-8 nhiều byte bị cắt ở cuối | Strict decoder báo lỗi malformed khi kết thúc input |
| Cùng byte được giải mã bằng charset khác | Có thể không ném lỗi; kiểm thử xác nhận hợp đồng charset |
| Tệp kết thúc giữa header/payload có độ dài | Framing báo EOF hoặc bản ghi thiếu |
| JSON thiếu giá trị hoặc dấu ngoặc | Parser báo lỗi cú pháp |
| JSON đúng cú pháp nhưng số ngoài miền | Validation báo lỗi trường |
| Byte dữ liệu thay đổi làm checksum sai | Integrity check từ chối bản ghi |
| Chuỗi chứa NUL hoặc control char bị cấm | Validator ký tự từ chối |
| Chuỗi có biểu diễn Unicode khác dạng chuẩn | Quy tắc normalization xử lý nhất quán |

Một kiểm thử quan trọng là xác nhận dữ liệu malformed không bị âm thầm biến thành `U+FFFD` hoặc bị bỏ byte khi ứng dụng đang chạy ở chế độ strict. Cũng cần kiểm tra rằng tệp gốc không bị ghi đè khi quá trình đọc hoặc xác thực thất bại.

## 11. Checklist khi đọc dữ liệu từ tệp

- Định dạng có quy định charset cụ thể, chẳng hạn UTF-8, không?
- Đang đọc dữ liệu theo byte hay theo ký tự? Ranh giới bản ghi được xác định thế nào?
- Có kiểm tra độ dài, EOF và checksum trước khi giải mã không?
- Decoder có dùng `CodingErrorAction.REPORT` cho dữ liệu cần toàn vẹn không?
- Có phân biệt lỗi byte, lỗi charset, lỗi cú pháp và lỗi validation không?
- Chính sách với BOM, control character, surrogate và Unicode normalization đã rõ chưa?
- Có giới hạn kích thước bản ghi, độ sâu parse và số phần tử không?
- Dữ liệu lỗi có được giữ nguyên để điều tra hoặc phục hồi không?
- Ứng dụng có tránh ghi đè bản hợp lệ bằng nội dung đã thay thế hoặc parse dở không?
- Log có đủ thông tin chẩn đoán mà không làm lộ nội dung nhạy cảm không?

## Kết luận

Byte được đọc thành công chưa chắc tạo thành văn bản hợp lệ; văn bản giải mã thành công chưa chắc đúng cú pháp; cú pháp đúng chưa chắc thỏa quy tắc nghiệp vụ. Hãy xử lý theo từng lớp: xác minh byte và framing, giải mã bằng charset tường minh với chính sách lỗi phù hợp, kiểm tra ký tự, parse định dạng rồi validate ngữ nghĩa. Với dữ liệu lưu trữ quan trọng, strict decoding và kiểm tra toàn vẹn giúp phát hiện lỗi sớm, giữ lại dữ liệu gốc và ngăn ứng dụng âm thầm biến đổi nội dung hỏng thành dữ liệu có vẻ hợp lệ.
