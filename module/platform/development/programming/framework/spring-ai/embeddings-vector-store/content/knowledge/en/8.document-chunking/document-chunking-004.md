# Điều chỉnh kích thước đoạn, độ dài tối thiểu và giới hạn số đoạn

Trước khi đưa tài liệu vào `VectorStore`, ứng dụng Spring AI thường chia nội dung thành các đoạn nhỏ (chunk). Kích thước đoạn quyết định lượng ngữ cảnh được embedding cùng nhau, số lượng vector được tạo và độ dài nội dung có thể được truy xuất trong một lần tìm kiếm. Đoạn quá dài có thể gom nhiều chủ đề vào cùng một vector; đoạn quá ngắn dễ mất ngữ cảnh và tạo ra nhiều kết quả rời rạc.

Spring AI cung cấp `TokenTextSplitter` để chia `Document` theo số token và cho phép điều chỉnh kích thước mục tiêu, độ dài ký tự tối thiểu, số chunk tối đa, phần chồng lặp và dấu câu dùng làm điểm ngắt. Trong module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, các tham số này cần được chọn cùng với embedding model, cấu trúc tài liệu và ngân sách truy xuất của ứng dụng.

## 1. Vì sao cần điều chỉnh kích thước chunk?

Embedding model chuyển nội dung được cung cấp thành một vector. Nếu một chunk chứa nhiều chủ đề không liên quan, vector của nó có thể biểu diễn một hỗn hợp ý nghĩa và làm giảm độ chính xác khi tìm kiếm. Nếu chunk chỉ có vài từ rời rạc, vector có thể thiếu ngữ cảnh để phân biệt với những nội dung tương tự.

Kích thước chunk cũng ảnh hưởng đến chi phí và độ trễ:

- Chunk nhỏ tạo nhiều vector hơn cho cùng một tài liệu, làm tăng lượng nội dung phải embedding, dung lượng lưu trữ và số bản ghi phải quản lý.
- Chunk lớn thường tạo ít vector hơn, nhưng mỗi kết quả truy xuất chứa nhiều văn bản hơn và có thể đưa thông tin không liên quan vào prompt.
- Chunk quá ngắn có thể làm mất mối liên hệ giữa tiêu đề, điều kiện và phần giải thích.
- Chunk quá dài có thể vượt giới hạn đầu vào của embedding model hoặc chiếm quá nhiều context window của chat model ở bước RAG.

Không có một kích thước phù hợp cho mọi loại tài liệu. Một đoạn trong hướng dẫn vận hành, một điều khoản chính sách, một bài viết dài và một khối code có cấu trúc khác nhau. Hãy bắt đầu từ đặc điểm dữ liệu, sau đó đánh giá kết quả truy xuất trên tập câu hỏi thực tế.

## 2. TokenTextSplitter và các tham số chính

`TokenTextSplitter` là một `DocumentTransformer`, nhận `List<Document>` và trả về danh sách các document đã chia đoạn. Trong Spring AI 2.1.0, nên tạo splitter bằng builder:

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withMinChunkSizeChars(350)
    .withMinChunkLengthToEmbed(20)
    .withMaxNumChunks(5000)
    .withKeepSeparator(true)
    .build();

