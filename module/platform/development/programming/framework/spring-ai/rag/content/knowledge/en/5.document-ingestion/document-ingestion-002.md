# Đọc văn bản và quản lý charset, Unicode cùng dấu tiếng Việt

Trong pipeline Retrieval-Augmented Generation (RAG), chất lượng truy xuất bắt đầu từ bước đọc dữ liệu. Nếu byte của tệp được giải mã bằng sai charset, nội dung tiếng Việt có thể biến thành chuỗi ký tự lỗi như `Tiáº¿ng Viá»‡t`. Nếu văn bản bị mất dấu, xuất hiện ký tự thay thế hoặc bị chuẩn hóa không nhất quán, embedding và kết quả tìm kiếm cũng bị ảnh hưởng.

Ứng dụng cần xác định encoding của nguồn, giải mã byte thành chuỗi Unicode đúng cách, xử lý BOM và chuẩn hóa văn bản có kiểm soát trước khi tạo `Document`, chia chunk và embedding. Các bước này cần giữ đủ thông tin để kiểm tra và dẫn nguồn trở lại nội dung gốc.

Bài học thuộc chương **Thu thập tài liệu** của module **SPRING_AI_RAG**. Module hướng dẫn xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, kết hợp nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. Nội dung chú trọng đánh giá chất lượng câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

Sau bài học, người học có thể:

- Phân biệt byte, charset, Unicode code point và chuỗi Java.
- Chọn charset đúng cho nguồn văn bản và giải mã dữ liệu an toàn.
- Nhận biết BOM, lỗi mojibake và các dạng Unicode tiếng Việt được mã hóa khác nhau.
- Chuẩn hóa Unicode và xuống dòng mà vẫn giữ khả năng truy vết nguồn.
- Xử lý văn bản từ tệp, HTTP, CSV, JSON và tài liệu nhị phân trước khi đưa vào Spring AI.
- Xây dựng bước kiểm tra chất lượng văn bản trước khi chia chunk và tạo embedding.

## 1. Từ byte đến văn bản mà RAG có thể sử dụng

Máy tính lưu dữ liệu tệp dưới dạng byte. Để biến các byte thành ký tự, chương trình phải biết quy tắc mã hóa của chúng. Quy tắc đó được gọi là **charset** hoặc character encoding. Kết quả giải mã thường được ứng dụng biểu diễn thành chuỗi Unicode.

Một pipeline đọc văn bản có thể mô tả như sau:

```text
Tệp hoặc response bytes
    -> Xác định charset theo định dạng và metadata nguồn
    -> Decode bytes thành Unicode text
    -> Xử lý BOM, newline và Unicode normalization
    -> Kiểm tra chất lượng và cấu trúc
    -> Tạo Document
    -> Chunking -> Embedding -> Vector store
```

Các khái niệm cần phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Byte | Đơn vị dữ liệu được lưu hoặc truyền | `E1 BA BF` |
| Charset / encoding | Quy tắc ánh xạ byte thành ký tự | UTF-8, UTF-16LE, Windows-1258 |
| Unicode | Hệ thống mã hóa ký tự dùng chung nhiều ngôn ngữ | Ký tự `ế` có code point U+1EBF ở dạng dựng sẵn |
| Code point | Giá trị số xác định một ký tự Unicode | `U+1EBF` |
| Java `String` | Chuỗi UTF-16 code unit trong JVM | `String text = "Tiếng Việt";` |

Charset là quy tắc giải mã byte. Unicode xác định ký tự sau khi giải mã. Vì vậy, `UTF-8` và `Unicode` không phải hai lựa chọn đối lập: UTF-8 là một cách mã hóa các ký tự Unicode thành byte.

Nếu byte UTF-8 bị giải mã như Windows-1252 hoặc ISO-8859-1, chương trình có thể tạo ra mojibake. Nếu byte không hợp lệ với charset đã chọn, một số API có thể thay byte lỗi bằng ký tự `�` (U+FFFD). Khi ký tự đã bị thay thế, thông tin gốc có thể không còn khôi phục được từ chuỗi kết quả.

