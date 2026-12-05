# Deriving Tenant and Permissions from Server-Verified Identity

In a multi-tenant RAG system, every request needs to establish two things before retrieving data: who is making the request, and what they are permitted to do within which tenant. If an application reads `tenantId` or `role` directly from headers, query parameters, or client-submitted JSON payloads, users can alter those values to request another organization's data.

SPRING_AI_RAG must construct the tenant scope from an authenticated identity and server-managed authorization policies. Tokens may only be trusted after verifying their signature, issuer, audience, and expiration. The selected tenant must be verified for membership; effective permissions must be computed from membership, roles, resource policies, and current status. Only then should the verified scope be passed to the `VectorStore`, database, lexical search, tools, caches, and background jobs.

This lesson explains how to authenticate the principal, safely select a tenant, resolve permissions under a deny-by-default principle, enforce the tenant scope across the entire pipeline, and test to prevent cross-tenant access.

## 1. Separating Authentication, Tenant Selection, and Authorization

These three decisions are related but cannot substitute for one another.

- **Authentication:** verifying which principal the request comes from.
- **Tenant selection:** identifying which tenant the request intends to operate on.
- **Authorization:** determining whether that principal has permission to perform the action on resources within the selected tenant.

For example, a successfully signed-in user may be a member of both Tenant A and Tenant B. Their token proves their identity, but it does not mean they are allowed to access every document in both tenants. When a request selects Tenant B, the server must check current membership and the user's permissions in Tenant B.

| Component | Question | Source of Trust |
|---|---|---|
| Principal | Who is calling? | Security context after authentication |
| Tenant selection | Which tenant does the request want to operate on? | Client-requested value, used only as a selector |
| Membership | Does the principal belong to that tenant? | Trusted membership store or identity/policy service |
| Permission | Which actions may the principal perform? | Authorization policy, roles, and resource ACLs |
| Retrieval scope | Which data may the query search? | Server-constructed after checking the conditions above |

A tenant value sent by the client can serve to select a tenant, but it does not grant permissions on its own. Permissions are only granted after the server verifies that the principal holds an active membership and the policy allows the action.

## 2. Server-Side Tenant and Permission Resolution Flow

The flow should begin in the security filter chain. Unauthenticated requests must not be allowed to reach controllers that handle private data.

~~~mermaid
flowchart TD
    A["HTTP request + access token"] --> B["Spring Security Resource Server"]
    B --> C{"Valid signature, issuer, audience, expiration?"}
    C -->|No| D["401 Unauthorized"]
    C -->|Yes| E["Verified principal"]
    E --> F["Read tenant selected by request"]
    F --> G["Check current membership"]
    G --> H{"Principal belongs to tenant?"}
    H -->|No| I["403 or 404 per policy"]
    H -->|Yes| J["Compute effective permissions"]
    J --> K{"Permitted to perform action?"}
    K -->|No| L["403 Forbidden"]
    K -->|Yes| M["Create TenantScope"]
    M --> N["Database / VectorStore / Tools / Cache"]
~~~

The steps must follow the proper order:

1. Validate the token and construct a trusted principal.
2. Identify the tenant the request wants to use.
3. Check that the principal holds an active membership in that tenant.
4. Compute effective permissions based on roles, policies, and resources.
5. Create an immutable scope for the request.
6. Pass the scope to every data-access component.
7. Log the audit decision without logging tokens or secrets.

If any step cannot determine the tenant or permissions, deny by default. Never fall back to a default tenant or query all data to "try to answer."

## 3. Validating Tokens Before Reading Claims

With OAuth 2.0/OIDC, a Spring Boot application typically acts as a Resource Server. Spring Security can validate JWT access tokens using the issuer's public key/JWK.

Minimum checks include:

- Valid token signature per configured key and algorithm.
- Issuer (`iss`) matches a trusted issuer.
- Audience (`aud`) contains the audience intended for the current API.
- Expiration (`exp`) has not elapsed.
- Not-before (`nbf`) is active if the claim is used.
- Signing algorithm and key rotation follow security configuration.
- Token is an access token appropriate for the resource server, not mistaken for a client ID token.

Never manually decode a JWT and trust its payload. The payload can be read via base64url, but that does not prove the signature is valid. Only use claims after Spring Security has successfully validated the token.

### Configuring the Resource Server

