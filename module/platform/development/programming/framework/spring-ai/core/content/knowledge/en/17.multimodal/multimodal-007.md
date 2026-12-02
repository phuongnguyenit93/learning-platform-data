# Phân biệt hiểu nội dung ảnh với sinh ảnh

Trong ứng dụng AI, “làm việc với ảnh” có thể chỉ hai hướng xử lý rất khác nhau. **Hiểu nội dung ảnh (image understanding)** nhận một ảnh có sẵn làm đầu vào để model phân tích và trả lời bằng văn bản hoặc dữ liệu có cấu trúc. **Sinh ảnh (image generation)** nhận mô tả bằng văn bản hoặc đầu vào được hỗ trợ để tạo ra một ảnh mới. Một số dịch vụ có thể hỗ trợ cả hai, nhưng API, model, dữ liệu trao đổi và cách kiểm tra kết quả không giống nhau.

Trong Spring AI, hiểu ảnh thường được thực hiện bằng một chat model có khả năng đa phương thức: ứng dụng tạo `UserMessage` chứa text và `Media`, sau đó gọi `ChatModel` hoặc `ChatClient`. Sinh ảnh thường đi qua abstraction `ImageModel`, nhận `ImagePrompt` và trả `ImageResponse`. Chọn đúng luồng giúp ứng dụng gửi đúng loại dữ liệu, chọn đúng model/provider và xử lý kết quả phù hợp.

## 1. Hai hướng xử lý ảnh khác nhau

| Tiêu chí | Hiểu nội dung ảnh | Sinh ảnh |
|---|---|---|
| Mục tiêu | Phân tích một ảnh đã có | Tạo một ảnh mới từ mô tả hoặc đầu vào được hỗ trợ |
| Đầu vào chính | Ảnh cùng câu hỏi/hướng dẫn | Prompt mô tả ảnh mong muốn và image options |
| API Spring AI thường dùng | `ChatModel`, `ChatClient`, `UserMessage`, `Media`, `Prompt` | `ImageModel`, `ImagePrompt`, `ImageOptions` |
| Kết quả | `ChatResponse`, thường là text hoặc structured output | `ImageResponse`, thường chứa một hay nhiều `ImageGeneration` |
| Cách sử dụng | Mô tả, hỏi đáp, trích xuất thông tin, phân loại | Tạo minh họa, concept art, ảnh sản phẩm hoặc nội dung hình ảnh |
| Kiểm tra chính | Model có nhận ảnh và trả lời đúng nội dung không? | Ảnh có đáp ứng prompt, kích thước, số lượng và yêu cầu sử dụng không? |

Ví dụ phân biệt:

- “Đọc ảnh hóa đơn này và trích xuất ngày, tổng tiền” là **hiểu ảnh**.
- “Tạo ảnh minh họa một quán cà phê phong cách tối giản” là **sinh ảnh**.
- “Tạo một ảnh mới dựa trên ảnh tham chiếu” có thể là image-to-image hoặc image editing; cần kiểm tra capability riêng của provider/model, không mặc định rằng API sinh ảnh text-to-image nào cũng hỗ trợ.

```mermaid
flowchart LR
    A[Ảnh có sẵn] --> B[ChatModel có vision]
    C[Câu hỏi về ảnh] --> B
    B --> D[ChatResponse: text hoặc dữ liệu]

    E[Mô tả ảnh mong muốn] --> F[ImagePrompt]
    F --> G[ImageModel]
    G --> H[ImageResponse: ảnh mới]
```

## 2. Hiểu ảnh: ảnh là đầu vào của chat model

Để model phân tích ảnh, ứng dụng cần một chat model hỗ trợ image input/vision ở đúng provider và model ID đang dùng. Message người dùng có thể chứa phần text nêu nhiệm vụ và một hoặc nhiều phần media. Provider integration chuyển nội dung đó sang định dạng mà API của model hỗ trợ.

Ví dụ dùng ảnh PNG từ một Spring `Resource`:

```java
Resource imageResource = new ClassPathResource("images/invoice-sample.png");

UserMessage userMessage = UserMessage.builder()
        .text("Mô tả nội dung hóa đơn và nêu tổng tiền nếu đọc được.")
        .media(new Media(MimeTypeUtils.IMAGE_PNG, imageResource))
        .build();

ChatResponse response = chatModel.call(new Prompt(userMessage));
String answer = response.getResult().getOutput().getText();
```

