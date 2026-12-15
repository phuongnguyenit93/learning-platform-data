# Authenticity in Security Assurance

An application receives a "payment succeeded" notification from a webhook endpoint. The payload looks valid, with the right order ID and amount. Yet **how do you know the notification actually came from the trusted payment provider**, rather than being forged by an attacker? And if it truly came from the provider, how do you know it was not altered or replayed?

That is the problem of **authenticity**—an essential security objective alongside confidentiality, integrity, and availability.

In the `SECURITY_SECURITY_ASSURANCE` module, the goal is not merely to **have an authentication mechanism**, but to **build an argument and collect evidence** proving that the mechanism satisfies requirements within a specific scope. This lesson connects authenticity with risk analysis, security requirements, security controls, testing, audits, and finding remediation across development and operations.

## 1. What Is Authenticity?

**Authenticity** is the property that gives a party trustworthy grounds to believe that **an entity, message, piece of data, or artifact genuinely has the claimed identity or origin**, under defined assumptions and trust relationships.

Depending on the asset to protect, authenticity applies to:

| Target | Authenticity Claim | Example |
|---|---|---|
| **Entity** (entity authenticity) | The interacting principal is truly the claimed party | Service A verifies server B via a valid TLS certificate |
| **Message** (message authenticity) | The message comes from a party holding a valid key/credential of the declared source | Webhook verifies a MAC or digital signature |
| **Data origin** (data-origin authenticity) | Data was created/sent by a source the system trusts | A record is bound to the originating sensor or service |
| **Software artifact** (artifact provenance/authenticity) | The software package was produced/released by a trusted party via a defined process | Verifying a release signature and signer/channel identity |

For example, verifying a digital signature on an update package can prove that the package was signed with a key corresponding to a trusted identity, provided the key and verification process are managed properly. It **does not by itself prove the source code is free of vulnerabilities** or that the signer was not compromised.

Therefore, an authenticity statement should include four elements:

1. **Who or what is being authenticated?** A user, service, message, data item, or software package.
2. **Which identity or origin is claimed?** For instance, payment provider X, tenant A, or the `billing` service.
3. **Which mechanism and trust relationship underpin it?** A shared secret key, public key, certificate, identity provider, device, or key registration process.
4. **In what context?** Which transaction, endpoint, time window, or release; and which conditions invalidate the evidence.

Without an initial trust anchor, a valid signature only states that **someone holding some key** signed it. Binding that key to "provider X" requires validating key distribution, registration, and governance.

## 2. Distinguishing Authenticity from Related Concepts

Everyday speech often conflates **authenticity** (the property/objective) and **authentication** (the verification process). The two concepts are closely related yet distinct.

| Concept | Question Addressed | Example and Limitations |
|---|---|---|
| **Authenticity** | Are there grounds to trust the claimed identity/origin is genuine? | Trusting that a webhook genuinely came from the expected issuer |
| **Authentication** | How do we verify a principal or message? | Checking credentials, verifying certificates, MACs, or signatures |
| **Identification** | Who does the principal claim to be? | Sending a username or `client_id`; an unverified claim |
| **Authorization** | What is an authenticated principal permitted to do? | A logged-in user does not automatically have refund rights |
| **Integrity** | Has the content been altered without authorization? | Hashes detect changes; an unprotected hash can be modified alongside data |
| **Confidentiality** | Who can read the content? | TLS encrypts transit; confidentiality alone does not guarantee a trustworthy sender |
| **Non-repudiation** | Is there strong evidence making it difficult for a party to deny an action? | Digital signatures tied to identity and proper key governance can support this; shared-secret HMACs typically cannot prove which party generated the MAC |
| **Freshness** | Does the message belong to the current session/timeframe and remain unreplayed? | Nonces, timestamps, sequence numbers, and anti-replay checks |

A crucial edge case: **a message with a valid signature or MAC can still be an old message being replayed**. Verifying origin and integrity is necessary, yet many transactions also require freshness and uniqueness checks.

