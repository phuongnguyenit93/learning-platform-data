# Chuẩn hóa định dạng Document giữa reader, transformer và retriever

Trong một ứng dụng Retrieval-Augmented Generation (RAG) bằng Spring AI, dữ liệu thường đi qua nhiều thành phần: reader đọc nguồn, transformer chuẩn hóa và chia nhỏ nội dung, vector store lập chỉ mục, rồi retriever trả về các đoạn liên quan cho câu hỏi. Nếu mỗi thành phần tự đặt cấu trúc dữ liệu và tên metadata, ứng dụng sẽ mất liên kết với tài liệu gốc, khó dẫn nguồn và dễ gặp lỗi khi thay reader hoặc vector database.

Spring AI dùng `Document` làm đơn vị dữ liệu chung cho nhiều bước trong quy trình này. Một `Document` biểu diễn nội dung văn bản cùng định danh và metadata. Tuy nhiên, chỉ dùng chung một class chưa đủ để bảo đảm tương thích. Nhóm phát triển cần thống nhất ý nghĩa của `id`, nội dung `text`, tên và kiểu metadata, quy tắc khi chia chunk, cũng như cách ánh xạ kết quả truy xuất về nguồn gốc.

Bài học này trình bày cách thiết kế một hợp đồng `Document` ổn định giữa reader, transformer và retriever; cách bảo toàn metadata khi biến đổi; và cách dùng hợp đồng đó để hỗ trợ phân quyền, dẫn nguồn, cập nhật tài liệu và kiểm thử chất lượng RAG.

## 1. Document là đơn vị trao đổi trong pipeline

### 1.1. Ba phần dữ liệu cần thống nhất

Trong Spring AI, `Document` là kiểu dữ liệu biểu diễn một phần nội dung văn bản và metadata liên quan. Tùy phiên bản framework, API khởi tạo hoặc một số phương thức có thể thay đổi, nhưng mô hình khái niệm thường có ba phần:

- **ID:** định danh của document hoặc chunk trong pipeline và vector store.
- **Text:** nội dung văn bản được reader trích xuất hoặc transformer tạo ra.
- **Metadata:** thông tin mô tả nguồn, vị trí, phiên bản, phân quyền và quá trình xử lý.

Một tài liệu PDF có thể được reader chuyển thành một `Document` cho toàn bộ file hoặc nhiều `Document` theo trang. Transformer tiếp tục chia mỗi phần thành nhiều chunk. Vector store lưu các chunk cùng embedding và metadata. Khi truy xuất, vector store trả các `Document` tương ứng với những chunk được chọn.

```mermaid
flowchart LR
    A[Reader] -->|Document nguồn| B[Transformer]
    B -->|Document chunk| C[VectorStore]
    C -->|Document đã truy xuất| D[Retriever]
    D --> E[Context và citation]
```

Điểm quan trọng là các thành phần phải hiểu cùng một ý nghĩa dữ liệu. Ví dụ, nếu reader ghi `sourceId` nhưng transformer chỉ giữ `fileName`, retriever sẽ không thể xác định chắc chắn chunk thuộc tài liệu nào. Nếu transformer tạo ID mới mà không giữ `parentDocumentId`, ứng dụng có thể mất quan hệ giữa chunk và tài liệu gốc.

### 1.2. Hợp đồng nội dung

`text` nên chứa phần nội dung thực sự có ích cho tìm kiếm và sinh câu trả lời. Nội dung cần được chuẩn hóa ở mức vừa đủ để tránh khác biệt vô nghĩa như khoảng trắng hoặc ký tự xuống dòng không nhất quán. Tuy nhiên, chuẩn hóa không được làm mất cấu trúc mang ý nghĩa: tiêu đề, số hiệu điều khoản, mã lỗi, đơn vị, nhãn cột hoặc dấu phân cách giữa các trường.

Không nên trộn các thông tin vận hành như API key, đường dẫn file tạm hoặc object parser vào text. Các thông tin này không giúp retrieval và có thể làm lộ chi tiết nội bộ khi context được gửi đến mô hình.

