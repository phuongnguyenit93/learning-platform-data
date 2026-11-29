# ImagePrompt và cách diễn đạt yêu cầu hình ảnh

Kết quả sinh ảnh phụ thuộc nhiều vào cách mô tả nội dung cần tạo. Một yêu cầu như “tạo ảnh sản phẩm đẹp” để lại quá nhiều quyết định cho mô hình: sản phẩm nằm ở đâu, góc nhìn nào, nền ra sao, ánh sáng thế nào, phong cách gì và ảnh sẽ dùng ở đâu. Một ImagePrompt tốt mô tả rõ chủ thể, hành động hoặc trạng thái, bối cảnh, bố cục, phong cách, ánh sáng, màu sắc và các giới hạn quan trọng. Khi các yếu tố này nhất quán, mô hình có nhiều căn cứ hơn để tạo hình ảnh gần với mục tiêu của ứng dụng.

Trong Spring AI, ImagePrompt đóng gói chỉ dẫn văn bản và tùy chọn của một yêu cầu sinh ảnh. Ứng dụng gửi nó đến ImageModel và nhận ImageResponse. Đây là API chuyên cho tác vụ tạo ảnh; Prompt của ChatModel dùng cho hội thoại văn bản hoặc đa phương thức và không thay thế ImagePrompt khi gọi image generation model.

## 1. ImagePrompt nằm ở đâu trong Spring AI?

Spring AI cung cấp một abstraction riêng cho mô hình sinh ảnh:

- ImageModel: interface thực hiện lời gọi sinh ảnh.
- ImagePrompt: request chứa các chỉ dẫn hình ảnh và tùy chọn.
- ImageMessage: một đoạn chỉ dẫn văn bản, có thể có trọng số nếu model hỗ trợ.
- ImageOptions: các tùy chọn chung như model, số ảnh, chiều rộng, chiều cao và định dạng phản hồi.
- ImageResponse: phản hồi có thể chứa nhiều kết quả ảnh và metadata.
- ImageGeneration: một kết quả sinh ảnh cụ thể.
- Image: dữ liệu ảnh đầu ra, thường có URL hoặc chuỗi Base64 tùy provider và response format.

~~~mermaid
flowchart TD
    A["Mô tả yêu cầu hình ảnh"] --> B["ImagePrompt"]
    C["ImageOptions"] --> B
    B --> D["ImageModel.call"]
    D --> E["Provider / image generation model"]
    E --> F["ImageResponse"]
    F --> G["ImageGeneration"]
    G --> H["Image: URL hoặc Base64"]
    F --> I["Response metadata"]
~~~

Trong Spring AI 1.1.x, ImageModel có phương thức call(ImagePrompt) trả về ImageResponse. ImagePrompt có thể được tạo từ một chuỗi chỉ dẫn, một ImageMessage, hoặc danh sách ImageMessage, kèm ImageOptions nếu cần. Chi tiết API và tên builder có thể thay đổi giữa các phiên bản Spring AI; ví dụ mã trong bài ưu tiên dạng API phổ biến của dòng 1.x và ghi chú nơi có khác biệt.

## 2. Một yêu cầu hình ảnh tốt cần trả lời điều gì?

