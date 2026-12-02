# Đọc kết quả chứa văn bản hoặc dữ liệu phương tiện

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt nội dung văn bản, metadata và dữ liệu phương tiện trong kết quả từ mô hình.
- Đọc phần văn bản từ `ChatResponse`, `Generation` và `AssistantMessage`.
- Nhận biết khi provider trả tham chiếu media, dữ liệu nhị phân hoặc cấu trúc đa phương thức riêng.
- Xử lý kết quả ảnh hoặc audio qua API tương ứng của Spring AI khi provider hỗ trợ.
- Kiểm tra MIME type, kích thước, nguồn dữ liệu và quyền sử dụng trước khi lưu hoặc hiển thị media.
- Thiết kế xử lý response hỗn hợp và kiểm thử các trường hợp thiếu, lỗi hoặc không đúng định dạng.

## 1. Kết quả đa phương thức có thể gồm những gì?

Một lần gọi mô hình có thể tạo ra nội dung văn bản, dữ liệu phương tiện hoặc metadata mô tả quá trình sinh. Cách biểu diễn phụ thuộc loại model, endpoint và adapter của provider.

Các dạng kết quả thường gặp:

| Dạng | Ví dụ | Cách ứng dụng xử lý |
| --- | --- | --- |
| Văn bản | Câu trả lời, mô tả ảnh, bản tóm tắt audio. | Đọc text, kiểm tra nội dung rồi hiển thị hoặc chuyển sang bước nghiệp vụ. |
| Tham chiếu media | URL ảnh hoặc URI do provider trả về. | Kiểm tra nguồn, thời hạn, quyền truy cập và chính sách tải dữ liệu. |
| Dữ liệu nhị phân | Bytes hoặc chuỗi Base64 của ảnh/audio. | Giải mã có giới hạn, xác minh định dạng và lưu trữ an toàn. |
| Các phần nội dung có kiểu | Một response gồm text và một hoặc nhiều content part. | Duyệt từng phần theo kiểu, giữ thứ tự và metadata nếu API hỗ trợ. |
| Metadata | Model ID, finish reason, token usage hoặc thông tin provider. | Theo dõi, chẩn đoán và kiểm soát vận hành; không hiển thị như nội dung trả lời. |

Không phải mọi `ChatModel` đều trả được tất cả các dạng trên. Một số API chat chỉ trả văn bản và metadata; tác vụ tạo ảnh, tạo audio hoặc chuyển giọng nói thành văn bản có thể dùng abstraction riêng như `ImageModel`, `AudioModel` hoặc API chuyên biệt của provider.

Vì vậy, trước khi đọc response, cần biết ứng dụng đang gọi loại model và endpoint nào. Không suy ra rằng một model nhận được ảnh đầu vào thì cũng có thể sinh ảnh đầu ra.

## 2. Cấu trúc phản hồi ChatResponse

Trong luồng chat thông thường của Spring AI, `ChatModel` trả về `ChatResponse`. Response chứa các generation do model tạo ra cùng metadata ở cấp response. Mỗi generation có output là một `AssistantMessage`.

Luồng truy cập phổ biến:

```text
ChatResponse
    └── Generation
          └── AssistantMessage
                ├── text/content
                └── message metadata (nếu có)
```

Ví dụ đọc nội dung văn bản:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

ChatResponse response = chatModel.call(prompt);
Generation generation = response.getResult();
AssistantMessage output = generation.getOutput();
String text = output.getText();
```

`getResult()` thường được dùng khi ứng dụng cần generation được chọn. Nếu cần xử lý nhiều lựa chọn do provider trả về, hãy xem danh sách results/generations và semantics của model. Không giả định mọi provider đều trả nhiều generation hoặc hỗ trợ cùng một cách chọn.

`ChatResponse` cũng có metadata phục vụ theo dõi như thông tin model hoặc usage nếu adapter cung cấp. Metadata không phải phần văn bản người dùng yêu cầu. Hãy đọc nó qua API của phiên bản Spring AI đang dùng và kiểm tra trường có thể vắng mặt.

## 3. Đọc văn bản một cách an toàn

Trong một luồng chat chỉ trả text, có thể dùng `ChatClient` để lấy nội dung trực tiếp:

```java
String answer = chatClient.prompt()
        .user("Tóm tắt nội dung sau thành ba ý chính: " + documentText)
        .call()
        .content();
