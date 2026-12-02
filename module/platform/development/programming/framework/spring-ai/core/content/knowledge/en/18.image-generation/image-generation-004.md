# Gọi mô hình và đọc ImageResponse

Để sinh ảnh trong Spring AI, ứng dụng gửi một `ImagePrompt` đến `ImageModel` và nhận lại `ImageResponse`. Prompt mô tả ảnh cần tạo; image options xác định các tham số mà model/provider hỗ trợ, chẳng hạn model ID, kích thước hoặc số lượng ảnh. Response chứa một hoặc nhiều kết quả sinh ảnh (`ImageGeneration`), mỗi kết quả có output ảnh và metadata tương ứng nếu provider cung cấp.

Luồng cơ bản ngắn gọn, nhưng ứng dụng cần xử lý nhiều chi tiết sau khi gọi model: response có kết quả hay không, ảnh được trả về dưới dạng URL hay Base64, metadata có sẵn không, URL có hết hạn không, dữ liệu nhị phân có hợp lệ không và ảnh cần được lưu ở đâu. Không nên coi việc nhận được `ImageResponse` là bằng chứng ảnh đã sẵn sàng để công khai hoặc dùng trong nghiệp vụ.

## 1. Luồng sinh ảnh trong Spring AI

Spring AI cung cấp abstraction `ImageModel` cho tác vụ tạo ảnh. Ứng dụng tạo `ImagePrompt`, gọi model và đọc `ImageResponse`:

```mermaid
sequenceDiagram
    participant App as Spring Boot Service
    participant Model as ImageModel
    participant Provider as Image Provider
    App->>App: Tạo ImagePrompt và options
    App->>Model: call(ImagePrompt)
    Model->>Provider: Request sinh ảnh
    Provider-->>Model: URL hoặc dữ liệu ảnh
    Model-->>App: ImageResponse
    App->>App: Kiểm tra ImageGeneration và Image output
    App->>App: Lưu ảnh / metadata / trạng thái
```

Các kiểu chính:

| Kiểu | Vai trò |
|---|---|
| `ImageModel` | Abstraction gọi model sinh ảnh |
| `ImagePrompt` | Prompt mô tả ảnh và có thể kèm image options |
| `ImageOptions` | Các tùy chọn chung mà API hỗ trợ |
| Provider-specific options | Tùy chọn riêng của provider/model |
| `ImageResponse` | Response tổng thể của lần sinh ảnh |
| `ImageGeneration` | Một kết quả sinh ảnh trong response |
| `Image` | Output ảnh, thường có URL hoặc dữ liệu Base64 tùy provider |

Luồng này khác với hiểu ảnh. Với image understanding, ứng dụng thường gửi `UserMessage` chứa `Media` đến chat model và nhận `ChatResponse`. Với image generation, ứng dụng gửi `ImagePrompt` đến `ImageModel` và nhận `ImageResponse`.

## 2. Cấu hình và inject ImageModel

Thông thường, provider starter và các property trong Spring Boot tạo bean `ImageModel` phù hợp. Service có thể inject abstraction này:

```java
@Service
class ImageGenerationService {
    private final ImageModel imageModel;

    ImageGenerationService(ImageModel imageModel) {
        this.imageModel = imageModel;
    }
}
```

Tên starter, prefix property, credential, model ID và option phụ thuộc provider. Không giả định mọi provider đều có image generation hoặc dùng chung một cấu trúc cấu hình. Trước khi tạo bean, kiểm tra:

- Starter cho provider sinh ảnh đã được thêm và tương thích với phiên bản Spring AI chưa.
- API key/credential được cấp qua biến môi trường hoặc secret manager chưa.
- Model ID và endpoint có hỗ trợ image generation không.
- Region, quota và quyền truy cập của tài khoản có đáp ứng không.
- Các option dự định sử dụng có được model hỗ trợ không.

