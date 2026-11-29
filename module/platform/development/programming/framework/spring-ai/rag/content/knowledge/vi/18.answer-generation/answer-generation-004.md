# Trả lời có cấu trúc và kiểm tra schema kết quả

Một mô hình ngôn ngữ thường trả lời bằng văn bản tự do. Cách đó phù hợp khi người dùng chỉ cần đọc câu trả lời, nhưng gây khó khăn khi ứng dụng phải lấy một trường cụ thể, hiển thị danh sách nguồn, định tuyến quy trình hoặc lưu kết quả vào hệ thống nghiệp vụ.

Structured output giải quyết vấn đề bằng cách yêu cầu mô hình trả về dữ liệu theo một cấu trúc đã định nghĩa, thường là JSON, rồi chuyển kết quả thành Java object. Với Spring AI, ChatClient hỗ trợ trực tiếp cách làm này qua phương thức entity(...). Ứng dụng có thể mô tả cấu trúc bằng Java record hoặc class, yêu cầu model tạo đầu ra phù hợp và nhận lại đối tượng có kiểu.

Tuy nhiên, parse được JSON thành object không có nghĩa nội dung đã đúng. Một câu trả lời có thể đúng schema nhưng vẫn bịa số liệu, dẫn citation không tồn tại hoặc vi phạm quy tắc nghiệp vụ. Vì vậy, SPRING_AI_RAG cần kiểm tra nhiều lớp: cấu trúc, kiểu dữ liệu, ràng buộc miền, nguồn bằng chứng, quyền truy cập và chính sách nội dung.

Bài học này trình bày cách thiết kế DTO cho câu trả lời RAG, dùng structured output trong Spring AI, kiểm tra schema, xử lý lỗi và xây dựng quy trình chỉ phát hành kết quả sau khi xác minh.

## 1. Vì sao cần câu trả lời có cấu trúc?

Giả sử ứng dụng RAG trả lời câu hỏi về chính sách hoàn tiền. Nếu model chỉ trả văn bản:

~~~text
Khách hàng có thể gửi yêu cầu hoàn tiền trong vòng 7 ngày kể từ
ngày nhận hàng. Tham khảo chính sách hoàn tiền, mục 4.
~~~

Giao diện có thể hiển thị nội dung, nhưng ứng dụng khó xác định một cách ổn định:

- Câu trả lời có đủ bằng chứng hay không.
- Model đang dẫn những chunk nào.
- Có phần nào chưa tìm thấy thông tin.
- Có cần hiển thị cảnh báo hoặc yêu cầu người dùng bổ sung dữ liệu.
- Có được phép tự động chuyển kết quả sang bước nghiệp vụ tiếp theo.

Nếu model trả về một object có cấu trúc:

~~~json
{
  "answer": "Khách hàng có thể gửi yêu cầu hoàn tiền trong vòng 7 ngày kể từ ngày nhận hàng.",
  "evidenceStatus": "SUFFICIENT",
  "citations": [
    {
      "chunkId": "refund-policy-v4-section-4"
    }
  ],
  "unresolvedAspects": []
}
~~~

Ứng dụng có thể xử lý từng trường theo kiểu dữ liệu đã định nghĩa. Server dùng chunkId để tra metadata nguồn thực tế và tạo liên kết citation. Kết quả cũng có thể được kiểm tra trước khi hiển thị hoặc lưu.

Structured output hữu ích khi:

- Kết quả cần được chuyển thành DTO để xử lý tiếp.
- Giao diện cần các trường riêng như answer, citations, status hoặc warnings.
- Quy trình cần phân nhánh dựa trên một enum.
- Ứng dụng cần lưu dữ liệu có schema rõ ràng.
- Kết quả cần được kiểm tra tự động trước khi sử dụng.
- Các thành phần downstream cần hợp đồng dữ liệu ổn định.

Không cần ép mọi câu trả lời thành JSON. Nếu chỉ hiển thị một đoạn văn tự do, content() đơn giản hơn và tránh overhead chuyển đổi không cần thiết.

## 2. Phân biệt định dạng, schema và tính đúng đắn

Ba khái niệm thường bị nhầm lẫn:

**Định dạng** mô tả cách biểu diễn dữ liệu, ví dụ JSON, XML, YAML hoặc CSV.

**Schema** mô tả cấu trúc được phép: tên trường, kiểu dữ liệu, trường bắt buộc, enum và cấu trúc lồng nhau.

