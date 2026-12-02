# Tổ chức lớp dịch vụ để tách nghiệp vụ khỏi từng mô hình và kho dữ liệu

Một ứng dụng Spring AI thường bắt đầu bằng cách inject trực tiếp EmbeddingModel và VectorStore vào service hoặc controller. Cách này thuận tiện cho prototype, nhưng khi nghiệp vụ phát triển, cùng một service có thể phải biết provider embedding, cách tạo vector, tên collection, metadata filter, cách retry, quy tắc đổi model và chi tiết của database.

Khi thay embedding provider hoặc vector database, các quyết định hạ tầng lan vào nhiều lớp. Kiểm thử nghiệp vụ cũng khó vì phải dựng model và kho dữ liệu thật. Cách tổ chức phù hợp hơn là đặt lớp dịch vụ ứng dụng ở giữa, mô tả nghiệp vụ bằng các cổng (ports), rồi triển khai các cổng đó bằng adapter sử dụng Spring AI và backend cụ thể.

Mục tiêu là giữ cho nghiệp vụ như lập chỉ mục tài liệu, tìm kiếm tri thức, thay phiên bản nguồn và xóa dữ liệu không phụ thuộc OpenAI, Ollama, PGvector, Qdrant hay Milvus. Spring AI vẫn là công cụ tích hợp quan trọng ở tầng adapter; nó không cần trở thành ngôn ngữ của toàn bộ nghiệp vụ.

## 1. Vấn đề khi service phụ thuộc trực tiếp vào provider và vector store

Một service đơn giản có thể trông như sau:

~~~java
@Service
public class KnowledgeService {

    private final EmbeddingModel embeddingModel;
    private final VectorStore vectorStore;

    public KnowledgeService(
            EmbeddingModel embeddingModel,
            VectorStore vectorStore) {
        this.embeddingModel = embeddingModel;
        this.vectorStore = vectorStore;
    }

    public void index(String text) {
        float[] vector = embeddingModel.embed(text);
        Document document = new Document(text);
        vectorStore.add(List.of(document));
    }

    public List<Document> search(String query) {
        return vectorStore.similaritySearch(query);
    }
}
~~~

Ví dụ trên còn có một điểm không nhất quán: phương thức index tự tạo vector nhưng lại gọi add, trong khi add của VectorStore thường tự tạo embedding bằng model được cấu hình bên trong store. Vector vừa tính có thể không được sử dụng. Nếu muốn ghi vector đã tính, cần API upsert với EmbeddedDocument ở store hỗ trợ thao tác này, hoặc để VectorStore sở hữu hoàn toàn bước embedding.

Khi logic ứng dụng phát triển, service thường bắt đầu chứa thêm các quyết định như:

- Chọn model theo tenant hoặc loại tài liệu.
- Kiểm tra dimension và embedding profile.
- Chọn collection hoặc namespace.
- Tạo metadata filter và tenant scope.
- Chia batch, retry và xử lý rate limit.
- Xóa chunk cũ trước khi ghi chunk mới.
- Đo latency và chi phí của provider.
- Xử lý khác biệt API giữa các vector database.

Đây là dấu hiệu service đang gánh cả nghiệp vụ lẫn tích hợp hạ tầng. Khi đổi provider hoặc database, nhiều đoạn nghiệp vụ có nguy cơ phải sửa theo.

## 2. Phân chia trách nhiệm giữa các lớp

Một cấu trúc có thể áp dụng là Ports and Adapters (Hexagonal Architecture), kết hợp application service và domain model.

~~~mermaid
flowchart TB
    subgraph IN["Inbound adapters"]
        HTTP["REST Controller"]
        JOB["Queue / Batch Worker"]
    end

    subgraph APP["Application layer"]
        UC1["IndexKnowledgeSource"]
        UC2["SearchKnowledge"]
        UC3["DeleteKnowledgeSource"]
        PORTS["Outbound ports"]
    end

    subgraph DOMAIN["Domain"]
        RULES["Chunk identity / version / policy"]
        MODEL["KnowledgeSource / Chunk / SearchScope"]
    end

    subgraph OUT["Infrastructure adapters"]
        EMB["Spring AI EmbeddingModel adapter"]
        VS["Spring AI VectorStore adapter"]
        STORE["PGvector / Qdrant / Milvus"]
        PROVIDER["OpenAI / Ollama / other provider"]
    end

    HTTP --> UC1
    HTTP --> UC2
    JOB --> UC1
    JOB --> UC3
    UC1 --> DOMAIN
    UC2 --> DOMAIN
    UC3 --> DOMAIN
    UC1 --> PORTS
    UC2 --> PORTS
    UC3 --> PORTS
    PORTS --> EMB
    PORTS --> VS
    EMB --> PROVIDER
    VS --> STORE
~~~

Mỗi lớp có một trách nhiệm cụ thể:

| Lớp | Trách nhiệm | Ví dụ |
|---|---|---|
| Inbound adapter | Chuyển HTTP, message hoặc batch command thành lời gọi use case | REST controller, queue listener |
| Application service | Điều phối một ca sử dụng và áp dụng transaction/workflow phù hợp | IndexKnowledgeSource, SearchKnowledge |
| Domain | Mô tả quy tắc nghiệp vụ và các khái niệm độc lập hạ tầng | Chunk identity, source version, access scope |
| Outbound port | Định nghĩa khả năng mà use case cần từ bên ngoài | EmbeddingPort, VectorSearchPort |
| Infrastructure adapter | Chuyển port thành lời gọi công nghệ cụ thể | SpringAiEmbeddingAdapter, QdrantVectorAdapter |
| Configuration | Ghép implementation, model và store thành ứng dụng chạy được | Spring @Configuration, properties, qualifiers |

Dependency hướng vào application/domain. Adapter phụ thuộc vào các abstraction mà nó triển khai. Domain không import package của Spring AI, SDK provider hoặc client database.

## 3. Bắt đầu từ ca sử dụng, không bắt đầu từ database

Một ca sử dụng biểu diễn kết quả mà sản phẩm cần đạt. Ví dụ:

- Lập chỉ mục một tài liệu đã được phê duyệt.
- Tìm kiếm các đoạn tri thức trong phạm vi người dùng được phép.
- Xóa toàn bộ chunk thuộc một phiên bản nguồn.
- Tái lập chỉ mục một nguồn khi embedding profile thay đổi.

Các use case này không cần biết dữ liệu được lưu ở collection nào. Chúng cần những khả năng như tạo embedding, ghi vector, tìm kiếm, kiểm tra quyền và quản lý trạng thái nguồn.

Một use case có thể được mô tả bằng command và result:

~~~java
public record IndexKnowledgeCommand(
    String tenantId,
    String sourceId,
    String sourceVersion,
    String content
) {}

public record IndexKnowledgeResult(
    String sourceId,
    int indexedChunks,
    String embeddingProfile
) {}
~~~

Trong ứng dụng thực tế, tenantId phải được lấy từ principal đã xác thực hoặc một context đáng tin cậy. Nếu command đến từ queue, worker phải kiểm tra nguồn phát và quyền của message trước khi xử lý.

## 4. Thiết kế domain model độc lập với Spring AI

Domain model nên giữ các khái niệm có ý nghĩa với nghiệp vụ. Ví dụ, một chunk được tạo từ nguồn tài liệu và có phiên bản rõ ràng:

~~~java
import java.util.Map;

public record KnowledgeChunk(
    String id,
    String tenantId,
    String sourceId,
    String sourceVersion,
    int ordinal,
    String content,
    String contentHash,
    Map<String, Object> attributes
) {}
~~~

Embedding cũng có thể được mô tả bằng một kiểu nội bộ, gắn với profile đã tạo ra nó:

~~~java
public record EmbeddingProfile(
    String id,
    String model,
    String modelVersion,
    int dimensions,
    String inputMode
) {}

public record EmbeddingVector(
    float[] values,
    EmbeddingProfile profile
) {
    public EmbeddingVector {
        if (values == null || values.length == 0) {
            throw new IllegalArgumentException("Embedding must not be empty");
        }
        values = values.clone();
        if (profile == null || values.length != profile.dimensions()) {
            throw new IllegalArgumentException("Embedding profile mismatch");
        }
    }

    @Override
    public float[] values() {
        return values.clone();
    }
}
~~~

Đây là model minh họa. Với hệ thống cần bất biến chặt hơn, nên dùng kiểu vector có defensive copy cho cả input và output, đồng thời kiểm tra giá trị NaN hoặc infinity.

EmbeddingProfile không chỉ là tên model. Hai model có cùng dimension vẫn có thể tạo ra vector space khác nhau. Khi ghi vector, cần lưu model, version, dimension, input mode và các cấu hình ảnh hưởng embedding. Không trộn vector từ hai embedding space chỉ vì số chiều bằng nhau.

Domain không nên biết org.springframework.ai.document.Document. Adapter sẽ chuyển KnowledgeChunk thành Document và chuyển kết quả tìm kiếm về kiểu nội bộ.

## 5. Định nghĩa outbound ports

Port chỉ mô tả những gì application service cần. Không đưa QdrantClient, PgVectorStore, EmbeddingModel hoặc SDK provider vào chữ ký của port.

Ví dụ các port:

~~~java
import java.util.List;

public interface TextEmbeddingPort {
    EmbeddingVector embedDocument(String text, EmbeddingProfile profile);

    EmbeddingVector embedQuery(String query, EmbeddingProfile profile);
}

public interface VectorIndexPort {
    void upsert(KnowledgeChunk chunk, EmbeddingVector embedding);

    List<KnowledgeSearchHit> search(
        EmbeddingVector queryEmbedding,
        SearchScope scope,
        int topK
    );

    void deleteBySource(
        String tenantId,
        String sourceId,
        String sourceVersion
    );
}

public interface ChunkingPort {
    List<KnowledgeChunk> split(
        String tenantId,
        String sourceId,
        String sourceVersion,
        String content
    );
}
~~~

Các kiểu nội bộ đi kèm:

~~~java
import java.util.Map;

public record SearchScope(
    String tenantId,
    Map<String, Object> filters
) {}

public record KnowledgeSearchHit(
    String chunkId,
    String sourceId,
    String content,
    double score,
    Map<String, Object> attributes
) {}
~~~