Similarly, a user who logged in with a strong method still may not access someone else's information. Authentication **does not replace** authorization.

## 3. Why Is Authenticity Easily Broken?

When designing assurance, consider not only cryptographic algorithms but also identity systems, key operations, and how messages are interpreted.

| Threat | Scenario | Primary Risk |
|---|---|---|
| **Source spoofing** | An attacker sends a fake webhook with a self-declared `provider` field | The system executes transactions based on an untrusted source |
| **Credential/key theft** | An API key, private key, or token is leaked | An attacker can forge messages that appear valid |
| **Phishing and session hijacking** | A user authenticates on a fake page or a session token is stolen | Malicious actions are attributed to a legitimate identity |
| **Trust key substitution/confusion** | The app uses the wrong tenant's key or accepts an untrusted certificate | Verification succeeds under the wrong trust relationship |
| **Replay** | Resending a validly signed refund request | The action is executed repeatedly |
| **Data interpretation manipulation** | Signer and verifier canonicalize JSON differently, or sign different fields than the app processes | A payload verifies, yet its transactional meaning differs from what was signed |
| **Bypass on a secondary path** | An auxiliary endpoint or async consumer skips signature verification | One unverified path undermines the claim for the whole service |
| **Stale trust anchors** | A key is revoked, yet the system keeps accepting it | A no-longer-valid source remains trusted |

Risk example for an order management system:

- **Assets:** payment status, balances, transaction history.
- **Adversary:** external actors on the Internet able to send requests to the webhook.
- **Attack action:** impersonating the payment provider to mark an order "paid."
- **Impact:** shipping unpaid goods, reconciliation discrepancies, or reputational loss.
- **Objective:** only messages from an authorized source, unmodified and not reapplied, may alter order status.

Set the right objective before picking controls: IP allowlisting may add a layer, yet IPs can change or sit behind shared infrastructure; a client-supplied `X-Provider: trusted` header proves nothing about identity.

## 4. From Objective to Verifiable Requirements

"The webhook must have authenticity" is too broad to assess. Break it into numbered requirements with pass criteria and verification methods.

Suppose `POST /webhooks/payment` receives messages from a provider with a registered key.

| ID | Security Requirement | Acceptance Criteria | Suggested Evidence |
|---|---|---|---|
| `AUTHN-01` | Accept only registered sources | Without a valid key/certificate, requests are rejected before any state change | Tests for valid and forged sources; trust store configuration |
| `AUTHN-02` | Protect integrity of processed data | Changing any byte of the signed message causes verification to fail | Tests tampering with body, order ID, or amount |
| `AUTHN-03` | Bind message to context | Signature/MAC covers protocol version, timestamp, and event ID per published spec | Signing specification review and test vectors |
| `AUTHN-04` | Prevent replay | Duplicate events do not re-trigger business effects; expired messages are rejected | Tests for duplicate delivery, delayed delivery, and clock skew |
| `AUTHN-05` | Proper key governance | Keys are stored securely, scoped per source/tenant, rotated, and revoked by procedure | KMS/secrets manager config, rotation records, access reviews |
| `AUTHN-06` | Record anomalies | Verification failures are logged cleanly without leaking secrets | Aggregated logs, alerts, response playbooks |

These requirements are layered: `AUTHN-01`/`02` establish trust in source and content; `03`/`04` protect transaction context; `05` preserves key trustworthiness; `06` supports detection during probing or misconfiguration.

**Acceptance criteria must tie to real effects.** Observing an HTTP `401` response is insufficient if the system already marked the order "paid" before returning the error. Evidence must inspect stored state and side effects.

## 5. Security Controls Protecting Authenticity

### 5.1. Entity Authentication: Users and Services

