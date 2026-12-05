# Reading JSON and Selecting Content Fields with JsonReader

In a Spring AI application, JSON data must be converted into `Document` objects before it can be split into chunks, embedded, and stored in a `VectorStore`. `JsonReader` is Spring AI's built-in `DocumentReader` that reads JSON from a Spring `Resource`, selects the fields to use as text content, and generates metadata for each document.

For the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, this approach fits when the knowledge source is stored as a JSON array or a single JSON object. For example, a file containing multiple articles might have the fields `id`, `title`, `content`, `category`, and `source`. Typically, we want `title` and `content` to become the text content for embedding, while `id`, `category`, and `source` become metadata for traceability or filtering results.

## 1. How Does JsonReader Convert JSON into Documents?

`JsonReader` resides in the `org.springframework.ai.reader` package and accepts a Spring `Resource`. The class provides three main constructors:

```java
new JsonReader(resource)
new JsonReader(resource, "title", "content")
new JsonReader(resource, jsonMetadataGenerator, "title", "content")
```

- `Resource` specifies the JSON file to read, such as a file on the classpath or filesystem.
- `jsonKeysToUse` is the list of keys extracted as the `Document` content.
- `JsonMetadataGenerator` converts fields from each JSON object into metadata for the `Document`.

`JsonReader` supports both JSON arrays and a single JSON object. Each object is converted into one `Document`. When multiple keys are specified, the reader concatenates the values of those keys into content in the exact order the keys are passed to the constructor. If `jsonKeysToUse` is omitted, the reader uses the entire object as content.

Therefore, verify the JSON structure and field names before loading data. If key names do not match, content may lack the text needed for embedding; do not rely on the reader to infer substitute field names.

The return value of `get()` is `List<Document>`. `JsonReader` also implements `DocumentReader`, so `read()` can be called to obtain the same list.

## 2. Preparing JSON Data

Suppose `src/main/resources/data/knowledge.json` contains the following articles:

```json
[
  {
    "id": "policy-001",
    "title": "Granting Access Permissions to Employees",
    "content": "Access permissions must be approved based on job role and operational need.",
    "category": "access-control",
    "source": "security-policy"
  },
  {
    "id": "policy-002",
    "title": "Revoking Permissions When an Employee Leaves",
    "content": "Accounts and access permissions must be disabled according to the offboarding process.",
    "category": "identity-lifecycle",
    "source": "employee-handbook"
  }
]
```

In this example:

- `title` and `content` carry the information that needs to be searched semantically.
- `id` identifies the source record.
- `category` enables filtering by content group.
- `source` indicates where the document originated.

Separating content and metadata allows the vector store to embed meaningful text while retaining information for traceability and result filtering. Avoid including technical fields, internal IDs, or irrelevant data in the embedding content if they do not aid retrieval.

## 3. Reading a Resource and Selecting Content Fields

To read a file from the classpath, Spring can inject a `Resource` using `@Value`. The following example specifies `title` and `content` as the content for each `Document`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.JsonReader;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.Resource;
import org.springframework.stereotype.Component;

@Component
public class KnowledgeJsonReader {

    private final Resource resource;

    public KnowledgeJsonReader(
            @Value("classpath:data/knowledge.json") Resource resource) {
        this.resource = resource;
    }

    public List<Document> readDocuments() {
        JsonReader reader = new JsonReader(resource, "title", "content");
        return reader.get();
    }
}
```

With the sample data, the reader produces two `Document` objects. The content of the first document looks like:

```text
Granting Access Permissions to Employees
Access permissions must be approved based on job role and operational need.
```

The order of `title`, `content` in the constructor determines the order in which values are concatenated into the content. To include an additional field in the content, simply pass another key, such as `new JsonReader(resource, "title", "summary", "content")`. Only include fields in this list that genuinely help search.

When the JSON contains a single object rather than an array, `JsonReader` still returns a list containing one `Document`. This allows downstream processing to consistently operate on `List<Document>`.

## 4. Putting Remaining Fields into Metadata

Selecting content fields does not automatically turn all remaining fields into metadata. To preserve `id`, `category`, and `source`, pass a `JsonMetadataGenerator` to the constructor. It is a functional interface with the method `generate(Map<String, Object> jsonMap)`.

The example below is an updated version of `KnowledgeJsonReader` from the previous section with a metadata generation step added:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.JsonMetadataGenerator;
import org.springframework.ai.reader.JsonReader;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.Resource;
import org.springframework.stereotype.Component;

@Component
public class KnowledgeJsonReader {

    private final Resource resource;

    public KnowledgeJsonReader(
            @Value("classpath:data/knowledge.json") Resource resource) {
        this.resource = resource;
    }

    public List<Document> readDocuments() {
        JsonMetadataGenerator metadataGenerator = json -> {
            Map<String, Object> metadata = new HashMap<>();

            if (json.get("id") != null) {
                metadata.put("source_id", json.get("id").toString());
            }
            if (json.get("category") != null) {
                metadata.put("category", json.get("category").toString());
            }
            if (json.get("source") != null) {
                metadata.put("source", json.get("source").toString());
            }

            return metadata;
        };

        JsonReader reader = new JsonReader(
            resource,
            metadataGenerator,
            "title",
            "content"
        );

        return reader.get();
    }
}
```

