# Kiểm thử đơn vị lớp dịch vụ bằng ChatModel giả lập

Lớp dịch vụ sử dụng Spring AI thường nhận yêu cầu từ controller, xây dựng `Prompt`, gọi `ChatModel` hoặc `ChatClient`, rồi kiểm tra và chuyển kết quả thành dữ liệu nghiệp vụ. Khi kiểm thử đơn vị, không cần gọi provider thật cho mỗi trường hợp. Có thể giả lập `ChatModel` bằng Mockito để kiểm soát response, xác minh prompt được tạo đúng và kiểm tra cách service xử lý lỗi.

Kiểm thử đơn vị tập trung vào logic của service và hợp đồng giữa service với model. Nó không đo chất lượng câu trả lời của model thật, không xác minh credential hoặc network tới provider, và không thay thế integration test. Tách các mục tiêu này giúp test chạy nhanh, ổn định và không phát sinh chi phí API.

## 1. Vì sao nên giả lập ChatModel?

Một lời gọi model thật có thể thay đổi theo prompt, model version, sampling, trạng thái provider và dữ liệu đầu vào. Nó cũng cần credential, mạng và quota. Nếu dùng model thật trong mọi unit test, kết quả dễ không ổn định và test khó chạy lặp.

Mock `ChatModel` giúp service test được các tình huống xác định:

- Model trả về nội dung mong đợi.
- Model trả response rỗng hoặc thiếu dữ liệu.
- Model ném exception do timeout, rate limit hoặc lỗi provider.
- Service tạo đúng system message và user message.
- Service gọi model đúng số lần.
- Service kiểm tra đầu vào trước khi gọi model.

`ChatModel` là abstraction mà service có thể phụ thuộc qua constructor. Khi test, truyền mock vào thay cho implementation kết nối provider.

## 2. Thiết kế service để dễ kiểm thử

Ưu tiên constructor injection. Service chỉ cần biết `ChatModel` và quy tắc nghiệp vụ của nó; không cần tự khởi tạo provider hoặc đọc credential từ môi trường.

Ví dụ service tóm tắt nội dung:

```java
package example.ai;

import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
public class SummaryService {

    private final ChatModel chatModel;

    public SummaryService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String summarize(String sourceText) {
        if (sourceText == null || sourceText.isBlank()) {
            throw new IllegalArgumentException("Nội dung cần tóm tắt không được để trống.");
        }

        Prompt prompt = new Prompt(List.of(
                new SystemMessage("Tóm tắt ngắn gọn, giữ lại dữ kiện và kết luận quan trọng."),
                new UserMessage(sourceText)
        ));

        final ChatResponse response;
        try {
            response = chatModel.call(prompt);
        } catch (RuntimeException ex) {
            throw new AiServiceException("Không thể tạo bản tóm tắt lúc này.", ex);
        }

        if (response == null
                || response.getResult() == null
                || response.getResult().getOutput() == null) {
            throw new AiServiceException("Model không trả về nội dung.");
        }

        String summary = response.getResult().getOutput().getText();
        if (summary == null || summary.isBlank()) {
            throw new AiServiceException("Bản tóm tắt rỗng.");
        }

        return summary;
    }
}
```

Exception nghiệp vụ do ứng dụng định nghĩa:

```java
package example.ai;

public class AiServiceException extends RuntimeException {

    public AiServiceException(String message) {
        super(message);
    }

    public AiServiceException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Service kiểm tra input trước khi gọi model, tạo `Prompt` tường minh và kiểm tra response trước khi trả kết quả. Việc bọc exception giúp tầng controller xử lý lỗi AI theo hợp đồng ứng dụng mà vẫn giữ nguyên nguyên nhân gốc để chẩn đoán nội bộ.

Trong dự án thực tế, package `example.ai` cần thay bằng package của ứng dụng. Nếu service có thêm repository, moderation hoặc validator, hãy inject chúng qua constructor và mock từng dependency trong test tương ứng.

## 3. Chuẩn bị JUnit 5 và Mockito

Trong dự án Spring Boot, dependency `spring-boot-starter-test` thường cung cấp JUnit Jupiter, Mockito và các thư viện assertion cần thiết. Nếu dự án không dùng starter này, hãy khai báo các dependency test tương ứng theo BOM và phiên bản đang sử dụng.

Test đơn vị không cần khởi tạo toàn bộ Spring context. Dùng Mockito extension để tạo mock:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

@ExtendWith(MockitoExtension.class)
class SummaryServiceTest {

    @Mock
    private ChatModel chatModel;

    private SummaryService summaryService;

    @BeforeEach
    void setUp() {
        summaryService = new SummaryService(chatModel);
    }

    private ChatResponse responseWith(String text) {
        return new ChatResponse(List.of(
                new Generation(new AssistantMessage(text))
        ));
    }
}
```

