# Cấu hình MilvusVectorStore và các thành phần kết nối

**MilvusVectorStore** là adapter của Spring AI kết nối abstraction **VectorStore** với Milvus. Adapter nhận **Document**, dùng **EmbeddingModel** để tạo vector, lưu nội dung cùng metadata vào collection và thực hiện tìm kiếm tương đồng khi ứng dụng gửi câu hỏi. Để tích hợp đúng, cần chuẩn bị Milvus server, thông tin kết nối, database/collection, dimension, metric và index phù hợp với model embeddings.

Spring AI cung cấp hai cách cấu hình chính: dùng Spring Boot auto-configuration với starter **spring-ai-starter-vector-store-milvus**, hoặc tự tạo **MilvusServiceClient** rồi truyền vào builder của **MilvusVectorStore**. Trong cả hai cách, ứng dụng vẫn làm việc với **VectorStore** cho các thao tác phổ biến như thêm Document và similarity search. Khi cần tính năng đặc thù của Milvus, adapter còn cho phép truy cập native client hoặc dùng **MilvusSearchRequest**.

## 1. Kiến trúc kết nối

Milvus là vector database có thể triển khai dạng Standalone hoặc Cluster. Ứng dụng Java kết nối tới Milvus qua client SDK. Trong Spring AI, MilvusVectorStore quản lý việc chuyển đổi giữa Document, embedding và cấu trúc dữ liệu Milvus.

~~~mermaid
flowchart TD
    A["Tài liệu nguồn"] --> B["Chunking"]
    B --> C["Document + metadata"]
    C --> D["EmbeddingModel"]
    D --> E["Vector embeddings"]
    C --> F["MilvusVectorStore"]
    E --> F
    F --> G["Milvus Java client"]
    G --> H["Milvus database"]
    H --> I["Collection / Partition"]
    I --> J["Vector index + scalar fields"]
    Q["Câu hỏi"] --> M["EmbeddingModel"]
    M --> V["Query vector"]
    V --> F
    F --> J
    J --> R["Document gần nhất"]
~~~

Các thành phần đảm nhiệm những vai trò khác nhau:

| Thành phần | Vai trò |
|---|---|
| EmbeddingModel | Tạo vector cho nội dung Document và câu hỏi |
| MilvusServiceClient | Kết nối tới Milvus và gửi thao tác qua SDK |
| MilvusVectorStore | Chuyển API VectorStore thành thao tác insert, search và delete trên Milvus |
| Database | Nhóm các collection trong một phạm vi quản lý |
| Collection | Chứa schema và các entity gồm ID, nội dung, metadata, vector |
| Partition | Chia collection thành các vùng dữ liệu để giới hạn thao tác |
| Vector index | Tăng tốc tìm kiếm lân cận theo metric |
| Metadata filter | Lọc entity theo thuộc tính như tenant, source, loại tài liệu hoặc trạng thái |

Spring AI xử lý phần tích hợp ứng dụng. Milvus server vẫn cần được triển khai, xác thực, cấp tài nguyên và quản lý vòng đời database/collection ở phía hạ tầng.

## 2. Chuẩn bị Milvus và thông tin kết nối

### 2.1. Chọn cách triển khai

Milvus có thể chạy dưới dạng:

- **Standalone:** phù hợp cho phát triển, thử nghiệm và hệ thống có quy mô vừa phải.
- **Cluster:** phù hợp khi cần mở rộng và phân tách các thành phần phục vụ dữ liệu, truy vấn và điều phối.
- **Dịch vụ tương thích Milvus:** có thể là dịch vụ managed, với endpoint và thông tin xác thực do nhà cung cấp cấp.

Ứng dụng Spring cần biết endpoint mà client có thể truy cập. Với triển khai local phổ biến, Milvus proxy dùng cổng 19530; môi trường thực tế có thể dùng hostname, cổng hoặc URI khác.

