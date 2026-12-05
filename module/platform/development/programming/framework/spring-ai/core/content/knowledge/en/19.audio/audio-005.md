# Converting Text to Speech with the Speech API

A Spring Boot application can generate content with an LLM and then read that content aloud so users can listen on the web or on mobile devices. Spring AI provides a common Text-to-Speech (TTS) API for converting text into audio data. With the OpenAI Speech API, applications can select the model, voice, file format, speed, and speaking style instructions; they can also stream audio so listeners start hearing playback sooner before the entire file finishes generating.

In Spring AI 2.1, the common APIs are `TextToSpeechModel`, `StreamingTextToSpeechModel`, `TextToSpeechPrompt`, and `TextToSpeechResponse`. Older OpenAI-package classes such as `SpeechModel`, `SpeechPrompt`, and `SpeechResponse` have been removed. When writing new applications, depend on the common TTS interfaces unless provider-specific features are required.

## 1. What Is Text-to-Speech?

Text-to-Speech converts a text string into a synthesized audio signal. For example, an application can read order notifications, user guides, lesson content, or AI assistant replies aloud.

Basic flow:

```text
Input text
      |
      v
Validate content, length, and usage permissions
      |
      v
TextToSpeechPrompt + options
      |
      v
TextToSpeechModel / Speech API
      |
      v
Audio bytes + metadata
      |
      v
Return file or stream to client
```

TTS differs from Speech-to-Text (STT): STT takes audio and produces text; TTS takes text and produces audio. TTS also differs from chat model audio input, where the model listens to or analyzes recorded audio content.

Components in Spring AI:

| Component | Role |
|---|---|
| `TextToSpeechModel` | Calls TTS synchronously and returns the audio result |
| `StreamingTextToSpeechModel` | Emits the audio result in chunks |
| `TextToSpeechPrompt` | Wraps text along with TTS options |
| `TextToSpeechOptions` | Interface for options portable across providers |
| `TextToSpeechResponse` | Holds the audio result and metadata |
| `Speech` | Represents an audio result item in the common API response |

## 2. Adding Dependencies and Configuring the OpenAI Speech API

With Spring Boot, add Spring AI's OpenAI starter. Use the Spring AI BOM to keep module versions aligned.

Maven:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
```

Gradle:

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
}
```

The controller example below uses Jakarta Bean Validation (`@Valid`, `@NotBlank`, `@Size`). If your application does not already include a validation provider, add `spring-boot-starter-validation` to your dependencies.

Provide the API key via an environment variable; never commit keys to Git. Example `application.yml`:

```yaml
spring:
  ai:
    model:
      audio:
        speech: openai
    openai:
      audio:
        speech:
          api-key: ${OPENAI_API_KEY}
          model: gpt-4o-mini-tts
          voice: nova
          response-format: mp3
          speed: 1.0
          instructions: "Speak clearly, warmly, at a moderate pace."
```

`spring.ai.model.audio.speech` selects the auto-configured provider. For OpenAI, the configuration property group is `spring.ai.openai.audio.speech`. You can use the shared connection property `spring.ai.openai.api-key`; when set, the dedicated `spring.ai.openai.audio.speech.api-key` property takes precedence for TTS. This is useful when TTS and the chat model need different projects or credentials.

Notable properties:

| Property | Meaning | Default according to Spring AI 2.1 OpenAI TTS docs |
|---|---|---|
| `spring.ai.model.audio.speech` | Selects TTS auto-configuration | `openai` |
| `spring.ai.openai.audio.speech.model` | Speech synthesis model | `gpt-4o-mini-tts` |
| `spring.ai.openai.audio.speech.voice` | Speaking voice | `alloy` |
| `spring.ai.openai.audio.speech.response-format` | Audio format | `mp3` |
| `spring.ai.openai.audio.speech.speed` | Speaking speed | `1.0` |
| `spring.ai.openai.audio.speech.instructions` | Instructions on vocal delivery | None |
| `spring.ai.openai.audio.speech.api-key` | Dedicated API key for TTS | None |
| `spring.ai.openai.audio.speech.base-url` | Dedicated endpoint for TTS | Default OpenAI endpoint |

