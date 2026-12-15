# PermissionEvaluator in Spring Method Security

## 1. Learning objectives

After this lesson, you will be able to:

- Explain why a **valid token** with a **matching scope** is still insufficient to operate on a specific resource.
- Understand the two `hasPermission(...)` variants in Spring Security and how `PermissionEvaluator` is invoked from `@PreAuthorize`.
- Build an authorization policy by **user – action – resource – tenant**, using verified identity details from an access token.
- Configure, test, and identify common flaws such as IDOR/BOLA, missing tenant checks, self-invocation, and stale authorization decision caches.

**Module context:** In token security, an access token (JWT or opaque token) enables the system to verify identity and coarse-grained permissions such as `scope`. `PermissionEvaluator` adds permission checks on the **exact business object** at the method layer. It does not issue, decode, or replace token validation.

## 2. From token to resource permissions

Suppose an API receives a request:

```http
GET /api/documents/4b2517b4-81eb-456a-98f8-884ba4e340a2
Authorization: Bearer <access-token>
```

The access token is successfully validated and contains the `documents.read` scope. That usually only means the client/user **may request to read documents**. It does not prove the user is allowed to read the **document with that specific ID** in the URL. The document might belong to another tenant, be unpublished, or have had its ownership transferred.

We distinguish three decision layers:

| Layer | Question | Example |
| --- | --- | --- |
| **Authentication** | Does the request carry a trustworthy identity? | JWT has a valid signature, is unexpired, and matches issuer/audience; or opaque token was successfully introspected. |
| **Coarse-grained permissions** | Which functional group is this identity permitted to invoke? | Authority `SCOPE_documents.read` mapped from a verified scope. |
| **Resource-level permissions** | Is this identity allowed to perform `read` on **document X**? | The user belongs to X's tenant and is the owner, or X is published within the tenant. |

```mermaid
flowchart TD
    A[Request with Bearer access token] --> B[Resource Server validates JWT or introspects opaque token]
    B -->|Invalid| X[401 Unauthorized]
    B -->|Valid| C[Authentication in SecurityContext]
    C --> D[Method protected by @PreAuthorize]
    D --> E[hasPermission calls PermissionEvaluator]
    E --> F{Check scope, tenant, owner, and resource state}
    F -->|Allow| G[Execute business logic]
    F -->|Deny| H[AccessDeniedException; typically returns HTTP 403]
```

> **Core principle:** `scope` in an access token is a necessary condition per policy, not a blanket permission to access every record. Do not use a `refresh token` as an API-calling token; refresh tokens exist to obtain new access tokens.

## 3. What is PermissionEvaluator?

`org.springframework.security.access.PermissionEvaluator` is an interface representing the question: **does the authenticated principal have `permission` on `target`?** Spring Method Security invokes it when a SpEL expression contains `hasPermission(...)`.

```java
public interface PermissionEvaluator {
    boolean hasPermission(
        Authentication authentication,
        Object targetDomainObject,
        Object permission
    );

    boolean hasPermission(
        Authentication authentication,
        Serializable targetId,
        String targetType,
        Object permission
    );
}
```

The two forms correspond to two ways of writing the expression on a method:

| Expression in `@PreAuthorize` | Overload invoked | When to use |
| --- | --- | --- |
| `hasPermission(#document, 'edit')` | `(authentication, targetDomainObject, permission)` | A trusted `Document` object is already available to check. |
| `hasPermission(#documentId, 'Document', 'read')` | `(authentication, targetId, targetType, permission)` | The method only receives an ID; the evaluator must load the resource and check. |

`authentication` comes from Spring's security context. `permission` has type `Object`, though applications should standardize on a finite set of actions such as `read`, `edit`, `delete`. `targetType` is a string agreed upon by **application policy**, not a table or class name automatically inferred by Spring.

`PermissionEvaluator` is an **extension point**; it does not automatically create an entitlement system, check ownership, or query a database. When no suitable evaluator is registered, `hasPermission` cannot automatically know which records someone may access; the default configuration typically denies access. Return `false` for unsupported actions, resource types, or objects to adhere to *deny by default*.

### Comparison with other expressions

```java
@PreAuthorize("isAuthenticated()")
@PreAuthorize("hasAuthority('SCOPE_documents.read')")
@PreAuthorize("hasRole('ADMIN')")
@PreAuthorize("hasPermission(#id, 'Document', 'read')")
```

- `isAuthenticated()` checks authentication status.
- `hasAuthority(...)` matches an authority such as a scope mapped from the token. The `SCOPE_...` name is a common mapping convention in Spring Resource Server; custom converters may use different names.
- `hasRole('ADMIN')` typically checks the `ROLE_ADMIN` authority; appropriate only if roles are issued and verified reliably.
- `hasPermission(...)` invokes a custom policy for a **specific resource**. You can check both scope and resource permissions inside the evaluator so neither is accidentally omitted.

