# Using Transformers Models via ONNX and Preparing Inference Resources

Spring AI can generate embeddings directly inside a Java application using `TransformersEmbeddingModel`. This implementation runs a sentence transformer model exported to ONNX format via ONNX Runtime and Deep Java Library (DJL) dependencies. As a result, the application can generate vectors locally without sending every passage to a remote embedding service.

To deploy it, you need two mutually compatible artifacts: the `model.onnx` model file and the `tokenizer.json` tokenizer file. A Python tool such as `optimum-cli` is used during the model export step; at runtime, Spring AI loads the exported artifacts inside the Java environment. After preparing the model, you must configure resource URIs, caching, tokenizer options, CPU/GPU devices, and sufficient compute capacity for inference.

In the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, using Transformers via ONNX fits scenarios where you want control over where embeddings run, reduced reliance on external APIs, or compliance with requirements keeping data inside organizational infrastructure. Retrieval quality still depends on the model, chunking strategy, data, and metrics; running locally does not automatically improve embeddings.

## 1. ONNX Inference Architecture in Spring AI

ONNX (*Open Neural Network Exchange*) is a machine learning model representation format that compatible runtimes can execute. ONNX is not a specific embedding model, nor does it decide how your application splits text or stores vectors.

For Transformers embeddings, the processing flow can be illustrated as follows:

```mermaid
flowchart TD
    A["Input text"] --> B["Tokenizer: tokenizer.json"]
    B --> C["Token IDs, attention mask"]
    C --> D["ONNX Runtime executes model.onnx"]
    D --> E["Model output tensor"]
    E --> F["TransformersEmbeddingModel processes result"]
    F --> G["Embedding vector"]
    G --> H["VectorStore or application"]
```

Spring AI provides `TransformersEmbeddingModel`, an implementation of `EmbeddingModel`. According to Spring AI documentation, this implementation uses sentence transformer models exported to ONNX; DJL and the Microsoft ONNX Java Runtime participate in loading the tokenizer, executing the model, and computing embeddings.

Core components:

| Component | Role | Artifacts / resources required |
|---|---|---|
| Sentence Transformer | Pre-trained model that generates sentence or passage representations. | Base model plus model card, revision, and license details. |
| Tokenizer | Converts text into token IDs and required input tensors. | `tokenizer.json` and matching tokenization settings. |
| ONNX model | Computation graph representation for runtime execution. | `model.onnx`, occasionally accompanied by external data files. |
| ONNX Runtime | Executes the ONNX graph on CPU or a supported execution provider. | Native runtime compatible with OS, architecture, and device. |
| TransformersEmbeddingModel | Bridges ONNX resources with Spring AI's `EmbeddingModel`. | Spring AI Transformers starter or library and configuration. |
| Resource cache | Stores resources downloaded from remote URIs on the host machine. | Cache directory with adequate disk space and read/write permissions. |

This differs from calling a remote embedding API: once the model and tokenizer are present on the machine, text is processed inside the application process without sending data to an external embedding endpoint. If the model is downloaded from Hugging Face or an artifact server at startup, initial resource loading still requires network access; you can bundle artifacts internally or use `file:`/`classpath:` URIs to control distribution.

## 2. Selecting a Suitable Transformers Model

Not every Transformer model is suitable for generating sentence embeddings. Choose a model designed or evaluated for text embeddings, such as models in the Sentence Transformers family. A language model that merely outputs hidden states does not automatically produce sentence vectors with good retrieval quality.

Before exporting a model, verify:

- **Task:** Was the model trained for semantic similarity, retrieval, or sentence embeddings?
- **Language:** Does the model support the language of your documents and queries, including Vietnamese and domain terminology if needed?
- **Dimensions:** Does the output vector dimensionality fit your storage capacity and vector schema?
- **Input limit:** How many tokens does the model accept at most; will long texts be truncated or should they be chunked first?
- **Tokenizer:** Does the tokenizer match the exact model revision and include any special config required by the model?
- **Output format:** Do the output tensor name and shape match `TransformersEmbeddingModel` settings?
- **License and provenance:** Does the model license permit your deployment use case, and can you verify the downloaded artifacts?

Some models such as E5 require task prefixes—for example, `query:` for search queries and `passage:` for indexed content. Such conventions are properties of the model. The application must apply the model card's instructions consistently across both flows; do not assume `TransformersEmbeddingModel` automatically prepends prefixes.