## 2. UTF-8 và tiếng Việt

UTF-8 là lựa chọn mặc định phù hợp cho phần lớn dữ liệu văn bản mới, gồm tiếng Việt. UTF-8 mã hóa code point bằng một đến bốn byte. Ký tự tiếng Việt có dấu có thể chiếm nhiều byte; điều đó là bình thường và không có nghĩa nội dung bị lỗi.

Ví dụ, chuỗi `Tiếng Việt` được biểu diễn bằng các ký tự Unicode. Khi ghi ra UTF-8, mỗi ký tự được mã hóa thành byte theo quy tắc UTF-8. Nếu cùng chuỗi được ghi thành UTF-8 nhưng lúc đọc lại chương trình dùng charset khác, byte vẫn giữ nguyên nhưng ký tự hiển thị sẽ sai.

Một số nguồn cũ có thể dùng encoding khác:

| Encoding | Tình huống có thể gặp | Lưu ý |
|---|---|---|
| UTF-8 | Tệp văn bản và API hiện đại | Nên dùng làm mặc định cho dữ liệu mới khi kiểm soát được cả đầu ghi và đầu đọc |
| UTF-8 có BOM | Một số tệp được tạo bởi công cụ văn phòng hoặc trình soạn thảo | Cần xử lý BOM đầu tệp nếu parser không tự loại bỏ |
| UTF-16LE / UTF-16BE | Một số tệp văn bản xuất từ ứng dụng hoặc hệ thống cũ | Xác định endianness bằng BOM hoặc đặc tả nguồn |
| Windows-1258 | Một số dữ liệu tiếng Việt trên Windows cũ | Chỉ dùng khi nguồn xác nhận encoding và runtime hỗ trợ charset đó |
| TCVN3 / VNI | Tài liệu tiếng Việt cũ | Cần bộ chuyển mã phù hợp; không thể mặc định giải mã bằng UTF-8 |

Không nên thử lần lượt nhiều charset rồi chọn kết quả “trông có vẻ đúng” trong luồng xử lý production. Cần ưu tiên metadata đáng tin cậy từ nguồn, định dạng tệp hoặc hợp đồng trao đổi dữ liệu. Heuristic chỉ nên là phương án dự phòng có log và bước kiểm tra, vì một chuỗi có thể trông hợp lệ dù đã bị giải mã sai.

## 3. Giải mã tệp văn bản trong Java

### 3.1. Khai báo charset tường minh

Với tệp được quy định là UTF-8, hãy truyền charset rõ ràng khi đọc. Không phụ thuộc vào charset mặc định của hệ điều hành hoặc JVM.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

String text = Files.readString(path, StandardCharsets.UTF_8);
```

Với API đọc theo dòng:

```java
try (var reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    StringBuilder content = new StringBuilder();
    String line;

    while ((line = reader.readLine()) != null) {
        content.append(line).append('\n');
    }

    String text = content.toString();
}
```

`readLine()` bỏ ký tự kết thúc dòng, vì vậy ví dụ chủ động thêm `\n`. Nếu vị trí ký tự, dòng hoặc byte là căn cứ để trích dẫn nguồn, cần xác định và lưu quy ước newline trước khi thay đổi nội dung.

### 3.2. Giải mã nghiêm ngặt khi cần phát hiện byte lỗi

Một số constructor giải mã có thể thay byte lỗi bằng ký tự thay thế. Trong pipeline nạp dữ liệu, điều đó có thể che giấu lỗi nguồn. Khi cần phát hiện dữ liệu không hợp lệ, tạo `CharsetDecoder` với chế độ `REPORT`:

```java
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

    try (Reader reader = new InputStreamReader(
            Files.newInputStream(path), decoder)) {
        StringBuilder result = new StringBuilder();
        char[] buffer = new char[4096];
        int count;

        while ((count = reader.read(buffer)) != -1) {
            result.append(buffer, 0, count);
        }

        return result.toString();
    }
}
```

Với chế độ `REPORT`, byte không hợp lệ khiến decoder báo lỗi thay vì âm thầm thay bằng `�`. Ứng dụng có thể ghi nhận tài liệu thất bại, giữ nguồn để điều tra và yêu cầu xác nhận charset. Không nên tự động bỏ byte lỗi hoặc chuyển sang charset khác mà không ghi nhận quyết định đó.

`Files.readString(path, StandardCharsets.UTF_8)` cũng là lựa chọn ngắn gọn cho tệp vừa với bộ nhớ; hãy chọn cách đọc streaming cho tệp lớn. Việc chỉ định charset tường minh vẫn là điều cần thiết trong cả hai trường hợp.

### 3.3. Charset cũ phải được xác nhận

Nếu hệ thống nguồn xác nhận tệp dùng Windows-1258, có thể lấy charset theo tên nếu JDK đang chạy hỗ trợ:

```java
import java.nio.charset.Charset;

