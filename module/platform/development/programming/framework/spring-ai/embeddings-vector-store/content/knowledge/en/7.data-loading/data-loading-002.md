# Đọc văn bản thuần và chuẩn hóa mã hóa ký tự

Trong pipeline nạp dữ liệu cho tìm kiếm ngữ nghĩa, văn bản cần được đọc đúng trước khi chia chunk và tạo embeddings. Một file có thể hiển thị đúng trên máy của người biên tập nhưng trở thành ký tự lỗi khi ứng dụng đọc bằng charset khác. Văn bản cũng có thể chứa dấu BOM, xuống dòng theo nhiều quy ước hoặc các dạng Unicode tương đương nhưng có biểu diễn mã khác nhau. Nếu đưa dữ liệu chưa được chuẩn hóa vào EmbeddingModel, hệ thống có thể tạo nội dung không nhất quán, khó tìm kiếm và khó đối chiếu với nguồn.

Với module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, bước đọc văn bản thuần là đầu vào của quy trình tạo **Document**, chia chunk, sinh embeddings và lưu vào **VectorStore**. Ứng dụng cần xác định encoding theo hợp đồng dữ liệu, giải mã bytes thành chuỗi Unicode đúng cách, chuẩn hóa những khác biệt biểu diễn cần thiết và giữ nguyên nội dung có ý nghĩa như dấu tiếng Việt, mã nguồn, số liệu và dấu câu.

## 1. Luồng từ file bytes đến Document

File văn bản được lưu dưới dạng bytes. Ứng dụng cần biết quy tắc mã hóa để chuyển bytes thành ký tự. Sau khi giải mã, có thể chuẩn hóa Unicode và quy ước xuống dòng, kiểm tra dữ liệu rồi mới đóng gói thành Document.

~~~mermaid
flowchart TD
    A["File văn bản thuần"] --> B["Đọc bytes"]
    B --> C["Xác định charset theo hợp đồng/BOM"]
    C --> D["Giải mã bytes thành Unicode"]
    D --> E["Xử lý BOM và chuẩn hóa Unicode"]
    E --> F["Chuẩn hóa xuống dòng và kiểm tra nội dung"]
    F --> G["Tạo Document"]
    G --> H["Chia chunk"]
    H --> I["EmbeddingModel"]
    I --> J[("VectorStore")]
~~~

Các bước này giải quyết những vấn đề khác nhau:

- **Đọc bytes:** lấy dữ liệu thô từ file hoặc nguồn lưu trữ.
- **Giải mã charset:** xác định mỗi dãy bytes tương ứng với ký tự nào.
- **Chuẩn hóa Unicode:** đưa những cách biểu diễn tương đương về dạng thống nhất.
- **Chuẩn hóa văn bản:** xử lý BOM, xuống dòng và các quy tắc định dạng đã thống nhất.
- **Tạo Document:** gắn nội dung đã đọc với metadata của nguồn.

Không nên gộp tất cả thành một thao tác thay thế ký tự. Nếu giải mã sai, chuẩn hóa Unicode không thể khôi phục chính xác nội dung ban đầu.

## 2. Charset và Unicode là hai khái niệm khác nhau

### 2.1. Charset quyết định cách giải mã bytes

Charset (bộ ký tự/mã hóa ký tự) quy định cách biểu diễn văn bản thành bytes và cách giải mã bytes thành ký tự. UTF-8 là lựa chọn phổ biến cho dữ liệu văn bản hiện đại vì hỗ trợ Unicode và tương thích rộng.

Một số hệ thống cũ có thể xuất file bằng Windows-1258, Windows-1252, ISO-8859-1 hoặc một encoding khác. Nếu file được tạo bằng Windows-1258 nhưng ứng dụng đọc như UTF-8, một số ký tự tiếng Việt có dấu có thể trở thành ký tự lỗi hoặc làm phát sinh lỗi giải mã.

