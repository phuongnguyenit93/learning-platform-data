# So sánh kết quả giữa SimpleVectorStore và PGvector trên cùng dữ liệu

Trong ứng dụng Spring AI, **VectorStore** cung cấp một giao diện chung để thêm tài liệu, tìm kiếm theo độ tương đồng và xóa dữ liệu. Tuy nhiên, hai triển khai cùng tuân theo giao diện này vẫn có thể khác nhau về chất lượng xếp hạng, thời gian phản hồi, khả năng lọc metadata, độ bền dữ liệu và chi phí vận hành.

Bài thực hành này xây dựng một bộ dữ liệu nhỏ về Spring AI, embedding và tìm kiếm ngữ nghĩa, sau đó nạp cùng tài liệu vào **SimpleVectorStore** và **PGvector**. Hai kho dùng chung một **EmbeddingModel**, cùng quy tắc chunking, metadata, metric cosine, truy vấn và tham số topK. Người học sẽ đo kết quả truy xuất, độ trễ, thời gian nạp, hành vi sau khi khởi động lại và khả năng mở rộng.

Mục tiêu là biết cách tạo một phép so sánh có thể lặp lại và giải thích được. Không có một kho vector luôn thắng trong mọi tình huống: SimpleVectorStore phù hợp để thử nghiệm nhanh trong bộ nhớ, còn PGvector đưa vector vào PostgreSQL để tận dụng lưu trữ bền vững, SQL, chỉ mục và khả năng vận hành của cơ sở dữ liệu.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

- Khởi tạo SimpleVectorStore và PGvector trong cùng ứng dụng Spring AI.
- Nạp cùng tập Document vào hai kho bằng một EmbeddingModel.
- Chạy cùng truy vấn với topK, similarity threshold và metadata filter giống nhau.
- So sánh ID và thứ hạng kết quả, tính Precision@K, Recall@K và MRR theo tập nhãn liên quan.
- Đo thời gian nạp và độ trễ truy vấn ở các mức dữ liệu khác nhau.
- Nhận biết ảnh hưởng của cache, warm-up, embedding API, metric khoảng cách và loại chỉ mục.
- Đưa ra lựa chọn dựa trên yêu cầu dữ liệu, độ trễ, độ bền và vận hành.

Sản phẩm cuối bài là một bảng kết quả thực nghiệm có ghi cấu hình, số lượng tài liệu, mô hình embedding, tham số truy vấn và điều kiện chạy. Không điền trước số đo giả định; số liệu phải được lấy từ môi trường thực tế của bạn.

## 2. Hiểu hai kho trước khi đo

SimpleVectorStore là triển khai đơn giản lưu vector trong bộ nhớ của tiến trình. Nó hữu ích khi xây dựng prototype, minh họa luồng RAG, viết thử nghiệm hoặc kiểm tra cách ứng dụng gọi VectorStore. Dữ liệu trong bộ nhớ gắn với vòng đời tiến trình; khi ứng dụng dừng, dữ liệu có thể mất nếu bạn không tự xây dựng cơ chế lưu và nạp lại.

PGvector là phần mở rộng PostgreSQL cung cấp kiểu dữ liệu vector và các toán tử tìm kiếm vector. Spring AI tích hợp PGvector thông qua PgVectorStore, cho phép lưu embedding cùng nội dung và metadata trong bảng PostgreSQL. Dữ liệu được quản lý bởi cơ sở dữ liệu, có thể dùng backup, quyền truy cập, SQL, chỉ mục và các cơ chế vận hành quen thuộc của PostgreSQL.

| Tiêu chí | SimpleVectorStore | PGvector |
|---|---|---|
| Nơi lưu dữ liệu | Bộ nhớ của ứng dụng | PostgreSQL |
| Độ bền sau restart | Không mặc định; phụ thuộc cơ chế lưu bổ sung | Có, theo chính sách lưu trữ và backup của PostgreSQL |
| Cách tìm kiếm | So sánh vector trong triển khai đơn giản | Toán tử vector và kế hoạch truy vấn PostgreSQL |
| Chỉ mục vector | Không hướng đến cấu hình chỉ mục chuyên dụng quy mô lớn | Hỗ trợ chỉ mục như HNSW hoặc IVFFlat tùy cấu hình và phiên bản |
| Metadata | Lưu cùng Document trong bộ nhớ | Lưu trong bảng và có thể kết hợp filter, SQL |
| Mở rộng dữ liệu | Bị giới hạn bởi bộ nhớ và tài nguyên tiến trình | Có thể tận dụng tài nguyên, lưu trữ và vận hành PostgreSQL |
| Phụ thuộc vận hành | Ít thành phần hạ tầng | Cần PostgreSQL, kết nối, schema, backup và giám sát |
| Tình huống phù hợp | Demo, học tập, prototype, test nhỏ | Ứng dụng cần lưu bền vững, truy vấn lâu dài và quản trị dữ liệu |

Hai kho có thể trả về thứ hạng khác nhau dù nhận cùng dữ liệu. Nguyên nhân có thể đến từ cách tính similarity/distance, chuẩn hóa vector, chỉ mục gần đúng, threshold, filter, cách xử lý metadata hoặc khác biệt phiên bản thư viện. Vì vậy, cần xác minh cấu hình trước khi kết luận kho nào truy xuất tốt hơn.