`@Mock` tạo `ChatModel` giả. `SummaryService` được khởi tạo trực tiếp với mock, nên test không cần `@SpringBootTest`, không khởi động web server và không kết nối provider.

## 4. Tạo ChatResponse giả lập

`ChatModel.call(Prompt)` trả về `ChatResponse`. Một response đơn giản có thể được tạo từ danh sách `Generation`, mỗi generation chứa `AssistantMessage`:

```java
ChatResponse response = new ChatResponse(List.of(
        new Generation(new AssistantMessage("Bản tóm tắt mẫu."))
));
```

Helper `responseWith(...)` trong test giúp tái sử dụng fixture. Khi service chỉ cần generation đầu tiên, fixture một generation là đủ. Nếu service có logic xử lý nhiều candidate, hãy tạo response có nhiều generation và kiểm tra chính sách chọn kết quả tương ứng.

Mock response là dữ liệu do test kiểm soát. Không cần giả lập toàn bộ HTTP payload hoặc nội bộ của provider nếu mục tiêu chỉ là kiểm tra service đọc nội dung từ `ChatResponse`.

## 5. Kiểm thử trường hợp thành công

Dùng Mockito để quy định model trả response cụ thể, sau đó xác minh service trả đúng nội dung:

```java
@Test
void returnsSummaryWhenModelResponds() {
    when(chatModel.call(any(Prompt.class)))
            .thenReturn(responseWith("Spring AI giúp tích hợp model vào Spring Boot."));

    String result = summaryService.summarize("Nội dung nguồn dài cần tóm tắt.");

    assertEquals("Spring AI giúp tích hợp model vào Spring Boot.", result);
    verify(chatModel, times(1)).call(any(Prompt.class));
    verifyNoMoreInteractions(chatModel);
}
```

Test này kiểm tra đường đi thành công và số lần gọi model. `verifyNoMoreInteractions` hữu ích khi service được kỳ vọng chỉ gọi một lần; nếu service có nhiều tương tác hợp lệ trong tương lai, hãy điều chỉnh test để tránh khóa chặt implementation không cần thiết.

## 6. Kiểm tra Prompt được tạo đúng

Không chỉ kiểm tra kết quả trả về. Cần xác minh service gửi đúng nội dung và role cho model. Dùng `ArgumentCaptor<Prompt>` để lấy đối tượng thực tế được truyền vào mock:

```java
@Test
void sendsSystemAndUserMessagesToModel() {
    String source = "Khách hàng cần đổi lịch giao hàng.";
    when(chatModel.call(any(Prompt.class)))
            .thenReturn(responseWith("Khách hàng muốn đổi lịch giao hàng."));

    summaryService.summarize(source);

    ArgumentCaptor<Prompt> promptCaptor = ArgumentCaptor.forClass(Prompt.class);
    verify(chatModel).call(promptCaptor.capture());

    List<org.springframework.ai.chat.messages.Message> messages =
            promptCaptor.getValue().getInstructions();

    assertEquals(2, messages.size());
    assertEquals(
            "Tóm tắt ngắn gọn, giữ lại dữ kiện và kết luận quan trọng.",
            messages.get(0).getText());
    assertEquals(source, messages.get(1).getText());
}
```

Việc kiểm tra prompt giúp phát hiện lỗi như bỏ mất system instruction, truyền nhầm input hoặc đảo thứ tự message. Nếu service dùng template, options hoặc tool definitions, có thể capture `Prompt` và kiểm tra các thành phần tương ứng theo API của phiên bản Spring AI.

Không nên kiểm tra prompt bằng cách so sánh một chuỗi đã serialize tùy tiện nếu điều quan trọng là role, message order hoặc options. Kiểm tra cấu trúc giúp test ít phụ thuộc chi tiết định dạng nội bộ hơn.

## 7. Kiểm thử input không hợp lệ

Input rỗng phải bị từ chối trước khi gọi model:

```java
@Test
void rejectsBlankInputWithoutCallingModel() {
    assertThrows(
            IllegalArgumentException.class,
            () -> summaryService.summarize("   ")
    );

    verifyNoInteractions(chatModel);
}

@Test
void rejectsNullInputWithoutCallingModel() {
    assertThrows(
            IllegalArgumentException.class,
            () -> summaryService.summarize(null)
    );

    verifyNoInteractions(chatModel);
}
```

`verifyNoInteractions` chứng minh service dừng trước ranh giới model. Có thể bổ sung kiểm tra độ dài tối đa, loại dữ liệu, quyền truy cập hoặc moderation nếu đó là trách nhiệm của service đang test.

## 8. Kiểm thử response rỗng hoặc không hợp lệ