## 4. Designing a concrete policy

Example multi-tenant document management application with data model:

```java
public record Document(
    UUID id,
    String tenantId,
    String ownerSubject,
    boolean published
) {}

public interface DocumentRepository {
    Optional<Document> findById(UUID id);
}

public interface TenantMembershipService {
    boolean isMember(String subject, String tenantId);
}
```

Here `subject` is the user's stable ID, not a mutable email address. The example assumes the system accepts only **one trusted issuer**, and `Authentication.getName()` is configured to match `sub`. If multiple issuers are accepted, the identity key must distinguish both `iss` and `sub` to prevent ID collisions across providers.

Sample rules:

| Action | Mandatory conditions | Additional conditions |
| --- | --- | --- |
| `read` | Authenticated, has `SCOPE_documents.read`, and is a member of the document's tenant. | Is the owner **or** the document is `published`. |
| `edit` | Authenticated, has `SCOPE_documents.write`, and is a member of the document's tenant. | The user themselves is the owner. |
| Other actions | No permitting rule. | Deny. |

Note: a `published` document is public only **within its tenant** in this example; it does not become global across the entire system. Membership is looked up from a server-side data source. Do not treat `tenantId` in the URL/body or a client-asserted tenant as proof of access rights.

## 5. Implementing PermissionEvaluator

The following example uses Spring Security Method Security and modern Java. Assume `DocumentRepository` and `TenantMembershipService` have implementations calling a database or internal service.

```java
import java.io.Serializable;
import java.util.UUID;
import org.springframework.security.access.PermissionEvaluator;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component
public final class DocumentPermissionEvaluator implements PermissionEvaluator {
    private final DocumentRepository documents;
    private final TenantMembershipService memberships;

    public DocumentPermissionEvaluator(
            DocumentRepository documents,
            TenantMembershipService memberships) {
        this.documents = documents;
        this.memberships = memberships;
    }

    @Override
    public boolean hasPermission(
            Authentication authentication,
            Object targetDomainObject,
            Object permission) {
        if (!(targetDomainObject instanceof Document document)) {
            return false;
        }
        return isAllowed(authentication, document, permission);
    }

    @Override
    public boolean hasPermission(
            Authentication authentication,
            Serializable targetId,
            String targetType,
            Object permission) {
        if (!"Document".equals(targetType) || !(targetId instanceof UUID id)) {
            return false;
        }

        return documents.findById(id)
                .map(document -> isAllowed(authentication, document, permission))
                .orElse(false);
    }

    private boolean isAllowed(
            Authentication authentication,
            Document document,
            Object permission) {
        if (authentication == null
                || !authentication.isAuthenticated()
                || authentication instanceof AnonymousAuthenticationToken) {
            return false;
        }

        String subject = authentication.getName();
        if (subject == null || !memberships.isMember(subject, document.tenantId())) {
            return false;
        }

        boolean isOwner = subject.equals(document.ownerSubject());
        return switch (String.valueOf(permission)) {
            case "read" -> hasAuthority(authentication, "SCOPE_documents.read")
                    && (isOwner || document.published());
            case "edit" -> hasAuthority(authentication, "SCOPE_documents.write")
                    && isOwner;
            default -> false;
        };
    }

    private boolean hasAuthority(Authentication authentication, String expected) {
        return authentication.getAuthorities().stream()
                .anyMatch(authority -> expected.equals(authority.getAuthority()));
    }
}
```

Key points to notice in this implementation:

1. **Fail closed:** Wrong ID type, unsupported resource type, non-existent document, unknown permission, and invalid authentication all result in `false`.
2. **Do not trust a bare ID:** the evaluator loads the real document from the server, then reads tenant and owner from that record. Never infer owner or tenant from the ID or request data.
3. **Combining scope and record permissions:** having the scope but belonging to another tenant is denied; being the owner while lacking the matching scope is also denied.
4. **Token-format independence:** the evaluator reads the `Authentication` produced by the Resource Server. A JWT may have had its signature and claims verified; an opaque token may have been introspected. Authorization logic does not need to inspect the raw bearer token string.
5. **Query cost:** the ID-based overload may query the database before the business method loads the same record again. Consider transactions, efficient queries, and consistency under high load.

This example assumes `Document` is an object loaded from a trusted source. **Never pass an object constructed directly from a JSON request** into `hasPermission(#document, ...)`: the client could alter `ownerSubject`, `tenantId`, or `published` and subvert the decision. For untrusted inputs, use the ID overload and load the real record.

## 6. Registering the evaluator and protecting services