Các import được lược bỏ. Ví dụ minh họa đường đi phổ biến trong Spring AI; kiểm tra kiểu `Media`, cách tạo `Resource` và khả năng vision của provider starter ở phiên bản dự án đang sử dụng.

Điểm quan trọng là model nhận **ảnh làm dữ liệu cần phân tích**. Ứng dụng đặt câu hỏi bằng text, còn model trả về nội dung diễn giải. Kết quả không phải một file ảnh mới.

### 2.1. Dùng ChatClient cho luồng hiểu ảnh

Nếu service đang dùng `ChatClient`, có thể xây dựng prompt với system instruction và user message có media:

```java
String description = chatClient.prompt()
        .system("Bạn là trợ lý phân tích ảnh. Chỉ mô tả chi tiết quan sát được; nêu rõ khi không chắc chắn.")
        .user(user -> user
                .text("Mô tả các vật thể chính, màu sắc và bố cục trong ảnh.")
                .media(new Media(MimeTypeUtils.IMAGE_PNG, imageResource)))
        .call()
        .content();
```

Cú pháp lambda và overload media có thể khác theo phiên bản Spring AI. Nếu API fluent của phiên bản đang dùng không cung cấp đúng overload này, tạo `UserMessage` tường minh rồi gửi qua `ChatModel`. Không chuyển ảnh thành chuỗi base64 trong prompt text nếu provider integration đã có cơ chế `Media` chuyên dụng.

### 2.2. Dùng structured output cho tác vụ trích xuất

Với ảnh hóa đơn, thẻ sản phẩm hoặc biểu mẫu, ứng dụng có thể yêu cầu model trả về object thay vì đoạn mô tả tự do:

```java
public record InvoiceFields(
        String invoiceNumber,
        String invoiceDate,
        String currency,
        BigDecimal totalAmount) {}

InvoiceFields fields = chatClient.prompt()
        .system("Trích xuất các trường nhìn thấy được. Nếu không đọc được, để trường tương ứng null; không tự suy đoán.")
        .user(user -> user
                .text("Trích xuất số hóa đơn, ngày, tiền tệ và tổng tiền từ ảnh này.")
                .media(new Media(MimeTypeUtils.IMAGE_PNG, imageResource)))
        .call()
        .entity(InvoiceFields.class);
```

Structured output giúp chuyển phản hồi thành kiểu Java, nhưng không chứng minh model đã đọc chính xác ảnh. Cần kiểm tra định dạng ngày, tiền tệ, tổng tiền, trường thiếu và đối chiếu các giá trị quan trọng với ảnh hoặc nguồn dữ liệu đáng tin cậy. Với hóa đơn hoặc chứng từ có tác động tài chính, nên có bước xác nhận của người dùng/nhân viên trước khi ghi nhận nghiệp vụ.

## 3. Sinh ảnh: dùng ImageModel và ImagePrompt

Sinh ảnh là một tác vụ tạo nội dung. Ứng dụng gửi mô tả ảnh và các tùy chọn mà model/provider hỗ trợ; model trả về kết quả ảnh. Spring AI có abstraction `ImageModel` cùng các kiểu `ImagePrompt`, `ImageResponse` và `ImageGeneration` cho luồng này.

Ví dụ tối giản:

```java
ImagePrompt imagePrompt = new ImagePrompt(
        "Một minh họa quán cà phê nhỏ phong cách tối giản, ánh sáng buổi sáng, " +
        "bố cục thoáng, không có chữ hoặc logo."
);

ImageResponse imageResponse = imageModel.call(imagePrompt);
ImageGeneration generation = imageResponse.getResult();
Image generatedImage = generation.getOutput();
```

`imageModel` là bean `ImageModel` được cấu hình từ provider image generation tương ứng. Ví dụ minh họa kiểu API chung; một số provider có thể trả nhiều generation, URL hoặc dữ liệu base64, và các trường có sẵn phụ thuộc implementation.

Ứng dụng cần đọc output ảnh từ `ImageGeneration`, sau đó xác định ảnh được cung cấp dưới dạng URL, base64 hoặc cách tham chiếu khác. Không xử lý `ImageResponse` như `ChatResponse` và không gọi `.content()` như thể kết quả luôn là text.

