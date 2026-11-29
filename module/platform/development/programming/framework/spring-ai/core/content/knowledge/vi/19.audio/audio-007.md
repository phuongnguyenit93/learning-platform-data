# Nhận và lưu dữ liệu âm thanh hoặc xử lý theo luồng

Ứng dụng Spring Boot có thể nhận âm thanh từ trình duyệt hoặc thiết bị, lưu file để xử lý sau, hoặc chuyển dữ liệu qua một pipeline streaming. Với Spring AI, âm thanh đã được lưu có thể trở thành đầu vào cho mô hình chuyển giọng nói thành văn bản (speech-to-text) thông qua abstraction như **AudioTranscriptionModel**. Tuy nhiên, cần phân biệt **streaming dữ liệu upload** với **streaming suy luận âm thanh**: nhận file theo từng phần rồi lưu xong mới gọi mô hình vẫn là xử lý file theo request/response; xử lý âm thanh thời gian thực cần API streaming hoặc realtime mà provider/runtime hỗ trợ.

Bài học này trình bày đường đi của dữ liệu từ HTTP upload đến storage, metadata, xử lý bất đồng bộ và tích hợp transcription. Các ví dụ tập trung vào file audio hoàn chỉnh và cách tiếp nhận luồng lớn mà không tải toàn bộ nội dung vào bộ nhớ. API cụ thể của Spring AI và provider cần được đối chiếu với phiên bản dependency đang dùng.

## 1. Chọn luồng xử lý phù hợp

Trước khi triển khai, hãy xác định yêu cầu của chức năng:

| Nhu cầu | Cách tiếp cận | Đặc điểm |
|---|---|---|
| Người dùng gửi bản ghi âm | Multipart upload rồi lưu file | Dễ tích hợp với form và REST API |
| File lớn, không muốn giữ toàn bộ bytes trong heap | Ghi stream upload trực tiếp ra file hoặc object storage | Giảm áp lực bộ nhớ; vẫn cần giới hạn kích thước |
| Cần phiên âm sau khi upload | Lưu file, tạo job, gọi AudioTranscriptionModel | Phù hợp xử lý nền và retry có kiểm soát |
| Muốn hiển thị transcript từng phần khi file đã được nhận | Xử lý theo các segment/chunk nếu provider hỗ trợ | Cần giữ thứ tự, trạng thái và ranh giới chunk |
| Hội thoại âm thanh hai chiều theo thời gian thực | WebSocket/WebRTC hoặc realtime API của provider | Cần quản lý session, frame, độ trễ và giao thức riêng |

Một file upload hoàn chỉnh không tự trở thành một luồng nhận dạng realtime. API transcription dạng request/response thường nhận một Resource đại diện cho file đã có. Nếu muốn gửi các frame âm thanh liên tục và nhận transcript trong lúc người dùng đang nói, cần kiểm tra khả năng realtime/streaming cụ thể của provider; không nên giả định mọi AudioTranscriptionModel đều nhận Flux<DataBuffer>.

## 2. Hiểu định dạng và metadata của audio

Audio thường được truyền dưới dạng một file container như WAV, MP3, M4A hoặc WebM. Container có thể chứa một codec và các thông số âm thanh khác nhau. Những thông tin thường cần quan tâm:

- **MIME type:** loại nội dung khai báo trong HTTP, ví dụ audio/wav, audio/mpeg, audio/mp4 hoặc audio/webm.
- **Codec:** cách dữ liệu âm thanh được mã hóa, ví dụ PCM, AAC, MP3 hoặc Opus.
- **Sample rate:** số mẫu mỗi giây, ví dụ 16 kHz hoặc 48 kHz.
- **Channels:** số kênh, ví dụ mono hoặc stereo.
- **Bit depth/bitrate:** độ phân giải hoặc tốc độ bit tùy định dạng.
- **Duration:** thời lượng file.
- **File size:** dung lượng dữ liệu được upload.

