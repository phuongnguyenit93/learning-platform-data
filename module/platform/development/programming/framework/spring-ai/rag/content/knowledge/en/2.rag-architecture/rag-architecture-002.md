# Tách thu thập, biến đổi, lập chỉ mục và truy xuất

Một ứng dụng Retrieval-Augmented Generation (RAG) thường có hai luồng chạy riêng. Luồng nạp dữ liệu đưa tài liệu từ các nguồn vào kho vector; luồng hỏi đáp dùng câu hỏi để tìm những đoạn tài liệu phù hợp rồi đưa chúng vào ngữ cảnh cho mô hình ngôn ngữ. Chia hệ thống thành các công đoạn thu thập, biến đổi, lập chỉ mục và truy xuất giúp mỗi công đoạn có đầu vào, đầu ra, trách nhiệm và cách đo lường rõ ràng.

Trong Spring AI, `Document` là cấu trúc trao đổi quan trọng giữa các công đoạn. `DocumentReader` đọc dữ liệu thành danh sách `Document`; `DocumentTransformer` biến đổi danh sách đó; `TokenTextSplitter` là một transformer dùng để chia văn bản; `VectorStore` cung cấp giao diện ghi và tìm kiếm tài liệu trong kho vector. Các abstraction này giúp ứng dụng thay đổi nguồn dữ liệu hoặc nhà cung cấp vector store mà không phải viết lại toàn bộ luồng RAG.

## 1. Bức tranh kiến trúc

```mermaid
flowchart LR
    subgraph Ingestion[Luồng nạp dữ liệu]
        A[Nguồn dữ liệu] --> B[Thu thập và trích xuất]
        B --> C[Chuẩn hóa và làm sạch]
        C --> D[Chia đoạn và gắn metadata]
        D --> E[Tạo embedding và lập chỉ mục]
        E --> F[(Vector store)]
    end

    subgraph Query[Luồng truy vấn]
        Q[Câu hỏi] --> R[Chuẩn hóa hoặc viết lại truy vấn]
        R --> S[Embedding truy vấn và tìm kiếm]
        F --> S
        S --> T[Lọc, xếp hạng và chọn ngữ cảnh]
        T --> U[Prompt có ngữ cảnh]
        U --> V[Mô hình ngôn ngữ]
        V --> W[Câu trả lời và nguồn tham chiếu]
    end
```

Luồng nạp dữ liệu thường chạy khi có tài liệu mới, tài liệu thay đổi hoặc một đợt đồng bộ theo lịch. Nó có thể chạy bất đồng bộ và xử lý theo lô. Luồng truy vấn chạy khi người dùng đặt câu hỏi và thường phải đáp ứng độ trễ thấp. Hai luồng dùng chung hợp đồng dữ liệu và kho chỉ mục, nhưng có nhịp chạy và yêu cầu vận hành khác nhau.

| Công đoạn | Đầu vào | Đầu ra | Trách nhiệm chính |
|---|---|---|---|
| Thu thập | Tệp, trang web, cơ sở dữ liệu, hệ thống nghiệp vụ | Nội dung thô cùng thông tin nguồn | Đọc đủ dữ liệu, xác định nguồn và phiên bản |
| Biến đổi | Nội dung thô | Các `Document` đã chuẩn hóa và chia đoạn | Làm sạch, bảo toàn cấu trúc, gắn metadata |
| Lập chỉ mục | Các đoạn tài liệu | Vector và metadata có thể tìm kiếm | Tạo embedding, ghi, cập nhật và xóa chỉ mục |
| Truy xuất | Câu hỏi và ngữ cảnh quyền truy cập | Các đoạn liên quan có nguồn gốc | Tìm kiếm, lọc quyền, xếp hạng và chọn ngữ cảnh |

Ranh giới giữa các bước nên được thể hiện bằng dữ liệu có cấu trúc. Nếu một bước chỉ trả về chuỗi văn bản mà làm mất định danh tài liệu, phiên bản hoặc quyền truy cập, những bước sau sẽ khó dẫn nguồn, cập nhật và bảo vệ dữ liệu chính xác.

