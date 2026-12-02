# Chuyển kết quả sang class hoặc record bằng entity

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao ứng dụng nên ánh xạ phản hồi của mô hình thành kiểu dữ liệu Java có cấu trúc.
- Dùng `ChatClient` và `.entity(...)` để chuyển kết quả thành class hoặc record.
- Ánh xạ danh sách và kiểu dữ liệu generic bằng `ParameterizedTypeReference`.
- Hiểu vai trò của `BeanOutputConverter` và format instructions.
- Kiểm tra dữ liệu sau khi chuyển đổi, xử lý lỗi parse và bảo vệ ranh giới nghiệp vụ.
- Phân biệt DTO nhận từ mô hình với entity lưu trữ trong cơ sở dữ liệu.

## 1. Vì sao cần chuyển kết quả thành kiểu Java?

Khi gọi mô hình bằng `.content()`, ứng dụng nhận một chuỗi văn bản. Chuỗi này phù hợp để hiển thị hoặc đọc trực tiếp, nhưng khó sử dụng an toàn trong logic nghiệp vụ. Nếu cần lấy tên sản phẩm, giá, danh sách lợi ích hoặc phân loại yêu cầu, việc tự tách chuỗi bằng thao tác tìm kiếm văn bản rất dễ sai khi cách diễn đạt thay đổi.

Structured output cho phép ứng dụng mô tả hình dạng dữ liệu mong muốn và chuyển phản hồi thành một kiểu Java. Thay vì xử lý chuỗi, service có thể làm việc với getter hoặc accessor có kiểu rõ ràng.

Ví dụ, ứng dụng cần nhận một đề xuất sản phẩm gồm:

- Tên sản phẩm.
- Mô tả ngắn.
- Giá tham khảo.
- Danh sách lợi ích.

Một Java `record` mô tả hợp đồng này rõ ràng hơn một đoạn văn tự do. Sau khi chuyển đổi, ứng dụng vẫn phải kiểm tra giá trị và quyền sử dụng dữ liệu trước khi lưu hoặc thực hiện hành động.

## 2. Khai báo kiểu dữ liệu đích bằng record

Java record phù hợp với dữ liệu đầu ra vì nó biểu diễn một tập giá trị bất biến, có constructor và accessor được sinh tự động.

```java
import java.math.BigDecimal;
import java.util.List;

public record ProductBrief(
        String name,
        String summary,
        BigDecimal estimatedPrice,
        List<String> benefits) {
}
```

Trong ví dụ:

- `name` và `summary` là chuỗi.
- `estimatedPrice` dùng `BigDecimal` để tránh sai số nhị phân khi biểu diễn số thập phân.
- `benefits` là danh sách chuỗi.

Record không tự bảo đảm các giá trị có ý nghĩa nghiệp vụ. Mô hình vẫn có thể trả tên rỗng, giá âm, danh sách quá dài hoặc thông tin không có căn cứ. Kiểu dữ liệu chỉ giúp kiểm tra hình dạng và chuyển đổi giá trị; validation cần được thực hiện riêng.

Nếu dự án dùng Java class thay vì record, có thể khai báo POJO với constructor, getter/setter và các quy tắc Jackson phù hợp. Kiểu đích cần tương thích với converter được sử dụng.

## 3. Chuyển kết quả bằng ChatClient.entity()

Spring AI `ChatClient` cung cấp phương thức `.entity(...)` trên kết quả gọi đồng bộ để ánh xạ nội dung mô hình sinh thành kiểu Java mong muốn.

