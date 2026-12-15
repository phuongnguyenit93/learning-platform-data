# Checking object ownership

Once a user has logged in and is permitted to call an API, they are not automatically allowed to operate on all data that the API manages. The system must also determine whether the user has permission on the **exact object** being requested. An *object ownership check* is a common way to perform this authorization step.

For example, two users both have the `documents:read` scope. User A is allowed to read A's documents; User B is allowed to read B's documents. The scope indicates that both may perform the document-reading action, while ownership determines which specific documents each person may read. If only login status or scope is checked, B could swap `documentId` in the URL to try reading A's document. This is a form of **Broken Object Level Authorization (BOLA)**, often exploited through IDOR (*Insecure Direct Object Reference*).

## 1. Where does object ownership fit in the token security model?

A resource authorization decision typically combines identity, action, and object:

| Component | Question to answer | Common data source |
|---|---|---|
| Identity (*subject/actor*) | Who is sending the request? | Verified access token `sub` mapped to an internal account |
| Action permission | Is that person allowed to read, edit, or delete this resource type? | `scope`, authority, or role |
| Object (*resource*) | Which record is the request targeting? | Format-validated ID from the route or parameter |
| Ownership relationship | Does the object belong to that person? | Current relationship in the database or authorization service |

JWTs and opaque tokens provide different ways of carrying or looking up credentials, but both must produce a verified identity before the application uses that identity for authorization. For JWTs, the resource server checks the signature, issuer (`iss`), audience (`aud`), expiration (`exp`, `nbf`), and allowed algorithms. For opaque tokens, the resource server typically checks token status via introspection or an equivalent verification mechanism. Never simply decode a JWT payload and treat its claims as trustworthy.

After authentication, `sub` identifies the token's subject. The application should map the issuer and subject pair to a stable internal account ID if the system has multiple identity providers. Avoid using email or display name as an ownership key if those values can change or are not unique.

`scope` and roles represent permissions at the action or functional-group level. For instance, `documents:read` indicates the subject may request to read documents. It does not mean the subject may read every document in the system. Ownership must be checked separately for each object. With Spring Security Resource Server, scopes are typically converted into authorities prefixed with `SCOPE_`, such as `SCOPE_documents:read`.

Access tokens are sent to the resource server to access APIs. Refresh tokens are used at the token endpoint to obtain new access tokens; do not use refresh tokens as bearer tokens for business APIs. Whether the access token is a JWT or an opaque token, the application still needs server-side object-level authorization.

**Ownership relationships can change over time.** Therefore, for data whose owner, group membership, or tenant can change, the current database or authorization service should be the source of truth. An `owner_id` claim inside a JWT may be stale if the document was transferred to someone else after the token was issued. Only rely on such a claim when the business model guarantees the relationship is immutable for the lifetime of the token and the risk has been explicitly assessed.

## 2. Defining an ownership policy

A basic ownership rule has the form:

```text
actor.accountId == resource.ownerId
```

This rule must be combined with permission to perform the action. For example, to rename a document, the caller needs the `documents:write` permission and must be the document's owner. Being the owner does not automatically grant every permission if the business rules also restrict by document state, operation type, or tenant.

In a multi-tenant application, checks typically need to include both tenant and owner:

```text
actor.tenantId == resource.tenantId
AND actor.accountId == resource.ownerId
```

If the application supports sharing, collaborators, or administrators, model those branches as explicit policies, such as `owner OR activeCollaborator OR tenantAdminWithPermission`. Do not turn everyone with the `USER` role into an owner, or grant global admin privileges just to handle an exception case.

By default, deny when the internal identity cannot be resolved, no ownership relationship is found, or the authorization service fails. This is the *fail closed* principle: an authorization check failure must never turn into granted access.

## 3. Implementing with Spring Security Method Security

Method security places permission checks at the business method boundary. As a result, rules can be enforced whether the method is called from a controller or from another Spring component, provided the call passes through the security proxy.

### Enabling method security

```java
@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
```

`@EnableMethodSecurity` enables annotations such as `@PreAuthorize` and `@PostAuthorize`. Ensure this configuration is active in the running application context.

### Normalizing identity to an internal account

The example below assumes the authentication step has converted a valid JWT or opaque token into a principal containing an internal account ID. This normalization decouples ownership policies from token format.

```java
public record AccountPrincipal(UUID accountId) {
}
```

A resolver extracts the account ID from `Authentication` and rejects invalid principals:

```java
@Component
public class CurrentActorResolver {

    public Optional<UUID> accountId(Authentication authentication) {
        if (authentication == null
                || !authentication.isAuthenticated()
                || authentication instanceof AnonymousAuthenticationToken) {
            return Optional.empty();
        }

        Object principal = authentication.getPrincipal();
        if (principal instanceof AccountPrincipal accountPrincipal) {
            return Optional.of(accountPrincipal.accountId());
        }

        return Optional.empty();
    }
}
```

