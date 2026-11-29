# Xử lý lỗi, nội dung bị từ chối và giới hạn tính di động

Sinh ảnh bằng AI có thể thất bại ở nhiều tầng: ứng dụng gửi prompt sai, tham số không được model hỗ trợ, provider từ chối nội dung, quota bị vượt, mạng bị gián đoạn hoặc response không chứa ảnh như mong đợi. Khi tích hợp bằng Spring AI, ứng dụng cần phân biệt những tình huống này để chọn cách phản hồi, retry và chuyển provider phù hợp.

Spring AI cung cấp abstraction `ImageModel`, `ImagePrompt`, `ImageResponse` và `ImageOptions` để chuẩn hóa lời gọi giữa các provider. Tuy nhiên, chính sách an toàn, mã lỗi, tham số nâng cao, định dạng ảnh và giới hạn model vẫn phụ thuộc integration cụ thể. Bài này tập trung vào xử lý lỗi, nội dung bị từ chối và thiết kế ứng dụng có thể thay provider mà không làm sai lệch hành vi.

Các ví dụ tham chiếu Spring AI 2.1.0. Tên model, giới hạn API và property có thể thay đổi theo release train và dịch vụ đang dùng.

## 1. Luồng sinh ảnh và các điểm có thể lỗi

`ImageModel` là interface chuyên biệt cho tác vụ sinh ảnh, nhận `ImagePrompt` và trả `ImageResponse`. Prompt có thể chứa một hoặc nhiều `ImageMessage`; options có thể là các tùy chọn chung của `ImageOptions` hoặc lớp chuyên biệt của provider.

```mermaid
flowchart TD
    A[Ứng dụng nhận yêu cầu] --> B[Kiểm tra input và quyền]
    B --> C[ImagePrompt + ImageOptions]
    C --> D[ImageModel.call]
    D --> E[Provider API]
    E --> F{Provider xử lý}
    F -->|Tạo ảnh| G[ImageResponse]
    F -->|Từ chối nội dung| H[Policy refusal / safety block]
    F -->|Lỗi kỹ thuật| I[Provider exception]
    G --> J{Có generation và image?}
    J -->|Có| K[Kiểm tra, lưu và trả asset]
    J -->|Không| L[Empty / incomplete result]
    H --> M[Thông báo an toàn]
    I --> N[Phân loại retryable / permanent]
    L --> O[Failure có kiểm soát]
```

Cần kiểm tra cả exception lẫn response. Một request có thể không ném exception nhưng vẫn không có generation hoặc image output; ngược lại, provider có thể trả lỗi HTTP ngay khi từ chối prompt.

## 2. Hiểu cấu trúc ImageResponse trước khi xử lý

`ImageResponse` triển khai `ModelResponse<ImageGeneration>` và cung cấp:

- `getResult()`: generation đầu tiên, có thể không có kết quả.
- `getResults()`: danh sách các generation được trả về.
- `getMetadata()`: metadata chung của response.

Mỗi `ImageGeneration` chứa output kiểu `Image` và `ImageGenerationMetadata`. Đối tượng `Image` có thể cung cấp URL hoặc dữ liệu base64 thông qua `getUrl()` và `getB64Json()`.

```java
import org.springframework.ai.image.Image;
import org.springframework.ai.image.ImageGeneration;
import org.springframework.ai.image.ImageResponse;

ImageResponse response = imageModel.call(new ImagePrompt(
    "A watercolor illustration of a quiet Vietnamese riverside market at dawn"
));

ImageGeneration generation = response.getResult();
if (generation == null || generation.getOutput() == null) {
    throw new IllegalStateException("Provider không trả về ảnh");
}

Image image = generation.getOutput();
String imageUrl = image.getUrl();
String base64 = image.getB64Json();
```

Không giả định mọi provider trả cùng kiểu dữ liệu. Một integration có thể trả URL, một integration có thể trả base64 hoặc dữ liệu ảnh theo cách riêng. Hãy kiểm tra giá trị thực tế trước khi sử dụng.

