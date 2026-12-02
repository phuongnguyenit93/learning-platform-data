# Chuyển lời nói thành văn bản bằng Transcription API

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả pipeline chuyển tệp âm thanh thành văn bản trong ứng dụng Spring Boot.
- Sử dụng abstraction `AudioTranscriptionModel`, `AudioTranscriptionPrompt` và `AudioTranscriptionResponse` của Spring AI.
- Chuẩn bị audio dưới dạng Spring `Resource` và kiểm tra tệp trước khi gửi đến provider.
- Cấu hình ngôn ngữ, model và các tùy chọn transcription theo khả năng của provider.
- Đọc transcript, metadata hoặc segments khi API hỗ trợ.
- Xử lý audio dài, lỗi định dạng, timeout, nội dung rỗng và dữ liệu nhạy cảm.
- Kiểm thử dịch vụ transcription mà không phụ thuộc vào dịch vụ AI bên ngoài.

## 1. Transcription API giải quyết việc gì?

Speech-to-text, hay transcription, là quá trình nhận âm thanh có lời nói và chuyển nội dung lời nói thành văn bản. Ứng dụng có thể dùng transcript để tìm kiếm cuộc gọi, tạo biên bản họp, lập phụ đề, hỗ trợ khách hàng hoặc phân tích phản hồi bằng các bước xử lý văn bản tiếp theo.

Một luồng transcription điển hình gồm:

1. Nhận tệp audio từ người dùng hoặc hệ thống khác.
2. Xác thực quyền truy cập và kiểm tra định dạng, kích thước, thời lượng.
3. Chọn model/provider và thiết lập tùy chọn transcription.
4. Gửi audio đến Transcription API.
5. Nhận transcript cùng metadata hoặc segments nếu provider hỗ trợ.
6. Chuẩn hóa, kiểm tra và lưu kết quả theo chính sách ứng dụng.

Transcription khác với translation. Transcription giữ nguyên ngôn ngữ được nói và chuyển lời nói thành văn bản; translation chuyển nội dung sang một ngôn ngữ khác. Một số provider cung cấp cả hai tác vụ, nhưng endpoint, model và options có thể khác nhau.

Transcript cũng không phải bản ghi âm. Nó thường không giữ đầy đủ ngữ điệu, âm thanh nền, khoảng ngừng, cảm xúc hoặc mọi đặc điểm của giọng nói. Nếu nghiệp vụ cần bản ghi gốc, ứng dụng phải quản lý tệp audio riêng.

## 2. Các abstraction audio trong Spring AI

Spring AI cung cấp abstraction dành cho tác vụ audio. Với transcription, những kiểu thường gặp gồm:

| Thành phần | Vai trò |
| --- | --- |
| `AudioTranscriptionModel` | API gọi model chuyển audio thành văn bản. |
| `AudioTranscriptionPrompt` | Đóng gói audio đầu vào và các tùy chọn transcription. |
| `AudioTranscriptionResponse` | Kết quả trả về từ model. |
| `AudioTranscription` | Nội dung transcript và thông tin liên quan của kết quả. |
| `Resource` | Đại diện nguồn audio như tệp trên filesystem hoặc dữ liệu trong bộ nhớ. |

Provider integration chuyển các abstraction này thành request phù hợp với API của nhà cung cấp. Provider có thể khác nhau về model ID, định dạng tệp, giới hạn dung lượng, ngôn ngữ, timestamp, diarization và response format.

Tên package, constructor và tập options phụ thuộc phiên bản Spring AI. Hãy đối chiếu API của starter đã khai báo trong dự án. Không giả định mọi provider hỗ trợ cùng một tập tính năng chỉ vì chúng đều triển khai transcription.

## 3. Gọi AudioTranscriptionModel với một tệp audio

Ví dụ dưới đây minh họa service nhận một `Resource`. Tệp có thể đến từ filesystem, upload HTTP hoặc kho lưu trữ do ứng dụng quản lý:

```java
import org.springframework.ai.audio.transcription.AudioTranscriptionModel;
import org.springframework.ai.audio.transcription.AudioTranscriptionPrompt;
import org.springframework.ai.audio.transcription.AudioTranscriptionResponse;
import org.springframework.core.io.Resource;
import org.springframework.stereotype.Service;

@Service
public class TranscriptionService {

    private final AudioTranscriptionModel transcriptionModel;

    public TranscriptionService(AudioTranscriptionModel transcriptionModel) {
        this.transcriptionModel = transcriptionModel;
    }

    public String transcribe(Resource audioResource) {
        AudioTranscriptionPrompt prompt = new AudioTranscriptionPrompt(
                audioResource);

        AudioTranscriptionResponse response = transcriptionModel.call(prompt);

        if (response == null || response.getResult() == null
                || response.getResult().getOutput() == null) {
            throw new IllegalStateException("Transcription API không trả transcript");
        }

        return response.getResult().getOutput();
    }
}
```

Trong ví dụ:

- `Resource` biểu diễn nguồn audio; với tệp trên filesystem, có thể tạo bằng `new FileSystemResource(file)`.
- `AudioTranscriptionPrompt` đóng gói audio để gửi đi.
- `AudioTranscriptionModel.call(...)` thực hiện lời gọi đồng bộ.
- `AudioTranscriptionResponse` chứa kết quả; `getResult().getOutput()` lấy transcript ở dạng văn bản trong API tương ứng.

Đây là ví dụ tối giản. Trong ứng dụng thực tế, không nên nhận một đường dẫn filesystem tùy ý từ HTTP client rồi mở trực tiếp. Ứng dụng cần quản lý vị trí tệp, quyền truy cập và giới hạn kích thước trước khi tạo `Resource`.

## 4. Nhận audio từ HTTP upload

Một API có thể nhận tệp bằng `MultipartFile`. Với tệp nhỏ đã giới hạn dung lượng, có thể tạo `ByteArrayResource`:

```java
import java.io.IOException;

import org.springframework.core.io.ByteArrayResource;
import org.springframework.core.io.Resource;
import org.springframework.web.multipart.MultipartFile;

Resource toAudioResource(MultipartFile file) throws IOException {
    byte[] bytes = file.getBytes();
    String safeFilename = "uploaded-audio.wav";

    return new ByteArrayResource(bytes) {
        @Override
        public String getFilename() {
            return safeFilename;
        }
    };
}
```

Tên file trong ví dụ là tên do ứng dụng đặt sau khi xác định định dạng thực tế. Không dùng trực tiếp tên do client gửi để tạo đường dẫn lưu trữ hoặc tên file trên filesystem.

`MultipartFile.getBytes()` nạp toàn bộ tệp vào bộ nhớ. Cách này phù hợp với giới hạn upload nhỏ; với audio lớn, nên dùng streaming hoặc lưu tạm vào vùng lưu trữ có kiểm soát rồi tạo `FileSystemResource`. Cần đặt giới hạn cho cả HTTP multipart và tầng xử lý nghiệp vụ.

Controller minh họa:

```java
import java.io.IOException;

import org.springframework.core.io.ByteArrayResource;
import org.springframework.core.io.Resource;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

@RestController
public class TranscriptionController {

    private final TranscriptionService transcriptionService;

    public TranscriptionController(TranscriptionService transcriptionService) {
        this.transcriptionService = transcriptionService;
    }

    @PostMapping(
            value = "/api/audio/transcriptions",
            consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public TranscriptionResult transcribe(@RequestPart("file") MultipartFile file)
            throws IOException {
        if (file.isEmpty() || file.getSize() > 10 * 1024 * 1024) {
            throw new IllegalArgumentException("Tệp audio rỗng hoặc vượt giới hạn 10 MB");
        }

        // Ví dụ này giả định bước kiểm tra nội dung trước đó đã xác nhận tệp WAV.
        byte[] bytes = file.getBytes();
        Resource audioResource = new ByteArrayResource(bytes) {
            @Override
            public String getFilename() {
                return "uploaded-audio.wav";
            }
        };

        return new TranscriptionResult(transcriptionService.transcribe(audioResource));
    }

    public record TranscriptionResult(String text) {
    }
}
```