For users, controls include securely managed passwords, MFA, passkeys/FIDO2/WebAuthn, session protection, and anomalous-login detection. For high-privilege accounts or high phishing risk, **phishing-resistant** methods like passkeys/WebAuthn are generally more suitable than manual OTP codes, as authentication binds to the relying party's domain.

For service-to-service communication, use **mutual TLS (mTLS)**, signed access tokens, or short-lived workload identities. Verify that the certificate/token belongs to the **expected service**, not merely "signed by some CA."

For JWTs, verification must match token type and trust model: check the signature with an allowlisted algorithm, a key belonging to a trusted issuer, `iss`, `aud`, `exp`, `nbf`, and relevant context claims. Never select the algorithm solely from a sender-supplied header; never assume a login token is valid for every API. Resource-level authorization must still run after authentication.

### 5.2. Message Origin Authentication

Three common mechanisms:

| Mechanism | What Does It Support? | Key Caveats |
|---|---|---|
| **HMAC/MAC with shared secret** | Verifies the message was created by a party holding the same secret and MAC-covered bytes are intact | Any party holding the secret can create the MAC; hard to attribute to one specific sender |
| **Digital signature** | Verifies via public key that the holder of the matching private key signed the data | Must verify the public key belongs to the right principal, manage keys, revocation, and algorithms |
| **TLS/mTLS** | Protects the channel and authenticates endpoint identity per configuration | Protects per connection; data passing through proxies, queues, or stored forwarding may need message-level checks |

**Plain hashes, encryption alone, IP addresses, usernames, or self-asserted custom headers do not replace valid origin authentication.** Selection depends on trust boundaries: Internet-facing webhooks typically require provider-specified MAC/signatures; sensitive internal traffic may require mTLS plus workload identity checks.

### 5.3. Protecting Freshness, Context, and Keys

A sound design typically adds:

- **Timestamps and message age limits:** bound the acceptance window while accounting for clock skew.
- **Nonces / event IDs / sequence numbers:** detect already-used requests; recording must be atomic and retained long enough.
- **Context binding:** include version, source ID, tenant, action, or target resource in signed data to prevent cross-domain misuse.
- **Clear canonicalization rules:** sender and receiver must sign/read the exact same byte sequence; prefer signing the raw body per spec rather than parsing JSON and re-serializing with arbitrary library defaults.
- **Key lifecycle:** generation, distribution, storage, access control, rotation, revocation, and compromise response.
- **Fail-closed defaults:** missing headers, bad signatures, unknown keys, or mismatched claims must never mutate business state.

A valid signature/MAC is only one step in processing. The system must still verify **permission to act, order state, amount, currency, relationship between transaction and order**, and idempotency rules.

## 6. Java 17 Example: HMAC-SHA256 Webhook Verification

This is an **illustrative protocol defined for this lesson**, not a universal format across all providers. Suppose the partner sends:

- Header `X-Event-Timestamp`: Unix epoch **seconds** in decimal.
- Header `X-Event-Id`: string of ASCII letters, digits, `_`, or `-`.
- Header `X-Event-Signature`: hexadecimal HMAC-SHA256, 64 characters long.
- Signed payload: `timestamp + LF + eventId + LF + rawRequestBody` as bytes.
- Secret provisioned and managed per registered **source/tenant**.

Processing flow:

```mermaid
flowchart TD
    A["Receive request + raw body"] --> B["Identify source/tenant from trusted config"]
    B --> C{"Headers and timestamp valid?"}
    C -- "No" --> X["Reject; do not modify data"]
    C -- "Yes" --> D["Compute HMAC with matching secret"]
    D --> E{"Constant-time MAC match?"}
    E -- "No" --> X
    E -- "Yes" --> F{"Fresh Event ID and valid context?"}
    F -- "No" --> Y["Do not re-execute business effects"]
    F -- "Yes" --> G["Validate business rules"]
    G --> H{"Valid?"}
    H -- "No" --> X
    H -- "Yes" --> I["Process and record idempotently"]
```

