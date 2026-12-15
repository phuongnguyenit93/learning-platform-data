# Message Authentication Codes

## 1. What Problem Do MACs Solve?

A Message Authentication Code, abbreviated MAC, is an authentication value computed from a message and a secret key. A party authorized to use the key verifies this value to detect messages altered or forged by a party lacking the ability to produce a valid MAC.

Simple model:

```text
T = MAC(K, M)

Verify(K, M, T) → ACCEPT or REJECT
```

Where:

- K is the secret key.
- M is the byte string to authenticate.
- T is the authentication tag.
- ACCEPT is meaningful only within the defined message, key, and contract scope.

MACs protect integrity and keyed message authentication. They do not encrypt content.

For security requirements design, the critical question is:

> Which bytes and which context must be authenticated before the system is permitted to use the message?

If one merely writes "add HMAC to requests," a system can still miss the body, tenant, purpose, or replay controls.

### 1.1. Business Example

A service receives an event:

```json
{
  "eventId": "event-example-010",
  "accountId": "account-example",
  "action": "DOCUMENT_PUBLISHED"
}
```

If the recipient trusts the body merely because the request hit the right URL, another party could send identical content. A valid MAC under the exact integration's key can serve as part of the message origin evidence.

Yet a valid tag does not prove the event is fresh, unprocessed, or allowed to affect any account. Those conditions must be specified separately.

### 1.2. Assets Typically Needing MACs

- Integrity of webhooks or messages.
- Context of an integration request.
- Metadata stored outside trusted zones.
- Data structures needing tamper detection.
- Content authenticated at the application layer across multiple components.

Not every case should use symmetric MACs. If multiple parties need public verification without being able to create messages, digital signatures may fit better. The choice must follow trust relationships and party permissions.

## 2. Distinguishing MACs, Hashes, Encryption, and Digital Signatures

| Mechanism | Key | Primary guarantee | Does not provide on its own |
|---|---|---|---|
| Unkeyed hash | No | Data digest | Authentication against parties able to alter both data and digest |
| MAC | Secret key | Keyed integrity and message authentication | Confidentiality, freshness, or business authorization |
| Confidentiality-only encryption | Key | Confidentiality per mechanism | No default data authentication |
| AEAD | Key and algorithm parameters | Confidentiality plus data/context authentication | Comprehensive authorization and anti-replay |
| Digital signature | Private and public keys | Public-key verification per signature mechanism | Automatic proof of all legal factors or business permissions |

### 2.1. Unkeyed Hashes Do Not Stop Data Modifiers from Recomputing

Suppose a file comes with its own SHA-256. If an attacker can alter both file and digest, they can compute a fresh digest for the modified data.

Hashes can aid verification when the authoritative digest comes from a trusted source. Yet a digest sitting next to data in the same modifiable zone is not authentication evidence on its own.

MACs add a key unavailable to unauthorized parties. This changes the trust model, not just the checksum format.

### 2.2. MACs Do Not Make Messages Confidential

Body and tag may be sent in plaintext. Anyone reading the body still knows its content, even if they cannot create valid tags.

If data needs network confidentiality, HTTPS or an appropriate protected channel is needed. If confidentiality is needed in storage or at the application layer, an encryption design is required, often considering AEAD when both confidentiality and authentication are needed.

Never say "HMAC-signed so personal data is encrypted."

### 2.3. Shared Keys Do Not Distinguish Parties Holding the Key

If two parties both know the raw shared secret, both can compute valid MACs under that key. Thus, MACs do not provide the same evidence model as signatures verified with public keys.

A key management service may grant verify permission without letting a workload extract the key or call generate-MAC. That is a useful API access restriction, yet the cryptographic primitive remains symmetric.

If tracing the specific creator is required, design appropriate identifiers, key scoping, and auditing. Do not use one company-wide shared secret to claim exact attribution to an individual.

## 3. HMAC Is a Hash-Based MAC Family

