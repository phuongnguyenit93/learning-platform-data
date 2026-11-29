# ImageModel và phạm vi tác vụ sinh ảnh

Spring AI cung cấp abstraction `ImageModel` để ứng dụng Spring Boot gửi yêu cầu sinh ảnh tới một model/provider và nhận kết quả qua `ImageResponse`. Cách tiếp cận này tương tự việc dùng `ChatModel` cho hội thoại: ứng dụng làm việc với API chung của Spring AI, còn adapter của provider đảm nhiệm chi tiết kết nối, xác thực và định dạng request.

Tuy nhiên, cần xác định đúng phạm vi của `ImageModel`. Sinh ảnh từ mô tả văn bản (text-to-image) khác với việc yêu cầu model hiểu một ảnh có sẵn (image understanding), chỉnh sửa ảnh, tạo biến thể, xóa nền hoặc nâng độ phân giải. Những tác vụ này có thể dùng API hoặc model khác nhau; không nên giả định mọi provider triển khai cùng một tập khả năng chỉ vì chúng có API tạo ảnh.

Bài học này giới thiệu vai trò của `ImageModel`, cấu trúc `ImagePrompt` và `ImageResponse`, cách chọn provider và options, cách xử lý kết quả ảnh, cùng các giới hạn về chi phí, bảo mật, vận hành và kiểm thử.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của `ImageModel` trong kiến trúc Spring AI.
- Phân biệt sinh ảnh với chat đa phương thức và các tác vụ chỉnh sửa ảnh.
- Mô tả luồng `ImagePrompt` → `ImageModel` → `ImageResponse`.
- Inject và gọi `ImageModel` trong ứng dụng Spring Boot.
- Hiểu vị trí của `ImageOptions` và các khác biệt theo provider.
- Xử lý URL ảnh hoặc dữ liệu ảnh dạng Base64 do provider trả về.
- Thiết kế giới hạn kích thước, số lượng, chi phí và thời gian xử lý.
- Kiểm thử luồng sinh ảnh mà không phụ thuộc vào một ảnh đầu ra cố định.

## 1. `ImageModel` là gì?

`ImageModel` là abstraction của Spring AI dành cho tác vụ sinh ảnh. Ứng dụng cung cấp một `ImagePrompt`, model xử lý yêu cầu và trả về `ImageResponse`. Response có thể chứa một hoặc nhiều kết quả sinh ảnh, tùy model, options và khả năng của provider.

Luồng khái quát:

```mermaid
flowchart TD
    A[Ứng dụng Spring Boot] --> B[ImagePrompt]
    B --> C[ImageOptions]
    B --> D[ImageModel]
    D --> E[Provider adapter]
    E --> F[Image generation API]
    F --> G[ImageResponse]
    G --> H[ImageGeneration]
    H --> I[Image output]
    I --> J[Kiểm tra và lưu ảnh]
```

Các thành phần chính:

- **`ImagePrompt`**: mô tả yêu cầu sinh ảnh và có thể mang các tùy chọn cho lần gọi.
- **`ImageOptions`**: biểu diễn các tham số sinh ảnh mà abstraction hoặc provider adapter hỗ trợ.
- **`ImageModel`**: giao diện gọi model sinh ảnh.
- **`ImageResponse`**: response tổng thể, thường chứa metadata và danh sách kết quả.
- **`ImageGeneration`**: một kết quả sinh ảnh trong response.
- **`Image`**: dữ liệu đầu ra của một kết quả, có thể là URL, dữ liệu Base64 hoặc dạng biểu diễn được adapter hỗ trợ.

Tên phương thức cụ thể và các trường có sẵn phụ thuộc phiên bản Spring AI và provider starter. Khi triển khai, hãy đối chiếu API của phiên bản dependency trong dự án và tài liệu của provider được chọn.

### `ImageModel` trong hệ thống Spring AI

Spring AI có nhiều abstraction cho các loại tác vụ khác nhau:

| Abstraction | Mục đích chính | Ví dụ |
|---|---|---|
| `ChatModel` | Sinh nội dung hội thoại hoặc văn bản | Hỏi đáp, tóm tắt, phân loại |
| `ImageModel` | Sinh ảnh | Tạo ảnh minh họa từ mô tả |
| Embedding model | Chuyển nội dung thành vector | Tìm kiếm ngữ nghĩa, RAG |
| Model/adapter đa phương thức | Nhận hoặc xử lý nhiều loại nội dung | Hỏi đáp dựa trên ảnh, âm thanh hoặc media |

Không nên dùng `ChatModel` và `ImageModel` thay thế cho nhau. Một model chat có thể hiểu ảnh đầu vào nhưng không có khả năng tạo ảnh; một image generation model có thể tạo ảnh nhưng không trả lời câu hỏi về ảnh đầu vào.

## 2. Phạm vi tác vụ sinh ảnh

### Text-to-image

Đây là tác vụ cốt lõi của `ImageModel`: ứng dụng gửi mô tả bằng văn bản để model tạo ảnh mới.

Ví dụ yêu cầu:

> Tạo ảnh minh họa một quán cà phê nhỏ trong con phố nhiều cây xanh vào buổi sáng, phong cách ảnh chụp tự nhiên, bố cục ngang, không có chữ hoặc logo.

Prompt nên mô tả đối tượng chính, bối cảnh, bố cục, ánh sáng, phong cách và những yếu tố cần tránh. Các thuộc tính như tỷ lệ khung hình, kích thước hoặc chất lượng có thể được đặt trong options nếu provider hỗ trợ.

### Image understanding

Image understanding là tác vụ đưa ảnh có sẵn vào model để nhận diện, mô tả, so sánh hoặc trả lời câu hỏi về ảnh. Đây thường là luồng chat đa phương thức, trong đó ảnh được gửi trong message tới model có khả năng vision.

Ví dụ: “Đọc nhãn sản phẩm trong ảnh và cho biết ngày hết hạn.” Tác vụ này cần model có khả năng nhận ảnh đầu vào; chỉ inject `ImageModel` không làm được việc đó.

### Image editing và image variation

Chỉnh sửa ảnh, tạo biến thể từ ảnh tham chiếu, inpainting, outpainting hoặc thay đổi một vùng ảnh thường cần endpoint, input media và options riêng. Một số provider có hỗ trợ các chức năng này, một số chỉ hỗ trợ sinh ảnh mới từ văn bản.

Không giả định interface sinh ảnh tổng quát bao phủ mọi API chỉnh sửa. Hãy kiểm tra provider adapter đang dùng có abstraction tương ứng hay cần tích hợp API riêng.

### Các tác vụ hình ảnh khác

Những tác vụ như upscale, xóa nền, nén, đổi định dạng, crop, OCR hoặc kiểm duyệt ảnh có thể do dịch vụ chuyên biệt hoặc thư viện xử lý ảnh đảm nhiệm. Chúng không tự động thuộc phạm vi của `ImageModel`.

### Bảng phân loại tác vụ

| Tác vụ | Đầu vào | Đầu ra | Thành phần thường phù hợp |
|---|---|---|---|
| Sinh ảnh mới | Mô tả văn bản | Ảnh được tạo | `ImageModel` |
| Hiểu ảnh | Ảnh + câu hỏi | Văn bản/structured response | `ChatModel` có hỗ trợ vision hoặc model đa phương thức |
| Chỉnh sửa ảnh | Ảnh gốc + chỉ dẫn/vùng sửa | Ảnh đã chỉnh sửa | API/model image editing của provider |
| Tạo biến thể | Ảnh tham chiếu + yêu cầu | Một hoặc nhiều ảnh biến thể | API/model variation nếu được hỗ trợ |
| OCR | Ảnh tài liệu | Văn bản/trường dữ liệu | OCR service hoặc model vision phù hợp |
| Upscale/xóa nền | Ảnh | Ảnh đã xử lý | Dịch vụ xử lý ảnh chuyên biệt |

## 3. Tạo yêu cầu bằng `ImagePrompt`

`ImagePrompt` đóng gói mô tả sinh ảnh và có thể chứa `ImageOptions`. Với trường hợp đơn giản, ứng dụng chỉ cần tạo prompt từ một chuỗi mô tả rồi gọi model.

