# Lựa chọn mô hình embedding tương thích với kho vector trong Spring AI

## 1. Vì sao chọn embedding model là một quyết định về kiến trúc bộ nhớ?

Một trợ lý học tập dùng Spring AI thường giữ một số lượt hỏi–đáp gần đây trong `ChatMemory`. Khi cuộc hội thoại kéo dài hàng trăm lượt, `MessageWindowChatMemory` có thể loại các message cũ để tiết kiệm ngữ cảnh. Tuy nhiên, người học vẫn có thể hỏi:

> “Tuần trước tôi đã chọn cơ sở dữ liệu nào cho dự án? Nhắc lại lý do giúp tôi.”

Nếu sự kiện “chọn PostgreSQL vì đã có hạ tầng và muốn dùng JDBC” nằm ngoài cửa sổ, ứng dụng có thể lưu một **mẩu ký ức ngữ nghĩa** và truy hồi lại khi cần. Quy trình thường là:

1. Chọn thông tin được phép ghi nhớ, ví dụ một quyết định đã được người dùng xác nhận.
2. Tạo biểu diễn vector bằng **embedding model**.
3. Lưu vector cùng nội dung, nguồn, định danh hội thoại và metadata truy cập trong **Vector Store**.
4. Khi có câu hỏi mới, dùng một embedding model **tương thích** để biểu diễn truy vấn.
5. Tìm các vector gần nhau theo metric được cấu hình và lọc đúng quyền truy cập.
6. Chọn thông tin có liên quan để bổ sung vào prompt bên cạnh lịch sử ngắn hạn từ `ChatMemory`.

Nếu mô hình embedding tạo ra vector 1.024 chiều nhưng collection của kho vector được thiết lập để nhận 768 chiều, thao tác lưu hoặc tìm kiếm có thể lỗi. Nguy hiểm hơn, ngay cả khi hai model đều tạo 768 chiều, chúng có thể nằm trong **hai không gian ngữ nghĩa khác nhau**, khiến kết quả tìm kiếm sai mà không báo lỗi.

Bài thuộc chương **Bộ nhớ ngữ nghĩa** trong module **SPRING_AI_MEMORY_ADVISORS**, với phạm vi học quản lý lịch sử hội thoại qua `ChatMemory`, `ChatMemoryRepository` và các Advisor gắn với `ChatClient`; đồng thời sử dụng Vector Store cho trí nhớ dài hạn, kiểm soát quyền riêng tư, chi phí và tính nhất quán.

**Mục tiêu bài:** chọn một embedding model phù hợp với dữ liệu, nhu cầu tiếng Việt và cấu hình kho vector; giữ cho quá trình **ghi ký ức → truy hồi ký ức** tương thích trong suốt vòng đời triển khai.

### Sau bài học, bạn có thể

- Giải thích vì sao **cùng số chiều** là điều kiện cần nhưng chưa đủ để hai embedding model tương thích.
- Kiểm tra dimension, metric, kiểu vector, độ chuẩn hóa, phân đoạn văn bản và khả năng hỗ trợ tiếng Việt.
- Kết nối `EmbeddingModel` với `VectorStore` trong Spring AI và kiểm thử việc ghi/truy hồi.
- Xác định tiêu chí lựa chọn giữa model đa ngôn ngữ, model chuyên biệt, model lưu trú nội bộ và dịch vụ embedding qua API.
- Thiết kế metadata để phân tách dữ liệu theo người dùng/tenant/conversation và hỗ trợ xóa ký ức.
- Lập kế hoạch chuyển model/đổi dimension bằng re-embedding, index mới, đối chiếu chất lượng và cutover có kiểm soát.

## 2. Phân biệt ChatMemory, embedding và Vector Store

Ba thành phần này giải quyết ba vấn đề khác nhau:

| Thành phần | Trả lời câu hỏi gì? | Dữ liệu trọng tâm | Hạn chế |
| --- | --- | --- | --- |
| `ChatMemory` / `ChatMemoryRepository` | “Các thông điệp còn được giữ của cuộc trò chuyện này là gì?” | `UserMessage`, `AssistantMessage` và các message khác theo `conversationId` | Có thể giới hạn cửa sổ; không tự tìm theo ý nghĩa |
| `EmbeddingModel` | “Văn bản này được biểu diễn thành vector số nào?” | Mảng số thực có số chiều và không gian biểu diễn xác định | Không phải bộ nhớ, không tự lưu vector hoặc quyết định quyền truy cập |
| `VectorStore` | “Những đoạn nội dung đã lập chỉ mục nào gần truy vấn này về mặt ngữ nghĩa?” | Vector + document/text + metadata + index | Không tự có thứ tự hội thoại, không bảo đảm kết quả luôn đúng sự thật |
| Memory/Retrieval Advisor | “Thông tin nào nên được ghép vào lần gọi ChatClient này?” | Request, context, ký ức được chọn | Không tự sửa lỗi cấu hình model/index, không thay kiểm tra quyền |

Một mô hình hệ thống:

```mermaid
flowchart LR
    U[Người dùng hỏi] --> C[ChatClient]
    C --> M[Memory Advisor]
    M <--> H[(ChatMemoryRepository)]
    C --> R[Semantic retrieval]
    R --> E[EmbeddingModel: query]
    E --> V[(Vector Store)]
    V --> R
    R --> P[Chọn ký ức theo relevance và quyền]
    M --> P
    P --> L[ChatModel]
    L --> O[Assistant response]
```

Sơ đồ thể hiện **vai trò logic**, không hàm ý mọi thành phần đã được tự động tích hợp chỉ vì thêm một dependency. `ChatMemory.CONVERSATION_ID` là khóa đọc/ghi history trong Memory Advisor; truyền khóa đó **không tự làm Vector Store lọc theo conversation ID**. Bộ lọc semantic memory cần được triển khai riêng.

## 3. Embedding là gì và tại sao phải có tính nhất quán?

Embedding model ánh xạ một đoạn nội dung thành vector trong không gian số:

```text
"Người dùng đã chọn PostgreSQL cho chatbot"
                   |
              EmbeddingModel
                   |
        [0.12, -0.08, ..., 0.34]
                   |
          Vector Store + metadata
```

Hai câu gần nghĩa có thể có vector tương đối gần nhau nếu model được huấn luyện và dùng đúng cách:

```text
Ký ức:  "Tôi chọn PostgreSQL để lưu lịch sử."
Truy vấn: "Trước đây tôi quyết định dùng database nào?"
```

Kết quả không phải phép so khớp từ khóa đơn thuần. Model biểu diễn ý nghĩa dựa trên dữ liệu huấn luyện và quy tắc xử lý đầu vào. Do đó truy hồi vẫn có thể sai, đặc biệt khi thông tin quá ngắn, thiếu ngữ cảnh hoặc nhiều sự kiện mâu thuẫn.

### Hai loại tương thích

**Tương thích cấu trúc:** Vector phải đáp ứng ràng buộc của kho và index, ví dụ đúng dimension, kiểu dữ liệu, giới hạn độ dài, metric được hỗ trợ.

**Tương thích ngữ nghĩa:** Vector của document lúc ghi và vector của query lúc tìm phải nằm trong **cùng không gian biểu diễn tương thích**; pipeline tiền xử lý và cách dùng model phải nhất quán. Hai vector có cùng chiều nhưng do hai model không liên quan sinh ra **không tự trở nên so sánh được**.

