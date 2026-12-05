# Choosing Voice, Format, and Speed When Supported

When converting text to speech (Text-to-Speech, TTS), applications typically need to control three factors: speaking voice, audio format, and speaking speed. Spring AI provides `TextToSpeechOptions` with common properties `voice`, `format`, `speed`, and `model`, then passes them in `TextToSpeechPrompt` to `TextToSpeechModel`.

Common properties make application code easier to port across providers, but they do not guarantee every provider supports every property in the same way. OpenAI lets you select voice, format, and speed via dedicated parameters; ElevenLabs selects voices by ID and provides a `voiceSettings` object; Gemini TTS controls pacing through natural-language instructions rather than a numeric speed parameter; some local models fix the voice and format. Therefore, options must be chosen according to the actual provider and model in use.

## 1. Roles of TTS Components in Spring AI

Spring AI standardizes the speech synthesis flow through key types:

| Component | Role |
| --- | --- |
| `TextToSpeechModel` | Receives a TTS prompt and returns a response containing audio data |
| `StreamingTextToSpeechModel` | Streams audio chunk by chunk |
| `TextToSpeechOptions` | Common options such as model, voice, format, and speed |
| `TextToSpeechPrompt` | Wraps input text and options |
| `TextToSpeechResponse` | Holds audio output and metadata |
| `TextToSpeechResponseMetadata` | Supplementary information returned by the model/provider |

General flow:

~~~mermaid
flowchart TD
    A[Text to speak] --> B[TextToSpeechPrompt]
    C[TextToSpeechOptions] --> B
    B --> D[TextToSpeechModel]
    D --> E[TTS Provider]
    E --> F[Audio bytes]
    E --> G[Response metadata]
    F --> H[Play, save, or stream via HTTP]
    G --> I[Track model and format]
~~~

Example generating audio:

~~~java
TextToSpeechResponse response = textToSpeechModel.call(
    new TextToSpeechPrompt("Welcome to the application.")
);

byte[] audioBytes = response.getResult().getOutput();
TextToSpeechResponseMetadata metadata = response.getMetadata();
~~~

Calls without options use the model's default configuration. When you need to adjust voice, format, or speed per request, construct a `TextToSpeechPrompt` with `TextToSpeechOptions`.

## 2. Common `TextToSpeechOptions`

`TextToSpeechOptions` defines four portable properties:

| Property | Meaning |
| --- | --- |
| `model` | TTS model to use |
| `voice` | Voice name or identifier |
| `format` | Output audio data format |
| `speed` | Speech synthesis speed |

You can create options using the common builder:

~~~java
TextToSpeechOptions options = TextToSpeechOptions.builder()
    .model("model-id")
    .voice("voice-id")
    .format("mp3")
    .speed(1.0)
    .build();

TextToSpeechPrompt prompt = new TextToSpeechPrompt(
    "Spring AI helps integrate AI models into Spring Boot applications.",
    options
);

TextToSpeechResponse response = textToSpeechModel.call(prompt);
byte[] audio = response.getResult().getOutput();
~~~

The values in this example are illustrative. Valid model names, voices, formats, and speed ranges are determined by the provider/model. An implementation may support only a subset of common options; some implementations explicitly reject unsupported fields with `UnsupportedOperationException`.

When you want to start from the provider's defaults, read options from the model:

~~~java
TextToSpeechOptions defaults = textToSpeechModel.getOptions();

TextToSpeechPrompt prompt = new TextToSpeechPrompt(
    "This content is synthesized using the default configuration.",
    defaults
);

byte[] audio = textToSpeechModel.call(prompt)
    .getResult()
    .getOutput();
~~~

Do not assign a single generic voice or format across all providers and expect identical results. If high portability is required, set only options verified across all deployed models; otherwise, use provider-specific options inside the corresponding adapter.

## 3. Choosing a Voice

Voice determines the characteristics of the synthesized speech. Depending on the provider, a voice may be a readable name like `nova`, an enum, a long ID, or a companion voice tied to a local model.

When choosing a voice, evaluate:

- **Language:** whether the voice/model supports the input language.
- **Regional accent:** pronunciation, accent, and handling of proper names.
- **Vocal tone:** pitch (high/low), brightness/warmth, gentle or assertive.
- **Context:** tutorials, notifications, audiobooks, call centers, or conversation.
- **Consistency:** whether the same voice is maintained across audio segments.
- **Usage rights:** custom or cloned voices must have proper licensing and consent.

Do not evaluate a voice with just one short sentence. Test with real content containing personal names, place names, abbreviations, monetary amounts, dates, and domain terms. A pleasant-sounding voice may still mispronounce Vietnamese words or proper nouns.

### 3.1. Voice Name vs. Voice ID

Providers do not necessarily use the same identification scheme:

| Provider | How voice is selected | Examples |
| --- | --- | --- |
| OpenAI | Voice name from the model's supported set | `alloy`, `echo`, `fable`, `onyx`, `nova`, `shimmer` |
| ElevenLabs | Voice ID of a voice configured in the account | `voiceId("...")` |
| Google Gemini TTS | Prebuilt voice name or speaker-to-voice mapping | `Kore`, `Leda`, `Charon` |
| Qxotic jinfer | Voice tied to the loaded model or companion voice | Selected via model/companion configuration |

With ElevenLabs, the `voiceId` field expects the voice's ID, not its display name. Manage IDs in environment configuration and verify the voice remains available. With Gemini TTS, `voice-name` is a prebuilt voice name; if using multiple speakers, map speaker labels in the text to their corresponding voices.

## 4. Choosing an Audio Format

Format determines how audio data is encoded and packaged. Selection should be based on the playback device, bandwidth, quality requirements, and client-side processing capabilities.

| Format | Characteristics | Common use cases |
| --- | --- | --- |
| MP3 | Widely used compression, broad compatibility | Browser playback, file downloads, and storage |
| Opus | Efficient at low bitrates, well-suited for speech | Network audio streaming and real-time applications |
| AAC | Efficient compression, widely supported on devices | Mobile apps and media playback |
| FLAC | Lossless compression | Archival when preserving quality matters |
| WAV/LINEAR16 | Container header or linear PCM | Audio processing, media pipelines, and certain players |
| PCM | Raw sample data, not necessarily headered | Direct processing when sample rate, channels, and bit depth are known |

Supported formats vary by model. For instance, OpenAI TTS supports MP3, Opus, AAC, FLAC, WAV, and PCM; ElevenLabs offers multiple MP3/PCM/Opus variants by sample rate and bitrate; Gemini TTS returns 24 kHz, 16-bit mono PCM, where `LINEAR16` wraps the data in a WAV header while `PCM` returns raw bytes.

### 4.1. Format and MIME Type

When returning audio over HTTP, the `Content-Type` header must match the actual data:

| Data | Common MIME type |
| --- | --- |
| MP3 | `audio/mpeg` |
| WAV | `audio/wav` |
| AAC | `audio/aac` |
| FLAC | `audio/flac` |
| Ogg/Opus | `audio/ogg` or container-appropriate Opus MIME type |
| Raw PCM | MIME type and sample format metadata per application protocol |

Do not always hard-code `produces = "audio/mpeg"` if runtime requests allow clients to choose WAV or PCM. If the server returns the wrong MIME type, browsers or players may fail to play even valid audio bytes.

Example endpoint fixed to MP3 output:

~~~java
@RestController
@RequestMapping("/api/narration")
public class NarrationController {

    private final TextToSpeechModel textToSpeechModel;

    public NarrationController(TextToSpeechModel textToSpeechModel) {
        this.textToSpeechModel = textToSpeechModel;
    }

    @PostMapping(value = "/mp3", produces = "audio/mpeg")
    public ResponseEntity<byte[]> synthesize(@RequestBody NarrationRequest request) {
        byte[] audio = textToSpeechModel.call(request.text());

        return ResponseEntity.ok()
            .contentType(MediaType.parseMediaType("audio/mpeg"))
            .header(
                HttpHeaders.CONTENT_DISPOSITION,
                "attachment; filename=\"narration.mp3\""
            )
            .body(audio);
    }

