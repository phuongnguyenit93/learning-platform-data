# Bổ sung metadata nguồn và kiểm tra chất lượng trước khi ghi

Một vector được tạo từ một đoạn văn bản chỉ hữu ích khi ứng dụng biết đoạn đó đến từ đâu, thuộc phiên bản tài liệu nào và có đủ chất lượng để đưa vào kho tìm kiếm hay không. Nếu chỉ lưu nội dung cùng vector, hệ thống sẽ khó trích dẫn nguồn, cập nhật tài liệu, xóa dữ liệu cũ, giới hạn kết quả theo tenant hoặc điều tra vì sao một đoạn bị thiếu.

Trong Spring AI, **Document** đóng gói nội dung văn bản và metadata; **EmbeddingModel** tạo vector từ nội dung; **VectorStore** lưu và truy xuất tài liệu theo mức tương đồng. Metadata nguồn giúp quản lý và truy vết từng chunk. Các bước kiểm tra chất lượng trước khi ghi giúp ngăn dữ liệu rỗng, sai định dạng, thiếu nguồn, trùng lặp hoặc vượt giới hạn token đi vào kho vector.

Bài học này tập trung vào hai việc cần thực hiện trước lệnh ghi: xây dựng metadata có cấu trúc cho nguồn và chunk, sau đó xác nhận nội dung cùng metadata đáp ứng các điều kiện chất lượng của ứng dụng.

## 1. Vì sao cần metadata nguồn?

Khi một tài liệu được chia thành nhiều chunk, mỗi chunk trở thành một đơn vị có thể được tìm thấy độc lập. Kết quả tìm kiếm cần trả lời được những câu hỏi:

- Chunk này đến từ file, URL, bản ghi hay hệ thống nào?
- Nó nằm ở trang, mục, dòng hoặc vị trí nào trong nguồn?
- Tài liệu thuộc tenant hoặc phạm vi truy cập nào?
- Nguồn đã được cập nhật phiên bản nào?
- Chunk được tạo bởi phiên bản parser và quy tắc chunking nào?
- Khi nguồn thay đổi, cần cập nhật hoặc xóa những vector nào?

Metadata nguồn cung cấp câu trả lời cho những câu hỏi đó. Khi RAG trả lời người dùng, ứng dụng có thể dùng metadata để hiển thị tên tài liệu, liên kết nguồn, số trang hoặc mục liên quan. Khi tài liệu thay đổi, định danh và phiên bản giúp xác định các chunk cần thay thế.

Metadata cũng hỗ trợ lọc kết quả. Ví dụ, một truy vấn có thể chỉ tìm trong tài liệu chính sách tiếng Việt của tenant hiện tại. Điều kiện lọc phải được tạo từ ngữ cảnh đã xác thực ở phía máy chủ; không dùng giá trị tenant hoặc quyền truy cập do người dùng tự khai báo làm căn cứ phân quyền.

## 2. Phân biệt metadata cấp nguồn và cấp chunk

Một tài liệu nguồn có thể tạo ra nhiều chunk. Một số thuộc tính giống nhau ở tất cả chunk, trong khi một số thuộc tính thay đổi theo vị trí của từng đoạn.

| Phạm vi | Trường thường gặp | Mục đích |
|---|---|---|
| Nguồn | sourceId, sourceType, sourceUri, title | Nhận diện và mở lại nguồn |
| Nguồn | sourceVersion, contentHash, updatedAt | Phát hiện thay đổi và quản lý phiên bản |
| Nguồn | tenantId, accessScope, documentType | Xác định phạm vi dữ liệu và điều kiện lọc |
| Nguồn | ingestedAt, parserVersion | Theo dõi lần nạp và công cụ trích xuất |
| Chunk | chunkId, chunkIndex | Định danh và xác định thứ tự chunk |
| Chunk | pageStart, pageEnd hoặc startLine, endLine | Truy vết vị trí trong nguồn |
| Chunk | startOffset, endOffset | Xác định đoạn ký tự trong văn bản chuẩn hóa |
| Chunk | headingPath, section | Giữ ngữ cảnh cấu trúc |
| Chunk | chunkerVersion, embeddingModel | Xác định cách tạo nội dung và vector |

