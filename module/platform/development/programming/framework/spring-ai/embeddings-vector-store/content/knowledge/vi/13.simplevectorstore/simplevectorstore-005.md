# Đối chiếu mô hình embeddings khi nạp lại dữ liệu đã lưu

`SimpleVectorStore` cho phép lưu trạng thái vector store ra file JSON bằng `save(...)` và nạp lại vào bộ nhớ bằng `load(...)`. File này chứa nội dung document, metadata và vector embedding đã tạo trước đó. Khi khởi động lại ứng dụng, Spring AI không tự tạo lại các vector đó; nó khôi phục dữ liệu đã serialize.

Điểm cần kiểm soát là `SimpleVectorStore` vẫn được tạo cùng một `EmbeddingModel` tại runtime. Khi tìm kiếm bằng câu hỏi dạng text, store dùng chính model đang được gắn vào instance để tạo query embedding, rồi so sánh vector truy vấn với những vector đã nạp. Nếu file được tạo bằng model A nhưng ứng dụng khởi động với model B, hai phía có thể không còn cùng không gian embedding.

Với module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, việc nạp file JSON thành công chưa đủ để chứng minh dữ liệu có thể tìm kiếm đúng. Cần xác minh danh tính model, phiên bản, số chiều, kiểu tác vụ embedding và quy tắc tiền xử lý trước khi đưa store trở lại phục vụ truy vấn.

## 1. SimpleVectorStore lưu và nạp những gì?

`SimpleVectorStore` là implementation in-memory của `VectorStore`. Nó giữ các phần tử trong một `ConcurrentHashMap`, dùng ID của document làm khóa. Mỗi giá trị lưu nội dung, metadata và embedding vector. Similarity search được thực hiện bằng cosine similarity trên các vector đang có trong map.

Hai phương thức persistence chính:

- `save(File)` serialize nội dung hiện có của store thành file JSON.
- `load(File)` hoặc `load(Resource)` deserialize file JSON vào bộ nhớ.

Ví dụ vòng đời cơ bản:

```java
import java.io.File;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;

public class SimpleVectorStorePersistenceExample {

    public void createAndSave(
        EmbeddingModel embeddingModel,
        File snapshotFile
    ) {
        SimpleVectorStore vectorStore = SimpleVectorStore.builder(embeddingModel)
            .build();

        List<Document> documents = List.of(
            new Document(
                "Chính sách hoàn tiền áp dụng trong vòng 30 ngày.",
                Map.of("source_id", "refund-policy", "language", "vi")
            ),
            new Document(
                "Khách hàng cần cung cấp mã giao dịch khi yêu cầu hoàn tiền.",
                Map.of("source_id", "refund-policy", "language", "vi")
            )
        );

        vectorStore.add(documents);
        vectorStore.save(snapshotFile);
    }

    public SimpleVectorStore restore(
        EmbeddingModel embeddingModel,
        File snapshotFile
    ) {
        SimpleVectorStore vectorStore = SimpleVectorStore.builder(embeddingModel)
            .build();

        vectorStore.load(snapshotFile);
        return vectorStore;
    }
}
```

Trong ví dụ, `add(...)` gọi embedding model để tạo vector cho từng document. `save(...)` ghi những vector đã có ra JSON. Khi `restore(...)` chạy, `load(...)` chỉ khôi phục map dữ liệu đã lưu; nó không gọi `add(...)`, không đọc lại tài liệu nguồn và không tính embedding mới.

Ở implementation Spring AI 2.1.0, `load(File)` đọc JSON thành `HashMap<String, SimpleVectorStoreContent>` rồi gán vào trường `store`. Điều đó có nghĩa nội dung đã lưu được thay thế vào map của instance hiện tại, không được nối thêm như một lần ingest mới.

## 2. Vì sao phải dùng đúng EmbeddingModel khi restore?

Embedding model chuyển văn bản thành một vector trong một không gian biểu diễn cụ thể. Vector của tài liệu và vector của câu hỏi cần tương thích về không gian để phép đo tương đồng có ý nghĩa.

Khi gọi:

```java
List<Document> results = vectorStore.similaritySearch("Điều kiện hoàn tiền là gì?");
```

`SimpleVectorStore` thực hiện các bước chính:

