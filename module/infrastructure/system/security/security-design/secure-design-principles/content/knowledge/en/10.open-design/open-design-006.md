# Documenting Protocols and Trust Assumptions in Open Design

## 1. Why Secure Design Requires a Reviewable Specification

**Open design** is a secure design principle stating that **security should not depend on keeping how the mechanism operates secret**. Mechanisms can be analyzed, inspected, and independently evaluated while still protecting the system, provided required secrets—such as cryptographic keys, tokens, or authentication credentials—are properly managed.

For example, a payment API should not be secure *solely because* outsiders do not yet know the header name used to verify webhooks or cannot guess a custom algorithm. The mechanism needs a clear specification of **who sends, who receives, message structure, how verification works, when requests are rejected, and which trust conditions are assumed**. Even if the algorithm and workflow are completely documented, an evaluator must still be unable to forge a valid message merely by reading the docs.

In the **Secure Design Principles** module, documenting protocols and **trust assumptions** helps:

- **Identify trust boundaries**: separate client- or partner-supplied data from verified internal information.
- **Evaluate architectural decisions before implementation**: determine whether a design step rests on evidence or untested assumptions.
- **Reduce attack surface**: clarify which ports, routes, features, or message types genuinely need to be accepted.
- **Apply least privilege and secure defaults**: never escalate privileges upon reading self-asserted sender fields; reject when verification conditions are missing.
- **Enforce defense in depth and fail securely**: limit consequences if one component or assumption fails; define error handling and test evidence.

**Lesson goal:** write a protocol specification clear enough to implement, review, and test; maintain a trust assumption register with verification sources; and test whether the design stays secure if an assumption fails.

## 2. Open Design Does Not Mean Publishing All Secrets

This principle is often misunderstood in two opposite ways:

1. **"Showing the protocol to others makes it insecure."** If the system prevents forgery only because adversaries do not know encoding rules or parameter names, that mechanism is fragile. Independent review catches issues early.
2. **"Following open design means posting keys, production configs, and internal diagrams."** False. Open design encourages **designs that can be evaluated**; it does not require disclosing secret keys, passwords, tokens, customer data, or operational details that create unnecessary risk.

| Information Type | How Should It Be Handled? | Examples |
|---|---|---|
| **Protection mechanisms and security requirements** | Clearly described for developers, reviewers, and integrators; publish appropriate portions | Signature verification rules, replay protection, check ordering |
| **Protocol format and state model** | Testable specification without relying on guessing from code | Headers, versions, errors, retries, schemas, valid state transitions |
| **Trust assumptions and limits** | Record conditions, accountable owners, and verification evidence | "The proxy strips client-supplied identity headers" |
| **Real keys, passwords, tokens, secrets** | Protect via secret management; exclude from public docs or tests | Webhook HMAC keys, token signing keys, DB credentials |
| **Sensitive operational details** | Share on a need-to-know basis with authorized parties; not required to be public | Private IPs, production account names, sensitive recovery runbooks |
| **Real data and secret-bearing evidence** | Use synthetic or redacted data; restrict access to live evidence | Access logs, sample payloads containing personal data |

Complete documentation **is not proof** that a system is protected. The value of open design emerges when the specification can be **implemented, reconciled with live configurations, and verified via tests**, including failure scenarios.

## 3. What Is a Protocol and How Detailed Should Documentation Be?

In secure design, a **protocol** is the set of rules governing message exchanges and state across parties: formats, ordering, checks, outcomes, errors, and retry behavior. Even a single HTTP endpoint can constitute a business protocol if security depends on event ordering and cross-party verification.

A useful specification answers:

1. **Which principals** participate? How is each identity verified?
2. **Which assets** need protection? What actions may the receiver perform?
3. **Which entry points** accept messages, over what transport and protection layer?
4. **Which fields** appear in messages, and how are they encoded and canonicalized?
5. **What sequence** governs sending, verification, processing, and responding? Which steps must finish before side effects occur?
6. **Which states are valid** and which state transitions are permitted?
7. **How are authentication, tamper resistance, and replay protection** produced and verified?
8. **Which authorization decisions** bind to subject, action, resource, and context?
9. **How are timeouts, errors, retries, duplicates, versions, and rollbacks** handled?
10. **Which trust assumptions** are relied upon; who upholds and tests them?

Docs saying merely "the API accepts JSON and returns 200" cannot support reviewing a payment, authorization, transfer, or data-export flow. Specifications must be precise enough that two independent implementers interpret them identically and testers can write negative tests.

### 3.1. Protocol Specification Skeleton