    public record NarrationRequest(String text) {
    }
}
~~~

If format is chosen per request, validate against an allowlist of formats and map the format to the matching MIME type and file extension. Never forward arbitrary user-supplied format strings directly to the provider.

## 5. Adjusting Speaking Speed

Speed affects playback duration and perceived pacing. Slower speeds fit tutorials, educational content, or terminology-heavy text; faster speeds fit short notifications or content familiar to listeners.

In common options, speed is a `Double`:

~~~java
TextToSpeechOptions options = TextToSpeechOptions.builder()
    .speed(0.95)
    .build();

TextToSpeechPrompt prompt = new TextToSpeechPrompt(
    "Read each step clearly and keep a steady pace.",
    options
);

byte[] audio = textToSpeechModel.call(prompt)
    .getResult()
    .getOutput();
~~~

A value of `1.0` generally represents baseline speed on providers that support a speed parameter. However, there is no guaranteed portable speed range across all models.

### 5.1. OpenAI

According to Spring AI 2.1.0 documentation, OpenAI TTS accepts speed from `0.25` (slowest) to `4.0` (fastest), defaulting to `1.0`. Speed can be set directly in `OpenAiAudioSpeechOptions`:

~~~java
OpenAiAudioSpeechOptions options = OpenAiAudioSpeechOptions.builder()
    .model("gpt-4o-mini-tts")
    .voice(OpenAiAudioApi.SpeechRequest.Voice.NOVA)
    .responseFormat(OpenAiAudioApi.SpeechRequest.AudioResponseFormat.MP3)
    .speed(0.95)
    .instructions("Warm, clear delivery with natural pauses.")
    .build();

TextToSpeechPrompt prompt = new TextToSpeechPrompt(
    "Welcome to the Spring AI lesson.",
    options
);

TextToSpeechResponse response = openAiAudioSpeechModel.call(prompt);
byte[] audio = response.getResult().getOutput();
~~~

`instructions` can control vocal expression such as tone, pace, and pauses. This feature is supported by models like `gpt-4o-mini-tts`; older models such as `tts-1` and `tts-1-hd` ignore instructions. Check the model before relying on this option.

### 5.2. ElevenLabs

ElevenLabs configures speed inside `voiceSettings`, alongside adjustments such as stability, similarity boost, style, and speaker boost. These are provider-specific options; do not assume voice settings carry the same meaning in OpenAI or Gemini.

Example creating voice settings:

~~~java
var voiceSettings = new ElevenLabsApi.SpeechRequest.VoiceSettings(
    0.75,  // stability
    0.75,  // similarity boost
    0.0,   // style
    true,  // speaker boost
    1.0    // speed
);

ElevenLabsTextToSpeechOptions options =
    ElevenLabsTextToSpeechOptions.builder()
        .model("eleven_multilingual_v2")
        .voiceId("your_voice_id")
        .outputFormat("mp3_44100_128")
        .voiceSettings(voiceSettings)
        .build();
~~~

Values in this example are only a starting point for experimentation. Check current model, voice, and account/provider limits. Changing stability, style, or similarity can also alter perceived delivery even when speed stays constant.

### 5.3. Google Gemini TTS

Gemini TTS does not expose numeric `speed`, `pitch`, or volume parameters in the Spring AI 2.1 integration. Delivery can be guided with `stylePrompt` or natural-language instructions, such as "speak slowly, enunciate clearly, and pause after each point."

~~~java
GoogleGenAiAudioSpeechOptions options =
    GoogleGenAiAudioSpeechOptions.builder()
        .model("gemini-2.5-flash-tts")
        .voiceName("Kore")
        .languageCode("vi")
        .stylePrompt("Speak Vietnamese clearly, at a moderate pace, with natural pauses.")
        .audioEncoding(GoogleGenAiAudioSpeechOptions.AudioEncoding.LINEAR16)
        .build();

TextToSpeechPrompt prompt = new TextToSpeechPrompt(text, options);
TextToSpeechResponse response = googleTtsModel.call(prompt);
byte[] wavAudio = response.getResult().getOutput();
~~~

