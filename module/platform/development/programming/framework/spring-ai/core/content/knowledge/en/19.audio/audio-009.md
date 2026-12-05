# Size Limits, Latency, and Privacy of Audio Data

## Learning Objectives

After this lesson, you will be able to:

- Estimate audio data size from duration, sample rate, channel count, and bit depth.
- Distinguish compressed file size from decoded audio data size.
- Analyze the components contributing to latency in upload, transcription, and speech generation workflows.
- Choose full-file processing or chunking based on provider requirements and user experience.
- Enforce upload limits, duration caps, decoding resource bounds, and concurrency limits in a Spring Boot application.
- Protect voice data through consent, access control, encryption, retention limits, and log hygiene.
- Integrate Spring AI's audio abstractions without assuming every provider shares the same limits or streaming capabilities.

## Why Does Audio Need Dedicated Management?

Audio data is typically much larger than text and may contain personal information that speakers do not realize they revealed. A short recording can include names, addresses, account details, call contents, or a voice capable of identifying the speaker. Uploading files, decoding, sending to a provider, storing transcripts, and regenerating speech all create points that require control.

In a Spring AI application, audio can pass through several workflows:

- **Speech-to-text (transcription):** receiving an audio file or stream and converting it into text.
- **Audio understanding:** sending audio to an audio-capable model to analyze its content.
- **Text-to-speech (speech generation):** converting text into audio data.
- **Voice interaction:** combining audio input, conversation handling, and spoken responses.

Each workflow has distinct size characteristics, latency profiles, and data policies. Never treat audio as an arbitrary byte sequence and forward it directly to a model without checking its source, format, duration, and usage permissions.

## Factors Determining Audio Size

Audio data size depends on how it is encoded. For uncompressed PCM, raw size can be estimated with the formula:

\[
\text{Bytes} = \text{durationSeconds} \times \text{sampleRate} \times \text{channels} \times \frac{\text{bitsPerSample}}{8}
\]

For example, 16-bit mono PCM audio at a 16 kHz sample rate requires:

\[
16{,}000 \times 1 \times 2 = 32{,}000\text{ bytes/second}
\]

One minute equals roughly 1.92 MB in decimal megabytes, excluding headers/containers. With 16-bit stereo PCM at 48 kHz:

\[
48{,}000 \times 2 \times 2 = 192{,}000\text{ bytes/second}
\]

One minute equals roughly 11.52 MB. Thus, changing sample rate or channel count can cause data size to grow rapidly.

### Concepts to Distinguish

| Property | Meaning | Impact |
|---|---|---|
| Duration | Length of the recording. | Longer files generally require more bytes and processing time. |
| Sample rate | Samples per second, e.g., 16 kHz or 48 kHz. | Higher sample rates preserve more detail but increase PCM data size. |
| Channels | Channel count, e.g., mono or stereo. | Stereo typically has twice as many samples as mono with the same settings. |
| Bit depth | Bits used per sample, e.g., 16-bit. | Higher bit depth increases PCM size. |
| Codec | How audio is compressed and represented, e.g., PCM, FLAC, Opus, AAC, or MP3. | Determines size, quality, and decoding cost. |
| Container | Format wrapping audio data and metadata, e.g., WAV, MP4, or WebM. | Holds timestamps, tracks, codec info, and other metadata. |

An MP3 or Opus file is usually smaller than PCM of the same duration, but you cannot reliably infer duration or decoded PCM size from compressed file size alone. Compression ratios depend on codec, bitrate, audio content, and encoder settings.

### Base64 Size

If binary data is Base64-encoded, string size grows by roughly one-third compared to raw bytes, excluding JSON or API envelopes:

\[
\text{Base64Length} \approx 4 \times \left\lceil\frac{\text{binaryBytes}}{3}\right\rceil
\]

Consequently, sending Base64 audio inside JSON can produce a significantly larger payload than multipart binary uploads or a binary-capable protocol. Base64 also creates an extra string copy in memory if the application holds both the string and byte array.

Do not assume a provider requires Base64. Use the exact format documented by the adapter/API, preferring supported file or resource transfer mechanisms for large data.

## Upload Limits in Spring Boot