Ứng dụng cần biết encoding từ hợp đồng của nguồn, cấu hình import hoặc metadata đáng tin cậy. Không nên dựa vào charset mặc định của máy chạy ứng dụng vì giá trị mặc định có thể khác nhau giữa môi trường phát triển, máy chủ và container.

~~~java
// Không nên phụ thuộc charset mặc định của JVM:
String text = new String(bytes);

// Chỉ rõ encoding đã thống nhất với nguồn:
String text = new String(bytes, StandardCharsets.UTF_8);
~~~

Đoạn thứ hai làm rõ encoding được sử dụng, nhưng constructor String có thể thay thế một số chuỗi bytes không hợp lệ bằng ký tự thay thế. Với pipeline cần phát hiện dữ liệu sai encoding để xử lý hoặc đưa vào hàng chờ lỗi, nên dùng CharsetDecoder ở chế độ báo lỗi thay vì âm thầm thay thế.

### 2.2. Unicode là hệ thống biểu diễn ký tự

Unicode gán mã cho ký tự của nhiều ngôn ngữ. UTF-8, UTF-16 và UTF-32 là các cách mã hóa những mã Unicode đó thành bytes. Vì vậy, UTF-8 không phải là một bộ ký tự riêng tách khỏi Unicode; nó là một dạng mã hóa Unicode.

Một ký tự tiếng Việt có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc bằng ký tự cơ sở kết hợp với dấu. Hai chuỗi có thể hiển thị giống nhau nhưng có chuỗi code point khác nhau.

Ví dụ, chữ “ế” có thể được lưu dưới dạng một ký tự dựng sẵn hoặc một chuỗi gồm “e”, dấu mũ và dấu sắc kết hợp. Sự khác biệt này có thể ảnh hưởng đến so sánh chuỗi, phát hiện trùng lặp, tính hash, phân tích văn bản và các bước xử lý dựa trên chuỗi.

### 2.3. Chuẩn hóa charset không thay thế chuẩn hóa Unicode

Giải mã UTF-8 đúng sẽ chuyển bytes thành chuỗi Unicode. Tuy nhiên, chuỗi sau giải mã vẫn có thể sử dụng nhiều cách biểu diễn tương đương. Chuẩn hóa Unicode giải quyết sự khác biệt ở cấp chuỗi ký tự.

Do đó, pipeline nên thực hiện theo thứ tự:

1. Giải mã bytes bằng charset đúng.
2. Xử lý BOM nếu có.
3. Chuẩn hóa Unicode theo dạng được ứng dụng lựa chọn.
4. Áp dụng quy tắc văn bản như chuẩn hóa xuống dòng.

Nếu file được giải mã sai, ví dụ chuỗi tiếng Việt đã biến thành các ký tự mojibake, chuẩn hóa NFC chỉ chuẩn hóa những ký tự sai đó; nó không tự suy ra văn bản gốc.

## 3. Chọn và xác nhận encoding

### 3.1. Ưu tiên hợp đồng dữ liệu rõ ràng

Nếu ứng dụng kiểm soát cả bên xuất và bên nhập, hãy quy định file văn bản sử dụng UTF-8. Ghi rõ encoding trong tài liệu tích hợp hoặc metadata của nguồn để các thành phần không phải đoán.

Nếu nhận file từ hệ thống bên ngoài, có thể áp dụng thứ tự:

1. Dùng charset được khai báo trong metadata hoặc hợp đồng của nguồn nếu thông tin đó đáng tin cậy.
2. Kiểm tra BOM để nhận diện một số encoding có dấu nhận dạng.
3. Nếu không có thông tin, dùng chính sách mặc định đã công bố, chẳng hạn UTF-8, và giải mã ở chế độ strict.
4. Nếu giải mã thất bại, đánh dấu file cần xử lý thay vì thử hàng loạt encoding rồi chọn kết quả có vẻ đọc được.

Nội dung bytes bất kỳ không luôn cho phép xác định chính xác charset. Một số encoding đơn byte có thể giải mã gần như mọi dãy bytes, nên “không báo lỗi” không chứng minh rằng encoding được chọn là đúng.