```java
ImagePrompt prompt = new ImagePrompt(
    "A small modern coffee shop on a tree-lined street in the morning"
);

ImageResponse response = imageModel.call(prompt);
```

Đây là dạng gọi cơ bản của `ImageModel`. Trong ứng dụng thực tế, mô tả thường được xây dựng từ request đã được kiểm tra và policy của sản phẩm. Không nên chuyển nguyên văn mọi trường người dùng nhập vào prompt nếu chúng có thể chứa dữ liệu nhạy cảm hoặc nội dung không được phép.

### Thiết kế prompt sinh ảnh

Một prompt hữu ích thường nêu rõ:

1. **Chủ thể**: người, vật thể, sản phẩm hoặc cảnh quan cần xuất hiện.
2. **Bối cảnh**: địa điểm, thời gian, môi trường và hoạt động.
3. **Bố cục**: góc nhìn, vị trí chủ thể, khoảng trống và tỷ lệ khung hình mong muốn.
4. **Ánh sáng và màu sắc**: ánh sáng tự nhiên, tương phản, bảng màu.
5. **Phong cách**: ảnh chụp, minh họa, 3D, poster hoặc phong cách thiết kế phù hợp.
6. **Ràng buộc**: nội dung cần tránh, chi tiết cần giữ và yêu cầu không xuất hiện chữ/logo nếu cần.

Không phải provider nào cũng hỗ trợ negative prompt hoặc mọi thuộc tính phong cách theo cùng cách. Nếu API không có option riêng, yêu cầu đó có thể được mô tả bằng văn bản trong prompt; kết quả vẫn phụ thuộc khả năng model.

### Prompt không phải cấu hình kỹ thuật

Mô tả nội dung ảnh thuộc `ImagePrompt`. API key, endpoint, timeout và thông tin kết nối thuộc cấu hình provider. Kích thước, số lượng ảnh, quality hoặc style có thể là `ImageOptions` nếu adapter hỗ trợ. Tách các nhóm này giúp thay provider mà không phải trộn thông tin kết nối vào nội dung prompt.

## 4. `ImageOptions` và các tham số sinh ảnh

`ImageOptions` biểu diễn những tùy chọn áp dụng cho lần sinh ảnh. Các provider có thể hỗ trợ một tập tham số khác nhau. Những thuộc tính thường gặp trong các API sinh ảnh gồm:

- Model hoặc model identifier.
- Số lượng ảnh cần tạo (`n`).
- Chiều rộng và chiều cao.
- Chất lượng hoặc mức chi tiết.
- Style hoặc chế độ sinh.
- Định dạng response, ví dụ URL hoặc Base64 nếu provider hỗ trợ.

Không phải mọi thuộc tính trên đều là option chung được mọi adapter hỗ trợ. Một số option chỉ có trong lớp options riêng của provider. Hãy dùng đúng builder/type mà starter cung cấp và kiểm tra tài liệu phiên bản đang dùng.

### Chọn options theo use case

| Nhu cầu | Điều cần cân nhắc |
|---|---|
| Ảnh thumbnail | Kích thước nhỏ, thời gian và chi phí thấp |
| Ảnh sản phẩm | Kích thước đủ chi tiết, nền và bố cục nhất quán |
| Banner | Tỷ lệ khung hình phù hợp layout, vùng trống cho nội dung giao diện |
| Nhiều phương án | Số lượng ảnh, quota và chi phí của từng lần sinh |
| Ảnh cần lưu trữ | Chọn response format và quy trình tải/lưu phù hợp |

Nếu provider hỗ trợ các option tương ứng, có thể tạo một object options và truyền cùng `ImagePrompt`. Ví dụ minh họa dưới đây dùng kiểu builder provider-specific; tên lớp và phương thức phải được thay bằng API thực tế của starter đang sử dụng:

```java
ImageOptions options = providerImageOptionsBuilder()
    .model(configuredModel)
    .width(1024)
    .height(1024)
    .n(1)
    .build();

ImagePrompt prompt = new ImagePrompt(description, options);
ImageResponse response = imageModel.call(prompt);
```

`providerImageOptionsBuilder()` trong đoạn code là tên minh họa, không phải API chung của Spring AI. Mục đích là cho thấy options được tạo theo khả năng của provider và gắn vào prompt trước khi gọi model. Không sao chép nguyên tên builder này vào dự án.