For endpoints receiving files via `MultipartFile`, configure limits at the multipart layer:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 20MB
      max-request-size: 22MB
```

These values are examples only. Choose them based on use case, proxy/gateway limits, provider limits, and memory budget. `max-file-size` bounds a single multipart file; `max-request-size` bounds the total multipart request. Neither property caps audio duration or post-decode size.

In the controller, validate size and contents before calling the service:

```java
@PostMapping("/transcriptions")
public Mono<TranscriptResponse> transcribe(
    @RequestParam("file") MultipartFile file
) {
    if (file.isEmpty()) {
        throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "File is empty");
    }

    if (file.getSize() > maxUploadBytes) {
        throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE);
    }

    return audioService.transcribe(file);
}
```

This is an illustrative skeleton; `maxUploadBytes` should be injected from configuration and `audioService` must have an appropriate blocking-execution policy. Do not call `file.getBytes()` on large files without memory safeguards, as the entire file can be loaded onto the heap. For large files, write to bounded temporary staging or object storage and pass an appropriate `Resource` to the adapter.

## Validating Format and Duration

Never fully trust client-sent `Content-Type`, filenames, or extensions. A client may declare `audio/wav` while the actual payload is another format. Verify:

- Whether the container signature and codec are in the supported list.
- Whether the file can be decoded.
- Whether actual duration falls within business limits.
- Whether sample rate and channel count fit the pipeline.
- Whether data is corrupted, truncated, or contains unexpected tracks.
- Whether decoded output exceeds duration, sample count, or memory limits.

A small compressed file can still decode into very long audio. Therefore, capping uploaded byte count alone is insufficient. Inspect metadata using an appropriate media library or a probe tool running in an isolated environment. When invoking an external process, use a fixed executable path and never concatenate user-supplied filenames or parameters into a shell command.

For example, the application can define a media inspection abstraction:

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

After probing:

```java
AudioMetadata metadata = audioInspector.inspect(tempFile);

if (metadata.duration().compareTo(maxDuration) > 0) {
    throw new AudioValidationException("Audio duration exceeds limit");
}

if (!allowedCodecs.contains(metadata.codec())) {
    throw new AudioValidationException("Codec is not supported");
}
```

`AudioInspector` is an application-defined abstraction. Probing needs timeouts, CPU/memory limits, and minimal filesystem permissions. Never decode untrusted files in a process with broad privileges.

## Normalizing Audio Before Calling the Provider

A provider may support only a specific set of codecs, sample rates, channel counts, or durations. The application may need to convert audio into a compatible format before invoking Spring AI.

Example normalization pipeline:

1. Receive the file and check upload size.
2. Probe container, codec, duration, sample rate, and channels.
3. Reject invalid or out-of-bounds files.
4. When permitted, convert to a codec/sample rate supported by the provider.
5. Re-validate the converted file.
6. Send the resource to the audio model.
7. Delete temporary files upon completion or failure.

Do not lower sample rate or bitrate mechanically. Overly aggressive conversion can degrade speech intelligibility, especially with multiple speakers, regional accents, or noisy environments. Choose settings based on required recognition quality and measure on representative data.

## Calling Transcription with Spring AI

Spring AI provides abstractions for audio tasks, including transcription APIs on supported providers. Common abstraction names include `AudioTranscriptionModel`, `AudioTranscriptionPrompt`, `AudioTranscriptionResponse`, and `TranscriptionOptions`.

General usage flow:

```java
AudioTranscriptionPrompt prompt = new AudioTranscriptionPrompt(
    audioResource,
    transcriptionOptions
);

AudioTranscriptionResponse response = transcriptionModel.call(prompt);
String transcript = response.getResult().getOutput();
```

`audioResource` must be a resource supported by the adapter, such as a temporary file or storage resource. `transcriptionOptions` holds provider-supported options such as model, language, prompt hint, or response format. Exact constructors, packages, output types, and options vary across Spring AI versions and adapters; check the API for your release.

Not every provider supports the same codecs, duration limits, languages, diarization, or streaming transcription. Before designing an endpoint, verify the capabilities of the actual model.

## Calling Speech Generation and Managing Audio Output

For text-to-speech, Spring AI includes abstractions such as `SpeechModel`, `SpeechPrompt`, `SpeechResponse`, and `SpeechOptions` in supported versions/providers. Results may include audio bytes and format metadata.

General usage flow:

```java
SpeechResponse response = speechModel.call(
    new SpeechPrompt(text, speechOptions)
);

