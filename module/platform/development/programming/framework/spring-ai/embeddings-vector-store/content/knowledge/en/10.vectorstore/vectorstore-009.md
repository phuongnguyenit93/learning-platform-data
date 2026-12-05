# Accessing the Native Client with getNativeClient and Controlling Backend-Specific Coupling

Spring AI provides `VectorStore` so applications can add documents, delete data, and run similarity searches without coupling directly to each vector database's API. Sometimes, however, an application needs a backend-specific operation, such as running diagnostic SQL on PostgreSQL, invoking a vendor's index management API, or accessing a feature not yet modeled by Spring AI's abstraction.

In those cases, certain `VectorStore` implementations expose `getNativeClient()` to retrieve the underlying client they use. This method is an intentional escape hatch to backend-specific capabilities. It is useful when the abstraction falls short, yet it also couples code to a specific vector store type, client SDK, and infrastructure configuration.

In the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, it is important to know how to obtain the native client safely, identify its exact type, use it for targeted tasks, and keep a clean boundary between portable code and code tied to PGvector or another provider.

## 1. The VectorStore Abstraction and Native Clients

`VectorStore` defines the common operations a RAG application typically requires:

- `add(List<Document>)` to insert documents and generate embeddings through the configured model.
- `similaritySearch(...)` to locate documents close to a query.
- `delete(...)` to remove records by ID or metadata filter.
- Additional capabilities such as `upsert(...)` depending on the implementation and Spring AI version.

Thanks to this abstraction, business services can call `vectorStore.add(...)` or `vectorStore.similaritySearch(...)` without knowing whether the backend is PGvector, Redis, Qdrant, or another system.

A native client is the low-level client object or API of a specific implementation. Examples:

| Vector Store | Native Client Documented by Spring AI | Example Specialized Task |
|---|---|---|
| `PgVectorStore` | `JdbcTemplate` | Diagnostic SQL, querying PostgreSQL catalogs, or index statistics |
| `CoherenceVectorStore` | Coherence `Session` | Invoking Coherence-specific APIs |
| `BedrockKnowledgeBaseVectorStore` | `BedrockAgentRuntimeClient` | Calling Bedrock Knowledge Bases-specific operations |

Not every `VectorStore` exposes a native client. The interface method has a default implementation returning `Optional.empty()`; a concrete vector store returns a client only if that implementation supports and overrides the method.

## 2. The Contract of getNativeClient()

In Spring AI 2.1.x, the method on `VectorStore` has the form:

```java
default <T> Optional<T> getNativeClient() {
    return Optional.empty();
}
```

The method returns `Optional<T>` because a client may not be available. The type `T` is specified according to the client expected by the application, such as `JdbcTemplate` for PGvector or `Session` for Coherence.

Two important rules apply:

1. If an implementation does not support a native client, the result is `Optional.empty()`. Applications must handle this case instead of calling `get()` blindly.
2. Due to Java type erasure, the generic type `T` is not checked at runtime. Declaring `Optional<JdbcTemplate>` does not make Spring AI verify that the actual client is a `JdbcTemplate`. Passing the wrong expected type can trigger a cast exception when extracting the value.

Therefore, request a concrete client type only when you know the vector store implementation for certain and its documentation confirms the return type. If holding a generic `VectorStore` reference or if the backend can change via configuration, receive `Optional<?>` and check the type with `instanceof` before use.

## 3. Obtaining JdbcTemplate from PgVectorStore

Spring AI's PGvector documentation confirms that `PgVectorStore` exposes `JdbcTemplate` as its native client. This is the Spring JDBC client used to communicate with PostgreSQL.

The service example below uses the concrete `PgVectorStore` type, retrieves `JdbcTemplate`, and runs a read-only query to count rows in the default vector table:

```java
import java.util.Optional;

import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class PgVectorDiagnosticsService {

    private final PgVectorStore pgVectorStore;

    public PgVectorDiagnosticsService(PgVectorStore pgVectorStore) {
        this.pgVectorStore = pgVectorStore;
    }

    public long countStoredDocuments() {
        Optional<JdbcTemplate> nativeClient =
            pgVectorStore.getNativeClient();

        JdbcTemplate jdbcTemplate = nativeClient.orElseThrow(
            () -> new IllegalStateException(
                "PgVectorStore does not provide a JdbcTemplate native client"
            )
        );

        Long count = jdbcTemplate.queryForObject(
            "select count(*) from public.vector_store",
            Long.class
        );

        return count == null ? 0L : count;
    }
}
```

This example assumes the table is named `public.vector_store`. If the application configures a custom schema or table via `schema-name` and `table-name`, the SQL query must use the exact configured name. The table name here is an application-controlled constant; never concatenate arbitrary table names or SQL predicates from user input.

Injecting the concrete `PgVectorStore` type makes the backend dependency explicit right in the constructor. If a service injects only `VectorStore`, the code stays less coupled to PGvector, but when requesting a native client it must verify the runtime implementation before use.

## 4. Obtaining the Native Client When Holding Only VectorStore

In some applications, services receive `VectorStore` via the abstraction. If the backend can change across configurations, do not assume the native client is always `JdbcTemplate`.

You can check the client type at runtime:

```java
import java.util.Optional;

import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class OptionalNativeClientService {

    private final VectorStore vectorStore;

    public OptionalNativeClientService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public Optional<JdbcTemplate> jdbcTemplateIfAvailable() {
        Optional<?> nativeClient = vectorStore.getNativeClient();

        return nativeClient
            .filter(JdbcTemplate.class::isInstance)
            .map(JdbcTemplate.class::cast);
    }
}
```

This handles both cases: the implementation returning `Optional.empty()` or returning a native client of a different type. If the client is not a `JdbcTemplate`, the final result is `Optional.empty()` and the service can fall back to the standard `VectorStore` API.

Avoid writing `Optional<JdbcTemplate> client = vectorStore.getNativeClient()` simply because the application currently uses PGvector if the service is designed to run against other backends. Generic types are not a runtime backend detection mechanism.

## 5. Other Native Client Examples: Coherence and Bedrock

Spring AI also documents native clients for several other vector stores:

### Coherence

`CoherenceVectorStore` exposes a Coherence `Session`:

```java
import java.util.Optional;

import com.tangosol.net.Session;
import org.springframework.ai.vectorstore.coherence.CoherenceVectorStore;

Optional<Session> nativeClient = coherenceVectorStore.getNativeClient();

nativeClient.ifPresent(session -> {
    // Call Coherence-specific APIs only when truly needed.
});
```

### Amazon Bedrock Knowledge Bases

`BedrockKnowledgeBaseVectorStore` exposes `BedrockAgentRuntimeClient`:

```java
import java.util.Optional;

import software.amazon.awssdk.services.bedrockagentruntime.BedrockAgentRuntimeClient;
import org.springframework.ai.vectorstore.bedrockknowledgebase.BedrockKnowledgeBaseVectorStore;

Optional<BedrockAgentRuntimeClient> nativeClient =
    bedrockKnowledgeBaseVectorStore.getNativeClient();

nativeClient.ifPresent(client -> {
    // Call Bedrock Knowledge Bases-specific APIs.
});
```

Imports and dependencies for these examples belong to their respective starters/adapters. Do not pull Coherence or Bedrock SDKs into an application merely to illustrate `getNativeClient()`; add them only when the project actually uses that backend.

## 6. When Should You Use the Native Client?

The native client fits concrete needs not yet provided by the common abstraction, such as:

- Running read-only diagnostic SQL queries for row counts, indexes, or PGvector table health.
- Reading administrative metadata, metrics, or cluster status via backend-specific APIs.
- Leveraging specialized search, filtering, or index management features not yet exposed by the Spring AI adapter.
- Integrating a vendor administrative operation into operational workflows.
- Investigating database/client-layer issues where the `VectorStore` API lacks sufficient visibility.