`stylePrompt` is a natural-language instruction, not an exact multiplier-based speed controller. If business requirements demand an exact numeric speed, choose a provider/model that supports speed or apply post-processing with an appropriate audio tool.

### 5.4. Qxotic jinfer

The jinfer integration runs a local TTS model inside the JVM. According to Spring AI 2.1 documentation, this implementation supports only the common `speed` option. Voice is fixed by the loaded model or companion voice; model is tied to the GGUF file and cannot be changed via request options; format is also fixed.

- `call(...)` returns a complete WAV file.
- `stream(...)` emits headerless little-endian PCM16 chunks.
- The `voice`, `model`, and `format` options are rejected with `UnsupportedOperationException`.

Thus, changing the voice in jinfer requires loading a different model or companion rather than merely changing `TextToSpeechOptions.voice`.

## 6. Comparing Capabilities by Provider

| Provider/model | Voice | Format | Speed/pacing |
| --- | --- | --- | --- |
| OpenAI TTS | Voice names such as alloy, nova, shimmer | MP3, Opus, AAC, FLAC, WAV, PCM | `speed` parameter 0.25–4.0; `instructions` depending on model |
| ElevenLabs | `voiceId` | Multiple MP3, PCM, Opus variants | `voiceSettings.speed` along with stability/style |
| Gemini TTS | Prebuilt voices or speaker mapping | LINEAR16/WAV or raw PCM | Uses style prompt; no numeric speed |
| jinfer | Voice tied to model/companion | WAV on `call`, PCM16 on `stream` | Supports `speed`; voice/model/format fixed |

This table describes the integrations documented in Spring AI 2.1. Available models, voices, and formats change over time; verify the exact version documentation and model ID before deployment.

## 7. Default Configuration in `application.yml`

Default options can be placed in Spring Boot configuration so all requests share the same voice, format, and speed when supported by the provider.

### 7.1. OpenAI TTS

~~~yaml
spring:
  ai:
    model:
      audio:
        speech: openai
    openai:
      api-key: ${OPENAI_API_KEY}
      audio:
        speech:
          model: gpt-4o-mini-tts
          voice: nova
          response-format: mp3
          speed: 1.0
          instructions: "Clear, warm narration with natural pauses."
~~~

TTS properties use the `spring.ai.openai.audio.speech` prefix. They can be overridden at runtime using `OpenAiAudioSpeechOptions`. Retrieve API keys from environment variables or a secret manager; never commit them to the repository.

### 7.2. ElevenLabs

~~~yaml
spring:
  ai:
    model:
      audio:
        speech: elevenlabs
    elevenlabs:
      api-key: ${ELEVENLABS_API_KEY}
      tts:
        model-id: eleven_multilingual_v2
        voice-id: ${ELEVENLABS_VOICE_ID}
        output-format: mp3_44100_128
        language-code: vi
~~~

`voice-id` is the voice identifier in your account. Advanced speed and tone settings can be passed via `ElevenLabsTextToSpeechOptions.voiceSettings`.

### 7.3. Google Gemini TTS

~~~yaml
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
          language-code: vi
          style-prompt: "Speak clearly, at a moderate pace, with natural pauses."
          audio-encoding: LINEAR16
~~~

Gemini TTS uses `speechConfig`; `LINEAR16` returns PCM audio with a WAV header, while `PCM` returns raw PCM bytes. Do not add a `speed` property to Gemini configuration because the integration does not support that parameter.

## 8. Overriding Options Per Request

An application may need different voices for different purposes: a neutral voice for notifications, a slower voice for lessons, or an expressive voice for storytelling. You can accept a business profile and map it to options.

~~~java
public record NarrationProfile(
    String voice,
    String format,
    double speed
) {
}

public byte[] narrate(String text, NarrationProfile profile) {
    TextToSpeechOptions options = TextToSpeechOptions.builder()
        .voice(profile.voice())
        .format(profile.format())
        .speed(profile.speed())
        .build();

    TextToSpeechPrompt prompt = new TextToSpeechPrompt(text, options);
    return textToSpeechModel.call(prompt).getResult().getOutput();
}
~~~

