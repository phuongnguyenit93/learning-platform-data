# Bổ sung VectorStore cho kho mới và xác định rõ các khả năng hỗ trợ

Khi một hệ thống dữ liệu mới cần tham gia luồng RAG, ứng dụng có thể kết nối trực tiếp bằng SDK của nhà cung cấp hoặc bổ sung một adapter Spring AI `VectorStore`. Adapter giúp các thành phần nghiệp vụ dùng chung hợp đồng `Document`, `EmbeddingModel`, `SearchRequest` và `VectorStore`, đồng thời giữ phần giao tiếp đặc thù trong một module riêng.

Tuy nhiên, cùng triển khai `VectorStore` không có nghĩa mọi backend có cùng khả năng. Một kho có thể hỗ trợ ghi và tìm kiếm vector nhưng chưa hỗ trợ upsert bằng embedding có sẵn; một kho khác có thể filter khi search nhưng không xóa theo filter ở phía server. Bài này hướng dẫn cách bổ sung adapter cho kho mới và lập ma trận hỗ trợ rõ ràng, dựa trên Spring AI 2.1.0.

## 1. Khi nào cần bổ sung một VectorStore mới?

Trước khi viết adapter, hãy xác định nhu cầu thực tế:

- Backend chưa có implementation Spring AI phù hợp.
- Tổ chức cần tích hợp một dịch vụ nội bộ hoặc nhà cung cấp riêng.
- Backend hiện tại không đáp ứng yêu cầu về vùng triển khai, bảo mật, chi phí hoặc khả năng mở rộng.
- Ứng dụng cần giữ API truy xuất chung để thay backend mà không sửa nhiều service nghiệp vụ.

Không phải mọi nhu cầu native đều cần một adapter hoàn chỉnh. Có ba lựa chọn:

| Lựa chọn | Khi phù hợp | Đánh đổi |
|---|---|---|
| Dùng `VectorStore` adapter đã có | Backend đã được Spring AI hỗ trợ và tính năng đáp ứng yêu cầu | Ít mã tích hợp, phụ thuộc khả năng adapter |
| Dùng native SDK trong một repository riêng | Chỉ cần một hoặc vài tính năng đặc thù, không cần tích hợp sâu vào RAG | Mã nghiệp vụ phụ thuộc API nhà cung cấp trong phạm vi repository |
| Viết adapter `VectorStore` | Nhiều thành phần cần truy xuất/ghi qua abstraction chung hoặc muốn tái sử dụng trong Spring AI RAG | Phải triển khai, kiểm thử và duy trì hợp đồng cùng ma trận tính năng |

Không nên tạo adapter chỉ để đổi tên SDK. Giá trị của adapter là chuẩn hóa cách ứng dụng ghi `Document`, tìm kiếm, áp dụng metadata filter, xử lý lỗi và quan sát hoạt động.

## 2. Mô hình API của Spring AI

Spring AI tách quyền truy xuất và quyền thay đổi dữ liệu thành hai interface:

- `VectorStoreRetriever`: chỉ cung cấp khả năng tìm kiếm Document. Phù hợp với service chỉ cần đọc.
- `VectorStore`: mở rộng `VectorStoreRetriever` và `DocumentWriter`, bổ sung thao tác ghi và xóa.

Một component chỉ cần retrieval nên nhận `VectorStoreRetriever` thay vì toàn bộ `VectorStore`. Đây là cách áp dụng least privilege ngay trong thiết kế dependency.

~~~mermaid
classDiagram
    class VectorStoreRetriever {
        +similaritySearch(SearchRequest) List~Document~
        +similaritySearch(String) List~Document~
    }
    class DocumentWriter {
        +write(List~Document~)
    }
    class VectorStore {
        +add(List~Document~)
        +delete(List~String~)
        +delete(Filter.Expression)
        +upsert(List~EmbeddedDocument~)
        +getNativeClient()
    }
    VectorStoreRetriever <|-- VectorStore
    DocumentWriter <|-- VectorStore
~~~

Các phương thức chính của `VectorStore`:

| Phương thức | Mục đích |
|---|---|
| `add(List<Document>)` | Ghi Document; adapter thường tạo embedding qua EmbeddingModel được cấu hình |
| `similaritySearch(SearchRequest)` | Tìm kiếm theo query text, topK, threshold và metadata filter |
| `delete(List<String>)` | Xóa theo ID |
| `delete(Filter.Expression)` | Xóa theo biểu thức filter metadata |
| `upsert(List<EmbeddedDocument>)` | Ghi/replace Document cùng embedding do caller cung cấp; khả năng opt-in từ Spring AI 2.1.0 |
| `getNativeClient()` | Trả native client nếu implementation cung cấp |

`delete(String filterExpression)` là overload mặc định chuyển chuỗi filter sang `Filter.Expression` rồi gọi phương thức xóa theo biểu thức. `getName()` có giá trị mặc định dựa trên tên class. `getNativeClient()` mặc định trả `Optional.empty()`.