Example method for **HMAC verification and message age checks** using standard Java 17 APIs:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class WebhookSignatureVerifier {
    private static final long MAX_SKEW_SECONDS = 300;

    private WebhookSignatureVerifier() {}

    public static boolean verify(
            byte[] rawBody,
            String timestamp,
            String eventId,
            String signatureHex,
            SecretKey trustedKey,
            Clock clock) {

        if (rawBody == null || timestamp == null || eventId == null
                || signatureHex == null || trustedKey == null || clock == null) {
            return false;
        }

        // Canonical syntax check: prevents differing interpretations between parties.
        if (!timestamp.matches("[0-9]{1,19}")
                || !eventId.matches("[A-Za-z0-9_-]{1,128}")
                || !signatureHex.matches("[0-9a-fA-F]{64}")) {
            return false;
        }

        final long sentAt;
        try {
            sentAt = Long.parseLong(timestamp);
        } catch (NumberFormatException ex) {
            return false;
        }

        long now = clock.instant().getEpochSecond();
        if (sentAt < now - MAX_SKEW_SECONDS
                || sentAt > now + MAX_SKEW_SECONDS) {
            return false;
        }

        byte[] supplied = HexFormat.of().parseHex(signatureHex);

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(trustedKey);
            mac.update(timestamp.getBytes(StandardCharsets.US_ASCII));
            mac.update((byte) 0x0A); // LF
            mac.update(eventId.getBytes(StandardCharsets.US_ASCII));
            mac.update((byte) 0x0A); // LF
            byte[] expected = mac.doFinal(rawBody);
            return MessageDigest.isEqual(expected, supplied);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("Cannot verify webhook", ex);
        }
    }
}
```

**Applicability conditions:** `trustedKey` must come from a trusted secret store selected by registered source/tenant config (never blindly trust a sender-supplied `keyId` without lookup validation). The sender must sign **the exact same byte sequence in the same order**; the HMAC secret needs sufficient entropy and must never be logged.

This method **does not fully prevent replay**: a validly signed request can still be replayed within the five-minute window. After `verify(...)` returns true, the workflow must use a distributed state store (when running multiple instances) to **atomically check and mark the event ID**. Idempotency keys must be scoped by source/tenant and retained at least across the replay acceptance window. If legitimate retries exist, you may return the prior outcome for duplicates, but never re-execute business side effects. Also design for the case where processing succeeds yet the response is lost.

The method also **does not validate business content, perform key management, or enforce TLS/authorization**. It is one signature-checking component in a layered architecture; never interpret `true` as "the transaction is approved."

### Test Matrix for the Example

| Case | Expected Outcome | Additional Checks |
|---|---|---|
| Original payload, matching secret/tenant, valid timestamp | Signature accepted | Data mutates only after business checks pass |
| Modify one byte in body while keeping signature | Rejected | No side effects |
| Change `timestamp` or `eventId` while keeping signature | Rejected | Failure logs do not expose secret |
| Wrong signature length, bad characters, or missing header | Rejected | No unhandled exceptions or bypass |
| Timestamp too old or too far in the future | Rejected | Test `±300s` boundaries with a fixed `Clock` |
| Valid message resent with the same event ID | Business effect not re-executed | Test concurrently across multiple instances |
| Signed with tenant B's key, sent under tenant A's identity | Rejected | Verify actual key–tenant mapping |
| Key rotation or revocation | Accepted/rejected per policy window | Test old key, new key, and revoked key |
| Signature succeeds but amount is invalid | Transaction rejected per business rules | Verify amount, currency, order, and status |

For other APIs, acceptance criteria may differ. For instance, if a provider uses asymmetric signatures or another timestamp format, follow their exact specification rather than inventing a custom protocol during integration.

## 7. Building the Assurance Case: Claim – Argument – Evidence

A mechanism existing in source code is not enough to conclude authenticity is achieved. In **security assurance**, we need a reviewable argument and evidence.

| Element | Example for Payment Webhook |
|---|---|
| **Claim** | Only payment events with authenticated origin and valid context can update order status |
| **Argument** | Every event intake path verifies MAC/signature against a key bound to a trusted source; validates freshness and idempotency; updates only after business rules pass |
| **Control** | HMAC verification; trust registry; secret manager; timestamps; event ID store; business amount/state validation |
| **Evidence** | Architecture and flow reviews; test vectors; CI tests; deployed integration tests; key mapping config; rotation records; monitoring outputs |
| **Assumptions** | Secrets and state store are uncompromised; clocks and trust registry operate accurately |
| **Limitations** | Cannot conclude about out-of-scope endpoints or events processed in other environments |

The traceability chain can be represented as:

```mermaid
flowchart LR
    R["RISK-07: Payment spoofing"] --> Q["AUTHN-01..06: Requirements"]
    Q --> C["CTRL-11: Signature + key mapping"]
    Q --> D["CTRL-12: Freshness + replay store"]
    Q --> E["CTRL-13: Business validation"]
    C --> T["TEST-101..105"]
    D --> U["TEST-106..108"]
    E --> V["TEST-109"]
    T --> F["Evidence per commit/release"]
    U --> F
    V --> F
    F --> A["Assess claim and residual risk"]