### 3.2. BOM là gì?

Byte Order Mark (BOM) là dấu ở đầu luồng bytes có thể giúp nhận diện encoding hoặc thứ tự byte trong một số dạng mã hóa. UTF-8 có thể có BOM gồm ba bytes EF BB BF; UTF-8 cũng thường được lưu mà không có BOM.

Khi giải mã UTF-8 có BOM, một số API có thể giữ dấu BOM thành ký tự U+FEFF ở đầu chuỗi. Nếu không loại bỏ ký tự này ở vị trí đầu văn bản, nó có thể làm sai tiêu đề, khóa tìm kiếm hoặc nội dung hiển thị.

Không nên xóa mọi ký tự U+FEFF xuất hiện ở bất kỳ vị trí nào. Trong pipeline đọc file, chỉ loại bỏ BOM ở đầu nội dung theo quy ước đã chọn. Những ký tự khác trong phần thân cần được giữ hoặc xử lý theo chính sách nội dung.

### 3.3. Xử lý file legacy

Nếu nguồn bắt buộc dùng encoding cũ, hãy khai báo charset cụ thể cho nguồn đó và ghi nhận lựa chọn trong metadata. Không tự động chuyển toàn bộ file sang encoding khác bằng cách thay byte trực tiếp. Quy trình đúng là giải mã theo charset nguồn thành Unicode, sau đó nếu cần xuất file thì mã hóa Unicode sang charset đích.

Với dữ liệu không rõ nguồn gốc, nên lưu lại file gốc, encoding đã chọn, kết quả kiểm tra và trạng thái xử lý để có thể điều tra. Không ghi đè file nguồn chỉ để sửa hiển thị trong pipeline.

## 4. Chuẩn hóa Unicode và nội dung văn bản

### 4.1. NFC và NFD

Unicode có nhiều dạng chuẩn hóa. Hai dạng thường được nhắc đến là:

- **NFC:** chuẩn hóa theo dạng tổ hợp, ưu tiên dùng ký tự dựng sẵn khi có thể.
- **NFD:** chuẩn hóa theo dạng phân rã, tách ký tự thành ký tự cơ sở và dấu kết hợp.

NFC thường là lựa chọn thực tế cho văn bản lưu trữ và xử lý trong ứng dụng vì giúp các chuỗi tương đương có biểu diễn thống nhất. Điều quan trọng là dùng cùng quy tắc cho dữ liệu tài liệu, truy vấn, khóa so sánh và các bước tính hash.

Java cung cấp **java.text.Normalizer**:

~~~java
import java.text.Normalizer;

String normalized = Normalizer.normalize(
        text,
        Normalizer.Form.NFC
);
~~~

Chuẩn hóa NFC không xóa dấu tiếng Việt và không biến văn bản có dấu thành không dấu. Không nên dùng thao tác loại bỏ combining marks như một bước mặc định vì dấu thanh và dấu chữ làm thay đổi nghĩa.

### 4.2. NFKC có thể thay đổi ký tự tương thích

NFKC và NFKD thực hiện thêm chuẩn hóa tương thích. Chúng có thể chuyển một số ký tự trình bày hoặc ký tự tương thích về dạng chuẩn khác. Điều này có ích trong một số tác vụ tìm kiếm, nhưng có thể làm thay đổi cách biểu diễn ký hiệu, số hoặc nội dung chuyên ngành.

Không nên áp dụng NFKC cho toàn bộ dữ liệu mà không đánh giá. Với kho tri thức kỹ thuật, văn bản gốc đã chuẩn hóa NFC thường là điểm bắt đầu an toàn hơn. Nếu muốn tạo thêm trường tìm kiếm chuẩn hóa tương thích, hãy giữ nội dung gốc và kiểm thử tác động riêng.

### 4.3. Chuẩn hóa xuống dòng

File văn bản có thể dùng:

- LF (\n) phổ biến trên Linux và macOS.
- CRLF (\r\n) phổ biến trên Windows.
- CR (\r) trong một số file cũ.

Để nội dung nhất quán giữa các hệ thống, có thể chuyển CRLF và CR thành LF. Thao tác này giữ ranh giới dòng nhưng tránh việc cùng một nội dung có biểu diễn khác nhau chỉ vì hệ điều hành.

Không nên xóa tất cả newline hoặc gộp mọi khoảng trắng. Dòng trống, đoạn văn, danh sách và cấu trúc văn bản có thể chứa thông tin quan trọng cho bước chunking. Quy tắc gộp khoảng trắng nên là một lựa chọn riêng, được đánh giá theo loại tài liệu.

### 4.4. Giữ nội dung có ý nghĩa

Với văn bản tiếng Việt và tài liệu kỹ thuật, cần giữ:

- Dấu thanh và dấu chữ tiếng Việt.
- Dấu câu có ý nghĩa, dấu ngoặc và ký hiệu toán học.
- Tên lớp, tên phương thức, package, URL và mã lỗi.
- Số liệu, đơn vị đo, phiên bản và định danh nghiệp vụ.
- Dòng trống hoặc ranh giới đoạn cần cho chunking.

Không nên chuyển toàn bộ văn bản thành chữ thường, bỏ dấu, xóa dấu câu hoặc trim từng dòng nếu chưa xác định mục tiêu. Các thao tác đó có thể làm thay đổi mã nguồn, tên API, cấu trúc danh sách hoặc ngữ nghĩa câu.

## 5. Đọc file UTF-8 an toàn trong Java

Ví dụ sau đọc một file văn bản theo hợp đồng UTF-8, bỏ BOM UTF-8 nếu có, giải mã ở chế độ strict, chuẩn hóa NFC và chuyển newline về LF. Nếu bytes không hợp lệ theo UTF-8, hàm báo lỗi để pipeline xử lý file thất bại rõ ràng.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.text.Normalizer;

public final class PlainTextReader {

    private static final byte[] UTF8_BOM = {
            (byte) 0xEF, (byte) 0xBB, (byte) 0xBF
    };

    private PlainTextReader() {
    }

    public static String readUtf8(Path path) throws IOException {
        byte[] bytes = Files.readAllBytes(path);
        int offset = hasUtf8Bom(bytes) ? UTF8_BOM.length : 0;

        CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        String decoded;
        try {
            decoded = decoder.decode(
                    ByteBuffer.wrap(bytes, offset, bytes.length - offset)
            ).toString();
        } catch (CharacterCodingException exception) {
            throw new IOException(
                    "File is not valid UTF-8: " + path,
                    exception
            );
        }

        return normalize(decoded);
    }

    private static boolean hasUtf8Bom(byte[] bytes) {
        if (bytes.length < UTF8_BOM.length) {
            return false;
        }

        for (int i = 0; i < UTF8_BOM.length; i++) {
            if (bytes[i] != UTF8_BOM[i]) {
                return false;
            }
        }
        return true;
    }

    private static String normalize(String text) {
        String withoutLeadingBom = !text.isEmpty() && text.charAt(0) == 0xFEFF
                ? text.substring(1)
                : text;

        String nfc = Normalizer.normalize(
                withoutLeadingBom,
                Normalizer.Form.NFC
        );

        return nfc.replace("\r\n", "\n").replace('\r', '\n');
    }
}
~~~

Điểm cần chú ý:

1. Encoding được chỉ rõ là UTF-8, không phụ thuộc cấu hình máy.
2. BOM UTF-8 chỉ được bỏ ở đầu byte stream.
3. Decoder dùng **REPORT**, vì vậy bytes không hợp lệ làm phát sinh lỗi thay vì âm thầm tạo ký tự thay thế.
4. Chuỗi được chuẩn hóa NFC sau khi giải mã.
5. Newline được đưa về LF nhưng ranh giới dòng vẫn được giữ.

