# Đối chiếu giới hạn đầu vào, số chiều và tùy chọn theo từng mô hình

Các mô hình embedding không có cùng giới hạn đầu vào, số chiều vector hoặc tập tùy chọn. Hai mô hình cùng nhận văn bản và trả về vector vẫn có thể khác nhau về giới hạn token cho mỗi input, số input trong một request, cách chọn chiều, yêu cầu instruction cho truy vấn/tài liệu và cách xử lý văn bản vượt giới hạn. Những khác biệt này ảnh hưởng trực tiếp đến chunking, schema của VectorStore, chi phí và chất lượng tìm kiếm.

Trong ứng dụng Spring AI, EmbeddingModel cung cấp hợp đồng chung để tạo vector, còn implementation của từng nhà cung cấp ánh xạ request và options sang Model API cụ thể. Vì vậy, việc lựa chọn model cần dựa trên đúng tên model, revision hoặc deployment cùng các giới hạn được công bố cho phiên bản đang dùng. Không nên suy ra giới hạn từ tên nhà cung cấp hoặc từ một model khác trong cùng họ.

Sau bài học, bạn có thể:

- Phân biệt giới hạn token trên mỗi input, giới hạn batch và quota vận hành.
- So sánh số chiều cố định với số chiều có thể cấu hình.
- Nhận diện các tùy chọn riêng của từng họ model và vai trò query/document.
- Lập bảng đối chiếu model/provider trước khi chọn EmbeddingModel.
- Ánh xạ lựa chọn model vào cấu hình Spring AI và schema VectorStore.
- Kiểm tra giới hạn thực tế, xử lý input vượt giới hạn và đánh giá tác động khi đổi model.

## 1. Ba nhóm thông số cần đối chiếu

Khi chọn một model embedding, hãy tách thông số thành ba nhóm. Chúng thường bị nhầm lẫn với nhau nhưng giải quyết những vấn đề khác nhau.

### 1.1. Giới hạn đầu vào

Giới hạn đầu vào mô tả lượng nội dung model chấp nhận trong một lần mã hóa. Cần kiểm tra ít nhất:

- **Token tối đa trên mỗi input:** độ dài lớn nhất của một chuỗi sau khi tokenizer của model chuyển văn bản thành token.
- **Số input tối đa trong một request:** số chuỗi có thể gửi cùng lúc trong một batch.
- **Tổng token hoặc kích thước payload của request:** một batch có thể bị giới hạn tổng lượng token hoặc kích thước JSON dù từng input vẫn hợp lệ.
- **Quota và tốc độ gọi:** request/minute, token/minute, concurrency hoặc giới hạn theo tài khoản, deployment và khu vực.
- **Cách xử lý input quá dài:** từ chối, cắt bớt, tự chia đoạn hay báo lỗi tùy model/API.

Token không đồng nghĩa với từ, ký tự hay byte UTF-8. Cùng một câu tiếng Việt có thể tạo ra số token khác câu tiếng Anh hoặc khác kết quả của tokenizer khác. Không nên dùng số ký tự làm phép đo thay thế chính xác cho giới hạn token.

### 1.2. Số chiều embedding

Số chiều là số thành phần của vector đầu ra. Một số model có số chiều cố định theo kiến trúc; một số model hỗ trợ chọn số chiều đầu ra trong một tập giá trị hoặc trong một khoảng nhất định.

Số chiều ảnh hưởng đến:

- Kích thước dữ liệu vector phải lưu.
- Dung lượng index và chi phí bộ nhớ.
- Thời gian tính toán khoảng cách và chi phí truy vấn.
- Kiểu cột và cấu hình index của VectorStore.
- Khả năng tương thích giữa vector tài liệu và vector truy vấn.

Với vector float32, phần dữ liệu thô cần xấp xỉ 4 byte cho mỗi chiều, chưa tính metadata, overhead lưu trữ và index. Giảm số chiều có thể giảm dung lượng và chi phí tính toán, nhưng cũng có thể làm giảm chất lượng biểu diễn. Cần đánh giá bằng tập truy vấn thực tế.

### 1.3. Tùy chọn riêng của model

Options có thể thay đổi cách model xử lý input hoặc định dạng vector:

- Chọn model hoặc deployment.
- Chọn số chiều đầu ra.
- Chỉ định task type hoặc vai trò query/document.
- Chọn loại embedding hoặc encoding format.
- Quy định cách cắt nội dung khi vượt giới hạn.
- Bật/tắt chuẩn hóa hoặc điều chỉnh tham số inference nếu model hỗ trợ.

Tên option và ý nghĩa của chúng phụ thuộc API. Ví dụ, một provider có thể gọi vai trò tài liệu là passage, provider khác dùng search_document; một provider có tham số dimensions, provider khác dùng output_dimensionality. Không được giả định các option có tên gần giống sẽ có cùng ngữ nghĩa.

## 2. Phân biệt giới hạn model và quota của dịch vụ

Một model có thể chấp nhận input dài, nhưng tài khoản hoặc deployment vẫn có quota thấp. Ngược lại, quota request cao không có nghĩa một input có thể dài tùy ý.

| Loại giới hạn | Phạm vi | Ví dụ biểu hiện | Cách xử lý |
|---|---|---|---|
| Token/input | Một chuỗi đầu vào | Input vượt context/token limit | Chunk hoặc từ chối có kiểm soát |
| Input/request | Một batch | Batch chứa quá nhiều chuỗi | Chia batch nhỏ hơn |
| Token/request | Tổng batch | Tổng token vượt giới hạn payload | Giảm batch theo token, không chỉ theo số phần tử |
| Rate limit | Tài khoản/deployment/khu vực | HTTP 429 hoặc thông báo throttling | Backoff, jitter và giới hạn concurrency |
| Quota | Gói dịch vụ hoặc kỳ thanh toán | Hết quota hoặc ngân sách | Theo dõi usage, đặt cảnh báo và dự trù chi phí |
| Output dimension | Model hoặc request | Số chiều không được hỗ trợ | Chọn giá trị hợp lệ và đồng bộ schema |

Một lỗi phổ biến là cấu hình batch chỉ dựa trên số lượng văn bản. Mười đoạn ngắn và mười tài liệu rất dài có thể có tổng token khác nhau nhiều lần. Pipeline ingestion nên theo dõi cả số phần tử lẫn ước lượng token của batch.

## 3. So sánh các họ provider và model

Bảng dưới đây nêu những điểm cần kiểm tra ở các họ model thường gặp. Tên model là ví dụ để định hướng việc tra cứu; giới hạn và khả năng cụ thể phải được xác nhận trong tài liệu của đúng model, revision, khu vực và phiên bản API trước khi triển khai. Các con số giới hạn không nên được đóng cứng trong mã nguồn vì nhà cung cấp có thể thay đổi chúng.

| Provider / họ model | Giới hạn đầu vào cần xác minh | Số chiều cần xác minh | Options thường gặp cần xem |
|---|---|---|---|
| OpenAI embeddings, ví dụ text-embedding-3-small và text-embedding-3-large | Token tối đa mỗi input, số input trong một request, tổng token và giới hạn theo project | Model có số chiều mặc định; một số model thế hệ mới hỗ trợ yêu cầu số chiều thấp hơn | model, dimensions, encoding format và các tham số được endpoint hỗ trợ |
| Azure OpenAI embeddings | Giới hạn của model nền, API version, deployment, khu vực và quota của resource | Phụ thuộc model được triển khai; xác minh khả năng chọn chiều của đúng model/API version | deployment name, API version, dimensions nếu hỗ trợ, endpoint và xác thực Azure |
| Google Vertex AI text embeddings | Token tối đa mỗi instance, số instance trong request, giới hạn theo model và quota theo project/khu vực | Số chiều mặc định và output dimensionality nếu model hỗ trợ | task type, title cho một số tác vụ tài liệu, output dimensionality và cách xử lý input dài |
| Cohere Embed, ví dụ các model Embed v3 hoặc thế hệ mới hơn | Token tối đa, số input mỗi request và quy tắc truncation | Số chiều do model quy định; một số dòng model có thể cung cấp lựa chọn biểu diễn/định dạng | input_type cho query/document, truncate và embedding_types nếu model hỗ trợ |
| Amazon Titan Text Embeddings | Giới hạn token mỗi input, batch/invocation và quota theo tài khoản/khu vực | Model cụ thể quy định chiều; một số phiên bản hỗ trợ nhiều mức chiều | dimensions, normalize hoặc tham số riêng của model nếu được hỗ trợ |
| Model chạy cục bộ qua Ollama hoặc runtime tương tự | Context/token limit theo model, cấu hình runtime, bộ nhớ và số request đồng thời | Thường gắn với kiến trúc model; kiểm tra model tag và metadata runtime | truncate, keep-alive, tham số runtime và tùy chọn riêng của model |
| Model từ Hugging Face hoặc ONNX | max sequence length của tokenizer/model, giới hạn batch và tài nguyên máy chạy | Thường được quyết định bởi kiến trúc và pooling; kiểm tra cấu hình model | tokenizer, pooling, normalization, truncation, batch size và thiết bị thực thi |

