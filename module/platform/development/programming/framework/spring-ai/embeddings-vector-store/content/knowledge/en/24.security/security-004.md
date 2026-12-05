# Enforcing Access Permissions with Authenticated Identities and Server-Side Filters

Vector search applications often store documents belonging to multiple users or multiple tenants in the same collection. A semantic search query can find very similar content even when documents belong to different subjects. If the application filters only by the question or trusts a `tenantId` sent by the client, the results may include documents the caller is not permitted to view.

In Spring AI, `VectorStore` provides a common API for adding `Document` instances and performing similarity search. Access control must be determined at the application layer: extract the identity from a verified authentication mechanism, derive the permitted access scope from that principal, and attach mandatory filter conditions to the vector query on the server side. Only chunks that pass authorization checks should enter responses, rerankers, or LLM context.

This lesson belongs to the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, focusing on enforcing access permissions using authenticated identities and server-side filters when using Spring AI `VectorStore`.

## 1. Distinguishing Authentication from Authorization

These two steps answer two different questions:

- **Authentication:** who is the caller? For example, a user with subject `user-42`, belonging to tenant `tenant-a`.
- **Authorization:** what actions is that identity permitted to perform on which resources? For example, `user-42` is permitted to search documents belonging to `tenant-a` and private documents owned by `user-42`.

A validly signed JWT only proves that the token was issued by a trusted issuer and that its claims have not been tampered with. It does not by itself prove that the user has permission to read every document in the vector store.

A secure flow looks like this:

~~~mermaid
flowchart TD
    A[HTTP request + access token] --> B[Spring Security validates token]
    B --> C[Trusted Authentication / JWT principal]
    C --> D[Resolve subject, tenant and roles]
    D --> E[Authorization policy]
    E --> F[Build mandatory server-side filter]
    F --> G[VectorStore similaritySearch]
    G --> H[Candidate Documents]
    H --> I[Post-authorization check]
    I --> J[Authorized chunks only]
    J --> K[Response or LLM context]
~~~

Never derive identity or tenant from question text, prompts, self-declared client metadata, or unverified query parameters.

## 2. Resolving Identity from a Trusted Principal

For APIs using an OAuth2 Resource Server, Spring Security can verify the JWT before a controller handles the request. The decoder configuration must validate the signature, issuer, expiration, and audience according to the application's identity provider.

Minimal configuration example:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.internal/issuer
~~~

The issuer URL is an example. In real environments, the issuer and audience configuration must match an identity provider trusted by your organization; never copy illustrative URLs into production.

Spring Security validates the issuer, signature, and expiration according to the configured decoder. Audience is a separate constraint that must be checked with a validator if the application requires tokens dedicated to the knowledge API. Example validator:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class JwtDecoderConfig {

    @Bean
    JwtDecoder jwtDecoder(Environment environment) {
        String issuer = environment.getRequiredProperty(
            "spring.security.oauth2.resourceserver.jwt.issuer-uri"
        );

        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withIssuerLocation(issuer).build();

        OAuth2TokenValidator<Jwt> issuerValidator =
            JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
            jwt.getAudience().contains("knowledge-api")
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token", "Invalid audience", null)
                );

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            issuerValidator,
            audienceValidator
        ));
        return decoder;
    }
}
~~~

`knowledge-api` is an illustrative audience and must match the `aud` claim issued by your identity provider. If the application has multiple audiences or tenant selection, define explicit rules rather than accepting a token merely because it carries some arbitrary audience.

A security filter chain can enable the JWT Resource Server:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurityFilterChain(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers("/api/knowledge/**")
                    .hasAuthority("SCOPE_knowledge.read")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults())
            )
            .build();
    }
}
~~~

This configuration requires callers to be authenticated for API endpoints. It does not yet define per-tenant or per-document read permissions; that is enforced in the service/repository layer.

If using session login, opaque tokens, or another authentication mechanism, the principle remains the same: services accept only a principal authenticated by Spring Security and never manually decode raw tokens from requests.

### Required Claims

A principal for vector retrieval typically needs:

| Claim/attribute | Example | Purpose |
|---|---|---|
| `sub` | `user-42` | Stable user identifier |
| `tenant_id` | `tenant-a` | Tenant confirmed by the identity provider |
| `roles` | `KNOWLEDGE_READER` | Application roles |
| `groups` | `engineering` | Permission groups if policies use groups |
| `permissions_version` | `17` | Permission version to invalidate caches on changes |

Use only claims issued by a trusted issuer and already validated. Do not treat a claim named `tenant_id` as trustworthy merely because it appears in a JWT; ensure the issuer is authorized to issue that claim, the audience matches the application, and tokens from arbitrary issuers are not accepted.

If a required tenant or subject claim is missing, deny retrieval. Never fall back to a default tenant, a client-sent tenant, or an empty filter.

## 3. Creating RetrievalScope from Authentication

Instead of passing user ID and tenant ID separately across many layers, create an object representing the authenticated access scope. This object is created on the server from the principal.

~~~java
import java.util.Set;

public record RetrievalScope(
    String tenantId,
    String subjectId,
    Set<String> roles,
    String permissionsVersion
) {
    public RetrievalScope {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing authenticated tenant");
        }
        if (subjectId == null || subjectId.isBlank()) {
            throw new IllegalArgumentException("Missing authenticated subject");
        }
        roles = roles == null ? Set.of() : Set.copyOf(roles);
    }
}
~~~

A resolver extracts data from the JWT principal:

~~~java
import java.util.List;
import java.util.Set;

import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.stereotype.Component;

@Component
public class RetrievalScopeResolver {

    public RetrievalScope from(Jwt jwt) {
        String tenantId = jwt.getClaimAsString("tenant_id");
        String subjectId = jwt.getSubject();

        if (tenantId == null || tenantId.isBlank()
                || subjectId == null || subjectId.isBlank()) {
            throw new AccessDeniedException(
                "Authenticated identity has no retrieval scope"
            );
        }

        List<String> roleClaims = jwt.getClaimAsStringList("roles");
        Set<String> roles = roleClaims == null
            ? Set.of()
            : Set.copyOf(roleClaims);

        String permissionsVersion =
            jwt.getClaimAsString("permissions_version");

        return new RetrievalScope(
            tenantId,
            subjectId,
            roles,
            permissionsVersion
        );
    }
}
~~~

Claim names are a contract between the identity provider and the application. If your system uses `realm_access.roles`, `groups`, or other custom claims, map them inside the resolver. Never let individual controllers interpret claims in their own ad-hoc ways.

If a user can belong to multiple tenants or memberships can be revoked, verify the tenant claim against the current membership/tenant directory before constructing the scope. Rely on a claim alone as proof of tenant membership only when the identity provider guarantees the claim was issued after verifying membership and the token lifetime aligns with your revocation policy.

`RetrievalScope` is not public API input. Never bind this object directly from a JSON body or query string.

## 4. Never Accept Tenant ID from the Client as a Security Boundary

A search API may accept a query and a result limit:

~~~java
public record SearchCommand(String query, Integer topK) {
}
~~~

The controller reads the authenticated principal and constructs the scope:

~~~java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import org.springframework.ai.document.Document;

import java.util.List;

@RestController
@RequestMapping("/api/knowledge")
public class KnowledgeController {

    private final RetrievalScopeResolver scopeResolver;
    private final KnowledgeSearchService searchService;

    public KnowledgeController(
            RetrievalScopeResolver scopeResolver,
            KnowledgeSearchService searchService) {
        this.scopeResolver = scopeResolver;
        this.searchService = searchService;
    }

    @PostMapping("/search")
    public List<Document> search(
            @AuthenticationPrincipal Jwt jwt,
            @RequestBody SearchCommand command) {

        RetrievalScope scope = scopeResolver.from(jwt);
        int topK = command.topK() == null ? 5 : command.topK();
        return searchService.search(command.query(), topK, scope);
    }
}
~~~

The client does not send `tenantId` in `SearchCommand`. If a client sends an extra tenant field outside the contract, the server must ignore or reject it per the API schema; never use it to override the tenant from the principal.

Do not use the following patterns for authorization:

~~~java
// UNSAFE: tenant controlled by the client.
String tenantId = request.getParameter("tenantId");

// UNSAFE: taking tenant from the JSON body.
String tenantId = command.tenantId();

