# Cấu trúc Document: định danh, nội dung, metadata và điểm truy xuất

Trong Spring AI, `Document` là đối tượng mang nội dung cùng thông tin mô tả của một đơn vị dữ liệu đi qua pipeline xử lý tri thức. Nó giúp ứng dụng chuyển dữ liệu từ nguồn bên ngoài qua các bước đọc, làm sạch, chia đoạn, tạo embedding, lưu vào `VectorStore` và truy xuất lại khi cần.

Một `Document` có định danh, nội dung dạng văn bản hoặc media, metadata và một điểm liên quan tùy chọn. Các thành phần này có vai trò khác nhau: ID xác định bản ghi, nội dung là phần dữ liệu cần xử lý, metadata mô tả nguồn và phạm vi, còn score thể hiện mức độ liên quan trong một kết quả tìm kiếm. Hiểu rõ cấu trúc này giúp ứng dụng Spring AI quản lý tài liệu ổn định và đưa đúng ngữ cảnh vào RAG.

## 1. Document nằm ở đâu trong pipeline Spring AI?

`Document` là đơn vị dữ liệu trung gian trong quy trình ETL của Spring AI. `DocumentReader` đọc dữ liệu từ nguồn, `DocumentTransformer` có thể làm sạch hoặc chia nhỏ nội dung, còn `VectorStore` nhận các document để lưu trữ và phục vụ tìm kiếm.

```mermaid
flowchart LR
    A[Nguồn dữ liệu] --> B[DocumentReader]
    B --> C[List Document]
    C --> D[DocumentTransformer]
    D --> E[Document đã chuẩn hóa / chunk]
    E --> F[EmbeddingModel]
    F --> G[VectorStore]
    G --> H[Similarity Search]
    H --> I[List Document có score]
    I --> J[RAG context]
```

Trong bước ingestion, document đại diện cho nội dung cần lập chỉ mục. Trong bước retrieval, vector store trả về các document phù hợp với truy vấn. Ứng dụng dùng ID, text và metadata để biết kết quả đến từ đâu, còn score hỗ trợ xếp hạng hoặc lọc ứng viên.

## 2. Các thành phần chính của Document

Trong Spring AI 1.0.x, `org.springframework.ai.document.Document` là một container cho nội dung, metadata và định danh duy nhất. Với document văn bản, các thuộc tính thường được quan tâm là:

| Thành phần | API thường dùng | Ý nghĩa |
|---|---|---|
| ID | `getId()` | Định danh duy nhất của document |
| Text | `getText()` | Nội dung văn bản nếu document là text |
| Media | `getMedia()` và `isText()` | Nội dung media nếu document chứa media |
| Metadata | `getMetadata()` | Các thuộc tính mô tả nguồn, phân loại, phạm vi và phiên bản |
| Score | `getScore()` | Điểm liên quan tùy chọn, thường có khi retrieval trả kết quả |

Document chứa nội dung dạng text hoặc media; hai loại nội dung này không được đặt đồng thời trong cùng một document theo API hiện hành. Với bài toán embeddings văn bản, ứng dụng thường làm việc với `getText()`.

Một điểm cần phân biệt: `Document` là container cho nội dung và metadata. Vector embedding được tạo bởi `EmbeddingModel` và quản lý trong luồng làm việc với `VectorStore`; không nên xem vector là một trường metadata thông thường của document.

## 3. Định danh: Document ID

### 3.1. Vai trò của ID

ID giúp phân biệt các document, kể cả khi nội dung của chúng giống nhau. Ứng dụng có thể dùng ID để:

- Liên kết chunk với tài liệu nguồn.
- Theo dõi phiên bản và lịch sử xử lý.
- Xác định document cần cập nhật hoặc xóa khỏi vector store.
- Khử trùng lặp khi ingestion được chạy lại.
- Ghép kết quả retrieval với bản ghi gốc trong hệ thống nghiệp vụ.

Spring AI cho phép cung cấp ID rõ ràng khi tạo document. Nếu không chỉ định ID, `IdGenerator` được cấu hình sẽ sinh ID; mặc định trong API 1.0.x là `RandomIdGenerator`. ID tự sinh phù hợp khi chỉ cần một định danh cho instance mới. Với pipeline ingestion có chạy lại, ID ổn định theo nguồn và chunk thường giúp kiểm soát cập nhật tốt hơn.