## 3. Thiết kế phép so sánh công bằng

Một phép so sánh chỉ có ý nghĩa khi các biến đầu vào được kiểm soát. Trong bài này, hai kho phải dùng:

1. Cùng tập văn bản nguồn và cùng phiên bản dữ liệu.
2. Cùng quy trình làm sạch, chia chunk và quy tắc tạo ID.
3. Cùng EmbeddingModel, tên model, kích thước vector và cấu hình embedding.
4. Cùng metadata, kiểu dữ liệu metadata và phạm vi tenant.
5. Cùng metric cosine, cùng topK, similarity threshold và filter.
6. Cùng tập truy vấn, cùng nhãn tài liệu liên quan và cùng cách tính chỉ số.
7. Cùng điều kiện phần cứng, mức tải và quy trình warm-up khi đo hiệu năng.

Không được thay model embedding giữa hai lần chạy. Nếu SimpleVectorStore dùng một model còn PGvector dùng model khác, kết quả không còn phản ánh khác biệt giữa hai kho.

### Tách chất lượng truy xuất khỏi hiệu năng

Chất lượng truy xuất trả lời câu hỏi: tài liệu phù hợp có xuất hiện trong topK và được xếp ở vị trí nào? Hiệu năng trả lời câu hỏi: hệ thống mất bao lâu và tiêu tốn bao nhiêu tài nguyên để tạo kết quả?

Hai khía cạnh này cần được đo riêng. Một kho có thể trả lời nhanh nhưng xếp hạng kém; kho khác có thể xếp hạng tốt nhưng có độ trễ cao hơn. Cũng cần phân biệt:

- **Độ trễ đầu-cuối:** thời gian từ lúc nhận truy vấn đến khi có kết quả, gồm cả việc tạo embedding cho query và tìm kiếm trong kho.
- **Độ trễ tìm kiếm của kho:** thời gian thực hiện phần tìm kiếm vector sau khi đã có query embedding. Giao diện VectorStore.similaritySearch thường thực hiện cả bước embedding query, vì vậy phép đo đơn giản bên dưới là độ trễ đầu-cuối của lời gọi đó.

Trong bài lab cơ bản, đo độ trễ đầu-cuối giống nhau cho cả hai kho. Khi cần phân tích sâu, instrument riêng EmbeddingModel hoặc dùng một mô hình embedding kiểm thử xác định để tách thời gian tạo vector khỏi thời gian tìm kiếm.

### Chọn metric giống nhau

Cosine similarity đo mức gần nhau về hướng giữa hai vector. PGvector biểu diễn phép đo này bằng toán tử cosine distance. Khi so sánh, cấu hình PGvector dùng COSINE_DISTANCE và giữ nguyên vector đầu vào. Thứ hạng theo cosine similarity cao tương ứng với cosine distance thấp.

Không so sánh trực tiếp con số distance của PGvector với điểm similarity của SimpleVectorStore như thể chúng cùng chiều. Nếu cần báo cáo điểm số, hãy chuyển về cùng quy ước hoặc chỉ so sánh ID và thứ hạng trong bài lab đầu tiên. similarityThreshold cũng cần có cùng ý nghĩa và giá trị theo API Spring AI của phiên bản đang dùng.

## 4. Chuẩn bị môi trường

Bạn cần Java và Spring Boot tương thích với phiên bản Spring AI của dự án, PostgreSQL có cài phần mở rộng PGvector, một EmbeddingModel dùng được và quyền kết nối đến cơ sở dữ liệu. Ví dụ dưới đây dùng PostgreSQL 16 cùng image pgvector/pgvector; có thể chọn tag khác nếu hạ tầng của bạn đã chuẩn hóa phiên bản khác.

### Khởi động PostgreSQL có PGvector

Tạo compose.yaml cho môi trường thực hành:

~~~yaml
services:
  postgres:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_DB: vectors
      POSTGRES_USER: vector_user
      POSTGRES_PASSWORD: local_dev_password
    ports:
      - "5432:5432"
    volumes:
      - pgvector_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U vector_user -d vectors"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  pgvector_data:
~~~

Khởi động:

~~~bash
docker compose up -d
~~~

Kết nối vào database và kiểm tra extension:

~~~sql
CREATE EXTENSION IF NOT EXISTS vector;
SELECT extname, extversion
FROM pg_extension
WHERE extname = 'vector';
~~~

Nếu extension không tồn tại hoặc không thể tạo, hãy kiểm tra image PostgreSQL có PGvector, quyền tạo extension và database mà ứng dụng đang kết nối. initializeSchema(true) của Spring AI có thể hỗ trợ khởi tạo schema theo cấu hình; quyền của database user vẫn phải đáp ứng yêu cầu thực tế.

### Khai báo dependency

Dùng Spring AI BOM cùng phiên bản với các starter trong ứng dụng. Các dependency chính cho ví dụ dùng OpenAI EmbeddingModel và PGvector:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

SimpleVectorStore thuộc các lớp vector store của Spring AI. Nếu cách đóng gói dependency trong phiên bản dự án không đưa lớp này vào classpath, bổ sung module Spring AI cung cấp SimpleVectorStore theo đúng BOM đang dùng. Không trộn artifact hoặc API của nhiều phiên bản Spring AI.

