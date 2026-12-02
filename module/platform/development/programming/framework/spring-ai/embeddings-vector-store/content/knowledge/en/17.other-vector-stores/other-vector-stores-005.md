# Pinecone với chỉ mục và phạm vi dữ liệu do dịch vụ quản lý

Pinecone là dịch vụ vector database được vận hành trên cloud. Ứng dụng tạo embeddings bằng **EmbeddingModel**, gửi các **Document** cùng metadata tới Pinecone và thực hiện tìm kiếm tương đồng trên index đã được tạo trước. Dịch vụ Pinecone quản lý hạ tầng, khả năng phục vụ index và các namespace; ứng dụng quản lý cấu hình kết nối, cách phân vùng dữ liệu, định danh tài liệu và quy tắc truy cập.

Trong Spring AI, **PineconeVectorStore** đưa Pinecone vào abstraction **VectorStore**. Ứng dụng có thể thêm Document, tìm kiếm tương đồng và lọc metadata qua API chung. Tuy nhiên, việc tạo index, chọn cloud/region, cấu hình dimension và metric là công việc ở vòng đời dịch vụ Pinecone. Namespace xác định phạm vi dữ liệu mà một thao tác truy xuất hoặc ghi dữ liệu nhắm tới.

Với **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, cần phân biệt rõ ba lớp: index là cấu trúc vector do Pinecone phục vụ; namespace là phân vùng logic bên trong index; Document ID và metadata nhận diện từng bản ghi. Thiết kế đúng ba lớp này giúp ứng dụng tránh truy vấn nhầm namespace, giới hạn dữ liệu theo tenant và vận hành việc cập nhật, xóa, chuyển phiên bản có kiểm soát.

## 1. Pinecone trong kiến trúc Spring AI

Pinecone là vector database dạng dịch vụ. Ứng dụng không phải tự cài đặt và vận hành một cụm database vector; thay vào đó, ứng dụng kết nối đến project và index do Pinecone cung cấp thông qua API key và tên index.

Một luồng ingestion và retrieval điển hình:

~~~mermaid
flowchart TD
    A["Tài liệu nguồn"] --> B["Chunking và tạo Document"]
    B --> C["EmbeddingModel"]
    C --> D["PineconeVectorStore"]
    B --> D
    D --> E["Pinecone Index"]
    E --> F["Namespace"]
    Q["Câu hỏi người dùng"] --> M["EmbeddingModel"]
    M --> S["Vector truy vấn"]
    S --> D
    D --> F
    F --> R["Document gần nhất"]
~~~

Các thành phần có trách nhiệm riêng:

| Thành phần | Trách nhiệm |
|---|---|
| EmbeddingModel | Chuyển nội dung tài liệu và câu hỏi thành vector |
| PineconeVectorStore | Chuyển Document và thao tác VectorStore sang API Pinecone |
| Pinecone index | Lưu và tìm kiếm vector theo schema, dimension và metric đã khai báo |
| Namespace | Cô lập tập bản ghi trong cùng index |
| Document ID | Nhận diện bản ghi để cập nhật hoặc xóa |
| Metadata | Lưu thuộc tính để lọc, truy nguồn và áp dụng quy tắc nghiệp vụ |
| Ứng dụng Spring | Xác thực người dùng, chọn namespace, kiểm soát ingestion và xử lý kết quả |

Spring AI quản lý tích hợp ở data plane thông qua PineconeVectorStore. Việc tạo, cấu hình, kiểm tra trạng thái và xóa index thuộc control plane của Pinecone, thường được thực hiện qua Pinecone Console hoặc API quản trị của dịch vụ.

## 2. Index và namespace là hai cấp quản lý khác nhau

### 2.1. Index

Index là tài nguyên vector mà Pinecone cung cấp để lưu và truy xuất dữ liệu. Khi tạo index, cần xác định cấu hình phù hợp với embeddings mà ứng dụng sẽ sử dụng, bao gồm:

- Tên index.
- Kiểu vector và schema được hỗ trợ bởi loại index.
- Số chiều của vector.
- Metric dùng để đo khoảng cách hoặc tương đồng.
- Mô hình triển khai, cloud provider và region đối với serverless index.
- Các thiết lập capacity, deletion protection hoặc chính sách vận hành nếu loại index hỗ trợ.

