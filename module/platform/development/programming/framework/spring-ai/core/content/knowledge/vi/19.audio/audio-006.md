# Chọn giọng đọc, định dạng và tốc độ khi được hỗ trợ

Khi chuyển văn bản thành giọng nói (Text-to-Speech, TTS), ứng dụng thường cần kiểm soát ba yếu tố: giọng đọc, định dạng âm thanh và tốc độ phát âm. Spring AI cung cấp `TextToSpeechOptions` với các thuộc tính chung `voice`, `format`, `speed` và `model`, sau đó truyền chúng trong `TextToSpeechPrompt` đến `TextToSpeechModel`.

Các thuộc tính chung giúp mã ứng dụng dễ chuyển giữa provider, nhưng không bảo đảm mọi provider hỗ trợ mọi thuộc tính theo cùng cách. OpenAI cho phép chọn voice, định dạng và tốc độ bằng tham số riêng; ElevenLabs chọn voice bằng ID và có bộ voice settings; Gemini TTS điều khiển nhịp đọc bằng chỉ dẫn ngôn ngữ tự nhiên thay vì tham số tốc độ số; một số model chạy cục bộ cố định voice và định dạng. Vì vậy, cần chọn options theo đúng provider và model đang chạy.

## 1. Vai trò của các thành phần TTS trong Spring AI

Spring AI chuẩn hóa luồng tổng hợp giọng nói qua các kiểu chính:

| Thành phần | Vai trò |
| --- | --- |
| `TextToSpeechModel` | Nhận prompt TTS và trả về response có dữ liệu âm thanh |
| `StreamingTextToSpeechModel` | Phát âm thanh theo luồng, từng chunk |
| `TextToSpeechOptions` | Các tùy chọn chung như model, voice, format và speed |
| `TextToSpeechPrompt` | Đóng gói văn bản đầu vào và options |
| `TextToSpeechResponse` | Chứa audio output và metadata |
| `TextToSpeechResponseMetadata` | Thông tin bổ sung do model/provider trả về |

Luồng tổng quát:

~~~mermaid
flowchart TD
    A[Văn bản cần đọc] --> B[TextToSpeechPrompt]
    C[TextToSpeechOptions] --> B
    B --> D[TextToSpeechModel]
    D --> E[Provider TTS]
    E --> F[Audio bytes]
    E --> G[Response metadata]
    F --> H[Phát, lưu hoặc truyền qua HTTP]
    G --> I[Theo dõi model và định dạng]
~~~

Ví dụ tạo âm thanh:

~~~java
TextToSpeechResponse response = textToSpeechModel.call(
    new TextToSpeechPrompt("Chào mừng bạn đến với ứng dụng.")
);

byte[] audioBytes = response.getResult().getOutput();
TextToSpeechResponseMetadata metadata = response.getMetadata();
~~~

Lời gọi không truyền options sẽ dùng cấu hình mặc định của model. Khi cần điều chỉnh giọng, định dạng hoặc tốc độ theo từng request, hãy tạo `TextToSpeechPrompt` có `TextToSpeechOptions`.

## 2. Tùy chọn chung TextToSpeechOptions

`TextToSpeechOptions` định nghĩa bốn thuộc tính portable:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `model` | Model TTS cần sử dụng |
| `voice` | Tên hoặc định danh giọng đọc |
| `format` | Định dạng dữ liệu âm thanh đầu ra |
| `speed` | Tốc độ tổng hợp giọng nói |

Có thể tạo options bằng builder chung:

~~~java
TextToSpeechOptions options = TextToSpeechOptions.builder()
    .model("model-id")
    .voice("voice-id")
    .format("mp3")
    .speed(1.0)
    .build();

TextToSpeechPrompt prompt = new TextToSpeechPrompt(
    "Spring AI giúp tích hợp mô hình AI vào ứng dụng Spring Boot.",
    options
);

TextToSpeechResponse response = textToSpeechModel.call(prompt);
byte[] audio = response.getResult().getOutput();
~~~