Trước khi viết prompt, hãy xác định ảnh được dùng để làm gì và người xem cần nhìn thấy điều gì. Có thể chia yêu cầu thành các thành phần:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Chủ thể (subject) | Đối tượng chính là gì? | Một chiếc bình giữ nhiệt bằng thép không gỉ |
| Đặc điểm nhận dạng | Chi tiết nào phải xuất hiện chính xác? | Thân màu xanh navy, nắp đen, quai xách nhỏ |
| Hành động/trạng thái | Chủ thể đang làm gì hoặc ở trạng thái nào? | Đặt đứng trên mặt bàn, hơi nước nhẹ phía trên |
| Bối cảnh (setting) | Ảnh diễn ra ở đâu? | Bàn gỗ sáng trong căn bếp tối giản |
| Bố cục (composition) | Chủ thể nằm ở đâu, chiếm bao nhiêu khung hình? | Sản phẩm ở một phần ba bên phải, chừa khoảng trống bên trái |
| Góc nhìn (viewpoint) | Máy ảnh nhìn từ đâu? | Góc ba phần tư ngang tầm mắt |
| Ánh sáng (lighting) | Ánh sáng đến từ đâu và có đặc tính gì? | Ánh sáng cửa sổ mềm từ bên trái |
| Màu sắc (palette) | Tông màu chính là gì? | Xanh navy, kem và gỗ sáng |
| Phong cách (style/medium) | Hình ảnh trông như thế nào? | Ảnh quảng cáo sản phẩm chân thực, phong cách studio |
| Mục đích sử dụng | Ảnh sẽ xuất hiện ở đâu? | Banner trang chủ thương mại điện tử |
| Ràng buộc | Điều gì cần tránh hoặc phải giữ? | Không có người, không watermark, không thêm logo giả |

Không phải prompt nào cũng cần đủ mọi mục. Ảnh minh họa ý tưởng có thể chỉ cần chủ thể, bối cảnh và phong cách. Ảnh sản phẩm hoặc banner quảng cáo thường cần thêm bố cục, tỷ lệ khung hình, màu thương hiệu và khoảng trống cho nội dung giao diện.

## 3. Công thức diễn đạt prompt theo thứ tự

Một cấu trúc dễ dùng là:

1. **Chủ thể chính:** nêu đối tượng cụ thể, tránh danh từ quá chung.
2. **Đặc điểm quan trọng:** chất liệu, hình dáng, màu sắc, số lượng và chi tiết nhận dạng.
3. **Hành động hoặc trạng thái:** mô tả chủ thể đang làm gì.
4. **Bối cảnh:** mô tả môi trường và các vật thể phụ cần có.
5. **Bố cục và góc nhìn:** xác định vị trí chủ thể, khoảng trống, cỡ cảnh và góc camera.
6. **Phong cách và chất liệu hình ảnh:** ảnh chụp, minh họa vector, tranh màu nước, 3D render hoặc phong cách khác.
7. **Ánh sáng và màu sắc:** hướng sáng, độ tương phản và bảng màu.
8. **Mục đích và ràng buộc:** tỷ lệ khung hình, nơi sử dụng và các yếu tố cần tránh.

Ví dụ mẫu:

~~~text
Tạo một [loại hình ảnh] về [chủ thể và đặc điểm].
Chủ thể đang [hành động/trạng thái] trong [bối cảnh].
Bố cục: [vị trí chủ thể, góc nhìn, khoảng trống].
Phong cách: [medium/style].
Ánh sáng: [nguồn sáng, độ mềm, hướng sáng].
Bảng màu: [các màu chủ đạo].
Mục đích sử dụng: [banner, ảnh sản phẩm, minh họa bài viết...].
Ràng buộc: [chi tiết bắt buộc và yếu tố cần tránh].
~~~

Thứ tự này giúp mô hình nhận diện thông tin quan trọng trước, sau đó mới xử lý phong cách và chi tiết phụ. Không nên thêm nhiều tính từ đồng nghĩa nếu chúng không làm rõ kết quả cần tạo.

## 4. Chuyển yêu cầu mơ hồ thành mô tả cụ thể

So sánh hai cách viết:

**Mơ hồ**

~~~text
Tạo ảnh một chiếc đồng hồ đẹp, hiện đại và sang trọng.
~~~

**Cụ thể hơn**

~~~text
Tạo ảnh quảng cáo sản phẩm cho một chiếc đồng hồ đeo tay tối giản.
Mặt đồng hồ tròn màu trắng ngà, vỏ thép bạc mảnh, dây da nâu sẫm,
ba kim thanh mảnh và không có chữ số lớn.
Đồng hồ được đặt nghiêng nhẹ trên khối đá màu kem.
Chụp cận cảnh ở góc ba phần tư, sản phẩm nằm giữa khung hình.
Ánh sáng studio mềm từ phía trên bên trái, bóng đổ nhẹ.
Phong cách ảnh sản phẩm cao cấp, chân thực, bảng màu kem và nâu.
Nền sạch, không có người, không watermark, không thêm chữ.
~~~

