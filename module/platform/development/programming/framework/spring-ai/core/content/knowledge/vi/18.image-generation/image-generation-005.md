# Nhận ảnh bằng URL hoặc dữ liệu mã hóa theo nhà cung cấp

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích hai cách phổ biến mà dịch vụ sinh ảnh trả kết quả: URL ảnh hoặc dữ liệu ảnh được mã hóa.
- Đọc `ImageResponse`, `ImageGeneration` và `Image` trong Spring AI.
- Lấy URL hoặc chuỗi Base64 từ kết quả ảnh và hiểu giới hạn của từng dạng.
- Chọn cách nhận ảnh phù hợp với cách hiển thị, lưu trữ và phân phối ảnh của ứng dụng.
- Kiểm tra MIME type, kích thước, nguồn URL và dữ liệu nhị phân trước khi sử dụng.
- Xử lý nhiều ảnh, response thiếu dữ liệu, URL hết hạn và lỗi khi tải ảnh.

## Hai cách nhà cung cấp có thể trả ảnh

Khi ứng dụng yêu cầu model tạo ảnh, kết quả không nhất thiết là một file ảnh được tải thẳng về máy chủ. Tùy provider, model và tùy chọn request, response có thể chứa:

- **URL ảnh:** một địa chỉ để tải hoặc hiển thị ảnh do nhà cung cấp lưu trữ.
- **Dữ liệu mã hóa:** nội dung ảnh được biểu diễn dưới dạng Base64 trong response, thường ở trường như `b64_json`.

Hai cách này mang cùng mục tiêu là cung cấp ảnh được tạo ra, nhưng cách ứng dụng tiếp nhận và quản lý chúng khác nhau. URL thường thuận tiện khi cần hiển thị nhanh hoặc chuyển tiếp một tham chiếu. Base64 hữu ích khi cần nhận dữ liệu trực tiếp để kiểm tra, lưu trữ hoặc xử lý phía server.

Không phải provider nào cũng hỗ trợ cả hai dạng. Có provider chỉ trả URL, provider khác trả dữ liệu mã hóa, và có API cho phép chọn response format. Khả năng còn phụ thuộc model, phiên bản API và adapter Spring AI đang sử dụng.

## Luồng sinh ảnh trong Spring AI

Spring AI cung cấp abstraction cho tác vụ tạo ảnh. Những kiểu dữ liệu thường gặp gồm:

| Kiểu | Vai trò |
|---|---|
| `ImageModel` | Abstraction gọi model sinh ảnh. |
| `ImagePrompt` | Chứa prompt và các tùy chọn cho request sinh ảnh. |
| `ImageOptions` | Biểu diễn các tùy chọn chung như model, số lượng hoặc kích thước nếu được hỗ trợ. |
| `ImageResponse` | Phản hồi của model ảnh, có thể chứa một hoặc nhiều generation. |
| `ImageGeneration` | Một kết quả sinh ảnh trong response. |
| `Image` | Nội dung hoặc tham chiếu ảnh, chẳng hạn URL, Base64 và metadata. |

Luồng tổng quát:

```mermaid
sequenceDiagram
    participant A as Spring Boot Service
    participant S as Spring AI ImageModel
    participant P as Image Provider
    A->>S: call(ImagePrompt)
    S->>P: Gửi prompt và options
    P-->>S: URL hoặc dữ liệu ảnh mã hóa
    S-->>A: ImageResponse
    A->>A: Đọc Image và kiểm tra kết quả
    A-->>A: Hiển thị, tải hoặc lưu ảnh theo chính sách
```

Spring AI chuẩn hóa hình dạng response ở mức abstraction. Phần dữ liệu thực tế được provider adapter ánh xạ từ API của nhà cung cấp. Vì thế, ứng dụng nên kiểm tra giá trị thực có trong `Image` thay vì giả định mọi response đều có URL hoặc Base64.

## Gọi `ImageModel` và đọc `ImageResponse`

Ví dụ cơ bản:

```java
ImageResponse response = imageModel.call(
    new ImagePrompt("A watercolor illustration of a small bookstore on a rainy street")
);

ImageGeneration generation = response.getResult();
Image image = generation.getOutput();
```

`ImageModel.call(...)` thực hiện request sinh ảnh. `ImageResponse.getResult()` là cách truy cập generation đầu tiên; `getOutput()` trả về đối tượng `Image` tương ứng. Khi ứng dụng chỉ yêu cầu một ảnh, đây thường là đường đi ngắn nhất.

