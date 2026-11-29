# Tùy chọn ngôn ngữ, định dạng kết quả và metadata khi được hỗ trợ

Khi chuyển giọng nói thành văn bản (speech-to-text), ứng dụng thường cần kiểm soát ba khía cạnh: ngôn ngữ của âm thanh, hình thức transcript được trả về và metadata đi kèm. Một yêu cầu chỉ lấy văn bản có thể dùng định dạng đơn giản; một ứng dụng tạo phụ đề cần timestamp; một hệ thống biên bản cuộc họp có thể cần phân đoạn và nhãn người nói.

Spring AI cung cấp API chung `TranscriptionModel`, `AudioTranscriptionPrompt` và `AudioTranscriptionResponse` để tích hợp các dịch vụ transcription. Tuy nhiên, danh sách ngôn ngữ, định dạng response và metadata chi tiết phụ thuộc provider cùng model được chọn. API chung giúp thống nhất cách gọi và đọc kết quả; nó không làm mọi provider có cùng bộ tùy chọn.

Bài học này hướng dẫn cách truyền tùy chọn ngôn ngữ, prompt gợi ý, response format và timestamp; cách đọc metadata khi provider trả về; đồng thời phân biệt tùy chọn dùng chung với phần mở rộng riêng của OpenAI và Google GenAI.

Sau bài học, bạn có thể:

- Tạo `AudioTranscriptionPrompt` với `AudioTranscriptionOptions`.
- Chọn mã ngôn ngữ phù hợp với quy ước của provider.
- Dùng prompt để cung cấp từ vựng, tên riêng và quy tắc chép lời.
- Chọn định dạng text, JSON, SRT, VTT hoặc định dạng có phân đoạn khi được hỗ trợ.
- Yêu cầu timestamp theo câu/đoạn hoặc theo từ nếu model cho phép.
- Đọc transcript và metadata từ `AudioTranscriptionResponse`.
- Xử lý trường metadata rỗng, không có hoặc khác nhau giữa các provider.
- Kiểm thử chất lượng transcript và bảo vệ dữ liệu âm thanh.

## 1. Ba lớp thông tin của một yêu cầu transcription

Trước khi cấu hình, cần phân biệt ba khái niệm:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Language option | Âm thanh đầu vào được nói bằng ngôn ngữ nào? | `vi`, `en`, `vi-VN`, `en-US`. |
| Response format | Ứng dụng muốn nhận transcript dưới hình thức nào? | Văn bản thuần, JSON, phụ đề SRT/VTT hoặc dữ liệu có timestamp. |
| Response metadata | Provider trả thêm thông tin gì về quá trình transcription? | Ngôn ngữ được phát hiện, thời lượng, usage, phân đoạn, timestamp từ và người nói. |

Language option thường là gợi ý về **ngôn ngữ nguồn của âm thanh**. Nó không mặc nhiên có nghĩa là dịch lời nói sang ngôn ngữ khác. Nếu người nói dùng tiếng Việt và ứng dụng muốn transcript tiếng Việt, hãy cung cấp mã ngôn ngữ tiếng Việt nếu model/provider hỗ trợ. Nếu cần dịch, hãy dùng khả năng dịch được tài liệu hóa hoặc thêm một bước dịch riêng sau transcription.

Response format quy định cách biểu diễn kết quả. Nó không thay đổi bản chất dữ liệu âm thanh đầu vào. Metadata là thông tin bổ sung mà provider có thể trả; không phải mọi định dạng hoặc model đều cung cấp đầy đủ metadata.

## 2. API chung của Spring AI

Spring AI cung cấp interface `TranscriptionModel` để chuyển một `Resource` âm thanh thành kết quả transcription:

~~~java
public interface TranscriptionModel
        extends Model<AudioTranscriptionPrompt, AudioTranscriptionResponse> {

    AudioTranscriptionResponse call(
        AudioTranscriptionPrompt transcriptionPrompt
    );

    default String transcribe(Resource resource) {
        AudioTranscriptionPrompt prompt =
            new AudioTranscriptionPrompt(resource);
        return this.call(prompt).getResult().getOutput();
    }

    default String transcribe(
            Resource resource,
            AudioTranscriptionOptions options) {
        AudioTranscriptionPrompt prompt =
            new AudioTranscriptionPrompt(resource, options);
        return this.call(prompt).getResult().getOutput();
    }
}
~~~

Các thành phần chính:

- `TranscriptionModel`: abstraction gọi model speech-to-text.
- `AudioTranscriptionOptions`: interface tùy chọn transcription dùng chung.
- `AudioTranscriptionPrompt`: gói audio resource và options cho một request.
- `AudioTranscriptionResponse`: chứa một hoặc nhiều kết quả cùng response metadata.
- `AudioTranscription`: một kết quả transcript, có output và metadata cấp kết quả.