When changing models, revisions, or preprocessing, the new vectors may belong to a different embedding space. Do not mix vectors from old and new models in the same index and expect distances to remain meaningful. Plan to regenerate embeddings and update the index whenever changing these settings.

## 3. Exporting the Model and Tokenizer to ONNX

Spring AI documentation guides using `optimum-cli` to export a Hugging Face model. The example below uses `sentence-transformers/all-MiniLM-L6-v2` for illustration; select a model suited to your system's data and requirements.

### 3.1. Preparing the Export Environment

The export process uses Python as an artifact-preparation tool. Create an isolated environment so export packages do not affect your Java runtime environment.

Example on Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install optimum onnx onnxruntime sentence-transformers
```

On Linux or macOS, create and activate the environment with:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install optimum onnx onnxruntime sentence-transformers
```

If PowerShell blocks script activation, follow the Python/PowerShell execution policy for your development environment; do not weaken machine-wide security policies solely to run the example.

### 3.2. Exporting the Model

Run the command:

```bash
optimum-cli export onnx \
  --model sentence-transformers/all-MiniLM-L6-v2 \
  onnx-output
```

On PowerShell, you can write the command on a single line:

```powershell
optimum-cli export onnx --model sentence-transformers/all-MiniLM-L6-v2 onnx-output
```

The output directory in this example contains primary artifacts such as:

```text
onnx-output/
├── model.onnx
└── tokenizer.json
```

Some models or export options generate additional configuration files, vocabularies, or external data files. Keep all files required by the model; do not copy only `model.onnx` if the graph references external assets.

### 3.3. Verifying Artifacts Before Integrating into the Application

Before configuring Spring Boot, verify:

1. The export command completed without errors.
2. `model.onnx` exists, has a reasonable file size, and opens cleanly in an ONNX inspection tool.
3. `tokenizer.json` comes from the exact same model and revision as the ONNX model.
4. The model's output node name matches your Spring AI configuration.
5. The model produces vectors with the expected dimensions on a few sample sentences.
6. Semantically similar sentences tend to be closer than unrelated sentences on a small test set suited to your language and domain.

A successful export only confirms that ONNX artifacts were created. It does not prove embedding quality is adequate for your application's corpus. Retrieval quality must be evaluated separately using a labeled query set.

## 4. Adding the Transformers Dependency to Spring Boot

With Spring Boot, the convenient approach is using the starter:

**Maven**

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-transformers</artifactId>
</dependency>
```

**Gradle**

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-transformers'
}
```

Use the Spring AI BOM to manage artifact versions consistently with the Spring AI release your application adopts. Avoid specifying mismatched versions between the starter and core Spring AI libraries.

In the current configuration, the embedding model is selected via the top-level property `spring.ai.model.embedding`. Set its value to `transformers` to enable this auto-configuration:

```properties
spring.ai.model.embedding=transformers
```

Current Spring AI documentation notes that `spring.ai.embedding.transformer.enabled` has been removed; do not use that legacy property to toggle the implementation. Starter and property names can change across Spring AI lines, so verify against the documentation for your exact BOM before upgrading.

## 5. Configuring the Model and Tokenizer

Spring AI supports configuring URIs for the ONNX model and tokenizer via `spring.ai.embedding.transformer.*` properties. Resources can be referenced via `classpath:`, `file:`, or `https:`.

Example packaging both files inside application resources:

```text
src/main/resources/
└── models/
    └── all-MiniLM-L6-v2/
        ├── model.onnx
        └── tokenizer.json
```

`application.properties` configuration:

```properties
spring.ai.model.embedding=transformers

spring.ai.embedding.transformer.onnx.model-uri=classpath:/models/all-MiniLM-L6-v2/model.onnx
spring.ai.embedding.transformer.tokenizer.uri=classpath:/models/all-MiniLM-L6-v2/tokenizer.json

spring.ai.embedding.transformer.cache.enabled=true
spring.ai.embedding.transformer.cache.directory=${SPRING_AI_MODEL_CACHE:${java.io.tmpdir}/spring-ai-onnx-model}
spring.ai.embedding.transformer.metadata-mode=NONE
```

When the model and tokenizer are packaged inside the application, `classpath:` URIs ship them alongside the application artifact. When using HTTPS URLs, the resource cache downloads and stores a local copy so subsequent runs avoid repeated downloads. Configure a stable, writable cache directory, especially in containers or multi-replica deployments.