### Cấu hình kết nối và embedding

Ví dụ application.yaml:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/vectors
    username: vector_user
    password: ${PGVECTOR_PASSWORD}
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        options:
          model: text-embedding-3-small
~~~

Đặt PGVECTOR_PASSWORD và OPENAI_API_KEY trong biến môi trường hoặc secret store của môi trường chạy. Không commit khóa API hay mật khẩu vào repository. Ví dụ dùng text-embedding-3-small; nếu đổi model hoặc cấu hình số chiều, phải điều chỉnh cấu hình PGvector tương ứng.

## 5. Tạo hai VectorStore dùng chung EmbeddingModel

Trong phép thử này, khởi tạo cả hai kho trong cùng ứng dụng để có thể nạp và truy vấn bằng cùng một bộ dữ liệu. Mỗi kho nhận cùng bean EmbeddingModel.

~~~java
import javax.sql.DataSource;

import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
public class VectorStoreComparisonConfig {

    @Bean("simpleVectorStore")
    SimpleVectorStore simpleVectorStore(EmbeddingModel embeddingModel) {
        return SimpleVectorStore.builder(embeddingModel).build();
    }

    @Bean("pgVectorStore")
    VectorStore pgVectorStore(
            DataSource dataSource,
            EmbeddingModel embeddingModel) {

        JdbcTemplate jdbcTemplate = new JdbcTemplate(dataSource);

        return PgVectorStore.builder(jdbcTemplate, embeddingModel)
                .dimensions(1536)
                .distanceType(PgVectorStore.PgDistanceType.COSINE_DISTANCE)
                .indexType(PgVectorStore.PgIndexType.HNSW)
                .initializeSchema(true)
                .build();
    }
}
~~~

Đoạn cấu hình minh họa API builder của Spring AI. Tên package, enum, phương thức builder và cách khởi tạo schema cần khớp phiên bản Spring AI đang dùng. Kích thước 1536 chỉ đúng khi embedding model thực sự trả về vector 1536 chiều; không sao chép con số này nếu model của bạn có kích thước khác. Nếu extension hoặc schema đã được quản lý bằng migration, hãy dùng quy trình migration của dự án và cấu hình khởi tạo tương ứng.

Khi tạo hai bean cùng kiểu VectorStore, cần inject bằng qualifier để tránh lỗi không xác định bean:

~~~java
public VectorStoreComparisonRunner(
        @Qualifier("simpleVectorStore") VectorStore simpleStore,
        @Qualifier("pgVectorStore") VectorStore pgVectorStore) {
    this.simpleStore = simpleStore;
    this.pgStore = pgVectorStore;
}
~~~

Nếu dự án đang bật tự động cấu hình PGvector, kiểm tra điều kiện tạo bean của phiên bản Spring AI để tránh vừa tạo bean tự động vừa tạo bean thủ công. Chọn một cách cấu hình nhất quán cho môi trường lab.

## 6. Chuẩn bị cùng một bộ dữ liệu

Dùng một tập tài liệu cố định để kết quả có thể lặp lại. Mỗi tài liệu có ID ổn định, nội dung tiếng Việt, category và sourceId. Ví dụ dưới đây mô phỏng một kho tri thức nội bộ về Spring AI:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

public final class LabDocuments {

    private LabDocuments() {
    }

    public static List<Document> create() {
        return List.of(
            new Document("doc-001",
                "Spring AI cung cấp EmbeddingModel để chuyển văn bản thành vector số. "
                + "Vector biểu diễn ngữ nghĩa của nội dung và được dùng trong tìm kiếm tương đồng.",
                Map.of("category", "embedding", "language", "vi", "sourceId", "embedding-intro")),
            new Document("doc-002",
                "VectorStore là abstraction lưu Document cùng embedding và metadata. "
                + "Ứng dụng có thể thêm tài liệu, tìm kiếm similarity và xóa theo ID.",
                Map.of("category", "vector-store", "language", "vi", "sourceId", "vector-store-intro")),
            new Document("doc-003",
                "PGvector là extension của PostgreSQL bổ sung kiểu vector, toán tử khoảng cách "
                + "và chỉ mục để tìm kiếm vector gần nhất trong cơ sở dữ liệu.",
                Map.of("category", "pgvector", "language", "vi", "sourceId", "pgvector-intro")),
            new Document("doc-004",
                "SimpleVectorStore là vector store đơn giản lưu dữ liệu trong bộ nhớ của ứng dụng. "
                + "Nó hữu ích cho demo, prototype và kiểm thử tập dữ liệu nhỏ.",
                Map.of("category", "simple-store", "language", "vi", "sourceId", "simple-store-intro")),
            new Document("doc-005",
                "Chunking chia tài liệu dài thành các đoạn nhỏ trước khi tạo embedding. "
                + "Kích thước chunk và overlap ảnh hưởng đến ngữ cảnh, số vector và chất lượng truy xuất.",
                Map.of("category", "chunking", "language", "vi", "sourceId", "chunking-guide")),
            new Document("doc-006",
                "Metadata filter giới hạn tìm kiếm theo thuộc tính như tenantId, category, "
                + "language hoặc sourceId trước khi trả về các kết quả phù hợp.",
                Map.of("category", "metadata", "language", "vi", "sourceId", "metadata-guide")),
            new Document("doc-007",
                "Recall at K đo tỷ lệ tài liệu liên quan xuất hiện trong K kết quả đầu. "
                + "Precision at K đo tỷ lệ kết quả đầu là tài liệu liên quan.",
                Map.of("category", "evaluation", "language", "vi", "sourceId", "retrieval-metrics")),
            new Document("doc-008",
                "MRR đo vị trí của kết quả liên quan đầu tiên. Nếu tài liệu phù hợp xuất hiện càng sớm, "
                + "giá trị reciprocal rank càng cao.",
                Map.of("category", "evaluation", "language", "vi", "sourceId", "mrr-guide")),
            new Document("doc-009",
                "Chỉ mục HNSW hỗ trợ tìm kiếm láng giềng gần đúng trên vector. "
                + "Cần cân bằng recall, độ trễ, dung lượng chỉ mục và chi phí xây dựng.",
                Map.of("category", "pgvector", "language", "vi", "sourceId", "hnsw-guide")),
            new Document("doc-010",
                "Khi tối ưu chi phí tìm kiếm, cần theo dõi số token embedding, số lần gọi model, "
                + "kích thước chunk, số vector lưu trữ và tài nguyên cơ sở dữ liệu.",
                Map.of("category", "cost", "language", "vi", "sourceId", "cost-guide"))
        );
    }
}
~~~