### 2.2. Các thông tin cần có

Trước khi cấu hình Spring AI, chuẩn bị:

| Thông tin | Ví dụ minh họa | Mục đích |
|---|---|---|
| URI hoặc host/port | http://localhost:19530 | Địa chỉ Milvus proxy |
| Username | app_user | Tài khoản kết nối nếu bật authentication |
| Password hoặc token | Lấy từ secret manager | Xác thực client |
| Database | default | Database chứa collection |
| Collection | knowledge_chunks | Nơi lưu Document |
| Embedding dimension | 1536 | Số chiều vector của model |
| Metric | COSINE | Cách đo độ tương đồng |
| Index type | IVF_FLAT | Cấu trúc tăng tốc tìm kiếm |

Không dùng tài khoản quản trị mặc định trong production. Nên tạo user/service account riêng cho ứng dụng, cấp đúng quyền cần thiết và lưu credential trong secret manager hoặc biến môi trường.

### 2.3. Kiểm tra kết nối trước khi nạp dữ liệu

Milvus client giao tiếp với server qua gRPC. Cần bảo đảm:

- DNS và route mạng từ ứng dụng tới endpoint Milvus hoạt động.
- Cổng proxy được mở đúng trong firewall, network policy hoặc service mesh.
- URI dùng đúng scheme và endpoint do nhà cung cấp công bố.
- Credential có quyền truy cập database/collection.
- TLS được cấu hình nếu kết nối đi qua mạng không tin cậy hoặc dịch vụ yêu cầu TLS.
- Timeout kết nối và RPC phù hợp với độ trễ mạng.

Kết nối thành công chưa chứng minh collection đã tồn tại hoặc sẵn sàng tìm kiếm. Cần kiểm tra riêng trạng thái database, collection, schema và index.

## 3. Chọn đúng dependency Spring AI

Với Spring Boot auto-configuration trong Spring AI 2.1.0, dùng starter:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-milvus</artifactId>
</dependency>
~~~

Hoặc với Gradle:

~~~groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-vector-store-milvus'
}
~~~

Quản lý phiên bản Spring AI bằng BOM tương ứng với phiên bản Spring Boot và các starter đang dùng. Ứng dụng cũng cần một implementation của EmbeddingModel, ví dụ từ provider embeddings mà dự án đã chọn.

Nếu tự cấu hình MilvusVectorStore mà không dùng auto-configuration, artifact tích hợp là:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-milvus-store</artifactId>
</dependency>
~~~

Không thêm thủ công một phiên bản Milvus SDK tùy ý khi starter đã quản lý dependency tương thích. Nếu cần override SDK, hãy kiểm tra dependency tree và xác nhận phiên bản đó tương thích với adapter Spring AI đang sử dụng.

## 4. Cấu hình bằng Spring Boot application.yml

### 4.1. Cấu hình cơ bản

Ví dụ cấu hình một Milvus instance local, database default, collection knowledge_chunks, vector 1.536 chiều và metric cosine:

~~~yaml
spring:
  ai:
    vectorstore:
      milvus:
        client:
          host: ${MILVUS_HOST:localhost}
          port: ${MILVUS_PORT:19530}
          username: ${MILVUS_USERNAME:root}
          password: ${MILVUS_PASSWORD}
        database-name: default
        collection-name: knowledge_chunks
        embedding-dimension: 1536
        index-type: IVF_FLAT
        metric-type: COSINE
        index-parameters: '{"nlist":1024}'
        initialize-schema: true
~~~

Các giá trị cấu hình được lấy từ biến môi trường. Trong production, password và các credential cần được cấp từ secret manager thay vì ghi trực tiếp vào file được commit.

Trong ví dụ, 1536 chỉ là giá trị minh họa. Dimension phải khớp với số chiều thực tế do EmbeddingModel trả về. Nếu model tạo vector 768 chiều hoặc một kích thước khác, phải cấu hình đúng kích thước đó và schema collection tương ứng.

