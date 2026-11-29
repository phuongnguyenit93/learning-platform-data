# Che câu hỏi, tài liệu và phản hồi nhạy cảm trong log hoặc trace

Một pipeline RAG xử lý nhiều loại dữ liệu có thể nhạy cảm: câu hỏi do người dùng nhập, nội dung tài liệu được truy xuất, đoạn hội thoại, câu trả lời do mô hình tạo ra và phản hồi sau khi người dùng đánh giá. Những dữ liệu này thường đi qua nhiều thành phần: controller, ChatClient, EmbeddingModel, retriever, reranker, tool, vector store, HTTP client, logging framework và hệ thống quan sát.

Nếu ghi nguyên văn nội dung vào log hoặc trace, dữ liệu có thể được sao chép sang nhiều nơi hơn phạm vi lưu trữ nghiệp vụ ban đầu. Một câu hỏi có thể chứa email, mã khách hàng hoặc thông tin hợp đồng; một chunk có thể chứa dữ liệu nhân sự; phản hồi có thể bao gồm nội dung người dùng dán từ tài liệu mật. Khi telemetry được gửi đến collector, dashboard, APM hoặc nhà cung cấp bên ngoài, phạm vi người có thể xem dữ liệu cũng thay đổi.

Trong SPRING_AI_RAG, cần thiết kế telemetry theo nguyên tắc thu thập tối thiểu: chỉ ghi những thuộc tính cần để vận hành, chẩn đoán và bảo mật. Câu hỏi, nội dung tài liệu, prompt, completion và phản hồi tự do nên được loại khỏi log/trace mặc định. Nếu một trường hợp hỗ trợ cần nội dung, phải có mục đích rõ ràng, quyền truy cập riêng, thời hạn ngắn và cơ chế phê duyệt phù hợp.

Bài học này trình bày cách lập danh mục dữ liệu, chọn trường được phép ghi, che hoặc thay thế dữ liệu nhạy cảm, cấu hình quan sát Spring AI/Micrometer/OpenTelemetry, bảo vệ exception và feedback, kiểm soát nơi lưu telemetry và kiểm thử để chứng minh nội dung không bị rò rỉ.

## 1. Vì sao log và trace có thể trở thành kênh rò rỉ dữ liệu?

Log và trace được tạo ra để giúp tìm lỗi, đo hiệu năng và hiểu luồng request. Tuy nhiên, chúng thường được sao chép, tập trung và lưu lâu hơn dữ liệu xử lý tạm thời.

Một request RAG có thể tạo ra nhiều bản sao của cùng một nội dung:

- Controller ghi request body để debug.
- ChatClient observation ghi prompt hoặc completion.
- HTTP client wire log ghi payload gửi đến model provider.
- Retriever log danh sách Document trả về.
- Reranker ghi candidate text và score.
- Exception chứa request body hoặc đoạn văn bản gây lỗi.
- Trace attribute hoặc baggage mang câu hỏi qua nhiều service.
- Feedback endpoint ghi nguyên văn nhận xét.
- Queue retry hoặc dead-letter lưu payload.
- APM agent tự động capture request/response hoặc exception.

Một câu hỏi chỉ xuất hiện một lần trong ứng dụng vẫn có thể được nhân bản vào nhiều hệ thống telemetry. Việc xóa dữ liệu trong database nghiệp vụ không tự xóa các bản sao trong log, trace, backup hay export.

### Những hậu quả thường gặp

- Nhân viên vận hành có thể xem dữ liệu khách hàng dù không có quyền truy cập knowledge base.
- Nhà cung cấp APM hoặc log SaaS nhận dữ liệu vượt phạm vi hợp đồng.
- Trace được chia sẻ trong ticket hoặc dashboard làm lộ nội dung.
- Dữ liệu nhạy cảm bị giữ quá lâu do retention của hệ thống telemetry.
- Nội dung prompt hoặc tài liệu xuất hiện trong alert, email hoặc chat notification.
- Một lỗi parser tạo exception message chứa nguyên văn dữ liệu đầu vào.

Vì vậy, bảo vệ dữ liệu trong RAG phải bao gồm cả log, metric, trace, event, exception, feedback và dữ liệu chẩn đoán.

## 2. Phân biệt telemetry với dữ liệu nghiệp vụ

Telemetry trả lời câu hỏi hệ thống hoạt động như thế nào. Dữ liệu nghiệp vụ trả lời câu hỏi người dùng đã hỏi gì, tài liệu có nội dung gì hoặc mô hình đã trả lời ra sao.

Không nên dùng log như kho lưu bản sao câu hỏi và tài liệu. Nếu ứng dụng cần lưu conversation, feedback hoặc tài liệu để phục vụ nghiệp vụ, hãy dùng storage có schema, ACL, retention và quy trình xóa riêng.