### 3.1. Cấu hình tùy chọn sinh ảnh

Provider/model sinh ảnh có thể hỗ trợ các tùy chọn như:

- Model ID.
- Chiều rộng và chiều cao.
- Số lượng ảnh cần tạo.
- Định dạng hoặc chất lượng ảnh.
- Style, mức độ chi tiết hoặc tham số riêng của provider.

Không phải model nào cũng hỗ trợ tất cả tùy chọn hoặc cùng giá trị. Dùng `ImageOptions`/provider-specific options được starter cung cấp và xác minh tên property, miền giá trị theo phiên bản. Không cho client tùy ý truyền model ID, kích thước cực lớn hoặc số lượng ảnh không giới hạn.

Ví dụ khái niệm với options:

```java
ImageOptions options = ImageOptions.builder()
        .withWidth(1024)
        .withHeight(1024)
        .withN(1)
        .build();

ImagePrompt prompt = new ImagePrompt(
        "Minh họa một chiếc xe đạp thành phố màu xanh, nền đơn sắc.",
        options
);

ImageResponse response = imageModel.call(prompt);
```

Builder và tên method có thể thay đổi theo phiên bản Spring AI/provider. Một số tùy chọn chỉ có trong implementation cụ thể. Hãy dùng đúng API trong dependency đang cài đặt và kiểm tra provider có hỗ trợ kích thước, số ảnh và model ID đã chọn hay không.

## 4. Đọc kết quả sinh ảnh

Kết quả sinh ảnh thường được biểu diễn bằng `ImageResponse`, chứa một hoặc nhiều `ImageGeneration`. Mỗi generation có output `Image`; output có thể cung cấp URL hoặc dữ liệu base64 tùy provider.

```java
ImageResponse response = imageModel.call(imagePrompt);

for (ImageGeneration item : response.getResults()) {
    Image output = item.getOutput();
    String url = output.getUrl();
    String base64 = output.getB64Json();
    // Chọn cách nhận dữ liệu phù hợp với response thực tế.
}
```

Các accessor `getResults()`, `getUrl()` và `getB64Json()` minh họa những API thường gặp; hãy kiểm tra class của phiên bản Spring AI và provider đang dùng. Không giả định URL và base64 cùng tồn tại. Kiểm tra giá trị null và xử lý theo định dạng mà provider trả về.

### 4.1. URL ảnh

Nếu provider trả URL, URL có thể chỉ tồn tại trong thời gian ngắn hoặc yêu cầu quyền truy cập. Ứng dụng cần xác định có tải ảnh về kho lưu trữ của mình hay không, kiểm tra nguồn URL và thời hạn trước khi lưu tham chiếu. Không gửi URL nội bộ hoặc URL tùy ý từ client đến server để tải mà không có kiểm soát SSRF.

### 4.2. Dữ liệu base64

Nếu provider trả dữ liệu base64, ứng dụng cần giải mã, kiểm tra kích thước byte, định dạng ảnh và lưu vào nơi phù hợp. Base64 làm payload lớn hơn dữ liệu nhị phân; tránh ghi toàn bộ chuỗi base64 vào log hoặc database text nếu không cần.

### 4.3. Lưu trữ ảnh

Nên lưu ảnh trong object storage hoặc hệ thống file được quản lý, còn database lưu metadata và tham chiếu. Xác định owner, quyền đọc, thời hạn lưu, cách xóa và chính sách chia sẻ. Không giả định URL do provider trả là URL bền vững để dùng vĩnh viễn.

## 5. Image understanding và image generation có thể cùng tồn tại

Một ứng dụng có thể cần cả hai luồng. Ví dụ công cụ hỗ trợ thương mại điện tử có thể:

1. Nhận ảnh sản phẩm do nhân viên tải lên.
2. Dùng chat model có vision để mô tả màu sắc, hình dáng và đặc điểm quan sát được.
3. Nhân viên xem và chỉnh sửa mô tả.
4. Dùng image model để tạo ảnh minh họa chiến dịch dựa trên brief đã duyệt.
5. Lưu ảnh sinh ra và liên kết với sản phẩm/campaign.

