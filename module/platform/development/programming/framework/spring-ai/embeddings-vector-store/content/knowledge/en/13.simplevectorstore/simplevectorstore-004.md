# Saving and Loading JSON Data with save and load

SimpleVectorStore is Spring AI's simple vector store that keeps documents and embeddings in the application process's memory. It is well suited for learning the API, prototyping semantic search, or serving sample data for a small application. To preserve data across application restarts, you can write a snapshot to a JSON file using the save(File) method and restore it using load(File).

These two operations create a file-level save/restore mechanism. They do not turn SimpleVectorStore into a multi-user database or a distributed storage service. The application still keeps data in RAM at runtime; the JSON file is a snapshot written and loaded according to the application's lifecycle.

## 1. Workflow

```mermaid
flowchart TD
    A[Application startup] --> B{JSON snapshot exists?}
    B -- Yes --> C[SimpleVectorStore.load]
    B -- No --> D[Initialize empty store]
    C --> E[Store ready for search]
    D --> E
    E --> F[Receive new Documents]
    F --> G[EmbeddingModel generates vectors]
    G --> H[SimpleVectorStore stores in RAM]
    H --> I[SimpleVectorStore.save]
    I --> J[(JSON snapshot)]
    E --> K[similaritySearch]
    K --> L[EmbeddingModel generates query vector]
    L --> M[Compare against vectors in RAM]
    M --> N[Matching Documents]
```

The load and save flow can be summarized as follows:

- **Load:** the application creates SimpleVectorStore with an EmbeddingModel, then calls load(file) if the snapshot exists.
- **Add:** call add(documents). The store uses the embedding model to generate vectors for the documents and holds them in memory.
- **Search:** call similaritySearch(request). The store generates an embedding for the query and finds the nearest documents.
- **Save:** call save(file) to write the current state of the store out to JSON.

Load the snapshot before serving user queries. If the application exposes search endpoints before loading finishes, early requests may see an empty store or incomplete data.

## 2. Creating SimpleVectorStore with EmbeddingModel

SimpleVectorStore needs an EmbeddingModel to convert text into vectors. In a Spring Boot application, you can declare the bean as follows:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class VectorStoreConfig {

    @Bean
    SimpleVectorStore simpleVectorStore(EmbeddingModel embeddingModel) {
        return SimpleVectorStore.builder(embeddingModel).build();
    }
}
```

Spring AI supplies the EmbeddingModel via the starter/provider your application configured. The model must be operational before ingesting new documents or searching queries. If using a remote provider, add and search operations can incur network calls and embedding costs.

An application configuration can declare the snapshot path:

```yaml
app:
  vector-store:
    file: ./data/simple-vector-store.json
```

Relative paths are resolved from the Java process's working directory. For deployed environments, use externalized configuration to specify an explicit storage location; do not assume the working directory is always the project directory.

## 3. Adding Documents and Saving JSON

The following example creates two documents with metadata, adds them to the store, and writes a snapshot:

```java
import java.io.File;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeStoreService {

    private final SimpleVectorStore vectorStore;
    private final File snapshotFile;

    public KnowledgeStoreService(
            SimpleVectorStore vectorStore,
            VectorStoreProperties properties) {
        this.vectorStore = vectorStore;
        this.snapshotFile = new File(properties.file());
    }

    public void addSampleDocuments() {
        List<Document> documents = List.of(
            new Document(
                "Spring AI provides EmbeddingModel to turn text into vectors.",
                Map.of(
                    "sourceId", "spring-ai-intro",
                    "category", "framework",
                    "language", "vi"
                )
            ),
            new Document(
                "VectorStore stores documents and supports similarity search.",
                Map.of(
                    "sourceId", "vector-store-guide",
                    "category", "vector-search",
                    "language", "vi"
                )
            )
        );

        vectorStore.add(documents);
        vectorStore.save(snapshotFile);
    }
}
```

VectorStoreProperties is an application-defined configuration class for reading app.vector-store.file; the example does not rely on a built-in Spring AI properties class. You can replace it with @Value or inject a Path depending on how your project organizes configuration.

The sequence inside the method is critical:

1. Create Documents with content and metadata.
2. Call vectorStore.add(documents) to generate embeddings and save the documents into the store.
3. Call vectorStore.save(snapshotFile) to write the snapshot after adding succeeds.

If you only call add without calling save, the new data exists only in the process's memory. When the application stops, unsaved changes are lost.

In a real application, you do not necessarily need to save after every request. You can save after an ingestion batch, on a snapshot schedule, or after an administrative action. The save policy should balance snapshot freshness against file I/O overhead.

## 4. Creating Directories Before Saving

SimpleVectorStore.save(File) takes a target file. Its parent directory must exist and the Java process must have write permission. You can create directories before calling save:

```java
import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public void saveSnapshot(SimpleVectorStore vectorStore, Path snapshotPath)
        throws IOException {

    Path parent = snapshotPath.toAbsolutePath().getParent();
    if (parent != null) {
        Files.createDirectories(parent);
    }

    File file = snapshotPath.toFile();
    vectorStore.save(file);
}
```

If the path is ./data/simple-vector-store.json, this example creates the data directory if it does not yet exist. Never create directories from a path supplied directly by a client; the snapshot path should come from controlled server configuration.

save may throw a runtime exception depending on the implementation version if it cannot write the file. Log the error code and configured path at an appropriate level, without logging sensitive document content or metadata.

## 5. Loading the Snapshot on Application Startup

To restore data before the application accepts requests, you can use an ApplicationRunner:

```java
import java.nio.file.Files;
import java.nio.file.Path;