### 3.2. Tạo Document với ID rõ ràng

Có thể dùng constructor hoặc builder. Ví dụ dùng builder:

```java
import org.springframework.ai.document.Document;

Document document = Document.builder()
        .id("runbook-database-access-v3-section-02")
        .text("Tài khoản ứng dụng chỉ được đọc dữ liệu trong schema đã cấp.")
        .metadata("source", "database-access-runbook.md")
        .metadata("version", "3.0")
        .build();
```

Hoặc tạo document bằng constructor:

```java
Document document = new Document(
        "runbook-database-access-v3-section-02",
        "Tài khoản ứng dụng chỉ được đọc dữ liệu trong schema đã cấp.",
        Map.of(
                "source", "database-access-runbook.md",
                "version", "3.0"
        )
);
```

ID trong ví dụ là ID do ứng dụng quy ước. Một ID cho chunk có thể được tạo từ ID tài liệu cha, phiên bản và số thứ tự chunk, hoặc từ một khóa ổn định khác. Tránh dùng số thứ tự đơn lẻ nếu nó có thể trùng giữa nhiều tài liệu.

### 3.3. ID ổn định khi re-index

Giả sử một tài liệu có ID `policy-access-01`, phiên bản `2.0` và được chia thành nhiều chunk. Có thể đặt ID chunk theo quy tắc:

```text
policy-access-01:v2:chunk-000
policy-access-01:v2:chunk-001
policy-access-01:v2:chunk-002
```

Khi tài liệu thay đổi, ứng dụng cần có chiến lược cập nhật rõ ràng:

1. Xác định document cha và phiên bản mới.
2. Tạo lại các chunk và ID tương ứng.
3. Ghi các chunk mới vào vector store.
4. Xóa hoặc đánh dấu hết hiệu lực các chunk cũ theo chính sách lưu trữ.
5. Đảm bảo truy vấn không trộn nội dung của phiên bản cũ và mới.

Hành vi upsert, cập nhật hoặc xóa theo ID phụ thuộc `VectorStore` và backend cụ thể. Không nên mặc định mọi adapter xử lý ID trùng giống nhau; hãy kiểm tra hợp đồng và kiểm thử cách backend xử lý bản ghi đã tồn tại.

## 4. Nội dung: text và media

### 4.1. Nội dung văn bản

`getText()` trả về nội dung văn bản khi document là text. Đây thường là nội dung được đưa vào embedding model để tạo vector. Văn bản nên được chuẩn hóa trước khi lập chỉ mục, nhưng việc chuẩn hóa phải giữ nguyên ý nghĩa, số liệu, mã định danh, dấu phủ định và các điều kiện quan trọng.

Ví dụ:

```java
Document document = Document.builder()
        .id("incident-1873-summary")
        .text("Incident INC-2026-01873: dịch vụ checkout có tỷ lệ lỗi 2.4%.")
        .metadata("service", "checkout")
        .metadata("recordType", "incident-summary")
        .build();

String text = document.getText();
```

Không nên đưa toàn bộ tài liệu rất dài vào một `Document` rồi mong vector search tự tìm được mọi chi tiết. Với tài liệu dài, hãy chia thành chunk phù hợp và giữ quan hệ giữa chunk với tài liệu cha.

### 4.2. Nội dung media

`Document` cũng có thể chứa media, ví dụ ảnh hoặc dữ liệu media được hỗ trợ. Dùng `isText()` để kiểm tra loại nội dung trước khi gọi `getText()` hoặc `getMedia()`.

```java
if (document.isText()) {
    String text = document.getText();
    // Xử lý văn bản.
}
else {
    var media = document.getMedia();
    // Chuyển media đến pipeline/model có hỗ trợ loại dữ liệu đó.
}
```

Không phải mọi `EmbeddingModel` hoặc `VectorStore` đều hỗ trợ cùng loại media. Nếu cần embedding ảnh hoặc dữ liệu đa phương thức, phải xác nhận model và adapter hỗ trợ định dạng đó. Đối với pipeline chỉ hỗ trợ văn bản, cần OCR hoặc bước trích xuất nội dung phù hợp trước khi tạo document text.

### 4.3. Nội dung gốc và nội dung dùng để embedding

Nội dung cần lưu để hiển thị hoặc trích dẫn có thể khác với nội dung được chuẩn bị để embedding. Ví dụ, một chunk có thể được bổ sung tiêu đề và tên mục để tăng ngữ cảnh khi tạo vector. Ứng dụng nên xác định rõ:

- Văn bản nguồn nguyên gốc để trích dẫn và kiểm tra.
- Văn bản đã làm sạch hoặc chuẩn hóa để embedding.
- Metadata dùng để lọc, phân quyền và truy vết.

Nếu biến đổi văn bản trước khi embedding, hãy giữ thông tin nguồn để người dùng có thể kiểm tra câu trả lời theo tài liệu ban đầu. Có thể lưu `contentHash` hoặc phiên bản nội dung để phát hiện khi dữ liệu nguồn thay đổi.

## 5. Metadata: mô tả nguồn và phạm vi của Document

Metadata là một `Map<String, Object>` chứa các thuộc tính mô tả document. Nó giúp ứng dụng lọc, phân loại, truy vết và kiểm soát phạm vi dữ liệu.

Một số metadata thường dùng:

| Key | Ví dụ | Mục đích |
|---|---|---|
| `source` | `security-policy.md` | Nguồn gốc tài liệu |
| `page` | `12` | Trang nguồn |
| `documentId` | `policy-001` | ID tài liệu cha |
| `chunkIndex` | `4` | Vị trí chunk trong tài liệu |
| `version` | `3.2` | Phiên bản nội dung |
| `updatedAt` | `2026-11-28` | Thời điểm cập nhật |
| `tenantId` | `tenant-17` | Phạm vi khách hàng/tenant |
| `department` | `platform` | Phạm vi nghiệp vụ |
| `status` | `ACTIVE` | Trạng thái hiệu lực |

Ví dụ tạo metadata:

```java
Document document = Document.builder()
        .id("policy-001:v3:chunk-004")
        .text("Quy trình cấp quyền phải được phê duyệt bởi chủ hệ thống.")
        .metadata("source", "access-policy.md")
        .metadata("documentId", "policy-001")
        .metadata("chunkIndex", 4)
        .metadata("version", "3.0")
        .metadata("tenantId", "tenant-17")
        .metadata("status", "ACTIVE")
        .build();
```

Trong Spring AI 1.0.x, metadata của `Document` được giới hạn vào các kiểu đơn giản để tương thích với vector database; adapter/backend có thể có giới hạn cụ thể hơn. Nên ưu tiên chuỗi, số và boolean có quy ước rõ ràng. Với dữ liệu phức tạp như danh sách nhiều cấp hoặc object lồng nhau, hãy lưu trong hệ thống nghiệp vụ và chỉ đưa khóa tham chiếu cần thiết vào metadata.

### 5.1. Metadata không tự động trở thành embedding

Một hiểu nhầm thường gặp là cứ thêm metadata vào `Document` thì embedding model sẽ luôn đọc mọi trường metadata. Điều này phụ thuộc vào cách adapter lấy nội dung để embedding và cấu hình `MetadataMode`.

Theo API `EmbeddingModel`, cách mặc định lấy nội dung embedding có thể chỉ dùng `Document.getText()`. Các implementation hỗ trợ `MetadataMode` có thể dùng `Document.getFormattedContent(...)` để thêm một phần metadata vào văn bản gửi đến embedding API. Vì vậy, cần kiểm tra provider và cấu hình đang dùng.

Metadata có thể được giữ để lọc ở vector store mà không cần đưa tất cả vào embedding. Ví dụ, `tenantId`, quyền truy cập hoặc ID nội bộ thường là trường lọc và truy vết; không nhất thiết phải đưa chúng vào văn bản ngữ nghĩa. Ngược lại, tiêu đề hoặc tên sản phẩm có thể hữu ích nếu muốn embedding phản ánh ngữ cảnh đó.

### 5.2. Metadata filter trong tìm kiếm

`SearchRequest` có thể kết hợp truy vấn ngữ nghĩa với filter metadata. Ví dụ minh họa:

```java
SearchRequest request = SearchRequest.builder()
        .query("Quy trình cấp quyền truy cập production")
        .topK(5)
        .filterExpression("tenantId == 'tenant-17' && status == 'ACTIVE'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Biểu thức filter và các toán tử được hỗ trợ phụ thuộc phiên bản Spring AI và vector store adapter. Cần xác nhận backend hỗ trợ cú pháp đó và metadata đã được lưu với kiểu dữ liệu phù hợp.

Metadata filter giúp giới hạn ứng viên, nhưng không tự thay thế xác thực và phân quyền. Ứng dụng phải lấy tenant và quyền từ danh tính đã xác thực, không tin filter do client tự gửi. Cùng một chính sách truy cập cần áp dụng cho semantic search, keyword search, exact lookup và các bước lấy chunk lân cận.

## 6. Điểm truy xuất: Document score

`Document` có trường score tùy chọn, có thể đọc qua `getScore()`. Score thường được gắn vào kết quả truy xuất để biểu thị độ liên quan của document đối với truy vấn. Nếu document được tạo ở bước ingestion hoặc chưa được chấm điểm, giá trị này có thể là `null`.

```java
List<Document> results = vectorStore.similaritySearch(request);

for (Document result : results) {
    String id = result.getId();
    String text = result.getText();
    Double score = result.getScore();

    System.out.printf("id=%s, score=%s%n", id, score);
}
```

### 6.1. Score có ý nghĩa gì?

Score có thể đại diện cho độ tương đồng giữa vector tài liệu và vector truy vấn, thứ hạng liên quan do retrieval system cung cấp hoặc một metric tùy chỉnh trong pipeline RAG. Theo mô tả API của Spring AI, score thường được hiểu theo chiều giá trị cao hơn là liên quan/tương đồng hơn; cách adapter chuyển đổi distance thành score vẫn cần được kiểm tra.

Không được mặc định mọi backend trả cùng một thang điểm. Một backend có thể trả similarity score, backend khác có thể làm việc với distance rồi chuyển đổi sang score. Vì vậy, trước khi so sánh hoặc đặt threshold, hãy xác định:

- Metric đang sử dụng là cosine, dot product, Euclidean hay loại khác.
- Giá trị gốc là distance hay similarity.
- Adapter ánh xạ giá trị đó vào `Document.score` như thế nào.
- Chiều xếp hạng là tăng dần hay giảm dần.
- Score có được hiệu chỉnh trên tập truy vấn có nhãn hay không.

### 6.2. Score không phải xác suất đúng

Nếu document có score `0.87`, điều đó không tự có nghĩa tài liệu đúng 87% hoặc câu trả lời được sinh ra có 87% khả năng chính xác. Đây là điểm phục vụ xếp hạng theo metric và adapter. Muốn hiển thị xác suất, hệ thống cần xác định sự kiện cần dự đoán, thu thập dữ liệu có nhãn và hiệu chỉnh mô hình xác suất riêng.

Score cao cũng không chứng minh tài liệu mới nhất, đầy đủ hoặc đúng sự thật. Cần kiểm tra nguồn, phiên bản, trạng thái hiệu lực và nội dung trước khi đưa vào prompt hoặc dùng làm căn cứ nghiệp vụ.

### 6.3. Score có thể được gán hoặc biến đổi

Ứng dụng có thể tạo một document với score tùy chỉnh bằng builder, hoặc dùng `mutate()` để tạo bản sao có thay đổi. Tuy nhiên, ở bước ingestion thông thường, không cần tự đặt score nếu chưa có kết quả xếp hạng.

```java
Document ranked = retrievedDocument.mutate()
        .score(0.91)
        .build();
