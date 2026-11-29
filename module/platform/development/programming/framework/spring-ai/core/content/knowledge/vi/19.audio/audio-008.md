# Kết hợp nhận dạng, xử lý bằng LLM và tổng hợp giọng nói

Một trợ lý giọng nói thường cần thực hiện ba công việc liên tiếp: chuyển lời nói của người dùng thành văn bản, dùng mô hình ngôn ngữ lớn (LLM) để hiểu yêu cầu và tạo câu trả lời, rồi chuyển câu trả lời đó thành giọng nói. Trong Spring AI, ứng dụng có thể kết hợp API nhận dạng âm thanh, `ChatClient` và API tổng hợp giọng nói để xây dựng pipeline này.

Ba công đoạn có đầu vào, đầu ra và giới hạn riêng. Nhận dạng âm thanh có thể nghe nhầm tên riêng hoặc số liệu; LLM có thể suy luận sai hoặc tạo câu trả lời quá dài; tổng hợp giọng nói có thể không hỗ trợ ngôn ngữ, giọng đọc hoặc định dạng mà sản phẩm mong muốn. Vì vậy, ứng dụng cần kiểm tra dữ liệu ở giữa từng bước và quản lý lỗi theo từng dịch vụ.

## 1. Kiến trúc pipeline giọng nói

Luồng cơ bản gồm ba mô hình hoặc dịch vụ chuyên biệt:

```mermaid
flowchart TD
    A[Người dùng gửi audio] --> B[Backend xác thực file và quyền]
    B --> C[AudioTranscriptionModel]
    C --> D[Văn bản nhận dạng]
    D --> E[Kiểm tra và chuẩn hóa transcript]
    E --> F[ChatClient / LLM]
    F --> G[Văn bản câu trả lời]
    G --> H[Kiểm tra nội dung và độ dài]
    H --> I[TextToSpeechModel]
    I --> J[Audio response]
    J --> K[Trả audio hoặc lưu trữ có kiểm soát]
```

| Công đoạn | API Spring AI | Đầu vào | Đầu ra |
| --- | --- | --- | --- |
| Nhận dạng lời nói (speech-to-text, STT) | `AudioTranscriptionModel` | Resource chứa audio và tùy chọn nhận dạng | `AudioTranscriptionResponse`, thường có transcript văn bản |
| Hiểu yêu cầu và tạo câu trả lời | `ChatClient` hoặc `ChatModel` | System/user message, transcript và ngữ cảnh cần thiết | Văn bản do LLM sinh |
| Tổng hợp giọng nói (text-to-speech, TTS) | `TextToSpeechModel` | Văn bản cùng tùy chọn giọng đọc | `TextToSpeechResponse`, thường chứa byte audio |

Đây là pipeline tách rời. Mỗi bước có thể dùng model hoặc provider khác nhau, vì vậy ứng dụng có thể thay dịch vụ nhận dạng mà không phải thay logic hội thoại hoặc dịch vụ tổng hợp giọng nói. Đổi lại, backend phải điều phối các bước và xử lý lỗi giữa chúng.

## 2. Nhận dạng lời nói thành văn bản

Spring AI cung cấp `AudioTranscriptionModel` để gọi model nhận dạng âm thanh. `AudioTranscriptionPrompt` mang resource audio và có thể kèm tùy chọn riêng của provider.

Ví dụ gọi model nhận dạng:

```java
import org.springframework.ai.audio.transcription.AudioTranscriptionModel;
import org.springframework.ai.audio.transcription.AudioTranscriptionPrompt;
import org.springframework.ai.audio.transcription.AudioTranscriptionResponse;
import org.springframework.core.io.Resource;

AudioTranscriptionResponse response = transcriptionModel.call(
        new AudioTranscriptionPrompt(audioResource)
);

String transcript = response.getResult().getOutput();
```