Example Spring Security configuration:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/actuator/health").permitAll()
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(resourceServer -> resourceServer
            .jwt(Customizer.withDefaults())
        )
        .build();
}
~~~

The issuer can be configured via application properties:

~~~properties
spring.security.oauth2.resourceserver.jwt.issuer-uri=https://identity.example.com/issuer
~~~

Spring Security uses the issuer's metadata to locate JWKs and verify tokens. The application must also configure an audience validator suited to the API, because checking the issuer and signature alone does not prove the token was issued for the right service.

Property and URL examples are illustrative. In production, the issuer, JWK endpoint, audience, and algorithms must be configured from trusted environment settings.

### Explicit Audience Validation

If the API only accepts tokens issued for a specific audience, you can attach a validator to `JwtDecoder`. The following example uses a JWK Set URI and requires both the default issuer validation and the expected audience:

~~~java
@Bean
JwtDecoder jwtDecoder(
        @Value("${security.jwt.jwk-set-uri}") String jwkSetUri,
        @Value("${security.jwt.issuer-uri}") String issuer,
        @Value("${security.jwt.audience}") String audience) {

    NimbusJwtDecoder decoder =
        NimbusJwtDecoder.withJwkSetUri(jwkSetUri).build();

    OAuth2TokenValidator<Jwt> issuerValidator =
        JwtValidators.createDefaultWithIssuer(issuer);

    OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
        jwt.getAudience().contains(audience)
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token",
                    "Required audience is missing",
                    null
                )
            );

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
            issuerValidator,
            audienceValidator
        )
    );
    return decoder;
}
~~~

`NimbusJwtDecoder`, `JwtValidators`, `OAuth2TokenValidator`, `OAuth2TokenValidatorResult`, `OAuth2Error`, and `DelegatingOAuth2TokenValidator` belong to Spring Security OAuth2 Resource Server. The JWK URI must be obtained from a trusted issuer; when supporting multiple issuers, select the decoder against an allowlisted issuer. Acceptable signing algorithms must be configured according to system policy.

### Mapping Authorities from Claims

Spring Security can convert `scope` or `role` claims into `GrantedAuthority` instances. For example, if the issuer issues a `roles` claim:

~~~java
@Bean
JwtAuthenticationConverter jwtAuthenticationConverter() {
    JwtGrantedAuthoritiesConverter authoritiesConverter =
        new JwtGrantedAuthoritiesConverter();

    authoritiesConverter.setAuthoritiesClaimName("roles");
    authoritiesConverter.setAuthorityPrefix("ROLE_");

    JwtAuthenticationConverter converter =
        new JwtAuthenticationConverter();

    converter.setJwtGrantedAuthoritiesConverter(authoritiesConverter);
    return converter;
}
~~~

Then attach the converter to the Resource Server:

~~~java
.oauth2ResourceServer(resourceServer -> resourceServer
    .jwt(jwt -> jwt
        .jwtAuthenticationConverter(jwtAuthenticationConverter)
    )
)
~~~

Claim names and prefixes must match the contract with the identity provider. If the token uses `scope` or `scp`, configure the converter accordingly. Do not guess claim names based on field names sent by the client.

Roles inside a token are signed by the issuer, but freshness still matters. For sensitive operations, membership or permissions may have been revoked after the token was issued. Look up the live policy or use short-lived tokens along with an appropriate permission update mechanism.

## 4. Building an Internal Principal from SecurityContext

After the Resource Server validates the token, the application can retrieve the principal from `Authentication`. Business services should not manually parse the `Authorization` header string.

Example internal identity type:

~~~java
public record VerifiedIdentity(
    String subjectId,
    String issuer,
    Set<String> tokenAuthorities
) {}
~~~

Mapper extracting data from a `Jwt` verified by Spring Security:

~~~java
public VerifiedIdentity from(Jwt jwt) {
    List<String> roles = jwt.getClaimAsStringList("roles");

    return new VerifiedIdentity(
        jwt.getSubject(),
        jwt.getIssuer().toString(),
        roles == null ? Set.of() : Set.copyOf(roles)
    );
}
~~~

This snippet illustrates extracting the subject and role claim. Claim names must follow the actual issuer. If using `JwtAuthenticationConverter`, you can read the converted authorities from `Authentication` instead of reading the claim again.

### Choosing a Stable Subject

