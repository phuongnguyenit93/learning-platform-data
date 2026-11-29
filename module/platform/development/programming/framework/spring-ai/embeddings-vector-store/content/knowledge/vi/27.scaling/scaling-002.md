# Tự triển khai EmbeddingModel và ánh xạ yêu cầu, phản hồi, lỗi

Spring AI cung cấp nhiều adapter EmbeddingModel cho các nhà cung cấp phổ biến. Khi cần kết nối một dịch vụ embedding nội bộ, một API của nhà cung cấp chưa có starter, một model chạy trong hạ tầng riêng hoặc một gateway thống nhất của doanh nghiệp, ứng dụng có thể tự triển khai interface EmbeddingModel.

Điểm quan trọng là adapter phải chuyển đổi đúng hợp đồng ở cả hai chiều: nhận EmbeddingRequest và EmbeddingOptions, gửi request theo giao thức của provider, ánh xạ từng vector trong response về EmbeddingResponse, rồi chuyển lỗi của provider thành loại exception phù hợp. Nếu chỉ trả về một mảng float mà bỏ qua thứ tự, dimensions, metadata và lỗi, adapter có thể chạy được trong ví dụ nhỏ nhưng gây lỗi khó tìm khi được VectorStore sử dụng trong ingestion hoặc retrieval.

Với module SPRING_AI_EMBEDDINGS_VECTOR_STORE, EmbeddingModel là lớp nối giữa pipeline xử lý Document và các vector store như PGvector, Redis, Qdrant, Milvus hoặc Neo4j. Tự triển khai adapter giúp thay đổi provider mà phần code gọi vector store vẫn dùng cùng abstraction của Spring AI.

## 1. EmbeddingModel nằm ở đâu trong kiến trúc Spring AI?

EmbeddingModel là một phần của Model API tổng quát. Nó nhận EmbeddingRequest và trả về EmbeddingResponse. Các phương thức tiện ích như embed(String), embed(List<String>), embed(Document) và embedForResponse(List<String>) được xây dựng quanh phương thức call(...).

~~~mermaid
flowchart TD
    A[Document hoặc query text] --> B[EmbeddingModel]
    B --> C[EmbeddingRequest]
    C --> D[Custom provider adapter]
    D --> E[HTTP / SDK / local runtime]
    E --> F[Provider response]
    F --> G[EmbeddingResponse]
    G --> H[float vectors]
    H --> I[VectorStore hoặc ứng dụng]
~~~

Một implementation cần hiểu các lớp chính:

| Thành phần | Vai trò |
|---|---|
| EmbeddingModel | Hợp đồng chuẩn để tạo vector từ text hoặc Document |
| EmbeddingRequest | Danh sách input text và tùy chọn của lần gọi |
| EmbeddingOptions | Các tùy chọn chung như model và dimensions; provider có thể mở rộng thêm |
| EmbeddingResponse | Danh sách kết quả embedding cùng metadata của lần gọi |
| Embedding | Một vector float, vị trí index và metadata riêng của kết quả |
| EmbeddingResponseMetadata | Metadata cấp response như model và usage |
| EmbeddingResultMetadata | Metadata gắn với một vector cụ thể |

Trong Spring AI 2.1.0, interface có dạng:

~~~java
public interface EmbeddingModel
        extends Model<EmbeddingRequest, EmbeddingResponse> {

    EmbeddingResponse call(EmbeddingRequest request);

    float[] embed(Document document);

    // Các phương thức tiện ích khác có implementation mặc định.
}
~~~

Phần code của provider adapter tập trung vào call(...). Các shortcut của interface sử dụng kết quả từ phương thức này để tạo vector đơn hoặc danh sách vector.

## 2. Chọn cách triển khai: EmbeddingModel hay AbstractEmbeddingModel?

Có hai cách thường dùng:

| Cách | Khi nào dùng? | Trách nhiệm chính |
|---|---|---|
| Implement EmbeddingModel trực tiếp | Muốn kiểm soát rõ toàn bộ hợp đồng, dimensions và cách xử lý Document | Tự triển khai call(...), embed(Document) và dimensions() |
| Kế thừa AbstractEmbeddingModel | Muốn dùng cơ chế cache dimensions có sẵn và giảm một phần code lặp | Triển khai lời gọi provider; kiểm tra các phương thức trừu tượng còn lại của phiên bản đang dùng |

AbstractEmbeddingModel cung cấp cache cho số chiều embedding. Tuy nhiên, nó không thay thế việc ánh xạ request/response và xử lý lỗi của provider. Với adapter có dimensions cố định, triển khai trực tiếp EmbeddingModel và override dimensions() là cách dễ đọc, dễ kiểm tra.

