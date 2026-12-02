# Đọc mẫu từ Resource và tệp trong classpath

Trong module **SPRING_AI_CORE**, `PromptTemplate` giúp tách phần chỉ dẫn ổn định khỏi dữ liệu thay đổi theo từng yêu cầu. Khi prompt dài hoặc được dùng lại ở nhiều nơi, đặt nội dung mẫu trong tệp tài nguyên giúp đội phát triển chỉnh sửa, review và quản lý phiên bản thuận tiện hơn. Spring cung cấp abstraction `Resource` để đọc nội dung từ classpath, hệ thống tệp hoặc những nguồn tài nguyên khác; Spring AI có thể dùng nội dung đọc được để tạo `Prompt`.

Một ứng dụng Spring Boot thường lưu prompt mẫu trong `src/main/resources`. Khi build, các tài nguyên này được đóng gói cùng ứng dụng và có thể đọc qua classpath kể cả khi ứng dụng chạy từ JAR. Nếu cần quản lý prompt bên ngoài gói triển khai, ứng dụng có thể đọc từ `file:` hoặc một nguồn `Resource` được cấu hình có kiểm soát.

Sau bài học, người học có thể:

- Giải thích cách `Resource` và classpath được dùng để đọc prompt mẫu.
- Tổ chức tệp prompt trong `src/main/resources` và tham chiếu bằng đường dẫn `classpath:`.
- Đọc nội dung tài nguyên với encoding UTF-8 và tạo `PromptTemplate`.
- Truyền biến động vào mẫu và gửi `Prompt` đến `ChatModel`.
- Chọn giữa tài nguyên classpath và tệp bên ngoài, đồng thời kiểm thử và bảo vệ nguồn prompt.

## 1. Vì sao nên lưu PromptTemplate trong tệp?

Một prompt có thể chứa vai trò trợ lý, phạm vi dữ liệu, quy tắc định dạng và các biến như tên khách hàng, câu hỏi hoặc đoạn tài liệu truy xuất. Nếu viết toàn bộ prompt trực tiếp trong Java, nội dung và logic xử lý bị trộn lẫn. Với prompt được lưu thành tệp, ứng dụng có thể:

- Tách nội dung ngôn ngữ tự nhiên khỏi mã Java.
- Tái sử dụng cùng một mẫu ở nhiều nơi.
- Review thay đổi prompt như thay đổi mã nguồn.
- Quản lý phiên bản và so sánh chất lượng giữa các phiên bản.
- Dùng `Resource` để thay đổi nguồn đọc mà không thay đổi logic tạo `Prompt`.

Ví dụ, một trợ lý hỗ trợ khách hàng có thể dùng cùng mẫu câu trả lời cho nhiều người dùng. Các giá trị `customerName`, `policyContext` và `question` được truyền khi xử lý từng request, còn cấu trúc nhiệm vụ được giữ trong tệp mẫu.

## 2. Tổ chức prompt trong classpath

Trong dự án Spring Boot, tài nguyên ứng dụng thường nằm dưới `src/main/resources`. Có thể tạo thư mục `prompts` và lưu mẫu ở đó:

```text
src/
└── main/
    └── resources/
        └── prompts/
            └── support-answer.st
```

Ví dụ nội dung `support-answer.st`:

```text
Bạn là trợ lý hỗ trợ khách hàng của cửa hàng.
Trả lời bằng tiếng Việt, rõ ràng và lịch sự.
Chỉ sử dụng thông tin trong phần chính sách được cung cấp.
Nếu thông tin chưa đủ để kết luận, hãy nêu rõ điều còn thiếu.

Tên khách hàng: {customerName}

Nội dung chính sách:
{policyContext}

Câu hỏi:
{question}
```

Các biểu thức `{customerName}`, `{policyContext}` và `{question}` là placeholder được điền khi render template. Với renderer mặc định của Spring AI, cú pháp placeholder thường dùng dấu ngoặc nhọn theo tên biến. Nếu dự án cấu hình một `TemplateRenderer` khác, cú pháp và quy tắc escape có thể thay đổi; hãy thống nhất cú pháp trong tệp với renderer thực tế.

