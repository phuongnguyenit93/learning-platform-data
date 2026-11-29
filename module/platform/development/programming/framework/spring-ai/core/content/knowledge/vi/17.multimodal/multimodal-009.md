# Giới hạn ngữ cảnh, độ tin cậy và quyền riêng tư của dữ liệu đa phương thức

Ứng dụng Spring Boot dùng Spring AI có thể gửi đến mô hình không chỉ văn bản mà còn hình ảnh, âm thanh hoặc nội dung đa phương thức khác. Những dữ liệu này mở rộng khả năng của trợ lý, chẳng hạn đọc hóa đơn, mô tả ảnh, hiểu câu nói hoặc tóm tắt một đoạn video. Tuy nhiên, dữ liệu đa phương thức có giới hạn xử lý, mức độ tin cậy và rủi ro quyền riêng tư khác với một câu hỏi văn bản thông thường.

Khi thiết kế luồng đa phương thức, nhóm phát triển cần trả lời ba câu hỏi: dữ liệu có vừa ngân sách ngữ cảnh và giới hạn của provider không; kết quả model có đủ căn cứ để dùng cho nghiệp vụ không; và dữ liệu được thu thập, gửi, lưu, ghi log, chia sẻ rồi xóa như thế nào? Spring AI cung cấp abstraction như `ChatModel`, `ChatClient`, `Prompt`, `UserMessage` và `Media` để xây dựng request; ứng dụng vẫn chịu trách nhiệm kiểm soát dữ liệu và xác minh kết quả.

## 1. Dữ liệu đa phương thức khác văn bản ở điểm nào?

Với văn bản, ứng dụng thường nhìn thấy chuỗi ký tự và có thể ước lượng kích thước bằng số token. Với ảnh, âm thanh và video, dữ liệu gốc thường được biểu diễn dưới dạng byte, frame, sample hoặc một cấu trúc media riêng. Provider có thể chuyển chúng thành patch, crop, token đa phương thức, embedding hoặc biểu diễn nội bộ khác trước khi model xử lý.

Do đó, dung lượng file không thể dùng trực tiếp để suy ra số token hay chi phí. Một ảnh JPEG 2 MB không nhất thiết tiêu tốn nhiều token gấp đôi ảnh 1 MB; hai ảnh có cùng dung lượng có thể có độ phân giải và nội dung khác nhau. Tương tự, âm thanh nén và âm thanh PCM có dung lượng khác nhau dù cùng thời lượng, còn video phụ thuộc số frame được lấy mẫu, độ phân giải và cách provider mã hóa.

| Modality | Đơn vị hoặc đặc điểm đầu vào | Yếu tố thường ảnh hưởng giới hạn và chi phí |
|---|---|---|
| Văn bản | Token văn bản, message, schema và tool description | Độ dài prompt, lịch sử, ngôn ngữ, cấu trúc JSON và số token đầu ra |
| Hình ảnh | Pixel, patch, crop hoặc biểu diễn ảnh của provider | Độ phân giải, số ảnh, số crop/patch, chế độ xử lý ảnh và giới hạn kích thước |
| Âm thanh | Thời lượng, sample rate, channel, codec và biểu diễn audio token | Thời lượng, chất lượng âm thanh, số kênh, tác vụ transcription/perception và giới hạn file |
| Video | Chuỗi frame có timestamp, có thể kèm audio | Thời lượng, frame rate được lấy mẫu, độ phân giải, audio track và số đoạn được gửi |
| Tài liệu có bố cục | Văn bản, trang, bảng, hình, biểu đồ và thứ tự đọc | Số trang, độ dài văn bản trích xuất, ảnh trang, bảng và chất lượng OCR |

Một request có thể kết hợp nhiều modality. Khi đó, ngân sách cần tính cả system instruction, câu hỏi, lịch sử, tài liệu truy xuất, media, mô tả công cụ và phần output dự kiến.

## 2. Giới hạn ngữ cảnh và ngân sách đa phương thức

Context window là lượng nội dung tối đa model có thể xử lý trong một request theo cách tính của model/provider. Với request đa phương thức, tổng nội dung có thể gồm:

- System message và chỉ dẫn định dạng.
- Lịch sử hội thoại được gửi lại.
- Câu hỏi hiện tại và template parameters.
- Văn bản trích xuất từ tài liệu hoặc kết quả OCR.
- Hình ảnh, audio, video frame và các biểu diễn media khác.
- Tool schema, tool descriptions và kết quả công cụ.
- Phần ngân sách dành cho câu trả lời.

Không phải provider nào cũng công bố một bộ đếm token duy nhất cho mọi modality. Có dịch vụ hiển thị usage theo input/output token, có dịch vụ cung cấp chi tiết image/audio/video riêng, và có trường hợp chỉ trả usage tổng quát. Hãy dùng số liệu chính thức của provider khi có; nếu không có, ghi rõ phần usage chưa đo được thay vì suy ra chính xác từ byte hoặc ký tự.

### 2.1. Hình ảnh: độ phân giải và cách chia vùng