Không nên để dimensions() mặc định gọi endpoint từ xa trong mọi lần khởi tạo nếu model đã biết trước kích thước vector. Implementation mặc định có thể embed một chuỗi thử nghiệm để đo số chiều, nghĩa là một lần kiểm tra cấu hình cũng có thể phát sinh request và chi phí provider.

## 3. Hợp đồng đầu vào: EmbeddingRequest và EmbeddingOptions

EmbeddingRequest chứa danh sách input thông qua getInstructions() và tùy chọn thông qua getOptions(). Với một request batch, thứ tự các phần tử input có ý nghĩa: vector trả về ở index i phải tương ứng với input thứ i.

Ví dụ tạo request trực tiếp:

~~~java
import java.util.List;

import org.springframework.ai.embedding.EmbeddingOptions;
import org.springframework.ai.embedding.EmbeddingRequest;

EmbeddingOptions options = EmbeddingOptions.builder()
    .model("acme-multilingual-v2")
    .dimensions(1024)
    .build();

EmbeddingRequest request = new EmbeddingRequest(
    List.of(
        "Spring AI cung cấp abstraction cho embedding.",
        "VectorStore lưu vector và metadata."
    ),
    options
);
~~~

EmbeddingOptions chung có hai trường quan trọng:

- model: tên hoặc ID model mà provider cần sử dụng.
- dimensions: số chiều đầu ra nếu provider cho phép chọn kích thước.

Các provider có thể có tùy chọn riêng như input type, encoding format, task type hoặc metadata mode. Adapter cần nhận diện loại options mà nó hỗ trợ. Không được âm thầm bỏ qua một option có ảnh hưởng đến embedding space, vì ứng dụng có thể tưởng rằng đã dùng cấu hình mới trong khi provider vẫn chạy cấu hình mặc định.

Một adapter nên xác định rõ quy tắc:

1. Nếu request không truyền model, dùng model mặc định trong cấu hình adapter.
2. Nếu request truyền dimensions, chỉ chấp nhận khi provider hỗ trợ dimensions đó.
3. Nếu request truyền option không được hỗ trợ, từ chối rõ ràng hoặc ghi tài liệu rằng option không áp dụng.
4. Không thay model/dimensions ngầm giữa ingestion và query.

## 4. Hợp đồng đầu ra: EmbeddingResponse, Embedding và metadata

Provider thường trả về một danh sách vector, mỗi vector có index tương ứng với input. Spring AI biểu diễn mỗi kết quả bằng Embedding:

~~~java
Embedding embedding = new Embedding(vector, index);
~~~

Hoặc kèm metadata riêng:

~~~java
Embedding embedding = new Embedding(
    vector,
    index,
    EmbeddingResultMetadata.EMPTY
);
~~~

Một response chứa danh sách Embedding và metadata cấp response:

~~~java
EmbeddingResponse response = new EmbeddingResponse(
    embeddings,
    responseMetadata
);
~~~

EmbeddingResponseMetadata có thể chứa model và Usage. Với provider có báo token usage, adapter nên ánh xạ số token vào Usage để ứng dụng quan sát chi phí. Nếu provider không cung cấp usage, để giá trị đó trống thay vì tự ước lượng và ghi như số liệu chính thức.

| Dữ liệu provider | Spring AI |
|---|---|
| Vector của một input | Embedding.getOutput() |
| Vị trí input trong batch | Embedding.getIndex() |
| Metadata riêng một vector | Embedding.getMetadata() |
| Model thực tế đã xử lý | EmbeddingResponseMetadata.getModel() |
| Token usage | EmbeddingResponseMetadata.getUsage() |

Không trả một response rỗng khi provider thực sự trả thiếu vector. Nếu request có 5 input nhưng response chỉ có 4 vector, adapter phải báo lỗi hợp đồng; nếu tiếp tục, vector có thể bị gắn nhầm với Document và lưu sai nội dung.

## 5. Ví dụ: xây dựng adapter cho một embedding HTTP API

Phần này dùng một API giả định tên Acme để minh họa. Endpoint và JSON là hợp đồng minh họa của provider, không phải API chuẩn của Spring AI hay một nhà cung cấp cụ thể.

Giả sử request của provider:

~~~json
{
  "model": "acme-multilingual-v2",
  "input": [
    "Spring AI cung cấp abstraction cho embedding.",
    "VectorStore lưu vector và metadata."
  ],
  "dimensions": 1024
}
~~~

Provider trả về:

~~~json
{
  "model": "acme-multilingual-v2",
  "data": [
    { "index": 1, "embedding": [0.12, -0.04, 0.33] },
    { "index": 0, "embedding": [0.08, 0.17, -0.21] }
  ],
  "usage": {
    "prompt_tokens": 28,
    "total_tokens": 28
  }
}
~~~

