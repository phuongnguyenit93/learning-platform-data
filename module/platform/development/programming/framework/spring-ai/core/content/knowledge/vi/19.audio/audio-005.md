# Chuyển văn bản thành giọng nói bằng Speech API

Một ứng dụng Spring Boot có thể tạo nội dung bằng LLM rồi đọc nội dung đó thành giọng nói để người dùng nghe trên web hoặc thiết bị di động. Spring AI cung cấp API Text-to-Speech (TTS) dùng chung để chuyển văn bản thành dữ liệu âm thanh. Với OpenAI Speech API, ứng dụng có thể chọn model, giọng đọc, định dạng file, tốc độ và chỉ dẫn về cách thể hiện giọng nói; cũng có thể phát audio theo luồng để người nghe bắt đầu sớm hơn khi toàn bộ file chưa được tạo xong.

Trong Spring AI 2.1, API dùng chung là `TextToSpeechModel`, `StreamingTextToSpeechModel`, `TextToSpeechPrompt` và `TextToSpeechResponse`. Các lớp cũ như `SpeechModel`, `SpeechPrompt` và `SpeechResponse` thuộc package OpenAI đã bị loại bỏ. Khi viết ứng dụng mới, nên phụ thuộc vào interface TTS dùng chung nếu không cần tính năng riêng của provider.

## 1. Text-to-Speech là gì?

Text-to-Speech chuyển một chuỗi văn bản thành tín hiệu âm thanh tổng hợp. Ví dụ, ứng dụng có thể đọc thông báo đơn hàng, hướng dẫn sử dụng, nội dung bài học hoặc câu trả lời của trợ lý AI.

Luồng cơ bản:

```text
Văn bản đầu vào
      |
      v
Kiểm tra nội dung, độ dài và quyền sử dụng
      |
      v
TextToSpeechPrompt + options
      |
      v
TextToSpeechModel / Speech API
      |
      v
Audio bytes + metadata
      |
      v
Trả file hoặc stream cho client
```

TTS khác với Speech-to-Text (STT): STT nhận âm thanh và tạo văn bản; TTS nhận văn bản và tạo âm thanh. TTS cũng khác với audio input của chat model, nơi model nghe hoặc phân tích nội dung ghi âm.

Các thành phần trong Spring AI:

| Thành phần | Vai trò |
|---|---|
| `TextToSpeechModel` | Gọi TTS đồng bộ và trả kết quả âm thanh |
| `StreamingTextToSpeechModel` | Phát kết quả âm thanh theo từng chunk |
| `TextToSpeechPrompt` | Đóng gói văn bản cùng tùy chọn TTS |
| `TextToSpeechOptions` | Interface cho các tùy chọn có thể dùng chung giữa provider |
| `TextToSpeechResponse` | Chứa kết quả audio và metadata |
| `Speech` | Biểu diễn phần kết quả audio trong response của API dùng chung |

## 2. Thêm dependency và cấu hình OpenAI Speech API

Với Spring Boot, thêm starter OpenAI của Spring AI. Dùng Spring AI BOM để quản lý phiên bản đồng bộ giữa các module.

Maven:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
```

Gradle:

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
}
```

Ví dụ controller bên dưới dùng Jakarta Bean Validation (`@Valid`, `@NotBlank`, `@Size`). Nếu ứng dụng chưa có validation provider, thêm `spring-boot-starter-validation` vào dependency.

Khai báo API key qua biến môi trường, không commit key vào Git. Ví dụ `application.yml`:

```yaml
spring:
  ai:
    model:
      audio:
        speech: openai
    openai:
      audio:
        speech:
          api-key: ${OPENAI_API_KEY}
          model: gpt-4o-mini-tts
          voice: nova
          response-format: mp3
          speed: 1.0
          instructions: "Đọc rõ ràng, thân thiện, tốc độ vừa phải."
```

