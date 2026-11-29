# Giới hạn dung lượng, độ trễ và quyền riêng tư của dữ liệu âm thanh

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Ước lượng dung lượng âm thanh từ thời lượng, sample rate, số kênh và bit depth.
- Phân biệt kích thước file nén với kích thước dữ liệu âm thanh sau giải mã.
- Phân tích các thành phần tạo nên độ trễ của quy trình upload, transcription và speech generation.
- Chọn cách xử lý file hoàn chỉnh hoặc chia chunk theo yêu cầu của provider và trải nghiệm người dùng.
- Đặt giới hạn upload, thời lượng, tài nguyên giải mã và concurrency trong ứng dụng Spring Boot.
- Bảo vệ dữ liệu giọng nói bằng consent, kiểm soát truy cập, mã hóa, giới hạn lưu trữ và quản lý log.
- Tích hợp các abstraction âm thanh của Spring AI mà không giả định mọi provider có cùng giới hạn hoặc khả năng streaming.

## Vì sao âm thanh cần được quản lý riêng?

Dữ liệu âm thanh thường lớn hơn văn bản rất nhiều và có thể chứa thông tin cá nhân mà người nói không nhận ra mình đã tiết lộ. Một bản ghi ngắn có thể chứa tên, địa chỉ, thông tin tài khoản, nội dung cuộc gọi hoặc giọng nói có thể nhận diện người nói. Việc tải file, giải mã, gửi đến provider, lưu transcript và tạo lại giọng nói đều tạo ra các điểm cần kiểm soát.

Trong ứng dụng Spring AI, âm thanh có thể đi qua nhiều quy trình:

- **Speech-to-text (transcription):** nhận file hoặc luồng âm thanh và chuyển thành văn bản.
- **Audio understanding:** gửi âm thanh đến model có khả năng xử lý audio để phân tích nội dung.
- **Text-to-speech (speech generation):** chuyển văn bản thành dữ liệu âm thanh.
- **Voice interaction:** kết hợp nhận âm thanh, xử lý hội thoại và phát phản hồi bằng giọng nói.

Mỗi quy trình có đặc tính dung lượng, độ trễ và chính sách dữ liệu khác nhau. Không nên xem âm thanh như một chuỗi byte tùy ý rồi chuyển thẳng đến model mà không kiểm tra nguồn, định dạng, thời lượng và quyền sử dụng.

## Các yếu tố quyết định dung lượng âm thanh

Dung lượng dữ liệu âm thanh phụ thuộc vào cách mã hóa. Với PCM không nén, có thể ước lượng dung lượng thô bằng công thức:

\[
\text{Bytes} = \text{durationSeconds} \times \text{sampleRate} \times \text{channels} \times \frac{\text{bitsPerSample}}{8}
\]

Ví dụ, âm thanh PCM 16-bit, mono, sample rate 16 kHz cần:

\[
16{,}000 \times 1 \times 2 = 32{,}000\text{ bytes/second}
\]

Một phút tương đương khoảng 1,92 MB theo cách tính thập phân, chưa tính header/container. Với PCM 16-bit, stereo, 48 kHz:

\[
48{,}000 \times 2 \times 2 = 192{,}000\text{ bytes/second}
\]

Một phút tương đương khoảng 11,52 MB. Vì vậy, thay đổi sample rate hoặc số kênh có thể làm dung lượng tăng nhanh.

### Các khái niệm cần phân biệt

| Thuộc tính | Ý nghĩa | Tác động |
|---|---|---|
| Duration | Thời lượng bản ghi. | File dài hơn thường cần nhiều byte và thời gian xử lý hơn. |
| Sample rate | Số mẫu mỗi giây, ví dụ 16 kHz hoặc 48 kHz. | Sample rate cao hơn giữ nhiều chi tiết hơn nhưng tăng dữ liệu PCM. |
| Channels | Số kênh, ví dụ mono hoặc stereo. | Stereo thường có lượng mẫu gấp đôi mono cùng cấu hình. |
| Bit depth | Số bit dùng cho mỗi sample, ví dụ 16-bit. | Bit depth cao hơn tăng dung lượng PCM. |
| Codec | Cách nén và biểu diễn âm thanh, ví dụ PCM, FLAC, Opus, AAC hoặc MP3. | Quyết định dung lượng, chất lượng và chi phí giải mã. |
| Container | Định dạng bao quanh dữ liệu và metadata, ví dụ WAV, MP4 hoặc WebM. | Chứa timestamp, track, codec và metadata khác. |

