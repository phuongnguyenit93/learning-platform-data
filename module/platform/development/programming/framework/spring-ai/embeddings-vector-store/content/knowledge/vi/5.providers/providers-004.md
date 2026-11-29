# Dùng mô hình Transformers qua ONNX và chuẩn bị tài nguyên suy luận

Spring AI có thể tạo embedding ngay trong ứng dụng Java bằng `TransformersEmbeddingModel`. Implementation này chạy một mô hình sentence transformer đã được xuất sang định dạng ONNX thông qua ONNX Runtime và các thư viện của Deep Java Library (DJL). Nhờ đó, ứng dụng có thể tạo vector cục bộ mà không cần gửi từng đoạn văn bản đến một dịch vụ embedding từ xa.

Để triển khai, bạn cần chuẩn bị hai tài nguyên tương thích với nhau: mô hình `model.onnx` và tokenizer `tokenizer.json`. Công cụ Python như `optimum-cli` được dùng ở bước xuất mô hình; khi ứng dụng chạy, Spring AI sử dụng các artifact đã xuất trong môi trường Java. Sau khi chuẩn bị model, cần cấu hình nguồn tài nguyên, cache, tokenizer, thiết bị CPU/GPU và dung lượng phù hợp cho quá trình suy luận.

Trong module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, lựa chọn Transformers qua ONNX phù hợp khi muốn kiểm soát nơi chạy embedding, giảm phụ thuộc vào API bên ngoài hoặc triển khai trong môi trường có yêu cầu dữ liệu ở lại hạ tầng của tổ chức. Chất lượng truy xuất vẫn phụ thuộc vào model, cách chunking, dữ liệu và metric; chạy cục bộ không tự động làm embedding tốt hơn.

## 1. Kiến trúc suy luận ONNX trong Spring AI

ONNX (*Open Neural Network Exchange*) là định dạng biểu diễn mô hình học máy để các runtime tương thích có thể thực thi mô hình. ONNX không phải là một model embedding cụ thể và cũng không tự quyết định cách ứng dụng chia văn bản hay lưu vector.

Với Transformers embedding, luồng xử lý có thể mô tả như sau:

```mermaid
flowchart TD
    A["Văn bản đầu vào"] --> B["Tokenizer: tokenizer.json"]
    B --> C["Token IDs, attention mask"]
    C --> D["ONNX Runtime thực thi model.onnx"]
    D --> E["Tensor đầu ra của model"]
    E --> F["TransformersEmbeddingModel xử lý kết quả"]
    F --> G["Vector embedding"]
    G --> H["VectorStore hoặc ứng dụng"]
```

Spring AI cung cấp `TransformersEmbeddingModel`, một implementation của `EmbeddingModel`. Theo tài liệu Spring AI, implementation này sử dụng các mô hình sentence transformer được xuất sang ONNX; DJL và Microsoft ONNX Java Runtime tham gia tải tokenizer, thực thi mô hình và tính embedding.

Các thành phần chính:

| Thành phần | Vai trò | Tài nguyên cần chuẩn bị |
|---|---|---|
| Sentence Transformer | Mô hình đã được huấn luyện để tạo biểu diễn câu hoặc đoạn văn. | Model gốc và thông tin model card, revision, license. |
| Tokenizer | Chuyển văn bản thành token IDs và các tensor đầu vào cần thiết. | `tokenizer.json` cùng cấu hình tokenization phù hợp. |
| ONNX model | Biểu diễn đồ thị tính toán để runtime thực thi. | `model.onnx`, đôi khi kèm external data. |
| ONNX Runtime | Thực thi đồ thị ONNX trên CPU hoặc execution provider phù hợp. | Runtime native tương thích với hệ điều hành, kiến trúc và thiết bị. |
| TransformersEmbeddingModel | Kết nối tài nguyên ONNX với Spring AI `EmbeddingModel`. | Starter hoặc thư viện Transformers của Spring AI và cấu hình. |
| Resource cache | Lưu tài nguyên tải từ URI từ xa trên máy chạy ứng dụng. | Thư mục cache có đủ dung lượng và quyền đọc/ghi. |