Use the issuer and subject pair (`iss`, `sub`) as the stable principal identifier. Do not use email as the primary key because emails can change, be reused, or fail to be unique across issuers.

If the system supports multiple identity providers, the subject should be namespaced by issuer:

~~~text
principalKey = issuer + "|" + subject
~~~

Do not use a display name, client-supplied username, or arbitrary header to substitute for the authenticated principal.

## 5. Tenant ID in Token vs. Tenant Selected by Request

Some identity providers issue claims such as `tenant_id`, `org_id`, or an organization list. Signed claims can be a trustworthy signal of context at token issuance time, but you must understand the issuer's semantics.

There are three scenarios:

1. The token contains only a single active tenant, and the issuer guarantees the token was issued after checking membership.
2. The token contains a list of tenants that the principal previously had or currently has access to.
3. The token contains no tenant; the application must query a membership service.

Do not treat every claim named `tenant_id` as sufficient proof to access data. The claim may be stale, may not reflect the active tenant, or may not reflect resource-specific permissions.

If the client sends a tenant via header, path, or body, treat it as the requested tenant. The server must verify membership before using it:

~~~http
X-Tenant-ID: tenant-b
~~~

This value does not turn the sender into a member of Tenant B. If the principal only has Tenant A permissions, the request must be rejected.

Subdomains such as `tenant-b.example.com` are also merely a way to select a tenant. The server must still verify that the authenticated user has access to that tenant.

## 6. Checking Membership Before Building TenantScope

The membership store may be the application's database, an organization management service, or an authorization service. The result must determine at least:

- Which principal.
- Which tenant.
- Membership status.
- Roles or groups within the tenant.
- Effective period.
- Restriction conditions, if any.

Example:

~~~java
public record TenantMembership(
    String tenantId,
    String subjectId,
    Set<String> roles,
    Set<String> accessGroups,
    boolean active
) {}
~~~

Service resolving the tenant:

~~~java
public TenantMembership requireMembership(
        VerifiedIdentity identity,
        String requestedTenantId) {

    TenantMembership membership =
        membershipRepository.findMembership(
            identity.issuer(),
            identity.subjectId(),
            requestedTenantId
        ).orElseThrow(() ->
            new AccessDeniedException("Tenant membership not found")
        );

    if (!membership.active()) {
        throw new AccessDeniedException("Tenant membership is inactive");
    }

    return membership;
}
~~~

The repository method and exception type are application-defined examples. In practice, queries should filter by issuer, subject, tenant, and status directly in the database. Do not load all memberships for a tenant and search for the principal in Java when you can query directly.

### Memberships Can Be Revoked

An unexpired access token does not necessarily mean the membership is still valid. If an admin has just revoked a user's access, the application needs a strategy for the change to take effect within an acceptable window:

- Query membership/policy per request for sensitive operations.
- Cache memberships for a short duration with explicit invalidation.
- Use a policy version or authorization epoch.
- Revoke sessions/tokens where supported by the identity provider.
- Limit access token lifetimes.

Do not use long-lived caches without a mechanism to handle permission revocation.

## 7. Resolving Effective Permissions Instead of Only Reading Roles

A role is only one input to an authorization decision. A user with the `SUPPORT` role in Tenant A might still not be permitted to view documents belonging to the `LEGAL-RESTRICTED` group.

Effective permissions may depend on:

- Principal and account type.
- Tenant membership and status.
- Roles within the tenant.
- Access groups.
- Resource type and classification.
- The requested action.
- Document status or effective period.
- Separation-of-duties or approval rules.

A conceptual model:

\[
EffectiveAccess =
Identity \land ActiveMembership \land TenantPolicy
\land ResourcePolicy \land ActionPermission
\]

This is a logical model, not a mandatory boolean calculation in code. The policy engine may implement RBAC, ABAC, or a combination of both.

### RBAC

Role-Based Access Control assigns permissions by role, such as `TENANT_ADMIN`, `SUPPORT_AGENT`, or `KNOWLEDGE_READER`. This is easy to manage when permissions are relatively stable.

### ABAC

Attribute-Based Access Control makes decisions based on attributes of the principal, resource, and environment. For example, a user can only view documents whose classification does not exceed their clearance and whose `accessGroup` intersects with their groups.

### Deny by default