import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
public class VectorStoreStartupLoader implements ApplicationRunner {

    private final SimpleVectorStore vectorStore;
    private final VectorStoreProperties properties;

    public VectorStoreStartupLoader(
            SimpleVectorStore vectorStore,
            VectorStoreProperties properties) {
        this.vectorStore = vectorStore;
        this.properties = properties;
    }

    @Override
    public void run(ApplicationArguments args) throws Exception {
        Path snapshotPath = Path.of(properties.file());

        if (Files.exists(snapshotPath)) {
            vectorStore.load(snapshotPath.toFile());
        }
    }
}
```

ApplicationRunner runs during Spring Boot startup. If the file exists, load reads the snapshot into the already-created store. If the file does not exist yet, this example leaves the store empty so the application can ingest initial data.

How to handle a missing file is a business decision. For demos or fresh environments, initializing an empty store may be appropriate. For systems where the snapshot is mandatory, fail startup or mark the application unready rather than silently serving searches over empty data.

Call load only once during store initialization. Do not call it repeatedly on every request. Loading repeatedly into a live store can produce unpredictable state depending on how the implementation handles duplicate IDs and existing data.

## 6. Searching After Load

After loading the snapshot, you can use the same semantic search API:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.SimpleVectorStore;

public List<Document> search(
        SimpleVectorStore vectorStore,
        String query) {

    SearchRequest request = SearchRequest.builder()
        .query(query)
        .topK(5)
        .build();

    return vectorStore.similaritySearch(request);
}
```

For example, a query could be "Which component converts text into vectors in Spring AI?". The store generates an embedding for the query and compares it against the loaded vectors. The result is the matching Documents, including their saved content and metadata.

load restores the snapshotted vectors; normally you do not need to re-embed all documents just to load the file. However, queries still need fresh embeddings when running semantic search. Therefore, EmbeddingModel must be available after restoring the snapshot.

## 7. What Does the JSON Snapshot Store?

The snapshot is an internal data representation used by SimpleVectorStore to restore state. Depending on the implementation version, its contents typically include document identifiers, text, metadata, and the corresponding embedding vectors.

You can visualize the logical structure of a single record as follows:

```json
{
  "id": "chunk-001",
  "content": "Spring AI provides EmbeddingModel to turn text into vectors.",
  "metadata": {
    "sourceId": "spring-ai-intro",
    "category": "framework",
    "language": "vi"
  },
  "embedding": [0.012, -0.034, 0.056]
}
```

This JSON illustrates the logical structure, not a guarantee of the exact file schema across all Spring AI versions. Do not manually edit the snapshot or treat it as a stable cross-system interchange format. Use save and load from the same implementation to write and restore.

The JSON file can become large because embedding vectors store many floating-point numbers per document. File size depends on the chunk count, vector dimensions, content length, and metadata. As document counts grow, serializing, writing, reading, and holding all vectors in RAM will consume significant time and memory.

## 8. Safer Snapshot Saving via a Temporary File

If the process terminates while writing directly to the snapshot file, the file can be left partial or corrupted. One way to reduce this risk is to write to a temporary file in the same directory, then rename the temporary file to the target file once writing completes:

```java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public void saveSnapshotSafely(
        SimpleVectorStore vectorStore,
        Path target) throws IOException {

    Path absoluteTarget = target.toAbsolutePath();
    Path parent = absoluteTarget.getParent();

    if (parent != null) {
        Files.createDirectories(parent);
    }

    Path temporary = absoluteTarget.resolveSibling(
        absoluteTarget.getFileName() + ".tmp"
    );

    vectorStore.save(temporary.toFile());

    try {
        Files.move(
            temporary,
            absoluteTarget,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
    }
    catch (AtomicMoveNotSupportedException exception) {
        Files.move(
            temporary,
            absoluteTarget,
            StandardCopyOption.REPLACE_EXISTING
        );
    }
}
```

This approach keeps the previous snapshot intact in the target file until the temporary file has finished writing and replaces it. ATOMIC_MOVE depends on the filesystem; if unsupported, the example falls back to a standard replace move. Place the temporary file on the same filesystem as the target file to improve the likelihood of atomic renaming.

Any leftover temporary file after a crash should not automatically be treated as a valid snapshot. On startup, load only the published primary file; you can log or clean up leftover temporary files according to operational policy.

Atomic rename does not solve concurrent threads mutating the store during a snapshot. If the application performs concurrent ingestion, coordinate add/update/delete and save using the same synchronization mechanism or create snapshots at a consistent point in time. Do not assume save automatically locks all application mutations.

## 9. When Should You Call save?

Several snapshot strategies exist:

| Strategy | How It Works | Trade-off |
|---|---|---|
| After every add | Writes snapshot immediately after each add operation | Minimal data loss, but frequent file writes |
| After each ingestion batch | Writes once when a batch completes | Balances freshness and overhead |
| Scheduled | Snapshots at fixed intervals | May lose changes since the latest snapshot |
| Administrative trigger | Saves when requested by an operator | Easy to control, but relies on manual action |
| On shutdown | Writes snapshot during graceful application shutdown | Does not protect against sudden machine or process crashes |

For demos, saving after adding a group of documents is sufficient. For applications with frequent changes, define an acceptable data-loss window and implement periodic snapshots with backups. Do not rely solely on shutdown hooks, since a process may be killed or lose power.

## 10. Compatibility Between Snapshots and EmbeddingModel

The snapshot file stores pre-generated vectors. Upon restoration, the application still needs an EmbeddingModel to generate vectors for new queries. The model used at query time must be compatible with the model that produced the vectors in the snapshot.

If you change the model, embedding dimensions, or text preprocessing logic, new query vectors may no longer lie in the same space as the stored vectors. Semantic search may then fail due to dimension mismatches or return inaccurate results even though load succeeded.

Maintain a separate manifest alongside the snapshot, recording at minimum:

- Embedding provider and model name.
- Relevant model version or configuration.
- Vector dimensions.
- Metadata schema version.
- Chunking and preprocessing rule version.
- Snapshot timestamp and data source version.

The manifest is operational metadata managed by the application; do not assume SimpleVectorStore automatically stores all these settings in JSON. Before loading, compare the manifest against the current configuration. If incompatible, require re-embedding or load a matching snapshot.

## 11. Handling Missing, Empty, or Corrupted Files

Distinguish the following cases:

| Case | How to Handle |
|---|---|
| Snapshot does not exist yet | Initialize an empty store if the environment permits; if data is required, fail startup |
| File exists but is empty | Report a snapshot error and do not mark the store as restored |
| Truncated or malformed JSON | Quarantine the file, restore from backup, or rebuild the snapshot |
| No read permission | Check file ownership, permissions, and volume mounts |
| No write permission | Check parent directory, disk quota, and filesystem |
| Snapshot too large | Re-evaluate using SimpleVectorStore; consider a vector database |
| Incompatible model | Check manifest, model, and dimensions; re-embed if needed |

Do not catch and ignore all exceptions so the application continues as if restoration succeeded. If the snapshot is mandatory, the application's readiness state must reflect the load failure. If optional, explicitly record that the store is running in empty mode to avoid confusion when searches return no results.

When a JSON file is corrupted, do not manually edit vectors or metadata to "patch" the file unless you fully understand the schema. Prefer restoring a valid backup or regenerating from source documents.

## 12. Security and File Access Permissions

JSON snapshots can contain document content, metadata, IDs, and vectors. Anyone with read access to the file can access the data ingested into the application. Therefore:

- Store snapshots in a dedicated data directory, never inside a web server's public directory.
- Restrict read/write permissions to the service account running the application.
- Never commit snapshots containing real data into Git.
- Encrypt the volume or file if required by data sensitivity and security policy.
- Do not log JSON contents or sensitive metadata.
- Back up and purge snapshots under the same retention policy as the source data.
- When deleting a document from the system, update the store and create a new snapshot; older backup files must also adhere to retention limits.