Khi chỉ cần chuỗi transcript, `transcribe(resource, options)` là tiện ích ngắn gọn. Khi cần timestamp, usage, model metadata hoặc thông tin provider-specific, hãy gọi `call(prompt)` và giữ lại toàn bộ `AudioTranscriptionResponse`.

API chung giúp service ít phụ thuộc provider. Các tùy chọn nâng cao như `responseFormat`, `timestampGranularities` hoặc diarization có thể nằm trong class options của provider. Hãy kiểm tra capability của model trước khi sử dụng.

## 3. Chọn ngôn ngữ đầu vào

Mã ngôn ngữ cần tuân theo quy ước của provider:

| Provider | Quy ước trong tài liệu hiện hành | Ví dụ tiếng Việt | Ý nghĩa |
|---|---|---|---|
| OpenAI transcription | ISO-639-1 | `vi` | Mã hai ký tự chỉ ngôn ngữ nguồn. |
| Google GenAI transcription | BCP-47 | `vi-VN` | Mã ngôn ngữ có thể kèm vùng/biến thể. |

Không truyền cùng một chuỗi cho mọi provider rồi giả định chúng hiểu giống nhau. Ví dụ `vi` là mã phù hợp với OpenAI theo tài liệu transcription; Google GenAI dùng gợi ý BCP-47 như `vi-VN`.

### 3.1. Khi nào nên chỉ định language?

Nên chỉ định khi ứng dụng biết trước ngôn ngữ của audio, chẳng hạn:

- Người dùng chọn ngôn ngữ trong giao diện.
- Audio được thu từ một quy trình chỉ dùng một ngôn ngữ.
- Metadata của cuộc gọi cho biết locale.
- Hệ thống đang xử lý từng hàng đợi theo ngôn ngữ.

Nếu không biết ngôn ngữ, có thể để model tự nhận diện khi model hỗ trợ. Không nên gửi mã ngôn ngữ sai chỉ để điền đủ trường; gợi ý sai có thể làm giảm độ chính xác hoặc ảnh hưởng cách model diễn giải từ ngữ.

### 3.2. Ngôn ngữ và vùng không giống nhau

`vi` chỉ ngôn ngữ tiếng Việt; `vi-VN` biểu thị biến thể tiếng Việt tại Việt Nam. Với ngôn ngữ có khác biệt vùng miền hoặc cách viết, mã vùng có thể hữu ích nếu provider hỗ trợ. Tuy nhiên, mã vùng không đảm bảo model nhận diện được mọi giọng địa phương hoặc tên riêng.

Với audio trộn nhiều ngôn ngữ, cần xác minh model có hỗ trợ đa ngôn ngữ hoặc code-switching không. Một trường `language` đơn lẻ có thể chỉ là gợi ý cho ngôn ngữ chính.

## 4. Dùng prompt để hướng dẫn cách chép lời

Ngoài mã ngôn ngữ, một số provider cho phép gửi prompt văn bản để gợi ý phong cách hoặc cung cấp từ vựng chuyên ngành.

Ví dụ prompt cho một cuộc phỏng vấn tiếng Việt:

~~~text
Chép lại nguyên văn bằng tiếng Việt.
Giữ nguyên tên người, tên công ty và thuật ngữ kỹ thuật.
Các tên sản phẩm cần chú ý: Spring AI, ChatClient, TranscriptionModel.
Không tóm tắt và không tự bổ sung nội dung không nghe được.
~~~

Prompt có thể giúp model:

- Nhận diện tên riêng, thương hiệu hoặc thuật ngữ ít phổ biến.
- Giữ cách viết thống nhất cho từ chuyên ngành.
- Chọn phong cách chép lời như nguyên văn hoặc có biên tập nhẹ nếu model hỗ trợ.
- Tiếp tục một đoạn audio trước đó trong quy trình chia audio thành nhiều phần.

Prompt là gợi ý cho model, không phải bộ từ điển bắt buộc hoặc bảo đảm kết quả chính xác. Với dữ liệu quan trọng, hãy hậu kiểm tên riêng, số liệu, mã sản phẩm và từ phủ định.

Nên viết prompt bằng ngôn ngữ phù hợp với audio. Tài liệu OpenAI khuyến nghị prompt nên khớp ngôn ngữ của audio. Không nhồi toàn bộ nội dung hội thoại dự đoán vào prompt vì điều đó có thể khiến model bị thiên lệch và tạo ra từ không thực sự có trong âm thanh.

## 5. Chọn response format theo mục đích sử dụng

Định dạng đầu ra quyết định cách ứng dụng tiêu thụ transcript. Với OpenAI transcription, tài liệu Spring AI hiện hành liệt kê các định dạng `json`, `text`, `srt`, `verbose_json`, `vtt` và `diarized_json`. Tuy nhiên, định dạng được chấp nhận phụ thuộc model: `gpt-4o-transcribe` và `gpt-4o-mini-transcribe` hiện chỉ hỗ trợ `json`; `gpt-4o-transcribe-diarize` hỗ trợ `json`, `text` và `diarized_json`, trong đó `diarized_json` là định dạng cần dùng để nhận speaker annotation.

