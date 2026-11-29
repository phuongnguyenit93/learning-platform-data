# Lấy nội dung, ChatResponse hoặc đối tượng Java từ kết quả

Sau khi gọi `ChatClient`, ứng dụng có thể lấy phần văn bản model tạo ra, nhận toàn bộ `ChatResponse` để kiểm tra generation và metadata, hoặc ánh xạ kết quả vào một kiểu Java như record/DTO. Chọn cách lấy kết quả theo nhu cầu của tầng nghiệp vụ: nội dung text phù hợp khi chỉ cần hiển thị câu trả lời; `ChatResponse` phù hợp khi cần thông tin chi tiết của lần sinh; đối tượng Java phù hợp khi kết quả phải đi tiếp vào logic có cấu trúc.

Spring AI cung cấp API fluent để xây dựng prompt và thực hiện lời gọi. Sau `.call()`, `ChatClient` trả về response specification cho phép đọc kết quả theo nhiều cách. Việc ánh xạ sang Java giúp giảm thao tác parse thủ công, nhưng không bảo đảm dữ liệu đúng nghiệp vụ. Ứng dụng vẫn phải kiểm tra kiểu, trường bắt buộc, giá trị hợp lệ và các điều kiện an toàn trước khi sử dụng.

## 1. Ba cách đọc kết quả từ ChatClient

Với một prompt đơn giản, có thể lấy kết quả theo ba dạng:

| Cách lấy | API thường dùng | Khi phù hợp |
|---|---|---|
| Nội dung văn bản | `.call().content()` | Hiển thị câu trả lời hoặc chuyển text sang tầng trình bày |
| Phản hồi đầy đủ | `.call().chatResponse()` | Cần generation, finish reason, usage hoặc metadata do provider trả về |
| Đối tượng Java | `.call().entity(MyDto.class)` | Cần dữ liệu có cấu trúc để xử lý tiếp trong nghiệp vụ |

Ví dụ chung:

```java
// 1. Chỉ lấy text
String content = chatClient.prompt()
        .user("Giải thích constructor injection trong Spring bằng hai câu.")
        .call()
        .content();

// 2. Lấy ChatResponse
ChatResponse response = chatClient.prompt()
        .user("Nêu ba ưu điểm của Spring Boot.")
        .call()
        .chatResponse();

// 3. Ánh xạ thành kiểu Java
TicketSummary summary = chatClient.prompt()
        .user("Tóm tắt ticket sau: Không đăng nhập được sau khi đổi mật khẩu.")
        .call()
        .entity(TicketSummary.class);
```

Các ví dụ là ba cách gọi độc lập. Mỗi đoạn gọi model một lần; nếu cần dùng nhiều dạng của cùng một lần gọi, hãy giữ response specification hoặc `ChatResponse` đã nhận thay vì gọi lại model chỉ để đọc thêm một trường. Các phương thức và converter cụ thể có thể thay đổi theo phiên bản Spring AI, vì vậy hãy đối chiếu API của phiên bản trong dự án.

## 2. Lấy nội dung text bằng `content()`

`content()` là cách ngắn gọn khi tầng nghiệp vụ chỉ cần phần văn bản mà assistant tạo ra. Nó giúp tránh phải đi qua các lớp `ChatResponse`, `Generation` và `AssistantMessage` cho trường hợp đơn giản.

```java
String answer = chatClient.prompt()
        .system("Bạn là trợ lý Java. Trả lời bằng tiếng Việt, dễ hiểu.")
        .user("Interface trong Java dùng để làm gì?")
        .call()
        .content();
```

Kết quả thường là text của generation được chọn theo hành vi mặc định của client. `content()` không phải toàn bộ response: nó không phải nơi để đọc mọi metadata, usage hoặc finish reason. Nếu ứng dụng cần các thông tin đó, hãy dùng `chatResponse()`.

### 2.1. Xử lý nội dung rỗng

