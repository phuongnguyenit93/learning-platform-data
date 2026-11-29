# Kiểm tra prompt cuối mà không ghi lộ nội dung nhạy cảm

Trong ứng dụng Spring AI RAG, prompt gửi đến mô hình thường chứa câu hỏi người dùng, chỉ dẫn hệ thống và các đoạn tài liệu được truy xuất. Những thành phần này có thể mang dữ liệu cá nhân, thông tin khách hàng, mã nguồn nội bộ, bí mật vận hành hoặc nội dung chỉ một nhóm người được phép xem. Khi cần điều tra vì sao mô hình trả lời sai, nhóm phát triển thường muốn xem prompt cuối cùng. Ghi nguyên prompt vào log hoặc trace có thể biến công cụ chẩn đoán thành một kênh rò rỉ dữ liệu.

Mục tiêu của việc kiểm tra prompt an toàn là xác minh cấu trúc, nguồn ngữ cảnh, phiên bản template, giới hạn token và các điều kiện bảo mật mà không lưu nội dung nhạy cảm ở dạng đọc được. Có thể kiểm tra đầy đủ nội dung trong unit test với dữ liệu tổng hợp, còn môi trường chạy thật nên ưu tiên metadata, số liệu và dấu vết đã được giảm thiểu hoặc che theo chính sách.

## 1. Prompt cuối hình thành ở đâu?

Trong Spring AI, nội dung ban đầu từ `ChatClient` có thể tiếp tục được thay đổi bởi advisor. Với RAG, advisor có thể viết lại query, truy xuất `Document`, bổ sung context, thêm chỉ dẫn hoặc thay đổi message trước khi gọi `ChatModel`. Vì vậy, nội dung người dùng truyền vào `.user(...)` chưa chắc là prompt cuối cùng mà provider nhận được.

```mermaid
flowchart LR
    A[User request] --> B[ChatClient prompt]
    B --> C[Advisor chain]
    C --> D[Query transformation]
    D --> E[Document retrieval]
    E --> F[Context augmentation]
    F --> G[Prompt cuối]
    G --> H[ChatModel / provider]
    H --> I[Response]
```

Để kiểm tra prompt thực sự được gửi đi, cần quan sát ở ranh giới cuối cùng trước lời gọi mô hình, sau khi các advisor đã hoàn tất. Quan sát quá sớm chỉ cho biết prompt đầu vào; quan sát quá muộn ở tầng HTTP có thể làm lộ payload đã serialize cùng header hoặc thông tin xác thực.

Trong kiểm thử, có thể thay `ChatModel` bằng mock hoặc fake để bắt `Prompt` mà `ChatClient` chuyển đến model. Trong runtime, nếu cần instrumentation riêng, đặt một decorator ở ranh giới `ChatModel` cuối cùng hoặc dùng observation của Spring AI. Không tạo một advisor quan sát ở vị trí tùy ý rồi mặc định nó nhìn thấy toàn bộ thay đổi của các advisor chạy sau.

## 2. Xác định loại dữ liệu nhạy cảm trong prompt

Một prompt RAG có thể chứa nhiều loại dữ liệu khác nhau. Cần phân loại trước khi quyết định trường nào được ghi nhận.

| Thành phần | Dữ liệu có thể xuất hiện | Cách xử lý khi quan sát |
|---|---|---|
| System message | Chỉ dẫn nội bộ, chính sách, cấu trúc prompt hoặc bí quyết sản phẩm | Ghi template ID/version; không ghi nguyên văn nếu chưa được phép |
| User message | Câu hỏi, tên, email, mã đơn hàng, thông tin tài khoản | Ghi độ dài, loại request và trace ID; che hoặc loại nội dung |
| Retrieved context | Tài liệu nội bộ, hợp đồng, hồ sơ khách hàng, mã nguồn | Ghi số lượng, ID nguồn đã giả danh, version và điểm retrieval; không ghi text |
| Tool call | Tên công cụ, tham số, kết quả từ hệ thống ngoài | Cho phép danh sách tên tool; lọc tham số và output theo schema |
| Multimodal content | Ảnh, âm thanh, tệp đính kèm hoặc payload tham chiếu | Ghi loại MIME, kích thước và số lượng; không ghi base64 hoặc nội dung nhị phân |
| Model response | Câu trả lời có thể lặp lại dữ liệu nhạy cảm từ context | Áp dụng chính sách dữ liệu cho response giống prompt; không mặc định response là an toàn |