`upsert` và tìm kiếm bằng query embedding là các khả năng opt-in. Việc một object triển khai `VectorStore` không chứng minh backend hỗ trợ mọi phương thức có default implementation. Adapter phải công bố và kiểm thử từng khả năng.

## 3. Phân biệt hợp đồng bắt buộc và khả năng tùy chọn

Khi thêm kho mới, cần lập capability matrix trước khi viết code. Bảng sau là mẫu để điền theo đúng phiên bản server và adapter:

| Khả năng | Hợp đồng Spring AI | Cách xác định hỗ trợ |
|---|---|---|
| Ghi Document và tạo embedding | `add` | Bắt buộc cho một VectorStore dùng ingestion text thông thường |
| Search bằng query text | `similaritySearch(SearchRequest)` | Bắt buộc cho retrieval cơ bản |
| Xóa theo ID | `delete(List<String>)` | Bắt buộc trong hợp đồng VectorStore |
| Search với metadata filter | `SearchRequest.filterExpression` | Kiểm tra backend có chuyển đổi và thực thi đủ toán tử |
| Xóa theo metadata filter | `delete(Filter.Expression)` | Kiểm tra adapter có triển khai filter-delete thật |
| Upsert vector có sẵn | `upsert(List<EmbeddedDocument>)` | Tùy chọn; mặc định có thể ném `UnsupportedOperationException` |
| Search bằng query vector có sẵn | `similaritySearch(float[], SearchRequest)` | Tùy chọn; mặc định có thể ném `UnsupportedOperationException` |
| Native client | `getNativeClient()` | Tùy chọn; mặc định là `Optional.empty()` |
| Hybrid search | API native | Ngoài hợp đồng VectorStore chung |
| Named/multiple vectors | API native hoặc extension | Ngoài hợp đồng VectorStore chung |
| Multi-tenancy/partition | API native hoặc metadata/filter | Phụ thuộc backend và adapter |
| Bulk import, async indexing, rerank | API native | Ghi rõ riêng theo backend |

Không nên ghi một tính năng là “supported” chỉ vì backend có tính năng đó. Cần xác minh adapter đang expose nó qua API chung hay chỉ có thể gọi bằng native client.

Ví dụ capability manifest ở tầng ứng dụng:

~~~java
public record VectorStoreCapabilities(
        boolean filterSearch,
        boolean filterDelete,
        boolean upsert,
        boolean queryEmbeddingSearch,
        boolean nativeClient,
        boolean hybridSearch,
        boolean namedVectors,
        boolean multiTenancy) {
}
~~~

Đây là DTO do ứng dụng hoặc module adapter định nghĩa, không phải interface capability có sẵn trong Spring AI. Có thể dùng nó trong tài liệu tích hợp, cấu hình, health/status endpoint hoặc test để các service biết tính năng nào có thể gọi.

## 4. Xác định mô hình dữ liệu của backend

Trước khi map API, hãy trả lời các câu hỏi về dữ liệu:

1. Một bản ghi có ID ổn định hay backend tự sinh ID?
2. Vector được lưu trong field riêng, collection riêng hay cùng object?
3. Backend có giới hạn số chiều và kiểu số không?
4. Metric là cosine, dot product, Euclidean hay metric khác?
5. Metadata hỗ trợ những kiểu dữ liệu và toán tử filter nào?
6. Có phân biệt vector gốc với vector đã chuẩn hóa hoặc lượng tử hóa không?
7. Ghi theo batch có atomic hay có thể thành công một phần?
8. ID trùng sẽ reject, append hay replace?
9. Xóa theo filter được thực hiện ở server hay phải duyệt bản ghi ở client?
10. Index cập nhật đồng bộ hay cần chờ trạng thái indexing?

Các quyết định này ảnh hưởng đến semantics của `add`, `upsert`, `similaritySearch` và `delete`. Hãy ghi lại những giới hạn có thể ảnh hưởng ứng dụng, chẳng hạn ID bắt buộc là UUID, metadata chỉ hỗ trợ scalar, hoặc kết quả search có thể chưa thấy ngay sau khi ghi.

## 5. Map Document và embedding đúng cách

Spring AI dùng `Document` để mang ID, text và metadata. Backend adapter phải giữ lại những trường mà ứng dụng cần sau retrieval:

| Dữ liệu Spring AI | Dữ liệu backend cần lưu |
|---|---|
| `Document.getId()` | ID ổn định của object/chunk |
| `Document.getText()` | Nội dung text hoặc field nội dung |
| `Document.getMetadata()` | Metadata map theo schema backend |
| Embedding `float[]` | Vector field với đúng số chiều |
| Relevance score | Score hoặc distance sau khi tìm kiếm |

`EmbeddingModel` cung cấp các cách tạo embedding cho text đơn, danh sách text hoặc danh sách Document. Với batch Document, overload nhận `BatchingStrategy` giúp chia lô theo giới hạn token của provider. Thứ tự vector trả về phải tương ứng với thứ tự Document đầu vào để tránh gắn nhầm vector cho nội dung.

Ví dụ tạo embedding theo batch:

~~~java
List<float[]> vectors = embeddingModel.embed(
        documents,
        null,
        batchingStrategy
);
~~~