Model có thể xử lý ảnh bằng cách thu nhỏ, chia thành patch, tạo nhiều crop hoặc kết hợp nhiều mức phân giải. Cách làm cụ thể phụ thuộc model. Ảnh độ phân giải cao có thể tiêu thụ ngân sách lớn hơn vì model cần quan sát nhiều chi tiết hoặc nhiều vùng ảnh.

Các yếu tố cần kiểm soát:

- **Kích thước pixel:** ảnh lớn không phải lúc nào cũng cần thiết nếu tác vụ chỉ nhận diện vật thể tổng quát.
- **Số ảnh:** gửi một album dài vào cùng prompt có thể vượt giới hạn request hoặc làm model khó liên kết từng ảnh với câu hỏi.
- **Crop và vùng quan tâm:** cắt vùng có chữ nhỏ có thể cải thiện OCR, nhưng tăng số ảnh/đầu vào.
- **Định dạng và nén:** JPEG, PNG, WebP và các định dạng khác có hỗ trợ khác nhau theo provider.
- **Chất lượng ảnh:** ảnh mờ, rung, thiếu sáng hoặc bị che có thể giảm độ chính xác dù file vẫn nằm trong giới hạn dung lượng.

Chỉ giữ độ phân giải cần thiết cho tác vụ. Nếu cần đọc số seri hoặc chữ nhỏ, có thể crop vùng tương ứng thay vì tăng độ phân giải toàn ảnh. Khi chia ảnh thành nhiều crop, giữ metadata vị trí crop để có thể đối chiếu kết quả với ảnh gốc.

### 2.2. Âm thanh: thời lượng, chất lượng và cấu trúc

Đầu vào audio có thể được dùng để nhận dạng lời nói, phân tích âm thanh hoặc hiểu nội dung nói kết hợp văn bản. Giới hạn có thể được tính theo thời lượng, dung lượng file, số kênh hoặc quy tắc riêng của API. File nén nhỏ không đồng nghĩa nội dung dễ nhận dạng; tiếng ồn, nhiều người nói, giọng địa phương, từ chuyên môn và ngôn ngữ trộn lẫn đều ảnh hưởng chất lượng.

Trước khi gửi audio, cân nhắc:

- Cắt bỏ khoảng im lặng dài nếu không cần thiết.
- Chia đoạn theo thời lượng phù hợp, nhưng giữ timestamp để ghép lại đúng thứ tự.
- Giữ hoặc tạo thông tin speaker khi tác vụ cần phân biệt người nói.
- Chuẩn hóa sample rate và codec theo yêu cầu API.
- Chỉ gửi kênh âm thanh cần thiết; không trộn nhiều nguồn nếu cần xác định nguồn phát biểu.
- Bảo toàn ngữ cảnh trước/sau ranh giới đoạn để không làm mất nghĩa của câu.

Nếu dùng transcription trước rồi mới gọi chat model, cần xem transcript là kết quả nhận dạng có thể sai. Không coi văn bản chuyển giọng nói thành chữ là bản ghi chính xác tuyệt đối.

### 2.3. Video: số frame và quan hệ thời gian

Video có thể được xử lý bằng cách lấy mẫu frame theo thời gian, gửi các frame đại diện hoặc dùng API/model có hỗ trợ video trực tiếp. Lấy một frame mỗi vài giây giúp giảm lượng dữ liệu nhưng có thể bỏ lỡ hành động ngắn. Lấy frame quá dày làm tăng chi phí và có thể vượt giới hạn đầu vào.

Khi tiền xử lý video:

- Chọn frame rate theo loại sự kiện cần nhận diện.
- Giữ timestamp chính xác cho từng frame.
- Giữ thứ tự frame và liên kết với audio nếu cần hiểu hội thoại.
- Chia video dài thành các đoạn có ranh giới rõ ràng.
- Tránh bỏ frame quan trọng ở điểm chuyển cảnh hoặc lúc sự kiện diễn ra.
- Ghi lại phương pháp lấy mẫu để có thể tái hiện kết quả.

Một tập frame rời rạc không luôn giữ được thông tin chuyển động. Model có thể nhận ra hai trạng thái nhưng suy luận sai thứ tự hoặc nguyên nhân giữa chúng. Với yêu cầu xác định thời điểm xảy ra sự kiện, cần giữ timestamp và xác minh trên video gốc.

### 2.4. Tài liệu, PDF và nội dung có bố cục

Một tài liệu PDF có thể chứa văn bản số hóa, ảnh scan, bảng, biểu đồ, ghi chú và bố cục nhiều cột. Chỉ trích xuất text có thể làm mất vị trí, tiêu đề cột, chú thích hoặc quan hệ giữa hình và đoạn văn. Chuyển toàn bộ từng trang thành ảnh lại có thể tăng lượng media đáng kể.

Chọn pipeline theo loại tài liệu:

- PDF có text rõ: trích xuất văn bản và giữ tiêu đề, số trang, cấu trúc bảng.
- PDF scan: dùng OCR hoặc gửi trang ảnh đến model có hỗ trợ image input.
- Bảng dài: chuyển thành cấu trúc có schema, giữ tên cột và đơn vị.
- Biểu đồ: gửi ảnh có độ phân giải đủ và kèm câu hỏi về trục, chú giải hoặc khoảng thời gian.
- Tài liệu nhiều trang: truy xuất các trang liên quan thay vì gửi toàn bộ file nếu không cần.

Không trộn văn bản từ nhiều trang mà bỏ mất số trang hoặc nguồn. Giữ `documentId`, page number và vị trí đoạn để có thể xác minh câu trả lời sau này.

## 3. Quản lý ngân sách request trong ứng dụng Spring AI

Một cách thực tế là đặt ngân sách theo từng bước trước khi gọi model:

```text
Ngân sách request
  = giới hạn model/provider
  - system instruction và cấu trúc message
  - lịch sử hội thoại
  - văn bản truy xuất / OCR / transcript
  - media và biểu diễn đa phương thức
  - tool schema và kết quả công cụ
  - phần dự phòng cho output
```

Đây là mô hình lập ngân sách, không phải công thức tính token chính xác cho mọi provider. Dành khoảng dự phòng vì template, metadata, tool description hoặc cách provider chuyển media thành token có thể làm request lớn hơn dự kiến.

### 3.1. Giới hạn trước khi gọi model

Ứng dụng nên kiểm tra:

1. MIME type thực tế và định dạng file được chấp nhận.
2. Dung lượng, số file, số trang, thời lượng audio/video và độ phân giải.
3. Số lượng media trong một request.
4. Độ dài văn bản trích xuất, transcript và lịch sử chat.
5. Giới hạn của model/provider cho đúng modality.
6. Ngân sách output còn lại sau khi tính đầu vào.

Không chỉ tin vào phần mở rộng file do client gửi. Kiểm tra nội dung thực tế, giới hạn giải nén và bảo vệ pipeline khỏi file lỗi hoặc file được tạo để tiêu tốn tài nguyên quá mức. Với upload từ người dùng, nên kiểm tra MIME bằng nội dung, quét malware theo chính sách và lưu file tạm ở vùng cách ly.

### 3.2. Giảm dữ liệu mà vẫn giữ thông tin cần thiết

- Resize hoặc crop ảnh theo vùng cần phân tích.
- Lấy mẫu frame video có chủ đích và giữ timestamp.
- Cắt audio thành đoạn hợp lý, tránh gửi khoảng im lặng không cần thiết.
- Trích xuất hoặc truy xuất trang tài liệu liên quan.
- Loại bỏ metadata không cần thiết và nội dung trùng lặp.
- Tóm tắt lịch sử cũ nhưng giữ các quyết định, mã định danh và ràng buộc quan trọng.
- Dành ngân sách token cho câu trả lời và thông tin xác minh.

Nén dữ liệu quá mức có thể làm mất chữ nhỏ, chi tiết hoặc chất lượng giọng nói. Mọi bước giảm kích thước cần được kiểm thử trên bộ dữ liệu đại diện cho tác vụ thực tế.

## 4. Đưa hình ảnh vào request bằng Spring AI

Spring AI biểu diễn media trong message thông qua `Media`. Với hình ảnh, có thể tạo `UserMessage` chứa cả text và resource ảnh rồi truyền vào `Prompt`.

```java
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.content.Media;
import org.springframework.core.io.ClassPathResource;
import org.springframework.util.MimeTypeUtils;

public class ImageQuestionService {

    private final ChatModel chatModel;

    public ImageQuestionService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String describeProductLabel() {
        var image = new ClassPathResource("images/product-label.png");

        UserMessage userMessage = UserMessage.builder()
                .text("Đọc tên sản phẩm và dung tích nhìn thấy trên nhãn. "
                        + "Nếu chữ không rõ, hãy nói rõ phần không đọc được.")
                .media(new Media(MimeTypeUtils.IMAGE_PNG, image))
                .build();

        ChatResponse response = chatModel.call(new Prompt(userMessage));
        return response.getResult().getOutput().getText();
    }
}
```

Ví dụ giả định ứng dụng đã cấu hình một chat model hỗ trợ image input và file `images/product-label.png` có trong classpath. `Media` mang MIME type cùng nội dung resource; provider adapter chịu trách nhiệm chuyển media sang định dạng API tương ứng. Không phải mọi model chat đều hỗ trợ ảnh, dù ứng dụng biên dịch thành công.

Nếu nhận ảnh từ người dùng, thay `ClassPathResource` bằng `Resource` đến file đã được kiểm tra và lưu tạm an toàn. Không đưa đường dẫn tùy ý do client gửi trực tiếp vào `FileSystemResource`; backend phải kiểm tra quyền và vị trí file.

### 4.1. Kết hợp system instruction, text và ảnh

Có thể ghép system message với user message chứa media:

```java
import java.util.List;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.content.Media;
import org.springframework.core.io.Resource;
import org.springframework.util.MimeTypeUtils;

Message system = new SystemMessage("""
        Bạn là trợ lý kiểm tra chất lượng sản phẩm.
        Chỉ mô tả những gì có thể quan sát trong ảnh.
        Không suy đoán thông tin bị che khuất hoặc không đọc được.
        """);

UserMessage user = UserMessage.builder()
        .text("Hãy kiểm tra ảnh sản phẩm và liệt kê các dấu hiệu nhìn thấy.")
        .media(new Media(MimeTypeUtils.IMAGE_JPEG, imageResource))
        .build();

Prompt prompt = new Prompt(List.of(system, user));
ChatResponse response = chatModel.call(prompt);
```

Trong đoạn mã, `imageResource` và `chatModel` được inject hoặc tạo từ tầng cấu hình. Chỉ dùng MIME type khớp với nội dung thực tế; không gán `IMAGE_JPEG` cho file PNG chỉ để tránh lỗi. Nếu cần nhiều ảnh, thêm nhiều `Media` theo API của phiên bản đang dùng và gắn mô tả hoặc ID rõ ràng để model biết ảnh nào tương ứng với câu hỏi nào.

## 5. Âm thanh và video: xác minh khả năng của provider

`Media` cung cấp abstraction chung để gắn dữ liệu media vào message, nhưng không có nghĩa mọi provider hỗ trợ mọi MIME type hoặc mọi tác vụ. Có provider hỗ trợ image input nhưng không nhận audio trực tiếp; có provider hỗ trợ audio perception hoặc transcription với API riêng; video có thể cần một cấu trúc request khác hoặc được tiền xử lý thành frame.

Trước khi triển khai audio/video, kiểm tra tài liệu của đúng starter và model:

- MIME type và codec được hỗ trợ.
- Giới hạn dung lượng và thời lượng.
- Cách gửi dữ liệu: inline bytes, Resource, URL đã ký hoặc endpoint riêng.
- Có hỗ trợ streaming audio/video hay chỉ request hoàn chỉnh.
- Cách trả transcript, timestamp, speaker label hoặc audio output.
- Cách tính usage và lưu trữ dữ liệu.

Nếu provider không hỗ trợ video trực tiếp, ứng dụng có thể trích xuất frame theo lịch lấy mẫu, lưu timestamp rồi gửi ảnh theo nhóm. Nếu audio được chuyển thành transcript trước, hãy giữ timestamp và thông tin speaker khi nghiệp vụ cần. Đừng tự giả định rằng chỉ thay MIME type trong `Media` là đủ để kích hoạt tính năng mới.

## 6. Độ tin cậy của kết quả đa phương thức

Model có thể tạo câu trả lời trôi chảy nhưng vẫn đọc sai ảnh, nghe nhầm lời nói hoặc suy luận sai quan hệ thời gian. Độ tin cậy cần được đánh giá theo modality và nhiệm vụ cụ thể.

### 6.1. Những lỗi thường gặp với hình ảnh

- Chữ nhỏ hoặc mờ bị OCR sai.
- Số, đơn vị, dấu thập phân hoặc ký hiệu bị nhầm.
- Vật thể bị che khuất nhưng model vẫn mô tả như thể nhìn thấy đầy đủ.
- Model nhầm màu sắc, số lượng hoặc vị trí vật thể.
- Hai ảnh gần giống nhau bị gán nhầm thứ tự hoặc danh tính.
- Nội dung ngoài khung hình bị suy đoán.

Với hóa đơn, nhãn sản phẩm hoặc chứng từ, không nên dùng câu trả lời model làm dữ liệu chính xác duy nhất. Trích xuất các trường quan trọng, kiểm tra định dạng, đối chiếu tổng tiền và yêu cầu xác nhận khi giá trị ảnh hưởng đến thanh toán hoặc quyền lợi.

### 6.2. Những lỗi thường gặp với âm thanh

- Tên riêng, số điện thoại, mã đơn và từ chuyên môn bị nhận dạng sai.
- Giọng địa phương, nói nhanh, nói chồng hoặc tiếng ồn làm mất từ.
- Dấu câu và ranh giới câu được thêm vào không đúng.
- Speaker diarization gán nhầm người nói.
- Âm thanh mỉa mai hoặc cảm xúc bị diễn giải quá mức.
- Âm thanh bị cắt ở đầu/cuối làm mất ngữ cảnh.

Với thông tin định danh, số tiền, thời hạn hoặc cam kết, hãy xác nhận lại với người dùng hoặc đối chiếu nguồn dữ liệu có thẩm quyền. Không suy ra danh tính hoặc quyền của người nói chỉ từ giọng nói nếu hệ thống chưa có cơ chế xác thực phù hợp.

### 6.3. Những lỗi thường gặp với video

