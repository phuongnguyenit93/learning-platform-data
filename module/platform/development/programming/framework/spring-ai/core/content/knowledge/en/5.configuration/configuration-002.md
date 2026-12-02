# Nạp cấu hình từ application.yml, biến môi trường và tham số khởi chạy

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích cơ chế externalized configuration của Spring Boot và lý do nên tách cấu hình khỏi mã nguồn.
- Khai báo cấu hình Spring AI provider trong `application.yml`.
- Ghi đè cấu hình bằng profile, biến môi trường, Java system properties và tham số dòng lệnh.
- Hiểu thứ tự ưu tiên giữa các nguồn cấu hình và cách Spring Boot ánh xạ tên biến môi trường.
- Nạp cấu hình bổ sung, quản lý bí mật và chẩn đoán giá trị cấu hình được áp dụng.

## 1. Vì sao cần externalized configuration?

Ứng dụng Spring Boot thường chạy ở nhiều môi trường như máy lập trình, kiểm thử, staging và production. Mỗi môi trường có thể dùng endpoint, tên model, timeout, giới hạn tài nguyên và thông tin xác thực khác nhau. Nếu đưa các giá trị này trực tiếp vào mã nguồn, mỗi lần đổi môi trường có thể buộc phải sửa và đóng gói lại ứng dụng; bí mật cũng dễ bị commit vào repository.

Spring Boot cung cấp **externalized configuration**: ứng dụng đọc giá trị từ nhiều nguồn bên ngoài và ánh xạ chúng vào cùng một hệ thống thuộc tính. Mã ứng dụng có thể sử dụng một tên property ổn định trong khi giá trị thực được thay đổi theo môi trường triển khai.

Với Spring AI, cách này cho phép service gọi `ChatModel` hoặc `ChatClient` mà không phải biết API key được lấy từ file cấu hình, biến môi trường hay hệ thống quản lý secret. Provider integration nhận các thuộc tính tương ứng để thiết lập kết nối và tùy chọn mô hình.

## 2. Khai báo cấu hình cơ bản trong application.yml

Spring Boot tự động tìm các file cấu hình theo quy ước, phổ biến nhất là `application.properties` và `application.yml`. YAML hỗ trợ cấu trúc phân cấp nên thường dễ đọc khi có nhiều nhóm thuộc tính.

Ví dụ, cấu hình provider OpenAI cho Spring AI:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:example-model}
```

Trong ví dụ:

- `spring.ai.openai.api-key` là property chứa thông tin xác thực của provider.
- `spring.ai.openai.chat.options.model` chọn tên model được provider hỗ trợ.
- `${OPENAI_API_KEY}` lấy giá trị từ property có tên `OPENAI_API_KEY`.
- `${OPENAI_CHAT_MODEL:example-model}` dùng biến môi trường nếu có, nếu không thì dùng giá trị mặc định minh họa `example-model`.

Tên property và cấu trúc cụ thể phụ thuộc provider cùng phiên bản Spring AI. Ví dụ này dành cho tích hợp OpenAI; không áp dụng nguyên xi cho provider khác. Hãy kiểm tra tài liệu của starter tương ứng để xác nhận tên property, tùy chọn model và cách cấu hình endpoint.

Không đưa API key thật vào `application.yml` được commit lên Git. File cấu hình trong repository chỉ nên chứa tên biến, placeholder hoặc giá trị không nhạy cảm.

## 3. Các nguồn cấu hình và thứ tự ưu tiên

Spring Boot tổng hợp các property source thành một `Environment`. Khi nhiều nguồn khai báo cùng một property, nguồn có độ ưu tiên cao hơn sẽ quyết định giá trị được sử dụng.

Ở mức khái quát, với ứng dụng Spring Boot thông thường, thứ tự thường gặp từ ưu tiên cao xuống thấp là:

1. Tham số dòng lệnh dạng `--property=value`.
2. Java system properties truyền bằng `-Dproperty=value`.
3. Biến môi trường của tiến trình.
4. Config data, gồm `application.yml`, file profile-specific và các vị trí cấu hình được import.
5. Các nguồn cấu hình mặc định khác như `@PropertySource` và default properties.

Đây là cách nhìn rút gọn để hiểu những nguồn thường dùng khi triển khai. Spring Boot còn có các property source khác tùy loại ứng dụng, như JNDI, servlet context, `SPRING_APPLICATION_JSON` và các nguồn dành cho kiểm thử. Thứ tự chi tiết có thể thay đổi theo phiên bản và môi trường; khi có xung đột khó giải thích, hãy đối chiếu tài liệu externalized configuration của đúng phiên bản Spring Boot.

Ví dụ, cùng một property được khai báo trong file YAML và biến môi trường:

```yaml
spring:
  ai:
    openai:
      chat:
        options:
          model: model-from-file