Không nên mặc định rằng model luôn trả về một chuỗi có nội dung. Kết quả có thể rỗng, thiếu generation hoặc lời gọi có thể ném exception do provider, timeout hay request không hợp lệ.

```java
String answer = chatClient.prompt()
        .user(question)
        .call()
        .content();

if (answer == null || answer.isBlank()) {
    throw new IllegalStateException("Model không trả về nội dung văn bản");
}
```

Trong ứng dụng thật, nên chuyển lỗi thành mã lỗi nghiệp vụ phù hợp, ghi log đã làm sạch và quyết định có cho phép retry hay không. Không trả stack trace, credential hoặc payload nhạy cảm cho client.

### 2.2. Khi nào không nên chỉ lấy content?

Nếu cần hiển thị token usage, đo chi phí, kiểm tra finish reason, lưu model ID hoặc phân biệt phản hồi bị cắt, chỉ lấy content sẽ làm mất thông tin cần thiết. Trong trường hợp đó, lấy `ChatResponse` và trích text từ generation cùng metadata liên quan.

## 3. Lấy `ChatResponse` để đọc generation và metadata

`ChatResponse` là cấu trúc phản hồi ở mức Spring AI. Nó thường chứa một hoặc nhiều `Generation` cùng metadata của lần gọi. Mỗi generation có output, thường là `AssistantMessage`; metadata có thể mang thông tin như usage, finish reason hoặc dữ liệu do provider cung cấp.

```java
ChatResponse response = chatClient.prompt()
        .user("Giải thích ngắn gọn bean trong Spring là gì.")
        .call()
        .chatResponse();

if (response == null || response.getResult() == null) {
    throw new IllegalStateException("Không có generation trong ChatResponse");
}

String answer = response.getResult().getOutput().getText();
```

Đoạn code minh họa cách truy cập generation được chọn trong các phiên bản Spring AI phổ biến. Nếu cần xử lý tất cả generation, dùng API danh sách kết quả tương ứng của phiên bản đang cài đặt. Không giả định mọi provider luôn trả cùng số generation hoặc cùng loại metadata.

### 3.1. Phân biệt response, generation và output

| Thành phần | Ý nghĩa |
|---|---|
| `ChatResponse` | Kết quả tổng thể của lần gọi chat, gồm danh sách generation và metadata |
| `Generation` | Một phương án sinh nội dung từ model |
| `AssistantMessage` | Message đầu ra của assistant trong generation |
| Text output | Nội dung văn bản được tạo, nếu output có text |
| Response metadata | Thông tin kỹ thuật/usage do Spring AI hoặc provider cung cấp |

Khi dùng response đầy đủ, hãy xác định rõ ứng dụng cần trường nào. Đừng lưu toàn bộ object vào database nếu chỉ cần content, model ID và một vài usage field. Chỉ giữ metadata phục vụ nghiệp vụ, kiểm toán hoặc quan sát.

### 3.2. Đọc metadata khi có

Ví dụ truy cập metadata tổng thể:

```java
ChatResponse response = chatClient.prompt()
        .user("Tóm tắt khái niệm dependency injection.")
        .call()
        .chatResponse();

ChatResponseMetadata metadata = response.getMetadata();
Usage usage = metadata.getUsage();
String model = metadata.getModel();
```

Tên kiểu, accessor và trường thực tế phụ thuộc phiên bản Spring AI cùng provider integration. Ví dụ chỉ minh họa nhóm thông tin cần xem; hãy dùng API được cung cấp bởi dependency hiện tại. Usage hoặc model ID có thể không có trong một số response. Xử lý trường thiếu như dữ liệu không có, không tự gán số token bằng zero hoặc suy đoán model từ cấu hình nếu cần ghi nhận model thực tế.

### 3.3. Finish reason và phản hồi bị giới hạn

Một số provider trả finish reason để cho biết model hoàn tất bình thường, dừng theo stop sequence, chạm giới hạn token hoặc kết thúc vì một lý do khác. Tên enum và cách ánh xạ có thể khác giữa provider.