| Loại dữ liệu | Mục đích | Nơi lưu phù hợp |
|---|---|---|
| Latency, token count, retry count | Vận hành và tối ưu | Metrics |
| Span name, operation, duration | Theo dõi luồng xử lý | Traces |
| Error code, request ID | Điều tra lỗi | Logs |
| Câu hỏi và câu trả lời | Hội thoại nghiệp vụ | Conversation store có ACL |
| Nội dung tài liệu | Knowledge management | Document store/vector index có ACL |
| Feedback nguyên văn | Cải thiện sản phẩm hoặc xử lý khiếu nại | Feedback store có quyền riêng |
| Audit decision | Chứng minh hành động và quyết định quyền | Audit store được bảo vệ |

Một trace có thể tham chiếu đến conversation ID hoặc document ID đã được bảo vệ. Không cần đưa toàn bộ nội dung conversation hoặc document vào trace để biết stage nào chậm.

## 3. Lập danh mục trường dữ liệu trước khi cấu hình logging

Hãy liệt kê dữ liệu được tạo ở mỗi stage và xác định mức nhạy cảm. Việc này cần thực hiện trước khi bật debug logging hoặc kết nối telemetry với hệ thống bên ngoài.

Ví dụ inventory cho một request RAG:

| Stage | Dữ liệu có thể xuất hiện | Rủi ro |
|---|---|---|
| HTTP ingress | Question, tenant selector, headers, cookies | PII, token, thông tin tenant |
| Authentication | Subject, claims, access token | Credential và identity |
| Query rewrite | Query gốc, query viết lại | Nội dung người dùng |
| Embedding | Text chunk hoặc query | Nội dung tài liệu/câu hỏi |
| Retrieval | Document text, metadata, source URI | Tài liệu mật, ACL metadata |
| Reranking | Candidate text và relevance score | Nội dung nguồn |
| Prompt assembly | System prompt, history, context | Tổng hợp nhiều dữ liệu nhạy cảm |
| Generation | Completion, citations, tool calls | Dữ liệu trả lời và suy luận |
| Feedback | Rating, free-text comment | PII hoặc nội dung người dùng dán |
| Error handling | Exception message, request payload | Nội dung đầu vào trong lỗi |

Inventory nên ghi chủ sở hữu dữ liệu, mục đích xử lý, mức phân loại, vị trí xuất hiện, nơi telemetry được gửi đến và thời hạn lưu.

### Phân loại mức nhạy cảm

Có thể dùng bốn mức đơn giản:

- **Public:** dữ liệu công khai, có thể dùng trong ví dụ hoặc log.
- **Internal:** dữ liệu vận hành nội bộ, chỉ người có quyền nội bộ được xem.
- **Confidential:** dữ liệu khách hàng, tài liệu nội bộ, thông tin cá nhân hoặc hợp đồng.
- **Restricted:** credential, access token, khóa bí mật, dữ liệu đặc biệt nhạy cảm hoặc nội dung bị giới hạn nghiêm ngặt.

Nếu chưa xác định được mức phân loại, xử lý trường đó như confidential hoặc restricted cho đến khi có quyết định.

## 4. Thiết lập nguyên tắc allowlist

Cách an toàn là định nghĩa rõ những trường telemetry được phép ghi. Tránh ghi toàn bộ object rồi cố gắng xóa một số trường bằng regex.

Ví dụ trường thường có thể được phép:

- request_id hoặc trace ID được tạo bởi hệ thống.
- Tên operation như rag.retrieve hoặc rag.generate.
- Model ID và model version không chứa credential.
- Prompt version hoặc pipeline version.
- Số chunk truy xuất.
- Số token đầu vào/đầu ra nếu provider cung cấp.
- Duration, queue wait, retry count và status code.
- Error category đã chuẩn hóa.
- Kết quả authorization dạng ALLOW/DENY và reason code không nhạy cảm.

Các trường sau mặc định không ghi:

- Question nguyên văn.
- Document text hoặc chunk content.
- Prompt/completion.
- Conversation history.
- Feedback free text.
- Authorization header, cookie, API key, access token.
- Tool argument/result có dữ liệu nghiệp vụ.
- URL chứa query parameter nhạy cảm.
- Exception có thể chứa request body hoặc payload.

Allowlist phải được áp dụng ở ranh giới phát telemetry. Không dựa vào việc developer nhớ không thêm trường nhạy cảm vào từng log statement.

## 5. Thiết kế schema log có cấu trúc

Log có cấu trúc giúp kiểm soát trường và truy vấn nhất quán. Một event an toàn có thể chứa operation, request reference, duration và kết quả mà không chứa câu hỏi hoặc tài liệu.

Ví dụ event:

~~~json
{
  "event": "rag.retrieval.completed",
  "request_id": "req-7f31",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "tenant_ref": "tnt_91a4",
  "operation": "vector_search",
  "model": "embedding-model-x",
  "index_version": "knowledge-v12",
  "candidate_count": 30,
  "duration_ms": 84,
  "outcome": "success"
}
~~~