```

```powershell
$env:SPRING_AI_OPENAI_CHAT_OPTIONS_MODEL = "model-from-environment"
```

Khi khởi động ứng dụng trong tiến trình nhận biến môi trường này, giá trị từ biến môi trường ghi đè giá trị trong config data. Nếu tiếp tục truyền tham số `--spring.ai.openai.chat.options.model=model-from-command-line`, tham số dòng lệnh có độ ưu tiên cao hơn và sẽ được chọn.

Thứ tự ưu tiên giúp điều chỉnh ứng dụng mà không phải sửa file cấu hình đóng gói. Tuy nhiên, không nên sử dụng nhiều nguồn cho cùng một property nếu không có lý do rõ ràng; cấu hình trùng lặp làm khó truy vết giá trị cuối cùng.

## 4. Biến môi trường và relaxed binding

Biến môi trường thuận tiện trong container, hệ thống CI/CD và nền tảng triển khai. Spring Boot hỗ trợ **relaxed binding**, cho phép ánh xạ tên property theo những quy tắc nhất định thay vì yêu cầu mọi nguồn dùng cùng một cách viết.

Đối với biến môi trường được ánh xạ trực tiếp theo quy tắc của Spring Boot, tên canonical được chuyển đổi bằng cách:

- Thay dấu chấm `.` bằng dấu gạch dưới `_`.
- Bỏ dấu gạch ngang `-`.
- Chuyển toàn bộ thành chữ hoa.

Ví dụ:

| Property canonical | Biến môi trường tương ứng |
| --- | --- |
| `spring.ai.openai.chat.options.model` | `SPRING_AI_OPENAI_CHAT_OPTIONS_MODEL` |
| `spring.ai.openai.api-key` | `SPRING_AI_OPENAI_APIKEY` |
| `spring.profiles.active` | `SPRING_PROFILES_ACTIVE` |

Quy tắc bỏ dấu gạch ngang có thể gây nhầm lẫn với cách viết tự nhiên `API_KEY`. Một cách dễ hiểu và ít phụ thuộc vào việc nhớ tên biến đã biến đổi là đặt một biến riêng như `OPENAI_API_KEY`, rồi tham chiếu biến đó trong YAML bằng `${OPENAI_API_KEY}`.

Ví dụ thiết lập biến trong PowerShell cho tiến trình hiện tại:

```powershell
$env:OPENAI_API_KEY = "<secret-from-secret-store>"
$env:OPENAI_CHAT_MODEL = "<model-name>"
```

Trên Linux hoặc macOS, có thể truyền biến khi chạy lệnh:

```bash
OPENAI_API_KEY='<secret-from-secret-store>' \
OPENAI_CHAT_MODEL='<model-name>' \
java -jar app.jar
```

Các chuỗi trong dấu ngoặc nhọn chỉ là chỗ giữ chỗ; thay bằng giá trị được cấp từ môi trường an toàn. Không đưa giá trị thật vào tài liệu, lịch sử terminal dùng chung hoặc log.

Biến môi trường thường được kế thừa bởi tiến trình con tại thời điểm tiến trình được khởi chạy. Nếu thay đổi biến sau khi ứng dụng đã chạy, không nên giả định `Environment` của ứng dụng tự cập nhật. Với cấu hình thông thường, hãy khởi động lại ứng dụng hoặc sử dụng cơ chế refresh chuyên biệt nếu kiến trúc triển khai có hỗ trợ.

## 5. Java system properties và tham số dòng lệnh

Ngoài biến môi trường, có thể ghi đè property ngay trong lệnh khởi chạy.

**Java system properties** dùng tùy chọn `-D` của JVM. Tùy chọn này phải được đặt trước `-jar`:

```bash
java \
  -Dspring.ai.openai.chat.options.model=<model-name> \
  -jar app.jar