File MP3 hoặc Opus thường nhỏ hơn PCM cùng thời lượng, nhưng không thể suy ra chính xác thời lượng hoặc kích thước PCM chỉ từ dung lượng file nén. Tỷ lệ nén phụ thuộc codec, bitrate, nội dung âm thanh và cấu hình encoder.

### Dung lượng Base64

Nếu dữ liệu nhị phân được chuyển thành Base64, kích thước chuỗi tăng khoảng một phần ba so với byte gốc, chưa tính JSON hoặc envelope của API:

\[
\text{Base64Length} \approx 4 \times \left\lceil\frac{\text{binaryBytes}}{3}\right\rceil
\]

Do đó, gửi audio Base64 trong JSON có thể tạo payload lớn hơn đáng kể so với upload nhị phân dạng multipart hoặc truyền qua một giao thức hỗ trợ binary. Base64 còn tạo thêm bản sao chuỗi trong bộ nhớ nếu ứng dụng giữ cả chuỗi và byte array.

Không nên mặc định rằng provider yêu cầu Base64. Hãy dùng đúng định dạng mà adapter/API công bố, ưu tiên truyền file hoặc resource theo cơ chế được hỗ trợ nếu dữ liệu lớn.

## Giới hạn upload ở Spring Boot

Với endpoint nhận file qua `MultipartFile`, có thể đặt giới hạn ở tầng multipart:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 20MB
      max-request-size: 22MB
```

Các giá trị trên chỉ là ví dụ. Cần chọn theo use case, proxy/gateway, giới hạn provider và ngân sách bộ nhớ. `max-file-size` giới hạn kích thước file multipart; `max-request-size` giới hạn tổng request multipart. Hai thuộc tính này không giới hạn thời lượng âm thanh hoặc kích thước sau giải mã.

Ở controller, có thể kiểm tra kích thước và nội dung trước khi gọi service:

```java
@PostMapping("/transcriptions")
public Mono<TranscriptResponse> transcribe(
    @RequestParam("file") MultipartFile file
) {
    if (file.isEmpty()) {
        throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "File rỗng");
    }

    if (file.getSize() > maxUploadBytes) {
        throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE);
    }

    return audioService.transcribe(file);
}
```

Đây là skeleton minh họa; `maxUploadBytes` cần được inject từ cấu hình và `audioService` phải có chính sách xử lý blocking phù hợp. Không nên gọi `file.getBytes()` với file lớn nếu chưa kiểm soát bộ nhớ, vì toàn bộ file có thể được nạp vào heap. Với file lớn, nên ghi vào vùng tạm hoặc object storage có giới hạn rồi truyền một `Resource` phù hợp cho adapter.

## Kiểm tra định dạng và thời lượng

Không tin hoàn toàn `Content-Type`, tên file hoặc phần mở rộng do client gửi. Client có thể khai báo `audio/wav` nhưng nội dung thực tế là một định dạng khác. Cần xác minh:

- Chữ ký/container và codec có nằm trong danh sách hỗ trợ hay không.
- File có giải mã được hay không.
- Duration thực tế có nằm trong giới hạn nghiệp vụ hay không.
- Sample rate và số kênh có phù hợp với pipeline hay không.
- Dữ liệu có bị hỏng, cắt cụt hoặc chứa track không mong muốn hay không.
- File sau giải mã có vượt giới hạn thời lượng, số sample hoặc bộ nhớ hay không.

Một file nén nhỏ vẫn có thể giải mã thành âm thanh rất dài. Vì vậy, chỉ giới hạn số byte upload là chưa đủ. Cần đọc metadata bằng thư viện media phù hợp hoặc một công cụ probe chạy trong môi trường được cô lập. Nếu phải gọi tiến trình ngoài, hãy dùng executable cố định, không ghép tên file hoặc tham số từ người dùng thành shell command.

Ví dụ, ứng dụng có thể định nghĩa một abstraction kiểm tra media:

```java
public record AudioMetadata(
    Duration duration,
    int sampleRate,
    int channels,
    String codec,
    String container
) {}