Controller này chỉ minh họa hợp đồng HTTP. Trước khi gọi service, ứng dụng cần xác thực người dùng, kiểm tra kích thước, MIME type và nội dung tệp, sau đó mới chuyển dữ liệu vào transcription model.

## 5. Cấu hình model và tùy chọn transcription

Các provider thường cho phép cấu hình một số thông tin như:

- Model ID dành cho transcription.
- Ngôn ngữ được nói, nếu ứng dụng biết trước.
- Prompt gợi ý từ vựng hoặc ngữ cảnh chuyên ngành.
- Response format, ví dụ transcript thuần hoặc cấu trúc chi tiết hơn.
- Temperature hoặc tham số riêng khác nếu model hỗ trợ.
- Tùy chọn timestamp, segment hoặc speaker nếu endpoint cung cấp.

Không phải mọi model hỗ trợ tất cả các trường này. Một số API tự nhận diện ngôn ngữ; một số cho phép chỉ định language để cải thiện nhận dạng. Nếu khai báo sai ngôn ngữ, chất lượng có thể giảm.

Spring AI có thể cung cấp options chung và options riêng cho provider. Với tích hợp OpenAI, ví dụ có lớp options chuyên biệt cho transcription. Cách tạo options và tên field thay đổi theo phiên bản; hãy sử dụng kiểu options của starter đang dùng và kiểm tra tài liệu model đích.

Nguyên tắc cấu hình:

- Chọn model có hỗ trợ ngôn ngữ và định dạng audio của ứng dụng.
- Chỉ truyền những options đã được provider xác nhận hỗ trợ.
- Dùng giá trị mặc định rõ ràng cho tác vụ thông thường.
- Giới hạn model và options do client bên ngoài có thể chọn.
- Không đặt API key trong mã nguồn hoặc file cấu hình được commit.

## 6. Ngôn ngữ, prompt và từ vựng chuyên ngành

Transcription có thể dùng nhận diện ngôn ngữ tự động hoặc ngôn ngữ được chỉ định. Khi audio chứa nhiều ngôn ngữ, tên riêng, mã sản phẩm hoặc thuật ngữ kỹ thuật, cần kiểm tra khả năng xử lý của model.

Một số API cho phép truyền prompt ngắn làm ngữ cảnh, ví dụ danh sách tên riêng hoặc thuật ngữ thường gặp. Prompt này hỗ trợ model nhận diện từ vựng; nó không phải bản transcript mong muốn và không nên chứa dữ liệu bí mật không cần thiết.

Ví dụ ngữ cảnh nghiệp vụ có thể gồm:

```text
Tên sản phẩm: Nova X, Nova Mini
Thuật ngữ: bảo hành mở rộng, mã RMA, đối soát
Tên thương hiệu: Acme
Ngôn ngữ chính: tiếng Việt
```

Không nên ép transcript phải chứa từ trong prompt nếu audio không nói từ đó. Ứng dụng cần xem prompt là gợi ý ngữ cảnh và vẫn đánh giá kết quả dựa trên âm thanh thực tế.

## 7. Đọc transcript và metadata

Ở dạng đơn giản, ứng dụng chỉ cần lấy chuỗi transcript:

```java
AudioTranscriptionResponse response = transcriptionModel.call(prompt);
String transcript = response.getResult().getOutput();
```

Một số provider còn trả metadata như model, ngôn ngữ nhận diện, thời lượng, usage hoặc request ID. Một số response format chi tiết có thể trả segments và timestamp. Những trường này phụ thuộc endpoint và có thể không được ánh xạ đầy đủ vào abstraction chung của Spring AI.