Đây là nguyên tắc quan trọng nhất: **vector cùng chiều không đồng nghĩa cùng nghĩa**.

## 4. Hợp đồng tương thích giữa embedding model và kho vector

Trước khi tạo collection/index, nên viết một “hợp đồng embedding” gồm các thông tin sau:

| Thuộc tính | Cần xác minh | Điều xảy ra nếu sai |
| --- | --- | --- |
| `modelId` / tên model | Đúng model được dùng để ghi và tìm | Trộn không gian embedding, giảm chất lượng hoặc tìm vô nghĩa |
| `modelVersion` / revision | Bản checkpoint, deployment hoặc cấu hình cố định | Model được cập nhật ngầm có thể làm dữ liệu cũ không đồng nhất |
| `dimension` | Độ dài `float[]` đầu ra | Kho/index từ chối vector hoặc truy vấn không khớp |
| Vector data type | Float32/float16 hoặc kiểu được kho chấp nhận | Mất chính xác, lỗi serialization hoặc index |
| Similarity/distance metric | Cosine, dot product hoặc Euclidean theo model và kho | Xếp hạng kết quả khác dự kiến |
| Normalization | Model/ứng dụng có chuẩn hóa vector hay không | Dot product nhạy với độ dài nếu không chuẩn hóa |
| Input preprocessing | Unicode, khoảng trắng, chuẩn hóa, masking | Văn bản gần nghĩa có thể được embedding khác đáng kể |
| Chunking strategy | Kích thước, overlap, ranh giới dữ kiện | Mẩu ký ức bị cắt thiếu thông tin liên quan |
| Query/document modes | Có dùng mode/prefix riêng cho retrieval không? | Query và document không nằm đúng hình thức model mong đợi |
| Ngôn ngữ | Có biểu diễn tiếng Việt tự nhiên tốt không? | Recall thấp với câu hỏi có dấu, không dấu hoặc diễn đạt khác |
| Metadata/ACL | Tenant, user, nguồn, thời gian, quyền | Truy hồi sai phạm vi hoặc không xóa được dữ liệu |
| Index settings | Dimension, metric, thuật toán ANN, filter index | Không khớp schema, hiệu năng hoặc recall không ổn định |

Nên lưu hợp đồng này theo **bản triển khai pipeline** và gắn phiên bản embedding/index vào dữ liệu đã được ghi. Nó không cần là một trường nội bộ của Spring AI; đây là metadata nghiệp vụ và cấu hình vận hành do ứng dụng quản lý.

## 5. Số chiều embedding: điều kiện kiểm tra đầu tiên

Một embedding model có thể trả về vector dài 384, 768, 1.024, 1.536 hoặc các độ dài khác, tùy model và tùy chọn cấu hình. Những con số này **chỉ là ví dụ**, không phải thông số mặc định của mọi nhà cung cấp.

Giả sử kho vector được tạo với dimension 768:

```text
Stored document embedding:  [768 số]
Query embedding:            [768 số]  -> đúng ràng buộc chiều

Query embedding:           [1024 số]  -> sai chiều, không tương thích index
```

Một số provider cho phép cấu hình giảm dimension. Khi đó **cấu hình dimension thực tế** mới là thông số cần đối chiếu, không chỉ tên model.

### 5.1. Đo trực tiếp bằng Spring AI EmbeddingModel

Trong Spring AI, `EmbeddingModel` trừu tượng hóa thao tác tạo embedding. Có thể đo độ dài vector đầu ra:

```java
import org.springframework.ai.embedding.EmbeddingModel;

class EmbeddingDimensionProbe {

    private final EmbeddingModel embeddingModel;

    EmbeddingDimensionProbe(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    int inspect() {
        float[] vector = embeddingModel.embed(
                "Tôi muốn dùng PostgreSQL cho bộ nhớ hội thoại."
        );

        if (vector == null || vector.length == 0) {
            throw new IllegalStateException("Empty embedding result");
        }

        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalStateException("Non-finite embedding value");
            }
        }

        return vector.length;
    }
}
```

Đây là đoạn mã minh họa cách gọi `EmbeddingModel.embed(String)` thường dùng trong các dòng API Spring AI hỗ trợ. **Không hard-code một số chiều theo tên model nếu có thể đo và xác minh cấu hình đang chạy**. Số chiều đo được phải khớp schema của vector index đã khởi tạo.

### 5.2. Nên kiểm tra ở đâu?

- **Khi startup hoặc deploy:** xác minh dimension với cấu hình index (nếu vector database có API xem schema).
- **Trước ingestion hàng loạt:** tạo một embedding test, kiểm tra kích thước, giới hạn dữ liệu và khả năng ghi.
- **Trước query production:** xác minh model truy vấn là model/version dự kiến, không phải một bean mới được auto-configured ngoài ý muốn.
- **Trong quy trình nâng cấp:** kiểm tra dimension sau khi thay provider, option hoặc checkpoint.

Nếu mismatch, ứng dụng nên **fail fast** với thông báo rõ, không âm thầm chuyển sang model khác vì tính năng truy hồi có thể trả kết quả sai mà không lỗi kỹ thuật.

## 6. Đúng số chiều vẫn chưa đủ: không gian ngữ nghĩa phải đồng nhất

Xét hai model `Model-A` và `Model-B` đều trả 768 phần tử:

```text
Model-A("PostgreSQL") -> [a1, a2, ..., a768]
Model-B("PostgreSQL") -> [b1, b2, ..., b768]
```

Dù cùng dimension, trục tọa độ và ý nghĩa mỗi chiều có thể được học khác nhau. Kho vector chỉ biết thực hiện phép toán giữa các dãy số; nó **không biết** hai vector đến từ hai không gian không tương thích.

| Document được lập chỉ mục bằng | Query được embedding bằng | Đánh giá |
| --- | --- | --- |
| Model-A, revision 1 | Model-A, revision 1, cấu hình giống nhau | Điểm xuất phát phù hợp |
| Model-A, revision 1 | Model-B, cùng dimension | Không nên trộn; phải kiểm chứng có chung không gian |
| Model-A, revision 1 | Model-A, revision 2 | Cần đánh giá tính tương thích; thường nên lên kế hoạch re-embedding |
| Model có mode `document` | Cùng model với mode `query` theo tài liệu provider | Có thể là cặp được thiết kế tương thích |
| Hai model khác nhau được nhà cung cấp thiết kế thành cặp dual encoder | Model truy vấn tương ứng | Có thể phù hợp nếu được tài liệu xác nhận và test đạt |

**Ngoại lệ hợp lệ:** một số hệ retrieval dùng encoder khác cho document và query nhưng huấn luyện chúng để đầu ra so sánh được. Không vì thế suy ra **bất kỳ hai model nào cùng chiều đều tương thích**. Phải dựa trên hướng dẫn của nhà cung cấp và kiểm thử thực tế.

### “Model tên giống nhau” có đủ không?

Chưa chắc. Nên cố định revision hoặc deployment ID nếu có, cùng với các tùy chọn tạo embedding, tokenizer/preprocessing và dimension. Nếu dịch vụ bên ngoài có thể cập nhật model sau cùng một tên alias, phải đánh giá khả năng drift và thiết kế quy trình theo dõi.