Không phải provider transcription nào cũng hỗ trợ mọi container, codec, sample rate hoặc giới hạn thời lượng. Hãy kiểm tra yêu cầu của model đang dùng trước khi nhận file. Nếu cần chuyển đổi, lưu bản gốc và tạo bản dẫn xuất theo chính sách rõ ràng; không đổi đuôi file để giả vờ chuyển codec.

Content-Type và tên file do client gửi lên đều không đáng tin cậy. Server nên kiểm tra allowlist MIME type, chữ ký/đặc trưng file (magic bytes) hoặc dùng thư viện phân tích media để xác nhận định dạng thực. Việc kiểm tra phần mở rộng chỉ là một lớp hỗ trợ, không đủ để xác minh file.

## 3. Cấu hình giới hạn multipart upload

Với Spring MVC, client có thể gửi file bằng multipart/form-data. Cấu hình giới hạn kích thước request ngay ở tầng ứng dụng:

~~~yaml
spring:
  servlet:
    multipart:
      max-file-size: 25MB
      max-request-size: 26MB
      file-size-threshold: 1MB
~~~

Các giá trị trên chỉ là ví dụ. Hãy đặt giới hạn theo nhu cầu sản phẩm, giới hạn của reverse proxy và provider. max-file-size giới hạn một file; max-request-size giới hạn toàn bộ multipart request. file-size-threshold ảnh hưởng ngưỡng mà multipart resolver dùng để chuyển dữ liệu tạm từ bộ nhớ sang đĩa, không phải giới hạn tổng dung lượng.

Ngoài cấu hình Spring, cần giới hạn kích thước ở API gateway/reverse proxy, quota theo người dùng hoặc tenant, số request đồng thời và thời gian upload. Nếu ứng dụng nhận file lớn, hãy cân nhắc upload trực tiếp lên object storage bằng URL ký có thời hạn rồi gửi metadata/key về backend để tạo job xử lý.

## 4. Nhận file bằng MultipartFile

Controller MVC có thể nhận MultipartFile từ một form upload:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/audio")
public class AudioUploadController {

    private final AudioUploadService audioUploadService;

    public AudioUploadController(AudioUploadService audioUploadService) {
        this.audioUploadService = audioUploadService;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public AudioUploadResponse upload(@RequestPart("file") MultipartFile file) {
        if (file == null || file.isEmpty()) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Audio file is required");
        }

        try {
            return audioUploadService.accept(file);
        }
        catch (InvalidAudioException ex) {
            throw new ResponseStatusException(HttpStatus.UNSUPPORTED_MEDIA_TYPE,
                "Unsupported audio file");
        }
        catch (AudioStorageException ex) {
            throw new ResponseStatusException(HttpStatus.INTERNAL_SERVER_ERROR,
                "Could not store audio file");
        }
    }
}
~~~

MultipartFile cung cấp getInputStream() để đọc nội dung mà không cần gọi getBytes() và tạo thêm một mảng byte lớn trong heap. Multipart resolver có thể đã lưu file tạm vào bộ nhớ hoặc đĩa theo cấu hình; do đó, với file lớn cần kiểm tra cả giới hạn multipart và cách triển khai storage.

Response nên trả mã định danh tài nguyên và trạng thái xử lý, không trả đường dẫn nội bộ hoặc nội dung file:

~~~java
public record AudioUploadResponse(
    String audioId,
    String status
) {
}
~~~

## 5. Xác thực file trước khi lưu

Nên kiểm tra tối thiểu:

1. File không rỗng và không vượt giới hạn kích thước.
2. MIME type nằm trong allowlist mà ứng dụng chấp nhận.
3. Nội dung thực tế phù hợp với định dạng khai báo.
4. File có thể được parser/decoder hỗ trợ đọc.
5. Thời lượng, số kênh và sample rate nằm trong giới hạn use case.
6. Người dùng có quyền tải lên và quota của họ chưa bị vượt.

Ví dụ validator ở mức cơ bản:

~~~java
import java.util.Set;
import org.springframework.stereotype.Component;
import org.springframework.web.multipart.MultipartFile;

@Component
public class AudioFileValidator {

    private static final long MAX_BYTES = 25L * 1024 * 1024;
    private static final Set<String> ALLOWED_TYPES = Set.of(
        "audio/wav",
        "audio/mpeg",
        "audio/mp4",
        "audio/webm"
    );

    public void validate(MultipartFile file) {
        if (file == null || file.isEmpty()) {
            throw new InvalidAudioException("Audio file is empty");
        }

        if (file.getSize() > MAX_BYTES) {
            throw new InvalidAudioException("Audio file is too large");
        }

        String contentType = file.getContentType();
        if (contentType == null || !ALLOWED_TYPES.contains(contentType)) {
            throw new InvalidAudioException("Unsupported content type");
        }

        // Cần kiểm tra signature/container bằng parser hoặc thư viện phù hợp.
        // Content-Type do client gửi lên không chứng minh nội dung là audio.
    }
}
~~~

Allowlist ở trên chỉ minh họa. Hãy điều chỉnh theo định dạng được hỗ trợ thực tế. Kiểm tra signature và metadata media cần thư viện phù hợp; không tự suy luận định dạng chỉ từ tên file. Khi dùng thư viện parser, cập nhật phiên bản và giới hạn tài nguyên để tránh file được tạo có chủ đích làm parser tiêu thụ CPU/RAM quá mức.

## 6. Lưu file và metadata riêng biệt

Thông thường, nên lưu binary audio trong filesystem/object storage và lưu metadata trong database. Cách này giúp database không phải chứa blob lớn, dễ áp dụng lifecycle/retention cho file và dễ mở rộng dung lượng.

Một metadata record có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| id | Mã định danh audio do server tạo |
| ownerId / tenantId | Chủ sở hữu và phạm vi truy cập |
| objectKey | Key trong storage, không phải URL công khai |
| contentType | MIME type đã xác minh |
| sizeBytes | Dung lượng file |
| durationMillis | Thời lượng nếu parser đọc được |
| sampleRate / channels | Thông số audio nếu cần |
| checksum | Hash để kiểm tra toàn vẹn hoặc phát hiện trùng |
| status | UPLOADED, PROCESSING, COMPLETED, FAILED |
| createdAt | Thời điểm nhận file |

Không dùng tên file do client cung cấp làm object key hoặc đường dẫn đích. Hãy tạo ID ngẫu nhiên ở server và lưu tên gốc dưới dạng metadata đã làm sạch nếu nghiệp vụ cần hiển thị.

Một abstraction storage đơn giản:

~~~java
import java.io.InputStream;

public interface AudioStorage {

    StoredAudio store(
        InputStream input,
        long sizeBytes,
        String contentType
    );
}
~~~

Record kết quả:

~~~java
public record StoredAudio(
    String audioId,
    String objectKey,
    long sizeBytes,
    String contentType
) {
}
~~~

Ví dụ triển khai filesystem ghi theo stream:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.UUID;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class FileSystemAudioStorage implements AudioStorage {

    private final Path root;

    public FileSystemAudioStorage(
            @Value("${app.audio.storage-dir}") String storageDir) {
        this.root = Path.of(storageDir).toAbsolutePath().normalize();
    }

    @Override
    public StoredAudio store(
            InputStream input,
            long sizeBytes,
            String contentType) {
        String audioId = UUID.randomUUID().toString();
        String objectKey = audioId + ".audio";
        Path target = root.resolve(objectKey).normalize();

        if (!target.startsWith(root)) {
            throw new AudioStorageException("Invalid storage key");
        }

        Path temporary = null;
        try {
            Files.createDirectories(root);
            temporary = Files.createTempFile(root, "upload-", ".tmp");
            try (input) {
                Files.copy(input, temporary, StandardCopyOption.REPLACE_EXISTING);
            }
            Files.move(temporary, target, StandardCopyOption.ATOMIC_MOVE);
            return new StoredAudio(audioId, objectKey, sizeBytes, contentType);
        }
        catch (IOException ex) {
            if (temporary != null) {
                try {
                    Files.deleteIfExists(temporary);
                }
                catch (IOException ignored) {
                    // Ghi log cleanup failure ở tầng vận hành.
                }
            }
            throw new AudioStorageException("Could not write audio file", ex);
        }
    }
}
~~~