Nếu ứng dụng cần timestamp hoặc speaker label, hãy xác nhận API thực sự trả các trường đó và cách Spring AI biểu diễn chúng. Không suy ra timestamp bằng cách chia đều độ dài transcript hoặc tự tạo speaker ID khi provider không cung cấp.

Nên chuẩn hóa kết quả thành DTO do ứng dụng sở hữu, ví dụ:

```java
import java.util.List;

public record TranscriptSegment(
        String text,
        Double startSeconds,
        Double endSeconds,
        String speaker) {
}

public record TranscriptionDocument(
        String text,
        String language,
        String modelId,
        List<TranscriptSegment> segments) {
}
```

Các trường `language`, `startSeconds`, `endSeconds` và `speaker` có thể không có. DTO cần biểu diễn được trường chưa biết hoặc vắng mặt thay vì giả định provider luôn trả đầy đủ.

## 8. Transcription, translation và diarization

Ba tác vụ thường được nhắc đến cùng nhau nhưng có mục đích khác nhau:

| Tác vụ | Kết quả | Câu hỏi cần đặt ra |
| --- | --- | --- |
| Transcription | Văn bản theo ngôn ngữ được nói. | Lời nói được nhận dạng chính xác đến đâu? |
| Translation | Nội dung được chuyển sang ngôn ngữ đích. | Ý nghĩa có được giữ đúng khi chuyển ngôn ngữ không? |
| Speaker diarization | Phân chia đoạn nói theo người nói. | Model có xác định đúng lượt nói và speaker không? |

Một số provider kết hợp timestamp và speaker labels trong response; một số yêu cầu endpoint hoặc model riêng. Diarization không đồng nghĩa nhận diện danh tính người nói. Speaker label như `speaker_1` chỉ là nhãn phân biệt trong bản ghi, trừ khi có một quy trình nhận dạng riêng được cho phép.

Nếu ứng dụng cần dịch transcript, nên giữ transcript gốc và bản dịch thành hai trường riêng để tránh mất dữ liệu nguồn.

## 9. Xử lý audio dài và chia đoạn

Provider thường đặt giới hạn về kích thước tệp, thời lượng, định dạng và thời gian xử lý. Audio dài hơn giới hạn có thể cần chia thành các đoạn trước khi gửi.

Khi chia đoạn:

- Chia ở khoảng lặng hoặc ranh giới câu nếu có thể.
- Giữ một khoảng overlap ngắn giữa các đoạn để tránh mất từ ở ranh giới.
- Ghi offset thời gian gốc của từng đoạn.
- Giữ thứ tự và chỉ ghép sau khi các đoạn hoàn tất.
- Xử lý trường hợp một đoạn thất bại mà không làm mất toàn bộ tiến trình.
- Tránh ghép lặp câu ở vùng overlap; cần logic đối chiếu có kiểm soát.

Không cắt tệp chỉ dựa trên số byte nếu việc cắt làm hỏng cấu trúc container hoặc codec. Nên dùng thư viện xử lý audio phù hợp để xác định thời lượng và tạo segment hợp lệ.

Việc chia đoạn có thể làm mất ngữ cảnh giữa các câu. Với cuộc họp dài, tên riêng hoặc nội dung nhiều lượt nói, cần lưu metadata thời gian và có bước hậu xử lý để kiểm tra tính liên tục của transcript.

## 10. Kiểm tra tệp trước khi gửi

Tên phần mở rộng và MIME type do client khai báo không đủ để xác nhận nội dung tệp. Trước khi gửi audio đến provider, ứng dụng nên kiểm tra:

1. Tệp có tồn tại và không rỗng không?
2. Kích thước có nằm trong giới hạn upload và giới hạn provider không?
3. Định dạng thực tế có được hỗ trợ không?
4. Codec, sample rate và số kênh có phù hợp không?
5. Thời lượng có nằm trong giới hạn tác vụ không?
6. Tệp có thể giải mã và không bị cắt cụt không?
7. Người gửi có quyền tải lên và xử lý bản ghi này không?

