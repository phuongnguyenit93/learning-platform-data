# Kiểm thử reader với tài liệu có cấu trúc và lỗi mã hóa

Trong pipeline Retrieval-Augmented Generation (RAG), reader chuyển file nguồn thành các đối tượng `Document` để những bước tiếp theo có thể làm sạch, chia chunk, tạo embedding và lập chỉ mục. Nếu reader bỏ sót trường JSON, làm mất ranh giới trang PDF, đọc sai bảng hoặc giải mã sai tiếng Việt, lỗi sẽ lan sang toàn bộ pipeline. Embedding và retrieval không thể khôi phục những dữ kiện đã mất hoặc bị biến dạng ở bước đọc tài liệu.

Kiểm thử reader cần xác nhận cả nội dung lẫn cấu trúc đầu ra: số lượng `Document`, text, metadata nguồn, locator, thứ tự, ranh giới và cách xử lý file lỗi. Với văn bản đa ngôn ngữ, cần kiểm thử charset được khai báo, UTF-8, BOM, ký tự nhiều byte, Unicode normalization và chuỗi byte không hợp lệ. Bài học này sử dụng các reader của Spring AI và JUnit 5 để xây dựng bộ kiểm thử ingestion có thể lặp lại.

## 1. Reader nằm ở đâu trong RAG ETL?

Reader là bước đầu của ETL (Extract, Transform, Load):

1. **Extract:** đọc file hoặc resource và trích xuất nội dung.
2. **Transform:** chuẩn hóa, làm sạch, bổ sung metadata và chia nhỏ tài liệu.
3. **Load:** tạo embedding và ghi `Document` vào vector store hoặc search index.

```mermaid
flowchart TD
    A[File nguồn] --> B[Resource / MIME validation]
    B --> C[DocumentReader]
    C --> D[List Document]
    D --> E[Kiểm tra text và metadata]
    E --> F[Chuẩn hóa / làm sạch]
    F --> G[Chunking]
    G --> H[Embedding]
    H --> I[VectorStore / Search Index]
    J[JUnit fixtures] --> C
    J --> E
```

Reader test tập trung vào hợp đồng đầu ra của bước Extract. Có thể có thêm integration test kiểm tra reader kết hợp với splitter, embedding và vector store, nhưng không nên dùng một bài test end-to-end duy nhất để thay thế kiểm thử từng reader. Khi test thất bại, cần biết lỗi thuộc parser, charset, metadata mapping hay bước nạp dữ liệu.

## 2. Hợp đồng DocumentReader của Spring AI

Spring AI định nghĩa `DocumentReader` trong package:

```java
org.springframework.ai.document.DocumentReader
```

Interface này mở rộng `Supplier<List<Document>>`, cung cấp `get()` và phương thức `read()` mặc định. Có thể viết code ingestion dựa trên interface thay vì phụ thuộc vào một reader cụ thể:

```java
DocumentReader reader = createReader(resource);
List<Document> documents = reader.read();
```

Các reader thường gặp:

| Reader | Nguồn | Đơn vị đầu ra thường gặp |
|---|---|---|
| `TextReader` | TXT/plain text | Một `Document` cho toàn bộ file |
| `JsonReader` | JSON | Các `Document` từ nội dung hoặc các phần tử được chọn |
| `PagePdfDocumentReader` | PDF | Một `Document` cho mỗi trang hoặc nhóm trang |
| `ParagraphPdfDocumentReader` | PDF | `Document` theo cấu trúc đoạn mà reader nhận diện |
| `TikaDocumentReader` | DOC/DOCX, PPT/PPTX, PDF, HTML và định dạng Tika hỗ trợ | Text trích xuất từ tài liệu |
| `MarkdownDocumentReader` | Markdown | Các phần nội dung theo cấu hình reader |
| `JsoupDocumentReader` | HTML | Nội dung trích xuất từ DOM |

Đừng giả định mọi reader tạo cùng số lượng `Document` hoặc giữ cùng loại metadata. Ví dụ, `TextReader` thường tạo một `Document` cho file text; `PagePdfDocumentReader` có thể tạo nhiều `Document` gắn với trang; `JsonReader` có thể tạo các document từ những key được chọn. Test phải phản ánh hợp đồng của reader và cấu hình đang sử dụng.

## 3. Xác định tiêu chí kiểm thử trước khi viết test

Một reader có thể không ném exception nhưng vẫn tạo dữ liệu sai. Vì vậy, chỉ kiểm tra `documents` không rỗng là chưa đủ.

