# Verifying Whether Sessions or Tokens Created by a New Version Are Readable by the Old Version

In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, login session and token compatibility is a critical requirement when multiple application versions run concurrently during Rolling Update, Canary, or Blue-Green deployments. A new version may issue sessions or tokens in a new format; if the old version cannot read, verify, or process that data, subsequent requests can fail when a load balancer routes the user to an old instance. The same situation occurs on rollback: the old version starts back up while sessions created by the new version during the release are still valid.

Therefore, you must explicitly verify the question: **are sessions or tokens created by the new version accepted and processed correctly and safely by the old version?** Verification must cover storage format, cookies, claims, signatures, encryption keys, revocation state, expiration, and permission changes. Checking only that the new version can read its own new tokens is not enough.

## 1. Why Can Sessions and Tokens Break Across Version Changes?

A login session can cross multiple components and outlive a single deployment:

1. A user logs in through version `v2`.
2. `v2` creates a cookie or token and may write session state to Redis, a database, or a session store.
3. The load balancer routes the next request to a `v1` instance.
4. `v1` receives the cookie/token and reads the session to authenticate the user.
5. If structure, claims, signing algorithms, keys, or business rules are incompatible, `v1` may reject the session or misinterpret the user's permissions.

This commonly arises in scenarios such as:

- Rolling Updates with old and new Pods serving concurrently.
- Canary routing only part of requests to the new version while subsequent requests go back to stable.
- Blue-Green keeping both environments running and potentially shifting traffic back to the old environment.
- Rollback after the new version has issued cookies, access tokens, refresh tokens, or written new sessions.
- Old-version workers or API gateways reading auth data created by a newer service.

Sticky sessions can reduce how often requests cross versions, but they do not solve compatibility. Users can switch nodes, drop connections, fail over, or return to the old version after rollback. Design sessions and tokens to remain compatible even when requests are served by any supported version.

Among the module's four strategies, Rolling Update and Canary create situations where two versions process requests concurrently; Blue-Green can shift traffic back to the previous environment; and even Recreate requires checking old sessions/tokens when the new version starts up or on rollback. Regardless of how workloads are replaced, sessions and tokens typically outlive a deployment, so auth data contracts must hold across the entire release and recovery window.

## 2. Distinguishing Backward Compatibility and Forward Compatibility

During transition, both compatibility directions matter:

- **Backward compatibility:** the new version can read and process sessions/tokens created by the old version.
- **Forward compatibility:** the old version can read and process sessions/tokens created by the new version. This is the critical compatibility direction for mixed-version runs and rollbacks.

In rollouts where two versions coexist, test both directions. During rollback, forward compatibility is especially crucial because the old version may have to process sessions/tokens issued by the new version during the release.

| Created By | Read By | Verification Question |
|---|---|---|
| `v1` | `v1` | Does the existing flow still work properly? This is the baseline |
| `v1` | `v2` | Can the new version read old sessions/tokens during rollout? |
| `v2` | `v2` | Can the new version read data it created itself? |
| `v2` | `v1` | Can the old version read new data during mixed-version execution or rollback? |

Do not test only the first three cells. The `v2 → v1` cell is the direct test for this lesson's requirement.

## 3. Identifying Where Sessions and Tokens Are Stored and Transmitted

Before testing compatibility, map all components involved in authentication:

| Component | Example | Risk When Changing Versions |
|---|---|---|
| Browser cookie | Session ID, JWT, signed or encrypted cookie | Name, format, attributes, algorithm, key, or payload changes |
| Server-side session store | Redis, database, distributed cache | Schema, serialization, key prefix, TTL, or data type changes |
| Access token | JWT or opaque token | New claims, audience/issuer, scopes, signing keys, or introspection changes |
| Refresh token | Long-lived token or rotation family | Used state, token family, reuse detection, or hash format differences |
| CSRF token | Token bound to session/cookie | Generation, signing, session binding, or validation changes |
| Gateway/service mesh | Token validation, JWKS cache, auth policy | Key caches, issuer/audience, or policies inconsistent across versions |
| Signing/encryption keys | HMAC secret, private/public key, encryption key | Key IDs, algorithms, overlap windows, or key access permissions incompatible |

One system may use a cookie containing only a session ID while session data lives in Redis; another may store a JWT in a cookie; yet another may encrypt the entire session payload client-side. Inspect the actual architecture rather than assuming every session is a JWT or every token lives in a database.

## 4. Server-Side Session Format Compatibility

### 4.1. Schema and Serialization

A session store typically holds fields like:

```json
{
  "schema_version": 1,
  "user_id": "user_123",
  "issued_at": "2026-11-30T10:00:00Z",
  "expires_at": "2026-11-30T18:00:00Z",
  "roles": ["customer"],
  "locale": "vi-VN"
}
```

