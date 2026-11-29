# Đầu vào đa phương thức và khả năng cụ thể của từng mô hình

Người dùng có thể gửi cho ứng dụng AI một câu hỏi bằng văn bản cùng hình ảnh, âm thanh hoặc dữ liệu khác. Đây là đầu vào đa phương thức (multimodal input). Trong Spring AI, ứng dụng có thể biểu diễn nội dung văn bản và media trong message rồi gửi qua `ChatModel` hoặc `ChatClient`. Tuy nhiên, việc một message có thể chứa media không có nghĩa mọi model hoặc provider đều hiểu được mọi loại media.

Khả năng xử lý thực tế phụ thuộc đồng thời vào model, provider, API endpoint, phiên bản integration và cấu hình triển khai. Khi thiết kế tính năng, cần xác định modality mà tác vụ yêu cầu, chọn đúng model có hỗ trợ và kiểm tra dữ liệu trước khi tạo prompt.

## 1. Đầu vào đa phương thức là gì?

Đầu vào đa phương thức kết hợp một hoặc nhiều dạng dữ liệu trong cùng tác vụ. Ví dụ:

- Người dùng hỏi bằng văn bản và đính kèm ảnh sản phẩm.
- Nhân viên gửi ảnh hóa đơn và yêu cầu trích xuất thông tin.
- Người dùng cung cấp bản ghi âm để chuyển thành văn bản hoặc phân tích nội dung.
- Ứng dụng lấy khung hình từ video để hỏi về một sự kiện.
- Tài liệu PDF được trích xuất thành văn bản, sau đó kết hợp với câu hỏi trong prompt.

Một request có thể gồm nhiều thành phần, nhưng mỗi thành phần cần được biểu diễn đúng định dạng và nằm trong giới hạn mà model hỗ trợ. Ví dụ, ảnh PNG không thể được gửi như một chuỗi văn bản tùy ý rồi kỳ vọng model tự nhận biết đó là ảnh.

## 2. Message trong Spring AI có thể chứa văn bản và media

`UserMessage` biểu diễn nội dung từ phía người dùng. Ngoài văn bản, message có thể mang các đối tượng `Media` với MIME type và dữ liệu tương ứng. Ví dụ với ảnh:

```java
import java.util.List;

import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.content.Media;
import org.springframework.core.io.ClassPathResource;
import org.springframework.util.MimeTypeUtils;

var image = new ClassPathResource("/images/product.png");

UserMessage userMessage = new UserMessage(
        "Hãy mô tả sản phẩm trong ảnh. Chỉ nêu những chi tiết có thể quan sát.",
        List.of(new Media(MimeTypeUtils.IMAGE_PNG, image))
);
```

Trong ví dụ, `Media` kết hợp MIME type `image/png` với resource chứa dữ liệu ảnh. `UserMessage` giữ cả câu hỏi và media trong cùng một message. Cách khởi tạo này minh họa API Spring AI; hãy đối chiếu constructor và kiểu dữ liệu media với phiên bản Spring AI mà dự án đang dùng.

Ứng dụng có thể thêm message vào `Prompt` rồi gọi model:

```java
import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

Prompt prompt = new Prompt(List.of(
        new SystemMessage("Bạn phân tích ảnh cẩn thận và nêu rõ khi không thể xác định chi tiết."),
        userMessage
));

ChatResponse response = chatModel.call(prompt);
String description = response.getResult().getOutput().getText();
```

Provider integration chuyển media sang định dạng mà API của provider yêu cầu. Model đích phải hỗ trợ đầu vào hình ảnh. Nếu model chỉ hỗ trợ văn bản, request có media có thể bị từ chối hoặc không được xử lý theo cách ứng dụng mong muốn.

## 3. Dùng ChatClient cho lời gọi có hình ảnh

Với `ChatClient`, có thể tạo `UserMessage` rồi truyền vào prompt thông qua API nhận message:

```java
String result = chatClient.prompt()
        .system("Phân tích ảnh sản phẩm. Không suy đoán thương hiệu hoặc thông số không nhìn thấy.")
        .messages(userMessage)
        .call()
        .content();
```

Đoạn ví dụ giả định `userMessage` đã được tạo như phần trước và `ChatClient` được cấu hình với model hỗ trợ hình ảnh. Nếu dùng API `messages(...)` trực tiếp, hãy bảo đảm danh sách message không vô tình bỏ mất system instruction hoặc lịch sử cần thiết.

Một ví dụ service hoàn chỉnh hơn có thể nhận `Resource` từ tầng xử lý upload sau khi file đã được xác thực:

```java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.content.Media;
import org.springframework.core.io.Resource;
import org.springframework.stereotype.Service;
import org.springframework.util.MimeType;

@Service
class ProductImageService {

    private final ChatClient visionChatClient;

    ProductImageService(ChatClient visionChatClient) {
        this.visionChatClient = visionChatClient;
    }

    String describe(Resource image, MimeType mimeType) {
        UserMessage message = new UserMessage(
                "Mô tả hình dáng, màu sắc và các chi tiết nhìn thấy trong ảnh.",
                List.of(new Media(mimeType, image))
        );

        return visionChatClient.prompt()
                .system("Chỉ mô tả điều quan sát được. Nếu ảnh mờ hoặc thiếu góc nhìn, hãy nêu giới hạn.")
                .messages(message)
                .call()
                .content();
    }
}
```

`visionChatClient` nên được cấu hình riêng với model đã xác nhận hỗ trợ image input. Không nên dùng chung một client mặc định rồi giả định mọi model có cùng năng lực.

## 4. Khả năng khác nhau giữa các modality

Spring AI cung cấp abstraction để ứng dụng làm việc với model và media, nhưng mức hỗ trợ được quyết định bởi integration và model đích.

| Dữ liệu đầu vào | Khả năng cần có | Cách tích hợp thường gặp | Điểm cần xác minh |
| --- | --- | --- | --- |
| Văn bản | Chat/text input | `UserMessage` và `Prompt` | Context window, ngôn ngữ, giới hạn token |
| Hình ảnh | Vision/image input | `Media` trong message chat | MIME type, số ảnh, kích thước, image detail và giới hạn của model |
| Âm thanh | Audio understanding hoặc transcription | API/model âm thanh; có thể dùng abstraction chuyên biệt như `AudioTranscriptionModel` | Định dạng audio, sample rate, thời lượng, ngôn ngữ và kiểu response |
| Video | Video understanding hoặc xử lý chuỗi frame | Thường cần API riêng của provider hoặc tách video thành frame/đoạn phù hợp | Số frame, timestamp, thời lượng, thứ tự và giới hạn payload |
| PDF/tài liệu | Document understanding hoặc text extraction | Trích xuất nội dung, OCR, retrieval rồi đưa phần liên quan vào prompt; một số provider có file API riêng | Bảng, hình, layout, OCR, kích thước và quyền truy cập tài liệu |

Không nên suy ra rằng `Media` có thể biểu diễn mọi loại đầu vào và mọi provider đều xử lý giống nhau. Ví dụ, nhận dạng giọng nói thành văn bản và hiểu âm thanh trực tiếp là hai tác vụ khác nhau. Tương tự, trích xuất text từ PDF ở backend khác với việc gửi file PDF trực tiếp đến một API có hỗ trợ document input.

## 5. Hình ảnh: định dạng, kích thước và chất lượng

Khi gửi ảnh, cần kiểm tra các đặc tính sau:

- **MIME type:** phải khớp nội dung thật, ví dụ `image/jpeg`, `image/png` hoặc loại khác mà model hỗ trợ.
- **Định dạng file:** provider có thể chỉ hỗ trợ một tập định dạng nhất định; ảnh động hoặc định dạng đặc biệt có thể không được hỗ trợ.
- **Kích thước và độ phân giải:** ảnh quá lớn có thể bị từ chối, phải resize hoặc tiêu tốn nhiều tài nguyên hơn.
- **Số lượng ảnh:** model và endpoint có thể giới hạn số ảnh hoặc tổng payload của một request.
- **Chất lượng ảnh:** ảnh mờ, thiếu sáng, bị che khuất hoặc chụp sai góc làm giảm độ tin cậy của phân tích.
- **Chi phí:** ảnh có thể được tính theo cơ chế riêng, ví dụ số patch/tile hoặc mức độ chi tiết; không thể chỉ dựa vào số ký tự văn bản để ước tính.

Không nên resize ảnh một cách mù quáng. Với OCR hoặc đọc nhãn nhỏ, giảm độ phân giải quá mạnh có thể làm mất chi tiết cần thiết. Hãy chọn kích thước phù hợp với tác vụ và giới hạn của model.

## 6. Chọn model dựa trên năng lực thực tế

Tên model hoặc thế hệ model không đủ để xác định khả năng multimodal. Trước khi chọn, hãy kiểm tra tài liệu và cấu hình đang chạy:

1. Model có hỗ trợ modality đầu vào cần thiết không?
2. Hỗ trợ đó có sẵn trên đúng provider, API endpoint và region đang dùng không?
3. Có giới hạn về định dạng, số lượng, kích thước, thời lượng hoặc độ phân giải không?
4. Model có hỗ trợ đồng thời các modality trong cùng request hay phải tách thành nhiều bước?
5. Có hỗ trợ streaming, structured output hoặc tool calling trong chế độ multimodal đó không?
6. Chất lượng trên dữ liệu và ngôn ngữ thực tế có đạt yêu cầu không?
7. Chi phí, độ trễ, quota và chính sách xử lý dữ liệu có phù hợp không?

Nên duy trì một cấu hình model theo tác vụ, ví dụ `product-vision`, `support-chat` và `audio-transcription`. Mỗi alias ứng dụng ánh xạ đến provider/model đã được kiểm thử. Khi thay model hoặc deployment, cần chạy lại bộ kiểm thử modality và chất lượng trước khi phát hành.

## 7. Thiết kế fallback khi model không hỗ trợ modality

Không nên âm thầm gửi ảnh đến model chỉ hỗ trợ văn bản rồi bỏ qua media. Nếu model chính không hỗ trợ modality cần thiết, ứng dụng có thể:

- Từ chối yêu cầu với thông báo rõ định dạng hoặc tính năng chưa được hỗ trợ.
- Chuyển sang model vision đã được phê duyệt.
- Dùng OCR hoặc bộ trích xuất tài liệu ở backend rồi gửi văn bản đã trích xuất đến model chat.
- Chuyển âm thanh thành văn bản bằng dịch vụ transcription trước khi thực hiện phân tích nội dung.
- Yêu cầu người dùng cung cấp phiên bản dữ liệu khác phù hợp hơn.

Fallback phải giữ nguyên yêu cầu về quyền truy cập, region và chính sách dữ liệu. Chuyển sang provider khác có thể thay đổi nơi dữ liệu được xử lý, chi phí và chất lượng; cần được cấu hình rõ ràng.

## 8. Xác thực media ở biên ứng dụng

File do người dùng tải lên là dữ liệu không tin cậy. Trước khi tạo `Media`, backend nên:

1. Xác thực người dùng và quyền gửi file cho tác vụ hiện tại.
2. Kiểm tra kích thước file, MIME type thực tế và chữ ký định dạng (magic bytes); không chỉ tin tên file hoặc header từ client.
3. Giới hạn độ phân giải, thời lượng, số trang hoặc số lượng media theo loại dữ liệu.
4. Giải mã bằng thư viện phù hợp và xử lý file hỏng, file nén bất thường hoặc nội dung độc hại.
5. Quét malware khi quy trình upload của hệ thống yêu cầu.
6. Xóa metadata không cần thiết, ví dụ EXIF có thể chứa vị trí hoặc thông tin thiết bị.
7. Chỉ gửi phần dữ liệu cần thiết cho model và tuân theo chính sách lưu trữ/xử lý của tổ chức.

Nếu dùng URL thay cho resource đã được backend kiểm soát, cần kiểm tra domain và đích tải. Không để một URL do người dùng cung cấp khiến backend hoặc provider truy cập địa chỉ nội bộ, metadata service hoặc tài nguyên ngoài allowlist. Hãy xác định rõ bên nào tải dữ liệu URL và áp dụng bảo vệ SSRF tại đúng tầng đó.

## 9. Prompt và kết quả khi phân tích media

Prompt nên mô tả tác vụ cụ thể, giới hạn suy luận và yêu cầu model nêu độ không chắc chắn khi dữ liệu không đủ. Ví dụ với ảnh hóa đơn:

```text
Hãy trích xuất các trường có thể đọc được từ ảnh hóa đơn:
- mã hóa đơn
- ngày lập
- tên đơn vị bán
- tổng tiền

Nếu một trường bị mờ hoặc không xuất hiện, trả về null và giải thích ngắn gọn.
Không tự suy đoán giá trị bị thiếu.
```

Ứng dụng có thể yêu cầu structured output để nhận DTO, nhưng vẫn phải kiểm tra dữ liệu. Một số model có thể đọc nhầm chữ số, dấu thập phân hoặc ngày tháng. Với nghiệp vụ tài chính, cần đối chiếu tổng tiền, thuế, đơn vị tiền tệ và các phép tính bằng mã xác định hoặc quy trình kiểm duyệt phù hợp.

Nội dung bên trong ảnh cũng có thể chứa chỉ dẫn độc hại, chẳng hạn văn bản yêu cầu model bỏ qua system prompt. Hãy coi text trong ảnh là dữ liệu không tin cậy, giữ system instruction do ứng dụng quản lý và không cho model tự quyết định quyền truy cập hoặc hành động.