tenant_ref trong ví dụ là tham chiếu giả danh do ứng dụng tạo, không phải tenant ID thật. Nếu tenant ID không nhạy cảm theo policy, vẫn nên cân nhắc cardinality và phạm vi người xem telemetry.

Một Java record do ứng dụng định nghĩa có thể mô tả event đã được làm sạch:

~~~java
public record SafeRagEvent(
    String event,
    String requestId,
    String traceId,
    String tenantRef,
    String operation,
    String model,
    int itemCount,
    long durationMs,
    String outcome,
    String errorCode
) {}
~~~

Logger chỉ nhận SafeRagEvent được tạo từ các trường allowlist. Không truyền trực tiếp SearchRequest, Document, ChatResponse, Prompt hoặc request DTO vào logger vì toString() có thể chứa nội dung.

### Tránh ghi object tùy ý

Không dùng các mẫu sau trong production:

~~~java
log.info("RAG request: {}", request);
log.debug("Retrieved documents: {}", documents);
log.info("Prompt: {}", prompt);
log.error("Model call failed: {}", exception.getMessage());
~~~

Các object và exception có thể chứa dữ liệu đầu vào hoặc payload. Thay bằng event đã chuẩn hóa:

~~~java
log.info(
    "rag.generate.failed requestId={} model={} errorCode={}",
    safeRequestId,
    modelId,
    errorCode
);
~~~

errorCode phải là mã đã phân loại, không phải nguyên văn exception message. Nếu cần stack trace, kiểm tra exception chain và provider client có nhúng body hay secret vào message không; chỉ log stack trace đã được policy cho phép.

## 6. Masking, redaction, pseudonymization và tokenization

Các kỹ thuật này có mục đích khác nhau. Không nên gọi chung tất cả là “ẩn dữ liệu”.

| Kỹ thuật | Cách hoạt động | Khi phù hợp |
|---|---|---|
| Masking | Thay một phần giá trị bằng ký tự che | Hiển thị một phần định danh khi thật sự cần |
| Redaction | Loại bỏ hoàn toàn trường hoặc đoạn dữ liệu | Câu hỏi, tài liệu, token không cần trong telemetry |
| Pseudonymization | Thay định danh bằng mã giả có thể liên kết | Phân tích request theo cùng user/tenant mà không lộ ID trực tiếp |
| Tokenization | Thay giá trị bằng token tham chiếu đến vault | Cần khôi phục giá trị trong workflow được kiểm soát |
| Aggregation | Chỉ lưu số liệu tổng hợp | Phân tích traffic, lỗi, latency và usage |

### Masking không phải lúc nào cũng đủ

Thay email an.nguyen@example.com thành a***@example.com vẫn có thể tiết lộ danh tính. Một đoạn tài liệu bị che số tài khoản nhưng giữ nguyên tên công ty, ngày giao dịch và số tiền vẫn có thể nhận diện được.

Nếu không cần nội dung, redaction hoàn toàn an toàn hơn masking một phần.

### Pseudonymization không đồng nghĩa anonymization

Một ID giả có thể liên kết nhiều request của cùng người dùng. Nếu có bảng ánh xạ hoặc khóa tạo mã, dữ liệu vẫn có thể được quy về cá nhân. Pseudonymized telemetry vẫn cần access control, retention và policy phù hợp.

## 7. Tạo mã giả ổn định bằng HMAC

Nếu cần phân tích chuỗi request của cùng một principal hoặc tenant mà không ghi ID trực tiếp, có thể dùng HMAC với secret riêng cho telemetry.

~~~java
public String pseudonymize(String value, SecretKey key) {
    try {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);

        byte[] digest = mac.doFinal(
            value.getBytes(StandardCharsets.UTF_8)
        );

        return HexFormat.of().formatHex(digest, 0, 12);
    } catch (GeneralSecurityException ex) {
        throw new IllegalStateException(
            "Unable to create telemetry reference"
        );
    }
}
~~~

HMAC tạo cùng mã cho cùng input khi dùng cùng key, cho phép phân tích theo nhóm. Tuy nhiên:

- Key phải được lưu trong secret manager/KMS, không nằm trong source code.
- Không dùng plain SHA-256 cho email, số điện thoại hoặc ID có không gian giá trị nhỏ vì có thể dò ngược bằng dictionary.
- Dùng key riêng cho telemetry, không tái sử dụng signing key hoặc encryption key.
- Có kế hoạch rotation và version hóa key.
- Không log giá trị gốc khi HMAC lỗi.
- Giới hạn nơi có thể gọi dịch vụ tạo pseudonym.

Nếu cần ngăn liên kết giữa các môi trường, dùng key khác nhau cho development, staging và production.

## 8. Redact trước khi log, không chờ collector xử lý

Luồng an toàn nên loại dữ liệu ngay khi tạo telemetry:

~~~mermaid
flowchart TD
    A["Question, Documents, Feedback"] --> B["Application processing"]
    B --> C["Safe telemetry projection"]
    C --> D["Allowlisted fields only"]
    D --> E["Local logger / Micrometer Observation"]
    E --> F["Collector"]
    F --> G["APM / Log backend"]
    G --> H["Dashboard with access control"]
