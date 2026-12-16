# Ensuring the Same Authorization Policy When Use Cases Are Invoked from Multiple Adapters

## Objectives

After this lesson, learners will be able to:

- Distinguish **authentication** (who is calling) from **authorization** (what that caller is allowed to do on which resource).
- Place resource permission checks in the use case/domain so HTTP, CLI, and message adapters enforce the same policy.
- Pass verified identity via application data types without bringing `Principal`, `Authentication`, or `SecurityContext` into the core.
- Protect tenant/resource scope, avoid trusting client-declared actor IDs, and avoid direct repository access that bypasses policy.
- Test permissions across multiple actors and multiple invocation channels, including denied cases.

## 1. Authentication in Adapters, Resource Policy in Use Cases

**Authentication** verifies identity: is the token/signature/session valid? **Authorization** decides which specific actions that identity is allowed to perform on which resources.

An HTTP controller can require login via a security filter or `@PreAuthorize`, but those mechanisms protect only the **HTTP entry point**. The same use case may be invoked from a REST controller, an internal staff CLI command, a message consumer, a scheduler, or another use case.

If the rule "only the owner or an added editor of the document in the same tenant may modify it" lives solely in the controller, CLI and message consumers can bypass it.

| Responsibility | Appropriate Location |
| --- | --- |
| Verify token, session, message signature | Inbound adapter / security infrastructure |
| Convert verified principal into actor ID/tenant ID | Inbound adapter |
| Decide whether actor has permission to edit a specific document | Domain/use case or inner policy |
| Read dynamic permissions from external IAM/ACL | Output port; application still decides how to apply the result |
| Return 401, 403, 404, or HTTP error codes | HTTP presenter/controller |
| Record audit/security events | Application port and adapter per business requirements |

**Principle:** every adapter may have its own authentication mechanism, but when calling the same use case, all must provide a trusted identity and pass through the same application authorization decision.

## 2. Example: Editing a Document Within a Tenant

Policy assumptions:

1. An actor only accesses documents within their own tenant.
2. Only the owner or an editor added to the document has edit rights.
3. A document that is `ARCHIVED` cannot be edited.
4. Permission denial must not write content.
5. Writes use versioning to prevent overwriting concurrent changes.

These are illustrative rules; real systems may include admin roles, group sharing, or external policy engines. Express those rights as explicit policies instead of scattering conditions across individual controllers.

### Framework-Independent Application Identity

~~~java
// application/ActorContext.java
package example.application;

public record ActorContext(String actorId, String tenantId) {
    public ActorContext {
        if (actorId == null || actorId.isBlank()
                || tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("INVALID_ACTOR_CONTEXT");
        }
    }
}
~~~

`ActorContext` carries only the data the use case needs. It is not cryptographic proof that the caller has been authenticated: **inbound adapters are responsible for creating the context solely from verified identities**. Do not read `actorId`/`tenantId` from client-declared bodies or queries.

### Domain Owns Document-Bound Permission Rules

~~~java
// domain/Document.java
package example.domain;

import java.util.Set;

public record Document(
        String id,
        String tenantId,
        String ownerId,
        Set<String> editorIds,
        String title,
        Status status
) {
    public enum Status { DRAFT, PUBLISHED, ARCHIVED }

    public Document {
        editorIds = Set.copyOf(editorIds);
        if (id == null || tenantId == null || ownerId == null
                || title == null || status == null) {
            throw new IllegalArgumentException("INVALID_DOCUMENT");
        }
    }

    public boolean canBeEditedBy(String actorId, String actorTenantId) {
        if (!tenantId.equals(actorTenantId)) return false;
        boolean isOwner = ownerId.equals(actorId);
        boolean isEditor = editorIds.contains(actorId);
        return (isOwner || isEditor) && status != Status.ARCHIVED;
    }

    public Document rename(String newTitle) {
        if (status == Status.ARCHIVED) {
            throw new IllegalStateException("DOCUMENT_ARCHIVED");
        }
        if (newTitle == null || newTitle.isBlank()
                || newTitle.length() > 160) {
            throw new IllegalArgumentException("INVALID_TITLE");
        }
        return new Document(
            id, tenantId, ownerId, editorIds,
            newTitle.trim(), status
        );
    }
}
~~~