## 2. Thu thập: lấy dữ liệu và giữ lại nguồn gốc

Thu thập chịu trách nhiệm kết nối đến nguồn, đọc nội dung và ghi nhận tài liệu đến từ đâu. Nguồn có thể là PDF, Word, HTML, trang web, bảng dữ liệu, cơ sở dữ liệu hoặc API của một hệ thống nội bộ. Bộ đọc phù hợp sẽ phụ thuộc định dạng và cách xác thực của nguồn.

Với Spring AI, một `DocumentReader` trả về danh sách `Document`. Mỗi `Document` chứa phần nội dung và metadata đi kèm. Metadata là nơi lưu thông tin cần thiết để truy nguyên hoặc lọc dữ liệu về sau, chẳng hạn:

| Metadata | Mục đích |
|---|---|
| `source_id` | Định danh ổn định của tài liệu ở hệ thống nguồn |
| `source_uri` | Đường dẫn hoặc địa chỉ có thể mở lại nguồn |
| `source_version` | Phiên bản, số lần sửa đổi hoặc mã checksum của nguồn |
| `tenant_id` | Phạm vi tổ chức sở hữu dữ liệu trong hệ thống nhiều tenant |
| `access_groups` | Nhóm hoặc phạm vi được phép đọc tài liệu |
| `created_at`, `updated_at` | Thời điểm tạo và cập nhật ở nguồn |
| `content_type` | Định dạng hoặc loại nội dung đã trích xuất |

Ví dụ, khi đọc một tài liệu quy trình từ kho tệp, nội dung và metadata có thể được biểu diễn như sau:

```java
Document document = new Document(
    extractedText,
    Map.of(
        "source_id", "policy-refund-2026",
        "source_uri", "s3://company-docs/policies/refund.pdf",
        "source_version", "sha256:8f2a...",
        "tenant_id", "tenant-42",
        "access_groups", List.of("support", "finance"),
        "content_type", "application/pdf"
    )
);
```

Đoạn mã minh họa việc tạo `Document` sau khi bộ đọc đã trích xuất văn bản; `extractedText` và metadata nguồn được cung cấp bởi ứng dụng. Khi triển khai thực tế, không nên dùng đường dẫn tệp làm định danh duy nhất nếu nguồn có thể đổi tên hoặc di chuyển. Hãy dùng một `source_id` ổn định và lưu phiên bản riêng.

Thu thập cũng cần phát hiện những trường hợp không thể lập chỉ mục: tệp rỗng, tệp hỏng, định dạng không hỗ trợ, nội dung chỉ có ảnh nhưng chưa OCR, lỗi xác thực hoặc nguồn tạm thời không truy cập được. Ghi nhận lỗi theo từng tài liệu giúp một tài liệu hỏng không làm dừng cả lô. Với nguồn có thể thay đổi, cần lấy được dấu thời gian hoặc phiên bản để xác định khi nào phải nạp lại.

Không phải dữ liệu đọc được đều nên đưa vào vector store. Trước khi chuyển sang bước biến đổi, ứng dụng cần áp dụng chính sách nguồn được phép, loại bỏ dữ liệu ngoài phạm vi và xác định cách xử lý thông tin bí mật hoặc dữ liệu cá nhân. Việc che dữ liệu trong prompt ở bước cuối không thay thế được kiểm soát dữ liệu ngay từ lúc thu thập.

## 3. Biến đổi: chuẩn hóa nội dung và chia thành đoạn

Văn bản trích xuất từ nhiều nguồn thường không đồng nhất. PDF có thể chứa ngắt dòng giữa câu, HTML có thể lẫn menu và chân trang, tài liệu có thể lặp tiêu đề ở mỗi trang. Bước biến đổi làm cho nội dung nhất quán hơn trước khi embedding.

Các thao tác phổ biến gồm:

- Chuẩn hóa Unicode, khoảng trắng và ký tự xuống dòng; loại bỏ phần điều hướng, chân trang hoặc nội dung lặp không có giá trị.
- Giữ lại tiêu đề, cấu trúc mục, bảng và quan hệ giữa các phần khi chúng có ý nghĩa đối với câu hỏi.
- Chuẩn hóa metadata và bổ sung thông tin vị trí như số trang, tiêu đề mục hoặc đoạn nguồn.
- Phát hiện nội dung trùng lặp và xử lý tài liệu đã bị thu hồi hoặc thay thế.
- Che hoặc loại bỏ trường nhạy cảm theo chính sách dữ liệu trước khi lưu nội dung và tạo embedding.

Sau khi chuẩn hóa, văn bản dài cần được chia thành các đoạn nhỏ (*chunk*). Mô hình embedding và mô hình sinh đều có giới hạn token; một đoạn quá dài có thể làm mất trọng tâm khi embedding, còn một đoạn quá ngắn có thể thiếu ngữ cảnh để hiểu. Kích thước đoạn vì vậy là tham số thiết kế cần đo lường trên bộ câu hỏi thực tế.

Một số chiến lược chia đoạn thường gặp:

| Chiến lược | Cách hoạt động | Phù hợp khi |
|---|---|---|
| Theo kích thước token | Chia văn bản theo số token mục tiêu, có thể thêm phần chồng lấn | Nội dung tương đối đồng nhất, cần giới hạn kích thước |
| Theo cấu trúc | Ưu tiên ranh giới tiêu đề, mục, đoạn, trang hoặc bản ghi | Tài liệu có cấu trúc rõ như hướng dẫn, hợp đồng, tài liệu kỹ thuật |
| Theo ngữ nghĩa | Tách tại điểm chủ đề hoặc ngữ nghĩa thay đổi | Đoạn văn dài có nhiều chủ đề và ranh giới không theo định dạng |
| Cha-con | Lập chỉ mục đoạn nhỏ để tìm kiếm, sau đó lấy thêm phần cha rộng hơn | Cần độ chính xác tìm kiếm nhưng vẫn muốn đưa đủ ngữ cảnh vào prompt |

Chồng lấn (*overlap*) giúp giữ mối liên hệ giữa hai đoạn nằm hai bên ranh giới cắt. Tuy nhiên, overlap quá lớn tạo nhiều nội dung trùng lặp, tăng chi phí embedding và khiến kết quả truy xuất lặp lại. Nếu tài liệu có cấu trúc, nên ưu tiên chia theo cấu trúc trước rồi mới giới hạn kích thước từng đoạn.

Spring AI cung cấp `TokenTextSplitter` để chia `Document` theo token. Ví dụ sau minh họa một cấu hình chia đoạn; các giá trị cần được điều chỉnh theo ngôn ngữ, loại tài liệu, embedding model và giới hạn context của mô hình đang dùng.

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withMinChunkSizeChars(350)
    .withMinChunkLengthToEmbed(5)
    .withMaxNumChunks(10_000)
    .withKeepSeparator(true)
    .build();