Trong ứng dụng thực tế, hãy kiểm tra response và generation trước khi đọc output:

```java
if (response == null || response.getResults() == null || response.getResults().isEmpty()) {
    throw new ImageGenerationException("Nhà cung cấp không trả về ảnh nào");
}

ImageGeneration generation = response.getResult();
if (generation == null || generation.getOutput() == null) {
    throw new ImageGenerationException("Generation không có dữ liệu ảnh");
}

Image image = generation.getOutput();
```

`ImageGenerationException` là exception do ứng dụng định nghĩa. Tùy phiên bản Spring AI, constructor và cách biểu diễn danh sách generation có thể khác; kiểm tra API của release mà dự án đang sử dụng.

## Nhận ảnh dưới dạng URL

Khi provider trả URL, Spring AI thường cung cấp URL qua `Image.getUrl()`:

```java
String imageUrl = image.getUrl();

if (imageUrl == null || imageUrl.isBlank()) {
    throw new ImageGenerationException("Response không có URL ảnh");
}
```

URL là một tham chiếu đến ảnh. Ứng dụng có thể:

- Trả URL cho frontend để hiển thị.
- Dùng URL trong một thành phần giao diện hoặc trang xem trước.
- Tải ảnh về server để lưu vào object storage.
- Chuyển ảnh qua một dịch vụ xử lý tiếp theo nếu dịch vụ đó được phép truy cập URL.

Ví dụ response API nội bộ:

```java
public record GeneratedImageResponse(
    String imageUrl,
    String mimeType,
    Integer width,
    Integer height
) {}
```

```java
GeneratedImageResponse toResponse(Image image) {
    return new GeneratedImageResponse(
        image.getUrl(),
        image.getMimeType(),
        image.getWidth(),
        image.getHeight()
    );
}
```

Các metadata như MIME type, width và height có thể không được provider trả về. Giữ kiểu nullable hoặc kiểm tra giá trị trước khi sử dụng. Không suy ra MIME type chỉ từ phần mở rộng URL.

### URL ảnh có thể tạm thời

URL do provider trả về có thể là URL ký số hoặc URL có thời hạn. Ứng dụng không nên mặc định rằng URL sẽ tồn tại vĩnh viễn hoặc có thể truy cập từ mọi mạng.

Nếu chỉ hiển thị ngay sau khi sinh, có thể dùng URL trong khoảng thời gian provider cho phép. Nếu ảnh cần tồn tại lâu dài, nên tải ảnh về và lưu vào nơi lưu trữ do ứng dụng kiểm soát, sau đó cấp URL riêng theo chính sách truy cập của hệ thống.

Không lưu URL tạm thời làm định danh ảnh lâu dài nếu provider có thể thu hồi hoặc hết hạn. Hãy lưu thêm metadata của lần sinh và trạng thái lưu trữ của ứng dụng.

## Nhận ảnh dưới dạng Base64

Một số API trả nội dung ảnh dưới dạng chuỗi Base64, thường được ánh xạ vào `Image.getB64Json()` trong Spring AI:

```java
String base64 = image.getB64Json();

if (base64 == null || base64.isBlank()) {
    throw new ImageGenerationException("Response không có dữ liệu ảnh Base64");
}
```

Base64 là cách biểu diễn dữ liệu nhị phân bằng ký tự văn bản. Nó không phải file ảnh trực tiếp và cũng không nhất thiết là một Data URL.

Phân biệt hai dạng:

```text
Base64 thuần:
iVBORw0KGgoAAAANSUhEUgAA...

Data URL:
data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA...
```

Nếu API Spring AI trả `getB64Json()`, hãy xem tài liệu provider để biết trường đó chứa Base64 thuần hay có quy ước khác. Không tự thêm tiền tố `data:image/png;base64,` nếu chưa xác định MIME type thực tế.

### Giải mã Base64 thành byte[]

Java cung cấp `Base64.Decoder` để giải mã:

```java
byte[] imageBytes = Base64.getDecoder().decode(base64);
```

Đối tượng `byte[]` có thể được ghi vào file, gửi đến object storage hoặc chuyển cho thư viện xử lý ảnh. Không nên ghi trực tiếp Base64 ra log vì nội dung rất lớn và có thể chứa dữ liệu nhạy cảm.

