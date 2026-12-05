# Language Options, Output Formats, and Metadata When Supported

When converting speech to text, applications typically need to control three aspects: the audio's language, the format of the returned transcript, and accompanying metadata. A request that only needs text can use a simple format; a captioning application needs timestamps; a meeting-minutes system may need segments and speaker labels.

Spring AI provides the common `TranscriptionModel`, `AudioTranscriptionPrompt`, and `AudioTranscriptionResponse` APIs for integrating transcription services. However, supported languages, response formats, and detailed metadata depend on the chosen provider and model. The common API unifies how calls are made and results are read; it does not make every provider expose the exact same option set.

This lesson shows how to pass language options, context prompts, response formats, and timestamps; how to read metadata when returned by the provider; and how to distinguish common options from provider-specific extensions in OpenAI and Google GenAI.

After this lesson, you will be able to:

- Create an `AudioTranscriptionPrompt` with `AudioTranscriptionOptions`.
- Choose language codes matching the provider's conventions.
- Use prompts to supply vocabulary, proper names, and transcription instructions.
- Select text, JSON, SRT, VTT, or segmented formats when supported.
- Request sentence/segment-level or word-level timestamps when allowed by the model.
- Read transcripts and metadata from `AudioTranscriptionResponse`.
- Handle empty, missing, or provider-varying metadata fields.
- Test transcript quality and protect audio data.

## 1. Three Layers of Information in a Transcription Request

Before configuring options, distinguish three concepts:

| Component | Question answered | Examples |
|---|---|---|
| Language option | What language is spoken in the input audio? | `vi`, `en`, `vi-VN`, `en-US`. |
| Response format | In what representation does the application want the transcript? | Plain text, JSON, SRT/VTT subtitles, or timestamped data. |
| Response metadata | What additional information did the provider return about the transcription process? | Detected language, duration, usage, segments, word timestamps, and speakers. |

The language option is typically a hint about the **source language of the audio**. It does not implicitly mean translating speech into another language. If the speaker uses Vietnamese and the application wants a Vietnamese transcript, provide the Vietnamese language code if the model/provider supports it. If translation is needed, use documented translation capabilities or add a separate translation step after transcription.

The response format defines how the result is represented. It does not alter the nature of the input audio data. Metadata is supplementary information the provider may return; not every format or model provides full metadata.

## 2. Spring AI's Common API

Spring AI provides the `TranscriptionModel` interface to convert an audio `Resource` into a transcription result:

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

Key components:

- `TranscriptionModel`: abstraction for calling a speech-to-text model.
- `AudioTranscriptionOptions`: common transcription options interface.
- `AudioTranscriptionPrompt`: packages the audio resource and options for a request.
- `AudioTranscriptionResponse`: contains one or more results along with response metadata.
- `AudioTranscription`: a single transcript result, containing output and result-level metadata.

When only the transcript string is needed, `transcribe(resource, options)` is a concise convenience helper. When timestamps, usage, model metadata, or provider-specific details are needed, call `call(prompt)` and retain the full `AudioTranscriptionResponse`.

The common API reduces provider coupling in your service. Advanced options such as `responseFormat`, `timestampGranularities`, or diarization may live in provider-specific options classes. Verify model capabilities before using them.

## 3. Selecting the Input Language

Language codes must follow the provider's convention:

| Provider | Convention in current documentation | Vietnamese example | Meaning |
|---|---|---|---|
| OpenAI transcription | ISO-639-1 | `vi` | Two-letter code indicating source language. |
| Google GenAI transcription | BCP-47 | `vi-VN` | Language code that may include region/variant. |

Do not pass the exact same string to every provider and assume they interpret it identically. For example, `vi` matches OpenAI's transcription documentation; Google GenAI uses BCP-47 hints such as `vi-VN`.

### 3.1. When Should You Specify a Language?

Specify it when the application knows the audio language beforehand, such as:

- The user selects a language in the UI.
- Audio is recorded from a single-language workflow.
- Call metadata specifies the locale.
- The system processes per-language queues.

If the language is unknown, let the model auto-detect when supported. Never send an incorrect language code just to populate the field; a wrong hint can degrade accuracy or distort word interpretation.

### 3.2. Language and Region Are Not the Same

`vi` denotes the Vietnamese language; `vi-VN` denotes the Vietnamese variant in Vietnam. For languages with regional or orthographic differences, a region code can help if supported by the provider. However, a region code does not guarantee the model will recognize every regional accent or proper noun.