### 2.1. Kiểm tra nhiều kết quả

Nếu request yêu cầu nhiều ảnh, đừng chỉ đọc `getResult()` rồi bỏ các generation còn lại:

```java
for (ImageGeneration item : response.getResults()) {
    Image output = item.getOutput();
    if (output == null) {
        continue;
    }

    if (output.getUrl() != null) {
        // Lưu hoặc chuyển tiếp URL theo chính sách của ứng dụng.
    }
    else if (output.getB64Json() != null) {
        // Decode base64, xác thực bytes rồi lưu asset.
    }
}
```

Nếu danh sách rỗng hoặc không có ảnh dùng được, hãy biểu diễn đây là kết quả không hoàn chỉnh. Không trả HTTP 200 với danh sách rỗng như thể model đã tạo thành công nếu nghiệp vụ yêu cầu phải có ảnh.

## 3. Phân loại lỗi theo nguyên nhân

Không phải mọi lỗi đều cần retry. Trước khi quyết định, hãy phân loại theo nguyên nhân và khả năng khắc phục:

| Nhóm | Ví dụ | Hướng xử lý |
|---|---|---|
| Input không hợp lệ | Prompt rỗng, `n` ngoài giới hạn, kích thước không hỗ trợ | Trả lỗi validation; sửa tham số |
| Xác thực/quyền | API key sai, thiếu quyền model/project | Kiểm tra secret và quyền; không retry lặp |
| Model/capability | Model không hỗ trợ style, size hoặc response format | Chọn model hoặc options tương thích |
| Policy refusal | Prompt bị safety/content filter chặn | Thông báo từ chối và hướng dẫn điều chỉnh hợp lệ |
| Quota/rate limit | Hết quota hoặc gửi quá nhanh | Phân biệt rate limit tạm thời với quota cạn; backoff hoặc chờ chu kỳ mới |
| Lỗi tạm thời | Timeout, mất kết nối, HTTP 5xx | Retry có giới hạn nếu request còn phù hợp |
| Response không đầy đủ | Không có generation, image URL/base64 rỗng | Ghi nhận lỗi output; không coi là thành công |
| Lỗi lưu ảnh | URL hết hạn, decode base64 lỗi, object storage không sẵn sàng | Giữ trạng thái job và xử lý lưu trữ riêng |

Spring AI có hai nhóm exception chung đáng chú ý:

- `TransientAiException`: lỗi truy cập model được xem là tạm thời; retry có thể thành công mà không cần sửa request.
- `NonTransientAiException`: lỗi được xem là không tạm thời; gửi lại cùng request thường vẫn thất bại cho tới khi nguyên nhân được sửa.

Hai lớp này giúp phân biệt retryable và non-retryable ở mức tổng quát. Tuy nhiên, mã lỗi chi tiết và nội dung policy refusal có thể nằm trong exception cause hoặc metadata riêng của provider. Không nên kết luận mọi `NonTransientAiException` đều là từ chối nội dung.

## 4. Phân biệt từ chối nội dung với lỗi kỹ thuật

Policy refusal xảy ra khi provider hoặc model xác định prompt không thể được xử lý theo chính sách an toàn. Đây là kết quả về chính sách nội dung, không phải sự cố mạng.

Một số dấu hiệu thường gặp:

- Provider trả lỗi có mã hoặc nội dung liên quan đến content policy, safety hoặc prohibited content.
- Safety filter của model chặn prompt hoặc kết quả sinh.
- Provider trả response không có ảnh và kèm thông tin safety/refusal trong metadata hoặc phần lỗi.
- Một số integration biểu diễn trường hợp này bằng exception thay vì một `ImageResponse` có trạng thái refusal chuẩn hóa.