| Nhóm kiểm tra | Điều cần xác nhận | Ví dụ lỗi cần bắt |
|---|---|---|
| Số lượng | Số `Document` đúng theo cấu trúc và cấu hình | JSON array bị đọc thành một đoạn không mong muốn |
| Nội dung | Các trường, câu, bảng hoặc đoạn quan trọng có mặt | Reader bỏ mất field `description` |
| Cấu trúc | Ranh giới record, trang, heading hoặc block được giữ | Hai bản ghi JSON bị dính vào nhau |
| Metadata | Source ID, filename, page, section và loại file đúng | Chunk không còn locator trang |
| Thứ tự | Các record hoặc trang giữ đúng trình tự | Trang 3 đứng trước trang 2 |
| Encoding | Ký tự được giải mã đúng | Tiếng Việt thành `Tiáº¿ng Viá»‡t` hoặc ký tự thay thế |
| Lỗi đầu vào | File hỏng được phát hiện hoặc cách ly theo policy | JSON thiếu dấu ngoặc vẫn được nạp âm thầm |
| Giới hạn | File quá lớn hoặc có cấu trúc bất thường được kiểm soát | Tài liệu gây tăng heap đột biến |

Nên chọn một số assertion cho nội dung nghiệp vụ quan trọng thay vì so sánh toàn bộ text tuyệt đối. Parser có thể thay đổi khoảng trắng hoặc xuống dòng giữa các phiên bản thư viện. Tuy nhiên, các trường định danh, con số, phủ định, thời hạn và locator phải được kiểm tra chính xác.

## 4. Tổ chức fixture cho reader test

Đặt các file mẫu trong `src/test/resources`, phân loại theo reader và mục tiêu:

```text
src/test/resources/reader-fixtures/
├── json/
│   ├── products-valid.json
│   ├── nested-records.json
│   ├── malformed.json
│   └── empty-array.json
├── text/
│   ├── vietnamese-utf8.txt
│   ├── vietnamese-windows-1258.txt
│   ├── utf8-bom.txt
│   └── malformed-utf8.bin
├── pdf/
│   ├── two-pages.pdf
│   ├── table-and-paragraphs.pdf
│   └── scanned-image-only.pdf
├── html/
│   ├── article-with-headings.html
│   └── malformed-fragment.html
└── markdown/
    └── handbook-sections.md
```

Fixture nên nhỏ, có giấy phép sử dụng phù hợp và chứa dữ kiện đã biết trước. Không dùng tài liệu production có dữ liệu cá nhân hoặc bí mật. Với PDF, tạo một fixture có nội dung riêng ở từng trang để kiểm tra page metadata. Với JSON, tạo nhiều record có ID khác nhau và trường nested để phát hiện lỗi mapping.

Đặt tên fixture mô tả mục tiêu test. Không dùng một file “sample.pdf” cho mọi test vì người đọc khó biết nó được tạo để kiểm tra điều gì và thay đổi fixture có thể làm nhiều test thất bại cùng lúc.

## 5. Kiểm thử TextReader với UTF-8

`TextReader` đọc nội dung từ Spring `Resource`. Charset mặc định là UTF-8; có thể chỉ định rõ charset bằng `setCharset(Charset)`. Reader cũng thêm metadata về charset và source, đồng thời cho phép bổ sung metadata qua `getCustomMetadata()`.

Ví dụ kiểm thử file UTF-8 tiếng Việt:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.nio.charset.StandardCharsets;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.reader.TextReader;
import org.springframework.core.io.ClassPathResource;

class TextReaderTest {

    @Test
    void readsVietnameseUtf8Text() {
        TextReader reader = new TextReader(
            new ClassPathResource("reader-fixtures/text/vietnamese-utf8.txt")
        );
        reader.setCharset(StandardCharsets.UTF_8);
        reader.getCustomMetadata().put("sourceId", "handbook-vi");

        List<Document> documents = reader.read();

        assertThat(documents).hasSize(1);
        Document document = documents.getFirst();
        assertThat(document.getText())
            .contains("Quy trình kiểm soát truy cập")
            .contains("phê duyệt")
            .contains("thời hạn 4 giờ làm việc");
        assertThat(document.getMetadata())
            .containsEntry("sourceId", "handbook-vi")
            .containsEntry("charset", "UTF-8");
    }
}
```

`getFirst()` yêu cầu Java 21 trở lên. Nếu dự án dùng Java thấp hơn, thay bằng `documents.get(0)`. Các chuỗi trong assertion phải thực sự xuất hiện trong fixture. Test này xác nhận reader không làm hỏng những từ tiếng Việt có dấu và metadata charset được gắn đúng.

Nên có cả test cho charset mặc định và test chỉ định charset tường minh. Nếu production luôn nhận file UTF-8, việc đặt charset rõ ràng giúp tránh phụ thuộc cấu hình máy chạy hoặc charset mặc định của JVM.

## 6. Kiểm thử charset legacy và dữ liệu sai encoding

Một file có byte hợp lệ nhưng không được mã hóa bằng charset mà reader đang dùng có thể tạo ra mojibake: văn bản nhìn thấy được nhưng ký tự sai. Đây là lỗi nguy hiểm vì pipeline vẫn có thể tạo embedding và index dữ liệu sai mà không phát hiện.

Ví dụ, file được tạo bằng Windows-1258 nhưng lại đọc bằng UTF-8. Ứng dụng cần biết charset từ metadata upload, manifest hoặc hợp đồng nguồn. Không nên thử nhiều charset rồi chọn kết quả “trông có vẻ đúng” mà không có quy tắc.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.nio.charset.Charset;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.reader.TextReader;
import org.springframework.core.io.ClassPathResource;

@Test
void readsLegacyTextWhenCharsetIsDeclared() {
    TextReader reader = new TextReader(
        new ClassPathResource("reader-fixtures/text/vietnamese-windows-1258.txt")
    );
    reader.setCharset(Charset.forName("windows-1258"));

    List<Document> documents = reader.read();

    assertThat(documents).hasSize(1);
    assertThat(documents.get(0).getText())
        .contains("Quy trình")
        .contains("phê duyệt");
}
```