```

**Tham số dòng lệnh của Spring Boot** dùng dạng `--property=value` sau tên JAR:

```bash
java -jar app.jar \
  --spring.ai.openai.chat.options.model=<model-name>
```

Tham số dòng lệnh có độ ưu tiên cao hơn Java system properties trong thứ tự thông thường. Cả hai cách đều hữu ích để thử nghiệm hoặc ghi đè một giá trị trong một lần chạy. Với cấu hình ổn định của môi trường, nên quản lý qua hệ thống triển khai để mọi lần khởi chạy có thể tái lập.

Không truyền API key thật trực tiếp trên command line nếu có thể tránh. Tùy hệ điều hành và cách vận hành, tham số có thể xuất hiện trong lịch sử shell, danh sách tiến trình hoặc log của hệ thống triển khai. Ưu tiên secret store, secret được mount hoặc biến môi trường được quản lý phù hợp.

## 6. Tách cấu hình theo profile

**Profile** cho phép bật những nhóm bean và cấu hình phù hợp với một môi trường. Spring Boot hỗ trợ file profile-specific như `application-dev.yml`, `application-test.yml` và `application-prod.yml`.

Ví dụ cấu hình chung trong `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:example-model}
```

Trong `application-dev.yml`, có thể đặt những giá trị không nhạy cảm dành riêng cho môi trường phát triển:

```yaml
spring:
  ai:
    openai:
      chat:
        options:
          temperature: 0.2
```

Kích hoạt profile bằng biến môi trường:

```bash
SPRING_PROFILES_ACTIVE=dev java -jar app.jar
```

Hoặc bằng tham số dòng lệnh:

```bash
java -jar app.jar --spring.profiles.active=dev
```

File profile-specific được nạp cùng file cấu hình chung và có thể ghi đè các property tương ứng. Nguồn có ưu tiên cao hơn, chẳng hạn biến môi trường hoặc command-line argument, vẫn có thể ghi đè giá trị trong file profile.

Có thể dùng nhiều profile, ví dụ `dev,local`. Khi nhiều profile cùng khai báo một property, thứ tự kích hoạt và quy tắc xử lý của phiên bản Spring Boot quyết định giá trị cuối cùng. Hạn chế tạo nhiều profile chồng chéo nếu chúng làm cấu hình khó dự đoán.

### Kích hoạt cấu hình trong cùng một file YAML

YAML hỗ trợ nhiều document, phân cách bằng `---`. Có thể gắn một document với profile:

```yaml
spring:
  ai:
    openai:
      chat:
        options:
          temperature: 0.1
---
spring:
  config:
    activate:
      on-profile: prod
  ai:
    openai:
      chat:
        options:
          temperature: 0.0
```

Document thứ hai chỉ được áp dụng khi profile `prod` đang hoạt động. Không khai báo `spring.profiles.active` trong một document chỉ được kích hoạt bởi profile; hãy chọn profile từ nguồn cấu hình bên ngoài như biến môi trường hoặc tham số dòng lệnh.

## 7. Nạp cấu hình từ vị trí khác và config import

Theo mặc định, Spring Boot tìm config data ở những vị trí chuẩn như thư mục hiện tại và classpath. Có thể bổ sung hoặc thay đổi vị trí tìm file bằng các thuộc tính `spring.config.*`.

- `spring.config.additional-location` thêm vị trí cấu hình và các vị trí bổ sung thường có độ ưu tiên cao hơn vị trí mặc định.
- `spring.config.location` chỉ định vị trí cần dùng và có thể thay thế các vị trí tìm kiếm mặc định.
- `spring.config.import` cho phép một file cấu hình nhập thêm config data từ nguồn khác.

Ví dụ thêm một thư mục cấu hình bên ngoài:

```bash
java -jar app.jar \
  --spring.config.additional-location=optional:file:./config/