Với dữ liệu bảng, `text` cần giữ quan hệ giữa giá trị và tên trường. Ví dụ, nội dung `"Q3, 125000, 8.4%"` khó hiểu khi tách khỏi header. Có thể chuẩn hóa thành `"Quý: Q3; Doanh thu: 125000 VND; Tỷ lệ hoàn thành: 8.4%"`. Với HTML, nên giữ tiêu đề và heading có liên quan; với PDF, nên giữ số trang hoặc tiêu đề mục ở metadata hay trong phần văn bản tùy chiến lược chunking.

### 1.3. Hợp đồng định danh

Mỗi `Document` được lưu trong vector store cần có ID duy nhất trong phạm vi collection hoặc index. ID của tài liệu nguồn và ID của chunk là hai khái niệm khác nhau:

- `documentId` nhận diện tài liệu gốc trong hệ thống quản lý tri thức.
- `chunkId` nhận diện một đoạn nội dung cụ thể được lập chỉ mục.
- `parentDocumentId` hoặc `sourceId` liên kết chunk về tài liệu nguồn.

ID chunk nên ổn định trong cùng một phiên bản ingestion để thao tác cập nhật hoặc xóa có thể xác định đúng bản ghi. Một cách tạo ID là kết hợp `documentId`, phiên bản, số thứ tự chunk và dấu vân tay nội dung. Không nên dùng số thứ tự đơn lẻ vì nhiều tài liệu có thể cùng chunk index.

Ví dụ biểu diễn:

```text
documentId = policy-hr-042
documentVersion = 7
chunkIndex = 3
chunkId = policy-hr-042:v7:chunk-0003
```

Ví dụ trên minh họa quy ước đặt tên; ID thực tế có thể được băm để tránh lộ thông tin hoặc giới hạn độ dài. Nếu nội dung thay đổi, phiên bản mới cần có định danh rõ ràng để không ghi đè nhầm dữ liệu của phiên bản đang được sử dụng.

## 2. Thiết kế schema metadata thống nhất

Metadata là cầu nối giữa chunk, tài liệu gốc, quyền truy cập và citation. Nên thống nhất tên trường, kiểu dữ liệu và ý nghĩa ngay từ đầu, rồi dùng schema đó cho mọi reader và transformer.

Một schema tham khảo:

| Trường | Kiểu gợi ý | Phạm vi | Mục đích |
|---|---|---|---|
| `schema_version` | String | Mọi document | Phiên bản hợp đồng metadata |
| `document_id` | String | Nguồn và chunk | ID tài liệu gốc |
| `document_version` | String | Nguồn và chunk | Phiên bản nội dung |
| `chunk_id` | String | Chunk | ID duy nhất của chunk |
| `chunk_index` | Integer | Chunk | Thứ tự chunk trong tài liệu |
| `source_uri` | String | Nguồn và chunk | Tham chiếu đến tài liệu gốc |
| `source_type` | String | Nguồn và chunk | Loại nguồn như `pdf`, `html`, `docx` |
| `page_number` | Integer | Khi có trang | Vị trí trang nguồn |
| `section_path` | String | Khi có cấu trúc mục | Đường dẫn heading hoặc mục |
| `tenant_id` | String | Nguồn và chunk | Phạm vi tổ chức |
| `access_groups` | List hoặc dạng filter tương thích | Nguồn và chunk | Nhóm được phép truy cập |
| `content_hash` | String | Nguồn hoặc chunk | Phát hiện nội dung trùng và thay đổi |
| `ingestion_id` | String | Nguồn và chunk | Liên kết một lần nạp |
| `parser_version` | String | Nguồn và chunk | Theo dõi phiên bản reader/parser |

Tên trường trong bảng là quy ước của ứng dụng, không phải danh sách bắt buộc do Spring AI áp đặt. Chọn kiểu metadata theo khả năng filter và lưu trữ của vector database. Nếu backend chỉ hỗ trợ filter trên scalar, có thể cần chuẩn hóa nhóm quyền thành các trường riêng hoặc một biểu diễn chuỗi có quy tắc rõ ràng. Không giả định mọi backend xử lý list, ngày tháng hoặc kiểu số giống nhau.