| Section | Minimum Content | Questions to Answer |
|---|---|---|
| **ID, purpose, version** | Protocol name, objective, owner, active versions | Could a v1 message be misinterpreted under v2? |
| **Actors and assets** | Client, server, gateway, worker; data and privileges involved | Who can trigger actions that modify data? |
| **Trust boundaries** | Points moving from less-trusted inputs to higher-privilege zones | Which headers or fields can be spoofed? |
| **Transport** | HTTP/TLS or other channel, endpoints, ports, connection constraints | Are there alternate paths bypassing the gateway? |
| **Message schema** | Fields, types, bounds, encoding, lengths, valid values | How are duplicate headers, nulls, empty strings, or unknown fields handled? |
| **Security properties** | Authentication, integrity, authorization, confidentiality, freshness | What does a signature prove, and what does it not prove? |
| **Sequence and state** | Check ordering, transitions, checkpoints creating side effects | Do duplicate deliveries execute twice? |
| **Error contract** | Parse errors, bad credentials, timeouts, conflicts, retries | Under which cases must the system fail closed? |
| **Key/credential lifecycle** | Provisioning, rotation, revocation, and scoping | Can keys be revoked without rewriting the whole protocol? |
| **Versioning and compatibility** | Upgrades, deprecation, migration conditions | Can legacy versions bypass newer checks? |
| **Observability and evidence** | Audits, metrics, alerts, tests linked to requirements | Can we prove requests were rejected before side effects? |

Not every protocol requires every section in identical depth. Detail should scale with **risk and complexity**; critical security assumptions must always be explicit and testable.

## 4. Trust Assumptions: Conditions Relied Upon Without Self-Proof

A **trust assumption** is a condition assumed true for a security design decision to work. It differs from a **security guarantee**, which is a property enforced by controls with evidence showing it holds within a defined scope.

For example:

- **Assumption:** "Only the trusted gateway can generate the `X-Verified-User` header."
- **Control:** the gateway strips client-supplied headers and injects the header from verified identity; the backend accepts traffic exclusively from the gateway via network/identity controls.
- **Evidence:** tests sending `X-Verified-User: admin` directly from a client confirm no privilege escalation; tests reaching the backend directly are blocked.

Without those two controls, "the header is trusted" is merely a wish.

### 4.1. How to Write a Testable Trust Assumption

Each critical assumption should record:

- Unique **ID** and clear affirmative statement—avoid vague claims like "the internal network is safe."
- **Trust source:** identity, system, or component supplying the attribute.
- **Boundary and asset:** which action this condition enables and which data it affects.
- **Conditions and limits:** validity window, scope, environment, versions.
- **Accountable owner** maintaining the condition.
- **Enforcing controls** and existing verification evidence.
- **Impact if violated** and required behavior when the condition cannot be verified.
- **Re-review triggers** when topology, identities, libraries, or protocols change.

### 4.2. Trust Assumption Matrix for a Multi-Tenant Application

| ID | Trust Assumption | Control / Proof Source | If Assumption Fails |
|---|---|---|---|
| TA-01 | User tokens are verified before establishing identity | Token validator checks signature, issuer, audience, expiry, and relevant policy | Do not treat principal as valid; deny action |
| TA-02 | Tenant ID for authorization is not client-decided | Membership from trusted source; resource tenant read from DB; policy checks relationship | Never widen scope from client input |
| TA-03 | Only trusted gateway injects auth claims into app | Block direct backend access, strip headers, authenticate gateway → app channel | Distrust header, grant no privileges |
| TA-04 | System clocks are accurate enough for event time checks | Monitor clock skew; explicit time bounds; deduplicate with event IDs | Reject out-of-window events, alert on skew |
| TA-05 | Integration keys remain secret and bound to the right partner | Secret manager, privilege separation, rotation, access audits | Revoke/rotate key, bound impact, investigate |
| TA-06 | Queue/jobs accept tasks only from authorized sources | Queue ACL/IAM, verify job provenance, bounded worker rights | Refuse job execution without verified source/conditions |
| TA-07 | Database reliably enforces tenant bounds | Data policies and cross-tenant query tests | API layer must not treat DB as its sole safeguard |
| TA-08 | Critical logs/audits cannot be arbitrarily deleted by callers | Separate write/read/delete permissions, monitor pipeline | Handle telemetry loss per business requirements |

Assumptions must tie to **specific security requirements and threats**, not generic statements like "trust TLS, trust cloud, trust employees." Broad assumptions should be broken into provable assertions or documented residual risks.

## 5. Mapping Trust Boundaries and Message Flows Before Coding

Consider a partner sending payment webhooks to a SaaS platform. Path: **external partner → ingress → webhook receiver → event store/queue → worker updating payment status**.

~~~mermaid
flowchart LR
    P["External partner"] -->|"HTTPS + message"| G["Public Gateway"]
    G --> A["Webhook Receiver: verify origin and integrity"]
    A --> S[("Event store: deduplication, durable")]
    S --> Q["Queue / worker"]
    Q --> D[("Payment DB")]
    A --> L["Audit / alerting"]
    Q --> L
~~~

Boundaries to verify:

1. **Partner → gateway:** untrusted network source; TLS protects the channel when configured properly yet **does not authorize business actions on its own**.
2. **Gateway → receiver:** never trust client identity headers; the app trusts gateway claims only with origin proof and blocked direct access.
3. **Receiver → event store:** only verified valid events are persisted as eligible commands; malformed events create no side effects.
4. **Event store/queue → worker:** records or messages may duplicate, arrive late, or retry; never trust a `verified=true` flag if it can be forged.
5. **Worker → payment DB:** the worker uses least-privilege identity and verifies payment state, tenant, and transition validity before writing.

### 5.1. Data Categories with Different Trust Levels

| Information | Trust Immediately? | Must Verify |
|---|---|---|
| HTTP headers sent by caller | **No** | Syntax, valid values, authorization to use; signature if specified by protocol |
| Source IP observed behind proxies | **Not by default** | Trusted proxy chain, forwarding config, network controls; IP alone proves no authorization |
| Payload with valid HMAC signature | **Only for integrity and key-holding source under assumptions** | Correct partner key, timestamp, replay protection, business permissions |
| User ID, role, tenant ID in body | **No** | Identity/permission relationship from server-controlled sources |
| Claims from gateway or identity provider | **Conditionally** | Verify issuer, audience, channel, freshness, and trust boundaries |
| Queue record sent by internal service | **Conditionally** | Producer permissions, schema validity, idempotency, runtime execution policy |

**Rule:** a field becomes trustworthy only within **a defined scope** after passing its corresponding control. Never equate "the request was authenticated" with "the sender is authorized to act on this object."

## 6. Complete Example: Signed Payment Webhook Specification

The example below is an **illustrative protocol** for practicing specification writing—**not an industry standard or verified production implementation**. In real integrations, follow the partner's specification and review code, libraries, and key policies.

### 6.1. Scope and Security Goals

**Protocol ID:** `PAYMENT-WEBHOOK/V1`. Partners send transaction updates over HTTPS to `POST /integrations/payment/webhook`.

**Assets:** transaction data, partner-to-merchant bindings, payment states, event IDs, and integration keys.

**Security goals:**

- Accept only messages with verified integrity and origin using the key of the **right partner/merchant**.
- Prevent unauthorized reprocessing of duplicate events and reject stale or far-future messages.
- Apply only actions and resources permitted by the protocol; webhooks never grant administrative privileges.
- Never persist payment updates before completing critical checks.
- Define clear, testable error behavior without leaking keys or sensitive payloads in logs.

**What cannot be inferred:** a valid HMAC signature **does not prove** partner-issued business data is factually accurate, does not guarantee tenant isolation if keys are misassigned, and does not provide non-repudiation in the asymmetric-signature sense because both sides share the secret key.

### 6.2. Message Format

Use HTTP `POST`, `Content-Type: application/json`, and a **UTF-8 byte** request body sent per agreed transport rules. Example request:

~~~http
POST /integrations/payment/webhook HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Webhook-Version: v1
X-Webhook-Partner: partner-demo
X-Webhook-Event-Id: evt-2026-0007
X-Webhook-Timestamp: 1796259600
X-Webhook-Signature: <base64-hmac-sha256-signature>

{"event_id":"evt-2026-0007","merchant_id":"merchant-A","type":"payment.succeeded","payment_id":"pay-187","amount_minor":125000}
~~~

This is a **simulated message**; sample timestamps, identifiers, domains, and signatures are not for real integration. A standardized protocol must further specify:

| Field | Illustrative Requirement | When Invalid |
|---|---|---|
| `X-Webhook-Version` | Exact string `v1` in this version | Reject unsupported version |
| `X-Webhook-Partner` | Existing partner ID mapped to a key and allowed merchant set | Do not authenticate, do not process event |
| `X-Webhook-Event-Id` | ASCII string with character/length bounds; single value per request | Reject ambiguous format or duplicate header |
| `X-Webhook-Timestamp` | ASCII decimal Unix seconds with syntax bounds | Reject malformed syntax or out-of-window time |
| `X-Webhook-Signature` | Single Base64 value representing exact 32-byte SHA-256 MAC | Reject invalid or duplicate value |
| Body | JSON matching schema/size bounds, encoding, and supported event types | Create no business tasks |
| `merchant_id`, `payment_id` | Must resolve to the right partner, tenant, and transaction in DB | Do not affect out-of-scope transactions |

**Common pitfall:** HTTP headers may be normalized or coalesced by proxies/frameworks when duplicated. Specs must define handling for **repeated headers, encoding, invalid bytes, altered bodies, transfer encoding, and size limits**; never assume all libraries parse headers and bodies identically.

### 6.3. Exact Bytes Signed

For V1, both parties agree:

~~~text
signing_input =
    ASCII("v1\n")
    || ASCII(timestamp_header) || ASCII("\n")
    || ASCII(event_id_header) || ASCII("\n")
    || raw_body_bytes

mac_bytes = HMAC-SHA-256(secret_for_partner, signing_input)
signature_header = Base64(mac_bytes)
~~~

Here:

- `||` denotes **byte** concatenation, not concatenating JSON objects or post-parse strings.
- `timestamp_header` is an exact ASCII digit string without whitespace or syntax variants.
- `event_id_header` is restricted to ASCII to prevent encoding discrepancies across implementations.
- `raw_body_bytes` are the exact body bytes received by the verifier per the HTTP contract at the app boundary, **before JSON parsing or re-serialization**. Proxies must not silently transform bodies ahead of verification without matching spec rules.
- Never hash parsed-and-re-serialized JSON unless the protocol specifies strict canonicalization; key order and whitespace can change.

The signature depends on a secret key and message; **never write real key values into specifications**. Stating that the algorithm is HMAC-SHA-256 is not a secret to hide.

### 6.4. Receiver Processing Sequence

~~~mermaid
sequenceDiagram
    participant P as Partner
    participant A as Webhook API
    participant K as Key/Policy Store
    participant E as Event Store
    participant W as Worker
    participant D as Payment DB
    P->>A: POST body + headers + MAC
    A->>A: Check limits, syntax, version
    A->>K: Look up key for partner (least privilege)
    K-->>A: Key or explicit error
    A->>A: Verify HMAC, timestamp, and ID
    A->>A: Parse schema, check merchant and event type
    A->>E: Persist verified event, deduplication key
    E-->>A: Durable commit
    A-->>P: 202 Accepted (only after commit)
    E->>W: Controlled dispatch/retry
    W->>D: Verify state, apply idempotently
    D-->>W: Result
~~~

Mandatory ordering: **never make business changes before verifying partner identity, integrity, freshness, merchant authorization, and event constraints**. The event store should enforce an appropriate unique constraint, such as `(partner_id, event_id)`, and track processing state so retries do not apply actions twice.

A duplicate `event_id` with **the exact same validly received payload** may receive an idempotent response per the published contract; the same ID with a different payload must be rejected and flagged for investigation. Never treat every duplicate blindly as a new transaction. When processing payment events, workers must also verify **valid state transitions** to prevent "succeeded → pending" reversals or double credits across distinct event IDs.

### 6.5. Pseudocode for Cryptographic Verification

The Python snippet below **illustrates the verification contract**, not a complete webhook handler; it omits full HTTP parsing, key lifecycle, IAM, and transaction persistence:

~~~python
import base64
import binascii
import hashlib
import hmac


def verify_mac(secret: bytes, timestamp: str, event_id: str,
               raw_body: bytes, signature_b64: str) -> bool:
    # Caller must reject duplicate headers and validate charset/length first.
    if not timestamp.isascii() or not timestamp.isdecimal():
        return False
    if not event_id.isascii() or not event_id:
        return False

    signed = (
        b"v1\n"
        + timestamp.encode("ascii") + b"\n"
        + event_id.encode("ascii") + b"\n"
        + raw_body
    )
    expected = hmac.new(secret, signed, hashlib.sha256).digest()
    try:
        supplied = base64.b64decode(signature_b64, validate=True)
    except (ValueError, binascii.Error):
        return False
    return hmac.compare_digest(expected, supplied)
~~~

Production code must validate **character sets and length bounds on event IDs**, not only ASCII; timestamps must be canonical with bounded digit counts, rejecting Unicode equivalents or integer overflow. The handler must validate the time window before authorizing processing and handle key-store errors **by denying access**. `hmac.compare_digest` reduces content-dependent timing branches during signature comparison, though it does not eliminate all side channels outside the verification path.

### 6.6. Replay, Time Windows, and Retries

Replay protection relies on **two complementary layers**:

1. **Freshness:** timestamps must fall within an acceptable offset relative to a managed clock; e.g., an illustrative policy allows ±5 minutes. Actual windows must be agreed with partners and balanced against network delays, retries, and clock skew.
2. **Idempotency/deduplication:** enforce unique event IDs in durable storage long enough per policy so retries never apply effects twice, even under concurrent workers or restarts.

If a partner retries after 5 minutes, **the spec must state clearly** whether they generate a fresh timestamp and MAC or rely on another mechanism; never silently widen the acceptance window. Unsynchronized clocks or unclear windows are **trust assumptions** requiring an accountable owner.

### 6.7. Error Contract and Safe Handling Rules

| Situation | Illustrative Behavior | What Never to Do |
|---|---|---|
| Missing/duplicate headers, oversized body, or syntax error | Return appropriate client error; persist no valid event | Parse ambiguously and accept |
| Invalid signature or unrecognized partner | Reject without leaking key details | Iterate over every partner's key to "find one that matches" |
| Out-of-window timestamp or suspicious replay | Reject / respond idempotently per contract; audit safely | Execute the event a second time |
| Valid signature, but merchant not owned by partner | Reject business action and emit alert signal | Trust `merchant_id` in body as proof of authority |
| Key/policy store timeout | Do not accept event as verified; optionally return transient error for retry | Skip verification because the system is busy |
| Unable to persist durably to event store | Do not return success for an unpersisted event | Return `202` and drop the event |
| Worker fails while applying event | Controlled retry, track state; idempotent | Debit or credit twice |