Không phải mọi loại nguồn đều có trang hoặc dòng. Với Markdown, có thể lưu startLine và endLine; với PDF, thường có pageStart và pageEnd; với bản ghi cơ sở dữ liệu, có thể dùng recordId và trường định danh nghiệp vụ.

Nên dùng tên trường và kiểu dữ liệu nhất quán trong toàn pipeline. Nếu cùng một ý nghĩa nhưng nơi lưu sourceId, nơi lưu source_id, các bộ lọc, báo cáo và thao tác cập nhật sẽ khó duy trì.

## 3. Thiết kế schema metadata có chủ đích

Một schema tham khảo cho tài liệu hướng dẫn:

~~~json
{
  "sourceId": "spring-ai-guide",
  "sourceType": "markdown",
  "sourceUri": "docs/embedding-guide.md",
  "title": "Hướng dẫn EmbeddingModel",
  "sourceVersion": "v3",
  "contentHash": "sha256:...",
  "tenantId": "tenant-a",
  "documentType": "technical-guide",
  "language": "vi",
  "ingestedAt": "2026-11-28T08:30:00Z",
  "parserVersion": "markdown-parser-2",
  "chunkId": "spring-ai-guide-v3-0004",
  "chunkIndex": 4,
  "startLine": 42,
  "endLine": 58,
  "headingPath": "EmbeddingModel > Tạo vector",
  "chunkerVersion": "semantic-chunker-2",
  "embeddingModel": "configured-embedding-model"
}
~~~

Các giá trị trong ví dụ chỉ minh họa cấu trúc. Trong ứng dụng thật:

- **sourceId** phải ổn định qua các lần ingest của cùng một nguồn.
- **sourceUri** nên là đường dẫn hoặc định danh có thể truy vết, không chứa token, mật khẩu hoặc query string nhạy cảm.
- **sourceVersion** có thể là version nghiệp vụ, revision từ hệ thống nguồn hoặc mã phiên bản do pipeline quản lý.
- **contentHash** nên được tính từ nội dung nguồn đã chuẩn hóa theo quy tắc nhất quán, để nhận biết nội dung có thay đổi.
- **tenantId** và access scope phải đến từ nguồn tin cậy hoặc ngữ cảnh xác thực phía máy chủ.
- **ingestedAt** là thời điểm pipeline nạp dữ liệu, khác với updatedAt của nguồn.
- **chunkId** cần phân biệt từng chunk trong một phiên bản nguồn.

Chỉ lưu metadata thực sự cần cho truy xuất, phân quyền, vận hành hoặc kiểm toán. Metadata được lặp trên nhiều chunk sẽ làm tăng dung lượng lưu trữ. Không đưa toàn bộ văn bản nguồn, dữ liệu cá nhân không cần thiết, khóa API hoặc bí mật vận hành vào metadata.

## 4. Tạo metadata cho Document trong Spring AI

Spring AI dùng Document để kết hợp nội dung và metadata. Có thể tạo một Document sau khi pipeline đã trích xuất, chia chunk và xác định nguồn:

~~~java
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

String chunkId = "spring-ai-guide-v3-0004";
String chunkText = """
    EmbeddingModel tạo vector từ văn bản đầu vào.
    VectorStore lưu vector cùng nội dung và metadata để truy xuất.
    """;

Map<String, Object> metadata = new LinkedHashMap<>();
metadata.put("sourceId", "spring-ai-guide");
metadata.put("sourceType", "markdown");
metadata.put("sourceUri", "docs/embedding-guide.md");
metadata.put("title", "Hướng dẫn EmbeddingModel");
metadata.put("sourceVersion", "v3");
metadata.put("contentHash", "sha256:example-hash");
metadata.put("tenantId", "tenant-a");
metadata.put("language", "vi");
metadata.put("ingestedAt", Instant.now().toString());
metadata.put("chunkId", chunkId);
metadata.put("chunkIndex", 4);
metadata.put("startLine", 42);
metadata.put("endLine", 58);
metadata.put("headingPath", "EmbeddingModel > Tạo vector");
metadata.put("chunkerVersion", "semantic-chunker-2");