Before reaching for the native client, verify whether `VectorStore`, `VectorStoreRetriever`, `SearchRequest`, metadata filters, or the adapter builder already cover your need. When they do, staying on the abstraction keeps code easier to port across backends and easier to test.

A practical rule is to confine the native client to a small infrastructure adapter or service. Business services should call an internal interface such as `VectorIndexDiagnostics` rather than depending directly on `JdbcTemplate`, `Session`, or vendor SDKs.

## 7. Controlling Coupling to the Native Client

### 7.1. Encapsulating Backend Dependencies

Do not let native client types leak across multiple layers. For example, if you only need index statistics, define an internal interface:

```java
public interface VectorIndexDiagnostics {

    long countDocuments();
}
```

The PGvector implementation uses `PgVectorStore` and `JdbcTemplate` internally:

```java
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component
public class PgVectorIndexDiagnostics implements VectorIndexDiagnostics {

    private final PgVectorStore vectorStore;

    public PgVectorIndexDiagnostics(PgVectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Override
    public long countDocuments() {
        JdbcTemplate jdbc = vectorStore.getNativeClient()
            .orElseThrow(() -> new IllegalStateException(
                "Unable to obtain JdbcTemplate from PgVectorStore"
            ));

        Long count = jdbc.queryForObject(
            "select count(*) from public.vector_store",
            Long.class
        );

        return count == null ? 0L : count;
    }
}
```

If you switch to another backend, the application simply supplies another `VectorIndexDiagnostics` implementation; business services continue using the same interface.

### 7.2. Scoping Dependencies per Adapter

Native client dependencies should reside in the corresponding backend integration module or package. For instance:

- PGvector: Spring JDBC, PostgreSQL driver, and the PGvector starter/adapter.
- Coherence: Coherence client and Spring AI Coherence adapter.
- Bedrock: AWS SDK Bedrock Agent Runtime and Bedrock Knowledge Base adapter.

Do not let domain or use-case code import vector-database-specific SDKs directly. Doing so spreads backend swaps across multiple layers and drives up maintenance costs.

### 7.3. Keeping the Common API for Standard Operations

Adding documents, similarity search, and deleting documents should continue flowing through `VectorStore` whenever the common API meets requirements. Performing those operations via the native client forces the application to reimplement details already managed by the Spring AI adapter, such as embedding generation, metadata mapping, vector formatting, filtering, and result mapping.

For example, do not write manual SQL inserts into the PGvector table to replace `vectorStore.add(...)` when the goal is simply storing `Document` records. Direct SQL can bypass embedding generation or write incorrect dimensions, metadata, or vector formats.

## 8. Risks When Using the Native Client to Write Data

Because the native client operates at a lower level on the backend, careless use can break `VectorStore` invariants.

| Risk | Consequence | Control |
|---|---|---|
| Writing directly to the vector table with wrong schema | Adapter fails to read content, metadata, or embeddings | Use `VectorStore.add/upsert` for standard writes |
| Writing vectors with wrong dimensions | Queries fail or return no relevant matches | Align dimensions between model and index |
| Using a different embedding model | Vectors may match dimensions yet sit in another space | Manage model/version and re-index on changes |
| Omitting required metadata | Tenant, version, or access filters malfunction | Enforce metadata schema in ingestion service |
| Creating indexes or altering schema manually | Adapter config diverges from database state | Manage DDL via migrations and test with adapter |
| Direct deletion out of sync with source state | Documents linger in business systems or lose audit trail | Execute lifecycle deletions through source and index services |
| Native operations lack equivalent observability | Harder to track vector store latency, errors, and metrics | Add tracing/metrics for dedicated native paths |

In particular, `getNativeClient()` does not bring native operations under `VectorStore` governance. When invoking SQL directly, the application assumes full responsibility for permissions, data correctness, schema alignment, and operational observability.

## 9. Transactions and Client Lifecycle

The returned native client is the client actively used by the vector store implementation. Do not close, replace, or recreate that client unless backend documentation instructs otherwise. Connection and lifecycle management typically belong to the Spring context or adapter.

