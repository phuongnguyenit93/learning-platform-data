# StructuredOutputConverter và vai trò trước, sau lời gọi

Nhiều chức năng ứng dụng cần dữ liệu có cấu trúc thay vì một đoạn văn tự do: phân loại ticket, trích xuất thông tin hóa đơn, tạo bản tóm tắt theo các trường cố định hoặc đề xuất sản phẩm dưới dạng DTO. Spring AI cung cấp `StructuredOutputConverter<T>` để kết nối hai việc: hướng dẫn model tạo đầu ra theo một định dạng mong muốn và chuyển văn bản model trả về thành kiểu Java `T`.

Converter tham gia ở hai thời điểm khác nhau. **Trước lời gọi model**, phần `FormatProvider` cung cấp hướng dẫn định dạng qua `getFormat()`. **Sau lời gọi model**, phần `Converter<String, T>` nhận văn bản đầu ra qua `convert(...)` và chuyển thành object. Với API cấp cao `ChatClient.call().entity(...)`, Spring AI thực hiện hai bước này bên trong; với API cấp thấp `ChatModel`, ứng dụng có thể gọi từng bước một cách tường minh.

Điểm quan trọng là converter giúp yêu cầu và phân tích cấu trúc, nhưng không tự bảo đảm model luôn tuân thủ schema hoặc dữ liệu trả về là đúng về nghiệp vụ. Ứng dụng vẫn cần xử lý lỗi parse, xác thực trường và kiểm tra các quy tắc miền dữ liệu.

Sau bài học, bạn có thể:

- Giải thích hợp đồng `StructuredOutputConverter<T>` và hai vai trò `getFormat()`/`convert(...)`.
- Dùng `BeanOutputConverter` để tạo hướng dẫn JSON từ kiểu Java.
- Tích hợp converter ở mức thấp với `PromptTemplate` và `ChatModel`.
- Dùng `ChatClient.entity(...)` để nhận DTO trực tiếp.
- Xử lý kiểu generic, Map và List.
- Phân biệt prompt-based conversion với provider-native structured output.
- Xử lý lỗi parse, xác thực dữ liệu và quyết định khi nào dùng streaming.

## 1. Structured output giải quyết vấn đề gì?

Một câu trả lời tự do thuận tiện cho người đọc nhưng khó dùng trực tiếp trong logic ứng dụng. Ví dụ, model trả lời “Khách hàng có vẻ đủ điều kiện, đơn hàng được giao tuần trước” buộc code phải đoán trạng thái, ngày giao và điều kiện từ ngôn ngữ tự nhiên.

Nếu yêu cầu model trả về một object có trường rõ ràng, ứng dụng có thể ánh xạ dữ liệu vào DTO:

~~~json
{
  "eligible": true,
  "reason": "Đơn hàng được giao trong thời hạn cho phép",
  "daysSinceDelivery": 5
}
~~~

Kết quả này dễ parse và kiểm tra hơn, nhưng JSON hợp lệ không chứng minh nội dung đúng. Model vẫn có thể điền sai giá trị, bỏ trường hoặc tạo ra một kết luận không có căn cứ. Vì vậy, structured output là bước chuyển đổi định dạng; validation và quyết định nghiệp vụ vẫn thuộc ứng dụng.

## 2. Hợp đồng của StructuredOutputConverter

`StructuredOutputConverter<T>` kết hợp hai interface:

~~~java
public interface StructuredOutputConverter<T>
        extends Converter<String, T>, FormatProvider {
}
~~~

`FormatProvider` cung cấp phương thức:

~~~java
public interface FormatProvider {
    String getFormat();
}
~~~

Hai vai trò cần nhớ:

| Phương thức | Thời điểm sử dụng | Vai trò |
|---|---|---|
| `getFormat()` | Trước khi gọi model | Tạo hướng dẫn định dạng để thêm vào prompt. |
| `convert(String source)` | Sau khi nhận output | Phân tích văn bản và chuyển thành object kiểu `T`. |

