# DPoP and Sender-Constrained Tokens by Support Profile

A bearer access token can normally be used by whichever party holds it, within the token's permission scope and lifetime. If a token is written to logs or extracted from an intermediary component, an attacker can attempt to replay it without knowing the user's password.

**DPoP — Demonstrating Proof of Possession** adds a binding between the token and a key controlled by the client. When presenting the token, the client must also generate a proof signed with the corresponding private key. The goal is to ensure that merely obtaining the token is not enough to use it at protected resources.

To be effective, DPoP must be supported and verified on both the token issuance path and the token consumption path. A toggle in Keycloak does not automatically add DPoP verification to every API in an organization.

## 1. What Is a Sender-Constrained Token?

A **sender-constrained token** is a token whose usage condition is tied to additional proof that the presenter must supply. DPoP implements this binding at the application layer using an asymmetric key pair and a proof per HTTP request.

Design comparison:

| Model | What does the caller present? | If only the token is stolen |
|---|---|---|
| Bearer token | Token | Can be replayed if other conditions remain valid |
| DPoP-bound token | Token and a proof signed with the matching key | Insufficient to forge a valid proof without access to the private key |
| Certificate-bound token under an mTLS profile | Token and verified client certificate context | Must satisfy the profile's certificate binding |

These models have different deployment requirements. Do not use the phrase "signed token" in place of "sender-constrained token": the issuer's signature on the token and the client's proof are two separate layers.

### 1.1. Two Key Pairs Have Different Roles

```text
Issuer signing key:
  Keycloak signs the token → API verifies the token comes from a trusted issuer.

Client DPoP key:
  Client signs the proof → recipient verifies the token presenter can use the bound key.
```

Never transmit the client's private key to Keycloak or an API. Public key material is sufficient to verify the proof signature and compare against the binding in the token.

## 2. Identifying the Exact Supported Version and Profile

DPoP is a capability with specific support boundaries depending on Keycloak version, client, libraries, and resource servers. Before deployment, build a matrix:

| Component | What must be confirmed |
|---|---|
| Keycloak | Support status, required/optional configuration, client types, and flows |
| Client | Key generation/storage, proof signing, nonce handling, refresh, and key loss |
| API or gateway | Access token check, proof check, key binding, and replay protection |
| Proxy | Preserves required headers, interprets public URL correctly, and avoids logging sensitive data |
| Operations system | Clock synchronization, replay-protection state, monitoring, and recovery |
| Protocol profile | Additional requirements actually enforced by the organization |