List<Document> chunks = splitter.apply(documents);
```

Các tham số quan trọng:

| Tham số | Đơn vị | Giá trị mặc định | Ý nghĩa |
|---|---:|---:|---|
| `chunkSize` | token | 800 | Kích thước mục tiêu của mỗi chunk |
| `minChunkSizeChars` | ký tự | 350 | Ngưỡng ký tự trước khi splitter tìm điểm ngắt theo dấu câu trong chunk vượt giới hạn token |
| `minChunkLengthToEmbed` | ký tự | 5 | Chỉ giữ chunk có độ dài lớn hơn ngưỡng này để embedding |
| `maxNumChunks` | chunk | 10.000 | Số chunk tối đa được tạo từ một nội dung đầu vào |
| `chunkOverlap` | token | 0 | Số token cuối của chunk trước được lặp lại ở đầu chunk tiếp theo |
| `encodingType` | kiểu tokenizer | `CL100K_BASE` | Encoding dùng để đếm token |
| `keepSeparator` | boolean | `true` | Giữ dấu phân cách như ký tự xuống dòng trong chunk |
| `punctuationMarks` | ký tự | `.`, `?`, `!`, `\n` | Các dấu được dùng để tìm điểm ngắt câu |

Các constructor của `TokenTextSplitter` đã được đánh dấu deprecated trong dòng API hiện hành; sử dụng `TokenTextSplitter.builder()` giúp cấu hình dễ đọc và tương thích với hướng phát triển của thư viện.

## 3. Phân biệt token và ký tự

`chunkSize` tính theo token, trong khi `minChunkSizeChars` và `minChunkLengthToEmbed` tính theo ký tự. Hai đơn vị này không thể quy đổi bằng một tỷ lệ cố định.

Token là đơn vị mà tokenizer dùng để biểu diễn văn bản cho mô hình. Một từ có thể tương ứng với một token hoặc nhiều token; dấu câu, khoảng trắng, tiếng Việt có dấu, tên riêng và mã nguồn đều ảnh hưởng đến cách tách token. Vì vậy, 800 token không đồng nghĩa với 800 từ hay 800 ký tự.

`TokenTextSplitter` mặc định sử dụng encoding `CL100K_BASE` từ thư viện `jtokkit`. Builder hỗ trợ một số encoding khác như `P50K_BASE` và `O200K_BASE`. Nên chọn encoding phù hợp với tokenizer của model đang dùng nếu provider và cấu hình mô hình có yêu cầu cụ thể.

Ví dụ, hai đoạn có cùng 800 ký tự có thể có số token khác nhau:

- Đoạn văn tiếng Việt có nhiều từ ghép, dấu câu, mã định danh hoặc thuật ngữ tiếng Anh xen kẽ.
- Đoạn code có nhiều ký hiệu, dấu ngoặc, dấu chấm và tên biến.

Do đó, hãy kiểm tra số token trên dữ liệu đại diện và không dùng số ký tự làm đại diện chính xác cho giới hạn token của model.

## 4. Điều chỉnh chunkSize

`chunkSize` đặt kích thước mục tiêu theo token. Giá trị mặc định của `TokenTextSplitter` là 800 token. Có thể tăng hoặc giảm theo đặc điểm nội dung:

- **Giảm chunkSize:** phù hợp khi tài liệu chứa nhiều chủ đề ngắn, cần truy xuất chi tiết hoặc giới hạn lượng context đưa vào chat model. Đổi lại, số vector và chi phí embedding có thể tăng.
- **Tăng chunkSize:** phù hợp khi một ý nghĩa cần nhiều đoạn giải thích liên tục, ví dụ quy trình có điều kiện và các bước phụ thuộc nhau. Đổi lại, kết quả có thể chứa nhiều nội dung ngoài câu hỏi.

Ví dụ cấu hình mục tiêu 600 token:

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(600)
    .build();
```

Giả sử một chính sách có phần định nghĩa, điều kiện áp dụng và quy trình thực hiện. Nếu mỗi phần ngắn, chunk nhỏ có thể giúp tìm đúng mục. Nếu một điều kiện chỉ có ý nghĩa khi đi cùng phần giải thích ngay sau đó, chunk quá nhỏ có thể tách chúng ra. Khi tăng chunkSize, kết quả giữ được ngữ cảnh nhưng có thể làm vector đại diện cho nhiều ý hơn.

Kích thước chunk cũng cần nằm trong giới hạn của embedding model. Không nên chọn một giá trị sát giới hạn tối đa của provider, vì còn có thể có metadata được đưa vào nội dung, khác biệt tokenizer và sai số giữa cách đếm của splitter với tokenizer dịch vụ. Hãy chừa khoảng dự phòng và kiểm thử bằng request thật.

## 5. Điều chỉnh minChunkSizeChars

`minChunkSizeChars` là ngưỡng ký tự liên quan đến việc tìm vị trí ngắt theo dấu câu. Khi văn bản vượt `chunkSize`, splitter giải mã phần token thành text rồi tìm một dấu câu phù hợp sau khi đã có ít nhất số ký tự được chỉ định. Nếu tìm được, chunk được cắt tại vị trí đó để giữ câu hoặc phần văn bản tương đối trọn vẹn.

Giá trị mặc định là 350 ký tự. Có thể tăng ngưỡng để tránh tạo điểm ngắt quá sớm hoặc giảm ngưỡng nếu tài liệu có các câu ngắn và cần tách gần hơn với ranh giới câu.

Ví dụ:

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withMinChunkSizeChars(250)
    .build();