Khi build ứng dụng, Maven hoặc Gradle sao chép nội dung `src/main/resources` vào classpath của ứng dụng. Vì vậy, đường dẫn logic để đọc tệp trên là:

```text
classpath:/prompts/support-answer.st
```

Không thêm `src/main/resources` vào đường dẫn classpath. Đây là đường dẫn trong cây tài nguyên đã đóng gói, không phải đường dẫn hệ thống tệp lúc ứng dụng chạy.

## 3. Resource và ResourceLoader của Spring

`Resource` là abstraction của Spring để biểu diễn một nguồn dữ liệu có thể đọc, chẳng hạn tài nguyên trong classpath hoặc tệp trên đĩa. `ResourceLoader` cung cấp phương thức `getResource(...)` để tạo đối tượng `Resource` từ một location.

Một số dạng location thường gặp:

| Prefix/location | Ý nghĩa | Ví dụ |
|---|---|---|
| `classpath:` | Tìm tài nguyên trên classpath của ứng dụng. | `classpath:/prompts/support-answer.st` |
| `file:` | Đọc tài nguyên từ hệ thống tệp. | `file:/etc/myapp/prompts/support-answer.st` |
| URL được hỗ trợ | Đọc tài nguyên từ một URL nếu ResourceLoader/Resource implementation hỗ trợ. | `https://example.invalid/prompts/support.st` |

Trong ứng dụng Spring Boot, có thể inject `ResourceLoader` vào lớp cấu hình:

```java
import org.springframework.core.io.Resource;
import org.springframework.core.io.ResourceLoader;

Resource resource = resourceLoader.getResource(
    "classpath:/prompts/support-answer.st"
);
```

Lệnh trên tạo đối tượng đại diện cho tài nguyên. Có thể kiểm tra `resource.exists()` trước khi đọc để đưa ra lỗi cấu hình dễ hiểu. Nội dung được đọc qua `getInputStream()`; không nên giả định mọi `Resource` đều có một đường dẫn file vật lý.

### Vì sao không dùng Resource.getFile()?

Khi chạy từ IDE, tài nguyên classpath có thể nằm trong thư mục build và trông giống một file bình thường. Nhưng khi ứng dụng được đóng gói thành JAR, tài nguyên nằm bên trong archive. `getFile()` có thể thất bại vì tài nguyên không tồn tại dưới dạng file riêng trên hệ thống tệp.

Hãy dùng `getInputStream()` hoặc API đọc tài nguyên tương ứng. Cách này hoạt động với classpath resource trong JAR và nhiều loại resource khác mà không cần biết nguồn vật lý nằm ở đâu.

## 4. Đọc Resource và tạo PromptTemplate

Một cách rõ ràng là đọc nội dung `Resource` thành chuỗi UTF-8 rồi tạo `PromptTemplate` từ chuỗi đó. Ví dụ khai báo bean dùng lại trong ứng dụng:

```java
package com.example.ai.config;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;
import org.springframework.core.io.ResourceLoader;
import org.springframework.util.StreamUtils;

@Configuration
public class PromptConfiguration {

    @Bean
    PromptTemplate supportPromptTemplate(ResourceLoader resourceLoader)
            throws IOException {
        Resource resource = resourceLoader.getResource(
            "classpath:/prompts/support-answer.st"
        );

        if (!resource.exists()) {
            throw new IllegalStateException(
                "Không tìm thấy prompt: classpath:/prompts/support-answer.st"
            );
        }

        String templateText;
        try (InputStream input = resource.getInputStream()) {
            templateText = StreamUtils.copyToString(
                input,
                StandardCharsets.UTF_8
            );
        }

        return new PromptTemplate(templateText);
    }
}
```

Quy trình trong bean gồm bốn bước:

1. `ResourceLoader` tìm tài nguyên theo location `classpath:`.
2. `Resource` cung cấp `InputStream` để đọc nội dung.
3. `StreamUtils.copyToString(...)` chuyển byte thành chuỗi theo UTF-8.
4. `PromptTemplate` nhận chuỗi mẫu và sẵn sàng render biến thành `Prompt`.