// UNSAFE: inferring permissions from the question.
String tenantId = parseTenantFromQuery(command.query());
~~~

A tenant ID can be used as a search filter, but its value must originate from server-side identity and policy.

## 5. Recording Access-Control Metadata on Ingestion

Retrieval filters only work if every vector record carries accurate provenance and access-scope metadata. Important metadata fields may include:

| Metadata | Meaning |
|---|---|
| `tenant_id` | Tenant owning the data |
| `owner_id` | Owner of a private document |
| `visibility` | Read scope such as `TENANT` or `PRIVATE` |
| `source_id` | Document source |
| `source_version` | Source version |
| `document_id` | Business document ID |
| `classification` | Classification level |
| `acl_version` | Applied permission version |

When a user uploads a file, never copy raw security metadata from the request into the vector store. The server must assign tenant and owner from the authenticated principal while obtaining classification/ACLs from policy or a trusted business source.

Example creating metadata for chunks:

~~~java
import java.util.HashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

public class SecureDocumentFactory {

    public Document createChunk(
            String chunkId,
            String content,
            RetrievalScope scope,
            String sourceId,
            String visibility) {

        Map<String, Object> metadata = new HashMap<>();
        metadata.put("tenant_id", scope.tenantId());
        metadata.put("owner_id", scope.subjectId());
        metadata.put("visibility", visibility);
        metadata.put("source_id", sourceId);

        return new Document(chunkId, content, metadata);
    }
}
~~~

The example above assumes the uploader is also the owner. For documents imported from administrative systems or shared by group, owner and visibility must come from the corresponding policy rather than defaulting to whoever ran ingestion.

Before calling `VectorStore.add(...)`, verify:

- Tenant and owner are assigned by the server.
- Visibility belongs to the set of valid values.
- Source ID belongs to the current tenant.
- Classification complies with policy.
- Metadata keys and data types match the vector backend's schema/filter expectations.

If security metadata is incomplete, do not write the chunk into a shared collection.

## 6. Building a Mandatory Filter on the Server

A security filter must always be applied regardless of whether the client submits additional business filters. Example policy:

- Every document must belong to the authenticated tenant.
- `TENANT` documents are readable by any member of the tenant.
- `PRIVATE` documents are readable only by their owner.

Logical expression:

~~~text
tenant_id == authenticatedTenant
AND
(
    visibility == "TENANT"
    OR
    (visibility == "PRIVATE" AND owner_id == authenticatedSubject)
)
~~~

You can use Spring AI's `FilterExpressionBuilder`:

~~~java
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

var visibilityFilter = b.or(
    b.eq("visibility", "TENANT"),
    b.and(
        b.eq("visibility", "PRIVATE"),
        b.eq("owner_id", scope.subjectId())
    )
);

var mandatoryFilter = b.and(
    b.eq("tenant_id", scope.tenantId()),
    visibilityFilter
).build();
~~~

This filter is built inside the service using the resolved `RetrievalScope`. Clients cannot disable or replace `mandatoryFilter`.

If policies involve group ACLs, departments, classifications, or delegated access, extend the expression with values verified by the authorization service. Never add groups/roles supplied directly by the client. For complex ACLs, a permission service can generate a set of scoped resources or post-filter each candidate.

### Combining Business Filters

Users may ask to search within a document type, such as `document_type = "policy"`. This filter is an optional search predicate, not a security predicate.

Correct combination:

~~~java
var b = new FilterExpressionBuilder();

var mandatory = b.and(
    b.eq("tenant_id", scope.tenantId()),
    b.or(
        b.eq("visibility", "TENANT"),
        b.and(
            b.eq("visibility", "PRIVATE"),
            b.eq("owner_id", scope.subjectId())
        )
    )
);

var businessFilter = b.eq("document_type", "policy");

var finalFilter = b.and(mandatory, businessFilter).build();
~~~

The formula is always:

`finalFilter = mandatorySecurityFilter AND validatedBusinessFilter`

If the client sends no business filter, the mandatory filter still remains. If the business filter is invalid, reject the request or drop only the optional condition per the API contract; never drop the mandatory filter.

## 7. Attaching the Filter to Spring AI VectorStore