Spring AI `ImageResponse` không định nghĩa một trường refusal chung cho mọi provider. Vì vậy, ứng dụng cần phân loại theo exception, response metadata và hợp đồng của provider đang sử dụng. Không dựa vào việc danh sách ảnh rỗng để tự kết luận đó là refusal; có thể là lỗi khác hoặc response không đầy đủ.

### 4.1. Ví dụ khác biệt giữa provider

| Provider | Cơ chế cần quan tâm |
|---|---|
| OpenAI Image | API có thể từ chối request theo content policy và trả lỗi phía client; cần đọc mã lỗi/cause của OpenAI SDK |
| Google GenAI Image | Có các mức safety filter như `BLOCK_LOW_AND_ABOVE`, `BLOCK_MEDIUM_AND_ABOVE`, `BLOCK_ONLY_HIGH`; chính sách tạo người cũng có các mức riêng |
| Stability AI | Có các quy tắc và kiểm soát nội dung của dịch vụ; cần đọc lỗi/response theo API và phiên bản model đang dùng |

Các provider có thể đưa ra quyết định khác nhau với cùng prompt. Một prompt được chấp nhận ở model này không đảm bảo model khác cũng chấp nhận. Chính sách còn có thể thay đổi theo model version, vùng triển khai và cấu hình safety.

### 4.2. Xử lý refusal ở tầng ứng dụng

Nên ánh xạ refusal thành một trạng thái nghiệp vụ riêng, ví dụ `CONTENT_REJECTED`, thay vì hiển thị nguyên văn lỗi SDK:

```java
public enum ImageJobStatus {
    COMPLETED,
    CONTENT_REJECTED,
    INVALID_REQUEST,
    RETRYABLE_FAILURE,
    FAILED
}
```

API có thể trả thông báo trung tính như: “Yêu cầu tạo ảnh chưa thể được xử lý. Hãy điều chỉnh mô tả để phù hợp với chính sách nội dung.” Không gửi stack trace, thông tin nội bộ của provider hoặc nội dung nhạy cảm trong lỗi ra client.

Nếu muốn gợi ý prompt khác, hãy giúp người dùng làm rõ mục đích hợp lệ, thay đổi bối cảnh hoặc loại bỏ chi tiết không phù hợp. Không tự động biến đổi prompt liên tục nhằm né tránh safety filter, cũng không tự chuyển request bị từ chối sang provider khác để vượt qua chính sách.

## 5. Không retry mù quáng

Retry phù hợp với lỗi có khả năng tạm thời, ví dụ timeout, kết nối bị ngắt hoặc dịch vụ trả HTTP 5xx. Retry thường không giải quyết được:

- Prompt bị policy từ chối.
- API key sai hoặc thiếu quyền.
- Model không tồn tại hoặc không được bật.
- Tham số sai định dạng hoặc vượt giới hạn.
- Quota đã cạn và cần chờ chu kỳ mới hoặc thay đổi gói.

Sinh ảnh cũng có chi phí và tạo ra kết quả mới ở mỗi lần gọi. Nếu client timeout sau khi provider đã xử lý request, retry có thể tạo ảnh thứ hai và phát sinh thêm chi phí. Vì vậy, hãy giới hạn retry và lưu trạng thái job để tránh gửi lặp ngoài ý muốn.

### 5.1. Cấu hình retry

Spring AI có nhóm property retry chung. Ví dụ cấu hình giới hạn số lần thử và không retry lỗi client 4xx:

```yaml
spring:
  ai:
    retry:
      max-attempts: 3
      on-client-errors: false
      backoff:
        initial-interval: 1s
        multiplier: 2
        max-interval: 10s
```

Các giá trị trên là ví dụ để minh họa một chính sách retry thận trọng; hãy đối chiếu property của phiên bản Spring AI đang dùng. Provider client còn có thể có retry riêng. Ví dụ OpenAI có `spring.ai.openai.max-retries`; nếu cả tầng SDK và tầng Spring AI cùng retry, số lần request thực tế có thể tăng lên. Hãy tính tổng số lần thử ở tất cả các lớp.