List<Document> chunks = splitter.apply(normalizedDocuments);
```

`normalizedDocuments` là danh sách `Document` đã được ứng dụng chuẩn hóa. `apply` tạo ra các đoạn tài liệu để lập chỉ mục. Nếu cần xử lý bảng, mã nguồn, tiêu đề hoặc ranh giới trang đặc biệt, hãy dùng transformer chuyên biệt hoặc tự xây dựng bước chia đoạn phù hợp; chia theo token đơn thuần không hiểu đầy đủ cấu trúc nghiệp vụ.

Mỗi chunk cần giữ metadata truy nguyên về tài liệu gốc. Ngoài metadata được kế thừa, ứng dụng có thể bổ sung `chunk_id`, `chunk_index`, `page_number`, `section_title` hoặc `parent_id`. `chunk_id` nên ổn định theo tài liệu, phiên bản và vị trí logic để hỗ trợ cập nhật, xóa và gỡ lỗi. Không nên chỉ dựa vào số thứ tự nếu việc chèn một đoạn ở đầu tài liệu có thể làm thay đổi toàn bộ số thứ tự phía sau.

## 4. Lập chỉ mục: tạo embedding và ghi vào vector store

Lập chỉ mục chuyển các chunk thành dữ liệu có thể tìm kiếm. Embedding model ánh xạ nội dung văn bản thành vector số; các vector có quan hệ ngữ nghĩa gần nhau sẽ có xu hướng nằm gần nhau theo phép đo mà vector store hỗ trợ. Vector store lưu vector cùng nội dung hoặc tham chiếu nội dung và metadata, rồi cung cấp API tìm kiếm tương đồng.

Với abstraction `VectorStore` của Spring AI, ứng dụng thường ghi danh sách `Document` bằng `add`. Vector store được cấu hình với embedding model phù hợp sẽ thực hiện việc tạo embedding trong quá trình ghi:

```java
// chunks là danh sách Document đã chuẩn hóa và chia đoạn.
vectorStore.add(chunks);
```

Chi tiết lưu trữ, batching và cách cập nhật bản ghi phụ thuộc implementation của vector store. Vì vậy, cần kiểm tra hành vi của hệ quản trị được chọn đối với ID trùng, upsert, xóa, metadata filter và tính nhất quán sau khi ghi. Không nên giả định mọi nhà cung cấp có cùng ngữ nghĩa cho `add`.

Các quyết định quan trọng ở bước này gồm:

1. **Embedding model và kích thước vector:** mọi vector trong cùng một không gian chỉ mục phải tương thích với model và số chiều đã cấu hình. Đổi embedding model thường đòi hỏi tạo lại embedding cho dữ liệu cũ hoặc xây dựng chỉ mục mới rồi chuyển đổi có kiểm soát.
2. **Định danh và cập nhật:** dùng ID ổn định để nhận biết chunk. Khi nguồn thay đổi, xác định chunk nào cần thêm, cập nhật hoặc xóa; tránh để cả phiên bản cũ và mới cùng xuất hiện như hai nguồn sự thật.
3. **Metadata có thể lọc:** lưu các trường cần thiết cho tenant, quyền truy cập, loại tài liệu, phiên bản và phạm vi thời gian. Tên trường và kiểu dữ liệu phải nhất quán giữa lúc ghi và lúc truy vấn.
4. **Batch và retry:** ghi theo lô phù hợp với giới hạn của embedding provider và vector store. Retry lỗi tạm thời có giới hạn, có backoff và có khả năng chạy lại an toàn.
5. **Xóa và thu hồi:** khi tài liệu nguồn bị xóa hoặc mất quyền sử dụng, phải xóa hoặc vô hiệu hóa các chunk liên quan. Chỉ xóa bản ghi nguồn mà để vector cũ tồn tại có thể khiến RAG tiếp tục tiết lộ nội dung đã thu hồi.

Một quy trình nạp có thể chạy lại nên có tính lặp an toàn (*idempotent*): chạy lại cùng một phiên bản tài liệu không tạo vô hạn bản ghi trùng. Một cách làm phổ biến là tính checksum nội dung, so sánh phiên bản đã lập chỉ mục và chỉ xử lý phần thay đổi. Với thay đổi lớn, có thể lập chỉ mục vào namespace hoặc collection mới, kiểm tra xong rồi chuyển luồng truy vấn sang phiên bản mới.

## 5. Truy xuất: tìm đoạn phù hợp với câu hỏi

Khi người dùng đặt câu hỏi, ứng dụng chuyển câu hỏi thành truy vấn tìm kiếm. Với tìm kiếm vector, embedding model tạo vector truy vấn; vector store so sánh vector đó với các vector đã lập chỉ mục và trả về những `Document` gần nhất. Spring AI biểu diễn tham số tìm kiếm bằng `SearchRequest`.

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(6)
    .similarityThreshold(0.70)
    .filterExpression("tenant_id == 'tenant-42'")
    .build();

List<Document> retrievedDocuments = vectorStore.similaritySearch(request);
```