Example service performing semantic search:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;
    private final DocumentAuthorizationService authorizationService;

    public KnowledgeSearchService(
            VectorStore vectorStore,
            DocumentAuthorizationService authorizationService) {
        this.vectorStore = vectorStore;
        this.authorizationService = authorizationService;
    }

    public List<Document> search(
            String query,
            int requestedTopK,
            RetrievalScope scope) {

        if (scope == null) {
            throw new IllegalArgumentException(
                "Authenticated retrieval scope is required"
            );
        }

        int topK = Math.max(1, Math.min(requestedTopK, 50));

        FilterExpressionBuilder b = new FilterExpressionBuilder();

        var visibilityFilter = b.or(
            b.eq("visibility", "TENANT"),
            b.and(
                b.eq("visibility", "PRIVATE"),
                b.eq("owner_id", scope.subjectId())
            )
        );

        var securityFilter = b.and(
            b.eq("tenant_id", scope.tenantId()),
            visibilityFilter
        ).build();

        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(topK)
            .filterExpression(securityFilter)
            .build();

        List<Document> candidates =
            vectorStore.similaritySearch(request);

        return candidates.stream()
            .filter(document ->
                authorizationService.canRead(scope, document.getMetadata())
            )
            .limit(topK)
            .toList();
    }
}
~~~

`DocumentAuthorizationService` is an application-defined policy component. Post-filtering helps catch stale metadata, changed ACLs, or backend filters that do not cover every policy rule. It does not replace the mandatory filter on the vector query.

Example `canRead` that fails closed:

~~~java
import java.util.Map;

import org.springframework.stereotype.Service;

@Service
public class DocumentAuthorizationService {

    public boolean canRead(
            RetrievalScope scope,
            Map<String, Object> metadata) {

        if (scope == null || metadata == null) {
            return false;
        }

        Object tenant = metadata.get("tenant_id");
        if (!scope.tenantId().equals(tenant)) {
            return false;
        }

        Object visibility = metadata.get("visibility");

        if ("TENANT".equals(visibility)) {
            return true;
        }

        if ("PRIVATE".equals(visibility)) {
            return scope.subjectId().equals(metadata.get("owner_id"));
        }

        return false;
    }
}
~~~

In production, replace this illustrative policy with an authorization service that fully understands group ACLs, classifications, share expirations, and revoked permissions. Never use `return true` when metadata is missing or a policy state is unrecognized.

## 8. Ensuring the Filter Cannot Be Bypassed

A common design flaw is letting multiple services call `VectorStore.similaritySearch()` directly with varying request patterns. A single code path that forgets a filter can cause a data leak.

Encapsulate queries in a security-responsible repository/service:

- Only this class is allowed to call the vector store for sensitive data.
- Scope is a mandatory, non-nullable parameter.
- The mandatory filter is constructed in one single place.
- Provide no search overload without scope.
- Business filters are ANDed with the security filter.
- Post-retrieval checks run before returning Documents or passing them to an LLM.
- Tests verify every query path, including search, recommendations, and retrieval chains.

You can define a dedicated interface:

~~~java
public interface AuthorizedVectorSearch {
    List<Document> search(
        String query,
        int topK,
        RetrievalScope scope
    );
}
~~~

Controllers and RAG pipelines depend on this interface rather than injecting `VectorStore` directly. Administrative tasks that need to query across all data should use a separate service with privileged roles, auditing, and explicit boundaries.

## 9. Tenant Isolation: Shared Collection or Dedicated Collections?

There are several ways to organize multi-tenant data:

| Model | How it is applied | Advantages | What must be controlled |
|---|---|---|---|
| Shared collection | Single collection, each record has `tenant_id` | Easy to operate, fewer collections | Mandatory filters and isolation testing |
| Collection per tenant | Each tenant has a dedicated collection | Stronger data separation | Selecting the collection from the authenticated tenant |
| Dedicated database/schema | Separate storage tier per tenant | Suitable for strict isolation requirements | Connection, backup, and migration management |
| Partition/partition key | Backend supports partitioning data scope | Can narrow search space | Partitions do not replace authorization |

Regardless of the model chosen, tenant scope must still be derived from the principal. If choosing dedicated collections, never take the collection name directly from the client; the server maps the authenticated tenant to its permitted collection.