Other connection properties such as `organization-id`, `project-id`, timeouts, and retries can be configured as needed. Check the documentation for the exact Spring AI version you are using, as property names and model lists may change across releases.

## 3. Choosing Model, Voice, Format, and Speed

### 3.1. TTS Models

Spring AI 2.1 OpenAI TTS documentation lists the following models:

| Model | Documented characteristics |
|---|---|
| `gpt-4o-mini-tts` | Default, optimized for speed and cost; supports speaking instructions |
| `gpt-4o-tts` | Oriented toward higher quality |
| `tts-1` | Legacy model, optimized for speed |
| `tts-1-hd` | Legacy model, optimized for quality |

Availability and access permissions depend on the API, account, and time. Do not pick a model based solely on its name; test Vietnamese pronunciation quality, latency, cost, and text limits against your application's actual data.

### 3.2. Voice

OpenAI documentation lists voices such as `alloy`, `echo`, `fable`, `onyx`, `nova`, and `shimmer` for the corresponding models. Pronunciation, tone, and language quality can vary by model and voice. Test a sample set containing Vietnamese diacritics, proper names, monetary amounts, dates, and domain terms before choosing a default voice.

Preset voices do not guarantee every Vietnamese word will be pronounced as desired. For critical content, listen to samples, normalize how numbers and abbreviations are written, or replace certain words with easier-to-read spellings.

### 3.3. Audio Format

In Spring AI documentation, the OpenAI Speech API supports `mp3`, `opus`, `aac`, `flac`, `wav`, and `pcm` formats.

| Format | When to consider |
|---|---|
| MP3 | Widely supported, easy to distribute across browsers and devices |
| WAV | Suitable when headered PCM and post-processing are needed |
| PCM | Used in audio pipelines needing raw samples; the application must know sample format and sample rate |
| Opus | High compression efficiency in environments supporting the codec |
| AAC | Suitable for certain media playback ecosystems |
| FLAC | Lossless compressed audio, typically larger than MP3 |

The chosen format must match the MIME type returned to the client. For example, MP3 typically uses `audio/mpeg`, WAV uses `audio/wav`, and FLAC uses `audio/flac`. For raw PCM, advertise the exact sample rate, bit depth, and channels per provider specifications; never label PCM data as `audio/mpeg`.

### 3.4. Speed and Instructions

According to Spring AI's OpenAI TTS documentation, `speed` ranges from `0.25` (slowest) to `4.0` (fastest), with a default of `1.0`. Avoid setting speed too high for instructional or educational content, as listeners may struggle to follow along.

`instructions` describes delivery style such as friendly, formal, cheerful, slow, or with natural pauses. This property is supported by models like `gpt-4o-mini-tts`; legacy models `tts-1` and `tts-1-hd` ignore this instruction. It controls vocal delivery, not a mechanism for altering the text content.

## 4. Calling TTS via the Common Interface

When using auto-configuration, Spring AI provides a `TextToSpeechModel` bean. Injecting this interface reduces provider coupling in your service:

```java
import org.springframework.ai.audio.tts.TextToSpeechModel;
import org.springframework.stereotype.Service;

@Service
public class NarrationService {

    private final TextToSpeechModel textToSpeechModel;

    public NarrationService(TextToSpeechModel textToSpeechModel) {
        this.textToSpeechModel = textToSpeechModel;
    }

    public byte[] narrate(String text) {
        return textToSpeechModel.call(text);
    }
}
```

`call(String)` uses the model's default options and returns `byte[]`. This is ideal when the application has already configured model, voice, format, and speed in `application.yml`.

If you need to read metadata or pass per-request options, create a `TextToSpeechPrompt`:

```java
import org.springframework.ai.audio.tts.TextToSpeechModel;
import org.springframework.ai.audio.tts.TextToSpeechPrompt;
import org.springframework.ai.audio.tts.TextToSpeechResponse;
import org.springframework.ai.openai.OpenAiAudioSpeechOptions;
import org.springframework.ai.openai.api.OpenAiAudioApi;
import org.springframework.stereotype.Service;

@Service
public class ConfigurableNarrationService {

    private final TextToSpeechModel textToSpeechModel;

    public ConfigurableNarrationService(TextToSpeechModel textToSpeechModel) {
        this.textToSpeechModel = textToSpeechModel;
    }

    public TextToSpeechResponse narrate(String text) {
        var options = OpenAiAudioSpeechOptions.builder()
                .model("gpt-4o-mini-tts")
                .voice(OpenAiAudioApi.SpeechRequest.Voice.NOVA)
                .responseFormat(OpenAiAudioApi.SpeechRequest.AudioResponseFormat.MP3)
                .speed(1.0)
                .instructions("Friendly, clear voice with natural pauses.")
                .build();

        var prompt = new TextToSpeechPrompt(text, options);
        return textToSpeechModel.call(prompt);
    }
}
```

`OpenAiAudioSpeechOptions` implements `TextToSpeechOptions` and adds OpenAI-specific fields. This example depends on OpenAI options even though the service injects the common interface. If you want to switch providers without code changes, stick to common options and configure the provider in the runtime environment.

Extracting audio data from the response:

```java
TextToSpeechResponse response = textToSpeechModel.call(prompt);
byte[] audioBytes = response.getResult().getOutput();
var metadata = response.getMetadata();
```

`metadata` can vary across providers. Do not assume every implementation returns identical fields for request ID, rate limits, or usage. Inspect the concrete metadata type when provider-specific features are needed.

## 5. Creating a REST API Returning an Audio File

A TTS endpoint can accept text via POST and return an MP3 file. Using POST avoids placing long text or sensitive content in query strings, which can appear in access logs, browser history, and proxy logs.

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

import org.springframework.ai.audio.tts.TextToSpeechModel;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/tts")
public class TextToSpeechController {

    private final TextToSpeechModel textToSpeechModel;

    public TextToSpeechController(TextToSpeechModel textToSpeechModel) {
        this.textToSpeechModel = textToSpeechModel;
    }

    @PostMapping(value = "/synthesize", produces = "audio/mpeg")
    public ResponseEntity<byte[]> synthesize(
            @Valid @RequestBody SynthesisRequest request) {

        byte[] audio = textToSpeechModel.call(request.text());

        return ResponseEntity.ok()
                .contentType(MediaType.parseMediaType("audio/mpeg"))
                .header(HttpHeaders.CONTENT_DISPOSITION,
                        "attachment; filename=\"narration.mp3\"")
                .header(HttpHeaders.CACHE_CONTROL, "no-store")
                .body(audio);
    }

    public record SynthesisRequest(
            @NotBlank
            @Size(max = 8_000)
            String text) {
    }
}
```

The 8,000-character limit is only an application-layer example, not an official provider limit. Set thresholds according to model limits, token/cost budget, timeouts, and intended use. If the output format can vary per request, the controller must determine the matching MIME type instead of always returning `audio/mpeg`.

To let browsers play directly rather than downloading, use `Content-Disposition: inline` and return the proper `Content-Type`. Verify codec support on target browsers and devices.

## 6. Streaming Audio with `Flux`

For long text or applications needing early playback, use `StreamingTextToSpeechModel`. `TextToSpeechModel` also extends the streaming interface, so the common TTS bean can call `.stream(...)`:

```java
import reactor.core.publisher.Flux;
import org.springframework.ai.audio.tts.TextToSpeechModel;
import org.springframework.stereotype.Service;

@Service
public class StreamingNarrationService {

    private final TextToSpeechModel textToSpeechModel;

    public StreamingNarrationService(TextToSpeechModel textToSpeechModel) {
        this.textToSpeechModel = textToSpeechModel;
    }

    public Flux<byte[]> stream(String text) {
        return textToSpeechModel.stream(text);
    }
}
```

If you need per-request options and metadata for each response chunk:

```java
import reactor.core.publisher.Flux;
import org.springframework.ai.audio.tts.TextToSpeechPrompt;
import org.springframework.ai.audio.tts.TextToSpeechResponse;
import org.springframework.ai.audio.tts.TextToSpeechOptions;