The application must configure a JWT authentication converter or opaque-token authentication provider to build this principal after verifying the token and mapping the identity. If using the default `JwtAuthenticationToken`, the resolver can read issuer and subject from the JWT and look up the internal account; never trust a client-supplied `ownerId`.

### Checking ownership relationships

The repository should provide queries that directly express the ownership condition:

```java
public interface DocumentRepository extends JpaRepository<Document, UUID> {

    boolean existsByIdAndOwnerId(UUID documentId, UUID ownerId);

    Optional<Document> findByIdAndOwnerId(UUID documentId, UUID ownerId);
}
```

An authorization bean combines the verified identity with current ownership data:

```java
@Component("documentAuthorization")
@RequiredArgsConstructor
public class DocumentAuthorization {

    private final CurrentActorResolver actors;
    private final DocumentRepository documents;

    public boolean isOwner(
            Authentication authentication,
            UUID documentId) {
        return actors.accountId(authentication)
                .filter(ownerId -> documents.existsByIdAndOwnerId(documentId, ownerId))
                .isPresent();
    }
}
```

Then attach the policy to the business method:

```java
@Service
@RequiredArgsConstructor
public class DocumentService {

    private final DocumentRepository documents;
    private final CurrentActorService currentActor;

    @PreAuthorize("hasAuthority('SCOPE_documents:read') "
            + "and @documentAuthorization.isOwner(authentication, #documentId)")
    public DocumentView get(@P("documentId") UUID documentId) {
        UUID actorId = currentActor.requireAccountId();

        Document document = documents.findByIdAndOwnerId(documentId, actorId)
                .orElseThrow(DocumentNotFoundException::new);

        return DocumentView.from(document);
    }
}
```

In the example, `CurrentActorService` is an application adapter retrieving the same internal account ID from the security context. `@P("documentId")` lets Spring Security reference the parameter reliably in SpEL; if using `#documentId` without the annotation, configure compilation to retain parameter names with `-parameters` and verify Spring can discover them.

`@PreAuthorize` performs two checks before entering the method body: the authority permitting document reads, and the `documentAuthorization` bean confirming the caller owns the document. If either condition is false, the method is denied. For write methods, use the corresponding authority such as `SCOPE_documents:write` and check ownership before updating or deleting.

If exception permissions exist, express them explicitly in the expression, for example:

```java
@PreAuthorize("hasAuthority('SCOPE_documents:read') and "
        + "(@documentAuthorization.isOwner(authentication, #documentId) "
        + "or hasAuthority('documents:read:any'))")
```

The `documents:read:any` authority must be granted by a verified administrative policy properly scoped to the tenant and business domain. Never infer this permission solely from a field sent by the client.

### Decision flow

```mermaid
flowchart TD
    A[Request carries access token] --> B{Valid token?}
    B -- No --> U[401 Unauthorized]
    B -- Yes --> C[Create Authentication and resolve actor]
    C --> D{Has authority for action?}
    D -- No --> F[403 Forbidden]
    D -- Yes --> E[Look up current ownership relationship]
    E --> G{Actor has permission on object?}
    G -- No --> F
    G -- Yes --> H[Execute business method]
```

## 4. Keeping permission checks consistent with data operations

Annotation checks are an important protective layer, yet read or write operations should still bind to the actor in data queries. For example, `findByIdAndOwnerId` only returns a record when both ID and owner match. This reduces the risk of another code path accidentally loading a record by ID alone and returning its data.

For sensitive updates, permission checks and write operations can be separated in time. If ownership changes between the two points, an earlier check may no longer hold (*time-of-check to time-of-use*, TOCTOU). You can reduce this risk using appropriate transactions and ownership-conditioned update statements:

```sql
UPDATE document
SET title = :title
WHERE id = :documentId
  AND owner_id = :actorId;
```

The application checks the number of affected rows. If zero rows were updated, the document does not exist or the actor is no longer the owner under the query condition. For high-concurrency data, consider adding optimistic locking or locking mechanisms suited to the business logic.

Do not load a record by ID, return it to the controller, and only then check permissions in the UI. Checks must occur in a server-side service or a controlled data-access layer. If the same resource has multiple entry points—such as REST, GraphQL, background jobs, batch processes, or message consumers—every entry point must enforce the corresponding policy.

## 5. Common implementation mistakes

| Incorrect practice | Why it is dangerous | Remediation |
|---|---|---|
| Checking only that the user is logged in | Valid users can still access others' objects | Combine action permissions with object-level checks |
| Checking only role or scope | Functional permissions do not establish per-record permissions | Query current ownership or sharing permissions |
| Using `ownerId` in the request body as the actor | Clients can change the value to impersonate the owner | Derive the actor from the verified `Authentication` |
| Trusting a mutable `owner_id` claim inside the token | The claim can become stale after ownership transfer | Read current relationships from an authoritative data source |
| Decoding JWT while skipping signature and claims verification | Attackers can forge arbitrary payloads | Use a proper resource server or token verification library |
| Checking only at the controller | Other call paths may bypass the controller | Place policies on shared method/service or data layers |
| Using `@PostAuthorize` for write operations | The method may already have caused side effects before denial | Prefer `@PreAuthorize` for actions with side effects |
| Calling a protected method via `this.someMethod()` in the same bean | Internal calls can bypass the method-security proxy | Extract to a separate bean or invoke via the proper Spring proxy |
| Allowing access when the authorization service errors | Infrastructure failures turn into unintended access | Fail closed and log for investigation |