Nếu ứng dụng có nhiều provider hoặc nhiều model sinh ảnh, tạo bean/client riêng với qualifier hoặc một factory lựa chọn từ allowlist. Không để request người dùng truyền trực tiếp tên class, endpoint hoặc credential để chọn model.

## 3. Tạo ImagePrompt và gọi model

Với tác vụ đơn giản, có thể tạo prompt chỉ từ mô tả:

```java
ImagePrompt prompt = new ImagePrompt(
        "Ảnh sản phẩm một chiếc bình gốm màu trắng ngà trên nền studio sáng, " +
        "ánh sáng mềm, góc nhìn ba phần tư, bố cục tối giản."
);

ImageResponse response = imageModel.call(prompt);
```

`ImageModel.call(ImagePrompt)` là lời gọi đồng bộ: service chờ provider trả response rồi mới tiếp tục. Nếu provider cần nhiều thời gian để tạo ảnh, request HTTP của ứng dụng có thể phải chờ lâu. Với tác vụ tốn thời gian hoặc có thể chạy nền, cân nhắc đưa yêu cầu vào job queue, trả job ID cho client và cung cấp endpoint kiểm tra trạng thái.

Prompt nên mô tả chủ thể, bối cảnh, bố cục, góc nhìn, ánh sáng, màu sắc, chất liệu và phong cách. Nếu có yếu tố không được xuất hiện, nêu rõ và chỉ dùng negative prompt khi provider/model có hỗ trợ tham số tương ứng. Prompt bằng văn bản không bảo đảm model tuân thủ tuyệt đối; ảnh cần được kiểm tra sau khi sinh.

## 4. Cấu hình ImageOptions

`ImageOptions` biểu diễn các tùy chọn chung của image model. Một số trường phổ biến có thể gồm:

- Model ID.
- Chiều rộng và chiều cao.
- Số lượng ảnh cần sinh.
- Chất lượng hoặc định dạng output.
- Style, seed hoặc tham số riêng nếu model hỗ trợ.

Không phải mọi model đều hỗ trợ các trường này, hoặc hỗ trợ cùng miền giá trị. Generic `ImageOptions` và provider-specific options có thể khác nhau. Ví dụ sau minh họa cách cấu hình theo kiểu builder của một số implementation; tên class và method cần được đối chiếu với starter/version thực tế:

```java
OpenAiImageOptions options = OpenAiImageOptions.builder()
        .withModel("dall-e-3")
        .withWidth(1024)
        .withHeight(1024)
        .withN(1)
        .build();

ImagePrompt prompt = new ImagePrompt(
        "Minh họa một chiếc đèn bàn hiện đại trên nền trung tính.",
        options
);

ImageResponse response = imageModel.call(prompt);
```

Ví dụ dùng options riêng của provider OpenAI để minh họa. Với provider khác, dùng class options tương ứng; không thay tên provider trong class và giữ nguyên các method mà không kiểm tra tài liệu. Một số model giới hạn kích thước vào các giá trị cố định, giới hạn số ảnh hoặc bỏ qua option không hỗ trợ.

### 4.1. Chọn option theo mục đích

| Option | Tác động | Điều cần kiểm tra |
|---|---|---|
| Model ID | Chọn model sinh ảnh | Model có tồn tại và được tài khoản/region cho phép không? |
| Width/height | Kích thước ảnh | Có nằm trong kích thước hỗ trợ và quota không? |
| N | Số kết quả | Provider có hỗ trợ nhiều ảnh trong một request không? |
| Quality | Mức chất lượng hoặc chi phí | Tên và miền giá trị có thể riêng theo provider |
| Style | Hướng phong cách | Model có hỗ trợ style đó không? |
| Seed | Có thể giúp tái lập gần đúng ở một số model | Không bảo đảm output giống hệt giữa các phiên bản/hạ tầng |

Chỉ đặt những option mà ứng dụng thực sự cần. Kích thước và số lượng ảnh ảnh hưởng trực tiếp đến thời gian, dung lượng lưu trữ và chi phí. Đặt giới hạn ở backend thay vì tin giá trị do client gửi.