Document document = Document.builder()
    .id(chunkId)
    .text(chunkText)
    .metadata(metadata)
    .build();
~~~

Đây là ví dụ tạo Document cho một chunk Markdown. Các nguồn khác có thể dùng metadata vị trí tương ứng. Kiểm tra API Document của phiên bản Spring AI trong dự án nếu chữ ký builder hoặc kiểu dữ liệu metadata khác với ví dụ.

Metadata không tự động trở thành nội dung embedding. Nếu tiêu đề hoặc tên mục cần ảnh hưởng đến ý nghĩa vector, hãy ghép chúng vào chunkText trước khi tạo Document. Các trường như sourceUri, chunkIndex và ingestedAt thường chỉ cần phục vụ truy vết hoặc quản lý.

## 5. Kiểm tra metadata bắt buộc

Trước khi ghi, xác định trường nào bắt buộc cho từng loại nguồn. Ví dụ:

| Trường | Markdown | PDF | Bản ghi dữ liệu |
|---|---|---|---|
| sourceId | Bắt buộc | Bắt buộc | Bắt buộc |
| sourceType | Bắt buộc | Bắt buộc | Bắt buộc |
| sourceUri hoặc source reference | Bắt buộc | Bắt buộc | Tùy nguồn |
| sourceVersion hoặc contentHash | Nên có | Nên có | Nên có |
| tenantId | Nếu hệ thống đa tenant | Nếu hệ thống đa tenant | Nếu hệ thống đa tenant |
| chunkIndex | Bắt buộc khi chia chunk | Bắt buộc khi chia chunk | Bắt buộc khi chia chunk |
| startLine, endLine | Hữu ích | Không áp dụng | Không áp dụng |
| pageStart, pageEnd | Không áp dụng | Hữu ích | Không áp dụng |
| recordId | Không áp dụng | Không áp dụng | Bắt buộc nếu có định danh bản ghi |

Không nên áp một schema bắt buộc giống hệt cho mọi loại nguồn. Hãy định nghĩa schema theo sourceType, nhưng giữ các trường chung như sourceId, sourceVersion và chunkId nhất quán để các thao tác quản lý có thể dùng chung.

Kiểm tra tối thiểu:

1. Trường bắt buộc có mặt và không rỗng.
2. Giá trị có đúng kiểu dữ liệu.
3. Định danh nguồn và chunk có định dạng hợp lệ.
4. Vị trí bắt đầu không lớn hơn vị trí kết thúc.
5. chunkIndex không âm và không bị lặp trong cùng phiên bản nguồn.
6. Tenant hoặc access scope được lấy từ ngữ cảnh tin cậy.
7. Giá trị metadata nằm trong giới hạn kích thước và kiểu dữ liệu mà backend hỗ trợ.

Tránh dùng Map.of khi một trường có thể null vì Map.of không chấp nhận giá trị null. Hãy chuẩn hóa dữ liệu đầu vào hoặc bỏ trường tùy chọn trước khi tạo metadata.

## 6. Kiểm tra chất lượng nội dung trước khi ghi

Metadata đúng chưa đủ nếu nội dung chunk rỗng, bị cắt hoặc không còn ngữ cảnh. Kiểm tra nội dung theo nhiều lớp:

### 6.1. Nội dung cơ bản

- Văn bản không null hoặc blank.
- Nội dung có ký tự hữu ích sau khi trim và chuẩn hóa.
- Không chứa ký tự null hoặc chuỗi lỗi mã hóa bất thường.
- Không chỉ gồm header/footer lặp, menu điều hướng hoặc ký tự định dạng.
- Không chứa bí mật như mật khẩu, token, private key trước khi lưu và nhúng.