`spring.ai.model.audio.speech` chọn provider được auto-configure. Với OpenAI, nhóm thuộc tính cấu hình là `spring.ai.openai.audio.speech`. Có thể dùng thuộc tính kết nối chung `spring.ai.openai.api-key`; thuộc tính riêng `spring.ai.openai.audio.speech.api-key` nếu được đặt sẽ ưu tiên cho TTS. Cách này hữu ích khi TTS và chat model cần dùng các project hoặc credential khác nhau.

Một số thuộc tính quan trọng:

| Thuộc tính | Ý nghĩa | Giá trị mặc định theo tài liệu OpenAI TTS của Spring AI 2.1 |
|---|---|---|
| `spring.ai.model.audio.speech` | Chọn auto-configuration TTS | `openai` |
| `spring.ai.openai.audio.speech.model` | Model tổng hợp giọng nói | `gpt-4o-mini-tts` |
| `spring.ai.openai.audio.speech.voice` | Giọng đọc | `alloy` |
| `spring.ai.openai.audio.speech.response-format` | Định dạng audio | `mp3` |
| `spring.ai.openai.audio.speech.speed` | Tốc độ đọc | `1.0` |
| `spring.ai.openai.audio.speech.instructions` | Chỉ dẫn về cách thể hiện giọng | Không có |
| `spring.ai.openai.audio.speech.api-key` | API key riêng cho TTS | Không có |
| `spring.ai.openai.audio.speech.base-url` | Endpoint riêng cho TTS | Endpoint OpenAI mặc định |

Các thuộc tính kết nối khác như `organization-id`, `project-id`, timeout và retry có thể được cấu hình theo nhu cầu. Kiểm tra tài liệu đúng phiên bản Spring AI đang dùng vì tên thuộc tính và danh sách model có thể thay đổi theo release.

## 3. Chọn model, voice, định dạng và tốc độ

### 3.1. Model TTS

Tài liệu OpenAI TTS của Spring AI 2.1 liệt kê các model sau:

| Model | Đặc điểm được mô tả |
|---|---|
| `gpt-4o-mini-tts` | Mặc định, tối ưu tốc độ và chi phí; hỗ trợ instructions về cách đọc |
| `gpt-4o-tts` | Hướng đến chất lượng cao hơn |
| `tts-1` | Model legacy, tối ưu tốc độ |
| `tts-1-hd` | Model legacy, tối ưu chất lượng |

Danh sách khả dụng và quyền sử dụng phụ thuộc API, tài khoản và thời điểm. Không nên chọn model chỉ dựa trên tên; hãy kiểm tra chất lượng tiếng Việt, độ trễ, chi phí và giới hạn văn bản trên dữ liệu thực tế của ứng dụng.

### 3.2. Voice

Tài liệu OpenAI liệt kê các voice như `alloy`, `echo`, `fable`, `onyx`, `nova` và `shimmer` cho các model tương ứng. Cách phát âm, sắc thái và chất lượng ngôn ngữ có thể khác nhau theo model và voice. Hãy thử một bộ câu mẫu có dấu tiếng Việt, tên riêng, số tiền, ngày tháng và thuật ngữ chuyên ngành trước khi chọn voice mặc định.

Voice preset không đảm bảo mọi từ tiếng Việt được phát âm như mong muốn. Với nội dung quan trọng, cần nghe thử, chuẩn hóa cách viết số và từ viết tắt, hoặc thay thế một số từ bằng cách viết dễ đọc hơn.

### 3.3. Định dạng âm thanh

OpenAI Speech API trong tài liệu Spring AI hỗ trợ các định dạng `mp3`, `opus`, `aac`, `flac`, `wav` và `pcm`.

| Định dạng | Khi nên cân nhắc |
|---|---|
| MP3 | Phổ biến, dễ phân phối và hỗ trợ rộng trên trình duyệt/thiết bị |
| WAV | Phù hợp khi cần PCM có header và xử lý hậu kỳ |
| PCM | Dùng trong pipeline âm thanh cần dữ liệu thô; ứng dụng phải biết sample format và sample rate |
| Opus | Hiệu quả nén tốt trong các môi trường hỗ trợ codec |
| AAC | Phù hợp một số hệ sinh thái phát media |
| FLAC | Âm thanh nén không mất dữ liệu, thường có kích thước lớn hơn MP3 |