Specific HTTP response codes must be agreed with partners, especially **which codes trigger retries**. This example returns `202 Accepted` after commit, while other systems use `200 OK` or other conventions. Never confuse an HTTP acknowledgment with a guarantee that business processing already finished.

## 7. Binding Trust Assumptions Directly to the Protocol

A specification must not stop at "use HTTPS + signatures." Record **what the protocol itself does not guarantee**:

| ID | Webhook Trust Assumption | Evidence to Prepare | If Violated |
|---|---|---|---|
| W-TA01 | HMAC keys are provisioned only to the right partner and authorized receiver | Key provisioning workflow, secret store permissions, rotation checks | Origin untrusted; revoke/rotate key |
| W-TA02 | Receiver gets exact raw body bytes unaltered | Tests with reordered JSON keys, whitespace, and Unicode; gateway config | Reject mismatched signatures; never re-serialize and verify |
| W-TA03 | Partner ID maps to the right key and permitted merchants | Mapping audits and cross-partner merchant tests | Never update out-of-scope transactions |
| W-TA04 | System clocks stay within allowed skew | Time monitoring and boundary timestamp tests | Never widen window indefinitely on clock drift |
| W-TA05 | Event IDs have sufficient uniqueness and durable deduplication | Unique constraints, concurrency/restart/retry tests | Never rely on process memory as the sole guard |
| W-TA06 | Only authorized components can enqueue worker tasks | Queue IAM/ACLs, event store controls, worker validation | Worker rejects unqualified messages |
| W-TA07 | Worker cannot alter transactions outside valid tenant/merchant | Effective DB privilege tests, resource policy, state machine | Bound impact with least privilege and state checks |
| W-TA08 | Receiver does not leak keys, sensitive payloads, or auth headers in logs | Inspect sample audits/logs and log read permissions | Fix leak source, investigate/rotate if needed |

A trust assumption **is not "verified" simply because it sits in a table**. It must have an owner and link to configs, tests, execution results, or accepted boundaries.

### Rewriting a Vague Assumption

**Vague:** "The partner is trusted; all their webhooks are valid."

**Testable:** "The receiver processes an event only after verifying the MAC with partner `P`'s dedicated key, valid timestamp and ID, allowed event type, and `merchant_id` present in the server-managed mapping; the worker updates only transactions for that merchant in a valid state. Any unverified step produces zero side effects."

The second version both pinpoints **where to verify** and prevents turning authentication into **unbounded business authority**.

## 8. Documenting Versioning, Changes, and Compatibility

Deployed protocols often have parties upgrading at different times. Writing only "supports v1 and v2" leaves room for **downgrade** bugs, where a party intentionally or accidentally falls back to a weaker version.

When evolving a protocol, specify:

- **Version negotiation:** where does the client declare version? How does the server choose? Is fallback permitted, and when?
- **Field semantics:** do identically named and typed fields shift meaning? Which parts are signed?
- **Schema compatibility:** are new fields optional or mandatory? How are unknown fields handled?
- **Algorithms and keys:** key/algorithm migration paths, overlap windows, and revocation rules.
- **Deprecation timeline:** who owns retiring old versions and the criteria for disabling them?
- **Rollback:** if rolling back the app, could v2 events or tokens be misinterpreted or bypass checks?

**Security rule:** servers must not fall back automatically to an unsupported version when a newer version fails verification. Distinguish **"unsupported version"** from **"invalid signature on the chosen version."**

### Example Version Table

| Version | Status | Verification Mechanism | Handling Rule |
|---|---|---|---|
| v1 | Supported currently | HMAC-SHA-256 over defined byte sequence | Run full v1 checks; never skip freshness |
| v2 | In design | Unfinalized: requires security review and new tests | Reject in production until approved |
| Legacy unversioned | Not accepted | Mechanism lacks explicit contract | Reject; do not infer as v1 |

Never keep an unsigned legacy endpoint as a "fallback" when v1 errors. Fallbacks must uphold all mandatory security properties.

## 9. Documenting Error Paths and Fail-Secure Behavior

In a protocol, **error handling is part of security design**, not an afterthought bolted on after coding.

### 9.1. Errors Requiring Explicit Specification

| Error | Design Question | Typical Safe Behavior |
|---|---|---|
| Cannot verify identity | May execution continue? | Deny actions requiring identity |
| Missing or invalid verification key | Allow a default key? | Never use weak/static secrets; reject and log appropriately |
| Invalid signature | Try a different parser or skip verification? | Reject with zero side effects |
| Out-of-order / missing message | Allow state skipping? | Accept only valid transitions or trigger resync |
| Timeout between services | Was it durably persisted, and what triggers retry? | Separate durable receipt from completion; enforce idempotency |
| Duplicate message | Same payload or same ID with altered payload? | Do not run twice; detect conflicts |
| Unknown version | Guess version or fall back? | Reject or route through defined migration flow |
| Audit or monitoring unavailable | Does business policy mandate audit before execution? | Apply policy per sensitivity tier; never silently drop critical evidence |

