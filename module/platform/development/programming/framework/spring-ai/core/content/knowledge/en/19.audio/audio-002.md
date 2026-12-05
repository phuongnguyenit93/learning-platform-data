# Preparing Audio Resources and Validating Input Formats

In the **SPRING_AI_CORE** module, a Spring Boot application can use Spring AI to integrate conversational models and related AI capabilities. For audio tasks such as speech-to-text, input data is typically represented as a `Resource` so the integration layer can read the file content. `Resource` decouples how a file is stored from how a model is invoked, but by itself it does not verify whether a file is valid audio, whether the codec is supported, or whether the duration is within limits.

Before sending audio to a provider, the application needs to validate the file, determine the actual container/codec, measure duration and technical parameters, and create a `Resource` whose lifecycle matches the read operation. This validation avoids sending the wrong format, reduces provider errors, controls costs, and protects the system against untrusted uploads.

After this lesson, learners can:

- Explain the role of Spring `Resource` when passing audio data.
- Choose `FileSystemResource`, `ByteArrayResource`, `ClassPathResource`, or `InputStreamResource` based on data lifecycle.
- Distinguish file extensions, MIME types, containers, and audio codecs.
- Validate size, file signatures, duration, sample rate, channel count, and codec.
- Normalize or transcode audio when a provider requires a different format.
- Manage temporary files, streams, access permissions, and sensitive data before calling a provider.

## 1. Why Prepare Audio Before Calling a Model?

A file named `meeting.mp3` is not guaranteed to be a valid MP3. The extension may have been renamed, the MIME type sent by the browser may be inaccurate, or the file may be truncated or contain a codec unsupported by the endpoint. If an application merely wraps a `Resource` and sends it straight to the provider, errors may surface late during the API call, making diagnosis difficult and wasting time or cost.

The preparation workflow should include these steps:

1. Authenticate the user and verify upload/processing permissions.
2. Check for an empty file, file size, and upload limits.
3. Detect the actual format from file contents rather than relying solely on the filename or client-sent headers.
4. Inspect container, codec, duration, sample rate, and channel count.
5. Cross-check against the capabilities of the model, provider API, and Spring AI integration in use.
6. Transcode or normalize if needed, then create an appropriate `Resource`.
7. Send to the provider while the file still exists and release resources once completed.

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

## 2. How Spring `Resource` Represents Audio Data

`org.springframework.core.io.Resource` is Spring's abstraction for accessing content from various sources. An API accepting `Resource` can read a file without knowing whether the data comes from an upload, the classpath, or the filesystem. Common implementations include:

| Resource | Data source | When appropriate | Notes |
|---|---|---|---|
| `FileSystemResource` | A file on the filesystem. | Staged upload files or large files that need streamed reading. | Stream can be reopened; the file must remain on disk throughout the call. |
| `ByteArrayResource` | A byte array in memory. | Small audio, clearly bounded size, or tests. | Holds the entire file in heap; do not use indiscriminately for large files. |
| `InputStreamResource` | An existing `InputStream`. | A data stream read only once in a controlled pipeline. | Often one-shot; may not be reopenable and makes content length hard to determine. |
| `ClassPathResource` | Resources packaged on the classpath/JAR. | Sample audio for demos or testing. | Do not assume the resource is a physical file on disk; use `getInputStream()`. |

`Resource` only describes how to access the data. The fact that `resource.exists()` is true or `getInputStream()` succeeds does not prove the content is valid audio. The application still needs dedicated format detection and inspection steps.

### 2.1. Creating a `Resource` from `MultipartFile`

In Spring MVC, uploaded files are commonly received as `MultipartFile`. For small files and requests processed immediately, you can obtain the corresponding resource:

```java
import org.springframework.core.io.Resource;
import org.springframework.web.multipart.MultipartFile;

Resource audioResource = multipartFile.getResource();
```

`MultipartFile.getResource()` provides a `Resource` representing the uploaded content. This is convenient when the processing layer consumes the data immediately within the request lifecycle. If the task runs in the background, needs retries, requires opening the file multiple times, or involves a large file, stage the data to a controlled temporary file and use `FileSystemResource`.

Do not retain a `MultipartFile` or a request-scoped resource for asynchronous processing after the request completes unless the application has copied the data to storage with an independent lifecycle.

### 2.2. `ByteArrayResource` for Small Data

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

`ByteArrayResource` is useful when data is already in memory and size is bounded upfront. Overriding `getFilename()` may be necessary if the adapter/provider uses the filename when building a multipart request. The filename is only a metadata hint and does not replace real format validation.