```

Điểm cần phân biệt: `minChunkSizeChars` không phải cam kết rằng mọi chunk đầu ra đều có ít nhất 250 ký tự. Đây là ngưỡng để tìm điểm ngắt câu trong một chunk đã vượt giới hạn token. Chunk cuối cùng hoặc văn bản ngắn vẫn có thể ngắn hơn ngưỡng này.

Nếu không tìm thấy dấu câu phù hợp sau ngưỡng ký tự, splitter vẫn phải xử lý phần token theo cơ chế chia đoạn của nó. Vì vậy, không nên dựa vào tham số này để bảo đảm mỗi đoạn kết thúc ở một câu hoàn chỉnh.

## 6. Điều chỉnh minChunkLengthToEmbed

`minChunkLengthToEmbed` quyết định các chunk quá ngắn có được đưa vào kết quả hay không. Đơn vị là ký tự; mặc định là 5. Sau khi splitter cắt và trim nội dung, chunk chỉ được thêm vào danh sách nếu độ dài của nó lớn hơn giá trị này.

Tham số này giúp loại bỏ những mảnh quá ngắn như dấu câu đơn lẻ, vài ký tự thừa hoặc phần nội dung không đủ ý nghĩa để tạo embedding.

Ví dụ, với ngưỡng 20 ký tự:

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withMinChunkLengthToEmbed(20)
    .build();
```

Chunk có độ dài không vượt quá 20 ký tự sẽ không được đưa vào kết quả. Hãy thận trọng khi tăng ngưỡng: một tiêu đề ngắn, mã lỗi hoặc tên sản phẩm có thể là dữ liệu tìm kiếm quan trọng dù độ dài nhỏ. Nếu cần giữ các trường ngắn này, có thể kết hợp chúng với nội dung mô tả trước khi chia đoạn hoặc xử lý bằng một nhánh lập chỉ mục riêng.

`minChunkLengthToEmbed` khác với `minChunkSizeChars`: tham số thứ nhất lọc chunk ngắn sau khi chia; tham số thứ hai ảnh hưởng đến vị trí tìm điểm ngắt khi chunk vượt số token mục tiêu.

## 7. Giới hạn số chunk bằng maxNumChunks

`maxNumChunks` đặt giới hạn số chunk tối đa được tạo từ một nội dung đầu vào (mỗi `Document`). Giá trị mặc định là 10.000. Đây là giới hạn bảo vệ khi xử lý tài liệu rất dài hoặc dữ liệu bất thường có thể tạo ra số lượng chunk lớn.

Ví dụ giới hạn ở 2.000 chunk:

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withMaxNumChunks(2000)
    .build();
```

Khi đạt giới hạn, quá trình chia nội dung của document đó dừng dù nguồn có thể còn phần chưa được chuyển thành chunk. Do đó, `maxNumChunks` không phải công cụ để chọn một lượng dữ liệu tùy ý và bỏ qua phần còn lại mà không theo dõi.

Trong pipeline nạp dữ liệu, nên ghi nhận số chunk tạo ra cho từng tài liệu. Nếu nhiều tài liệu thường xuyên chạm giới hạn, hãy xem lại nguồn đầu vào, chunkSize, quy trình chia tài liệu theo cấu trúc và cách chia batch. Với một tài liệu cực dài, có thể chia thành các phần logic trước khi đưa từng phần qua splitter.

Không nên đặt `maxNumChunks` quá lớn chỉ để tránh cắt cụt. Một giới hạn cao có thể cho phép một file bất thường tạo ra hàng chục nghìn nội dung cần embedding, làm tăng thời gian, chi phí và áp lực bộ nhớ. Cần đặt giới hạn theo ngân sách xử lý và có cảnh báo khi số chunk tiến gần giới hạn.

## 8. Chunk overlap và dấu câu

### Chunk overlap

Theo mặc định, các chunk liền nhau không chia sẻ nội dung. Nếu một câu bị cắt đúng ở ranh giới, phần trước và phần sau có thể không chứa đủ thông tin để hiểu trọn ý. `chunkOverlap` cho phép lặp lại một số token cuối của chunk trước ở đầu chunk kế tiếp.

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withChunkOverlap(100)
    .build();
```

Với overlap 100 token, chunk tiếp theo bắt đầu từ phần token cuối đã xuất hiện ở chunk trước. Số token overlap được tính trong `chunkSize`, do đó chunk không vượt quá kích thước mục tiêu. Giá trị overlap phải từ 0 trở lên và nhỏ hơn `chunkSize`.

Overlap có thể giữ lại ngữ cảnh quanh ranh giới, nhưng cũng làm nội dung lặp trong vector store. Các token lặp lại được gửi đi embedding và lưu trong từng chunk có chứa chúng, làm tăng số token xử lý và dung lượng. Không nên chọn overlap lớn nếu các đoạn đã có ranh giới tự nhiên rõ ràng.

### Dấu câu dùng để ngắt đoạn