public interface AudioInspector {
    AudioMetadata inspect(Path audioFile);
}
```

Sau khi probe:

```java
AudioMetadata metadata = audioInspector.inspect(tempFile);

if (metadata.duration().compareTo(maxDuration) > 0) {
    throw new AudioValidationException("Thời lượng âm thanh vượt giới hạn");
}

if (!allowedCodecs.contains(metadata.codec())) {
    throw new AudioValidationException("Codec không được hỗ trợ");
}
```

`AudioInspector` là abstraction do ứng dụng định nghĩa. Việc probe cần có timeout, giới hạn CPU/bộ nhớ và quyền filesystem tối thiểu. Không giải mã file không tin cậy trong tiến trình có quyền truy cập rộng.

## Chuẩn hóa âm thanh trước khi gửi provider

Provider có thể chỉ hỗ trợ một tập codec, sample rate, channel count hoặc thời lượng nhất định. Ứng dụng có thể cần chuyển đổi audio về định dạng phù hợp trước khi gọi Spring AI.

Ví dụ pipeline chuẩn hóa:

1. Nhận file và kiểm tra kích thước upload.
2. Probe container, codec, duration, sample rate và channels.
3. Từ chối file không hợp lệ hoặc vượt giới hạn.
4. Nếu được phép, chuyển đổi sang codec/sample rate mà provider hỗ trợ.
5. Kiểm tra lại file sau chuyển đổi.
6. Gửi resource đến audio model.
7. Xóa file tạm sau khi hoàn tất hoặc thất bại.

Không nên giảm sample rate hoặc bitrate một cách máy móc. Chuyển đổi quá mạnh có thể làm giảm độ rõ của giọng nói, đặc biệt với nhiều người nói, giọng vùng miền hoặc môi trường nhiều nhiễu. Chọn cấu hình theo chất lượng nhận dạng cần thiết và đo bằng dữ liệu đại diện.

## Gọi transcription bằng Spring AI

Spring AI cung cấp abstraction cho các tác vụ âm thanh, trong đó có API transcription ở những provider hỗ trợ. Tên abstraction thường gặp là `AudioTranscriptionModel`, `AudioTranscriptionPrompt`, `AudioTranscriptionResponse` và `TranscriptionOptions`.

Luồng sử dụng khái quát:

```java
AudioTranscriptionPrompt prompt = new AudioTranscriptionPrompt(
    audioResource,
    transcriptionOptions
);

AudioTranscriptionResponse response = transcriptionModel.call(prompt);
String transcript = response.getResult().getOutput();
```

`audioResource` cần là resource mà adapter hỗ trợ, ví dụ file tạm hoặc resource từ storage. `transcriptionOptions` chứa các tùy chọn được provider hỗ trợ như model, language, prompt hint hoặc response format. Constructor, package, kiểu output và các option cụ thể thay đổi theo phiên bản Spring AI và adapter; hãy kiểm tra API của release đang dùng.

Không phải mọi provider đều hỗ trợ cùng codec, giới hạn thời lượng, ngôn ngữ, diarization hoặc streaming transcription. Trước khi thiết kế endpoint, hãy xác minh khả năng của model thực tế.

## Gọi speech generation và quản lý audio output

Với text-to-speech, Spring AI có abstraction `SpeechModel`, `SpeechPrompt`, `SpeechResponse` và `SpeechOptions` trong các phiên bản/provider hỗ trợ. Kết quả có thể chứa byte audio và metadata định dạng.

Luồng khái quát:

```java
SpeechResponse response = speechModel.call(
    new SpeechPrompt(text, speechOptions)
);