**Fail securely does not mean** every error must shut down the entire application. Isolate operations that can stay safely available from sensitive actions requiring valid authorization.

### 9.2. Atomicity and Write Ordering

If the receiver **returns success before persisting the event**, the partner may stop retrying while the system drops the transaction. If the worker **updates balances before marking the event processed** without proper idempotency, retries can cause duplicate effects. For payment workflows, document transaction boundaries, outbox/inbox patterns or equivalent guards, processing states, and crash recovery.

Documentation must highlight **where side effects happen and what stops invalid side effects**, not just happy-path arrows.

## 10. From Protocol to Requirements and Testing

### 10.1. Security Requirements Matrix

| Requirement | Mandatory Condition | Evidence |
|---|---|---|
| OD-01 | Complete spec of actors, formats, states, versions, and errors | Document review and test vectors |
| OD-02 | Never trust client inputs as identity/permissions without verification | Spoofed header/body and cross-tenant/merchant tests |
| OD-03 | Accept only messages with verified integrity, origin, and freshness per protocol | Bad MAC, altered raw bytes, boundary timestamp tests |
| OD-04 | Duplicates/replays never cause duplicate side effects | Retry, concurrency, and restart tests |
| OD-05 | Workers process only events matching allowed resources and actions | IAM and negative state-transition tests |
| OD-06 | Verification, key-store, and policy errors never become ALLOW | Fault injection, verifying DB/queue unchanged |
| OD-07 | Protocol is versioned with no uncontrolled downgrade | Unsupported version and rollback tests |
| OD-08 | Trust assumptions have owners, controls, and verification | Traceability review and runtime evidence |
| OD-09 | No secrets or sensitive payment data leaked in evidence | Audit/log inspection and storage access checks |

### 10.2. Webhook Test Case Matrix

| ID | Scenario | Expected | Requirement |
|---|---|---|---|
| T01 | Valid v1 message, authorized partner and merchant | Persist event once, transition state properly | OD-02, OD-03 |
| T02 | Modify a single body byte after signing | Reject MAC; zero side effects | OD-03 |
| T03 | Alter timestamp or event ID without recomputing MAC | Reject MAC | OD-03 |
| T04 | Missing, duplicate, or malformed signature header | Reject ambiguous format | OD-01, OD-03 |
| T05 | Sign with partner A's key while claiming partner B | Must not authenticate under B's key | OD-02, OD-03 |
| T06 | Valid MAC for partner A referencing partner B's merchant | Never update out-of-scope data | OD-02, OD-05 |
| T07 | Expired or far-future timestamp | Reject per time bounds | OD-03 |
| T08 | Replay identical event ID and body | Never charge or ledger twice | OD-04 |
| T09 | Same event ID with different body | Reject conflict, audit appropriately | OD-04 |
| T10 | Two concurrent requests with identical event ID | Unique constraint/idempotency keeps single effect | OD-04 |
| T11 | Key store timeout | Unverified, never accepted as valid | OD-06 |
| T12 | Worker crashes after event persisted | Recovery/retry neither loses nor duplicates effect | OD-04, OD-06 |
| T13 | Unsupported `v2` or missing version header | Reject; no uncontrolled fallback | OD-07 |
| T14 | Valid message requesting illegal state transition | Worker refuses invalid state write | OD-05 |
| T15 | Spoof gateway header or call backend directly | No privilege escalation or check bypass | OD-02, OD-08 |
| T16 | Trigger errors and inspect audit logs | No secrets leaked; adequate investigative context | OD-09 |

A test is marked `PASS` only after running against a **specific version, environment, and configuration**, checking both responses **and actual state in the event store, queue, and DB**. The table above is a **proposed test suite**, not executed results.

### 10.3. Byte-Exact Test Vectors

Good protocol docs include **test vectors** with:

1. Synthetic test-only keys, distinct from real secrets.
2. Exact body byte sequences and fixed field order.
3. Exact timestamps and event IDs.
4. Byte/hex/Base64 signing inputs for side-by-side comparison.
5. Expected signatures alongside invalid variants.
6. Protocol version and time policy used in the test.

When building vectors, do not rely solely on one framework's `json.dumps` without fixing encoding and byte transmission. Two clients in different languages must derive identical bytes per spec.

## 11. Protocols Involving Queues, Workers, and Resource Authorization

Security flows rarely end at one HTTP request. In asynchronous architectures, **internal protocols** between APIs and workers also need specs:

| Property | What Must Be Documented |
|---|---|
| **Producer identity** | Which services may enqueue jobs; how is origin verified? |
| **Message schema** | Job ID, version, action, resource ID, verified tenant context |
| **Authorization model** | How are permissions checked at job creation, execution, and result download? |
| **Queue semantics** | Duplicates, out-of-order delivery, retries, delay bounds? |
| **Execution state** | PENDING/RUNNING/COMPLETED/FAILED states and legal transitions |
| **Idempotency** | Which store tracks completion; how are double side effects prevented? |
| **Workload privilege** | What DB/storage permissions does the worker hold; how are scope escapes blocked? |
| **Failure behavior** | Missing policy, missing secret, DB timeout, malformed message, or revoked access |

