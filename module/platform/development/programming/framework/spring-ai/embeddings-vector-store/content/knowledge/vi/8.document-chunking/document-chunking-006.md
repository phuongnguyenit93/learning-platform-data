# Thiết kế phần ngữ cảnh chồng lấp bằng bộ chia tùy chỉnh khi cần

Khi chia tài liệu thành các chunk để tạo embedding, ranh giới chunk có thể cắt ngang một câu, một bước trong quy trình hoặc một điều kiện giải thích cho đoạn tiếp theo. Nếu mỗi chunk được truy xuất độc lập, phần đầu hoặc cuối bị tách có thể thiếu thông tin để hiểu đúng ý. **Ngữ cảnh chồng lấp (overlap)** giải quyết một phần vấn đề bằng cách lặp lại một đoạn ở cuối chunk trước vào đầu chunk sau.

Overlap hữu ích khi nội dung có quan hệ liên tục qua ranh giới, nhưng làm tăng số token phải embedding, dung lượng lưu trữ và khả năng retrieval trả về các đoạn gần như trùng nhau. Vì vậy, ứng dụng Spring AI nên chọn overlap theo cấu trúc tài liệu và kết quả đánh giá. Khi `TokenTextSplitter` hoặc splitter có sẵn không giữ được ranh giới nghiệp vụ cần thiết, có thể xây dựng bộ chia tùy chỉnh và đưa nó vào pipeline `DocumentTransformer`.

## 1. Vì sao cần ngữ cảnh chồng lấp?

Giả sử một tài liệu hướng dẫn có hai câu liên tiếp:

> Trước khi khởi động lại dịch vụ, hãy kiểm tra trạng thái health check và xác nhận không có rollout đang chạy.
>
> Nếu health check vẫn thất bại sau khi khởi động lại, hãy dừng rollout và chuyển sự cố cho nhóm vận hành.

Nếu ranh giới chunk nằm giữa hai câu, chunk thứ hai có thể bắt đầu bằng từ “Nếu” mà thiếu điều kiện hoặc ngữ cảnh về bước vừa thực hiện. Khi truy vấn chỉ lấy chunk thứ hai, mô hình có thể không biết health check nào cần kiểm tra hoặc rollout nào cần dừng.

Với overlap, một phần cuối của chunk trước được lặp lại ở đầu chunk sau:

```text
Chunk 1:
  ... kiểm tra trạng thái health check và xác nhận không có rollout đang chạy.

Chunk 2:
  [OVERLAP] ... xác nhận không có rollout đang chạy.
  Nếu health check vẫn thất bại sau khi khởi động lại, hãy dừng rollout ...
```

Nhờ vậy, chunk sau mang theo một phần ngữ cảnh cần thiết để hiểu nội dung tiếp theo. Overlap đặc biệt hữu ích với:

- Văn bản có câu dài hoặc ý giải thích nối tiếp nhau.
- Hướng dẫn thao tác có các bước phụ thuộc thứ tự.
- Tài liệu kỹ thuật có điều kiện, ngoại lệ hoặc định nghĩa ở gần ranh giới.
- Nội dung được chia theo kích thước token cố định mà không trùng hoàn toàn với ranh giới đoạn.
- Tài liệu PDF có đoạn văn tiếp tục qua trang kế tiếp.

Overlap không thể khôi phục ngữ cảnh đã mất trước khi đọc tài liệu. Nếu chunker đã bỏ tiêu đề, bảng, điều kiện hoặc phần mở đầu, việc lặp lại vài token cuối không sửa được dữ liệu bị thiếu. Cần giữ chất lượng trích xuất và cấu trúc tài liệu từ bước đầu.

## 2. Các khái niệm và công thức cần nắm

Giả sử:

- `C`: kích thước mục tiêu của một chunk, tính theo token.
- `O`: số token được lặp lại giữa hai chunk liền kề.
- `S`: bước tiến (stride), tức lượng nội dung mới được thêm vào mỗi lần tạo chunk tiếp theo.

Với các chunk có kích thước gần bằng nhau:

\[
S = C - O
\]

Ví dụ, chunk mục tiêu 500 token và overlap 80 token:

\[
C=500,\quad O=80,\quad S=420
\]

Chunk tiếp theo bắt đầu lùi lại 80 token so với điểm kết thúc chunk trước. Mỗi chunk sau đó có khoảng 420 token mới và 80 token lặp lại.

### 2.1. Overlap làm tăng lượng dữ liệu như thế nào?

Với các chunk đầy đủ, tỷ lệ token được xử lý so với văn bản gốc có thể ước lượng bằng:

\[
\text{Duplication factor} \approx \frac{C}{C-O}
\]

Phần token lặp lại thêm so với lượng token mới xấp xỉ:

\[
\text{Overhead} \approx \frac{O}{C-O}
\]

Với `C=500` và `O=80`:

\[
\frac{500}{420}\approx1.19
\]

Pipeline xử lý xấp xỉ 1,19 lần lượng token gốc, tương đương khoảng 19% phần token lặp thêm trong trường hợp lý tưởng. Thực tế còn phụ thuộc chunk cuối, ranh giới câu/đoạn, cách tokenizer tính dấu phân cách và việc loại bỏ nội dung rỗng.

| Kích thước chunk `C` | Overlap `O` | Stride `S` | Overhead ước lượng |
|---:|---:|---:|---:|
| 500 | 0 | 500 | 0% |
| 500 | 50 | 450 | 11,1% |
| 500 | 80 | 420 | 19,0% |
| 500 | 150 | 350 | 42,9% |
| 500 | 250 | 250 | 100% |

Khi overlap bằng một nửa kích thước chunk, lượng token phải xử lý có thể gần gấp đôi. Vì vậy, tăng overlap cần có lý do từ chất lượng truy xuất, không nên tăng theo cảm tính.

### 2.2. Chọn đơn vị đo phù hợp

Kích thước embedding model thường được giới hạn theo token. Đếm ký tự hoặc số từ không tương đương với đếm token:

- Một mã định danh dài có thể được tokenizer tách thành nhiều token.
- Tiếng Việt có dấu, từ ghép, dấu câu và cách viết tắt có thể tạo số token khác nhau.
- Code, JSON, URL và bảng có phân bố token khác văn xuôi.
- Hai chuỗi cùng số ký tự có thể có số token rất khác nhau.

Trong production, nên dùng tokenizer hoặc bộ đếm tương thích với model embedding. Nếu chỉ dùng ký tự làm đơn vị gần đúng, cần đặt giới hạn an toàn và kiểm tra lại bằng tokenizer thực tế trước khi gửi request.

### 2.3. Overlap theo token hay theo cấu trúc?

Overlap theo token dễ định lượng nhưng có thể cắt giữa từ, câu hoặc dòng code. Overlap theo câu/đoạn giữ ranh giới ngữ nghĩa tốt hơn nhưng số token lặp lại không cố định.

Một cách kết hợp là:

1. Ưu tiên chia theo heading, đoạn, câu hoặc khối cấu trúc.
2. Gom các đơn vị đó cho đến khi gần kích thước mục tiêu.
3. Khi bắt đầu chunk mới, lặp lại một số đơn vị cuối trong giới hạn token overlap.
4. Nếu một đơn vị riêng lẻ vượt giới hạn chunk, chia nhỏ đơn vị đó bằng tokenizer-aware fallback.

Đây là cách tiếp cận phù hợp với bộ chia tùy chỉnh: bảo toàn ranh giới có ý nghĩa trước, dùng giới hạn token để kiểm soát kích thước.

## 3. Chọn overlap theo loại dữ liệu

Không có một tỷ lệ overlap tối ưu cho mọi tài liệu. Mức phù hợp phụ thuộc cấu trúc nội dung, độ dài câu, cách đặt câu hỏi và mức độ chấp nhận nhiễu trong kết quả.

| Loại dữ liệu | Chiến lược gợi ý | Lưu ý |
|---|---|---|
| Văn xuôi, bài viết | Overlap theo câu hoặc đoạn ngắn | Giữ chủ thể và câu giải thích liên quan |
| Hướng dẫn từng bước | Lặp lại bước trước hoặc tiêu đề nhóm bước | Tránh ghép hai quy trình độc lập |
| Tài liệu API | Giữ tên endpoint, heading và khối request/response | Không tách code block khỏi phần mô tả |
| Code | Chia theo class, method hoặc block logic | Overlap theo dòng có thể làm code mất cấu trúc hoặc trùng khai báo |
| Bảng | Lặp lại header cột cùng các hàng được chia | Mỗi chunk phải hiểu được tên cột và đơn vị |
| PDF theo trang | Mang theo heading hoặc đoạn cuối trang trước khi cần | Giữ metadata số trang của mọi phần nguồn |
| Log và sự kiện | Chia theo cửa sổ thời gian hoặc nhóm sự kiện | Không để overlap làm trùng đếm sự kiện |

Ví dụ với bảng, nếu chia hàng thành hai chunk thì chunk sau cần lặp lại tên cột:

```text
Chunk 1:
| Service | p95 latency | Error rate |
|---------|-------------|------------|
| api-a   | 120 ms      | 0.2%       |
| api-b   | 240 ms      | 0.8%       |

Chunk 2:
[OVERLAP: header]
| Service | p95 latency | Error rate |
|---------|-------------|------------|
| api-b   | 240 ms      | 0.8%       |
| api-c   | 510 ms      | 2.1%       |
```

Trong ví dụ, hàng `api-b` được lặp lại để minh họa overlap theo hàng. Khi triển khai, cần tránh để ứng dụng tính `api-b` hai lần trong các phép tổng hợp. Nếu dữ liệu là bảng có cấu trúc, tốt hơn nên giữ bản ghi chuẩn trong hệ thống dữ liệu và dùng chunk text cho tìm kiếm ngữ nghĩa.

## 4. Khi nào nên dùng splitter có sẵn và khi nào cần splitter tùy chỉnh?

Spring AI cung cấp `TokenTextSplitter` để chia document theo giới hạn kích thước văn bản/token và có các tham số điều khiển kích thước, ngưỡng tối thiểu, số token tối thiểu và cách ghép nội dung. Đây là điểm bắt đầu hợp lý khi tài liệu chủ yếu là văn xuôi và chính sách chia đoạn tiêu chuẩn đáp ứng yêu cầu.

Nên cân nhắc bộ chia tùy chỉnh khi:

- Cần overlap theo câu, heading hoặc cấu trúc nghiệp vụ thay vì cắt theo độ dài đơn thuần.
- Bảng cần lặp lại header, code cần giữ nguyên block hoặc log cần chia theo thời gian.
- Metadata cần lưu offset, trang, section, parent ID hoặc revision cụ thể.
- Cần quy tắc đặc biệt cho văn bản tiếng Việt, mã định danh hoặc tài liệu nội bộ.
- Kết quả đánh giá cho thấy splitter mặc định thường cắt mất điều kiện hoặc quan hệ giữa các đoạn.

Không cần viết custom splitter chỉ để thay một con số overlap nếu splitter có sẵn đã đáp ứng. Bộ chia tùy chỉnh làm tăng mã cần duy trì, cần có kiểm thử ranh giới và phải được đánh giá lại khi thay tokenizer hoặc embedding model.

### 4.1. Đánh giá trước khi thay splitter

Trước khi viết code mới, lấy một tập tài liệu đại diện và so sánh:

- Ranh giới chunk hiện tại có cắt ngang câu, heading, bảng hoặc code không?
- Truy vấn thực tế có cần phần ngữ cảnh nằm ở chunk kế cận không?
- Có bao nhiêu kết quả retrieval gần như trùng nhau?
- Số token embedding và số vector tăng bao nhiêu khi thêm overlap?
- Có thể khắc phục bằng cách thêm heading hoặc metadata mà không lặp nội dung không?

Nếu lỗi chủ yếu do mất tiêu đề, bổ sung tiêu đề vào mỗi chunk có thể hiệu quả hơn lặp lại cả đoạn trước. Nếu lỗi do điều kiện ở câu trước, overlap theo câu có thể phù hợp hơn.

## 5. Thiết kế bộ chia tùy chỉnh

Một custom splitter tốt nên tách riêng các trách nhiệm để có thể kiểm soát và kiểm thử:

| Thành phần | Trách nhiệm |
|---|---|
| Boundary detector | Xác định ranh giới heading, paragraph, sentence, table hoặc code block |
| Token counter | Đếm token bằng tokenizer phù hợp với model |
| Oversize handler | Chia tiếp một đơn vị quá dài mà không vượt giới hạn |
| Chunk packer | Gom các đơn vị vào chunk theo giới hạn kích thước |
| Overlap selector | Chọn phần cuối chunk trước để lặp lại vào chunk sau |
| Metadata mapper | Giữ nguồn, ID cha, revision, số thứ tự và vị trí nguồn |
| Validator | Kiểm tra kích thước, thứ tự, nội dung rỗng và tính liên tục |

Luồng xử lý đề xuất:

```mermaid
flowchart TD
    A[Document nguồn] --> B[Phân tích cấu trúc]
    B --> C[Heading / paragraph / sentence units]
    C --> D[Token counter]
    D --> E{Đơn vị vượt maxTokens?}
    E -- Có --> F[Chia nhỏ bằng tokenizer-aware fallback]
    F --> D
    E -- Không --> G[Chunk packer]
    G --> H[Đạt giới hạn chunk]
    H --> I[Chọn phần overlap cuối chunk]
    I --> J[Tạo chunk kế tiếp]
    J --> K[Gắn ID và metadata]
    K --> L[Validate]
    L --> M[DocumentTransformer / VectorStore]
```

