# Consent Service in an OAuth 2.0 Authorization Server

## 1. What Problem Does the Consent Service Solve?

When a user logs into an application using OAuth 2.0/OpenID Connect (OIDC), a screen may appear asking: **"Do you allow this application to view your profile and read your document list?"**. The decision to approve or deny the permissions requested by the client is **authorization consent**.

In an **Authorization Server**, the consent service is the component that **looks up, records, and removes a user's approval** for a client across a set of granted permissions/scopes. It enables the Authorization Server to know what the user previously agreed to during earlier grants, deciding whether to prompt again and within what bounds the authorization flow may proceed.

This lesson belongs to the **Authorization server** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its concepts connect to the trust model and secure token lifecycle: the Authorization Server issues access tokens/refresh tokens; the Resource Server validates JWT or opaque access tokens and checks claims, scope, and audience; the consent service manages user choices but **does not replace** client authentication, permission checks, token lifetime controls, or revocation mechanisms when credentials are stolen or replayed.

**Implementation context:** the Java snippets illustrate Spring Authorization Server on Spring Security 6 and Spring Boot 3, using Authorization Code + PKCE. Some extension points and consent display policies depend on the specific version and customization of the Authorization Server; always verify against the actual dependencies in your project.

### Learning Objectives

After studying this lesson, you will be able to:

1. Distinguish login, client authorization, consent, and token issuance.
2. Describe where the consent service participates in the Authorization Code/OIDC flow.
3. Understand the `OAuth2AuthorizationConsent` record, its identifying key, and stored `GrantedAuthority` instances.
4. Use `OAuth2AuthorizationConsentService`, `InMemoryOAuth2AuthorizationConsentService`, and `JdbcOAuth2AuthorizationConsentService` within their proper scope.
5. Design a consent screen and decision-saving API with CSRF protection, anti-privilege-escalation checks, and binding to the actual authorization request.
6. Explain how removing consent differs from revoking existing access tokens/refresh tokens.
7. Test scenarios covering partial consent, incremental scopes, denial, revocation, and multiple clients/users.

## 2. Distinguishing Four Easily Confused Decisions

Consider a user who wants to allow the `photo-editor` application to read and edit photos stored at `photos-api`.

| Concept | Question to Answer | Responsible Component |
|---|---|---|
| **Authentication** | Who is acting? Have they logged in validly? | Authorization Server's login/IdP mechanism. |
| **Client validation** | Is `photo-editor` registered, using the right redirect URI, grant type, PKCE, and allowed scopes? | Registered client repository and Authorization Server policy. |
| **Consent** | Does the account owner approve the client receiving read/edit permissions for this request? | Consent workflow and consent service. |
| **Authorization at the API** | Is this access token valid, matching audience/scope, and permitted to act on a specific photo? | Resource Server and business authorization. |

A user **successfully logging in** does not mean they agreed to let every client access their data. A user **granting consent** also does not mean the client may request scopes outside its configuration, that tokens are issued forever, or that the Resource Server can skip object-level authorization.

Consent is an **authorization decision between a user and a client**, not a type of access token.

### Simple Example

A client is registered with scopes `photos.read` and `photos.write`. In one request, the client asks only for `photos.read`.

- If the user approves `photos.read`, consent records that permission.
- Consent does not automatically grant `photos.write` simply because the client registration supports that scope.
- When the client later asks for `photos.write` as well, Authorization Server policy may require additional consent.
- Even after `photos.read` is approved, `photos-api` must still validate the access token and access permissions for the specific album/photo.

Therefore, clearly separate **registered scopes**, **requested scopes**, **consented scopes**, and **effective scopes issued in the token**. These four sets can differ.

## 3. Where Does Consent Fit in the Authorization Code Flow?

