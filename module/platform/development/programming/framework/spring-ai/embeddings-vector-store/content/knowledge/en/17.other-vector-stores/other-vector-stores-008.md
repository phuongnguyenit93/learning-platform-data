# Khả năng tích hợp cơ sở dữ liệu SQL và dịch vụ đám mây theo phiên bản Spring AI

Spring AI cung cấp abstraction `VectorStore` để ứng dụng ghi Document, tìm kiếm theo độ tương đồng và xóa dữ liệu mà không phải gọi trực tiếp API của từng nhà cung cấp. Tuy nhiên, khả năng của các adapter không hoàn toàn giống nhau. Một cơ sở dữ liệu SQL có thể lưu vector ngay cạnh dữ liệu nghiệp vụ; một dịch vụ đám mây chuyên dụng có thể cung cấp index vector, bộ lọc và khả năng mở rộng riêng.

Khi chọn nơi lưu embedding, cần xem đồng thời ba yếu tố: phiên bản Spring AI, phiên bản hoặc loại dịch vụ dữ liệu, và những tính năng mà adapter thực sự hỗ trợ. Bài này tập trung vào các tích hợp SQL và dịch vụ đám mây trong Spring AI 2.1.0, đồng thời chỉ ra cách kiểm tra khác biệt khi dự án dùng phiên bản khác.

## 1. Spring AI kết nối với kho vector qua abstraction nào?

Spring AI tách việc tạo embedding khỏi việc lưu và truy xuất vector:

- `EmbeddingModel` biến văn bản thành vector.
- `Document` mang nội dung, định danh và metadata.
- `VectorStore` ghi, xóa và tìm kiếm Document trong backend.
- `SearchRequest` chứa query, topK, similarity threshold và metadata filter.

`VectorStoreRetriever` là interface chỉ đọc, phù hợp cho thành phần chỉ cần truy xuất. `VectorStore` mở rộng interface đó và bổ sung các thao tác thay đổi dữ liệu. Cách tách này giúp giới hạn quyền của từng service.

~~~mermaid
flowchart TD
    A["DocumentReader / nguồn nghiệp vụ"] --> B["Document + metadata"]
    B --> C["EmbeddingModel"]
    C --> D["VectorStore"]
    D --> E["SQL database hoặc cloud vector service"]
    F["Câu hỏi"] --> G["EmbeddingModel"]
    G --> H["SearchRequest"]
    H --> D
    D --> I["Danh sách Document liên quan"]
~~~