Nếu provider trả `Retry-After`, hãy tôn trọng thời gian chờ đó. Đặt deadline tổng thể cho một job để request không bị retry quá lâu.

### 5.2. Phân loại lỗi trong service

Có thể bắt các exception chung để chuyển thành trạng thái nội bộ:

```java
import org.springframework.ai.retry.NonTransientAiException;
import org.springframework.ai.retry.TransientAiException;

public ImageResponse generate(ImagePrompt prompt) {
    try {
        return imageModel.call(prompt);
    }
    catch (TransientAiException ex) {
        throw new ImageGenerationUnavailableException(
            "Dịch vụ tạo ảnh đang tạm thời không khả dụng", ex);
    }
    catch (NonTransientAiException ex) {
        // Phân tích cause/provider error code để phân biệt
        // input, authentication, quota và policy refusal.
        throw new ImageGenerationRequestException(
            "Provider không chấp nhận yêu cầu tạo ảnh", ex);
    }
}
```

`ImageGenerationUnavailableException` và `ImageGenerationRequestException` là exception do ứng dụng định nghĩa. Trong hệ thống thực tế, nên có một adapter riêng để đọc mã lỗi của provider và ánh xạ sang các trạng thái domain như `CONTENT_REJECTED`, `INVALID_REQUEST` hoặc `AUTHENTICATION_FAILED`.

Không đưa mọi lỗi `NonTransientAiException` vào trạng thái refusal. Ví dụ, lỗi 401 là lỗi xác thực; lỗi 400 có thể là tham số sai hoặc policy refusal. Cần dựa vào mã lỗi và nội dung có cấu trúc của provider.

## 6. Kiểm tra ImageResponse và dữ liệu ảnh

Ngay cả khi không có exception, ứng dụng vẫn phải xác minh response:

1. Response có tồn tại không?
2. `getResults()` có generation không?
3. Mỗi generation có `Image` output không?
4. Output có URL hoặc base64 không?
5. Nếu dùng URL, ứng dụng có thể truy cập trong thời hạn hợp lệ không?
6. Nếu dùng base64, dữ liệu có decode được và có kích thước/định dạng hợp lệ không?

Ví dụ kiểm tra một generation:

```java
ImageGeneration generation = response.getResult();
if (generation == null) {
    throw new ImageGenerationException("Không có ảnh được sinh");
}

Image image = generation.getOutput();
if (image == null) {
    throw new ImageGenerationException("Generation không chứa image output");
}

boolean hasUrl = image.getUrl() != null && !image.getUrl().isBlank();
boolean hasBase64 = image.getB64Json() != null && !image.getB64Json().isBlank();
if (!hasUrl && !hasBase64) {
    throw new ImageGenerationException("Image output không có URL hoặc base64");
}
```

`ImageGenerationException` là exception nghiệp vụ minh họa. Có thể bổ sung kiểm tra MIME type, kích thước và chữ ký file sau khi tải hoặc decode dữ liệu.

### 6.1. URL và base64 có vòng đời khác nhau

| Dạng output | Ưu điểm | Điểm cần xử lý |
|---|---|---|
| URL | Trả metadata nhỏ, thuận tiện cho tải ảnh | URL có thể hết hạn; cần tải và lưu asset kịp thời |
| Base64 | Dữ liệu ảnh nằm ngay trong response | Payload lớn; cần decode, kiểm tra và lưu dạng binary |

Nếu provider trả URL tạm thời, đừng lưu URL đó như địa chỉ asset lâu dài. Hãy tải ảnh ngay bằng HTTP client có giới hạn kích thước, xác minh response rồi lưu vào object storage của ứng dụng. Nếu provider trả base64, decode và kiểm tra dữ liệu trước khi lưu; tránh đưa chuỗi base64 lớn vào database hoặc log nếu không có lý do.

## 7. Giới hạn tính di động của ImageOptions

