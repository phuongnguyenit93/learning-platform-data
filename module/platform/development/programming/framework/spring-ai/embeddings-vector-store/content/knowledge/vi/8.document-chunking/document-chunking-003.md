# Cơ chế chia văn bản và các tùy chọn của TokenTextSplitter

Trước khi lưu tài liệu vào `VectorStore`, ứng dụng RAG thường chia nội dung dài thành các đoạn nhỏ gọi là chunk. Kích thước và ranh giới của chunk ảnh hưởng trực tiếp đến embedding, chất lượng tìm kiếm, khả năng cung cấp đủ ngữ cảnh cho LLM và chi phí lưu trữ. Chunk quá lớn có thể gom nhiều chủ đề vào cùng một vector; chunk quá nhỏ có thể tách rời điều kiện, chủ thể hoặc kết luận khỏi phần giải thích cần thiết.

Spring AI cung cấp `TokenTextSplitter` để chia `Document` theo số token mục tiêu, đồng thời cố gắng kết thúc chunk tại dấu câu phù hợp. Lớp này là một `DocumentTransformer`, vì vậy có thể áp dụng trực tiếp lên danh sách `Document` trong ETL pipeline. Bài học này giải thích thuật toán, từng tham số builder, cách tùy chỉnh cho tiếng Việt và cách đánh giá kết quả trước khi đưa chunk vào `VectorStore`.

## 1. Vì sao cần chia tài liệu thành chunk?

Một tài liệu PDF hoặc trang web có thể chứa nhiều chủ đề, điều kiện và ví dụ. Nếu tạo một embedding cho toàn bộ tài liệu, vector đó phải đại diện cho tất cả nội dung cùng lúc. Một câu hỏi cụ thể có thể chỉ liên quan đến một phần rất nhỏ, khiến vector toàn tài liệu không thể hiện rõ chủ đề cần tìm.

Chunking tạo ra các đơn vị nhỏ hơn để mỗi embedding đại diện cho một đoạn nội dung tập trung hơn. Khi người dùng hỏi, vector search có thể trả về đoạn liên quan thay vì phải đưa toàn bộ tài liệu vào context.

```mermaid
flowchart TD
    A[Document nguồn dài] --> B[TokenTextSplitter]
    B --> C1[Chunk 1: khái niệm]
    B --> C2[Chunk 2: điều kiện]
    B --> C3[Chunk 3: ví dụ]
    B --> C4[Chunk 4: ngoại lệ]
    C1 --> E[EmbeddingModel]
    C2 --> E
    C3 --> E
    C4 --> E
    E --> F[(VectorStore)]
```

Một chunk tốt cần giữ được ý nghĩa khi được đọc độc lập. Ví dụ, nếu câu “Điều kiện này chỉ áp dụng khi tài khoản đã xác minh” bị tách khỏi đoạn trước vốn mô tả điều kiện nào đang được nói đến, chunk mới có thể trở nên mơ hồ. Vì vậy, kích thước token chỉ là một ràng buộc; ranh giới câu, đoạn, heading và cấu trúc nghiệp vụ cũng cần được xem xét.

## 2. TokenTextSplitter nằm ở đâu trong ETL pipeline?

Spring AI mô hình hóa quy trình xử lý tài liệu theo ba nhóm thành phần:

- `DocumentReader` đọc nguồn và tạo `Document`.
- `DocumentTransformer` làm sạch, bổ sung metadata hoặc chia tài liệu thành các đơn vị nhỏ hơn.
- `DocumentWriter` ghi kết quả vào nơi lưu trữ, chẳng hạn `VectorStore`.

`TokenTextSplitter` thuộc nhóm transformer. Nó nhận danh sách `Document` và trả về danh sách `Document` mới tương ứng với các chunk. Sau đó, ứng dụng mới gửi danh sách chunk vào vector store để tạo embedding và lập chỉ mục.