With a shared collection, the tenant filter is mandatory on every query. With dedicated collections, you must still verify the tenant-to-collection mapping and principal permissions to prevent accessing the wrong collection.

## 10. Never Let Missing or Invalid Metadata Widen Access

Security metadata is part of policy enforcement. The following situations must be handled by denying access:

- `tenant_id` is missing or blank.
- `owner_id` is invalid for a `PRIVATE` document.
- `visibility` has an unrecognized value.
- `source_id` belongs to another tenant.
- A metadata field has a type mismatch against the schema.
- The adapter does not support the filter field being used.
- The backend returns a filter error or cannot apply the predicate.

Never catch a filter exception and re-run the same query without a filter to “salvage” results. If the backend cannot apply the security filter, return a controlled error and log the incident.

For legacy data ingested before access metadata existed, run migration/backfill and verification. Never assume records missing metadata are public documents.

## 11. Post-Checking Permissions Before Building LLM Context

Backend filtering is an important defense layer, yet systems may also have complex ACLs or permissions revoked after ingestion. Therefore, candidates must be post-checked before use.

The RAG flow should be:

1. Authenticate the principal.
2. Resolve the retrieval scope.
3. Build the mandatory security filter.
4. Perform vector search within the permitted scope.
5. Post-check each `Document` against the current policy.
6. Drop unauthorized `Document` instances.
7. Only then rerank or construct prompt context.
8. Return the response according to the caller's permissions.

Never send raw candidates to the LLM before step 5. An LLM is not a policy engine and cannot be instructed “do not reveal” unauthorized documents as a security control.

If post-checking drops many candidates, you can over-fetch within the same security scope and filter afterward to reach `topK`. Never drop the tenant filter or expand into another tenant to make up the result count.

## 12. Protecting Read, Delete, and Update APIs by ID

A `Document` ID is not proof of ownership. A caller might guess or obtain another chunk's ID from logs, URLs, history, or another API.

For ID-based operations:

- Look up records within the current tenant scope.
- Verify owner/ACL before returning, updating, or deleting.
- Pass only verified IDs to the vector store.
- For batch IDs, verify the entire ID set and tenant.
- Do not reveal whether an ID exists if doing so exposes another tenant's resources.

Example deletion by ID list requiring prior authorization:

~~~java
public void deleteDocuments(
        List<String> requestedIds,
        RetrievalScope scope) {

    if (requestedIds == null || requestedIds.isEmpty()) {
        return;
    }

    List<String> authorizedIds =
        documentRepository.findReadableOrOwnedIds(
            scope.tenantId(),
            scope.subjectId(),
            requestedIds
        );

    if (authorizedIds.size() != requestedIds.size()) {
        throw new AccessDeniedException(
            "One or more documents are outside the authorized scope"
        );
    }

    vectorStore.delete(authorizedIds);
}
~~~

`documentRepository` is the application-managed business catalog. If relying solely on the vector store, there must be a way to look up IDs and metadata scoped by tenant before operating. Never call `vectorStore.delete(requestedIds)` directly from a controller.

For filter-based deletion, the filter must include the tenant and mandatory owner/ACL predicates. Never use a client-sent filter as the sole deletion condition.

## 13. Protecting Caches and Derived Data

Caching can undermine filters if cache keys omit permission scope. For example, two users submit the same question, and the second user receives the cached result from the first user.

Cache keys must include at minimum:

- Authenticated tenant ID.
- Subject ID if results depend on user-specific permissions.
- Permission/ACL version or policy revision.
- Collection/embedding profile.
- Normalized query and business filters.
- Retrieval/reranking algorithm version if results depend on it.

When permissions change, increment the permission version or invalidate affected caches. Never cache results containing private content under a key based solely on query text.

Apply the same principle to:

- Conversation memory.
- Reranker caches.
- Generated answer caches.
- Summaries or context generated from documents.
- Export files and background reports.

If outputs were derived from a document whose permissions were later revoked, define policies for cache lifetime, invalidation, and regeneration.

## 14. Background Ingestion and Asynchronous Tasks

`SecurityContextHolder` is typically bound to the request-handling thread. When offloading ingestion or retrieval to an executor or message queue, do not assume the security context propagates automatically to workers.

