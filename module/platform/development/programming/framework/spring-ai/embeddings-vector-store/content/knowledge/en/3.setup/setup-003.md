# Chọn starter cho mô hình embeddings và kho vector

Một ứng dụng Spring AI tìm kiếm ngữ nghĩa thường cần hai nhóm thành phần: mô hình tạo embedding và nơi lưu trữ, truy xuất vector. Spring AI cung cấp starter riêng cho từng nhóm để Spring Boot tự cấu hình các bean cần thiết. Chọn đúng starter giúp ứng dụng khởi động với cấu hình nhất quán và dễ thay đổi nhà cung cấp khi nhu cầu phát triển.

Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, mục tiêu là tạo embedding cho nội dung, lưu vector cùng tài liệu và metadata, sau đó tìm tài liệu theo mức tương đồng ngữ nghĩa. Vì vậy, cần chọn một starter cho embedding model và một starter cho vector store. Ví dụ dưới đây dùng OpenAI làm dịch vụ embedding và PostgreSQL với extension PGvector làm kho vector; nếu hệ thống dùng nhà cung cấp khác, thay starter mô hình tương ứng và giữ nguyên nguyên tắc tương thích.

## 1. Hiểu vai trò của từng starter

Spring AI chia tích hợp theo chức năng. Starter của mô hình cung cấp **EmbeddingModel** để chuyển văn bản thành vector. Starter của vector store cung cấp **VectorStore** để thêm tài liệu, lưu vector và tìm các tài liệu gần với truy vấn.

| Nhóm | Vai trò trong ứng dụng | Ví dụ starter |
|---|---|---|
| Embedding model | Tạo vector từ nội dung và câu truy vấn | **spring-ai-starter-model-openai** |
| Embedding model chạy cục bộ | Tạo vector bằng dịch vụ mô hình cục bộ | **spring-ai-starter-model-ollama** |
| Vector store | Lưu vector, nội dung và metadata; thực hiện tìm kiếm tương đồng | **spring-ai-starter-vector-store-pgvector** |

Hai nhóm này giải quyết hai trách nhiệm khác nhau. Một embedding model không tự cung cấp kho lưu vector bền vững. Ngược lại, một vector store không tự quyết định mô hình ngôn ngữ nào sẽ biến văn bản thành vector; nó cần một **EmbeddingModel** tương thích để tạo vector cho dữ liệu mới và cho truy vấn.

Với cấu hình phổ biến dùng PostgreSQL, lựa chọn ban đầu có thể là:

- **spring-ai-starter-model-openai** để tạo embedding qua API OpenAI.
- **spring-ai-starter-vector-store-pgvector** để lưu và tìm vector trong PostgreSQL thông qua PGvector.

Nếu tổ chức cần chạy mô hình trong mạng nội bộ hoặc trên máy chủ riêng, có thể cân nhắc starter của Ollama hoặc nhà cung cấp phù hợp. Hãy kiểm tra danh sách starter trong đúng phiên bản Spring AI mà dự án sử dụng; tên artifact và cách cấu hình có thể thay đổi giữa các dòng phát hành.

## 2. Chọn embedding model trước khi chọn cấu hình vector

Starter chỉ cung cấp tích hợp kỹ thuật. Việc chọn mô hình cần dựa trên dữ liệu và yêu cầu của ứng dụng.

### 2.1. Ngôn ngữ và loại dữ liệu

Kiểm tra mô hình có xử lý tốt ngôn ngữ mà người dùng và tài liệu sử dụng hay không. Nếu kho tri thức chủ yếu là tiếng Việt, cần thử các câu hỏi tiếng Việt có dấu, cách viết tắt, tên sản phẩm và thuật ngữ chuyên ngành. Một mô hình có kết quả tốt trên dữ liệu tiếng Anh chưa chắc giữ chất lượng tương tự với dữ liệu tiếng Việt.

