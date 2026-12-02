# BeanOutputConverter, ListOutputConverter và MapOutputConverter

Ứng dụng Spring AI thường cần kết quả có cấu trúc để tiếp tục xử lý bằng Java: một đối tượng chứa thông tin sản phẩm, một danh sách nhãn hoặc một tập thuộc tính dạng key/value. Nếu chỉ yêu cầu model trả lời bằng văn bản tự do, ứng dụng phải tự phân tích chuỗi và đối mặt với nhiều biến thể về dấu câu, định dạng hoặc cách diễn đạt.

Spring AI cung cấp các output converter để chuyển văn bản model sinh ra thành kiểu dữ liệu Java. `BeanOutputConverter` phù hợp với một bean hoặc record có cấu trúc xác định; `ListOutputConverter` phù hợp với danh sách giá trị đơn giản; `MapOutputConverter` phù hợp với dữ liệu dạng map có các khóa linh hoạt. Các converter có thể cung cấp hướng dẫn định dạng để đưa vào prompt, sau đó chuyển đổi nội dung response thành đối tượng Java.

Các converter hỗ trợ quá trình chuyển đổi, nhưng không bảo đảm model luôn trả dữ liệu hợp lệ hoặc đúng nghiệp vụ. Ứng dụng vẫn cần xác thực cấu trúc, giá trị và quyền sử dụng kết quả trước khi lưu hoặc thực hiện hành động.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của structured output và output converter trong Spring AI.
- Chọn `BeanOutputConverter`, `ListOutputConverter` hoặc `MapOutputConverter` theo hình dạng dữ liệu.
- Dùng `getFormat()` để thêm hướng dẫn định dạng vào prompt.
- Chuyển nội dung từ `ChatResponse` thành Java object, `List` hoặc `Map`.
- Dùng `ChatClient` với `.entity(...)` khi cần ánh xạ trực tiếp sang kiểu bean.
- Xử lý lỗi parse, thiếu trường, sai kiểu và giá trị ngoài hợp đồng.
- Kết hợp converter với validation, bảo mật và kiểm thử đầu ra không tất định.

## 1. Structured output và output converter

### Vì sao cần đầu ra có cấu trúc?

Giả sử một tính năng cần phân loại yêu cầu hỗ trợ thành nhãn, trích xuất thông tin đơn hàng hoặc tạo bản tóm tắt có các trường cố định. Nếu model trả lời bằng đoạn văn tự do, code phải đoán phần nào là nhãn, ngày tháng, số tiền hoặc danh sách.

Đầu ra có cấu trúc giúp xác định rõ hình dạng dữ liệu mong muốn, ví dụ:

```json
{
  "orderId": "DH-1024",
  "status": "DELIVERY_DELAYED",
  "daysLate": 2
}
```

Ứng dụng có thể ánh xạ dữ liệu này sang Java record hoặc object để tiếp tục xác thực và xử lý. Cấu trúc rõ ràng giúp giảm công việc phân tích chuỗi thủ công và làm hợp đồng giữa model với ứng dụng dễ kiểm thử hơn.

### Output converter làm gì?

Các converter của Spring AI thường thực hiện hai nhiệm vụ:

1. Cung cấp chỉ dẫn định dạng để ứng dụng đưa vào prompt, thường thông qua `getFormat()`.
2. Chuyển văn bản model sinh ra thành kiểu Java đích thông qua `convert(...)`.

Một luồng tổng quát:

```mermaid
flowchart TD
    A[Định nghĩa kiểu dữ liệu Java] --> B[Output converter]
    B --> C[getFormat: hướng dẫn định dạng]
    C --> D[Prompt]
    D --> E[ChatModel / ChatClient]
    E --> F[ChatResponse]
    F --> G[Văn bản model sinh]
    G --> H[convert]
    H --> I[Java object / List / Map]
    I --> J[Validation nghiệp vụ]
```

Converter không phải cơ chế huấn luyện model và cũng không phải một bảo đảm tuyệt đối về JSON schema. Model vẫn có thể trả dữ liệu thiếu, sai kiểu, thêm lời giải thích hoặc từ chối yêu cầu. Phần chuyển đổi có thể thất bại nếu nội dung không phù hợp định dạng mà converter mong đợi.

## 2. Chọn converter phù hợp

