# Chuẩn bị Resource âm thanh và kiểm tra định dạng đầu vào

Trong module **SPRING_AI_CORE**, ứng dụng Spring Boot có thể dùng Spring AI để tích hợp các mô hình hội thoại và những năng lực AI liên quan. Với tác vụ âm thanh như chuyển giọng nói thành văn bản, dữ liệu đầu vào thường được biểu diễn dưới dạng `Resource` để tầng tích hợp có thể đọc nội dung file. `Resource` giúp tách cách lưu trữ file khỏi cách gọi model, nhưng bản thân nó không xác minh file có phải âm thanh hợp lệ, codec có được hỗ trợ hay thời lượng có nằm trong giới hạn hay không.

Trước khi gửi audio đến provider, ứng dụng cần kiểm tra file, xác định container/codec thực tế, đo thời lượng và các thông số kỹ thuật, rồi tạo một `Resource` có vòng đời phù hợp với thao tác đọc. Việc kiểm tra này tránh gửi nhầm định dạng, giảm lỗi provider, kiểm soát chi phí và bảo vệ hệ thống trước file tải lên không đáng tin cậy.

Sau bài học, người học có thể:

- Giải thích vai trò của Spring `Resource` khi truyền dữ liệu âm thanh.
- Chọn `FileSystemResource`, `ByteArrayResource`, `ClassPathResource` hoặc `InputStreamResource` theo vòng đời dữ liệu.
- Phân biệt phần mở rộng, MIME type, container và codec âm thanh.
- Kiểm tra kích thước, chữ ký file, thời lượng, sample rate, số kênh và codec.
- Chuẩn hóa hoặc chuyển mã audio khi provider yêu cầu định dạng khác.
- Quản lý file tạm, stream, quyền truy cập và dữ liệu nhạy cảm trước khi gọi provider.

## 1. Vì sao phải chuẩn bị audio trước khi gọi model?

Một file có tên `meeting.mp3` chưa chắc là MP3 hợp lệ. Phần mở rộng có thể bị đổi, MIME type do trình duyệt gửi có thể không chính xác, file có thể bị cắt cụt hoặc chứa codec mà endpoint không hỗ trợ. Nếu ứng dụng chỉ tạo `Resource` rồi gửi thẳng đến provider, lỗi có thể xuất hiện muộn trong quá trình gọi API, gây khó chẩn đoán và lãng phí thời gian hoặc chi phí.

Quy trình chuẩn bị nên có các bước:

1. Xác thực người dùng và quyền tải lên/xử lý file.
2. Kiểm tra file rỗng, kích thước và giới hạn upload.
3. Nhận diện định dạng thực tế bằng nội dung file, không chỉ dựa vào tên hoặc header do client gửi.
4. Phân tích container, codec, thời lượng, sample rate và số kênh.
5. Đối chiếu với khả năng của model, provider API và Spring AI integration đang dùng.
6. Chuyển mã hoặc chuẩn hóa nếu cần, sau đó tạo `Resource` phù hợp.
7. Gửi đến provider trong thời gian file còn tồn tại và giải phóng tài nguyên sau khi hoàn tất.

```mermaid
flowchart TD
    A[Audio upload] --> B[Authenticate and authorize]
    B --> C[Check size and empty file]
    C --> D[Stage file safely]
    D --> E[Detect format and inspect metadata]
    E --> F{Supported by target API?}
    F -->|Yes| H[Create Resource]
    F -->|No, convertible| G[Transcode to accepted format]
    F -->|No| X[Reject with safe error]
    G --> H
    H --> I[Call audio provider]
    I --> J[Validate result]
    J --> K[Delete temporary files]
```

## 2. Resource trong Spring biểu diễn dữ liệu âm thanh như thế nào?

`org.springframework.core.io.Resource` là abstraction của Spring để truy cập nội dung từ nhiều nguồn. Một API nhận `Resource` có thể đọc file mà không cần biết dữ liệu đến từ upload, classpath hay hệ thống tệp. Các implementation thường gặp:

| Resource | Nguồn dữ liệu | Khi phù hợp | Lưu ý |
|---|---|---|---|
| `FileSystemResource` | File trên hệ thống tệp. | File upload đã được staging hoặc file lớn cần đọc theo stream. | Có thể mở lại stream; file phải còn tồn tại trong suốt quá trình gọi. |
| `ByteArrayResource` | Mảng byte trong bộ nhớ. | Audio nhỏ, giới hạn kích thước rõ ràng hoặc test. | Giữ toàn bộ file trong heap; không dùng tùy tiện cho file lớn. |
| `InputStreamResource` | Một `InputStream` có sẵn. | Luồng dữ liệu chỉ đọc một lần trong một pipeline được kiểm soát. | Thường là one-shot; có thể không mở lại được và khó xác định content length. |
| `ClassPathResource` | Tài nguyên đóng gói trong classpath/JAR. | Audio mẫu cho demo hoặc kiểm thử. | Không giả định resource nằm dưới dạng file vật lý; dùng `getInputStream()`. |

`Resource` chỉ mô tả cách truy cập dữ liệu. Việc `resource.exists()` hoặc mở được `getInputStream()` không chứng minh nội dung là audio hợp lệ. Ứng dụng vẫn cần bước nhận diện và phân tích định dạng riêng.

### 2.1. Tạo Resource từ MultipartFile

Trong Spring MVC, file tải lên thường được nhận dưới dạng `MultipartFile`. Với file nhỏ và request được xử lý ngay, có thể lấy resource tương ứng:

```java
import org.springframework.core.io.Resource;
import org.springframework.web.multipart.MultipartFile;

Resource audioResource = multipartFile.getResource();
```

`MultipartFile.getResource()` cung cấp một `Resource` đại diện cho nội dung upload. Cách này tiện khi tầng xử lý tiêu thụ dữ liệu ngay trong vòng đời request. Nếu tác vụ chạy nền, cần retry, cần mở file nhiều lần hoặc file lớn, nên staging dữ liệu vào một file tạm có kiểm soát rồi dùng `FileSystemResource`.

Không giữ `MultipartFile` hoặc resource phụ thuộc vào request để xử lý bất đồng bộ sau khi request đã kết thúc, trừ khi ứng dụng đã sao chép dữ liệu sang vùng lưu trữ có vòng đời độc lập.

### 2.2. ByteArrayResource cho dữ liệu nhỏ

```java
import org.springframework.core.io.ByteArrayResource;
import org.springframework.core.io.Resource;

byte[] audioBytes = obtainSmallAudioBytes();
Resource audioResource = new ByteArrayResource(audioBytes) {
    @Override
    public String getFilename() {
        return "sample.wav";
    }
};
```

`ByteArrayResource` hữu ích khi dữ liệu đã nằm trong bộ nhớ và kích thước được giới hạn trước. Việc override `getFilename()` có thể cần thiết nếu adapter/provider sử dụng tên file khi tạo multipart request. Tên file chỉ là metadata gợi ý, không thay thế kiểm tra định dạng thực tế.

Tránh dùng `multipartFile.getBytes()` cho file lớn vì thao tác này nạp toàn bộ nội dung vào heap. Khi nhiều request tải file đồng thời, việc nhân bản audio vào bộ nhớ có thể gây áp lực GC hoặc `OutOfMemoryError`.

### 2.3. InputStreamResource và vấn đề đọc một lần

`InputStreamResource` phù hợp khi pipeline chắc chắn chỉ tiêu thụ stream một lần. Tuy nhiên, nhiều SDK hoặc HTTP client có thể cần biết kích thước, đọc lại nội dung khi retry hoặc mở stream trong một giai đoạn khác. Một resource one-shot có thể đã bị tiêu thụ trước khi request thực sự được gửi.

Với upload cần retry, tính toán hash, probe metadata và sau đó gửi provider, nên dùng file staging có thể mở lại. Nếu vẫn dùng `InputStreamResource`, cần xác định rõ ai sở hữu stream, ai đóng stream và có thể đọc bao nhiêu lần.

## 3. Phân biệt phần mở rộng, MIME type, container và codec

Các khái niệm này liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Phần mở rộng | Hậu tố tên file do người tạo đặt. | `.wav`, `.mp3`, `.m4a`. |
| MIME type | Nhãn loại nội dung được truyền qua HTTP hoặc metadata. | `audio/wav`, `audio/mpeg`, `audio/mp4`. |
| Container | Cấu trúc đóng gói audio stream và có thể chứa metadata/nhiều track. | WAV, MP4/M4A, Ogg, WebM. |
| Codec | Cách mã hóa/giải mã dữ liệu âm thanh bên trong container. | PCM, MP3, AAC, Opus, FLAC. |