initialize-schema mặc định là false trong Spring AI hiện hành. Chỉ bật true khi muốn adapter tự khởi tạo schema cần thiết và môi trường cho phép ứng dụng thực hiện thao tác đó. Với production, nên quản lý schema như một migration riêng để tránh nhiều instance cùng khởi tạo hoặc thay đổi cấu trúc collection ngoài kế hoạch.

### 4.2. URI và TLS

Nếu Milvus được cung cấp qua URI hoặc cần TLS, có thể dùng các thuộc tính client tương ứng:

~~~yaml
spring:
  ai:
    vectorstore:
      milvus:
        client:
          uri: ${MILVUS_URI}
          token: ${MILVUS_TOKEN}
          secure: true
          connect-timeout-ms: 10000
          keep-alive-time-ms: 55000
          keep-alive-timeout-ms: 20000
~~~

Khi dùng URI, không đồng thời cấu hình host/port theo cách mâu thuẫn. Chọn đúng kiểu credential mà Milvus instance yêu cầu: username/password hoặc token. Các đường dẫn chứng thư TLS chỉ cần thiết khi môi trường triển khai sử dụng xác thực TLS một chiều hoặc hai chiều.

Không commit password, token hoặc private key vào repository. Trong môi trường production, dùng secret injection từ nền tảng triển khai; không ghi credential vào log khi xử lý lỗi kết nối.

### 4.3. Các thuộc tính quan trọng

| Property | Ý nghĩa | Mặc định tham khảo |
|---|---|---|
| database-name | Database Milvus | default |
| collection-name | Collection lưu vector | vector_store |
| partition-name | Partition đã tồn tại dùng cho insert, delete và search | Không đặt |
| initialize-schema | Cho phép adapter khởi tạo schema | false |
| embedding-dimension | Dimension của vector | 1536 |
| index-type | Loại vector index | IVF_FLAT |
| metric-type | Metric tính tương đồng | COSINE |
| index-parameters | Tham số tạo index dạng JSON | {"nlist":1024} |
| id-field-name | Tên trường ID | doc_id |
| auto-id | Dùng ID do Milvus sinh | false |
| content-field-name | Tên trường nội dung | content |
| metadata-field-name | Tên trường metadata | metadata |
| embedding-field-name | Tên trường vector | embedding |

Các thuộc tính client thường dùng gồm host, port, uri, username, password, token, secure, timeout kết nối, keep-alive và các đường dẫn chứng thư TLS. Hãy kiểm tra cấu hình của đúng phiên bản Spring AI đang dùng trước khi override giá trị mặc định.

## 5. Cấu hình thủ công với MilvusServiceClient

Khi cần kiểm soát rõ cách tạo client hoặc không dùng Spring Boot auto-configuration, có thể tạo MilvusServiceClient rồi truyền vào builder.

### 5.1. Tạo client

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import io.milvus.client.MilvusServiceClient;
import io.milvus.param.ConnectParam;

@Configuration
public class MilvusClientConfiguration {

    @Bean
    MilvusServiceClient milvusServiceClient() {
        String uri = System.getenv("MILVUS_URI");
        String username = System.getenv("MILVUS_USERNAME");
        String password = System.getenv("MILVUS_PASSWORD");

        ConnectParam connectParam = ConnectParam.newBuilder()
                .withUri(uri)
                .withAuthorization(username, password)
                .build();

        return new MilvusServiceClient(connectParam);
    }
}
~~~

Đây là cách cấu hình cho adapter Spring AI hiện hành sử dụng MilvusServiceClient. Nếu môi trường không bật authentication, cấu hình client theo endpoint được cung cấp và bỏ phần authorization. Không giữ credential mặc định trong mã nguồn.

### 5.2. Tạo MilvusVectorStore bằng builder