Đọc mẫu khi Spring khởi tạo bean giúp phát hiện sớm lỗi thiếu tệp hoặc lỗi đọc tài nguyên. Bean `PromptTemplate` có thể được dùng lại giữa các request nếu mẫu là bất biến. Không cần đọc lại cùng một tệp trên mỗi lần gọi model trừ khi ứng dụng có yêu cầu cập nhật động rõ ràng.

Spring AI cũng có API nhận `Resource` trực tiếp ở những phiên bản cung cấp constructor tương ứng. Khi dùng cách đó, hãy kiểm tra API của phiên bản dependency và quy tắc encoding của nó. Đọc `Resource` thành chuỗi UTF-8 như ví dụ trên làm rõ thời điểm đọc và encoding, đồng thời dùng được với constructor `PromptTemplate(String)`.

## 5. Render template và gửi Prompt đến ChatModel

Sau khi có bean `PromptTemplate`, service truyền các giá trị cần thiết vào `create(...)`. Kết quả là một `Prompt` hoàn chỉnh để gửi đến `ChatModel`:

```java
package com.example.ai.service;

import java.util.Map;

import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.stereotype.Service;

@Service
public class SupportAssistantService {

    private final PromptTemplate supportPromptTemplate;
    private final ChatModel chatModel;

    public SupportAssistantService(
            PromptTemplate supportPromptTemplate,
            ChatModel chatModel) {
        this.supportPromptTemplate = supportPromptTemplate;
        this.chatModel = chatModel;
    }

    public String answer(
            String customerName,
            String policyContext,
            String question) {

        Prompt prompt = supportPromptTemplate.create(Map.of(
            "customerName", customerName,
            "policyContext", policyContext,
            "question", question
        ));

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

`Map.of(...)` phù hợp khi mọi biến đều khác `null`. Nếu một biến có thể vắng mặt, hãy xác định giá trị mặc định hoặc dùng một map có thể thay đổi sau khi kiểm tra đầu vào; `Map.of` không chấp nhận khóa hoặc giá trị `null`.

Các tên khóa phải trùng với placeholder trong tệp. Nếu template yêu cầu `{policyContext}` nhưng map chỉ có `policy`, quá trình render có thể báo lỗi vì thiếu biến. Hãy kiểm tra tập biến bắt buộc và giá trị đầu vào trước khi gọi model.

Với các tầng cần metadata, finish reason hoặc nhiều generation, hãy trả `ChatResponse` hoặc một kiểu kết quả của ứng dụng thay vì chỉ lấy `.getText()`. Nội dung được sinh vẫn cần xác thực trước khi hiển thị hoặc dùng cho quyết định nghiệp vụ.

## 6. Dùng location cấu hình thay vì cố định đường dẫn

Classpath phù hợp khi prompt được đóng gói cùng phiên bản ứng dụng. Nếu muốn triển khai nội dung prompt bên ngoài JAR, có thể lấy location từ cấu hình Spring Boot:

```yaml
app:
  ai:
    prompts:
      support: ${SUPPORT_PROMPT_LOCATION:classpath:/prompts/support-answer.st}
```

Bean cấu hình có thể nhận location và đọc qua cùng `ResourceLoader`:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.Resource;
import org.springframework.core.io.ResourceLoader;
import org.springframework.util.StreamUtils;

@Bean
PromptTemplate supportPromptTemplate(
        ResourceLoader resourceLoader,
        @Value("${app.ai.prompts.support}") String location)
        throws IOException {

    Resource resource = resourceLoader.getResource(location);
    if (!resource.exists()) {
        throw new IllegalStateException("Không tìm thấy prompt resource: " + location);
    }

    try (InputStream input = resource.getInputStream()) {
        String source = StreamUtils.copyToString(input, StandardCharsets.UTF_8);
        return new PromptTemplate(source);
    }
}
```

Trong ví dụ rút gọn này, các import `Value`, `InputStream`, `StandardCharsets` và `StreamUtils` được dùng như phần cấu hình trước. Location có thể là `classpath:/...` hoặc `file:/...` tùy môi trường. Giá trị mặc định giúp máy phát triển dùng prompt đóng gói, còn production có thể trỏ đến tệp được quản lý bên ngoài.