Ví dụ lưu dữ liệu vào file tạm:

```java
byte[] imageBytes = Base64.getDecoder().decode(base64);

Path output = Files.createTempFile("generated-image-", ".bin");
Files.write(output, imageBytes);
```

Phần mở rộng `.bin` trong ví dụ là có chủ đích vì chưa xác định định dạng thực. Sau khi kiểm tra chữ ký file và MIME type, ứng dụng mới quyết định phần mở rộng phù hợp. Trong ứng dụng thật, nên lưu vào thư mục tạm được quản lý, đặt giới hạn kích thước và xóa file khi không còn cần.

## Chọn URL hay Base64?

| Tiêu chí | URL | Base64 |
|---|---|---|
| Kích thước response API | Thường nhỏ vì chỉ chứa tham chiếu. | Lớn hơn do dữ liệu nhị phân được mã hóa thành text. |
| Hiển thị trực tiếp | Frontend có thể tải ảnh từ URL nếu được phép truy cập. | Server hoặc frontend phải giải mã hoặc tạo Data URL/blob. |
| Lưu trữ lâu dài | Cần tải về nếu URL tạm thời hoặc không do ứng dụng kiểm soát. | Có thể lưu byte trực tiếp sau khi kiểm tra. |
| Xử lý phía server | Cần tải ảnh qua HTTP. | Đã có dữ liệu để giải mã. |
| Rủi ro chính | URL hết hạn, truy cập ngoài ý muốn hoặc SSRF khi server tải URL. | Tốn bộ nhớ, payload lớn và dữ liệu giả mạo MIME. |
| Phù hợp | Xem trước nhanh hoặc provider đã lưu ảnh tạm. | Lưu ảnh, kiểm tra byte hoặc xử lý ảnh ngay trên server. |

Không có lựa chọn tốt nhất trong mọi trường hợp. Hãy dựa trên cách ứng dụng cần hiển thị, lưu trữ và xử lý ảnh, cùng khả năng response format của provider.

## Yêu cầu response format từ provider

Một số provider cho phép request chọn cách trả ảnh, ví dụ URL hoặc Base64. Tùy provider, thuộc tính này có thể có tên như `response_format` và các giá trị tương ứng như `url` hoặc `b64_json`.

Trong Spring AI, tùy chọn cụ thể thường nằm trong lớp options của adapter. Ví dụ minh họa với một adapter hỗ trợ lựa chọn response format:

```java
ImageOptions options = OpenAiImageOptions.builder()
    .withModel("<image-model-id-duoc-phep>")
    .withN(1)
    .withWidth(1024)
    .withHeight(1024)
    .withResponseFormat("b64_json")
    .build();

ImagePrompt prompt = new ImagePrompt(
    "A clean editorial illustration of a Java developer's desk",
    options
);

ImageResponse response = imageModel.call(prompt);
```

Đây là ví dụ theo API builder của một số phiên bản adapter OpenAI Spring AI. Tên builder method, giá trị format, model ID, kích thước hợp lệ và khả năng hỗ trợ thay đổi theo phiên bản/provider. Hãy đối chiếu Javadoc và tài liệu API của đúng release đang dùng; không sao chép options OpenAI sang adapter khác.

Nếu provider không hỗ trợ chọn format, ứng dụng phải xử lý dạng response mà provider thực sự trả về. Không thể yêu cầu adapter tạo URL hoặc Base64 nếu endpoint phía provider không cung cấp khả năng đó.

## Xử lý nhiều ảnh trong một response

Một số API hỗ trợ yêu cầu nhiều ảnh trong một lần gọi. Khi đó, response có thể có nhiều generation:

```java
List<Image> images = response.getResults().stream()
    .map(ImageGeneration::getOutput)
    .filter(Objects::nonNull)
    .toList();
```

Số ảnh thực tế có thể ít hơn số lượng yêu cầu nếu provider áp dụng giới hạn hoặc response không đầy đủ. Hãy kiểm tra danh sách kết quả và từng output. Không giả định `getResult()` đại diện cho tất cả ảnh.

Nếu mỗi ảnh được lưu riêng, hãy gắn ID nội bộ cho từng kết quả và lưu metadata như prompt version, model, thời điểm tạo, MIME type và nơi lưu. Tránh dùng prompt làm tên file trực tiếp vì prompt có thể dài hoặc chứa ký tự không phù hợp.

