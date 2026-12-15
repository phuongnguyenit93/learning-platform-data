# Token trust boundary

## 1. What is a token trust boundary?

A **token trust boundary** is the boundary at which a component must decide whether to accept a token as evidence for a specific purpose. This decision relies on trusted issuers, token type, audience, lifetime, usage constraints, and the policy of the receiving component.

A token traversing the internal network, formatted as a JWT, or bearing a valid signature does not mean it can be used everywhere. A token valid for the learning API may be completely inappropriate for the finance API. An ID token used during client authentication does not automatically become an access token for an API.

At every boundary, distinguish three questions:

1. Was this token verified according to the receiving point's contract?
2. What does the token state about the subject, client, or delegation?
3. Is that information sufficient to permit the action on the requested resource?

A request is accepted only when all relevant conditions are satisfied. Token verification and authorization are related parts that cannot substitute for each other.

## 2. Tokens remain input data until verified

Before verification, token contents are data brought in by the request. Decoding or parsing merely shows bytes can be read in a format; it does not prove the information inside is trustworthy.

For example, a readable payload can self-declare issuer, subject, tenant, and scope. The receiving point must not use those values to grant access merely because their field names look familiar.

```text
Token received from request
    -> check input format and bounds
    -> verify against receiving point's trust configuration
    -> establish verified identity context
    -> evaluate permissions on action and resource
    -> enforce or deny
```

Some unverified values may be read to select from an already-allowed set of configurations, but must not create new trust configurations dynamically. For example, a self-declared issuer is no reason to download keys from whatever address the token suggests and treat the result as trusted.

Applications must also avoid marking an object as "authenticated" just because a library decoded the payload. Understand precisely which checks the called function performed and which conditions remain the application's responsibility.

## 3. Distinguishing token types and usage purposes

| Evidence or token type | Typical role | Boundaries to preserve |
|---|---|---|
| Access token | Authorizes calling resource servers within granted scope | Resource servers must verify and evaluate permissions per contract |
| ID token | Carries information about an authentication event in appropriate identity integrations | Do not accept as an API-calling credential just for having a valid signature |
| Refresh token | Used at the token-issuing component per supported flows | Do not send as an access token to business APIs |
| Session cookie | Binds requests to an application's session | Has its own scope and session protection mechanisms |
| Assertion or exchange token | Input for a defined exchange flow | Does not automatically hold direct validity at every downstream service |

JWT is a format, not an authorization decision. A system may use JWT for multiple distinct token types; receiver configuration must prevent using the wrong token type or purpose.

Opaque tokens must not be inferred by reading a few characters or guessing content. If the contract requires lookup or introspection, the receiver must perform that mechanism with a trusted service.

Session cookies are also not inherently JWTs or tokens transferable to other applications. Cookie transport, application scope, and session-based request protections are parts of a separate contract.

## 4. Common boundaries in IAM architecture

An illustrative path:

```mermaid
flowchart LR
    I[Managed issuing source] -->|Token for API A| C[Client]
    C -->|Request with token| G[Gateway]
    G -->|Evidence or context per contract| A[API A]
    A -->|Appropriate credential for API B| B[API B]
```

The diagram does not require the gateway to forward the raw token or API A to call one specific exchange flow. It emphasizes that each edge needs a contract covering what evidence and authority are passed along.

| Boundary | Mandatory questions |
|---|---|
| Issuer to client | For which client, audience, and scope was the token issued? |
| Client to gateway | Does the gateway verify the right token type and target API? |
| Gateway to backend | How does the backend rely on the token or a protected context? |
| API A to API B | Does A use its own identity or act on behalf of a user, and what evidence does B accept? |
| Partner to internal system | What is the external source trusted for and within what scope? |
| Between tenants | Do the token and resource belong to the same permitted context? |

A private network or sitting behind a gateway does not eliminate these questions. A request can arrive via another path, a faulty workload, or a compromised component.

## 5. Verification contract at a receiving point

A receiving point should have explicit configuration stating which tokens it accepts. The contract may include:

- Credential type and applicable profile or protocol.
- Managed issuers or verification sources.
- Expected recipient, typically expressed as audience in the corresponding contract.
- Allowed keys, algorithms, or status-checking endpoints.
- Required timing conditions, clock skew, and staleness limits.
- Semantics of subject, tenant, scope, actor, or client when present.
- Presenter-binding constraints if the token type requires them.
- Behavior when data is missing, keys are unavailable, or verification services fail.

Required fields and check methods depend on the token type and contract in use. Do not apply an arbitrary set of fields to every format, nor omit mandatory checks of a profile simply because a library lets you parse that token.

### 5.1. Issuer and audience

Issuer answers where the token originated within a verified context. Audience limits the recipients for which the token was issued per contract.

If API B only accepts tokens intended for `finance-api`, a token with audience `learning-api` does not fit even if issued by the same issuer with a valid signature.

A system supporting multiple issuers needs explicit mappings among issuers, verification keys or endpoints, token types, and accepted constraints. Do not use a single shared key list while ignoring the issuer and purpose of each key.

### 5.2. Lifetimes and clocks

Check specified timing conditions, such as whether the token is expired or not yet valid. Clock skew, if supported, must be bounded and treated as an intentional tolerance window.

Do not extend skew allowances indefinitely to work around clock synchronization failures. If limits on token age or time since last authentication are required, check those conditions per contract rather than inferring them solely from the token not yet being expired.

An unexpired token also does not prove the account remains active or current permissions have not changed. Those are state and freshness concerns requiring dedicated design.

### 5.3. Algorithms, keys, and metadata

Token headers must not dictate arbitrary algorithms that the receiver must accept. Allowed algorithms and key usage must be configured consistently with the token type, issuer, and library used.

A value like key ID is merely a hint to locate a key within the designed trusted set. It does not create trust in a new key.

Do not automatically fetch and trust keys from an arbitrary URL inside the token. If the system uses metadata or key-distribution endpoints, that source must be established and protected through trust configuration workflows, with clear update and error handling.

## 6. Example: a valid token is still not enough permission

The following payload illustrates claim content only. It is not a complete token usable for authentication:

```json
{
  "iss": "https://id.example.invalid/workforce",
  "sub": "subject-example-42",
  "aud": "learning-api",
  "scope": "course:read",
  "tenant_id": "tenant-a"
}
```

The example omits other fields to focus on permission boundaries; a real token must still satisfy all profile and receiver conditions. `tenant_id` and scope naming here represent an illustrative system contract.

Even after full verification, the learning API must still evaluate the resource:

| Request | Outcome to evaluate |
|---|---|
| Read permitted course in tenant A | May be permitted if remaining business conditions are met |
| Grade a course | Read scope does not grant grading permissions |
| Read record belonging to tenant B | Not allowed merely because subject is signed in |
| Call finance API | Wrong audience per the illustrative contract |
| Read private course to which subject is not assigned | May be denied despite valid read scope |

Scopes must be parsed per contract semantics, not arbitrary substring matching. Similarly, a role does not automatically represent every relationship between subject and resource.

Resource tenant or owner must be determined from trusted data. A `tenant_id` field sent by the client in the body or header must not substitute for verified tenant boundaries and actual resource relationships.

## 7. Bearer tokens, presenters, and subjects

With bearer tokens, a party possessing the token can use it under the conditions the system accepts. A signed token does not automatically prove the sender of the current request is the party that originally received the token.

Distinguish:

- **Subject:** the principal described by the token per its semantics.
- **Client or actor:** an application or service participating in the flow, if included in the contract.
- **Current presenter:** the component currently sending the request.
- **Resource server:** the party receiving and enforcing permissions on resources.

These roles can differ. A service may call an API on behalf of a user or using the service's own permissions.

If using a sender-constrained token mechanism, the receiver must also verify binding proof per that mechanism. Merely seeing a claim describing a key or a self-declared header is insufficient proof that binding was satisfied.