Ví dụ cố tình trả data không theo thứ tự input để làm rõ trách nhiệm sắp xếp theo index. Vector trong JSON chỉ có 3 phần tử để minh họa cấu trúc; implementation thực tế phải dùng đúng dimensions đã cấu hình.

### 5.1. Cấu hình adapter

Định nghĩa cấu hình riêng:

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.embedding.acme")
public record AcmeEmbeddingProperties(
    String baseUrl,
    String apiKey,
    String model,
    int dimensions
) {
    public AcmeEmbeddingProperties {
        if (baseUrl == null || baseUrl.isBlank()) {
            throw new IllegalArgumentException("baseUrl không được rỗng");
        }
        if (apiKey == null || apiKey.isBlank()) {
            throw new IllegalArgumentException("apiKey không được rỗng");
        }
        if (model == null || model.isBlank()) {
            throw new IllegalArgumentException("model không được rỗng");
        }
        if (dimensions <= 0) {
            throw new IllegalArgumentException("dimensions phải lớn hơn 0");
        }
    }
}
~~~

Cấu hình trong application.yml:

~~~yaml
app:
  embedding:
    acme:
      base-url: https://embedding.example.internal
      api-key: ${ACME_EMBEDDING_API_KEY}
      model: acme-multilingual-v2
      dimensions: 1024
~~~

Trong production, lấy API key từ secret manager hoặc biến môi trường được quản lý an toàn. Không commit secret vào repository, không ghi token vào log và không đưa API key vào metadata của Document.

Tạo RestClient và EmbeddingModel bean:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(AcmeEmbeddingProperties.class)
public class AcmeEmbeddingConfiguration {

    @Bean
    RestClient acmeEmbeddingRestClient(
        RestClient.Builder builder,
        AcmeEmbeddingProperties properties
    ) {
        return builder
            .baseUrl(properties.baseUrl())
            .defaultHeader(
                HttpHeaders.AUTHORIZATION,
                "Bearer " + properties.apiKey()
            )
            .build();
    }

    @Bean
    EmbeddingModel acmeEmbeddingModel(
        RestClient acmeEmbeddingRestClient,
        AcmeEmbeddingProperties properties
    ) {
        return new AcmeEmbeddingModel(acmeEmbeddingRestClient, properties);
    }
}
~~~

Nếu ứng dụng có nhiều EmbeddingModel bean, hãy inject bằng Qualifier hoặc chọn Primary có chủ đích. Đừng để một VectorStore vô tình nhận nhầm model do Spring không phân biệt được nhiều bean cùng kiểu.

### 5.2. Triển khai AcmeEmbeddingModel

Adapter sau minh họa các trách nhiệm cốt lõi:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import com.fasterxml.jackson.annotation.JsonProperty;
import org.springframework.ai.chat.metadata.DefaultUsage;
import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.Embedding;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.embedding.EmbeddingOptions;
import org.springframework.ai.embedding.EmbeddingRequest;
import org.springframework.ai.embedding.EmbeddingResponse;
import org.springframework.ai.embedding.EmbeddingResponseMetadata;
import org.springframework.ai.embedding.EmbeddingResultMetadata;
import org.springframework.ai.retry.NonTransientAiException;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.util.StringUtils;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

public final class AcmeEmbeddingModel implements EmbeddingModel {

    private final RestClient restClient;
    private final AcmeEmbeddingProperties properties;

    public AcmeEmbeddingModel(
        RestClient restClient,
        AcmeEmbeddingProperties properties
    ) {
        this.restClient = restClient;
        this.properties = properties;
    }