Ví dụ service yêu cầu mô hình tạo thông tin sản phẩm:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class ProductBriefService {

    private final ChatClient chatClient;

    public ProductBriefService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public ProductBrief createBrief(String productData) {
        return chatClient.prompt()
                .system("""
                        Bạn là trợ lý chuẩn hóa thông tin sản phẩm.
                        Chỉ sử dụng dữ liệu được cung cấp.
                        Không tự suy đoán giá hoặc đặc tính không có trong dữ liệu.
                        """)
                .user(user -> user
                        .text("""
                              Chuyển dữ liệu sản phẩm sau thành thông tin có cấu trúc:
                              {productData}
                              """)
                        .param("productData", productData))
                .call()
                .entity(ProductBrief.class);
    }
}
```

`entity(ProductBrief.class)` cho Spring AI biết kiểu dữ liệu đích. Trong luồng chuyển đổi phổ biến, Spring AI sử dụng output converter phù hợp, tạo chỉ dẫn định dạng cho mô hình và chuyển nội dung trả về thành instance của kiểu đích.

Đây là thao tác đồng bộ: `.call()` thực hiện lời gọi mô hình và `.entity(...)` lấy kết quả đã chuyển đổi. Nếu cần giữ metadata như usage hoặc finish reason, hãy dùng API response tương ứng của phiên bản Spring AI đang dùng thay vì chỉ lấy entity.

Tên package, overload và hành vi converter có thể thay đổi giữa các phiên bản Spring AI. Đối chiếu Javadoc của dependency trong dự án trước khi áp dụng.

## 4. Điều gì xảy ra trong quá trình chuyển đổi?

Quá trình có thể được hình dung qua các bước:

1. Ứng dụng khai báo class hoặc record đích.
2. Output converter phân tích kiểu đích và tạo format instructions, thường mô tả cấu trúc JSON cần có.
3. Spring AI đưa chỉ dẫn định dạng cùng yêu cầu nghiệp vụ vào prompt.
4. Mô hình sinh nội dung theo định dạng được yêu cầu.
5. Converter đọc nội dung phản hồi, phân tích dữ liệu và ánh xạ vào class hoặc record.
6. Ứng dụng kiểm tra kết quả theo quy tắc nghiệp vụ trước khi sử dụng.

```mermaid
flowchart TD
    A[Class hoặc record đích] --> B[Output converter tạo format instructions]
    C[System instruction và user request] --> D[Tạo Prompt]
    B --> D
    D --> E[ChatClient gọi model]
    E --> F[Model sinh nội dung có cấu trúc]
    F --> G[Converter parse và ánh xạ]
    G --> H{Chuyển đổi thành công?}
    H -- Không --> I[Xử lý lỗi định dạng]
    H -- Có --> J[Validate dữ liệu]
    J --> K{Hợp lệ nghiệp vụ?}
    K -- Không --> L[Từ chối hoặc yêu cầu xử lý lại có kiểm soát]
    K -- Có --> M[Sử dụng DTO trong ứng dụng]
```

Điểm quan trọng là converter xử lý việc chuyển đổi cấu trúc. Nó không chứng minh nội dung do mô hình sinh ra là đúng, hợp lệ về nghiệp vụ hoặc có nguồn đáng tin cậy.

## 5. Chuyển thành class hoặc record lồng nhau

Kiểu đích có thể chứa object lồng nhau, enum hoặc danh sách. Ví dụ:

```java
import java.util.List;

public record SupportAnalysis(
        String category,
        String priority,
        String summary,
        CustomerAction customerAction,
        List<String> missingInformation) {

    public record CustomerAction(
            String title,
            String description) {
    }
}
```

Prompt cần mô tả ý nghĩa từng trường và những giá trị được phép. Với `category` hoặc `priority`, nếu miền giá trị hữu hạn, nên dùng enum để kiểm soát chặt hơn:

```java
public enum SupportPriority {
    LOW,
    NORMAL,
    HIGH,
    URGENT
}
```

Khi dùng enum, mô hình phải trả một giá trị có thể ánh xạ chính xác. Nếu provider hoặc converter không thể ánh xạ giá trị không hợp lệ, quá trình chuyển đổi có thể thất bại. Hãy hướng dẫn model sử dụng đúng tên enum và vẫn kiểm tra kết quả sau khi parse.

Không nên tạo kiểu đích quá sâu hoặc có nhiều trường không cần thiết. Hợp đồng càng rõ và gọn, mô hình càng dễ tạo dữ liệu phù hợp và ứng dụng càng dễ kiểm tra.

## 6. Chuyển danh sách hoặc kiểu generic

Với kiểu đơn giản như `ProductBrief`, có thể truyền `Class<T>`. Với kiểu generic như `List<ProductBrief>`, Java type erasure khiến `List.class` không giữ thông tin kiểu phần tử. Dùng `ParameterizedTypeReference` để cung cấp đầy đủ kiểu đích:

```java
import java.util.List;

