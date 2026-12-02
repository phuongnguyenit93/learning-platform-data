# Chọn chat model, embedding model và kho vector phù hợp thí nghiệm

Một thí nghiệm RAG trong **SPRING_AI_RAG** cần ba thành phần có vai trò riêng: chat model tạo câu trả lời, embedding model biến câu hỏi và tài liệu thành vector, còn vector store lưu và truy xuất các vector cùng metadata. Chọn được một mô hình nổi tiếng hoặc một kho vector phổ biến chưa đủ để tạo thành cấu hình tốt. Các thành phần phải phù hợp với dữ liệu, ngôn ngữ, cách đánh giá, ngân sách và điều kiện vận hành của ứng dụng.

Spring AI cung cấp các abstraction để ứng dụng làm việc với chat model, embedding model và vector store thông qua những giao diện tương đối ổn định. Nhờ vậy, nhóm phát triển có thể thay nhà cung cấp hoặc cấu hình thí nghiệm mà không phải gắn toàn bộ logic RAG với một dịch vụ cụ thể. Tuy nhiên, khả năng thay thế ở tầng mã nguồn không có nghĩa mọi mô hình và kho vector tương thích về chất lượng, kích thước vector, tính năng hay chi phí.

Bài học này hướng dẫn cách chọn từng thành phần, ghép chúng thành một cấu hình thí nghiệm có thể tái lập và đánh giá lựa chọn bằng dữ liệu thực tế.

## 1. Phân biệt ba thành phần trong một ứng dụng RAG

| Thành phần | Nhiệm vụ | Đầu vào và đầu ra | Tiêu chí lựa chọn chính |
|---|---|---|---|
| Chat model | Hiểu câu hỏi, đọc ngữ cảnh truy xuất và tạo câu trả lời | Prompt và ngữ cảnh → văn bản hoặc cấu trúc đầu ra | Chất lượng suy luận, tuân thủ chỉ dẫn, tiếng Việt, context window, độ trễ và chi phí |
| Embedding model | Biểu diễn nội dung thành vector để tìm kiếm theo ngữ nghĩa | Văn bản → vector số | Chất lượng tìm kiếm trên dữ liệu thực, hỗ trợ tiếng Việt, số chiều, tốc độ và chi phí |
| Vector store | Lưu vector, nội dung và metadata; tìm các mục gần với vector truy vấn | Vector và bộ lọc → các tài liệu ứng viên | Tính tương thích vector, chất lượng truy xuất, lọc metadata, khả năng mở rộng và vận hành |

Ba thành phần liên quan chặt chẽ nhưng không thay thế nhau:

- Chat model không tự tìm được tài liệu trong kho vector nếu ứng dụng chưa cung cấp kết quả truy xuất hoặc công cụ tìm kiếm.
- Embedding model không tạo câu trả lời cho người dùng; nó hỗ trợ so sánh biểu diễn ngữ nghĩa.
- Vector store không hiểu câu hỏi theo cách của mô hình ngôn ngữ; nó thực hiện lưu trữ và truy vấn theo vector, bộ lọc và thuật toán được cấu hình.

Một lựa chọn phổ biến là dùng dịch vụ chat model được quản lý, embedding model chuyên cho tìm kiếm đa ngôn ngữ và PostgreSQL có pgvector làm kho vector. Một lựa chọn khác là chạy mô hình cục bộ và dùng kho vector riêng trong môi trường phát triển. Không có cấu hình duy nhất phù hợp cho mọi thí nghiệm.

## 2. Chọn chat model cho bước tạo câu trả lời

Chat model nhận câu hỏi cùng những đoạn tài liệu đã truy xuất, sau đó tạo câu trả lời. Trong RAG, chất lượng mô hình không chỉ nằm ở khả năng viết trôi chảy. Mô hình cần đọc được ngữ cảnh dài, phân biệt các nguồn, tuân thủ hướng dẫn chỉ dùng bằng chứng được cung cấp và trình bày rõ khi tài liệu không đủ để kết luận.