Phiên bản thứ hai giúp mô hình biết chính xác đối tượng, chất liệu, góc nhìn, ánh sáng và các yếu tố không mong muốn. Tuy vậy, prompt chi tiết không bảo đảm mọi đặc điểm sẽ được tái hiện chính xác tuyệt đối; cần xem và đánh giá ảnh đầu ra.

## 5. Ví dụ theo mục đích sử dụng

### 5.1. Ảnh sản phẩm cho cửa hàng trực tuyến

~~~text
Ảnh chụp sản phẩm cho trang thương mại điện tử: một chiếc loa Bluetooth
hình trụ nhỏ, vỏ vải màu xám than, hai đầu bo tròn và dây đeo ngắn màu đen.
Đặt loa đứng trên mặt bàn trắng mờ, nền studio xám rất nhạt.
Góc chụp ba phần tư ngang tầm mắt, toàn bộ sản phẩm nằm trong khung hình.
Ánh sáng tản đều, bóng đổ mềm ở dưới sản phẩm.
Phong cách ảnh catalog chân thực, sạch, không có đạo cụ gây chú ý.
Không thêm nhãn hiệu, chữ, watermark hoặc phụ kiện không được mô tả.
~~~

### 5.2. Banner trang chủ

~~~text
Tạo banner ngang cho cửa hàng bán đồ dùng ngoài trời.
Chủ thể là một chiếc ba lô trekking màu xanh rêu đặt trên tảng đá
ở tiền cảnh; phía sau là dãy núi mờ trong buổi sáng sớm.
Đặt ba lô ở một phần ba bên phải, chừa vùng trời và nền tối giản
ở nửa bên trái để giao diện có thể đặt tiêu đề.
Ánh sáng bình minh ấm, sương nhẹ, phong cách ảnh quảng cáo du lịch chân thực.
Bảng màu xanh rêu, xanh xám và vàng nhạt.
Không hiển thị chữ, logo hoặc watermark.
~~~

### 5.3. Minh họa bài viết kỹ thuật

~~~text
Minh họa biên tập về kiến trúc ứng dụng AI.
Một kỹ sư đang quan sát sơ đồ các khối dịch vụ trừu tượng trên màn hình,
không có chữ đọc được trong sơ đồ.
Bố cục phẳng, các khối có khoảng cách rõ ràng, đường nối đơn giản.
Phong cách vector editorial hiện đại, hình học gọn, ít chi tiết.
Bảng màu xanh lam, tím nhạt và nền trắng.
Tỷ lệ ngang, phù hợp làm ảnh đầu bài viết.
Không dùng logo thương hiệu hoặc watermark.
~~~

### 5.4. Ảnh phong cách đời sống

~~~text
Ảnh phong cách đời sống về một người đang đọc sách bên cửa sổ
trong quán cà phê yên tĩnh vào buổi sáng.
Khung hình trung cảnh, nhân vật nhìn nghiêng, gương mặt không chiếm
toàn bộ ảnh; bàn gỗ và tách cà phê xuất hiện nhẹ ở tiền cảnh.
Ánh sáng tự nhiên dịu từ cửa sổ, tông màu ấm và độ tương phản thấp.
Phong cách ảnh tài liệu đời thường, tự nhiên, không tạo dáng quá mức.
Không có chữ hoặc watermark.
~~~

## 6. Diễn đạt bố cục, góc nhìn và khoảng trống

Những từ như “đẹp”, “cân đối” hoặc “chuyên nghiệp” thường chưa đủ để điều khiển bố cục. Hãy dùng mô tả không gian cụ thể:

- **Vị trí:** ở giữa, lệch trái, một phần ba bên phải, gần mép dưới.
- **Cỡ cảnh:** toàn cảnh, trung cảnh, cận cảnh, macro.
- **Góc nhìn:** ngang tầm mắt, từ trên xuống, góc thấp, góc ba phần tư.
- **Khoảng trống:** vùng nền trống bên trái để đặt tiêu đề; khoảng thở phía trên chủ thể.
- **Quan hệ kích thước:** chủ thể chiếm khoảng một nửa chiều cao khung hình; đạo cụ nhỏ hơn và ở hậu cảnh.
- **Chiều sâu:** tiền cảnh rõ, hậu cảnh mờ nhẹ; các lớp không gian tách biệt.

Ví dụ, thay vì “đặt sản phẩm đẹp trên nền”, hãy viết:

~~~text
Sản phẩm nằm ở nửa phải khung hình, chiếm khoảng 45% chiều rộng.
Giữ nửa trái đơn giản với nền sáng và khoảng trống đủ lớn cho tiêu đề.
Góc chụp ba phần tư từ hơi cao xuống; sản phẩm sắc nét, hậu cảnh mờ nhẹ.
~~~

Tỷ lệ khung hình và kích thước pixel thường được cấu hình bằng ImageOptions, không chỉ bằng câu chữ. Prompt mô tả bố cục mong muốn; options xác định kích thước đầu ra mà provider hỗ trợ.

## 7. Mô tả phong cách, ánh sáng và màu sắc

Phong cách nên được diễn đạt bằng một hướng thẩm mỹ chính, tránh trộn các phong cách đối lập trong cùng một yêu cầu.

| Nhóm | Ví dụ từ khóa | Khi dùng |
|---|---|---|
| Ảnh chụp | product photography, editorial photography, documentary | Sản phẩm, đời sống, con người |
| Minh họa | flat vector, editorial illustration, line art | Bài viết, infographic nền, tài liệu |
| Hội họa | watercolor, oil painting, gouache | Tranh minh họa và nội dung nghệ thuật |
| 3D | clay render, low-poly 3D, photorealistic 3D render | Hình khối, biểu tượng và cảnh giả lập |
| Ánh sáng | softbox, rim light, golden hour, diffused daylight | Kiểm soát độ mềm và hướng sáng |
| Màu sắc | muted earth tones, pastel palette, monochrome | Giữ tính nhất quán của bộ ảnh |

Một prompt có thể dùng thuật ngữ tiếng Anh nếu model hoặc provider phản hồi tốt hơn với thuật ngữ đó. Tuy nhiên, không có quy tắc rằng mọi model đều hiểu tiếng Anh tốt hơn tiếng Việt. Hãy thử với model thực tế và giữ ngôn ngữ ổn định trong cùng một bộ đánh giá.

## 8. Viết ràng buộc và negative prompt

Ràng buộc nên nêu điều cần giữ hoặc điều cần tránh bằng ngôn ngữ rõ ràng:

- “Chỉ có một sản phẩm trong khung hình.”
- “Không thêm người hoặc vật thể phụ.”
- “Không có chữ, watermark hoặc logo giả.”
- “Giữ nền trơn, không có họa tiết.”
- “Không cắt mất phần đỉnh hoặc chân sản phẩm.”

Một số model hỗ trợ negative prompt riêng; một số model khác chỉ nhận một chuỗi chỉ dẫn tổng thể. Vì vậy, không nên mặc định rằng mọi provider đều có trường negativePrompt.

Spring AI có ImageMessage với text và weight. Với model hỗ trợ trọng số, có thể truyền các chỉ dẫn tích cực hoặc tiêu cực bằng những message có weight khác nhau:

~~~java
import java.util.List;

import org.springframework.ai.image.ImageMessage;
import org.springframework.ai.image.ImagePrompt;

ImagePrompt prompt = new ImagePrompt(List.of(
    new ImageMessage(
        "A clean studio product photo of a navy blue insulated bottle",
        1.0f),
    new ImageMessage(
        "blurry, watermark, extra objects, cropped product",
        -0.5f)
));
~~~

