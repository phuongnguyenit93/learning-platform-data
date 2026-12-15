# Token Signing Key Rotation

## 1. Why Rotate Signing Keys?

An Authorization Server typically signs JWT access tokens with a private key. A Resource Server uses the corresponding public key to verify the signature. Over time, keys need to be replaced due to cryptographic policy, key lifetime limits, internal control requirements, algorithm changes, or suspected key compromise.

**Signing key rotation** is the operational process of introducing a new key pair, switching token signing to the new key, maintaining verification capability for still-valid tokens signed with the old key, and then retiring and removing the old key according to plan. This is an operational procedure that directly affects token authentication across the entire system.

If Resource Servers do not receive the new public key before tokens signed with it appear, they may reject valid tokens. If the old public key is removed too early, unexpired old tokens will be unexpectedly rejected. If the old private key has been compromised, continuing to accept signatures from that key may allow an attacker to forge tokens. Therefore, the process must simultaneously address availability, integrity, and incident response capability.

This lesson focuses on JWT signing keys in OAuth 2.0/OIDC, particularly the model of publishing public keys via JWKS. Opaque tokens may not require JWT signature verification at the Resource Server; rotation mechanisms for data-store keys, encryption keys, or TLS keys have separate lifecycles and require their own corresponding procedures.

## 2. Components and Terms to Distinguish

| Component | Role | What Must Be Protected |
| --- | --- | --- |
| Signing key pair | Private/public key pair used to sign and verify JWS | The private key must be strictly protected; the public key may be published. |
| Private signing key | Creates signatures for new JWTs | Only the Authorization Server or KMS/HSM is allowed to sign; restrict permissions and record audit logs. |
| Public verification key | Verifies JWT signatures | Only trust keys fetched from a trusted source bound to a configured issuer. |
| `kid` | Key ID in the JOSE header used to select a key | Must be unique within the key set/issuer scope per policy; not proof of trust. |
| JWKS | JSON Web Key Set containing JWKs, usually public keys | The endpoint must be protected with TLS and bound to a trusted issuer. |
| KMS/HSM | Service or hardware device that manages and performs cryptographic operations | Permissions to create, activate, sign with, disable, and delete keys must be controlled. |
| Key cache | Local copy of JWKS/public keys at a Resource Server or verification library | TTL and refresh mechanisms directly affect key rollout and revocation. |

A JWT may have an illustrative JOSE header:

```json
{
  "alg": "RS256",
  "kid": "signing-key-2026-02",
  "typ": "at+jwt"
}
```

`alg` specifies the signature algorithm according to the configured profile; `kid` helps locate the corresponding public key. The verifier must maintain an allowlist of trusted algorithms and issuers. Do not use an arbitrary algorithm or key-loading URL from the token header as a basis for trust. Do not accept `alg=none`, algorithms outside the allowlist, or confuse signing keys/algorithms with encryption keys/algorithms.

`kid` is only an index. An attacker can craft a JWT with any `kid`; the verifier must still fetch keys from the JWKS configured for the issuer, verify the signature, and validate `iss`, `aud`, expiration, and other constraints. Do not fetch `jku` or `x5u` from untrusted JWT headers.

## 3. Key Lifecycle Model

A signing key should transition through controllable and auditable states:

```mermaid
stateDiagram-v2
    [*] --> Created: Create key pair in KMS/HSM
    Created --> Published: Publish public key in JWKS
    Published --> Active: Switch signer to new key
    Active --> Retiring: Stop signing new tokens
    Retiring --> Retired: Old tokens expired and caches converged
    Retired --> Destroyed: Delete/disable private key per policy
    Active --> Revoked: Suspected or confirmed compromise
    Published --> Revoked: Insecure key detected before activation
    Revoked --> Destroyed: Incident handled and audit preserved
```

The states above are an illustrative operational model; state names in a KMS or key management system may differ. The key distinction is between **actively used for signing**, **used only to verify old tokens**, and **revoked**.