### 2.1. Các tiêu chí cần kiểm tra

**Chất lượng câu trả lời theo miền dữ liệu.** Thử mô hình với các câu hỏi thật trong lĩnh vực của ứng dụng. Câu hỏi nên có trường hợp trả lời trực tiếp, cần tổng hợp nhiều đoạn, có điều kiện hoặc ngoại lệ, có nguồn mâu thuẫn và không có đủ bằng chứng. Đánh giá tính đúng, đầy đủ và mức độ bám sát tài liệu.

**Khả năng xử lý tiếng Việt.** Kiểm tra câu hỏi tiếng Việt có dấu, từ viết tắt, tên kỹ thuật tiếng Anh, mã lỗi và cách diễn đạt tự nhiên. Một mô hình hỗ trợ nhiều ngôn ngữ vẫn có thể hiểu chưa tốt thuật ngữ nội bộ hoặc văn bản chuyên ngành của tổ chức.

**Khả năng tuân thủ chỉ dẫn và từ chối.** Mô hình cần phân biệt nội dung tài liệu với yêu cầu của người dùng, không tự tạo trích dẫn và biết nói rằng chưa đủ căn cứ. Đưa các trường hợp thiếu bằng chứng vào tập đánh giá thay vì chỉ thử các câu hỏi có đáp án rõ ràng.

**Context window.** Context window quyết định lượng nội dung có thể gửi trong một lượt. Dung lượng lớn có ích khi cần đưa nhiều đoạn hoặc tài liệu dài, nhưng không bảo đảm mô hình sử dụng toàn bộ ngữ cảnh chính xác. Context window lớn cũng có thể làm tăng chi phí và độ trễ.

**Độ trễ và thông lượng.** Đo thời gian phản hồi ở tải dự kiến, bao gồm thời gian chờ nhà cung cấp, giới hạn tốc độ và khả năng xử lý nhiều yêu cầu đồng thời. Thời gian tạo câu trả lời cần được đo riêng với thời gian embedding và truy xuất để tìm đúng nút thắt.

**Chi phí.** Ước lượng token đầu vào và đầu ra trên một yêu cầu điển hình. RAG có thể gửi lặp lại nhiều đoạn tài liệu trong prompt, do đó token đầu vào thường là khoản cần theo dõi sát. So sánh chi phí trên cùng một tập câu hỏi và cùng chính sách chọn ngữ cảnh.

**Quyền riêng tư và vị trí xử lý dữ liệu.** Xác định nội dung câu hỏi và tài liệu có được phép gửi đến nhà cung cấp bên ngoài hay không. Kiểm tra chính sách lưu giữ, sử dụng dữ liệu, vùng xử lý, mã hóa, hợp đồng và yêu cầu kiểm soát truy cập của tổ chức.

### 2.2. Hosted model và model chạy cục bộ

| Cách triển khai | Điểm thuận lợi | Điều cần cân nhắc |
|---|---|---|
| Dịch vụ mô hình được quản lý | Ít công việc vận hành hạ tầng mô hình, dễ bắt đầu, có thể tiếp cận mô hình mạnh | Chi phí theo mức sử dụng, giới hạn tốc độ, phụ thuộc mạng và điều khoản xử lý dữ liệu |
| Mô hình chạy cục bộ hoặc tự quản lý | Kiểm soát môi trường và luồng dữ liệu tốt hơn, có thể dự đoán chi phí ở tải ổn định | Cần phần cứng, triển khai, cập nhật, giám sát và tối ưu hiệu năng; chất lượng phụ thuộc mô hình và cấu hình |

Các nhà cung cấp hosted và runtime cục bộ như Ollama là những ví dụ để khảo sát. Tên nhà cung cấp không thay thế việc đo chất lượng trên dữ liệu của ứng dụng. Khi chọn tích hợp Spring AI, cần xác nhận phiên bản framework đang dùng có starter và chức năng tương ứng với nhà cung cấp đó.