Đây là ví dụ minh họa: `topK`, ngưỡng tương đồng và cú pháp filter phải được điều chỉnh theo vector store, embedding model và dữ liệu thực tế. Giá trị similarity không nhất thiết có cùng ý nghĩa hoặc thang đo giữa các implementation. Không nên coi một ngưỡng mẫu là quy tắc đúng cho mọi hệ thống.

Truy xuất tốt cần giải quyết đồng thời độ liên quan và quyền truy cập:

- **Lọc theo quyền trước khi dùng kết quả:** tenant và nhóm quyền phải được lấy từ danh tính đã xác thực ở phía máy chủ. Không tin giá trị tenant hoặc nhóm quyền do client tự gửi. Dùng metadata filter để giới hạn tập tài liệu ngay trong truy vấn nếu vector store hỗ trợ; sau đó vẫn kiểm tra quyền theo chính sách của ứng dụng khi cần.
- **Chọn số lượng kết quả:** `topK` quá thấp có thể bỏ sót bằng chứng; quá cao làm prompt dài, tăng chi phí và đưa thêm nội dung nhiễu. Chọn giá trị dựa trên đánh giá truy xuất và ngân sách context.
- **Dùng ngưỡng phù hợp:** threshold có thể loại kết quả không liên quan, nhưng ngưỡng quá cao cũng làm mất tài liệu hữu ích. Hãy đo precision và recall trên tập câu hỏi có đáp án chuẩn.
- **Khử trùng lặp và đa dạng hóa:** nhiều chunk kề nhau từ cùng một tài liệu có thể chiếm hết kết quả. Có thể gộp chunk gần nhau, giới hạn số đoạn mỗi nguồn hoặc tăng độ đa dạng nguồn.
- **Kết hợp tìm kiếm từ khóa:** tên sản phẩm, mã lỗi, số hiệu điều khoản và định danh chính xác thường phù hợp với tìm kiếm từ khóa. Hybrid search kết hợp tín hiệu từ khóa và vector có thể cải thiện các trường hợp này.
- **Xếp hạng lại:** khi cần, lấy một tập ứng viên rộng hơn rồi dùng reranker để sắp xếp theo mức liên quan với câu hỏi. Bước này tăng độ trễ và chi phí, nên cần đo lợi ích trước khi bật mặc định.

Trước khi gửi tài liệu đến mô hình, ứng dụng cần dựng ngữ cảnh có giới hạn. Mỗi đoạn nên đi kèm thông tin nguồn đủ để giải thích câu trả lời, ví dụ tên tài liệu, tiêu đề mục, số trang và liên kết nguồn. Nếu cần dẫn nguồn cho người dùng, hãy giữ quan hệ giữa đoạn được truy xuất và vị trí thực trong tài liệu gốc; không yêu cầu mô hình tự đoán URL hoặc số trang.

## 6. Ghép các bước thành pipeline Spring AI

Một luồng nạp đơn giản có thể diễn đạt bằng các abstraction của Spring AI như sau. Các hàm `normalize` và `attachChunkMetadata` là logic do ứng dụng định nghĩa, vì quy tắc làm sạch và metadata phụ thuộc từng miền dữ liệu.

```java
List<Document> sourceDocuments = documentReader.get();

List<Document> normalizedDocuments = normalize(sourceDocuments);

List<Document> chunks = splitter.apply(normalizedDocuments);
chunks = attachChunkMetadata(chunks);

vectorStore.add(chunks);
```

Luồng truy vấn bắt đầu từ câu hỏi và trả về những đoạn đã truy xuất:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(6)
    .filterExpression(authorizedMetadataFilter)
    .build();

