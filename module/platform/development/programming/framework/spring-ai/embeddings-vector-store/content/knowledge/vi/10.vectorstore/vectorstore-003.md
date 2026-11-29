# Thêm Document bằng add và tích hợp vai trò DocumentWriter

Trong Spring AI, `VectorStore` là abstraction lưu các `Document` cùng vector embedding để phục vụ tìm kiếm tương đồng. Khi ingestion đã đọc và chuẩn bị xong dữ liệu, ứng dụng thường gọi `VectorStore.add(List<Document>)` để thêm document vào kho vector. Trong pipeline ETL, thao tác ghi này có thể được đặt sau `DocumentReader` và `DocumentTransformer` thông qua vai trò `DocumentWriter`.

Hiểu rõ hai cách nhìn này giúp tổ chức ingestion linh hoạt: `add()` thể hiện rõ thao tác chuyên biệt của vector store, còn `DocumentWriter` mô tả vai trò của một thành phần nhận danh sách document và ghi chúng xuống đích lưu trữ. Khi tích hợp, cần giữ đúng ID, nội dung và metadata; kiểm soát batch; hiểu cách `EmbeddingModel` được gọi; và xác minh hành vi cập nhật của backend.

## 1. VectorStore.add trong pipeline Spring AI

`VectorStore` cung cấp giao diện thống nhất để lưu và truy xuất document bằng vector. Trong bước ingestion, phương thức `add(List<Document>)` nhận danh sách document đã chuẩn bị. Adapter vector store thường phối hợp với `EmbeddingModel` được cấu hình để tạo vector từ nội dung, sau đó lưu vector cùng document và metadata theo khả năng của backend.

```mermaid
flowchart LR
    A[Nguồn dữ liệu] --> B[DocumentReader]
    B --> C[List Document]
    C --> D[DocumentTransformer]
    D --> E[Document đã chuẩn hóa / chunk]
    E --> F[DocumentWriter]
    F --> G[VectorStore.add]
    G --> H[EmbeddingModel]
    H --> I[Vector database]
    I --> J[Similarity Search]
```

Vai trò các thành phần:

| Thành phần | Trách nhiệm |
|---|---|
| `DocumentReader` | Đọc nguồn và tạo danh sách `Document` |
| `DocumentTransformer` | Làm sạch, bổ sung metadata, lọc hoặc chia chunk |
| `DocumentWriter` | Nhận danh sách document và chuyển đến đích ghi |
| `VectorStore` | Lưu document cùng vector và cung cấp API tìm kiếm/xóa |
| `EmbeddingModel` | Tạo vector embedding từ nội dung được vector store gửi đến |

`DocumentWriter` là vai trò ở tầng ETL; `VectorStore` là abstraction chuyên biệt cho lưu trữ và truy xuất vector. Một vector store có thể đảm nhiệm vai trò writer trong pipeline. Nếu chỉ cần ghi trực tiếp, gọi `add()` là cách rõ ràng và đơn giản.

## 2. Chuẩn bị Document trước khi gọi add

Một `Document` thường mang ID, nội dung và metadata. Chất lượng dữ liệu đưa vào `VectorStore` quyết định khả năng truy vết, cập nhật và lọc kết quả sau này.

Ví dụ tạo document:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