Charset `windows-1258` chỉ là ví dụ cho một nguồn legacy. Chỉ chọn nó khi hệ thống nguồn xác nhận encoding đó. Không thể giải quyết các bảng mã tiếng Việt như TCVN3 hoặc VNI chỉ bằng cách đổi sang Windows-1258; có thể cần charset provider hoặc bộ chuyển mã chuyên biệt.

### 6.1. Phát hiện byte UTF-8 không hợp lệ bằng decoder strict

`TextReader.setCharset(...)` cho phép chọn charset, nhưng không cung cấp API cấu hình `CodingErrorAction` cho decoder. Nếu yêu cầu ingestion phải từ chối byte không hợp lệ thay vì âm thầm thay thế hoặc bỏ qua, hãy kiểm tra byte bằng decoder strict trước khi đưa resource cho reader.

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] bytes)
        throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(bytes))
        .toString();
}
```

Test với một chuỗi byte UTF-8 bị cắt giữa ký tự nhiều byte:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;

@Test
void rejectsMalformedUtf8Bytes() {
    byte[] malformed = {
        (byte) 0x54, (byte) 0x69, (byte) 0xE1,
        (byte) 0xBA
    };

    assertThatThrownBy(() -> decodeUtf8Strict(malformed))
        .isInstanceOf(CharacterCodingException.class);
}
```

`CodingErrorAction.REPORT` làm decoder báo lỗi khi gặp malformed hoặc unmappable input. Hai hành vi khác cần biết là `REPLACE` (thay bằng ký tự thay thế) và `IGNORE` (bỏ byte lỗi). Trong ingestion dữ liệu nghiệp vụ, `IGNORE` có thể làm mất số liệu hoặc ký tự phủ định mà không để lại dấu vết; nếu dùng `REPLACE`, cần phát hiện và cách ly tài liệu có ký tự `U+FFFD` theo chính sách.

### 6.2. Không nhầm lỗi encoding với lỗi charset declaration

Ba trường hợp cần phân biệt:

| Trường hợp | Mô tả | Cách xử lý |
|---|---|---|
| Byte sequence malformed | Byte không hợp lệ theo charset được khai báo | Strict decoder báo lỗi; cách ly hoặc từ chối |
| Charset mismatch | Byte hợp lệ theo một charset khác nhưng bị đọc bằng charset sai | Xác minh charset nguồn, đọc lại với charset đúng |
| Unicode normalization khác nhau | Hai chuỗi hiển thị giống nhau nhưng code point khác nhau | Chuẩn hóa theo policy, giữ bản gốc nếu cần đối soát |

Không phải mọi chuỗi mojibake đều tạo exception. Một chuỗi byte có thể hợp lệ về mặt UTF-8 nhưng vẫn không phải encoding ban đầu của file. Do đó, strict decoding chỉ phát hiện byte sai cấu trúc, không tự phát hiện mọi trường hợp chọn nhầm charset.

## 7. Kiểm thử BOM và Unicode normalization

Một số file UTF-8 có BOM ở đầu file (`EF BB BF`). BOM có thể xuất hiện như ký tự `U+FEFF` ở đầu nội dung tùy reader/parser. Hãy xác định policy của ứng dụng: giữ nguyên, loại bỏ ở ranh giới ingestion hoặc để parser xử lý. Test cần ghi rõ policy đó thay vì giả định reader nào cũng loại BOM.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;
import org.springframework.ai.reader.TextReader;
import org.springframework.core.io.ClassPathResource;

@Test
void appliesBomPolicyToTextContent() {
    TextReader reader = new TextReader(
        new ClassPathResource("reader-fixtures/text/utf8-bom.txt")
    );
    reader.setCharset(StandardCharsets.UTF_8);

    String text = reader.read().get(0).getText();

    // Ví dụ policy của ứng dụng: bỏ BOM nếu xuất hiện ở đầu nội dung.
    String normalized = text.startsWith("\uFEFF")
        ? text.substring(1)
        : text;

    assertThat(normalized).startsWith("Tài liệu hướng dẫn");
}
```

Unicode có thể biểu diễn cùng một ký tự nhìn thấy bằng một code point dựng sẵn hoặc một chuỗi base character cộng combining mark. Ví dụ, tiếng Việt có dấu có thể xuất hiện ở dạng NFC hoặc NFD. Nếu pipeline cần so khớp chuỗi, deduplicate hoặc exact term search, hãy thống nhất normalization form.

```java
import java.text.Normalizer;