Suppose `v2` adds `device_trust`, replaces `roles` with an object structure, or changes timestamps from integers to strings. If `v1` uses a rigid parser or assumes fields are always present, sessions created by `v2` can cause `v1` to fail deserialization.

Compatibility rules to apply:

- When adding fields, the old version must ignore unknown fields if they are not required for security decisions.
- New fields should have explicit defaults when reading old sessions.
- Do not change the data type or meaning of existing fields while the old version still needs to read them.
- Do not remove or rename fields until all old versions are retired.
- Serializers should intentionally handle missing fields, extra fields, and null values.
- If using enums, the old version needs a safe fallback for new values; never automatically map an unknown state to higher privileges.

### 4.2. Schema Versioning

You can add `schema_version` so parsers know how to read the session structure. However, adding a version field alone does not create compatibility. The old version still needs to understand new versions or have a tested conversion mechanism.

Example strategy:

1. `v1` reads schema 1.
2. `v2` is released with the ability to read schemas 1 and 2, while initially still writing schema 1.
3. Only after confirming all instances can read schema 2 or old versions are gone is writing schema 2 enabled.
4. Remove schema 1 support only after the rollback window closes and schema 1 sessions have expired or migrated.

If rollback to `v1` is required, delay enabling schema 2 writes until `v1` can read schema 2 or you have confirmed no schema 2 sessions need to be handled during the rollback window.

### 4.3. TTL and Key Namespaces

Changing the session key prefix, Redis database, namespace, or TTL can prevent the old version from finding sessions even when the payload remains compatible. Verify:

- Both versions use the same store, namespace, and key format during the transition.
- Session TTL is not shortened unexpectedly.
- The old version can read sessions created in another region or node.
- Cache eviction or serialization failures do not cause mass session loss.
- Session migrations can be re-run safely without losing active session data.

## 5. Cookie, JWT, and Opaque Token Compatibility

### 5.1. Cookies Containing Session IDs or Payloads

Cookies may carry a reference ID to a session store or a signed/encrypted payload. When changing cookies, check:

- Cookie name, domain, path, and `Secure`, `HttpOnly`, and `SameSite` attributes.
- Payload serialization and field ordering/formatting.
- Signing or encryption algorithms.
- Key IDs and keys used by the old version to verify/decrypt.
- Expiration, refresh mechanics, and cookie revocation.

Renaming a cookie can make `v1` miss the new cookie even though the contents are completely valid. If renaming is necessary, roll out a phase that reads both old and new names before switching writes, while avoiding creating two independent sessions or widening the attack surface.

### 5.2. JWTs and Claims

JWTs typically consist of header, payload, and signature. When `v2` mints a new JWT, `v1` must verify the signature properly and handle the required claims.

Fields to verify:

- `iss` (issuer): does the old version trust the new token's issuer?
- `aud` (audience): was the token issued for the right service/resource?
- `sub`: does the subject identifier keep the same meaning and format?
- `exp`, `nbf`, `iat`: are expiration, not-before, and issued-at times handled consistently?
- `scope`, `roles`, `permissions`: has the representation of permissions changed?
- `kid`: can the old version fetch the corresponding public key or secret?
- Custom claims: does the old version safely ignore unknown claims?

Adding non-critical claims is often compatible if parsers ignore unknown claims. However, if `v2` adds a mandatory claim to restrict permissions or bind a tenant, `v1` ignoring that claim could make an incorrect authorization decision. In that case, do not treat ignoring the claim as safe compatibility; preserve permission rules both versions understand, or do not issue new tokens until the old version is gone.

Never relax signature, issuer, audience, expiration, or algorithm checks just to "make new tokens readable by the old version." Never accept `alg=none`, never blindly trust the algorithm header from the token, and never bypass signature verification failures. Compatibility must be achieved through proper key management and token contracts, never by weakening authentication.

### 5.3. Opaque Access Tokens and Introspection

Opaque tokens are typically random strings; resource servers call an authorization server or introspection endpoint to obtain status, subject, scopes, and expiration. Verify:

- The old version can reach the active introspection endpoint.
- The new response schema still includes fields required by the old version.
- New fields are handled according to security policy.
- Introspection caching and revocation propagation do not leave revoked tokens accepted too long.
- Old services hold valid permissions and credentials to verify tokens.

If `v2` changes the endpoint or response schema, keep the old endpoint and compatible responses throughout the mixed-version/rollback window.

### 5.4. Refresh Token Rotation

Refresh tokens typically have long lifetimes and may rotate on every use. If `v2` changes the token family structure, consumed state, or hash storage, `v1` may reject new refresh tokens or fail to detect token reuse.

Check:

- Does `v1` recognize refresh tokens minted by `v2`?
- Do token family IDs, parent/child relationships, and rotation states share the same meaning?
- Do concurrent refreshes from two devices create race conditions?
- Do reuse detection and revocation behave consistently across both versions?
- Can rollback lose rotation state or accidentally re-accept revoked tokens?

## 6. Managing Signing and Encryption Keys Across Versions

A common mistake is `v2` starting to sign tokens with a new key while `v1` knows only the old key. Users log in on `v2` successfully, but the next request hitting `v1` gets a 401 because signature verification fails.

### 6.1. Safe Key Rotation Sequence

For asymmetric signing (private key signs, public key verifies), the standard sequence is:

1. Distribute the new public key and `kid` to all active verifiers, including `v1`.
2. Confirm all verifiers have loaded and trust the new public key; check JWKS caches and refresh intervals.
3. Switch signers to the new private key while continuing to publish the old public key while old tokens remain valid.
4. Monitor token verification for both keys across all versions.
5. Remove the old public key only after tokens signed with it have expired or been revoked and no verifiers need it.

For HMAC, versions must share the corresponding signing/verification secrets. Secrets must be distributed via a secret manager with restricted read permissions and never embedded in images, manifests, or logs. When using multiple keys, use a clear key ID or key selection mechanism; do not arbitrarily trial-decrypt/verify across a list of keys, which raises risk and cost.

### 6.2. Encryption Keys for Cookies and Sessions

If cookies or session payloads are encrypted, the old version must be able to decrypt data encrypted by the new key during the compatibility window. You can use an encrypt-with-new, decrypt-with-old-and-new pattern during transition, but only when the implementation supports it and key management is controlled.

Do not remove the old decryption key before cookies/sessions encrypted with it expire or are migrated. Nor should you keep old keys forever; set a removal deadline and verify no data still needs decryption with that key.

## 7. Expand-Migrate-Contract Workflow for Sessions and Tokens

A safe workflow separates rolling out read capability from enabling new writes.

1. **Expand — extend read capability:** release versions capable of reading both old and new formats while keeping writes on the old path.
2. **Deploy readers — update consumers:** roll out new parsers, verifiers, and keys to every service/region that reads tokens/sessions.
3. **Verify:** cross-test `v1 → v2` and `v2 → v1`, verifying keys, claims, TTL, revocation, and fallbacks.
4. **Switch writers:** only after all necessary readers are compatible, allow `v2` to write the new schema/claims/token format.
5. **Observe:** monitor parse errors, 401/403s, session lookup misses, refresh failures, and abnormal logout rates.
6. **Contract — remove old format:** only after the rollback window closes, old sessions/tokens expire, and no old consumers remain, remove old format support or old keys.

If rollback to `v1` is still required, defer switching writers until `v1` can read the new format. Another option is to keep writing the old format throughout the entire rollback window, even if `v2` already includes code supporting the new format.

## 8. Version Compatibility Test Matrix

Tests must generate real data using one version and pass it to the other version to read. Do not rely solely on hand-crafted mock JSON, as that can miss signatures, cookie attributes, serialization quirks, or store state.

| Created By | Read By | Expected Result | Purpose |
|---|---|---|---|
| `v1` | `v1` | Success | Baseline |
| `v1` | `v2` | Success, preserving subject/permissions/TTL | Backward compatibility |
| `v2` | `v2` | Success | New flow reads its own data |
| `v2` | `v1` | Success and no privilege escalation | Forward compatibility, rollback focus |

Each cell should cover:

- Newly created sessions, older valid sessions, and nearly expired sessions.
- Users with one role, multiple roles, no roles, and new roles unknown to the old version.
- Missing, invalid-signature, expired, revoked, or tampered cookies.
- JWTs signed with old and new keys, valid/missing `kid`, and mismatched issuer/audience.
- Added, missing, or type-changed custom claims.
- Fresh refresh tokens, already-used refresh tokens, revoked token families, and concurrent refresh requests.
- Session store disconnects, stale caches, or deserialization errors.
- Requests routed across multiple Pods/regions without relying on sticky sessions.

Passing is not just HTTP 200. Verify exact subject, tenant, scopes, roles, expiry, and revocation status. An old version that reads a token yet accidentally grants extra permissions is a severe security bug.

## 9. Testing in Rolling Update, Canary, and Blue-Green

### 9.1. Rolling Update

While `v1` and `v2` run together, create a session on a `v2` Pod, then send the next request to a `v1` Pod. Repeat in reverse. Do not enable sticky sessions in compatibility tests because they mask mixed-version bugs.

### 9.2. Canary

A user may be routed to canary on login and to stable on the next request. Verify that cohort assignment and routing do not invalidate sessions or tokens. Measure 401/403 rates, parse errors, refresh failures, and re-login rates separately by version.