Spring AI định nghĩa `ImageOptions` để cung cấp một nhóm thuộc tính chung, chẳng hạn model, số lượng ảnh, chiều rộng, chiều cao và response format. Nhờ vậy, mã ứng dụng có thể phụ thuộc vào `ImageModel` và `ImagePrompt` thay vì một SDK cụ thể.

Tuy nhiên, hợp đồng chung không thể làm cho mọi provider có cùng khả năng. Tên model, kích thước hợp lệ, định dạng output, seed, style, safety filter và số ảnh tối đa vẫn khác nhau.

| Tùy chọn | Khả năng dùng chung | Khác biệt thường gặp |
|---|---|---|
| `model` | Có trường chung | Tên model và phiên bản không thể chuyển nguyên giữa provider |
| `n` | Có trường chung | Giới hạn số ảnh khác nhau theo model |
| `width`, `height` | Có trường chung | Provider có thể yêu cầu kích thước cố định, bội số hoặc aspect ratio |
| `responseFormat` | Có trường chung | Giá trị có thể là URL/base64, JSON hoặc dữ liệu ảnh nhị phân |
| `style`, `quality` | Một số integration hỗ trợ | Tên, enum và ý nghĩa khác nhau; có thể chỉ có trong options riêng |
| `seed` | Không phải provider nào cũng hỗ trợ | Có thể bị giới hạn bởi watermark hoặc model version |
| `safetyFilter` | Provider-specific | Mức lọc và chính sách khác nhau |

Vì thế, `ImageOptions` là lớp trừu tượng cho phần giao nhau, không phải cam kết mọi provider hỗ trợ mọi option.

## 8. So sánh giới hạn của các provider

Tài liệu Spring AI 2.1.0 thể hiện rõ các khác biệt sau:

| Khía cạnh | OpenAI Image | Stability AI | Google GenAI Image |
|---|---|---|---|
| Số ảnh | 1–10 theo model; DALL·E 3 chỉ hỗ trợ `n=1` | 1–10 | 1–4 |
| Kích thước | Một số model yêu cầu kích thước rời rạc | Width/height theo engine, thường là bội số 64 | Chọn aspect ratio; một số model có image size 1K/2K |
| Style/quality | Có options như quality/style nhưng chỉ một số model hỗ trợ | Có style preset và sampler | Có options riêng theo model |
| Seed | Tùy model/API | Có seed; `0` hoặc bỏ qua dùng ngẫu nhiên theo tài liệu | Có seed; không khả dụng khi bật watermark |
| Safety | Chính sách và từ chối theo API OpenAI | Chính sách dịch vụ Stability AI | Có safety filter level và person-generation policy |
| Output format | `URL` hoặc `b64_json` theo API/model | JSON hoặc `image/png` theo cấu hình | Có output MIME type |

Không nên sao chép một cấu hình options từ provider này sang provider khác rồi kỳ vọng kết quả tương đương. Khi chuyển provider, hãy xem lại từng trường, model được chọn và giới hạn thực tế.

### 8.1. Ví dụ options riêng của OpenAI

```java
import org.springframework.ai.openai.OpenAiImageOptions;

OpenAiImageOptions options = OpenAiImageOptions.builder()
    .model("dall-e-3")
    .quality("hd")
    .style("natural")
    .n(1)
    .width(1024)
    .height(1024)
    .build();

ImageResponse response = imageModel.call(
    new ImagePrompt("A clean editorial illustration of a botanical greenhouse", options)
);
```

Các tham số `quality`, `style`, `n` và kích thước phụ thuộc model. Ví dụ trên minh họa API options của OpenAI; không truyền `OpenAiImageOptions` sang `StabilityAiImageModel` hoặc `GoogleGenAiImageModel`.

### 8.2. Ví dụ options riêng của Stability AI