Provider hoặc adapter có thể trả response không có nội dung theo cách ứng dụng mong đợi. Mock các tình huống này để bảo đảm service không trả chuỗi null hoặc lưu kết quả rỗng:

```java
@Test
void rejectsNullResponse() {
    when(chatModel.call(any(Prompt.class))).thenReturn(null);

    assertThrows(
            AiServiceException.class,
            () -> summaryService.summarize("Nội dung nguồn")
    );
}

@Test
void rejectsBlankModelOutput() {
    when(chatModel.call(any(Prompt.class))).thenReturn(responseWith("  "));

    assertThrows(
            AiServiceException.class,
            () -> summaryService.summarize("Nội dung nguồn")
    );
}
```

Nếu service xử lý structured output, cần thêm test JSON không parse được, thiếu trường, sai kiểu, giá trị ngoài miền và validation thất bại. Không nên chỉ test rằng converter tạo được DTO; hãy kiểm tra quy tắc nghiệp vụ sau chuyển đổi.

## 9. Kiểm thử lỗi từ ChatModel

Mock có thể ném exception để kiểm tra cách service chuyển lỗi provider thành exception nghiệp vụ:

```java
@Test
void wrapsModelFailureAndPreservesCause() {
    RuntimeException providerFailure = new RuntimeException("simulated provider failure");
    when(chatModel.call(any(Prompt.class))).thenThrow(providerFailure);

    AiServiceException thrown = assertThrows(
            AiServiceException.class,
            () -> summaryService.summarize("Nội dung nguồn")
    );

    assertEquals("Không thể tạo bản tóm tắt lúc này.", thrown.getMessage());
    assertSame(providerFailure, thrown.getCause());
    verify(chatModel, times(1)).call(any(Prompt.class));
}
```

Đây là lỗi giả lập, không phải exception cụ thể của một provider. Nếu service có chính sách retry, test riêng số lần gọi và loại lỗi được retry. Không retry lỗi validation hoặc request sai cấu hình như thể đó là lỗi mạng tạm thời.

## 10. Toàn bộ lớp test mẫu

Các test trước có thể được đặt trong cùng `SummaryServiceTest`. Dưới đây là bản rút gọn tập trung vào những hành vi chính:

```java
@ExtendWith(MockitoExtension.class)
class SummaryServiceTest {

    @Mock
    ChatModel chatModel;

    SummaryService service;

    @BeforeEach
    void setUp() {
        service = new SummaryService(chatModel);
    }

    @Test
    void returnsSummary() {
        when(chatModel.call(any(Prompt.class)))
                .thenReturn(responseWith("Bản tóm tắt."));

        assertEquals("Bản tóm tắt.", service.summarize("Nội dung nguồn."));
        verify(chatModel).call(any(Prompt.class));
    }

    @Test
    void doesNotCallModelForBlankInput() {
        assertThrows(IllegalArgumentException.class,
                () -> service.summarize(" "));
        verifyNoInteractions(chatModel);
    }

    @Test
    void rejectsEmptyOutput() {
        when(chatModel.call(any(Prompt.class)))
                .thenReturn(responseWith(""));

        assertThrows(AiServiceException.class,
                () -> service.summarize("Nội dung nguồn."));
    }

    @Test
    void wrapsProviderFailure() {
        when(chatModel.call(any(Prompt.class)))
                .thenThrow(new RuntimeException("provider unavailable"));

        assertThrows(AiServiceException.class,
                () -> service.summarize("Nội dung nguồn."));
    }

    private ChatResponse responseWith(String text) {
        return new ChatResponse(List.of(
                new Generation(new AssistantMessage(text))));
    }
}
```

Bản rút gọn vẫn cần các import tương tự ví dụ trước và phải nằm trong package test tương ứng. Không khai báo đồng thời hai lớp `SummaryServiceTest` trong cùng project; hãy gộp các phương thức vào một lớp.

## 11. Khi service dùng ChatClient thay vì ChatModel

Một service có thể phụ thuộc `ChatClient` để tận dụng fluent API, advisors, memory hoặc tool callbacks. Khi đó có thể mock `ChatClient` và các đối tượng fluent như `ChatClient.ChatClientRequestSpec`, `ChatClient.CallResponseSpec`, nhưng chuỗi builder có nhiều bước và dễ làm test gắn chặt với cách triển khai.

Nếu logic cần kiểm thử chủ yếu là xây dựng prompt và gọi model, có thể tách một adapter nhỏ phụ thuộc `ChatModel` hoặc một interface ứng dụng như `SummaryGenerator`. Service test interface đó; adapter riêng chịu trách nhiệm tích hợp Spring AI. Nếu cần kiểm tra cấu hình `ChatClient`, viết một test cấu hình hoặc integration test riêng.