Không xóa số liệu, điều kiện, ngoại lệ hoặc thuật ngữ chỉ vì chúng có vẻ khó đọc. Những chi tiết đó có thể quyết định ý nghĩa của tài liệu.

### 6.2. Tính đầy đủ sau trích xuất

Đối chiếu kết quả trích xuất với nguồn:

- Số trang hoặc số bản ghi có khớp kỳ vọng không?
- Có trang rỗng bất thường hoặc đoạn kết thúc đột ngột không?
- Bảng, tiêu đề, danh sách và chú thích có được giữ lại không?
- Có ký tự thay thế hoặc lỗi Unicode không?
- Với tài liệu có cấu trúc, số mục hoặc hàng quan trọng có giảm bất thường không?

Nếu nguồn là PDF scan, cần OCR khi phần chữ trong ảnh thuộc phạm vi tìm kiếm. Một parser chỉ đọc text có thể trả về nội dung rỗng dù trang nhìn thấy có chữ.

### 6.3. Giới hạn độ dài và token

Embedding provider thường giới hạn đầu vào theo token, không phải số ký tự. Đếm token bằng tokenizer phù hợp với mô hình và bảo đảm chunk nằm dưới giới hạn có khoảng dự phòng cho tiêu đề hoặc ngữ cảnh được ghép thêm.

Nếu chunk vượt giới hạn, chia theo ranh giới ngữ nghĩa hoặc đưa vào trạng thái cần xử lý. Không âm thầm cắt N ký tự đầu tiên vì có thể bỏ mất điều kiện hoặc ngoại lệ ở cuối đoạn.

### 6.4. Chất lượng cấu trúc chunk

- Chunk giữ đủ tiêu đề hoặc ngữ cảnh cần thiết.
- Danh sách giữ thứ tự và quan hệ cha-con.
- Code block giữ cú pháp, thụt lề và nhãn ngôn ngữ.
- Bảng giữ đúng quan hệ giữa tên cột và giá trị.
- Các offset hoặc số trang phản ánh đúng vị trí nguồn.
- Không có khoảng trống bất thường hoặc chunk trùng lặp ngoài chủ đích overlap.

## 7. Kiểm tra tính nhất quán giữa metadata và nội dung

Một số lỗi chỉ xuất hiện khi đối chiếu hai nhóm dữ liệu:

- Metadata ghi language là vi nhưng nội dung được trích xuất lại thuộc ngôn ngữ khác.
- Metadata ghi page là 5 nhưng chunk thực tế lấy từ trang 6.
- Metadata headingPath chỉ tới một mục, trong khi nội dung thuộc mục khác.
- chunkIndex bị lặp hoặc thứ tự chunk không khớp vị trí nguồn.
- sourceVersion đã thay đổi nhưng contentHash vẫn trỏ tới nội dung cũ.
- Metadata tenant không khớp tenant của nguồn đã xác thực.

Nên kiểm tra những quan hệ có thể xác minh tự động. Với các thuộc tính mang tính mô tả như title hoặc language, có thể dùng quy tắc hoặc bước rà soát riêng; không cần giả định mọi trường đều xác minh được chỉ bằng so khớp chuỗi.

## 8. Xây dựng bộ kiểm tra trước khi ghi

Có thể gom các quy tắc thành một validator để pipeline chỉ chuyển các chunk hợp lệ sang bước lưu:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

record ValidationIssue(
        String code,
        String field,
        String message) {
}

public class ChunkQualityValidator {

    private final int maxInputTokens;

    public ChunkQualityValidator(int maxInputTokens) {
        this.maxInputTokens = maxInputTokens;
    }