~~~java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.embedding.TokenCountBatchingStrategy;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.milvus.MilvusVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import io.milvus.client.MilvusServiceClient;
import io.milvus.param.IndexType;
import io.milvus.param.MetricType;

@Configuration
public class MilvusVectorStoreConfiguration {

    @Bean
    VectorStore vectorStore(
            MilvusServiceClient milvusServiceClient,
            EmbeddingModel embeddingModel
    ) {
        return MilvusVectorStore.builder(milvusServiceClient, embeddingModel)
                .databaseName("default")
                .collectionName("knowledge_chunks")
                .embeddingDimension(1536)
                .indexType(IndexType.IVF_FLAT)
                .metricType(MetricType.COSINE)
                .indexParameters("{\"nlist\":1024}")
                .batchingStrategy(new TokenCountBatchingStrategy())
                .initializeSchema(true)
                .build();
    }
}
~~~

TokenCountBatchingStrategy giúp chia danh sách Document thành các batch theo số token trước khi embedding. Có thể chọn batching strategy khác nếu ứng dụng cần giới hạn theo số bản ghi hoặc kích thước request. Dimension, index type, metric và index parameters phải khớp với schema collection đã được tạo.

Builder còn cho phép cấu hình partitionName, autoId, tên các field ID/content/metadata/embedding và observation registry. Chỉ cấu hình partition khi partition đó đã tồn tại và ứng dụng muốn giới hạn thao tác trong partition ấy.

## 6. MilvusClientV2 và MilvusServiceClient

Milvus Java SDK hiện có API V2 MilvusClientV2, trong khi builder MilvusVectorStore của Spring AI 2.1.0 nhận MilvusServiceClient từ API client mà adapter đang sử dụng.

Hai kiểu client này thuộc hai API khác nhau:

| Client | Đặc điểm | Dùng trong trường hợp |
|---|---|---|
| MilvusServiceClient | Client mà MilvusVectorStore.builder(...) hiện hành nhận trực tiếp | Tích hợp qua Spring AI MilvusVectorStore |
| MilvusClientV2 | API V2 hiện hành của Milvus Java SDK | Tích hợp trực tiếp bằng native Milvus SDK V2 |

Không truyền MilvusClientV2 vào builder yêu cầu MilvusServiceClient; hai kiểu không thay thế trực tiếp cho nhau. Nếu dự án cần tính năng chỉ có trong SDK V2, có thể xây dựng adapter riêng dùng MilvusClientV2, hoặc kiểm tra một phiên bản Spring AI mới hơn có hỗ trợ client đó hay chưa. Tránh ép kiểu hoặc thêm cả hai client mà không có lý do rõ ràng.

## 7. Collection, schema và vector index

### 7.1. Database và collection

Database là vùng chứa các collection. Collection tương tự một bảng có schema, bao gồm các trường như:

- Primary key / Document ID.
- Nội dung văn bản.
- Metadata.
- Vector embedding.

Theo cấu hình mặc định của Spring AI MilvusVectorStore, các field logic thường dùng tên doc_id, content, metadata và embedding. Có thể thay đổi tên field bằng các builder properties tương ứng, nhưng schema đã có phải khớp với cấu hình adapter.

### 7.2. Dimension

Dimension của vector field phải khớp với output của EmbeddingModel. Ví dụ model tạo 1.536 chiều thì field vector trong collection cần khai báo đúng 1.536 chiều.

Không trộn vector từ hai model có dimension hoặc không gian biểu diễn khác nhau trong cùng một vector field. Nếu đổi model hoặc dimension, cần đánh giá tạo collection/index mới, re-embedding và chuyển traffic theo kế hoạch.

### 7.3. Metric

MilvusVectorStore hỗ trợ các metric COSINE, L2 và IP:

| Metric | Ý nghĩa | Lưu ý |
|---|---|---|
| COSINE | Đo cosine giữa hai vector | Thường phù hợp với semantic embeddings khi model khuyến nghị cosine |
| L2 | Khoảng cách Euclidean | Giá trị distance nhỏ hơn biểu thị vector gần hơn |
| IP | Inner product | Cần nhất quán với cách model tạo và chuẩn hóa vector |

Metric phải nhất quán giữa index và truy vấn. Không so sánh score từ hai metric khác nhau như thể chúng cùng thang đo.

### 7.4. Index type và index parameters

Milvus hỗ trợ nhiều loại vector index. Với cấu hình mặc định của adapter hiện hành, IVF_FLAT là lựa chọn mặc định và indexParameters có JSON mặc định {"nlist":1024}.

nlist là số cụm được tạo trong IVF index. Khi tìm kiếm, tham số nprobe xác định số cụm được dò. nlist thuộc cấu hình xây dựng index; nprobe thuộc tham số truy vấn.

Chọn index type theo quy mô dữ liệu, yêu cầu recall, latency và bộ nhớ. Một số loại index có tham số riêng; không dùng JSON tham số của IVF_FLAT cho HNSW hoặc một loại index khác nếu không đúng tài liệu Milvus.

## 8. Tạo schema và quản lý collection

### 8.1. Tự khởi tạo schema

Có thể bật:

~~~yaml
spring:
  ai:
    vectorstore:
      milvus:
        initialize-schema: true
~~~

Hoặc gọi initializeSchema(true) trên builder. Trong Spring AI hiện hành, schema initialization không tự bật mặc định. Khi bật, adapter có thể tạo cấu trúc cần thiết cho collection nếu điều kiện triển khai cho phép.

### 8.2. Quản lý schema trong production

Với production, nên quyết định rõ ai chịu trách nhiệm tạo database, collection, field và index:

- Nếu ứng dụng tự khởi tạo, chỉ bật trên một quy trình provisioning có kiểm soát.
- Nếu DBA/platform team quản lý schema, để initialize-schema: false và triển khai migration trước khi chạy service.
- Không để nhiều replica ứng dụng cùng thực hiện migration schema đồng thời nếu chưa có cơ chế khóa.
- Kiểm tra dimension, metric, index type và tên field trước khi khởi động ingestion.

Không xem việc Spring context khởi động thành công là bằng chứng collection đã có index phù hợp hoặc đã load để search. Cần có health/readiness check riêng cho Milvus.

### 8.3. Partition

Partition chia một collection thành các vùng dữ liệu. Spring AI cho phép cấu hình partition-name để giới hạn thao tác insert, delete và search vào partition đã chỉ định. Nếu bỏ trống, adapter sử dụng hành vi mặc định của Milvus.

Partition cần được tạo và quản lý theo quy trình schema của Milvus. Không coi partition name là tenant authorization; ứng dụng vẫn phải xác thực người dùng và quyết định partition được phép truy cập. Với dữ liệu multi-tenant, cần thiết kế partition hoặc metadata filter sao cho không thể truy xuất chéo tenant.

## 9. Thêm Document và tìm kiếm qua VectorStore