    @Override
    public EmbeddingResponse call(EmbeddingRequest request) {
        if (request == null || request.getInstructions() == null) {
            throw new NonTransientAiException(
                "EmbeddingRequest hoặc danh sách input không hợp lệ"
            );
        }

        List<String> inputs = request.getInstructions();
        if (inputs.isEmpty()) {
            return new EmbeddingResponse(
                List.of(),
                responseMetadata(properties.model(), null)
            );
        }

        if (inputs.stream().anyMatch(text -> !StringUtils.hasText(text))) {
            throw new NonTransientAiException(
                "Batch embedding chứa input null hoặc rỗng"
            );
        }

        EmbeddingOptions options = request.getOptions();
        String model = options != null && StringUtils.hasText(options.getModel())
            ? options.getModel()
            : properties.model();

        int dimensions = options != null && options.getDimensions() != null
            ? options.getDimensions()
            : properties.dimensions();

        if (dimensions <= 0) {
            throw new NonTransientAiException(
                "Dimensions trong EmbeddingOptions không hợp lệ"
            );
        }

        if (!model.equals(properties.model())
                || dimensions != properties.dimensions()) {
            throw new NonTransientAiException(
                "Request model/dimensions khác embedding profile đã cấu hình"
            );
        }

        ProviderRequest providerRequest = new ProviderRequest(
            model,
            inputs,
            dimensions
        );

        ProviderResponse providerResponse;
        try {
            providerResponse = restClient.post()
                .uri("/v1/embeddings")
                .body(providerRequest)
                .retrieve()
                .body(ProviderResponse.class);
        }
        catch (RestClientResponseException ex) {
            throw mapHttpError(ex);
        }
        catch (ResourceAccessException ex) {
            throw new TransientAiException(
                "Không kết nối được embedding provider",
                ex
            );
        }
        catch (RestClientException ex) {
            throw new NonTransientAiException(
                "Không thể giải mã response từ embedding provider",
                ex
            );
        }

        if (providerResponse == null || providerResponse.data() == null) {
            throw new NonTransientAiException(
                "Embedding provider trả response rỗng hoặc thiếu data"
            );
        }

        if (providerResponse.data().size() != inputs.size()) {
            throw new NonTransientAiException(
                "Số vector trả về không khớp số input"
            );
        }

        List<Embedding> ordered = new ArrayList<>(
            Collections.nCopies(inputs.size(), null)
        );

        for (ProviderEmbedding item : providerResponse.data()) {
            if (item == null || item.index() == null) {
                throw new NonTransientAiException(
                    "Một embedding result thiếu index"
                );
            }

            int index = item.index();
            if (index < 0 || index >= inputs.size() || ordered.get(index) != null) {
                throw new NonTransientAiException(
                    "Embedding result có index ngoài phạm vi hoặc bị trùng"
                );
            }

            float[] vector = item.embedding();
            validateVector(vector, dimensions);

            ordered.set(index, new Embedding(
                vector,
                index,
                EmbeddingResultMetadata.EMPTY
            ));
        }

        if (ordered.stream().anyMatch(item -> item == null)) {
            throw new NonTransientAiException(
                "Provider không trả đủ vector cho tất cả input"
            );
        }

        String actualModel = StringUtils.hasText(providerResponse.model())
            ? providerResponse.model()
            : model;

        return new EmbeddingResponse(
            ordered,
            responseMetadata(actualModel, providerResponse.usage())
        );
    }

    @Override
    public float[] embed(Document document) {
        if (document == null) {
            throw new NonTransientAiException("Document không được null");
        }

        String content = getEmbeddingContent(document);
        if (!StringUtils.hasText(content)) {
            throw new NonTransientAiException(
                "Document không có nội dung để tạo embedding"
            );
        }

        return embed(content);
    }

    @Override
    public int dimensions() {
        return properties.dimensions();
    }

    private static void validateVector(float[] vector, int expectedDimensions) {
        if (vector == null || vector.length != expectedDimensions) {
            throw new NonTransientAiException(
                "Vector có dimensions không khớp cấu hình"
            );
        }

        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new NonTransientAiException(
                    "Vector chứa NaN hoặc giá trị vô hạn"
                );
            }
        }
    }

    private static EmbeddingResponseMetadata responseMetadata(
        String model,
        ProviderUsage providerUsage
    ) {
        EmbeddingResponseMetadata metadata = new EmbeddingResponseMetadata();
        metadata.setModel(model);

        if (providerUsage != null) {
            metadata.setUsage(new DefaultUsage(
                providerUsage.promptTokens(),
                null,
                providerUsage.totalTokens(),
                providerUsage
            ));
        }

        return metadata;
    }

    private static RuntimeException mapHttpError(
        RestClientResponseException exception
    ) {
        int status = exception.getStatusCode().value();
        String message = "Embedding provider trả HTTP " + status;

        if (status == 408 || status == 429 || status >= 500) {
            return new TransientAiException(message, exception);
        }

        return new NonTransientAiException(message, exception);
    }

    private record ProviderRequest(
        String model,
        List<String> input,
        Integer dimensions
    ) {
    }

    private record ProviderResponse(
        String model,
        List<ProviderEmbedding> data,
        ProviderUsage usage
    ) {
    }

    private record ProviderEmbedding(
        float[] embedding,
        Integer index
    ) {
    }

    private record ProviderUsage(
        @JsonProperty("prompt_tokens") Integer promptTokens,
        @JsonProperty("total_tokens") Integer totalTokens
    ) {
    }
}
~~~

Đây là adapter mẫu cho một provider có JSON contract tương ứng. Khi triển khai thật, thay DTO, URI, authentication và quy tắc status code bằng tài liệu chính thức của provider. Không giả định mọi API đều trả field index, usage hoặc dimensions giống ví dụ.

Ví dụ này pin một model và dimensions cho mỗi bean. Nếu EmbeddingOptions truyền model hoặc dimensions khác profile cấu hình, adapter từ chối request. Khi cần model/dimensions khác, hãy tạo bean/profile và vector index riêng; không đổi embedding space theo từng request trên cùng một VectorStore.