List<Document> documents = List.of(
        Document.builder()
                .id("runbook-payment-v3:chunk-000")
                .text("Trước khi mở traffic, cần xác nhận health check của payment-api thành công.")
                .metadata("source", "payment-runbook.md")
                .metadata("documentId", "runbook-payment-v3")
                .metadata("chunkIndex", 0)
                .metadata("version", "3.0")
                .metadata("service", "payment-api")
                .build(),
        Document.builder()
                .id("runbook-payment-v3:chunk-001")
                .text("Nếu health check thất bại, dừng rollout và chuyển sự cố cho nhóm vận hành.")
                .metadata("source", "payment-runbook.md")
                .metadata("documentId", "runbook-payment-v3")
                .metadata("chunkIndex", 1)
                .metadata("version", "3.0")
                .metadata("service", "payment-api")
                .build()
);
```

Các ID và metadata là quy ước của ứng dụng. Trước khi ghi, nên xác nhận:

- ID duy nhất theo phạm vi backend và ổn định khi cần retry/re-index.
- Nội dung không null hoặc rỗng ngoài chủ đích.
- Metadata có kiểu dữ liệu được adapter hỗ trợ.
- Chunk đã nằm trong giới hạn token của embedding model.
- Có `source`, `documentId`, `version` hoặc trường tương đương để truy vết.
- Các trường phân quyền hoặc tenant được lấy từ nguồn tin cậy.

Không nên nhét toàn bộ object phức tạp vào metadata. Các vector store thường giới hạn kiểu dữ liệu hoặc cấu trúc metadata có thể lưu và filter. Dữ liệu nghiệp vụ phức tạp có thể giữ trong hệ thống nguồn, còn metadata chỉ chứa những khóa cần cho lọc và truy vết.

## 3. Thêm document trực tiếp bằng VectorStore.add

Sau khi tạo `VectorStore` bean và cấu hình embedding model tương thích, có thể gọi `add()`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIndexService {

    private final VectorStore vectorStore;

    public KnowledgeIndexService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void index(List<Document> documents) {
        if (documents == null || documents.isEmpty()) {
            return;
        }

        vectorStore.add(documents);
    }
}
```

Khi gọi `add`, ứng dụng gửi danh sách document cho adapter. Adapter chịu trách nhiệm phối hợp với embedding model và backend lưu trữ. Ứng dụng không cần tự tạo vector trước nếu vector store đã được cấu hình để thực hiện bước đó.

### 3.1. EmbeddingModel được kết nối với VectorStore như thế nào?

Trong cấu hình Spring AI, `VectorStore` thường được tạo với một `EmbeddingModel` tương thích. Tùy backend, việc cấu hình có thể được thực hiện qua Spring Boot auto-configuration hoặc builder riêng của adapter.

Luồng khái niệm:

1. Ứng dụng gọi `vectorStore.add(documents)`.
2. Adapter lấy nội dung document theo cách triển khai của nó.
3. Adapter gọi `EmbeddingModel` để tạo vector cho các nội dung cần lưu.
4. Adapter lưu ID, nội dung, metadata và vector vào backend.
5. Sau khi thao tác ghi hoàn tất theo hợp đồng của adapter, phương thức trả về.

Không nên giả định mọi adapter đều gọi embedding provider theo cùng số lượng request hoặc cùng kích thước batch. Một số implementation có thể chia nhỏ request hoặc xử lý theo cơ chế riêng. Hãy kiểm tra giới hạn của embedding provider, vector database và phiên bản adapter đang triển khai.

### 3.2. Không tạo embedding hai lần ngoài ý muốn

Nếu ứng dụng đã gọi `EmbeddingModel` trực tiếp rồi lại truyền các `Document` chưa gắn vector qua `VectorStore.add()`, adapter có thể gọi model lần nữa. Điều này làm tăng chi phí và độ trễ.

Với luồng thông thường, nên để `VectorStore` quản lý việc tạo embedding. Chỉ gọi `EmbeddingModel` riêng khi có nhu cầu rõ ràng như kiểm tra vector, dùng backend custom hỗ trợ vector có sẵn hoặc cần kiểm soát một pipeline embedding tách biệt. Khả năng ghi vector đã tính sẵn phụ thuộc API backend; `VectorStore.add(List<Document>)` không mặc định nhận một mảng vector do ứng dụng tự tạo.

## 4. DocumentWriter là gì?

Trong Spring AI ETL, `DocumentWriter` đại diện cho thành phần nhận danh sách `Document` để ghi vào đích lưu trữ. Nó giúp tách pipeline đọc/biến đổi khỏi chi tiết của nơi lưu cuối cùng.

Pipeline thường có dạng:

```text
DocumentReader
    -> DocumentTransformer
    -> DocumentWriter
```

Ví dụ:

- Reader có thể đọc file, PDF, HTML hoặc dữ liệu từ cơ sở dữ liệu.
- Transformer có thể làm sạch text, thêm metadata hoặc chia chunk.
- Writer có thể ghi vào vector store, kho tài liệu hoặc một hệ thống đích khác.