For the first document, the metadata will look like:

```json
{
  "source_id": "policy-001",
  "category": "access-control",
  "source": "security-policy"
}
```

`JsonMetadataGenerator` is invoked for each JSON object. It receives a map representing the object and returns a map containing only the fields to store as metadata. Using `HashMap` and null checks avoids `Map.of()` errors when an optional field is absent or null.

Metadata should contain filterable and traceable values such as document ID, document type, source, tenant, or access permissions. Normalize data types and key names across records. Do not put lengthy text into metadata if it belongs in the embedding content; also do not use metadata supplied by an external source to enforce access decisions without authentication and trust verification.

If custom metadata is unnecessary, you can use the constructor `new JsonReader(resource, "title", "content")`. Spring AI uses an empty default metadata generator.

## 5. Reading a Nested JSON Branch with JSON Pointer

Not every JSON document places its record array at the top level. An API might return a structure like:

```json
{
  "dataset": "security-knowledge",
  "generatedAt": "2026-11-28T10:00:00Z",
  "data": {
    "articles": [
      {
        "id": "article-001",
        "title": "Encryption Key Management",
        "content": "Encryption keys must be generated, stored, rotated, and revoked securely.",
        "category": "encryption"
      }
    ]
  }
}
```

`JsonReader` provides an overload `get(String pointer)` to select elements using JSON Pointer (RFC 6901). For example, to read the `data.articles` array:

```java
JsonReader reader = new JsonReader(resource, "title", "content");
List<Document> documents = reader.get("/data/articles");
```

If the pointer targets an object, the reader returns a list with one document. If the pointer targets an array, the reader creates one document per object in that array. An invalid pointer or one that does not resolve to an existing element throws an exception; validate the input structure and handle errors appropriately.

Some JSON Pointer examples:

| Pointer | Selected Element |
|---|---|
| `/data/articles` | The articles array in the example above |
| `/data/articles/0` | The first article object |
| `/store/books/1` | The second object in the `books` array under `store` |

In JSON Pointer, `/` separates levels. If a key name contains `~`, replace it with `~0`; if a key name contains `/`, replace it with `~1`. For instance, the key `a/b` is written as `/a~1b` in a pointer. JSON Pointer locates the data branch; `jsonKeysToUse` still determines which direct fields of each object become document content.

## 6. Combining JsonReader with VectorStore

After reading JSON, the `List<Document>` can be passed into `VectorStore`. The vector store uses the configured `EmbeddingModel` to generate vectors for the content and stores the vectors, text, and metadata.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeImportService {

    private final KnowledgeJsonReader jsonReader;
    private final VectorStore vectorStore;

    public KnowledgeImportService(
            KnowledgeJsonReader jsonReader,
            VectorStore vectorStore) {
        this.jsonReader = jsonReader;
        this.vectorStore = vectorStore;
    }

    public int importKnowledge() {
        List<Document> documents = jsonReader.readDocuments();
        if (documents.isEmpty()) {
            return 0;
        }

        vectorStore.add(documents);
        return documents.size();
    }
}
```

This example illustrates the minimal flow: read JSON, receive `Document` objects, and add them to the vector store. In production applications, check for duplicate records, validate required fields, record source versions, and handle errors per batch before importing a large dataset.

### Splitting Before Saving

A JSON object may contain a lengthy `content` field. Passing overly long text directly into an embedding model can exceed token limits or yield unfocused retrieval results. In such cases, apply a text splitter after `JsonReader` creates the documents:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

List<Document> documents = jsonReader.readDocuments();
List<Document> chunks = TokenTextSplitter.builder()
    .build()
    .apply(documents);

vectorStore.add(chunks);
```

