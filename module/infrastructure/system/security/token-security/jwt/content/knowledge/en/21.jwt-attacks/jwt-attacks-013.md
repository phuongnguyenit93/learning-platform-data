# Data Leakage via Errors, Logs, Compression, or Token Viewers

## 1. Where Can JWTs Leak Data?

JWTs are often treated as compact credential strings, yet throughout their lifecycle data can be copied or exposed unexpectedly: requests, responses, logs, traces, error reports, debugging tools, browsers, clipboards, support systems, and online utilities.

A JWT may carry identity details, tenants, roles, scopes, email addresses, account numbers, or internal metadata. Beyond payload data, the token itself may be a **bearer credential**: anyone capturing the token can attempt to use it within the scope and lifetime accepted by the Resource Server.

Common leak vectors:

- **Verification errors:** responses or stack traces leaking raw tokens, decoded payloads, sensitive claims, internal key names, or configuration details.
- **Logs and observability systems:** access logs, application logs, WAFs, API gateways, APMs, distributed traces, crash dumps, and SIEMs capturing `Authorization` headers or Cookies.
- **Compression:** ciphertext or response lengths leaking information about plaintext under certain side-channel attack models.
- **Token viewer tools:** tokens pasted into websites, browser extensions, debuggers, support tickets, chats, or unapproved utilities.
- **Endpoints and operational habits:** DevTools, HAR exports, screenshots, clipboard managers, shell histories, process arguments, and temporary files.

Distinguish two categories of exposed data:

1. **Claim contents:** may contain personal data or internal information.
2. **Credential token:** lets others exercise the subject's authority even if the payload holds no secret data.

**Principle:** never put tokens or sensitive claims where they are unnecessary; errors and telemetry should record only the minimum diagnostic info without leaking credentials.

## 2. JWT Signatures Do Not Conceal Payloads

### JWS Protects Integrity and Origin Only

JWTs are commonly represented using JWS Compact serialization:

~~~text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
~~~

Base64url is a data-representation encoding, not security encryption. Anyone possessing a JWS string can decode the protected header and payload without the signing key. Signatures detect tampering and verify against the proper key; they do not make claims confidential.

Example payload:

~~~json
{
  "iss": "https://identity.example",
  "sub": "user-123",
  "email": "person@example.test",
  "tenant_id": "tenant-17",
  "roles": ["admin"],
  "scope": "orders:read orders:write",
  "exp": 1893459600
}
~~~

If this is a JWS, anyone holding the token can read these values. Never put passwords, API keys, card numbers, business secrets, or unnecessary personal data into a payload merely because the JWT is signed.

### JWE Provides Confidentiality, Yet Remains Sensitive Data

JWE encrypts plaintext so only holders of the decryption key can read it. This protects contents in transit and across components lacking decryption keys, yet does not eliminate all risks:

- JWE Protected Headers are Base64url-encoded and remain readable; unprotected headers are unencrypted too.
- Parties holding the decryption key or endpoints after decryption can still write plaintext to logs.
- JWEs can still act as bearer credentials and be replayed if stolen.
- Ciphertext length and surrounding metadata can leak traits about messages.
- Token-viewing utilities with decryption access can expose contents if used unsafely.

JWE is not an excuse to pack arbitrary sensitive data into tokens. Minimize carried data and decrypt only at components that genuinely require those contents.

## 3. Leakage via Error Messages and Stack Traces

When a JWT is malformed, expired, fails signature checks, or violates policy, libraries and applications may generate detailed error information. Returning those details directly to clients or logging raw exceptions can leak sensitive data.

Unsafe response example:

~~~json
{
  "error": "invalid_token",
  "message": "Signature validation failed for token eyJhbGciOi...",
  "decoded_subject": "user-123",
  "expected_issuer": "https://internal-identity.example",
  "key_location": "vault/prod/signing/key-17"
}
~~~

This response leaks the token, subject, internal issuer, and key location. Some details also help attackers probe configuration or test how close a forged token came to passing.

### Never Echo Tokens or Claims in Responses

Client responses should use stable error codes and generic text, for example:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_token",
  "request_id": "req-7c91"
}
~~~

If a credential is valid yet lacks sufficient permissions, the API may return the appropriate authorization error per contract, typically `403`. Never reveal which claim was missing, which key was used, or which cryptographic check failed to an untrusted caller.