Avoid calling `multipartFile.getBytes()` for large files because it loads the entire content into the heap. When multiple requests upload files concurrently, duplicating audio in memory can cause GC pressure or `OutOfMemoryError`.

### 2.3. `InputStreamResource` and the Single-Read Problem

`InputStreamResource` fits when a pipeline is guaranteed to consume the stream only once. However, many SDKs or HTTP clients need to know content length, re-read content on retry, or open the stream in a later stage. A one-shot resource may already be consumed before the actual request is sent.

For uploads requiring retries, hash calculation, metadata probing, and then sending to a provider, use a staged file that can be reopened. If you still use `InputStreamResource`, clearly define who owns the stream, who closes it, and how many times it can be read.

## 3. Distinguishing File Extensions, MIME Types, Containers, and Codecs

These concepts are related but not synonymous:

| Concept | Meaning | Examples |
|---|---|---|
| File extension | Filename suffix set by the creator. | `.wav`, `.mp3`, `.m4a`. |
| MIME type | Content type label transmitted over HTTP or metadata. | `audio/wav`, `audio/mpeg`, `audio/mp4`. |
| Container | Structure wrapping the audio stream and potentially metadata/multiple tracks. | WAV, MP4/M4A, Ogg, WebM. |
| Codec | Method used to encode/decode audio data inside the container. | PCM, MP3, AAC, Opus, FLAC. |

For example, `.m4a` is typically a file in an MPEG-4 container with an audio codec such as AAC or ALAC. Two files with the same `audio/mp4` MIME type can use different codecs. A provider may accept a container while supporting only a specific set of codecs.

Do not use any one of extension, MIME type, or codec to infer the other two with certainty. Combine file header checks with media inspection tools to determine the actual structure.

## 4. Common Audio Formats

The following table is a reference for common containers/codecs. File acceptance must be checked against the specific endpoint and model; there is no universal format list across all providers.

| Common format | Typical container/codec | Common MIME type | Notes |
|---|---|---|---|
| WAV | RIFF/WAVE container; usually contains PCM or another codec. | `audio/wav`, sometimes `audio/x-wav`. | Easy to process, though uncompressed PCM files can be very large. |
| MP3 | MPEG audio layer III. | `audio/mpeg`. | Widely supported; ID3 metadata may or may not be present. |
| M4A | MPEG-4 container; usually AAC or ALAC. | `audio/mp4`. | Verify actual codec and API limits. |
| OGG | Ogg container; may contain Vorbis or Opus. | `audio/ogg`. | Container name alone does not uniquely identify the codec. |
| WebM | WebM container; typically uses Opus or Vorbis for audio. | `audio/webm`. | Commonly produced by browser recordings. |
| FLAC | Lossless audio in the FLAC format. | `audio/flac`. | High quality, though not accepted by every API. |
| AAC | AAC stream or wrapped inside another container. | `audio/aac`. | Must determine whether payload is an elementary stream or containerized. |

Some transcription APIs accept a limited set of file extensions, such as WAV, MP3, M4A, WebM, or FLAC; exact limits vary by provider, model, and endpoint. Always check the documentation of the endpoint being called rather than relying on this reference table.

## 5. Validating Uploads Before Creating a `Resource`

First, validate conditions that can be checked directly from the request:

- The file is not `null` and not empty.
- Size does not exceed the application's limit.
- The user is authorized to upload files for the requested feature.
- File count and total request size stay within quota.
- The filename is sanitized and never used directly as a filesystem path.

Example basic validation:

```java
import org.springframework.web.multipart.MultipartFile;

public void validateUploadEnvelope(MultipartFile file) {
    if (file == null || file.isEmpty()) {
        throw new InvalidAudioException("Audio file is empty");
    }

    long maxBytes = 25L * 1024 * 1024;
    if (file.getSize() > maxBytes) {
        throw new InvalidAudioException("File exceeds size limit");
    }
}
```

`25 MiB` is only an illustrative limit chosen by the application. Consistent limits should be configured across the reverse proxy, servlet container, multipart configuration, and service layer. Checking `getSize()` alone is not enough: while copying data to staging, still count actual bytes to guard against mismatched metadata or misconfigured uploads.

Do not return internal path names or stack traces to the client. The API should return safe error codes and messages, such as `AUDIO_FILE_TOO_LARGE`, `UNSUPPORTED_AUDIO_FORMAT`, or `AUDIO_DURATION_EXCEEDED`.

## 6. Detecting the Actual Format

### 6.1. Do Not Trust Client-Sent MIME Types

`MultipartFile.getContentType()` typically reflects the header declared by the client. It can be `null`, `application/octet-stream`, or spoofed. A content-detection library like Apache Tika can detect file types from leading bytes, though the MIME result is still only a first step.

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

