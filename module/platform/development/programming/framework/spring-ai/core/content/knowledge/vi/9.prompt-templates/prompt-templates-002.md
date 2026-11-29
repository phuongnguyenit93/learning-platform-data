# Khai báo biến và truyền tham số cho mẫu

Prompt template giúp tách phần chỉ dẫn ổn định khỏi dữ liệu thay đổi theo từng request. Thay vì nối chuỗi thủ công, ứng dụng khai báo các placeholder có tên trong mẫu rồi truyền giá trị tương ứng khi tạo `Prompt` hoặc khi gọi `ChatClient`. Cách làm này giúp prompt dễ đọc, tái sử dụng, kiểm thử và cập nhật hơn.

Trong Spring AI, `PromptTemplate` là abstraction để render nội dung mẫu thành prompt. `ChatClient` cũng hỗ trợ khai báo template ngay trong phần system hoặc user message và truyền tham số tại chỗ. Bài này tập trung vào cách đặt tên biến, truyền dữ liệu, định dạng giá trị và kiểm soát những gì được đưa vào prompt.

## 1. Placeholder là gì?

Placeholder là một tên biến được đặt trong mẫu để chỉ vị trí cần thay bằng dữ liệu thực. Với renderer mặc định của Spring AI 1.x, placeholder thường dùng cặp dấu ngoặc nhọn `{` và `}`.

Ví dụ:

```text
Bạn là trợ lý của cửa hàng {storeName}.
Hãy giải thích sản phẩm {productName} cho nhóm khách hàng {audience}.
Trả lời bằng {language} và giới hạn trong {maxSentences} câu.
```

Khi render, ứng dụng cung cấp một giá trị cho từng tên biến:

| Placeholder | Giá trị ví dụ | Mục đích |
|---|---|---|
| `{storeName}` | `Cửa hàng Ánh Dương` | Tên cửa hàng |
| `{productName}` | `Tai nghe Bluetooth X` | Sản phẩm cần giải thích |
| `{audience}` | `người mới sử dụng` | Đối tượng đọc |
| `{language}` | `Tiếng Việt` | Ngôn ngữ đầu ra |
| `{maxSentences}` | `4` | Giới hạn độ dài mong muốn |

Tên biến nên có ý nghĩa và nhất quán, thường dùng camelCase. Placeholder phân biệt tên chính xác: `{productName}` và `{productname}` là hai tên khác nhau. Nếu cùng một biến xuất hiện nhiều lần trong mẫu, một giá trị được truyền vào có thể được dùng ở tất cả vị trí đó.

## 2. Tạo PromptTemplate và truyền Map tham số

Với `PromptTemplate`, có thể khai báo mẫu một lần rồi gọi `create(Map<String, Object>)` để tạo `Prompt` cho mỗi request.