### Không cho client tùy ý tăng tài nguyên

Backend nên đặt giới hạn cho số ảnh, chiều rộng, chiều cao, model và quality. Không để request công khai truyền tùy ý số lượng ảnh hoặc kích thước lớn vì có thể làm tăng chi phí, thời gian chờ và tải hệ thống. Hãy ánh xạ lựa chọn sản phẩm sang các cấu hình đã được phê duyệt.

## 5. Gọi `ImageModel` trong Spring Boot

Khi provider starter đã được thêm và cấu hình, Spring AI có thể auto-configure bean `ImageModel` nếu provider hỗ trợ image generation. Service nhận bean qua constructor injection:

```java
@Service
public class ImageGenerationService {
    private final ImageModel imageModel;

    public ImageGenerationService(ImageModel imageModel) {
        this.imageModel = imageModel;
    }

    public ImageResponse generate(String description) {
        if (description == null || description.isBlank()) {
            throw new IllegalArgumentException("description must not be blank");
        }

        ImagePrompt prompt = new ImagePrompt(description.trim());
        return imageModel.call(prompt);
    }
}
```

Đây là ví dụ tối giản để minh họa dependency injection và lời gọi. Trong ứng dụng thật, service nên kiểm tra độ dài prompt, policy nội dung, options được phép và giới hạn số request đồng thời. Controller nên chuyển request vào use case/service thay vì tự gọi provider.

### Nhiều image model hoặc provider

Nếu ứng dụng cấu hình nhiều `ImageModel`, dùng `@Qualifier` hoặc cấu hình bean rõ ràng để chọn model phù hợp. Không dựa vào thứ tự khởi tạo bean. Việc chọn provider/model nên do backend quyết định theo tác vụ hoặc môi trường, không nhận tên bean hay endpoint tùy ý từ người dùng.

### Cấu hình provider

API key, base URL, region, timeout và model mặc định thường được cấu hình trong namespace của provider starter hoặc qua biến môi trường/secret manager. Không ghi key vào source code, YAML được commit hoặc prompt. Tên property cụ thể phụ thuộc starter và phiên bản Spring AI; cần đối chiếu tài liệu tương ứng.

## 6. Đọc `ImageResponse` và kết quả sinh ảnh

`ImageResponse` đại diện cho kết quả tổng thể của lần gọi. Một response có thể chứa nhiều `ImageGeneration`. Mỗi generation có output ảnh cùng metadata mà provider adapter hỗ trợ.

Ví dụ lấy kết quả đầu tiên theo API phổ biến:

```java
ImageResponse response = imageModel.call(prompt);

if (response == null || response.getResult() == null
        || response.getResult().getOutput() == null) {
    throw new ImageGenerationException("Provider returned no image");
}

Image image = response.getResult().getOutput();
String imageUrl = image.getUrl();
String imageBase64 = image.getB64Json();
```

Các phương thức `getResult()`, `getOutput()`, `getUrl()` và `getB64Json()` thể hiện API thường gặp trong Spring AI image response. Response format và trường nào có giá trị phụ thuộc provider; URL và Base64 có thể không đồng thời có mặt. Cần kiểm tra null và xử lý theo format đã yêu cầu.

Nếu yêu cầu nhiều ảnh, hãy đọc danh sách results của response theo API phiên bản đang dùng thay vì chỉ lấy kết quả đầu tiên. Không giả định provider luôn trả đủ số ảnh yêu cầu; ứng dụng phải kiểm tra số lượng thực tế.

### URL ảnh

Một số provider trả URL để ứng dụng tải hoặc hiển thị ảnh. URL có thể có thời hạn, yêu cầu quyền truy cập hoặc phụ thuộc chính sách lưu trữ của provider. Không nên xem URL trả về là địa chỉ lưu trữ lâu dài nếu provider không cam kết điều đó.

Nếu cần lưu ảnh bền vững, backend có thể tải nội dung từ URL sau khi kiểm tra scheme, host và chính sách mạng, rồi lưu vào object storage do ứng dụng quản lý. Không tải URL tùy ý do người dùng cung cấp; cần phòng chống SSRF và giới hạn kích thước/tốc độ tải.