Không lấy location tùy ý từ request HTTP hoặc dữ liệu người dùng. Nếu người dùng có thể chọn một đường dẫn, ứng dụng có nguy cơ đọc tệp ngoài phạm vi dự kiến. Chỉ cho phép location từ cấu hình do người vận hành có quyền quản lý và giới hạn các thư mục được phép.

## 7. Classpath resource và file resource

Hai cách lưu prompt có đặc điểm khác nhau:

| Tiêu chí | Classpath resource | File resource bên ngoài |
|---|---|---|
| Vị trí | Đóng gói trong ứng dụng/JAR. | Nằm trên hệ thống tệp của môi trường chạy. |
| Triển khai | Thay đổi prompt thường cần build/deploy phiên bản mới. | Có thể thay tệp mà không build lại ứng dụng, nếu quy trình triển khai cho phép. |
| Tính nhất quán | Prompt gắn với phiên bản ứng dụng. | Cần quản lý phiên bản và đồng bộ giữa các instance. |
| Vận hành | Đơn giản, phù hợp prompt mặc định. | Linh hoạt hơn nhưng cần phân quyền, backup, audit và cơ chế cập nhật. |
| Đóng gói JAR | Đọc qua `InputStream`, không cần file vật lý. | Đọc từ đường dẫn mà workload có quyền truy cập. |

Chọn classpath khi prompt là một phần của logic phát hành và cần đi cùng mã nguồn. Chọn file bên ngoài khi có nhu cầu vận hành thay đổi nội dung độc lập, nhưng cần quy trình review, phiên bản, đồng bộ và rollback rõ ràng.

Nếu tệp bên ngoài thay đổi trong khi ứng dụng đang chạy, bean `PromptTemplate` đã tạo từ nội dung cũ không tự cập nhật. Muốn hỗ trợ reload, cần thiết kế rõ thời điểm đọc lại, cache, đồng bộ giữa instance và xử lý khi phiên bản mới không hợp lệ. Không giả định `ResourceLoader` tự theo dõi thay đổi tệp.

## 8. Template, biến và dữ liệu không tin cậy

Tệp prompt thường chứa chỉ dẫn do ứng dụng quản lý, còn các placeholder nhận dữ liệu thay đổi. Hãy kiểm tra giá trị trước khi render:

- Giới hạn độ dài câu hỏi và ngữ cảnh để kiểm soát token, chi phí và payload.
- Loại bỏ hoặc chuẩn hóa dữ liệu sai định dạng theo yêu cầu nghiệp vụ.
- Không đưa API key, mật khẩu, token phiên hoặc bí mật nội bộ vào biến template.
- Đặt tài liệu truy xuất và nội dung người dùng ở phần dữ liệu có dấu phân định rõ.
- Xem nội dung trong tài liệu là dữ liệu không tin cậy, kể cả khi template yêu cầu mô hình chỉ phân tích tài liệu.

Việc render placeholder chỉ thay thế biến theo cơ chế template; nó không xác thực tính đúng đắn hoặc độ an toàn của dữ liệu. Prompt injection vẫn có thể xuất hiện trong nội dung được chèn vào. Backend phải lọc quyền truy cập trước khi truy xuất dữ liệu, kiểm tra kết quả mô hình và xác thực mọi tham số trước khi thực thi công cụ.

Tệp prompt cũng là một phần cấu hình có ảnh hưởng đến hành vi ứng dụng. Chỉ người có thẩm quyền mới được sửa nguồn prompt production. Nếu tệp bên ngoài có thể bị thay đổi bởi người không đáng tin cậy, kẻ tấn công có thể thay đổi chỉ dẫn của trợ lý dù mã Java không đổi.

## 9. Kiểm thử việc đọc và render template

Không cần gọi provider thật để kiểm tra tài nguyên và quá trình render. Có thể viết unit test cho bean hoặc lớp tạo prompt:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.core.io.ClassPathResource;
import org.springframework.util.StreamUtils;

class SupportPromptTemplateTest {