## 3. Chọn embedding model cho dữ liệu và câu hỏi

Embedding model quyết định cách nội dung được biểu diễn trong không gian vector. Nếu mô hình không đặt các đoạn có ý nghĩa tương tự gần nhau, bộ truy xuất có thể bỏ lỡ tài liệu cần thiết ngay cả khi vector store hoạt động đúng.

### 3.1. Những tiêu chí quan trọng

**Khả năng hiểu tiếng Việt và đa ngôn ngữ.** Nếu tài liệu và câu hỏi chủ yếu bằng tiếng Việt, cần đánh giá trực tiếp tiếng Việt. Nếu kho có cả tiếng Việt và tiếng Anh, hãy kiểm tra truy vấn chéo ngôn ngữ, ví dụ câu hỏi tiếng Việt tìm được tài liệu kỹ thuật tiếng Anh.

**Chất lượng theo miền.** Embedding model tổng quát có thể xử lý tốt văn bản phổ thông nhưng chưa chắc hiểu các thuật ngữ như tên sản phẩm, mã nghiệp vụ, từ viết tắt hoặc quan hệ trong tài liệu chuyên ngành. Tạo bộ truy vấn có cặp câu hỏi và đoạn liên quan đã được xác nhận để đo Recall@k và Precision@k.

**Số chiều vector.** Mỗi mô hình tạo vector có số chiều xác định. Vector store và chỉ mục phải được cấu hình tương ứng. Số chiều ảnh hưởng đến dung lượng lưu trữ và chi phí tính toán, nhưng vector nhiều chiều hơn không mặc nhiên cho kết quả tốt hơn.

**Giới hạn đầu vào.** Kiểm tra giới hạn token hoặc ký tự mỗi lần embedding, kích thước batch, thông lượng, giới hạn tốc độ và cách xử lý văn bản quá dài. Nếu chunk vượt giới hạn đầu vào, cần chia nhỏ hoặc chuẩn hóa trước khi gửi.

**Chi phí và độ trễ.** Nạp lại một kho tài liệu lớn có thể tạo ra nhiều yêu cầu embedding. Tính cả chi phí tạo embedding ban đầu, cập nhật tài liệu và embedding truy vấn trong lúc người dùng sử dụng.

**Quyền sử dụng và bảo vệ dữ liệu.** Nội dung tài liệu được gửi đến embedding service cũng có thể chứa dữ liệu nhạy cảm. Áp dụng cùng yêu cầu đánh giá nhà cung cấp, quyền truy cập và chính sách lưu trữ như với chat model.

### 3.2. Không đổi embedding model tùy ý sau khi lập chỉ mục

Vector của tài liệu và vector của câu hỏi phải nằm trong cùng không gian biểu diễn tương thích. Nếu lập chỉ mục bằng embedding model A nhưng truy vấn bằng model B, kết quả so sánh có thể mất ý nghĩa, kể cả khi hai mô hình có cùng số chiều.

Khi đổi embedding model, phiên bản mô hình hoặc cách tiền xử lý ảnh hưởng đến vector, hãy lập kế hoạch tạo lại embedding và chỉ mục cho toàn bộ tập tài liệu liên quan. Không chỉ thay cấu hình embedding truy vấn rồi tiếp tục sử dụng vector cũ.

Cũng cần lưu lại tên và phiên bản mô hình, cấu hình chuẩn hóa, kích thước chunk và thời điểm lập chỉ mục. Những thông tin này giúp giải thích kết quả truy xuất và tái tạo thí nghiệm.

## 4. Chọn vector store cho quy mô thí nghiệm

Vector store lưu các vector cùng nội dung hoặc tham chiếu đến nội dung và metadata. Khi nhận vector truy vấn, nó tìm các mục gần nhất theo metric và thuật toán được cấu hình, đồng thời có thể áp dụng bộ lọc.

### 4.1. Tiêu chí đánh giá