Định dạng được chọn phải khớp với MIME type trả về cho client. Ví dụ MP3 thường dùng `audio/mpeg`, WAV dùng `audio/wav`, FLAC dùng `audio/flac`. Với PCM thô, cần công bố chính xác sample rate, bit depth và channel theo đặc tả provider; không gắn nhãn `audio/mpeg` cho dữ liệu PCM.

### 3.4. Speed và instructions

Theo tài liệu OpenAI TTS của Spring AI, `speed` có dải từ `0.25` (chậm nhất) đến `4.0` (nhanh nhất), mặc định `1.0`. Không nên tăng tốc quá cao với nội dung hướng dẫn hoặc học tập vì người nghe có thể khó theo dõi.

`instructions` mô tả cách thể hiện như thân thiện, trang trọng, vui vẻ, chậm rãi hoặc có khoảng ngắt tự nhiên. Thuộc tính này được hỗ trợ bởi model như `gpt-4o-mini-tts`; các model legacy `tts-1` và `tts-1-hd` bỏ qua chỉ dẫn này. Đây là điều khiển cách đọc, không phải cơ chế thay đổi nội dung văn bản.

## 4. Gọi TTS qua interface dùng chung

Khi dùng auto-configuration, Spring AI cung cấp bean `TextToSpeechModel`. Inject interface này giúp service ít phụ thuộc provider:

```java
import org.springframework.ai.audio.tts.TextToSpeechModel;
import org.springframework.stereotype.Service;

@Service
public class NarrationService {

    private final TextToSpeechModel textToSpeechModel;

    public NarrationService(TextToSpeechModel textToSpeechModel) {
        this.textToSpeechModel = textToSpeechModel;
    }

    public byte[] narrate(String text) {
        return textToSpeechModel.call(text);
    }
}
```

`call(String)` dùng options mặc định của model và trả về `byte[]`. Cách này phù hợp khi ứng dụng đã cấu hình model, voice, format và speed ở `application.yml`.

Nếu cần đọc metadata hoặc truyền options riêng cho một request, tạo `TextToSpeechPrompt`:

```java
import org.springframework.ai.audio.tts.TextToSpeechModel;
import org.springframework.ai.audio.tts.TextToSpeechPrompt;
import org.springframework.ai.audio.tts.TextToSpeechResponse;
import org.springframework.ai.openai.OpenAiAudioSpeechOptions;
import org.springframework.ai.openai.api.OpenAiAudioApi;
import org.springframework.stereotype.Service;

@Service
public class ConfigurableNarrationService {

    private final TextToSpeechModel textToSpeechModel;

    public ConfigurableNarrationService(TextToSpeechModel textToSpeechModel) {
        this.textToSpeechModel = textToSpeechModel;
    }

    public TextToSpeechResponse narrate(String text) {
        var options = OpenAiAudioSpeechOptions.builder()
                .model("gpt-4o-mini-tts")
                .voice(OpenAiAudioApi.SpeechRequest.Voice.NOVA)
                .responseFormat(OpenAiAudioApi.SpeechRequest.AudioResponseFormat.MP3)
                .speed(1.0)
                .instructions("Giọng đọc thân thiện, rõ ràng, ngắt nghỉ tự nhiên.")
                .build();

        var prompt = new TextToSpeechPrompt(text, options);
        return textToSpeechModel.call(prompt);
    }
}
```

`OpenAiAudioSpeechOptions` triển khai interface `TextToSpeechOptions` và bổ sung các trường riêng của OpenAI. Ví dụ này phụ thuộc OpenAI options dù service inject interface chung. Nếu muốn chuyển provider mà không đổi mã, chỉ dùng options chung và cấu hình provider ở môi trường chạy.

Lấy dữ liệu âm thanh từ response:

```java
TextToSpeechResponse response = textToSpeechModel.call(prompt);
byte[] audioBytes = response.getResult().getOutput();
var metadata = response.getMetadata();
```