| Format | Nội dung thường nhận | Tình huống sử dụng |
|---|---|---|
| `text` | Transcript dạng văn bản thuần. | Hiển thị nội dung, tìm kiếm hoặc đưa vào bước xử lý NLP. |
| `json` | JSON đơn giản chứa transcript theo hợp đồng của API. | Tích hợp với hệ thống cần payload JSON cơ bản. |
| `srt` | Các đoạn phụ đề có số thứ tự và timestamp. | Tạo phụ đề cho video hoặc media player. |
| `vtt` | Phụ đề WebVTT có timestamp. | Phát video/audio trên web. |
| `verbose_json` | Transcript cùng metadata và các phân đoạn; có thể có timestamp từ. | Biên tập, đồng bộ transcript với audio và phân tích thời điểm. |
| `diarized_json` | Phân đoạn transcript có thông tin người nói. | Biên bản phỏng vấn, cuộc họp hoặc hội thoại nhiều người. |

Không phải mọi model hỗ trợ mọi format. Trước khi chọn, kiểm tra model ID, API endpoint và phiên bản provider. Một định dạng được liệt kê cho một model không có nghĩa nó hoạt động với model khác.

### 5.1. Kiểm tra tương thích theo model OpenAI

Ma trận dưới đây tóm tắt các giới hạn quan trọng được tài liệu API OpenAI hiện hành nêu:

| Model | Format đáng chú ý | Giới hạn cần nhớ |
|---|---|---|
| `whisper-1` | `json`, `text`, `srt`, `verbose_json`, `vtt` | Phù hợp với các format transcript và timestamp phổ biến. |
| `gpt-4o-transcribe` | `json` | Không chọn `verbose_json` hoặc `vtt` chỉ vì API liệt kê các format đó. |
| `gpt-4o-mini-transcribe` | `json` | Giới hạn format tương tự `gpt-4o-transcribe`. |
| `gpt-4o-transcribe-diarize` | `json`, `text`, `diarized_json` | Cần `diarized_json` để nhận speaker annotation; prompt và timestamp granularities không được hỗ trợ cho model này. |

Model và khả năng của provider có thể thay đổi. Kiểm tra API reference của model đang triển khai trước khi phát hành cấu hình.

### 5.2. Chọn format text khi chỉ cần nội dung

Nếu giao diện chỉ hiển thị transcript hoặc ứng dụng đưa văn bản vào bước phân loại tiếp theo, `text` thường là lựa chọn đơn giản. Nó giảm công sức parse nhưng không cung cấp cấu trúc timestamp phong phú.

### 5.3. Chọn SRT hoặc VTT khi cần phụ đề

SRT và VTT chứa các cue phụ đề có thời điểm bắt đầu/kết thúc. Chúng phù hợp với player hoặc pipeline xử lý video. Không cần tự dựng timestamp bằng cách chia đều độ dài transcript; hãy dùng timestamp mà provider trả về.

SRT và VTT không giống JSON. Nếu ứng dụng cần đọc dữ liệu thành object, cần parser phù hợp với định dạng phụ đề.

### 5.4. Chọn verbose_json khi cần metadata

`verbose_json` hữu ích khi cần thêm thời lượng audio, ngôn ngữ được nhận diện, usage, các segment hoặc timestamp theo từ. Với OpenAI, timestamp granularities chỉ được dùng khi response format là `verbose_json`.

Có thể yêu cầu:

- `segment`: timestamp ở cấp phân đoạn.
- `word`: timestamp ở cấp từ.
- Cả hai nếu ứng dụng cần đồng thời hai mức.

Tài liệu OpenAI cho biết timestamp ở cấp segment không làm tăng độ trễ, trong khi timestamp theo từ có thể làm tăng độ trễ. Chỉ yêu cầu độ chi tiết mà ứng dụng thực sự sử dụng.

### 5.5. Chọn diarized_json khi cần phân biệt người nói

Diarization chia transcript thành các đoạn gắn với người nói. `diarized_json` của OpenAI yêu cầu model `gpt-4o-transcribe-diarize`. Kết quả có thể chứa speaker attribution theo từng segment.

Một số cấu hình cho phép cung cấp tên người nói đã biết cùng audio reference tương ứng. Tài liệu OpenAI giới hạn tối đa bốn speaker reference trong tùy chọn này; tên và reference được ghép theo vị trí. Audio reference có thể được biểu diễn dưới dạng data URL, vì vậy cần kiểm soát kích thước, quyền truy cập và thời hạn lưu giữ.

Diarization là dự đoán của model. Không xem speaker label là bằng chứng nhận dạng danh tính. Với biên bản pháp lý, y tế hoặc nghiệp vụ quan trọng, cần bước xác minh người nói.