Phân loại cả dữ liệu do người dùng gửi và dữ liệu được lấy từ kho tri thức. Một tài liệu nội bộ vẫn là dữ liệu nhạy cảm dù nó đã được embedding và truy xuất thành công. Việc mô hình cần đọc nội dung để trả lời không đồng nghĩa log, trace hoặc dashboard cũng cần lưu nội dung đó.

## 3. Tách kiểm tra prompt khỏi việc ghi nội dung prompt

Có ba mục đích thường bị trộn lẫn:

1. **Kiểm thử cấu trúc:** xác nhận message role, template, placeholder, thứ tự tài liệu, source reference và giới hạn token.
2. **Quan sát vận hành:** biết request đi qua mô hình nào, có bao nhiêu message và tài liệu, mất bao lâu, dùng bao nhiêu token, có lỗi hoặc fallback không.
3. **Lưu nội dung để điều tra:** giữ prompt hoặc một phần nội dung có thể đọc lại nhằm phân tích trường hợp cụ thể.

Hai mục đích đầu thường có thể đáp ứng bằng fixture tổng hợp và metadata. Mục đích thứ ba cần chính sách riêng: mục đích sử dụng, phân loại dữ liệu, quyền truy cập, thời hạn lưu, mã hóa, kiểm toán truy cập và quy trình xóa. Không bật ghi toàn bộ prompt chỉ vì một dashboard đang thiếu thông tin.

Một sự kiện quan sát an toàn có thể chứa:

| Trường | Ví dụ | Tác dụng |
|---|---|---|
| `trace_id` | ID trace của request | Nối các span trong một lần xử lý |
| `prompt_template_id` | `rag-answer-v4` | Xác định template đã dùng |
| `prompt_template_version` | `4.2.1` | So sánh các lần thay đổi prompt |
| `model_provider`, `model_id` | Tên provider và model | Xác định cấu hình generation |
| `message_count` | `4` | Kiểm tra số message |
| `role_counts` | `system=1,user=1,tool=2` | Kiểm tra cấu trúc vai trò |
| `retrieved_document_count` | `5` | Biết có bao nhiêu tài liệu được đưa vào context |
| `source_refs` | ID tài liệu đã giả danh | Truy nguyên nguồn mà không lưu nội dung |
| `estimated_input_tokens` | `2,450` | Theo dõi ngân sách prompt |
| `prompt_bytes` | `11,820` | Theo dõi kích thước payload gần đúng |
| `redaction_status` | `APPLIED` | Xác nhận bước lọc dữ liệu đã chạy |
| `duration_ms` | `840` | Theo dõi độ trễ |

Các trường này thường đủ để xác định prompt có thiếu context, sai template, quá dài hoặc dùng nhầm model mà không cần ghi lại câu hỏi hay toàn bộ tài liệu.

## 4. Kiểm tra cấu trúc bằng Prompt trong unit test

Trong unit test, dùng dữ liệu giả lập và bắt `Prompt` ở lời gọi `ChatModel`. Có thể xác minh role, số message, nội dung fixture, nhãn nguồn và các chỉ dẫn bắt buộc. Vì dữ liệu là tổng hợp, test có thể kiểm tra nội dung chi tiết mà không làm lộ dữ liệu production.

Ví dụ khung kiểm thử với Mockito:

```java
@Test
void finalPromptContainsQuestionAndRetrievedEvidence() {
    ArgumentCaptor<Prompt> promptCaptor =
        ArgumentCaptor.forClass(Prompt.class);

    // chatClient đã được cấu hình với ChatModel mock và RAG advisor.
    // Stub ChatModel.call(Prompt) để trả về ChatResponse giả lập.
    chatClient.prompt()
        .user("Điều kiện triển khai là gì?")
        .call()
        .content();

    verify(chatModel).call(promptCaptor.capture());
    Prompt finalPrompt = promptCaptor.getValue();

    assertThat(finalPrompt.getInstructions())
        .anySatisfy(message ->
            assertThat(message.getText())
                .contains("Điều kiện triển khai là gì?"));
    assertThat(finalPrompt.getInstructions())
        .anySatisfy(message ->
            assertThat(message.getText())
                .contains("Readiness probe phải thành công"));
}
```

