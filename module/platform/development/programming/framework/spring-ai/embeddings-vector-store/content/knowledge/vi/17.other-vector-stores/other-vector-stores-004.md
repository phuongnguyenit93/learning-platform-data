# Chroma cho môi trường phát triển và các cấu hình kết nối tương ứng

Chroma là một vector database mã nguồn mở có thể chạy trên máy phát triển, trong container hoặc dưới dạng dịch vụ cloud. Trong ứng dụng Spring AI, Chroma được kết nối qua ChromaVectorStore: ứng dụng dùng một EmbeddingModel để tạo vector, gửi nội dung cùng metadata tới Chroma, sau đó tìm kiếm các Document theo độ tương đồng và điều kiện lọc.

Khi phát triển local, cách dễ kiểm soát là chạy Chroma server trong Docker với một volume lưu dữ liệu, rồi cấu hình Spring Boot kết nối qua HTTP. Khi chuyển sang môi trường chia sẻ hoặc Chroma Cloud, cần thay host, thông tin xác thực, tenant/database và collection tương ứng. Các cấu hình này phải được tách khỏi source code để mỗi môi trường dùng endpoint và secret riêng.

Bài viết hướng dẫn chạy Chroma cho môi trường phát triển, cấu hình kết nối Spring AI, tạo collection, thêm và tìm Document, lọc metadata, quản lý persistence, xử lý lỗi kết nối và chuyển cấu hình từ local sang cloud. Các ví dụ bám theo Spring AI 2.1.0 và tài liệu Chroma 1.x hiện hành; hãy đối chiếu BOM và image version thực tế của dự án trước khi triển khai.

## 1. Chroma trong kiến trúc Spring AI

Chroma lưu embeddings, nội dung Document và metadata. Spring AI cung cấp ChromaVectorStore để ứng dụng làm việc với Chroma thông qua abstraction VectorStore.

Luồng ingestion:

~~~text
Nguồn tài liệu
     |
     v
Reader / Parser
     |
     v
Document và metadata
     |
     v
EmbeddingModel trong ứng dụng Spring
     |
     v
Vector + nội dung + metadata
     |
     v
ChromaVectorStore
     |
     v
Chroma Server / Cloud
     |
     v
Collection
~~~

Luồng retrieval:

~~~text
Câu hỏi người dùng
       |
       v
EmbeddingModel tạo query vector
       |
       v
ChromaVectorStore.similaritySearch()
       |
       v
Chroma nearest-neighbor search
       |
       +--> Metadata filter
       |
       v
Danh sách Document top-k
~~~

Trong cách tích hợp này, Spring AI cần một bean EmbeddingModel. Chroma chịu trách nhiệm lưu vector, nội dung và metadata, đồng thời thực hiện tìm kiếm. Embedding provider có thể là OpenAI, Ollama hoặc một implementation khác được Spring AI hỗ trợ.

Chroma cũng có thể được dùng trực tiếp qua SDK riêng với embedding function ở phía client. Khi ứng dụng dùng Spring AI ChromaVectorStore, nên để một EmbeddingModel được cấu hình nhất quán trong ứng dụng để tạo cả document embedding lẫn query embedding.

## 2. Các chế độ chạy Chroma

Có ba cách triển khai thường gặp trong quá trình phát triển và tích hợp.

| Chế độ | Cách hoạt động | Khi phù hợp |
|---|---|---|
| Embedded/in-memory trong ứng dụng dùng SDK Chroma | Client tạo hoặc truy cập instance cục bộ trong cùng tiến trình, tùy SDK | Thử nghiệm riêng với SDK |
| Local server | Chroma chạy thành process hoặc container, Spring kết nối qua HTTP | Phát triển local, integration test và demo |
| Managed Chroma Cloud | Ứng dụng kết nối endpoint cloud bằng API key, tenant và database | Môi trường chia sẻ hoặc không muốn tự vận hành server |

Với Spring AI ChromaVectorStore, cách thông dụng là kết nối tới Chroma server qua HTTP. Local server giúp tách vòng đời database khỏi JVM Spring Boot: có thể restart ứng dụng mà dữ liệu vẫn nằm trong volume của Chroma.

