# Evaluating Audio Operations Observability by Version

## 1. The Problem: An Audio System Runs, Yet May Not Be Observable

Suppose an application using Spring AI provides two features:

- **Speech-to-Text (STT, transcription):** receives a call recording file and converts it to text.
- **Text-to-Speech (TTS, speech synthesis):** receives a text snippet and plays it back as spoken audio.

After upgrading Spring AI or switching providers, users report that speech-to-text has become slower, while the monitoring system no longer shows token usage charts for a provider. You must answer at least four distinct questions:

1. **Does the API work?** Can `TranscriptionModel` or `TextToSpeechModel` actually process requests?
2. **Is instrumentation supported?** Does Spring AI at the current version and provider emit `gen_ai.client.operation`?
3. **Is telemetry exported to the observability backend?** Are Prometheus or the tracing backend receiving the right series/spans?
4. **Is the telemetry complete and semantically accurate?** Does the provider report token usage? Does a streaming span measure the whole session or only the first chunk? Is upload/download latency included in total duration?

**"Has API" ≠ "Has built-in observation" ≠ "Has metrics in backend" ≠ "Has complete cost data."**

The lesson **"Evaluating Audio Operations Observability by Version"** is part of the **Embeddings and Multimodal** chapter in the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module targets evaluating Spring AI applications using datasets, relevance, fact checking, and RAG/tool-calling tests; while measuring metrics, traces, cost, and latency to detect causes of quality regressions across prompt, model, and pipeline versions.

**After this lesson**, you will be able to build an observability capability matrix per version/provider, inspect actual metrics, distinguish TTS from STT and streaming, add safe instrumentation, run regression tests, and clearly report unavailable telemetry.

## 2. Two Different Types of Audio Operations

Spring AI provides model interfaces for both processing directions:

| Characteristic | Transcription / STT | Text-to-Speech / TTS |
| --- | --- | --- |
| Primary input | Audio, typically via `Resource` | Text and voice options |
| Primary output | Text transcript | Audio data, typically `byte[]` |
| Shared interface | `TranscriptionModel` | `TextToSpeechModel` |
| Observation operation name | `transcription` | `text_to_speech` |
| Quality examples | WER/CER, language detection, proper nouns | Pronunciation, clarity, speed, voice, naturalness |
| Performance examples | Time to transcribe one minute of audio | Time to first audio chunk and total synthesis duration |
| Cost examples | Audio minutes, tokens, or provider units | Characters, tokens, audio seconds, or provider units |

TTS is **not** `ImageModel`; STT is **not** `EmbeddingModel`. If a pipeline receives an audio clip, generates a transcript, and embeds the transcript for RAG document search, you must observe **both transcription and embedding** rather than treating the two calls as one operation.

```mermaid
flowchart LR
    A["Audio input"] --> T["TranscriptionModel"]
    T --> X["Transcript"]
    X --> E["EmbeddingModel / Retriever"]
    E --> C["ChatModel / RAG"]
    C --> S["TextToSpeechModel"]
    S --> B["Audio output"]
    T --> O["Observation: transcription"]
    E --> O
    C --> O
    S --> O2["Observation: text_to_speech"]
    O --> M["Metrics / Traces"]
    O2 --> M
```

In this diagram, an end-to-end response may be slow because of STT, retrieval, `ChatModel`, or TTS. Looking only at total request latency is insufficient to locate the bottleneck.

## 3. Version Matrix: APIs and Observations Do Not Always Arrive Together

Spring AI documentation must be read for the **exact version**. Below are key milestones for audio observability:

| Branch / Milestone | Documented Facts | What to Do in Deployment |
| --- | --- | --- |
| Branches prior to 2.0.2 | Some audio APIs and provider-specific classes existed, but you cannot assume all newer audio model observations were present. | Check docs and verify runtime behavior for your exact version. |
| **Spring AI 2.0.2** | Upgrade notes record new observations for **OpenAI TTS and transcription** and **ElevenLabs TTS**; `gen_ai.client.operation` uses `text_to_speech` and `transcription` when `ObservationRegistry` is present. | Verify registry/exporters; expect new metric series and spans after upgrading. |
| **Spring AI 2.1.0** | Observability reference lists **TTS: OpenAI, ElevenLabs, Google GenAI**; **transcription: OpenAI, Google GenAI**. | Consult the version-specific list and verify with a real model call. |
| **2.1.x snapshot / upcoming releases** | Docs and streaming APIs may add or change features; snapshots do not guarantee the contract of the stable release you run. | Do not copy snapshot assumptions into production when running a different stable dependency. |

**Do not equate the API provider list with the observability-supported provider list.** For example, 2.1.x docs list local STT/TTS implementations via Qxotic jinfer, yet the built-in observability list on the Spring AI **2.1.0** page does not include it among supported providers. An adapter can work properly without emitting spans under Spring AI's standard names.

### Verify Both Class Versions and Configuration

In an upgraded project, you may encounter legacy code using `SpeechModel` or `SpeechPrompt` from OpenAI-specific packages. Spring AI migration guides move these to shared interfaces:

- `org.springframework.ai.audio.tts.TextToSpeechModel`;
- `org.springframework.ai.audio.tts.TextToSpeechPrompt`;
- `org.springframework.ai.audio.transcription.TranscriptionModel`.