| Converter | Kiểu kết quả | Khi nên dùng | Hạn chế chính |
|---|---|---|---|
| `BeanOutputConverter<T>` | Java bean/record có schema xác định | Đầu ra gồm các trường có tên và kiểu rõ ràng | Cần định nghĩa kiểu dữ liệu; vẫn phải validate giá trị |
| `ListOutputConverter` | `List<String>` hoặc danh sách giá trị đơn giản theo format của converter | Danh sách tên, nhãn hoặc mục văn bản ngắn | Không phù hợp cho danh sách object lồng nhau hoặc phần tử có delimiter phức tạp |
| `MapOutputConverter` | `Map<String, Object>` | Các cặp key/value linh hoạt, cấu trúc không cố định hoàn toàn | Ít ràng buộc kiểu hơn bean; code phải kiểm tra key và kiểu value |

Hãy chọn theo hợp đồng của ứng dụng:

- Nếu biết trước tên trường và kiểu dữ liệu, ưu tiên bean/record.
- Nếu chỉ cần một danh sách chuỗi đơn giản, dùng list converter.
- Nếu các khóa thay đổi theo dữ liệu nhưng vẫn cần object key/value, cân nhắc map converter.
- Nếu cần danh sách các object có schema, tạo một bean bao ngoài chứa `List<Item>` rồi dùng `BeanOutputConverter`.

Không chọn `MapOutputConverter` chỉ vì nó linh hoạt nếu ứng dụng thực tế cần các trường cố định. Kiểu dữ liệu rõ ràng giúp compiler, validation và người bảo trì hiểu hợp đồng tốt hơn.

## 3. `BeanOutputConverter`: chuyển thành bean hoặc record

### Định nghĩa kiểu dữ liệu đích

`BeanOutputConverter<T>` dùng kiểu Java đích để tạo hướng dẫn định dạng và chuyển JSON-like output thành object. Một record phù hợp cho response bất biến:

```java
public record ProductSummary(
    String name,
    String category,
    BigDecimal price,
    List<String> highlights
) {}
```

Kiểu đích nên có tên trường rõ nghĩa và kiểu dữ liệu phù hợp. Dùng `BigDecimal` cho giá tiền thay vì `double` nếu ứng dụng cần xử lý số tiền chính xác. Nếu một trường có thể không xuất hiện, hãy xác định rõ nó là nullable hay có giá trị mặc định theo hợp đồng.

### Tạo converter và lấy format instruction

```java
BeanOutputConverter<ProductSummary> converter =
    new BeanOutputConverter<>(ProductSummary.class);

String formatInstructions = converter.getFormat();
```

`getFormat()` trả về phần hướng dẫn định dạng dựa trên kiểu Java. Ứng dụng đưa nội dung này vào prompt để model biết cần trả dữ liệu theo cấu trúc nào.

### Gọi `ChatModel` và convert response

```java
String template = """
    Trích xuất thông tin sản phẩm từ mô tả sau.
    Không tự tạo giá hoặc thuộc tính không có trong mô tả.

    Mô tả:
    {description}

    {format}
    """;

Prompt prompt = new PromptTemplate(template, Map.of(
    "description", validatedDescription,
    "format", converter.getFormat()
)).create();

ChatResponse response = chatModel.call(prompt);
String modelText = response.getResult().getOutput().getText();
ProductSummary summary = converter.convert(modelText);
```

Ví dụ minh họa cách kết hợp `PromptTemplate`, `ChatModel` và `BeanOutputConverter`. `validatedDescription` phải được kiểm tra quyền sử dụng và giới hạn kích thước trước khi tạo prompt. Trong code production, cũng cần kiểm tra response, result và output không null trước khi lấy text.

### Dùng `ChatClient` để ánh xạ trực tiếp

Với `ChatClient`, có thể yêu cầu kết quả dưới dạng bean bằng `.entity(ProductSummary.class)`:

```java
ProductSummary summary = chatClient.prompt()
    .system("Trích xuất dữ liệu sản phẩm chính xác từ mô tả được cung cấp.")
    .user(user -> user.text("Mô tả sản phẩm: {description}")
        .param("description", validatedDescription))
    .call()
    .entity(ProductSummary.class);
```

Đây là cách ngắn gọn khi kiểu đích đã biết. `ChatClient` sử dụng cơ chế structured output phù hợp để chuyển response sang kiểu yêu cầu. Nếu cần kiểm soát tường minh converter hoặc format instructions, có thể tạo `BeanOutputConverter` như ví dụ trước, chèn `getFormat()` vào prompt rồi gọi `convert(...)` trên nội dung response.

