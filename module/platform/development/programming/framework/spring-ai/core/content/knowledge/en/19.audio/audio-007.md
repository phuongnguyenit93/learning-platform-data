# Receiving and Storing Audio Data or Processing via Streams

A Spring Boot application can receive audio from a browser or device, store the file for later processing, or pass the data through a streaming pipeline. With Spring AI, stored audio can serve as input to a speech-to-text model through abstractions such as **AudioTranscriptionModel**. However, you must distinguish **streaming upload data** from **streaming audio inference**: receiving a file in parts, saving it completely, and only then calling the model is still request/response file processing; real-time audio processing requires streaming or realtime APIs supported by the provider/runtime.

This lesson walks through the data path from HTTP upload to storage, metadata, asynchronous processing, and transcription integration. Examples focus on complete audio files and receiving large streams without loading the entire content into memory. Concrete Spring AI and provider APIs must be verified against the dependency version in use.

## 1. Choosing the Right Processing Flow

Before implementing, determine the feature's requirements:

| Need | Approach | Characteristics |
|---|---|---|
| User submits a voice recording | Multipart upload followed by saving the file | Easy to integrate with forms and REST APIs |
| Large file, do not hold all bytes in heap | Stream upload directly to a file or object storage | Reduces memory pressure; still requires size limits |
| Transcription needed after upload | Store file, create job, call `AudioTranscriptionModel` | Fits background processing and controlled retries |
| Show partial transcripts as audio is received | Process by segments/chunks if supported by the provider | Requires preserving ordering, state, and chunk boundaries |
| Real-time bidirectional voice conversation | WebSocket/WebRTC or provider realtime API | Requires dedicated session, frame, latency, and protocol management |

A complete uploaded file does not automatically become a real-time recognition stream. Request/response transcription APIs typically take a `Resource` representing an existing file. If you want to send continuous audio frames and receive transcripts while the user is speaking, verify the provider's specific realtime/streaming capabilities; never assume every `AudioTranscriptionModel` accepts `Flux<DataBuffer>`.

## 2. Understanding Audio Formats and Metadata

Audio is usually transmitted as a container file such as WAV, MP3, M4A, or WebM. A container can hold different codecs and audio parameters. Key properties to track include:

- **MIME type:** content type declared over HTTP, e.g., `audio/wav`, `audio/mpeg`, `audio/mp4`, or `audio/webm`.
- **Codec:** how audio data is encoded, e.g., PCM, AAC, MP3, or Opus.
- **Sample rate:** samples per second, e.g., 16 kHz or 48 kHz.
- **Channels:** channel count, e.g., mono or stereo.
- **Bit depth/bitrate:** resolution or bit rate depending on format.
- **Duration:** file duration.
- **File size:** uploaded data size.

Not every transcription provider supports every container, codec, sample rate, or duration limit. Check the requirements of the model in use before accepting files. If conversion is required, keep the original and generate a derivative according to a clear policy; never rename a file extension to fake codec conversion.

Client-sent `Content-Type` and filenames are untrustworthy. The server should enforce a MIME-type allowlist, check file signatures (magic bytes), or use a media inspection library to confirm the actual format. Extension checks are only a supporting layer and are insufficient to verify a file.

## 3. Configuring Multipart Upload Limits

With Spring MVC, clients can submit files via `multipart/form-data`. Configure request size limits right at the application layer:

~~~yaml
spring:
  servlet:
    multipart:
      max-file-size: 25MB
      max-request-size: 26MB
      file-size-threshold: 1MB
~~~

These values are examples only. Set limits based on product requirements, reverse proxy limits, and provider constraints. `max-file-size` limits a single file; `max-request-size` limits the entire multipart request. `file-size-threshold` controls the threshold at which the multipart resolver spills temporary data from memory to disk, not the total size limit.