1. Dùng `EmbeddingModel` được gắn khi tạo store để embed câu hỏi.
2. Lấy các vector document đã nạp trong map.
3. Tính cosine similarity giữa query vector và từng document vector.
4. Áp dụng filter metadata, threshold và `topK` theo request.

Vì vậy, file JSON có thể chứa vector được tạo bằng model A, trong khi query embedding lại được tạo bằng model B nếu ứng dụng thay cấu hình model giữa hai lần chạy. `load(...)` không tự phát hiện sự khác biệt này.

### 2.1. Khác số chiều: thường phát hiện được khi tìm kiếm

Giả sử file JSON chứa vector 1.536 chiều nhưng model đang gắn vào store tạo query vector 3.072 chiều. Khi `SimpleVectorStore` tính cosine similarity, implementation kiểm tra hai vector phải có cùng độ dài và ném `IllegalArgumentException` nếu không khớp.

Thông báo lỗi từ phép tính có thể là:

```text
IllegalArgumentException: Vectors lengths must be equal
```

Lỗi xuất hiện ở bước similarity search, không nhất thiết xuất hiện ngay khi gọi `load(...)`. Do đó, việc ứng dụng khởi động và nạp JSON thành công không chứng minh model hiện tại tương thích với các vector trong file.

### 2.2. Cùng số chiều nhưng khác embedding space: nguy hiểm hơn

Giả sử model A và model B đều trả vector 1.536 chiều. Phép tính cosine similarity vẫn có thể chạy vì độ dài hai vector bằng nhau. Tuy nhiên, nếu hai model tạo ra hai không gian embedding khác nhau, điểm số không còn phản ánh quan hệ ngữ nghĩa đúng giữa query và document.

Kết quả có thể trông hợp lệ: không có exception, vẫn có danh sách document, vẫn có similarity score. Nhưng thứ hạng có thể vô nghĩa và RAG có thể lấy nhầm tài liệu làm context. Đây là lỗi khó nhận biết hơn lỗi sai số chiều vì nó không nhất thiết làm ứng dụng dừng.

**Cùng số chiều không đồng nghĩa cùng embedding space.** Không dùng riêng `dimensions` để quyết định một file vector có thể được nạp bằng model khác hay không.

## 3. Load không kiểm tra danh tính model

`SimpleVectorStore.save(...)` serialize map nội bộ của store. `load(...)` deserialize map đó vào bộ nhớ. File JSON không tự cung cấp một hợp đồng đầy đủ để xác nhận model nào đã tạo các vector, phiên bản model nào được dùng hoặc cấu hình task nào đã áp dụng.

Trong khi đó, `SimpleVectorStore` giữ `EmbeddingModel` ở instance được tạo bởi builder. Khi restore, ứng dụng phải cung cấp model qua:

```java
SimpleVectorStore vectorStore = SimpleVectorStore.builder(embeddingModel)
    .build();

vectorStore.load(snapshotFile);
```

Lệnh trên không so sánh `embeddingModel` hiện tại với model đã tạo vector trong file. Spring AI cũng không tự re-embed nội dung khi phát hiện model khác. Việc xác nhận tương thích là trách nhiệm của ứng dụng.

Vì vậy, hãy lưu một manifest riêng bên cạnh file JSON. Manifest mô tả profile embedding đã được dùng để tạo snapshot. Trước khi gọi `load(...)`, ứng dụng đọc manifest, so sánh với cấu hình runtime và từ chối nạp nếu profile không tương thích.

## 4. Những thuộc tính cần lưu trong embedding manifest

Không nên chỉ ghi một tên chung như `openai` hoặc `embedding-v1`. Cần lưu đủ thuộc tính có thể làm thay đổi vector hoặc cách diễn giải vector.