The domain receives plain `actorId`/`tenantId` values without importing application or security frameworks. Edit rights tied to owner/editor and document status should reside next to the domain data they protect.

## 3. Use Cases Enforce the Same Policy for All Adapters

Repository ports should support tenant-scoped queries. Do not load an arbitrary document by global ID and leave the presenter to decide whether the actor may view it.

~~~java
// application/DocumentRepository.java
package example.application;

import example.domain.Document;
import java.util.Optional;

public interface DocumentRepository {
    Optional<LoadedDocument> find(String tenantId, String documentId);
    // Adapter must check both tenant and version at write time.
    boolean saveIfVersionMatches(Document document, long expectedVersion);
}

// application/LoadedDocument.java
package example.application;
import example.domain.Document;
public record LoadedDocument(Document document, long version) {}
~~~

~~~java
// application/EditDocumentResult.java
package example.application;

public enum EditDocumentResult {
    UPDATED, NOT_FOUND, FORBIDDEN, CONFLICT, INVALID_TITLE
}
~~~

~~~java
// application/EditDocument.java
package example.application;

import example.domain.Document;

public final class EditDocument {
    private final DocumentRepository documents;

    public EditDocument(DocumentRepository documents) {
        this.documents = java.util.Objects.requireNonNull(documents);
    }

    public EditDocumentResult execute(
            ActorContext actor, String documentId, String newTitle
    ) {
        java.util.Objects.requireNonNull(actor);
        var loaded = documents.find(actor.tenantId(), documentId);
        if (loaded.isEmpty()) return EditDocumentResult.NOT_FOUND;

        var snapshot = loaded.orElseThrow();
        Document current = snapshot.document();
        if (!current.canBeEditedBy(actor.actorId(), actor.tenantId())) {
            return EditDocumentResult.FORBIDDEN;
        }

        final Document changed;
        try {
            changed = current.rename(newTitle);
        } catch (IllegalArgumentException ex) {
            return EditDocumentResult.INVALID_TITLE;
        }
        boolean saved = documents.saveIfVersionMatches(
            changed, snapshot.version()
        );
        return saved
            ? EditDocumentResult.UPDATED
            : EditDocumentResult.CONFLICT;
    }
}
~~~

This is the shared authorization checkpoint. HTTP, CLI, and message adapters must not reimplement the owner/editor check; they invoke `EditDocument.execute`. The repository also accepts `tenantId` for scoped queries, adding another layer of protection on data access.

**Note:** `NOT_FOUND` and `FORBIDDEN` are separated to clarify the policy. If you do not wish to disclose whether a document exists in the tenant, the use case/API can return the same public outcome for both cases. Enumeration-prevention decisions must be consistent across every adapter.

## 4. Adapters Map Identity Without Re-Deciding Permissions

### HTTP Adapter

~~~java
@RestController
public class DocumentController {
    private final EditDocument editDocument;
    private final ActorMapper actorMapper;

    public DocumentController(
            EditDocument editDocument, ActorMapper actorMapper
    ) {
        this.editDocument = editDocument;
        this.actorMapper = actorMapper;
    }

    @PutMapping("/documents/{id}")
    public ResponseEntity<?> edit(
            @PathVariable String id,
            @RequestBody EditDocumentBody body,
            Principal principal
    ) {
        if (principal == null) {
            return ResponseEntity.status(401).build();
        }
        // principal must come from verified security middleware.
        ActorContext actor = actorMapper.from(principal);
        var result = editDocument.execute(actor, id, body.title());
        return switch (result) {
            case UPDATED -> ResponseEntity.noContent().build();
            case NOT_FOUND -> ResponseEntity.notFound().build();
            case FORBIDDEN -> ResponseEntity.status(403).build();
            case CONFLICT -> ResponseEntity.status(409).build();
            case INVALID_TITLE -> ResponseEntity.badRequest().build();
        };
    }
}
~~~