String nfc = Normalizer.normalize(text, Normalizer.Form.NFC);
```

Không nên xóa dấu hoặc thay đổi text gốc chỉ để làm retrieval dễ hơn. Có thể lưu bản gốc để hiển thị/citation và một trường normalized riêng để tìm kiếm. Test nên xác nhận cả nội dung hiển thị lẫn dạng normalized theo policy.

## 8. Kiểm thử JsonReader với tài liệu có cấu trúc

`JsonReader` đọc JSON và chuyển thành danh sách `Document`. Có thể chỉ định các key cần dùng làm text content bằng constructor `JsonReader(Resource, String... jsonKeysToUse)`. API `get(String pointer)` hỗ trợ JSON Pointer để đọc một phần cấu trúc JSON.

Fixture `products-valid.json`:

```json
[
  {
    "id": "P-100",
    "title": "Bộ điều khiển truy cập",
    "description": "Quản lý yêu cầu cấp quyền và phê duyệt.",
    "content": "Quản trị viên phê duyệt quyền production.",
    "internalNote": "Không đưa trường này vào nội dung tìm kiếm."
  },
  {
    "id": "P-200",
    "title": "Nhật ký kiểm toán",
    "description": "Ghi nhận thay đổi quyền truy cập.",
    "content": "Lưu actor, thời điểm và kết quả thao tác.",
    "internalNote": "Chỉ dùng nội bộ."
  }
]
```

Test chỉ chọn các key nghiệp vụ cần lập chỉ mục:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.reader.JsonReader;
import org.springframework.core.io.ClassPathResource;

@Test
void extractsSelectedJsonFieldsIntoDocuments() {
    JsonReader reader = new JsonReader(
        new ClassPathResource("reader-fixtures/json/products-valid.json"),
        "title", "description", "content"
    );

    List<Document> documents = reader.read();

    assertThat(documents).hasSize(2);
    assertThat(documents.get(0).getText())
        .contains("Bộ điều khiển truy cập")
        .contains("Quản lý yêu cầu cấp quyền")
        .contains("Quản trị viên phê duyệt");
    assertThat(documents.get(1).getText())
        .contains("Nhật ký kiểm toán")
        .contains("actor, thời điểm và kết quả thao tác");
    assertThat(documents.stream().map(Document::getText).toList())
        .noneMatch(text -> text.contains("Chỉ dùng nội bộ"));
}
```

Assertion cuối kiểm tra nội dung nhạy cảm không bị đưa vào text. Nếu cần giữ `id` JSON làm metadata `sourceId` hoặc `recordId`, hãy cấu hình `JsonMetadataGenerator` phù hợp hoặc viết adapter sau reader. Không giả định `JsonReader` tự ánh xạ mọi field JSON thành metadata theo tên mong muốn.

### 8.1. Kiểm thử JSON Pointer

Với JSON lồng nhau, có thể kiểm tra riêng một nhánh bằng JSON Pointer:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.reader.JsonReader;
import org.springframework.core.io.ClassPathResource;

@Test
void readsOnlyTheRequestedJsonPointer() {
    JsonReader reader = new JsonReader(
        new ClassPathResource("reader-fixtures/json/nested-records.json"),
        "title", "body"
    );

    List<Document> documents = reader.get("/departments/security/0");

    assertThat(documents).isNotEmpty();
    assertThat(documents.get(0).getText())
        .contains("Security review");
}
```

JSON Pointer dùng cú pháp `/` để định vị phần tử theo RFC 6901. Nếu pointer không hợp lệ hoặc không tìm thấy cấu trúc cần thiết, test cần xác nhận hành vi của phiên bản `JsonReader` đang dùng; không nên lặng lẽ chuyển sang đọc toàn bộ file vì có thể đưa dữ liệu ngoài phạm vi vào index.

### 8.2. Kiểm thử JSON sai cấu trúc

Các fixture lỗi nên bao gồm dấu phẩy thừa, dấu ngoặc thiếu, kiểu dữ liệu sai ở vị trí bắt buộc hoặc file rỗng. Ví dụ:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.ai.reader.JsonReader;
import org.springframework.core.io.ClassPathResource;

@Test
void rejectsMalformedJson() {
    JsonReader reader = new JsonReader(
        new ClassPathResource("reader-fixtures/json/malformed.json"),
        "title", "content"
    );

    assertThatThrownBy(reader::read)
        .isInstanceOf(RuntimeException.class);
}
```