If the policy has no explicit allow rule, deny. Do not infer permissions merely because the user is signed in or belongs to the tenant.

## 8. Creating an Immutable TenantScope for the Request

After authenticating the principal, selecting the tenant, checking membership, and resolving permissions, the server can construct an internal scope:

~~~java
public record TenantScope(
    String tenantId,
    String subjectId,
    Set<String> roles,
    Set<String> permissions,
    Set<String> accessGroups,
    String policyVersion
) {
    public TenantScope {
        roles = Set.copyOf(roles);
        permissions = Set.copyOf(permissions);
        accessGroups = Set.copyOf(accessGroups);
    }

    public void requirePermission(String permission) {
        if (!permissions.contains(permission)) {
            throw new AccessDeniedException("Permission denied");
        }
    }
}
~~~

`TenantScope` is an application-defined object created on the server and passed explicitly to downstream services. Using immutable collections prevents any component from modifying permissions while the request is in flight.

The scope should contain only necessary information. Never put raw JWTs, refresh tokens, or secrets into this object. If tracing is needed, use an encoded subject reference or an appropriate internal identifier.

Example resolver:

~~~java
public TenantScope resolve(
        VerifiedIdentity identity,
        String requestedTenantId) {

    TenantMembership membership =
        membershipService.requireMembership(
            identity,
            requestedTenantId
        );

    EffectivePermissions effective =
        permissionService.resolve(
            identity,
            membership
        );

    return new TenantScope(
        membership.tenantId(),
        identity.subjectId(),
        membership.roles(),
        effective.permissions(),
        membership.accessGroups(),
        effective.policyVersion()
    );
}
~~~

Never construct `TenantScope` by copying `tenantId`, `roles`, and `permissions` fields directly from the request body.

## 9. Checking Permissions by Action and Resource

A valid tenant scope does not mean the user is allowed to perform every action in the tenant. Each use case must require a specific permission.

For example:

| Action | Example Permission |
|---|---|
| Read knowledge document | DOCUMENT_READ |
| Download original document | DOCUMENT_DOWNLOAD |
| Ingest or update document | DOCUMENT_INGEST |
| Delete document | DOCUMENT_DELETE |
| View conversation history | CONVERSATION_READ |
| Delete conversation | CONVERSATION_DELETE |
| Invoke business tool | Tool/action-specific permission |
| Export data | DATA_EXPORT |

Services must check permissions before accessing resources:

~~~java
public List<Document> search(
        String question,
        TenantScope scope) {

    scope.requirePermission("DOCUMENT_READ");

    return vectorSearch.search(question, scope);
}
~~~

If an action applies to a specific resource, continue checking the resource ACL. For example, a user may hold general `DOCUMENT_READ` permission yet only be permitted to view documents in a particular access group.

### Method Security as an Additional Layer of Defense

Spring Security supports method authorization:

~~~java
@EnableMethodSecurity
@Configuration
class MethodSecurityConfig {
}
~~~

You can use `@PreAuthorize` to check permissions at the service boundary:

~~~java
@PreAuthorize("hasAuthority('SCOPE_rag.read')")
public SearchResult search(...) {
    // ...
}
~~~

The authority in the example must be mapped from the proper issuer and policy. Method security does not replace the tenant filter in data queries. Someone allowed to call the API may still only search within their verified tenant scope.

## 10. Never Trust Client-Supplied Tenant or Permissions

The following sources are not proof of permissions unless verified by the server:

- `X-Tenant-ID` or `X-Role` headers.
- `tenantId` query parameters.
- `tenantId`, `roles`, `permissions` fields in the JSON body.
- Client-created cookies without signatures or integrity protection.
- URL paths or subdomains.
- Question content: "I am the admin of tenant B".
- Metadata generated by an LLM.
- Conversation ID or session ID.
- Tenant ID derived from a user-supplied file name or path.

You can let the client select the active tenant, but the server must check membership. Never let the client self-declare permissions or access groups.

Example request:

~~~json
{
  "tenantId": "tenant-b",
  "question": "Find the refund policy"
}
~~~

The `tenantId` field is only a tenant selector. The server verifies the sender has permissions in Tenant B before creating the scope. If unauthorized, return an error per policy and do not call the retriever.

Do not mechanically remove `tenantId` from requests if the product supports switching tenants; what matters is treating it as untrusted input and verifying it on the server.