This is a fragment; `ActorMapper` is an adapter converting a verified identity into `ActorContext`. Never read `tenantId` from the request body and never treat `@PreAuthorize("isAuthenticated()")` as checking permission to edit a document. Annotations can block coarse-grained permissions, while the use case still checks resource-level permissions.

### CLI Adapter

A CLI must authenticate the operator using an approved mechanism for the environment (such as an internal login session or service identity). Then it invokes the same use case:

~~~java
ActorContext actor = verifiedOperator.toActorContext();
EditDocumentResult result =
    editDocument.execute(actor, documentId, newTitle);
~~~

A CLI must not skip checks just because "only staff can run the command". Machine/terminal access and permission to modify a specific document are two separate layers.

### Message Adapter

The consumer must verify the producer/credential or message signature, validate tenant and actor claims per the trust contract, and then invoke the use case. Never trust an `actorId` field in the payload merely because the message arrived from a broker.

~~~java
// Pseudocode: decoder verifies message origin before creating actor.
VerifiedCommand command = verifier.verifyAndDecode(payload);
ActorContext actor = new ActorContext(
    command.actorId(), command.tenantId()
);
editDocument.execute(actor, command.documentId(), command.title());
~~~

If this is a system task, use a service identity and a clearly named dedicated policy; do not impersonate the document owner or pass a hard-coded actor ID to bypass permissions.

## 5. When Dynamic Permissions from an External IAM/ACL Are Needed

Owner/editor rules can live inside the aggregate. If permissions come from an external organizational system, group hierarchy, or policy engine, the application can define a port:

~~~java
// application/ExternalDocumentGrants.java
package example.application;

public interface ExternalDocumentGrants {
    boolean mayEdit(String actorId, String tenantId, String documentId);
}
~~~

The use case still decides how permissions combine:

- The document must belong to the actor's tenant.
- The actor must be an owner/editor per the domain or hold a valid grant per published policy.
- An `ARCHIVED` document is always denied if that is an unoverridable invariant.

Example decision block inside the use case with this port:

~~~java
if (!current.tenantId().equals(actor.tenantId())
        || current.status() == Document.Status.ARCHIVED) {
    return EditDocumentResult.FORBIDDEN;
}
boolean allowedByDocument = current.canBeEditedBy(
    actor.actorId(), actor.tenantId()
);
boolean allowedByGrant = grants.mayEdit(
    actor.actorId(), actor.tenantId(), current.id()
);
if (!allowedByDocument && !allowedByGrant) {
    return EditDocumentResult.FORBIDDEN;
}
~~~

This snippet extends and replaces the owner/editor check step in the earlier use case; do not stack both checks together. Check tenant and `ARCHIVED` status first so external grants cannot accidentally override hard invariants.

The port adapter can call the IAM/ACL service and normalize errors. If IAM times out, **never allow by default** (fail open) unless there is an explicitly approved risk decision; normally, fail safely and return a dependency-unavailable error for retry.

Do not introduce a port just to push a simple owner comparison outward. Keep policies where the data and business ownership reside; extract a port only when external data or services are genuinely required.

## 6. Testing Consistency Across Adapters

### Unit Tests: Same Policy for Valid and Invalid Actors

