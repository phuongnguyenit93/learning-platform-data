# Tùy chọn số lượng, kích thước, chất lượng và định dạng khi được hỗ trợ

Khi tích hợp sinh ảnh vào ứng dụng Spring Boot, một prompt chỉ mô tả nội dung mong muốn. Ứng dụng còn có thể cần quyết định số ảnh được tạo, kích thước đầu ra, chất lượng và cách nhận dữ liệu ảnh. Spring AI biểu diễn những thiết lập này qua `ImageOptions`, `ImagePrompt` và implementation tương ứng của provider, chẳng hạn `OpenAiImageOptions`.

Các tùy chọn không phải lúc nào cũng có cùng ý nghĩa hoặc cùng miền giá trị giữa các model. Một model có thể chỉ cho phép một số kích thước cố định, giới hạn số ảnh mỗi request hoặc không hỗ trợ một response format cụ thể. Vì vậy, ứng dụng cần chọn options dựa trên model/provider thực tế và kiểm tra kết quả trước khi lưu hoặc phân phối ảnh.

## 1. Các thành phần chính của API sinh ảnh

Spring AI cung cấp một abstraction riêng cho image generation:

| Thành phần | Vai trò |
| --- | --- |
| `ImageModel` | Abstraction thực hiện request sinh ảnh đến provider |
| `ImagePrompt` | Mang nội dung prompt và options của một lần sinh ảnh |
| `ImageOptions` | Hợp đồng chung cho các tùy chọn như model, số lượng, chiều rộng, chiều cao và response format |
| `OpenAiImageOptions` | Options chuyên biệt cho tích hợp OpenAI, có thể chứa thêm tham số riêng của API đó |
| `ImageResponse` | Response chứa các generation và thông tin liên quan |
| `Image` | Đại diện cho ảnh đầu ra, có thể chứa URL hoặc dữ liệu ảnh mã hóa tùy response format |

Luồng cơ bản:

```mermaid
flowchart TD
    A[Use case chọn cấu hình] --> B[Tạo ImageOptions]
    A --> C[Viết prompt mô tả ảnh]
    B --> D[ImagePrompt: prompt + options]
    C --> D
    D --> E[ImageModel.call]
    E --> F[Provider và model sinh ảnh]
    F --> G[ImageResponse]
    G --> H[Kiểm tra số lượng và dữ liệu ảnh]
    H --> I[Lưu trữ hoặc phân phối ảnh]
```

`ImageModel` thường được auto-configure khi ứng dụng thêm starter của provider và cấu hình credential hợp lệ. Nếu ứng dụng dùng nhiều provider hoặc model, nên tạo và inject đúng bean theo use case, chẳng hạn một image model dành cho ảnh sản phẩm và một model khác dành cho hình minh họa.

## 2. Tạo ImagePrompt với options riêng cho request

Với OpenAI integration, có thể tạo `OpenAiImageOptions` rồi truyền vào `ImagePrompt`. Ví dụ sau minh họa các tùy chọn thường gặp trong API hỗ trợ chúng:

```java
import org.springframework.ai.image.ImageOptions;
import org.springframework.ai.image.ImagePrompt;
import org.springframework.ai.image.ImageResponse;
import org.springframework.ai.openai.OpenAiImageOptions;

ImageOptions options = OpenAiImageOptions.builder()
        .withModel("dall-e-3")
        .withN(1)
        .withWidth(1024)
        .withHeight(1024)
        .withQuality("hd")
        .withResponseFormat("url")
        .build();

ImagePrompt imagePrompt = new ImagePrompt(
        "A clean editorial illustration of a small indoor herb garden, soft natural light",
        options
);

ImageResponse response = imageModel.call(imagePrompt);
```

Tên builder method và model ID có thể thay đổi theo phiên bản Spring AI/provider. Hãy kiểm tra API reference của đúng starter đang dùng. Ví dụ minh họa cách gắn options cho một lần gọi; nó không khẳng định mọi model OpenAI đều chấp nhận cùng số lượng, kích thước hoặc chất lượng.

Options được gắn vào `ImagePrompt`, do đó mỗi request có thể dùng một cấu hình riêng. Không cần thay đổi trạng thái cấu hình dùng chung của `ImageModel` trước mỗi request.

## 3. Chọn số lượng ảnh với n

Tùy chọn số lượng thường được biểu diễn bằng `n`: số ảnh mà ứng dụng yêu cầu provider tạo trong một request.

Ví dụ:

```java
ImageOptions options = OpenAiImageOptions.builder()
        .withN(3)
        .withWidth(1024)
        .withHeight(1024)
        .build();
```