Beyond Spring configuration, enforce size limits at the API gateway/reverse proxy, quotas per user or tenant, concurrent request limits, and upload timeouts. If the application accepts large files, consider direct uploads to object storage using time-limited signed URLs and sending metadata/keys to the backend to create processing jobs.

## 4. Receiving Files with `MultipartFile`

An MVC controller can receive `MultipartFile` from a form upload:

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

`MultipartFile` provides `getInputStream()` to read content without calling `getBytes()` and allocating another large byte array on the heap. The multipart resolver may already buffer temporary files in memory or on disk depending on configuration; therefore, for large files, check both multipart limits and the storage implementation.

Responses should return a resource identifier and processing status, never internal paths or file contents:

~~~java
public record AudioUploadResponse(
    String audioId,
    String status
) {
}
~~~

## 5. Validating Files Before Saving

At minimum, validate:

1. The file is non-empty and does not exceed size limits.
2. The MIME type is in the application's accepted allowlist.
3. Actual content matches the declared format.
4. The file can be read by a supported parser/decoder.
5. Duration, channel count, and sample rate are within use-case limits.
6. The user is authorized to upload and has not exceeded quota.

Example basic validator:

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

        // Must validate signature/container using a parser or suitable library.
        // Client-sent Content-Type does not prove the content is audio.
    }
}
~~~

The allowlist above is illustrative. Adjust it to your actually supported formats. Checking signatures and media metadata requires an appropriate library; never infer format solely from the filename. When using parser libraries, keep versions updated and cap resource usage to prevent crafted files from exhausting CPU/RAM.

## 6. Storing Files and Metadata Separately

Typically, store binary audio in a filesystem/object storage and store metadata in a database. This keeps large blobs out of the database, makes file lifecycle/retention policies easier to apply, and scales storage independently.

A metadata record may include:

| Field | Meaning |
|---|---|
| `id` | Server-generated audio identifier |
| `ownerId` / `tenantId` | Owner and access scope |
| `objectKey` | Key inside storage, not a public URL |
| `contentType` | Verified MIME type |
| `sizeBytes` | File size |
| `durationMillis` | Duration if readable by parser |
| `sampleRate` / `channels` | Audio parameters if needed |
| `checksum` | Hash for integrity verification or deduplication |
| `status` | `UPLOADED`, `PROCESSING`, `COMPLETED`, `FAILED` |
| `createdAt` | Timestamp when file was received |

Never use the client-supplied filename as an object key or target path. Generate a random ID on the server and store the sanitized original name as display metadata if needed by the UI.

A simple storage abstraction:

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

Result record:

~~~java
public record StoredAudio(
    String audioId,
    String objectKey,
    long sizeBytes,
    String contentType
) {
}
~~~

Example streaming filesystem implementation:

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
                    // Log cleanup failure at the operations layer.
                }
            }
            throw new AudioStorageException("Could not write audio file", ex);
        }
    }
}
~~~

This is a minimal filesystem example. In distributed environments, local disk may not be durable across container replacements or when multiple instances do not share a volume. In those cases, implement `AudioStorage` backed by object storage. Also handle filesystems that do not support atomic moves, directory permissions, disk capacity, and temporary file cleanup.

Service orchestrating validation and storage:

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

`AudioAssetRepository`, `AudioAsset`, and exceptions are application components to implement according to your project's persistence layer. In production systems, maintain consistency between object writes and metadata writes: if saving the object succeeds but the database write fails, delete the orphaned object or record it for a reconciliation job. Object storage and databases usually do not share an ACID transaction.

## 7. Calling Spring AI to Transcribe Stored Files

Once the file is stored, the application can pass it to the `AudioTranscriptionModel` abstraction. The transcription model accepts a prompt containing the audio resource and returns a transcript. Example using the standard Spring AI API:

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

In this example, `FileSystemResource` points to the stored file. For object storage, download the file to a secure temporary staging area or use a compatible `Resource`/adapter if supported by the provider integration. Never assume every provider accepts an object-storage URL or raw `InputStream` directly.