This snippet illustrates using Tika for content detection. If reading the stream directly from an upload, ensure subsequent operations can reopen the stream or stage the file before inspection. Do not merely check the MIME returned by Tika and conclude that codec and duration are valid.

### 6.2. Checking File Signatures

Certain containers have recognizable magic bytes, for example:

| Format | Typical signature |
|---|---|
| WAV | `RIFF` at the beginning of the file and `WAVE` at the format identifier offset. |
| FLAC | `fLaC`. |
| Ogg | `OggS`. |
| MP4/M4A | Box structure, commonly showing `ftyp` near the start of the file. |
| WebM/Matroska | EBML header, typically starting with `1A 45 DF A3`. |
| MP3 | May start with `ID3` or an MPEG frame sync; not all files have ID3. |

Signatures only provide preliminary container identification. A file can have a valid header while having a corrupted payload, containing no audio stream, or using an unsupported codec. Do not write a simple magic-bytes check and treat it as a complete parser.

## 7. Probing Codec, Duration, and Audio Parameters

After identifying the file type, read the media metadata:

- **Container/format:** WAV, MP4, Ogg, WebM, or the corresponding format.
- **Codec:** PCM, MP3, AAC, Opus, FLAC, etc.
- **Duration:** Actual audio duration.
- **Sample rate:** Samples per second, e.g., 16 kHz, 44.1 kHz, or 48 kHz.
- **Channels:** Mono, stereo, or multichannel.
- **Bit depth:** Sample depth for PCM audio.
- **Bitrate:** Data rate, especially useful for compressed audio.
- **Stream count:** Number of audio streams and whether a video track is present.

You can use `ffprobe` (from FFmpeg) or an appropriate media library to inspect metadata. Wrap this tool behind an application-defined interface:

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

`AudioProbe` and `AudioMetadata` are application-defined types. The implementation may run `ffprobe` in a separate process or use a media library. When invoking an external executable, use a configured executable path, pass each argument individually via `ProcessBuilder`, and never concatenate filenames into a shell command string. Set a process timeout, bound output size, check the exit code, and terminate the process if it times out.

Do not rely on `javax.sound.sampled.AudioSystem` as a universal decoder: codec support depends on Java providers/implementations and often does not cover MP3, AAC, or Opus completely. Choose a probe/decoder that supports the exact formats you need to process.

### 7.1. Validating Metadata Against Policy

After probing, compare metadata against application and target provider limits:

```java
import java.time.Duration;
import java.util.Locale;
import java.util.Set;

public void validateAudioMetadata(AudioMetadata metadata) {
    if (metadata == null) {
        throw new InvalidAudioException("Unable to read audio metadata");
    }

    Set<String> allowedCodecs = Set.of("pcm_s16le", "mp3", "aac", "opus");

    if (metadata.duration() == null
            || metadata.duration().isZero()
            || metadata.duration().isNegative()) {
        throw new InvalidAudioException("Unable to determine a valid audio duration");
    }

    if (metadata.duration().compareTo(Duration.ofMinutes(20)) > 0) {
        throw new InvalidAudioException("Audio exceeds duration limit");
    }

    if (metadata.codec() == null
            || !allowedCodecs.contains(metadata.codec().toLowerCase(Locale.ROOT))) {
        throw new InvalidAudioException("Audio codec is not supported");
    }

    if (metadata.sampleRate() < 8_000 || metadata.sampleRate() > 48_000) {
        throw new InvalidAudioException("Sample rate is out of bounds");
    }

    if (metadata.channels() < 1 || metadata.channels() > 2) {
        throw new InvalidAudioException("Audio channel count is not supported");
    }
}
```

The 20-minute limit, codecs, and sample rates in this example only illustrate one application's policy. Replace them with the actual limits of your model/provider and product requirements. The example checks whether `metadata` is null before reading its properties.

A file with a valid duration may still contain only silence, noise, or undecodable data. If the task requires speech, you can add a step to detect empty/silent audio and check signal quality. Do not automatically reject every silent segment, as some tasks such as ambient sound analysis may need them.

## 8. Staging Files Safely and Creating `FileSystemResource`

For uploaded files that must be probed and sent to a provider, staging into an application-controlled temporary directory lets the data be reopened multiple times. Never use `getOriginalFilename()` as the filename on disk; generate a random name and keep an internal extension based on the detected format if needed.