`metadata` có thể khác nhau giữa provider. Không giả định mọi implementation đều trả cùng trường về request ID, rate limit hoặc usage. Kiểm tra kiểu metadata cụ thể nếu cần tính năng riêng.

## 5. Tạo REST API trả về file âm thanh

Một endpoint TTS có thể nhận văn bản qua POST và trả về file MP3. Dùng POST giúp tránh đưa văn bản dài hoặc nội dung nhạy cảm vào query string vốn có thể xuất hiện trong access log, browser history và proxy log.

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

import org.springframework.ai.audio.tts.TextToSpeechModel;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/tts")
public class TextToSpeechController {

    private final TextToSpeechModel textToSpeechModel;

    public TextToSpeechController(TextToSpeechModel textToSpeechModel) {
        this.textToSpeechModel = textToSpeechModel;
    }

    @PostMapping(value = "/synthesize", produces = "audio/mpeg")
    public ResponseEntity<byte[]> synthesize(
            @Valid @RequestBody SynthesisRequest request) {

        byte[] audio = textToSpeechModel.call(request.text());

        return ResponseEntity.ok()
                .contentType(MediaType.parseMediaType("audio/mpeg"))
                .header(HttpHeaders.CONTENT_DISPOSITION,
                        "attachment; filename=\"narration.mp3\"")
                .header(HttpHeaders.CACHE_CONTROL, "no-store")
                .body(audio);
    }

    public record SynthesisRequest(
            @NotBlank
            @Size(max = 8_000)
            String text) {
    }
}
```

Giới hạn 8.000 ký tự chỉ là ví dụ ở tầng ứng dụng, không phải giới hạn chính thức của provider. Hãy đặt ngưỡng theo giới hạn model, ngân sách token/chi phí, timeout và mục đích sử dụng. Nếu output format có thể thay đổi theo request, controller phải xác định đúng MIME type tương ứng thay vì luôn trả `audio/mpeg`.

Để trình duyệt phát trực tiếp thay vì tải xuống, có thể dùng `Content-Disposition: inline` và trả đúng `Content-Type`. Kiểm tra hỗ trợ codec trên trình duyệt và thiết bị mục tiêu.

## 6. Streaming audio với Flux

Với văn bản dài hoặc ứng dụng cần phát sớm, có thể dùng `StreamingTextToSpeechModel`. `TextToSpeechModel` cũng mở rộng interface streaming, nên bean TTS dùng chung có thể gọi `.stream(...)`:

```java
import reactor.core.publisher.Flux;
import org.springframework.ai.audio.tts.TextToSpeechModel;
import org.springframework.stereotype.Service;

@Service
public class StreamingNarrationService {

    private final TextToSpeechModel textToSpeechModel;

    public StreamingNarrationService(TextToSpeechModel textToSpeechModel) {
        this.textToSpeechModel = textToSpeechModel;
    }

    public Flux<byte[]> stream(String text) {
        return textToSpeechModel.stream(text);
    }
}
```

Nếu cần options riêng và metadata của từng phần response:

```java
import reactor.core.publisher.Flux;
import org.springframework.ai.audio.tts.TextToSpeechPrompt;
import org.springframework.ai.audio.tts.TextToSpeechResponse;
import org.springframework.ai.audio.tts.TextToSpeechOptions;

TextToSpeechOptions options = textToSpeechModel.getOptions();
TextToSpeechPrompt prompt = new TextToSpeechPrompt(text, options);
Flux<TextToSpeechResponse> responseStream = textToSpeechModel.stream(prompt);
```

Trong ví dụ thứ hai, `textToSpeechModel` được inject trong service. `getOptions()` lấy cấu hình hiện tại của provider; có thể tạo một implementation `TextToSpeechOptions` phù hợp với provider nếu cần tùy chỉnh. Metadata trong từng response có thể khác nhau giữa các nhà cung cấp.

### 6.1. REST endpoint streaming

Với Spring WebFlux, controller có thể trả `Flux<byte[]>` để framework ghi từng chunk ra response:

```java
import reactor.core.publisher.Flux;
import org.springframework.ai.audio.tts.TextToSpeechModel;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/tts")
public class StreamingTtsController {