Đoạn mã trên minh họa cơ chế weight ở cấp ImageMessage; ý nghĩa và mức hỗ trợ phụ thuộc model. Một provider có thể bỏ qua trọng số hoặc không hỗ trợ cách diễn đạt negative theo dạng này. Với provider chỉ nhận một prompt string, hãy diễn đạt ràng buộc trực tiếp trong mô tả và kiểm tra tài liệu của model.

Không nên đưa một danh sách quá dài các yếu tố “không được có”. Hãy ưu tiên một vài lỗi quan trọng nhất; các ràng buộc ít liên quan có thể làm prompt khó hiểu hoặc xung đột với mục tiêu chính.

## 9. Tạo ImagePrompt trong Spring AI

Với Maven, thêm starter của provider và quản lý phiên bản bằng Spring AI BOM tương thích với Spring Boot của dự án. Ví dụ dùng OpenAI:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
~~~

API key nên được cấu hình qua biến môi trường hoặc secret manager như phần tiếp theo. Khi provider starter được cấu hình, Spring Boot có thể tự tạo bean ImageModel. Service chỉ cần inject interface này:

~~~java
package com.example.ai.image;

import org.springframework.ai.image.ImageModel;
import org.springframework.ai.image.ImagePrompt;
import org.springframework.ai.image.ImageResponse;
import org.springframework.stereotype.Service;

@Service
public class ProductImageService {

    private final ImageModel imageModel;

    public ProductImageService(ImageModel imageModel) {
        this.imageModel = imageModel;
    }

    public ImageResponse generateProductImage(String description) {
        ImagePrompt prompt = new ImagePrompt(description);
        return imageModel.call(prompt);
    }
}
~~~

ImagePrompt(String instructions) là cách đơn giản để gửi một mô tả văn bản. Khi cần tùy chọn kích thước, số lượng ảnh hoặc model cụ thể, truyền thêm ImageOptions vào constructor.

Ví dụ với tùy chọn riêng của OpenAI trong Spring AI 1.1.x:

~~~java
import org.springframework.ai.image.ImagePrompt;
import org.springframework.ai.image.ImageResponse;
import org.springframework.ai.openai.OpenAiImageOptions;

ImagePrompt prompt = new ImagePrompt(
    """
    Studio product photo of a small ceramic coffee cup,
    matte ivory glaze, warm morning light, neutral beige background.
    Centered composition, clean catalog photography.
    """,
    OpenAiImageOptions.builder()
        .quality("hd")
        .N(1)
        .width(1024)
        .height(1024)
        .build()
);

ImageResponse response = imageModel.call(prompt);
~~~

Trong dòng Spring AI 1.1.x, builder của một số options provider dùng tên phương thức N(1); API 2.x có thể dùng n(1) và các thuộc tính khác. Hãy đối chiếu phiên bản starter/BOM đang sử dụng. Các giá trị quality, width, height, số ảnh và model được hỗ trợ khác nhau giữa provider và model; ví dụ trên không phải cấu hình dùng chung cho mọi image model. Riêng quality hd trong ví dụ chỉ hợp lệ với những model/provider có hỗ trợ mức chất lượng đó.

## 10. Cấu hình provider và ImageOptions

Với OpenAI starter, API key nên được lấy từ biến môi trường hoặc secret manager. Ví dụ cấu hình:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      image:
        options:
          model: ${OPENAI_IMAGE_MODEL}
          n: 1
~~~

Artifact starter và property prefix có thể thay đổi giữa các phiên bản Spring AI. Dòng 1.0/1.1 dùng OpenAI starter với nhóm property spring.ai.openai.image; dòng mới hơn có thêm cấu hình chọn model image ở cấp cao hơn để hỗ trợ nhiều model. Hãy dùng dependency management và hướng dẫn đúng phiên bản.

Các options phổ biến:

| Option | Ý nghĩa | Lưu ý |
|---|---|---|
| model | Model sinh ảnh | Model phải được provider hỗ trợ và có quyền sử dụng |
| n | Số ảnh muốn sinh | Có giới hạn theo model; một số model chỉ hỗ trợ một ảnh mỗi request |
| width, height | Kích thước ảnh theo pixel | Kích thước hợp lệ phụ thuộc model |
| responseFormat | Cách nhận kết quả, ví dụ URL hoặc Base64 | Không phải provider nào cũng hỗ trợ cùng định dạng |
| quality | Chất lượng hoặc mức chi tiết | Thường là option riêng của provider/model |
| style | Phong cách do provider định nghĩa | Không phải tên phong cách tự do; cần dùng giá trị hợp lệ |

ImageOptions chứa các thuộc tính chung có tính di động giữa provider. Các implementation cụ thể như OpenAiImageOptions hoặc StabilityAiImageOptions bổ sung option riêng. Nếu dùng option đặc thù, service sẽ phụ thuộc vào provider nhiều hơn và việc chuyển provider có thể cần điều chỉnh code.

## 11. Đọc ImageResponse và lấy ảnh đầu ra

ImageResponse có thể chứa nhiều ImageGeneration. getResult() lấy kết quả đầu tiên; getResults() trả danh sách kết quả. Mỗi ImageGeneration chứa một Image và metadata riêng.

~~~java
import java.util.List;

import org.springframework.ai.image.Image;
import org.springframework.ai.image.ImageGeneration;
import org.springframework.ai.image.ImageResponse;

ImageResponse response = imageModel.call(prompt);

if (response == null || response.getResults().isEmpty()) {
    throw new IllegalStateException("Image model returned no images");
}

List<Image> images = response.getResults().stream()
    .map(ImageGeneration::getOutput)
    .toList();

for (Image image : images) {
    String url = image.getUrl();
    String base64 = image.getB64Json();
    // Chọn cách lưu hoặc phân phối ảnh theo response format.
}
~~~

getUrl() hoặc getB64Json() có thể null tùy response format và provider. Kiểm tra trường thực sự có mặt trước khi sử dụng. Nếu provider trả URL tạm thời, cần tải và lưu ảnh vào storage do ứng dụng quản lý trước khi URL hết hạn. Nếu trả Base64, giải mã an toàn, kiểm tra kích thước và MIME type trước khi ghi file.

Không nên trả thẳng Base64 rất lớn trong JSON API nếu client có thể nhận ảnh qua URL có kiểm soát. Với ảnh nhạy cảm hoặc cần quyền truy cập, dùng storage private và URL có chữ ký/thời hạn phù hợp thay vì URL công khai không giới hạn.

## 12. Cách cải tiến prompt theo vòng lặp

Prompt đầu tiên hiếm khi đạt chính xác mọi yêu cầu. Hãy đánh giá ảnh theo tiêu chí đã xác định và sửa một nhóm yếu tố mỗi lần:

1. **Kiểm tra chủ thể:** có đúng đối tượng, số lượng và đặc điểm nhận dạng không?
2. **Kiểm tra bố cục:** chủ thể có đúng vị trí, kích thước và khoảng trống không?
3. **Kiểm tra phong cách:** ảnh có đúng loại hình ảnh và mục đích sử dụng không?
4. **Kiểm tra ánh sáng/màu sắc:** có gần với bảng màu và cảm giác mong muốn không?
5. **Kiểm tra ràng buộc:** có xuất hiện chữ giả, watermark, vật thể thừa hoặc chi tiết sai không?
6. **Sửa prompt:** thêm mô tả cụ thể cho lỗi quan trọng nhất và chạy lại.

Ví dụ:

| Lần thử | Quan sát | Điều chỉnh |
|---|---|---|
| 1 | Sản phẩm đúng nhưng nằm giữa ảnh | Nêu rõ “đặt ở một phần ba bên phải” |
| 2 | Vị trí đúng nhưng nền quá rối | Giảm số đạo cụ và mô tả nền trơn |
| 3 | Nền phù hợp nhưng ánh sáng quá gắt | Yêu cầu ánh sáng tản mềm và bóng đổ nhẹ |