`AudioTranscriptionModel` is a dedicated abstraction for transcription; it differs from `ChatModel`. After obtaining the transcript, the application can send the text to `ChatClient` for summarization, classification, or extraction. Preserve provenance and access permissions for the transcript just like the original audio file.

## 8. Asynchronous Processing After Upload

Transcription can take longer than HTTP request timeouts or consume quota. For uploaded files, a common design is to store the file first, create a job, and return `202 Accepted`. A background worker picks up the job and runs transcription:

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

Job states can include:

| State | Meaning |
|---|---|
| `UPLOADED` | File has been stored and metadata created |
| `QUEUED` | Job created and awaiting processing |
| `PROCESSING` | Worker is invoking transcription |
| `COMPLETED` | Transcript has been saved |
| `FAILED` | Processing failed; may include error code and retry policy |

The controller can return `audioId` and status `QUEUED`. Clients poll a status endpoint or receive callbacks/events if supported by the system. Jobs must be idempotent so retries do not create duplicate transcripts or overwrite valid results.

Do not hold an HTTP request open for the entire duration of transcribing a long file unless the product strictly requires synchronous interaction. Decouple upload time from model processing time, set timeouts, and cap concurrent jobs.

## 9. Receiving Streaming Uploads with WebFlux

In WebFlux applications, `FilePart` lets you write upload content to a file without collecting all data into a `byte[]`:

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

`FilePart.transferTo(Path)` returns a `Mono<Void>` and writes the file using WebFlux's mechanism. This example focuses on the file-writing path; real implementations must still validate MIME type, size, file contents, user permissions, and metadata before marking the upload successful. `ReactiveAudioStorage.pathFor(...)` must build paths from server-generated IDs and verify they remain inside the configured storage directory.

If you need to process `Flux<DataBuffer>` directly, use `DataBufferUtils.write(...)` with a suitable `Path`/`AsynchronousFileChannel`. Avoid calling `DataBufferUtils.join(...)` for large files since it buffers everything into a single memory region. When handling `DataBuffer` manually, release buffers properly on error/cancel paths per Spring Framework's contract to prevent native memory leaks.

Never mix non-blocking WebFlux event loops with arbitrary blocking filesystem calls. Use reactive APIs or offload blocking operations to an appropriate scheduler. For object storage, prefer reactive/asynchronous SDKs when keeping the pipeline non-blocking.

## 10. Streaming Upload Does Not Mean Realtime Transcription

Distinguish three levels:

1. **Streaming upload:** file data travels from client to server across multiple buffers/chunks. The server writes progressively to storage; only after upload completes does a full file exist.
2. **Segmented transcription:** the application splits a recording into ordered segments and sends each segment to the transcription service. You must manage timestamps, overlaps, ordering, sentence stitching, and cross-segment context.
3. **Realtime audio session:** the client streams continuous audio frames over WebSocket/WebRTC or a dedicated protocol; the provider processes them within the session and can return transcripts/audio in real time.

`AudioTranscriptionModel.call(AudioTranscriptionPrompt)` is a request/response interaction on a complete audio resource. Receiving a `FilePart` stream in a controller does not turn that call into a realtime API. For realtime, use the provider/runtime's dedicated API and check requirements for sample rate, codec, frame size, session lifecycle, authentication, and backpressure.

If splitting files into segments yourself, never split blindly by byte offsets. Use a parser/media tool to find clean time boundaries while preserving format and metadata. Some models enforce minimum/maximum durations or per-request payload limits. When merging transcripts, preserve timestamps and segment order to prevent out-of-order or duplicated sentences.

## 11. Security and Audio Lifecycle Management

Audio may contain voices, personal details, health data, or internal content. Protect it from upload through deletion:

- Authenticate users and enforce permissions for uploading, listening, downloading, and viewing transcripts.
- Enforce quotas per user/tenant for size, duration, and file count.
- Verify format via actual content, bound parsers, and scan for malware where appropriate.
- Generate object keys on the server; never use client-supplied paths or filenames.
- Encrypt in transit and at rest; restrict bucket/directory permissions.
- Use time-limited signed URLs if clients must access object storage; never make buckets public.
- Define retention policies and delete original files, derivatives, and transcripts per product policy.
- Never write audio bytes, full transcripts, or signed URLs to regular logs.

Transcripts are also untrusted input. A speaker might utter prompt-injection phrases or ask the system to leak data. If a transcript is fed to `ChatClient`, treat it as untrusted user data, preserve the boundary between system instructions and data, and enforce authorization on every backend tool call.

## 12. Error Handling and Recovery

| Error | Possible Cause | Resolution |
|---|---|---|
| Multipart request rejected | File/request size limit exceeded or proxy configuration | Check limits in both Spring and the gateway |
| Unsupported MIME type | Client sent a format outside the allowlist | Return HTTP 415 and state accepted formats |
| Corrupted or unreadable file | Invalid container/codec or interrupted upload | Do not enqueue a job; delete temp file and record error state |
| Storage failure | Out of disk space, write permissions, or object storage network issue | Retry conditionally; clean up temp files and never record false success metadata |
| Database failure after saving object | No shared transaction between storage and DB | Use cleanup/reconciliation or an outbox workflow |
| Provider transcription timeout | Network, quota, or provider overload | Retry with bounded backoff; keep job in a recoverable state |
| Empty transcript | Audio has no speech, unsupported language, or model failed to recognize | Return clear status; never fabricate placeholder content |
| Worker processes duplicate job | Retries or message redelivery | Use idempotency keys and enforce job state transitions |

Do not retry format or authentication errors indefinitely. Record standardized error codes, provider/model, attempt count, and correlation ID; avoid logging secrets or full audio contents.

## 13. Testing the Audio Pipeline

Test each boundary independently:

1. **Upload validation:** empty file, oversized file, invalid MIME type, mismatched file signature, and valid file.
2. **Storage:** file written completely, checksum verified, path cannot be manipulated via filename, temporary files cleaned up on error.
3. **Metadata:** owner/tenant, object key, content type, size, and status persisted accurately.
4. **Job processing:** job created once, retries do not duplicate results, state transitions work properly.
5. **Transcription adapter:** mock `AudioTranscriptionModel` for unit tests; run separate integration tests with a live provider.
6. **Reactive upload:** multi-buffer upload, mid-upload cancellation, and cleanup verification.
7. **Security:** users cannot access another tenant's audio; signed URLs expire; logs contain no sensitive data.

For transcription integration tests, use an authorized test file containing no real personal data. Record provider, model, and configuration; transcripts may vary across model versions, so avoid brittle exact string matching across the entire output.

## 14. Recommended Implementation Workflow

1. Choose accepted audio formats and size/duration limits.
2. Receive multipart or streaming uploads, authenticating the user and validating file contents.
3. Generate server-side IDs/object keys and write the file to durable storage.
4. Persist metadata and `UPLOADED` status.
5. Create an asynchronous job if transcription or analysis is required.
6. Have workers read the file as a `Resource` and invoke `AudioTranscriptionModel` or the appropriate provider adapter.
7. Save the transcript, processing metadata, and completion status.
8. Let clients query results according to access control; enforce retention and cleanup.
9. Monitor upload duration, job queue wait time, transcription latency, errors, and cost.

Receiving audio via streams helps applications control memory and support large files. Storing binaries separately from metadata simplifies lifecycle and access management. Spring AI provides the abstractions to feed audio resources into transcription, while real-time processing requires dedicated provider protocols and capabilities. Separating these steps cleanly lets a Spring Boot application ingest audio safely, store it durably, and scale to transcription or content analysis as needed.