## 6. Cấu hình OpenAI transcription

Ở Spring AI hiện hành, auto-configuration của OpenAI transcription được chọn bằng property cấp cao `spring.ai.model.audio.transcription`. Các tùy chọn provider nằm dưới `spring.ai.openai.audio.transcription`.

Ví dụ `application.yml`:

~~~yaml
spring:
  ai:
    model:
      audio:
        transcription: openai
    openai:
      api-key: ${OPENAI_API_KEY}
      audio:
        transcription:
          model: whisper-1
          language: vi
          prompt: >
            Chép nguyên văn bằng tiếng Việt.
            Giữ đúng tên riêng và thuật ngữ kỹ thuật.
          response-format: verbose_json
          timestamp-granularities:
            - segment
            - word
          temperature: 0
~~~

Ví dụ trên minh họa cấu hình transcription của OpenAI. Tên property, giá trị mặc định và model được hỗ trợ có thể thay đổi giữa các phiên bản Spring AI. Hãy đối chiếu tài liệu của đúng phiên bản BOM trong dự án.

Một số property đáng chú ý:

| Property | Ý nghĩa |
|---|---|
| `spring.ai.model.audio.transcription` | Chọn provider transcription auto-configured, ví dụ `openai`. |
| `spring.ai.openai.audio.transcription.model` | Model transcription. |
| `spring.ai.openai.audio.transcription.language` | Mã ngôn ngữ nguồn theo ISO-639-1. |
| `spring.ai.openai.audio.transcription.prompt` | Prompt gợi ý cách chép lời. |
| `spring.ai.openai.audio.transcription.response-format` | Định dạng transcript. |
| `spring.ai.openai.audio.transcription.timestamp-granularities` | Mức timestamp, yêu cầu `verbose_json`. |
| `spring.ai.openai.audio.transcription.temperature` | Tham số sampling nếu model hỗ trợ. |

Credential nên lấy từ biến môi trường hoặc secret manager. Không commit API key vào repository và không gửi credential về client.

### 6.1. Ghi đè tùy chọn ở runtime

Khi mỗi request cần ngôn ngữ hoặc format khác nhau, có thể truyền options trực tiếp vào `AudioTranscriptionPrompt`:

~~~java
OpenAiAudioTranscriptionOptions options =
    OpenAiAudioTranscriptionOptions.builder()
        .model("whisper-1")
        .language("vi")
        .prompt("""
            Chép nguyên văn bằng tiếng Việt.
            Giữ nguyên tên người và tên sản phẩm.
            """)
        .temperature(0f)
        .responseFormat(AudioResponseFormat.VERBOSE_JSON)
        .timestampGranularities(List.of(
            TranscriptionCreateParams.TimestampGranularity.SEGMENT,
            TranscriptionCreateParams.TimestampGranularity.WORD
        ))
        .build();

AudioTranscriptionPrompt prompt =
    new AudioTranscriptionPrompt(audioResource, options);

AudioTranscriptionResponse response = transcriptionModel.call(prompt);
~~~

Các kiểu `AudioResponseFormat` và `TimestampGranularity` thuộc OpenAI Java SDK được Spring AI sử dụng. Nếu phiên bản dependency của dự án có API builder khác, hãy dùng kiểu được cung cấp trong phiên bản đó. `timestampGranularities` chỉ có ý nghĩa với `verbose_json`.

Tùy chọn runtime cho phép mỗi request thay đổi format hoặc language mà không cần đổi cấu hình toàn ứng dụng. Tuy nhiên, không nên để client truyền tùy ý model ID, response format hoặc speaker references nếu backend chưa kiểm tra chúng trong allowlist.

## 7. Cấu hình Google GenAI transcription

Google GenAI dùng cấu hình khác OpenAI. Tài liệu Spring AI hiện hành sử dụng mã ngôn ngữ BCP-47 và property `response-mime-type` để mô tả MIME type của response, ví dụ `text/plain`.

Ví dụ:

~~~yaml
spring:
  ai:
    model:
      audio:
        transcription: google-genai
    google:
      genai:
        transcription:
          model: gemini-3.5-transcribe
          language: vi-VN
          prompt: >
            Chép nguyên văn nội dung tiếng Việt.
            Giữ nguyên tên riêng và thuật ngữ chuyên môn.
          response-mime-type: text/plain
~~~

Google GenAI hỗ trợ cấu hình transcription với Gemini Developer API hoặc Vertex AI. Cấu hình kết nối và xác thực khác nhau, nhưng các tùy chọn transcription có thể đặt trong cùng prefix `spring.ai.google.genai.transcription`.

Một số tùy chọn được tài liệu hiện hành liệt kê:

| Property | Vai trò |
|---|---|
| `model` | Chọn model transcription. |
| `language` | Gợi ý ngôn ngữ audio theo BCP-47, ví dụ `vi-VN`. |
| `prompt` | Chỉ dẫn transcription, từ vựng hoặc format mong muốn. |
| `temperature` | Điều chỉnh sampling nếu model hỗ trợ. |
| `top-p`, `top-k` | Điều chỉnh cách sampling. |
| `candidate-count` | Số candidate transcription nếu model hỗ trợ. |
| `max-output-tokens` | Giới hạn số token đầu ra. |
| `response-mime-type` | MIME type của response, ví dụ `text/plain`. |
| `seed` | Seed sampling nếu model hỗ trợ. |

Không thay `response-mime-type` của Google bằng `response-format` của OpenAI. Đây là hai hợp đồng cấu hình khác nhau. Google GenAI không tự động cung cấp các format SRT, VTT hoặc `diarized_json` chỉ vì OpenAI có các format đó.

Tài liệu hiện hành nêu `gemini-3.5-transcribe` cho transcription file thông thường và `gemini-3.5-transcribe-live` cho speech-to-text thời gian thực qua Gemini Live API. Model ID và khả năng có thể thay đổi; hãy kiểm tra danh sách model khả dụng tại thời điểm triển khai.

## 8. Đọc transcript và metadata từ response

API chung trả transcript qua `AudioTranscriptionResponse`:

~~~java
AudioTranscriptionResponse response = transcriptionModel.call(prompt);

AudioTranscription result = response.getResult();
String transcript = result.getOutput();

AudioTranscriptionResponseMetadata responseMetadata =
    response.getMetadata();
~~~

Hai vị trí metadata có phạm vi khác nhau:

- `response.getMetadata()`: metadata cấp response, mô tả toàn bộ lần gọi.
- `response.getResult().getMetadata()`: metadata gắn với kết quả transcript cụ thể.

Với ứng dụng chỉ cần nội dung, `response.getResult().getOutput()` là phần văn bản chính. Nếu cần metadata, đừng dùng tiện ích `transcribe(...)` trả về mỗi `String`, vì nó bỏ qua cấu trúc response.

Metadata có thể không tồn tại hoặc chỉ được một số provider/format hỗ trợ. Hãy kiểm tra null và kiểu metadata trước khi đọc trường cụ thể.

## 9. Metadata của OpenAI khi dùng verbose_json hoặc diarized_json

Với OpenAI, Spring AI cung cấp `OpenAiAudioTranscriptionResponseMetadata`. Theo tài liệu hiện hành, metadata này có các thông tin:

| Getter | Nội dung | Điều kiện |
|---|---|---|
| `getDuration()` | Thời lượng audio theo giây. | Chỉ khi API trả về. |
| `getLanguage()` | Ngôn ngữ đầu vào được phát hiện. | Chỉ khi API trả về. |
| `getUsage()` | Usage object theo kiểu của OpenAI SDK. | Chỉ khi API trả về. |
| `getSegments()` | Danh sách phân đoạn transcript. | Có với format giàu metadata; kiểu phần tử phụ thuộc format. |
| `getWords()` | Danh sách từ có timestamp. | Chỉ được điền khi `verbose_json` yêu cầu timestamp cấp từ. |

Các trường `duration`, `usage`, `segments` và `words` chỉ được OpenAI trả cho `verbose_json` và `diarized_json`; ở các format khác, accessor có thể trả `null` hoặc danh sách rỗng. Với `diarized_json`, API không trả duration theo tài liệu hiện hành.

Ví dụ đọc metadata có kiểm tra kiểu:

~~~java
AudioTranscriptionResponse response = transcriptionModel.call(prompt);
String transcript = response.getResult().getOutput();

AudioTranscriptionResponseMetadata metadata = response.getMetadata();

if (metadata instanceof OpenAiAudioTranscriptionResponseMetadata openAi) {
    Double durationSeconds = openAi.getDuration();
    String detectedLanguage = openAi.getLanguage();
    Object providerUsage = openAi.getUsage();
    List<?> segments = openAi.getSegments();
    List<TranscriptionWord> words = openAi.getWords();

    log.info(
        "Audio duration={}, detected language={}, segment count={}, word count={}",
        durationSeconds,
        detectedLanguage,
        segments == null ? 0 : segments.size(),
        words == null ? 0 : words.size()
    );
}
~~~

`getUsage()` trả object theo kiểu provider-native, không phải một DTO usage chung cho mọi nhà cung cấp. `getSegments()` trả `List<?>` vì kiểu segment có thể khác giữa `verbose_json` và `diarized_json`. Nếu ứng dụng cần lưu dữ liệu lâu dài, hãy chuyển các kiểu provider-specific thành DTO nội bộ của ứng dụng.

### 9.1. Metadata không có không đồng nghĩa transcription thất bại

Nếu chọn `text`, transcript vẫn có thể hợp lệ trong khi `getDuration()` hoặc `getSegments()` là null. Đây là khác biệt do response format, không nhất thiết là lỗi model.