TextToSpeechOptions options = textToSpeechModel.getOptions();
TextToSpeechPrompt prompt = new TextToSpeechPrompt(text, options);
Flux<TextToSpeechResponse> responseStream = textToSpeechModel.stream(prompt);
```

In the second example, `textToSpeechModel` is injected into the service. `getOptions()` retrieves the provider's current configuration; you can build a provider-appropriate `TextToSpeechOptions` implementation if customization is required. Metadata in each response may vary across providers.

### 6.1. Streaming REST Endpoint

With Spring WebFlux, a controller can return `Flux<byte[]>` so the framework writes each chunk to the response:

```java
import reactor.core.publisher.Flux;
import org.springframework.ai.audio.tts.TextToSpeechModel;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/tts")
public class StreamingTtsController {

    private final TextToSpeechModel textToSpeechModel;

    public StreamingTtsController(TextToSpeechModel textToSpeechModel) {
        this.textToSpeechModel = textToSpeechModel;
    }

    @PostMapping(value = "/stream", produces = "audio/mpeg")
    public Flux<byte[]> stream(@RequestBody SynthesisRequest request) {
        return textToSpeechModel.stream(request.text());
    }

    public record SynthesisRequest(String text) {
    }
}
```

This snippet illustrates an MP3 endpoint and assumes the application runs on WebFlux. If the application uses Spring MVC, verify the corresponding reactive streaming mechanism or use WebFlux for this endpoint. For formats that vary per request, you can return `application/octet-stream` and communicate the format via a custom header, though the client must know the codec to play it properly.

The OpenAI implementation streams audio using chunked transfer encoding. Each `byte[]` chunk from `OpenAiAudioSpeechModel` has a maximum size of about 8 KB per the internal read buffer; chunks may be smaller. Chunks are sequential slices of a single stream, not standalone MP3 files. The client must concatenate bytes in order or feed the stream to an audio pipeline capable of handling continuous streams.

### 6.2. Backpressure and Stream Cancellation

Reactive streams allow downstream consumers to regulate how much data they request. When a client disconnects or cancels the subscription, the application should allow the stream to cancel to release connections and resources.

Spring AI documentation notes that OpenAI TTS streaming holds a thread for the duration of the response; the implementation uses a dedicated `boundedElastic` scheduler to avoid starving shared schedulers. Therefore, cap concurrent streams, set timeouts, monitor playback duration, and test mid-stream client disconnects. Do not buffer the entire `Flux<byte[]>` in RAM when the goal is streaming playback or streaming file writes.

## 7. Preparing Text Before Synthesis

Audio quality depends on both the model and how text is written. Helpful preprocessing steps include:

- Normalize whitespace, line breaks, and special characters.
- Spell out units, dates, monetary amounts, and identifiers if automatic reading is ambiguous.
- Expand important abbreviations or use tested phonetic spellings.
- Split long content by sentence or paragraph, preserving order when concatenating audio.
- Keep punctuation so the model receives natural pause cues.
- Strip HTML, markdown syntax, or control data that should not be read aloud.
- Never include confidential data or unauthorized content in requests.

Do not split text at arbitrary positions purely by character count. Cutting mid-word or mid-sentence can produce unnatural pronunciation. For long content, split by sentence/paragraph, bound concurrent segments, and assemble results in strict order. Check input limits in the model documentation rather than hard-coding one limit across all providers.

For Vietnamese, test cases with diacritics, proper names, phone numbers, order codes, currency symbols, abbreviations, and mixed English words. If the model mispronounces a critical term, apply a pronunciation dictionary or controlled substitution layer before sending. Keep the original text for display alongside the spoken content.

## 8. Switching Providers Without Changing Business Logic

Spring AI offers a common TTS API across multiple providers. The 2.1 documentation lists OpenAI, ElevenLabs, Google GenAI, and Qxotic jinfer (community/local). If a service only injects `TextToSpeechModel` and uses common options, you can switch providers via configuration without altering most business logic.

Example configuration using Spring Profiles:

```yaml
# application-openai.yml
spring:
  ai:
    model:
      audio:
        speech: openai
    openai:
      audio:
        speech:
          api-key: ${OPENAI_API_KEY}
          model: gpt-4o-mini-tts
          voice: nova
          response-format: mp3