```mermaid
flowchart LR
    A[PDF / HTML / Text] --> B[DocumentReader]
    B --> C[Document nguồn]
    C --> D[TokenTextSplitter]
    D --> E[Danh sách chunk]
    E --> F[EmbeddingModel]
    F --> G[VectorStore]
```

`TokenTextSplitter` không gọi LLM để tóm tắt và cũng không dùng embedding similarity để tìm điểm cắt. Nó đếm token, chia theo cửa sổ token và cố gắng điều chỉnh điểm kết thúc theo các dấu câu được cấu hình. Đây là bộ chia theo token có hỗ trợ dấu câu, không phải semantic chunker.

## 3. Cách TokenTextSplitter chia văn bản

Trong Spring AI 2.x, nên tạo splitter bằng `TokenTextSplitter.builder()`. Các constructor cũ đã deprecated và được thay bằng builder.

Về cơ bản, quá trình xử lý diễn ra theo các bước:

1. Lấy nội dung text của `Document` và mã hóa thành token theo `encodingType`.
2. Lấy một cửa sổ tối đa theo `chunkSize` token.
3. Nếu toàn bộ văn bản dài hơn `chunkSize`, splitter tìm dấu câu phù hợp ở phần cuối cửa sổ, với điều kiện điểm cắt đạt `minChunkSizeChars`.
4. Nếu tìm được điểm cắt, chunk được kết thúc tại dấu câu đó; nếu không, splitter dùng ranh giới token đã tính.
5. Nội dung chunk được trim và xử lý separator theo `keepSeparator`.
6. Chunk chỉ được đưa vào kết quả nếu độ dài đạt `minChunkLengthToEmbed`.
7. Chunk tiếp theo bắt đầu tại vị trí tiếp nối chunk trước, hoặc lùi lại một số token theo `chunkOverlap` nếu có overlap.
8. Quá trình tiếp tục đến hết nội dung hoặc đạt `maxNumChunks`. Phần văn bản còn lại được thêm nếu đủ độ dài tối thiểu.

Có hai điểm cần hiểu đúng:

- Dấu câu chỉ được dùng để điều chỉnh ranh giới khi văn bản vượt `chunkSize`. Văn bản có số token bằng hoặc nhỏ hơn `chunkSize` được giữ thành một chunk, không bị chia nhỏ chỉ vì có nhiều dấu chấm hoặc dấu xuống dòng.
- Điểm cắt theo dấu câu là một heuristic. Splitter không hiểu quan hệ chủ thể, điều kiện, heading hay ý nghĩa nghiệp vụ như con người. Nếu không tìm được dấu câu phù hợp, nó vẫn có thể cắt ở ranh giới token.

## 4. Các tham số của TokenTextSplitter

Các giá trị mặc định dưới đây theo tài liệu Spring AI 2.1.x:

| Tham số builder | Mặc định | Đơn vị | Ý nghĩa |
|---|---:|---|---|
| `withEncodingType(...)` | `CL100K_BASE` | Encoding | Bộ mã hóa token dùng để đếm token |
| `withChunkSize(...)` | `800` | Token | Kích thước mục tiêu của mỗi chunk |
| `withChunkOverlap(...)` | `0` | Token | Số token cuối chunk trước được lặp lại ở đầu chunk sau |
| `withMinChunkSizeChars(...)` | `350` | Ký tự | Độ dài tối thiểu trước khi splitter cân nhắc điểm cắt theo dấu câu |
| `withMinChunkLengthToEmbed(...)` | `5` | Ký tự | Độ dài tối thiểu để giữ chunk trong kết quả |
| `withMaxNumChunks(...)` | `10000` | Chunk | Số chunk tối đa tạo ra từ một nội dung |
| `withKeepSeparator(...)` | `true` | Boolean | Có giữ separator như newline trong chunk hay không |
| `withPunctuationMarks(...)` | `.`, `?`, `!`, newline | Ký tự | Các dấu được xem là điểm kết thúc có thể dùng để điều chỉnh chunk |