With `JdbcTemplate`, if native SQL must participate in the same transaction as other JDBC operations, verify both share the same `DataSource`, transaction manager, and transaction context. Obtaining `JdbcTemplate` via `getNativeClient()` does not start a transaction on its own, nor does it guarantee operations through another client share the same transaction.

Do not use the native client to open standalone database connections per request. Leverage the Spring-managed connection pool and lifecycle. For other SDKs, check thread safety, async execution, and resource cleanup rules in that client's documentation.

## 10. Testing Code That Uses a Native Client

Because native clients tie code to a backend, two testing layers are needed:

1. **Unit tests:** mock internal interfaces like `VectorIndexDiagnostics` or mock `PgVectorStore` to verify business services do not depend on specific SDKs.
2. **Integration tests:** run a real backend or appropriate Testcontainers instance, obtain the native client, and verify the specialized operation works against the active schema and configuration.

With PGvector, verify:

- `getNativeClient()` returns `JdbcTemplate` when configured with a supporting `PgVectorStore`.
- SQL queries reference the exact schema and table name.
- Diagnostic queries do not mutate index contents.
- `VectorStore.add` and `similaritySearch` continue working after adding native diagnostics.
- When another backend is configured, services do not assume the native client is always `JdbcTemplate`.

Never mock `Optional<JdbcTemplate>` alone and treat that as proof that the real backend's native client works. Client type, schema, and compatibility must be verified with integration tests.

## 11. Common Issues

| Symptom | Cause | Resolution |
|---|---|---|
| `Optional.empty()` | Implementation provides no native client or default method is active | Check the specific adapter and API docs; keep a fallback via `VectorStore` |
| `ClassCastException` on `get()` | Declared generic type mismatches the actual native client | Use the exact implementation or accept `Optional<?>` and check `instanceof` |
| Cannot inject `PgVectorStore` | Bean is exposed under another configuration or auto-configuration is inactive | Check starter, configuration, and actual bean type |
| SQL reports table not found | Used default name while store configures another schema/table | Align SQL with `schema-name` and `table-name` |
| Native SQL writes succeed but similarity search breaks | Missing embeddings, wrong dimensions, or malformed metadata | Use the standard write API or adhere strictly to schema/embedding contracts |
| Transaction excludes native operations | Client uses a different `DataSource` or transaction manager | Check transaction configuration and connection context |

## 12. Checklist Before Using getNativeClient()

- [ ] Confirmed the needed operation has no suitable API in `VectorStore` or the adapter.
- [ ] Identified the exact vector store implementation being injected.
- [ ] Verified the concrete native client type in the implementation's documentation.
- [ ] Handled `Optional.empty()`.
- [ ] Avoided treating generic types as runtime checks; used `Optional<?>` and `instanceof` when backends may vary.
- [ ] Encapsulated the native client inside an infrastructure adapter/service.
- [ ] Kept standard operations on the `VectorStore` abstraction.
- [ ] Verified native SQL or SDK calls do not break schema, dimensions, metadata, or access controls.
- [ ] Verified transactions, connection pooling, and client lifecycle.
- [ ] Added unit tests for business services and integration tests for native operations.
- [ ] Added metrics/logs/tracing for the native path if operationally significant.

`getNativeClient()` bridges the `VectorStore` abstraction and backend-specific features. Use it when there is a concrete technical justification, verify the exact client type, and confine coupling inside a small adapter. This approach lets applications leverage specialized capabilities of PGvector or other providers while keeping most ingestion and retrieval flows on Spring AI's common API.

## 13. References

- [Spring AI — VectorStore API 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html): `getNativeClient()` contract, `Optional<T>`, and type erasure notes.
- [Spring AI — PGvector: Accessing the Native Client](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html): example retrieving `JdbcTemplate` from `PgVectorStore`.
- [Spring AI — Coherence Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/coherence.html): example retrieving Coherence `Session`.
- [Spring AI — Bedrock Knowledge Base Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/bedrock-knowledge-base.html): example retrieving `BedrockAgentRuntimeClient`.
