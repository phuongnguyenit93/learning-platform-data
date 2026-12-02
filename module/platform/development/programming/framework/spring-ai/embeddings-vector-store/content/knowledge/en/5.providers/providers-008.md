# Ghi nhận định danh, phiên bản và cấu hình mô hình để tái lập kết quả

Một hệ thống tìm kiếm ngữ nghĩa có thể trả về kết quả khác nhau sau vài tuần dù mã nguồn ứng dụng không thay đổi. Nguyên nhân có thể đến từ việc provider cập nhật mô hình đứng sau một tên model, nhóm vận hành đổi số chiều embedding, pipeline chia tài liệu thành chunk khác trước hoặc truy vấn dùng một cấu hình khác. Nếu chỉ lưu vector mà không ghi nhận cách tạo ra vector đó, nhóm phát triển khó giải thích vì sao kết quả thay đổi và khó xây dựng lại index một cách đáng tin cậy.

Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, cần quản lý định danh provider, model, phiên bản và cấu hình embedding như một phần của dữ liệu vận hành. Mục tiêu là biết mỗi vector được tạo từ nguồn dữ liệu nào, bằng mô hình và pipeline nào, đồng thời có đủ thông tin để tái tạo hoặc đánh giá lại kết quả. Spring AI cung cấp abstraction `EmbeddingModel` và `VectorStore`; ứng dụng vẫn cần tổ chức thông tin provenance và phiên bản phù hợp với yêu cầu của mình.

## 1. Vì sao cần ghi nhận định danh mô hình?

Tên model mà ứng dụng truyền cho API không phải lúc nào cũng xác định một bản triển khai bất biến. Provider có thể duy trì một alias ổn định nhưng cập nhật model phía sau alias đó. Một số provider có snapshot hoặc revision cố định; một số khác chỉ công bố tên model và không cam kết giữ nguyên trọng số theo thời gian.

Vì vậy, lưu mỗi giá trị `model = ...` là chưa đủ. Khi điều tra một thay đổi trong chất lượng truy xuất, cần trả lời được những câu hỏi như:

- Ứng dụng đã gọi provider nào, endpoint hoặc region nào?
- Request sử dụng model ID, deployment hoặc snapshot nào?
- Provider có công bố model revision, API version hay response model identifier không?
- Vector có bao nhiêu chiều và được chuẩn hóa theo cách nào?
- Nội dung đầu vào đã được chuẩn hóa, tách chunk và bổ sung chỉ dẫn như thế nào?
- Những tham số truy xuất nào được dùng khi đánh giá kết quả?

Thông tin này giúp so sánh hai lần chạy, khôi phục cấu hình cũ khi provider còn hỗ trợ và xác định liệu khác biệt đến từ mô hình, dữ liệu, cách tiền xử lý hay truy vấn.

## 2. Phân biệt model ID, phiên bản và API version

Các trường định danh có vai trò khác nhau và không nên gộp chúng thành một chuỗi chung.

| Thông tin | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| Provider | Nhà cung cấp hoặc nền tảng phục vụ embedding | `openai`, `azure-openai`, `local-onnx` |
| Endpoint/region | Điểm kết nối hoặc khu vực triển khai | Endpoint của tổ chức, region của dịch vụ |
| Model ID | Tên model mà request yêu cầu | `text-embedding-3-small` |
| Deployment ID | Tên deployment do tổ chức đặt khi provider yêu cầu | `knowledge-embedding-prod` |
| Model revision/snapshot | Bản model cụ thể nếu provider công bố và cho phép chọn | Revision hoặc snapshot identifier |
| Provider API version | Phiên bản giao thức/API mà client gọi | API version được provider yêu cầu |
| SDK/integration version | Phiên bản thư viện client và Spring AI integration | Phiên bản starter Spring AI và SDK tương ứng |

`Model ID` cho biết ứng dụng yêu cầu model nào; `model revision` xác định bản model cụ thể nếu provider có cung cấp; `API version` xác định hợp đồng giao tiếp. Nâng cấp SDK hoặc Spring AI integration không đồng nghĩa provider đã đổi model. Ngược lại, provider có thể thay model phía sau một alias mà không cần ứng dụng nâng cấp SDK.

Nếu provider không công bố revision bất biến, hãy ghi rõ điều đó trong manifest, chẳng hạn `revision-tracking: provider-managed`. Không tự tạo một revision giả bằng ngày triển khai rồi coi nó là phiên bản trọng số của provider. Có thể dùng thời điểm triển khai làm mốc vận hành, nhưng phải phân biệt nó với phiên bản model do nhà cung cấp xác nhận.