For TTS, migration docs note that the speed parameter changed from `Float` to `Double` in the shared API. When legacy code fails to compile, that is an **API compatibility issue**, not evidence that observability is broken.

**Versions to include in reports:** Spring AI artifact/BOM, Spring Boot, provider starter, model implementation class name, model ID/deployment, call/stream mode, Micrometer/tracing exporter, and relevant configuration versions.

## 4. TTS Instrumentation in Spring AI 2.1.0

The 2.1.0 observability documentation places `TextToSpeechModel` implementations for **OpenAI**, **ElevenLabs**, and **Google GenAI** within the supported scope.

- `gen_ai.client.operation` measures the model call.
- For streaming, **a stream is observed as a single operation**, from subscription until the stream terminates.
- `gen_ai.client.token.usage` represents token usage for a model call **when the provider returns matching usage data**.

Keys:

| Key | Cardinality per Docs | Meaning |
| --- | --- | --- |
| `gen_ai.operation.name` | Low | Value `text_to_speech` |
| `gen_ai.system` | Low | Provider identified by instrumentation |
| `gen_ai.request.model` | Low | Model requested by the call |
| `gen_ai.request.audio.voice` | High | Specified voice, when present |
| `gen_ai.request.audio.response_format` | High | Returned audio format |
| `gen_ai.request.audio.speed` | High | Speech speed when configured |
| `gen_ai.request.stream` | High | Present only during streaming with value `true` |

**Do not turn `voice` or `speed` into unbounded-cardinality metric tags.** Per the docs, high-cardinality fields belong on traces; do not override that principle when building dashboards.

**Do not assume every field is populated.** One provider may expose different voice, speed, or format options than another. A model might omit token counts, meaning the usage series stays absent even when the timer exists.

## 5. Transcription Instrumentation in Spring AI 2.1.0

The 2.1.0 observability documentation lists **OpenAI** and **Google GenAI** for `TranscriptionModel`.

| Key | Cardinality | Meaning |
| --- | --- | --- |
| `gen_ai.operation.name` | Low | Value `transcription` |
| `gen_ai.system` | Low | Model provider |
| `gen_ai.request.model` | Low | Requested model |
| `gen_ai.request.stream` | High | Present on stream calls, only if `true` |

In this case, **audio input content is neither read nor interpreted by the observation handler**, because the data may be a single-read stream and may contain sensitive information. Default observability also does not emit the transcript.

This is a deliberate safety design, not a missing-data bug. If you need audio duration, sample rate, or channel count, extract them from trusted metadata **at the application's upload/decoder boundary**, rather than forcing an observation handler to re-read the audio stream and break downstream model consumption.

### An Important Version Note on Streaming

Observability docs describe `call` and `stream` at the instrumentation layer. However, **interface signatures, streaming capabilities, and how each provider implements streaming can differ across API versions and adapters**. Therefore:

1. Check the exact Javadoc of the Spring AI dependency you are running.
2. Verify whether the provider actually implements streaming.
3. Test subscription, data emission, completion, cancellation, and errors.
4. Never treat the presence of a method on an interface as proof that a provider executes all modes.

For example, in 2.1.x, TTS docs show `stream(String)` returning `Flux<byte[]>`. For STT, different branches of documentation/Javadoc describe `StreamingTranscriptionModel` details differently; check against your **actual binary version** rather than claiming every backend shares identical streaming semantics.

## 6. Four Levels of Observability Verification

For each **(version, provider, model, operation, mode)** tuple, verify all four levels:

| Level | Question | Appropriate Evidence |
| --- | --- | --- |
| **API_SUPPORTED** | Can STT/TTS execute? | Successful API call with valid input |
| **INSTRUMENTED** | Does the model adapter create a Micrometer Observation? | Span/timer named `gen_ai.client.operation` with the right operation |
| **EXPORTED** | Do registry and exporter deliver telemetry to the backend? | Prometheus series or traces visible in the backend |
| **USAGE_AVAILABLE** | Does the provider return tokens/usage data? | Populated and semantically valid response metadata/token counters |

Depending on your goals, add a fifth level: **ACTIONABLE**, meaning telemetry is sufficient for engineers to diagnose issues (model latency, audio upload, output delivery, retries, format errors, stream cancellations).

Example:

```text
Spring AI: 2.1.0
Provider: OpenAI
Operation: transcription
Mode: synchronous

API_SUPPORTED       = PASS
INSTRUMENTED        = PASS
EXPORTED            = PASS
USAGE_AVAILABLE     = UNKNOWN (provider usage not yet observed)
ACTIONABLE          = PARTIAL (missing app-layer audio duration)
```

This is a **report template**, not executed experiment output. `UNKNOWN` is the honest status when evidence is missing—not an assumed failure of Spring AI or OpenAI.

## 7. Model Call Observation vs. Audio Pipeline Observation

An audio request often involves multiple stages outside the model:

**STT flow:**

```mermaid
flowchart LR
    A["Audio upload"] --> B["Validate file / codec"]
    B --> C["Preprocess / resample if needed"]
    C --> D["TranscriptionModel"]
    D --> E["Transcript validation"]
    E --> F["Text postprocessing / storage"]
    D --> M["gen_ai.client.operation: transcription"]
    A --> O["App timer: upload / bytes"]
    C --> O
    E --> O
    F --> O
```