byte[] audioBytes = response.getResult().getOutput();
```

Kiểu dữ liệu output và cách truy cập có thể khác theo release và adapter. Sau khi nhận audio, ứng dụng vẫn phải kiểm tra MIME type, kích thước, codec, thời lượng ước lượng và giới hạn lưu trữ trước khi trả hoặc lưu file.

Không trả dữ liệu audio lớn dưới dạng Base64 trong JSON nếu có thể dùng response nhị phân hoặc URL tải có kiểm soát. Khi cần streaming speech output, xác minh provider và adapter có API streaming tương ứng; không suy ra rằng `SpeechModel.call()` tự phát audio theo chunk.

## Các thành phần tạo nên độ trễ

Thời gian người dùng cảm nhận không chỉ là thời gian model xử lý. Một quy trình audio thường có các giai đoạn:

\[
T_{total}=T_{upload}+T_{preprocess}+T_{queue}+T_{provider}+T_{postprocess}+T_{delivery}
\]

| Giai đoạn | Công việc | Yếu tố ảnh hưởng |
|---|---|---|
| Upload | Truyền file từ thiết bị đến server. | Kích thước, băng thông, mạng di động, proxy. |
| Preprocess | Probe, giải mã, resample, chuyển codec hoặc tách kênh. | CPU, thời lượng, codec, kích thước. |
| Queue | Chờ slot hoặc quota của provider. | Concurrency, rate limit, tải hệ thống. |
| Provider | Transcription, audio understanding hoặc speech generation. | Model, thời lượng, ngôn ngữ, chất lượng âm thanh, khu vực. |
| Postprocess | Làm sạch transcript, kiểm tra, ghép chunk hoặc mã hóa lại. | Quy tắc nghiệp vụ và khối lượng dữ liệu. |
| Delivery | Trả text/audio cho client hoặc lưu trữ. | Kích thước output, băng thông và cách truyền. |

Đo riêng từng giai đoạn giúp xác định bottleneck. Nếu upload chiếm phần lớn thời gian, đổi model có thể không cải thiện trải nghiệm. Nếu provider queue lâu, cần quản lý concurrency và quota. Nếu decode tốn CPU, tối ưu preprocessing có thể hiệu quả hơn.

## Độ trễ đầu tiên và tổng thời gian

Với trải nghiệm tương tác, nên theo dõi ít nhất:

- **Upload completion time:** thời điểm server nhận đủ file.
- **Time to first result:** thời gian từ lúc bắt đầu request đến khi có transcript/audio chunk đầu tiên nếu API hỗ trợ streaming.
- **Provider processing time:** thời gian gọi model hoặc chờ provider.
- **Total duration:** thời gian đến khi kết quả hoàn tất và có thể sử dụng.

Một transcription batch có thể không phát kết quả cho đến khi provider xử lý xong toàn bộ file. Khi đó, không có “first chunk” ở tầng ứng dụng dù provider nội bộ có thể xử lý theo từng đoạn. Không báo cáo TTFT nếu API không phát kết quả tăng dần.

Với realtime audio, streaming có thể giảm thời gian người dùng chờ phản hồi đầu tiên. Tuy nhiên, streaming tăng độ phức tạp về buffer, đồng bộ timestamp, partial transcript, cancellation và lỗi giữa luồng. Đánh giá cả latency và chất lượng cuối, không tối ưu thời gian chunk đầu bằng cách làm transcript thiếu chính xác.

## Chia audio thành chunk

Với file dài hoặc API có giới hạn duration/size, ứng dụng có thể chia audio thành các chunk. Chunking có thể giảm kích thước mỗi request và cho phép xử lý từng phần, nhưng cần xử lý các vấn đề:

- Chia giữa từ hoặc câu làm mất ngữ cảnh.
- Chunk quá ngắn làm tăng số request và overhead.
- Chunk quá dài có thể vượt giới hạn provider hoặc tăng latency.
- Các chunk có thể hoàn tất không đúng thứ tự nếu xử lý song song.
- Timestamp transcript cần được cộng offset theo vị trí chunk trong file gốc.
- Một đoạn overlap nhỏ có thể giúp giữ từ ở ranh giới nhưng có thể tạo nội dung trùng lặp.

Một cấu trúc kết quả có thể giữ thông tin nguồn:

```java
public record TranscriptSegment(
    int sequence,
    Duration start,
    Duration end,
    String text
) {}
```

Khi ghép transcript, sắp xếp theo `sequence` hoặc timestamp, áp dụng quy tắc xử lý overlap và giữ liên kết đến chunk gốc. Không chỉ nối chuỗi theo thứ tự request hoàn tất nếu các request được chạy song song.

Chunking không phải giải pháp tự động cho mọi file. Nếu provider hỗ trợ file lớn trực tiếp, một request duy nhất có thể giữ ngữ cảnh tốt hơn và giảm overhead. Hãy so sánh chất lượng, chi phí và thời gian trên dữ liệu thực tế.

## Streaming audio và backpressure

Không phải API audio nào cũng hỗ trợ streaming. Một số API transcription nhận file hoàn chỉnh và trả một response; một số API realtime có thể nhận audio frame và phát transcript hoặc audio response theo thời gian. Khả năng phụ thuộc provider, model, adapter và transport.

Nếu dùng reactive stream, giới hạn:

- Kích thước mỗi audio frame/chunk.
- Số frame hoặc byte được buffer.
- Số phiên realtime đồng thời.
- Thời gian im lặng hoặc thời gian không nhận frame.
- Tổng thời lượng phiên và output tối đa.
- Queue khi downstream xử lý chậm.

Không gom toàn bộ audio vào một `List<byte[]>` hoặc `ByteArrayOutputStream` không giới hạn khi mục tiêu là xử lý realtime. Backpressure của Reactor không bảo đảm thiết bị ghi âm, provider và mọi transport đều điều tiết theo cùng một cơ chế; cần kiểm tra behavior của adapter.

Nếu API không hỗ trợ streaming, không nên giả lập streaming bằng cách chia file thành nhiều request rất nhỏ mà không có lý do. Cách đó có thể tăng chi phí, giảm chất lượng nhận dạng và tạo nhiều điểm lỗi.

## Quản lý timeout, concurrency và quota

Audio request có thể kéo dài hơn request text do upload, preprocessing và thời lượng file. Hãy đặt các giới hạn riêng:

- Upload timeout và giới hạn tốc độ nhận dữ liệu.
- Preprocessing timeout, CPU quota và memory limit.
- Provider timeout phù hợp với duration tối đa.
- Giới hạn số request đang xử lý và số realtime session.
- Rate limit theo user/tenant và quota theo provider.
- Giới hạn retry với backoff cho lỗi tạm thời.
- Giới hạn tổng byte lưu trữ tạm và thời gian dọn file.

Không chạy giải mã media hoặc gọi thư viện blocking nặng trên WebFlux event-loop. Nếu thư viện chỉ có API blocking, cô lập trên scheduler phù hợp như `boundedElastic`, hoặc dùng worker/service xử lý media riêng. Giới hạn số tác vụ song song để tránh CPU và bộ nhớ bị sử dụng quá mức.

## Quyền riêng tư của bản ghi âm và transcript

Âm thanh có thể chứa dữ liệu nhận diện cá nhân, nội dung riêng tư và thông tin của người thứ ba. Transcript cũng có thể giữ lại nhiều dữ kiện nhạy cảm dù file âm thanh đã bị xóa.

Trước khi thu thập hoặc gửi âm thanh đến provider, ứng dụng cần xác định:

- Mục đích cụ thể của việc ghi âm và xử lý.
- Cơ sở cho phép thu thập/xử lý và cách thông báo cho người nói.
- Có cần sự đồng ý hoặc thông báo rõ ràng trước khi ghi âm hay không.
- Loại dữ liệu nào thực sự cần giữ: audio gốc, transcript, timestamp, speaker label hay chỉ kết quả tổng hợp.
- Ai có thể nghe, tải, xem transcript hoặc yêu cầu xóa.
- Provider xử lý dữ liệu ở khu vực nào, lưu trong bao lâu và có dùng dữ liệu cho mục đích khác hay không.
- Quy trình xử lý yêu cầu truy cập, chỉnh sửa hoặc xóa dữ liệu theo chính sách áp dụng.

Không mặc định rằng xóa file audio là đã xóa toàn bộ dữ liệu. Transcript, bản sao tạm, log, cache, backup và dữ liệu gửi cho provider đều có vòng đời riêng.

## Giảm thiểu và bảo vệ dữ liệu

Các biện pháp nên áp dụng:

1. **Data minimization:** chỉ ghi âm và gửi phần cần thiết cho mục tiêu đã thông báo.
2. **Consent/notice:** thông báo rõ khi ghi âm hoặc chuyển âm thanh cho dịch vụ bên ngoài; ghi nhận lựa chọn của người dùng khi cần.
3. **Encryption in transit:** dùng TLS cho upload, API provider và truy cập storage.
4. **Encryption at rest:** mã hóa file tạm, object storage, database và backup theo chính sách.
5. **Access control:** phân quyền theo user/tenant cho cả file gốc và transcript.
6. **Retention:** đặt thời hạn xóa riêng cho audio, transcript và metadata.
7. **Secret management:** giữ API key trong secret manager hoặc biến môi trường, không đưa vào prompt/log.
8. **Audit:** ghi nhận ai truy cập, tải, chia sẻ hoặc xóa dữ liệu mà không log nội dung âm thanh.
9. **Provider review:** đánh giá điều khoản xử lý, vùng dữ liệu, retention và cấu hình không dùng dữ liệu cho mục đích ngoài yêu cầu nếu provider cung cấp.

Nếu cần che dữ liệu cá nhân trong transcript, hãy thực hiện bằng pipeline có kiểm tra và lưu bản gốc theo chính sách riêng. Redaction bằng model có thể bỏ sót; không dùng nó làm cơ chế duy nhất để bảo vệ dữ liệu.

## Giọng nói và dữ liệu sinh trắc học

Đặc điểm giọng nói có thể giúp nhận diện một người hoặc được dùng để tạo/so khớp voiceprint. Cần phân biệt nội dung lời nói với dữ liệu đặc trưng giọng nói. Một bản ghi âm không chỉ là văn bản có thể chuyển thành transcript; nó còn có thể chứa thông tin về người nói, môi trường, cảm xúc biểu đạt và người thứ ba.

Không tạo voiceprint, xác minh danh tính bằng giọng nói hoặc clone giọng nói chỉ vì ứng dụng có file audio. Những mục đích này cần mục đích rõ ràng, cơ chế kiểm soát và đánh giá quyền riêng tư riêng. Nếu use case chỉ cần transcript, không cần trích xuất hoặc lưu đặc trưng nhận diện giọng nói.

## Bảo mật file audio đầu vào

File audio là dữ liệu không đáng tin cậy. Ngoài kiểm tra MIME type và chữ ký file, cần:

- Giới hạn số file, tổng kích thước và duration.
- Đặt tên file nội bộ ngẫu nhiên; không dùng trực tiếp tên file do client cung cấp làm đường dẫn.
- Lưu file tạm ngoài web root và đặt quyền filesystem tối thiểu.
- Dùng thư viện decode/encode được cập nhật; cô lập tiến trình chuyển đổi media.
- Đặt timeout và giới hạn CPU/memory cho probe và transcoding.
- Không thực thi metadata hoặc script nhúng trong container như lệnh.
- Xóa file tạm trong `finally` hoặc cơ chế cleanup có bảo đảm khi request kết thúc.
- Kiểm tra quyền truy cập trước khi đọc lại file từ storage.

Nếu dùng hàng đợi xử lý nền, message chỉ nên chứa ID tham chiếu và metadata tối thiểu; worker lấy file qua storage có kiểm soát. Không đẩy byte audio lớn vào queue nếu không cần thiết.

## Quan sát độ trễ, dung lượng và quyền riêng tư

Nên theo dõi metric theo từng giai đoạn:

| Metric | Mục đích |
|---|---|
| Upload bytes và duration | Phát hiện file quá lớn hoặc thời lượng bất thường. |
| Codec, sample rate, channels | Theo dõi phân bố định dạng và nhu cầu transcoding. |
| Preprocess duration | Xác định chi phí probe, decode và resample. |
| Provider latency và queue time | Phân biệt chậm do ứng dụng hay nhà cung cấp. |
| First-result latency | Đánh giá trải nghiệm realtime khi API có streaming. |
| Total processing time | Đánh giá thời gian hoàn thành nghiệp vụ. |
| Error, timeout và retry rate | Phát hiện provider hoặc pipeline không ổn định. |
| Active sessions và buffered bytes | Theo dõi tải, bộ nhớ và nguy cơ nghẽn. |
| Storage age và deletion result | Kiểm tra chính sách retention và cleanup. |

Log nên ưu tiên request ID, user/tenant ID đã giả danh hóa, model/provider, duration, size, trạng thái và mã lỗi. Tránh ghi raw audio, transcript đầy đủ, API key hoặc URL ký số vào log mặc định. Nếu cần lưu nội dung để điều tra, phải có mục đích, quyền truy cập, thời hạn và audit rõ ràng.

## Ví dụ thiết kế endpoint transcription an toàn

Một luồng xử lý ở mức service có thể được tổ chức như sau:

```java
public Mono<TranscriptResponse> transcribe(UploadedAudio upload) {
    return Mono.usingWhen(
        Mono.fromCallable(() -> validateAndStoreTemporarily(upload))
            .subscribeOn(Schedulers.boundedElastic()),
        tempAudio -> inspectAndCheckLimits(tempAudio)
            .flatMap(metadata -> callTranscriptionProvider(tempAudio, metadata))
            .map(this::validateTranscript)
            .map(this::toResponse),
        this::cleanupTemporaryAudio,
        (tempAudio, error) -> cleanupTemporaryAudio(tempAudio),
        this::cleanupTemporaryAudio
    );
}