Đây là khung minh họa; test cần cấu hình mock `ChatModel` trả về `ChatResponse` hợp lệ theo phiên bản Spring AI đang dùng và cấu hình retriever trả fixture xác định. Tùy loại `ChatClient` và advisor, message có thể được biểu diễn thành system, user hoặc tool message; vì vậy nên kiểm tra role cùng nội dung ở đúng message thay vì giả định toàn bộ prompt nằm trong một chuỗi.

Các assertion hữu ích khác:

- Có đúng system instruction và phiên bản template mong đợi.
- Câu hỏi đã được rewrite hoặc compress theo quy tắc đã kiểm thử.
- Context chứa đúng source reference của fixture và không chứa tài liệu ngoài scope.
- Nội dung được giữ nguyên với code block, bảng hoặc identifier quan trọng.
- Tổng token ước tính nằm trong ngân sách đã định.
- Khi retrieval rỗng, prompt tuân theo chính sách empty context.

Unit test không nên in `finalPrompt` ra console khi thất bại. Assertion message cũng cần tránh hiển thị toàn bộ actual value nếu fixture có thể chứa dữ liệu nhạy cảm trong các môi trường dùng chung.

## 5. Dùng dữ liệu canary để phát hiện rò rỉ

Một cách kiểm tra pipeline redaction là thêm các giá trị giả có thể nhận diện, gọi luồng RAG, rồi xác nhận chúng không xuất hiện trong log, trace hoặc sự kiện audit.

Ví dụ fixture có các chuỗi giả:

```text
CANARY_EMAIL=qa-user-482@example.test
CANARY_TOKEN=TEST_ONLY_SECRET_7f31a9
CANARY_ACCOUNT=ACCOUNT-TEST-00482
```

Test có thể kiểm tra:

1. Nội dung canary xuất hiện trong fixture đầu vào và prompt gửi model nếu đó là hành vi nghiệp vụ cần thiết.
2. Bản ghi audit chỉ có trường đã cho phép hoặc giá trị đã che.
3. Log ứng dụng, trace exporter và mock HTTP recorder không chứa chuỗi canary nguyên văn.
4. Exception và log ở nhánh lỗi cũng không chứa payload request.
5. Việc redaction không làm thay đổi prompt thực tế gửi đến model nếu mục đích chỉ là che dữ liệu trong log.

Canary phải là dữ liệu tổng hợp, không dùng email, token hoặc mã tài khoản thật. Nên đặt các giá trị giả ở nhiều vị trí: user message, retrieved document, tool argument và response để kiểm tra tất cả đường đi.

## 6. Redaction an toàn trước khi tạo log hoặc trace

Nếu cần giữ một phần nội dung để điều tra, hãy tạo một bản chiếu dành riêng cho quan sát (*safe projection*) rồi mới serialize. Không sửa trực tiếp `Prompt` đang được gửi đến model chỉ để che log; điều đó sẽ thay đổi hành vi của ứng dụng.

Quy trình nên là:

1. Chọn các trường được phép ghi theo allowlist.
2. Lấy bản sao hoặc cấu trúc quan sát từ `Prompt`, không giữ tham chiếu có thể bị sửa.
3. Áp dụng bộ phân loại và redactor cho trường văn bản được cho phép.
4. Loại bỏ trường không cần thiết, đặc biệt là secret, nội dung tài liệu và tool arguments.
5. Kiểm tra kích thước, schema và trạng thái redaction.
6. Chỉ sau đó mới gửi sự kiện tới log, tracing hoặc audit storage.

Ưu tiên allowlist: chỉ ghi các trường đã được phê duyệt. Denylist dựa trên một số tên như `password`, `token` hoặc `email` dễ bỏ sót dữ liệu nhạy cảm được đặt tên khác hoặc nằm trong văn bản tự do.

Ví dụ một sự kiện an toàn được tạo từ prompt:

```java
record SafePromptEvent(
    String traceId,
    String templateId,
    String modelId,
    int messageCount,
    Map<String, Integer> roleCounts,
    int retrievedDocumentCount,
    List<String> sourceRefs,
    Integer estimatedInputTokens,
    int promptCharacterCount,
    String redactionStatus
) {}
```