If downloading the model directly from Hugging Face, Spring AI documentation illustrates configuring an E5 model as follows:

```properties
spring.ai.embedding.transformer.onnx.model-uri=https://huggingface.co/intfloat/e5-small-v2/resolve/main/model.onnx
spring.ai.embedding.transformer.tokenizer.uri=https://huggingface.co/intfloat/e5-small-v2/raw/main/tokenizer.json
```

For production environments, pin artifact revisions and verify checksums rather than depending on a mutable branch like `main`. You can fetch models in a build/deploy pipeline, verify provenance, and distribute them through an internal artifact repository.

### 5.1. Notable Configuration Properties

| Property | Meaning | Notes |
|---|---|---|
| `spring.ai.model.embedding` | Selects the embedding model auto-configuration; use `transformers` for this implementation. | Top-level model selector property in current configuration. |
| `spring.ai.embedding.transformer.onnx.model-uri` | URI of the ONNX model file. | Must point to an exported model compatible with the tokenizer. |
| `spring.ai.embedding.transformer.tokenizer.uri` | URI of `tokenizer.json`. | Use the tokenizer matching the same model and revision. |
| `spring.ai.embedding.transformer.onnx.model-output-name` | Name of the output node used to compute embeddings. | Defaults to `last_hidden_state`; change if the model uses a different output name. |
| `spring.ai.embedding.transformer.tokenizer.options` | Tokenizer options such as padding, truncation, max length, and stride. | Choose based on the model and chunking strategy. |
| `spring.ai.embedding.transformer.cache.enabled` | Enables/disables caching of remote resources. | Enabled by default in current configuration. |
| `spring.ai.embedding.transformer.cache.directory` | Directory where cached resources are stored. | Defaults to `${java.io.tmpdir}/spring-ai-onnx-model`. |
| `spring.ai.embedding.transformer.onnx.gpu-device-id` | GPU device ID used for ONNX execution. | Applies only when non-negative and a compatible GPU runtime is installed. |
| `spring.ai.embedding.transformer.metadata-mode` | Controls how Document content/metadata is included in the embedding. | Defaults to `NONE`; confirm how the implementation handles metadata. |

## 6. Preparing Inference Resources

Running models locally gives you control over data and infrastructure, yet the application must provision its own resources to load the model, construct tensors, and run inference. Account for disk storage, memory, CPU/GPU, thread counts, and concurrency.

### 6.1. Disk Space and Cache

ONNX files can be much larger than your application JAR. Provision disk space for:

- `model.onnx` and any accompanying external data files.
- `tokenizer.json` and required configuration files.
- Cached downloads fetched from remote URIs.
- Model versions deployed concurrently during upgrades or rollbacks.
- Logs, temporary files, and other application components.

Do not place important caches inside ephemeral temporary directories wiped on container restart if that forces the application to re-download the model at every startup. Pick a persistent path, ensure the Java process has read/write permissions, and monitor available disk space.

When upgrading a model or tokenizer, version them together as an artifact bundle. Stale cache entries can cause the application to keep loading unintended artifacts if paths or cache policies are not managed cleanly. Consider versioned cache directories per model and verify dimensions after startup.

### 6.2. CPU and Memory

CPU is a practical default for initial testing. Speed depends on CPU architecture, core count, vector dimensions, sequence length, batch size, and concurrent requests. No single RAM or core configuration fits every model.

When budgeting resources, measure:

- Memory required to load the model and initialize the ONNX session.
- Memory for the tokenizer, token IDs, attention masks, and intermediate tensors.
- Memory growth as batch size and sequence length increase.
- CPU utilization and latency under concurrent requests.
- Native memory allocated by ONNX Runtime outside the Java heap.

Do not rely solely on JVM `-Xmx` to conclude the process has enough memory. Monitor heap, native memory, and process RSS during startup, warm-up, and peak load.

### 6.3. GPU and ONNX Runtime GPU

Spring AI allows specifying a GPU device ID via property:

```properties
spring.ai.embedding.transformer.onnx.gpu-device-id=0
```

To use a GPU, add the ONNX Runtime GPU dependency matching your environment's CUDA and driver versions:

```xml
<dependency>
    <groupId>com.microsoft.onnxruntime</groupId>
    <artifactId>onnxruntime_gpu</artifactId>
</dependency>
```