Các giá trị trong ví dụ là minh họa. Tên model, voice, định dạng và miền tốc độ hợp lệ do provider/model quyết định. Một implementation có thể chỉ hỗ trợ một phần options chung; có implementation từ chối rõ ràng các trường không hỗ trợ bằng `UnsupportedOperationException`.

Khi cần dùng mặc định của provider, có thể đọc options từ model:

~~~java
TextToSpeechOptions defaults = textToSpeechModel.getOptions();

TextToSpeechPrompt prompt = new TextToSpeechPrompt(
    "Đây là nội dung được tổng hợp bằng cấu hình mặc định.",
    defaults
);

byte[] audio = textToSpeechModel.call(prompt)
    .getResult()
    .getOutput();
~~~

Không nên tự gán một voice hoặc format chung cho mọi provider rồi kỳ vọng kết quả giống nhau. Nếu cần tính portable cao, chỉ đặt những tùy chọn đã được xác minh trên tất cả model triển khai; nếu không, dùng options riêng provider ở adapter tương ứng.

## 3. Chọn giọng đọc

Voice xác định đặc điểm giọng tổng hợp. Tùy provider, voice có thể là tên dễ đọc như `nova`, một enum, một ID dài hoặc một voice companion gắn với model cục bộ.

Khi chọn voice, cần đánh giá:

- **Ngôn ngữ:** voice/model có hỗ trợ ngôn ngữ đầu vào hay không.
- **Giọng vùng miền:** cách phát âm, accent và cách đọc tên riêng.
- **Chất giọng:** cao/thấp, sáng/trầm, nhẹ nhàng hay mạnh mẽ.
- **Ngữ cảnh:** nội dung hướng dẫn, thông báo, sách nói, tổng đài hay hội thoại.
- **Tính nhất quán:** cùng một voice có được dùng xuyên suốt các đoạn âm thanh hay không.
- **Quyền sử dụng:** voice tùy chỉnh hoặc voice nhân bản phải có quyền và sự đồng ý phù hợp.

Không đánh giá voice chỉ bằng một câu ngắn. Hãy thử bằng nội dung thật có tên người, địa danh, chữ viết tắt, số tiền, ngày tháng và thuật ngữ chuyên ngành. Một voice có âm sắc dễ nghe vẫn có thể phát âm sai từ tiếng Việt hoặc tên riêng.

### 3.1. Voice name và voice ID

Các provider không nhất thiết dùng cùng cách định danh:

| Provider | Cách chọn voice | Ví dụ |
| --- | --- | --- |
| OpenAI | Tên voice trong tập model hỗ trợ | `alloy`, `echo`, `fable`, `onyx`, `nova`, `shimmer` |
| ElevenLabs | Voice ID của voice đã chọn trong tài khoản | `voiceId("...")` |
| Google Gemini TTS | Tên voice dựng sẵn hoặc ánh xạ speaker sang voice | `Kore`, `Leda`, `Charon` |
| Qxotic jinfer | Voice gắn với model hoặc voice companion đã nạp | Chọn model/companion khi cấu hình |

Với ElevenLabs, trường `voiceId` yêu cầu ID của voice, không phải tên hiển thị. Nên quản lý ID trong cấu hình môi trường và kiểm tra voice còn khả dụng. Với Gemini TTS, `voice-name` là tên voice dựng sẵn; nếu dùng nhiều speaker, cần ánh xạ nhãn speaker trong văn bản sang voice tương ứng.

## 4. Chọn định dạng âm thanh

Định dạng quyết định cách mã hóa và đóng gói dữ liệu âm thanh. Lựa chọn nên dựa trên thiết bị phát, băng thông, yêu cầu chất lượng và khả năng xử lý phía client.