**TTS flow:**

```mermaid
flowchart LR
    A["Input text"] --> B["Normalization / policy"]
    B --> C["TextToSpeechModel"]
    C --> D["Audio decode / validate"]
    D --> E["Storage / stream delivery"]
    C --> M["gen_ai.client.operation: text_to_speech"]
    B --> O["App timer: text preparation"]
    D --> O
    E --> O
```

Therefore, distinguish:

- **model latency:** time measured by Spring AI observation for the model call;
- **upload/preprocess latency:** time to convert audio into a provider-accepted format;
- **storage/postprocess latency:** time to persist transcripts or deliver/download audio;
- **end-to-end latency:** time the user waits to receive usable output.

Never sum an outer wrapper timer and child spans as independent durations; that causes **double counting**, especially when the model call runs inside a service timer or involves async execution.

### Streaming: Time to First Byte Differs from Completion Time

For streaming TTS, at least two metrics are useful:

- **Time to first audio chunk (TTFC):** from subscribe/call until the first audio bytes arrive.
- **Total stream duration:** from subscribe until complete/error/cancel.

A stream with TTFC = 450 ms and total duration = 9 s can feel responsive at playback start. An operation timer spanning **the entire stream** does not reflect TTFC; you must add measurement at the application boundary.

If a stream is cancelled because the user stopped listening, record `CANCELLED` separately; never equate cancellation with a model failure or a fully delivered stream.

## 8. Java: Calling STT and TTS via Shared Interfaces

The following Spring AI 2.1.x example uses shared interfaces to avoid coupling application code to a single provider.

```java
import org.springframework.ai.audio.transcription.TranscriptionModel;
import org.springframework.ai.audio.tts.TextToSpeechModel;
import org.springframework.core.io.Resource;

public final class AudioOperations {

    private final TranscriptionModel transcriptionModel;
    private final TextToSpeechModel ttsModel;

    public AudioOperations(
            TranscriptionModel transcriptionModel,
            TextToSpeechModel ttsModel) {
        this.transcriptionModel = transcriptionModel;
        this.ttsModel = ttsModel;
    }

    public String transcribe(Resource audioResource) {
        if (audioResource == null) {
            throw new IllegalArgumentException("Empty audio resource");
        }

        String transcript = transcriptionModel.transcribe(audioResource);
        if (transcript == null || transcript.isBlank()) {
            throw new IllegalStateException("Empty transcript");
        }
        return transcript;
    }

    public byte[] synthesize(String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Empty input text");
        }

        byte[] audio = ttsModel.call(text);
        if (audio == null || audio.length == 0) {
            throw new IllegalStateException("No audio output");
        }
        return audio;
    }
}
```

**Notes:**

- `Resource` may back a single-read stream; do not call `getInputStream()` casually to log or hash before passing it to the model.
- Returning `byte[]` does not guarantee codec validity, duration, or playability; the application must validate output per the provider contract.
- A non-empty transcript does not guarantee accuracy; you need reference audio with ground-truth transcripts to measure WER/CER.
- This snippet does not initialize a provider and has not been executed; it requires dependencies, API keys, or model infrastructure.

**If the provider lacks built-in observations:** the methods above can still run. To get `gen_ai.client.operation`, you need compatible instrumentation, or add your own `Timer`/Observation at the service layer.

## 9. Java: Fallback Instrumentation for Unsupported Providers

For adapters that do not yet emit audio model observations, add timers at the **application boundary**. The example below avoids logging audio, transcripts, or input text.

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import org.springframework.ai.audio.transcription.TranscriptionModel;
import org.springframework.ai.audio.tts.TextToSpeechModel;
import org.springframework.core.io.Resource;

public final class ObservedAudioOperations {

    private final TranscriptionModel transcription;
    private final TextToSpeechModel speech;
    private final MeterRegistry meters;

    public ObservedAudioOperations(
            TranscriptionModel transcription,
            TextToSpeechModel speech,
            MeterRegistry meters) {
        this.transcription = transcription;
        this.speech = speech;
        this.meters = meters;
    }

    public String transcribe(Resource audio) {
        if (audio == null) {
            throw new IllegalArgumentException("NO_AUDIO");
        }

        Timer.Sample sample = Timer.start(meters);
        String outcome = "success";

        try {
            String result = transcription.transcribe(audio);
            if (result == null || result.isBlank()) {
                outcome = "empty_transcript";
                throw new IllegalStateException("EMPTY_TRANSCRIPT");
            }
            return result;
        }
        catch (RuntimeException ex) {
            if ("success".equals(outcome)) {
                outcome = "error";
            }
            throw ex;
        }
        finally {
            sample.stop(Timer.builder("app.audio.model.boundary")
                    .tag("operation", "transcription")
                    .tag("outcome", outcome)
                    .register(meters));
        }
    }

    public byte[] synthesize(String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("EMPTY_TEXT");
        }

        Timer.Sample sample = Timer.start(meters);
        String outcome = "success";