List<Document> evidence = vectorStore.similaritySearch(request);
String context = assembleContextWithSources(evidence);
```

`authorizedMetadataFilter` phải được tạo từ quyền đã xác minh ở phía máy chủ. `assembleContextWithSources` là logic của ứng dụng để giới hạn độ dài, loại nội dung trùng và giữ thông tin nguồn. Sau đó ứng dụng đưa `context` cùng câu hỏi vào prompt hoặc cơ chế RAG advisor phù hợp. Việc dùng `VectorStore` không tự động đảm bảo câu trả lời có căn cứ; chất lượng còn phụ thuộc truy xuất, cách dựng prompt và cách kiểm tra đầu ra.

Trong ứng dụng lớn, nên tách các công đoạn thành service hoặc job có hợp đồng rõ ràng. Ví dụ, `IngestionService` điều phối đọc và biến đổi; `IndexingService` quản lý embedding và ghi vector; `RetrievalService` áp dụng quyền, tìm kiếm và xếp hạng; `AnswerService` dựng prompt và gọi mô hình. Có thể bắt đầu bằng một service đơn giản, rồi tách khi cần chạy bất đồng bộ, mở rộng độc lập hoặc thay đổi nhà cung cấp.

## 7. Đồng bộ dữ liệu và xử lý thay đổi

Chỉ mục vector là bản biểu diễn phục vụ tìm kiếm của dữ liệu nguồn. Nó có thể chậm hơn nguồn trong một khoảng thời gian, vì vậy hệ thống cần một chính sách đồng bộ có thể giải thích được.

Một luồng cập nhật thường gồm các bước: nhận biết tài liệu thay đổi; đọc phiên bản mới; chuẩn hóa và chia đoạn; tạo hoặc cập nhật các chunk; xác nhận ghi thành công; cuối cùng xóa chunk của phiên bản cũ. Nếu xóa bản cũ trước khi ghi bản mới, một lỗi giữa chừng có thể làm tài liệu biến mất khỏi tìm kiếm. Với yêu cầu sẵn sàng cao, hãy ghi phiên bản mới trước, kiểm tra rồi chuyển alias hoặc trạng thái phiên bản đang hoạt động.

Các nguồn phát sinh sự kiện có thể gửi thông báo tạo, sửa hoặc xóa tài liệu. Với nguồn không hỗ trợ sự kiện, có thể quét theo lịch và so sánh checksum hoặc `updated_at`. Dù dùng cách nào, cần lưu trạng thái xử lý theo tài liệu để có thể tiếp tục sau lỗi, tránh bỏ sót và phát hiện bản ghi bị kẹt.

Một số trạng thái xử lý hữu ích là `DISCOVERED`, `EXTRACTED`, `TRANSFORMED`, `INDEXED`, `FAILED` và `DELETED`. Lưu trạng thái, thời điểm, phiên bản và nguyên nhân lỗi giúp vận hành biết tài liệu đang dừng ở đâu. Không nên chỉ dựa vào log văn bản để suy ra trạng thái của hàng triệu tài liệu.

## 8. Đo lường chất lượng và vận hành

Mỗi công đoạn cần có chỉ số riêng để tìm đúng nơi gây lỗi:

| Khu vực | Chỉ số nên theo dõi | Câu hỏi cần trả lời |
|---|---|---|
| Thu thập | Số nguồn đọc thành công, tỷ lệ lỗi trích xuất, độ trễ đồng bộ, tuổi dữ liệu | Tài liệu có được lấy đầy đủ và kịp thời không? |
| Biến đổi | Số tài liệu và chunk, phân bố độ dài chunk, tỷ lệ chunk rỗng hoặc trùng | Nội dung sau xử lý có còn nguyên nghĩa và đủ ngữ cảnh không? |
| Embedding và lập chỉ mục | Thời gian embedding, số vector ghi, lỗi ghi, độ trễ cập nhật và xóa | Chỉ mục có phản ánh phiên bản nguồn hiện tại không? |
| Truy xuất | Recall@k, precision@k, MRR hoặc nDCG, độ trễ tìm kiếm, tỷ lệ không có kết quả | Bằng chứng phù hợp có xuất hiện trong tập kết quả không? |
| Sinh câu trả lời | Độ đúng dẫn nguồn, mức bám sát bằng chứng, tỷ lệ từ chối phù hợp, token và chi phí | Câu trả lời có được hỗ trợ bởi tài liệu và nằm trong ngân sách không? |

Nên xây dựng một tập câu hỏi đánh giá có tài liệu liên quan đã biết. Khi thay đổi chunk size, overlap, embedding model, `topK`, threshold hoặc reranker, chạy lại cùng tập đánh giá để so sánh. Chỉ đo câu trả lời cuối cùng có thể khiến nhóm khó phân biệt lỗi do truy xuất thiếu bằng chứng với lỗi do mô hình diễn giải sai bằng chứng.

Chi phí có thể được kiểm soát bằng cách chỉ lập chỉ mục phần thay đổi, loại trùng trước embedding, xử lý theo batch và chọn kích thước chunk hợp lý. Ở luồng truy vấn, giới hạn số chunk và tổng token ngữ cảnh, cân nhắc cache cho truy vấn lặp và chỉ dùng reranker khi cải thiện chất lượng đủ bù độ trễ. Cache kết quả phải bao gồm phạm vi quyền và phiên bản chỉ mục trong khóa; nếu không, người dùng có thể nhận kết quả được tạo cho một phạm vi truy cập khác.

Log và trace nên liên kết được một câu hỏi với truy vấn tìm kiếm, các chunk đã chọn, phiên bản chỉ mục và lần gọi mô hình. Khi ghi log, tránh lưu toàn bộ nội dung nhạy cảm nếu không cần thiết; có thể ghi ID tài liệu, điểm tìm kiếm, độ dài, mã phiên bản và thông tin chẩn đoán đã được lọc.

## 9. Các lỗi kiến trúc thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Câu trả lời thiếu thông tin có trong tài liệu | Trích xuất lỗi, chunk cắt mất ngữ cảnh hoặc truy xuất không tìm thấy đoạn | Kiểm tra văn bản sau extraction, ranh giới chunk và Recall@k |
| Kết quả chứa tài liệu cũ | Không đồng bộ phiên bản hoặc không xóa chunk cũ | Dùng source version, checksum và quy trình thay thế có kiểm soát |
| Kết quả lặp lại cùng một nội dung | Overlap quá lớn hoặc nhiều chunk liền kề cùng được chọn | Khử trùng lặp, giới hạn chunk mỗi nguồn và điều chỉnh overlap |
| Người dùng thấy tài liệu ngoài quyền | Thiếu metadata quyền hoặc filter được tạo từ dữ liệu client | Tạo filter từ danh tính phía máy chủ và kiểm tra quyền trước khi dựng context |
| Lỗi embedding sau khi đổi model | Vector cũ và mới không cùng không gian hoặc số chiều | Tạo chỉ mục tương thích mới và chuyển đổi phiên bản có kiểm soát |
| Chi phí tăng nhanh | Nạp lại toàn bộ dữ liệu, chunk quá nhỏ hoặc context quá dài | Lập chỉ mục tăng dần, khử trùng lặp và giới hạn token |

## 10. Quy trình thiết kế và kiểm tra

Khi xây dựng một pipeline RAG mới, hãy xác định rõ nguồn dữ liệu và chính sách quyền trước. Tiếp theo, chọn cách trích xuất và metadata cần bảo toàn; thử một vài chiến lược chia đoạn trên mẫu tài liệu đại diện; rồi mới chọn embedding model và vector store. Sau khi có chỉ mục đầu tiên, đánh giá truy xuất bằng câu hỏi thực tế, tinh chỉnh `topK`, threshold và cách dựng context. Cuối cùng, kiểm tra luồng cập nhật, xóa, retry và khôi phục sau lỗi để bảo đảm chỉ mục không bị lệch khỏi nguồn.

Một pipeline được thiết kế tốt cho phép trả lời được bốn câu hỏi ở mọi thời điểm: nội dung này đến từ nguồn nào; nó đã qua những biến đổi nào; nó thuộc phiên bản và phạm vi quyền nào; và vì sao nó được chọn cho câu hỏi hiện tại. Khi các thông tin đó được giữ xuyên suốt từ `Document` đến vector store và kết quả truy xuất, ứng dụng Spring AI RAG sẽ dễ kiểm tra, cập nhật, bảo vệ dữ liệu và tối ưu chất lượng hơn.