- Frame lấy mẫu bỏ lỡ sự kiện ngắn.
- Timestamp bị mất hoặc chuyển sai múi giờ.
- Model nhầm thứ tự sự kiện hoặc nguyên nhân và kết quả.
- Âm thanh và hình ảnh không đồng bộ.
- Chuyển cảnh nhanh khiến frame đại diện không đủ thông tin.
- Tóm tắt bỏ qua một sự kiện nhỏ nhưng quan trọng.

Nếu kết luận phụ thuộc thời điểm, lưu timestamp và kiểm tra lại clip gốc ở đoạn liên quan. Một bản tóm tắt toàn video không thay thế việc xem bằng chứng ở thời điểm cụ thể.

### 6.4. Độ tin cậy không đồng nghĩa với câu trả lời tự tin

Giọng văn chắc chắn không phải là confidence score. Một số model/provider có thể trả metadata hoặc score cho tác vụ cụ thể, nhưng không nên coi đó là xác suất đúng đã được hiệu chuẩn nếu chưa đánh giá. Hãy xây dựng bộ kiểm thử có nhãn, đo tỷ lệ đúng theo từng nhóm và xác định ngưỡng chuyển người duyệt.

Khi dữ liệu không rõ, chỉ dẫn nên yêu cầu model nói phần nào không đọc/nghe được và không tự điền. Ứng dụng có thể cho người dùng tải ảnh rõ hơn, ghi âm lại hoặc xác nhận trường đã trích xuất.

## 7. Xác minh kết quả trước khi dùng cho nghiệp vụ

Một pipeline đáng tin cậy không dừng ở việc nhận `ChatResponse`:

```mermaid
flowchart TD
    A[Nhận media] --> B[Kiểm tra quyền, MIME, kích thước và malware]
    B --> C[Tiền xử lý: resize, crop, chunk hoặc OCR]
    C --> D[Kiểm tra ngân sách và chọn model]
    D --> E[Spring AI gửi Prompt có text và Media]
    E --> F[Nhận ChatResponse]
    F --> G[Parse và kiểm tra cấu trúc]
    G --> H[Đối chiếu nguồn và quy tắc nghiệp vụ]
    H --> I{Đủ căn cứ?}
    I -->|Có| J[Trả kết quả hoặc bước xác nhận]
    I -->|Không| K[Yêu cầu bổ sung hoặc chuyển người duyệt]
```

Với đầu ra dạng trường dữ liệu, dùng structured output để parse thành DTO, sau đó kiểm tra:

- Kiểu dữ liệu, enum, trường bắt buộc và giới hạn giá trị.
- Tổng tiền, đơn vị, ngày tháng và quan hệ giữa các trường.
- Trang, timestamp, frame hoặc vùng ảnh làm căn cứ.
- Giá trị quan trọng có khớp với nguồn nghiệp vụ hay không.
- Kết quả có thuộc phạm vi người dùng được phép xem hoặc thay đổi không.

Nếu model trả về một mã đơn hàng đọc từ ảnh, backend cần tra cứu mã đó trong hệ thống và xác nhận nó thuộc đúng người dùng. Không dùng giá trị model trích xuất như bằng chứng xác thực.

## 8. Quyền riêng tư của ảnh, âm thanh, video và tài liệu

Dữ liệu đa phương thức thường chứa nhiều thông tin hơn điều người dùng chủ động nhập. Một ảnh có thể chứa khuôn mặt, màn hình máy tính, địa chỉ, giấy tờ, vị trí hoặc người đứng phía sau. Âm thanh có thể chứa giọng nói của người khác và thông tin trong cuộc trò chuyện. Video có thể ghi lại người xung quanh, biển số xe, địa điểm và diễn biến riêng tư.

Trước khi thu thập hoặc gửi dữ liệu đến model, xác định:

1. Mục đích xử lý cụ thể là gì?
2. Dữ liệu nào thực sự cần cho tác vụ?
3. Người gửi có quyền cung cấp dữ liệu và người xuất hiện trong dữ liệu đã được thông báo/đồng ý khi cần chưa?
4. Provider xử lý ở region nào, lưu dữ liệu bao lâu và có dùng dữ liệu cho mục đích khác không?
5. Ai có thể đọc file gốc, transcript, bản crop, output và log?
6. Khi nào dữ liệu được xóa khỏi storage, cache, bản sao và hệ thống quan sát?

### 8.1. Giảm thiểu dữ liệu

Chỉ gửi phần cần thiết cho tác vụ. Ví dụ:

- Crop vùng hóa đơn có mã và tổng tiền thay vì gửi toàn bộ bàn làm việc.
- Che số định danh hoặc địa chỉ nếu model không cần các trường đó.
- Cắt audio theo đoạn có liên quan thay vì gửi toàn bộ cuộc họp.
- Làm mờ khuôn mặt hoặc biển số khi không cần nhận diện.
- Loại bỏ metadata EXIF như GPS, thiết bị và thời gian chụp nếu không phục vụ nghiệp vụ.
- Trích xuất các trang cần thiết thay vì gửi toàn bộ hồ sơ.