**Tính đúng đắn** xác định nội dung có đúng với bằng chứng và quy tắc nghiệp vụ hay không.

Ví dụ, JSON sau có thể hợp lệ về cú pháp:

~~~json
{
  "answer": "Thời hạn hoàn tiền là 90 ngày.",
  "evidenceStatus": "SUFFICIENT",
  "citations": [],
  "unresolvedAspects": []
}
~~~

Nó vẫn có thể sai nếu chính sách chỉ cho phép 7 ngày. Schema kiểm tra được kiểu và cấu trúc; nó không biết thời hạn thực tế trong tài liệu là bao nhiêu.

Vì vậy, cần phân biệt các lớp:

| Lớp kiểm tra | Câu hỏi |
|---|---|
| JSON parsing | Chuỗi có phải JSON hợp lệ không? |
| Schema validation | Trường, kiểu và cấu trúc có đúng hợp đồng không? |
| Domain validation | Giá trị có thỏa quy tắc nghiệp vụ không? |
| Evidence validation | Citation có tồn tại và hỗ trợ nhận định không? |
| Authorization | Người dùng có quyền xem nội dung và nguồn này không? |
| Output policy | Kết quả có được phép hiển thị hoặc thực hiện hành động tiếp không? |

Một kết quả chỉ nên được sử dụng khi đã vượt qua tất cả các lớp cần thiết cho use case.

## 3. Thiết kế DTO cho câu trả lời RAG

DTO nên phản ánh đúng nhu cầu của ứng dụng, không nên yêu cầu model tạo những trường mà server có thể xác định chính xác hơn.

Ví dụ, ứng dụng có thể dùng các record sau:

~~~java
public enum EvidenceStatus {
    SUFFICIENT,
    PARTIAL,
    INSUFFICIENT
}

public record CitationRef(
    @NotBlank String chunkId
) {}

public record StructuredAnswer(
    @NotBlank String answer,
    @NotNull EvidenceStatus evidenceStatus,
    @NotNull List<@Valid CitationRef> citations,
    @NotNull List<@NotBlank String> unresolvedAspects
) {}
~~~

Các trường có ý nghĩa:

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| answer | String | Nội dung trả lời cho người dùng |
| evidenceStatus | EvidenceStatus | Mức độ bằng chứng hiện có |
| citations | List<CitationRef> | Danh sách chunk được dùng làm nguồn |
| unresolvedAspects | List<String> | Các phần câu hỏi chưa có đủ bằng chứng |
| chunkId | String | ID của chunk trong context được cung cấp |

Các annotation như NotBlank, NotNull và Valid là ràng buộc Bean Validation. Chúng giúp kiểm tra object ở runtime khi ứng dụng gọi Validator. Không nên mặc định mọi annotation Bean Validation đều tự động trở thành điều kiện trong JSON Schema được Spring AI tạo ra.

### Chỉ yêu cầu model trả những gì nó có thể biết

Model có thể chọn chunkId trong tập context và viết câu trả lời. Server nên lấy các thông tin nguồn đáng tin cậy từ metadata đã lưu:

- Tên tài liệu.
- URL hoặc đường dẫn nội bộ.
- Trang và section.
- Phiên bản tài liệu.
- Thời điểm hiệu lực.
- Quyền truy cập.
- Tenant sở hữu tài liệu.

Không nên để model tự tạo URL, tenantId, accessGroup hoặc đường dẫn nguồn. Các trường đó phải được resolve từ dữ liệu do server quản lý.

### Giữ DTO nhỏ và rõ nghĩa

Một schema quá lớn có thể làm model khó tuân thủ, tăng token và tạo thêm trường không cần thiết. Hãy bắt đầu với các trường thực sự được downstream sử dụng.

Nếu câu trả lời có nhiều loại nội dung, có thể tạo các DTO riêng theo use case thay vì một DTO tổng quát chứa hàng chục trường tùy chọn.

## 4. Structured output với ChatClient.entity()

Spring AI hỗ trợ chuyển kết quả chat thành Java type qua entity(Class). Khi gọi phương thức này, Spring AI sử dụng kiểu đích để tạo JSON Schema, hướng dẫn model trả dữ liệu theo schema và chuyển nội dung JSON thành object.

Ví dụ:

~~~java
StructuredAnswer answer = chatClient.prompt()
    .system("""
        Trả lời chỉ dựa trên bằng chứng trong context.
        Chọn evidenceStatus phù hợp với mức độ bằng chứng.
        Chỉ dẫn chunkId đã xuất hiện trong context.
        Không tự tạo citation hoặc dữ kiện không có nguồn.
        """)
    .user(question)
    .call()
    .entity(StructuredAnswer.class);