Không phụ thuộc vào lớp exception cụ thể nếu API reader không cam kết loại exception ổn định. Có thể kiểm tra nguyên nhân gốc trong test adapter của ứng dụng, đồng thời xác nhận file lỗi được ghi nhận và không được đưa vào vector store.

## 9. Kiểm thử PDF reader và metadata trang

`PagePdfDocumentReader` dùng PDFBox để đọc PDF và tạo `Document` theo trang hoặc nhóm trang. Cấu hình `PdfDocumentReaderConfig` cho phép chọn `pagesPerDocument`, lề trên/dưới và formatter text trích xuất.

Ví dụ cấu hình một `Document` cho mỗi trang:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.pdf.PagePdfDocumentReader;
import org.springframework.ai.reader.pdf.config.PdfDocumentReaderConfig;
import org.springframework.core.io.ClassPathResource;

PagePdfDocumentReader reader = new PagePdfDocumentReader(
    new ClassPathResource("reader-fixtures/pdf/two-pages.pdf"),
    PdfDocumentReaderConfig.builder()
        .withPagesPerDocument(1)
        .build()
);

List<Document> documents = reader.read();
```

Test nên xác nhận:

- Số `Document` bằng số trang có nội dung theo fixture và cấu hình.
- Text của trang 1 không bị trộn với marker riêng của trang 2.
- Metadata start/end page phản ánh đúng trang nguồn.
- Thứ tự `Document` theo thứ tự trang.
- Ký tự tiếng Việt, ký hiệu và số liệu trong PDF được trích xuất đúng.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.reader.pdf.PagePdfDocumentReader;
import org.springframework.ai.reader.pdf.config.PdfDocumentReaderConfig;
import org.springframework.core.io.ClassPathResource;

@Test
void preservesPdfPageBoundariesAndMetadata() {
    PagePdfDocumentReader reader = new PagePdfDocumentReader(
        new ClassPathResource("reader-fixtures/pdf/two-pages.pdf"),
        PdfDocumentReaderConfig.builder()
            .withPagesPerDocument(1)
            .build()
    );

    List<Document> documents = reader.read();

    assertThat(documents).hasSize(2);
    assertThat(documents.get(0).getText()).contains("PAGE_ONE_MARKER");
    assertThat(documents.get(0).getText()).doesNotContain("PAGE_TWO_MARKER");
    assertThat(documents.get(1).getText()).contains("PAGE_TWO_MARKER");
    assertThat(documents.get(0).getMetadata())
        .containsEntry(PagePdfDocumentReader.METADATA_START_PAGE_NUMBER, 1)
        .containsEntry(PagePdfDocumentReader.METADATA_END_PAGE_NUMBER, 1);
}
```

Kiểu số trong metadata cần được xác nhận theo adapter và phiên bản thư viện. Nếu backend hoặc reader trả `Integer`/`Long` khác nhau, test có thể kiểm tra `Number.intValue()` thay vì phụ thuộc kiểu boxed cụ thể. Với `pagesPerDocument > 1`, hãy kiểm tra cả start page và end page.

PDF có thể chứa text layer, bảng, hình ảnh hoặc chỉ là ảnh scan. `PagePdfDocumentReader` không tự đảm bảo OCR cho mọi PDF scan. Nếu fixture scan không có text layer, kết quả rỗng có thể là hành vi dự kiến; pipeline cần phát hiện và chuyển sang OCR reader/service phù hợp. Đừng coi một danh sách `Document` không rỗng là bằng chứng PDF đã được đọc đầy đủ.

## 10. Kiểm thử TikaDocumentReader và giới hạn kích thước

`TikaDocumentReader` dùng Apache Tika để trích xuất text từ nhiều định dạng như PDF, DOC/DOCX, PPT/PPTX và HTML. Reader này trả text trích xuất trong `Document`; nếu cần cách chia theo trang hoặc đoạn cho PDF, dùng reader PDF chuyên biệt.

Với Tika, test nên tập trung vào nội dung cần giữ và metadata nguồn, không so sánh toàn bộ text byte-for-byte. Parser có thể thay đổi khoảng trắng, thứ tự một số phần tử hoặc cách biểu diễn bảng giữa các định dạng và phiên bản.

Các trường hợp nên có:

- DOCX có heading, paragraph, bảng và hyperlink.
- PPTX có nhiều slide, title và bullet.
- HTML có navigation, footer và phần nội dung chính.
- File có nội dung vượt giới hạn ký tự trích xuất.
- File hỏng hoặc MIME không khớp extension.

Tài liệu Spring AI hiện hành đặt giới hạn ký tự trích xuất mặc định cho Tika để tránh một file tạo ra lượng text quá lớn trong heap; cần kiểm tra hằng số và constructor của release train đang dùng trước khi tùy chỉnh. Giới hạn text trích xuất không thay thế giới hạn kích thước byte upload. Với file không tin cậy, cần giới hạn cả input bytes, thời gian xử lý và tài nguyên parser.