Các tham số có đơn vị khác nhau. `chunkSize` và `chunkOverlap` được tính bằng token; `minChunkSizeChars` và `minChunkLengthToEmbed` được tính bằng ký tự. Không được diễn giải `minChunkSizeChars=350` thành 350 token hoặc `chunkSize=800` thành 800 ký tự.

### 4.1. `chunkSize`: kích thước token mục tiêu

`chunkSize` đặt kích thước tối đa mục tiêu cho cửa sổ token trước khi splitter tìm điểm kết thúc phù hợp. Mặc định là 800 token. Chunk thực tế có thể ngắn hơn vì splitter điều chỉnh về dấu câu gần cuối cửa sổ.

Chunk nhỏ thường tập trung vào một ý và dễ khớp với câu hỏi cụ thể, nhưng có thể thiếu ngữ cảnh nếu câu trả lời phụ thuộc nhiều đoạn. Chunk lớn giữ được nhiều quan hệ trong cùng một đoạn, nhưng embedding có thể bị pha trộn nhiều chủ đề và context gửi cho LLM có thể chứa nhiều nội dung phụ.

Không có một `chunkSize` tối ưu cho mọi loại tài liệu. Có thể bắt đầu với giá trị mặc định 800 token, sau đó thử các mức nhỏ hơn hoặc lớn hơn trên tập câu hỏi đánh giá. Với tài liệu có nhiều điều khoản ngắn, có thể cần chunk nhỏ hơn; với tài liệu kỹ thuật có đoạn giải thích dài và nhiều điều kiện liên kết, chunk lớn hơn có thể giữ được ngữ cảnh tốt hơn.

### 4.2. `chunkOverlap`: phần nội dung lặp giữa các chunk

Mặc định overlap bằng 0. Khi đặt overlap, chunk tiếp theo bắt đầu sớm hơn vị trí kết thúc chunk trước một số token đã cấu hình. Ví dụ:

```text
Văn bản token:  [1 2 3 4 5 6 7 8 9 10 11 12 13 14 15]

chunkSize=8, chunkOverlap=2
Chunk 1:        [1 2 3 4 5 6 7 8]
Chunk 2:                      [7 8 9 10 11 12 13 14]
Chunk 3:                                            [13 14 15]
```

Overlap giúp giữ một phần ngữ cảnh quanh ranh giới. Nếu câu hoặc điều kiện bị cắt ở cuối chunk trước, phần lặp có thể giúp chunk sau chứa đủ thông tin để truy xuất độc lập. Trong ví dụ, token 7 và 8 xuất hiện ở cả hai chunk đầu.

Overlap cũng làm tăng số token phải embedding, số bản ghi lưu trữ và khả năng trả về các chunk gần như trùng nhau. Overlap phải không âm và nhỏ hơn `chunkSize`; giá trị quá lớn khiến nhiều nội dung bị lặp lại mà không tăng đáng kể độ bao phủ ngữ nghĩa. Nên bắt đầu với overlap nhỏ, chỉ tăng khi tập đánh giá cho thấy ranh giới chunk làm mất ngữ cảnh.

Tính năng overlap được bổ sung trong Spring AI 2.1.0. Khi dùng nhánh cũ hơn, hãy kiểm tra API của đúng phiên bản trước khi gọi `withChunkOverlap(...)`.

### 4.3. `minChunkSizeChars`: điều kiện tìm điểm cắt dấu câu

Splitter chỉ cân nhắc điểm cắt theo dấu câu sau khi phần chunk đã đạt số ký tự tối thiểu này. Giá trị mặc định là 350 ký tự. Tham số này giúp tránh cắt quá sớm ở một dấu câu xuất hiện ngay đầu cửa sổ token.

Ví dụ, nếu `minChunkSizeChars` là 350, dấu chấm xuất hiện ở ký tự thứ 120 sẽ không được chọn làm điểm kết thúc theo quy tắc này. Splitter tiếp tục tìm dấu phù hợp ở phần sau; nếu không có, nó có thể dùng ranh giới token.

Tham số này không quy định độ dài tối thiểu cuối cùng của mọi chunk. Nó chỉ ảnh hưởng đến việc chọn dấu câu trong quá trình điều chỉnh ranh giới.