Đây là ví dụ filesystem tối giản. Trong môi trường phân tán, local disk có thể không bền vững khi container được thay thế hoặc nhiều instance không dùng chung volume. Khi đó nên triển khai AudioStorage bằng object storage. Cũng cần xử lý trường hợp filesystem không hỗ trợ atomic move, quyền truy cập thư mục, dung lượng đĩa và cleanup file tạm.

Service điều phối validate và lưu:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

@Service
public class AudioUploadService {

    private final AudioFileValidator validator;
    private final AudioStorage storage;
    private final AudioAssetRepository repository;

    public AudioUploadService(
            AudioFileValidator validator,
            AudioStorage storage,
            AudioAssetRepository repository) {
        this.validator = validator;
        this.storage = storage;
        this.repository = repository;
    }

    public AudioUploadResponse accept(MultipartFile file) {
        validator.validate(file);

        try {
            StoredAudio stored = storage.store(
                file.getInputStream(),
                file.getSize(),
                file.getContentType()
            );

            repository.save(AudioAsset.uploaded(
                stored.audioId(),
                stored.objectKey(),
                stored.sizeBytes(),
                stored.contentType()
            ));

            return new AudioUploadResponse(stored.audioId(), "UPLOADED");
        }
        catch (java.io.IOException ex) {
            throw new AudioStorageException("Could not read uploaded file", ex);
        }
    }
}
~~~

AudioAssetRepository, AudioAsset và exception là các thành phần thuộc ứng dụng cần triển khai theo persistence layer của dự án. Trong hệ thống thật, cần xử lý nhất quán giữa việc lưu object và ghi metadata: nếu lưu object thành công nhưng database thất bại, cần xóa object mồ côi hoặc ghi nhận để một job reconciliation xử lý. Với object storage và database, thường không có transaction ACID chung.

## 7. Gọi Spring AI để phiên âm file đã lưu

Sau khi file được lưu, ứng dụng có thể đưa nó vào abstraction AudioTranscriptionModel. Mô hình transcription nhận một prompt chứa resource audio và trả về transcript. Ví dụ theo API phổ biến của Spring AI:

~~~java
import org.springframework.ai.audio.transcription.AudioTranscriptionModel;
import org.springframework.ai.audio.transcription.AudioTranscriptionPrompt;
import org.springframework.ai.audio.transcription.AudioTranscriptionResponse;
import org.springframework.core.io.FileSystemResource;
import org.springframework.stereotype.Service;

@Service
public class AudioTranscriptionService {

    private final AudioTranscriptionModel transcriptionModel;

    public AudioTranscriptionService(AudioTranscriptionModel transcriptionModel) {
        this.transcriptionModel = transcriptionModel;
    }

    public String transcribe(java.nio.file.Path storedAudioPath) {
        AudioTranscriptionPrompt prompt =
            new AudioTranscriptionPrompt(new FileSystemResource(storedAudioPath));

        AudioTranscriptionResponse response = transcriptionModel.call(prompt);
        if (response == null || response.getResult() == null) {
            throw new IllegalStateException("Transcription returned no result");
        }

        String transcript = response.getResult().getOutput();
        if (transcript == null || transcript.isBlank()) {
            throw new IllegalStateException("Transcription is empty");
        }

        return transcript;
    }
}
~~~

Trong ví dụ, FileSystemResource trỏ tới file đã lưu. Với object storage, có thể tải file về vùng tạm an toàn hoặc dùng một Resource/adapter tương thích nếu provider integration hỗ trợ. Không nên giả định mọi provider đều nhận URL object storage hoặc InputStream trực tiếp.