```java
import org.springframework.ai.stabilityai.api.StabilityAiImageOptions;

StabilityAiImageOptions options = StabilityAiImageOptions.builder()
    .stylePreset("cinematic")
    .n(1)
    .width(1024)
    .height(1024)
    .steps(30)
    .build();
```

Stability AI có options riêng như `stylePreset`, sampler, `cfgScale`, `steps` và seed. Kích thước cần đáp ứng quy tắc engine; tài liệu hiện hành nêu width và height theo bước chia hết cho 64.

### 8.3. Ví dụ safety options của Google GenAI Image

Google GenAI Image có options như `safetyFilterLevel`, `personGeneration`, aspect ratio, output MIME type và image size. Các mức safety filter gồm `BLOCK_LOW_AND_ABOVE`, `BLOCK_MEDIUM_AND_ABOVE`, `BLOCK_ONLY_HIGH` và `BLOCK_NONE` theo API.

Không tự động chọn mức lọc yếu hơn chỉ vì một request bị chặn. Cấu hình safety cần tuân theo chính sách ứng dụng và điều khoản provider; quyết định từ chối phải được tôn trọng.

## 9. Thiết kế adapter để giữ tính di động

Nếu nghiệp vụ cần đổi provider, hãy để controller và service nghiệp vụ phụ thuộc vào một interface của ứng dụng. Một adapter riêng sẽ chuyển yêu cầu chung thành `ImagePrompt` và options cụ thể của provider.

Ví dụ hợp đồng ở tầng ứng dụng:

```java
public record ImageRequest(
    String prompt,
    int width,
    int height,
    int count
) { }

public record GeneratedAsset(
    String storageKey,
    String mediaType,
    int width,
    int height
) { }

public interface ImageGenerationService {
    List<GeneratedAsset> generate(ImageRequest request);
}
```

Implementation dùng `ImageModel` cụ thể sẽ:

1. Kiểm tra request theo capability của provider.
2. Tạo `ImagePrompt` và options tương ứng.
3. Gọi model.
4. Phân loại exception và response thiếu ảnh.
5. Chuẩn hóa URL/base64 thành asset do ứng dụng quản lý.
6. Trả DTO không phụ thuộc `ImageResponse` hoặc lớp options của SDK.

Không nên để `OpenAiImageOptions`, `StabilityAiImageOptions` hoặc `GoogleGenAiImageOptions` lọt vào controller hay domain model. Giữ chúng trong adapter giúp phần còn lại của ứng dụng không phụ thuộc nhà cung cấp.

### 9.1. Capability thay vì giả định

Nếu một tính năng không có ở tất cả provider, hãy biểu diễn capability rõ ràng. Ví dụ, một adapter có thể hỗ trợ seed, reference image hoặc một số aspect ratio nhất định; adapter khác có thể không hỗ trợ.

Có thể kiểm tra capability trước khi gửi request và trả lỗi `UNSUPPORTED_OPTION` nếu người dùng yêu cầu tính năng không khả dụng. Không nên âm thầm bỏ qua option quan trọng vì điều đó làm thay đổi ý nghĩa yêu cầu mà người dùng đã gửi.

Nếu ứng dụng có fallback provider, hãy xác định những options nào được chuyển đổi an toàn. Ví dụ, `width` và `height` có thể cần chuyển thành aspect ratio; `style=natural` không nhất thiết tương đương một style preset cùng tên ở provider khác.

## 10. Xử lý nội dung bị từ chối mà vẫn giữ trải nghiệm tốt

Một luồng nghiệp vụ có thể lưu trạng thái job thay vì chỉ trả exception. Ví dụ:

| Trạng thái job | Ý nghĩa | Hành động phía client |
|---|---|---|
| `COMPLETED` | Đã tạo và lưu ảnh | Hiển thị asset |
| `CONTENT_REJECTED` | Provider từ chối nội dung | Hiển thị thông báo và cho phép người dùng chỉnh prompt |
| `INVALID_REQUEST` | Prompt/options không hợp lệ | Yêu cầu sửa dữ liệu |
| `RETRYABLE_FAILURE` | Sự cố tạm thời | Cho phép thử lại sau thời gian chờ |
| `FAILED` | Lỗi không thể tự khắc phục | Cung cấp mã tham chiếu hỗ trợ |