### 4.4. `minChunkLengthToEmbed`: loại chunk quá ngắn

Giá trị mặc định là 5 ký tự. Chunk sau khi tách và xử lý separator phải dài hơn ngưỡng này mới được đưa vào kết quả theo logic hiện hành.

Tham số này giúp tránh tạo vector cho các mảnh quá ngắn như một dấu câu, ký hiệu hoặc dòng tiêu đề rỗng. Tuy nhiên, cần cân nhắc với dữ liệu có nội dung ngắn nhưng có ý nghĩa, chẳng hạn mã trạng thái, mã sản phẩm hoặc câu trả lời FAQ ngắn. Nếu đặt ngưỡng quá cao, những đơn vị thông tin hợp lệ có thể bị loại.

### 4.5. `maxNumChunks`: giới hạn số chunk

Mặc định là 10.000 chunk cho một nội dung đầu vào. Giới hạn này bảo vệ ứng dụng khỏi tài liệu cực lớn tạo ra quá nhiều bản ghi. Nếu đạt giới hạn, phần nội dung phía sau có thể chưa được xử lý. Pipeline nên theo dõi số chunk đầu ra và cảnh báo khi chạm ngưỡng, thay vì coi kết quả luôn bao phủ toàn bộ nguồn.

Nếu tài liệu có thể vượt ngưỡng, nên xử lý theo trang, chương hoặc đơn vị nguồn trước khi gọi splitter. Điều này vừa giảm áp lực bộ nhớ vừa giúp lưu vị trí nguồn chính xác hơn.

### 4.6. `keepSeparator`: giữ separator

Giá trị mặc định là `true`. Separator như newline có thể chứa thông tin cấu trúc: ranh giới đoạn, dòng danh sách hoặc phần trình bày. Giữ separator giúp chunk dễ đọc và tránh dính các dòng với nhau.

Khi đặt `false`, splitter có thể loại separator được xử lý trong quá trình chia. Điều này có thể hữu ích với một số nguồn nhiều newline thừa, nhưng cũng có thể làm mất dấu hiệu cấu trúc. Hãy so sánh nội dung thực tế của chunk trước khi chọn.

### 4.7. `encodingType`: chọn tokenizer encoding

Mặc định là `CL100K_BASE`; Spring AI hỗ trợ các encoding như `CL100K_BASE`, `P50K_BASE` và `O200K_BASE`. Encoding quyết định cách văn bản được chuyển thành token để tính kích thước chunk.

Nên chọn encoding gần với tokenizer của embedding model đang dùng. Nếu chọn encoding không phù hợp, `chunkSize` vẫn giới hạn theo tokenizer của splitter nhưng số token mà provider thực tế tính có thể khác. Vì vậy, cần để lại khoảng dự phòng và kiểm tra với model thật. Với provider không dùng các encoding được hỗ trợ sẵn, cân nhắc một splitter tùy chỉnh hoặc kiểm tra token count ở tầng provider trước khi gửi.

### 4.8. `punctuationMarks`: tùy chỉnh điểm kết thúc

Mặc định splitter sử dụng dấu chấm, dấu hỏi, dấu chấm than và newline. Với tài liệu tiếng Việt, có thể bổ sung dấu chấm phẩy hoặc dấu hai chấm khi chúng thường biểu thị ranh giới phù hợp trong corpus. Với tài liệu tiếng Trung hoặc Nhật, có thể thêm dấu câu tương ứng như `。`, `？`, `！`.

Không nên thêm quá nhiều ký tự tùy tiện. Một dấu phẩy thường không phải điểm kết thúc ý; nếu dùng dấu phẩy làm ranh giới, splitter có thể tạo chunk thiếu chủ ngữ hoặc điều kiện. Tài liệu kỹ thuật có thể cần giữ nguyên biểu thức, danh sách tham số hoặc đoạn code, nên cần đánh giá dấu câu theo loại nguồn.