Không nhất thiết phải tạo port cho mọi class. Chỉ tạo abstraction ở ranh giới có khả năng thay đổi, có yêu cầu kiểm thử độc lập hoặc có nhiều implementation thực sự. Một interface chỉ bọc một class mà không tạo ra ranh giới có ý nghĩa sẽ làm code dài hơn mà không tăng tính linh hoạt.

## 6. Tách embedding model khỏi nghiệp vụ

Spring AI cung cấp EmbeddingModel với các thao tác như embed(String), embed(Document), embed(List<String>) và embedForResponse(...). Interface này tạo ranh giới portable giữa ứng dụng và các embedding provider.

Adapter triển khai TextEmbeddingPort có thể inject một EmbeddingModel cụ thể:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;

public class SpringAiTextEmbeddingAdapter implements TextEmbeddingPort {

    private final EmbeddingModel embeddingModel;
    private final EmbeddingProfile configuredProfile;

    public SpringAiTextEmbeddingAdapter(
            EmbeddingModel embeddingModel,
            EmbeddingProfile configuredProfile) {
        this.embeddingModel = embeddingModel;
        this.configuredProfile = configuredProfile;
    }

    @Override
    public EmbeddingVector embedDocument(
            String text,
            EmbeddingProfile profile) {
        assertProfile(profile);
        return new EmbeddingVector(
            embeddingModel.embed(text),
            configuredProfile
        );
    }

    @Override
    public EmbeddingVector embedQuery(
            String query,
            EmbeddingProfile profile) {
        assertProfile(profile);
        return new EmbeddingVector(
            embeddingModel.embed(query),
            configuredProfile
        );
    }

    private void assertProfile(EmbeddingProfile requested) {
        if (!configuredProfile.id().equals(requested.id())) {
            throw new IllegalArgumentException(
                "Embedding profile is not configured in this adapter");
        }
    }
}
~~~

Ví dụ giả định một adapter được cấu hình cho một profile. Nếu ứng dụng hỗ trợ nhiều profile, có thể dùng registry ánh xạ profile ID sang adapter/model đã được cấu hình. Không nhận tên bean hoặc tên model tùy ý từ client để tạo kết nối provider mới theo request.

Có thể dùng qualifier khi Spring context chứa nhiều EmbeddingModel:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EmbeddingConfiguration {

    @Bean
    @Qualifier("knowledgeEmbeddingModel")
    TextEmbeddingPort knowledgeEmbeddingPort(
            @Qualifier("knowledgeModel") EmbeddingModel model) {
        return new SpringAiTextEmbeddingAdapter(
            model,
            new EmbeddingProfile(
                "knowledge-v1",
                "configured-provider-model",
                "version-1",
                1536,
                "document-and-query"
            )
        );
    }
}
~~~

Tên model, dimension và version ở ví dụ phải lấy từ cấu hình đã xác thực của môi trường. Không hard-code thông tin minh họa thành cấu hình production.

## 7. Tách vector database khỏi nghiệp vụ

VectorIndexPort biểu diễn các thao tác nghiệp vụ cần thiết: ghi hoặc thay thế chunk, tìm kiếm theo vector và xóa theo nguồn. Adapter sẽ chuyển chúng thành API của Spring AI hoặc native database client.