```mermaid
flowchart TD
    A[Ảnh sản phẩm tải lên] --> B[Kiểm tra file và quyền]
    B --> C[ChatModel có vision]
    D[Câu hỏi phân tích] --> C
    C --> E[Mô tả / thuộc tính]
    E --> F[Nhân viên kiểm tra]
    F --> G[Brief tạo ảnh đã duyệt]
    G --> H[ImagePrompt]
    H --> I[ImageModel]
    I --> J[ImageResponse]
    J --> K[Kiểm tra và lưu ảnh]
```

Hai model có thể thuộc cùng một provider hoặc hai provider khác nhau. Không cần chúng dùng cùng model ID, endpoint hoặc credential. Cấu hình từng luồng theo capability và chính sách dữ liệu riêng.

## 6. Chọn đúng model và provider

Đừng chọn chỉ dựa trên tên provider. Hãy xác minh đúng model ID, endpoint và capability.

| Nhu cầu | Capability cần có | Bằng chứng kiểm tra |
|---|---|---|
| Mô tả ảnh | Image input/vision trên chat model | Gửi ảnh fixture và đánh giá mô tả theo rubric |
| Hỏi đáp ảnh | Kết hợp text + image input | Thử câu hỏi về chi tiết cụ thể và trường hợp không nhìn rõ |
| Trích xuất từ ảnh | Vision và khả năng trả output phù hợp | Ánh xạ DTO, kiểm tra giá trị và đối chiếu nguồn |
| Sinh ảnh từ text | Image generation | Gửi ImagePrompt và xác minh ImageResponse có output |
| Tạo nhiều biến thể | Model hỗ trợ số lượng generation phù hợp | Kiểm tra số ảnh thực tế và quota |
| Chỉnh sửa ảnh hoặc dùng ảnh tham chiếu | Image editing/image-to-image capability cụ thể | Kiểm tra API riêng, định dạng đầu vào và kết quả |

Khả năng hiểu ảnh không chứng minh provider hỗ trợ sinh ảnh. Ngược lại, model tạo ảnh không nhất thiết có thể phân tích ảnh đầu vào. Nếu một dịch vụ cung cấp cả hai, chúng vẫn có thể dùng endpoint hoặc model riêng.

## 7. Thiết kế prompt cho hiểu ảnh

Prompt hiểu ảnh nên nêu rõ câu hỏi và mức độ chi tiết cần quan sát. Tránh yêu cầu model đoán các thuộc tính không thể xác định từ ảnh.

Ví dụ tốt:

```text
Quan sát ảnh và liệt kê:
1. Các vật thể chính nhìn thấy rõ.
2. Màu sắc và vị trí tương đối của từng vật thể.
3. Văn bản có thể đọc được, nếu có.
4. Những chi tiết không thể xác định chắc chắn.

Không suy đoán danh tính, địa điểm hoặc thông tin ngoài những gì ảnh thể hiện.
Nếu ảnh mờ hoặc một chi tiết không đọc được, hãy nói rõ.
```

Với tác vụ chuyên biệt, yêu cầu schema cụ thể và giới hạn danh sách. Ví dụ kiểm tra chất lượng sản phẩm có thể yêu cầu danh sách vết xước nhìn thấy, vị trí và mức độ quan sát được. Không coi đánh giá của model là kết luận chuyên môn hoặc bằng chứng duy nhất cho quyết định quan trọng.

## 8. Thiết kế prompt cho sinh ảnh

Prompt sinh ảnh mô tả hình ảnh cần tạo. Các thành phần hữu ích gồm:

- Chủ thể chính và hành động.
- Bối cảnh, môi trường và thời điểm.
- Bố cục, góc nhìn và khoảng cách.
- Ánh sáng, bảng màu và chất liệu.
- Phong cách hình ảnh.
- Tỷ lệ khung hình hoặc kích thước nếu model hỗ trợ.
- Những thành phần cần tránh, nếu provider hỗ trợ negative prompt hoặc cơ chế tương đương.

Ví dụ:

```text
Tạo ảnh minh họa một chiếc xe đạp thành phố màu xanh đậm.
Đặt xe ở giữa khung hình, góc nhìn ba phần tư, nền studio màu sáng.
Ánh sáng mềm từ bên trái, bóng đổ tự nhiên, phong cách ảnh sản phẩm chân thực.
Không có người, chữ, watermark hoặc logo.
```