Converter không tự gọi model. Nó không thay thế `ChatModel` hoặc `ChatClient`; nó được dùng cùng các API đó để định dạng yêu cầu và xử lý response.

Luồng tổng quát:

~~~mermaid
flowchart TD
    A["Kiểu Java đích T"] --> B["StructuredOutputConverter"]
    B --> C["getFormat()"]
    C --> D["Ghép hướng dẫn vào Prompt"]
    D --> E["Gọi ChatModel / ChatClient"]
    E --> F["Nhận văn bản từ model"]
    F --> G["convert(source)"]
    G --> H{"Parse được?"}
    H -->|Có| I["Object kiểu T"]
    H -->|Không| J["Lỗi chuyển đổi / xử lý phục hồi"]
    I --> K["Validation nghiệp vụ"]
~~~

Với cách gọi cấp thấp, ứng dụng nhìn thấy cả hai bước. Với `ChatClient.entity(...)`, Spring AI phối hợp converter và lời gọi model ở bên trong.

## 3. Trước lời gọi: tạo format instruction bằng getFormat()

Model cần biết hình dạng dữ liệu mà ứng dụng mong muốn. `getFormat()` trả về chuỗi hướng dẫn định dạng. Với `BeanOutputConverter`, chuỗi này được tạo dựa trên kiểu Java đích và JSON Schema tương ứng.

Ví dụ DTO:

~~~java
public record ProductSummary(
    String productName,
    String category,
    int stock,
    boolean available
) {}
~~~

Tạo converter:

~~~java
BeanOutputConverter<ProductSummary> converter =
    new BeanOutputConverter<>(ProductSummary.class);

String formatInstructions = converter.getFormat();
~~~

`formatInstructions` chứa hướng dẫn để model tạo nội dung theo định dạng mà converter có thể chuyển thành `ProductSummary`. Không cần tự viết lại toàn bộ schema nếu converter đã tạo được từ kiểu Java.

### 3.1. Ghép format vào PromptTemplate

Một cách dùng API cấp thấp là chèn biến `{format}` vào template:

~~~java
String template = """
    Trích xuất thông tin sản phẩm từ mô tả sau.
    Không tự suy đoán số lượng tồn kho nếu nguồn không cung cấp.

    MÔ TẢ:
    {description}

    {format}
    """;

Prompt prompt = PromptTemplate.builder()
    .template(template)
    .variables(Map.of(
        "description", description,
        "format", converter.getFormat()
    ))
    .build()
    .create();
~~~

Phần mô tả là dữ liệu đầu vào; phần format là chỉ dẫn về cấu trúc output. Có thể thêm quy tắc khi thiếu dữ liệu, chẳng hạn dùng `null` nếu trường cho phép hoặc yêu cầu model nêu rõ không tìm thấy thông tin. Quy tắc đó cần nhất quán với kiểu Java và schema.

Đặt format ở vị trí dễ nhận biết trong prompt. Nếu template được dùng ở nhiều service, hãy quản lý nó như một tài nguyên có phiên bản để có thể kiểm thử khi thay đổi.

## 4. Sau lời gọi: chuyển output bằng convert()

Sau khi gửi Prompt đến `ChatModel`, lấy nội dung assistant và chuyển đổi:

~~~java
ChatResponse response = chatModel.call(prompt);

Generation generation = response.getResult();
if (generation == null || generation.getOutput() == null) {
    throw new IllegalStateException("Model không trả về nội dung assistant");
}

String rawOutput = generation.getOutput().getText();
if (rawOutput == null || rawOutput.isBlank()) {
    throw new IllegalStateException("Model trả về nội dung rỗng");
}

ProductSummary summary = converter.convert(rawOutput);
~~~

Ở đây `convert(...)` thực hiện phần chuyển đổi từ văn bản sang `ProductSummary`. Với `BeanOutputConverter`, việc chuyển đổi thường dựa trên JSON và Jackson. Nếu model trả về văn bản không phải JSON hợp lệ hoặc không phù hợp với kiểu đích, quá trình chuyển đổi có thể ném exception.