Sau khi cấu hình client và collection, ứng dụng có thể sử dụng abstraction VectorStore:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexDocuments() {
        List<Document> documents = List.of(
                new Document(
                        "Milvus là vector database hỗ trợ tìm kiếm tương đồng.",
                        Map.of(
                                "source_id", "milvus-intro",
                                "category", "database",
                                "language", "vi"
                        )
                ),
                new Document(
                        "Spring AI cung cấp VectorStore abstraction cho Milvus.",
                        Map.of(
                                "source_id", "spring-ai-guide",
                                "category", "framework",
                                "language", "vi"
                        )
                )
        );

        vectorStore.add(documents);
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .similarityThreshold(0.70)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

vectorStore.add(...) sử dụng EmbeddingModel để tạo vector cho nội dung và ghi Document vào Milvus. similaritySearch(...) tạo vector truy vấn, tìm kiếm trên collection/partition được cấu hình và trả về các Document phù hợp.

similarityThreshold cần được hiệu chuẩn theo model, metric và adapter. Không coi điểm similarity là xác suất câu trả lời đúng. Nếu danh sách rỗng, ứng dụng cần xử lý trạng thái không có kết quả ở tầng nghiệp vụ.

## 10. Metadata filtering

MilvusVectorStore hỗ trợ biểu thức filter portable của Spring AI. Ví dụ giới hạn kết quả theo ngôn ngữ và loại tài liệu:

~~~java
SearchRequest request = SearchRequest.builder()
        .query("Milvus lưu trữ vector như thế nào?")
        .topK(5)
        .filterExpression("language == 'vi' && category == 'database'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Có thể tạo filter bằng DSL:

~~~java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression filter = b.and(
        b.eq("language", "vi"),
        b.eq("category", "database")
).build();

SearchRequest request = SearchRequest.builder()
        .query("Milvus vector search")
        .topK(5)
        .filterExpression(filter)
        .build();
~~~

Spring AI chuyển portable filter sang biểu thức tương ứng của Milvus. Metadata phải được lưu với tên field và kiểu dữ liệu nhất quán. Khi đọc lại metadata số, Gson có thể deserialize số nguyên thành Long và số thập phân thành Double; nên xử lý qua Number hoặc đúng kiểu thực tế thay vì ép tất cả sang Double.

Trong ứng dụng multi-tenant, tenant scope phải được lấy từ security context phía server. Không nhận biểu thức filter tùy ý từ client và không bỏ điều kiện phân quyền khi truy vấn không có kết quả.

## 11. MilvusSearchRequest và tham số tìm kiếm riêng

MilvusSearchRequest mở rộng SearchRequest để cấu hình các tính năng riêng của Milvus, gồm:

- nativeExpression: biểu thức filter theo cú pháp Milvus.
- searchParamsJson: JSON chứa tham số truy vấn phụ thuộc index type.

Ví dụ với IVF_FLAT:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.milvus.MilvusSearchRequest;

// vectorStore là bean VectorStore đã được inject.
MilvusSearchRequest request = MilvusSearchRequest.milvusBuilder()
        .query("Cách tối ưu tìm kiếm trên Milvus?")
        .topK(5)
        .similarityThreshold(0.70)
        .searchParamsJson("{\"nprobe\":64}")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Với IVF_FLAT, nprobe điều khiển số cụm được dò khi tìm kiếm. Tài liệu Spring AI lưu ý nprobe mặc định là 1 nếu không được chỉ định; giá trị này có thể làm recall kém hoặc thậm chí không trả về kết quả mong đợi. Giá trị 64 chỉ là ví dụ; cần thử nghiệm trên dữ liệu và tải thực tế.

Nếu dùng nativeExpression, cần nhớ rằng theo hợp đồng MilvusSearchRequest, nó ghi đè filterExpression khi cả hai cùng được đặt. Không cấu hình hai biểu thức với giả định chúng luôn được kết hợp bằng AND.

Ví dụ filter native:

~~~java
MilvusSearchRequest request = MilvusSearchRequest.milvusBuilder()
        .query("Chính sách lưu trữ tài liệu")
        .topK(5)
        .nativeExpression("metadata['category'] == 'policy'")
        .searchParamsJson("{\"nprobe\":64}")
        .build();
~~~

Chỉ dùng native expression khi thật sự cần khả năng riêng của Milvus. Với logic phổ biến và muốn giữ tính portable giữa các vector store, ưu tiên SearchRequest.filterExpression.

## 12. Batching và hiệu năng ingestion

Khi nạp nhiều Document, không nên gửi một request không giới hạn kích thước. Batching strategy chia dữ liệu thành các batch phù hợp để giảm nguy cơ vượt giới hạn payload, timeout hoặc áp lực bộ nhớ.

Ví dụ builder:

~~~java
MilvusVectorStore.builder(milvusServiceClient, embeddingModel)
        .batchingStrategy(new TokenCountBatchingStrategy())
        .build();
~~~

Khi chọn batch size, cân nhắc:

- Kích thước nội dung và số token trung bình của mỗi Document.
- Số chiều và kích thước vector.
- Giới hạn request của client/server.
- Thời gian embedding và ghi dữ liệu.
- Tải đồng thời từ các job ingestion khác.

Theo dõi số Document thành công, số lỗi, thời gian mỗi batch và retry. Với job lớn, lưu tiến độ theo source/version để có thể tiếp tục sau lỗi mà không tạo bản ghi trùng. Dùng ID ổn định nếu ứng dụng cần upsert hoặc xóa chính xác các chunk.

## 13. Truy cập native Milvus client

Khi cần thao tác không được biểu diễn trong VectorStore, có thể lấy native client từ MilvusVectorStore:

~~~java
import java.util.Optional;

import org.springframework.ai.vectorstore.milvus.MilvusVectorStore;
import io.milvus.client.MilvusServiceClient;

public Optional<MilvusServiceClient> getNativeClient(
        MilvusVectorStore vectorStore
) {
    return vectorStore.getNativeClient();
}
~~~

Native client hữu ích cho các thao tác đặc thù như kiểm tra collection, quản lý index hoặc truy vấn Milvus-specific. Nên đóng gói các thao tác đó trong một service quản trị riêng, thay vì để controller nghiệp vụ gọi trực tiếp client.

Nếu ứng dụng dùng SDK V2 MilvusClientV2, đó là một integration path riêng. Hãy giữ rõ ranh giới giữa client mà Spring AI adapter nhận và client V2 do ứng dụng tự quản lý.

## 14. Vận hành, bảo mật và quan sát

### 14.1. Bảo vệ kết nối

- Dùng tài khoản ứng dụng có quyền tối thiểu cần thiết.
- Bật authentication trên môi trường dùng chung.
- Dùng TLS khi kết nối qua mạng không tin cậy hoặc theo yêu cầu dịch vụ.
- Quản lý password/token/certificate bằng secret manager.
- Giới hạn network access tới Milvus proxy.
- Không ghi credential hoặc nội dung nhạy cảm vào log.

### 14.2. Readiness và health check

Một readiness check hữu ích nên kiểm tra được:

- Milvus endpoint có thể truy cập.
- Credential còn hiệu lực.
- Database và collection mục tiêu tồn tại.
- Collection đã load và index ở trạng thái sẵn sàng theo yêu cầu.
- Dimension và metric khớp với cấu hình EmbeddingModel.

Chỉ kiểm tra TCP port mở là chưa đủ để kết luận Milvus có thể phục vụ truy vấn vector.

### 14.3. Chỉ số vận hành

Theo dõi ít nhất:

- Tỷ lệ lỗi connect, insert, search và delete.
- RPC latency và timeout.
- Số lượng Document/vector theo collection và partition.
- Thời gian ingestion và số batch retry.
- Search latency p50/p95/p99.
- Tỷ lệ truy vấn không có kết quả.
- CPU, memory, disk và trạng thái index/load collection ở phía Milvus.

Khi truy vấn trả về rỗng, kiểm tra collection, partition, dimension, metric, filter và nprobe trước khi kết luận dữ liệu không tồn tại.

## 15. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Không kết nối được Milvus | Sai URI, host/port hoặc network policy | Kiểm tra endpoint, DNS, firewall và cổng proxy |
| Authentication failed | Username/password hoặc token sai | Kiểm tra secret và quyền tài khoản |
| Builder không nhận client | Truyền MilvusClientV2 thay cho MilvusServiceClient | Dùng đúng client type mà adapter yêu cầu |
| Lỗi dimension | embedding-dimension không khớp model | Xác nhận vector thực tế và schema collection |
| Collection chưa tồn tại | Schema chưa được tạo hoặc initialize-schema đang false | Provision collection hoặc bật schema initialization có kiểm soát |
| Search không có kết quả | Sai collection/partition, filter quá chặt hoặc dữ liệu chưa load | Kiểm tra phạm vi truy vấn và trạng thái collection |
| IVF_FLAT recall thấp | nprobe quá thấp | Dùng MilvusSearchRequest.searchParamsJson để thử nprobe phù hợp |
| Filter native không như mong đợi | nativeExpression ghi đè filterExpression | Kết hợp logic trong một biểu thức đúng cú pháp |
| Metadata số bị lỗi ép kiểu | Integer được deserialize thành Long, decimal thành Double | Xử lý qua Number hoặc kiểu chính xác |
| Ingestion chậm hoặc timeout | Batch quá lớn hoặc tải Milvus cao | Điều chỉnh batching, concurrency và timeout |
| Thay model làm kết quả sai | Vector cũ và mới thuộc các không gian khác nhau | Tạo collection/index mới và re-embedding |
| Partition không được tìm thấy | Tên partition chưa tồn tại hoặc cấu hình sai | Kiểm tra partition trước khi gắn vào vector store |

## 16. Checklist triển khai

- Chọn Milvus Standalone, Cluster hoặc dịch vụ tương thích.
- Chuẩn bị endpoint, credential và TLS/network policy.
- Dùng đúng Spring AI starter và BOM.
- Cấu hình EmbeddingModel và xác nhận dimension thực tế.
- Khai báo đúng database, collection, metric và index type.
- Quyết định rõ ai quản lý schema; mặc định initialize-schema là false.
- Kiểm tra collection, partition và index sẵn sàng trước ingestion.
- Chọn batching strategy và giới hạn batch theo kích thước dữ liệu.
- Giữ metadata schema nhất quán và tạo filter từ dữ liệu đã xác thực.
- Tinh chỉnh nprobe khi dùng IVF_FLAT.
- Không nhầm MilvusClientV2 với MilvusServiceClient.
- Quản lý ID, retry, tiến độ ingestion và xóa theo source/version.
- Theo dõi lỗi RPC, latency, collection state và chất lượng retrieval.

## 17. Kết luận

Để cấu hình **MilvusVectorStore**, ứng dụng Spring AI cần một Milvus instance đang hoạt động, một EmbeddingModel, client kết nối hợp lệ và collection có schema phù hợp với vector. Spring Boot starter giúp tự động cấu hình phần lớn thành phần; builder phù hợp khi cần kiểm soát MilvusServiceClient, database, collection, dimension, metric, index và batching strategy.

Collection và vector index phải được chuẩn bị với dimension cùng metric phù hợp. initialize-schema hiện không bật mặc định, nên cần quyết định rõ cách quản lý schema trong từng môi trường. Metadata filter có thể dùng biểu thức portable; MilvusSearchRequest bổ sung native expression và search parameters để tinh chỉnh hành vi riêng của Milvus.

Khi giữ đúng client type, quản lý credential an toàn, đồng bộ schema với EmbeddingModel và theo dõi trạng thái collection/index, ứng dụng có thể dùng Milvus làm vector backend qua abstraction VectorStore, đồng thời vẫn truy cập native API khi cần tính năng chuyên biệt.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – Milvus Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/milvus.html)
- [Spring AI – MilvusVectorStore.Builder API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/milvus/MilvusVectorStore.Builder.html)
- [Milvus 2.6 – Connect to Milvus Server](https://milvus.io/docs/v2.6.x/connect-to-milvus-server.md)
- [Milvus Java SDK 2.6 – About and Quick Start](https://milvus.io/api-reference/java/v2.6.x/About.md)
- [Milvus Java SDK 2.6 – Create Collection](https://milvus.io/api-reference/java/v2.6.x/v2/Collections/createCollection.md)