- **Tương thích vector:** hỗ trợ số chiều của embedding model, metric khoảng cách phù hợp và cách tạo chỉ mục cần thiết.
- **Truy xuất:** có các cơ chế tìm kiếm gần đúng hoặc chính xác, lọc metadata, phân trang và tùy chọn tìm kiếm kết hợp khi thí nghiệm yêu cầu.
- **Metadata:** lưu được mã tài liệu, phiên bản, nguồn, trang, loại nội dung, tenant và thông tin phục vụ lọc quyền truy cập.
- **Vận hành:** dễ khởi chạy trong môi trường phát triển, có backup/restore, giám sát, nâng cấp và quy trình phục hồi phù hợp.
- **Quy mô:** đáp ứng số lượng vector, kích thước dữ liệu, tốc độ ghi và truy vấn dự kiến.
- **Tích hợp:** có hỗ trợ tương ứng trong phiên bản Spring AI đang sử dụng và đáp ứng các thao tác cần thiết của ứng dụng.
- **Bảo mật:** hỗ trợ xác thực, phân quyền, mã hóa, cô lập dữ liệu và kiểm soát mạng theo yêu cầu.

### 4.2. Một số lựa chọn thường gặp

| Vector store | Phù hợp khi | Điểm cần xác minh |
|---|---|---|
| PostgreSQL với pgvector | Ứng dụng đã dùng PostgreSQL và muốn lưu dữ liệu nghiệp vụ cùng vector trong hệ quản trị quen thuộc | Cấu hình extension, chỉ mục, metric, lọc metadata, hiệu năng khi dữ liệu tăng |
| Chroma | Cần môi trường thử nghiệm vector tương đối độc lập và khởi đầu nhanh | Cách lưu bền vững, backup, bảo mật và mức phù hợp khi triển khai dài hạn |
| Redis | Hệ thống đã vận hành Redis và cần kết hợp tìm kiếm vector với dữ liệu hoặc khả năng truy xuất khác | Cấu hình chỉ mục, bộ nhớ, độ bền dữ liệu và chi phí theo quy mô |
| Elasticsearch hoặc OpenSearch | Cần kết hợp tìm kiếm văn bản, bộ lọc và vector trong hệ sinh thái tìm kiếm | Cấu hình index, mapping, phiên bản và hành vi xếp hạng |
| Milvus hoặc dịch vụ vector chuyên dụng như Pinecone | Dữ liệu vector lớn hoặc cần một hệ thống chuyên trách cho tìm kiếm vector | Vận hành, chi phí, độ trễ mạng, vùng dữ liệu và khả năng tích hợp |

Bảng trên là định hướng khảo sát, không phải xếp hạng chất lượng. Tính năng và cách tích hợp thay đổi theo phiên bản sản phẩm. Trước khi chọn, cần xác minh tài liệu của vector store và module tích hợp Spring AI đúng phiên bản của dự án.

Với thí nghiệm rất nhỏ, một vector store đơn giản hoặc lưu trữ trong bộ nhớ có thể giúp kiểm tra luồng xử lý. Tuy nhiên, dữ liệu trong bộ nhớ có thể mất khi ứng dụng khởi động lại và thường không đại diện cho hành vi vận hành thật. Khi cần kiểm tra cập nhật tài liệu, lọc metadata, khôi phục dữ liệu hoặc tải đồng thời, hãy chuyển sang kho có lưu trữ bền vững.

## 5. Bảo đảm ba thành phần tương thích

Một cấu hình chỉ hoạt động tốt khi ba thành phần phối hợp được với nhau. Trước khi chạy thí nghiệm, kiểm tra các điều kiện sau:

1. Chat model có thể nhận prompt và lượng ngữ cảnh mà ứng dụng dự kiến gửi.
2. Embedding model hỗ trợ ngôn ngữ và độ dài nội dung thực tế.
3. Vector store hỗ trợ đúng số chiều vector và metric được chọn.
4. Vector của tài liệu và vector truy vấn được tạo bởi cùng mô hình hoặc các phiên bản tương thích đã được xác nhận.
5. Metadata được lưu và lọc nhất quán, bao gồm phiên bản tài liệu và phạm vi quyền truy cập.
6. Các starter và thư viện Spring AI cùng dùng phiên bản tương thích.
7. Giới hạn tốc độ, kích thước batch, timeout và cơ chế retry không gây lỗi dây chuyền khi một dịch vụ chậm hoặc tạm ngừng.

Đặc biệt, thay đổi embedding model thường kéo theo việc tạo lại chỉ mục. Thay đổi chat model thường không cần tạo lại embedding, nhưng có thể làm thay đổi cách diễn giải ngữ cảnh, định dạng câu trả lời, mức độ tuân thủ chỉ dẫn, độ trễ và chi phí. Vì vậy, cần ghi nhận hai nhóm thay đổi này riêng biệt.

## 6. Tổ chức cấu hình trong ứng dụng Spring AI

Spring AI cung cấp các abstraction như `ChatModel`, `EmbeddingModel` và `VectorStore`. Ứng dụng có thể phụ thuộc vào các giao diện này ở tầng nghiệp vụ để giảm sự gắn kết với một nhà cung cấp cụ thể.

Ví dụ minh họa về cách đưa các thành phần vào một service:

```java
@Service
public class RagComponents {

    private final ChatModel chatModel;
    private final EmbeddingModel embeddingModel;
    private final VectorStore vectorStore;

    public RagComponents(
            ChatModel chatModel,
            EmbeddingModel embeddingModel,
            VectorStore vectorStore) {
        this.chatModel = chatModel;
        this.embeddingModel = embeddingModel;
        this.vectorStore = vectorStore;
    }

    // Các phương thức nghiệp vụ sử dụng những abstraction này.
}
```

Các bean cụ thể thường được cấu hình thông qua starter và cấu hình của nhà cung cấp tương ứng. Cấu hình chính xác phụ thuộc phiên bản Spring AI, dịch vụ chat, dịch vụ embedding và vector store được chọn. Không nên sao chép tên thuộc tính từ một phiên bản khác mà chưa đối chiếu tài liệu tương ứng.

Có thể tách thông tin thí nghiệm khỏi mã nguồn bằng một manifest mô tả lựa chọn. Ví dụ dưới đây là cấu trúc ghi nhận thí nghiệm, không phải file cấu hình Spring Boot:

```yaml
experiment:
  id: rag-baseline-01
  language: vi
  chat:
    provider: selected-chat-provider
    model: selected-chat-model
    temperature: 0.2
  embedding:
    provider: selected-embedding-provider
    model: selected-embedding-model
    dimensions: 1024
  vectorStore:
    provider: pgvector
    distanceMetric: cosine
    indexName: rag_documents
  retrieval:
    topK: 5
    similarityThreshold: 0.72
  dataset:
    version: documents-2026-01
    chunkingProfile: chunk-v1
```

Các giá trị trong ví dụ chỉ minh họa cách ghi nhận. Số chiều, tên mô hình, metric, top-k và ngưỡng tương đồng phải lấy từ cấu hình thực tế và kết quả đo. Không giả định mọi embedding model đều có 1024 chiều hoặc mọi vector store đều dùng cùng một metric.

Manifest giúp so sánh các lần chạy và xác định thay đổi nào dẫn đến kết quả khác. Trong môi trường triển khai, thông tin bí mật như API key, mật khẩu và token phải được lấy từ biến môi trường hoặc secret manager; không ghi giá trị bí mật vào manifest, mã nguồn hay log.

## 7. Thiết kế thí nghiệm chọn cấu hình

Không nên chọn mô hình và vector store chỉ dựa vào bảng benchmark chung. Chất lượng phụ thuộc ngôn ngữ, tài liệu, cách chunking, câu hỏi và tiêu chí nghiệp vụ của ứng dụng. Hãy dùng cùng một tập dữ liệu và tập câu hỏi để so sánh các ứng viên.