Sự kiện này không có trường `promptText`, `messageContent` hoặc `documentText`. Nếu cần kiểm tra nội dung, hãy dùng fixture trong test hoặc quy trình điều tra riêng đã được phê duyệt. Tránh đưa nội dung đã che một phần vào metric label vì label thường được lưu lâu, lập chỉ mục rộng và có thể tạo cardinality rất cao.

### Không phụ thuộc regex đơn lẻ

Regex hữu ích để phát hiện mẫu rõ ràng như email hoặc một số định dạng token, nhưng không đủ để nhận diện mọi dữ liệu cá nhân hoặc bí mật. Secret có thể xuất hiện trong URL, JSON lồng nhau, code block, câu tự nhiên hoặc trường metadata. Nên kết hợp schema-aware redaction, secret scanner và DLP/classifier phù hợp với loại dữ liệu của tổ chức.

Nếu phải giữ một phần nội dung, thay bằng placeholder có kiểu như `[REDACTED_EMAIL]` hoặc `[REDACTED_SECRET]`. Không ghi lại giá trị gốc trong exception hoặc trường debug. Với dữ liệu có thể đoán được từ không gian giá trị nhỏ, hash thường không ẩn danh; nếu cần nhận diện cùng một giá trị qua nhiều sự kiện, cân nhắc HMAC với khóa được quản lý và luân chuyển, đồng thời coi kết quả vẫn là dữ liệu có thể liên kết.

## 7. Quan sát bằng Spring AI và Micrometer

Spring AI tích hợp observability qua Micrometer Observation để ghi nhận hoạt động của `ChatClient`, `ChatModel`, embedding model và vector store. Những observation này giúp theo dõi số lần gọi, thời gian, model và token usage mà không cần tự ghi prompt thô.

Khi cấu hình tracing và metrics:

- Dùng trace/span ID để nối bước retrieval, augmentation và chat model.
- Theo dõi model/provider, thời gian xử lý, trạng thái lỗi và token usage nếu provider trả về.
- Chỉ bật các tùy chọn đưa prompt, completion, query hoặc document content vào observation khi đã có phê duyệt dữ liệu rõ ràng.
- Kiểm tra mặc định của đúng phiên bản Spring AI; không giả định mọi release có cùng tên property hoặc cùng mặc định.
- Xem xét cả exporter, collector và backend vì một trường đã được tạo ở ứng dụng có thể tiếp tục được lưu ở hệ thống quan sát bên ngoài.

Một số release Spring AI có tùy chọn include prompt/completion hoặc nội dung query/document trong observation. Hãy xác minh tên cấu hình và phạm vi tác động theo tài liệu release đang dùng trước khi bật hoặc tắt. Việc tắt nội dung trong một observation không tự động tắt HTTP wire logging, log của SDK provider, debug log của proxy hoặc log do ứng dụng tự viết.

### Phân biệt metrics, traces và audit

| Kênh | Nên lưu | Tránh lưu |
|---|---|---|
| Metrics | Số request, latency, token, lỗi, số document, tỷ lệ empty context | Prompt text, user ID trực tiếp, source text hoặc label có cardinality cao |
| Traces | Trace ID, model, template version, bước xử lý, số lượng và trạng thái | Toàn bộ message, tài liệu, tool arguments hoặc payload ảnh |
| Application logs | Sự kiện có cấu trúc, mã lỗi, request ID, trạng thái redaction | Request/response body và exception chứa payload nhạy cảm |
| Audit store | Ai thực hiện hành động nào, khi nào, trên resource nào, kết quả ra sao | Nội dung prompt nếu không cần cho mục đích audit |
| Test artifacts | Fixture tổng hợp và snapshot đã được kiểm soát | Prompt hoặc response production chưa được phê duyệt |

Metrics nên dùng label có tập giá trị nhỏ như `provider`, `model_family`, `operation` và `status`. Không dùng prompt hash, user ID, document ID hoặc câu hỏi làm metric label; các giá trị này có thể tạo hàng triệu time series.

## 8. Kiểm tra ở ranh giới ChatModel cuối cùng

Khi cần xác minh đúng prompt mà model nhận, có thể dùng một `ChatModel` decorator ở phía ngoài cùng. Decorator nhận `Prompt`, tạo sự kiện metadata an toàn rồi chuyển nguyên prompt cho delegate. Mã dưới đây là skeleton kiến trúc; chữ ký và các phương thức cần delegate phải được điều chỉnh theo interface của phiên bản Spring AI đang dùng.