Một adapter dùng VectorStore có thể trông như sau:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public class SpringAiVectorIndexAdapter {

    private final VectorStore vectorStore;

    public SpringAiVectorIndexAdapter(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void upsert(KnowledgeChunk chunk, EmbeddingVector embedding) {
        Map<String, Object> metadata = new java.util.HashMap<>(
            chunk.attributes()
        );
        metadata.put("tenant_id", chunk.tenantId());
        metadata.put("source_id", chunk.sourceId());
        metadata.put("source_version", chunk.sourceVersion());
        metadata.put("chunk_ordinal", chunk.ordinal());
        metadata.put("content_hash", chunk.contentHash());
        metadata.put("embedding_profile", embedding.profile().id());

        Document document = new Document(
            chunk.id(),
            chunk.content(),
            metadata
        );

        vectorStore.upsert(List.of(
            new org.springframework.ai.vectorstore.EmbeddedDocument(
                document,
                embedding.values()
            )
        ));
    }

    // Ví dụ chỉ minh họa method ghi. Adapter hoàn chỉnh triển khai thêm
    // search và deleteBySource theo capability của backend.
}
~~~

Đây là adapter minh họa cho VectorStore có hỗ trợ upsert với EmbeddedDocument. Không phải mọi implementation VectorStore đều hỗ trợ upsert hoặc search bằng query embedding. Phải kiểm tra capability của store đang dùng. Nếu backend không hỗ trợ, adapter có thể dùng API native hoặc chuyển sang chiến lược store-managed embedding.

Ví dụ chỉ tập trung vào mapping của thao tác upsert. Trong ứng dụng hoàn chỉnh, đăng ký adapter ở composition root bằng @Bean hoặc component scanning, rồi triển khai đầy đủ search và deleteBySource theo contract của VectorIndexPort.

Adapter không nên âm thầm bỏ qua embedding profile. Nếu index đã chứa vector profile A mà use case gửi profile B, adapter phải từ chối hoặc route sang index tương ứng.

## 8. Hai cách phân chia trách nhiệm embedding

Spring AI VectorStore có thể tự gọi EmbeddingModel khi thêm Document. Điều này tạo ra hai cách tổ chức hợp lệ, nhưng cần chọn rõ một cách cho mỗi luồng.

| Cách | Ai tạo embedding? | API ghi | Khi phù hợp |
|---|---|---|---|
| Store-managed embedding | VectorStore dùng EmbeddingModel được cấu hình bên trong | VectorStore.add(documents) | Muốn cấu hình đơn giản và một profile cố định |
| Application-managed embedding | Application gọi TextEmbeddingPort | VectorStore.upsert(EmbeddedDocument) hoặc native API | Cần quản lý profile, batch, cache embedding hoặc pipeline độc lập |

### 8.1. Store-managed embedding

Use case chỉ gửi document qua VectorIndexPort. Adapter chuyển thành Document rồi gọi VectorStore.add. VectorStore sử dụng EmbeddingModel mà nó được cấu hình.

Ưu điểm của store-managed embedding:

- Ít bước tích hợp.
- Store quản lý việc tạo embedding khi ghi.
- Hạn chế nguy cơ ứng dụng tạo vector rồi lại yêu cầu store tạo vector lần nữa.

Giới hạn của store-managed embedding:

- EmbeddingModel gắn với cấu hình store.
- Việc đổi model có thể kéo theo cấu hình store và index.
- Khó quản lý nhiều embedding profile trong cùng một luồng nếu adapter không hỗ trợ route.

### 8.2. Application-managed embedding

Application gọi TextEmbeddingPort, nhận EmbeddingVector rồi gửi document/vector tới VectorIndexPort. Adapter có thể dùng EmbeddedDocument và VectorStore.upsert nếu backend hỗ trợ.

Ưu điểm của application-managed embedding:

- Application kiểm soát profile và provenance.
- Có thể cache, batch hoặc tạo embedding trước khi ghi.
- Có thể tách provider embedding và vector database rõ hơn.

Giới hạn của application-managed embedding:

- Application phải đảm bảo dimension và vector space tương thích.
- Không phải mọi VectorStore đều hỗ trợ upsert hoặc query bằng vector.
- Cần xử lý đúng query embedding cùng profile với document embedding.

Không gọi embed() rồi lại dùng add() nếu store sẽ tự embed lần nữa. Cách đó có thể tạo chi phí provider gấp đôi và thậm chí ghi bằng model khác với model đã dùng ở bước kiểm tra.

## 9. Tổ chức application service cho ingestion

Application service điều phối nghiệp vụ: kiểm tra đầu vào, chia chunk, chọn profile, tạo embedding, ghi index và cập nhật trạng thái nguồn.

~~~java
import java.util.List;

import org.springframework.stereotype.Service;

@Service
public class IndexKnowledgeSource {

    private final ChunkingPort chunkingPort;
    private final TextEmbeddingPort embeddingPort;
    private final VectorIndexPort vectorIndex;
    private final EmbeddingProfileResolver profileResolver;

    public IndexKnowledgeSource(
            ChunkingPort chunkingPort,
            TextEmbeddingPort embeddingPort,
            VectorIndexPort vectorIndex,
            EmbeddingProfileResolver profileResolver) {
        this.chunkingPort = chunkingPort;
        this.embeddingPort = embeddingPort;
        this.vectorIndex = vectorIndex;
        this.profileResolver = profileResolver;
    }

    public IndexKnowledgeResult execute(IndexKnowledgeCommand command) {
        EmbeddingProfile profile = profileResolver.resolve(
            command.tenantId(),
            command.sourceId()
        );

        List<KnowledgeChunk> chunks = chunkingPort.split(
            command.tenantId(),
            command.sourceId(),
            command.sourceVersion(),
            command.content()
        );

        for (KnowledgeChunk chunk : chunks) {
            EmbeddingVector embedding =
                embeddingPort.embedDocument(chunk.content(), profile);

            vectorIndex.upsert(chunk, embedding);
        }

        return new IndexKnowledgeResult(
            command.sourceId(),
            chunks.size(),
            profile.id()
        );
    }
}
~~~

Đây là luồng minh họa đồng bộ. Với tài liệu lớn, nên chia thành batch và xử lý bằng worker. Cần checkpoint để có thể tiếp tục sau lỗi mà không tạo duplicate.

Không nên đặt một transaction database bao trùm lời gọi embedding provider và vector database từ xa. Transaction của relational database không tự rollback được request đã gửi tới provider hoặc vector store. Dùng trạng thái workflow, outbox, idempotency key và bước xác minh để điều phối các hệ thống độc lập.

## 10. Tổ chức application service cho retrieval

Retrieval service chỉ cần port tìm kiếm. Nó không cần biết Qdrant dùng collection nào hoặc PGvector xây dựng SQL ra sao.

~~~java
import java.util.List;

import org.springframework.stereotype.Service;

@Service
public class SearchKnowledge {

    private final TextEmbeddingPort embeddingPort;
    private final VectorIndexPort vectorIndex;
    private final EmbeddingProfileResolver profileResolver;
    private final SearchScopeResolver scopeResolver;

    public SearchKnowledge(
            TextEmbeddingPort embeddingPort,
            VectorIndexPort vectorIndex,
            EmbeddingProfileResolver profileResolver,
            SearchScopeResolver scopeResolver) {
        this.embeddingPort = embeddingPort;
        this.vectorIndex = vectorIndex;
        this.profileResolver = profileResolver;
        this.scopeResolver = scopeResolver;
    }

    public List<KnowledgeSearchHit> execute(SearchKnowledgeQuery query) {
        EmbeddingProfile profile = profileResolver.resolveForQuery(
            query.tenantId(),
            query.useCase()
        );

        SearchScope scope = scopeResolver.resolve(query);

        EmbeddingVector queryVector =
            embeddingPort.embedQuery(query.text(), profile);

        return vectorIndex.search(
            queryVector,
            scope,
            query.topK()
        );
    }
}
~~~

SearchScopeResolver phải tạo phạm vi từ principal đã xác thực, tenant context và ACL policy. Không tin tenant ID hoặc filter expression tự do từ client. Mọi nhánh dense, sparse, lexical hoặc reranking đều phải giữ cùng quyền truy cập.

Nếu dùng store-managed embedding, port tìm kiếm có thể nhận query text thay vì EmbeddingVector, còn adapter gọi VectorStoreRetriever. Nếu dùng application-managed embedding, adapter cần hỗ trợ query embedding hoặc native search API. Hai chiến lược không nên trộn lẫn ngẫu nhiên trong cùng một index.

## 11. Tách controller khỏi nghiệp vụ

Controller chỉ chuyển HTTP request thành command/query và chuyển kết quả use case thành response. Nó không gọi provider hoặc vector store trực tiếp.

~~~java
import java.util.List;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/knowledge")
public class KnowledgeController {

    private final IndexKnowledgeSource indexUseCase;
    private final SearchKnowledge searchUseCase;

    public KnowledgeController(
            IndexKnowledgeSource indexUseCase,
            SearchKnowledge searchUseCase) {
        this.indexUseCase = indexUseCase;
        this.searchUseCase = searchUseCase;
    }

    @PostMapping("/sources")
    public ResponseEntity<IndexKnowledgeResult> index(
            @RequestBody IndexSourceRequest request) {

        IndexKnowledgeCommand command = new IndexKnowledgeCommand(
            request.tenantId(),
            request.sourceId(),
            request.version(),
            request.content()
        );

        return ResponseEntity.accepted().body(
            indexUseCase.execute(command)
        );
    }

    @PostMapping("/search")
    public ResponseEntity<List<KnowledgeSearchHit>> search(
            @RequestBody SearchRequestDto request) {

        SearchKnowledgeQuery query = new SearchKnowledgeQuery(
            request.tenantId(),
            request.query(),
            request.useCase(),
            request.topK()
        );

        return ResponseEntity.ok(searchUseCase.execute(query));
    }
}
~~~

Trong production, controller cần lấy tenant từ security principal thay vì tin request body. DTO chỉ chứa dữ liệu đầu vào mà người dùng được phép cung cấp. Authorization và validation diễn ra trước khi gọi use case.

## 12. Chọn model và store bằng cấu hình

Một ứng dụng có thể cần nhiều embedding model hoặc vector store. Không nên rải tên bean, model ID và collection name trong nghiệp vụ.

Dùng cấu hình có kiểu:

~~~yaml
app:
  knowledge:
    embedding:
      default-profile: knowledge-v1
      profiles:
        knowledge-v1:
          model: provider-model-a
          dimensions: 1536
          version: model-version-a
    vector-index:
      backend: pgvector
      collection: knowledge
      schema-version: 3
      default-top-k: 10
~~~

Cấu hình thực tế có thể ánh xạ thành @ConfigurationProperties:

~~~java
import java.util.Map;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.knowledge")
public record KnowledgeProperties(
    EmbeddingSettings embedding,
    VectorIndexSettings vectorIndex
) {
    public record EmbeddingSettings(
        String defaultProfile,
        Map<String, EmbeddingProfileSettings> profiles
    ) {}

    public record EmbeddingProfileSettings(
        String model,
        int dimensions,
        String version
    ) {}

    public record VectorIndexSettings(
        String backend,
        String collection,
        int schemaVersion,
        int defaultTopK
    ) {}
}
~~~

Composition root của Spring tạo các bean và inject đúng adapter. Có thể dùng @Qualifier, @Primary hoặc một registry có kiểu để phân biệt các implementation. Không chọn bean bằng chuỗi tùy ý trong từng use case.

Một resolver có thể chọn profile dựa trên use case, tenant plan hoặc loại dữ liệu. Resolver phải áp dụng danh sách profile được cho phép và trả về cấu hình đã được kiểm tra. Không cho request tùy ý thay model provider, endpoint hoặc secret.

## 13. Thay embedding provider mà không thay nghiệp vụ

Khi thay OpenAI Embeddings bằng Ollama hoặc provider khác, thay đổi chủ yếu nằm ở cấu hình và adapter.

Tuy nhiên, thay provider không có nghĩa các vector cũ và mới tương thích. Cần kiểm tra:

- Dimension có giống nhau không.
- Embedding space có giống nhau không.
- Model version và tokenizer có thay đổi không.
- Input mode cho document/query có tương thích không.
- Normalization và distance metric có phù hợp không.
- Vector database có schema hoặc index yêu cầu dimension cố định không.

Nếu embedding space thay đổi, cần tạo index/profile mới và re-embed corpus theo quy trình có kiểm soát. Không ghi vector mới đè vào index cũ chỉ vì dimension giống nhau.

Một cách an toàn là lưu embedding_profile trong metadata và dùng profile ID để route search đến đúng index. Trong thời gian migration, có thể duy trì index cũ và mới song song, so sánh kết quả, rồi chuyển traffic sau khi đánh giá đạt yêu cầu.

## 14. Thay vector database mà không thay nghiệp vụ

Nếu application service phụ thuộc VectorIndexPort, có thể thay adapter:

| Nghiệp vụ | Adapter A | Adapter B |
|---|---|---|
| Upsert chunk | PgVectorIndexAdapter | QdrantVectorIndexAdapter |
| Search vector | PgVectorIndexAdapter | QdrantVectorIndexAdapter |
| Delete source | SQL/PGvector | Qdrant payload filter |
| Metadata filter | PostgreSQL predicate | Qdrant payload filter |
| Index lifecycle | SQL migration | Collection/shard management |

Các backend có khác biệt về filter expression, ID type, upsert, delete visibility, consistency và native search. Adapter phải chuyển semantics rõ ràng. Không giả định một lệnh Spring AI portable có cùng guarantee vận hành ở mọi database.

Spring AI VectorStore là abstraction hữu ích để dùng các backend khác nhau. Nhưng khi nghiệp vụ cần tính năng riêng như Qdrant named vectors, native hybrid query, Milvus partition key hoặc một transaction strategy của PostgreSQL, có thể mở rộng adapter bằng native client. Không để native type rò ra application/domain.

## 15. Quản lý ID, version và metadata ở một nơi

Một lớp dịch vụ nên áp dụng quy tắc ID và metadata thống nhất trước khi gọi adapter.

Metadata hữu ích cho vận hành:

| Trường | Mục đích |
|---|---|
| tenant_id | Phạm vi tenant |
| source_id | Tài liệu nguồn |
| source_version | Phiên bản nguồn |
| chunk_id | Định danh chunk ổn định |
| chunk_ordinal | Vị trí chunk |
| content_hash | Phát hiện nội dung không đổi |
| embedding_profile | Model/profile đã tạo vector |
| schema_version | Phiên bản cấu trúc metadata |
| indexed_at | Thời điểm lập chỉ mục |

Tạo chunk ID ổn định từ tenant, source, source version và chunk ordinal hoặc content hash. Chọn công thức ID phù hợp với giới hạn của backend; một số store yêu cầu UUID. Adapter có thể ánh xạ ID nghiệp vụ sang ID vật lý và lưu khóa gốc trong metadata.

Không để mỗi adapter tự nghĩ một cách tạo ID khác nhau. Nếu đổi backend, ID ổn định giúp migration và đối chiếu dữ liệu dễ hơn.

## 16. Ranh giới transaction và tính nhất quán

Embedding provider và vector database thường là hệ thống từ xa. Không thể giả định một transaction Spring @Transactional bao trùm cả hai.

Một ingestion workflow an toàn có thể gồm:

1. Ghi nhận source version và trạng thái PENDING.
2. Tạo chunk với ID ổn định.
3. Tạo embedding theo profile.
4. Upsert từng batch.
5. Ghi checkpoint và số chunk đã hoàn tất.
6. Xác minh số lượng hoặc đọc lại một số ID theo yêu cầu.
7. Chuyển source version sang ACTIVE.
8. Xóa phiên bản cũ sau khi phiên bản mới đã sẵn sàng.

Nếu bước ghi thất bại giữa chừng, retry phải dùng cùng ID để tránh duplicate. Nếu cần bảo đảm phát sự kiện, dùng transactional outbox ở database nghiệp vụ. Worker đọc event, thực hiện indexing idempotent rồi cập nhật trạng thái.

Khi thay index, dùng generation/version để retrieval chỉ đọc generation đã được publish. Điều này tránh trả kết quả trộn giữa corpus cũ và mới trong lúc backfill.

## 17. Tách policy khỏi adapter

Một số quy tắc có tính nghiệp vụ hoặc bảo mật:

- Tenant nào được truy cập nguồn nào.
- Tài liệu nào được phép lập chỉ mục.
- Metadata nào được phép đưa vào embedding.
- Người dùng có thể tìm kiếm loại dữ liệu nào.
- TopK tối đa theo use case.
- Embedding profile nào được phép dùng cho từng tenant.
- Khi nào source version được coi là searchable.

Các policy này nên nằm trong application/domain hoặc một authorization service có hợp đồng rõ. Adapter chỉ thực thi filter và truy vấn mà application yêu cầu.

Không để adapter tự quyết định tenant mặc định hoặc tự mở rộng phạm vi search khi filter bị thiếu. Thiếu scope phải fail closed.

## 18. Kiểm thử theo từng ranh giới

Tách lớp giúp kiểm thử nhanh mà không cần gọi provider hoặc database trong mọi test.

| Loại test | Thành phần | Mục tiêu |
|---|---|---|
| Unit test domain | Chunk ID, version, embedding profile | Kiểm tra quy tắc và invariant |
| Application test | IndexKnowledgeSource, SearchKnowledge | Kiểm tra orchestration và thứ tự gọi port |
| Adapter test | SpringAiTextEmbeddingAdapter | Kiểm tra mapping và xử lý lỗi provider |
| Vector store integration | PgVectorIndexAdapter hoặc QdrantVectorIndexAdapter | Kiểm tra ID, filter, upsert, search, delete |
| Contract test | Tất cả implementation của VectorIndexPort | Đảm bảo adapter giữ cùng semantics nghiệp vụ |
| End-to-end test | API, worker, embedding và vector store | Kiểm tra workflow thực tế |

Trong application unit test, thay port bằng fake hoặc mock:

~~~java
class FakeEmbeddingPort implements TextEmbeddingPort {

    @Override
    public EmbeddingVector embedDocument(
            String text,
            EmbeddingProfile profile) {
        return fakeVector(text, profile);
    }

    @Override
    public EmbeddingVector embedQuery(
            String query,
            EmbeddingProfile profile) {
        return fakeVector(query, profile);
    }

    private EmbeddingVector fakeVector(
            String text,
            EmbeddingProfile profile) {
        float[] vector = new float[profile.dimensions()];
        vector[0] = text.length();
        return new EmbeddingVector(vector, profile);
    }
}
~~~

Fake này chỉ dùng để kiểm tra orchestration, không dùng để đánh giá chất lượng semantic search. Retrieval integration test phải dùng vector store thật hoặc một test adapter có semantics tương đương cho filter và ranking.

Contract test nên kiểm tra:

- Upsert cùng ID có thay thế đúng chunk không.
- Search có giữ tenant và metadata filter không.
- Delete theo source không ảnh hưởng tenant hoặc source khác không.
- Dimension mismatch bị từ chối như thế nào.
- Search dùng đúng embedding profile không.
- Retry có tạo duplicate không.
- Backend trả lỗi timeout hoặc unavailable được chuyển thành application error phù hợp không.

## 19. Xử lý lỗi, retry và circuit breaker

Application service nên hiểu loại lỗi theo nghiệp vụ, không phụ thuộc exception class của một SDK.

| Nhóm lỗi | Ví dụ | Hành vi |
|---|---|---|
| Validation | Nội dung rỗng, profile không hợp lệ | Từ chối, không retry |
| Authorization | Tenant không có quyền | Từ chối, ghi audit |
| Provider throttling | Rate limit, quota | Retry có backoff/jitter theo giới hạn |
| Provider unavailable | Timeout, kết nối lỗi | Retry hữu hạn, circuit breaker |
| Vector store unavailable | Database mất kết nối | Retry idempotent, checkpoint |
| Schema mismatch | Dimension hoặc metadata schema sai | Dừng và cảnh báo cấu hình |
| Partial indexing | Một phần batch thành công | Tiếp tục từ checkpoint, đối chiếu ID |

Adapter chuyển lỗi kỹ thuật thành exception hoặc result type thuộc application boundary. Không nuốt lỗi rồi trả về danh sách rỗng, vì application sẽ nhầm lỗi hệ thống với không có kết quả.

Retry phải có deadline và giới hạn. Với timeout sau thao tác ghi, không thể luôn biết server đã áp dụng thay đổi hay chưa; dùng ID ổn định và upsert idempotent để đối soát.

## 20. Mở rộng ingestion và retrieval độc lập

Ingestion và retrieval có đặc tính tải khác nhau:

- Ingestion thường có batch, gọi embedding provider, đọc file và ghi vector.
- Retrieval thường cần latency thấp, giới hạn topK và kiểm soát filter.
- Re-index có thể tiêu thụ nhiều CPU, network và quota provider.
- Query embedding có thể cần SLA khác với document embedding.

Có thể triển khai các application service cùng dùng chung port nhưng chạy trên workload riêng:

~~~mermaid
flowchart LR
    API["API service"] --> SEARCH["SearchKnowledge"]
    API --> COMMAND["Index command"]
    COMMAND --> QUEUE["Queue / outbox"]
    QUEUE --> WORKER["Index worker"]
    WORKER --> INDEX["IndexKnowledgeSource"]
    SEARCH --> E["Embedding adapter"]
    INDEX --> E
    SEARCH --> V["Vector index adapter"]
    INDEX --> V
    E --> MODEL["Embedding provider"]
    V --> DB["Vector database"]
~~~

Một số biện pháp mở rộng:

- Chạy index worker theo queue depth và giới hạn concurrency theo quota provider.
- Dùng batch embedding khi provider hỗ trợ để giảm số request.
- Tách connection pool và executor cho ingestion với retrieval.
- Đặt timeout khác nhau cho query embedding, document embedding và vector search.
- Giới hạn kích thước batch, topK và số request đồng thời.
- Cache embedding theo content hash và embedding profile nếu chính sách dữ liệu cho phép.
- Scale stateless application service theo CPU, request rate và queue depth.
- Giữ database/index capacity và provider quota trong cùng kế hoạch capacity.

Tách lớp không tự động làm hệ thống nhanh hơn. Nó tạo ranh giới để scale từng workload và thay adapter mà không phải thay toàn bộ nghiệp vụ.

## 21. Quan sát hoạt động xuyên suốt các lớp

Mỗi request nên có correlation ID và ghi nhận các bước chính:

- Use case và tenant scope đã được xác thực.
- Embedding profile và model version.
- Thời gian gọi embedding provider.
- Số văn bản và token ước tính đã gửi.
- Batch size, retry count và provider status.
- Vector backend, collection/index và filter version.
- Search topK, candidate count và latency.
- Số chunk đã ghi, số chunk thất bại và checkpoint.
- Embedding/vector schema version.

Metric nên phân biệt lỗi provider với lỗi vector store. Không gắn raw document text, access token hoặc embedding vector vào log. Tenant ID trong telemetry có thể được pseudonymize nếu dữ liệu nhạy cảm.

Spring AI cung cấp observability cho các model và vector store interactions. Có thể kết hợp tracing ở adapter với span nghiệp vụ ở application service để nhìn được toàn bộ hành trình mà không đưa chi tiết SDK vào domain.

## 22. Lộ trình chuyển từ service trực tiếp sang ports/adapters

Không cần viết lại toàn bộ ứng dụng trong một lần. Có thể chuyển từng luồng:

1. Xác định service hiện tại đang trực tiếp gọi EmbeddingModel và VectorStore ở đâu.
2. Chọn một use case có ranh giới rõ, ví dụ SearchKnowledge.
3. Định nghĩa kiểu request/result và port tối thiểu mà use case cần.
4. Tạo adapter bao quanh implementation Spring AI hiện tại.
5. Chuyển service sang phụ thuộc port, giữ nguyên hành vi.
6. Viết unit test application service bằng fake port.
7. Viết contract/integration test cho adapter.
8. Chuyển ingestion sang cùng cách tổ chức.
9. Đưa cấu hình model/store ra composition root.
10. Sau khi có ranh giới ổn định mới cân nhắc thay provider hoặc database.

Nếu service cũ đang dùng VectorStore.add và store-managed embedding, hãy giữ nguyên semantics trong adapter đầu tiên. Không đồng thời đổi provider, dimension, chunking và vector database trong cùng một migration nếu chưa có kế hoạch đánh giá và rollback.

## 23. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách tổ chức lại |
|---|---|---|
| Controller gọi EmbeddingModel trực tiếp | HTTP layer phụ thuộc provider | Controller gọi application use case |
| Domain import Document hoặc SearchRequest | Nghiệp vụ phụ thuộc Spring AI | Dùng domain DTO và mapping trong adapter |
| Service tự ghép collection name | Khó thay backend, dễ sai tenant scope | Dùng registry/routing port |
| Tạo vector rồi gọi VectorStore.add | Có thể embed hai lần hoặc dùng sai model | Chọn store-managed hoặc application-managed |
| Mọi use case inject full VectorStore | Thành phần read-only có quyền mutation | Dùng VectorStoreRetriever hoặc read port |
| Hard-code model ID trong service | Đổi model phải sửa nghiệp vụ | Profile resolver và cấu hình |
| Coi cùng dimension là cùng vector space | Search trả kết quả sai nhưng không báo lỗi | Lưu embedding profile/version |
| Một adapter nuốt lỗi và trả list rỗng | Không phân biệt outage với no result | Chuyển lỗi có phân loại |
| @Transactional bao quanh remote provider call | Tạo transaction dài nhưng không atomic | Workflow, outbox và checkpoint |
| Tạo interface cho từng class nhỏ | Tăng phức tạp không cần thiết | Chỉ tạo port tại ranh giới thay đổi |
| Native API rò vào domain | Đổi backend ảnh hưởng nghiệp vụ | Giữ native client trong adapter |

## 24. Checklist kiến trúc

1. Controller và message listener chỉ chuyển request thành command/query.
2. Application service điều phối một ca sử dụng cụ thể.
3. Domain không import Spring AI, provider SDK hoặc vector database client.
4. Port biểu diễn khả năng cần thiết, không sao chép toàn bộ API của backend.
5. Adapter Spring AI chuyển EmbeddingModel, Document, SearchRequest và VectorStore sang kiểu nội bộ.
6. Chọn rõ store-managed hay application-managed embedding cho từng luồng.
7. Lưu embedding profile, model version, dimension và input mode.
8. Bảo đảm query và document embedding cùng vector space.
9. Áp dụng tenant/ACL scope ở application và thực thi filter tại adapter.
10. Dùng stable ID, version, upsert và checkpoint cho ingestion.
11. Không giả định transaction Spring bao trùm provider và vector database.
12. Có unit test use case, adapter integration test và contract test.
13. Tách workload ingestion với retrieval khi cần scale độc lập.
14. Có metric/tracing cho provider, vector store và application service.
15. Có migration, backfill, verification và rollback khi thay model hoặc database.

## Tài liệu tham khảo

- [Spring AI – API Overview](https://docs.spring.io/spring-ai/reference/api/)
- [Spring AI – Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring AI – Vector Databases and VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – VectorStoreRetriever and separation of read/write operations](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
