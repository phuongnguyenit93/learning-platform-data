# Privileged Client Compromise and Escalation via Token Exchange

OAuth 2.0 Token Exchange allows a client to exchange an input token for a new token suited to a different access context—such as a token with an audience targeting a downstream service or a token representing a subject on whose behalf a workload acts. This mechanism is useful in multi-service architectures, yet it introduces a new privilege boundary: a client authorized to perform token exchange can ask the authorization server (AS) to mint credentials for other resources.

If a privileged client is compromised, an attacker can abuse the client's exchange privileges to expand access scope. Risk spikes sharply when the AS lets clients pick overly broad audiences and scopes, accepts subject tokens from wrong issuers or contexts, or fails to bind subject to actor. Token exchange can then become an avenue for privilege escalation, lateral movement across services, or cross-tenant data access.

Within the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, token exchange must be treated as an authorization decision governed by its own policy. Client authentication only proves which client is calling the AS; it does not prove that client may act on behalf of every subject or reach every resource. This lesson applies to web, mobile, and service applications, independent of Java, Spring, or Spring Security.

## 1. Token Exchange Creates a New Trust Boundary

RFC 8693 defines OAuth 2.0 Token Exchange. A client sends an input token—typically `subject_token`, optionally accompanied by `actor_token`—to the AS token endpoint. The client requests an output token type, resource/audience, or scope suited to a downstream call. The AS verifies the tokens and client identity, evaluates policy, and decides whether to issue a new token.

Architectural example:

```text
User -> Orders API -> Inventory API
                  |
                  +---- Token Exchange ----> Authorization Server
```

The initial client holds a token intended for the Orders API. The Orders API needs to call the Inventory API on the user's behalf. It can ask the AS to exchange the incoming token for a new token carrying the Inventory API's audience and `inventory.read` scope. The Inventory API then verifies a token minted specifically for itself.

Token exchange is not mere "token string swapping." The AS is deciding that a specific actor is permitted to act on behalf of a specific subject, within the requested resource and permission bounds. If AS policy is overly permissive, a client can trade a narrow-privilege token for one holding broader rights.

## 2. Components and Assets Requiring Protection

A threat model should identify components holding sensitive permissions or data:

| Component / Asset | Value Requiring Protection | Consequence if Compromised |
| --- | --- | --- |
| Privileged client / workload identity | Client ID, private key, client secret, certificate, or workload credential. | Attacker impersonates the legitimate client at the token endpoint. |
| Subject token | Identity of the represented user or workload, existing audience, and scopes. | Attacker requests exchange using a stolen subject context. |
| Actor token / actor identity | Identity of the service acting on the subject's behalf. | Attacker spoofs the actor or falsifies the delegation chain. |
| Token endpoint and exchange policy | Verification rules, audience/scope caps, tenant rules, and delegation relationships. | Overly permissive policies issue over-privileged tokens. |
| Signing keys and JWKS | Ability to issue and verify tokens. | Leaked signing keys allow widespread token forgery. |
| Downstream resource server | Protected APIs, data, and operations. | Wrong-audience or overly broad tokens may be accepted. |
| Tenant and object data | Organization, user, or customer data. | Cross-tenant data leaks, unauthorized edits/deletions. |
| Audits, logs, and traces | Evidence of who requested which tokens and why. | Token exposure or inability to trace delegation chains. |

Participants include users/subjects, privileged clients/actors, the AS or Security Token Service (STS), downstream resource servers, and operational platforms such as KMS, secret managers, CI/CD, container platforms, and observability systems.

## 3. Token Exchange Flow and Decision Points

Generalized flow per RFC 8693:

```mermaid
sequenceDiagram
    actor U as User
    participant A as Orders API / privileged client
    participant AS as Authorization Server
    participant B as Inventory API
    U->>A: Order request + token intended for A
    A->>A: Verify subject token and permissions at A
    A->>AS: Token Exchange + client authentication
    Note over A,AS: subject_token, actor context, audience=B, narrow scope
    AS->>AS: Verify client, subject, actor, and delegation policy
    AS-->>A: New token intended for B or reject
    A->>B: API request + new token
    B->>B: Verify issuer, audience, scope, and object policy
    B-->>A: Result
    A-->>U: Business outcome
```

Security decision points:

1. Is A permitted to call the token endpoint and use the Token Exchange grant?
2. Is the subject token valid, from the right issuer, unexpired, and in an appropriate context?
3. Who is the actor? Does client authentication accurately represent that workload?
4. Is the actor permitted to act on behalf of this subject?
5. Is the requested resource/audience within the set of resources the actor may access?
6. Is the requested scope within the maximum privileges permitted by subject, actor, and policy?
7. Is the issued token constrained in lifetime, token type, and sender constraint?
8. Does the downstream API validate the issued token and enforce its own business permissions?