```

Nếu cần cả text và metadata, hãy lấy response thay vì chỉ lấy `.content()`:

```java
ChatResponse response = chatClient.prompt()
        .user("Giải thích ngắn gọn nội dung này.")
        .call()
        .chatResponse();

String answer = response.getResult().getOutput().getText();
```

API cụ thể để lấy `ChatResponse` có thể thay đổi theo phiên bản Spring AI. Hãy kiểm tra method chain trong Javadoc của dependency đang dùng. Trong mọi trường hợp, nên kiểm tra response, generation và text có tồn tại trước khi sử dụng.

Ví dụ kiểm tra null và chuỗi rỗng:

```java
if (response == null || response.getResult() == null
        || response.getResult().getOutput() == null) {
    throw new IllegalStateException("Model không trả generation hợp lệ");
}

String text = response.getResult().getOutput().getText();
if (text == null || text.isBlank()) {
    throw new IllegalStateException("Model không trả nội dung văn bản");
}
```

Đầu ra có thể chứa Markdown hoặc nội dung do model sinh. Nếu giao diện render HTML, cần encode hoặc sanitize theo ngữ cảnh; không chèn trực tiếp HTML không tin cậy vào trang.

## 4. Phân biệt text với metadata

Một response có thể chứa thông tin phục vụ vận hành bên cạnh nội dung chính:

- Model hoặc deployment thực sự xử lý request.
- Finish reason hoặc trạng thái kết thúc generation.
- Token usage đầu vào và đầu ra nếu provider trả.
- Thông tin định danh request từ provider.
- Metadata riêng do adapter ánh xạ.

Các trường này có thể khác nhau giữa provider và phiên bản. Một số trường không có nếu endpoint không trả hoặc adapter không ánh xạ.

Không nối metadata vào câu trả lời người dùng. Thay vào đó, chuyển các trường cần thiết thành log hoặc metric có cấu trúc. Tránh ghi API key, authorization header, raw prompt hay media bytes vào log.

## 5. Kết quả có tham chiếu media hoặc dữ liệu nhị phân

Với ảnh hoặc audio được tạo ra, provider có thể trả một trong các dạng:

- URL đến tài nguyên do dịch vụ lưu trữ.
- Chuỗi Base64 chứa dữ liệu nhị phân.
- Một object hoặc content part có kiểu mà adapter/provider định nghĩa.
- Một mã định danh để ứng dụng lấy tài nguyên qua API khác.

Không có một quy tắc chung rằng mọi media đều nằm trong `AssistantMessage.getText()` hoặc mọi `ChatResponse` đều có một danh sách media giống nhau. Cần xem kiểu response cụ thể mà provider integration trả về. Nếu API chat không biểu diễn media đầu ra trong abstraction chung, hãy dùng API chuyên biệt của modality đó hoặc adapter có hỗ trợ.

Khi nhận URL, đừng mặc định URL là công khai, tồn tại lâu dài hoặc có thể truy cập từ trình duyệt người dùng. URL có thể hết hạn, yêu cầu credential hoặc chỉ có hiệu lực trong mạng của provider.

Khi nhận Base64, đừng giải mã trước khi kiểm tra giới hạn kích thước. Dữ liệu lớn có thể tiêu tốn nhiều bộ nhớ và gây từ chối dịch vụ.

## 6. Đọc kết quả tạo ảnh qua ImageModel

Trong Spring AI, tác vụ tạo ảnh thường dùng `ImageModel` và các kiểu `ImagePrompt`/`ImageResponse`, thay vì giả định `ChatModel` trả bytes ảnh trong nội dung chat.

Ví dụ tối giản:

```java
import org.springframework.ai.image.Image;
import org.springframework.ai.image.ImageModel;
import org.springframework.ai.image.ImagePrompt;
import org.springframework.ai.image.ImageResponse;