Charset legacyCharset = Charset.forName("windows-1258");
String text = Files.readString(path, legacyCharset);
```

Tên charset và khả năng hỗ trợ cần được kiểm tra trong môi trường chạy. Với TCVN3 hoặc VNI, có thể cần thư viện hoặc bước chuyển mã chuyên dụng. Không đổi encoding bằng cách thay chuỗi ký tự sau khi decode sai; cần quay lại byte gốc và giải mã bằng đúng bảng mã.

## 4. BOM và ký tự đầu tệp

BOM (Byte Order Mark) là dấu hiệu ở đầu luồng byte có thể chỉ ra encoding hoặc byte order. UTF-8 không cần BOM để xác định byte order, nhưng một số công cụ vẫn thêm ba byte `EF BB BF` ở đầu tệp. Khi giải mã UTF-8, BOM có thể xuất hiện trong Java `String` dưới dạng U+FEFF.

Nếu parser không tự xử lý, ký tự này có thể làm hỏng tên cột CSV đầu tiên, heading Markdown, khóa JSON hoặc nội dung chunk đầu tiên. Có thể bỏ một BOM UTF-8 ở đầu nội dung sau khi đã giải mã đúng:

```java
static String removeLeadingBom(String text) {
    if (!text.isEmpty() && text.charAt(0) == '\uFEFF') {
        return text.substring(1);
    }
    return text;
}
```

Chỉ xử lý U+FEFF ở đầu luồng theo quy tắc định dạng. Không xóa mọi ký tự U+FEFF ở giữa văn bản một cách mù quáng, vì ký tự này có thể có ý nghĩa trong một số nội dung.

Với UTF-16, BOM có thể giúp xác định little-endian hoặc big-endian. Nếu không có BOM, phải dựa vào đặc tả nguồn hoặc metadata; không suy đoán byte order tùy tiện.

## 5. Unicode và các dạng biểu diễn dấu tiếng Việt

Unicode cho phép một ký tự hiển thị được biểu diễn theo nhiều chuỗi code point tương đương về mặt chuẩn tắc. Chẳng hạn, chữ `ế` có thể được biểu diễn bằng một code point dựng sẵn U+1EBF, hoặc bằng chữ `e` kết hợp các dấu dạng combining mark.

Hai chuỗi có thể hiển thị giống nhau nhưng có dãy code point khác nhau. Điều này ảnh hưởng đến so sánh chuỗi, tìm kiếm chính xác, tính hash và một số phép xử lý văn bản.

Các dạng chuẩn hóa phổ biến:

| Dạng | Cách hoạt động | Trường hợp sử dụng |
|---|---|---|
| NFC | Kết hợp các chuỗi có thể tạo thành ký tự dựng sẵn theo dạng chuẩn tắc | Lựa chọn thông dụng để lưu và lập chỉ mục văn bản thống nhất |
| NFD | Phân rã ký tự thành chuỗi thành phần theo dạng chuẩn tắc | Một số quy trình phân tích hoặc xử lý dấu cần dạng phân rã |
| NFKC | Chuẩn hóa tương thích, có thể gộp các ký tự tương đương theo quy tắc compatibility | Chỉ dùng khi yêu cầu nghiệp vụ xác định rõ vì có thể làm mất khác biệt định dạng |
| NFKD | Phân rã theo dạng compatibility | Dùng trong một số quy trình tìm kiếm hoặc biến đổi chuyên biệt, cần kiểm soát |

Với nội dung tiếng Việt trong RAG, NFC thường là lựa chọn phù hợp để thống nhất văn bản trước khi chia chunk và embedding:

```java
import java.text.Normalizer;