Every question requires an explicit policy. Never configure the AS to blindly accept any audience or scope sent by a client.

## 4. Token Exchange Parameters and Safe Interpretation

Token Exchange requests commonly use parameters defined in RFC 8693:

| Parameter | Meaning | Risks Requiring Control |
| --- | --- | --- |
| `grant_type` | Value `urn:ietf:params:oauth:grant-type:token-exchange`. | Only registered and policy-approved clients may use this grant. |
| `subject_token` | Token representing the subject. | Must verify issuer, signature/introspection, audience, expiration, token type, and intended use. |
| `subject_token_type` | URI identifying the subject token type. | Never trust client-declared type if contents and profile mismatch. |
| `actor_token` | Token representing the delegating actor, if used by the flow. | Must verify actor identity and its relationship to the authenticating client. |
| `actor_token_type` | URI identifying the actor token type. | Enforce an allowlist of supported token types. |
| `requested_token_type` | Requested output token type. | Issue only types supported by the AS and suitable for the target resource server. |
| `audience` | Identifier of the intended recipient of the issued token. | Never let clients pick arbitrary resources simply because they exist. |
| `resource` | Resource identifier via resource indicator mechanism. | Validate resource against policy and permitted client registration. |
| `scope` | Permissions requested for the issued token. | Intersect with subject, actor, client, and resource rights; prevent arbitrary privilege elevation. |

Illustrative request example:

```http
POST /token HTTP/1.1
Host: identity.example.com
Authorization: <client-authentication>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<subject-token>&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
audience=https%3A%2F%2Finventory.api.example&
scope=inventory.read
```

This is a condensed example. Client authentication, audience/resource handling, actor tokens, and token types depend on your AS profile and policy. Some platforms label proprietary mechanisms "on-behalf-of"; verify exact semantics rather than assuming identical behavior across implementations.

## 5. Subject, Actor, and Client Model

These three identities can be distinct:

- **Subject:** the principal whose access rights are represented—typically the end user.
- **Actor:** the service or workload performing the action on behalf of the subject.
- **OAuth client:** the client authenticating to the AS to submit the token exchange request.

In some architectures, the client and actor are the same workload. In others, a gateway or token broker authenticates on behalf of the workload performing the call. The AS must understand this relationship precisely and never merge the three concepts into an ambiguous identifier.

The issued token can express the subject in `sub` and the actor in the `act` claim per RFC 8693/applicable profile. Nested actor claims can represent chains when multiple services delegate sequentially. Never fabricate or trust arbitrary actor claims unless defined by the issuer/profile; resource servers must validate the token and trust claims solely from configured issuers.

Context example:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-184",
  "aud": "https://inventory.api.example",
  "scope": "inventory.read",
  "act": {
    "sub": "orders-service"
  }
}
```

This payload illustrates subject and actor only. Never treat `act.sub` as self-authenticating; the entire token must pass signature, issuer, audience, and profile checks.

## 6. Threat Scenario: Privileged Client Credentials Stolen

Suppose `orders-service` holds a private key to authenticate to the AS and is permitted to exchange tokens for several APIs. The private key leaks via a container image build, misconfigured secret store, CI logs, or a compromised workload host.

An attacker can:

1. Impersonate `orders-service` to authenticate at the token endpoint.
2. Submit a captured subject token or a compromised user's token.
3. Request an audience targeting the Payment API, Admin API, or other unintended resources.
4. Request broader scopes such as `payments.refund` or `tenant.admin`.
5. Repeat exchanges to mint multiple access tokens before the credential is revoked.
6. Use the issued tokens to access downstream APIs or move laterally into other services.

Risk does not depend solely on whether the private key leaked. If the AS configured `orders-service` to exchange into many resources with broad scopes, a single credential leak can escalate into a system-wide breach.

```mermaid
flowchart TD
    A[Privileged client credential exposed] --> B[Attacker impersonates client to AS]
    B --> C[Submits subject token and exchange request]
    C --> D{Does AS policy constrain actor, audience, scope?}
    D -->|No| E[AS issues over-privileged token]
    E --> F[Accesses downstream APIs / other tenants]
    D -->|Yes| G[Rejects or issues strictly scoped token]