## 11. Kiểm thử HTML và Markdown có cấu trúc

Reader cho HTML/Markdown cần được kiểm thử theo cấu trúc nội dung, không chỉ theo số ký tự.

Với HTML:

- Kiểm tra title và nội dung chính được giữ.
- Xác nhận navigation, cookie banner và footer không bị đưa vào context nếu selector loại chúng.
- Kiểm tra heading, link và anchor cần cho citations.
- Kiểm tra entity HTML, ký tự Unicode và nội dung script/style.

Với Markdown:

- Kiểm tra heading hierarchy và section boundary.
- Kiểm tra code block, blockquote, list và bảng.
- Xác nhận cấu hình reader về việc giữ/bỏ code block hoặc blockquote.
- Đảm bảo code không bị nối vào paragraph khiến nội dung mất ý nghĩa.

Nếu ứng dụng dùng `JsoupDocumentReader` hoặc `MarkdownDocumentReader`, hãy tạo fixture có cấu trúc riêng và kiểm tra đúng cấu hình constructor/builder của phiên bản Spring AI. Không giả định reader tự động bảo toàn mọi anchor hoặc định dạng gốc.

## 12. Chuẩn hóa text sau reader

Reader nên chịu trách nhiệm trích xuất. Các bước chuẩn hóa nên được tách thành transformer riêng để dễ kiểm thử và tránh thay đổi dữ liệu gốc ngoài ý muốn.

Một pipeline normalization có thể gồm:

1. Chuẩn hóa line ending `CRLF`/`CR` thành `LF` nếu cần.
2. Loại BOM ở đầu nội dung theo policy.
3. Chuẩn hóa Unicode NFC cho trường tìm kiếm nếu policy yêu cầu.
4. Loại ký tự điều khiển không hợp lệ nhưng giữ tab/newline có ý nghĩa.
5. Chuẩn hóa khoảng trắng liên tiếp mà không xóa ranh giới heading hoặc paragraph.
6. Kiểm tra chuỗi replacement character `U+FFFD`.
7. Giữ bản gốc hoặc content hash để đối soát khi có tranh chấp.

Không nên xóa mọi dấu câu hoặc xuống dòng. Trong tài liệu kỹ thuật, `.` trong version, `:` trong mã lỗi, dấu `-` trong identifier và dấu xuống dòng trong code có ý nghĩa. Với bảng, thứ tự cột và hàng cần được giữ bằng cấu trúc hoặc delimiter rõ ràng.

## 13. Kiểm thử reader thông qua một ingestion service

Trong ứng dụng, reader thường được chọn dựa trên loại file. Nên bọc việc chọn reader trong một service để có thể test policy MIME, charset và lỗi trước khi chạy parser.

```java
public interface ReaderFactory {
    DocumentReader create(Resource resource, IngestionDescriptor descriptor);
}

public record IngestionDescriptor(
    String filename,
    String mediaType,
    Charset charset,
    long contentLength
) {}
```

Test service có thể mock `ReaderFactory` để kiểm tra orchestration, đồng thời dùng reader thật trong test tích hợp:

```java
@Test
void doesNotIndexWhenReaderFails() {
    DocumentReader reader = () -> {
        throw new IllegalStateException("Malformed source document");
    };

    when(readerFactory.create(resource, descriptor)).thenReturn(reader);

    assertThatThrownBy(() -> ingestionService.ingest(resource, descriptor))
        .isInstanceOf(DocumentIngestionException.class);

    verifyNoInteractions(vectorStore);
}
```

Đoạn test dùng Mockito để xác nhận reader lỗi thì vector store không nhận tài liệu. `DocumentIngestionException`, `IngestionService` và `ReaderFactory` là abstraction của ứng dụng, không phải API Spring AI. Trong thực tế, cần ghi trạng thái ingestion là thất bại hoặc cách ly, để job retry không tạo bản ghi một phần.

## 14. Kiểm thử an toàn khi chọn Resource và parser

Spring AI readers thường nhận Spring `Resource`. Không nên tạo reader trực tiếp từ URL do người dùng gửi mà không kiểm soát. Việc đó có thể mở đường dẫn nội bộ, metadata endpoint hoặc tài nguyên ngoài dự kiến.

Các kiểm thử bảo mật cần bao gồm:

- Chỉ chấp nhận scheme và storage location đã được cho phép.
- Không cho client tự truyền `file://`, `http://localhost` hoặc URL nội bộ để reader truy cập.
- Chuẩn hóa và kiểm tra đường dẫn file, chống path traversal.
- Giới hạn kích thước upload, số trang, số slide, số record và số ký tự trích xuất.
- Giới hạn timeout và concurrency của parser.
- Cách ly file có MIME không khớp, cấu trúc bất thường hoặc tỷ lệ giải nén quá lớn.
- Không ghi nội dung tài liệu nhạy cảm vào log khi parser thất bại.
- Không đưa file lỗi hoặc chỉ đọc được một phần vào vector store như thể đã ingest thành công.