| Định dạng | Đặc điểm | Trường hợp thường dùng |
| --- | --- | --- |
| MP3 | Nén phổ biến, tương thích rộng | Phát trên trình duyệt, tải file và lưu trữ |
| Opus | Hiệu quả ở bitrate thấp, phù hợp thoại | Truyền âm thanh qua mạng và ứng dụng thời gian thực |
| AAC | Nén hiệu quả, được nhiều thiết bị hỗ trợ | Ứng dụng di động và phát media |
| FLAC | Nén không mất dữ liệu | Lưu trữ khi cần giữ chất lượng |
| WAV/LINEAR16 | Có header container hoặc PCM tuyến tính | Xử lý âm thanh, pipeline media và một số player |
| PCM | Dữ liệu mẫu thô, không nhất thiết có header | Xử lý trực tiếp khi biết sample rate, số kênh và bit depth |

Các định dạng cụ thể mà model hỗ trợ khác nhau. Chẳng hạn OpenAI TTS hỗ trợ MP3, Opus, AAC, FLAC, WAV và PCM; ElevenLabs cung cấp nhiều lựa chọn MP3/PCM/Opus theo sample rate và bitrate; Gemini TTS trả PCM 24 kHz, 16-bit, mono, trong đó `LINEAR16` bọc dữ liệu bằng header WAV còn `PCM` trả byte thô.

### 4.1. Định dạng và MIME type

Nếu trả audio qua HTTP, header `Content-Type` phải khớp dữ liệu thực tế:

| Dữ liệu | MIME type thường dùng |
| --- | --- |
| MP3 | `audio/mpeg` |
| WAV | `audio/wav` |
| AAC | `audio/aac` |
| FLAC | `audio/flac` |
| Ogg/Opus | `audio/ogg` hoặc MIME type Opus phù hợp container |
| PCM thô | MIME type và thông tin sample format theo giao thức ứng dụng |

Không luôn đặt `produces = "audio/mpeg"` nếu runtime cho phép client chọn WAV hoặc PCM. Nếu server trả sai MIME type, trình duyệt hoặc player có thể không phát được dù byte audio hợp lệ.

Ví dụ endpoint cố định đầu ra MP3:

~~~java
@RestController
@RequestMapping("/api/narration")
public class NarrationController {

    private final TextToSpeechModel textToSpeechModel;

    public NarrationController(TextToSpeechModel textToSpeechModel) {
        this.textToSpeechModel = textToSpeechModel;
    }

    @PostMapping(value = "/mp3", produces = "audio/mpeg")
    public ResponseEntity<byte[]> synthesize(@RequestBody NarrationRequest request) {
        byte[] audio = textToSpeechModel.call(request.text());

        return ResponseEntity.ok()
            .contentType(MediaType.parseMediaType("audio/mpeg"))
            .header(
                HttpHeaders.CONTENT_DISPOSITION,
                "attachment; filename=\"narration.mp3\""
            )
            .body(audio);
    }

    public record NarrationRequest(String text) {
    }
}
~~~

Nếu định dạng được chọn theo request, cần xác thực allowlist format, ánh xạ format sang MIME type và phần mở rộng file tương ứng. Không đưa trực tiếp chuỗi format tùy ý từ người dùng vào provider.

## 5. Điều chỉnh tốc độ đọc

Tốc độ ảnh hưởng đến thời gian phát và cảm nhận nhịp đọc. Tốc độ thấp thường phù hợp với hướng dẫn, nội dung học tập hoặc văn bản có nhiều thuật ngữ; tốc độ cao phù hợp với thông báo ngắn hoặc nội dung người nghe đã quen.

Trong options chung, tốc độ là `Double`:

~~~java
TextToSpeechOptions options = TextToSpeechOptions.builder()
    .speed(0.95)
    .build();

TextToSpeechPrompt prompt = new TextToSpeechPrompt(
    "Hãy đọc rõ từng bước và giữ nhịp đều.",
    options
);

byte[] audio = textToSpeechModel.call(prompt)
    .getResult()
    .getOutput();
~~~

Giá trị `1.0` thường biểu thị tốc độ cơ sở ở các provider có tham số speed. Tuy nhiên, không có một miền tốc độ portable được bảo đảm cho mọi model.