public Image generate(String description) {
    ImageResponse response = imageModel.call(
            new ImagePrompt(description));

    if (response == null || response.getResult() == null
            || response.getResult().getOutput() == null) {
        throw new IllegalStateException("Image provider không trả ảnh");
    }

    return response.getResult().getOutput();
}
```

`Image` có thể cung cấp URL hoặc dữ liệu Base64 tùy provider và cấu hình. Ví dụ kiểm tra hai dạng thường gặp:

```java
Image image = generate("Một phong cảnh núi vào buổi sáng");

String imageUrl = image.getUrl();
String imageBase64 = image.getB64Json();

if (imageUrl == null && imageBase64 == null) {
    throw new IllegalStateException("Image response không có URL hoặc Base64");
}
```

API tạo ảnh và tên phương thức có thể thay đổi theo phiên bản Spring AI/provider. Hãy xác nhận output thực tế của model. Một số provider chỉ trả URL, một số trả Base64 hoặc một kiểu tham chiếu khác.

Không nên trả trực tiếp URL nội bộ hoặc dữ liệu Base64 lớn cho mọi client. Có thể lưu media vào object storage do ứng dụng quản lý, sau đó cấp URL có thời hạn và quyền truy cập phù hợp.

## 7. Xử lý audio và các modality khác

Audio có thể xuất hiện dưới nhiều dạng: bản chép lời dạng text, audio bytes, URL tham chiếu hoặc response có metadata về codec, sample rate và thời lượng. Tạo audio, nhận dạng giọng nói và xử lý audio đầu vào có thể là các tác vụ khác nhau với abstraction riêng.

Khi nhận kết quả audio, ứng dụng cần biết:

- Định dạng container và codec, ví dụ WAV, MP3 hoặc định dạng riêng của provider.
- Sample rate, số kênh và thời lượng nếu có.
- Dữ liệu là bytes, Base64 hay URL.
- Giới hạn kích thước, thời gian và quyền truy cập.
- Nội dung có phải bản chép lời hay audio được tạo ra.

Không coi transcript là dữ liệu audio gốc. Transcript có thể mất ngữ điệu, âm thanh nền hoặc thông tin không được nhận dạng. Nếu nghiệp vụ cần lưu bản ghi, cần lưu audio và transcript theo chính sách dữ liệu riêng.

Video hoặc các modality mới hơn có thể dùng danh sách frame, timestamp hoặc tham chiếu tài nguyên. Chỉ xử lý khi provider và adapter công bố schema cụ thể; không tự suy đoán cấu trúc từ một trường text.

## 8. Xử lý response hỗn hợp gồm text và media

Một tác vụ đa phương thức có thể cần cả lời giải thích và một tài nguyên media. Ví dụ, ứng dụng tạo ảnh sản phẩm rồi trả thêm mô tả cho giao diện.

Ở tầng ứng dụng, nên chuẩn hóa kết quả thành DTO có kiểu rõ ràng:

```java
public record GeneratedAssetResponse(
        String description,
        String mediaType,
        String mediaUrl,
        String modelId) {
}
```

Service có thể kết hợp text từ một response chat với media từ API tạo ảnh, rồi trả DTO này cho controller. DTO là hợp đồng do ứng dụng sở hữu; nó không có nghĩa provider phải trả đúng một JSON object có cùng cấu trúc.

Nếu provider trả nhiều content part trong một response, cần duyệt từng part theo kiểu và giữ thứ tự nếu thứ tự có ý nghĩa. Không ép tất cả part thành chuỗi bằng `toString()`: cách đó có thể làm mất MIME type, bytes, timestamp hoặc metadata.

Nếu adapter không cung cấp API chung để đọc một loại part, hãy đặt phần giải mã trong adapter/provider-specific service. Tầng nghiệp vụ nên nhận một kiểu DTO ổn định để không phụ thuộc trực tiếp vào schema của từng nhà cung cấp.

## 9. Kiểm tra MIME type, kích thước và nội dung

MIME type do provider hoặc nguồn bên ngoài cung cấp chỉ là metadata khai báo. Không nên tin nó tuyệt đối. Trước khi lưu hoặc phân phối media, cần kiểm tra:

1. MIME type có nằm trong allowlist của ứng dụng không?
2. Kích thước bytes có nằm dưới giới hạn không?
3. Định dạng thực tế có khớp với loại dữ liệu được khai báo không?
4. File có thể được giải mã bằng thư viện phù hợp không?
5. Nội dung có vượt chính sách an toàn, quyền sử dụng hoặc bản quyền không?
6. Có metadata hoặc payload thừa cần loại bỏ không?

Với ảnh, nên kiểm tra signature/decoder và giới hạn chiều rộng, chiều cao, số pixel. Với audio, kiểm tra codec, thời lượng và kích thước. Không chỉ dựa vào phần mở rộng file.

Khi lưu media, tạo tên file do ứng dụng quản lý thay vì dùng trực tiếp tên file do model hoặc người dùng cung cấp. Không cho phép payload quyết định đường dẫn ghi trên filesystem.

## 10. An toàn khi tải media từ URL

Nếu provider trả URL và ứng dụng cần tải nội dung về, cần coi URL đó là đầu vào không đáng tin cậy. Không tải URL tùy ý mà không kiểm tra, vì có thể dẫn đến SSRF hoặc truy cập mạng nội bộ.

Các biện pháp nên áp dụng:

- Chỉ cho phép scheme cần thiết như HTTPS.
- Dùng allowlist host của provider nếu mô hình triển khai cho phép.
- Chặn địa chỉ loopback, link-local, private network và địa chỉ metadata cloud.
- Kiểm tra DNS và địa chỉ đích sau redirect; giới hạn hoặc tắt redirect.
- Đặt timeout kết nối/đọc, giới hạn số byte và giới hạn số lần tải.
- Không chuyển tiếp cookie hoặc credential nội bộ đến host chưa xác minh.
- Xác minh MIME type và nội dung sau khi tải.

Nếu URL là signed URL có thời hạn, tránh ghi nó vào log hoặc chia sẻ công khai. Khi cần cho client truy cập, ưu tiên proxy qua service có kiểm soát hoặc tạo URL lưu trữ do ứng dụng quản lý.

## 11. Xử lý dữ liệu Base64

Base64 là cách biểu diễn bytes dưới dạng ký tự. Nó không mã hóa bảo mật và cũng không xác nhận nội dung an toàn.

Một luồng xử lý an toàn:

1. Kiểm tra chuỗi Base64 có tồn tại và độ dài không vượt giới hạn.
2. Giải mã bằng decoder chuẩn, xử lý lỗi ký tự không hợp lệ.
3. Kiểm tra số byte sau giải mã.
4. Xác định định dạng thực tế bằng signature hoặc decoder.
5. Lưu file với tên và vị trí do ứng dụng kiểm soát.
6. Gắn metadata về nguồn, model và thời điểm tạo nếu cần truy vết.

Không ghi toàn bộ chuỗi Base64 vào log, database text field hoặc event analytics nếu chỉ cần lưu media. Lưu bytes vào object storage hoặc kho file phù hợp và giữ metadata/URI trong database.

## 12. Lỗi thường gặp khi đọc media response

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Text rỗng nhưng request thành công | Model chỉ trả media hoặc adapter không ánh xạ nội dung thành text. | Kiểm tra response type và API modality đang gọi. |
| Không có URL | Provider trả Base64 hoặc kiểu tham chiếu khác. | Kiểm tra các trường output được provider hỗ trợ. |
| Base64 không giải mã được | Response bị cắt, sai encoding hoặc trường không phải Base64 thuần. | Kiểm tra schema, finish reason và giới hạn response. |
| URL hết hạn hoặc 403 | URL có thời hạn hoặc cần quyền truy cập. | Tải trong thời gian hiệu lực theo credential hợp lệ hoặc tạo lại tài nguyên. |
| MIME type không khớp | Provider khai báo sai, gateway biến đổi hoặc payload không đúng định dạng. | Kiểm tra signature/decoder và từ chối nếu không an toàn. |
| Ảnh/audio quá lớn | Kích thước vượt giới hạn ứng dụng hoặc bộ nhớ. | Giới hạn bytes, kích thước, thời lượng và concurrency. |
| Metadata thiếu | Provider không trả hoặc adapter không ánh xạ. | Coi trường tùy chọn là chưa biết; không tự tạo giá trị. |
| Có text nhưng thiếu media | Model không hỗ trợ modality đầu ra hoặc endpoint chỉ trả text. | Xác minh capability và chọn API/model phù hợp. |

Phân biệt lỗi provider với lỗi giải mã phía ứng dụng. Provider có thể trả response thành công nhưng ứng dụng vẫn thất bại khi tải URL, giải mã Base64 hoặc kiểm tra MIME type.

## 13. Kiểm thử response văn bản và media

Nên có kiểm thử riêng cho từng loại output:

| Loại test | Trường hợp cần kiểm tra |
| --- | --- |
| Chat text | Response có generation, text rỗng, nhiều generation và metadata thiếu. |
| Image response | Có URL, có Base64, thiếu cả hai, MIME type không hợp lệ và payload quá lớn. |
| Audio response | Codec được hỗ trợ, bytes rỗng, thời lượng vượt giới hạn và transcript thiếu. |
| Mixed response | Thứ tự part, text/media cùng tồn tại, part không hỗ trợ và metadata riêng. |
| URL retrieval | Host không được phép, redirect, timeout, response quá lớn và MIME mismatch. |
| Base64 | Chuỗi hợp lệ, chuỗi lỗi, dữ liệu bị cắt và vượt giới hạn bytes. |

Unit test nên dùng response fixture hoặc mock adapter để không gọi provider thật. Integration test kiểm tra schema thực tế qua endpoint test. Với model/provider thật, chỉ chạy những test cần thiết, quản lý credential an toàn và không lưu media người dùng nếu chưa có quyền.

## 14. Theo dõi và quản lý vòng đời media

Đối với mỗi tài nguyên media, có thể lưu metadata cần thiết như:

- ID do ứng dụng tạo.
- Provider, model và request/correlation ID.
- MIME type đã xác minh.
- Kích thước bytes, kích thước ảnh hoặc thời lượng audio.
- Thời điểm tạo, thời hạn lưu trữ và quyền truy cập.
- URI trong kho lưu trữ do ứng dụng quản lý.

Không lưu signed URL đã hết hạn như định danh lâu dài. Nếu provider chỉ cung cấp URL tạm thời, hãy tải và lưu theo chính sách cho phép hoặc yêu cầu tạo lại khi cần.

Thiết lập retention và xóa dữ liệu phù hợp với loại media. Hình ảnh, giọng nói và video có thể chứa thông tin cá nhân hoặc dữ liệu nhạy cảm; quyền truy cập, mã hóa khi lưu và audit log cần được cân nhắc theo chính sách của hệ thống.

## 15. Ghi nhớ

Kết quả đa phương thức có thể gồm text, metadata, URL, Base64 hoặc content part có kiểu. Với chat thông thường, đọc text qua `ChatResponse` → `Generation` → `AssistantMessage`. Với tạo ảnh hoặc audio, dùng abstraction/API tương ứng khi provider hỗ trợ và đọc đúng kiểu response của nó.

Không giả định mọi `ChatResponse` có media bytes hoặc mọi model hỗ trợ cùng modality. Hãy xác minh schema theo provider, kiểm tra MIME type và kích thước, tải URL với kiểm soát SSRF, giải mã Base64 có giới hạn và chuẩn hóa response thành DTO do ứng dụng sở hữu. Cấu trúc hợp lệ không đồng nghĩa nội dung an toàn hoặc có quyền sử dụng.

## Câu hỏi tự kiểm tra

1. `ChatResponse`, `Generation` và `AssistantMessage` liên hệ với nhau như thế nào?
2. Vì sao không thể giả định mọi media đầu ra đều nằm trong `AssistantMessage.getText()`?
3. Khi nào nên dùng `ImageModel` thay vì `ChatModel`?
4. Cần kiểm tra gì trước khi tải media từ URL do provider trả về?
5. Vì sao Base64 không phải cơ chế mã hóa bảo mật?
6. Tại sao cần phân biệt DTO của ứng dụng với schema response riêng của provider?