~~~

Thay vì nhận một String từ content(), ứng dụng nhận một StructuredAnswer đã được parse.

Điểm quan trọng: entity(...) mặc định hướng dẫn model tuân thủ schema nhưng không tự bảo đảm model luôn trả đúng cấu trúc. Nếu model thêm prose, bỏ trường bắt buộc, trả sai kiểu hoặc JSON không hợp lệ, quá trình chuyển đổi có thể thất bại.

Đây là structured output ở cấp ChatClient. Nó không yêu cầu ứng dụng tự viết parser JSON trong trường hợp thông thường.

### Dùng ParameterizedTypeReference cho kiểu generic

Với collection hoặc kiểu generic, cần cung cấp đầy đủ kiểu đích:

~~~java
List<StructuredAnswer> answers = chatClient.prompt()
    .user("Tạo câu trả lời có cấu trúc cho từng câu hỏi trong danh sách.")
    .call()
    .entity(new ParameterizedTypeReference<List<StructuredAnswer>>() {});
~~~

Không dùng entity(List.class) nếu downstream cần biết kiểu phần tử. Java type erasure khiến List.class không mô tả được phần tử là StructuredAnswer.

## 5. Schema được tạo từ Java type

Spring AI có thể tạo JSON Schema từ Java class hoặc record. Schema mô tả các thuộc tính, kiểu dữ liệu, cấu trúc lồng nhau và các trường cần có.

Ví dụ schema khái quát cho StructuredAnswer:

~~~json
{
  "type": "object",
  "properties": {
    "answer": {
      "type": "string"
    },
    "evidenceStatus": {
      "type": "string",
      "enum": ["SUFFICIENT", "PARTIAL", "INSUFFICIENT"]
    },
    "citations": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "chunkId": {
            "type": "string"
          }
        },
        "required": ["chunkId"]
      }
    },
    "unresolvedAspects": {
      "type": "array",
      "items": {
        "type": "string"
      }
    }
  },
  "required": [
    "answer",
    "evidenceStatus",
    "citations",
    "unresolvedAspects"
  ]
}
~~~

Đây là schema minh họa để giải thích cấu trúc, không phải bản JSON Schema chính xác được sinh ra cho mọi phiên bản hoặc mọi cấu hình mapper.

### Các quyết định khi thiết kế schema

- Dùng enum cho trường có tập giá trị hữu hạn.
- Dùng array thay vì chuỗi phân cách dấu phẩy cho danh sách.
- Xác định rõ trường bắt buộc và trường có thể vắng mặt.
- Quy định kiểu ngày giờ và timezone nếu cần.
- Giới hạn cấu trúc lồng nhau ở mức dễ kiểm tra.
- Không dùng trường tự do khi downstream cần giá trị có kiểm soát.
- Tách trường nội dung model tạo ra khỏi metadata server bổ sung.

Nếu một trường có thể không có giá trị, cần quyết định rõ dùng null, danh sách rỗng hay trường tùy chọn. Ba biểu diễn này có ý nghĩa khác nhau đối với parser và downstream.

## 6. Provider-native structured output

Có hai cách chính để hướng model tạo cấu trúc.

**Prompt-based structured output:** Spring AI thêm chỉ dẫn định dạng và schema vào prompt. Model được yêu cầu tuân thủ rồi ứng dụng parse phản hồi.

**Provider-native structured output:** Spring AI gửi schema ở cấp API của provider để provider áp dụng ràng buộc trong quá trình tạo đầu ra.

Spring AI cung cấp tùy chọn useProviderStructuredOutput() trong cấu hình entity:

~~~java
StructuredAnswer answer = chatClient.prompt()
    .system("Trả lời theo bằng chứng và cấu trúc đã định nghĩa.")
    .user(question)
    .call()
    .entity(
        StructuredAnswer.class,
        spec -> spec.useProviderStructuredOutput()
    );
~~~

Cách này có thể giảm khả năng model trả sai định dạng và giảm phần hướng dẫn schema trong prompt. Tuy nhiên, khả năng native structured output phụ thuộc provider, model và tập con JSON Schema được hỗ trợ.

Không phải mọi provider đều hỗ trợ cùng một kiểu schema. Trước khi bật trong production, cần kiểm tra:

- Model cụ thể có hỗ trợ native structured output không.
- Provider hỗ trợ những từ khóa JSON Schema nào.
- Có giới hạn enum, nested object, optional field hoặc array không.
- Schema có bị giới hạn kích thước hay độ sâu không.
- Hành vi khi provider từ chối hoặc không thể đáp ứng schema.
- Cách adapter Spring AI ánh xạ tùy chọn native output.

Provider-native output tăng khả năng tuân thủ cấu trúc; nó không xác nhận sự thật trong nội dung.

## 7. Kiểm tra schema và tự sửa lỗi với validateSchema()

Để tăng độ tin cậy, Spring AI hỗ trợ validateSchema() trên entity specification.

~~~java
StructuredAnswer answer = chatClient.prompt()
    .system("Trả lời dựa trên context và tuân thủ schema.")
    .user(question)
    .call()
    .entity(
        StructuredAnswer.class,
        spec -> spec.validateSchema()
    );
~~~

Khi bật validateSchema(), Spring AI sử dụng StructuredOutputValidationAdvisor để:

1. Nhận phản hồi từ model.
2. Kiểm tra JSON theo schema của kiểu đích.
3. Nếu schema không hợp lệ, bổ sung thông báo lỗi vào prompt.
4. Gọi model lại để yêu cầu sửa cấu trúc.
5. Dừng khi hợp lệ hoặc đạt giới hạn số lần lặp.

Mặc định advisor cho phép tối đa ba lần lặp lại; có thể cấu hình số lần khác bằng StructuredOutputValidationAdvisor. Cần nhớ mỗi lần lặp lại là một lần gọi model bổ sung, làm tăng latency và token usage.

Có thể kết hợp provider-native output với schema validation:

~~~java
StructuredAnswer answer = chatClient.prompt()
    .user(question)
    .call()
    .entity(
        StructuredAnswer.class,
        spec -> spec
            .useProviderStructuredOutput()
            .validateSchema()
    );
~~~

Hai cơ chế có mục tiêu khác nhau:

- useProviderStructuredOutput() yêu cầu provider ràng buộc định dạng ngay ở API.
- validateSchema() kiểm tra phản hồi nhận được và thử yêu cầu model sửa khi schema không đạt.

Không nên bật retry vô hạn. Giới hạn số lần lặp và theo dõi token usage tích lũy của cả quá trình.

### Tùy chỉnh số lần tự sửa

Nếu cần điều chỉnh số lần lặp, có thể cấu hình StructuredOutputValidationAdvisor riêng:

~~~java
StructuredOutputValidationAdvisor validationAdvisor =
    StructuredOutputValidationAdvisor.builder()
        .outputType(StructuredAnswer.class)
        .maxRepeatAttempts(2)
        .build();

ChatClient validatedChatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(validationAdvisor)
    .build();
~~~

Khi đăng ký advisor riêng, cần kiểm tra thứ tự và cấu hình advisor mặc định của ChatClient để tránh vô tình tạo nhiều vòng validation. Advisor được đăng ký tường minh thay thế advisor tự động tương ứng được bật bởi validateSchema().

## 8. Schema validation không thay thế Bean Validation và domain validation

JSON Schema có thể kiểm tra cấu trúc, nhưng nhiều quy tắc nghiệp vụ cần kiểm tra ở Java.

Ví dụ:

- answer không được để trống.
- citations không được null.
- chunkId phải thuộc danh sách Document đã truy xuất.
- Nếu status là INSUFFICIENT, câu trả lời phải nêu rõ chưa đủ bằng chứng.
- Một câu trả lời yêu cầu citation bắt buộc phải có ít nhất một nguồn.
- Ngày hiệu lực của tài liệu phải phù hợp với thời điểm truy vấn.
- Nội dung không được vượt giới hạn ký tự của giao diện.

Có thể dùng Jakarta Bean Validation:

~~~java
Set<ConstraintViolation<StructuredAnswer>> violations =
    validator.validate(answer);

if (!violations.isEmpty()) {
    throw new InvalidAnswerException(
        "Structured answer failed bean validation"
    );
}
~~~

Các annotation như NotBlank, NotNull, Size, Pattern, Min và Max có thể giúp kiểm tra giá trị. Với quy tắc liên trường, hãy viết domain validator riêng thay vì cố nhồi mọi điều kiện vào schema.

### Kiểm tra citation bằng dữ liệu server

Giả sử ứng dụng đã truy xuất các Document được phép và lưu vào map theo chunkId:

~~~java
Map<String, Document> retrievedById =
    retrievedDocuments.stream()
        .collect(Collectors.toMap(
            Document::getId,
            Function.identity()
        ));

for (CitationRef citation : answer.citations()) {
    Document source = retrievedById.get(citation.chunkId());

    if (source == null) {
        throw new InvalidAnswerException(
            "Citation does not belong to retrieved context"
        );
    }
}
~~~

Đoạn mã kiểm tra citation có trỏ đến chunk trong context đã cung cấp hay không. Nó chưa chứng minh claim trong câu trả lời được chunk hỗ trợ. Với yêu cầu cao hơn, cần kiểm tra claim–evidence bằng quy tắc, model đánh giá riêng hoặc review của con người.

Sau khi xác minh chunkId, server có thể lấy title, page, source URL và version từ metadata thật để tạo citation hiển thị. Không lấy các trường này từ nội dung model tự tạo.

## 9. Quy trình kiểm tra nhiều lớp trước khi phát hành

Một pipeline an toàn có thể thực hiện theo thứ tự:

~~~mermaid
flowchart TD
    A["Retrieval và context"] --> B["ChatModel structured output"]
    B --> C["Parse thành DTO"]
    C --> D{"JSON Schema hợp lệ?"}
    D -->|Không| E["Tự sửa có giới hạn"]
    E --> B
    D -->|Có| F["Bean Validation"]
    F --> G{"Domain rules hợp lệ?"}
    G -->|Không| H["Từ chối / xử lý lỗi"]
    G -->|Có| I["Kiểm tra citation và quyền"]
    I --> J{"Bằng chứng hợp lệ?"}
    J -->|Không| H
    J -->|Có| K["Resolve nguồn từ server"]
    K --> L["Trả kết quả đã xác minh"]
~~~

Trình tự này giúp phân biệt lỗi định dạng với lỗi nghiệp vụ và lỗi bằng chứng.

| Bước | Ví dụ lỗi | Xử lý |
|---|---|---|
| Parse | JSON bị cắt hoặc có prose ngoài JSON | Chuyển đổi thất bại; có thể yêu cầu sửa |
| Schema | Thiếu answer hoặc enum không hợp lệ | validateSchema và retry có giới hạn |
| Bean Validation | answer rỗng hoặc danh sách quá dài | Từ chối DTO |
| Domain | Trạng thái mâu thuẫn với nội dung | Kiểm tra quy tắc nghiệp vụ |
| Citation | chunkId không nằm trong context | Loại kết quả hoặc yêu cầu xử lý lại |
| Authorization | Người dùng không có quyền với nguồn | Không trả nội dung hoặc citation |
| Output policy | Nội dung vi phạm chính sách | Chặn phát hành hoặc chuyển review |

Không nên đưa kết quả chưa xác minh vào cơ sở dữ liệu nghiệp vụ hoặc thực hiện hành động tự động.

## 10. Xử lý trường hợp thiếu bằng chứng

Một schema tốt nên biểu diễn được tình huống hệ thống không tìm thấy đủ bằng chứng. Nếu chỉ có trường answer, model có thể bị thúc ép tạo ra một câu trả lời dù context không hỗ trợ.

Có thể dùng enum:

~~~java
public enum EvidenceStatus {
    SUFFICIENT,
    PARTIAL,
    INSUFFICIENT
}
~~~

Ý nghĩa:

- SUFFICIENT: context có đủ bằng chứng cho câu hỏi trong phạm vi đã xác định.
- PARTIAL: có một phần bằng chứng, nhưng còn khía cạnh chưa được giải đáp.
- INSUFFICIENT: không có đủ bằng chứng để đưa ra kết luận đáng tin cậy.

Prompt cần yêu cầu model chọn trạng thái phù hợp và liệt kê các phần còn thiếu. Server có thể áp dụng quy tắc:

- INSUFFICIENT: không trình bày kết luận như một sự thật đã xác minh.
- PARTIAL: phân biệt rõ phần đã có nguồn và phần chưa có thông tin.
- SUFFICIENT: vẫn phải xác minh citation trước khi hiển thị.

Không nên dùng một trường confidence do model tự khai báo làm bằng chứng rằng câu trả lời đúng. Nếu cần confidence, phải xác định cách hiệu chỉnh và đánh giá trên dữ liệu có nhãn.

## 11. Lấy cả DTO và metadata của ChatResponse