### 2.1. Phân biệt metadata nguồn và metadata chunk

Metadata nguồn mô tả tài liệu gốc: ID, phiên bản, URI, MIME type, tenant, nhóm quyền, ngày cập nhật. Metadata chunk mô tả đoạn được tạo ra: chunk ID, index, vị trí bắt đầu/kết thúc, trang hoặc section cụ thể.

Khi transformer tạo chunk, nó kế thừa metadata nguồn cần thiết và bổ sung metadata chunk. Không nên chỉ sao chép toàn bộ metadata một cách máy móc. Một trường như `page_number` chỉ đúng nếu chunk thuộc một trang duy nhất; nếu chunk ghép nhiều trang, nên lưu `page_start` và `page_end` hoặc một danh sách vị trí phù hợp. Một trường `section_path` cần phản ánh mục thực sự chứa chunk.

### 2.2. Kiểu dữ liệu và chuẩn hóa giá trị

Metadata dùng để filter phải có kiểu và định dạng nhất quán. Ví dụ, không nên có lúc lưu `page_number` là số nguyên, lúc khác là chuỗi `"8"`; không nên lưu thời điểm khi thì ISO-8601, khi thì chuỗi ngày tùy ý. Trường tenant và quyền cần được tạo từ nguồn tin cậy phía máy chủ.

Tránh đưa các giá trị không ổn định vào metadata, như đường dẫn file tạm, tên host của máy xử lý hoặc thời điểm chạy ngẫu nhiên nếu chúng không phục vụ truy vấn. Các trường phục vụ quan sát có thể lưu trong hệ thống log riêng thay vì đẩy tất cả vào vector store.

## 3. Reader: tạo Document nguồn nhất quán

Reader chuyển định dạng bên ngoài thành văn bản và metadata. Dù sử dụng Tika, PDF reader, HTML reader hay reader cho spreadsheet, kết quả cần được ánh xạ về cùng một hợp đồng.

Một ví dụ mô hình nội bộ trước khi chuyển sang Spring AI:

```java
public record SourceDocument(
    String documentId,
    String version,
    String text,
    String sourceUri,
    String sourceType,
    Map<String, Object> metadata
) {}
```

Adapter reader chịu trách nhiệm:

1. Nhận nguồn đã được xác minh và kiểm tra định dạng.
2. Trích xuất văn bản theo khả năng của reader.
3. Chuẩn hóa encoding, xuống dòng và khoảng trắng nhưng giữ cấu trúc quan trọng.
4. Gắn `documentId`, phiên bản, nguồn và vị trí nếu có.
5. Báo trạng thái nếu nội dung rỗng, bị cắt hoặc trích xuất một phần.
6. Trả kết quả theo schema nội bộ.

Khi chuyển `SourceDocument` thành Spring AI `Document`, adapter tạo ID và map metadata theo quy ước đã thống nhất. API khởi tạo cụ thể cần đối chiếu với phiên bản Spring AI của dự án; ví dụ dưới đây minh họa ý tưởng ánh xạ:

```java
Map<String, Object> metadata = new HashMap<>(source.metadata());
metadata.put("schema_version", "1");
metadata.put("document_id", source.documentId());
metadata.put("document_version", source.version());
metadata.put("source_uri", source.sourceUri());
metadata.put("source_type", source.sourceType());

Document document = new Document(
    source.documentId() + ":source",
    source.text(),
    metadata
);
```

Đoạn mã thể hiện hợp đồng ID, text và metadata. Constructor hoặc builder của `Document` có thể khác giữa các phiên bản; cần dùng API đúng theo dependency thực tế. Metadata phải được sao chép trước khi bổ sung để tránh vô tình sửa map dùng chung của reader.

Reader không tự quyết định quyền truy cập. `tenant_id` và `access_groups` cần được lấy từ hệ thống quản lý tài liệu hoặc use case đã xác thực. Nếu reader đọc nội dung có dòng chữ “tenant: finance”, không được dùng dòng đó làm metadata phân quyền.