## 5. Cấu hình TokenTextSplitter bằng builder

Ví dụ sau cấu hình splitter với chunk 800 token, không overlap và các mặc định được viết rõ để nhóm phát triển có thể review:

```java
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

public class ChunkingConfiguration {

    public TokenTextSplitter tokenTextSplitter() {
        return TokenTextSplitter.builder()
            .withChunkSize(800)
            .withMinChunkSizeChars(350)
            .withMinChunkLengthToEmbed(5)
            .withMaxNumChunks(10_000)
            .withKeepSeparator(true)
            .build();
    }
}
```

Trong ứng dụng Spring, có thể đăng ký splitter như một bean để dùng chung trong ingestion service:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

@Configuration
public class DocumentChunkingConfig {

    @Bean
    TokenTextSplitter tokenTextSplitter() {
        return TokenTextSplitter.builder()
            .withChunkSize(700)
            .withChunkOverlap(80)
            .withMinChunkSizeChars(300)
            .withMinChunkLengthToEmbed(10)
            .withMaxNumChunks(5_000)
            .withKeepSeparator(true)
            .build();
    }
}
```

Giá trị 700/80 trong ví dụ là cấu hình minh họa để thử nghiệm, không phải preset phù hợp cho mọi dự án. Overlap 80 token cần được tính vào ngân sách chunk và chi phí embedding.

## 6. Tùy chỉnh encoding và dấu câu cho tiếng Việt

Ví dụ dưới đây dùng `O200K_BASE` và thêm một số dấu câu thường gặp trong tài liệu tiếng Việt:

```java
import java.util.List;

import com.knuddels.jtokkit.api.EncodingType;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

public class VietnameseChunkingConfiguration {

    public TokenTextSplitter vietnameseSplitter() {
        return TokenTextSplitter.builder()
            .withEncodingType(EncodingType.O200K_BASE)
            .withChunkSize(800)
            .withChunkOverlap(60)
            .withMinChunkSizeChars(300)
            .withMinChunkLengthToEmbed(10)
            .withPunctuationMarks(List.of('.', '?', '!', ';', ':', '\n'))
            .withKeepSeparator(true)
            .build();
    }
}
```

`O200K_BASE` chỉ là lựa chọn minh họa. Nếu embedding provider dùng tokenizer khác, cần kiểm tra lại cách đếm token thực tế. Tiếng Việt có dấu và từ ghép có thể được tokenizer tách thành số token khác với số từ nhìn thấy; không nên dùng số từ hoặc số ký tự để suy ra token count.

Với tài liệu tiếng Việt, dấu chấm, hỏi, than và newline thường đủ để bắt đầu. Dấu hai chấm và chấm phẩy nên được thêm khi dữ liệu thực tế cho thấy chúng tạo ra ranh giới có ý nghĩa. Nếu tài liệu có nhiều bảng, danh sách, mã nguồn hoặc heading, hãy cân nhắc xử lý cấu trúc trước khi áp dụng token splitter.

## 7. Áp dụng splitter lên Document và đưa vào VectorStore

`TokenTextSplitter` triển khai `DocumentTransformer` và `Function<List<Document>, List<Document>>`. Có thể gọi `apply(...)` để biến danh sách tài liệu nguồn thành danh sách chunk.

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIngestionService {

    private final TokenTextSplitter splitter;
    private final VectorStore vectorStore;

    public KnowledgeIngestionService(
        TokenTextSplitter splitter,
        VectorStore vectorStore
    ) {
        this.splitter = splitter;
        this.vectorStore = vectorStore;
    }

    public void ingest(String sourceId, String text) {
        Document source = new Document(
            text,
            Map.of(
                "source_id", sourceId,
                "source_type", "plain_text",
                "language", "vi",
                "document_version", "1"
            )
        );

        List<Document> chunks = splitter.apply(List.of(source));
        if (chunks.isEmpty()) {
            throw new IllegalStateException(
                "Không tạo được chunk hợp lệ từ tài liệu " + sourceId
            );
        }

        vectorStore.add(chunks);
    }
}
```