Trong một ứng dụng production, ngoài DTO có thể cần token usage, model metadata, finish reason hoặc thông tin phục vụ tracing.

Spring AI hỗ trợ responseEntity() để nhận cả ChatResponse và entity có cấu trúc:

~~~java
var response = chatClient.prompt()
    .user(question)
    .call()
    .responseEntity(
        StructuredAnswer.class,
        spec -> spec
            .useProviderStructuredOutput()
            .validateSchema()
    );

StructuredAnswer answer = response.entity();
ChatResponse rawResponse = response.response();

var usage = rawResponse.getMetadata().getUsage();
~~~

Cách này hữu ích để:

- Ghi nhận token usage.
- Theo dõi model và generation metadata.
- Đo chi phí của các lần retry validation.
- Liên kết DTO với trace của request.
- Phân tích trường hợp model trả lời không đạt.

Khi validateSchema() thực hiện nhiều lần gọi, usage có thể được tích lũy qua các lần thử. Hãy dùng metadata trả về để theo dõi tổng chi phí thay vì chỉ tính lần gọi cuối.

Không log toàn bộ prompt hoặc context nếu chúng chứa dữ liệu nhạy cảm. Có thể lưu request ID, model ID, schema version, số token, trạng thái validation và hash của context.

## 12. Streaming và structured output

entity(...) yêu cầu phản hồi hoàn chỉnh từ model và thuộc luồng call(). Nó không phải API streaming typed object. Khi dùng stream(), Spring AI trả các phần nội dung theo thời gian, chưa có object hoàn chỉnh để kiểm tra schema.

Nếu giao diện cần hiển thị tiến trình, có thể:

- Hiển thị trạng thái “đang xử lý” trong lúc generation.
- Chờ kết quả structured output hoàn chỉnh rồi mới hiển thị các trường.
- Dùng streaming văn bản cho phần giải thích không mang tính giao dịch, sau đó gọi một bước structured output riêng nếu cần dữ liệu có schema.
- Buffer toàn bộ đầu ra rồi parse/validate trước khi chuyển sang downstream.

Không gửi từng mảnh JSON chưa hoàn chỉnh đến service thực hiện hành động. Nếu dữ liệu cần schema validation, chỉ phát hành sau khi đã nhận đủ nội dung và kiểm tra thành công.

## 13. Custom StructuredOutputConverter

Trong trường hợp đặc biệt, ứng dụng có thể truyền StructuredOutputConverter<T> trực tiếp vào entity(...). Spring AI cung cấp một số converter:

| Converter | Mục đích |
|---|---|
| BeanOutputConverter | Chuyển JSON thành Java bean hoặc record |
| MapOutputConverter | Chuyển JSON thành Map |
| ListOutputConverter | Chuyển danh sách theo định dạng mà converter hỗ trợ |
| Custom converter | Xử lý định dạng hoặc quy tắc parse riêng |

BeanOutputConverter thường đủ cho structured JSON. Custom converter phù hợp khi model trả JSON trong Markdown fence hoặc ứng dụng cần định dạng khác.

Ví dụ ý tưởng custom converter:

~~~java
public final class AnswerOutputConverter
        implements StructuredOutputConverter<StructuredAnswer> {

    private final BeanOutputConverter<StructuredAnswer> delegate =
        new BeanOutputConverter<>(StructuredAnswer.class);

    @Override
    public String getFormat() {
        return delegate.getFormat();
    }

    @Override
    public String getJsonSchema() {
        return delegate.getJsonSchema();
    }

    @Override
    public StructuredAnswer convert(String source) {
        String json = extractJsonPayload(source);
        return delegate.convert(json);
    }

    private String extractJsonPayload(String source) {
        // Chỉ loại bỏ wrapper định dạng đã được xác định rõ.
        // Không tìm và parse một đoạn JSON tùy ý trong prose.
        return source.trim();
    }
}
~~~

Đoạn mã là skeleton. Hàm extractJsonPayload cần được triển khai theo định dạng thực tế và có kiểm thử. Không nên viết parser quá dễ dãi đến mức chấp nhận nhiều phần JSON hoặc bỏ qua nội dung không rõ nguồn gốc.

Với custom converter, nếu getJsonSchema() cung cấp schema hợp lệ, các cơ chế schema validation và provider structured output có thể dùng schema đó theo khả năng của phiên bản. Với định dạng không có JSON Schema như CSV hoặc YAML, cần validation riêng; không giả định validateSchema() có thể kiểm tra cấu trúc ngoài JSON Schema.