| Thuộc tính | Ví dụ | Vì sao cần lưu |
|---|---|---|
| `provider` | `openai`, `ollama`, `bedrock` | Xác định nhà cung cấp hoặc runtime tạo vector |
| `model_id` | ID model chính xác | Phân biệt các model trong cùng provider |
| `model_revision` | Snapshot/version cụ thể | Tránh alias có thể trỏ đến model thay đổi theo thời gian |
| `dimensions` | `1536` | Kiểm tra độ dài vector so với query model |
| `document_task` | `search_document` | Ghi lại task/input type dùng khi embed nội dung tài liệu |
| `query_task` | `search_query` | Ghi lại task/input type dùng khi embed câu hỏi |
| `normalization` | `provider-default`, `l2` | Xác định vector có được chuẩn hóa hoặc biến đổi thêm không |
| `metadata_mode` | `NONE`, `EMBED` | Ghi lại metadata có được đưa vào nội dung embedding không |
| `preprocessing_version` | `text-clean-v2` | Nhận diện quy tắc làm sạch và chuẩn hóa text |
| `chunking_version` | `token-800-overlap-80-v1` | Nhận diện cách tạo các đoạn đã được embed |
| `manifest_schema_version` | `1` | Hỗ trợ nâng cấp cấu trúc manifest |

Một số embedding model dùng cấu hình riêng cho document và query, chẳng hạn `input_type`, task type hoặc prefix khác nhau. Hai giá trị đó có thể khác nhau theo thiết kế của provider nhưng vẫn thuộc một cặp encoder tương thích. Manifest cần ghi lại cả hai để khi restore không vô tình dùng sai task.

Ngoài model, tiền xử lý và chunking cũng ảnh hưởng nội dung được embed. Nếu thay cách chuẩn hóa văn bản hoặc cách chia chunk, các vector cũ vẫn thuộc không gian của model cũ nhưng không còn đại diện cho cùng đơn vị nội dung mà pipeline mới tạo ra. Khi thay đổi các bước này, cần đánh giá và thường nên tạo lại snapshot để tránh trộn các thế hệ chunk.

## 5. Ví dụ manifest cho SimpleVectorStore

Có thể định nghĩa một record riêng để mô tả profile tạo vector:

```java
public record EmbeddingProfile(
    int manifestSchemaVersion,
    String provider,
    String modelId,
    String modelRevision,
    int dimensions,
    String documentTask,
    String queryTask,
    String normalization,
    String metadataMode,
    String preprocessingVersion,
    String chunkingVersion
) {
}
```

Ví dụ manifest được lưu thành file `embedding-manifest.json`:

```json
{
  "manifestSchemaVersion": 1,
  "provider": "openai",
  "modelId": "text-embedding-3-small",
  "modelRevision": "pinned-deployment-2026-11",
  "dimensions": 1536,
  "documentTask": "document",
  "queryTask": "query",
  "normalization": "provider-default",
  "metadataMode": "NONE",
  "preprocessingVersion": "text-clean-v2",
  "chunkingVersion": "token-800-overlap-80-v1"
}
```

Các giá trị trên chỉ minh họa schema. `modelRevision`, task và normalization phải lấy theo cấu hình thật của provider; không tự đặt một revision giả rồi xem đó là bằng chứng model đã được pin. Nếu provider chỉ công bố model ID mà không có revision bất biến, cần ghi lại thời điểm tạo snapshot và chạy đánh giá lại khi provider thay đổi model alias.

Nên đặt manifest và file vector trong cùng một thư mục snapshot có version hoặc generation ID:

```text
simple-vector-store/
  snapshot-2026-11-28-001/
    vectors.json
    embedding-manifest.json
```

Manifest là file do ứng dụng quản lý. `SimpleVectorStore.load(...)` chỉ đọc `vectors.json`; không truyền manifest vào `load(...)` vì manifest không phải định dạng JSON nội bộ của SimpleVectorStore.

## 6. Kiểm tra tương thích trước khi gọi load

Ví dụ sau dùng Jackson 3 `JsonMapper` để đọc manifest, so sánh profile lưu trữ với profile runtime, rồi mới nạp file vector:

```java
import java.io.File;
import java.io.IOException;
import java.nio.file.Path;
import java.util.Objects;

import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

@Component
public class SimpleVectorStoreLoader {

    private final JsonMapper jsonMapper = JsonMapper.builder().build();

    public SimpleVectorStore load(
        Path vectorFile,
        Path manifestFile,
        EmbeddingModel embeddingModel,
        EmbeddingProfile runtimeProfile
    ) throws IOException {

        EmbeddingProfile storedProfile = jsonMapper.readValue(
            manifestFile.toFile(),
            EmbeddingProfile.class
        );

        assertCompatible(storedProfile, runtimeProfile);

        // Optional one-time startup check. The default dimensions() method
        // may call the embedding provider to embed a probe string.
        int actualDimensions = embeddingModel.dimensions();
        if (actualDimensions != storedProfile.dimensions()) {
            throw new IllegalStateException(
                "Embedding dimensions mismatch: manifest="
                    + storedProfile.dimensions()
                    + ", runtime=" + actualDimensions
            );
        }

        SimpleVectorStore vectorStore = SimpleVectorStore.builder(embeddingModel)
            .build();
        vectorStore.load(vectorFile.toFile());

        return vectorStore;
    }

    private static void assertCompatible(
        EmbeddingProfile stored,
        EmbeddingProfile runtime
    ) {
        if (!Objects.equals(stored, runtime)) {
            throw new IllegalStateException(
                "Embedding profile hiện tại không khớp manifest của snapshot. "
                    + "Không nạp vector bằng model hoặc pipeline khác."
            );
        }
    }
}
```

`EmbeddingModel.dimensions()` có implementation mặc định gọi embedding endpoint bằng một chuỗi thử để xác định số chiều. Một số model override phương thức này và trả về kích thước đã biết. Vì vậy, chỉ thực hiện kiểm tra này một lần khi bootstrap, không gọi trên mỗi request. Nếu cần tránh API call lúc khởi động, có thể dùng dimensions được cấu hình và kiểm tra bằng một probe trong bước health check có kiểm soát.

So sánh record bằng `equals` là cách đơn giản để yêu cầu mọi thuộc tính trong manifest phải khớp. Ứng dụng thực tế có thể viết validator chi tiết hơn để thông báo chính xác field nào thay đổi. Không nên bỏ qua khác biệt `modelRevision`, `documentTask`, `queryTask` hoặc `normalization` chỉ vì `dimensions` bằng nhau.

## 7. Lưu snapshot và manifest cùng một generation

Khi tạo snapshot mới, hãy ghi file vector và manifest vào một thư mục generation riêng. Chỉ chuyển cấu hình ứng dụng sang generation đó sau khi cả hai file đã ghi xong và có thể đọc lại.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

@Component
public class SimpleVectorStoreSnapshotWriter {

    private final JsonMapper jsonMapper = JsonMapper.builder().build();

    public void save(
        SimpleVectorStore vectorStore,
        Path generationDirectory,
        EmbeddingProfile profile
    ) throws IOException {

        Files.createDirectories(generationDirectory);

        Path vectorFile = generationDirectory.resolve("vectors.json");
        Path manifestFile = generationDirectory.resolve("embedding-manifest.json");

        vectorStore.save(vectorFile.toFile());
        jsonMapper.writeValue(manifestFile.toFile(), profile);

        // Verify that the manifest can be read back before publishing this generation.
        EmbeddingProfile persisted = jsonMapper.readValue(
            manifestFile.toFile(),
            EmbeddingProfile.class
        );
        if (!profile.equals(persisted) || Files.size(vectorFile) <= 0) {
            throw new IllegalStateException("Snapshot chưa được ghi đầy đủ");
        }
    }
}
```

Trong code production, kiểm tra kích thước file nên dùng điều kiện `Files.size(vectorFile) <= 0` và có thể đọc lại JSON bằng một instance tạm để xác nhận snapshot hợp lệ. Ví dụ trên minh họa việc ghi hai artifact; bước publish generation cần được thực hiện sau khi xác minh thành công. Không ghi đè snapshot đang phục vụ truy vấn trước khi generation mới sẵn sàng.

## 8. Metadata trên từng Document để truy vết nguồn embedding

Manifest mô tả toàn bộ snapshot. Ngoài ra, có thể gắn một số trường profile vào metadata của mỗi document để kiểm tra hoặc truy vết từng chunk:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

Document document = new Document(
    "Điều kiện hoàn tiền áp dụng trong vòng 30 ngày...",
    Map.of(
        "source_id", "refund-policy",
        "document_version", "2026.11",
        "embedding_profile_id", "openai-text-embedding-3-small-1536-v2",
        "embedding_dimensions", 1536,
        "preprocessing_version", "text-clean-v2",
        "chunking_version", "token-800-overlap-80-v1"
    )
);
```