Ví dụ sử dụng API chung:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void index() {
        List<Document> documents = List.of(
                new Document(
                        "Hướng dẫn kết nối cơ sở dữ liệu",
                        Map.of("category", "database", "language", "vi")),
                new Document(
                        "Quy trình triển khai ứng dụng",
                        Map.of("category", "deployment", "language", "vi"))
        );

        vectorStore.add(documents);
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .filterExpression("language == 'vi'")
                .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

Đoạn code trên có thể dùng với nhiều adapter, nhưng dependency, cấu hình kết nối, schema/index, metric và khả năng filter vẫn phụ thuộc backend. API chung không có nghĩa mọi kho dữ liệu cung cấp cùng một tập tính năng.

## 2. Các nhóm tích hợp trong Spring AI 2.1.0

Tài liệu Spring AI 2.1.0 liệt kê nhiều implementation của `VectorStore`. Có thể chia theo cách triển khai:

| Nhóm | Ví dụ | Đặc điểm |
|---|---|---|
| Cơ sở dữ liệu quan hệ có vector | PostgreSQL/PGvector, MariaDB Vector, Oracle AI Vector Search | Dùng SQL, quản trị dữ liệu và quyền truy cập trong hệ sinh thái database |
| Cơ sở dữ liệu phân tán/NoSQL | Apache Cassandra, MongoDB Atlas, Redis | Lưu vector cùng mô hình dữ liệu riêng của từng hệ thống |
| Công cụ tìm kiếm | Elasticsearch, OpenSearch, Azure AI Search, Typesense | Có thể kết hợp vector với khả năng tìm kiếm văn bản hoặc bộ lọc |
| Dịch vụ vector chuyên dụng | Pinecone, Qdrant, Milvus, Weaviate | Tập trung vào index và truy xuất vector |
| Lưu trữ vector trên cloud | AWS S3 Vector Store | Dịch vụ quản lý vector trên vector bucket |
| Dùng thử | SimpleVectorStore | Phù hợp demo và kiểm thử; không thiết kế cho production |

Một số dịch vụ được cung cấp dưới dạng managed cloud service, nhưng vẫn có thể chạy self-hosted hoặc có nhiều mô hình triển khai. Ví dụ Redis có thể chạy tại chỗ hoặc Redis Cloud; OpenSearch có thể tự quản lý hoặc dùng dịch vụ được quản lý. Cần phân biệt adapter Spring AI với nơi triển khai backend.

Spring AI 2.1.0 còn ghi nhận Azure Cosmos DB như một tích hợp bên ngoài do nhóm Azure Cosmos DB duy trì. Không nên xem module bên ngoài là một phần của danh sách adapter lõi nếu chưa kiểm tra phiên bản và kênh hỗ trợ tương ứng.

## 3. Các cơ sở dữ liệu SQL có tích hợp vector

### PostgreSQL với pgvector

PGvector mở rộng PostgreSQL bằng kiểu dữ liệu vector, toán tử khoảng cách và các index phục vụ tìm kiếm gần đúng. Đây là lựa chọn phù hợp khi hệ thống đã dùng PostgreSQL và muốn giữ dữ liệu nghiệp vụ, metadata cùng vector trong một nền tảng.

Spring AI có PgVectorStore riêng. Chi tiết cài extension, schema, dimension, HNSW/IVFFlat và quyền database được trình bày trong các bài PGvector của module này.

Khi dùng PostgreSQL managed service, cần kiểm tra nhà cung cấp cho phép bật extension pgvector ở phiên bản database và region đang dùng hay không. Có PostgreSQL endpoint không đồng nghĩa extension vector luôn được bật sẵn.

### MariaDB Vector

MariaDB Vector có trong MariaDB 11.7 trở lên. Nó cung cấp kiểu vector và vector index, hỗ trợ cosine similarity và Euclidean distance. Spring AI 2.1.0 có starter:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-mariadb</artifactId>
</dependency>
~~~

Cấu hình cơ bản:

~~~yaml
spring:
  datasource:
    url: jdbc:mariadb://localhost/knowledge
    username: vector_app
    password: "@@DB_PASSWORD@@"
  ai:
    vectorstore:
      mariadb:
        initialize-schema: false
        dimensions: 1536
        distance-type: COSINE
~~~

`initialize-schema` mặc định là `false` trong tài liệu 2.1.0. Chỉ bật khi ứng dụng được phép tạo schema và môi trường cho phép thao tác đó. MariaDB Vector có thể chạy trong MariaDB Server, Docker và dịch vụ MariaDB SkySQL. Khi chọn managed service, kiểm tra phiên bản engine và vector feature có sẵn trong gói dịch vụ.

### Oracle Database AI Vector Search

Spring AI hỗ trợ Oracle Database 23ai (23.4 trở lên) thông qua `OracleVectorStore`. Adapter sử dụng khả năng AI Vector Search của Oracle, do đó có thể đặt vector cùng bảng và dữ liệu quan hệ hiện hữu.

Starter trong Spring AI 2.1.0:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-oracle</artifactId>
</dependency>
~~~

Ví dụ cấu hình:

~~~yaml
spring:
  datasource:
    url: jdbc:oracle:thin:@//localhost:1521/knowledge
    username: vector_app
    password: "@@DB_PASSWORD@@"
  ai:
    vectorstore:
      oracle:
        initialize-schema: false
        dimensions: 1536
        index-type: HNSW
        distance-type: COSINE
~~~

Oracle adapter cho phép lựa chọn index type như NONE, IVF và HNSW; metric có thể gồm COSINE, DOT, EUCLIDEAN, EUCLIDEAN_SQUARED và MANHATTAN. Tính năng cụ thể phụ thuộc phiên bản Oracle Database và cấu hình index.

### So sánh nhanh nhóm SQL

| Tiêu chí | PostgreSQL/PGvector | MariaDB Vector | Oracle AI Vector Search |
|---|---|---|---|
| Phiên bản nền tảng | PostgreSQL có pgvector tương thích | MariaDB 11.7+ | Oracle Database 23ai (23.4+) |
| Mô hình | Extension PostgreSQL | Vector type và vector index trong MariaDB | AI Vector Search tích hợp trong Oracle |
| Metric | Cosine, L2, inner product tùy cấu hình | Cosine, Euclidean | Cosine, dot, Euclidean và các metric được adapter hỗ trợ |
| Spring AI integration | PgVectorStore | MariaDBVectorStore | OracleVectorStore |
| Phù hợp khi | Đã chuẩn hóa vận hành trên PostgreSQL | Đã dùng MariaDB và muốn vector cùng database | Hệ thống doanh nghiệp đang dùng Oracle |
| Cần xác minh | Extension, operator class, dimensions, index | Engine version, schema, index và quyền | Database version, index type, dimensions và quyền |

Các phiên bản database trong bảng là yêu cầu nền tảng được nêu trong tài liệu adapter. Hãy đối chiếu ma trận tương thích chính thức của nhà cung cấp trước khi triển khai.

## 4. Cơ sở dữ liệu không phải SQL quan hệ nhưng có thể được quản lý như dịch vụ

Không phải backend nào có adapter VectorStore cũng là cơ sở dữ liệu quan hệ. Ví dụ Apache Cassandra là cơ sở dữ liệu phân tán kiểu wide-column, còn MongoDB Atlas là cơ sở dữ liệu document.

Apache Cassandra Vector Store của Spring AI yêu cầu Cassandra từ phiên bản 5.0-beta1 theo tài liệu hiện hành. Nó dùng JVector cho vector similarity search; dịch vụ Astra DB là một lựa chọn managed. Starter:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-cassandra</artifactId>
</dependency>
~~~

Cassandra phù hợp với hệ thống cần phân tán, khả năng chịu lỗi và mô hình dữ liệu wide-column. Không nên xếp Cassandra vào nhóm SQL relational chỉ vì ứng dụng truy cập nó qua một driver hoặc ngôn ngữ truy vấn dạng SQL-like.

MongoDB Atlas, Redis, Elasticsearch và OpenSearch cũng có thể được cung cấp dưới dạng cloud service. Khi so sánh, cần phân loại theo mô hình dữ liệu và khả năng truy vấn, không chỉ theo việc dịch vụ có endpoint trên cloud.

## 5. Các dịch vụ vector và tìm kiếm trên cloud

### Azure AI Search

Azure AI Search là dịch vụ tìm kiếm được quản lý trên Azure, hỗ trợ vector search cùng các khả năng tìm kiếm khác. Spring AI cung cấp `AzureVectorStore`.

Adapter cần endpoint và thông tin xác thực của Azure AI Search. Azure OpenAI có thể được dùng để tạo embedding, nhưng không bắt buộc phải dùng cùng nhà cung cấp: có thể cấu hình một `EmbeddingModel` tương thích khác.

Tài liệu Spring AI 2.1.0 sử dụng module `spring-ai-azure-store` cho Azure Vector Store. Các starter cho model embedding được khai báo riêng. Khi dùng metadata filter, phải đăng ký rõ tên và kiểu của những metadata field có thể lọc; thêm field mới có thể cần cập nhật hoặc nạp lại document.

Một cấu hình rút gọn:

~~~yaml
spring:
  ai:
    vectorstore:
      azure:
        url: "@@AZURE_SEARCH_ENDPOINT@@"
        api-key: "@@AZURE_SEARCH_KEY@@"
        initialize-schema: false
        index-name: knowledge-index
~~~

Có thể dùng keyless authentication nếu cấu hình identity và quyền Azure phù hợp. Trong production, ưu tiên managed identity hoặc cơ chế xác thực được tổ chức phê duyệt thay vì lưu admin key trong file cấu hình.

### AWS S3 Vector Store

AWS S3 Vector Store cung cấp vector bucket và vector index dưới dạng dịch vụ lưu trữ vector serverless. Spring AI 2.1.0 có starter:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-s3</artifactId>
</dependency>
~~~

Adapter cần một `S3VectorsClient` được cấu hình với region và credentials phù hợp. Các thuộc tính chính gồm tên vector bucket và index. API chung cho phép thêm Document và similarity search; metadata filter được chuyển thành filter document của AWS SDK.

Có một khác biệt vận hành cần chú ý: filter-based deletion trong S3 Vector Store không có server-side filter-delete. Adapter liệt kê vector theo trang (500 vector mỗi trang theo tài liệu hiện tại) rồi đánh giá filter ở phía client. Vì vậy, thao tác xóa theo filter có chi phí tỷ lệ với tổng số vector trong index, không chỉ số bản ghi khớp điều kiện. Với index lớn, cần cân nhắc xóa theo ID hoặc quy trình native phù hợp.

### Các lựa chọn cloud khác

| Dịch vụ | Mô hình | Khi nên cân nhắc |
|---|---|---|
| Pinecone | Dịch vụ vector database được quản lý | Muốn dùng dịch vụ chuyên vector mà không vận hành cluster |
| MongoDB Atlas Vector Search | Document database managed | Dữ liệu nghiệp vụ đã ở MongoDB và cần vector search cùng document |
| Redis Cloud | Dịch vụ Redis managed | Cần kết hợp vector, cấu trúc dữ liệu và cache |
| OpenSearch Service | Search engine managed | Cần kết hợp lexical search, vector search và khả năng truy vấn search |
| Elasticsearch Cloud | Search engine managed | Hệ thống đã dùng Elasticsearch và muốn bổ sung vector retrieval |
| Astra DB | Cassandra managed service | Muốn mô hình phân tán Cassandra mà không tự vận hành cluster |

Việc có adapter không có nghĩa mọi tính năng của dịch vụ đều được phơi bày qua `VectorStore`. Cần xem tài liệu tích hợp của đúng phiên bản Spring AI và API native của nhà cung cấp.

## 6. Phiên bản Spring AI quyết định dependency và hành vi tích hợp

Spring AI thay đổi module, starter và auto-configuration qua các phiên bản. Vì vậy, không nên lấy dependency từ bài hướng dẫn cũ rồi kết hợp với BOM mới.

Với Spring AI 2.1.0, một số starter đang dùng tên dạng:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-mariadb</artifactId>
</dependency>
~~~

Các tên tương ứng có thể gồm `spring-ai-starter-vector-store-oracle`, `spring-ai-starter-vector-store-pgvector`, `spring-ai-starter-vector-store-s3` và `spring-ai-starter-vector-store-cassandra`. Riêng tài liệu Azure hiện nêu module `spring-ai-azure-store`. Hãy dùng đúng artifact ghi trong tài liệu của adapter ở phiên bản dự án.

Quản lý dependency bằng Spring AI BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>@@SPRING_AI_VERSION@@</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Sau đó khai báo starter tương ứng mà không tự đặt phiên bản riêng nếu BOM đã quản lý nó. Trước khi nâng cấp, kiểm tra:

1. Tên artifact có thay đổi giữa phiên bản cũ và mới hay không.
2. Auto-configuration class và property prefix có thay đổi hay không.
3. Constructor, builder và API native client có thay đổi hay không.
4. Mặc định schema/index initialization có thay đổi hay không.
5. Metadata filter, upsert và search bằng vector đầu vào có được hỗ trợ ở adapter mới hay không.
6. Phiên bản server hoặc dịch vụ cloud tối thiểu có thay đổi hay không.

Spring AI 2.1.0 chuyển nhiều integration sang starter mới và yêu cầu opt-in cho một số thao tác khởi tạo schema. Không sao chép cấu hình `initialize-schema=true` từ ví dụ cũ sang production mà chưa đánh giá quyền DDL và vòng đời migration.

## 7. API chung không bảo đảm tính năng tương đương

Các thao tác cơ bản thường gặp:

| Khả năng | Ý nghĩa | Cần kiểm tra ở adapter |
|---|---|---|
| `add` | Tạo embedding và thêm Document | Batch size, ID, xử lý ghi trùng |
| `upsert` | Ghi vector do ứng dụng cung cấp và thay bản ghi cùng ID nếu được hỗ trợ | Backend có hỗ trợ, ID format và semantics |
| `similaritySearch` | Tìm kiếm bằng query text | Metric, topK, threshold và cách trả score |
| Search bằng query embedding | Dùng vector đã tạo sẵn | Chỉ một số adapter hỗ trợ |
| Metadata filter | Lọc theo thuộc tính Document | Kiểu dữ liệu, toán tử và cách chuyển filter |
| Delete by ID | Xóa theo danh sách ID | Giới hạn batch, semantics xóa |
| Delete by filter | Xóa theo biểu thức metadata | Server-side hay client-side, hiệu năng |
| Native client | Truy cập API gốc của backend | Kiểu client và thao tác riêng có thể dùng |

`VectorStore` có phương thức `getNativeClient()` trả về `Optional`. Adapter có thể cung cấp client gốc để ứng dụng sử dụng tính năng chưa được biểu diễn trong abstraction chung. Nếu cần native API, nên đóng gói nó trong một repository hoặc adapter riêng thay vì để mã nghiệp vụ phụ thuộc trực tiếp vào nhiều SDK.

Không nên giả định một method được định nghĩa trong interface sẽ có cùng semantics trên mọi backend. Ví dụ filter-delete có thể chạy ở server trên một database nhưng phải duyệt dữ liệu phía client trên dịch vụ khác.

## 8. Lựa chọn SQL database hay dịch vụ vector cloud?

| Tiêu chí | SQL database có vector | Dịch vụ vector/search cloud |
|---|---|---|
| Dữ liệu nghiệp vụ | Dễ đặt gần bảng quan hệ hiện có | Thường cần đồng bộ từ nguồn dữ liệu chính |
| Vận hành | Tận dụng DBA, backup, monitoring SQL sẵn có | Nhà cung cấp quản lý một phần hạ tầng |
| Mở rộng | Phụ thuộc khả năng mở rộng database và index | Thường có cơ chế mở rộng chuyên cho dịch vụ |
| Truy vấn kết hợp | Có thể kết hợp SQL, join và filter theo database | Phụ thuộc API tìm kiếm và metadata filter |
| Độ trễ | Có lợi khi ứng dụng và database cùng mạng | Phụ thuộc region, network và service tier |
| Chi phí | Tính theo database, storage, compute và index | Tính theo storage, query, capacity hoặc request |
| Khóa nhà cung cấp | Phụ thuộc extension và dialect SQL | Phụ thuộc API, schema/index và dịch vụ |
| Phù hợp | Đã có SQL platform và muốn giảm số hệ thống | Cần managed vector search hoặc scale độc lập |

Có thể ưu tiên SQL database khi dữ liệu nghiệp vụ vốn nằm trong SQL, cần transaction/backup thống nhất và quy mô vector phù hợp năng lực database. Dịch vụ cloud chuyên vector phù hợp khi muốn tách tải retrieval khỏi hệ thống giao dịch, cần khả năng mở rộng riêng hoặc muốn dùng tính năng tìm kiếm của nhà cung cấp.

Không nên quyết định chỉ theo số chiều hoặc số lượng vector. Cần benchmark trên dữ liệu thực với cùng embedding model, chunking, metadata, topK và truy vấn.

## 9. Quy trình kiểm tra một tích hợp theo phiên bản

Trước khi chọn adapter, hãy kiểm tra theo thứ tự:

1. **Chốt phiên bản Spring AI và Spring Boot.** Dùng BOM tương thích và tài liệu đúng nhánh phiên bản.
2. **Kiểm tra nền tảng dữ liệu.** Xác định phiên bản database, extension, cluster hoặc cloud service tier.
3. **Kiểm tra artifact.** Xác định module thuần, starter auto-configuration và driver cần thiết.
4. **Kiểm tra schema/index.** Xác định ai tạo, cấu hình dimensions, metric và index type.
5. **Kiểm tra xác thực.** Dùng secret manager, IAM hoặc cơ chế identity của nhà cung cấp.
6. **Kiểm tra API cần dùng.** Đối chiếu add, upsert, search, filter, delete và native client.
7. **Kiểm thử hợp đồng.** Chạy cùng bộ test trên backend dự kiến, gồm ghi, tìm kiếm, filter và xóa.
8. **Đo hiệu năng và chi phí.** Đo latency p95, Recall@k, throughput, storage, network và chi phí truy vấn.
9. **Lập kế hoạch chuyển đổi.** Có cách export/re-embed/reindex, xác minh dữ liệu và quay lại khi thay backend.

Một integration test nhỏ nên xác minh rằng vector có đúng số chiều, metadata được giữ, filter không trả dữ liệu ngoài phạm vi và kết quả tìm kiếm có thể truy về Document nguồn.

## 10. Những giới hạn cần nhận diện

**MySQL hoặc SQL Server không tự động có adapter chỉ vì dùng SQL.** Danh sách VectorStore của Spring AI 2.1.0 có các tích hợp PostgreSQL/PGvector, MariaDB và Oracle, nhưng không liệt kê một adapter lõi riêng cho MySQL hoặc SQL Server. Nếu tổ chức chọn các nền tảng đó, cần kiểm tra tính năng vector native của phiên bản database và cân nhắc tự triển khai `VectorStore` hoặc dùng một backend có adapter được hỗ trợ.

**MariaDB và MySQL không phải cùng một sản phẩm.** Việc Spring AI hỗ trợ MariaDB Vector không chứng minh một phiên bản MySQL bất kỳ có cùng kiểu vector, index hay driver behavior.

**Azure AI Search yêu cầu đăng ký metadata filterable field.** Một key trong metadata chưa chắc có thể lọc ngay nếu field đó chưa được khai báo đúng kiểu trong index.

**Cloud service có giới hạn theo region và tier.** Tính năng vector, dimensions, index type, quota, SLA và giá có thể khác nhau theo region hoặc gói dịch vụ.

**Dịch vụ managed không loại bỏ trách nhiệm bảo mật.** Ứng dụng vẫn phải giới hạn IAM, quản lý secret, mã hóa kết nối, phân vùng tenant và kiểm soát dữ liệu gửi tới dịch vụ.

**SimpleVectorStore không dành cho production.** Đây là implementation đơn giản cho thử nghiệm hoặc minh họa; không dùng nó làm bằng chứng rằng hệ thống đã sẵn sàng cho tải production.

## 11. Checklist lựa chọn và triển khai

- [ ] Đã chốt phiên bản Spring AI và Spring Boot tương thích.
- [ ] Dependency/starter lấy từ tài liệu đúng phiên bản và được quản lý bằng BOM.
- [ ] Đã xác nhận phiên bản tối thiểu của database hoặc cloud service.
- [ ] Đã xác định model embedding, dimensions, metric và query/document compatibility.
- [ ] Đã kiểm tra schema/index initialization và quyền tạo đối tượng.
- [ ] Đã kiểm tra khả năng add, upsert, similarity search, filter và delete.
- [ ] Đã kiểm tra filter operator và kiểu metadata được hỗ trợ.
- [ ] Đã xác định khi nào cần native client hoặc custom adapter.
- [ ] Credentials được quản lý bằng secret manager/IAM và không commit vào source.
- [ ] Có tenant isolation và filter phía server cho mọi đường truy xuất.
- [ ] Đã benchmark latency, recall, throughput, storage và chi phí.
- [ ] Có chiến lược backup, reindex, migration và rollback.
- [ ] Không dùng SimpleVectorStore làm kho production.

Spring AI giúp ứng dụng chuyển đổi giữa nhiều SQL database và dịch vụ vector cloud thông qua `VectorStore`, nhưng mỗi adapter vẫn mang theo yêu cầu phiên bản và giới hạn riêng. Chọn đúng tích hợp cần bắt đầu từ phiên bản Spring AI, kiểm tra khả năng thật của database/service, rồi xác minh các thao tác mà ứng dụng cần. Khi abstraction chung không đủ, hãy dùng native client qua một lớp tích hợp có ranh giới rõ ràng để giữ phần còn lại của ứng dụng ổn định.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.1.0 — MariaDB Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/mariadb.html)
- [Spring AI 2.1.0 — Oracle AI Vector Search](https://docs.spring.io/spring-ai/reference/api/vectordbs/oracle.html)
- [Spring AI 2.1.0 — Azure AI Search](https://docs.spring.io/spring-ai/reference/api/vectordbs/azure.html)
- [Spring AI 2.1.0 — AWS S3 Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/s3-vector-store.html)
- [Spring AI 2.1.0 — Apache Cassandra Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/apache-cassandra.html)
- [Spring AI — Modules and Starters](https://docs.spring.io/spring-ai/reference/reference/modules.html)