HMAC combines a secret key with a hash function under an analyzed construction. The mechanism is described in [RFC 2104](https://www.rfc-editor.org/rfc/rfc2104.html).

A profile may select HMAC-SHA-256. This differs from manually computing:

```text
SHA-256(secret || message)
```

or:

```text
SHA-256(message || secret)
```

Custom concatenations are not considered HMAC. Never replace a structured primitive with a similar-looking formula.

### 3.1. MAC Does Not Equal Every HMAC Algorithm

MAC is a broader concept than HMAC. A system may have other MAC families with different parameter and usage requirements.

In this lesson, implementation examples pick a concrete HMAC-SHA-256 profile for clarity. Do not generalize that all MACs share identical tag lengths, nonce requirements, or APIs with HMAC.

### 3.2. Choose a Complete Profile

Hypothetical application profile example:

```text
Purpose: authenticate messages of an identified integration
Algorithm: HMAC-SHA-256
Key: 256-bit from managed cryptographic source
Tag: full 32 bytes
Data: byte string per authentication schema version 1
Tag encoding: one uniformly specified representation
Message limit: bounded per endpoint
Replay: timestamp and event ID per separate contract
```

This is a requirement example, not a complete webhook protocol applicable verbatim to every partner.

Algorithms and execution environments must match the product's current cryptographic baseline. Algorithm examples in historical documents are not automatic recommendations for new systems.

### 3.3. Full Tags or Truncated Tags

If the profile uses full HMAC-SHA-256, tags are 32 bytes. Do not accept any length from 1 to 32 and compare only the prefix sent by the client.

If a protocol designs truncated tags, the length must be fixed and evaluated against guarantee level, attempt counts, and related limits. Never shorten tags merely to keep headers shorter without a cryptographic decision.

Algorithm names, tag lengths, and key types must be bound together in the profile; callers must never relax them via an `alg` field.

## 4. Authenticating the Exact Message: Bytes and Context

### 4.1. MACs Operate on Bytes

Two JSON texts can carry identical business meaning yet differ in bytes:

```json
{"a":1,"b":2}
```

and:

```json
{
  "b": 2,
  "a": 1
}
```

If the MAC is computed over raw body bytes, tags for the two representations are not expected to match.

Recipients should not parse and re-serialize with a different library prior to verification unless the protocol defines an explicit canonicalization executed identically by both sides.

### 4.2. Two Data Models to Distinguish

| Model | What must be specified |
|---|---|
| MAC over raw bytes | Exactly which bytes are preserved and verified |
| MAC over canonical representation | Canonicalization rules, schema, charset, ordering, and data types |

The second model is not simply "sort JSON keys." Numbers, Unicode, duplicate fields, null values, absent fields, and potentially differing parser rules must all be handled.

If the integration already has a standard protocol, use that protocol's exact method for constructing authenticated data.

### 4.3. Transformations in Transit

Identify the impact of:

- Content encoding and decompression.
- Charsets and string/byte conversions.
- Line-ending normalization.
- Proxies rewriting paths or queries.
- JSON middleware reading bodies before the verifier.
- Message brokers adding or altering metadata.

Do not require MACs over the "original request" without specifying representations at creation and verification points.

Hop-by-hop HTTP framing and application content are two distinct layers. Protocols must define authenticated body bytes rather than expecting every TCP segment or chunking to stay intact across proxies.

### 4.4. Protecting Only the Body Can Miss Request Meaning

The same body can carry different meanings if sent to another action, account, or endpoint.

Specifications must evaluate meaning-controlling components, such as:

- Authentication protocol version.
- Purpose or event type.
- Integration and audience.
- Tenant or account.
- Method and target if tied to HTTP requests.
- Content type when it dictates interpretation.
- Properly verified body or digest.
- Timestamp, event ID, or nonce per replay policy.

Not every system needs all fields above. However, every field capable of altering protected meaning must be evaluated rather than picking only fields convenient to sign.

### 4.5. Concatenation Must Be Unambiguous

Avoid arbitrary string concatenation:

```text
accountId + action + timestamp + body
```

without deterministic separation. Different value tuples can produce the same concatenated string.

Use an encoding with explicit versioning, lengths, and types. If selecting a standard signature base, follow its exact base-construction rules.

For HTTP, [RFC 9421](https://www.rfc-editor.org/rfc/rfc9421.html) defines a mechanism for authenticating message components, including MAC options, signature base creation, and application requirements. The primitive snippet in this lesson is not an implementation of that RFC.

### 4.6. Body Digests Must Match the Actual Body

If a protocol authenticates a header containing a digest instead of putting the body directly into the MAC, the recipient must still check that digest against the received body.

Verifying the MAC on a claim `"digest=..."` without reconciling against actual contents does not prove the body was authenticated.

Mandatory protected fields must also be dictated by recipient policy. Never accept a tag covering only a smaller field set and assume the whole request is protected.

## 5. Keys and Integration Identity

### 5.1. Key ID Is a Reference, Not Proof of Authorization

A message may carry `keyId` for the recipient to select a key. That value is untrusted input.

Resolvers must:

- Search only within keys configured for the integration.
- Check profile and usage scope.
- Never fetch secrets from arbitrary caller-supplied URLs or paths.
- Never scan every key in the system until a tag matches.
- Never allow tenant A's key to authenticate operations in tenant B.

A valid-looking `keyId` only locates candidates; policy and a valid MAC contribute to acceptance.

### 5.2. Key Sources

Keys must be generated via cryptographically appropriate mechanisms and protected per secret classification.

Never use directly:

- Organization names.
- Partner IDs.
- Memorable passwords.
- Identical default values across all environments.
- Fixed strings committed into source code.

If keys are stored in Base64, decode per contract before using as key bytes. Never accidentally use the characters of a Base64 string themselves as raw key bytes unless the protocol explicitly defines that.

### 5.3. Scope and Purpose Separation

Keys can be separated by:

- Partner or integration.
- Production and test environments.
- Send/receive direction if the model must avoid directional confusion.
- Protocol type or purpose.
- Tenant or data domain.

Do not use one key across all functions just to reduce secret counts. If key derivation is needed, use a properly designed KDF; never invent a string-concatenation hash as a key management system.

A domain label in messages helps bind purpose yet does not replace all benefits of key separation and key usage authorization.

### 5.4. Rotation and Acceptance Windows

Distinguish:

- Key used to generate new MACs.
- Old keys still accepted for verification during transition periods.
- Cutoff point for ceasing acceptance.
- Handling in-flight messages or valid retries.
- Policy when key compromise is suspected.

Transition windows must be finite and owned. Never keep all old keys on verify paths permanently if rotation aims to limit risk exposure.

## 6. Java Example: Generating and Verifying HMAC-SHA-256

The Java 17+ snippet illustrates the primitive over a byte string constructed per contract. Keys come from a key management component, not a fixed secret in code.

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class HmacSha256 {
    private static final String ALGORITHM = "HmacSHA256";
    private static final int TAG_BYTES = 32;
    private static final int MAX_MESSAGE_BYTES = 1_048_576;

    private HmacSha256() {
    }

    public static byte[] createTag(
            SecretKey key,
            byte[] authenticatedMessage
    ) throws GeneralSecurityException {
        Objects.requireNonNull(key, "key");
        requireMessage(authenticatedMessage);

        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(key);

        byte[] tag = mac.doFinal(authenticatedMessage);

        if (tag.length != TAG_BYTES) {
            throw new GeneralSecurityException(
                    "Unexpected MAC output length"
            );
        }

        return tag;
    }

    public static boolean verifyTag(
            SecretKey key,
            byte[] authenticatedMessage,
            byte[] receivedTag
    ) throws GeneralSecurityException {
        Objects.requireNonNull(key, "key");
        requireMessage(authenticatedMessage);

        if (receivedTag == null || receivedTag.length != TAG_BYTES) {
            return false;
        }

        byte[] expectedTag = createTag(key, authenticatedMessage);

        return MessageDigest.isEqual(expectedTag, receivedTag);
    }

    private static void requireMessage(byte[] message) {
        Objects.requireNonNull(message, "authenticatedMessage");

        if (message.length > MAX_MESSAGE_BYTES) {
            throw new IllegalArgumentException(
                    "Authenticated message is too large"
            );
        }
    }
}
```

JCA's use of `init`, `update`, and `doFinal` is described in the [Mac API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html).

### 6.1. Contract Points

- Algorithm is fixed by the application, not taken from requests.
- Keys must have source and scope matching the profile.
- Message is an already-defined byte string, not serialized inside the primitive.
- Accept only tags matching exact profile length.
- Instantiate `Mac` per operation in the example; do not share processing state across requests.
- No fallback to unkeyed hashes if providers or keys fail.
- Message limits checked prior to computation.

The one-MiB limit is an example, not a universal recommended value. Real APIs must bound raw requests before building byte arrays, not just after allocating the entire body.

### 6.2. Comparing Tags

Do not compare tags with `String.equals` or a custom loop stopping at the first differing byte.

The example uses `MessageDigest.isEqual` with `expectedTag` first. Java 17 docs include an implementation note that comparison work depends on the first array's length rather than array contents. See [MessageDigest.isEqual](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html#isEqual(byte%5B%5D,byte%5B%5D)).

That does not prove the entire endpoint runs in uniform time. Parsing, key lookups, replay stores, and other errors still require threat-model evaluation.

Checking public tag length before comparison does not leak secret bytes of the expected tag. What must be avoided is comparing contents in ways creating prefix-match signals.

### 6.3. A Primitive Is Not Yet a Complete Protocol

The code does not provide:

- HTTP or JSON canonicalization.
- Header tag parsers.
- Key resolvers.
- Integration, tenant, or action binding.
- Timestamps and anti-replay.
- Idempotency.
- Authorization.
- Logging or rate limiting.
- Secret management and rotation mechanisms.

Do not expose `createTag` as an arbitrary signing API for unauthorized callers. If outsiders can request MACs for any message using a sensitive key, the protocol's trust boundary can break.

### 6.4. HMAC Does Not Share AES-GCM's Nonce Rule

For HMAC, using one key across many messages is normal primitive usage. Identical messages under the same key produce identical tags deterministically per profile.

Nonces in HMAC-using protocols typically serve anti-replay or transaction binding, not AES-GCM's non-repeating nonce requirement.

Do not copy rules from an AEAD algorithm mechanically onto every MAC.

## 7. Parsing and Verifying Before Using Data

### 7.1. Bound Metadata Before Expensive Work

A verifier needs to check:

- Authentication headers present per contract.
- No duplicate parameters or ambiguous combinations.
- Key ID, timestamp, and tag within allowed lengths.
- Valid tag encoding.
- Exact decoded tag byte count.
- Body within budget.

Never let a huge tag string trigger large allocations before comparison.

If allowing multiple signatures during rotation, count and selection rules must be bounded. Do not treat an arbitrary caller list as an unbounded retry request.

### 7.2. Preserve Raw Bodies When the Protocol Requires

Middleware may need to capture body bytes in the exact agreed representation, compute the MAC, and only then pass data to business parsers.

Do not use a body altered by other middleware without a contract. If the framework allows reading streams only once, design a bounded buffer or tee mechanism.

A successfully parsed JSON value must never trigger side effects if the MAC has not been accepted.

### 7.3. Illustrative Verification Flow

```text
Receive request within size limits
    → validate metadata syntax
    → select integration/key within configured scope
    → build authenticated bytes per profile
    → verify MAC
    → check freshness and replay per policy
    → determine permissions and business schema
    → execute operation with appropriate idempotency
```

Some cheap checks, like malformed timestamps or oversized requests, can run early. Crucially, never treat unverified claims as grounds to grant permissions or create side effects.

### 7.4. Do Not Return Unnecessary Details

Error responses should not contain expected tags, key material, or secret parts of authentication data.

Operations systems may distinguish internal codes such as:

```text
MALFORMED_AUTH_METADATA
UNKNOWN_OR_DISALLOWED_KEY
MAC_VERIFICATION_FAILED
MESSAGE_EXPIRED
DUPLICATE_EVENT
KEY_SERVICE_UNAVAILABLE
```

These internal codes need not be returned verbatim to callers. Balance diagnosability against information-disclosure policies.

Key service errors must never convert into ACCEPT. If the system cannot verify, handle under controlled failure state.

## 8. Freshness, Replay, and Idempotency

### 8.1. Valid Tags Do Not Prove Fresh Messages

A party capturing a valid body and tag can resend them intact. The MAC remains valid if all inputs are unchanged.

Specify which resends are allowed and which side effects must never repeat.

For example, valid webhook retries may arrive multiple times while an event applies only once per `eventId`.

### 8.2. Timestamps Must Be Authenticated and Checked

If timestamps limit message age:

- They must reside inside MAC-protected data.
- Have agreed units and representations.
- Have clock-skew limits per policy.
- Handle overly old or overly far-future timestamps.
- Use a managed time source on the verifying side.

A timestamp outside MAC protection can be altered. A timestamp inside MAC protection not compared against current time does not enforce expiration.

### 8.3. Nonces or Event IDs Require Suitable State

If anti-replay policy uses nonces:

- Namespaces must bind to the exact key, integration, or principal.
- Marking as used must handle concurrency.
- Retention duration must cover the contract's replay window.
- Multiple instances need necessary state consistency.
- Clear behavior when replay stores fail.

Never record a nonce from an unauthenticated request as used if doing so lets outsiders exhaust resources or block legitimate messages.

### 8.4. Check-Then-Act Is Insufficient Under Races

The flow:

```text
Check event not yet present
    → execute change
    → mark as processed
```

can allow two concurrent requests both to pass the first step.

Atomic claim/insert mechanisms, unique constraints, or suitable transactions are needed. When external systems and message queues are involved, designs must handle mid-step failures per the product's consistency model.

MACs do not solve race conditions in idempotency.

### 8.5. Valid Retries Need Not Always Be Reported as Attacks

A duplicate yet valid message may return the already-processed outcome instead of reapplying side effects, per integration contract.

Distinguish:

- Unauthenticated data.
- Expired messages.
- An out-of-policy replay.
- A permitted retry that must not repeat side effects.

This helps specifications protect security while preserving communication resilience.

## 9. Binding Permissions and Avoiding Context Confusion

### 9.1. A Valid MAC for an Integration Does Not Open All Resources

After a tag is accepted, the server must still determine what that integration is allowed to do.

Example:

```text
Partner A's key
    → accepts events only for A's registered accounts
    → only configured action types
    → cannot modify tenant B's resources
```

If `accountId` is taken solely from the body without checking integration scope, a partner holding a valid key can request operations outside their permissions.

### 9.2. Avoid Reusing One Tag Across Multiple Purposes

The same message should not automatically be accepted at endpoints with different semantics merely because the MAC passes.

Domain separation via separate keys or authenticated purpose fields may be needed. Rules must specify which endpoints, communication directions, and data types are accepted.

A tag generated for preview content must not implicitly grant permission to publish a document.

### 9.3. Public Clients Cannot Hold Shared Secrets Like Backends

If embedding a secret into JavaScript distributed to all browsers, anyone receiving the code can extract it. A MAC computed with that secret does not prove requests originate from a trusted backend.

Similarly, secrets inside widely distributed applications must be assessed under the model that clients can be analyzed. Do not use HMAC with a shared frontend key as proof users cannot forge requests themselves.

### 9.4. Stored Data and Rollback

An old record with an old MAC can remain valid.

If detecting storage rollback to older states is needed, an authoritative version or state source outside what attackers can roll back simultaneously is required. Putting a version solely inside the same MACed record does not solve all rollbacks.

## 10. Translating Risks into Security Requirements

### 10.1. Vague Requirement

> Webhooks must be HMAC-signed.

This statement specifies neither keys, covered data, encoding, timing, nor duplicate behavior.

### 10.2. Profile and Coverage Requirement

> Event endpoints must verify MACs under a managed integration profile before using data to alter state. The profile specifies algorithm, key scope, tag length, authenticated bytes, and encoding. Recipients require full coverage of security-meaningful components, never letting callers pick a smaller subset.

### 10.3. Authorization Requirement

> Keys are selected from a resolver by configured integration. Valid messages are processed only within accounts, tenants, and actions granted to that integration. Request-supplied key IDs and account IDs are not proof of authorization.

### 10.4. Comparison and Error Requirement

> Tags must be decoded under a bounded format, match exact profile length, and be compared using an appropriate primitive. Invalid tags or verification failures produce no side effects. Responses and logs contain no expected tags, keys, or unnecessary sensitive data.

### 10.5. Anti-Replay Requirement

> Timestamps and event identifiers participate in authenticated data per profile. Verifiers check time windows and use atomic idempotency within integration scope. Permitted retries do not re-execute side effects.

### 10.6. Traceability Template

```text
ID: CRYPTO-MAC-01
Assets:
    event integrity and business state
Risk:
    spoofing, message alteration, or out-of-policy resending
Profile:
    HMAC per product baseline
Covered data:
    context + mandatory metadata + schema-compliant content
Keys:
    separate per integration and environment
Enforcement point:
    verifier prior to business processing
Freshness:
    timestamp plus replay/idempotency policy
Evidence:
    vectors, tampering, wrong context, retries, and races
Owners:
    integration, application, and key management teams
```

## 11. Risk and Acceptance Evidence Matrix

| Risk | Control | Evidence |
|---|---|---|
| Altering body | MAC covers content in exact representation | Modified messages are not applied |
| Altering action or target | Cover meaning-determining context | Changing action/target fails verification or policy |
| Swapping digest while skipping body check | Reconcile digest against actual body | Mismatched body is rejected |
| Out-of-scope key selection | Bounded resolver tied to integration | No arbitrary keys or secrets invoked |
| Short tags accepted as prefixes | Fixed length | Byte-deficient tags rejected |
| Timing dependent on tag prefix | Suitable comparison primitive | No custom content-dependent early-exit loops |
| Replaying valid messages | Time window and replay state | No out-of-policy side effects |
| Concurrent duplicate retries | Atomic idempotency | Only one business change applied |
| Old keys accepted forever | Time-bounded rotation | Out-of-scope keys stop verifying |
| Plaintext exposure from confusing MAC with encryption | Separate secure channels and storage | Sensitive data not transmitted in plaintext outside policy |
| Key holder requests wrong tenant | Post-authentication authorization | No operations outside integration scope |

## 12. Verification Design

The following scenarios form the basis for implementation testing, not test results already run for a specific system.

### 12.1. Known-Answer Vectors

Published test vectors can verify primitives and providers. [RFC 4231](https://www.rfc-editor.org/rfc/rfc4231.html) provides vectors for HMAC SHA-2 variants, including HMAC-SHA-256.

Fixed keys and data in vectors belong strictly to test suites. Never put them into real integration configurations.

Known-answer tests check one layer; they do not prove raw bodies, key scopes, or endpoint replay policies are correct.

### 12.2. Valid Data and Edge Cases

Cover:

- Empty messages if profile permits.
- Binary data.
- Vietnamese strings encoded per defined charset.
- Bodies at minimum and maximum sizes.
- Exact tag length.
- Correct key versions during transition periods.
- Supported message types and actions.

Verify which exact message bytes were computed, not merely comparing post-parse objects.

### 12.3. Tampering and Wrong Context

| Alteration | Expected result |
|---|---|
| Part of content modified | MAC rejected |
| Tag modified | Business logic not executed |
| Tag truncated | Rejected per profile |
| Invalid tag encoding | Controlled error |
| Different key used | Rejected |
| Different account or purpose | Fails context binding |
| Timestamp modified | Not accepted as original message |
| Mandatory metadata uncovered | Verifier rejects insufficient-coverage profile |
| Different body keeping authenticated digest | Content check detects mismatch |

Cryptographic guarantees have bounds per algorithm assumptions, tag length, and usage budgets. Never describe outcomes as a promise that no forgery can exist with absolute zero probability.

### 12.4. Checking Bytes Across Frameworks and Proxies

Paths to observe:

- Direct requests to verifier.
- Requests passing through actual proxies.
- JSON middleware parsing before or after verifier.
- Content with varying whitespace and line endings.
- Content encoding if supported.
- Duplicate headers or metadata groups that are forbidden.
- Paths/queries rewritten by configuration.

Success requires both sides using exact contract representations. Never fix interoperability bugs by trying multiple serializations or signing strings until a tag matches.

### 12.5. Replay, Races, and Outages

Must test:

- Messages just inside the time window.
- Messages too old or too far in the future.
- Two copies with identical event ID arriving concurrently.
- Retries after side effects committed yet response was lost.
- Replay store temporarily unavailable.
- Key resolver or key management service failure.
- Key rotated while messages are in flight.
- Valid message belonging to a different integration.

Do not check only response codes. Confirm state, events, and external actions are neither duplicated nor executed out of policy.

### 12.6. No Side Effects Prior to Verification

For an invalid message, observe:

- No records modified.
- No downstream processing commands emitted.
- No business emails or webhooks sent.
- No new permissions or tokens granted.
- Unverified data not written to caches treated as trusted.
- Logs do not expose secrets or sensitive messages.

An error response returned after already enqueueing work as valid fails the requirement.

## 13. Operations and Change Management

### 13.1. Metrics to Monitor

Can monitor per endpoint and integration:

- Valid message count.
- MAC verification failure rate.
- Metadata or tag encoding errors.
- Expired messages.
- Processed retries and duplicates.
- Key resolver, provider, or replay store errors.
- Old key usage during transition periods.
- Time spent building authenticated bytes and computing MACs.

Do not log full secrets, expected tags, or sensitive bodies for troubleshooting. A message's tag may be replayed in some protocols, so classify it too before storing.

### 13.2. Rotation Without Silently Breaking Compatibility

When changing keys or profiles:

- Generators adopt new versions per plan.
- Recipients maintain a finite acceptance list.
- In-flight messages have defined behavior.
- Retirement of old keys is tracked.
- Never disable verification during rollout errors.

If adding a new canonicalization version, provide clear identifiers and mappings. Never guess versions because the first verification attempt failed.

### 13.3. When Key Compromise Is Suspected

Identify affected integrations, environments, messages, and forgery capabilities within the key's scope.

Procedures may include halting new MAC issuance, revoking or rotating keys, updating verifiers, and investigating side effects. Do not merely rename `keyId` while keeping actual key material identical and treat the secret as replaced.

Valid MACs during a key compromise window are not automatic proof of trusted origin. Investigation conclusions must consider independent data sources.

### 13.4. Changes Requiring Re-Evaluation

- Adding a new action type.
- Adding accounts or tenants to an integration.
- Changing JSON serializers or middleware.
- Adding compression or proxy rewrites.
- Changing tag encoding.
- Expanding accepted key/profile lists.
- Changing time windows or replay stores.
- Splitting/merging endpoints or communication directions.

Each change can alter authenticated data scope even when the `Mac` call in code does not change.

## 14. Common Mistakes

### 14.1. Using Keyed-Concatenation Hashes Instead of HMAC

Naming does not turn a custom formula into HMAC. Use designed primitives and profiles.

### 14.2. Signing Partially While Consuming the Whole Message

Unprotected fields can change meaning even when the remaining portion's tag passes. Verifiers must require coverage matching the action.

### 14.3. Parsing Then Re-Serializing Without Canonicalization

Out-of-contract byte transformations prevent both sides from verifying identical data. Preserve raw bytes or use a fully defined canonicalization.

### 14.4. Comparing Tags as Plain Text

Encoding is a representation layer; verification needs exact-length bytes and suitable comparison primitives. Do not accept prefixes or arbitrary multiple encodings for "flexibility."

### 14.5. Skipping Authorization When Tags Pass

Integration keys hold only granted scope. Never open cross-account, cross-tenant, or cross-action permissions merely because a MAC is valid.

### 14.6. Treating MACs as Built-In Anti-Replay

Without state or freshness policies, message copies remain valid. Design replay and idempotency separately.

### 14.7. Putting Shared Secrets into Frontends

A secret distributed to all clients ceases to distinguish trusted backends from user-crafted requests.

### 14.8. Continuing Processing When Verification Fails

Fail-open destroys the entire control. Losing verification capability must lead to controlled failure behavior, not a permissive exception.

## 15. Key Takeaways

MACs authenticate messages under a secret key; HMAC is a hash-based MAC construction. It does not encrypt content, prove individual creators on its own, or solve replay by itself.

Complete requirements must specify profiles, covered data, byte encodings, key scopes, tag comparisons, usage boundaries, and key lifecycles. Freshness, idempotency, and authorization must attach to concrete business flows.

Acceptance evidence must cover both primitives and full data paths: valid messages, tampered content, wrong context, replay, concurrency, proxies, rotation, and dependency failures. A proper `HmacSHA256` call only holds value when those boundaries hold as well.
