# Converting Speech to Text with the Transcription API

## Learning Objectives

After this lesson, you will be able to:

- Describe the pipeline for converting audio files into text in a Spring Boot application.
- Use Spring AI's `AudioTranscriptionModel`, `AudioTranscriptionPrompt`, and `AudioTranscriptionResponse` abstractions.
- Prepare audio as a Spring `Resource` and validate files before sending them to a provider.
- Configure language, model, and transcription options according to provider capabilities.
- Read transcripts, metadata, or segments when supported by the API.
- Handle long audio, format errors, timeouts, empty content, and sensitive data.
- Test transcription services without depending on external AI services.

## 1. What Problem Does the Transcription API Solve?

Speech-to-text, or transcription, is the process of taking audio containing speech and converting the spoken content into text. Applications can use transcripts for call search, meeting minutes, captioning, customer support, or feedback analysis in downstream text-processing steps.

A typical transcription flow consists of:

1. Receiving an audio file from a user or another system.
2. Verifying access permissions and validating format, size, and duration.
3. Selecting the model/provider and configuring transcription options.
4. Sending the audio to the Transcription API.
5. Receiving the transcript along with metadata or segments if supported by the provider.
6. Normalizing, validating, and storing the result according to application policy.

Transcription differs from translation. Transcription preserves the spoken language and turns speech into text; translation converts content into a different language. Some providers offer both tasks, though endpoints, models, and options may differ.

A transcript is also not an audio recording. It typically does not retain full intonation, background sounds, pauses, emotion, or all vocal characteristics. If business logic requires the original recording, the application must manage the audio file separately.

## 2. Audio Abstractions in Spring AI

Spring AI provides abstractions for audio tasks. For transcription, common types include:

| Component | Role |
| --- | --- |
| `AudioTranscriptionModel` | API for invoking a model that converts audio into text. |
| `AudioTranscriptionPrompt` | Wraps input audio and transcription options. |
| `AudioTranscriptionResponse` | Result returned from the model. |
| `AudioTranscription` | Transcript content and associated result details. |
| `Resource` | Represents an audio source such as a filesystem file or in-memory data. |

Provider integrations translate these abstractions into requests matching the provider's API. Providers can differ in model IDs, file formats, size limits, languages, timestamps, diarization, and response formats.

Package names, constructors, and available options depend on the Spring AI version. Check the API of the starter declared in your project. Do not assume every provider supports the same set of features just because they all implement transcription.

## 3. Calling `AudioTranscriptionModel` with an Audio File