Nếu provider/model hỗ trợ `n = 3`, response có thể chứa nhiều generation. Ứng dụng cần đọc danh sách kết quả thay vì chỉ lấy một ảnh đầu tiên:

```java
var images = response.getResults().stream()
        .map(generation -> generation.getOutput())
        .toList();

if (images.size() != 3) {
    // Ghi nhận số lượng thực tế và áp dụng chính sách của use case.
}
```

Không giả định `n` có cùng giới hạn ở mọi model. Một số model/API chỉ cho phép một ảnh mỗi request; một số khác cho phép nhiều ảnh nhưng có giới hạn trên. Cũng cần lưu ý rằng yêu cầu nhiều ảnh thường làm tăng chi phí và thời gian xử lý. Nếu cần số lượng lớn, có thể phải chia thành nhiều request theo giới hạn provider.

Khi chia request, hãy kiểm soát concurrency và ngân sách tổng. Không gửi đồng thời quá nhiều request chỉ để tạo đủ số ảnh vì điều đó có thể chạm rate limit hoặc quota.

## 4. Chọn kích thước bằng width và height

Kích thước ảnh thường được biểu diễn bằng chiều rộng (`width`) và chiều cao (`height`), tính theo pixel. Tỷ lệ giữa hai giá trị quyết định khung hình vuông, ngang hoặc dọc:

| Hướng ảnh | Ví dụ kích thước minh họa | Tình huống thường gặp |
| --- | --- | --- |
| Vuông | 1024 × 1024 | Ảnh sản phẩm, avatar, hình minh họa chung |
| Ngang | 1536 × 1024 | Banner, ảnh bìa, minh họa bài viết |
| Dọc | 1024 × 1536 | Poster, ảnh story, bìa tài liệu |

Các con số trên chỉ minh họa tỷ lệ và không phải danh sách kích thước được mọi model hỗ trợ. Provider có thể yêu cầu một tập kích thước cố định, giới hạn tổng pixel hoặc chỉ chấp nhận một vài tỷ lệ. Một số API dùng trường `size` dạng chuỗi thay vì hai trường `width` và `height`; provider integration sẽ ánh xạ theo hợp đồng riêng.

Ví dụ đặt kích thước vuông:

```java
ImageOptions options = OpenAiImageOptions.builder()
        .withWidth(1024)
        .withHeight(1024)
        .build();
```

Không nên tự truyền kích thước bất kỳ rồi kỳ vọng provider tự resize. Nếu kích thước yêu cầu không hợp lệ, API có thể từ chối request. Hãy kiểm tra model, chọn một kích thước được hỗ trợ và thực hiện resize/crop ở backend nếu giao diện cần kích thước khác.

Kích thước sinh ảnh cũng cần phù hợp nơi sử dụng. Thumbnail có thể được tạo từ ảnh gốc bằng pipeline xử lý ảnh; không nhất thiết yêu cầu model sinh nhiều phiên bản độ phân giải thấp nếu điều đó làm tăng chi phí.

## 5. Chọn chất lượng ảnh

Một số API cung cấp tùy chọn chất lượng như `standard` hoặc `hd`, hoặc các mức chất lượng khác tùy model. Chất lượng có thể ảnh hưởng độ chi tiết, thời gian sinh và chi phí.

Ví dụ với một API có hỗ trợ giá trị `hd`:

```java
ImageOptions options = OpenAiImageOptions.builder()
        .withQuality("hd")
        .build();
```

Không coi `hd` là một giá trị chuẩn chung. Provider khác có thể dùng các mức như `low`, `medium`, `high`, hoặc không có tham số quality. Ngay cả trong cùng một provider, các model khác nhau có thể hỗ trợ tập giá trị khác nhau.

Chọn chất lượng theo mục đích:

- **Bản xem trước:** ưu tiên thời gian và chi phí; dùng mức thấp hoặc mặc định nếu model hỗ trợ.
- **Ảnh sản phẩm hoặc nội dung xuất bản:** đánh giá mức chi tiết cần thiết và chọn chất lượng phù hợp.
- **Ảnh có chữ nhỏ hoặc chi tiết quan trọng:** kiểm tra khả năng đọc và độ rõ; quality cao không bảo đảm chữ được tạo chính xác.
- **Sinh nhiều biến thể:** có thể dùng mức tiết kiệm để chọn ý tưởng trước, sau đó sinh lại bản cuối với chất lượng cao hơn nếu provider hỗ trợ.