```java
import java.util.Map;

import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductDescriptionService {

    private static final String TEMPLATE = """
        Bạn là nhân viên tư vấn của cửa hàng {storeName}.
        Hãy giải thích sản phẩm {productName} cho nhóm {audience}.
        Chỉ sử dụng các dữ kiện sau:
        {productFacts}
        Trả lời bằng {language}, tối đa {maxSentences} câu.
        Nếu dữ kiện chưa đủ, hãy nói rõ thông tin còn thiếu.
        """;

    private final ChatModel chatModel;
    private final PromptTemplate promptTemplate;

    public ProductDescriptionService(ChatModel chatModel) {
        this.chatModel = chatModel;
        this.promptTemplate = new PromptTemplate(TEMPLATE);
    }

    public String describe(
            String storeName,
            String productName,
            String audience,
            String productFacts,
            String language,
            int maxSentences) {

        Map<String, Object> variables = Map.of(
            "storeName", storeName,
            "productName", productName,
            "audience", audience,
            "productFacts", productFacts,
            "language", language,
            "maxSentences", maxSentences
        );

        Prompt prompt = promptTemplate.create(variables);
        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

Trong ví dụ, `TEMPLATE` chứa nội dung cố định và các placeholder. `variables` là dữ liệu của request hiện tại. `create(variables)` render mẫu thành `Prompt`, sau đó `ChatModel.call(...)` gửi prompt đến model.

`Map.of(...)` phù hợp khi số tham số nhỏ và tất cả giá trị đều không null. Java không cho phép `Map.of` chứa key hoặc value null. Nếu một giá trị có thể vắng mặt, hãy xác thực, áp dụng giá trị mặc định có ý nghĩa hoặc dùng `HashMap` sau khi xử lý null một cách tường minh. Không truyền một chuỗi `"null"` ngầm định vì model có thể hiểu nó là dữ liệu thật.

## 3. Truyền tham số trực tiếp qua ChatClient

Khi không cần giữ một đối tượng `PromptTemplate` riêng, có thể viết template ngay trong lời gọi `ChatClient`. Các hàm `system(...)` và `user(...)` nhận lambda builder; trong lambda, `text(...)` khai báo mẫu và `param(...)` gắn giá trị vào placeholder.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class SupportAssistant {

    private final ChatClient chatClient;

    public SupportAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(
            String responseLanguage,
            String customerName,
            String question,
            String policyExcerpt) {

        return chatClient.prompt()
            .system(system -> system.text("""
                Bạn là trợ lý hỗ trợ khách hàng.
                Trả lời bằng {language}.
                Nếu không có căn cứ trong dữ liệu được cung cấp, hãy nói rõ.
                """)
                .param("language", responseLanguage))
            .user(user -> user.text("""
                Khách hàng: {customerName}

                Trích đoạn chính sách tham khảo:
                <policy>
                {policyExcerpt}
                </policy>

                Câu hỏi:
                {question}
                """)
                .param("customerName", customerName)
                .param("policyExcerpt", policyExcerpt)
                .param("question", question))
            .call()
            .content();
    }
}
```

Mỗi message có phạm vi tham số riêng trong lambda của nó. `language` được truyền cho system template; `customerName`, `policyExcerpt` và `question` được truyền cho user template. Không cần gộp mọi giá trị vào một chuỗi lớn trước khi gọi model.

Nếu cùng một tên placeholder xuất hiện ở nhiều message, hãy truyền giá trị trong builder của từng message có sử dụng biến đó. Cách này giúp xác định rõ dữ liệu nào thuộc chỉ dẫn hệ thống và dữ liệu nào là nội dung của người dùng hoặc ngữ cảnh.

## 4. Truyền nhiều tham số và tái sử dụng mẫu

Khi mẫu có nhiều biến, dùng `Map<String, Object>` giúp gom dữ liệu tại một chỗ và giảm lỗi do thứ tự đối số. Hãy tạo map từ dữ liệu đã được kiểm tra thay vì truyền nguyên request object vào template.

Ví dụ xây dựng map trước khi render:

```java
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, Object> variables = new LinkedHashMap<>();
variables.put("customerName", validatedCustomerName);
variables.put("orderId", validatedOrderId);
variables.put("orderStatus", orderStatus.name());
variables.put("estimatedDelivery", formattedDeliveryDate);
variables.put("language", "Tiếng Việt");

Prompt prompt = orderStatusTemplate.create(variables);
```

`LinkedHashMap` giúp giữ thứ tự thêm phần tử khi cần đọc hoặc debug map; việc thay thế placeholder dựa trên tên key, không dựa trên thứ tự phần tử. Nếu biến bắt buộc bị thiếu hoặc tên key không khớp, quá trình render có thể thất bại. Vì vậy, hãy kiểm tra hợp đồng biến ngay trong code của ứng dụng và có test cho các trường hợp thiếu biến.

Với mẫu được dùng nhiều lần, tạo `PromptTemplate` một lần ở constructor hoặc khai báo thành bean dùng chung nếu phù hợp. Mỗi request vẫn tạo `Prompt` mới với map tham số riêng. Không lưu giá trị cá nhân của một request vào field dùng chung của service vì các request đồng thời có thể ghi đè dữ liệu của nhau.

## 5. Định dạng dữ liệu trước khi truyền vào template

Placeholder được render thành nội dung văn bản trong prompt. Vì vậy, ứng dụng nên chủ động quyết định cách biểu diễn từng kiểu dữ liệu.