### Bean có lồng nhau và danh sách object

`BeanOutputConverter` hữu ích khi object chứa các kiểu lồng nhau hoặc danh sách. Ví dụ:

```java
public record OrderExtraction(
    String orderId,
    String customerName,
    List<OrderItem> items,
    DeliveryInfo delivery
) {}

public record OrderItem(
    String sku,
    int quantity
) {}

public record DeliveryInfo(
    LocalDate expectedDate,
    String status
) {}
```

Kiểu phức tạp cần được hỗ trợ bởi cơ chế JSON/Jackson và converter của phiên bản đang dùng. Với `LocalDate`, enum hoặc kiểu tùy chỉnh, hãy kiểm tra cấu hình Jackson/format phù hợp và viết test chuyển đổi. Không giả định model luôn tạo ngày hoặc enum đúng chỉ vì schema có mô tả.

## 4. `ListOutputConverter`: chuyển thành danh sách giá trị đơn giản

`ListOutputConverter` phù hợp khi ứng dụng cần danh sách phần tử đơn giản, thường là chuỗi. Converter nhận `ConversionService` để hỗ trợ chuyển đổi giá trị theo cơ chế Spring.

### Tạo converter

```java
ListOutputConverter converter =
    new ListOutputConverter(new DefaultConversionService());

String formatInstructions = converter.getFormat();
```

Format instructions mô tả cách model nên biểu diễn danh sách theo format mà converter mong đợi. Với converter này, hãy xem nội dung `getFormat()` của phiên bản Spring AI đang dùng thay vì tự viết một format khác rồi giả định parser sẽ hiểu giống nhau.

### Ví dụ trích xuất danh sách

```java
String template = """
    Liệt kê các thành phần công nghệ được nhắc tới trong đoạn văn.
    Chỉ đưa các tên thành phần, không giải thích.

    Đoạn văn:
    {text}

    {format}
    """;

Prompt prompt = new PromptTemplate(template, Map.of(
    "text", validatedText,
    "format", converter.getFormat()
)).create();

ChatResponse response = chatModel.call(prompt);
String modelText = response.getResult().getOutput().getText();
List<String> technologies = converter.convert(modelText);
```

Kết quả có thể là danh sách như `Spring Boot`, `Spring AI`, `PostgreSQL`. Converter thực hiện việc chuyển văn bản sang `List<String>` theo format của nó.

### Khi nào không nên dùng ListOutputConverter?

Không nên dùng converter danh sách đơn giản cho các trường hợp:

- Mỗi phần tử gồm nhiều trường như `name`, `quantity`, `price`.
- Giá trị phần tử có thể chứa dấu phân cách mà format sử dụng.
- Danh sách cần nested object hoặc schema riêng cho từng phần tử.
- Ứng dụng cần phân biệt rõ `null`, chuỗi rỗng và phần tử bị thiếu.

Với danh sách object, tạo record bao ngoài:

```java
public record OrderItemList(List<OrderItem> items) {}
```

Sau đó dùng `BeanOutputConverter<OrderItemList>` để yêu cầu JSON có trường `items`. Cách này biểu diễn danh sách và từng phần tử bằng schema rõ ràng hơn.

## 5. `MapOutputConverter`: chuyển thành Map

`MapOutputConverter` phù hợp khi cần dữ liệu key/value linh hoạt và không muốn định nghĩa một bean riêng cho mọi biến thể. Kết quả thường được xử lý dưới dạng `Map<String, Object>`.

### Tạo converter và lấy format

```java
MapOutputConverter converter = new MapOutputConverter();
String formatInstructions = converter.getFormat();
```

### Ví dụ trích xuất thuộc tính linh hoạt

```java
String template = """
    Trích xuất các thuộc tính được nêu rõ trong mô tả.
    Không tự suy đoán trường không có dữ liệu.

Mô tả:
    {description}

{format}
    """;

Prompt prompt = new PromptTemplate(template, Map.of(
    "description", validatedDescription,
    "format", converter.getFormat()
)).create();

ChatResponse response = chatModel.call(prompt);
String modelText = response.getResult().getOutput().getText();
Map<String, Object> attributes = converter.convert(modelText);
```

Ứng dụng có thể nhận các cặp như `color -> "black"`, `capacity -> 512` hoặc `features -> [...]`, tùy dữ liệu model trả về. Kiểu runtime của value có thể là string, number, boolean, map hoặc list theo nội dung JSON và cấu hình Jackson.