import org.springframework.core.ParameterizedTypeReference;

List<ProductBrief> products = chatClient.prompt()
        .user("Tạo danh sách ba đề xuất sản phẩm từ dữ liệu sau: " + catalogData)
        .call()
        .entity(new ParameterizedTypeReference<List<ProductBrief>>() {});
```

`ParameterizedTypeReference` giữ thông tin kiểu generic tại runtime để converter biết mỗi phần tử cần được ánh xạ thành `ProductBrief`.

Với map hoặc cấu trúc generic phức tạp, hãy xác định rõ kiểu key/value và kiểm thử converter của phiên bản đang dùng. Tránh dùng `Map<String, Object>` cho mọi trường hợp nếu ứng dụng cần một hợp đồng ổn định; class hoặc record giúp phát hiện lỗi kiểu sớm hơn.

## 7. Dùng BeanOutputConverter trực tiếp

Trong trường hợp cần kiểm soát format instructions hoặc tách bước render prompt khỏi bước gọi model, có thể sử dụng `BeanOutputConverter` trực tiếp.

```java
import org.springframework.ai.converter.BeanOutputConverter;

BeanOutputConverter<ProductBrief> converter =
        new BeanOutputConverter<>(ProductBrief.class);

String formatInstructions = converter.getFormat();

String rawContent = chatClient.prompt()
        .user(user -> user
                .text("""
                      Tạo thông tin sản phẩm từ dữ liệu sau:
                      {data}

                      {format}
                      """)
                .param("data", productData)
                .param("format", formatInstructions))
        .call()
        .content();

ProductBrief result = converter.convert(rawContent);
```

`getFormat()` cung cấp chỉ dẫn định dạng mà converter cần. `convert(...)` thực hiện parse và ánh xạ chuỗi đầu ra thành kiểu đích. Cách này hữu ích khi ứng dụng cần ghi nhận raw content, tự kiểm soát prompt hoặc dùng cùng converter ở nhiều nơi.

Với tác vụ thông thường, `.entity(ProductBrief.class)` ngắn gọn hơn vì Spring AI kết hợp bước tạo format instructions và chuyển đổi trong API của `ChatClient`. `BeanOutputConverter` là một lựa chọn mức thấp hơn khi cần kiểm soát rõ từng bước.

## 8. Thêm validation cho record

Sau khi converter tạo object, ứng dụng cần kiểm tra dữ liệu. Jakarta Bean Validation có thể đặt ràng buộc ngay trên record component:

```java
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

import java.math.BigDecimal;
import java.util.List;

public record ValidatedProductBrief(
        @NotBlank @Size(max = 120) String name,
        @NotBlank @Size(max = 500) String summary,
        @NotNull @DecimalMin("0.0") BigDecimal estimatedPrice,
        @NotEmpty @Size(max = 5) List<@NotBlank String> benefits) {
}
```

Các annotation chỉ khai báo quy tắc. Việc chuyển đổi bằng `.entity(...)` không đồng nghĩa Bean Validation tự động chạy. Service có thể inject `jakarta.validation.Validator` và gọi kiểm tra sau khi chuyển đổi:

```java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import java.util.Set;