```

```yaml
# application-google.yml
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
```

Activate a profile via `SPRING_PROFILES_ACTIVE=openai` or `SPRING_PROFILES_ACTIVE=google`. Property names differ per provider; for example, Google uses `spring.ai.google.genai.tts` with its own voice names and style prompts. Do not copy OpenAI fields such as `speed` or `instructions` to another provider unless that provider supports them.

### 8.1. Portable Options vs. Provider-Specific Options

Prefer the `TextToSpeechOptions` interface when portability across providers matters. When provider-specific features such as OpenAI's voice, speed, or instructions are required, use `OpenAiAudioSpeechOptions`. Using provider-specific options increases coupling and requires separate configuration branches if changing services.

If multiple `TextToSpeechModel` beans are registered simultaneously, injection by type becomes ambiguous. Use `@Qualifier` or an application-managed registry; never select a provider by class name from user input. Provider selection must come from trusted configuration and backend policy.

## 9. Returning Audio and Storing Files

When generating audio for download, bytes can be stored in object storage or a file store. Use server-generated filenames; never use client-supplied filenames directly. Store metadata such as:

- Content or request ID.
- Provider, model, voice, and format.
- Input text version or content hash.
- Creation timestamp and synthesis status.
- File size and MIME type.
- Expiration or deletion policy.

If caching audio to reduce cost, the cache key must include normalized content, model, voice, format, speed, instructions, and provider. The same text with a different voice or speed produces different audio. Never cache sensitive content in a pool shared across users or tenants.

For audio returned over HTTP, set accurate `Content-Type`, `Content-Disposition`, caching policy, and access controls. If audio contains private information, consider `Cache-Control: no-store`; if content is public and cacheable, set an explicit expiration window.

## 10. Security, Privacy, and Voice Usage Rights

TTS can synthesize user-entered text or LLM-generated output. Spoken content may still contain personal data, trade secrets, or harmful material. Before calling a provider:

1. Authenticate users and check authorization to use the TTS feature.
2. Cap text length, request rate, and cost per user/tenant.
3. Never place API keys in request bodies or logs.
4. Review sensitive data before sending it to an external provider.
5. Do not retain audio longer than required by business needs.
6. Never write raw audio or sensitive text to default logs.
7. Use voices in compliance with the provider's terms and usage rights.

If a provider offers voice cloning or custom voices, use voice samples only with explicit permission and after completing the service's verification/consent process. Never use TTS to impersonate an individual, fabricate speech to make listeners believe that person spoke it, or conceal that audio is synthesized. Where confusion is possible, clearly disclose that the audio is AI-generated.

## 11. Error Handling and Service Limits

| Error/situation | Possible Cause | Resolution |
|---|---|---|
| 401 Unauthorized | Missing, invalid, or revoked API key | Check runtime secrets and account permissions; do not retry indefinitely |
| 403 Forbidden | Project/model not authorized | Check model permissions, project settings, and provider policies |
| 400 Bad Request | Invalid text, voice, model, or options | Validate request and parameters against the selected model |
| 429 Rate limit | Exceeded RPM, concurrency, or quota | Rate-limit in the application, queue, and use bounded backoff |
| 5xx/timeout | Temporary provider or network failure | Retry with bounds if safe; set timeouts and circuit breakers |
| Empty or unplayable output | Format/MIME mismatch or truncated audio data | Inspect response bytes, format, and HTTP headers |
| Mispronunciation | Difficult abbreviations, numbers, or proper nouns | Normalize text, try another voice/model, and evaluate with human listeners |
| Interrupted stream | Client disconnect, timeout, or provider closed connection | Handle cancellation, log status, and allow clients to re-request when appropriate |

Do not retry parameter or authorization errors with the same request. For transient errors, use a small retry limit, exponential backoff, and jitter; honor `Retry-After` if sent by the provider. If a client has already received partial audio and the stream fails, replaying from the start by default would duplicate playback; design resume support or re-generate the full file depending on the use case.

## 12. Testing TTS Quality

Unit tests should verify application logic without calling live APIs. Mock `TextToSpeechModel` to verify the expected text is sent, response bytes are returned with the proper MIME type, and errors map to controlled HTTP statuses.

Checks to include:

- Empty or oversized text is rejected before calling the model.
- Properly normalized text is passed to `TextToSpeechModel`.
- MP3 responses are returned with `audio/mpeg` and WAV with `audio/wav`.
- Provider exceptions are mapped safely without exposing stack traces to clients.
- Streams are cancelled when clients disconnect.
- Concurrent requests stay within configured resource limits.
- Secrets and sensitive content never appear in logs.

Voice quality testing requires human listening or evaluation. Build a representative text suite including Vietnamese diacritics, proper names, numbers, dates, abbreviations, long sentences, punctuation, and business terms. Evaluate:

- Accurate and intelligible pronunciation.
- Natural pacing and pauses.
- Appropriate speed and volume.
- No skipped or repeated sentences.
- Consistent quality across synthesis runs.
- Time to first chunk and total completion time.

TTS output can vary by model, voice, and time. Record the model/voice/options alongside input text for comparison. Do not merely assert that the API returns HTTP 200; a file can be technically valid yet sound unacceptable.

## 13. Example Application: Reading Order Notifications

A store wants to offer a "Listen to notification" button for customers. The backend verifies the customer is authorized to view the order, builds text from verified state, and then calls TTS:

```java
public String buildOrderMessage(Order order) {
    return "Order " + order.getCode()
            + " has been confirmed. Expected delivery date is "
            + order.getExpectedDeliveryDate() + ".";
}