## 7. Chọn similarity metric: cosine, dot product hay Euclidean?

Vector Store thường cho phép chọn cách đo độ gần:

| Metric | Ý nghĩa trực giác | Khi nào cân nhắc |
| --- | --- | --- |
| **Cosine similarity** | So sánh góc giữa hai vector; ít phụ thuộc độ dài vector hơn | Phổ biến cho biểu diễn văn bản và semantic search |
| **Dot product / inner product** | Tích vô hướng; chịu ảnh hưởng của hướng **và độ dài** | Khi model được thiết kế/tối ưu để dùng inner product |
| **Euclidean (L2) distance** | Khoảng cách hình học giữa hai điểm | Khi model/index được đánh giá với khoảng cách Euclidean |

Với vector `u` và `v`, cosine similarity:

\[
\cos(u,v)=\frac{u\cdot v}{\|u\|_2\|v\|_2}
\]

Dot product:

\[
u\cdot v=\sum_{i=1}^{d}u_i v_i
\]

Khoảng cách Euclidean:

\[
\|u-v\|_2=\sqrt{\sum_{i=1}^{d}(u_i-v_i)^2}
\]

Nếu vector được **chuẩn hóa về độ dài 1**, dot product bằng cosine similarity; L2 distance có quan hệ đơn điệu với cosine cho cặp vector chuẩn hóa. Nhưng khi vector **không chuẩn hóa**, các metric có thể cho thứ hạng khác nhau.

### Điều cần lưu ý khi dùng Spring AI

- Không chọn metric chỉ vì cấu hình mặc định của database thuận tiện.
- Đọc khuyến nghị metric và normalization từ model/provider.
- Kiểm tra vector store đã tạo index theo đúng metric được chọn chưa.
- Đánh giá metric trên tập truy vấn thật của ứng dụng, không suy từ một ví dụ có hai câu.
- Một số provider hoặc vector store trả về “score” theo quy ước khác nhau (similarity cao tốt hơn hoặc distance thấp tốt hơn); không dùng một threshold cố định khi đổi backend mà chưa xác minh ý nghĩa score.

`similarityThreshold` trong tầng truy hồi phải được hiệu chỉnh theo cách backend tính score và phân phối kết quả thực tế. “0,8” không phải ranh giới chất lượng phổ quát cho mọi model.

## 8. Chọn model có năng lực tiếng Việt và ngôn ngữ của dữ liệu

Trợ lý phục vụ người học Việt Nam có thể gặp nhiều cách diễn đạt cùng một ý:

```text
"Đã chọn cơ sở dữ liệu nào?"
"Trước đó mình quyết định xài DB gì?"
"Database của chatbot hôm trước là gì?"
"db luu lich su hoi thoai la cai nao?"
```

Một model embedding chỉ mạnh trên dữ liệu tiếng Anh có thể truy hồi kém các câu tiếng Việt tự nhiên, từ viết tắt, câu không dấu hoặc ngôn ngữ trộn Anh–Việt.

### Bộ tiêu chí đánh giá ngôn ngữ

1. **Độ phủ tiếng Việt:** có hiểu câu dài, có dấu, không dấu, từ địa phương và từ viết tắt không?
2. **Cross-lingual retrieval:** câu hỏi tiếng Việt có tìm được nguồn tiếng Anh và ngược lại khi nghiệp vụ cần?
3. **Thuật ngữ kỹ thuật:** các cặp `ChatMemory`, `ChatMemoryRepository`, `VectorStore` có được phân biệt đúng?
4. **Tên riêng và mã định danh:** embedding có thể kém chính xác với ID, phiên bản phần mềm hoặc chuỗi số; nên kết hợp metadata/filter và tìm kiếm từ khóa khi cần.
5. **Ngữ cảnh ngắn:** câu “Tôi chọn phương án B” thiếu chủ thể; cần tạo mẩu ký ức đầy đủ hơn trước khi embedding.
6. **Dữ liệu hỗn hợp:** câu code, stack trace, đường dẫn, YAML hoặc JSON có thể cần pipeline và model riêng so với hội thoại tự nhiên.

Đừng chọn model chỉ từ benchmark tiếng Anh hoặc kích thước vector. Hãy tự tạo một tập truy vấn tiếng Việt gắn với ký ức mong đợi, gồm paraphrase, từ không dấu, tiếng Anh kỹ thuật và những câu gần nghĩa nhưng trả lời khác nhau.

## 9. Kích thước mẩu ký ức và giới hạn token đầu vào

Embedding model thường có **giới hạn token đầu vào**; con số chính xác tùy model và phiên bản. Không nên giả định `MessageWindowChatMemory.maxMessages(20)` hay độ dài ký tự tương đương với giới hạn token của embedding model.

Ví dụ một transcript 200 lượt nên được xử lý như thế nào?

**Cách chưa phù hợp:**

```text
Ghép 200 lượt thành một chuỗi rất dài
    -> embedding một lần
    -> lưu một vector cho cả cuộc trò chuyện
```

Cách này có rủi ro vượt giới hạn token, bị cắt mất phần cuối và tạo một vector quá chung để truy hồi một quyết định cụ thể.

**Cách hợp lý hơn:**

```text
Transcript có phân quyền
    -> phát hiện sự kiện/nhu cầu ghi nhớ
    -> tạo mẩu ký ức tự đủ nghĩa
    -> tách theo sự kiện/chủ đề nếu cần
    -> embedding từng mẩu
    -> lưu metadata và nguồn
```

Ví dụ mẩu ký ức:

```text
Chưa tốt: "Tôi chọn cái đó vì hợp lý."
Tốt hơn: "Trong dự án chatbot Spring AI, người dùng chọn
           PostgreSQL làm kho lưu lịch sử vì hệ thống đang sử
           dụng JDBC và cần dữ liệu tồn tại sau restart."
```

Mẩu tốt hơn có chủ thể, quyết định và lý do. Nó hữu ích hơn cho truy vấn “database nào?” hoặc “tại sao chọn JDBC?” mà không cần nhìn lại mọi message.

### Quy tắc chunking

| Tham số | Ảnh hưởng | Rủi ro khi chọn sai |
| --- | --- | --- |
| Độ dài chunk | Độ cụ thể và thông tin có sẵn | Quá dài: vector chung chung; quá ngắn: thiếu ngữ cảnh |
| Overlap | Liên kết ý qua ranh giới chunk | Quá nhiều: trùng kết quả, tốn lưu/embedding |
| Ranh giới ý nghĩa | Giữ nguyên quyết định, người nói, mốc thời gian | Cắt đứt thông tin làm truy hồi nhầm |
| Metadata đi kèm | Nguồn và ràng buộc quyền | Không lọc đúng tenant/user/conversation |
| Tóm tắt trước embedding | Giảm nhiễu và dữ liệu không cần thiết | Tóm tắt sai hoặc làm mất sắc thái |

Nếu dùng mô hình tóm tắt để tạo memory, phải coi tóm tắt là **dữ liệu dẫn xuất có thể sai**, không phải bản ghi sự thật tuyệt đối. Với thông tin quan trọng, cần giữ nguồn được phép truy cập để kiểm chứng hoặc yêu cầu người dùng xác nhận.

## 10. Dữ liệu document và dữ liệu query có thể cần cách embedding khác nhau