`audioResource` có thể được tạo từ file đã tải lên hoặc một resource được backend quản lý. Ví dụ tập trung vào API chung; định dạng audio, model nhận dạng và tùy chọn như ngôn ngữ hay response format phụ thuộc provider.

Với OpenAI integration, ứng dụng có thể cấu hình model transcription và các tùy chọn được hỗ trợ qua cấu hình provider. Ví dụ minh họa:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      audio:
        transcription:
          options:
            model: ${OPENAI_TRANSCRIPTION_MODEL:whisper-1}
            language: vi
```

Tên property, model ID và tập tùy chọn cần đối chiếu với phiên bản Spring AI cùng API provider đang sử dụng. `whisper-1` chỉ là giá trị ví dụ; không phải model transcription duy nhất hoặc luôn phù hợp cho mọi tài khoản. Nếu provider hỗ trợ chỉ định ngôn ngữ, đặt ngôn ngữ có thể cải thiện kết quả trong một số trường hợp, nhưng không thay thế bước kiểm tra transcript.

## 3. Kiểm tra transcript trước khi đưa vào LLM

Transcript là kết quả nhận dạng máy, không phải bản ghi chính xác tuyệt đối. Tiếng ồn, giọng địa phương, từ chuyên ngành, tên riêng, số điện thoại, địa chỉ và số tiền có thể bị nhận dạng sai.

Trước khi gửi transcript đến LLM, ứng dụng nên:

- Kiểm tra transcript không null, không rỗng và nằm trong giới hạn độ dài.
- Chuẩn hóa khoảng trắng và các ký tự điều khiển không cần thiết.
- Giữ nguyên những giá trị nhạy cảm với sai số như mã đơn, số tiền, ngày tháng; yêu cầu người dùng xác nhận nếu độ chính xác quan trọng.
- Phân biệt câu nói của người dùng với metadata do ứng dụng bổ sung.
- Không tự sửa các tên riêng hoặc con số quan trọng khi chưa có căn cứ.
- Cho phép người dùng xem hoặc sửa transcript trong các quy trình có rủi ro cao.

Ví dụ, câu nói “chuyển khoản một triệu hai trăm nghìn” có thể bị nhận dạng sai thành “mười hai triệu”. Với nghiệp vụ thanh toán, không được coi transcript là lệnh đã xác nhận. Backend phải áp dụng quy trình xác nhận và kiểm tra hạn mức độc lập.

## 4. Dùng ChatClient để hiểu yêu cầu và tạo câu trả lời

Sau khi transcript được kiểm tra, ứng dụng có thể truyền nó vào `ChatClient` như một user message. System message xác định vai trò và giới hạn của trợ lý:

```java
import org.springframework.ai.chat.client.ChatClient;

String answer = chatClient.prompt()
        .system("""
                Bạn là trợ lý hỗ trợ khách hàng.
                Trả lời ngắn gọn, tự nhiên và phù hợp để đọc thành tiếng.
                Chỉ sử dụng dữ kiện được ứng dụng cung cấp.
                Nếu yêu cầu chưa rõ, hãy hỏi lại thay vì tự suy đoán.
                """)
        .user(user -> user
                .text("Yêu cầu đã được nhận dạng từ lời nói của người dùng: {transcript}")
                .param("transcript", transcript))
        .call()
        .content();
