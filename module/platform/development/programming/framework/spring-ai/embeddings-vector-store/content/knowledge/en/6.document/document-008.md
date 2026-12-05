# Distinguishing Text Data from Multimodal Capabilities by Version and Integration

A knowledge base may contain PDFs, Word documents, web pages, photos, audio recordings, and videos. However, the fact that a system can read a file type does not mean an embedding model can directly generate vectors from everything inside that file. You must distinguish **file format**, **extracted content**, and the **data modality that the embedding model actually supports**.

In Spring AI, `Document` typically represents text content with metadata; `EmbeddingModel` generates vectors from text, and `VectorStore` stores/retrieves embedded documents. For PDFs with a text layer, scanned images, audio, or video, the application must choose an appropriate preprocessing step before generating embeddings. If you want to create vectors directly from images or audio, confirm that the provider, model, and integration version expose a corresponding multimodal embedding API.

This lesson helps design pipelines for both text data and multimodal data, avoiding confusion between OCR/caption/transcript and true multimodal embeddings, while keeping document vectors and query vectors inside the same representation space.

## 1. Three Concepts to Distinguish

**File format** describes how data is packaged—such as PDF, DOCX, HTML, PNG, JPEG, WAV, or MP4. One format can hold multiple kinds of content. A PDF may contain text encoded as characters, scanned images, tables, diagrams, or a mix of these.

**Data modality** describes the nature of the content a model ingests—such as text, image, audio, or video. An image file is a format containing image content; a PDF file can contain both text and images. Renaming a file extension or transcoding a file into another container does not automatically change which modality an embedding model supports.

**Embedding** is a numeric vector produced from input as learned by a model. A text embedding model generates vectors from text. A multimodal embedding model may accept multiple input types, or have separate encoders per modality trained so their vectors are comparable in a shared space. This capability depends on the specific model and API.

| Concept | Example | Question to Answer |
|---|---|---|
| File format | PDF, DOCX, JPEG, WAV, MP4 | Which tool does the application use to read or decode the file? |
| Modality | Text, image, audio, video | What kind of data is the content? |
| Embedding capability | Text embedding, image-text embedding, audio embedding | Does the model/API accept this modality and produce vectors compatible with queries? |

For example, a scanned PDF is still a PDF by format, yet every page may contain only images. Running OCR to recognize text and feeding that text into `EmbeddingModel` produces **text embeddings from OCR output**. That differs from sending page images of the PDF to an image embedding model to generate vectors from visual content.

## 2. Standard Text Flow in Spring AI

For documents convertible into text, the common processing flow is:

1. Receive the file and determine its format, source, access permissions, and document version.
2. Extract text content using an appropriate reader or library.
3. Clean the text while preserving useful structure such as headings, sections, tables, and page details.
4. Split content into appropriately sized chunks.
5. Attach metadata to each chunk, such as source URI, page, document type, tenant, effective date, and version code.
6. Send chunks to `VectorStore`; the store uses the configured `EmbeddingModel` to generate vectors and stores them alongside content/metadata.

```mermaid
flowchart TD
    A["PDF / DOCX / HTML / TXT"] --> B["Reader / Parser"]
    B --> C["Text extraction"]
    C --> D["Clean and normalize"]
    D --> E["Chunking"]
    E --> F["Document: text + metadata"]
    F --> G["EmbeddingModel"]
    G --> H["VectorStore"]
    H --> I[("Vector database")]
```

Spring AI provides abstractions for `Document`, document readers, text splitters, `EmbeddingModel`, and `VectorStore`. Exact reader names, dependencies, packages, and configuration depend on the format and Spring AI version. For instance, a reader can extract text from PDF/DOCX; for scanned PDFs, the pipeline requires OCR before converting results into `Document` instances.

### Example Creating a Document from Extracted Content