```

Tiền tố `optional:` cho phép ứng dụng tiếp tục khởi động nếu vị trí được chỉ định không tồn tại. Chỉ dùng nó khi cấu hình ở vị trí đó thực sự không bắt buộc. Nếu file chứa cấu hình thiết yếu, bỏ `optional:` để lỗi thiếu cấu hình được phát hiện sớm.

Ví dụ import một thư mục chứa secret được mount dưới dạng config tree:

```yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/"
```

Trong thư mục `/run/secrets/`, tên file có thể là `spring.ai.openai.api-key`; nội dung file được ánh xạ thành giá trị của property tương ứng. Cách này hữu ích khi nền tảng triển khai mount secret thành file. Đường dẫn và quyền đọc file cần được thiết lập đúng trong môi trường chạy.

Hãy phân biệt `spring.config.location` với `spring.config.additional-location`: dùng `location` khi muốn chủ động thay thế tập vị trí mặc định; dùng `additional-location` khi muốn giữ các vị trí chuẩn và bổ sung nguồn bên ngoài. Các thuộc tính điều khiển việc tìm config data được xử lý rất sớm trong quá trình khởi động, vì vậy nên truyền chúng qua biến môi trường, system property hoặc command line thay vì đặt trong một file mà ứng dụng chưa biết cách tìm.

## 8. Placeholder và tái sử dụng giá trị cấu hình

Placeholder `${...}` cho phép một property tham chiếu giá trị từ `Environment`. Có thể chỉ định giá trị mặc định bằng cú pháp `${property:default}`.

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:example-model}
```

Nếu `OPENAI_API_KEY` không có và không khai báo giá trị mặc định, ứng dụng có thể báo lỗi unresolved placeholder khi property được phân giải hoặc bind. Với bí mật bắt buộc, đây thường là hành vi mong muốn: ứng dụng phát hiện cấu hình thiếu thay vì âm thầm chạy với giá trị giả.

Chỉ đặt default cho những property có giá trị mặc định an toàn và hợp lý. Không đặt một chuỗi giả làm API key mặc định để che giấu lỗi thiếu secret. Có thể dùng placeholder để tái sử dụng một giá trị trong nhiều property, nhưng tránh tạo chuỗi tham chiếu vòng hoặc quá nhiều tầng khiến khó theo dõi.

## 9. Áp dụng cấu hình vào Spring AI Core

Sau khi Spring Boot nạp và hợp nhất property sources, auto-configuration của Spring AI đọc các property thuộc provider đã chọn để tạo những bean tích hợp. Service vẫn làm việc với abstraction như `ChatModel` hoặc `ChatClient`; phần cấu hình kết nối được xử lý ở tầng provider.