public ValidatedProductBrief createAndValidate(String productData) {
    ValidatedProductBrief result = chatClient.prompt()
            .user("Chuẩn hóa dữ liệu sản phẩm sau: " + productData)
            .call()
            .entity(ValidatedProductBrief.class);

    Set<ConstraintViolation<ValidatedProductBrief>> violations =
            validator.validate(result);

    if (!violations.isEmpty()) {
        throw new IllegalArgumentException("Dữ liệu do model tạo không hợp lệ");
    }

    return result;
}
```

Ứng dụng cần có implementation Bean Validation phù hợp, thường được cung cấp qua dependency validation của Spring Boot. Không trả chi tiết nội bộ của violation cho người dùng nếu thông tin đó tiết lộ dữ liệu hoặc cấu trúc hệ thống.

Ngoài Bean Validation, vẫn cần kiểm tra các quy tắc nghiệp vụ như giá nằm trong phạm vi cho phép, mã sản phẩm có tồn tại, danh mục có hợp lệ và dữ liệu có thuộc tenant hiện tại hay không.

## 9. Phân biệt DTO với entity lưu trữ

Trong bài này, từ `entity` trong `.entity(ProductBrief.class)` chỉ kiểu Java đích dùng để ánh xạ structured output. Nó không bắt buộc phải là JPA `@Entity` hay đối tượng được lưu trong cơ sở dữ liệu.

Nên dùng DTO hoặc record chuyên biệt để nhận dữ liệu từ mô hình:

```text
Model response
      |
      v
ProductBrief DTO / record
      |
      v
Parse và validation
      |
      v
Kiểm tra quyền và quy tắc nghiệp vụ
      |
      v
Mapping sang ProductEntity
      |
      v