Nếu ứng dụng cần bảo đảm nội dung đầy đủ, hãy kiểm tra finish reason khi có và đặt giới hạn output phù hợp. Không mặc định text có vẻ kết thúc bằng dấu chấm là đã hoàn chỉnh; model có thể bị cắt giữa chừng mà nội dung vẫn đọc được.

## 4. Ánh xạ kết quả thành một đối tượng Java

Khi response cần đi vào nghiệp vụ, có thể dùng `entity(Class<T>)` để chuyển nội dung model thành DTO hoặc record. Ví dụ định nghĩa kiểu:

```java
public record TicketSummary(
        String category,
        boolean urgent,
        String summary) {}
```

Sau đó yêu cầu model trả kết quả theo cấu trúc mong muốn:

```java
TicketSummary result = chatClient.prompt()
        .system("""
                Phân loại ticket vào một trong các nhóm: billing, technical, account.
                Nếu không đủ dữ kiện, chọn category là unknown.
                Trả về dữ liệu phù hợp với các trường category, urgent và summary.
                """)
        .user("Ticket: Không đăng nhập được sau khi đặt lại mật khẩu.")
        .call()
        .entity(TicketSummary.class);
```

`entity()` sử dụng cơ chế chuyển đổi/structured output converter mà Spring AI cung cấp hoặc được cấu hình cho client. Tùy model/provider, việc tạo JSON có thể dựa vào prompt, JSON mode hoặc schema-constrained output. Chỉ ánh xạ thành công không có nghĩa model đã tuân thủ mọi quy tắc nghiệp vụ.

### 4.1. Dùng record hay class DTO?

Record phù hợp với kết quả bất biến, cấu trúc nhỏ và constructor dựa trên các thành phần record. Class DTO phù hợp khi cần setter, builder hoặc tích hợp validation theo cách của dự án. Chọn kiểu dữ liệu dễ kiểm tra và không chứa hành vi nghiệp vụ phức tạp.

Tránh đưa entity JPA hoặc object nội bộ lớn làm kiểu đích trực tiếp. DTO chuyên biệt giúp kiểm soát trường nào model được phép điền và tránh vô tình để model tạo giá trị cho trường nhạy cảm như `userId`, `role`, `approved` hoặc `accountBalance`.

### 4.2. Validate đối tượng sau khi ánh xạ

Sau khi có DTO, kiểm tra null, trường bắt buộc, tập giá trị, độ dài và quan hệ giữa các trường.

```java
Set<String> allowedCategories = Set.of(
        "billing", "technical", "account", "unknown");

void validate(TicketSummary result) {
    if (result == null) {
        throw new IllegalArgumentException("Model không tạo được TicketSummary");
    }
    if (!allowedCategories.contains(result.category())) {
        throw new IllegalArgumentException("Category không hợp lệ");
    }
    if (result.summary() == null || result.summary().isBlank()) {
        throw new IllegalArgumentException("Summary không được để trống");
    }
    if (result.summary().length() > 500) {
        throw new IllegalArgumentException("Summary vượt giới hạn");
    }
}
```

`allowedCategories` là chính sách của ứng dụng. Nếu model trả giá trị ngoài tập cho phép, không âm thầm chuyển sang một category khác. Hãy từ chối, yêu cầu tạo lại có giới hạn hoặc chuyển sang người xử lý.

## 5. Ánh xạ collection và kiểu generic

Khi kết quả là danh sách hoặc kiểu generic, `Class<T>` không thể biểu diễn đầy đủ kiểu phần tử do type erasure của Java. Có thể dùng `ParameterizedTypeReference<T>` để giữ thông tin kiểu generic.

Ví dụ danh sách gợi ý:

```java
public record ProductSuggestion(String name, String reason) {}

List<ProductSuggestion> suggestions = chatClient.prompt()
        .user("Đưa ra ba gợi ý cải thiện hiệu năng cho ứng dụng Spring Boot.")
        .call()
        .entity(new ParameterizedTypeReference<List<ProductSuggestion>>() {});
```

API `entity(ParameterizedTypeReference<T>)` cần có trong phiên bản Spring AI được sử dụng. Kiểm tra chữ ký thực tế nếu nâng cấp hoặc dùng phiên bản khác.

Sau khi ánh xạ collection, cần kiểm tra:

- Danh sách có null hoặc rỗng ngoài mong đợi không?
- Số phần tử có nằm trong giới hạn không?
- Mỗi phần tử có đủ trường bắt buộc không?
- Có phần tử trùng lặp hoặc giá trị ngoài tập cho phép không?
- Nội dung có đáp ứng tiêu chí nghiệp vụ không?

Không dùng trực tiếp một danh sách lớn do model tạo ra làm dữ liệu ghi hàng loạt. Giới hạn số phần tử, xác thực từng item và áp dụng quy trình phê duyệt nếu dữ liệu có tác động quan trọng.

## 6. So sánh `content()`, `chatResponse()` và `entity()`

| Tiêu chí | `content()` | `chatResponse()` | `entity()` |
|---|---|---|---|
| Giá trị nhận được | String | `ChatResponse` | DTO/record/collection |
| Dễ dùng | Rất đơn giản | Cần đọc generation và metadata | Cần định nghĩa kiểu đích và kiểm tra |
| Metadata | Không thuận tiện truy cập | Có thể đọc metadata nếu provider trả | Không phải mục tiêu chính của API |
| Dữ liệu có cấu trúc | Cần parse riêng nếu response là JSON | Có thể tự đọc output rồi parse | Spring AI thực hiện ánh xạ qua converter |
| Phù hợp | Chat UI, câu trả lời tự do | Observability, usage, finish reason, nhiều generation | Phân loại, trích xuất, kết quả nghiệp vụ |

Quy tắc lựa chọn thực tế:

- Nếu chỉ cần hiển thị câu trả lời, dùng `content()`.
- Nếu cần ghi usage, model hoặc finish reason, dùng `chatResponse()`.
- Nếu cần trường dữ liệu có kiểu để xử lý tiếp, dùng `entity()` và validate.
- Nếu vừa cần DTO vừa cần metadata, giữ `ChatResponse` hoặc response specification và tổ chức bước ánh xạ riêng; tránh gọi model hai lần chỉ để lấy hai dạng kết quả.

## 7. Phân biệt structured output với parse JSON thủ công

Có hai cách thường gặp để lấy object từ model:

1. Yêu cầu model trả JSON rồi tự parse bằng Jackson.
2. Dùng `entity()` để Spring AI ánh xạ response vào kiểu Java.

Với cách thủ công, ứng dụng kiểm soát parser và lỗi parse rõ ràng, nhưng phải tự xử lý phần trích xuất JSON, cấu hình mapper và các trường hợp định dạng sai. Với `entity()`, Spring AI giúp giảm code chuyển đổi và có thể dùng converter phù hợp, nhưng vẫn cần hiểu converter đang hoạt động như thế nào.

Không phải mọi model đều hỗ trợ JSON mode hoặc schema chặt. Nếu chỉ dựa vào chỉ dẫn văn bản, model có thể trả lời kèm giải thích, markdown fence hoặc thiếu trường. Khi structured output là yêu cầu quan trọng, kiểm tra khả năng của model/provider và cấu hình schema/format nếu được hỗ trợ.

Ví dụ tự parse JSON chỉ nên dùng khi ứng dụng chủ động yêu cầu JSON text và đã xác định rõ cách lấy phần JSON:

```java
String json = chatClient.prompt()
        .user("Trả về JSON với category và summary cho ticket: " + ticketText)
        .call()
        .content();

TicketSummary result = objectMapper.readValue(json, TicketSummary.class);
validate(result);
```