## 3. Ghi nhận cấu hình tạo embedding

Model chỉ là một phần của pipeline. Hai lần gọi cùng model vẫn có thể tạo ra vector khác nhau nếu các tùy chọn, nội dung đầu vào hoặc bước tiền xử lý khác nhau. Một hồ sơ embedding nên ghi nhận ít nhất các nhóm thông tin sau:

1. **Provider và model:** provider, endpoint/region ở mức cần thiết, model ID, deployment và revision nếu có.
2. **Tham số request:** dimensions, encoding format, task type, input instruction hoặc các tùy chọn riêng mà provider thực sự hỗ trợ.
3. **Tiền xử lý văn bản:** chuẩn hóa Unicode, loại bỏ nội dung thừa, xử lý HTML, cách ghép tiêu đề với nội dung và phiên bản quy tắc tiền xử lý.
4. **Chunking:** thuật toán, kích thước chunk, phần overlap, quy tắc tách theo heading hoặc ranh giới câu và phiên bản triển khai.
5. **Đầu ra vector:** số chiều, kiểu dữ liệu, quy tắc normalization nếu có và phép đo khoảng cách được index sử dụng.
6. **Môi trường chạy:** phiên bản Spring AI, provider SDK, phiên bản ứng dụng và thời điểm tạo index.

Với RAG, cần ghi nhận riêng cấu hình truy xuất như `top-k`, similarity threshold, metadata filter và reranker. Các giá trị này không tạo ra embedding nhưng ảnh hưởng trực tiếp đến tập kết quả được đưa vào bước sinh câu trả lời. Không nên gộp cấu hình truy xuất vào model revision.

## 4. Tạo hồ sơ embedding có phiên bản trong ứng dụng

Ứng dụng có thể định nghĩa một namespace riêng để lưu các thông tin cần theo dõi. Các thuộc tính trong `app.embedding.*` dưới đây là cấu hình do ứng dụng tự quy ước; chúng không phải toàn bộ property chuẩn của Spring AI hay của mọi provider.

```yaml
app:
  embedding:
    profile-id: hr-policy-v3
    provider: openai
    model: text-embedding-3-small
    model-revision: provider-managed
    provider-api-version: default
    deployment: null
    dimensions: 1536
    encoding-format: float
    normalization: provider-default
    preprocessing-version: text-normalizer-v2
    chunking-version: policy-chunker-v3
    chunk-size: 800
    chunk-overlap: 120
    spring-ai-version: ${SPRING_AI_VERSION:managed-by-build}
```

Các giá trị trên chỉ minh họa một hồ sơ. Chỉ ghi `dimensions`, `encoding-format` hoặc `normalization` nếu provider và integration đang dùng thực sự hỗ trợ và ứng dụng biết giá trị hiệu lực. `provider-managed` và `default` là nhãn mô tả do ứng dụng quy ước, không phải giá trị request bắt buộc gửi tới API. Thông tin xác thực như API key không thuộc manifest này.

Có thể bind phần cấu hình do ứng dụng quản lý bằng `@ConfigurationProperties`:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.embedding")
public record EmbeddingProfileProperties(
    String profileId,
    String provider,
    String model,
    String modelRevision,
    String providerApiVersion,
    String deployment,
    int dimensions,
    String encodingFormat,
    String normalization,
    String preprocessingVersion,
    String chunkingVersion,
    int chunkSize,
    int chunkOverlap,
    String springAiVersion
) {}
```

Đăng ký bằng `@ConfigurationPropertiesScan` hoặc cơ chế enable tương ứng. Bean này lưu mô tả hồ sơ để ghi nhận và kiểm tra; nó không tự cấu hình provider nếu các trường không được nối với property hoặc adapter tương ứng. Cấu hình gọi provider vẫn phải dùng namespace và kiểu options mà integration Spring AI hỗ trợ.

## 5. Lưu manifest ở cấp index và provenance ở cấp tài liệu

Không nhất thiết lặp lại toàn bộ manifest trong metadata của mọi chunk. Một cách tổ chức dễ quản lý là lưu hồ sơ đầy đủ ở cấp index hoặc collection, sau đó gắn `profile_id` cùng thông tin nguồn cần thiết vào từng `Document`.

Ví dụ manifest ở cấp index:

```json
{
  "index_id": "hr-policy-v3",
  "embedding_profile_id": "hr-policy-v3",
  "provider": "openai",
  "model_id": "text-embedding-3-small",
  "model_revision": "provider-managed",
  "dimensions": 1536,
  "preprocessing_version": "text-normalizer-v2",
  "chunking_version": "policy-chunker-v3",
  "created_at": "2026-11-28T10:00:00Z"
}
```

Metadata ở cấp chunk có thể lưu những trường như:

```json
{
  "source_id": "leave-policy",
  "source_revision": "sha256:...",
  "chunk_id": "leave-policy-0007",
  "embedding_profile_id": "hr-policy-v3",
  "chunking_version": "policy-chunker-v3",
  "tenant_id": "internal"
}
```

Trong Spring AI, metadata được gắn với `Document` và được `VectorStore` lưu cùng tài liệu theo khả năng của backend. Ví dụ minh họa:

```java
import java.util.Map;
import org.springframework.ai.document.Document;