## 5. Đọc ImageResponse và các ImageGeneration

Sau khi gọi model, kiểm tra response trước khi truy cập output:

```java
ImageResponse response = imageModel.call(prompt);

if (response == null || response.getResults() == null || response.getResults().isEmpty()) {
    throw new IllegalStateException("Image model không trả về kết quả");
}

for (ImageGeneration generation : response.getResults()) {
    Image output = generation.getOutput();
    if (output == null) {
        continue;
    }

    String imageUrl = output.getUrl();
    String imageBase64 = output.getB64Json();
    // Xử lý theo dạng output thực tế mà provider trả về.
}
```

`getResults()`, `getOutput()`, `getUrl()` và `getB64Json()` là các accessor thường gặp trong API Spring AI; kiểm tra kiểu và chữ ký đúng phiên bản dự án. Không giả định response luôn có ít nhất một generation hoặc mọi generation đều có output hợp lệ.

Một số API còn cung cấp `getResult()` để lấy một generation đại diện, thường là kết quả đầu tiên. Nếu yêu cầu `N` ảnh, hãy đọc danh sách `getResults()` và kiểm tra số lượng thực tế thay vì chỉ lấy một kết quả.

### 5.1. Một generation không phải một request

Một request có thể trả nhiều generation. Mỗi generation có output và metadata riêng. Ứng dụng nên lưu quan hệ giữa request/job và từng ảnh kết quả, bao gồm thứ tự hoặc chỉ số nếu cần. Đừng ghi đè các ảnh chỉ vì chúng cùng thuộc một lần gọi.

### 5.2. Không có output không nhất thiết là lỗi cùng một loại

Response rỗng có thể do provider trả kết quả không đầy đủ, adapter không ánh xạ được dữ liệu hoặc model bị từ chối. Ghi nhận loại lỗi và request ID nếu có; tránh tự tạo ảnh rỗng hoặc trả trạng thái thành công chỉ vì lời gọi không ném exception.

## 6. Đọc metadata của response và generation

`ImageResponse` có thể mang metadata tổng thể; `ImageGeneration` có thể có metadata riêng cho từng kết quả. Thông tin được cung cấp tùy provider, chẳng hạn model ID, thời gian xử lý, revised prompt, seed hoặc thông tin usage nếu API hỗ trợ.

Ví dụ đọc metadata ở mức tổng thể:

```java
ImageResponse response = imageModel.call(prompt);
ImageResponseMetadata metadata = response.getMetadata();

if (metadata != null) {
    String model = metadata.getModel();
    // Đọc các trường khác nếu implementation hiện tại cung cấp.
}
```

Tên interface/accessor và các trường cụ thể có thể thay đổi theo phiên bản. Kiểm tra API provider đang dùng và xử lý metadata vắng mặt. Không giả định `ImageResponseMetadata` chứa usage giống `ChatResponseMetadata`; hai loại response phục vụ hai tác vụ khác nhau.

Metadata hữu ích cho truy vết và đánh giá, nhưng không thay thế kiểm tra ảnh. Nếu provider trả revised prompt, có thể lưu cùng kết quả để biết model đã diễn giải prompt ra sao. Không lưu credential hoặc dữ liệu nhạy cảm trong metadata.

## 7. Xử lý ảnh trả về dưới dạng URL

Provider có thể trả URL trỏ đến ảnh sinh ra. URL có thể tạm thời, có chữ ký, hết hạn hoặc yêu cầu quyền truy cập. Nếu ứng dụng cần giữ ảnh lâu dài, nên tải ảnh về object storage của hệ thống trong một quy trình có kiểm soát.

Các bước gợi ý:

1. Kiểm tra URL có scheme và host thuộc nguồn được phép.
2. Chỉ cho phép HTTPS nếu provider yêu cầu và môi trường hỗ trợ.
3. Không tải URL tùy ý do người dùng cung cấp; tránh SSRF và truy cập mạng nội bộ.
4. Giới hạn thời gian tải, số redirect và kích thước response.
5. Kiểm tra status code, MIME type thực tế và chữ ký nội dung file.
6. Lưu file vào object storage với quyền truy cập phù hợp.
7. Lưu storage key, content type, kích thước và metadata cần thiết vào database.