```

## 7. Threat Scenario: Confused Deputy and Forged Delegation

A client may be authorized to call the AS and hold access to resource B for certain tasks. An attacker feeds the client a subject token or attacker-controlled request, tricking the client into using its own authority to exchange a token for an action the user is not authorized to perform.

This is a confused deputy attack: a legitimate service is tricked into exercising its own authority in a context not authorized by the principal. Warning signs:

- The client fails to check whether the subject token relates to the incoming business request.
- The AS validates client authentication without evaluating the subject/actor relationship.
- The client lets users supply arbitrary audiences or scopes.
- Token exchange runs before checking subject authorization at the source API.
- The issued token fails to record or constrain the actor.

The mitigation is enforcing authorization at the source API prior to exchange, binding subject to actor and transaction, capping resources/scopes via server-side policy, and requiring downstream APIs to re-verify object/tenant rights.

## 8. Threat Scenario: Audience and Scope Escalation

If the AS grants whatever `audience` and `scope` a client asks for, a privileged client can swap an `orders.read` token for an `admin-api` token with `admin.write`. The issued token has a valid signature because the AS minted it; the flaw lies in the pre-issuance authorization decision.

The AS must compute granted permissions from the intersection of multiple privilege sets:

```text
allowed = policy(
    authenticated_client,
    subject,
    actor,
    requested_resource,
    requested_scope,
    tenant,
    business_context
)
```

A conservative principle is:

```text
granted_scope <= intersection(
    subject_permissions,
    actor_permissions,
    client_allowed_scopes,
    resource_allowed_scopes,
    delegation_policy
)
```

This is a mental model, not a normative algorithm mandated by RFC 8693. Real policies may be richer, yet they must guarantee token exchange never manufactures privileges disallowed by the subject, actor, client, or resource policy.

## 9. Threat Scenario: Out-of-Context Subject Token

A subject token with a valid signature can still be inappropriate for exchange—for instance, a token issued for an unrelated API, an authentication token, a token from an untrusted issuer, or an expired token.

The AS must verify:

- The issuer belongs to the AS's trust configuration.
- Signature or opaque token status passes via the appropriate mechanism.
- The token is unexpired, unrevoked, and meets `nbf` if present.
- Token type matches the requested `subject_token_type`.
- Audience and resource match the delegation purpose.
- The subject holds permissions or grants authorizing the requested action.
- Tenant context and membership are never inferred from arbitrary client-supplied fields.

Never accept an ID Token as a subject access token merely because both are JWTs. ID Tokens exist for OIDC clients verifying login; access tokens exist for resource servers. Token exchange must verify token type and purpose per profile.

## 10. Designing Allowlist-Based Token Exchange Policies

Clients must never freely request arbitrary resources. Each privileged client requires a dedicated policy:

| Policy Dimension | Question to Answer |
| --- | --- |
| Client identity | Which specific client ID/workload is permitted to exchange? |
| Subject token issuer/type | Which issuers and subject token types are accepted? |
| Actor identity | Which actor is permitted to delegate? |
| Subject constraints | Which subjects, tenants, or subject groups are allowed? |
| Target resource | Which audiences/resources may this client exchange to? |
| Scope ceiling | What are the maximum allowed scopes per target? |
| Token type | Which output token types are permitted? |
| Lifetime | What is the maximum TTL for issued tokens? |
| Sender constraint | Must issued tokens bind to an mTLS certificate or DPoP key? |
| Context | Are transaction IDs, approvals, amount limits, or explicit purposes required? |

Illustrative policy example:

```yaml
client: orders-service
subject_token_issuers:
  - https://identity.example.com
allowed_targets:
  - resource: https://inventory.api.example
    scopes:
      - inventory.read
      - inventory.reserve
  - resource: https://payments.api.example
    scopes:
      - payments.authorize