```

**Evidence quality** should be evaluated on:

- **Relevance:** do the tests actually exercise spoofing, tampering, or replay resistance?
- **Coverage:** do all endpoints, consumers, queues, and status-update paths pass through verification?
- **Traceability:** are results linked to code version, configuration, timestamp, and evaluated environment?
- **Freshness:** is evidence still valid after SDK, reverse proxy, key, or trust registry changes?
- **Independence and reliability:** are there risk-appropriate reviews, negative tests, and checks beyond unit tests?
- **Precision of conclusion:** what does `PASS` actually cover, and which unverified assumptions remain?

Illustrative record (not real evidence):

```yaml
risk_id: RISK-07
claim_id: CLAIM-AUTH-01
requirement_ids: [AUTHN-01, AUTHN-02, AUTHN-04]
control_ids: [CTRL-11, CTRL-12]
scope: "POST /webhooks/payment"
artifact_version: "<commit-or-release-id>"
environment: "<staging-or-production>"
assessment_method: "<integration-test-and-config-review>"
result: "<PASS-FAIL-OR-INCONCLUSIVE>"
evidence_uri: "<immutable-ci-report-or-audit-reference>"
assessed_at: "<ISO-8601-time>"
assessor: "<team-or-reviewer>"
limitations:
  - "Not all asynchronous event ingestion paths are covered"
  - "Key revocation procedure has not been verified in a live incident drill"