### Internal Details Still Require Control

Operations teams need root causes for troubleshooting. Use bounded reason codes and safe metadata logs, such as:

~~~text
TOKEN_MALFORMED
SIGNATURE_INVALID
ISSUER_NOT_TRUSTED
AUDIENCE_MISMATCH
TOKEN_EXPIRED
KEY_NOT_FOUND
CLAIM_PROFILE_INVALID
~~~

Reason codes need not include the token or full claims. Restrict log access, retention, and export capabilities. Keep stack traces inside controlled internal systems; never return raw stack traces to clients.

### Audit Overlooked Error Paths

Leaks can hide across many branches:

- Parser errors during Base64url decoding or JSON parsing.
- JWKS fetch or `kid` lookup failures.
- Signature/MAC verification or JWE decryption failures.
- Issuer, audience, expiration, and claim profile validation failures.
- Refresh token, token exchange, or introspection errors.
- Exceptions serialized by middleware, gateways, or error trackers.
- Debug pages intended only for staging accidentally exposed externally.

Audit every error branch to ensure none include raw tokens, payloads, key material, secrets, or personal data.

## 4. Leakage via Logs, Tracing, and Monitoring Systems

HTTP headers are commonly logged for request diagnostics. Full-header logging can silently capture credentials without operators realizing it.

Fields that must be treated as sensitive:

- `Authorization`, especially `Bearer` values.
- `Cookie` and `Set-Cookie`.
- `access_token`, `refresh_token`, `id_token`.
- `assertion`, `client_assertion`, and DPoP proofs.
- Request/response bodies containing tokens or claims.
- `sub`, `email`, `tenant`, `role`, or identifying fields per data policy.

### Logs Can Persist Across Many Systems

| Location | Example data that may be recorded |
| --- | --- |
| CDN / WAF | Request headers, cookies, rule matches, and request samples |
| API Gateway / reverse proxy | `Authorization` headers, cookies, upstream requests |
| Application logs | Raw tokens, decoded claims, exception messages |
| APM / distributed tracing | Header attributes, span tags, baggage, request snapshots |
| Error trackers | Local variables, stack traces, request context |
| SIEM / log warehouse | Log replicas, indexes, exports, investigation queries |
| Crash dumps / diagnostic bundles | Memory snapshots, objects holding tokens or plaintext |
| CI/CD and test reports | Test tokens, fixtures, environment variables, command outputs |

Scrubbing tokens from application logs is insufficient if the gateway or APM already captured them earlier. Audit the entire pipeline from ingress to storage and exports.

### Never Log Full Requests for Debugging Convenience

Settings like "log all headers" or "capture request/response bodies" may help brief debugging yet easily turn telemetry into a bearer credential store. Keep them off by default in production. When temporary capture is required, enforce approval, narrow scope, pre-write redaction, automatic expiry, and strict access controls.

## 5. Designing Safe Logging for JWTs

A strong approach is **allowlisting permitted log fields**, rather than logging everything and trying to scrub sensitive ones afterward.

### Useful Information to Log

Depending on data policy, logs may capture:

- Request/correlation ID.
- Timestamp, route, service, and region.
- High-level verification outcome and reason code.
- Token profile or credential type.
- Policy-permitted algorithm and `kid` if non-sensitive in your system.
- Token size in bytes, without the token value.
- JWKS/policy version or authorization decision version.
- Processing latency and response status code.

Not every system can log `iss`, `sub`, `kid`, or `tenant` in plaintext. Apply data classification and pseudonymization per policy.

### Data Not to Log

- Raw JWTs or JWEs.
- Refresh tokens and client assertions.
- Private keys, shared secrets, decrypted keys, or sensitive plaintext.
- Full claim sets.
- Unredacted `Cookie` headers.
- Request/response bodies containing credentials.
- Personal data unnecessary for investigation.

### Redaction Must Happen Before Writing

Example policy:

~~~text
Authorization     -> [REDACTED]
Cookie            -> [REDACTED]
Set-Cookie        -> [REDACTED]
access_token      -> [REDACTED]
refresh_token     -> [REDACTED]
client_assertion  -> [REDACTED]
~~~

Apply redaction at every layer capable of recording data: gateways, proxies, applications, APMs, error trackers, and support tools. Account for case-insensitive field names, repeated headers, nested structures, and how middleware converts headers into trace attributes.

