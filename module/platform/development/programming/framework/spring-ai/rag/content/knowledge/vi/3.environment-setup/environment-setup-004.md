# Phụ thuộc cho QuestionAnswerAdvisor và RetrievalAugmentationAdvisor

Spring AI cung cấp hai cách tích hợp phổ biến để đưa kết quả truy xuất vào yêu cầu gửi tới mô hình chat: `QuestionAnswerAdvisor` và `RetrievalAugmentationAdvisor`. Để sử dụng chúng, ứng dụng cần khai báo đúng thư viện advisor, mô hình chat, mô hình embedding và adapter của vector store. Hai advisor có mục tiêu gần nhau nhưng thuộc các module khác nhau, vì vậy cần hiểu vai trò từng dependency để tránh thiếu class, xung đột phiên bản hoặc cấu hình một pipeline không có đủ bean khi chạy.

Bài học này tập trung vào việc chuẩn bị dependency cho ứng dụng Retrieval-Augmented Generation bằng Spring AI. Các ví dụ Maven và Gradle dùng cách đặt artifact của dòng Spring AI 1.x. Hãy chọn một phiên bản Spring AI tương thích với phiên bản Spring Boot của dự án và đối chiếu tài liệu của đúng phiên bản đó trước khi nâng cấp, vì tên starter, package và API có thể thay đổi giữa các dòng phát hành.

## 1. Phân biệt hai advisor trước khi thêm dependency

`QuestionAnswerAdvisor` là cách tích hợp RAG trực tiếp với `VectorStore`. Advisor thực hiện tìm kiếm theo câu hỏi, lấy các tài liệu liên quan và bổ sung chúng vào ngữ cảnh của yêu cầu chat. Đây là lựa chọn gọn cho luồng hỏi đáp có một bước truy xuất tương đối cố định.

`RetrievalAugmentationAdvisor` thuộc cách tiếp cận Modular RAG. Nó điều phối các thành phần truy xuất và bổ sung ngữ cảnh thông qua những abstraction như document retriever, query augmenter, document joiner và document post-processor. Nhờ đó, ứng dụng có thể thay đổi hoặc kết hợp các bước trong pipeline theo nhu cầu.

| Nội dung | `QuestionAnswerAdvisor` | `RetrievalAugmentationAdvisor` |
|---|---|---|
| Thư viện chính | `spring-ai-advisors-vector-store` | `spring-ai-rag` |
| Cách tổ chức | Advisor truy vấn trực tiếp `VectorStore` | Advisor điều phối các thành phần RAG |
| Điểm bắt đầu | Có sẵn một vector store và cần hỏi đáp theo ngữ cảnh | Cần tùy biến cách hiểu truy vấn, truy xuất, hợp nhất hoặc xử lý tài liệu |
| Mức độ điều phối | Đơn giản, ít thành phần | Linh hoạt hơn, có thể ghép nhiều thành phần |
| Thành phần truy xuất ví dụ | `VectorStore` | `VectorStoreDocumentRetriever` |

Hai advisor không phải hai model AI và cũng không thay thế vector store. Chúng là thành phần điều phối ở tầng chat. Ứng dụng vẫn phải có chat model để sinh câu trả lời, embedding model để biểu diễn truy vấn và tài liệu, cùng một vector store hoặc nguồn truy xuất tương ứng.

## 2. Nhóm dependency cần có

Một ứng dụng dùng RAG với Spring AI thường cần các nhóm sau:

| Nhóm | Ví dụ dependency | Mục đích |
|---|---|---|
| Quản lý phiên bản | `spring-ai-bom` | Đồng bộ phiên bản các module Spring AI |
| Chat model và embedding model | `spring-ai-starter-model-openai` hoặc starter của provider được chọn | Cung cấp `ChatModel`, `EmbeddingModel` và cấu hình kết nối provider |
| Vector store | `spring-ai-starter-vector-store-pgvector` hoặc starter của vector store khác | Cung cấp adapter tạo bean `VectorStore` |
| Advisor truy xuất vector | `spring-ai-advisors-vector-store` | Cung cấp `QuestionAnswerAdvisor` |
| Bộ khung RAG mô đun | `spring-ai-rag` | Cung cấp `RetrievalAugmentationAdvisor` và các abstraction RAG liên quan |
| Hạ tầng lưu trữ | JDBC driver, starter JDBC hoặc client tương ứng | Kết nối tới hệ lưu trữ được chọn khi adapter cần chúng |