Example of streaming copy while re-checking the byte limit:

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
                throw new InvalidAudioException("File exceeds size limit");
            }
            output.write(buffer, 0, count);
        }

        if (copied == 0) {
            throw new InvalidAudioException("Audio file is empty");
        }

        return staged;
    }
    catch (IOException | RuntimeException exception) {
        Files.deleteIfExists(staged);
        throw exception;
    }
}
```

`InvalidAudioException` in this example is an application-defined exception and should extend `RuntimeException`; method signatures can declare specific exceptions according to project conventions. In production, the staging directory needs restricted access permissions, disk quotas, an orphaned-file cleanup policy, and a short retention window. It can be placed on a dedicated volume with a size limit.

After staging and validation, create the resource:

```java
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;

Resource audioResource = new FileSystemResource(stagedPath);
```

`FileSystemResource` can reopen streams multiple times while the file remains on disk. Delete the file only after the provider has finished reading it and all required operations are complete.

## 9. Managing Temporary File Lifecycles

Do not return a `Resource` pointing to a temporary file and forget who is responsible for deleting it. You can wrap the resource along with its path in an `AutoCloseable` object:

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

The service uses `try-with-resources` to guarantee file deletion when finished:

```java
try (StagedAudio audio = new StagedAudio(stagedPath)) {
    Resource resource = audio.resource();
    // Call the transcription adapter/provider while the file still exists.
    return transcriptionAdapter.transcribe(resource);
}
```

`transcriptionAdapter` is an application-defined abstraction or a specific Spring AI/provider adapter. If the call is asynchronous, do not close `StagedAudio` immediately after creating the `Mono`/`Flux`; keep the file until the publisher completes, errors, or is cancelled. For background jobs, file ownership must be explicitly transferred to the worker with a cleanup mechanism if the worker fails.

## 10. Transcoding and Normalizing Audio

If the input format is not supported by the provider, the application can transcode it to a format accepted by the endpoint. Before transcoding, identify why it is needed and change only what is necessary:

- Convert the container or codec to a supported format.
- Resample to an appropriate sample rate if required by the provider.
- Downmix stereo to mono when required by the task and endpoint.
- Normalize encoding/bit depth to reduce decoding errors.
- Split long files into segments if duration or payload limits require it.

Transcoding can lose information or degrade quality. Do not arbitrarily lower sample rate or bitrate; choose settings suitable for speech recognition and the target language. For ambient sound analysis tasks, improper downmixing or resampling can discard important signals.

When splitting audio into segments, preserve original timestamps and optionally add a small overlap to avoid cutting off words at boundaries. When merging transcripts, avoid duplicate or missing words caused by overlap regions. The filename and metadata of the transcoded copy must reflect the new format accurately.

Keep the original immutable if cross-checking or reprocessing may be needed. The transcoded copy should be created as a separate temporary file and deleted under the same lifecycle policy. Never overwrite the user's original file.

## 11. Cross-Checking Formats Against the Provider and Spring AI

The list of accepted formats must be configured per model/API. A provider might support MP3 on its transcription endpoint while its standard chat endpoint only accepts text and images. A Spring AI starter may provide a transcription abstraction without exposing every native option of the underlying API.

Model format requirements as application-managed configuration:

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

`AudioInputPolicy` is not a standard Spring AI configuration class; it is an application type describing the adapter's input contract. Each provider/model can use a different policy. When changing models, deployments, or API versions, update the policy along with its corresponding test suite.

Do not assume `AudioInputPolicy` depends solely on the provider name. Configure it according to the actual model and endpoint. If the API supports a file but the Spring AI adapter does not expose a corresponding path yet, use a dedicated SDK/API in a controlled manner or add an adapter; do not try to force audio into an image `Media` inside `UserMessage`.

## 12. Security and Privacy of Audio Uploads

Audio may contain speech, proper names, contact information, internal information, or meeting contents. Before sending a file to a provider:

- Verify the uploader's permissions and authorization to process the content.
- Disclose and enforce data storage and processing policies aligned with the product.
- Restrict format, size, duration, and file count.
- Guard against corrupted files, malformed payloads, and decoder resource limits.
- Use a staging directory that is not publicly accessible and use randomized filenames.
- Never write audio bytes, full transcripts, tokenized URLs, or sensitive information to logs.
- Use server-side credentials; never send provider API keys to browser/mobile clients.
- Delete temporary files after processing and clean up leftover files after crashes/restarts.
- Review the provider's retention policies and processing regions before sending data.

Do not trust file paths or URLs entered by users. If the application supports fetching audio from a URL, allowlist hosts/protocols, block internal IP addresses, and limit redirects to prevent SSRF. If using provider-issued file references, protect access rights and reference expiration times.

## 13. Handling Input Errors and API Responses

Categorize errors so users know how to fix them and the system can track metrics:

| Suggested error code | Condition | Appropriate action |
|---|---|---|
| `AUDIO_EMPTY` | Empty file or no audio stream present. | Prompt the user to upload another file. |
| `AUDIO_FILE_TOO_LARGE` | Exceeds byte limit. | Request a smaller file or use a supported upload flow. |
| `AUDIO_FORMAT_UNSUPPORTED` | Container/MIME type not accepted by policy. | Return the list of supported formats for the endpoint. |
| `AUDIO_CODEC_UNSUPPORTED` | Valid container, but incompatible codec. | Transcode or request another file. |
| `AUDIO_DURATION_EXCEEDED` | Duration exceeds limit. | Trim/split according to guidelines or use a long-running workflow. |
| `AUDIO_CORRUPTED` | Probe/decoder cannot read the file. | Ask the user to re-upload or re-export the file. |
| `AUDIO_METADATA_INVALID` | Unable to determine required duration, sample rate, or channel count. | Reject safely and log the probe failure. |

Do not return stack traces or full FFmpeg commands to users. Internal logs can keep the error type, request ID, size, and necessary technical metadata without logging the audio content.

## 14. Testing `Resource` Handling and Audio Validation

Test the following areas separately:

| Test group | Cases |
|---|---|
| Resource lifecycle | Resource opens, can be reopened when needed, exists while the provider reads it, and is deleted after processing. |
| Upload envelope | Empty file, null, oversized, multiple files, and unusual filenames. |
| Detection | Spoofed MIME type, wrong extension, mismatched magic bytes, and non-audio files. |
| Metadata | Unsupported codec, zero duration, excessive duration, and sample rate or channels outside policy. |
| Transcoding | Output has expected codec/container, reasonable duration, and timestamps do not drift significantly. |
| Failure handling | Probe timeout, decoder crash, staging disk full, and provider format rejection. |
| Security | Unusually large files, malformed files, internal URLs, invalid permissions, and cleanup after cancellation. |

Unit tests can use short audio files containing no personal data alongside mocked probe metadata. Integration tests should include sample files for each supported codec/container. Do not call real providers in every unit test; run provider tests only with dedicated credentials and cost limits.

For staging, also test exceptions thrown mid-copy to ensure temporary files are deleted. For reactive/asynchronous tasks, test cleanup on complete, error, and cancel—not only on success.

## 15. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Provider reports unsupported media type | MIME type or container is not in the supported list. | Probe the actual file and compare against the endpoint policy. |
| `.mp3` file fails to decode | Extension does not reflect content or file is corrupted. | Detect by bytes and probe the codec. |
| Upload works, but background job cannot read it | Resource depends on the request or `InputStream` was already consumed. | Stage into an independent file and use `FileSystemResource`. |
| Large files cause heap spikes | Unbounded use of `getBytes()`/`ByteArrayResource`. | Stream-copy into staging with a byte limit. |
| Duration is unknown | Corrupted file, container unsupported by probe, or no audio stream. | Use an appropriate probe and reject when required metadata cannot be determined. |
| Provider accepts file, but transcript fails | Incompatible codec/sample rate/channels or audio too long. | Inspect metadata, transcode, and split into segments if needed. |
| Temporary files linger long-term | Cleanup not handled on errors, cancellation, or restarts. | Use `AutoCloseable`, an orphaned-file cleanup job, and staging quotas. |
| Unexpected cost spikes | Sending overly long files or excessive retries. | Enforce duration limits, split controllably, and record usage. |

## 16. Checklist Before Sending an Audio `Resource` to a Provider

- [ ] User is authorized to upload and process the file.
- [ ] File is non-empty and size is bounded both at upload and during copy.
- [ ] File extension and MIME type are not treated as sole proof.
- [ ] Actual container and codec have been identified.
- [ ] Duration, sample rate, channels, and required parameters have been validated.
- [ ] Format is supported by the target endpoint/model.
- [ ] `Resource` remains readable throughout the provider call lifecycle.
- [ ] Large files are not loaded entirely into the heap.
- [ ] Transcoding is performed only when needed, keeping the original if cross-checking is required.
- [ ] Temporary files are deleted on completion, error, or cancellation.
- [ ] Logs contain no audio bytes, sensitive transcripts, or credentials.
- [ ] Tests cover malformed files, unsupported codecs, probe timeouts, and cleanup.

Properly preparing audio `Resource` instances lets a Spring Boot application decouple file storage from model invocation. Combining container, codec, MIME type, duration, and signal-parameter validation with safe staging allows the application to detect invalid input early, meet provider constraints, and manage the audio data lifecycle cleanly.