        try {
            byte[] result = speech.call(text);
            if (result == null || result.length == 0) {
                outcome = "empty_audio";
                throw new IllegalStateException("EMPTY_AUDIO");
            }
            meters.summary("app.audio.tts.bytes.returned")
                    .record(result.length);
            return result;
        }
        catch (RuntimeException ex) {
            if ("success".equals(outcome)) {
                outcome = "error";
            }
            throw ex;
        }
        finally {
            sample.stop(Timer.builder("app.audio.model.boundary")
                    .tag("operation", "text_to_speech")
                    .tag("outcome", outcome)
                    .register(meters));
        }
    }
}
```

This is a **custom-defined metric** `app.audio.model.boundary`, **not** `gen_ai.client.operation` emitted by Spring AI. It measures the service wrapper without guaranteeing internal model instrumentation, and it does not collect provider token usage.

**Do not sum wrapper duration with built-in model call duration** when the adapter already supports built-in observations; they measure overlapping intervals. Use the wrapper metric for business boundaries or fallback coverage, and model observations for provider/model analysis.

The `operation` and `outcome` tags have small value sets. Never use filenames, user IDs, transcript text, or audio URLs as metric tags.

## 10. Streaming: Measure TTFC and Completion Duration Separately

Spring AI TTS 2.1.x can stream audio bytes as `Flux<byte[]>`. A wrapper should record telemetry **on subscription**, not immediately when returning an unconsumed `Flux`.

```java
import java.util.Locale;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.ai.audio.tts.TextToSpeechModel;
import reactor.core.publisher.Flux;

public final class ObservedStreamingTts {

    private final TextToSpeechModel model;
    private final MeterRegistry meters;

    public ObservedStreamingTts(
            TextToSpeechModel model, MeterRegistry meters) {
        this.model = model;
        this.meters = meters;
    }

    public Flux<byte[]> stream(String text) {
        if (text == null || text.isBlank()) {
            return Flux.error(
                    new IllegalArgumentException("EMPTY_TEXT"));
        }

        return Flux.defer(() -> {
            final long started = System.nanoTime();
            final AtomicBoolean receivedFirst = new AtomicBoolean();

            return model.stream(text)
                    .doOnNext(chunk -> {
                        if (chunk != null && chunk.length > 0
                                && receivedFirst.compareAndSet(
                                        false, true)) {
                            meters.timer(
                                    "app.audio.tts.time.to.first.chunk")
                                .record(
                                    System.nanoTime() - started,
                                    TimeUnit.NANOSECONDS);
                        }
                    })
                    .doFinally(signal -> {
                        String outcome =
                                signal.name().toLowerCase(Locale.ROOT);
                        meters.timer(
                                "app.audio.tts.stream.duration",
                                "signal", outcome)
                            .record(
                                System.nanoTime() - started,
                                TimeUnit.NANOSECONDS);
                    });
        });
    }
}
```

This snippet captures **TTFC of the first non-empty chunk** and stream duration until termination signal. `doFinally` executes on complete, error, and cancel. If a stream emits zero chunks, the TTFC timer has **no samples**; surface that separately rather than recording "TTFC = 0".

This measures the **consumer-facing stream** at the application layer. If you add buffering, queues, or network transport to a browser, user-perceived TTFC may differ from server-side TTFC.

A `Flux` can be subscribed to multiple times, each subscription yielding its own measurement. Do not claim an unsubscribed publisher "made a model call" if the implementation is lazy; verify actual behavior on your provider version.

## 11. Configuring Actuator, Prometheus, and Tracing

To observe model operations, Spring Boot needs Micrometer infrastructure. Common dependencies include:

- `spring-boot-starter-actuator`;
- `micrometer-registry-prometheus` when exporting to Prometheus;
- a tracing bridge and matching exporter for distributed tracing.

Depending on the Spring Boot/Spring AI BOM, exact dependency names and auto-configuration may vary. Never relax actuator endpoint access controls merely for testing.

Example `application.properties` for an **internal testing environment**:

```properties
management.endpoints.web.exposure.include=health,info,metrics,prometheus
management.metrics.distribution.percentiles-histogram.gen_ai.client.operation=true
management.tracing.sampling.probability=1.0