### 5.1. Xác định ranh giới có ý nghĩa

Thứ tự ưu tiên thường là:

1. Heading và section boundary.
2. Paragraph boundary.
3. Sentence boundary.
4. Dấu phân cách theo cấu trúc như hàng bảng, method hoặc log event.
5. Token boundary khi một đơn vị quá dài và không thể giữ nguyên.

Không phải tài liệu nào cũng có đủ các ranh giới này. Một custom splitter có thể nhận chiến lược khác nhau theo loại tài liệu hoặc metadata `contentType`.

### 5.2. Định nghĩa contract cho tokenizer và segmenter

Để thuật toán không phụ thuộc một provider cụ thể, có thể định nghĩa hai abstraction ở tầng ứng dụng:

```java
public interface TokenCounter {
    int count(String text);
}

public interface SafeSegmenter {
    // Trả về các đơn vị theo thứ tự nguồn.
    // Mỗi đơn vị phải không vượt maxTokens theo TokenCounter.
    List<String> splitIntoSafeUnits(String text, int maxTokens);
}
```

`TokenCounter` cần dùng tokenizer tương thích với model embedding đang index. `SafeSegmenter` ưu tiên heading, paragraph và sentence; nếu một câu hoặc code block vẫn vượt giới hạn, nó phải có cách chia nhỏ dựa trên token. Đây là contract do ứng dụng định nghĩa, không phải API mặc định của Spring AI.

Không nên triển khai `TokenCounter` bằng cách chia số ký tự cho một hằng số rồi coi đó là số token chính xác. Nếu chỉ có ước lượng, hãy gọi rõ là estimated count, đặt khoảng an toàn và xác minh lại bằng tokenizer/provider trước khi gửi embedding request.

### 5.3. Thuật toán overlap theo các đơn vị an toàn

Đoạn code sau minh họa cách gom các đơn vị đã được segmenter bảo đảm không vượt `maxTokens`, sau đó mang phần cuối của chunk trước sang chunk tiếp theo:

```java
import java.util.ArrayList;
import java.util.List;

public final class OverlapChunker {

    private final TokenCounter tokenCounter;
    private final SafeSegmenter segmenter;

    public OverlapChunker(TokenCounter tokenCounter, SafeSegmenter segmenter) {
        this.tokenCounter = tokenCounter;
        this.segmenter = segmenter;
    }

    public List<String> split(String text, int maxTokens, int overlapTokens) {
        if (maxTokens <= 0 || overlapTokens < 0 || overlapTokens >= maxTokens) {
            throw new IllegalArgumentException("Invalid chunk/overlap size");
        }
        if (text == null || text.isBlank()) {
            return List.of();
        }

        List<String> units = segmenter.splitIntoSafeUnits(text, maxTokens);
        if (units == null || units.isEmpty()) {
            throw new IllegalStateException("SafeSegmenter returned no units for non-empty text");
        }
        List<String> chunks = new ArrayList<>();
        List<String> current = new ArrayList<>();

        for (String rawUnit : units) {
            if (rawUnit == null) {
                throw new IllegalStateException("SafeSegmenter returned a null unit");
            }
            String unit = rawUnit.strip();
            if (unit.isEmpty()) {
                continue;
            }

            if (tokenCounter.count(unit) > maxTokens) {
                throw new IllegalStateException(
                        "SafeSegmenter returned a unit larger than maxTokens");
            }

            if (!current.isEmpty() && countWith(current, unit) > maxTokens) {
                chunks.add(join(current));
                current = tailWithinBudget(current, overlapTokens);

                while (!current.isEmpty() && countWith(current, unit) > maxTokens) {
                    current.remove(0);
                }
            }

            current.add(unit);
        }

        if (!current.isEmpty()) {
            chunks.add(join(current));
        }

        return chunks;
    }

    private List<String> tailWithinBudget(List<String> source, int budget) {
        List<String> tail = new ArrayList<>();

        for (int i = source.size() - 1; i >= 0; i--) {
            List<String> candidate = new ArrayList<>();
            candidate.add(source.get(i));
            candidate.addAll(tail);

            if (tokenCounter.count(String.join("\n\n", candidate)) > budget) {
                break;
            }
            tail.add(0, source.get(i));
        }

        return tail;
    }

    private int countWith(List<String> current, String next) {
        List<String> candidate = new ArrayList<>(current);
        candidate.add(next);
        return tokenCounter.count(join(candidate));
    }

    private String join(List<String> units) {
        return String.join("\n\n", units);
    }
}
```