Ví dụ dùng **Files.readAllBytes** nên phù hợp với file có kích thước vừa phải và có giới hạn dung lượng được kiểm soát. Với file lớn, nên dùng stream hoặc reader có buffer và áp dụng decoder tương tự để không phải giữ toàn bộ bytes cùng chuỗi trong bộ nhớ.

## 6. Đóng gói văn bản đã đọc thành Document

Sau khi đọc và chuẩn hóa, ứng dụng có thể tạo **Document** để chuyển tiếp đến bước chia chunk hoặc vector store. Metadata nên ghi nhận nguồn và những thuộc tính cần truy vết, chẳng hạn encoding và quy tắc chuẩn hóa.

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class TextIngestionService {

    private final VectorStore vectorStore;

    public TextIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void ingest(Path path) throws IOException {
        String content = PlainTextReader.readUtf8(path);
        if (content.isBlank()) {
            throw new IllegalArgumentException(
                    "Text file contains no meaningful content: " + path
            );
        }

        Document document = new Document(
                content,
                Map.of(
                        "source", path.getFileName().toString(),
                        "charset", "UTF-8",
                        "unicodeNormalization", "NFC",
                        "lineEnding", "LF"
                )
        );

        vectorStore.add(List.of(document));
    }
}
~~~

Ví dụ minh họa việc đưa một văn bản thành một Document. Với tài liệu dài, nên chia nội dung thành chunk trước khi gọi vector store để mỗi vector đại diện cho một đoạn có ngữ cảnh tập trung. Khi đó metadata của từng chunk cần giữ liên kết về tài liệu nguồn, vị trí hoặc khóa chunk.

Tên file chỉ được dùng làm metadata minh họa. Trong hệ thống thực tế, nên dùng source ID ổn định để nhận diện tài liệu; tên file có thể thay đổi và không phải khóa duy nhất.

Nếu ứng dụng cần gọi **EmbeddingModel** trực tiếp để kiểm tra kết quả, có thể tạo embedding từ nội dung đã chuẩn hóa trước khi lưu. Với adapter **VectorStore** được cấu hình cùng model, thao tác add thường điều phối việc tạo embedding và lưu vector. Cần xác nhận hành vi cụ thể của adapter đang sử dụng.

## 7. Xử lý lỗi encoding và dữ liệu bất thường

Không phải mọi file có đuôi TXT đều là văn bản UTF-8 hợp lệ. Pipeline nên phân biệt lỗi đọc file, lỗi giải mã, nội dung rỗng và nội dung có định dạng bất thường.

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Ký tự tiếng Việt thành chuỗi lạ | Chọn sai charset khi giải mã | Xác minh encoding nguồn và đọc lại từ bytes gốc |
| Decoder báo malformed input | Bytes không hợp lệ theo charset đã chọn hoặc file bị hỏng | Đưa file vào trạng thái lỗi, kiểm tra nguồn và không âm thầm thay thế |
| Xuất hiện ký tự lạ ở đầu file | BOM chưa được xử lý theo quy ước | Kiểm tra BOM và chỉ bỏ BOM đầu luồng |
| Chuỗi nhìn giống nhau nhưng so sánh khác | Unicode có dạng code point khác nhau | Chuẩn hóa NFC trước khi so sánh hoặc tính hash |
| Tìm kiếm khác nhau giữa Windows và Linux | Quy ước newline khác nhau | Chuẩn hóa CRLF/CR thành LF |
| Văn bản bị mất dấu | Pipeline đã loại bỏ combining marks hoặc dùng bước chuyển không phù hợp | Khôi phục từ nguồn gốc và giữ dấu trong nội dung chuẩn |
| File rỗng hoặc chỉ có khoảng trắng | Nguồn không có nội dung hữu ích hoặc trích xuất thất bại | Kiểm tra và đánh dấu trạng thái phù hợp |
| File lớn gây thiếu bộ nhớ | Đọc toàn bộ file vào byte array và String | Dùng streaming, giới hạn kích thước và xử lý theo đoạn |