Document chunk = new Document(
    "Nhân viên gửi yêu cầu nghỉ phép cho quản lý trực tiếp.",
    Map.of(
        "source_id", "leave-policy",
        "source_revision", "sha256:source-content-hash",
        "chunk_id", "leave-policy-0007",
        "embedding_profile_id", "hr-policy-v3",
        "chunking_version", "policy-chunker-v3"
    )
);

vectorStore.add(java.util.List.of(chunk));
```

Đây là ví dụ về cách tổ chức metadata; `vectorStore` là bean đã cấu hình và embedding được tạo theo hồ sơ tương ứng. Cần tránh đưa API key, password, token, nội dung nhạy cảm hoặc thông tin cá nhân không cần thiết vào metadata. Metadata có thể xuất hiện trong kết quả tìm kiếm, log hoặc bản export dữ liệu nên phải tuân theo chính sách truy cập của hệ thống.

## 6. Fingerprint cấu hình để phát hiện thay đổi

Một `profile_id` có ý nghĩa vận hành khi nó trỏ tới một manifest bất biến. Nếu chỉnh model, dimensions, preprocessing hoặc chunking nhưng vẫn giữ nguyên ID, nhóm vận hành sẽ không thể biết vector trong index được tạo từ cấu hình nào.

Có thể tính fingerprint từ biểu diễn chuẩn hóa của các trường không bí mật trong manifest, ví dụ JSON với thứ tự key ổn định rồi áp dụng SHA-256. Fingerprint giúp phát hiện cấu hình thay đổi ngoài dự kiến và so sánh hai môi trường. Không đưa secret vào nội dung hash; nếu secret thay đổi thì quản lý riêng bằng hệ thống secret/versioning.

Ví dụ cấu trúc bản ghi hồ sơ trong cơ sở dữ liệu quan hệ:

```sql
CREATE TABLE embedding_profile (
    profile_id          VARCHAR(120) PRIMARY KEY,
    provider            VARCHAR(80) NOT NULL,
    model_id            VARCHAR(160) NOT NULL,
    model_revision      VARCHAR(160),
    provider_api_version VARCHAR(80),
    dimensions          INTEGER NOT NULL,
    manifest_json       JSONB NOT NULL,
    config_fingerprint  VARCHAR(64) NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Đây là schema minh họa; có thể dùng bảng, file manifest có version trong artifact store hoặc hệ thống registry nội bộ. Điều quan trọng là hồ sơ được lưu cùng vòng đời index và không bị sửa âm thầm sau khi đã dùng để tạo vector.

## 7. Quy trình tái lập một index

Khi cần dựng lại index hoặc điều tra kết quả cũ, hãy dùng một quy trình có thể kiểm tra từng bước:

1. **Xác định nguồn dữ liệu:** tìm đúng phiên bản tài liệu hoặc bản snapshot nguồn đã dùng. Hash nội dung giúp phát hiện nguồn đã thay đổi.
2. **Đọc manifest:** lấy provider, model ID, revision/API version, dimensions và fingerprint của hồ sơ embedding.
3. **Khôi phục pipeline:** dùng đúng phiên bản mã tiền xử lý, chunker, quy tắc chuẩn hóa và tham số chunking.
4. **Kiểm tra khả năng tái sử dụng model:** xác nhận provider còn cung cấp đúng revision. Nếu chỉ có alias do provider quản lý, ghi nhận giới hạn này trước khi chạy lại.
5. **Tạo index mới:** cấu hình schema và chỉ mục theo đúng dimensions, kiểu vector và metric.
6. **Nạp dữ liệu và đánh giá:** tạo embedding, lưu metadata, chạy tập truy vấn chuẩn và so sánh kết quả với baseline.
7. **Ghi nhận lần chạy:** lưu thời điểm, phiên bản ứng dụng, SDK, fingerprint manifest và kết quả đánh giá.

Không nên ghi đè index đang phục vụ người dùng ngay khi bắt đầu tái tạo. Tạo index mới cho phép so sánh và xác minh trước khi chuyển truy vấn. Nếu provider không còn cung cấp model revision cũ, việc dựng lại có thể chỉ đạt mức tương đương về cấu hình chứ không tái tạo được vector giống hệt.

## 8. Mức độ tái lập và giới hạn thực tế

Tái lập kết quả có nhiều mức độ. Phân biệt chúng giúp đặt kỳ vọng chính xác:

| Mức độ | Có thể xác minh điều gì? | Giới hạn thường gặp |
|---|---|---|
| Tái lập cấu hình | Cùng provider, model ID, tham số và phiên bản pipeline | Alias có thể trỏ tới model đã được provider cập nhật |
| Tái lập dữ liệu đầu vào | Cùng snapshot nguồn, chuẩn hóa và chunking | Nguồn gốc có thể đã bị xóa hoặc không còn truy cập |
| Tái lập môi trường | Cùng phiên bản Spring AI, SDK, cấu hình và index schema | Hạ tầng hoặc runtime của provider có thể thay đổi |
| Tái lập vector chính xác | Vector đầu ra giống từng phần tử | Không được bảo đảm nếu provider thay model, runtime hoặc không cam kết tính xác định |
| Tái lập chất lượng truy xuất | Metric trên tập đánh giá nằm trong ngưỡng chấp nhận | Kết quả có thể khác thứ tự hoặc điểm số dù chất lượng tổng thể tương đương |

Với API embedding được quản lý, ứng dụng thường không kiểm soát trọng số model, phần cứng và toàn bộ runtime. Do đó, có thể đảm bảo truy vết cấu hình và tái lập pipeline ở mức ứng dụng, nhưng không nên hứa rằng mọi lần gọi trong tương lai sẽ tạo ra vector bit-for-bit giống hệt. Nếu cần khả năng tái lập nghiêm ngặt, hãy ưu tiên model revision bất biến hoặc mô hình tự quản lý có artifact và môi trường được kiểm soát.

## 9. Đánh giá thay đổi model và cấu hình

Khi provider thông báo model mới hoặc nhóm phát triển muốn thay dimensions, hãy chạy đánh giá trước khi thay index hiện tại. Tập đánh giá nên gồm truy vấn thực tế, các đoạn đúng kỳ vọng và những trường hợp dễ gây nhầm lẫn. Có thể theo dõi:

- Recall@k và Precision@k để biết các đoạn liên quan có được tìm thấy và xếp hạng phù hợp hay không.
- MRR hoặc nDCG để đánh giá vị trí của kết quả đúng trong danh sách.
- Độ trễ, throughput, tỷ lệ lỗi và giới hạn batch.
- Chi phí embedding lại toàn bộ corpus và chi phí truy vấn dự kiến.
- Ảnh hưởng đến filter metadata, phân quyền và độ mới của dữ liệu.

Nên giữ baseline và kết quả đánh giá gắn với `embedding_profile_id` cùng fingerprint. Khi một cấu hình mới đạt yêu cầu, tạo profile mới thay vì sửa nội dung profile cũ; cách này giữ được lịch sử và giúp quay lại index trước nếu cần.

## 10. Kết luận

Định danh provider, model ID, revision, API version và cấu hình tiền xử lý là những thành phần cần được ghi nhận để giải thích và tái lập kết quả embedding. Trong Spring AI, `EmbeddingModel` và `VectorStore` cung cấp API làm việc chung; ứng dụng cần quản lý manifest có version, gắn provenance với index và tài liệu, đồng thời lưu fingerprint để phát hiện thay đổi. Hãy phân biệt rõ tái lập cấu hình với tái lập vector chính xác, vì provider có thể cập nhật model hoặc runtime ngoài quyền kiểm soát của ứng dụng. Cách quản lý này giúp việc nâng cấp mô hình, dựng lại index và đánh giá chất lượng truy xuất có bằng chứng rõ ràng.