Thuật toán này giữ nguyên thứ tự các đơn vị và chỉ lặp lại các đơn vị hoàn chỉnh ở cuối chunk. Nếu một đơn vị lớn hơn giới hạn, thuật toán báo lỗi để `SafeSegmenter` xử lý đúng bằng tokenizer-aware fallback. Nếu overlap khiến đơn vị mới không còn chỗ, bộ chia bỏ dần đơn vị cũ khỏi phần overlap cho đến khi chunk mới nằm trong giới hạn.

Đây là một khung triển khai. `TokenCounter` và `SafeSegmenter` phải được cung cấp bởi ứng dụng theo model, ngôn ngữ và loại dữ liệu thực tế. Cần kiểm thử thêm trường hợp separator cũng làm tăng token, chuỗi không có dấu câu, bảng dài, code block dài và văn bản có ký tự Unicode.

## 6. Tích hợp bộ chia tùy chỉnh với Spring AI

Spring AI tổ chức pipeline ETL quanh các abstraction như `DocumentReader`, `DocumentTransformer` và `DocumentWriter`. `DocumentTransformer` nhận danh sách `Document` và tạo danh sách document đã biến đổi. Có thể bọc `OverlapChunker` thành một transformer để giữ quy trình ingestion thống nhất.

### 6.1. Chuyển một Document thành nhiều chunk Document

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.DocumentTransformer;

public final class OverlapDocumentTransformer implements DocumentTransformer {

    private final OverlapChunker chunker;
    private final int maxTokens;
    private final int overlapTokens;

    public OverlapDocumentTransformer(
            OverlapChunker chunker,
            int maxTokens,
            int overlapTokens) {
        this.chunker = chunker;
        this.maxTokens = maxTokens;
        this.overlapTokens = overlapTokens;
    }

    @Override
    public List<Document> apply(List<Document> documents) {
        List<Document> output = new ArrayList<>();

        for (Document source : documents) {
            String text = source.getText();
            if (text == null || text.isBlank()) {
                continue;
            }

            List<String> chunks = chunker.split(text, maxTokens, overlapTokens);
            for (int i = 0; i < chunks.size(); i++) {
                var builder = Document.builder()
                        .id(source.getId() + ":chunk:" + i)
                        .text(chunks.get(i));

                source.getMetadata().forEach(builder::metadata);
                builder.metadata("parentId", source.getId())
                        .metadata("chunkIndex", i)
                        .metadata("chunkCount", chunks.size())
                        .metadata("chunkSizeTokens", maxTokens)
                        .metadata("overlapTokens", overlapTokens);

                output.add(builder.build());
            }
        }

        return output;
    }
}
```

Ví dụ sử dụng `DocumentTransformer` theo hợp đồng `Function<List<Document>, List<Document>>` của Spring AI. Hãy xác nhận package và API của release Spring AI trong dự án trước khi áp dụng. Nếu metadata nguồn đã có các key `parentId`, `chunkIndex` hoặc `chunkCount`, cần quy định rõ key nào được transformer ghi đè để tránh xung đột.

Trong ví dụ, ID được tạo từ ID cha và chỉ số chunk. Với ingestion có version, nên thêm revision hoặc version vào ID, ví dụ `manual-v4:chunk:003`. Nếu cần giữ liên kết chính xác tới PDF hoặc nội dung nguồn, hãy bổ sung `sourceStart`, `sourceEnd`, `pageStart`, `pageEnd` hoặc `section` khi segmenter có thể cung cấp các vị trí đó.

### 6.2. Nối transformer vào ingestion pipeline

Sau khi đọc tài liệu, áp dụng transformer rồi gửi các chunk vào vector store:

```java
List<Document> sourceDocuments = documentReader.get();
List<Document> chunks = overlapDocumentTransformer.apply(sourceDocuments);

vectorStore.add(chunks);
```

`vectorStore.add()` sẽ tạo embedding và lưu document theo adapter được cấu hình. Không nên vừa gọi embedding model riêng cho cùng danh sách chunk, vừa gọi `vectorStore.add()` nếu không có nhu cầu rõ ràng, vì có thể tạo embedding hai lần và tăng chi phí.

Với pipeline lớn, có thể ghép các abstraction theo chuỗi:

```text
DocumentReader
    -> DocumentTransformer (normalize)
    -> DocumentTransformer (custom overlap chunker)
    -> DocumentWriter / VectorStore