Không nên nhầm việc ứng dụng chạy local với việc Chroma lưu dữ liệu trong bộ nhớ. Một server container có thể ghi dữ liệu xuống thư mục được mount; nếu không cấu hình persistence, việc xóa container hoặc thay môi trường có thể làm mất dữ liệu.

## 3. Chuẩn bị Chroma local bằng Docker

### 3.1. Yêu cầu

Cần có:

- Docker Desktop hoặc Docker Engine đang hoạt động.
- Một cổng local chưa được tiến trình khác sử dụng, ví dụ 8000.
- Dung lượng đĩa cho thư mục hoặc Docker volume lưu dữ liệu.
- Spring Boot app có thể truy cập endpoint Chroma.

Chroma Cookbook hiện hướng dẫn dùng image phiên bản cụ thể và mount thư mục host vào /data để dữ liệu tồn tại khi container bị thay thế. Ví dụ dưới đây dùng image chromadb/chroma:1.5.3 làm mốc minh họa. Trong dự án, hãy pin phiên bản đã kiểm thử với Spring AI client thay vì dùng tag latest.

### 3.2. Chạy nhanh một container

~~~bash
docker volume create chroma-dev-data
docker run -d --name chromadb-dev -p 127.0.0.1:8000:8000 -v chroma-dev-data:/data chromadb/chroma:1.5.3
~~~

Ý nghĩa:

- --name chromadb-dev đặt tên container dễ nhận diện.
- -p 127.0.0.1:8000:8000 chỉ bind cổng trên loopback của máy phát triển.
- -v chroma-dev-data:/data lưu dữ liệu trong Docker named volume để container có thể được thay thế mà dữ liệu vẫn còn.
- chromadb/chroma:1.5.3 pin image version để việc nâng cấp có chủ đích.

Named volume hoạt động nhất quán trên Windows, macOS và Linux. Nếu muốn xem volume, dùng docker volume inspect chroma-dev-data. Ví dụ Docker Compose ở phần sau dùng bind mount để dữ liệu nằm trong thư mục dự án.

Chroma 1.x sử dụng /data làm mount path cho dữ liệu trong image hiện hành. Các biến môi trường legacy như IS_PERSISTENT và PERSIST_DIRECTORY thuộc cấu hình cũ; không sao chép chúng vào cấu hình Docker mặc định cho Chroma 1.x nếu tài liệu phiên bản đang chạy không yêu cầu.

Nếu muốn dùng CLI cài trên máy, có thể chạy:

~~~bash
chroma run --host localhost --port 8000 --path ./my_chroma_data
~~~

Tham số --path chỉ định nơi Chroma lưu dữ liệu. Nếu muốn server nhận kết nối từ máy khác trong mạng, host binding và firewall phải được cấu hình có chủ đích; không mở cổng công khai cho một server local không có bảo vệ truy cập.

### 3.3. Dùng Docker Compose

Tạo file compose.yaml trong thư mục môi trường phát triển:

~~~yaml
services:
  chromadb:
    image: chromadb/chroma:1.5.3
    container_name: chromadb-dev
    ports:
      - "127.0.0.1:8000:8000"
    volumes:
      - ./chroma-data:/data
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/api/v2/heartbeat"]
      interval: 30s
      timeout: 10s
      retries: 3
~~~

Khởi động và kiểm tra:

~~~bash
docker compose up -d
docker compose ps
docker compose logs -f chromadb
curl http://localhost:8000/api/v2/heartbeat
~~~

Endpoint /api/v2/heartbeat dùng để kiểm tra Chroma 1.x đang phản hồi. Đừng dựa vào một endpoint API cũ nếu phiên bản server đã chuyển sang API version mới.

Dừng container:

~~~bash
docker compose down
~~~

Lệnh này dừng và xóa container nhưng giữ thư mục ./chroma-data. Nếu dùng named volume trong Compose và thêm -v, Compose sẽ xóa các named volume được khai báo; với bind mount trong ví dụ này, dữ liệu nằm trong thư mục host và chỉ mất khi thư mục đó bị xóa.