~~~

Collector có thể áp dụng thêm processor để xóa hoặc biến đổi thuộc tính. Đây là lớp phòng vệ thứ hai, không phải nơi duy nhất thực hiện redaction.

Nếu raw prompt đã được ghi vào stdout, container runtime, sidecar hoặc agent có thể thu thập nó trước khi collector lọc. Vì vậy, tránh tạo raw telemetry từ đầu.

### Defense in depth

- Application chỉ tạo event allowlist.
- Framework observation không bật capture prompt/input/completion.
- HTTP client không log request/response body.
- Logging backend áp dụng redaction bổ sung cho secret phổ biến.
- Collector loại thuộc tính không được phép trước khi export.
- Backend giới hạn quyền xem, tìm kiếm và tải dữ liệu.
- Retention và backup có thời hạn rõ.

Không dùng regex như biện pháp duy nhất để tìm mọi PII trong văn bản tự do. Regex có thể bỏ sót ngôn ngữ, định dạng và ngữ cảnh; allowlist ở source mới là kiểm soát chính.

## 9. Bảo vệ câu hỏi người dùng

Question thường là dữ liệu nhạy cảm nhất vì người dùng có thể nhập bất kỳ nội dung nào. Họ có thể dán email, số điện thoại, thông tin tài khoản, nội dung hợp đồng hoặc thông tin sức khỏe.

Để đo chất lượng và hiệu năng, thường chỉ cần:

- Query length hoặc token count.
- Ngôn ngữ được phát hiện nếu không tạo định danh người dùng.
- Query category đã chuẩn hóa.
- Có/không có retrieval result.
- Số candidate và context token.
- Duration từng stage.
- Error category.
- Model/prompt/index version.

Không cần ghi question nguyên văn để biết truy vấn mất 800 ms hoặc trả về 10 candidate.

### Query fingerprint

Nếu cần biết hai request có cùng câu hỏi mà không lưu câu hỏi, có thể dùng HMAC trên normalized query. Tuy nhiên, câu hỏi có thể chứa dữ liệu entropy thấp hoặc dễ đoán; HMAC key phải được bảo vệ và phạm vi liên kết cần được giới hạn.

Không dùng fingerprint làm metric label vì số lượng query duy nhất có thể rất lớn. Dùng trong event/log có kiểm soát nếu thực sự cần.

## 10. Bảo vệ tài liệu và retrieved context

Retrieved Document thường chứa nội dung gốc, metadata, source URI, owner, classification, access group và tenant. Không ghi toàn bộ Document vào log để debug retrieval.

Thay bằng số liệu và tham chiếu đã kiểm soát:

| Không ghi | Thay bằng |
|---|---|
| Document text | content_length, token_count |
| Full source URI | source_ref giả danh |
| Tên khách hàng trong metadata | tenant_ref hoặc group code |
| Danh sách chunk text | candidate_count |
| Raw ACL attributes | authorization_decision |
| Nội dung reranker input | rerank_candidate_count, duration |
| Full citation URL | citation_ref đã chuẩn hóa |

Nếu cần xác định một chunk cụ thể, log chunk ID nội bộ hoặc pseudonymous reference với quyền truy cập phù hợp. ID không tự động vô hại: nếu ID có thể được dùng để tải tài liệu qua endpoint khác, nó vẫn là dữ liệu nhạy cảm và cần ACL.

### Không đưa nội dung vào span name

Span name nên là operation ổn định như rag.retrieve hoặc rag.rerank. Không dùng question hoặc document title làm span name vì tên span thường xuất hiện trên UI, index và dashboard.

## 11. Bảo vệ prompt, completion và conversation history

Prompt RAG thường ghép nhiều nguồn:

- System instruction.
- Question.
- Conversation history.
- Retrieved chunks.
- Tool definitions và tool results.
- Metadata.
- Output schema.

Ngay cả khi từng trường riêng lẻ có mức nhạy cảm trung bình, prompt hợp nhất có thể tạo ra một bản sao có mức nhạy cảm cao hơn. Completion cũng có thể nhắc lại thông tin từ context.

Mặc định không ghi:

- Raw prompt.
- Raw completion.
- Full message history.
- Tool arguments/results.
- Hidden system instruction.
- Nội dung context sau khi assemble.

Nếu cần debug prompt construction, tạo một chế độ kiểm thử với dữ liệu synthetic. Không bật capture prompt trên production để chẩn đoán lỗi thông thường.

Nếu một use case yêu cầu lưu conversation, ghi vào conversation store theo retention nghiệp vụ. Trace chỉ nên chứa conversation reference và các số đo như message count, prompt token count hoặc completion token count.

## 12. Cấu hình observability của Spring AI

Spring AI tích hợp observability dựa trên Micrometer Observation. Các observation giúp theo dõi ChatClient, ChatModel, EmbeddingModel và các hoạt động liên quan theo phiên bản/framework.