### Cách đọc bảng so sánh

**OpenAI và Azure OpenAI:** không nên xem hai cách triển khai là hoàn toàn giống nhau về vận hành. Azure dùng deployment và có thể gắn với API version, khu vực cùng quota của resource. Khi dùng một model nền trên Azure, phải kiểm tra deployment thực tế và giới hạn của endpoint được triển khai.

**Vertex AI:** ngoài số chiều và giới hạn token, cần xem model có yêu cầu task type hay title cho loại input cụ thể không. Task type có thể làm thay đổi cách embedding được tối ưu cho truy vấn hoặc tài liệu. Không tự thêm task type nếu model không yêu cầu.

**Cohere:** cần chú ý input type vì một số model phân biệt nội dung để lập chỉ mục và câu truy vấn. Truncation quyết định cách xử lý văn bản vượt giới hạn; chọn sai có thể âm thầm bỏ mất phần nội dung quan trọng.

**Amazon Titan:** kiểm tra đúng phiên bản model vì khả năng chọn chiều và tham số đầu ra có thể khác giữa các phiên bản. Quota và giới hạn request thuộc dịch vụ triển khai, không chỉ thuộc kiến trúc model.

**Ollama, Hugging Face và ONNX:** giới hạn có thể phụ thuộc cấu hình chạy, tokenizer và tài nguyên máy. Với model cục bộ, throughput còn bị ảnh hưởng bởi RAM/VRAM, kích thước batch và số request đồng thời.

Điểm quan trọng là so sánh model theo cấu hình triển khai thực tế, không chỉ so sánh tên provider.

## 4. Lập ma trận đối chiếu cho dự án

Trước khi chọn model, hãy tạo một ma trận có đủ thông tin để nhóm phát triển, vận hành và dữ liệu cùng kiểm tra. Ví dụ cấu trúc:

| Thuộc tính | Model A | Model B | Model C |
|---|---|---|---|
| Provider và model ID | Ghi đúng ID | Ghi đúng ID | Ghi đúng ID |
| Revision/API version | Ghi revision | Ghi revision | Ghi revision |
| Khu vực/deployment | Nếu có | Nếu có | Nếu có |
| Token tối đa mỗi input | Tra tài liệu | Tra tài liệu | Tra tài liệu |
| Số input tối đa/request | Tra tài liệu | Tra tài liệu | Tra tài liệu |
| Tổng token/request | Tra tài liệu | Tra tài liệu | Tra tài liệu |
| Rate limit/quota | Theo tài khoản | Theo tài khoản | Theo tài khoản |
| Số chiều mặc định | Ghi số chiều | Ghi số chiều | Ghi số chiều |
| Số chiều tùy chỉnh | Có/không và giá trị hợp lệ | Có/không và giá trị hợp lệ | Có/không và giá trị hợp lệ |
| Query/document task | Cùng hay khác | Cùng hay khác | Cùng hay khác |
| Truncation | Reject/cắt/tự xử lý | Reject/cắt/tự xử lý | Reject/cắt/tự xử lý |
| Options quan trọng | Liệt kê | Liệt kê | Liệt kê |
| Giá và usage unit | Theo bảng giá hiện hành | Theo bảng giá hiện hành | Theo bảng giá hiện hành |
| Kết quả đánh giá | Recall@k, nDCG, latency | Recall@k, nDCG, latency | Recall@k, nDCG, latency |

Không điền một giá trị chưa xác minh vào ma trận. Nếu nhà cung cấp không công bố một giới hạn rõ ràng, ghi “chưa công bố” và xác minh bằng thử nghiệm có kiểm soát hoặc với bộ phận hỗ trợ của nhà cung cấp. Ghi thêm ngày kiểm tra và URL tài liệu trong hồ sơ kỹ thuật của dự án để biết thông tin đã cũ hay chưa.