Manage the GPU runtime version according to the ONNX Runtime and CUDA installation guidelines. Setting `gpu-device-id` alone does not install missing drivers, CUDA libraries, or native providers. If the environment does not support GPU execution, omit the property or leave the default `-1` to run on CPU.

GPUs pay off when the model and inference load are large enough to amortize data-transfer overhead and execution provider initialization. For small models or low batch sizes, CPU may be preferable for simplicity and total cost. Measure throughput and p95 on the same dataset instead of assuming GPU is always faster.

### 6.4. Batch Size, Concurrency, and Input Length

Larger batches can improve throughput across multiple passages, but they also increase tensor allocation and memory consumption. When a batch contains sequences of varying lengths, the tokenizer may need padding to produce uniformly shaped tensors.

Control the following:

- Number of texts per batch.
- Maximum token count after tokenization.
- Number of concurrent batches.
- Concurrency limits on endpoints or ingestion workers.
- Timeouts, queuing, and backpressure under rising load.

Increase batch size or concurrency incrementally while tracking throughput, p50/p95 latency, and RSS. When approaching resource limits, reduce concurrency or shrink batch sizes; avoid letting simultaneous large requests trigger OOM failures.

## 7. Tokenization, Padding, and Truncation

The tokenizer must match the model. It transforms text into tensors such as token IDs and attention masks in the shape expected by the ONNX graph. Misconfiguration can trigger tensor shape errors or degrade embedding quality.

Common options include:

| Option | Role | Impact |
|---|---|---|
| `addSpecialTokens` | Adds special tokens according to model rules. | Often required for the model to interpret inputs properly. |
| `modelMaxLength` | Declares the model's maximum length limit. | Helps enforce token bounds. |
| `truncation` | Cuts off tokens exceeding the limit. | Prevents oversized inputs, though important content may be lost. |
| `padding` | Pads shorter sequences so batch tensors share equal length. | Required for batches containing variable-length texts. |
| `maxLength` | Sets maximum length for inputs after tokenization. | Must align with model limits and chunking strategy. |
| `stride` | Overlapping tokens when applying sliding-window splitting/truncation. | Preserves context at the cost of processing more tokens. |

Example enabling padding:

```properties
spring.ai.embedding.transformer.tokenizer.options.padding=true
```

If you encounter the error `Supplied array is ragged`, check padding configuration for batches with varying sequence lengths. Do not enable truncation blindly: if long text is cut off past the section containing the answer, the resulting vector may fail to represent the full meaning. Chunk documents structurally first, then set token limits per chunk.

## 8. Output Nodes and ONNX Model Compatibility

Spring AI currently defaults the output node name to `last_hidden_state`. Some ONNX-exported models use a different name, such as `token_embeddings`. If the model lacks the output node Spring AI looks for, the application may throw an error during model initialization.

You can configure the output name per model:

```properties
spring.ai.embedding.transformer.onnx.model-output-name=token_embeddings
```

Do not pick an output name simply because it appears in a list. Inspect the model documentation, ONNX graph structure, and how `TransformersEmbeddingModel` consumes the output tensor. Selecting the wrong tensor can allow startup to succeed while producing vectors with unexpected shapes or semantics.

Some models larger than 2 GB are exported in two parts, such as `model.onnx` and `model.onnx_data` (external data). The external data file must reside where ONNX Runtime can locate it alongside the model. Current Spring AI documentation notes resource-loading limitations for this case; under the documented setup, `model.onnx_data` must be placed in the working directory of the running Spring Boot application. Verify guidance for your exact Spring AI and ONNX Runtime versions before deploying large models of this kind.

## 9. Using EmbeddingModel in the Application

Once auto-configuration registers the bean, services simply inject `EmbeddingModel` and call the standard API. For example:

```java
import java.util.List;

import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Service;

@Service
public class LocalEmbeddingService {

    private final EmbeddingModel embeddingModel;

    public LocalEmbeddingService(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public float[] embed(String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Text must not be blank");
        }
        return embeddingModel.embed(text);
    }

    public List<float[]> embedBatch(List<String> texts) {
        return embeddingModel.embed(texts);
    }
}
```

Business logic does not need to know whether ONNX Runtime executes on CPU or GPU. However, deployment settings such as cache paths, model URIs, tokenizer options, output names, and device IDs still need environment-specific configuration management.