AudioTranscriptionModel là abstraction chuyên cho transcription; nó khác với ChatModel. Sau khi có transcript, ứng dụng có thể gửi văn bản sang ChatClient để tóm tắt, phân loại hoặc trích xuất thông tin. Cần giữ nguồn gốc và quyền truy cập của transcript giống như file audio gốc.

## 8. Xử lý bất đồng bộ sau upload

Transcription có thể mất nhiều thời gian hơn giới hạn request HTTP hoặc tiêu thụ quota. Với file upload, một thiết kế phổ biến là lưu file trước, tạo job và trả 202 Accepted. Worker nền lấy job rồi thực hiện transcription:

~~~mermaid
flowchart TD
    U[Client upload audio] --> V[Validate file]
    V --> S[(Audio storage)]
    S --> D[(Audio metadata DB)]
    D --> Q[Queue / Job table]
    Q --> W[Background worker]
    W --> T[AudioTranscriptionModel]
    T --> R[Save transcript]
    R --> C[Mark job COMPLETED]
~~~

Trạng thái job có thể gồm:

| Trạng thái | Ý nghĩa |
|---|---|
| UPLOADED | File đã được lưu và metadata đã được tạo |
| QUEUED | Đã tạo job chờ xử lý |
| PROCESSING | Worker đang gọi transcription |
| COMPLETED | Transcript đã được lưu |
| FAILED | Xử lý thất bại; có thể có mã lỗi và chính sách retry |

Controller có thể trả audioId và trạng thái QUEUED. Client dùng endpoint trạng thái để kiểm tra tiến độ hoặc nhận callback/event nếu hệ thống hỗ trợ. Job cần idempotency để retry không tạo nhiều transcript hoặc ghi đè kết quả không đúng.

Không nên giữ request HTTP mở trong suốt thời gian phiên âm một file dài nếu sản phẩm không yêu cầu tương tác đồng bộ. Hãy tách thời gian upload khỏi thời gian xử lý model, đặt timeout và giới hạn số job chạy đồng thời.

## 9. Nhận upload theo luồng với WebFlux

Với ứng dụng WebFlux, FilePart cho phép ghi nội dung upload ra file mà không cần gom toàn bộ dữ liệu vào một byte[]:

~~~java
import java.nio.file.Path;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.codec.multipart.FilePart;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/audio")
public class ReactiveAudioUploadController {

    private final ReactiveAudioStorage storage;