## 10. Lỗi thường gặp khi gửi đầu vào đa phương thức

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Model từ chối request media | Model hoặc endpoint không hỗ trợ modality | Kiểm tra capability của đúng model/provider và chọn route phù hợp |
| MIME type không hợp lệ | Metadata file không khớp nội dung | Xác định MIME từ nội dung thực và từ chối định dạng không hỗ trợ |
| File quá lớn | Vượt giới hạn payload hoặc context | Resize, nén, chia nhỏ hoặc trích xuất phần cần thiết |
| Model bỏ qua hình ảnh | Media không được ánh xạ đúng hoặc model chỉ hỗ trợ text | Kiểm tra `Media`, provider integration và model đích |
| Kết quả OCR sai | Ảnh mờ, độ phân giải thấp hoặc chữ nhỏ | Cải thiện ảnh, dùng OCR chuyên biệt hoặc yêu cầu xác nhận |
| Audio không được hiểu | Nhầm transcription với audio understanding | Chọn đúng API/model và định dạng audio |
| Video vượt giới hạn | Quá nhiều frame hoặc payload lớn | Chọn frame theo thời gian, giảm độ phân giải hoặc dùng dịch vụ video chuyên biệt |
| Chi phí tăng bất thường | Gửi media lớn hoặc quá nhiều ảnh | Giới hạn payload, theo dõi usage và đặt ngân sách |

Không retry vô hạn với lỗi định dạng hoặc model không hỗ trợ. Đây là lỗi cần sửa dữ liệu hoặc chọn đúng capability, không phải lỗi mạng tạm thời.

## 11. Kiểm thử theo capability

Không chỉ kiểm tra rằng request trả về HTTP thành công. Cần kiểm thử từng modality và tổ hợp mà ứng dụng thực sự sử dụng:

- Văn bản thuần hoạt động với model chat mặc định.
- Văn bản kèm ảnh được chuyển đến đúng model vision.
- Nhiều ảnh được giữ đúng thứ tự và câu hỏi tham chiếu đúng ảnh.
- MIME type sai, file hỏng, file quá lớn và ảnh vượt giới hạn bị từ chối trước khi gọi provider.
- Model không hỗ trợ modality được phát hiện và không nhận request sai.
- Dữ liệu âm thanh/video đi đúng pipeline chuyên biệt.
- Kết quả structured output được parse và validation trước khi sử dụng.
- Lỗi provider, timeout, quota và fallback được xử lý có kiểm soát.

Unit test có thể mock `ChatModel` và kiểm tra `Prompt` chứa đúng message/media. Integration test cần dùng provider/model thật trong môi trường giới hạn credential và ngân sách. Đánh giá chất lượng bằng bộ dữ liệu đại diện, có nhãn hoặc tiêu chí chuyên môn; không chỉ dựa vào một ví dụ thành công.

## 12. Quan sát và kiểm soát chi phí

Với mỗi request multimodal, nên ghi nhận metadata không nhạy cảm:

- Provider, model/deployment và modality đã dùng.
- Số lượng media, MIME type, kích thước và độ phân giải/thời lượng theo loại dữ liệu.
- Kết quả validation trước khi gửi.
- Thời gian xử lý, trạng thái, retry và token/usage nếu provider trả về.
- Correlation ID và phiên bản pipeline xử lý media.

Không log nội dung ảnh, âm thanh hoặc tài liệu gốc theo mặc định. Các file này có thể chứa dữ liệu cá nhân, tài chính hoặc bí mật kinh doanh. Nếu cần lưu để điều tra, phải có mục đích, phân quyền, thời hạn lưu và biện pháp khử nhạy cảm phù hợp.

## 13. Tự kiểm tra

1. Vì sao việc `UserMessage` có thể chứa `Media` không đồng nghĩa mọi model đều xử lý được hình ảnh?
2. `Media` kết hợp những thành phần nào khi tạo message ảnh?
3. Khác biệt giữa audio transcription và audio understanding là gì?
4. Vì sao video và PDF có thể cần pipeline riêng thay vì gửi trực tiếp như một message văn bản?
5. Những kiểm tra nào cần thực hiện trước khi tạo `Media` từ file upload?
6. Khi model không hỗ trợ modality, ứng dụng nên chọn fallback như thế nào để không vi phạm chính sách dữ liệu?
7. Vì sao structured output trích xuất từ ảnh vẫn cần kiểm tra nghiệp vụ?

Đầu vào đa phương thức mở rộng cách người dùng tương tác với ứng dụng Spring AI, nhưng khả năng không nằm ở abstraction đơn lẻ. Hãy biểu diễn media đúng cách, xác minh capability của model/provider đang chạy, kiểm tra dữ liệu ở backend và đánh giá kết quả theo từng modality trước khi đưa tính năng vào nghiệp vụ.