## 4. Transformer: biến đổi nội dung mà không làm mất lineage

Transformer nhận danh sách `Document` và trả về danh sách document đã được biến đổi. Trong Spring AI, `DocumentTransformer` và các transformer như `TokenTextSplitter` hỗ trợ mô hình ETL này. Tùy phiên bản, cách gọi có thể thông qua `apply`, `transform` hoặc API tương ứng; hãy kiểm tra contract của phiên bản dự án đang dùng.

Một pipeline khái niệm:

```java
List<Document> sourceDocuments = reader.get();
List<Document> normalizedDocuments = normalizer.apply(sourceDocuments);
List<Document> chunks = textSplitter.apply(normalizedDocuments);
vectorStore.add(chunks);
```

Ví dụ trên mô tả thứ tự reader → chuẩn hóa → chunking → lưu trữ. Trong ứng dụng thật, cần kiểm tra kiểu trả về và API cụ thể của từng transformer theo phiên bản Spring AI.

### 4.1. Quy tắc bảo toàn metadata

Mỗi transformer cần xác định rõ trường nào được giữ, trường nào được cập nhật và trường nào cần loại bỏ. Một quy tắc an toàn thường là:

- Giữ nguyên `document_id`, `document_version`, `tenant_id`, `access_groups`, `source_uri` và `source_type`.
- Tạo `chunk_id` mới cho từng chunk.
- Ghi `chunk_index` theo thứ tự trong tài liệu.
- Giữ hoặc tính lại vị trí nguồn như trang, section, offset hoặc phạm vi dòng.
- Ghi `parent_document_id` hoặc ID document đầu vào để truy ngược lineage.
- Cập nhật `content_hash` theo nội dung chunk nếu trường này dùng để phát hiện thay đổi.

Không nên giữ metadata của vị trí nguồn nếu transformer đã ghép nội dung từ nhiều nguồn mà không còn xác định được vị trí chính xác. Trong trường hợp đó, cần lưu danh sách nguồn hoặc tách chunk để không tạo citation sai.

### 4.2. Metadata phải đi cùng nội dung tương ứng

Một lỗi phổ biến là tạo chunk từ nội dung nhưng sao chép metadata từ document đầu tiên cho tất cả chunk. Nếu reader trả về nhiều trang hoặc nhiều tài liệu, lỗi này khiến toàn bộ chunk có thể bị gắn nhầm `page_number`, `document_id` hoặc tenant.

Transformer cần biết nguồn của từng phần nội dung. Nếu một chunk được tạo từ một document đầu vào, kế thừa metadata nguồn đó. Nếu chunk được ghép từ nhiều document, biểu diễn lineage nhiều nguồn một cách tường minh hoặc không ghép các phần khác nguồn với nhau.

### 4.3. Không làm thay đổi metadata dùng cho bảo mật

Các trường `tenant_id`, `access_groups` và `classification` là dữ liệu bảo mật. Transformer chỉ được bảo toàn hoặc chuyển đổi chúng theo quy tắc đã được xác định. Không cho phép một transformer suy diễn quyền từ text, prompt hoặc metadata không đáng tin cậy. Nếu dữ liệu quyền thiếu hoặc sai định dạng, cần dừng lập chỉ mục hoặc chuyển sang trạng thái cần xử lý.

### 4.4. Ví dụ transformer gắn thông tin chunk

Ví dụ sau minh họa cách tạo metadata chunk sau khi một splitter đã tạo các đoạn văn. Phần chia token được giả định do transformer chuyên dụng thực hiện:

```java
List<Document> addChunkMetadata(
        Document source,
        List<String> chunkTexts) {

    List<Document> chunks = new ArrayList<>();
    Map<String, Object> sourceMetadata = source.getMetadata();
    String documentId = (String) sourceMetadata.get("document_id");
    String version = (String) sourceMetadata.get("document_version");

    for (int index = 0; index < chunkTexts.size(); index++) {
        Map<String, Object> metadata = new HashMap<>(sourceMetadata);
        String chunkId = documentId + ":" + version + ":" + index;

        metadata.put("parent_document_id", documentId);
        metadata.put("chunk_id", chunkId);
        metadata.put("chunk_index", index);

        chunks.add(new Document(chunkId, chunkTexts.get(index), metadata));
    }

    return chunks;
}
```