Ví dụ, `.m4a` thường là file trong container MPEG-4 với audio codec như AAC hoặc ALAC. Hai file cùng MIME type `audio/mp4` có thể dùng codec khác nhau. Provider có thể chấp nhận container nhưng chỉ hỗ trợ một tập codec nhất định.

Không dùng một trong ba thông tin phần mở rộng, MIME type hoặc codec để suy ra chắc chắn hai thông tin còn lại. Hãy kết hợp kiểm tra header file và công cụ phân tích media để xác định cấu trúc thực tế.

## 4. Các định dạng âm thanh thường gặp

Bảng sau là tham khảo về container/codec phổ biến. Khả năng nhận file phải được đối chiếu với endpoint và model cụ thể; không có một danh sách định dạng chung cho mọi provider.

| Định dạng thường gặp | Container/codec thường thấy | MIME type thường gặp | Lưu ý |
|---|---|---|---|
| WAV | Container RIFF/WAVE; thường chứa PCM hoặc codec khác. | `audio/wav`, đôi khi `audio/x-wav`. | Dễ xử lý nhưng file PCM không nén có thể rất lớn. |
| MP3 | MPEG audio layer III. | `audio/mpeg`. | Phổ biến; metadata ID3 có thể có hoặc không. |
| M4A | Container MPEG-4; thường AAC hoặc ALAC. | `audio/mp4`. | Cần kiểm tra codec thực tế và giới hạn API. |
| OGG | Container Ogg; có thể chứa Vorbis hoặc Opus. | `audio/ogg`. | Tên container không xác định codec duy nhất. |
| WebM | Container WebM; thường dùng Opus hoặc Vorbis cho audio. | `audio/webm`. | Có thể xuất hiện trong bản ghi trình duyệt. |
| FLAC | Audio lossless trong định dạng FLAC. | `audio/flac`. | Chất lượng cao nhưng không phải API nào cũng nhận. |
| AAC | Luồng AAC hoặc nằm trong container khác. | `audio/aac`. | Cần xác định payload là elementary stream hay được đóng gói. |

Một số API transcription nhận một tập file mở rộng giới hạn, chẳng hạn WAV, MP3, M4A, WebM hoặc FLAC; giới hạn chính xác thay đổi theo provider, model và endpoint. Hãy kiểm tra tài liệu của endpoint đang gọi thay vì dựa vào bảng tham khảo này.

## 5. Kiểm tra upload trước khi tạo Resource

Trước hết, xác thực những điều kiện có thể kiểm tra ngay từ request:

- File không `null` và không rỗng.
- Kích thước không vượt giới hạn của ứng dụng.
- Người dùng có quyền gửi file cho chức năng đang gọi.
- Số file và tổng dung lượng của một request nằm trong quota.
- Tên file được chuẩn hóa và không được dùng trực tiếp làm đường dẫn.

Ví dụ kiểm tra cơ bản:

```java
import org.springframework.web.multipart.MultipartFile;

public void validateUploadEnvelope(MultipartFile file) {
    if (file == null || file.isEmpty()) {
        throw new InvalidAudioException("File âm thanh đang rỗng");
    }

    long maxBytes = 25L * 1024 * 1024;
    if (file.getSize() > maxBytes) {
        throw new InvalidAudioException("File vượt giới hạn dung lượng");
    }
}
```

`25 MiB` chỉ là giới hạn minh họa do ứng dụng chọn. Cần đặt giới hạn đồng bộ ở reverse proxy, servlet container, multipart configuration và service. Kiểm tra `getSize()` chưa đủ: khi copy dữ liệu sang staging, vẫn nên đếm byte thực tế để phòng trường hợp metadata không khớp hoặc cấu hình upload bị sai.

Không trả lại tên đường dẫn nội bộ hoặc stack trace cho client. API nên trả mã lỗi và thông báo an toàn, ví dụ `AUDIO_FILE_TOO_LARGE`, `UNSUPPORTED_AUDIO_FORMAT` hoặc `AUDIO_DURATION_EXCEEDED`.