For mixed-language audio, verify whether the model supports multilingual input or code-switching. A single `language` field may only serve as a hint for the primary language.

## 4. Using Prompts to Guide Transcription

In addition to a language code, some providers let you pass a text prompt to hint style or supply domain vocabulary.

Example prompt for a Vietnamese interview:

~~~text
Transcribe verbatim in Vietnamese.
Keep personal names, company names, and technical terms intact.
Product names to watch for: Spring AI, ChatClient, TranscriptionModel.
Do not summarize and do not add content that cannot be heard.
~~~

A prompt can help the model:

- Recognize proper names, brands, or uncommon terminology.
- Maintain consistent spelling for technical terms.
- Follow a transcription style such as verbatim or lightly edited if supported by the model.
- Continue from a preceding audio segment when splitting audio into parts.

A prompt is a hint to the model, not a strict dictionary or guarantee of accuracy. For critical data, post-check proper names, numbers, product codes, and negations.

Write the prompt in a language matching the audio. OpenAI's documentation recommends matching the prompt language to the audio language. Do not stuff anticipated conversation content into the prompt, as this can bias the model into hallucinating words that were not actually spoken.

## 5. Choosing a Response Format for Your Use Case

The output format determines how the application consumes the transcript. For OpenAI transcription, current Spring AI documentation lists `json`, `text`, `srt`, `verbose_json`, `vtt`, and `diarized_json`. However, accepted formats depend on the model: `gpt-4o-transcribe` and `gpt-4o-mini-transcribe` currently only support `json`; `gpt-4o-transcribe-diarize` supports `json`, `text`, and `diarized_json`, where `diarized_json` is required to receive speaker annotations.

| Format | Typical content | Use cases |
|---|---|---|
| `text` | Plain-text transcript. | Displaying content, search, or feeding downstream NLP steps. |
| `json` | Simple JSON containing the transcript per the API contract. | Integrating with systems expecting a basic JSON payload. |
| `srt` | Numbered subtitle cues with timestamps. | Generating subtitles for video or media players. |
| `vtt` | WebVTT subtitles with timestamps. | Web video/audio playback. |
| `verbose_json` | Transcript with metadata and segments; may include word timestamps. | Editing, syncing transcripts with audio, and timing analysis. |
| `diarized_json` | Segmented transcript with speaker information. | Interview transcripts, meetings, or multi-speaker conversations. |

Not every model supports every format. Before choosing, check the model ID, API endpoint, and provider version. Just because a format is listed for one model does not mean it works with another.

### 5.1. Checking Compatibility by OpenAI Model

The matrix below summarizes key limitations noted in current OpenAI API documentation:

| Model | Notable formats | Limitations to remember |
|---|---|---|
| `whisper-1` | `json`, `text`, `srt`, `verbose_json`, `vtt` | Suitable for common transcript and timestamp formats. |
| `gpt-4o-transcribe` | `json` | Do not pick `verbose_json` or `vtt` just because the API enumerates them. |
| `gpt-4o-mini-transcribe` | `json` | Same format limitations as `gpt-4o-transcribe`. |
| `gpt-4o-transcribe-diarize` | `json`, `text`, `diarized_json` | Requires `diarized_json` for speaker annotations; prompts and timestamp granularities are not supported for this model. |

Models and provider capabilities can change. Check the API reference for your deployed model before releasing configuration changes.

### 5.2. Choosing `text` When Only Content Is Needed

If the UI only displays the transcript or the application passes the text to a downstream classification step, `text` is usually the simplest choice. It reduces parsing effort, though it does not provide rich timestamp structures.

### 5.3. Choosing SRT or VTT for Subtitles

SRT and VTT contain subtitle cues with start/end timestamps. They fit media players or video-processing pipelines. Do not fabricate timestamps by evenly dividing transcript length; use the timestamps returned by the provider.

SRT and VTT are not JSON. If the application needs to parse them into objects, use a parser designed for subtitle formats.

### 5.4. Choosing `verbose_json` When Metadata Is Needed

`verbose_json` is useful when you additionally need audio duration, detected language, usage, segments, or word-level timestamps. With OpenAI, timestamp granularities can only be used when the response format is `verbose_json`.

You can request:

- `segment`: segment-level timestamps.
- `word`: word-level timestamps.
- Both if the application needs both granularities simultaneously.