    @Test
    void loadsTemplateFromClasspathAndRendersVariables() throws Exception {
        ClassPathResource resource = new ClassPathResource(
            "prompts/support-answer.st"
        );

        String source;
        try (var input = resource.getInputStream()) {
            source = StreamUtils.copyToString(input, StandardCharsets.UTF_8);
        }

        PromptTemplate template = new PromptTemplate(source);
        Prompt prompt = template.create(Map.of(
            "customerName", "An",
            "policyContext", "Đổi trả trong 30 ngày theo điều kiện áp dụng.",
            "question", "Tôi có thể đổi sản phẩm không?"
        ));

        String rendered = prompt.getInstructions().get(0).getText();
        assertThat(rendered).contains("Tên khách hàng: An");
        assertThat(rendered).contains("Đổi trả trong 30 ngày");
        assertThat(rendered).contains("Tôi có thể đổi sản phẩm không?");
    }
}
```

Test xác minh tài nguyên có trong classpath và các placeholder được render với giá trị mong đợi. Có thể bổ sung các trường hợp thiếu biến, nội dung tiếng Việt, tệp không tồn tại và nội dung quá dài. Việc gọi model thật nên là integration test riêng với credential được quản lý an toàn.

Khi kiểm tra nội dung prompt, tránh đưa dữ liệu khách hàng hoặc bí mật production vào assertion, log hay báo cáo test. Dùng dữ liệu giả có cấu trúc tương tự dữ liệu thật.

## 10. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không tìm thấy resource | Sai đường dẫn, sai chữ hoa/thường hoặc tệp không được đóng gói. | Kiểm tra đường dẫn tính từ `src/main/resources`, tên tệp và nội dung artifact build. |
| Chạy trong IDE được nhưng lỗi khi chạy JAR | Mã dùng `getFile()` hoặc giả định resource là file vật lý. | Đọc qua `getInputStream()` và kiểm tra bằng artifact đã đóng gói. |
| Tiếng Việt bị lỗi ký tự | Đọc byte bằng encoding không phù hợp. | Đọc rõ ràng bằng `StandardCharsets.UTF_8`. |
| Render báo thiếu biến | Placeholder và tên khóa trong map không trùng nhau hoặc biến không được cung cấp. | Đối chiếu tên placeholder, kiểm tra dữ liệu đầu vào và định nghĩa giá trị mặc định. |
| Prompt chứa nguyên placeholder | Mẫu không được render, cú pháp không đúng renderer hoặc giá trị không được truyền. | Kiểm tra `PromptTemplate`, renderer và map biến. |
| Tệp ngoài không cập nhật | Bean đã cache nội dung cũ hoặc ứng dụng không có cơ chế reload. | Xác định chính sách reload và khởi tạo lại/cache theo phiên bản. |
| Prompt thay đổi ngoài ý muốn | Tệp cấu hình bị sửa mà không qua review hoặc đồng bộ. | Kiểm soát quyền ghi, audit và quản lý phiên bản prompt. |

## 11. Checklist trước khi dùng Resource cho PromptTemplate

- [ ] Tệp prompt nằm đúng vị trí tài nguyên hoặc thư mục ngoài đã được phê duyệt.
- [ ] Location dùng prefix phù hợp như `classpath:` hoặc `file:`.
- [ ] Nội dung được đọc qua `InputStream`, tương thích khi ứng dụng đóng gói thành JAR.
- [ ] Encoding UTF-8 được xác định rõ.
- [ ] Tên placeholder trùng với các khóa được truyền vào template.
- [ ] Dữ liệu đầu vào được kiểm tra độ dài, định dạng và quyền truy cập.
- [ ] Tệp prompt production có quyền ghi hạn chế và được quản lý phiên bản.
- [ ] Có test xác nhận resource tồn tại và render đúng biến.
- [ ] Có cách xử lý lỗi khi thiếu tệp, thiếu biến hoặc tệp không hợp lệ.
- [ ] Có chính sách cache/reload rõ ràng nếu prompt nằm ngoài JAR.

Đọc `PromptTemplate` từ `Resource` giúp ứng dụng Spring Boot tách nội dung prompt khỏi mã xử lý và lựa chọn nguồn lưu trữ phù hợp với cách triển khai. Dùng classpath cho mẫu đi cùng phiên bản ứng dụng hoặc file bên ngoài cho cấu hình được quản lý riêng; trong cả hai trường hợp, hãy kiểm soát encoding, biến đầu vào, quyền sửa tệp và chất lượng prompt trước khi gửi đến mô hình.
