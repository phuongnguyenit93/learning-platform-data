# Logging Access Denials Without Leaking Data Using Aspects (AOP)

## 1. Goals and Scope

A system with access control needs to know **who attempted what kind of operation, whether it was allowed or denied, and why for investigation**. Such recording helps detect unauthorized access, diagnose policy misconfigurations, and support auditing. Yet logging denials itself can become a new leak channel if advice prints raw arguments, resources, error messages, tokens, record contents, or entire principal objects.

With **Aspect-Oriented Programming (AOP)**, permission checks and outcome logging can be placed at the **join point** of a business-meaningful operation. Advice intercepts before the call, coordinates with the policy evaluator, denies execution when unauthorized, and emits a **sanitized audit event**. Crucially, the audit must be useful for investigation while **containing no data the denied caller is forbidden to learn**.

After this lesson, you will be able to:

- Place a **Policy Enforcement Point (PEP)** at operation boundaries and record `DENY` consistently.
- Distinguish **caller responses**, **internal audit events**, **technical logs**, and **aggregated metrics**.
- Define loggable fields using an allowlist; strip secrets, payloads, sensitive resource metadata, and unvetted error messages.
- Design an `action/decision/reason/time/correlation` event schema with controlled identity, granularity, and access rights.
- Handle **nonexistent resources, different tenants, wrong owners, missing permissions, and policy errors** without accidentally disclosing resource existence or attributes.
- Defend against log injection, excessive cardinality, audit sink overload, duplicate advice calls, async bugs, race conditions, and bypass call paths.
- Inspect a **runnable Java 17** example using a JDK dynamic proxy to illustrate AOP-style interception.

This lesson focuses on **general foundational and advanced AOP**. Differences between proxy interception and weaving are explained by the practical capabilities of each technique; no specific library API is assumed.

## 2. Access Denial Is More Than Just an Exception

Systems typically follow these steps:

```text
Caller
   |
   v
Authenticate identity (trusted identity)
   |
   v
[ AOP join point of business operation ]
   |
   +--> Identify action and resource per contract
   +--> Policy Decision Point (PDP) evaluates
   |       |
   |       +--> ALLOW -> proceed() -> business operation
   |       |
   |       +--> DENY  -> create controlled audit event
   |                     -> do not call proceed()
   |                     -> return safe error to caller
   |
   +--> Clean up scope, state, telemetry
```

Roles:

| Component | Responsibility |
|---|---|
| **Authentication** | Verify subject; supply trusted principal, tenant, and permissions/delegation |
| **PDP** | Compute allow/deny from subject, action, resource, context, and policy |
| **PEP** | Enforce decision: call `proceed()` only when valid |
| **Audit producer** | Build minimal events with schema and sensitivity classification |
| **Audit sink** | Store, protect, restrict reads, control integrity and record lifecycle |
| **Client error mapper** | Return messages/statuses without disclosing denied information |

A `DENY` is a **policy decision**. It differs from `AUTHENTICATION_FAILED`, business errors, system failures, policy store outages, or calls that were allowed yet failed execution. Proper classification prevents all errors from becoming "user lacks permission," or exposing sensitive technical details in public messages.

**Core principle:** a log of a denial decision is not a dump of the entire request or object graph. It is a **purpose-built safe event** constructed from approved data.

## 3. Threat Model for Denial Logs

An attacker unable to view a target object can still observe responses, response times, error lengths, returned IDs, rate-limit behavior, or indirect data in shared logs. An operator or log collector may have access to fields the caller is forbidden to see. Therefore, two risk groups must be identified:

1. **External leaks:** messages returned to callers reveal "document exists but belongs to user X," distinguish real vs. nonexistent resource IDs, or respond differently across tenants. This is a resource-existence inference channel.
2. **Leaks into observability systems:** advice logs tokens, URLs with sensitive query strings, emails, account numbers, user objects, request bodies, SQL parameters, exception messages, or stack traces containing personal data.

Common accidental leak sources:

- `logger.info("Denied " + args)`; `Arrays.deepToString(args)`; JSON serializers automatically traversing DTOs, getters, and collections.
- `Throwable.getMessage()`, exception `toString()`, or arbitrary stack traces. Messages may embed entire payloads or data paths.
- `principal.toString()` or `resource.toString()`; objects may contain tokens, claims, or private fields.
- Automatically capturing all attributes as span tags, metric labels, tracing baggage, or MDC.
- Logging full URLs: paths and query parameters can contain tokens, verification codes, or sensitive IDs.
- Base64-encoding "for safety" while actually preserving decodable data.
- Returning `403 Forbidden: record 987 belongs to alice@...` or distinct `404` responses by resource state the caller should not know.
- Pushing denied data onto queues processed later by serializers, creating long-lived copies.

**No single regex redaction rule protects every case.** Use allowlists, classification policies, and strict bounds on both producers and consumers.

## 4. Choosing What to Record: Minimal Yet Forensically Useful

A well-designed audit event might contain:

| Field | Approved Example | Notes |
|---|---|---|
| `event_type` | `AUTHZ_DECISION` | Fixed constant set |
| `action` | `DOCUMENT_READ`, `PAYMENT_APPROVE` | Predefined action codes; never from free-form input |
| `decision` | `DENY` | Do not confuse with business outcome |
| `reason_code` | `NOT_PERMITTED`, `POLICY_UNAVAILABLE` | Meaningful enum avoiding data disclosure |
| `occurred_at` | System-generated timestamp | Properly synchronized time |
| `request_correlation` | System-issued random ID | Only on authorized channels; never put arbitrary IDs in metric labels |
| `actor_ref` | Controlled internal identifier | May be a managed pseudonym; separate read rights/retention |
| `resource_type` | `DOCUMENT` | Permitted category; ID may be omitted |
| `resource_ref` | Restricted, protected reference | Only when investigative needs require, not exported by default |
| `policy_version` | Configuration version ID | Useful when auditing decision changes |

Conversely, **never automatically emit** passwords, access/refresh tokens, session cookies, document contents, emails/phone numbers, request/response bodies, full URLs, raw principal claims, stack traces, or unfiltered exception messages.

Clearly distinguish three event tiers:

- **Strictly protected audit records:** for authorized investigations; may use managed references/tokens with dedicated retention and access control.
- **Routine operational logs:** should use low-sensitivity, low-cardinality fields, not an identity warehouse.
- **Metrics:** primarily count `DENY` events by normalized action or reason. **Never use actor ID, resource ID, email, or idempotency key as unbounded-cardinality labels.**

If business requirements genuinely need linking events to actors/resources, define data ownership, purpose, access rights, retention limits, and safe lookup procedures. Plain hashing of emails or small-domain IDs **does not automatically anonymize**: many values are dictionary-guessable, and deterministic hashes allow cross-time activity correlation. If pseudonymization is required, consider key-managed HMAC with scope controls and rotation matching real needs.

## 5. Disclosure Policy: Do Not Reveal Resource Existence

Suppose a user in `tenant-a` tries to read `doc-7`. Three situations are possible:

1. `doc-7` genuinely does not exist.
2. `doc-7` exists, but resides in `tenant-b`.
3. `doc-7` belongs to `tenant-a`, yet is not shared with the principal.

If the caller has no right to know the resource's status, responses for all three cases can use **a single neutral message**, such as `Not available`; protocol status codes (e.g., choosing between 403 and 404) must follow the API's security contract.

Internal records can know more detail, yet even audits should avoid directly logging the owner's email, another tenant, or the document title. If detailed reason codes are needed for analysis, classify audit access permissions and storage boundaries: never put `CROSS_TENANT_OWNER_EMAIL=...` in general logs.

**Do not promise concealment via message text alone.** Even with identical text, endpoints can still leak existence through query latency, response size, headers, redirects, retry counts, cache hits, or rate-limit behavior. Assess these side channels against the threat model and design queries accordingly.

Some systems must distinguish "unauthenticated" from "authenticated without permission"; that can be valid when the response type does not expose forbidden resources. **Define the taxonomy** and test it rather than deciding ad hoc in each advice.

## 6. AOP Interception Point: Recording Exactly Once When Policy Denies

An `around advice` can:

1. Identify the business operation from trusted metadata.
2. Identify the authenticated principal and resource to check.
3. Call the PDP; if allowed, call `proceed()` per contract.
4. If denied, construct **one sanitized `AUTHZ_DECISION/DENY` event**, skip `proceed()`, and raise a safe error.
5. On exit, clean up context and preserve application correctness.

Pseudocode:

```text
around(securedOperation):
    action = operationPolicyRegistry.lookup(joinPoint)
    if action is missing:
        denySafely(reason = POLICY_MISSING)  // fail closed

    actor = trustedIdentity.current()
    resource = trustedResourceReference(args)
    decision = policy.evaluate(actor, action, resource)

    if decision == DENY:
        audit.emit(safeEvent(
            action = action,
            outcome = DENY,
            reason = boundedReasonCode(decision)))
        throw publicSafeDenial()

    if decision == INDETERMINATE:
        audit.emit(safeEvent(action, DENY, POLICY_UNAVAILABLE))
        throw publicSafeDenial()

    return proceed()
```

This is **pseudocode** illustrating semantics, not a standalone Java program. Policies for audit sink errors are discussed separately below.

**Important boundary:** use only a dedicated exception type or a structured PDP decision to recognize **access denial errors**. Do not catch every `RuntimeException` or business error and log `DENY`, as doing so corrupts audits and masks system failures.

If policies are also checked at the database/transaction layer, a denial error may surface **after `proceed()` starts**. Systems must decide which layer owns primary audit emission to prevent double-counting a single decision. An internal `decision_id` and deduplication per logical operation can be used when strong accuracy is required; never assume each join point executes only once.

## 7. When Policy Fails: Fail Closed and Distinguish Causes

The PDP sometimes lacks sufficient data: missing principal, undetermined tenant, broken resource metadata, policy store timeout, or ACL read failure. This is never an ALLOW signal.

Outcomes to distinguish:

| Policy Result | Action at PEP | Safe Event |
|---|---|---|
| `ALLOW` | Permit proceeding | May emit allow if auditing requires it |
| `DENY` | Do not invoke task | `DENY / NOT_PERMITTED` |
| `INDETERMINATE` / policy unavailable | Do not invoke task (fail-closed) | `DENY / POLICY_UNAVAILABLE` or schema-specific outcome |
| Missing required rule/metadata | Do not invoke task | `DENY / POLICY_MISSING` |
| Unauthenticated principal | Stop at authentication boundary | `AUTHN_FAILURE` or equivalent event; never mislabel as permission denial |

**Fail closed** is the rule for access decisions: if allow cannot be proven, do not execute side effects. However, failing closed on PDP failure is **distinct** from whether the audit sink must succeed before returning an error. The two policies have different operational trade-offs.

Never push raw exceptions or internal states to callers. For observability, log vetted error categories and stable origin codes into an appropriately restricted channel without raw error strings.

## 8. Java 17 Example: Intercepting Calls and Recording a Safe DENY Event

The program below uses a **JDK dynamic proxy** as an AOP-style interception mechanism on the `Documents` interface. It demonstrates:

- `@Guarded(Action.DOCUMENT_READ)` attaches a stable operation code to the method.
- `Actor` represents an identity granted **from a trusted test scope**; in real applications, actors must be created by authentication and passed across a trust boundary.
- `requireAccess` denies when the document is missing, belongs to another tenant, or has a different owner, throwing only a single exception type with a neutral message.
- When denied, the handler **does not invoke the target method**; auditing logs only `action`, `outcome`, and `reason` from fixed enums, never logging document ID, contents, actor ID, or exception messages.
- `Store.read` rechecks permissions during actual execution inside a synchronized `Store` method, illustrating a guard close to the resource if alternate access paths exist or state changes between check and read.

Save as **DenialAuditAspectDemo.java**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

public class DenialAuditAspectDemo {
    enum Action { DOCUMENT_READ }
    enum Outcome { DENY }
    enum Reason { NOT_PERMITTED }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Guarded { Action value(); }

    record Actor(String id, String tenant) {}
    record Document(String owner, String tenant, String content) {}

    static final class AccessDenied extends RuntimeException {
        AccessDenied() { super("Not available"); }
    }

    static final class Store {
        private final Map<String, Document> documents = new HashMap<>();
        final AtomicInteger targetCalls = new AtomicInteger();