spring.ai.audio.speech.observations.log-text=false
spring.ai.audio.transcription.observations.log-transcript=false
```

The two logging properties are **security options**, not switches enabling/disabling model observations. Both default to `false` in Spring AI 2.1.0 documentation.

Execute a TTS/STT request with a clear outcome, then inspect:

```text
GET /actuator/metrics
GET /actuator/metrics/gen_ai.client.operation
GET /actuator/prometheus
```

To see traces, an active tracer, sampling config, and exporter must be running. A metric appearing in Actuator does not guarantee traces reached Jaeger/Tempo/OTel Collector.

**In production**, tune sampling to match traffic volume, protect endpoints with access controls, and avoid shipping transcripts or audio outside authorized observability boundaries.

## 12. Prometheus: Filtering the Right Operation and Reading Metrics

With Spring AI observations, standard timer series exported to Prometheus include:

| Series | Meaning |
| --- | --- |
| `gen_ai_client_operation_seconds_count` | Number of completed model operations |
| `gen_ai_client_operation_seconds_sum` | Total elapsed time of completed model calls |
| `gen_ai_client_operation_seconds_max` | Maximum duration in the observation window |
| `gen_ai_client_operation_seconds_bucket` | Histogram buckets if enabled |
| `gen_ai_client_token_usage_total` | Token usage counter if reported by provider |

**STT call rate** by provider and model:

```promql
sum by (gen_ai_system, gen_ai_request_model) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="transcription"
  }[5m])
)
```

**TTS call rate**:

```promql
sum by (gen_ai_system, gen_ai_request_model) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="text_to_speech"
  }[5m])
)
```

**Average TTS latency over 5 minutes**:

```promql
sum by (gen_ai_system, gen_ai_request_model) (
  rate(gen_ai_client_operation_seconds_sum{
    gen_ai_operation_name="text_to_speech"
  }[5m])
)
/
sum by (gen_ai_system, gen_ai_request_model) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="text_to_speech"
  }[5m])
)
```

The quotient unit is **seconds per model call**, not seconds per minute of audio. When the denominator is 0, render `NO_DATA` instead of reporting latency as 0.

**Never merge `transcription` and `text_to_speech`** when measuring one workload; the two models differ in input sizes, outputs, latency profiles, and billing rules.

### p95 Latency Requires Histograms

Enable:

```properties
management.metrics.distribution.percentiles-histogram.gen_ai.client.operation=true
```

Once buckets exist, an STT p95 example:

```promql
histogram_quantile(
  0.95,
  sum by (le, gen_ai_system, gen_ai_request_model) (
    rate(gen_ai_client_operation_seconds_bucket{
      gen_ai_operation_name="transcription"
    }[5m])
  )
)
```

Without `_bucket`, you cannot derive p95 from `_sum` and `_count` alone. Verify histogram configuration, registry, traffic, and exporter labels. A streaming model call is timed until stream completion; hence streaming p95 can exceed non-streaming p95 even when the user hears audio sooner.

## 13. Token Usage Does Not Always Equal Audio Cost

Spring AI documentation notes `gen_ai.client.token.usage` can export input/output token counts for a model call. However, audio providers may bill by:

- input audio duration (seconds/minutes);
- input characters or text tokens for speech synthesis;
- audio tokens or specialized processing units;
- model, output quality tier, or generated audio duration;
- batch/streaming mode or other pricing schedules.

PromQL example (produces results only when the actual series exists):

```promql
sum by (gen_ai_request_model) (
  rate(gen_ai_client_token_usage_total{
    gen_ai_operation_name="transcription",
    gen_ai_token_type="input"
  }[5m])
)
```

**Three warnings:**

1. If the provider omits usage, the token metric may **not increment**. Do not interpret that as 0 tokens or free usage.
2. If the provider emits `input`, `output`, and `total`, never sum all three values or you will double-count.
3. If the provider bills by audio minutes, treating token counts as total cost will undercount or miscalculate.

A hypothetical cost calculation:

```text
Transcription total duration = 120 minutes
Assumed price               = 0.006 USD/minute
Estimated STT model cost    = 120 × 0.006 = 0.72 USD
```

These rates are **purely educational numbers**, not current provider quotes. For actual accounting, record `provider`, `modelVersion`, `priceVersion`, `billingUnit`, and reconcile against official invoices.

Notably, **audio duration = 60 seconds does not mean the TTS provider received 60 seconds of input**; TTS input is text, and output duration depends on voice, speed, and punctuation. Measure audio output duration separately if needed by the business.

## 14. Custom Metrics for Audio Workflow Quality

Model call observations are valuable, yet cannot answer on their own: how long was the audio file, did decoding succeed, was the transcript accurate, and was the synthesized TTS audio playable?

You can design low-cardinality application metrics:

| Custom Application Metric | Unit | Purpose |
| --- | --- | --- |
| `app.audio.stt.upload.bytes` | Bytes | Size of uploaded file |
| `app.audio.stt.input.duration` | Seconds | Determined audio duration |
| `app.audio.stt.transcript.chars` | Characters | Transcript length, not content |
| `app.audio.stt.empty.results` | Events | Empty STT results |
| `app.audio.tts.output.bytes` | Bytes | Size of generated audio |
| `app.audio.tts.output.duration` | Seconds | Audio duration after decoding |
| `app.audio.tts.first.chunk` | Seconds | Stream TTFC |
| `app.audio.tts.stream.cancelled` | Events | Cancelled streams |
| `app.audio.pipeline.duration` | Seconds | End-to-end pipeline latency |
| `app.audio.processing.errors` | Events | Decode, validation, and storage errors |
| `app.audio.provider.cost.estimated` | Currency unit | Estimated cost from valid pricing and usage |

These are **suggested names**, not Spring AI auto-generated metrics. Some systems may avoid exporting `transcript.chars` due to privacy policies; align with your data governance rules.

**Measure audio duration using a proper decoder/metadata parser**, not by dividing byte size by an arbitrary constant. Compressed audio (MP3, Opus, etc.) often uses variable bitrates, so file size alone does not yield exact duration.

**Never read audio from `Resource` a second time** just to emit metrics if the underlying stream is single-read. Extract metadata at upload/ingestion time and pass the intact `Resource` to the model.

## 15. Quality Evaluation: Good Latency Is Not Enough

Model observability does not equal quality evaluation. Both directions need dedicated criteria:

**STT – checking transcripts**

- **WER (Word Error Rate):** count substitutions, deletions, and insertions relative to a reference transcript, divided by total reference words.
- **CER (Character Error Rate):** same calculation at character level, helpful for languages or tokenization edge cases.
- **Proper nouns / numbers:** order IDs, monetary amounts, dates, and product names typically require targeted checks.
- **Diarization:** if the model supports speaker segmentation, measure speaker attribution and timestamp accuracy separately.
- **Multilingual / Vietnamese:** normalization rules for punctuation, spelled-out numbers, and digits may be needed prior to comparison.

**TTS – checking synthesized audio**

- Valid file, playable, matching expected output sample rate/codec.
- Pronunciation of Vietnamese, tonal marks, proper nouns, symbols, and currency amounts.
- Naturalness and clarity via human evaluators or appropriate test suites.
- No truncated sentences, unwanted artifacts, or end-of-stream glitches.
- TTFC latency, total duration, and smooth continuous playback experience.

```text
Example STT reference: "The Premium plan is eligible for a refund within seven days."
STT candidate:          "The Premium plan is eligible for a refund within three days."