### Kiểm tra map trước khi sử dụng

Không nên ép kiểu trực tiếp mà không kiểm tra:

```java
Object capacityValue = attributes.get("capacity");
if (!(capacityValue instanceof Number capacity)) {
    throw new InvalidModelOutputException("capacity must be numeric");
}

int capacityValueInUnits = capacity.intValue();
if (capacityValueInUnits <= 0) {
    throw new InvalidModelOutputException("capacity must be positive");
}
```

Tên khóa và kiểu dữ liệu phải được kiểm tra theo hợp đồng ứng dụng. Nếu tập khóa thực tế đã ổn định, hãy cân nhắc chuyển map sang record/bean để tăng độ an toàn kiểu và khả năng bảo trì.

## 6. Đưa format instructions vào prompt đúng cách

Các converter cung cấp `getFormat()` để ứng dụng chèn hướng dẫn định dạng vào prompt. Nên đặt phần này gần yêu cầu đầu ra và giữ chỉ dẫn nghiệp vụ rõ ràng.

Một cấu trúc prompt tổng quát:

```text
Vai trò và nguyên tắc:
{systemPolicy}

Nhiệm vụ:
{task}

Dữ liệu đầu vào:
{input}

Yêu cầu định dạng đầu ra:
{format}
```

Trong Spring AI, có thể render bằng `PromptTemplate` hoặc dùng callback của `ChatClient`:

```java
BeanOutputConverter<ProductSummary> converter =
    new BeanOutputConverter<>(ProductSummary.class);

String modelText = chatClient.prompt()
    .system("Chỉ sử dụng dữ kiện được cung cấp; không tự tạo giá trị.")
    .user(user -> user.text("""
        Trích xuất sản phẩm từ mô tả sau:
        {description}

        {format}
        """)
        .param("description", validatedDescription)
        .param("format", converter.getFormat()))
    .call()
    .content();

ProductSummary result = converter.convert(modelText);
```

Ví dụ này minh họa cách tự quản lý converter: chèn `getFormat()` vào prompt, lấy nội dung thô bằng `.content()` rồi gọi `convert(...)`. Cách ngắn hơn là bỏ phần format thủ công và dùng `.call().entity(ProductSummary.class)`; API này tự chọn cơ chế chuyển đổi theo kiểu đích. Không cần áp dụng cả hai cách trong cùng một request.

## 7. So sánh cách sử dụng ba converter

| Tiêu chí | BeanOutputConverter | ListOutputConverter | MapOutputConverter |
|---|---|---|---|
| Hình dạng dữ liệu | Object có trường cố định | Danh sách giá trị đơn giản | Object key/value linh hoạt |
| Kiểu Java | Record/bean `T` | `List<String>` | `Map<String, Object>` |
| Mô tả schema | Dựa trên kiểu đích | Hướng dẫn format danh sách | Hướng dẫn format map |
| Validation | Theo từng field của bean | Theo từng phần tử | Theo key và kiểu value |
| Phù hợp với nested data | Có thể, nếu kiểu được hỗ trợ | Không phù hợp | Có thể có nested value nhưng cần kiểm tra runtime type |
| Hợp đồng lâu dài | Rõ và ổn định | Tốt cho danh sách phẳng | Linh hoạt nhưng ít an toàn kiểu |

Quy tắc chọn nhanh:

- Dùng bean khi ứng dụng biết trước các trường cần nhận.
- Dùng list cho một danh sách phẳng các giá trị đơn giản.
- Dùng map khi cấu trúc key/value thực sự thay đổi theo loại dữ liệu.
- Dùng bean bao ngoài chứa list khi cần danh sách object.

## 8. Xử lý lỗi chuyển đổi

Structured output vẫn là nội dung do model sinh ra. Một response có thể không parse được hoặc parse được nhưng không hợp lệ về nghiệp vụ.

Các tình huống thường gặp:

- Model trả lời bằng văn xuôi thay vì JSON hoặc format được yêu cầu.
- JSON bị thiếu dấu ngoặc, dấu phẩy hoặc dấu nháy.
- Bean thiếu trường bắt buộc hoặc có kiểu không đúng.
- List có phần tử rỗng, trùng lặp hoặc không nằm trong danh sách cho phép.
- Map thiếu khóa cần thiết hoặc value có kiểu không mong đợi.
- Model thêm nội dung giải thích ngoài phần dữ liệu.
- Response bị cắt do output token limit hoặc lỗi giữa stream.
- Model từ chối yêu cầu hoặc không có dữ liệu phù hợp.