Các điểm đáng chú ý:

1. call(...) đọc input qua getInstructions() và options qua getOptions().
2. Request gửi model và dimensions đã được chọn theo request hoặc cấu hình mặc định.
3. Response được ánh xạ theo index, không dựa vào thứ tự phần tử trả về của mạng.
4. Adapter kiểm tra số kết quả, index trùng, dimensions và giá trị float không hợp lệ.
5. Metadata cấp response lưu model thực tế và usage nếu provider có cung cấp.
6. Lỗi mạng, timeout, rate limit và server error được phân loại riêng với lỗi request/cấu hình.
7. dimensions() trả về cấu hình đã biết, không gọi provider chỉ để đo số chiều.

## 6. Ánh xạ Document và MetadataMode

Phương thức embed(Document) không nhất thiết gửi nguyên object Document đến provider. Adapter phải quyết định phần nội dung nào được dùng để tạo vector.

Mặc định getEmbeddingContent(Document) trả về Document.getText(). Một số implementation hỗ trợ MetadataMode ghi đè phương thức này để dùng Document.getFormattedContent(...) và có thể đưa metadata đã chọn vào văn bản gửi cho provider.

Ví dụ:

~~~java
@Override
public String getEmbeddingContent(Document document) {
    return document.getFormattedContent(MetadataMode.EMBED);
}
~~~

Chỉ dùng cách này nếu metadata cần thiết thực sự nên ảnh hưởng đến embedding. Không đưa tenant ID, quyền truy cập, API key hoặc metadata nhạy cảm vào văn bản embedding một cách tùy tiện. Metadata phục vụ filter và authorization nên tiếp tục được lưu thành metadata có cấu trúc trong VectorStore.

Một nguyên tắc hữu ích:

- Text cần biểu diễn ngữ nghĩa: đưa vào nội dung embedding.
- Metadata dùng để lọc hoặc phân quyền: giữ thành field metadata.
- Thông tin không nên gửi tới provider: loại bỏ trước khi gọi model.

Nếu thay đổi cách format metadata hoặc tiền xử lý văn bản, embedding profile đã lưu phải được xem là thay đổi. Không trộn vector tạo từ hai cách format khác nhau trong cùng một index mà không có kế hoạch migration.

## 7. Batch, giới hạn token và bảo toàn thứ tự

Nhiều provider giới hạn số input trong một request, số token trên mỗi input hoặc tổng token trong một batch. Một adapter chỉ hoạt động với một input sẽ không đáp ứng tốt đường đi của VectorStore khi ingest nhiều Document.

Spring AI có BatchingStrategy cho phương thức:

~~~java
List<float[]> vectors = embeddingModel.embed(
    documents,
    options,
    batchingStrategy
);
~~~

BatchingStrategy chia danh sách Document thành các batch phù hợp giới hạn. Hợp đồng yêu cầu vector trả về giữ đúng thứ tự tương ứng với danh sách Document đầu vào. TokenCountBatchingStrategy có thể chia batch theo token count thay vì chỉ đếm số document.

Khi tự triển khai call(...), cần chú ý:

- Provider có thể trả data theo thứ tự khác input; dùng index để tái lập thứ tự.
- Không bỏ một input lỗi rồi trả danh sách ngắn hơn mà không báo.
- Nếu chia batch thủ công, ghép kết quả về đúng vị trí ban đầu.
- Không gửi batch vượt giới hạn token hoặc số lượng input của provider.
- Ghi nhận batch size, token count và thời gian xử lý để điều chỉnh throughput.
- Khi một batch thất bại, xác định rõ retry cả batch hay chỉ input lỗi theo khả năng của provider.

Ví dụ ghép kết quả từ nhiều batch:

~~~java
List<float[]> allVectors = new ArrayList<>();

for (List<String> batch : batches) {
    EmbeddingResponse response = embeddingModel.call(
        new EmbeddingRequest(batch, options)
    );

    allVectors.addAll(
        response.getResults().stream()
            .map(Embedding::getOutput)
            .toList()
    );
}
~~~

Đoạn code chỉ đúng khi mỗi batch trả đủ vector và thứ tự bên trong batch đã được adapter bảo toàn. Nếu provider trả index, hãy sắp xếp trong adapter trước khi trả EmbeddingResponse.

## 8. Ánh xạ lỗi provider thành exception của Spring AI

Không phải lỗi nào cũng nên retry. Một request sai model hoặc sai dimensions sẽ tiếp tục thất bại nếu gửi lại y nguyên. Ngược lại, rate limit hoặc provider tạm thời không khả dụng có thể thành công khi thử lại sau một khoảng chờ.

Spring AI có hai nhóm exception quan trọng:

| Exception | Ý nghĩa | Ví dụ |
|---|---|---|
| TransientAiException | Lỗi tạm thời, có thể thành công nếu retry | HTTP 408, HTTP 429, HTTP 5xx, lỗi kết nối hoặc timeout |
| NonTransientAiException | Lỗi cần sửa request/cấu hình trước khi thử lại | HTTP 400, 401, 403, 404, 422, model không tồn tại, dimensions không hợp lệ |

Mapping cụ thể phải dựa trên hợp đồng provider:

| Provider failure | Phân loại thường dùng | Hành động |
|---|---|---|
| 400 / 422: input sai, vượt token limit | Non-transient | Sửa input hoặc chia batch nhỏ hơn |
| 401 / 403: API key hoặc quyền sai | Non-transient | Sửa secret/quyền |
| 404: model hoặc endpoint không tồn tại | Non-transient | Sửa model ID hoặc URL |
| 408: request timeout | Transient | Retry có backoff và giới hạn |
| 429: rate limit | Transient | Tôn trọng Retry-After nếu provider trả về |
| 500–599 | Thường transient | Retry có backoff; theo dõi provider outage |
| DNS/connect/read timeout | Transient | Kiểm tra mạng và retry |
| Response thiếu vector hoặc sai dimensions | Non-transient | Kiểm tra schema/model/config; không retry mù |

Không biến tất cả 4xx thành lỗi transient. Nếu retry một request 401 hoặc 422 nhiều lần, hệ thống chỉ tăng chi phí và tải mà không sửa được nguyên nhân.

### 8.1. Retry không tự động xuất hiện chỉ vì implement EmbeddingModel

Spring AI có retry support và ResponseErrorHandler cho một số integration. Các provider khác có thể dùng retry riêng của SDK. Một custom EmbeddingModel tự gọi RestClient không tự động được áp dụng toàn bộ spring.ai.retry properties chỉ vì bean implement interface này.

Custom adapter cần chọn một nơi quản lý retry:

- Dùng retry của SDK nếu SDK đã có chính sách rõ ràng.
- Bọc lời gọi provider bằng RetryTemplate hoặc cơ chế retry tương ứng của Spring Framework.
- Retry ở tầng worker/job nếu đã có idempotency và checkpoint.

Không đồng thời bật nhiều tầng retry với số lần lớn mà không tính tổng số request. Ví dụ 3 lần retry ở SDK cộng 5 lần ở worker có thể tạo nhiều lần gọi hơn dự kiến.

### 8.2. Backoff, Retry-After và giới hạn retry

Với 429, provider có thể trả Retry-After. Nên ưu tiên thời gian provider yêu cầu nếu hợp lệ; nếu không có, dùng exponential backoff có jitter. Giới hạn tổng số lần thử và tổng thời gian chờ theo SLA ingestion.

Không retry liên tục với khoảng nghỉ cố định quá ngắn. Khi provider đang quá tải, retry đồng loạt có thể làm tăng tải và kéo dài sự cố.

## 9. Kiểm tra hợp đồng response trước khi trả cho VectorStore

Adapter là biên tích hợp, nên cần xác thực response ngay tại đây thay vì để lỗi trôi xuống vector database.

| Kiểm tra | Lý do |
|---|---|
| Số vector bằng số input | Không được mất kết quả trong batch |
| Index nằm trong [0, inputCount) | Không ánh xạ nhầm vector sang document |
| Index không trùng | Một input không được nhận hai vector trong cùng response |
| Tất cả index đều có mặt | Không trả response thiếu vector |
| Dimensions đúng cấu hình | Vector store yêu cầu một vector width nhất quán |
| Giá trị float hữu hạn | NaN/Infinity làm hỏng similarity calculation hoặc bị database từ chối |
| Model ID đúng profile | Tránh vô tình trộn embedding space |
| Usage được ánh xạ nếu có | Hỗ trợ theo dõi chi phí và quota |

Nếu provider hỗ trợ nhiều dimensions, hãy coi dimensions là một phần của embedding profile. Không cho phép một request thay dimensions tùy ý nếu vector store đang lưu index cố định.

## 10. Đăng ký nhiều EmbeddingModel và chọn model tường minh

Một ứng dụng có thể dùng nhiều model cho những phạm vi khác nhau, ví dụ model đa ngôn ngữ cho knowledge base chung và model chuyên ngành cho tài liệu kỹ thuật. Mỗi bean cần có profile riêng và không được trộn vector giữa các profile.

~~~java
@Bean("acmeVietnameseEmbeddingModel")
EmbeddingModel vietnameseEmbeddingModel(
    @Qualifier("vietnameseRestClient") RestClient client,
    @Qualifier("vietnameseEmbeddingProperties") AcmeEmbeddingProperties properties
) {
    return new AcmeEmbeddingModel(client, properties);
}