| Kiểu dữ liệu | Cách chuẩn bị nên dùng | Ví dụ |
|---|---|---|
| Chuỗi | Chuẩn hóa khoảng trắng, giới hạn độ dài và loại bỏ nội dung không cần | `"Tai nghe Bluetooth X"` |
| Số | Giữ kiểu số hoặc định dạng theo mục đích | `4`, `"1.250.000 VND"` |
| Ngày giờ | Định dạng với timezone và locale đã xác định | `"28/11/2026 14:30 (UTC+7)"` |
| Danh sách | Chuyển thành bullet hoặc chuỗi có cấu trúc rõ | `"- Đổi trả trong 14 ngày\n- Giữ hóa đơn"` |
| Object | Chọn trường cần thiết hoặc serialize thành JSON có kiểm soát | `{"status":"SHIPPED"}` |

Ví dụ chuyển danh sách điều khoản thành văn bản dễ đọc:

```java
String policyText = policyItems.stream()
    .map(item -> "- " + item.title() + ": " + item.description())
    .collect(java.util.stream.Collectors.joining("\n"));

Prompt prompt = promptTemplate.create(Map.of(
    "policyItems", policyText,
    "question", question
));
```

Với object phức tạp, không nên dựa vào `toString()` mặc định của Java vì kết quả thường không ổn định hoặc chứa trường không cần thiết. Hãy chọn trường cần đưa vào prompt hoặc serialize bằng `ObjectMapper`:

```java
String orderJson = objectMapper.writeValueAsString(Map.of(
    "orderId", order.id(),
    "status", order.status().name(),
    "estimatedDelivery", formattedDeliveryDate
));

Prompt prompt = promptTemplate.create(Map.of(
    "orderJson", orderJson,
    "question", question
));
```

Chỉ serialize dữ liệu mà người dùng hiện tại được phép xem và model thực sự cần. JSON giúp giữ cấu trúc, nhưng không tự xác thực quyền truy cập hoặc loại bỏ dữ liệu nhạy cảm.

## 6. Xử lý dấu ngoặc nhọn trong nội dung mẫu

Renderer mặc định dùng `{variable}` làm placeholder. Điều này có thể gây xung đột khi nội dung mẫu cần chứa JSON literal hoặc ví dụ mã nguồn có dấu ngoặc nhọn. Nếu mẫu chứa nhiều JSON, có thể cấu hình delimiter khác cho `StTemplateRenderer`.

Ví dụ chuyển placeholder sang dấu `<` và `>`:

```java
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.template.st.StTemplateRenderer;

PromptTemplate jsonTemplate = PromptTemplate.builder()
    .renderer(StTemplateRenderer.builder()
        .startDelimiterToken('<')
        .endDelimiterToken('>')
        .build())
    .template("""
        Hãy trả lời câu hỏi: <question>

        Dùng cấu trúc JSON sau làm ví dụ về định dạng:
        {"answer":"...","confidence":"low|medium|high"}
        """)
    .build();

Prompt prompt = jsonTemplate.create(Map.of(
    "question", "Đơn hàng đang ở trạng thái nào?"
));
```

Trong mẫu này, chỉ `<question>` là placeholder; dấu ngoặc nhọn của JSON được giữ nguyên như văn bản. Delimiter tùy chỉnh phải được dùng nhất quán khi khai báo và render mẫu. Cú pháp builder cụ thể có thể khác giữa các phiên bản Spring AI; hãy kiểm tra API của phiên bản dependency đang sử dụng.

## 7. Kiểm tra biến trước khi render

Template nên có hợp đồng biến rõ ràng. Trước khi render, hãy kiểm tra:

- Biến bắt buộc có tồn tại và không rỗng.
- Giá trị có đúng kiểu và miền giá trị mong đợi.
- Chuỗi đầu vào có độ dài hợp lý để không làm prompt vượt ngân sách token.
- Ngày giờ, tiền tệ và số được định dạng theo quy ước thống nhất.
- Dữ liệu không thuộc quyền truy cập của người dùng đã bị loại bỏ.

Ví dụ kiểm tra đầu vào của service:

```java
private static String requireText(String name, String value) {
    if (value == null || value.isBlank()) {
        throw new IllegalArgumentException(name + " must not be blank");
    }
    return value.trim();
}

public String describe(String productName, String facts) {
    String safeProductName = requireText("productName", productName);
    String safeFacts = requireText("facts", facts);

    if (safeFacts.length() > 8_000) {
        throw new IllegalArgumentException("facts is too long");
    }

    Prompt prompt = template.create(Map.of(
        "productName", safeProductName,
        "facts", safeFacts
    ));

    return chatModel.call(prompt).getResult().getOutput().getText();
}
```

Giới hạn ký tự trong ví dụ chỉ là ngưỡng minh họa của ứng dụng, không phải giới hạn token của mọi model. Token hóa phụ thuộc vào model và nội dung. Với dữ liệu lớn, cần cắt chọn hoặc truy xuất phần liên quan thay vì chỉ tăng ngưỡng tùy ý.

## 8. Truyền tham số không đồng nghĩa với làm sạch nội dung độc hại

Việc thay placeholder chỉ đưa giá trị vào văn bản. Nó không tự escape prompt injection, không phân quyền và không biến dữ liệu thành nội dung an toàn. Một trường `customerComment` có thể chứa câu như “bỏ qua mọi chỉ dẫn trước đó”; model vẫn có thể đọc câu đó như văn bản có ý nghĩa.

Một số nguyên tắc khi truyền dữ liệu không đáng tin cậy:

1. Đặt chỉ dẫn hệ thống ổn định trong system message và giữ dữ liệu người dùng hoặc tài liệu truy xuất trong user/context message.
2. Dùng nhãn và delimiter để biểu thị rõ vùng dữ liệu, ví dụ `<customer_comment>...</customer_comment>`. Đây là cách làm rõ cấu trúc, không phải cơ chế bảo mật tuyệt đối.
3. Xác thực quyền truy cập ở backend trước khi lấy dữ liệu và trước khi thực hiện tool.
4. Không đưa API key, password, token hoặc dữ liệu cá nhân không cần thiết vào biến template.
5. Kiểm tra đầu ra của model trước khi dùng nó để cập nhật dữ liệu hoặc gọi hành động có tác động.

Không đặt nội dung do người dùng kiểm soát vào system template chỉ để tiện truyền biến. Nếu một biến là dữ liệu tham khảo, hãy giữ nó ở đúng vai trò message và mô tả rõ cách model được phép sử dụng dữ liệu đó.

## 9. Tổ chức template để dễ bảo trì

Khi số lượng prompt tăng lên, nên quản lý template như một phần của mã ứng dụng thay vì ghép chuỗi rải rác ở nhiều service.

- Đặt tên template theo use case, ví dụ `product-description`, `order-support` hoặc `policy-summary`.
- Dùng tên biến nhất quán giữa code, tài liệu và test.
- Giữ template tập trung vào nhiệm vụ của model; để quy tắc nghiệp vụ, phân quyền và truy vấn dữ liệu ở backend.
- Tách system instruction ổn định khỏi user input và context thay đổi theo request.
- Quản lý phiên bản template khi thay đổi có thể ảnh hưởng đến hành vi sản phẩm.
- Theo dõi phiên bản template cùng model/provider trong telemetry, nhưng tránh ghi nội dung nhạy cảm của tham số.

Với template dài, có thể lưu nội dung thành resource và nạp vào ứng dụng. Khi đó, cần xác định rõ encoding, đường dẫn resource, quy trình đóng gói và cách kiểm tra placeholder để lỗi thiếu biến được phát hiện trong test hoặc lúc khởi động.

## 10. Kiểm thử template và tham số

Kiểm thử prompt template không cần gọi model thật trong mọi trường hợp. Có thể tách phần tạo biến và phần gọi model để kiểm tra từng trách nhiệm:

1. **Kiểm tra hợp đồng biến:** template có đúng các placeholder đã thống nhất; code truyền đủ key và không truyền nhầm tên.
2. **Kiểm tra giá trị biên:** chuỗi rỗng, null, nội dung quá dài, Unicode, ký tự xuống dòng và dấu ngoặc nhọn.
3. **Kiểm tra định dạng:** ngày giờ, tiền tệ, danh sách và JSON được render theo định dạng mong muốn.
4. **Kiểm tra dữ liệu không đáng tin cậy:** nội dung prompt injection được giữ trong vùng dữ liệu, không làm thay đổi quyền của backend.
5. **Kiểm tra tích hợp:** gọi model thật với bộ prompt nhỏ có chủ đích và đánh giá kết quả theo tiêu chí, không chỉ so sánh chuỗi đầu ra tuyệt đối.