### 5.1. OpenAI

Theo tài liệu Spring AI 2.1.0, OpenAI TTS chấp nhận speed từ `0.25` (chậm nhất) đến `4.0` (nhanh nhất), mặc định `1.0`. Có thể đặt speed trực tiếp trong `OpenAiAudioSpeechOptions`:

~~~java
OpenAiAudioSpeechOptions options = OpenAiAudioSpeechOptions.builder()
    .model("gpt-4o-mini-tts")
    .voice(OpenAiAudioApi.SpeechRequest.Voice.NOVA)
    .responseFormat(OpenAiAudioApi.SpeechRequest.AudioResponseFormat.MP3)
    .speed(0.95)
    .instructions("Warm, clear delivery with natural pauses.")
    .build();

TextToSpeechPrompt prompt = new TextToSpeechPrompt(
    "Chào mừng bạn đến với bài học Spring AI.",
    options
);

TextToSpeechResponse response = openAiAudioSpeechModel.call(prompt);
byte[] audio = response.getResult().getOutput();
~~~

`instructions` có thể điều khiển cách thể hiện giọng, ví dụ sắc thái, nhịp và ngắt nghỉ. Tính năng này được hỗ trợ bởi các model như `gpt-4o-mini-tts`; một số model cũ như `tts-1` và `tts-1-hd` bỏ qua instructions. Hãy kiểm tra model trước khi dựa vào tùy chọn này.

### 5.2. ElevenLabs

ElevenLabs đặt tốc độ trong `voiceSettings`, cùng các điều chỉnh như stability, similarity boost, style và speaker boost. Đây là options riêng provider; không nên giả định cấu hình voice settings có cùng ý nghĩa ở OpenAI hoặc Gemini.

Ví dụ tạo voice settings:

~~~java
var voiceSettings = new ElevenLabsApi.SpeechRequest.VoiceSettings(
    0.75,  // stability
    0.75,  // similarity boost
    0.0,   // style
    true,  // speaker boost
    1.0    // speed
);

ElevenLabsTextToSpeechOptions options =
    ElevenLabsTextToSpeechOptions.builder()
        .model("eleven_multilingual_v2")
        .voiceId("your_voice_id")
        .outputFormat("mp3_44100_128")
        .voiceSettings(voiceSettings)
        .build();
~~~

Giá trị trong ví dụ chỉ là điểm bắt đầu để thử. Cần kiểm tra model, voice và giới hạn hiện hành của tài khoản/provider. Thay đổi stability, style hoặc similarity cũng có thể làm cảm nhận giọng khác đi dù speed giữ nguyên.

### 5.3. Google Gemini TTS

Gemini TTS không cung cấp tham số số `speed`, `pitch` hoặc volume trong integration Spring AI 2.1. Có thể điều khiển cách đọc bằng `stylePrompt` hoặc chỉ dẫn ngôn ngữ tự nhiên, ví dụ “đọc chậm rãi, phát âm rõ và ngắt nghỉ sau mỗi ý”.

~~~java
GoogleGenAiAudioSpeechOptions options =
    GoogleGenAiAudioSpeechOptions.builder()
        .model("gemini-2.5-flash-tts")
        .voiceName("Kore")
        .languageCode("vi")
        .stylePrompt("Đọc tiếng Việt rõ ràng, nhịp vừa phải, ngắt nghỉ tự nhiên.")
        .audioEncoding(GoogleGenAiAudioSpeechOptions.AudioEncoding.LINEAR16)
        .build();

TextToSpeechPrompt prompt = new TextToSpeechPrompt(text, options);
TextToSpeechResponse response = googleTtsModel.call(prompt);
byte[] wavAudio = response.getResult().getOutput();
~~~