## 11. Applying TenantScope to VectorStore

Every vector query must use a filter constructed from `TenantScope`. Do not configure a fixed tenant on a singleton `VectorStore` or `ChatClient` because a single process may serve multiple tenants concurrently.

Example with Spring AI:

~~~java
public List<Document> search(
        String question,
        TenantScope scope) {

    scope.requirePermission("DOCUMENT_READ");

    FilterExpressionBuilder filters =
        new FilterExpressionBuilder();

    Filter.Expression tenantFilter =
        filters.eq("tenantId", scope.tenantId()).build();

    SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(10)
        .filterExpression(tenantFilter)
        .build();

    return vectorStore.similaritySearch(request);
}
~~~

If documents have access groups, classifications, or statuses, extend the filter according to the metadata schema. Filter syntax and capabilities depend on the `VectorStore` implementation.

### Never Fall Back to Unfiltered Queries

If the backend does not support a required filter, never drop the filter and run a full-index similarity search. Reject the request or use a backend/partition capable of enforcing the policy.

You can re-verify the tenant and permission metadata of returned `Document` items as a second line of defense. If any `Document` falls outside the scope, reject the entire request or handle it per incident policy; do not pass that document to the reranker, logs, or prompt.

## 12. Applying the Same Scope to Databases and Lexical Search

`VectorStore` is only one source. If the application also uses SQL, Elasticsearch, Azure AI Search, or other search systems, every branch must receive the same `TenantScope`.

Example repository:

~~~java
@Query("""
    select d
    from KnowledgeDocument d
    where d.tenantId = :tenantId
      and d.status = 'PUBLISHED'
      and d.deleted = false
    """)
List<KnowledgeDocument> findPublishedByTenant(
    @Param("tenantId") String tenantId
);
~~~

This example illustrates a query with a tenant condition. For resource ACLs, add access group/classification conditions or the corresponding policy join.

Data-layer principles:

- Every read/update/delete includes a tenant condition.
- Never call `findById(id)` for tenant data without verifying the tenant/resource ACL.
- Unique constraints must include the tenant if IDs are only unique within a tenant.
- Background cleanup must be strictly scoped to the proper tenant.
- Exports and reports must check permissions.
- If using database row-level security, set the context per transaction and ensure connection pools never retain the previous request's tenant.

Row-level security can serve as an additional defense layer. It does not replace authorization in application services, and it must be tested with connection reuse, transaction rollbacks, and every database role the application uses.

## 13. Ingestion Must Attach Tenant Metadata from a Trusted Source

Retrieval-time filters only work if metadata is assigned accurately from the start.

When ingesting documents, `tenantId` must come from the document management source or a verified authorization context:

~~~java
public Document toChunk(
        SourceDocument source,
        AuthorizedIngestionContext context) {

    context.requirePermission("DOCUMENT_INGEST");

    return Document.builder()
        .id(source.chunkId())
        .text(source.text())
        .metadata("tenantId", context.tenantId())
        .metadata("docId", source.documentId())
        .metadata("accessGroup", source.accessGroup())
        .metadata("classification", source.classification())
        .metadata("sourceVersion", source.version())
        .build();
}
~~~

`AuthorizedIngestionContext` is an application-defined internal type. Never trust `tenantId` in file metadata, file names, or uploader JSON fields unless ownership has been verified.

Controls must cover:

- Creating new chunks.
- Version upserts.
- Deleting documents.
- Re-indexing.
- Moving documents between tenants.
- Bulk imports.
- Syncing from external connectors.

Moving a document between tenants is a sensitive operation: verify permissions in both source and destination tenants, emit an audit event, and update all related indexes and caches.

## 14. Propagating Scope Across Rerankers, Tools, and External Services

If retrieval returns tenant-scoped candidates, but a reranker or tool is invoked without the scope, data can still be misused.

Every component must receive the scope explicitly:

- Lexical and vector retrievers.
- Document joiners or fusion services.
- Rerankers if data is sent externally.
- Context builders and citation resolvers.
- Tools calling business APIs.
- Export services.
- Caches and session stores when holding private data.

For external rerankers, check whether the provider is permitted to process that tenant's content, whether region or data residency requirements apply, and send only the necessary fields.

Tools must never take the tenant from what the model says. For example, if the model asks to "look up orders in tenant-b", the tool must use the request's verified scope; if targeting another tenant, a separate authorization step is required.