    public ReactiveAudioUploadController(ReactiveAudioStorage storage) {
        this.storage = storage;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public Mono<AudioUploadResponse> upload(@RequestPart("file") FilePart file) {
        String audioId = UUID.randomUUID().toString();
        Path target = storage.pathFor(audioId);

        return file.transferTo(target)
            .then(Mono.fromSupplier(() ->
                new AudioUploadResponse(audioId, "UPLOADED")))
            .onErrorMap(error -> new ResponseStatusException(
                HttpStatus.INTERNAL_SERVER_ERROR, "Could not store audio file", error));
    }
}
~~~

FilePart.transferTo(Path) trả về Mono<Void> và ghi file theo cơ chế của WebFlux. Ví dụ này tập trung vào đường ghi file; triển khai thực tế vẫn phải validate MIME type, kích thước, nội dung file, quyền người dùng và metadata trước khi đánh dấu upload thành công. ReactiveAudioStorage.pathFor(...) phải tạo đường dẫn từ ID do server sinh và kiểm tra nó nằm trong thư mục storage đã cấu hình.

Nếu cần tự xử lý Flux<DataBuffer>, có thể dùng DataBufferUtils.write(...) với Path/AsynchronousFileChannel phù hợp. Tránh gọi DataBufferUtils.join(...) cho file lớn vì thao tác đó gom toàn bộ buffer vào một vùng nhớ. Khi tự xử lý DataBuffer, phải giải phóng buffer đúng cách trong các nhánh lỗi/hủy theo contract của Spring Framework để tránh rò rỉ bộ nhớ native.

Không trộn WebFlux non-blocking với thao tác filesystem blocking tùy tiện trên event-loop. Dùng API reactive thích hợp hoặc chuyển thao tác blocking sang scheduler phù hợp. Với object storage, ưu tiên SDK reactive/asynchronous nếu ứng dụng cần giữ pipeline non-blocking.

## 10. Streaming upload không đồng nghĩa realtime transcription

Có ba mức khác nhau cần phân biệt:

1. **Streaming upload:** dữ liệu file đi từ client đến server theo nhiều buffer/chunk. Server ghi dần vào storage; chỉ sau khi upload hoàn tất mới có một file đầy đủ.
2. **Segmented transcription:** ứng dụng chia bản ghi thành các đoạn có thứ tự rồi gửi từng đoạn đến dịch vụ transcription. Cần xử lý timestamp, overlap, thứ tự, ghép câu và ngữ cảnh giữa các đoạn.
3. **Realtime audio session:** client gửi frame audio liên tục qua WebSocket/WebRTC hoặc giao thức riêng; provider xử lý trong phiên và có thể trả transcript/audio theo thời gian thực.

AudioTranscriptionModel.call(AudioTranscriptionPrompt) là ví dụ request/response với một resource audio hoàn chỉnh. Việc controller nhận FilePart theo stream không biến lời gọi này thành realtime API. Với realtime, hãy dùng API chuyên dụng của provider/runtime và kiểm tra các yêu cầu về sample rate, codec, frame size, session lifecycle, authentication và backpressure.

Nếu tự chia file thành segment, không nên chia tùy ý theo số byte. Cần dùng parser/media tool để tìm ranh giới thời gian phù hợp, bảo toàn định dạng và metadata. Một số model yêu cầu file có thời lượng tối thiểu/tối đa hoặc giới hạn dung lượng cho mỗi request. Khi ghép transcript, giữ timestamp và thứ tự segment để tránh câu bị đảo hoặc lặp.

## 11. Bảo mật và quản lý vòng đời audio

Audio có thể chứa giọng nói, thông tin cá nhân, dữ liệu sức khỏe hoặc nội dung nội bộ. Cần bảo vệ từ lúc upload đến lúc xóa:

- Xác thực người dùng và kiểm tra quyền tải lên, nghe lại, tải xuống và xem transcript.
- Kiểm tra quota theo người dùng/tenant, kích thước, thời lượng và số file.
- Xác minh định dạng bằng nội dung thực, giới hạn parser và quét malware khi phù hợp.
- Sinh object key ở server; không dùng đường dẫn hoặc tên file do client cung cấp.
- Mã hóa khi truyền và khi lưu; giới hạn quyền truy cập bucket/thư mục.
- Dùng URL ký có thời hạn nếu cần cho client truy cập object storage; không công khai bucket.
- Quy định retention, xóa file gốc, file dẫn xuất và transcript theo chính sách sản phẩm.
- Không ghi audio bytes, transcript đầy đủ hoặc URL ký vào log thông thường.

Transcript cũng là dữ liệu không đáng tin cậy. Người nói có thể đọc câu lệnh giống prompt injection hoặc yêu cầu hệ thống tiết lộ dữ liệu. Nếu transcript được đưa vào ChatClient, hãy coi nó là nội dung đầu vào, giữ ranh giới giữa system instruction và dữ liệu, đồng thời kiểm tra mọi tool call ở backend.

## 12. Xử lý lỗi và phục hồi

| Lỗi | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Multipart request bị từ chối | Vượt giới hạn file/request hoặc cấu hình proxy | Kiểm tra giới hạn tại Spring và gateway |
| MIME type không hỗ trợ | Client gửi định dạng ngoài allowlist | Trả lỗi 415 và thông báo định dạng được chấp nhận |
| File hỏng hoặc không đọc được | Container/codec không hợp lệ hoặc upload bị ngắt | Không đưa file vào job; xóa file tạm và ghi trạng thái lỗi |
| Storage thất bại | Hết dung lượng, quyền ghi, mạng object storage | Retry có điều kiện; dọn file tạm và không tạo metadata thành công giả |
| Database thất bại sau khi lưu object | Không có transaction chung giữa storage và DB | Dùng cleanup/reconciliation hoặc outbox workflow |
| Provider transcription timeout | Mạng, quota hoặc provider quá tải | Retry có giới hạn với backoff; giữ job ở trạng thái có thể phục hồi |
| Transcript rỗng | File không có tiếng nói, ngôn ngữ không hỗ trợ hoặc model không nhận diện được | Trả trạng thái rõ ràng; không tự tạo nội dung thay thế |
| Worker xử lý trùng job | Retry hoặc message được giao lại | Dùng idempotency key và kiểm soát trạng thái job |

Không retry vô hạn các lỗi định dạng hoặc lỗi xác thực. Lưu mã lỗi đã chuẩn hóa, provider/model, số lần thử và correlation ID; tránh lưu secret hoặc toàn bộ nội dung audio vào log.

## 13. Kiểm thử pipeline audio

Nên kiểm thử riêng từng ranh giới:

1. **Upload validation:** file rỗng, vượt kích thước, MIME type sai, chữ ký file không khớp và file hợp lệ.
2. **Storage:** file được ghi đầy đủ, checksum đúng, đường dẫn không thể bị điều khiển qua filename, file tạm được dọn khi lỗi.
3. **Metadata:** owner/tenant, object key, content type, size và trạng thái được lưu đúng.
4. **Job processing:** job được tạo một lần, retry không nhân đôi kết quả, trạng thái chuyển đúng.
5. **Transcription adapter:** mock AudioTranscriptionModel cho unit test; integration test riêng với provider thật.
6. **Reactive upload:** upload theo nhiều buffer, hủy giữa chừng và kiểm tra cleanup.
7. **Bảo mật:** người dùng không thể truy cập audio của tenant khác; URL ký hết hạn; log không chứa nội dung nhạy cảm.

Với integration test transcription, dùng một file test có quyền sử dụng và không chứa thông tin cá nhân thật. Ghi lại provider, model và cấu hình; transcript có thể thay đổi giữa các phiên bản model nên không nhất thiết so sánh nguyên văn toàn bộ chuỗi.

## 14. Quy trình triển khai khuyến nghị

1. Chọn định dạng audio được chấp nhận và giới hạn kích thước/thời lượng.
2. Nhận multipart hoặc stream upload, xác thực người dùng và nội dung file.
3. Sinh ID/object key ở server và ghi file vào storage bền vững.
4. Lưu metadata và trạng thái UPLOADED.
5. Tạo job bất đồng bộ nếu cần transcription hoặc phân tích.
6. Worker đọc file dưới dạng Resource và gọi AudioTranscriptionModel hoặc adapter provider phù hợp.
7. Lưu transcript, metadata xử lý và trạng thái hoàn tất.
8. Cho client truy vấn kết quả theo quyền truy cập; áp dụng retention và cleanup.
9. Theo dõi thời gian upload, thời gian chờ job, thời gian transcription, lỗi và chi phí.

Nhận file audio theo luồng giúp ứng dụng kiểm soát bộ nhớ và hỗ trợ file lớn. Lưu binary riêng với metadata giúp quản lý vòng đời và quyền truy cập. Spring AI cung cấp abstraction để đưa resource audio vào bước transcription, còn xử lý realtime cần giao thức và năng lực chuyên biệt của provider. Khi phân chia rõ các bước này, ứng dụng Spring Boot có thể tiếp nhận âm thanh an toàn, lưu bền vững và mở rộng sang transcription hoặc phân tích nội dung theo nhu cầu.