```

LLM xử lý transcript như văn bản đầu vào thông thường. Nếu cần dữ liệu nghiệp vụ, backend phải truy xuất sau khi xác thực quyền rồi mới bổ sung vào prompt. Không giao cho model quyền truy cập dữ liệu tùy ý chỉ vì yêu cầu đến từ giọng nói.

Vì câu trả lời sẽ được đọc bằng TTS, prompt nên hướng model tạo văn bản dễ nghe: câu ngắn, cấu trúc rõ, hạn chế bảng, URL dài, ký hiệu hoặc đoạn mã. Với nội dung dài, có thể yêu cầu tóm tắt và cung cấp lựa chọn xem bản đầy đủ bằng văn bản.

## 5. Tổng hợp văn bản thành giọng nói

Spring AI cung cấp `TextToSpeechModel` để chuyển văn bản thành dữ liệu audio. `TextToSpeechPrompt` mang nội dung cần đọc và có thể kèm tùy chọn như model, voice, định dạng hoặc tốc độ nếu provider hỗ trợ.

Ví dụ dùng cấu hình mặc định của provider:

```java
import org.springframework.ai.audio.speech.TextToSpeechModel;
import org.springframework.ai.audio.speech.TextToSpeechPrompt;
import org.springframework.ai.audio.speech.TextToSpeechResponse;

TextToSpeechResponse speechResponse = textToSpeechModel.call(
        new TextToSpeechPrompt(answer)
);

byte[] audioBytes = speechResponse.getResult().getOutput();
```

`audioBytes` là dữ liệu âm thanh để backend trả về hoặc lưu trữ. Định dạng thực tế phụ thuộc response format đã chọn và model/provider. Không nên tự gán `Content-Type` là MP3 nếu dữ liệu thực tế là WAV hoặc định dạng khác.

Với OpenAI integration, cấu hình TTS có thể bao gồm model, voice và response format. Ví dụ minh họa:

```yaml
spring:
  ai:
    openai:
      audio:
        speech:
          options:
            model: ${OPENAI_TTS_MODEL:tts-1}
            voice: ${OPENAI_TTS_VOICE:alloy}
            response-format: mp3
```

Model `tts-1` và voice `alloy` chỉ là giá trị ví dụ cho API hỗ trợ chúng. Tập voice, ngôn ngữ, tốc độ, model và định dạng được hỗ trợ có thể thay đổi. Hãy kiểm tra tài liệu provider và phiên bản starter thực tế trước khi đưa cấu hình vào production.

## 6. Điều phối ba bước trong một service

Có thể đóng gói pipeline vào một service để controller chỉ chịu trách nhiệm nhận file và trả response:

```java
import org.springframework.ai.audio.speech.TextToSpeechModel;
import org.springframework.ai.audio.speech.TextToSpeechPrompt;
import org.springframework.ai.audio.transcription.AudioTranscriptionModel;
import org.springframework.ai.audio.transcription.AudioTranscriptionPrompt;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.core.io.Resource;
import org.springframework.stereotype.Service;

@Service
class VoiceAssistantService {

    private final AudioTranscriptionModel transcriptionModel;
    private final ChatClient chatClient;
    private final TextToSpeechModel textToSpeechModel;

    VoiceAssistantService(
            AudioTranscriptionModel transcriptionModel,
            ChatClient chatClient,
            TextToSpeechModel textToSpeechModel) {
        this.transcriptionModel = transcriptionModel;
        this.chatClient = chatClient;
        this.textToSpeechModel = textToSpeechModel;
    }