Khi ghi, hãy ghép vector với đúng Document theo index. Không sắp xếp lại danh sách Document hoặc vector riêng rẽ trước khi ghép.

Một vector hợp lệ cần đáp ứng:

- Không rỗng.
- Mọi thành phần là số hữu hạn, không có `NaN` hoặc vô cực.
- Có số chiều đúng với index/collection.
- Được tạo từ cùng model, phiên bản và cấu hình embedding với query vector sau này.
- Được diễn giải bằng cùng metric và quy ước chuẩn hóa.

Hai vector có cùng số chiều nhưng thuộc hai embedding space khác nhau vẫn có thể cho kết quả “có vẻ hợp lệ” nhưng vô nghĩa. Lưu model/version và cấu hình embedding trong metadata hoặc manifest của index để phục vụ vận hành.

## 6. Phân biệt add và upsert

`add` nhận `Document` và đường xử lý thường tạo embedding bằng `EmbeddingModel` được cấu hình cho VectorStore. Hành vi khi gặp ID trùng phụ thuộc backend; có backend từ chối, có backend ghi đè hoặc tạo bản ghi khác.

`upsert` nhận `EmbeddedDocument`, là cặp Document và vector đã được tính trước. Nó không gọi embedding model. Semantics của upsert trong Spring AI 2.1.0 là replace-by-ID: ID đã tồn tại thì thay bản ghi; chưa tồn tại thì thêm mới. Nhờ ID ổn định, job ingestion có thể chạy lại an toàn hơn sau lỗi.

~~~java
Document document = new Document(
        "guide-db-v3-chunk-04",
        "Connection pool giới hạn số kết nối đồng thời...",
        Map.of("source", "database-guide", "version", 3)
);

float[] vector = embeddingModel.embed(document);

vectorStore.upsert(List.of(
        new EmbeddedDocument(document, vector)
));
~~~

`upsert` là opt-in theo từng implementation. Nếu backend không hỗ trợ, default method ném `UnsupportedOperationException`. Không dùng try/catch để giả định có fallback tự động sang `add`, vì làm vậy có thể tạo embedding lần thứ hai hoặc thay đổi semantics ghi trùng.

Với batch upsert, backend có thể ghi một phần rồi mới báo lỗi. Caller nên coi kết quả batch là chưa xác định và retry toàn bộ batch chỉ khi semantics replace-by-ID đã được đảm bảo.

## 7. Thiết kế similarity search đúng semantics

`SearchRequest` mô tả những điều kiện chính của truy vấn:

~~~java
SearchRequest request = SearchRequest.builder()
        .query("Cách mở rộng kho vector")
        .topK(8)
        .similarityThreshold(0.72)
        .filterExpression("language == 'vi' && status == 'published'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Các thuộc tính:

| Thuộc tính | Ý nghĩa |
|---|---|
| `query` | Text được embedding để tìm kiếm |
| `topK` | Số kết quả tối đa |
| `similarityThreshold` | Ngưỡng relevance trong miền 0–1 |
| `filterExpression` | Điều kiện metadata |

Spring AI 2.1.0 đặt topK mặc định là 4 và similarity threshold mặc định là 0, tương ứng chấp nhận mọi mức similarity. Ứng dụng nên cấu hình rõ topK và threshold theo workload thay vì dựa vào mặc định.

Backend thường trả distance, trong khi API ứng dụng mong đợi similarity/relevance. Adapter phải chuyển đổi đúng chiều:

- Similarity càng cao thì càng liên quan.
- Distance càng thấp thì càng gần.
- Không so sánh trực tiếp distance với similarity threshold.
- Nếu backend chỉ hỗ trợ distance, phải chuyển đổi theo metric hoặc lọc bằng phép so sánh đúng.
- Nếu filter threshold ở client, có thể phải lấy nhiều candidate hơn topK để sau lọc vẫn còn đủ số kết quả.

Thứ tự kết quả cần là gần nhất trước theo metric đã chọn. Nếu có score, hãy gắn score nhất quán vào Document; không biến raw distance thành xác suất đúng.

## 8. Chuyển metadata filter sang ngôn ngữ native

Spring AI cung cấp `Filter.Expression` để biểu diễn filter độc lập backend. Adapter phải chuyển expression đó thành cú pháp mà kho mới hiểu.

Spring AI có interface `FilterExpressionConverter` với phương thức `convertExpression(Filter.Expression)`. Các adapter có thể dùng converter riêng hoặc tự duyệt cây expression.

~~~java
FilterExpressionConverter converter = new AcmeFilterExpressionConverter();

String nativeFilter = converter.convertExpression(
        request.getFilterExpression()
);
~~~

Khi viết converter, cần xác định rõ:

- Field name có được phép filter không.
- Kiểu dữ liệu nào được hỗ trợ: text, number, boolean, date, array.
- Toán tử nào được hỗ trợ: EQ, NE, GT, GTE, LT, LTE, IN, NOT IN, AND, OR, NOT.
- Cách escape string và xử lý giá trị null.
- Quy tắc với field không tồn tại hoặc kiểu dữ liệu không tương thích.

Không âm thầm bỏ một phần filter khi backend không hỗ trợ. Ví dụ filter có điều kiện `tenant_id` nhưng adapter chỉ chuyển được điều kiện `category`; bỏ tenant filter có thể gây lộ dữ liệu. Hãy fail fast hoặc có chính sách fallback rõ ràng, được kiểm thử về bảo mật.

Filter trong similarity search và delete-by-filter là hai khả năng cần đánh giá riêng. Một backend có thể filter khi search nhưng không hỗ trợ xóa theo cùng biểu thức.

## 9. Chọn cách triển khai: VectorStore trực tiếp hay AbstractObservationVectorStore?

Có thể triển khai trực tiếp interface `VectorStore`, nhưng phải tự xử lý các phần chung như embedding, batching, observation, validation và mapping lỗi.

Với adapter mới, thường nên kế thừa `AbstractObservationVectorStore`. Lớp này cung cấp observation và các thao tác khung, đồng thời yêu cầu implementation cung cấp những điểm mở rộng cho backend:

| Hook | Trách nhiệm |
|---|---|
| `doAdd(List<Document>)` | Ghi Document cùng vector vào backend |
| `doDelete(List<String>)` | Xóa theo ID |
| `doSimilaritySearch(SearchRequest)` | Tìm kiếm theo query request |
| `doDelete(Filter.Expression)` | Xóa theo filter nếu backend hỗ trợ |
| `doUpsert(List<EmbeddedDocument>)` | Upsert vector do caller cung cấp |
| `doSimilaritySearch(float[], SearchRequest)` | Search bằng query vector do caller cung cấp |
| `createObservationContextBuilder(String)` | Khai báo thông tin observation |

`AbstractObservationVectorStore` giữ `EmbeddingModel` và `BatchingStrategy` ở dạng protected. Nó cũng có các cờ `supportsUpsert()` và `supportsQueryEmbeddingSearch()` để implementation opt-in cho hai khả năng mới từ Spring AI 2.1.0.

## 10. Khung implementation cho một kho mới

Ví dụ dưới đây dùng tên giả định `AcmeVectorStore` và `AcmeClient`. Các lệnh gọi client là placeholder để thay bằng SDK thật; phần thể hiện là ranh giới hook của Spring AI.

~~~java
public final class AcmeVectorStore extends AbstractObservationVectorStore {

    private final AcmeClient client;
    private final String collectionName;
    private final int dimensions;
    private final AcmeFilterExpressionConverter filterConverter;

    AcmeVectorStore(Builder builder) {
        super(builder);
        this.client = builder.client;
        this.collectionName = builder.collectionName;
        this.dimensions = builder.dimensions;
        this.filterConverter = new AcmeFilterExpressionConverter();
    }

    @Override
    public void doAdd(List<Document> documents) {
        List<float[]> vectors = this.embeddingModel.embed(
                documents, null, this.batchingStrategy);

        if (vectors.size() != documents.size()) {
            throw new IllegalStateException("Embedding count does not match document count");
        }

        List<AcmePoint> points = new ArrayList<>(documents.size());

        for (int i = 0; i < documents.size(); i++) {
            Document document = documents.get(i);
            float[] vector = vectors.get(i);

            checkDimensions("Document embedding", vector.length, this.dimensions);
            points.add(toAcmePoint(document, vector));
        }

        this.client.upsert(this.collectionName, points);
    }

    @Override
    public List<Document> doSimilaritySearch(SearchRequest request) {
        float[] queryEmbedding = this.embeddingModel.embed(request.getQuery());
        return searchNative(queryEmbedding, request);
    }

    @Override
    public void doDelete(List<String> ids) {
        this.client.deleteByIds(this.collectionName, ids);
    }

    @Override
    protected void doDelete(Filter.Expression expression) {
        String filter = this.filterConverter.convertExpression(expression);
        this.client.deleteByFilter(this.collectionName, filter);
    }

    @Override
    public VectorStoreObservationContext.Builder
            createObservationContextBuilder(String operationName) {

        return new VectorStoreObservationContext.Builder(
                "acme-vector-db", operationName)
                .collectionName(this.collectionName)
                .dimensions(this.dimensions)
                .similarityMetric("cosine");
    }

    private List<Document> searchNative(
            float[] queryEmbedding, SearchRequest request) {
        checkDimensions("Query embedding", queryEmbedding.length, this.dimensions);

        String filter = request.getFilterExpression() == null
                ? null
                : this.filterConverter.convertExpression(request.getFilterExpression());

        List<AcmeHit> hits = this.client.search(
                this.collectionName,
                queryEmbedding,
                request.getTopK(),
                filter);

        return hits.stream()
                .filter(hit -> toSimilarity(hit) >= request.getSimilarityThreshold())
                .map(this::toDocument)
                .toList();
    }

    // toAcmePoint, toSimilarity và toDocument là mapping đặc thù của backend.
}
~~~

Đây là skeleton minh họa, không phải implementation có thể biên dịch nếu chưa có SDK `AcmeClient`, `AcmePoint` và `AcmeHit`. Khi hoàn thiện, cần kiểm tra semantics score, filter, pagination, retry và xử lý batch theo tài liệu backend.

Lưu ý: ví dụ lọc threshold sau khi lấy topK có thể trả về ít hơn topK. Nếu yêu cầu phải trả đủ topK kết quả thỏa threshold, adapter cần tăng candidate count hoặc dùng native threshold search khi backend hỗ trợ.

## 11. Tạo Builder và cấu hình adapter

Builder nên nhận các phụ thuộc bắt buộc và gom cấu hình theo backend. Có thể kế thừa `AbstractVectorStoreBuilder` để dùng chung `EmbeddingModel`, `BatchingStrategy`, `ObservationRegistry` và custom observation convention.

~~~java
public static final class Builder
        extends AbstractVectorStoreBuilder<Builder> {

    private final AcmeClient client;
    private String collectionName = "knowledge";
    private int dimensions;

    public Builder(AcmeClient client, EmbeddingModel embeddingModel) {
        super(embeddingModel);
        this.client = client;
    }

    public Builder collectionName(String collectionName) {
        this.collectionName = collectionName;
        return this;
    }

    public Builder dimensions(int dimensions) {
        this.dimensions = dimensions;
        return this;
    }

    @Override
    public AcmeVectorStore build() {
        return new AcmeVectorStore(this);
    }
}
~~~

Builder thực tế cần validate:

- Client không null và đã được cấu hình endpoint/credential.
- Collection/index tồn tại hoặc có quyền khởi tạo.
- Dimensions lớn hơn 0 nếu backend cần biết trước.
- Metric và index type hợp lệ.
- Tên collection và namespace đúng quy tắc backend.
- Batching strategy phù hợp giới hạn request của embedding provider.

Không tự tạo schema hoặc index khi khởi tạo bean nếu cấu hình không yêu cầu. Tách migration/schema management khỏi runtime role giúp kiểm soát quyền và vòng đời dữ liệu.

## 12. Opt-in cho upsert bằng embedding có sẵn

Nếu backend hỗ trợ ghi vector đã được tính ở nơi khác, hãy implement `doUpsert` và override `supportsUpsert()` trả về `true`.

~~~java
@Override
protected boolean supportsUpsert() {
    return true;
}

@Override
protected void doUpsert(List<EmbeddedDocument> entries) {
    List<AcmePoint> points = new ArrayList<>(entries.size());

    for (EmbeddedDocument entry : entries) {
        float[] vector = entry.embedding();

        checkDimensions("Document embedding", vector.length, this.dimensions);
        points.add(toAcmePoint(entry.document(), vector));
    }

    this.client.upsert(this.collectionName, points);
}
~~~

`checkDimensions` kiểm tra chiều vector khi adapter biết dimensions. Không được chỉ kiểm tra vector đầu tiên rồi giả định cả batch giống nhau. Kiểm tra toàn bộ trước khi gọi backend để tránh ghi một phần batch rồi mới phát hiện vector sai chiều.

Upsert phải replace theo ID. Nếu backend chỉ hỗ trợ insert hoặc ID tự sinh, cần triển khai logic thay thế có transaction/consistency phù hợp hoặc không công bố capability này.

## 13. Opt-in cho tìm kiếm bằng query embedding có sẵn

Một số ứng dụng có pipeline embedding riêng hoặc muốn dùng cùng query vector cho nhiều backend. Khi backend hỗ trợ, implementation có thể override hai hook:

~~~java
@Override
protected boolean supportsQueryEmbeddingSearch() {
    return true;
}

@Override
protected List<Document> doSimilaritySearch(
        float[] queryEmbedding, SearchRequest request) {

    checkDimensions("Query embedding", queryEmbedding.length, this.dimensions);
    return searchNative(queryEmbedding, request);
}
~~~

Query vector phải đến từ cùng model, phiên bản và cấu hình với vector đã lưu. Nếu chỉ kiểm tra dimensions, hai model khác nhau nhưng có cùng số chiều vẫn có thể tạo kết quả sai mà không phát sinh exception.

`SearchRequest.query` bị bỏ qua trong overload nhận `float[]`; request còn lại topK, similarity threshold và filter expression. Nếu implementation không có query-vector search, giữ `supportsQueryEmbeddingSearch()` là `false` để Spring AI báo unsupported rõ ràng trước khi gọi backend.

## 14. Chuẩn hóa filter, score và lỗi backend

Adapter phải chuyển ngữ nghĩa của backend về cùng contract Spring AI:

| Nội dung | Quy tắc adapter |
|---|---|
| ID | Trả đúng ID đã ghi hoặc ánh xạ ổn định |
| Text | Giữ nội dung để RAG sử dụng |
| Metadata | Giữ các field đã lưu, không tự ý bỏ field cần cho filter/citation |
| Score | Chuyển thành relevance score theo quy ước adapter |
| Distance | Nếu lưu riêng, giữ đúng chiều và đơn vị |
| Filter | Chuyển đủ toán tử được công bố |
| topK | Tôn trọng số kết quả tối đa |
| Threshold | Chuyển đổi đúng giữa similarity và native distance |
| Error | Phân biệt validation, authentication, timeout, quota và lỗi backend |

Không nuốt exception rồi trả danh sách rỗng. Một truy vấn không có kết quả và một truy vấn thất bại là hai trạng thái khác nhau. RAG cần biết khi nào không tìm thấy tài liệu và khi nào kho dữ liệu không hoạt động.

Chỉ retry lỗi tạm thời theo chính sách của SDK. Với write timeout, backend có thể đã ghi thành công nhưng client chưa nhận được phản hồi. Upsert theo ID ổn định giúp replay an toàn; add không có semantics trùng ID giống nhau trên mọi backend.

## 15. Native client và tính năng ngoài abstraction

`getNativeClient()` cho phép adapter trả về SDK client nếu có. Ứng dụng có thể dùng native API cho những khả năng chưa được biểu diễn trong `VectorStore`, ví dụ:

- Hybrid lexical/vector search.
- Named vectors hoặc nhiều vector trên một object.
- Multi-tenancy, partition hoặc namespace.
- Tạo/xóa collection, index và schema.
- Bulk import, async indexing hoặc job status.
- Native reranking và quantization.
- Backup, export và thống kê cluster.

Không nên đưa mọi tính năng native vào interface chung nếu chúng không có semantics tương đương giữa các backend. Hãy giữ native call trong một service/repository có ranh giới rõ ràng và công bố capability tương ứng.

`getNativeClient()` trả `Optional`; adapter không có client phù hợp có thể giữ default `Optional.empty()`. Vì Java type erasure không thể xác nhận kiểu generic ở runtime, caller cần biết implementation cụ thể trước khi ép kiểu client.

## 16. Tích hợp Spring Boot và phân phối module

Một integration có thể chia thành hai module:

~~~text
acme-vector-store/
  AcmeVectorStore.java
  AcmeVectorStoreProperties.java
  AcmeFilterExpressionConverter.java
  AcmeClientConfiguration.java

acme-vector-store-spring-boot-starter/
  AcmeVectorStoreAutoConfiguration.java
  META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports
~~~

Module adapter chứa implementation và dependency SDK. Starter cung cấp auto-configuration và property binding cho Spring Boot.

Auto-configuration nên:

- Tạo client từ endpoint, credential và region được cấu hình.
- Tạo `VectorStore` khi có đủ dependency và không có bean thay thế.
- Dùng `@ConditionalOnClass` cho SDK và `@ConditionalOnMissingBean` cho adapter.
- Không khởi tạo schema/index ngoài ý muốn.
- Đóng client đúng vòng đời bean.
- Không log API key hoặc dữ liệu nhạy cảm.
- Hỗ trợ cấu hình timeout, pool, TLS và retry theo khả năng SDK.

Ví dụ cấu hình:

~~~yaml
spring:
  ai:
    vectorstore:
      acme:
        enabled: true
        endpoint: https://vector.example.internal
        collection: knowledge-v1
        dimensions: 1536
        metric: cosine
        initialize-schema: false
~~~

Tên property ở trên là thiết kế của adapter ví dụ, không phải property chuẩn có sẵn trong Spring AI. Dùng Spring AI BOM tương thích để quản lý phiên bản dependency; không trộn artifact hoặc API từ các nhánh Spring AI khác nhau.

## 17. Kiểm thử contract bằng Spring AI test kit

Một adapter mới phải kiểm tra contract ở cả cấp API và cấp backend. Spring AI có package `org.springframework.ai.test.vectorstore` với các lớp hỗ trợ:

- `BaseVectorStoreTests`: bộ kiểm tra dùng chung cho các thao tác xóa theo ID và filter.
- `AbstractVectorStoreUpsertTests`: bộ kiểm tra upsert, replace-by-ID, retry idempotent, pairing giữa vector và Document, dimension mismatch và query-vector search.
- `FixedDimensionEmbeddingModel`: embedding model xác định số chiều, không cần gọi provider bên ngoài trong test.

Dependency test có thể khai báo:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

### Contract test cho thao tác cơ bản

~~~java
class AcmeVectorStoreContractTests extends BaseVectorStoreTests {

    @Override
    protected void executeTest(Consumer<VectorStore> testFunction) {
        EmbeddingModel model = new FixedDimensionEmbeddingModel(3);

        try (AcmeClient client = createTestClient()) {
            VectorStore store = new AcmeVectorStore.Builder(client, model)
                    .collectionName(createUniqueCollection())
                    .dimensions(3)
                    .build();

            testFunction.accept(store);
        }
    }
}
~~~

Bộ test cơ sở cần được chạy với collection/database riêng cho từng test hoặc có cleanup rõ ràng để không làm lẫn dữ liệu.

### Contract test cho upsert

Nếu adapter opt-in upsert và query embedding search, có thể kế thừa `AbstractVectorStoreUpsertTests`:

~~~java
class AcmeVectorStoreUpsertTests extends AbstractVectorStoreUpsertTests {

    private static final int DIMENSIONS = 3;

    @Override
    protected int embeddingDimensions() {
        return DIMENSIONS;
    }

    @Override
    protected void executeTest(Consumer<VectorStore> testFunction) {
        EmbeddingModel model = new FixedDimensionEmbeddingModel(DIMENSIONS);

        try (AcmeClient client = createTestClient()) {
            VectorStore store = new AcmeVectorStore.Builder(client, model)
                    .collectionName(createUniqueCollection())
                    .dimensions(DIMENSIONS)
                    .build();

            testFunction.accept(store);
        }
    }
}
~~~

Bộ test upsert còn kiểm tra việc ghi lại cùng ID thay thế vector cũ, không gọi embedding model trong đường upsert, từ chối vector sai chiều trước khi ghi và giữ đúng cặp Document/vector khi chia batch. Nếu backend không hỗ trợ một capability, không kế thừa bộ test đó để che giấu giới hạn; hãy ghi rõ tính năng không được expose.

Ngoài contract test, cần integration test cho:

- Tạo và đọc lại metadata theo đúng kiểu.
- Filter với từng toán tử được công bố.
- Tìm kiếm nearest-first và score/threshold.
- Delete-by-filter không xóa vượt phạm vi.
- Batch lớn hơn giới hạn request của backend.
- Timeout giữa chừng và retry idempotent.
- Concurrent writes và consistency sau ghi.
- Credential sai, quota, TLS và network failure.
- Schema/index đã tồn tại và chế độ không được phép DDL.

## 18. Quan sát, batching và vận hành

Khi kế thừa `AbstractObservationVectorStore`, adapter phải triển khai `createObservationContextBuilder`. Context có thể khai báo database system, operation name, collection, dimensions và metric.

~~~java
@Override
public VectorStoreObservationContext.Builder
        createObservationContextBuilder(String operationName) {

    return new VectorStoreObservationContext.Builder(
            "acme-vector-db", operationName)
            .collectionName(collectionName)
            .dimensions(dimensions)
            .similarityMetric(metricName);
}
~~~

Dùng `ObservationRegistry` từ builder để tích hợp Micrometer. Không đưa nội dung Document, vector đầy đủ, API key hoặc metadata nhạy cảm vào metric label vì chúng có thể làm tăng cardinality và rò rỉ dữ liệu.

Theo dõi tối thiểu:

| Chỉ số | Ý nghĩa |
|---|---|
| Add/upsert count và latency | Tốc độ ingestion và lỗi ghi |
| Query count và latency | Hiệu năng retrieval |
| Delete count và latency | Chi phí xóa và cleanup |
| Batch size | Hiệu quả batching |
| Embedding latency | Chi phí và độ trễ tạo vector |
| Backend error rate | Sự cố SDK/service |
| Filter usage/error | Truy vấn filter không tương thích |
| Index/document count | Độ đầy đủ của dữ liệu |
| Dimension mismatch | Lỗi model/index không tương thích |

Batching phải tôn trọng cả giới hạn embedding provider và giới hạn ghi của backend. Nếu một batch quá lớn, chia batch nhưng giữ mapping Document/vector và có cơ chế nhận diện phần đã ghi thành công.

## 19. Phiên bản, tương thích và công bố capability

Spring AI có thể thay đổi API, module và starter giữa các phiên bản. Khi phát hành adapter, cần ghi rõ:

- Phiên bản Spring AI đã compile và kiểm thử.
- Phiên bản Spring Boot/JDK tối thiểu.
- Phiên bản server hoặc cloud service tối thiểu.
- Artifact adapter và starter.
- Tính năng được hỗ trợ và chưa hỗ trợ.
- Giới hạn dimensions, metric, metadata và ID.
- Cách tạo schema/index và yêu cầu quyền.
- Cách nâng cấp, migration và rollback.

Capability matrix nên có trạng thái cụ thể như `SUPPORTED`, `UNSUPPORTED`, `PARTIAL` hoặc `NATIVE_ONLY`, kèm điều kiện phiên bản. Ví dụ:

| Capability | Trạng thái | Điều kiện |
|---|---|---|
| add | SUPPORTED | EmbeddingModel tạo vector và backend ghi batch |
| similarity search | SUPPORTED | HNSW index đã được tạo |
| metadata filter | PARTIAL | Chỉ hỗ trợ EQ, IN và AND |
| delete by filter | UNSUPPORTED | Backend chỉ xóa theo ID |
| upsert | SUPPORTED | Stable ID và replace-by-ID |
| query embedding search | SUPPORTED | Vector có đúng dimensions |
| hybrid search | NATIVE_ONLY | Dùng native client |
| named vectors | UNSUPPORTED | Adapter chỉ ánh xạ một vector |

Bảng này chỉ minh họa cách công bố; capability thật phải lấy từ test và tài liệu backend. Không biến `PARTIAL` thành `SUPPORTED` chỉ vì một trường hợp đơn giản chạy được.

## 20. Các lỗi thường gặp khi bổ sung VectorStore

**Triển khai API nhưng bỏ qua semantics.** Method có thể chạy nhưng ID trùng, threshold hoặc delete không tương đương. Viết contract test cho từng thao tác.

**Nhầm upsert với add.** `add` có thể tạo embedding và hành vi ID trùng tùy backend; `upsert` nhận vector có sẵn và replace-by-ID. Công bố rõ khả năng này.

**Bỏ qua query embedding search.** Backend có thể hỗ trợ search với vector có sẵn nhưng adapter chưa opt-in. Nếu không implement, để unsupported rõ ràng.

**Không kiểm tra dimensions trước khi ghi.** Một vector sai chiều có thể làm batch lỗi một phần hoặc lưu dữ liệu không thể tìm thấy. Kiểm tra toàn bộ batch trước khi write.

**Đảo chiều score và distance.** Kết quả gần nhất có thể bị xếp xuống cuối hoặc threshold sai. Chuẩn hóa score theo semantics Spring AI.

**Bỏ metadata filter không hỗ trợ.** Điều này có thể gây lộ dữ liệu tenant hoặc trả kết quả sai. Fail fast khi filter không thể chuyển đổi an toàn.

**Trả list rỗng khi backend lỗi.** Caller không phân biệt được không có kết quả với service down. Giữ exception và phân loại lỗi.

**Retry batch không idempotent.** Timeout có thể xảy ra sau khi server ghi. Dùng stable ID và upsert khi backend hỗ trợ.

**Công bố native feature như API chung.** Hybrid search, named vectors hoặc multi-tenancy có thể chỉ gọi được qua SDK riêng. Đánh dấu `NATIVE_ONLY`.

**Không kiểm thử schema hiện có.** Adapter hoạt động khi tạo collection mới nhưng lỗi khi kết nối collection production. Test cả hai đường.

## 21. Checklist trước khi công bố adapter mới

- [ ] Đã xác nhận backend và phiên bản server hỗ trợ vector search.
- [ ] Đã quyết định dùng adapter mới hay native repository.
- [ ] Đã định nghĩa capability matrix và điều kiện phiên bản.
- [ ] Đã map Document ID, text, metadata và vector đúng cách.
- [ ] Đã kiểm tra dimensions, model/version và distance metric.
- [ ] `add` và `similaritySearch` hoạt động với dữ liệu thật.
- [ ] Delete theo ID hoạt động và không xóa nhầm dữ liệu.
- [ ] Filter search/delete chỉ công bố khi converter và backend thực thi đúng.
- [ ] Upsert có stable ID, replace-by-ID và dimension validation nếu được hỗ trợ.
- [ ] Query-vector search được opt-in đúng nếu backend hỗ trợ.
- [ ] Native client được expose có chủ đích và giữ trong ranh giới adapter.
- [ ] Batch, timeout, retry và partial failure có semantics rõ.
- [ ] Observation và metric không chứa dữ liệu nhạy cảm.
- [ ] Có BaseVectorStoreTests và test kit upsert phù hợp.
- [ ] Có integration test cho schema mới và schema đã tồn tại.
- [ ] Starter không tạo bean trùng hoặc tự chạy DDL ngoài ý muốn.
- [ ] Tài liệu nêu rõ capability được hỗ trợ, một phần, không hỗ trợ và native-only.
- [ ] Có hướng dẫn nâng cấp, migration và rollback.

Bổ sung một `VectorStore` mới là xây một adapter có hợp đồng dữ liệu và semantics ổn định, không chỉ là bọc vài lệnh SDK. Hãy dùng `VectorStoreRetriever` cho thành phần chỉ đọc, `AbstractObservationVectorStore` khi cần nền tảng observation và các hook chuẩn, rồi opt-in riêng cho upsert hoặc query-vector search khi backend thực sự hỗ trợ. Capability matrix, contract tests và tài liệu theo phiên bản giúp ứng dụng biết chính xác có thể dùng tính năng nào, tránh giả định sai và giữ luồng `EmbeddingModel`/`VectorStore` ổn định khi mở rộng kho dữ liệu.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — VectorStore API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html)
- [Spring AI 2.1.0 — VectorStoreRetriever and SearchRequest](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/vector-store/index.html)
- [Spring AI 2.1.0 — AbstractObservationVectorStore](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/observation/AbstractObservationVectorStore.html)
- [Spring AI 2.1.0 — AbstractVectorStoreBuilder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/AbstractVectorStoreBuilder.html)
- [Spring AI 2.1.0 — EmbeddingModel API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/EmbeddingModel.html)
- [Spring AI 2.1.0 — FilterExpressionConverter](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/filter/FilterExpressionConverter.html)
- [Spring AI 2.1.0 — VectorStore Test Support](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/test/vectorstore/package-summary.html)
- [Spring AI 2.1.0 — BaseVectorStoreTests](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/test/vectorstore/BaseVectorStoreTests.html)
- [Spring AI 2.1.0 — AbstractVectorStoreUpsertTests](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/test/vectorstore/AbstractVectorStoreUpsertTests.html)
- [Spring AI 2.1.0 GA — Release Notes](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/)