## 15. Propagating Scope Across Async and Reactive Pipelines

A common mistake is storing the current tenant in a static variable or `ThreadLocal` and expecting every thread to read the right value. When requests run in parallel, thread pools are reused, or tasks execute asynchronously, the scope can be lost or leak from a prior request.

Prefer passing `TenantScope` as an explicit parameter:

~~~java
executor.execute(() ->
    retrievalService.search(question, tenantScope)
);
~~~

If using an event/job queue, pass only a tenant reference and request context verified at enqueue time. When the worker executes, re-verify the tenant status, membership, or service permissions against current policy. Do not treat a message queue payload as a trusted authority source merely because it came from an internal queue.

For reactive pipelines, use context propagation appropriate for Reactor/Spring Security and pass the scope via a controlled context. Never mix `ThreadLocal` with reactive scheduling without explicit propagation configuration.

If `ThreadLocal` is unavoidable to integrate a legacy library:

- Set the scope at the request boundary.
- Clear it in a `finally` block.
- Never store the scope in a static singleton.
- Test thread reuse and exception paths.
- Never let async tasks use an expired scope without re-verifying it.

## 16. Protecting Caches by Tenant and Permissions

Cache keys must include all factors that alter results or permissions:

~~~text
tenantId
+ authorizationScopeFingerprint
+ indexVersion
+ retrievalStrategy
+ normalizedQueryHash
~~~

If caching answers that depend on conversation history, include the session/conversation identity and history version:

~~~text
tenantId
+ authorizationScopeFingerprint
+ sessionId
+ sessionVersion
+ promptVersion
+ modelVersion
~~~

Never use only the query text as the cache key. Two tenants can ask the same question while having different documents, permissions, and answers. Two users in the same tenant can also belong to different access groups.

When membership or policies change, caches under the old scope must be invalidated or re-checked. A cache hit must not bypass authorization: before returning content, confirm the current request still has permission to view the result.

## 17. Distinguishing Tenant Permissions from Conversation Permissions

`TenantScope` controls access to tenant data. Conversation/session ACLs control who may read or write conversation history.

Someone may belong to Tenant A yet not be allowed to view a colleague's conversation in Tenant A. Conversely, someone invited to a collaborative conversation does not automatically gain access to all tenant documents.

Therefore:

- Check conversation owner/members before reading a session.
- Check tenant membership before selecting a tenant.
- Check resource permissions before retrieval.
- Never use `conversationId` as a tenant credential.
- Never use `tenantId` as a shared session ID for all users.

If a conversation is shared, store the member list and permissions per conversation separately. Every request must still verify that the current caller remains an authorized member.

## 18. Using Method Security and Service Boundaries

Controllers can be protected with authentication and method security, but the service/data access layer must still receive the scope and enforce conditions.

A controller may accept a tenant selector from the request:

~~~java
@PostMapping("/rag/search")
public SearchResponse search(
        @AuthenticationPrincipal Jwt jwt,
        @RequestBody SearchRequestDto request) {

    VerifiedIdentity identity = identityMapper.from(jwt);

    TenantScope scope = tenantScopeResolver.resolve(
        identity,
        request.tenantId()
    );

    return ragSearchService.search(
        request.question(),
        scope
    );
}
~~~

Here `request.tenantId()` is only the tenant the client wishes to select. `tenantScopeResolver` checks membership and permissions before returning the scope. Never pass the request DTO directly to repositories or `VectorStore`.

The business service continues verifying permissions:

~~~java
public SearchResponse search(
        String question,
        TenantScope scope) {

    scope.requirePermission("DOCUMENT_READ");

    List<Document> documents =
        retriever.retrieve(question, scope);

    return responseMapper.toResponse(documents, scope);
}
~~~

Both the controller and service enforce boundaries. Never rely solely on the endpoint requiring authentication.

## 19. Handling Administrative Accounts and Support Access

Some systems have support/admin users who need access to multiple tenants' data. This is a privileged permission and should not be inferred merely from a role named `ADMIN`.

Requirements may include:

- A dedicated cross-tenant permission, such as `TENANT_SUPPORT_ACCESS`.
- Access reason or ticket reference.
- Explicit tenant selection and policy validation.
- Time limits or data scope restrictions.
- Mandatory audit events.
- Additional approval for sensitive data.
- A UI that clearly displays which tenant is currently being accessed.