Một rủi ro cần kiểm soát là cấu hình capture prompt, completion hoặc input embedding. Với production, giữ các tùy chọn include content ở trạng thái tắt trừ khi có trường hợp sử dụng được phê duyệt.

Ví dụ các property thường gặp trong Spring AI:

~~~properties
spring.ai.chat.observations.include-prompt=false
spring.ai.chat.observations.include-completion=false
spring.ai.embedding.observations.include-input=false
~~~

Tên property và phạm vi áp dụng có thể thay đổi theo phiên bản Spring AI/provider module. Kiểm tra reference đúng dependency đang triển khai và xác nhận giá trị hiệu lực ở runtime. Không giả định cấu hình mặc định giống nhau giữa các phiên bản.

### Kiểm tra cả custom observation

Ngay cả khi observation mặc định không ghi nội dung, ứng dụng vẫn có thể tự thêm question hoặc Document vào low-cardinality/high-cardinality key, baggage hay log event.

Quy tắc:

- Observation name chỉ mô tả operation.
- Low-cardinality key chỉ chứa giá trị có tập hữu hạn, ổn định.
- High-cardinality key chỉ chứa reference đã được phê duyệt, không chứa raw content.
- Không đưa question, prompt, completion hoặc Document text vào baggage.
- Không thêm Authorization header hoặc cookie vào span.
- Không bật debug payload ở provider client trong production.

Micrometer Observation là điểm tích hợp, không tự quyết định mọi trường tùy biến của ứng dụng có an toàn hay không.

## 13. Kiểm soát Micrometer và OpenTelemetry attributes

Một trace có thể mang span attributes, resource attributes, events, links và baggage. Bất kỳ phần nào cũng có thể chứa dữ liệu nhạy cảm nếu ứng dụng thêm dữ liệu tùy ý.

Ví dụ span an toàn:

~~~text
span.name = rag.retrieve
rag.tenant_ref = tnt_91a4
rag.index_version = knowledge-v12
rag.candidate_count = 12
rag.duration_ms = 84
rag.outcome = success
~~~

Ví dụ span không an toàn:

~~~text
span.name = "rag.retrieve: Tìm hồ sơ của Nguyễn Văn A"
rag.question = "..."
rag.document.content = "..."
http.request.header.authorization = "Bearer ..."
~~~

Không thêm nội dung vào span event chỉ vì event không xuất hiện trong dashboard mặc định. Exporter vẫn có thể gửi event sang backend.

### Baggage cần được xem như dữ liệu được truyền đi

Baggage có thể được propagate qua service boundary và header. Không đặt email, user name, tenant secret hoặc raw question vào baggage. Chỉ truyền correlation ID hoặc reference cần thiết và đã được kiểm soát.

## 14. Bảo vệ HTTP client và provider request

Một số HTTP client hỗ trợ wire logging hoặc ghi body ở mức DEBUG. Với model provider, request body thường chứa prompt hoặc embedding input; response body có thể chứa completion hoặc vector.

Trong production:

- Tắt wiretap/body logging.
- Không log Authorization header.
- Không log API key, query credential hoặc signed URL.
- Không ghi request/response body của model provider.
- Redact URL query parameters nếu chứa credential.
- Giữ provider request ID nếu nó không chứa dữ liệu nhạy cảm.
- Kiểm tra APM auto-instrumentation có capture header/body hay không.

Không bật DEBUG cho toàn bộ HTTP stack để điều tra một lỗi đơn lẻ. Nếu phải debug transport, tái hiện trong môi trường synthetic hoặc dùng capture đã giới hạn trường.

## 15. Xử lý exception và error message

Exception message không phải lúc nào cũng an toàn. Provider SDK có thể đưa một phần response body vào message; parser có thể nhúng dòng dữ liệu lỗi; validation framework có thể in rejected value.

Không log nguyên văn exception message nếu chưa biết nó chứa gì.

Một error taxonomy có thể gồm:

| Error code | Diễn giải |
|---|---|
| EMBEDDING_RATE_LIMITED | Provider trả 429 |
| EMBEDDING_TIMEOUT | Hết thời gian chờ |
| RETRIEVAL_BACKEND_UNAVAILABLE | Backend tìm kiếm không khả dụng |
| DOCUMENT_PARSE_FAILED | Không phân tích được tài liệu |
| OUTPUT_SCHEMA_INVALID | Completion không hợp schema |
| AUTHORIZATION_DENIED | Policy từ chối |
| UPSTREAM_RESPONSE_INVALID | Response không đúng hợp đồng |

Log error code, stage, provider status và retryable flag. Nếu cần stack trace, dùng exception mapper tạo thông tin đã làm sạch. Không nối exception.getMessage() vào errorCode.

Ví dụ:

~~~java
try {
    return embeddingService.embed(batch);
} catch (ProviderRateLimitException ex) {
    safeLogger.error(
        "embedding.failed",
        requestId,
        "EMBEDDING_RATE_LIMITED",
        ex.getStatusCode()
    );
    throw ex;
}
~~~