`VectorStore.add(...)` tiếp nhận danh sách chunk và dùng embedding model được cấu hình trong vector store để tạo vector rồi lưu bản ghi. Ví dụ này minh họa luồng tối thiểu; hệ thống thật nên tạo `Document.id` ổn định cho từng chunk, ghi nhận `chunk_index`, tổng số chunk, vị trí nguồn và phiên bản chunking.

### Metadata được kế thừa như thế nào?

Spring AI `TokenTextSplitter` giữ metadata của `Document` nguồn và sao chép metadata đó sang các chunk được tạo ra. Điều này giúp `source_id`, `language` hoặc `document_version` tiếp tục có mặt sau khi chia.

Tuy nhiên, metadata được sao chép không đồng nghĩa mọi trường vị trí đều tự chính xác. Nếu `Document` nguồn đại diện cho cả một PDF nhiều trang, tất cả chunk có thể kế thừa cùng khoảng trang. Nếu cần citation chính xác, phải chia theo trang trước hoặc bổ sung logic xác định trang/mục tương ứng cho từng chunk.

Ngoài ra, `chunk_index` và `chunk_count` không tự được tạo như một schema nghiệp vụ hoàn chỉnh cho mọi ứng dụng. Hãy bổ sung sau khi có danh sách chunk, đồng thời kiểm tra splitter hoặc transformer ở phiên bản đang dùng có giữ `Document.id` và content formatter theo đúng yêu cầu hay không.

## 8. Chọn chunk size và overlap theo loại dữ liệu

Chunking cần được điều chỉnh theo cấu trúc và cách người dùng đặt câu hỏi. Bảng sau là gợi ý thử nghiệm ban đầu, không phải thông số cố định:

| Loại dữ liệu | Hướng thử nghiệm | Điều cần quan sát |
|---|---|---|
| FAQ, câu trả lời ngắn | Chunk nhỏ, overlap thấp hoặc bằng 0 | Không gộp nhiều câu trả lời độc lập vào một vector |
| Chính sách, quy định | Giữ trọn điều khoản và ngoại lệ; overlap nhỏ khi điều kiện kéo dài qua ranh giới | Chunk có đủ chủ thể, điều kiện và ngoại lệ |
| Tài liệu kỹ thuật | Giữ đoạn giải thích, heading và code block cùng nhau khi có thể | Không tách tên tham số khỏi phần giải thích hoặc ví dụ |
| Hướng dẫn dài theo bước | Cân nhắc chunk theo heading trước, sau đó giới hạn token | Các bước không bị mất thứ tự và tiền điều kiện |
| Transcript hoặc hội thoại | Giữ speaker, timestamp và ranh giới lượt nói | Không trộn nhiều người nói hoặc chủ đề không liên quan |

### Khi chunk quá nhỏ

- Một câu có thể bị tách thành các mảnh không còn đủ chủ ngữ hoặc đối tượng.
- Điều kiện và ngoại lệ có thể nằm ở chunk khác.
- Một câu hỏi cần nhiều bước giải thích có thể phải lấy quá nhiều chunk để tái dựng ngữ cảnh.
- Số vector tăng, làm tăng chi phí embedding và lưu trữ.

### Khi chunk quá lớn

- Một vector phải đại diện cho nhiều chủ đề cùng lúc.
- Tìm kiếm có thể trả đoạn dài chứa nhiều nội dung không liên quan.
- Context đưa vào LLM tăng, làm tăng token và độ trễ.
- Một phần bằng chứng cụ thể khó được định vị trong đoạn lớn.

### Khi overlap quá lớn

- Nhiều chunk lặp lại gần như cùng nội dung.
- Search có thể trả nhiều kết quả trùng ý, làm giảm độ đa dạng của context.
- Số token được embedding và dung lượng index tăng.
- Cần loại trùng hoặc giới hạn kết quả theo nguồn để tránh lặp bằng chứng.