Không phải dự án nào cũng cần tất cả các dependency trong bảng. Nếu chỉ dùng `QuestionAnswerAdvisor`, thư viện `spring-ai-rag` có thể không cần thiết. Nếu chỉ dùng `RetrievalAugmentationAdvisor`, không cần thêm `spring-ai-advisors-vector-store` trừ khi ứng dụng còn sử dụng `QuestionAnswerAdvisor` hoặc một thành phần khác của module đó. Dependency của provider và vector store vẫn phải có trong cả hai trường hợp.

### 2.1. BOM để quản lý phiên bản

Các module Spring AI có quan hệ phụ thuộc lẫn nhau. Nên dùng Spring AI BOM (Bill of Materials) để các artifact được giải quyết về cùng một phiên bản tương thích. Tránh tự đặt những version khác nhau cho `spring-ai-rag`, advisor, model và vector store.

Ví dụ phần `dependencyManagement` trong Maven:

```xml
<properties>
    <spring-ai.version>1.x.y</spring-ai.version>
</properties>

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
```

`1.x.y` là ký hiệu giữ chỗ, cần thay bằng phiên bản cụ thể có trong dự án. Đồng thời kiểm tra ma trận tương thích giữa Spring Boot và Spring AI của bản phát hành đang dùng. BOM quản lý phiên bản dependency Spring AI; nó không tự chọn provider, tạo database hay cấu hình thông tin xác thực.

## 3. Khai báo dependency với Maven

Ví dụ sau dùng OpenAI làm provider cho chat và embedding, PostgreSQL với pgvector làm vector store, đồng thời chuẩn bị cả hai advisor để ứng dụng có thể chọn một trong hai luồng:

```xml
<dependencies>
    <!-- ChatModel và EmbeddingModel -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>

    <!-- VectorStore sử dụng PostgreSQL và pgvector -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
    </dependency>

    <!-- QuestionAnswerAdvisor -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-advisors-vector-store</artifactId>
    </dependency>

    <!-- RetrievalAugmentationAdvisor và các abstraction RAG -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-rag</artifactId>
    </dependency>

    <!-- JDBC driver cho PostgreSQL -->
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Đoạn cấu hình giả định BOM đã được import ở phần `dependencyManagement`. Nếu dùng MySQL, Redis, Milvus, Chroma, Elasticsearch hoặc vector store khác, thay dependency pgvector bằng starter/adapter tương ứng và khai báo client hoặc driver mà adapter đó yêu cầu. Nếu provider chat và provider embedding khác nhau, thêm starter cho từng model cần sử dụng.

Trong dự án Spring Boot, cấu hình DataSource có thể được cung cấp bởi `spring-boot-starter-jdbc` hoặc starter dữ liệu phù hợp. Hãy kiểm tra dependency tree của adapter đang dùng để biết phần nào đã được kéo vào bắc cầu và khai báo trực tiếp các thư viện hạ tầng mà ứng dụng chủ động sử dụng.

## 4. Khai báo dependency với Gradle

Với Gradle, có thể import BOM bằng `platform` rồi khai báo các module tương tự:

```groovy
dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:${springAiVersion}")

    implementation "org.springframework.ai:spring-ai-starter-model-openai"
    implementation "org.springframework.ai:spring-ai-starter-vector-store-pgvector"
    implementation "org.springframework.ai:spring-ai-advisors-vector-store"
    implementation "org.springframework.ai:spring-ai-rag"

    runtimeOnly "org.postgresql:postgresql"
}
```

Khai báo `springAiVersion` trong file cấu hình Gradle của dự án hoặc trong version catalog, và đặt nó bằng phiên bản tương thích đã chọn. Với Gradle Kotlin DSL (`build.gradle.kts`), cú pháp chuỗi và cách khai báo property khác đôi chút, nhưng vẫn dùng `platform(...)` để nhập BOM và `implementation(...)` cho dependency.

Nếu ứng dụng chỉ cần một advisor, hãy giữ dependency tương ứng với advisor đó. Việc thêm cả hai module chỉ hợp lý khi mã nguồn thực sự sử dụng cả hai hoặc cần so sánh hai cách triển khai trong cùng ứng dụng.

## 5. Dependency của từng advisor

### 5.1. QuestionAnswerAdvisor

Dependency trực tiếp cho `QuestionAnswerAdvisor` trong dòng Spring AI 1.x là:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-advisors-vector-store</artifactId>
</dependency>
```