Không nên bỏ qua lỗi parse rồi tạo object mặc định như thể model đã trả lời thành công. Hãy phân biệt ít nhất các trạng thái:

- Không có generation hoặc output rỗng.
- Nội dung không parse được.
- Nội dung parse được nhưng thiếu trường hoặc sai kiểu.
- Nội dung đúng kiểu nhưng vi phạm quy tắc nghiệp vụ.
- Nội dung hợp lệ và vượt qua validation.

## 5. BeanOutputConverter: chuyển JSON thành Java object

`BeanOutputConverter<T>` là converter phổ biến khi muốn ánh xạ output JSON vào Java class hoặc record. Nó tạo hướng dẫn định dạng dựa trên kiểu đích và sử dụng Jackson để deserialize JSON.

Ví dụ đầy đủ với API cấp thấp:

~~~java
public record ActorsFilms(
    String actor,
    List<String> movies
) {}

BeanOutputConverter<ActorsFilms> converter =
    new BeanOutputConverter<>(ActorsFilms.class);

Prompt prompt = PromptTemplate.builder()
    .template("""
        Tạo danh sách phim tiêu biểu của diễn viên {actor}.
        {format}
        """)
    .variables(Map.of(
        "actor", "Tom Hanks",
        "format", converter.getFormat()
    ))
    .build()
    .create();

Generation generation = chatModel.call(prompt).getResult();
String rawJson = generation.getOutput().getText();

ActorsFilms result = converter.convert(rawJson);
~~~

`BeanOutputConverter` phù hợp khi kiểu Java đã được xác định và có thể biểu diễn bằng schema JSON. Có thể dùng record hoặc class có cấu trúc phù hợp với Jackson. Nếu thứ tự thuộc tính trong schema quan trọng với tích hợp downstream, có thể dùng annotation Jackson `@JsonPropertyOrder` trên kiểu đích; điều này điều khiển thứ tự thuộc tính trong schema được tạo, không bảo đảm model luôn xuất JSON theo đúng thứ tự đó.

### 5.1. Kiểu generic

Với kiểu generic như `List<ActorsFilms>`, cần cung cấp đầy đủ thông tin kiểu bằng `ParameterizedTypeReference`:

~~~java
ParameterizedTypeReference<List<ActorsFilms>> targetType =
    new ParameterizedTypeReference<>() {};

BeanOutputConverter<List<ActorsFilms>> converter =
    new BeanOutputConverter<>(targetType);
~~~

Sau đó dùng `converter.getFormat()` trước lời gọi và `converter.convert(rawOutput)` sau lời gọi như ví dụ trước. Nếu chỉ truyền raw `List.class`, thông tin kiểu phần tử có thể bị mất do type erasure của Java.

## 6. Dùng converter với ChatClient

Với API cấp cao, `ChatClient` có thể nhận kiểu đích trực tiếp qua `.entity(...)`:

~~~java
ActorsFilms films = chatClient.prompt()
    .user(user -> user.text(
        "Tạo danh sách 5 phim tiêu biểu của diễn viên {actor}.")
        .param("actor", "Tom Hanks"))
    .call()
    .entity(ActorsFilms.class);
~~~

Ở cách dùng này, ứng dụng không cần tự gọi `getFormat()` rồi `convert(...)`. Spring AI tạo hướng dẫn cấu trúc từ kiểu đích, gửi prompt đến model, sau đó chuyển response thành `ActorsFilms`.

Nếu muốn chỉ định converter riêng:

~~~java
BeanOutputConverter<ActorsFilms> converter =
    new BeanOutputConverter<>(ActorsFilms.class);

ActorsFilms films = chatClient.prompt()
    .user("Tạo danh sách phim tiêu biểu của Tom Hanks.")
    .call()
    .entity(converter);
~~~

`entity(Class<T>)` thuận tiện cho kiểu cụ thể. `entity(ParameterizedTypeReference<T>)` dùng cho collection hoặc kiểu generic. `entity(StructuredOutputConverter<T>)` cho phép truyền converter tùy chỉnh.