With Spring Security configured via `@EnableMethodSecurity`, create a `MethodSecurityExpressionHandler` to register the evaluator:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.access.PermissionEvaluator;
import org.springframework.security.access.expression.method.DefaultMethodSecurityExpressionHandler;
import org.springframework.security.access.expression.method.MethodSecurityExpressionHandler;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {

    @Bean
    static MethodSecurityExpressionHandler methodSecurityExpressionHandler(
            PermissionEvaluator permissionEvaluator) {
        var handler = new DefaultMethodSecurityExpressionHandler();
        handler.setPermissionEvaluator(permissionEvaluator);
        return handler;
    }
}
```

In the example, the application has only **one** matching `PermissionEvaluator` bean. If multiple evaluators exist, organize a router by resource type and qualify the bean explicitly to avoid ambiguous injection errors. The `MethodSecurityExpressionHandler` bean is declared `static` so Spring can publish it early enough for method security configuration.

Applying it at the service layer:

```java
import java.util.UUID;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class DocumentService {
    private final DocumentRepository documents;

    public DocumentService(DocumentRepository documents) {
        this.documents = documents;
    }

    @PreAuthorize("hasPermission(#documentId, 'Document', 'read')")
    public Document getDocument(UUID documentId) {
        return documents.findById(documentId).orElseThrow();
    }
}
```

When `getDocument(id)` is called **through a proxied Spring bean**, Spring evaluates the expression before running the method body. If the evaluator returns `false`, Spring blocks the call with `AccessDeniedException`. In a web application with appropriate security exception handling, an authenticated but unauthorized request is typically represented as HTTP `403 Forbidden`. A missing, invalid, or expired token typically results in `401 Unauthorized` at the earlier authentication layer.

If the project does not preserve Java parameter names at compile time, `#documentId` may fail to resolve; enable `-parameters`, use the parameter naming annotation supported by Spring Security, or use `#p0` for the first parameter. Verify with integration tests against the **real Spring bean**.

> `@PreAuthorize` on a method is intercepted by Spring AOP. Calling from another method on the **same object** via `this.getDocument(...)`, manually calling `new DocumentService(...)`, or calling outside the proxy can bypass method-security advice. Place authorization boundaries on public service entry points and test the actual call paths.

### Combining checks across layers

```java
@PreAuthorize(
    "hasAuthority('SCOPE_documents.read') " +
    "and hasPermission(#documentId, 'Document', 'read')"
)
public Document getDocument(UUID documentId) { /* ... */ }
```

With the sample policy, the evaluator already checks the scope, so the outer `hasAuthority(...)` expression is an intentional duplicate check. In a real system, choose **one clear owner** for each condition; if policy changes, avoid letting two places drift out of sync. Short-circuit `and` stops evaluation when the first condition fails, avoiding unnecessary resource lookups.

## 7. Tokens, claims, audience, and trust boundaries

`PermissionEvaluator` must run **after** access token validation. Before token data becomes an `Authentication`, the Resource Server must establish the system's trust conditions:

| Data / mechanism | Proper usage | Risk if misunderstood |
| --- | --- | --- |
| JWT | Verify signature with trusted keys/algorithms; validate `iss`, `aud`, `exp`, `nbf` as required. | Decoding the payload alone and trusting `sub`, `scope`, `tenant` allows forged tokens or tokens meant for another API. |
| Opaque access token | Introspect with a trusted authorization server; verify the token is active and check relevant attributes. | Treating an opaque string as something the resource server can decode itself. |
| `scope` / `scp` | Map to standardized authorities per the contract between authorization server and resource server. | A broad scope like `documents.read` gets treated as permission to read every document. |
| `sub` and `iss` | Identify the caller; compare against server-side owner/membership records. | `sub` collisions across issuers or using mutable emails as authorization keys. |
| `aud` | Restrict the access token to the intended resource server/API. | API A accepts a token issued for API B. |
| `tenant`, `role` custom claims | Use only after verification and when the claim source is authoritative; DB lookups may still be needed. | Trusting client-selected tenant/role values or unverified data. |

**Trust model:** The Authorization Server issues tokens and asserts protected claims; the Resource Server verifies tokens and constructs `Authentication`; the application enforces business permissions at execution time. Mutable attributes like tenant membership, ownership, and document state should usually be looked up from an authoritative source rather than relying solely on stale claims in a JWT.

Revoking a token does not mean every issued JWT immediately stops working: a JWT generally remains valid until `exp` if the Resource Server only checks signature and timestamps. When immediate revocation is required, consider introspection, token denylists, permission versioning, or suitable stateful checks. Short-lived access tokens, secure token storage, refresh token rotation where appropriate, and anti-replay mechanisms such as DPoP/mTLS where supported help reduce the impact of stolen tokens. However, those measures **do not replace** per-resource permission checks.