Quá trình này khác với gọi API embedding từ xa: sau khi model và tokenizer đã sẵn sàng trên máy, văn bản được xử lý trong tiến trình ứng dụng và không cần gửi đến endpoint embedding bên ngoài. Nếu model được tải từ Hugging Face hoặc một máy chủ artifact lúc khởi động, quá trình tải tài nguyên ban đầu vẫn cần mạng; có thể đóng gói artifact nội bộ hoặc dùng URI `file:`/`classpath:` để kiểm soát việc phân phối.

## 2. Chọn mô hình Transformers phù hợp

Không phải mọi mô hình Transformer đều phù hợp để tạo sentence embedding. Hãy chọn mô hình được thiết kế hoặc đánh giá cho embedding văn bản, chẳng hạn các mô hình trong họ Sentence Transformers. Một mô hình ngôn ngữ chỉ sinh hidden states không mặc nhiên tạo ra vector câu có chất lượng truy xuất tốt.

Trước khi xuất model, cần xác minh:

- **Nhiệm vụ:** model có được huấn luyện cho semantic similarity, retrieval hoặc sentence embedding không?
- **Ngôn ngữ:** model có hỗ trợ ngôn ngữ của tài liệu và câu hỏi, bao gồm tiếng Việt và thuật ngữ chuyên ngành nếu cần không?
- **Số chiều:** vector đầu ra có số chiều phù hợp với dung lượng lưu trữ và schema vector của hệ thống không?
- **Giới hạn đầu vào:** model hỗ trợ tối đa bao nhiêu token; văn bản dài sẽ bị truncate hay cần chunk trước?
- **Tokenizer:** tokenizer có đúng revision với model và có cung cấp cấu hình đặc biệt mà model yêu cầu không?
- **Định dạng đầu ra:** tên output tensor và hình dạng tensor có tương thích với cấu hình `TransformersEmbeddingModel` không?
- **License và nguồn gốc:** model có giấy phép phù hợp với mục đích triển khai, và có thể xác minh artifact đã tải không?

Một số mô hình như E5 yêu cầu tiền tố theo nhiệm vụ, ví dụ `query:` cho truy vấn và `passage:` cho nội dung được lập chỉ mục. Những quy ước như vậy là đặc tính của model. Ứng dụng cần áp dụng đúng hướng dẫn từ model card ở cả hai luồng; không giả định `TransformersEmbeddingModel` tự động thêm tiền tố.

Khi thay model, revision hoặc cách tiền xử lý, vector mới có thể thuộc một không gian embedding khác. Không trộn vector từ model cũ và mới trong cùng một index rồi kỳ vọng khoảng cách còn mang cùng ý nghĩa. Hãy có kế hoạch tạo lại embedding và cập nhật index khi thay đổi cấu hình này.

## 3. Xuất model và tokenizer sang ONNX

Tài liệu Spring AI hướng dẫn dùng `optimum-cli` để xuất một model Hugging Face. Ví dụ sau dùng `sentence-transformers/all-MiniLM-L6-v2` để minh họa; hãy chọn model dựa trên dữ liệu và yêu cầu của hệ thống.

### 3.1. Chuẩn bị môi trường xuất model

Quá trình export sử dụng Python như một công cụ chuẩn bị artifact. Tạo môi trường riêng để các gói export không ảnh hưởng đến môi trường chạy Java.

Ví dụ trên Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install optimum onnx onnxruntime sentence-transformers
```

Trên Linux hoặc macOS, có thể tạo và kích hoạt môi trường bằng:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install optimum onnx onnxruntime sentence-transformers
```

Nếu PowerShell chặn kích hoạt script, hãy làm theo chính sách thực thi Python/PowerShell của môi trường phát triển; không cần thay đổi chính sách bảo mật toàn máy chỉ để chạy ví dụ.

### 3.2. Xuất model

Chạy lệnh:

```bash
optimum-cli export onnx \
  --model sentence-transformers/all-MiniLM-L6-v2 \
  onnx-output
```

Trên PowerShell, có thể viết lệnh trên một dòng:

```powershell
optimum-cli export onnx --model sentence-transformers/all-MiniLM-L6-v2 onnx-output
```

Thư mục đầu ra của ví dụ chứa các tài nguyên chính như:

```text
onnx-output/
├── model.onnx
└── tokenizer.json
```