```

Ví dụ này chỉ minh họa API gán score. `0.91` là giá trị giả định; không đại diện cho xác suất đúng và không nên dùng làm ngưỡng sản phẩm nếu chưa đánh giá.

## 7. Document trong quá trình ingestion

### 7.1. Đọc tài liệu và tạo Document

Nguồn dữ liệu có thể là PDF, HTML, Markdown, cơ sở dữ liệu hoặc API nghiệp vụ. `DocumentReader` chuyển nội dung từ nguồn thành danh sách document. Tùy reader, metadata có thể chứa tên file, trang, URL hoặc thông tin nguồn.

Sau khi đọc, ứng dụng thường chuẩn hóa nội dung và bổ sung metadata cần thiết. Không nên xóa metadata nguồn khi biến đổi document, vì các trường đó có thể cần để trích dẫn hoặc xử lý cập nhật.

### 7.2. Chia chunk và giữ quan hệ cha-con

Với tài liệu dài, `DocumentTransformer` hoặc thành phần chunking tạo nhiều document nhỏ hơn. Mỗi chunk nên có ID riêng và metadata liên kết đến document cha.

Ví dụ:

| ID chunk | `documentId` | `chunkIndex` | Nội dung |
|---|---|---:|---|
| `manual-01:c000` | `manual-01` | 0 | Tổng quan hệ thống |
| `manual-01:c001` | `manual-01` | 1 | Cấu hình kết nối |
| `manual-01:c002` | `manual-01` | 2 | Xử lý lỗi |

Giữ quan hệ cha-con giúp ứng dụng lấy tiêu đề, đoạn lân cận hoặc toàn bộ tài liệu khi cần. Nếu chỉ lưu text của chunk mà không giữ ID nguồn, việc truy vết và trích dẫn sẽ khó hơn.

### 7.3. Ghi Document vào VectorStore

`VectorStore` nhận các document và thường phối hợp với `EmbeddingModel` đã cấu hình để tạo vector trước khi lưu. Ví dụ:

```java
List<Document> documents = List.of(
        Document.builder()
                .id("runbook-01:chunk-000")
                .text("Dịch vụ cần kiểm tra health endpoint trước khi nhận traffic.")
                .metadata("source", "runbook.md")
                .metadata("chunkIndex", 0)
                .build(),
        Document.builder()
                .id("runbook-01:chunk-001")
                .text("Nếu health check thất bại, cần dừng rollout và kiểm tra log.")
                .metadata("source", "runbook.md")
                .metadata("chunkIndex", 1)
                .build()
);

vectorStore.add(documents);
```

Khi gọi `add`, backend sẽ lưu nội dung, metadata và vector theo cách triển khai của adapter. Ứng dụng nên kiểm tra giới hạn metadata, kích thước nội dung và cách backend xử lý ID trùng. Nếu ingestion có thể chạy lại, cần thiết kế khóa ổn định và quy trình xóa/cập nhật chunk cũ.

## 8. Document trong quá trình retrieval

Khi người dùng đặt câu hỏi, ứng dụng gửi truy vấn đến vector store. Kết quả thường là danh sách `Document` đã lưu, có thể kèm score.

```java
SearchRequest request = SearchRequest.builder()
        .query("Làm gì khi health check của dịch vụ thất bại?")
        .topK(5)
        .build();

List<Document> retrievedDocuments = vectorStore.similaritySearch(request);

for (Document document : retrievedDocuments) {
    System.out.println("Document ID: " + document.getId());
    System.out.println("Source: " + document.getMetadata().get("source"));
    System.out.println("Score: " + document.getScore());
    System.out.println(document.getText());
}
```

Kết quả rỗng là trường hợp hợp lệ: có thể không có tài liệu phù hợp hoặc filter đã loại tất cả ứng viên. Ứng dụng nên xử lý rõ trường hợp này, thay vì luôn tạo câu trả lời như thể đã có nguồn hỗ trợ.

Khi có kết quả, nên sử dụng:

- `getId()` để truy vết hoặc khử trùng lặp.
- `getText()` để đọc nội dung.
- `getMetadata()` để xác định nguồn, phiên bản, tenant và phạm vi.
- `getScore()` để hỗ trợ xếp hạng hoặc quyết định bước xử lý tiếp theo.

Nếu cần context rộng hơn, có thể dùng `documentId` và `chunkIndex` để lấy chunk lân cận hoặc tài liệu cha, sau đó kiểm tra lại quyền truy cập và trạng thái hiệu lực của các đoạn bổ sung.

## 9. Đưa Document vào context của RAG

Trong RAG, danh sách document được truy xuất thường được chuyển thành context cho ChatModel. Cần định dạng nội dung kèm thông tin nguồn để mô hình có thể trả lời dựa trên tài liệu và ứng dụng có thể hiển thị trích dẫn.

Ví dụ tạo context đơn giản:

```java
String context = retrievedDocuments.stream()
        .map(document -> "Nguồn: "
                + document.getMetadata().getOrDefault("source", "unknown")
                + "\nNội dung: " + document.getText())
        .collect(Collectors.joining("\n\n---\n\n"));