Prompt sinh ảnh nên cụ thể về những yếu tố có thể quan sát trong kết quả. Không đưa yêu cầu text nhỏ trong ảnh nếu model không thể bảo đảm độ chính xác của chữ. Với logo, nhãn hàng hoặc chữ pháp lý, thường cần hậu kỳ bằng công cụ đồ họa và quy trình duyệt riêng.

## 9. Giới hạn và kiểm tra chất lượng

### 9.1. Giới hạn khi hiểu ảnh

Model có thể đọc sai chữ nhỏ, nhầm vật thể, bỏ sót chi tiết, suy luận sai kích thước hoặc không nhận biết được ngữ cảnh ngoài khung hình. Chất lượng phụ thuộc độ phân giải, ánh sáng, góc chụp, chất lượng ảnh, số lượng ảnh và model.

Với OCR, hóa đơn, biểu mẫu hoặc số liệu quan trọng, hãy kiểm tra trường được trích xuất và yêu cầu xác nhận. Với tác vụ an toàn hoặc kiểm định chuyên môn, dùng quy trình có chuyên gia đánh giá.

### 9.2. Giới hạn khi sinh ảnh

Ảnh sinh có thể sai chi tiết, bố cục, số lượng vật thể, chữ, logo hoặc các quan hệ không gian. Kết quả khác nhau giữa các lần gọi và có thể thay đổi khi model/provider cập nhật. Kiểm tra ảnh thực tế thay vì coi prompt là bảo đảm.

### 9.3. Đánh giá theo tiêu chí

Với hiểu ảnh, có thể đánh giá tính đúng của vật thể, thuộc tính, văn bản và mức độ nêu rõ bất định. Với sinh ảnh, đánh giá mức độ khớp brief, bố cục, màu sắc, chất lượng, định dạng và các yếu tố bị cấm. Không dùng một tiêu chí “có output” để kết luận chất lượng đạt.

## 10. Xử lý lỗi và giới hạn tài nguyên

Các lỗi thường gặp của luồng hiểu ảnh:

- Model không hỗ trợ image input.
- MIME type, định dạng hoặc kích thước không hợp lệ.
- Ảnh URL không truy cập được hoặc hết hạn.
- Request vượt giới hạn ảnh/context.
- Response thiếu text hoặc structured output không hợp lệ.

Các lỗi thường gặp của luồng sinh ảnh:

- Model/endpoint không hỗ trợ image generation.
- Prompt bị từ chối theo chính sách provider.
- Kích thước, số ảnh hoặc options không hợp lệ.
- Hết quota, rate limit, timeout hoặc lỗi dịch vụ.
- Response không có URL/base64 như ứng dụng mong đợi.

Phân loại lỗi trước khi retry. Lỗi cấu hình hoặc capability không được hỗ trợ cần sửa model/request. Lỗi tạm thời có thể retry giới hạn với backoff nếu phù hợp. Sinh lại ảnh có thể tạo nội dung khác và phát sinh chi phí mới; không retry vô hạn.

Đặt giới hạn kích thước ảnh đầu vào, số ảnh, độ phân giải, số ảnh sinh ra, thời gian xử lý và chi phí theo người dùng/tác vụ. Kiểm tra quota trước khi cho phép các request tốn tài nguyên cao.

## 11. Bảo mật và quyền sử dụng dữ liệu ảnh

Ảnh có thể chứa khuôn mặt, giấy tờ, thông tin tài chính, vị trí hoặc nội dung nội bộ. Trước khi gửi ảnh đến provider:

- Xác thực người dùng và kiểm tra quyền truy cập file.
- Kiểm tra định dạng thực tế, MIME type và kích thước.
- Loại bỏ metadata không cần thiết nếu có thể, ví dụ EXIF chứa vị trí.
- Chỉ gửi phần ảnh cần thiết cho tác vụ.
- Xác định provider, vùng xử lý, retention và chính sách dữ liệu được phép.
- Không log ảnh, base64 hoặc URL riêng tư ngoài nhu cầu được phê duyệt.
- Kiểm tra quyền sử dụng ảnh và nội dung được yêu cầu sinh.
- Validate kết quả trước khi công khai hoặc sử dụng trong sản phẩm.