Mặc định, splitter tìm các dấu `.`, `?`, `!` và ký tự xuống dòng `\n`. Có thể tùy chỉnh bằng `withPunctuationMarks()`:

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withMinChunkSizeChars(300)
    .withPunctuationMarks(List.of('.', '?', '!', ';', ':', '\n'))
    .build();
```

Với tài liệu tiếng Việt, có thể bổ sung dấu chấm phẩy hoặc dấu hai chấm nếu chúng thường đánh dấu ranh giới giữa các ý. Hãy chọn danh sách ngắn và phù hợp với cấu trúc tài liệu. Nếu đưa một ký tự xuất hiện quá thường xuyên vào danh sách, splitter có thể cắt ở vị trí không có ý nghĩa.

Việc tìm dấu câu chỉ áp dụng khi văn bản có số token vượt `chunkSize`. Văn bản có số token bằng hoặc nhỏ hơn kích thước mục tiêu được giữ thành một chunk, không bị tách chỉ vì có dấu câu. `TokenTextSplitter` dùng quy tắc dấu câu để cải thiện ranh giới; nó không phân tích ngữ nghĩa sâu như một mô hình AI.

## 9. Cấu hình đầy đủ trong Spring Boot

Có thể tạo splitter thành một bean để các service nạp dữ liệu dùng chung một cấu hình:

```java
import java.util.List;

import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class DocumentChunkingConfiguration {

    @Bean
    TokenTextSplitter tokenTextSplitter() {
        return TokenTextSplitter.builder()
            .withChunkSize(800)
            .withMinChunkSizeChars(350)
            .withMinChunkLengthToEmbed(20)
            .withMaxNumChunks(5000)
            .withChunkOverlap(80)
            .withKeepSeparator(true)
            .withPunctuationMarks(List.of('.', '?', '!', ';', ':', '\n'))
            .build();
    }
}
```

Ví dụ này là cấu hình khởi đầu để minh họa cách phối hợp các tham số. Giá trị phù hợp cần được xác định bằng dữ liệu và metric của hệ thống. Nếu dùng encoding khác mặc định, có thể cấu hình `withEncodingType(EncodingType.O200K_BASE)` và import `com.knuddels.jtokkit.api.EncodingType`.

Service có thể áp dụng splitter trước khi ghi vào vector store:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class DocumentIndexingService {

    private final TokenTextSplitter splitter;
    private final VectorStore vectorStore;

    public DocumentIndexingService(
            TokenTextSplitter splitter,
            VectorStore vectorStore) {
        this.splitter = splitter;
        this.vectorStore = vectorStore;
    }

    public int index(List<Document> documents) {
        List<Document> chunks = splitter.apply(documents);
        if (chunks.isEmpty()) {
            return 0;
        }

        vectorStore.add(chunks);
        return chunks.size();
    }
}
```

`TokenTextSplitter` giữ metadata của document gốc và sao chép metadata đó sang các chunk được tạo ra từ document. Nhờ vậy, các trường như `source`, `documentId`, `category` hoặc `tenantId` vẫn có thể được dùng để truy vết và lọc kết quả. Nếu cần số thứ tự chunk, version hoặc định danh riêng cho từng chunk, hãy bổ sung metadata đó bằng một bước xử lý rõ ràng sau khi chia đoạn.

## 10. Chọn giá trị ban đầu và đánh giá kết quả

Một cách thực tế là tạo vài cấu hình thử nghiệm và chạy cùng một tập truy vấn đã gắn nhãn. Ví dụ:

| Cấu hình thử | chunkSize | minChunkSizeChars | minChunkLengthToEmbed | maxNumChunks | overlap |
|---|---:|---:|---:|---:|---:|
| Đoạn ngắn | 400 | 200 | 20 | 5.000 | 40 |
| Cân bằng | 800 | 350 | 20 | 5.000 | 80 |
| Đoạn dài | 1.200 | 500 | 30 | 5.000 | 100 |

Đây là các cấu hình thí nghiệm, không phải ngưỡng tối ưu chung. Khi so sánh, hãy giữ nguyên embedding model, vector store, metadata filter và tập truy vấn để biết khác biệt đến từ chunking.

Đánh giá ít nhất các khía cạnh sau:

- **Recall@k:** chunk chứa thông tin cần thiết có xuất hiện trong top-k kết quả hay không.
- **MRR hoặc nDCG:** đoạn phù hợp có được xếp ở vị trí cao hay không.
- **Độ đầy đủ ngữ cảnh:** chunk có giữ điều kiện, định nghĩa và phần giải thích cần thiết để trả lời câu hỏi không.
- **Độ nhiễu:** kết quả có chứa nhiều nội dung không liên quan chỉ vì nằm gần đoạn đúng trong tài liệu nguồn không.
- **Chi phí lập chỉ mục:** số chunk, số token embedding, thời gian xử lý và dung lượng vector tăng bao nhiêu.
- **Chi phí truy vấn:** tổng số token của các chunk được đưa vào prompt và độ trễ sinh câu trả lời.