**Confused deputy bugs** arise when a low-privilege client tricks a high-privilege service into acting out of scope—for example, injecting `tenant_id` or `admin=true` into a job that a trusting worker uses to read another tenant's data. Specs must state **what authoritative source the worker uses**, never relying blindly on self-asserted message fields.

If the API authenticates users yet workers skip object checks because "jobs come from an internal queue," one flawed trust assumption cuts across layers. Combining **least privilege, resource policies, execution-time validation, and auditing** bounds damage.

## 12. Managing Documentation Across the Change Lifecycle

Protocol documentation must be a **living asset**, not a diagram drawn once. Whenever code, gateways, partners, policies, or authorization models change, docs and trust assumptions can go stale.

### 12.1. Minimum Artifacts to Maintain

- **Versioned protocol spec:** schemas, byte-level rules, sequences, states, errors, retries, versioning.
- **Trust assumption register:** ID, owner, boundary, conditions, evidence, risk if violated.
- **Threat model:** spoofing, tampering, replay, key leak, gateway bypass, double execution, tenant escape.
- **ADR (Architecture Decision Record):** chosen design, rejected options, trade-offs, re-evaluation triggers.
- **Test suite and test vectors:** traceability from requirements to valid, forgery, and failure tests.
- **Deployment evidence:** effective config, key/policy versions (minus secrets), gateway posture, test results, audits.
- **Operational runbook:** key expiration, key rotation, retry failures, drift detection, incident response.

### 12.2. Sample Trust Assumption Record

~~~yaml
id: TA-WEBHOOK-03
statement: "Each partner can authenticate events only for assigned merchants"
asset: "Per-merchant payment state"
trust_boundary: "Partner webhook -> receiver -> payment worker"
owner: "Payment Integrations Team"
source_of_truth: "Server-managed partner/merchant mapping"
enforcement:
  - "Look up key by declared partner and verify MAC"
  - "Verify event merchant belongs to partner before accepting"
  - "Worker verifies payment belongs to valid merchant"
failure_behavior: "DENY; create no payment side effects"
evidence: "Tests T05, T06, T14 and policy/runtime review"
review_trigger: "Change in partner, key, tenant mapping, or event schema"
status: "ASSUMED_UNTIL_VERIFIED"
~~~

**This is an illustrative template**, not lesson YAML metadata and not tested proof. The `status` field here tracks the **assumption's verification status**, not a document authoring workflow. Once tests run, link concrete test results and scope bounds.

### 12.3. Architecture-Change Reviews

Whenever a significant change arrives, ask:

1. Were **new actors, endpoints, trust boundaries, or key holders** added?
2. Did headers, schemas, encodings, or identity sources change?
3. Does a new path bypass existing verification or authorization?
4. Do retry, state, and timeout rules remain valid under new traffic or technology?
5. Were prior assumptions invalidated by topology, secret manager, identity provider, or gateway changes?
6. Are test vectors, threat models, and runbooks updated?

If any answer is unclear, send security-relevant changes through **pre-deployment review** instead of treating them as routine doc edits.

## 13. Common Mistakes

### 13.1. "Our Secret Protocol Is Hard to Attack"

Algorithms and formats can leak via client code, integration docs, reverse engineering, or operational mistakes. **Fix:** assume adversaries know the design; rely on analyzed cryptography, permission checks, and sound secret management.

### 13.2. Documenting Only the Happy Path

Missing timeouts, duplicates, reordering, restarts, rollbacks, and key revocation cause each service to invent ad-hoc fallbacks. **Fix:** document state machines, error tables, and idempotency clearly; test failure paths.

### 13.3. Treating "Over HTTPS" as Authorization

TLS protects the transport channel when configured properly; it never indicates which transactions a caller may modify. **Fix:** separate channel, identity, integrity, freshness, and authorization.

### 13.4. Trusting Headers or Claims at the Wrong Boundary

The app reads `X-Verified-User: admin` from clients with no proof a trusted gateway inserted it. **Fix:** strip untrusted headers, restrict network paths, and verify origin.

### 13.5. Signing JSON Strings After Re-Parsing

Parsers across languages alter key ordering, whitespace, numeric formatting, and Unicode. **Fix:** specify exact raw bytes or full canonicalization rules; verify with multi-language vectors.

### 13.6. Sharing One Key Across All Partners

One compromised key lets attackers spoof every partner and complicates single-partner revocation. **Fix:** partition keys by principal and purpose, restrict access, and enforce rotation.

### 13.7. Failing to Bind Signatures to Resource Permissions