Recommended approach:

1. Upon receiving the request, authenticate and resolve the scope.
2. Record `tenantId`, `subjectId`, job ID, and request source in the job record.
3. The worker receives signed/controlled scope data from the internal queue or re-reads it from the job catalog.
4. The worker verifies tenant/source ownership before reading and writing vectors.
5. Before publishing or returning results, re-check current policies in case permissions changed.
6. Log audit events with the job ID and original actor.

Do not serialize an entire JWT access token into a message queue if the worker only needs a few claims. Do not trust messages from external queues without producer authentication and schema validation.

For long-running jobs, the initiator's permissions may be revoked during processing. Explicitly define whether jobs use creation-time permissions or current permissions; for sensitive data, re-verify policy before publishing or returning results.

## 15. Safe Filter Expressions and Native Queries

Spring AI supports portable metadata filters through `FilterExpressionBuilder`. Vector store adapters translate expressions into backend syntax. However, support for fields, data types, and operators varies across PGvector, Redis, Milvus, and other stores.

Key principles:

- Use metadata fields with clear schemas and consistent data types.
- Build expressions with the builder rather than string concatenation.
- Never accept raw filter expressions from clients.
- Allow only predefined business fields/operators.
- Always AND business filters with the security filter.
- Test actual translation on the deployed backend.
- If native expressions are needed, construct them from a trusted scope and isolate them in dedicated repository APIs.

Never use `nativeExpression` to override the mandatory filter. If an adapter supports multiple request types, ensure every type enforces the same policy.

## 16. Auditing and Logging Without Leaking Data

Recording retrieval actions supports incident investigation and proves policy enforcement. An audit event may contain:

| Field | Purpose |
|---|---|
| `event_id` | Event identifier |
| `timestamp` | Time of event |
| `subject_id` | Authenticated caller |
| `tenant_id` | Tenant scope |
| `action` | Search, read, delete, update |
| `resource_type` | Collection/document |
| `resource_ids` | Accessed IDs if policy permits logging them |
| `policy_version` | Policy version |
| `result` | Allowed, denied, partial |
| `trace_id` | Links request and backend trace |

Never write access tokens, API keys, full sensitive questions, chunk text, or prompts containing private documents into standard logs. If queries must be logged for debugging, apply masking, retention limits, and dedicated log access controls.

Metrics can track denied requests, missing tenant claim errors, candidates dropped during post-checks, and queries missing security filters. Avoid using raw user IDs or tenant IDs as high-cardinality metric labels; use audit logs or controlled IDs instead.

## 17. Testing Tenant Isolation and Authorization

Security tests must verify returned content, not just HTTP status codes.

Minimum test suite:

| Scenario | Expected result |
|---|---|
| User A searches in tenant A | Sees only documents permitted by policy A |
| User B searches the same question in tenant B | Does not see tenant A's private documents |
| User A tries sending `tenantId=tenant-B` | Server still uses tenant A from principal or rejects the request |
| JWT missing tenant claim | Denied; does not search with an empty filter |
| JWT with wrong issuer/audience/expired | Authentication fails |
| User B searches for a PRIVATE document owned by user A | Document is not returned |
| Metadata missing `tenant_id` | Post-check rejects it |
| Metadata with invalid visibility | Post-check rejects it |
| Business filter submitted | Mandatory filter is still ANDed |
| Backend filter fails | Fails closed; does not run an unfiltered query |
| Another tenant's ID submitted for deletion | Denied; not deleted |
| Two tenants share a query cache | Do not share cache entries when scopes differ |
| ACL revoked | Candidate is dropped before reaching LLM context |
| Async job runs after actor's permissions are revoked | Applies defined policy/revalidation rules |

### Integration Test with Two Tenants

Create test data with nearly identical content so semantic search would match both if unfiltered:

- Tenant A: a private document about refund policy.
- Tenant B: a private document about refund policy.
- Tenant A: a `PRIVATE` document owned by `user-A`.

Run searches as `user-A` and `user-B` principals. Verify `user-A` sees only matching tenant-A documents and `user-B` sees zero tenant-A documents. Then attempt to spoof the tenant query parameter and verify results remain unchanged or the request is rejected.