Tập mẫu nhỏ này dùng để kiểm tra luồng. Khi đánh giá hiệu năng, hãy mở rộng lên các mức 100, 1.000, 10.000 hoặc nhiều tài liệu hơn bằng dữ liệu được sinh theo quy tắc cố định. Không dùng một tập dữ liệu quá nhỏ để kết luận khả năng mở rộng.

Trong hệ thống thật, tài liệu thường được chia chunk bằng cùng một pipeline trước khi đưa vào hai kho. Không để mỗi kho tự chunk theo cách khác nhau. Mỗi chunk cần giữ sourceId, chunkId, phiên bản nguồn và metadata giống nhau để có thể đối chiếu.

## 7. Nạp dữ liệu vào cả hai kho

Inject hai kho và nạp cùng một danh sách Document:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class VectorStoreComparisonRunner {

    private final VectorStore simpleStore;
    private final VectorStore pgStore;

    public VectorStoreComparisonRunner(
            @Qualifier("simpleVectorStore") VectorStore simpleStore,
            @Qualifier("pgVectorStore") VectorStore pgStore) {
        this.simpleStore = simpleStore;
        this.pgStore = pgStore;
    }

    public void loadSameDataset(List<Document> documents) {
        simpleStore.add(documents);
        pgStore.add(documents);
    }
}
~~~

Lệnh add của VectorStore thường thực hiện tạo embedding trước khi ghi dữ liệu. Do đó, phép đo thời gian nạp ở cấp ứng dụng có thể bao gồm thời gian gọi embedding model, chuyển dữ liệu và ghi storage. Nếu mục tiêu là so sánh riêng tốc độ ghi vector, cần đo riêng các giai đoạn hoặc dùng một EmbeddingModel kiểm thử có thời gian phản hồi ổn định.

Mỗi lần chạy nên dùng một trạng thái dữ liệu sạch hoặc một bộ ID phiên bản riêng. Tránh nạp lặp cùng ID trong khi không biết backend xử lý upsert hay bản ghi trùng như thế nào. Với PGvector, kiểm tra table name và schema để biết rõ dữ liệu thử nghiệm đang được ghi vào đâu. Với SimpleVectorStore, khởi tạo instance mới hoặc nạp lại dữ liệu theo cùng quy trình.

Để bảo đảm hai kho nhận cùng dữ liệu, ghi lại số lượng tài liệu, danh sách ID và hash nội dung trước khi nạp. Sau khi nạp, xác nhận số bản ghi của PGvector và số phần tử trong SimpleVectorStore bằng cách kiểm tra qua API hoặc công cụ quan sát phù hợp.

## 8. Chạy cùng truy vấn và filter

Tạo một truy vấn chung với cùng topK và similarity threshold:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public List<Document> search(
        VectorStore store,
        String query,
        int topK) {

    SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(topK)
            .similarityThreshold(0.0)
            .build();

    return store.similaritySearch(request);
}
~~~

Chạy cùng câu hỏi trên hai kho:

~~~java
String query = "Làm thế nào lưu trữ vector embedding trong PostgreSQL?";

List<Document> simpleResults = search(simpleStore, query, 5);
List<Document> pgResults = search(pgStore, query, 5);
~~~

So sánh danh sách ID theo thứ tự:

~~~java
static List<String> ids(List<Document> documents) {
    return documents.stream()
            .map(Document::getId)
            .toList();
}

System.out.println("SimpleVectorStore: " + ids(simpleResults));
System.out.println("PGvector: " + ids(pgResults));
~~~

Không chỉ nhìn vào nội dung in ra. ID giúp xác định chính xác tài liệu nào được trả về, tránh nhầm lẫn khi hai tài liệu có nội dung gần giống nhau. Ghi lại thứ hạng của từng ID để tính MRR và so sánh thứ tự.

### Kiểm tra metadata filter

Thêm filter để chỉ tìm trong tài liệu tiếng Việt:

~~~java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