Repository lưu dữ liệu
```

Không nên chuyển trực tiếp phản hồi chưa xác thực thành JPA entity rồi lưu. Mô hình có thể tự sinh ID, trạng thái, giá hoặc trường quyền sở hữu không hợp lệ. Ứng dụng phải tự xác định các trường nhạy cảm như tenant ID, user ID, trạng thái phê duyệt và audit metadata.

Nếu cần lưu dữ liệu, hãy tạo entity từ DTO sau khi xác thực quyền, tra cứu các tham chiếu cần thiết và kiểm tra mọi ràng buộc. Giá trị do mô hình đề xuất chỉ là dữ liệu đầu vào để ứng dụng xem xét.

## 10. Xử lý lỗi chuyển đổi

Structured output có thể thất bại dù HTTP request đến provider thành công. Một số trường hợp thường gặp:

| Lỗi | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| JSON không hợp lệ | Model thêm lời giải thích, markdown fence hoặc dấu phẩy sai cú pháp. | Làm rõ format instructions; kiểm tra raw output đã được che dữ liệu. |
| Thiếu trường bắt buộc | Model không tạo đủ thuộc tính của record. | Nêu rõ trường bắt buộc, bổ sung validation và đánh giá prompt. |
| Sai kiểu dữ liệu | Giá trị số trả thành chuỗi hoặc object trả sai cấu trúc. | Dùng kiểu đích rõ ràng, hướng dẫn định dạng và kiểm tra converter. |
| Enum không hợp lệ | Model trả giá trị ngoài miền enum. | Liệt kê giá trị hợp lệ và xử lý lỗi mapping. |
| Response bị cắt | Giới hạn output token hoặc kết thúc do provider. | Kiểm tra finish reason, giới hạn token và kích thước schema. |
| Nội dung rỗng | Provider trả response rỗng hoặc model không hoàn thành. | Phân loại lỗi, thử lại có giới hạn nếu nguyên nhân tạm thời. |
| Dữ liệu đúng cấu trúc nhưng sai nghiệp vụ | Model sinh giá trị có vẻ hợp lệ nhưng không đúng nguồn. | Validation nghiệp vụ và đối chiếu dữ liệu chuẩn. |

Phân biệt lỗi gọi provider với lỗi chuyển đổi. Lỗi mạng, xác thực hoặc rate limit xảy ra ở tầng gọi; lỗi parse thường xảy ra sau khi đã có nội dung response. Không retry vô hạn cho một lỗi JSON/schema lặp lại với cùng prompt.

Nếu có cơ chế sửa hoặc yêu cầu model tạo lại output, cần giới hạn số lần và chỉ gửi lại thông tin lỗi cần thiết. Không đưa exception stack trace, thông tin nội bộ hoặc dữ liệu nhạy cảm vào prompt sửa lỗi.

## 11. Structured output không bảo đảm tính đúng đắn

Chuyển thành record thành công chỉ chứng minh dữ liệu có thể được ánh xạ vào kiểu Java. Nó không chứng minh:

- Giá trị có đúng với thực tế hay không.
- Mô hình có căn cứ cho từng trường hay không.
- Người dùng có quyền xem hoặc sử dụng dữ liệu đó hay không.
- Giá trị có phù hợp chính sách và quy tắc nghiệp vụ hay không.
- Model có bỏ sót thông tin quan trọng hay không.

Với dữ liệu truy xuất, có thể giữ metadata nguồn ở phía ứng dụng và yêu cầu mô hình trả thêm danh sách nguồn tham khảo. Tuy nhiên, ứng dụng cần xác minh các nguồn đó dựa trên mapping do server quản lý, không tin một URL hoặc mã tài liệu do model tự bịa.

Với dữ liệu quan trọng như giá, trạng thái đơn hàng hoặc quyền truy cập, hãy lấy giá trị chuẩn từ hệ thống nghiệp vụ. Mô hình có thể tóm tắt hoặc giải thích dữ liệu, nhưng không nên là nguồn xác thực duy nhất.

## 12. Kiểm thử structured output

Một bộ kiểm thử nên bao gồm nhiều lớp:

| Cấp kiểm thử | Nội dung |
| --- | --- |
| Unit test cho DTO | Kiểm tra validation, enum, miền giá trị và quy tắc nghiệp vụ. |
| Converter test | Chuyển JSON hợp lệ, thiếu trường, sai kiểu, enum lạ và JSON lỗi thành record. |
| Service test | Mock `ChatClient` hoặc tầng gọi model để xác nhận service yêu cầu đúng kiểu đích và xử lý lỗi. |
| Integration test | Kiểm tra prompt, converter và provider test kết hợp với nhau. |
| Evaluation test | Đánh giá độ chính xác và độ đầy đủ trên tập dữ liệu đại diện qua nhiều lần sinh. |

Không nên chỉ dùng một response cố định làm thước đo chất lượng của mô hình. Với đầu ra không tất định, đánh giá theo schema validity, field-level accuracy, tỷ lệ thiếu trường, độ bám nguồn và các quy tắc nghiệp vụ. Với trường quan trọng, nên có test case âm và dữ liệu mâu thuẫn.

## 13. Ghi nhớ

Spring AI `ChatClient` có thể chuyển kết quả thành class hoặc record bằng `.entity(...)`. Kiểu đích mô tả cấu trúc dữ liệu; `BeanOutputConverter` hỗ trợ tạo format instructions và parse phản hồi thành object. Với danh sách generic, dùng `ParameterizedTypeReference` để giữ thông tin kiểu phần tử.

Converter không thay thế validation. Sau khi ánh xạ, hãy kiểm tra ràng buộc Java, quy tắc nghiệp vụ, quyền truy cập và nguồn dữ liệu. Dùng DTO/record để nhận output, rồi mới ánh xạ sang entity lưu trữ sau khi xác thực. Structured output giúp dữ liệu dễ xử lý hơn nhưng không bảo đảm mô hình sinh ra sự thật.

## Câu hỏi tự kiểm tra

1. Vì sao chuyển phản hồi thành record an toàn và dễ bảo trì hơn việc tự tách chuỗi?
2. `.entity(ProductBrief.class)` đảm nhiệm bước nào trong lời gọi `ChatClient`?
3. Vì sao cần `ParameterizedTypeReference` khi chuyển thành `List<ProductBrief>`?
4. `BeanOutputConverter` cung cấp những khả năng nào?
5. Vì sao Bean Validation không tự động chạy chỉ vì đã gọi `.entity(...)`?
6. Vì sao không nên lưu trực tiếp phản hồi của mô hình vào JPA entity?