String normalized = Normalizer.normalize(text, Normalizer.Form.NFC);
```

Không nên tự ý loại bỏ dấu tiếng Việt trong nội dung chính. `ma`, `má`, `mà`, `mã` có thể mang nghĩa khác nhau. Xóa dấu có thể làm giảm chất lượng tìm kiếm và làm thay đổi nội dung được trích dẫn. Nếu sản phẩm cần tìm kiếm không dấu, hãy tạo trường phụ dành riêng cho mục đích đó, giữ nguyên nội dung chuẩn làm bằng chứng và đánh giá riêng chất lượng truy xuất.

NFKC cũng không nên được dùng như một bước “làm sạch” mặc định cho mọi tài liệu. Nó có thể biến đổi các ký tự tương đương theo compatibility và làm thay đổi nội dung mà nguồn muốn giữ. Chọn dạng chuẩn hóa theo yêu cầu rõ ràng và áp dụng nhất quán cho dữ liệu lập chỉ mục cùng truy vấn.

## 6. Chuẩn hóa xuống dòng, khoảng trắng và ký tự điều khiển

Văn bản có thể đến từ Windows (`CRLF`), Unix (`LF`) hoặc hệ thống cũ (`CR`). Việc thống nhất newline giúp chunker hoạt động ổn định hơn, nhưng có thể ảnh hưởng đến số dòng dùng trong trích dẫn.

Ví dụ chuẩn hóa newline:

```java
static String normalizeNewlines(String text) {
    return text.replace("\r\n", "\n")
               .replace('\r', '\n');
}
```

Không nên xóa toàn bộ whitespace hoặc gộp mọi dòng thành một đoạn. Xuống dòng có thể thể hiện tiêu đề, danh sách, bảng, code block hoặc ranh giới đoạn văn. Cần hiểu cấu trúc nguồn trước khi chuẩn hóa.

Một số ký tự điều khiển hoặc ký tự zero-width có thể xuất hiện trong dữ liệu copy/paste, OCR hoặc HTML. Hãy đo lường và xử lý theo danh sách cho phép của định dạng nguồn. Không xóa hàng loạt ký tự Unicode chỉ vì chúng không hiển thị; có thể làm mất dấu kết hợp, ký tự ngôn ngữ hoặc cấu trúc văn bản hợp lệ.

## 7. Đọc văn bản từ HTTP và API

Khi lấy nội dung qua HTTP, cần xem xét header `Content-Type`, ví dụ:

```http
Content-Type: text/plain; charset=UTF-8
```

Charset trong header là tín hiệu về cách giải mã response body. Ứng dụng nên tuân theo hợp đồng API và quy tắc của media type, đồng thời kiểm tra dữ liệu khi có bất thường. Không nên bỏ qua header rồi tự giải mã mọi response theo charset mặc định của máy.

Ví dụ đọc một response văn bản UTF-8 bằng Java HTTP Client:

```java
HttpResponse<byte[]> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofByteArray()
);

if (response.statusCode() / 100 != 2) {
    throw new IOException("Không thể tải tài liệu: HTTP " + response.statusCode());
}