### 7.1. Không tự động thử mọi encoding

Một chiến lược thử lần lượt UTF-8, Windows-1252, Windows-1258 rồi chọn kết quả “đọc được” rất dễ tạo văn bản sai mà không phát hiện. Nhiều charset có thể giải mã cùng dãy bytes thành những chuỗi hợp lệ về mặt kỹ thuật nhưng khác nghĩa.

Nếu phải hỗ trợ nhiều encoding, hãy dùng cấu hình theo nguồn hoặc yêu cầu người nhập khai báo encoding. Có thể xây dựng bước kiểm tra chất lượng như tỷ lệ ký tự thay thế, ký tự điều khiển bất thường hoặc dấu hiệu mojibake, nhưng các heuristic này chỉ là tín hiệu để xem xét chứ không chứng minh charset.

### 7.2. Phân biệt lỗi giải mã và lỗi nội dung

Một file có thể giải mã UTF-8 thành công nhưng nội dung vẫn sai vì nguồn đã ghi văn bản mojibake từ trước. Ngược lại, file có thể là UTF-8 đúng nhưng chứa OCR lỗi, HTML entity chưa giải mã hoặc đoạn văn bị thiếu.

Do đó, kiểm tra encoding và kiểm tra chất lượng nội dung là hai bước riêng. Khi phát hiện vấn đề, nên giữ file gốc, lưu thông tin nguồn và ghi nhận bước nào đã thất bại để có thể xử lý lại.

## 8. Chuẩn hóa và tính nhất quán trong toàn pipeline

Chuẩn hóa chỉ có ích khi được áp dụng nhất quán. Nếu tài liệu được chuẩn hóa NFC nhưng truy vấn không được chuẩn hóa theo cùng quy tắc ở những bước cần so sánh chuỗi, một số thao tác lọc, hash hoặc tìm kiếm từ khóa có thể không khớp.

Nên xác định một hợp đồng văn bản cho pipeline, bao gồm:

- Charset đầu vào được hỗ trợ và cách khai báo charset.
- Chính sách xử lý BOM.
- Dạng chuẩn hóa Unicode.
- Quy tắc newline.
- Quy tắc giữ hoặc xử lý tab, khoảng trắng và ký tự điều khiển.
- Cách xử lý file rỗng, file lớn và bytes không hợp lệ.
- Phiên bản pipeline chuẩn hóa nếu thay đổi quy tắc có thể ảnh hưởng content hash hoặc chunk ID.

Với nội dung được đưa vào embeddings, nên giữ một bản nội dung chuẩn đã giải mã và chuẩn hóa. Nếu cần tạo thêm bản rút gọn, không dấu hoặc chuẩn hóa tương thích cho tìm kiếm từ khóa, hãy lưu chúng như biểu diễn phục vụ mục đích riêng và giữ bản nội dung chuẩn để truy nguồn.

## 9. Hiệu năng và vận hành khi đọc văn bản

Đọc văn bản là bước đầu của pipeline, nhưng có thể ảnh hưởng đáng kể đến thông lượng khi nhập hàng nghìn file.

### 9.1. Giới hạn dung lượng và streaming

Với file nhỏ và vừa, đọc toàn bộ file đơn giản và dễ kiểm soát. Với file lớn, nên:

- Đặt giới hạn dung lượng đầu vào theo chính sách ứng dụng.
- Dùng buffered reader hoặc stream để xử lý tuần tự.
- Chia đoạn theo ranh giới nội dung khi có thể.
- Không tạo nhiều bản sao đầy đủ của cùng chuỗi trong bộ nhớ.
- Đưa tác vụ đọc và embedding vào pipeline có giới hạn concurrency.

Streaming cần được thiết kế cùng bước chunking để không cắt giữa một ký tự Unicode nhiều byte. Hãy dùng decoder/reader có hỗ trợ charset thay vì tự chia byte array theo số byte cố định.