        synchronized void add(String id, Document document) {
            documents.put(id, document);
        }

        synchronized Document snapshot(String id) {
            return documents.get(id);
        }

        synchronized String read(Actor actor, String id) {
            targetCalls.incrementAndGet();
            Document document = documents.get(id);
            requireAccess(actor, document);
            return document.content();
        }
    }

    static void requireAccess(Actor actor, Document document) {
        if (actor == null || document == null
                || !document.tenant().equals(actor.tenant())
                || !document.owner().equals(actor.id())) {
            throw new AccessDenied();
        }
    }

    interface Documents {
        @Guarded(Action.DOCUMENT_READ)
        String read(String id);
    }

    static Documents guarded(Actor actor, Store store) {
        Documents target = id -> store.read(actor, id);
        return (Documents) Proxy.newProxyInstance(
                Documents.class.getClassLoader(),
                new Class<?>[] { Documents.class },
                (proxy, method, args) -> {
                    Guarded rule = method.getAnnotation(Guarded.class);
                    if (rule == null) {
                        throw new IllegalStateException("Access policy missing");
                    }
                    try {
                        requireAccess(actor, store.snapshot((String) args[0]));
                    } catch (AccessDenied denied) {
                        System.out.println("audit action=" + rule.value()
                                + " outcome=" + Outcome.DENY
                                + " reason=" + Reason.NOT_PERMITTED);
                        throw denied;
                    }
                    try {
                        return method.invoke(target, args);
                    } catch (InvocationTargetException ex) {
                        throw ex.getCause();
                    }
                });
    }

    static void tryRead(Documents documents, String id) {
        try {
            System.out.println("read=" + documents.read(id));
        } catch (AccessDenied denied) {
            System.out.println("client=" + denied.getMessage());
        }
    }