Nhờ abstraction này, ứng dụng có thể thay đổi nguồn đọc hoặc đích ghi mà không phải viết lại toàn bộ luồng điều phối. `DocumentWriter` không tự thực hiện chunking hay tạo embedding; đó là trách nhiệm của transformer hoặc writer/adapter cụ thể.

### 4.1. Dùng VectorStore như một DocumentWriter

Trong các phiên bản Spring AI mà `VectorStore` triển khai hợp đồng `DocumentWriter`, có thể truyền vector store trực tiếp vào bước ghi. Nếu muốn tách phụ thuộc hoặc phiên bản adapter chỉ cung cấp API `add`, có thể tạo adapter bằng method reference:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.DocumentWriter;
import org.springframework.ai.vectorstore.VectorStore;

DocumentWriter writer = documents -> vectorStore.add(documents);

List<Document> preparedDocuments = transformer.apply(sourceDocuments);
writer.accept(preparedDocuments);
```

Đoạn mã minh họa `DocumentWriter` như một sink nhận danh sách. Kiểm tra package và hợp đồng chính xác của `DocumentWriter` trong release Spring AI đang dùng; API có thể thay đổi giữa các phiên bản. Khi `VectorStore` đã tương thích trực tiếp với `DocumentWriter`, không cần tạo adapter trung gian.

### 4.2. Tạo writer riêng khi cần quy tắc ghi

Một writer riêng hữu ích khi ứng dụng cần kiểm tra dữ liệu, ghi metrics, chia batch hoặc áp dụng quy tắc trước khi gọi vector store:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.DocumentWriter;
import org.springframework.ai.vectorstore.VectorStore;

public final class ValidatingVectorStoreWriter implements DocumentWriter {

    private final VectorStore vectorStore;

    public ValidatingVectorStoreWriter(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Override
    public void accept(List<Document> documents) {
        if (documents == null || documents.isEmpty()) {
            return;
        }

        for (Document document : documents) {
            if (document.getId() == null || document.getId().isBlank()) {
                throw new IllegalArgumentException("Document ID is required");
            }
            if (document.getText() == null || document.getText().isBlank()) {
                throw new IllegalArgumentException("Document text is required");
            }
        }

        vectorStore.add(documents);
    }
}
```

Writer này minh họa một lớp kiểm tra đơn giản. Với document media, cần kiểm tra loại nội dung phù hợp thay vì bắt buộc `getText()` phải có giá trị. Trong production, validation nên kiểm tra cả metadata, giới hạn token, nguồn và quyền truy cập.

## 5. Kết hợp Reader, Transformer và Writer

Ví dụ pipeline cơ bản:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.DocumentReader;
import org.springframework.ai.document.DocumentWriter;
import org.springframework.ai.transformer.DocumentTransformer;

public class DocumentIngestionPipeline {

    private final DocumentReader reader;
    private final DocumentTransformer transformer;
    private final DocumentWriter writer;

    public DocumentIngestionPipeline(
            DocumentReader reader,
            DocumentTransformer transformer,
            DocumentWriter writer) {
        this.reader = reader;
        this.transformer = transformer;
        this.writer = writer;
    }