## 8. Common design flaws

| Flaw | Consequence | Resolution |
| --- | --- | --- |
| `@PreAuthorize("hasAuthority('SCOPE_documents.read')")` is the only guard on `/documents/{id}`. | Anyone with read scope can swap IDs to access others' documents (**IDOR/BOLA**). | Enforce permissions on the exact `id` and database object. |
| Comparing only `document.ownerSubject == authentication.name`. | Former owners, wrong tenants, or accounts removed from a tenant may retain access. | Combine membership, state, and scope checks per policy. |
| Using `hasPermission(#request.document, 'edit')` on client-sent JSON. | Users can spoof `ownerSubject`/`tenantId`. | Load server-side data by ID; never take authorization fields from the request. |
| Calling a protected method via `this.method(...)`. | Spring proxy does not execute `@PreAuthorize`. | Guard the entry point and avoid self-invocation; test bean invocations. |
| Caching `hasPermission` results solely by `documentId`. | User A's permission may be reused for User B. | If caching, key by principal/issuer, tenant, resource, action, and policy version; implement invalidation. |
| Permissions change between `hasPermission` and the write operation. | Can introduce race conditions/TOCTOU. | For sensitive updates, check and update atomically in a transaction or use conditional updates scoped by owner/tenant. |
| Logging raw `Authorization` headers/tokens. | Credential leakage, increased token replay risk. | Mask tokens; log action, resource ID, decision, and correlation ID per data protection rules. |

`@PostAuthorize` can inspect the return value after a method runs, but is **unsuitable as the sole guard for write commands with side effects**: side effects may already have occurred before access is denied. For critical operations, check upfront and use consistency controls at the storage layer.

## 9. Testing policies: happy paths and denial behavior

A minimal unit test for a BOLA flaw using JUnit 5 and Mockito:

```java
@Test
void cannotReadDocumentInAnotherTenantEvenWithScope() {
    UUID id = UUID.randomUUID();
    Authentication auth = new UsernamePasswordAuthenticationToken(
        "user-7",
        "n/a",
        List.of(new SimpleGrantedAuthority("SCOPE_documents.read"))
    );
    Document document = new Document(id, "tenant-b", "user-7", true);

    when(documents.findById(id)).thenReturn(Optional.of(document));
    when(memberships.isMember("user-7", "tenant-b")).thenReturn(false);

    assertFalse(evaluator.hasPermission(auth, id, "Document", "read"));
}
```

`documents`, `memberships`, and `evaluator` are mocks/objects initialized in the test fixture. For end-to-end verification, also test through a Spring bean with `@EnableMethodSecurity` and a real or representative Resource Server test configuration.

Your test matrix should cover at least:

| Identity and resource | Permission | Expected outcome |
| --- | --- | --- |
| Has read scope, same tenant, is owner. | `read` | Allow. |
| Has read scope, same tenant, non-owner, published. | `read` | Allow. |
| Has read scope, same tenant, non-owner, unpublished. | `read` | Deny. |
| Has read scope, different tenant, even if data shows owner or published. | `read` | Deny. |
| Is owner, same tenant, but lacks write scope. | `edit` | Deny. |
| Has write scope, same tenant, but non-owner. | `edit` | Deny. |
| Has write scope, same tenant, is owner. | `edit` | Allow. |
| Non-existent ID, wrong type, unknown permission, or anonymous authentication. | Any | Deny. |
| Token with invalid signature, expired, or wrong audience. | Any | Blocked **before** evaluator. |

Beyond unit tests, verify the distinction between `401` (unauthenticated) and `403` (authenticated but unauthorized) according to the application's HTTP configuration. When the evaluator returns `false` for a non-existent resource, the method is blocked before running so the API might return `403` instead of `404`; design a consistent response policy to minimize leaking resource existence.

## 10. Key takeaways and self-check

`PermissionEvaluator` turns the question "what scopes does this token have?" into a fuller question: **"is this verified identity allowed to perform this action on this exact resource, in the current context?"** Correctness depends on trust boundaries: the access token is properly validated, claims/authorities are accurately mapped, the resource is read from a trusted source, and the policy is enforced through a Spring proxy or equivalent business boundary.

Try answering three questions:

1. Why is `SCOPE_documents.read` insufficient to allow `GET /documents/{id}`, even if the JWT has a valid signature?
2. If the frontend sends `tenantId` and `ownerSubject`, should those two values be used directly in `PermissionEvaluator`? Where must the truth about tenant and owner come from?
3. If a user is removed from a tenant after a JWT is issued but before the token expires, what in the evaluator design stops access from continuing?

**Hint:** Answers should consider per-object permissions, authoritative data sources, and the fact that permissions can change during an access token's lifetime.