Audio model call: success
Transcript non-empty: yes
Factual content: WRONG (seven -> three)
```

A `gen_ai.client.operation` span cannot detect this semantic transcript error. If an inaccurate STT transcript feeds into RAG or tool calling, downstream answer quality can degrade even when every span completes with zero exceptions.

## 16. Tracing Across STT → RAG → TTS

A complete voice pipeline can be modeled as:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Audio Upload/API
    participant S as TranscriptionModel
    participant R as Retriever / ChatModel
    participant T as TextToSpeechModel
    participant O as Observability
    U->>A: Audio
    A->>A: Validate codec, duration, permissions
    A->>S: Audio Resource
    S-->>A: Transcript
    A->>R: Question / transcript
    R-->>A: Text answer + context
    A->>T: Text to synthesize
    T-->>A: Audio bytes or Flux
    A-->>U: Output audio
    S-->>O: gen_ai.client.operation: transcription
    R-->>O: Retrieval / Chat spans
    T-->>O: gen_ai.client.operation: text_to_speech
    A-->>O: Upload / end-to-end timer
```

When comparing latency, break down by stage:

| Stage | Key Metrics | Failure Modes |
| --- | --- | --- |
| Upload/decode | Bytes, duration, decode failures | Unreadable audio |
| Transcription | Model latency, API errors, test WER | Wrong or empty transcript |
| Retrieval | Query embedding, vector store latency, relevance | Missing context |
| Chat | Chat latency, tokens, and groundedness | Ungrounded answer |
| TTS | Model latency, TTFC, format, and byte output | Unplayable audio |
| Delivery | Network/upload/storage latency | Model succeeds yet user hears nothing |

In traces, if STT takes 3 s, RAG takes 1 s, and TTS takes 2 s, total user wait time may exceed 6 s due to upload, postprocessing, and delivery; or steps may overlap. Never compute total latency by blindly summing every span, as spans may be nested.

## 17. Security: Audio and Transcripts Are Not Logged by Default

Audio and transcripts often contain sensitive information: voices, personal names, phone numbers, account numbers, or meeting contents.

Per Spring AI 2.1.0 documentation:

```properties
# Text content used for speech synthesis (TTS):
spring.ai.audio.speech.observations.log-text=false

# Text transcribed from audio (STT):
spring.ai.audio.transcription.observations.log-transcript=false
```

Both default to `false`. Spring AI explicitly states that transcription audio inputs **are not described by filename** and the observation handler **does not read audio content**; TTS audio outputs are likewise not emitted verbatim by default instrumentation.

**Never enable `log-transcript=true` or `log-text=true` in production just to obtain latency metrics.** Those properties control content logging, not timer execution.

Recommendations:

- Never put transcripts, filenames, client device paths, audio URLs, or binary payloads into metric tags.
- Keep correlation IDs in access-controlled traces/logs with enforced retention limits.
- Audit custom loggers, HTTP debug logs, and exception handlers to ensure sensitive payloads are not leaked unintentionally.
- If storing audio samples for QA, enforce proper authorization, encryption, retention policies, and deletion workflows.
- For multi-tenant workloads, guarantee logs do not expose content across tenants.
- Avoid attaching file paths as span attributes unless necessary, as they can reveal device layout or user identities.

## 18. Testing Observability by Version

A practical test suite should separate **contract tests**, **integration tests**, and **end-to-end tests**.

### Test A – Contract Test Without Calling a Provider

Verify wrapper instrumentation on model success and failure:

- Stub `TranscriptionModel` to return a transcript.
- Stub `TextToSpeechModel` to return sample bytes to test byte counting.
- Verify `app.audio.model.boundary` records `operation` and `outcome` accurately.
- Verify validation rejects empty inputs before reaching the model call.

JUnit 5 + Mockito example for the TTS wrapper from section 9:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.*;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.ai.audio.transcription.TranscriptionModel;
import org.springframework.ai.audio.tts.TextToSpeechModel;

class ObservedAudioOperationsTest {