### 9.3. Blue-Green

Create sessions/tokens on Green, switch routing back to Blue, and verify Blue can read them. Then create sessions on Blue and switch to Green to verify the reverse direction. If both environments share a store or keys, verify consistent configuration and no stale JWKS/session caches.

### 9.4. Rollback

Rehearse rollback after `v2` has created new sessions/tokens and performed refreshes or session state mutations. Verify the old version reads the new data, revokes tokens properly, and does not reuse refresh tokens already marked consumed. Never rehearse rollback only before any user has logged into `v2`; that fails to test the real risk.

## 10. Practical Example: New JWTs Must Be Verifiable by the Old Version

Suppose `v1` signs JWTs using a key with `kid: key-2025`, and `v2` is preparing to switch to `kid: key-2026`. If `v2` issues new tokens before `v1` knows the new public key, subsequent requests may be rejected by old Pods.

**Step 1 — Prepare verifiers.** Update configuration/JWKS so both `v1` and `v2` know public keys `key-2025` and `key-2026`. Wait for all instances to fetch the new key; check cache refresh intervals and verification logs.

**Step 2 — Cross-test.** Mint a token with the `v2` signer using `kid: key-2026`, then send it to verification endpoints on both `v2` and `v1`. Confirm both validate signature, `iss`, `aud`, `exp`, `nbf`, `sub`, and permissions identically.

**Step 3 — Switch signer.** Only after all verifiers have loaded the new key, switch `v2` to sign with `key-2026`. Retain public key `key-2025` to verify old tokens for as long as they remain valid.

**Step 4 — Rehearse rollback.** Mint a token on `v2`, then route requests to `v1`. If `v1` verifies successfully and authorization stays unchanged, continue testing refresh and revocation. If it fails, halt the signer switch or route traffic back to the stable version; never disable signature checks as a temporary workaround.

**Step 5 — Retire the old key.** Remove `key-2025` only after tokens signed with it have expired or been revoked, verifier caches have updated, and no rollback procedure requires verifying old tokens.

## 11. Post-Release Observability and Alerting

Segment metrics by the version that created the token and the version that read it if possible. Key signals to watch:

| Metric | Anomaly Signal |
|---|---|
| Login success/failure by version | Users log in on `v2` but fail on `v1` |
| Token verification failures by `kid`/algorithm | Old verifier lacks new key or algorithm |
| Session deserialization errors | New schema unsupported by old parser |
| Session lookup misses | Mismatched key prefix, namespace, or store |
| 401/403 by version/region | Mixed-version auth or authorization inconsistency |
| Refresh failures / reuse detection | Incompatible token rotation or token family |
| Unexpected logouts | Cookies/sessions rejected or lost after traffic shift |
| Revocation propagation delay | Revoked tokens still accepted by some instances |

Never log or emit raw tokens, cookies, or session payloads in logs or metrics. Use request IDs, `kid`, schema versions, and standardized error codes for diagnosis. Alert when auth failure rates rise above baseline, while distinguishing normal token expirations from version-induced verification errors.

## 12. Checklist Before Expanding Rollout

- [ ] Mapped cookies, session stores, access tokens, refresh tokens, CSRF tokens, and related keys.
- [ ] Identified which formats old and new versions can read and write concurrently.
- [ ] Tested sessions/tokens created by `v2` being read by `v1` in mixed-version and rollback scenarios.
- [ ] Tested `v1 → v2` to ensure backward compatibility.
- [ ] Schemas are versioned or follow compatible field-addition rules; parsers handle missing/extra fields safely.
- [ ] Cookie names/attributes, JWT claims, issuer/audience, and token TTLs are not altered unexpectedly.
- [ ] New signing/encryption keys are distributed to old verifiers before signers begin using them.
- [ ] Old keys are retained long enough for active tokens and the rollback window.
- [ ] Refresh rotation, revocation, and concurrent refreshes are cross-tested.
- [ ] Tests do not rely on sticky sessions; requests cross multiple instances/regions.
- [ ] Dashboards track logins, 401/403s, parse errors, key IDs, session lookups, and refreshes by version.
- [ ] Plans exist to halt rollout, keep old writer formats, or roll back if the old version cannot read new data.
- [ ] Contract/delete old formats and keys only after the rollback window closes and old data is no longer needed.

Session and token compatibility must be proven using real data created by the new version and handed to the old version to read. When both versions accurately verify identity, permissions, expiration, and revocation state, the team has a safe foundation to proceed with Rolling Update, Canary, Blue-Green, or rollback. Never compromise security checks for compatibility; adjust schemas, readers, key distribution, and writer cutover order before expanding a release.