String contentType = response.headers()
    .firstValue("Content-Type")
    .orElse("");

// Ví dụ này áp dụng khi hợp đồng nguồn xác nhận response là UTF-8.
String text = new String(response.body(), StandardCharsets.UTF_8);
```

Đoạn code trên giả định nguồn đã thống nhất UTF-8; nó chưa phải bộ phân tích đầy đủ cho mọi `Content-Type`. Trong ứng dụng production, cần parse media type và charset, giới hạn kích thước response, kiểm tra status, timeout, redirect và loại nội dung được phép. Nếu charset không rõ hoặc không hỗ trợ, ghi nhận lỗi thay vì đoán.

Đối với HTML, charset có thể được mô tả bởi HTTP header hoặc khai báo trong tài liệu. Parser HTML phù hợp nên chịu trách nhiệm xử lý quy tắc encoding của HTML và cấu trúc DOM. Tránh tự tách văn bản bằng regex rồi bỏ qua encoding và markup.

## 8. CSV, JSON và tài liệu nhị phân

Không phải nguồn nào cũng nên được xử lý như một tệp text thuần.

| Định dạng | Cách tiếp cận |
|---|---|
| TXT, Markdown | Đọc bằng charset được quy định; xử lý BOM và newline; giữ cấu trúc heading và code block |
| CSV | Dùng parser CSV; xác định charset, delimiter, quote và BOM; kiểm tra header tiếng Việt |
| JSON | Dùng JSON parser; tuân thủ encoding theo đặc tả và hợp đồng API; không tự tách bằng chuỗi |
| HTML | Dùng HTML parser; xem xét charset HTTP và khai báo trong tài liệu; loại phần markup theo quy tắc |
| PDF | Dùng PDF text extractor; PDF là định dạng nhị phân và có thể chứa font mapping hoặc nội dung scan |
| DOCX / XLSX / PPTX | Dùng parser tương ứng như Apache POI hoặc tích hợp phù hợp; không giải mã byte của file Office như UTF-8 |
| Ảnh scan | Dùng OCR có hỗ trợ ngôn ngữ tiếng Việt nếu cần; kiểm tra lỗi nhận dạng dấu và bố cục |

Với CSV, BOM UTF-8 có thể khiến tên cột đầu tiên trở thành `\uFEFFemployeeId` nếu parser không xử lý. Với JSON, hãy để parser xử lý cấu trúc và escape sequence. Với PDF hoặc tài liệu Office, việc trích xuất văn bản phải hiểu định dạng nhị phân; chỉ sau bước trích xuất mới áp dụng các quy tắc chuẩn hóa văn bản.

OCR tiếng Việt cần được kiểm tra riêng. Một chữ `ộ` có thể bị nhận thành `o`, `ô` hoặc ký tự khác; nếu không kiểm tra, lỗi đó sẽ được embedding và lưu vào vector store như thể nội dung đúng. Có thể dùng confidence score, kiểm tra mẫu hoặc quy trình duyệt đối với tài liệu quan trọng.

## 9. Đưa văn bản đã xử lý vào Spring AI `Document`

Sau khi giải mã và chuẩn hóa, ứng dụng có thể tạo `Document` chứa văn bản cùng metadata nguồn. Bước đọc và chuẩn hóa nên nằm trước chunking, embedding và lưu vector.

Ví dụ đơn giản:

```java
String rawText = Files.readString(path, StandardCharsets.UTF_8);
String withoutBom = removeLeadingBom(rawText);
String normalized = Normalizer.normalize(
    normalizeNewlines(withoutBom),
    Normalizer.Form.NFC
);

Document sourceText = Document.builder()
    .id("policy-042:v2:source-text")
    .text(normalized)
    .metadata(Map.of(
        "sourceDocumentId", "policy-042",
        "sourceVersion", "v2",
        "sourceCharset", "UTF-8",
        "unicodeNormalization", "NFC"
    ))
    .build();