Không nên mock quá sâu toàn bộ chuỗi fluent nếu test không mang thêm giá trị. Mock ở ranh giới ổn định thường giúp test dễ đọc và ít phải sửa khi refactor.

## 12. Phân biệt unit test, Spring context test và integration test

| Loại test | Thành phần thật | Thành phần giả lập | Mục tiêu |
| --- | --- | --- | --- |
| Unit test service | Logic service | `ChatModel`, repository hoặc dependency ngoài | Kiểm tra prompt, nhánh logic và xử lý lỗi |
| Spring context test | Bean wiring và cấu hình Spring | Provider/model có thể được mock | Xác minh bean, qualifier và cấu hình ứng dụng |
| Integration test với HTTP mock | Adapter/provider client và serialization | HTTP server/provider endpoint | Kiểm tra request/response mapping, header và lỗi HTTP |
| Integration test provider thật | Provider và model thật | Thường không mock model | Đánh giá khả năng tích hợp và chất lượng thực tế |

Unit test không cần `@SpringBootTest`. Nếu mục tiêu là xác minh hai `ChatModel` bean được cấu hình đúng và inject bằng `@Qualifier`, dùng context test. Nếu cần kiểm tra HTTP request do provider integration tạo, dùng mock HTTP server hoặc integration test phù hợp. Chỉ gọi model thật khi có lý do và ngân sách rõ ràng.

## 13. Kiểm thử không tất định mà không phụ thuộc câu trả lời cố định

Trong unit test, response được mock nên kết quả có tính xác định. Với integration test dùng model thật, không nên yêu cầu output phải giống chính xác một câu mẫu qua mọi lần chạy.

Thay vào đó, kiểm tra các điều kiện ổn định:

- Response không rỗng và nằm trong giới hạn độ dài.
- Structured output parse được và đạt schema/domain validation.
- Câu trả lời có các trường hoặc ý bắt buộc theo rubric.
- Nội dung bám nguồn và không đưa ra dữ kiện ngoài dữ liệu cho phép.
- Tool được gọi đúng trong các trường hợp cần thiết và không vượt quyền.
- Finish reason, usage và trạng thái lỗi được xử lý đúng.

Nếu dùng bộ dữ liệu đánh giá, chạy nhiều lần và đo tỷ lệ đạt tiêu chí. Ghi lại model/version, prompt version, options và thời điểm chạy để giải thích biến động.

## 14. Các lỗi thường gặp khi mock ChatModel

| Lỗi | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Test gọi API thật | Service tự tạo provider hoặc lấy bean từ static/global context | Inject `ChatModel` qua constructor |
| Mockito không khớp lời gọi | Stub một `Prompt` cụ thể nhưng service tạo object khác | Dùng `any(Prompt.class)` rồi capture để kiểm tra nội dung |
| Response fixture quá phức tạp | Test mô phỏng HTTP/provider internals dù chỉ cần text | Tạo `ChatResponse` tối thiểu từ `Generation` và `AssistantMessage` |
| Test chỉ kiểm tra output | Không phát hiện prompt thiếu system message hoặc input sai | Capture `Prompt` và kiểm tra message/role/order |
| Test flaky | Dùng provider thật hoặc thời gian chờ tùy tiện | Mock model cho unit test; dùng timeout có chủ đích trong integration test |
| Mock quá nhiều tầng | Test phụ thuộc chi tiết fluent chain | Tạo adapter/interface nhỏ ở ranh giới model |
| Không kiểm tra số lần gọi | Service vô tình gọi model nhiều lần | Dùng `verify` và kiểm tra retry policy |
| Không kiểm tra cause | Service che mất lỗi gốc | Giữ cause trong exception nghiệp vụ và xác minh bằng `assertSame` |

## 15. Tự kiểm tra

1. Vì sao mock `ChatModel` giúp unit test ổn định và không cần credential provider?
2. `ChatModel.call(Prompt)` nhận và trả về những kiểu dữ liệu nào?
3. Vì sao nên dùng constructor injection trong service?
4. `ArgumentCaptor<Prompt>` giúp xác minh điều gì ngoài nội dung trả về?
5. Khi nào dùng `verifyNoInteractions(chatModel)`?
6. Vì sao response fixture có thể được tạo từ `Generation` và `AssistantMessage`?
7. Unit test service khác integration test provider thật như thế nào?
8. Làm sao kiểm tra hành vi ổn định khi model thật tạo output không tất định?

Giả lập `ChatModel` giúp kiểm thử logic dịch vụ một cách nhanh và xác định: service tạo đúng prompt, gọi model đúng số lần, xử lý response rỗng và ánh xạ lỗi phù hợp. Hãy giữ unit test tập trung vào hợp đồng service, còn việc kiểm tra cấu hình Spring và hành vi provider được thực hiện ở các tầng integration test riêng.