Do not rely solely on a simple regex over log strings after data has already hit buffers, temporary files, or telemetry pipelines. Strip or mask sensitive values at the point of collection.

### Fingerprints for Correlation Without Storing Tokens

If you need to correlate whether multiple log entries involve the same token, compute a fingerprint via HMAC using a dedicated logging secret:

~~~text
tokenFingerprint = HMAC-SHA-256(loggingKey, rawToken)
~~~

Stable fingerprints aid investigations, yet still link token usage across events. Protect the logging key, restrict access to fingerprints, rotate the key, and enforce retention limits. Never treat raw token hashes as a full replacement for redaction; never expose fingerprints in public responses.

## 6. How Can Compression Create Information-Leaking Side Channels?

Compression shrinks data by exploiting repeated patterns. If a secret and attacker-controlled data enter the same compression stream, the compressed size can vary depending on how closely they match.

In certain attack models, an attacker supplies chosen inputs, observes response or ciphertext lengths, and gradually infers secret contents. This is the **compression side-channel** class; well-known examples include CRIME and BREACH in specific contexts.

Exploitation typically requires several factors together:

- A secret shares a compression context with attacker-controlled input.
- The attacker can trigger many requests or observe many responses.
- Compressed sizes are observable directly or via TLS record/response sizes.
- Enough signal exists to distinguish length variations from correct guesses.

Not every system enabling compression is automatically exploitable. Risk depends on where compression runs, what data is combined, input control, and size observability.

## 7. Compression in JWE and the `zip` Parameter

JWE can use the `zip` protected header parameter to compress plaintext prior to encryption. Example:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "zip": "DEF"
}
~~~

Here plaintext is compressed with DEFLATE before encryption under the selected JWE algorithm. Ciphertext remains cryptographically protected, yet ciphertext length reflects compressed plaintext length alongside protocol framing.

If an attacker can influence part of the plaintext and observe multiple ciphertext lengths, length differences can reveal information about secrets compressed alongside it. This warrants caution whenever compressing mixed secrets and attacker-controlled input.

RFC 8725 recommends avoiding compression of encryption inputs without adequate mitigations, because post-compression length can create side channels. For JWTs, do not enable `zip` by default merely to save a few bytes.

### Reducing Risk with JWE Compression

- Never enable `zip` merely to shorten tokens without a clear requirement and security review.
- Avoid compressing secrets together with attacker-controlled data.
- If a profile does not need compression, reject or stop issuing JWEs with `zip`.
- Where compression is mandatory, assess side channels under your threat model and apply mitigations.
- Bound decompressed plaintext size, compression ratio, and CPU/memory resources.
- Never assume encryption hides data lengths.

Compression does not replace data minimization. A shorter JWT is not necessarily a safer JWT.

## 8. HTTP Response Compression and BREACH-Style Risks

Another scenario occurs when an HTTP server compresses response bodies with gzip or Brotli before TLS transmission. If a response contains a secret such as a CSRF token or auth data while also reflecting attacker-controlled input, an attacker may observe response lengths across repeated probes.

This is the BREACH-related model. It differs from placing a JWT in an `Authorization` header. Risk stems from how responses are constructed and compressed, particularly when secrets and attacker input share the same compression context.

Mitigations to consider:

- Avoid compressing responses containing secrets when combined with attacker-controlled input.
- Separate secrets from reflectable, compressed response content.
- Avoid reflecting attacker input directly into responses carrying secrets.
- Use per-response randomized tokens/masks where compatible with the protocol.
- Rate-limit probes and monitor repetitive guessing patterns.
- Evaluate padding or length obfuscation only with clear awareness of its limits; padding provides no absolute guarantee.

TLS encrypts response contents without necessarily concealing sizes and transmission timing. Enabling HTTPS alone does not eliminate length-based side channels.

### Header Compression in HTTP/2 and HTTP/3

HTTP/2 uses HPACK and HTTP/3 uses QPACK to compress header fields. These differ from response-body compression and JWE `zip`. Credential-bearing headers must be treated sensitively: RFC 9113 forbids encoders from using indexed representations for `Authorization`; encoders must use the corresponding never-indexed representation. QPACK likewise provides never-indexed representations for sensitive fields.