### 6.1. Khi cần cả entity và ChatResponse

`entity(...)` trả về object đã chuyển đổi. Nếu ứng dụng cũng cần usage, finish reason hoặc metadata gốc, dùng `responseEntity(...)`:

~~~java
ResponseEntity<ChatResponse, ActorsFilms> result =
    chatClient.prompt()
        .user("Tạo danh sách phim tiêu biểu của Tom Hanks.")
        .call()
        .responseEntity(ActorsFilms.class);

ActorsFilms films = result.entity();
ChatResponse rawResponse = result.response();
~~~

Wrapper `ResponseEntity` trong API ChatClient chứa cả entity đã chuyển đổi và `ChatResponse` gốc. Nó không phải HTTP response entity của controller. Kiểu import cụ thể cần lấy từ package Spring AI tương ứng với phiên bản dependency của dự án.

## 7. Các converter dựng sẵn

Spring AI cung cấp một số converter cho các dạng dữ liệu phổ biến:

| Converter | Kiểu kết quả | Công dụng |
|---|---|---|
| `BeanOutputConverter<T>` | Java class/record hoặc kiểu generic | JSON Schema dựa trên kiểu đích và deserialize JSON. |
| `MapOutputConverter` | `Map<String, Object>` | Chuyển JSON thành map khi cấu trúc chưa cố định thành DTO. |
| `ListOutputConverter` | `List<T>` | Chuyển output dạng danh sách phân tách theo quy tắc converter. |

Ví dụ dùng `MapOutputConverter` qua ChatClient:

~~~java
MapOutputConverter converter = new MapOutputConverter();

Map<String, Object> result = chatClient.prompt()
    .user("Trả về một object có khóa numbers chứa các số từ 1 đến 5.")
    .call()
    .entity(converter);
~~~

Ví dụ dùng `ListOutputConverter`:

~~~java
List<String> flavors = chatClient.prompt()
    .user("Liệt kê năm hương vị kem.")
    .call()
    .entity(new ListOutputConverter(new DefaultConversionService()));
~~~

`Map` linh hoạt khi trường dữ liệu thay đổi nhưng giảm mức an toàn kiểu và khiến code phải kiểm tra kiểu runtime. DTO thường phù hợp hơn khi ứng dụng có schema ổn định. `ListOutputConverter` có định dạng danh sách riêng; nếu cần danh sách object phức tạp, dùng `BeanOutputConverter` với `ParameterizedTypeReference<List<YourDto>>`.

Tên package, constructor và converter có sẵn phụ thuộc phiên bản Spring AI. Hãy kiểm tra API của dependency đang dùng trước khi sao chép ví dụ vào dự án.

## 8. Tự triển khai StructuredOutputConverter

Khi định dạng hoặc parser không phù hợp với converter dựng sẵn, có thể triển khai `StructuredOutputConverter<T>`:

~~~java
public record SupportTicket(
    String category,
    String priority,
    String summary
) {}