Likewise, authenticating the connection between two services does not automatically prove a user's bearer token is bound to that connection. These conditions must be implemented per appropriate contract, not cobbled together from seemingly related fields.

Replay protection also depends on credential type and applied mechanisms. Do not add a custom claim and assume all replay is prevented.

## 8. Passing tokens or identities between services

Suppose API A receives a token meant for itself and needs to call API B. Different options exist, each with different permission implications:

| Method of calling B | Semantics to define | Risk if implemented incorrectly |
|---|---|---|
| A uses A's workload credential | B authorizes service A | Loses user context if business logic requires evaluating the user |
| A forwards a token originally validly issued for B | B verifies per B's contract | Inappropriate forwarding or exposing token in more places |
| A uses a supported delegation or exchange flow | B receives evidence of subject and actor per contract | Privilege escalation or origin distortion if issuance policy is unbounded |
| A sends protected internal context | B trusts context under a separately established relationship | Forged headers, wrong audience, or skipping context verification |

Do not blindly forward an audience-A token to B and turn off audience checks to make the flow work.

A token exchange flow also does not automatically guarantee narrower permissions. Issuance policies for new tokens must restrict allowed sources, actors, recipients, scopes, and delegation conditions. Do not copy all input roles into the new token by default.

If A has broader permissions on B than the user, A must avoid executing a request the user is not allowed to perform merely because A holds a strong credential. Preserve the right relationship among business request, initiator, and intermediary service privileges.

Auditing should distinguish the initiator and executing workload when needed, without using traceability needs as an excuse to broadcast tokens or full profiles across every service.

## 9. Gateways and internal context are a separate trust contract

A gateway may verify tokens and send identity context to the backend. If the backend trusts headers such as `X-User-Id` or `X-Roles`, the system must prove those values originate from an authorized component and belong to the exact request.

Points to design include:

- Strip or overwrite identity headers from external sources before establishing trusted context.
- Prevent direct call paths that could bypass the gateway yet still deliver headers trusted by the backend.
- Authenticate intermediaries and protect transport integrity appropriately.
- Define which backends may receive the context, lifetimes, and protections against context misuse.
- Keep business authorization where sufficient data exists to enforce it.

A header on the internal network can still be untrusted data without corresponding guarantees. Having a proxy add a header does not automatically create an authoritative identity source.

If internal context is packaged into a new token, it needs its own verification contract like any other token. Changing formats does not eliminate requirements for issuer, audience, timing, and assertion authority.

## 10. Verification keys also define trust scope

In asymmetric signature models, a party holding the appropriate public key can verify signatures without holding the signing private key. Distributing verification keys must still guarantee the key's origin and purpose.

With message authentication mechanisms using symmetric secrets, parties sharing the same secret can generate valid authentication tags under that mechanism. Sharing one secret across many services expands the set of parties capable of creating evidence accepted by other parties.

Therefore, choosing how to sign or authenticate tokens is not solely a performance decision. It also affects who has the ability to issue or forge valid evidence within the system's scope.

Keys need owners, scope, purpose, lifecycles, and compromise procedures. Do not use a single shared key across all environments or all token types just to simplify configuration.

When rotating keys, receivers need ways to update trusted key sets while preserving verification limits. If no valid key is found, do not fall back to reading the payload and skipping verification. Error outcomes must be handled per contract without granting unintended access.

## 11. Current state, revocation, and caching

A token can reflect a snapshot at issuance time. Afterward, the account is locked, roles are removed, or resource relationships change.

The architecture must decide where the latest state must be known and what lag is acceptable. Mechanisms may include credential lifetimes, status checks, revocation by design, local entitlement lookups, and policy change distribution.

If introspection is used, the result states what the endpoint contract asserts. An active status does not automatically grant all resource permissions. The resource server must still check audience, scope, and corresponding authorization.

Caches of verification results or authorization decisions must bind to the exact credential or subject, issuer, audience, resource, action, and relevant decision conditions. Do not cache an "allowed" result and reuse it for all requests from that user.