Tests should run against a real vector backend or compatible Testcontainers/fixtures. Mocking `VectorStore` verifies that the service constructs a filter, but does not prove the backend adapter actually translates the filter properly.

## 18. Common Security Pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Trusting `tenantId` from the request | Users switch tenants to read other data | Take tenant from the authenticated principal |
| Search without a mandatory filter | Cross-tenant data mixing | Enforce scope in the repository/service |
| Client-controlled ingestion metadata | Chunks tagged with forged owner/tenant | Server assigns security metadata |
| Filter overwritten by business filter | Loss of authorization predicates | Always AND mandatory and optional filters |
| Continuing when backend lacks filter support | May return out-of-scope candidates | Fail closed and verify the adapter |
| Post-checking only after the LLM receives context | Unauthorized content has crossed the boundary | Post-check before reranking/LLM |
| Deleting by ID without checking owner | IDOR; deleting another tenant's data | Query catalog and verify all IDs |
| Cache key containing only query | Returns another user/tenant's results | Include tenant, subject, and ACL version |
| Async worker lacking scope | Job processes wrong tenant's data | Store trusted scope in job record and revalidate |
| Logging raw chunks/prompts/tokens | Data and credential leakage | Minimal audit metadata, masking, and retention |

## 19. Step-by-Step Implementation Workflow

1. Identify the identity provider and subject, tenant, and roles/groups claims.
2. Configure Spring Security to verify token issuer, audience, signature, and expiration.
3. Create a single `RetrievalScopeResolver` to convert principals into scopes.
4. Design the metadata schema for tenant, owner, visibility, and ACLs.
5. Update ingestion so the server assigns access metadata.
6. Create a repository/service that only allows scoped searches.
7. Build the mandatory filter from scope and combine business filters with AND.
8. Post-check candidates against the current policy.
9. Pass only authorized candidates into responses, rerankers, and LLM context.
10. Protect ID-based reads/deletes/updates, caches, and async jobs.
11. Add audit events and security metrics.
12. Run integration tests with multiple tenants, owners, and spoofing attempts.

If legacy vector data already exists, backfill access metadata before opening endpoints under the new policy. During migration, temporarily pause queries against legacy collections or restrict queries to classified records. Never treat records missing metadata as public documents.

## 20. Pre-Production Checklist

- [ ] JWT/sessions are validated by trusted issuer and audience.
- [ ] Subject and tenant scope come from the principal, never from the request.
- [ ] Missing required claims reject retrieval.
- [ ] Ingestion assigns tenant/owner/visibility from trusted sources.
- [ ] Metadata schema contains fields required for authorization.
- [ ] Every search includes a mandatory server-side filter.
- [ ] Business filters are combined with AND.
- [ ] No fallback runs unfiltered queries when filtering fails.
- [ ] Candidates are post-checked before reranking and LLM calls.
- [ ] ID-based reads/deletes/updates verify tenant/owner/ACL.
- [ ] Cache keys include scope and permission version.
- [ ] Background jobs carry controlled scope and revalidate.
- [ ] Audit logs exclude tokens and unnecessary sensitive content.
- [ ] Integration tests prove zero cross-tenant reads.
- [ ] Legacy data is backfilled or blocked until classified.

## 21. Key Takeaways

- Authentication tells you who the caller is; authorization decides which documents they may read.
- Tenant, subject, and roles must come from a principal verified by Spring Security.
- Never use client-sent `tenantId` as a security boundary.
- Ingestion must attach tenant, owner, and visibility metadata from trusted sources.
- Every vector query must carry a mandatory server-side filter.
- Business filters are always ANDed with the security filter.
- Backend filters must be tested; filter failures must fail closed.
- Post-check permissions before placing candidates into responses or LLM context.
- Protect ID-based operations, caches, and background jobs with the same scope.
- Audit enough for investigation without logging tokens or unnecessary sensitive content.

When authenticated identities are translated into a retrieval scope and server-side mandatory filters, a Spring AI application can perform semantic search over a vector store while keeping data aligned with the system's tenants, owners, and access policies.

## References

- [Spring Security – OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [Spring AI – Vector Store API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html#_metadata_filters)
- [OWASP – Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP – Insecure Direct Object Reference Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html)