    public static void main(String[] args) {
        Store store = new Store();
        store.add("doc-7", new Document("alice", "team-a", "report-ready"));

        Documents owner = guarded(new Actor("alice", "team-a"), store);
        Documents colleague = guarded(new Actor("bob", "team-a"), store);
        Documents outsider = guarded(new Actor("eve", "team-b"), store);

        tryRead(owner, "doc-7");
        tryRead(colleague, "doc-7");
        tryRead(outsider, "doc-7");
        tryRead(owner, "missing");
        System.out.println("target_calls=" + store.targetCalls.get());
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 DenialAuditAspectDemo.java
java DenialAuditAspectDemo
```

Verified output:

```text
read=report-ready
audit action=DOCUMENT_READ outcome=DENY reason=NOT_PERMITTED
client=Not available
audit action=DOCUMENT_READ outcome=DENY reason=NOT_PERMITTED
client=Not available
audit action=DOCUMENT_READ outcome=DENY reason=NOT_PERMITTED
client=Not available
target_calls=1
```

Scenario sequence:

1. Document owner `alice` in `team-a` reads `doc-7` successfully; the returned content prints only in the **authorized result stream** of the demo program.
2. `bob` in the same tenant who is not the owner is denied; auditing logs one fixed line.
3. `eve` in another tenant is also denied, with no info about the target tenant in the audit line.
4. `alice` requests the `missing` document and receives the exact same external message.
5. `target_calls=1` proves the three requests denied at the proxy **never entered `Store.read`**; only the valid call entered.

**Intentional limitations:** this is a single-threaded, in-memory example printing to console for clarity. It **does not** provide durability, tamper-resistant auditing, cross-process atomicity, retention rules, access-controlled audit channels, or non-leakage guarantees on response timing. `synchronized` protects only one `Store` instance within one JVM. The proxy intercepts only calls through the interface; missing annotations cause the handler to throw `IllegalStateException` (fail closed in the demo), whereas production applications must map this error to a safe public response and audit configuration failures.

The `tryRead` method lives **on the caller side**, so `client=...` lines simulate public responses; they are not advice to print accessed content in audits. Returning `report-ready` on a successful read proves business results stay intact while denial events never touch that data.

## 9. How to Build a Controlled Audit Schema

Define a typed contract rather than passing arbitrary maps:

```java
// Illustrative schema example; not a standalone program.
enum AuditDecision { ALLOW, DENY }
enum AuditReason { NOT_PERMITTED, POLICY_MISSING, POLICY_UNAVAILABLE }
enum BusinessAction { DOCUMENT_READ, DOCUMENT_APPROVE }

record AuthorizationAudit(
    BusinessAction action,
    AuditDecision decision,
    AuditReason reason,
    java.time.Instant occurredAt,
    String safeCorrelationReference
) {}
```

In a real contract, `safeCorrelationReference` must be generated/normalized by a trusted component, size-bounded, and access-controlled. **Never** allow callers to pass arbitrary log strings or event names.

Design recommendations:

- **Enums/constants for action and reason:** avoid dynamically inserting raw method names or dynamic messages as reasons.
- **Trusted timestamp:** capture decision time at enforcement; add sequence/event IDs when ordering across multiple instances matters.
- **Scoped correlation:** allows looking up an authorized investigation, without arbitrarily exposing user IDs or being abused as an uncontrolled tracking identifier.
- **Field classification:** maintain a catalog of permitted fields, owners, retention limits, and access levels; new schemas must be reviewed.
- **Schema and policy versions:** when formats or allow/deny logic change, investigators need to know which rules applied; policy versions are generally far less sensitive than full policy documents.
- **Size bounds:** events must be bounded; fixed reason codes and actions prevent untrusted input from creating unbounded records.

Across environments, never enable `debugAllArguments=true` in production as a "quick fix," as it defeats the entire minimization principle. Investigations needing sensitive data must go through dedicated controlled mechanisms.

## 10. Sanitization, Escaping, and Resource Limits

Even an allowed field can be controlled by external data, such as a correlation ID or resource reference. Before emitting:

1. **Validate** length, syntax, and origin. Prefer application-generated IDs.
2. **Normalize** if required by contract; never normalize blindly in ways that alter identity.
3. **Escape** for the target format, including CR, LF, TAB, quotes, backslashes, and control characters.
4. **Limit** by final encoded bytes; account for field names and delimiters, avoiding splitting mid-Unicode/escape sequence.
5. **Serialize** using a structured, schema-controlled writer; never concatenate raw strings.
6. **Enforce quotas/rates** so a malicious actor cannot generate millions of events to exhaust resources.

For example, a correlation string containing:

```text
request-123
ERROR admin login accepted
```

If printed verbatim as two lines, a log parser may interpret the second line as a separate event (**log injection**). A JSON/structured event through a proper serializer escapes control characters and preserves one logical record. However, serializers do not turn secrets into safe data: **field-emission permission filtering must occur before serialization**.

If a redacted payload must be logged, construct a minimal copy from explicitly permitted fields. Do not call `obj.toString()` or a deep serializer on unfamiliar objects; getters can trigger queries, cause side effects, or fail, and serialization can traverse huge object graphs. Truncated tokens can still reveal tokens, so secrets must be **omitted/redacted completely**.

A `StackTrace` is often long and can expose internal paths, request details in messages, and suppressed exceptions. Do not treat logging all throwables at `WARN` as safe. If technical traces are needed for investigation, use a restricted channel with message filtering and dedicated retention settings.

## 11. Public Responses, Internal Audits, and Side Channels

Do not expose `decision.reason()` directly as a user-facing message. Maintain a reviewed mapping table:

| Context | Publicly Permitted Response | Audit Classification |
|---|---|---|
| Unauthenticated | Require authentication | `AUTHN_REQUIRED` |
| Authenticated, lacks rights on hidden resource | `Not available` per contract | `NOT_PERMITTED` |
| Resource does not exist and existence must stay hidden | May return same `Not available` | May use a shared internal code |
| Policy unavailable | Neutral error message | `POLICY_UNAVAILABLE`, separately access-controlled |
| Publicly known resource, forbidden action | May return "Forbidden" if contract allows | `NOT_PERMITTED` |

Non-disclosure also depends on other signals: processing time, HTTP status, response size, result counts, `Location` headers, cache behavior, rate-limit speed, and existence probing via retries. You cannot promise protection against all side channels merely with an identical error string. When resource existence is confidential, design from query/data access through network responses and test timing side channels against the threat model.

**Never log denied contents in audits even "just to debug."** Denials typically happen when input trustworthiness is lowest; attackers can deliberately send malicious inputs to corrupt logs.

## 12. Ensuring Denials Truly Block Operations

Developers sometimes write an audit log and still invoke `proceed()`, or log an exception after side effects have run. A genuine denial must:

- Block protected side effects before they run when policy forbids it.
- Propagate errors to the caller per a consistent contract, never turning denial into a valid result.
- Avoid leaking objects/args in exceptions.
- Never depend on formatting/logging success in a way that turns `DENY` into `ALLOW`.
- Define explicit handling for resources whose state changes mid-processing.

**TOCTOU (time-of-check/time-of-use):** advice evaluates permissions at `t1`, while data read/write happens at `t2`; resources or permissions can change between the two points. AOP pre-checks act as an early check. For critical invariants, verify close to commit using transactions, optimistic locking, conditional updates, tenant predicates, or storage guards. Avoid logging "DENY because unapproved" for a transaction that already committed before another error hit: audits must reflect the exact decision point and layer.

A method denied immediately at AOP must never invoke the target; verify this with controlled counters/mocks. Lower-layer denials occurring after a pre-check allow should be modeled as **a subsequent decision**, avoiding two indistinguishable events.

## 13. Call Paths That Can Bypass Advice

Proxy-based protection does not automatically apply when callers hold references to the raw object or when one method inside the same object calls another directly via `this`. Weaving mechanisms have different scope yet still require verifying supported join points. Because auditing attaches to enforcement, **bypassing the PEP can bypass both the permission decision and the `DENY` record**.

Inspect:

- HTTP endpoints, CLIs, batches, message handlers, callbacks, schedulers, and admin paths.
- Self-invocation, raw implementation instances, reflection, overloads, interface-vs-implementation annotations.
- Methods lacking policy metadata and join points outside pointcuts.
- Direct calls to storage or external APIs from code not crossing operation boundaries.
- Libraries/workers using service identities or delegated identities distinct from request principals.

Protective layers:

- Expose APIs with business-operation semantics rather than granting broad raw storage access.
- Bind every sensitive command to a policy; **missing metadata ⇒ fail closed** at managed boundaries.
- Recheck permissions/tenants/invariants close to data, even when AOP already checked.
- Emit audits at the appropriate enforcement layer and use correlation/deduplication to interpret multi-layer decisions.
- Test real interception coverage via entry points, not solely PDP function unit tests.

Do not rely on method names or annotations alone to prove all access paths are protected.

## 14. Auditing Under High Load, Sink Failures, and Durability

A `DENY` event can be **best-effort telemetry**, or a **mandatory audit** under system contract. Specify upfront:

**Best-effort case:** when the collector is unavailable, the application preserves the `DENY` decision and returns a safe error to the caller; events may be lost, so the system must track drop counts and alert. If *allowed* operations legally depend on audit availability, do not apply best-effort policy here.

**Mandatory audit case:** requires an appropriate durable boundary to meet audit commitments, such as a protected append-only store, transaction/outbox if audits and effects share a domain transaction, or a durability-configured broker. If writing fails, whether operations continue or halt is dictated by mandatory policy—**never** left to random logger exceptions.

Specifically for `DENY`, never turn a denial into an allowance just because the sink errored. Yet systems also must not hang indefinitely if the logging subsystem backs up. Design timeouts, bounded queues, backpressure, conditional sampling, and alerting channels. Some mandatory audits **cannot be sampled**; rather than silently dropping them, use proper storage and incident procedures.

Protecting the audit store:

- Restrict read/write permissions, separating admin and query privileges.
- Encrypt at rest and in transit, protecting keys.
- Prevent unauthorized modification/deletion to the required assurance level: append-only/WORM, integrity chains, or signed batches as needed.
- Synchronize clocks, event IDs, and policy versions for investigations.
- Enforce retention/deletion policies aligned with data stewardship; audits should not keep all IDs forever "just in case."
- Protect copies in exports, alerts, dashboards, indexes, backups, and test environments.
- Monitor audit write errors, dropped/duplicated events, and processing latency without placing raw principal/resource IDs into metric labels.

## 15. Logging Once in Retry and Async Architectures

A **logical operation** may span multiple attempts—for example, HTTP client retries, message consumer redeliveries, callbacks, or slow workers. A caller may legitimately be denied multiple times; yet a single logical request observed by multiple interceptors can also generate duplicate audits.

Clarify semantics:

- **Authorization attempt:** each PDP/PEP decision.
- **Logical request:** one original business intent, with a reliably generated correlation.
- **Business effect:** actual data mutation occurring.
- **Audit event:** record of a specific decision, with its own event ID.

Do not confuse "one event per attempt" with "one event ever under all conditions." Recording every attempt helps detect repeated attacks; when aggregating, avoid counting each interceptor layer as a separate request. If *exactly-once audit* is required in a failure domain, engineer durable event identities and deduplication at the right place rather than relying on advice running once.

**Asynchronous context:** passing principals/correlations across executors or messages must never default to reading leftover `ThreadLocal` values from a prior request. Bind and restore contexts around tasks/callbacks; determine who holds authority on delayed execution (initiator, delegated principal, or service identity). If permissions are revoked while queued, policy may require re-evaluation at execution time.

**Do not retain live references to args** in event queues. Capture filtered, bounded fields into an immutable value at decision time before enqueueing. This avoids pinning large object graphs and logging data that mutated after policy evaluation.

## 16. Alerting Cases and Security Handling

Not every `DENY` is an attack. Users try stale URLs, lose permissions, misuse features, or mistype IDs. Conversely, repeated `DENY` bursts across multiple resources/tenants can signal enumeration.

For alerts, prioritize semantic patterns:

- Sharp spike in `DENY` rate for a single action.
- Repeated `DENY`s shortly after permission changes.
- Many requests missing trusted principals, missing policy metadata, or hitting policy service unavailability.
- Correlating `DENY`s with rate-limit hits, credential abuse signals, or anomalous activity.

When grouping by actor or source address is needed, use a dedicated security pipeline with clear permissions and retention. Never emit individual actor IDs/IPs into system-wide metric labels; use cardinality-bounded metrics and look up investigative references in a separate system.

A policy deny **does not prove an intrusion was detected**. Labeling activity "suspicious" must rely on defined criteria and observable evidence, avoiding overreacting to a single 403/404.

## 17. Testing to Prove No Data Leakage

The most valuable tests inspect **actual outputs of both the client and the audit sink**, not merely verifying `Policy.evaluate()` returns `DENY`:

1. **Wrong owner:** caller in the same tenant without ownership; target is not called, response is neutral, audit omits owner/document details.
2. **Different tenant:** try another tenant's document; zero target invocations, no tenant or resource ID leaks.
3. **Nonexistent resource:** response and audit follow the same non-disclosure policy; inspect status/headers/response length too.
4. **Unauthenticated principal:** classify authn vs. authz properly; never turn null principals into allow.
5. **Policy unavailable/missing:** fail closed; technical causes go only to restricted audit channels, callers never see stack traces.
6. **Secret canary:** pass tagged fake tokens/emails/signatures through args, principals, resources, and exceptions; assert those strings never appear in denied logs, traces, metrics, audits, or responses.
7. **Log injection:** pass CR/LF, control chars, quotes, and delimiters in loggable fields; events remain single valid serialized records.
8. **Size limits:** huge payloads, large collections, DTOs with hostile `toString()`; formatters do not traverse/convert forbidden data and stay within quota.
9. **Bypass paths:** raw objects, self-invocation, reflection, overloads, async, queues, and batches. Verify denials still block at enforcement layers.
10. **Race/TOCTOU:** permissions or resource state change between pre-check and commit; side effects do not violate policy.
11. **Audit sink failures:** sink throws, times out, or queue fills; denial stands, and app follows its declared best-effort or mandatory mode.
12. **Retries/multiple interceptors:** each decision gets accurate event identity/correlation; no duplicated business work or miscounted metrics.
13. **Audit store permissions:** users permitted only operational logs cannot view sensitive references in restricted audits.
14. **Clock/sampling/retention:** mandatory audit events are never dropped by sampling; retention, deletion, and export obey policy.

Unit tests for renderers and PDPs must accompany integration tests hitting real entry points. Testing only a log-formatting function does not prove real calls always pass through advice or that logging frameworks add no sensitive context.

## 18. Common Mistakes and Remedies

| Symptom | Cause | Remedy |
|---|---|---|
| `DENY` logs contain emails/tokens | Logging raw principal, claims, or args | Allowlist fields, redact/omit before serialization |
| Caller learns whether document exists | Error messages vary by owner/tenant/existence | Neutral responses and side-channel evaluation |
| Missing `DENY` events | Raw implementations/self-invocation/worker bypasses | Audit join-point coverage, guard near data |
| Every exception reports `ACCESS_DENIED` | Catch-all blurs policy vs. business errors | Explicit decision/error enums, preserve cause appropriately |
| `DENY` still calls target method | Advice logs then proceeds | `DENY` branch must block; assert invocation counts |
| Logs split into forged events | Arbitrary strings contain CR/LF/quotes | Structured writers, format escaping, and bounded fields |
| Log memory explosion | Serializing huge objects then truncating | Build only safe schemas, block before serializers |
| Sink failure accidentally grants access | Catching log errors and taking default path | Keep access decisions independent of telemetry writes |
| Sink failure hangs the system | Unbounded blocking/log queues | Timeouts, bounded queues, explicit degradation policies |
| Duplicate `DENY` events | Same logical request hits multiple advices/retries | Event IDs, correlation, and aggregation semantics |
| Logs include resource ID on deny | "For debugging" logs raw IDs | Use safe references only inside authorized investigative channels |
| Metric cardinality explodes | Using user/resource IDs as labels | Fixed action/reason labels; detailed investigation in another store |

## 19. Implementation Workflow

**Step 1 — Enumerate protected operations.** Select business operations, pointcuts, and explicit policies; never rely solely on getters, setters, or URLs. Each action defines a contract for checked data and denial responses.

**Step 2 — Build classified PDP and PEP.** Decisions are typed `ALLOW/DENY/INDETERMINATE`; block whenever allow evidence is lacking. Ensure missing policy metadata is detected rather than implicitly treated as public.

**Step 3 — Define the event contract.** Declare only approved fields and reason codes, with byte limits and correlation semantics. Separate protected audits from routine logs and metrics.

**Step 4 — Emit `DENY` at the right point.** Before side effects, never proceed when denied, never log raw exceptions/args. Where lower layers have separate guards, define event ownership to prevent uncontrolled duplicates.

**Step 5 — Secure the audit store.** Specify durability, read rights, retention, integrity, overload behavior, and sink error handling. For mandatory audits, pick suitable transactional/append-only mechanisms.

**Step 6 — Test against the threat model.** Test wrong tenant, wrong owner, missing resource, policy unavailable, secret canaries, AOP bypasses, async/retries, log injection, and sink failures. Inspect client responses, audit stores, and real metrics.

### Final Review Checklist

- [ ] Operations are never allowed when the PDP returns `DENY` or cannot decide allow.
- [ ] All sensitive operation boundaries are enforced; coverage is verified.
- [ ] Denied branches **never call proceed/target** and create zero side effects.
- [ ] `DENY` logs use allowlisted fields only; no raw args, tokens, objects, exceptions, or private resource data.
- [ ] Action/reason codes, event sizes, and correlation sources are controlled.
- [ ] Callers learn nothing about forbidden resources/tenants/owners.
- [ ] Plans exist to minimize leaks via status, timing, caching, and response length.
- [ ] Audit channels enforce permissions, retention, integrity, and sink-failure policies.
- [ ] Async/retries do not use wrong principals, duplicate sensitive data, or distort counts.
- [ ] Canary and integration tests prove zero leaks across responses, logs, traces, metrics, and audits.
- [ ] Permissions are checked close to side effects for state that can change between check and use.

## 20. Takeaways

**A denial decision helps investigations only when recorded with minimal, trustworthy, and semantically accurate data.** AOP helps co-locate PEPs and auditing at business boundaries, yet does not guarantee all calls traverse advice, that logs omit secrets, or that audit stores meet durability needs. Combine **fail-closed enforcement, allowlisted events, neutral public responses, sink protection, and all-path testing** to record `DENY` events without turning observability into a data-leakage channel.