Các metadata này được lưu cùng document content trong SimpleVectorStore JSON. Chúng hữu ích khi kiểm tra nguồn, đối chiếu các thế hệ dữ liệu hoặc phát hiện dữ liệu bị trộn profile trong quá trình ingest. Tuy nhiên, metadata theo từng document không thay thế manifest tổng thể và cũng không tự xác minh query embedding có cùng không gian với document embedding.

Không lưu API key, access token hoặc secret của provider trong manifest hay metadata. Chỉ lưu ID model, revision, cấu hình không nhạy cảm và phiên bản pipeline.

## 9. Khi nào có thể nạp lại mà không re-embed?

Có thể dùng lại vector đã lưu khi profile tạo vector và profile runtime tương thích. Một bảng quyết định tham khảo:

| Thay đổi | Có thể load và tiếp tục search? | Hướng xử lý |
|---|---|---|
| Khởi động lại ứng dụng với cùng provider, model revision, dimensions và task config | Có | Kiểm tra manifest rồi load snapshot |
| Chỉ thay đổi cấu hình web/API không ảnh hưởng text hoặc embedding | Có | Giữ snapshot nếu profile không đổi |
| Đổi tên bean hoặc refactor service nhưng model/pipeline giữ nguyên | Có | Kiểm tra profile và load như cũ |
| Đổi model sang model khác nhưng cùng dimensions | Không nên | Re-embed toàn bộ dữ liệu hoặc tạo index mới |
| Đổi model làm dimensions thay đổi | Không | Re-embed và tạo snapshot mới có dimensions phù hợp |
| Giữ model nhưng đổi dimensions option | Không | Tạo lại vector theo dimensions mới |
| Đổi document/query task type hoặc prefix theo provider | Chỉ khi cặp task vẫn đúng hợp đồng model | Xác minh tài liệu provider và đánh giá lại retrieval; thường tạo generation mới |
| Đổi preprocessing hoặc metadata được đưa vào embedding text | Không nên trộn | Reprocess và re-embed các document bị ảnh hưởng |
| Đổi chunk size, overlap hoặc cách chia theo heading | Không nên trộn trong cùng generation | Chunk lại và re-embed để có snapshot đồng nhất |
| Đổi threshold hoặc topK của search | Có | Đây là tham số retrieval, không làm thay đổi vector đã lưu |

Một số model hỗ trợ giảm dimensions theo cấu hình, chẳng hạn các model Matryoshka. Dù model ID không đổi, thay `dimensions` vẫn tạo vector có độ dài khác và có thể thay đổi chất lượng. Hãy coi dimensions là một phần của embedding profile, không chỉ là thuộc tính triển khai.

## 10. Quy trình đổi model và tái tạo snapshot

Khi cần đổi embedding model, không nên nạp vector cũ rồi thêm document mới bằng model mới vào cùng `SimpleVectorStore`. Điều này có thể tạo một map chứa vector từ nhiều embedding space. Nếu dimensions khác nhau, search có thể ném exception; nếu dimensions giống nhau, search có thể chạy nhưng kết quả không còn đáng tin cậy.

Quy trình rebuild an toàn:

1. Xác định model mới, revision, dimensions, task config và profile tiền xử lý/chunking.
2. Đọc lại tài liệu nguồn chuẩn, không lấy vector cũ làm đầu vào thay thế cho nội dung nguồn.
3. Chạy lại preprocessing và chunking theo pipeline đã định phiên bản.
4. Tạo `SimpleVectorStore` mới với embedding model mới.
5. Gọi `add(...)` để tạo lại embedding cho toàn bộ chunk thuộc generation mới.
6. Lưu `vectors.json` và `embedding-manifest.json` vào thư mục generation mới.
7. Load thử generation mới bằng bootstrap validator và chạy bộ truy vấn đánh giá.
8. Chỉ chuyển ứng dụng sang generation mới sau khi kiểm tra số document, dimensions, retrieval quality và latency.
9. Giữ snapshot cũ trong thời gian rollback, sau đó mới dọn theo chính sách lưu trữ.

Sơ đồ quy trình:

```mermaid
flowchart TD
    A[Snapshot cũ + manifest cũ] --> B[Đọc nguồn chuẩn]
    B --> C[Preprocess và chunk lại]
    C --> D[EmbeddingModel mới]
    D --> E[SimpleVectorStore mới]
    E --> F[Save vectors.json]
    E --> G[Save embedding-manifest.json]
    F --> H[Validate generation mới]
    G --> H
    H --> I[Đánh giá retrieval]
    I --> J[Chuyển active snapshot]
    J --> K[Giữ snapshot cũ để rollback]
```

Nếu tài liệu nguồn đã bị xóa hoặc thay đổi, cần tuân theo chính sách vòng đời dữ liệu hiện hành. Không tái tạo snapshot mới từ một file vector cũ nếu yêu cầu là thay đổi model, vì file đó chỉ chứa vector cũ và không đủ để tạo vector mới trong embedding space mới.

## 11. Kiểm thử tương thích sau khi restore

Không nên chỉ kiểm tra rằng `load(...)` không ném exception. Cần kiểm tra cả cấu trúc snapshot, profile và kết quả retrieval.

| Kiểm tra | Cách thực hiện | Kết quả mong đợi |
|---|---|---|
| Manifest tồn tại | Đọc `embedding-manifest.json` trước khi load | Thiếu manifest thì từ chối restore hoặc yêu cầu quy trình migration có kiểm soát |
| Model identity | So sánh provider, model ID và revision | Khớp profile đã tạo snapshot |
| Dimensions | So sánh cấu hình và một lần kiểm tra model nếu cần | Số chiều runtime khớp manifest |
| Task configuration | So sánh document/query task và normalization | Dùng đúng cặp task đã được kiểm chứng |
| Pipeline version | So sánh preprocessing và chunking version | Không trộn các generation không tương thích |
| JSON integrity | Nạp snapshot trong instance thử nghiệm | Không lỗi deserialize, số document hợp lý |
| Vector width | Chạy một truy vấn mẫu với query embedding hiện tại | Không phát sinh lỗi khác số chiều |
| Semantic quality | Chạy tập query có đáp án/bằng chứng tham chiếu | Recall@K và thứ hạng nằm trong ngưỡng chấp nhận |
| Persistence round trip | Save, load sang instance mới và chạy cùng query | Kết quả tương đương trong phạm vi sai số cho phép |

### Kiểm thử round-trip tối thiểu

Có thể dùng một tập câu hỏi cố định để so sánh kết quả trước và sau khi save/load. Dùng cùng model, cùng profile và cùng tham số search. So sánh ID document, thứ hạng và score; nếu kết quả thay đổi bất thường, kiểm tra nội dung JSON, metadata, model config và phiên bản Spring AI.

### Kiểm thử trường hợp sai model

Nên có hai tình huống riêng:

- **Sai dimensions:** dùng query model tạo vector có độ dài khác vector đã lưu; xác nhận lỗi được phát hiện và ứng dụng không phục vụ kết quả.
- **Cùng dimensions nhưng sai model:** thay model trong manifest thử nghiệm bằng model khác cùng số chiều; xác nhận compatibility validator từ chối trước khi load. Không chờ similarity search phát hiện vì phép tính cosine vẫn có thể chạy.

## 12. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `load(...)` thành công nhưng kết quả search vô nghĩa | Model hiện tại khác model tạo vector, cùng dimensions | Kiểm tra manifest và từ chối profile không khớp |
| `Vectors lengths must be equal` | Query vector và vector đã lưu có số chiều khác nhau | Dùng đúng model/dimensions hoặc rebuild toàn bộ snapshot |
| Restore không tìm thấy file | Đường dẫn snapshot sai hoặc file chưa được publish | Kiểm tra generation path và trạng thái hoàn tất của snapshot |
| JSON deserialize lỗi sau khi nâng Spring AI | Cấu trúc serialize nội bộ thay đổi giữa phiên bản | Kiểm tra version compatibility, giữ backup và thực hiện migration/rebuild |
| Một số document có kết quả khác biệt | Snapshot chứa dữ liệu từ nhiều model hoặc nhiều chunking version | Đối chiếu metadata profile và tạo lại generation đồng nhất |
| Model alias thay đổi mà không đổi cấu hình | Provider trỏ alias tới revision khác | Pin revision nếu hỗ trợ, lưu thời điểm snapshot và chạy retrieval evaluation |
| `dimensions()` làm startup chậm hoặc phát sinh chi phí | Implementation mặc định gọi embedding endpoint để đo kích thước | Kiểm tra một lần, cache kết quả hoặc khai báo dimensions đã xác minh |
| Load file lớn làm tăng RAM | SimpleVectorStore giữ toàn bộ map trong bộ nhớ | Giảm quy mô dữ liệu demo hoặc chuyển sang vector database phù hợp |