The common flow is a web or mobile application using Authorization Code + PKCE. The user interacts with the Authorization Server via a browser; the Authorization Server authenticates the user and may display a consent screen before issuing an authorization code.

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as Client application
    participant B as Browser
    participant AS as Authorization Server
    participant CS as Consent service
    participant RS as Resource Server

    U->>C: Wants to connect account
    C-->>B: Redirect to /oauth2/authorize<br/>client_id, redirect_uri, scope, state, PKCE
    B->>AS: Authorization request
    AS->>AS: Validate client, redirect_uri, scopes, PKCE
    alt User not logged in
        AS-->>B: Prompt login
        U->>B: Log in
        B->>AS: Resume authorization request
    end
    AS->>CS: findById(registeredClientId, principalName)
    CS-->>AS: Previously consented authorities or null
    alt Consent required
        AS-->>B: Page showing scopes to decide
        U->>B: Approve or deny
        B->>AS: Submit choice with state and CSRF protection
        AS->>AS: Verify decision belongs to valid request
        opt User approves
            AS->>CS: save(updated consent)
        end
    end
    alt Request approved
        AS-->>B: Redirect to client with code and state
        B->>C: Send code
        C->>AS: /oauth2/token + code_verifier
        AS-->>C: Access token and other tokens if eligible
        C->>RS: Call API with access token
        RS-->>C: Validate token, audience, scope, object permissions
    else User denies
        AS-->>B: Authorization error, usually access_denied
    end
~~~

**Key points in the flow:**

- Consent occurs during the **authorization interaction**, typically before the authorization code is issued. It does not happen inside the Resource Server on each API request.
- The consent service **does not directly issue authorization codes or access tokens**. The Authorization Server uses the consent outcome within the overall authorization pipeline.
- The client must verify `state` on the authorization response to bind the response to its request session. PKCE protects the code exchange, and the redirect URI must match allowed configuration.
- Handling partial approval or denial depends on Authorization Server policy and client scope semantics. Scopes the user has not approved must never be granted automatically if policy requires consent.

## 4. Data Model: OAuth2AuthorizationConsent

In Spring Authorization Server, the central abstraction is `OAuth2AuthorizationConsent`. A consent record links **one registered client** to **one principal** and the set of approved authorities.

~~~text
OAuth2AuthorizationConsent
├── registeredClientId : internal ID of RegisteredClient
├── principalName      : principal identifier at the Authorization Server
└── authorities        : set of stored GrantedAuthority instances
                          e.g.:
                          SCOPE_photos.read
                          SCOPE_photos.write
~~~

**The identifying key** is typically the pair `(registeredClientId, principalName)`.

Distinguish carefully:

- `registeredClientId` is the internal ID of the `RegisteredClient` record, not necessarily equal to the public OAuth `client_id` string.
- `principalName` is the principal name used by the Authorization Server; when a system has multiple issuers, tenants, or identity providers, design this name to uniquely identify the subject and avoid account collisions.
- `authorities` stores consented `GrantedAuthority` instances. For common scopes, values are typically represented as `SCOPE_photos.read`. Other authority forms may appear in custom applications; determine their semantics before reading/writing.

A consent record **is not** login credentials, passwords, JWT signing keys, access tokens, refresh tokens, or introspection state. Nor does it mean all stored authorities are issued in every subsequent token. The Authorization Server must still apply the scope request, client registration, user policy, and token issuance rules.

### Existing Consent Is Not a Global Permission

Suppose:

~~~text
User: user-123
Client: photo-editor (registeredClientId = rc-photo-9)
Consented: [SCOPE_photos.read]

New request: scope=photos.read photos.write
~~~

`photos.read` may have been approved previously, but `photos.write` is a new scope requiring a policy decision. Never assume a user agreed to all scopes of `photo-editor` merely because they clicked "Allow" once.

If user A has consented, that permission does not apply to user B. If client X was approved, that permission does not transfer to client Y.

## 5. What Interface Does OAuth2AuthorizationConsentService Expose?

Spring Authorization Server provides the `OAuth2AuthorizationConsentService` interface with three core operations:

~~~java
public interface OAuth2AuthorizationConsentService {
    void save(OAuth2AuthorizationConsent authorizationConsent);
    void remove(OAuth2AuthorizationConsent authorizationConsent);
    OAuth2AuthorizationConsent findById(
        String registeredClientId,
        String principalName
    );
}
~~~

This is a **simplified form to illustrate the contract**; actual library source code may include nullability annotations and Javadoc.

| Method | Role | Key Considerations |
|---|---|---|
| `findById` | Looks up consent by registered client ID and principal. | Returns `null` if absent; requires consistent principal identification. |
| `save` | Creates or updates consented permissions. | Only invoke in flows/handlers that have verified the user's choice. |
| `remove` | Deletes saved consent. | Does not automatically revoke previously issued tokens. |

The consent service is a **storage/retrieval layer for decisions**, and does not by itself guarantee that a consent request is valid. Request validation, requested permissions, client, and user checks must be enforced by the Authorization Server and surrounding logic.