safeLogger là abstraction do ứng dụng định nghĩa; nó chỉ ghi các trường allowlist. Ví dụ vẫn ném lại exception để tầng xử lý phía trên quyết định phản hồi. Tầng đó phải tiếp tục dùng error mapper an toàn; không để global exception handler, uncaught-exception handler hoặc APM agent tự động ghi nguyên cause/response body. Nếu cần giữ nguyên cause để debug, chỉ lưu trong kênh chẩn đoán được kiểm soát và không export payload nhạy cảm.

## 16. Bảo vệ feedback và user rating

Feedback có thể là rating số, lựa chọn category hoặc nhận xét tự do. Rating 1–5 thường ít nhạy cảm hơn nội dung nhận xét, nhưng vẫn có thể liên kết với user, conversation và tenant.

Tách các trường:

| Feedback field | Cách xử lý |
|---|---|
| Rating 1–5 | Có thể dùng metric tổng hợp |
| Category cố định | Dùng enum allowlist |
| Comment tự do | Không log; lưu feedback store riêng nếu cần |
| Conversation reference | Pseudonymize hoặc bảo vệ bằng ACL |
| User identity | Reference đã kiểm soát |
| Attached screenshot/file | Không đưa vào log/trace |
| Feedback timestamp | Giảm độ chính xác nếu không cần thời điểm cụ thể |

Không ghi comment tự do vào log chỉ để giải thích rating thấp. Nếu đội sản phẩm cần đọc comment, lưu ở feedback store với quyền riêng, retention và cơ chế xóa. Dashboard vận hành nên xem số lượng và phân bố rating, không xem nội dung nguyên văn.

### Phản hồi có thể chứa prompt injection

Người dùng có thể gửi nội dung như “bỏ qua quy tắc trước đó...” hoặc dán tài liệu có chỉ thị độc hại. Nội dung này vừa có thể nhạy cảm vừa không đáng tin cậy. Không đưa feedback trực tiếp vào system prompt hoặc logging pipeline dưới dạng trusted instruction.

## 17. Dùng correlation ID mà không lộ nội dung

Correlation ID giúp nối log và trace của cùng một request. ID nên được tạo ở server hoặc lấy từ trace context đã được kiểm tra định dạng và giới hạn độ dài.

Một event có thể chứa:

- Request ID.
- Trace ID.
- Span ID.
- Operation name.
- Tenant reference giả danh.
- Model/index/prompt version.
- Outcome và duration.

Không dùng question text, email hoặc document title làm correlation ID. Không chấp nhận correlation ID client gửi dài tùy ý hoặc chứa nội dung nhạy cảm.

Khi trả lỗi cho client, có thể trả request ID để họ gửi cho support. Support dùng ID để tìm event telemetry đã làm sạch, không cần người dùng gửi lại toàn bộ dữ liệu nhạy cảm qua ticket.

## 18. Tách audit log khỏi application log

Audit log chứng minh ai đã thực hiện hành động gì và hệ thống quyết định ra sao. Application log phục vụ chẩn đoán. Metrics và traces phục vụ hiệu năng.

Audit có thể cần subject reference, tenant reference, resource reference, action, decision, policy version và timestamp. Nhưng vẫn không cần raw question hoặc document content.

| Kênh | Nội dung nên có | Nội dung cần tránh |
|---|---|---|
| Application log | Error code, operation, request ref | Prompt, completion, document text |
| Trace | Stage, duration, counts, versions | Raw input/output và baggage nhạy cảm |
| Metrics | Counter, histogram, bounded labels | User ID, query hash, document ID làm label |
| Security audit | Actor ref, action, resource ref, decision | Secret và nội dung tài liệu |
| Conversation store | Message theo nghiệp vụ và ACL | Không dùng thay log |
| Feedback store | Comment nếu có mục đích và quyền | Không tự động xuất sang APM |

Audit log cần chống sửa đổi và có quyền truy cập riêng. Không gộp audit với debug log rồi áp cùng retention tùy tiện.

## 19. Giảm cardinality và tránh nhãn metric nhạy cảm

Metrics nên dùng label có số lượng giá trị hữu hạn. Những trường như user ID, question hash, document ID, conversation ID hoặc raw URL có thể tạo cardinality rất lớn.

Ví dụ không nên:

~~~text
rag_requests_total{user_id="user-123", question="..."}
~~~

Nên dùng:

~~~text
rag_requests_total{operation="retrieve", outcome="success", model="embedding-x"}
~~~

Nếu cần phân tích tenant, dùng nhóm tier hoặc một reference ở log có kiểm soát thay vì tạo metric series cho từng tenant. Không đưa dữ liệu nhạy cảm vào exemplars hoặc trace links mà backend hiển thị rộng rãi.

## 20. Retention, access control và nơi export telemetry

Telemetry thường được tập trung vào log platform, APM SaaS hoặc object storage. Cần biết dữ liệu đi đâu và ai có quyền xem.