    private final TextToSpeechModel textToSpeechModel;

    public StreamingTtsController(TextToSpeechModel textToSpeechModel) {
        this.textToSpeechModel = textToSpeechModel;
    }

    @PostMapping(value = "/stream", produces = "audio/mpeg")
    public Flux<byte[]> stream(@RequestBody SynthesisRequest request) {
        return textToSpeechModel.stream(request.text());
    }

    public record SynthesisRequest(String text) {
    }
}
```

Đoạn mã minh họa endpoint MP3 và giả định ứng dụng chạy trên WebFlux. Nếu ứng dụng dùng Spring MVC, cần kiểm tra cơ chế streaming reactive tương ứng hoặc dùng WebFlux cho endpoint này. Với định dạng thay đổi theo request, có thể trả `application/octet-stream` và truyền định dạng qua header riêng, nhưng client phải biết codec để phát đúng.

OpenAI implementation gửi audio theo chunked transfer encoding. Mỗi phần `byte[]` từ `OpenAiAudioSpeechModel` có kích thước tối đa khoảng 8 KB theo bộ đệm đọc nội bộ; chunk có thể nhỏ hơn. Chunk là phần liên tiếp của luồng dữ liệu, không phải các file MP3 độc lập. Client cần nối các byte theo đúng thứ tự hoặc đưa stream đến audio pipeline có khả năng xử lý định dạng liên tục.

### 6.2. Backpressure và hủy stream

Reactive stream cho phép downstream điều tiết lượng dữ liệu yêu cầu. Khi client ngắt kết nối hoặc hủy subscription, ứng dụng nên để quá trình stream được cancel để giải phóng kết nối và tài nguyên.

Tài liệu Spring AI lưu ý OpenAI TTS streaming giữ một thread trong thời gian response; implementation dùng scheduler `boundedElastic` chuyên biệt để tránh chiếm scheduler dùng chung. Vì vậy, cần giới hạn số stream đồng thời, đặt timeout, theo dõi thời gian phát và kiểm thử tình huống client dừng giữa chừng. Không gom toàn bộ `Flux<byte[]>` vào RAM nếu mục tiêu là phát hoặc ghi file theo luồng.

## 7. Chuẩn bị văn bản trước khi tổng hợp

Chất lượng audio phụ thuộc cả model lẫn cách viết văn bản. Một số bước tiền xử lý hữu ích:

- Chuẩn hóa khoảng trắng, xuống dòng và ký tự đặc biệt.
- Viết rõ đơn vị, ngày tháng, số tiền và mã định danh nếu cách đọc tự động dễ nhầm.
- Mở rộng từ viết tắt quan trọng hoặc dùng cách viết phiên âm đã được kiểm thử.
- Chia nội dung dài thành đoạn theo câu hoặc đoạn văn, giữ thứ tự khi ghép audio.
- Giữ dấu câu để model có tín hiệu ngắt nghỉ.
- Loại bỏ HTML, markdown syntax hoặc dữ liệu điều khiển không cần đọc.
- Không đưa thông tin bí mật hoặc nội dung không có quyền sử dụng vào request.

Không nên cắt văn bản ở vị trí bất kỳ chỉ theo số ký tự. Cắt giữa từ hoặc giữa câu có thể làm phát âm thiếu tự nhiên. Với nội dung dài, chia theo câu/đoạn, giới hạn số đoạn đang xử lý đồng thời và ghép kết quả theo đúng thứ tự. Kiểm tra giới hạn input theo tài liệu model thay vì tự đặt một giới hạn chung cho mọi provider.

Với tiếng Việt, cần thử các trường hợp có dấu, tên riêng, số điện thoại, mã đơn, ký hiệu tiền tệ, chữ viết tắt và từ tiếng Anh xen kẽ. Nếu model đọc sai một từ quan trọng, có thể dùng một lớp từ điển phát âm hoặc thay thế có kiểm soát trước khi gửi. Giữ lại bản văn gốc để hiển thị và đối chiếu với nội dung được đọc.

## 8. Chuyển provider mà giữ mã nghiệp vụ

Spring AI có API TTS dùng chung cho nhiều provider. Tài liệu 2.1 liệt kê OpenAI, ElevenLabs, Google GenAI và Qxotic jinfer (community/local). Nếu service chỉ inject `TextToSpeechModel` và dùng options chung, có thể chuyển provider bằng cấu hình mà không thay đổi phần lớn mã nghiệp vụ.

Ví dụ cấu hình theo Spring Profiles:

```yaml
# application-openai.yml
spring:
  ai:
    model:
      audio:
        speech: openai
    openai:
      audio:
        speech:
          api-key: ${OPENAI_API_KEY}
          model: gpt-4o-mini-tts
          voice: nova
          response-format: mp3