The profile should contain only fields verified for the configured provider. If a profile spans multiple providers, add an adapter layer mapping it to provider-specific options; never pass an ElevenLabs voice ID straight to OpenAI or Gemini.

With provider-specific options, you can use common configuration as a base and add provider-specific fields. For example, `OpenAiAudioSpeechOptions.builder().merge(baseOptions)` lets you import portable values into the builder and then override the OpenAI-specific model or instructions.

## 9. Choosing Formats Based on Playback Target

Choose the format upfront based on where the audio will be consumed:

| Target environment | Typical fit | Notes |
| --- | --- | --- |
| Browsers and file downloads | MP3 | Easy to play and typically small file size |
| Voice streaming | Opus or a streaming format supported by the provider | Client must support the corresponding container/codec |
| Signal processing pipelines | PCM or WAV | Requires knowing sample rate, channels, and bit depth |
| High-quality archival | FLAC or WAV | Larger file sizes than lossy compressed formats |
| Telephony systems | PCM, µ-law, or A-law per system codec | Must match the PBX/telephony sample rate and codec |

Do not choose PCM merely because the format name sounds simple. Raw PCM lacks playback metadata; clients must know sample rate, channel count, bit depth, and endianness. With WAV, the header supplies part of the metadata players need.

## 10. Synthesis Speed vs. Natural-Language Pacing

Numeric speed and natural-language pacing instructions are two distinct mechanisms:

- `speed` scales pronunciation rate by a provider-supported multiplier.
- `instructions` or `stylePrompt` describes vocal delivery such as slow, friendly, excited, or paused.
- Text structure also shapes pacing through punctuation, headings, number formatting, and sentence breaks.

If you just need slightly slower speech, adjust `speed` in small increments and listen back. To emphasize headings, pause before a point, or shift tone, use style instructions when supported by the model. Do not crank `speed` too high just to shorten audio if it harms intelligibility.

For Vietnamese content, normalize text prior to synthesis:

- Spell out dates, currencies, and units clearly.
- Expand abbreviations that could be misread.
- Add punctuation to create natural pauses.
- Test pronunciation of proper names, order codes, and technical terms.
- Split long text into reasonable chunks if the provider enforces input limits.

## 11. Streaming and Output Formats

`TextToSpeechModel` also supports streaming via `StreamingTextToSpeechModel`:

~~~java
Flux<TextToSpeechResponse> responseStream =
    textToSpeechModel.stream(prompt);

Flux<byte[]> audioChunks =
    textToSpeechModel.stream("Hello, this is the introduction.");
~~~

Use `Flux<TextToSpeechResponse>` when per-chunk metadata is needed; use `Flux<byte[]>` when only audio bytes are needed. Chunks do not necessarily align with sentence or word boundaries. Clients must concatenate or play chunks in the order received and know the stream's codec/format.

If the user stops playback, cancel the subscription to release connections and synthesis resources. Do not buffer all chunks in memory when the goal is live playback. For APIs that only accept an `InputStream`, build a bridge with backpressure and cancel the subscription when the stream closes.

## 12. Validating and Testing Options

Validate options before calling the provider so configuration errors are caught early:

1. Is the model ID supported by the provider?
2. Does the voice or voice ID belong to the current model/account?
3. Does the voice support the language being synthesized?
4. Is the format in the supported list?
5. Is the speed within the model's valid range?
6. Are `instructions`, `languageCode`, or `voiceSettings` supported by the model?
7. Does the HTTP MIME type match the returned audio bytes?

Testing should include:

| Test type | Coverage |
| --- | --- |
| Options unit test | Builder produces expected voice, format, model, and speed |
| Provider contract test | Provider accepts the selected voice/model/format |
| Audio validation test | Output bytes have valid format, sample rate, and channels |
| Listening test | Pronunciation of proper names, Vietnamese, numbers, dates, and terminology |
| Performance test | Audio generation latency, file size, throughput, and concurrent streams |
| Error test | Non-existent voice, invalid format, out-of-range speed, and provider timeouts |