Nên đo cả chất lượng retrieval lẫn chất lượng câu trả lời. Chỉ nhìn vào độ dài chunk hoặc số lượng chunk không thể kết luận cấu hình tốt.

## 9. Những giới hạn cần biết của TokenTextSplitter

`TokenTextSplitter` phù hợp khi cần kiểm soát kích thước token và có văn bản tương đối tuyến tính. Tuy nhiên, có những trường hợp cần xử lý cấu trúc trước hoặc dùng chiến lược khác:

1. **Bảng biểu:** cắt giữa các hàng hoặc cột có thể làm mất quan hệ giữa giá trị và tiêu đề. Nên chuyển bảng thành dạng text có cấu trúc hoặc chia theo nhóm hàng trước.
2. **Code block:** dấu chấm, dấu chấm phẩy và newline có thể là cú pháp chứ không phải ranh giới ngữ nghĩa. Cân nhắc parser theo ngôn ngữ hoặc giữ code block nguyên vẹn.
3. **Tài liệu phân cấp:** splitter không tự hiểu heading cấp 1, 2, 3. Có thể chia theo heading trước, sau đó áp dụng token splitter cho từng mục.
4. **Tài liệu đa trang:** metadata trang được kế thừa từ document nguồn; cần định vị lại nếu chunk vượt ranh giới trang.
5. **Ngôn ngữ và tokenizer:** encoding mặc định không bảo đảm đếm đúng token của mọi provider. Cần xác nhận bằng tokenizer thực tế hoặc dành khoảng dự phòng.
6. **Nội dung nhỏ:** văn bản không vượt `chunkSize` sẽ không được chia theo dấu câu, dù có nhiều câu. Nếu muốn mỗi câu thành một document, cần splitter theo câu riêng.
7. **Giới hạn `maxNumChunks`:** tài liệu cực dài có thể bị dừng trước khi xử lý hết. Cần theo dõi số chunk và chia nguồn thành các đơn vị nhỏ hơn.

Nếu yêu cầu chia theo cấu trúc hoặc ý nghĩa phức tạp, có thể kết hợp nhiều transformer: parser theo định dạng, chia theo heading/section, sau đó dùng `TokenTextSplitter` để bảo đảm kích thước token. Với semantic chunking, ứng dụng cần một chiến lược khác có thể đánh giá độ tương đồng giữa các câu hoặc đoạn; `TokenTextSplitter` không thực hiện phép đánh giá đó.

## 10. Kiểm tra kết quả chunking

Sau khi gọi `apply`, không nên lập chỉ mục ngay mà không quan sát kết quả. Có thể ghi nhận các thống kê sau:

| Chỉ số | Mục đích |
|---|---|
| Số chunk trên mỗi document | Phát hiện tài liệu tạo quá nhiều hoặc quá ít chunk |
| Số token trung bình, nhỏ nhất và lớn nhất | Xác nhận kích thước thực tế gần với mục tiêu |
| Tỷ lệ chunk bị loại do quá ngắn | Phát hiện nội dung bị mất bởi `minChunkLengthToEmbed` |
| Tỷ lệ tài liệu chạm `maxNumChunks` | Phát hiện nguy cơ nội dung chưa được xử lý hết |
| Tỷ lệ overlap và nội dung trùng lặp | Đánh giá chi phí và độ đa dạng kết quả |
| Metadata completeness | Đảm bảo source, page, section, language và version còn trên từng chunk |

Nên lấy mẫu chunk đầu, giữa và cuối của mỗi loại tài liệu để đọc thủ công. Kiểm tra chunk có mở đầu rõ ràng, giữ trọn điều kiện, không bắt đầu bằng đại từ thiếu tham chiếu và không kết thúc giữa một danh sách hoặc câu quan trọng.

Sau đó chạy tập truy vấn tham chiếu để so sánh các cấu hình. Các chỉ số có thể dùng gồm Recall@K, Precision@K, MRR hoặc nDCG cho retrieval; đồng thời đánh giá câu trả lời có đủ bằng chứng và có trích dẫn đúng nguồn hay không. Theo dõi thêm số token context, độ trễ và chi phí embedding trên mỗi tài liệu.