byte[] audioBytes = response.getResult().getOutput();
```

Output data types and accessors may differ by release and adapter. After receiving audio, the application must still verify MIME type, size, codec, estimated duration, and storage limits before returning or saving the file.

Do not return large audio payloads as Base64 inside JSON when a binary response or access-controlled download URL can be used. When streaming speech output is needed, verify that the provider and adapter offer a corresponding streaming API; do not infer that `SpeechModel.call()` automatically emits chunked audio.

## Components Contributing to Latency

User-perceived latency is not just model inference time. An audio workflow typically includes these stages:

\[
T_{total}=T_{upload}+T_{preprocess}+T_{queue}+T_{provider}+T_{postprocess}+T_{delivery}
\]

| Stage | Work performed | Influencing factors |
|---|---|---|
| Upload | Transferring file from device to server. | Size, bandwidth, mobile network, proxies. |
| Preprocess | Probing, decoding, resampling, transcoding, or channel splitting. | CPU, duration, codec, size. |
| Queue | Waiting for a processing slot or provider quota. | Concurrency, rate limits, system load. |
| Provider | Transcription, audio understanding, or speech generation. | Model, duration, language, audio quality, region. |
| Postprocess | Cleaning transcript, validating, merging chunks, or re-encoding. | Business rules and data volume. |
| Delivery | Returning text/audio to the client or storing it. | Output size, bandwidth, and transport method. |

Measuring each stage separately helps locate bottlenecks. If upload dominates total time, switching models may not improve user experience. If provider queuing is long, manage concurrency and quotas. If decoding is CPU-heavy, optimizing preprocessing may yield greater gains.

## First-Result Latency and Total Duration

For interactive experiences, track at least:

- **Upload completion time:** when the server finishes receiving the file.
- **Time to first result:** time from request start until the first transcript/audio chunk arrives, if the API supports streaming.
- **Provider processing time:** time spent calling or waiting on the provider.
- **Total duration:** time until the final result is complete and usable.

A batch transcription may not emit any output until the provider finishes processing the entire file. In that case, there is no application-level "first chunk" even if the provider processes segments internally. Do not report TTFT if the API does not emit incremental results.

With realtime audio, streaming can reduce how long users wait for initial feedback. However, streaming adds complexity around buffering, timestamp synchronization, partial transcripts, cancellation, and mid-stream errors. Evaluate both latency and final quality; never optimize first-chunk speed at the expense of inaccurate transcripts.

## Splitting Audio into Chunks

For long files or APIs with duration/size limits, applications can split audio into chunks. Chunking reduces per-request size and enables partial processing, but requires handling:

- Splitting mid-word or mid-sentence loses context.
- Chunks that are too short increase request count and overhead.
- Chunks that are too long may exceed provider limits or increase latency.
- Chunks may complete out of order if processed in parallel.
- Transcript timestamps must be shifted by each chunk's offset in the original file.
- A small overlap can help preserve boundary words but may introduce duplicate text.

A result structure can preserve source alignment:

```java
public record TranscriptSegment(
    int sequence,
    Duration start,
    Duration end,
    String text
) {}
```

When merging transcripts, sort by `sequence` or timestamp, apply overlap reconciliation rules, and keep references back to the source chunk. Do not simply concatenate strings in request completion order if requests execute in parallel.

Chunking is not an automatic fit for every file. If a provider supports large files directly, a single request may preserve context better and reduce overhead. Compare quality, cost, and latency on real data.

## Streaming Audio and Backpressure

Not every audio API supports streaming. Some transcription APIs take a complete file and return a single response; some realtime APIs accept audio frames and emit transcripts or audio responses over time. Capabilities depend on provider, model, adapter, and transport.

When using reactive streams, bound:

- Size of each audio frame/chunk.
- Number of buffered frames or bytes.
- Concurrent realtime sessions.
- Silence timeout or idle frame timeout.
- Total session duration and maximum output.
- Queuing when downstream consumers process slowly.

Never accumulate all audio into an unbounded `List<byte[]>` or `ByteArrayOutputStream` when the goal is realtime processing. Reactor backpressure does not guarantee that recording devices, providers, and every transport throttle via the same mechanism; verify adapter behavior.

If an API does not support streaming, do not simulate streaming by splitting files into tiny requests without good reason. Doing so can raise costs, degrade recognition accuracy, and create more failure points.

## Managing Timeouts, Concurrency, and Quotas

Audio requests can run longer than text requests due to upload, preprocessing, and file duration. Set dedicated limits:

- Upload timeouts and ingest rate limits.
- Preprocessing timeouts, CPU quotas, and memory limits.
- Provider timeouts sized for maximum allowed duration.
- Limits on in-flight requests and active realtime sessions.
- Rate limits per user/tenant and quotas per provider.
- Bounded retries with backoff for transient errors.
- Total temporary storage byte caps and cleanup intervals.

Do not run media decoding or heavy blocking libraries on the WebFlux event loop. If a library only provides blocking APIs, isolate it on an appropriate scheduler such as `boundedElastic`, or use a dedicated media-processing worker/service. Cap parallel tasks to prevent CPU and memory exhaustion.

## Privacy of Audio Recordings and Transcripts

Audio can contain personally identifiable data, private conversations, and third-party information. Transcripts can also retain sensitive facts even after the audio file has been deleted.

Before collecting or sending audio to a provider, the application must define:

- The specific purpose of recording and processing.
- The legal/authorization basis for collection/processing and how speakers are notified.
- Whether explicit consent or clear notice is required prior to recording.
- Which data actually needs to be retained: raw audio, transcript, timestamps, speaker labels, or only derived summaries.
- Who can listen, download, view transcripts, or request deletion.
- Where the provider processes data, how long it retains it, and whether it uses data for secondary purposes.
- Workflows for handling data access, correction, or deletion requests under applicable policies.

Do not assume deleting the audio file deletes all data. Transcripts, temporary copies, logs, caches, backups, and data sent to providers each have their own lifecycle.

## Data Minimization and Protection

Measures to apply:

1. **Data minimization:** record and transmit only what is necessary for the stated purpose.
2. **Consent/notice:** clearly notify users when recording or transmitting audio to external services; record user choices when required.
3. **Encryption in transit:** use TLS for uploads, provider APIs, and storage access.
4. **Encryption at rest:** encrypt temporary files, object storage, databases, and backups per policy.
5. **Access control:** enforce per-user/tenant authorization on both source files and transcripts.
6. **Retention:** set separate deletion schedules for audio, transcripts, and metadata.
7. **Secret management:** keep API keys in a secret manager or environment variables, never in prompts or logs.
8. **Audit:** log who accessed, downloaded, shared, or deleted data without logging audio contents.
9. **Provider review:** evaluate terms of service, data regions, retention, and opt-out settings for secondary data usage if offered by the provider.

If personal data in transcripts needs redaction, perform it via a verified pipeline and manage the original under a separate policy. Model-based redaction can miss items; never rely on it as the sole data protection mechanism.

## Voice and Biometric Data

Vocal characteristics can help identify an individual or be used to create/match a voiceprint. Distinguish spoken content from voice-characteristic data. An audio recording is not merely text waiting to be transcribed; it also carries information about the speaker, environment, expressed emotion, and third parties.

Never generate voiceprints, perform voice-based identity verification, or clone voices simply because the application holds an audio file. Those purposes require explicit intent, dedicated controls, and separate privacy assessments. If a use case only needs a transcript, do not extract or store voice-identification features.

## Securing Input Audio Files

Audio files are untrusted input. Beyond MIME-type and signature checks:

- Limit file count, total size, and duration.
- Assign randomized internal filenames; never use client-supplied filenames directly as paths.
- Store temporary files outside the web root with minimal filesystem permissions.
- Keep encode/decode libraries updated; isolate media conversion processes.
- Set timeouts and CPU/memory limits for probing and transcoding.
- Never execute metadata or scripts embedded in containers as commands.
- Delete temporary files in `finally` or guaranteed cleanup hooks when requests finish.
- Verify access permissions before re-reading files from storage.

When using background queues, messages should carry only reference IDs and minimal metadata; workers retrieve files through controlled storage. Do not push large audio byte payloads into queues unnecessarily.

## Observing Latency, Size, and Privacy

Track metrics across each stage:

| Metric | Purpose |
|---|---|
| Upload bytes and duration | Detect oversized files or abnormal durations. |
| Codec, sample rate, channels | Track format distribution and transcoding demand. |
| Preprocess duration | Measure probing, decoding, and resampling cost. |
| Provider latency and queue time | Distinguish application slowness from provider slowness. |
| First-result latency | Measure realtime experience when the API supports streaming. |
| Total processing time | Measure end-to-end business completion time. |
| Error, timeout, and retry rates | Detect unstable providers or pipelines. |
| Active sessions and buffered bytes | Monitor load, memory, and congestion risk. |
| Storage age and deletion results | Verify retention and cleanup policies. |

Logs should prioritize request ID, pseudonymized user/tenant ID, model/provider, duration, size, status, and error codes. Avoid writing raw audio, full transcripts, API keys, or signed URLs to default logs. If content must be retained for investigation, enforce explicit purpose, access control, retention, and auditing.

## Example Design of a Secure Transcription Endpoint

A service-level processing flow can be structured as follows:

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

`UploadedAudio`, `inspectAndCheckLimits`, `callTranscriptionProvider`, `validateTranscript`, and `validateAndStoreTemporarily` are illustrative application-defined abstractions. `Mono.usingWhen(...)` manages cleanup when the stream completes, errors, or is cancelled; the example offloads synchronous file deletion to `boundedElastic`. The key points are that the file is staged and inspected in a controlled temporary area, blocking filesystem or decoder work is isolated, the provider receives the file only after passing limits, the transcript is validated, and the temporary file is cleaned up according to lifecycle.

In production, cleanup must withstand errors before/after subscription begins as well as abrupt shutdowns. Add a scheduled job to purge stale temporary files if a process crashes before cleanup runs. Never hold a database transaction open during uploads or while waiting on a provider.

## Testing

Cases to test:

1. Empty files, files exceeding max bytes, or oversized multipart requests.
2. Files declaring a valid MIME type whose actual content mismatches.
3. Valid files whose duration exceeds limits after probing.
4. Unsupported codecs or sample rates.
5. Small compressed files whose decoded duration is excessively long.
6. Probe/transcoding timeouts or resource limit breaches.
7. Provider timeouts, rate limits, authentication failures, or empty responses.
8. Concurrent requests exceeding concurrency limits.
9. Temporary files deleted on success, error, or cancellation.
10. Other users/tenants unable to access audio or transcripts.
11. Retention jobs deleting expired data while keeping active data intact.
12. Logs containing no raw audio, sensitive transcripts, or secrets.

Integration tests against real providers should use synthetic audio or authorized data, with bounded quotas and retention. Evaluate transcription quality across multiple accents, noise levels, and sample rates. Do not measure latency alone; check recognition error rates and content completeness.

## Key Takeaways

- PCM size depends on duration, sample rate, channels, and bit depth; compressed file size differs from decoded data size.
- Base64 increases payload size by roughly one-third and can create extra in-memory data copies.
- Bound both upload bytes and decoded duration, codec, sample rate, and resource usage.
- Total latency comprises upload, preprocessing, queuing, provider, postprocessing, and delivery.
- Chunking reduces per-request size, but affects context, timestamps, ordering, and cost.
- Spring AI provides transcription and speech generation abstractions; streaming/codec/option support depends on the provider and adapter version.
- Both audio and transcripts can contain sensitive data; enforce proper notice/consent, data minimization, encryption, access control, retention, and auditing.
- Never run blocking decoding/transcoding on the event loop; isolate tasks and bound concurrency, timeouts, and memory.
- Test spoofed files, abnormal durations, provider errors, cleanup, access control, and data deletion.