### 9.2. Ghi nhận metadata xử lý

Để có thể điều tra và chạy lại, pipeline có thể ghi nhận:

| Trường | Mục đích |
|---|---|
| sourceId | Nhận diện tài liệu nguồn |
| sourceVersion | Xác định phiên bản nguồn |
| charset | Encoding dùng để giải mã |
| unicodeNormalization | Quy tắc chuẩn hóa Unicode |
| normalizationVersion | Phiên bản pipeline chuẩn hóa |
| contentHash | Phát hiện nội dung chuẩn đã thay đổi |
| byteSize | Theo dõi kích thước file đầu vào |
| ingestionStatus | Trạng thái xử lý |

Không nhất thiết đưa mọi trường vận hành vào metadata được gửi tới vector store. Có thể lưu chi tiết trong cơ sở dữ liệu manifest và chỉ đưa những trường cần lọc hoặc truy nguồn vào Document.

### 9.3. Tính lại embeddings khi quy tắc chuẩn hóa thay đổi

Nếu thay đổi cách giải mã, chuẩn hóa Unicode hoặc xử lý nội dung, chuỗi đưa vào model có thể thay đổi. Khi đó content hash, chunk và embeddings có thể khác trước. Cần xem thay đổi pipeline chuẩn hóa như một thay đổi dữ liệu có phiên bản.

Nên lưu phiên bản normalization trong manifest. Khi nâng cấp quy tắc, chạy thử trên tập tài liệu đại diện, so sánh nội dung sau chuẩn hóa, số chunk và chất lượng truy xuất trước khi áp dụng diện rộng. Nếu văn bản chuẩn thay đổi đáng kể, cần lập kế hoạch tạo lại embeddings và cập nhật vector store.

## 10. Checklist triển khai

- Quy định encoding đầu vào rõ ràng, ưu tiên UTF-8 cho dữ liệu mới.
- Không phụ thuộc charset mặc định của JVM hoặc hệ điều hành.
- Dùng decoder strict khi cần phát hiện bytes không hợp lệ.
- Xử lý BOM ở đầu file theo charset đã xác nhận.
- Giải mã thành Unicode trước khi chuẩn hóa nội dung.
- Chuẩn hóa NFC nhất quán cho tài liệu và các bước xử lý liên quan.
- Giữ dấu tiếng Việt, tên API, mã lỗi, số liệu và dấu câu có ý nghĩa.
- Chuẩn hóa CRLF/CR về LF nếu pipeline yêu cầu.
- Không xóa toàn bộ khoảng trắng, newline hoặc ký tự dấu một cách máy móc.
- Kiểm tra file rỗng, file quá lớn và lỗi trích xuất.
- Ghi nhận charset và phiên bản normalization trong manifest.
- Tạo Document từ nội dung chuẩn, sau đó chia chunk và tạo embeddings.

## 11. Kết luận

Đọc văn bản thuần đúng cách là điều kiện đầu tiên để pipeline embeddings tạo ra dữ liệu đáng tin cậy. Charset quyết định cách giải mã bytes thành Unicode; BOM và newline cần được xử lý theo quy ước; chuẩn hóa Unicode như NFC giúp các biểu diễn tương đương nhất quán hơn.

Với ứng dụng Spring AI, nội dung sau khi đọc và chuẩn hóa được đóng gói thành **Document**, tiếp tục qua bước chunking, **EmbeddingModel** và **VectorStore**. Ứng dụng nên giữ dấu tiếng Việt, tên API và cấu trúc có ý nghĩa, đồng thời ghi nhận encoding và phiên bản chuẩn hóa để có thể truy vết và tái xử lý.

Khi có hợp đồng encoding rõ ràng, decoder strict, quy tắc chuẩn hóa nhất quán và xử lý lỗi minh bạch, hệ thống giảm nguy cơ dữ liệu lỗi, tránh tạo embeddings từ văn bản sai và cải thiện chất lượng tìm kiếm ngữ nghĩa.