@Bean("acmeTechnicalEmbeddingModel")
EmbeddingModel technicalEmbeddingModel(
    @Qualifier("technicalRestClient") RestClient client,
    @Qualifier("technicalEmbeddingProperties") AcmeEmbeddingProperties properties
) {
    return new AcmeEmbeddingModel(client, properties);
}
~~~

Inject bằng qualifier:

~~~java
public KnowledgeIndexService(
    @Qualifier("acmeVietnameseEmbeddingModel")
    EmbeddingModel embeddingModel
) {
    this.embeddingModel = embeddingModel;
}
~~~

Nếu hai model khác nhau về model ID, revision, dimensions, normalization hoặc task type, hãy dùng vector index riêng hoặc lưu profile metadata để quản lý migration. Không thay bean runtime sang model khác rồi tiếp tục ghi vector vào index cũ.

## 11. Observability và thông tin nên ghi nhận

Một adapter production cần cung cấp đủ thông tin để điều tra latency, quota, lỗi và chất lượng vector.

| Nhóm | Dữ liệu nên theo dõi |
|---|---|
| Request | Model ID, số input, token estimate, dimensions, batch ID |
| Response | Model thực tế, số vector, dimensions, usage nếu provider có |
| Latency | Thời gian kết nối, thời gian provider xử lý, tổng request time |
| Error | HTTP status, exception class, provider request ID, retry count |
| Capacity | Batch size, queue depth, concurrency, rate-limit events |
| Correctness | Vector count mismatch, index mismatch, dimension mismatch, non-finite value |
| Cost | Prompt/input tokens, tổng token và chi phí theo bảng giá provider |

Không ghi nội dung document đầy đủ hoặc API key vào log. Dùng request ID và document ID đã được kiểm soát để truy vết. Nếu nội dung có dữ liệu cá nhân hoặc bí mật doanh nghiệp, chỉ ghi metadata vận hành đã được phê duyệt.

Spring AI có observability cho model API. Custom adapter cần kiểm tra cách instrumentation được cấu hình trong ứng dụng; nếu tự gọi HTTP client mà không dùng instrumentation của model, hãy bổ sung observation/metrics phù hợp để không làm mất khả năng quan sát so với provider starter chính thức.

## 12. Kiểm thử adapter theo hợp đồng

Không chỉ test rằng phương thức embed trả về một float array. Cần kiểm tra request mapping, response mapping và error mapping bằng test có response giả lập.

| Test case | Kết quả mong đợi |
|---|---|
| Một input, một vector | Response có một Embedding với index 0 |
| Nhiều input, response đúng thứ tự | Mỗi vector khớp input tương ứng |
| Nhiều input, response đảo thứ tự nhưng có index | Adapter sắp xếp đúng thứ tự input |
| Response thiếu một vector | Ném NonTransientAiException |
| Response có index trùng hoặc ngoài phạm vi | Ném NonTransientAiException |
| Vector sai dimensions | Ném NonTransientAiException |
| Vector có NaN hoặc Infinity | Ném NonTransientAiException |
| Provider trả 400 hoặc 401 | Không retry tự động như lỗi tạm thời |
| Provider trả 429 hoặc 503 | Ánh xạ TransientAiException để retry theo policy |
| Mạng timeout hoặc connection reset | Ánh xạ lỗi transient |
| Provider trả model ID thực tế | EmbeddingResponseMetadata giữ model ID |
| Provider có usage | Usage được ánh xạ đúng số token |
| Request truyền model/dimensions override | Adapter gửi đúng option hoặc từ chối nếu không hỗ trợ |
| Document rỗng hoặc null | Lỗi đầu vào rõ ràng, không gửi request vô nghĩa |

Nên dùng MockRestServiceServer, WireMock hoặc HTTP test server để kiểm tra request JSON và response JSON. Với provider SDK, có thể dùng mock transport hoặc mock client ở biên adapter. Ngoài unit test, cần một integration test có kiểm soát với provider thật để xác minh authentication, endpoint, dimensions, model ID và giới hạn batch.

### Ví dụ kiểm tra thứ tự vector

~~~java
List<String> inputs = List.of("text A", "text B");

EmbeddingResponse response = embeddingModel.call(
    new EmbeddingRequest(inputs, null)
);

assertThat(response.getResults()).hasSize(2);
assertThat(response.getResults().get(0).getIndex()).isEqualTo(0);
assertThat(response.getResults().get(1).getIndex()).isEqualTo(1);
~~~

Test này xác nhận adapter trả kết quả theo thứ tự input sau khi xử lý index của provider. Có thể kiểm tra thêm giá trị vector giả lập để bảo đảm index 0 thực sự mang vector của text A, không chỉ có số lượng đúng.