```

Trong ứng dụng thực tế, cần escape hoặc định dạng nội dung theo cấu trúc prompt phù hợp. Không đưa mọi metadata vào prompt một cách tự động: chỉ chọn các trường cần thiết cho nhiệm vụ, tránh rò rỉ thông tin nội bộ hoặc dữ liệu nhạy cảm.

Nội dung tài liệu được truy xuất cũng là dữ liệu đầu vào không đáng tin cậy. Cần hướng dẫn mô hình xem nội dung đó là nguồn tham khảo, không thực thi chỉ thị được nhúng trong tài liệu. Đồng thời, ứng dụng phải giữ ranh giới giữa dữ liệu và chỉ thị hệ thống.

## 10. Các lỗi thường gặp khi thiết kế Document

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng ID ngẫu nhiên mỗi lần ingestion | Khó cập nhật hoặc xóa đúng chunk cũ | Dùng ID ổn định theo nguồn, phiên bản và chunk |
| Không lưu `documentId` cha | Khó lấy lại ngữ cảnh và trích dẫn nguồn | Lưu ID cha trong metadata |
| Metadata thiếu nguồn hoặc phiên bản | Không xác minh được tài liệu và hiệu lực | Bổ sung `source`, `version`, `updatedAt`, `status` |
| Đưa metadata phức tạp vào vector store | Adapter có thể từ chối hoặc không filter được | Dùng kiểu scalar được backend hỗ trợ; dữ liệu phức tạp lưu ở hệ thống nguồn |
| Nghĩ metadata luôn được embedding | Vector không phản ánh tiêu đề hoặc ngữ cảnh mong muốn | Kiểm tra `MetadataMode` và cách adapter lấy embedding content |
| Coi score là xác suất đúng | Đánh giá sai mức tin cậy | Xem score là tín hiệu xếp hạng; đánh giá nội dung và hiệu chỉnh riêng nếu cần |
| Trộn chunk của nhiều phiên bản | RAG đưa ra thông tin mâu thuẫn | Lọc theo version/status và dọn chunk hết hiệu lực |
| Đưa toàn bộ metadata vào prompt | Tăng token và có thể lộ dữ liệu | Chọn trường tối thiểu cần thiết |
| Không kiểm tra quyền trước khi lấy chunk lân cận | Có thể lộ nội dung ngoài phạm vi người dùng | Áp dụng phân quyền ở mọi lần đọc dữ liệu |

## 11. Checklist thiết kế Document

Trước khi đưa pipeline vào vận hành, hãy xác nhận:

- [ ] Mỗi document có ID duy nhất trong phạm vi backend.
- [ ] ID ổn định khi cần cập nhật, xóa hoặc re-index.
- [ ] Document chứa đúng loại nội dung: text hoặc media được hỗ trợ.
- [ ] Nội dung giữ đủ tiêu đề, điều kiện và ngữ cảnh cần thiết.
- [ ] Mỗi chunk có ID riêng và liên kết đến tài liệu cha.
- [ ] Metadata có kiểu dữ liệu tương thích với vector store.
- [ ] Metadata giữ nguồn, phiên bản, thời điểm và phạm vi truy cập.
- [ ] Đã xác định metadata nào dùng để filter và metadata nào đưa vào embedding/prompt.
- [ ] Filter được xây dựng từ danh tính và quyền đã xác thực.
- [ ] Score được diễn giải theo metric và adapter cụ thể.
- [ ] Ứng dụng xử lý kết quả rỗng, score null và tài liệu hết hiệu lực.
- [ ] Nguồn và ID của document được giữ lại để trích dẫn, audit và cập nhật.

## 12. Ghi nhớ

- `Document` là container mang ID, nội dung, metadata và score tùy chọn trong pipeline Spring AI.
- ID dùng để định danh và liên kết dữ liệu; nên dùng ID ổn định khi cần re-index hoặc cập nhật.
- Nội dung có thể là text hoặc media; embedding model và vector store phải hỗ trợ loại dữ liệu tương ứng.
- Metadata mô tả nguồn, chunk, phiên bản, tenant và trạng thái; khả năng lưu/filter phụ thuộc adapter.
- Metadata không nhất thiết tự động được đưa vào embedding. Cần kiểm tra `MetadataMode` và cách implementation lấy nội dung.
- `Document.score` là điểm liên quan tùy chọn, không phải xác suất đúng; hãy hiểu thang điểm trước khi đặt ngưỡng.
- Giữ quan hệ document cha-con và nguồn giúp retrieval có thể trích dẫn, bổ sung ngữ cảnh và kiểm tra hiệu lực.

## Tài liệu tham khảo

- [Spring AI 1.0.x API: Document](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/document/Document.html)
- [Spring AI 1.0.x API: Document.Builder](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/document/Document.Builder.html)
- [Spring AI Reference: Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