    public List<ValidationIssue> validate(
            String text,
            Map<String, Object> metadata,
            int tokenCount) {

        List<ValidationIssue> issues = new ArrayList<>();

        if (text == null || text.isBlank()) {
            issues.add(new ValidationIssue(
                "EMPTY_CONTENT", "text", "Chunk không có nội dung"));
        }

        if (metadata == null) {
            issues.add(new ValidationIssue(
                "MISSING_METADATA", "metadata", "Thiếu metadata"));
            return issues;
        }

        requireText(metadata, "sourceId", issues);
        requireText(metadata, "sourceType", issues);
        requireText(metadata, "chunkId", issues);
        if (!hasText(metadata.get("sourceVersion"))
                && !hasText(metadata.get("contentHash"))) {
            issues.add(new ValidationIssue(
                "MISSING_SOURCE_REVISION",
                "sourceVersion/contentHash",
                "Cần sourceVersion hoặc contentHash"));
        }

        Object chunkIndex = metadata.get("chunkIndex");
        if (!(chunkIndex instanceof Integer index) || index < 0) {
            issues.add(new ValidationIssue(
                "INVALID_CHUNK_INDEX",
                "chunkIndex",
                "chunkIndex phải là số nguyên không âm"));
        }

        if (tokenCount <= 0 || tokenCount > maxInputTokens) {
            issues.add(new ValidationIssue(
                "TOKEN_LIMIT",
                "text",
                "Số token không hợp lệ hoặc vượt giới hạn"));
        }

        if (text != null && text.indexOf(0) >= 0) {
            issues.add(new ValidationIssue(
                "NULL_CHARACTER",
                "text",
                "Nội dung chứa ký tự null"));
        }

        return issues;
    }

    private void requireText(
            Map<String, Object> metadata,
            String key,
            List<ValidationIssue> issues) {

        Object value = metadata.get(key);
        if (!(value instanceof String stringValue)
                || stringValue.isBlank()) {
            issues.add(new ValidationIssue(
                "REQUIRED_METADATA",
                key,
                "Thiếu giá trị chuỗi bắt buộc"));
        }
    }

    private boolean hasText(Object value) {
        return value instanceof String stringValue
            && !stringValue.isBlank();
    }
}
~~~

Validator trên minh họa một tập quy tắc cơ bản. Trong ứng dụng thực tế, **tokenCount** phải được tính bằng TokenCounter tương thích với embedding model; **maxInputTokens** phải lấy từ cấu hình của model. Có thể bổ sung kiểm tra sourceUri, tenantId, kiểu page hoặc line range, contentHash và các quy tắc riêng của từng sourceType.

Kết quả validator là danh sách lỗi, không phải chỉ một boolean. Điều này giúp pipeline biết chính xác trường nào sai và có thể trả lỗi có thể hành động cho người vận hành.

## 9. Chỉ ghi những chunk đã qua quality gate

Sau khi kiểm tra, pipeline có thể phân loại kết quả:

| Kết quả | Hành động |
|---|---|
| Hợp lệ hoàn toàn | Cho phép chuyển sang bước ghi vector |
| Thiếu metadata tùy chọn | Bổ sung giá trị nếu có nguồn tin cậy hoặc ghi nhận thiếu theo chính sách |
| Thiếu metadata bắt buộc | Từ chối chunk và ghi lý do |
| Nội dung rỗng hoặc lỗi trích xuất | Đưa nguồn vào hàng đợi xử lý lại |
| Vượt giới hạn token | Chia chunk lại hoặc từ chối |
| Trùng lặp theo định danh và phiên bản | Bỏ qua nếu không thay đổi hoặc thực hiện cập nhật có kiểm soát |
| Không xác minh được tenant/quyền | Từ chối ghi cho tới khi có ngữ cảnh tin cậy |

Ví dụ luồng ghi:

~~~java
List<ValidationIssue> issues =
    qualityValidator.validate(chunkText, metadata, tokenCount);

if (!issues.isEmpty()) {
    ingestionFailureStore.record(chunkId, issues);
    return;
}

Document document = Document.builder()
    .id(chunkId)
    .text(chunkText)
    .metadata(metadata)
    .build();