### 3.4. Chạy Spring app cùng Docker Compose

Nếu Spring Boot app cũng chạy trong Compose, hostname kết nối phải là tên service chromadb, không phải localhost. Trong container Spring, localhost trỏ về chính container Spring.

Ví dụ:

~~~yaml
services:
  chromadb:
    image: chromadb/chroma:1.5.3
    volumes:
      - ./chroma-data:/data
    expose:
      - "8000"
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/api/v2/heartbeat"]
      interval: 30s
      timeout: 10s
      retries: 3

  app:
    build: .
    environment:
      SPRING_AI_VECTORSTORE_CHROMA_CLIENT_HOST: http://chromadb
      SPRING_AI_VECTORSTORE_CHROMA_CLIENT_PORT: "8000"
    depends_on:
      chromadb:
        condition: service_healthy
~~~

Trong cấu hình này, service app kết nối tới http://chromadb:8000 qua network nội bộ của Compose. Nếu muốn truy cập Chroma từ máy host để debug, có thể thêm port mapping loopback; không cần publish cổng ra toàn bộ network nếu không có nhu cầu.

## 4. Kiểm tra server trước khi cấu hình Spring

Sau khi container khởi động, xác minh các điểm sau:

1. Container đang ở trạng thái running.
2. Health endpoint phản hồi thành công.
3. Port 8000 được bind đúng interface.
4. Spring app chạy trên host hay trong container đã được xác định.
5. Nếu dùng volume, thư mục dữ liệu được mount đúng.
6. Chroma server và Spring AI client có phiên bản tương thích.

Nếu server không phản hồi, xem log container trước khi thay đổi cấu hình Spring. Nếu health endpoint hoạt động nhưng Spring không kết nối được, kiểm tra host, port, protocol, network và authentication.

Không nên dùng một lệnh reset hoặc xóa collection chỉ để thử kết nối. Những thao tác này có thể xóa dữ liệu hiện có.

## 5. Thêm dependency Chroma cho Spring AI

Với Spring AI 2.1.x, dependency auto-configuration hiện hành là spring-ai-starter-vector-store-chroma.

Ví dụ Gradle:

~~~kotlin
dependencies {
    implementation("org.springframework.ai:spring-ai-starter-vector-store-chroma")

    // Chọn một EmbeddingModel provider phù hợp với dự án.
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
~~~

Ví dụ Maven:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-chroma</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
~~~

Dùng Spring AI BOM để quản lý phiên bản các artifact đồng bộ. Không gắn version riêng cho từng starter nếu dự án đã import BOM. Nếu dùng Ollama hoặc provider khác, thay dependency EmbeddingModel tương ứng; Chroma starter không tự cung cấp model embedding.

Một số phiên bản cũ dùng artifact hoặc package khác. Hãy theo tài liệu của đúng Spring AI release, không trộn starter mới với hướng dẫn manual configuration từ một phiên bản cũ.

## 6. Cấu hình kết nối local trong application.yml

Cấu hình tối thiểu:

~~~yaml
spring:
  ai:
    vectorstore:
      chroma:
        client:
          host: http://localhost
          port: 8000
        collection-name: spring-ai-dev
        initialize-schema: true
~~~

Các thuộc tính quan trọng:

| Property | Ý nghĩa | Giá trị mặc định hiện hành |
|---|---|---|
| spring.ai.vectorstore.chroma.client.host | Host Chroma server | http://localhost |
| spring.ai.vectorstore.chroma.client.port | Port HTTP | 8000 |
| spring.ai.vectorstore.chroma.client.key-token | Access token nếu server yêu cầu | Không có |
| spring.ai.vectorstore.chroma.client.username | Username nếu cơ chế auth tương ứng được cấu hình | Không có |
| spring.ai.vectorstore.chroma.client.password | Password nếu cơ chế auth tương ứng được cấu hình | Không có |
| spring.ai.vectorstore.chroma.tenant-name | Tenant | SpringAiTenant |
| spring.ai.vectorstore.chroma.database-name | Database | SpringAiDatabase |
| spring.ai.vectorstore.chroma.collection-name | Collection | SpringAiCollection |
| spring.ai.vectorstore.chroma.initialize-schema | Cho phép tạo tenant/database/collection cần thiết khi thiếu | false |

Trong ví dụ local, initialize-schema: true cho phép Spring AI tạo collection khi chưa có. Giá trị mặc định là false; nếu để false, collection cần được provision trước. Đây là thay đổi có chủ đích trong các release Spring AI mới: không mặc định tự khởi tạo schema khi ứng dụng khởi động.

Nếu Spring Boot chạy trong Docker Compose cùng Chroma, thay host bằng http://chromadb. Nếu app chạy trên máy host, dùng http://localhost.

## 7. Cấu hình EmbeddingModel

ChromaVectorStore cần một bean EmbeddingModel để tạo vector cho Document và query. Provider được chọn độc lập với Chroma.

Ví dụ cấu hình OpenAI provider trong Spring Boot:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
~~~

API key được truyền qua environment variable hoặc secret manager. Không ghi key thật vào application.yml, Dockerfile, Compose file được commit hoặc log.

Nếu dùng Ollama local, cấu hình starter và endpoint Ollama theo tài liệu provider. Việc Chroma chạy local không có nghĩa EmbeddingModel cũng phải chạy local; hai thành phần có thể ở các môi trường khác nhau miễn ứng dụng truy cập được cả hai.

Một điều kiện quan trọng là document embedding và query embedding phải dùng cùng model, cùng dimension và cấu hình tương thích. Không thay model giữa chừng rồi tiếp tục ghi vào collection cũ nếu vector dimension hoặc không gian embedding thay đổi.

## 8. Collection và initialize-schema

Chroma tổ chức dữ liệu theo tenant, database và collection. Trong Spring AI, các thuộc tính tenant/database/collection xác định vị trí lưu Document.

- Tenant phân chia phạm vi quản lý dữ liệu.
- Database nằm trong tenant.
- Collection chứa embeddings, document content và metadata.
- Collection name nên thể hiện mục đích hoặc môi trường, ví dụ knowledge-dev hay support-faq-local.

Spring AI hiện dùng mặc định tenant SpringAiTenant, database SpringAiDatabase và collection SpringAiCollection. Với ứng dụng có nhiều mục đích lưu trữ, hãy đặt collection name rõ ràng thay vì để nhiều luồng dữ liệu dùng chung collection mặc định.

### 8.1. Khi nào bật initialize-schema?

| Tình huống | Cấu hình |
|---|---|
| Local demo, muốn Spring tạo collection nếu chưa có | initialize-schema: true |
| Collection đã được tạo bằng provisioning script | initialize-schema: false |
| Production dùng migration/provisioning riêng | Thường để false và quản lý collection ngoài vòng đời app |
| Chroma Cloud, collection chưa tồn tại | Có thể bật true để tạo collection; tenant/database phải tồn tại trong tài khoản |

Chỉ bật khởi tạo schema khi ứng dụng có quyền tạo collection và tên đích đã được kiểm tra. Nếu nhiều instance cùng khởi động, cần tránh các tác vụ provision cạnh tranh ngoài dự kiến.

### 8.2. Collection là ranh giới dimension

Chroma xác định vector dimension của collection từ embedding đầu tiên được ghi hoặc được dùng trong truy vấn. Sau đó các vector có dimension khác sẽ bị từ chối.

Vì vậy:

- Kiểm tra model và dimension trước lần ghi đầu tiên.
- Không dùng chung collection cho nhiều embedding model có dimension khác nhau.
- Khi đổi model/dimension, tạo collection mới và re-embed dữ liệu.
- Ghi nhận model ID/version trong metadata quản lý hoặc catalog của ứng dụng.
- Test bằng một document và một query trước khi ingest corpus lớn.

Đây là lỗi dễ gặp khi đổi provider hoặc model trong lúc thử nghiệm.

## 9. Tạo và sử dụng ChromaVectorStore

Khi auto-configuration đã có Chroma properties và EmbeddingModel bean, có thể inject interface VectorStore:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class ChromaKnowledgeService {

    private final VectorStore vectorStore;

    public ChromaKnowledgeService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexSample() {
        List<Document> documents = List.of(
            new Document(
                "Spring AI dùng EmbeddingModel để chuyển văn bản thành vector.",
                Map.of(
                    "category", "embedding",
                    "language", "vi",
                    "source", "embedding-guide"
                )
            ),
            new Document(
                "Chroma lưu embedding, nội dung Document và metadata.",
                Map.of(
                    "category", "vector-store",
                    "language", "vi",
                    "source", "chroma-guide"
                )
            )
        );

        vectorStore.add(documents);
    }

    public List<Document> search(String query) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(5)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

Khi gọi add, Spring AI dùng EmbeddingModel để tạo vector và gửi Document tới Chroma. Khi tìm kiếm, query cũng được embedding bằng model đã cấu hình.

Nếu ứng dụng có nhiều bean VectorStore, inject đúng bean bằng @Qualifier. Không nên để service vô tình dùng một vector store khác chỉ vì có nhiều provider trên classpath.

## 10. Tìm kiếm với top-k, threshold và metadata filter

ChromaVectorStore hỗ trợ SearchRequest với các tùy chọn portable của Spring AI như query, top-k, similarity threshold và metadata filter.

Ví dụ lọc theo category và language:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Làm thế nào để tạo embedding?")
    .topK(5)
    .filterExpression(
        "category == 'embedding' && language == 'vi'"
    )
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Spring AI chuyển portable filter expression thành cú pháp where riêng của Chroma. Ví dụ:

~~~text
category == 'embedding' && language == 'vi'
~~~

được chuyển thành cấu trúc tương đương:

~~~json
{
  "$and": [
    { "category": { "$eq": "embedding" } },
    { "language": { "$eq": "vi" } }
  ]
}
~~~

Có thể dùng các phép so sánh, tập giá trị và biểu thức kết hợp mà provider hỗ trợ. Kiểm tra kiểu dữ liệu metadata và khả năng chuyển đổi filter theo phiên bản Spring AI.

### 10.1. Filter theo tenant

Nếu ứng dụng có nhiều tenant, filter phải được tạo từ security context hoặc policy server-side. Không tin tenant ID do client tự gửi.

Ví dụ minh họa:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(query)
    .topK(10)
    .filterExpression(
        "tenantId == 'tenant-a' && status == 'active'"
    )
    .build();
~~~

Metadata filter không thay thế authorization. Ứng dụng phải kiểm tra quyền trước truy vấn, áp dụng filter cho mọi đường truy cập và xác minh quyền khi lấy nội dung nguồn hoặc citation.

## 11. Upsert, ID và cập nhật Document

Spring AI ChromaVectorStore hỗ trợ upsert(List<EmbeddedDocument>) cho trường hợp ứng dụng đã có embedding. Khi ghi lại cùng ID, bản ghi hiện tại được thay thế theo semantics upsert của ChromaVectorStore.

Với luồng thông thường, có thể dùng VectorStore.add(List<Document>) để store tạo embedding. Nếu cần retry ingestion an toàn, nên quản lý ID ổn định theo source/version/chunk thay vì tạo ID ngẫu nhiên ở mỗi lần chạy.

Ví dụ tạo Document có ID ổn định:

~~~java
Document document = new Document(
    "guide-v3-chunk-001",
    "ChromaVectorStore kết nối Spring AI với Chroma server.",
    Map.of(
        "sourceId", "guide-v3",
        "version", "3",
        "chunkIndex", 1
    )
);

vectorStore.add(List.of(document));
~~~

Khi tài liệu thay đổi, tạo lại chunk và ghi theo chiến lược versioning đã chọn. Không giả định thêm cùng một nội dung với ID khác sẽ tự động thay thế bản cũ.

Chroma có giới hạn khi thay metadata: store có thể cần đọc metadata hiện tại để loại bỏ những key không còn xuất hiện. Nếu nhiều writer upsert cùng một ID đồng thời, cần kiểm soát cạnh tranh và không giả định metadata merge luôn cho kết quả mong muốn. Dùng một owner cho mỗi source/chunk hoặc điều phối update theo version.

## 12. Xóa Document

Có thể xóa theo ID:

~~~java
vectorStore.delete(List.of("guide-v3-chunk-001"));
~~~

Nếu một source được chia thành nhiều chunk, ứng dụng cần lưu mapping giữa source ID và các chunk ID. Khi xóa source, truy vấn mapping để xóa toàn bộ chunk liên quan.

Không nên xóa collection chỉ để xóa một vài Document. Xóa collection loại bỏ toàn bộ dữ liệu trong collection đó. Các thao tác reset database cũng có thể phá hủy nhiều collection và không thể hoàn tác nếu không có backup.

## 13. Cấu hình Chroma Cloud

Khi dùng Chroma Cloud, cần API key, tenant và database từ dashboard. Theo tài liệu Spring AI hiện hành, cấu hình gồm:

~~~yaml
spring:
  ai:
    vectorstore:
      chroma:
        client:
          host: api.trychroma.com
          port: 443
          key-token: ${CHROMA_API_KEY}
        tenant-name: ${CHROMA_TENANT}
        database-name: ${CHROMA_DATABASE}
        collection-name: knowledge-service
        initialize-schema: true
~~~

Các điểm cần nhớ:

- Host là api.trychroma.com.
- Port là 443.
- API key truyền qua key-token.
- Tenant và database phải khớp với thông tin trong Chroma Cloud.
- initialize-schema: true có thể tạo collection nếu chưa có; không tự tạo lại tenant/database Cloud đã tồn tại.

Không commit API key. Dùng secret manager, biến môi trường hoặc hệ thống quản lý cấu hình được bảo vệ. Tách key theo môi trường và giới hạn quyền truy cập phù hợp.

## 14. Authentication cho Chroma self-hosted

Container Chroma local mặc định thường được chạy không có authentication để đơn giản hóa việc phát triển. Không dùng cấu hình đó cho endpoint có thể truy cập từ mạng không tin cậy.

Cơ chế authentication phụ thuộc phiên bản server và cách triển khai:

- Spring AI có các tùy chọn client như key token hoặc basic authentication ở các cấu hình tương ứng.
- Chroma 1.x Cookbook mô tả phương án đặt Envoy proxy trước Chroma để kiểm tra bearer token hoặc header X-Chroma-Token.
- Có thể dùng reverse proxy/API gateway, private network, firewall và TLS để giới hạn truy cập.
- Không mở Chroma server trực tiếp ra Internet mà không có authentication và network control.

Trước khi bật auth, kiểm tra chính xác header và scheme mà proxy/server yêu cầu, rồi cấu hình Chroma client của Spring AI cho cùng cơ chế. Không giả định property username/password ở Spring AI tự động cấu hình authentication server-side.

Với local development, bind port vào 127.0.0.1 như ví dụ Docker Compose. Với môi trường chia sẻ, dùng network nội bộ và xác thực rõ ràng.

## 15. Persistence, backup và vòng đời dữ liệu

Khi chạy Chroma trong Docker, mount dữ liệu ra host hoặc Docker volume. Nếu container bị xóa, volume vẫn giữ dữ liệu khi được quản lý đúng.

Một số nguyên tắc:

- Dùng volume riêng cho từng môi trường.
- Không để nhiều Chroma server cùng ghi vào một thư mục dữ liệu nếu kiến trúc không hỗ trợ.
- Không xóa volume khi chỉ muốn restart container.
- Ghi nhận Chroma version và cấu hình collection/index.
- Có quy trình backup và restore được kiểm thử.
- Trước khi nâng cấp image, kiểm tra compatibility và release notes.
- Không sao chép file dữ liệu đang được ghi như một backup nhất quán nếu chưa theo hướng dẫn của Chroma.

Với dữ liệu phát triển có thể tái tạo, việc xóa và tạo lại collection đôi khi chấp nhận được. Với dữ liệu dùng chung hoặc quan trọng, cần backup, restore và kiểm tra khả năng phục hồi trước khi thay đổi phiên bản.

## 16. Kiểm tra kết nối từ Spring Boot

Có thể xác minh theo thứ tự:

1. Chroma server phản hồi health endpoint.
2. Host/port trong Spring config trỏ tới đúng server.
3. Spring app chạy trên host hay container đã được xác định.
4. Nếu có authentication, token/header được cấu hình đúng.
5. Collection tồn tại hoặc initialize-schema được bật phù hợp.
6. EmbeddingModel bean khởi tạo thành công.
7. Thử add một Document nhỏ.
8. Search bằng một query tương ứng.
9. Kiểm tra kết quả và metadata.

Không kiểm tra chỉ bằng cách ping cổng TCP. Kết nối HTTP có thể thành công nhưng authentication, tenant/database hoặc collection vẫn sai.

## 17. Lỗi thường gặp

### 17.1. Connection refused

Nguyên nhân thường gặp:

- Container chưa chạy hoặc đang restart.
- Sai port.
- Spring app trong container dùng localhost thay vì service hostname.
- Chroma chỉ bind vào interface khác.
- Firewall hoặc network policy chặn kết nối.

Kiểm tra container status, logs, health endpoint và DNS/network của Compose.

### 17.2. Collection không tồn tại

Nếu initialize-schema là false, Spring AI không tự tạo collection thiếu. Hãy provision collection trước hoặc bật initialize trong môi trường phát triển có kiểm soát.

Không bật initialize một cách tùy tiện trong mọi môi trường nếu ứng dụng không nên có quyền tạo cấu trúc dữ liệu.

### 17.3. Dimension mismatch

Collection giữ dimension của vector đầu tiên. Nếu model mới tạo vector có số chiều khác, Chroma từ chối thao tác.

Kiểm tra model ID, model version, embedding dimension và collection đích. Khi đổi dimension, tạo collection mới và re-embed corpus.

### 17.4. Authentication failed

Kiểm tra:

- Token có đúng môi trường không?
- Header có cần tiền tố Bearer không?
- Server đang dùng proxy hay auth mode nào?
- Spring AI client có hỗ trợ đúng cơ chế đó trong release đang dùng không?
- Cloud tenant/database có khớp API key không?

Không ghi token thật vào log khi debug.

### 17.5. Metadata filter không trả kết quả

Kiểm tra tên metadata key, kiểu dữ liệu và giá trị đã lưu. Ví dụ chuỗi "2025" khác số 2025. Thử filter đơn giản trước rồi mới kết hợp nhiều điều kiện.

### 17.6. Dữ liệu biến mất sau khi recreate container

Kiểm tra volume mount. Nếu dữ liệu chỉ nằm trong filesystem của container và container bị xóa, dữ liệu có thể mất. Dùng mount path đúng cho Chroma image version hiện tại.

### 17.7. Hai ứng dụng dùng chung collection nhưng embedding khác nhau

Đây là lỗi kiến trúc. Dùng collection riêng cho model/dimension khác nhau, hoặc duy trì mapping version rõ ràng. Không trộn vector không tương thích trong cùng collection.

### 17.8. Spring app và Chroma dùng cấu hình version không tương thích

Pin Chroma image và Spring AI BOM. Khi nâng cấp, kiểm thử heartbeat, create/get collection, add, query, filter và delete trên staging trước khi thay môi trường dùng chung.

## 18. Cấu hình theo profile

Có thể tách cấu hình local và cloud theo Spring profile.

Ví dụ application-local.yml:

~~~yaml
spring:
  ai:
    vectorstore:
      chroma:
        client:
          host: http://localhost
          port: 8000
        tenant-name: SpringAiTenant
        database-name: SpringAiDatabase
        collection-name: knowledge-local
        initialize-schema: true
~~~

Ví dụ application-cloud.yml:

~~~yaml
spring:
  ai:
    vectorstore:
      chroma:
        client:
          host: api.trychroma.com
          port: 443
          key-token: ${CHROMA_API_KEY}
        tenant-name: ${CHROMA_TENANT}
        database-name: ${CHROMA_DATABASE}
        collection-name: knowledge-service
        initialize-schema: false
~~~

Kích hoạt profile qua environment:

~~~bash
SPRING_PROFILES_ACTIVE=local
~~~

Trong cloud environment, cấp secret qua secret manager và chỉ inject vào process lúc chạy. Không dùng profile local với endpoint public hoặc credentials production.

## 19. Checklist trước khi dùng Chroma cho môi trường phát triển

- [ ] Docker hoặc Chroma CLI đã được cài và hoạt động.
- [ ] Đã pin Chroma image version.
- [ ] Chroma server phản hồi health endpoint.
- [ ] Port local chỉ bind vào interface cần thiết.
- [ ] Đã mount volume nếu cần giữ dữ liệu qua lần restart.
- [ ] Spring app dùng đúng host theo vị trí chạy: localhost hoặc service name.
- [ ] Đã thêm Chroma VectorStore starter đúng Spring AI BOM.
- [ ] Đã cấu hình một EmbeddingModel provider.
- [ ] Embedding model và collection có dimension tương thích.
- [ ] Collection name riêng cho mục đích và môi trường.
- [ ] Đã quyết định bật hay tắt initialize-schema.
- [ ] Metadata filter đã được thử với dữ liệu mẫu.
- [ ] Đã thử add, search và delete theo ID.
- [ ] Không commit API key hoặc token.
- [ ] Chroma không được mở ra mạng không tin cậy khi chưa có auth/network protection.
- [ ] Có cấu hình riêng cho local, staging và cloud.
- [ ] Đã kiểm tra backup/restore nếu dữ liệu không thể tái tạo.
- [ ] Đã kiểm thử nâng cấp Chroma và Spring AI trên môi trường riêng.

## 20. Ghi nhớ

- Chroma lưu embeddings, Document content và metadata; Spring AI kết nối qua ChromaVectorStore.
- Với Spring AI 2.1.x, starter auto-configuration là spring-ai-starter-vector-store-chroma; cần thêm một EmbeddingModel provider riêng.
- Chroma local thường chạy như HTTP server ở port 8000; app chạy trong Docker Compose cần dùng service hostname thay cho localhost.
- Chroma 1.x Docker image hiện hành dùng volume mount /data; pin image version và không dùng biến cấu hình legacy nếu không phù hợp.
- Spring AI properties gồm host, port, key-token, username/password, tenant, database, collection và initialize-schema.
- initialize-schema mặc định false; chỉ bật khi ứng dụng được phép tạo tenant/database/collection cần thiết.
- Chroma collection lấy vector dimension từ embedding đầu tiên; phải giữ model và dimension tương thích.
- Dùng VectorStore.add(), similaritySearch(), metadata filter và delete theo ID để thao tác dữ liệu.
- Dùng ID ổn định và versioning để retry/upsert an toàn; kiểm soát nhiều writer cập nhật cùng ID.
- Chroma Cloud dùng host api.trychroma.com, port 443, API key, tenant và database.
- Local server không authentication chỉ nên dùng trong môi trường phát triển được cô lập; self-hosted cần network protection và auth phù hợp phiên bản.
- Tách cấu hình local/cloud bằng profile và secret injection, đồng thời kiểm thử kết nối, persistence, filter và backup trước khi chia sẻ môi trường.

## Tài liệu tham khảo

- [Spring AI Reference – Chroma Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/chroma.html)
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Chroma Documentation](https://docs.trychroma.com/)
- [Chroma Cookbook – Running Chroma](https://cookbook.chromadb.dev/running/running-chroma/)
- [Chroma Cookbook – Configuration](https://cookbook.chromadb.dev/core/configuration/)
- [Chroma Cookbook – Authentication in Chroma v1.0.x](https://cookbook.chromadb.dev/security/auth-1.0.x/)
- [Chroma Cookbook – Storage Layout](https://cookbook.chromadb.dev/core/storage-layout/)

Tên starter, property, authentication support, API endpoint và cấu hình server thay đổi theo phiên bản. Hãy dùng Spring AI BOM và Chroma image đã được kiểm thử cùng nhau; xác minh endpoint và cấu hình trên đúng môi trường trước khi ingest dữ liệu thật.