Reader test có thể dùng mock Resource để xác nhận service chỉ mở resource đã được kiểm tra. Integration test cần chạy với file thực để xác nhận parser xử lý nội dung đúng.

## 15. Ma trận kiểm thử theo loại reader

| Reader | Positive fixtures | Negative fixtures | Assertions quan trọng |
|---|---|---|---|
| `TextReader` | UTF-8 tiếng Việt, charset legacy khai báo | Byte malformed, charset sai, BOM | Text, charset metadata, source, replacement character |
| `JsonReader` | Array, object lồng nhau, selected keys, JSON Pointer | JSON hỏng, pointer sai, file rỗng | Số Document, field text, không lộ field không được chọn |
| `PagePdfDocumentReader` | PDF nhiều trang, có bảng và paragraph | PDF hỏng, PDF scan không text layer | Page count, start/end page, text marker, thứ tự |
| `TikaDocumentReader` | DOCX/PPTX/HTML/PDF | MIME mismatch, file hỏng, text quá lớn | Nội dung cần thiết, metadata source, giới hạn tài nguyên |
| `JsoupDocumentReader` | HTML có main content, headings, links | HTML rỗng, selector không khớp | Nội dung chính, loại navigation/footer, anchor cần thiết |
| `MarkdownDocumentReader` | Heading, list, code, blockquote | Markdown rỗng hoặc cấu trúc không đóng | Section, code block, thứ tự và cấu hình reader |

Mỗi test nên có tên mô tả hành vi kỳ vọng. Tránh một test lớn gọi tất cả reader rồi chỉ assert tổng số `Document`, vì test đó khó xác định reader nào gây lỗi.

## 16. Test tính ổn định và regression

Parser hoặc phiên bản dependency mới có thể thay đổi cách trích xuất. Một bộ regression nhỏ giúp phát hiện thay đổi ngoài dự kiến trước khi cập nhật production.

Với mỗi fixture quan trọng, lưu một manifest kỳ vọng:

```json
{
  "fixture": "two-pages.pdf",
  "reader": "PagePdfDocumentReader",
  "expectedDocuments": 2,
  "requiredTextMarkers": ["PAGE_ONE_MARKER", "PAGE_TWO_MARKER"],
  "expectedPageRanges": [[1, 1], [2, 2]],
  "requiredMetadata": ["source", "startPage", "endPage"]
}
```

Manifest trên chỉ minh họa schema test của ứng dụng; tên metadata thật cần dùng hằng số/API của reader. Không nên snapshot toàn bộ text của tài liệu dài nếu một thay đổi whitespace nhỏ làm test thất bại mà không ảnh hưởng nội dung. Thay vào đó, kiểm tra marker, field quan trọng, cấu trúc, metadata và một số đoạn chuẩn hóa.

Khi nâng phiên bản Spring AI, Tika, PDFBox hoặc Jackson:

1. Chạy lại bộ fixture chuẩn trên phiên bản cũ và mới.
2. So sánh số lượng Document, nội dung marker, metadata và locator.
3. Xem xét khác biệt whitespace/formatting riêng biệt với khác biệt dữ kiện.
4. Kiểm tra encoding và parser exception behavior.
5. Chỉ cập nhật baseline sau khi xác minh khác biệt là chấp nhận được.

## 17. Đo lường chất lượng reader

Ngoài pass/fail của unit test, ingestion pipeline có thể theo dõi:

| Metric | Ý nghĩa |
|---|---|
| `reader_success_rate` | Tỷ lệ file đọc thành công |
| `reader_empty_output_rate` | Tỷ lệ file hợp lệ nhưng không có text output |
| `reader_document_count` | Số Document tạo ra trên mỗi file |
| `reader_extracted_chars` | Số ký tự được trích xuất |
| `reader_replacement_char_count` | Số ký tự `U+FFFD` trong output |
| `reader_parse_latency` | Thời gian parse theo loại file và kích thước |
| `reader_failure_by_reason` | Lỗi theo encoding, malformed structure, timeout, unsupported type |
| `reader_metadata_coverage` | Tỷ lệ Document có source/page/section metadata cần thiết |
| `reader_content_marker_coverage` | Tỷ lệ fixture hoặc tài liệu có các marker quan trọng sau parse |

Không ghi toàn bộ text vào telemetry. Có thể log hash, source ID, MIME, byte size, parser version, charset được khai báo, số ký tự và mã lỗi. Với tài liệu nhạy cảm, cần kiểm soát quyền truy cập log và retention.