## 6. Nhận diện định dạng thực tế

### 6.1. Không tin MIME type do client gửi

`MultipartFile.getContentType()` thường phản ánh header do client khai báo. Nó có thể là `null`, `application/octet-stream` hoặc bị giả mạo. Có thể dùng thư viện nhận diện nội dung như Apache Tika để phát hiện loại file dựa trên byte đầu vào, nhưng kết quả MIME vẫn chỉ là bước đầu.

```java
import java.io.IOException;
import java.io.InputStream;

import org.apache.tika.Tika;
import org.springframework.web.multipart.MultipartFile;

public String detectMimeType(MultipartFile file) throws IOException {
    Tika tika = new Tika();
    try (InputStream input = file.getInputStream()) {
        return tika.detect(input, file.getOriginalFilename());
    }
}
```

Đoạn mã minh họa cách dùng Tika để nhận diện nội dung. Nếu đọc stream trực tiếp từ upload, cần bảo đảm thao tác tiếp theo có thể mở lại stream hoặc staging file trước khi phân tích. Không chỉ so sánh MIME do Tika trả về rồi kết luận codec và thời lượng đã hợp lệ.

### 6.2. Kiểm tra chữ ký file

Một số container có magic bytes nhận diện được, ví dụ:

| Định dạng | Chữ ký thường gặp |
|---|---|
| WAV | `RIFF` ở đầu file và `WAVE` tại vị trí định danh định dạng. |
| FLAC | `fLaC`. |
| Ogg | `OggS`. |
| MP4/M4A | Có cấu trúc box, thường thấy `ftyp` ở vùng đầu file. |
| WebM/Matroska | EBML header, thường bắt đầu bằng `1A 45 DF A3`. |
| MP3 | Có thể có `ID3` hoặc frame sync MPEG; không phải mọi file đều có ID3. |

Chữ ký chỉ giúp nhận diện container sơ bộ. File có thể có header hợp lệ nhưng payload bị hỏng, không chứa audio stream hoặc dùng codec không được hỗ trợ. Không viết một bộ kiểm tra magic bytes đơn giản rồi xem đó là parser hoàn chỉnh.

## 7. Probe codec, thời lượng và thông số audio

Sau khi nhận diện loại file, cần đọc metadata media:

- **Container/format:** WAV, MP4, Ogg, WebM hoặc định dạng tương ứng.
- **Codec:** PCM, MP3, AAC, Opus, FLAC...
- **Duration:** thời lượng audio thực tế.
- **Sample rate:** số mẫu mỗi giây, ví dụ 16 kHz, 44.1 kHz hoặc 48 kHz.
- **Channels:** mono, stereo hoặc nhiều kênh.
- **Bit depth:** độ sâu mẫu với audio PCM.
- **Bitrate:** tốc độ dữ liệu, đặc biệt hữu ích với audio nén.
- **Stream count:** số audio stream và có track video hay không.

Có thể dùng `ffprobe` (thuộc FFmpeg) hoặc thư viện media phù hợp để đọc metadata. Nên bọc công cụ này sau một interface do ứng dụng định nghĩa:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.time.Duration;

public interface AudioProbe {
    AudioMetadata inspect(Path audioFile) throws IOException;
}

public record AudioMetadata(
    String container,
    String codec,
    Duration duration,
    int sampleRate,
    int channels,
    Integer bitDepth,
    Long bitRate
) {}
```

`AudioProbe` và `AudioMetadata` là kiểu do ứng dụng định nghĩa. Implementation có thể chạy `ffprobe` trong tiến trình riêng hoặc dùng thư viện media. Nếu gọi executable ngoài, hãy dùng đường dẫn executable được cấu hình, truyền từng đối số riêng qua `ProcessBuilder`, không ghép tên file vào chuỗi lệnh shell. Đặt timeout cho tiến trình, giới hạn output, kiểm tra exit code và kết thúc process khi quá hạn.

Không dựa vào `javax.sound.sampled.AudioSystem` như một bộ giải mã phổ quát: hỗ trợ codec phụ thuộc provider/implementation Java và thường không bao phủ đầy đủ MP3, AAC hoặc Opus. Chọn probe/decoder có hỗ trợ đúng định dạng cần xử lý.

### 7.1. Xác thực metadata theo chính sách

Sau khi probe, so sánh metadata với giới hạn của ứng dụng và provider đích:

```java
import java.time.Duration;
import java.util.Locale;
import java.util.Set;