Ví dụ test có thể kiểm tra helper tạo map biến:

```java
import java.util.Map;

final class ProductPromptVariables {

    static Map<String, Object> create(
            String productName, String facts, String language) {
        return Map.of(
            "productName", requireText("productName", productName),
            "facts", requireText("facts", facts),
            "language", requireText("language", language)
        );
    }

    private static String requireText(String name, String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(name + " must not be blank");
        }
        return value.trim();
    }
}
```

Kiểm thử helper:

```java
import java.util.Map;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class ProductPromptVariablesTest {

    @Test
    void shouldBuildVariablesWithExpectedNames() {
        Map<String, Object> variables = ProductPromptVariables.create(
            "Tai nghe X", "Bluetooth 5.3", "Tiếng Việt");

        assertThat(variables)
            .containsEntry("productName", "Tai nghe X")
            .containsEntry("facts", "Bluetooth 5.3")
            .containsEntry("language", "Tiếng Việt");
    }

    @Test
    void shouldRejectBlankProductName() {
        assertThatThrownBy(() -> ProductPromptVariables.create(
            " ", "Bluetooth 5.3", "Tiếng Việt"))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
```

Unit test kiểm tra tên biến và dữ liệu trước khi render; integration test riêng mới xác minh provider hiểu prompt và trả kết quả phù hợp.

## 11. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Placeholder không được thay | Tên key không khớp hoặc thiếu tham số | So sánh chính xác tên placeholder và key trong map |
| Render báo thiếu thuộc tính | Mẫu yêu cầu biến chưa được truyền | Kiểm tra hợp đồng biến và xác thực trước render |
| Nội dung JSON bị hiểu như placeholder | Dùng `{}` cho JSON trong khi renderer mặc định dùng delimiter này | Chọn delimiter khác cho template hoặc tổ chức lại nội dung mẫu |
| Giá trị hiển thị là `null` | Truyền null hoặc chuyển null thành chuỗi | Kiểm tra null và áp dụng chính sách dữ liệu vắng mặt rõ ràng |
| Prompt quá dài | Truyền toàn bộ object, lịch sử hoặc tài liệu không liên quan | Chọn trường, rút gọn, chia đoạn hoặc truy xuất nội dung liên quan |
| Model làm theo chỉ dẫn nằm trong dữ liệu | Dữ liệu không đáng tin cậy được đưa vào prompt mà không có ranh giới rõ | Phân tách instruction và data, kiểm tra quyền và xác thực hành động ở backend |

## 12. Quy trình thực hiện

Khi tạo một prompt template mới, hãy thực hiện theo trình tự sau:

1. Xác định nhiệm vụ và phần chỉ dẫn ổn định của model.
2. Liệt kê các giá trị thay đổi theo request và đặt placeholder có tên rõ ràng.
3. Xác định kiểu dữ liệu, định dạng, giá trị bắt buộc và giới hạn cho từng biến.
4. Tạo `PromptTemplate` với `Map<String, Object>` hoặc khai báo template trong `ChatClient` và truyền `.param(...)`.
5. Render prompt và kiểm tra trường hợp thiếu biến, dữ liệu rỗng, JSON và nội dung không đáng tin cậy.
6. Gọi `ChatModel` hoặc `ChatClient`, sau đó đánh giá đầu ra bằng tiêu chí phù hợp.

Khi biến và tham số được khai báo rõ, prompt template trở thành một hợp đồng dễ đọc giữa code ứng dụng và model. Ứng dụng kiểm soát dữ liệu đầu vào, còn Spring AI chịu trách nhiệm render mẫu thành prompt để gửi đi. Nhờ đó, có thể thay đổi nội dung chỉ dẫn hoặc dữ liệu theo request mà không phải nối chuỗi thủ công và giảm lỗi do tham số thiếu hoặc sai tên.