max_token_lifetime_seconds: 300
require_actor_context: true
require_sender_constraint: true
deny_cross_tenant: true
```

This is an illustrative policy, not a standard schema for all ASes. The essential principle is granting each client only the exact targets and scopes required; never use broad allowlists such as `*.internal.example` or `admin.*`.

## 11. Protecting Client Credentials and Workload Identity

Privileged clients commonly authenticate to the AS using client secrets, `private_key_jwt`, mTLS, or workload identities. Credential protection determines how easily an attacker can impersonate the client.

Controls:

- Prefer rotatable, identifiable, auditable private keys or workload identities over long-lived shared secrets.
- Store private keys/secrets in KMS, HSM, or secret managers; restrict which principals can read or invoke them.
- Never package credentials into source code, container images, mobile binaries, config files, or CI artifacts.
- Use separate credentials per workload and environment; never share one key across production, staging, and developer laptops.
- Separate secret-read permissions from token-endpoint invocation permissions; deployers should not necessarily be able to extract private keys.
- Rotate credentials periodically and maintain emergency rotation procedures for suspected compromise.
- Monitor credential usage across anomalous workload identities, network paths, and timestamps.
- With mTLS, verify certificate binding and private-key possession rather than relying solely on proxy-supplied headers.

Never rely on client authentication as the sole proof of delegation authority. Client authentication answers "who is calling the AS"; exchange policy must also answer "which subject may this client act for, to which resource, and with which privileges."

## 12. Constraining Issued Tokens

Even when policy permits an exchange, the issued token should maintain a minimal blast radius:

- Audience contains only the target resource server.
- Scopes cover only the current operation.
- Short TTL proportional to risk and business execution time.
- Sender constraint via mTLS or DPoP where infrastructure supports it and appropriate.
- Explicit subject and actor context per profile.
- Do not issue downstream refresh tokens without explicit need and dedicated policy.
- Do not allow issued tokens to be re-exchanged further downstream unless explicitly allowed by actor-chain policy.

Downstream resource servers must still verify issuer, audience, expiration, scopes, and object-level authorization. Never assume the AS checked every downstream business condition.

## 13. Preventing Uncontrolled Delegation Chains and Loops

In multi-tier architectures, A can exchange a token to B, and B can exchange to C. Without actor-chain limits, one compromised credential can cascade across many services.

Required controls:

- Define which services are permitted to act as subsequent actors.
- Cap delegation chain depth or allow only pre-approved chains.
- Prohibit an actor from inserting itself or untrusted actors into the chain.
- Bind every exchange hop to specific resources and scopes.
- Validate `act`/actor context against issuer and profile; never trust self-asserted client actor claims.
- Block `A→B→A` loops and repeated exchanges meant to widen privileges.
- Audit the entire actor chain without logging raw tokens.

A token issued for B must not automatically enable B to exchange into an administrative token for C. Every delegation step requires a fresh AS evaluation under its own policy.

## 14. Tenant Boundaries in Token Exchange

If a subject holds access across multiple tenants, clients must not freely pick any tenant when requesting tokens. Tenant context must be verified from trusted-issuer claims, server-side session/membership records, or authoritative policy engines.

The AS must verify:

- Does the subject hold an active membership in the requested tenant?
- Is the client/actor permitted to operate within that tenant?
- Does the target resource belong to the permitted tenant or data region?
- Are scopes constrained by tenant and role?
- Can the issued token be used in another tenant?

Downstream resource servers must also verify tenant context and object-level authorization. A token bearing `tenant_id` does not replace verifying that the target object belongs to that tenant and the subject has rights to it.

Never take a tenant ID from query parameters or request bodies and copy it straight into issued token claims. Doing so is a common way to turn privileged clients into cross-tenant confused deputies.

## 15. Monitoring Token Exchange and Detecting Anomalies

Token exchange generates events that can be monitored without logging tokens. The AS and client should record:

- Authenticated client ID/workload identity.
- Subject token issuer and type, without recording the raw token.
- Subject and actor identifiers in a privacy-preserving manner.
- Requested and granted target audience/resource and scopes.
- Tenant or business context where permitted.
- Allow/deny decision and policy rule ID.
- Timestamp, request/correlation ID, token lifetime, and sender-constraint type.
- Replay indicators, request rate, novel targets, or unusual scopes.

Alerting signals:

- Client requesting previously unseen or out-of-allowlist audiences.
- Sudden spikes or deviations in requested scopes.
- One workload exchanging tokens for many unrelated subjects.
- A client repeatedly exchanging across multiple tenants or resources.
- Surge in token exchanges from anomalous IPs, regions, or workload instances.
- Credential used after workload retirement or replacement.
- Unusually deep actor chains or delegation loops.

Never put tokens, refresh tokens, private keys, or secrets into log fields, metric labels, or trace attributes. To correlate events, use request IDs and credential-safe fingerprints.

## 16. Incident Response When a Privileged Client Is Compromised

When client credential exposure is suspected, curtail exchange capabilities as rapidly as possible:

1. **Disable or suspend the client registration** if possible; block the token exchange grant for the affected client.
2. **Revoke credentials**: rotate private keys/secrets/certificates and purge old credentials from KMS, secret managers, CI/CD, and workloads.
3. **Contain already-issued tokens**: use revocation/introspection/denylists or session-versioning mechanisms if supported; evaluate remaining valid access tokens by TTL.
4. **Inspect audits**: identify subjects, actors, audiences, scopes, tenants, timestamps, and anomalous exchanges.
5. **Revoke related downstream grants/tokens** per AS/resource server capabilities.
6. **Isolate the compromised workload** or pipeline; do not merely rotate secrets if the attacker still holds deploy access or can read new secrets.
7. **Restore under least privilege**: issue fresh credentials, tighten exchange policies, and test negative cases before re-enabling.
8. **Notify and assess data impact** if tokens allowed unauthorized user/tenant data access.

Never assume revoking a client secret automatically invalidates already-issued access tokens. Understand how your AS and resource servers handle existing tokens.

## 17. Example: Orders Service Compromise

The Orders service is allowed to exchange tokens to the Inventory API with `inventory.read` and to the Payment API with `payments.authorize`. The workload's credential leaks via CI logs.

If the AS merely authenticates the client and allows any audience/scope, the attacker can request tokens for `payments.admin` or another internal API. If an allowlist policy restricts this client strictly to those two resources and defined scopes, out-of-bounds requests are denied.

A strong policy further requires a valid subject token, an actor context of `orders-service`, active tenant membership, and scopes matching the order operation. Issued tokens are short-lived and bound to the workload's key. The Payment API still independently checks audience, scopes, and transaction limits.

During incident response, operations disables the client, rotates credentials, audits token exchanges, revokes related tokens per system capabilities, and investigates whether payment data was accessed.

## 18. Threat Model Test Matrix

| Scenario | Expected Result |
| --- | --- |
| Client not permitted to use Token Exchange | AS denies grant. |
| Valid client requests an out-of-allowlist audience | AS denies. |
| Client requests scopes exceeding maximum authority | AS denies or grants only policy-permitted subset per documented semantics. |
| Subject token has wrong issuer/audience/type or is expired | AS denies. |
| Subject token is an ID Token when policy requires access token | AS denies. |
| Actor token mismatches authenticated client/workload | AS denies. |
| Subject lacks membership in the requested tenant | AS denies. |
| Client passes arbitrary tenant in request body | AS ignores/rejects unless verified against membership/policy. |
| Client credential is revoked | Token endpoint rejects new exchanges. |
| Issued token has audience differing from downstream API | Downstream API rejects. |
| Issued token lacks scope or object permission | Downstream API denies operation. |
| Actor chain exceeds limit or forms a loop | AS denies exchange. |
| Anomalous request repetition/replay | Rate limits, replay controls, or risk policies trigger. |
| Token exchange endpoint times out | Client fails safely; never forwards original token to another resource. |
| Logs/tracing capture requests | Zero tokens or client secrets appear in logs. |

Testing must cover both positive and negative paths. A passing test with a legitimate client does not prove policy security; verify that the AS rejects out-of-bounds audiences, scopes, subjects, actors, and tenants.

## 19. Checklist for Mitigating Escalation via Token Exchange

- [ ] Enable Token Exchange only for clients with clear need and accountable owners.
- [ ] Authenticate clients with protected, workload-specific, rotatable credentials.
- [ ] Validate subject tokens by issuer, signature/introspection, type, audience, expiration, and status.
- [ ] Bind actor tokens/actor identity to the authenticating client.
- [ ] Explicitly separate subject, actor, and client; never conflate these identities.
- [ ] Enforce per-client allowlists for target resources/audiences.
- [ ] Cap scopes by subject, actor, client, resource, tenant, and business context.
- [ ] Restrict output token type, lifetime, and sender constraints.
- [ ] Never let clients self-assert tenants or subjects without source verification.
- [ ] Cap actor-chain depth and block delegation loops.
- [ ] Downstream APIs independently verify issuer, audience, scopes, and object-level authorization.
- [ ] Never forward incoming tokens to another API to bypass exchange policy.
- [ ] Audit token requests/issuances via metadata without logging raw credentials.
- [ ] Alert on anomalous audiences/scopes/tenants and high exchange rates.
- [ ] Maintain a kill switch, credential rotation, and token revocation playbook for client compromise.
- [ ] Test negative cases across all subject, actor, audience, scope, and tenant boundaries.

A compromised privileged client can turn token exchange into a privilege escalation path if the AS authenticates the client without constraining delegation. Secure design binds subject, actor, and client; allowlists audiences/resources; caps scopes, tenants, and lifetimes; protects credentials; and requires each resource server to independently verify issued tokens. When compromise is detected, disable exchange authority, rotate credentials, and audit issued tokens rather than merely swapping secrets and continuing operations.

## References

- [RFC 8693 – OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 8705 – OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 – OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 8707 – Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
