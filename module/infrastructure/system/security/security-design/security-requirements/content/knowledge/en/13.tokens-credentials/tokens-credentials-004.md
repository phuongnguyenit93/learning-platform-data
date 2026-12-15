# Token issuer

## 1. Who is the token issuer and why must it be specified?

A **token issuer** is the entity that issues tokens and is responsible for the assertions included in those tokens under a defined policy. In an API access system, the issuer is typically an authorization server or a component designated to issue credentials.

For example, a learning platform has an identity service that issues access tokens so learners can call the courses API. The API needs to know not only whether the token has a valid signature, but also which issuer owns that signature and whether that issuer is trusted to issue this token type for the API.

If any service that self-signs a token is accepted, an attacker could stand up a private issuer, assert administrative privileges, and send tokens to the system. Having a valid structure or a signature verifiable with an arbitrary public key does not establish access rights.

The objective of the security requirement is to define **who may issue which tokens, on what basis, for which subjects and resources, and what recipients must verify before trusting a token**.

## 2. Issuer, subject, audience, and client are distinct roles

In JWTs, the `iss` claim identifies the issuer; `sub` identifies the subject; `aud` identifies the intended recipient. Base JWT does not require every application to use all registered claims, so the system's profile must explicitly specify which claims are mandatory. [RFC 7519, Section 4.1](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1).

Roles in the hypothetical platform can be represented as follows:

| Role | Example | Question to answer |
|---|---|---|
| Issuer | Production identity service | Who is responsible for issuing the token and its contents? |
| Subject | Learner or workload | Which principal is the token about? |
| Audience | Courses API | Which resource is permitted to accept this token? |
| Client | Learning web app | Which application participated in requesting the token? |
| Resource server | API runtime service | Which component validates the token and decides access? |

Do not use client name as a substitute for audience unless the profile defines it that way. Do not equate subject with a human in all flows: a workload token may describe the application itself or a machine principal.

In multi-issuer designs, user records should retain identity provenance. Two tokens carrying the same `sub` from two different issuers do not automatically describe the same person. Linking accounts across sources is a controlled business process, not a comparison of a single identifier string.

## 3. Defining trust relationships before accepting tokens

### 3.1. Trusting an issuer is a configuration decision

An API needs a policy specifying accepted issuers for each type of access. Never establish trust merely because a token claims an internal-looking URL or because a server at that URL returns a key set.

Conceptual policy example:

```yaml
tokenTrustPolicy:
  policyId: courses-api-production-v3
  expectedIssuer: https://identity.learning.example
  expectedAudience: https://api.learning.example/courses
  tokenProfile: oauth-access-token-jwt
  trustedKeySetUri: https://identity.learning.example/keys
  maximumTokenLifetimeSeconds: 600
  allowedClockSkewSeconds: 30
  acceptedSubjects: enrolled-users-and-approved-workloads
```

This is a requirement description for a hypothetical system, not a library configuration schema. Allowed algorithms, claim rules, and revocation behavior must also be added per the chosen profile. Values of 600 and 30 seconds are illustrative risk decisions, not defaults for every system.

### 3.2. Separating environments and scopes of authority

An issuer used for testing environments must not implicitly have authority to issue production tokens. Likewise, an issuer trusted for learning features is not necessarily trusted for administrative portals or data-operations tools.

A requirement might state:

> **TI-TRUST-01:** The production courses API accepts only tokens matching the finalized profile from the production issuer configured for that API. Tokens with the same subject name or permissions issued by a test issuer, an unscoped partner issuer, or a client-supplied issuer must be rejected.

Allowlists must be sufficiently specific. Matching by substrings containing an organization name, broad suffixes, or unbounded wildcards can let out-of-scope issuers be accepted.

## 4. Issuer identifiers and metadata