The example below illustrates a service that accepts a `Resource`. The file may come from the filesystem, an HTTP upload, or application-managed storage:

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
            throw new IllegalStateException("Transcription API did not return a transcript");
        }

        return response.getResult().getOutput();
    }
}
```

In this example:

- `Resource` represents the audio source; for a file on the filesystem, it can be created with `new FileSystemResource(file)`.
- `AudioTranscriptionPrompt` wraps the audio for sending.
- `AudioTranscriptionModel.call(...)` performs a synchronous call.
- `AudioTranscriptionResponse` holds the result; `getResult().getOutput()` retrieves the transcript text in the corresponding API.

This is a minimal example. In a real application, never accept an arbitrary filesystem path from an HTTP client and open it directly. The application must manage file location, access permissions, and size limits before creating a `Resource`.

## 4. Receiving Audio from an HTTP Upload

An API can accept files via `MultipartFile`. For small files with bounded size, you can create a `ByteArrayResource`:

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

The filename in the example is assigned by the application after detecting the actual format. Never use the client-supplied filename directly to build storage paths or filesystem filenames.

`MultipartFile.getBytes()` loads the entire file into memory. This works for small upload limits; for large audio files, use streaming or stage temporarily to controlled storage and create a `FileSystemResource`. Limits should be enforced at both the HTTP multipart layer and the business processing layer.

Illustrative controller:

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
            throw new IllegalArgumentException("Audio file is empty or exceeds the 10 MB limit");
        }

        // This example assumes a prior content validation step confirmed a WAV file.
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

This controller only illustrates the HTTP contract. Before calling the service, the application must authenticate the user, validate size, MIME type, and file contents, and only then pass the data to the transcription model.

## 5. Configuring the Model and Transcription Options

Providers typically allow configuring parameters such as:

- Model ID for transcription.
- Spoken language, if known in advance by the application.
- Prompt hinting domain vocabulary or context.
- Response format, e.g., plain transcript or a more detailed structure.
- Temperature or other provider parameters if supported by the model.
- Timestamp, segment, or speaker options if offered by the endpoint.

Not every model supports all of these fields. Some APIs auto-detect language; others allow specifying a language to improve recognition. Specifying the wrong language can degrade quality.

Spring AI can provide both common options and provider-specific options. With the OpenAI integration, for example, there is a dedicated options class for transcription. How options are built and field names vary by version; use the options type from the starter in use and check the target model's documentation.

Configuration principles:

- Choose a model that supports your application's languages and audio formats.
- Pass only options confirmed to be supported by the provider.
- Use clear defaults for typical tasks.
- Restrict which models and options external clients are allowed to select.
- Never place API keys in source code or committed configuration files.

## 6. Language, Prompts, and Domain Vocabulary

Transcription can use automatic language detection or an explicit language setting. When audio contains multiple languages, proper names, product codes, or technical terms, verify how well the model handles them.

Some APIs allow passing a short prompt as context, such as a list of proper nouns or frequently used terms. This prompt helps the model recognize vocabulary; it is not the expected transcript and should not contain unnecessary confidential data.

An example business context might look like:

```text
Product names: Nova X, Nova Mini
Terms: extended warranty, RMA code, reconciliation
Brand name: Acme
Primary language: English
```

Do not force the transcript to include words from the prompt if those words were not spoken in the audio. The application should treat the prompt as a contextual hint and still evaluate results against the actual audio.

## 7. Reading Transcripts and Metadata

In the simplest form, the application only needs the transcript string:

```java
AudioTranscriptionResponse response = transcriptionModel.call(prompt);
String transcript = response.getResult().getOutput();
```

Some providers also return metadata such as model, detected language, duration, usage, or request ID. Detailed response formats may return segments and timestamps. These fields depend on the endpoint and may not be mapped completely into Spring AI's common abstraction.

If the application needs timestamps or speaker labels, verify that the API actually returns those fields and how Spring AI exposes them. Never fabricate timestamps by evenly dividing transcript length or invent speaker IDs when the provider does not supply them.

Normalize the result into an application-owned DTO, for example:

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

Fields such as `language`, `startSeconds`, `endSeconds`, and `speaker` may be absent. The DTO should represent unknown or missing fields cleanly rather than assuming the provider always returns all of them.

## 8. Transcription, Translation, and Diarization

Three tasks are frequently mentioned together but serve different goals:

| Task | Output | Question to ask |
| --- | --- | --- |
| Transcription | Text in the spoken language. | How accurately was the speech recognized? |
| Translation | Content converted into a target language. | Was the meaning preserved across languages? |
| Speaker diarization | Spoken segments grouped by speaker. | Did the model accurately identify turns and speakers? |

Some providers combine timestamps and speaker labels in a single response; others require a separate endpoint or model. Diarization is not the same as identifying a speaker's real identity. A speaker label like `speaker_1` is merely a distinguishing label within the recording unless a separate authorized identification process is used.

If the application needs to translate a transcript, store the original transcript and the translation in two separate fields to avoid losing source data.

## 9. Handling Long Audio and Segmentation

Providers typically impose limits on file size, duration, format, and processing time. Audio exceeding these limits may need to be split into segments before sending.

When segmenting audio:

- Split on silence or sentence boundaries when possible.
- Keep a short overlap between segments to avoid cutting off words at boundaries.
- Record the original time offset of each segment.
- Preserve ordering and merge only after segments finish.
- Handle single-segment failures without losing the entire job's progress.
- Avoid duplicating sentences in overlap regions; use controlled reconciliation logic.

Do not split files purely by byte count if doing so corrupts the container or codec structure. Use an appropriate audio processing library to determine duration and generate valid segments.

Splitting can lose context across sentences. For long meetings, proper nouns, or multi-turn content, store time metadata and include a post-processing step to check transcript continuity.

## 10. Validating Files Before Sending

Client-declared extensions and MIME types are not enough to verify file contents. Before sending audio to a provider, the application should check:

1. Does the file exist and is it non-empty?
2. Is the size within upload and provider limits?
3. Is the actual format supported?
4. Are the codec, sample rate, and channel count appropriate?
5. Is the duration within task limits?
6. Is the file decodable and not truncated?
7. Is the sender authorized to upload and process this recording?

If format conversion is required, use a controlled audio processing tool and cap CPU time, memory, and output size. Never execute files or scripts attached inside an upload.

## 11. Handling Transcription Errors

Common errors include:

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| File rejected | Unsupported format, codec, size, or duration. | Inspect file contents and provider limits. |
| HTTP 401/403 | Invalid credentials or missing permissions. | Check secrets and model access rights. |
| HTTP 429 | Rate limit or quota exceeded. | Use bounded backoff and control concurrency. |
| Timeout | Long audio, slow provider, or unstable network. | Set appropriate timeouts, segment if needed, and monitor latency. |
| Empty transcript | No speech, volume too low, or model failed to recognize. | Inspect audio, volume levels, and response metadata. |
| Wrong language recognized | Unsupported language or incorrect language setting. | Check model capabilities and language options. |
| Missing timestamps/segments | Not supported by response format or model. | Choose a compatible endpoint or treat the fields as unavailable. |
| Duplicate transcript at boundaries | Overlapping segments merged improperly. | Track offsets and deduplicate overlaps with controlled logic. |

Retry only transient errors such as certain 429s, 5xx responses, or network failures. Do not retry indefinitely on malformed files, invalid credentials, or unsupported models. When splitting audio into multiple segments, track each segment's status so you can resume or retry only the failed segment.

## 12. Validating and Post-Processing Transcripts

A transcript is a probabilistic recognition output, not an infallible record. Quality depends on microphone quality, background noise, regional accents, speaking pace, domain terminology, and the model.

Post-processing may include:

- Normalizing whitespace and punctuation without altering meaning.
- Preserving order codes, product SKUs, and proper names against an approved dictionary.
- Flagging low-confidence segments if the provider supplies confidence scores.
- Letting users edit the transcript before using it in critical workflows.
- Cross-checking critical details against authoritative systems rather than relying solely on speech.

Do not automatically rewrite words in ways that change what the speaker said. If a summary or analysis is needed, keep the original transcript separate from the edited content.

## 13. Testing `TranscriptionService`

Unit tests should mock `AudioTranscriptionModel` to test the service without calling a real provider. Cases to cover include:

- Normal transcript returned.
- Null response or null result.
- Empty output.
- Model throws an exception.
- Empty or oversized input files blocked before calling the model.
- Files whose declared MIME type does not match actual content.
- Unsupported language or options.
- Segmented audio where one part fails.

An illustrative test needs an `AudioTranscriptionResponse` fixture matching the Spring AI version in your project:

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
        // Create an AudioTranscriptionResponse fixture matching the Spring AI version in use.
        // Configure the mock to return the transcript "Hello".
        // Call the service and verify the returned content and model invocation.
    }
}
```