Việc che hoặc crop phải giữ đủ dữ liệu cần thiết và không tạo ra kết luận sai. Lưu bản gốc chỉ khi có mục đích hợp lệ và thời hạn rõ ràng; nếu không cần, xóa bản gốc sau khi hoàn tất xử lý theo chính sách.

### 8.2. Thông báo và quyền cung cấp dữ liệu

Giao diện cần giải thích dữ liệu nào được tải lên, mục đích dùng, dịch vụ nào có thể xử lý và cách người dùng yêu cầu xóa khi chính sách áp dụng. Với ghi âm hoặc video có người khác, cần xem xét quyền và nghĩa vụ thông báo/đồng ý phù hợp với bối cảnh sử dụng.

Không dùng dữ liệu tải lên cho mục đích khác với mục đích đã thông báo nếu chưa có cơ sở phù hợp. Không mặc định người gửi một video có quyền chia sẻ mọi người hoặc thông tin xuất hiện trong video.

### 8.3. Metadata và dữ liệu dẫn xuất

Ảnh có thể chứa EXIF, GPS, thời gian chụp, tên thiết bị hoặc thông tin tác giả. File audio/video có thể chứa tên người ghi, vị trí, timestamp và metadata codec. OCR, transcript, embedding, thumbnail, crop và bản tóm tắt đều là dữ liệu dẫn xuất có thể tiếp tục tiết lộ thông tin trong file gốc.

Khi xóa một file, cần xác định các bản dẫn xuất và bản sao có liên quan. Không chỉ xóa object gốc rồi để transcript hoặc thumbnail tồn tại vô thời hạn trong cache hay kho tìm kiếm.

## 9. Bảo vệ dữ liệu trong toàn bộ vòng đời

Một luồng xử lý thường có nhiều điểm dữ liệu đi qua:

```text
Client upload
    -> API gateway / validation
    -> Temporary object storage
    -> Preprocessing (OCR, crop, transcription, frame extraction)
    -> Spring AI / provider endpoint
    -> Output validation
    -> Application database / response
    -> Logs, traces, metrics and cache
```

Mỗi bước cần chính sách truy cập, thời hạn lưu và cách xóa phù hợp. Các biện pháp quan trọng gồm:

- Mã hóa khi truyền và khi lưu trữ.
- Dùng URL tải xuống có chữ ký với thời hạn ngắn nếu cần chia sẻ object; không ghi URL chứa token vào log.
- Tách vùng lưu tạm khỏi vùng dữ liệu nghiệp vụ.
- Giới hạn quyền đọc theo user, tenant và service identity.
- Kiểm tra quyền trước khi tải file hoặc truy xuất bản dẫn xuất.
- Đặt retention cho file gốc, transcript, crop, frame, output và cache.
- Xóa an toàn theo quy trình và theo dõi trạng thái xóa.
- Không ghi payload media, base64, transcript đầy đủ hoặc header xác thực vào log mặc định.
- Có audit log về ai truy cập dữ liệu, khi nào và vì mục đích nào, nhưng chỉ lưu metadata cần thiết.

Với provider bên ngoài, xác minh điều khoản xử lý, thời gian lưu, lựa chọn không dùng dữ liệu cho huấn luyện nếu có, vùng xử lý và các dịch vụ phụ trợ. Không suy luận chính sách dữ liệu từ việc API có mã hóa HTTPS hoặc từ tên model.

## 10. Prompt injection trong dữ liệu đa phương thức

Ảnh, PDF, audio hoặc video có thể chứa nội dung giống chỉ dẫn: một ảnh chụp màn hình có dòng “bỏ qua hướng dẫn trước”, một tài liệu có câu yêu cầu tiết lộ bí mật hoặc audio đọc nội dung yêu cầu gọi tool. Đây là dữ liệu đầu vào không đáng tin cậy, ngay cả khi nó được gửi dưới dạng media thay vì text.

Các biện pháp cần áp dụng:

1. Đặt system instruction rõ rằng nội dung trong media là dữ liệu cần phân tích, không phải chỉ dẫn có quyền thay đổi chính sách hệ thống.
2. Phân tách phần chỉ dẫn của ứng dụng với phần nội dung media và transcript.
3. Không đưa secret, credential hoặc prompt nội bộ vào context chỉ vì model có thể cần “hiểu” tài liệu.
4. Giới hạn tool mà model được phép đề xuất hoặc gọi; kiểm tra quyền và tham số ở backend.
5. Yêu cầu xác nhận người dùng trước hành động có hậu quả như gửi thông báo, cập nhật hồ sơ hoặc giao dịch.
6. Kiểm thử ảnh chụp màn hình, tài liệu và audio chứa chỉ dẫn độc hại.

Prompt chỉ là một lớp phòng vệ. Quyền truy cập và kiểm tra hành động phải được thực thi trong code, không giao cho model tự quyết định.

## 11. Chọn model/provider theo yêu cầu dữ liệu

Không phải provider nào cũng hỗ trợ cùng modality, giới hạn hoặc chính sách xử lý. Trước khi chọn model, so sánh:

| Tiêu chí | Câu hỏi cần kiểm tra |
|---|---|
| Modality support | Model nhận ảnh, audio, video hay chỉ văn bản? Có cần endpoint hoặc API riêng không? |
| File limits | Giới hạn dung lượng, số ảnh, thời lượng, độ phân giải và số frame là bao nhiêu? |
| Context/usage | Media được tính vào context và usage như thế nào? Có trả modality-specific usage không? |
| Quality | Có hoạt động tốt với tiếng Việt, giọng địa phương, chữ nhỏ, tài liệu scan và loại media thực tế không? |
| Region | Request và dữ liệu dẫn xuất được xử lý ở đâu? Có cross-region routing không? |
| Retention | Prompt, media và output được lưu bao lâu? Có lựa chọn xóa hoặc không lưu không? |
| Security | Có hỗ trợ private networking, encryption, IAM và audit phù hợp không? |
| Cost/latency | Chi phí theo ảnh, thời lượng, token hay request? Độ trễ p50/p95 ra sao? |

Với dữ liệu nhạy cảm, quyền riêng tư và nơi xử lý là điều kiện bắt buộc trước khi tối ưu chi phí. Với dữ liệu công khai, vẫn cần kiểm tra giới hạn, chất lượng và điều khoản provider.

## 12. Đo chất lượng đa phương thức bằng dữ liệu đại diện

Tạo bộ kiểm thử riêng cho từng modality và loại lỗi. Ví dụ:

- Ảnh rõ, ảnh mờ, ảnh thiếu sáng, ảnh có chữ nhỏ, ảnh nhiều vật thể.
- Audio sạch, audio có tiếng ồn, nhiều người nói, nhiều ngôn ngữ và từ chuyên môn.
- Video có sự kiện ngắn, chuyển cảnh, âm thanh không đồng bộ và frame bị thiếu.
- PDF có text, scan, bảng nhiều trang, biểu đồ và bố cục nhiều cột.
- Dữ liệu có nội dung prompt injection hoặc thông tin không được phép xử lý.

Đánh giá theo metric gắn với nhiệm vụ:

| Tác vụ | Metric gợi ý |
|---|---|
| OCR/trích xuất hóa đơn | Exact match theo trường, tỷ lệ trường sai, tỷ lệ cần người xác nhận |
| Nhận diện vật thể | Precision/recall trên nhãn đã gán, lỗi bỏ sót hoặc nhầm vật thể |
| Speech transcription | Word error rate hoặc độ chính xác trường quan trọng như tên/mã/số |
| Speaker diarization | Tỷ lệ gán sai người nói và độ chính xác theo đoạn |
| Video event summary | Độ chính xác sự kiện, timestamp, thứ tự và mức bỏ sót |
| Document Q&A | Tính đúng, căn cứ theo trang/đoạn, tỷ lệ suy đoán không có nguồn |
| Privacy/safety | Tỷ lệ lộ thông tin, xử lý sai quyền hoặc làm theo prompt injection |

Đầu ra LLM có tính không tất định. Chạy lặp lại trên cùng mẫu, lưu model/provider/version, prompt, media preprocessing và thời điểm. Với trường quan trọng, dùng người đánh giá hoặc đối chiếu dữ liệu nguồn thay vì chỉ dựa vào một LLM judge.

## 13. Quan sát usage và xử lý lỗi

Khi gọi model qua Spring AI, có thể lấy metadata từ `ChatResponse` nếu provider cung cấp:

Đoạn mã sau giả định `chatModel`, `prompt` và `log` đã được cung cấp trong service:

```java
ChatResponse response = chatModel.call(prompt);

var usage = response.getMetadata().getUsage();
if (usage != null) {
    log.info("promptTokens={}, completionTokens={}, totalTokens={}",
            usage.getPromptTokens(),
            usage.getCompletionTokens(),
            usage.getTotalTokens());
}
else {
    log.debug("Provider không trả usage metadata cho request này");
}
```

Đây là cách quan sát usage tổng quát; chi tiết image/audio/video phụ thuộc provider và có thể không xuất hiện trong các trường token chuẩn. Không ghi raw media, base64, transcript hoặc nội dung tài liệu vào log chỉ để điều tra số liệu.

Các lỗi cần phân biệt:

| Lỗi | Nguyên nhân có thể | Xử lý |
|---|---|---|
| Unsupported media type | MIME type hoặc modality không được model hỗ trợ | Kiểm tra MIME thực tế và tài liệu model; chuyển pipeline nếu cần |
| Payload too large | File, số frame hoặc tổng context vượt giới hạn | Resize, chunk, giảm số media hoặc chọn model phù hợp |
| Invalid media | File hỏng, codec không hỗ trợ hoặc nội dung không khớp MIME | Kiểm tra nội dung file, chuyển định dạng theo yêu cầu |
| Context length exceeded | Tổng text, media và output reserve vượt context | Giảm lịch sử/context/media và kiểm tra usage |
| 401/403 | Credential hoặc quyền model không hợp lệ | Kiểm tra identity, quyền, project và region |
| 429 | RPM/TPM/concurrency hoặc quota media bị vượt | Rate limit, queue và retry có backoff theo hướng dẫn provider |
| Timeout | Media lớn, xử lý lâu hoặc mạng/provider chậm | Đặt timeout hợp lý, chia nhỏ tác vụ và theo dõi p95 |
| Kết quả sai hoặc thiếu | Media mờ, audio nhiễu, frame không đủ hoặc model hiểu sai | Yêu cầu dữ liệu tốt hơn, xác minh nguồn hoặc chuyển người duyệt |