Không coi URL provider là URL công khai bền vững. Cũng không trả trực tiếp URL nhạy cảm cho người dùng nếu nó chứa token hoặc chữ ký có thời hạn; có thể tạo URL truy cập có thời hạn từ storage của ứng dụng.

## 8. Xử lý ảnh trả về dưới dạng Base64

Một số provider trả nội dung ảnh ở dạng Base64. Cần giải mã thành byte array, kiểm tra kích thước và định dạng trước khi lưu.

```java
String base64 = image.getB64Json();
if (base64 == null || base64.isBlank()) {
    throw new IllegalStateException("Response không có dữ liệu ảnh Base64");
}

byte[] imageBytes = Base64.getDecoder().decode(base64);
if (imageBytes.length == 0 || imageBytes.length > MAX_IMAGE_BYTES) {
    throw new IllegalArgumentException("Kích thước ảnh không hợp lệ");
}
```

`MAX_IMAGE_BYTES` là giới hạn do ứng dụng định nghĩa. Trong code thật, nên kiểm tra độ dài chuỗi trước khi decode để tránh cấp phát bộ nhớ quá lớn; bắt `IllegalArgumentException` khi Base64 sai định dạng và xác minh file signature thay vì chỉ tin MIME type hoặc tên file.

Base64 làm dữ liệu lớn hơn dạng nhị phân và không nên lưu trong log. Nếu provider trả data URI có tiền tố, cần tách đúng phần Base64 theo format được tài liệu hóa trước khi decode; không xóa chuỗi tùy tiện.

## 9. Lưu ảnh và metadata theo vòng đời ứng dụng

Một mô hình lưu trữ thường tách file và metadata:

| Thành phần | Dữ liệu |
|---|---|
| Object storage | Byte ảnh gốc, định dạng đã xác minh |
| Database | Image ID, owner, storage key, MIME type, kích thước, thời điểm tạo |
| Generation job | Prompt version, model/provider, options đã làm sạch, trạng thái và lỗi |
| Audit record | Người yêu cầu, quyền, thời điểm, hành động phê duyệt nếu có |

Không cần lưu prompt đầy đủ nếu prompt chứa dữ liệu nhạy cảm; có thể lưu prompt ID/version và metadata đã làm sạch. Đặt retention, quy trình xóa và quyền truy cập nhất quán. Nếu ảnh chưa được duyệt, đánh dấu trạng thái như `PENDING_REVIEW` và không hiển thị công khai.

## 10. Xử lý lỗi khi gọi ImageModel

Các lỗi thường gặp:

| Nhóm lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Cấu hình | Thiếu credential, sai endpoint hoặc model ID | Sửa cấu hình; không retry liên tục |
| Capability | Model không hỗ trợ sinh ảnh hoặc option yêu cầu | Chọn model phù hợp hoặc bỏ option theo chính sách |
| Input | Prompt rỗng, kích thước/số lượng không hợp lệ | Validate trước khi gọi |
| Chính sách provider | Prompt bị từ chối | Hiển thị thông báo phù hợp; yêu cầu điều chỉnh nội dung |
| Quota/rate limit | Hết quota hoặc quá nhiều request | Áp dụng giới hạn, backoff theo hướng dẫn provider |
| Mạng/dịch vụ | Timeout, lỗi kết nối hoặc 5xx | Retry có giới hạn nếu request có thể thực hiện lại an toàn |
| Response | Không có generation hoặc output không hợp lệ | Đánh dấu lỗi; không lưu ảnh rỗng |
| Lưu trữ | Tải URL, decode hoặc upload thất bại | Giữ trạng thái job có thể phục hồi; tránh tạo request sinh ảnh mới không cần thiết |