private Mono<Void> cleanupTemporaryAudio(Path tempAudio) {
    return Mono.fromRunnable(() -> Files.deleteIfExists(tempAudio))
        .subscribeOn(Schedulers.boundedElastic())
        .then();
}
```

`UploadedAudio`, `inspectAndCheckLimits`, `callTranscriptionProvider`, `validateTranscript` và `validateAndStoreTemporarily` là abstraction minh họa do ứng dụng định nghĩa. `Mono.usingWhen(...)` quản lý cleanup khi luồng hoàn tất, lỗi hoặc bị hủy; ví dụ đưa thao tác xóa file đồng bộ sang `boundedElastic`. Điểm quan trọng là file được lưu/kiểm tra trong vùng tạm có kiểm soát, thao tác filesystem hoặc decoder blocking được cô lập, provider chỉ nhận file sau khi vượt giới hạn, transcript được kiểm tra và file tạm được dọn theo lifecycle.

Trong production, cleanup cần chịu được cả lỗi trước/sau khi subscription bắt đầu và shutdown đột ngột. Có thể bổ sung job dọn file cũ để xử lý trường hợp tiến trình dừng trước khi chạy cleanup. Không giữ transaction database mở trong lúc upload hoặc chờ provider.

## Kiểm thử

Các trường hợp nên kiểm tra:

1. File rỗng, file vượt max bytes hoặc request multipart vượt giới hạn.
2. File khai báo MIME type đúng nhưng nội dung không khớp.
3. File hợp lệ nhưng duration vượt giới hạn sau khi probe.
4. Codec hoặc sample rate không được hỗ trợ.
5. File nén nhỏ nhưng duration giải mã rất dài.
6. Probe/transcoding timeout hoặc vượt giới hạn tài nguyên.
7. Provider timeout, rate limit, lỗi xác thực hoặc response rỗng.
8. Nhiều request đồng thời vượt giới hạn concurrency.
9. File tạm được xóa khi thành công, lỗi hoặc cancel.
10. User/tenant khác không thể truy cập audio hoặc transcript.
11. Retention job xóa đúng dữ liệu đến hạn nhưng giữ dữ liệu còn hiệu lực.
12. Log không chứa raw audio, transcript nhạy cảm hoặc secret.

Integration test với provider thật nên dùng audio tổng hợp hoặc dữ liệu đã được phép sử dụng, giới hạn quota và thời gian lưu. Đánh giá chất lượng transcription trên nhiều accent, môi trường nhiễu và sample rate khác nhau. Không chỉ đo latency; cần kiểm tra tỷ lệ lỗi nhận dạng và độ đầy đủ của nội dung.

## Ghi nhớ

- Dung lượng PCM phụ thuộc duration, sample rate, channels và bit depth; file nén có kích thước khác với dữ liệu sau giải mã.
- Base64 làm payload lớn thêm khoảng một phần ba và có thể tạo bản sao dữ liệu trong bộ nhớ.
- Giới hạn cả upload bytes lẫn duration, codec, sample rate và tài nguyên sau giải mã.
- Tổng độ trễ gồm upload, preprocessing, queue, provider, postprocessing và delivery.
- Chunking có thể giảm kích thước request nhưng ảnh hưởng ngữ cảnh, timestamp, thứ tự và chi phí.
- Spring AI cung cấp abstraction transcription và speech generation; khả năng streaming/codec/options phụ thuộc provider và phiên bản adapter.
- Audio và transcript đều có thể chứa dữ liệu nhạy cảm; cần notice/consent phù hợp, data minimization, mã hóa, phân quyền, retention và audit.
- Không chạy decode/transcoding blocking trên event-loop; cô lập tác vụ và giới hạn concurrency, timeout, bộ nhớ.
- Kiểm thử file giả mạo, duration bất thường, lỗi provider, cleanup, quyền truy cập và việc xóa dữ liệu.