Không nên thay đồng thời chủ thể, phong cách, góc nhìn, màu sắc và options vì khó biết thay đổi nào cải thiện kết quả. Nếu provider hỗ trợ seed, có thể dùng nó để so sánh biến thể trong cùng điều kiện; seed không phải tùy chọn portable của mọi ImageModel và không bảo đảm tái tạo tuyệt đối giữa các phiên bản model.

## 13. Những giới hạn cần tính đến

**Chữ trong ảnh:** model có thể viết sai chính tả, sai ký tự hoặc tạo chữ khó đọc. Nếu ảnh cần tiêu đề, giá bán, thông số hoặc nội dung pháp lý chính xác, nên sinh ảnh nền trước rồi đặt chữ bằng công cụ đồ họa hoặc giao diện của ứng dụng.

**Logo và nhận diện sản phẩm:** model có thể diễn giải sai logo, nhãn hiệu hoặc chi tiết thiết kế. Nếu cần hình ảnh sản phẩm chính xác, hãy dùng quy trình có ảnh tham chiếu hoặc compositing phù hợp với khả năng provider; không coi mô tả văn bản là bằng chứng về độ trung thực của sản phẩm.

**Chi tiết nhỏ:** ngón tay, phụ kiện, số lượng vật thể, chữ trên nhãn và các chi tiết lặp có thể bị sai. Hãy kiểm tra ảnh đầu ra trước khi đưa lên website hoặc dùng trong tài liệu chính thức.

**Tính nhất quán giữa nhiều ảnh:** cùng một prompt không bảo đảm cùng nhân vật, màu sắc hoặc góc chụp qua nhiều lần gọi. Với bộ ảnh cần đồng nhất, hãy duy trì prompt nền, bảng màu, mô tả nhân vật/sản phẩm và dùng các tính năng tham chiếu hoặc seed nếu provider hỗ trợ.

## 14. An toàn dữ liệu và quyền sử dụng

- Không đưa thông tin cá nhân, tài liệu nội bộ hoặc hình ảnh khách hàng vào prompt nếu chưa có căn cứ và quyền xử lý phù hợp.
- Không ghi API key, URL chứa token hoặc Base64 ảnh nhạy cảm vào log.
- Kiểm tra quyền sử dụng thương hiệu, logo, hình ảnh tham chiếu và nội dung do người dùng tải lên.
- Đưa ảnh sinh ra qua bước kiểm duyệt và review phù hợp trước khi xuất bản, đặc biệt với nội dung quảng cáo hoặc ảnh mô tả sản phẩm.
- Lưu model, prompt version, options và thời điểm sinh nếu cần truy nguyên; tránh lưu dữ liệu đầu vào nhạy cảm không cần thiết.

Prompt chỉ mô tả mục tiêu hình ảnh. Nó không thay thế việc xác thực quyền sử dụng dữ liệu, kiểm duyệt nội dung hoặc review chất lượng đầu ra.

## 15. Kiểm thử prompt và luồng sinh ảnh

Không nên chỉ kiểm tra xem API có trả về một object hay không. Có thể chia kiểm thử thành các lớp:

| Lớp | Điều cần xác minh | Cách kiểm tra |
|---|---|---|
| Prompt construction | Mô tả có chủ thể, bố cục và ràng buộc cần thiết | Unit test hàm tạo prompt hoặc template |
| Options | Model, số ảnh, kích thước và format được đặt đúng | Unit test cấu hình options |
| Provider integration | Credential, endpoint và model hoạt động | Integration test có kiểm soát |
| Response handling | Có kết quả, URL/Base64 được xử lý đúng | Unit test với ImageResponse mẫu |
| Visual quality | Ảnh đáp ứng mục tiêu nội dung và bố cục | Review thủ công hoặc bộ tiêu chí đánh giá |

Ví dụ tách việc tạo mô tả thành hàm để kiểm thử:

~~~java
public final class ProductImagePromptFactory {

    private ProductImagePromptFactory() {
    }