Suppose an external parser has extracted text from page 4 of a guide document. The application can create a `Document` with metadata and add it to the vector store:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class TextDocumentIndexer {

    private final VectorStore vectorStore;

    TextDocumentIndexer(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    void indexExtractedPage(String text, String sourceUri, int pageNumber) {
        Document document = new Document(
                text,
                Map.of(
                        "source", sourceUri,
                        "page", pageNumber,
                        "modality", "text",
                        "extractor", "pdf-parser"));

        vectorStore.add(List.of(document));
    }
}
```

This example focuses on the boundary between extraction and embedding. In a complete pipeline, split pages into chunks before calling `add`, add document ID and version, and verify extracted content is non-empty. The `page` metadata helps the application point users back to the source location when displaying results.

## 3. Files That Look Like Text but Need Special Handling

Never infer embedding capability solely from the file extension. Inspect the inner content and choose the conversion step accordingly.

| Format or Source | Possible Content | Preprocessing Before Text Embedding |
|---|---|---|
| TXT, Markdown | Plain text, headings, code blocks | Read text, normalize encoding, preserve headings and structure |
| HTML | Text, navigation, scripts, tables | Strip boilerplate, keep titles and source links |
| DOCX | Paragraphs, headings, tables, images, captions | Extract each component; handle embedded images separately if needed |
| PDF with text layer | Text, tables, images | Extract text and page structure; record page numbers |
| Scanned PDF | Page images, possibly no text layer | OCR or image embedding if supported by model/provider |
| CSV, XLSX | Tables and cell values | Convert rows/columns into contextual representations keeping column names and units |
| Email | Headers, body, threads, attachments | Separate searchable parts, store sender/time/source per policy |
| Logs, JSON, XML | Structured fields, codes, and timestamps | Parse structure, keep field names, normalize without corrupting identifiers |

For example, concatenating every cell in a CSV row into a single string without column names causes embeddings to lose the meaning of each value. A better conversion builds labeled text such as `Product ID: A-104; Name: Adapter; Voltage: 12 V`. Keep structured values in metadata or the source system for exact checks and filtering.

For large tables, turning an entire sheet into one paragraph blurs many records together. Define the retrieval unit by row, row group, or business entity, then create a `Document` for each appropriate unit.

## 4. OCR, Captioning, and Transcripts Are Not Multimodal Embeddings

Another model can convert non-text content into text, which is then passed to a standard `EmbeddingModel`. This is a practical strategy when the embedding provider only supports text.

- **OCR:** recognizes text inside images or scanned PDF pages. OCR output is recognized text; recognition errors, layout issues, and reading order can affect retrieval.
- **Captioning:** uses a vision model to generate image descriptions. Caption text can be embedded as text, but undescribed details will be absent from the text vector.
- **Speech-to-text:** transcribes speech into text. Transcripts can be segmented by sentence or time window and fed into text embeddings.
- **Video summarization:** extracts keyframes or video segments, describes visuals, and combines transcripts to produce timestamped text.

These approaches create **text representations of non-text content**. They can support semantic search, yet they do not preserve the full original visual, audio, motion, or layout features.

For example, the caption “a technician replacing a filter in the server room” helps retrieve the photo by topic. However, the caption may omit component color, a code printed on a label, or a small detail in the corner of the frame. If users need to search by those visual details, OCR, a suitable vision model, or true image embeddings are required.

## 5. What Is a True Multimodal Embedding?

Multimodal embedding generates vectors from multiple content types—such as text and image, or audio and video—according to capabilities offered by the model/provider. Two common designs exist:

1. **Shared encoder or shared space:** a model encodes different modalities into vectors inside a space trained for cross-modal comparison. For instance, a text description vector can be compared against image vectors to find images matching a query.
2. **Per-modality encoders:** a model has separate encoders for text, image, or audio. Vectors across modalities can only be compared directly if the provider confirms they were trained in the same space and use matching preprocessing.

An API that accepts images is not automatically an embedding API. A chat/vision model may accept images to answer questions or describe content; that does not mean it outputs embedding vectors compatible with text embeddings. Likewise, a speech-to-text API returns transcripts rather than audio embeddings.

When evaluating a multimodal solution, verify:

- Whether the embedding API directly accepts the required modality.
- Which model IDs and versions support each input type.
- Media formats, MIME types, file sizes, resolutions, durations, and request limits.
- Whether text and media vectors share the same embedding space or must be queried separately.
- Vector dimensions, distance metrics, and normalization rules.
- Batch handling, input errors, timeouts, and rate limits.
- Whether Spring AI provides a corresponding abstraction/provider integration or requires a custom SDK and application-managed adapter.

Do not assume every Spring AI release offers a unified multimodal API across all providers. Actual capabilities depend on the Spring AI release, integration module, provider SDK, and running model ID.

## 6. Distinguishing Capabilities by Version and Integration

An application may span multiple technology layers: Spring AI abstractions, provider SDKs, model endpoints, and vector databases. Each layer has its own release cycle. Therefore, check capabilities for the exact deployed combination rather than relying on product names or examples from another version.

| Layer | What to Verify | Signal Insufficient to Conclude |
|---|---|---|
| Spring AI release | Does an abstraction and module/provider integration exist for the desired embedding type? | Having `EmbeddingModel` does not mean that interface accepts every media type |
| Provider integration | Does the adapter map requests/responses for the required modality? | Having a provider starter does not mean every provider endpoint is integrated |
| Provider API | Does the endpoint/model ID support image/audio/video embeddings or text only? | Having a vision chat API does not mean a multimodal embedding API exists |
| Model version | Do the model tag, revision, and configuration preserve vector size/space? | Two models having the same dimensions does not mean their vectors are directly comparable |
| VectorStore | Do vector writes and searches match the dimensions, modality, and metadata? | Being able to store vectors does not mean the store understands image, audio, or video formats |

Before upgrading, compile a system compatibility matrix:

| Component | Values to Record |
|---|---|
| Spring AI | BOM/release and starter module in use |
| Provider | Provider name, SDK version, endpoint/API version |
| Embedding model | Model ID, revision/tag, input modality, dimensions |
| Preprocessing | Parser/OCR/transcription version, resize/normalization/chunking rules |
| Vector store | Engine/version, table or collection, dimensions, distance metric, index |
| Data | Metadata schema, tenant, source ID, content hash, and index generation |

When upgrading Spring AI or provider SDKs, re-run integration tests for every modality. An API change can affect how media is sent, request field names, response formats, dimensions, or error handling. Never roll out a model change to production merely because the application compiles cleanly.

## 7. Standard Text Embedding Integration in Spring AI

For data converted to text, `EmbeddingModel` and `VectorStore` provide a straightforward integration path. The example below uses text extracted from a scanned image after OCR:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class OcrTextIndexer {

    private final VectorStore vectorStore;

    OcrTextIndexer(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    void indexOcrResult(String recognizedText, String imageUri) {
        Document document = new Document(
                recognizedText,
                Map.of(
                        "source", imageUri,
                        "modality", "text",
                        "derivedFrom", "image",
                        "extractor", "ocr"));

        vectorStore.add(List.of(document));
    }
}
```

The metadata explicitly notes that this text was derived from an image. When a user opens a result, the application can load the source image and show the exact original. If OCR produces multiple text regions, retain bounding box coordinates or page numbers in metadata so the content can be highlighted on the image.

For images described via captions, each caption can be stored as a separate `Document` with `derivedFrom=image` metadata linking back to the image URI. Store both the source and captioning version so embeddings can be regenerated if the captioning model changes.

## 8. Integrating Multimodal Embeddings via a Custom Adapter

If a provider exposes an API to embed images or other modalities directly, yet your Spring AI version lacks a matching adapter, the application can define a dedicated integration gateway. The example below is an **application-defined interface**, not a built-in Spring AI API:

```java
public interface MultimodalEmbeddingGateway {

    float[] embedText(String text);

    float[] embedImage(byte[] imageBytes, String mimeType);
}
```

The implementation calls the provider's official SDK or HTTP API. It must validate media type, size, model ID, authentication, and timeouts, then map the response into a vector. Never construct requests by guessing; follow the exact schema of the deployed API and model.

With this approach, the retrieval flow might look like:

```java
float[] imageVector = gateway.embedImage(imageBytes, "image/jpeg");
mediaVectorRepository.save(
        sourceId,
        imageVector,
        Map.of("modality", "image", "source", sourceUri));

float[] queryVector = gateway.embedText("Which image has a network connection diagram?");
List<MediaMatch> matches = mediaVectorRepository.search(queryVector, filters);
```

`mediaVectorRepository` and `MediaMatch` in this example are application-built abstractions. Spring AI's standard `VectorStore` typically accepts text `Document` instances and invokes `EmbeddingModel` itself; do not stuff image bytes into the text field or assume every implementation accepts pre-computed vectors. If multimodal vectors must be stored directly, use the vector database's native API, a custom repository, or an adapter conforming to the contract provided by your version.

If images can be represented in text via OCR or captioning and that quality meets business needs, `Document` + `VectorStore` is usually simpler. Implement a direct multimodal path only when searching directly on media content delivers clear value and the provider offers a suitable model/API.

## 9. Storing Vectors and Metadata for Multiple Modalities

Storage design should reflect how vectors were produced. Each vector record should carry details identifying which model, modality, and data source generated it.

Metadata fields to consider:

- `sourceId` or URI identifying the original document.
- `modality`: `text`, `image`, `audio`, `video`, or a more specific modality.
- `modelId`, `modelRevision`, and `embeddingVersion`.
- `dimensions` and `distanceMetric`.
- `contentHash` to detect content changes.
- `page`, `timestamp`, `frameIndex`, or coordinate regions when content has a position.
- `tenantId`, `visibility`, `documentVersion`, and access-control attributes.
- `extractorVersion` or `preprocessorVersion` when vectors come from transformed content.

A single table/collection can be shared when all vectors are compared within the same embedding space and share dimensions, metric, and preprocessing rules. If each modality uses a different model or vector space, separate collections/tables—or at minimum separate indexes and queries by model space. Filtering by `modality` alone cannot make vectors from two different spaces compatible.

With PGvector, each `vector(n)` column has a fixed dimensionality. Illustrative schema for a single embedding space:

```sql
CREATE TABLE image_embeddings (
    id uuid PRIMARY KEY,
    source_uri text NOT NULL,
    model_id text NOT NULL,
    model_revision text NOT NULL,
    modality text NOT NULL,
    embedding vector(768) NOT NULL,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb
);
```

The dimension `768` is merely an example. Replace it with the actual dimensionality returned by your model. If text and images occupy two different spaces, do not place them into the same vector column simply because both happen to have 768 dimensions. Separate tables or collections to prevent cross-space queries.

## 10. Handling Images, Audio, and Video with Appropriate Strategies

**Images:** if you need to search text inside images, use OCR; if you need general descriptive search, captioning can work; if you need visual similarity or text-to-image search, consider an image-text embedding model with a shared space. Store original URI, dimensions, page or image region, and preprocessing version.

**Audio:** when business needs focus on spoken words, transcripts are usually the practical choice. Segment transcripts by time window and store `startTime`, `endTime`, language, and speaker ID if policy permits. To search non-speech audio such as alarms or machine noise, you need an audio embedding model supporting those acoustic signals; transcripts do not capture ambient sounds adequately.

**Video:** video is commonly broken down into time segments, keyframes, audio tracks, and transcripts. A pipeline can embed keyframe captions and transcripts per segment, or use a video embedding model if supported by the provider. Every result must retain timestamps and the video source so the application can jump to the exact moment.

Avoid creating a single vector for an entire long video when users need to locate a specific short scene. Segmenting by scene or time window preserves precision and enables returning the right video clip.

## 11. Choosing a Retrieval Architecture

Depending on search goals, choose one of the following architectures:

| Architecture | Approach | When Appropriate | Main Limitation |
|---|---|---|---|
| Text-only | Extract/OCR/transcribe/caption, then use text embeddings | Want to leverage standard `EmbeddingModel` and `VectorStore`; data is well described in text | Loses media details not captured as text |
| Native multimodal | Use an embedding model that directly accepts media and corresponding queries | Need to search directly on visual/audio content | Depends on model/API, SDK, and provider integration |
| Multi-index | Each modality or model space has its own index; application routes queries | System spans diverse content types or providers | Requires merging results and managing multiple indexes |
| Hybrid | Combine keyword, text embedding, multimodal embedding, and metadata filters | Queries mix exact codes, semantics, and media content | Increases complexity, cost, and evaluation effort |

A query like “find the document page with an architecture diagram showing the connection to PostgreSQL” may require multiple steps: searching text in titles/captions, searching diagram captions or OCR text, and searching images with an image-text embedding if a model supports it. Results should be merged by source ID while retaining the page or image region for user verification.

## 12. Evaluating Quality and Controlling Change

Each modality needs its own evaluation dataset. For text, measure Precision@k, Recall@k, MRR, or nDCG on relevance-labeled queries. For image-text retrieval, curate paired text queries and ground-truth images; for audio/video, evaluate by time segment and business criteria.

Test at minimum:

- Text queries retrieving text documents and text-described media content.
- Text queries retrieving images/audio/video if the model claims cross-modal retrieval support.
- Image queries retrieving images or text if the API/model supports that query direction.
- Edge cases: blurry images, OCR errors, noisy audio, long videos, and no-match queries.
- Filters for tenant, access permissions, effective dates, and document status.
- Preprocessing latency, embedding generation time, storage footprint, and provider/infrastructure costs.

When changing models, revisions, vector dimensions, OCR engines, captioning models, or chunking rules, create a new index generation or explicitly version embeddings. Regenerate vectors in batches, run benchmarks on the evaluation set, compare results, and switch queries to the new index only after passing criteria. Keep fallback capability to the old index during transition if continuity is required.

Never mix old and new vectors in the same space without verifying compatibility. Identical vector dimensions do not prove two models share the same semantic coordinate system. When deleting or updating a source document, synchronize all related chunks, captions, transcripts, keyframes, and vectors so results never point to outdated content.

## 13. Common Design Mistakes

- **Treating PDF as a single modality:** PDF is just a container; pages can be text, images, or both.
- **Assuming vision chat equals image embeddings:** understanding an image and returning searchable vectors are two separate API contracts.
- **Putting image bytes into a text `Document`:** text `Document` instances expect text content; media must go through an appropriate reader, media API, or adapter.
- **Using captions in place of images without storing the source:** results reflect only what the model described and users cannot verify the original image.
- **Comparing vectors from different models:** identical dimensions do not imply a shared embedding space.
- **Ignoring media limits:** sizes, MIME types, resolutions, durations, and batch limits vary by provider.
- **Losing source location:** omitting page, timestamp, or frame index makes opening the exact content difficult.
- **Skipping pipeline versioning:** changing OCR, captioning, models, or preprocessing without re-indexing produces inconsistent data.
- **Omitting metadata filters and access controls:** semantic retrieval does not guarantee the user is authorized to view the source data.

## 14. Decision and Implementation Workflow

1. Inventory the actual file formats and modalities in your corpus.
2. Determine whether users search by text, topic, media characteristics, or combined signals.
3. For data convertible into text, choose reader/OCR/transcription/captioning and preserve provenance of derived content.
4. Choose an embedding model by modality, language, model ID, revision, dimensions, and benchmark quality.
5. Inspect the Spring AI release, provider integration, API endpoints, and model card to confirm supported modalities.
6. Use `Document` + `EmbeddingModel` + `VectorStore` for text; build a dedicated adapter/repository when direct multimodal vectors are needed and unsupported by current abstractions.
7. Store metadata for source, modality, model, version, location, and access permissions.
8. Benchmark each modality and combined query flows; track cost, latency, and relevance.
9. When changing models or preprocessing pipelines, rebuild the index in a controlled manner and cut over after testing.

With Spring AI, text processing integrates directly through `EmbeddingModel` and `VectorStore`. Image, audio, and video data can be converted into text via OCR, captioning, or transcription, or embedded directly when supported by the provider/model. Verify capabilities for your exact version, keep embedding spaces consistent, retain source metadata, and evaluate each modality separately to build a reliable retrieval system.