vectorStore.add(List.of(document));
~~~

Đoạn mã thể hiện nguyên tắc quality gate: chỉ tạo lệnh ghi khi không còn lỗi xác thực. **ingestionFailureStore** là thành phần do ứng dụng xây dựng để lưu trạng thái và lý do thất bại; đây không phải API có sẵn của Spring AI.

Với batch lớn, nên ghi nhận trạng thái theo từng chunk hoặc theo từng batch để có thể xử lý lại phần thất bại. Không mặc định rằng một lệnh add cho danh sách tài liệu luôn có tính nguyên tử trên mọi vector store. Nếu cần công bố toàn bộ phiên bản tài liệu cùng lúc, hãy thiết kế cơ chế staging/version và chuyển trạng thái active sau khi xác nhận đủ chunk.

## 10. Phát hiện trùng lặp và hỗ trợ ingest lặp an toàn

Một nguồn có thể được nạp nhiều lần do lịch đồng bộ, retry hoặc người dùng tải lại. Nếu không có định danh và hash, vector store có thể chứa nhiều bản sao của cùng một chunk.

Có thể tạo khóa định danh ổn định từ:

- sourceId;
- sourceVersion hoặc contentHash;
- chunkerVersion;
- chunkIndex hoặc vị trí nguồn.

Ví dụ khóa logic:

~~~text
sourceId = spring-ai-guide
sourceVersion = v3
chunkerVersion = semantic-chunker-2
chunkIndex = 4

chunkId = spring-ai-guide:v3:semantic-chunker-2:4
~~~

Khi ingest lại:

1. Nếu sourceVersion và contentHash không đổi, có thể bỏ qua việc tạo embedding lại.
2. Nếu nguồn thay đổi, xác định các chunk mới, chunk thay đổi và chunk đã bị xóa.
3. Tạo embedding cho các chunk cần cập nhật.
4. Lưu phiên bản mới theo chiến lược nhất quán của hệ thống.
5. Xóa hoặc vô hiệu hóa vector thuộc phiên bản cũ khi không còn được tham chiếu.

Không dùng riêng chunkIndex làm ID toàn cục vì nhiều tài liệu đều có chunk số 0. Cũng không dùng hash của văn bản làm định danh duy nhất nếu cùng nội dung có thể xuất hiện ở nhiều nguồn hoặc tenant khác nhau.

## 11. Theo dõi chất lượng ingest

Mỗi lần ingest nên có báo cáo giúp biết số lượng nội dung đã xử lý và lý do bị loại:

| Chỉ số | Ý nghĩa |
|---|---|
| sourceCount | Số nguồn được tiếp nhận |
| extractedDocumentCount | Số nguồn trích xuất thành công |
| chunkCount | Tổng số chunk được tạo |
| validChunkCount | Số chunk qua quality gate |
| rejectedChunkCount | Số chunk bị từ chối |
| duplicateChunkCount | Số chunk được nhận diện trùng |
| overLimitChunkCount | Số chunk vượt giới hạn token |
| embeddedChunkCount | Số chunk đã nhận embedding |
| storedChunkCount | Số chunk đã được ghi thành công |
| processingDuration | Thời gian xử lý |

Các số liệu cần được đối chiếu. Ví dụ, nếu validChunkCount lớn hơn embeddedChunkCount, cần có trạng thái giải thích những chunk chưa tạo được embedding. Nếu embeddedChunkCount lớn hơn storedChunkCount, cần điều tra lỗi lưu trữ. Không đánh dấu một nguồn hoàn tất khi vẫn còn chunk bắt buộc chưa được xử lý.

Nên ghi lại model, tokenizer, parser, chunker và phiên bản schema metadata. Khi chất lượng truy xuất giảm sau một lần thay đổi, các thông tin này giúp xác định pipeline nào đã tạo ra vector đang được sử dụng.

## 12. Bảo vệ metadata và dữ liệu nguồn