Đừng chỉ đánh giá bằng số chunk tạo ra. Một cấu hình tạo ít chunk hơn có thể giảm chi phí nhưng làm mất khả năng tìm các chi tiết nhỏ; cấu hình tạo nhiều chunk hơn có thể tăng recall nhưng đưa nhiều kết quả trùng lặp vào context.

## 11. Các lỗi thường gặp khi điều chỉnh chunking

| Hiện tượng | Nguyên nhân có thể gặp | Hướng xử lý |
|---|---|---|
| Chunk vẫn dài hơn giới hạn mong muốn | Nhầm token với ký tự hoặc dùng tokenizer khác | Kiểm tra encoding và giới hạn token thực tế của provider |
| Chunk bị cắt giữa câu | Không có dấu ngắt phù hợp trong phần text được kiểm tra | Tùy chỉnh punctuation marks, tăng overlap hoặc thay cách chia theo cấu trúc |
| Nhiều chunk rất ngắn bị bỏ | `minChunkLengthToEmbed` đặt quá cao hoặc tài liệu có nhiều tiêu đề ngắn | Giảm ngưỡng hoặc kết hợp tiêu đề với nội dung liên quan trước khi split |
| Số chunk quá lớn | chunkSize quá nhỏ, tài liệu dài hoặc overlap cao | Tăng chunkSize, giảm overlap hoặc chia nguồn theo cấu trúc |
| Phần cuối tài liệu không được lập chỉ mục | Đã chạm `maxNumChunks` | Theo dõi số chunk, tăng giới hạn có kiểm soát hoặc xử lý tài liệu thành các phần logic |
| Kết quả tìm kiếm thiếu ngữ cảnh | Chunk quá nhỏ hoặc ranh giới tách rời điều kiện và phần giải thích | Tăng chunkSize, thêm overlap hoặc điều chỉnh ranh giới theo cấu trúc |
| Kết quả chứa nhiều nội dung thừa | Chunk quá lớn hoặc truy xuất quá nhiều kết quả | Giảm chunkSize, điều chỉnh topK và đánh giá lại retrieval |

Khi thay đổi cấu hình chunking cho dữ liệu đã lập chỉ mục, cần tạo lại các chunk và embedding tương ứng. Nếu tiếp tục truy vấn trên chỉ mục được tạo bằng cấu hình cũ trong khi nạp dữ liệu bằng cấu hình mới, kích thước và ranh giới nội dung sẽ không nhất quán.

## 12. Quy trình tinh chỉnh đề xuất

1. Xác định giới hạn token của embedding model và chat model dùng trong ứng dụng.
2. Chọn một tập tài liệu đại diện gồm văn bản ngắn, dài, nhiều tiêu đề, danh sách, bảng và nội dung tiếng Việt pha thuật ngữ.
3. Bắt đầu với cấu hình mặc định hoặc một cấu hình tham chiếu, ghi lại số chunk và độ dài token/ký tự của chúng.
4. Thay đổi từng nhóm tham số: chunkSize, ngưỡng ký tự, maxNumChunks và overlap; tránh thay mọi tham số cùng lúc.
5. Lập chỉ mục lại trong một collection hoặc namespace thử nghiệm và chạy cùng tập truy vấn có nhãn.
6. So sánh chất lượng xếp hạng, độ đầy đủ ngữ cảnh, chi phí embedding, dung lượng lưu trữ và độ trễ.
7. Chọn cấu hình đạt yêu cầu, ghi lại phiên bản splitter và cấu hình cùng metadata của lần lập chỉ mục.

Kích thước chunk là một phần của thiết kế truy xuất. Khi điều chỉnh đúng `chunkSize`, `minChunkSizeChars`, `minChunkLengthToEmbed` và `maxNumChunks`, ứng dụng có thể cân bằng giữa khả năng tìm đúng đoạn, ngữ cảnh cần thiết, số vector và chi phí vận hành.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – ETL Pipeline và TokenTextSplitter](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI 2.1.0 – Document Transformers](https://docs.spring.io/spring-ai/reference/rag/etl/transformers.html)
- [Spring AI 2.1.x API – TokenTextSplitter](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/transformer/splitter/TokenTextSplitter.html)
- [Spring AI 2.1.x API – TokenTextSplitter.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/transformer/splitter/TokenTextSplitter.Builder.html)