Đây là ví dụ rút gọn; nếu model thêm văn bản ngoài JSON, `readValue` có thể thất bại. Không giải quyết bằng cách cắt chuỗi theo dấu ngoặc một cách tùy tiện. Hãy dùng structured output phù hợp hoặc xử lý lỗi parse rõ ràng.

## 8. Dùng kết quả trong service nghiệp vụ

Controller không nên phụ thuộc trực tiếp vào cấu trúc provider response nếu không cần. Service có thể chuyển response sang DTO nghiệp vụ đã xác thực rồi mới trả về.

```java
@Service
class TicketAnalysisService {
    private final ChatClient chatClient;

    TicketAnalysisService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    TicketSummary analyze(String ticketText) {
        if (ticketText == null || ticketText.isBlank() || ticketText.length() > 12_000) {
            throw new IllegalArgumentException("Ticket không hợp lệ");
        }

        TicketSummary result = chatClient.prompt()
                .system("Phân loại ticket; nếu thiếu dữ kiện, dùng category unknown.")
                .user(ticketText)
                .call()
                .entity(TicketSummary.class);

        validate(result);
        return result;
    }

    private void validate(TicketSummary result) {
        // Áp dụng quy tắc validation của ứng dụng.
    }
}
```

Ví dụ lược bỏ import, controller và phần triển khai validation. Không để model quyết định những trường thuộc quyền kiểm soát của ứng dụng. Nếu DTO có trường `approved`, `ownerId` hoặc `permission`, hãy gán chúng từ backend sau khi xác thực thay vì lấy từ kết quả model.

## 9. Xử lý lỗi khi lấy kết quả

Các lỗi có thể xuất hiện ở nhiều giai đoạn:

| Giai đoạn | Ví dụ | Cách xử lý |
|---|---|---|
| Gọi provider | Timeout, 401/403, rate limit, 5xx | Phân loại lỗi; retry có giới hạn chỉ với lỗi tạm thời phù hợp |
| Đọc response | Không có generation hoặc content rỗng | Trả lỗi có kiểm soát và ghi nhận request ID nếu có |
| Ánh xạ entity | JSON sai, thiếu trường, kiểu không khớp | Ghi nhận lỗi chuyển đổi; không sử dụng object chưa hợp lệ |
| Validation | Category ngoài tập, summary rỗng/quá dài | Từ chối, sửa bằng quy tắc rõ ràng hoặc chuyển người xem xét |
| Dùng kết quả | Dữ liệu vi phạm quy tắc nghiệp vụ | Không thực hiện side effect; yêu cầu phê duyệt hoặc xử lý thủ công |

Không retry tất cả exception. Lỗi xác thực hoặc request sai cần sửa cấu hình/request. Lỗi tạm thời có thể retry theo backoff và giới hạn. Với lời gọi có tool hoặc side effect, kiểm soát idempotency để tránh hành động lặp.

Nếu `entity()` thất bại, đừng giả định model không trả lời; có thể provider đã trả content nhưng converter không ánh xạ được. Tách log lỗi provider khỏi lỗi conversion/validation để điều tra đúng tầng.

## 10. Kiểm thử ba dạng kết quả

Nên kiểm tra riêng việc lấy text, đọc response và ánh xạ entity. Unit test có thể dùng mock/fake `ChatModel` hoặc mock `ChatClient` theo cấu trúc dự án để xác minh service xử lý kết quả. Không cần gọi provider thật trong mọi unit test.

Các trường hợp cần kiểm tra:

- `content()` trả text hợp lệ, rỗng hoặc null theo tình huống mock.
- `chatResponse()` có generation và metadata cần thiết; xử lý khi metadata vắng mặt.
- `entity()` ánh xạ DTO thành công và lỗi khi dữ liệu sai cấu trúc.
- Collection có số phần tử vượt giới hạn hoặc item không hợp lệ.
- Validation từ chối giá trị ngoài tập hoặc trường bắt buộc rỗng.
- Provider timeout, rate limit và lỗi xác thực được phân loại đúng.