### Base64 image data

Một số provider trả dữ liệu ảnh dạng Base64. Backend có thể giải mã thành byte array rồi lưu vào object storage hoặc chuyển cho thành phần xử lý ảnh. Base64 làm dữ liệu lớn hơn dạng nhị phân và có thể tiêu thụ nhiều bộ nhớ nếu giữ nhiều ảnh trong RAM.

Hãy kiểm tra kích thước dữ liệu trước và sau decode, xác định MIME type bằng dữ liệu thực tế hoặc metadata đáng tin cậy, đồng thời giới hạn kích thước tối đa. Không tin phần mở rộng file hoặc content type do client tự khai báo.

### Lưu trữ và phân phối ảnh

Một luồng lưu trữ điển hình:

1. Nhận `ImageResponse` và kiểm tra có output hợp lệ.
2. Xác định output là URL hay dữ liệu Base64 theo response thực tế.
3. Lấy byte ảnh qua đường dẫn được phép và có giới hạn.
4. Kiểm tra MIME type, kích thước, định dạng và nội dung theo policy.
5. Ghi ảnh vào object storage hoặc kho media của ứng dụng.
6. Lưu metadata như model, prompt version, kích thước, thời điểm và trạng thái kiểm duyệt.
7. Trả URL nội bộ hoặc signed URL cho frontend theo quyền truy cập.

Không lưu API key hoặc prompt có dữ liệu nhạy cảm trong metadata ảnh. Nếu ảnh riêng tư, không phát URL công khai không thời hạn.

## 7. Thiết kế API ứng dụng cho chức năng sinh ảnh

Không nên để controller công khai toàn bộ option của provider. Có thể định nghĩa request nghiệp vụ:

```java
public record ImageGenerationRequest(
    String description,
    ImagePurpose purpose
) {}

public enum ImagePurpose {
    THUMBNAIL,
    PRODUCT_VISUAL,
    BANNER
}
```

Backend ánh xạ `ImagePurpose` sang options được cho phép. Ví dụ, `THUMBNAIL` có thể dùng kích thước nhỏ, `BANNER` dùng tỷ lệ ngang và `PRODUCT_VISUAL` dùng preset riêng. Các preset cần phù hợp model/provider đã chọn.

Response ứng dụng nên chứa dữ liệu mà frontend cần, chẳng hạn media ID, URL nội bộ, trạng thái xử lý và thông tin kích thước. Không nhất thiết trả toàn bộ `ImageResponse` hoặc URL gốc của provider ra API công khai.

Với tác vụ sinh ảnh lâu, có thể dùng mô hình job bất đồng bộ: tạo job ID, xử lý ở worker, lưu trạng thái `PENDING/COMPLETED/FAILED`, rồi để frontend truy vấn trạng thái. Cách này phù hợp khi thời gian provider không ổn định hoặc request đồng bộ dễ vượt timeout của HTTP gateway.

## 8. Giới hạn, chi phí và hiệu năng

Chi phí sinh ảnh thường phụ thuộc model, kích thước, chất lượng, số lượng ảnh và chính sách giá của provider. Nó không nhất thiết được tính giống token usage của chat model. Một prompt ngắn vẫn có thể tạo ảnh có chi phí đáng kể.

Các kiểm soát nên có:

- Giới hạn số ảnh mỗi request.
- Giới hạn kích thước và preset chất lượng.
- Áp dụng rate limit theo người dùng/tenant và quota theo ngày hoặc tháng.
- Đặt timeout hợp lý và giới hạn số generation đồng thời.
- Theo dõi latency, số ảnh trả về, lỗi và chi phí ước tính.
- Có cơ chế idempotency nếu client có thể gửi lại request khi timeout.
- Cân nhắc cache theo prompt đã chuẩn hóa, model, options và phiên bản policy nếu nghiệp vụ cho phép.

Ảnh sinh ra có tính không tất định. Cùng prompt và options có thể tạo ra ảnh khác nhau giữa các lần gọi, tùy model/provider. Cache cần dựa trên khóa request có chủ đích; không giả định kết quả sẽ tự tái tạo giống hệt.