    public void run() {
        List<Document> sourceDocuments = reader.get();
        List<Document> preparedDocuments = transformer.apply(sourceDocuments);
        writer.accept(preparedDocuments);
    }
}
```

Đây là ví dụ orchestration tối giản theo các abstraction ETL. Reader, transformer và writer được inject để có thể thay implementation. Với nguồn lớn, không nên mặc định `reader.get()` phù hợp vì nó có thể trả về toàn bộ danh sách trong bộ nhớ. Khi đó, ứng dụng cần reader theo trang hoặc nguồn batch riêng và gọi transformer/writer cho từng đợt có giới hạn.

### 5.1. Batch trước khi gọi VectorStore.add

Với nguồn đã được chia thành các batch, có thể ghi từng batch:

```java
for (List<Document> batch : documentBatches) {
    List<Document> prepared = transformer.apply(batch);
    writer.accept(prepared);
}
```

`documentBatches` là nguồn batch do ứng dụng cung cấp. Cách này giới hạn số document mỗi lần ghi, nhưng để giới hạn bộ nhớ thực sự, nguồn cũng phải đọc theo trang/luồng; không nên tạo trước một danh sách chứa toàn bộ batch của cả nguồn.

Batch size nên xét số document, tổng token và dung lượng byte. Nếu transformer làm một document thành nhiều chunk, cần giới hạn cả kích thước đầu ra để không tạo một batch quá lớn sau bước biến đổi.

## 6. ID, metadata và hành vi khi thêm document trùng

ID document có vai trò quan trọng trong thao tác ghi và vòng đời dữ liệu. Khi ingestion chạy lại, ứng dụng cần biết một document có phải bản ghi mới, bản cập nhật hay bản ghi đã được ghi trước đó.

### 6.1. Dùng ID ổn định

Một ID chunk có thể được tạo từ ID tài liệu nguồn, revision và chỉ số chunk:

```text
policy-access:v3:chunk-000
policy-access:v3:chunk-001
policy-access:v3:chunk-002
```

Khi cùng một revision được ingest lại, ID ổn định giúp adapter/backend có cơ hội nhận diện cùng bản ghi. Khi nội dung đổi, revision hoặc content hash cần phản ánh thay đổi theo chính sách của ứng dụng.

### 6.2. Không mặc định add luôn là upsert

Tên phương thức `add()` không bảo đảm mọi vector store có cùng hành vi khi ID đã tồn tại. Backend có thể cập nhật, bỏ qua, báo lỗi hoặc có semantics khác tùy adapter và cấu hình.

Trước khi thiết kế retry hoặc re-index, cần kiểm tra:

- ID trùng có ghi đè nội dung và vector cũ không?
- Metadata có được cập nhật cùng nội dung không?
- Thao tác add một batch có tính nguyên tử không?
- Khi một document lỗi, các document trước đó trong batch đã được ghi chưa?
- Cách xóa document theo ID hoặc metadata filter là gì?

Nếu cần upsert, hãy dùng semantics được backend hỗ trợ và kiểm thử cụ thể. Đừng dựa vào giả định chung từ tên `add()`.

### 6.3. Metadata cần thiết

Ví dụ các metadata thường hữu ích khi ghi:

| Key | Ví dụ | Mục đích |
|---|---|---|
| `source` | `access-policy.md` | Nguồn gốc |
| `documentId` | `policy-access` | Tài liệu cha |
| `chunkIndex` | `2` | Thứ tự chunk |
| `version` | `3.0` | Phiên bản nội dung |
| `tenantId` | `tenant-17` | Phạm vi tenant |
| `status` | `ACTIVE` | Trạng thái hiệu lực |

Metadata phải phù hợp với khả năng lưu và filter của backend. Trường phân quyền cần được tạo từ thông tin xác thực ở server; không tin metadata hoặc filter do client tự khai báo.

## 7. Xóa và cập nhật document

`VectorStore` thường cung cấp API xóa theo danh sách ID và/hoặc filter expression tùy phiên bản, adapter. Khi cập nhật một tài liệu nguồn, ứng dụng cần xác định những chunk cũ thuộc tài liệu đó và xóa hoặc vô hiệu hóa theo chiến lược re-index.

Ví dụ xóa theo ID:

```java
vectorStore.delete(List.of(
        "policy-access:v2:chunk-000",
        "policy-access:v2:chunk-001"
));
```

Ví dụ trên minh họa xóa theo danh sách ID. Cú pháp filter delete và mức hỗ trợ phụ thuộc adapter. Với tài liệu nhiều chunk, lưu `documentId` hoặc `parentId` trong metadata để có thể tìm và quản lý toàn bộ chunk thuộc cùng nguồn.

Một quy trình cập nhật có thể gồm:

1. Đọc và tạo revision mới của tài liệu.
2. Tạo chunk có ID gắn với revision mới.
3. Ghi revision mới vào vector store.
4. Xác minh số chunk, metadata và khả năng truy xuất.
5. Chuyển trạng thái active sang revision mới.
6. Xóa revision cũ khi đã an toàn.

Nếu xóa revision cũ trước khi ghi revision mới thành công, hệ thống có thể tạm thời mất tài liệu. Với dữ liệu quan trọng, cân nhắc chiến lược blue-green hoặc trạng thái hiệu lực để tránh khoảng trống.

## 8. Xử lý lỗi khi ghi

Gọi `add()` có thể thất bại vì embedding provider, mạng, rate limit, lỗi schema, metadata không hợp lệ hoặc vector database không sẵn sàng. Cần phân biệt lỗi tạm thời và lỗi dữ liệu.

| Loại lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Lỗi tạm thời | Timeout, HTTP 429, lỗi kết nối | Retry có backoff và giới hạn số lần |
| Lỗi dữ liệu | Document rỗng, token vượt giới hạn | Sửa, chia nhỏ hoặc đưa vào DLQ |
| Lỗi cấu hình | Sai số chiều vector, sai schema | Dừng ingestion và sửa cấu hình |
| Lỗi phân quyền | Không có quyền ghi hoặc đọc nguồn | Dừng phạm vi liên quan và xử lý quyền |
| Lỗi backend | Database unavailable | Retry có kiểm soát hoặc dừng batch |

### 8.1. Retry và idempotency

Nếu client timeout sau khi backend đã ghi thành công, lần retry có thể gửi lại cùng batch. Để tránh tạo bản ghi trùng hoặc ghi đè sai:

- Dùng ID ổn định cho mỗi document/chunk.
- Xác minh hành vi ID trùng của backend.
- Dùng upsert hoặc idempotency key nếu backend hỗ trợ.
- Lưu checkpoint sau khi batch đã ghi thành công.
- Không tiến checkpoint khi writer báo lỗi.
- Có thể retry từng phần hoặc chia nhỏ batch để tìm document gây lỗi.

### 8.2. Không giả định batch ghi nguyên tử

`VectorStore.add(List<Document>)` nhận danh sách, nhưng API tổng quát không bảo đảm mọi backend ghi toàn bộ hoặc không ghi gì. Khi có lỗi, một phần dữ liệu có thể đã được lưu tùy adapter. Vì vậy, retry cần idempotent và tiến độ cần được ghi nhận theo semantics thực tế của backend.

Nếu cần kết quả theo từng document, hãy xây dựng writer/adapter có thể trả về trạng thái theo ID thay vì chỉ dùng phương thức `add()` không trả kết quả chi tiết.

## 9. Xác minh dữ liệu sau khi ghi

Sau khi thêm document, có thể kiểm tra bằng tìm kiếm tương đồng với một truy vấn đại diện:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;

SearchRequest request = SearchRequest.builder()
        .query("Quy trình xử lý khi health check thất bại")
        .topK(5)
        .build();

List<Document> results = vectorStore.similaritySearch(request);

for (Document result : results) {
    System.out.println("ID: " + result.getId());
    System.out.println("Metadata: " + result.getMetadata());
    System.out.println("Score: " + result.getScore());
    System.out.println(result.getText());
}
```