public void validateAudioMetadata(AudioMetadata metadata) {
    if (metadata == null) {
        throw new InvalidAudioException("Không đọc được metadata âm thanh");
    }

    Set<String> allowedCodecs = Set.of("pcm_s16le", "mp3", "aac", "opus");

    if (metadata.duration() == null
            || metadata.duration().isZero()
            || metadata.duration().isNegative()) {
        throw new InvalidAudioException("Không xác định được thời lượng audio hợp lệ");
    }

    if (metadata.duration().compareTo(Duration.ofMinutes(20)) > 0) {
        throw new InvalidAudioException("Audio vượt giới hạn thời lượng");
    }

    if (metadata.codec() == null
            || !allowedCodecs.contains(metadata.codec().toLowerCase(Locale.ROOT))) {
        throw new InvalidAudioException("Codec âm thanh chưa được hỗ trợ");
    }

    if (metadata.sampleRate() < 8_000 || metadata.sampleRate() > 48_000) {
        throw new InvalidAudioException("Sample rate nằm ngoài giới hạn");
    }

    if (metadata.channels() < 1 || metadata.channels() > 2) {
        throw new InvalidAudioException("Số kênh âm thanh không được hỗ trợ");
    }
}
```

Các giới hạn 20 phút, codec và sample rate trong ví dụ chỉ minh họa chính sách của một ứng dụng. Phải thay bằng giới hạn thực tế của model/provider và yêu cầu sản phẩm. Ví dụ đã kiểm tra trường hợp `metadata` không tồn tại trước khi đọc các thuộc tính.

Một file có thời lượng hợp lệ vẫn có thể chỉ chứa im lặng, tiếng ồn hoặc dữ liệu không giải mã được. Nếu tác vụ yêu cầu lời nói, có thể bổ sung bước phát hiện audio rỗng/im lặng và kiểm tra chất lượng tín hiệu. Không tự động từ chối mọi đoạn im lặng vì một số tác vụ như phân tích tiếng động có thể cần chúng.

## 8. Staging file an toàn và tạo FileSystemResource

Với file upload cần probe và gửi provider, staging vào thư mục tạm do ứng dụng kiểm soát giúp mở lại dữ liệu nhiều lần. Không dùng `getOriginalFilename()` làm tên file trên đĩa; hãy sinh tên ngẫu nhiên và giữ phần mở rộng nội bộ theo định dạng đã xác định nếu cần.

Ví dụ copy theo stream và kiểm tra lại giới hạn byte:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

import org.springframework.web.multipart.MultipartFile;

public Path stageUpload(MultipartFile upload, Path stagingDirectory)
        throws IOException {

    Files.createDirectories(stagingDirectory);
    Path staged = Files.createTempFile(stagingDirectory, "audio-", ".upload");
    long maxBytes = 25L * 1024 * 1024;
    long copied = 0;

    try (InputStream input = upload.getInputStream();
         OutputStream output = Files.newOutputStream(
             staged, StandardOpenOption.WRITE, StandardOpenOption.TRUNCATE_EXISTING)) {

        byte[] buffer = new byte[8192];
        int count;
        while ((count = input.read(buffer)) != -1) {
            copied += count;
            if (copied > maxBytes) {
                throw new InvalidAudioException("File vượt giới hạn dung lượng");
            }
            output.write(buffer, 0, count);
        }

        if (copied == 0) {
            throw new InvalidAudioException("File âm thanh đang rỗng");
        }

        return staged;
    }
    catch (IOException | RuntimeException exception) {
        Files.deleteIfExists(staged);
        throw exception;
    }
}
```

`InvalidAudioException` trong ví dụ là exception do ứng dụng định nghĩa và nên kế thừa `RuntimeException`; chữ ký hàm có thể bổ sung exception cụ thể theo quy ước của dự án. Trong production, thư mục staging cần quyền truy cập hạn chế, dung lượng quota, chính sách dọn file mồ côi và thời hạn lưu trữ ngắn. Có thể đặt thư mục trên volume riêng với giới hạn dung lượng.