## Kiểm tra dữ liệu ảnh trước khi sử dụng

Không nên tin hoàn toàn vào trường URL, Base64 hoặc MIME type do response cung cấp. Trước khi lưu hoặc phân phối ảnh, cần kiểm tra:

- Có đúng một trong những dạng output mà ứng dụng mong đợi hay không.
- Base64 có giải mã được và không vượt giới hạn kích thước hay không.
- Byte đầu có chữ ký file phù hợp với định dạng cho phép hay không.
- MIME type thực tế có khớp với nội dung hay không.
- Kích thước pixel và dung lượng file có nằm trong giới hạn hay không.
- Ảnh có thể được giải mã bằng thư viện xử lý ảnh an toàn hay không.
- URL có scheme và host nằm trong chính sách cho phép hay không.

Ví dụ kiểm tra kích thước Base64 trước khi giải mã:

```java
private static final int MAX_BASE64_CHARS = 12_000_000;
private static final int MAX_IMAGE_BYTES = 8_000_000;

byte[] decodeImage(String base64) {
    if (base64 == null || base64.isBlank()) {
        throw new ImageGenerationException("Thiếu dữ liệu ảnh");
    }
    if (base64.length() > MAX_BASE64_CHARS) {
        throw new ImageGenerationException("Dữ liệu ảnh vượt giới hạn");
    }

    byte[] bytes;
    try {
        bytes = Base64.getDecoder().decode(base64);
    } catch (IllegalArgumentException ex) {
        throw new ImageGenerationException("Base64 không hợp lệ", ex);
    }

    if (bytes.length == 0 || bytes.length > MAX_IMAGE_BYTES) {
        throw new ImageGenerationException("Kích thước ảnh không hợp lệ");
    }
    return bytes;
}
```

Các ngưỡng trên chỉ là ví dụ, cần cấu hình theo use case và giới hạn của hệ thống. Với ảnh lớn, tránh tạo nhiều bản sao `String`, `byte[]` và buffer cùng lúc vì có thể làm tăng đáng kể mức sử dụng heap.

## An toàn khi tải ảnh từ URL

URL trong response là dữ liệu bên ngoài. Nếu server tự tải URL, cần chống Server-Side Request Forgery (SSRF). Không gọi `URL.openStream()` với một URL tùy ý mà không kiểm tra.

Các biện pháp nên áp dụng:

- Chỉ cho phép scheme `https` nếu provider sử dụng HTTPS.
- Allowlist hostname hoặc domain của nhà cung cấp khi có thể.
- Từ chối loopback, private network, link-local, địa chỉ metadata của cloud và địa chỉ nội bộ.
- Xử lý DNS và redirect an toàn; kiểm tra lại đích sau mỗi redirect hoặc tắt redirect tự động.
- Đặt timeout kết nối, timeout đọc, giới hạn byte tải xuống và giới hạn redirect.
- Không gửi cookie, token nội bộ hoặc header xác thực của ứng dụng đến host không được phép.
- Kiểm tra MIME type và chữ ký file sau khi tải.
- Ghi log host đã chuẩn hóa và request ID, không ghi URL ký số đầy đủ nếu chứa token truy cập.

Nếu chỉ trả URL cho frontend, vẫn cần cân nhắc quyền truy cập và thời hạn URL. URL ký số có thể hoạt động như một bearer credential: bất kỳ ai có URL đều có thể truy cập trong thời hạn của nó. Không đưa URL riêng tư vào log công khai hoặc chia sẻ rộng hơn nhu cầu.

## Lưu ảnh lâu dài trong ứng dụng

Nếu ảnh cần tồn tại sau khi URL provider hết hạn, hãy lưu nội dung ảnh vào object storage hoặc dịch vụ file của ứng dụng. Một quy trình thường gặp:

1. Nhận URL hoặc Base64 từ `Image`.
2. Lấy byte ảnh bằng cách tải URL an toàn hoặc giải mã Base64.
3. Kiểm tra kích thước, định dạng và khả năng giải mã.
4. Tạo tên object ngẫu nhiên hoặc ID nội bộ.
5. Lưu byte vào object storage với MIME type đã xác minh.
6. Lưu metadata và quan hệ với người dùng/tác vụ trong database.
7. Trả URL do ứng dụng quản lý, có kiểm soát quyền hoặc thời hạn.