    byte[] answerWithVoice(Resource audioResource) {
        var transcription = transcriptionModel.call(
                new AudioTranscriptionPrompt(audioResource));
        String transcript = transcription.getResult().getOutput();

        if (transcript == null || transcript.isBlank()) {
            throw new IllegalArgumentException("Không nhận dạng được nội dung lời nói.");
        }

        String answer = chatClient.prompt()
                .system("Trả lời ngắn gọn, tự nhiên và phù hợp để đọc thành tiếng.")
                .user(transcript)
                .call()
                .content();

        if (answer == null || answer.isBlank()) {
            throw new IllegalStateException("Không tạo được câu trả lời.");
        }

        var speech = textToSpeechModel.call(new TextToSpeechPrompt(answer));
        byte[] audio = speech.getResult().getOutput();

        if (audio == null || audio.length == 0) {
            throw new IllegalStateException("Dịch vụ tổng hợp không trả dữ liệu âm thanh.");
        }

        return audio;
    }
}
```

Ví dụ minh họa cách phối hợp ba abstraction. Trong ứng dụng thực tế, cần bổ sung validation file, timeout, giới hạn kích thước transcript và câu trả lời, ánh xạ lỗi từng provider, logging có kiểm soát và xác định MIME type của audio đầu ra. Nếu có nhiều cấu hình model, hãy inject đúng bean bằng qualifier thay vì dựa vào một bean mặc định duy nhất.

## 7. Trả kết quả qua HTTP

Nếu ứng dụng muốn trả file âm thanh trực tiếp, controller có thể trả `byte[]` cùng content type đúng với định dạng đã cấu hình:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

@RestController
class VoiceController {

    private final VoiceAssistantService voiceAssistantService;

    VoiceController(VoiceAssistantService voiceAssistantService) {
        this.voiceAssistantService = voiceAssistantService;
    }

    @PostMapping(
            value = "/voice/answer",
            consumes = MediaType.MULTIPART_FORM_DATA_VALUE,
            produces = "audio/mpeg")
    ResponseEntity<byte[]> answer(@RequestPart("audio") MultipartFile audio) throws Exception {
        byte[] result = voiceAssistantService.answerWithVoice(audio.getResource());

        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION, "inline; filename=answer.mp3")
                .contentType(MediaType.parseMediaType("audio/mpeg"))
                .body(result);
    }
}
```

Controller trên giả định TTS được cấu hình trả MP3. Nếu đổi response format, cần đổi `produces`, `Content-Type` và phần mở rộng file tương ứng. Trong production, không nên để `throws Exception` đi thẳng ra ngoài; hãy ánh xạ lỗi upload, transcription, LLM và TTS thành phản hồi API có cấu trúc và không lộ thông tin nội bộ.

Một API khác có thể trả cả transcript, câu trả lời văn bản và URL audio do ứng dụng quản lý. Cách này hữu ích khi giao diện cần hiển thị phụ đề cùng nút phát lại.

## 8. Đồng bộ, bất đồng bộ và độ trễ

Pipeline tuần tự có thời gian xử lý gần bằng tổng thời gian của ba bước, cộng thời gian truyền dữ liệu:

\[
T_{total} \approx T_{STT} + T_{LLM} + T_{TTS} + T_{network}
\]

Điều này có nghĩa người dùng có thể phải chờ khá lâu trước khi nghe câu trả lời. Để cải thiện trải nghiệm:

- Đo riêng thời gian nhận dạng, thời gian đến token đầu tiên của LLM, thời gian LLM hoàn tất và thời gian tổng hợp.
- Giới hạn độ dài câu trả lời cần đọc; tránh tổng hợp những đoạn văn quá dài trong một lần.
- Dùng timeout riêng cho STT, LLM và TTS.
- Có thể trả transcript hoặc trạng thái xử lý trước khi audio hoàn tất nếu giao thức sản phẩm cho phép.
- Xem xét streaming ở những API hỗ trợ, nhưng phải xác minh khả năng streaming thực tế của từng model và integration.

Các lời gọi `call()` trong ví dụ là đồng bộ và có thể blocking. Nếu endpoint dùng Spring WebFlux, không chạy các lời gọi blocking trực tiếp trên event-loop thread. Có thể dùng API reactive/streaming được hỗ trợ hoặc chuyển tác vụ blocking sang scheduler phù hợp. Nếu dùng hàng đợi xử lý nền, cần lưu trạng thái job và cho client truy vấn hoặc nhận thông báo khi hoàn tất.

## 9. Xử lý lỗi theo từng công đoạn

Không nên gom mọi lỗi thành “AI thất bại”. Xác định bước gây lỗi giúp ứng dụng chọn cách khôi phục phù hợp:

| Công đoạn | Lỗi thường gặp | Cách xử lý |
| --- | --- | --- |
| Upload/validation | File rỗng, MIME type sai, file quá lớn hoặc hỏng | Từ chối trước khi gọi provider; trả lỗi đầu vào rõ ràng |
| STT | Định dạng không hỗ trợ, audio quá dài, ngôn ngữ không phù hợp, timeout | Kiểm tra định dạng/thời lượng; yêu cầu gửi lại hoặc chọn model phù hợp |
| Transcript | Nội dung rỗng, nhận sai số hoặc tên riêng | Cho phép xác nhận/chỉnh sửa; không tự thực hiện nghiệp vụ quan trọng |
| LLM | Rate limit, lỗi provider, response rỗng hoặc không phù hợp | Retry có giới hạn với lỗi tạm thời; kiểm tra nội dung trước TTS |
| TTS | Văn bản quá dài, voice/format không hỗ trợ, lỗi tổng hợp | Rút gọn theo chính sách, chọn voice/format hợp lệ hoặc trả văn bản dự phòng |
| Trả audio | Byte rỗng, sai MIME type, client ngắt kết nối | Xác minh output và header; giải phóng tài nguyên khi hủy |

Retry từng bước một cách có chủ đích. Nếu TTS lỗi, có thể giữ transcript và câu trả lời LLM để thử lại TTS mà không cần chạy lại STT và LLM. Nếu STT lỗi do file không hợp lệ, retry cùng file không thay đổi sẽ không giải quyết được nguyên nhân.

## 10. Bảo mật, quyền riêng tư và xác nhận hành động

Audio thường chứa giọng nói, tên người, số điện thoại, địa chỉ hoặc thông tin nhạy cảm. Cần coi file audio và transcript là dữ liệu người dùng:

1. Xác thực người dùng và quyền sử dụng chức năng trước khi nhận hoặc xử lý audio.
2. Giới hạn dung lượng, thời lượng, định dạng và tần suất upload.
3. Kiểm tra MIME type thực tế, chữ ký file và khả năng giải mã; không chỉ tin phần mở rộng.
4. Chỉ gửi audio/transcript đến provider được tổ chức phê duyệt và theo chính sách dữ liệu áp dụng.
5. Không log file audio, transcript đầy đủ, API key hoặc token xác thực theo mặc định.
6. Đặt thời hạn lưu file tạm và xóa dữ liệu theo chính sách.
7. Xác thực kết quả LLM trước khi hiển thị, lưu hoặc gọi tool.

Nếu người dùng nói “hủy đơn hàng” hoặc “chuyển tiền”, pipeline nhận dạng và LLM chỉ giúp hiểu yêu cầu. Backend vẫn phải kiểm tra quyền, trạng thái, điều kiện nghiệp vụ và yêu cầu xác nhận phù hợp trước khi thực hiện. Không thực thi hành động chỉ vì transcript hoặc câu trả lời của model có vẻ rõ ràng.

## 11. Chọn ngôn ngữ, voice và định dạng đầu ra

Chất lượng trải nghiệm phụ thuộc việc các công đoạn tương thích với ngôn ngữ người dùng:

- Model STT cần nhận dạng tốt tiếng Việt, giọng vùng miền và cách đọc số/tên riêng trong dữ liệu thực tế.
- Prompt LLM nên chỉ rõ ngôn ngữ trả lời, cách đọc số, ngày giờ và từ viết tắt.
- Model TTS cần hỗ trợ ngôn ngữ và voice phù hợp; không phải voice nào cũng phát âm tiếng Việt tự nhiên.
- Định dạng đầu ra như MP3, WAV hoặc PCM cần phù hợp trình duyệt, thiết bị và giao thức truyền tải.
- Nếu dùng nhiều provider, cần chuẩn hóa metadata ngôn ngữ và định dạng ở tầng ứng dụng.

Hãy thử nghiệm với tập audio đại diện gồm nhiều tốc độ nói, tiếng ồn, giọng vùng miền và từ chuyên ngành. Đánh giá STT bằng tỷ lệ lỗi từ hoặc tiêu chí nghiệp vụ; đánh giá TTS bằng độ dễ nghe, phát âm, nhịp và độ trễ. Không dựa vào một câu thử nghiệm duy nhất.