## 9. Bảo mật và kiểm soát nội dung

Sinh ảnh có thể tạo nội dung không phù hợp với mục tiêu sản phẩm hoặc vi phạm chính sách nội dung. Ứng dụng cần kiểm tra prompt đầu vào và kết quả theo yêu cầu của sản phẩm, provider và quy định áp dụng.

Các nguyên tắc cơ bản:

- Xác thực người dùng và kiểm tra quyền sử dụng tính năng trước khi gọi model.
- Không đưa API key, thông tin bí mật hoặc dữ liệu cá nhân không cần thiết vào prompt.
- Giới hạn độ dài prompt và các tham số tài nguyên.
- Áp dụng moderation hoặc bộ lọc nội dung phù hợp trước/sau khi sinh ảnh.
- Kiểm tra output trước khi lưu hoặc phân phối.
- Không tin URL do model trả về mà chưa kiểm tra host, scheme và kích thước khi tải.
- Lưu ảnh riêng tư với quyền truy cập phù hợp; dùng signed URL có thời hạn khi cần.
- Không ghi prompt đầy đủ hoặc dữ liệu nhạy cảm vào log mặc định.

Nếu sản phẩm cho phép người dùng tạo ảnh từ ảnh tham chiếu, cần xác minh quyền sử dụng ảnh và dữ liệu người xuất hiện trong ảnh theo chính sách của sản phẩm. Việc provider chấp nhận request không thay thế trách nhiệm kiểm soát dữ liệu của ứng dụng.

## 10. Xử lý lỗi từ ImageModel/provider

Các lỗi có thể xảy ra ở nhiều giai đoạn:

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Authentication failure | API key thiếu/sai hoặc không có quyền | Kiểm tra secret, project và quyền model |
| Model not found | Model ID hoặc deployment name sai | Xác minh model được provider cấp quyền |
| Invalid option | Kích thước, quality hoặc tham số không được hỗ trợ | Dùng preset hợp lệ theo adapter/model |
| Rate limit/quota | Vượt giới hạn request hoặc ngân sách | Backoff có giới hạn, quota và rate control |
| Timeout | Provider xử lý lâu hoặc mạng không ổn định | Kiểm tra timeout, trạng thái job và retry policy |
| Empty response | Provider không trả ảnh hoặc adapter không ánh xạ output | Kiểm tra response và request ID |
| Download failure | URL hết hạn, không truy cập được hoặc bị chặn | Kiểm tra quyền, host allowlist và thời hạn URL |
| Invalid image data | Base64 lỗi, MIME type hoặc dữ liệu không hợp lệ | Từ chối output và ghi nhận lỗi đã lọc |

Chỉ retry lỗi có khả năng hồi phục và phải giới hạn số lần. Retry một request sinh ảnh có thể tạo thêm ảnh mới và phát sinh chi phí. Nếu client không nhận được response do timeout, cần idempotency hoặc trạng thái job để tránh tạo trùng ngoài ý muốn.

Không bắt mọi exception rồi trả URL rỗng hoặc ảnh mặc định mà không thể hiện trạng thái lỗi. Hãy chuẩn hóa lỗi ở tầng service và trả trạng thái phù hợp cho caller.

## 11. Kiểm thử ImageModel

### Unit test với mock `ImageModel`

Mock `ImageModel` để kiểm tra service:

- Từ chối prompt rỗng hoặc quá dài.
- Chọn đúng preset options theo mục đích.
- Gọi model đúng số lần.
- Xử lý response không có kết quả.
- Xử lý URL/Base64 thiếu hoặc dữ liệu không hợp lệ.
- Không retry vô hạn khi lỗi cấu hình hoặc lỗi nội dung.

### Kiểm thử response mapping

Tạo response mẫu với URL, Base64, danh sách nhiều ảnh và metadata thiếu. Xác nhận adapter/service xử lý từng dạng đúng, không giả định mọi provider trả cùng trường.

### Integration test với provider

Dùng credential test và prompt tổng hợp, giới hạn số ảnh và kích thước để kiểm soát chi phí. Xác nhận model được gọi, output có thể đọc/giải mã và MIME type hợp lệ. Không so sánh pixel với một ảnh cố định vì image generation không tất định.