Tìm thấy document trong top K là một kiểm tra smoke hữu ích, nhưng không chứng minh toàn bộ batch đã được ghi chính xác. Cần đối soát số lượng, ID, metadata và lỗi của batch. Score là tín hiệu xếp hạng theo metric/adapter, không phải xác suất nội dung đúng.

Các kiểm tra nên có:

- Số document/chunk đầu vào so với số bản ghi được xác nhận ghi.
- ID không trùng ngoài chủ đích.
- Metadata nguồn, version và tenant còn nguyên.
- Vector có số chiều phù hợp với index.
- Truy vấn thử trả về đúng tài liệu và nguồn.
- Tài liệu cũ được cập nhật hoặc xóa theo chính sách.

## 10. Chọn cách ghi phù hợp

| Tình huống | Cách tiếp cận | Lý do |
|---|---|---|
| Một số ít document | Gọi `vectorStore.add(documents)` | Đơn giản, rõ ý định |
| Pipeline ETL chuẩn hóa | Dùng `DocumentWriter` ở bước sink | Tách nguồn đọc, biến đổi và đích ghi |
| Nguồn rất lớn | Đọc theo batch rồi gọi writer từng đợt | Giới hạn bộ nhớ và request size |
| Cần validation/metrics riêng | Bọc `VectorStore` bằng writer của ứng dụng | Thêm kiểm tra và quan sát trước/sau ghi |
| Cần cập nhật theo revision | ID ổn định và quy trình upsert/re-index | Kiểm soát bản ghi cũ/mới |
| Cần lỗi theo từng document | Writer/adapter trả kết quả chi tiết | Dễ retry và cách ly lỗi |