Do not merely check that the response succeeded without errors. Listen to the audio or inspect metadata to verify the voice, speed, and format meet requirements. The same voice can pronounce words differently depending on language, model, and version.

## 13. Security and Voice Management

A voice can represent an individual or a brand. When using custom voices or voice cloning:

- Only use voices the application is authorized to use.
- Require explicit consent when cloning a real person's voice.
- Do not let users pick arbitrary voice IDs if doing so exceeds account permissions.
- Store API keys and voice IDs in secure configuration.
- Never write full sensitive text or audio bytes to logs.
- Bound text length, request count, and processing time.
- Check distribution rights for generated audio before redistributing it.

Never expose a voice cloning profile or voice ID solely because a user knows the ID. Access and usage rights must be enforced at both the application and provider layers.

## 14. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Provider reports invalid voice | Passing voice name instead of voice ID, or voice unavailable for model | Check target model and voice list |
| Changing speed has no effect | Provider/model ignores `speed` or controls pace via style prompt | Verify capabilities; use the provider's supported option |
| Gemini rejects `speed` | Gemini TTS has no numeric `speed` parameter | Use `stylePrompt` to guide pacing |
| jinfer rejects voice or format | Local model fixes voice and format | Load a different model/companion; use the fixed output format |
| Player fails to play audio | MIME type or container mismatches output bytes | Verify response format and `Content-Type` |
| PCM plays at wrong speed or sounds like static | Sample rate, channels, or bit depth misconfigured on player | Read metadata and configure the player accurately |
| High speed reduces intelligibility | Speed exceeds comfortable listening threshold | Lower speed and adjust punctuation/style |
| Same profile produces different results across providers | Voice ID, format, and semantics are not fully portable | Write provider-specific adapters and perform listening tests |

## 15. Workflow for Selecting Voice, Format, and Speed

When implementing TTS, follow this sequence:

1. Identify target language, audience, and audio use case.
2. Pick a provider/model supporting the required language and suitable voices.
3. Choose a voice or voice ID accepted by the model.
4. Select a format based on playback devices or processing pipelines.
5. Set speed if supported by the provider; otherwise use style instructions or accept the default pace.
6. Build common `TextToSpeechOptions` or provider-specific options.
7. Wrap options in `TextToSpeechPrompt` and call `TextToSpeechModel`.
8. Verify response bytes, metadata, and MIME type.
9. Listen to representative test data and refine the profile.
10. Persist the validated profile for consistent use across the application.

`TextToSpeechOptions` provides a common configuration entry point, while actual choices must match each provider and model's capabilities. Validating voice, format, and speed prior to deployment ensures audio plays in the right format, sounds natural, and fits the user context.

## 16. References

- [Spring AI Reference — Text-to-Speech API](https://docs.spring.io/spring-ai/reference/api/audio/speech.html): `TextToSpeechModel`, `TextToSpeechOptions`, `TextToSpeechPrompt`, streaming, and provider selection.
- [Spring AI API — TextToSpeechOptions.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/audio/tts/TextToSpeechOptions.Builder.html): builder methods `model`, `voice`, `format`, and `speed`.
- [Spring AI Reference — OpenAI Text-to-Speech](https://docs.spring.io/spring-ai/reference/api/audio/speech/openai-speech.html): voice, response format, speed, instructions, and streaming.
- [Spring AI Reference — ElevenLabs Text-to-Speech](https://docs.spring.io/spring-ai/reference/api/audio/speech/elevenlabs-speech.html): voice ID, output format, voice settings, and language code.
- [Spring AI Reference — Google GenAI Text-to-Speech](https://docs.spring.io/spring-ai/reference/api/audio/speech/google-genai-speech.html): voice name, style prompt, audio encoding, and speed control limitations.
- [Spring AI Reference — Qxotic jinfer Text-to-Speech](https://docs.spring.io/spring-ai/reference/api/audio/speech/jinfer-speech.html): speed, fixed voice/model, and WAV/PCM formats.
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): TTS API, package, and speed type changes.

API examples in this article are based on Spring AI 2.1.0. Lists of voices, models, formats, and speed ranges may change by provider; always cross-check the documentation for your deployed model.