Một số model hoặc cách export có thể sinh thêm tệp cấu hình, vocabulary hoặc external data. Giữ đầy đủ các tệp mà model yêu cầu; không chỉ copy `model.onnx` nếu graph còn tham chiếu tài nguyên bên ngoài.

### 3.3. Kiểm tra artifact trước khi đưa vào ứng dụng

Trước khi cấu hình Spring Boot, hãy xác nhận:

1. Lệnh export hoàn tất và không báo lỗi.
2. `model.onnx` tồn tại, có kích thước hợp lý và có thể được mở bằng công cụ kiểm tra ONNX.
3. `tokenizer.json` được lấy từ cùng model và revision với model ONNX.
4. Tên output node của model khớp với cấu hình Spring AI.
5. Model tạo được vector với số chiều mong đợi trên một vài câu thử nghiệm.
6. Các câu cùng ý nghĩa có xu hướng gần nhau hơn các câu không liên quan trên tập kiểm tra nhỏ phù hợp với ngôn ngữ và miền dữ liệu.

Việc export thành công chỉ xác nhận tạo được artifact ONNX. Nó chưa chứng minh embedding có chất lượng tốt cho tập tài liệu của ứng dụng. Cần đánh giá riêng retrieval trên bộ truy vấn có nhãn.

## 4. Thêm dependency Transformers vào Spring Boot

Với Spring Boot, cách thuận tiện là dùng starter:

**Maven**

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-transformers</artifactId>
</dependency>
```

**Gradle**

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-transformers'
}
```

Sử dụng Spring AI BOM để quản lý phiên bản các artifact đồng nhất với phiên bản Spring AI mà ứng dụng chọn. Không nên tự đặt một phiên bản khác nhau cho starter và thư viện Spring AI nền tảng.

Trong cấu hình hiện hành, model embedding được chọn bằng thuộc tính cấp cao `spring.ai.model.embedding`. Đặt giá trị `transformers` để bật auto-configuration này:

```properties
spring.ai.model.embedding=transformers
```

Tài liệu Spring AI hiện hành ghi nhận `spring.ai.embedding.transformer.enabled` đã bị loại bỏ; không dùng thuộc tính cũ này để bật/tắt implementation. Tên starter và thuộc tính có thể thay đổi giữa các dòng Spring AI, vì vậy hãy đối chiếu tài liệu đúng BOM đang dùng trước khi nâng cấp.

## 5. Cấu hình model và tokenizer

Spring AI hỗ trợ cấu hình URI của ONNX model và tokenizer bằng các thuộc tính `spring.ai.embedding.transformer.*`. Có thể tham chiếu tài nguyên từ `classpath:`, `file:` hoặc `https:`.

Ví dụ đóng gói hai tệp trong resources của ứng dụng:

```text
src/main/resources/
└── models/
    └── all-MiniLM-L6-v2/
        ├── model.onnx
        └── tokenizer.json
```

Cấu hình `application.properties`:

```properties
spring.ai.model.embedding=transformers

spring.ai.embedding.transformer.onnx.model-uri=classpath:/models/all-MiniLM-L6-v2/model.onnx
spring.ai.embedding.transformer.tokenizer.uri=classpath:/models/all-MiniLM-L6-v2/tokenizer.json

spring.ai.embedding.transformer.cache.enabled=true
spring.ai.embedding.transformer.cache.directory=${SPRING_AI_MODEL_CACHE:${java.io.tmpdir}/spring-ai-onnx-model}
spring.ai.embedding.transformer.metadata-mode=NONE
```

Khi model và tokenizer được đóng gói trong ứng dụng, URI `classpath:` giúp phát hành chúng cùng artifact ứng dụng. Nếu dùng URL HTTPS, resource cache có thể tải và lưu bản sao cục bộ để các lần gọi sau không phải tải lại liên tục. Đặt thư mục cache ổn định và có quyền ghi phù hợp, đặc biệt trong container hoặc môi trường có nhiều replica.

Nếu muốn tải model trực tiếp từ Hugging Face, tài liệu Spring AI minh họa cấu hình model E5 như sau:

```properties
spring.ai.embedding.transformer.onnx.model-uri=https://huggingface.co/intfloat/e5-small-v2/resolve/main/model.onnx
spring.ai.embedding.transformer.tokenizer.uri=https://huggingface.co/intfloat/e5-small-v2/raw/main/tokenizer.json
```