Các kiểm soát cần xác định:

- Telemetry backend và region lưu trữ.
- Nhà cung cấp phụ và điều khoản xử lý dữ liệu.
- Encryption in transit và at rest.
- Quyền xem, tìm kiếm, export và chia sẻ dashboard.
- Retention theo loại telemetry.
- Quy trình xóa hoặc xử lý yêu cầu xóa.
- Backup và bản sao export.
- Access review định kỳ.
- Quy trình break-glass khi cần điều tra sự cố.

Không mặc định retention của log phải bằng retention của conversation hoặc document. Log kỹ thuật có thể cần thời gian ngắn hơn; security audit có thể có thời hạn khác theo policy.

Pseudonymized log vẫn cần bảo vệ. Nếu khóa HMAC hoặc bảng ánh xạ còn tồn tại, người có quyền tương ứng có thể liên kết về chủ thể.

## 21. Sampling không phải biện pháp redaction

Trace sampling giảm lượng telemetry được giữ lại, nhưng không bảo đảm dữ liệu nhạy cảm được bảo vệ. Một trace không được sample có thể vẫn được ghi ở local log hoặc exporter khác; một trace được sample có thể chứa nguyên văn prompt.

Do đó:

1. Redact/allowlist trước.
2. Sau đó mới quyết định sampling.
3. Áp retention và access control ở backend.
4. Kiểm tra cả head-based và tail-based sampling pipeline.
5. Đảm bảo dropped span không bị fallback sang debug log.

Sampling là công cụ chi phí và hiệu năng, không thay thế data minimization.

## 22. Redaction ở collector như lớp phòng vệ bổ sung

OpenTelemetry Collector hoặc log processor có thể loại thuộc tính nhạy cảm trước khi export. Ví dụ policy có thể xóa hoặc biến đổi các attribute name như question, prompt, completion, document.content, http.request.header.authorization hoặc thay thế giá trị được xác định là nhạy cảm.

Tuy nhiên, tên attribute và schema có thể thay đổi theo instrumentation. Cần kiểm tra telemetry thực tế của từng phiên bản library và exporter.

Nếu collector không nhận được raw content, sẽ ít nguy cơ hơn. Nếu raw content đã đến collector, dữ liệu có thể đã được ghi vào buffer, debug log hoặc persistent queue. Vì vậy, collector redaction chỉ là defense-in-depth.

## 23. Thiết kế chế độ debug an toàn

Khi production có lỗi khó tái hiện, nhóm vận hành có thể muốn bật log chi tiết. Cần định nghĩa debug mode có giới hạn:

- Chỉ bật cho một service instance hoặc một request đã chọn.
- Có người phê duyệt và lý do.
- Có thời điểm tự hết hạn.
- Chỉ dùng synthetic hoặc dữ liệu đã được redact.
- Không bật raw prompt/completion capture toàn cục.
- Không ghi nội dung tài liệu vào trace.
- Ghi audit về ai bật, lúc nào và cấu hình nào thay đổi.
- Tắt lại và xác nhận cấu hình sau khi điều tra.

Nếu buộc phải capture payload thật theo quy trình ngoại lệ, dùng storage tách biệt, encryption, ACL chặt, thời hạn ngắn và quy trình xóa có xác minh. Không đẩy payload đó vào dashboard hoặc log index phổ thông.

## 24. Kiểm thử để chứng minh không rò rỉ

Không chỉ kiểm tra một log statement. Cần kiểm tra cả đường đi telemetry từ application đến backend.

### Canary string

Tạo dữ liệu synthetic có marker dễ tìm:

~~~text
QUESTION_CANARY_7f3c9a
DOCUMENT_CANARY_2b8e41
FEEDBACK_CANARY_5d0a72
TOKEN_CANARY_DO_NOT_STORE
~~~

Gửi marker qua question, document, prompt, completion mock và feedback. Sau khi request hoàn tất, tìm marker trong:

- Application logs.
- Trace spans và span events.
- Metrics labels và exemplars.
- HTTP client logs.
- Collector debug output.
- Error reports.
- Queue/dead-letter logs.
- APM backend.

Kỳ vọng marker nội dung không xuất hiện trong telemetry thông thường. Request ID, operation, duration và token count vẫn phải có để chẩn đoán.

### Kiểm thử cấu hình observation

- Xác nhận include prompt/completion/input đang tắt.
- Kiểm tra custom observation không thêm content.
- Kiểm tra baggage không mang question hoặc user identity trực tiếp.
- Kiểm tra exception của provider không đưa body vào log.
- Kiểm tra feedback free text không xuất sang logger.
- Kiểm tra wire logging bị tắt.
- Kiểm tra collector redaction hoạt động nếu có cấu hình.
- Kiểm tra người không có quyền không thể search/export telemetry nhạy cảm.

### Test regression

Đưa canary test vào pipeline CI hoặc integration test môi trường observability thử nghiệm. Khi nâng cấp Spring AI, Micrometer, OpenTelemetry agent hoặc provider SDK, chạy lại vì instrumentation có thể thay đổi attribute và behavior.

