# Checking Permissions Before Deleting by ID or Metadata Expression

In a semantic search system, `VectorStore` stores embedding vectors together with identifiers and metadata for each `Document`. When a document is split into multiple chunks, each chunk typically receives its own identifier. Consequently, deleting a single vector can remove part of the indexed content, while deleting by metadata can affect hundreds or thousands of vectors at once.

Spring AI provides ways to delete by an ID list and by a metadata filter expression. Both are high-impact data modification operations. The application must authenticate the caller, check permissions over the resource scope, and construct the limiting conditions itself before calling `VectorStore.delete(...)`. If this step is skipped, a user could guess IDs of documents belonging to another tenant or submit an overly broad filter expression to wipe data outside their authorized scope.

## 1. Distinguishing the Two Deletion Scopes

Spring AI `VectorStore` supports two commonly used forms of deletion:

```java
vectorStore.delete(List<String> ids);
vectorStore.delete(Filter.Expression filterExpression);
```

Deletion by ID is appropriate when the application has identified the exact vectors to remove. IDs may come from a client request, a document record in a database, or an administrative workflow. Regardless of origin, IDs must always be treated as untrusted input. Knowing an ID does not equate to having permission to delete the resource bearing that ID.

Deletion by metadata expression is appropriate when the deletion scope is defined by attributes such as tenant, lifecycle status, document type, or expiration timestamp. An expression such as `lifecycle = expired` can match data across many users. Therefore, the expression used for deletion must always include an access-scope predicate determined by the server, such as the `tenant_id` of the authenticated user.

| Criterion | Delete by ID | Delete by metadata |
|---|---|---|
| Scope | Specific list of vectors | All vectors matching the expression |
| Condition source | Permission-checked IDs | Metadata and policy combined by the server |
| Common risks | IDOR, ID guessing, partial or wrong chunk deletion | Missing tenant condition, overly broad expression |
| Key check | Verify permissions on all IDs before deleting | Check bulk-operation authorization and always apply access scope |

## 2. Deleting by ID: Checking Permissions Across the Entire List

### 2.1. Never Treat an ID as Proof of Ownership

An API might accept a list of IDs from a client:

```http
DELETE /api/vectors
Content-Type: application/json

{
  "ids": ["chunk-101", "chunk-102"]
}
```

If the controller passes this list straight to `vectorStore.delete(ids)`, the caller can replace `chunk-101` with an ID from another tenant. This is an object-level access control flaw (Insecure Direct Object Reference – IDOR).

The application should maintain an authoritative business data store mapping `vectorId` back to the source document, tenant, owner, and authorization attributes. This store can be the application's relational database. Metadata in the vector store is useful for searching and filtering, but should not automatically become the sole source of truth for ownership if the application has a more trustworthy business store.

Example reference model:

```java
public record VectorRecord(
        String vectorId,
        String documentId,
        String tenantId,
        String ownerId) {
}

public interface VectorRecordRepository {
    List<VectorRecord> findByVectorIds(Collection<String> vectorIds);
}

public interface VectorDeletionPolicy {
    boolean canDelete(ActorContext actor, VectorRecord record);
}
```

`ActorContext` must be constructed from the authenticated identity in the security context. Never take `tenantId`, `ownerId`, or authorization roles from a request body that the client can modify.

### 2.2. Validating All IDs Before Calling VectorStore

The following example service validates the input list, looks up every corresponding record, and checks permissions on each vector. Only when every ID exists in the reference store and is authorized for deletion does the service call `VectorStore`:

```java
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import org.springframework.security.access.AccessDeniedException;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class SecureVectorDeletionService {

    private final VectorStore vectorStore;
    private final VectorRecordRepository recordRepository;
    private final VectorDeletionPolicy deletionPolicy;

    public SecureVectorDeletionService(
            VectorStore vectorStore,
            VectorRecordRepository recordRepository,
            VectorDeletionPolicy deletionPolicy) {
        this.vectorStore = vectorStore;
        this.recordRepository = recordRepository;
        this.deletionPolicy = deletionPolicy;
    }

    public void deleteByIds(ActorContext actor, List<String> requestedIds) {
        List<String> ids = validateAndNormalize(requestedIds);

        List<VectorRecord> records = recordRepository.findByVectorIds(ids);
        Set<String> requested = new HashSet<>(ids);
        Set<String> found = records.stream()
                .map(VectorRecord::vectorId)
                .collect(Collectors.toSet());

        // Missing records or lookup mismatch: deny using fail-closed principle.
        if (!found.equals(requested)) {
            throw new AccessDeniedException("Cannot delete one or more requested vectors");
        }

        // Check the entire list before performing any delete operation.
        for (VectorRecord record : records) {
            if (!deletionPolicy.canDelete(actor, record)) {
                throw new AccessDeniedException("Not authorized to delete one or more requested vectors");
            }
        }

        vectorStore.delete(ids);
    }

    private List<String> validateAndNormalize(List<String> requestedIds) {
        if (requestedIds == null || requestedIds.isEmpty()) {
            throw new IllegalArgumentException("Vector ID list must not be empty");
        }

        if (requestedIds.stream().anyMatch(id -> id == null || id.isBlank())) {
            throw new IllegalArgumentException("Vector ID must not be blank");
        }

        List<String> ids = requestedIds.stream()
                .map(String::trim)
                .distinct()
                .toList();

        // This limit should be configured based on application and vector store capacity.
        if (ids.size() > 100) {
            throw new IllegalArgumentException("Exceeded maximum number of vectors in a single deletion");
        }

        return ids;
    }
}
```

In this example, the repository returns one `VectorRecord` per vector ID. Comparing the two ID sets detects both missing records and unexpected lookup results. When any ID does not exist or the caller lacks permission, the service rejects the entire request. This avoids deleting part of the list before discovering the remainder is unauthorized.

Error messages are kept generic to avoid revealing which IDs exist in the system. The application can log detailed reasons in internal audit logs, but should not return information about another resource's tenant or owner to the client.

### 2.3. Deleting Multi-Chunk Documents

IDs in `VectorStore` are typically individual vector or chunk IDs, whereas users usually operate on business document IDs. These two ID types must be clearly distinguished:

1. Receive `documentId` from the request.
2. Look up the document in the business data store and check permission to delete that document.
3. Retrieve all `vectorId` values belonging to the document, including all chunks and versions required for removal under data policy.
4. Confirm the full scope before deleting the corresponding vectors.
5. Update the source document status and record the outcome.

Do not delete only the first chunk or a single representative ID if the document was split into multiple segments. Conversely, do not infer related IDs via string concatenation unless the ID generation rule strictly guarantees that relationship. Store the `documentId` – `vectorId` relationship in an authoritative data store.

## 3. Deleting by Metadata Expression: Always Combine Access Scope

### 3.1. Business Conditions Must Accompany Authorization Conditions

Suppose an administrative task needs to delete expired vectors for a tenant. The business condition is `lifecycle = expired`; the security condition is that `tenant_id` must equal the tenant derived from the authenticated identity.

With `FilterExpressionBuilder`, both conditions can be combined into one expression:

```java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.security.access.AccessDeniedException;

public void deleteExpiredVectors(ActorContext actor) {
    if (!deletionPolicy.canDeleteExpiredInTenant(actor)) {
        throw new AccessDeniedException("Not authorized to delete expired vectors");
    }

    FilterExpressionBuilder builder = new FilterExpressionBuilder();
    Filter.Expression scope = builder.and(
            builder.eq("tenant_id", actor.tenantId()),
            builder.eq("lifecycle", "expired")
    ).build();

    vectorStore.delete(scope);
}
```

In this example, `actor.tenantId()` is retrieved from the server-side context. The API does not accept an arbitrary tenant from the client. The `canDeleteExpiredInTenant` policy checks whether the caller is permitted to perform bulk operations within that tenant; the metadata condition then narrows the exact vectors affected.

For users permitted to delete only their own documents, the scope may also require an `owner_id` condition. For tenant administrator roles, policy may permit tenant-wide scope. Scope selection rules must come from the application's authorization policy, never from an expression sent by the client.

### 3.2. Never Accept Arbitrary Deletion Expressions from Clients

An API like the following is dangerous:

```json
{
  "filter": "lifecycle == 'expired'"
}
```

If the application passes this expression straight to the vector store, the client can alter conditions, omit the tenant predicate, or craft an expression matching nearly all data. Even if the filter syntax prevents code injection, the authorization flaw remains: the caller is allowed to dictate the scope of data to delete.

Instead, the API should accept strongly typed business criteria, such as allowed statuses or expiration cutoffs. The server validates each criterion, checks bulk-operation authorization, and then combines them with the mandatory access scope. Never allow business criteria to override or drop tenant, owner, or project predicates.

Conceptual expression construction pattern:

```java
Filter.Expression deleteExpression = builder.and(
        authorizationScopeFor(actor),
        validatedBusinessCriteria(request)
).build();
```