Đối với môi trường production, nên quản lý revision và checksum của artifact thay vì phụ thuộc một nhánh có thể thay đổi như `main`. Có thể tải model trong pipeline build/deploy, xác minh nguồn gốc rồi phân phối qua kho artifact nội bộ.

### 5.1. Các thuộc tính cấu hình đáng chú ý

| Thuộc tính | Ý nghĩa | Lưu ý |
|---|---|---|
| `spring.ai.model.embedding` | Chọn embedding model auto-configuration; dùng `transformers` cho implementation này. | Đây là thuộc tính chọn model cấp cao trong cấu hình hiện hành. |
| `spring.ai.embedding.transformer.onnx.model-uri` | URI của tệp ONNX model. | Phải trỏ đến model đã export và tương thích tokenizer. |
| `spring.ai.embedding.transformer.tokenizer.uri` | URI của `tokenizer.json`. | Dùng tokenizer cùng model và revision. |
| `spring.ai.embedding.transformer.onnx.model-output-name` | Tên output node dùng để tính embedding. | Mặc định là `last_hidden_state`; thay nếu model có output name khác. |
| `spring.ai.embedding.transformer.tokenizer.options` | Tùy chọn tokenizer như padding, truncation, max length, stride. | Chọn theo model và cách xử lý chunk. |
| `spring.ai.embedding.transformer.cache.enabled` | Bật/tắt cache resource từ xa. | Mặc định được bật trong cấu hình hiện hành. |
| `spring.ai.embedding.transformer.cache.directory` | Thư mục lưu tài nguyên được cache. | Mặc định nằm dưới `${java.io.tmpdir}/spring-ai-onnx-model`. |
| `spring.ai.embedding.transformer.onnx.gpu-device-id` | ID thiết bị GPU dùng để thực thi ONNX. | Chỉ áp dụng khi giá trị không âm và runtime GPU đã được cài đặt tương thích. |
| `spring.ai.embedding.transformer.metadata-mode` | Quy định nội dung/metadata của Document được đưa vào embedding. | Mặc định `NONE`; xác nhận cách implementation xử lý metadata. |

## 6. Chuẩn bị tài nguyên suy luận

Chạy model cục bộ giúp kiểm soát dữ liệu và hạ tầng, nhưng ứng dụng phải tự cung cấp tài nguyên để tải model, tạo tensor và thực thi suy luận. Cần tính đến cả dung lượng lưu trữ, bộ nhớ, CPU/GPU, số luồng và concurrency.

### 6.1. Dung lượng đĩa và cache

Các tệp ONNX có thể lớn hơn nhiều so với JAR của ứng dụng. Hãy tính dung lượng cho:

- `model.onnx` và các tệp external data đi kèm nếu có.
- `tokenizer.json` cùng các tệp cấu hình cần thiết.
- Bản cache tải từ URI từ xa.
- Các phiên bản model đang triển khai song song trong quá trình nâng cấp hoặc rollback.
- Dung lượng log, file tạm và các thành phần khác của ứng dụng.

Không nên để cache quan trọng trong thư mục tạm bị xóa theo vòng đời container nếu ứng dụng phải tải lại model ở mỗi lần khởi động. Chọn một đường dẫn cố định, bảo đảm tiến trình Java có quyền đọc/ghi và theo dõi dung lượng còn trống.

Khi thay model hoặc tokenizer, hãy cập nhật chúng như một bộ artifact có phiên bản. Cache cũ có thể khiến ứng dụng tiếp tục sử dụng tài nguyên không như mong muốn nếu đường dẫn hoặc chính sách cache không được quản lý rõ ràng. Có thể dùng thư mục cache theo phiên bản model và xác minh dimension sau khi khởi động.

### 6.2. CPU và bộ nhớ

CPU là lựa chọn mặc định phù hợp để bắt đầu thử nghiệm. Tốc độ phụ thuộc vào kiến trúc CPU, số lõi, vector dimension, độ dài chuỗi, batch size và số request đồng thời. Không có một cấu hình RAM hoặc số lõi cố định phù hợp cho mọi model.

Khi lập ngân sách tài nguyên, cần đo:

- Bộ nhớ cần để tải model và tạo ONNX session.
- Bộ nhớ cho tokenizer, token IDs, attention masks và tensor trung gian.
- Bộ nhớ tăng theo batch size và độ dài chuỗi.
- Mức sử dụng CPU và độ trễ khi có nhiều request đồng thời.
- Bộ nhớ native của ONNX Runtime ngoài heap Java.

Không chỉ nhìn `-Xmx` của JVM để kết luận tiến trình còn đủ bộ nhớ. Hãy theo dõi cả heap, native memory và RSS của tiến trình trong lúc khởi động, warm-up và tải đỉnh.

### 6.3. GPU và ONNX Runtime GPU

Spring AI hỗ trợ chỉ định GPU device ID qua thuộc tính:

```properties
spring.ai.embedding.transformer.onnx.gpu-device-id=0
```

Để sử dụng GPU, cần thêm dependency ONNX Runtime GPU tương thích với phiên bản CUDA và driver của môi trường:

```xml
<dependency>
    <groupId>com.microsoft.onnxruntime</groupId>
    <artifactId>onnxruntime_gpu</artifactId>
</dependency>
```

Quản lý phiên bản runtime GPU theo hướng dẫn ONNX Runtime và CUDA đang cài. Chỉ đặt `gpu-device-id` không tự cài driver, CUDA hoặc native provider còn thiếu. Nếu môi trường không đáp ứng, có thể bỏ thuộc tính hoặc dùng giá trị mặc định `-1` để thực thi theo cấu hình CPU.

GPU hữu ích khi model và tải suy luận đủ lớn để bù chi phí chuyển dữ liệu và khởi tạo execution provider. Với model nhỏ hoặc batch thấp, CPU có thể đáp ứng tốt hơn về độ đơn giản và tổng chi phí. Hãy đo throughput và p95 trên cùng tập dữ liệu thay vì mặc định GPU luôn nhanh hơn.

### 6.4. Batch size, concurrency và độ dài đầu vào

Batch lớn có thể cải thiện hiệu suất xử lý nhiều đoạn, nhưng cũng làm tăng lượng tensor và bộ nhớ cần thiết. Với batch có các chuỗi dài ngắn khác nhau, tokenizer có thể cần padding để tạo tensor cùng kích thước.

Hãy kiểm soát:

- Số văn bản trong mỗi batch.
- Số token tối đa sau tokenization.
- Số batch chạy đồng thời.
- Giới hạn concurrency của endpoint hoặc worker ingestion.
- Timeout, hàng đợi và cơ chế backpressure khi tải tăng.

Tăng batch size hoặc concurrency từng bước, ghi nhận throughput, latency p50/p95 và RSS. Khi vượt ngưỡng tài nguyên, giảm concurrency hoặc chia batch nhỏ hơn; tránh để nhiều request lớn đồng thời làm tiến trình bị OOM.

## 7. Tokenization, padding và truncation

Tokenizer phải tương thích với model. Nó chuyển văn bản thành các tensor như token IDs và attention mask theo định dạng mà graph ONNX yêu cầu. Cấu hình sai có thể gây lỗi hình dạng tensor hoặc làm giảm chất lượng embedding.

Các tùy chọn thường gặp gồm:

| Tùy chọn | Vai trò | Tác động |
|---|---|---|
| `addSpecialTokens` | Thêm các token đặc biệt theo quy tắc model. | Có thể cần thiết để model diễn giải đầu vào đúng. |
| `modelMaxLength` | Khai báo giới hạn độ dài theo model. | Giúp kiểm soát giới hạn token. |
| `truncation` | Cắt phần token vượt giới hạn. | Tránh đầu vào quá dài nhưng có thể làm mất nội dung quan trọng. |
| `padding` | Đệm các chuỗi ngắn để các tensor trong batch có cùng chiều dài. | Cần thiết với một số batch có độ dài không đồng nhất. |
| `maxLength` | Đặt độ dài tối đa cho đầu vào sau tokenization. | Phải phù hợp giới hạn của model và chiến lược chunking. |
| `stride` | Phần token chồng lấp khi áp dụng chiến lược chia/cắt cửa sổ. | Có thể giữ ngữ cảnh nhưng tăng lượng token xử lý. |

Ví dụ bật padding:

```properties
spring.ai.embedding.transformer.tokenizer.options.padding=true
```