Khi trả thông báo refusal, nên:

- Dùng câu chữ trung tính, không phán xét người dùng.
- Không tiết lộ bộ lọc nội bộ, prompt hệ thống hoặc chi tiết triển khai provider.
- Nêu ngắn gọn rằng yêu cầu cần được điều chỉnh theo chính sách nội dung.
- Giữ mã lỗi nội bộ và provider request ID trong log có kiểm soát.
- Không tự động thay prompt hoặc gửi lại sang provider khác để né quyết định safety.

## 11. Quan sát và lưu vết lỗi

Để điều tra lỗi tạo ảnh, nên ghi nhận metadata vận hành tối thiểu:

- Mã job của ứng dụng và provider request ID nếu có.
- Tên provider, model và phiên bản cấu hình.
- Thời điểm bắt đầu/kết thúc, latency và số lần retry.
- Kích thước, aspect ratio, số ảnh và response format được yêu cầu.
- Loại lỗi chuẩn hóa và HTTP status/provider error code khi có.
- Số ảnh trả về và cách lưu output thành công hay thất bại.

Không log API key, toàn bộ prompt nhạy cảm, base64 ảnh hoặc URL có token truy cập. Nếu cần lưu prompt để điều tra, áp dụng che dữ liệu, quyền truy cập và thời hạn lưu theo chính sách tổ chức.

Có thể dùng metrics để theo dõi tỷ lệ hoàn thành, refusal, lỗi tạm thời, timeout, retry và chi phí. Tránh dùng prompt hoặc user ID làm nhãn metric vì cardinality cao và có thể chứa dữ liệu cá nhân.

## 12. Kiểm thử lỗi, refusal và portability

Không cần gọi provider thật cho mọi unit test. Hãy kiểm tra adapter và domain service bằng mock `ImageModel`, sau đó bổ sung integration test có chọn lọc.

### 12.1. Unit test

Các trường hợp cần có:

- Response có một ảnh URL.
- Response có ảnh base64.
- `getResult()` là null hoặc `getResults()` rỗng.
- Generation tồn tại nhưng output không có URL/base64.
- Provider ném `TransientAiException`.
- Provider ném `NonTransientAiException`.
- Adapter nhận diện provider error code là content refusal.
- Request có options không được provider hỗ trợ.
- Retry không vượt số lần và deadline đã cấu hình.
- Lưu ảnh thất bại sau khi provider đã tạo ảnh.

### 12.2. Contract test giữa các provider

Dùng cùng một bộ request trung tính để kiểm tra mỗi adapter:

- Có tạo được `ImagePrompt` hợp lệ không?
- Những options chung nào được ánh xạ?
- Kích thước, count và output format có đáp ứng giới hạn không?
- Response URL/base64 được chuyển thành asset thế nào?
- Safety refusal được ánh xạ về trạng thái domain ra sao?
- Metadata provider-specific có được giữ ở lớp adapter khi cần không?

Contract test không yêu cầu hình ảnh giống hệt nhau giữa các provider. Mục tiêu là xác minh hợp đồng ứng dụng, giới hạn được công bố và các trạng thái lỗi được chuẩn hóa.

### 12.3. Integration test

Chạy test thật trong môi trường riêng với credentials và budget giới hạn. Dùng prompt an toàn, kích thước nhỏ và số lượng ảnh thấp. Lưu model version, options và request ID để có thể điều tra khi kết quả thay đổi.

Không đưa prompt bị từ chối hoặc dữ liệu nhạy cảm vào test công khai. Với refusal, có thể dùng mock provider error hoặc fixture đã làm sạch để kiểm tra cách ứng dụng ánh xạ trạng thái.