`stylePrompt` là hướng dẫn bằng ngôn ngữ tự nhiên, không phải bộ điều khiển tốc độ chính xác theo hệ số. Nếu nghiệp vụ yêu cầu một tốc độ số cụ thể, cần chọn provider/model có hỗ trợ speed hoặc xử lý hậu kỳ bằng công cụ audio phù hợp.

### 5.4. Qxotic jinfer

Integration jinfer chạy mô hình TTS cục bộ trong JVM. Theo tài liệu Spring AI 2.1, implementation này chỉ hỗ trợ option chung `speed`. Voice được cố định bởi model hoặc voice companion đã nạp; model gắn với file GGUF và không thể đổi qua request options; định dạng cũng cố định.

- `call(...)` trả về file WAV hoàn chỉnh.
- `stream(...)` phát các chunk PCM16 little-endian không có header.
- Các option `voice`, `model` và `format` bị từ chối bằng `UnsupportedOperationException`.

Vì vậy, muốn đổi voice ở jinfer phải nạp model hoặc companion khác, không thể chỉ đổi `TextToSpeechOptions.voice`.

## 6. So sánh khả năng theo provider

| Provider/model | Voice | Format | Speed/nhịp đọc |
| --- | --- | --- | --- |
| OpenAI TTS | Tên voice như alloy, nova, shimmer | MP3, Opus, AAC, FLAC, WAV, PCM | Tham số speed 0.25–4.0; instructions tùy model |
| ElevenLabs | `voiceId` | Nhiều biến thể MP3, PCM, Opus | `voiceSettings.speed` cùng stability/style |
| Gemini TTS | Voice dựng sẵn hoặc speaker mapping | LINEAR16/WAV hoặc PCM thô | Dùng style prompt; không có speed số |
| jinfer | Voice gắn với model/companion | WAV khi gọi, PCM16 khi stream | Hỗ trợ speed; voice/model/format cố định |

Bảng này mô tả các integration được Spring AI 2.1 tài liệu hóa. Tập model, voice và format thay đổi theo thời gian; kiểm tra tài liệu đúng phiên bản và model id trước khi triển khai.

## 7. Cấu hình mặc định trong application.yml

Options mặc định có thể đặt trong cấu hình Spring Boot để mọi request dùng cùng voice, format và tốc độ nếu provider hỗ trợ.

### 7.1. OpenAI TTS

~~~yaml
spring:
  ai:
    model:
      audio:
        speech: openai
    openai:
      api-key: ${OPENAI_API_KEY}
      audio:
        speech:
          model: gpt-4o-mini-tts
          voice: nova
          response-format: mp3
          speed: 1.0
          instructions: "Clear, warm narration with natural pauses."
~~~

Các thuộc tính TTS dùng tiền tố `spring.ai.openai.audio.speech`. Có thể ghi đè chúng ở runtime bằng `OpenAiAudioSpeechOptions`. API key nên lấy từ biến môi trường hoặc secret manager, không commit vào repository.

### 7.2. ElevenLabs

~~~yaml
spring:
  ai:
    model:
      audio:
        speech: elevenlabs
    elevenlabs:
      api-key: ${ELEVENLABS_API_KEY}
      tts:
        model-id: eleven_multilingual_v2
        voice-id: ${ELEVENLABS_VOICE_ID}
        output-format: mp3_44100_128
        language-code: vi
~~~

`voice-id` là định danh của voice trong tài khoản. Các thiết lập tốc độ và sắc thái nâng cao có thể truyền qua `ElevenLabsTextToSpeechOptions.voiceSettings`.

### 7.3. Google Gemini TTS

~~~yaml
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
          language-code: vi
          style-prompt: "Đọc rõ ràng, nhịp vừa phải và ngắt nghỉ tự nhiên."
          audio-encoding: LINEAR16
~~~

Gemini TTS sử dụng `speechConfig`; `LINEAR16` trả âm thanh PCM có WAV header, còn `PCM` trả byte PCM thô. Không thêm thuộc tính `speed` vào cấu hình Gemini vì integration không có tham số đó.

## 8. Ghi đè options theo từng request