Nên phân biệt hai giai đoạn:

1. **Parse/conversion**: văn bản có chuyển thành kiểu Java được không?
2. **Validation**: dữ liệu đã chuyển đổi có thỏa hợp đồng và quy tắc nghiệp vụ không?

Parse thành công không đồng nghĩa dữ liệu đúng. Ví dụ, `daysLate = -5` có thể là số nguyên hợp lệ về cú pháp nhưng không hợp lệ với quy tắc ứng dụng.

### Chuẩn hóa lỗi

Có thể bắt lỗi conversion ở adapter/service và chuyển thành exception của ứng dụng:

```java
try {
    return converter.convert(modelText);
} catch (RuntimeException ex) {
    throw new InvalidModelOutputException(
        "Model response could not be converted to the expected structure", ex);
}
```

Tên `InvalidModelOutputException` là exception minh họa do ứng dụng định nghĩa. Không nên catch rồi trả object rỗng hoặc giá trị mặc định mà không thông báo; điều đó có thể khiến dữ liệu sai được lưu như kết quả hợp lệ.

### Có nên yêu cầu model sinh lại?

Có thể thử lại với chỉ dẫn sửa lỗi khi conversion thất bại, nhưng cần giới hạn số lần và chi phí. Chỉ gửi phần lỗi cần thiết, không đưa secret hoặc dữ liệu nhạy cảm vào thông báo sửa. Không retry lỗi xác thực, model không tồn tại hoặc request vượt context window mà không thay đổi cấu hình/request.

## 9. Validation sau khi convert

Với bean/record, có thể dùng Jakarta Bean Validation hoặc kiểm tra thủ công theo hợp đồng domain. Ví dụ:

```java
public record ProductSummary(
    @NotBlank String name,
    @NotBlank String category,
    @NotNull @DecimalMin("0.0") BigDecimal price,
    @NotEmpty List<@NotBlank String> highlights
) {}
```

Sau khi converter tạo object, ứng dụng cần gọi validator hoặc dùng một service xác thực tương đương. Các annotation chỉ có tác dụng khi validation được thực thi và dependency phù hợp đã được cấu hình.

Với list, kiểm tra số lượng phần tử, phần tử rỗng, trùng lặp và tập giá trị được phép. Với map, kiểm tra tập khóa, kiểu value, miền số và kích thước nested collection. Với mọi kiểu, kiểm tra quan hệ giữa các trường nếu có, ví dụ ngày kết thúc không trước ngày bắt đầu.

Không dùng model output trực tiếp làm:

- SQL, tên bảng hoặc biểu thức truy vấn chưa được kiểm soát.
- URL hoặc địa chỉ đích để backend tự gọi.
- Quyết định cấp quyền, hoàn tiền hoặc thay đổi trạng thái nhạy cảm.
- Tool arguments có tác động bên ngoài mà chưa kiểm tra.

Backend phải xác minh quyền, dữ liệu và hành động bằng logic của ứng dụng.

## 10. Bảo mật khi dùng structured output

Đầu ra có cấu trúc không loại bỏ prompt injection hoặc dữ liệu giả mạo. Model có thể điền trường bằng nội dung bị tài liệu đầu vào điều khiển. Một JSON parse thành công vẫn có thể chứa dữ liệu không an toàn.

Các nguyên tắc cần giữ:

- Chỉ đưa dữ liệu mà người dùng được phép truy cập vào prompt.
- Không đưa API key, token hoặc bí mật vào prompt hay schema.
- Coi nội dung tài liệu và user input là dữ liệu không đáng tin cậy.
- Xác thực enum, số tiền, ID, URL và các trường có tác động nghiệp vụ.
- Giới hạn độ dài chuỗi, số phần tử và kích thước map sau khi convert.
- Không thực thi tool hoặc hành động chỉ vì model tạo ra một object hợp lệ về cú pháp.
- Không log toàn bộ response nếu có dữ liệu cá nhân hoặc bí mật.

## 11. Kiểm thử output converter

### Unit test converter

Với `BeanOutputConverter`, kiểm tra JSON hợp lệ chuyển thành đúng record, trường thiếu hoặc sai kiểu được xử lý như dự kiến, và giá trị không hợp lệ bị validation từ chối.