## 13. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `ImageResponse` không có generation | Provider trả response rỗng hoặc kết quả bị chặn | Kiểm tra metadata/cause và chuyển sang trạng thái không thành công phù hợp |
| `Image.getUrl()` là null | Provider trả base64 hoặc định dạng khác | Kiểm tra `getB64Json()` và output format |
| URL ảnh không còn truy cập được | URL tạm thời đã hết hạn | Tải và lưu asset ngay sau khi tạo |
| Retry không giúp request thành công | Prompt bị từ chối, tham số sai hoặc thiếu quyền | Phân loại lỗi và sửa nguyên nhân thay vì retry |
| Tạo nhiều ảnh ngoài dự kiến | Retry lặp sau timeout hoặc client gửi trùng job | Quản lý job ID, retry budget và trạng thái request |
| Provider mới từ chối width/height | Kích thước không thuộc tập hỗ trợ | Chuyển đổi theo capability hoặc báo `UNSUPPORTED_OPTION` |
| Style/quality không có tác dụng | Option chỉ có ở model khác | Dùng provider-specific options và kiểm thử model cụ thể |
| Refusal bị xem như lỗi server | Chưa phân biệt policy với sự cố kỹ thuật | Ánh xạ refusal thành trạng thái domain riêng |
| Chuyển provider làm thay đổi kết quả | Khác model, safety, prompt interpretation và options | Đánh giá lại bằng contract/evaluation test |

## 14. Tự kiểm tra kiến thức

1. `ImageModel`, `ImagePrompt` và `ImageResponse` đảm nhiệm những vai trò nào?
2. Vì sao phải kiểm tra `getResult()` và output trước khi trả ảnh cho client?
3. Phân biệt `TransientAiException` và `NonTransientAiException`.
4. Vì sao policy refusal không nên được retry như lỗi mạng?
5. Spring AI có một trường refusal chung cho tất cả ImageModel không? Ứng dụng nên xử lý thế nào?
6. Vì sao `ImageOptions` không bảo đảm tính tương đương giữa các provider?
7. So sánh giới hạn `n`, kích thước và safety options của OpenAI, Stability AI và Google GenAI.
8. Vì sao nên lưu ảnh từ URL tạm thời vào storage của ứng dụng?
9. Adapter và capability check giúp việc thay provider an toàn hơn như thế nào?
10. Nên kiểm thử những gì bằng mock và những gì cần integration test thật?

## Kết luận

Xử lý sinh ảnh đáng tin cậy cần phân biệt lỗi đầu vào, lỗi kỹ thuật, policy refusal và response không đầy đủ. Dùng `ImageResponse` để kiểm tra generation/output, phân loại exception trước khi retry, và ánh xạ refusal thành trạng thái nghiệp vụ rõ ràng. `ImageOptions` giúp dùng chung một phần cấu hình, nhưng model, kích thước, số lượng, output format và safety vẫn khác nhau giữa provider. Giữ options riêng trong adapter, kiểm tra capability, lưu ảnh vào storage do ứng dụng quản lý và kiểm thử hợp đồng khi chuyển provider sẽ giúp hệ thống ổn định hơn.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – Image Model API](https://docs.spring.io/spring-ai/reference/api/imageclient.html)
- [Spring AI 2.1.0 – OpenAI Image Generation](https://docs.spring.io/spring-ai/reference/api/image/openai-image.html)
- [Spring AI – Stability AI Image Generation](https://docs.spring.io/spring-ai/reference/api/image/stabilityai-image.html)
- [Spring AI 2.1.0 – Google GenAI Image](https://docs.spring.io/spring-ai/reference/api/image/google-genai-image.html)
- [Spring AI API – ImageResponse](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/image/ImageResponse.html)
- [Spring AI API – Image](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/image/Image.html)
- [Spring AI API – TransientAiException](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/retry/TransientAiException.html)
- [Spring AI API – NonTransientAiException](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/retry/NonTransientAiException.html)