~~~java
import java.util.Set;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class EditDocumentTest {
    static final class FakeDocumentRepository
            implements DocumentRepository {
        private Document stored;
        private long version = 1L;
        private int writes;

        FakeDocumentRepository(Document document) {
            this.stored = document;
        }

        @Override
        public java.util.Optional<LoadedDocument> find(
                String tenantId, String documentId
        ) {
            if (!stored.id().equals(documentId)
                    || !stored.tenantId().equals(tenantId)) {
                return java.util.Optional.empty();
            }
            return java.util.Optional.of(
                new LoadedDocument(stored, version)
            );
        }

        @Override
        public boolean saveIfVersionMatches(
                Document changed, long expectedVersion
        ) {
            writes++;
            if (expectedVersion != version
                    || !stored.id().equals(changed.id())
                    || !stored.tenantId().equals(changed.tenantId())) {
                return false;
            }
            stored = changed;
            version++;
            return true;
        }

        int writeCount() { return writes; }
    }

    private static Document document(
            String id, String tenant, String owner,
            Set<String> editors, Document.Status status
    ) {
        return new Document(
            id, tenant, owner, editors, "Initial title", status
        );
    }

    @Test
    void editorCanEditDocumentInSameTenant() {
        var repository = new FakeDocumentRepository(
            document("d-1", "t-1", "owner", Set.of("editor"),
                     Document.Status.DRAFT)
        );
        var useCase = new EditDocument(repository);

        var result = useCase.execute(
            new ActorContext("editor", "t-1"), "d-1", "New title"
        );

        assertEquals(EditDocumentResult.UPDATED, result);
    }

    @Test
    void otherTenantCannotEditEvenWithSameActorId() {
        var repository = new FakeDocumentRepository(
            document("d-1", "t-1", "owner", Set.of("editor"),
                     Document.Status.DRAFT)
        );
        var result = new EditDocument(repository).execute(
            new ActorContext("editor", "t-2"), "d-1", "New title"
        );
        assertEquals(EditDocumentResult.NOT_FOUND, result);
        assertEquals(0, repository.writeCount());
    }

    @Test
    void deniedActorNeverWrites() {
        var repository = new FakeDocumentRepository(
            document("d-1", "t-1", "owner", Set.of(),
                     Document.Status.DRAFT)
        );
        var result = new EditDocument(repository).execute(
            new ActorContext("stranger", "t-1"), "d-1", "Unauthorized edit"
        );
        assertEquals(EditDocumentResult.FORBIDDEN, result);
        assertEquals(0, repository.writeCount());
    }
}
~~~

`FakeDocumentRepository` is a port fake that stores copies and counts writes. The tests prove the use case never triggers writes when denied; they require neither Spring Security nor a database.

### Adapter Tests Must Verify Identity Mapping

| Adapter | Evidence to Verify |
| --- | --- |
| HTTP | Verified principal maps to the exact actor/tenant; body cannot overwrite identity |
| CLI | Operator/service identity is verified; command invokes the proper input boundary |
| Message | Producer/signature is verified; payload actor/tenant is never blindly trusted |
| Repository | Queries always scope by tenant; updates include version and tenant conditions |
| Policy port | Valid grants are applied; timeouts/errors never turn into allow |

Maintain a shared policy contract test suite for policy port implementations if multiple adapters implement it. Given the same actor, tenant, document, and grants, every implementation must produce equivalent results.

## 7. Common Design Mistakes

| Anti-pattern | Risk | Correction |
| --- | --- | --- |
| Using only `@PreAuthorize` on controllers | CLI/messaging bypasses policy | Use case enforces resource permissions |
| Reading `actorId`/`tenantId` from request body | Impersonation or cross-tenant access | Derive from verified identity |
| Controller calls repository directly | Bypasses use case and policy | Every inbound adapter calls the input boundary |
| Message consumer trusts arbitrary actor claims | Producer spoofs identity | Verify producer and message contract |
| Allowing access when IAM fails | Fail open | Fail closed or approved fallback policy |
| Checking permissions after writing | Unauthorized side effects | Authorize before every mutation |
| Querying by ID without tenant scope | Leaks data from another tenant | Scope queries and enforce permissions in the core |

## Key Takeaways

**Authentication can vary by adapter; resource authorization policies must be consistent in the use case/domain.** Inbound adapters verify identity and map it into a trusted actor context. Use cases check resource rights, tenant, and state before calling write ports.

Tests must prove both sides: valid actors can perform the operation, and invalid actors cannot cause side effects through any adapter. HTTP annotations are an additional layer of defense; they do not replace the policies owned by the application.