Sau khi staging và kiểm tra, tạo resource:

```java
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;

Resource audioResource = new FileSystemResource(stagedPath);
```

`FileSystemResource` có thể mở stream nhiều lần khi file vẫn còn tồn tại. Chỉ xóa file sau khi provider đã đọc xong và mọi thao tác cần thiết đã hoàn tất.

## 9. Quản lý vòng đời file tạm

Không nên trả một `Resource` trỏ đến file tạm rồi quên ai chịu trách nhiệm xóa file. Có thể gói resource cùng đường dẫn vào một đối tượng `AutoCloseable`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;

public final class StagedAudio implements AutoCloseable {

    private final Path path;

    public StagedAudio(Path path) {
        this.path = path;
    }

    public Resource resource() {
        return new FileSystemResource(path);
    }

    @Override
    public void close() throws IOException {
        Files.deleteIfExists(path);
    }
}
```

Service sử dụng `try-with-resources` để bảo đảm xóa file khi kết thúc:

```java
try (StagedAudio audio = new StagedAudio(stagedPath)) {
    Resource resource = audio.resource();
    // Gọi adapter/provider transcription trong khi file còn tồn tại.
    return transcriptionAdapter.transcribe(resource);
}
```

`transcriptionAdapter` là abstraction do ứng dụng định nghĩa hoặc adapter Spring AI/provider cụ thể. Nếu thao tác gọi là bất đồng bộ, không đóng `StagedAudio` ngay sau khi tạo `Mono`/`Flux`; phải giữ file đến khi publisher hoàn tất, lỗi hoặc bị hủy. Với tác vụ nền, quyền sở hữu file cần được chuyển rõ ràng sang worker và có cơ chế dọn dẹp khi worker thất bại.

## 10. Chuyển mã và chuẩn hóa audio

Nếu định dạng đầu vào không được provider hỗ trợ, ứng dụng có thể chuyển mã sang một định dạng đã được endpoint chấp nhận. Trước khi chuyển mã, cần xác định lý do và chỉ thay đổi những gì cần thiết:

- Đổi container hoặc codec sang định dạng được hỗ trợ.
- Resample sang sample rate phù hợp nếu provider yêu cầu.
- Downmix stereo sang mono khi tác vụ và endpoint yêu cầu.
- Chuẩn hóa encoding/bit depth để giảm lỗi giải mã.
- Chia file dài thành các đoạn nếu giới hạn thời lượng hoặc payload yêu cầu.

Chuyển mã có thể làm mất thông tin hoặc giảm chất lượng. Không giảm sample rate hoặc bitrate tùy tiện; chọn cấu hình phù hợp với tác vụ nhận dạng lời nói và ngôn ngữ. Với tác vụ phân tích âm thanh môi trường, downmix hoặc resample không phù hợp có thể làm mất tín hiệu quan trọng.

Khi chia audio thành đoạn, cần giữ timestamp gốc và có thể thêm khoảng chồng lấn nhỏ để tránh cắt mất từ ở ranh giới. Khi ghép transcript, tránh lặp hoặc bỏ sót từ do vùng overlap. Tên file và metadata của bản chuyển mã phải phản ánh đúng định dạng mới.

Giữ bản gốc bất biến nếu cần đối chiếu hoặc xử lý lại. Bản chuyển mã nên được tạo thành file tạm riêng và xóa theo cùng chính sách vòng đời. Không ghi đè file gốc của người dùng.

## 11. Đối chiếu định dạng với provider và Spring AI

Danh sách định dạng chấp nhận phải được cấu hình theo đúng model/API. Một provider có thể hỗ trợ MP3 ở endpoint transcription nhưng endpoint chat thông thường chỉ nhận text và image. Một Spring AI starter có thể cung cấp abstraction transcription nhưng không expose mọi tùy chọn riêng của API gốc.

Nên mô hình hóa yêu cầu định dạng thành cấu hình do ứng dụng quản lý:

```java
import java.time.Duration;
import java.util.Set;