Đầu vào cũng ảnh hưởng đến lựa chọn. Tài liệu văn bản thuần, mô tả sản phẩm, đoạn hội thoại và nội dung được trích xuất từ PDF có đặc điểm khác nhau. Nên tạo một tập mẫu đại diện trước khi quyết định mô hình.

### 2.2. Chất lượng, độ trễ và chi phí

Đánh giá ít nhất các yếu tố sau:

- Chất lượng truy xuất trên tập câu hỏi thực tế, chẳng hạn tài liệu đúng có xuất hiện trong top-k hay không.
- Độ trễ khi tạo embedding cho một đoạn và khi xử lý theo lô.
- Giới hạn tốc độ, kích thước đầu vào và khả năng xử lý đồng thời của dịch vụ.
- Chi phí theo số token, số lần gọi hoặc tài nguyên máy chủ.
- Yêu cầu về vị trí lưu dữ liệu, quyền riêng tư, kiểm soát truy cập và khả năng vận hành ngoại tuyến.

Mô hình chạy qua API có thể giảm công sức vận hành hạ tầng mô hình, nhưng phụ thuộc mạng, giới hạn dịch vụ và chi phí sử dụng. Mô hình chạy cục bộ có thể giúp kiểm soát môi trường và dữ liệu tốt hơn, nhưng tổ chức phải quản lý tài nguyên tính toán, cập nhật mô hình, giám sát và mở rộng năng lực phục vụ.

### 2.3. Số chiều và khả năng tương thích

Mỗi embedding model tạo vector có số chiều xác định theo cấu hình. Vector store phải được cấu hình để nhận đúng số chiều đó. Ví dụ, **text-embedding-3-small** thường tạo vector 1536 chiều theo cấu hình mặc định; hãy xác nhận số chiều thực tế nếu ứng dụng thay đổi tùy chọn của mô hình.

Không ghép vector của hai mô hình khác nhau vào cùng một không gian tìm kiếm chỉ vì chúng có cùng số chiều. Mỗi mô hình học một không gian biểu diễn riêng. Khi thay mô hình hoặc thay cấu hình số chiều, cần đánh giá lại và thường phải tạo lại embedding cho toàn bộ dữ liệu đã lưu.

## 3. Chọn vector store phù hợp

Vector store cần đáp ứng cách ứng dụng nạp dữ liệu, lọc metadata, tìm kiếm và vận hành.

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Hạ tầng hiện có | Ứng dụng đã vận hành PostgreSQL hay cần một dịch vụ mới? |
| Quy mô | Có bao nhiêu tài liệu và vector, tốc độ tăng trưởng dự kiến là bao nhiêu? |
| Tìm kiếm | Cần tìm gần đúng, tìm chính xác, tìm kiếm lai hay kết hợp nhiều điều kiện? |
| Metadata | Có cần lọc theo tenant, loại tài liệu, ngôn ngữ, thời gian hoặc quyền truy cập không? |
| Vận hành | Ai quản lý sao lưu, phục hồi, cập nhật, chỉ mục và giám sát? |
| Chi phí | Tổng chi phí lưu trữ, tài nguyên, truy vấn và vận hành là bao nhiêu? |

PGvector là lựa chọn hợp lý khi hệ thống đã sử dụng PostgreSQL và muốn lưu vector cùng dữ liệu quan hệ trong một nền tảng. PostgreSQL cung cấp transaction, công cụ quản trị và các khả năng lọc dữ liệu quen thuộc; extension PGvector bổ sung kiểu vector, phép đo khoảng cách và các loại chỉ mục hỗ trợ tìm kiếm gần đúng.

Nếu tải tìm kiếm vector rất lớn, yêu cầu phân tán chuyên biệt hoặc cần khả năng vận hành mà PostgreSQL hiện tại không đáp ứng, hãy đánh giá thêm các vector store chuyên dụng. Quyết định nên dựa trên benchmark và yêu cầu vận hành thực tế, không chỉ dựa vào số lượng tính năng trong tài liệu sản phẩm.