Never-indexed encoding keeps `Authorization` values out of dynamic compression tables where they could be reused. It does not prevent applications, proxies, or APMs from logging headers, nor protect tokens once received by endpoints. Use protocol-compliant HTTP libraries and inspect proxy/gateway settings; never hand-roll header compression for credentials.

## 9. Decompression Limits and Resource Exhaustion Risk

Compression also creates availability risks. Small compressed inputs can expand into massive payloads or burn heavy CPU, causing memory or CPU exhaustion.

For JWE `zip` or any accepted compressed format, recipients must:

- Cap maximum ciphertext and plaintext sizes.
- Cap the decompressed-to-compressed size ratio.
- Cap decompression time/CPU.
- Stream decompression with output limits if supported by the library.
- Reject over-threshold data without continuing to parse claims.
- Never decompress content prior to JWE verification and cryptographic decryption.
- Test inflating bombs, truncated streams, and malformed inputs.

Never rely solely on wire token size. A small JWE can expand into huge plaintext on decompression.

## 10. Leakage via Websites and JWT Viewer Tools

Many utilities allow pasting JWTs to decode headers and payloads. Decoding helps during development, yet pasting real tokens into third-party websites or extensions introduces another data-processing party.

Risks include:

- The site sends the token to a backend or analytics service.
- Third-party JavaScript, ads, extensions, or compromised scripts read page contents.
- Tokens linger in browser history, cache, local storage, session restore, or crash reports.
- Clipboard managers retain copied token histories.
- Screenshots or screen recordings expose tokens and claims.
- Tokens remain archived in support tickets, chats, emails, or shared docs.
- Users confuse decoding with verification and assume a token is valid simply because its payload decodes cleanly.

Even when a website claims client-side-only processing, users are trusting all its JavaScript, dependencies, extensions, and live served version at that instant. Never paste production bearer tokens into public online tools.

### Decoding Is Not Verification

JWT viewers typically Base64url-decode and display JSON. Doing so does not verify:

- Signature validity.
- Trusted issuer.
- Correct audience.
- Unexpired or unrevoked status.
- Claim compliance with the API profile.
- Safety to accept the token.

Only a verifier configured with trusted keys, algorithms, and policies can make a valid verification decision. A token viewer is neither an Authorization Server nor a Resource Server.

## 11. Using Debugging Tools Safely

When analyzing JWTs, prefer isolated environments and test data.

### Safe Practices

- Use synthetic or test tokens minted specifically for non-production environments.
- To inspect structure, use copies with all sensitive values replaced and zero authentication validity.
- Prefer offline/local utilities vetted and approved by your organization.
- Verify whether a tool merely decodes or actually verifies; verification must use real public keys and policy.
- Never enter production private keys or shared secrets into websites, extensions, or unmanaged tools.
- Never leave tokens in URLs, query strings, shell command lines, or shared files.
- Purge tokens from clipboards, DevTools, HARs, screenshots, terminal transcripts, and tickets once done; handle synced copies under organizational data policies.
- Restrict access and retention on diagnostic bundles.

### Caution with Terminals and Scripts

Tokens passed as command-line arguments can enter shell history, process listings, audit logs, or tool outputs. Tokens in environment variables can also leak via crash dumps, debug endpoints, or process inspection depending on the platform.

For test automation, use secret managers or platform-supported secret injection; never hardcode tokens in scripts, repositories, CI variable logs, or recorded command transcripts. Temporary files require tight permissions, short lifetimes, and proper deletion; deleting a file does not guarantee backups or filesystem journals have no remaining copies.

## 12. Minimize Sensitive Data at Token Design Time

The most effective leak prevention is minimizing data requiring protection.

- Include only claims Resource Servers need to make decisions.
- Prefer stable, low-sensitivity identifiers over full user profiles.
- Never embed passwords, API keys, other refresh tokens, or secrets in claims.
- Avoid huge permission lists; consider server-side authorization lookups.
- Use narrow audiences and appropriate token lifetimes.
- Distinguish access tokens, ID tokens, assertions, and internal tokens by profile.
- Use JWE when confidentiality is genuinely required with proper decryption key management.
- Never treat JWE as license to log plaintext after decryption.
- Consider opaque/reference tokens when minimizing self-contained data or supporting centralized revocation.