### Chọn model theo yêu cầu ứng dụng

- **Tài liệu dài:** ưu tiên model có giới hạn input phù hợp, nhưng vẫn chunk theo đơn vị ngữ nghĩa để retrieval có thể trả về đoạn hữu ích.
- **Nhiều tài liệu ngắn:** batch lớn có thể tăng throughput, miễn là tổng token/request và quota vẫn trong giới hạn.
- **Kho vector lớn:** cân nhắc số chiều thấp hơn nếu model hỗ trợ và chất lượng đánh giá vẫn đạt yêu cầu.
- **Tìm kiếm đa ngôn ngữ:** kiểm tra chất lượng riêng trên tiếng Việt và các ngôn ngữ thực tế, không chỉ dựa vào nhãn “multilingual”.
- **Truy xuất bất đối xứng:** kiểm tra model có task hoặc input type riêng cho query và document hay không.
- **Hạ tầng nội bộ:** tính đến bộ nhớ, GPU/CPU, concurrency và chi phí vận hành model cục bộ.

## 5. Ánh xạ options vào Spring AI

Spring AI cung cấp EmbeddingModel và các kiểu options chung, đồng thời từng provider integration có thể cung cấp options riêng. Ở mức khái niệm:

~~~java
float[] vector = embeddingModel.embed(text);

List<float[]> vectors = embeddingModel.embed(
    List.of("Tài liệu thứ nhất", "Tài liệu thứ hai")
);
~~~

Các phương thức tiện ích phù hợp khi chỉ cần vector. Khi cần truyền tham số theo provider hoặc lấy thông tin response, dùng request/options tương ứng với implementation của model đang cấu hình.

Ví dụ dưới đây minh họa ý tưởng chọn model và số chiều trong một integration có hỗ trợ các options đó. Tên lớp, builder và khả năng thực tế cần đối chiếu với phiên bản Spring AI và provider starter của dự án:

~~~java
// Ví dụ minh họa cho provider integration hỗ trợ model và dimensions.
EmbeddingOptions options = providerEmbeddingOptions()
    .model("example-embedding-model")
    .dimensions(1024)
    .build();

EmbeddingRequest request = new EmbeddingRequest(
    List.of("Nội dung cần embedding"),
    options
);

EmbeddingResponse response = embeddingModel.call(request);
~~~

Đây là mã giả thể hiện cấu trúc cấu hình, không phải lời khẳng định rằng mọi implementation Spring AI đều có builder hoặc method cùng tên. Trong dự án thật, hãy dùng kiểu options của đúng integration. Nếu một option không được implementation hỗ trợ, không truyền nó như thể đó là option chung.

### Nguyên tắc cấu hình

1. Đặt provider, model ID và revision ở cấu hình ứng dụng thay vì rải rác trong mã nghiệp vụ.
2. Đặt dimensions trong một embedding profile và dùng cùng giá trị cho ingestion, query và schema.
3. Chỉ bật task type, input type, truncation hoặc normalization khi model hỗ trợ và tài liệu yêu cầu.
4. Ghi lại các giá trị mặc định quan trọng; không dựa vào default ngầm nếu việc thay đổi default có thể làm sai schema.
5. Kiểm tra cấu hình lúc khởi động hoặc trước ingestion để phát hiện số chiều không phù hợp.
6. Tách options chung của Spring AI khỏi options đặc thù của provider trong cấu hình và tài liệu vận hành.

## 6. Chunking theo giới hạn đầu vào

Chunking là cách chia tài liệu thành các đoạn nhỏ trước khi embedding. Mục tiêu là tạo ra đơn vị nội dung có đủ ngữ cảnh, có thể tìm kiếm độc lập và nằm trong giới hạn model.

Không nên đặt chunk size bằng đúng giới hạn tối đa của model. Một chunk quá dài có thể:

- Chứa nhiều chủ đề khiến vector biểu diễn nội dung kém tập trung.
- Khiến kết quả retrieval khó trích xuất bằng chứng cụ thể.
- Không còn chỗ cho tiêu đề, metadata hoặc instruction được ghép vào input.
- Dễ vượt giới hạn sau khi tokenizer tính token thực tế.

Hãy chọn kích thước mục tiêu thấp hơn giới hạn cứng, có khoảng dự phòng cho nội dung bổ sung và khác biệt tokenizer. Kích thước tốt nhất cần được đánh giá trên tài liệu và câu hỏi thực tế.