Retry sinh ảnh có thể tạo một ảnh khác và phát sinh thêm chi phí. Không tự retry vô hạn. Với request có thể đã được provider xử lý nhưng client timeout, ghi nhận trạng thái chưa rõ và dùng request ID/idempotency nếu provider hỗ trợ trước khi gửi lại.

## 11. Thiết kế API và job bất đồng bộ

Sinh ảnh có thể kéo dài hơn một request thông thường. Với tác vụ ngắn, controller có thể gọi service đồng bộ. Với tác vụ dài, nên tạo job:

1. Client gửi yêu cầu và nhận `jobId`.
2. Backend xác thực người dùng, prompt, options và quota.
3. Job worker gọi `ImageModel`.
4. Worker kiểm tra `ImageResponse`, lưu output và metadata.
5. Job chuyển sang `COMPLETED`, `FAILED` hoặc `REVIEW_REQUIRED`.
6. Client truy vấn trạng thái hoặc nhận thông báo khi hoàn tất.

```mermaid
flowchart TD
    A[POST /image-jobs] --> B[Validate prompt, options, quota]
    B --> C[Tạo job PENDING]
    C --> D[Trả jobId]
    C --> E[Worker gọi ImageModel]
    E --> F{ImageResponse hợp lệ?}
    F -->|Có| G[Kiểm tra và lưu ảnh]
    G --> H[COMPLETED hoặc REVIEW_REQUIRED]
    F -->|Không| I[FAILED và ghi lỗi đã làm sạch]
    H --> J[GET /image-jobs/{id}]
    I --> J
```

Thiết kế này cho phép giới hạn concurrency, retry theo chính sách, theo dõi tiến độ và tránh giữ HTTP connection quá lâu. Không cần triển khai queue nếu ứng dụng chỉ có tác vụ rất ngắn và tải thấp; chọn theo latency, quota và yêu cầu trải nghiệm.

## 12. Kiểm tra chất lượng ảnh trước khi sử dụng

Sau khi nhận output, ứng dụng nên kiểm tra:

- Có dữ liệu ảnh thực tế không?
- Định dạng, MIME type và kích thước có hợp lệ không?
- Kích thước pixel có khớp yêu cầu không?
- Ảnh có mở/giải mã được không?
- Có yếu tố bị cấm hoặc thông tin nhạy cảm không?
- Có đáp ứng brief về chủ thể, bố cục, màu sắc và phong cách không?
- Có cần người duyệt trước khi công khai không?

Kiểm tra kỹ thuật như file signature, kích thước và giải mã không đánh giá được chất lượng ngữ nghĩa. Với ảnh dùng trong marketing, thương mại hoặc nội dung công khai, cần tiêu chí đánh giá riêng và quy trình phê duyệt phù hợp.

Ảnh sinh không tất định. Hai lần gọi cùng prompt có thể cho kết quả khác nhau; model/provider cũng có thể thay đổi theo thời gian. Không dùng byte equality để đánh giá ảnh sinh. Có thể so sánh metadata kỹ thuật, rubric hình ảnh hoặc đánh giá của người dùng.

## 13. Bảo mật, quyền sử dụng và chi phí

Ảnh sinh có thể tạo ra nội dung liên quan đến thương hiệu, người thật hoặc tài sản trí tuệ. Trước khi đưa ảnh vào sản phẩm:

- Xác minh quyền sử dụng prompt, ảnh tham chiếu và tài sản đầu vào.
- Tuân thủ chính sách nội dung và điều khoản provider.
- Kiểm tra nhãn hiệu, logo, hình ảnh cá nhân và nội dung có nguy cơ gây nhầm lẫn.
- Không công khai ảnh trước khi qua bước duyệt nếu nghiệp vụ yêu cầu.
- Giới hạn số ảnh, kích thước, model và tần suất theo người dùng/tenant.
- Theo dõi chi phí, quota và thời gian xử lý theo model.
- Không log credential, Base64 hoặc URL riêng tư.