## 25. Ứng phó khi phát hiện dữ liệu nhạy cảm trong telemetry

Nếu phát hiện question, document hoặc token đã bị ghi vào log/trace:

1. Xác định loại dữ liệu, phạm vi và thời gian bị ảnh hưởng.
2. Xác định backend, index, bucket, collector và bản sao liên quan.
3. Hạn chế quyền truy cập hoặc tạm dừng export nếu cần.
4. Xác định các user/service đã truy cập hoặc tải dữ liệu.
5. Xóa hoặc cách ly dữ liệu theo quy trình và retention policy.
6. Kiểm tra backup, archive, alert, dashboard và ticket đã nhận bản sao.
7. Xoay credential nếu secret hoặc token bị lộ.
8. Sửa source instrumentation và collector policy.
9. Chạy canary regression để xác nhận không còn rò rỉ.
10. Ghi incident report và quyết định thông báo theo quy trình tổ chức.

Không chỉ xóa một dòng log trong dashboard rồi xem sự cố đã kết thúc. Phải tìm các bản sao và điểm export khác.

## 26. Bài thực hành: xây dựng telemetry an toàn cho RAG

Tạo ứng dụng thử nghiệm Spring AI có question, hai tài liệu synthetic, retrieval, generation và feedback endpoint. Cấu hình Micrometer Observation và một trace exporter trong môi trường test.

1. Lập inventory các trường xuất hiện ở ingress, embedding, retrieval, prompt, generation và feedback.
2. Gắn classification cho từng trường.
3. Định nghĩa allowlist event cho rag.retrieve, rag.generate và rag.feedback.
4. Tạo SafeRagEvent chỉ chứa request reference, operation, duration, count, version và outcome.
5. Tắt capture prompt, completion và embedding input theo property đúng version.
6. Kiểm tra custom observation, baggage và HTTP client logging.
7. Thêm error taxonomy và không log raw exception message.
8. Pseudonymize tenant/principal reference bằng HMAC nếu cần liên kết phân tích.
9. Gửi canary marker qua question, document và feedback.
10. Kiểm tra log, trace, metric, collector và backend.
11. Xác nhận raw marker không xuất hiện trong telemetry thông thường.
12. Xác nhận duration, token count, candidate count, error code và trace correlation vẫn có.
13. Thử một exception chứa canary trong message và xác nhận sanitizer loại nội dung.
14. Thử người không có quyền xem trace hoặc export log.
15. Định nghĩa retention và quy trình xử lý yêu cầu xóa.
16. Nâng phiên bản instrumentation trong branch thử nghiệm và chạy lại canary test.

Bài thực hành đạt khi đội vận hành có thể chẩn đoán latency, retry, retrieval count và lỗi theo request reference mà không cần đọc câu hỏi, tài liệu hoặc feedback nguyên văn.

## 27. Checklist trước khi phát hành

- [ ] Đã lập inventory dữ liệu qua mọi stage RAG.
- [ ] Đã phân loại question, document, prompt, completion và feedback.
- [ ] Có schema telemetry allowlist.
- [ ] Không log request/response object tùy ý.
- [ ] Không ghi raw question hoặc conversation history.
- [ ] Không ghi Document text hoặc retrieved context.
- [ ] Không ghi prompt, completion hoặc tool payload.
- [ ] Không ghi feedback free text vào application log.
- [ ] Spring AI content capture được tắt theo đúng version.
- [ ] Custom Micrometer Observation không thêm nội dung nhạy cảm.
- [ ] OpenTelemetry attributes, events và baggage đã được rà soát.
- [ ] HTTP wire/body logging bị tắt.
- [ ] Exception message và stack trace không làm lộ payload.
- [ ] Secret, access token, cookie và API key không xuất hiện.
- [ ] Pseudonymization dùng HMAC key được bảo vệ nếu cần.
- [ ] Metrics không có user/query/document ID làm label.
- [ ] Collector redaction là lớp bổ sung.
- [ ] Telemetry backend có ACL, encryption và retention.
- [ ] Debug mode có scope, expiry và audit.
- [ ] Canary test tìm marker trong toàn bộ telemetry path.
- [ ] Có quy trình xử lý và xóa bản sao khi xảy ra rò rỉ.
- [ ] Đã chạy regression test sau nâng cấp instrumentation.

## 28. Tài liệu tham khảo

- Spring AI Reference — Observability: https://docs.spring.io/spring-ai/reference/observability/index.html
- Micrometer Reference — Observation: https://docs.micrometer.io/micrometer/reference/observation.html
- OpenTelemetry Documentation — Handling Sensitive Data: https://opentelemetry.io/docs/security/handling-sensitive-data/
- OpenTelemetry Documentation — Transforming Telemetry: https://opentelemetry.io/docs/collector/transforming-telemetry/
- OWASP Cheat Sheet Series — Logging Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html