Một ứng dụng có thể cần giọng đọc khác nhau cho từng mục đích: giọng trung tính cho thông báo, giọng chậm cho bài học hoặc giọng giàu biểu cảm cho nội dung kể chuyện. Có thể nhận một profile nghiệp vụ rồi ánh xạ profile đó thành options.

~~~java
public record NarrationProfile(
    String voice,
    String format,
    double speed
) {
}

public byte[] narrate(String text, NarrationProfile profile) {
    TextToSpeechOptions options = TextToSpeechOptions.builder()
        .voice(profile.voice())
        .format(profile.format())
        .speed(profile.speed())
        .build();

    TextToSpeechPrompt prompt = new TextToSpeechPrompt(text, options);
    return textToSpeechModel.call(prompt).getResult().getOutput();
}
~~~

Profile chỉ nên chứa những trường đã được xác minh cho provider đang cấu hình. Nếu profile được dùng cho nhiều provider, cần một lớp adapter ánh xạ sang options riêng; không nên chuyển nguyên một voice ID của ElevenLabs sang OpenAI hoặc Gemini.

Với provider-specific options, có thể dùng cấu hình chung làm nền rồi bổ sung thuộc tính riêng. Ví dụ `OpenAiAudioSpeechOptions.builder().merge(baseOptions)` cho phép nhập các giá trị portable vào builder rồi ghi đè model hoặc instructions dành riêng cho OpenAI.

## 9. Chọn định dạng theo nơi sử dụng

Định dạng nên được chọn từ đầu theo nơi tiêu thụ audio:

| Nơi sử dụng | Lựa chọn thường phù hợp | Lưu ý |
| --- | --- | --- |
| Trình duyệt và tải file | MP3 | Dễ phát và dung lượng thường nhỏ |
| Streaming thoại | Opus hoặc định dạng streaming provider hỗ trợ | Client phải hỗ trợ container/codec tương ứng |
| Pipeline xử lý tín hiệu | PCM hoặc WAV | Cần biết sample rate, channels và bit depth |
| Lưu trữ chất lượng cao | FLAC hoặc WAV | Dung lượng lớn hơn định dạng nén mất dữ liệu |
| Hệ thống điện thoại | PCM, µ-law hoặc A-law theo codec hệ thống | Phải khớp sample rate và codec của tổng đài |

Không chọn PCM chỉ vì tên định dạng đơn giản. PCM thô không chứa đầy đủ thông tin mô tả cách phát; client cần biết sample rate, số kênh, bit depth và endianness. Với WAV, header chứa một phần metadata cần thiết cho player.

## 10. Tốc độ tổng hợp và nhịp đọc

Tốc độ số và nhịp đọc bằng chỉ dẫn ngôn ngữ tự nhiên là hai cơ chế khác nhau:

- `speed` thay đổi tốc độ phát âm theo hệ số mà provider hỗ trợ.
- `instructions` hoặc `stylePrompt` mô tả cách thể hiện như chậm rãi, thân thiện, hào hứng hoặc ngắt nghỉ.
- Nội dung văn bản cũng ảnh hưởng nhịp đọc thông qua dấu câu, tiêu đề, cách viết số và cách chia câu.

Nếu chỉ cần đọc chậm hơn một chút, thử điều chỉnh speed từng bước nhỏ và nghe lại. Nếu muốn nhấn mạnh tiêu đề, ngắt nghỉ trước một ý hoặc thay đổi sắc thái, hãy dùng style instructions khi model hỗ trợ. Không nên tăng speed quá cao để rút ngắn audio nếu điều đó làm giảm khả năng nghe hiểu.

Với nội dung tiếng Việt, nên chuẩn hóa văn bản trước khi tổng hợp:

- Viết rõ cách đọc ngày tháng, tiền tệ và đơn vị.
- Mở rộng chữ viết tắt có thể gây nhầm.
- Thêm dấu câu để tạo ngắt nghỉ tự nhiên.
- Kiểm tra cách đọc tên riêng, mã đơn hàng và thuật ngữ.
- Chia văn bản dài thành các đoạn hợp lý nếu provider có giới hạn input.