### Do Not Confuse Services in Spring Authorization Server

| Component | Managed Data |
|---|---|
| `RegisteredClientRepository` | Registered clients: `client_id`, redirect URIs, grant types, scopes, and client policies. |
| `OAuth2AuthorizationConsentService` | Authorities/scopes a user has consented to for a client. |
| `OAuth2AuthorizationService` | Authorizations along with their states and tokens across the grant lifecycle. |
| `OAuth2TokenGenerator` and token customization | Generates token representations and select claims per policy. |
| Resource Server | Validates access tokens before allowing API calls. |

For example: deleting a consent record with `remove` does not mean records in `OAuth2AuthorizationService` or the client's refresh tokens automatically vanish.

## 6. Two Built-In Implementations: In-Memory and JDBC

### 6.1. InMemoryOAuth2AuthorizationConsentService

~~~java
@Bean
OAuth2AuthorizationConsentService authorizationConsentService() {
    return new InMemoryOAuth2AuthorizationConsentService();
}
~~~

This pattern is convenient for examples, local development, or testing. Data lives in process memory: restarts lose consent; multiple Authorization Server instances do not share state automatically.

For production systems requiring durable consent or multiple replicas, choose a shared datastore and appropriate operational mechanisms.

### 6.2. JdbcOAuth2AuthorizationConsentService

~~~java
@Bean
OAuth2AuthorizationConsentService authorizationConsentService(
        JdbcTemplate jdbcTemplate,
        RegisteredClientRepository registeredClientRepository) {
    return new JdbcOAuth2AuthorizationConsentService(
        jdbcTemplate, registeredClientRepository);
}
~~~

This stores consent in a database via JDBC. You must create a **schema compatible with the exact Spring Authorization Server version in use**; declaring the bean alone does not create tables or configure migrations.

A conceptual view of the data:

~~~text
oauth2_authorization_consent
---------------------------------------------
registered_client_id  (composite primary key)
principal_name        (composite primary key)
authorities           (serialized authorities)
---------------------------------------------
Unique(registered_client_id, principal_name)
~~~

In the default JDBC implementation, the table schema typically uses column names like those above; data types and authority formatting must follow the schema/mapper shipped with the library. If building a custom SQL/JPA implementation, do not assume you can store arbitrary JSON and still use the default JDBC mapper.

**Operational requirements:**

- Ensure database migrations run before the Authorization Server serves traffic.
- Define backups, retention, data deletion per privacy requirements, and least-privilege database account permissions.
- With multiple instances, use a shared database and handle concurrent updates; avoid losing newly granted permissions when two requests overwrite each other.
- Consider audit events for **who granted which client which scopes and when**, while bounding data and retention per policy.
- Never log tokens, passwords, or sensitive data into consent audits; use controlled IDs/correlation IDs.

## 7. Configuring a Client to Require Consent

In Spring Authorization Server, `ClientSettings.requireAuthorizationConsent` expresses whether the client policy requires user approval during the authorization flow.

Example creating a confidential client from trusted configuration:

~~~java
RegisteredClient photoClient = RegisteredClient
    .withId(UUID.randomUUID().toString())
    .clientId("photo-editor")
    .clientSecret(passwordEncoder.encode(secretFromSecretManager))
    .clientAuthenticationMethod(
        ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
    .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
    .redirectUri("https://photo.example.test/login/oauth2/code")
    .scope("photos.read")
    .scope("photos.write")
    .clientSettings(
        ClientSettings.builder()
            .requireAuthorizationConsent(true)
            .build())
    .build();
~~~

`passwordEncoder` and `secretFromSecretManager` are values supplied by the system's security configuration; the code above illustrates client configuration and does not include beans/services storing the client. Confidential clients must protect secrets on the backend and never embed secrets in JavaScript/browsers.

For a **public client** (SPA/native) unable to hold a secret, use the appropriate client authentication method (e.g., `ClientAuthenticationMethod.NONE`), configure **Authorization Code + PKCE** properly, and enforce a secure refresh token policy. Never assume consent or a client ID substitutes for PKCE.

**`requireAuthorizationConsent(true)` does not mean showing the consent screen on every request regardless of history**: actual display logic also considers previously consented scopes, new scopes, related OIDC parameters, and custom policies. First-party internal apps may have a policy skipping the consent screen; that is a trust/UX decision requiring explicit approval, not a privilege-escalation mechanism.

### Minimum Rules Before Recording Consent

The Authorization Server must verify:

1. The principal is logged in and eligible to grant the permissions under consideration.
2. The client actually exists, `client_id` is valid, and redirect URI/grant type/PKCE conditions are met.
3. Requested scopes lie within the client's **registered** scopes; filter out or reject unauthorized scopes per policy.
4. Every scope on the form belongs to the current authorization request, and the user's selected values are a subset of that request.
5. The confirmation request is bound to the current authorization interaction; CSRF and form tampering protections are active.
6. Saved consent reflects only the permissions the user **actually approved**.

Never decide to issue tokens solely because the browser submitted `approved=true` or an unvalidated scope list.

## 8. Designing an Understandable and Secure Consent Screen

A good consent screen must tell the user **which application is requesting what permissions**, under which account context, and the consequence of agreeing.

Example prompt:

~~~text
Application: Photo Editor
Is requesting access to your photo account:

[✓] Read photo list and contents            (photos.read)
[ ] Create, edit, and delete photos         (photos.write)

[Allow selected permissions]   [Deny]
~~~

In real UIs, use user-friendly scope descriptions, while actual permission enforcement must rely on standardized scope identifiers at the Authorization Server rather than UI translations.

### What Information Can Be Trusted?

- Application name/logo/client metadata should come from the controlled **registered client** and be escaped/sanitized when rendered; never trust an application name taken directly from an arbitrary query string.
- The displayed scope list comes from the authorization request already validated on the server against registered scopes.
- The logged-in identity comes from the server-side authenticated principal; never take it from a client-populated hidden field.
- Client-generated `state` helps the client correlate the authorization response; it **does not replace CSRF protection** for the consent form handled by the Authorization Server.
- The form must defend against clickjacking, XSS, CSRF, and bind decisions to an active authorization request.
- Clearly display dangerous permissions: `write`, `delete`, `offline_access`, or sensitive data access must be described transparently.

Never place access tokens, refresh tokens, client secrets, authorization codes, or signing keys in the consent page URL or hidden form inputs.

### Partial Consent and Denial

If the system supports **partial consent**, a user might approve only `photos.read` among the requested scopes. The Authorization Server must ensure the final consent and token reflect only the approved subset per policy, and communicate the actually granted scopes if needed. A client may be unable to perform certain features if it lacks required scopes.

When the user selects **Deny**, the Authorization Server typically returns an authorization error such as `access_denied` to the client via the validated redirect URI. Do not save new permissions after user denial, and do not issue codes/tokens for denied scopes.

Some scopes or protocols have additional requirements (especially OIDC); do not implement arbitrary scope deselection if policy or protocol specifications dictate otherwise.

## 9. Reading and Updating Consent via the Java API

The following example illustrates working with the consent service **after** the Authorization Server has authenticated the user, verified the client/request, and captured a valid approval decision:

~~~java
String registeredClientId = registeredClient.getId();
String principalName = authenticatedUser.getName();

// Read previous permissions, if any.
OAuth2AuthorizationConsent existing =
    consentService.findById(registeredClientId, principalName);

// Retain existing permissions when policy allows cumulative consent.
OAuth2AuthorizationConsent.Builder builder =
    existing != null
        ? OAuth2AuthorizationConsent.from(existing)
        : OAuth2AuthorizationConsent.withId(
            registeredClientId, principalName);

// This must be the validated result of the actual authorization request
// and user decision, not raw scopes from user input.
Set<String> approvedScopes = validatedUserApprovedScopes;

for (String scope : approvedScopes) {
    builder.authority(new SimpleGrantedAuthority("SCOPE_" + scope));
}

consentService.save(builder.build());
~~~

`registeredClient`, `authenticatedUser`, `consentService`, and `validatedUserApprovedScopes` represent objects obtained from a trusted pipeline. Never copy this snippet into a public endpoint allowing clients to write consent themselves; otherwise a client could grant itself permissions.

**Note on semantics:** the code above illustrates **accumulating approved scopes**. It is unsuitable if the user action is **removing** an existing permission, or if consent is single-use. When modifying or revoking permissions, construct the new set of authorities per policy, save the exact result, and coordinate handling of existing authorizations/tokens when needed.

### Example When Removing a Consent Record

~~~java
OAuth2AuthorizationConsent consent =
    consentService.findById(registeredClientId, principalName);

if (consent != null) {
    consentService.remove(consent);
}
~~~

This **deletes the saved consent record for the client/principal pair**. It does not automatically call the revoke endpoint, proactively cancel refresh tokens, or guarantee that already-issued access tokens become invalid.

### Concurrent Write Contention

Suppose two browser windows simultaneously request different additional scopes. If both read the same old record and each saves a new record, the later update can overwrite the scope approved earlier (**lost update**). With multiple instances or high traffic, use transactions, optimistic locking, or an appropriate merge/serializable mechanism matching the schema and policy. When removing permissions, uncontrolled merging can also accidentally restore a recently revoked permission.

This is why consent must be treated as security-relevant authorization data requiring consistency controls rather than a mere UI cache.

## 10. OIDC: Consent, Scopes, and `offline_access`

OpenID Connect adds an identity layer on top of OAuth 2.0. When a client requests `openid`, the authorization flow can issue an ID token so the client knows the user authentication outcome; access tokens continue to be used per resource/API policy.

Common scopes:

| Scope | Illustrative Meaning | Distinction to Keep in Mind |
|---|---|---|
| `openid` | Requests OIDC processing. | Does not mean granting all user attributes. |
| `profile` | Requests standard profile claims when supported and allowed by policy. | Does not authorize arbitrary API operations. |
| `email` | Requests email information per OP policy. | Does not mean the email is verified without the corresponding claim/policy. |
| `offline_access` | Requests access when the user is not present, typically associated with refresh tokens. | Has specific consent and conditions per OIDC/provider; does not automatically force refresh token issuance merely by being present. |
| `photos.read` | Application-defined API scope. | The Resource Server must still check audience and per-object permissions. |

OIDC includes parameters such as `prompt=consent` for clients to ask the OP to collect consent even if prior consent exists, subject to protocol and implementation conditions. Do not assume all versions/providers behave identically: inspect custom behavior and specific OP rules.

**Consent and refresh tokens:** a user consenting to long-term access does not mean refresh tokens are perpetual or irrevocable. The Authorization Server must maintain separate TTL, rotation, reuse detection, and revocation policies. When a client uses an access token at the Resource Server, the API validates the token and scope at request time rather than re-prompting the consent screen each time.

## 11. How Does Removing Consent Differ From Revoking Tokens?

This is the most critical distinction for understanding lifecycle and trust boundaries:

| Action | Direct Effect | What Is Not Automatically Guaranteed |
|---|---|---|
| `consentService.remove(consent)` | Deletes stored user approvals for the client/principal. | Does not automatically invalidate unexpired JWT access tokens; does not automatically delete refresh tokens. |
| Revoking authorization/refresh token | Blocks use of the corresponding credential per Authorization Server policy. | Previously issued JWT access tokens may still be accepted by a Resource Server checking only signatures/`exp` offline. |
| Revoking opaque token + introspection | Resource Server can observe `active=false` upon re-introspection. | Introspection caching can introduce a configured delay window. |
| Logging out of OP login session | Ends login session at the Authorization Server/IdP within the chosen scope. | Does not automatically cancel all tokens issued across all clients. |
| Access token expiration | Token becomes invalid after `exp`, subject to clock skew/policy. | A valid refresh token can still obtain new access tokens if not blocked. |

For example, a user visits **Connected Applications** and selects "Disconnect Photo Editor". If the product goal is to **stop the application from continuing to access data**, removing consent alone **is not enough**. A proper workflow requires:

1. Identifying the exact user, client, and scope to revoke; requiring re-authentication if the operation is sensitive.
2. Deleting or updating consent for the selected scope.
3. Invalidating the appropriate authorization/refresh tokens; applying token-family policy if rotation is used.
4. Deciding how to handle already-issued access tokens: immediate cutoff via status checks/introspection/denylist, or accepting a short remaining validity window with a defined TTL and communicating accurately.
5. Synchronizing instances, caches, audits, and re-authorization behavior; defining behavior when the client sends a new authorization request.

**There is no universal "delete consent" operation that guarantees in-flight JWTs immediately stop working** if Resource Servers only verify signatures and claims. Revocation requirements must be designed end-to-end across both Authorization Server and Resource Server.

### What Happens When the User Reconnects?

If consent was removed, a new authorization request may display consent per policy. However, if an old refresh token remains valid, the client can continue calling the token endpoint without sending the user through the consent page. That is why **disconnect** typically requires revoking tokens and authorizations as well, not merely calling `remove` on consent.

## 12. Risks and Protections for the Consent Service

### 12.1. Scope Escalation via Tampered Forms

An attacker modifies a hidden input from `photos.read` to `photos.write`. If the backend directly saves the scope string submitted by the form, the user may be assigned permissions they never saw or approved.

**Mitigation:** bind the form to the validated authorization request, accept only selections within requested scopes and registered scopes, and verify principal/client server-side; reject any out-of-bounds value.

### 12.2. Consent Applied to the Wrong Client or Wrong User

If code saves consent by display app name or an unstable email string, two clients/users can mix permissions. In multi-tenant systems, a `principalName` like `alice` may collide across tenants.

**Mitigation:** use the internal registered client ID and a stable principal identifier, namespaced by issuer/tenant when necessary. Structure keys, queries, and data deletion policies accordingly; test tenant isolation.

### 12.3. Consent Phishing and UI Impersonation

A consent page embedded in an iframe, a client label containing HTML/script, or an app displayed using unverified self-supplied metadata can trick users into approving overly broad scopes.

**Mitigation:** XSS protection, output encoding, CSP, `frame-ancestors`/`X-Frame-Options` per architecture, client metadata validation and review, clear scope descriptions, and displaying trusted domain/developer info when appropriate.

### 12.4. Ignoring Denial Decisions

A custom flow records `approved=false` yet still proceeds to issue a code/token, or retains the rejected scopes and grants them in a subsequent request.

**Mitigation:** denial is a distinct branch: do not save additional scopes, do not issue credentials for denied scopes, and check the permission set before token issuance. Ensure authorization error responses return to the registered redirect URI and the client validates `state`.

### 12.5. Mismatched Consent and Token Renewal

After a user withdraws consent, refresh tokens can still obtain new access tokens, or resource servers still accept old JWTs. The consent service cannot solve these controls alone.

**Mitigation:** define consistent token issuance, invalidation, refresh rotation, and introspection/denylist policies; treat `scope`, `audience`, and token lifetime as separate enforcement constraints.

### 12.6. Over-Logging and Excessive Data Retention

Storing full authorization requests, sensitive personal data, or tokens alongside consent records unnecessarily increases data exposure risk.

**Mitigation:** store minimally client/principal/approved authorities and necessary audit metadata; encrypt/restrict access where appropriate; enforce retention/deletion policies and log redaction. Consent records may contain personal-related data and require strict access control and retention management.

## 13. Practical Operational Model: Consent, Authorization, and Audit

A design may divide responsibilities as follows:

~~~mermaid
flowchart TD
    Browser[Browser / consent UI] --> Endpoint[Authorization endpoint]
    Endpoint --> Login[Authenticated principal]
    Endpoint --> ClientRepo[RegisteredClientRepository]
    Endpoint --> Consent[OAuth2AuthorizationConsentService]
    Consent --> DB[(Consent store)]
    Endpoint --> Authorization[OAuth2AuthorizationService]
    Authorization --> AuthDB[(Authorization + token store)]
    Endpoint --> TokenGen[Token generator]
    TokenGen --> Client[OAuth client]
    Client --> Resource[Resource Server]
    Resource --> Policy[Signature / Introspection / Audience / Scope / Ownership]
    Consent -.-> Audit[(Audit trail)]
    Authorization -.-> Audit
~~~

For production data, include:

- **Durability and consistency:** shared storage, transactional updates, and overwrite-prevention strategies under concurrent requests.
- **Observability:** counts of consent prompts, approvals/denials, new scopes, save/read errors, and response latency; avoid putting tokens or private data into metrics labels.
- **Policy changes:** when a scope is removed from a client registration or changes meaning, provide a mechanism to re-evaluate old consents rather than continuing to trust an authority with altered semantics.
- **Connected applications management:** allow users to view clients, scopes, and disconnect with real effect.
- **Backup/restore:** understand the impact if the consent store is restored from a different point in time than the authorization/token store; coordinate revocation and audits to avoid resurrecting withdrawn permissions.

Never have the Consent service call Resource Server APIs to "check permissions" when issuing access tokens. The Authorization Server decides grants and tokens from its own data/rules; the Resource Server enforces specific resource-protection policies at request time.

## 14. Testing the Consent Service and Authorization Flow

Each layer can be tested, but good tests must clarify whether they test **persistence** or **end-to-end authorization**.

### 14.1. Storage Contract Unit Test

Simple illustrative example:

~~~java
OAuth2AuthorizationConsentService service =
    new InMemoryOAuth2AuthorizationConsentService();

OAuth2AuthorizationConsent consent =
    OAuth2AuthorizationConsent.withId("registered-client-42", "user-123")
        .authority(new SimpleGrantedAuthority("SCOPE_photos.read"))
        .build();

service.save(consent);

OAuth2AuthorizationConsent saved =
    service.findById("registered-client-42", "user-123");

assertNotNull(saved);
assertTrue(saved.getAuthorities().contains(
    new SimpleGrantedAuthority("SCOPE_photos.read")));

service.remove(consent);

assertNull(service.findById("registered-client-42", "user-123"));
~~~

This illustrative logic can be placed in a JUnit test with appropriate imports and test fixtures. It proves the store works, **not** that the consent form is CSRF-protected or that the authorization endpoint blocked forged scopes.

### 14.2. Essential Integration Test Matrix

| Case | Expectation |
|---|---|
| First time user U connects client C requesting `photos.read` | When policy requires, show consent; on approval, save exact authority. |
| Same U/C re-requests already consented scopes | Policy may allow skipping consent screen; token grants only valid scopes. |
| U/C additionally requests `photos.write` | Decision collected for new scope; not granted by default without consent. |
| User selects only `photos.read` | `photos.write` is not granted if partial consent is supported. |
| User denies | No authorization code/token issued for denied scope; error handled properly. |
| Client sends scope outside registration | Authorization Server rejects or limits per policy; never adds scope from form alone. |
| Attack modifying `client_id`, `state`, or scopes in form | User decision not applied to another request/client; invalid request blocked. |
| User U consented, user V on same client has not | V does not inherit U's permissions. |
| Two clients share similar display names | Consent is not shared across different registered client IDs. |
| Two concurrent requests add or remove permissions | No lost updates, no unintended restoration of withdrawn permissions. |
| Restart Authorization Server using JDBC | Consent is accurately retrieved from the shared DB. |
| Delete consent while keeping old tokens | Test demonstrates tokens may remain valid; verify additional revocation workflow if disconnect requires it. |
| OIDC `prompt=consent` or `offline_access` | Flow follows deployed OP/version policy. |
| Multi-tenant or multi-issuer | Principals and clients partitioned; no cross-tenant/issuer consent leakage. |

### 14.3. End-to-End Security Effectiveness Test

Concrete scenario:

1. Register a client allowed only `photos.read` and `photos.write`, requiring consent.
2. Log in `user-123`, run Authorization Code + PKCE, approve only `photos.read`.
3. Inspect consent record via `findById` and verify the received token lacks `photos.write`.
4. Call `photos-api` to read an authorized photo; confirm the Resource Server still checks `audience`, `exp`, and ownership.
5. Send an unauthorized request requiring `photos.write`; Resource Server must deny.
6. Disconnect the client: remove consent and execute revocation per system requirements.
7. Try the old refresh token and old access token; outcomes must match the published **revocation assurance level**.

Tests clearly separate that **consent governs user-authorized permissions**, while **token validation, token revocation, and resource authorization** determine whether credentials remain usable when calling APIs.

## 15. Self-Check Questions

1. A user has logged into the Authorization Server. What conditions must be met before a client can be granted `photos.write`?
2. What two parameters does `OAuth2AuthorizationConsentService.findById` accept? Why not store consent by `client_id` alone?
3. Why is `OAuth2AuthorizationConsentService.remove` not equivalent to revoking an unexpired JWT access token?
4. The consent record stores `SCOPE_photos.read`, but the client requests `photos.read photos.write`. How is the grantable permission set determined?
5. What vulnerability arises if the backend saves scopes submitted from a hidden form without comparing against the validated authorization request?
6. How does the consent service differ from `OAuth2AuthorizationService` and `RegisteredClientRepository`?
7. Why must `scope=offline_access` be evaluated alongside refresh-token/rotation policy?
8. If two tabs simultaneously modify consent and one tab is revoking a permission, how must write contention be controlled?

**Remember:** The consent service stores **a user's approved choices for a specific client and set of permissions**. The Authorization Server must still verify the client, authorization request, allowed scopes, and token issuance policy. The Resource Server must still validate access tokens and resource access permissions; when a user disconnects or withdraws permission, the system must handle **revocation of existing tokens** under a dedicated policy in addition to updating consent.