`@PostAuthorize` remains useful for certain read-only methods when inspecting the returned object via `returnObject`, though the method must have already loaded the object before the check runs. Do not use this approach to guard write operations or actions with side effects.

## 6. Error responses and preventing resource enumeration

Typically, a missing, wrongly signed, expired, or mis-targeted token leads to `401 Unauthorized`. When the identity is authenticated but lacks the scope or object permission, the application returns `403 Forbidden`.

Some systems choose to return `404 Not Found` when an object does not exist **or** the caller is not allowed to see it. This reduces an attacker's ability to probe IDs to confirm the existence of others' resources. Whether choosing `403` or `404`, apply it consistently across comparable endpoints and avoid leaking data through error bodies, client-visible logs, or unnecessary behavioral differences.

Never return internal entities or owner details in error messages. Server-side logs should record the internal actor, action, resource ID, decision outcome, and correlation ID in accordance with data protection policies; never log access tokens, refresh tokens, or authentication secrets.

## 7. Object ownership and stolen tokens

Object ownership limits which resources an identity can access, but **does not by itself prevent the use of a stolen token**. If an attacker obtains the owner's valid access token, the resource server still sees the same subject and may allow operations belonging to the owner.

Therefore, combine ownership checks with token lifecycle protections:

- Transmit tokens only over TLS; avoid placing tokens in URLs, logs, telemetry, or error messages.
- Store access tokens and especially refresh tokens in platform-appropriate storage; restrict JavaScript access to tokens in web applications when `HttpOnly`, `Secure`, `SameSite` cookies and proper CSRF protections can be used.
- Keep access tokens reasonably short-lived; rotate refresh tokens, detect refresh token reuse, and revoke sessions upon signs of compromise.
- Use introspection or suitable revocation mechanisms when tokens must be invalidated before expiration. For self-contained JWTs, consider short lifetimes and revocation strategies such as a `jti` denylist when business requirements demand it.
- For high-risk systems, consider sender-constrained tokens such as DPoP or mTLS to reduce the likelihood of bearer tokens being reused from another device.
- Do not cache ownership decisions for too long if permissions can change; invalidate caches on ownership transfers, membership changes, or permission revocations.

When a document is transferred from A to B, the current ownership query must deny A and allow B immediately under the new policy, even if A's access token has not expired. This is why mutable ownership relationships should be checked against current business data rather than relying solely on previously issued claims.

## 8. Testing ownership policies

Test both the method security layer and data queries, using mock tokens or `Authentication` objects with explicit identities. Minimum test matrix:

| Scenario | Expected outcome |
|---|---|
| Valid token, matching scope, actor is owner | Allowed |
| Valid token, matching scope, but actor is not owner | Denied |
| Actor is owner, but missing action scope | Denied |
| Unauthenticated or principal does not map to an account | Denied; HTTP authentication layer typically returns 401 |
| Client modifies `ownerId` in request body | Does not alter actor; denied if real actor lacks permission |
| Document transferred from A to B | A is denied, B is allowed under current policy |
| Document belongs to another tenant | Denied if actor lacks permission in that tenant |
| Collaborator or explicitly authorized administrator | Allowed only for the granted action and scope |
| Repository or authorization service fails | Safely denied, never default to allow |

With Spring Security Test, `@WithMockUser` can be used for simple role/authority checks, or you can construct appropriate JWT authentications/principals to test mapping `issuer + subject` to an internal account. Integration tests invoking through the Spring proxy are needed to prove `@PreAuthorize` is actually applied; unit tests calling the authorization bean directly do not replace those tests.

## 9. Implementation checklist

- [ ] Tokens are fully verified before creating `Authentication`: signature or introspection, issuer, audience, expiration, and status.
- [ ] Actor is derived from the verified principal and mapped to a stable internal account ID.
- [ ] Scope/authority controls the action; ownership controls the specific object.
- [ ] Ownership relationships, tenant, and sharing permissions are checked against an authoritative data source.
- [ ] Method security is enabled; methods are invoked through Spring proxies and not bypassed by self-invocation.
- [ ] Read/write queries are bound to the actor to reduce IDOR vulnerabilities and TOCTOU risks.
- [ ] All entry points to the same business capability apply consistent policies.
- [ ] Tests cover owner, non-owner, missing scope, ownership transfer, cross-tenant, and authorization service failure.
- [ ] Tokens never appear in logs; storage, expiration, refresh, revocation, and anti-replay mechanisms match the risk profile.

Object ownership is the resource-level authorization layer. When combining a verified token identity, appropriate action permissions, and current ownership relationships, an application can prevent legitimate users from accessing others' data even when they know or guess an object's ID.