Một số model retrieval yêu cầu prefix hoặc mode khác nhau:

```text
Document mode: "passage: [nội dung ký ức]"
Query mode:    "query: [câu hỏi hiện tại]"
```

Các prefix trên **chỉ là ví dụ khái niệm**, không phải cấu hình chung của `EmbeddingModel` trong Spring AI. Chỉ dùng prefix/task type được provider **chính thức khuyến nghị**, nhất quán cho mọi document và query.

Với model không có tách mode, có thể dùng cùng cách embedding hai phía. Với model được huấn luyện như dual-encoder, query mode và document mode có thể khác nhưng cùng không gian chung.

Điểm cần thử:

- Dữ liệu ghi (document) có được embedding bằng đúng model/mode?
- Truy vấn có được embedding bằng query mode tương thích?
- Có vô tình ghi prefix vào nội dung hiển thị cho người dùng không?
- Khi đổi mode, có cần tạo lại vector document cũ không?
- Cấu hình encoding/prefix có đổi theo phiên bản library hoặc model provider không?

Đừng coi việc mọi vector đều dài 768 là đủ khi một bên nhúng tài liệu và một bên nhúng truy vấn theo convention sai.

## 11. Ví dụ Spring AI: kiểm tra model trước khi dùng VectorStore

Ví dụ dưới đây mô tả các thao tác nền tảng của Spring AI thường gặp trong dòng 1.x/2.x, nhưng tên bean, starter và tùy chọn provider phụ thuộc phiên bản. Dự án phải có một bean `EmbeddingModel`, một `VectorStore` và driver/backend phù hợp.

### 11.1. Kiểm tra vector đầu ra và số chiều

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Component;

@Component
class EmbeddingCompatibilityCheck {

    private final EmbeddingModel embeddingModel;