    public static String create(String productName, String visualDetails) {
        if (productName == null || productName.isBlank()) {
            throw new IllegalArgumentException("productName must not be blank");
        }
        if (visualDetails == null || visualDetails.isBlank()) {
            throw new IllegalArgumentException("visualDetails must not be blank");
        }

        return """
            Create a clean e-commerce product photograph of %s.
            Product details: %s.
            Use a neutral studio background, soft diffused lighting,
            a three-quarter view, and leave clear space around the product.
            Do not add text, a logo, a watermark, or unrelated objects.
            """.formatted(productName.trim(), visualDetails.trim());
    }
}
~~~

Unit test có thể xác minh prompt chứa đúng các thành phần bắt buộc và từ chối dữ liệu rỗng. Integration test với provider thật có thể phát sinh chi phí; hãy gắn tag riêng, giới hạn số ảnh và chạy có chủ đích. Đánh giá chất lượng nên dùng rubric như độ đúng chủ thể, bố cục, phong cách, màu sắc và số lỗi hình ảnh, thay vì chỉ so sánh file ảnh bằng hash.

## 16. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Ảnh không đúng chủ thể | Prompt dùng từ chung hoặc có nhiều chủ thể cạnh tranh | Nêu rõ chủ thể chính và đặc điểm nhận dạng |
| Bố cục không như mong muốn | Chỉ mô tả phong cách mà không nêu vị trí/góc nhìn | Dùng mô tả vị trí, cỡ cảnh và khoảng trống |
| Xuất hiện chữ giả | Model tự thêm ký tự hoặc nhãn | Nêu rõ không có chữ; thêm chữ chính xác bằng code sau khi sinh |
| Negative prompt không có tác dụng | Provider/model không hỗ trợ negative weight hoặc negative field | Kiểm tra khả năng provider và chuyển ràng buộc vào prompt chính |
| Kích thước bị từ chối | Width/height không nằm trong tập được hỗ trợ | Kiểm tra model và tài liệu options |
| Không có URL hoặc Base64 | Response format khác hoặc provider trả định dạng khác | Kiểm tra cả hai trường và metadata |
| URL ảnh không còn truy cập | URL do provider cấp có thời hạn | Tải và lưu ảnh vào storage của ứng dụng sớm |
| Nhiều ảnh không đồng nhất | Mỗi lần sinh có biến thiên tự nhiên | Chuẩn hóa prompt, options và dùng reference/seed nếu hỗ trợ |

## 17. Checklist trước khi gửi ImagePrompt

- [ ] Xác định mục đích sử dụng và người xem ảnh.
- [ ] Mô tả chủ thể và các đặc điểm nhận dạng quan trọng.
- [ ] Nêu hành động/trạng thái và bối cảnh.
- [ ] Xác định bố cục, góc nhìn, cỡ cảnh và khoảng trống.
- [ ] Chọn một hướng phong cách, ánh sáng và bảng màu nhất quán.
- [ ] Nêu rõ các ràng buộc quan trọng; kiểm tra model có hỗ trợ negative prompt hay không.
- [ ] Cấu hình model, số ảnh, kích thước và response format bằng ImageOptions.
- [ ] Xác minh provider/model hỗ trợ các options đã chọn.
- [ ] Kiểm tra ImageResponse, URL/Base64 và lưu trữ ảnh an toàn.
- [ ] Review chất lượng, nội dung và quyền sử dụng trước khi xuất bản.

## Tài liệu tham khảo

- [Spring AI — Image Model API](https://docs.spring.io/spring-ai/reference/api/imageclient.html)
- [Spring AI 1.1.x API — ImagePrompt](https://docs.spring.io/spring-ai/docs/1.1.x/api/org/springframework/ai/image/ImagePrompt.html)
- [Spring AI 1.1.x API — ImageMessage](https://docs.spring.io/spring-ai/docs/1.1.x/api/org/springframework/ai/image/ImageMessage.html)
- [Spring AI — OpenAI Image Generation](https://docs.spring.io/spring-ai/reference/api/image/openai-image.html)
- [Spring AI — Stability AI Image Generation](https://docs.spring.io/spring-ai/reference/api/image/stabilityai-image.html)