If a claim is unnecessary for the recipient, omit it rather than including it out of convenience.

## 13. When Token Exposure Is Detected

Response depends on what leaked and the compromise scope.

### Single Access Token Exposed

- Identify issuer, subject, audience, scope, expiration, and usage scope.
- Revoke the token/session/token family if the system supports it.
- If immediate revocation is unavailable, assess risk over remaining lifetime and apply compensating restrictions.
- Check whether the refresh token was exposed; if so, revoke or rotate per policy.
- Inspect logs, traces, tickets, clipboards, HARs, and related copies.
- Do not rotate signing keys by default if the private signing key was not compromised.

### Private Signing Key or Shared Secret Exposed

This is far more severe than a single token leak:

- Disable usage rights for the compromised key/secret.
- Issue replacement keys and roll updates to verifiers on an emergency basis.
- Mark the compromised `kid` or key version revoked so verifiers reject associated tokens.
- Refresh JWKS/caches and confirm all regions enforce the updated state.
- Assess forged tokens that may have been minted during the compromise window.
- Revoke sessions or require re-authentication based on impact.

Valid signatures alone cannot separate real tokens from tokens forged with a compromised private key. Remediate the key's entire trust scope.

### Sensitive Claims Exposed While Token Is No Longer Usable

If a JWS payload held personal data, token expiration does not erase copied records. Assess data scope, copy locations, incident-notification obligations, and mitigations per data-protection policy.

## 14. JWT Leakage Prevention Checklist

**Errors and responses**

- Never echo raw tokens, decoded payloads, secrets, or key locations in responses.
- Use stable error codes and request IDs for internal lookup.
- Never return stack traces or raw exception messages to clients.
- Audit all parser, signature, JWKS, claim, and decryption error branches.

**Logs and telemetry**

- Redact `Authorization`, `Cookie`, `Set-Cookie`, token fields, and assertions prior to writing.
- Use allowlists for structured logging.
- Audit CDNs, WAFs, gateways, proxies, apps, APMs, tracing, SIEMs, and crash reporting.
- Keep full request/response capture disabled by default in production.
- Restrict access, retention, exports, and backups.
- Use HMAC fingerprints only when token correlation is genuinely required.

**Compression**

- Evaluate JWE `zip` and keep it off unless necessary.
- Never compress secrets together with attacker-controlled data in the same context when lengths are observable.
- Assess HTTP response compression under BREACH-style models.
- Cap decompressed size, compression ratio, and processing resources.
- Never assume TLS hides all size side channels.

**Tools and operations**

- Never paste production tokens into public online decoders, extensions, chats, or tickets.
- Use synthetic tokens and approved offline tools.
- Keep tokens out of URLs, shell history, command arguments, screenshots, and HAR files.
- Audit clipboards, browser DevTools, and diagnostic bundles.
- On token leaks, revoke credentials within scope; rotate signing keys only when keys/secrets are actually compromised.
- Test regularly to confirm tokens and claims stay out of logs and responses.

**Remember:** JWS payloads are readable despite valid signatures; JWE protects contents yet does not eliminate token theft, plaintext logging, or side channels. Error responses, logs, traces, compression, token viewers, and debug utilities can all become leak paths. Minimize claims, redact prior to writing, keep production tokens out of third-party tools, evaluate compression against your threat model, and maintain proper revocation workflows for compromised credentials.

### Reference Standards

- **RFC 7515 — JSON Web Signature (JWS):** JWS Compact structure and protected header/payload/signature.
- **RFC 7516 — JSON Web Encryption (JWE):** JWE encryption and the `zip` parameter for compression.
- **RFC 7519 — JSON Web Token (JWT):** JWT claims and token representation.
- **RFC 8725 — JSON Web Token Best Current Practices:** reducing risks when issuing and processing JWTs.
- **RFC 9110 — HTTP Semantics:** HTTP fields and message behavior.
- **RFC 9111 — HTTP Caching:** caching and risks around sensitive data in responses.
- **RFC 7541 — HPACK: Header Compression for HTTP/2:** HTTP/2 header compression mechanics.
- **RFC 9113 — HTTP/2:** handling sensitive header fields and rules against indexing `Authorization`.
- **RFC 9204 — QPACK: Field Compression for HTTP/3:** HTTP/3 header compression and never-indexed representations.