    @Test
    void countsSuccessfulTtsBoundary() {
        TextToSpeechModel model = mock(TextToSpeechModel.class);
        TranscriptionModel stt = mock(TranscriptionModel.class);
        when(model.call("Hello"))
                .thenReturn(new byte[]{1, 2, 3, 4});

        try (SimpleMeterRegistry meters =
                     new SimpleMeterRegistry()) {
            var service = new ObservedAudioOperations(
                    stt, model, meters);

            byte[] audio = service.synthesize("Hello");
            assertEquals(4, audio.length);

            var timer = meters.find("app.audio.model.boundary")
                    .tag("operation", "text_to_speech")
                    .tag("outcome", "success")
                    .timer();
            assertEquals(1L, timer.count());
        }
    }
}
```

This tests **custom wrapper instrumentation**; it does not prove built-in Spring AI provider instrumentation emits `gen_ai.client.operation`.

### Test B – Integration Test with a Real Provider

1. Record the Spring AI/BOM version and model implementation.
2. Enable Micrometer/Actuator and required sampling/exporters.
3. Use a benign audio sample **containing no personal data** and a simple TTS sentence.
4. Invoke `transcribe(...)` and `call(...)` with valid inputs.
5. Confirm business output returned, keeping "API success" as a separate assertion.
6. Verify `gen_ai.client.operation` for `transcription`/`text_to_speech` in Actuator and Prometheus.
7. Inspect spans and trace context; check actual model/provider tags.
8. Check whether token usage appears; if missing, record `USAGE_UNAVAILABLE` rather than failing the whole test.
9. Verify default logs contain neither transcripts nor TTS text.
10. Record versions, configs, audio length, latency, telemetry results, cost, and errors.

### Test C – Streaming

- Run against a provider supporting streaming in your version.
- Confirm subscription triggers the operation.
- Measure TTFC and total duration; confirm the streaming span does not close on the first chunk.
- Trigger client-side cancellation; verify span/timer completes with the signal and connection resources are released.
- Verify `gen_ai.request.stream` appears as `true` when supported.
- Never assume a model supports streaming solely because a shared interface declares the method.

### Sample Test Matrix

| Version | Provider | Operation | Mode | API | Observation | Export | Usage | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2.0.2 | OpenAI | TTS | call | Not tested | Docs note support | Not tested | Not tested | Milestone adding observations |
| 2.0.2 | ElevenLabs | TTS | call | Not tested | Docs note support | Not tested | Not tested | Verify live export |
| 2.1.0 | Google GenAI | TTS | call | Not tested | Docs note support | Not tested | Not tested | Verify model options |
| 2.1.0 | Google GenAI | STT | call | Not tested | Docs note support | Not tested | Not tested | Verify audio formats |
| 2.1.0 | Qxotic jinfer | STT | call | Not tested | Not in obs support list | Not tested | Not tested | Add app-layer timing if missing |
| 2.1.x snapshot | Provider-dependent | STT | stream | Not tested | Implementation-dependent | Not tested | Not tested | Do not assume stable compatibility |

**This table is an illustrative test plan, not executed results.** Replace "Not tested" with `PASS/FAIL/NOT_SUPPORTED/UNKNOWN` **only after inspecting live logs/metrics/spans**. Never infer test results from docs without calling the model.

## 19. Regression: Upgrading Spring AI or Switching Providers

Suppose a system runs Spring AI 2.0.2 with OpenAI TTS, then upgrades to 2.1.0 and adds Google GenAI STT. If audio operation counts jump on dashboards, it may reflect **broader instrumentation coverage**, not higher user traffic or increased errors.

Changes to isolate separately:

| Change | Potential Effect | How to Distinguish |
| --- | --- | --- |
| Spring AI version | New series emitted or measurement semantics changed | Compare changelogs, versions, and metric outputs |
| Provider adapter | Telemetry and usage availability differ | Tag provider/model, run identical benchmarks |
| Model/deployment | Latency, accuracy, and tokens differ | Keep dataset/options constant |
| Audio codec/duration | Input length and decode time shift | Record duration/format at the app layer |
| TTS voice/speed | Output audio duration shifts | Stratify benchmarks by voice/options |
| Streaming mode | Timer spans until completion/cancel | Track mode, TTFC, total stream duration |
| Exporter/sampling | Data appears/disappears | Inspect registry, endpoints, sampling |
| Request retries | Inflates model call count and cost | Track attempts vs. logical request IDs |

### Hypothetical Data Example

| Metric | Pipeline A | Pipeline B |
| --- | ---: | ---: |
| STT p95 model latency | 2.4 s | 2.0 s |
| STT WER on benchmark set | 11% | 14% |
| TTS TTFC | 600 ms | 350 ms |
| TTS total stream duration | 5.3 s | 6.1 s |
| Token usage completeness | 80% calls | 45% calls |
| Estimated cost per 100 requests | 0.75 USD | 0.90 USD |

All values are **hypothetical**. Pipeline B starts audio sooner yet degrades STT accuracy and increases cost; never judge solely on one p95 or span count.

A sound comparison method: keep audio fixtures, text inputs, language, noise level, options, concurrency, and load conditions fixed; measure quality, model latency, TTFC, end-to-end latency, and usage completeness separately. When upgrading versions and providers together, test each change independently to isolate root causes.

## 20. Audio Observability Troubleshooting Playbook

| Symptom | Hypothesis | First Check |
| --- | --- | --- |
| STT returns transcript but no `transcription` span | Uninstrumented provider or exporter issue | Version/provider, registry, and `/actuator/metrics` |
| TTS model call has span, token usage empty | Provider omits tokens or adapter drops usage | Response metadata, billing, and API docs |
| TTS plays audio yet `seconds_count` < chunk count | One stream equals one operation | Count subscriptions, not chunks |
| TTS p95 high despite fast audio start | Timer covers full stream | Measure TTFC separately |
| STT fast, users wait long | Slow upload/codec decode or storage | End-to-end trace, upload timer |
| Token usage jumps after upgrade | Semantics or provider changed | Compare versions and token types; avoid double counting |
| No transcript visible in trace | Content logging defaults to off | Security choice, not a bug |
| Many HTTP spans, missing GenAI span | HTTP instrumentation ≠ model instrumentation | Inspect model bean/adapter |
| STT WER rises while latency drops | Faster model misrecognizes words | Evaluate on golden audio set |
| Streaming cancellations inflate errors | Cancellations classified as failures | Separate `CANCELLED` from `ERROR` |
| Call counts rise after version upgrade | Newly emitted observations or extra retries | Compare logical requests vs. provider attempts |
| Usage missing while costs still rise | Billed by duration/characters or missing metric | Provider invoice and app usage |

**Short workflow:**

1. Capture request/trace ID and Spring AI/provider/model versions.
2. Confirm API success, valid output, and call/stream mode.
3. Check instrumentation support in the matching version's documentation.
4. Inspect runtime metrics/spans and exporter health.
5. Compare model duration against upload/preprocess/postprocess/delivery.
6. Verify usage availability and billing units.
7. Compare transcript/audio quality against the golden dataset.
8. Tag root cause as `PROVIDER / APPLICATION / EXPORT / QUALITY / UNKNOWN` and verify after remediation.

## 21. Practice Exercises

1. **Support scope:** why can a provider implement `TextToSpeechModel` yet emit no `gen_ai.client.operation` from Spring AI?
2. **Version comparison:** between 2.0.2 and 2.1.0, which audio providers are documented as supporting observations? How do you verify in runtime?
3. **PromQL:** write a query computing STT request rate by provider, excluding TTS, chat, and embeddings.
4. **Streaming:** a TTS stream plays first audio after 300 ms and finishes after 8 s. Which metric captures "early playback," and which captures total duration?
5. **Usage:** a provider emits no token counter for STT while still billing per minute. Why must you not conclude it is free?
6. **Privacy:** why are `log-transcript=false` and `log-text=false` appropriate defaults? How do you debug without logging content?
7. **Calculation:** a job processes 180 audio minutes at a hypothetical rate of 0.004 USD/minute. Compute the hypothetical cost and describe factors that could make the real invoice differ.
8. **Tracing:** diagram spans from audio upload → STT → RAG → TTS → delivery. Which spans belong to model instrumentation, and which require custom app instrumentation?
9. **STT quality:** a transcript turns "7 million" into "70 million". Why does a successful model call not prove output correctness?
10. **TTS output:** why does a non-empty `byte[]` not guarantee playable audio with the expected voice/codec?
11. **Regression:** version B has faster STT but worse WER. Propose release acceptance criteria.
12. **Test matrix:** design a table covering version × provider × STT/TTS × call/stream × metrics/usage. Which label should be used prior to testing?
13. **Cancellation:** a client cancels a stream at second 2. Should it be recorded as a provider error and an 8 s duration? Why or why not?
14. **Cardinality:** why should `audioFilePath`, transcripts, or request IDs never be metric labels?
15. **Instrumentation fallback:** write a unit test mocking TTS returning 10 bytes, asserting the app timer records without claiming GenAI model observations work.

## References

- [Spring AI 2.1.0 – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): TTS/STT provider scope, `gen_ai.client.operation`, `gen_ai.client.token.usage`, streaming, and safe logging properties.
- [Spring AI – Upgrade Notes: 2.0.2](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): milestone adding observations for OpenAI TTS/STT and ElevenLabs TTS.
- [Spring AI 2.1.0 – Audio Transcription API](https://docs.spring.io/spring-ai/reference/api/audio/transcriptions.html): `TranscriptionModel`, `AudioTranscriptionPrompt`, and `AudioTranscriptionResponse`.
- [Spring AI 2.1.0 – Text-to-Speech API](https://docs.spring.io/spring-ai/reference/api/audio/speech.html): `TextToSpeechModel`, responses, options, providers, and streaming.
- [Spring AI – Migration to shared TTS interfaces](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/text-to-speech.html): migrating legacy classes to `TextToSpeechModel` and option signature notes.
- [Spring AI 2.1.x – Metrics Reference](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/observability/metrics.html): Prometheus timer/counter names and operation tag filtering.
- [Spring Boot – Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `MeterRegistry`, Prometheus export, and histograms.
- [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracing, sampling, and correlation.

> **Version and Verification Note:** This article is based on Spring AI 2.1.0 documentation and cross-referenced against the 2.0.2 upgrade milestone; snapshot pages are cited solely to explain potential API and streaming differences across versions. Java snippets, hypothetical audio data, cost tables, and custom metrics have not been compiled/run against live providers. To confirm instrumentation works in your project, execute integration tests with the corresponding model, registry, and exporter; domain Content QA is a separate workflow step.