A valid HMAC only proves the creator held the key (under assumptions), not that the merchant or action is authorized. **Fix:** check partner–merchant–payment links against trusted data and policy.

### 13.8. Recording Trust Assumptions and Never Re-Checking Them

Once-private systems acquire public load balancers; IAM rights and queue flows drift. **Fix:** assign owners, tests, review trails, and re-evaluation triggers on major changes.

### 13.9. Putting Real Secrets in Design Docs

Specs circulate widely and linger. **Fix:** use placeholders, dummy test keys, and references to secret managers without copying live secrets.

### 13.10. "We Have a Diagram, So It's Secure"

Diagrams state intent, not live configs or failure behavior. **Fix:** reconcile specs with configs and test target builds/environments; record residual risks.

## 14. Practice Exercise: Documenting a Temporary Access Protocol

An internal system lets staff request 30-minute read access to reports. Clients call the API; the API creates requests, reviewers approve, and workers provision access. The team currently wrote:

> "Logged-in users submit requests over HTTPS, admins approve, and the worker grants access. The system is trusted because all components are internal."

The doc omits whether approvers can self-request, which resources access binds to, whether requests can be altered post-approval, where workers fetch authority, policy failure behavior, and retry handling.

**Tasks:**

1. Identify at least **three trust boundaries** and **six open trust assumptions**.
2. Write a **protocol contract** covering creation, approval, and execution: messages, versions, states, identifiers, permissions, errors.
3. Propose a mechanism **ensuring approval binds to the exact version/content**, blocks self-approval, and prevents double execution.
4. Write at least **five negative test cases** plus one dependency-failure test case.
5. Specify which details belong in review docs versus a secret manager.

### Solution Hints

**Boundaries:** client → API; API → policy/workflow store; workflow store/queue → worker; worker → entitlement system.

**Assumptions to state explicitly:** tokens are genuinely verified; reviewer role is active and scoped; reviewer differs from maker by personal identity; approved snapshots are immutable; queues accept events only from authorized producers; workers lack privileges outside granted resources; clocks/TTL are handled consistently; logs cannot be deleted by operators under review.

**Proposed protocol:** requests carry `request_id`, `revision`, verified `maker_person_id`, `resource_id`, `action`, `expires_at`, and a content snapshot. States: `DRAFT → PENDING → APPROVED → EXECUTING → EXECUTED`, plus reject/cancel/expire branches. Approvals bind to `request_id`, `revision`, and content digest; approvers must not equal makers and must hold valid scope. Workers verify state and revision, run with bounded privileges, enforce idempotency, and revoke upon expiry.

| Negative Test | Outcome |
|---|---|
| Maker calls approve on own request | Rejected; no approval recorded |
| Project B reviewer approves Project A access | Rejected for out-of-scope authority |
| Maker edits resource/role after approval | Prior approval is invalidated |
| Replay approve/execute event | Does not grant access twice or extend unexpectedly |
| Client spoofs `approved=true` or `role=admin` | Server decision unaffected |
| Policy store timeout | Never defaults to ALLOW or provisions access |

**Documentation:** share states, algorithms, conditions, and workflows with reviewers; **exclude** real tokens, secret keys, passwords, or production access info. Sanitize test evidence appropriately.

## 15. Pre-Deployment Specification Review Checklist

- [ ] Purpose, owner, version, assets, and threat model of the protocol are defined.
- [ ] Every actor, identity, and trust boundary is clearly documented.
- [ ] Message schemas, data types, bounds, encodings, and signed bytes (when using crypto) are precisely defined.
- [ ] Authentication, integrity, confidentiality, freshness, and authorization mechanisms are cleanly separated.
- [ ] Self-asserted client data is never used as authority without verification.
- [ ] Secrets, keys, tokens, and sensitive data are protected; no reliance on algorithm secrecy.
- [ ] Trust assumptions have IDs, owners, controls, evidence, and violation handling.
- [ ] Duplicates/replays, timeouts, reordering, disconnects, crashes, restarts, and side effects are addressed.
- [ ] State machines, error rules, retries, and idempotency are explicitly documented.
- [ ] Least-privilege requirements apply to receivers, queues, workers, and data stores.
- [ ] Versioning, deprecation, key rotation, and rollback paths introduce no dangerous downgrades.
- [ ] Byte-exact test vectors, positive tests, forgery tests, and fault tests exist.
- [ ] Review reconciled documentation against live configs and observed behavior.
- [ ] ADR, traceability (threat → assumption/control → test → evidence), and residual risks are recorded.
- [ ] Re-evaluation schedule or triggers exist for partner, protocol, topology, IAM, or trust-boundary changes.

**Conclusion:** Documenting protocols and trust assumptions turns **open design** into an auditable engineering practice. Specify messages, execution order, verification logic, privilege bounds, states, and errors; pinpoint **what each part of the system trusts** and the evidence enforcing that trust. A secure design needs no secrecy about how it operates: its protections must hold even when evaluators read the full specification, while **secret keys and sensitive data always stay separately managed**.