Hãy phân biệt:

- Transcript rỗng: có thể audio không có lời nói, âm thanh không rõ hoặc model không trả nội dung.
- Metadata rỗng: format hoặc provider không cung cấp trường đó.
- Request lỗi: provider từ chối, timeout hoặc xảy ra lỗi transport.
- Metadata thiếu ngoài dự kiến: cần kiểm tra format, model, phiên bản SDK và response thô theo chính sách logging.

Không dùng metadata như điều kiện duy nhất để xác định transcript có hợp lệ hay không.

## 10. Metadata và diarization

Với cuộc hội thoại nhiều người, metadata segment có thể chứa:

- Nội dung văn bản của segment.
- Thời điểm bắt đầu và kết thúc.
- Nhãn người nói hoặc speaker ID nếu model hỗ trợ diarization.

Một transcript diarized có thể được biểu diễn về mặt khái niệm:

~~~json
{
  "segments": [
    {
      "speaker": "speaker_0",
      "start": 0.4,
      "end": 2.1,
      "text": "Xin chào mọi người."
    },
    {
      "speaker": "speaker_1",
      "start": 2.3,
      "end": 4.0,
      "text": "Chúng ta bắt đầu nhé."
    }
  ]
}
~~~

Đây là ví dụ minh họa cấu trúc, không phải schema cố định cho mọi provider. Tên trường, kiểu segment và cách biểu diễn speaker phụ thuộc API. Hãy dùng kiểu SDK thực tế hoặc chuyển đổi sang DTO nội bộ.

Diarization trả lời câu hỏi “đoạn này có thể thuộc người nói nào?” chứ không xác minh danh tính ngoài đời. Speaker ID thường là nhãn trong một phiên audio, không nên được lưu như định danh người dùng lâu dài nếu chưa có bước xác thực riêng.

## 11. Phân biệt transcript, format và metadata trong code nghiệp vụ

Một service nên giữ phần text độc lập với metadata:

~~~java
public record TranscriptionResult(
    String text,
    String requestedLanguage,
    String detectedLanguage,
    Double durationSeconds,
    String responseFormat,
    List<TranscriptSegment> segments
) {}

public record TranscriptSegment(
    String speaker,
    Double startSeconds,
    Double endSeconds,
    String text
) {}
~~~

DTO trên là kiểu dữ liệu nội bộ do ứng dụng định nghĩa. Khi map response:

1. Lấy text từ `response.getResult().getOutput()`.
2. Lưu language đã yêu cầu từ options hoặc request context.
3. Lấy detected language từ metadata nếu provider có trả.
4. Chuyển duration và segments nếu metadata hỗ trợ.
5. Giữ response format đã chọn để biết trường nào có thể kỳ vọng.
6. Ghi nhận provider/model để giải thích khác biệt khi đổi integration.

Không gán `detectedLanguage = requestedLanguage` nếu provider không trả ngôn ngữ phát hiện. Hai trường này mang ý nghĩa khác nhau: một là gợi ý đầu vào, một là metadata từ kết quả.

## 12. Kiểm tra tương thích giữa model, format và tùy chọn

Trước khi gọi provider, ứng dụng nên xác thực tổ hợp cấu hình:

| Yêu cầu | Điều kiện cần kiểm tra |
|---|---|
| `verbose_json` | Model và endpoint hỗ trợ format này. |
| Timestamp cấp từ | Dùng `verbose_json` và yêu cầu granularity `word`. |
| Timestamp cấp segment | Dùng `verbose_json` và yêu cầu granularity `segment` nếu cần rõ ràng. |
| `diarized_json` | OpenAI yêu cầu model `gpt-4o-transcribe-diarize`. |
| Speaker names/references | Chỉ dùng với model diarization và ghép đúng thứ tự. |
| Language hint | Dùng mã ngôn ngữ đúng quy ước provider. |
| Google response MIME type | Dùng MIME type được Google GenAI hỗ trợ, không dùng format enum của OpenAI. |

Không gửi mọi tùy chọn cùng lúc cho mọi model. Việc truyền option không được hỗ trợ có thể làm provider từ chối request hoặc bỏ qua trường đó.

Một cách tổ chức là tạo cấu hình transcription theo use case, ví dụ `plainTranscript`, `subtitleTranscript` và `meetingTranscript`. Mỗi cấu hình chỉ chứa những trường cần thiết thay vì cho phép client tự ghép các tùy chọn bất kỳ.

## 13. Khác biệt giữa API chung và provider-specific options

API chung giúp service phụ thuộc vào `TranscriptionModel` và `AudioTranscriptionPrompt`. Nhưng khi cần tính năng riêng, ứng dụng phải dùng class options của provider:

| Nhu cầu | API chung | Mở rộng provider |
|---|---|---|
| Gửi audio resource | `AudioTranscriptionPrompt` | Không cần nếu provider hỗ trợ chung. |
| Gọi transcription | `TranscriptionModel.call(...)` | Model implementation cụ thể. |
| Lấy transcript | `AudioTranscriptionResponse.getResult().getOutput()` | Không cần. |
| Đặt language | `AudioTranscriptionOptions` | Quy ước mã ngôn ngữ và builder phụ thuộc provider. |
| Chọn response format | Không có một danh sách format dùng chung cho mọi provider. | `OpenAiAudioTranscriptionOptions.responseFormat(...)` hoặc option tương ứng của provider. |
| Timestamp/diarization | Không có bảo đảm chung. | Tùy chọn riêng của model/provider. |
| Đọc metadata chi tiết | `AudioTranscriptionResponseMetadata` | Cast sang metadata cụ thể nếu cần trường riêng. |

Nếu ứng dụng cần đổi provider thường xuyên, hãy đặt một interface nội bộ quanh các capability bắt buộc. Ví dụ, nếu nghiệp vụ bắt buộc có timestamp segment, chỉ chấp nhận provider/model có thể cung cấp dữ liệu đó; không âm thầm trả transcript text rồi giả lập timestamp.

## 14. Xử lý cấu hình runtime an toàn

Ngôn ngữ hoặc format có thể thay đổi theo loại audio, nhưng backend cần kiểm soát:

- Allowlist mã ngôn ngữ và format được phép.
- Allowlist model ID và tính năng hỗ trợ.
- Giới hạn thời lượng, kích thước file và định dạng audio đầu vào.
- Giới hạn số speaker reference và kích thước reference.
- Quyền truy cập file và conversation.
- Timeout, retry và giới hạn request đồng thời.

Không để người dùng gửi một tên model tùy ý rồi chuyển trực tiếp vào provider. Model ID có thể làm thay đổi chi phí, tính năng hoặc khu vực xử lý dữ liệu.

Nếu cho phép thay đổi `responseFormat` ở runtime, hãy xác định rõ kiểu dữ liệu API trả về. Ví dụ, endpoint nội bộ mong đợi transcript text nhưng client yêu cầu `vtt` sẽ khiến code downstream parse sai nếu không có nhánh xử lý.

## 15. Bảo mật và quyền riêng tư với audio metadata

Audio có thể chứa giọng nói, thông tin cá nhân, thông tin tài chính hoặc nội dung cuộc họp nội bộ. Transcript và metadata cũng có thể nhạy cảm:

- Không log file audio, data URL hoặc speaker reference.
- Không ghi transcript đầy đủ vào log mặc định.
- Giới hạn ai được tải audio và đọc transcript.
- Thiết lập thời hạn lưu giữ cho audio gốc, transcript và timestamp.
- Che thông tin cá nhân khi đưa vào log hoặc hệ thống quan sát.
- Không xem speaker ID là xác minh danh tính.
- Kiểm tra điều khoản và khu vực xử lý của provider trước khi gửi audio.

Metadata usage hoặc duration thường ít nhạy cảm hơn nội dung nhưng vẫn có thể tiết lộ thói quen sử dụng hoặc thời lượng cuộc gọi. Chỉ lưu những trường phục vụ nghiệp vụ và vận hành.

## 16. Kiểm thử tùy chọn và metadata

Nên tách kiểm thử cấu hình khỏi kiểm thử model thật.

### 16.1. Unit test

Dùng mock hoặc fake `TranscriptionModel` để kiểm tra:

- Request truyền đúng `AudioTranscriptionOptions`.
- Language code được chọn đúng theo provider.
- Format được chọn theo use case.
- Code đọc transcript từ `getResult().getOutput()`.
- Metadata null hoặc danh sách rỗng không làm ứng dụng lỗi.
- Mapping `verbose_json` và diarized response không làm mất timestamp/speaker.
- Provider metadata được chuyển sang DTO nội bộ đúng cách.

Ví dụ kiểm tra một service nhận transcript:

~~~java
@Test
void returnsTranscriptText() {
    AudioTranscription transcription =
        new AudioTranscription("Xin chào.");
    AudioTranscriptionResponse response =
        new AudioTranscriptionResponse(transcription);

    when(transcriptionModel.call(any(AudioTranscriptionPrompt.class)))
        .thenReturn(response);

    String result = service.transcribe(audioResource, options);

    assertThat(result).isEqualTo("Xin chào.");
}
~~~

Ví dụ trên minh họa cách kiểm tra service với response giả. Constructor và fixture metadata có thể khác theo phiên bản Spring AI; hãy dùng API thực tế của dependency dự án.

### 16.2. Integration test

Với provider thật, nên có tập audio kiểm thử đã được phép sử dụng và transcript tham chiếu do con người xác minh. Đánh giá:

- Tỷ lệ từ được nhận diện đúng.
- Độ chính xác tên riêng, số liệu và thuật ngữ.
- Khả năng nhận diện ngôn ngữ.
- Độ lệch timestamp nếu có.
- Chất lượng phân đoạn và diarization nếu có.
- Định dạng response parse được.
- Thời gian xử lý và chi phí.