### Ví dụ tính ngân sách token

Giả sử giới hạn mỗi input của model là L token. Pipeline có tiêu đề, nội dung chunk và instruction. Có thể biểu diễn ngân sách:

    tokens(title) + tokens(chunk) + tokens(instruction) <= L

Vì tokenizer có thể khác với cách đếm ký tự, hãy dùng tokenizer của model hoặc công cụ đếm token do provider cung cấp khi có thể. Nếu chỉ có bộ ước lượng, đặt ngưỡng an toàn và xử lý trường hợp provider từ chối input.

### Xử lý văn bản vượt giới hạn

Có ba chính sách phổ biến:

| Chính sách | Cách hoạt động | Rủi ro |
|---|---|---|
| Reject | Từ chối input vượt giới hạn | Pipeline cần ghi nhận và xử lý tài liệu lỗi |
| Truncate | Cắt bớt phần vượt giới hạn | Có thể mất kết luận hoặc thông tin nằm ở cuối tài liệu |
| Chunk | Chia thành nhiều input hợp lệ | Cần giữ thứ tự, overlap và metadata của từng đoạn |

Với hệ thống RAG, chunking thường cho phép tìm kiếm từng đoạn và giữ bằng chứng cụ thể. Truncation chỉ nên dùng khi đã hiểu rõ vị trí thông tin có thể bị mất và model/provider khuyến nghị cách đó.

## 7. Số chiều và tác động đến VectorStore

Số chiều phải đồng nhất giữa vector tài liệu, vector truy vấn và schema lưu trữ. Nếu model hỗ trợ chọn chiều, lựa chọn đó phải được xem như một phần của embedding profile.

Ví dụ, profile có thể ghi:

~~~yaml
embeddingProfile:
  id: support-search-v1
  provider: example-provider
  model: example-embedding-model
  revision: pinned-revision
  dimensions: 1024
  metric: cosine
  normalization: provider-default
  documentTask: document
  queryTask: query
  chunkingVersion: chunks-v3
~~~

Các giá trị trên chỉ là ví dụ cấu trúc. Model ID, revision, dimensions và task phải thay bằng thông tin đã xác minh. Trường normalization nên mô tả chính xác hành vi thực tế, kể cả khi không có bước chuẩn hóa bổ sung.

### Chọn số chiều

Khi model hỗ trợ nhiều mức chiều, hãy so sánh:

- Recall@k và nDCG@k trên cùng tập đánh giá.
- Dung lượng vector và index.
- Thời gian ingestion và truy vấn.
- Bộ nhớ cần cho index trong môi trường vận hành.
- Chi phí truyền dữ liệu và lưu trữ.

Số chiều lớn hơn không tự động tạo retrieval tốt hơn. Số chiều nhỏ hơn cũng không bảo đảm tiết kiệm tổng chi phí nếu chất lượng giảm khiến hệ thống phải tăng top-k, gọi reranker hoặc truy vấn nhiều lần hơn.

### Thay đổi số chiều

Không đổi dimensions của query trong khi kho vẫn lưu vector tài liệu ở dimensions cũ. Nếu model cho phép yêu cầu số chiều khác, hãy tạo profile/index mới, embedding lại dữ liệu và đánh giá trước khi chuyển traffic.

Trong PostgreSQL/pgvector, kiểu cột vector thường khai báo số chiều. Index cũng được xây dựng theo operator class tương ứng với metric. Khi thay đổi số chiều, cần thiết kế schema và index phù hợp; không giả định chỉ đổi một tham số ở ứng dụng là đủ.

## 8. Kiểm tra giới hạn bằng thử nghiệm có kiểm soát

Tài liệu provider là nguồn chính để xác định giới hạn được hỗ trợ. Thử nghiệm giúp xác minh cách cấu hình cụ thể hoạt động trong môi trường của ứng dụng.

Một quy trình thử nghiệm:

1. Chọn đúng model ID, revision, deployment và khu vực.
2. Gửi một input ngắn để xác minh xác thực, endpoint và response.
3. Kiểm tra vector có số chiều như dự kiến.
4. Tăng dần số token trên mỗi input đến gần giới hạn được công bố.
5. Tăng số input và tổng token của batch riêng biệt.
6. Ghi lại mã lỗi, thông báo lỗi và thời gian phản hồi khi vượt giới hạn.
7. Thử options quan trọng như dimensions, task type hoặc truncation.
8. Thử concurrency và theo dõi rate limit trong quota được cấp.