public class SupportTicketConverter
        implements StructuredOutputConverter<SupportTicket> {

    private final ObjectMapper objectMapper;

    public SupportTicketConverter(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public String getFormat() {
        return """
            Trả về duy nhất một JSON object theo cấu trúc:
            {
              "category": "billing|technical|account|other",
              "priority": "low|medium|high",
              "summary": "mô tả ngắn"
            }
            Không thêm markdown fence hoặc lời giải thích.
            """;
    }

    @Override
    public SupportTicket convert(String source) {
        try {
            return objectMapper.readValue(source, SupportTicket.class);
        } catch (JsonProcessingException ex) {
            throw new IllegalArgumentException(
                "Không thể chuyển output thành SupportTicket", ex
            );
        }
    }
}
~~~

Ví dụ này minh họa hợp đồng cơ bản: `getFormat()` hướng dẫn model trước lời gọi; `convert(...)` parse văn bản sau lời gọi. Trong dự án thật, nên dùng schema sinh từ kiểu đích hoặc một schema được quản lý tập trung để tránh prompt và parser lệch nhau.

Không nên viết converter quá dễ dãi theo cách xóa tùy tiện mọi ký tự cho đến khi parse thành công. Nếu cần hỗ trợ JSON nằm trong markdown fence, hãy chỉ chấp nhận một quy tắc trích xuất rõ ràng, kiểm tra cấu trúc và ghi nhận rằng đầu ra gốc không đúng định dạng mong đợi.

## 9. StructuredOutputConverter không phải provider-native structured output

Có hai cách tiếp cận có liên quan nhưng khác nhau:

| Cách tiếp cận | Cơ chế | Giới hạn |
|---|---|---|
| Prompt-based converter | Thêm hướng dẫn định dạng vào prompt, sau đó parse output. | Model có thể không tuân thủ; parse có thể thất bại. |
| Provider-native structured output | Gửi schema hoặc response format qua API của provider nếu được hỗ trợ. | Phụ thuộc model/provider và giới hạn schema của dịch vụ. |

`StructuredOutputConverter` chủ yếu cung cấp format instruction và phép chuyển đổi văn bản. Nó không tự ép provider chỉ được trả đúng schema. Ở các phiên bản Spring AI hỗ trợ, `ChatClient` có thể cung cấp cấu hình như `useProviderStructuredOutput()` để gửi schema ở cấp API.

Ví dụ minh họa khi phiên bản và provider hỗ trợ:

~~~java
ActorsFilms films = chatClient.prompt()
    .user("Tạo danh sách phim tiêu biểu của Tom Hanks.")
    .call()
    .entity(ActorsFilms.class, spec ->
        spec.useProviderStructuredOutput()
    );
~~~

Provider-native mode có thể tăng mức ràng buộc định dạng nhưng không thay thế kiểm tra nghiệp vụ. Cần xem danh sách provider/model hỗ trợ, giới hạn JSON Schema và phiên bản Spring AI trước khi bật.

Một số phiên bản còn có tùy chọn `validateSchema()` để kiểm tra response và thử phục hồi khi schema không hợp lệ. Cơ chế retry/validation có thể phát sinh thêm lời gọi model, độ trễ và chi phí. Không giả định tùy chọn này có trong mọi phiên bản hoặc hoạt động giống nhau ở mọi provider.

## 10. Phân biệt structured output với tool calling

Structured output dùng để nhận một kết quả có cấu trúc, ví dụ DTO hoặc JSON. Tool calling dùng để model yêu cầu ứng dụng thực hiện một hành động hoặc truy vấn công cụ.

| Structured output | Tool calling |
|---|---|
| Model trả dữ liệu theo schema để ứng dụng sử dụng. | Model phát ra yêu cầu gọi tool với tên và tham số. |
| Converter chuyển văn bản thành kiểu Java. | Spring AI/provider xử lý cấu trúc tool call và ứng dụng thực thi tool. |
| Thường dùng cho trích xuất, phân loại, tóm tắt có cấu trúc. | Dùng khi model cần tra cứu hoặc yêu cầu hành động qua công cụ. |

`StructuredOutputConverter` không phải cơ chế chuyển đổi tool call. Tool calling vốn có cấu trúc riêng trong API chat. Ứng dụng vẫn phải xác thực tên tool, tham số, quyền và tác động trước khi thực thi.

## 11. Xử lý lỗi và xác thực sau chuyển đổi

Một converter thành công chỉ cho biết output đã được chuyển thành kiểu đích. Nó không chứng minh dữ liệu đúng hoặc an toàn để dùng.

Nên thực hiện nhiều lớp kiểm tra:

1. Kiểm tra response và generation tồn tại.
2. Kiểm tra text không rỗng.
3. Chuyển đổi bằng converter và xử lý exception.
4. Kiểm tra trường bắt buộc, kiểu và miền giá trị.
5. Áp dụng Bean Validation hoặc validator miền nghiệp vụ.
6. Đối chiếu dữ liệu quan trọng với nguồn đáng tin cậy.
7. Chỉ sau đó mới lưu hoặc dùng dữ liệu để điều khiển luồng ứng dụng.

Ví dụ kiểm tra miền dữ liệu:

~~~java
public void validate(ProductSummary summary) {
    if (summary.productName() == null
            || summary.productName().isBlank()) {
        throw new IllegalArgumentException("Thiếu tên sản phẩm");
    }

    if (summary.stock() < 0) {
        throw new IllegalArgumentException("Số lượng tồn kho không hợp lệ");
    }

    if (summary.available() != (summary.stock() > 0)) {
        throw new IllegalArgumentException(
            "Trạng thái available không khớp số lượng tồn kho"
        );
    }
}
~~~

Nếu trường dữ liệu là enum, ID hoặc trạng thái quan trọng, hãy dùng allowlist và xác minh trong backend. Không tin một mã khách hàng, mã đơn hàng hoặc giá tiền chỉ vì model đã đưa nó vào DTO.

### 11.1. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `convert()` ném lỗi parse | Model thêm lời giải thích, markdown fence hoặc JSON không hợp lệ. | Kiểm tra raw output; cải thiện format instruction hoặc dùng parser có quy tắc rõ ràng. |
| Thiếu trường trong DTO | Model bỏ sót thuộc tính hoặc schema chưa diễn đạt đủ. | Xem schema, yêu cầu trường bắt buộc và validate sau parse. |
| Sai kiểu dữ liệu | Model trả chuỗi thay vì số/boolean hoặc định dạng ngày không hợp lệ. | Làm rõ schema, cấu hình Jackson và kiểm tra miền giá trị. |
| JSON hợp lệ nhưng sai nghiệp vụ | Model tạo giá trị có cú pháp đúng nhưng không có căn cứ. | Đối chiếu nguồn và chạy business validation. |
| `.entity()` thất bại khi model bị filter | Provider trả refusal hoặc nội dung không phải entity. | Phân loại finish reason/category và xử lý như policy stop. |
| Generic collection bị deserialize sai kiểu | Chỉ dùng raw `List.class` hoặc `Map.class`. | Dùng `ParameterizedTypeReference`. |

Khi lỗi chuyển đổi, lưu raw output chỉ khi chính sách dữ liệu cho phép; ưu tiên ghi request ID, model, converter type và loại lỗi. Không log prompt chứa dữ liệu nhạy cảm một cách mặc định.

## 12. Structured output và streaming

API `.entity(...)` của `ChatClient` yêu cầu response hoàn chỉnh và thuộc luồng `.call()`. `.stream()` phát các phần văn bản qua `Flux`; không thể chuyển từng chunk chưa hoàn chỉnh trực tiếp thành DTO theo cách `.entity(...)` làm.

Nếu vẫn cần streaming, có thể tích lũy nội dung rồi gọi converter sau khi luồng hoàn tất:

~~~java
BeanOutputConverter<ActorsFilms> converter =
    new BeanOutputConverter<>(ActorsFilms.class);

Mono<ActorsFilms> result = chatClient.prompt()
    .user(user -> user.text("""
        Tạo danh sách phim tiêu biểu của {actor}.
        {format}
        """)
        .param("actor", "Tom Hanks")
        .param("format", converter.getFormat()))
    .stream()
    .content()
    .collectList()
    .map(chunks -> String.join("", chunks))
    .map(converter::convert);
~~~

Cách này chỉ phát DTO sau khi đã nhận toàn bộ văn bản và parse thành công. Nếu stream lỗi giữa chừng, `collectList()` không phát kết quả hoàn chỉnh; lỗi cần được xử lý ở tầng gọi. Không parse từng chunk độc lập vì một chunk có thể chỉ chứa một phần JSON.

## 13. Kiểm thử converter

Converter nên được kiểm thử độc lập với model để xác nhận:

- `getFormat()` có chỉ dẫn về cấu trúc và trường cần thiết.
- `convert()` ánh xạ JSON hợp lệ thành đúng kiểu.
- JSON thiếu trường hoặc sai kiểu được xử lý theo chính sách.
- Output có markdown fence hoặc lời giải thích bị từ chối hay được xử lý theo quy tắc rõ ràng.
- Generic type được deserialize đúng.
- Validation nghiệp vụ từ chối giá trị ngoài miền cho phép.

Ví dụ unit test:

~~~java
class ProductSummaryConverterTest {

    private final BeanOutputConverter<ProductSummary> converter =
        new BeanOutputConverter<>(ProductSummary.class);

    @Test
    void convertsValidJson() {
        ProductSummary result = converter.convert("""
            {
              "productName": "Keyboard",
              "category": "Accessories",
              "stock": 12,
              "available": true
            }
            """);

        assertThat(result.productName()).isEqualTo("Keyboard");
        assertThat(result.stock()).isEqualTo(12);
        assertThat(result.available()).isTrue();
    }

    @Test
    void rejectsNonJsonText() {
        assertThatThrownBy(() -> converter.convert(
            "Đây là phần giải thích, không phải JSON."
        )).isInstanceOf(RuntimeException.class);
    }
}
~~~

Kiểu exception cụ thể phụ thuộc implementation và phiên bản converter. Trong test thực tế, nên kiểm tra exception contract của phiên bản đang dùng hoặc bọc lỗi converter trong exception miền riêng của ứng dụng.

Integration test với model thật nên đánh giá tỷ lệ parse thành công, độ chính xác trường, giá trị thiếu và độ bám nguồn. Không yêu cầu nội dung ngôn ngữ phải giống tuyệt đối giữa các lần chạy.

## 14. Bài tập thực hành

Xây dựng chức năng phân loại yêu cầu hỗ trợ khách hàng:

1. Tạo record `SupportTicket` gồm `category`, `priority` và `summary`.
2. Tạo `BeanOutputConverter<SupportTicket>`.
3. Dùng `getFormat()` để bổ sung hướng dẫn JSON vào `PromptTemplate`.
4. Gọi `ChatModel` và dùng `convert()` để chuyển output thành record.
5. Tạo một custom converter để kiểm soát cách xử lý định dạng riêng nếu cần.
6. Thử cùng tác vụ qua `ChatClient.call().entity(SupportTicket.class)`.
7. Thử output thiếu trường, sai enum, JSON lỗi và nội dung có markdown fence.
8. Thêm validation cho category, priority và summary.
9. Ghi nhận model, converter, tỷ lệ parse thành công và lỗi theo loại.

Kết quả cần có là dữ liệu Java có cấu trúc, có kiểm tra sau parse và có cách xử lý rõ ràng khi model không tuân thủ định dạng.

## 15. Những điểm cần nhớ

- `StructuredOutputConverter<T>` kết hợp `FormatProvider` và `Converter<String, T>`.
- `getFormat()` cung cấp format instruction trước lời gọi model.
- `convert(...)` chuyển văn bản model trả về thành kiểu Java sau lời gọi.
- `BeanOutputConverter` tạo hướng dẫn JSON từ class/record hoặc `ParameterizedTypeReference`.
- `ChatClient.call().entity(...)` thực hiện tích hợp converter ở mức API cao.
- Dùng `responseEntity(...)` khi cần cả object đã parse và `ChatResponse` gốc.
- Prompt-based structured output không bảo đảm model luôn tuân thủ schema.
- Provider-native structured output và schema validation là các khả năng bổ sung, phụ thuộc phiên bản/provider.
- `.entity(...)` là API call hoàn chỉnh; streaming cần tích lũy response rồi mới convert.
- Parse thành công không đồng nghĩa dữ liệu đúng; luôn xác thực kiểu, miền giá trị, quyền và quy tắc nghiệp vụ.

## Tài liệu tham khảo

- [Spring AI — Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output.html)
- [Spring AI — Output Converters](https://docs.spring.io/spring-ai/reference/api/structured-output/converters.html)
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