When using `VectorStore`, you can typically let the vector store invoke the configured `EmbeddingModel` during `Document` ingestion and search. Avoid pre-embedding manually and then passing documents to `VectorStore.add` if the vector store also performs embedding, as that can run inference twice on the same data.

## 10. Pre-Production Testing

An ONNX model that initializes successfully is not enough to declare the application production-ready. Validate across these layers:

| Test layer | Scope | Expected outcome |
|---|---|---|
| Resources | Model and tokenizer exist, load cleanly, and match the expected version. | No URI errors, cache failures, or missing files. |
| Runtime init | ONNX session initializes on the target device. | App starts and runtime reports no missing native providers. |
| Inputs | Empty text, normal text, Vietnamese text, long strings, and variable-length batches. | Tokenizer enforces configured limits cleanly. |
| Outputs | Dimensions, vector count, and numeric values. | Consistent dimensions, no NaN or Infinity values. |
| Quality | Labeled queries with known relevant passages. | Recall/precision meet application targets. |
| Performance | Warm-up, single requests, batches, and concurrent load. | Latency, throughput, and RSS stay within budget. |
| Restart | Stop and restart the application with an existing cache. | Model reloads properly without unnecessary re-downloads. |

Include a warm-up step with a few representative texts before serving live traffic. The first inference call can be slower due to resource loading, ONNX session creation, and runtime initialization. Measure steady-state post-warm-up performance separately from cold-start time.

## 11. Common Errors and Troubleshooting

| Symptom | Possible cause | Troubleshooting steps |
|---|---|---|
| `Supplied array is ragged` | Batch contains input tensors of differing lengths without tokenizer padding. | Enable `spring.ai.embedding.transformer.tokenizer.options.padding=true`; review tokenizer options. |
| Output `last_hidden_state` not found | ONNX model uses a different output node name. | Inspect the ONNX output nodes and set `spring.ai.embedding.transformer.onnx.model-output-name` accordingly. |
| `Failed to find CUDA shared provider` | GPU configured without `onnxruntime_gpu` or runtime mismatches CUDA. | Check dependency, CUDA version, GPU driver, and device ID; test CPU mode to isolate. |
| Unable to load model or tokenizer | Wrong URI, network/TLS/proxy block, non-writable cache, or missing artifact. | Verify URI from runtime environment, cache directory permissions, and artifact reachability. |
| `model.onnx_data` error | Model over 2 GB uses external data that runtime cannot locate. | Check external data placement and Spring AI / ONNX Runtime compatibility guidance. |
| Vector dimension mismatches schema | Model or revision changed while old vector schema was not updated. | Check output dimensions at startup and follow re-embedding/migration plan. |
| Poor retrieval results | Model unsuited to language/task, wrong prefixes, or poor chunking/tokenizer options. | Check model card, preprocessing, and benchmark against labeled queries. |
| First call is too slow | Model loading, session creation, and warm-up occur on first invocation. | Trigger warm-up during startup and use a persistent cache. |
| App runs out of memory under load | Batch size, sequence length, or concurrency too high; native runtime allocates extra memory. | Reduce batch/concurrency, monitor RSS, and size resources for workload. |

## 12. Deployment Checklist

- [ ] Select a sentence embedding model suited to your language and query types.
- [ ] Verify model card, license, revision, and artifact checksums.
- [ ] Export the model to ONNX and keep the matching `tokenizer.json`.
- [ ] Verify the output node name and vector dimensions.
- [ ] Add `spring-ai-starter-model-transformers` and align versions with the Spring AI BOM.
- [ ] Set `spring.ai.model.embedding=transformers`.
- [ ] Configure model URI, tokenizer URI, and cache directory for the environment.
- [ ] Choose CPU or install a CUDA-compatible GPU runtime before setting a GPU device ID.
- [ ] Configure padding, truncation, and max length to match the model and chunking strategy.
- [ ] Validate native memory, RSS, disk usage, batch size, and concurrency.
- [ ] Warm up the model and measure latency after loading completes.
- [ ] Evaluate retrieval against a labeled query set prior to release.
- [ ] Establish a procedure for model swaps, data re-embedding, and vector schema updates.

## References

- [Spring AI Reference: Transformers (ONNX) Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/onnx.html)
- [Spring AI Reference: Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Hugging Face Optimum: ONNX export](https://huggingface.co/docs/optimum/onnx/usage_guides/export)
- [ONNX Runtime Java](https://onnxruntime.ai/docs/get-started/with-java.html)