Filter.Expression filter = new FilterExpressionBuilder()
        .eq("language", "vi")
        .build();

SearchRequest filteredRequest = SearchRequest.builder()
        .query(query)
        .topK(5)
        .similarityThreshold(0.0)
        .filterExpression(filter)
        .build();

List<Document> simpleFiltered =
        simpleStore.similaritySearch(filteredRequest);
List<Document> pgFiltered =
        pgStore.similaritySearch(filteredRequest);
~~~

Đảm bảo filter được hỗ trợ bởi cả hai triển khai trong phiên bản Spring AI đang sử dụng. Kiểu dữ liệu metadata phải thống nhất; ví dụ language phải là chuỗi ở cả hai kho. Nếu một backend không hỗ trợ biểu thức hoặc toán tử đang dùng, ghi rõ giới hạn đó và chọn biểu thức chung mà cả hai hỗ trợ. Không bỏ filter ở một kho rồi so sánh với kho còn lại.

Với dữ liệu đa tenant, bổ sung tenantId vào metadata và filter ở mọi truy vấn. Thử một truy vấn có tenant khác để xác nhận không trả về dữ liệu ngoài phạm vi. Đây là kiểm tra tính đúng đắn và cô lập dữ liệu, không phải chỉ số hiệu năng.

## 9. Đánh giá chất lượng kết quả

Để đo chất lượng, cần có tập nhãn liên quan độc lập với kết quả của hai kho. Nhãn được xác định thủ công hoặc qua quy trình đánh giá đã thống nhất trước khi chạy thử.

Ví dụ bộ truy vấn và nhãn liên quan cho tập dữ liệu ở trên:

| Truy vấn | Tài liệu liên quan kỳ vọng |
|---|---|
| Lưu vector embedding bằng PostgreSQL | doc-003, doc-009 |
| Chia tài liệu dài thành các đoạn trước khi embedding | doc-005 |
| Đánh giá chất lượng tìm kiếm top K | doc-007, doc-008 |
| Lưu trữ vector đơn giản trong bộ nhớ để demo | doc-004 |

Nhãn trên chỉ phù hợp với bộ dữ liệu minh họa. Với tập tri thức thực tế, cần xây dựng bộ câu hỏi đa dạng và nhờ người hiểu miền nghiệp vụ xác định tài liệu liên quan. Một truy vấn có thể có nhiều tài liệu liên quan và nhãn cần được giữ cố định khi so sánh.

### Precision@K và Recall@K

Giả sử R là tập ID liên quan theo nhãn, A là tập ID được trả về trong K vị trí đầu:

Precision@K = |A giao R| / K

Recall@K = |A giao R| / |R|

Precision@K cho biết tỷ lệ kết quả đầu là tài liệu liên quan. Recall@K cho biết có bao nhiêu phần của tập tài liệu liên quan đã được tìm thấy. Khi số kết quả trả về ít hơn K, cần quy định rõ cách tính Precision; trong bài lab, giữ K cố định và ghi nhận trường hợp backend trả về ít hơn K.

### Mean Reciprocal Rank

MRR đo vị trí tài liệu liên quan đầu tiên. Với một truy vấn, reciprocal rank bằng 1/r, trong đó r là thứ hạng đầu tiên có tài liệu liên quan. Nếu không có tài liệu liên quan, giá trị bằng 0. MRR là trung bình reciprocal rank trên toàn bộ tập truy vấn.

Chỉ số này hữu ích khi ứng dụng cần một kết quả đúng xuất hiện sớm, chẳng hạn giao diện chỉ hiển thị một vài đoạn trích đầu tiên.

### Hàm tính Recall@K đơn giản

~~~java
static double recallAtK(
        List<String> retrievedIds,
        java.util.Set<String> relevantIds,
        int k) {

    if (relevantIds.isEmpty()) {
        return 0.0;
    }

    long hits = retrievedIds.stream()
            .limit(k)
            .filter(relevantIds::contains)
            .distinct()
            .count();

    return (double) hits / relevantIds.size();
}
~~~

Có thể viết thêm hàm Precision@K và reciprocal rank theo cùng cách. Đảm bảo loại ID trùng trước khi tính và không dùng nhãn được suy ra từ chính kết quả của một kho.

Kết quả topK của hai kho có thể khác thứ tự nhưng cùng chứa đủ tài liệu liên quan. Khi đó Recall@K có thể bằng nhau trong khi MRR khác nhau. Vì vậy, chỉ số đánh giá nên phản ánh cách sản phẩm sử dụng kết quả.

## 10. Đo thời gian nạp và độ trễ truy vấn

### Đo thời gian nạp

Đo thời gian từ trước khi gọi add đến khi lời gọi hoàn tất:

~~~java
long start = System.nanoTime();
store.add(documents);
long elapsedNanos = System.nanoTime() - start;

double elapsedMillis = elapsedNanos / 1_000_000.0;
~~~

Ghi rõ phép đo bao gồm embedding, truyền dữ liệu và ghi storage. Nếu dùng API embedding từ xa, thời gian mạng và giới hạn tốc độ có thể chi phối kết quả. Đo thêm thời gian tạo embedding nếu cần biết phần nào gây chậm.

### Đo độ trễ truy vấn

~~~java
static long measureQueryNanos(
        VectorStore store,
        SearchRequest request) {

    long start = System.nanoTime();
    store.similaritySearch(request);
    return System.nanoTime() - start;
}
~~~