Nếu nhận lỗi `Supplied array is ragged`, hãy kiểm tra cấu hình padding cho batch có chuỗi độ dài khác nhau. Truncation không nên được bật một cách máy móc: nếu văn bản dài bị cắt mất phần chứa câu trả lời, vector tạo ra có thể không đại diện cho toàn bộ nội dung. Hãy chunk tài liệu theo cấu trúc trước, sau đó đặt giới hạn token cho từng chunk.

## 8. Output node và tính tương thích của model ONNX

Spring AI hiện đặt mặc định tên output node là `last_hidden_state`. Một số model xuất ONNX có thể dùng tên khác, ví dụ `token_embeddings`. Nếu model không có output node mà Spring AI đang tìm, ứng dụng có thể báo lỗi khi khởi tạo model.

Có thể cấu hình tên output theo model:

```properties
spring.ai.embedding.transformer.onnx.model-output-name=token_embeddings
```

Không chọn tên output chỉ dựa trên việc nó có trong danh sách. Cần kiểm tra tài liệu model, cấu trúc ONNX và cách `TransformersEmbeddingModel` sử dụng tensor đầu ra. Nếu chọn nhầm tensor, ứng dụng có thể khởi động nhưng vector không có hình dạng hoặc ngữ nghĩa mong đợi.

Một số model lớn hơn 2 GB được xuất thành hai phần, ví dụ `model.onnx` và `model.onnx_data` (external data). Tệp external data phải được đặt đúng vị trí mà ONNX Runtime có thể tìm thấy cùng model. Tài liệu Spring AI hiện ghi nhận trường hợp này có giới hạn khi tải resource; với cấu hình được nêu trong tài liệu, cần đặt tệp `model.onnx_data` trong thư mục ứng dụng Spring Boot đang chạy. Hãy kiểm tra hướng dẫn đúng phiên bản Spring AI và ONNX Runtime trước khi triển khai model lớn dạng này.

## 9. Sử dụng EmbeddingModel trong ứng dụng

Khi auto-configuration đã tạo bean, service chỉ cần inject `EmbeddingModel` và gọi API chuẩn. Ví dụ:

```java
import java.util.List;

import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Service;

@Service
public class LocalEmbeddingService {

    private final EmbeddingModel embeddingModel;

    public LocalEmbeddingService(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public float[] embed(String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Text must not be blank");
        }
        return embeddingModel.embed(text);
    }

    public List<float[]> embedBatch(List<String> texts) {
        return embeddingModel.embed(texts);
    }
}
```

Phần nghiệp vụ không cần biết ONNX Runtime đang thực thi ở CPU hay GPU. Tuy nhiên, các thuộc tính triển khai như cache, model URI, tokenizer, output name và device ID vẫn cần được quản lý ở cấu hình môi trường.

Nếu dùng `VectorStore`, bạn thường có thể để vector store gọi `EmbeddingModel` đã được cấu hình khi nạp `Document` hoặc tìm kiếm. Tránh tự embed trước rồi gọi `VectorStore.add` nếu vector store cũng đang thực hiện bước đó, vì có thể tạo hai lần suy luận cho cùng dữ liệu.

## 10. Kiểm thử trước khi đưa vào vận hành

Một model ONNX khởi tạo được chưa đủ để kết luận ứng dụng sẵn sàng. Hãy kiểm tra theo các lớp sau:

| Lớp kiểm tra | Nội dung | Kết quả mong đợi |
|---|---|---|
| Tài nguyên | Model và tokenizer có tồn tại, tải được và đúng phiên bản. | Không lỗi URI, cache hoặc thiếu tệp. |
| Khởi tạo runtime | ONNX session được tạo trên thiết bị dự kiến. | Ứng dụng khởi động và runtime không báo thiếu native provider. |
| Đầu vào | Văn bản rỗng, văn bản thường, tiếng Việt, chuỗi dài và batch nhiều độ dài. | Tokenizer xử lý theo giới hạn đã cấu hình. |
| Đầu ra | Số chiều, số vector và giá trị số. | Dimension nhất quán, không có NaN hoặc Infinity. |
| Chất lượng | Các truy vấn có nhãn và đoạn liên quan đã biết. | Recall/precision đạt mục tiêu của ứng dụng. |
| Hiệu năng | Warm-up, tải đơn, batch và tải đồng thời. | Latency, throughput và RSS nằm trong ngân sách. |
| Khởi động lại | Dừng và khởi động ứng dụng với cache đã có. | Model được nạp lại đúng và không tải lại không cần thiết. |