public record AudioInputPolicy(
    Set<String> acceptedContainers,
    Set<String> acceptedCodecs,
    Set<String> acceptedMimeTypes,
    long maxBytes,
    Duration maxDuration,
    int minSampleRate,
    int maxSampleRate,
    int maxChannels
) {}
```

`AudioInputPolicy` không phải cấu hình chuẩn của Spring AI; đây là kiểu của ứng dụng để mô tả hợp đồng đầu vào của adapter. Mỗi provider/model có thể dùng policy khác nhau. Nếu thay model, deployment hoặc API version, hãy cập nhật policy cùng bộ kiểm thử tương ứng.

Không giả định `AudioInputPolicy` chỉ cần dựa trên tên provider. Hãy cấu hình theo model và endpoint thực tế. Nếu API hỗ trợ file nhưng Spring AI adapter chưa có đường truyền tương ứng, dùng SDK/API chuyên biệt có kiểm soát hoặc bổ sung adapter; không cố ép audio thành `Media` ảnh trong `UserMessage`.

## 12. Bảo mật và quyền riêng tư của audio upload

Âm thanh có thể chứa lời nói, tên riêng, thông tin liên hệ, thông tin nội bộ hoặc nội dung cuộc họp. Trước khi gửi file ra provider, cần:

- Xác thực quyền của người tải lên và quyền xử lý nội dung.
- Thông báo/áp dụng chính sách lưu trữ và xử lý dữ liệu phù hợp với sản phẩm.
- Giới hạn định dạng, kích thước, thời lượng và số file.
- Kiểm tra file hỏng, payload bất thường và giới hạn tài nguyên decoder.
- Dùng thư mục staging không thể truy cập công khai và tên file ngẫu nhiên.
- Không ghi audio bytes, transcript đầy đủ, URL có token hoặc thông tin nhạy cảm vào log.
- Dùng credential server-side; không gửi API key provider về browser/mobile.
- Xóa file tạm sau khi xử lý và dọn file còn sót sau sự cố/restart.
- Kiểm tra chính sách lưu giữ và vùng xử lý của provider trước khi gửi dữ liệu.

Không tin đường dẫn file hoặc URL do người dùng nhập. Nếu ứng dụng hỗ trợ tải audio từ URL, cần allowlist host/protocol, chặn địa chỉ IP nội bộ và giới hạn redirect để tránh SSRF. Nếu dùng file reference do provider cấp, cần bảo vệ quyền truy cập và thời hạn tồn tại của reference.

## 13. Xử lý lỗi đầu vào và phản hồi API

Nên phân loại lỗi để người dùng biết cách khắc phục và hệ thống có thể thống kê:

| Mã lỗi gợi ý | Điều kiện | Hành động phù hợp |
|---|---|---|
| `AUDIO_EMPTY` | File rỗng hoặc không có audio stream. | Yêu cầu tải file khác. |
| `AUDIO_FILE_TOO_LARGE` | Vượt giới hạn byte. | Yêu cầu file nhỏ hơn hoặc dùng luồng upload được hỗ trợ. |
| `AUDIO_FORMAT_UNSUPPORTED` | Container/MIME type không được policy chấp nhận. | Trả danh sách định dạng được hỗ trợ theo endpoint. |
| `AUDIO_CODEC_UNSUPPORTED` | Container hợp lệ nhưng codec không tương thích. | Chuyển mã hoặc yêu cầu file khác. |
| `AUDIO_DURATION_EXCEEDED` | Thời lượng vượt giới hạn. | Cắt/chia đoạn theo hướng dẫn hoặc dùng quy trình xử lý dài. |
| `AUDIO_CORRUPTED` | Probe/decoder không đọc được file. | Yêu cầu tải lại hoặc xuất lại file. |
| `AUDIO_METADATA_INVALID` | Không xác định được thời lượng, sample rate hoặc số kênh cần thiết. | Từ chối an toàn và ghi nhận lỗi probe. |

Không trả stack trace hoặc lệnh FFmpeg đầy đủ cho người dùng. Log nội bộ có thể giữ loại lỗi, request ID, kích thước và metadata kỹ thuật cần thiết, nhưng không cần ghi nội dung âm thanh.

## 14. Kiểm thử Resource và audio validation

Nên kiểm thử riêng các phần sau:

| Nhóm kiểm thử | Trường hợp |
|---|---|
| Resource lifecycle | Resource mở được, mở lại được khi cần, file tồn tại trong lúc provider đọc và được xóa sau xử lý. |
| Upload envelope | File rỗng, null, vượt kích thước, nhiều file và tên file bất thường. |
| Nhận diện | MIME khai báo sai, phần mở rộng sai, magic bytes không khớp và file không phải audio. |
| Metadata | Codec không hỗ trợ, duration bằng 0, duration quá dài, sample rate hoặc channels ngoài policy. |
| Chuyển mã | Đầu ra có đúng codec/container, thời lượng hợp lý và timestamp không bị sai lệch đáng kể. |
| Failure handling | Probe timeout, decoder crash, hết dung lượng staging, provider từ chối định dạng. |
| Security | File lớn bất thường, file lỗi, URL nội bộ, quyền truy cập sai và cleanup sau cancel. |

Unit test có thể dùng file audio ngắn, không chứa dữ liệu cá nhân và metadata probe giả lập. Integration test nên có một số file mẫu cho từng codec/container được hỗ trợ. Không gọi provider thật trong mọi unit test; chỉ chạy test provider với credential riêng và giới hạn chi phí.

Đối với staging, kiểm tra cả trường hợp exception giữa lúc copy để chắc chắn file tạm được xóa. Với tác vụ reactive/asynchronous, kiểm tra cleanup khi complete, error và cancel, không chỉ khi thành công.

## 15. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Provider báo unsupported media type | MIME type hoặc container không nằm trong danh sách hỗ trợ. | Probe file thực tế và đối chiếu policy của endpoint. |
| File `.mp3` nhưng decode thất bại | Phần mở rộng không phản ánh nội dung hoặc file bị hỏng. | Nhận diện bằng byte và probe codec. |
| Upload hoạt động nhưng tác vụ nền không đọc được | Resource phụ thuộc request hoặc InputStream đã bị tiêu thụ. | Stage thành file độc lập và dùng `FileSystemResource`. |
| File lớn gây tăng heap | Dùng `getBytes()`/`ByteArrayResource` không giới hạn. | Copy theo stream vào staging có giới hạn byte. |
| Thời lượng không xác định | File hỏng, container không được probe hỗ trợ hoặc không có audio stream. | Dùng probe phù hợp và từ chối khi metadata bắt buộc không xác định. |
| Provider nhận file nhưng transcript lỗi | Codec/sample rate/kênh không tương thích hoặc audio quá dài. | Kiểm tra metadata, chuyển mã và chia đoạn nếu cần. |
| File tạm tồn tại lâu dài | Không quản lý cleanup khi lỗi, cancel hoặc restart. | Dùng `AutoCloseable`, job dọn file mồ côi và quota staging. |
| Chi phí tăng bất ngờ | Gửi file quá dài hoặc retry nhiều lần. | Giới hạn duration, chia đoạn có kiểm soát và ghi nhận usage. |

## 16. Checklist trước khi gửi audio Resource đến provider

- [ ] Người dùng có quyền tải lên và xử lý file.
- [ ] File không rỗng và kích thước được giới hạn ở cả upload lẫn lúc copy.
- [ ] Phần mở rộng và MIME type không được xem là bằng chứng duy nhất.
- [ ] Container và codec thực tế đã được nhận diện.
- [ ] Duration, sample rate, channels và các thông số cần thiết đã được kiểm tra.
- [ ] Định dạng được endpoint/model đích hỗ trợ.
- [ ] Resource có thể được đọc trong suốt vòng đời gọi provider.
- [ ] File lớn không bị nạp toàn bộ vào heap.
- [ ] Chuyển mã chỉ thực hiện khi cần và bản gốc được giữ nguyên nếu cần đối chiếu.
- [ ] File tạm được xóa khi complete, error hoặc cancel.
- [ ] Log không chứa audio bytes, transcript nhạy cảm hoặc credential.
- [ ] Có test cho file lỗi, codec không hỗ trợ, timeout probe và cleanup.

Chuẩn bị `Resource` âm thanh đúng cách giúp ứng dụng Spring Boot tách việc lưu trữ file khỏi việc gọi mô hình. Kết hợp kiểm tra container, codec, MIME type, thời lượng và thông số tín hiệu với staging an toàn, ứng dụng có thể phát hiện sớm đầu vào không hợp lệ, đáp ứng giới hạn provider và quản lý vòng đời dữ liệu âm thanh có kiểm soát.