OpenAI documentation notes that segment-level timestamps do not add latency, whereas word-level timestamps may increase latency. Only request the granularity your application actually uses.

### 5.5. Choosing `diarized_json` When Speaker Differentiation Is Needed

Diarization splits the transcript into segments attributed to speakers. OpenAI's `diarized_json` requires the `gpt-4o-transcribe-diarize` model. The output can contain per-segment speaker attribution.

Some configurations let you supply known speaker names alongside corresponding audio references. OpenAI documentation caps this option at up to four speaker references; names and references are paired by position. Audio references may be represented as data URLs, so control size, access rights, and retention.

Diarization is a model prediction. Never treat speaker labels as proof of identity. For legal, medical, or critical business minutes, include an explicit speaker verification step.

## 6. Configuring OpenAI Transcription

In current Spring AI, OpenAI transcription auto-configuration is selected via the top-level property `spring.ai.model.audio.transcription`. Provider options live under `spring.ai.openai.audio.transcription`.

Example `application.yml`:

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
            Transcribe verbatim in Vietnamese.
            Preserve proper nouns and technical terms accurately.
          response-format: verbose_json
          timestamp-granularities:
            - segment
            - word
          temperature: 0
~~~

This example illustrates OpenAI transcription configuration. Property names, defaults, and supported models may vary across Spring AI versions. Cross-check the documentation for the exact BOM version in your project.

Notable properties:

| Property | Meaning |
|---|---|
| `spring.ai.model.audio.transcription` | Selects the auto-configured transcription provider, e.g., `openai`. |
| `spring.ai.openai.audio.transcription.model` | Transcription model. |
| `spring.ai.openai.audio.transcription.language` | Source language code in ISO-639-1. |
| `spring.ai.openai.audio.transcription.prompt` | Prompt guiding transcription. |
| `spring.ai.openai.audio.transcription.response-format` | Transcript format. |
| `spring.ai.openai.audio.transcription.timestamp-granularities` | Timestamp levels; requires `verbose_json`. |
| `spring.ai.openai.audio.transcription.temperature` | Sampling parameter if supported by the model. |

Retrieve credentials from environment variables or a secret manager. Never commit API keys to the repository or send credentials to clients.

### 6.1. Overriding Options at Runtime

When each request requires a different language or format, pass options directly into `AudioTranscriptionPrompt`:

~~~java
OpenAiAudioTranscriptionOptions options =
    OpenAiAudioTranscriptionOptions.builder()
        .model("whisper-1")
        .language("vi")
        .prompt("""
            Transcribe verbatim in Vietnamese.
            Preserve personal names and product names.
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

`AudioResponseFormat` and `TimestampGranularity` belong to the OpenAI Java SDK used by Spring AI. If your project's dependency version has a different builder API, use the types provided in that version. `timestampGranularities` only applies to `verbose_json`.

Runtime options allow changing format or language per request without changing application-wide configuration. However, never let clients pass arbitrary model IDs, response formats, or speaker references unless the backend validates them against an allowlist.

## 7. Configuring Google GenAI Transcription

Google GenAI uses different configuration from OpenAI. Current Spring AI documentation uses BCP-47 language codes and the `response-mime-type` property to describe the response MIME type, e.g., `text/plain`.

Example:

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
            Transcribe Vietnamese content verbatim.
            Preserve proper nouns and domain terminology.
          response-mime-type: text/plain
~~~

Google GenAI supports transcription configuration with either Gemini Developer API or Vertex AI. Connection and authentication configuration differ, but transcription options can live under the same `spring.ai.google.genai.transcription` prefix.

Options listed in current documentation:

| Property | Role |
|---|---|
| `model` | Selects the transcription model. |
| `language` | Audio language hint in BCP-47, e.g., `vi-VN`. |
| `prompt` | Transcription instructions, vocabulary, or desired format. |
| `temperature` | Adjusts sampling if supported by the model. |
| `top-p`, `top-k` | Adjusts sampling behavior. |
| `candidate-count` | Number of transcription candidates if supported by the model. |
| `max-output-tokens` | Caps output tokens. |
| `response-mime-type` | Response MIME type, e.g., `text/plain`. |
| `seed` | Sampling seed if supported by the model. |

Do not replace Google's `response-mime-type` with OpenAI's `response-format`. They are two distinct configuration contracts. Google GenAI does not automatically offer SRT, VTT, or `diarized_json` formats just because OpenAI supports them.

Current documentation mentions `gemini-3.5-transcribe` for regular file transcription and `gemini-3.5-transcribe-live` for real-time speech-to-text via the Gemini Live API. Model IDs and capabilities may change; check the list of available models at deployment time.

## 8. Reading Transcripts and Metadata from the Response

The common API returns the transcript through `AudioTranscriptionResponse`:

~~~java
AudioTranscriptionResponse response = transcriptionModel.call(prompt);

AudioTranscription result = response.getResult();
String transcript = result.getOutput();

AudioTranscriptionResponseMetadata responseMetadata =
    response.getMetadata();
~~~

The two metadata locations have different scopes:

- `response.getMetadata()`: response-level metadata describing the entire call.
- `response.getResult().getMetadata()`: metadata attached to a specific transcript result.

For applications that only need content, `response.getResult().getOutput()` is the primary text. If metadata is required, do not use the `transcribe(...)` convenience method that returns only a `String`, as it discards the response structure.

Metadata may be absent or only supported by certain providers/formats. Check for null and verify metadata types before accessing specific fields.

## 9. OpenAI Metadata with `verbose_json` or `diarized_json`

For OpenAI, Spring AI provides `OpenAiAudioTranscriptionResponseMetadata`. According to current documentation, this metadata exposes:

| Getter | Content | Condition |
|---|---|---|
| `getDuration()` | Audio duration in seconds. | Only when returned by the API. |
| `getLanguage()` | Detected input language. | Only when returned by the API. |
| `getUsage()` | Usage object using OpenAI SDK types. | Only when returned by the API. |
| `getSegments()` | List of transcript segments. | Present with metadata-rich formats; element type depends on format. |
| `getWords()` | List of timestamped words. | Populated only when `verbose_json` requests word-level timestamps. |

The `duration`, `usage`, `segments`, and `words` fields are only returned by OpenAI for `verbose_json` and `diarized_json`; for other formats, accessors may return `null` or empty lists. With `diarized_json`, the API does not return duration according to current documentation.

Example reading metadata with a type check:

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

`getUsage()` returns a provider-native object, not a universal usage DTO across all providers. `getSegments()` returns `List<?>` because segment types can differ between `verbose_json` and `diarized_json`. If the application needs to persist this data long-term, convert provider-specific types into internal application DTOs.

### 9.1. Missing Metadata Does Not Mean Transcription Failed

If you choose `text`, the transcript can still be completely valid while `getDuration()` or `getSegments()` is null. This is a difference caused by the response format, not necessarily a model error.

Distinguish between:

- Empty transcript: the audio may have no speech, unclear sound, or the model returned no content.
- Empty metadata: the format or provider does not supply that field.
- Failed request: provider rejected the request, timed out, or a transport error occurred.
- Unexpectedly missing metadata: inspect format, model, SDK version, and raw response under your logging policy.

Do not use metadata presence as the sole condition for determining whether a transcript is valid.

## 10. Metadata and Diarization

For multi-speaker conversations, segment metadata may contain:

- Text content of the segment.
- Start and end timestamps.
- Speaker label or speaker ID if the model supports diarization.

A diarized transcript can be represented conceptually as:

~~~json
{
  "segments": [
    {
      "speaker": "speaker_0",
      "start": 0.4,
      "end": 2.1,
      "text": "Hello everyone."
    },
    {
      "speaker": "speaker_1",
      "start": 2.3,
      "end": 4.0,
      "text": "Let's get started."
    }
  ]
}
~~~

This example illustrates the structure, not a fixed schema for every provider. Field names, segment types, and speaker representations depend on the API. Use actual SDK types or map them into internal DTOs.

Diarization answers "which speaker might this segment belong to?" rather than verifying real-world identity. Speaker IDs are typically labels scoped to one audio session and should not be stored as persistent user identifiers without a separate verification step.

## 11. Separating Transcript, Format, and Metadata in Business Code

A service should keep text independent of metadata:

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

These DTOs are internal application-defined types. When mapping the response:

1. Extract text from `response.getResult().getOutput()`.
2. Record the requested language from options or request context.
3. Extract detected language from metadata if returned by the provider.
4. Map duration and segments if supported by metadata.
5. Retain the chosen response format so callers know which fields to expect.
6. Record provider/model to explain differences if switching integrations.

Never set `detectedLanguage = requestedLanguage` if the provider did not return a detected language. These two fields carry different meanings: one is an input hint, and the other is result metadata.

## 12. Validating Compatibility Across Model, Format, and Options

Before calling a provider, the application should validate the configuration combination:

| Requirement | Condition to verify |
|---|---|
| `verbose_json` | Model and endpoint support this format. |
| Word-level timestamps | Use `verbose_json` and request `word` granularity. |
| Segment-level timestamps | Use `verbose_json` and explicitly request `segment` granularity if needed. |
| `diarized_json` | OpenAI requires the `gpt-4o-transcribe-diarize` model. |
| Speaker names/references | Use only with the diarization model and pair in exact order. |
| Language hint | Use language codes matching provider conventions. |
| Google response MIME type | Use a MIME type supported by Google GenAI, not an OpenAI format enum. |

Do not send all options together to every model. Passing unsupported options can cause the provider to reject the request or silently ignore fields.

One clean organization pattern is to define transcription profiles per use case, such as `plainTranscript`, `subtitleTranscript`, and `meetingTranscript`. Each profile contains only the needed fields instead of allowing clients to combine arbitrary options.

## 13. Differences Between Common API and Provider-Specific Options

The common API keeps services depending on `TranscriptionModel` and `AudioTranscriptionPrompt`. When provider-specific features are needed, however, the application must use the provider's options class:

| Need | Common API | Provider extension |
|---|---|---|
| Sending audio resource | `AudioTranscriptionPrompt` | Not needed if provider supports the common interface. |
| Calling transcription | `TranscriptionModel.call(...)` | Concrete model implementation. |
| Retrieving transcript | `AudioTranscriptionResponse.getResult().getOutput()` | Not needed. |
| Setting language | `AudioTranscriptionOptions` | Language code convention and builder depend on provider. |
| Selecting response format | No universal format list across providers. | `OpenAiAudioTranscriptionOptions.responseFormat(...)` or provider equivalent. |
| Timestamps/diarization | No universal guarantee. | Model/provider-specific options. |
| Reading detailed metadata | `AudioTranscriptionResponseMetadata` | Cast to specific metadata if provider fields are needed. |

If the application needs to switch providers frequently, place an internal interface around mandatory capabilities. For example, if business logic requires segment timestamps, only accept providers/models that supply that data; never silently return plain text and fabricate timestamps.

## 14. Safe Runtime Configuration Handling

Language or format may vary by audio type, but the backend must stay in control:

- Allowlist permitted language codes and formats.
- Allowlist model IDs and supported capabilities.
- Bound duration, file size, and input audio formats.
- Bound the number and size of speaker references.
- Enforce access control on files and conversations.
- Configure timeouts, retries, and concurrent request limits.

Never allow users to send an arbitrary model name and forward it straight to the provider. Model IDs can alter cost, features, or data-processing regions.

If `responseFormat` can vary at runtime, clarify the exact data shape returned by your API. For instance, an internal endpoint expecting plain transcript text will misparse if a client requests `vtt` without dedicated handling.

## 15. Security and Privacy for Audio Metadata

Audio can contain voices, personal details, financial information, or internal meeting content. Transcripts and metadata can also be sensitive:

- Never log audio files, data URLs, or speaker references.
- Never write full transcripts to default logs.
- Restrict who can upload audio and read transcripts.
- Set retention periods for original audio, transcripts, and timestamps.
- Mask personal data when sending telemetry to logs or observability systems.
- Do not treat speaker IDs as identity verification.
- Review the provider's terms and processing regions before sending audio.

Usage or duration metadata is usually less sensitive than content, yet can still reveal usage habits or call lengths. Persist only fields needed for business logic and operations.

## 16. Testing Options and Metadata

Separate configuration testing from live-model testing.

### 16.1. Unit Tests

Use a mock or fake `TranscriptionModel` to verify:

- Requests pass the expected `AudioTranscriptionOptions`.
- Language codes are formatted correctly per provider.
- Formats are selected according to use case.
- Code reads transcripts from `getResult().getOutput()`.
- Null metadata or empty lists do not break the application.
- Mapping `verbose_json` and diarized responses preserves timestamps/speakers.
- Provider metadata is converted accurately into internal DTOs.

Example testing a service that reads a transcript:

~~~java
@Test
void returnsTranscriptText() {
    AudioTranscription transcription =
        new AudioTranscription("Hello.");
    AudioTranscriptionResponse response =
        new AudioTranscriptionResponse(transcription);

    when(transcriptionModel.call(any(AudioTranscriptionPrompt.class)))
        .thenReturn(response);

    String result = service.transcribe(audioResource, options);

    assertThat(result).isEqualTo("Hello.");
}
~~~

This example illustrates testing a service with a mock response. Constructors and metadata fixtures may vary by Spring AI version; use the actual API from your project's dependencies.

### 16.2. Integration Tests

With a live provider, maintain an authorized test audio suite alongside human-verified reference transcripts. Evaluate:

- Word recognition accuracy rate.
- Accuracy of proper names, figures, and terminology.
- Language detection capability.
- Timestamp drift if applicable.
- Segmentation and diarization quality if applicable.
- Parseability of the response format.
- Processing latency and cost.

Do not require transcripts to match identically across runs if the model is non-deterministic. Use metrics like WER/CER, verify critical fields, and manually review edge cases.

## 17. Common Errors and How to Handle Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Transcript in wrong language | Incorrect language hint or model auto-detection failed. | Check language code, try omitting the hint, or choose a suitable model. |
| Provider rejects language | ISO-639-1 code sent to a provider expecting BCP-47 or vice versa. | Normalize codes per provider. |
| No timestamps returned | `text`/`json` selected or granularities not requested. | Use a timestamp-supporting format and configure granularity. |
| `getWords()` returns null | Not using `verbose_json` or word-level timestamps not requested. | Check response format and `timestamp-granularities`. |
| Missing duration metadata | Format does not provide metadata or API omits the field. | Choose an appropriate format and handle nulls. |
| Missing speaker labels | Model does not support diarization or wrong format/model selected. | Check `gpt-4o-transcribe-diarize` and `diarized_json`. |
| Google rejects `response-format` | Using OpenAI's property name. | Use `response-mime-type` per Google GenAI documentation. |
| Proper nouns garbled in transcript | Prompt lacks vocabulary hints or audio is unclear. | Add domain vocabulary and post-check critical fields. |
| Switching providers drops metadata | New provider lacks equivalent fields. | Verify capabilities before migrating and model metadata as optional. |

## 18. Practice Exercise

Build transcription support for a meeting-minutes application:

1. Create a service using `TranscriptionModel`.
2. Accept an audio resource along with a backend-validated language selection.
3. Construct an `AudioTranscriptionPrompt` with appropriate options.
4. Try OpenAI `text` to retrieve a simple transcript.
5. Switch to `verbose_json` and request segment/word timestamps.
6. Read duration, detected language, usage, segments, and words when metadata is available.
7. Try `diarized_json` with a supporting model and inspect speaker labels.
8. Create a Google GenAI configuration with a BCP-47 code and `response-mime-type`.
9. Map results into internal DTOs while keeping optional metadata fields.
10. Write tests for null metadata, incompatible formats, and invalid language codes.

Compare transcripts across formats, noting present/absent metadata fields, latency, and cost. Identify exactly which capabilities are mandatory business requirements before choosing a provider/model.

## 19. Key Takeaways

- `TranscriptionModel` is the common API for converting audio to text; `AudioTranscriptionPrompt` carries the resource and options.
- `AudioTranscriptionResponse` holds the transcript and response metadata; use `call(prompt)` when metadata is needed.
- Language is a hint about the source language, not implicitly a target translation language.
- OpenAI uses ISO-639-1 codes such as `vi`; Google GenAI uses BCP-47 such as `vi-VN`.
- Response formats depend on provider/model; OpenAI offers `text`, `json`, `srt`, `vtt`, `verbose_json`, and `diarized_json` based on model capability.
- Timestamp granularity requires a compatible format; word-level timestamps may increase latency.
- Detailed metadata appears only when supported by both provider and format; check for null and inspect metadata types.
- OpenAI's `verbose_json`/`diarized_json` can provide duration, detected language, usage, segments, and words; do not assume other formats provide them.
- Diarization segments speech by speaker, but does not verify real-world identity.
- When switching providers, keep the common API in the service layer and re-verify every provider-specific capability.

## References

- [Spring AI — Transcription API](https://docs.spring.io/spring-ai/reference/api/audio/transcriptions.html)
- [Spring AI — OpenAI Transcriptions](https://docs.spring.io/spring-ai/reference/api/audio/transcriptions/openai-transcriptions.html)
- [Spring AI — Google GenAI Transcriptions](https://docs.spring.io/spring-ai/reference/api/audio/transcriptions/google-genai-transcriptions.html)
- [Spring AI — Audio Transcription API types](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/audio/transcription/package-summary.html)