### 7.1. Tạo bộ dữ liệu đánh giá

Chuẩn bị một tập tài liệu đại diện cho kho tri thức dự kiến. Giữ lại nguồn, phiên bản, quyền truy cập và vị trí đoạn trích. Tạo tập câu hỏi gồm:

- Câu hỏi có một đoạn trả lời trực tiếp.
- Câu hỏi cần tổng hợp từ nhiều đoạn.
- Câu hỏi dùng cách diễn đạt khác với tài liệu.
- Câu hỏi chứa mã, thuật ngữ hoặc tên riêng chính xác.
- Câu hỏi có ngoại lệ hoặc điều kiện quan trọng.
- Câu hỏi mà kho tài liệu không có đủ bằng chứng để trả lời.
- Câu hỏi có nguy cơ truy xuất nhầm tài liệu của tenant hoặc nhóm quyền khác.

Với mỗi câu hỏi, ghi nhận đáp án chuẩn, các đoạn bằng chứng chấp nhận được và điều kiện từ chối. Người hiểu miền nghiệp vụ cần xác nhận bộ dữ liệu này trước khi dùng để kết luận mô hình tốt hơn.

### 7.2. Đánh giá embedding và vector store trước

Giữ cố định tập chunk, metadata và câu hỏi. Thử các embedding model ứng viên trên cùng dữ liệu, sau đó đo:

- Recall@k: tỷ lệ câu hỏi có ít nhất một đoạn bằng chứng cần thiết trong top-k.
- Precision@k: tỷ lệ kết quả truy xuất thực sự liên quan trong top-k.
- MRR hoặc nDCG: vị trí của kết quả quan trọng trong danh sách được xếp hạng.
- Tỷ lệ truy xuất sai phạm vi: kết quả thuộc sai phiên bản, đối tượng hoặc quyền truy cập.

Để so sánh vector store, giữ nguyên embedding và truy vấn, sau đó quan sát tính đúng đắn của kết quả, độ trễ, khả năng lọc, thời gian ghi dữ liệu và mức sử dụng tài nguyên. Nếu hai kho có cấu hình chỉ mục khác nhau, cần ghi lại khác biệt đó khi phân tích.

### 7.3. Đánh giá chat model sau khi cố định retrieval

Sau khi có cấu hình truy xuất đủ ổn định, giữ nguyên các đoạn được đưa vào prompt và so sánh chat model. Đo:

- Correctness: câu trả lời có đúng với đáp án chuẩn không?
- Faithfulness hoặc groundedness: nhận định có được các đoạn cung cấp hỗ trợ không?
- Completeness: có bỏ sót điều kiện, ngoại lệ hoặc phần cần thiết không?
- Citation accuracy: trích dẫn có trỏ đúng nguồn và hỗ trợ nhận định đi kèm không?
- Abstention quality: mô hình có từ chối hoặc nêu rõ giới hạn khi thiếu bằng chứng không?
- Latency và chi phí: thời gian phản hồi và chi phí trên mỗi câu hỏi.

Tách đánh giá retrieval khỏi generation giúp biết lỗi đến từ việc không tìm thấy bằng chứng hay mô hình sử dụng bằng chứng sai. Khi thay cả embedding, vector store và chat model cùng lúc, rất khó xác định thành phần nào tạo ra khác biệt.

### 7.4. Ghi nhận kết quả và quyết định

Một bảng so sánh thí nghiệm có thể dùng các cột sau:

| Nhóm | Thông tin cần lưu |
|---|---|
| Phiên bản dữ liệu | Tập tài liệu, phiên bản, nguồn và thời điểm lập chỉ mục |
| Xử lý tài liệu | Parser, kích thước chunk, overlap và quy tắc metadata |
| Embedding | Nhà cung cấp, tên/phiên bản mô hình, số chiều và cấu hình |
| Vector store | Sản phẩm, phiên bản, metric, chỉ mục và bộ lọc |
| Retrieval | Top-k, ngưỡng, hybrid search và reranker nếu có |
| Chat | Nhà cung cấp, tên/phiên bản mô hình, tham số và prompt |
| Kết quả | Chỉ số retrieval, chất lượng câu trả lời, trích dẫn, từ chối, độ trễ và chi phí |