Không cho client tự đặt `N`, kích thước hoặc model ID không giới hạn. Backend cần allowlist và giới hạn cứng; việc chỉ kiểm tra ở giao diện không đủ để bảo vệ quota.

## 14. Kiểm thử ImageModel và ImageResponse

Tách kiểm thử theo lớp:

1. **Unit test service:** mock `ImageModel` để trả `ImageResponse` giả lập; kiểm tra service xử lý đúng output.
2. **Response mapping test:** kiểm tra một generation, nhiều generation, output URL, output Base64 và output thiếu.
3. **Options test:** kiểm tra model ID, width/height, N và option riêng được tạo theo đúng cấu hình.
4. **Validation test:** prompt rỗng, options ngoài giới hạn, response rỗng, Base64 sai, MIME type không khớp và file quá lớn.
5. **Persistence test:** upload ảnh, lưu metadata, lỗi upload và retry job.
6. **Integration test:** gọi provider thật có kiểm soát để xác minh model ID, credential, endpoint và response format.
7. **Quality evaluation:** đánh giá ảnh theo brief bằng rubric hoặc người duyệt.

Unit test không cần API key hoặc mạng. Integration test nên dùng profile riêng, quota giới hạn và prompt an toàn. Không chạy sinh ảnh tốn chi phí trong mỗi lần build mặc định.

## 15. Bài thực hành: tạo và lưu ảnh sản phẩm

Xây dựng API tạo ảnh minh họa cho một sản phẩm:

1. Tạo request DTO gồm prompt, kích thước và số ảnh; không nhận endpoint hay credential từ client.
2. Xác thực người dùng, kiểm tra quyền và quota.
3. Ánh xạ request sang `ImagePrompt` cùng provider options hợp lệ.
4. Gọi `ImageModel.call(...)` và kiểm tra `ImageResponse` không rỗng.
5. Duyệt qua `ImageGeneration`, lấy output URL hoặc Base64 theo provider.
6. Tải/giải mã output với giới hạn thời gian và kích thước; xác minh file signature.
7. Lưu file vào object storage, metadata và trạng thái generation vào database.
8. Đánh dấu ảnh cần duyệt nếu được dùng công khai.
9. Viết unit test cho response URL/Base64, nhiều generation, lỗi provider và lỗi storage.
10. Chạy integration test có kiểm soát và đánh giá chất lượng ảnh theo brief.

Bài thực hành hoàn thành khi ứng dụng gọi đúng abstraction sinh ảnh, đọc được `ImageResponse`, xử lý nhiều dạng output, lưu ảnh an toàn và có thể truy vết lỗi cùng chi phí.

## 16. Checklist tự đánh giá

- [ ] Tôi hiểu vai trò của `ImageModel`, `ImagePrompt`, `ImageOptions` và `ImageResponse`.
- [ ] Tôi biết cấu hình và inject `ImageModel` từ provider starter.
- [ ] Tôi tạo prompt mô tả ảnh và options phù hợp với model.
- [ ] Tôi kiểm tra response, danh sách generation và output null/rỗng.
- [ ] Tôi đọc URL hoặc Base64 theo đúng dạng provider trả về.
- [ ] Tôi đọc metadata khi có và không giả định mọi provider có cùng trường.
- [ ] Tôi tải URL an toàn, giải mã Base64 có giới hạn và xác minh định dạng ảnh.
- [ ] Tôi lưu file và metadata theo vòng đời có quyền truy cập/retention rõ ràng.
- [ ] Tôi xử lý timeout, quota, response lỗi và retry có giới hạn.
- [ ] Tôi có unit test, integration test và quality evaluation riêng.
- [ ] Tôi kiểm soát chi phí, quyền sử dụng và phê duyệt trước khi công khai ảnh.

Khi hoàn thành checklist, người học có thể gọi mô hình sinh ảnh qua Spring AI, đọc và kiểm tra `ImageResponse`, lưu output theo định dạng provider trả về và đưa chức năng sinh ảnh vào ứng dụng Spring Boot với giới hạn vận hành rõ ràng.