Chất lượng ảnh do model tạo không giống độ phân giải. Một ảnh có nhiều pixel chưa chắc có chi tiết chính xác hoặc nội dung đúng. Cần đánh giá bằng tiêu chí của sản phẩm, không chỉ dựa trên nhãn quality.

## 6. Phân biệt response format và định dạng file ảnh

Từ “định dạng” có thể chỉ hai lớp khác nhau:

1. **Response format:** cách API trả dữ liệu ảnh về cho ứng dụng, ví dụ URL hoặc chuỗi Base64/JSON.
2. **Image file format:** định dạng mã hóa thực tế của file ảnh, ví dụ PNG, JPEG hoặc WebP.

Trong một số API OpenAI, `response_format` có thể nhận `url` hoặc `b64_json`:

```java
ImageOptions urlOptions = OpenAiImageOptions.builder()
        .withResponseFormat("url")
        .build();

ImageOptions base64Options = OpenAiImageOptions.builder()
        .withResponseFormat("b64_json")
        .build();
```

Đây là lựa chọn cách nhận ảnh trong response, không tự động có nghĩa là chọn PNG hay JPEG. Định dạng file thực tế phụ thuộc model và API. Một số model/provider có trường hoặc endpoint riêng để chọn encoding; một số không cho phép tùy chỉnh.

### Nhận ảnh qua URL

Khi response chứa URL, ứng dụng có thể tải ảnh về storage do mình quản lý. URL do provider trả về có thể chỉ tồn tại trong thời gian giới hạn. Không nên dùng URL tạm thời làm đường dẫn lưu trữ lâu dài hoặc trả nó cho người dùng nếu ứng dụng cần kiểm soát quyền truy cập.

Quy trình thường dùng:

1. Đọc URL từ `Image`.
2. Kiểm tra host theo provider và chính sách cho phép.
3. Tải dữ liệu trong thời gian giới hạn, kiểm tra HTTP status và kích thước.
4. Xác minh nội dung thực tế là ảnh hợp lệ.
5. Lưu vào object storage hoặc kho file của ứng dụng.
6. Phân phối qua URL do ứng dụng quản lý, có quyền truy cập hoặc thời hạn phù hợp.

Không tải URL tùy ý do người dùng cung cấp trong cùng luồng này. Nếu backend tải URL, cần allowlist host và bảo vệ SSRF.

### Nhận ảnh dưới dạng Base64

Với `b64_json`, response có thể chứa dữ liệu Base64. Ứng dụng giải mã thành byte rồi xác thực trước khi lưu:

```java
import java.util.Base64;

var generatedImage = response.getResult().getOutput();
String encoded = generatedImage.getB64Json();

byte[] imageBytes = Base64.getDecoder().decode(encoded);
// Kiểm tra kích thước và chữ ký file trước khi lưu imageBytes.
```

Base64 làm tăng kích thước payload so với byte gốc và có thể làm response JSON rất lớn. Tránh ghi Base64 vào log hoặc giữ nhiều bản sao trong bộ nhớ. Nếu ứng dụng chỉ cần lưu ảnh, hãy giải mã và chuyển trực tiếp vào storage sau khi kiểm tra.

## 7. Đọc các ảnh được sinh trong ImageResponse

`ImageResponse` có thể chứa nhiều generation. Mỗi generation cung cấp output `Image`:

```java
import org.springframework.ai.image.Image;
import org.springframework.ai.image.ImageResponse;
import java.util.List;

ImageResponse response = imageModel.call(imagePrompt);

List<Image> generatedImages = response.getResults().stream()
        .map(generation -> generation.getOutput())
        .toList();

for (Image image : generatedImages) {
    String url = image.getUrl();
    String base64 = image.getB64Json();
    // Tùy response format, thường chỉ một trong hai trường có dữ liệu.
}
```

Nếu use case chỉ yêu cầu một ảnh, có thể đọc generation đầu tiên sau khi kiểm tra danh sách không rỗng. Nếu yêu cầu nhiều ảnh, kiểm tra số lượng thực tế và xử lý trường hợp ít hơn dự kiến.

Một số provider có thể trả prompt đã được điều chỉnh hoặc metadata khác. Nếu API cung cấp revised prompt, có thể lưu để phục vụ truy vết, nhưng không nên coi đó là bằng chứng ảnh tuân thủ đầy đủ yêu cầu.

## 8. Tổ chức options theo use case

Ứng dụng thường có nhiều nhu cầu sinh ảnh. Không nên rải các giá trị model, kích thước và quality tùy ý trong controller. Có thể định nghĩa chính sách theo use case:

| Use case | Số lượng | Kích thước | Chất lượng | Response format |
| --- | --- | --- | --- | --- |
| Thumbnail xem trước | Ít ảnh | Kích thước nhỏ được hỗ trợ | Tiết kiệm hoặc mặc định | URL hoặc Base64 tùy pipeline |
| Ảnh sản phẩm | Một hoặc vài ảnh | Theo khung hình catalog | Mức đã kiểm tra chất lượng | Thường lưu về storage của ứng dụng |
| Banner bài viết | Một ảnh | Khung ngang được hỗ trợ | Mức phù hợp nội dung xuất bản | URL hoặc Base64 tùy provider |
| Nhiều ý tưởng sáng tạo | Nhiều biến thể nếu API cho phép | Cùng tỷ lệ để so sánh | Có thể ưu tiên tốc độ/chi phí | Tùy pipeline review |

Có thể viết factory tạo options theo loại tác vụ. Giá trị model và các giới hạn phải được quản lý trong cấu hình có kiểm soát, không nhận trực tiếp từ request bên ngoài.

```java
ImageOptions optionsForPreview() {
    return OpenAiImageOptions.builder()
            .withModel("dall-e-3")
            .withN(1)
            .withWidth(1024)
            .withHeight(1024)
            .withQuality("standard")
            .withResponseFormat("url")
            .build();
}
```

Đây là cấu hình minh họa cho một model/API có hỗ trợ các giá trị trên. Hãy kiểm tra model thực tế và điều chỉnh theo capability của phiên bản provider. Nếu model không hỗ trợ `n`, `quality` hoặc `response_format` đã chọn, factory phải chọn cấu hình thay thế được kiểm thử hoặc từ chối use case.

## 9. Giới hạn theo provider và model

Không có một bộ quy tắc chung áp dụng cho mọi image model. Trước khi triển khai, cần lập capability matrix cho từng đích:

| Thuộc tính | Câu hỏi cần xác minh |
| --- | --- |
| Số lượng (`n`) | Có hỗ trợ nhiều ảnh không? Giá trị tối đa là bao nhiêu? Có model chỉ nhận một ảnh mỗi request không? |
| Kích thước | Chấp nhận width/height tùy ý hay chỉ các cặp size cố định? Có giới hạn tỷ lệ hoặc tổng pixel không? |
| Chất lượng | Có trường quality không? Những giá trị nào được chấp nhận? Có ảnh hưởng giá và thời gian không? |
| Response format | Trả URL, Base64 hay cả hai? URL tồn tại bao lâu? Có giới hạn payload không? |
| File encoding | Định dạng ảnh đầu ra thực tế là gì? Có tùy chọn chọn PNG/JPEG/WebP không? |
| Prompt | Có giới hạn độ dài, hỗ trợ negative prompt, style hoặc tham số riêng nào không? |
| Vận hành | Rate limit, quota, vùng xử lý, thời gian timeout và chính sách lưu dữ liệu là gì? |

Capability matrix nên được kiểm tra lại khi đổi model ID, deployment, provider hoặc phiên bản starter. Việc code biên dịch thành công không chứng minh API đích hỗ trợ mọi options.

## 10. Kiểm tra và lưu trữ ảnh đầu ra

Ảnh do model tạo vẫn là dữ liệu cần kiểm tra. Trước khi sử dụng, backend nên:

- Kiểm tra response có generation và output không rỗng.
- Xác nhận số lượng ảnh thực tế phù hợp với use case.
- Kiểm tra URL hoặc Base64 theo response format đã chọn.
- Xác minh byte thực tế, MIME type, kích thước file và định dạng ảnh.
- Giới hạn kích thước file và xử lý lỗi giải mã.
- Quét nội dung hoặc áp dụng moderation nếu quy trình sản phẩm yêu cầu.
- Kiểm tra quyền sử dụng và điều kiện lưu/phân phối theo chính sách của tổ chức.
- Lưu metadata như model, options, prompt version và thời điểm sinh để truy vết.

Không nên đặt tên file chỉ dựa trên prompt hoặc tin URL provider là một tài nguyên vĩnh viễn. Dùng ID do ứng dụng tạo, lưu ảnh vào storage được quản lý và phân phối bằng quyền truy cập phù hợp.

## 11. Ảnh hưởng đến chi phí và hiệu năng

Số lượng, kích thước và quality thường ảnh hưởng trực tiếp đến tài nguyên sử dụng:

- Tăng `n` có thể làm tăng số ảnh được tính phí và tổng thời gian chờ.
- Kích thước lớn hoặc độ chi tiết cao có thể có mức giá cao hơn.
- Chất lượng cao có thể tăng thời gian sinh hoặc chi phí theo chính sách provider.
- Base64 làm tăng kích thước response truyền qua mạng và bộ nhớ cần dùng.
- Nhiều request đồng thời có thể làm tăng rate limit, timeout và áp lực lên storage.

Đặt ngân sách theo user/tenant, giới hạn số lượng và kích thước, timeout, concurrency và quota. Ghi nhận usage/chi phí theo thông tin provider trả về; nếu provider không cung cấp usage chi tiết, dùng dữ liệu billing chính thức để đối soát thay vì tự suy ra con số chính xác từ số ảnh.

## 12. Xử lý lỗi cấu hình

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Provider từ chối `n` | Model không hỗ trợ số lượng yêu cầu | Giảm số lượng hoặc chọn model hỗ trợ; không retry cùng request không hợp lệ |
| Kích thước không hợp lệ | Width/height hoặc size không nằm trong tập được hỗ trợ | Chọn cặp kích thước hợp lệ theo tài liệu model |
| Quality bị từ chối | Giá trị quality không được model hỗ trợ | Bỏ tùy chọn hoặc dùng giá trị hợp lệ |
| Response thiếu URL | Đã chọn Base64 hoặc provider trả format khác | Đọc trường tương ứng và kiểm tra response format thực tế |
| Base64 không giải mã được | Response bị lỗi, bị cắt hoặc dữ liệu không phải Base64 hợp lệ | Đánh dấu response lỗi và không lưu file |
| URL hết hạn | URL chỉ có thời gian sống ngắn | Tải và lưu vào storage của ứng dụng ngay sau khi nhận |
| Ảnh không phải định dạng mong đợi | Provider/model trả encoding khác hoặc metadata không chính xác | Kiểm tra nội dung byte và chuyển đổi bằng thư viện ảnh nếu cần |

Phân biệt lỗi cấu hình với lỗi tạm thời. Model không hỗ trợ một kích thước hoặc quality là lỗi request; retry không thay đổi options sẽ tiếp tục thất bại. Với timeout hoặc lỗi mạng tạm thời, có thể retry có giới hạn, nhưng cần tính đến chi phí sinh ảnh có thể đã phát sinh ở provider.

## 13. Kiểm thử options sinh ảnh

Unit test có thể kiểm tra factory tạo đúng options theo use case và service xử lý `ImageResponse` đúng cách. Không cần gọi provider thật cho mọi trường hợp.

Các trường hợp nên kiểm tra:

1. `n` được giới hạn theo capability và chính sách ứng dụng.
2. Width/height chỉ nhận cặp kích thước được phép.
3. Quality và response format được chọn theo model.
4. Response có một ảnh hoặc nhiều ảnh được đọc đúng.
5. Response URL và Base64 được xử lý theo hai nhánh riêng.
6. URL hết hạn, Base64 lỗi, output rỗng và định dạng file không hợp lệ được phát hiện.
7. Provider từ chối options không được retry vô hạn.
8. Chi phí và concurrency nằm trong ngân sách.

Integration test với provider thật cần dùng credential dành cho môi trường kiểm thử, model đã xác nhận hỗ trợ và giới hạn số ảnh để kiểm soát chi phí. Nên đánh giá chất lượng hình ảnh bằng bộ tiêu chí phù hợp với use case, không chỉ kiểm tra request trả về thành công.

## 14. Tự kiểm tra

1. `ImagePrompt` kết hợp những thành phần nào trong một lần sinh ảnh?
2. Tùy chọn `n` có ý nghĩa gì và vì sao không thể giả định mọi model đều hỗ trợ cùng giới hạn?
3. Width/height ảnh hưởng tỷ lệ và giới hạn request như thế nào?
4. Vì sao quality không đồng nghĩa với độ phân giải?
5. Phân biệt `response_format` URL/Base64 với định dạng file PNG/JPEG/WebP.
6. Khi provider trả URL tạm thời, ứng dụng nên xử lý ra sao để lưu trữ lâu dài?
7. Những kiểm tra nào cần thực hiện trước khi phân phối ảnh do model sinh ra?

Các tùy chọn số lượng, kích thước, chất lượng và định dạng giúp điều chỉnh kết quả sinh ảnh theo nhu cầu sản phẩm. Hãy gắn options vào từng `ImagePrompt`, xác minh capability của model/provider, kiểm tra `ImageResponse` và lưu ảnh trong storage do ứng dụng quản lý. Không giả định một tùy chọn được hỗ trợ giống nhau trên mọi model.