Không nên thử vượt giới hạn trên production hoặc tạo tải lớn ngoài quota được phép. Dùng tài khoản, deployment hoặc môi trường kiểm thử phù hợp.

### Kiểm tra response trong ứng dụng

Sau mỗi lần embedding, xác minh:

- Số vector đầu ra khớp số input thành công theo hợp đồng.
- Vector không rỗng và có số chiều đúng.
- Không có giá trị NaN hoặc vô cực.
- Kết quả được ghép đúng với document ID và chunk ID.
- Model profile, dimensions và task type được ghi nhận.
- Nếu có usage, lưu số liệu tổng hợp để tính chi phí.

Nếu response thiếu vector hoặc không thể ghép kết quả với input, không ghi một phần dữ liệu vào index như thể batch đã hoàn tất. Hãy lưu trạng thái lỗi để có thể retry hoặc xử lý lại chính xác.

## 9. Chi phí và hiệu năng

Chi phí embedding thường chịu ảnh hưởng bởi số token đầu vào, model được chọn, số lần gọi và điều khoản giá của provider. Với model chạy cục bộ, chi phí chuyển thành tài nguyên máy, điện năng, thời gian vận hành và công sức bảo trì.

Những cách tối ưu có thể đánh giá:

- Batch hợp lý để giảm overhead request nhưng không vượt giới hạn token/request.
- Loại bỏ nội dung trùng lặp trước khi embedding.
- Cache embedding theo nội dung đã chuẩn hóa và embedding profile.
- Chỉ embedding lại những tài liệu thay đổi.
- Chọn dimensions thấp hơn nếu model hỗ trợ và chất lượng vẫn đạt yêu cầu.
- Điều tiết concurrency để tránh rate limit và quá tải.
- Theo dõi token usage, chi phí theo model và chi phí trên mỗi tài liệu được lập chỉ mục.

Cache key phải bao gồm embedding profile hoặc các thông số quyết định vector. Không dùng lại vector chỉ vì nội dung giống nhau nếu model, revision, task type, preprocessing hoặc dimensions đã thay đổi.

## 10. Quy trình chọn và thay đổi model

Khi chọn model mới, nhóm dự án có thể thực hiện theo trình tự:

1. Xác định ngôn ngữ, loại tài liệu, độ dài input và nhu cầu truy xuất.
2. Lập ma trận giới hạn đầu vào, batch, dimensions và options cho các model ứng viên.
3. Xác minh giới hạn của đúng model/revision/deployment và quota tài khoản.
4. Tạo embedding profile có thể tái tạo.
5. Chạy ingestion thử và kiểm tra số chiều, lỗi, throughput, usage.
6. Đánh giá retrieval bằng cùng tập query và nhãn liên quan.
7. So sánh chất lượng, latency, bộ nhớ, dung lượng index và tổng chi phí.
8. Tạo index mới và re-embed nếu profile thay đổi.
9. Chuyển traffic có kiểm soát và giữ khả năng quay lui.

Không trộn vector được tạo từ những profile không tương thích trong cùng một phép tìm kiếm. Nếu cần chạy nhiều model song song, hãy phân vùng collection/index và định tuyến truy vấn theo profile tương ứng.

## Ghi nhớ

- Đối chiếu model phải bao gồm token mỗi input, số input mỗi request, tổng token/request, quota và concurrency.
- Số chiều có thể cố định hoặc tùy chỉnh; lựa chọn dimensions ảnh hưởng schema, index, bộ nhớ và chất lượng retrieval.
- Options như task type, input type, truncation và encoding format phụ thuộc provider và model cụ thể.
- OpenAI, Azure OpenAI, Vertex AI, Cohere, Amazon Titan và model cục bộ có cách đặt tên options và giới hạn khác nhau.
- Spring AI cung cấp hợp đồng chung, nhưng không làm cho mọi provider hỗ trợ cùng options.
- Chunking và batch phải dựa trên tokenizer, giới hạn input và tổng token của request.
- Cache và index phải gắn với embedding profile để tránh dùng vector được tạo bởi cấu hình khác.
- Khi đổi model hoặc dimensions, hãy đánh giá lại retrieval và chuyển đổi dữ liệu có kiểm soát.