Dimension của index phải khớp với vector do EmbeddingModel tạo ra. Metric phải phù hợp với cách model được huấn luyện và đánh giá. Không thể đổi dimension hoặc metric tùy ý chỉ bằng cách thay application properties trong Spring Boot; thay đổi schema có thể cần tạo index mới và nạp lại embeddings.

### 2.2. Namespace

Namespace là phân vùng logic bên trong một index. Các bản ghi thuộc namespace khác nhau được cô lập trong các thao tác truy vấn thông thường: truy vấn một namespace không tự động trả về bản ghi của namespace khác.

Các cách dùng phổ biến:

- Tách dữ liệu theo tenant hoặc khách hàng.
- Tách knowledge base theo sản phẩm hoặc nghiệp vụ.
- Tách môi trường staging và production.
- Tách dữ liệu theo ngôn ngữ hoặc phiên bản.
- Tách tập dữ liệu thử nghiệm và dữ liệu đang phục vụ.

Namespace không tạo ra một index độc lập. Các namespace vẫn thuộc cùng index và dùng chung cấu hình schema cấp index. Nếu hai nhóm dữ liệu cần dimension, metric hoặc cấu hình index khác nhau, cần xem xét hai index riêng thay vì chỉ tạo hai namespace.

### 2.3. Chọn index hay namespace để phân vùng?

| Nhu cầu | Cách tổ chức thường phù hợp |
|---|---|
| Cùng model, dimension và metric; chỉ khác tenant | Một index, nhiều namespace |
| Cùng cấu hình vector; tách knowledge base | Một index, namespace theo knowledge base hoặc tenant-kb |
| Khác model hoặc dimension | Index riêng |
| Khác metric hoặc schema vector | Index riêng |
| Cần tách môi trường vận hành | Index riêng hoặc project riêng tùy yêu cầu |
| Cần kiểm soát vòng đời và backup độc lập | Cân nhắc index hoặc project riêng |

Không nên tạo một index cho từng người dùng nếu số lượng người dùng lớn và tất cả dùng chung schema. Namespace thường phù hợp hơn cho phân vùng dữ liệu logic. Ngược lại, namespace không thay thế ranh giới hạ tầng hoặc quyền quản trị nếu yêu cầu cách ly đòi hỏi tài nguyên riêng.

## 3. Quản lý index ở phía dịch vụ Pinecone

### 3.1. Chuẩn bị project và API key

Trước khi cấu hình Spring AI, cần có:

1. Pinecone account và project.
2. API key có quyền cần thiết cho index mà ứng dụng sử dụng.
3. Index đã được tạo và sẵn sàng nhận dữ liệu.
4. Tên index và namespace dự kiến.
5. EmbeddingModel cùng dimension đầu ra đã xác nhận.

API key là thông tin xác thực để ứng dụng gọi dịch vụ. Nên lưu trong secret manager hoặc biến môi trường của môi trường triển khai. Không commit key vào source code, file cấu hình dùng chung hoặc log.

### 3.2. Chọn dimension và metric

Dimension phải khớp vector thực tế. Ví dụ, nếu EmbeddingModel trả về 1.536 phần tử thì vector field của index phải được tạo với dimension tương ứng. Không suy ra dimension từ tên model nếu provider có tùy chọn thay đổi kích thước đầu ra; hãy xác nhận bằng cấu hình model và một phép kiểm tra thực tế.

Metric thường gặp gồm cosine, Euclidean và dot product. Chọn metric theo khuyến nghị của model và kết quả đánh giá retrieval. Không so sánh trực tiếp score giữa index có metric hoặc model khác nhau nếu chưa hiệu chuẩn.

Ví dụ minh họa một serverless vector index dùng dense vector 1.536 chiều và cosine:

~~~text
Index name: support-knowledge
Vector field: dense embedding
Dimension: 1536
Metric: cosine
Deployment: serverless
Cloud: AWS
Region: us-east-1
~~~

Đây chỉ là cấu hình minh họa. Cloud và region phải được chọn theo nơi ứng dụng chạy, yêu cầu độ trễ, chính sách dữ liệu và các region Pinecone hỗ trợ cho project.

### 3.3. Chờ index sẵn sàng trước khi kết nối ứng dụng

Tạo index là thao tác quản trị có thể mất thời gian. Sau khi yêu cầu tạo được chấp nhận, cần kiểm tra trạng thái index cho đến khi dịch vụ báo sẵn sàng. Không nên khởi chạy ingestion ngay khi chỉ mới có tên index trong cấu hình.