## 11. Streaming và định dạng đầu ra

`TextToSpeechModel` cũng hỗ trợ streaming qua `StreamingTextToSpeechModel`:

~~~java
Flux<TextToSpeechResponse> responseStream =
    textToSpeechModel.stream(prompt);

Flux<byte[]> audioChunks =
    textToSpeechModel.stream("Xin chào, đây là phần giới thiệu.");
~~~

Dùng `Flux<TextToSpeechResponse>` khi cần metadata theo chunk; dùng `Flux<byte[]>` khi chỉ cần byte audio. Chunk không nhất thiết trùng với ranh giới câu hoặc từ. Client cần ghép hoặc phát theo thứ tự nhận được và phải biết codec/định dạng stream.

Nếu người dùng dừng phát, hãy hủy subscription để giải phóng kết nối và tài nguyên tổng hợp. Không gom toàn bộ chunk vào bộ nhớ nếu mục tiêu là phát trực tiếp. Với API chỉ nhận `InputStream`, cần một cầu nối có backpressure và hủy subscription khi stream đóng.

## 12. Xác thực và kiểm thử options

Nên xác minh options trước khi gọi provider để lỗi cấu hình được phát hiện sớm:

1. Model id có được provider hỗ trợ không?
2. Voice hoặc voice ID có thuộc model/tài khoản hiện tại không?
3. Voice có hỗ trợ ngôn ngữ cần tổng hợp không?
4. Format có nằm trong danh sách được hỗ trợ không?
5. Speed có nằm trong miền hợp lệ của model không?
6. Các tùy chọn instructions, language code hoặc voice settings có được model hỗ trợ không?
7. MIME type HTTP có khớp byte audio được trả về không?

Kiểm thử nên bao gồm:

| Loại test | Nội dung |
| --- | --- |
| Options unit test | Builder tạo đúng voice, format, model và speed |
| Provider contract test | Provider chấp nhận voice/model/format đã chọn |
| Audio validation test | Byte output có định dạng đúng, sample rate và channels phù hợp |
| Listening test | Phát âm tên riêng, tiếng Việt, số, ngày tháng và thuật ngữ |
| Performance test | Thời gian tạo audio, kích thước file, throughput và số stream đồng thời |
| Error test | Voice không tồn tại, format sai, speed ngoài miền và provider timeout |

Không chỉ kiểm tra response không lỗi. Hãy nghe audio hoặc phân tích metadata để xác minh giọng, tốc độ và định dạng đúng với yêu cầu. Cùng một voice có thể phát âm khác nhau theo ngôn ngữ, model và phiên bản.

## 13. Bảo mật và quản lý voice

Voice có thể đại diện cho một cá nhân hoặc thương hiệu. Khi dùng voice tùy chỉnh hoặc voice cloning:

- Chỉ sử dụng voice mà ứng dụng có quyền khai thác.
- Yêu cầu sự đồng ý rõ ràng khi nhân bản giọng của người thật.
- Không cho phép người dùng chọn voice ID tùy ý nếu điều đó vượt quyền của tài khoản.
- Lưu API key và voice ID trong cấu hình bảo mật.
- Không ghi toàn bộ nội dung văn bản nhạy cảm hoặc audio bytes vào log.
- Giới hạn độ dài văn bản, số request và thời gian xử lý.
- Kiểm tra quyền sử dụng audio đầu ra trước khi phân phối lại.

Không cung cấp một voice cloning profile hoặc voice ID chỉ vì người dùng biết ID. Quyền truy cập và quyền sử dụng cần được kiểm soát ở tầng ứng dụng và provider.