During a normal transition period, JWKS may contain both the old and new keys:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "kid": "signing-key-old",
      "n": "<public-modulus-base64url>",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "kid": "signing-key-new",
      "n": "<new-public-modulus-base64url>",
      "e": "AQAB"
    }
  ]
}
```

The example shows only the public parameters of an RSA JWK. JWKS publishes public keys, not the RSA private exponent or private key material. For EC, a JWK has corresponding public parameters such as `crv`, `x`, and `y`. Structure and parameters must conform to the chosen key type and algorithm.

## 4. Planned Rotation Procedure

Planned rotation should follow ordered steps. For example, the system is currently signing with `K1` and wants to switch to `K2`.

### Step 1: Build an Inventory and Determine the Transition Window

Before creating a new key, identify:

- Which issuer uses the key and its corresponding JWKS endpoint.
- Which Resource Servers, gateways, service-to-service clients, and external integrators verify tokens.
- Algorithm, key type, `kid`, key usage, and where the private key is stored.
- Longest access token lifetime, allowed clock skew, JWKS cache TTL, and cross-region propagation time.
- Whether any consumers statically pin public keys/certificates or do not support multiple simultaneous keys.
- Rollback plan, approvers, deployment window, and notification channels for dependent teams.

If a consumer cannot verify K1 and K2 simultaneously, resolve compatibility before switching the signer. Do not assume all JWT libraries automatically refresh JWKS in the same way.

### Step 2: Create K2 in KMS/HSM

Create a new key pair with the algorithm and key size specified by approved cryptographic policy. Prefer non-exportable private keys if the platform supports them. Grant signing permissions only to the Authorization Server identity; key administration, activation, and deletion permissions should be appropriately separated.

Record non-secret metadata: `kid`, algorithm, key type, creation time, owner, intended use, state, and configuration version. Do not write private keys or secrets into configuration files, source code, tickets, or logs.

### Step 3: Publish Public Key K2 Before Signing

Add public key K2 to JWKS while K1 remains published. Do not switch the signer to K2 yet. Wait for regions, CDNs, proxies, and Resource Servers to fetch the updated JWKS according to their caching mechanisms.

Inspect JWKS from the perspective of key consumers: K2 appears with the exact `kid`, key type, and algorithm; K1 is still present; no private material is present; the endpoint uses TLS; and issuer metadata points to the correct JWKS URI. If caches are present, verify consumers have refreshed or proactively trigger a refresh before cutover.

### Step 4: Switch the Signer to K2

Once K2 is published and consumers can verify it, update the Authorization Server to sign new tokens with K2. New tokens must carry header `kid` set to K2. Old tokens signed with K1 continue to be verified using public key K1 during the transition period.

Perform a canary or controlled check: issue a test token, confirm `kid=K2`, verify the signature at representative Resource Servers, and validate `iss`, `aud`, `exp`, scope, and token profile. Monitor for `unknown kid` errors, signature validation failures, JWKS fetch latency, and token endpoint error rates.

### Step 5: Retain K1 to Verify Old Tokens

Do not remove public key K1 immediately after stopping signing with K1. Tokens signed right before cutover may remain valid until `exp`. Keep K1 in JWKS at least until:

```text
K1 removal time >= last K1 signing time
                   + maximum token lifetime
                   + allowed clock skew