Nếu cần chuyển đổi định dạng, dùng công cụ xử lý audio đã được kiểm soát và giới hạn thời gian CPU, bộ nhớ cùng dung lượng đầu ra. Không thực thi file hoặc script đính kèm trong upload.

## 11. Xử lý lỗi transcription

Một số lỗi thường gặp:

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Tệp bị từ chối | Định dạng, codec, dung lượng hoặc thời lượng không được hỗ trợ. | Kiểm tra nội dung tệp và giới hạn của provider. |
| HTTP 401/403 | Credential sai hoặc thiếu quyền. | Kiểm tra secret và quyền truy cập model. |
| HTTP 429 | Vượt rate limit hoặc quota. | Dùng backoff có giới hạn và kiểm soát concurrency. |
| Timeout | Audio dài, provider chậm hoặc mạng không ổn định. | Đặt timeout phù hợp, chia đoạn nếu cần và theo dõi latency. |
| Transcript rỗng | Không có lời nói, âm thanh quá nhỏ hoặc model không nhận dạng được. | Kiểm tra audio, mức âm lượng và response metadata. |
| Nhận dạng sai ngôn ngữ | Ngôn ngữ không được hỗ trợ hoặc khai báo sai. | Kiểm tra capability và tùy chọn language. |
| Thiếu timestamp/segments | Response format hoặc model không hỗ trợ. | Chọn endpoint phù hợp hoặc coi trường đó là không khả dụng. |
| Transcript bị lặp ở ranh giới | Các đoạn overlap được ghép không đúng. | Lưu offset và loại phần trùng bằng logic có kiểm soát. |

Chỉ retry lỗi tạm thời như một số trường hợp 429, 5xx hoặc lỗi mạng. Không retry vô hạn với tệp sai định dạng, credential sai hoặc model không hỗ trợ. Khi chia audio thành nhiều đoạn, nên theo dõi trạng thái từng đoạn để có thể tiếp tục hoặc yêu cầu xử lý lại đúng phần thất bại.

## 12. Kiểm tra và hậu xử lý transcript

Transcript là kết quả nhận dạng xác suất, không phải bản ghi tuyệt đối chính xác. Chất lượng phụ thuộc chất lượng micro, tiếng ồn, giọng vùng miền, tốc độ nói, từ chuyên ngành và model.

Hậu xử lý có thể gồm:

- Chuẩn hóa khoảng trắng và dấu câu mà không thay đổi ý nghĩa.
- Giữ nguyên mã đơn, mã sản phẩm và tên riêng theo từ điển được phê duyệt.
- Đánh dấu đoạn có độ tin cậy thấp nếu provider cung cấp confidence.
- Cho phép người dùng sửa transcript trước khi dùng trong nghiệp vụ quan trọng.
- Đối chiếu thông tin quan trọng với hệ thống nguồn thay vì chỉ dựa trên lời nói.

Không tự động sửa từ ngữ theo cách làm thay đổi nội dung người nói. Nếu cần bản tóm tắt hoặc phân tích, giữ transcript gốc riêng với nội dung đã biên tập.

## 13. Kiểm thử TranscriptionService

Unit test nên mock `AudioTranscriptionModel` để kiểm tra service mà không gọi provider thật. Các trường hợp nên có:

- Transcript bình thường được trả về.
- Response hoặc result bị null.
- Output rỗng.
- Model ném exception.
- Tệp đầu vào rỗng hoặc vượt giới hạn bị chặn trước khi gọi model.
- Tệp có MIME type khai báo không khớp nội dung.
- Ngôn ngữ hoặc options không được hỗ trợ.
- Audio chia đoạn có một phần thất bại.

Ví dụ test minh họa cần dùng fixture `AudioTranscriptionResponse` phù hợp với phiên bản Spring AI trong dự án:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.ai.audio.transcription.AudioTranscriptionModel;