Với `ListOutputConverter`, kiểm tra danh sách rỗng, một phần tử, nhiều phần tử, khoảng trắng, phần tử trùng và dữ liệu chứa dấu phân cách. Hãy dùng format mà converter cung cấp và xác nhận các trường hợp đặc biệt không làm tách sai phần tử.

Với `MapOutputConverter`, kiểm tra map có nhiều kiểu value, nested map/list nếu được hỗ trợ, khóa thiếu và kiểu value không đúng hợp đồng.

### Kiểm thử prompt format

Kiểm tra `getFormat()` đã được chèn vào prompt đúng vị trí, dữ liệu đầu vào không ghi đè format instructions và system policy vẫn tách biệt với nội dung người dùng.

### Integration test với model

Dùng provider test có giới hạn chi phí và dữ liệu tổng hợp. Xác nhận model có thể trả đầu ra convert được cho các tình huống đại diện. Không nên so sánh toàn bộ văn bản raw với một chuỗi cố định vì output LLM không tất định; hãy kiểm tra schema, trường bắt buộc và điều kiện nghiệp vụ.

### Kiểm thử lỗi

Kiểm tra response rỗng, output bị cắt, JSON lỗi, từ chối yêu cầu, provider timeout và usage metadata thiếu. Xác nhận ứng dụng trả lỗi có ý nghĩa, không lưu object dở dang và không lộ nội dung nhạy cảm.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Dùng converter nhưng không đưa format vào prompt | Model không biết cấu trúc mong muốn | Chèn `getFormat()` hoặc dùng API entity tự động |
| Nghĩ converter ép model luôn trả đúng schema | Response vẫn có thể sai hoặc không parse được | Xử lý lỗi và validate sau convert |
| Dùng ListOutputConverter cho danh sách object | Mất cấu trúc trường của từng phần tử | Dùng bean chứa `List<Item>` |
| Dùng Map cho schema đã ổn định | Mất an toàn kiểu và dễ sai tên key | Dùng record/bean rõ ràng |
| Không kiểm tra kiểu value trong map | ClassCastException hoặc logic sai | Kiểm tra `instanceof` và miền giá trị |
| Coi parse thành công là hợp lệ nghiệp vụ | Có thể lưu dữ liệu sai | Chạy validation/domain checks |
| Retry vô hạn khi JSON lỗi | Tăng chi phí và độ trễ | Giới hạn retry, ghi nhận loại lỗi |
| Log toàn bộ model output | Có thể lộ dữ liệu nhạy cảm | Log trạng thái, loại lỗi và metadata đã lọc |

## 13. Quy trình chọn và triển khai converter

Khi thiết kế một endpoint cần structured output, có thể làm theo thứ tự:

1. Xác định kiểu dữ liệu ứng dụng cần nhận và hợp đồng đầu ra.
2. Chọn bean, list hay map theo hình dạng dữ liệu.
3. Định nghĩa Java type rõ ràng nếu dùng `BeanOutputConverter`.
4. Tạo converter và lấy format instructions bằng `getFormat()`.
5. Chèn format vào prompt hoặc dùng `.entity(...)` của `ChatClient` khi phù hợp.
6. Gọi model và lấy response content.
7. Convert nội dung sang kiểu Java.
8. Validate cấu trúc, giá trị và quy tắc domain.
9. Chuẩn hóa lỗi conversion và giới hạn số lần thử lại.
10. Kiểm thử với dữ liệu hợp lệ, dữ liệu biên và response sai định dạng.
11. Theo dõi tỷ lệ conversion thành công, lỗi validation, model và prompt version.

## Kết luận

`BeanOutputConverter`, `ListOutputConverter` và `MapOutputConverter` giúp chuyển nội dung model sinh ra thành các kiểu dữ liệu Java phù hợp với ứng dụng Spring AI. Bean converter dành cho object có cấu trúc xác định; list converter dành cho danh sách giá trị đơn giản; map converter dành cho dữ liệu key/value linh hoạt.

Hãy dùng `getFormat()` để đưa chỉ dẫn định dạng vào prompt hoặc tận dụng `.entity(...)` của `ChatClient` khi cần ánh xạ sang bean. Sau khi convert, luôn xác thực kiểu, trường, miền giá trị và quy tắc nghiệp vụ. Structured output làm hợp đồng dữ liệu rõ ràng hơn, còn độ tin cậy cuối cùng vẫn phụ thuộc vào kiểm tra của ứng dụng.