Ngoài thư viện này, ứng dụng cần:

- Một bean `ChatModel` để `ChatClient` gọi LLM.
- Một bean `VectorStore` được cấu hình bằng adapter của nhà cung cấp lưu trữ.
- Một embedding model tương thích với vector đã được lập chỉ mục. Adapter vector store có thể dùng `EmbeddingModel` để tạo vector cho truy vấn hoặc khi thêm tài liệu.
- Dữ liệu đã được nạp vào vector store trước khi hỏi đáp.

Ví dụ cấu hình advisor:

```java
QuestionAnswerAdvisor questionAnswerAdvisor =
    QuestionAnswerAdvisor.builder(vectorStore)
        .searchRequest(SearchRequest.builder()
            .topK(5)
            .similarityThreshold(0.7)
            .build())
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(questionAnswerAdvisor)
    .build();
```

Trong ví dụ, `vectorStore` và `chatModel` là các bean đã được Spring cấu hình. `topK` giới hạn số kết quả tối đa; `similarityThreshold` đặt ngưỡng tương đồng theo cách diễn giải của vector store. Ngưỡng phù hợp phải được hiệu chỉnh trên dữ liệu thực tế, vì điểm tương đồng không phải xác suất câu trả lời đúng.

Khi gọi `chatClient.prompt().user(question).call().content()`, advisor thực hiện truy xuất và bổ sung nội dung liên quan theo cấu hình. Nếu cần thay đổi `SearchRequest` theo từng yêu cầu, có thể cấu hình advisor ở phạm vi lời gọi theo API của phiên bản đang sử dụng.

### 5.2. RetrievalAugmentationAdvisor

Dependency trực tiếp cho bộ khung RAG mô đun là:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-rag</artifactId>
</dependency>
```

Nếu dùng `VectorStoreDocumentRetriever`, ứng dụng vẫn cần một `VectorStore` và các dependency của vector store adapter. Advisor RAG không tự cung cấp database, embedding provider hoặc dữ liệu đã lập chỉ mục.

Ví dụ tạo retriever từ vector store rồi đưa vào advisor:

```java
VectorStoreDocumentRetriever documentRetriever =
    VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .similarityThreshold(0.73)
        .topK(5)
        .build();

RetrievalAugmentationAdvisor retrievalAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .documentRetriever(documentRetriever)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(retrievalAdvisor)
    .build();
```

`RetrievalAugmentationAdvisor` tạo một điểm mở để cấu hình các bước của Modular RAG. Tùy bài toán, ứng dụng có thể bổ sung query augmenter để viết lại hoặc mở rộng truy vấn, document joiner để hợp nhất kết quả, document post-processor để lọc/xử lý tài liệu và các thành phần retriever khác. Không phải pipeline nào cũng cần tất cả các bước; hãy bắt đầu với retriever phù hợp và chỉ thêm thành phần khi có yêu cầu cụ thể.

Tên package, builder method và khả năng cấu hình chi tiết phụ thuộc phiên bản Spring AI. Các import thường gặp trong dòng API này gồm:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
```

Với `QuestionAnswerAdvisor`, import thường dùng là:

```java
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.SearchRequest;
```

Hãy dùng IDE hoặc Javadoc của đúng phiên bản dependency để xác nhận import và chữ ký API khi nâng cấp. Nếu class không được tìm thấy, trước tiên kiểm tra artifact đã được thêm vào classpath và BOM có cùng phiên bản hay chưa.