    EmbeddingCompatibilityCheck(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    int actualDimensions() {
        float[] embedding = embeddingModel.embed(
                "Người dùng đã chọn PostgreSQL để lưu bộ nhớ."
        );
        if (embedding == null || embedding.length == 0) {
            throw new IllegalStateException("Embedding is empty");
        }

        for (float coordinate : embedding) {
            if (!Float.isFinite(coordinate)) {
                throw new IllegalStateException("Embedding contains NaN/Infinity");
            }
        }

        return embedding.length;
    }
}
```

Hàm chỉ kiểm tra phần **hình dạng và tính hợp lệ số học**. Cần một bước khác để so sánh `actualDimensions()` với dimension của index/collection từ backend cụ thể. Không thể suy ra index schema chỉ từ Spring interface `VectorStore` vì các backend có API và cấu hình khác nhau.

### 11.2. Lưu một mẩu ký ức với metadata

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

class SemanticMemoryWriter {

    private final VectorStore vectorStore;

    SemanticMemoryWriter(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    void saveConfirmedDecision() {
        Document memory = Document.builder()
                .id("memory-test-001")
                .text("""
                      Người dùng quyết định dùng PostgreSQL để lưu lịch sử
                      của chatbot Spring AI vì cần tồn tại sau restart.
                      """)
                .metadata("tenantId", "tenant-test")
                .metadata("userId", "user-test")
                .metadata("conversationId", "thread-test")
                .metadata("kind", "confirmed_decision")
                .metadata("embeddingVersion", "embedding-v1")
                .build();

        vectorStore.add(List.of(memory));
    }
}
```

Đây là mẩu dữ liệu **thử nghiệm**, không phải ID/người dùng có thật. Khi có bean VectorStore và EmbeddingModel được cấu hình đúng, `vectorStore.add(...)` thường chịu trách nhiệm tạo embedding và ghi document vào kho; cách lưu ID, metadata và xử lý khi trùng ID phụ thuộc backend.

Đừng cho rằng metadata người dùng tự chứng minh quyền sở hữu. Chỉ ghi memory sau khi tầng nghiệp vụ đã xác thực, kiểm tra quyền và quyết định thông tin đó được phép lưu.

### 11.3. Truy hồi bằng một câu hỏi tiếng Việt

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class SemanticMemoryReader {

    private final VectorStore vectorStore;

    SemanticMemoryReader(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> searchTestMemory(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .filterExpression("tenantId == 'tenant-test' && userId == 'user-test'")
                .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Bộ lọc trên dùng **giá trị cố định dành cho test** để minh họa metadata filtering. Trong production, tenant/user phải lấy từ context **đã được server xác thực** và sử dụng cách xây filter an toàn mà backend hỗ trợ; không ghép thẳng chuỗi chưa kiểm tra từ client vào biểu thức filter.

**Quan trọng:** không phải mọi Vector Store hỗ trợ cùng biểu thức filter, toán tử, index metadata hay ý nghĩa similarity score. Phải kiểm tra mức hỗ trợ của implementation, kiểm thử trường hợp không được phép và từ chối truy vấn khi không thể thực hiện bộ lọc bắt buộc.

### 11.4. Tìm được document không có nghĩa là model đã nhận được nó

`vectorStore.similaritySearch(request)` chỉ trả về danh sách document. Ứng dụng hoặc Retrieval Advisor còn phải:

1. Kiểm tra lại quyền/nguồn khi cần.
2. Loại trùng, đánh giá relevance, timestamp, tính nhất quán.
3. Giới hạn token của những mẩu sẽ đưa vào prompt.
4. Ghép các mẩu như **dữ liệu tham khảo**, không nâng thành system instruction.
5. Gọi `ChatClient` với `ChatMemory.CONVERSATION_ID` để vẫn nhận lịch sử ngắn hạn đúng hội thoại.

Gắn Memory Advisor vào `ChatClient` không tự kích hoạt lưu và truy hồi vector. Đây là hai pipeline khác nhau cần được kết nối có chủ đích.

## 12. Tương thích với kho vector: schema, index và kiểu tìm kiếm

Mỗi backend có cách khai báo index khác nhau. Trước khi triển khai, cần lập bảng cho backend thực tế:

| Thuộc tính backend | Cần đối chiếu |
| --- | --- |
| Vector dimension | Có bằng `EmbeddingModel.embed(...).length`? |
| Loại vector | Mảng số thực, định dạng và precision được hỗ trợ? |
| Metric/index | Cosine, dot, L2; cấu hình metric của index có đúng? |
| Thuật toán | Exact KNN hoặc ANN như HNSW/IVF; ảnh hưởng recall/latency? |
| Giới hạn dữ liệu | Một vector, một document, metadata, số ký tự/byte tối đa? |
| Metadata filter | Có lọc tenant/user/ACL **trước** hoặc trong tìm kiếm hay không? |
| Update/delete | Có hỗ trợ cập nhật/xóa theo ID và propagation đến index? |
| Consistency | Sau khi add, query mới có thấy ngay? Có eventual consistency? |
| Multi-tenancy | Tách index/collection theo tenant hay dùng chung có filter? |
| Backup/rebuild | Có lưu được nội dung gốc và cách tái tạo vector/index khi cần? |

Ví dụ với một backend có schema dimension cố định, đổi model từ 768 sang 1.024 chiều thường đòi hỏi **collection/index mới** hoặc migration schema theo khả năng backend. Với backend có thể lưu vector nhiều chiều, việc dùng chung một index cho nhiều không gian vẫn không bảo đảm retrieval đúng; nên tách namespace/collection theo embedding version.

### Exact search và approximate nearest neighbor

- **Exact KNN:** so sánh chính xác trên tập dữ liệu đủ điều kiện, có thể đắt khi dataset lớn.
- **ANN:** dùng index gần đúng để giảm độ trễ/tài nguyên, có thể bỏ lỡ một số kết quả thật sự gần nhất.

Khi so sánh hai embedding model, hãy cố giữ retrieval setup ổn định hoặc đo rõ ảnh hưởng của ANN. Nếu chỉ thay metric/index mà Recall@K thay đổi, chưa chắc đó là do model tốt/xấu hơn.

## 13. “Chọn model” cần xét khả năng triển khai và vận hành

Không gian model thường có nhiều lựa chọn:

| Nhóm lựa chọn | Điểm mạnh | Đánh đổi cần đánh giá |
| --- | --- | --- |
| Dịch vụ embedding qua API | Triển khai nhanh, ít phải vận hành GPU | Chi phí theo request/token, quota, latency, dữ liệu đi qua nhà cung cấp |
| Model chạy nội bộ | Kiểm soát vị trí xử lý và phiên bản | Tài nguyên CPU/GPU, cập nhật và vận hành |
| Model đa ngôn ngữ | Có thể xử lý cả Việt/Anh, cross-lingual | Cần benchmark ngôn ngữ/ngành thực tế |
| Model chuyên biệt theo lĩnh vực | Có thể mạnh với từ chuyên ngành | Có thể kém ngoài domain; rủi ro lock-in |
| Model nhỏ, embedding ngắn | Storage và index có thể rẻ hơn | Chất lượng retrieval cần chứng minh bằng test |
| Model lớn, embedding dài | Có thể biểu diễn tốt hơn một số tác vụ | Latency, cost, memory/index và throughput cao hơn |

**Không có quy tắc “vector nhiều chiều luôn tốt hơn”.** Kích thước embedding là một yếu tố trong đánh đổi chất lượng và chi phí, không phải thước đo trực tiếp mức hiểu ngữ nghĩa.

### Quyền riêng tư khi chọn nhà cung cấp

Thông tin đầu vào embedding có thể chứa sở thích, quyết định và dữ liệu cá nhân từ hội thoại. Trước khi gửi đến API ngoài, phải xem xét:

- Người dùng đã được thông báo và cơ sở xử lý dữ liệu có phù hợp không?
- Có cần lọc/mask dữ liệu nhạy cảm trước khi embedding?
- Nơi dữ liệu được xử lý, retention/telemetry và chính sách bảo mật của provider là gì?
- Secret/API key được bảo quản thế nào?
- Có phương án nội bộ nếu dữ liệu không được rời hạ tầng của tổ chức?
- Ai có quyền truy cập embedding và metadata sau khi lưu?

Embedding là vector nhưng **không được mặc định là dữ liệu vô hại hoặc đã ẩn danh**. Các vector và metadata có thể bộc lộ thông tin và phải chịu chính sách bảo vệ phù hợp.

## 14. Đánh giá chất lượng với bộ truy vấn thật, không chỉ cảm giác

Một mô hình có thể cho điểm similarity rất cao nhưng trả tài liệu không đúng. Cần xây bộ đánh giá nội bộ từ các cặp:

```text
Query: "Hôm trước tôi chọn lưu lịch sử bằng gì?"
Expected memory: "Đã chọn PostgreSQL vì cần JDBC và bền qua restart."

Query: "Tại sao không chọn Redis?"
Expected memory: "Đã quyết định ưu tiên persistence quan hệ,
                  chưa chọn Redis cho lịch sử chính."

Query: "Có thay đổi lựa chọn database chưa?"
Expected: kiểm tra sự kiện cập nhật mới nhất, không chỉ tìm một ký ức bất kỳ.
```

Đưa vào cả ví dụ phủ định, ký ức gần nghĩa nhưng sai người/tenant, thông tin đã hết hạn, câu hỏi không có đáp án và nội dung phải bị xóa.

### Các thước đo

| Chỉ số | Mục đích |
| --- | --- |
| Recall@K | Bao nhiêu truy vấn có ký ức đúng nằm trong top K |
| Precision@K | Bao nhiêu kết quả top K thực sự phù hợp |
| MRR | Ký ức đúng đầu tiên được xếp hạng cao đến đâu |
| nDCG@K | Xếp hạng khi có nhiều mức độ liên quan |
| Filter-leakage rate | Có kết quả trái quyền/tenant xuất hiện không (phải bằng 0 theo yêu cầu an toàn) |
| Latency p50/p95 | Độ trễ tạo embedding, tìm kiếm và lọc |
| Storage/embedding cost | Chi phí cho mỗi lượng dữ liệu và lần truy hồi |
| Freshness | Dữ liệu mới/cập nhật mất bao lâu để truy vấn được |
| Answer groundedness | Model có dùng đúng ký ức được dẫn nguồn hay tự suy đoán |

Đánh giá nên so sánh **cùng tập truy vấn, cùng quyền, cùng dataset, cùng topK và cấu hình index**. Với ANN cần báo cáo cấu hình index/recall. Nếu một model cho Recall@5 tốt hơn nhưng chi phí và latency cao gấp nhiều lần, vẫn phải xem tiêu chí nghiệp vụ ưu tiên điều gì.

### Tình huống thiếu kết quả

Nếu không có memory phù hợp sau lọc và threshold, chatbot nên nói chưa có dữ kiện hoặc hỏi người dùng, thay vì suy ra câu trả lời từ một mẩu có similarity thấp. **Similarity cao không tự bảo đảm sự thật**; metadata nguồn và tính mới cần được đánh giá riêng.

## 15. Kết hợp bộ nhớ ngắn hạn và bộ nhớ ngữ nghĩa

Một kiến trúc thường dùng:

```mermaid
flowchart TD
    A[Request có user tenant và conversationId] --> B[Authorize conversation]
    B --> C[ChatMemory.get: hội thoại gần đây]
    B --> D[EmbeddingModel: biểu diễn câu hỏi]
    D --> E[Vector Store: tìm trong phạm vi được phép]
    E --> F[Relevance + recency + trust validation]
    C --> G[Ghép prompt theo token budget]
    F --> G
    G --> H[ChatModel trả lời]
    H --> I[ChatMemory lưu lượt mới]
    H --> J{Có sự kiện đáng nhớ và được phép lưu?}
    J -->|Có| K[Memory extraction + embedding + vector upsert]
    J -->|Không| L[Không ghi semantic memory]
```

Đây là **một thiết kế tham khảo**, không phải luồng mặc định của Spring AI. Ứng dụng có thể chọn thời điểm ghi và xử lý lỗi khác. Quan trọng là tách:

- **Short-term memory:** thông điệp còn trong `MessageWindowChatMemory`.
- **Semantic long-term memory:** mẩu thông tin được phép lưu dưới dạng document/vector.
- **Transcript archive:** nếu cần truy xuất nguyên văn toàn bộ lịch sử, là kho nghiệp vụ riêng.
- **Retrieval context:** những mẩu đã được chọn để đi vào prompt của lượt hiện tại.

Không tự embedding mọi câu nói rồi gọi đó là bộ nhớ dài hạn tốt. Nên lưu quyết định, sở thích ổn định, trạng thái nghiệp vụ cần thiết và những dữ kiện đã được phép ghi nhớ, kèm nguồn và cơ chế cập nhật.

### Khi người dùng sửa một quyết định

Giả sử tuần trước chọn PostgreSQL nhưng hôm nay đổi sang MongoDB. Một vector store có thể tìm thấy **cả hai mẩu**. Nếu chỉ chọn result có similarity cao nhất mà bỏ qua thời gian/phiên bản, chatbot có thể trả lời bằng quyết định đã lỗi thời.

Thiết kế nên có:

1. Khóa sự kiện/decision ID để nhận biết hai phiên bản của cùng quyết định.
2. Metadata `validFrom`, `updatedAt`, `status` như `active`/`superseded` do ứng dụng quản lý.
3. Quy tắc loại mẩu superseded khỏi truy hồi bình thường hoặc gắn chú thích lịch sử khi cần.
4. Upsert/delete có kiểm tra quyền, đồng bộ nguồn archive nếu dùng.
5. Cách xử lý khi ghi vector mới lỗi sau khi trạng thái nghiệp vụ đã đổi.

Vector Store không tự biết “ký ức mới thắng ký ức cũ” nếu ứng dụng không biểu diễn và thực thi chính sách.

## 16. Kiểm soát truy cập: filter phải áp dụng ở tầng truy hồi

Một ký ức có thể được gắn:

```text
tenantId:       tenant-7
userId:         user-42
conversationId: thread-9
kind:           project_decision
embeddingVersion: embedding-v1
```

Khi user 42 hỏi, chỉ nên tìm trong tập dữ liệu mà user 42 được phép đọc. Có thể là memory riêng, memory chia sẻ theo workspace hoặc tài liệu được cấp quyền. **Không luôn giới hạn theo conversationId** nếu sản phẩm cố ý cho phép ghi nhớ xuyên các cuộc hội thoại của cùng user; nhưng trong trường hợp đó vẫn phải bảo đảm quyền dùng memory đã được người dùng/ứng dụng cho phép.

### Hai lỗi nghiêm trọng

**Lỗi A — chỉ lọc ở prompt:** vector search quét dữ liệu toàn tenant/collection rồi sau đó mới bỏ kết quả không thuộc user. Dữ liệu không được phép có thể đã bị truy cập và có thể ảnh hưởng topK/latency. Ưu tiên filter hoặc cơ chế cách ly được áp dụng **ngay tại truy hồi**, cùng kiểm tra quyền ở tầng ứng dụng khi cần.

**Lỗi B — tin tenant ID từ client:** client gửi `tenantId=other-tenant` rồi ứng dụng dùng thẳng vào query. Phải lấy tenant/user từ danh tính đã xác thực, không từ chuỗi tự khai.

Nếu backend không hỗ trợ filter bắt buộc một cách an toàn, **không thực hiện truy vấn rộng rồi hy vọng kết quả không lộ**. Cân nhắc collection/index riêng theo phạm vi hoặc thay backend.

### Xóa ký ức

`ChatMemory.clear(conversationId)` chỉ thay đổi bộ nhớ chat trong phạm vi implementation. Nó **không tự xóa** document/vector trong Vector Store, cũng không xóa transcript archive, summary, logs hoặc backup. Cần duy trì mapping từ user/thread/decision ID đến document IDs và quy trình xóa trên các kho thuộc phạm vi.

## 17. Đổi embedding model: vì sao phải re-embedding?

Tình huống: hệ thống đang chạy Model-A, index dimension 768. Bạn muốn chuyển sang Model-B, dimension 1.024 hoặc vẫn 768 nhưng chất lượng tiếng Việt tốt hơn.

**Không nên** chỉ thay bean `EmbeddingModel` và giữ nguyên vector cũ. Hai phía có thể sai dimension hoặc khác không gian ngữ nghĩa.

Một quy trình migration bền vững:

```mermaid
flowchart TD
    A[Kho nguồn text và metadata được phép lưu] --> B[Model embedding cũ + index v1]
    A --> C[Model embedding mới + index v2]
    C --> D[Backfill các mẩu ký ức]
    D --> E[Kiểm tra dimension và record count]
    E --> F[Offline evaluation tiếng Việt và quyền]
    F --> G{Đạt quality/cost/latency?}
    G -->|Không| H[Giữ v1, điều chỉnh pipeline]
    G -->|Có| I[Canary hoặc shadow retrieval]
    I --> J[Chuyển query sang v2]
    J --> K[Theo dõi và rollback nếu cần]
```

### Các bước quan trọng

1. **Ghim phiên bản** model cũ và mới, dimension, metric, preprocessing và embedding mode.
2. **Giữ văn bản nguồn có quyền** để tạo lại vector; chỉ có vector cũ thường không đủ để suy ra chính xác vector của model mới.
3. **Tạo index/collection v2** có schema đúng; không trộn vector v1/v2 vào cùng phép tìm kiếm nếu không có cơ sở tương thích.
4. **Backfill** theo lô có idempotency; ghi metadata `embeddingVersion` và thống kê số lượng lỗi.
5. **Xử lý ghi mới trong thời gian chuyển đổi:** tạm dual-write hai index hoặc dùng event/outbox và replay, có kiểm soát phiên bản.
6. **Chạy đánh giá song song** trên bộ truy vấn tiếng Việt thật, gồm permission tests, hiệu năng và chất lượng.
7. **Canary/rollout** truy vấn theo tỉ lệ có giám sát; không trộn score của hai index như thể cùng thang đo.
8. **Giữ đường rollback** đến v1 cho đến khi v2 được xác minh và dữ liệu nhất quán.
9. **Gỡ v1 có kiểm soát**, tính tới retention, backup và yêu cầu xóa.

### Đổi model nhưng vẫn cùng dimension?

Vẫn áp dụng nguyên tắc migration. **Cùng dimension không phải chứng nhận tương thích semantic space**. Ngay cả đổi revision của một model cũng cần kiểm chứng chất lượng; re-embedding thường là cách an toàn để đảm bảo tất cả ký ức nằm trong cùng không gian.

### Nếu chưa thể backfill ngay

Có thể giữ v1 cho các query đối với dữ liệu v1, đồng thời xây v2 tách biệt. Nhưng việc hợp nhất hai danh sách kết quả cần chiến lược rank fusion/reranking được đánh giá; không so sánh trực tiếp similarity score của hai mô hình nếu chưa hiệu chuẩn. Khi hệ thống đủ dữ liệu v2, mới chuyển default sang index mới.

## 18. Tính nhất quán và hành vi lỗi của semantic memory

Tạo embedding và ghi Vector Store là thao tác bên ngoài vòng gọi model chính. Có thể xảy ra:

| Sự cố | Hậu quả | Giải pháp cần cân nhắc |
| --- | --- | --- |
| Embedding API timeout | Không có vector mới | Retry có kiểm soát, DLQ/outbox, trạng thái pending |
| VectorStore add thành công nhưng response timeout | Retry tạo hai document trùng | Stable document ID và idempotent upsert nếu backend hỗ trợ |
| ChatMemory đã ghi nhưng semantic memory chưa ghi | Lượt hiện tại còn trong chat, dài hạn chưa tìm được | Job bù dữ liệu, trạng thái ingestion và monitoring |
| User sửa quyết định khi index chưa cập nhật | Truy hồi ký ức cũ | Version/timestamp, lọc trạng thái, đồng bộ event |
| Index eventual consistency | Query ngay sau add có thể chưa thấy document | Điều chỉnh UX, retry/read-after-write policy |
| Đổi dimension nhưng quên tạo index mới | Lỗi ghi hoặc tìm kiếm | Startup compatibility check, migration có version |
| Xóa document từ một index mà quên index cũ | Dữ liệu vẫn truy hồi được từ v1 | Delete fan-out, kiểm tra mọi version, lifecycle cleanup |
| Retrieval bị thiếu bộ lọc tenant | Truy cập sai phạm vi | Fail closed, kiểm thử quyền, cách ly backend |

Không hứa “ghi nhớ ngay lập tức” khi pipeline embedding bất đồng bộ. Nếu trải nghiệm cần read-your-writes, hãy có cơ chế hiển thị trạng thái, tìm trong memory ngắn hạn hoặc bảo đảm đồng bộ trước khi báo đã lưu.

## 19. Chi phí: model, vector, index và token ngữ cảnh

Một phép cân đối gồm:

**Chi phí tạo embedding**

```text
Tổng khối lượng embedding
  = dữ liệu ingestion ban đầu
  + ký ức được bổ sung/cập nhật mỗi ngày
  + truy vấn cần embedding
  + chi phí re-embedding khi nâng cấp
```

Chi phí thực tế phụ thuộc chính sách tính giá của provider hoặc tài nguyên CPU/GPU nội bộ. Cần thử batching, caching hợp lệ, rate limit và thời gian thực thi. Không cache embedding chứa dữ liệu nhạy cảm xuyên tenant.

**Chi phí lưu Vector Store**

```text
Dung lượng vector thô gần đúng
  ≈ số vector × dimension × số byte cho mỗi tọa độ
```

Với vector float32, một tọa độ chiếm khoảng 4 byte; ví dụ 100.000 vector × 768 chiều × 4 byte ≈ 307,2 MB theo đơn vị thập phân **chỉ cho payload vector thô**. Cần tính thêm metadata, nội dung text, index ANN, replication, backup và overhead của hệ quản trị. Nếu dùng float16 hoặc lượng tử hóa, mức precision/dung lượng thay đổi và phải đo ảnh hưởng chất lượng.

**Chi phí gọi ChatModel**

Vector Store có thể trả 20 ký ức nhưng chỉ nên đưa số lượng phù hợp vào prompt, sau lọc và token budgeting. `topK` và `similarityThreshold` ảnh hưởng số document được chọn; chúng không tự bảo đảm câu trả lời đúng hoặc prompt không vượt token limit.

### Quyết định chọn model theo tổng chi phí

Model embedding rẻ hơn nhưng recall thấp có thể khiến bạn phải tăng topK, gọi reranker hoặc tăng token prompt, làm tổng chi phí tăng. Ngược lại, model có chất lượng cao có thể giảm tài liệu phải gửi model. Nên tối ưu **chất lượng câu trả lời sau truy hồi trên chi phí tổng thể**, không chỉ giá embedding cho 1.000 token.

## 20. Quy trình chọn embedding model cho một dự án thực tế

Có thể dùng bảng quyết định sau trước khi chốt model:

| Bước | Việc cần làm | Kết quả có thể kiểm chứng |
| --- | --- | --- |
| 1. Định nghĩa ký ức | Những thông tin nào được phép ghi nhớ? | Schema memory, nguồn, retention |
| 2. Lập bộ truy vấn | Câu hỏi tiếng Việt, paraphrase, phủ định, không đáp án | Dataset có nhãn relevance |
| 3. Chọn ứng viên | Model đa ngôn ngữ/API/nội bộ và cấu hình cụ thể | Danh sách model/version, chi phí |
| 4. Đo đầu ra | Dimension, vector hữu hạn, latency, batch | Báo cáo compatibility |
| 5. Tạo index thử | Dimension, metric, metadata filter | Schema và index đúng với model |
| 6. Ingest tập thử | Chunking, embedding, IDs, metadata | Số document hợp lệ, lỗi và thời gian |
| 7. Đánh giá retrieval | Recall@K, MRR, nDCG, precision, latency | So sánh có kiểm soát |
| 8. Kiểm tra quyền | Tenant/user/conversation filter và xóa | Không truy hồi trái quyền |
| 9. Đánh giá model answer | Có grounded, đúng thông tin mới nhất không? | Bộ test end-to-end |
| 10. Chuẩn bị nâng cấp | Version, re-embedding, rollback, monitoring | Runbook và trách nhiệm vận hành |

### Cách chấm điểm lựa chọn

Một bảng trọng số có thể dùng cho bài tập nhóm:

| Tiêu chí | Trọng số minh họa |
| --- | ---: |
| Chất lượng retrieval tiếng Việt trên dữ liệu thật | 35% |
| Bảo mật, residency và chính sách xử lý dữ liệu | 25% |
| Chi phí embedding + lưu vector + query | 15% |
| Độ trễ và throughput | 15% |
| Vận hành, phiên bản và khả năng migration | 10% |

Các trọng số chỉ là **ví dụ**, không phải khuyến nghị bắt buộc. Với dữ liệu rất nhạy cảm, bảo mật/residency có thể là điều kiện tiên quyết không thể bù bằng điểm chất lượng. Với dịch vụ realtime, latency có thể quan trọng hơn.

## 21. Bài thực hành: phát hiện tương thích và đo chất lượng

### Bước 1. Xác định hợp đồng embedding

Viết ra tên model/version, dimension đo bằng `EmbeddingModel.embed(...)`, metric và phương thức chuẩn hóa dự kiến, cách chunking, giới hạn input, yêu cầu tiếng Việt và metadata quyền.

### Bước 2. Tạo năm mẩu ký ức thử nghiệm

Ví dụ:

```text
M1: Người dùng chọn PostgreSQL để lưu lịch sử Spring AI vì cần JDBC.
M2: Người dùng chọn Vector Store để truy hồi tài liệu về embedding.
M3: Người dùng không muốn lưu các access token trong bộ nhớ.
M4: Người dùng đang thử MessageWindowChatMemory với maxMessages=12.
M5: Người dùng đổi lựa chọn lưu hội thoại từ PostgreSQL sang MongoDB.
```

Gắn `tenantId`, `userId`, `conversationId`, `sourceMessageId`, `updatedAt` và `status` nếu schema nghiệp vụ cần. Đối với M1/M5, đánh dấu mẩu cũ `superseded` khi quyết định mới đã được xác nhận.

### Bước 3. Tạo embedding và ghi Vector Store

Dùng `VectorStore.add(List<Document>)` theo ví dụ và kiểm tra số vector ghi thành công. Xác minh không có vector NaN/Infinity, không lỗi dimension và metadata được lưu đủ.

### Bước 4. Truy hồi với câu hỏi paraphrase

Thử:

- “Trước đây tôi chọn DB gì cho bộ nhớ?”
- “Cơ sở dữ liệu hiện tại của chatbot là gì?”
- “Tôi có muốn lưu token truy cập không?”
- “Cửa sổ message đang đặt bao nhiêu?”
- “Làm sao tìm nội dung liên quan về embedding?”

Ghi nhận kết quả topK và thứ tự. Không chỉ nhìn score; kiểm tra mẩu tìm được có **đúng sự kiện và trạng thái mới nhất**.

### Bước 5. Kiểm thử hai model cùng chiều

Nếu có hai model cùng dimension nhưng khác không gian, đưa dữ liệu bằng Model-A vào index A rồi thử query bằng Model-B trong một bản thử nghiệm **không phục vụ người dùng**. So sánh với truy vấn bằng Model-A và ghi nhận chất lượng. Mục đích là chứng minh **cùng chiều không đủ**, không lấy kết quả trùng hợp từ vài câu làm bảo đảm tương thích.

### Bước 6. Kiểm thử quyền và xóa dữ liệu

- Tạo memory của tenant A và tenant B.
- Truy vấn từ user thuộc A: không được nhận memory riêng của B.
- Thử sửa `tenantId` từ client: backend phải bỏ qua giá trị không tin cậy hoặc từ chối.
- Xóa M3 theo yêu cầu đã xác nhận: kiểm tra index hiện hành và index cũ (nếu migration), tóm tắt/archive nếu thuộc phạm vi xóa.
- Đảm bảo log không chứa toàn bộ văn bản nhạy cảm của M3.

### Bước 7. Giả lập nâng cấp model

Tạo index v2, backfill cùng năm ký ức từ text nguồn, đo dimension và metric, chạy cùng bộ truy vấn rồi so sánh Recall@K, thứ tự và chi phí. Định nghĩa cách rollback nếu v2 kém hơn hoặc lỗi.

### Bước 8. Ghép với ChatMemory

Gửi hai lượt qua `ChatClient` có `MessageChatMemoryAdvisor`. Sau đó xóa/loại message cũ khỏi cửa sổ test, nhưng giữ một mẩu semantic memory đã được phép lưu. Truy vấn lại với metadata filter; quan sát một ký ức cũ được cung cấp như **ngữ cảnh tham khảo**, không bị nhầm là câu user vừa gửi hoặc system instruction.

## 22. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh |
| --- | --- | --- |
| VectorStore báo dimension mismatch | Đổi model/dimension nhưng index vẫn cũ | Đo `embed(...).length`, kiểm tra schema |
| Không lỗi nhưng retrieval rất kém | Trộn hai model cùng chiều nhưng khác không gian | Kiểm tra model/version ghi và tìm |
| Query tiếng Việt không ra ký ức đúng | Model thiếu năng lực tiếng Việt, chunk thiếu ngữ cảnh | Bộ test Việt/Anh, kiểm tra text nguồn và cách chunk |
| Similarity score thấp bất thường | Metric/normalization/mode chưa phù hợp | Xác minh provider recommendation và index |
| Đổi provider thì threshold không còn đúng | Score scale khác backend/model | Đánh giá threshold trên dataset mới |
| Có memory nhưng không xuất hiện trong câu trả lời | Retrieval chưa ghép prompt, topK/threshold/lọc | Inspect document được lấy và prompt thực |
| Kết quả chứa dữ liệu user khác | Thiếu metadata filtering/authorization | Kiểm thử tenant ACL ở truy hồi |
| Trợ lý trả quyết định cũ | Không quản lý superseded/updatedAt | Theo dõi version và recency |
| Ghi semantic memory trễ | Pipeline async, embedding lỗi hoặc index eventual consistency | Theo dõi queue, retries và ingestion status |
| Văn bản dài không tìm được ý chính | Truncated input hoặc chunk quá dài | Đo token, xem chunk và logs an toàn |
| Chi phí cao bất thường | Ghi mọi message, overlap lớn, re-embed liên tục | Đếm volume, batch, tính toán cost |
| Xóa ChatMemory nhưng vector vẫn còn | Hai kho độc lập | Kiểm tra delete fan-out, mapping document ID |
| Nâng model làm chất lượng sụt | Chưa re-embedding hoặc benchmark sai | Dual index, regression test, rollback |

## 23. Câu hỏi tự đánh giá

1. Vì sao hai model cùng tạo vector 768 chiều vẫn có thể không dùng chung một index?
2. Khi model hỗ trợ giảm dimension, bạn nên lấy dimension từ tên model hay vector đầu ra thực tế?
3. Cosine similarity khác inner product ở điểm nào khi vector chưa chuẩn hóa?
4. Vì sao `MessageWindowChatMemory` không thay thế được bộ nhớ ngữ nghĩa?
5. `ChatMemory.CONVERSATION_ID` có tự lọc query của Vector Store theo conversation ID không?
6. Điều gì xảy ra khi embedding model xử lý kém câu hỏi tiếng Việt không dấu?
7. Vì sao một mẩu ký ức cần có chủ thể, sự kiện và nguồn thay vì chỉ câu “Tôi chọn cái đó”?
8. Khi người dùng đổi quyết định từ PostgreSQL sang MongoDB, retrieval nên dùng metadata/version như thế nào?
9. Vì sao `similarityThreshold=0.8` không phải chuẩn phổ quát giữa mọi model và backend?
10. Khi dùng model có query/document prefix riêng, điều gì cần kiểm tra?
11. Nếu index ANN nhanh hơn nhưng bỏ sót ký ức đúng, nên đo chỉ số nào?
12. Khi đổi model từ 768 sang 1.024 chiều, các bước tối thiểu để migrate an toàn là gì?
13. Vector embedding có thể được coi là dữ liệu đã ẩn danh hoàn toàn không?
14. Lỗi gì xảy ra nếu ứng dụng tìm toàn kho trước rồi mới lọc tenant ở danh sách topK?
15. Ghi `VectorStore.add(...)` thành công có bảo đảm document đã xuất hiện ngay trong mọi query hay chưa?
16. Vì sao cùng một ký ức có thể cần được xóa ở ChatMemory, Vector Store và archive theo những quy trình khác nhau?

## 24. Nguyên tắc cần nhớ

**Một embedding model chỉ tương thích với Vector Store khi đáp ứng cả điều kiện về cấu trúc lẫn điều kiện về không gian ngữ nghĩa.** Dimension phải khớp index; metric và normalization phải phù hợp; vector lúc ghi và lúc tìm cần đến từ model, version, preprocessing và retrieval mode được thiết kế để so sánh với nhau. **Cùng chiều là điều kiện cần, không phải bằng chứng đủ.**

Đối với module **SPRING_AI_MEMORY_ADVISORS**, `ChatMemory` giữ các message theo hội thoại, còn embedding model và Vector Store giúp tìm lại những mẩu thông tin đã được phép ghi nhớ khi chúng không còn trong cửa sổ gần đây. Hai cơ chế phải được nối có kiểm soát qua Advisor/pipeline và ranh giới quyền truy cập, không tự thay thế lẫn nhau.

Hãy chọn model bằng **bộ kiểm thử tiếng Việt thực tế**, giám sát Recall@K, độ trễ, chi phí và tính mới; lưu metadata nguồn/tenant/user/phiên bản; và chuẩn bị khả năng **re-embedding + index mới + rollback** ngay từ đầu. Một bộ nhớ ngữ nghĩa đáng tin không chỉ tìm được văn bản “gần giống”, mà phải tìm **đúng dữ kiện, đúng người, đúng thời điểm và đúng quyền**.