Building the response fixture depends on the builder/constructor in your Spring AI version, so use the actual API in your project. Integration tests can use a short, non-sensitive audio file and a test provider. Never place real credentials in test sources or logs.

Quality evaluation should use a representative set of audio recordings with reference transcripts verified by domain experts. You can measure Word Error Rate (WER), check proper nouns and business codes, and evaluate each language or acoustic condition separately.

## 14. Security and Privacy

Audio may contain voices, personal names, phone numbers, account details, or internal information. Before sending data to a provider, establish the processing basis and verify sender authorization.

Operational principles:

- Authenticate users and verify permissions on the recording.
- Send only the portion of audio needed for the task.
- Use TLS and manage API keys via a secret store or environment variables.
- Bound size, duration, concurrency, and processing time.
- Never write raw audio, Base64 payloads, API keys, or sensitive transcripts to default logs.
- Set retention policies for original files, transcripts, and temporary files; delete on schedule.
- Enforce access control on transcripts and audit read/download actions.
- Review the provider's storage, training, and data-handling policies.

If a transcript is used in decisions affecting customers or employees, provide appropriate review, correction, and appeal mechanisms. Never treat automated recognition as sole evidence for a high-stakes decision.

## 15. Key Takeaways

Spring AI provides `AudioTranscriptionModel` for calling speech-to-text tasks. The application wraps audio in an `AudioTranscriptionPrompt`, sends the request, and reads the transcript from `AudioTranscriptionResponse`. Models/providers may additionally support language selection, context prompts, timestamps, segments, or diarization, which must be verified per endpoint.

Before calling the API, validate the file, format, size, duration, and processing permissions. After receiving the transcript, check content and metadata, handle errors with bounded retries, and keep the original transcript separate during post-processing. Because audio and transcripts may contain sensitive data, manage credentials, access control, logs, and retention carefully.

## Self-Check Questions

1. How does transcription differ from translation in its output objective?
2. What roles do `AudioTranscriptionModel`, `AudioTranscriptionPrompt`, and `AudioTranscriptionResponse` perform?
3. Why should you never accept an arbitrary filesystem path from an HTTP client?
4. What limits should be validated before sending audio to a provider?
5. When are timestamps, segments, or speaker diarization needed, and why should these fields never be guessed?
6. What criteria can be used to evaluate transcript quality?