Không nên thêm một lớp `DocumentWriter` chỉ để đổi tên `vectorStore.add()` nếu không mang lại giá trị về điều phối, validation hoặc khả năng thay thế. Abstraction hữu ích khi nó làm rõ ranh giới trách nhiệm hoặc giúp pipeline dễ kiểm thử hơn.

## 11. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Gọi add với danh sách quá lớn | Tốn RAM, vượt giới hạn provider/backend | Chia batch theo document, token và byte |
| Document thiếu ID hoặc metadata nguồn | Khó cập nhật và truy vết | Tạo ID ổn định và metadata chuẩn |
| Nghĩ add luôn là upsert | Ghi trùng hoặc lỗi khi ID đã tồn tại | Kiểm tra semantics của adapter |
| Tạo embedding riêng rồi add lần nữa | Tăng chi phí và độ trễ | Để VectorStore quản lý embedding khi phù hợp |
| Gọi reader.get() cho nguồn rất lớn | Tải toàn bộ dữ liệu vào RAM | Dùng reader/phân trang/streaming phù hợp |
| Bỏ qua lỗi writer | Báo hoàn tất sai và mất dữ liệu | Dừng batch hoặc cách ly lỗi có ghi nhận |
| Retry không idempotent | Bản ghi trùng hoặc nội dung sai | ID ổn định và upsert theo backend |
| Metadata filter dùng từ client | Có nguy cơ truy cập sai tenant | Xây filter từ danh tính đã xác thực |
| Không xác minh sau khi ghi | Không phát hiện thiếu hoặc sai chunk | Đối soát ID, số lượng và retrieval smoke test |

## 12. Checklist triển khai

- [ ] `VectorStore` được cấu hình với embedding model tương thích.
- [ ] Document có ID, text và metadata hợp lệ.
- [ ] Kích thước document nằm trong giới hạn model/provider.
- [ ] Batch có giới hạn số document, token và byte.
- [ ] Nguồn lớn được đọc theo phân trang hoặc streaming.
- [ ] Vai trò `DocumentWriter` được dùng khi cần tách sink khỏi pipeline.
- [ ] Đã xác minh API `DocumentWriter` và `VectorStore` theo release Spring AI.
- [ ] Không tạo embedding hai lần ngoài ý muốn.
- [ ] Hành vi ID trùng/upsert của backend đã được kiểm tra.
- [ ] Retry có giới hạn và thao tác ghi có tính idempotent.
- [ ] Có cách xử lý batch lỗi và document lỗi riêng.
- [ ] Metadata nguồn, version, tenant và trạng thái được giữ đúng.
- [ ] Đã kiểm tra kết quả ghi bằng đối soát và truy vấn thử.
- [ ] Có quy trình cập nhật/xóa chunk cũ khi nguồn thay đổi.

## 13. Ghi nhớ

- `VectorStore.add(List<Document>)` là thao tác chuyên biệt để thêm document vào vector store.
- Adapter thường phối hợp với `EmbeddingModel` đã cấu hình để tạo vector và lưu dữ liệu.
- `DocumentWriter` mô tả vai trò sink nhận danh sách document trong ETL; `VectorStore` có thể đảm nhiệm vai trò này tùy API release.
- Dùng `DocumentWriter` để tách reader, transformer và writer; dùng `add()` trực tiếp khi cần thao tác rõ ràng.
- Giữ ID ổn định, metadata nguồn và version để quản lý retry, cập nhật và xóa.
- Chia batch để giới hạn bộ nhớ, token và request size; đọc nguồn lớn theo trang hoặc luồng.
- Không mặc định `add()` có semantics upsert, transaction hoặc atomic batch giống nhau trên mọi backend.
- Kiểm tra số lượng, ID, metadata và truy xuất sau khi ghi để xác nhận ingestion.

Kết hợp đúng `VectorStore.add()` và vai trò `DocumentWriter` giúp pipeline Spring AI có ranh giới ghi dữ liệu rõ ràng, dễ thay thế và kiểm soát. Khi đi cùng batch có giới hạn, ID ổn định và xác minh sau ghi, ứng dụng có thể ingest tài liệu đáng tin cậy hơn và quản lý vòng đời vector hiệu quả.