Một quy trình provisioning nên:

- Tạo index qua Pinecone Console hoặc API quản trị.
- Chờ trạng thái ready.
- Đọc lại cấu hình dimension, metric, deployment và endpoint/host theo hướng dẫn dịch vụ.
- Kiểm tra API key có quyền truy cập index.
- Chạy một thao tác kết nối hoặc kiểm tra nhẹ trước khi mở ingestion.

Spring AI Pinecone starter yêu cầu index đã được tạo. Cấu hình PineconeVectorStore xác định cách kết nối đến index, không phải thay thế quy trình quản trị vòng đời index.

### 3.4. Serverless và capacity

Với serverless index, Pinecone quản lý việc cấp phát hạ tầng, khả năng mở rộng và tính sẵn sàng theo mô hình dịch vụ. Chi phí thường gắn với dung lượng lưu trữ và hoạt động truy vấn/ghi theo chính sách hiện hành của dịch vụ.

Một số loại index hoặc gói dịch vụ có thể cung cấp các tùy chọn capacity khác nhau. Cần xem tài liệu và bảng giá tại thời điểm triển khai để chọn chế độ phù hợp. Không nên đưa thông số capacity cố định từ một môi trường thử nghiệm vào production mà chưa đo tải.

### 3.5. Bảo vệ và xóa index

Index chứa dữ liệu đã embedding và metadata. Xóa index có thể loại bỏ toàn bộ dữ liệu trong index, ảnh hưởng đến mọi namespace thuộc index đó. Vì vậy:

- Giới hạn quyền quản trị index.
- Bật deletion protection nếu dịch vụ và quy trình vận hành hỗ trợ.
- Xác nhận project, index name và môi trường trước thao tác xóa.
- Có quy trình backup/restore hoặc tái tạo embeddings khi cần.
- Không cho endpoint nghiệp vụ thông thường quyền xóa index.

Xóa một namespace hoặc các vector trong namespace là thao tác khác với xóa toàn bộ index. Cần chọn đúng phạm vi trước khi thực hiện.

## 4. Namespace và phạm vi dữ liệu

### 4.1. Namespace mặc định

Pinecone có namespace mặc định với tên rỗng. Nếu thao tác ghi không chỉ định namespace, dữ liệu được ghi vào namespace mặc định. Nếu truy vấn cũng không chỉ định namespace, truy vấn sẽ tìm trong namespace mặc định.

Một lỗi phổ biến là ghi dữ liệu vào namespace có tên nhưng truy vấn lại dùng namespace mặc định. Lời gọi truy vấn vẫn có thể thành công về mặt kỹ thuật nhưng trả về danh sách rỗng. Khi gặp tình huống này, cần kiểm tra namespace được dùng ở cả ingestion và retrieval trước khi kết luận dữ liệu chưa được nạp.

### 4.2. Tên namespace phải được quản lý nhất quán

Ứng dụng nên có một quy tắc tạo namespace ổn định, ví dụ:

~~~text
tenant-acme-support
tenant-acme-sales
tenant-contoso-support
staging-support
~~~

Không nên tạo namespace bằng cách nối trực tiếp chuỗi tùy ý từ request. Hãy kiểm tra tenant hoặc knowledge base thuộc quyền người dùng, sau đó ánh xạ sang tên namespace đã được server quản lý.

Tên namespace cần tuân thủ giới hạn và quy tắc ký tự của Pinecone. Dùng một hàm chuẩn hóa tập trung để tránh các biến thể như chữ hoa/chữ thường, khoảng trắng hoặc ký tự không hợp lệ làm ứng dụng ghi và đọc vào hai namespace khác nhau.

### 4.3. Namespace không thay thế xác thực và phân quyền

Namespace tạo ranh giới dữ liệu ở cấp truy vấn của Pinecone, nhưng ứng dụng vẫn phải xác thực người gọi và quyết định họ được dùng namespace nào. Không để client tự gửi namespace bất kỳ rồi chuyển thẳng vào Pinecone.

Quy trình đúng:

1. Xác thực người dùng.
2. Lấy tenant và quyền từ security context.
3. Xác định knowledge base mà người dùng được truy cập.
4. Ánh xạ sang namespace phía server.
5. Thực hiện truy vấn với namespace đó.
6. Ghi nhận namespace đã dùng trong audit/log theo chính sách dữ liệu.