If snapshots are shared across environments, verify tenant boundaries, access controls, and model compatibility before loading. Never use a production snapshot in a dev environment without approval and proper data protection measures.

## 13. Limitations of SimpleVectorStore

SimpleVectorStore is great for learning and prototyping, but understand its limitations before long-term use:

- Data operates inside a single process's memory; each application instance may hold divergent state.
- JSON snapshots are a save/restore mechanism, not a database with transactions and concurrent multi-instance access.
- All vectors must be loaded into RAM; memory usage scales with chunk count and embedding dimensions.
- It lacks full administration, partitioning, replication, backup, and dedicated indexing capabilities of a vector database.
- Multiple processes writing to the same snapshot file can overwrite each other or leave inconsistent state without coordination.
- Do not treat internal JSON as a stable export/import format across versions or across different vector store types.

When data grows or multiple users or instances need shared state, migrate to a vector database such as PGvector. The database then handles durable storage and concurrent access; the application no longer needs to coordinate a shared JSON snapshot file.

## 14. Complete Hands-On Workflow

A simple testing sequence:

1. Configure EmbeddingModel and create a SimpleVectorStore bean.
2. Choose a snapshot file path inside the application's data directory.
3. On startup, call load if the file exists; if not, initialize an empty store per environment policy.
4. Create several Documents with content and metadata.
5. Call add(documents).
6. Call save(file) to write the snapshot.
7. Stop and restart the application.
8. Verify that the startup loader invokes load(file) successfully.
9. Run similaritySearch with a query phrased differently from the source text.
10. Verify that results include the expected content and metadata.

You can further verify by saving a snapshot after the initial load, then running searches before and after a restart. Semantic ranking might shift slightly if model settings or data change; the goal of the exercise is confirming that documents were restored and remain retrievable.

## 15. Testing save and load

Useful test cases:

| Test Case | Expected Result |
|---|---|
| Saving an empty store | Produces a valid snapshot per the implementation |
| Adding documents then calling save | Snapshot reflects the updated state |
| Creating a new store then calling load | Previously saved documents can be retrieved |
| Metadata with multiple scalar types | Values are restored according to the adapter's serialization support |
| File does not exist | Application handles it according to empty-store or fail-startup policy |
| Corrupted JSON file | Load fails explicitly without reporting successful restoration |
| Writing file when parent directory is missing | Application creates directories before calling save |
| Model/dimensions changed | Manifest check detects mismatch and blocks incompatible queries |
| Two tasks accessing the same snapshot | Synchronization prevents overwrites or inconsistent snapshots |

Integration tests should use a temporary directory and a mock/stub embedding model or appropriate test configuration to avoid unnecessary external provider calls. After loading, verify content, metadata, and semantic search behavior.

## 16. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| New documents disappear after restart | Called add without calling save | Save snapshot after batch or per configured policy |
| load cannot find the file | Wrong working directory or mount path | Use an explicit configured path and verify file existence |
| Cannot write JSON | Missing parent directory or insufficient permissions | Create directories and grant proper permissions |
| Corrupted JSON after application stops | Process terminated mid-write | Write to a temporary file, atomically replace snapshot after completion, and keep backups |
| Poor search results after changing model | Old vectors and query vectors belong to different spaces | Re-embed all data using a compatible model |
| Load succeeds but search fails on vector dimensions | Dimensions in snapshot do not match current model | Check manifest and rebuild snapshot |
| Different instances have different data | Each process has its own in-memory SimpleVectorStore | Use a shared vector database |
| Snapshot overwrites newer changes | Multiple writers saving simultaneously or snapshotting stale state | Coordinate a single writer and synchronize mutating operations |

## 17. Key Takeaways

- SimpleVectorStore stores data in RAM; save(File) writes a JSON snapshot and load(File) restores it.
- Create the store with a compatible EmbeddingModel before ingesting and querying.
- Call save after adding or modifying data if changes must survive restarts.
- Load the snapshot once during startup, before accepting queries.
- Create parent directories, check file permissions, and consider writing to a temporary file before replacing the main snapshot.
- Track model, dimensions, chunking, and metadata schema alongside the snapshot using an application manifest.
- Protect JSON snapshots like real document data, since files can contain sensitive content and metadata.
- Move to a vector database when you need durable storage, multi-instance sharing, concurrent access, and data scalability.

When you understand save and load properly, you can use SimpleVectorStore to test the full flow of adding, persisting, restoring, and semantic searching in Spring AI, while knowing when it is time to migrate to a dedicated vector database.