`authorizationScopeFor` and `validatedBusinessCriteria` represent application logic: the first constructs only the scope the actor is permitted to manage; the second accepts only criteria from an allowlist. The final expression must always combine both using AND. If the access scope cannot be determined or criteria are invalid, reject the operation.

### 3.3. Protecting Metadata Integrity

Filter conditions are only reliable when metadata is written and managed properly. Fields used for authorization such as `tenant_id`, `owner_id`, or `project_id` must be populated from the authenticated context during ingestion. Clients must never be allowed to freely modify these fields through metadata update APIs.

When updating or migrating documents across tenants, the application must consistently update both the business data store and vector metadata. If the two fall out of sync, a delete expression could miss data or match the wrong scope. For critical authorization decisions, reconcile metadata against the authoritative store or use an auditable, recoverable synchronization mechanism.

## 4. Operational Constraints to Account For

**Capabilities of each vector store.** Spring AI provides a unified API, yet filtering and expression-based deletion capabilities vary across implementations. Verify which operators, metadata types, and delete filters your vector store supports. If the backend does not support a required condition, halt the operation or use a workflow that resolves IDs, verifies permissions, and deletes by verified IDs.

**Do not assume distributed transactions.** A `@Transactional` annotation on a service does not automatically turn the business database and the vector store into a single atomic transaction. If vector deletion succeeds while source updates fail, or vice versa, the system can enter an inconsistent state. For critical workflows, mark the document as `DELETION_PENDING`, write an event to a transactional outbox, execute vector deletion from the event, and transition to completed only after confirmation. A reconciliation job should detect and resolve failed or interrupted deletions.

**Race conditions between check and delete.** Permissions or ownership may change after the service checks them but before the vector store executes the deletion. For sensitive data, coordinate locks or record versions, intermediate deletion states, or an atomic conditional execution mechanism at the storage layer. The level of protection should match the system's consistency requirements.

**Deleting related data.** Deleting vectors does not necessarily delete source documents, archived files, replicas, caches, logs, or embeddings in other systems. Data deletion workflows must inventory all retention locations and apply corresponding retention, recovery, and audit policies. Never record document content or sensitive information in deletion logs.

**Scope of bulk operations.** Limit the number of IDs, request rate, and number of records that can be affected. For wide-scope deletions, require appropriate roles, additional confirmation, or an approval workflow per operational policy. Before running in production, provide a preview mode showing the count and scope of records that will be affected.

## 5. Logging and Testing Authorization Decisions

Every deletion should produce an audit record containing the actor, tenant, operation type, ID count or normalized business criteria, timestamp, correlation ID, allow/deny decision, and execution outcome. Avoid logging embeddings, document content, or full sensitive metadata. For expression-based deletions, logs should capture the predicate fields and applied scope so it is clear why a group of vectors was affected.

Scenarios to test include:

- A user deletes an ID belonging to their tenant with valid permissions: operation succeeds.
- A user submits an ID belonging to another tenant: request is rejected and `VectorStore.delete` is never called.
- A list containing many valid IDs plus one unauthorized ID: the entire request is rejected before any deletion occurs.
- Empty lists, blank IDs, oversized lists, or duplicate IDs: handled according to defined input validation rules.
- Metadata-based deletions always include server-generated tenant or owner predicates.
- A client attempts to send another tenant or an arbitrary filter expression: that input is ignored or the request is rejected per the API contract.
- The backend does not support a required operator or delete filter: operation fails safely without degrading into an unbounded deletion.
- Vector store fails mid-process: business state and retry/reconciliation mechanisms accurately reflect the actual outcome.

## 6. Recommended Implementation Workflow

When building deletion functionality in a Spring AI application, follow this sequence:

1. Authenticate the caller and construct `ActorContext` from the security context.
2. Identify the business object the caller wants to delete; distinguish document IDs from individual vector IDs.
3. Verify permissions across all target objects or permissions for bulk operations.
4. Construct the verified ID list or metadata expression with mandatory access scope.
5. Check count limits, filter criteria, and backend capabilities.
6. Execute `VectorStore.delete(...)`, record the outcome, and synchronize state with source data.
7. Write audit logs and route failures to retry or reconciliation mechanisms.

The core principle is that authorization decisions must happen before deletion and data scope must be enforced on the server side. For ID-based deletion, that means verifying every vector in the list. For metadata-based deletion, that means verifying bulk-operation permissions and combining business criteria with a trusted access scope. This forms the foundation for using `VectorStore.delete` safely in multi-user or multi-tenant Spring AI systems.