Metadata có thể chứa đường dẫn nội bộ, định danh tenant, thông tin phân loại hoặc liên kết tới hệ thống nguồn. Áp dụng các nguyên tắc:

- Chỉ lưu trường cần thiết cho truy xuất và vận hành.
- Không lưu token, mật khẩu, khóa API hoặc bí mật trong metadata.
- Không tin tenantId, accessScope hoặc quyền truy cập do client gửi.
- Tạo điều kiện lọc từ danh tính và quyền đã xác thực ở phía máy chủ.
- Kiểm tra quyền ở mọi đường truy xuất, kể cả truy vấn theo ID.
- Làm sạch URL để tránh lưu thông tin xác thực trong query string.
- Áp dụng chính sách lưu giữ và xóa cho cả vector lẫn metadata.
- Giới hạn log; ưu tiên ID, hash, số liệu và mã lỗi thay vì ghi toàn bộ văn bản nhạy cảm.

Metadata không phải cơ chế mã hóa hoặc ẩn danh. Việc lưu vector cũng không loại bỏ nghĩa vụ bảo vệ nội dung nguồn.

## 13. Quy trình ingest có metadata và quality gate

Một luồng xử lý có thể tổ chức như sau:

~~~mermaid
flowchart TD
    A["Tiếp nhận nguồn"] --> B["Xác định sourceId và sourceVersion"]
    B --> C["Trích xuất và chuẩn hóa nội dung"]
    C --> D["Tạo chunk và vị trí nguồn"]
    D --> E["Bổ sung metadata cấp nguồn và cấp chunk"]
    E --> F["Kiểm tra nội dung, token và metadata"]
    F --> G{"Quality gate đạt?"}
    G -->|Không| H["Ghi lỗi và đưa vào xử lý lại"]
    G -->|Có| I["Tạo embedding"]
    I --> J["Ghi Document vào VectorStore"]
    J --> K["Đối chiếu số chunk đã lưu"]
    K --> L["Ghi nhận phiên bản ingest hoàn tất"]
~~~

Giữ sourceId và phiên bản xuyên suốt mọi bước. Khi có lỗi, pipeline có thể xác định chính xác nguồn hoặc chunk cần xử lý lại. Khi lưu thành công, metadata cho phép ứng dụng truy xuất nội dung, áp dụng filter và dẫn người dùng về đúng vị trí nguồn.

## 14. Nguyên tắc áp dụng trong Spring AI

Khi bổ sung metadata nguồn và kiểm tra chất lượng trước khi ghi, hãy áp dụng các nguyên tắc sau:

1. Xác định schema metadata chung và schema riêng theo từng loại nguồn.
2. Phân biệt thuộc tính cấp nguồn với thuộc tính cấp chunk.
3. Dùng sourceId, sourceVersion, contentHash và chunkId để truy vết, cập nhật và chống ingest trùng.
4. Giữ vị trí nguồn như trang, dòng hoặc offset để có thể dẫn chứng.
5. Kiểm tra nội dung rỗng, lỗi trích xuất, cấu trúc chunk và giới hạn token.
6. Kiểm tra kiểu dữ liệu, trường bắt buộc và kích thước metadata theo backend.
7. Xây dựng tenant và quyền truy cập từ ngữ cảnh tin cậy ở phía máy chủ.
8. Chỉ chuyển Document qua quality gate khi không còn lỗi bắt buộc.
9. Ghi nhận trạng thái từng chunk và đối chiếu số lượng trước khi đánh dấu ingest hoàn tất.
10. Theo dõi phiên bản parser, chunker, metadata schema và embedding model để có thể tái tạo dữ liệu.

Trong Spring AI, **Document** là nơi kết hợp nội dung và metadata trước khi **VectorStore** lưu trữ. Metadata nguồn giúp kết quả có thể truy vết và quản lý theo phiên bản; quality gate giúp ngăn dữ liệu không đạt yêu cầu đi vào kho vector. Hai phần này tạo nền tảng cho một ingestion pipeline đáng tin cậy và dễ vận hành.