## 18. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tiếng Việt thành mojibake | Đọc bằng charset không đúng | Lấy charset từ nguồn, đặt `TextReader.setCharset`, kiểm thử fixture encoding |
| Xuất hiện `�` trong nội dung | Decoder thay byte lỗi bằng replacement character | Strict decode trước ingestion hoặc cách ly output có `U+FFFD` |
| Text rỗng từ PDF | PDF scan không có text layer hoặc parser không trích được | Phát hiện empty output và chuyển sang OCR phù hợp |
| JSON tạo ít Document hơn dự kiến | Cấu trúc JSON hoặc key selection không đúng | Kiểm tra fixture, `jsonKeysToUse` và JSON Pointer |
| Trường nhạy cảm xuất hiện trong Document | Reader lấy quá nhiều key hoặc mapping chưa lọc | Chọn key rõ ràng, lọc field trước khi index |
| Mất số trang sau PDF reader | Metadata bị bỏ khi tạo Document mới hoặc adapter không giữ metadata | Kiểm tra metadata ngay sau reader và qua từng bước transform |
| Kết quả thay đổi sau nâng parser | Version parser/analyzer thay đổi | Chạy regression fixtures và phân loại khác biệt |
| File lớn gây OOM | Không giới hạn byte input hoặc extracted characters | Đặt giới hạn upload, parser output, timeout và concurrency |
| URL ngoài được reader truy cập | Dùng trực tiếp URL do client cung cấp | Resolve resource từ storage nội bộ đã kiểm tra |
| File lỗi vẫn vào vector store | Exception bị nuốt hoặc ingestion không có trạng thái giao dịch | Fail pipeline, quarantine và chỉ commit khi toàn bộ bước đọc thành công |

## 19. Quy trình triển khai bộ kiểm thử reader

1. Liệt kê các loại nguồn và reader đang dùng trong ingestion.
2. Xác định đơn vị đầu ra, metadata và locator mong đợi của từng reader.
3. Tạo fixture nhỏ có cấu trúc và dữ kiện đã biết trước.
4. Viết positive test cho nội dung, số Document, thứ tự và metadata.
5. Viết negative test cho file hỏng, cấu trúc sai, charset sai và byte malformed.
6. Dùng decoder strict nếu policy yêu cầu từ chối malformed input; không phụ thuộc vào hành vi thay thế mặc định.
7. Kiểm thử Unicode BOM, NFC/NFD và ký tự tiếng Việt nhiều byte.
8. Kiểm tra ranh giới trang PDF, JSON record, heading HTML/Markdown và field được phép index.
9. Kiểm thử orchestration: reader lỗi thì không ghi dữ liệu một phần vào vector store.
10. Giới hạn kích thước, thời gian parse và resource location cho file không tin cậy.
11. Lưu baseline regression và chạy lại khi nâng Spring AI/parser dependency.
12. Theo dõi parse success, empty output, replacement character, metadata coverage và latency.

## 20. Checklist trước khi đưa reader vào production

- [ ] Có fixture đại diện cho từng loại file được hỗ trợ.
- [ ] Có test nội dung tiếng Việt UTF-8 và charset legacy nếu nguồn thực tế dùng.
- [ ] Có test byte malformed và policy reject/replace/quarantine rõ ràng.
- [ ] Có test BOM và Unicode normalization.
- [ ] Có test JSON lồng nhau, selected keys và malformed JSON.
- [ ] Có test PDF nhiều trang, metadata trang và PDF scan.
- [ ] Có test DOCX/PPTX/HTML/Markdown nếu hệ thống nhận các loại đó.
- [ ] Có test metadata source, page, section và locator sau reader.
- [ ] Có test reader failure không ghi một phần vào vector store.
- [ ] Có giới hạn byte input, text output, timeout và concurrency.
- [ ] Không cho phép resource URL tùy ý từ người dùng.
- [ ] Có regression test khi nâng Spring AI và parser dependency.
- [ ] Có telemetry không làm lộ nội dung tài liệu nhạy cảm.

Kiểm thử reader là bước bảo vệ chất lượng dữ liệu đầu vào của RAG. Với Spring AI, `DocumentReader` tạo điểm tích hợp chung, còn `TextReader`, `JsonReader`, PDF readers và `TikaDocumentReader` có cách tạo `Document` và metadata riêng. Một bộ fixture có cấu trúc, test encoding strict, kiểm tra locator và negative test cho file lỗi giúp phát hiện dữ liệu bị mất hoặc biến dạng trước khi embedding và indexing. Khi reader chỉ đưa dữ liệu đã được xác minh vào pipeline, chất lượng retrieval và citations ở các bước sau mới có nền tảng đáng tin cậy.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — Document Readers](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI 2.1.0 — JSON and Text Document Readers](https://docs.spring.io/spring-ai/reference/integrations/document-readers/json-text.html)
- [Spring AI 2.1.0 — PDF Document Readers](https://docs.spring.io/spring-ai/reference/integrations/document-readers/pdf.html)
- [Spring AI API — DocumentReader](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/DocumentReader.html)
- [Spring AI API — JsonReader](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/reader/JsonReader.html)
- [Spring AI API — TextReader](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/reader/TextReader.html)
- [Java API — CharsetDecoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/CharsetDecoder.html)