Nếu cần cách ly ở cấp project, API key hoặc hạ tầng, hãy dùng cơ chế tương ứng của Pinecone và nền tảng triển khai. Không xem namespace là cơ chế IAM độc lập.

### 4.4. Truy vấn nhiều namespace

Một truy vấn thông thường nhắm đến một namespace. Nếu ứng dụng cần tìm trên nhiều namespace, phải chủ động gửi truy vấn đến từng namespace hoặc dùng khả năng truy vấn nhiều namespace của native Pinecone client nếu phiên bản SDK hỗ trợ.

Khi hợp nhất kết quả từ nhiều namespace:

- Giữ namespace nguồn trong metadata của kết quả.
- Loại trùng theo định danh tài liệu phù hợp.
- Xử lý score theo metric và cách xếp hạng tương ứng.
- Áp dụng quyền truy cập cho từng namespace trước khi truy vấn.
- Giới hạn số namespace để kiểm soát độ trễ và chi phí.

Không giả định VectorStore abstraction tự động tìm trên mọi namespace. Cấu hình namespace của PineconeVectorStore thường xác định phạm vi mặc định của instance; truy vấn đa namespace cần một thiết kế riêng.

## 5. Cấu hình PineconeVectorStore trong Spring AI

### 5.1. Dependency

Với Spring Boot auto-configuration trong Spring AI 2.1.0, sử dụng starter:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-pinecone</artifactId>
</dependency>
~~~

Ứng dụng cũng cần một implementation của **EmbeddingModel** và dependency/model starter tương ứng. Sử dụng Spring AI BOM để quản lý phiên bản các artifact tương thích.

### 5.2. Cấu hình application.yml

Ví dụ:

~~~yaml
spring:
  ai:
    vectorstore:
      pinecone:
        api-key: ${PINECONE_API_KEY}
        index-name: support-knowledge
        namespace: tenant-acme-support
        content-field-name: document_content
        distance-metadata-field-name: distance
        server-side-timeout: 20s
~~~

Các thuộc tính chính:

| Property | Ý nghĩa |
|---|---|
| api-key | API key dùng để kết nối Pinecone |
| index-name | Tên index đã được tạo trong project |
| namespace | Namespace mặc định mà PineconeVectorStore sử dụng |
| content-field-name | Metadata field dùng để lưu nội dung văn bản gốc; mặc định là document_content |
| distance-metadata-field-name | Metadata field dùng để lưu distance; mặc định là distance |
| server-side-timeout | Timeout cho thao tác phía dịch vụ theo cấu hình adapter |

Không đưa API key thật vào file cấu hình được commit. Có thể dùng biến môi trường, secret manager hoặc cơ chế cấu hình bảo mật của nền tảng triển khai.

### 5.3. Tạo bean PineconeVectorStore thủ công

Nếu cần cấu hình tường minh, có thể dùng builder:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pinecone.PineconeVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PineconeVectorStoreConfiguration {

    @Bean
    VectorStore pineconeVectorStore(EmbeddingModel embeddingModel) {
        return PineconeVectorStore.builder(embeddingModel)
                .apiKey(System.getenv("PINECONE_API_KEY"))
                .indexName("support-knowledge")
                .namespace("tenant-acme-support")
                .contentFieldName("document_content")
                .build();
    }
}
~~~

Ví dụ dùng một namespace cố định cho bean. Với ứng dụng nhiều tenant, không nên tạo một bean có namespace do client tùy ý điều khiển. Có thể dùng cấu hình và factory phía server cho các namespace đã được cấp quyền, hoặc dùng native client khi cần thao tác động theo namespace.

### 5.4. Dùng VectorStore để thêm và tìm kiếm