Integration test với provider thật nên chạy trong profile riêng, dùng secret được quản lý và quota giới hạn. Kiểm tra model ID, phiên bản Spring AI và provider starter vì khả năng structured output có thể khác nhau.

Đầu ra model không tất định. Không so sánh nguyên văn câu trả lời với một chuỗi cố định. Với text, đánh giá theo tiêu chí hoặc rubric. Với entity, kiểm tra schema, trường, miền giá trị và tính nhất quán nghiệp vụ.

## 11. Quan sát và ghi nhận kết quả

Khi cần truy vết một lần gọi, có thể ghi nhận:

- Provider, model ID và prompt version.
- Kiểu kết quả ứng dụng đã yêu cầu: content, ChatResponse hay entity.
- Thời gian phản hồi, trạng thái và request/correlation ID.
- Usage/finish reason khi provider có cung cấp.
- Kết quả parse và validation: pass/fail cùng loại lỗi.
- Số phần tử nếu kết quả là collection.

Không log nguyên văn prompt hoặc response nếu chứa dữ liệu nhạy cảm. Không ghi API key, access token hoặc thông tin xác thực vào metadata. Nếu cần lưu response để đánh giá, che dữ liệu và áp dụng quyền truy cập/retention phù hợp.

## 12. Bài thực hành: phân loại ticket thành DTO

Xây dựng service phân loại ticket hỗ trợ khách hàng. Service cần trả về `TicketSummary` gồm `category`, `urgent` và `summary`.

1. Tạo record `TicketSummary` với các trường rõ kiểu.
2. Viết system instruction quy định category hợp lệ và cách xử lý dữ liệu thiếu.
3. Gọi `ChatClient` và dùng `.call().entity(TicketSummary.class)`.
4. Validate category, summary và các giới hạn của ứng dụng.
5. Tạo một request khác dùng `.chatResponse()` để quan sát model ID, usage hoặc finish reason nếu có.
6. Tạo một ví dụ đơn giản dùng `.content()` cho câu trả lời tự do.
7. Viết unit test cho DTO validation và xử lý lỗi conversion.
8. Chạy integration test có kiểm soát để xác minh provider/model đang chọn hỗ trợ structured output theo cách dự án cần.

Bài thực hành hoàn thành khi người học giải thích được vì sao mỗi tác vụ chọn một dạng kết quả, biết đọc metadata khi có, ánh xạ DTO và từ chối dữ liệu không hợp lệ trước khi dùng trong nghiệp vụ.

## 13. Checklist tự đánh giá

- [ ] Tôi biết khi nào dùng `content()` để lấy text.
- [ ] Tôi biết khi nào cần `chatResponse()` để đọc generation và metadata.
- [ ] Tôi hiểu quan hệ giữa `ChatResponse`, `Generation` và `AssistantMessage`.
- [ ] Tôi ánh xạ được kết quả sang record/DTO bằng `entity()`.
- [ ] Tôi dùng `ParameterizedTypeReference` cho collection generic khi API hỗ trợ.
- [ ] Tôi phân biệt structured output với việc chỉ yêu cầu JSON bằng prompt.
- [ ] Tôi validate object sau khi ánh xạ, kể cả tập giá trị và giới hạn độ dài.
- [ ] Tôi xử lý riêng lỗi provider, lỗi conversion và lỗi validation.
- [ ] Tôi kiểm thử ba dạng kết quả mà không phụ thuộc mạng trong unit test.
- [ ] Tôi ghi nhận metadata cần thiết nhưng không làm lộ prompt, response hoặc secret.

Khi hoàn thành checklist, người học có thể chọn đúng dạng kết quả từ `ChatClient`, đọc `ChatResponse` khi cần thông tin chi tiết và chuyển phản hồi thành đối tượng Java có kiểu để ứng dụng xử lý an toàn.