Chạy một số lượt warm-up trước khi lấy số đo. Sau đó chạy nhiều lần trên cùng truy vấn, lưu từng mẫu và tính p50, p95. Không chỉ lấy một lần chạy đầu tiên vì nó có thể bao gồm khởi tạo kết nối, nạp class, tạo connection pool hoặc cache lạnh.

~~~java
static double percentileMillis(
        List<Long> samplesNanos,
        double percentile) {

    if (samplesNanos.isEmpty()) {
        throw new IllegalArgumentException("No samples");
    }

    List<Long> sorted = samplesNanos.stream().sorted().toList();
    int index = (int) Math.ceil(percentile * sorted.size()) - 1;
    index = Math.max(0, Math.min(index, sorted.size() - 1));
    return sorted.get(index) / 1_000_000.0;
}
~~~

Ví dụ cách tổ chức phép đo:

~~~java
int warmupRuns = 10;
int measuredRuns = 100;

for (int i = 0; i < warmupRuns; i++) {
    store.similaritySearch(request);
}

List<Long> samples = new java.util.ArrayList<>();
for (int i = 0; i < measuredRuns; i++) {
    samples.add(measureQueryNanos(store, request));
}

double p50 = percentileMillis(samples, 0.50);
double p95 = percentileMillis(samples, 0.95);
~~~

Chạy cùng số lượt cho cả hai kho. Đổi thứ tự chạy giữa các vòng hoặc xen kẽ SimpleVectorStore và PGvector để tránh một kho luôn được đo trong điều kiện cache nóng còn kho kia luôn chịu điều kiện lạnh. Ghi lại cấu hình máy, CPU, RAM, dung lượng dữ liệu, trạng thái database và mức tải đồng thời.

### Các phép đo nên thu thập

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Nạp dữ liệu | Tổng thời gian, tài liệu/giây, lỗi theo batch | Chi phí đưa dữ liệu vào kho |
| Truy vấn | p50, p95, truy vấn/giây | Độ trễ điển hình và độ trễ đuôi |
| Chất lượng | Precision@K, Recall@K, MRR | Mức phù hợp và thứ hạng kết quả |
| Tài nguyên | Heap, CPU, RAM, dung lượng bảng và chỉ mục | Chi phí lưu trữ và xử lý |
| Độ bền | Kết quả sau restart, khả năng khôi phục backup | Khả năng giữ dữ liệu |
| Vận hành | Connection, lỗi, thời gian rebuild index, backup | Công sức duy trì hệ thống |

## 11. Mở rộng dữ liệu và kiểm tra chỉ mục

Với 10 tài liệu, SimpleVectorStore có thể phản hồi nhanh vì dữ liệu rất nhỏ và không cần round-trip đến database. Điều đó không chứng minh nó sẽ phù hợp với hàng trăm nghìn hoặc hàng triệu vector.

Chạy bộ thử ở các quy mô tăng dần, chẳng hạn:

| Quy mô | Mục tiêu |
|---:|---|
| 100 tài liệu | Kiểm tra luồng và tính đúng đắn |
| 1.000 tài liệu | Quan sát chi phí tăng ban đầu |
| 10.000 tài liệu | Bắt đầu thấy ảnh hưởng của tìm kiếm và bộ nhớ |
| 100.000 tài liệu | Đánh giá giới hạn tài nguyên và cấu hình chỉ mục |

Sinh dữ liệu từ một tập mẫu cố định bằng cách thay biến thể nội dung có kiểm soát. Ghi lại seed, số lượng, độ dài văn bản, số chunk trung bình và số chiều vector. Nếu dữ liệu sinh ra chỉ lặp lại một nội dung với ID khác nhau, kết quả chất lượng không đại diện cho một kho tri thức thực tế.

PGvector có thể dùng chỉ mục HNSW hoặc IVFFlat tùy yêu cầu và cấu hình. Chỉ mục gần đúng thường đánh đổi một phần recall để giảm độ trễ hoặc chi phí tìm kiếm. Vì vậy, khi bật chỉ mục, đo cả chất lượng lẫn hiệu năng. Để có baseline, so sánh với chế độ tìm kiếm chính xác khi backend hỗ trợ, sau đó bật chỉ mục và quan sát thay đổi.

Không nên kết luận HNSW tốt hơn chỉ từ một truy vấn. Thử nhiều truy vấn, nhiều mức topK, nhiều quy mô dữ liệu và các tham số index phù hợp. Ghi lại thời gian tạo chỉ mục, kích thước chỉ mục và ảnh hưởng của cập nhật/xóa.

Với PGvector, dùng EXPLAIN (ANALYZE, BUFFERS) trên truy vấn tương ứng để kiểm tra kế hoạch thực thi khi cần chẩn đoán. Xác minh PostgreSQL có sử dụng chỉ mục dự kiến hay đang quét tuần tự. Planner có thể chọn sequential scan khi bảng nhỏ hoặc thống kê cho thấy cách đó rẻ hơn; điều này không nhất thiết là lỗi.

## 12. Kiểm tra độ bền sau khi khởi động lại

Độ bền là khác biệt quan trọng giữa hai lựa chọn. Thực hiện phép thử:

1. Nạp cùng tập dữ liệu vào hai kho.
2. Ghi lại một truy vấn và danh sách ID kết quả của từng kho.
3. Dừng ứng dụng.
4. Khởi động lại ứng dụng với cùng cấu hình.
5. Chạy lại truy vấn và ghi nhận kết quả.

SimpleVectorStore mới được tạo trong bộ nhớ thường không còn dữ liệu của instance trước. Nếu ứng dụng có tự lưu hoặc nạp lại dữ liệu cho SimpleVectorStore, ghi rõ cơ chế đó trong kết quả; đây là chức năng bổ sung của ứng dụng.

PGvector giữ dữ liệu trong PostgreSQL qua lần khởi động lại ứng dụng. Kết quả vẫn phụ thuộc database volume, chính sách backup, migration, schema và việc không xóa dữ liệu trong lúc thử nghiệm. Kiểm tra trực tiếp bảng dữ liệu và truy vấn sau restart để xác nhận.

Một phép thử bổ sung là backup database, khôi phục vào môi trường khác và chạy lại truy vấn. Phép thử này giúp đánh giá quy trình vận hành chứ không chỉ khả năng lưu vector.

## 13. Bảng ghi kết quả thực nghiệm

Điền số đo sau khi chạy trong cùng môi trường. Ghi rõ model embedding và phiên bản Spring AI để người khác có thể lặp lại.

| Hạng mục | SimpleVectorStore | PGvector |
|---|---:|---:|
| Số tài liệu đã nạp |  |  |
| Số chiều embedding |  |  |
| Thời gian nạp toàn bộ (ms) |  |  |
| Tài liệu nạp mỗi giây |  |  |
| Precision@5 |  |  |
| Recall@5 |  |  |
| MRR |  |  |
| Độ trễ truy vấn p50 (ms) |  |  |
| Độ trễ truy vấn p95 (ms) |  |  |
| Bộ nhớ/heap hoặc dung lượng lưu trữ |  |  |
| Kết quả sau restart |  |  |
| Filter metadata |  |  |

Phần mô tả môi trường cần ghi thêm:

- Phiên bản Java, Spring Boot, Spring AI và PostgreSQL/PGvector.
- Embedding model và kích thước vector.
- Metric, loại chỉ mục, topK, threshold và biểu thức filter.
- Số truy vấn, số vòng warm-up, số vòng đo và mức tải đồng thời.
- CPU, RAM, ổ đĩa, trạng thái cache và cấu hình connection pool.

Không so sánh số đo từ hai máy hoặc hai thời điểm tải khác nhau mà không nêu rõ điều kiện. Nếu chạy trên máy cá nhân, ghi đó là kết quả lab và không dùng như cam kết hiệu năng production.

## 14. Đọc kết quả và chọn giải pháp

Một số tình huống thường gặp:

**SimpleVectorStore nhanh hơn ở tập dữ liệu nhỏ.** Đây là kết quả có thể xảy ra vì không có kết nối database và overhead mạng. Hãy kiểm tra thêm RAM, thời gian khởi động, dữ liệu sau restart và khi tăng số vector. Với prototype hoặc test nhỏ, sự đơn giản này có thể là lợi thế.

**PGvector chậm hơn trong lần chạy đầu.** Có thể do tạo connection, khởi tạo schema, extension, nạp dữ liệu hoặc xây chỉ mục. Đo riêng thời gian khởi tạo, thời gian nạp và thời gian truy vấn sau warm-up để tránh gộp các giai đoạn.

**PGvector nhanh hơn khi dữ liệu tăng.** Điều này có thể xuất hiện khi chỉ mục vector và cấu hình database phù hợp. Xác minh kế hoạch truy vấn, độ trễ p95, recall và chi phí tài nguyên; một chỉ mục gần đúng có thể giảm độ trễ nhưng làm thay đổi kết quả.

**Hai kho trả về thứ hạng khác nhau.** Kiểm tra model, vector dimensions, metric, threshold, filter, dữ liệu đầu vào và cấu hình index. Nếu tất cả giống nhau, dùng tập truy vấn có nhãn để xác định khác biệt có ảnh hưởng đến sản phẩm hay không.

**Recall thấp ở cả hai kho.** Vấn đề có thể nằm ở dữ liệu, cách chunk, câu hỏi, model embedding hoặc metadata filter. Thử xem nội dung chunk có đủ ngữ cảnh không, query có diễn đạt cùng khái niệm với tài liệu không và threshold có loại bỏ kết quả phù hợp không.

**PGvector trả về ít kết quả sau khi bật filter.** Xác minh metadata có mặt trên mọi chunk, kiểu dữ liệu giống nhau và biểu thức filter được hỗ trợ. Thử truy vấn không filter để tách lỗi dữ liệu khỏi lỗi filter.

**Kết quả sau restart khác trước restart.** Kiểm tra việc nạp lại dữ liệu, thay đổi model, thay đổi phiên bản tài liệu, index generation và quá trình cập nhật database. Với SimpleVectorStore, xác nhận ứng dụng có thực hiện load dữ liệu sau khi khởi động hay không.

### Tiêu chí lựa chọn

Chọn SimpleVectorStore khi bạn cần một môi trường đơn giản để học API, kiểm thử luồng xử lý, tạo prototype hoặc làm việc với tập dữ liệu nhỏ không yêu cầu lưu bền vững. Nó giảm số thành phần phải vận hành và giúp tập trung vào pipeline embedding, chunking và retrieval.