## 4. Quản lý phiên bản Spring AI và dependency

Các dependency Spring AI cần cùng một dòng phiên bản tương thích với phiên bản Spring Boot của dự án. Dùng Spring AI BOM để quản lý phiên bản các artifact, thay vì gán phiên bản riêng lẻ cho từng starter. BOM giúp tránh việc vô tình ghép các module Spring AI khác dòng phát hành.

### 4.1. Khai báo với Maven

Thêm BOM vào **dependencyManagement**, thay **SPRING_AI_VERSION** bằng phiên bản Spring AI đã chọn và tương thích với Spring Boot trong dự án:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>SPRING_AI_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Sau đó khai báo các starter cần dùng:

~~~xml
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

**spring-boot-starter-jdbc** cung cấp hạ tầng JDBC và cấu hình **DataSource** của Spring Boot. PostgreSQL JDBC driver cho phép ứng dụng kết nối cơ sở dữ liệu. Nếu dự án đã có starter JDBC hoặc JPA và driver PostgreSQL qua dependency khác, kiểm tra dependency hiện tại trước khi thêm để tránh khai báo trùng không cần thiết.

### 4.2. Khai báo với Gradle

Với Gradle, có thể import cùng BOM rồi khai báo hai starter:

~~~groovy
dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:$springAiVersion")

    implementation "org.springframework.ai:spring-ai-starter-model-openai"
    implementation "org.springframework.ai:spring-ai-starter-vector-store-pgvector"

    implementation "org.springframework.boot:spring-boot-starter-jdbc"
    runtimeOnly "org.postgresql:postgresql"
}
~~~

Khai báo biến **springAiVersion** trong cấu hình Gradle hoặc version catalog theo quy ước của dự án. Dùng một phiên bản thống nhất cho BOM và kiểm tra ma trận tương thích Spring Boot trước khi nâng cấp.

### 4.3. Khi thay nhà cung cấp embedding

Nếu dùng Ollama thay cho OpenAI, thay starter mô hình bằng:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-ollama</artifactId>
</dependency>
~~~

Giữ starter PGvector nếu vẫn dùng PostgreSQL làm kho vector. Đồng thời cập nhật cấu hình kết nối và tên mô hình theo nhà cung cấp mới. Không cần thêm nhiều starter mô hình nếu ứng dụng chỉ sử dụng một nhà cung cấp embedding.

Khi thật sự cần nhiều embedding model, ví dụ mô hình riêng cho tiếng Việt và mô hình cho một loại dữ liệu khác, cần cấu hình rõ bean nào phục vụ từng luồng. Kiểm tra việc tự cấu hình bean và cơ chế chọn bean của phiên bản Spring AI đang dùng để tránh lỗi có nhiều **EmbeddingModel** cùng phù hợp.

## 5. Cấu hình ứng dụng

Sau khi thêm dependency, cấu hình thông tin xác thực của nhà cung cấp embedding, kết nối PostgreSQL và tham số vector store.

Ví dụ dưới đây dùng OpenAI cùng PGvector:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge
    username: knowledge_app

  ai:
    openai:
      embedding:
        options:
          model: text-embedding-3-small

    vectorstore:
      pgvector:
        dimensions: 1536
        distance-type: COSINE_DISTANCE
        index-type: HNSW
        initialize-schema: true
~~~

Đặt khóa API trong biến môi trường **SPRING_AI_OPENAI_APIKEY**; đặt mật khẩu PostgreSQL trong **SPRING_DATASOURCE_PASSWORD**. Tên biến API key tuân theo quy tắc ánh xạ biến môi trường của Spring Boot, trong đó dấu gạch nối trong tên thuộc tính được loại bỏ. Không commit khóa API hoặc mật khẩu thật vào Git, file cấu hình chia sẻ hay log.

Một số lưu ý khi đọc cấu hình:

- **spring.ai.openai.embedding.options.model** chọn mô hình embedding của nhà cung cấp OpenAI.
- **spring.ai.vectorstore.pgvector.dimensions** phải khớp số chiều vector thực tế mà mô hình tạo ra.
- **distance-type** chọn phép đo dùng khi tìm kiếm. Chọn phép đo phù hợp với cách mô hình được huấn luyện và cách vector được chuẩn hóa.
- **index-type** chọn loại chỉ mục vector. HNSW là một lựa chọn phổ biến cho tìm kiếm gần đúng; cần đo hiệu năng và chất lượng trên dữ liệu thật trước khi chốt.
- **initialize-schema** yêu cầu Spring AI khởi tạo cấu trúc lưu trữ khi ứng dụng khởi động. Chỉ nên bật thuận tiện này trong môi trường phát triển hoặc thử nghiệm nếu chính sách vận hành cho phép.

Tên thuộc tính và tùy chọn có thể khác giữa các phiên bản Spring AI. Đối chiếu cấu hình với tài liệu của đúng phiên bản đã được BOM quản lý, đặc biệt khi nâng cấp.

## 6. Chuẩn bị PostgreSQL và PGvector

Starter PGvector không thay thế việc chuẩn bị hạ tầng cơ sở dữ liệu. Môi trường chạy cần có:

1. Một máy chủ PostgreSQL có phiên bản tương thích với phiên bản PGvector được sử dụng.
2. Extension PGvector đã được cài đặt trên máy chủ và được bật trong database đích.
3. Một database và tài khoản ứng dụng có quyền kết nối, tạo hoặc sử dụng schema và thực hiện các thao tác dữ liệu cần thiết.
4. Kết nối JDBC được cấu hình đúng trong Spring Boot.

Trong môi trường phát triển, có thể dùng Docker để khởi chạy PostgreSQL image đã tích hợp PGvector. Với môi trường dùng chung hoặc production, cần thống nhất cách cài extension, quản lý schema, cấp quyền, sao lưu và phục hồi với nhóm vận hành cơ sở dữ liệu.

Không nên phụ thuộc vào việc ứng dụng tự tạo cấu trúc bảng trong mỗi lần triển khai production. Hãy quản lý thay đổi schema bằng công cụ migration và quy trình triển khai của dự án. Việc bật **initialize-schema** trong production cần được cân nhắc theo quyền database và chính sách quản lý thay đổi.

## 7. Kiểm tra các bean được tự cấu hình

Khi các starter và cấu hình hợp lệ, Spring Boot có thể tự cấu hình **EmbeddingModel** và **VectorStore**. Ứng dụng có thể inject các abstraction này vào service:

~~~java
@Service
public class KnowledgeSearchService {

    private final EmbeddingModel embeddingModel;
    private final VectorStore vectorStore;

    public KnowledgeSearchService(
            EmbeddingModel embeddingModel,
            VectorStore vectorStore) {
        this.embeddingModel = embeddingModel;
        this.vectorStore = vectorStore;
    }

    public float[] createEmbedding(String text) {
        return embeddingModel.embed(text);
    }

    public List<Document> search(String question) {
        return vectorStore.similaritySearch(
            SearchRequest.builder()
                .query(question)
                .topK(5)
                .build()
        );
    }
}
~~~

Đoạn mã minh họa việc inject abstraction; dự án cần các import và dependency tương ứng. Trong một ứng dụng thực tế, không nhất thiết phải gọi **EmbeddingModel** trực tiếp trong mọi service. **VectorStore** có thể dùng embedding model đã được cấu hình để tạo vector khi thêm tài liệu và khi tìm kiếm. Giữ một luồng tạo embedding thống nhất giúp tránh trường hợp tài liệu được lưu bằng một mô hình nhưng truy vấn lại được mã hóa bằng mô hình khác.

Sau khi ứng dụng khởi động, kiểm tra lần lượt:

- **EmbeddingModel** được tạo và có thể xử lý một chuỗi thử nghiệm.
- **VectorStore** được tạo và kết nối được tới database.
- Một tài liệu thử nghiệm có thể được thêm vào kho.
- Một truy vấn có thể tìm lại tài liệu phù hợp.
- Metadata và điều kiện lọc hoạt động đúng với dữ liệu thử nghiệm.

Không chỉ kiểm tra ứng dụng khởi động thành công. Lỗi kết nối database hoặc lỗi gọi API embedding có thể chỉ xuất hiện khi thực hiện thao tác đầu tiên.

## 8. Lỗi cấu hình thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không có bean **EmbeddingModel** | Thiếu starter mô hình, cấu hình sai hoặc auto-configuration không được kích hoạt | Kiểm tra dependency, điều kiện cấu hình và log khởi động |
| Không có bean **VectorStore** | Thiếu starter vector store hoặc thiếu cấu hình backend | Kiểm tra starter PGvector, DataSource và thuộc tính vector store |
| Gọi API embedding bị từ chối | Khóa API thiếu, sai hoặc không có quyền | Kiểm tra biến môi trường và quyền của khóa, tránh ghi giá trị bí mật vào log |
| Không kết nối được PostgreSQL | URL, tài khoản, mật khẩu, driver hoặc mạng không đúng | Kiểm tra JDBC URL, driver, quyền truy cập và trạng thái database |
| Lỗi số chiều vector | Cấu hình dimensions không khớp vector do mô hình trả về | Xác nhận model, tùy chọn dimensions và schema của vector store |
| Không khởi tạo được cấu trúc PGvector | Extension chưa được cài hoặc tài khoản thiếu quyền | Kiểm tra extension, schema và quyền database |
| Có nhiều bean embedding model | Đưa nhiều starter mô hình vào classpath hoặc tự khai báo nhiều bean | Chọn bean rõ ràng bằng cấu hình phù hợp hoặc giới hạn provider cần dùng |

Khi gặp lỗi, hãy xác định lỗi thuộc lớp mô hình, lớp lưu trữ hay lớp kết nối trước khi thay đổi dependency. Thêm nhiều starter cùng lúc có thể làm tăng số cấu hình tự động và khiến nguyên nhân lỗi khó xác định hơn.

## 9. Quy trình chọn starter cho một dự án mới

Có thể thực hiện theo thứ tự sau:

1. Xác định nguồn embedding: dịch vụ đám mây hay mô hình chạy cục bộ; kiểm tra ngôn ngữ, chất lượng, độ trễ, giới hạn và chi phí.
2. Xác định kho vector: chọn PGvector nếu PostgreSQL đáp ứng quy mô và yêu cầu vận hành; nếu không, đánh giá các backend khác.
3. Chọn đúng một starter mô hình cho luồng chính và một starter vector store cho backend đã chọn.
4. Import Spring AI BOM tương thích với Spring Boot và để BOM quản lý phiên bản các starter.
5. Cấu hình khóa truy cập, DataSource, số chiều vector và phép đo tương đồng.
6. Khởi tạo môi trường phát triển, thêm một số tài liệu mẫu và thử truy vấn.
7. Đánh giá chất lượng top-k, độ trễ, khả năng lọc metadata và chi phí trước khi đưa cấu hình vào production.

Đối với ứng dụng dùng OpenAI và PostgreSQL, cặp starter **spring-ai-starter-model-openai** cùng **spring-ai-starter-vector-store-pgvector** là điểm khởi đầu rõ ràng. Khi thay nhà cung cấp embedding, thay starter mô hình và cấu hình tương ứng; khi thay kho vector, thay starter vector store và cấu hình backend. Trong cả hai trường hợp, phải bảo đảm vector của tài liệu và vector truy vấn thuộc cùng một không gian embedding, đồng thời kiểm tra lại chất lượng truy xuất sau thay đổi.