Với URL ảnh do người dùng cung cấp, không để backend tải tùy ý mọi địa chỉ. Dùng allowlist nguồn hoặc cơ chế tải an toàn để tránh SSRF, truy cập mạng nội bộ và URL độc hại. Với ảnh sinh, kiểm tra quyền sở hữu trí tuệ, nhãn hiệu, hình ảnh cá nhân và chính sách nội dung của dịch vụ trước khi sử dụng thương mại.

## 12. Kiểm thử hai luồng riêng biệt

Không nên dùng cùng một test để chứng minh cả hiểu ảnh lẫn sinh ảnh. Chúng có đầu vào, API và tiêu chí khác nhau.

**Test hiểu ảnh:**

1. Dùng một tập ảnh fixture có nội dung đã biết.
2. Gửi ảnh qua `UserMessage`/`Media` đến chat model có vision.
3. Kiểm tra text hoặc DTO trả về theo rubric.
4. Thử ảnh mờ, ảnh không hỗ trợ, file quá lớn và trường hợp thiếu quyền.
5. Kiểm tra provider không tự suy đoán trường không nhìn thấy.

**Test sinh ảnh:**

1. Gửi `ImagePrompt` ngắn với options hợp lệ đến `ImageModel`.
2. Xác minh `ImageResponse` có generation và output.
3. Kiểm tra URL/base64, định dạng, kích thước và số ảnh.
4. Thử options không hỗ trợ, prompt bị từ chối và quota/rate limit.
5. Đánh giá ảnh theo brief bằng người hoặc rubric hình ảnh.

Unit test nên mock `ChatModel` hoặc `ImageModel`, không cần API key/mạng. Integration test với provider thật nên chạy có chọn lọc, dùng fixture đã phê duyệt và quota giới hạn. Không so khớp ảnh sinh bằng byte-for-byte vì kết quả có thể không tất định; đánh giá thuộc tính hình ảnh và tiêu chí chấp nhận.

## 13. Bài thực hành: phân tích ảnh rồi tạo ảnh minh họa

Xây dựng một quy trình quản lý nội dung sản phẩm:

1. Nhận một ảnh sản phẩm từ người dùng và kiểm tra quyền, MIME type, kích thước.
2. Dùng chat model có vision để trích xuất mô tả và thuộc tính quan sát được.
3. Ánh xạ kết quả vào DTO, validate trường và hiển thị cho nhân viên xác nhận.
4. Dựa trên brief đã duyệt, tạo `ImagePrompt` mô tả một ảnh minh họa mới.
5. Gọi `ImageModel`, đọc `ImageResponse` và xử lý URL/base64 theo provider.
6. Kiểm tra ảnh sinh ra về kích thước, định dạng, nội dung và tiêu chí thương hiệu.
7. Lưu ảnh vào object storage và metadata vào database.
8. Viết unit test riêng cho prompt hiểu ảnh, DTO validation và xử lý response sinh ảnh.
9. Chạy integration test có kiểm soát cho từng model/capability.

Bài thực hành hoàn thành khi có thể giải thích rõ bước nào phân tích ảnh gốc, bước nào tạo ảnh mới, mỗi bước dùng model/API nào và kết quả được kiểm tra trước khi lưu hoặc công bố.

## 14. Checklist tự đánh giá

- [ ] Tôi phân biệt được image understanding với image generation.
- [ ] Tôi biết hiểu ảnh dùng chat model có vision và message chứa `Media`.
- [ ] Tôi biết sinh ảnh dùng `ImageModel`, `ImagePrompt` và `ImageResponse`.
- [ ] Tôi không nhầm `ChatResponse` với `ImageResponse`.
- [ ] Tôi kiểm tra capability theo đúng provider, model ID và endpoint.
- [ ] Tôi xử lý URL/base64 và lưu trữ ảnh theo cách phù hợp.
- [ ] Tôi thiết kế prompt riêng cho phân tích ảnh và sinh ảnh.
- [ ] Tôi đánh giá chất lượng bằng tiêu chí riêng cho từng luồng.
- [ ] Tôi kiểm tra MIME type, kích thước, quyền truy cập và dữ liệu nhạy cảm.
- [ ] Tôi có unit test và integration test riêng cho cả hai capability.

Khi hoàn thành checklist, người học có thể chọn đúng abstraction Spring AI cho tác vụ ảnh, phân biệt đầu vào đa phương thức với đầu ra sinh ảnh và xây dựng quy trình kiểm tra, lưu trữ, bảo mật phù hợp.