public byte[] createOrderAudio(Order order) {
    String message = buildOrderMessage(order);
    return textToSpeechModel.call(message);
}
```

This illustrative snippet assumes `Order` was loaded from the repository after an ownership check. Never accept an `orderCode` and fetch data while bypassing authorization. If the delivery date is not yet confirmed, do not generate a definitive statement; adjust the text to indicate no estimated date is available yet.

## 14. Production Readiness Checklist

- [ ] Added the right starter and managed versions via the Spring AI BOM.
- [ ] Used `TextToSpeechModel` and `TextToSpeechPrompt` from the common API.
- [ ] Configured appropriate provider, model, voice, format, and speed.
- [ ] Stored API keys in a secret manager or environment variables.
- [ ] Verified MIME type and codec match the returned audio bytes.
- [ ] Bounded text length, request rates, and concurrency.
- [ ] Tested pronunciation for Vietnamese, numbers, proper names, and terminology.
- [ ] Decided between full response and streaming based on user experience.
- [ ] Handled timeouts, rate limits, retries, and client cancellation.
- [ ] Configured appropriate caching, retention, and audio deletion.
- [ ] Protected input text, audio output, and logs.
- [ ] Verified voice usage rights and consent if using custom voices.
- [ ] Tested actual listening quality rather than checking HTTP status alone.
- [ ] Monitored latency, cost, errors, and stream cancellation rates.

## References

- [Spring AI Reference – Text-to-Speech API](https://docs.spring.io/spring-ai/reference/api/audio/speech.html)
- [Spring AI Reference – OpenAI Text-to-Speech](https://docs.spring.io/spring-ai/reference/api/audio/speech/openai-speech.html)
- [Spring AI Reference – Google GenAI Text-to-Speech](https://docs.spring.io/spring-ai/reference/api/audio/speech/google-genai-speech.html)
- [Spring AI Upgrade Notes – Text-to-Speech API migration](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

## Conclusion

Spring AI 2.1 provides a common TTS API to convert text into audio via `TextToSpeechModel`, using `TextToSpeechPrompt` when options are needed and `StreamingTextToSpeechModel` for chunked streaming. The OpenAI Speech API allows choosing model, voice, format, speed, and instructions, configured under `spring.ai.openai.audio.speech`. Validate and bound input text, return matching MIME types, manage streams and resources, protect data and voice usage rights, and evaluate audio quality with real sample sentences before deployment.