The splitter breaks the content into chunks better suited for embeddings. Document metadata is preserved so chunks can be traced back to the source, though you should verify splitter and vector store behavior in your exact version. If additional metadata such as chunk sequence number, version, or source path is needed, attach it before or after chunking according to a consistent rule.

## 7. Handling JSON with Inconsistent Quality

Real-world JSON sources can contain missing fields, null values, empty content, or inconsistent data types. Before adding to a vector store, define data validation rules.

For example, accept only objects that have at least `title` or `content`:

```java
List<Document> validDocuments = jsonReader.readDocuments().stream()
    .filter(document -> document.getText() != null)
    .filter(document -> !document.getText().isBlank())
    .toList();
```

The filter above only checks the overall content of the `Document`. If business requirements mandate both `title` and `content`, validate the JSON directly before constructing `Document` objects, or use a dedicated validation step to catch records missing fields. Do not treat the string `"null"`, empty objects, or content consisting solely of identifiers as valid knowledge text.

Common errors to handle:

| Error or Scenario | Possible Cause | Remediation |
|---|---|---|
| Resource not found | Incorrect classpath path or file not packaged | Check `src/main/resources` and filename |
| JSON parse failed | Missing comma, brace, wrong encoding, or invalid JSON | Validate JSON before importing; log source and error location |
| Document contains entire object instead of expected content | No keys passed or key names do not match data | Check `jsonKeysToUse` and source schema |
| Empty metadata | No generator passed or generator returns no fields | Check `JsonMetadataGenerator` and field names |
| JSON Pointer does not find element | Pointer targets wrong level, wrong index, or unescaped key | Check JSON structure and RFC 6901 syntax |
| Embedding fails | Content empty, too long, or provider rejects request | Validate, chunk, and handle errors per batch |
| Failed to save to VectorStore | Invalid metadata, vector dimension mismatch, or connection error | Check metadata types, model dimensions, and database |

Record the number of objects read, valid documents, chunks created, and succeeded/failed records. These metrics help identify whether data was dropped during reading, validation, chunking, or storage.

## 8. Data Size, Performance, and Safety

`JsonReader` uses Jackson and supports streaming when processing JSON arrays in Spring AI 2.1.0. Even so, the application still needs to control source size, individual record length, the number of `Document` objects produced, and memory overhead during chunking, embedding, and vector writes. For unbounded data sources or specialized structures, consider a dedicated `DocumentReader` and batch processing.

Operational principles:

- Use a `Resource` from the classpath or application-controlled paths. Avoid instantiating readers directly from user-supplied URLs; uncontrolled resource resolution can lead to unintended access.
- Bound file size, object count, text field length, and nesting depth before processing.
- Select only necessary content fields. Do not embed access tokens, credentials, personal data, or internal fields that do not serve search.
- Validate metadata before saving. Do not let external JSON sources arbitrarily overwrite security metadata such as tenant, owner, or ACL without source verification.
- Process in bounded batches with fault tolerance; avoid reloading an entire file when only a small portion fails.
- Use stable source IDs to support upserting, updating, and deleting documents when the source changes. Exact ID and upsert behavior depends on the `VectorStore` implementation.
- Store source info and data version in metadata to trace search results and support re-indexing.

## 9. Workflow for Applying JsonReader

When integrating JSON into a Spring AI pipeline, follow this sequence:

1. Identify the JSON schema and the location of the object or array containing searchable records.
2. Inject a safe `Resource` pointing to the JSON source.
3. Select text fields using `jsonKeysToUse`, such as `title` and `content`.
4. Write a `JsonMetadataGenerator` to preserve ID, source, category, or filter fields.
5. Use `get()` for root-level structures or `get(pointer)` when selecting a nested branch.
6. Check for empty documents, type mismatches, and duplicate records; split into chunks if text is long.
7. Call `VectorStore.add()` in batches and record ingestion outcomes.
8. Test retrieval with queries phrased differently from the source text and verify metadata filters.

`JsonReader` solves reading and converting JSON into `Document` objects. Search quality still depends on choosing the right content fields, chunking strategy, embedding model, metadata, and vector store configuration. Therefore, evaluate retrieval results after loading rather than merely confirming that JSON was read successfully.

## References

- [Spring AI 2.1.0 – ETL Pipeline and JSON Document Reader](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI 2.1.x API – JsonReader](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/reader/JsonReader.html)
- [Spring AI 2.1.x API – JsonMetadataGenerator](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/reader/JsonMetadataGenerator.html)
- [RFC 6901 – JavaScript Object Notation (JSON) Pointer](https://www.rfc-editor.org/rfc/rfc6901)