## 13. Giới hạn của SimpleVectorStore

`SimpleVectorStore` được thiết kế cho mục đích kiểm thử và minh họa, không dành cho production. Nó giữ toàn bộ vector trong bộ nhớ và thực hiện cosine similarity trên các vector đang lưu. Khi số lượng document tăng, RAM và thời gian tìm kiếm có thể tăng đáng kể.

`save/load` là cơ chế persistence đơn giản cho trạng thái in-memory, không thay thế khả năng quản trị index, backup, schema migration, phân quyền, replication và quan sát vận hành của một vector database chuyên dụng. File JSON cũng cần được bảo vệ như dữ liệu nội bộ vì nó chứa nội dung document, metadata và vector.

Nếu ứng dụng cần dữ liệu bền vững, nhiều replica, cập nhật liên tục, lượng vector lớn hoặc SLA production, hãy dùng backend phù hợp như PGvector hoặc vector database được Spring AI hỗ trợ. Manifest và nguyên tắc đối chiếu embedding profile vẫn cần được áp dụng khi chuyển backend.

## 14. Checklist trước khi restore snapshot

- [ ] Có cả file `vectors.json` và manifest thuộc cùng generation.
- [ ] Manifest ghi provider, model ID, revision và dimensions.
- [ ] Manifest ghi document/query task config, normalization và metadata mode.
- [ ] Manifest ghi preprocessing version và chunking version.
- [ ] Runtime profile được so sánh trước khi gọi `SimpleVectorStore.load(...)`.
- [ ] Dimensions được kiểm tra một lần khi bootstrap nếu cần.
- [ ] Không trộn vector của nhiều embedding model trong cùng một store.
- [ ] Nếu đổi model hoặc dimensions, đã tạo snapshot mới bằng cách re-embed từ nguồn chuẩn.
- [ ] Đã kiểm thử round-trip save/load bằng cùng model và query set.
- [ ] Đã kiểm thử trường hợp cùng dimensions nhưng sai embedding model.
- [ ] Snapshot mới được xác minh trước khi chuyển active generation.
- [ ] Có backup/rollback và kiểm soát quyền đọc file JSON.
- [ ] Đã xác định giới hạn sử dụng SimpleVectorStore ở môi trường test/demo.

Nạp lại dữ liệu đã lưu chỉ khôi phục các vector cũ; nó không chứng minh embedding model đang chạy có cùng không gian biểu diễn. Hãy quản lý model và pipeline bằng manifest, kiểm tra tương thích trước khi load và tạo lại toàn bộ vector khi thay đổi embedding space. Cách làm này giúp tránh cả lỗi dimension dễ nhận thấy lẫn lỗi cùng chiều nhưng sai ngữ nghĩa khó phát hiện.

## 15. Tài liệu tham khảo

- [Spring AI — SimpleVectorStore API 2.1.0](https://docs.spring.io/spring-ai/docs/2.1.0-SNAPSHOT/api/org/springframework/ai/vectorstore/SimpleVectorStore.html): `builder`, `save(File)`, `load(File)`, `load(Resource)` và giới hạn sử dụng.
- [Spring AI — Vector Databases: SimpleVectorStore và embedding compatibility](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): vai trò `EmbeddingModel`, vector store và yêu cầu cùng embedding space/width.
- [Spring AI — Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html): `EmbeddingModel`, `embed(...)`, `dimensions()` và nội dung đưa vào embedding.
- [Spring AI — SimpleVectorStore source code](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-vector-store/src/main/java/org/springframework/ai/vectorstore/SimpleVectorStore.java): cách `add`, `save`, `load`, tạo query embedding và tính cosine similarity.