## 6. Cấu hình model và vector store lúc chạy

Khai báo dependency mới chỉ thêm thư viện vào classpath. Ứng dụng vẫn cần cấu hình kết nối model provider và vector store. Ví dụ dưới đây minh họa OpenAI cùng PostgreSQL/pgvector; tên thuộc tính cụ thể cần đối chiếu với starter và phiên bản đang dùng.

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
      embedding:
        options:
          model: ${OPENAI_EMBEDDING_MODEL}
    vectorstore:
      pgvector:
        initialize-schema: true
  datasource:
    url: ${RAG_DB_URL}
    username: ${RAG_DB_USERNAME}
    password: ${RAG_DB_PASSWORD}
```

Các biến môi trường chứa thông tin xác thực và địa chỉ kết nối được cung cấp khi chạy ứng dụng. Không commit API key hoặc mật khẩu vào repository. Trong production, quản lý secret bằng hệ thống phù hợp của môi trường triển khai.

Với pgvector, database phải có extension `vector` và user kết nối phải có quyền cần thiết. Cờ `initialize-schema` hữu ích khi thử nghiệm hoặc khởi tạo môi trường mới; với production, nên kiểm soát thay đổi schema bằng quy trình migration và quyền database thích hợp. Kích thước vector của cột lưu trữ phải tương thích với embedding model đang dùng. Khi đổi embedding model hoặc số chiều, cần có kế hoạch tái lập chỉ mục.

## 7. Chọn dependency theo tình huống

| Tình huống | Dependency cần tập trung |
|---|---|
| Dùng `QuestionAnswerAdvisor` với pgvector và OpenAI | `spring-ai-advisors-vector-store`, model starter, pgvector starter và JDBC driver |
| Dùng `RetrievalAugmentationAdvisor` với retriever dựa trên pgvector | `spring-ai-rag`, model starter, pgvector starter và JDBC driver |
| Dùng cả hai advisor để so sánh hoặc phục vụ các luồng riêng | Cả `spring-ai-advisors-vector-store` và `spring-ai-rag`, cùng dependency model và vector store |
| Dùng RAG mô đun với nguồn truy xuất tùy chỉnh | `spring-ai-rag`, các module Spring AI mà retriever tùy chỉnh cần, và thư viện kết nối nguồn dữ liệu |
| Đổi provider model | Thay hoặc bổ sung model starter phù hợp, giữ các abstraction và kiểm tra tương thích embedding |
| Đổi vector store | Thay adapter/starter và driver tương ứng; kiểm tra lại filter, metric, xóa và khả năng truy vấn |

Nếu chỉ muốn dùng `QuestionAnswerAdvisor`, không cần thêm `RetrievalAugmentationAdvisor` chỉ vì cả hai đều có chữ “RAG”. Tương tự, dùng `RetrievalAugmentationAdvisor` không bắt buộc phải kéo `spring-ai-advisors-vector-store` nếu không sử dụng module đó.

Không nên đăng ký cả hai advisor làm default cho cùng một `ChatClient` mà không có chủ đích. Cả hai có thể thực hiện truy xuất và bổ sung ngữ cảnh, dẫn tới tìm kiếm lặp, prompt chứa bằng chứng trùng hoặc tăng chi phí. Nếu cần so sánh, hãy tạo hai cấu hình/client riêng hoặc chọn advisor theo từng luồng nghiệp vụ.

## 8. Kiểm tra dependency sau khi khai báo

Sau khi thêm dependency, hãy xác nhận Maven hoặc Gradle đã giải quyết được đúng artifact và không có nhiều phiên bản Spring AI cùng tồn tại.

Với Maven:

```bash
mvn dependency:tree -Dincludes=org.springframework.ai
```

Với Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Có thể kiểm tra nhanh theo các dấu hiệu sau:

- `QuestionAnswerAdvisor` được resolve từ `spring-ai-advisors-vector-store`.
- `RetrievalAugmentationAdvisor` và các abstraction RAG được resolve từ `spring-ai-rag`.
- Model starter tạo được bean `ChatModel` và `EmbeddingModel` theo provider đã cấu hình.
- Vector store starter tạo được bean `VectorStore` và kết nối được tới hệ lưu trữ.
- JDBC driver hoặc client tương ứng có mặt trong runtime classpath.
- Các module Spring AI được quản lý bởi cùng một BOM/version train.

Việc dependency tree hiển thị đúng artifact chưa chứng minh hệ thống hoạt động đầy đủ. Cần khởi động ứng dụng trong môi trường cấu hình hợp lệ, xác nhận bean được tạo, nạp một số tài liệu thử nghiệm và gửi câu hỏi để kiểm tra luồng truy xuất thực tế.

## 9. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Không import được `QuestionAnswerAdvisor` | Thiếu `spring-ai-advisors-vector-store` hoặc dùng package của phiên bản khác | Kiểm tra dependency tree, artifact và import theo Javadoc |
| Không import được `RetrievalAugmentationAdvisor` | Thiếu `spring-ai-rag` hoặc version không đồng bộ | Kiểm tra BOM và runtime/compile classpath |
| Lỗi `NoSuchMethodError` khi chạy | Các module Spring AI bị lệch phiên bản hoặc dependency bắc cầu ghi đè | Dùng BOM, xem dependency tree và loại bỏ version override không cần thiết |
| Không có bean `ChatModel` | Chưa thêm model starter hoặc thiếu cấu hình provider | Kiểm tra starter, API key và cấu hình model |
| Không có bean `VectorStore` | Chưa thêm adapter/starter hoặc cấu hình store chưa hợp lệ | Kiểm tra vector store dependency, DataSource/client và auto-configuration |
| Không có kết quả truy xuất | Chưa nạp tài liệu, embedding không tương thích, filter quá chặt hoặc ngưỡng quá cao | Kiểm tra số lượng vector, metadata, model và SearchRequest |
| Lỗi kết nối database | Thiếu driver, sai URL/credential, database chưa bật extension hoặc chưa sẵn sàng | Kiểm tra DataSource, quyền, extension và trạng thái database |
| Advisor truy xuất hai lần | Cả hai advisor cùng được gắn vào một luồng chat | Kiểm tra `defaultAdvisors` và advisor theo từng request |

Khi nâng cấp Spring AI, hãy nâng các module theo cùng release train rồi biên dịch lại và kiểm thử luồng RAG. Không giải quyết lỗi classpath bằng cách thêm tùy tiện một version riêng vào một artifact, vì điều đó có thể tạo lỗi tương thích ở runtime.

## 10. Checklist chuẩn bị môi trường

Trước khi bắt đầu triển khai advisor, xác nhận các mục sau:

1. Đã chọn phiên bản Spring Boot và Spring AI tương thích.
2. Đã import Spring AI BOM và không tự ghim version lệch cho từng module.
3. Đã chọn provider chat model và embedding model; cấu hình secret qua môi trường.
4. Đã chọn vector store và thêm đúng starter/adapter cùng driver hoặc client cần thiết.
5. Đã thêm `spring-ai-advisors-vector-store` nếu dùng `QuestionAnswerAdvisor`.
6. Đã thêm `spring-ai-rag` nếu dùng `RetrievalAugmentationAdvisor`.
7. Đã kiểm tra `ChatModel`, `EmbeddingModel` và `VectorStore` được cấu hình thành bean.
8. Đã xác nhận embedding dimension, metric tìm kiếm, metadata filter và dữ liệu chỉ mục tương thích.
9. Đã chạy dependency tree và kiểm tra không có nhiều phiên bản Spring AI xung đột.
10. Đã thử nạp tài liệu và gửi một câu hỏi để xác minh advisor lấy được bằng chứng.

Khi dependency và cấu hình runtime được chuẩn bị đúng, `QuestionAnswerAdvisor` giúp khởi đầu nhanh với luồng hỏi đáp dựa trên vector store, còn `RetrievalAugmentationAdvisor` cung cấp nền tảng để xây dựng pipeline RAG mô đun. Việc lựa chọn module nên dựa trên mức độ điều phối mà ứng dụng cần, đồng thời giữ các dependency model, vector store và hạ tầng ở cùng một cấu hình tương thích.