reassessment_trigger: "Changes to keys, signing protocol, or event intake flows"
```

Never store raw secrets, private keys, or tokens inside test records or tickets. Record key versions, controlled IDs, and redacted configuration evidence instead.

## 8. When Assessment Fails: Findings, Remediation, and Risk Acceptance

Suppose a pentest reveals that an internal queue consumer updates payment status **without checking origin authentication**. Even though the main webhook endpoint verifies HMAC, the claim "all payment events are authenticated before updating orders" is **not supported**.

The remediation workflow should include:

1. **Log the finding:** affected paths, reproduction steps, impact, risk, exploitation conditions, and evidence.
2. **Determine scope:** which consumers, topics, and environments are affected; how forged or replayed events could enter.
3. **Prioritize by risk:** evaluate exploitability, financial/data impact, and existing mitigations.
4. **Fix the root cause:** place verification at the proper trust boundary, harden message broker trust, bind producer identity, restrict publish rights, and enforce idempotency.
5. **Re-verify:** run spoofing/replay tests across both HTTP and queue paths; verify no actual side effects occur.
6. **Update the assurance case:** link post-fix evidence to the claim and deployed version; mark as met only after criteria are verified.

If immediate remediation is impossible, document **residual risk**, interim mitigations, owner, authorized approver, expiration date, and re-evaluation triggers. Never flip a finding to `PASS` simply because a ticket closed or someone approved an exception.

For compromised keys, code fixes alone do not resolve the root cause: evaluate **key revocation/rotation, impact scoping, log forensics, suspicious event review, and evidence updates**.

## 9. Maintaining Authenticity Across Development and Operations

Authenticity must be re-verified whenever **trust sources, keys, protocols, code, or environments** change.

| Stage | Related Assurance Activities |
|---|---|
| **Design** | Threat-model spoofing, key theft, replay, source/tenant confusion; set testable claims and criteria |
| **Coding/CI** | Test valid and invalid signatures, tampering, expiry, replay, key mismatch; review raw body handling and trust lookup |
| **Pre-release** | Verify production config, secrets manager, real entry paths, rollout/rollback, and key rotation cases |
| **Operations** | Track invalid signature rates, duplicate events, anomalous sources, clock drift errors, expiring keys |
| **Post-incident/change** | Revoke keys, update threat model, run regression tests, and refresh the assurance conclusion |

Useful **operational signals** include verification failures by source, replay rates, events rejected for tenant mismatch, time to revoke leaked keys, and percentage of endpoints tested for forged sources. These help spot anomalies and track coverage; they **do not measure "absolute security."** A spike in invalid signatures may indicate an attack, a broken integration, or misconfigured rotation; analyze the root cause before concluding.

In audits, assessors should not stop at asking "do you use HMAC/TLS?" Instead check: **which keys are trusted, why they are trusted, what data is signed, which flows verify it, whether replay is possible, which release the verification applies to, and who owns discrepancies**.

## 10. Common Misconceptions

| Misconception | Accurate View |
|---|---|
| "With TLS, all data is authenticated end-to-end." | TLS protects and can authenticate channel endpoints; data traversing proxies, brokers, or storage may still need message-level origin protection |
| "If a JWT decodes, it is valid." | Base64 decoding is not verifying signature, issuer, audience, expiration, and intended use |
| "Matching hashes identifies the sender." | Plain hashes do not bind data to a trusted identity |
| "A valid signature means the sender is authorized for any action." | Authenticity and authorization are separate requirements |
| "HMAC is equivalent to non-repudiating digital signatures." | HMAC uses a shared secret; multiple holders of the secret can generate the MAC |
| "A valid timestamp stops replay." | Requests can still be replayed within the acceptance window; use event IDs/nonces and proper idempotency |
| "Passing tests proves the data source is trustworthy." | Still verify trust anchors, deployment configs, alternate paths, and key status over time |
| "If the signature is right, the content must be truthful." | Signatures prove origin/signed bytes under key assumptions; content can still be erroneous or malicious |

## 11. Checklist for Applying to a Real System

When starting a security assurance cycle for authenticity, review:

1. **Identify trusted identities/sources:** which users, services, tenants, data sources, or artifact publishers?
2. **Scope boundaries and trust zones:** which endpoints, queues, proxies, and business states are affected?
3. **Write verifiable claims:** require valid origin, unmodified bytes, proper context, and anti-replay where needed.
4. **Select and configure controls:** authentication, HMAC/signatures/mTLS, trust registry, key management, freshness, idempotency, and authorization checks.
5. **Collect both positive and negative evidence:** including bypasses, replays, tenant confusion, key swaps, and secondary paths.
6. **Assess evidence quality:** check scope, environment, version, timestamp, limitations, and traceability.
7. **Handle findings and monitor continuously:** log findings, verify fixes, assess residual risk, and reassess after changes.

**Key takeaway:** Authenticity answers **"Is there trustworthy evidence that the claimed source or identity is genuine?"** In security assurance, that objective is substantiated only when the organization links **risks → requirements → controls → tests/audits → evidence → remediation and reassessment**, with assumptions and limitations stated clearly.