Ví dụ service sử dụng `ChatClient` đã được cấu hình:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class AssistantService {

    private final ChatClient chatClient;

    public AssistantService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
                .system("Trả lời ngắn gọn, nêu rõ khi không đủ thông tin.")
                .user(question)
                .call()
                .content();
    }
}
```

Service không đọc API key hoặc tên endpoint trực tiếp. Khi môi trường thay đổi, Spring Boot nạp giá trị tương ứng và provider integration sử dụng cấu hình đó. Đây là lý do cấu hình kết nối nên nằm ở tầng ứng dụng và triển khai, còn service tập trung vào nghiệp vụ.

Nếu ứng dụng dùng nhiều provider hoặc nhiều `ChatModel`, cần tổ chức property và bean rõ ràng cho từng tích hợp. Tránh để hai cấu hình khác nhau cùng ghi đè một property provider mà không chủ ý. Với mỗi model, xác định rõ credential, endpoint, tên model và các tùy chọn riêng.

## 10. Bảo vệ bí mật và kiểm soát cấu hình

API key, access token và mật khẩu là dữ liệu nhạy cảm. Nên áp dụng các nguyên tắc sau:

- Không commit bí mật thật vào `application.yml`, file `.env` hoặc mã nguồn.
- Dùng secret manager của nền tảng, biến môi trường được quản lý hoặc file secret được mount.
- Cấp quyền tối thiểu cho credential và tách credential theo môi trường khi phù hợp.
- Không ghi API key hoặc toàn bộ `Environment` ra log.
- Hạn chế quyền truy cập vào endpoint quản trị như Actuator `env` và `configprops`; các endpoint này có thể tiết lộ tên property hoặc thông tin cấu hình nhạy cảm dù giá trị đã được che.
- Xoay vòng credential khi có dấu hiệu bị lộ và cập nhật nguồn secret của môi trường triển khai.

Biến môi trường cũng có thể bị lộ qua công cụ quản lý tiến trình, log CI hoặc cấu hình pipeline nếu vận hành không cẩn thận. Việc chuyển bí mật từ YAML sang biến môi trường không tự động giải quyết toàn bộ bài toán bảo mật; cần bảo vệ cả nơi lưu trữ và đường truyền giá trị đến tiến trình.

## 11. Chẩn đoán giá trị cấu hình thực tế

Khi ứng dụng dùng sai model hoặc kết nối đến endpoint không mong muốn, hãy kiểm tra theo trình tự:

1. Xác định property canonical mà provider thực sự đọc, ví dụ `spring.ai.openai.chat.options.model`.
2. Liệt kê những nguồn đang khai báo property đó: file chung, file profile, biến môi trường, system property hoặc command line.
3. Xác định nguồn nào có độ ưu tiên cao nhất trong phiên bản và loại ứng dụng đang chạy.
4. Kiểm tra profile đang hoạt động và các config location/import.
5. Kiểm tra log khởi động và báo cáo cấu hình một cách có chọn lọc, không in secret.
6. Xác minh model và endpoint được provider hỗ trợ, rồi thử request trong môi trường kiểm thử phù hợp.

Có thể bật debug khi khởi động để xem báo cáo điều kiện auto-configuration của Spring Boot. Báo cáo này giúp hiểu vì sao một cấu hình được áp dụng hoặc bỏ qua; nó không thay thế việc xác minh giá trị cuối cùng của từng property.

Với Actuator, chỉ bật và công bố các endpoint cần thiết. Nếu dùng `/actuator/env` hoặc `/actuator/configprops` để điều tra, phải giới hạn truy cập, cấu hình che dữ liệu nhạy cảm và tránh sao chép output có chứa thông tin nội bộ vào ticket hoặc log công khai.

## 12. Ghi nhớ

Spring Boot hợp nhất nhiều nguồn cấu hình vào `Environment`. Trong những nguồn thường dùng, command-line arguments có ưu tiên cao hơn Java system properties, biến môi trường và config data. Profile cho phép điều chỉnh cấu hình theo môi trường; relaxed binding giúp ánh xạ tên property giữa YAML, Java và biến môi trường.

Trong Spring AI Core, provider starter đọc cấu hình đã được nạp để tạo các bean như `ChatModel` và `ChatClient.Builder`. Nhờ externalized configuration, cùng một ứng dụng có thể chạy ở nhiều môi trường với model và credential phù hợp mà không phải sửa mã nguồn. Hãy quản lý bí mật bằng nguồn an toàn, kiểm soát profile và kiểm tra nguồn ghi đè khi giá trị thực tế khác mong đợi.

## Câu hỏi tự kiểm tra

1. Vì sao nên tách API key và tên model khỏi mã nguồn?
2. Khi cùng một property xuất hiện trong `application.yml`, biến môi trường và command line, nguồn nào thường có ưu tiên cao nhất?
3. Spring Boot chuyển property `spring.ai.openai.api-key` thành tên biến môi trường theo quy tắc nào?
4. Profile-specific file có thể ghi đè cấu hình chung trong trường hợp nào?
5. Khi nào nên dùng `spring.config.additional-location` thay vì `spring.config.location`?
6. Vì sao không nên in toàn bộ `Environment` hoặc output Actuator ra log?