Đây là mã minh họa, không phải cách thay thế một splitter theo token trong mọi tình huống. Khi dùng thật, cần xác định vị trí chunk trong nội dung gốc, xử lý ID ổn định và bảo đảm metadata nguồn phù hợp với phần text. Nếu API `Document` của phiên bản đang dùng khác constructor trên, chỉ thay phần ánh xạ tại adapter.

## 5. Vector store: lưu và trả lại cùng hợp đồng

Vector store nhận các document chunk, tạo hoặc nhận embedding rồi lưu nội dung cùng metadata theo khả năng của backend. Trong Spring AI, `VectorStore` cung cấp abstraction chung cho thao tác thêm và tìm kiếm document.

Ví dụ lưu chunk:

```java
vectorStore.add(chunks);
```

Khi ghi dữ liệu, cần bảo đảm:

- ID chunk là duy nhất trong collection/index.
- Metadata được lưu đủ để lọc quyền và dựng citation.
- Schema metadata phù hợp với kiểu filter mà vector database hỗ trợ.
- Embedding được tạo bằng model tương thích với collection hiện tại.
- Cập nhật và xóa có thể xác định đúng chunk theo `document_id` và `document_version`.

Không nên chỉ dựa vào text để xác định tài liệu cần xóa. Hai tài liệu có thể chứa cùng một đoạn văn nhưng thuộc tenant, phiên bản hoặc quyền truy cập khác nhau. Định danh và metadata nguồn giúp phân biệt chúng.

### 5.1. Phiên bản schema và migration

Khi schema metadata thay đổi, ví dụ đổi `source` thành `source_uri` hoặc bổ sung `tenant_id`, các document cũ trong vector store có thể chưa có trường mới. Cần có chiến lược migration:

1. Ghi nhận phiên bản schema hiện tại bằng `schema_version`.
2. Xác định các trường cần bổ sung, đổi tên hoặc chuyển kiểu.
3. Cập nhật dữ liệu cũ hoặc nạp lại từ tài liệu nguồn.
4. Kiểm tra filter, retrieval và citation với dữ liệu sau migration.
5. Chỉ chuyển pipeline sang schema mới khi các truy vấn cần thiết hoạt động đúng.

Với thay đổi embedding model hoặc kích thước vector, migration thường cần index hoặc collection mới và quá trình embedding lại. Không trộn vector từ những mô hình không tương thích trong cùng không gian tìm kiếm.

## 6. Retriever: trả kết quả có thể truy vết

Khi người dùng đặt câu hỏi, retriever tạo truy vấn và tìm các chunk liên quan trong vector store. Kết quả thường là các `Document` chứa text và metadata đã lưu. Pipeline cần chuyển kết quả đó thành cấu trúc dễ dùng cho context assembly và citation.

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(5)
    .build();