Never create a wildcard tenant scope for all admins by default. If a support mode exists, represent it explicitly in the scope and verify it in every service. Every cross-tenant access must have an audit trail and be reviewed per policy.

## 20. Auditing and Observability of Authorization Decisions

A useful audit log shows who requested what action in which tenant and which policy decided allow/deny.

Fields to record:

| Field | Meaning |
|---|---|
| requestId | Request identifier |
| subjectRef | Principal reference, optionally pseudonymized |
| tenantId | Selected tenant |
| action | Requested action |
| resourceType/resourceRef | Resource type and identifier |
| decision | ALLOW or DENY |
| policyVersion | Policy version |
| reasonCode | Controlled reason code |
| timestamp | Decision timestamp |
| sourceService | Component making the decision |

Never write raw access tokens, refresh tokens, secrets, or full document contents into audit logs. Avoid logging sensitive claims unnecessarily.

Useful metrics:

- Authorization allow/deny counts by action.
- Membership lookup latency and error rate.
- Missing tenant filter count — target zero.
- Cross-tenant access attempt count.
- Unauthorized document returned count — target zero.
- Policy cache age and invalidation delay.
- Scope propagation failures.
- Tool authorization denials.

Do not use `tenantId` as an unbounded-cardinality metric label if the system has very many tenants. Use controlled logs/traces or group by tenant tier instead of creating a time series per ID.

## 21. Testing Against Tenant Spoofing and Cross-Tenant Access

Test both happy paths and negative paths. A denied request must be blocked before any retriever or tool accesses data.

| Scenario | Expectation |
|---|---|
| Valid token, active Tenant A membership | Resolve Tenant A scope |
| A's token sends X-Tenant-ID: B | Deny if A lacks B membership |
| User belonging to A and B selects B | Allow only if membership and policy in B are valid |
| Modifying roles in JSON body | No change to permissions |
| Token with invalid signature/issuer/audience | 401 before controller |
| Expired or not-yet-valid token | 401 |
| Recently revoked membership | Deny per freshness policy |
| User has role but lacks resource ACL | Deny restricted document |
| Vector filter missing tenant | Test must fail |
| Lexical branch ignores scope | Test must detect and block |
| Identical cached query between A and B | Never serve cross-tenant cache |
| Async job receives spoofed tenant payload | Worker re-verifies and denies |
| Conversation ID belongs to another user | Do not read history |
| Support admin accesses tenant | Require dedicated permission and audit |

### Integration Tests Should Verify the Interception Point

Do not assert only HTTP 403. Verify that the retriever, repository, or tool is never invoked when authorization fails:

~~~java
mockMvc.perform(post("/rag/search")
        .with(jwt().jwt(jwt -> jwt
            .subject("user-a")
            .claim("roles", List.of("USER"))))
        .header("X-Tenant-ID", "tenant-b")
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {
              "tenantId": "tenant-b",
              "question": "Find internal policies"
            }
            """))
    .andExpect(status().isForbidden());

verifyNoInteractions(vectorStore);
~~~

This is an illustrative example using Spring Security Test. Mock JWT configuration does not test real signature validation; add integration tests with a test issuer/JWK to verify the Resource Server actually checks issuer, audience, and signature. Authorization tests and token validation tests are two distinct layers.

## 22. Common Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| User changes header to view another tenant | Trusting X-Tenant-ID as permission source | Use header only as tenant selector and verify membership |
| Valid JWT but permissions were revoked | Trusting only role claims in token | Resolve live membership/policy or bound staleness window |
| Token from another app accepted | Missing audience check | Configure audience validator on resource server |
| Decoding JWT and using claims directly | Skipping signature and issuer validation | Use Spring Security Resource Server |
| User in tenant can view all documents | Checking only membership, skipping resource ACL | Combine roles, access groups, and document policies |
| Vector search safe but SQL leaks | Applying filter only on VectorStore | Enforce tenant across every data access path |
| Cache returns another tenant's data | Cache key missing scope | Partition cache by tenant and permission fingerprint |
| Async task uses wrong tenant | Relying on ThreadLocal or unverified payload | Pass scope explicitly and revalidate in worker |
| Admin can view all tenants without audit | Overly broad admin role | Dedicated, time-bound, audited support permission |
| Ingestion tags tenant from uploaded file | Trusting client-controlled metadata | Assign tenant from authorized source registry |
| Test checks only 403 response | Not verifying whether retriever was called | Assert zero interactions with data layer |
| Permission cache keeps stale permissions | Long TTL or missing invalidation | Version policies and shorten cache lifetime |

## 23. Hands-On Exercise: Securing a Multi-Tenant RAG Endpoint

Build a test application with two tenants, two users, and a knowledge base containing tenant-specific documents.

1. Configure Spring Security Resource Server with a trusted issuer.
2. Configure an audience validator for the RAG API.
3. Generate test tokens for user A and user B with distinct subjects.
4. Create a membership store recording user A in Tenant A and user B in Tenant B.
5. Create a service that resolves tenant membership and effective permissions.
6. Define an immutable `TenantScope` without raw tokens.
7. Create an endpoint accepting a tenant selector and a question.
8. Verify membership before calling `RagSearchService`.
9. Attach tenant metadata to `Document` objects during ingestion.
10. Build a `VectorStore` search filter from `TenantScope`.
11. Add a lexical retriever and confirm the same scope is applied.
12. Construct cache keys containing tenant and authorization scope fingerprint.
13. Try sending tenant B using user A's token; confirm rejection before retrieval.
14. Try modifying role/permission fields in the body; confirm no effect.
15. Revoke membership and verify the next request is rejected per policy.
16. Run async retrieval and confirm the scope propagates accurately.
17. Record audit events for both ALLOW and DENY decisions.
18. Verify logs do not contain raw tokens or sensitive content.

The exercise succeeds when tenants are resolved from the authenticated principal and live membership; every data access path enforces the same scope; tenant-spoofing requests are blocked before retrieval; and audits explain why an action was allowed or denied.

## 24. Pre-Release Checklist

- [ ] Resource Server verifies token signature, issuer, and expiration.
- [ ] Audience is validated for the exact API.
- [ ] JWTs are never manually decoded and trusted without verification.
- [ ] Principals use stable issuer and subject identifiers.
- [ ] Request-supplied tenant is treated solely as a tenant selector.
- [ ] Membership is verified server-side.
- [ ] Strategy exists for revoked memberships and permissions.
- [ ] Effective permissions are computed from tenant, roles, and resource policies.
- [ ] Authorization denies by default when no allow rule matches.
- [ ] `TenantScope` is an internal immutable object containing no tokens.
- [ ] Services enforce action-level permissions.
- [ ] Both `VectorStore` and lexical retrievers apply the tenant filter.
- [ ] Database reads, updates, and deletes include tenant conditions.
- [ ] Ingestion assigns tenant metadata from a verified source.
- [ ] Rerankers, tools, exports, and citation resolvers receive the same scope.
- [ ] Async workers re-verify permissions per policy.
- [ ] Cache keys include tenant and authorization scope fingerprint.
- [ ] Conversation ACLs are checked separately from tenant ACLs.
- [ ] Cross-tenant admins have dedicated, scoped, and audited permissions.
- [ ] Audits record decisions and policy versions without storing secrets.
- [ ] Integration tests verify the data layer is not called on denial.
- [ ] Tests verify token signature, issuer, audience, and expiry.
- [ ] Tests cover tenant spoofing, cache isolation, and async propagation.

A verified identity tells you who is calling; membership tells you whether they belong to the tenant; authorization policy decides what they may do. In SPRING_AI_RAG, execute these three steps on the server and create a `TenantScope` to pass to every data-access component. When tenant and permissions never depend on headers, bodies, or model claims, the application can serve multiple organizations on shared infrastructure while maintaining strict control over retrieval, conversations, caches, tools, and citations.

## 25. References

- Spring Security Reference — OAuth 2.0 Resource Server JWT: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html
- Spring Security Reference — Authorization: https://docs.spring.io/spring-security/reference/servlet/authorization/index.html
- Spring Security Reference — Method Security: https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- Spring Security Reference — Testing OAuth 2.0: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- Spring AI Reference — Vector Stores and Metadata Filters: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- OAuth 2.0 Security Best Current Practice (RFC 9700): https://www.rfc-editor.org/rfc/rfc9700
- OpenID Connect Core 1.0: https://openid.net/specs/openid-connect-core-1_0.html