```java
final class ObservedChatModel implements ChatModel {

    private final ChatModel delegate;
    private final SafePromptAudit audit;

    ObservedChatModel(ChatModel delegate, SafePromptAudit audit) {
        this.delegate = delegate;
        this.audit = audit;
    }

    @Override
    public ChatResponse call(Prompt prompt) {
        audit.record(prompt);
        return delegate.call(prompt);
    }

    @Override
    public Flux<ChatResponse> stream(Prompt prompt) {
        audit.record(prompt);
        return delegate.stream(prompt);
    }
}
```

`SafePromptAudit` chỉ nên trích xuất metadata đã được allowlist. Không gọi `prompt.toString()`, không lưu `Message.getText()` và không serialize toàn bộ object. Với streaming, chỉ ghi một sự kiện khi request bắt đầu; không ghi lại từng token hoặc chunk response trừ khi có mục đích và chính sách riêng.

Decorator phải được đặt đúng vị trí trong dependency graph: advisor chain sử dụng decorator như model cuối cùng, còn decorator delegate đến provider model thật. Nếu đặt instrumentation ở model bên trong trước một lớp wrapper hoặc adapter khác, cần xác minh prompt đã ở dạng cuối cùng. Cũng cần bảo đảm không tạo vòng lặp khi decorator được dùng trong chính một client phụ dành cho query transformation.

Nếu không cần decorator, có thể dùng observation hooks hoặc instrumentation sẵn có. Dù chọn cách nào, nguyên tắc vẫn là quan sát sau khi prompt được hình thành và chỉ xuất bản safe projection.

## 9. Không để log HTTP hoặc SDK làm lộ payload

Ngay cả khi ứng dụng không log prompt, payload vẫn có thể bị ghi ở tầng HTTP client, SDK, reverse proxy hoặc API gateway. Một cấu hình debug wire log có thể ghi request body gồm system prompt, user content, retrieved context, tool call và response.

Trước khi triển khai, kiểm tra:

- HTTP client không bật logging body ở production.
- SDK provider không bật chế độ debug ghi request/response payload.
- Reverse proxy, gateway và service mesh không ghi body hoặc header chứa credential.
- Exception handler không gắn toàn bộ request object vào message hoặc structured field.
- Retry middleware không log lại payload mỗi lần thử.
- APM agent không tự động capture body hoặc local variable nhạy cảm.
- Crash dump và heap dump được bảo vệ vì prompt có thể còn trong bộ nhớ.

API key, bearer token và credential phải được che hoặc loại bỏ khỏi header logs. Nếu provider trả error message có chứa một phần request, cần lọc trước khi ghi log. Không cho rằng việc tắt log trong Spring AI đồng nghĩa các tầng mạng khác cũng đã an toàn.

## 10. Giữ khả năng điều tra bằng metadata và fingerprint

Khi không lưu prompt thô, nhóm vẫn có thể điều tra nhiều lỗi bằng metadata có cấu trúc:

- `prompt_template_id` và version để biết prompt nào đã chạy.
- `retrieval_policy_version` để biết filter và `topK` nào được dùng.
- Danh sách source reference đã giả danh cùng version để xác định tài liệu nào được chọn.
- Số message theo role, số document, số token và kích thước context.
- Model/provider, tham số generation và trạng thái provider.
- Kết quả redaction, fallback, validation và citation verification.

Nếu cần phát hiện hai prompt có cùng cấu trúc mà không lưu nội dung, có thể tạo fingerprint bằng HMAC trên biểu diễn đã canonicalize. Không dùng hash thuần cho prompt có nội dung dễ đoán: kẻ có log có thể thử từ điển câu hỏi để suy ra nội dung. HMAC cần khóa được quản lý ngoài log, có phân quyền và kế hoạch luân chuyển. Fingerprint vẫn là dữ liệu có thể liên kết giữa các sự kiện, nên chỉ giữ khi có nhu cầu thực tế.

Không đưa fingerprint hoặc source reference vào metric label. Có thể lưu chúng trong trace hoặc audit record có quyền truy cập hạn chế, tùy chính sách retention.