## 14. Versioning schema và tương thích downstream

Schema có thể thay đổi theo thời gian. Ví dụ, phiên bản đầu chỉ có answer và citations; phiên bản sau bổ sung evidenceStatus hoặc unresolvedAspects.

Nên quản lý:

- DTO/schema version.
- Prompt version.
- Model/provider revision.
- Parser/converter version nếu có.
- Quy tắc domain validation.
- Cách migrate dữ liệu đã lưu.

Khi thay đổi schema:

1. Xác định trường nào được thêm, bỏ hoặc đổi kiểu.
2. Kiểm tra provider có hỗ trợ schema mới không.
3. Kiểm tra downstream có phụ thuộc trường cũ không.
4. Dùng version rõ ràng nếu dữ liệu được lưu lâu dài.
5. Chạy test với các phản hồi cũ và mới.
6. Triển khai theo giai đoạn nếu nhiều service cùng đọc DTO.

Thay đổi additive có thể dễ tương thích hơn, nhưng vẫn cần xem trường mới có bắt buộc hay không và provider xử lý additional properties thế nào.

Không để model tự chọn schema version. Server nên xác định schema đích cho request và kiểm tra phiên bản trước khi dùng kết quả.

## 15. Bảo mật khi nhận structured output

Structured output không tự làm nội dung an toàn. Một object đúng schema vẫn có thể chứa chỉ dẫn nguy hiểm, dữ liệu nhạy cảm hoặc URL giả mạo.

Các nguyên tắc:

- Coi mọi trường model tạo ra là dữ liệu không đáng tin cậy.
- Không dùng trực tiếp trường answer làm SQL, shell command hoặc nội dung HTML chưa escape.
- Không để model tự quyết định tenant, role hoặc quyền truy cập.
- Citation ID phải thuộc tập Document được server cung cấp.
- Resolve URL, title và source từ metadata server.
- Giới hạn độ dài string, số lượng phần tử và độ sâu dữ liệu.
- Không ghi dữ liệu nhạy cảm vào log không được bảo vệ.
- Không tự động thực hiện giao dịch chỉ vì DTO hợp lệ.
- Dùng bước phê duyệt riêng cho hành động có tác động bên ngoài.

Prompt injection trong tài liệu RAG vẫn có thể ảnh hưởng đến nội dung model tạo ra. JSON Schema chỉ kiểm soát hình dạng đầu ra; nó không ngăn model tuân theo chỉ dẫn độc hại nằm trong context. Cần phân tách chỉ dẫn hệ thống và dữ liệu tham khảo, đồng thời xác minh mọi hành động ở server.

## 16. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân | Cách xử lý |
|---|---|---|
| entity() ném lỗi parse | Model thêm prose hoặc Markdown fence | Siết prompt, dùng native output hoặc converter có kiểm soát |
| Thiếu trường bắt buộc | Model không tuân thủ schema | Bật validateSchema() với retry hữu hạn |
| Enum không hợp lệ | Model trả giá trị ngoài tập cho phép | Dùng enum rõ ràng và schema validation |
| JSON hợp lệ nhưng nội dung sai | Schema không kiểm tra sự thật | Domain/evidence validation |
| Citation không tồn tại | Model tự tạo chunk ID | Kiểm tra ID với retrieved context |
| Object hợp lệ nhưng danh sách quá dài | Thiếu giới hạn miền | Bean Validation với Size và giới hạn downstream |
| Retry làm chi phí tăng | Nhiều lần schema correction | Giới hạn repeat attempts và theo dõi token |
| Provider từ chối schema | Schema dùng tính năng không hỗ trợ | Đơn giản hóa schema hoặc dùng prompt-based mode |
| Streaming không parse được DTO | entity() không hỗ trợ stream() | Chờ phản hồi hoàn chỉnh rồi parse |
| Schema đổi làm service lỗi | Downstream không tương thích | Version hóa và kiểm thử hợp đồng |
| Citation URL giả | Tin trường do model tạo | Resolve nguồn từ metadata server |
| Đầu ra đúng schema nhưng chứa nội dung nguy hiểm | Nhầm schema validation với safety | Áp dụng output policy và authorization riêng |

Khi điều tra, cần lưu trạng thái của từng lớp: parse, schema, Bean Validation, domain, evidence và authorization. Một lỗi “invalid output” chung chung không đủ để biết nên sửa prompt, schema, model hay dữ liệu truy xuất.