Nên có bước warm-up với một vài văn bản đại diện trước khi nhận traffic thật. Lần suy luận đầu tiên có thể chậm hơn do tải tài nguyên, khởi tạo ONNX session và chuẩn bị runtime. Đo hiệu năng sau warm-up riêng với thời gian khởi động nguội.

## 11. Các lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `Supplied array is ragged` | Batch có tensor đầu vào khác chiều dài nhưng tokenizer chưa padding. | Bật `spring.ai.embedding.transformer.tokenizer.options.padding=true`; kiểm tra cấu hình tokenizer. |
| Không tìm thấy output `last_hidden_state` | Model ONNX dùng tên output khác. | Kiểm tra output node và đặt `spring.ai.embedding.transformer.onnx.model-output-name` đúng tên tương ứng. |
| `Failed to find CUDA shared provider` | Cấu hình GPU nhưng thiếu `onnxruntime_gpu` hoặc runtime không khớp CUDA. | Kiểm tra dependency, phiên bản CUDA, driver và device ID; thử CPU để cô lập vấn đề. |
| Không tải được model hoặc tokenizer | URI sai, mạng/TLS/proxy chặn, cache không ghi được hoặc artifact không tồn tại. | Kiểm tra URI từ môi trường chạy, quyền thư mục cache và khả năng truy cập nguồn artifact. |
| Lỗi `model.onnx_data` | Model lớn hơn 2 GB dùng external data nhưng runtime không tìm thấy tệp đi kèm. | Kiểm tra vị trí external data và hướng dẫn tương thích của Spring AI/ONNX Runtime. |
| Vector dimension không đúng schema | Model hoặc revision đã thay đổi, schema vector cũ chưa được cập nhật. | Kiểm tra dimension lúc khởi động và kế hoạch re-embed/migration. |
| Kết quả retrieval kém | Model không phù hợp ngôn ngữ/nhiệm vụ, tiền tố sai, chunking hoặc tokenizer options không phù hợp. | Kiểm tra model card, tiền xử lý và benchmark trên bộ truy vấn có nhãn. |
| Lần gọi đầu tiên quá chậm | Tải model, tạo session và warm-up diễn ra lần đầu. | Đưa warm-up vào giai đoạn khởi động và dùng cache bền vững. |
| Ứng dụng thiếu bộ nhớ khi tải cao | Batch, độ dài chuỗi hoặc concurrency quá lớn; native runtime dùng thêm bộ nhớ. | Giảm batch/concurrency, đo RSS và phân bổ tài nguyên theo workload. |

## 12. Checklist triển khai

- [ ] Chọn model sentence embedding phù hợp với ngôn ngữ và loại truy vấn.
- [ ] Xác nhận model card, license, revision và checksum của artifact.
- [ ] Xuất model thành ONNX và giữ `tokenizer.json` tương ứng.
- [ ] Kiểm tra tên output node và số chiều vector.
- [ ] Thêm `spring-ai-starter-model-transformers` và quản lý phiên bản bằng Spring AI BOM.
- [ ] Cấu hình `spring.ai.model.embedding=transformers`.
- [ ] Đặt URI model, tokenizer và thư mục cache phù hợp môi trường.
- [ ] Chọn CPU hoặc cài runtime GPU tương thích CUDA trước khi cấu hình device ID.
- [ ] Cấu hình padding, truncation và max length theo model và chiến lược chunking.
- [ ] Kiểm tra bộ nhớ native, RSS, dung lượng đĩa, batch size và concurrency.
- [ ] Warm-up và đo latency sau khi model đã được nạp.
- [ ] Đánh giá retrieval bằng bộ truy vấn có nhãn trước khi phát hành.
- [ ] Có quy trình thay model, re-embed dữ liệu và cập nhật schema vector.

## Tài liệu tham khảo

- [Spring AI Reference: Transformers (ONNX) Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/onnx.html)
- [Spring AI Reference: Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Hugging Face Optimum: ONNX export](https://huggingface.co/docs/optimum/onnx/usage_guides/export)
- [ONNX Runtime Java](https://onnxruntime.ai/docs/get-started/with-java.html)