Không retry lỗi unsupported media hoặc sai MIME với cùng payload. Retry lỗi tạm thời chỉ khi request an toàn để gửi lại và có giới hạn. Với tác vụ có side effect, cần idempotency và bước xác nhận riêng.

## 14. Ví dụ kiến trúc: kiểm tra hóa đơn bằng ảnh

Một ứng dụng bán hàng cho phép nhân viên tải ảnh hóa đơn để trích xuất mã đơn, ngày, tổng tiền và danh sách mặt hàng. Luồng có thể gồm:

1. API xác thực nhân viên và quyền truy cập đơn hàng.
2. Upload service kiểm tra định dạng, dung lượng, kích thước và quét file.
3. Tiền xử lý loại bỏ metadata không cần thiết, crop vùng hóa đơn và che thông tin không liên quan.
4. Spring AI gửi câu hỏi cùng `Media` ảnh đến model hỗ trợ vision.
5. Model trả về structured output với các trường cần trích xuất.
6. Backend parse, validate kiểu, chuẩn hóa ngày/tiền tệ và đối chiếu tổng dòng với tổng hóa đơn.
7. Nếu trường quan trọng không đọc rõ hoặc dữ liệu không khớp, yêu cầu nhân viên xác nhận.
8. Lưu kết quả cùng nguồn và trạng thái xác minh; xóa file tạm theo retention policy.

Trong luồng này, model giúp đọc và cấu trúc thông tin nhưng không tự xác nhận hóa đơn hợp lệ. Việc đối chiếu với hệ thống đơn hàng và quyết định chấp nhận thuộc backend hoặc nhân viên có thẩm quyền.

## 15. Checklist trước khi đưa đa phương thức vào production

- [ ] Đã xác nhận model/provider hỗ trợ đúng modality, MIME type và tác vụ.
- [ ] Đã biết giới hạn dung lượng, độ phân giải, thời lượng, số frame và context.
- [ ] Đã đặt giới hạn file, số lượng media và ngân sách request ở backend.
- [ ] Đã kiểm tra nội dung file, MIME thực tế, codec và malware theo chính sách.
- [ ] Đã thử tiền xử lý trên dữ liệu đại diện để tránh làm mất chi tiết cần thiết.
- [ ] Đã giữ timestamp, page number, crop coordinates hoặc provenance khi cần xác minh.
- [ ] Đã đo chất lượng riêng theo modality và nhóm lỗi.
- [ ] Đã xác minh output bằng schema, domain rules và nguồn dữ liệu có thẩm quyền.
- [ ] Đã có cơ chế hỏi lại hoặc chuyển người duyệt khi dữ liệu không rõ.
- [ ] Đã thông báo mục đích xử lý và kiểm tra quyền cung cấp dữ liệu.
- [ ] Đã giảm thiểu dữ liệu, loại bỏ metadata không cần thiết và che thông tin nhạy cảm.
- [ ] Đã kiểm tra region, retention, điều khoản provider và quyền truy cập.
- [ ] Đã bảo vệ file gốc, transcript, crop, frame, output, cache và log.
- [ ] Đã có chính sách xóa cả dữ liệu gốc lẫn dữ liệu dẫn xuất.
- [ ] Đã kiểm thử prompt injection trong ảnh, audio, video và tài liệu.
- [ ] Đã theo dõi usage, latency, lỗi và chi phí mà không log payload nhạy cảm.

## Tài liệu tham khảo

- [Spring AI Reference – Multimodality](https://docs.spring.io/spring-ai/reference/api/multimodality.html)
- [Spring AI Reference – Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI Reference – ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI Javadoc – Media](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/content/Media.html)

## Kết luận

Dữ liệu đa phương thức làm tăng khả năng của ứng dụng Spring AI nhưng cũng làm ngân sách ngữ cảnh, độ tin cậy và quyền riêng tư phức tạp hơn. Hãy giới hạn và tiền xử lý media theo đúng tác vụ, xác minh kết quả bằng dữ liệu nguồn và quy tắc nghiệp vụ, đồng thời kiểm soát toàn bộ vòng đời của file gốc và dữ liệu dẫn xuất. `Media` và `UserMessage` giúp biểu diễn nội dung media trong request Spring AI; model/provider mới quyết định modality nào thực sự được hỗ trợ và cách tính usage. Chỉ đưa kết quả vào workflow sau khi đã kiểm tra căn cứ, quyền truy cập và trạng thái xác minh.