```

Đây là minh họa mô hình dữ liệu. Với tài liệu lớn hoặc có cấu trúc, parser nên tạo nhiều `Document` hoặc cấu trúc trung gian giữ trang, heading và vị trí trước khi chunking. Một `Document` chứa toàn bộ văn bản nguồn trong ví dụ chưa có nghĩa là toàn bộ nội dung nên được đưa thẳng vào vector store như một chunk duy nhất.

Metadata như `sourceCharset` và `unicodeNormalization` hỗ trợ điều tra dữ liệu. Cần lưu thêm ID nguồn, phiên bản, loại nội dung, vị trí và thông tin quyền theo thiết kế của ứng dụng. Không ghi credential, thông tin bí mật hoặc nội dung nhạy cảm vào metadata hay log chỉ để phục vụ debug.

## 10. Giữ khả năng dẫn nguồn khi chuẩn hóa

Chuẩn hóa Unicode và newline có thể thay đổi số lượng code point hoặc vị trí ký tự trong chuỗi. Ví dụ, một ký tự dựng sẵn ở NFC có thể trở thành nhiều code point ở NFD. Nếu hệ thống lưu `startOffset` và `endOffset`, offset trên chuỗi đã chuẩn hóa có thể không còn trùng với offset trên văn bản trích xuất ban đầu.

Để giữ khả năng kiểm chứng:

- Giữ tệp gốc hoặc tham chiếu bất biến đến nguồn có thẩm quyền.
- Lưu bản trích xuất gốc trước khi chuẩn hóa nếu quy trình cần kiểm toán.
- Ghi rõ phiên bản parser, charset và dạng Unicode normalization đã áp dụng.
- Ưu tiên định vị theo trang, heading, ID bảng hoặc ID bản ghi khi nguồn có cấu trúc.
- Nếu cần offset ký tự, duy trì ánh xạ từ đoạn chuẩn hóa về vị trí của bản trích xuất gốc.
- Khi tạo citation, lấy vị trí từ metadata đã được kiểm chứng; không suy ra trang hoặc dòng chỉ từ thứ tự chunk.

Việc chuẩn hóa không được làm mất mối liên hệ giữa chunk và tài liệu gốc. Một câu trả lời có nội dung đúng nhưng dẫn đến sai trang hoặc sai phiên bản vẫn là một kết quả khó kiểm chứng.

## 11. Phát hiện mojibake và lỗi văn bản tiếng Việt

Một số dấu hiệu thường gặp:

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `Tiáº¿ng Viá»‡t` thay cho `Tiếng Việt` | Byte UTF-8 bị giải mã bằng charset đơn byte như Windows-1252 hoặc ISO-8859-1 | Quay lại byte nguồn và giải mã bằng UTF-8 nếu nguồn xác nhận UTF-8 |
| Xuất hiện nhiều ký tự `�` | Byte không hợp lệ hoặc decoder đã thay byte lỗi | Dùng chế độ strict decode, kiểm tra charset và nguồn |
| Chữ tiếng Việt mất dấu | OCR, chuyển mã hoặc bước làm sạch đã loại dấu | Kiểm tra dữ liệu trước từng bước; lấy lại nguồn nếu thông tin đã mất |
| Ký tự đầu cột CSV bị lạ | BOM chưa được xử lý | Kiểm tra U+FEFF ở đầu nội dung và dùng parser BOM-aware |
| Hai chuỗi nhìn giống nhau nhưng so sánh không bằng | Dạng Unicode NFC/NFD khác nhau | Chuẩn hóa nhất quán trước so sánh và lập chỉ mục |
| Nội dung có dấu bị đảo hoặc sai chữ | Dùng nhầm TCVN3, VNI, Windows-1258 hoặc charset khác | Xác nhận encoding gốc và chuyển mã bằng công cụ phù hợp |

Không nên sửa mojibake bằng các phép thay chuỗi như thay `Ã` thành `ă` hoặc `áº` thành một ký tự tiếng Việt. Những chuỗi sai có thể phát sinh từ nhiều encoding khác nhau; thay thế thủ công thường làm hỏng dữ liệu hợp lệ và không giải quyết nguyên nhân gốc.

## 12. Kiểm tra chất lượng trước khi lập chỉ mục

Trước khi chunking, cần có bước validation để phát hiện dữ liệu lỗi sớm. Một số kiểm tra hữu ích:

1. **Giải mã:** nguồn có charset xác định không; decoder có báo lỗi không; có byte hoặc ký tự thay thế bất thường không?
2. **BOM:** có BOM ở đầu tệp không; parser đã xử lý đúng chưa?
3. **Unicode:** văn bản có được chuẩn hóa theo quy tắc thống nhất không; có ký tự combining mark bất thường hoặc chuỗi không hợp lệ không?
4. **Ngôn ngữ và dấu:** mẫu nội dung tiếng Việt có giữ dấu; có mojibake hoặc mất dấu hàng loạt không?
5. **Cấu trúc:** tiêu đề, đoạn, bảng, danh sách và code block có còn đúng trật tự không?
6. **Độ đầy đủ:** số trang, số dòng, số bản ghi hoặc kích thước trích xuất có hợp lý so với nguồn không?
7. **Nội dung rỗng/trùng:** parser có tạo nội dung rỗng, lặp header/footer hoặc nhiều bản sao giống nhau không?
8. **Truy vết:** có ID tài liệu, phiên bản, charset và vị trí nguồn để điều tra không?

Ví dụ, một bộ kiểm tra đơn giản có thể phát hiện ký tự thay thế và nội dung rỗng:

```java
static void validateExtractedText(String text) {
    if (text == null || text.isBlank()) {
        throw new IllegalArgumentException("Nội dung trích xuất rỗng");
    }

    if (text.indexOf('\uFFFD') >= 0) {
        throw new IllegalArgumentException(
            "Nội dung có ký tự thay thế U+FFFD; cần kiểm tra charset"
        );
    }
}
```

Đây chỉ là kiểm tra cơ bản. Không phải mọi tài liệu có U+FFFD đều do lỗi decode ở lần nạp hiện tại; ký tự đó có thể đã có trong nguồn. Ngược lại, văn bản giải mã sai vẫn có thể không chứa U+FFFD. Vì vậy, nên kết hợp validation tự động với mẫu kiểm tra trực quan, thống kê theo nguồn và kiểm tra chất lượng trích xuất.

## 13. Ảnh hưởng đến embedding, retrieval và chi phí

Lỗi encoding hoặc mất dấu làm thay đổi nội dung đầu vào embedding model. Khi câu hỏi có dấu tiếng Việt nhưng tài liệu đã bị mojibake hoặc chuyển thành không dấu, khoảng cách vector có thể không phản ánh đúng quan hệ ngữ nghĩa. Lỗi này thường khó phát hiện ở bước truy vấn vì vector store vẫn trả về kết quả, chỉ là kết quả kém phù hợp.

Chuẩn hóa nhất quán giúp giảm khác biệt không cần thiết giữa các nguồn. Tuy nhiên, chuẩn hóa không thể phục hồi nội dung đã bị mất hoặc giải mã sai. Nếu văn bản gốc đã hỏng, cần quay lại nguồn và xử lý lại trước khi tạo embedding.

Chất lượng đọc văn bản cũng ảnh hưởng chi phí:

- Ký tự lỗi hoặc header/footer lặp làm tăng token nhưng không tăng bằng chứng hữu ích.
- Parser giữ sai cấu trúc có thể tạo chunk quá nhiều hoặc quá lớn.
- Nạp lại toàn bộ tài liệu khi chỉ một phần nhỏ thay đổi làm tăng số lần tạo embedding.
- Chuẩn hóa không nhất quán có thể tạo các bản nội dung gần trùng lặp trong vector store.

Nên ghi nhận số byte nguồn, số ký tự/code point sau decode, số chunk, số token ước tính và số lỗi parser theo từng lần ingest. Các chỉ số này giúp nhận biết một nguồn đột nhiên tạo ra lượng văn bản bất thường hoặc mất dấu so với phiên bản trước. Log chỉ nên chứa metadata cần thiết, tránh ghi toàn bộ nội dung nhạy cảm.

## 14. Ví dụ xử lý tệp chính sách tiếng Việt

Giả sử hệ thống nhận `quy-trinh-hoan-tien.txt` từ kho tài liệu nội bộ. Hợp đồng nguồn quy định file được mã hóa UTF-8. Pipeline có thể thực hiện:

1. Lưu byte gốc và định danh `refund-policy`, phiên bản `v4`.
2. Đọc bằng UTF-8 strict decoder để phát hiện byte lỗi.
3. Loại một UTF-8 BOM ở đầu nếu có.
4. Chuẩn hóa newline về LF và Unicode về NFC.
5. Kiểm tra nội dung rỗng, U+FFFD, tiêu đề và dấu tiếng Việt.
6. Giữ metadata charset, normalization, trang hoặc heading nguồn.
7. Tạo `Document`, chia chunk theo từng mục chính sách và tạo embedding.
8. Lưu vector cùng metadata để truy xuất và dẫn nguồn.

Nếu strict decoder báo lỗi, pipeline đánh dấu lần ingest thất bại và giữ byte nguồn để điều tra. Nhóm vận hành xác nhận liệu nguồn có thực sự dùng UTF-8 hay không. Nếu nguồn là Windows-1258 hoặc TCVN3, nhóm chọn bộ giải mã hoặc chuyển mã tương ứng rồi chạy lại từ byte gốc. Không sửa trực tiếp chuỗi lỗi sau khi đã decode sai.

Khi người dùng hỏi về điều kiện hoàn tiền, câu trả lời cần dùng nội dung chunk đã kiểm tra và dẫn về đúng phiên bản `v4`. Nếu phiên bản mới được phát hành, pipeline nạp lại và chuyển trạng thái chỉ mục theo quy trình quản lý phiên bản tài liệu.

## 15. Checklist đọc và chuẩn hóa văn bản

- [ ] Đã xác định định dạng nguồn và charset theo hợp đồng hoặc metadata đáng tin cậy.
- [ ] Đã chỉ định charset rõ ràng trong Java.
- [ ] Có chế độ phát hiện byte không hợp lệ cho nguồn cần độ tin cậy cao.
- [ ] Đã xử lý BOM theo định dạng, không xóa ký tự tùy tiện.
- [ ] Đã thống nhất quy tắc newline và Unicode normalization.
- [ ] Không tự ý loại bỏ dấu tiếng Việt hoặc biến đổi nội dung gốc.
- [ ] Tệp PDF, Office và ảnh được xử lý bằng parser/OCR phù hợp, không decode byte như text thuần.
- [ ] Đã kiểm tra mojibake, ký tự thay thế, nội dung rỗng và cấu trúc bị mất.
- [ ] Metadata giữ charset, parser version, nguồn, phiên bản và vị trí cần thiết.
- [ ] Có thể truy ngược chunk về nguồn gốc và tái xử lý từ byte hoặc tệp nguồn.

Đọc văn bản đúng charset và xử lý Unicode nhất quán là nền tảng của bước ingest. Với dữ liệu tiếng Việt, cần giữ nguyên dấu, phát hiện mojibake, xử lý BOM và chuẩn hóa Unicode có kiểm soát trước khi tạo chunk và embedding. Trong Spring AI, chỉ đưa nội dung đã được kiểm tra vào `Document`; đồng thời giữ metadata về nguồn, phiên bản và vị trí để câu trả lời RAG có thể được truy xuất và kiểm chứng.