Ví dụ metadata:

```java
public record StoredGeneratedImage(
    String imageId,
    String objectKey,
    String mimeType,
    long sizeBytes,
    Integer width,
    Integer height,
    String modelId,
    Instant createdAt
) {}
```

Không nhất thiết lưu prompt đầy đủ cùng metadata nếu prompt có dữ liệu cá nhân hoặc nội dung nhạy cảm. Có thể lưu prompt version, request ID hoặc bản đã giảm nhạy cảm theo chính sách của ứng dụng.

## Xử lý lỗi và response không đầy đủ

Các trường hợp cần xử lý:

| Trường hợp | Cách xử lý |
|---|---|
| Response không có generation | Báo lỗi sinh ảnh hoặc đánh dấu request thất bại. |
| Generation không có output | Không tiếp tục đọc URL/Base64; ghi nhận response không hợp lệ. |
| Có URL nhưng không có Base64 | Dùng URL nếu use case và provider cho phép. |
| Có Base64 nhưng không có URL | Giải mã sau khi kiểm tra giới hạn. |
| Cả URL và Base64 đều không có | Trả lỗi định dạng response. |
| URL hết hạn hoặc tải thất bại | Nếu còn khả năng, gọi lại tác vụ sinh ảnh theo chính sách; không giả định URL có thể làm mới. |
| Base64 sai hoặc file hỏng | Từ chối lưu, ghi nhận lỗi và có thể yêu cầu sinh lại. |
| Provider timeout/rate limit | Retry có giới hạn với backoff nếu lỗi có thể tạm thời. |

Không retry vô hạn vì sinh ảnh có thể tốn chi phí đáng kể. Nếu retry tạo ra ảnh mới, đó là generation mới chứ không nhất thiết là bản khôi phục chính xác của lần trước. Hãy dùng request ID/idempotency nếu provider hỗ trợ và ghi nhận mỗi lần thử.

## Kiểm thử việc nhận ảnh

Unit test nên dùng response giả để kiểm tra:

1. Response có URL hợp lệ.
2. Response có Base64 hợp lệ.
3. Response có cả hai dạng và ứng dụng chọn đúng theo chính sách.
4. Response không có generation hoặc output.
5. Base64 sai định dạng hoặc vượt giới hạn.
6. MIME type không khớp chữ ký file.
7. Ảnh vượt giới hạn dung lượng hoặc kích thước pixel.
8. URL không thuộc allowlist, dùng HTTP hoặc trỏ đến mạng nội bộ.
9. URL hết hạn, redirect không hợp lệ hoặc tải bị timeout.
10. Nhiều generation và một số output bị thiếu.

Integration test với provider thật nên xác minh:

- Provider trả URL hay Base64 theo options được gửi.
- Adapter ánh xạ response đúng vào `Image`.
- Model ID và kích thước được chấp nhận.
- URL có thể truy cập trong thời gian dự kiến.
- Base64 giải mã thành định dạng ảnh mà ứng dụng hỗ trợ.

Không nên so sánh byte ảnh với một file cố định qua nhiều lần sinh vì model có đầu ra không tất định. Có thể kiểm tra định dạng, kích thước, khả năng giải mã, metadata và tiêu chí nội dung bằng bộ đánh giá phù hợp.

## Ghi nhớ

- Nhà cung cấp có thể trả ảnh bằng URL hoặc dữ liệu Base64; khả năng phụ thuộc provider, model và response format.
- Spring AI biểu diễn kết quả qua `ImageResponse`, `ImageGeneration` và `Image`.
- `Image.getUrl()` lấy tham chiếu URL; `Image.getB64Json()` lấy dữ liệu mã hóa theo contract của adapter.
- Base64 thuần khác Data URL; cần biết chính xác định dạng trước khi thêm tiền tố MIME.
- URL có thể hết hạn; nếu cần lưu lâu dài, tải ảnh an toàn và lưu vào storage do ứng dụng kiểm soát.
- Kiểm tra Base64, MIME type, chữ ký file, kích thước và khả năng giải mã trước khi sử dụng.
- Khi server tải URL, áp dụng allowlist, kiểm soát redirect, chặn mạng nội bộ và đặt giới hạn tải để giảm rủi ro SSRF.
- Xử lý response thiếu dữ liệu, lỗi provider và retry có giới hạn; không giả định mọi provider hỗ trợ cùng options.