Keycloak announced official DPoP support starting in 26.4, following a preview phase. Release documentation also notes the option to require DPoP at the client level and options related to refresh token binding or requiring `dpop_jkt`. Always verify against your exact deployment version rather than copying configuration verbatim from another release. [Keycloak DPoP Support Announcement](https://www.keycloak.org/2025/10/dpop-support-26-4).

A profile such as FAPI may include many requirements beyond DPoP. Enabling DPoP alone does not prove the entire client, API, and workflow satisfy that profile. Check the profile's requirement list alongside actual product support scope.

## 3. Token Issuance and Usage Flow

### 3.1. Client Prepares Keys

The client generates or uses a key pair per policy, stores the private key in a protected scope, and places the public key in proofs. How keys are stored depends on application type, device, and platform capabilities.

A key pair used for one application should not be copied arbitrarily across every instance or user just for convenience. The scope of key sharing determines the blast radius if the key is misused.

### 3.2. Client Requests a Token with a Proof

Illustrative request shape:

```http
POST /realms/business/protocol/openid-connect/token HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded
DPoP: <PROOF_FOR_THIS_TOKEN_REQUEST>

<FORM_PARAMETERS_FOR_THE_SUPPORTED_GRANT>
```

The proof serves the current request and is generated per protocol. Grant parameters and client authentication methods must still satisfy the flow's own configuration.

### 3.3. Token Carries Binding Information

For DPoP-bound JWT access tokens, key binding is represented via `cnf.jkt`. This is the JWK thumbprint of the DPoP key, not the private key.

```json
{
  "iss": "https://login.example.test/realms/business",
  "aud": ["inventory-api"],
  "cnf": {
    "jkt": "<PUBLIC_KEY_THUMBPRINT>"
  }
}
```

This is only an illustrative partial payload. Do not trust a token merely by reading `cnf`; the API must still verify the token and its issuer. The token type returned by the token endpoint must also be handled by the client per contract, not guessed from an arbitrary payload field.

### 3.4. Client Calls the API with Token and a Fresh Proof

```http
GET /inventory/summary HTTP/1.1
Host: api.example.test
Authorization: DPoP <BOUND_ACCESS_TOKEN>
DPoP: <NEW_PROOF_FOR_THIS_RESOURCE_REQUEST>
```

Keycloak documentation describes the `DPoP` scheme for bound tokens and proofs in a separate header. The **Require DPoP bound tokens** setting controls enforcement on the client under current capabilities; if left optional, test the case where the client omits the proof so you do not mistakenly assume every token is bound. [Keycloak DPoP Guide](https://www.keycloak.org/securing-apps/dpop).

## 4. What Does a Proof Contain and Not Contain?

A DPoP proof is a client-signed JWT. Key fields include:

| Component | Role |
|---|---|
| `typ=dpop+jwt` | Identifies the proof type |
| `alg` | Accepted asymmetric signature algorithm |
| `jwk` | Public key used to verify the proof |
| `jti` | Proof identifier, used for replay protection |
| `htm` | HTTP method |
| `htu` | Target URI, excluding query and fragment |
| `iat` | Proof creation timestamp |
| `ath` | Access token hash when the proof is used at a resource |
| `nonce` | Server-requested value in a nonce-enabled context |

Definitions and verification rules belong to [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449.html).

### 4.1. Proof Differs from Access Token

The access token is issued by the authorization server and expresses permissions per contract. The proof is generated by the client and demonstrates possession of the key for a specific request.

The API must verify both and link them via the key binding and matching token hash. Accepting any proof whose signature self-verifies is insufficient: an attacker could also generate their own key pair.

### 4.2. DPoP Does Not Sign the Entire Business Request

Do not assume a proof automatically protects every byte of the body, query string, or headers. Business data integrity policies must be evaluated separately based on what is actually signed and the protocols in use.

For example, a money-transfer API still needs input validation, account authorization, transaction limits, and idempotency at the business layer. Having a valid proof does not by itself prove the user approved the transaction details.

### 4.3. Thumbprints Must Be Computed Strictly per Specification

Do not hash an arbitrary JSON string of the public key and treat it as `jkt`. JSON serialization can differ even for the same key. Use a library that implements the JWK thumbprint specification and test interoperability across components.

Similarly, `ath` must be computed from the exact access token per protocol rules; do not hash a decoded, truncated, or whitespace-altered token.

## 5. Checks at the Resource Server

A DPoP-capable API requires two groups of checks.

### 5.1. Token Verification Group

- Issuer belongs to the trusted set and the token is verified via the proper mechanism.
- Algorithm, key source, and validity timestamps satisfy policy.
- Audience matches the API.
- Scopes/roles permit the operation.
- Tenant, ownership, and resource conditions are met.
- Appropriate binding is present if the endpoint requires sender-constrained tokens.

### 5.2. Proof and Binding Verification Group

- Proof has an accepted format, type, and algorithm.
- Proof signature is valid, with no private key included in public key material.
- HTTP method and URI match the current request per appropriate normalization rules.
- Timestamp and nonce (when required) comply with policy.
- Replay-protection state properly handles proof reuse.
- Proof key matches the token binding and the proof is bound to the exact access token.

This list summarizes what must be implemented and verified, and does not replace the full verification algorithm in the specification. Prefer components with built-in DPoP support rather than piecing together ad-hoc JWT decoding.

### 5.3. Introspection Does Not Replace Proof Verification at the API

Even if an API uses introspection to obtain token status, you must still know which component verifies the incoming request's proof and sender binding. Do not infer that "token active" means the presenter has proven key possession.

If a gateway performs verification on behalf of an API, secure internal paths, block bypassing the gateway, and pass context under an explicit trust contract. Do not simply inject a self-asserted header claiming DPoP passed.

## 6. URLs, Reverse Proxies, and HTTP Methods

DPoP binds the proof to request context, so URL discrepancies can cause failures:

```text
Client signs for:
  https://api.example.test/inventory/summary

Backend sees locally:
  http://internal-service:8080/inventory/summary
```

If the verifying component compares against the wrong URL, valid client proofs may be rejected. Conversely, trusting forwarded headers from untrusted sources can weaken verification.

Lock down where verification happens, how the public URL is determined, which proxies are trusted, and normalization rules. Test the real path through TLS termination, ingress, and gateway—not just direct calls to the internal service.

Never fix errors by disabling URI or method verification. In particular, using a proof generated for one endpoint on another endpoint must be blocked by design.

The client must create a fresh proof per outbound attempt as appropriate. On redirects or retries, the library must know the target endpoint and current request; do not reuse the same proof like a static header.

## 7. Replay Protection in Multi-Node Systems

### 7.1. A Validly Signed Proof Can Still Be Replayed

A signature proves the data was signed by the matching key; it does not prove the proof has never been used before. Combine proof identifier, timestamp, nonce where applicable, and an appropriate duplicate-detection mechanism.

In a multi-node cluster, test what happens when the same proof arrives at two different nodes. Tracking state only in each node's local memory may fail service-wide replay protection without an appropriate shared design.

Operational decisions include:

- Key scope for looking up replay-protection state.
- State retention duration relative to the proof acceptance window.
- Consistency across nodes and deployment regions.
- Behavior when the state store fails or fills up.
- Bounds so replay-protection data cannot be abused to exhaust resources.

Do not assume Keycloak manages replay-protection state for standalone APIs. Keycloak protects requests it handles; APIs or gateways must protect their own resource requests.

### 7.2. Clocks Must Be Operated Properly

If client or server clocks drift, proofs may be judged too old or in the future. Overly wide tolerance widens the replay window; overly narrow tolerance breaks legitimate clients.

Select a window per specification and policy, operate time synchronization, and monitor clock errors separately. Do not fix widespread errors by disabling timestamp checks.

## 8. Nonces, Retries, and Non-Idempotent Operations

A server may require a nonce to tighten proof freshness guarantees. The client must read challenge mechanisms, mint a new proof with the appropriate nonce, and retry per supported protocol.

Do not confuse a DPoP nonce with an OIDC request `nonce` or browser-flow `state`. They serve different purposes and scopes. Nor is an authorization server nonce automatically interchangeable with a resource server nonce.

Nonce acceptance policies may vary across components; do not assume every nonce is single-use or lives indefinitely. Verify actual lifecycle behavior and bound retries to prevent loops.

For state-changing operations such as order creation or funds transfer, HTTP retries must coordinate with business-layer idempotency. A fresh proof on retry does not mean a previously processed request should execute a second time.

## 9. Key Management Across the Application Lifecycle

### 9.1. Protecting the Private Key

Depending on the platform, use OS/device key storage or non-exportable key capabilities. The goal is to reduce key extraction risk and limit where the key can be used.

However, a non-exportable key does not guarantee malicious code in the same execution context cannot invoke signing. DPoP mitigates certain token-reuse attacks; it does not eliminate the need for XSS defenses, device security, dependency hygiene, and code-execution controls.

Do not store DPoP private keys in the same logs, shared configuration files, or artifact stores as tokens. If both the token and the signing capability are compromised together, the binding no longer provides the intended layer of defense.

### 9.2. Key Loss or Rotation

If a client loses its private key, tokens bound to that key may become unusable. Plans should define when to re-authenticate, issue fresh tokens, or follow supported recovery flows.

Never turn key loss into a reason for an API to accept the token as Bearer. That downgrades security at the exact moment proof of possession is no longer met.

During key rotation, check which tokens/refresh tokens are tied to which key, transition windows, and how old state is retired. Do not assume any refresh request can swap to a new key outside supported mechanisms.

### 9.3. Refresh Tokens Must Be Checked by Client Type and Profile

Do not assume all refresh tokens have the same binding across all configurations. Ask specifically: which client type, which option, which key's proof is required on refresh, and what happens if no proof or the wrong key is sent?

Configurations can exist that focus on protecting refresh tokens while access tokens remain Bearer. In that case, do not describe the API as having sender-constrained access tokens simply because part of the flow uses DPoP.

## 10. API-to-API Calls and Token Exchange

A token bound to the original application's key can be verified by the first API, but that API lacks the application's private key to generate a new proof for a downstream API.

This is a critical constraint in service-chain design. Do not distribute the client's private key to downstream backends just to keep forwarding tokens.

If downstream calls are needed, choose a supported, bounded authorization model: token exchange under appropriate conditions, a dedicated service identity where semantically accurate, or an explicit delegation profile. Actions on behalf of a user must be distinguished from actions performed by a service on its own.

Keycloak's DPoP documentation sets specific conditions for Standard Token Exchange with a bound subject token, including client relationships and key-matching proofs. Do not assume an arbitrary backend can exchange a DPoP token received from another client. [DPoP with Standard Token Exchange](https://www.keycloak.org/securing-apps/dpop).

## 11. What DPoP Does Not Replace

| Control | Why is it still required? |
|---|---|
| TLS | Protects transport and server authenticity; DPoP does not replace a secure channel |
| PKCE and OIDC flow protections | Protects stages and bindings specific to the authorization code flow |
| Client authentication when required | Proves client identity per contract; key possession proof does not replace every method |
| Issuer/audience checks | Establishes trusted origin and intended token target |
| Resource authorization | A token with the right key does not authorize all operations or tenants |
| Browser/device protection | Malware can abuse signing capability or act within a valid session |
| Not logging tokens/keys | Reduces data exposure surface and supports defense in depth |
| Business idempotency | A new proof does not prove a business operation has not already occurred |

DPoP also does not turn a public client into a confidential client. Client type and secret-holding capability must still be analyzed per deployment platform.

## 12. Minimum Test Matrix

| Case | Scenario | Expected per DPoP-required profile |
|---|---|---|
| D01 | Valid flow with matching token and proof | Authorized access succeeds |
| D02 | Bound token only, missing proof | Rejected |
| D03 | Proof signed with a different key | Rejected |
| D04 | Corrupted proof signature or disallowed algorithm | Rejected |
| D05 | Mismatched HTTP method or URI | Rejected |
| D06 | Proof too old or outside allowed window | Rejected per policy |
| D07 | Replaying the same proof, including to a different node | Handled properly by configured replay protection |
| D08 | Proof bound to a different access token | Rejected |
| D09 | Nonce missing/wrong/expired acceptance condition | Challenged or rejected per protocol; never downgraded to Bearer |
| D10 | Bound token presented as Bearer | Binding is not bypassed |
| D11 | Valid token/proof but wrong audience or permission | Rejected |
| D12 | Right general permission but wrong tenant/resource | Rejected |
| D13 | Refresh with matching key, wrong key, and no proof | Behavior matches refresh configuration exactly |
| D14 | Key loss or rotation | Proper recovery path exists, no bypass |
| D15 | Traversal through proxy, TLS termination, and public URL | Verifies public URI accurately, does not trust spoofed headers |
| D16 | Replay store or clock failure | Alerting and behavior follow designed policy |
| D17 | Retrying a state-changing operation | Does not execute business operation multiple times unintentionally |

Test cases must run against the exact client, Keycloak, and resource server versions. Passing a token endpoint test does not prove APIs verify DPoP.

## 13. Phased Rollout and Safe Observability

A rollout path may include:

1. Build the support matrix and finalize the required profile.
2. Pilot on representative clients/APIs, including rejection cases.
3. Verify URL, nonce, replay, and refresh behavior across the real topology.
4. Prepare key management, key-loss support, and telemetry.
5. Migrate a controlled group of clients; monitor errors step by step.
6. Enable strict enforcement at ready boundaries.
7. Remove transition paths allowing downgrade once deadlines expire.

Do not enable an optional setting and assume all clients have migrated. During overlap periods, know which endpoints or clients still accept Bearer and why.

Telemetry should record normalized error categories such as missing proof, key mismatch, invalid URI/method, expired, or replay per component capability. Log version, client, realm, and an independent correlation ID appropriately; never log access tokens, proof JWTs, cookies, or private keys.

A proof does not have the same lifetime as an access token, yet it remains sensitive protocol data and can enable replay within the acceptance window. Avoid logging raw proofs merely for diagnostics.

## 14. Readiness Decision Criteria

- Supported versions and profiles are documented for every component.
- Token and proof binding are verified at protected resources.
- No path accepts a bound token while skipping proof of possession.
- Public URIs, proxies, and clocks are verified.
- Replay protection operates across the committed cluster and topology scope.
- Refresh, key loss, rotation, and re-authentication procedures are tested.
- APIs continue checking audience, permissions, and tenant.
- Logs and artifacts contain no tokens, proofs, or private keys.
- Limitations such as XSS, compromised devices, and unautomated areas are openly documented.

DPoP adds a check that ordinary bearer tokens cannot answer on their own: can the party presenting the token use the key bound to it? That answer is only valuable when the client, Keycloak, and resource server each execute their part under a verified profile.