Cache lifetimes must also not accidentally exceed credential lifetimes or configured staleness limits. Stale caches can delay the impact of revocation; that limit must be known and measured.

When a verification dependency fails, continuing with local data is appropriate only if designed with clear scope and lifetime. Do not turn an inability to verify into newly permitted access.

## 12. Protecting tokens along the entire path

A properly issued and verified token can still be exposed during use. Minimize where tokens appear and restrict which components can read them.

Do not place tokens in URLs or query strings, as they easily appear in histories, proxy logs, or other unintended records. Credential transport must follow appropriate contracts over protected channels.

Signing does not make claims secret. With formats that have readable payloads, token holders can view contents even if they cannot validly modify them. Minimize sensitive data prior to issuance rather than treating signatures as data-hiding mechanisms.

Do not log full `Authorization` headers, tokens, refresh tokens, or cookies. Do not send them in alerts, crash reports, or telemetry payloads by default. Masking in the UI is insufficient if raw values were already stored in log repositories.

If request correlation is needed, use internal IDs designed for that purpose with restricted access. Even a token fingerprint can enable activity linkage; it must be governed rather than assumed harmless.

On clients, storage locations and credential handling must fit the application type and its threat model. Do not expand token privileges simply because a client has constrained storage; solutions must start with the right flow and credential scope.

## 13. Processing flow and operational evidence

The pseudocode below illustrates division of responsibilities, not code replacing token verification libraries:

```text
contract = trustedConfigurationForThisEndpoint()
credential = readCredentialUsingExpectedTransport(request)

validatedIdentity = verifyCredential(credential, contract)
if verificationDidNotSucceed:
    stopWithoutGrantingAccess()

resource = loadResourceInTrustedContext(request.resourceId)
decision = authorize(
    validatedIdentity,
    requestedAction,
    resource,
    currentPolicyAndRequiredState
)

if decisionDoesNotPermit:
    stopWithoutPerformingAction()

performAuthorizedAction()
recordMinimalDecisionEvidence()
```

Functions represent mechanisms that must be properly implemented per stack and protocol. In particular, `verifyCredential` must not merely decode a token or check a single signature while skipping other contract conditions.

Operational data can categorize format errors, untrusted sources, audience mismatches, expirations, wrong token types, missing bindings, or insufficient permissions. Required details belong in authorized logs; external responses need not expose internal configurations.

Separate credential errors from dependency failures and authorization decisions to investigate root causes accurately. Do not emit success metrics simply because the parser ran or the gateway returned a response.

## 14. Scenarios to verify

| Scenario | Boundary to preserve |
|---|---|
| Readable payload but unverified | Do not create trusted identity or grant access |
| Valid signature but issuer not accepted by receiver | Do not treat a key valid elsewhere as trusted here |
| Token intended for API A sent to API B | B upholds its own audience contract |
| ID token or refresh token sent to business API | Do not accept as access token merely for similar format |
| Expired or not-yet-valid token | Timing and clock skew conditions are properly enforced |
| Algorithm or key outside allowed configuration | Do not dynamically expand verification set from input token |
| Token contains untrusted key URL or metadata path | Do not fetch and trust arbitrary sources |
| Two issuers use the same subject | Do not wrongly merge identities |
| Request self-declares another tenant | Do not cross tenant boundaries and resource relationships |
| Token has read scope but request asks to write | Authorization enforces permitted actions |
| User has scope but no relationship to object | Do not skip resource-level permission checks |
| Identity header sent directly to backend | Do not accept forged context or bypass gateway |
| A calls B using workload privileges on behalf of user | Do not let A's stronger privileges exceed business request rights |
| Account disabled while token remains valid | Revocation limits and freshness reflect the design |
| Cache or verification service fails | Do not turn verification failure into new access rights |
| Logs, traces, and alerts enabled | Do not leak tokens or credentials |

A token trust boundary turns an identity-bearing message into evidence valid only within a defined context. At every receiving point, the system must know whom to trust, what to trust, for what purpose, and for how long—and still evaluate permissions on the actual action and resource before executing.