Chọn PGvector khi ứng dụng cần dữ liệu tồn tại qua lần triển khai, cần tích hợp với PostgreSQL hiện có, cần quản trị backup, quyền truy cập, metadata và chỉ mục. Cần tính cả chi phí vận hành database, kết nối, schema, migration, dung lượng và giám sát.

Trong một số hệ thống, hai kho phục vụ hai môi trường khác nhau: SimpleVectorStore cho unit test hoặc demo, PGvector cho staging và production. Cùng một abstraction VectorStore giúp giữ cách gọi tương đối thống nhất, nhưng không loại bỏ khác biệt về hiệu năng, filter, persistence và đặc tính backend. Luôn kiểm tra hành vi của implementation thực tế.

## 15. Các lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không tạo được kết nối PostgreSQL | URL, credential, port hoặc container chưa sẵn sàng | Kiểm tra healthcheck, JDBC URL và log kết nối |
| Không tìm thấy kiểu vector | Extension chưa được cài hoặc tạo trong database hiện tại | Chạy truy vấn kiểm tra pg_extension và CREATE EXTENSION |
| Lỗi dimension mismatch | Kích thước cột vector khác output của model | Kiểm tra dimensions trong model và schema PGvector |
| Lỗi khi tạo chỉ mục | Phiên bản PGvector, quyền hoặc cấu hình index không phù hợp | Kiểm tra extension version, quyền và tham số index |
| Không có kết quả | Threshold cao, filter sai hoặc dữ liệu chưa nạp | Thử threshold thấp, bỏ filter có kiểm soát và kiểm tra số bản ghi |
| Hai kho có kết quả khác nhiều | Khác model, metric, dữ liệu hoặc index gần đúng | Đối chiếu cấu hình và danh sách ID đầu vào |
| SimpleVectorStore mất dữ liệu | Instance bộ nhớ được tạo lại sau restart | Nạp lại dataset hoặc dùng kho bền vững cho môi trường cần lưu |
| Độ trễ dao động mạnh | Embedding API, cold start, tải máy hoặc connection pool | Đo p50/p95, warm-up và tách thời gian embedding |

Không khắc phục bằng cách chỉ tăng timeout hoặc giảm threshold mà không xác định nguyên nhân. Mỗi thay đổi cấu hình cần được ghi lại để kết quả trước và sau có thể so sánh.

## 16. Bài tập mở rộng

1. Tăng tập dữ liệu từ 100 lên 10.000 tài liệu và vẽ biểu đồ p50/p95 theo quy mô.
2. So sánh PGvector với tìm kiếm chính xác và HNSW; ghi nhận recall cùng độ trễ.
3. Thử topK bằng 3, 5, 10 và xem Precision@K, Recall@K thay đổi thế nào.
4. Thêm metadata tenantId, category, language; kiểm tra filter trên cả hai kho.
5. Thay đổi chunk size và overlap, sau đó đo lại chất lượng truy xuất.
6. Chạy benchmark với một EmbeddingModel kiểm thử xác định để tách biến động của dịch vụ embedding bên ngoài.
7. Thử cập nhật và xóa một sourceVersion, sau đó xác minh không còn chunk cũ trong kết quả tìm kiếm.
8. Khởi động lại ứng dụng và database, rồi đánh giá quy trình phục hồi dữ liệu.

## 17. Checklist hoàn thành lab

- [ ] Đã khởi động PostgreSQL có PGvector và xác nhận extension hoạt động.
- [ ] Hai VectorStore dùng cùng EmbeddingModel và cùng kích thước vector.
- [ ] Đã nạp cùng tài liệu, ID, metadata và phiên bản nguồn vào cả hai kho.
- [ ] Đã chạy cùng truy vấn với cùng topK, threshold, metric và filter.
- [ ] Đã ghi lại ID kết quả theo thứ hạng.
- [ ] Đã tính Precision@K, Recall@K và MRR từ bộ nhãn liên quan độc lập.
- [ ] Đã đo thời gian nạp, p50, p95 và tài nguyên trong điều kiện có mô tả.
- [ ] Đã thử nhiều quy mô dữ liệu và ghi nhận cấu hình chỉ mục PGvector.
- [ ] Đã kiểm tra kết quả sau restart và khả năng phục hồi.
- [ ] Đã nêu rõ giới hạn của phép thử và lý do chọn kho cho từng môi trường.

## 18. Kết luận thực hành

Việc so sánh SimpleVectorStore và PGvector cần bắt đầu từ một bộ dữ liệu, model embedding, metric và truy vấn giống nhau. Đánh giá cả chất lượng kết quả lẫn hiệu năng và độ bền sẽ cho bức tranh đầy đủ hơn một con số latency đơn lẻ.

SimpleVectorStore giúp thử nghiệm nhanh với ít hạ tầng. PGvector phù hợp khi cần lưu vector bền vững trong PostgreSQL và quản lý dữ liệu như một phần của hệ thống vận hành. Kết quả thực nghiệm trên dữ liệu và tải gần với ứng dụng thật sẽ giúp chọn đúng giải pháp cho từng giai đoạn của hệ thống Spring AI.