```

```yaml
# application-google.yml
spring:
  ai:
    model:
      audio:
        speech: google-genai
    google:
      genai:
        api-key: ${GOOGLE_API_KEY}
        tts:
          model: gemini-2.5-flash-tts
          voice-name: Kore
```

Kích hoạt profile bằng `SPRING_PROFILES_ACTIVE=openai` hoặc `SPRING_PROFILES_ACTIVE=google`. Tên thuộc tính của từng provider khác nhau; ví dụ Google dùng `spring.ai.google.genai.tts`, có voice name và style prompt riêng. Không sao chép các trường OpenAI như `speed` hoặc `instructions` sang provider khác nếu provider không hỗ trợ chúng.

### 8.1. Portable options và provider-specific options

Ưu tiên interface `TextToSpeechOptions` khi cần chuyển provider. Khi cần một tính năng riêng như voice, speed hoặc instructions của OpenAI, dùng `OpenAiAudioSpeechOptions`. Việc dùng options riêng làm tăng phụ thuộc provider và cần có nhánh cấu hình riêng nếu chuyển dịch vụ.

Nếu cùng lúc tạo nhiều bean `TextToSpeechModel`, injection theo kiểu có thể trở nên mơ hồ. Dùng `@Qualifier` hoặc một registry do ứng dụng quản lý; không chọn provider bằng tên class từ request người dùng. Provider được chọn từ cấu hình được tin cậy và chính sách của backend.

## 9. Trả audio và lưu file

Khi tạo audio để tải xuống, có thể lưu byte vào object storage hoặc file store. Cần đặt tên file do server sinh, không dùng trực tiếp tên file do client gửi. Lưu metadata như:

- ID nội dung hoặc request.
- Provider, model, voice và format.
- Phiên bản văn bản đầu vào hoặc content hash.
- Thời điểm tạo và trạng thái tổng hợp.
- Kích thước file và MIME type.
- Chính sách hết hạn hoặc xóa.

Nếu cache audio để giảm chi phí, cache key cần bao gồm nội dung đã chuẩn hóa, model, voice, format, speed, instructions và provider. Cùng một văn bản nhưng khác voice hoặc speed sẽ tạo audio khác nhau. Không cache nội dung nhạy cảm trong vùng dùng chung giữa người dùng hoặc tenant.

Với audio trả về qua HTTP, cấu hình đúng `Content-Type`, `Content-Disposition`, cache policy và quyền truy cập. Nếu audio có thông tin riêng tư, cân nhắc `Cache-Control: no-store`; nếu nội dung công khai và được phép cache, đặt thời hạn rõ ràng.

## 10. Bảo mật, quyền riêng tư và quyền sử dụng giọng nói

TTS có thể tổng hợp văn bản do người dùng nhập hoặc do LLM tạo. Nội dung được đọc ra vẫn có thể chứa thông tin cá nhân, bí mật doanh nghiệp hoặc nội dung gây hại. Trước khi gọi provider:

1. Xác thực người dùng và kiểm tra quyền dùng chức năng TTS.
2. Giới hạn độ dài văn bản, tốc độ gọi và chi phí theo user/tenant.
3. Không đưa API key vào request body hoặc log.
4. Xem xét dữ liệu nhạy cảm trước khi gửi ra provider bên ngoài.
5. Không lưu audio lâu hơn thời hạn nghiệp vụ yêu cầu.
6. Không ghi raw audio hoặc văn bản nhạy cảm vào log mặc định.
7. Dùng giọng đọc theo điều khoản và quyền sử dụng của provider.

Nếu một provider cung cấp tính năng voice cloning hoặc giọng tùy chỉnh, chỉ dùng mẫu giọng khi có sự cho phép rõ ràng và đáp ứng quy trình xác minh/consent của dịch vụ. Không dùng TTS để giả mạo một cá nhân, tạo lời nói khiến người nghe tin rằng người đó đã phát biểu, hoặc che giấu việc nội dung là âm thanh tổng hợp. Với các tình huống có nguy cơ nhầm lẫn, cần thông báo phù hợp rằng audio được tạo bằng AI.

## 11. Xử lý lỗi và giới hạn dịch vụ

| Lỗi/tình huống | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| 401 Unauthorized | API key thiếu, sai hoặc bị thu hồi | Kiểm tra secret ở runtime và quyền tài khoản; không retry vô hạn |
| 403 Forbidden | Project/model không được cấp quyền | Kiểm tra quyền model, project và chính sách provider |
| 400 Bad Request | Văn bản, voice, model hoặc options không hợp lệ | Kiểm tra request và tham số theo model đang chọn |
| 429 Rate limit | Vượt RPM, concurrency hoặc quota | Rate limit ở ứng dụng, queue và backoff có giới hạn |
| 5xx/timeout | Provider hoặc mạng tạm thời gặp sự cố | Retry có giới hạn nếu request an toàn; đặt timeout và circuit breaker |
| Đầu ra rỗng hoặc không phát được | Format/MIME không khớp hoặc dữ liệu audio bị cắt | Kiểm tra response bytes, format và header HTTP |
| Phát âm sai | Từ viết tắt, số hoặc tên riêng khó đọc | Chuẩn hóa văn bản, thử voice/model khác và đánh giá bằng người nghe |
| Stream bị ngắt | Client disconnect, timeout hoặc kết nối provider bị đóng | Xử lý cancel, log trạng thái và cho phép client yêu cầu lại nếu phù hợp |

Không retry lỗi tham số hoặc quyền truy cập bằng cùng request. Với lỗi tạm thời, dùng số lần retry nhỏ, exponential backoff và jitter; tôn trọng `Retry-After` nếu provider gửi. Nếu client đã nhận một phần audio rồi stream thất bại, không thể mặc định phát lại từ đầu mà không bị lặp; cần thiết kế resume hoặc yêu cầu tạo lại toàn bộ file tùy use case.

## 12. Kiểm thử chất lượng TTS

Unit test nên kiểm tra logic ứng dụng mà không gọi API thật. Có thể mock `TextToSpeechModel` để xác nhận văn bản được gửi đúng, response bytes được trả với MIME type phù hợp và lỗi được chuyển thành trạng thái HTTP có kiểm soát.

Các kiểm tra cần có:

- Văn bản rỗng hoặc vượt giới hạn bị từ chối trước khi gọi model.
- Đúng văn bản đã chuẩn hóa được truyền đến `TextToSpeechModel`.
- Response MP3 được trả với `audio/mpeg` và WAV với `audio/wav`.
- Provider exception được ánh xạ phù hợp, không trả stack trace cho client.
- Stream được hủy khi client ngắt kết nối.
- Nhiều request đồng thời không vượt giới hạn tài nguyên đã cấu hình.
- Secret và nội dung nhạy cảm không xuất hiện trong log.

Kiểm thử chất lượng giọng đọc cần có bước nghe hoặc đánh giá con người. Tạo tập văn bản đại diện gồm tiếng Việt có dấu, tên riêng, số, ngày tháng, từ viết tắt, câu dài, dấu câu và thuật ngữ nghiệp vụ. Đánh giá:

- Phát âm đúng và dễ hiểu.
- Ngắt nghỉ tự nhiên.
- Tốc độ và âm lượng phù hợp.
- Không bỏ sót hoặc lặp câu.
- Chất lượng ổn định giữa các lần tổng hợp.
- Độ trễ đến chunk đầu tiên và thời gian hoàn tất.

Đầu ra TTS có thể khác nhau giữa model, voice và thời điểm. Lưu lại model/voice/options cùng bản văn đầu vào để so sánh. Không chỉ kiểm tra rằng API trả HTTP 200; một file có thể hợp lệ về kỹ thuật nhưng phát âm không phù hợp.

## 13. Ví dụ ứng dụng: đọc thông báo đơn hàng

Một cửa hàng muốn cung cấp nút “Nghe thông báo” cho khách hàng. Backend kiểm tra khách có quyền xem đơn hàng, tạo văn bản từ trạng thái đã xác minh, sau đó gọi TTS:

```java
public String buildOrderMessage(Order order) {
    return "Đơn hàng " + order.getCode()
            + " đã được xác nhận. Dự kiến giao hàng vào ngày "
            + order.getExpectedDeliveryDate() + ".";
}