In OAuth authorization server metadata, `issuer` is an identifier that must match the issuer used to fetch the metadata. Mismatched metadata must not be used. String comparison rules are explicitly defined, not arbitrarily normalized for integration convenience. [RFC 8414, Sections 3.3 and 4](https://www.rfc-editor.org/rfc/rfc8414.html#section-3.3).

OpenID Connect Discovery also binds the `issuer` in metadata to the issuer used to retrieve configuration and the `iss` claim in ID tokens. Hosting multiple issuers on a single host is supported; therefore, checking only the hostname and ignoring the path is invalid. [OpenID Connect Discovery, Sections 3 and 4.3](https://openid.net/specs/openid-connect-discovery-1_0.html#ProviderConfig).

For the example policy, the design team must clearly distinguish:

```text
https://identity.learning.example
https://identity.learning.example/
https://identity.learning.example/tenant-a
https://identity.learning.example/tenant-b
https://identity-staging.learning.example
```

Do not treat these values as equivalent in the token validator. Issuer representation must be agreed upon during integration setup and adhere to the protocol or profile in use.

An issuer URL also does not mean the API automatically fetches any URL appearing in a token. Trust configuration must specify how metadata is retrieved, key sources, TLS rules, network access limits, and behavior on malformed responses.

## 5. Signatures must bind to the exact issuer

JWT Best Current Practices require verifying that the key used for verification belongs to the corresponding issuer, constraining accepted algorithms, and never directly trusting token input to perform dangerous lookups. Fields such as `kid`, `jku`, or `x5u` can become attack vectors if handled without restriction. [RFC 8725, Sections 3.1, 3.8, and 3.10](https://www.rfc-editor.org/rfc/rfc8725.html#section-3).

In the hypothetical system, this can translate into requirements:

- Verification keys are stored or retrieved scoped to the configured issuer, not in a global key store indexed solely by `kid`.
- `kid` only selects a key within the trusted set; it does not grant permission to fetch arbitrary keys or access arbitrary file paths.
- The list of allowed algorithms is managed by system policy, not expanded by the token.
- Verification failures must never be handled by skipping signature checks or retrying a weaker mode.

For instance, two issuers might both use key label `key-2026-01`. The system must maintain the binding between issuer, key identifier, and corresponding key material. Matching labels alone do not prove two keys or two issuers share a trust relationship.

In asymmetric-signature designs, verifiers can be given public keys without being able to sign new tokens. Services holding private keys or authorized to invoke signing operations still require strict controls. Moving a private key into a key management service does not solve overly broad signing permissions held by a workload.

## 6. Token profile dictates validation rules

### 6.1. Do not accept all JWTs as the same token type

An issuer may issue access tokens, ID tokens, or tokens for specialized functions. Sharing the same issuer and JWT format does not make those tokens interchangeable.

For JWT access tokens per RFC 9068, the resource server must check token type, issuer, audience, signature, and lifetime according to the profile. This profile uses `typ` values `at+jwt` or `application/at+jwt` and rejects the `none` algorithm. [RFC 9068, Section 4](https://www.rfc-editor.org/rfc/rfc9068.html#section-4).

Illustrative parts of an access token:

```json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "production-key-v3"
}
```

```json
{
  "iss": "https://identity.learning.example",
  "sub": "learner-704",
  "aud": "https://api.learning.example/courses",
  "client_id": "learning-web",
  "scope": "courses:read",
  "iat": 1800000000,
  "exp": 1800000600,
  "jti": "token-example-8e21"
}
```

These two JSON blocks are not a signed token and must not be used as real credentials. The algorithm in the example illustrates a header; implementation choices must follow approved cryptographic policies and profile requirements.

### 6.2. A valid signature does not end authorization

In the example, `courses:read` does not grant permission to edit courses or read every organization's data. The resource server must still check actions, resources, subjects, and business conditions.

Claims reflect a snapshot at issuance time. If administrative privileges are revoked afterward, an existing token does not rewrite itself. Requirements on permission freshness or revocation timelines must be designed separately, not inferred from continued signature validity.

Signed JWTs also do not inherently keep contents confidential. Sensitive data should not appear in tokens merely because the token is signed. The design team should identify the minimal claims the resource server actually needs.

## 7. Issuers producing opaque tokens

Issuers do not exist only in JWT architectures. With opaque tokens, a resource server may need to call a trusted endpoint to check status and fetch related metadata. OAuth Token Introspection describes returning `active` alongside token metadata, securing the endpoint, and trade-offs when caching responses. [RFC 7662, Sections 2 and 4](https://www.rfc-editor.org/rfc/rfc7662.html#section-2).

In an opaque token design, the trusted source cannot be chosen from an unauthenticated URL supplied by the sender. The system needs to know which introspection endpoint is authorized to receive the token, how the resource server authenticates, and which response fields are trusted.

Specific requirement example:

> **TI-INT-01:** The API sends tokens for introspection only to the endpoint configured for the access context. Results may only be used when communication is protected, the response is valid, and subject, resource, permission, and validity conditions are met. If verification fails, the protected operation must not proceed.

Caching results can delay recognition of revoked tokens. Policy must lock down cache duration, cache key scope, and effective validity limits. Never let a stale result continue authorizing access past the acceptable limit merely because the endpoint is failing.

If an endpoint supports multiple token types, explicit distinction rules are required. A JWT that fails verification must not automatically fall through to a looser validation path trying to find an allow decision.

## 8. Requirements on the issuance process

### 8.1. Basis for issuance

The issuer must evaluate token requests based on a valid basis: authentication results, a grant, workload identity, or a mechanism permitted by the profile. Never accept JSON containing `sub` and `role` fields and sign it verbatim.

Clients may propose scopes or resources, but the issuer must compute actual permissions from policy and trusted data sources. A client requesting `admin:write` does not prove the client or user is permitted to receive that permission.

> **TI-MINT-01:** The issuer must derive subject, audience, permissions, and lifetime from verified issuance grounds and active policy. Client-supplied attributes may only be used within protocol-permitted bounds and must never expand privileges beyond the authorized grant.

### 8.2. Separation of duties

A system needs to define who manages clients, who alters authorization policies, who manages signing keys, and which workloads may invoke issuance operations. Someone authorized to read public metadata does not thereby gain authority to mint tokens.

For high-impact issuer administrative operations, requirements may mandate strong authentication, independent approval, or change controls. The goal is to prevent an ordinary administrative account from modifying policy and issuing privileged tokens without an audit trail.

### 8.3. Lifetime and output handling

The issuer must enforce lifetime limits for each token type. Clocks on the issuer and resource servers must be managed; allowed skew must be declared rather than widened whenever integration issues arise.

Tokens and related credentials must be returned over protected transport, minimizing leakage via URLs, logs, or monitoring systems. Error messages must never embed full tokens to make operator searches easier.

## 9. Key rotation and handling compromised keys

### 9.1. Planned rotation

In a design where multiple resource servers cache public keys, rotating a key is more than swapping a file on the issuer. You must account for in-flight tokens and when verifiers can obtain the new key.

A plan for the hypothetical system might include:

1. Prepare the new key and assign an identifier that cannot collide with existing keys.
2. Publish the new public key via the configured trusted source.
3. Confirm required verification paths can fetch the new key per the chosen mechanism.
4. Switch the issuer to sign new tokens with the new key.
5. Retain ability to verify old tokens until they expire per policy, including accepted clock skew.
6. Retire the old key from the active set on schedule, record the result, and handle the corresponding key material.

This is an illustrative operational sequence, not a fixed overlap duration for every system. Old-key retention time must depend on tokens that could still legitimately be valid, cache mechanisms, and recipient policies.

### 9.2. Compromised keys require a different path

When a private key is compromised, continuing to trust any token signed with that key can allow forged tokens to be used. This cannot be treated as an ordinary rotation that simply waits for old tokens to expire.

Removing the public key from the publishing source does not prove all caches have evicted the key. The system needs an appropriate emergency mechanism so enforcement points stop trusting the affected key or issuer within a committed deadline.

> **TI-KEY-INC-01:** From the moment an emergency signing-key revocation decision is issued by the trusted management system, all in-scope enforcement points must stop accepting tokens based on that key within at most 60 seconds in this example, even if the public key remains in cache. Key identification must bind to the issuer and the corresponding key version or material.

The 60-second threshold is an illustrative parameter to finalize based on risk. If the architecture cannot meet it, do not write this requirement anyway and only measure when the key is deleted at the issuer.

## 10. Availability and failure behavior

Issuer unavailability can impact new token issuance differently from validating already issued tokens. In local signature verification architectures, unexpired tokens may continue to be evaluated using trusted keys still within cache policy. In architectures requiring live introspection, the impact differs.

Requirements should distinguish these scenarios:

| Scenario | Policy question to settle |
|---|---|
| Token endpoint failure | Does it return a clear error and avoid issuing tokens via an out-of-policy fallback path? |
| Metadata temporarily unreachable | How long and under what conditions may verified configuration still be used? |
| Unknown key ID encountered | Can the key set be refreshed from the trusted source under bounded limits? |
| No matching key found | How does the system reject without bypassing verification? |
| Introspection unresponsive | Is an unexpired cache decision permitted or must it deny? |
| Compromised-key alert received | Does the emergency notice override normal cache usage? |

Never fail over to a different issuer merely because the primary issuer is experiencing an outage. Any backup issuer must belong to an approved trust design with all required constraints, not an emergency server added during incident response.

Metadata or key refreshes must enforce timeouts, size limits, rate limits, and coordination across concurrent requests. If every unknown token triggers unbounded network fetches, the token-validation path can be exploited for overload.

## 11. Multi-tenancy and issuer migration

### 11.1. Same issuer does not imply same data scope

One issuer can serve multiple tenants. In that case, a valid token from the issuer is insufficient to prove a user may access a tenant specified in a request URL or header.

Requirements must specify the source of tenant information, how subjects bind to tenants, and resource checks. Never take an arbitrary client-sent `tenantId` as the sole basis for selecting permissions or opening another tenant's data.

If each tenant has its own issuer, policy selection must follow a managed registry. Never auto-discover and trust any issuer whose path looks like `/tenant/...`.

### 11.2. Changing issuers is a trust-relationship change

When migrating to a new provider, you must specify account mapping, token types, audiences, permissions, and credential lifecycles. There may be a transition window where both issuers are accepted, but that window must have an explicit scope, start time, end time, and criteria for retiring the old issuer.

Never link accounts merely because an email or `sub` appears identical. Account-linking requirements must preserve provenance evidence and prevent mapping an identity from a less-trusted issuer onto an existing privileged account.

## 12. Example requirement specification for the courses API

Suppose the production courses API uses JWT access tokens with a maximum 10-minute lifetime and accepts only its configured issuer. The parameters below are examples, not protocol defaults.

| ID | Requirement | Expected verification evidence |
|---|---|---|
| TI-ISS-01 | The API requires the exact production-policy issuer matched per profile; unlisted issuers are rejected | Tokens from unknown, staging, or differently formatted issuers are rejected |
| TI-BIND-01 | Verification keys must belong to the issuer and profile's allowed algorithms | Tokens signed with out-of-scope keys fail validation |
| TI-AUD-01 | Audience must include the configured courses API identifier | Tokens for other APIs cannot access the courses API |
| TI-TYPE-01 | Endpoints accept only access tokens of the chosen profile, rejecting ID tokens or other functional tokens | Substitute token types are rejected even with valid signatures |
| TI-CLAIM-01 | The issuer grants permissions strictly from verified grounds; client data cannot self-assert roles or expand audience | Requests self-declaring admin roles receive no such privileges |
| TI-LIFE-01 | Example profile tokens have at most a 600-second lifetime; maximum 30-second clock tolerance is applied consistently | Test over-long lifetimes, expired tokens, and boundary points |
| TI-KEYSRC-01 | Metadata addresses and key sources are restricted to trusted configuration; tokens cannot trigger arbitrary network access | Tokens containing alternative URLs do not cause the server to connect to them |
| TI-ROT-01 | Planned key rotation does not unexpectedly disrupt valid tokens and does not extend old token lifetimes | Observe old tokens, new tokens, and nodes across key transition |
| TI-REVOKE-01 | Emergency key revocation takes effect at all enforcement points within at most 60 seconds per the example scope | Present affected tokens across nodes and caches after the revocation point |
| TI-FAIL-01 | If source, key, or mandatory conditions cannot be verified, protected operations must not execute | Simulate dependency failures and check business state impact |
| TI-TENANT-01 | Valid tokens must still satisfy subject-to-tenant binding and requested resource access | Token for tenant A cannot read tenant B's resources |
| TI-AUDIT-01 | Token issuance, trust-policy changes, and key changes emit audit events without logging raw credentials | Logs correlate decisions without containing tokens or private keys |

Requirements for revoking a single user's or workload's permissions must be written separately if the system needs to react prior to token expiration. A 10-minute lifetime does not automatically satisfy a 60-second revocation commitment; the two requirements need corresponding enforcement mechanisms.

## 13. Acceptance criteria by trust boundary

The scenarios below describe how to verify requirements, not test reports from a live system.

| Scenario | Verification action | Expected result |
|---|---|---|
| Valid token | Use matching issuer, key, audience, type, and permissions | Only actions within policy succeed |
| Self-constructed issuer | Mint a token with an untrusted issuer and key | Rejected; issuer is not auto-added to registry |
| Test issuer | Send a staging token to the production API | Rejected even when subject and permission names match production |
| Key not owned by issuer | Keep valid issuer but sign with a different key | Reject invalid issuer-key binding |
| Colliding key ID | Reuse the same `kid` label from another issuer | Does not pick the wrong key from another scope |
| Wrong audience | Use a token intended for another API | Rejected prior to business side effects |
| Wrong token type | Use an ID token or special-purpose token as an access token | Not accepted at inappropriate endpoints |
| Mismatched metadata | Return metadata containing an issuer different from trusted config | Metadata is not used to establish trust |
| Token-specified key source | Embed a disallowed address in the token | Does not trigger arbitrary network access or send credentials there |
| Exceeded lifetime | Use an expired token or one exceeding allowed lifetime | Rejected per declared tolerance |
| Key revocation across cache | Keep old public key at one node, then issue revocation command | Node still stops accepting within committed deadline |
| Client privilege escalation | Request scopes or claims beyond granted basis | Issuer rejects or constrains per policy without over-issuing |
| Tenant switching | Change tenant in request while keeping old token | Cannot access out-of-scope resources |
| Same subject across issuers | Use identical subject string from two issuers | Identities or permissions are not automatically merged |
| Issuer unavailable | Simulate token issuance, key fetch, or introspection failure | Behavior obeys each error policy without skipping verification |

Every verification check must observe both the response and business state. A request returning an error after already modifying data still fails the requirement to deny prior to side effects.

## 14. Monitoring, incident response, and common specification flaws

Logs should distinguish untrusted tokens, wrong audience, wrong type, expired, key not found, and unavailable dependencies using appropriate reason codes. Never put full tokens, client secrets, private keys, or unnecessary personal data into logs for diagnostic convenience.

Administrative logs must capture who changed the issuer registry, who altered key sources, which policy applied, and where changes took effect. During an incident, operations must be able to identify which resources trust the affected issuer or key; having only a list of issuer servers is insufficient.

| Insufficient phrasing | Problem | How to clarify |
|---|---|---|
| "A signed token is good enough" | Fails to specify key origin and authority | Bind issuer, key, algorithm, and profile |
| "Trust all internal issuers" | Internal scope does not imply identical authority | List accepted issuers per API and purpose |
| "Read issuer then fetch keys by URL" | Unverified input can expand trust or trigger SSRF | Select only from controlled registries and key sources |
| "ID token is also a JWT so use it for APIs" | Confuses token purposes | Finalize separate profiles and acceptance rules |
| "Changing keys revokes immediately" | Ignores caches and independent verifiers | State propagation deadlines and actual invalidation proof |
| "If issuer fails, fail over temporarily to another" | Alters trust boundaries during incidents | Design backup paths and approval conditions upfront |
| "Same subject means same person" | Ignores identity provenance | Maintain issuer-subject bindings and account-linking workflows |

A complete token issuer specification connects issuance decisions with authorization grounds and acceptance decisions at the target resource. Issuers must have clear boundaries of authority; recipients must enforce configured trust relationships; and changes to keys, permissions, and availability must exhibit observable behavior with verifiable time bounds.