```

Mỗi bước nên có trách nhiệm rõ ràng. Tránh chia chunk hai lần mà không chủ ý, ví dụ PDF reader đã tạo section document, một transformer khác đã chunk theo token, rồi overlap transformer lại tiếp tục chia nhỏ.

## 7. Bảo toàn metadata, nguồn và ID khi overlap

Overlap tạo ra nội dung lặp, vì vậy metadata phải giúp ứng dụng phân biệt phần nội dung gốc và phần được lặp lại.

Các trường hữu ích:

| Metadata | Mục đích |
|---|---|
| `parentId` | Liên kết chunk với document nguồn |
| `chunkIndex` | Thứ tự chunk trong một revision |
| `chunkCount` | Tổng số chunk của document sau khi chia |
| `revision` hoặc `version` | Phân biệt các lần cập nhật nội dung |
| `sourceStart`, `sourceEnd` | Vị trí trong văn bản nguồn nếu có thể xác định |
| `pageStart`, `pageEnd` | Phạm vi trang PDF |
| `section` | Tên mục hoặc heading |
| `overlapTokens` | Cấu hình overlap dùng khi tạo chunk |
| `contentHash` | Phát hiện nội dung chunk thay đổi |

Không nên dùng nội dung chunk làm ID duy nhất nếu tài liệu có thể chứa các đoạn trùng lặp có chủ đích. Một khóa kết hợp `parentId`, revision và vị trí chunk thường dễ quản lý hơn. Khi re-index, cần xóa hoặc vô hiệu hóa các chunk của revision cũ theo chính sách của ứng dụng.

Nếu splitter chuẩn hóa khoảng trắng hoặc thay đổi dấu xuống dòng, offset của chunk có thể không còn khớp với vị trí trong file gốc. Khi cần trích dẫn chính xác, hãy giữ mapping offset trước và sau chuẩn hóa, hoặc lưu số trang/section thay cho offset ký tự không đáng tin cậy.

## 8. Overlap ảnh hưởng thế nào đến retrieval?

Overlap có thể giúp một truy vấn tìm thấy đoạn chứa phần giải thích ở sát ranh giới. Tuy nhiên, vì hai chunk liền kề chia sẻ một phần nội dung, vector của chúng có thể gần nhau và cùng xuất hiện trong top K.

Ví dụ, một truy vấn về “điều kiện dừng rollout” có thể trả về cả chunk A và chunk B, trong đó phần cuối A và đầu B lặp lại cùng một câu. Nếu đưa cả hai vào prompt mà không xử lý, context sẽ bị trùng và tiêu tốn token.

Một số cách xử lý:

- Khử trùng lặp theo `parentId`, `chunkIndex` và vùng nội dung lặp.
- Nếu hai chunk liền kề cùng được truy xuất, ghép chúng theo thứ tự để khôi phục đoạn liên tục.
- Giữ chunk có score tốt hơn nếu hai kết quả gần như giống nhau và không cần cả hai.
- Dùng reranker để chọn các đoạn bổ sung thông tin cho nhau.
- Giới hạn số chunk từ cùng một tài liệu nếu top K bị chiếm bởi các chunk gần nhau.

Không nên khử trùng lặp chỉ bằng cách so ID hoặc text hash toàn bộ. Hai chunk khác nhau có thể chứa phần overlap giống nhau nhưng mỗi chunk vẫn có thông tin mới. Cần xác định phần nội dung trùng và phần nội dung bổ sung trước khi loại kết quả.

### 8.1. Lấy thêm chunk lân cận

Một chiến lược khác là lưu chunk với `parentId` và `chunkIndex`. Khi retrieval chọn chunk số 5, ứng dụng có thể lấy thêm chunk 4 hoặc 6 nếu cần ngữ cảnh. Cách này có thể giảm overlap phải lặp trong từng vector, nhưng cần thêm truy vấn dữ liệu và kiểm tra quyền truy cập cho các chunk lân cận.

Hai phương pháp có thể kết hợp:

| Phương pháp | Ưu điểm | Chi phí/rủi ro |
|---|---|---|
| Overlap trong chunk | Mỗi kết quả đã có một phần ngữ cảnh | Tăng token embedding và trùng lặp retrieval |
| Neighbor retrieval | Giữ chunk gọn và mở rộng khi cần | Thêm lượt đọc, logic ghép và kiểm tra quyền |
| Parent retrieval | Lấy section hoặc tài liệu cha khi cần | Có thể đưa quá nhiều nội dung vào context |

Lựa chọn phụ thuộc kích thước tài liệu, độ trễ cho phép và giới hạn context của ChatModel.

## 9. Đánh giá kích thước và overlap bằng dữ liệu

Không chọn overlap chỉ vì một ví dụ truy vấn hoạt động tốt. Cần xây dựng tập đánh giá có các câu hỏi thường gặp và các câu hỏi cố tình nhắm vào ranh giới chunk.

### 9.1. Tạo tập truy vấn kiểm thử

Nên bao gồm:

- Truy vấn cần thông tin nằm ở cuối một chunk.
- Truy vấn cần kết hợp điều kiện ở chunk trước và kết luận ở chunk sau.
- Truy vấn về một bước trong quy trình nhiều bước.
- Truy vấn về bảng, heading, định nghĩa hoặc ngoại lệ.
- Truy vấn có từ phủ định hoặc điều kiện ràng buộc.
- Truy vấn mà hai chunk liền kề gần giống nhau.
- Truy vấn cần trích dẫn đúng trang hoặc mục nguồn.

Với mỗi truy vấn, gán nhãn các chunk hoặc tài liệu liên quan và ghi nhận liệu context cần một chunk hay nhiều chunk liền kề.

### 9.2. Chỉ số retrieval và chi phí

Các chỉ số thường dùng:

- **Recall@K:** tỷ lệ tài liệu liên quan xuất hiện trong K kết quả đầu.
- **Precision@K:** tỷ lệ kết quả đầu thực sự liên quan.
- **MRR:** vị trí của kết quả liên quan đầu tiên.
- **nDCG@K:** chất lượng thứ tự xếp hạng khi có nhiều mức độ liên quan.

Đánh giá thêm:

- Tỷ lệ truy vấn cần ngữ cảnh lân cận nhưng chỉ lấy được một phần.
- Tỷ lệ kết quả trùng lặp do overlap.
- Số token trung bình được embedding trên mỗi tài liệu.
- Số vector và dung lượng index tăng thêm.
- Số token context trung bình đưa vào ChatModel.
- Độ trễ ingestion, retrieval và tổng chi phí theo truy vấn.

So sánh nhiều cấu hình trên cùng một tập dữ liệu, ví dụ:

| Cấu hình thử | Kích thước chunk | Overlap | Mục tiêu quan sát |
|---|---:|---:|---|
| A | 400 token | 0 | Baseline không overlap |
| B | 400 token | 40 | Overlap thấp |
| C | 400 token | 80 | Overlap trung bình |
| D | 600 token | 80 | Chunk lớn hơn, cùng overlap |
| E | 400 token | Theo câu/đoạn | Bảo toàn ranh giới ngữ nghĩa |

Các con số chỉ là cấu hình thử nghiệm minh họa, không phải giá trị khuyến nghị chung. Chọn cấu hình dựa trên cân bằng giữa recall, precision, độ đầy đủ context và chi phí.

### 9.3. Đánh giá chất lượng câu trả lời

Retrieval tốt không tự bảo đảm câu trả lời đúng. Với RAG, cần đánh giá thêm:

- Câu trả lời có dựa trên đúng chunk và nguồn không?
- Có bỏ mất điều kiện hoặc ngoại lệ ở ranh giới không?
- Có trích dẫn đúng trang/section không?
- Overlap có làm mô hình lặp nội dung hoặc hiểu một câu lặp là hai bằng chứng độc lập không?
- Khi không có tài liệu phù hợp, hệ thống có biết báo thiếu nguồn không?

Đánh giá cả retrieval và câu trả lời giúp xác định overlap đang cải thiện ngữ cảnh hay chỉ làm tăng lượng dữ liệu lặp.

## 10. Những lỗi thường gặp khi thiết kế overlap

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Overlap quá lớn | Tăng chi phí, nhiều kết quả gần trùng | Giảm overlap và đo lại retrieval |
| Overlap quá nhỏ | Chunk sau thiếu điều kiện hoặc chủ thể | Lặp lại câu/đoạn mang ngữ cảnh cần thiết |
| Cắt giữa từ hoặc code block | Nội dung không hợp lệ hoặc khó hiểu | Chia theo ranh giới cấu trúc trước, token sau |
| Đếm ký tự thay cho token | Vượt giới hạn model | Dùng tokenizer tương thích hoặc có khoảng an toàn |
| Đơn vị riêng lẻ vượt maxTokens | Chunk vẫn vượt giới hạn | Có tokenizer-aware fallback cho đoạn quá dài |
| Không giữ metadata nguồn | Mất khả năng trích dẫn và cập nhật | Giữ parent ID, revision, trang/section và offset |
| ID chunk không ổn định | Re-index sinh bản ghi trùng | Dùng ID theo parent, revision và vị trí logic |
| Không xử lý chunk lặp khi retrieval | Context phình và trùng bằng chứng | Ghép chunk liền kề hoặc loại phần trùng có kiểm soát |
| Áp dụng overlap cho mọi loại dữ liệu | Bảng, code hoặc log bị lặp sai | Chọn chiến lược theo content type |
| Chia chunk hai lần | Nội dung bị phân mảnh ngoài dự kiến | Xác định rõ transformer nào chịu trách nhiệm chunking |

## 11. Quy trình triển khai đề xuất

1. **Đọc và phân loại nguồn:** xác định văn xuôi, PDF, bảng, code, log hoặc dữ liệu có cấu trúc.
2. **Giữ metadata nguồn:** gắn document ID, revision, trang, section hoặc loại nội dung.
3. **Chọn splitter cơ bản:** thử `TokenTextSplitter` hoặc chiến lược có sẵn nếu đáp ứng ranh giới cần thiết.
4. **Tạo bộ chia tùy chỉnh khi có lý do:** ưu tiên heading, paragraph, sentence hoặc cấu trúc chuyên biệt.
5. **Đếm token chính xác:** dùng tokenizer phù hợp với embedding model và kiểm tra giới hạn provider.
6. **Chọn overlap nhỏ nhất đủ dùng:** giữ phần ngữ cảnh cần thiết ở ranh giới, tránh lặp quá nhiều.
7. **Tạo ID và metadata cho chunk:** bảo đảm có thể truy ngược và re-index.
8. **Kiểm tra chunk:** không rỗng, không vượt maxTokens, không mất thứ tự hoặc nội dung.
9. **Index vào VectorStore:** theo dõi số vector, token usage và lỗi ingestion.
10. **Đánh giá retrieval và RAG:** đo chất lượng, trùng lặp, độ trễ và chi phí; điều chỉnh theo dữ liệu thật.

Khi thay embedding model hoặc tokenizer, cần đánh giá lại kích thước chunk và overlap. Cùng một chuỗi có thể được tách token khác nhau giữa các model; giữ nguyên số ký tự không bảo đảm giữ nguyên số token.

## 12. Checklist trước khi đưa custom splitter vào production

- [ ] Đã xác định vấn đề thực tế mà overlap cần giải quyết.
- [ ] Đã so sánh với splitter có sẵn của Spring AI.
- [ ] Ranh giới heading, paragraph, sentence hoặc cấu trúc dữ liệu được giữ đúng.
- [ ] TokenCounter tương thích với embedding model đang dùng.
- [ ] Segmenter có thể chia tiếp đơn vị quá dài.
- [ ] `overlapTokens` nhỏ hơn `maxTokens` và có kiểm tra đầu vào.
- [ ] Mọi chunk không rỗng và không vượt giới hạn token.
- [ ] Thứ tự nội dung và phần overlap được bảo toàn.
- [ ] Metadata và ID nguồn được giữ lại cho từng chunk.
- [ ] Re-index không tạo bản ghi cũ hoặc trùng ngoài ý muốn.
- [ ] Retrieval có chiến lược xử lý các chunk liền kề bị trùng.
- [ ] Đã đo Recall@K, Precision@K, MRR/nDCG, token usage và độ trễ.
- [ ] Có bộ truy vấn kiểm thử các trường hợp nằm ở ranh giới chunk.

## 13. Ghi nhớ

- Overlap lặp lại phần cuối chunk trước vào đầu chunk sau để giữ ngữ cảnh qua ranh giới.
- Với chunk size `C` và overlap `O`, stride là `C - O`; overlap càng lớn thì chi phí embedding và mức trùng lặp càng tăng.
- Ưu tiên ranh giới heading, paragraph, sentence, bảng hoặc code trước khi dùng token boundary.
- Dùng tokenizer phù hợp với embedding model; số ký tự không phải số token.
- Dùng splitter có sẵn khi đáp ứng yêu cầu. Viết custom splitter khi cần quy tắc cấu trúc, metadata hoặc overlap chuyên biệt.
- Trong Spring AI, có thể tích hợp custom logic qua `DocumentTransformer` theo API của release đang dùng.
- Giữ parent ID, revision, chunk index và thông tin nguồn để trích dẫn, cập nhật và khử trùng lặp.
- Đánh giá overlap bằng chất lượng retrieval, độ đầy đủ context, token usage, dung lượng index và chi phí RAG.

Thiết kế overlap tốt là giữ vừa đủ ngữ cảnh để mỗi chunk có thể được hiểu khi truy xuất riêng, đồng thời kiểm soát được lượng nội dung lặp. Bộ chia tùy chỉnh nên phản ánh cấu trúc thật của tài liệu và được kiểm chứng bằng tập truy vấn đại diện trước khi dùng rộng rãi trong ứng dụng Spring AI.