List<Document> retrievedDocuments = vectorStore.similaritySearch(request);
```

Đây là ví dụ truy vấn cơ bản. Trong ứng dụng có phân quyền, cần thêm filter theo tenant và access group vào `SearchRequest` bằng cú pháp được hỗ trợ bởi phiên bản Spring AI và vector store. Filter phải được áp dụng trong truy vấn trước khi nội dung được đưa vào context.

### 6.1. Chuẩn hóa kết quả retrieval

Retriever nên trả kết quả có đủ thông tin để các bước sau hiểu được đoạn văn và nguồn của nó. Có thể ánh xạ sang một kiểu nội bộ:

```java
public record RetrievedPassage(
    String chunkId,
    String documentId,
    String documentVersion,
    String text,
    String sourceUri,
    String location,
    Map<String, Object> metadata
) {}
```

Khi ánh xạ, cần kiểm tra các metadata bắt buộc. Nếu chunk thiếu `document_id` hoặc `source_uri`, ứng dụng có thể vẫn dùng nó cho một số tác vụ nội bộ, nhưng không nên tạo citation giả. Nếu metadata phiên bản hoặc quyền không hợp lệ, cần loại kết quả hoặc xử lý theo chính sách bảo mật.

Điểm similarity hoặc score có thể được backend hoặc API truy xuất cung cấp theo cách riêng. Không nên giả định mọi `Document` đều có một trường score giống nhau. Nếu pipeline cần score để rerank hoặc debug, adapter nên trả score trong một trường tùy chọn của kiểu kết quả nội bộ và ghi rõ nguồn score.

### 6.2. Dựng citation từ metadata

Citation cần được tạo từ metadata đã lưu và đã xác minh, không để mô hình tự tạo URL hoặc số trang. Ví dụ:

```text
Chunk: policy-hr-042:v7:chunk-0003
Tài liệu: Chính sách nhân sự
Phiên bản: 7
Vị trí: Trang 8, mục 3.2
Nguồn: https://knowledge.example/policies/hr-042
```

Mô hình có thể nhận mã nguồn như `[S1]` và sử dụng mã đó trong câu trả lời. Sau khi nhận phản hồi, ứng dụng ánh xạ `[S1]` sang `RetrievedPassage` tương ứng và dựng liên kết từ metadata. Nếu mô hình tạo mã không tồn tại, citation checker phải phát hiện và đánh dấu kết quả cần kiểm tra.

### 6.3. Không để metadata rò rỉ vào câu trả lời

Metadata có thể chứa thông tin nội bộ như tenant ID, access group, tên kho lưu trữ hoặc đường dẫn file. Chỉ đưa vào prompt các trường cần thiết để mô hình hiểu nguồn, ví dụ mã nguồn, tiêu đề và đoạn nội dung. Các thông tin phân quyền và định danh nội bộ nên được giữ ở phía ứng dụng để lọc và dựng citation.

## 7. Quy ước schema qua từng giai đoạn

Bảng sau cho thấy cách một số trường có thể thay đổi hoặc được bảo toàn trong vòng đời document:

| Trường | Reader | Transformer | Vector store / Retriever |
|---|---|---|---|
| `document_id` | Tạo hoặc nhận từ hệ quản lý tài liệu | Giữ nguyên | Lưu và trả lại |
| `document_version` | Nhận từ nguồn tin cậy | Giữ nguyên | Lưu và dùng khi lọc phiên bản |
| `chunk_id` | Có thể chưa có | Tạo cho từng chunk | Dùng làm ID bản ghi và trả lại |
| `chunk_index` | Chưa có | Tạo theo thứ tự chunk | Lưu và trả lại |
| `source_uri` | Gắn từ nguồn đã xác minh | Giữ nguyên | Lưu để dựng citation |
| `page_number` hoặc `location` | Trích xuất nếu có | Giữ hoặc tính theo nội dung chunk | Lưu và trả lại |
| `tenant_id` | Bổ sung từ hệ thống quản lý | Bảo toàn | Dùng cho filter quyền |
| `access_groups` | Bổ sung từ hệ thống quản lý | Bảo toàn | Dùng cho filter quyền |
| `content_hash` | Tính cho nguồn nếu cần | Tính lại cho chunk khi cần | Hỗ trợ phát hiện trùng hoặc thay đổi |
| `schema_version` | Gắn theo hợp đồng hiện hành | Bảo toàn | Dùng để kiểm tra tương thích |

Quy ước này giúp phát hiện sớm trường nào bị mất hoặc bị đổi kiểu. Khi thêm transformer mới, hãy cập nhật hợp đồng và test để chứng minh metadata cần thiết vẫn còn sau bước biến đổi.

## 8. Các lỗi thường gặp khi chuẩn hóa Document

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Citation không tìm thấy tài liệu | Chunk thiếu `document_id` hoặc `source_uri` | Đọc metadata sau từng transformer và sau retrieval |
| Tất cả chunk trỏ cùng một trang | Transformer sao chép `page_number` từ document đầu vào | Kiểm tra cách reader chia trang và cách tạo chunk |
| Ghi đè chunk của tài liệu khác | ID chunk chỉ dựa trên `chunk_index` | Kiểm tra uniqueness theo tài liệu và phiên bản |
| Tài liệu cũ xuất hiện trong câu trả lời | Phiên bản cũ chưa bị loại hoặc filter version sai | Kiểm tra metadata phiên bản và quy trình reindex |
| Kết quả truy xuất sai tenant | Metadata quyền thiếu, sai kiểu hoặc filter không được áp dụng | Kiểm tra metadata đã lưu và truy vấn filter thực tế |
| Retrieval khó tìm nội dung bảng | Reader làm mất header và quan hệ cột/dòng | Kiểm tra text trước và sau chuẩn hóa |
| Vector store từ chối metadata | Kiểu dữ liệu không được backend hỗ trợ | Kiểm tra schema filter và ánh xạ tại adapter |
| Không thể so sánh kết quả giữa các lần nạp | Thiếu `ingestion_id`, parser version hoặc content hash | Kiểm tra trace và metadata vận hành |

Khi điều tra, hãy lưu một mẫu document ở từng ranh giới: kết quả reader, sau mỗi transformer, dữ liệu thực tế đã ghi vào vector store và kết quả retriever. So sánh `id`, `text` và metadata để tìm bước đầu tiên làm sai hợp đồng. Cần che nội dung nhạy cảm khi lưu mẫu hoặc chia sẻ log.

## 9. Kiểm thử hợp đồng Document

Nên xây dựng một bộ kiểm thử dùng chung cho reader, transformer và retriever. Bộ kiểm thử xác nhận các bất biến của schema, thay vì chỉ kiểm tra từng implementation riêng lẻ.

Các kiểm tra cơ bản:

- `id` không rỗng và duy nhất trong tập dữ liệu cần lập chỉ mục.
- `text` không null; document dùng để embedding có nội dung đủ điều kiện.
- `schema_version` đúng phiên bản hợp đồng.
- `document_id`, `document_version` và `source_uri` có mặt nếu loại nguồn yêu cầu citation.
- `tenant_id` và metadata quyền có kiểu đúng, lấy từ nguồn tin cậy.
- Mỗi chunk có `chunk_id`, `chunk_index` và liên kết về document nguồn.
- Vị trí trang, section, sheet hoặc dòng phản ánh đúng phần text.
- Metadata bắt buộc vẫn tồn tại sau transformer và sau vòng ghi/đọc vector store.

Ví dụ kiểm tra bất biến trên một danh sách chunk:

```java
void assertChunkContract(List<Document> chunks) {
    Set<String> ids = new HashSet<>();

    for (Document chunk : chunks) {
        if (chunk.getId() == null || chunk.getId().isBlank()) {
            throw new IllegalStateException("Thiếu Document ID");
        }
        if (!ids.add(chunk.getId())) {
            throw new IllegalStateException("Document ID bị trùng");
        }
        if (chunk.getText() == null || chunk.getText().isBlank()) {
            throw new IllegalStateException("Chunk không có nội dung");
        }
        if (!chunk.getMetadata().containsKey("document_id")) {
            throw new IllegalStateException("Chunk thiếu document_id");
        }
    }
}
```

Đoạn mã minh họa cách kiểm tra; tên phương thức getter có thể khác theo phiên bản Spring AI. Trong test thực tế, nên dùng assertion của framework kiểm thử và kiểm tra thêm kiểu metadata, lineage, vị trí và quyền truy cập.

### 9.1. Contract test cho transformer

Cho một document nguồn có metadata cố định, chạy transformer và xác nhận:

1. Nội dung đầu ra là các phần hợp lệ của nội dung đầu vào.
2. Mọi chunk giữ đúng `document_id`, phiên bản và tenant.
3. Mỗi chunk có ID riêng và index đúng.
4. Vị trí nguồn không bị gán sai.
5. Transformer không tự thêm quyền hoặc metadata không có nguồn tin cậy.

### 9.2. Integration test cho vector store

Ghi một nhóm chunk mẫu vào vector store kiểm thử, truy vấn một câu hỏi đã biết và xác nhận kết quả giữ được ID cùng metadata cần thiết. Kiểm tra thêm filter tenant: truy vấn của tenant A không được trả về chunk thuộc tenant B. Test này xác minh cả schema metadata lẫn cách adapter chuyển filter sang backend.

## 10. Vận hành và thay đổi schema an toàn

Hợp đồng `Document` là một phần của dữ liệu đã lưu, vì vậy thay đổi schema cần được quản lý như thay đổi dữ liệu. Mỗi lần nạp nên ghi `ingestion_id`, phiên bản reader/parser, phiên bản transformer và `schema_version`. Các thông tin này giúp xác định chunk nào được tạo từ cấu hình nào.

Khi thay đổi tên trường, kiểu metadata hoặc quy tắc ID:

1. Xác định reader, transformer, vector store và retriever nào dùng trường đó.
2. Thiết kế cách đọc dữ liệu cũ trong giai đoạn chuyển tiếp hoặc lập kế hoạch reindex.
3. Chạy contract test trên dữ liệu mẫu và integration test trên vector store.
4. Kiểm tra filter quyền, citation và xóa theo phiên bản.
5. Theo dõi lỗi truy xuất sau khi chuyển schema.

Không nên thay đổi metadata quyền theo cách khiến một chunk cũ tạm thời không có filter bảo vệ. Nếu cần reindex, hãy duy trì collection cũ với chính sách truy cập đúng cho đến khi collection mới được xác minh và sẵn sàng chuyển đổi.

Các chỉ số nên quan sát gồm tỷ lệ document thiếu metadata bắt buộc, số chunk trùng ID, tỷ lệ lỗi ghi vector store, tỷ lệ retrieval không ánh xạ được về nguồn, số citation không hợp lệ và số chunk bị loại vì sai quyền hoặc phiên bản. Chỉ ghi ID và metadata vận hành cần thiết; tránh log toàn bộ nội dung tài liệu.

## 11. Bài tập thực hành

Giả sử hệ thống tiếp nhận một tài liệu PDF chính sách có 12 trang. Reader tạo một document cho mỗi trang; transformer chia mỗi trang thành nhiều chunk; vector store lưu chunk để retriever tìm kiếm.

Hãy thiết kế schema và kiểm tra các yêu cầu sau:

1. Chọn các trường cần có để nhận diện tài liệu gốc, phiên bản, trang và chunk.
2. Đặt quy tắc tạo ID chunk để hai tài liệu khác nhau không thể ghi đè lẫn nhau.
3. Xác định metadata nào phải được giữ khi chunking và metadata nào cần tính lại.
4. Mô tả cách tenant và access group đi từ hệ thống quản lý tài liệu đến filter retrieval.
5. Thiết kế kết quả `RetrievedPassage` đủ thông tin để tạo citation đến trang và phiên bản.
6. Viết contract test phát hiện trường hợp transformer làm mất `document_id` hoặc gán sai `page_number`.

Sau đó thay PDF reader bằng một reader HTML. Các trường nào vẫn giữ nguyên? Các trường nào đổi ý nghĩa? Một hợp đồng tốt cho phép reader khác định dạng cùng tạo dữ liệu đầu ra có ý nghĩa nhất quán, trong khi metadata vị trí vẫn phản ánh đặc điểm riêng của nguồn.

## Kết luận

Chuẩn hóa `Document` giữa reader, transformer và retriever đòi hỏi thống nhất định danh, nội dung và schema metadata. Reader tạo document nguồn có provenance; transformer tạo chunk mới nhưng phải bảo toàn lineage, phiên bản và quyền; vector store lưu cùng hợp đồng; retriever trả kết quả đủ thông tin để dựng context và citation. Khi schema có phiên bản, kiểu dữ liệu rõ ràng và được kiểm tra bằng contract test, ứng dụng Spring AI dễ thay reader, transformer hoặc vector database mà vẫn giữ khả năng truy vết và bảo vệ dữ liệu.