Sau khi PineconeVectorStore được cấu hình, service nghiệp vụ có thể sử dụng abstraction chung:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class SupportKnowledgeService {

    private final VectorStore vectorStore;

    public SupportKnowledgeService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void ingest() {
        List<Document> documents = List.of(
                new Document(
                        "Khách hàng có thể yêu cầu hoàn tiền trong vòng 30 ngày.",
                        Map.of(
                                "source_id", "refund-policy",
                                "language", "vi",
                                "category", "policy"
                        )
                ),
                new Document(
                        "Yêu cầu hỗ trợ cần có mã đơn hàng và thông tin liên hệ.",
                        Map.of(
                                "source_id", "support-guide",
                                "language", "vi",
                                "category", "guide"
                        )
                )
        );

        vectorStore.add(documents);
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

PineconeVectorStore dùng EmbeddingModel để tạo vector cho Document khi ghi và cho truy vấn khi tìm kiếm. Index phải có dimension tương ứng với model; namespace của bean xác định nơi các thao tác được thực hiện.

## 6. Metadata và lọc trong namespace

Namespace phân chia dữ liệu ở cấp rộng. Metadata filter cho phép giới hạn bản ghi bên trong namespace theo thuộc tính chi tiết hơn, chẳng hạn source ID, loại tài liệu, ngôn ngữ hoặc trạng thái.

Ví dụ tìm trong namespace đã cấu hình và chỉ lấy tài liệu tiếng Việt thuộc nhóm policy:

~~~java
SearchRequest request = SearchRequest.builder()
        .query("Điều kiện hoàn tiền cho khách hàng là gì?")
        .topK(5)
        .filterExpression("language == 'vi' && category == 'policy'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Spring AI chuyển metadata filter portable sang biểu thức filter tương ứng của Pinecone. Có thể dùng biểu thức chuỗi hoặc **FilterExpressionBuilder**:

~~~java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression filter = b.and(
        b.eq("language", "vi"),
        b.eq("category", "policy")
).build();
~~~

Các trường metadata cần được lưu với kiểu dữ liệu nhất quán. Nếu muốn filter theo một thuộc tính, hãy kiểm tra chính sách indexing metadata của index/namespace và khả năng hỗ trợ filter của adapter. Không nên giả định mọi metadata field đều có cùng chi phí hoặc cách lập chỉ mục.

Metadata filter không thay thế namespace. Namespace xác định partition được truy vấn; metadata filter tiếp tục thu hẹp bản ghi trong partition đó. Với dữ liệu nhiều tenant, tenant scope nên được xác định ở phía server và phải được áp dụng trong mọi đường truy vấn.

## 7. Quản lý ID, cập nhật và xóa Document

### 7.1. Dùng ID ổn định

Mỗi Document trong Pinecone cần một định danh để cập nhật hoặc xóa. Nếu ứng dụng tạo ID ngẫu nhiên mỗi lần ingestion, việc nạp lại cùng tài liệu có thể tạo nhiều bản ghi trùng.

Nên xây dựng ID ổn định từ định danh nguồn và chunk, ví dụ:

~~~text
refund-policy-v3-chunk-0001
refund-policy-v3-chunk-0002
support-guide-v2-chunk-0001
~~~

ID phải duy nhất trong namespace theo quy ước ứng dụng. Nếu cùng ID được ghi lại trong cùng namespace, thao tác upsert của Pinecone cập nhật bản ghi tương ứng. Cần giữ quan hệ source ID với chunk ID trong manifest để có thể xóa toàn bộ chunk của một tài liệu.

### 7.2. Cập nhật tài liệu

Khi tài liệu nguồn thay đổi:

1. Tạo version mới của tài liệu.
2. Chia chunk và tạo ID ổn định cho version đó.
3. Tạo embeddings bằng cùng model và cấu hình tương thích với index.
4. Ghi các chunk vào namespace được quản lý.
5. Xác minh số lượng và khả năng truy xuất.
6. Chuyển trạng thái version cũ theo chính sách.
7. Xóa chunk cũ khi đã đủ điều kiện.

Nếu thay model hoặc dimension, không chỉ cập nhật nội dung trong cùng index. Cần đánh giá việc tạo index mới vì vector thuộc các không gian biểu diễn khác nhau không nên bị trộn lẫn.

### 7.3. Xóa theo ID

VectorStore abstraction cung cấp thao tác xóa theo danh sách Document ID. Với PineconeVectorStore, ID được xóa trong namespace đã cấu hình cho store. Cần lấy đúng ID từ manifest và xác minh namespace trước khi gửi yêu cầu.

Không dùng source ID để thay cho chunk ID nếu một tài liệu đã được chia thành nhiều Document. Nếu muốn xóa tất cả vector trong một namespace, đây là thao tác quản trị rộng hơn; cần dùng API phù hợp của Pinecone và kiểm tra kỹ namespace đích.

### 7.4. Xóa namespace hoặc index

Các phạm vi xóa có mức ảnh hưởng khác nhau:

| Thao tác | Phạm vi |
|---|---|
| Xóa Document theo ID | Một hoặc một nhóm bản ghi |
| Xóa toàn bộ vector trong namespace | Tất cả bản ghi trong namespace được chọn |
| Xóa namespace | Namespace và dữ liệu thuộc namespace theo API Pinecone |
| Xóa index | Toàn bộ dữ liệu và namespace thuộc index |

Ứng dụng nghiệp vụ thường chỉ nên cho phép xóa Document hoặc version theo quy trình đã kiểm soát. Xóa namespace và index nên thuộc quy trình quản trị riêng, có xác nhận môi trường, audit và quyền cao hơn.

## 8. Quản lý nhiều tenant và nhiều môi trường

### 8.1. Chọn mô hình namespace

Với một index dùng chung cho nhiều tenant, có thể tạo namespace theo tenant:

~~~text
support-index
  ├── tenant-acme
  ├── tenant-contoso
  └── tenant-northwind
~~~

Nếu mỗi tenant có nhiều knowledge base, có thể dùng namespace theo tổ hợp tenant và knowledge base:

~~~text
tenant-acme-support
tenant-acme-product
tenant-contoso-support
~~~

Chọn cách đặt tên sao cho:

- Không bị trùng giữa các tenant.
- Có thể ánh xạ ngược về tenant/knowledge base trong hệ thống quản lý.
- Tuân thủ quy tắc tên namespace của Pinecone.
- Không chứa thông tin cá nhân hoặc bí mật trong tên.
- Không tạo quá nhiều namespace không cần thiết.

### 8.2. Tách staging và production

Không nên để dữ liệu thử nghiệm và dữ liệu production cùng namespace. Có thể dùng index riêng hoặc namespace riêng tùy yêu cầu cách ly, quyền quản trị và vòng đời. Nếu cần tách credential hoặc chính sách mạng, project riêng có thể phù hợp hơn.

### 8.3. Không tìm trên mọi namespace một cách ngầm định

Pinecone không tự động tìm xuyên mọi namespace trong một truy vấn thông thường. Nếu ứng dụng cần tìm nhiều phạm vi, phải xác định danh sách namespace có quyền, thực hiện các truy vấn tương ứng và hợp nhất kết quả. Không được dùng một truy vấn đa namespace để bỏ qua kiểm tra quyền.

## 9. Vận hành và quan sát Pinecone

### 9.1. Theo dõi index và namespace

Nên theo dõi:

- Trạng thái sẵn sàng của index.
- Số vector theo namespace.
- Dung lượng dữ liệu và mức sử dụng theo thông tin dịch vụ cung cấp.
- Tỷ lệ lỗi khi upsert, query và delete.
- Độ trễ truy vấn và thời gian timeout.
- Tỷ lệ truy vấn không có kết quả.
- Mức tăng dữ liệu và chi phí theo từng index/namespace nếu báo cáo dịch vụ hỗ trợ.

Khi truy vấn trả về rỗng dù biết dữ liệu tồn tại, kiểm tra namespace trước tiên. Việc ghi vào namespace có tên nhưng đọc ở namespace mặc định là lỗi cấu hình dễ gặp và có thể không tạo exception.

### 9.2. Timeout và retry

Pinecone là dịch vụ từ xa nên request có thể gặp timeout, lỗi mạng hoặc giới hạn tải. Cần:

- Cấu hình timeout phù hợp với SLA.
- Retry có backoff cho lỗi tạm thời và giới hạn số lần thử.
- Dùng ID ổn định để hỗ trợ ghi lại an toàn khi upsert.
- Phân biệt timeout chưa rõ kết quả với lỗi chắc chắn thất bại.
- Không retry vô hạn với lỗi xác thực, cấu hình index hoặc schema.
- Ghi request ID, operation, index và namespace để truy vết.

Không nên log API key hoặc nội dung tài liệu nhạy cảm. Với yêu cầu xóa, cần xác minh trạng thái khi client timeout vì dịch vụ có thể đã thực hiện thao tác nhưng phản hồi không đến được ứng dụng.

### 9.3. Quản lý thay đổi index

Index là tài nguyên do dịch vụ quản lý. Khi đổi model, dimension hoặc metric, nên tạo index mới và chuyển dữ liệu theo từng bước:

1. Ghi lại cấu hình index cũ.
2. Tạo index mới với dimension, metric và deployment đã xác nhận.
3. Backfill Document và embeddings vào index mới.
4. So sánh số lượng bản ghi, namespace và chất lượng retrieval.
5. Chạy thử với truy vấn đại diện.
6. Chuyển cấu hình ứng dụng sang index mới.
7. Theo dõi sau chuyển đổi và giữ phương án rollback.
8. Xóa index cũ sau thời gian lưu giữ và phê duyệt phù hợp.

Không thay index name trong cấu hình ứng dụng trước khi index mới sẵn sàng. Nếu ứng dụng có nhiều instance, cần quản lý thời điểm chuyển cấu hình để tránh một phần traffic ghi vào index cũ và phần khác đọc index mới.

## 10. Truy cập tính năng Pinecone riêng qua native client

**VectorStore** abstraction giúp ứng dụng dùng chung các thao tác add, similarity search và delete. Một số thao tác quản trị hoặc tính năng đặc thù của Pinecone có thể không được biểu diễn đầy đủ trong interface chung.

PineconeVectorStore cung cấp phương thức **getNativeClient()** để truy cập Pinecone client nền tảng khi cần. Ví dụ:

~~~java
import java.util.Optional;

import org.springframework.ai.vectorstore.pinecone.PineconeVectorStore;
import org.springframework.context.ApplicationContext;

import io.pinecone.clients.Pinecone;

public class PineconeAdministration {

    public Optional<Pinecone> nativeClient(
            ApplicationContext context
    ) {
        PineconeVectorStore store =
                context.getBean(PineconeVectorStore.class);
        return store.getNativeClient();
    }
}
~~~

Đây là ví dụ lấy client; API quản trị cụ thể phụ thuộc phiên bản Pinecone Java SDK được Spring AI sử dụng. Dùng native client khi cần tính năng Pinecone riêng, nhưng nên đặt trong một adapter/service quản trị riêng để phần nghiệp vụ thông thường vẫn dùng VectorStore abstraction.

Không nên đưa native client ra controller hoặc cho phép request của người dùng gọi trực tiếp thao tác quản trị index. Các thao tác như tạo index, xóa namespace hoặc thay đổi capacity cần quyền riêng và audit.

## 11. Ví dụ cấu trúc service quản lý phạm vi dữ liệu

Một ứng dụng có thể tách việc xác định phạm vi khỏi logic tìm kiếm:

~~~java
public record KnowledgeScope(
        String tenantId,
        String knowledgeBase
) {
}

public interface KnowledgeScopeResolver {
    KnowledgeScope currentScope();
}

public interface ScopedVectorStoreFactory {
    VectorStore forScope(KnowledgeScope scope);
}
~~~

Factory phía server ánh xạ scope đã xác thực sang PineconeVectorStore được cấu hình cho namespace tương ứng. Factory cần tái sử dụng instance theo namespace thay vì tạo client mới cho từng request.

Ví dụ service nghiệp vụ:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class ScopedKnowledgeService {

    private final KnowledgeScopeResolver scopeResolver;
    private final ScopedVectorStoreFactory vectorStoreFactory;

    public ScopedKnowledgeService(
            KnowledgeScopeResolver scopeResolver,
            ScopedVectorStoreFactory vectorStoreFactory
    ) {
        this.scopeResolver = scopeResolver;
        this.vectorStoreFactory = vectorStoreFactory;
    }

    public List<Document> search(String question) {
        KnowledgeScope scope = scopeResolver.currentScope();
        VectorStore scopedStore = vectorStoreFactory.forScope(scope);
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .build();

        return scopedStore.similaritySearch(request);
    }
}
~~~

Ví dụ nhấn mạnh việc lấy scope từ phía server. Factory chịu trách nhiệm kiểm tra quyền, ánh xạ scope sang namespace và trả về store đã được cấu hình đúng. Cách này tránh lỗi tạo biến namespace nhưng vẫn gọi một bean đang trỏ tới namespace cố định khác.

Nếu ứng dụng cần chọn namespace động theo request, có hai hướng:

- Dùng factory phía server lấy PineconeVectorStore đã cấu hình cho namespace được phép, với cache và vòng đời bean được quản lý cẩn thận.
- Dùng native Pinecone client qua một adapter riêng để truyền namespace tường minh trong từng thao tác.

Không tạo một vector store mới cho mỗi request mà không kiểm soát connection, client và bộ nhớ. Cũng không để người dùng truyền namespace trực tiếp mà không kiểm tra quyền.

## 12. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Kết nối thất bại | API key sai hoặc thiếu quyền | Kiểm tra secret, project và quyền của key |
| Index không tồn tại | Sai index name hoặc chưa provisioning | Kiểm tra tên và trạng thái index trong Pinecone |
| Ghi thành công nhưng search trả rỗng | Ghi và đọc ở namespace khác nhau | Kiểm tra namespace của cả hai thao tác |
| Lỗi dimension | Index và EmbeddingModel không cùng số chiều | Xác nhận vector thực tế và tạo index phù hợp |
| Kết quả không liên quan | Metric không phù hợp hoặc model không nhất quán | Kiểm tra embedding profile và đánh giá retrieval |
| Metadata filter không hoạt động | Sai tên key, kiểu dữ liệu hoặc metadata indexing policy | Chuẩn hóa metadata schema và kiểm tra adapter |
| Xóa nhầm dữ liệu | Chọn sai namespace hoặc dùng selector quá rộng | Xác thực scope, source ID và version trước khi xóa |
| Dữ liệu trùng sau ingestion lại | Document ID không ổn định | Tạo ID theo source/version/chunk và lưu manifest |
| Timeout khi upsert hoặc delete | Lỗi mạng hoặc dịch vụ xử lý chậm | Retry có giới hạn, xác minh kết quả và ghi tiến độ |
| Không tìm thấy trên nhiều namespace | VectorStore chỉ truy vấn namespace được cấu hình | Truy vấn từng namespace có quyền rồi hợp nhất kết quả |

## 13. Checklist triển khai

- Tạo Pinecone project và API key có quyền tối thiểu cần thiết.
- Provision index trước khi cấu hình PineconeVectorStore.
- Xác nhận dimension và metric khớp với EmbeddingModel.
- Chọn cloud, region và loại index theo vị trí ứng dụng cùng yêu cầu vận hành.
- Chờ index sẵn sàng trước ingestion.
- Quy định namespace theo tenant/knowledge base/environment.
- Dùng cùng namespace khi ghi, tìm kiếm và xóa.
- Xác định namespace ở server sau khi kiểm tra quyền.
- Lưu Document ID ổn định và manifest source-to-chunk.
- Chuẩn hóa metadata field và kiểm tra khả năng filter.
- Cấu hình API key qua secret management.
- Theo dõi trạng thái index, vector count, latency, lỗi và chi phí.
- Dùng quy trình migration khi đổi dimension, metric hoặc model.
- Giới hạn quyền và audit cho thao tác xóa namespace/index.

## 14. Kết luận

Pinecone cung cấp vector database được quản lý trên cloud; ứng dụng Spring AI kết nối đến index đã được provisioning thông qua **PineconeVectorStore**. Index xác định schema, dimension, metric và nơi dịch vụ vận hành dữ liệu. Namespace chia index thành các phạm vi logic, thường dùng để tách tenant, knowledge base, môi trường hoặc phiên bản.

Spring AI cung cấp starter và cấu hình cho API key, index name, namespace cùng các trường metadata. Sau khi cấu hình, ứng dụng có thể thêm Document, tìm kiếm tương đồng và dùng metadata filter qua VectorStore abstraction. Các thao tác quản trị index và tính năng Pinecone đặc thù có thể cần Console hoặc native client.

Thiết kế quan trọng nhất là quản lý index ở vòng đời dịch vụ, quản lý namespace ở phía server và dùng cùng phạm vi cho ingestion, retrieval, update và deletion. Khi kết hợp ID ổn định, metadata nhất quán, phân quyền rõ ràng và giám sát trạng thái dịch vụ, ứng dụng có thể khai thác Pinecone như một vector store có khả năng mở rộng mà vẫn kiểm soát được phạm vi dữ liệu.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – Pinecone Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/pinecone.html)
- [Pinecone – Working with serverless indexes](https://sdk.pinecone.io/python/how-to/indexes/serverless.html)
- [Pinecone – Working with namespaces](https://sdk.pinecone.io/python/how-to/vectors/namespaces.html)