public byte[] createOrderAudio(Order order) {
    String message = buildOrderMessage(order);
    return textToSpeechModel.call(message);
}
```

Đoạn mã minh họa giả định `Order` đã được tải từ repository sau khi kiểm tra quyền sở hữu. Không nhận `orderCode` rồi truy xuất dữ liệu mà bỏ qua authorization. Nếu ngày giao hàng chưa được xác nhận, không tạo câu khẳng định; hãy điều chỉnh nội dung thành thông báo chưa có ngày dự kiến.

## 14. Checklist trước khi đưa TTS vào production

- [ ] Đã thêm đúng starter và quản lý phiên bản bằng Spring AI BOM.
- [ ] Đã dùng `TextToSpeechModel` và `TextToSpeechPrompt` của API dùng chung.
- [ ] Đã cấu hình provider, model, voice, format và speed phù hợp.
- [ ] Đã đưa API key vào secret manager hoặc biến môi trường.
- [ ] Đã xác minh MIME type và codec khớp với byte audio trả về.
- [ ] Đã giới hạn độ dài văn bản, số request và concurrency.
- [ ] Đã kiểm thử cách phát âm tiếng Việt, số, tên riêng và thuật ngữ.
- [ ] Đã quyết định dùng response đầy đủ hay streaming theo trải nghiệm người dùng.
- [ ] Đã xử lý timeout, rate limit, retry và client cancellation.
- [ ] Đã cấu hình cache, retention và xóa audio phù hợp.
- [ ] Đã bảo vệ văn bản đầu vào, audio output và log.
- [ ] Đã kiểm tra quyền sử dụng voice và consent nếu dùng giọng tùy chỉnh.
- [ ] Đã kiểm thử chất lượng nghe thực tế, không chỉ kiểm tra HTTP status.
- [ ] Đã theo dõi latency, chi phí, lỗi và tỷ lệ stream bị hủy.

## Tài liệu tham khảo

- [Spring AI Reference – Text-to-Speech API](https://docs.spring.io/spring-ai/reference/api/audio/speech.html)
- [Spring AI Reference – OpenAI Text-to-Speech](https://docs.spring.io/spring-ai/reference/api/audio/speech/openai-speech.html)
- [Spring AI Reference – Google GenAI Text-to-Speech](https://docs.spring.io/spring-ai/reference/api/audio/speech/google-genai-speech.html)
- [Spring AI Upgrade Notes – Text-to-Speech API migration](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

## Kết luận

Spring AI 2.1 cung cấp API TTS dùng chung để chuyển văn bản thành audio qua `TextToSpeechModel`, với `TextToSpeechPrompt` khi cần options và `StreamingTextToSpeechModel` khi cần phát theo chunk. OpenAI Speech API cho phép chọn model, voice, format, speed và instructions; cấu hình được đặt qua `spring.ai.openai.audio.speech`. Hãy xác thực và giới hạn văn bản đầu vào, trả đúng MIME type, quản lý stream và tài nguyên, bảo vệ dữ liệu cùng quyền sử dụng giọng nói, rồi đánh giá chất lượng bằng các câu mẫu thực tế trước khi triển khai.