## 12. Kiểm thử pipeline giọng nói

Nên kiểm thử từng bước độc lập trước khi kiểm thử end-to-end:

| Phạm vi | Nội dung cần kiểm tra |
| --- | --- |
| STT | File hợp lệ/không hợp lệ, ngôn ngữ, transcript rỗng, tiếng ồn, số liệu và tên riêng |
| LLM | Transcript được đưa đúng vào prompt, system instruction được giữ, câu trả lời ngắn và đúng ngôn ngữ |
| TTS | Văn bản rỗng/dài, voice, định dạng, byte audio và MIME type |
| Điều phối | Lỗi từng bước, timeout, retry đúng công đoạn, không gọi lại các bước đã thành công ngoài ý muốn |
| API | Multipart upload, content type, kích thước file, quyền truy cập và client ngắt kết nối |
| Bảo mật | Audio/transcript không bị lộ trong log, tool không vượt quyền và dữ liệu được xóa đúng hạn |

Unit test nên mock `AudioTranscriptionModel`, `ChatClient`/`ChatModel` và `TextToSpeechModel` để kiểm tra luồng điều phối mà không cần gọi dịch vụ thật. Integration test dùng credential thật cần giới hạn số lần gọi và ngân sách. Với model không tất định, đánh giá theo tiêu chí nội dung, schema và chất lượng âm thanh thay vì so sánh chuỗi trả lời hoặc waveform giống hệt.

## 13. Quan sát và quản lý chi phí

Một request giọng nói có thể tạo ra ba lần gọi model và chi phí ở mỗi dịch vụ. Ghi nhận metadata theo từng công đoạn:

- Correlation ID của request nghiệp vụ và ID riêng của từng lần gọi provider nếu có.
- Provider, model, ngôn ngữ, voice và response format.
- Thời lượng/kích thước audio đầu vào và kích thước audio đầu ra.
- Độ dài transcript và câu trả lời, token usage của LLM nếu provider trả về.
- Thời gian STT, LLM, TTS, tổng thời gian, trạng thái và số lần retry.
- Kết quả validation hoặc trạng thái cần người dùng xác nhận.

Không ghi nội dung audio hoặc transcript nhạy cảm vào metric label hay log thông thường. Dùng ID và metadata đã khử nhạy cảm để truy vết. Đặt giới hạn thời lượng audio, độ dài prompt/response, số request đồng thời và ngân sách theo người dùng/tenant.

## 14. Tự kiểm tra

1. Ba công đoạn STT, LLM và TTS có đầu vào/đầu ra khác nhau như thế nào?
2. Vì sao transcript cần được kiểm tra trước khi đưa vào LLM?
3. `AudioTranscriptionModel` và `TextToSpeechModel` đảm nhiệm vai trò gì trong Spring AI?
4. Vì sao system prompt nên hướng LLM tạo câu trả lời phù hợp để đọc thành tiếng?
5. Nếu TTS lỗi sau khi STT và LLM thành công, nên retry công đoạn nào và vì sao?
6. Vì sao không được thực hiện giao dịch chỉ dựa trên câu nói đã nhận dạng?
7. Những chỉ số nào giúp xác định công đoạn gây độ trễ lớn nhất trong pipeline?

Kết hợp nhận dạng, xử lý bằng LLM và tổng hợp giọng nói giúp ứng dụng Spring Boot xây dựng trợ lý có thể nghe và trả lời bằng âm thanh. Hãy tách ba công đoạn thành các thành phần có thể kiểm thử, xác thực transcript và response ở giữa pipeline, chọn model phù hợp với ngôn ngữ cùng định dạng, và giữ quyền kiểm soát dữ liệu cũng như hành động ở backend.