## 11. Ví dụ so sánh cấu hình

Giả sử một tài liệu hướng dẫn có 6.000 token. Có thể thử ba cấu hình để xem tác động:

| Cấu hình | `chunkSize` | `chunkOverlap` | Số chunk dự kiến | Đánh đổi |
|---|---:|---:|---|---|
| A | 400 | 0 | Nhiều hơn | Đoạn tập trung, ít context ở ranh giới |
| B | 800 | 0 | Ít hơn | Giữ được đoạn dài, có thể mất liên kết ở ranh giới |
| C | 800 | 80 | Nhiều hơn B | Giữ context quanh ranh giới, tăng token lặp |

Số chunk thực tế không thể tính chính xác chỉ bằng phép chia 6.000 cho `chunkSize`, vì splitter điều chỉnh ranh giới theo dấu câu, loại chunk ngắn và giới hạn số chunk. Bảng trên chỉ thể hiện xu hướng tương đối.

Khi đánh giá, giữ nguyên tập câu hỏi, embedding model, vector store, topK và các điều kiện filter giữa các lần thử. Chỉ thay cấu hình chunking để có thể quy kết thay đổi chất lượng retrieval cho đúng nguyên nhân. Khi chọn được cấu hình, ghi lại phiên bản chunking để có thể tái tạo index về sau.

## 12. Checklist trước khi đưa chunk vào VectorStore

- [ ] Đã xác định loại tài liệu và cấu trúc cần giữ trước khi chia.
- [ ] Đã chọn encoding gần với tokenizer của embedding model.
- [ ] `chunkSize` nằm trong giới hạn input của model và có khoảng dự phòng.
- [ ] `chunkOverlap` nhỏ hơn `chunkSize` và có lý do rõ ràng.
- [ ] Hiểu đúng đơn vị token của `chunkSize`/`chunkOverlap` và đơn vị ký tự của hai tham số min.
- [ ] Dấu câu phù hợp với ngôn ngữ và loại nội dung.
- [ ] `keepSeparator` không làm mất cấu trúc cần thiết.
- [ ] Không có chunk rỗng hoặc chunk quá ngắn ngoài dự kiến.
- [ ] Không có tài liệu chạm `maxNumChunks` mà không được cảnh báo.
- [ ] Metadata nguồn được kế thừa; metadata vị trí được cập nhật chính xác theo từng chunk.
- [ ] Đã kiểm tra mẫu chunk đầu, giữa và cuối bằng mắt.
- [ ] Đã đánh giá Recall@K/Precision@K hoặc các chỉ số retrieval trên tập truy vấn đại diện.
- [ ] Đã đo số vector, chi phí embedding, dung lượng index và token context.
- [ ] Đã lưu cấu hình và phiên bản chunking để tái lập ingestion.

`TokenTextSplitter` cung cấp một cách chuẩn hóa để chia tài liệu theo ngân sách token và điều chỉnh ranh giới bằng dấu câu. Kết quả tốt phụ thuộc vào việc chọn đúng encoding, chunk size, overlap và quy tắc separator cho dữ liệu thực tế. Hãy xem chunking là một phần của chất lượng retrieval: đọc kết quả, đo bằng tập truy vấn và chỉ sau đó mới lập chỉ mục hàng loạt.

## 13. Tài liệu tham khảo

- [Spring AI — ETL Pipeline và TokenTextSplitter](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): thuật toán, builder, tham số, encoding, punctuation, overlap và metadata preservation.
- [Spring AI 2.1.0 GA — thông báo phát hành](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): bổ sung chunk overlap cho `TokenTextSplitter` trong dòng 2.1.
- [TokenTextSplitter API — Spring AI 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/transformer/splitter/TokenTextSplitter.html): builder và API của lớp chia token.
- [TextSplitter API — Spring AI 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/transformer/splitter/TextSplitter.html): `DocumentTransformer`, `apply` và `split`.