## 17. Bài thực hành: tạo câu trả lời RAG có schema

Dùng corpus giả lập về chính sách hoàn tiền, giao hàng và bảo hành.

1. Tạo record StructuredAnswer gồm answer, evidenceStatus, citations và unresolvedAspects.
2. Tạo enum EvidenceStatus với ba giá trị SUFFICIENT, PARTIAL và INSUFFICIENT.
3. Truy xuất một số Document và giữ chunkId cùng metadata nguồn.
4. Cấu hình ChatClient yêu cầu model trả StructuredAnswer.
5. Chạy entity(StructuredAnswer.class) và quan sát JSON parse.
6. Bật useProviderStructuredOutput() nếu model/provider hỗ trợ.
7. Bật validateSchema() để kiểm tra và tự sửa lỗi cấu trúc có giới hạn.
8. Dùng Jakarta Bean Validation kiểm tra trường rỗng, null và kích thước danh sách.
9. Xác minh mọi citation chunkId thuộc tập Document đã truy xuất.
10. Resolve title, page và URL từ metadata server thay vì dùng dữ liệu model tự khai.
11. Thử câu hỏi không có bằng chứng và xác nhận status là INSUFFICIENT hoặc PARTIAL phù hợp.
12. Thử JSON thiếu trường, enum sai và citation giả để kiểm tra từng lớp validation.
13. Dùng responseEntity() ghi nhận token usage và số lần validation retry.
14. Chạy lại benchmark với câu hỏi có nhãn, đo schema pass rate, citation accuracy và answer correctness.

Bài thực hành đạt khi ứng dụng chỉ phát hành object đã parse và vượt qua các validation cần thiết; citation phải trỏ đến nguồn có thật trong context; trường hợp thiếu bằng chứng phải được biểu diễn rõ ràng; lỗi schema không tạo vòng lặp retry vô hạn.

## 18. Checklist trước khi phát hành structured answer

- [ ] DTO phản ánh đúng hợp đồng dữ liệu downstream cần.
- [ ] Các trường bắt buộc, optional, null và empty list được định nghĩa rõ.
- [ ] Enum và kiểu dữ liệu được dùng cho trường có tập giá trị hữu hạn.
- [ ] entity() được dùng khi cần Java object thay cho text tự do.
- [ ] Generic type dùng ParameterizedTypeReference phù hợp.
- [ ] Đã xác minh khả năng provider-native structured output.
- [ ] Đã bật validateSchema() khi cần và giới hạn số lần lặp.
- [ ] Đã kiểm tra Bean Validation và domain invariants độc lập.
- [ ] Citation ID được xác minh trong retrieved context.
- [ ] Source metadata được resolve từ server.
- [ ] Đã xử lý thiếu bằng chứng và câu hỏi ngoài phạm vi.
- [ ] Đã kiểm tra token usage và chi phí của retry.
- [ ] Không dùng entity() như API streaming.
- [ ] Schema và DTO được version hóa khi cần lưu lâu dài.
- [ ] Output được kiểm tra quyền và chính sách trước khi dùng.
- [ ] Không thực hiện hành động nghiệp vụ chỉ dựa trên object model tạo ra.

Structured output giúp SPRING_AI_RAG chuyển câu trả lời tự do thành dữ liệu có kiểu để xử lý ổn định. Spring AI cung cấp entity(), JSON Schema generation, provider-native structured output và validateSchema() để tăng độ tin cậy về cấu trúc. Nhưng schema chỉ kiểm tra hình dạng; ứng dụng vẫn phải kiểm tra quy tắc nghiệp vụ, citation, quyền truy cập và mức độ được bằng chứng hỗ trợ trước khi phát hành kết quả.

## 19. Tài liệu tham khảo

- Spring AI Reference — Structured Output: https://docs.spring.io/spring-ai/reference/api/structured-output.html
- Spring AI Reference — Schema Validation and Self-Correction: https://docs.spring.io/spring-ai/reference/api/structured-output/validation.html
- Spring AI Reference — Provider-Native Structured Output: https://docs.spring.io/spring-ai/reference/api/structured-output/native.html
- Spring AI Reference — Output Converters: https://docs.spring.io/spring-ai/reference/api/structured-output/converters.html
- Spring AI Reference — ChatClient API: https://docs.spring.io/spring-ai/reference/api/chatclient.html
- Jakarta Bean Validation: https://jakarta.ee/specifications/bean-validation/