## 14. Lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Provider báo voice không hợp lệ | Dùng voice name thay vì voice ID hoặc voice không thuộc model | Kiểm tra danh sách voice và model đích |
| Thay speed nhưng audio không đổi | Provider/model bỏ qua speed hoặc điều khiển nhịp qua style prompt | Xác minh capability; dùng tùy chọn đúng của provider |
| Gemini báo không nhận speed | Gemini TTS không có tham số speed số | Dùng `stylePrompt` để hướng dẫn pace |
| jinfer từ chối voice hoặc format | Model local cố định voice và định dạng | Nạp model/companion khác; dùng output format cố định |
| Player không phát audio | MIME type hoặc container không khớp byte output | Kiểm tra response format và `Content-Type` |
| PCM nghe sai tốc độ hoặc nhiễu | Sample rate, channels hoặc bit depth bị cấu hình sai ở player | Đọc metadata và cấu hình player đúng |
| Tốc độ nhanh làm mất rõ lời | Speed vượt mức nghe hiểu | Hạ speed và chỉnh dấu câu/style |
| Cùng profile nhưng provider khác cho kết quả khác | Voice ID, format và semantics không portable hoàn toàn | Viết adapter theo provider và kiểm thử nghe |

## 15. Quy trình chọn giọng, format và speed

Khi triển khai TTS, có thể làm theo thứ tự:

1. Xác định ngôn ngữ, đối tượng nghe và mục đích sử dụng audio.
2. Chọn provider/model có hỗ trợ ngôn ngữ và voice phù hợp.
3. Chọn voice hoặc voice ID được model chấp nhận.
4. Chọn format dựa trên thiết bị phát hoặc pipeline xử lý.
5. Chọn speed nếu provider hỗ trợ; nếu không, dùng style instructions hoặc chấp nhận nhịp mặc định.
6. Tạo `TextToSpeechOptions` chung hoặc options riêng provider.
7. Đóng gói options trong `TextToSpeechPrompt` và gọi `TextToSpeechModel`.
8. Kiểm tra response bytes, metadata và MIME type.
9. Nghe thử trên dữ liệu đại diện và điều chỉnh profile.
10. Lưu profile đã kiểm thử để dùng nhất quán trong ứng dụng.

`TextToSpeechOptions` cung cấp một điểm cấu hình chung, còn lựa chọn thực tế cần dựa vào khả năng của từng provider/model. Việc kiểm tra voice, format và speed trước khi triển khai giúp audio được phát đúng định dạng, dễ nghe và phù hợp với ngữ cảnh sử dụng.

## 16. Tài liệu tham khảo

- [Spring AI Reference — Text-to-Speech API](https://docs.spring.io/spring-ai/reference/api/audio/speech.html): `TextToSpeechModel`, `TextToSpeechOptions`, `TextToSpeechPrompt`, streaming và chọn provider.
- [Spring AI API — TextToSpeechOptions.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/audio/tts/TextToSpeechOptions.Builder.html): các phương thức builder `model`, `voice`, `format` và `speed`.
- [Spring AI Reference — OpenAI Text-to-Speech](https://docs.spring.io/spring-ai/reference/api/audio/speech/openai-speech.html): voice, response format, speed, instructions và streaming.
- [Spring AI Reference — ElevenLabs Text-to-Speech](https://docs.spring.io/spring-ai/reference/api/audio/speech/elevenlabs-speech.html): voice ID, output format, voice settings và language code.
- [Spring AI Reference — Google GenAI Text-to-Speech](https://docs.spring.io/spring-ai/reference/api/audio/speech/google-genai-speech.html): voice name, style prompt, audio encoding và giới hạn điều khiển tốc độ.
- [Spring AI Reference — Qxotic jinfer Text-to-Speech](https://docs.spring.io/spring-ai/reference/api/audio/speech/jinfer-speech.html): tốc độ, voice/model cố định và định dạng WAV/PCM.
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi TTS API, package và kiểu dữ liệu speed.

Các ví dụ API trong bài dựa trên Spring AI 2.1.0. Danh sách voice, model, định dạng và miền tốc độ có thể thay đổi theo provider; hãy đối chiếu tài liệu của model đang triển khai.