```

In addition, account for propagation delay, caching, and consumer refresh behavior. The formula is a minimum bound based on token lifetime; the actual schedule must also consider special consumers and operational policy. If tokens have different TTLs by client/resource, use the largest TTL that could actually be signed with K1.

### Step 6: Retire K1 and Complete the Rotation

When no valid tokens still require K1, consumers have converged, and the rollback window has ended, remove public key K1 from JWKS. Then disable or destroy private key K1 according to KMS/HSM procedures and retention policy. Retain necessary metadata/audit records for auditing; do not keep copies of the private key merely for rollback convenience if policy requires destruction.

Re-check JWKS across regions, confirm new tokens still verify, expired K1 tokens are rejected, and no signer is still using K1. Close the change record with timestamps, operator, approvals, results, and exceptions.

## 5. Example Timeline for Switching from K1 to K2

Assume a maximum access token TTL of 10 minutes, clock skew of 1 minute, and JWKS cache TTL of 5 minutes. The milestones below are illustrative only:

| Time | Action | Result to Confirm |
| --- | --- | --- |
| T0 | Create K2 in KMS/HSM | K2 has valid metadata, signing permissions, and audit trail. |
| T1 | Publish K1 + K2 in JWKS | Consumers can fetch public key K2 before cutover. |
| T2 | Switch signer to K2 | New tokens have `kid=K2`; old K1 tokens still verify. |
| T2 to T2+11 min | Keep both public keys | The last K1 token remains within TTL + skew bounds. |
| After T2+11 min and once caches/consumers converge | Remove K1 from JWKS | K1 tokens have expired; K2 continues operating. |
| After confirmation | Disable/destroy private K1 per policy | Signing with K1 is no longer possible; audit is stored. |

In practice, K1 removal may need to be later due to caching, third-party consumers, or longer-TTL tokens. Do not use cache TTL alone as the retention window for old keys; the core condition is that all tokens signed with K1 have expired and all verifiers hold consistent key state.

## 6. Handling JWKS Cache and `kid` Errors

Resource Servers typically cache JWKS to avoid calling the endpoint on every request. Caching improves performance and availability during transient JWKS endpoint failures, but it also introduces delay when adding or revoking keys.

Implementation principles:

1. Obtain the JWKS URI from trusted issuer configuration/metadata or statically managed configuration; never take an arbitrary URL from a JWT header.
2. Cache per issuer and apply a bounded TTL; support refresh based on cache policy and operational events where available.
3. Upon encountering an unknown `kid`, perform at most a bounded JWKS refresh and retry verification. Rate-limit or coalesce refreshes so an attacker cannot trigger a request storm with fabricated `kid` values.
4. If no matching key is found after refreshing, reject the token. Do not fall back to an arbitrary key, skip signature verification, or accept a token just because its payload is readable.
5. During emergency revocation, have a mechanism to force cache refresh/invalidation or update a denylist/token state; merely removing a key from the origin JWKS does not guarantee cached verifiers stop trusting it immediately.

If the JWKS endpoint is unreachable, the decision to use cached keys or reject must be governed by risk level. A verifier may continue using cached keys for a bounded period to tolerate network outages; however, stale cache cannot be treated as sufficient for emergency revocation if that key has been compromised.

## 7. Emergency Rotation When a Private Key Is Compromised

Emergency rotation differs from planned rotation. If there is evidence or reasonable suspicion that private key K1 is compromised, an attacker can forge JWTs with arbitrary claims that verifiers will accept. In this situation, the priority is to **stop trusting K1 as quickly as possible**, even though valid tokens already issued with K1 may be rejected.

Reference response procedure:

1. Activate incident response; identify the issuer, `kid`, deployment regions, suspected exposure window, and scope of systems using K1.
2. Disable signing permissions for K1 at the signer/KMS/HSM; block any unauthorized workloads or identities from calling the key.
3. Generate or activate replacement key K2 from a trusted environment. Verify private key K2 and access permissions before issuing new tokens.
4. Publish K2, switch the signer to K2, and notify teams managing Resource Servers/gateways.
5. Remove/revoke K1 from JWKS and trigger verifier cache refresh/invalidation. If needed, deploy a denylist or token-version check to invalidate K1 tokens while caches converge.
6. Assess tokens and actions within the suspected exposure window: API access, sensitive scopes, forged tokens, data changes, and signs of persistence.
7. Consider invalidating sessions, refresh token families, or requiring users/services to re-authenticate based on impact scope. Rotating a signing key does not automatically revoke refresh tokens or session state.
8. Preserve evidence and audit logs, investigate the root cause of key compromise, remediate IAM/KMS controls, and close the incident only after verifying verifiers no longer trust K1.

During emergency rotation, immediate rejection of all JWTs signed with K1 may be necessary. This disrupts unexpired tokens, which is an acceptable consequence when forgery risk outweighs re-login/re-issuance cost. If some Resource Servers cannot refresh caches quickly, address them directly per the incident plan; do not declare a key fully revoked merely because the origin JWKS removed it.

## 8. Rollback and Conditions Where Rollback Is Forbidden

During a planned rotation, if K2 encounters a technical failure after cutover without signs of compromise, the signer can temporarily revert to K1 while K1 is still retained and private key K1 remains authorized. Already-issued K2 tokens still need the K2 public key for verification, so K2 must remain published in JWKS until K2 tokens expire or are handled per policy.

Do not roll back to K1 if K1 is suspected or confirmed compromised. In that case, switching the signer back to a compromised key restores token forgery capability. If K2 is faulty, create K3 or use a verified safe replacement key.

Before rolling back a planned rotation, confirm:

- K1 has not been revoked for security reasons and its private key remains in an authorized state.
- Public key K1 is still published and verifiers can verify with it.
- Public key K2 is retained to verify already-issued K2 tokens.
- The root cause of the K2 failure is isolated; the rollback is time-bounded and has an accountable owner.
- Monitoring for verification errors, token issuance, and cache refresh is active throughout.

## 9. Mandatory Post-Rotation Checks

| Check | Planned Rotation | Emergency Rotation |
| --- | --- | --- |
| New tokens have correct `kid` | K2 | K2 or safe replacement key |
| New public key present in JWKS | Before signer uses K2 | Immediately once ready to issue new tokens |
| Old K1 tokens | Verified until expiration | Rejected after verifiers receive revocation per incident plan |
| New K2 tokens | Verified at Resource Servers | Verified at Resource Servers |
| Unknown `kid` | Bounded refresh then fail closed | Emergency refresh/invalidate then fail closed |
| JWKS cache | Converges per TTL/rollout plan | Confirmed invalidation or emergency refresh |
| Old private key | Retired after token and rollback windows end | Disabled immediately; investigated and destroyed per incident policy |
| Audit | Record change, approval, and outcome | Record incident, actions, evidence, and impact scope |

Automated tests or canary checks should verify at least: tokens signed with K2 verify; unexpired K1 tokens still verify during planned overlap; expired K1 tokens are rejected; tokens with forged signatures are rejected; unknown `kid` does not trigger unbounded fetches; and after emergency invalidation, K1 tokens are rejected at in-scope verifiers.

## 10. Operational Metrics, Logs, and Alerts

Track rotation using telemetry with bounded labels. Example application metrics:

| Metric | Meaning | Appropriate Labels |
| --- | --- | --- |
| `jwt_signing_operations_total` | Token signing count | `issuer_class`, `kid_alias`, `outcome` |
| `jwt_signature_validation_failures_total` | Signature verification failures | `issuer_class`, `reason`, `verifier_class` |
| `jwks_refresh_total` | JWKS refresh count | `issuer_class`, `outcome`, `trigger` |
| `jwks_refresh_duration_seconds` | JWKS fetch latency | `issuer_class`, `outcome` |
| `jwt_unknown_kid_total` | Tokens with `kid` not found | `issuer_class`, `verifier_class` |
| `signing_key_state` | Key state per inventory | `issuer_class`, `kid_alias`, `state` |

`kid_alias` must be an operational identifier with controlled cardinality and contain no key material. Do not log private keys, access tokens, refresh tokens, or full JWTs. Do not use raw `kid` values from external tokens as metric labels if attackers can supply arbitrary values; classify as `known`, `unknown`, or map to an internal key catalog.

Alerts to consider:

- Signature validation failure rate rises after cutover.
- Spike in unknown `kid` or many distinct `kid` values in a short period.
- JWKS refresh failures, timeouts, or propagation delay exceeding plan.
- Signer still using K1 after cutover time.
- Signing operations using a retired/revoked key or non-allowlisted workload calling KMS/HSM.
- Key K1 still trusted by Resource Servers past removal deadline or after emergency revocation.

During investigation, use correlation IDs, issuer, key alias, and event timestamps. Do not ask operators to paste JWTs or private keys into tickets or chat to reproduce errors.

## 11. Access Control and Key Storage

Private signing keys are high-value assets. Required controls include:

- Store private keys in KMS/HSM or equivalent controlled secret stores; prefer non-exportable signing operations.
- Apply least privilege for service identities; Resource Servers only need public keys for verification, not permission to invoke signing operations.
- Separate permissions for key creation, activation, usage, disabling, and destruction under an appropriate governance model.
- Enable auditing for key operations, signer configuration, JWKS updates, and IAM permission changes.
- Establish approval workflows, dual control, or break-glass procedures for sensitive operations.
- Test backup, disaster recovery, and service restoration without creating unauthorized copies of private keys outside policy.
- Separate token signing keys from data encryption keys, TLS keys, refresh token encryption keys, or wrapping keys; do not reuse a single key across multiple purposes.
- Record creation date, activation date, signing stop date, retirement date, and acting person/identity.

Key rotation does not replace algorithm management. When algorithm transitions are needed, test verifier compatibility, allowlists, JWK metadata, and token profiles. Separate algorithm changes from routine rotation where possible to simplify root-cause isolation when errors occur.

## 12. Implementation Checklist

- [ ] Inventory of issuers, JWKS consumers, algorithms, `kid`, token TTLs, and cache TTLs is complete.
- [ ] New key is created in KMS/HSM with least-privilege access.
- [ ] New public key is published and received by verifiers before the signer uses it.
- [ ] New tokens use the new `kid`; verifiers still validate old tokens during the overlap period.
- [ ] Old public key is retained until old tokens expire plus clock skew and propagation/cache margins.
- [ ] Rollback uses the old key only if that key has not been compromised.
- [ ] Emergency rotation has mechanisms to disable the signer, invalidate caches, and reject affected tokens.
- [ ] Unknown `kid` is handled with bounded refreshes and fails closed if no key is found.
- [ ] Private keys never appear in JWKS, source code, logs, or CI artifacts.
- [ ] Metrics, alerts, and audit logs are sufficient to confirm cutover/retirement completion.
- [ ] Critical Resource Servers are tested with K1 tokens, K2 tokens, forged tokens, and unknown `kid`.

**Key takeaway:** Secure key rotation requires publishing the new public key before signing with the new private key, retaining the old public key long enough to verify unexpired tokens, and maintaining an emergency revocation path if a private key is compromised. JWKS state at a single endpoint does not prove all verifiers have updated; verify caches, consumers, and actual validation outcomes.

## References

- IETF, **RFC 7517 — JSON Web Key (JWK)**: key representation and JSON Web Key Set (JWKS). <https://www.rfc-editor.org/rfc/rfc7517>
- IETF, **RFC 7515 — JSON Web Signature (JWS)**: JOSE header and `kid` parameter. <https://www.rfc-editor.org/rfc/rfc7515>
- IETF, **RFC 7519 — JSON Web Token (JWT)**: JWT structure and registered claims. <https://www.rfc-editor.org/rfc/rfc7519>
- IETF, **RFC 8725 — JSON Web Token Best Current Practices**: algorithm, issuer, audience validation, and JWT implementation risks. <https://www.rfc-editor.org/rfc/rfc8725>
- IETF, **RFC 8414 — OAuth 2.0 Authorization Server Metadata**: Authorization Server metadata and discovery. <https://www.rfc-editor.org/rfc/rfc8414>
- IETF, **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens**: JWT access token profile. <https://www.rfc-editor.org/rfc/rfc9068>