## 11. Chính sách lưu giữ và truy cập dữ liệu quan sát

Observability data thường được sao chép sang nhiều hệ thống: agent trên ứng dụng, collector, backend tracing, dashboard, hệ thống cảnh báo và kho lưu trữ dài hạn. Chính sách cần bao phủ toàn bộ chuỗi đó.

Một chính sách thực tế nên quy định:

1. **Mục đích:** dữ liệu nào cần cho vận hành, bảo mật, kiểm toán hoặc đánh giá chất lượng.
2. **Phân loại:** trường nào là công khai, nội bộ, bí mật hoặc dữ liệu cá nhân.
3. **Tối thiểu hóa:** chỉ thu thập trường cần thiết để trả lời câu hỏi vận hành.
4. **Quyền truy cập:** ai được xem trace, audit record và dữ liệu đã che.
5. **Retention:** thời hạn lưu theo loại dữ liệu và yêu cầu tổ chức.
6. **Mã hóa:** bảo vệ dữ liệu khi truyền và khi lưu.
7. **Xóa:** đồng bộ yêu cầu xóa qua collector, backend và bản sao lưu theo chính sách.
8. **Kiểm toán:** ghi nhận ai truy cập hoặc xuất dữ liệu quan sát nhạy cảm.

Không dùng một thời hạn retention chung cho mọi loại dữ liệu. Metrics tổng hợp có thể cần thời gian dài hơn prompt debug; audit event có thể có yêu cầu lưu khác với trace kỹ thuật. Nếu tổ chức cho phép lưu một phần nội dung đã che, cần quy định rõ ai phê duyệt, phạm vi request, thời gian mở quyền và cách xóa sau điều tra.

## 12. Kiểm thử redaction trên toàn đường đi

Kiểm thử redaction chỉ ở một helper chưa đủ. Nội dung có thể rò rỉ qua một logger khác, một exporter khác hoặc nhánh lỗi chưa được test.

| Kịch bản | Điều cần xác minh |
|---|---|
| Request thành công | Log và trace chỉ có trường allowlist |
| Retriever trả tài liệu chứa canary secret | Source text không xuất hiện trong observation |
| Tool call có token giả | Tool arguments được che hoặc loại bỏ |
| Model timeout | Exception không chứa prompt hoặc HTTP body |
| Retry provider | Mỗi lần thử không ghi lại payload thô |
| Streaming response | Không log từng token hoặc nội dung chunk |
| Redactor lỗi | Hệ thống fail closed: bỏ sự kiện nội dung, vẫn ghi trạng thái lỗi an toàn |
| Exporter lỗi | Fallback logger không in object prompt hoặc request |
| Metric scrape | Không có label chứa prompt, email, ID người dùng hoặc source text |
| Trace export | Không có attribute hoặc event chứa nội dung nhạy cảm |

Đối với đường đi nhạy cảm, nếu redaction thất bại thì nên bỏ phần nội dung khỏi sự kiện thay vì gửi bản chưa xử lý. Có thể vẫn ghi `redaction_status=FAILED` và mã lỗi không chứa dữ liệu. Với telemetry không bắt buộc, có thể bỏ sự kiện và tăng một metric lỗi an toàn để tránh làm gián đoạn request nghiệp vụ; nếu audit là yêu cầu bắt buộc, áp dụng chính sách fail-closed đã được thiết kế cho nghiệp vụ đó. Không để lỗi của công cụ che dữ liệu trở thành lý do ghi nguyên prompt để debug.

## 13. Ví dụ quy trình safe prompt inspection

Một quy trình triển khai có thể được tổ chức như sau:

```mermaid
flowchart TD
    A[Prompt sau advisor chain] --> B[ChatModel boundary]
    B --> C[SafePromptSnapshot]
    C --> D[Allowlist metadata]
    D --> E[Redaction và validation]
    E --> F{Hợp lệ?}
    F -->|Có| G[Metrics / Trace / Audit]
    F -->|Không| H[Chỉ ghi trạng thái redaction lỗi]
    B --> I[Provider ChatModel]
```

Pseudocode cho lớp audit:

```java
public final class SafePromptAudit {

    private final PromptEventSink sink;
    private final PromptMetadataExtractor extractor;

    public void record(Prompt prompt) {
        try {
            SafePromptEvent event = extractor.extractAllowedFields(prompt);
            sink.publish(event);
        }
        catch (RuntimeException ex) {
            sink.publish(PromptAuditFailure.safeEvent(
                "PROMPT_METADATA_EXTRACTION_FAILED"
            ));
        }
    }
}
```

`PromptMetadataExtractor` phải không trả text message, document body, tool arguments hoặc multimodal payload. `PromptEventSink` nên nhận một kiểu dữ liệu đã được định nghĩa rõ thay vì `Object` tùy ý. Trong code production, cần tránh bắt lỗi rồi ghi `ex.getMessage()` nếu message có thể chứa nội dung request; chỉ ghi mã lỗi đã kiểm soát và correlation ID.

Luồng thực tế gửi nguyên `Prompt` cho model; `SafePromptAudit` chỉ nhận một bản chiếu metadata. Nếu tổ chức cần redaction nội dung trước khi gửi provider, đó là một bước xử lý dữ liệu riêng trong pipeline, phải được kiểm thử về tác động lên ý nghĩa và không được nhầm với redaction chỉ dành cho log.

## 14. Các lỗi thường gặp

| Biểu hiện | Nguyên nhân | Cách xử lý |
|---|---|---|
| Log có câu hỏi và tài liệu truy xuất | Ghi `Prompt.toString()` hoặc `Message.getText()` | Thay bằng safe projection chỉ gồm metadata allowlist |
| Trace chứa prompt dù application log đã sạch | Observation include content hoặc exporter tự capture | Kiểm tra cấu hình Spring AI, Micrometer và backend exporter |
| HTTP debug log lộ request body | Wire logging hoặc SDK debug được bật | Tắt body logging và lọc header/payload ở tầng mạng |
| Redaction bỏ sót secret trong JSON hoặc code | Chỉ dùng regex trên chuỗi phẳng | Dùng schema-aware redaction, secret scanner và fixture canary |
| Metric cardinality tăng đột biến | Dùng user ID, document ID hoặc prompt hash làm label | Chuyển dữ liệu định danh sang trace/audit có kiểm soát |
| Không xác định được prompt version | Chỉ lưu model ID mà không lưu template version | Gắn template ID/version và retrieval policy version |
| Test thất bại in nguyên prompt | Assertion hoặc test logger hiển thị actual value | Dùng fixture tổng hợp và assertion message không chứa payload |
| Prompt thực tế khác prompt đã quan sát | Instrumentation đặt trước advisor cuối | Quan sát tại ranh giới ChatModel sau advisor chain |
| Redactor lỗi nhưng payload vẫn được gửi log | Fail-open khi xử lý sự kiện | Fail closed đối với nội dung; chỉ ghi mã lỗi an toàn |

## 15. Quy trình áp dụng trong ứng dụng Spring AI RAG

Trước tiên, lập danh sách dữ liệu có thể xuất hiện trong system message, user message, context, tool call và response. Xác định mục đích quan sát và trường metadata tối thiểu cần có. Sau đó gắn template ID/version và retrieval policy version để mỗi request có thể được giải thích mà không cần lưu prompt thô.

Trong test, dùng mock `ChatModel` để bắt prompt sau advisor chain, kiểm tra role, template, bằng chứng, filter và token budget bằng fixture tổng hợp. Bổ sung canary test để quét log, trace, exporter và nhánh lỗi. Trong runtime, dùng Micrometer Observation hoặc decorator ở ranh giới model để ghi safe projection; tắt mọi cơ chế wire logging hoặc SDK debug có thể ghi payload.

Cuối cùng, kiểm tra retention và quyền truy cập ở toàn bộ hệ thống quan sát. Chỉ mở quy trình lưu nội dung prompt khi có nhu cầu điều tra cụ thể, dữ liệu đã được phân loại và có cơ chế phê duyệt, che, mã hóa, kiểm toán cùng thời hạn xóa. Cách làm này vẫn cho phép nhóm hiểu prompt cuối được cấu thành như thế nào, đồng thời giảm nguy cơ biến log và trace thành bản sao của kho dữ liệu nhạy cảm.

## Tài liệu tham khảo

- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring AI Reference — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI API — ChatModel](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/model/ChatModel.html)
- [Micrometer Observation Documentation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [OpenTelemetry — Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/)