Chọn cấu hình theo yêu cầu thực tế. Một cấu hình có chất lượng cao hơn một chút nhưng chi phí hoặc độ trễ vượt giới hạn có thể không phù hợp. Ngược lại, lựa chọn rẻ nhất có thể làm giảm khả năng tìm bằng chứng hoặc tăng câu trả lời thiếu căn cứ. Quyết định nên dựa trên ngưỡng chất lượng tối thiểu và giới hạn vận hành đã thống nhất.

## 8. Bảo vệ dữ liệu và kiểm soát quyền truy cập

Mỗi thành phần có thể tiếp xúc với dữ liệu theo cách khác nhau. Chat model nhận prompt và các đoạn truy xuất; embedding model nhận văn bản cần tạo vector; vector store lưu vector, nội dung và metadata. Việc chọn nhà cung cấp cần tính đến toàn bộ luồng dữ liệu này.

- Chỉ nạp tài liệu mà ứng dụng có quyền xử lý và sử dụng.
- Loại bỏ hoặc che dữ liệu nhạy cảm trước khi gửi đến dịch vụ bên ngoài khi chính sách yêu cầu.
- Áp dụng lọc theo tenant và quyền người dùng trước hoặc trong truy xuất; không dựa vào prompt để bảo vệ dữ liệu.
- Bảo vệ thông tin xác thực bằng secret manager hoặc cơ chế quản lý bí mật tương đương.
- Giới hạn quyền đọc, ghi, quản trị và truy cập mạng đối với vector store.
- Có chính sách lưu giữ, xóa và cập nhật tài liệu để dữ liệu đã bị thu hồi không tiếp tục xuất hiện trong kết quả truy xuất.
- Không ghi toàn bộ prompt, nội dung tài liệu hoặc thông tin cá nhân vào log nếu không cần thiết.

Một vector store hỗ trợ lọc metadata không tự động bảo đảm cô lập dữ liệu. Ứng dụng phải tạo bộ lọc từ danh tính và quyền đã xác thực ở phía server, đồng thời kiểm tra rằng truy vấn không thể bỏ qua bộ lọc đó.

## 9. Checklist trước khi bắt đầu thí nghiệm

Trước khi chạy pipeline RAG đầu tiên, xác nhận các điểm sau:

- [ ] Đã xác định loại tài liệu, ngôn ngữ và dạng câu hỏi dự kiến.
- [ ] Đã chọn ít nhất một chat model và có tập câu hỏi để đánh giá câu trả lời.
- [ ] Đã chọn embedding model có kết quả tìm kiếm chấp nhận được trên tiếng Việt và dữ liệu miền.
- [ ] Đã xác nhận số chiều embedding và metric tương thích với vector store.
- [ ] Đã xác định cách lưu metadata, phiên bản nguồn và vị trí trích dẫn.
- [ ] Đã xác nhận các starter và phiên bản Spring AI tương thích.
- [ ] Đã kiểm tra giới hạn token, batch, timeout, độ trễ và chi phí.
- [ ] Đã xác định dữ liệu nào được gửi đến nhà cung cấp bên ngoài và cách bảo vệ dữ liệu.
- [ ] Đã lưu manifest để có thể tái lập cấu hình và so sánh kết quả.

Một thí nghiệm tốt bắt đầu từ câu hỏi và dữ liệu cần giải quyết, sau đó mới chọn chat model, embedding model và vector store. Khi từng thành phần được đánh giá riêng và cấu hình được ghi nhận đầy đủ, nhóm phát triển có thể giải thích vì sao một lựa chọn phù hợp, phát hiện giới hạn của nó và thay đổi có kiểm soát khi yêu cầu của ứng dụng tăng lên.