Không yêu cầu transcript phải giống tuyệt đối giữa các lần chạy nếu model có tính không tất định. Hãy dùng chỉ số như WER/CER, kiểm tra trường quan trọng và đánh giá thủ công trên các trường hợp khó.

## 17. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Transcript sai ngôn ngữ | Language hint không đúng hoặc model tự nhận diện sai. | Kiểm tra mã ngôn ngữ, thử bỏ hint hoặc dùng model phù hợp. |
| Provider từ chối language | Mã ISO-639-1 bị gửi cho provider yêu cầu BCP-47 hoặc ngược lại. | Chuẩn hóa mã theo provider. |
| Không có timestamp | Chọn `text`, `json` hoặc chưa yêu cầu granularities. | Dùng format hỗ trợ timestamp và cấu hình granularity. |
| `getWords()` trả null | Không dùng `verbose_json` hoặc không yêu cầu timestamp cấp từ. | Kiểm tra response format và `timestamp-granularities`. |
| Không có metadata duration | Format không cung cấp metadata hoặc API không trả trường này. | Chọn format phù hợp và xử lý null. |
| Không có speaker labels | Model không hỗ trợ diarization hoặc format/model chưa đúng. | Kiểm tra `gpt-4o-transcribe-diarize` và `diarized_json`. |
| Google không nhận `response-format` | Đang dùng tên property của OpenAI. | Dùng `response-mime-type` theo tài liệu Google GenAI. |
| Transcript bị lẫn tên riêng | Prompt chưa cung cấp vocabulary hint hoặc audio không rõ. | Bổ sung từ vựng và hậu kiểm các trường quan trọng. |
| Đổi provider làm mất metadata | Provider mới không cung cấp trường tương đương. | Kiểm tra capability trước khi chuyển và biểu diễn metadata tùy chọn. |

## 18. Bài tập thực hành

Xây dựng chức năng transcription cho một ứng dụng ghi biên bản:

1. Tạo service dùng `TranscriptionModel`.
2. Nhận audio resource cùng lựa chọn ngôn ngữ đã được backend xác thực.
3. Tạo `AudioTranscriptionPrompt` với options phù hợp.
4. Thử OpenAI `text` để lấy transcript đơn giản.
5. Chuyển sang `verbose_json` và yêu cầu timestamp segment/word.
6. Đọc duration, detected language, usage, segments và words khi metadata có sẵn.
7. Thử `diarized_json` với model hỗ trợ và kiểm tra speaker labels.
8. Tạo cấu hình Google GenAI với mã BCP-47 và `response-mime-type`.
9. Chuyển kết quả sang DTO nội bộ, giữ metadata tùy chọn.
10. Viết test cho metadata null, format không tương thích và language code sai.

So sánh transcript giữa các format, ghi nhận trường metadata có/không có, độ trễ và chi phí. Xác định chính xác tính năng nào là yêu cầu bắt buộc của nghiệp vụ trước khi chọn provider/model.

## 19. Những điểm cần nhớ

- `TranscriptionModel` là API chung để chuyển audio thành text; `AudioTranscriptionPrompt` mang resource và options.
- `AudioTranscriptionResponse` giữ transcript cùng response metadata; dùng `call(prompt)` khi cần metadata.
- Language là gợi ý về ngôn ngữ nguồn, không mặc nhiên là ngôn ngữ đích để dịch.
- OpenAI dùng mã ISO-639-1 như `vi`; Google GenAI dùng BCP-47 như `vi-VN`.
- Response format phụ thuộc provider/model; OpenAI có `text`, `json`, `srt`, `vtt`, `verbose_json` và `diarized_json` theo capability.
- Timestamp granularity cần format tương thích; timestamp từ có thể tăng độ trễ.
- Metadata chi tiết chỉ xuất hiện khi provider và format hỗ trợ; hãy kiểm tra null và kiểu metadata.
- `verbose_json`/`diarized_json` của OpenAI có thể cung cấp duration, detected language, usage, segments và words; không giả định các format khác cũng có.
- Diarization phân đoạn theo speaker nhưng không xác minh danh tính thật.
- Khi đổi provider, giữ API chung ở tầng service và kiểm tra lại mọi capability riêng.

## Tài liệu tham khảo

- [Spring AI — Transcription API](https://docs.spring.io/spring-ai/reference/api/audio/transcriptions.html)
- [Spring AI — OpenAI Transcriptions](https://docs.spring.io/spring-ai/reference/api/audio/transcriptions/openai-transcriptions.html)
- [Spring AI — Google GenAI Transcriptions](https://docs.spring.io/spring-ai/reference/api/audio/transcriptions/google-genai-transcriptions.html)
- [Spring AI — Audio Transcription API types](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/audio/transcription/package-summary.html)