## 13. Những lỗi thường gặp khi tự triển khai EmbeddingModel

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ implement embed(String) mà bỏ call(...) | Không đáp ứng hợp đồng Model và batch path | Triển khai call(EmbeddingRequest) làm điểm chính |
| Dùng thứ tự response mà không đọc index | Vector có thể gắn nhầm Document | Sắp xếp theo index và kiểm tra duplicate/missing |
| Trả danh sách vector thiếu phần tử | Document bị ghép sai hoặc ingestion lỗi muộn | Kiểm tra số kết quả bằng số input |
| Không kiểm tra dimensions | Vector store từ chối ghi hoặc search sai | Kiểm tra từng vector trước khi trả response |
| dimensions() gọi provider ở mỗi lần khởi tạo | Tăng latency và chi phí không cần thiết | Override dimensions nếu kích thước đã biết |
| Nuốt lỗi provider rồi trả vector zero | Tạo dữ liệu có vẻ hợp lệ nhưng sai ngữ nghĩa | Ném exception đúng loại, không giả lập vector thành công |
| Retry mọi HTTP 4xx | Tăng tải mà không khắc phục lỗi request/auth | Phân loại transient và non-transient |
| Không xử lý 429 | Ingestion bị lỗi hàng loạt khi chạm rate limit | Backoff, jitter, concurrency limit và Retry-After |
| Bỏ qua EmbeddingOptions | Gửi sai model hoặc dimensions | Ánh xạ options rõ ràng, từ chối option không hỗ trợ |
| Không giữ response usage | Không theo dõi được chi phí provider | Map Usage khi provider cung cấp |
| Dùng cùng index cho nhiều model profile | Trộn embedding space | Tách index hoặc generation theo profile |
| Ghi API key và request text vào log | Rò rỉ secret hoặc dữ liệu nhạy cảm | Redact header, body và chỉ log metadata an toàn |

## 14. Checklist trước khi đưa custom EmbeddingModel vào production

- [ ] Đã xác định rõ provider request schema, endpoint, authentication và model ID.
- [ ] Đã triển khai call(EmbeddingRequest) và ánh xạ EmbeddingResponse.
- [ ] Đã xử lý EmbeddingOptions.model và dimensions.
- [ ] Đã giữ đúng thứ tự vector theo index của provider.
- [ ] Đã kiểm tra input count, duplicate/missing index và response null.
- [ ] Đã xác thực dimensions và giá trị float trước khi trả kết quả.
- [ ] Đã override dimensions() khi số chiều được biết trước.
- [ ] Đã quyết định cách lấy text từ Document và MetadataMode.
- [ ] Đã hỗ trợ batch theo giới hạn token/input của provider.
- [ ] Đã ánh xạ model và usage metadata nếu có.
- [ ] Đã phân loại TransientAiException và NonTransientAiException.
- [ ] Đã cấu hình retry, backoff, jitter và timeout ở đúng một tầng có kiểm soát.
- [ ] Đã giới hạn concurrency để tuân thủ quota provider.
- [ ] Đã dùng secret manager và redaction log.
- [ ] Đã kiểm thử request/response, thứ tự, dimensions, lỗi và retry.
- [ ] Đã kiểm tra tích hợp với VectorStore và xác minh embedding profile.

Tự triển khai EmbeddingModel là cách mở rộng Spring AI khi cần kết nối provider hoặc runtime riêng mà vẫn giữ API chung cho ingestion và retrieval. Hãy coi call(EmbeddingRequest) là ranh giới hợp đồng: ánh xạ đầy đủ input/options, trả EmbeddingResponse có thứ tự và metadata rõ ràng, kiểm tra vector trước khi trả về, rồi phân loại lỗi để retry chỉ khi có khả năng thành công. Một adapter tốt giúp VectorStore và các service phía trên không phải biết chi tiết HTTP/SDK của từng provider.

## 15. Tài liệu tham khảo

- [Spring AI 2.1.0 — Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html): EmbeddingModel, EmbeddingRequest, EmbeddingResponse, EmbeddingOptions, batching và dimensions.
- [Spring AI 2.1.x — EmbeddingModel Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/EmbeddingModel.html): hợp đồng call, embed, embedForResponse, getEmbeddingContent và dimensions.
- [Spring AI 2.1.x — EmbeddingRequest Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/EmbeddingRequest.html): input instructions và options.
- [Spring AI 2.1.x — EmbeddingResponse Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/EmbeddingResponse.html): danh sách kết quả và response metadata.
- [Spring AI 2.1.x — EmbeddingResponseMetadata Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/EmbeddingResponseMetadata.html): model và usage metadata.
- [Spring AI 2.1.x — AbstractEmbeddingModel Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/AbstractEmbeddingModel.html): cache dimensions và base implementation.
- [Spring AI 2.1.x — Retry](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/resilience/retry.html): TransientAiException, NonTransientAiException, retry và backoff.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient và cách gọi HTTP đồng bộ.