### Đánh giá chất lượng ảnh

Đánh giá chất lượng cần rubric phù hợp use case, ví dụ:

- Có đúng chủ thể và bối cảnh không?
- Bố cục, tỷ lệ và vùng trống có đáp ứng giao diện không?
- Có xuất hiện chữ/logo ngoài ý muốn không?
- Ảnh có lỗi hình học hoặc chi tiết bất thường không?
- Nội dung có đáp ứng yêu cầu thương hiệu và policy không?

Có thể dùng đánh giá thủ công hoặc pipeline evaluation chuyên biệt. Không nên coi một lần sinh thành công về mặt HTTP là bằng chứng ảnh đạt chất lượng sản phẩm.

## 12. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Dùng `ImageModel` để hỏi về ảnh đầu vào | Chọn sai abstraction | Dùng chat model có hỗ trợ vision hoặc model phù hợp |
| Giả định `ImageModel` hỗ trợ chỉnh sửa/variation | API hoặc capability không tồn tại ở adapter | Kiểm tra capability và API riêng của provider |
| Hard-code provider API key trong code | Lộ bí mật | Dùng secret manager/biến môi trường |
| Cho client tự chọn kích thước và số ảnh | Chi phí và tải tăng ngoài kiểm soát | Ánh xạ sang preset và quota backend |
| Lưu URL provider như URL vĩnh viễn | Ảnh có thể hết hạn hoặc mất quyền truy cập | Tải/lưu vào kho media của ứng dụng |
| Tin URL output và tải không kiểm tra | Nguy cơ SSRF hoặc tải file không an toàn | Allowlist host, scheme, size và timeout |
| Giữ nhiều ảnh Base64 trong RAM | Tăng memory pressure | Giới hạn kích thước và lưu object storage |
| Retry mọi lỗi sinh ảnh | Tạo ảnh trùng và tăng phí | Retry có điều kiện, idempotency và job status |
| Test bằng so sánh ảnh pixel cố định | Test dễ thất bại do output không tất định | Kiểm tra format/metadata và đánh giá theo rubric |

## 13. Quy trình triển khai chức năng sinh ảnh

Khi xây dựng tính năng sinh ảnh bằng Spring AI, có thể thực hiện theo thứ tự:

1. Xác định use case là text-to-image hay một tác vụ ảnh khác.
2. Chọn provider/model có hỗ trợ đúng capability cần dùng.
3. Cấu hình API key, endpoint và model qua cơ chế cấu hình an toàn.
4. Thiết kế hợp đồng request của ứng dụng và preset options được phép.
5. Kiểm tra prompt, quyền người dùng và policy nội dung.
6. Tạo `ImagePrompt` và gọi `ImageModel` qua service được inject.
7. Kiểm tra `ImageResponse`, số lượng kết quả và dạng output thực tế.
8. Tải hoặc giải mã ảnh với giới hạn kích thước, rồi lưu vào kho media phù hợp.
9. Trả media ID/URL có kiểm soát cho frontend.
10. Theo dõi latency, lỗi, số ảnh và chi phí; thiết lập quota và retry policy.
11. Kiểm thử unit, integration và chất lượng ảnh trên các trường hợp đại diện.

## Kết luận

`ImageModel` là abstraction Spring AI dành cho tác vụ sinh ảnh. Ứng dụng tạo `ImagePrompt`, gắn `ImageOptions` phù hợp nếu cần, gọi model và nhận `ImageResponse` chứa các kết quả sinh ảnh. Abstraction này giúp giảm phụ thuộc vào API riêng của provider, nhưng khả năng thực tế vẫn phụ thuộc model, adapter và phiên bản đang dùng.

Hãy phân biệt text-to-image với image understanding và image editing; chọn provider theo capability thật sự cần; giới hạn options, số lượng, chi phí và concurrency; xử lý URL/Base64 an toàn; rồi kiểm tra output trước khi lưu hoặc phân phối. Sinh ảnh thành công ở tầng API mới chỉ là bước đầu — ứng dụng vẫn phải bảo đảm ảnh đáp ứng chất lượng, quyền sử dụng và chính sách nội dung của sản phẩm.