@ExtendWith(MockitoExtension.class)
class TranscriptionServiceTest {

    @Mock
    AudioTranscriptionModel transcriptionModel;

    @InjectMocks
    TranscriptionService transcriptionService;

    @Test
    void sendsAudioPromptToModel() {
        // Tạo AudioTranscriptionResponse fixture theo API của phiên bản đang dùng.
        // Cấu hình mock để trả transcript "Xin chào".
        // Gọi service và xác minh nội dung kết quả cùng lời gọi model.
    }
}
```

Phần tạo response fixture phụ thuộc builder/constructor của phiên bản Spring AI, nên cần dùng API thực tế trong dự án. Integration test có thể dùng một tệp audio ngắn, không nhạy cảm và provider test. Không đặt credential thật trong test source hoặc log.

Đánh giá chất lượng nên dùng tập audio đại diện với transcript chuẩn đã được người có chuyên môn xác nhận. Có thể đo Word Error Rate (WER), kiểm tra tên riêng và mã nghiệp vụ, đồng thời đánh giá riêng từng ngôn ngữ hoặc điều kiện âm thanh.

## 14. Bảo mật và quyền riêng tư

Audio có thể chứa giọng nói, tên người, số điện thoại, thông tin tài khoản hoặc nội dung nội bộ. Trước khi gửi đến provider, cần xác định cơ sở xử lý và quyền của người gửi.

Các nguyên tắc vận hành:

- Xác thực người dùng và kiểm tra quyền đối với bản ghi.
- Chỉ gửi phần audio cần thiết cho tác vụ.
- Dùng TLS và quản lý API key qua secret store hoặc biến môi trường.
- Giới hạn kích thước, thời lượng, concurrency và thời gian xử lý.
- Không ghi raw audio, Base64, API key hoặc transcript nhạy cảm vào log mặc định.
- Đặt retention cho tệp gốc, transcript và tệp tạm; xóa đúng hạn.
- Phân quyền truy cập transcript và audit thao tác đọc/tải.
- Kiểm tra chính sách lưu trữ, huấn luyện và xử lý dữ liệu của provider.

Nếu transcript được dùng cho quyết định ảnh hưởng đến khách hàng hoặc nhân viên, cần có cơ chế kiểm tra, sửa và khiếu nại phù hợp. Không xem nhận dạng tự động là bằng chứng duy nhất cho một quyết định quan trọng.

## 15. Ghi nhớ

Spring AI cung cấp `AudioTranscriptionModel` để gọi tác vụ speech-to-text. Ứng dụng đóng gói audio bằng `AudioTranscriptionPrompt`, gửi request và đọc transcript từ `AudioTranscriptionResponse`. Model/provider có thể hỗ trợ thêm ngôn ngữ, prompt gợi ý, timestamp, segments hoặc diarization, nhưng cần xác minh theo endpoint cụ thể.

Trước khi gọi API, hãy kiểm tra tệp, định dạng, kích thước, thời lượng và quyền xử lý. Sau khi nhận transcript, kiểm tra nội dung và metadata, xử lý lỗi có giới hạn và giữ transcript gốc khi hậu xử lý. Audio và transcript có thể chứa dữ liệu nhạy cảm, vì vậy cần quản lý credential, quyền truy cập, log và thời hạn lưu trữ.

## Câu hỏi tự kiểm tra

1. Transcription khác translation ở mục tiêu đầu ra nào?
2. `AudioTranscriptionModel`, `AudioTranscriptionPrompt` và `AudioTranscriptionResponse` đảm nhiệm vai trò gì?
3. Vì sao không nên nhận đường dẫn filesystem tùy ý từ HTTP client?
4. Những giới hạn nào cần kiểm tra trước khi gửi audio đến provider?
5. Khi nào cần timestamp, segments hoặc speaker diarization và vì sao không nên tự suy đoán các trường này?
6. Có thể dùng những tiêu chí nào để đánh giá chất lượng transcript?
